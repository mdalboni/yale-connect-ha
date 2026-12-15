## Summary

<!-- What does this PR change, and why? Link related issues (e.g. Closes #12). -->

## Type of change

<!-- The PR title must follow Conventional Commits, e.g. `feat(api): add ...`.
     release-please uses it to pick the next version and write the changelog. -->

- [ ] `feat`: new feature (minor bump)
- [ ] `fix`: bug fix (patch bump)
- [ ] `docs` / `test` / `refactor` / `chore` / `ci` / `build` (no release)
- [ ] Breaking change (`!` in the title and a `BREAKING CHANGE:` footer)

## Safety checklist

See the "Safety rules" section of [AGENTS.md](https://github.com/mdalboni/yale-connect-ha/blob/main/AGENTS.md).

- [ ] No lock/unlock or other command endpoint is called, and nothing changes device state
- [ ] `READ_ONLY_ENDPOINTS` is unchanged, **or** the change is explained below and approved
- [ ] No credentials, tokens, e-mails, names, `keyCode` values, serials or MAC addresses
      in code, tests, docs or screenshots
- [ ] `probe-output.json` and other local files are not committed

## API surface

<!-- New or changed endpoints, request fields or response parsing.
     Write "None" if there are none. Update docs/API.md (✅ / 📄 / ⛔). -->

None

## Testing

- [ ] `make check` passes (ruff, mypy strict, pytest)
- [ ] Tests added or updated for new behavior
- [ ] Tried against the live API with `make probe` (read-only), personal data removed from any output shared here
- [ ] Tried in Home Assistant (version: ...)

## Notes for reviewers

<!-- Anything that needs attention: trade-offs, follow-ups, screenshots. -->
