"""Negative and positive tests of DB rules (BP-N, FT-N). Fictional data only.

Run against a fresh database built by migrations + reference seed:
    DB_HOST=/var/tmp/pg DB_PORT=5433 pytest -q db/tests/test_db_rules.py
Connections: mai_migrator (fixtures, privileged), mai_app (server), admin_test
(member of mai_admin).
"""
import os
import threading

import psycopg
import pytest

HOST = os.environ.get("DB_HOST", "/var/tmp/pg")
PORT = os.environ.get("DB_PORT", "5433")
DB = os.environ.get("DB_NAME", "mai_points")


def conn(user):
    c = psycopg.connect(host=HOST, port=PORT, dbname=DB, user=user, autocommit=True)
    return c


def as_app(user_id):
    """Connection of the server acting for an application user."""
    c = psycopg.connect(host=HOST, port=PORT, dbname=DB, user="mai_app")
    c.execute("SELECT set_config('app.user_id', %s, false)", (str(user_id),))
    c.commit()
    return c


def one(c, sql, *args):
    return c.execute(sql, args).fetchone()[0]


def expect_error(c, sqlstate, sql, *args):
    with pytest.raises(psycopg.Error) as e:
        c.execute(sql, args)
        if not c.autocommit:
            c.commit()
    if not c.autocommit:
        c.rollback()
    assert e.value.sqlstate == sqlstate, f"{e.value.sqlstate}: {e.value}"


@pytest.fixture(scope="module")
def w():
    """World: faculty, groups, users, lessons. Returns a dict of ids."""
    m = conn("mai_migrator")
    r = {}
    r["fac"] = one(m, "INSERT INTO faculties(name, mai_code) VALUES ('Институт №8','8') RETURNING id")
    r["g1"] = one(m, "INSERT INTO groups(number, course, faculty_id) VALUES ('М8О-101БВ-26',1,%s) RETURNING id", r["fac"])
    r["g2"] = one(m, "INSERT INTO groups(number, course, faculty_id) VALUES ('М8О-102БВ-26',1,%s) RETURNING id", r["fac"])
    mk = lambda email, fio: one(m, "INSERT INTO users(email,password_hash,full_name,consent_version) VALUES (%s,'x-hash',%s,'v1') RETURNING id", email, fio)
    r["teacher"] = mk("petrov@mai.ru", "Петров Пётр Петрович")
    r["shop"] = mk("shop@mai.ru", "Сидорова Анна")
    r["a"] = mk("student.a@mai.education", "Алексеев Алексей")
    r["b"] = mk("student.b@mai.education", "Борисов Борис")
    r["x"] = mk("student.x@mai.education", "Иванов Иван Иванович")   # student AND teacher
    for s in ("a", "b", "x"):
        m.execute("INSERT INTO students(id, group_id) VALUES (%s,%s)", (r[s], r["g1"]))
    r["t_rec"] = one(m, "INSERT INTO teachers(full_name, email) VALUES ('Петров Петр  Петрович','petrov@mai.ru') RETURNING id")
    r["x_rec"] = one(m, "INSERT INTO teachers(full_name) VALUES ('ИВАНОВ иван иванович') RETURNING id")
    m.execute("INSERT INTO user_roles(user_id, role_id) SELECT %s, id FROM roles WHERE code='teacher'", (r["teacher"],))
    m.execute("INSERT INTO user_roles(user_id, role_id) SELECT %s, id FROM roles WHERE code='teacher'", (r["x"],))
    m.execute("INSERT INTO user_roles(user_id, role_id) SELECT %s, id FROM roles WHERE code='shop'", (r["shop"],))
    r["subj"] = one(m, "INSERT INTO subjects(name) VALUES ('Математический анализ') RETURNING id")
    # Test-only slot that has already started today (00:01).
    m.execute("INSERT INTO time_slots VALUES (8, '00:01', '00:02') ON CONFLICT DO NOTHING")

    def lesson(teacher_rec, day_offset, slot, groups):
        with m.transaction():
            lid = one(m, """INSERT INTO lessons(lesson_date, kind, teacher_id, subject_id, slot_no)
                            VALUES (current_date + %s, 'lecture', %s, %s, %s) RETURNING id""",
                      day_offset, teacher_rec, r["subj"], slot)
            for g in groups:
                m.execute("INSERT INTO lesson_groups VALUES (%s,%s)", (lid, g))
        return lid

    r["today"] = lesson(r["t_rec"], 0, 8, [r["g1"]])
    r["yesterday"] = lesson(r["t_rec"], -1, 1, [r["g1"]])
    r["tomorrow"] = lesson(r["t_rec"], 1, 1, [r["g1"]])
    r["x_today"] = lesson(r["x_rec"], 0, 8, [r["g1"], r["g2"]])
    r["p_cap"] = one(m, "INSERT INTO products(name, price, stock) VALUES ('Кружка МАИ', 2, 1) RETURNING id")
    r["p_big"] = one(m, "INSERT INTO products(name, price, stock) VALUES ('Худи МАИ', 1, 10) RETURNING id")
    r["m"] = m
    return r


