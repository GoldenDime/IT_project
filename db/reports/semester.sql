-- psql -U mai_report -d mai_points -v starts_on=2026-09-01 -v ends_on=2027-02-01 -f db/reports/semester.sql
-- The upper date is exclusive. The optional group_id (=0 for all) filters
-- attendance by the group stored on each mark. The buyer metric is university-wide.
-- Optional baseline_present and baseline_marks use comparable counts supplied by the university.
-- If no baseline counts or a zero denominator are supplied, attendance_gain_pp is NULL.
\set ON_ERROR_STOP on
\if :{?group_id}
\else
\set group_id 0
\endif
\if :{?baseline_present}
\else
\set baseline_present ''
\endif
\if :{?baseline_marks}
\else
\set baseline_marks ''
\endif
SELECT :'starts_on'::date < :'ends_on'::date
   AND ( (:'baseline_present' = '' AND :'baseline_marks' = '')
      OR (nullif(:'baseline_present','')::bigint BETWEEN 0 AND nullif(:'baseline_marks','')::bigint) IS TRUE
   ) AS valid_period \gset
\if :valid_period
\else
DO $$ BEGIN RAISE EXCEPTION 'Invalid semester bounds or baseline counts'; END $$;
\endif
WITH bounds AS (
    SELECT :'starts_on'::date::timestamp AT TIME ZONE 'Europe/Moscow' AS starts_at,
           :'ends_on'::date::timestamp AT TIME ZONE 'Europe/Moscow' AS ends_at
), eligible AS (
    SELECT DISTINCT i.student_id
    FROM mai.m_student_active_intervals i CROSS JOIN bounds b
    WHERE i.starts_at < b.ends_at AND (i.ends_at IS NULL OR i.ends_at > b.starts_at)
), purchasers AS (
    SELECT DISTINCT p.student_id
    FROM mai.m_paid_order_dates p JOIN eligible e USING (student_id) CROSS JOIN bounds b
    WHERE p.placed_at >= b.starts_at AND p.placed_at < b.ends_at
      AND (p.cancelled_at IS NULL OR p.cancelled_at >= b.ends_at)
), purchases AS (
    SELECT count(*) AS eligible, count(p.student_id) AS buyers
    FROM eligible e LEFT JOIN purchasers p USING (student_id)
), attendance AS (
    SELECT count(*) AS marks, count(*) FILTER (WHERE status='present') AS present
    FROM mai.m_attendance_facts
    WHERE lesson_date >= :'starts_on'::date AND lesson_date < :'ends_on'::date
      AND (:'group_id'::integer = 0 OR group_id = :'group_id'::integer)
)
SELECT eligible, buyers, round(100.0 * buyers / nullif(eligible,0), 1) AS buyers_pct,
       marks, present, round(100.0 * present / nullif(marks,0), 1) AS attendance_pct,
       round(100.0 * present / nullif(marks,0)
             - 100.0 * nullif(:'baseline_present','')::bigint
               / nullif(nullif(:'baseline_marks','')::bigint,0), 1) AS attendance_gain_pp
FROM purchases CROSS JOIN attendance
\g
\if :{?save_result}
\gset :save_result
\endif
