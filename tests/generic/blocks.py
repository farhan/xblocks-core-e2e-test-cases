"""
One ``BlockSpec`` per XBlock extracted to xblocks-core. Every test in ``tests/generic/`` runs once per spec.

To cover a new block, add a spec to ``BLOCKS``. A flow the platform doesn't offer for a block gets an entry in
``unsupported`` with the reason, and its test is reported as skipped with that reason.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass, field

from playwright.sync_api import Locator, Page, expect

from media import CLIPS, MEDIA_URL
from pages.annotatable import Annotatable, AnnotatableEditor
from pages.library import LibraryPage
from pages.mfe_editor import HtmlEditor
from pages.problem import Problem
from pages.problem_editor import ProblemEditor, select_problem_type
from pages.studio import StudioUnitPage
from pages.video_editor import VideoEditor
from pages.video_player import VideoPlayer
from pages.word_cloud import WordCloud


@dataclass(frozen=True)
class Content:
    """What a block holds: ``data`` (its XML or HTML body) and its other fields."""

    data: str | None = None
    fields: dict = field(default_factory=dict)


@dataclass(frozen=True)
class BlockSpec:
    type: str
    # Two different contents. Tests start from ``content`` and change it to ``changed``.
    content: Content
    changed: Content
    # ``shows(block, changed)``: assert that a rendered block (Studio, library or LMS) shows that content.
    shows: Callable[[Locator, bool], None]
    # The same content as OLX, without display_name and url_name, for import tests: (attributes, body).
    olx: tuple[str, str]
    # Add the block from the unit page's "Add Component" buttons; return its usage key.
    add: Callable[[StudioUnitPage], str] | None = None
    # Buttons to click after "New" in a library, and how to finish creating the block there.
    library_menu: tuple[str, ...] = ()
    # ``edit(editor)``: change the open editor's content to ``changed``.
    open_editor: Callable[[StudioUnitPage, str], object] | None = None
    open_library_editor: Callable[[LibraryPage, str], object] | None = None
    edit: Callable[[object], None] | None = None
    rename: Callable[[object, str], None] | None = None
    # Whether the block prints its display name to learners.
    shows_name: bool = True
    # Whether a copy from a library keeps its full editor in the course; other copies only allow renaming.
    editable_library_copy: bool = False
    # What a learner does to complete the block; None means that seeing it is enough.
    complete: Callable[[Page, Locator], None] | None = None
    # Flow name -> why the platform doesn't offer it for this block.
    unsupported: dict[str, str] = field(default_factory=dict)

    def __str__(self) -> str:
        return self.type


# Text


def _add_html(unit: StudioUnitPage) -> str:
    key = unit.add_component("Text", template="Text")
    HtmlEditor(unit.page).set_text("Water boils at 100 degrees.").save()
    return key


def _shows_html(block: Locator, changed: bool) -> None:
    expect(block).to_contain_text("Water freezes at 0 degrees." if changed else "Water boils at 100 degrees.")


def _rename_mfe(editor, name: str) -> None:
    editor.set_display_name(name)


def _open_mfe(editor_class):
    """The React editor of a component on the unit page."""

    def open_editor(unit: StudioUnitPage, key: str):
        unit.click_edit(key)
        return editor_class(unit.page)

    return open_editor


def _open_library_mfe(editor_class):
    return lambda library, key: editor_class(library.click_edit(key))


HTML = BlockSpec(
    type="html",
    content=Content(data="<p>Water boils at 100 degrees.</p>"),
    changed=Content(data="<p>Water freezes at 0 degrees.</p>"),
    shows=_shows_html,
    olx=("", "<![CDATA[<p>Water boils at 100 degrees.</p>]]>"),
    add=_add_html,
    library_menu=("Text",),
    open_editor=_open_mfe(HtmlEditor),
    open_library_editor=_open_library_mfe(HtmlEditor),
    edit=lambda editor: editor.set_text("Water freezes at 0 degrees."),
    rename=_rename_mfe,
    editable_library_copy=True,
    shows_name=False,
)


# Problem


def _problem_olx(question: str) -> str:
    return (
        "<problem><multiplechoiceresponse>"
        f"<label>{question}</label>"
        '<choicegroup type="MultipleChoice">'
        '<choice correct="false">90 C</choice><choice correct="true">100 C</choice>'
        "</choicegroup></multiplechoiceresponse></problem>"
    )


def _add_problem(unit: StudioUnitPage) -> str:
    key = unit.add_component("Problem")
    editor = select_problem_type(unit.page, "Single select")
    editor.set_question("Water boils at?").set_answers({"90 C": False, "100 C": True}).save()
    return key


def _shows_problem(block: Locator, changed: bool) -> None:
    expect(block).to_contain_text("At sea level, water boils at?" if changed else "Water boils at?")
    expect(block.get_by_role("radio")).to_have_count(2)


def _answer_problem(page: Page, block: Locator) -> None:
    problem = Problem(page, block).choose("100 C")
    problem.submit()
    problem.expect_result("correct", "1/1")


PROBLEM = BlockSpec(
    type="problem",
    content=Content(data=_problem_olx("Water boils at?")),
    changed=Content(data=_problem_olx("At sea level, water boils at?")),
    shows=_shows_problem,
    olx=("", _problem_olx("Water boils at?").removeprefix("<problem>").removesuffix("</problem>")),
    add=_add_problem,
    library_menu=("Problem",),
    open_editor=_open_mfe(ProblemEditor),
    open_library_editor=_open_library_mfe(ProblemEditor),
    edit=lambda editor: editor.set_question("At sea level, water boils at?"),
    rename=_rename_mfe,
    editable_library_copy=True,
    complete=_answer_problem,
)


# Video


def _add_video(unit: StudioUnitPage) -> str:
    key, editor = unit.add_video()
    editor.set_video_url(CLIPS["mp4"]).save()
    return key


def _shows_video(block: Locator, changed: bool) -> None:
    # The player reads its sources from this attribute.
    expect(block.locator(".video")).to_have_attribute(
        "data-metadata", _containing(CLIPS["webm"] if changed else CLIPS["mp4"])
    )


def _containing(text: str) -> re.Pattern:
    return re.compile(re.escape(text))


def _watch_video(page: Page, block: Locator) -> None:
    player = VideoPlayer(page, block).wait_until_ready()
    with page.expect_response(lambda r: "/publish_completion" in r.url, timeout=60_000) as sent:
        player.play()
    assert sent.value.ok, f"Sending completion failed: HTTP {sent.value.status}"


VIDEO = BlockSpec(
    type="video",
    content=Content(fields={"youtube_id_1_0": "", "html5_sources": [CLIPS["mp4"]]}),
    changed=Content(fields={"youtube_id_1_0": "", "html5_sources": [CLIPS["webm"]]}),
    shows=_shows_video,
    olx=(
        f'youtube_id_1_0="" html5_sources="[&quot;{CLIPS["mp4"]}&quot;]"',
        f'<source src="{CLIPS["mp4"]}"/>',
    ),
    add=_add_video,
    library_menu=("Video",),
    open_editor=_open_mfe(VideoEditor),
    open_library_editor=_open_library_mfe(VideoEditor),
    edit=lambda editor: editor.set_video_url(CLIPS["webm"]),
    rename=_rename_mfe,
    complete=_watch_video,
)


# Word Cloud and LTI: the legacy settings form


def _rename_settings(editor, name: str) -> None:
    editor.fill("Display Name", name)


def _open_settings(unit: StudioUnitPage, key: str):
    return unit.edit(key)


def _open_library_settings(library: LibraryPage, key: str):
    return library.edit_settings(key)


def _shows_word_cloud(block: Locator, changed: bool) -> None:
    expect(block.get_by_role("group", name="Name two animals" if changed else "Name three fruits")).to_be_visible()


def _submit_words(page: Page, block: Locator) -> None:
    WordCloud(page, block).submit(["apple", "banana"])


WORD_CLOUD = BlockSpec(
    type="word_cloud",
    content=Content(fields={"instructions": "Name three fruits", "num_inputs": 3}),
    changed=Content(fields={"instructions": "Name two animals", "num_inputs": 3}),
    shows=_shows_word_cloud,
    olx=('instructions="Name three fruits" num_inputs="3"', ""),
    add=lambda unit: unit.add_advanced_component("Word cloud"),
    library_menu=("Advanced / Other", "Word cloud"),
    open_editor=_open_settings,
    open_library_editor=_open_library_settings,
    edit=lambda editor: editor.fill("Instructions", "Name two animals"),
    rename=_rename_settings,
    complete=_submit_words,
)


def _shows_lti(block: Locator, changed: bool) -> None:
    expect(block.get_by_role("link", name="Start the quiz" if changed else "Open the tool")).to_be_visible()


LTI = BlockSpec(
    type="lti",
    content=Content(fields={"launch_url": f"{MEDIA_URL}/lti", "button_text": "Open the tool"}),
    changed=Content(fields={"launch_url": f"{MEDIA_URL}/lti", "button_text": "Start the quiz"}),
    shows=_shows_lti,
    olx=(f'launch_url="{MEDIA_URL}/lti" button_text="Open the tool"', ""),
    library_menu=("Advanced / Other", "LTI"),
    open_editor=_open_settings,
    open_library_editor=_open_library_settings,
    edit=lambda editor: editor.fill("Button Text", "Start the quiz"),
    rename=_rename_settings,
    unsupported={"add": "Studio offers only the newer LTI Consumer in Add Component; courses get this block by import"},
)


# Annotatable


def _annotatable_xml(word: str) -> str:
    return f'<annotatable><p>Read <annotation title="Note" body="A note">{word}</annotation>.</p></annotatable>'


def _shows_annotatable(block: Locator, changed: bool) -> None:
    expect(Annotatable(block).spans).to_have_text(["gamma" if changed else "alpha"])


def _open_annotatable(unit: StudioUnitPage, key: str) -> AnnotatableEditor:
    return unit.edit_annotatable(key)


ANNOTATABLE = BlockSpec(
    type="annotatable",
    content=Content(data=_annotatable_xml("alpha")),
    changed=Content(data=_annotatable_xml("gamma")),
    shows=_shows_annotatable,
    olx=("", _annotatable_xml("alpha").removeprefix("<annotatable>").removesuffix("</annotatable>")),
    add=lambda unit: unit.add_advanced_component("Annotation"),
    open_editor=_open_annotatable,
    open_library_editor=lambda library, key: library.edit_annotatable(key),
    edit=lambda editor: editor.set_xml(_annotatable_xml("gamma")),
    rename=lambda editor, name: editor.rename(name),
    unsupported={"library_add": "Not in the platform's LIBRARY_ENABLED_BLOCKS, so libraries don't offer it"},
)


# Poll


def _poll(question: str) -> dict:
    return {"question": question, "answers": [{"id": "tea", "text": "Tea"}, {"id": "coffee", "text": "Coffee"}]}


def _shows_poll(block: Locator, changed: bool) -> None:
    expect(block).to_contain_text("Which drink do you like?" if changed else "Tea or coffee?")
    expect(block.locator(".poll_answer")).to_have_count(2)


def _vote(page: Page, block: Locator) -> None:
    # The poll's answers are plain divs with no role.
    with page.expect_response(lambda r: r.request.method == "POST" and "poll" in r.url) as voted:
        block.locator(".poll_answer .button").first.click()
    assert voted.value.ok, f"Voting failed: HTTP {voted.value.status}"


_POLL_NO_EDITOR = "The Poll block has no Studio editor; it's authored in OLX and imported"
_POLL_NO_LIBRARY = "Not in LIBRARY_ENABLED_BLOCKS; the Poll block is authored in OLX and imported into courses"

POLL = BlockSpec(
    type="poll_question",
    content=Content(fields=_poll("Tea or coffee?")),
    changed=Content(fields=_poll("Which drink do you like?")),
    shows=_shows_poll,
    olx=("", 'Tea or coffee?<answer id="tea">Tea</answer><answer id="coffee">Coffee</answer>'),
    shows_name=False,
    complete=_vote,
    unsupported={"add": _POLL_NO_EDITOR, "edit": _POLL_NO_EDITOR, "library": _POLL_NO_LIBRARY},
)


# Discussion


def _shows_discussion(block: Locator, changed: bool) -> None:
    # Studio shows a placeholder with the topic's ID instead of the discussion.
    expect(block).to_contain_text("To view live discussions, click Preview or View Live in Unit Settings.")


_DISCUSSION_SIDEBAR = "Courses on the default discussion provider show discussions in the sidebar, not in this block"

DISCUSSION = BlockSpec(
    type="discussion",
    content=Content(fields={"discussion_category": "Week 1", "discussion_target": "Topic A"}),
    changed=Content(fields={"discussion_category": "Week 2", "discussion_target": "Topic B"}),
    shows=_shows_discussion,
    olx=('discussion_category="Week 1" discussion_target="Topic A"', ""),
    shows_name=False,
    unsupported={
        "add": "Studio no longer offers inline discussions in Add Component",
        "edit": _DISCUSSION_SIDEBAR,
        "learner": _DISCUSSION_SIDEBAR,
        "completion": "Discussions don't count towards completion (XBlockCompletionMode.EXCLUDED)",
        "library": "Not in LIBRARY_ENABLED_BLOCKS; a discussion belongs to one course",
        "pointer_export": "The Discussion block exports inline in the unit's file, as every plain XBlock does",
    },
)

BLOCKS = {spec.type: spec for spec in (ANNOTATABLE, DISCUSSION, HTML, LTI, POLL, PROBLEM, VIDEO, WORD_CLOUD)}
