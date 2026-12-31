"""Guest access: a limited, self-deleting account that runs the REAL product (ADR 0034).

Off unless GUEST_ACCESS=true. A visitor gets a private, password-less account
with ready-made published policies and a short life. Nothing here analyses or
simulates anything: a guest's video goes through the same upload, queue,
model, correction and verification code as everyone else's.

BOUNDS
------
* `enforce` runs inside `auth.get_current_user`, so no route can forget it.
  Writes are DENIED unless listed in `BUDGETS`, and a listed route is charged
  against a per-guest budget by one conditional update, so parallel requests
  cannot overspend.
* New guests per UTC day are capped across the whole deployment, and the cap
  fails closed: no counter store, no guest.
* Everything a guest stored is erased after expiry, or on request.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response
from limits import parse
from pydantic import BaseModel
from pymongo.errors import DuplicateKeyError, PyMongoError

import auth
import aws_resources
import brand_policy
import config
import shared_limits
from api_errors import ApiError
from db import get_database

logger = logging.getLogger(__name__)

# (method, route template) -> (budget name, uses per guest). Anything else that
# writes is refused. Uploads are the cheap part; analyses and builds are not.
BUDGETS: dict[tuple[str, str], tuple[str, int]] = {
    ("POST", "/projects/{project_id}/videos"): ("uploads", 3),
    ("POST", "/videos/{video_id}/upload/complete"): ("steps", 100),
    ("DELETE", "/videos/{video_id}/upload"): ("steps", 100),
    ("POST", "/videos/{video_id}/analysis"): ("analyses", 3),
    ("POST", "/videos/{video_id}/analysis/retry"): ("analyses", 3),
    ("POST", "/videos/{video_id}/analysis/cancel"): ("steps", 100),
    ("POST", "/projects/{project_id}/policy"): ("steps", 100),
    ("POST", "/remediations"): ("steps", 100),
    ("POST", "/remediations/{remediation_id}/approve"): ("steps", 100),
    ("POST", "/remediations/{remediation_id}/reject"): ("steps", 100),
    ("POST", "/remediations/{remediation_id}/cancel"): ("steps", 100),
    ("PATCH", "/remediations/{remediation_id}/edit"): ("edits", 20),
    ("POST", "/remediations/{remediation_id}/preview"): ("previews", 30),
    ("POST", "/remediations/{remediation_id}/asset"): ("images", 5),
    # Each build also re-analyses its output, so this bounds both.
    ("POST", "/remediations/{remediation_id}/execute"): ("corrections", 3),
    ("POST", "/projects/{project_id}/reports"): ("reports", 5),
    ("POST", "/auth/logout"): ("exits", 1000),
    ("DELETE", "/auth/guest"): ("exits", 1000),
}

POLICIES = {
    "sample-advert": {
        "name": "Sample advert rules",
        "summary": "Made for the sample advert: a rival brand, a health claim and a missing notice.",
        "brand_names": ["Larkspur", "LARK"],
        "rules": [
            {"kind": "prohibited_visual", "title": "No Zestra branding", "severity": "high",
             "category": "competitor_branding", "phrases": ["ZESTRA"],
             "allowed_phrases": ["Larkspur", "LARK"],
             "description": "The ZESTRA soft drink brand: its name, logo or products."},
            {"kind": "prohibited_visual", "title": "No clinical claims", "severity": "medium",
             "category": "claims", "phrases": ["Clinically proven"],
             "description": "Text that claims the drink is clinically proven."},
            {"kind": "required_visual", "title": "Recycling notice", "severity": "medium",
             "category": "disclaimer", "phrases": ["Please recycle this can"],
             "description": "The notice Please recycle this can must be shown."},
        ],
    },
    "advertising-claims": {
        "name": "Advertising claims",
        "summary": "Looks for absolute promises on screen and asks for a terms notice.",
        "brand_names": [],
        "rules": [
            {"kind": "prohibited_visual", "title": "No absolute promises", "severity": "high",
             "category": "claims",
             "phrases": ["guaranteed results", "risk free", "100% safe", "miracle", "instant cure"],
             "description": "On-screen text that promises a guaranteed, risk-free or instant result."},
            {"kind": "prohibited_visual", "title": "No medical claims", "severity": "high",
             "category": "claims",
             "phrases": ["clinically proven", "doctor recommended", "scientifically proven"],
             "description": "On-screen text that claims medical or scientific proof."},
            {"kind": "required_visual", "title": "Terms notice", "severity": "low",
             "category": "disclaimer", "phrases": ["terms apply", "terms and conditions apply"],
             "description": "A notice that terms apply must be shown."},
        ],
    },
    "restricted-products": {
        "name": "Restricted products",
        "summary": "Looks for alcohol, smoking and weapons in the picture.",
        "brand_names": [],
        "rules": [
            {"kind": "prohibited_visual", "title": "No alcohol", "severity": "high",
             "category": "alcohol",
             "description": "Alcoholic drinks: beer, wine or spirits, their bottles, or people drinking them."},
            {"kind": "prohibited_visual", "title": "No smoking or vaping", "severity": "high",
             "category": "tobacco",
             "description": "Cigarettes, cigars, vapes, or a person smoking or vaping."},
            {"kind": "prohibited_visual", "title": "No weapons", "severity": "high",
             "category": "weapons",
             "description": "Guns, knives used as weapons, or other weapons."},
        ],
    },
}

# Collections keyed by `owner`. The account itself goes last (see `purge`).
_OWNED = ("reports", "agent_runs", "document_chunks", "documents", "remediations",
          "analysis_frames", "job_slots", "videos", "policy_versions", "policies", "projects")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _aware(value: datetime | None) -> datetime | None:
    return value.replace(tzinfo=timezone.utc) if value is not None and value.tzinfo is None else value


# --- limits ------------------------------------------------------------------

async def enforce(request: Request, user: dict) -> None:
    """Refuse or charge a guest's write. Called for every signed-in request."""
    if request.method in auth.SAFE_METHODS:
        return
    budget = BUDGETS.get((request.method, getattr(request.scope.get("route"), "path", "")))
    if budget is None:
        raise ApiError(403, "guest_not_allowed", "That is not part of the live demo.")
    await charge(user["username"], *budget)


