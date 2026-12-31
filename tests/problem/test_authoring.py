"""Creating Problems in Studio: the visual, Markdown and advanced editors (PA-*). See specs/problem-block.md."""

from collections.abc import Callable

import pytest
from playwright.sync_api import Page, expect

from config import Settings
from pages.lms import LearnerBlockPage
from pages.problem import Problem
from pages.problem_editor import ProblemEditor, select_problem_type
from pages.studio import StudioUnitPage
from tests.problem.cases import MARKDOWN_CASES, choose, params, pick, right, type_, wrong
from tests.problem.test_learner_cases import run_attempts
from tests.video.conftest import unique


@pytest.fixture
def new_problem(staff_page: Page, settings: Settings, studio_api) -> Callable[..., tuple[str, str, ProblemEditor]]:
    """Add a Problem of a type to a new unit in Studio; return the unit, the usage key and the open editor."""

    def create(test_id: str, problem_type: str) -> tuple[str, str, ProblemEditor]:
        unit = studio_api.create_unit(unique(test_id))
        key = StudioUnitPage(staff_page, settings).goto(unit).add_component("Problem")
        return unit, key, select_problem_type(staff_page, problem_type)

    return create


@pytest.fixture
def open_as_learner(studio_api, learner_page: Page, settings: Settings) -> Callable[[str, str], Problem]:
    def publish_and_open(unit: str, key: str) -> Problem:
        studio_api.publish(unit)
        return Problem(learner_page, LearnerBlockPage(learner_page, settings).goto(key).block)

    return publish_and_open


VISUAL = {
    "Single select": (
        {"London": False, "Paris": True},
        "London",
        (wrong(choose("London"), message="Try again"), right(choose("Paris"))),
    ),
    "Multi-select": (
        {"Paris": True, "Lyon": True, "Berlin": False},
        "Berlin",
        (wrong(choose("Berlin"), message="Try again"), right(choose("Paris", "Lyon"))),
    ),
    "Dropdown": (
        {"London": False, "Paris": True},
        "London",
        (wrong(pick("London"), message="Try again"), right(pick("Paris"))),
    ),
    "Numerical input": ({"42": True}, None, (wrong(type_("30")), right(type_("42")))),
    "Text input": ({"Paris": True}, None, (wrong(type_("London")), right(type_("Paris")))),
}


@pytest.mark.parametrize("problem_type", VISUAL)
def test_pa01_visual_editor(problem_type, new_problem, open_as_learner, studio_api):
    """Each common type: question, answers, feedback, hints, explanation and settings, then a learner solves it."""
    answers, with_feedback, attempts = VISUAL[problem_type]
    unit, key, editor = new_problem("PA-01", problem_type)
    name = unique("Visual")
    editor.set_question("Which one is right?")
    editor.set_answers(answers, feedback={with_feedback: "Try again"} if with_feedback else None)
    editor.set_explanation("Because it is.").add_hints("First hint", "Second hint")
    editor.set_scoring(attempts=5, points="2").set_show_answer("Always")
    editor.set_display_name(name)
    editor.save()

    fields = studio_api.get_block(key)["metadata"]
    assert fields["display_name"] == name
    assert (fields["max_attempts"], float(fields["weight"]), fields["showanswer"]) == (5, 2.0, "always")

    problem = open_as_learner(unit, key)
    expect(problem.block).to_contain_text("Which one is right?")
    problem.next_hint()
    expect(problem.hints.first).to_contain_text("First hint")
    for attempt in attempts:
        attempt.answer(problem)
        problem.submit()
        problem.expect_result(attempt.result, "2/2" if attempt.result == "correct" else "0/2")
        if attempt.message:
            expect(problem.block.get_by_text(attempt.message).first).to_be_visible()
    problem.show_answer()
    expect(problem.block.get_by_text("Because it is.")).to_be_visible()


@pytest.mark.parametrize("case", params(MARKDOWN_CASES))
def test_pa02_markdown_editor(case, new_problem, open_as_learner):
    unit, key, editor = new_problem(f"PA-02 {case.id}", "Single select")
    editor.switch_to("markdown").set_raw(case.markdown)
    editor.save()

    run_attempts(open_as_learner(unit, key), case)


