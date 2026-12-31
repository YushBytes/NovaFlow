# Changelog

The format follows [Keep a Changelog](https://keepachangelog.com/), and versions
follow [Semantic Versioning](https://semver.org/).

## 1.1.0 - 2026-12-31

[Release notes](docs/RELEASE_NOTES_1.1.0.md). **There is no public live AI
hosting yet:** the live demo runs on your own computer.

### Added

- A limited live demo at `/demo`: a visitor without an account runs the real
  models on a short clip, corrects it and checks the result. Off by default,
  with fixed budgets and automatic deletion
  ([ADR 0034](docs/architecture/decisions/0034-guest-access-live-demo.md)).
- A second held-out evaluation set: 27 clips in nine harder conditions.
- A comparison of [hosting options and costs](docs/operations/HOSTING_COMPARISON.md).
- Security policy, contributing guide, troubleshooting guide and this file.

### Changed

- A frame's text is read once instead of twice, and the vision model loads while
  the video is being prepared
  ([ADR 0035](docs/architecture/decisions/0035-fair-demo-limits-and-faster-analysis.md)).
- One client can open 3 demo workspaces a day, and one IPv6 network counts as one
  client.
- An analysis that takes too long is stopped and its place freed
  (`MAX_JOB_SECONDS`).
- Turning guest access off erases guest data at once, not after two hours.
- `GET /health` reports the release version instead of `2.0-aws`.

### Security

- Videos must be in a real video container. A script renamed `.mp4` could make
  FFmpeg open another file in its temporary folder (D-018).
- Limiter keys are HMACs. A plain hash of an IPv4 address can be guessed.
- The Security workflow fails on any dependency advisory that has not been
  assessed. Before, it only printed them.
- Vulnerabilities can be reported privately on GitHub.

### Fixed

- `scripts/demo_session.py` needed the backend's Python packages on the host. It now
  needs only Docker and Python, as the README says.

## 1.0.0 - 2026-12-26

First release: [release notes](docs/RELEASE_NOTES.md).
