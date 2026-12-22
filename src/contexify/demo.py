"""Replay a fictional backfill, new request, and owner correction without a model."""

from datetime import date

from .search import Index
from .setup import init_workspace
from .workspace import atomic_write, documents, dumps, rebuild


def demo(workspace):
    if workspace.exists() and (not workspace.is_dir() or any(workspace.iterdir())):
        raise ValueError("choose a fresh workspace for the demo")
    init_workspace(workspace)
    dana = "Dana (Northside Dental)"
    data = {"sources": [], "observations": [], "touches": []}
    stages = []
    for key, day, kind, text, observations in (
        ("call", "2030-05-15", "meeting", "Dana might want the proposal Friday. I moved another call to the morning.",
         [(dana, "proposal deadline", "2030-05-17", "request", False),
          ("owner", "scheduling preference", "May prefer morning client calls", "fact", False)]),
        ("email", "2030-05-16", "email", "Dana asked for the proposal by Friday.",
         [(dana, "proposal deadline", "2030-05-17", "request", True)]),
        ("correction", "2030-05-17", "owner", "Dana needs the proposal for two locations by Monday.",
         [(dana, "proposal deadline", "2030-05-20", "request", True),
          (dana, "proposal scope", "Two locations", "request", True)]),
    ):
        data["sources"].append({"id": key, "observed": day, "kind": kind, "text": text})
        for subject, field, value, claim_kind, direct in observations:
            data["observations"].append({"subject": subject, "field": field, "value": value,
                                         "source": key, "kind": claim_kind, "direct": direct})
        if key != "correction":
            data["touches"].append({"person": dana, "source": key, "subject": "Proposal",
                                    "channel": kind, "direction": "meeting" if key == "call" else "in"})
        view = rebuild(workspace, data, as_of=date.fromisoformat(day))
        current = next(row for row in view["claims"] if row["field"] == "proposal deadline"
                       and row["state"] != "superseded")
        stages.append({"stage": key, "deadline": current["value"], "state": current["state"]})
    atomic_write(workspace / "inputs" / "demo.json", dumps(data))
    with Index(documents(view)) as index:
        recalled = next(doc.text for doc, _ in index.query("Dana proposal") if "owner-confirmed" in doc.text)
    return {"stages": stages, "recall": recalled, "artifacts": str((workspace / "artifacts").resolve()),
            "pack": str((workspace / "exports" / "context.md").resolve())}
