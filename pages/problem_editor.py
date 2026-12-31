"""
The Problem editor of the authoring MFE (frontend-app-authoring ``src/editors/containers/ProblemEditor``).

A new Problem first asks for a type, then opens the visual editor, which can switch to a raw OLX or
Markdown editor. Most settings cards show a summary and open on click.
"""

import re

from playwright.sync_api import Locator, Page, expect

from pages.mfe_editor import MfeEditor

TYPES = ("Single select", "Multi-select", "Dropdown", "Numerical input", "Text input")


def select_problem_type(page: Page, name: str = "Single select") -> "ProblemEditor":
    """In the "Select problem type" step, pick a common (``TYPES``) or advanced type and open its editor."""
    dialog = page.get_by_role("dialog", name="Editor Dialog")
    expect(dialog.get_by_text("Select problem type")).to_be_visible()
    if name in TYPES:
        dialog.get_by_role("button", name=name, exact=True).click()
    else:
        dialog.get_by_role("button", name="Advanced problem types").click()
        dialog.get_by_role("radio", name=name).check()
    dialog.get_by_role("button", name="Select", exact=True).click()
    return ProblemEditor(page)


class ProblemEditor(MfeEditor):
    def __init__(self, page: Page):
        super().__init__(page)
        # The answer rows have no role or name of their own.
        self.answers: Locator = self.dialog.locator(".answer-option")
        self.raw: Locator = self.dialog.locator(".cm-content")

    # Visual editor

    def set_question(self, text: str) -> "ProblemEditor":
        self._fill_rich(self.dialog.locator("iframe.tox-edit-area__iframe").nth(0), text)
        return self

    def set_explanation(self, text: str) -> "ProblemEditor":
        self._fill_rich(self.dialog.locator("iframe.tox-edit-area__iframe").nth(1), text)
        return self

    def _fill_rich(self, iframe: Locator, text: str) -> None:
        body = iframe.content_frame.locator("body")
        expect(body).to_have_attribute("contenteditable", "true")
        body.fill(text)

    def set_answers(self, answers: dict[str, bool], feedback: dict[str, str] | None = None) -> "ProblemEditor":
        """Set the answers (``{text: is correct}``) and optional feedback per answer."""
        while self.answers.count() < len(answers):
            count = self.answers.count()
            self.dialog.get_by_role("button", name="Add answer").click()
            expect(self.answers).to_have_count(count + 1)
        while self.answers.count() > len(answers):
            count = self.answers.count()
            self.answers.last.get_by_role("button", name="Delete answer").click()
            expect(self.answers).to_have_count(count - 1)
        for row, (text, correct) in zip(self.answers.all(), answers.items(), strict=True):
            # Single and multi-select answers are rich text; the other types use a plain textarea.
            if row.locator("iframe").count():
                self._fill_rich(row.locator("iframe").first, text)
            else:
                row.locator("textarea").first.fill(text)
            checker = row.locator("input[type='radio'], input[type='checkbox']")
            if checker.count() and checker.is_enabled():
                if correct:
                    checker.check()
                elif checker.get_attribute("type") == "checkbox":
                    checker.uncheck()
        # After the correct answers: marking one correct closes the other answers' feedback and drops its text.
        for row, text in zip(self.answers.all(), answers, strict=True):
            if feedback and text in feedback:
                self.set_feedback(row, feedback[text])
        return self

    def set_feedback(self, row: Locator, text: str) -> None:
        """Open an answer's feedback and fill the box for when the answer is selected."""
        # That box is the first to open; multi-select has a second one, for when the answer isn't selected.
        box = row.locator("iframe").nth(row.locator("iframe").count())
        row.get_by_role("button", name="Toggle feedback").click()
        self._fill_rich(box, text)

    # Settings

    @property
    def hints(self) -> Locator:
        """The rich text box (a TinyMCE iframe) of each hint."""
        return self._card("Hints").locator("iframe")

    def _card(self, title: str) -> Locator:
        return self.dialog.locator(".settingsOption").filter(
            has=self.page.locator(".settingsCardTitleSection", has_text=re.compile(rf"^{re.escape(title)}$"))
        )

    def _open_card(self, title: str) -> Locator:
        card = self._card(title)
        if not card.count():
            self.dialog.get_by_role("button", name="Show advanced settings").click()
        card.locator(".collapsible-trigger").first.click()
        return card

    def set_scoring(self, attempts: int | None = None, points: str | None = None, method: str | None = None):
        card = self._open_card("Scoring")
        numbers = card.get_by_role("spinbutton")
        if method:
            card.locator("select").select_option(label=method)
        if points:
            numbers.nth(0).fill(points)
        if attempts:
            card.get_by_role("checkbox").uncheck()
            numbers.nth(1).fill(str(attempts))
            numbers.nth(1).blur()
        return self

    def set_show_answer(self, when: str) -> "ProblemEditor":
        self._open_card("Show answer").locator("select").select_option(label=when)
        return self

    def set_reset_button(self, shown: bool) -> "ProblemEditor":
        self._open_card("Show reset option").get_by_role("button", name=str(shown), exact=True).click()
        return self

    def set_time_between_attempts(self, seconds: int) -> "ProblemEditor":
        self._open_card("Time between attempts").get_by_role("spinbutton").fill(str(seconds))
        return self

    def set_tolerance(self, kind: str, value: str) -> "ProblemEditor":
        card = self._open_card("Tolerance")
        card.locator("select").select_option(label=kind)
        card.get_by_role("spinbutton").fill(value)
        return self

    def add_hints(self, *hints: str) -> "ProblemEditor":
        for index, hint in enumerate(hints):
            self._card("Hints").get_by_role("button", name="Add hint").click()
            expect(self.hints).to_have_count(index + 1)
            self._fill_rich(self.hints.last, hint)
        return self

    # Raw editors

    def switch_to(self, kind: str) -> "ProblemEditor":
        """Switch to the "advanced" (OLX) or "markdown" editor, confirming the conversion."""
        name = f"Switch to {kind} editor"
        if not self.dialog.get_by_role("button", name=name).count():
            self.dialog.get_by_role("button", name="Show advanced settings").click()
        self.dialog.get_by_role("button", name=name).click()
        self.page.get_by_role("dialog", name=re.compile("^Convert to")).get_by_role("button", name=name).click()
        expect(self.raw).to_be_visible()
        return self

    def set_raw(self, text: str) -> "ProblemEditor":
        """Replace the whole raw OLX or Markdown."""
        # CodeMirror renders only the visible lines and auto-indents typed text; fill() replaces it all as one edit.
        self.raw.fill(text)
        return self
