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
-- The calculation lives in the DBMS function mai.semester_report.
-- It raises SQLSTATE 22023 for invalid bounds or baseline counts.
SELECT * FROM mai.semester_report(
    :'starts_on'::date, :'ends_on'::date,
    nullif(:'group_id'::integer, 0),
    nullif(:'baseline_present', '')::bigint,
    nullif(:'baseline_marks', '')::bigint)
\g
\if :{?save_result}
\gset :save_result
\endif
