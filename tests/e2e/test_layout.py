from playwright.sync_api import expect
"""Look and feel: navigation, form controls, tables, menus and themes at real viewport sizes."""
import re
import time

import pytest

from tests.e2e.conftest import sign_in
from tests.e2e.helpers import create_cruise, register_source, rows, run


@pytest.fixture(scope="module")
def cruise(browser, live_app, devices):
    """A cruise with one observation, shared by the layout checks."""
    page = sign_in(browser, live_app)
    register_source(page, live_app, "camera-modal", {"title": "Layout camera", "url": devices.camera_url}, "Register camera")
    create_cruise(page, live_app, "layout", "Layout camera · HTTP camera")
    run(page, "Capture now")
    page.context.close()
    return "layout"


@pytest.mark.parametrize("width", [1024, 1180, 1280, 1366, 1600])
def test_navigation_fits_without_hidden_items(browser, live_app, width):
    page = sign_in(browser, live_app, width=width)
    nav = page.evaluate("() => { const bar = document.querySelector('.aw-nav'), n = document.querySelector('.aw-nav-links'); return [n.scrollWidth, n.clientWidth, bar.getBoundingClientRect().width, document.documentElement.clientWidth]; }")
    page.context.close()
    assert nav[0] <= nav[1], f"navigation overflows at {width}px: {nav}"
    assert abs(nav[2] - nav[3]) <= 1, f"header surface does not span the viewport at {width}px: {nav}"


def test_form_fields_share_one_label_and_control_style(page, live_app):
    page.get_by_role("button", name="New cruise").click()
    page.locator("#cruise-form").wait_for(state="visible")
    styles = page.evaluate("""() => {
        const f = document.querySelector('#cruise-form'), name = f.querySelector('#name'), select = f.querySelector('#image_source_id .aw-select-button');
        const labels = [...f.querySelectorAll(':scope .uk-form-label')].map(l => [l.tagName, getComputedStyle(l).borderTopWidth, getComputedStyle(l).fontSize]);
        return {labels, input: [getComputedStyle(name).height, getComputedStyle(name).fontSize], select: [getComputedStyle(select).height, getComputedStyle(select).fontSize]};
    }""")
    assert {tuple(label) for label in styles["labels"]} == {tuple(styles["labels"][0])}, styles["labels"]
    assert styles["labels"][0][:2] == ["LABEL", "0px"]
    assert styles["select"] == styles["input"]


def test_modal_has_one_close_path_and_spaced_actions(page):
    page.get_by_role("button", name="New cruise").click()
    modal = page.locator("#cruise-modal")
    modal.locator("#cruise-form").wait_for(state="visible")
    assert modal.locator(".uk-modal-close, [aria-label=Close]").count() == 0
    cancel, register = modal.get_by_role("button", name="Cancel").bounding_box(), modal.get_by_role("button", name="Register cruise").bounding_box()
    assert register["x"] - (cancel["x"] + cancel["width"]) >= 8
    backdrop = page.evaluate("() => getComputedStyle(document.querySelector('#cruise-modal')).backgroundColor")
    assert backdrop.startswith("rgba") and float(backdrop.rstrip(")").split(",")[-1]) < 0.6, backdrop


def test_row_menu_opens_without_leaving_the_cruise(page, live_app, cruise):
    page.goto(f"{live_app.url}/cruise/{cruise}")
    page.locator(".aw-table-scroll tbody tr").first.locator("summary").click()
    remove = page.locator(".aw-overflow-menu-items :is(a, button):visible", has_text="Remove")
    remove.wait_for()
    assert page.url.endswith(f"/cruise/{cruise}")


def test_split_button_halves_touch(page, live_app, cruise):
    page.goto(f"{live_app.url}/cruise/{cruise}")
    main = page.get_by_role("button", name="Capture now", exact=True).bounding_box()
    options = page.get_by_role("button", name="Capture now options", exact=True).bounding_box()
    assert abs(options["x"] - (main["x"] + main["width"])) <= 1 and options["y"] == main["y"], (main, options)


def test_acquisition_controls_take_full_rows_on_phones(browser, live_app, cruise):
    page = sign_in(browser, live_app, width=375)
    page.goto(f"{live_app.url}/cruise/{cruise}")
    boxes = page.evaluate("""() => { const bar = document.querySelector('#acquisition-bar'), box = e => e.getBoundingClientRect(), cs = getComputedStyle(bar);
        const head = box(bar.querySelector('.aw-acq-head')), add = box(bar.querySelector('.aw-acq-end'));
        return {inner: box(bar).width - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight) - 2 * parseFloat(cs.borderLeftWidth),
                controls: [...bar.querySelectorAll(':scope > .aw-splitbtn, :scope > .aw-acq-chip')].map(e => box(e).width),
                addBesideHeading: add.top + add.height / 2 >= head.top && add.top + add.height / 2 <= head.bottom}; }""")
    page.context.close()
    assert len(boxes["controls"]) == 2 and all(abs(width - boxes["inner"]) <= 1 for width in boxes["controls"]), boxes
    assert boxes["addBesideHeading"], boxes


