# AGENTS.md

Guidance for AI coding agents and humans working on this repository.

## Project

A **read-only** Home Assistant custom integration for the Latin American **Yale Connect**
app (ASSA ABLOY). The cloud API was reverse engineered from the vendor's web app; see
[docs/API.md](docs/API.md). Planned work is in [docs/ROADMAP.md](docs/ROADMAP.md).

```
custom_components/yale_connect/   the integration (api.py has no HA imports)
scripts/probe.py                  standalone read-only probe of the live API
tests/                            offline tests (no network)
docs/                             API reference and roadmap
```

## Safety rules (non-negotiable)

1. **Never change the state of a real lock.** Do not call `DoorLock/DoorlockLockUnlock`,
   `Device/SwitchLockUnlock` or any other command endpoint. Do not run any "test" against
   the live API that could do so. Write support follows the plan in ROADMAP phase 2 and is
   tested only while someone is physically at the door.
2. **Keep the client read-only.** Every endpoint the client calls must be in
   `READ_ONLY_ENDPOINTS` in `api.py`. Do not widen that allowlist without explicit approval
   from the maintainer. Write features belong in a separate module with its own opt-in.
3. **Never send pending changes through `App/SyncAccount`.** The `find_write_markers`
   guard must stay in place.
4. **Never handle real credentials.** Do not type, store, log or commit e-mails, passwords,
   tokens, `keyCode` values, serials or names. Live tests run only through `make probe`, and
   the user types the credentials.
5. **Do not use the shared MQTT credentials** returned by `App/GetMqttConfiguration`.

## Development

Requires [uv](https://docs.astral.sh/uv/).

```bash
make install     # once
make check       # lint + typecheck + test — must pass before every commit
make lint-fix    # auto-fix ruff findings and format
```

- Python 3.13, ruff (config in `pyproject.toml`) and mypy `strict`.
- Do not add `# type: ignore` or `# noqa` without a short reason on the same line.
- Tests must not touch the network. Mock `_post` the way `FakeClient` does in `tests/test_api.py`.
- When you learn something new about the API, update `docs/API.md` and mark it
  ✅ verified, 📄 read from code or ⛔ write.

## Commits

Use [Conventional Commits](https://www.conventionalcommits.org/):

```
<type>(<scope>): <imperative summary, ≤ 72 chars>

<body: what changed and why, wrapped at 72 columns>
```

- **Types:** `feat`, `fix`, `docs`, `test`, `refactor`, `perf`, `chore`, `ci`, `build`.
- **Scopes (optional):** `api`, `coordinator`, `sensor`, `binary_sensor`, `config_flow`,
  `probe`, `docs`, `deps`.
- Write the summary in English and in the imperative mood ("add usage log sensor", not
  "added" or "adds").
- Keep each commit to one logical change. Do not mix refactors with behavior changes or
  formatting with logic.
- Each commit must pass `make check`, so the history stays bisectable.
- Mark breaking changes (renamed entities or config, removed options) with `!` after the
  type and a `BREAKING CHANGE:` footer.
- Any change that touches the network surface, such as a new endpoint or a new request
  field, must say so in the body.

Example:

```
feat(api): read usage log from GetAccessRegistersForHome

Adds AccessRecord parsing and a per-day query using the home's
UTC offset from timeZoneDescription (timeZoneOffset is always 0).
New read-only endpoint added to READ_ONLY_ENDPOINTS.
```

### Before committing

1. Run `make check`. It must be green.
2. Review the staged diff with `git diff --staged`. Look for credentials, tokens, real
   e-mails, names, `keyCode` values, serials or MAC addresses, including in test fixtures
   and docs.
3. Never commit `probe-output.json`, `.env`, `.venv/` or caches. They are in `.gitignore`;
   do not force-add them.
4. Stage files by name. Avoid `git add -A` unless you have reviewed `git status`.

## Branches and pushes

- `main` must always be releasable. Do not commit directly to `main`; use a branch:
  `feat/<topic>`, `fix/<topic>`, `docs/<topic>` or `chore/<topic>`.
- Push only when the user or maintainer asks. Agents never push on their own initiative.
- **Never force-push** to `main`. On your own branch, use `--force-with-lease`, never `--force`.
- Rebase on `main` before opening a PR. Squash fixup commits before merging.
- Open a PR for every change to `main`. The PR description says what changed, how it was
  tested (`make check`, probe output with personal data removed) and any API surface change.
- Never merge your own PR without review when it touches write paths or the endpoint allowlist.

## Releases

Releases are automated by [release-please](https://github.com/googleapis/release-please)
(`.github/workflows/release-please.yml`):

1. Every push to `main` updates an open **release PR**. That PR bumps the version in
   `manifest.json`, `pyproject.toml`, `uv.lock` and `version.txt`, and updates
   `CHANGELOG.md` from the Conventional Commit history.
2. Merging the release PR creates the `vX.Y.Z` tag and the GitHub release, which HACS reads.

- Never edit those versions or `CHANGELOG.md` by hand, and never create release tags manually.
- PRs are squash-merged, so **the PR title is the commit message**. It must be a valid
  Conventional Commit.
- While the version is 0.x, `feat` and breaking changes bump the minor version and `fix`
  bumps the patch version. The first release PR will be `0.1.0`.
