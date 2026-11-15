-- +goose Up
-- PostgreSQL technical layer for Go business services.
-- Fresh installation under mai_owner. See db/README.md.
SET search_path = mai, pg_catalog;
REVOKE ALL ON ALL TABLES IN SCHEMA mai FROM PUBLIC;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA mai FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA mai FROM PUBLIC;
GRANT USAGE ON SCHEMA mai TO mai_app, mai_admin, mai_report;
GRANT SELECT ON ALL TABLES IN SCHEMA mai TO mai_app;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA mai TO mai_app;

-- Shared Go services perform business DML in their own transaction.
GRANT INSERT, UPDATE ON users, students, teachers, products, parameters, groups, faculties, subjects TO mai_app;
GRANT INSERT, DELETE ON user_roles TO mai_app;
GRANT INSERT, UPDATE, DELETE ON sessions, auth_codes TO mai_app;
GRANT INSERT ON balances, attendances, orders, order_events, ledger TO mai_app;
GRANT UPDATE(status, marked_at) ON attendances TO mai_app;
GRANT UPDATE(attendance_submitted_at, attendance_version) ON lessons TO mai_app;
GRANT INSERT(lesson_date, kind, room, mai_code, teacher_id, subject_id, slot_no,
             attendance_submitted_at, attendance_version) ON lessons TO mai_app;
GRANT INSERT ON lesson_groups TO mai_app;
GRANT INSERT(type, student_id, attendance_id, order_id, user_id, idempotency_key,
             original_operation_id, created_at) ON operations TO mai_app;
-- Reconciliation uses this update under the same balances lock as posting.
GRANT UPDATE(value, updated_at, checked_at) ON balances TO mai_app;

-- Personal technical operator. Business administration uses the HTTP admin API.
GRANT SELECT ON users, roles, user_roles, audit_log TO mai_admin;
GRANT INSERT, DELETE ON user_roles TO mai_admin;
GRANT SELECT ON m_attendance_facts, m_attendance_by_group_month, m_chronic_absentees, m_attendance_by_slot,
    m_parameter_changes, m_marking_quality, m_points_flow, m_purchasers, m_pickup_time, m_sales_by_product,
    m_assortment, m_balance_mismatches, m_marking_discipline, m_active_teachers, m_access_fixes TO mai_report;
ALTER DEFAULT PRIVILEGES FOR ROLE mai_owner IN SCHEMA mai REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;
