import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from conftest import build_client

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ("index.html", "recent.html", "trash.html", "settings.html", "about.html", "login.html")
ROUTES = ("/", "/recent", "/trash", "/settings", "/about", "/login")

SCRIPT_TAG = '<script src="/assets/theme.js"></script>'
CSS_LINK = '<link rel="stylesheet" href="/assets/theme.css">'


@pytest.fixture
def client(monkeypatch, tmp_path):
    c, _ = build_client(monkeypatch, tmp_path, auth_type="none")
    return c


@pytest.fixture(scope="module")
def theme_js_source():
    return (ROOT / "assets" / "theme.js").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def theme_css_source():
    return (ROOT / "assets" / "theme.css").read_text(encoding="utf-8")


@pytest.mark.parametrize("route", ROUTES)
def test_pages_load_theme_assets_blocking_in_head(client, route):
    resp = client.get(route)
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)

    assert html.count(SCRIPT_TAG) == 1, route
    assert html.count(CSS_LINK) == 1, route
    assert html.index(SCRIPT_TAG) < html.index("</head>"), route
    assert re.search(
        r'<meta name="theme-color" content="[^"]*">\s*' + re.escape(SCRIPT_TAG) + r"\s*" + re.escape(CSS_LINK),
        html,
    ), route


@pytest.mark.parametrize("name", TEMPLATES)
def test_template_files_have_exactly_one_theme_asset(name):
    source = (ROOT / "templates" / name).read_text(encoding="utf-8")
    assert source.count(SCRIPT_TAG) == 1, name
    assert source.count(CSS_LINK) == 1, name
    assert source.index(SCRIPT_TAG) < source.index("</head>"), name


def test_theme_js_served(client):
    resp = client.get("/assets/theme.js")
    assert resp.status_code == 200
    assert b"miso-theme" in resp.data


def test_theme_css_served(client):
    resp = client.get("/assets/theme.css")
    assert resp.status_code == 200
    assert b'[data-theme="light"]' in resp.data


def test_theme_js_source(theme_js_source):
    assert "miso-theme" in theme_js_source
    for value in ("'light'", "'dark'", "'system'"):
        assert value in theme_js_source
    assert "matchMedia('(prefers-color-scheme: dark)')" in theme_js_source
    assert "localStorage.getItem" in theme_js_source
    assert "localStorage.setItem" in theme_js_source
    assert "'storage'" in theme_js_source
    assert "data-theme" in theme_js_source
    assert 'meta[name="theme-color"]' in theme_js_source
    assert "try" in theme_js_source and "catch" in theme_js_source
    assert "miso-theme-toggle" in theme_js_source
    assert "innerHTML" not in theme_js_source


def test_theme_css_source(theme_css_source):
    assert '[data-theme="light"]' in theme_css_source
    assert '[data-theme="dark"]' in theme_css_source
    assert "html[data-theme=\"light\"] body" in theme_css_source
    assert "html[data-theme=\"dark\"] body" in theme_css_source
    assert "var(--bg)" in theme_css_source
    assert "var(--fg)" in theme_css_source
    assert ".miso-theme-toggle" in theme_css_source
    for token in (
        "--bg:",
        "--fg:",
        "--surface:",
        "--surface-2:",
        "--surface-3:",
        "--border:",
        "--border-strong:",
        "--muted:",
        "--text-secondary:",
        "--accent:",
        "--input-bg:",
        "--input-fg:",
    ):
        assert token in theme_css_source


def test_app_has_no_theme_state():
    source = (ROOT / "app.py").read_text(encoding="utf-8")
    assert "data-theme" not in source
    assert "miso-theme" not in source


# --- Behavioral tests: drive assets/theme.js in Node with a stub DOM ---
# These execute the real controller (not source greps) against a minimal
# window/document/localStorage/matchMedia stub, so persistence, system
# resolution, invalid storage, live media changes, and meta updates are
# verified by resulting state. They skip only when Node is unavailable.

