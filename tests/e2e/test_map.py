"""The map: choosing cruises, colouring by ice concentration, and the card shown on a point."""
import base64
import io
import json
import pytest
from PIL import Image
from playwright.sync_api import expect

from tests.e2e.conftest import sign_in
from tests.e2e.helpers import create_cruise, open_acquisition, register_source, run

CRUISES = {"north-leg": (78.2, 15.0), "south-leg": (76.5, 14.0)}


@pytest.fixture(scope="module")
def cruises(browser, live_app, tmp_path_factory):
    """Two cruises of two images each, positioned by a navigation log."""
    page = sign_in(browser, live_app)
    for name, (lat, lon) in CRUISES.items():
        folder = tmp_path_factory.mktemp(name)
        (folder / "images").mkdir()
        for minute in (0, 1):
            Image.new("RGB", (64, 48), (90, 120, 160)).save(folder / "images" / f"2026-01-01T10-0{minute}-00.jpg")
        (folder / "nav.csv").write_text("timestamp,lat,lon\n" + "".join(f"2026-01-01T10:0{m}:00,{lat + m / 10},{lon}\n" for m in (0, 1)))
        register_source(page, live_app, "image-archive-modal", {"title": f"{name} images", "path": folder / "images"})
        register_source(page, live_app, "telemetry-archive-modal", {"title": f"{name} log", "path": folder / "nav.csv"})
        create_cruise(page, live_app, name, f"{name} images · Image archive", f"{name} log · Telemetry archive")
        run(page, "Import all")
    page.request.post(f"{live_app.url}/api/params/north-leg/2026-01-01T10-00-00", form={"total_ice_conc": "8"})
    buf = io.BytesIO()
    Image.new("L", (64, 48), 255).save(buf, format="PNG")
    page.request.post(f"{live_app.url}/api/persist/north-leg/2026-01-01T10-00-00",
                      data=json.dumps({"instances": [{"mask": base64.b64encode(buf.getvalue()).decode(), "class_name": "Ice"}]}),
                      headers={"Content-Type": "application/json"})
    page.context.close()
    return list(CRUISES)


def shown(page):
    return page.evaluate("[...document.querySelectorAll('.aw-map-dots a[data-cruise]')].filter(a => getComputedStyle(a).display !== 'none').map(a => a.dataset.cruise)")


def test_the_map_shows_the_cruises_chosen(page, live_app, cruises):
    page.goto(f"{live_app.url}/map")
    assert sorted(shown(page)) == ["north-leg"] * 2 + ["south-leg"] * 2
    page.locator("#map-cruises .aw-check-summary").click()
    page.locator("#map-cruises .aw-check-option", has_text="south-leg").locator("input").uncheck()
    assert shown(page) == ["north-leg"] * 2
    assert "cruise=north-leg" in page.url, "the choice is kept in the address"
    assert page.locator("#map-cruises .aw-check-summary-text").inner_text() == "north-leg"
    page.locator("#map-cruises .aw-check-all input").check()
    assert len(shown(page)) == 4 and page.locator("#map-cruises .aw-check-summary-text").inner_text() == "All cruises"


def test_points_can_be_coloured_by_ice_concentration(page, live_app, cruises):
    page.goto(f"{live_app.url}/map")
    page.locator("input[name=colour][value=concentration]").check()
    fills = page.evaluate("Object.fromEntries([...document.querySelectorAll('.aw-map-dots a')].map(a => [a.getAttribute('href'), a.querySelector('circle').getAttribute('fill')]))")
    assert fills["/observe/north-leg/2026-01-01T10-00-00"] == "#ff7d07", "8/10 is orange on ice charts"
    assert fills["/observe/south-leg/2026-01-01T10-00-00"] == "#9ca3af", "no concentration: grey"
    expect(page.locator(".aw-map-legend-concentration")).to_be_visible()
    assert "colour=concentration" in page.url
    page.locator("input[name=colour][value=annotation]").check()
    assert page.locator('.aw-map-dots a[href="/observe/north-leg/2026-01-01T10-00-00"] circle').get_attribute("fill") == "#16a34a"
    page.locator("input[name=colour][value=icewatch]").check()
    assert page.locator('.aw-map-dots a[href="/observe/north-leg/2026-01-01T10-00-00"] circle').get_attribute("fill") == "#2563eb"


def test_resting_on_a_point_shows_its_card(page, live_app, cruises):
    page.goto(f"{live_app.url}/map")
    page.locator('.aw-map-dots a[href="/observe/north-leg/2026-01-01T10-00-00"] circle').hover()
    card = page.locator("#aw-map-card")
    expect(card).to_be_visible()
    assert "north-leg · 2026-01-01T10-00-00" in card.inner_text() and "Ice 8/10" in card.inner_text()
    assert card.locator("img").get_attribute("src") == "/api/image/north-leg/2026-01-01T10-00-00?max=320"


def test_time_dates_and_presets_filter_missing_and_old_observations(page, live_app, cruises):
    page.goto(f"{live_app.url}/map")
    assert not page.locator("#map-start").is_visible(), "dates show only for Custom"
    page.locator("input[name=preset][value=custom]").check()
    page.locator("#map-start").fill("2026-01-02")
    page.locator("#map-end").fill("2026-01-02")
    assert shown(page) == []
    assert "start=2026-01-02" in page.url
    page.locator("#map-start").fill("")
    page.locator("#map-end").fill("")
    page.locator("input[name=preset][value=\"24h\"]").check()
    assert not page.locator("#map-start").is_visible()
    assert shown(page) == []
    page.locator("input[name=preset][value=all]").check()
    assert len(shown(page)) == 4
