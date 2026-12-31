# Changelog

The format follows [Keep a Changelog](https://keepachangelog.com/), and versions
follow [Semantic Versioning](https://semver.org/).

## Unreleased

### Added

- A limited live demo at `/demo`: a visitor without an account runs the real
  models on a short clip, corrects it and checks the result. Off by default,
  with fixed budgets and automatic deletion
  ([ADR 0034](docs/architecture/decisions/0034-guest-access-live-demo.md)).
- Security policy, contributing guide, troubleshooting guide and this file.

### Security

- Videos must be in a real video container. A script renamed `.mp4` could make
  FFmpeg open another file in its temporary folder (D-018).

## 1.0.0 - 2026-12-26

First release: [release notes](docs/RELEASE_NOTES.md).
