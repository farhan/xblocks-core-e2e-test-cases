"""
Page objects for the Studio (authoring MFE) unit page and the legacy XBlock editor.

The unit page renders components inside a Studio iframe (``xblock-iframe``),
and the legacy editor opens a second iframe (``/xblock/<id>/action/edit``).
"""

import re
from urllib.parse import unquote

from playwright.sync_api import FrameLocator, Locator, Page, Response, expect

from config import Settings
from pages.annotatable import AnnotatableEditor
from pages.video_editor import VideoEditor


def _creates_block(response: Response) -> bool:
    return response.request.method == "POST" and response.url.endswith("/xblock/")


class StudioUnitPage:
    def __init__(self, page: Page, settings: Settings):
        self.page = page
        self.settings = settings
        self.preview: FrameLocator = page.frame_locator('iframe[name="xblock-iframe"]')

    def goto(self, unit_key: str) -> "StudioUnitPage":
        self.page.goto(f"{self.settings.authoring_mfe_url}/course/{self.settings.course_key}/container/{unit_key}")
        expect(self.page.get_by_role("button", name="Add Component: Advanced")).to_be_visible()
        return self

    def add_advanced_component(self, name: str) -> str:
        """Add a component from the "Advanced" list and return its usage key."""
        self.page.get_by_role("button", name="Add Component: Advanced").click()
        dialog = self.page.get_by_role("dialog", name="Add advanced component")
        dialog.get_by_role("radio", name=name).check()
        with self.page.expect_response(lambda r: r.request.method == "POST" and r.url.endswith("/xblock/")) as created:
            dialog.get_by_role("button", name="Select").click()
        expect(dialog).to_be_hidden()
        usage_key = created.value.json()["locator"]
        self.reload_preview(usage_key)
        return usage_key

    def add_video(self) -> tuple[str, VideoEditor]:
        """Add a Video ("Add Component: Video"); return its usage key and the editor that opens."""
        with self.page.expect_response(lambda r: r.request.method == "POST" and r.url.endswith("/xblock/")) as created:
            self.page.get_by_role("button", name="Add Component: Video").click()
        assert created.value.ok, f"Adding a Video failed: HTTP {created.value.status}"
        return created.value.json()["locator"], VideoEditor(self.page)

    def add_from_library(self, library_title: str, component_name: str) -> str:
        """Add a published library component with the "Library Content" picker; return its usage key."""
        self.page.get_by_role("button", name="Add Component: Library Content").click()
        picker = self.page.get_by_role("dialog", name="Select component")
        search = picker.get_by_role("searchbox", name="search")
        search.fill(library_title)
        search.press("Enter")
        # The library radios are visually hidden behind cards; click the library's title.
        picker.get_by_text(library_title, exact=True).click()
        expect(picker.get_by_role("heading", name=library_title)).to_be_visible()
        card = picker.locator(".pgn__card").filter(has_text=component_name)
        with self.page.expect_response(lambda r: r.request.method == "POST" and r.url.endswith("/xblock/")) as added:
            card.get_by_role("button", name="Add").click()
        assert added.value.ok, f"Adding {component_name} from the library failed: HTTP {added.value.status}"
        expect(picker).to_be_hidden()
        usage_key = added.value.json()["locator"]
        self.reload_preview(usage_key)
        return usage_key

    def rename_library_copy(self, usage_key: str, name: str) -> None:
        """Override the display name of a library-linked component in the course (title edit in place)."""
        wrapper = self.preview.locator(f'.studio-xblock-wrapper[data-locator="{usage_key}"]')
        # Library-linked components have no Edit button; their title edit button has no accessible name.
        wrapper.locator("button.title-edit-button").click()
        # The input has no name, and the block's own preview can have text boxes too.
        field = wrapper.locator("input.xblock-inline-title-editor")
        field.fill(name)
        with self.page.expect_response(
            lambda r: r.request.method == "POST" and unquote(r.url).endswith(f"/xblock/{usage_key}")
        ) as saved:
            field.press("Enter")
        assert saved.value.ok, f"Renaming {usage_key} failed: HTTP {saved.value.status}"
        self.reload_preview(usage_key)

    def edit_annotatable(self, usage_key: str) -> "AnnotatableEditor":
        """Open the Annotatable editor of a block in the preview."""
        editor = self.edit(usage_key)
        return AnnotatableEditor(
            self.page,
            self.page.frame_locator(editor.IFRAME),
            on_saved=lambda: self.reload_preview(usage_key),
            iframe=self.page.locator(editor.IFRAME),
        )

    def edit_video(self, usage_key: str) -> VideoEditor:
        """Open the Video editor of a block in the preview."""
        self.click_edit(usage_key)
        return VideoEditor(self.page)

    def block(self, usage_key: str) -> Locator:
        """The rendered view of one block in the preview."""
        return self.preview.locator(f'.xblock[data-usage-id="{usage_key}"]')

    def add_component(self, label: str, template: str | None = None) -> str:
        """
        Click an "Add Component" button by its label ("Text", "Problem", ...) and return the new usage key.
        ``template`` is the choice to make when the button offers several (Text: "Text", "Raw HTML", ...).
        """
        # The button's name starts with its icon ("problem Add Component: Problem"); anchor the end, because
        # "Problem" is also the start of "Problem Bank".
        button = self.page.get_by_role("button", name=re.compile(rf"Add Component:\s*{re.escape(label)}$"))
        if template:
            button.click()
            dialog = self.page.get_by_role("dialog", name=re.compile("^Add .* component$"))
            dialog.get_by_role("radio", name=template, exact=True).check()
            button = dialog.get_by_role("button", name="Select", exact=True)
        with self.page.expect_response(_creates_block) as created:
            button.click()
        assert created.value.ok, f"Adding {label} failed: HTTP {created.value.status}"
        return created.value.json()["locator"]

    # Component actions ("..." menu)

    def _action(self, usage_key: str, name: str) -> None:
        wrapper = self.preview.locator(f'.studio-xblock-wrapper[data-locator="{usage_key}"]')
        wrapper.get_by_role("button", name="Actions", exact=True).click()
        wrapper.get_by_role("button", name=name, exact=True).click()

    def duplicate(self, usage_key: str) -> str:
        """Duplicate a component and return the copy's usage key."""
        with self.page.expect_response(_creates_block) as created:
            self._action(usage_key, "Duplicate")
        assert created.value.ok, f"Duplicating {usage_key} failed: HTTP {created.value.status}"
        copy = created.value.json()["locator"]
        self.reload_preview(copy)  # also closes the copy's editor, which Studio opens for some blocks
        return copy

    def delete(self, usage_key: str) -> None:
        self._action(usage_key, "Delete")
        dialog = self.page.get_by_role("dialog", name="Delete this component?")
        with self.page.expect_response(lambda r: r.request.method == "DELETE" and "/xblock/" in r.url) as deleted:
            dialog.get_by_role("button", name="Delete").click()
        assert deleted.value.ok, f"Deleting {usage_key} failed: HTTP {deleted.value.status}"
        expect(self.block(usage_key)).to_have_count(0)

    def copy(self, usage_key: str) -> None:
        """Copy a component to the user's Studio clipboard."""
        with self.page.expect_response(
            lambda r: r.request.method == "POST" and r.url.endswith("/content-staging/v1/clipboard/")
        ) as copied:
            self._action(usage_key, "Copy to Clipboard")
        assert copied.value.ok, f"Copying {usage_key} failed: HTTP {copied.value.status}"

    def paste(self) -> str:
        """Paste the clipboard into this unit and return the new component's usage key."""
        with self.page.expect_response(_creates_block) as created:
            self.page.get_by_role("button", name="Paste component").click()
        assert created.value.ok, f"Pasting failed: HTTP {created.value.status}"
        usage_key = created.value.json()["locator"]
        self.reload_preview(usage_key)
        return usage_key

    def open_link(self, name: str) -> Page:
        """Click "Preview" or "View live version" and return the tab it opens."""
        with self.page.context.expect_page() as opened:
            self.page.get_by_role("button", name=name, exact=True).click()
        return opened.value

    def reload_preview(self, usage_key: str) -> None:
        """Reload the page, so the preview shows the saved block exactly once.

        After an add or a save, Studio re-renders the block in place. That can race
        with its own preview refresh and leave two copies of the block on the page
        until the next reload (one block on the server, rendered twice).
        """
        self.page.reload()
        expect(self.page.get_by_role("button", name="Add Component: Advanced")).to_be_visible()
        expect(self.block(usage_key)).to_have_count(1)

    def click_edit(self, usage_key: str) -> None:
        # The edit button is icon-only (no accessible name), so match it by its usage key.
        self.preview.locator(f'button.edit-button[data-usage-id="{usage_key}"]').click()

    def edit(self, usage_key: str) -> "XBlockEditor":
        self.click_edit(usage_key)
        return XBlockEditor(self, usage_key)

    def publish(self) -> None:
        with self.page.expect_response(
            lambda r: r.request.method == "POST" and "make_public" in (r.request.post_data or "")
        ) as published:
            self.page.get_by_role("button", name="Publish").click()
        assert published.value.ok, f"Publish failed: HTTP {published.value.status}"


