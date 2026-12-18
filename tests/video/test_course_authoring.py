"""
Authoring a Video in a course unit with the authoring MFE's Video editor (spec section 5.1, CU-*).

Each test creates its own unit through the API and drives the editor in the UI. "Reopen" means
reloading the unit page and opening the editor again, so values come back from the server.
"""

import pytest
from playwright.sync_api import expect

from media import CLIPS
from pages.lms import LearnerUnitPage
from pages.studio import StudioUnitPage
from pages.video_editor import VideoEditor
from pages.video_player import VideoPlayer
from tests.video.conftest import TRANSCRIPTS, YOUTUBE_ID, unique

LANGUAGES = {"en": "English", "fr": "French", "ur": "Urdu"}
EN_CUE_1 = "You probably don't realize"


def reopen(unit: StudioUnitPage, video: str) -> VideoEditor:
    unit.reload_preview(video)
    return unit.edit_video(video)


def test_add_a_video(course_unit):
    """CU-01: "Add Component: Video" opens the editor, and saving adds one Video to the unit."""
    unit = course_unit("CU-01").page

    video, editor = unit.add_video()
    editor.set_video_url(f"https://youtu.be/{YOUTUBE_ID}")
    editor.save()

    unit.reload_preview(video)
    expect(unit.block(video)).to_have_count(1)
    assert "type@video" in video


def test_display_name_and_youtube_source(course_unit):
    """CU-02: the display name and YouTube URL are saved, shown in the preview, and come back on reopen."""
    unit = course_unit("CU-02").page
    name = unique("CU-02 video")

    video, editor = unit.add_video()
    editor.set_display_name(name).set_video_url(f"https://youtu.be/{YOUTUBE_ID}").save()

    unit.reload_preview(video)
    expect(unit.preview.get_by_role("heading", name=name)).to_be_visible()
    editor = unit.edit_video(video)
    expect(editor.title).to_contain_text(name)
    expect(editor.video_urls.first).to_have_value(f"https://youtu.be/{YOUTUBE_ID}")
    editor.cancel()


@pytest.mark.parametrize("source", ["mp4", "webm", "hls"])
def test_html5_sources(source, course_unit, staff_page):
    """CU-03: an MP4, WebM or HLS URL is saved, plays in the Studio preview, and comes back on reopen."""
    unit = course_unit(f"CU-03 {source}").page

    video, editor = unit.add_video()
    editor.set_video_url(CLIPS[source]).save()

    unit.reload_preview(video)
    VideoPlayer.in_unit(staff_page, unit.preview, video).wait_until_ready()
    editor = unit.edit_video(video)
    expect(editor.video_urls.first).to_have_value(CLIPS[source])
    editor.cancel()


def test_fallback_videos(course_unit):
    """CU-04: fallback URLs are saved; a deleted one is gone after reopening."""
    unit = course_unit("CU-04").page

    video, editor = unit.add_video()
    editor.set_video_url(CLIPS["mp4"]).add_fallback_url(CLIPS["webm"]).add_fallback_url(CLIPS["hls"]).save()

    editor = reopen(unit, video)
    expect(editor.video_urls).to_have_count(3)
    editor.delete_fallback_url(CLIPS["webm"]).save()

    editor = reopen(unit, video)
    expect(editor.video_urls).to_have_count(2)
    expect(editor.video_urls.nth(1)).to_have_value(CLIPS["hls"])
    editor.cancel()


def test_allow_video_downloads(course_unit):
    """CU-05: "Allow video downloads" keeps its value."""
    unit = course_unit("CU-05").page

    video, editor = unit.add_video()
    editor.set_video_url(CLIPS["mp4"])
    editor.allow_video_downloads.check()
    editor.save()

    editor = reopen(unit, video)
    expect(editor.allow_video_downloads).to_be_checked()
    editor.allow_video_downloads.uncheck()
    editor.save()

    editor = reopen(unit, video)
    expect(editor.allow_video_downloads).not_to_be_checked()
    editor.cancel()


