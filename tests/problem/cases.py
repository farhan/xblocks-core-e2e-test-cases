"""
The learner side of the manual test log, as data (specs/problem-block.md).

A ``Case`` is one numbered entry of the log. Its problem is ``assets/problem/olx/<id>.xml`` or, for Markdown
problems, ``assets/problem/markdown/<id>.md``. Each ``Attempt`` answers the problem, submits, and says what must
come back. Attempts of a case run in order on the same problem.
"""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pytest
from playwright.sync_api import expect

from pages.problem import Problem

ASSETS = Path(__file__).resolve().parents[2] / "assets" / "problem"


@dataclass(frozen=True)
class Attempt:
    answer: Callable[[Problem], object]
    result: str  # "correct", "incorrect" or "partial"
    score: str  # "earned/possible"
    message: str | None = None  # feedback that must show


@dataclass(frozen=True)
class Case:
    id: str
    title: str
    attempts: tuple[Attempt, ...]

    @property
    def markdown(self) -> str:
        return (ASSETS / "markdown" / f"{self.id}.md").read_text(encoding="utf-8")


def right(answer, score="1/1", message=None) -> Attempt:
    return Attempt(answer, "correct", score, message)


def wrong(answer, score="0/1", message=None) -> Attempt:
    return Attempt(answer, "incorrect", score, message)


def partly(answer, score, message=None) -> Attempt:
    return Attempt(answer, "partial", score, message)


def choose(*texts: str):
    return lambda problem: problem.choose(*texts)


def choose_one(text: str):
    """Pick a radio button, leaving the problem's checkboxes alone."""
    return lambda problem: problem.choice(text).check()


def pick(option: str):
    return lambda problem: problem.pick(option)


def type_(*values: str):
    return lambda problem: problem.type(*values)


def click_image(x: int, y: int):
    return lambda problem: problem.block.locator("[id^='imageinput_']").click(position={"x": x, "y": y})


def in_iframe(action):
    """Answer a Custom JavaScript problem (jsinput), whose interface is an iframe."""

    def answer(problem: Problem) -> None:
        # The block connects to the iframe a moment after the page loads; submitting before that fails.
        expect(problem.block.locator(".jsinput")).to_have_attribute("data-processed", "true")
        action(problem.block.locator("iframe").content_frame)

    return answer


def annotate(comment: str, tag: str):
    """Answer an annotation problem: a comment, and one of the tags, which are list items without a role."""

    def answer(problem: Problem) -> None:
        problem.block.locator("textarea.comment").fill(comment)
        problem.block.locator(".tag", has_text=tag).click()

    return answer


def answer_all(*steps):
    def answer(problem: Problem) -> None:
        for step in steps:
            step(problem)

    return answer


