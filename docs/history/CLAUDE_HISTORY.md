# History moved out of CLAUDE.md (2026-12-31)

Kept word for word as evidence of what was done and found. Nothing here
describes the current system, and nothing here is an instruction. Section
numbers refer to `CLAUDE.md`. Current rules: [CLAUDE.md](../../CLAUDE.md).

## The first dashboard (removed 2026-12-13)

### 2.4.1 Frontend surface — HISTORICAL (removed 2026-12-13)

> **There is no frontend now.** This subsection describes the client that was
> removed in upgrade Phase 0. It is kept because its *rules* (no fabricated
> panels, no control wired to `POST /execute`, capabilities that do not exist
> are stated as unavailable) bind the replacement. Full detail:
> `docs/FRONTEND_MIGRATION.md`. File references below (`frontend/README.md`, etc.) exist
> only in Git history at `9b99f6a`.

Three routes only — `/`, `/login`, and the generated `/_not-found`. The shell
at `/` switches views in client state, so no view below it is deep-linkable.

| View | Endpoints it calls | Role |
| :-- | :-- | :-- |
| `/login` | `POST /auth/login`, `POST /auth/signup` | public |
| Dashboard | `/upload-reel`, `/analyze/{id}`, `/analyze/{id}/retry`, `/jobs/{id}`, `/violations/{id}` | agent |
| Your Videos | `/submissions` | agent, client |
| Audit detail | `/jobs/{id}`, `/violations/{id}`, `/analyze/{id}`, `/analyze/{id}/retry` | agent, client |
| Compliance Log | `/submissions` | agent, client |
| Infrastructure | `/health/worker` | agent |
| Account | `/auth/me` (via the auth context) | agent, client |

**Every fabricated panel was removed in Phase 7**, each with a regression
test asserting the specific invented strings cannot return. The worst was
`ProjectDetailView`'s unconditional "AUDIT PASSED / verified by NovaFlow
Neural Agent #xyz / Compliance & quality standards met" card, rendered for
every video regardless of job state — a direct violation of the rule in §5
that an incomplete or failed analysis must never be labelled compliant.
`frontend/README.md` lists all of them.

Three panels now state that a capability does not exist rather than
simulating it: custom audit instructions / brand rules (the route behind it,
`POST /execute`, returns placeholder text — §9 q7), account management (no
endpoint exists; signing out does not revoke the token), and per-worker
telemetry (`/health/worker` infers from the queue; it does not contact the
worker). **Do not wire a control to `POST /execute`** — it answers 501 until Phase 6.

Not deep-linkable views, a detail view that loads once instead of polling, and
client-side-only search over the already-fetched list are known limitations —
see `frontend/README.md` "Known limitations".
## Backend test counts by phase

