# NovaFlow

> Brands publish more video than people can check. NovaFlow reviews a video
> advert against a brand's own rules, shows the evidence for each issue, applies
> the correction a person approves, and checks the new video again.

![NovaFlow finding a rival brand in an advert, masking it after approval, and checking the corrected video](docs/demo.gif)

*Excerpts from a real run with local AI on an invented advert. Waiting is cut.*

### You vs AI: can you find the mistakes? (32 s, with sound)

https://github.com/user-attachments/assets/a4415b60-b419-4c2a-a73d-d295afca2826

*The advert and both brands are invented, and the narrator is an AI voice. The
results come from a real saved run, with waiting cut.*

| Try it | What happens |
| :-- | :-- |
| [**Interactive replay**](https://yushbytes.github.io/NovaFlow/try.html), in the browser | Click through saved results of real runs. No AI runs while you click |
| [Local live demo](#local-live-demo-on-your-own-clip), on your computer | The real models check your own short clip |
| Hosted live demo | **Not available yet** ([options and costs](docs/operations/HOSTING_COMPARISON.md)) |

More: [project page](https://yushbytes.github.io/NovaFlow/) ·
[recording of the app, 1 min 52 s](https://yushbytes.github.io/NovaFlow/#recording)

**What makes it hard:** a small local model notices things but is often sure of
the wrong ones. NovaFlow treats its answer as a claim. Exact wording must be
confirmed by text recognition, anything it could not check is never shown as
passed, and a correction counts only when a second analysis of the new video
agrees.

## Features

- **Write brand rules:** what must not appear, what must appear, exact wording,
  allowed names, spoken phrases and file limits. Published versions never change.
- **Review issues, not raw detections:** each has a time range, a marked region,
  the rule, a severity, and how certain it is and why.
- **Check text and speech:** on-screen text and English speech are read by
  dedicated models, so exact wording rests on evidence, not opinion.
- **Cite your guidelines:** upload brand documents; results link to the passage.
- **Use an assisted review:** a local model suggests the next step from a fixed
  list. Anything that runs a model or creates something waits for approval.
- **Correct a video:** blur, solid mask or cover image, fixed or following a
  moving object, with a preview. The original upload is never changed.
- **Verify the correction:** the new video is analysed again. The answer can be
  "gone", "still visible", "others remain" or "could not tell".
- **Export a report:** a snapshot that cannot be edited, for print or CSV.

## Tech Stack

- **Frontend:** Next.js 16, React 19, TypeScript (strict), Tailwind CSS 4, Radix UI, TanStack Query
- **Backend:** Python, FastAPI, Pydantic, PyMongo (async), a separate durable worker
- **Database and storage:** MongoDB 7, S3-compatible storage (SeaweedFS locally)
- **Media:** FFmpeg, OpenCV
- **Local AI:** Ollama, ONNX Runtime, faster-whisper ([models below](#ai-models))
- **Quality:** pytest, Vitest, Playwright, axe, GitHub Actions, gitleaks, pip-audit

## Getting Started

### Prerequisites

- Docker Desktop with 8 GB of memory, and about 10 GB of free disk
- Python 3.11 or newer
- [Ollama](https://ollama.com) 0.40 or newer

### Installation

```bash
git clone https://github.com/YushBytes/NovaFlow.git
cd NovaFlow
python scripts/init_local_env.py   # writes random secrets to .env
ollama pull qwen3.5:4b             # the vision model, about 3.4 GB
docker compose up --build -d       # then open http://localhost:3000
```

It costs nothing: everything runs on your machine and no cloud account is
needed. If the build stops with `invalid file request`, OneDrive is syncing the
folder and Docker cannot read it. Build from a copy, in PowerShell:

```powershell
$env:NOVAFLOW_BUILD_ROOT = python scripts/build_context.py; docker compose up --build -d
```

## Environment Variables

`init_local_env.py` creates `.env` for you. Git ignores that file; never commit
it. The Docker setup needs only these:

```
NOVAFLOW_JWT_SECRET_KEY=generated_random_value
NOVAFLOW_S3_ACCESS_KEY=generated_random_value
NOVAFLOW_S3_SECRET_KEY=generated_random_value
NOVAFLOW_S3_SSE_KEY=generated_random_value
```

Every optional setting is explained in [`.env.example`](.env.example).

## Usage

1. Open <http://localhost:3000> and create an account. A new install has no users.
2. Create a project and a brand policy, then publish the policy.
3. Upload an advert of up to 60 seconds and start the analysis.
4. Review the issues. Choose a correction, preview it and approve it.
5. Read the result of the second analysis, then create a report.

A 6-second advert takes about 71 seconds on the test laptop, and an 18-second
one takes 4.5 to 5.5 minutes.

### Local live demo on your own clip

No account needed. Pick a ready-made policy, upload a clip of up to 15 seconds,
approve a correction and see it checked again:

```powershell
python scripts/demo_session.py local --guest   # http://localhost:8080/demo
python scripts/demo_session.py stop --wipe     # stop it and delete its data
```

Each visitor gets 3 analyses and 3 corrections in a private workspace that is
erased after two hours ([limits and threats](docs/architecture/decisions/0034-guest-access-live-demo.md)).

## Screenshots

| Issues and evidence | Correction preview |
| :-- | :-- |
| ![Issue list beside the player, with the flagged region marked](site/media/workspace-desktop.png) | ![Correction editor with before and after frames](site/media/correction-desktop.png) |
| **Check of the corrected video** | **Report** |
| ![Result of analysing the corrected video](site/media/verdict-desktop.png) | ![Project report listing what is still open](site/media/report-desktop.png) |

## How It Works

```mermaid
flowchart LR
    B[Browser<br/>Next.js] --> A[FastAPI]
    B -- signed upload --> S[(S3-compatible<br/>storage)]
    A --> M[(MongoDB<br/>records and job queue)]
    A --> S
    W[Worker] --> M
    W --> S
    W --> F[FFmpeg and OpenCV<br/>sample, track, render]
    W --> T[RapidOCR and Whisper<br/>text and speech]
    W --> O[Ollama<br/>vision and planning]
```

1. **Sample.** FFmpeg takes one frame a second. Between them, text recognition
   alone looks four times a second for wording the policy lists.
2. **Analyse.** Text is read first, then the vision model checks each frame that
   changed. Its answers are validated and matched with the text.
3. **Group.** Repeated findings become one issue that ends at a scene cut.
4. **Approve.** A person approves one exact version of a correction.
5. **Verify.** A new video is rendered and analysed under the same policy
   version. Only that second analysis can report an issue as gone.

Design decisions, trade-offs and problems solved:
[**Engineering overview**](docs/ENGINEERING_OVERVIEW.md).

### AI models

| Purpose | Model | Runs on |
| :-- | :-- | :-- |
| Frame analysis, planning the assisted review | Qwen 3.5 4B (`qwen3.5:4b`) | Ollama |
| On-screen text | RapidOCR | ONNX Runtime |
| English speech | Whisper base.en | faster-whisper |
| Guideline search | bge-small-en-v1.5, combined with keyword search | ONNX Runtime |
| Cover images (optional) | LCM Dreamshaper v7 | ONNX Runtime |

Amazon Nova on Bedrock can replace the local vision model. It is billed, off by
default, and has **never been run against the live service**.

## Measured Results

Real local model runs on one laptop (Ryzen 5 5600H, 15 GB RAM, Radeon
RX 5500M 4 GB). The sets are small: read them as evidence of behaviour, not as an
accuracy guarantee.

| Check | Result |
| :-- | :-- |
| **27 harder clips, 21 violations**, frozen before the first run | 20 found, 1 missed, 3 false alarms. Precision 0.87 (95% interval 0.68-0.95), recall 0.95 (0.77-0.99), F1 0.91 |
| 10 adverts used during development, 12 violations | 12 found, 0 false alarms |
| One rival brand in 34 licensed photographs (24 December) | Precision 0.86, recall 1.00 (95% intervals 0.65-0.95 and 0.82-1.00) |
| Verdicts after a correction | 22 of 23 right; the wrong one, a false failure, is fixed |

All adverts are synthetic, with invented brands. **The weak spot is look-alikes:**
the three false alarms are a similar name, a similar logo and a similar claim.
The miss was a wordless logo shown for half a second.

Three kinds of evidence are kept apart:

- **Real AI evaluation:** the table above.
  [Method and every known miss](docs/quality/PRODUCT_QUALITY_REPORT.md).
- **Automated tests:** 2,344 different tests run on every push: 1,956 backend,
  315 frontend and 73 browser. Some run twice (two Python versions, two Node
  versions, two screen sizes) and are counted once. They use a scripted model, so
  they say nothing about AI accuracy. Eight more need the real models and run
  only on a developer's computer.
- **"Try me":** a replay of [saved real results](site/media/try/run.json).

## Security and Reliability

- Sessions live on the server and can be revoked. Requests that change data need
  a CSRF token. Passwords use Argon2id.
- Ownership is checked on every private route; someone else's id answers 404.
- Text found in videos or documents is treated as data and never picks a tool.
- Jobs are saved before the API answers. If a worker dies, another one takes the
  job over, and a failed re-run never replaces a good result.
- Nine CI jobs run tests, dependency audits and a secret scan on every push.

Details: [security assessment](docs/quality/SECURITY_ASSESSMENT.md) ·
[threat model](docs/security/THREAT_MODEL.md) ·
[operations, backup and restore](docs/operations/OPERATIONS.md).

## Deployment

Docker Compose runs everything on one machine. For a server, follow the
[runbook](docs/operations/DEPLOYMENT_RUNBOOK.md): checks before starting,
backup, restore and rollback. Hosting needs a machine that can hold a 3.4 GB
vision model, which no free service offers reliably
([options and costs](docs/operations/HOSTING_COMPARISON.md)). Something
not working? See [troubleshooting](docs/operations/TROUBLESHOOTING.md).

## Running the Tests

```bash
uv pip sync backend/requirements-dev.lock
cd backend && pytest               # API, worker and FFmpeg
cd ../frontend && npm ci && npm test
npm run test:e2e                   # browser, with a mocked API
```

MongoDB tests, real-model tests and running parts by hand:
[development setup](docs/operations/DEVELOPMENT_SETUP.md).

## Limitations

- **It assists a reviewer; it does not certify.** No issues means nothing was
  detected in the frames it looked at.
- A logo without readable text that shows for less than a second can be missed.
- **It confuses look-alikes:** 3 of 4 in the latest test were reported. Most ask
  for confirmation, but not always. Marked regions are approximate, more so for
  moving items.
- It is slow on a laptop and analyses one video at a time.
- Speech and guideline search work in English only.
- Corrections cover a region with hard edges; they do not repaint the picture.
- There is no email service, so addresses are not verified.
- The application is not hosted: there is no public live AI demo. No cloud path,
  Amazon Nova included, has been tested live.

## Folder Structure

```
NovaFlow/
├── backend/        # FastAPI, worker, AI pipeline and tests
├── frontend/       # Next.js application
├── site/           # Public project page and "Try me"
├── docs/           # Documentation, evidence and the demo GIF
├── infra/          # Demo proxy; AWS templates, never deployed
├── scripts/        # Setup, evaluation, backup and audit tools
├── compose.yaml    # The local stack
├── .env.example
├── LICENSE
└── README.md
```

All documents: [documentation index](docs/README.md).

## Contributing

Bug reports and questions are welcome as GitHub issues. Read
[CONTRIBUTING.md](CONTRIBUTING.md) before a pull request, and
[SECURITY.md](SECURITY.md) before reporting a vulnerability. What changed:
[CHANGELOG.md](CHANGELOG.md).

## License

[Apache License 2.0](LICENSE). Models, fonts and other components keep their own
licences: see [NOTICE](NOTICE) and the
[dependency review](docs/LICENSING_AND_VERSIONING.md).

## Author

**YushBytes**

- GitHub: [github.com/YushBytes](https://github.com/YushBytes)
- Portfolio: [NovaFlow project page](https://yushbytes.github.io/NovaFlow/)
