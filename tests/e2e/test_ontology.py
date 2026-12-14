"""Ontologies through the real UI: the collection, the read-only AIceWatch ontology, workspace ontologies, their classes and the class picker."""
import re

import pytest

from tests.e2e.conftest import sign_in
from tests.e2e.helpers import confirm_ui, create_cruise, notice, register_source, rows, run

READ_ONLY = ["AIceWatch"]
GROUPS = ["Ice Counts as ice", "Water Counts as water", "Ice and water Not counted", "Other Not counted"]
HEADINGS = ["Stage of development", "Form", "Surface", "Melt"]
PERSIST = """async ([cruise, stem, name]) => {
    const img = new Image(); img.src = `/api/image/${cruise}/${stem}`; await img.decode();
    const c = document.createElement('canvas'); c.width = img.naturalWidth; c.height = img.naturalHeight;
    const g = c.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, c.width, c.height);
    const mask = c.toDataURL('image/png').split(',')[1];
    const r = await fetch(`/api/persist/${cruise}/${stem}`, {method: 'POST', headers: {'Content-Type': 'application/json'},
                          body: JSON.stringify({instances: [{mask, class_name: name}]})});
    return r.status; }"""


def dialog(page, kind):
    form = page.locator(f"#{kind}-modal.uk-open #{kind}-form")
    form.wait_for(state="visible")
    return form


def submit(page, kind, button):
    with page.expect_navigation():
        page.locator(f"#{kind}-modal").get_by_role("button", name=button, exact=True).click()


def create_ontology(page, app, name, imports=tuple(READ_ONLY), description=""):
    page.goto(f"{app.url}/ontology")
    page.get_by_role("button", name="New ontology").click()
    form = dialog(page, "ontology")
    form.locator("[name=title]").fill(name)
    form.locator("[name=description]").fill(description)
    for chip in form.locator(".aw-check-chip").all():
        chip.locator("input").set_checked(chip.inner_text().strip() in imports)
    submit(page, "ontology", "Create")


def fill_class(form, name, relation="parent", target=""):
    form.locator("[name=label]").fill(name)
    form.locator(".aw-radio-segments label", has_text={"parent": "Kind of", "same_as": "Same as"}[relation]).click()
    if target:
        form.locator("#target_id select").select_option(label=target, force=True)


def add_class(page, name, relation="parent", target="", **fields):
    page.get_by_role("button", name="Add class").click()
    form = dialog(page, "class")
    fill_class(form, name, relation, target)
    for field, value in fields.items():
        form.locator(f"[name={field}]").fill(value)
    submit(page, "class", "Add")


def class_node(scope, name):
    """The card of class `name` (with its subclasses) in `scope`, a page or a section of one, matched on the exact name."""
    root = getattr(scope, "page", scope)   # inner `has` locators are built from the page
    label = root.locator(":scope > .aw-acc-head .aw-acc-label, :scope > details > summary .aw-acc-label").filter(has_text=re.compile(f"^{re.escape(name)}$"))
    return scope.locator(".aw-acc-node").filter(has=label)


def class_menu(page, name, item):
    class_node(page, name).locator(":scope > .aw-acc-actions summary").click()
    page.locator(".aw-overflow-menu-items :is(a, button):visible", has_text=item).first.click()


def removal_hint(page, menu):
    """Open an actions menu and return why its Remove is disabled (empty when it is not)."""
    menu.click()
    hint = page.locator(".aw-overflow-menu-items .aw-disabled-hint:visible")
    if not hint.count(): return ""
    assert hint.locator("button").is_disabled()
    return hint.get_attribute("title")


def is_open(node):
    return node.locator(":scope > details").evaluate("d => d.open")


def picker_class(page, name):
    """The button of class `name` in the observation page's class tree, matched on the exact name."""
    return page.locator("#label-list .aw-label-control").filter(has=page.locator(".aw-label-name", has_text=re.compile(f"^{re.escape(name)}$")))


