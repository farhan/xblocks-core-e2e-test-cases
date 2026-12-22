"""Shared setup for the Annotatable tests: sample XML and a helper that publishes a block through the API."""

from collections.abc import Callable
from typing import NamedTuple

import pytest

from api.openedx import StudioApi
from tests.video.conftest import unique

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