class XBlockEditor:
    """The legacy settings editor (``StudioEditableXBlockMixin.studio_view``) shown in a modal iframe."""

    IFRAME = 'iframe[src*="/action/edit"]'

    def __init__(self, unit: StudioUnitPage, usage_key: str):
        self.unit = unit
        self.usage_key = usage_key
        self.page = unit.page
        self.dialog: Locator = self.page.frame_locator(self.IFRAME).get_by_role("dialog", name=re.compile(r"^Editing:"))
        # The dialog element itself has no box, so wait on its heading.
        expect(self.dialog.get_by_role("heading", name=re.compile(r"^Editing:"))).to_be_visible()

    def fill(self, label: str, value: str) -> "XBlockEditor":
        self.dialog.get_by_label(label, exact=True).fill(value)
        return self

    def value(self, label: str) -> str:
        return self.dialog.get_by_label(label, exact=True).input_value()

    def cancel(self) -> None:
        self.dialog.get_by_role("link", name="Cancel").click()
        expect(self.page.locator(self.IFRAME)).to_have_count(0)

    def save(self) -> None:
        with self.page.expect_response(lambda r: r.url.endswith("/handler/submit_studio_edits")) as saved:
            self.dialog.get_by_role("link", name="Save").click()
        assert saved.value.ok, f"Saving settings failed: HTTP {saved.value.status}"
        expect(self.page.locator(self.IFRAME)).to_have_count(0)
        self.unit.reload_preview(self.usage_key)
