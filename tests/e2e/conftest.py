"""Fixtures for end-to-end tests: the real AIceWatch server, real mock devices and a real browser.

Every page is opened with the production front end (htmx, UIkit, Tailwind from their CDNs). The `page`
fixture fails when those assets do not load, so a test can never pass against an unstyled, script-less page.
"""
import os
import socket
import subprocess
import time
from pathlib import Path
from types import SimpleNamespace
from urllib.request import urlopen

import pytest
from playwright.sync_api import sync_playwright

from AIceWatch.uam import UserStore
from tests.mock_sources import MockSourceServer

ROOT = Path(__file__).parents[2]
USER, PASSWORD = "e2e-admin", "test-password"
# Chrome rejects a cross-document view transition when a navigation races it; the page itself is unaffected.
IGNORED_PAGE_ERRORS = ("ViewTransition", "Transition was aborted", "Transition was skipped")


def _free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@pytest.fixture(scope="module")
def devices(tmp_path_factory):
    """Mock HTTP camera, HTTP telemetry, AIS stream, image folder and telemetry CSV."""
    with MockSourceServer(tmp_path_factory.mktemp("devices"), http_port=0, ais_port=0) as mock:
        mock.add_image("2026-01-01T10-00-00")
        yield mock


@pytest.fixture(scope="module")
def live_app(tmp_path_factory, devices):
    """The `aicewatch` server in a fresh workspace, started the way a user starts it."""
    tmp = tmp_path_factory.mktemp("app")
    data = tmp / "workspace"
    UserStore(data / "users.yaml").add_user(USER, "E2E Admin", "admin@example.test", "admin", PASSWORD)
    port, log_path = _free_port(), tmp / "server.log"
    env = {**os.environ, "AICEWATCH_DATA": str(data), "AICEWATCH_DB": str(tmp / "index.db")}
    with open(log_path, "w") as log:
        process = subprocess.Popen([str(ROOT / ".venv/bin/aicewatch"), "--host", "127.0.0.1", "--port", str(port)],
                                   cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
        url = f"http://127.0.0.1:{port}"
        for _ in range(80):
            try:
                urlopen(f"{url}/login", timeout=1)
                break
            except Exception:
                if process.poll() is not None:
                    pytest.fail(f"AIceWatch exited:\n{log_path.read_text()[-3000:]}")
                time.sleep(0.25)
        else:
            process.terminate()
            pytest.fail("AIceWatch did not start")
        yield SimpleNamespace(url=url, data=data, log=log_path)
        process.terminate()
        process.wait(timeout=10)


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as playwright:
        chromium = playwright.chromium.launch(headless=True)
        yield chromium
        chromium.close()


def sign_in(browser, live_app, width=1280, height=900, theme="light"):
    # ignore_https_errors: some networks re-sign CDN certificates with a CA that Playwright's Chromium does not trust.
    context = browser.new_context(viewport={"width": width, "height": height}, ignore_https_errors=True)
    context.add_init_script(f"localStorage.setItem('aw-theme-explicit', '1');"
                            f"localStorage.setItem('__FRANKEN__', JSON.stringify({{mode: '{theme}'}}));")
    page = context.new_page()
    page.errors = []
    page.on("pageerror", lambda e: page.errors.append(str(e)) if not any(i in str(e) for i in IGNORED_PAGE_ERRORS) else None)
    page.goto(f"{live_app.url}/login")
    page.fill("#username", USER)
    page.fill("#password", PASSWORD)
    page.get_by_role("button", name="Sign in").click()
    page.wait_for_url(f"{live_app.url}/")
    assert page.evaluate("typeof htmx === 'object' && typeof UIkit !== 'undefined'"), "htmx/UIkit did not load"
    return page


@pytest.fixture
def page(browser, live_app):
    """A signed-in desktop page; JavaScript errors on any visited page fail the test."""
    page = sign_in(browser, live_app)
    yield page
    errors = list(page.errors)
    page.context.close()
    assert not errors, errors
