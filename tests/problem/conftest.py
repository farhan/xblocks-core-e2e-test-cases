"""Fixtures for the Problem tests: the imported course with every problem, and the learner's view of one."""

import dataclasses
import uuid
from collections.abc import Callable

import pytest
from playwright.sync_api import Browser, Page

from api.openedx import StudioApi, enroll
from config import Settings
from conftest import prepare_context
from pages.lms import LearnerBlockPage
from pages.problem import Problem
from tests.problem.behaviors import BEHAVIORS
from tests.problem.cases import ASSETS, OLX_CASES
from tests.problem.course import SANDBOX_PROBE, build_archive, with_fields


@pytest.fixture(scope="session")
def problem_course(
    browser: Browser,
    settings: Settings,
    staff_storage_state: str,
    learner_storage_state: str,
    tmp_path_factory: pytest.TempPathFactory,
) -> Settings:
    """A new course with every problem of the learner tests. Returns the .env settings, pointed at it."""
    problems = {file.stem: with_fields(file.read_text("utf-8"), file.stem) for file in (ASSETS / "olx").glob("*.xml")}
    problems |= {name: with_fields(olx, name, **fields) for name, (olx, fields) in BEHAVIORS.items()}
    problems["sandbox"] = with_fields(SANDBOX_PROBE, "sandbox")
    missing = {case.id for case in OLX_CASES} - set(problems)
    assert not missing, f"No OLX file for {sorted(missing)}"

    number = f"PB{uuid.uuid4().hex[:6].upper()}"
    course = dataclasses.replace(settings, course_number=number, course_run="run", course_name=f"E2E problems {number}")
    staff = prepare_context(browser.new_context(storage_state=staff_storage_state), settings)
    learner = prepare_context(browser.new_context(storage_state=learner_storage_state), settings)
    try:
        api = StudioApi(staff, course)
        api.ensure_course()
        api.import_course(build_archive(tmp_path_factory.mktemp("problems"), problems))
        # Tutor dev can store an incomplete course structure during an import; publishing again rebuilds it.
        api.publish(course.course_usage_key)
        enroll(learner, course)
    finally:
        staff.close()
        learner.close()
    return course


def problem_key(course: Settings, name: str) -> str:
    return f"{course.course_key.replace('course-v1:', 'block-v1:')}+type@problem+block@{name}"


@pytest.fixture
def solve(learner_page: Page, problem_course: Settings) -> Callable[[str], Problem]:
    """
    Open one problem of ``problem_course`` as the learner: ``solve("SS-06")``.

    Uses the LMS page the Learning MFE embeds (``/xblock/<key>``), which loads much faster than the MFE.
    ``tests/generic/`` checks the block inside the MFE.
    """

    def open_problem(name: str) -> Problem:
        block = LearnerBlockPage(learner_page, problem_course).goto(problem_key(problem_course, name)).block
        return Problem(learner_page, block)

    return open_problem


@pytest.fixture(scope="session")
def _sandbox_result() -> dict[str, bool]:
    return {}


@pytest.fixture
def python_sandbox(_sandbox_result: dict[str, bool], solve) -> None:
    """Skip the test when the stack can't run the Python in problems (plain Tutor can't). Checked once per run."""
    if "works" not in _sandbox_result:
        _sandbox_result["works"] = "Answer: 42" in solve("sandbox").block.inner_text()
    if not _sandbox_result["works"]:
        pytest.skip("This stack has no Python sandbox (codejail), so problems with Python scripts can't run")
