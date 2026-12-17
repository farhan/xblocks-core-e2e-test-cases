"""
The Video player in the LMS, as a learner sees it (spec section 5.3, PL-*).

Setup goes through the Studio API; each test publishes its own unit.
"""

import re

import pytest
from playwright.sync_api import expect

from tests.video.conftest import FORMATS


@pytest.mark.parametrize("source", FORMATS)
def test_player_loads(source, publish_video, watch):
    """PL-01: the player loads the source with no error and shows the display name."""
    published = publish_video("PL-01", source)
    player = watch(published)

    expect(player.error).to_be_hidden()
    expect(player.heading).to_have_text(published.display_name)
    expect(player.time).to_contain_text(" / ")


@pytest.mark.parametrize("source", FORMATS)
def test_play_and_pause(source, publish_video, watch):
    """PL-02: playing moves the position; pausing stops playback."""
    player = watch(publish_video("PL-02", source))

    player.play()
    player.wait_until_position(1)
    player.expect_playing()

    player.pause()
    player.expect_playing(False)


@pytest.mark.parametrize("source", FORMATS)
def test_seek_with_position_bar(source, publish_video, watch):
    """PL-03: clicking near the end of the position bar seeks there, and the time display follows."""
    player = watch(publish_video("PL-03", source))
    player.play()
    player.wait_until_position(1)
    player.pause()
    before = player.position_seconds()

    player.seek_to_fraction(0.9)

    # The slider moves in 5-second steps (jQuery UI "step: 5"), so allow one step either way.
    duration = player.duration_seconds()
    target = duration * 0.9
    player.wait_until_position_between(max(target - 5, before + 1), min(target + 5, duration))
    seconds = player.position_seconds()
    expect(player.time).to_have_text(re.compile(rf"^{seconds // 60}:{seconds % 60:02d} / "))


# Reference cues from the transcripts (spec 4.1).
EN_CUE_0 = "Translator: Peter van de Ven Reviewer: Denise RQ"
EN_CUE_1 = "You probably don't realize"
FR_CUE_1 = "Vous ne réalisez probablement pas"
UR_CUE_1 = "آپ شاید نہیں جانتے"


def test_transcript_panel_toggles(publish_video, watch):
    """PL-04: the transcript panel shows by default and can be turned off and on."""
    player = watch(publish_video("PL-04", "mp4", transcripts=["en"]))

    expect(player.transcript).to_be_visible()
    expect(player.line(1)).to_have_text(EN_CUE_1)

    player.transcript_off.click()
    expect(player.transcript).to_be_hidden()
    expect(player.transcript_on).to_be_visible()

    player.transcript_on.click()
    expect(player.transcript).to_be_visible()


def test_transcript_hidden_when_not_shown_by_default(publish_video, watch):
    """PL-04: with "Show transcript in the video player by default" off, the panel starts hidden."""
    player = watch(publish_video("PL-04 hidden", "mp4", transcripts=["en"], show_captions=False))

    expect(player.transcript).to_be_hidden()
    expect(player.transcript_on).to_be_visible()


@pytest.mark.youtube
def test_clicking_a_transcript_line_seeks(publish_video, watch):
    """PL-05: clicking a transcript line seeks to its start time and makes it the current line."""
    player = watch(publish_video("PL-05", "youtube", transcripts=["en"]))
    player.play()
    player.wait_until_position(1)
    player.pause()

    line = player.line(10)
    start = int(line.get_attribute("data-start")) / 1000
    line.click()

    player.wait_until_position_between(start - 1, start + 3)
    expect(player.current_line).to_have_attribute("data-index", "10")


def test_switching_transcript_language(publish_video, watch):
    """PL-06: the language menu switches the transcript to French and to right-to-left Urdu."""
    player = watch(publish_video("PL-06", "mp4", transcripts=["en", "fr", "ur"]))
    expect(player.line(1)).to_have_text(EN_CUE_1)

    player.select_language("Français")
    expect(player.line(1)).to_have_text(FR_CUE_1)
    expect(player.transcript.locator("ol.subtitles-menu")).to_have_attribute("lang", "fr")

    player.select_language("اردو")
    expect(player.line(1)).to_have_text(UR_CUE_1)
    expect(player.transcript.locator("ol.subtitles-menu")).to_have_attribute("lang", "ur")