```text
# Backend tests — measured 2026-12-13 (upgrade Phase 1 backend corrections):
#   PRE-DEPLOYMENT (2026-12-24): 1909 backend passed, 0 skipped;
#   Vitest 306.
#   PRODUCT CLOSURE (2026-12-24): with a disposable mongo:7 AND
#   NOVAFLOW_REQUIRE_INTEGRATION=1 1886 passed, 0 skipped; Vitest 300;
#   integration Playwright 40.
#   QUALITY AUDIT (2026-12-22, clean clone, Python 3.11): with a disposable
#   mongo:7 AND NOVAFLOW_REQUIRE_INTEGRATION=1 1780 passed, 0 skipped
#   (MONGODB_TEST_URL must name a database, e.g. .../novaflow_pytest).
#   UPGRADE PHASE 12 (2026-12-19): with a disposable mongo:7 AND
#   NOVAFLOW_REQUIRE_INTEGRATION=1 1577 passed, 0 skipped, 0 warnings.
#   UPGRADE PHASE 11 (2026-12-19): with a disposable mongo:7 AND
#   NOVAFLOW_REQUIRE_INTEGRATION=1 1574 passed, 0 skipped, 0 warnings, 92%.
#   UPGRADE PHASE 10 (2026-12-19): with a disposable mongo:7 AND
#   NOVAFLOW_REQUIRE_INTEGRATION=1 1566 passed, 0 skipped, 93% coverage.
#   ⚠ Restart `next start` after `npm run build`: a running server keeps
#   the old chunk manifest and changed pages fail to load.
#   UPGRADE PHASE 9 (2026-12-19): with a disposable mongo:7 AND
#   NOVAFLOW_REQUIRE_INTEGRATION=1 1550 passed, 0 skipped.
#   UPGRADE PHASE 8 (2026-12-19): with a disposable mongo:7 AND
#   NOVAFLOW_REQUIRE_INTEGRATION=1 1531 passed, 0 skipped.
#   UPGRADE PHASE 7 (2026-12-19): with a disposable mongo:7 AND
#   NOVAFLOW_REQUIRE_INTEGRATION=1 1523 passed, 0 skipped.
#   UPGRADE PHASE 6 (2026-12-19): with a disposable mongo:7 AND
#   NOVAFLOW_REQUIRE_INTEGRATION=1 1514 passed, 0 skipped.
#   UPGRADE PHASE 5 (2026-12-19): with a disposable mongo:7 AND
#   NOVAFLOW_REQUIRE_INTEGRATION=1 1501 passed, 0 skipped, 93% coverage.
#   ⚠ Run pytest in a shell WITHOUT the local stack's env (S3_BUCKET_NAME
#   etc.): sourcing it makes 28 upload tests fail on bucket names.
#   UPGRADE PHASE 4 (2026-12-19): with a disposable mongo:7 AND
#   NOVAFLOW_REQUIRE_INTEGRATION=1 1466 passed, 0 skipped, 93% coverage.
#   UPGRADE PHASE 3 (2026-12-19, after the Checkpoint B review): without
#   MONGODB_TEST_URL 1370 passed, 56 skipped; with a disposable mongo:7 AND
#   NOVAFLOW_REQUIRE_INTEGRATION=1 1426 passed, 0 skipped, 1 warning, 93%
#   coverage. Why 1416 -> 1338 -> 1426: docs/DEVELOPMENT_STATE.md item 1.
#   UPGRADE PHASE 2 (2026-12-15): without MONGODB_TEST_URL 1368 passed,
#   48 skipped; with a disposable mongo:7 1416 passed, 0 skipped, 1 warning,
#   93% coverage - on Windows and Linux (Docker), Python 3.11 and 3.14.
#   Upgrade Phase 1 figures:
#   without MONGODB_TEST_URL: 1233 passed, 29 skipped, 1 warning
#   with a disposable mongo:7: 1262 passed, 0 skipped, 1 warning, 93% coverage
#   (39 requires_mongodb + 46 requires_ffmpeg all passed). 1260 (before the
#   2 review-route tests) on Windows 3.11/3.14 and Linux (Docker) 3.11/3.14,
#   each installed from the lock.
#   The 1 warning is FastAPI 0.146.0 importing a deprecated OpenTelemetry
#   module (docs/security/DEPENDENCY_SECURITY.md §5) - not our code.
# Upgrade Phase 0 baseline: 1218 passed / 29 skipped; 1247 with mongo:7.
# Earlier note (Phase 10): 1212 passed, 26 skipped in 53.10s
#   The 26 remaining skips ALL need MONGODB_TEST_URL. A skip is NOT a pass.
#   FFmpeg 9.0.1 is now installed on this host, so the 29 formerly-skipped
#   FFmpeg tests RUN: 46 are marked requires_ffmpeg today (the file grew in
#   Phase 9.1). Before Phase 9.1 this read 1111 passed / 55 skipped, where
#   the 55 were 26 MongoDB + 16 extraction + 13 reconstruction.
```

## The original roadmap, phase by phase