def upload_all_transcripts(editor: VideoEditor) -> None:
    for language, name in LANGUAGES.items():
        editor.upload_transcript(name, TRANSCRIPTS[language])


def test_upload_transcripts(course_unit):
    """CU-06: English, French and Urdu transcripts upload and are all listed after reopening."""
    unit = course_unit("CU-06").page
    video, editor = unit.add_video()
    editor.set_video_url(CLIPS["mp4"]).save()
    editor = unit.edit_video(video)

    upload_all_transcripts(editor)
    editor.save()

    editor = reopen(unit, video)
    expect(editor.transcript_languages).to_have_text(list(LANGUAGES.values()))
    editor.cancel()


def test_replace_transcript(course_unit):
    """CU-07: replacing the French transcript serves the new file."""
    unit = course_unit("CU-07").page
    video, editor = unit.add_video()
    editor.set_video_url(CLIPS["mp4"]).save()
    editor = unit.edit_video(video)
    editor.upload_transcript("French", TRANSCRIPTS["fr"])

    editor.replace_transcript("French", TRANSCRIPTS["en"])
    editor.save()

    editor = reopen(unit, video)
    assert EN_CUE_1 in editor.download_transcript("French").replace("&#39;", "'")
    editor.cancel()


def test_delete_transcript(course_unit):
    """CU-08: a deleted transcript is gone after reopening; the others stay."""
    unit = course_unit("CU-08").page
    video, editor = unit.add_video()
    editor.set_video_url(CLIPS["mp4"]).save()
    editor = unit.edit_video(video)
    upload_all_transcripts(editor)

    editor.delete_transcript("Urdu")
    editor.save()

    editor = reopen(unit, video)
    expect(editor.transcript_languages).to_have_text(["English", "French"])
    editor.cancel()


def published_player(learner_page, settings, unit_key: str, video: str) -> VideoPlayer:
    lms = LearnerUnitPage(learner_page, settings).goto(unit_key)
    return VideoPlayer.in_unit(learner_page, lms.content, video).wait_until_ready()


def test_transcript_settings(course_unit, learner_page, settings):
    """CU-09: the two transcript checkboxes keep their values, and the LMS follows them."""
    unit_key, unit = course_unit("CU-09")
    video, editor = unit.add_video()
    editor.set_video_url(CLIPS["mp4"]).save()
    editor = unit.edit_video(video)
    editor.upload_transcript("English", TRANSCRIPTS["en"])

    editor.allow_transcript_downloads.check()
    # Check, then uncheck, so the editor sends an explicit "false" (see the next test).
    editor.show_transcript_by_default.check()
    editor.show_transcript_by_default.uncheck()
    editor.save()

    editor = reopen(unit, video)
    expect(editor.allow_transcript_downloads).to_be_checked()
    expect(editor.show_transcript_by_default).not_to_be_checked()
    editor.cancel()
    unit.publish()

    player = published_player(learner_page, settings, unit_key, video)
    expect(player.download_srt).to_be_visible()
    expect(player.transcript).to_be_hidden()


@pytest.mark.xfail(
    strict=True,
    reason=(
        "For a new Video the editor shows 'Show transcript in the video player by default' unchecked, "
        "but show_captions is unset and defaults to True, so learners see the transcript. Unchecking the "
        "already-unchecked box saves nothing. Remove this marker once the editor shows the default."
    ),
)
def test_show_transcript_checkbox_matches_the_default(course_unit):
    """CU-09: the "show by default" checkbox shows the block's effective value (True for a new Video)."""
    unit = course_unit("CU-09 default").page
    video, editor = unit.add_video()
    editor.set_video_url(CLIPS["mp4"]).save()
    editor = unit.edit_video(video)
    editor.upload_transcript("English", TRANSCRIPTS["en"])

    expect(editor.show_transcript_by_default).to_be_checked(timeout=5_000)


