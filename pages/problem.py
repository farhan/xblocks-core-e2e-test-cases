"""
The Problem block as a learner sees it (xblocks-core ``src/xblock_problem/capa/templates/problem.html`` and the
input templates next to it).
"""

import re

from playwright.sync_api import Locator, Page, expect

RESULTS = {"correct": "Correct", "incorrect": "Incorrect", "partial": "Partially correct"}


class Problem:
    def __init__(self, page: Page, block: Locator):
        self.page = page
        self.block = block
        self.heading: Locator = block.get_by_role("heading", level=3).first
        self.progress: Locator = block.locator(".problem-progress")
        self.submit_button: Locator = block.get_by_role("button", name="Submit", exact=True)
        self.save_button: Locator = block.get_by_role("button", name="Save your answer")
        self.reset_button: Locator = block.get_by_role("button", name="Reset your answer")
        self.show_answer_button: Locator = block.get_by_role("button", name="Show answer")
        # "Hint" sits with the other actions; "Next Hint" is inside the hint notification.
        self.hint_button: Locator = block.get_by_role("button", name="Hint", exact=True)
        self.hints: Locator = block.locator(".notification-hint .notification-message li")
        self.result: Locator = block.locator(".notification-submit .notification-message")
        self.alert: Locator = block.locator(".notification-gentle-alert .notification-message")
        self.saved: Locator = block.locator(".notification-save .notification-message")
        self.attempts: Locator = block.locator(".submission-feedback")
        self.text_inputs: Locator = block.locator("input[type='text']:visible")
        self.dropdowns: Locator = block.get_by_role("combobox")
        self.messages: Locator = block.locator(".problem .message")
        self.choices: Locator = block.locator(".choicegroup .field label")

    @classmethod
    def in_unit(cls, page: Page, content, usage_key: str) -> "Problem":
        return cls(page, content.locator(f'.xblock[data-usage-id="{usage_key}"]'))

    # Answering

    def choice(self, text: str) -> Locator:
        """A radio button or checkbox, by its label."""
        # The label of a graded choice also holds its status, so match only how it starts.
        return self.block.locator(".choicegroup").get_by_label(re.compile(rf"^\s*{re.escape(text)}(?!\w)"))

    def choose(self, *texts: str) -> "Problem":
        """Select exactly these choices (one for a radio group)."""
        checked = self.block.locator(".choicegroup input[type='checkbox']:checked")
        while checked.count():
            checked.first.uncheck()
        for text in texts:
            self.choice(text).check()
        return self

    def pick(self, option: str, index: int = 0) -> "Problem":
        self.dropdowns.nth(index).select_option(label=option)
        return self

    def type(self, *values: str) -> "Problem":
        """Fill the text inputs, in order."""
        for index, value in enumerate(values):
            self.text_inputs.nth(index).fill(value)
        return self

    # Buttons

    def _click(self, button: Locator, handler: str) -> dict:
        with self.page.expect_response(lambda r: r.url.split("?")[0].endswith(f"/{handler}")) as done:
            button.click()
        assert done.value.ok, f"{handler} failed: HTTP {done.value.status}"
        return done.value.json()

    def submit(self) -> dict:
        return self._click(self.submit_button, "problem_check")

    def save(self) -> dict:
        return self._click(self.save_button, "problem_save")

    def reset(self) -> dict:
        return self._click(self.reset_button, "problem_reset")

    def show_answer(self) -> dict:
        return self._click(self.show_answer_button, "problem_show")

    def next_hint(self) -> dict:
        return self._click(self.hint_button, "hint_button")

    # Checks

    def expect_result(self, result: str, score: str | None = None) -> None:
        """``result`` is a key of ``RESULTS``; ``score`` is "earned/possible", e.g. "1/1"."""
        expect(self.result).to_contain_text(re.compile(rf"^\s*{RESULTS[result]}"))
        if score is not None:
            self.expect_score(score)

    def expect_score(self, score: str) -> None:
        """The score under the title. After a reload it is all that shows; the result message is not repeated."""
        expect(self.progress).to_contain_text(_score_pattern(score))


def _score_pattern(score: str) -> re.Pattern:
    """Match a score however the block prints whole numbers ("1/1" or "1.0/1.0")."""
    parts = [re.escape(part) if "." in part else rf"{re.escape(part)}(?:\.0+)?" for part in score.split("/")]
    return re.compile(rf"(?<![\d.]){parts[0]}/{parts[1]} point")
