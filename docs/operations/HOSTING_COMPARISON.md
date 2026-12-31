# Where could the live demo run, and what would it cost?

Read on the providers' own pages on 2026-12-31. **Nothing was bought, started or
deployed.** Prices are before tax and change often, so check them again first.

## In short

- **Recommended:** a small ordinary server for the app, and a graphics card
  rented by the second on Modal for the vision model. About **€11-22 a month**
  for the server. The model's use fits in Modal's $30 of included computing at
  every traffic level below.
- **Simplest, but dearer:** one rented GPU server that runs the demo unchanged,
  from €214 a month plus a €209 setup fee.
- **Free and always on:** only Oracle's two ARM cores, whose speed with this
  model has not been measured.
- Until the owner approves a host, the public page offers the replay, and the
  live demo runs locally.

## What the app needs

| Part | Needs |
| :-- | :-- |
| Frontend, API, worker, database, file store | 2-4 CPU cores, 8 GB of memory, a disk that survives restarts, one web address |
| Vision model `qwen3.5:4b` | 3.1-3.4 GB of graphics memory. 8 GB is comfortable; 16 GB is the smallest size rented by the second |
| Text recognition and speech | the server's processor |

One visit is one analysis and one correction of a 12-second clip. On the
development laptop that is about 105 s plus 75 s, nearly all of it the vision
model. **The estimates below bill those same 180 seconds.** A rented card holds
the whole model where the laptop holds about 60% of it, so it should be faster,
but that was not measured.

## Options

