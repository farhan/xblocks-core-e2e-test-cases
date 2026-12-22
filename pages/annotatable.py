"""
The Annotatable block's own markup (xblocks-core ``src/xblock_annotatable/templates/annotatable.html``).

Used for the Studio preview and the LMS learner view, which render the same ``student_view``
inside different iframes. The learner's language must be English (see ``set_language``).

Keep it in sync with the block's template when its markup changes.
"""

from collections.abc import Callable

from playwright.sync_api import FrameLocator, Locator, Page, expect

# Anything that can locate elements: the page itself, an iframe, or one block on a page.
Scope = Page | FrameLocator | Locator


class Annotatable:
    """A rendered Annotatable block inside ``content``."""

    def __init__(self, content: Scope):
        # The block's markup has no roles or labels on its wrapper and spans, so these use its CSS classes.
        self.wrapper: Locator = content.locator(".annotatable-wrapper")
        self.title: Locator = self.wrapper.get_by_role("heading", level=3)
        self.instructions: Locator = self.wrapper.locator(".annotatable-instructions")
        self.spans: Locator = self.wrapper.locator(".annotatable-span")
        self.toggle_instructions: Locator = self.wrapper.locator(".annotatable-toggle-instructions")
        self.toggle_annotations: Locator = self.wrapper.locator(".annotatable-toggle-annotations")
        self.tooltip: Locator = self.wrapper.locator(".ui-tooltip-annotatable:visible")

    def span(self, text: str) -> Locator:
        """The highlighted word with this text."""
        return self.spans.filter(has_text=text)

    def open_tip(self, text: str) -> Locator:
        """Hover an annotated word and return the visible tooltip.

        The tip shows on "click mouseenter" and hides on "click mouseleave", so a Playwright click (which moves
        the mouse in, then clicks) shows it and hides it again. Hovering is what a reader does first.
        """
        self.span(text).hover()
        expect(self.tooltip).to_be_visible()
        return self.tooltip


class AnnotatableEditor:
    """
    The block's editor: an XML box, a Settings tab with Display Name, and Save / Cancel.

    In a course unit it is Studio's legacy modal (``iframe[src*="/action/edit"]``), which also has the
    "Edit Title" button. In a v2 library it is the ``studio_view`` embed. ``frame`` is the editor's iframe,
    and ``is_library`` selects the plain textarea (the library page has no CodeMirror) instead of CodeMirror.
    """

    def __init__(
        self,
        page: Page,
        frame: FrameLocator,
        is_library: bool = False,
        on_saved: Callable[[], None] | None = None,
        iframe: Locator | None = None,
    ):
        self.page = page
        self.frame = frame
        self.is_library = is_library
        # What to do once the editor has saved (course: reload the preview), and the iframe that closes then.
        self.on_saved = on_saved
        self.iframe = iframe
        self.editor_tab: Locator = frame.get_by_role("link", name="Editor", exact=True)
        self.settings_tab: Locator = frame.get_by_role("link", name="Settings", exact=True)
        self.display_name: Locator = frame.get_by_label("Display Name", exact=True)
        # The button's accessible name is its screen-reader text; the visible tooltip says "Clear".
        self.clear: Locator = frame.get_by_role("button", name="Clear Value")
        self.edit_title: Locator = frame.get_by_role("button", name="Edit Title")
        self.save_link: Locator = frame.get_by_role("link", name="Save", exact=True)
        self.cancel_link: Locator = frame.get_by_role("link", name="Cancel", exact=True)
        # CodeMirror hides its textarea, so the course editor is reached through the CodeMirror object.
        self._code_mirror: Locator = frame.locator(".CodeMirror")
        self._textarea: Locator = frame.locator("textarea.edit-box")

    def xml(self) -> str:
        if self.is_library:
            return self._textarea.input_value()
        expect(self._code_mirror).to_be_attached()
        return self._code_mirror.evaluate("e => e.CodeMirror.getValue()")

    def set_xml(self, xml: str) -> "AnnotatableEditor":
        # The Editor tab is the default one, so don't click it: older builds have no tabs at all.
        if self.is_library:
            self._textarea.fill(xml)
        else:
            expect(self._code_mirror).to_be_attached()
            self._code_mirror.evaluate("(e, v) => e.CodeMirror.setValue(v)", xml)
        return self

    def open_editor_tab(self) -> "AnnotatableEditor":
        self.editor_tab.click()
        return self

    def open_settings_tab(self) -> "AnnotatableEditor":
        self.settings_tab.click()
        expect(self.display_name).to_be_visible()
        return self

    def rename(self, name: str) -> "AnnotatableEditor":
        self.open_settings_tab()
        self.display_name.fill(name)
        return self

    def save_request(self):
        """Click Save and return the ``submit_studio_edits`` response (the library URL ends with a slash)."""
        with self.page.expect_response(
            lambda r: r.request.method == "POST" and "submit_studio_edits" in r.url
        ) as saved:
            self.save_link.click()
        assert saved.value.ok, f"Saving the Annotatable failed: HTTP {saved.value.status}"
        return saved.value

    def save(self) -> None:
        """Save, and wait for the editor to close (course) or the page to settle."""
        self.save_request()
        if self.iframe is not None:
            expect(self.iframe).to_have_count(0)
        if self.on_saved:
            self.on_saved()

    def cancel(self) -> None:
        self.cancel_link.click()
        if self.iframe is not None:
            expect(self.iframe).to_have_count(0)