Original-roadmap Phases 0 through 10.4 are **complete, committed, and pushed** (Phase 10 landed in `ea5b1c0` and `9b99f6a`; corrected 2026-12-13 — this line previously said Phase 10 was uncommitted). **Upgrade Phase 0** (2026-12-13) is described in §11.

| Phase | What landed |
| :-- | :-- |
| 0 | Repository correctly rooted, flattened, private, tracking `origin/main`. |
| 1 | Evidence-based audit and roadmap. |
| 2 | The four critical defects fixed, each with a regression test. |
| 3 / 3.5 | Authentication, authorization, ownership, upload handling; rate limiting, safe DB init, media-token log redaction, least-privilege IAM template. |
| 4 | End-to-end pipeline and job state machine. |
| 4.1 | Durable S3 source storage, worker leases, crash recovery, CloudFormation storage template. |
| 5 | Dead code removed, storage configuration reconciled to one contract, README rewritten. |
| 6 | Durable worker process, AWS client timeouts, retry classification with backoff, health/readiness probes, Scan replaced by Query on the request path. |
| 7 | Frontend connected to real compliance data; every fabricated panel removed; findings rendered for the first time; accessibility, TypeScript and API-layer cleanup. |
| 8 | Reviewed remediation workflow: proposal, owner approval, staleness detection, confidence gating, provider contract with a truthful unavailable state. **No image generated, no video modified.** |
| 9 | End-to-end correction from an owner-supplied image: validated asset storage, FFmpeg overlay reconstruction into a **new** video, output validation, re-analysis through the existing pipeline, and evidence-based verification. **Still no image generation; the original upload is never modified; FFmpeg was unavailable locally so its real-binary tests are skipped.** |
| 9.1 | FFmpeg 9.0.1 installed, so the real-binary tests ran for the first time. Three genuine defects fixed: an undecodable image made FFmpeg **block** for the full 301s timeout and that timeout was classified retryable; every happy-path image fixture in the suite was itself that undecodable payload; and `fake_s3` left three modules pointing at a real boto3 client, so 9 extraction tests called real AWS. Suite: 1169 passed / 26 skipped in 54.51s, down from 969s. |
| 10.1 | Playwright introduced (52 tests, 5 journeys) plus 18 backend tests for the `recover_jobs` dry-run boundary and 4 for a crash the browser found. Coverage measured: backend 90% statements, frontend 96.59%/89.78% branch. |
| 10.2 | CI and security workflows added (never yet run remotely). `next` 16.1.6 -> 16.4.2 clears a CRITICAL advisory; the **shipped** npm tree is now at 0 vulnerabilities. Full git-history gitleaks scan: 15 commits, no leaks. Three Python advisories assessed as present-but-not-exploitable. |
| 10.3 | `.agent/skills/video-audit/SKILL.md` corrected (it documented a bounding-box schema and a `timestamp_ms` field the code never used); README test/version/CI claims corrected; §9 q5 resolved. |
| 10.4 | Release checklist assessed against evidence; readiness recommendation recorded. |

**Phase 5 detail.** Deleted: the orphaned MongoDB/GridFS pipeline (`audit_manager.py`, `verifier.py`, `check_count.py`), `debug_probe.py`, `aws_config.py`, `frontend_backup/` (72 files), the stray `frontend/Video Compliance Dashboard/`, the orphan `/agents` and `/logs` duplicate routes, `infra/init_s3.py`, and `infra/iam_policy.yaml` — 82 files. `S3_BUCKET_NAME` is now required in production and validated; `MONGO_URI` and `Pillow` are gone with their only consumer. Regression tests assert the deleted modules stay deleted, that nothing imports `gridfs`, and that nothing reimplements the bucket fallback.

