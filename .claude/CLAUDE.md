# xblocks-core e2e test cases

Playwright end-to-end tests, in Python, for the XBlocks in
[openedx/xblocks-core](https://github.com/openedx/xblocks-core). They run against a real Open edX stack
(usually Tutor in dev mode). Setup and run steps for people are in [README.md](../README.md).

## Commands

| Task | Command |
|---|---|
| Install dependencies | `make requirements` (tests run in the installed Google Chrome) |
| Run the tests headless | `make test` (needs a running stack and `.env`) |
| Run in a visible browser, slowed down | `make test-headed` |
| Lint and format check | `make quality` |
| Auto-fix lint and formatting | `make format` |
| Refresh `uv.lock` | `make upgrade` |
| Skip the tests that need youtube.com | `uv run pytest -m "not youtube"` |
| Regenerate the local video clips | `make media` (needs ffmpeg) |

- Use `uv run <command>`, never bare `pip` or `python`. Dependencies live in `pyproject.toml` and `uv.lock`.
- Run `make quality` before every commit.
- Commit messages follow [Conventional Commits](https://www.conventionalcommits.org/) (`test:`, `fix:`,
  `docs:`, `build:`, `chore:`). CI runs commitlint on pull requests.

## Layout

| Path | Purpose |
|---|---|
| `config.py` | `Settings` read from env and `.env` |
| `conftest.py` | Per-role login saved to `.auth/`, course setup, `staff_page` / `learner_page` / `studio_api` fixtures |
| `api/openedx.py` | Setup through HTTP APIs: login, course, units, blocks, transcripts, enrollment (`StudioApi`), v2 libraries (`LibraryApi`) |
| `media.py` | Serves `assets/media/` at `https://media.e2e.test/` through a Playwright route in every context |
| `pages/` | Page objects: `studio.py` (unit page, legacy editor, library picker), `lms.py` (Learning MFE unit), `library.py` (v2 library), `video_editor.py` (React Video editor, course and library), `video_player.py` (Video player), `problem.py` and `problem_editor.py` (Problem), `mfe_editor.py` (what the React editors share, and the Text editor), `annotatable.py` (Annotatable view and editor, course and library), one file per block's markup |
| `tests/test_<block>.py` | One test module per block |
| `tests/generic/` | Tests every extracted block must pass, run once per `BlockSpec` in `blocks.py` (`--block <type>` picks blocks): `test_course.py` (GC), `test_library.py` (GL), `test_olx.py` (GO) |
| `tests/problem/` | Problem tests: `test_learner_cases.py` (log cases as data in `cases.py`), `test_learner_behavior.py` (PB, problems in `behaviors.py`), `test_authoring.py` (PA); `course.py` builds the course that holds them all |
| `tests/annotatable/` | Annotatable tests: `test_player.py` (AN), `test_course_authoring.py` (CU), `test_library_authoring.py` (LB); fixtures in its `conftest.py` |
| `tests/video/` | Video tests: `test_player.py` (PL), `test_completion.py` (CP), `test_course_authoring.py` (CU), `test_library_authoring.py` (LB), `test_more_cases.py` (VX), `test_import_export.py` (IM, one module-scoped import → export → re-import round trip of a patched Demo Course); fixtures in its `conftest.py` |
| `specs/` | What each block's tests must check, with test IDs |
| `assets/` | Transcripts, course archives, and the generated clips in `assets/media/` (`scripts/make_media.sh`) |

## How a run works

Once per session, each role logs in through the API and saves its cookies to `.auth/` for the tests to
reuse. The staff login also prepares the course:

1. Create the course if it doesn't exist.
2. Move its start date into the past if needed, so learners can see the content.
3. Add the blocks under test (e.g. `word_cloud`) to Advanced Settings → Advanced Module List.
4. Enroll the learner.

Every test then creates its own uniquely named unit, so runs don't affect each other and the suite can be
rerun any number of times. Units share one section > subsection per session, because every block created
makes Studio reindex the course. Pass `own_subsection=True` to `create_unit` only when a test checks
subsection state (e.g. completion).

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
- A flow every block has belongs in `tests/generic/`; add a new block there with a `BlockSpec` first.
- In a test of an open bug, use `xfail(strict=True, raises=AssertionError)` and keep setup failures out of it
  (`precondition()` in `test_learner_behavior.py`), so a broken setup can't pass as the expected failure.
- Keep a block's page object in sync with its template in xblocks-core.
- Video tests: publish with the `publish_video` fixture and open the player with `watch`. Use the local clips
  (`mp4`, `webm`, `hls`, 6 s long) by default; mark YouTube tests `@pytest.mark.youtube`.

## Platform gotchas

- Blocks render in iframes: `iframe[name="xblock-iframe"]` in Studio, `#unit-iframe` in the LMS.
- In the LMS, wait for every `.xblock` to have `xblock-initialized` before clicking. Earlier clicks do
  nothing. `LearnerUnitPage.goto` already waits.
- After adding or saving a block, Studio can render it twice until the page reloads.
  `StudioUnitPage.reload_preview` handles this.
- Studio's legacy editor dialog reports as hidden while its content shows. Wait on its heading instead.
- `get_by_role` ignores hidden elements, so check `to_have_count(0)` rather than `to_be_hidden()` on `.first`.
- Studio's per-component Edit button has no accessible name. `StudioUnitPage.edit` matches it with CSS.
- The Learning MFE tells a block what is on screen only while the page scrolls. A block completed by viewing needs
  its top and its bottom seen, so scroll both ways (GC-10).
- "Edit Title" in the legacy editor saves in its own request. Wait for it before saving the content, or the content
  can be lost (CU-10).
- Tutor dev's Django Debug Toolbar (`#djDebug`) covers controls in iframes. `conftest.py` hides it with an
  init script; keep it.
- Saving course settings makes Tutor dev reindex the whole course. `ensure_course` saves only when a value
  must change; keep it that way.
- Studio answers 500, not 404, for a missing course on `/settings/details/`; `course_exists` uses the
  contentstore REST API instead.

- The library editor of legacy forms (Word Cloud, LTI) attaches its script on the iframe's `load` event; a click
  on Save before that does nothing. `LibrarySettingsEditor` waits for it.

### Problem

- Problem tests use the bare LMS page `/xblock/<key>` (`LearnerBlockPage`), which is much faster than the MFE.
- The result message shows only right after a submission. After a reload, check the score (`expect_score`).
- Scores print as "1/1" or "1.0/1.0"; `expect_score` accepts both.
- In the visual editor, enter feedback after the correct answers are set (`set_answers` does): changing the
  correct answer drops feedback (PA-08).
- A new numerical problem starts with a tolerance of 5, so 41 is correct for 42.
- Python in problems needs a sandbox; use the `python_sandbox` fixture so the test skips without one.
- Course HTML files are served with `Content-Security-Policy: sandbox`, so Custom JavaScript problems can't run
  unless `course_assets.allow_unsafe_asset_rendering` is on for the course.

### Annotatable

- The course editor is the legacy iframe modal; its "Editor" and "Settings" are links, "Edit Title" a button
  whose field is an unnamed textbox in the modal heading. The XML box is CodeMirror in courses (use
  `AnnotatableEditor.set_xml`), a plain textarea in v2 libraries (`studio_view` embed, "Edit component").
- Studio hides the Clear button while the name is the default: assert `to_have_count(0)`, not "inactive".
  Studio stores the name a block is created with; `unit_with_block` resets it with `display_name: null`.
- The learner's language is set to English in setup (`set_language`); toggle text is matched in English.
- The tooltip shows on "click mouseenter" and hides on "click mouseleave", so hover; a click shows then hides it.
- The library save URL ends with `/submit_studio_edits/`. The library editor iframe sometimes loads blank on
  Tutor dev; `LibraryPage.edit_annotatable` reloads once.
- CU-02..04, 06..11 and LB-01..04 test xblocks-core#387 and fail on a build without it.

### Video

- The Video editor is a React modal (`Editor Dialog`), not the legacy iframe editor. Its Save and Cancel
  buttons are named "Save changes and return to learning context" and "Discard changes and return to
  learning context". Names repeat across sections ("Collapse", "Delete", "Actions dropdown", "Video URL",
  "Languages"), so go through `VideoEditor.section()` or a transcript row.
