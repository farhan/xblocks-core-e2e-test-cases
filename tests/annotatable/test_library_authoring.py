"""
Authoring the Annotatable block in a v2 content library (LB-01 to LB-05). See specs/annotatable-block.md.

LB-01..04 check what xblocks-core#387 added (the editor didn't work in libraries before), and fail without it.
"""

import uuid

from playwright.sync_api import Page, expect

from config import Settings
from pages.annotatable import Annotatable
from pages.library import LibraryPage
from pages.lms import LearnerUnitPage
from tests.annotatable.conftest import OTHER_XML, XML
from tests.video.conftest import Library, unique


def make_block(library: Library, name: str, xml: str = XML, **metadata) -> str:
    block = library.api.create_block(library.key, "annotatable", f"an-{uuid.uuid4().hex[:8]}")
    library.api._send(
        "POST",
        f"/api/xblock/v2/xblocks/{block}/fields/",
        f"Update {block}",
        data={"data": xml, "metadata": {"display_name": name, **metadata}},
    )
    return block


def test_lb01_editor_opens_and_saves(staff_page: Page, settings: Settings, library: Library):
    errors: list[str] = []
    staff_page.on("pageerror", lambda e: errors.append(str(e)))
    block = make_block(library, unique("LB-01"))
    page = LibraryPage(staff_page, settings, library.key)
    editor = page.edit_annotatable(block)

    expect(editor._textarea).to_be_visible()
    assert "alpha" in editor.xml()
    editor.set_xml(OTHER_XML)
    editor.save_request()
    # The iframe's own errors don't reach the page's "pageerror" event, so reopen the editor to prove it saved.
    assert "gamma" in page.edit_annotatable(block).xml()
    assert not [e for e in errors if "CodeMirror" in e]


def test_lb02_editor_and_settings_buttons(staff_page: Page, settings: Settings, library: Library):
    block = make_block(library, unique("LB-02"))
    editor = LibraryPage(staff_page, settings, library.key).edit_annotatable(block)

    expect(editor.editor_tab).to_have_attribute("aria-current", "true")
    expect(editor.settings_tab).not_to_have_attribute("aria-current", "true")
    editor.settings_tab.click()
    expect(editor.settings_tab).to_have_attribute("aria-current", "true")
    expect(editor.editor_tab).not_to_have_attribute("aria-current", "true")


def test_lb03_rename_in_settings(staff_page: Page, settings: Settings, library: Library):
    block = make_block(library, unique("LB-03"))
    page = LibraryPage(staff_page, settings, library.key)
    name = unique("Renamed")
    page.edit_annotatable(block).rename(name).save()

    page.goto()
    expect(page.card(name)).to_be_visible()


def test_lb04_clear_with_the_xml_unchanged(staff_page: Page, settings: Settings, library: Library):
    block = make_block(library, unique("LB-04 custom"))
    page = LibraryPage(staff_page, settings, library.key)
    editor = page.edit_annotatable(block).open_settings_tab()
    editor.clear.click()
    expect(editor.display_name).to_have_value("Annotation")
    editor.save()

    page.goto()
    expect(page.card("Annotation")).to_be_visible()


def test_lb05_library_block_in_a_course_unit(
    staff_page: Page,
    learner_page: Page,
    settings: Settings,
    library: Library,
    studio_api,
):
    name = unique("LB-05")
    block = make_block(library, name)
    library.api.publish(block)
    unit = studio_api.create_unit(unique("LB-05 unit"))
    studio_api.add_library_block(unit, block)
    studio_api.publish(unit)

    annotatable = Annotatable(LearnerUnitPage(learner_page, settings).goto(unit).content)
    expect(annotatable.title).to_have_text(name)
    expect(annotatable.spans).to_have_text(["alpha", "beta"])
