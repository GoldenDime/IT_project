-- +goose Up
SET search_path = mai, pg_catalog;

-- Only the times at which an enrolled student was active are exposed.
-- A later transfer changes the group, not the date of first enrolment.
CREATE VIEW m_student_active_intervals AS
WITH enrolments AS (
    SELECT record_id::bigint AS student_id, min(changed_at) AS enrolled_at
    FROM audit_log
    WHERE table_name = 'students' AND old_value IS NULL AND new_value IS NOT NULL
    GROUP BY record_id
), changes AS (
    SELECT e.student_id, e.enrolled_at, l.changed_at,
           (l.new_value ->> 'is_active')::boolean AS is_active,
           lead(l.changed_at) OVER (PARTITION BY e.student_id ORDER BY l.changed_at, l.id) AS ends_at
    FROM enrolments e
    JOIN audit_log l ON l.table_name = 'users' AND l.record_id = e.student_id::text
    WHERE l.new_value IS NOT NULL
      AND l.new_value -> 'is_active' IS DISTINCT FROM l.old_value -> 'is_active'
)
SELECT student_id, greatest(changed_at, enrolled_at) AS starts_at, ends_at
FROM changes
WHERE is_active AND (ends_at IS NULL OR ends_at > greatest(changed_at, enrolled_at));

-- Report accounts do not receive pickup codes, personal names or email addresses.
CREATE VIEW m_paid_order_dates AS
SELECT o.student_id, o.created_at AS placed_at, c.occurred_at AS cancelled_at
FROM orders o
JOIN operations op ON op.order_id = o.id AND op.type = 'order_purchase'
LEFT JOIN order_events c ON c.order_id = o.id AND c.event_type = 'cancelled'
WHERE EXISTS (SELECT FROM ledger le WHERE le.operation_id = op.id AND le.amount < 0);

-- Assign the issue and the return to their own months. Preserve the existing
-- contract and report grants, including negative net units in a later month.
CREATE OR REPLACE VIEW m_sales_by_product AS
SELECT date_trunc('month', e.occurred_at AT TIME ZONE 'Europe/Moscow')::date AS month,
       p.id AS product_id, p.name,
       count(*) FILTER (WHERE e.event_type = 'issued') AS issued,
       count(*) FILTER (WHERE e.event_type = 'returned') AS returned,
       sum(CASE WHEN e.event_type = 'issued' THEN 1 ELSE -1 END) AS net_sold,
       sum(CASE WHEN e.event_type = 'issued' THEN o.purchase_price ELSE -o.purchase_price END) AS net_points
FROM order_events e
JOIN orders o ON o.id = e.order_id
JOIN products p ON p.id = o.product_id
WHERE e.event_type IN ('issued', 'returned')
GROUP BY 1, p.id, p.name;

GRANT SELECT ON m_student_active_intervals, m_paid_order_dates TO mai_report, mai_app;
