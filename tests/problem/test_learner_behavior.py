"""Buttons and settings of a Problem, as the learner meets them (PB-*). See specs/problem-block.md."""

import re
from contextlib import contextmanager

import pytest
from playwright.sync_api import Error, expect

from api.openedx import instructor_action
from tests.problem.cases import OLX_CASES, params
from tests.problem.conftest import problem_key


@contextmanager
def precondition():
    """
    For tests of open bugs: a failure in here is a real failure, not the expected one.

    ``xfail(raises=AssertionError)`` accepts only the assertion about the bug, so a broken setup can't hide behind it.
    """
    try:
        yield
    except (AssertionError, Error) as error:
        pytest.fail(f"The setup for this bug failed: {error}")


def open_bug(what: str):
    """Mark a test of a bug that is still open. Once it's fixed the test fails, as a reminder to remove the mark."""
    issue = "https://github.com/openedx/xblocks-core/issues/396"
    return pytest.mark.xfail(strict=True, raises=AssertionError, reason=f"Open bug, {issue}: {what}")


def test_pb01_unanswered_problem(solve):
    problem = solve("plain")

    expect(problem.heading).to_have_text("plain")
    expect(problem.progress).to_have_text(re.compile(r"1 point possible"))
    expect(problem.submit_button).to_be_disabled()
    expect(problem.show_answer_button).to_have_count(0)
    expect(problem.reset_button).to_have_count(0)
    expect(problem.save_button).to_have_count(0)


def test_pb02_answer_and_result_survive_a_reload(solve):
    problem = solve("resume").choose("Paris")
    problem.submit()
    problem.expect_result("correct", "1/1")

    problem = solve("resume")
    expect(problem.choice("Paris")).to_be_checked()
    problem.expect_score("1/1")


def test_pb03_hints_show_one_at_a_time(solve):
    problem = solve("hints")
    problem.next_hint()
    expect(problem.hints).to_have_count(1)
    expect(problem.hints.first).to_contain_text("Hint (1 of 2): It is known as the City of Light.")

    problem.next_hint()
    expect(problem.hints).to_have_count(2)
    expect(problem.hints.last).to_contain_text("Hint (2 of 2): It contains the Eiffel Tower.")
    expect(problem.hint_button).to_be_disabled()


def test_pb04_attempts_run_out(solve):
    problem = solve("two_attempts")
    expect(problem.attempts).to_contain_text("You have used 0 of 2 attempts")
    problem.choose("London").submit()
    expect(problem.attempts).to_contain_text("You have used 1 of 2 attempts")
    expect(problem.show_answer_button).to_have_count(0)

    problem.choose("Berlin").submit()
    problem.expect_result("incorrect", "0/1")
    expect(problem.attempts).to_contain_text("You have used 2 of 2 attempts")
    expect(problem.submit_button).to_be_disabled()
    expect(problem.show_answer_button).to_be_visible()


def test_pb05_show_answer(solve):
    problem = solve("show_always")
    explanation = problem.block.get_by_text("Paris has been the capital since 987.")
    expect(explanation).to_have_count(0)
    problem.show_answer()

    expect(explanation).to_be_visible()


@pytest.mark.parametrize(
    ("name", "after_wrong", "after_right"),
    [("show_never", 0, 0), ("show_answered", 0, 1), ("show_finished", 0, 1)],
)
def test_pb06_when_show_answer_appears(name, after_wrong, after_right, solve):
    problem = solve(name)
    problem.choose("London").submit()
    problem.expect_result("incorrect")
    expect(problem.show_answer_button).to_have_count(after_wrong)

    problem.choose("Paris").submit()
    problem.expect_result("correct")
    expect(problem.show_answer_button).to_have_count(after_right)


def test_pb07_reset_clears_the_answer(solve):
    problem = solve("reset")
    problem.choose("London").submit()
    problem.expect_result("incorrect", "0/1")
    problem.reset()

    expect(problem.result).to_have_count(0)
    expect(problem.choice("London")).not_to_be_checked()
    problem.choose("Paris").submit()
    problem.expect_result("correct", "1/1")
    # A correct answer can't be reset.
    expect(problem.reset_button).to_have_count(0)


def test_pb08_no_reset_button_when_it_is_off(solve):
    problem = solve("no_reset")
    problem.choose("London").submit()
    problem.expect_result("incorrect")

    expect(problem.reset_button).to_have_count(0)


