"""Cruise acquisition through the real UI: the bar's controls, their settings, telemetry matching, the scheduler and isolation."""
import re

import yaml

from tests.e2e.helpers import (confirm_ui, add_acquisition, add_menu_items, bar, create_cruise, flip, notice, open_acquisition, register_source, rows,
                               run, save_acquisition, switch, wait_for)

CAMERA, FEED = "Acq camera · HTTP camera", "Acq feed · HTTP telemetry"
ARCHIVE, FOLDER, NAV = "Acq archive · Image archive", "Acq incoming · Watched image folder", "Acq nav archive · Telemetry archive"


def ensure_sources(page, app, devices):
    page.goto(f"{app.url}/sources")
    if page.get_by_text("Acq camera", exact=True).count():
        return
    register_source(page, app, "camera-modal", {"title": "Acq camera", "url": devices.camera_url}, "Register camera")
    register_source(page, app, "http-telemetry-modal", {"title": "Acq feed", "url": devices.telemetry_url})
    register_source(page, app, "image-archive-modal", {"title": "Acq archive", "path": devices.image_folder})
    register_source(page, app, "watched-image-modal", {"title": "Acq incoming", "path": devices.image_folder})
    register_source(page, app, "telemetry-archive-modal", {"title": "Acq nav archive", "path": devices.telemetry_csv})


def stored(app, cruise):
    """(kind, id) of every stored acquisition of `cruise`."""
    registry = yaml.safe_load((app.data / "acquisitions.yaml").read_text()) or {}
    return sorted((kind, a["id"]) for kind, items in registry.items() for a in items or [] if a["cruise"] == cruise)


def menu_labels(page):
    labels = [t.strip() for t in add_menu_items(page).all_inner_texts()]
    page.locator("#acquisition-bar summary[aria-label='Add acquisition']").click()
    return labels


def test_a_camera_cruise_shows_its_acquisitions_as_controls(page, live_app, devices):
    ensure_sources(page, live_app, devices)
    create_cruise(page, live_app, "controls", CAMERA, FEED)
    assert notice(page) == "Registered controls. Press Capture now, or switch on Capture every 30 s."
    controls = page.locator("#acquisition-bar")
    assert controls.get_by_role("button", name="Capture now", exact=True).is_visible()
    assert controls.get_by_role("button", name="Capture now options", exact=True).is_visible()
    assert switch(page, "Capture every 30 s").get_attribute("aria-checked") == "false"
    assert "Acq camera → Acq feed Capture now Capture every 30 s Off" in bar(page)
    assert controls.get_by_role("button", name=re.compile("Settings|Run now|Start")).count() == 0
    assert [kind for kind, _ in stored(live_app, "controls")] == ["create_every", "create_now"]
    assert all(i.startswith("urn:aicewatch:acquisition:controls:") for _, i in stored(live_app, "controls"))


def test_capture_now_attaches_live_telemetry(page, live_app, devices):
    ensure_sources(page, live_app, devices)
    create_cruise(page, live_app, "capture", CAMERA, FEED)
    run(page, "Capture now")
    assert "Captured" in notice(page) and "Position attached." in notice(page)
    assert rows(page)[0][2] == "78.2232, 15.6469"


def test_import_all_reports_counts_and_matches_archive_times(page, live_app, devices):
    ensure_sources(page, live_app, devices)
    create_cruise(page, live_app, "import", ARCHIVE, NAV)
    assert notice(page) == "Registered import. Press Import all."
    assert page.locator("#acquisition-bar").get_by_role("switch").count() == 0
    run(page, "Import all")
    assert notice(page).startswith("Imported 1 new image.") and "Position attached." in notice(page)
    assert rows(page)[0][1:3] == ["2026-01-01 10:00:00", "78.2232, 15.6469"]
    run(page, "Import all")
    assert notice(page).startswith("No new images")


def test_live_camera_with_old_archive_gets_no_position(page, live_app, devices):
    ensure_sources(page, live_app, devices)
    create_cruise(page, live_app, "stale-archive", CAMERA, NAV)
    run(page, "Capture now")
    assert "0 of 1 got a position" in notice(page)
    assert rows(page)[0][2] == "—"


