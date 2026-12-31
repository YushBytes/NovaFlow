# Troubleshooting

Start with `python scripts/ops_check.py`, which reports what is unhealthy, and
`docker compose logs --tail 50 api worker`.

| What you see | Likely cause | What to do |
| :-- | :-- | :-- |
| Build stops with `invalid file request` | OneDrive is syncing the folder | Build from a copy: see [installation](../../README.md#installation) |
| Compose asks for `NOVAFLOW_...` values | `.env` is missing | `python scripts/init_local_env.py` |
| "Analysis is unavailable", or every job fails quickly | Ollama is not running, or the model is missing | Start Ollama, then `ollama pull qwen3.5:4b` |
| A job stays queued | One video is analysed at a time, or no worker runs | `docker compose ps worker`; `/status` shows live workers |
| A job is very slow | The model is loading or memory is short | Close heavy programs; compare with [CAPACITY.md](../quality/CAPACITY.md) |
| A job stopped when the laptop slept | Its lease ran out | Nothing: the worker takes it over after waking |
| "This file is not a video we can read" | Damaged file, or not MP4, MOV, WebM, MKV or AVI inside | Export it again as MP4 (H.264) |
| Sign-up asks for an invitation | `SIGNUP_MODE=invite`, the production default | [Issue one](OPERATIONS.md) |
| "Too many attempts" while testing | The limiter works; local clients share one address | Wait a minute |
| `/demo` says the live demo is not running | `GUEST_ACCESS` is off | `python scripts/demo_session.py local --guest` |
| Port 3000, 8000 or 8080 is in use | Another program | Stop it, or change the port in `compose.yaml` |
| 28 upload tests fail on bucket names | The shell has the stack's variables set | Run pytest in a clean shell |