@pytest.mark.parametrize("path", ["/", "/sources", "/cruise/layout"])
@pytest.mark.parametrize("width, theme", [(375, "light"), (768, "light"), (1280, "dark"), (375, "dark")])
def test_pages_fit_phones_tablets_and_both_themes(browser, live_app, cruise, path, width, theme):
    page = sign_in(browser, live_app, width=width, theme=theme)
    page.goto(f"{live_app.url}{path}")
    layout = page.evaluate("""() => ({
        page: [document.documentElement.scrollWidth, document.documentElement.clientWidth],
        dark: document.documentElement.classList.contains('dark'),
        clipped: [...document.querySelectorAll('table')].filter(t => {
            const box = t.closest('.aw-table-scroll');
            return t.getBoundingClientRect().right > document.documentElement.clientWidth + 1 && !(box && getComputedStyle(box).overflowX === 'auto');
        }).length })""")
    errors = list(page.errors)
    page.context.close()
    assert layout["page"][0] <= layout["page"][1], layout
    assert layout["clipped"] == 0, "a wide table is cut off instead of scrolling"
    assert layout["dark"] == (theme == "dark")
    assert not errors, errors


def test_canvas_actions_stay_on_one_row(page, live_app, cruise):
    page.goto(f"{live_app.url}/cruise/{cruise}")
    page.locator(".aw-table-scroll tbody tr a").first.click()
    page.locator(".aw-canvas-footer").wait_for()
    rows = page.evaluate("""() => [...document.querySelectorAll('.aw-canvas-footer .uk-btn')].map(b =>
        [b.getAttribute('aria-label') || b.textContent.trim(), Math.round(b.getBoundingClientRect().top), Math.round(b.getBoundingClientRect().height)])""")
    assert len({top + height // 2 for _, top, height in rows}) == 1, rows   # buttons of different heights share a row when their centres line up
    assert page.get_by_role("tab", name="Rectify").count() == 1
    for mode in ("Rectify", "IceWatch"):                 # the image view controls stay in every mode; annotation actions do not
        page.get_by_role("tab", name=mode).click()
        expect(page.locator(".aw-image-card [data-viewport-action=in]")).to_be_visible()
        expect(page.locator("#apply-btn")).to_be_hidden()


CONTRAST = """(() => {
  const lum = rgb => { const [r, g, b] = rgb.match(/[\\d.]+/g).slice(0, 3).map(Number).map(v => { v /= 255; return v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; });
                       return .2126 * r + .7152 * g + .0722 * b; };
  const opaque = c => { const a = c.match(/[\\d.]+/g); return a.length < 4 || +a[3] > .5; };
  const fill = e => { for (; e; e = e.parentElement) { const c = getComputedStyle(e).backgroundColor; if (opaque(c)) return c; } return 'rgb(255, 255, 255)'; };
  const ratio = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return +((x + .05) / (y + .05)).toFixed(2); };
  return {lum, opaque, fill, ratio};
})()"""


def native_select_problems(page):
    """Every native select, open or not, including those in closed modals."""
    return page.evaluate(f"""() => {{ const c = {CONTRAST}; const out = [];
        for (const s of document.querySelectorAll('select')) {{
            const name = s.name || s.id || s.className, closed = c.ratio(getComputedStyle(s).color, c.fill(s));
            if (closed < 4.5) out.push(`${{name}}: closed text ${{closed}}`);
            for (const o of [...s.options].slice(0, 3)) {{
                const cs = getComputedStyle(o);
                if (!c.opaque(cs.backgroundColor)) out.push(`${{name}}: list has no background of its own`);
                else if (c.ratio(cs.color, cs.backgroundColor) < 4.5) out.push(`${{name}}: list text ${{c.ratio(cs.color, cs.backgroundColor)}} (${{cs.color}} on ${{cs.backgroundColor}})`);
            }}
        }}
        return [...new Set(out)]; }}""")


def custom_dropdown_problems(page, theme):
    """Open every visible MonsterUI/Franken dropdown and measure its panel, items and keyboard highlight."""
    problems = []
    for index in range(page.locator("uk-select").count()):
        select = page.locator("uk-select").nth(index)
        if not select.is_visible():
            continue
        select.locator("button").first.click()
        panel = select.locator(".uk-drop.uk-open")
        panel.wait_for()
        page.wait_for_timeout(250)  # keys are ignored while the panel animates open
        page.keyboard.press("ArrowDown")
        page.wait_for_timeout(150)
        problems += panel.evaluate(f"""(panel, theme) => {{ const c = {CONTRAST}; const out = [];
            const cs = getComputedStyle(panel), page = c.fill(document.body);
            const edge = Math.max(c.ratio(cs.backgroundColor, page), c.ratio(cs.borderTopColor, page));
            if (edge < (theme === 'dark' ? 2 : 1.3)) out.push(`panel edge vs page ${{edge}}`);
            for (const a of [...panel.querySelectorAll('li > a')].slice(0, 3)) {{
                const r = c.ratio(getComputedStyle(a).color, c.fill(a)); if (r < 4.5) out.push(`item text ${{r}}`);
            }}
            if (!panel.querySelector('li > a')) {{ out.push('dropdown has nothing to choose'); return out; }}
            const active = panel.querySelector('li.uk-active > a');
            if (!active || c.ratio(c.fill(active), cs.backgroundColor) < 1.2) out.push('keyboard highlight invisible');
            return out; }}""", theme)
        page.keyboard.press("Escape")
        panel.wait_for(state="hidden")
    return problems


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_every_dropdown_is_readable(browser, live_app, cruise, theme):
    page = sign_in(browser, live_app, theme=theme)
    problems = {}
    for path in ["/", f"/cruise/{cruise}", "/users", "/ontology", "/rectifications", "/map"]:
        page.goto(f"{live_app.url}{path}")
        page.wait_for_timeout(300)
        found = native_select_problems(page) + custom_dropdown_problems(page, theme)
        if found:
            problems[path] = found
    page.context.close()
    assert not problems, problems


ONE_LAYER = """async ([cruise, stem]) => {
    const img = new Image(); img.src = `/api/image/${cruise}/${stem}`; await img.decode();
    const c = document.createElement('canvas'); c.width = img.naturalWidth; c.height = img.naturalHeight;
    const g = c.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, c.width, c.height);
    const r = await fetch(`/api/persist/${cruise}/${stem}`, {method: 'POST', headers: {'Content-Type': 'application/json'},
                          body: JSON.stringify({instances: [{mask: c.toDataURL('image/png').split(',')[1], class_name: 'Grey ice'}]})});
    return r.status; }"""


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_the_observation_page_fits_phones(browser, live_app, cruise, theme):
    page = sign_in(browser, live_app, width=375, theme=theme)
    page.goto(f"{live_app.url}/cruise/{cruise}")
    stem = page.locator(".aw-table-scroll tbody tr a").first.inner_text()
    page.goto(f"{live_app.url}/observe/{cruise}/{stem}")
    assert page.evaluate(ONE_LAYER, [cruise, stem]) == 200
    page.reload()
    page.locator(".aw-layer-table").wait_for()
    page.locator(".aw-settings > summary").click()
    layout = page.evaluate("""() => {
        const width = document.documentElement.clientWidth, popover = document.querySelector('.aw-settings .aw-popover').getBoundingClientRect();
        return {page: [document.documentElement.scrollWidth, width], popover: [Math.round(popover.left), Math.round(popover.right)],
                clipped: [...document.querySelectorAll('table')].filter(t => {
                    const box = t.closest('.aw-table-scroll');
                    return t.getBoundingClientRect().right > width + 1 && !(box && getComputedStyle(box).overflowX === 'auto'); }).length}; }""")
    # A later image with its own rectification is offered the earlier one, on a button that names the earlier image.
    page.goto(f"{live_app.url}/cruise/{cruise}")
    time.sleep(1.1)                                    # image names are capture times to the second
    run(page, "Capture now")
    later = max(r[0] for r in rows(page))
    for name in (stem, later):
        r = page.request.post(f"{live_app.url}/api/rectify/{cruise}/{name}/import", headers={"HX-Request": "true"},
                              multipart={"file": {"name": "h.txt", "mimeType": "text/plain", "buffer": b"0.02 0 -8\n0 -0.05 60\n0 0.0004 1\n"}, "title": ""})
        assert r.ok, r.text()
    page.goto(f"{live_app.url}/observe/{cruise}/{later}?mode=rectify")
    page.get_by_role("button", name=re.compile("^Use the one from observation ")).wait_for()   # the latest earlier one with a rectification
    outside = page.evaluate("""() => [...document.querySelectorAll('.aw-rectify-panel *')]
        .filter(e => e.getBoundingClientRect().right > document.documentElement.clientWidth + 1).map(e => e.id || e.className)""")
    errors = list(page.errors)
    page.context.close()
    assert layout["page"][0] <= layout["page"][1], layout
    assert layout["clipped"] == 0, "the layer table is cut off instead of scrolling"
    assert layout["popover"][0] >= 0 and layout["popover"][1] <= layout["page"][1], f"canvas settings open off screen: {layout}"
    assert outside == [], f"the rectification panel is wider than the screen: {outside}"
    assert not errors, errors
