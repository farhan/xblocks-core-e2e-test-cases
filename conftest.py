"""
Fixtures for the e2e suite: tests against a real Open edX stack (e.g. tutor dev).

- Each role (staff, learner) logs in once per session through the API; the
  cookies are saved as Playwright storage state and reused by every test.
- The course from ``.env`` is created and prepared once per session.
- Tests get pages from pytest-playwright's ``new_context``, so ``--tracing``,
  ``--video`` and ``--screenshot`` apply to them.
"""

import pytest
from playwright.sync_api import Browser, BrowserContext, Page, expect

from api.openedx import StudioApi, enroll, login, login_studio, set_language
from config import AUTH_DIR, Settings
from media import serve_media

# Tutor dev shows the Django Debug Toolbar, which covers controls inside Studio/LMS iframes.
# Init scripts run in every frame, so this hides it everywhere. It's a no-op where it's absent.
HIDE_DEBUG_TOOLBAR = """
document.addEventListener('DOMContentLoaded', () => {
  const style = document.createElement('style');
  style.textContent = '#djDebug { display: none !important; }';
  document.head.appendChild(style);
});
"""


# Block types the tests use that must be in Advanced Settings → Advanced Module List.
ADVANCED_MODULES = ("word_cloud", "annotatable")


@pytest.fixture(scope="session")
def browser_context_args(browser_context_args):
    return {**browser_context_args, "viewport": {"width": 1400, "height": 1000}}


@pytest.fixture(scope="session")
def settings() -> Settings:
    settings = Settings.from_env()
    expect.set_options(timeout=settings.timeout_ms)
    return settings


def prepare_context(context: BrowserContext, settings: Settings) -> BrowserContext:
    """Timeouts, the hidden debug toolbar and local media for a new browser context."""
    context.set_default_timeout(settings.timeout_ms)
    context.add_init_script(HIDE_DEBUG_TOOLBAR)
    serve_media(context)
    return context


@pytest.fixture(scope="session")
def staff_storage_state(browser: Browser, settings: Settings) -> str:
    """Log in as staff (LMS and Studio) and make sure the course is ready."""
    context = prepare_context(browser.new_context(), settings)
    login(context, settings, settings.staff)
    login_studio(context, settings)
    StudioApi(context, settings).ensure_course(ADVANCED_MODULES)
    path = AUTH_DIR / "staff.json"
    context.storage_state(path=path)
    context.close()
    return str(path)


@pytest.fixture(scope="session")
def learner_storage_state(browser: Browser, settings: Settings, staff_storage_state: str) -> str:
    """Log in as the learner and enroll in the course (which the staff fixture created)."""
    context = prepare_context(browser.new_context(), settings)
    login(context, settings, settings.learner)
    enroll(context, settings)
    # The learner's account language can be anything (e.g. Ukrainian); the tests match English text.
    set_language(context, settings, settings.learner, "en")
    path = AUTH_DIR / "learner.json"
    context.storage_state(path=path)
    context.close()
    return str(path)


@pytest.fixture
def staff_page(new_context, settings: Settings, staff_storage_state: str) -> Page:
    return prepare_context(new_context(storage_state=staff_storage_state), settings).new_page()


@pytest.fixture
def learner_page(new_context, settings: Settings, learner_storage_state: str) -> Page:
    return prepare_context(new_context(storage_state=learner_storage_state), settings).new_page()


@pytest.fixture
def studio_api(staff_page: Page, settings: Settings) -> StudioApi:
    return StudioApi(staff_page.context, settings)
