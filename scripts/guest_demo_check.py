"""The live demo end to end, as a stranger would use it (ADR 0034).

    python scripts/demo_session.py local --guest
    python scripts/guest_demo_check.py [--out FILE.json]

Starts a guest through the proxy, uploads the sample advert, waits for the REAL
local model, corrects the rival brand, checks the verdict, downloads the result
and erases everything. Also tries what a stranger must not manage: files in
disguise, over-long and over-sized clips, other people's data, unlisted writes.
Exit 1 on any failure. Local stack only.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx

import _localhost_cookies
import demo_session

ROOT = Path(__file__).resolve().parent.parent
BASE = demo_session.LOCAL_ORIGIN
SAMPLE = ROOT / "frontend" / "public" / "sample" / "original.mp4"
FAILED: list[str] = []


def check(name: str, ok: object, detail: object = "") -> None:
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + ("" if ok else f" - {detail}"), flush=True)
    if not ok:
        FAILED.append(name)


def guest(policy: str) -> tuple[httpx.Client, str, str]:
    c = httpx.Client(base_url=BASE + "/api", headers={"Origin": BASE}, timeout=60)
    r = c.post("/auth/guest", json={"policy": policy})
    r.raise_for_status()
    c.headers["X-CSRF-Token"] = r.json()["session"]["csrf_token"]
    return c, r.json()["project_id"], r.json()["session"]["user"]["id"]


def upload(c: httpx.Client, project: str, data: bytes) -> str:
    r = c.post(f"/projects/{project}/videos", json={"filename": "clip.mp4", "size_bytes": len(data)})
    r.raise_for_status()
    grant, video = r.json()["upload"], r.json()["video"]["video_id"]
    httpx.post(grant["url"], data=grant["fields"], files={"file": ("clip.mp4", data, "video/mp4")},
               timeout=60).raise_for_status()
    c.post(f"/videos/{video}/upload/complete", json={}).raise_for_status()
    return video


def finished(c: httpx.Client, video: str, limit: float = 1500) -> dict:
    end = time.time() + limit
    while time.time() < end:
        view = c.get(f"/videos/{video}").json()
        if view["job"]["state"] in ("completed", "failed", "cancelled", "partial"):
            return view
        time.sleep(3)
    raise TimeoutError(video)


def correct(c: httpx.Client, video: str) -> dict:
    issue = next(i for i in c.get(f"/videos/{video}/issues").json()["issues"]
                 if i["rule_title"] == "No Zestra branding")
    e = issue["evidence"]
    r = c.post("/remediations", json={"video_id": video, "frame_number": e["frame_number"],
                                      "detection_index": e["detection_index"]}).json()
    rid, want = r["remediation_id"], r["suggested"]
    r = c.patch(f"/remediations/{rid}/edit", json={
        "revision": r["edit_revision"], "method": "mask", **{k: want[k] for k in (
            "bounding_box", "start_seconds", "end_seconds", "motion")}}).raise_for_status().json()
    c.post(f"/remediations/{rid}/approve", json={"edit_revision": r["edit_revision"]}).raise_for_status()
    c.post(f"/remediations/{rid}/execute").raise_for_status()
    while True:
        now = c.get(f"/remediations/{rid}/status").json()
        outcome = (now.get("verification") or {}).get("outcome")
        if now["state"] in ("verified", "verification_failed", "failed") or outcome == "inconclusive":
            return now
        time.sleep(3)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out")
    args = parser.parse_args()
    _localhost_cookies.allow_for(BASE)
    out: dict = {}

    a, project, owner = guest("sample-advert")
    offer = a.get("/auth/guest").json()
    b, project_b, owner_b = guest("restricted-products")

    # A stranger's bad input. Each of these spends guest B's budget, not A's.
    r = b.post(f"/projects/{project_b}/videos",
               json={"filename": "a.mp4", "size_bytes": offer["max_upload_bytes"] + 1})
    check("an over-sized upload is refused", r.status_code == 413, r.status_code)
    r = b.post(f"/projects/{project_b}/documents", files={"file": ("a.txt", b"x", "text/plain")})
    check("a write that is not listed is refused", r.status_code == 403, r.status_code)
    with tempfile.TemporaryDirectory() as tmp:
        long = Path(tmp) / "long.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=160x90:rate=5",
                        "-t", str(offer["max_video_seconds"] + 5), str(long)], check=True)
        for name, data in (("a script renamed .mp4", b"ffconcat version 1.0\nfile source.mp4\nduration 1\n"),
                           ("an over-long clip", long.read_bytes())):
            video = upload(b, project_b, data)
            b.post(f"/videos/{video}/analysis").raise_for_status()
            view = finished(b, video, 90)
            check(f"{name} fails with a reason and no result",
                  view["job"]["state"] == "failed" and view["job"]["error_summary"] and not view["result"],
                  view["job"])
            print("   ", view["job"]["error_summary"], flush=True)

    # The real thing.
    video = upload(a, project, SAMPLE.read_bytes())
    check("another guest cannot see the video", b.get(f"/videos/{video}").status_code == 404)
    t = time.time()
    a.post(f"/videos/{video}/analysis").raise_for_status()
    r = a.post(f"/videos/{video}/analysis")
    check("a second start while running makes no second job", r.status_code in (200, 409), r.status_code)
    view = finished(a, video)
    out["analysis_seconds"] = round(time.time() - t)
    check("the analysis completed", view["job"]["state"] == "completed", view["job"])
    issues = a.get(f"/videos/{video}/issues").json()["issues"]
    out["issues"] = [[i["rule_title"], i["time_label"], i["certainty"]] for i in issues]
    check("the three planted problems are reported",
          {i["rule_title"] for i in issues} >= {"No Zestra branding", "No clinical claims", "Recycling notice"},
          out["issues"])
    t = time.time()
    fixed = correct(a, video)
    out["correction_seconds"] = round(time.time() - t)
    out["verification"] = {k: (fixed.get("verification") or {}).get(k) for k in ("outcome", "result")}
    check("the correction was verified by a new analysis", fixed["state"] == "verified", out["verification"])
    url = a.get(f"/remediations/{fixed['remediation_id']}/output").json()["playback_url"]
    corrected = httpx.get(BASE + url, timeout=60)
    check("the corrected video downloads", corrected.content[4:8] == b"ftyp", corrected.status_code)
    check("another guest cannot read the correction",
          b.get(f"/remediations/{fixed['remediation_id']}/status").status_code == 404)

    check("ending the demo is accepted", a.delete("/auth/guest").status_code == 204)
    check("the session is over", a.get("/auth/session").status_code == 401)
    check("an old media link is dead", httpx.get(BASE + url, timeout=60).status_code in (401, 403, 404))
    b.delete("/auth/guest").raise_for_status()
    # Upload forms stay valid for minutes; the records go when the last one dies.
    print("waiting for the worker to erase both guests ...", flush=True)
    query = ("const o=%s; print(db.getCollectionNames().filter(n=>db[n].countDocuments("
             "{$or:[{owner:{$in:o}},{username:{$in:o}}]})).join(' ')||'none')") % json.dumps([owner, owner_b])
    t, left = time.time(), "?"
    while time.time() - t < 1200:
        left = demo_session.compose("exec", "-T", "mongo", "mongosh", "--quiet", "novaflow", "--eval", query,
                                    capture=True).stdout.strip()
        if left == "none":
            break
        time.sleep(15)
    out["erased_after_seconds"] = round(time.time() - t)
    check("nothing of either guest is left in the database", left == "none", left)
    # Asked of the store itself: every version, not only the current objects.
    probe = ("import source_store,aws_resources as a,sys;"
             "p=source_store.s3_client().get_paginator('list_object_versions').paginate(Bucket=a.media_bucket());"
             "print(sum(sys.argv[1] in v['Key'] for g in p for v in g.get('Versions',[])+g.get('DeleteMarkers',[])))")
    count = demo_session.compose("exec", "-T", "worker", "python", "-c", probe, video,
                                 capture=True).stdout.split()[-1]
    check("no stored version of the video is left", count == "0", count)
    if args.out:
        Path(args.out).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(out))
    print(f"{len(FAILED)} failure(s)")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
