"""
HTTP helpers for test setup (login, course, units, enrollment).

Setup goes through the APIs instead of the UI: it is faster, more reliable,
and keeps each test focused on the flow it actually checks. All calls use the
browser context's request client, so cookies are shared with its pages.
"""

from collections.abc import Iterable
from datetime import UTC, datetime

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
    """Studio has its own session, created by SSO through the LMS."""
    page = context.new_page()
    page.goto(f"{settings.studio_url}/login/")
    page.wait_for_url(f"{settings.authoring_mfe_url}/**")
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
        return self._post("/xblock/", data, f"Create {category}")["locator"]

    def create_unit(self, name: str) -> str:
        """Create section > subsection > unit and return the unit's usage key."""
        section = self.create_block(self.settings.course_usage_key, "chapter", f"{name} section")
        subsection = self.create_block(section, "sequential", f"{name} subsection")
        return self.create_block(subsection, "vertical", name)
