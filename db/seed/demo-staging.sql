-- Staging tables for the demo CSV files in db/seed/demo/ (one table per file).
-- Column names equal the CSV headers: COPY ... WITH (HEADER MATCH) rejects a
-- renamed or reordered column. COPY casts the typed columns and reports the
-- file line of a malformed value. No numeric IDs: rows reference each other by
-- natural keys (e-mail, group number, faculty code, role code).
-- The tables live only until the end of the loading transaction.
CREATE TEMP TABLE demo_faculties (
    name text NOT NULL,
    mai_code text NOT NULL
) ON COMMIT DROP;
CREATE TEMP TABLE demo_subjects (
    name text NOT NULL
) ON COMMIT DROP;
CREATE TEMP TABLE demo_groups (
    number text NOT NULL,
    course smallint NOT NULL,
    faculty_code text NOT NULL
) ON COMMIT DROP;
CREATE TEMP TABLE demo_users (
    email text NOT NULL,
    full_name text NOT NULL,
    must_change_password boolean NOT NULL
) ON COMMIT DROP;
CREATE TEMP TABLE demo_students (
    email text NOT NULL,
    group_number text NOT NULL
) ON COMMIT DROP;
-- email: contact from the schedule; user_email: the account linked by the
-- administrator. An empty user_email means the teacher has no linked account.
CREATE TEMP TABLE demo_teachers (
    mai_code text NOT NULL,
    full_name text NOT NULL,
    email text,
    user_email text
) ON COMMIT DROP;
CREATE TEMP TABLE demo_user_roles (
    email text NOT NULL,
    role_code text NOT NULL
) ON COMMIT DROP;
-- photo_file: a file in db/seed/demo/photos/, uploaded to object storage by bsserver init.
CREATE TEMP TABLE demo_products (
    name text NOT NULL,
    description text,
    price integer NOT NULL,
    stock integer NOT NULL,
    on_sale boolean NOT NULL,
    photo_file text
) ON COMMIT DROP;
