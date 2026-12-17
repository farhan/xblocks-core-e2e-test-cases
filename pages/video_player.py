"""
The Video block's player (xblocks-core ``src/xblock_video/templates/video.html`` and its JS).

The same player renders in the LMS unit (``#unit-iframe``) and in the Studio preview
(``xblock-iframe``). Pass the locator of one block's wrapper, e.g.
``VideoPlayer.in_unit(lms.content, usage_key)``.
"""

import re

from playwright.sync_api import FrameLocator, Locator, Page, expect

# The transcript region's accessible name, once the player has rendered the transcript.
TRANSCRIPT_REGION = "Activating a link in this group will skip to the corresponding point in the video."
PLAYING = re.compile(r"\bis-playing\b")


class VideoPlayer:
    def __init__(self, page: Page, block: Locator):
        self.page = page
        self.block = block
        self.video: Locator = block.locator(".video")
        self.heading: Locator = block.get_by_role("heading", level=3).first
        self.error: Locator = block.locator(".video-error")
        self.time: Locator = block.locator(".vidtime")
        self.position: Locator = block.get_by_role("slider", name=re.compile(r"^Video position"))
        self.play_button: Locator = block.get_by_role("button", name="Play", exact=True)
        self.pause_button: Locator = block.get_by_role("button", name="Pause", exact=True)
        # Speed has no accessible name beyond its text ("Speed 1.0x"); its menu opens on hover.
        self.speed_button: Locator = block.locator("button.speed-button")
        self.volume_button: Locator = block.get_by_role("button", name="Adjust video volume")
        # The volume slider sits in an aria-hidden container, so role queries can't see it.
        self.volume_slider: Locator = block.locator(".volume-slider")
        self.fill_browser: Locator = block.get_by_role("button", name="Fill browser")
        self.exit_full_browser: Locator = block.get_by_role("button", name="Exit full browser")
        self.captions_on: Locator = block.get_by_role("button", name="Turn on closed captioning")
        self.captions_off: Locator = block.get_by_role("button", name="Hide closed captions")
        self.captions: Locator = block.locator(".closed-captions")
        self.transcript_on: Locator = block.get_by_role("button", name="Turn on transcripts")
        self.transcript_off: Locator = block.get_by_role("button", name="Turn off transcripts")
        self.transcript: Locator = block.locator(".subtitles")
        # Each cue is a span with role=link; the region also has "skip to start/end" links, so match by data-index.
        self.lines: Locator = self.transcript.locator("span[role='link'][data-index]")
        self.current_line: Locator = self.transcript.locator("li.current span[data-index]")
        # The language menu button has no accessible name (title only) and opens on hover.
        self.language_button: Locator = block.locator("button.language-menu")
        self.download_srt: Locator = block.get_by_role("link", name="Download SubRip (.srt) file")
        self.download_txt: Locator = block.get_by_role("link", name="Download Text (.txt) file")
        self.download_video: Locator = block.get_by_role("link", name="Download video file")

    @classmethod
    def in_unit(cls, page: Page, content: FrameLocator | Page, usage_key: str) -> "VideoPlayer":
        """The player of one Video block, by usage key, inside ``content`` (an iframe or page)."""
        return cls(page, content.locator(f'.xblock[data-usage-id="{usage_key}"]'))

    def wait_until_ready(self) -> "VideoPlayer":
        """The player has initialized and found a playable source."""
        expect(self.video).to_have_class(re.compile(r"\bis-initialized\b"))
        expect(self.error).to_be_hidden()
        expect(self.play_button.or_(self.pause_button)).to_be_visible()
        return self

    def expect_playing(self, playing: bool = True) -> None:
        if playing:
            expect(self.video).to_have_class(PLAYING)
        else:
            expect(self.video).not_to_have_class(PLAYING)

    def play(self) -> None:
        self.play_button.click()
        expect(self.pause_button).to_be_visible()

    def pause(self) -> None:
        self.pause_button.click()
        expect(self.play_button).to_be_visible()

    def position_seconds(self) -> int:
        return int(self.position.get_attribute("aria-valuenow") or 0)

    def wait_until_position(self, at_least: float, timeout: float = 30_000) -> None:
        """Wait until playback reaches ``at_least`` seconds (works for YouTube and HTML5)."""
        self.wait_until_position_between(at_least, float("inf"), timeout)

    def wait_until_position_between(self, low: float, high: float, timeout: float = 30_000) -> None:
        """Wait until the position (whole seconds, from the slider) is within ``low..high``."""
        handle = self.position.element_handle()
        handle.owner_frame().wait_for_function(
            "([el, low, high]) => {"
            " const s = Number(el.getAttribute('aria-valuenow')); return s >= low && s <= high; }",
            arg=[handle, low, high if high != float("inf") else 1e9],
            timeout=timeout,
        )

    def duration_seconds(self) -> int:
        return int(self.position.get_attribute("aria-valuemax") or 0)

    def seek_to_fraction(self, fraction: float) -> None:
        """Click the position bar at ``fraction`` (0..1) of its width."""
        bar = self.block.locator(".slider")
        box = bar.bounding_box()
        bar.click(position={"x": box["width"] * fraction, "y": box["height"] / 2})

    def set_speed(self, speed: str) -> None:
        """Pick a speed such as ``"1.50"`` or ``"2.0"`` from the speed menu."""
        self.speed_button.hover()
        self.block.locator(f'li[data-speed="{speed}"] button').click()
        expect(self.speed_button).to_contain_text(f"{speed}x")

    def toggle_mute(self) -> None:
        # The volume button acts on mousedown, and a click sends one.
        self.volume_button.click()

    def is_muted(self) -> Locator:
        return self.block.locator(".volume.is-muted")

    def select_language(self, name: str) -> None:
        """Pick a transcript language by its displayed name, e.g. "Français"."""
        self.language_button.hover()
        self.block.locator("button.control-lang", has_text=name).click()
        expect(self.block.locator("button.control-lang", has_text=name)).to_have_attribute("aria-pressed", "true")

    def line(self, index: int) -> Locator:
        return self.transcript.locator(f'span[role="link"][data-index="{index}"]')
