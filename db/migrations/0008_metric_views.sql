-- 0008. Metric views (docs/approved/1. Начальный анализ/Метрики.md).
-- Prefix m_. Read by the role mai_report. Only metrics computable from the DB;
-- log-based metrics are computed from the application log (FT, TS-8).
SET search_path = mai;

-- Attendance facts: one row per mark, with lesson context.
CREATE VIEW m_attendance_facts AS
SELECT a.id, a.student_id, a.group_id, a.status, a.marked_at,
       le.id AS lesson_id, le.lesson_date, academic_term(le.lesson_date) AS term,
       date_trunc('month', le.lesson_date)::date AS month,
       extract(isodow FROM le.lesson_date)::int  AS weekday,
       le.slot_no, le.subject_id, le.teacher_id
  FROM attendances a JOIN lessons le ON le.id = a.lesson_id;

-- [А] Attendance growth: rate by group and month (compare with the baseline from MAI).
CREATE VIEW m_attendance_by_group_month AS
SELECT g.number AS group_number, f.month,
       count(*) AS marks,
       count(*) FILTER (WHERE f.status = 'present') AS present,
       round(100.0 * count(*) FILTER (WHERE f.status = 'present') / count(*), 1) AS rate_pct
  FROM m_attendance_facts f JOIN groups g ON g.id = f.group_id
 GROUP BY g.number, f.month;

-- [А] Chronic absentees: attendance below 50% in a term (at least 10 marks).
CREATE VIEW m_chronic_absentees AS
SELECT f.term,
       count(*) AS students,
       count(*) FILTER (WHERE rate < 0.5) AS chronic,
       round(100.0 * count(*) FILTER (WHERE rate < 0.5) / count(*), 1) AS chronic_pct
  FROM (SELECT term, student_id,
               avg((status = 'present')::int) AS rate, count(*) AS marks
          FROM m_attendance_facts GROUP BY term, student_id) f
 WHERE f.marks >= 10
 GROUP BY f.term;

-- [А] «Hard» lessons: rate by weekday and slot.
CREATE VIEW m_attendance_by_slot AS
SELECT term, weekday, slot_no, count(*) AS marks,
       round(100.0 * avg((status = 'present')::int), 1) AS rate_pct
  FROM m_attendance_facts GROUP BY term, weekday, slot_no;

-- [А] Flexibility of rules: parameter changes with time (decision date is recorded manually).
CREATE VIEW m_parameter_changes AS
SELECT changed_at, record_id AS code,
       old_value ->> 'value' AS old_value, new_value ->> 'value' AS new_value
  FROM audit_log WHERE table_name = 'parameters';

-- [С, П] Fairness: share of corrected marks and of lessons without absentees, by month.
CREATE VIEW m_marking_quality AS
SELECT f.month,
       count(DISTINCT f.lesson_id) AS lessons,
       round(100.0 * count(DISTINCT f.id) FILTER (WHERE EXISTS
             (SELECT 1 FROM point_movements m WHERE m.attendance_id = f.id AND m.cancelled_at IS NOT NULL))
             / count(DISTINCT f.id), 2) AS corrected_marks_pct,
       round(100.0 * (count(DISTINCT f.lesson_id) - count(DISTINCT f.lesson_id) FILTER (WHERE f.status = 'absent'))
             / count(DISTINCT f.lesson_id), 1) AS lessons_without_absent_pct
  FROM m_attendance_facts f GROUP BY f.month;

-- [С] Value of points: earned vs spent by month (active movements only).
CREATE VIEW m_points_flow AS
SELECT date_trunc('month', created_at)::date AS month,
       sum(amount) FILTER (WHERE kind <> 'order') AS earned,
       -sum(amount) FILTER (WHERE kind = 'order') AS spent
  FROM v_movements WHERE cancelled_at IS NULL
 GROUP BY 1;

-- [С] Share of students with at least one purchase (not cancelled) and time to first purchase.
CREATE VIEW m_purchasers AS
SELECT count(*) AS students,
       count(first_order) AS purchasers,
       round(100.0 * count(first_order) / nullif(count(*), 0), 1) AS purchasers_pct,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY extract(epoch FROM first_order - created_at) / 86400)
           AS median_days_to_first_purchase
  FROM (SELECT u.created_at,
               (SELECT min(o.placed_at) FROM v_orders o
                 WHERE o.student_id = st.id AND o.status <> 'cancelled') AS first_order
          FROM students st JOIN users u ON u.id = st.id) x;

