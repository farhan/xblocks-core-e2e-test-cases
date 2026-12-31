"""
Import and export of every block, in one round trip (GO-*). See specs/generic-block.md.

The ``round_trip`` fixture runs once per module:

1. Build a small course archive with every block twice: as a pointer tag (``<html url_name="..."/>`` plus its own
   file) and as an inline tag, each form in its own unit.
2. Import it into a new course A, export A, and import that export into a new course B.
"""

import dataclasses
import tarfile
import uuid
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import NamedTuple

import pytest

from api.openedx import StudioApi, enroll
from config import Settings
from conftest import prepare_context
from pages.lms import LearnerUnitPage
from pages.studio import StudioUnitPage
from tests.generic.blocks import BLOCKS, BlockSpec

FORMS = ("pointer", "inline")


def url_name(form: str, spec: BlockSpec) -> str:
    return f"{form}_{spec.type}"


def display_name(form: str, spec: BlockSpec) -> str:
    return f"Imported {form} {spec.type}"


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_course(root: Path) -> Path:
    """Write the course's OLX under ``root`` and return it as a ``.tar.gz``."""
    course = root / "course"
    _write(course / "course.xml", '<course url_name="run" org="E2E" course="OLX"/>')
    _write(
        course / "course" / "run.xml",
        '<course display_name="E2E generic OLX" start="2020-01-01T00:00:00Z" '
        'advanced_modules="[&quot;word_cloud&quot;, &quot;annotatable&quot;]">'
        '<chapter url_name="section"/></course>',
    )
    _write(course / "chapter/section.xml", '<chapter display_name="Section"><sequential url_name="sub"/></chapter>')
    units = "".join(f'<vertical url_name="{form}"/>' for form in FORMS)
    _write(course / "sequential/sub.xml", f'<sequential display_name="Subsection">{units}</sequential>')

    pointers, inlines = [], []
    for spec in BLOCKS.values():
        attributes, body = spec.olx
        name = url_name("pointer", spec)
        pointers.append(f'<{spec.type} url_name="{name}"/>')
        label = f'display_name="{display_name("pointer", spec)}"'
        if spec.type == "html":
            # Text keeps its body in a separate .html file.
            _write(course / f"html/{name}.xml", f'<html filename="{name}" {label}/>')
            _write(course / f"html/{name}.html", spec.content.data)
        else:
            _write(course / f"{spec.type}/{name}.xml", f"<{spec.type} {label} {attributes}>{body}</{spec.type}>")
        label = f'url_name="{url_name("inline", spec)}" display_name="{display_name("inline", spec)}"'
        inlines.append(f"<{spec.type} {label} {attributes}>{body}</{spec.type}>")
    for form, tags in zip(FORMS, (pointers, inlines), strict=True):
        _write(course / f"vertical/{form}.xml", f'<vertical display_name="{form} unit">{"".join(tags)}</vertical>')

    archive = root / "e2e-generic.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        tar.add(course, arcname="course")
    return archive


class RoundTrip(NamedTuple):
    courses: dict[str, Settings]  # "A" and "B" -> the .env settings, pointed at that course
    exports: dict[str, dict[str, str]]  # "A" and "B" -> {path in the archive: text of each OLX file}


def _read_export(archive: Path) -> dict[str, str]:
    with tarfile.open(archive) as tar:
        return {
            member.name.split("/", 1)[1]: tar.extractfile(member).read().decode()
            for member in tar.getmembers()
            if member.isfile() and member.name.endswith((".xml", ".html"))
        }


@pytest.fixture(scope="module")
def round_trip(browser, settings, staff_storage_state, learner_storage_state, tmp_path_factory) -> RoundTrip:
    work_dir = tmp_path_factory.mktemp("generic-olx")
    staff = prepare_context(browser.new_context(storage_state=staff_storage_state), settings)
    learner = prepare_context(browser.new_context(storage_state=learner_storage_state), settings)
    number = f"GO{uuid.uuid4().hex[:6].upper()}"
    archive = build_course(work_dir)
    courses, exports = {}, {}
    try:
        for label in ("A", "B"):
            course = dataclasses.replace(
                settings, course_number=number, course_run=label, course_name=f"E2E generic OLX {number} {label}"
            )
            api = StudioApi(staff, course)
            api.ensure_course()
            api.import_course(archive)
            # Tutor dev can store an incomplete course structure during an import; publishing again rebuilds it.
            api.publish(course.course_usage_key)
            enroll(learner, course)
            courses[label] = course
            archive = api.export_course(work_dir / f"export-{label}.tar.gz")
            exports[label] = _read_export(archive)
    finally:
        staff.close()
        learner.close()
    return RoundTrip(courses, exports)


def usage_key(course: Settings, block_type: str, name: str) -> str:
    return f"{course.course_key.replace('course-v1:', 'block-v1:')}+type@{block_type}+block@{name}"


@pytest.mark.parametrize("form", FORMS)
def test_go01_import(spec, form, round_trip, staff_page):
    """A pointer tag and an inline tag both import with their name and content."""
    course = round_trip.courses["A"]
    key = usage_key(course, spec.type, url_name(form, spec))

    saved = StudioApi(staff_page.context, course).get_block(key)
    assert saved["metadata"]["display_name"] == display_name(form, spec)
    unit = StudioUnitPage(staff_page, course).goto(usage_key(course, "vertical", form))
    spec.shows(unit.block(key), False)


@pytest.mark.needs("learner")
@pytest.mark.parametrize("form", FORMS)
def test_go02_learner_sees_the_imported_block(spec, form, round_trip, learner_page):
    course = round_trip.courses["A"]
    lms = LearnerUnitPage(learner_page, course).goto(usage_key(course, "vertical", form))
    key = usage_key(course, spec.type, url_name(form, spec))

    spec.shows(lms.content.locator(f'.xblock[data-usage-id="{key}"]'), False)


@pytest.mark.needs("pointer_export")
@pytest.mark.parametrize("form", FORMS)
def test_go03_export_writes_a_pointer_tag(spec, form, round_trip):
    """However it was imported, the block exports as ``<type url_name="..."/>`` plus its own file."""
    export = round_trip.exports["A"]
    name = url_name(form, spec)
    [tag] = ET.fromstring(export[f"vertical/{form}.xml"]).findall(spec.type)

    assert tag.attrib == {"url_name": name}
    assert len(tag) == 0
    assert not (tag.text or "").strip()
    definition = ET.fromstring(export[f"{spec.type}/{name}.xml"])
    assert definition.get("display_name") == display_name(form, spec)


def test_go04_second_export_is_the_same(spec, round_trip):
    """Exporting the re-imported course writes the same OLX for the block as the first export."""
    first, second = (_block_olx(round_trip.exports[label], spec) for label in ("A", "B"))

    assert first
    assert first == second


def _block_olx(export: dict[str, str], spec: BlockSpec) -> dict[str, str]:
    """Everything an export says about the block: its own files, and its tags in the units."""
    files = {path: text for path, text in export.items() if path.startswith(f"{spec.type}/")}
    for form in FORMS:
        for tag in ET.fromstring(export[f"vertical/{form}.xml"]).findall(spec.type):
            files[f"vertical/{form}"] = ET.canonicalize(ET.tostring(tag, encoding="unicode"), strip_text=True)
    return {path: text if path.endswith(".html") else ET.canonicalize(text) for path, text in files.items()}
