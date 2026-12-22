# Security boundaries

## Decision

The API enforces roles and clinic ownership. PostgreSQL row policies provide an additional boundary. Shared request counters protect authentication and AI endpoints. Public email and OTP requests can require server-verified Turnstile challenges.

## Consequences

The request-counter migration must run before the new API is deployed. Production CORS accepts explicit HTTPS origins only. The API must use a database role without superuser or BYPASSRLS privileges. Proxy trust and provider configuration require validation in staging.

The browser currently holds bearer tokens in session storage. The frontend content security policy reduces script injection exposure. A future cookie-based session design needs a coordinated cross-origin and CSRF migration.
