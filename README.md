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
| Browser automation | [Playwright for Python](https://playwright.dev/python/) (sync API), in your installed Google Chrome |
| Test runner | [pytest](https://docs.pytest.org/) with [pytest-playwright](https://playwright.dev/python/docs/test-runners) |
| Dependencies and virtualenv | [uv](https://docs.astral.sh/uv/) (`pyproject.toml` + `uv.lock`) |
| Lint and format | [ruff](https://docs.astral.sh/ruff/), same rules as xblocks-core |
| Settings | `.env` file read with [python-dotenv](https://pypi.org/project/python-dotenv/) |

## Requirements

- A running Open edX stack, such as [Tutor](https://docs.tutor.edly.io/) in dev mode, with a global staff user and a
  learner user.
- [uv](https://docs.astral.sh/uv/getting-started/installation/)
- [Google Chrome](https://www.google.com/chrome/). The tests run in it because Playwright's bundled Chromium
  can't play MP4 or HLS video.
- [ffmpeg](https://ffmpeg.org/), only to regenerate the test video clips (`make media`).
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

Install the dependencies into it:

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

Without the tests that need youtube.com (offline):

```sh
uv run pytest -m "not youtube"
```

Only the Video tests:

```sh
uv run pytest tests/video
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

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[AGPL-3.0](LICENSE), the same license as xblocks-core.
