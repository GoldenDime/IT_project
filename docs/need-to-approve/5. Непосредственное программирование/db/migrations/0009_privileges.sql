-- 0009. Privileges (TS-5, FT-3, FT-6, FT-9). Principle: least privilege.
-- Money-like data (balances, point_movements, orders) is written only by
-- SECURITY DEFINER functions and triggers owned by mai_owner.
SET search_path = mai;

REVOKE ALL ON ALL TABLES    IN SCHEMA mai FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA mai FROM PUBLIC;
GRANT USAGE ON SCHEMA mai TO mai_app, mai_admin, mai_report;

-- Helper functions used inside views and triggers are callable by everyone
-- who can use the schema; state-changing functions are granted explicitly.
GRANT EXECUTE ON FUNCTION app_user_id(), is_privileged(), normalize_fio(text), msk(date, time),
    lock_at(date), academic_term(date), param_int(text), param_domains(), has_role(bigint, text),
    movement_student(point_movements)
    TO mai_app, mai_admin, mai_report;

-- Application server ---------------------------------------------------------
GRANT SELECT ON ALL TABLES IN SCHEMA mai TO mai_app;            -- incl. v_* and m_* views
GRANT INSERT ON users, students TO mai_app;                     -- registration, group choice
GRANT INSERT, UPDATE ON faculties, groups, subjects, lessons TO mai_app;   -- import upsert
GRANT INSERT, UPDATE (full_name, email, mai_code) ON teachers TO mai_app;  -- import, never user_id
GRANT DELETE ON lessons, lesson_groups TO mai_app;              -- import removes unmarked lessons
GRANT INSERT ON lesson_groups TO mai_app;
GRANT INSERT, UPDATE (status, marked_at) ON attendances TO mai_app;
GRANT INSERT, UPDATE ON products TO mai_app;                    -- catalogue (role shop checked by server)
GRANT INSERT ON order_events TO mai_app;                        -- issue, cancel, return
GRANT EXECUTE ON FUNCTION purchase(bigint, integer, text, uuid), reconcile_balances(),
    link_all_teachers() TO mai_app;
-- No privileges on: parameters, roles, user_roles, time_slots (read only);
-- balances, point_movements, orders (functions only); audit_log (read only).

-- DB administrator (FT-3, FT-4, FT-15, TS-2) ----------------------------------
GRANT SELECT ON ALL TABLES IN SCHEMA mai TO mai_admin;
GRANT INSERT, UPDATE ON parameters, roles, time_slots TO mai_admin;
GRANT INSERT, DELETE ON user_roles TO mai_admin;                -- grant / revoke a role
GRANT UPDATE (is_active, full_name) ON users TO mai_admin;      -- deactivation, typo fix
GRANT UPDATE (group_id) ON students TO mai_admin;               -- change of group
GRANT INSERT, UPDATE ON faculties, groups, subjects, lessons, teachers TO mai_admin;
GRANT INSERT, DELETE ON lesson_groups TO mai_admin;
GRANT DELETE ON lessons TO mai_admin;
GRANT INSERT, UPDATE (status, marked_at) ON attendances TO mai_admin;  -- corrections after midnight
GRANT INSERT ON order_events TO mai_admin;
GRANT INSERT, UPDATE ON products TO mai_admin;
GRANT EXECUTE ON FUNCTION purchase(bigint, integer, text, uuid), reconcile_balances(),
    link_all_teachers(), link_teacher(bigint) TO mai_admin;

-- Reports ---------------------------------------------------------------------
GRANT SELECT ON m_attendance_facts, m_attendance_by_group_month, m_chronic_absentees,
    m_attendance_by_slot, m_parameter_changes, m_marking_quality, m_points_flow, m_purchasers,
    m_pickup_time, m_sales_by_product, m_assortment, m_balance_mismatches,
    m_marking_discipline, m_active_teachers, m_access_fixes TO mai_report;

-- Objects created by later migrations get the same defaults.
ALTER DEFAULT PRIVILEGES FOR ROLE mai_owner IN SCHEMA mai REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;