-- [С, М] Pickup speed: placed -> issued, by month.
CREATE VIEW m_pickup_time AS
SELECT date_trunc('month', p.occurred_at)::date AS month, count(*) AS issued,
       round(avg(extract(epoch FROM i.occurred_at - p.occurred_at) / 3600)::numeric, 1) AS avg_hours,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY extract(epoch FROM i.occurred_at - p.occurred_at) / 3600)
           AS median_hours
  FROM order_events p
  JOIN order_events i ON i.order_id = p.order_id AND i.event_type = 'issued'
 WHERE p.event_type = 'placed'
 GROUP BY 1;

-- [Мг] Transparency: sales by product (issued minus returned), by month of issue.
CREATE VIEW m_sales_by_product AS
SELECT date_trunc('month', i.occurred_at)::date AS month, pr.id AS product_id, pr.name,
       count(*) AS issued,
       count(r.id) AS returned,
       count(*) - count(r.id) AS net_sold,
       sum(o.purchase_price) FILTER (WHERE r.id IS NULL) AS net_points
  FROM order_events i
  JOIN orders o    ON o.id = i.order_id
  JOIN products pr ON pr.id = o.product_id
  LEFT JOIN order_events r ON r.order_id = i.order_id AND r.event_type = 'returned'
 WHERE i.event_type = 'issued'
 GROUP BY 1, pr.id, pr.name;

-- [С] Assortment and availability (current state; stock history from audit_log).
CREATE VIEW m_assortment AS
SELECT count(*) FILTER (WHERE on_sale) AS on_sale,
       count(*) FILTER (WHERE on_sale AND stock = 0) AS on_sale_out_of_stock,
       round(100.0 * count(*) FILTER (WHERE on_sale AND stock = 0)
             / nullif(count(*) FILTER (WHERE on_sale), 0), 1) AS out_of_stock_pct,
       round(100.0 * count(*) FILTER (WHERE on_sale AND EXISTS
             (SELECT 1 FROM v_orders o WHERE o.product_id = products.id
                AND o.placed_at >= now() - interval '30 days'))
             / nullif(count(*) FILTER (WHERE on_sale), 0), 1) AS bought_last_30d_pct
  FROM products;

-- [С] Balance reliability: mismatches found by reconciliation, by month.
CREATE VIEW m_balance_mismatches AS
SELECT date_trunc('month', changed_at)::date AS month, count(*) AS mismatches
  FROM audit_log
 WHERE table_name = 'balances' AND new_value ->> '_reason' = 'reconcile'
 GROUP BY 1;

-- [П] Marking discipline: past lessons marked at all, marked the same day,
-- and share of linked teachers who marked in the last 14 days.
CREATE VIEW m_marking_discipline AS
SELECT date_trunc('month', le.lesson_date)::date AS month,
       count(*) AS lessons,
       round(100.0 * count(*) FILTER (WHERE mk.first_mark IS NOT NULL) / count(*), 1) AS marked_pct,
       round(100.0 * count(*) FILTER (WHERE mk.first_mark < lock_at(le.lesson_date)) / count(*), 1)
           AS marked_same_day_pct
  FROM lessons le
  LEFT JOIN LATERAL (SELECT min(a.marked_at) AS first_mark FROM attendances a
                      WHERE a.lesson_id = le.id) mk ON true
 WHERE le.lesson_date < current_date
 GROUP BY 1;

CREATE VIEW m_active_teachers AS
SELECT count(*) AS linked_teachers_with_lessons,
       count(*) FILTER (WHERE EXISTS (SELECT 1 FROM lessons le JOIN attendances a ON a.lesson_id = le.id
                                       WHERE le.teacher_id = t.id
                                         AND le.lesson_date >= current_date - 14)) AS marking_teachers
  FROM teachers t
 WHERE t.user_id IS NOT NULL
   AND EXISTS (SELECT 1 FROM lessons le WHERE le.teacher_id = t.id AND le.lesson_date >= current_date - 14
                 AND le.lesson_date < current_date);

-- [П, М] Clarity of rights: manual fixes of roles and teacher links, by month.
CREATE VIEW m_access_fixes AS
SELECT date_trunc('month', changed_at)::date AS month,
       count(*) FILTER (WHERE table_name = 'user_roles') AS role_changes,
       count(*) FILTER (WHERE table_name = 'teachers'
                          AND new_value ->> '_reason' IS DISTINCT FROM 'auto_link'
                          AND old_value ->> 'user_id' IS DISTINCT FROM new_value ->> 'user_id') AS manual_links
  FROM audit_log
 WHERE table_name IN ('user_roles', 'teachers')
 GROUP BY 1;
