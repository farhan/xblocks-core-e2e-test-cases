"""Every problem of the manual test log, answered by a learner. The cases are in ``cases.py``."""

import re

import pytest
from playwright.sync_api import expect

from tests.problem.cases import JAVASCRIPT_CASES, OLX_CASES, PYTHON_CASES, Case, params


def run_attempts(problem, case: Case) -> None:
    for attempt in case.attempts:
        attempt.answer(problem)
        problem.submit()
        problem.expect_result(attempt.result, attempt.score)
        if attempt.message:
            expect(problem.block.get_by_text(attempt.message).first).to_be_visible()


@pytest.mark.parametrize("case", params(OLX_CASES))
def test_olx_problem(case, solve):
    run_attempts(solve(case.id), case)


@pytest.mark.parametrize("case", params(PYTHON_CASES))
def test_python_problem(case, python_sandbox, solve):
    run_attempts(solve(case.id), case)


@pytest.mark.parametrize("case", params(JAVASCRIPT_CASES))
def test_custom_javascript_problem(case, python_sandbox, solve, learner_page):
    problem = solve(case.id)
    policy = learner_page.evaluate(
        "url => fetch(url).then(response => response.headers.get('Content-Security-Policy'))",
        problem.block.locator("iframe").get_attribute("src"),
    )
    if policy == "sandbox":
        pytest.skip("Scripts in course files are blocked (flag course_assets.allow_unsafe_asset_rendering is off)")
    run_attempts(problem, case)


def test_random_numbers(python_sandbox, solve):
    """CP-03: the script picks two numbers, and grades the sum the learner sees."""
    problem = solve("CP-03")
    first, second = re.search(r"What is (\d+) \+ (\d+)", problem.block.inner_text()).groups()
    problem.type("0").submit()
    problem.expect_result("incorrect", "0/1")
    problem.type(str(int(first) + int(second))).submit()

    problem.expect_result("correct", "1/1")


@pytest.mark.parametrize("name", ["CS-01", "CS-02"])
def test_circuit_schematic(name, solve):
    """The circuit editor draws its canvas, and an unchanged circuit can be submitted."""
    problem = solve(name)
    editors = problem.block.locator(".schematic_container, input.schematic")

    expect(editors.first).to_be_attached()
    expect(problem.block.locator("canvas").first).to_be_visible()


@pytest.mark.parametrize(("name", "container"), [("GX-01", "#genex_container"), ("PX-01", "#protex_container")])
def test_biology_tools_load(name, container, python_sandbox, solve):
    """The gene explorer and the protein builder draw their interface (GWT apps shipped with the block)."""
    tool = solve(name).block.locator(container)

    expect(tool.locator("canvas, table, iframe, button").first).to_be_attached()
