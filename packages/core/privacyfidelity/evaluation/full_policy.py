"""Full notice exercise, independent of the six-case receipt review."""

from copy import deepcopy
from pathlib import Path
from threading import Lock
from typing import Any, Literal
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, SecretStr

from ..collection_demo import STATEMENT
from ..openai_config import one_run_key
from ..policy_model import MAX_INPUT, ModelError
from ..policy_rules import snapshot_from_text
from . import predicates, scoped, semantic
from .ai_plan import MAX_CANDIDATES, fragments, plan
from .session import encode, save
from .workshop import DEFAULTS, OPTIONS, Row, now, observe

NEWS = "We share your email address with our newsletter service only if you check the workshop news box."
ADS = "We use advertising cookies only after you accept optional cookies."
WITHDRAW = "We delete our analytics cookie when you withdraw permission for optional cookies."
SECTIONS = [
    (
        "About this notice",
        "Juniper Studio runs small ceramics workshops. This notice covers guest bookings, digital receipts and optional updates on our workshop website. It also explains the choices available on a shared device. In-person purchases and independent instructors’ websites have their own notices.",
    ),
    (
        "Workshop reservations",
        "We collect your name and email address when you reserve a seat. The workshop date and class selection accompany the reservation so our staff can manage attendance. A booking confirmation is separate from a receipt or newsletter. Payment happens at the studio.",
    ),
    (
        "Digital receipts",
        STATEMENT
        + " This restriction applies to the body of the receipt request. It does not extend to the reservation form described above. A receipt is optional and declining one will not affect your seat.",
    ),
    (
        "Workshop news",
        NEWS
        + " The box starts unchecked. You can book without subscribing. An unsubscribe link appears in every issue. A booking confirmation is still sent even if you opt out of news.",
    ),
    (
        "Cookie choices",
        "A necessary preference entry remembers your selection on this browser. It is distinct from the optional cookies described here. "
        + ADS
        + " The advertising cookie is called juniper_ads. You can still book if you decline.",
    ),
    (
        "Changing your mind",
        "Choosing Accept also enables the juniper_analytics cookie, which counts workshop page visits. "
        + WITHDRAW
        + " The cookie must disappear immediately and stay absent when the page reloads. The choice applies to the current browser only.",
    ),
    (
        "Service providers",
        "We do not share personal information with other parties except contracted providers and authorities responding to valid legal requests. Providers help deliver receipts, host the site and distribute requested newsletters. Their access is limited to the relevant service. The opt-in requirement for workshop news still applies.",
    ),
    (
        "Records and retention",
        "We retain reservation data for 90 days after the workshop. A disputed booking is an exception while the dispute is open. A limited accounting record may remain separately for tax purposes. Removing browser cookies does not erase a booking record.",
    ),
    (
        "Your requests",
        "To ask for a copy of your booking, request a correction or ask for deletion, write to privacy@juniper.example. Include the workshop date without payment details. Our team may request proof of identity before responding. A request for deletion is subject to the record exceptions above.",
    ),
    (
        "Changes and contact",
        "A revised notice will carry a new effective date. Material changes to optional features will be announced at booking. Questions about this notice can be directed to Juniper Studio through the address above.",
    ),
]
NOTICE = "\n\n".join(f"{i}. {title}\n{body}" for i, (title, body) in enumerate(SECTIONS, 1))
LIMIT = (
    "Fictional Juniper Studio only. Findings cover the sampled requests, cookies and browser storage. "
    "No assessment of legal compliance, continuous behavior, actual delivery or downstream handling."
)


