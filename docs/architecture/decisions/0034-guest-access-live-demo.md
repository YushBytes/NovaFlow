# ADR 0034: A live demo without an account

Status: accepted for local use, 2026-12-31. Public exposure needs the owner.

## Context

A reviewer could watch a replay ("Try me") or receive a personal invitation.
Nobody could bring their own clip and see the real models work without the
operator's help. Opening sign-up is not an option: addresses are not verified
and one analysis occupies the whole machine for minutes.

## Decisions

1. **A guest is an ordinary account with no password and a short life.** It uses
   the same upload, queue, models, correction and verification as everyone else.
   There is no second pipeline, and nothing is simulated.
2. **Off by default** (`GUEST_ACCESS=false`). Turning it off also ends running
   guests, so it is the kill switch.
3. **Writes are refused unless listed** in `guest.BUDGETS`, checked inside
   `auth.get_current_user`, so a new route is closed to guests until someone
   lists it.
4. **Budgets are charged by one conditional update**, so parallel requests
   cannot overspend. New guests per day are capped for the whole deployment, and
   the cap fails closed.
5. **Everything is erased** after expiry, or when the guest ends the demo:
   records, files, and every stored version of each file. The worker's sweep
   finishes what a running job or a still-valid upload form delays.
6. **Three published policies are ready**, one written for the sample advert.
   Guests cannot edit policies, upload documents or start assisted reviews.
7. **The replay stays separate** and says it is a replay. When the live demo is
   off, `/demo` says so and starts nothing.

## Limits in the demo profile

| Limit | Value | Where |
| :-- | :-- | :-- |
| Upload / clip length | 30 MiB / 15 s | `scripts/demo_session.py` `GUEST_LIMITS` |
| Per guest | 3 uploads, 3 analyses, 3 corrections, 2 hours | `guest.BUDGETS`, `GUEST_TTL_MINUTES` |
| New guests | 20 a day, all visitors together; rate-limited per address | `GUEST_SESSIONS_PER_DAY`, `RATE_LIMIT_SIGNUP` |
| Work at once | 1 per guest, 3 queued in total | `compose.demo.yaml` |
| Money | none: only local models | `ANALYSIS_PROVIDER=ollama` |

## Consequences

- A stranger can still use up the day's places. The cap limits the damage to a
  known amount of work; it does not make the demo fair.
- `demo_session.py start --guest` keeps the email gate. An address open to
  anyone needs a host, a budget and the owner's approval:
  [hosting comparison](../../operations/ZERO_COST_DEPLOYMENT_FEASIBILITY.md).

Check: `backend/tests/test_guest.py` and `python scripts/guest_demo_check.py`.
