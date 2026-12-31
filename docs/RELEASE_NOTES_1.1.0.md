# NovaFlow v1.1.0 (prepared, not released)

Tagging needs the owner's approval. Changes are listed in the
[changelog](../CHANGELOG.md).

**New:** check your own short clip with the real models, without an account:
`python scripts/demo_session.py local --guest`, then
<http://localhost:8080/demo>.

**Fixed:** a script renamed `.mp4` could make FFmpeg open another file (D-018).

## Upgrade and roll back

- Nothing to migrate. Rebuild: `docker compose up --build -d`.
- Guest access stays off unless `GUEST_ACCESS=true`.
- To go back, check out `v1.0.0` and rebuild. End guest sessions first:
  `python scripts/demo_session.py stop --wipe` removes only the demo's data.

## Evidence (2026-12-31)

| Check | Result |
| :-- | :-- |
| Backend, with real MongoDB and FFmpeg | 1,942 passed, 0 skipped |
| Frontend units | 315 passed |
| Browser, mocked API, new build | 64 passed, 2 skipped (each applies to one screen size) |
| Tests with the real models | 8 passed |
| Live demo end to end, real model | [0 failures](evaluation/guest-demo-2026-12-31.json): analysis 154 s, correction 88 s, all data erased |

The accuracy figures in [v1.0.0](RELEASE_NOTES.md) were not measured again: the
analysis prompts, model and matching rules have not changed.

## Known limitations

Everything in the [v1.0.0 notes](RELEASE_NOTES.md#known-limitations), plus:

- The live demo runs only where someone starts it. It is hosted nowhere.
- One visitor can use up the day's 20 demo places.
- Erasing can take about 15 minutes, until the last upload form expires.
