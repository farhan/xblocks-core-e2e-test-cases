"""Learner view of the Annotatable block in the LMS (AN-01 to AN-05). See specs/annotatable-block.md."""

import pytest
from playwright.sync_api import Page, expect

from config import Settings
from pages.annotatable import Annotatable
from pages.lms import LearnerUnitPage


@pytest.fixture
def block(learner_page: Page, settings: Settings, publish_annotatable) -> Annotatable:
    published = publish_annotatable("AN")
    lms = LearnerUnitPage(learner_page, settings).goto(published.unit)
    annotatable = Annotatable(lms.content)
    expect(annotatable.title).to_have_text(published.display_name)
    return annotatable


def test_an01_shows_title_instructions_and_annotations(block: Annotatable):
    expect(block.instructions).to_contain_text("Read the text and click the highlighted words.")
    expect(block.spans).to_have_text(["alpha", "beta"])


def test_an02_hover_shows_the_comment_in_a_tooltip(block: Annotatable):
    tip = block.open_tip("alpha")
    expect(tip).to_contain_text("First")
    expect(tip).to_contain_text("First comment")

    # Moving away closes it, and another word shows its own comment.
    block.title.hover()
    expect(block.tooltip).to_have_count(0)
    tip = block.open_tip("beta")
    expect(tip).to_contain_text("Second comment")


def test_an03_hide_and_show_annotations(block: Annotatable):
    expect(block.toggle_annotations).to_have_text("Hide Annotations")
    block.toggle_annotations.click()
    expect(block.toggle_annotations).to_have_text("Show Annotations")
    # Hidden annotations lose their highlight (the span gets the "hide" class) and show no tooltip.
    expect(block.wrapper.locator(".annotatable-span.hide")).to_have_count(2)
    block.span("alpha").hover()
    expect(block.tooltip).to_have_count(0)

    block.toggle_annotations.click()
    expect(block.toggle_annotations).to_have_text("Hide Annotations")
    expect(block.wrapper.locator(".annotatable-span.hide")).to_have_count(0)
    block.open_tip("alpha")


def test_an04_collapse_and_expand_instructions(block: Annotatable):
    expect(block.toggle_instructions).to_have_text("Collapse Instructions")
    expect(block.instructions).to_be_visible()

    block.toggle_instructions.click()
    expect(block.toggle_instructions).to_have_text("Expand Instructions")
    expect(block.instructions).to_be_hidden()

    block.toggle_instructions.click()
    expect(block.toggle_instructions).to_have_text("Collapse Instructions")
    expect(block.instructions).to_be_visible()


def test_an05_highlight_colors(block: Annotatable):
    expect(block.span("alpha")).to_have_class("annotatable-span highlight highlight-yellow")
    expect(block.span("beta")).to_have_class("annotatable-span highlight highlight-blue")
