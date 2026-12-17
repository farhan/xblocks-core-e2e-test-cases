# Contributing

Contributions are welcome: new tests for other xblocks-core blocks, fixes, and docs.

## Before you open a pull request

1. Set up and run the suite as described in the [README](README.md).
2. Run `make format` and `make quality`.
3. Run the tests against a local Tutor stack (`make test`) and say in the PR which Tutor / Open edX
   release you used.
4. Write commit messages in [Conventional Commits](https://www.conventionalcommits.org/) form
   (`test: ...`, `fix: ...`, `docs: ...`, `build: ...`, `chore: ...`). CI checks them.

## Adding a test for another block

1. Add a page object for the block's markup in `pages/<block>.py`.
2. If the block must be enabled in Advanced Settings, add it in `StudioApi.ensure_course` (`api/openedx.py`).
3. Add `tests/test_<block>.py`. Create a fresh unit per test with `studio_api.create_unit(...)`.
4. Add a row to the "Test cases" table in the README.

Keep each test to what only the real platform can check. Block logic belongs in xblocks-core's own unit
and JS tests.

## Never commit secrets

`.env` and `.auth/` hold passwords and session cookies. Both are git-ignored; keep them that way.