HARNESS_JS = r"""
'use strict';
const fs = require('fs');
const scenario = JSON.parse(process.env.THEME_SCENARIO || '{}');
const themeSource = fs.readFileSync(process.argv[2], 'utf8');
let store = {};
if (scenario.stored !== undefined && scenario.stored !== null) store['miso-theme'] = scenario.stored;
let storageThrows = Boolean(scenario.storageThrows);
let systemDark = Boolean(scenario.systemDark);

class El {
  constructor(tag) {
    this.tagName = tag.toUpperCase();
    this.children = [];
    this.parent = null;
    this.attrs = {};
    this.listeners = {};
    this.className = '';
    this.textContent = '';
    this.type = '';
  }
  get firstChild() { return this.children[0] || null; }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  getAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attrs, k) ? this.attrs[k] : null; }
  addEventListener(t, fn) { (this.listeners[t] = this.listeners[t] || []).push(fn); }
  appendChild(c) { c.parent = this; this.children.push(c); return c; }
  insertBefore(c, ref) {
    c.parent = this;
    if (!ref) { this.children.push(c); return c; }
    const i = this.children.indexOf(ref);
    if (i < 0) this.children.push(c); else this.children.splice(i, 0, c);
    return c;
  }
  querySelector(sel) {
    for (const c of this.children) {
      if (matchSel(c, sel)) return c;
      const hit = c.querySelector(sel);
      if (hit) return hit;
    }
    return null;
  }
}
function matchSel(el, sel) {
  if (sel === 'meta[name="theme-color"]') return el.tagName === 'META' && el.attrs.name === 'theme-color';
  if (sel.startsWith('.')) return el.className.split(/\s+/).includes(sel.slice(1));
  return false;
}

let mql, windowObj, documentObj, metaEl, htmlEl, bodyEl;
function load() {
  mql = {
    matches: systemDark,
    listeners: {},
    addEventListener(t, fn) { (this.listeners[t] = this.listeners[t] || []).push(fn); },
    addListener(fn) { (this.listeners.change = this.listeners.change || []).push(fn); },
  };
  windowObj = {
    listeners: {},
    addEventListener(t, fn) { (this.listeners[t] = this.listeners[t] || []).push(fn); },
  };
  if (!scenario.matchMediaMissing) {
    windowObj.matchMedia = function () { return mql; };
  }
  const storage = {
    getItem(k) { if (storageThrows) throw new Error('denied'); return k in store ? store[k] : null; },
    setItem(k, v) { if (storageThrows) throw new Error('denied'); store[k] = String(v); },
  };
  htmlEl = new El('html');
  const head = new El('head');
  metaEl = new El('meta');
  metaEl.setAttribute('name', 'theme-color');
  metaEl.setAttribute('content', '#0d0d0d');
  head.appendChild(metaEl);
  bodyEl = new El('body');
  htmlEl.appendChild(head);
  htmlEl.appendChild(bodyEl);
  documentObj = {
    documentElement: htmlEl,
    body: bodyEl,
    readyState: 'complete',
    listeners: {},
    addEventListener(t, fn) { (this.listeners[t] = this.listeners[t] || []).push(fn); },
    createElement(tag) { return new El(tag); },
    querySelector(sel) { return htmlEl.querySelector(sel); },
  };
  if (scenario.host === 'header-actions') {
    const h = new El('div'); h.className = 'header-actions'; bodyEl.appendChild(h);
  } else if (scenario.host === 'card') {
    const c = new El('div'); c.className = 'card'; bodyEl.appendChild(c);
  }
  if (scenario.preexistingToggle) {
    const b = new El('button'); b.className = 'miso-theme-toggle'; bodyEl.appendChild(b);
  }
  global.window = windowObj;
  global.document = documentObj;
  global.localStorage = storage;
  eval(themeSource);
}
function fire(listeners, type, arg) { (listeners[type] || []).forEach((fn) => fn(arg)); }
function clickToggle() {
  const btn = documentObj.querySelector('.miso-theme-toggle');
  if (!btn) throw new Error('no toggle button injected');
  fire(btn.listeners, 'click');
}
function setSystem(dark) {
  systemDark = dark;
  mql.matches = dark;
  fire(mql.listeners, 'change', { matches: dark });
}
function dispatchStorage(key) {
  fire(windowObj.listeners, 'storage', { key });
}
for (const action of scenario.actions || ['load']) {
  if (action === 'load' || action === 'reload') load();
  else if (action === 'click') clickToggle();
  else if (action === 'systemDark') setSystem(true);
  else if (action === 'systemLight') setSystem(false);
  else if (action === 'storage-dark') { store['miso-theme'] = 'dark'; dispatchStorage('miso-theme'); }
  else if (action === 'storage-light') { store['miso-theme'] = 'light'; dispatchStorage('miso-theme'); }
  else if (action === 'storage-clear') { delete store['miso-theme']; dispatchStorage('miso-theme'); }
  else if (action === 'storage-other') { dispatchStorage('other-key'); }
  else throw new Error('unknown action ' + action);
}
const btn = documentObj.querySelector('.miso-theme-toggle');
let toggleCount = 0;
(function count(el) { if (el.className.split(/\s+/).includes('miso-theme-toggle')) toggleCount++; el.children.forEach(count); })(htmlEl);
process.stdout.write(JSON.stringify({
  dataTheme: htmlEl.getAttribute('data-theme'),
  meta: metaEl.getAttribute('content'),
  stored: 'miso-theme' in store ? store['miso-theme'] : null,
  buttonText: btn ? btn.textContent : null,
  buttonAria: btn ? btn.getAttribute('aria-label') : null,
  buttonParent: btn && btn.parent ? btn.parent.className : null,
  toggleCount,
}));
"""