- Transcript rows load after the editor opens; wait on the expected rows, not on the first render.
- Course transcripts live in edx-val under the block's `edx_video_id`. Uploading with an empty ID creates a
  new one and orphans earlier transcripts, so `StudioApi.upload_transcript` always sends the current ID.
  Library transcripts are block assets, uploaded through a short-lived `handler_url`.
- A library Video is created only on its first Save; transcripts can be added after saving and reopening.
- Library "Publish Changes (Draft)" opens an inline confirmation; the "Publish" button publishes.
- A course copy of a library block has no Edit button; override its name with the title edit
  (`StudioUnitPage.rename_library_copy`).
- The License select and its option checkboxes have no accessible names; `VideoEditor.license_type` and
  `license_option()` find them by structure.
- Player: the position slider moves in 5-second steps; the volume slider is inside an `aria-hidden`
  container; speed and language menus open on hover. Use `VideoPlayer`'s helpers.
- The player always contains a hidden "No playable video sources found." element; check it isn't visible.
- Transcript cues run to 13:40, but the local clips are 6 s, so click-to-seek is tested on YouTube.
- Course import (`StudioApi.import_course`) runs inline in Tutor dev and can leave the LMS block cache with
  only the course root. Publish the course root after an import (`api.publish(settings.course_usage_key)`).
- The import/export tests patch `assets/test-courses/Demo Course.tar.gz` at run time; don't edit the archive.

## Debugging failures

| Symptom | Cause / fix |
|---|---|
| `Missing required setting ...` | `.env` is missing or a value is empty. Copy `.env.example`. |
| `Login as ... failed: HTTP 400` | Wrong credentials in `.env`, or the user doesn't exist on the stack. |
| Page stays blank, test times out | MFE dev servers are slow on first load. Retry or raise `E2E_TIMEOUT_MS`. |
| Learner sees "course has not started" | Course start is in the future. Setup fixes it if the staff user is global staff. |
| Setup times out on `POST /settings/details`, or creating units takes 10 s+ | The course has too many blocks; each create reindexes it. Point `.env` at a new `COURSE_RUN`. |
| LMS blocks never get `xblock-initialized` | Tutor dev's slow bundles. `LearnerUnitPage.goto` reloads once; a second failure is real. |
| Studio 500 `ItemNotFoundError` for a just-created parent | Tutor dev race; `StudioApi.create_block` retries it. |
| Block code changes don't show up | xblocks-core isn't mounted in Tutor, or the dev servers need `tutor dev restart lms cms`. |

- Failed tests keep a trace in `test-results/`: `uv run playwright show-trace test-results/<test>/trace.zip`.
- `test-results/` is cleared on every run. Pass `--output <dir>` to keep the trace of an intermittent failure.

## Never commit

- `.env` and `.auth/`: they hold passwords and session cookies. Both are git-ignored.
- `.claude/settings.local.json`: personal Claude Code settings.
- Real usernames, passwords, hostnames or local paths in any committed file. Use `.env.example` placeholders.