@pytest.fixture(scope="module")
def observation(browser, live_app, devices):
    """One captured image in a cruise of its own."""
    page = sign_in(browser, live_app)
    register_source(page, live_app, "camera-modal", {"title": "Ontology camera", "url": devices.camera_url}, "Register camera")
    create_cruise(page, live_app, "ontology-picker", "Ontology camera · HTTP camera")
    run(page, "Capture now")
    stem = rows(page)[0][0]
    page.context.close()
    return "ontology-picker", stem


def test_the_read_only_ontology_is_listed(page, live_app):
    page.goto(f"{live_app.url}/ontology")
    assert "No ontologies of your own yet" in page.locator("main").inner_text()
    cards = page.locator(".aw-ontology-card")
    assert cards.locator(".aw-card-title").all_inner_texts() == READ_ONLY
    aicewatch = cards.first
    assert "Read-only" in aicewatch.inner_text() and aicewatch.locator("summary").count() == 0, "a read-only ontology offers edit actions"
    assert aicewatch.locator(".aw-chip").count() == 0, "AIceWatch imports nothing"
    assert "84 classes" in aicewatch.inner_text()


def test_a_read_only_ontology_explains_how_to_build_on_it(page, live_app):
    page.goto(f"{live_app.url}/ontology/aicewatch")
    main = page.locator("main")
    assert page.get_by_role("button", name="Add class").count() == 0
    assert "Read-only. To add classes, or your own names for these, create an ontology that imports this one." in main.inner_text()
    assert page.locator(".aw-acc-node .aw-acc-actions").count() == 0
    groups = page.evaluate("""[...document.querySelectorAll('.aw-onto-section > .aw-acc-list > .aw-acc-node > details > summary .aw-acc-name')]
        .map(n => [...n.children].filter(c => !c.classList.contains('aw-scheme-pills')).map(c => c.innerText).join(' '))""")   # without the vocabulary pills
    assert [" ".join(t.split()) for t in groups] == GROUPS
    assert [t.strip() for t in page.locator(".aw-acc-section-title").all_text_contents()] == HEADINGS, "the classes under Sea ice are listed under headings"
    page.get_by_role("button", name="New ontology").click()
    form = dialog(page, "ontology")
    checked = [c.inner_text().strip() for c in form.locator(".aw-check-chip").all() if c.locator("input").is_checked()]
    assert checked == ["AIceWatch"]


def test_branches_open_and_close_from_the_keyboard(page, live_app):
    page.goto(f"{live_app.url}/ontology/aicewatch")
    sea = class_node(page, "Sea ice")
    assert is_open(class_node(page, "Ice")) and not is_open(sea)
    assert not class_node(page, "Young ice").is_visible()
    sea.locator(":scope > details > summary").focus()
    page.keyboard.press("Enter")
    assert is_open(sea) and class_node(page, "Young ice").is_visible()
    page.keyboard.press("Space")
    assert not is_open(sea)


def test_create_an_ontology_with_kind_of_and_same_as_classes(page, live_app):
    create_ontology(page, live_app, "Fram Strait labels", imports=["AIceWatch"], description="Labels used on the Fram Strait cruise.")
    assert notice(page) == "Created Fram Strait labels."
    assert page.url.split("?")[0].endswith("/ontology/fram-strait-labels")
    facts = page.locator(".aw-ontology-facts")
    assert facts.locator(".aw-chip").all_inner_texts() == ["AIceWatch"] and "0 classes" in facts.inner_text()
    assert "Add a class, or open the menu of any class below" in page.locator(".aw-callout").inner_text()

    add_class(page, "Melting floe ice", "parent", "First-year ice", definition="First-year ice that is melting.")
    assert notice(page) == "Added Melting floe ice."
    melting = class_node(page, "Melting floe ice")
    assert melting.is_visible(), "the branch holding a new class should start open"
    assert "is-own" in melting.locator(".aw-acc-head").get_attribute("class")
    assert class_node(page, "First-year ice").locator(".aw-acc-list").first.locator(":scope > .aw-acc-node").filter(has_text="Melting floe ice").count() == 1
    assert melting.locator(".aw-source-pill").first.inner_text() == "Fram Strait labels" and class_node(page, "Medium first-year ice").locator(".aw-source-pill").inner_text() == "AIceWatch"

    class_menu(page, "Thin first-year ice", "Add same-as class")
    form = dialog(page, "class")
    assert form.locator("input[name=relation]:checked").get_attribute("value") == "same_as"
    assert form.locator("#target_id option:checked").inner_text() == "Thin first-year ice"
    form.locator("[name=label]").fill("Thin ice")
    submit(page, "class", "Add")
    thin = class_node(page, "Thin ice")
    assert thin.locator(".aw-badge-same").inner_text().strip() == "Thin first-year ice"
    assert thin.locator(".aw-swatch").evaluate("s => getComputedStyle(s).backgroundColor") == "rgb(155, 210, 0)", "a new class takes its target's colour"

    page.get_by_role("link", name="Changes").click()
    assert [s.strip() for s in page.locator(".aw-history-title").all_inner_texts()] == [
        "Add class Thin ice to Fram Strait labels", "Add class Melting floe ice to Fram Strait labels", "Create ontology Fram Strait labels"]
    page.goto(f"{live_app.url}/ontology")
    card = page.locator(".aw-ontology-card").filter(has=page.locator(".aw-card-title", has_text="Fram Strait labels"))
    assert "2 classes" in card.inner_text() and "Changed " in card.inner_text()


