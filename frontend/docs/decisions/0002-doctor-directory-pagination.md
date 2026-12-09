# Doctor directory pagination and tenant scope

## Decision

The doctor directory loads one page at a time from `GET /api/v1/admin/doctors`. It requests 21 records, renders at most 20, and uses the extra record only to decide whether the Next button is available. Search and active-status filters are sent to the API; search input is debounced to avoid a request for every keystroke.

The client does not send a clinic identifier. The backend derives clinic scope from the authenticated user and applies tenant scope to clinic-owned ORM reads and writes. This keeps clinic boundaries enforced by the server rather than browser state.

## Rationale

- Keep the initial response small for slow mobile connections.
- Avoid fetching every doctor profile to filter in the browser.
- Keep the same tenant ownership rule across list, status updates, and creation.
- Preserve keyboard access and explicit loading, error, and empty states.

## Trade-offs

The current list API returns an array without a total count, so the screen reports the visible page count rather than claiming a clinic-wide total. A future API may return `{ items, total, limit, offset }` if product requirements need exact totals.
