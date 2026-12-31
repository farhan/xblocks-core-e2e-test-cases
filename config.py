"""
Settings for the e2e tests, read from environment variables.

Values come from ``.env`` in the repository root (git-ignored) when present; real
environment variables take precedence. See ``.env.example`` for the full list.
"""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent
# Runs that share this folder overwrite each other's saved logins; give each parallel run its own.
AUTH_DIR = Path(os.environ.get("E2E_AUTH_DIR") or ROOT_DIR / ".auth")


def _required(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"Missing required setting {name}. Copy .env.example to .env and fill it in.")
    return value


@dataclass(frozen=True)
class User:
    username: str
    password: str


@dataclass(frozen=True)
class Settings:
    lms_url: str
    studio_url: str
    authoring_mfe_url: str
    staff: User
    learner: User
    course_org: str
    course_number: str
    course_run: str
    course_name: str
    timeout_ms: int

    @property
    def course_key(self) -> str:
        return f"course-v1:{self.course_org}+{self.course_number}+{self.course_run}"

    @property
    def course_usage_key(self) -> str:
        return f"block-v1:{self.course_org}+{self.course_number}+{self.course_run}+type@course+block@course"

    @classmethod
    def from_env(cls) -> "Settings":
        load_dotenv(ROOT_DIR / ".env", override=False)
        return cls(
            lms_url=_required("LMS_URL").rstrip("/"),
            studio_url=_required("STUDIO_URL").rstrip("/"),
            authoring_mfe_url=_required("AUTHORING_MFE_URL").rstrip("/"),
            staff=User(_required("STAFF_USERNAME"), _required("STAFF_PASSWORD")),
            learner=User(_required("LEARNER_USERNAME"), _required("LEARNER_PASSWORD")),
            course_org=_required("COURSE_ORG"),
            course_number=_required("COURSE_NUMBER"),
            course_run=_required("COURSE_RUN"),
            course_name=_required("COURSE_NAME"),
            timeout_ms=int(os.environ.get("E2E_TIMEOUT_MS", "30000")),
        )
