# Automatic workflow refresh

Successful API writes broadcast a payload-free invalidation signal to other tabs. Each tab reloads its own authorized data. Read-only dashboards, queues, patient history and records refresh on that signal, focus, reconnection and every 15 seconds for changes from other devices. Background loads retain existing content. Clinical note editors are deliberately excluded so polling cannot overwrite unsaved observations.

Current Appointment prioritizes consultation, waiting and checked-in visits, then the nearest future booking. Expired bookings and terminal statuses are excluded. No schema or authorization changes are needed.
