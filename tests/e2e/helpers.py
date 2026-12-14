"""User-level actions shared by the end-to-end tests."""
import re
import time


def notice(page):
    return " ".join(page.locator("main [role=alert], .uk-modal.uk-open [role=alert]").all_inner_texts()).strip()


def bar(page):
    return re.sub(r"\s+", " ", page.locator("#acquisition-bar").inner_text()).strip()


def rows(page):
    """Observation rows of the current cruise page as [stem, time, position, status]."""
    return page.evaluate("""() => [...document.querySelectorAll('.aw-table-scroll tbody tr')]
        .map(tr => [...tr.querySelectorAll('td')].slice(1, 5).map(td => td.innerText.trim()))""")


def open_register_form(page, app, target):
    """Open a source registration modal through its group's add button or add menu."""
    page.goto(f"{app.url}/sources")
    trigger = page.locator(f'[data-uk-toggle="target: #{target}"]')
    if not trigger.first.is_visible():
        page.locator("details.aw-overflow-menu", has=trigger).locator("summary").click()
        trigger = page.locator(f'.aw-overflow-menu-items [data-uk-toggle="target: #{target}"]')
    trigger.first.click()
    page.locator(f"#{target}.uk-open").wait_for()


def submit_modal(page, modal, button, values):
    form = page.locator(f"#{modal} form")
    for field, value in values.items():
        form.locator(f"[name={field}]").fill(str(value))
    page.locator(f"#{modal}").get_by_role("button", name=button).click()


def register_source(page, app, target, values, button="Register source"):
    open_register_form(page, app, target)
    submit_modal(page, target, button, values)
    page.wait_for_url("**/sources?notice=*")


def create_cruise(page, app, name, image, telemetry=None):
    page.goto(app.url)
    page.get_by_role("button", name="New cruise").click()
    form = page.locator("#cruise-form")
    form.wait_for(state="visible")
    form.locator("[name=name]").fill(name)
    form.locator("#image_source_id select").select_option(label=image, force=True)
    if telemetry:
        form.locator("#telemetry_source_id select").select_option(label=telemetry, force=True)
    page.locator("#cruise-modal").get_by_role("button", name="Register cruise").click()
    page.wait_for_url(f"**/cruise/{name}?notice=*")


def run(page, label):
    """Press a one-shot acquisition's button and wait for the page it leads to."""
    with page.expect_navigation():
        page.locator("#acquisition-bar").get_by_role("button", name=label, exact=True).click()


def confirm_ui(page):
    """Confirm the shared application modal, not a browser-owned confirmation."""
    modal = page.locator("#confirm-modal.uk-open")
    modal.wait_for()
    modal.get_by_role("button", name="Confirm", exact=True).click()


def switch(page, label):
    """The on/off switch of a continuous acquisition."""
    return page.locator("#acquisition-bar").get_by_role("switch", name=label, exact=True)


def flip(page, label):
    """Switch a continuous acquisition on or off and wait for the page it leads to."""
    with page.expect_navigation():
        switch(page, label).click()


def open_acquisition(page, label):
    """Open an acquisition's settings: a one-shot one through its options button, a continuous one through its name."""
    controls = page.locator("#acquisition-bar")
    options = controls.get_by_role("button", name=f"{label} options", exact=True)
    (options if options.count() else controls.locator(".aw-acq-body", has_text=label)).click()
    form = page.locator("#acquisition-modal.uk-open #acquisition-form")
    form.wait_for(state="visible")
    return form


def add_menu_items(page):
    page.locator("#acquisition-bar summary[aria-label='Add acquisition']").click()
    items = page.locator(".aw-overflow-menu-items :is(a, button):visible")
    items.first.wait_for()
    return items


def add_acquisition(page, kind):
    """Choose a kind in the bar's Add menu and wait for its form."""
    add_menu_items(page).filter(has_text=re.compile(f"^{re.escape(kind)}$")).click()
    form = page.locator("#acquisition-modal.uk-open #acquisition-form")
    form.wait_for(state="visible")
    return form


def save_acquisition(page, button="Save", **fields):
    """Fill the open acquisition form (selects by option label) and submit it."""
    form = page.locator("#acquisition-form")
    for field, value in fields.items():
        custom = form.locator(f"#{field} select")
        if custom.count():
            custom.select_option(label=value, force=True)
        else:
            control = form.locator(f"[name={field}]")
            control.fill(str(value))
    with page.expect_navigation():
        page.locator("#acquisition-modal").get_by_role("button", name=button, exact=True).click()


def wait_for(predicate, timeout=20, step=0.5):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return True
        time.sleep(step)
    return False
