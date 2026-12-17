"""Full notice exercise, independent of the six-case receipt review."""

from copy import deepcopy
from pathlib import Path
from threading import Lock
from typing import Any, Literal
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from ..collection_demo import STATEMENT
from ..policy_rules import analyze_policy, snapshot_from_text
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
TESTS = {
    STATEMENT: (
        "receipt",
        "Receipt fields",
        "Request a receipt for a fictional guest. Compare the POST body with the fields and checksum confirmed by the receiver.",
        "Receipt request fields",
    ),
    NEWS: (
        "newsletter",
        "Newsletter opt-in",
        "Save a booking twice in fresh browsers, first with the news box unchecked and then checked. Look for a newsletter POST.",
        "Enrollment trigger",
    ),
    ADS: (
        "advertising",
        "Advertising consent",
        "Compare the juniper_ads cookie in three fresh browser contexts with no choice, decline and accept.",
        "When to write juniper_ads",
    ),
    WITHDRAW: (
        "withdrawal",
        "Consent withdrawal",
        "Accept optional cookies, withdraw permission and reload in the same browser. Follow juniper_analytics through all three steps.",
        "When permission is withdrawn",
    ),
}
FOLLOW_UP = {
    "Workshop reservations": "Obtain an authorized reservation trace and a field inventory. The receipt test covers a different request.",
    "Service providers": "Review recipient records, contracts and the legal request exception. A browser trace cannot establish all onward transfers.",
    "Records and retention": "Inspect dated deletion records and dispute exceptions across the retention period. A short visit cannot establish storage duration.",
}
LIMIT = (
    "Fictional Juniper Studio only. Findings cover the sampled requests and cookie snapshots. "
    "No assessment of legal compliance, continuous behavior, actual delivery or downstream handling."
)


class Step(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    session: str = Field(pattern="^[a-f0-9]{32}$")
    version: int = Field(ge=0)
    action: Literal[
        "extract", "run", "decide", "change", "verify", "confirm", "retry", "refer", "restart"
    ]
    item: str = Field(default="", max_length=64)
    choice: str = Field(default="", max_length=32)
    confirmed: bool = False


def new_review() -> Row:
    doc = snapshot_from_text(NOTICE)
    return {
        "schema": "juniper-full-policy-v1",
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


def extract(review: Row) -> None:
    analysis = analyze_policy(snapshot_from_text(review["policy"]["text"]))
    text = analysis.document.normalized_text
    if review["policy"]["sha256"] != analysis.document.sha256:
        raise ValueError("Notice changed")
    items: list[Row] = []
    for c in analysis.commitments:
        quote = c.source_span.exact_text
        section = text[: c.source_span.start].count("\n\n")
        title = SECTIONS[section][0]
        feature, label, plan, setting = TESTS.get(
            quote,
            (
                "",
                title,
                FOLLOW_UP.get(title, "Review the source and obtain additional evidence."),
                "",
            ),
        )
        item = {
            "id": c.id,
            "section": section + 1,
            "label": label,
            "feature": feature,
            "plan": plan,
            "source": c.source_span.model_dump(),
            "extraction": c.model_dump(mode="json", exclude={"source_span"}),
            "setting_label": setting,
            "stage": "ready" if feature else "outside",
            "runs": [],
            "changes": [],
            "decision": None,
            "verification": None,
        }
        items.append(item)
    features = [i["feature"] for i in items if i["feature"]]
    if sorted(features) != sorted(DEFAULTS):
        raise ValueError("Expected quotes missing or duplicated")
    review.update(
        items=items,
        extracted=now(),
        extractor=analysis.provenance,
        limitations=analysis.limitations,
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
    def change(step: Step) -> JSONResponse:
        nonlocal review
        if not lock.acquire(blocking=False):
            raise HTTPException(409)
        try:
            if (step.session, step.version) != (review["session"], review["version"]):
                raise HTTPException(409)
            draft = deepcopy(review)
            if step.action == "restart" and step.choice == "restart":
                draft = new_review()
            elif step.action == "extract" and not draft["items"]:
                extract(draft)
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
        except ValueError:
            raise HTTPException(409) from None
        except OSError:
            raise HTTPException(503) from None
        finally:
            lock.release()

    return app
