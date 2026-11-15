-- Technical bootstrap under a personal LOGIN member of mai_admin.
-- psql -v user_id=42 -v ON_ERROR_STOP=1 -f db/admin/bootstrap_admin.sql
-- The existing account must already have completed registration/onboarding.
\set ON_ERROR_STOP on
BEGIN;
SELECT id FROM mai.users
 WHERE id = :'user_id'::bigint AND is_active
   AND NOT must_change_password AND consent_at IS NOT NULL
 \gset bootstrap_
SELECT set_config('app.reason', 'bootstrap_admin', true);
INSERT INTO mai.user_roles(user_id, role_id)
SELECT :bootstrap_id, id FROM mai.roles WHERE code = 'admin'
ON CONFLICT DO NOTHING;
COMMIT;