def test_start_and_stop_time(course_unit, learner_page, settings):
    """CU-10: start and stop time keep their values, and the LMS plays only that part."""
    unit_key, unit = course_unit("CU-10")
    video, editor = unit.add_video()
    editor.set_video_url(CLIPS["mp4"]).set_duration("00:00:02", "00:00:04").save()

    editor = reopen(unit, video)
    expect(editor.start_time).to_have_value("00:00:02")
    expect(editor.stop_time).to_have_value("00:00:04")
    editor.cancel()
    unit.publish()

    player = published_player(learner_page, settings, unit_key, video)
    player.play()
    player.wait_until_position(2)
    player.expect_playing(False)
    player.wait_until_position_between(3, 4)


def test_handout(course_unit, learner_page, settings, tmp_path):
    """CU-11: an uploaded handout is offered to learners; once deleted it's gone."""
    handout = tmp_path / f"{unique('handout').replace(' ', '-')}.txt"
    handout.write_text("Handout for the Video e2e tests.\n")
    unit_key, unit = course_unit("CU-11")
    video, editor = unit.add_video()
    editor.set_video_url(CLIPS["mp4"]).upload_handout(handout).save()
    unit.reload_preview(video)
    unit.publish()

    player = published_player(learner_page, settings, unit_key, video)
    expect(player.block.get_by_role("link", name="Download Handout")).to_be_visible()

    editor = unit.edit_video(video)
    editor.delete_handout().save()
    unit.reload_preview(video)
    unit.publish()

    player = published_player(learner_page, settings, unit_key, video)
    expect(player.block.get_by_role("link", name="Download Handout")).to_have_count(0)


def test_license(course_unit):
    """CU-12: a Creative Commons license and its options keep their values."""
    unit = course_unit("CU-12").page
    video, editor = unit.add_video()
    editor.set_video_url(CLIPS["mp4"]).add_license("Creative Commons", "Noncommercial").save()

    editor = reopen(unit, video)
    expect(editor.license_type).to_have_value("creative-commons")
    expect(editor.license_option("Noncommercial")).to_be_checked()
    editor.cancel()


def test_cancel_discards_changes(course_unit):
    """CU-13: Cancel → "Discard Changes and Exit" saves nothing."""
    unit = course_unit("CU-13").page
    name = unique("CU-13 video")
    video, editor = unit.add_video()
    editor.set_display_name(name).set_video_url(CLIPS["mp4"]).save()

    editor = reopen(unit, video)
    editor.set_display_name("Not saved")
    editor.cancel()

    editor = reopen(unit, video)
    expect(editor.title).to_contain_text(name)
    editor.cancel()


def test_preview_and_view_live_version(course_unit, staff_page):
    """CU-14: "Preview" and "View live version" both show the saved Video."""
    unit_key, unit = course_unit("CU-14")
    name = unique("CU-14 video")
    video, editor = unit.add_video()
    editor.set_display_name(name).set_video_url(CLIPS["mp4"]).save()
    unit.reload_preview(video)
    unit.publish()

    for button in ("Preview", "View live version"):
        with staff_page.expect_popup() as popup:
            staff_page.get_by_role("button", name=button).or_(staff_page.get_by_role("link", name=button)).first.click()
        tab = popup.value
        content = tab.frame_locator("#unit-iframe")
        expect(content.get_by_role("heading", name=name)).to_be_visible()
        VideoPlayer.in_unit(tab, content, video).wait_until_ready()
        tab.close()


def test_publish_shows_video_to_learners(course_unit, learner_page, settings):
    """CU-15: after "Publish", the learner sees the Video with its settings."""
    unit_key, unit = course_unit("CU-15")
    name = unique("CU-15 video")
    video, editor = unit.add_video()
    editor.set_display_name(name).set_video_url(CLIPS["webm"]).save()
    unit.reload_preview(video)

    unit.publish()

    player = published_player(learner_page, settings, unit_key, video)
    expect(player.heading).to_have_text(name)