async def charge(username: str, name: str, limit: int) -> None:
    field = f"guest_usage.{name}"
    try:
        database = await get_database()
        charged = await database["users"].update_one(
            {"username": username, "$or": [{field: {"$exists": False}}, {field: {"$lt": limit}}]},
            {"$inc": {field: 1}})
    except PyMongoError:
        raise ApiError(503, "auth_unavailable", "The service is temporarily unavailable. Try again shortly.")
    if not charged.matched_count:
        raise ApiError(429, "guest_limit", f"This demo allows {limit} {name}, and they are used up.")


# --- routes ------------------------------------------------------------------

router = APIRouter(prefix="/auth", tags=["auth"])


class GuestPolicy(BaseModel):
    id: str
    name: str
    summary: str
    rules: list[str]


class GuestOffer(BaseModel):
    enabled: bool
    minutes: int
    max_upload_bytes: int
    max_video_seconds: int
    analyses: int
    corrections: int
    policies: list[GuestPolicy]


class GuestStart(BaseModel):
    policy: str


class GuestStarted(BaseModel):
    session: auth.SessionResponse
    project_id: str


@router.get("/guest", response_model=GuestOffer)
async def guest_offer():
    """What the live demo offers here, or that it is not running."""
    settings = config.get_settings()
    return GuestOffer(
        enabled=settings.guest_access, minutes=settings.guest_ttl_minutes,
        max_upload_bytes=settings.max_upload_bytes,
        max_video_seconds=settings.max_video_duration_seconds,
        analyses=BUDGETS[("POST", "/videos/{video_id}/analysis")][1],
        corrections=BUDGETS[("POST", "/remediations/{remediation_id}/execute")][1],
        policies=[GuestPolicy(id=key, name=p["name"], summary=p["summary"],
                              rules=[r["title"] for r in p["rules"]]) for key, p in POLICIES.items()])


@router.post("/guest", response_model=GuestStarted, status_code=201,
             responses={404: {"description": "Not offered here"}, 422: {"description": "Unknown policy"},
                        429: {"description": "Daily limit reached"}})
async def start_guest(body: GuestStart, response: Response):
    """Create a guest account with its project and policies, and sign it in."""
    settings = config.get_settings()
    if not settings.guest_access:
        raise ApiError(404, "guest_disabled", "The live demo is not running here.")
    if body.policy not in POLICIES:
        raise ApiError(422, "unknown_policy", "Choose one of the listed policies.")
    now = _now()
    expires_at = now + timedelta(minutes=settings.guest_ttl_minutes)
    try:
        allowed, _ = await shared_limits.hit(parse(f"{settings.guest_sessions_per_day}/day"), "guest")
        if not allowed:
            raise ApiError(429, "guest_full", "The live demo has reached today's limit. Try again tomorrow.")
        user = {"username": auth.new_internal_id(), "display_name": "Guest", "role": auth.DEFAULT_SIGNUP_ROLE,
                "auth_epoch": 0, "created_at": now, "updated_at": now,
                "guest": True, "guest_expires_at": expires_at}
        database = await get_database()
        await database["users"].insert_one(user)
        project_id = await _workspace(user["username"], body.policy)
    except (DuplicateKeyError, PyMongoError):
        # Anything half-made belongs to an account nobody can enter; the sweep erases it.
        logger.exception("Guest creation failed")
        raise ApiError(503, "auth_unavailable", "The service is temporarily unavailable. Try again shortly.")
    logger.info("Guest session started")
    return GuestStarted(session=await auth._start_session(response, user), project_id=project_id)


