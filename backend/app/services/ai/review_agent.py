"""The AI design review agent (Goal 3).

Its job is interpretation, not measurement. It receives numbers that the
geometry engine computed and findings that the rule set derived, and returns
explanations, suggestions and a priority order.

Three safeguards keep it honest:

1. It is given facts only - never the CAD file (see `payload.py`).
2. It may only comment on findings that the rules produced; invented finding
   ids are discarded.
3. Every number in its answer is checked against the supplied facts. Anything
   that matches nothing is listed in `unverified_figures` for the reader to
   discount, rather than being passed off as a measurement.
"""

from __future__ import annotations

import json
import re
import time

from app.models.domain import AnalysisConfig
from app.services.ai.errors import AiUnavailable, ModelNotAvailable, ProviderBusy
from app.services.ai.provider import JsonModel
from app.services.ai.models import AiNote, AiReview
from app.services.ai.payload import build_facts
from app.services.analysis.dfm.models import Finding

SYSTEM_PROMPT = """You are assisting a mechanical engineer reviewing a CAD part for manufacture.

You are given measurements taken from the model by a CAD kernel, and findings produced by a
deterministic design-for-manufacturing rule set. Your job is to interpret them.

Rules:
- Use only the numbers provided. Never invent, estimate or recall a value. If something matters
  but is not in the data, say it is not known and put it in `questions`.
- Do not recalculate or contradict the measurements or the findings.
- For each finding, explain in at most two sentences what it means for this part in practice,
  then give one concrete, specific change the designer could make. Refer to the actual feature
  sizes given, not generic advice.
- Order by real impact: what would stop the part being made, then what costs money, then polish.
- If there are no findings, say plainly that the part looks compatible with the chosen process,
  and note what the analysis could not check.
- Be concise and specific. No filler, no restating the brief, no safety boilerplate.
"""

RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "summary": {
            "type": "string",
            "description": "Two or three sentences: what this part is, and the headline issues.",
        },
        "overall_risk": {"type": "string", "enum": ["low", "medium", "high"]},
        "notes": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "finding_id": {"type": "string"},
                    "explanation": {"type": "string"},
                    "suggestion": {"type": "string"},
                    "priority": {"type": "integer"},
                },
                "required": ["finding_id", "explanation", "priority"],
            },
        },
        "questions": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["summary", "overall_risk", "notes"],
}


