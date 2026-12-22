# Contributing to Contexify

Use Python 3.10 or newer. From a clone:

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[search]'
python -m pip install 'ruff>=0.11,<1' 'build>=1.2,<2' 'twine>=6,<7'
ruff check .
python -m unittest discover -s tests -v
python -m build
python -m twine check --strict dist/*
```

The tests and `contexify demo` run offline. Keep fixture records fictional and avoid checking in inboxes, calendars, credentials, or generated personal workspaces. Test new rules against corrections, conflicts, and restricted evidence where relevant. Skills and templates live in [`agent-assets/`](agent-assets/).

For bug reports, include a small fictional fixture, the command that reproduces the issue, and what you expected to happen. Keep paid benchmark runs separate from tests and do not treat historical scores as results for a changed system.

Follow the [Code of Conduct](CODE_OF_CONDUCT.md). For vulnerabilities, follow [SECURITY.md](SECURITY.md) instead of opening an issue.

## Releases (maintainers)

1. Reserve the PyPI project name and register a [Trusted Publisher](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/) for owner `jdanjohnson`, repository `contexify`, workflow `release.yml`, and environment `pypi`. For a first release, use PyPI's pending publisher setup. If the name is unavailable, resolve ownership or rename before tagging.
2. Create the GitHub `pypi` environment and configure appropriate protections (such as approval and release-tag restrictions). The workflow requests a short-lived token; do not add a PyPI API key.
3. Update the version in `pyproject.toml` and [CHANGELOG.md](CHANGELOG.md), and verify CI on the commit. Push a matching tag such as `v0.1.0` only when ready to publish. The tag workflow validates the version, runs tests, checks both distributions, and then publishes through the protected environment.
