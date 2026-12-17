"""
End-to-end test for the Word Cloud XBlock on a real Open edX stack (e.g. tutor dev).

Covers what lower test layers can't: adding the block in Studio, editing it
through the Studio editor, publishing, and a learner using it in the LMS.
"""

import time

from playwright.sync_api import Page, expect

from api.openedx import StudioApi
from config import Settings
from pages.lms import LearnerUnitPage
from pages.studio import StudioUnitPage
from pages.word_cloud import WordCloud


def test_author_creates_word_cloud_and_learner_submits_words(
    staff_page: Page, learner_page: Page, studio_api: StudioApi, settings: Settings
):
    # Unique names, so every run gets a fresh block with no earlier submissions.
    run_id = time.strftime("%Y%m%d-%H%M%S")
    unit_key = studio_api.create_unit(f"Word Cloud unit {run_id}")
    display_name = f"Word Cloud e2e {run_id}"
    instructions = "Name three fruits"

    # Author: add the block, configure it, check the preview, publish.
    studio = StudioUnitPage(staff_page, settings).goto(unit_key)
    block_key = studio.add_advanced_component("Word cloud")
    assert "type@word_cloud" in block_key

    (
        studio.edit(block_key)
        .fill("Display Name", display_name)
        .fill("Inputs", "3")
        .fill("Instructions", instructions)
        .save()
    )
    expect(studio.preview.get_by_role("heading", name=display_name)).to_be_visible()
    expect(WordCloud(staff_page, studio.preview).inputs).to_have_count(3)
    studio.publish()

    # Learner: sees the configured block and submits words.
    unit = LearnerUnitPage(learner_page, settings).goto(unit_key)
    expect(unit.content.get_by_role("heading", name=display_name)).to_be_visible()
    expect(unit.content.get_by_role("group", name=instructions)).to_be_visible()
    cloud = WordCloud(learner_page, unit.content)
    expect(cloud.inputs).to_have_count(3)

    cloud.submit(["apple", "  Banana ", "apple"])

    # Words are trimmed and lowercased; duplicates are counted.
    expect(cloud.inputs).to_have_count(0)
    expect(cloud.total).to_have_text("3 words submitted in total.")
    expect(cloud.your_words).to_have_text(["apple 67%", "banana 33%"])
    # d3-cloud places words randomly and may drop one that doesn't fit; the top word is always drawn.
    expect(cloud.cloud_words.filter(has_text="apple")).to_have_count(1)

    # The submission is saved: after a reload the learner sees the results, not the inputs.
    learner_page.reload()
    cloud = WordCloud(learner_page, unit.content)
    expect(cloud.your_words).to_have_text(["apple 67%", "banana 33%"])
    expect(cloud.inputs).to_have_count(0)
