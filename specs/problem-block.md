# Spec: Problem block e2e tests

Status: implemented 2026-12-31 in `tests/problem/` (all IDs below have tests)

What the Problem block from xblocks-core must do that other blocks don't: grade every problem type, follow
its settings, and be authored in the visual, Markdown and advanced editors. Adding, copying, libraries and
import/export are in [`generic-block.md`](generic-block.md).

Based on the Problem testing log linked from the *Manual Test Cases - Aximprovements* doc.

## 1. Learner: problem types (`test_learner_cases.py`)

The test IDs are the log's sections and case numbers. Each case is one file in
[`assets/problem/olx/`](../assets/problem/olx/), and its answers and expected results are in
[`cases.py`](../tests/problem/cases.py). All of them are imported as one new course per run.

| IDs | Problem type | Needs Python |
|---|---|---|
| SS-06 to SS-10 | Single select: partial credit, shuffle, feedback, hints, answer pool | |
| MS-06 to MS-09 | Multi-select: partial credit (every decision, halves), compound hints, choice hints | |
| DD-06 to DD-10 | Dropdown: options attribute, inline, option hints, labels, solution | |
| NI-06 to NI-08, NI-10 | Numerical: tolerance, scientific notation, close answers, trailing text | |
| NI-09 | Numerical: calculated answer | ✅ |
| TI-04 to TI-08 | Text: several answers, case, regular expression, wrong-answer feedback, trailing text | |
| IM-01 to IM-03 | Image mapped: rectangle, two rectangles, polygon | |
| ME-01, ME-02 | Math expression: algebra, Greek variables and trigonometry | |
| ME-03 | Math expression: formula from a script | ✅ |
| MP-01 to MP-03 | Several questions in one problem | |
| AN-01 | Annotation: incorrect, partially correct, correct | |
| CP-01 to CP-05 | Custom Python: sum, partial score, random numbers, feedback per input, palindrome | ✅ |
| JS-01 to JS-03 | Custom JavaScript: dropdown, buttons, slider | ✅ |
| AH-01 to AH-03 | Adaptive hint: number, text, symbols | ✅ |
| CE-01 | Chemical equation | ✅ |
| GX-01, PX-01 | Gene explorer and protein builder: the tool loads (not graded) | ✅ |
| CS-01, CS-02 | Circuit schematic: the editor draws (not graded) | |

Differences from the log:

- MS-08: the log has `<compoundhint>` outside `<checkboxgroup>`, where the block doesn't look for it. The test
  uses the documented form.
- IM-*: the picture's URL points at a local address. The tests click by position and don't need the picture.
- JS-*: the log's helper pages weren't available, so [`assets/problem/jsinput/`](../assets/problem/jsinput/)
  has small ones with the same interface.

## 2. Learner: buttons and settings (`test_learner_behavior.py`)

| ID | Test | Expected |
|---|---|---|
| PB-01 | Open an unanswered problem | "1 point possible", Submit is disabled, and there's no Save, Reset or Show answer |
| PB-02 | Answer and reload | The answer and score are still there |
| PB-03 | Hint, twice | One more hint each time, then the button is disabled |
| PB-04 | Use up two attempts | The counter follows, Submit is disabled, and Show answer appears |
| PB-05 | Show answer | The explanation shows |
| PB-06 | Show answer set to never, answered, finished | The button appears only when the setting says so |
| PB-07 | Reset | The answer and result are cleared, and it can be answered again |
| PB-08 | Reset button off | No button |
| PB-09 | Save | The answer is kept and not graded, and no attempt is used |
| PB-10 | Timer between attempts | The second submission is refused and says how long to wait |
| PB-11 | Weight 5 | The right answer scores 5/5 |
| PB-12 | Results hidden | "Answer submitted.", with no result or score |
| PB-13 | Grading method: first, last, highest, average | A wrong then a right answer scores 0, 1, 1, 0.5 |
| PB-14 | Shuffled choices | The order stays the same for the learner |
| PB-15 | Past due | Submit is disabled and the answer is available |
| PB-16 | Staff delete the learner's state | The problem is unanswered again |
| PB-17 | Rescore after wrong, Reset, right | The grade stays 1/1 (open bug) |
| PB-18 | Chemical equation with a formatted label | Screen readers get plain text (open bug) |
| PB-19 | Clarification with formatting | Screen readers get plain text (open bug) |
| PB-20 | Answer problems with hints, units and a dropdown | No JS errors |
| PB-21 | Wrong answer key, answer, staff correct the key and rescore (0 to 1), then a wrong answer | First and highest stay 1/1, average is 0.5/1 |
| PB-22 | Right answer, save a wrong one without submitting, rescore | First, highest and average stay 1/1 |

PB-21 and PB-22 come from a [review of xblocks-core#399](https://github.com/openedx/xblocks-core/pull/399). They need
a learner whose state also holds a refused answer, which older versions of the block stored. The test adds it in the
LMS admin, so the staff user must be a superuser; otherwise they are skipped.

The open bugs are in [xblocks-core#396](https://github.com/openedx/xblocks-core/issues/396). Those tests are
strict expected failures: they fail once the bug is fixed, as a reminder to remove the mark.

## 3. Authoring (`test_authoring.py`)

| ID | Test | Expected |
|---|---|---|
| PA-01 | Visual editor, for each of the five common types: question, answers, feedback, explanation, hints, points, attempts, show answer | The settings are stored, and a learner gets the feedback, hint, score and explanation |
| PA-02 | Markdown editor, with the log's Markdown cases (SS, MS, DD, NI, TI 11 and 12) | A learner's answers are graded as written |
| PA-03 | Advanced editor | The OLX is stored and graded |
| PA-04 | Each advanced type's template | It opens in the advanced editor and saves |
| PA-05 | Grading method, reset button, time between attempts | The settings are stored |
| PA-06 | Percentage tolerance | Answers inside it are correct, outside it incorrect |
| PA-07 | Reopen the editor | The question, answers and hint are there |
| PA-08 | Mark another answer correct after writing feedback | The feedback is kept (open bug in the authoring MFE) |

## 4. What the stack needs

| Tests | Need | Otherwise |
|---|---|---|
| "Needs Python" above | A code sandbox (codejail). Plain Tutor has none | Skipped with that reason |
| JS-* | The course waffle flag `course_assets.allow_unsafe_asset_rendering`, because the platform blocks scripts in uploaded course files by default | Skipped with that reason |

## 5. Not covered

- **External grader and file submission:** they need a queue user, a group and a waffle flag on the site.
- **Grading a built circuit, gene or protein:** the tools are drawn on a canvas. Loading them is covered.
- **MITx Grading Library (MX-01, MX-02 in the log):** it needs that library's `python_lib.zip` in the course.
- **Drag and drop:** the current block isn't part of xblocks-core.
- **"Shift due dates" form token, choice-text translation and the responses report** (also xblocks-core#396):
  they need a learner who enrolled weeks ago, a translated site, and a report download.
