"""
Video import and export, in one round trip (spec section 5.5, IM-*).

The ``round_trip`` fixture runs once per module:

1. Patch ``assets/test-courses/Demo Course.tar.gz`` (see ``patch_demo_course``).
2. Import it into a new course A.
3. Export A, and import that export into a new course B.

IM-01 to IM-04 then run against both A and B; IM-05 compares the two exports.
"""

import dataclasses
import json
import tarfile
import time
import uuid
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import NamedTuple

import pytest
from playwright.sync_api import Browser, BrowserContext, Page, expect

from api.openedx import StudioApi, enroll
from config import Settings
from conftest import prepare_context
from media import CLIPS
from pages.lms import LearnerUnitPage
from pages.video_player import VideoPlayer
from tests.video.conftest import ASSETS, YOUTUBE_ID

DEMO_COURSE = ASSETS / "test-courses" / "Demo Course.tar.gz"
DEMO_COURSE_KEY = "Lifelong+Demo101+2022"  # the course the archive was exported from

STATIC_HANDOUT = "effectivemanagementpandemicguide.pdf"
ASSET_HANDOUT = "ico-regulatory-approach-during-coronavirus.pdf"

# Videos of the Demo Course the patch changes (their url_name), and the display names it gives them.
YOUTUBE_VIDEO = "b9070ad944c949a28b65028bd8684f37"  # YouTube 3E7hkPZ-HTk with an English transcript
STATIC_HANDOUT_VIDEO = "729b043d91f1480d89695420229107b4"  # WebM
ASSET_HANDOUT_VIDEO = "c9ec8187d116450988e2583ed381e5b0"  # MP4
INLINE_VERTICAL = "70f4e86c21d94ca094082a135782b223"  # the "webm" unit; gets an inline <video> too
NAMES = {
    "youtube": "E2E YouTube transcript",
    "static_handout": "E2E static handout",
    "asset_handout": "E2E asset-key handout",
    "inline": "E2E inline video",
}
VIDEO_COUNT = 6  # the Demo Course's 5 Videos + the inline one

EN_CUE_1 = "You probably don't realize"


def _edit_video(course_dir: Path, url_name: str, display_name: str, handout: str | None = None) -> None:
    path = course_dir / "video" / f"{url_name}.xml"
    tree = ET.parse(path)
    video = tree.getroot()
    video.set("display_name", display_name)
    if handout:
        ET.SubElement(video, "handout", src=handout)
    tree.write(path, encoding="utf-8")


def patch_demo_course(work_dir: Path) -> Path:
    """
    Copy the Demo Course archive with test-specific changes and return the new archive:

    - a ``/static/`` handout on one Video (xblocks-core#376: such Videos were dropped on import);
    - a handout given as the source course's ``asset-v1`` key on another Video (repointed on import);
    - an inline ``<video>`` element in a unit, next to the archive's pointer ``<video url_name="..."/>``;
    - unique display names, so tests can find each Video.
    """
    source = work_dir / "source"
    with tarfile.open(DEMO_COURSE) as archive:
        archive.extractall(source, filter="data")
    course_dir = source / "course"

    _edit_video(course_dir, YOUTUBE_VIDEO, NAMES["youtube"])
    _edit_video(course_dir, STATIC_HANDOUT_VIDEO, NAMES["static_handout"], handout=f"/static/{STATIC_HANDOUT}")
    _edit_video(
        course_dir,
        ASSET_HANDOUT_VIDEO,
        NAMES["asset_handout"],
        handout=f"/asset-v1:{DEMO_COURSE_KEY}+type@asset+block@{ASSET_HANDOUT}",
    )

    vertical_path = course_dir / "vertical" / f"{INLINE_VERTICAL}.xml"
    tree = ET.parse(vertical_path)
    inline = ET.SubElement(
        tree.getroot(),
        "video",
        url_name="e2e_inline_video",
        display_name=NAMES["inline"],
        youtube=f"1.00:{YOUTUBE_ID}",
        youtube_id_1_0=YOUTUBE_ID,
        html5_sources=json.dumps([CLIPS["mp4"]]),
    )
    ET.SubElement(inline, "source", src=CLIPS["mp4"])
    tree.write(vertical_path, encoding="utf-8")

    patched = work_dir / "e2e-demo-course.tar.gz"
    with tarfile.open(patched, "w:gz") as archive:
        archive.add(course_dir, arcname="course")
    return patched


