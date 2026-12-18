"""
Authoring a Video in a v2 content library, and using it in a course (spec section 5.2, LB-*).

Each test gets a new library (the ``library`` fixture). Library transcripts are stored as the
block's static assets, unlike course transcripts, which live in edx-val.
"""

from playwright.sync_api import expect

from media import CLIPS
from pages.library import LibraryPage
from pages.lms import LearnerUnitPage
from pages.studio import StudioUnitPage
from pages.video_editor import VideoEditor
from pages.video_player import VideoPlayer
from tests.video.conftest import TRANSCRIPTS, unique

LANGUAGES = {"en": "English", "fr": "French", "ur": "Urdu"}
EN_CUE_1 = "You probably don't realize"


def create_in_ui(page: LibraryPage, name: str) -> str:
    editor = page.add_video()
    editor.set_display_name(name).set_video_url(CLIPS["mp4"])
    return page.save_new(editor)


def reopen(page: LibraryPage, block: str) -> VideoEditor:
    return page.edit(block)


def test_create_video_in_library(library, staff_page, settings):
    """LB-01: "New" → "Video" creates the block on Save, and the library lists it."""
    page = LibraryPage(staff_page, settings, library.key).goto()
    name = unique("LB-01 video")

    block = create_in_ui(page, name)

    assert ":video:" in block
    expect(page.card(name)).to_be_visible()


def test_transcripts_need_a_saved_video(library, staff_page, settings):
    """LB-04: before the first save, the editor asks to save before adding transcripts."""
    page = LibraryPage(staff_page, settings, library.key).goto()

    editor = page.add_video()

    expect(editor.dialog.get_by_text("To add transcripts, save and reopen this video")).to_be_visible()
    expect(editor.dialog.get_by_role("button", name="Add a transcript")).to_have_count(0)
    editor.cancel()


def test_upload_library_transcripts(library, staff_page, settings):
    """LB-02: English, French and Urdu transcripts upload to a saved library Video and stay listed."""
    page = LibraryPage(staff_page, settings, library.key).goto()
    block = create_in_ui(page, unique("LB-02 video"))

    editor = reopen(page, block)
    for language, name in LANGUAGES.items():
        editor.upload_transcript(name, TRANSCRIPTS[language])
    editor.save()

    editor = reopen(page, block)
    expect(editor.transcript_languages).to_have_text(list(LANGUAGES.values()))
    editor.cancel()


def test_replace_and_delete_library_transcripts(library, staff_page, settings):
    """LB-03: replacing a library transcript serves the new file; a deleted one is gone."""
    block = library.api.create_video(library.key, "lb03", unique("LB-03 video"), html5_sources=[CLIPS["mp4"]])
    library.api.upload_transcripts(block, TRANSCRIPTS)
    page = LibraryPage(staff_page, settings, library.key)

    editor = reopen(page, block)
    editor.replace_transcript("French", TRANSCRIPTS["en"])
    editor.delete_transcript("Urdu")
    editor.save()

    editor = reopen(page, block)
    expect(editor.transcript_languages).to_have_text(["English", "French"])
    assert EN_CUE_1 in editor.download_transcript("French").replace("&#39;", "'")
    editor.cancel()


def test_library_video_fields_persist(library, staff_page, settings):
    """LB-05: name, source, downloads, duration and license keep their values."""
    page = LibraryPage(staff_page, settings, library.key).goto()
    block = create_in_ui(page, unique("LB-05 video"))
    name = unique("LB-05 renamed")

    editor = reopen(page, block)
    editor.set_display_name(name).set_video_url(CLIPS["webm"]).set_duration("00:00:01", "00:00:05")
    editor.allow_video_downloads.check()
    editor.add_license("Creative Commons", "Noncommercial")
    editor.save()

    editor = reopen(page, block)
    expect(editor.title).to_contain_text(name)
    expect(editor.video_urls.first).to_have_value(CLIPS["webm"])
    expect(editor.allow_video_downloads).to_be_checked()
    expect(editor.start_time).to_have_value("00:00:01")
    expect(editor.stop_time).to_have_value("00:00:05")
    expect(editor.license_type).to_have_value("creative-commons")
    expect(editor.license_option("Noncommercial")).to_be_checked()
    editor.cancel()


def test_publish_library_video(library, staff_page, settings):
    """LB-06: publishing a library Video leaves no unpublished changes."""
    page = LibraryPage(staff_page, settings, library.key).goto()
    block = create_in_ui(page, unique("LB-06 video"))
    assert library.api.get_block(block)["has_unpublished_changes"]

    page.publish(block)

    assert not library.api.get_block(block)["has_unpublished_changes"]


def test_use_library_video_in_course(library, course_unit, learner_page, settings, staff_page):
    """LB-07: a published library Video added with the "Library Content" picker plays for learners
    with its transcripts in all three languages."""
    name = unique("LB-07 video")
    block = library.api.create_video(library.key, "lb07", name, youtube_id_1_0="", html5_sources=[CLIPS["mp4"]])
    library.api.upload_transcripts(block, TRANSCRIPTS)
    library.api.publish(block)
    unit_key, unit = course_unit("LB-07")

    video = unit.add_from_library(library.title, name)
    unit.publish()

    lms = LearnerUnitPage(learner_page, settings).goto(unit_key)
    player = VideoPlayer.in_unit(learner_page, lms.content, video).wait_until_ready()
    expect(player.heading).to_have_text(name)
    expect(player.line(1)).to_have_text(EN_CUE_1)
    player.select_language("Français")
    player.select_language("اردو")


def library_video_in_course(library, studio_api, name: str, unit_name: str) -> tuple[str, str, str]:
    """Publish a library Video and add it to a new course unit through the API: (block, unit, course copy)."""
    block = library.api.create_video(library.key, "copy", name, youtube_id_1_0="", html5_sources=[CLIPS["mp4"]])
    library.api.publish(block)
    unit = studio_api.create_unit(unique(unit_name))
    return block, unit, studio_api.add_library_block(unit, block)


def test_override_library_video_name_in_course(library, studio_api, staff_page, learner_page, settings):
    """LB-08: renaming the course copy changes only the course; the library keeps its name."""
    name = unique("LB-08 video")
    block, unit_key, copy = library_video_in_course(library, studio_api, name, "LB-08")
    override = unique("LB-08 course name")
    unit = StudioUnitPage(staff_page, settings).goto(unit_key)

    unit.rename_library_copy(copy, override)
    unit.publish()

    lms = LearnerUnitPage(learner_page, settings).goto(unit_key)
    expect(VideoPlayer.in_unit(learner_page, lms.content, copy).heading).to_have_text(override)
    assert library.api.get_block(block)["display_name"] == name


def test_sync_keeps_course_overrides(library, studio_api, staff_page, settings):
    """LB-09: syncing a changed library Video updates the course copy and keeps its overrides."""
    name = unique("LB-09 video")
    block, unit_key, copy = library_video_in_course(library, studio_api, name, "LB-09")
    override = unique("LB-09 course name")
    unit = StudioUnitPage(staff_page, settings).goto(unit_key)
    unit.rename_library_copy(copy, override)

    library.api.update_block(block, {"html5_sources": [CLIPS["webm"]]})
    library.api.publish(block)
    studio_api.sync_from_library(copy)

    metadata = studio_api.get_block(copy)["metadata"]
    assert metadata["html5_sources"] == [CLIPS["webm"]]
    assert metadata["display_name"] == override
