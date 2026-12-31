"""
The authoring MFE's React editor modal ("Editor Dialog"), shared by the Text, Problem and Video blocks.

The same modal edits a block in a course unit and in a v2 content library.
"""

import re

from playwright.sync_api import FrameLocator, Locator, Page, expect

SAVE = "Save changes and return to learning context"
CANCEL = "Discard changes and return to learning context"


class MfeEditor:
    def __init__(self, page: Page):
        self.page = page
        self.dialog: Locator = page.get_by_role("dialog", name="Editor Dialog")
        self.save_button: Locator = self.dialog.get_by_role("button", name=SAVE)
        self.cancel_button: Locator = self.dialog.get_by_role("button", name=CANCEL)
        self.title: Locator = self.dialog.get_by_role("heading", level=2)
        expect(self.save_button).to_be_visible()

    def set_display_name(self, name: str):
        self.dialog.get_by_role("button", name="Edit Title").click()
        self.dialog.get_by_placeholder("Title").fill(name)
        # The title's confirm icon is named "Save"; the footer's Save button has a longer name.
        self.dialog.get_by_role("button", name="Save", exact=True).click()
        expect(self.title).to_contain_text(name)
        return self

    def save(self) -> None:
        with self.page.expect_response(
            lambda r: r.request.method == "POST" and re.search(r"/xblock/(v2/xblocks/[^/]+/fields/|[^/]+$)", r.url)
        ) as saved:
            self.save_button.click()
        assert saved.value.ok, f"Saving the block failed: HTTP {saved.value.status}"
        expect(self.dialog).to_be_hidden()

    def cancel(self, discard: bool = True) -> None:
        """Click Cancel; with unsaved changes, confirm "Discard Changes and Exit"."""
        self.cancel_button.click()
        discard_button = self.page.get_by_role("button", name="Discard Changes and Exit")
        if discard:
            # Either the editor closes at once, or it asks about the unsaved changes first.
            expect(discard_button.or_(self.dialog).first).to_be_visible()
            if discard_button.is_visible():
                discard_button.click()
        expect(self.dialog).to_be_hidden()

    def _rich_text(self, index: int = 0) -> FrameLocator:
        """The ``index``-th TinyMCE editing area of the modal."""
        return self.dialog.locator("iframe.tox-edit-area__iframe").nth(index).content_frame


class HtmlEditor(MfeEditor):
    """The Text editor."""

    def set_text(self, text: str) -> "HtmlEditor":
        body = self._rich_text().locator("body")
        expect(body).to_have_attribute("contenteditable", "true")
        body.fill(text)
        return self