def test_options_show_and_change_the_current_settings(page, live_app, devices):
    ensure_sources(page, live_app, devices)
    create_cruise(page, live_app, "options", CAMERA, FEED)
    form = open_acquisition(page, "Capture now")
    assert page.locator("#acquisition-modal .aw-modal-heading h2").inner_text() == "Capture now"
    assert form.locator("#image_source_id select option:checked").inner_text() == CAMERA
    assert form.locator("#telemetry_source_id select option:checked").inner_text() == FEED
    assert form.locator("[name=interval_s]").count() == 0
    save_acquisition(page, telemetry_source_id="No telemetry")
    assert notice(page) == "Saved Capture now."
    form = open_acquisition(page, "Capture now")
    assert form.locator("#telemetry_source_id select option:checked").inner_text() == "No telemetry"
    page.locator("#acquisition-modal").get_by_role("button", name="Cancel").click()

    form = open_acquisition(page, "Capture every 30 s")
    assert form.locator("[name=interval_s]").input_value() == "30"
    assert form.locator("[name=start_at]").input_value() == "", "a start time that has passed is shown as if it were still ahead"
    assert form.locator(".aw-acq-form-status").inner_text().strip() == "Off"
    save_acquisition(page, interval_s=120)
    assert switch(page, "Capture every 2 min").get_attribute("aria-checked") == "false"


def test_archive_fields_share_spacing_and_explain_name_matching(page, live_app, devices):
    ensure_sources(page, live_app, devices)
    create_cruise(page, live_app, "field-spacing", ARCHIVE, NAV)
    form = open_acquisition(page, "Import all")
    assert form.locator(".aw-form-section-title").all_inner_texts()[:2] == ["Sources", "Associated inputs"]
    assert page.locator("#acquisition-modal .aw-modal-dialog").bounding_box()["width"] > 700
    assert "Archive inputs match by exact file name: 001.jpg matches 001.png, 001.txt and 001.jpg" in form.inner_text()
    gaps = form.evaluate("""f => ['image_source_id', 'telemetry_source_id'].map(id => {
        const input = f.querySelector('#' + id), field = input.closest('.aw-field'), label = field.querySelector('.uk-form-label');
        return Math.round(input.getBoundingClientRect().top - label.getBoundingClientRect().bottom);
    })""")
    assert gaps[0] == gaps[1], gaps
    page.locator("#acquisition-modal").get_by_role("button", name="Cancel").click()


def test_an_interval_below_two_seconds_keeps_the_dialog_open(page, live_app, devices):
    ensure_sources(page, live_app, devices)
    create_cruise(page, live_app, "too-fast", CAMERA)
    form = open_acquisition(page, "Capture every 30 s")
    form.locator("[name=interval_s]").fill("1")
    url = page.url
    page.locator("#acquisition-modal").get_by_role("button", name="Save", exact=True).click()
    page.wait_for_timeout(400)
    assert page.locator("#acquisition-modal.uk-open").is_visible() and page.url == url
    assert form.locator("[name=interval_s]").evaluate("e => e.validity.rangeUnderflow")


def test_remove_an_acquisition_and_add_it_back(page, live_app, devices):
    ensure_sources(page, live_app, devices)
    create_cruise(page, live_app, "re-add", CAMERA)
    open_acquisition(page, "Capture now")
    page.locator("#acquisition-modal").get_by_role("button", name="Remove").click()
    with page.expect_navigation():
        confirm_ui(page)
    assert notice(page) == "Removed Capture now. The observations it created are kept."
    assert page.locator("#acquisition-bar").get_by_role("button", name="Capture now", exact=True).count() == 0
    assert [kind for kind, _ in stored(live_app, "re-add")] == ["create_every"]
    add_acquisition(page, "Capture now")
    assert page.locator("#acquisition-modal .aw-modal-heading h2").inner_text() == "Capture now"
    save_acquisition(page, button="Add")
    assert notice(page) == "Added Capture now."
    run(page, "Capture now")
    assert notice(page).startswith("Captured")


def test_the_add_menu_offers_only_sources_not_yet_used_that_way(page, live_app, devices):
    ensure_sources(page, live_app, devices)
    create_cruise(page, live_app, "mixed", CAMERA, FEED)
    assert menu_labels(page) == ["Import all", "Watch folder", "Register a source"]
    form = add_acquisition(page, "Import all")
    assert form.locator("#telemetry_source_id select option:checked").inner_text() == FEED, "a new acquisition should default to the cruise's telemetry"
    save_acquisition(page, button="Add", telemetry_source_id=NAV)
    assert notice(page) == "Added Import all."
    assert menu_labels(page) == ["Watch folder", "Register a source"]
    run(page, "Import all")
    assert notice(page).startswith("Imported") and "Position attached" in notice(page)
    assert "Capture now Import all Capture every 30 s Off" in bar(page)