**Phase 7 detail.** Six views audited against the real route surface and
rewritten where they claimed more than the backend said. Removed: the invented
agent cluster and its metrics (`AgentsView`), the fabricated physical-security
"incidents" (`LogsView`), the unconditional "Audit Passed" card and its
companion fake telemetry (`ProjectDetailView`), the "VERIFIED" badge keyed to
a status the API never returns plus the LLaVA/Act-Agent filter tabs and the
"Post to Social" action (`ClientPortal`), the "Commander Niru" account screen
and the fake header indicators (`page.tsx`), the MDN placeholder video and the
"Network/Nodes" gauges (`HUDView`), and the false SHA-256/AES-256 footer and
non-functional role selector (`/login`). Added: `app/lib/jobs.ts` as the
single source of status and verdict wording, `app/components/ViolationList.tsx`
so a finding's description, severity, confidence, timestamp and frame are
visible at all (they previously existed only as half-second bounding-box
overlays), `app/components/ui/Feedback.tsx` for consistent loading/empty/error/
unavailable states, client-side upload validation against the configured
limits, abort-on-unmount throughout, and 189 new frontend tests. The API
client is now the only module reading `NEXT_PUBLIC_API_URL`. **No backend file
was modified** — `git diff` touches `frontend/`, the two READMEs, `.env.example`
and this file only.

**Phases 5 through 9 did NOT make the application production-ready.** Phase 5 made the architecture coherent; Phase 6 made job execution durable and removed a real class of data loss. Everything still open in §5 "Known remaining gaps" stands, and **nothing has ever run against real AWS or Bedrock** — no worker has run against real infrastructure and no process has been SIGKILLed, so crash recovery is verified as logic, not as observed behaviour.

**Phase 6 detail.** Execution split into two processes: the API queues durably and returns; `backend/worker.py` polls, claims under a lease, and runs. The durable queue is the existing MongoDB `videos` collection — **no SQS, no new AWS resource, no new IAM permission** (`docs/PIPELINE_ARCHITECTURE.md` §8.6 records why SQS was rejected). Also added: `backend/aws_clients.py` so every boto3 client has a finite timeout and a bounded retry budget (only `source_store` had one before); retryable-vs-permanent failure classification with exponential backoff via `not_before`; `/health/live`, `/health/ready` and `/health/worker`; and the per-video frame read moved from a full-table `Scan` to a key-based `Query`. The API response contract is unchanged in both execution modes, and a test asserts it.

**Phase 8 detail.** Resolved §9 q4 (see above) and built the review workflow
that question was blocking. New modules: `remediation_state.py` (12 states and
a validated transition table), `remediation.py` (proposal construction from a
persisted finding, fingerprinting, the confidence gate), `remediation_repo.py`
(MongoDB `remediations`, conditional owner-scoped writes), `image_provider.py`
(the provider contract plus `NullImageProvider`), `remediation_routes.py`
(7 routes), and `ownership.py` — `app.require_video_owner` moved there so the
new router reuses the ONE ownership check instead of a second copy (`app.py`
now delegates; external behaviour unchanged).

Also: `GET /violations/{id}` gained `detection_index` per detection (additive;
a test asserts the existing keys are unchanged), because `/violations`
flattens detections across frames so a client cannot otherwise address a
finding. `db_init` creates the new indexes non-destructively. A real bug was
found and fixed in the process: the analyzer stores bounding boxes as
`Decimal`, which `detections.BoundingBox.parse` rejects (it accepts only
int/float, because its input is model JSON) — so reading a stored box back
silently dropped it. `remediation._normalised_box` converts first.

