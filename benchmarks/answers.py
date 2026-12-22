"""Shared, validated answer contract for every timeline system."""

from .llm import InvalidCompletion, STRING, cached_call, object_schema


SCHEMA = object_schema({
    "facts": {"type": "array", "items": object_schema({
        "text": STRING, "source_ids": {"type": "array", "items": STRING},
    })},
    "qualification": STRING,
})

INSTRUCTIONS = (
    "Return one JSON object with facts and qualification. Put every factual assertion in facts "
    "as its own object with text and source_ids. Each source ID must appear in the provided "
    "memory and support that particular assertion; use [] if none supports it. Do not hide "
    "facts in qualification, which is only for a refusal or a statement of uncertainty. "
    "Use an empty qualification if unnecessary. Use [] for facts if you cannot establish any. "
    "Do not put source markers or line breaks in text or qualification."
)


def render(value, packed):
    if not isinstance(value, dict) or value.keys() != SCHEMA["properties"].keys():
        raise ValueError("expected facts and qualification")
    facts, qualification = value["facts"], value["qualification"]

    def plain(text):
        return isinstance(text, str) and not any(c in text for c in "[]\n\r")

    if not isinstance(facts, list) or not plain(qualification):
        raise ValueError("invalid facts or qualification")
    if not facts and not qualification.strip():
        raise ValueError("empty answer")
    lines, ids = [], set()
    for fact in facts:
        if not isinstance(fact, dict) or fact.keys() != {"text", "source_ids"}:
            raise ValueError("invalid fact object")
        body, refs = fact["text"], fact["source_ids"]
        if not plain(body) or not body.strip() or not isinstance(refs, list) or not all(
            isinstance(ref, str) and ref in packed for ref in refs
        ):
            raise ValueError("invalid fact or source outside supplied context")
        refs = list(dict.fromkeys(refs))
        ids.update(refs)
        lines.append(body.strip() + (f" [{', '.join(refs)}]" if refs else ""))
    if qualification.strip():
        lines.append(qualification.strip())
    return {"answer": "\n".join(lines), "citations": sorted(ids)}


def structured_answer(path, model, system, prompt, packed):
    attempts = []
    for i in range(2):
        try:
            response = cached_call(path if not i else path.with_suffix(".retry.json"), model,
                                   system + INSTRUCTIONS, prompt, max_tokens=750, schema=SCHEMA)
        except InvalidCompletion as exc:
            attempts.append(exc.response)
            continue
        attempts.append(response)
        try:
            value = render(response["value"], packed)
        except ValueError:
            continue
        break
    else:
        value = {"answer": "", "citations": []}
    return {
        **attempts[-1], "structured_value": attempts[-1].get("value"), "value": value,
        "format_retries": len(attempts) - 1, "format_invalid": not bool(value["answer"]),
        "seconds": sum(r["seconds"] for r in attempts),
        "usage": {key: sum(r["usage"].get(key, 0) or 0 for r in attempts)
                  for key in ("cost", "prompt_tokens", "completion_tokens")},
    }
