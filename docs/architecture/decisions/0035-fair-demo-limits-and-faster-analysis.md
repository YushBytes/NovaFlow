# ADR 0035: Fairer demo limits, a job deadline and two speed-ups

Status: accepted, 2026-12-31.

## Context

A review of ADR 0034 before the v1.1.0 release found five gaps:

- One address could take all 20 demo places of a day.
- An IPv6 customer owns a whole /64 network, so a limit per address did nothing.
- Limiter keys were plain hashes. All IPv4 addresses can be tried in minutes,
  so a hash alone did not hide them.
- Nothing bounded the whole of one analysis, only its parts.
- Turning guest access off stopped guests, but erased them only when their two
  hours ran out.

Profiling also showed avoidable waiting: the same frame was read by text
recognition twice, and the model started loading only after the preparation.

## Decisions

1. **At most 3 demo workspaces a day per client** (`GUEST_SESSIONS_PER_CLIENT`),
   on top of the daily total. IPv6 counts per /64. The demo profile started on
   this computer alone raises it to 20, because every visitor there is the owner.
2. **Limiter keys are HMACs** under the server's secret. No address is stored.
3. **An analysis has a deadline** (`MAX_JOB_SECONDS`, 2 hours by default, 15
   minutes in the demo). It ends as failed with a readable reason and frees its
   place.
4. **The kill switch erases at once.** With `GUEST_ACCESS=false`, the worker's
   next sweep cancels running guest jobs and removes every guest.
5. **Text recognition remembers the last 256 frames** by content, in memory.
6. **The model is loaded during the preparation**, with the same settings as the
   first real request. A failure there is reported by the first frame.

## Consequences

- People behind one office or mobile address share 3 places a day.
- Someone with several networks or a VPN can still take more. Stopping that
  needs a sign-in or a challenge, or a gate in front of the app.
- Changing the server's secret resets the limiter's counters.
- Speed: [before and after](../../quality/CAPACITY.md#faster-analysis-measured-2026-12-31).

## Rejected

- **Browser fingerprinting:** invasive, and easy to avoid.
- **Batching frames into one model request:** it changes the prompt the accuracy
  was measured with.
- **Fewer or smaller pictures:** faster, but it lowers what can be found.

Check: `test_guest.py`, `test_security_rate_limit.py`, `test_pipeline_attempts.py`,
`test_media_text.py`, `test_local_analysis.py`.