@pytest.fixture
def run_theme(tmp_path):
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not available for theme.js behavioral tests")
    harness = tmp_path / "theme_harness.js"
    harness.write_text(HARNESS_JS, encoding="utf-8")

    def run(**scenario):
        env = dict(os.environ, THEME_SCENARIO=json.dumps(scenario))
        result = subprocess.run(
            [node, str(harness), str(ROOT / "assets" / "theme.js")],
            capture_output=True,
            text=True,
            env=env,
            timeout=30,
        )
        assert result.returncode == 0, result.stderr
        return json.loads(result.stdout)

    return run


def test_system_dark_resolves_dark_by_default(run_theme):
    state = run_theme(systemDark=True)
    assert state["dataTheme"] == "dark"
    assert state["meta"] == "#0d0d0d"
    assert state["stored"] is None
    assert state["buttonText"] == "Theme: system"


def test_system_light_resolves_light_by_default(run_theme):
    state = run_theme(systemDark=False)
    assert state["dataTheme"] == "light"
    assert state["meta"] == "#f7f7f7"


def test_stored_explicit_preference_wins_over_system(run_theme):
    assert run_theme(stored="dark", systemDark=False)["dataTheme"] == "dark"
    assert run_theme(stored="light", systemDark=True)["dataTheme"] == "light"


def test_invalid_stored_value_falls_back_to_system(run_theme):
    state = run_theme(stored="sepia", systemDark=True)
    assert state["dataTheme"] == "dark"
    # Next click advances from the system default, not from the invalid value.
    state = run_theme(stored="sepia", systemDark=True, actions=["load", "click"])
    assert state["stored"] == "light"
    assert state["dataTheme"] == "light"


def test_throwing_storage_falls_back_without_crashing(run_theme):
    state = run_theme(storageThrows=True, systemDark=True)
    assert state["dataTheme"] == "dark"
    assert state["meta"] == "#0d0d0d"


