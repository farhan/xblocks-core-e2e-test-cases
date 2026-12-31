"""
What every block must do in a v2 content library, and in a course that uses it from there (GL-*).
See specs/generic-block.md.
"""

import pytest
from playwright.sync_api import expect

from pages.library import LibraryPage
from tests.video.conftest import unique

pytestmark = pytest.mark.needs("library")


@pytest.fixture
def library_page(staff_page, settings, library) -> LibraryPage:
    return LibraryPage(staff_page, settings, library.key)


@pytest.mark.needs("library", "library_add")
def test_gl01_libraries_offer_the_block(spec, library_page):
    library_page.goto()
    library_page.page.get_by_role("button", name="New", exact=True).click()
    for name in spec.library_menu:
        button = library_page.page.get_by_role("button", name=name, exact=True)
        expect(button).to_be_visible()
        if name != spec.library_menu[-1]:
            button.click()


def test_gl02_preview_shows_the_content(spec, library_page, place_in_library, js_errors):
    key, name = place_in_library(spec, "GL-02")

    spec.shows(library_page.preview(key), False)
    assert js_errors == []


@pytest.mark.needs("library", "edit")
def test_gl03_edit_name_and_content(spec, library, library_page, place_in_library):
    key, _ = place_in_library(spec, "GL-03")
    name = unique("Renamed")
    editor = spec.open_library_editor(library_page, key)
    spec.edit(editor)
    spec.rename(editor, name)
    editor.save()

    spec.shows(library_page.preview(key), True)
    assert library.api.get_block(key)["display_name"] == name


def test_gl04_publish(spec, library, library_page, place_in_library):
    key, _ = place_in_library(spec, "GL-04")
    assert library.api.get_block(key)["has_unpublished_changes"]

    library_page.publish(key)
    assert not library.api.get_block(key)["has_unpublished_changes"]


@pytest.mark.needs("library", "learner")
def test_gl05_use_in_a_course(spec, library, place_in_library, studio, studio_api, learner_block):
    key, name = place_in_library(spec, "GL-05")
    library.api.publish(key)
    unit = studio_api.create_unit(unique(f"GL-05 {spec.type}"))
    copy = studio.goto(unit).add_from_library(library.title, name)
    spec.shows(studio.block(copy), False)
    studio.publish()

    spec.shows(learner_block(unit, copy), False)


def rename_copy(spec, studio, copy: str, name: str) -> None:
    """Rename a library copy the way its course offers: in the block's editor, or through "Edit Title"."""
    if spec.editable_library_copy:
        editor = spec.open_editor(studio, copy)
        spec.rename(editor, name)
        editor.save()
    else:
        studio.rename_library_copy(copy, name)


def test_gl06_rename_in_the_course(spec, library, place_in_library, studio, studio_api):
    key, name = place_in_library(spec, "GL-06")
    library.api.publish(key)
    unit = studio_api.create_unit(unique(f"GL-06 {spec.type}"))
    copy = studio_api.add_library_block(unit, key)
    override = unique("Course name")
    rename_copy(spec, studio.goto(unit), copy, override)

    assert studio_api.get_block(copy)["metadata"]["display_name"] == override
    assert library.api.get_block(key)["display_name"] == name


def test_gl07_sync_updates_content_and_keeps_the_course_name(spec, library, place_in_library, studio, studio_api):
    key, _ = place_in_library(spec, "GL-07")
    library.api.publish(key)
    unit = studio_api.create_unit(unique(f"GL-07 {spec.type}"))
    copy = studio_api.add_library_block(unit, key)
    override = unique("Course name")
    rename_copy(spec, studio.goto(unit), copy, override)

    library.api.set_fields(key, spec.changed.data, **spec.changed.fields)
    library.api.publish(key)
    studio_api.sync_from_library(copy)

    studio.goto(unit)
    spec.shows(studio.block(copy), True)
    assert studio_api.get_block(copy)["metadata"]["display_name"] == override


def test_gl08_change_the_text_in_the_course(spec, library, place_in_library, studio, studio_api, library_page):
    """Text and Problem copies can be edited in the course, which leaves the library's own text alone."""
    if not spec.editable_library_copy:
        pytest.skip(f"{spec.type}: a course can only rename its copy from a library")
    key, _ = place_in_library(spec, "GL-08")
    library.api.publish(key)
    unit = studio_api.create_unit(unique(f"GL-08 {spec.type}"))
    copy = studio_api.add_library_block(unit, key)
    editor = spec.open_editor(studio.goto(unit), copy)
    spec.edit(editor)
    editor.save()

    studio.goto(unit)
    spec.shows(studio.block(copy), True)
    spec.shows(library_page.preview(key), False)
