# Spec: Video block e2e tests

Status: implemented 2026-12-18 in `tests/video/` (all IDs below have tests)

What the Video block e2e tests must check, for a course unit and a v2 content library. How to build them
(page objects, helpers, task split) goes in the plan, not here.

## 1. Goal

Check that the Video block from xblocks-core (`video = xblock_video:VideoBlock` in openedx-platform) works
end to end:

- An author can create and edit a Video in a **course unit** and in a **v2 content library**, including
  every source format and transcripts in several languages.
- A learner can watch it in the **LMS**: every format plays, the player controls work, transcripts show
  and switch language, and completion is recorded.

Based on the "Video Block", "General XBlock Testing" and "Extracted Block Tests" tabs of the
*Manual Test Cases - Aximprovements* doc.

## 2. Scope

In scope:

- Studio course unit: add, edit, preview, publish.
- v2 content library: add, edit, publish, and use the library video in a course unit.
- LMS learner view: playback, player controls, transcripts, downloads, completion.
- Formats: YouTube, YouTube with transcripts, MP4, WebM, HLS.

Copy/paste, duplicate and delete are in [`generic-block.md`](generic-block.md).

Out of scope (later specs):

- XBlock asides.
- Thumbnail upload (needs a VAL video ID and `allowThumbnailUpload`), social sharing, the video gallery
  ("Select video") flow, and the video bumper.

## 3. Environment

| Item | Value |
|---|---|
| Stack | Tutor dev, openedx-platform master, xblocks-core mounted |
| Browser | Real Google Chrome: `--browser-channel chrome`. The bundled Chromium has no H.264, so MP4 and HLS can't play in it. |
| Network | Needed only for YouTube tests. All other media is served locally (see 4.2). |
| Users | Global staff (authoring) and learner, from `.env` |

## 4. Test data

### 4.1 Transcripts (`assets/transcripts/`)

