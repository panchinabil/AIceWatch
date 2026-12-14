"""Sources page: registration of every concrete source type, validation, live status, edit and removal."""
import shutil

import pytest

from tests.e2e.helpers import confirm_ui, create_cruise, notice, open_register_form, register_source, submit_modal, wait_for

SOURCES = [  # modal, button, field values, type badge, healthy status
    ("camera-modal", "Register camera", lambda d: {"title": "Bow camera", "url": d.camera_url}, "HTTP camera", "Online"),
    ("http-telemetry-modal", "Register source", lambda d: {"title": "Nav feed", "url": d.telemetry_url}, "HTTP telemetry", "Online"),
    ("ais-nmea-modal", "Register source", lambda d: {"title": "AIS receiver", "address": d.ais_address}, "AIS/NMEA", "Online"),
    ("image-archive-modal", "Register source", lambda d: {"title": "Archive images", "path": d.image_folder}, "Image archive", "Accessible"),
    ("watched-image-modal", "Register source", lambda d: {"title": "Incoming images", "path": d.image_folder}, "Watched image folder", "Accessible"),
    ("telemetry-archive-modal", "Register source", lambda d: {"title": "Nav archive", "path": d.telemetry_csv}, "Telemetry archive", "Accessible"),
    ("watched-telemetry-modal", "Register source", lambda d: {"title": "Nav log", "path": d.telemetry_csv}, "Watched telemetry file", "Accessible"),
]


def source_row(page, title):
    return page.locator("tbody tr", has=page.get_by_text(title, exact=True))


def test_every_source_type_registers_with_live_status(page, live_app, devices):
    for modal, button, values, kind, healthy in SOURCES:
        fields = values(devices)
        register_source(page, live_app, modal, fields, button)
        assert f"Registered {fields['title']}." in notice(page)
        row = source_row(page, fields["title"])
        assert row.locator(".aw-badge", has_text=kind).count() == 1
        pill = row.locator(".aw-badge[title^='Checked']")
        if kind == "AIS/NMEA":  # the receiver connects in the background, then the first sentence arrives
            assert wait_for(lambda: page.reload() or source_row(page, fields["title"]).get_by_text("Online").count(), timeout=20)
        else:
            assert pill.inner_text().strip() == healthy


@pytest.mark.parametrize("modal, button, fields, message", [
    ("camera-modal", "Register camera", {"title": "Bad camera", "url": "ftp://camera"}, "http:// or https://"),
    ("http-telemetry-modal", "Register source", {"title": "Bad feed", "url": "not a url"}, "http:// or https://"),
    ("ais-nmea-modal", "Register source", {"title": "Bad AIS", "address": "192.168.1.20"}, "tcp://host:port"),
    ("image-archive-modal", "Register source", {"title": "Bad archive", "path": "/does/not/exist"}, "not a directory"),
])
def test_invalid_addresses_keep_the_form_open_with_a_reason(page, live_app, modal, button, fields, message):
    open_register_form(page, live_app, modal)
    submit_modal(page, modal, button, fields)
    alert = page.locator(f"#{modal} [role=alert]")
    alert.wait_for()
    assert message in alert.inner_text()
    page.goto(f"{live_app.url}/sources")
    assert source_row(page, fields["title"]).count() == 0


def test_device_failure_shows_offline_with_reason(page, live_app, devices):
    register_source(page, live_app, "camera-modal", {"title": "Flaky camera", "url": devices.camera_url}, "Register camera")
    devices.camera_fail = True
    try:
        page.reload()
        pill = source_row(page, "Flaky camera").locator(".aw-badge[title^='Checked']")
        assert pill.inner_text().strip() == "Offline"
        assert "did not return a snapshot" in pill.get_attribute("title")
    finally:
        devices.camera_fail = False


def test_missing_folder_and_file_show_inaccessible_with_reason(page, live_app, devices, tmp_path):
    folder, log = tmp_path / "usb-images", tmp_path / "usb-nav.csv"
    shutil.copytree(devices.image_folder, folder)
    shutil.copy(devices.telemetry_csv, log)
    register_source(page, live_app, "image-archive-modal", {"title": "USB images", "path": folder})
    register_source(page, live_app, "telemetry-archive-modal", {"title": "USB nav log", "path": log})

    def pill(title):
        return source_row(page, title).locator(".aw-badge[title^='Checked']")

    assert pill("USB images").inner_text().strip() == "Accessible" and pill("USB nav log").inner_text().strip() == "Accessible"
    folder.rename(tmp_path / "unplugged")
    log.rename(tmp_path / "unplugged.csv")
    page.reload()
    assert pill("USB images").inner_text().strip() == "Inaccessible"
    assert f"{folder} is not an accessible directory." in pill("USB images").get_attribute("title")
    assert pill("USB nav log").inner_text().strip() == "Inaccessible"
    assert f"{log} is not an accessible file." in pill("USB nav log").get_attribute("title")
    (tmp_path / "unplugged").rename(folder)
    page.reload()
    assert pill("USB images").inner_text().strip() == "Accessible", "the status follows the folder when it comes back"


def test_edit_blocked_removal_and_removal(page, live_app, devices):
    register_source(page, live_app, "camera-modal", {"title": "Mast camera", "url": devices.camera_url}, "Register camera")
    def act(title, action):
        page.goto(f"{live_app.url}/sources")
        source_row(page, title).locator("summary").click()
        page.locator(".aw-overflow-menu-items :is(a, button):visible", has_text=action).click()

    act("Mast camera", "Edit")
    page.locator("#source-edit-form").wait_for(state="visible")
    page.fill("#source-edit-form [name=description]", "Looks forward from the mast")
    with page.expect_navigation():
        page.locator("#source-edit-modal").get_by_role("button", name="Save changes").click()
    assert "Looks forward from the mast" in source_row(page, "Mast camera").inner_text()

    create_cruise(page, live_app, "uses-mast", "Mast camera · HTTP camera")
    page.goto(f"{live_app.url}/sources")
    source_row(page, "Mast camera").locator("summary").click()
    hint = page.locator(".aw-overflow-menu-items .aw-disabled-hint:visible")
    assert hint.locator("button").is_disabled(), "a source a cruise uses cannot be removed"
    assert hint.get_attribute("title") == "Used by uses-mast: remove it from their acquisitions first."

    page.goto(f"{live_app.url}/cruise/uses-mast")
    page.get_by_role("button", name="Remove").first.click()
    with page.expect_navigation():
        confirm_ui(page)
    act("Mast camera", "Remove")
    with page.expect_navigation():
        confirm_ui(page)
    assert "Removed Mast camera." in notice(page)
    assert source_row(page, "Mast camera").count() == 0
