# xblocks-core e2e test cases <a href="https://playwright.dev/python/"><img src="https://playwright.dev/img/playwright-logo.svg" alt="Playwright" height="48"></a>

![E2E tests](https://img.shields.io/badge/E2E-browser_tests-8A2BE2?logo=testinglibrary&logoColor=white)
![Playwright](https://img.shields.io/badge/Playwright-Python-2EAD33)
![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)
![uv](https://img.shields.io/badge/uv-managed-DE5FE9?logo=uv&logoColor=white)
![License](https://img.shields.io/badge/license-AGPL--3.0-blue)

End-to-end browser tests for the XBlocks in [openedx/xblocks-core](https://github.com/openedx/xblocks-core).
They drive a real Open edX stack (for example a local [Tutor](https://docs.tutor.edly.io/) `tutor dev`
install) the way an author and a learner would: an author adds a block in Studio, edits and publishes it,
and a learner uses it in the LMS.

Covered so far: Word Cloud, Video (player, completion, course and library authoring, import/export), and Annotatable (learner view, course and library authoring).
See [`specs/`](specs/) for what each block's tests check.

A personal project by [farhan](https://github.com/farhan). Test scenarios are worked out agentically, then
saved as code, so they run deterministically. Re-running them through an AI agent each time would let the
prompt bias what gets tested; as code, every run checks exactly the same thing.

| | |
|---|---|
| Language | Python 3.12+ |
| Browser automation | [Playwright for Python](https://playwright.dev/python/) (sync API), in your installed Google Chrome |
| Test runner | [pytest](https://docs.pytest.org/) with [pytest-playwright](https://playwright.dev/python/docs/test-runners) |
| Dependencies and virtualenv | [uv](https://docs.astral.sh/uv/) (`pyproject.toml` + `uv.lock`) |
| Lint and format | [ruff](https://docs.astral.sh/ruff/), same rules as xblocks-core |
| Settings | `.env` file read with [python-dotenv](https://pypi.org/project/python-dotenv/) |

## Run the tests on your machine

You need:

- A running Open edX stack, such as Tutor in dev mode, with a **global staff** user and a **learner** user.
  To test your own changes to the blocks, mount your xblocks-core clone in it
  (`tutor mounts add /path/to/xblocks-core`).
- [uv](https://docs.astral.sh/uv/getting-started/installation/) and [Google Chrome](https://www.google.com/chrome/).
  The tests run in Chrome because Playwright's bundled Chromium can't play MP4 or HLS video.

Then:

```sh
git clone https://github.com/farhan/xblocks-core-e2e-test-cases.git
cd xblocks-core-e2e-test-cases
uv venv --python 3.12
make requirements
cp .env.example .env
```

In `.env`, set the two users the tests log in as:

- `STAFF_USERNAME`, `STAFF_PASSWORD`
- `LEARNER_USERNAME`, `LEARNER_PASSWORD`

The other values in [`.env.example`](.env.example) (URLs, test course, timeout) already match a local Tutor
dev stack. Change them only if yours differs. `.env` is git-ignored, and real environment variables take
precedence over it. The test course is created on the first run.

## Helpful commands

| Icon | Meaning |
|---|---|
| <img src="https://cdn.simpleicons.org/gnometerminal/6e7781" alt="headless" width="16"> | Headless, in the terminal |
| <img src="https://www.google.com/chrome/static/images/chrome-logo-m100.svg" alt="browser" width="16"> | Opens a browser window you can watch |
| ⏳ | Slow: runs many tests, or slows each step down |

<img src="https://cdn.simpleicons.org/gnometerminal/6e7781" alt="headless" width="16"> ⏳ Run every test, headless (about 10 minutes):

```sh
make test
```

<img src="https://www.google.com/chrome/static/images/chrome-logo-m100.svg" alt="browser" width="16"> ⏳ Watch the browser, slowed down so you can follow each step:

```sh
make test-headed
```

<img src="https://cdn.simpleicons.org/gnometerminal/6e7781" alt="headless" width="16"> ⏳ Only the Video tests:

```sh
uv run pytest tests/video
```

<img src="https://cdn.simpleicons.org/gnometerminal/6e7781" alt="headless" width="16"> One test, by name:

```sh
uv run pytest -k test_handout
```

<img src="https://cdn.simpleicons.org/gnometerminal/6e7781" alt="headless" width="16"> ⏳ Skip the tests that need youtube.com (offline):

```sh
uv run pytest -m "not youtube"
```

<img src="https://www.google.com/chrome/static/images/chrome-logo-m100.svg" alt="browser" width="16"> Step through a test with the Playwright Inspector:

```sh
PWDEBUG=1 uv run pytest -k test_handout
```

<img src="https://www.google.com/chrome/static/images/chrome-logo-m100.svg" alt="browser" width="16"> Open the trace of a failed test (traces are kept in `test-results/`):

```sh
ls test-results/
uv run playwright show-trace "test-results/<folder>/trace.zip"
```

Check and fix lint and formatting:

```sh
make quality
make format
```

Run `make` to list every target. `uv run <command>` uses `.venv` without activating it.

Some tests are expected to fail because of known bugs outside xblocks-core; they show as `x` (xfailed).
See [known-ignorable-tests.txt](known-ignorable-tests.txt).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Test data sources and licenses are in [assets/README.md](assets/README.md).

## License

[AGPL-3.0](LICENSE), the same license as xblocks-core.