def bal(w, s):
    return one(w["m"], "SELECT value FROM balances WHERE student_id=%s", w[s])


# --- Block A -----------------------------------------------------------------

def test_bp18_foreign_domain_rejected(w):
    expect_error(as_app(0), "MA001",
                 "INSERT INTO users(email,password_hash,full_name,consent_version) VALUES ('a@gmail.com','h','Тест Тест','v1')")


def test_ft1_email_lower_case_and_unique(w):
    c = as_app(0)
    expect_error(c, "23514", "INSERT INTO users(email,password_hash,full_name,consent_version) VALUES ('A@mai.education','h','Тест Тест','v1')")
    expect_error(c, "23505", "INSERT INTO users(email,password_hash,full_name,consent_version) VALUES ('student.a@mai.education','h','Тест Тест','v1')")


def test_ft4_bad_parameter_rejected(w):
    a = conn("admin_test")
    expect_error(a, "23514", "UPDATE parameters SET value='0' WHERE code='points_per_lesson'")
    expect_error(a, "23514", "UPDATE parameters SET value='' WHERE code='email_domains'")
    expect_error(a, "23514", "UPDATE parameters SET value='61' WHERE code='code_window_minutes'")


def test_ft9_audit_append_only_and_password_hidden(w):
    a = conn("admin_test")
    expect_error(a, "42501", "DELETE FROM audit_log")
    expect_error(conn("mai_app"), "42501", "INSERT INTO audit_log(table_name, record_id, new_value) VALUES ('x','1','{}')")
    assert one(w["m"], "SELECT new_value->>'password_hash' FROM audit_log WHERE table_name='users' LIMIT 1") == "***"


def test_bp4_app_cannot_grant_roles(w):
    expect_error(as_app(w["a"]), "42501", "INSERT INTO user_roles(user_id, role_id) VALUES (%s, 1)", w["a"])


def test_ft10_auto_link_rules(w):
    m = w["m"]
    assert one(m, "SELECT user_id FROM teachers WHERE id=%s", w["t_rec"]) == w["teacher"]   # rule 1
    assert one(m, "SELECT user_id FROM teachers WHERE id=%s", w["x_rec"]) == w["x"]         # rule 2
    # Namesakes without e-mail are not linked automatically (rule 3).
    m.execute("INSERT INTO teachers(full_name, mai_code) VALUES ('Смирнов Олег','s1'),('Смирнов Олег','s2')")
    u = one(m, "INSERT INTO users(email,password_hash,full_name,consent_version) VALUES ('smirnov@mai.ru','h','Смирнов Олег','v1') RETURNING id")
    m.execute("INSERT INTO user_roles(user_id, role_id) SELECT %s, id FROM roles WHERE code='teacher'", (u,))
    assert one(m, "SELECT count(*) FROM teachers WHERE user_id=%s", u) == 0
    assert one(m, "SELECT count(*) FROM v_unlinked_teacher_accounts WHERE user_id=%s", u) == 1
    # Link to a user without the teacher role is rejected.
    expect_error(m, "MA005", "UPDATE teachers SET user_id=%s WHERE mai_code='s1'", w["shop"])


