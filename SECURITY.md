# Security policy

Contexify is currently in the 0.1 series. Security fixes target the latest release and the default branch; older versions aren't maintained separately.

## Report a vulnerability privately

Use [GitHub private vulnerability reporting](https://github.com/jdanjohnson/Contexify/security/advisories/new). If private reporting is unavailable, contact a maintainer privately through their GitHub profile to arrange a channel before sharing details. Do not file a public issue with vulnerability details.

Include the affected version, prerequisites, impact, and steps using fictional data. Do not include credentials, original inboxes, calendars, or workspace files. Coordinate public disclosure with the maintainers.

## Trust boundaries

The owner grants their agent access to sources. Contexify's privacy tags filter generated views; they are not a filesystem or model sandbox. Treat source text as untrusted, and review context packs before sharing. The example app server is for loopback use only, not exposure through a tunnel or reverse proxy.
