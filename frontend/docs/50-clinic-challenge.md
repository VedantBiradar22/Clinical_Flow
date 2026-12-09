# ClinicFlow: 50-clinic readiness contract

The frontend screens are being completed before database integration. The requirements below are acceptance criteria for the backend and end-to-end phase; a frontend-only build cannot prove tenant isolation or audit integrity.

## Tenant isolation

- Resolve the active clinic from the authenticated user's verified membership on the server. Never trust a clinic ID from a URL, form, header, or browser storage.
- Add a non-null `clinic_id` foreign key to every clinic-owned record, including patients, staff memberships, appointments, queue entries, clinical notes, and audit events.
- Scope every repository read, update, delete, and nested lookup to the server-derived clinic. Enforce staff role and clinic membership on every protected endpoint.
- Keep demo fixtures out of authenticated sessions and production builds. The staff and patient directory pages currently show fictional records only when there is no access token; authenticated views remain empty until tenant-scoped APIs are wired.

## Roles and audit trail

- Enforce role policies on the backend: patient, doctor, receptionist, and clinic admin. A page guard is only a usability feature, never the authorization boundary.
- Record security-relevant actions in append-only audit events with clinic, actor, action, resource type and ID, timestamp, request ID, and outcome. Do not copy clinical note content or unnecessary patient identifiers into audit descriptions.
- Audit sign-in and access failures, staff changes, patient record access, appointment/queue changes, clinical note generation/review/approval, and permission changes.

## Acceptance tests

- Create clinics A and B with similarly named patients, staff, appointments, notes, and queue entries. Authenticate as each role in each clinic; verify list, detail, search, pagination, and counts never return the other clinic's records.
- Attempt cross-clinic read, update, and delete by changing IDs in path and body. Expect denial and an audit event; repeat for role-restricted actions.
- Verify audit events include the correct clinic and actor, cannot be edited or deleted through app APIs, and do not contain note text or secrets.
- Load seed datasets at 1, 10, and 50 clinics; measure key dashboard, queue, directory, appointment, and notes routes on a throttled 3G profile and a low-end mobile CPU. Target p95 under 2 seconds after navigation and keep list APIs paginated with bounded response sizes.

## Performance work in the frontend

- Screens are lazy-loaded so the initial route does not download every dashboard bundle.
- Large result sets must use server pagination, debounced search, and indexes on clinic plus common filter/sort columns. Avoid loading every clinic's records into the browser.
- Keep charts and non-critical panels below the primary queue/appointment content on mobile; render the first useful page before secondary data.