def test_errors_keep_the_dialog_open_with_what_was_entered(page, live_app):
    create_ontology(page, live_app, "Error checks")
    page.get_by_role("button", name="Add class").click()
    form = dialog(page, "class")
    assert form.locator("input[name=relation]:checked").get_attribute("value") == "parent" and form.locator("#target_id").is_enabled()
    assert form.locator(".aw-radio-segments label").all_inner_texts() == ["Kind of", "Same as"], "every class links to an existing one"
    fill_class(form, "Floe debris")
    url = page.url
    page.locator("#class-modal").get_by_role("button", name="Add", exact=True).click()
    page.locator("#class-modal [role=alert]").wait_for()
    assert page.locator("#class-modal [role=alert]").inner_text() == "Choose the class it links to."
    fill_class(dialog(page, "class"), "grey ice")
    page.locator("#class-modal").get_by_role("button", name="Add", exact=True).click()
    page.wait_for_function("(document.querySelector('#class-modal [role=alert]') || {}).innerText?.includes('already exists')")
    assert page.locator("#class-modal [role=alert]").inner_text() == "Grey ice already exists in AIceWatch."
    assert dialog(page, "class").locator("[name=label]").input_value() == "grey ice"
    assert page.url == url, "an error should not leave the page"
    page.locator("#class-modal").get_by_role("button", name="Cancel").click()

    page.goto(f"{live_app.url}/ontology")
    page.get_by_role("button", name="New ontology").click()
    form = dialog(page, "ontology")
    form.locator("[name=title]").fill("error CHECKS")
    page.locator("#ontology-modal").get_by_role("button", name="Create", exact=True).click()
    page.locator("#ontology-modal [role=alert]").wait_for()
    assert page.locator("#ontology-modal [role=alert]").inner_text() == "An ontology called error CHECKS already exists."


def test_edit_a_class_and_what_it_links_to(page, live_app):
    create_ontology(page, live_app, "Wake labels")
    add_class(page, "Ship wake", "parent", "Water")
    add_class(page, "Fresh ship wake", "parent", "Ship wake")
    water = class_node(page, "Water")
    assert class_node(water, "Ship wake").is_visible() and class_node(water, "Fresh ship wake").is_visible(), "a kind of water sits under Water"

    class_menu(page, "Ship wake", "Edit")
    form = dialog(page, "class")
    assert page.locator("#class-modal .aw-modal-heading h2").inner_text() == "Edit Ship wake"
    options = form.locator("#target_id option").all_inner_texts()
    assert "Ship wake" not in options and "Fresh ship wake" not in options, "a class cannot link to itself or its subclasses"
    form.locator("[name=label]").fill("Ship wakes")
    form.locator("#color").fill("#123456")
    submit(page, "class", "Save")
    assert notice(page) == "Saved Ship wakes."
    wakes = class_node(page, "Ship wakes")
    assert wakes.locator(".aw-swatch").first.evaluate("s => getComputedStyle(s).backgroundColor") == "rgb(18, 52, 86)"
    assert class_node(wakes, "Fresh ship wake").count() == 1

    class_menu(page, "Ship wakes", "Edit")
    form = dialog(page, "class")
    fill_class(form, "Ship wakes", "parent", "Lead")
    submit(page, "class", "Save")
    assert class_node(class_node(page, "Lead"), "Fresh ship wake").count() == 1, "subclasses move with their class"