def test_click_cycles_preferences_and_persists(run_theme):
    state = run_theme(systemDark=True, actions=["load", "click"])
    assert (state["stored"], state["dataTheme"], state["meta"]) == ("light", "light", "#f7f7f7")
    state = run_theme(systemDark=True, actions=["load", "click", "click"])
    assert (state["stored"], state["dataTheme"], state["meta"]) == ("dark", "dark", "#0d0d0d")
    state = run_theme(systemDark=True, actions=["load", "click", "click", "click"])
    assert (state["stored"], state["dataTheme"]) == ("system", "dark")
    assert state["buttonText"] == "Theme: system"
    assert state["buttonAria"] == "Change theme from system to light"


def test_preference_persists_across_reload(run_theme):
    state = run_theme(systemDark=False, actions=["load", "click", "reload"])
    assert state["stored"] == "light"
    assert state["dataTheme"] == "light"
    assert state["meta"] == "#f7f7f7"


def test_live_system_change_updates_system_preference_only(run_theme):
    state = run_theme(systemDark=True, actions=["load", "systemLight"])
    assert state["dataTheme"] == "light"
    assert state["meta"] == "#f7f7f7"
    state = run_theme(stored="dark", systemDark=True, actions=["load", "systemLight"])
    assert state["dataTheme"] == "dark"


def test_storage_event_from_other_tab_applies(run_theme):
    state = run_theme(systemDark=False, actions=["load", "storage-dark"])
    assert state["dataTheme"] == "dark"
    state = run_theme(systemDark=False, actions=["load", "storage-dark", "storage-clear"])
    assert state["dataTheme"] == "light"
    state = run_theme(systemDark=False, actions=["load", "storage-other"])
    assert state["dataTheme"] == "light"


def test_toggle_injected_into_header_actions(run_theme):
    state = run_theme(host="header-actions")
    assert state["buttonParent"] == "header-actions"
    assert state["toggleCount"] == 1


def test_toggle_injected_into_card_on_login_like_page(run_theme):
    state = run_theme(host="card")
    assert state["buttonParent"] == "card"
    assert state["toggleCount"] == 1


def test_preexisting_toggle_is_not_duplicated(run_theme):
    assert run_theme(preexistingToggle=True)["toggleCount"] == 1


def test_missing_matchmedia_defaults_to_light(run_theme):
    state = run_theme(matchMediaMissing=True)
    assert state["dataTheme"] == "light"


# --- Legibility: neutral surfaces and text must switch with the theme ---

DARK_SURFACE_BACKGROUNDS = re.compile(
    r"background:\s*(#0d0d0d|#1a1a1a|#141414|#151515|#171717|#121217|#1b1b26)\b",
    re.IGNORECASE,
)


@pytest.mark.parametrize("name", TEMPLATES)
def test_template_neutral_surfaces_use_theme_vars(name):
    source = (ROOT / "templates" / name).read_text(encoding="utf-8")
    assert "background:var(--bg)" in source, name
    assert "color:var(--fg)" in source, name
    assert not DARK_SURFACE_BACKGROUNDS.search(source), name


def test_theme_vars_differ_between_light_and_dark(theme_css_source):
    def block(name):
        return re.search(rf'\[data-theme="{name}"\] \{{([^}}]*)\}}', theme_css_source).group(1)

    for var in ("--bg", "--fg", "--surface", "--surface-2", "--surface-3", "--muted", "--accent"):
        assert re.search(rf"{var}:\s*([^;]+);", block("light")).group(1) != re.search(
            rf"{var}:\s*([^;]+);", block("dark")
        ).group(1), var


def test_toggle_is_in_flow_and_beats_generic_button_width(theme_css_source, theme_js_source):
    block = re.search(r"\.miso-theme-toggle \{(.*?)\}", theme_css_source, re.S).group(1)
    assert "position: static" in block
    assert "position: fixed" not in block
    assert "width: auto" in block
    assert ".header-actions .miso-theme-toggle" in theme_css_source
    assert "document.querySelector('.header-actions')" in theme_js_source
    assert "document.querySelector('.card')" in theme_js_source