OLX_CASES = [
    # Single select
    Case(
        "SS-06",
        "partial credit",
        (wrong(choose("Apple")), partly(choose("Tomato"), "0.25/1"), right(choose("Potato"))),
    ),
    Case("SS-07", "shuffled answers", (wrong(choose("Napster")), right(choose("The iPod")))),
    Case(
        "SS-08",
        "targeted feedback",
        (
            wrong(choose("Green"), message="Green is a secondary color (Blue + Yellow)."),
            wrong(choose("Orange"), message="Orange is a secondary color (Red + Yellow)."),
            right(choose("Red")),
        ),
    ),
    Case("SS-09", "demand hints", (wrong(choose("London")), right(choose("Paris")))),
    Case("SS-10", "answer pool", (right(choose("Whale")),)),
    # Multi-select
    Case(
        "MS-06",
        "partial credit, every decision counts",
        (
            partly(choose("Apple", "Pumpkin"), "0.75/1"),
            right(choose("Apple", "Pumpkin", "Tomato")),
        ),
    ),
    Case(
        "MS-07",
        "partial credit, halves",
        (partly(choose("2", "3"), "0.5/1"), partly(choose("2"), "0.25/1"), right(choose("2", "3", "5"))),
    ),
    Case(
        "MS-08",
        "compound hints",
        (
            wrong(choose("Oil", "Milk"), message="Oil and milk do not mix well for salad dressing."),
            right(choose("Oil", "Vinegar"), message="Correct! Oil and vinegar are the base."),
        ),
    ),
    Case(
        "MS-09",
        "hints for selected and unselected choices",
        (
            wrong(choose("Curly braces for blocks"), message="Incorrect. Python uses indentation."),
            right(choose("Dynamic Typing"), message="Correct, Python is dynamically typed."),
        ),
    ),
    # Dropdown
    Case("DD-06", "options attribute", (wrong(pick("Nominal")), right(pick("Discrete")))),
    Case("DD-07", "inline dropdown", (wrong(pick("Seoul")), right(pick("Tokyo")))),
    Case(
        "DD-08",
        "option hints",
        (
            wrong(pick("Apple"), message="An apple is a fruit commonly found in pies."),
            wrong(pick("Pumpkin"), message="A pumpkin is technically a fruit (squash family)."),
            right(pick("Potato"), message="Correct! A potato is a tuber."),
        ),
    ),
    Case(
        "DD-09",
        "labeled option hints",
        (wrong(pick("Vegetable"), message="Common Misconception"), right(pick("Fruit"), message="Botany Fact")),
    ),
    Case("DD-10", "solution and demand hints", (wrong(pick("Mars")), right(pick("Jupiter")))),
    # Numerical input
    Case("NI-06", "percentage tolerance", (wrong(type_("3.3")), right(type_("3.14")), right(type_("3.2")))),
    Case(
        "NI-07",
        "scientific notation and additional answer",
        (
            wrong(type_("93")),
            right(type_("9.3*10^7"), message="That is the correct average distance!"),
            right(type_("93000000")),
        ),
    ),
    Case(
        "NI-08",
        "partial credit for a close answer",
        (wrong(type_("110")), partly(type_("104"), "0.5/1"), right(type_("100"))),
    ),
    Case("NI-10", "trailing text", (wrong(type_("8")), right(type_("9.8")))),
    # Text input
    Case(
        "TI-04",
        "several answers, case insensitive",
        (
            wrong(type_("France")),
            right(type_("usa")),
            right(type_("united states")),
            right(type_("AMERICA")),
        ),
    ),
    Case(
        "TI-05",
        "case sensitive",
        (
            wrong(type_("openedx"), message="Incorrect. Check your capitalization."),
            right(type_("OpenEdX"), message="Correct! You respected the capitalization."),
        ),
    ),
    Case("TI-06", "regular expression", (wrong(type_("Red")), right(type_("Color Red")))),
    Case(
        "TI-07",
        "feedback for known wrong answers",
        (
            wrong(type_("New York City"), message="NYC is the largest city, but not the capital."),
            wrong(type_("manhattan"), message="Manhattan is a borough, not the capital city."),
            right(type_("albany")),
        ),
    ),
    Case("TI-08", "trailing text and input size", (wrong(type_("13")), right(type_("11")))),
    # Image mapped input
    Case("IM-01", "one rectangle", (wrong(click_image(400, 300)), right(click_image(50, 50)))),
    Case(
        "IM-02",
        "two rectangles",
        (wrong(click_image(300, 200)), right(click_image(50, 50)), right(click_image(550, 350))),
    ),
    Case("IM-03", "polygon", (wrong(click_image(210, 160)), right(click_image(250, 220)))),
    # Math expression input
    Case("ME-01", "algebra", (wrong(type_("m*v^2")), right(type_("0.5*m*v^2")), right(type_("(m*v*v)/2")))),
    Case("ME-02", "Greek variables and trigonometry", (wrong(type_("A*cos(omega*t)")), right(type_("A*sin(omega*t)")))),
    Case(
        "AN-01",
        "annotation",
        (
            wrong(annotate("My comment", "PLACEHOLDER: Incorrect answer"), "0/2"),
            partly(annotate("My comment", "PLACEHOLDER: Partially correct answer"), "1/2"),
            right(annotate("My comment", "PLACEHOLDER: Correct answer"), "2/2"),
        ),
    ),
    # Several questions in one problem
    Case(
        "MP-01",
        "checkboxes and a number",
        (
            partly(answer_all(choose("Whale", "Human"), type_("5")), "1/2"),
            right(answer_all(choose("Whale", "Human"), type_("9.8")), "2/2"),
        ),
    ),
    Case(
        "MP-02",
        "dropdown, text and single select",
        (
            partly(answer_all(pick("Paris"), type_("Hola"), choose("Yes")), "2/3"),
            right(answer_all(pick("Paris"), type_("bonjour"), choose("Yes")), "3/3"),
        ),
    ),
    Case(
        "MP-03",
        "reading passage with two questions",
        (
            partly(answer_all(choose("Mars", "Venus"), choose_one("Nine")), "1/2"),
            right(answer_all(choose("Mars", "Venus"), choose_one("Eight")), "2/2"),
        ),
    ),
]