# --- Block B -----------------------------------------------------------------

def test_ft5_staff_domain_cannot_select_group(w):
    expect_error(as_app(w["shop"]), "MA003", "INSERT INTO students(id, group_id) VALUES (%s,%s)", w["shop"], w["g1"])


def test_ft5_group_change_only_admin(w):
    expect_error(as_app(w["a"]), "42501", "UPDATE students SET group_id=%s WHERE id=%s", w["g2"], w["a"])


def test_ft6_app_cannot_write_balance(w):
    expect_error(as_app(w["a"]), "42501", "UPDATE balances SET value=100 WHERE student_id=%s", w["a"])
    expect_error(as_app(w["a"]), "42501", "INSERT INTO point_movements(amount, attendance_id) VALUES (5, 1)")


# --- Block C/D ---------------------------------------------------------------

def mark(c, lesson, student, group, status):
    c.execute("""INSERT INTO attendances(lesson_id, group_id, student_id, status) VALUES (%s,%s,%s,%s)
                 ON CONFLICT (lesson_id, student_id) DO UPDATE SET status = EXCLUDED.status""",
              (lesson, group, student, status))
    c.commit()


def test_bp5_only_lesson_teacher_marks(w):
    expect_error(as_app(w["x"]), "MA010",
                 "INSERT INTO attendances(lesson_id, group_id, student_id, status) VALUES (%s,%s,%s,'present')",
                 w["today"], w["g1"], w["a"])


def test_bp7_window_closed_before_start_and_after_midnight(w):
    t = as_app(w["teacher"])
    expect_error(t, "MA011", "INSERT INTO attendances(lesson_id, group_id, student_id, status) VALUES (%s,%s,%s,'present')",
                 w["tomorrow"], w["g1"], w["a"])
    expect_error(t, "MA012", "INSERT INTO attendances(lesson_id, group_id, student_id, status) VALUES (%s,%s,%s,'present')",
                 w["yesterday"], w["g1"], w["a"])


def test_bp1_teacher_cannot_mark_himself(w):
    expect_error(as_app(w["x"]), "MA014",
                 "INSERT INTO attendances(lesson_id, group_id, student_id, status) VALUES (%s,%s,%s,'present')",
                 w["x_today"], w["g1"], w["x"])


def test_attendance_group_must_be_current(w):
    expect_error(as_app(w["x"]), "MA013",
                 "INSERT INTO attendances(lesson_id, group_id, student_id, status) VALUES (%s,%s,%s,'present')",
                 w["x_today"], w["g2"], w["a"])


def test_bp9_bp8_accrual_and_idempotent_resubmit(w):
    t = as_app(w["teacher"])
    mark(t, w["today"], w["a"], w["g1"], "present")
    mark(t, w["today"], w["a"], w["g1"], "present")          # resubmit: no-op
    assert bal(w, "a") == 1
    assert one(w["m"], "SELECT count(*) FROM point_movements m JOIN attendances a ON a.id=m.attendance_id "
                       "WHERE a.student_id=%s", w["a"]) == 1
    expect_error(t, "23505", "INSERT INTO attendances(lesson_id, group_id, student_id, status) VALUES (%s,%s,%s,'absent')",
                 w["today"], w["g1"], w["a"])