**Phase 9 detail.** Resolved §9 q3 (see above). New modules:
`remediation_assets.py` (sniffed, bounded asset storage under a new private
prefix), `reconstruction.py` (one FFmpeg overlay pass; audio copied, duration
and dimensions preserved, output probed before anything trusts it),
`remediation_executor.py` (the claimed, leased service layer), and
`verification.py` (the only module that may set `verified` /
`verification_failed`, and only from the OUTPUT's persisted analysis).

Extended: the state machine gained `reconstructing` and the
`approved → asset_ready` edge; `remediation_repo` gained claim/lease/fencing
mirroring `video_repo`; `worker.py` drains the remediation queue in the same
loop and sweeps three recovery cases; `source_store.verify_key_belongs_to`
accepts two prefixes per video id (the invariant it protects is unchanged —
*the key names **this** video*); `aws_resources` gained
`remediation-assets/` and `remediated/`, with matching IAM and CloudFormation
lifecycle rules; four new routes (`/asset`, `/execute`, `/status`, `/output`).

~~⚠️ **FFmpeg was not installed on the development host**~~ **RESOLVED in
Phase 9.1.** FFmpeg 9.0.1 was installed and
`test_integration_ffmpeg_reconstruction.py` now **runs** — 25 tests, 25
passed. A real video *has* now been built by this code, and the overlay was
verified by sampling actual pixels: inside the window the region centre moved
from the source's `(253,253,0)` to `(219,38,38)`, the painted colour; before
the window, after it, and outside the region, the pixels are unchanged. The
source file is byte-identical afterwards (SHA-256 compared), and the output's
dimensions, duration (delta 0.000s) and audio stream are preserved.

**Phase 9.1 detail.** Installing FFmpeg exposed three real defects, each now
fixed with a regression test proven to fail without its fix:

| Defect | Where | Fix |
| :-- | :-- | :-- |
| An undecodable image made FFmpeg **block**, not fail. `-loop 1` on a padded PNG header consumed the full `RECONSTRUCTION_TIMEOUT_SECONDS` — measured at **301s** — and `_run` classifies a timeout as `retryable`, so all 3 attempts were spent on bytes that can never work. | `reconstruction.reconstruct` built the filter graph without ever probing the asset. | `probe_image` is now called **before** the graph is built. Refusal in ~0.1s, `retryable=False`, no partial output. `remediation_assets.validate_asset_bytes` independently probes at upload. |
| The test suite's `PNG` fixture *was* that payload — `b"\x89PNG\r\n\x1a\n" + b"\x00" * N` — so the whole remediation workflow was exercised with a file nothing could decode. | `test_remediation_execution.py`, `test_remediation_routes.py`, `test_reconstruction.py` | `conftest.real_png()` builds a genuine 16x16 PNG from `zlib`+`struct` (stdlib only, no Pillow, no committed binary); `conftest.real_jpeg()` is a real 224-byte JPEG. |
| **The suite made real AWS S3 calls.** `fake_s3` patched only `source_store._client`, but `analyzer`, `extractor` and `video_stitcher` bind `s3_client` at module scope. 9 extraction tests attempted a real `PutObject`, failing on `InvalidAccessKeyId`. Hidden for as long as those tests always skipped. | `tests/conftest.py` | The fixture now imports those three modules and binds the fake into each. `test_the_fake_s3_fixture_binds_every_module_scope_client` asserts it. **No charge was incurred and no object was written, but the suite had left the machine.** |

Also fixed: `test_a_short_ffmpeg_timeout_is_reported_not_hung` patched
`subprocess.Popen.wait` globally, which broke the ffprobe call that runs
*first* — it asserted a timeout it had never actually induced. The patch is
now scoped to the extraction process.

⚠️ **Still true after Phase 9.1:** no image is generated (the provider still
raises), the original upload is never modified, the overlay is a
**concealment** with hard edges — never call it seamless — and **nothing has
run against real AWS or Bedrock**. The 26 MongoDB integration tests remain
unexecuted.

~~**Phase 10 has not been started.**~~ *Stale — Phase 10 is committed (see the table above).*

⚠️ **Nothing in Phase 8 generated an asset or modified a video, and no code
path can.** `docs/REMEDIATION.md` §8 lists the four things Phase 9 must build,
in order, before any record may move to `verified`.

*Historical (the frontend has since been removed):* Deferred out of Phase 7: frontend views are not URL-addressable
(the shell switches views in client state), the audit detail view loads once
rather than polling, search and filtering are client-side over the
already-fetched list, there is still no end-to-end test from login to review
and no CI (Phase 10), and `.agent/skills/video-audit/SKILL.md` still documents
the wrong bounding-box schema (§2.5, Phase 10.3).

