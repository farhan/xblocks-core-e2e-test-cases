"""
What every block must do in a course: Studio authoring, then the learner view (GC-*). See specs/generic-block.md.
"""

from itertools import cycle

import pytest
from playwright.sync_api import expect

from api.openedx import block_completion
from tests.video.conftest import unique


@pytest.mark.needs("add")
def test_gc01_add_from_the_unit_page(spec, studio, studio_api, js_errors):
    unit = studio_api.create_unit(unique(f"GC-01 {spec.type}"))
    key = spec.add(studio.goto(unit))

    assert f"type@{spec.type}+" in key
    assert studio_api.child_keys(unit) == [key]
    studio.goto(unit)
    expect(studio.block(key)).to_have_count(1)
    assert js_errors == []


def test_gc02_studio_preview_shows_the_content(spec, place, studio, js_errors):
    placed = place(spec, "GC-02")
    studio.goto(placed.unit)

    spec.shows(studio.block(placed.key), False)
    assert js_errors == []


@pytest.mark.needs("edit")
def test_gc03_edit_name_and_content(spec, place, studio, studio_api):
    placed = place(spec, "GC-03")
    name = unique("Renamed")
    editor = spec.open_editor(studio.goto(placed.unit), placed.key)
    spec.edit(editor)
    spec.rename(editor, name)
    editor.save()

    # A fresh page load, so the preview comes from what the server stored.
    studio.goto(placed.unit)
    spec.shows(studio.block(placed.key), True)
    assert studio_api.get_block(placed.key)["metadata"]["display_name"] == name


@pytest.mark.needs("edit")
def test_gc04_cancel_saves_nothing(spec, place, studio, studio_api):
    placed = place(spec, "GC-04")
    before = studio_api.olx(placed.key)
    editor = spec.open_editor(studio.goto(placed.unit), placed.key)
    spec.edit(editor)
    spec.rename(editor, "Discarded")
    editor.cancel()

    assert studio_api.olx(placed.key) == before
    studio.goto(placed.unit)
    spec.shows(studio.block(placed.key), False)


def test_gc05_duplicate(spec, place, studio, studio_api):
    placed = place(spec, "GC-05")
    copy = studio.goto(placed.unit).duplicate(placed.key)

    assert studio_api.child_keys(placed.unit) == [placed.key, copy]
    spec.shows(studio.block(copy), False)


def test_gc06_delete(spec, place, studio, studio_api):
    placed = place(spec, "GC-06")
    studio.goto(placed.unit).delete(placed.key)

    assert studio_api.child_keys(placed.unit) == []


def test_gc07_copy_and_paste_into_another_unit(spec, place, studio, studio_api):
    placed = place(spec, "GC-07")
    target = studio_api.create_unit(unique("GC-07 target"))
    studio.goto(placed.unit).copy(placed.key)
    pasted = studio.goto(target).paste()

    assert studio_api.child_keys(target) == [pasted]
    spec.shows(studio.block(pasted), False)
    assert studio_api.get_block(pasted)["metadata"]["display_name"] == placed.name


@pytest.mark.needs("learner")
def test_gc08_publish_shows_the_block_to_learners(spec, place, studio, learner_block, js_errors):
    placed = place(spec, "GC-08")
    studio.goto(placed.unit).publish()

    block = learner_block(placed.unit, placed.key)
    spec.shows(block, False)
    if spec.shows_name:
        expect(block.get_by_role("heading").first).to_contain_text(placed.name)
    assert js_errors == []


@pytest.mark.needs("learner")
@pytest.mark.parametrize("link", ["Preview", "View live version"])
def test_gc09_preview_and_view_live(spec, link, place, studio, studio_api):
    """Preview shows the draft; "View live version" shows what was published before it."""
    placed = place(spec, "GC-09")
    studio_api.publish(placed.unit)
    studio_api.set_fields(placed.key, spec.changed.data, **spec.changed.fields)

    tab = studio.goto(placed.unit).open_link(link)
    block = tab.frame_locator("#unit-iframe").locator(f'.xblock[data-usage-id="{placed.key}"]')
    spec.shows(block, link == "Preview")


@pytest.mark.needs("learner", "completion")
def test_gc10_completion(spec, place, studio_api, learner_block, learner_page, settings, poll_until):
    placed = place(spec, "GC-10")
    studio_api.publish(placed.unit)
    block = learner_block(placed.unit, placed.key)
    spec.shows(block, False)

    def completion() -> float | None:
        return block_completion(learner_page.context, settings, settings.learner, placed.key)

    if spec.complete:
        assert not completion(), "The block was complete before the learner did anything"
        spec.complete(learner_page, block)

    scroll = cycle((2000, -2000))

    def complete_after_scrolling() -> bool:
        # A block completed by viewing needs both its top and its bottom seen, and the Learning MFE reports what is
        # on screen only while the page scrolls.
        learner_page.mouse.wheel(0, next(scroll))
        return completion() == 1.0

    poll_until(complete_after_scrolling, f"{spec.type} to be complete")