The English, French and Urdu SRTs for the YouTube video
[`3E7hkPZ-HTk`](https://www.youtube.com/watch?v=3E7hkPZ-HTk). They share the same timings, with 281 cues
running to 13:40.

| File | Language code | Why it's useful |
|---|---|---|
| `video-transcript-eng.srt` | `en` | Default language |
| `video-transcript-fr.srt` | `fr` | Second language, accented text |
| `video-transcript-ur.srt` | `ur` | Right-to-left script |

Reference cues for assertions:

| Cue | Start | English text |
|---|---|---|
| 0 | 00:00:00,000 | Translator: Peter van de Ven Reviewer: Denise RQ |
| 1 | 00:00:10,792 | You probably don't realize (stored as `don&#39;t`) |
| 279 | 00:13:39,491 | (Applause) |

The files store apostrophes as `&#39;`. The player decodes them (section 7, Q1).

### 4.2 Video sources

| Format | Source | Served from |
|---|---|---|
| YouTube | Video ID `3E7hkPZ-HTk` | youtube.com (network) |
| MP4 | Short clip (H.264/AAC), a few seconds long, generated with ffmpeg | Playwright route on a fake host, e.g. `https://media.e2e.test/clip.mp4` |
| WebM | The same clip (VP9/Opus) | Same route |
| HLS | The same clip as `.m3u8` + segments | Same route |

The clip lasts a few seconds so that completion (95% watched) can be reached in the test. The route is set on
both the staff and learner contexts, because the Studio preview and the LMS player both load the media.

## 5. Test cases

IDs: `CU` course unit authoring, `LB` library authoring, `PL` learner player, `CP` completion.
Each test creates its own unit or library block, so tests run in any order.

### 5.1 Course unit authoring (Studio)

| ID | Test | Expected |
|---|---|---|
| CU-01 | Add a Video from the unit page ("Add Component: Video") | The editor dialog opens; after Save the unit preview shows one Video block |
| CU-02 | Set the display name, a YouTube ID, and save | The preview shows the new name; after reload the editor shows the same values |
| CU-03 | Set a source URL for each of MP4, WebM and HLS (one block each) | The preview player loads that source; after reload the editor shows the URL |
| CU-04 | Add fallback video URLs, then delete one | After reload only the remaining fallbacks are listed |
| CU-05 | Toggle "Allow video downloads" | After reload the checkbox keeps its value |
| CU-06 | Upload English, French and Urdu transcripts | Each row shows its language; after reload all three rows are there |
| CU-07 | Replace the French transcript with another file | The new content is served (check through Download or the LMS) |
| CU-08 | Delete the Urdu transcript (confirm "Delete") | After reload only English and French remain |
| CU-09 | Toggle "Allow transcript downloads" and "Show transcript in the video player by default" | After reload both keep their values; the LMS follows them (PL-09, PL-04) |
| CU-10 | Set a start and stop time | After reload the Duration section shows them; the LMS player starts at the start time |
| CU-11 | Upload a handout, then delete it | After reload the handout is gone; the LMS link appears and disappears with it |
| CU-12 | Add a license (Some Rights Reserved + options) | After reload the license fields keep their values |
| CU-13 | "Cancel" with unsaved changes → "Discard Changes and Exit" | Nothing is saved |
| CU-14 | "Preview" and "View Live Version" after publishing | Both show the Video with the saved settings |
| CU-15 | Publish the unit | The learner sees the Video in the LMS (feeds the PL tests) |

### 5.2 Library authoring (v2 content library)

| ID | Test | Expected |
|---|---|---|
| LB-01 | Create a Video in a library ("New" → "Video"), set a name and a source, save | The library lists the component; the block is created on save |
| LB-02 | Reopen the editor, upload English, French and Urdu transcripts | All three rows are listed after reload (stored as library assets `static/transcript-<lang>.srt`) |
| LB-03 | Replace and delete a library transcript | Same as CU-07 and CU-08 |
| LB-04 | Before the first save, open the Transcripts section | It shows "To add transcripts, save and reopen this video" |
| LB-05 | Edit the fields (name, source, downloads, duration, license) and reload | All fields keep their values |
| LB-06 | Publish the component | The library shows it as published |
| LB-07 | Add the published library video to a course unit and publish the unit | The learner sees it in the LMS with its transcripts in all three languages |
| LB-08 | Override the display name of the library video in the course | The course shows the override; the library keeps the original |
| LB-09 | Change the video in the library, publish, and sync the course copy | The course gets the change; course-side overrides stay (see xblocks-core#385) |

### 5.3 Learner player (LMS)

Run each of PL-01 to PL-03 once per format: YouTube, MP4, WebM, HLS.

| ID | Test | Expected |
|---|---|---|
| PL-01 | Open the unit | The player loads with no "No playable video sources found." error; the heading shows the display name |
| PL-02 | Play, then pause | The position slider moves while playing and stops when paused; the button label changes Play ↔ Pause |
| PL-03 | Seek with the position slider | The time display and the current transcript line follow |
| PL-04 | Transcript panel on and off ("Turn on transcripts" / "Turn off transcripts") | The panel shows and hides; with "show by default" off it starts hidden |
| PL-05 | Click a transcript line | The video seeks to that line's start time, and the line becomes current |
| PL-06 | Switch the language to French, then Urdu, from the language menu | The panel shows that language's text; Urdu renders right to left |
| PL-07 | Closed captions on and off | Caption text shows over the video and hides |
| PL-08 | Change the speed (e.g. 1.5x) and reload | The speed is applied and remembered |
| PL-09 | Download the transcript as .srt and as .txt | The files download with the current language's content; the links are absent when downloads are off |
| PL-10 | Mute, and change the volume | The volume control shows muted; the volume slider value changes |
| PL-11 | "Fill browser" and "Exit full browser" | The player fills the window and returns |
| PL-12 | Video download allowed | A download link for the video source is shown |
| PL-13 | Start/stop time set (CU-10) | Playback starts at the start time and stops at the stop time |

### 5.4 Completion

| ID | Test | Expected |
|---|---|---|
| CP-01 | Watch a short local clip to the end (or past 95%) | A `publish_completion` request with `completion: 1.0` succeeds once; the unit shows as complete and course progress updates |
| CP-02 | Watch only the first part, then leave | No completion is sent |

### 5.5 Import and export (one round trip)

Setup, done once per module: patch `assets/test-courses/Demo Course.tar.gz` in a temp folder, import it into
new course **A**, export A, import that export into new course **B**. IM-01 to IM-04 run on both A and B.

The patch adds:

- a `<handout src="/static/effectivemanagementpandemicguide.pdf"/>` to one Video (xblocks-core#376: such videos
  were dropped on import);
- a `<handout>` given as the archive's own `asset-v1:Lifelong+Demo101+2022…` key to another Video (it must be
  repointed to the target course);
- an inline `<video …>` element inside a vertical, next to the archive's pointer `<video url_name="…"/>` elements.

| ID | Test | Expected |
|---|---|---|
| IM-01 | All Videos imported; the YouTube Video's English transcript shows in the LMS player | 6 Videos; cue 1 is "You probably don't realize" |
| IM-02 | The `/static/` handout Video | It exists, and the learner's "Download Handout" serves this course's PDF |
| IM-03 | The `asset-v1:` handout Video | Its handout points at the target course, and the download works |
| IM-04 | Pointer and inline Videos | Both exist with their display names and sources |
| IM-05 | Round trip | Every Video's OLX in A's export equals B's export |

Checked 2026-12-18: all pass with xblocks-core#376; on xblocks-core `main` (without it) the `/static/` handout
Video is dropped on import, so IM-01, IM-02, IM-04 and IM-05 fail.

### 5.6 Other cases from the manual test doc (`test_more_cases.py`)

| ID | Test | Expected |
|---|---|---|
| VX-01 | Save a new Video without changing anything | It keeps its default name and shows a player |
| VX-02 | Upload a file that isn't a transcript | The editor shows an error and nothing is stored |
| VX-03 | Change the source URL of a published Video | Learners get the new source |
| VX-04 | Pause, and reload | The player resumes at the same position |
| VX-05 | Read the Video through the course blocks API | It lists the transcripts, and the pasted link as `fallback` ([open bug](https://github.com/openedx/xblocks-core/issues/397)) |
| VX-06 | Open the public and embedded views | No download links ([open bug](https://github.com/openedx/xblocks-core/issues/397)); skipped unless public video sharing is on |

## 6. Conventions

These follow the repo's rules in `.claude/CLAUDE.md`:

- Do setup through the APIs (course, library, library blocks, publish). Use the UI only for the flow under
  test.
- Locate elements by role and name. Where names repeat (Expand/Collapse, Actions dropdown, Languages,
  Video URL, Delete), scope the selector to the section or row first.
- Known bugs get `pytest.mark.xfail(strict=True, reason=...)`.

## 7. Findings from the stack

Checked on 2026-12-17 against the local Tutor dev stack (openedx-platform master, Chrome 159 headless).

| # | Question | Answer |
|---|---|---|
| Q1 | Does the player show `&#39;` as `'`? | Yes. Cue 1 shows as "You probably don't realize". |
| Q2 | Is the course Video editor a React modal or an iframe? | A React modal in the unit page itself, not an iframe. The legacy `XBlockEditor` page object doesn't apply. |
| Q3 | Is the video gallery ("Select video") flow on? | No. "Add Component: Video" creates the block and opens the editor directly. |
| Q4 | Can YouTube play headless in Chrome? | Yes. The YouTube iframe loads and playback advances, but it starts slowly, so wait on the time display rather than a fixed delay. |
| Q5 | Is completion tracking on? | Yes. The player config has `completionEnabled: true` and `completionPercentage: 0.95`. |
| Q6 | Add the library video to a course through the UI picker or the API? | Both: the API (`library_content_key`) for setup in most tests, and LB-07 uses the "Library Content" picker once. Meilisearch runs in Tutor dev. |

Other findings:

- The player always has a hidden "No playable video sources found." element. PL-01 must check that it's
  not *visible*, not that it's absent.
- A course transcript can be uploaded through the API with an empty `edx_video_id`. The server then
  creates an external video ID, and the transcript shows in the LMS.
- Studio answers HTTP 500, not 404, for a course that doesn't exist. `ensure_course` only creates the course
  on a 404, so it fails on a fresh course key. Fix this before the Video tests.

## 8. Bugs found by the tests

| Where | Bug | Test |
|---|---|---|
| frontend-app-authoring Video editor | For a new Video, "Show transcript in the video player by default" shows unchecked, but `show_captions` is unset and defaults to True, so learners see the transcript. Unchecking the already-unchecked box saves nothing. | `test_show_transcript_checkbox_matches_the_default` (strict xfail) |

Notes from implementing the spec:

- CU-07 and LB-03 check the replaced transcript through the editor's Download action.
- PL-05 (click-to-seek) runs on YouTube: the local clips are 6 s, but the transcript cues run to 13:40.
- LB-08 overrides the name with the title edit on the unit page: a course copy of a library Video has no
  Edit button. LB-09 syncs through `POST /api/contentstore/v2/downstreams/<key>/sync`.
