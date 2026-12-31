"""
HTTP helpers for test setup (login, course, units, blocks, transcripts, enrollment).

Setup goes through the APIs instead of the UI: it is faster, more reliable,
and keeps each test focused on the flow it actually checks. All calls use the
browser context's request client, so cookies are shared with its pages.
"""

import re
import time
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path
from typing import ClassVar
from urllib.parse import quote

from playwright.sync_api import APIResponse, BrowserContext

from config import Settings, User


def _check(response: APIResponse, action: str) -> APIResponse:
    if not response.ok:
        raise RuntimeError(f"{action} failed: HTTP {response.status} {response.text()[:500]}")
    return response


def _csrf_headers(context: BrowserContext, base_url: str) -> dict:
    token = next((c["value"] for c in context.cookies(base_url) if c["name"] == "csrftoken"), None)
    if token is None:
        raise RuntimeError(f"No csrftoken cookie for {base_url}")
    return {"X-CSRFToken": token, "Referer": f"{base_url}/", "Accept": "application/json"}


def login(context: BrowserContext, settings: Settings, user: User) -> None:
    """Log in to the LMS; the session/JWT cookies are shared with the MFEs."""
    _check(context.request.get(f"{settings.lms_url}/login"), "Fetch CSRF token")
    _check(
        context.request.post(
            f"{settings.lms_url}/api/user/v2/account/login_session/",
            form={"email_or_username": user.username, "password": user.password},
            headers=_csrf_headers(context, settings.lms_url),
        ),
        f"Login as {user.username}",
    )


def login_studio(context: BrowserContext, settings: Settings) -> None:
    """Studio has its own session, created by SSO through the LMS. It ends on the authoring MFE, or on Studio's home."""
    page = context.new_page()
    page.goto(f"{settings.studio_url}/login/")
    page.wait_for_url(re.compile(rf"^({re.escape(settings.authoring_mfe_url)}|{re.escape(settings.studio_url)}/home)"))
    page.close()


def enroll(context: BrowserContext, settings: Settings) -> None:
    """Enroll the logged-in user in the e2e course (idempotent)."""
    _check(
        context.request.post(
            f"{settings.lms_url}/api/enrollment/v1/enrollment",
            data={"course_details": {"course_id": settings.course_key}},
            headers=_csrf_headers(context, settings.lms_url),
        ),
        "Enroll",
    )


def instructor_action(context: BrowserContext, settings: Settings, action: str, usage_key: str, **params) -> None:
    """
    Call one of the Instructor Dashboard's problem tools as staff, e.g. ``rescore_problem`` or
    ``reset_student_attempts`` (``lms/djangoapps/instructor/views/api_urls.py``).
    """
    _check(
        context.request.post(
            f"{settings.lms_url}/courses/{settings.course_key}/instructor/api/{action}",
            form={"problem_to_reset": usage_key, **params},
            headers=_csrf_headers(context, settings.lms_url),
        ),
        action,
    )


def set_language(context: BrowserContext, settings: Settings, user: User, language: str = "en") -> None:
    """Set the logged-in user's language preference, so tests can match UI text (idempotent)."""
    _check(
        context.request.patch(
            f"{settings.lms_url}/api/user/v1/preferences/{user.username}",
            data={"pref-lang": language},
            headers={**_csrf_headers(context, settings.lms_url), "Content-Type": "application/merge-patch+json"},
        ),
        f"Set language {language}",
    )


def block_completion(context: BrowserContext, settings: Settings, user: User, usage_key: str) -> float | None:
    """A learner's stored completion of one block (``None`` when the block doesn't track completion)."""
    response = context.request.get(
        f"{settings.lms_url}/api/courses/v2/blocks/{quote(usage_key, safe='')}",
        params={"username": user.username, "requested_fields": "completion", "depth": "0"},
    )
    return _check(response, f"Read completion of {usage_key}").json()["blocks"][usage_key].get("completion")


