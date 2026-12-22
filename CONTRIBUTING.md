# Contributing to Contexify

Use Python 3.10 or newer. From a clone:

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[search]'
python -m unittest discover -s tests -v
```

The tests and `contexify demo` run offline. Keep fixture records fictional and avoid checking in inboxes, calendars, credentials, or generated personal workspaces. Test new rules against corrections, conflicts, and restricted evidence where relevant. Skills and templates live in `src/contexify/agent_assets/`.

For bug reports, include a small fictional fixture, the command that reproduces the issue, and what you expected to happen. Keep paid benchmark runs separate from tests and do not treat historical scores as results for a changed system.