def test_pb09_save_keeps_the_answer_without_grading(solve):
    problem = solve("save").choose("Paris")
    problem.save()
    expect(problem.saved).to_contain_text("Your answers have been saved but not graded.")
    expect(problem.attempts).to_contain_text("You have used 0 of 3 attempts")

    problem = solve("save")
    expect(problem.choice("Paris")).to_be_checked()
    expect(problem.saved).to_contain_text("Your answers were previously saved.")
    problem.submit()
    problem.expect_result("correct", "1/1")


def test_pb10_wait_between_attempts(solve):
    problem = solve("timer")
    problem.choose("London").submit()
    problem.expect_result("incorrect")
    problem.choose("Paris").submit()

    expect(problem.alert).to_contain_text("You must wait at least 1 minute between submissions.")
    problem.expect_score("0/1")


def test_pb11_weight(solve):
    problem = solve("weight")
    problem.expect_score("0/5")
    problem.choose("Paris").submit()

    problem.expect_result("correct", "5/5")


def test_pb12_hidden_results(solve):
    problem = solve("results_hidden")
    problem.choose("London").submit()

    expect(problem.result).to_have_text(re.compile(r"^\s*Answer submitted\.\s*$"))
    expect(problem.block.get_by_text("Incorrect", exact=True)).to_have_count(0)
    expect(problem.progress).not_to_contain_text("0/1")


@pytest.mark.parametrize(
    ("name", "label", "score"),
    [
        ("first_score", "First Score", "0/1"),
        ("last_score", "Last Score", "1/1"),
        ("highest_score", "Highest Score", "1/1"),
        ("average_score", "Average Score", "0.5/1"),
    ],
)
def test_pb13_grading_method(name, label, score, solve):
    """A wrong answer, then the right one."""
    problem = solve(name)
    expect(problem.attempts).to_contain_text(f"Grading method: {label}")
    problem.choose("London").submit()
    problem.expect_result("incorrect", "0/1")
    problem.choose("Paris").submit()

    problem.expect_score(score)


def test_pb14_shuffled_order_stays_the_same_for_a_learner(solve):
    first = solve("shuffled").choices.all_inner_texts()
    assert sorted(first) == sorted(["One", "Two", "Three", "Four", "Five", "Six"])

    assert solve("shuffled").choices.all_inner_texts() == first


def test_pb15_past_due(solve):
    problem = solve("past_due")

    expect(problem.submit_button).to_be_disabled()
    expect(problem.show_answer_button).to_be_visible()


def test_pb16_staff_reset_attempts(solve, staff_page, problem_course, settings):
    problem = solve("staff_reset")
    problem.choose("London").submit()
    problem.expect_result("incorrect", "0/1")
    instructor_action(
        staff_page.context,
        problem_course,
        "reset_student_attempts",
        problem_key(problem_course, "staff_reset"),
        unique_student_identifier=settings.learner.username,
        delete_module="true",
    )

    problem = solve("staff_reset")
    expect(problem.choice("London")).not_to_be_checked()
    expect(problem.progress).to_have_text(re.compile(r"1 point possible"))


@open_bug("rescore lowers a correct grade")
def test_pb17_rescore_keeps_a_correct_grade(solve, staff_page, problem_course, settings):
    """Wrong answer, Reset, right answer, then staff rescore: the grade must stay 1/1."""
    with precondition():
        problem = solve("rescore")
        problem.choose("London").submit()
        problem.expect_result("incorrect", "0/1")
        problem.reset()
        problem.choose("Paris").submit()
        problem.expect_result("correct", "1/1")
        key = problem_key(problem_course, "rescore")
        instructor_action(
            staff_page.context,
            problem_course,
            "rescore_problem",
            key,
            unique_student_identifier=settings.learner.username,
            only_if_higher="false",
        )

    solve("rescore").expect_score("1/1")


@open_bug("the label is escaped twice")
def test_pb18_chemical_equation_label(solve):
    with precondition():
        field = solve("chemical_label").block.get_by_role("textbox")
        expect(field).to_have_attribute("aria-label", re.compile("^Salt .* water$"))

    assert field.get_attribute("aria-label") == "Salt & water"


@open_bug("screen readers get the raw tags")
def test_pb19_clarification_text(solve):
    with precondition():
        text = solve("clarification").block.get_by_role("note", name="Clarification").locator(".sr")
        expect(text).to_contain_text("largest")

    assert text.text_content() == "(the largest one)"


@pytest.mark.parametrize("case", params([case for case in OLX_CASES if case.id in ("SS-09", "NI-10", "DD-10")]))
def test_pb20_page_has_no_js_errors(case, solve, js_errors):
    problem = solve(case.id)
    case.attempts[-1].answer(problem)
    problem.submit()
    problem.expect_result("correct")

    assert js_errors == []