class ImportedCourse(NamedTuple):
    label: str  # "A" or "B"
    settings: Settings  # .env settings, pointed at this course
    videos: dict[str, tuple[str, str]]  # display name -> (video usage key, unit usage key)


class RoundTrip(NamedTuple):
    courses: dict[str, ImportedCourse]
    exports: dict[str, Path]  # "A" -> export of A, "B" -> export of B


def _video_index(context: BrowserContext, settings: Settings, timeout: float = 120) -> dict[str, tuple[str, str]]:
    """
    Every Video of the course, by display name, with the unit that holds it (from the LMS blocks API).

    The LMS rebuilds a course's block structure in a background task after a publish, so poll
    until every Video is listed.
    """
    deadline = time.monotonic() + timeout
    while True:
        videos = _read_video_index(context, settings)
        if len(videos) >= VIDEO_COUNT or time.monotonic() > deadline:
            return videos
        time.sleep(2)  # waiting on a server-side task, not on the UI


def _read_video_index(context: BrowserContext, settings: Settings) -> dict[str, tuple[str, str]]:
    response = context.request.get(
        f"{settings.lms_url}/api/courses/v2/blocks/",
        params={
            "course_id": settings.course_key,
            "all_blocks": "true",
            "depth": "all",
            "requested_fields": "children,display_name,type",
        },
    )
    assert response.ok, f"Reading the blocks of {settings.course_key} failed: HTTP {response.status}"
    blocks = response.json()["blocks"]
    parent = {child: key for key, block in blocks.items() for child in block.get("children", [])}
    return {block["display_name"]: (key, parent[key]) for key, block in blocks.items() if block["type"] == "video"}


def _new_course(settings: Settings, number: str, label: str) -> Settings:
    return dataclasses.replace(
        settings, course_number=number, course_run=label, course_name=f"E2E Video import {number} {label}"
    )


@pytest.fixture(scope="module")
def round_trip(
    browser: Browser,
    settings: Settings,
    staff_storage_state: str,
    learner_storage_state: str,
    tmp_path_factory: pytest.TempPathFactory,
) -> RoundTrip:
    work_dir = tmp_path_factory.mktemp("import-export")
    staff = prepare_context(browser.new_context(storage_state=staff_storage_state), settings)
    learner = prepare_context(browser.new_context(storage_state=learner_storage_state), settings)
    number = f"IM{uuid.uuid4().hex[:6].upper()}"
    archive = patch_demo_course(work_dir)
    courses, exports = {}, {}
    try:
        for label in ("A", "B"):
            course_settings = _new_course(settings, number, label)
            api = StudioApi(staff, course_settings)
            api.ensure_course()  # create the course; the import replaces its content
            api.import_course(archive)
            # Tutor dev runs the LMS cache update inline, part-way through the import, and can store a
            # structure with only the course root. Publishing the course again rebuilds it.
            api.publish(course_settings.course_usage_key)
            enroll(learner, course_settings)
            courses[label] = ImportedCourse(label, course_settings, _video_index(staff, course_settings))
            # Course B is imported from A's export.
            archive = exports[label] = api.export_course(work_dir / f"export-{label}.tar.gz")
    finally:
        staff.close()
        learner.close()
    return RoundTrip(courses, exports)


@pytest.fixture(params=["A", "B"])
def imported(request: pytest.FixtureRequest, round_trip: RoundTrip) -> ImportedCourse:
    """Each test runs once on course A (imported archive) and once on course B (re-imported export)."""
    return round_trip.courses[request.param]


def open_unit(page: Page, course: ImportedCourse, name: str) -> LearnerUnitPage:
    return LearnerUnitPage(page, course.settings).goto(course.videos[name][1])


def video_block(lms: LearnerUnitPage, course: ImportedCourse, name: str):
    return lms.content.locator(f'.xblock[data-usage-id="{course.videos[name][0]}"]')


