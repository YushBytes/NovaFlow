# Contributing

Open an issue before a pull request, so nobody writes something that cannot be
merged.

1. Set up the parts by hand: [development setup](docs/operations/DEVELOPMENT_SETUP.md).
2. Keep a change to one topic. Use [Conventional Commits](https://www.conventionalcommits.org/)
   (`feat:`, `fix:`, `docs:`, `test:`).
3. Add a test that fails without your change.
4. Before you push:

   ```bash
   cd backend && pytest
   cd ../frontend && npm run lint && npm run format:check && npm run typecheck && npm test
   ```

Rules that matter most here:

- Never show a scripted, saved or guessed result as a real one.
- Never commit a secret, a `.env` file or somebody else's media.
- Interface changes follow [DESIGN.md](DESIGN.md).
- A decision that is hard to undo gets a short record in
  [docs/architecture/decisions/](docs/architecture/decisions/).

Contributions are accepted under the [Apache License 2.0](LICENSE).