async def _workspace(owner: str, chosen: str) -> str:
    """The guest's project, with every ready-made policy published and one chosen."""
    import policy_repo
    import project_repo

    project = await project_repo.create(owner, "My demo review", "", POLICIES[chosen]["brand_names"])
    for key, spec in POLICIES.items():
        rules, issues = brand_policy.validate_rules(spec["rules"])
        assert not issues, issues
        policy = await policy_repo.create(owner, spec["name"], spec["summary"])
        policy = await policy_repo.conditional_update(
            policy["policy_id"], owner, revision=policy["revision"], lifecycle=policy_repo.ACTIVE,
            changes={"draft_rules": [r.stored() for r in rules]})
        _, version = await policy_repo.publish(policy, owner)
        if key == chosen:
            await project_repo.conditional_update(
                project["project_id"], owner, revision=project["revision"], lifecycle=project_repo.ACTIVE,
                changes={"policy": {"policy_id": version["policy_id"], "version": version["version"],
                                    "name": version["name"]}})
    return project["project_id"]


@router.delete("/guest", status_code=204)
async def end_guest(request: Request, response: Response, tasks: BackgroundTasks,
                    user: dict = Depends(auth.get_current_user)):
    """End the demo now and start erasing what it stored. Running work has to
    stop first, so the worker's sweep finishes whatever is left."""
    account = request.state.user
    if not account.get("guest"):
        raise ApiError(403, "not_a_guest", "Only a demo session can be erased this way.")
    try:
        database = await get_database()
        await database["users"].update_one(
            {"username": user["sub"]}, {"$set": {"guest_expires_at": _now()}, "$inc": {"auth_epoch": 1}})
    except PyMongoError:
        raise ApiError(503, "auth_unavailable", "The service is temporarily unavailable. Try again shortly.")
    tasks.add_task(_purge_now, user["sub"])
    auth._clear_session_cookie(response)


async def _purge_now(owner: str) -> None:
    try:
        await purge(owner)
    except Exception:
        logger.exception("Immediate guest erase incomplete; the sweep will finish it")


# --- erasing -----------------------------------------------------------------

async def purge(owner: str) -> bool:
    """Erase everything a guest stored. False: something is still live; call again.

    Objects go before the records that name them and the account goes last, so
    an interrupted purge is always found and finished by the next one.
    """
    import pipeline
    import source_store
    from job_state import coerce

    database = await get_database()
    account = await database["users"].find_one({"username": owner, "guest": True})
    if account is None:
        return True
    now, waiting = _now(), False
    prefixes: list[str] = []
    async for video in database["videos"].find({"owner": owner}):
        video_id = video["video_id"]
        prefixes += [f"{p}/{video_id}/" for p in (
            aws_resources.INCOMING_PREFIX, aws_resources.SOURCE_PREFIX,
            aws_resources.FRAME_PREFIX, aws_resources.REMEDIATED_PREFIX)]
        if coerce(video.get("status")).is_active:
            waiting = True
            try:
                await pipeline.cancel(video_id, owner)
            except pipeline.PipelineError:
                pass  # finished in between
        # The signed upload form outlives the session: a late upload would leave
        # an object no record names, so the records wait until it is dead.
        grant = _aware((video.get("upload") or {}).get("expires_at"))
        if grant is not None and grant > now:
            waiting = True
    async for record in database["remediations"].find({"owner": owner}):
        prefixes.append(f"{aws_resources.REMEDIATION_ASSET_PREFIX}/{record['remediation_id']}/")
        lease = _aware(record.get("lease_expires_at"))
        if lease is not None and lease > now:
            waiting = True
    bucket = aws_resources.media_bucket()
    for prefix in prefixes:
        await asyncio.to_thread(source_store.delete_prefix, bucket, prefix)
    if waiting:
        return False
    for name in _OWNED:
        await database[name].delete_many({"owner": owner})
    await database["sessions"].delete_many({"username": owner})
    await database["users"].delete_one({"username": owner, "guest": True})
    return True


async def sweep(limit: int = 50) -> int:
    """Erase expired guests, or every guest once access is switched off, which
    also stops their running jobs. Runs in every worker; safe to run twice."""
    database = await get_database()
    due = {"guest": True}
    if config.get_settings().guest_access:
        due["guest_expires_at"] = {"$lte": _now()}
    erased = 0
    async for account in database["users"].find(due).limit(limit):
        try:
            erased += await purge(account["username"])
        except Exception:
            logger.exception("Could not erase an expired guest; retrying next sweep")
    return erased


__all__ = ("BUDGETS", "POLICIES", "enforce", "purge", "router", "sweep")
