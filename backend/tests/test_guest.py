"""Guest access (ADR 0034): the limits a stranger must not be able to pass."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import anyio
import pytest
from fastapi.testclient import TestClient
from pymongo.errors import PyMongoError

import app as app_module
import config
import guest
import shared_limits
import video_uploads
from conftest import seed_finalized_video, seed_published_frame, session_headers

NOW = lambda: datetime.now(timezone.utc)  # noqa: E731


@pytest.fixture
def api(fake_db, monkeypatch):
    monkeypatch.setenv("GUEST_ACCESS", "true")
    monkeypatch.setenv("RATE_LIMIT_SIGNUP", "1000/minute")
    config.reset_settings_cache()
    yield TestClient(app_module.app)
    config.reset_settings_cache()


def start(client, policy="sample-advert"):
    response = client.post("/auth/guest", json={"policy": policy})
    assert response.status_code == 201, response.text
    body = response.json()
    client.headers["X-CSRF-Token"] = body["session"]["csrf_token"]
    return body["session"]["user"]["id"], body["project_id"]


def expire(database, owner):
    database["users"].docs[-1]["guest_expires_at"] = NOW() - timedelta(seconds=1)
    assert database["users"].docs[-1]["username"] == owner


def test_off_by_default(fake_db, monkeypatch):
    monkeypatch.delenv("GUEST_ACCESS", raising=False)
    config.reset_settings_cache()
    client = TestClient(app_module.app)
    assert client.get("/auth/guest").json()["enabled"] is False
    assert client.post("/auth/guest", json={"policy": "sample-advert"}).status_code == 404
    assert not fake_db["users"].docs


@pytest.mark.parametrize("policy", guest.POLICIES)
def test_a_guest_gets_a_project_pinned_to_the_chosen_published_policy(api, fake_db, policy):
    owner, project_id = start(api, policy)
    project = api.get(f"/projects/{project_id}").json()
    assert project["policy"]["name"] == guest.POLICIES[policy]["name"]
    assert project["policy"]["version"] == 1
    assert len(fake_db["policy_versions"].docs) == len(guest.POLICIES)
    account = api.get("/auth/session").json()
    assert account["user"]["guest"] is True and account["user"]["email"] is None
    left = datetime.fromisoformat(account["expires_at"]) - NOW()
    assert timedelta(minutes=118) < left <= timedelta(minutes=120)
    assert owner.startswith("usr_") and "password" not in fake_db["users"].docs[0]


def test_an_unknown_policy_is_refused_and_creates_nothing(api, fake_db):
    assert api.post("/auth/guest", json={"policy": "x"}).status_code == 422
    assert not fake_db["users"].docs


def test_a_guest_cannot_sign_in_with_a_password(api):
    owner, _ = start(api)
    for password in ("", "None", "a long enough password"):
        assert TestClient(app_module.app).post(
            "/auth/login", json={"login": owner, "password": password}).status_code in (401, 422)


def test_writes_that_are_not_listed_are_refused(api):
    """Deny by default: a route added later is closed to guests until listed."""
    _, project_id = start(api)
    for method, path in (("POST", "/projects"), ("PATCH", f"/projects/{project_id}"), ("POST", "/policies"),
                         ("PATCH", "/auth/me"), ("POST", "/auth/password"),
                         ("POST", f"/projects/{project_id}/documents"),
                         ("POST", "/videos/vid_0000000000000000/workflows"),
                         ("POST", "/remediations/rem_x/generate")):
        response = api.request(method, path, json={})
        assert (response.status_code, response.json()["code"]) == (403, "guest_not_allowed"), path


def test_every_budgeted_route_exists():
    """A renamed route must not silently drop out of the table."""
    served = {(m.upper(), p) for p, ops in app_module.app.openapi()["paths"].items() for m in ops}
    assert set(guest.BUDGETS) <= served


def test_the_upload_budget_is_spent_once_per_request(api):
    _, project_id = start(api)
    body = {"filename": "a.mp4", "size_bytes": 1000}
    codes = [api.post(f"/projects/{project_id}/videos", json=body).status_code for _ in range(5)]
    assert codes == [201, 201, 201, 429, 429]


def test_starting_and_retrying_share_one_analysis_budget(api, fake_db):
    owner, _ = start(api)
    video = seed_finalized_video(owner)["video_id"]
    for path in ("analysis", "analysis/retry", "analysis"):
        api.post(f"/videos/{video}/{path}")
    assert api.post(f"/videos/{video}/analysis/retry").json()["code"] == "guest_limit"
    assert fake_db["users"].docs[0]["guest_usage"]["analyses"] == 3


def test_upload_and_analyze_spends_the_analysis_budget_too(api, fake_db, monkeypatch):
    owner, project_id = start(api)
    fake_db["users"].docs[0]["guest_usage"] = {"analyses": 3}
    record = seed_finalized_video(owner, project_id=project_id)

    async def accepted(record, **_):
        return record
    monkeypatch.setattr(video_uploads, "finalize", accepted)
    body = api.post(f"/videos/{record['video_id']}/upload/complete", json={"start_analysis": True}).json()
    assert (body["analysis_started"], body["analysis_error_code"]) == (False, "guest_limit")
    assert body["video"]["job"]["state"] == "uploaded"


def test_the_daily_cap_covers_the_whole_deployment(api, monkeypatch):
    monkeypatch.setenv("GUEST_SESSIONS_PER_DAY", "2")
    config.reset_settings_cache()
    codes = [TestClient(app_module.app).post("/auth/guest", json={"policy": "sample-advert"}).status_code
             for _ in range(3)]
    assert codes == [201, 201, 429]


def test_the_cap_fails_closed(api, fake_db, monkeypatch):
    async def down(*_):
        raise PyMongoError("down")

    monkeypatch.setattr(shared_limits, "hit", down)
    assert api.post("/auth/guest", json={"policy": "sample-advert"}).status_code == 503
    assert not fake_db["users"].docs


def test_starting_is_rate_limited_per_address():
    from rate_limit import build_credential_rules

    assert ("POST", "/auth/guest") in build_credential_rules(config.get_settings())


def test_one_client_cannot_take_every_place(monkeypatch):
    from starlette.responses import Response

    from rate_limit import RateLimitMiddleware, build_credential_rules

    monkeypatch.setenv("RATE_LIMIT_SIGNUP", "100/minute")
    config.reset_settings_cache()
    limited = RateLimitMiddleware(Response(status_code=201), rules=build_credential_rules(config.get_settings()),
                                  trusted_proxy_count=1)
    visit = lambda address: TestClient(limited).post(  # noqa: E731
        "/auth/guest", headers={"X-Forwarded-For": address}).status_code
    assert [visit("203.0.113.7") for _ in range(4)] == [201, 201, 201, 429]
    assert visit("203.0.113.8") == 201
    config.reset_settings_cache()


def test_guests_cannot_see_each_other(api):
    owner, project_id = start(api)
    video = seed_finalized_video(owner, project_id=project_id)["video_id"]
    other = TestClient(app_module.app)
    start(other)
    for path in (f"/projects/{project_id}", f"/videos/{video}", f"/projects/{project_id}/videos"):
        assert api.get(path).status_code == 200 and other.get(path).status_code == 404


def test_the_session_and_media_links_end_with_the_account(api, fake_db):
    owner, _ = start(api)
    url = seed_finalized_video(owner)["video_url"]
    path = url.split("localhost:8000")[1]
    assert api.get(path).status_code == 200
    expire(fake_db, owner)
    assert api.get("/auth/session").status_code == 401
    assert api.get(path).status_code in (401, 403, 404)


def test_switching_guests_off_ends_running_sessions(api, monkeypatch):
    start(api)
    monkeypatch.setenv("GUEST_ACCESS", "false")
    config.reset_settings_cache()
    assert api.get("/auth/session").status_code == 401


def _fill(api, fake_db, fake_s3):
    owner, project_id = start(api)
    video = seed_finalized_video(owner, project_id=project_id)["video_id"]
    seed_published_frame(video, owner)
    fake_s3.put_object(Bucket=config.get_settings().s3_bucket, Key=f"frames/{video}/a1/frame_0003.jpg", Body=b"x")
    fake_s3.put_object(Bucket=config.get_settings().s3_bucket, Key=f"frames/{video}/a1/frame_0003.jpg", Body=b"y")
    fake_db["remediations"].insert_raw({"remediation_id": "rem_1", "owner": owner, "state": "proposed"})
    fake_s3.put_object(Bucket=config.get_settings().s3_bucket, Key="remediation-assets/rem_1/asset.png", Body=b"z")
    return owner, video


def _left(fake_db, owner):
    return [name for name, c in fake_db.collections.items()
            if any(owner in (d.get("owner"), d.get("username")) for d in c.docs)]


def test_ending_the_demo_erases_everything_and_nobody_else(api, fake_db, fake_s3):
    bystander = "keeper"
    session_headers(fake_db, bystander)
    kept = seed_finalized_video(bystander)["video_id"]
    owner, _ = _fill(api, fake_db, fake_s3)
    assert api.delete("/auth/guest").status_code == 204
    assert _left(fake_db, owner) == []
    # Every VERSION is gone, not only the latest.
    assert {key for _, key, _ in fake_s3._history} == {f"sources/{kept}/source.mp4"}
    assert "videos" in _left(fake_db, bystander)
    assert api.get("/auth/session").status_code == 401


def test_a_real_account_cannot_be_erased(api, fake_db):
    headers = session_headers(fake_db, "real")
    assert api.delete("/auth/guest", headers=headers).status_code == 403
    anyio.run(guest.purge, "real")
    assert fake_db["users"].docs[0]["username"] == "real"


def test_the_sweep_erases_only_expired_guests(api, fake_db, fake_s3):
    owner, _ = _fill(api, fake_db, fake_s3)
    assert anyio.run(guest.sweep) == 0 and _left(fake_db, owner)
    expire(fake_db, owner)
    assert anyio.run(guest.sweep) == 1 and _left(fake_db, owner) == []


def test_switching_guests_off_erases_them_without_waiting_for_expiry(api, fake_db, fake_s3, monkeypatch):
    owner, _ = _fill(api, fake_db, fake_s3)
    monkeypatch.setenv("GUEST_ACCESS", "false")
    config.reset_settings_cache()
    assert anyio.run(guest.sweep) == 1 and _left(fake_db, owner) == []


def test_running_work_is_stopped_before_its_records_go(api, fake_db, fake_s3):
    owner, video = _fill(api, fake_db, fake_s3)
    record = next(d for d in fake_db["videos"].docs if d["video_id"] == video)
    record.update(status="analyzing", claim_id="c", lease_expires_at=NOW() + timedelta(minutes=5))
    expire(fake_db, owner)
    assert anyio.run(guest.sweep) == 0
    assert record["cancel_requested"] is True and "videos" in _left(fake_db, owner)
    record.update(status="cancelled", claim_id=None, lease_expires_at=None)
    assert anyio.run(guest.sweep) == 1


def test_records_outlive_an_upload_grant_that_still_works(api, fake_db, fake_s3):
    owner, project_id = start(api)
    api.post(f"/projects/{project_id}/videos", json={"filename": "a.mp4", "size_bytes": 1000})
    expire(fake_db, owner)
    assert anyio.run(guest.sweep) == 0
    fake_db["videos"].docs[0]["upload"]["expires_at"] = NOW() - timedelta(seconds=1)
    assert anyio.run(guest.sweep) == 1


def test_a_storage_failure_keeps_the_records_for_the_next_sweep(api, fake_db, fake_s3):
    owner, _ = _fill(api, fake_db, fake_s3)
    expire(fake_db, owner)
    fake_s3.fail_delete = "SlowDown"
    assert anyio.run(guest.sweep) == 0 and "videos" in _left(fake_db, owner)
    fake_s3.fail_delete = None
    assert anyio.run(guest.sweep) == 1
