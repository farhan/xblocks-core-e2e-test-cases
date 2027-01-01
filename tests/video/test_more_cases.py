"""
Video cases from the manual test doc that the other files don't cover: defaults, bad input, resuming, unit
actions, and what the block tells other parts of the platform (VX-*). See specs/video-block.md.
"""

import pytest
from playwright.sync_api import expect

from media import CLIPS
from pages.studio import StudioUnitPage
from pages.video_player import VideoPlayer

BUG = "Open bug, https://github.com/openedx/xblocks-core/issues/397"


def test_vx01_saving_an_untouched_editor_keeps_a_playable_default(course_unit, studio_api):
    """A new Video saved as it is keeps its default YouTube video and name."""
    _, page = course_unit("VX-01")
    key, editor = page.add_video()
    # The Save button shows before the Video is loaded, and does nothing until then.
    expect(editor.video_id).to_be_visible()
    editor.save()

    saved = studio_api.get_block(key)["metadata"]
    assert saved.get("display_name", "Video") == "Video"
    page.reload_preview(key)
    expect(page.block(key).locator(".video")).to_be_visible()


def test_vx02_wrong_transcript_file_type(course_unit, studio_api, tmp_path):
    """A file that isn't an SRT is refused with a message, and no transcript is stored."""
    unit, page = course_unit("VX-02")
    key = studio_api.create_video(unit, "VX-02", youtube_id_1_0="", html5_sources=[CLIPS["mp4"]])
    wrong = tmp_path / "transcript.srt"
    wrong.write_bytes(b"\x89PNG\r\n\x1a\n not a transcript \xff\xfe")
    editor = page.goto(unit).edit_video(key)
    with pytest.raises(AssertionError, match="transcript"):
        editor.upload_transcript("English", wrong)

    expect(editor.dialog.get_by_role("alert").first).to_be_visible()
    assert not studio_api.get_block(key)["metadata"].get("transcripts")


def test_vx03_changing_the_url_changes_what_learners_watch(course_unit, studio_api, publish_video, watch, staff_page):
    published = publish_video("VX-03", "mp4")
    page = StudioUnitPage(staff_page, studio_api.settings).goto(published.unit)
    page.edit_video(published.video).set_video_url(CLIPS["webm"]).save()
    studio_api.publish(published.unit)

    player = watch(published)
    source = player.block.locator("video source, video").first
    expect(source).to_be_attached()
    assert CLIPS["webm"] in player.video.get_attribute("data-metadata")
    assert CLIPS["mp4"] not in player.video.get_attribute("data-metadata")
    player.play()


def test_vx04_resume_where_the_learner_stopped(publish_video, watch, learner_page):
    published = publish_video("VX-04", "mp4")
    player = watch(published)
    player.play()
    player.wait_until_position(at_least=2)
    # The position is saved when the learner pauses.
    with learner_page.expect_response(lambda r: "save_user_state" in r.url):
        player.pause()
    stopped = player.position_seconds()

    assert watch(published).position_seconds() >= stopped - 1


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=f"{BUG}: the blocks API has no transcripts")
def test_vx05_blocks_api_lists_transcripts_and_source(publish_video, learner_page, settings):
    """
    Mobile apps read a Video through the course blocks API.

    A pasted link is listed as "fallback". The API lists "hls" only for a Video with an HLS encoding in edx-val.
    """
    published = publish_video("VX-05", "hls", transcripts=["en", "fr"])
    response = learner_page.context.request.get(
        f"{settings.lms_url}/api/courses/v2/blocks/{published.video}",
        params={
            "username": settings.learner.username,
            "requested_fields": "student_view_data",
            "student_view_data": "video",
        },
    )
    if not response.ok:
        pytest.fail(f"Blocks API failed: HTTP {response.status}")
    data = response.json()["blocks"][published.video]["student_view_data"]

    assert sorted(data["transcripts"]) == ["en", "fr"]
    assert data["encoded_videos"]["fallback"]["url"] == CLIPS["hls"]


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=f"{BUG}: public views show the download links")
@pytest.mark.parametrize("path", ["videos", "videos/embed"])
def test_vx06_no_download_links_in_public_views(path, publish_video, settings, new_context):
    """Public and embedded videos hide the download links. Needs the ``video_config.public_video_share`` flag."""
    published = publish_video("VX-06", "mp4", transcripts=["en"], download_video=True, public_access=True)
    page = new_context().new_page()
    response = page.goto(f"{settings.lms_url}/{path}/{published.video}")
    if response.status == 404:
        pytest.skip("Public video sharing is off on this stack (course waffle flag video_config.public_video_share)")
    player = VideoPlayer(page, page.locator("body"))

    player.video.wait_for(state="attached")
    expect(player.download_video).to_have_count(0)
    expect(player.download_srt).to_have_count(0)
