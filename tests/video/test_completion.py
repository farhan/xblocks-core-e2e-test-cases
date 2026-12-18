"""
Video completion (spec section 5.4, CP-*).

The player reports completion once, at 95% watched (``completionPercentage``), with a POST to
the block's ``publish_completion`` handler. The 6-second local clip keeps that short.
"""

import json

from playwright.sync_api import Page, expect

from config import Settings


def subsection_complete(page: Page, settings: Settings, subsection_name: str) -> bool:
    """Whether the learner's course outline shows the subsection as complete."""
    response = page.request.get(f"{settings.lms_url}/api/course_home/v1/outline/{settings.course_key}")
    assert response.ok, f"Reading the course outline failed: HTTP {response.status}"
    blocks = response.json()["course_blocks"]["blocks"].values()
    return next(block for block in blocks if block["display_name"] == subsection_name).get("complete", False)


def test_watching_to_the_end_completes_the_video(publish_video, watch, learner_page, settings):
    """CP-01: watching the clip to the end sends completion once, and the outline shows it complete."""
    published = publish_video("CP-01", "mp4", own_subsection=True)
    completions = []
    learner_page.on(
        "requestfinished",
        lambda request: completions.append(request) if request.url.endswith("/handler/publish_completion") else None,
    )
    player = watch(published)
    assert not subsection_complete(learner_page, settings, f"{published.display_name} subsection")

    with learner_page.expect_response(lambda r: r.url.endswith("/handler/publish_completion")) as completion:
        player.play()
    assert completion.value.ok, f"publish_completion failed: HTTP {completion.value.status}"
    assert json.loads(completion.value.request.post_data) == {"completion": 1.0}

    player.expect_playing(False)  # the clip ended
    expect(player.play_button).to_be_visible()
    assert len(completions) == 1, f"Completion sent {len(completions)} times"
    assert subsection_complete(learner_page, settings, f"{published.display_name} subsection")


def test_partial_watch_does_not_complete(publish_video, watch, learner_page, settings):
    """CP-02: stopping before 95% sends no completion, and the outline shows it incomplete."""
    published = publish_video("CP-02", "mp4", own_subsection=True)
    completions = []
    learner_page.on(
        "request", lambda request: completions.append(request) if "publish_completion" in request.url else None
    )
    player = watch(published)

    player.play()
    player.wait_until_position(2)
    player.pause()

    # Reload: the player would send any pending completion before or while leaving the page.
    watch(published)
    assert completions == []
    assert not subsection_complete(learner_page, settings, f"{published.display_name} subsection")