class StudioApi:
    """Studio JSON endpoints, used by a context already logged in to Studio."""

    def __init__(self, context: BrowserContext, settings: Settings):
        self.context = context
        self.settings = settings
        self.base = settings.studio_url

    def _get(self, path: str) -> APIResponse:
        return self.context.request.get(f"{self.base}{path}", headers={"Accept": "application/json"})

    def _post(self, path: str, data: dict, action: str) -> dict:
        response = self.context.request.post(
            f"{self.base}{path}", data=data, headers=_csrf_headers(self.context, self.base)
        )
        return _check(response, action).json()

    def course_exists(self) -> bool:
        """Whether the course exists. ``/settings/details/`` answers 500 for a missing course, so ask the REST API."""
        response = self._get(f"/api/contentstore/v1/course_details/{self.settings.course_key}")
        if response.status == 404:
            return False
        _check(response, "Check course exists")
        return True

    def ensure_course(self, advanced_modules: Iterable[str] = ()) -> None:
        """
        Create the course if needed, start it in the past, and enable ``advanced_modules``.

        ``advanced_modules`` lists the block types that must be in Advanced Settings →
        Advanced Module List (e.g. ``word_cloud``). Built-in types such as ``video`` need no entry.
        """
        key = self.settings.course_key
        if not self.course_exists():
            self._post(
                "/course/",
                {
                    "org": self.settings.course_org,
                    "number": self.settings.course_number,
                    "run": self.settings.course_run,
                    "display_name": self.settings.course_name,
                },
                "Create course",
            )
        course_details = _check(self._get(f"/settings/details/{key}"), "Read course details").json()

        # New courses start in the future; learners can't see content until the start date.
        # Only save when needed: saving course details makes Studio reindex the whole course,
        # which gets slow as test units accumulate.
        start = course_details.get("start_date")
        if not start or datetime.fromisoformat(start) > datetime.now(UTC):
            course_details["start_date"] = "2020-01-01T00:00:00Z"
            self._post(f"/settings/details/{key}", course_details, "Set course start date")

        advanced = _check(self._get(f"/settings/advanced/{key}"), "Read advanced settings").json()
        modules = advanced["advanced_modules"]["value"]
        missing = [module for module in advanced_modules if module not in modules]
        if missing:
            self._post(
                f"/settings/advanced/{key}",
                {"advanced_modules": {"value": [*modules, *missing]}},
                f"Enable {', '.join(missing)}",
            )

    def create_block(self, parent: str, category: str, display_name: str) -> str:
        """Create a child block and return its usage key."""
        data = {"parent_locator": parent, "category": category, "display_name": display_name}
        # Right after creating a parent, Studio (Tutor dev) can briefly answer 500
        # ItemNotFoundError for it. Retry that case a few times.
        for attempt in range(4):
            response = self.context.request.post(
                f"{self.base}/xblock/", data=data, headers=_csrf_headers(self.context, self.base)
            )
            if response.status != 500 or "ItemNotFoundError" not in response.text() or attempt == 3:
                return _check(response, f"Create {category}").json()["locator"]
            self.context.request.get(f"{self.base}/xblock/{parent}", headers={"Accept": "application/json"})

    # One section > subsection per test session (per course), shared by the units of all tests.
    # Each create makes Studio reindex the course, so fewer blocks keep runs fast.
    _session_subsection: ClassVar[dict[str, str]] = {}

    def create_unit(self, name: str, own_subsection: bool = False) -> str:
        """
        Create a unit and return its usage key.

        Units go in a subsection shared by the whole test session. With ``own_subsection``,
        the unit gets its own section > subsection, named ``"<name> section"`` and
        ``"<name> subsection"`` (e.g. to check subsection completion).
        """
        key = self.settings.course_key
        if own_subsection or key not in self._session_subsection:
            label = name if own_subsection else f"E2E session {datetime.now():%Y-%m-%d %H:%M:%S}"
            section = self.create_block(self.settings.course_usage_key, "chapter", f"{label} section")
            subsection = self.create_block(section, "sequential", f"{label} subsection")
            if own_subsection:
                return self.create_block(subsection, "vertical", name)
            self._session_subsection[key] = subsection
        return self.create_block(self._session_subsection[key], "vertical", name)

    def get_block(self, usage_key: str) -> dict:
        """The block's fields as Studio stores them (``metadata``, ``data``, ...)."""
        return _check(self._get(f"/xblock/{usage_key}"), f"Read {usage_key}").json()

    def update_block(self, usage_key: str, metadata: dict) -> None:
        """Set settings fields on a block (draft; publish the unit to show learners)."""
        self._post(f"/xblock/{usage_key}", {"metadata": metadata}, f"Update {usage_key}")

    def set_fields(self, usage_key: str, data: str | None = None, **metadata) -> None:
        """Set a block's content (``data``: its XML or HTML) and other fields in one save."""
        body: dict = {"metadata": metadata}
        if data is not None:
            body["data"] = data
        self._post(f"/xblock/{usage_key}", body, f"Set {usage_key}")

    def child_keys(self, usage_key: str) -> list[str]:
        """The usage keys of a unit's components, in order."""
        response = _check(self._get(f"/api/contentstore/v1/container/{usage_key}/children"), "Read children")
        return [child["block_id"] for child in response.json()["children"]]

    def olx(self, usage_key: str) -> str:
        """The block's OLX, as Studio serializes it for copy/paste."""
        response = _check(self._get(f"/api/olx-export/v1/xblock/{usage_key}/"), f"Read the OLX of {usage_key}")
        return response.json()["blocks"][usage_key]["olx"]

    def create_video(self, unit: str, display_name: str, **metadata) -> str:
        """Create a Video in ``unit`` with the given fields (e.g. ``youtube_id_1_0``, ``html5_sources``)."""
        usage_key = self.create_block(unit, "video", display_name)
        if metadata:
            self.update_block(usage_key, metadata)
        return usage_key

    def upload_transcript(self, video: str, language: str, path: Path) -> str:
        """
        Upload an SRT transcript to a course Video and return its ``edx_video_id``.

        Course transcripts live in edx-val under the video's ``edx_video_id``. Uploading with
        an empty ID makes Studio create a new one, which orphans earlier transcripts, so this
        always sends the block's current ID.
        """
        edx_video_id = self.get_block(video)["metadata"].get("edx_video_id") or ""
        response = self.context.request.post(
            f"{self.base}/xblock/{video}/handler/studio_transcript/translation",
            multipart={
                "file": {"name": path.name, "mimeType": "application/x-subrip", "buffer": path.read_bytes()},
                "edx_video_id": edx_video_id,
                "language_code": language,
                "new_language_code": language,
            },
            headers=_csrf_headers(self.context, self.base),
        )
        return _check(response, f"Upload {language} transcript").json()["edx_video_id"]

    def upload_transcripts(self, video: str, transcripts: dict[str, Path]) -> None:
        """Upload several transcripts (``{language: path}``) to one Video."""
        for language, path in transcripts.items():
            self.upload_transcript(video, language, path)

    def publish(self, usage_key: str) -> None:
        """Publish a unit (and its components) so learners see the current draft."""
        self._post(f"/xblock/{usage_key}", {"publish": "make_public"}, f"Publish {usage_key}")

    def add_library_block(self, unit: str, library_block: str) -> str:
        """Add a published library block (``lb:...``) to ``unit``; return the course copy's usage key."""
        data = {"parent_locator": unit, "library_content_key": library_block, "category": library_block.split(":")[3]}
        return self._post("/xblock/", data, f"Add {library_block}")["locator"]

    def sync_from_library(self, usage_key: str) -> None:
        """Pull the latest published library version into a course copy (keeps course-side overrides)."""
        self._post(f"/api/contentstore/v2/downstreams/{usage_key}/sync", {}, f"Sync {usage_key}")

    def _wait(self, status_path: str, field: str, done: int, action: str, timeout: float) -> dict:
        """Poll a Studio import/export status URL until ``field`` reaches ``done``; fail on a negative status."""
        deadline = time.monotonic() + timeout
        while True:
            body = _check(self._get(status_path), f"{action} status").json()
            status = body.get(field, 0)
            if status == done:
                return body
            if status < 0:
                raise RuntimeError(f"{action} failed at stage {-status}: {body}")
            if time.monotonic() > deadline:
                raise RuntimeError(f"{action} did not finish in {timeout:.0f} s: {body}")
            time.sleep(2)  # polling a server-side task, not waiting on the UI

    def import_course(self, archive: Path, timeout: float = 600) -> None:
        """Import an OLX ``.tar.gz`` into this course (replacing its content) and wait until it's done."""
        key = self.settings.course_key
        response = self.context.request.post(
            f"{self.base}/import/{key}",
            multipart={
                "course-data": {"name": archive.name, "mimeType": "application/gzip", "buffer": archive.read_bytes()}
            },
            headers=_csrf_headers(self.context, self.base),
            timeout=timeout * 1000,
        )
        _check(response, f"Upload {archive.name}")
        self._wait(f"/import_status/{key}/{archive.name}", "ImportStatus", 4, f"Import into {key}", timeout)

    def export_course(self, destination: Path, timeout: float = 600) -> Path:
        """Export this course as an OLX ``.tar.gz`` to ``destination`` and return it."""
        key = self.settings.course_key
        self._post(f"/export/{key}", {}, f"Start export of {key}")
        output = self._wait(f"/export_status/{key}", "ExportStatus", 3, f"Export of {key}", timeout)["ExportOutput"]
        url = output if output.startswith("http") else f"{self.base}{output}"
        destination.write_bytes(_check(self.context.request.get(url), f"Download export of {key}").body())
        return destination