def demo_static_file(name: str) -> bytes:
    with tarfile.open(DEMO_COURSE) as archive:
        return archive.extractfile(f"course/static/{name}").read()


def assert_handout_download(page: Page, lms: LearnerUnitPage, course: ImportedCourse, name: str, file: str) -> None:
    link = video_block(lms, course, name).get_by_role("link", name="Download Handout")
    expect(link).to_be_visible()
    response = page.request.get(link.evaluate("e => e.href"))
    assert response.ok, f"Downloading the handout failed: HTTP {response.status}"
    assert response.body() == demo_static_file(file)


def test_all_videos_imported(imported):
    """IM-01: every Video of the archive is in the course, including the patched ones."""
    assert len(imported.videos) == VIDEO_COUNT, sorted(imported.videos)
    assert set(NAMES.values()) <= set(imported.videos)


@pytest.mark.youtube
def test_youtube_transcript_imported(imported, learner_page):
    """IM-01: the YouTube Video's English transcript came with it and shows in the LMS player."""
    lms = open_unit(learner_page, imported, NAMES["youtube"])
    player = VideoPlayer(learner_page, video_block(lms, imported, NAMES["youtube"])).wait_until_ready()

    expect(player.line(1)).to_have_text(EN_CUE_1)


def test_static_handout_survives_import(imported, learner_page):
    """IM-02: a Video with a /static/ handout is imported (xblocks-core#376), and its handout downloads."""
    assert NAMES["static_handout"] in imported.videos, "The Video with a /static/ handout was dropped on import"
    lms = open_unit(learner_page, imported, NAMES["static_handout"])

    assert_handout_download(learner_page, lms, imported, NAMES["static_handout"], STATIC_HANDOUT)


def test_asset_key_handout_is_repointed(imported, learner_page, staff_page):
    """IM-03: a handout given as another course's asset key points at the importing course."""
    api = StudioApi(staff_page.context, imported.settings)
    handout = api.get_block(imported.videos[NAMES["asset_handout"]][0])["metadata"]["handout"]
    target = imported.settings.course_key.removeprefix("course-v1:")
    assert handout == f"/asset-v1:{target}+type@asset+block@{ASSET_HANDOUT}"

    lms = open_unit(learner_page, imported, NAMES["asset_handout"])
    assert_handout_download(learner_page, lms, imported, NAMES["asset_handout"], ASSET_HANDOUT)


def test_inline_and_pointer_videos(imported, staff_page):
    """IM-04: an inline <video> and the pointer <video url_name> in the same unit both import with their fields."""
    api = StudioApi(staff_page.context, imported.settings)
    inline_key, inline_unit = imported.videos[NAMES["inline"]]
    pointer_key, pointer_unit = imported.videos[NAMES["static_handout"]]
    assert inline_unit == pointer_unit, "Both Videos should be in the patched unit"

    inline = api.get_block(inline_key)["metadata"]
    assert inline["youtube_id_1_0"] == YOUTUBE_ID
    assert inline["html5_sources"] == [CLIPS["mp4"]]
    assert api.get_block(pointer_key)["metadata"]["display_name"] == NAMES["static_handout"]


def _video_olx(export: Path, course_key: str) -> dict[str, str]:
    """
    Every Video's OLX file in an export, keyed by file name, canonicalized for comparison.

    Asset keys hold the course key (the repointed handout), so it's replaced with a placeholder.
    """
    course_id = course_key.removeprefix("course-v1:")
    with tarfile.open(export) as archive:
        return {
            Path(member.name).name: ET.canonicalize(
                archive.extractfile(member).read().decode().replace(course_id, "COURSE"), strip_text=True
            )
            for member in archive.getmembers()
            if member.isfile() and "/video/" in member.name and member.name.endswith(".xml")
        }


def test_round_trip_keeps_video_olx(round_trip):
    """IM-05: exporting the re-imported course gives the same Video OLX as the first export."""
    first, second = (
        _video_olx(round_trip.exports[label], round_trip.courses[label].settings.course_key) for label in ("A", "B")
    )

    assert len(first) == VIDEO_COUNT
    assert first.keys() == second.keys()
    for name, olx in first.items():
        assert second[name] == olx, f"{name} changed in the round trip"
