"""
The Video editor of the authoring MFE (frontend-app-authoring ``src/editors/containers/VideoEditor``).

The same React modal edits a Video in a course unit and in a v2 content library. Several
controls share names across sections ("Collapse", "Delete", "Actions dropdown", "Video URL",
"Languages"), so look them up inside ``section(...)`` or a transcript row.
"""

import re
from pathlib import Path

from playwright.sync_api import Locator, Page, expect

SAVE = "Save changes and return to learning context"
CANCEL = "Discard changes and return to learning context"


class VideoEditor:
    def __init__(self, page: Page):
        self.page = page
        self.dialog: Locator = page.get_by_role("dialog", name="Editor Dialog")
        self.save_button: Locator = self.dialog.get_by_role("button", name=SAVE)
        self.cancel_button: Locator = self.dialog.get_by_role("button", name=CANCEL)
        self.title: Locator = self.dialog.get_by_role("heading", level=2)
        self.video_id: Locator = self.dialog.get_by_role("textbox", name="Video ID")
        self.allow_video_downloads: Locator = self.dialog.get_by_role("checkbox", name="Allow video downloads")
        self.allow_transcript_downloads: Locator = self.dialog.get_by_role(
            "checkbox", name="Allow transcript downloads"
        )
        self.show_transcript_by_default: Locator = self.dialog.get_by_role(
            "checkbox", name="Show transcript in the video player by default"
        )
        self.start_time: Locator = self.dialog.get_by_role("textbox", name="Start time")
        self.stop_time: Locator = self.dialog.get_by_role("textbox", name="Stop time")
        expect(self.save_button).to_be_visible()

    # Sections

    def section(self, title: str) -> Locator:
        """One collapsible section ("Video source", "Transcripts", "Duration", "Handout", "License")."""
        return self.dialog.locator(".collapsible-card").filter(
            has=self.page.locator(".collapsible-trigger", has_text=re.compile(rf"^{re.escape(title)}"))
        )

    # Title

    def set_display_name(self, name: str) -> "VideoEditor":
        self.dialog.get_by_role("button", name="Edit Title").click()
        self.dialog.get_by_placeholder("Title").fill(name)
        # The title's confirm icon is named "Save"; the footer's Save button has a longer name.
        self.dialog.get_by_role("button", name="Save", exact=True).click()
        expect(self.title).to_contain_text(name)
        return self

    # Video source

    @property
    def video_urls(self) -> Locator:
        """The main "Video URL" field, then one per fallback video."""
        return self.section("Video source").get_by_role("textbox", name="Video URL")

    def set_video_url(self, url: str) -> "VideoEditor":
        field = self.video_urls.first
        field.fill(url)
        field.blur()  # the editor commits URL fields on blur
        return self

    def add_fallback_url(self, url: str) -> "VideoEditor":
        count = self.video_urls.count()
        self.section("Video source").get_by_role("button", name="Add a video URL").click()
        expect(self.video_urls).to_have_count(count + 1)
        field = self.video_urls.last
        field.fill(url)
        field.blur()
        return self

    def delete_fallback_url(self, url: str) -> "VideoEditor":
        # Fallback rows have a "Delete" icon button next to their field.
        row = (
            self.section("Video source")
            .locator(".pgn__form-group, .d-flex")
            .filter(has=self.page.locator(f'input[value="{url}"]'))
        )
        row.get_by_role("button", name="Delete").last.click()
        expect(self.page.locator(f'input[value="{url}"]')).to_have_count(0)
        return self

    # Transcripts

    @property
    def transcript_languages(self) -> Locator:
        """One "Languages" toggle per transcript row; its text is the language name."""
        return self.section("Transcripts").get_by_role("button", name="Languages")

    def transcript_row(self, language_name: str) -> Locator:
        return (
            self.section("Transcripts")
            .locator(".pgn__action-row")
            .filter(has=self.page.get_by_role("button", name="Languages").filter(has_text=language_name))
        )

    def _expect_transcript_request(self, method: str):
        return self.page.expect_response(
            lambda r: r.request.method == method and "studio_transcript/translation" in r.url
        )

    def upload_transcript(self, language_name: str, path: Path) -> "VideoEditor":
        """Add a transcript row, pick its language, and upload ``path`` for it."""
        rows = self.transcript_languages.count()
        self.section("Transcripts").get_by_role("button", name="Add a transcript").click()
        expect(self.transcript_languages).to_have_count(rows + 1)
        self.transcript_languages.last.click()
        # Picking the language of an empty row opens the file picker for its .srt file.
        with self.page.expect_file_chooser() as chooser:
            self.page.locator(".dropdown-menu.show").get_by_text(language_name, exact=True).click()
        with self._expect_transcript_request("POST") as uploaded:
            chooser.value.set_files(path)
        assert uploaded.value.ok, f"Uploading the {language_name} transcript failed: HTTP {uploaded.value.status}"
        expect(self.transcript_row(language_name)).to_have_count(1)
        return self

    def _transcript_action(self, language_name: str, action: str) -> Locator:
        self.transcript_row(language_name).get_by_role("button", name="Actions dropdown").click()
        return self.page.locator(".dropdown-menu.show").get_by_text(action, exact=True)

    def replace_transcript(self, language_name: str, path: Path) -> "VideoEditor":
        with self.page.expect_file_chooser() as chooser:
            self._transcript_action(language_name, "Replace").click()
        with self._expect_transcript_request("POST") as uploaded:
            chooser.value.set_files(path)
        assert uploaded.value.ok, f"Replacing the {language_name} transcript failed: HTTP {uploaded.value.status}"
        return self

    def download_transcript(self, language_name: str) -> str:
        """Return the text served by a transcript's "Download" action (a link to the transcript handler)."""
        link = self._transcript_action(language_name, "Download")
        # In a library the link's handler URL loads asynchronously; wait until it's there.
        expect(link).to_have_attribute("href", re.compile(r"studio_transcript/translation"))
        response = self.page.request.get(link.evaluate("e => e.href"))  # absolute, resolved by the browser
        assert response.ok, f"Downloading the {language_name} transcript failed: HTTP {response.status}"
        return response.text()

    def delete_transcript(self, language_name: str) -> "VideoEditor":
        self._transcript_action(language_name, "Delete").click()
        confirm = self.section("Transcripts").get_by_text("Delete this transcript?", exact=True)
        expect(confirm).to_be_visible()
        with self._expect_transcript_request("DELETE") as deleted:
            self.section("Transcripts").get_by_role("button", name="Delete", exact=True).click()
        assert deleted.value.ok, f"Deleting the {language_name} transcript failed: HTTP {deleted.value.status}"
        expect(self.transcript_row(language_name)).to_have_count(0)
        return self

    # Duration

    def set_duration(self, start: str, stop: str) -> "VideoEditor":
        """Set start and stop time, as HH:MM:SS."""
        for field, value in ((self.start_time, start), (self.stop_time, stop)):
            field.fill(value)
            field.blur()
        return self

    # Handout

    def upload_handout(self, path: Path) -> "VideoEditor":
        with self.page.expect_file_chooser() as chooser:
            self.section("Handout").get_by_role("button", name="Upload Handout").click()
        with self.page.expect_response(lambda r: r.request.method in ("POST", "PUT") and "assets" in r.url) as up:
            chooser.value.set_files(path)
        assert up.value.ok, f"Uploading the handout failed: HTTP {up.value.status}"
        expect(self.section("Handout").get_by_text(path.name)).to_be_visible()
        return self

    def delete_handout(self) -> "VideoEditor":
        self.section("Handout").get_by_role("button", name="Actions dropdown").click()
        self.page.locator(".dropdown-menu.show").get_by_text("Delete", exact=True).click()
        expect(self.section("Handout").get_by_role("button", name="Upload Handout")).to_be_visible()
        return self

    # License

    @property
    def license_type(self) -> Locator:
        # A native <select>; its floating "License Type" label isn't tied to it, so no accessible name.
        return self.section("License").locator("select")

    def license_option(self, option: str) -> Locator:
        """The checkbox of a Creative Commons option ("Attribution", "Noncommercial", ...)."""
        # The checkboxes aren't tied to their labels; find each through its own (innermost) form group.
        return (
            self.section("License")
            .locator(".pgn__form-group")
            .filter(has=self.page.get_by_text(option, exact=True))
            .last.get_by_role("checkbox")
        )

    def add_license(self, license_type: str, *options: str) -> "VideoEditor":
        """Add a license, e.g. ``add_license("Creative Commons", "Noncommercial")``."""
        self.section("License").get_by_role("button", name="Add a license for this video").click()
        self.license_type.select_option(label=license_type)
        for option in options:
            self.license_option(option).check()
        return self

    # Footer

    def save(self) -> None:
        with self.page.expect_response(
            lambda r: r.request.method == "POST" and re.search(r"/xblock/(v2/xblocks/[^/]+/fields/|[^/]+$)", r.url)
        ) as saved:
            self.save_button.click()
        assert saved.value.ok, f"Saving the Video failed: HTTP {saved.value.status}"
        expect(self.dialog).to_be_hidden()

    def cancel(self, discard: bool = True) -> None:
        """Click Cancel; with unsaved changes, confirm "Discard Changes and Exit"."""
        self.cancel_button.click()
        discard_button = self.page.get_by_role("button", name="Discard Changes and Exit")
        if discard and discard_button.is_visible():
            discard_button.click()
        expect(self.dialog).to_be_hidden()
