"""
Shared setup for the Video tests: sources per format, transcripts, and helpers that
publish a Video through the API and open it as the learner.
"""

import uuid
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

import pytest
from playwright.sync_api import Page

from api.openedx import LibraryApi, StudioApi
from config import Settings
from media import CLIPS
from pages.lms import LearnerUnitPage
from pages.studio import StudioUnitPage
from pages.video_player import VideoPlayer

ASSETS = Path(__file__).resolve().parents[2] / "assets"

# English, French and Urdu transcripts of YouTube video 3E7hkPZ-HTk (281 cues, 13:40).
TRANSCRIPTS = {
    "en": ASSETS / "transcripts" / "video-transcript-eng.srt",
    "fr": ASSETS / "transcripts" / "video-transcript-fr.srt",
    "ur": ASSETS / "transcripts" / "video-transcript-ur.srt",
}
LANGUAGE_NAMES = {"en": "English", "fr": "Français", "ur": "اردو"}

YOUTUBE_ID = "3E7hkPZ-HTk"

# Video fields for each source format. Local clips are 6 s long (see media.py).
SOURCES = {
    "youtube": {"youtube_id_1_0": YOUTUBE_ID, "html5_sources": []},
    "mp4": {"youtube_id_1_0": "", "html5_sources": [CLIPS["mp4"]]},
    "webm": {"youtube_id_1_0": "", "html5_sources": [CLIPS["webm"]]},
    "hls": {"youtube_id_1_0": "", "html5_sources": [CLIPS["hls"]]},
}

# Every format, with YouTube marked so it can be deselected offline (-m "not youtube").
FORMATS = [pytest.param("youtube", marks=pytest.mark.youtube), "mp4", "webm", "hls"]


class PublishedVideo(NamedTuple):
    unit: str
    video: str
    display_name: str


def unique(name: str) -> str:
    """A display name no earlier run has used."""
    return f"{name} {uuid.uuid4().hex[:8]}"


@pytest.fixture
def publish_video(studio_api: StudioApi) -> Callable[..., PublishedVideo]:
    """
    Create a unit with one Video, upload transcripts, publish, and return its keys and name.

    ``publish_video("Name", "mp4", transcripts=["en", "fr"], download_video=True)``
    """

    def publish(
        name: str,
        source: str,
        transcripts: tuple[str, ...] | list[str] = (),
        own_subsection: bool = False,
        **fields,
    ) -> PublishedVideo:
        display_name = unique(name)
        unit = studio_api.create_unit(display_name, own_subsection=own_subsection)
        video = studio_api.create_video(unit, display_name, **SOURCES[source], **fields)
        studio_api.upload_transcripts(video, {language: TRANSCRIPTS[language] for language in transcripts})
        studio_api.publish(unit)
        return PublishedVideo(unit, video, display_name)

    return publish


@pytest.fixture
def watch(learner_page: Page, settings: Settings) -> Callable[[PublishedVideo], VideoPlayer]:
    """Open a published Video as the learner and return its ready player."""

    def open_player(published: PublishedVideo) -> VideoPlayer:
        lms = LearnerUnitPage(learner_page, settings).goto(published.unit)
        return VideoPlayer.in_unit(learner_page, lms.content, published.video).wait_until_ready()

    return open_player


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


class Library(NamedTuple):
    key: str
    title: str
    api: LibraryApi


@pytest.fixture
def library(staff_page: Page, settings: Settings) -> Library:
    """A new, empty v2 content library in the course's org."""
    api = LibraryApi(staff_page.context, settings)
    title = unique("E2E Video library")
    return Library(api.create_library(f"e2e-{uuid.uuid4().hex[:10]}", title), title, api)