class LibraryApi:
    """v2 content library endpoints (Studio), used by a context already logged in to Studio."""

    def __init__(self, context: BrowserContext, settings: Settings):
        self.context = context
        self.settings = settings
        self.base = settings.studio_url

    def _send(self, method: str, path: str, action: str, **kwargs) -> APIResponse:
        response = self.context.request.fetch(
            f"{self.base}{path}", method=method, headers=_csrf_headers(self.context, self.base), **kwargs
        )
        return _check(response, action)

    def create_library(self, slug: str, title: str) -> str:
        """Create a library in the course's org and return its key (``lib:ORG:SLUG``)."""
        data = {"org": self.settings.course_org, "slug": slug, "title": title, "description": ""}
        return self._send("POST", "/api/libraries/v2/", "Create library", data=data).json()["id"]

    def create_block(self, library: str, block_type: str, slug: str) -> str:
        """Create a draft block and return its key (``lb:ORG:SLUG:TYPE:ID``)."""
        data = {"block_type": block_type, "definition_id": slug}
        response = self._send("POST", f"/api/libraries/v2/{library}/blocks/", f"Create {block_type}", data=data)
        return response.json()["id"]

    def update_block(self, block: str, metadata: dict) -> None:
        self._send("POST", f"/api/xblock/v2/xblocks/{block}/fields/", f"Update {block}", data={"metadata": metadata})

    def set_fields(self, block: str, data: str | None = None, **metadata) -> None:
        """Set a block's content (``data``) and other fields in one save."""
        body: dict = {"metadata": metadata}
        if data is not None:
            body["data"] = data
        self._send("POST", f"/api/xblock/v2/xblocks/{block}/fields/", f"Set {block}", data=body)

    def olx(self, block: str) -> str:
        response = self.context.request.get(
            f"{self.base}/api/libraries/v2/blocks/{block}/olx/", headers={"Accept": "application/json"}
        )
        return _check(response, f"Read the OLX of {block}").json()["olx"]

    def create_video(self, library: str, slug: str, display_name: str, **metadata) -> str:
        block = self.create_block(library, "video", slug)
        self.update_block(block, {"display_name": display_name, **metadata})
        return block

    def upload_transcript(self, block: str, language: str, path: Path) -> None:
        """Upload an SRT transcript; library transcripts are stored as the block's static assets."""
        # The handler URL carries a short-lived token, so fetch a fresh one for each request.
        handler = self._send(
            "GET", f"/api/xblock/v2/xblocks/{block}/handler_url/studio_transcript/", "Get transcript handler"
        ).json()["handler_url"]
        response = self.context.request.post(
            f"{handler}translation",
            multipart={
                "file": {"name": path.name, "mimeType": "application/x-subrip", "buffer": path.read_bytes()},
                "edx_video_id": "",
                "language_code": language,
                "new_language_code": language,
            },
            headers=_csrf_headers(self.context, self.base),
        )
        _check(response, f"Upload {language} library transcript")

    def upload_transcripts(self, block: str, transcripts: dict[str, Path]) -> None:
        for language, path in transcripts.items():
            self.upload_transcript(block, language, path)

    def publish(self, block: str) -> None:
        self._send("POST", f"/api/libraries/v2/blocks/{block}/publish/", f"Publish {block}")

    def get_block(self, block: str) -> dict:
        response = self.context.request.get(
            f"{self.base}/api/libraries/v2/blocks/{block}/", headers={"Accept": "application/json"}
        )
        return _check(response, f"Read {block}").json()
