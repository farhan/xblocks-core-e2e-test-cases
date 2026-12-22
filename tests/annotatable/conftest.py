"""Shared setup for the Annotatable tests: sample XML and a helper that publishes a block through the API."""

import uuid
from collections.abc import Callable
from typing import NamedTuple

import pytest
from playwright.sync_api import Page

from api.openedx import LibraryApi, StudioApi
from config import Settings
from pages.studio import StudioUnitPage
from tests.video.conftest import Library, unique

# Two annotated words with different highlight colors, plus instructions.
XML = (
    "<annotatable>"
    "<instructions><p>Read the text and click the highlighted words.</p></instructions>"
    "<p>"
    '<annotation title="First" body="First comment" highlight="yellow">alpha</annotation> and '
    '<annotation title="Second" body="Second comment" highlight="blue">beta</annotation>.'
    "</p>"
    "</annotatable>"
)

# Different words, so a save is visible in the preview.
OTHER_XML = (
    "<annotatable>"
    "<instructions><p>Other instructions.</p></instructions>"
    '<p><annotation title="Third" body="Third comment" highlight="green">gamma</annotation>.</p>'
    "</annotatable>"
)


class PublishedAnnotatable(NamedTuple):
    unit: str
    block: str
    display_name: str


@pytest.fixture
def publish_annotatable(studio_api: StudioApi) -> Callable[..., PublishedAnnotatable]:
    """Create a unit with one Annotatable (``xml`` as its content), publish, and return its keys and name."""

    def publish(name: str, xml: str = XML, **metadata) -> PublishedAnnotatable:
        display_name = unique(name)
        unit = studio_api.create_unit(display_name)
        block = studio_api.create_block(unit, "annotatable", display_name)
        studio_api._post(f"/xblock/{block}", {"data": xml, "metadata": metadata}, f"Set {block}")
        studio_api.publish(unit)
        return PublishedAnnotatable(unit, block, display_name)

    return publish


class CourseUnit(NamedTuple):
    key: str
    page: StudioUnitPage


@pytest.fixture
def course_unit(studio_api: StudioApi, staff_page: Page, settings: Settings) -> Callable[[str], CourseUnit]:
    """Create an empty unit and open it in Studio: ``course_unit("CU-01")``."""

    def open_unit(name: str) -> CourseUnit:
        key = studio_api.create_unit(unique(name))
        return CourseUnit(key, StudioUnitPage(staff_page, settings).goto(key))

    return open_unit


@pytest.fixture
def unit_with_block(
    studio_api: StudioApi, staff_page: Page, settings: Settings
) -> Callable[..., tuple[StudioUnitPage, str]]:
    """A unit holding one unpublished Annotatable, open in Studio: ``unit_with_block("CU-04")`` → (page, key)."""

    def open_unit(name: str, xml: str = XML, **metadata) -> tuple[StudioUnitPage, str]:
        unit = studio_api.create_unit(unique(name))
        block = studio_api.create_block(unit, "annotatable", "Annotation")
        # Studio stores the name it creates a block with; null resets it, like the editor's Clear button.
        metadata = {"display_name": None, **metadata}
        studio_api._post(f"/xblock/{block}", {"data": xml, "metadata": metadata}, f"Set {block}")
        return StudioUnitPage(staff_page, settings).goto(unit), block

    return open_unit


@pytest.fixture
def library(staff_page: Page, settings: Settings) -> Library:
    """A new, empty v2 content library in the course's org."""
    api = LibraryApi(staff_page.context, settings)
    title = unique("E2E Annotatable library")
    return Library(api.create_library(f"e2e-{uuid.uuid4().hex[:10]}", title), title, api)