def test_removal_waits_until_nothing_depends_on_it(page, live_app):
    create_ontology(page, live_app, "Base labels")
    add_class(page, "Ridge", "parent", "Sea ice")
    add_class(page, "Old ridge", "parent", "Ridge")
    create_ontology(page, live_app, "Derived labels", imports=["Base labels"])

    page.goto(f"{live_app.url}/ontology/base-labels")
    assert removal_hint(page, class_node(page, "Ridge").locator(":scope > .aw-acc-actions summary")) == \
        "Old ridge links to Ridge. Change or remove it first.", "Remove is disabled, and says why"
    page.keyboard.press("Escape")
    class_menu(page, "Old ridge", "Remove")
    with page.expect_navigation():
        confirm_ui(page)
    assert notice(page) == "Removed Old ridge."

    page.locator(".aw-page-header summary[aria-label='Actions for Base labels']").click()
    page.locator(".aw-overflow-menu-items :is(a, button):visible", has_text="Edit").click()
    form = dialog(page, "ontology")
    for chip in form.locator(".aw-check-chip").all():
        chip.locator("input").set_checked(False)
    page.locator("#ontology-modal").get_by_role("button", name="Save", exact=True).click()
    page.locator("#ontology-modal [role=alert]").wait_for()
    assert page.locator("#ontology-modal [role=alert]").inner_text() == (
        "Ridge links to Sea ice from AIceWatch. Keep that import, or change the class first.")
    page.locator("#ontology-modal").get_by_role("button", name="Cancel").click()

    assert removal_hint(page, page.locator(".aw-page-header summary[aria-label='Actions for Base labels']")) == \
        "Derived labels imports Base labels. Remove that import first."
    for name in ("Derived labels", "Base labels"):
        page.goto(f"{live_app.url}/ontology/{name.lower().replace(' ', '-')}")
        page.locator(f".aw-page-header summary[aria-label='Actions for {name}']").click()
        page.locator(".aw-overflow-menu-items :is(a, button):visible", has_text="Remove").click()
        with page.expect_navigation():
            confirm_ui(page)
        assert notice(page) == f"Removed {name}."
    assert "Base labels" not in page.locator(".aw-ontology-card .aw-card-title").all_inner_texts()


def test_a_class_used_in_an_annotation_keeps_its_name(page, live_app, observation):
    cruise, stem = observation
    create_ontology(page, live_app, "Picker labels")
    add_class(page, "Pancake slush", "parent", "Pancake ice")

    page.goto(f"{live_app.url}/observe/{cruise}/{stem}")
    page.fill("#class-search", "slush")                       # opens the branches that hold it
    choice = page.locator("#label-list .aw-label-control", has_text="Pancake slush")
    assert choice.count() == 1 and choice.locator(".aw-source-pill").inner_text() == "Picker labels"

    assert page.evaluate(PERSIST, [cruise, stem, "Pancake slush"]) == 200
    page.goto(f"{live_app.url}/ontology/picker-labels")
    class_menu(page, "Pancake slush", "Edit")
    form = dialog(page, "class")
    form.locator("[name=label]").fill("Pancake mush")
    page.locator("#class-modal").get_by_role("button", name="Save", exact=True).click()
    page.locator("#class-modal [role=alert]").wait_for()
    assert page.locator("#class-modal [role=alert]").inner_text() == (
        f"Pancake slush labels 1 observation: {cruise}/{stem}, so its name cannot change.")


