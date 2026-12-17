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

## Requirements

- A running Open edX stack, such as [Tutor](https://docs.tutor.edly.io/) in dev mode, with a global staff user and a
  learner user.
- [uv](https://docs.astral.sh/uv/getting-started/installation/)
- A local clone of [xblocks-core](https://github.com/openedx/xblocks-core), if you want to test your own
  changes to the blocks.

## 1. Configure `.env`

```sh
cp .env.example .env
```

Fill in the usernames and passwords of a global staff user and a learner on your stack, and change the URLs
if your stack doesn't use the Tutor defaults. `.env` is git-ignored, so each machine keeps its own copy. Real environment variables take
precedence over it.

| Variable | Purpose |
|---|---|
| `LMS_URL`, `STUDIO_URL`, `AUTHORING_MFE_URL` | Service URLs, without a trailing slash |
| `STAFF_USERNAME`, `STAFF_PASSWORD` | Global staff user that creates the course and components |
| `LEARNER_USERNAME`, `LEARNER_PASSWORD` | Learner who enrolls and uses the blocks |
| `COURSE_ORG`, `COURSE_NUMBER`, `COURSE_RUN`, `COURSE_NAME` | Course used by the tests. Created on the first run. |
| `E2E_TIMEOUT_MS` | Timeout for actions and assertions (default `30000`) |

## 2. Install

Create a virtual environment in `.venv`, using Python 3.12:

```sh
uv venv --python 3.12
```

Install the dependencies into it, then download Chromium:

```sh
make requirements
```

`uv run <command>` always uses `.venv`, so you don't need to activate it. To run commands without the
`uv run` prefix, activate it in your shell:

```sh
source .venv/bin/activate
```

## 3. Run

Headless (no browser window):

```sh
make test
```

Headed, to watch the browser:

```sh
uv run pytest --headed
```

Headed and slowed down, to follow each step live:

```sh
make test-headed
```

`make test-headed` waits 500 ms between actions. Pick your own delay with `--slowmo`:

```sh
uv run pytest --headed --slowmo 1000
```

One test, by name:

```sh
uv run pytest -k word_cloud
```

Step through the test with the Playwright Inspector:

```sh
PWDEBUG=1 uv run pytest
```

Open the trace of a failed test:

```sh
uv run playwright show-trace test-results/<test>/trace.zip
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

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[AGPL-3.0](LICENSE), the same license as xblocks-core.
