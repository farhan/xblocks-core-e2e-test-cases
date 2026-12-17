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
        # Blocks are visible before their JS has run; clicking then does nothing. The LMS
        # runtime adds "xblock-initialized" to each block once its JS init has run.
        expect(self.content.locator(".xblock").first).to_be_attached()
        expect(self.content.locator(".xblock:not(.xblock-initialized)")).to_have_count(0)
        return self