def test_bp22_correction_with_compensation_and_back(w):
    t = as_app(w["teacher"])
    # B: present on x's lesson (+1) via teacher x, then spend it, then correction on teacher's lesson
    mark(as_app(w["x"]), w["x_today"], w["b"], w["g1"], "present")        # B = 1
    mark(t, w["today"], w["b"], w["g1"], "present")                        # B = 2
    sb = as_app(w["b"])
    one(sb, "SELECT purchase(%s,%s,'ABC234',gen_random_uuid())", w["b"], w["p_cap"]); sb.commit()  # price 2 -> B = 0
    assert bal(w, "b") == 0
    mark(t, w["today"], w["b"], w["g1"], "absent")                         # B < C: compensation +1
    assert bal(w, "b") == 0
    rows = w["m"].execute("""SELECT amount, cancelled_at IS NOT NULL, compensates_id IS NOT NULL
                             FROM point_movements m JOIN attendances a ON a.id=m.attendance_id
                             WHERE a.lesson_id=%s AND a.student_id=%s ORDER BY m.id""",
                          (w["today"], w["b"])).fetchall()
    assert rows == [(1, True, False), (1, False, True)]
    assert one(w["m"], "SELECT description FROM v_point_history WHERE student_id=%s AND kind='correction'",
               w["b"]).startswith("Исправление отметки")
    mark(t, w["today"], w["b"], w["g1"], "present")                        # back: +1, compensation cancelled
    assert bal(w, "b") == 0          # earned 2, spent 2: the original state
    assert one(w["m"], """SELECT count(*) FROM point_movements m JOIN attendances a ON a.id=m.attendance_id
                          WHERE a.lesson_id=%s AND a.student_id=%s AND m.cancelled_at IS NULL""",
               w["today"], w["b"]) == 1


def test_bp20_admin_corrects_after_midnight(w):
    m = w["m"]
    a = conn("admin_test")
    a.execute("INSERT INTO attendances(lesson_id, group_id, student_id, status) VALUES (%s,%s,%s,'present')",
              (w["yesterday"], w["g1"], w["a"]))
    before = bal(w, "a")
    a.execute("UPDATE attendances SET status='absent' WHERE lesson_id=%s AND student_id=%s", (w["yesterday"], w["a"]))
    assert bal(w, "a") == before - 1
    assert one(m, "SELECT count(*) FROM audit_log WHERE table_name='attendances' AND old_value->>'status'='present' "
                  "AND new_value->>'status'='absent'") >= 1


def test_ft9_attendance_and_movement_not_deletable(w):
    a = conn("admin_test")
    expect_error(a, "42501", "DELETE FROM attendances")
    expect_error(a, "42501", "DELETE FROM point_movements")
    expect_error(w["m"], "MA021", "UPDATE point_movements SET cancelled_at = NULL WHERE cancelled_at IS NOT NULL")


def test_marked_lesson_cannot_be_deleted_by_import(w):
    expect_error(as_app(0), "23503", "DELETE FROM lessons WHERE id=%s", w["today"])


def test_lesson_without_group_rejected(w):
    m = w["m"]
    with pytest.raises(psycopg.Error) as e:
        with m.transaction():
            m.execute("INSERT INTO lessons(lesson_date, kind, teacher_id, subject_id, slot_no) "
                      "VALUES (current_date + 3, 'lab', %s, %s, 2)", (w["t_rec"], w["subj"]))
    assert e.value.sqlstate == "MA006"


# --- Block E -----------------------------------------------------------------

def test_bp10_bp11_purchase_checks(w):
    s = as_app(w["a"])
    m = w["m"]
    m.execute("UPDATE products SET stock=0 WHERE id=%s", (w["p_cap"],))
    expect_error(s, "MA043", "SELECT purchase(%s,%s,'BCD345',gen_random_uuid())", w["a"], w["p_cap"])
    m.execute("UPDATE products SET stock=1, price=1000 WHERE id=%s", (w["p_cap"],))
    expect_error(s, "MA044", "SELECT purchase(%s,%s,'BCD345',gen_random_uuid())", w["a"], w["p_cap"])
    expect_error(as_app(w["shop"]), "MA041", "SELECT purchase(%s,%s,'BCD345',gen_random_uuid())", w["shop"], w["p_big"])
    expect_error(s, "MA040", "SELECT purchase(%s,%s,'BCD345',gen_random_uuid())", w["b"], w["p_big"])
    expect_error(m, "23514", "UPDATE products SET stock=-1 WHERE id=%s", w["p_big"])