class Step(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    session: str = Field(pattern="^[a-f0-9]{32}$")
    version: int = Field(ge=0)
    action: Literal[
        "exercise", "extract", "run", "decide", "change", "verify", "confirm", "retry", "refer", "restart"
    ]
    item: str = Field(default="", max_length=64)
    choice: str = Field(default="", max_length=32)
    confirmed: bool = False
    policy: str | None = Field(default=None, max_length=MAX_INPUT)
    planner: Literal["direct", "semantic", "scoped", "racc", "hybrid"] = "direct"
    openai_model: Literal["gpt-5.4-mini", "gpt-5.4-nano", "gpt-5.4"] | None = None
    allow_external: bool = False


def new_review() -> Row:
    doc = snapshot_from_text(NOTICE)
    return {
        "schema": "juniper-full-policy-v2",
        "session": uuid4().hex,
        "version": 0,
        "created": now(),
        "scope": LIMIT,
        "policy": {
            "title": "Juniper Studio privacy notice",
            "effective": "2026-12-01",
            "text": doc.normalized_text,
            "sha256": doc.sha256,
        },
        "items": [],
        "summary": {},
    }


def extract(review: Row, policy: str | None = None, *, model: str | None = None,
            once: SecretStr | None = None, allow_external: bool = False,
            planner: Literal["direct", "semantic", "scoped", "racc", "hybrid"] = "direct") -> None:
    saved = review["policy"]
    if snapshot_from_text(saved["text"]).sha256 != saved["sha256"]:
        raise ValueError("Notice changed")
    if policy is not None and (not policy.strip() or len(policy.encode("utf-8")) > MAX_INPUT):
        raise ModelError("Enter a notice of 1 to 12,000 UTF-8 bytes.")
    doc = snapshot_from_text(saved["text"] if policy is None else policy)
    if planner == "racc" or planner == "hybrid":
        translated, runs = predicates.translate(doc, model=model, once=once, allow_external=allow_external)
        items = predicates.assemble(doc, translated, planner)
        run = runs[0]
    elif planner in {"semantic", "scoped"}:
        select = scoped.plan if planner == "scoped" else semantic.plan
        items, runs = select(doc, model=model, once=once, allow_external=allow_external)
        run = runs[0]
    else:
        items, run = plan(doc, model=model, once=once, allow_external=allow_external)
        runs = [run]
    notes = [
        "AI can omit or misinterpret promises, conditions and exceptions. Check the full notice.",
        "Source spans use zero-based Unicode offsets in normalized text, end exclusive.",
        "Only reviewer-approved probes run against the local Juniper simulation.",
    ]
    if planner == "racc" or planner == "hybrid":
        notes.append("Only advertising cookies, newsletter boxes and marketing partner emails are in scope. Permission does not guarantee an action. The same model reads eligible actions again without the earlier reasoning or citations. Check all evidence, including any withheld stop.")
    if planner == "racc":
        notes.append("Minimum RACC may omit an explicit refusal. Use Hybrid to retain refusal.")
    if planner in {"semantic","scoped"}:
        notes.append("Exact text anchors locate evidence. The interpretation can still be wrong.")
        notes.append("The second pass uses the same model to review eligible tests only.")
    if run.provider == "openai":
        notes.append("OpenAI processed the notice. Provider retention policies apply. Cost is estimated.")
    if not items:
        notes.append("No candidates returned. This does not establish an absence of commitments.")
    if planner == "scoped":
        notes.append("Related statements share one review. Check scope and conflicting conditions in the complete notice.")
        cited = [r["source_id"] for item in items for r in item["semantic"]["evidence"]]
    else:
        cited = [item["extraction"]["source_id"] for item in items]
    if len(cited) == MAX_CANDIDATES:
        last = max(cited)
        total = len(fragments(doc.normalized_text))
        notes.append(
            f"The {MAX_CANDIDATES}-candidate limit was reached. The last source cited is "
            f"fragment {last} of {total}. Check the full notice for omitted promises."
        )
    if policy is not None:
        review["policy"] = {
            "title": "Pasted policy",
            "effective": None,
            "text": doc.normalized_text,
            "sha256": doc.sha256,
        }
    review.update(
        items=items,
        extracted=now(),
        candidate_limit_reached=len(cited) == MAX_CANDIDATES,
        extractor=run.provider + "-test-planner",
        planner=planner,
        model_run=run.model_dump(mode="json"),
        model_runs=[record.model_dump(mode="json") for record in runs],
        limitations=notes,
    )


def exercise(review: Row) -> None:
    """Compile a fixed, disclosed interpretation. No model, network or API key."""
    text = (
        "We set advertising cookies only after you accept them. "
        "If you withdraw consent, we stop setting new advertising cookies.\n\n"
        "We submit your newsletter enrollment only when you tick the newsletter box.\n\n"
        "We share your email address with an external marketing partner only after you consent."
    )
    doc = snapshot_from_text(text)
    parts = fragments(doc.normalized_text)
    records = []
    examples: list[tuple[predicates.Feature, int, int]] = [
        ("advertising", 1, 2), ("newsletter", 3, 0), ("partner", 4, 0)
    ]
    for key, gate, stop in examples:
        rule = predicates.Rule(
            feature=key, source_id=gate, gate_id=gate, withdrawal_id=stop,
            support_ids=[], scope="general", exception=False,
            reason="Project-authored practice rule. Review the source before approving the test.",
        )
        records.append(dict(
            rule=rule.model_dump(), primary=gate, hold="", warning="", ready=True,
            document_sha256=doc.sha256, check=None, withdrawal=stop,
            evidence=[parts[n-1] for n in [gate, stop] if n],
        ))
    review.update(
        policy=dict(title="Fictional consent exercise", effective=None, text=doc.normalized_text,
                    sha256=doc.sha256),
        items=predicates.assemble(doc, records, "hybrid"), extracted=now(),
        candidate_limit_reached=False, extractor="authored-practice", planner="hybrid",
        model_runs=[], model_run=None,
        limitations=["Prewritten rules exercise the compiler and browser only. No AI extraction ran."],
    )


def configuration(review: Row) -> dict[str, str]:
    # All subsequent workflows use the same revised workshop. Never reveal settings
    # for unexamined commitments through the public projection.
    settings = DEFAULTS.copy()
    for item in review["items"]:
        if item["changes"]:
            settings[item["feature"]] = item["changes"][-1]["to"]
    return settings


def advance(review: Row, item: Row, step: Step) -> None:
    stage = item["stage"]
    action = step.action
    feature = item["feature"]
    runs = item["runs"]
    if action == "refer" and stage in {"ready", "outside", "retry"}:
        item.update(stage="referred", referred_at=now())
        return
    if (
        action == "decide"
        and stage == "inspect"
        and step.choice in {"consistent", "discrepancy", "inconclusive"}
    ):
        item["decision"] = {"at": now(), "run": runs[-1]["id"], "verdict": step.choice}
        item["stage"] = after_run(runs[-1])
        return
    if action == "confirm" and stage == "confirm" and step.choice in {"confirmed", "unconfirmed"}:
        item["verification"] = {"at": now(), "run": runs[-1]["id"], "decision": step.choice}
        item["stage"] = "verified" if step.choice == "confirmed" else "unconfirmed"
        return
    if not feature or (action, stage) not in {
        ("run", "ready"),
        ("change", "repair"),
        ("verify", "verify"),
        ("retry", "retry"),
        ("retry", "inspect"),
        ("retry", "repair"),
        ("retry", "verify"),
    }:
        raise ValueError("Out of sequence")
    if action == "run" and not step.confirmed:
        raise ValueError("Confirm the scope of this test")
    setting = configuration(review)[feature]
    if action == "change":
        if step.choice not in OPTIONS[feature] or step.choice == setting:
            raise ValueError("Choose a different configuration")
        item["changes"].append(
            {"from": setting, "to": step.choice, "at": now(), "after": runs[-1]["id"]}
        )
    if not runs:
        item["scope_confirmed_at"] = now()
    if item.get("logic"):
        run = observe(feature, configuration(review), action, cases=item["logic"]["cases"])
    else:
        run = observe(feature, configuration(review), action)
    run["workshop_revision"] = sum(len(x["changes"]) for x in review["items"])
    run["revision"] = len(item["changes"])
    runs.append(run)
    if item["decision"] is None:
        item["stage"] = "inspect"
    else:
        item["stage"] = after_run(run)


def after_run(run: Row) -> str:
    if run["verdict"] == "inconclusive":
        return "retry"
    if run["verdict"] == "discrepancy":
        return "repair"
    return "confirm" if run["phase"] == "verify" else "verify"


def project(review: Row, *, viewer: bool = False) -> Row:
    result = deepcopy(review)
    items = result["items"]
    for item in items:
        if item["feature"] and item["decision"]:
            feature = item["feature"]
            item["options"] = OPTIONS[feature]
            item["setting"] = item["changes"][-1]["to"] if item["changes"] else DEFAULTS[feature]
        for run in item["runs"]:
            if not item["decision"]:
                run.pop("verdict")
                run.pop("reason")
            if not viewer:
                for row in run["rows"]:
                    row.pop("wire", None)
                    row.pop("digest", None)
    result["summary"] = {
        "extracted": len(items),
        "testable": sum(bool(i["feature"]) for i in items),
        "tested": sum(bool(i["runs"]) for i in items),
        "initial_discrepancies": sum(
            bool(i["decision"]) and i["runs"][0]["verdict"] == "discrepancy" for i in items
        ),
        "verified_fixes": sum(i["stage"] == "verified" and bool(i["changes"]) for i in items),
        "verified_unchanged": sum(i["stage"] == "verified" and not i["changes"] for i in items),
        "follow_up": sum(i["stage"] in {"referred", "unconfirmed"} for i in items),
        "pending": sum(i["stage"] not in {"verified", "referred", "unconfirmed"} for i in items),
    }
    result["status"] = (
        "complete"
        if items and not result["summary"]["pending"]
        else "in_progress"
        if items
        else "no_candidates"
        if "extracted" in review
        else "not_started"
    )
    return result


def create_review() -> FastAPI:
    app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)
    assets = Path(__file__).parent
    lock = Lock()
    review = new_review()

    @app.exception_handler(RequestValidationError)
    async def invalid(*args: Any) -> Response:
        return Response(status_code=422)

    @app.get("/")
    def home() -> Response:
        return Response((assets / "audit.html").read_bytes(), media_type="text/html")

    @app.get("/assets/{name}")
    def asset(name: str) -> Response:
        if name not in {"audit.css", "audit.js"}:
            raise HTTPException(404)
        return Response(
            (assets / name).read_bytes(),
            media_type="text/css" if name.endswith(".css") else "text/javascript",
        )

    @app.get("/state")
    def state() -> JSONResponse:
        return JSONResponse(project(review, viewer=True))

    @app.get("/report.json")
    def report(session: str, version: int) -> Response:
        snapshot = review
        if session != snapshot["session"] or version != snapshot["version"]:
            raise HTTPException(409)
        return Response(
            encode(project(snapshot)),
            media_type="application/json",
            headers={
                "Content-Disposition": f'attachment; filename="juniper-review-{session[:8]}.json"'
            },
        )

    @app.post("/step")
    def change(data: dict[str, Any], request: Request) -> JSONResponse:
        nonlocal review
        # Keep credentials outside Step, saved reviews and validation responses.
        supplied = "openai_key" in data
        raw = data.pop("openai_key", None)
        try:
            step = Step.model_validate(data)
        except ValueError:
            raise HTTPException(422, "Invalid review step.") from None
        if not lock.acquire(blocking=False):
            raise HTTPException(409)
        try:
            if (step.session, step.version) != (review["session"], review["version"]):
                raise HTTPException(409)
            once = None
            if supplied or {"allow_external", "openai_model"} & step.model_fields_set:
                if (step.action != "extract" or not step.allow_external or not raw
                        or not step.openai_model or not request.client
                        or request.client.host not in {"127.0.0.1", "::1"}
                        or request.headers.get("origin") != "http://" + request.headers.get("host", "")):
                    raise HTTPException(403, "Select a model, enter an API key and confirm paid processing locally.")
                once = one_run_key(raw)
            if (step.policy is not None or "planner" in step.model_fields_set) and step.action != "extract":
                raise HTTPException(422)
            draft = deepcopy(review)
            if step.action == "restart" and step.choice == "restart":
                draft = new_review()
            elif step.action == "exercise" and "extracted" not in draft:
                exercise(draft)
            elif step.action == "extract" and "extracted" not in draft:
                extract(draft, step.policy, model=step.openai_model, once=once, allow_external=step.allow_external, planner=step.planner)
            else:
                item = next((i for i in draft["items"] if i["id"] == step.item), None)
                if not item:
                    raise HTTPException(409)
                if len(item["runs"]) >= 50 and step.action in {"change", "retry", "verify"}:
                    raise HTTPException(429)
                advance(draft, item, step)
            draft["version"] += 1
            draft["updated"] = now()
            folder = Path("artifacts/full-policy") / draft["session"]
            folder.mkdir(mode=0o700, parents=True, exist_ok=True)
            save(folder / "report.json", project(draft))
            review = draft
            return JSONResponse(project(review, viewer=True))
        except ModelError as error:
            raise HTTPException(422, detail=str(error)) from None
        except ValueError:
            raise HTTPException(409) from None
        except OSError:
            raise HTTPException(503) from None
        finally:
            lock.release()

    return app
