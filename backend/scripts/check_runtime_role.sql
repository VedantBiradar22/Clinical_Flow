-- Read-only checks. Run as the actual runtime login, after migrations.
SELECT current_user, session_user, rolsuper, rolcreaterole, rolcreatedb,
       rolreplication, rolbypassrls
FROM pg_roles WHERE rolname = current_user;

SELECT parent.rolname AS granted_role
FROM pg_auth_members m
JOIN pg_roles parent ON parent.oid = m.roleid
JOIN pg_roles member ON member.oid = m.member
WHERE member.rolname = current_user;

SELECT has_schema_privilege(current_user, 'public', 'CREATE') AS can_create_in_public;

SELECT c.relname, c.relrowsecurity AS rls_enabled,
       c.relforcerowsecurity AS rls_forced, pg_get_userbyid(c.relowner) AS owner
FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'public' AND c.relkind = 'r'
  AND c.relname IN ('users', 'doctor_profiles', 'doctor_availability', 'appointments',
                    'clinical_notes', 'pending_registrations', 'audit_events', 'clinic_invitations')
ORDER BY c.relname;

SELECT has_table_privilege(current_user, 'audit_events', 'UPDATE') AS can_update_audit,
       has_table_privilege(current_user, 'audit_events', 'DELETE') AS can_delete_audit,
       has_table_privilege(current_user, 'platform_audit_events', 'UPDATE') AS can_update_platform_audit,
       has_table_privilege(current_user, 'platform_audit_events', 'DELETE') AS can_delete_platform_audit,
       has_table_privilege(current_user, 'request_limits', 'INSERT') AS can_insert_limits;

SELECT has_table_privilege(current_user, 'platform_admins', 'INSERT,UPDATE,DELETE,TRUNCATE') AS can_mutate_platform_admins;
