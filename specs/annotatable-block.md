# Spec: Annotatable block e2e tests

Status: implemented 2026-12-22 in `tests/annotatable/` (all IDs below have tests)

What the Annotatable block e2e tests must check, for a course unit and a v2 content library. How to build
them (page objects, helpers, task split) goes in the plan, not here. Same shape as
[`video-block.md`](video-block.md).

## 1. Goal

Check that the Annotatable block from xblocks-core (`annotatable = xblock_annotatable:AnnotatableBlock`)
works end to end:

- An author can add it in a **course unit** and in a **v2 content library**, edit its XML, **rename it in the
  Settings tab**, clear the name, and publish.
- A learner sees the title, instructions and highlighted annotations in the **LMS**, and the toggles work.

The authoring tests (CU-04 to CU-08, CU-10, LB-*) are the ones that
[xblocks-core#387](https://github.com/openedx/xblocks-core/pull/387) fixes. They must fail on `main`
(c8aa38f6) and pass on the PR head (7f2d8070). The learner tests (AN-*) pass on both.

## 2. Scope

In scope: Studio course unit (add, edit, preview, publish), v2 library (add, edit, publish, use in a course),
LMS learner view.

Out of scope: replying to an annotation from a capa problem (needs an `annotationinput` problem), copy/paste,
import/export, XBlock asides.

## 3. Environment

Same as the Video spec: Tutor dev, openedx-platform master, xblocks-core mounted (checked out at the branch
under test), real Chrome, global staff and learner from `.env`. No network needed.

## 4. Test data

One XML used by every test that needs content:

```xml
<annotatable>
  <instructions><p>Read the text and click the highlighted words.</p></instructions>
  <p>
    <annotation title="First" body="First comment" highlight="yellow">alpha</annotation>
    and <annotation title="Second" body="Second comment" highlight="blue">beta</annotation>.
  </p>
</annotatable>
```

A second XML with different words is used for the edit tests, so a save is visible in the preview.

## 5. Tests

### 5.1 Course authoring (`CU`)

| ID | Test | Expected | Fails on `main` |
|---|---|---|---|
| CU-01 | Add "Annotation" from the Advanced list | Block created, preview shows heading "Annotation" | no |
| CU-02 | Open the editor | Modal header has "Editor", "Settings" and "Edit Title"; Editor is selected and shows the XML | yes |
| CU-03 | Open the Settings tab | Display Name is "Annotation"; "Clear" is inactive | yes |
| CU-04 | Rename in Settings, save | Preview heading shows the new name | yes |
| CU-05 | Change the XML only, save | Preview shows the new text; name unchanged | no |
| CU-06 | Rename and change the XML in one save | Both are saved | yes |
| CU-07 | Clear after a rename, save | Name is "Annotation" again | yes |
| CU-08 | Save a whitespace-only XML | Old XML is kept, annotations still shown | yes |
| CU-09 | Rename and edit the XML, then Cancel | Nothing saved | yes (the rename step) |
| CU-10 | Rename with "Edit Title", then save the editor | New name kept | yes |
| CU-11 | Publish | Learner sees the new name and content | yes |

### 5.2 Learner (`AN`)

| ID | Test | Expected |
|---|---|---|
| AN-01 | Open the unit | Title, "Instructions" section and both annotated words are shown |
| AN-02 | Hover an annotated word | Tooltip shows its title and comment; moving away closes it |
| AN-03 | "Hide Annotations" / "Show Annotations" | Highlights are removed and restored; link text switches |
| AN-04 | "Collapse Instructions" / "Expand Instructions" | Instructions hide and show |
| AN-05 | Highlight colors | `yellow` and `blue` spans get `highlight-yellow` and `highlight-blue` |

### 5.3 v2 content library (`LB`)

| ID | Test | Expected | Fails on `main` |
|---|---|---|---|
| LB-01 | Open the editor | Plain textarea, no `CodeMirror is not defined`; Save sends a request | yes |
| LB-02 | Editor / Settings buttons | Both shown; selected one has `aria-current` | yes |
| LB-03 | Rename in Settings, save | Library card and sidebar show the new name | yes |
| LB-04 | Clear with the XML unchanged, save | Name back to "Annotation" | yes |
| LB-05 | Publish and add it to a course unit | Learner sees the library block with its name and annotations | no |
