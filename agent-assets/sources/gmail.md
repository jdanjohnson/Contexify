# Gmail

If the agent already has Gmail access, ask for the mailbox scope and time window; limit reads to those messages. Use a stable message ID and the original date and link. Never grant mail, sending or deletion permissions on behalf of the owner.

For a local Gmail Takeout export, select the permitted labels before export, then run `contexify ingest PATH.mbox --output WORKSPACE/inputs/raw.json` or pass one or more permitted `.eml` files. The importer keeps headers and plain-text message bodies, not HTML or attachments. Check recipient and visibility before converting correspondence to observations; a forward is not independent support.
