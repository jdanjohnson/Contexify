# Consolidate memory

Compare new proposals with earlier ones. Use the same subject, field and value for equivalent evidence. Use different values under the same field when sources disagree; don't silently resolve the disagreement. A forward or recap of the same underlying observation doesn't count independently. Two independent supporting observations can support a descriptive fact; commitments require direct evidence. Only explicit owner instructions confirm or correct a claim.

Keep relationship evidence, open follow-ups, business facts and owner preferences separate. Expire time-sensitive plans. Preserve labels when using or exporting any claim.

Before rebuilding, run `contexify check-freshness --workspace WORKSPACE --input WORKSPACE/inputs/proposals.json --as-of YYYY-MM-DD` if a prior build exists. Re-read changed evidence and update its proposals; do not treat the freshness warning as proof that a claim is false. Set plan expirations only when the source justifies them.

Run `contexify build --workspace WORKSPACE --input WORKSPACE/inputs/proposals.json --as-of YYYY-MM-DD`. Read the generated relationship map and open follow-ups first, then business dossiers and the owner profile. Report unresolved conflicts; don't hand-edit scores or claim states in the generated files.