class DesignReviewAgent:
    """Turns verified findings into advice. Never fails the analysis."""

    def __init__(
        self,
        client: JsonModel | None,
        *,
        disabled_reason: str | None = None,
        fallback_models: tuple[str, ...] = (),
        fallback_when_busy: bool = False,
        budget_seconds: float = 90.0,
        backup_clients: tuple = (),
    ) -> None:
        self.client = client
        # Tried only when the configured model name is not recognised.
        self.fallback_models = fallback_models
        # True for gateways, where each model is a separate upstream service.
        # False for a single vendor, where every model shares one quota.
        self.fallback_when_busy = fallback_when_busy
        # Total time across all attempts. Trying five saturated free models in
        # turn can otherwise keep a visitor waiting for minutes.
        self.budget_seconds = budget_seconds
        # Whole other providers, tried when the primary is out of quota. Free
        # tiers run out; a second free tier is the cheapest insurance.
        self.backup_clients = backup_clients
        self.provider_name = type(client).__name__.removesuffix("Client") if client else None
        self.disabled_reason = disabled_reason or (
            "No AI provider is configured, so the findings above have no written "
            "interpretation. Set AIEDA_GEMINI_API_KEY to enable it."
        )

    def review(self, geometry: dict, config: AnalysisConfig, findings: list[Finding]) -> AiReview:
        if self.client is None:
            return AiReview.unavailable(self.disabled_reason)

        facts = build_facts(geometry, config, findings)
        started = time.perf_counter()
        try:
            answer = self._ask(facts)
        except AiUnavailable as exc:
            return AiReview.unavailable(exc.reason)
        except Exception as exc:  # noqa: BLE001 - AI never breaks the analysis
            return AiReview.unavailable(f"The AI review failed unexpectedly: {type(exc).__name__}.")

        elapsed = round((time.perf_counter() - started) * 1000, 1)
        return self._validate(answer, facts, findings, elapsed)

    def _ask(self, facts: dict) -> dict:
        """Call models in order until one answers, within a time budget.

        Two phases, because the reasons to move on differ:

        * The primary provider's own models. An unknown model name is worth
          skipping past; a quota or auth failure is not, since its other models
          share the same account - unless this provider is a gateway, where
          each model is a separate upstream service.
        * Backup providers. Anything that stopped the primary is a reason to
          try these, which is the point of having them.
        """
        assert self.client is not None
        deadline = time.perf_counter() + self.budget_seconds
        tried: list[str] = []
        last: AiUnavailable | None = None

        # Built as we go: a fallback client is only constructed if the models
        # before it have actually failed.
        for index, model in enumerate((self.client.model, *self.fallback_models)):
            if time.perf_counter() > deadline:
                break
            client = self.client if index == 0 else self.client.with_model(model)
            tried.append(model)
            try:
                return self._answer(client, facts)
            except ModelNotAvailable as exc:
                last = exc
                continue
            except ProviderBusy as exc:
                last = exc
                if self.fallback_when_busy:
                    continue
                break  # one account's quota: its other models share it
            except AiUnavailable as exc:
                last = exc
                break  # refused key or bad request: the next model repeats it

        for client in self.backup_clients:
            if time.perf_counter() > deadline:
                break
            tried.append(client.model)
            try:
                return self._answer(client, facts)
            except AiUnavailable as exc:
                last = exc
                continue

        raise AiUnavailable(
            f"{last.reason if last else 'No AI model was available.'} "
            f"Tried {len(tried)} model(s): {', '.join(tried)}."
        )

    def _answer(self, client, facts: dict) -> dict:
        answer = client.generate_json(system=SYSTEM_PROMPT, facts=facts, schema=RESPONSE_SCHEMA)
        self.client = client  # remember what worked for later requests
        return answer

    def _validate(self, answer: dict, facts: dict, findings: list[Finding], elapsed: float) -> AiReview:
        known_ids = {f.id for f in findings}
        notes: list[AiNote] = []
        for raw in answer.get("notes", []):
            finding_id = str(raw.get("finding_id", ""))
            if finding_id not in known_ids:
                continue  # the model may only comment on findings the rules made
            notes.append(
                AiNote(
                    finding_id=finding_id,
                    explanation=str(raw.get("explanation", "")).strip(),
                    suggestion=(str(raw["suggestion"]).strip() if raw.get("suggestion") else None),
                    priority=int(raw.get("priority", len(notes) + 1)),
                )
            )
        notes.sort(key=lambda n: n.priority)

        summary = str(answer.get("summary", "")).strip()
        questions = [str(q).strip() for q in answer.get("questions", []) if str(q).strip()]
        # Only claims about the part are checked. A suggestion may fairly
        # propose new numbers ("reduce the stock to 125 x 85 x 70"), which are
        # proposals rather than measurements; flagging those as invented would
        # punish exactly the specific advice we asked for.
        claims = " ".join([summary, *(n.explanation for n in notes)])

        return AiReview(
            available=True,
            provider=self.provider_name,
            model=self.client.model if self.client else None,
            summary=summary,
            overall_risk=answer.get("overall_risk"),
            notes=notes,
            questions=questions,
            unverified_figures=unverified_numbers(claims, facts),
            generated_in_ms=elapsed,
        )


# Numbers written as 12, 12.5, 1,200 or .5
_NUMBER = re.compile(r"\d[\d,]*\.?\d*|\.\d+")
# Small integers are ordinary prose ("two holes", "3 mm" would be checked, but
# "one of the four faces" should not raise an alarm).
_PROSE_LIMIT = 12
_TOLERANCE = 0.01


def unverified_numbers(text: str, facts: dict) -> list[str]:
    """Numbers in `text` that match nothing in the facts given to the model."""
    allowed = {float(n.replace(",", "")) for n in _NUMBER.findall(json.dumps(facts))}
    unverified: list[str] = []

    for token in _NUMBER.findall(text):
        try:
            value = float(token.replace(",", ""))
        except ValueError:
            continue
        if value.is_integer() and abs(value) <= _PROSE_LIMIT:
            continue
        # A supplied fraction (0.173) may fairly be written as a percentage
        # (17.3%), and vice versa. Both readings count as grounded.
        candidates = (value, value / 100, value * 100)
        if any(
            abs(candidate - ok) <= _TOLERANCE * max(abs(ok), 1e-9)
            for candidate in candidates
            for ok in allowed
        ):
            continue
        if token not in unverified:
            unverified.append(token)
    return unverified
