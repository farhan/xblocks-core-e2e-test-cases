"""
Authoring the Annotatable block in a course unit, in Studio (CU-01 to CU-11). See specs/annotatable-block.md.

CU-02..04, 06..08, 10 and 11 check what xblocks-core#387 added, and fail on a build without it.
"""

import re
from urllib.parse import unquote

from playwright.sync_api import Page, expect

from api.openedx import StudioApi
from config import Settings
from pages.annotatable import Annotatable
from pages.lms import LearnerUnitPage
from tests.annotatable.conftest import OTHER_XML, XML
from tests.video.conftest import unique


def stored(studio_api: StudioApi, block: str) -> tuple[str | None, str]:
    """The block's stored display name (None when unset) and XML."""
    saved = studio_api.get_block(block)
    return saved["metadata"].get("display_name"), saved["data"]


def test_cu01_add_the_block(course_unit):
    unit = course_unit("CU-01")
    key = unit.page.add_advanced_component("Annotation")
    assert "type@annotatable" in key
    expect(Annotatable(unit.page.block(key)).title).to_have_text("Annotation")


def test_cu02_editor_header_has_editor_settings_and_edit_title(unit_with_block):
    studio, block = unit_with_block("CU-02")
    editor = studio.edit_annotatable(block)

    expect(editor.editor_tab).to_be_visible()
    expect(editor.settings_tab).to_be_visible()
    expect(editor.edit_title).to_be_visible()
    assert "alpha" in editor.xml()


def test_cu03_settings_tab_shows_the_display_name(unit_with_block):
    studio, block = unit_with_block("CU-03")
    editor = studio.edit_annotatable(block).open_settings_tab()

    expect(editor.display_name).to_have_value("Annotation")
    # Studio hides the Clear button while the name is the default, so a role locator finds nothing.
    expect(editor.clear).to_have_count(0)


def test_cu04_rename_in_settings(unit_with_block, studio_api: StudioApi):
    studio, block = unit_with_block("CU-04")
    editor = studio.edit_annotatable(block)
    name = unique("Renamed")
    editor.rename(name).save()

    expect(Annotatable(studio.block(block)).title).to_have_text(name)
    assert stored(studio_api, block)[0] == name


def test_cu05_change_the_xml_only(unit_with_block, studio_api: StudioApi):
    studio, block = unit_with_block("CU-05")
    studio.edit_annotatable(block).set_xml(OTHER_XML).save()

    annotatable = Annotatable(studio.block(block))
    expect(annotatable.spans).to_have_text(["gamma"])
    expect(annotatable.title).to_have_text("Annotation")
    assert stored(studio_api, block)[1] == OTHER_XML


def test_cu06_rename_and_change_the_xml_in_one_save(unit_with_block, studio_api: StudioApi):
    studio, block = unit_with_block("CU-06")
    name = unique("Both")
    studio.edit_annotatable(block).set_xml(OTHER_XML).rename(name).save()

    annotatable = Annotatable(studio.block(block))
    expect(annotatable.title).to_have_text(name)
    expect(annotatable.spans).to_have_text(["gamma"])
    assert stored(studio_api, block) == (name, OTHER_XML)


def test_cu07_clear_resets_the_name(unit_with_block, studio_api: StudioApi):
    studio, block = unit_with_block("CU-07", display_name=unique("Custom name"))
    editor = studio.edit_annotatable(block).open_settings_tab()
    expect(editor.clear).to_have_class(re.compile(r"\bactive\b"))

    editor.clear.click()
    expect(editor.display_name).to_have_value("Annotation")
    editor.save()

    expect(Annotatable(studio.block(block)).title).to_have_text("Annotation")
    assert stored(studio_api, block)[0] in (None, "Annotation")


def test_cu08_whitespace_only_xml_keeps_the_old_xml(unit_with_block, studio_api: StudioApi):
    studio, block = unit_with_block("CU-08")
    studio.edit_annotatable(block).set_xml("   ").save()

    expect(Annotatable(studio.block(block)).spans).to_have_text(["alpha", "beta"])
    assert stored(studio_api, block)[1] == XML


def test_cu09_cancel_saves_nothing(unit_with_block, studio_api: StudioApi):
    studio, block = unit_with_block("CU-09")
    editor = studio.edit_annotatable(block).set_xml(OTHER_XML).rename(unique("Discarded"))
    editor.cancel()

    assert stored(studio_api, block) == (None, XML)
    expect(Annotatable(studio.block(block)).spans).to_have_text(["alpha", "beta"])


def test_cu10_edit_title_then_save_keeps_the_new_name(unit_with_block, studio_api: StudioApi):
    studio, block = unit_with_block("CU-10")
    editor = studio.edit_annotatable(block)
    name = unique("Titled")

    editor.edit_title.click()
    # The title field is an unnamed textbox in the modal's heading.
    title = editor.frame.get_by_role("heading", level=2).get_by_role("textbox")
    title.fill(name)
    # The title is saved by its own request. Saving the content before it ends can lose the content.
    with studio.page.expect_response(
        lambda r: r.request.method == "POST" and unquote(r.url).endswith(f"/xblock/{block}")
    ) as renamed:
        title.press("Enter")
    assert renamed.value.ok, f"Renaming failed: HTTP {renamed.value.status}"
    expect(editor.frame.get_by_role("heading", name=name)).to_be_visible()
    editor.set_xml(OTHER_XML).save()

    expect(Annotatable(studio.block(block)).title).to_have_text(name)
    assert stored(studio_api, block) == (name, OTHER_XML)


def test_cu11_publish_shows_the_new_name_and_content_to_the_learner(
    unit_with_block, learner_page: Page, settings: Settings, staff_page: Page
):
    studio, block = unit_with_block("CU-11")
    name = unique("Published")
    studio.edit_annotatable(block).set_xml(OTHER_XML).rename(name).save()
    studio.publish()

    unit = studio.page.url.rsplit("/", 1)[-1]
    lms = LearnerUnitPage(learner_page, settings).goto(unit)
    annotatable = Annotatable(lms.content)
    expect(annotatable.title).to_have_text(name)
    expect(annotatable.spans).to_have_text(["gamma"])