| | Fits the app? | Cold start | Lasting storage | Changes needed | When idle | Can spending be stopped? |
| :-- | :-- | :-- | :-- | :-- | :-- | :-- |
| **[Hugging Face Spaces](https://huggingface.co/docs/hub/spaces-gpus)**, T4 small, $0.40/h | Everything must be packed into one container | Minutes: the whole stack starts | Not by default | Large | $9/month for the [PRO plan](https://huggingface.co/pricing) that a Docker Space requires. The card bills until its sleep time | Only by the sleep time or by pausing it |
| **[Modal](https://modal.com/pricing)**, T4, $0.000150/s | The model only | Model load, about 15 s here, plus the container | Volumes | Small: see below | $0; [stops after 60 s](https://modal.com/docs/guide/cold-start) without work | **Yes.** [Budgets](https://modal.com/docs/guide/budgets) cap usage, and work stops at the limit |
| **[RunPod Serverless](https://www.runpod.io/pricing)**, 16 GB, $0.58/h | The model only | As Modal, and [loading is billed](https://docs.runpod.io/serverless/pricing) | Network volume, $0.07/GB a month | Small to medium: its own job interface, or a load-balancing endpoint | About $0.70/month for 10 GB; stops after 5 s | Mostly: [prepaid credit](https://docs.runpod.io/accounts-billing/billing). Keep automatic top-up off |
| **[Cloud Run](https://cloud.google.com/run/pricing) with an L4**, $0.0001867/s plus processor and memory | The model only; the worker polls and the stores need a home | [About 5 s](https://docs.cloud.google.com/run/docs/configuring/services/gpu) plus the model load | A separate product | Medium | $0, but a card may [stay up to 10 minutes](https://docs.cloud.google.com/run/docs/about-instance-autoscaling) after its last request | Mostly: a [spend cap](https://docs.cloud.google.com/billing/docs/how-to/budgets-spend-caps) can pause Cloud Run, but not instantly, and the excess is billed. An ordinary budget only sends emails |
| **Dedicated GPU server**, [Hetzner GEX45](https://www.hetzner.com/dedicated-rootserver/gex44/), 24 GB | Yes, everything | None | Yes | None: `compose.demo.yaml` as it is | Full price | Yes: a fixed price |
| **Processor only**, [Hetzner CX53](https://www.hetzner.com/cloud/cost-optimized/) (16 shared cores, 32 GB) or [Oracle Always Free](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm) (2 ARM cores, 12 GB) | Yes | None | Yes | None on Intel/AMD; an ARM build for Oracle | Full price; Oracle free | Yes: fixed price, or free |
| **Hosted frontend and on-demand workers** | This is the recommended split. A frontend on its own host would break the single web address the sign-in cookie needs, so frontend and API stay together | as Modal | on the server | Small | the server's price | Yes |

Hetzner's page showed its cheapest cloud sizes as not available that day.

## Cost

Card time billed for one visit: the 180 s of work, 60 s to start twice, and the
wait before the card switches off twice. The 60 s start is an assumption; the
waits are the providers' default or maximum. Hugging Face: one start, a 2-minute
pause for reading, and a sleep time of 15 minutes.

| | Billed per visit | One analysis | One correction and check | 10 visits/month | 50 | 200 |
| :-- | --: | --: | --: | --: | --: | --: |
| Modal T4 with 4 cores, 8 GiB | 420 s | $0.05 | $0.04 | $0.92 | $4.62 | $18.49 |
| … after the $30 included each month | | $0 | $0 | **$0** | **$0** | **$0** |
| RunPod 16 GB, 5 s idle, 10 GB volume | 310 s | $0.03 | $0.02 | $1.20 | $3.20 | $10.69 |
| Cloud Run L4 with 4 cores, 16 GiB | up to 1,020 s | up to $0.22 | up to $0.21 | $2.97 | $14.83 | $59.30 |
| Hugging Face T4 small, sleeping after 15 min | 1,260 s | - | - | $10.40 | $16.00 | $37.00 |
| Hetzner GEX45 | - | - | - | €214 | €214 | €214 |
| Hetzner CX53, no card | - | - | - | €29.99 | €29.99 | €29.99 |

- Modal, RunPod and Cloud Run also need the small server: €10.99 (4 cores,
  8 GB) or €21.49 (8 cores, 16 GB) a month at Hetzner's listed prices.
- A visitor who uses all three analyses and corrections costs about three times
  as much. The demo's own limit of 20 visitors a day allows at most about 600
  visits a month, or roughly $55-170 on Modal without a budget. **Set the Modal
  budget to $30.**
- Processor only: the laptop needed 32 s a picture without its graphics chip
  and 24 s with it. Shared cloud cores were not measured.

How the numbers are made: `billed seconds x (card + cores + memory)`. Modal:
0.000150 + 4 x 0.0000131 + 8 x 0.00000222 = $0.00022/s. Cloud Run:
0.0001867 + 4 x 0.000018 + 16 x 0.000002 = $0.00029/s.

## Recommendation

**A small server with the demo stack, and the vision model on Modal.** It has the
lowest running cost here that needs no large change, nothing is billed for the
card while nobody visits, and the provider stops the work at a set amount.

What would have to be built and tested, after approval:

1. A Modal function that serves the same model file through Ollama, closed by
   Modal's [proxy tokens](https://modal.com/docs/guide/webhook-proxy-auth).
2. One internal route in the demo's web server that adds those tokens, so the
   app's `OLLAMA_URL` stays a private name and no token enters the app.
3. A test of answers, speed and cold start with the existing evaluation sets. The
   accuracy figures were measured on the laptop and must be measured again.
4. A real domain with HTTPS, and `TRUSTED_PROXY_COUNT` set to the true value.

**Privacy.** Frames from a visitor's clip would leave the server for Modal. Its
[security page](https://modal.com/docs/guide/security) describes how containers
are isolated and how long inputs are kept (up to 7 days for some). The demo page
would have to say so before an upload. On a single GPU server nothing leaves it.

**Security.** A public server must be updated and watched. The limits tested
locally carry over (below); the network ones do not exist until there is a host.

## Abuse limits: what is tested, and what needs a host

| Limit | State |
| :-- | :-- |
| 3 analyses, 3 corrections, 3 uploads per visitor, for 2 hours | Tested locally |
| 3 demo places a day per client, 20 in total, in one shared counter | Tested locally |
| One analysis at a time on the machine, one per visitor, 4 waiting in total | Tested locally |
| 15 minutes per analysis; memory, processor and size limits | Tested locally |
| Files and records erased; `GUEST_ACCESS=false` ends and erases everything | Tested locally |
| The true visitor address behind the provider's network | **Needs a host** |
| Protection against floods of traffic, and a challenge for automated visitors | **Needs a host** |
| A spending limit that the provider enforces | **Needs a host** |
| An alert when the queue is full or the worker has stopped | **Needs a host** |

Older research on free hosts: [ZERO_COST_DEPLOYMENT_FEASIBILITY.md](ZERO_COST_DEPLOYMENT_FEASIBILITY.md).
