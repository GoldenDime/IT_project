-- Fictional fixture snapshots for a clean database, executed as mai_migrator.
-- This seed does not implement reusable business scenarios.
-- Provide demo_hash from the Go password hasher before testing login.
SET search_path = mai;
\if :{?demo_hash}
\else
\set demo_hash 'demo-hash-replace-before-login'
\endif
BEGIN;
SET LOCAL ROLE mai_owner;
SELECT set_config('demo.hash', :'demo_hash', true);
\ir demo-fixture.sql
COMMIT;
SELECT 'demo loaded' AS status,
       (SELECT count(*) FROM mai.students) AS students,
       (SELECT count(*) FROM mai.lessons) AS lessons,
       (SELECT count(*) FROM mai.operations) AS operations;
