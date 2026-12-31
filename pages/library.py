"""
Page object for a v2 content library in the authoring MFE (``/authoring/library/<library key>``).

Components open in a sidebar (``/library/<library key>/<block key>``) with "Edit component"
and "Publish Changes" buttons. Video editing uses the same ``VideoEditor`` as course units.
"""

import re

from playwright.sync_api import Locator, Page, expect

from config import Settings
from pages.annotatable import AnnotatableEditor
from pages.video_editor import VideoEditor


def _wait_until_loaded(element: Locator) -> None:
    """
    Wait for the ``load`` event of the element's window.

    Library editors run in an embed that attaches the block's script on that event; a click on Save before it
    does nothing.
    """
    element.evaluate(
        """() => new Promise((resolve) => {
            if (document.readyState === 'complete') { setTimeout(resolve); }
            else { window.addEventListener('load', () => setTimeout(resolve)); }
        })"""
    )


class LibraryPage:
    def __init__(self, page: Page, settings: Settings, library: str):
        self.page = page
        self.settings = settings
        self.library = library
        self.url = f"{settings.authoring_mfe_url}/library/{library}"

    def goto(self) -> "LibraryPage":
        self.page.goto(self.url)
        expect(self.page.get_by_role("button", name="New", exact=True)).to_be_visible()
        return self

    def card(self, display_name: str) -> Locator:
        """A component's card in the library's content grid."""
        return self.page.locator(".library-item-card").filter(has_text=display_name)

    def add_video(self) -> VideoEditor:
        """Open "New" → "Video". The block is created only when the editor is saved (see ``save_new``)."""
        self.page.get_by_role("button", name="New", exact=True).click()
        self.page.get_by_role("button", name="Video", exact=True).click()
        return VideoEditor(self.page)

    def save_new(self, editor: VideoEditor) -> str:
        """Save a Video opened with ``add_video`` and return the new block's key."""
        with self.page.expect_response(
            lambda r: r.request.method == "POST" and r.url.endswith(f"/api/libraries/v2/{self.library}/blocks/")
        ) as created:
            editor.save()
        assert created.value.ok, f"Creating the library Video failed: HTTP {created.value.status}"
        return created.value.json()["id"]

    def open_component(self, block: str) -> "LibraryPage":
        """Open a component's sidebar by URL."""
        self.page.goto(f"{self.url}/{block}")
        expect(self.page.get_by_role("button", name="Edit component")).to_be_visible()
        return self

    def edit(self, block: str) -> VideoEditor:
        self.open_component(block)
        self.page.get_by_role("button", name="Edit component").click()
        return VideoEditor(self.page)

    def click_edit(self, block: str) -> Page:
        """Open the editor of any component and return the page, for the block's own editor page object."""
        self.open_component(block)
        self.page.get_by_role("button", name="Edit component").click()
        return self.page

    def edit_settings(self, block: str) -> "LibrarySettingsEditor":
        """Open the legacy settings form (``StudioEditableXBlockMixin``) of a component, e.g. Word Cloud or LTI."""
        self.click_edit(block)
        return LibrarySettingsEditor(self.page)

    def preview(self, block: str) -> Locator:
        """Open a component's sidebar and return its rendered preview."""
        self.open_component(block)
        return self.page.frame_locator('iframe[src*="/embed/student_view"]').first.locator("body")

    def edit_annotatable(self, block: str) -> AnnotatableEditor:
        """Open the Annotatable editor (the ``studio_view`` embed) of a library component."""
        editor = self._open_annotatable_editor(block)
        try:
            expect(editor.save_link).to_be_visible(timeout=15_000)
        except AssertionError:
            # Tutor dev now and then leaves the editor iframe blank (a slow dev bundle); one reload
            # recovers it. A second failure is a real failure.
            editor = self._open_annotatable_editor(block)
            expect(editor.save_link).to_be_visible()
        _wait_until_loaded(editor.save_link)
        return editor

    def _open_annotatable_editor(self, block: str) -> AnnotatableEditor:
        self.page.goto("about:blank")
        self.open_component(block)
        self.page.get_by_role("button", name="Edit component").click()
        return AnnotatableEditor(
            self.page, self.page.frame_locator('iframe[src*="/embed/studio_view"]'), is_library=True
        )

    def publish(self, block: str) -> None:
        """Publish one component's draft from its sidebar ("Publish Changes" → "Publish")."""
        self.open_component(block)
        self.page.get_by_role("button", name=re.compile(r"^Publish Changes")).click()
        with self.page.expect_response(lambda r: r.request.method == "POST" and "/publish" in r.url) as done:
            self.page.get_by_role("button", name="Publish", exact=True).click()
        assert done.value.ok, f"Publishing {block} failed: HTTP {done.value.status}"


class LibrarySettingsEditor:
    """The legacy settings form of a library component, shown in the ``studio_view`` embed."""

    def __init__(self, page: Page):
        self.page = page
        self.frame = page.frame_locator('iframe[src*="/embed/studio_view"]')
        self.save_link: Locator = self.frame.get_by_role("link", name="Save", exact=True)
        expect(self.save_link).to_be_visible()
        _wait_until_loaded(self.save_link)

    def fill(self, label: str, value: str) -> "LibrarySettingsEditor":
        self.frame.get_by_label(label, exact=True).fill(value)
        return self

    def value(self, label: str) -> str:
        return self.frame.get_by_label(label, exact=True).input_value()

    def save(self) -> None:
        with self.page.expect_response(
            lambda r: r.request.method == "POST" and "submit_studio_edits" in r.url
        ) as saved:
            self.save_link.click()
        assert saved.value.ok, f"Saving settings failed: HTTP {saved.value.status}"