def _contrast(foreground, background):
    def luminance(hex_color):
        if len(hex_color) == 4:
            hex_color = "#" + "".join(c * 2 for c in hex_color[1:])
        channels = [int(hex_color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
        linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
        return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]

    lighter, darker = sorted((luminance(foreground), luminance(background)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


def test_theme_vars_meet_contrast_on_their_surfaces(theme_css_source):
    def block(name):
        return re.search(rf'\[data-theme="{name}"\] \{{([^}}]*)\}}', theme_css_source).group(1)

    def var(name, theme):
        return re.search(rf"{name}:\s*(#[0-9a-fA-F]{{3}}|#[0-9a-fA-F]{{6}});", block(theme)).group(1)

    for theme in ("light", "dark"):
        assert _contrast(var("--fg", theme), var("--bg", theme)) >= 4.5, theme
        assert _contrast(var("--fg", theme), var("--surface", theme)) >= 4.5, theme
        assert _contrast(var("--muted", theme), var("--surface", theme)) >= 4.5, theme
        assert _contrast(var("--accent", theme), var("--surface", theme)) >= 4.5, theme
        assert _contrast(var("--accent", theme), var("--surface-2", theme)) >= 4.5, theme
        assert _contrast(var("--accent-strong", theme), var("--surface-2", theme)) >= 3.0, theme
        assert _contrast(var("--success", theme), var("--surface-3", theme)) >= 4.5, theme


@pytest.mark.parametrize(
    ("template", "selector"),
    [("index.html", ".selection-actions .danger"), ("trash.html", ".danger")],
)
def test_danger_buttons_have_explicit_foreground_with_contrast(template, selector):
    source = (ROOT / "templates" / template).read_text(encoding="utf-8")
    assert re.search(r'<button[^>]*class="danger"', source), template
    if template == "index.html":
        host = '<div id="selectionActions" class="selection-actions"'
        button = 'id="bulkDeleteBtn" class="danger"'
        assert host in source and button in source, template
        assert source.index(host) < source.index(button), template
    match = re.search(rf"{re.escape(selector)}\s*\{{([^}}]*)\}}", source)
    assert match, template
    block = match.group(1)
    color = re.search(r"(?:^|;)\s*color\s*:\s*(#[0-9a-fA-F]{3,6})\s*;", block)
    assert color, template
    background = re.search(r"(?:^|;)\s*background\s*:\s*(#[0-9a-fA-F]{3,6})\s*;", block)
    assert background, template
    assert _contrast(color.group(1), background.group(1)) >= 4.5, template


@pytest.mark.parametrize("name", ["index.html", "recent.html"])
def test_header_actions_wrap_so_toggle_stays_reachable(name):
    source = (ROOT / "templates" / name).read_text(encoding="utf-8")
    match = re.search(r"\.header-actions\s*\{([^}]*)\}", source)
    assert match, name
    assert "flex-wrap:wrap" in match.group(1), name


def test_bulk_feedback_strong_contrast_on_fixed_success_surface():
    source = (ROOT / "templates" / "index.html").read_text(encoding="utf-8")
    feedback = re.search(r"\.bulk-feedback\s*\{([^}]*)\}", source).group(1)
    strong = re.search(r"\.bulk-feedback strong\s*\{([^}]*)\}", source).group(1)
    background = re.search(r"background:\s*(#[0-9a-fA-F]{3,6})", feedback).group(1)
    color = re.search(r"color:\s*(#[0-9a-fA-F]{3,6})", strong).group(1)
    assert _contrast(color, background) >= 4.5
    info_strong = re.search(r"\.bulk-feedback\.info strong\s*\{([^}]*)\}", source)
    assert info_strong and "var(--accent)" in info_strong.group(1)