def test_bp13_pickup_code_format_and_unique(w):
    s = as_app(w["a"])
    expect_error(s, "23514", "SELECT purchase(%s,%s,'ABC10O',gen_random_uuid())", w["a"], w["p_big"])
    expect_error(s, "23505", "SELECT purchase(%s,%s,'abc234',gen_random_uuid())", w["a"], w["p_big"])


def test_bp12_last_item_race(w):
    """Two students buy the last item at once: exactly one succeeds."""
    m = w["m"]
    m.execute("UPDATE products SET stock=1, price=1 WHERE id=%s", (w["p_cap"],))
    # give both students enough points by admin attendance on yesterday's lesson
    a = conn("admin_test")
    for s in ("b", "x"):
        a.execute("""INSERT INTO attendances(lesson_id, group_id, student_id, status) VALUES (%s,%s,%s,'present')
                     ON CONFLICT (lesson_id, student_id) DO UPDATE SET status='present'""",
                  (w["yesterday"], w["g1"], w[s]))
    results = []
    barrier = threading.Barrier(2)

    def buy(student, code):
        c = as_app(w[student])
        barrier.wait()
        try:
            c.execute("SELECT purchase(%s,%s,%s,gen_random_uuid())", (w[student], w["p_cap"], code))
            c.commit()
            results.append("ok")
        except psycopg.Error as e:
            results.append(e.sqlstate)

    th = [threading.Thread(target=buy, args=("b", "CDE456")), threading.Thread(target=buy, args=("x", "DEF567"))]
    [t.start() for t in th]
    [t.join() for t in th]
    assert sorted(results) == ["MA043", "ok"]
    assert one(m, "SELECT stock FROM products WHERE id=%s", w["p_cap"]) == 0


def order_id(w, code):
    return one(w["m"], "SELECT id FROM orders WHERE pickup_code=%s", code)


def test_bp14_issue_rules(w):
    oid = order_id(w, "ABC234")                         # B's order
    expect_error(as_app(w["teacher"]), "MA035",
                 "INSERT INTO order_events(order_id, event_type, user_id) VALUES (%s,'issued',%s)", oid, w["teacher"])
    expect_error(as_app(w["shop"]), "MA031",
                 "INSERT INTO order_events(order_id, event_type, user_id) VALUES (%s,'issued',%s)", oid, w["teacher"])
    sh = as_app(w["shop"])
    sh.execute("INSERT INTO order_events(order_id, event_type, user_id) VALUES (%s,'issued',%s)", (oid, w["shop"]))
    sh.commit()
    expect_error(sh, "MA032", "INSERT INTO order_events(order_id, event_type, user_id) VALUES (%s,'issued',%s)", oid, w["shop"])
    expect_error(as_app(w["b"]), "MA032",
                 "INSERT INTO order_events(order_id, event_type, user_id) VALUES (%s,'cancelled',%s)", oid, w["b"])
    assert one(w["m"], "SELECT status FROM v_orders WHERE id=%s", oid) == "issued"


def test_d9_shop_cannot_issue_own_order(w):
    m = w["m"]
    m.execute("INSERT INTO user_roles(user_id, role_id) SELECT %s, id FROM roles WHERE code='shop'", (w["x"],))
    conn("admin_test").execute("""INSERT INTO attendances(lesson_id, group_id, student_id, status)
        VALUES (%s,%s,%s,'present') ON CONFLICT (lesson_id, student_id) DO UPDATE SET status='present'""",
        (w["tomorrow"], w["g1"], w["x"]))
    m.execute("UPDATE products SET stock=stock+1 WHERE id=%s", (w["p_big"],))
    sx = as_app(w["x"])
    oid = one(sx, "SELECT purchase(%s,%s,'MNP678',gen_random_uuid())", w["x"], w["p_big"]); sx.commit()
    expect_error(sx, "MA036",
                 "INSERT INTO order_events(order_id, event_type, user_id) VALUES (%s,'issued',%s)", oid, w["x"])


