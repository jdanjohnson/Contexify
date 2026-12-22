# Google Calendar

Use calendars the owner explicitly selects. If using the agent's Calendar access, read only the agreed date window and keep the event ID and link. A calendar event is evidence of a booking, not proof of attendance.

For a local export, unzip it first and run `contexify ingest PATH.ics --output WORKSPACE/inputs/raw.json` on the permitted calendar files. The importer reads event metadata and text, normalizes standard time zones, and retains recurrence rules without expanding them. Floating times are interpreted as UTC; check such imports before deriving deadlines or interactions. Skip private event descriptions unless explicitly authorized.