def test_the_class_picker_finds_classes_and_gives_a_layer_further_labels(page, live_app, observation):
    cruise, stem = observation
    page.goto(f"{live_app.url}/observe/{cruise}/{stem}")
    assert page.evaluate(PERSIST, [cruise, stem, "Ice"]) == 200
    page.reload()
    tree = page.locator("#label-list")
    assert [t.strip() for t in tree.locator(".aw-acc-section-title").all_text_contents()] == HEADINGS
    assert tree.locator(".aw-label-name", has_text="Stage of development").count() == 0, "headings cannot be picked"

    page.locator(".aw-layer-class-name").first.click()
    page.fill("#class-search", "grey")
    assert tree.locator(".aw-label-control.is-match").all_inner_texts() == ["Grey ice", "Grey-white ice"]
    assert not picker_class(page, "Water").is_visible(), "branches without a match are hidden"
    page.press("#class-search", "Enter")
    assert page.locator(".aw-layer-class-name").first.inner_text() == "Grey ice", "Enter gives the selected layer the first match"
    page.press("#class-search", "Escape")
    assert picker_class(page, "Water").is_visible() and page.locator("#class-search").input_value() == ""

    page.locator(".aw-layer-table .aw-qual-toggle").first.click()
    assert "Further labels for Layer 1" in page.locator("#class-mode").inner_text()
    for name in ("Pancake ice", "Nilas"):
        page.fill("#class-search", name)
        picker_class(page, name).click()
    page.fill("#class-search", "sea ice")
    picker_class(page, "Sea ice").click()
    assert page.locator("#class-mode").inner_text().startswith("Grey ice is already a kind of Sea ice."), "a class above the layer's class adds nothing"
    page.keyboard.press("Escape")
    assert page.locator(".aw-layer-table .aw-qual-toggle").first.inner_text() == "Also Pancake ice, Nilas · Edit"
    assert page.locator("#class-recent .aw-class-chips").first.locator(".aw-label-name").all_inner_texts() == ["Grey ice", "Pancake ice", "Nilas"]

    page.locator("#save-btn").click()
    page.get_by_text(re.compile(r"^Saved · ")).wait_for()
    saved = page.request.get(f"{live_app.url}/api/masks/{cruise}/{stem}").json()["instances"]
    assert [(i["class_name"], i["qualifiers"]) for i in saved] == [("Grey ice", ["Pancake ice", "Nilas"])]


@pytest.mark.parametrize("width, theme", [(375, "dark"), (768, "light"), (1280, "dark")])
def test_class_cards_fit_and_keep_text_clear_of_borders_and_menus(browser, live_app, width, theme):
    page = sign_in(browser, live_app, width=width, theme=theme)
    problems = {}
    for path in ("/ontology", "/ontology/aicewatch", "/ontology/fram-strait-labels"):
        page.goto(f"{live_app.url}{path}")
        found = page.evaluate("""() => {
            const out = [], box = e => e.getBoundingClientRect(), doc = document.documentElement;
            if (doc.scrollWidth > doc.clientWidth) out.push(`page scrolls sideways: ${doc.scrollWidth} > ${doc.clientWidth}`);
            for (const head of document.querySelectorAll('.aw-acc-head')) {
                if (!head.offsetParent) continue;
                const label = head.querySelector('.aw-acc-label'), h = box(head), l = box(label);
                if (l.left - h.left < 8) out.push(`${label.textContent}: text ${Math.round(l.left - h.left)}px from the card edge`);
                const menu = head.parentElement.closest('.aw-acc-node').querySelector(':scope > .aw-acc-actions');
                if (menu && head.parentElement.closest('.aw-acc-node') === menu.parentElement) {
                    for (const part of head.querySelectorAll('.aw-acc-label, .aw-acc-count, .aw-source-pill, .aw-badge-same')) {
                        const p = box(part), m = box(menu);
                        if (p.width && p.right > m.left && p.top < m.bottom && p.bottom > m.top) out.push(`${label.textContent}: ${part.className} runs under the menu`);
                    }
                }
                if (l.height > 3 * parseFloat(getComputedStyle(label).lineHeight)) out.push(`${label.textContent}: name squeezed to ${Math.round(l.height)}px`);
            }
            return out; }""")
        if found:
            problems[path] = found
    errors = list(page.errors)
    page.context.close()
    assert not problems, problems
    assert not errors, errors
