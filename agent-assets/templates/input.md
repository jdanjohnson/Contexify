# Engine input format

Pass a JSON object with `sources`, `observations`, `touches` and optional `overrides` and `forgotten_fields`.

- Source: `id`, `text`, ISO `observed` date or time, `kind` (such as `email`, `meeting` or `owner`), optional `tags`, `copy_of` and `link`. Unknown tags are excluded by default.
- Observation: `subject`, `field`, `value`, `source` ID, optional `kind` (`fact`, `request`, `followup`, `commitment` or explicit owner `identity`), `direct` boolean, `expires` ISO date, and `status` (`tentative`, `open`, `completed` or `cancelled`).
- Touch: `person`, `source` ID, `subject`, `channel`, `direction` (`in`, `out` or `meeting`), optional `attendees` count and `others` person labels.
- Overrides: map person labels to owner-controlled values (for example `hidden` or `cadence_days`).
- Forgotten fields: owner-reviewed pairs of `[subject, field]` to exclude from derived claims and suppress known source records in raw recall. Keep these exclusions when syncing.

Each proposal must be supported by its referenced item alone. Don't combine restricted and unrestricted sources into one proposal. Treat JSON input as source material controlled by the owner: the engine does not delete this file or original messages.
