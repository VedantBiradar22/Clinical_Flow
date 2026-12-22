# Patient appointment changes

Patients can cancel or reschedule their own future booked or confirmed appointments. Rescheduling retains the clinician and reference. Visits already checked in or further along require the clinic team to manage them.

The API checks patient ownership and clinic scope, locks the clinician before changing a visit, and checks availability again before accepting a new time. Cancellation retains the record and releases its slot. A partial unique index protects active slots while permitting a cancelled slot to be reused. Changes create audit events and are rate limited.

Revision `f24a9c71d083` replaces the previous unique constraint. Apply it with the migration role before deploying the API. A downgrade is refused if a cancelled slot has since been reused, because the old constraint would reject the data. Review the release and rollback plan before applying it to a shared database.
