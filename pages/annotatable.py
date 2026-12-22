"""
The Annotatable block's own markup (xblocks-core ``src/xblock_annotatable/templates/annotatable.html``).

Used for the Studio preview and the LMS learner view, which render the same ``student_view``
inside different iframes. The learner's language must be English (see ``set_language``).

Keep it in sync with the block's template when its markup changes.
"""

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