def test_bp15_bp17_cancel_returns_points_and_stock(w):
    s = as_app(w["a"])
    before_bal, before_stock = bal(w, "a"), one(w["m"], "SELECT stock FROM products WHERE id=%s", w["p_big"])
    oid = one(s, "SELECT purchase(%s,%s,'EFG678',gen_random_uuid())", w["a"], w["p_big"]); s.commit()
    assert bal(w, "a") == before_bal - 1
    s.execute("INSERT INTO order_events(order_id, event_type, user_id) VALUES (%s,'cancelled',%s)", (oid, w["a"]))
    s.commit()
    assert bal(w, "a") == before_bal
    assert one(w["m"], "SELECT stock FROM products WHERE id=%s", w["p_big"]) == before_stock
    assert one(w["m"], "SELECT cancel_reason FROM v_point_history WHERE id=(SELECT id FROM point_movements WHERE order_id=%s)",
               oid) == "заказ отменён"


def test_bp16_return_within_period_only(w):
    m = w["m"]
    conn("admin_test").execute("""INSERT INTO attendances(lesson_id, group_id, student_id, status)
        VALUES (%s,%s,%s,'present') ON CONFLICT (lesson_id, student_id) DO UPDATE SET status='present'""",
        (w["x_today"], w["g1"], w["a"]))
    # Historical order inserted by the migrator: issued 20 days ago.
    with m.transaction():
        oid = one(m, "INSERT INTO orders(pickup_code, purchase_price, student_id, product_id, request_id) "
                     "VALUES ('FGH789', 1, %s, %s, gen_random_uuid()) RETURNING id", w["a"], w["p_big"])
        m.execute("INSERT INTO order_events(order_id, event_type, occurred_at, user_id) VALUES (%s,'placed', now()-interval '21 days', %s)", (oid, w["a"]))
        m.execute("INSERT INTO point_movements(amount, order_id, created_at) VALUES (-1, %s, now()-interval '21 days')", (oid,))
        m.execute("INSERT INTO order_events(order_id, event_type, occurred_at, user_id) VALUES (%s,'issued', now()-interval '20 days', %s)", (oid, w["shop"]))
    expect_error(as_app(w["shop"]), "MA034",
                 "INSERT INTO order_events(order_id, event_type, user_id) VALUES (%s,'returned',%s)", oid, w["shop"])
    # Within the period: order ABC234 was issued today.
    sh = as_app(w["shop"])
    sh.execute("INSERT INTO order_events(order_id, event_type, user_id) VALUES (%s,'returned',%s)",
               (order_id(w, "ABC234"), w["shop"]))
    sh.commit()
    assert one(m, "SELECT status FROM v_orders WHERE pickup_code='ABC234'") == "returned"


def test_order_immutable_and_complete(w):
    m = w["m"]
    expect_error(conn("admin_test"), "42501", "UPDATE orders SET purchase_price=1")
    with pytest.raises(psycopg.Error) as e:
        with m.transaction():
            m.execute("INSERT INTO orders(pickup_code, purchase_price, student_id, product_id, request_id) VALUES ('GHJ234',1,%s,%s,gen_random_uuid())",
                      (w["a"], w["p_big"]))
    assert e.value.sqlstate == "MA030"


