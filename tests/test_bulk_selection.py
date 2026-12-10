"""Regression tests for issue #741: bulk selection must exclude cards the
category filter hides.

The gallery live-filters folder cards client-side (issue #51) by setting
display:none on non-matching cards. Before #741 the bulk toolbar still
counted, confirmed, and submitted those hidden cards: Select all checked
every selector, and the delete button and confirm prompt counted whatever
was checked.

The DOM visibility logic cannot run under pytest, so these tests scrape the
rendered nonce script (as tests/test_csp_nonce.py does) and pin the
visible-only selection contract:

- the filter unchecks the selectors of cards it hides and resyncs state;
- bulk counts, Select all, and the delete confirmation all go through
  getVisibleSelectors();
- deselect-all clears every selector, so hidden cards cannot rejoin the
  selection when the filter is cleared;
- initial load attaches the selection listeners, runs the filter, then
  resyncs — the order is pinned so reordering the load-time calls fails.
"""

from __future__ import annotations

import re

from conftest import build_client


def _index_script(monkeypatch, tmp_path) -> str:
    client, _data_dir = build_client(monkeypatch, tmp_path, auth_type="none")
    resp = client.get("/")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    scripts = re.findall(r'<script nonce="[^"]+">(.*?)</script>', html, re.DOTALL)
    assert scripts, "no nonce-bearing script rendered on /"
    return scripts[0]


def _function_body(script: str, signature: str) -> str:
    assert signature in script, f"rendered script has no {signature}"
    rest = script[script.index(signature):]
    end = rest.find("\n    }")
    assert end != -1, f"no closing brace found for {signature}"
    return rest[: end + len("\n    }")]


def test_category_filter_drops_hidden_cards_from_selection(monkeypatch, tmp_path):
    script = _index_script(monkeypatch, tmp_path)
    body = _function_body(script, "function applyCategorySearchFilter()")
    assert "card.style.display = visible ? '' : 'none';" in body
    hidden = re.search(r"if \(!visible\) \{(.+?)\n        \}", body, re.DOTALL)
    assert hidden, "filter has no hidden-card branch"
    assert "querySelector('input.selector')" in hidden.group(1)
    assert "selector.checked = false" in hidden.group(1)
    # The resync must run after the uncheck loop so counts and button state
    # reflect the new visibility.
    assert body.index("selector.checked = false") < body.index("syncSelectionState();")


def test_bulk_paths_target_only_visible_selectors(monkeypatch, tmp_path):
    script = _index_script(monkeypatch, tmp_path)

    visible = _function_body(script, "function getVisibleSelectors()")
    assert "card.style.display !== 'none'" in visible

    sync = _function_body(script, "function syncSelectionState()")
    assert "const visibleSelectors = getVisibleSelectors();" in sync
    assert "selectedCount = visibleSelectors.filter(s => s.checked).length" in sync
    assert "totalCount = visibleSelectors.length" in sync

    confirm = re.search(r"function confirmBulkDelete\(\) \{(.+)\}", script)
    assert confirm, "no confirmBulkDelete() in rendered script"
    assert "getVisibleSelectors()" in confirm.group(1)


def test_select_all_checks_visible_only_and_deselect_clears_everything(monkeypatch, tmp_path):
    script = _index_script(monkeypatch, tmp_path)
    body = _function_body(script, "function setAllSelections(checked)")
    assert "checked ? getVisibleSelectors() : getSelectors()" in body


def test_initial_load_runs_filter_after_listeners_then_sync(monkeypatch, tmp_path):
    script = _index_script(monkeypatch, tmp_path)
    # The bare "applyCategorySearchFilter();" statement is the initial-load call:
    # the definition reads "function applyCategorySearchFilter() {" and the input
    # listener passes the reference without calling it. The 4-space-indented
    # "syncSelectionState();" match is the load-time call; the resyncs inside
    # applyCategorySearchFilter/setAllSelections are indented deeper.
    select_all_listener = script.index("getElementById('selectAllBtn')?.addEventListener('click'")
    change_listener = script.index("addEventListener('change', syncSelectionState)")
    filter_call = script.index("\n    applyCategorySearchFilter();")
    sync_call = script.index("\n    syncSelectionState();", filter_call)
    assert select_all_listener < change_listener < filter_call < sync_call
