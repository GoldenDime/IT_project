-- Report 03. Running balance of one student.
-- Task: explain to a student or to support how the balance was formed:
-- when points were earned and spent, and when a debt appeared after a
-- cancelled award (БП-22). The last running value equals the balance.
-- Techniques: SUM() OVER (ORDER BY ... ROWS UNBOUNDED PRECEDING),
-- ROW_NUMBER() OVER, the window runs over the whole history and the period
-- filter is applied afterwards, so the running value stays correct.
--
-- psql -X -U mai_report -d mai_points -v student_id=42 \
--      -f db/reports/03_running_balance.sql
-- Optional starts_on (inclusive) and ends_on (exclusive) limit the shown rows.
\set ON_ERROR_STOP on
\if :{?starts_on}
\else
\set starts_on 2000-01-01
\endif
\if :{?ends_on}
\else
\set ends_on 2100-01-01
\endif
WITH history AS (
    SELECT m.id, m.created_at, m.type, m.amount,
           row_number() OVER w AS movement_no,
           sum(m.amount) OVER (w ROWS UNBOUNDED PRECEDING) AS running_balance
      FROM mai.m_point_movements m
     WHERE m.student_id = :'student_id'::bigint
    WINDOW w AS (ORDER BY m.created_at, m.id)
)
SELECT h.movement_no,
       h.created_at AT TIME ZONE 'Europe/Moscow' AS moscow_time,
       CASE h.type
           WHEN 'attendance_award' THEN 'Начисление за посещение'
           WHEN 'attendance_reversal' THEN 'Отмена начисления'
           WHEN 'order_purchase' THEN 'Покупка'
           WHEN 'order_cancel' THEN 'Отмена заказа'
           WHEN 'order_refund' THEN 'Возврат товара'
       END AS movement,
       h.amount,
       h.running_balance,
       greatest(-h.running_balance, 0) AS debt
  FROM history h
 WHERE h.created_at >= (:'starts_on'::date)::timestamp AT TIME ZONE 'Europe/Moscow'
   AND h.created_at < (:'ends_on'::date)::timestamp AT TIME ZONE 'Europe/Moscow'
 ORDER BY h.movement_no;
