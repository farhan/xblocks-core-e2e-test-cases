# Spec: Generic block e2e tests

Status: implemented 2026-12-31 in `tests/generic/` (all IDs below have tests)

What every XBlock extracted to xblocks-core must do, whatever its content: Annotatable, Discussion, HTML
(Text), LTI, Poll, Problem, Video and Word Cloud. Each test is written once and runs once per block.
Behavior that only one block has (grading, playback) is in that block's own spec.

Based on the "General XBlock Testing" and "Extracted Block Tests" tabs of the *Manual Test Cases -
Aximprovements* doc.

## 1. How a block is described

[`tests/generic/blocks.py`](../tests/generic/blocks.py) has one `BlockSpec` per block: two different
contents, how to add and edit it in Studio, what a learner should see, and what completes it. To cover a new
block, add a `BlockSpec`.

A flow the platform doesn't offer for a block is listed in its `unsupported` with the reason, and shows up as
a skipped test with that reason.

```sh
uv run pytest tests/generic                    # every block
uv run pytest tests/generic --block problem    # one block; repeat --block for more
```

## 2. Test cases

### 2.1 Course (`test_course.py`)

| ID | Test | Expected |
|---|---|---|
| GC-01 | Add the block from the unit page | The unit has exactly that block, and no JS errors |
| GC-02 | Open the unit in Studio | The preview shows the content, and no JS errors |
| GC-03 | Change the name and the content in one save | Both are there after a page load |
| GC-04 | Change the name and the content, then cancel | The block's OLX is unchanged |
| GC-05 | Duplicate | The copy follows the original and shows the same content |
| GC-06 | Delete | The unit is empty |
| GC-07 | Copy, and paste into another unit | The pasted block has the same name and content |
| GC-08 | Publish | The learner sees the name and content, and no JS errors |
| GC-09 | "Preview" and "View live version" with an unpublished change | Preview shows the change; the live version doesn't |
| GC-10 | Complete the block as a learner | Completion is stored for the block, and not before |

### 2.2 Library (`test_library.py`)

| ID | Test | Expected |
|---|---|---|
| GL-01 | Open "New" in a library | The block is offered |
| GL-02 | Open the component | The preview shows the content, and no JS errors |
| GL-03 | Change the name and the content in one save | Both are there after a page load |
| GL-04 | Publish the component | It has no unpublished changes |
| GL-05 | Add it to a course unit with the library picker, and publish | Studio and the learner see the content |
| GL-06 | Rename the course's copy | The course has the new name; the library keeps its own |
| GL-07 | Change the library block, publish, and sync the course | The course gets the new content and keeps its own name |
| GL-08 | Change the text of the course's copy (Text and Problem) | The course has the new text; the library keeps its own |

### 2.3 Import and export (`test_olx.py`)

One small course has every block twice: as a pointer tag (`<html url_name="..."/>` plus its own file) and as
an inline tag. It's imported into course A, exported, and that export is imported into course B.

| ID | Test | Expected |
|---|---|---|
| GO-01 | Import both forms | Studio shows the name and content |
| GO-02 | Open both as a learner | The content shows |
| GO-03 | Read export A | Both forms are written as a pointer tag plus a file |
| GO-04 | Compare exports A and B | The block's OLX is the same |

## 3. What each block skips

| Block | Skipped | Why |
|---|---|---|
| Annotatable | GL-01 | Not in the platform's `LIBRARY_ENABLED_BLOCKS` |
| Discussion | GC-01, GC-03, GC-04, GC-08 to GC-10, GL-*, GO-02, GO-03 | Studio doesn't offer it, the default provider shows discussions in the sidebar, and it exports inline |
| LTI | GC-01 | Studio offers only the newer LTI Consumer |
| Poll | GC-01, GC-03, GC-04, GL-* | It has no Studio editor; it's authored in OLX |

## 4. Not covered

- XBlock asides: turning them on changes a setting for the whole site.
- Comparing an export with one made by the original built-in block. That needs a second stack.
