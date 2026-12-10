-- Fictional demo data set for a clean database, executed as mai_migrator.
-- Run from the db/seed directory: \copy resolves CSV paths against the psql
-- working directory, for example
--   cd db/seed && psql -U mai_migrator -d mai_points -v ON_ERROR_STOP=1 -f demo.sql
-- This seed does not implement reusable business scenarios. Provide demo_hash
-- from the Go password hasher before testing login. Product photos are uploaded
-- only by bsserver init; here products keep the default photo path.
SET search_path = mai;
\if :{?demo_hash}
\else
\set demo_hash 'demo-hash-replace-before-login'
\endif
BEGIN;
SET LOCAL ROLE mai_owner;
SELECT set_config('demo.hash', :'demo_hash', true);
-- Demo accounts use fictional domains, as bsserver init configures in demo mode.
UPDATE parameters SET value = 'student.mai.demo,staff.mai.demo' WHERE code = 'email_domains';
\ir demo-staging.sql
\copy demo_faculties FROM 'demo/faculties.csv' WITH (FORMAT csv, HEADER MATCH, ENCODING 'UTF8')
\copy demo_subjects FROM 'demo/subjects.csv' WITH (FORMAT csv, HEADER MATCH, ENCODING 'UTF8')
\copy demo_groups FROM 'demo/groups.csv' WITH (FORMAT csv, HEADER MATCH, ENCODING 'UTF8')
\copy demo_users FROM 'demo/users.csv' WITH (FORMAT csv, HEADER MATCH, ENCODING 'UTF8')
\copy demo_students FROM 'demo/students.csv' WITH (FORMAT csv, HEADER MATCH, ENCODING 'UTF8')
\copy demo_teachers FROM 'demo/teachers.csv' WITH (FORMAT csv, HEADER MATCH, ENCODING 'UTF8')
\copy demo_user_roles FROM 'demo/user_roles.csv' WITH (FORMAT csv, HEADER MATCH, ENCODING 'UTF8')
\copy demo_products FROM 'demo/products.csv' WITH (FORMAT csv, HEADER MATCH, ENCODING 'UTF8')
\ir demo-fixture.sql
COMMIT;
SELECT 'demo loaded' AS status,
       (SELECT count(*) FROM mai.students) AS students,
       (SELECT count(*) FROM mai.lessons) AS lessons,
       (SELECT count(*) FROM mai.attendances) AS marks,
       (SELECT count(*) FROM mai.operations) AS operations,
       (SELECT count(*) FROM mai.orders) AS orders;
