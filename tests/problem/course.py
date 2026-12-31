"""
The course the Problem learner tests run in: every problem as OLX, imported in one go.

Importing one course is much faster than creating and publishing each problem in Studio, and each run gets a
new course, so the learner always starts without answers.
"""

import re
import tarfile
from pathlib import Path

from tests.problem.cases import ASSETS

# Prints the answer the script computed, so tests can tell whether the stack runs Python at all.
SANDBOX_PROBE = """
<problem>
  <script type="loncapa/python">answer = 6 * 7</script>
  <p>Answer: $answer</p>
  <stringresponse answer="$answer"><label>Repeat it</label><textline/></stringresponse>
</problem>
"""


def with_fields(olx: str, name: str, **fields) -> str:
    """Add ``display_name`` and other fields to the ``<problem>`` tag, replacing those it already has."""
    attributes = {"display_name": name, **fields}
    tag = re.match(r"\s*<problem\b[^>]*>", olx)[0]
    for field in attributes:
        tag = re.sub(rf'\s{field}="[^"]*"', "", tag)
    extra = "".join(f' {field}="{value}"' for field, value in attributes.items())
    return tag.rstrip()[:-1] + extra + ">" + olx[len(re.match(r"\s*<problem\b[^>]*>", olx)[0]) :]


def build_archive(root: Path, problems: dict[str, str]) -> Path:
    """Write a course with one unit per problem (``{url_name: OLX}``), and return it as a ``.tar.gz``."""
    course = root / "course"

    def write(path: str, text: str) -> None:
        file = course / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8")

    write("course.xml", '<course url_name="run" org="E2E" course="PROBLEMS"/>')
    write(
        "course/run.xml",
        '<course display_name="E2E problems" start="2020-01-01T00:00:00Z"><chapter url_name="section"/></course>',
    )
    write("chapter/section.xml", '<chapter display_name="Problems"><sequential url_name="sub"/></chapter>')
    units = "".join(f'<vertical url_name="unit_{name}"/>' for name in problems)
    write("sequential/sub.xml", f'<sequential display_name="Problems">{units}</sequential>')
    for name, olx in problems.items():
        write(f"vertical/unit_{name}.xml", f'<vertical display_name="{name}"><problem url_name="{name}"/></vertical>')
        write(f"problem/{name}.xml", olx)
    for file in (ASSETS / "jsinput").glob("*.html"):
        write(f"static/{file.name}", file.read_text(encoding="utf-8"))

    archive = root / "e2e-problems.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        tar.add(course, arcname="course")
    return archive