def test_no_language_menu_with_one_transcript(publish_video, watch):
    """PL-06: with a single transcript there is no language menu."""
    player = watch(publish_video("PL-06 single", "mp4", transcripts=["en"]))

    expect(player.line(1)).to_have_text(EN_CUE_1)
    expect(player.language_button).to_have_count(0)


def test_closed_captions_toggle(publish_video, watch):
    """PL-07: closed captions show the current cue over the video, and hide again."""
    player = watch(publish_video("PL-07", "mp4", transcripts=["en"]))

    player.captions_on.click()
    expect(player.captions_off).to_be_visible()
    player.play()
    expect(player.captions).to_be_visible()
    expect(player.captions).to_have_text(EN_CUE_0)

    player.captions_off.click()
    expect(player.captions).to_be_hidden()
    expect(player.captions_on).to_be_visible()


def test_speed_is_applied_and_remembered(publish_video, watch, learner_page):
    """PL-08: a chosen speed applies to playback and is still selected after a reload."""
    published = publish_video("PL-08", "mp4")
    player = watch(published)

    player.set_speed("1.50")
    expect(player.block.locator("video")).to_have_js_property("playbackRate", 1.5)

    player = watch(published)
    expect(player.speed_button).to_contain_text("1.50x")


def test_transcript_downloads(publish_video, watch, learner_page):
    """PL-09: the .srt and .txt downloads hold the transcript in the selected language."""
    player = watch(publish_video("PL-09", "mp4", transcripts=["en", "fr"], download_track=True))

    with learner_page.expect_download() as srt:
        player.download_srt.click()
    content = open(srt.value.path(), encoding="utf-8").read()
    assert "-->" in content and EN_CUE_1 in content.replace("&#39;", "'")

    player.select_language("Français")
    with learner_page.expect_download() as txt:
        player.download_txt.click()
    content = open(txt.value.path(), encoding="utf-8").read()
    assert "-->" not in content and FR_CUE_1 in content


def test_no_transcript_downloads_when_not_allowed(publish_video, watch):
    """PL-09: with "Allow transcript downloads" off, there are no download links."""
    player = watch(publish_video("PL-09 off", "mp4", transcripts=["en"], download_track=False))

    expect(player.line(1)).to_have_text(EN_CUE_1)
    expect(player.download_srt).to_have_count(0)
    expect(player.download_txt).to_have_count(0)


def test_mute_and_volume(publish_video, watch):
    """PL-10: the volume button mutes and unmutes; the keyboard lowers the volume."""
    player = watch(publish_video("PL-10", "mp4"))
    expect(player.volume_slider).to_have_attribute("aria-valuenow", "100")

    player.toggle_mute()
    expect(player.is_muted()).to_have_count(1)
    player.toggle_mute()
    expect(player.is_muted()).to_have_count(0)

    player.volume_button.focus()
    player.volume_button.press("ArrowDown")
    expect(player.volume_slider).not_to_have_attribute("aria-valuenow", "100")


def test_fill_browser(publish_video, watch):
    """PL-11: "Fill browser" enlarges the player, and "Exit full browser" restores it."""
    player = watch(publish_video("PL-11", "mp4"))

    player.fill_browser.click()
    expect(player.exit_full_browser).to_be_visible()
    expect(player.video).to_have_class(re.compile(r"\bvideo-fullscreen\b"))

    player.exit_full_browser.click()
    expect(player.fill_browser).to_be_visible()
    expect(player.video).not_to_have_class(re.compile(r"\bvideo-fullscreen\b"))


def test_video_download_link(publish_video, watch):
    """PL-12: with video downloads allowed, the learner gets a link to the video file."""
    from media import CLIPS

    player = watch(publish_video("PL-12", "mp4", download_video=True))

    expect(player.download_video).to_have_attribute("href", CLIPS["mp4"])


def test_no_video_download_link_when_not_allowed(publish_video, watch):
    """PL-12: with video downloads off, there is no download link."""
    player = watch(publish_video("PL-12 off", "mp4", download_video=False))

    expect(player.download_video).to_have_count(0)


def test_start_and_stop_time(publish_video, watch):
    """PL-13: playback starts at the start time and stops at the stop time."""
    player = watch(publish_video("PL-13", "mp4", start_time="00:00:02", end_time="00:00:04"))

    player.play()
    player.wait_until_position(2)
    player.expect_playing(False)
    player.wait_until_position_between(3, 4)