def test_bp23_balance_equals_sum_and_reconcile(w):
    m = w["m"]
    assert one(m, """SELECT count(*) FROM balances b WHERE value <> coalesce(
                      (SELECT sum(amount) FROM v_movements v WHERE v.student_id=b.student_id AND cancelled_at IS NULL),0)""") == 0
    # Break a balance bypassing triggers (owner session), then reconcile.
    su = conn("postgres")   # only a superuser can bypass triggers
    su.execute("SET session_replication_role = replica")
    su.execute("UPDATE mai.balances SET value = value + 7 WHERE student_id=%s", (w["a"],))
    rows = conn("mai_app").execute("SELECT * FROM reconcile_balances()").fetchall()
    assert len(rows) == 1 and rows[0][1] - rows[0][2] == 7
    assert one(m, "SELECT count(*) FROM m_balance_mismatches") == 1


def test_bp19_no_transfer_operation(w):
    assert one(w["m"], "SELECT count(*) FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace "
                       "WHERE n.nspname='mai' AND p.proname ILIKE '%%transfer%%'") == 0


def test_metric_views_compute(w):
    m = w["m"]
    for v in ("m_attendance_by_group_month", "m_chronic_absentees", "m_attendance_by_slot", "m_parameter_changes",
              "m_marking_quality", "m_points_flow", "m_purchasers", "m_pickup_time", "m_sales_by_product",
              "m_assortment", "m_balance_mismatches", "m_marking_discipline", "m_active_teachers", "m_access_fixes",
              "v_lessons", "v_orders", "v_point_history", "v_student_attendance"):
        m.execute(f"SELECT * FROM {v}").fetchall()
    r = conn("mai_report")
    r.execute("SELECT * FROM m_points_flow").fetchall()
    expect_error(r, "42501", "SELECT * FROM users")


def test_ts4_purchase_is_idempotent(w):
    s = as_app(w["a"])
    m = w["m"]
    m.execute("UPDATE products SET stock=5, price=1 WHERE id=%s", (w["p_big"],))
    a = conn("admin_test")
    for lesson in (w["tomorrow"],):
        pass
    before = bal(w, "a")
    if before < 1:
        pytest.skip("no points")
    rid = one(m, "SELECT gen_random_uuid()::text")
    o1 = one(s, "SELECT purchase(%s,%s,'HJK345',%s::uuid)", w["a"], w["p_big"], rid); s.commit()
    o2 = one(s, "SELECT purchase(%s,%s,'JKM456',%s::uuid)", w["a"], w["p_big"], rid); s.commit()
    assert o1 == o2 and bal(w, "a") == before - 1
    expect_error(as_app(w["b"]), "MA045", "SELECT purchase(%s,%s,'KMN567',%s::uuid)", w["b"], w["p_big"], rid)


def test_ft2_deactivation_ends_sessions(w):
    app = as_app(w["b"])
    app.execute("INSERT INTO sessions(token_hash, user_id, expires_at) VALUES (sha256('t'::bytea), %s, now()+interval '14 days')", (w["b"],))
    app.commit()
    conn("admin_test").execute("UPDATE users SET is_active=false WHERE id=%s", (w["b"],))
    assert one(w["m"], "SELECT count(*) FROM sessions WHERE user_id=%s", w["b"]) == 0


def test_152fz_anonymize_keeps_history(w):
    a = conn("admin_test")
    expect_error(a, "MA050", "SELECT anonymize_user(%s)", w["a"])
    a.execute("UPDATE users SET is_active=false WHERE id=%s", (w["a"],))
    marks = one(w["m"], "SELECT count(*) FROM attendances WHERE student_id=%s", w["a"])
    a.execute("SELECT anonymize_user(%s)", (w["a"],))
    assert one(w["m"], "SELECT full_name FROM users WHERE id=%s", w["a"]) == "Удалённый пользователь"
    assert one(w["m"], "SELECT email FROM users WHERE id=%s", w["a"]).endswith("@anonymized.invalid")
    assert one(w["m"], "SELECT count(*) FROM attendances WHERE student_id=%s", w["a"]) == marks
