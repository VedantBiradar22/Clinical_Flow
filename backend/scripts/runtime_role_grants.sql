-- Run after migrations as the database owner. Create clinicflow_app separately
-- with LOGIN, NOSUPERUSER, NOCREATEDB, NOCREATEROLE, NOREPLICATION, NOBYPASSRLS.
-- Keep its password in the hosting secret manager. Review existing memberships first.
BEGIN;
GRANT USAGE ON SCHEMA public TO clinicflow_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON
    clinics, users, doctor_profiles, doctor_availability, appointments,
    clinical_notes, pending_registrations, clinic_invitations,
    email_otp_challenges, request_limits
TO clinicflow_app;
GRANT SELECT ON platform_admins TO clinicflow_app;
REVOKE INSERT, UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER ON platform_admins FROM clinicflow_app;
GRANT SELECT, INSERT ON audit_events, platform_audit_events TO clinicflow_app;
REVOKE UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER ON audit_events, platform_audit_events FROM clinicflow_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO clinicflow_app;

-- Fail the release if inherited or ownership privileges still permit audit edits.
DO $$
BEGIN
    IF has_table_privilege('clinicflow_app', 'platform_admins', 'INSERT,UPDATE,DELETE,TRUNCATE') THEN
        RAISE EXCEPTION 'Runtime role retains platform administrator mutation privileges';
    END IF;
    IF has_table_privilege('clinicflow_app', 'audit_events', 'UPDATE,DELETE,TRUNCATE')
       OR has_table_privilege('clinicflow_app', 'platform_audit_events', 'UPDATE,DELETE,TRUNCATE') THEN
        RAISE EXCEPTION 'Runtime role retains audit mutation privileges; review ownership and inherited grants';
    END IF;
END
$$;
COMMIT;
