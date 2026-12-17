"""
Local test media, served to the browser through a Playwright route.

Video blocks point at ``MEDIA_URL`` (a host that doesn't exist); every browser context
answers those requests from ``assets/media/`` (built by ``scripts/make_media.sh``). Tests
then need no outside video hosts, and the files are always the same.
"""

import mimetypes
import re
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import BrowserContext, Route

MEDIA_URL = "https://media.e2e.test"
MEDIA_DIR = Path(__file__).resolve().parent / "assets" / "media"

# URL of each local clip, by format.
CLIPS = {
    "mp4": f"{MEDIA_URL}/clip.mp4",
    "webm": f"{MEDIA_URL}/clip.webm",
    "hls": f"{MEDIA_URL}/hls/clip.m3u8",
}

CONTENT_TYPES = {
    ".mp4": "video/mp4",
    ".webm": "video/webm",
    ".m3u8": "application/vnd.apple.mpegurl",
    ".ts": "video/mp2t",
}

# The LMS player (hls.js) fetches with XHR from another origin, so answers need CORS headers.
CORS = {"Access-Control-Allow-Origin": "*", "Access-Control-Expose-Headers": "Content-Length, Content-Range"}


def _handle(route: Route) -> None:
    path = (MEDIA_DIR / urlparse(route.request.url).path.lstrip("/")).resolve()
    if not path.is_file() or MEDIA_DIR not in path.parents:
        route.fulfill(status=404, headers=CORS, body="Not found")
        return

    body = path.read_bytes()
    headers = {
        **CORS,
        "Accept-Ranges": "bytes",
        "Content-Type": CONTENT_TYPES.get(path.suffix) or mimetypes.guess_type(path)[0] or "application/octet-stream",
    }
    # Browsers request media in byte ranges; answer them, or seeking can fail.
    match = re.fullmatch(r"bytes=(\d*)-(\d*)", route.request.headers.get("range", ""))
    if match and (match[1] or match[2]):
        if match[1]:
            start = int(match[1])
            end = min(int(match[2]), len(body) - 1) if match[2] else len(body) - 1
        else:  # suffix range: the last N bytes
            start, end = max(len(body) - int(match[2]), 0), len(body) - 1
        headers["Content-Range"] = f"bytes {start}-{end}/{len(body)}"
        route.fulfill(status=206, headers=headers, body=body[start : end + 1])
        return
    route.fulfill(status=200, headers=headers, body=body)


def serve_media(context: BrowserContext) -> None:
    """Answer requests to ``MEDIA_URL`` from ``assets/media/`` in every page of ``context``."""
    context.route(f"{MEDIA_URL}/**", _handle)
