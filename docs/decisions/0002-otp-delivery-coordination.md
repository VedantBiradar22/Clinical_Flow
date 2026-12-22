# Coordinate verification code delivery

## Decision

Use a nonblocking PostgreSQL transaction advisory lock for each OTP purpose and
hashed recipient before checking the resend limit and sending a code. Hold the
lock through challenge storage and commit. Registration also locks both contact
identifiers before replacing a pending registration.

## Consequences

Concurrent requests across API instances cannot send the same purpose's code
simultaneously. PostgreSQL releases the lock when the transaction ends. SQLite
is intended for local development and does not provide this coordination.

Delivery still depends on the external provider and a successful database
commit. A provider accepting a message followed by a database failure can leave
an unusable code. Durable delivery would require an outbox and provider
idempotency support. The current provider calls have bounded timeouts.

See [PostgreSQL advisory lock functions](https://www.postgresql.org/docs/current/functions-admin.html).
