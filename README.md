# xblocks-core e2e test cases

End-to-end browser tests for the XBlocks in [openedx/xblocks-core](https://github.com/openedx/xblocks-core).
They drive a real Open edX stack (for example a local [Tutor](https://docs.tutor.edly.io/) `tutor dev`
install) the way an author and a learner would: an author adds a block in Studio, edits and publishes it,
and a learner uses it in the LMS.

This is a community project. It is not maintained by the Open edX project or Axim Collaborative.

## Language and tools

| | |
|---|---|
| Language | Python 3.12+ |
| Browser automation | [Playwright for Python](https://playwright.dev/python/) (sync API), Chromium |
| Test runner | [pytest](https://docs.pytest.org/) with [pytest-playwright](https://playwright.dev/python/docs/test-runners) |
| Dependencies and virtualenv | [uv](https://docs.astral.sh/uv/) (`pyproject.toml` + `uv.lock`) |
| Lint and format | [ruff](https://docs.astral.sh/ruff/), same rules as xblocks-core |
| Settings | `.env` file read with [python-dotenv](https://pypi.org/project/python-dotenv/) |
| Commit messages | [Conventional Commits](https://www.conventionalcommits.org/), as in the openedx repositories |

## Test cases

| Block | Test | What it checks |
|---|---|---|
| Word Cloud | `tests/test_word_cloud.py::test_author_creates_word_cloud_and_learner_submits_words` | Author adds the block in Studio, sets display name, number of inputs and instructions in the editor, checks the preview and publishes. Learner sees the configured block in the LMS, submits words, and sees them trimmed, lowercased and counted (`apple 67%`, `banana 33%`), drawn in the cloud, and still there after a reload. |

Each test covers only what needs the real platform (Studio, the LMS, MFEs and their iframes). Block logic,
handlers and JavaScript are tested in xblocks-core itself, with unit and JS tests.

## Requirements

- A running Open edX stack. The steps below use Tutor in dev mode.
- [uv](https://docs.astral.sh/uv/getting-started/installation/)
- A local clone of [xblocks-core](https://github.com/openedx/xblocks-core), if you want to test your own
  changes to the blocks.

## 1. Start Tutor with xblocks-core mounted

```sh
tutor mounts add /path/to/xblocks-core
tutor images build openedx-dev
tutor dev launch            # first time; afterwards: tutor dev start -d
```

Check that the platform loads the blocks from your clone:

```sh
tutor dev exec cms pip show xblocks-core     # "Editable project location: /mnt/xblocks-core"
```

Default Tutor URLs used by the tests:

| Service | URL |
|---|---|
| LMS | `http://local.openedx.io:8000` |
| Studio | `http://studio.local.openedx.io:8001` |
| Authoring MFE | `http://apps.local.openedx.io:2001/authoring` |

## 2. Create the test users

```sh
tutor dev do createuser --staff --superuser e2e_staff e2e_staff@example.com
tutor dev do createuser e2e_learner e2e_learner@example.com
```

Each command asks for a password. Use the same ones in `.env` in the next step.

## 3. Configure `.env`

```sh
cp .env.example .env
```

Fill in `STAFF_PASSWORD` and `LEARNER_PASSWORD`, and change the URLs if your stack doesn't use the Tutor
defaults. `.env` is git-ignored, so each machine keeps its own copy. Real environment variables take
precedence over it.

| Variable | Purpose |
|---|---|
| `LMS_URL`, `STUDIO_URL`, `AUTHORING_MFE_URL` | Service URLs, without a trailing slash |
| `STAFF_USERNAME`, `STAFF_PASSWORD` | Global staff user that creates the course and components |
| `LEARNER_USERNAME`, `LEARNER_PASSWORD` | Learner who enrolls and uses the blocks |
| `COURSE_ORG`, `COURSE_NUMBER`, `COURSE_RUN`, `COURSE_NAME` | Course used by the tests. Created on the first run. |
| `E2E_TIMEOUT_MS` | Timeout for actions and assertions (default `30000`) |

## 4. Install

```sh
make requirements           # uv sync + playwright install chromium
```

## 5. Run

```sh
make test                                       # headless
make test-headed                                # watch the browser, slowed down
uv run pytest -k word_cloud                     # one test
PWDEBUG=1 uv run pytest                         # step through with the Playwright Inspector
uv run playwright show-trace test-results/<test>/trace.zip   # trace of a failed test
```

Other targets: `make quality` (ruff lint and format check), `make format`, `make upgrade` (refresh
`uv.lock`). Run `make` to list them.

## How it works

Before the tests, each role logs in once through the API and saves its cookies to `.auth/` (git-ignored)
for the tests to reuse. The staff login also makes sure the course is ready:

1. Create the course if it doesn't exist.
2. Move its start date into the past if needed, so learners can see the content.
3. Add `word_cloud` to Advanced Settings → Advanced Module List.
4. Enroll the learner.

Every test then creates its own uniquely named unit, so runs don't affect each other and the suite can be
rerun any number of times.

## Layout

```
.env.example         # per-machine settings (URLs, users, course)
pyproject.toml       # dependencies, ruff and pytest config
conftest.py          # log in once per role, prepare the course; staff_page / learner_page / studio_api
config.py            # settings from env
api/openedx.py       # setup through HTTP APIs: login, course, unit, enroll
pages/
  studio.py          # Studio unit page + legacy XBlock editor
  lms.py             # learner unit page (Learning MFE)
  word_cloud.py      # the Word Cloud block's markup
tests/
  test_word_cloud.py
```

## Conventions

- Locate elements by role and label (`get_by_role`, `get_by_label`). Use CSS only where the UI gives
  nothing better, and say why in a comment.
- Use web-first `expect(...)` assertions. Never use fixed sleeps.
- Do setup through the APIs, and use the UI only for the flow under test.
- Mark known bugs with `pytest.mark.xfail(strict=True, reason=...)`. The test then fails once the bug is
  fixed, which reminds whoever fixed it to remove the marker.
- Failed tests keep a trace under `test-results/`, with a screenshot, DOM snapshot, console log and
  network log for every step. `test-results/` is cleared at the start of each run, so pass
  `--output <dir>` to keep the trace of an intermittent failure.

## Notes

- Blocks render in iframes: `xblock-iframe` in Studio, `#unit-iframe` in the LMS. Page objects expose them.
- **Wait for block JS before clicking.** In the LMS, blocks get `xblock-initialized` once their JS has run;
  clicking earlier does nothing. `LearnerUnitPage.goto` waits for it.
- **Avoid unnecessary Studio saves in setup.** Saving course settings makes Tutor dev reindex the whole
  course synchronously, which gets slow as test units accumulate. `ensure_course` saves only when something
  actually needs changing.
- Tutor dev's Django Debug Toolbar covers controls in those iframes. Every context hides it with an init
  script.
- Studio's per-component Edit button has no accessible name, so `StudioUnitPage.edit` matches it with CSS.

## Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `Missing required setting ...` | `.env` is missing or a value is empty. See step 3. |
| `Login as ... failed: HTTP 400` | Wrong username or password, or the user doesn't exist. See step 2. |
| A Studio or LMS page stays blank and the test times out | MFE dev servers are slow on the first load. Retry, or raise `E2E_TIMEOUT_MS`. |
| A click fails with "`#djDebug` ... intercepts pointer events" | The Django Debug Toolbar covers the control. Keep the init script that hides it (`conftest.py`). |
| The learner sees "course has not started" | The course start date is in the future. Setup fixes this; check that the staff user is global staff. |
| The learner clicks Save but nothing is sent | The block's JS hadn't run yet. Wait for `xblock-initialized` (`LearnerUnitPage.goto` does). |
| Setup times out on `POST /settings/details` | Saving course settings reindexes the whole course, which gets slow as test units pile up. Setup saves only when needed; for a fresh start, point `.env` at a new course (`COURSE_RUN`). |
| Code changes don't show up | Check that xblocks-core is mounted (step 1) and the dev servers reloaded: `tutor dev restart lms cms`. |

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[AGPL-3.0](LICENSE), the same license as xblocks-core.
