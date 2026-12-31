"""Fixtures for the generic tests: the block under test, and helpers that put it in a unit or a library."""

import uuid
from collections.abc import Callable
from typing import NamedTuple

import pytest
from playwright.sync_api import Locator, Page

from api.openedx import LibraryApi, StudioApi
from config import Settings
from pages.lms import LearnerUnitPage
from pages.studio import StudioUnitPage
from tests.generic.blocks import BLOCKS, BlockSpec, Content
from tests.video.conftest import Library, unique


def pytest_generate_tests(metafunc: pytest.Metafunc) -> None:
    """Run each test that takes ``spec`` once per block, or only for the ``--block`` ones."""
    if "spec" not in metafunc.fixturenames:
        return
    chosen = metafunc.config.getoption("--block") or list(BLOCKS)
    unknown = set(chosen) - set(BLOCKS)
    if unknown:
        raise pytest.UsageError(f"Unknown --block {', '.join(sorted(unknown))}. Known: {', '.join(BLOCKS)}")
    metafunc.parametrize("spec", [BLOCKS[name] for name in chosen], ids=str)


@pytest.fixture(autouse=True)
def skip_unsupported(request: pytest.FixtureRequest) -> None:
    """Skip a test marked ``@pytest.mark.needs("flow", ...)`` when the platform doesn't offer that flow."""
    marker = request.node.get_closest_marker("needs")
    if marker and "spec" in request.fixturenames:
        spec: BlockSpec = request.getfixturevalue("spec")
        for flow in marker.args:
            if flow in spec.unsupported:
                pytest.skip(f"{spec.type}: {spec.unsupported[flow]}")


class PlacedBlock(NamedTuple):
    unit: str
    key: str
    name: str


@pytest.fixture
def place(studio_api: StudioApi) -> Callable[..., PlacedBlock]:
    """Create a unit holding one block with ``content`` through the API: ``place(spec, "GC-02")``."""

    def create(spec: BlockSpec, test_id: str, content: Content | None = None, **unit_options) -> PlacedBlock:
        content = content or spec.content
        name = unique(f"{test_id} {spec.type}")
        unit = studio_api.create_unit(name, **unit_options)
        key = studio_api.create_block(unit, spec.type, name)
        studio_api.set_fields(key, content.data, **content.fields)
        return PlacedBlock(unit, key, name)

    return create


@pytest.fixture
def studio(staff_page: Page, settings: Settings) -> StudioUnitPage:
    return StudioUnitPage(staff_page, settings)


@pytest.fixture
def learner_block(learner_page: Page, settings: Settings) -> Callable[[str, str], Locator]:
    """Open a published unit as the learner and return one rendered block of it."""

    def open_block(unit: str, key: str) -> Locator:
        lms = LearnerUnitPage(learner_page, settings).goto(unit)
        return lms.content.locator(f'.xblock[data-usage-id="{key}"]')

    return open_block


@pytest.fixture
def library(staff_page: Page, settings: Settings) -> Library:
    """A new, empty v2 content library in the course's org."""
    api = LibraryApi(staff_page.context, settings)
    title = unique("E2E generic library")
    return Library(api.create_library(f"e2e-{uuid.uuid4().hex[:10]}", title), title, api)


@pytest.fixture
def place_in_library(library: Library) -> Callable[..., tuple[str, str]]:
    """Create a draft block in ``library`` through the API and return its key and name."""

    def create(spec: BlockSpec, test_id: str) -> tuple[str, str]:
        name = unique(f"{test_id} {spec.type}")
        key = library.api.create_block(library.key, spec.type, f"e2e-{uuid.uuid4().hex[:8]}")
        library.api.set_fields(key, spec.content.data, display_name=name, **spec.content.fields)
        return key, name

    return create