MARKDOWN_CASES = [
    Case("SS-11", "single select", (wrong(choose("Green")), right(choose("Blue")))),
    Case("SS-12", "single select with explanation", (wrong(choose("Java")), right(choose("Python")))),
    Case("MS-11", "multi-select", (wrong(choose("Helium")), right(choose("Helium", "Neon")))),
    Case(
        "MS-12",
        "multi-select with explanation",
        (wrong(choose("Ham")), right(choose("Bacon", "Lettuce", "Tomato"))),
    ),
    Case("DD-11", "dropdown", (wrong(pick("Sun")), right(pick("Clouds")))),
    Case("DD-12", "dropdown with explanation", (wrong(pick("Green")), right(pick("Red")))),
    Case("NI-11", "number", (wrong(type_("11")), right(type_("12")))),
    Case("NI-12", "number with percentage tolerance", (wrong(type_("300")), right(type_("349")))),
    Case("TI-11", "text with alternatives", (wrong(type_("Lyon")), right(type_("Paris")), right(type_("PARIS")))),
    Case("TI-12", "text with explanation", (wrong(type_("Left")), right(type_("down")))),
]

# Problems that run the author's Python, so the stack needs a code sandbox.
PYTHON_CASES = [
    Case("NI-09", "calculated answer", (wrong(type_("4")), right(type_("5")))),
    Case(
        "CP-01",
        "two numbers with a given sum",
        (wrong(type_("1", "2"), "0/2"), right(type_("5", "15"), "2/2")),
    ),
    Case("CP-02", "score set by the grader", (right(type_("50"), "0.5/1"), right(type_("100")))),
    Case(
        "CP-04",
        "feedback per input",
        (
            partly(type_("red", "pink", "green"), "2/3", message='Expected "blue"'),
            right(type_("red", "blue", "green"), "3/3"),
        ),
    ),
    Case("CP-05", "palindrome", (wrong(type_("hello")), right(type_("Madam, I'm Adam")))),
    Case("ME-03", "formula from a script", (wrong(type_("R_1+R_2")), right(type_("R_1*R_2/(R_1+R_2)")))),
    Case(
        "AH-01",
        "adaptive hint, number",
        (wrong(type_("10"), message="If the ball costs 10 cents"), right(type_("5"))),
    ),
    Case(
        "AH-02",
        "adaptive hint, text",
        (
            wrong(type_("Los Angeles"), message="Los Angeles is the largest city in California"),
            wrong(type_("San Francisco"), message="San Francisco is a major cultural center"),
            right(type_("Sacramento")),
        ),
    ),
    Case(
        "AH-03",
        "adaptive hint, symbols",
        (
            wrong(type_("S"), message='"S" stands for Sulfur.'),
            wrong(type_("na"), message="Close! Chemical symbols must have the first letter capitalized"),
            right(type_("Na")),
        ),
    ),
    Case(
        "CE-01",
        "chemical equation",
        (wrong(type_("H2SO4 -> H^+")), right(type_("H2SO4 -> H^+ + HSO4^-"))),
    ),
]


# Custom JavaScript problems, whose interface is an HTML file uploaded to the course.
JAVASCRIPT_CASES = [
    Case(
        "JS-01",
        "custom JavaScript, dropdown",
        (
            wrong(in_iframe(lambda frame: frame.get_by_label("Choice").select_option("Wrong Option 1"))),
            right(in_iframe(lambda frame: frame.get_by_label("Choice").select_option("Correct Option"))),
        ),
    ),
    Case(
        "JS-02",
        "custom JavaScript, buttons",
        (
            wrong(in_iframe(lambda frame: frame.get_by_role("button", name="Red").click())),
            right(in_iframe(lambda frame: frame.get_by_role("button", name="Green").click())),
        ),
    ),
    Case(
        "JS-03",
        "custom JavaScript, slider",
        (
            wrong(in_iframe(lambda frame: frame.get_by_label("Value").fill("10"))),
            right(in_iframe(lambda frame: frame.get_by_label("Value").fill("50"))),
        ),
    ),
]


def params(cases: list[Case]) -> list:
    return [pytest.param(case, id=f"{case.id}-{case.title.replace(' ', '-').replace(',', '')}") for case in cases]
