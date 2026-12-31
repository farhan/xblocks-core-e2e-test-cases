"""
Page object for a unit in the Learning MFE.

The unit's blocks render inside the LMS iframe ``#unit-iframe``.
"""

from playwright.sync_api import FrameLocator, Page, expect

from config import Settings


class LearnerUnitPage:
    def __init__(self, page: Page, settings: Settings):
        self.page = page
        self.settings = settings
        self.content: FrameLocator = page.frame_locator("#unit-iframe")

    def goto(self, unit_key: str) -> "LearnerUnitPage":
        # jump_to redirects to the unit's Learning MFE URL.
        self.page.goto(f"{self.settings.lms_url}/courses/{self.settings.course_key}/jump_to/{unit_key}")
        try:
            self._wait_for_blocks(timeout=20_000)
        except AssertionError:
            # Tutor dev now and then leaves the unit iframe's block JS uninitialized (slow dev
            # bundles); one reload recovers it. A second failure is a real failure.
            self.page.reload()
            self._wait_for_blocks()
        return self

    def _wait_for_blocks(self, timeout: float | None = None) -> None:
        # Blocks are visible before their JS has run; clicking then does nothing. The LMS
        # runtime adds "xblock-initialized" to each block once its JS init has run.
        expect(self.content.locator(".xblock").first).to_be_attached(timeout=timeout)
        expect(self.content.locator(".xblock:not(.xblock-initialized)")).to_have_count(0, timeout=timeout)


class LearnerBlockPage:
    """One block on the bare LMS page that the Learning MFE embeds (``/xblock/<usage key>``)."""

    def __init__(self, page: Page, settings: Settings):
        self.page = page
        self.settings = settings

    def goto(self, usage_key: str) -> "LearnerBlockPage":
        self.page.goto(f"{self.settings.lms_url}/xblock/{usage_key}")
        self.block = self.page.locator(f'.xblock[data-usage-id="{usage_key}"]')
        expect(self.block).to_be_attached()
        expect(self.page.locator(".xblock:not(.xblock-initialized)")).to_have_count(0)
        return self
