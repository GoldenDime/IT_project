-- Report 01. Group ranking by attendance for a period.
-- Task: which groups attend best, and how far each one is from the average.
-- Used by the dean's office and the product owner to see where the points
-- system works and which groups to look at first.
-- Techniques: GROUP BY + HAVING (minimum sample), RANK() OVER, RANK() OVER
-- (PARTITION BY course), avg() OVER () as a window aggregate.
--
-- psql -X -U mai_report -d mai_points -v starts_on=2026-09-01 -v ends_on=2027-02-01 \
--      -v min_marks=20 -f db/reports/01_group_attendance_rank.sql
-- starts_on is inclusive, ends_on is exclusive. Without dates the whole history is used.
-- min_marks (default 20) removes groups with too few marks for a fair comparison.
\set ON_ERROR_STOP on
\if :{?starts_on}
\else
\set starts_on 2000-01-01
\endif
\if :{?ends_on}
\else
\set ends_on 2100-01-01
\endif
\if :{?min_marks}
\else
\set min_marks 20
\endif
WITH by_group AS (
    SELECT f.group_id,
           count(*) AS marks,
           count(*) FILTER (WHERE f.status = 'present') AS present,
           count(*) FILTER (WHERE f.status = 'present')::numeric / count(*) AS rate
      FROM mai.m_attendance_facts f
     WHERE f.lesson_date >= :'starts_on'::date AND f.lesson_date < :'ends_on'::date
     GROUP BY f.group_id
    HAVING count(*) >= :'min_marks'::integer
)
SELECT rank() OVER (ORDER BY b.rate DESC) AS place,
       rank() OVER (PARTITION BY g.course ORDER BY b.rate DESC) AS place_in_course,
       g.number AS group_number,
       g.course,
       b.marks,
       b.present,
       round(100 * b.rate, 1) AS rate_pct,
       round(100 * (b.rate - avg(b.rate) OVER ()), 1) AS vs_average_pp
  FROM by_group b
  JOIN mai.m_groups g ON g.id = b.group_id
 ORDER BY place, g.number;