def test_capture_every_runs_on_schedule_until_switched_off(page, live_app, devices):
    ensure_sources(page, live_app, devices)
    create_cruise(page, live_app, "every", CAMERA, FEED)
    open_acquisition(page, "Capture every 30 s")
    save_acquisition(page, interval_s=2)
    flip(page, "Capture every 2 s")
    assert notice(page) == "Switched on Capture every 2 s."
    assert switch(page, "Capture every 2 s").get_attribute("aria-checked") == "true"
    assert wait_for(lambda: "new observation" in bar(page), timeout=20), bar(page)
    assert re.search(r"Capture every 2 s (Active|Running)", bar(page)), bar(page)
    flip(page, "Capture every 2 s")
    assert "Capture every 2 s Off" in bar(page)
    page.wait_for_timeout(1500)  # a trigger already running when it was switched off may still finish
    page.reload()
    count = len(rows(page))
    assert count >= 1 and all(r[2] == "78.2232, 15.6469" for r in rows(page))
    page.wait_for_timeout(4500)
    page.reload()
    assert len(rows(page)) == count, "a switched-off acquisition kept capturing"


def test_watch_folder_picks_up_new_files(page, live_app, devices):
    ensure_sources(page, live_app, devices)
    create_cruise(page, live_app, "watch", FOLDER)
    assert notice(page) == "Registered watch. Switch on Watch folder every 30 s to start."
    open_acquisition(page, "Watch folder every 30 s")
    save_acquisition(page, interval_s=2)
    flip(page, "Watch folder every 2 s")
    assert wait_for(lambda: page.reload() or len(rows(page)) >= 1, timeout=15)
    before = len(rows(page))
    devices.add_image()
    assert wait_for(lambda: page.reload() or len(rows(page)) == before + 1, timeout=15)
    flip(page, "Watch folder every 2 s")


def test_the_switch_works_from_the_keyboard(page, live_app, devices):
    ensure_sources(page, live_app, devices)
    create_cruise(page, live_app, "keys", ARCHIVE)
    add_acquisition(page, "Watch folder")
    save_acquisition(page, button="Add", interval_s=600)
    for key, state in (("Space", "true"), ("Enter", "false")):
        switch(page, "Watch folder every 10 min").focus()
        with page.expect_navigation():
            page.keyboard.press(key)
        assert switch(page, "Watch folder every 10 min").get_attribute("aria-checked") == state


def test_the_cruise_list_summarises_acquisitions(page, live_app, devices):
    ensure_sources(page, live_app, devices)
    create_cruise(page, live_app, "summary", CAMERA, FEED)
    open_acquisition(page, "Capture every 30 s")
    save_acquisition(page, interval_s=600)
    flip(page, "Capture every 10 min")
    page.goto(live_app.url)
    card = page.locator(".aw-cruise-card").filter(has=page.get_by_role("heading", name="summary", exact=True))
    assert "Acq camera → Acq feed" in card.inner_text()
    assert card.locator(".aw-acq-badges .aw-badge").all_inner_texts() == ["Capture now", "Capture every 10 min"]
    assert re.search(r"· (Active|Running)$", card.locator(".aw-badge", has_text="Capture every").get_attribute("title"))
    page.goto(f"{live_app.url}/cruise/summary")
    flip(page, "Capture every 10 min")


def test_cruises_have_their_own_acquisitions(page, live_app, devices):
    ensure_sources(page, live_app, devices)
    create_cruise(page, live_app, "twin-a", CAMERA)
    create_cruise(page, live_app, "twin-b", CAMERA)
    open_acquisition(page, "Capture every 30 s")
    save_acquisition(page, interval_s=60)
    assert switch(page, "Capture every 60 s").is_visible()
    page.goto(f"{live_app.url}/cruise/twin-a")
    assert switch(page, "Capture every 30 s").is_visible()
    a, b = stored(live_app, "twin-a"), stored(live_app, "twin-b")
    assert len(a) == len(b) == 2 and not {i for _, i in a} & {i for _, i in b}


def test_removing_a_cruise_removes_its_acquisitions(page, live_app, devices):
    ensure_sources(page, live_app, devices)
    create_cruise(page, live_app, "short-lived", CAMERA)
    assert len(stored(live_app, "short-lived")) == 2
    page.get_by_role("button", name="Remove").first.click()
    with page.expect_navigation():
        confirm_ui(page)
    assert stored(live_app, "short-lived") == []


def test_a_cruise_without_acquisitions_offers_to_add_one(page, live_app, devices):
    ensure_sources(page, live_app, devices)
    create_cruise(page, live_app, "bare", CAMERA)
    path = live_app.data / "acquisitions.yaml"
    registry = yaml.safe_load(path.read_text())
    path.write_text(yaml.safe_dump({kind: [a for a in items or [] if a["cruise"] != "bare"] for kind, items in registry.items()}))
    page.goto(f"{live_app.url}/cruise/bare")
    assert "No acquisitions yet" in bar(page)
    add_acquisition(page, "Capture now")
    save_acquisition(page, button="Add")
    run(page, "Capture now")
    assert notice(page).startswith("Captured")
