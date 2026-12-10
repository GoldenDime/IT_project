-- Report 02. Attendance dynamics month over month.
-- Task: does attendance grow after the points system started, overall and
-- in each group? The row "Все группы" shows the university trend.
-- Techniques: GROUP BY GROUPING SETS (group and total in one pass),
-- LAG() OVER (PARTITION BY ... ORDER BY month) for the previous month.
--
-- psql -X -U mai_report -d mai_points -v starts_on=2026-09-01 -v ends_on=2027-02-01 \
--      -f db/reports/02_attendance_month_over_month.sql
-- starts_on is inclusive, ends_on is exclusive. Without dates the whole history is used.
-- The previous month is the previous month with marks in the same group.
\set ON_ERROR_STOP on
\if :{?starts_on}
\else
\set starts_on 2000-01-01
\endif
\if :{?ends_on}
\else
\set ends_on 2100-01-01
\endif
WITH monthly AS (
    SELECT f.group_id, f.month,
           count(*) AS marks,
           count(*) FILTER (WHERE f.status = 'present')::numeric / count(*) AS rate
      FROM mai.m_attendance_facts f
     WHERE f.lesson_date >= :'starts_on'::date AND f.lesson_date < :'ends_on'::date
     GROUP BY GROUPING SETS ((f.group_id, f.month), (f.month))
), with_previous AS (
    SELECT m.*,
           lag(m.month) OVER w AS previous_month,
           lag(m.rate) OVER w AS previous_rate
      FROM monthly m
    WINDOW w AS (PARTITION BY m.group_id ORDER BY m.month)
)
SELECT coalesce(g.number, 'Все группы') AS group_number,
       p.month,
       p.marks,
       round(100 * p.rate, 1) AS rate_pct,
       p.previous_month,
       round(100 * p.previous_rate, 1) AS previous_rate_pct,
       round(100 * (p.rate - p.previous_rate), 1) AS change_pp
  FROM with_previous p
  LEFT JOIN mai.m_groups g ON g.id = p.group_id
 ORDER BY p.group_id IS NOT NULL, g.number, p.month;
