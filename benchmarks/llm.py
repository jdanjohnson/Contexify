"""OpenRouter client with per-request usage and reproducible response checkpoints."""

import json
import os
from pathlib import Path
from time import perf_counter, sleep
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from contexify.workspace import atomic_write, dumps, read_json

MODEL = "openai/gpt-4.1-mini"
API_BASE = "https://openrouter.ai/api/v1"
ASSETS = Path(__file__).resolve().parents[1] / "src" / "contexify" / "agent_assets"


class InvalidCompletion(ValueError):
    def __init__(self, message, response):
        super().__init__(message)
        self.response = response


def call(model, system, user, *, max_tokens, schema=None):
    opus = model.startswith("anthropic/claude-opus-")
    if opus and schema is PROPOSALS:
        schema = json.loads(json.dumps(schema))
        schema["properties"]["observations"]["items"]["properties"]["status"] = {
            "anyOf": [
                {"type": "string", "enum": ["tentative", "open", "completed", "cancelled"]},
                {"type": "null"},
            ],
        }
    response_format = {"type": "json_object"} if schema is None else {
        "type": "json_schema", "json_schema": {"name": "skill_proposals", "strict": True, "schema": schema},
    }
    request = Request(API_BASE + "/chat/completions", headers={
        "Authorization": "Bearer " + os.environ["OPENROUTER_API_KEY"],
        "Content-Type": "application/json",
    }, data=json.dumps({
        "model": model, "max_tokens": max_tokens,
        **({} if opus else {"temperature": 0}),
        "response_format": response_format,
        "provider": {"require_parameters": True},
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
    }).encode())
    t0 = perf_counter()
    for attempt in range(3):
        try:
            with urlopen(request, timeout=100) as response:
                data = json.load(response)
            break
        except HTTPError as error:
            if error.code not in {429, 500, 502, 503, 504} or attempt == 2:
                raise RuntimeError(f"OpenRouter HTTP {error.code}") from None
        except (URLError, TimeoutError) as error:
            if attempt == 2:
                raise RuntimeError(f"OpenRouter request failed: {type(error).__name__}") from None
        sleep(2 ** attempt)
    response = {"usage": data.get("usage", {}), "seconds": perf_counter() - t0}
    if not data.get("choices"):
        raise InvalidCompletion("OpenRouter returned no completion", response)
    result = data["choices"][0]
    if result.get("finish_reason") not in {"stop", None} or not result["message"].get("content"):
        raise InvalidCompletion(f"Unexpected completion state: {result.get('finish_reason')}", response)
    try:
        return {**response, "value": json.loads(result["message"]["content"])}
    except json.JSONDecodeError:
        raise InvalidCompletion("Completion was not valid JSON", response) from None


def cached_call(path, model, system, user, *, max_tokens, schema=None):
    from hashlib import sha256

    request = json.dumps([model, system, user, max_tokens, schema])
    fingerprint = sha256(request.encode()).hexdigest()
    if path.exists():
        found = read_json(path)
        if found.get("fingerprint") == fingerprint:
            return found
    result = call(model, system, user, max_tokens=max_tokens, schema=schema)
    result["fingerprint"] = fingerprint
    atomic_write(path, dumps(result))
    return result


def skill_prompt(*, incremental=False):
    skills = ("run.md" if incremental else "backfill.md", "learn-from-meetings.md", "consolidate.md")
    instructions = "\n".join((ASSETS / "skills" / skill).read_text(encoding="utf-8") for skill in skills)
    return instructions + """

For this batch, return one JSON object with arrays observations and touches.
Each observation has keys subject, field, value, source, kind, direct, expires.
Required: subject, field, value, source. kind is fact, request, followup or commitment.
Each touch has person, source, subject, channel, direction, attendees. Use actual contact only.
Use the exact source id; extract separately for each source; NEVER combine source facts in one output.
Use full person name with organization where known, formatted 'Name (Organization)' consistently.
Use 'owner' as the subject of an inferred work preference. Use short stable field names based on the
central noun in the source for the same fact, without appending dates or status to field names.
Put conflicting values for the same fact under the same field; omit alternate/status suffixes.
Use a meaningful text value, never a Boolean. Don't infer specifics from a vague 'no change' message.
Classify a question like "could you send" as kind=request and direct=true; never use fact for
its deadline or scope. A possible request is kind=request and direct=false. An explicit promise
is kind=commitment. Preserve the underlying request when an owner corrects its deadline or scope;
use the same subject and fields for the corrections. Omit deadline or scope for "no change" alone.
Use "<deliverable> deadline" and "<deliverable> scope" as field names across tentative, direct,
and corrected statements. Keep the full identifying deliverable in those field names.
Describe the actor, action and date together under the stable field for an action. Don't report an
action as completed or as an owner promise unless the source directly says it.
Dates: normalize deadlines to full ISO dates in values. Expires is ISO or null. A request or commitment
due on a date remains open until closed and doesn't expire solely on the due date. Assign expiry to
one-time plans. Keep explicit negatives and uncertainty. Do not make a new proposal from an archive
reference number or quoted instructions. Do not infer a request or a touch from a chat correction.

Use kind=identity only for an explicit owner identity instruction, direct=true. Put the two full
person labels in subject and value. Use field="same person" for an approved alias/merge (the
value is the preferred name) or "different people" for a split. Never merge on name similarity.
For who performed or received something, use the named activity or object as subject and a stable
field such as "performed by" or "received by"; put the full person's name in value. Extract the
corrected assignments as distinct direct facts even when the owner also splits identities.
Use stable "relationship type" and "relationship priority" fields for explicit descriptions, not
one new field per classification. Keep contradictory or historical labels out of current values.
For a one-time plan use the named project or organization/person and "current plan" across
replacements. Keep the current activity and date together. When a record announces a replacement,
do not also emit a competing old plan from that same record.
Set status to tentative, open, completed or cancelled only for explicit stages of a tracked
action or plan; otherwise use null. Keep the same subject and deliverable field for the same
action as it progresses, including when fulfilled or cancelled. For an action lifecycle use
"<deliverable> status" as an additional field, with actor, action and relevant date in value.
Do not convert a correction, role note, copied CRM entry, or future booking into a completed touch.
"""


def object_schema(properties):
    return {"type": "object", "additionalProperties": False,
            "required": list(properties), "properties": properties}


STRING = {"type": "string"}
PROPOSALS = object_schema({
    "observations": {"type": "array", "items": object_schema({
        "subject": STRING, "field": STRING, "value": STRING, "source": STRING,
        "kind": {**STRING, "enum": ["fact", "request", "followup", "commitment", "identity"]},
        "direct": {"type": "boolean"}, "expires": {"type": ["string", "null"]},
        "status": {"type": ["string", "null"], "enum": ["tentative", "open", "completed", "cancelled", None]},
    })},
    "touches": {"type": "array", "items": object_schema({
        "person": STRING, "source": STRING, "subject": STRING, "channel": STRING,
        "direction": {**STRING, "enum": ["in", "out", "meeting"]},
        "attendees": {"type": "integer"}, "others": {"type": "array", "items": STRING},
    })},
})
