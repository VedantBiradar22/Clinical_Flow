-- Run after migrations as the database owner. Create clinicflow_app separately
-- with LOGIN, NOSUPERUSER, NOCREATEDB, NOCREATEROLE, NOREPLICATION, NOBYPASSRLS.
-- Keep its password in the hosting secret manager. Review existing memberships first.
GRANT USAGE ON SCHEMA public TO clinicflow_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON
    clinics, users, doctor_profiles, doctor_availability, appointments,
    clinical_notes, pending_registrations, clinic_invitations,
    email_otp_challenges, platform_admins, request_limits
TO clinicflow_app;
GRANT SELECT, INSERT ON audit_events, platform_audit_events TO clinicflow_app;
REVOKE UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER ON audit_events, platform_audit_events FROM clinicflow_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO clinicflow_app;
