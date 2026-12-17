# xblocks-core e2e test cases

Playwright end-to-end tests, in Python, for the XBlocks in
[openedx/xblocks-core](https://github.com/openedx/xblocks-core). They run against a real Open edX stack
(usually Tutor in dev mode). Setup and run steps for people are in [README.md](../README.md).

## Commands

| Task | Command |
|---|---|
| Install dependencies and Chromium | `make requirements` |
| Run the tests headless | `make test` (needs a running stack and `.env`) |
| Run in a visible browser, slowed down | `make test-headed` |
| Lint and format check | `make quality` |
| Auto-fix lint and formatting | `make format` |
| Refresh `uv.lock` | `make upgrade` |

- Use `uv run <command>`, never bare `pip` or `python`. Dependencies live in `pyproject.toml` and `uv.lock`.
- Run `make quality` before every commit.
- Commit messages follow [Conventional Commits](https://www.conventionalcommits.org/) (`test:`, `fix:`,
  `docs:`, `build:`, `chore:`). CI runs commitlint on pull requests.

## Layout

| Path | Purpose |
|---|---|
| `config.py` | `Settings` read from env and `.env` |
| `conftest.py` | Per-role login saved to `.auth/`, course setup, `staff_page` / `learner_page` / `studio_api` fixtures |
| `api/openedx.py` | Setup through HTTP APIs: login, course, unit, enrollment |
| `pages/` | Page objects: `studio.py` (unit page + legacy editor), `lms.py` (Learning MFE unit), one file per block's markup |
| `tests/test_<block>.py` | One test module per block |

## How a run works

Once per session, each role logs in through the API and saves its cookies to `.auth/` for the tests to
reuse. The staff login also prepares the course:

1. Create the course if it doesn't exist.
2. Move its start date into the past if needed, so learners can see the content.
3. Add the blocks under test (e.g. `word_cloud`) to Advanced Settings → Advanced Module List.
4. Enroll the learner.

Every test then creates its own uniquely named unit, so runs don't affect each other and the suite can be
rerun any number of times.

## Writing tests

- Test only what needs the real platform: Studio add/edit/publish, and the learner flow in the LMS. Block
  logic, handlers and JS belong in xblocks-core's own unit and JS tests.
- Locate elements by role and label (`get_by_role`, `get_by_label`). Use CSS only where the UI gives nothing
  better, and say why in a comment.
- Use web-first `expect(...)` assertions. Never use fixed sleeps (`time.sleep`, `wait_for_timeout`).
- Do setup through the APIs in `api/openedx.py`. Use the UI only for the flow under test.
- Each test creates its own uniquely named unit (`studio_api.create_unit(...)`), so runs stay independent.
- Mark known bugs with `pytest.mark.xfail(strict=True, reason=...)`, so the test fails once the bug is fixed.
- A new block that must be enabled in Advanced Settings goes into `StudioApi.ensure_course`.
- Keep a block's page object in sync with its template in xblocks-core.

## Platform gotchas

- Blocks render in iframes: `iframe[name="xblock-iframe"]` in Studio, `#unit-iframe` in the LMS.
- In the LMS, wait for every `.xblock` to have `xblock-initialized` before clicking. Earlier clicks do
  nothing. `LearnerUnitPage.goto` already waits.
- After adding or saving a block, Studio can render it twice until the page reloads.
  `StudioUnitPage.reload_preview` handles this.
- Studio's legacy editor dialog reports as hidden while its content shows. Wait on its heading instead.
- `get_by_role` ignores hidden elements, so check `to_have_count(0)` rather than `to_be_hidden()` on `.first`.
- Studio's per-component Edit button has no accessible name. `StudioUnitPage.edit` matches it with CSS.
- Tutor dev's Django Debug Toolbar (`#djDebug`) covers controls in iframes. `conftest.py` hides it with an
  init script; keep it.
- Saving course settings makes Tutor dev reindex the whole course. `ensure_course` saves only when a value
  must change; keep it that way.

## Debugging failures

| Symptom | Cause / fix |
|---|---|
| `Missing required setting ...` | `.env` is missing or a value is empty. Copy `.env.example`. |
| `Login as ... failed: HTTP 400` | Wrong credentials in `.env`, or the user doesn't exist on the stack. |
| Page stays blank, test times out | MFE dev servers are slow on first load. Retry or raise `E2E_TIMEOUT_MS`. |
| Learner sees "course has not started" | Course start is in the future. Setup fixes it if the staff user is global staff. |
| Setup times out on `POST /settings/details` | Course reindex is slow. Point `.env` at a new `COURSE_RUN`. |
| Block code changes don't show up | xblocks-core isn't mounted in Tutor, or the dev servers need `tutor dev restart lms cms`. |

- Failed tests keep a trace in `test-results/`: `uv run playwright show-trace test-results/<test>/trace.zip`.
- `test-results/` is cleared on every run. Pass `--output <dir>` to keep the trace of an intermittent failure.

## Never commit

- `.env` and `.auth/`: they hold passwords and session cookies. Both are git-ignored.
- `.claude/settings.local.json`: personal Claude Code settings.
- Real usernames, passwords, hostnames or local paths in any committed file. Use `.env.example` placeholders.