def test_pa03_advanced_editor(new_problem, open_as_learner, studio_api):
    unit, key, editor = new_problem("PA-03", "Blank problem")
    question = '<stringresponse answer="Paris"><label>Capital of France?</label><textline/></stringresponse>'
    editor.set_raw(f"<problem>{question}</problem>").save()

    assert "<stringresponse" in studio_api.get_block(key)["data"]
    problem = open_as_learner(unit, key)
    problem.type("Paris").submit()
    problem.expect_result("correct", "1/1")


@pytest.mark.parametrize(
    ("template", "tag"),
    [
        ("Circuit schematic builder", "schematicresponse"),
        ("Custom JavaScript display and grading", "jsinput"),
        ("Custom Python-evaluated input", "customresponse"),
        ("Image mapped input", "imageresponse"),
        ("Math expression input", "formularesponse"),
        ("Problem with adaptive hint", "customresponse"),
    ],
)
def test_pa04_advanced_templates(template, tag, new_problem, studio_api):
    """Each advanced type starts from its own example, and saves."""
    _, key, editor = new_problem("PA-04", template)
    expect(editor.raw).to_be_visible()
    editor.save()

    assert f"<{tag}" in studio_api.get_block(key)["data"]


def test_pa05_reset_and_timer_settings(new_problem, studio_api):
    _, key, editor = new_problem("PA-05", "Single select")
    editor.set_question("Pick one").set_answers({"One": True, "Two": False})
    editor.set_scoring(method="Highest score").set_reset_button(True).set_time_between_attempts(30)
    editor.save()

    fields = studio_api.get_block(key)["metadata"]
    assert fields["grading_method"] == "highest_score"
    assert fields["show_reset_button"] is True
    assert fields["submission_wait_seconds"] == 30


def test_pa06_number_tolerance(new_problem, open_as_learner):
    unit, key, editor = new_problem("PA-06", "Numerical input")
    editor.set_question("Speed of sound in m/s?").set_answers({"343": True}).set_tolerance("Percentage", "2")
    editor.save()

    problem = open_as_learner(unit, key)
    problem.type("360").submit()
    problem.expect_result("incorrect")
    problem.type("349").submit()
    problem.expect_result("correct")


def test_pa07_reopened_editor_shows_what_was_saved(new_problem, staff_page, settings):
    unit, key, editor = new_problem("PA-07", "Single select")
    editor.set_question("Saved question").set_answers({"Yes": True, "No": False}).add_hints("Saved hint")
    editor.save()

    StudioUnitPage(staff_page, settings).goto(unit).click_edit(key)
    reopened = ProblemEditor(staff_page)
    question = reopened.dialog.locator("iframe.tox-edit-area__iframe").first.content_frame.locator("body")
    expect(question).to_contain_text("Saved question")
    expect(reopened.answers).to_have_count(2)
    expect(reopened.answers.first.get_by_role("radio")).to_be_checked()
    expect(reopened.hints).to_have_count(1)
    expect(reopened.hints.first.content_frame.locator("body")).to_have_text("Saved hint")


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="Open bug in the authoring MFE's Problem editor")
def test_pa08_changing_the_correct_answer_keeps_feedback(new_problem, studio_api):
    """Marking another answer correct must not drop the feedback already written for an answer."""
    _, key, editor = new_problem("PA-08", "Single select")
    editor.set_question("Pick one").set_answers({"London": True, "Paris": False})
    london, paris = editor.answers.all()
    london.get_by_role("button", name="Toggle feedback").click()
    # Real typing, then leaving the box, as an author does.
    feedback = london.locator("iframe").nth(1).content_frame.locator("body")
    feedback.press_sequentially("Try again")
    editor.dialog.locator("iframe.tox-edit-area__iframe").first.content_frame.locator("body").click()
    paris.get_by_role("radio").check()
    # The box closes a moment later, while the author goes on with the rest of the problem.
    editor.add_hints("A hint")
    editor.save()

    assert "Try again" in studio_api.get_block(key)["data"]
