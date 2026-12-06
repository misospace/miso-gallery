"""Regression tests for issue #534: the per-request CSP nonce must reach templates.

The CSP header carries `script-src 'self' 'nonce-<g.csp_nonce>'` (security.py).
Templates render `<script nonce="{{ csp_nonce }}">`; if the nonce never reaches
the template context the attribute renders empty and browsers reject every
inline script. These tests assert the rendered nonce equals the nonce in the
response's own Content-Security-Policy header.
"""

from __future__ import annotations

import contextlib
import re

import pytest
from PIL import Image

from conftest import build_client

_NONCE_ATTR_RE = re.compile(r'nonce="([^"]*)"')
_CSP_NONCE_RE = re.compile(r"'nonce-([^']+)'")
_INLINE_HANDLER_RE = re.compile(r"\son[a-zA-Z]+=")

MINIMAL_JPEG = (
    b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
    b"\xff\xdb\x00C\x00\x08\x06\x06\x07\x06\x05\x08\x07\x07\x07\t\t\x08\n\x0c"
    b"\x0e\x0c\x0c\x0e\x0c\x0a\x08\x09\x09\x0a\x0e\x12\x14\x0f\x0e\x0d\x0e"
    b"\x14\x18\x1c\x17\x14\x12\x15\x1c\x1e&\x1d\x1a\x1d!#\x1f\x1d\x1e\x1f"
    b"'\x2c\x38%''%\x2c\x1f\x1e!\x2c5\x2c\x30\x35\x38\x38\x38\x38\x38\x38"
    b"\x38\x38\x38\x38\x38\x38\x38\x38\x38\x38\x38\x38\x38\x38\x38\x38\x38"
    b"\x38\x38\x38\x38\x38\x38\x38\x38\x38\x38\x38\x38\x38\x38\x38\x38\x38"
    b"\x38\x38\x38\x38\x38\x38\x38\x38\x38\x38\x38\x38\x38\x38\x38\x38\x38"
    b'\xff\xc0\x00\x11\x08\x00\n\x00\n\x03\x01"\x00\x02\x11\x01\x03\x11\x01'
    b"\xff\xc4\x00\x1f\x00\x00\x01\x05\x01\x01\x01\x01\x01\x01\x00\x00\x00"
    b"\x00\x00\x00\x00\x00\x01\x02\x03\x04\x05\x06\x07\x08\t\n\x0b\xff\xc4"
    b"\x00\xb5\x10\x00\x02\x01\x03\x03\x02\x04\x03\x05\x05\x04\x04\x00\x00"
    b'\x01}\x01\x02\x03\x00\x04\x11\x05\x12!1A\x06\x13Qa\x07"q\x14\x02\x81'
    b"\x91\xa1\x08#B\xb1\xc1\x15R\xd1\xf0$3br\x82\t\n\x16\x17\x18\x19\x1a%&'"
    b"()*456789:CDEFGHIJSTUVWXYZcdefghijstuvwxyz\x83\x84\x85\x86\x87\x88\x89"
    b"\x8a\x92\x93\x94\x95\x96\x97\x98\x99\x9a\xa2\xa3\xa4\xa5\xa6\xa7\xa8"
    b"\xa9\xaa\xb2\xb3\xb4\xb5\xb6\xb7\xb8\xb9\xba\xc2\xc3\xc4\xc5\xc6\xc7"
    b"\xc8\xc9\xca\xd2\xd3\xd4\xd5\xd6\xd7\xd8\xd9\xda\xe1\xe2\xe3\xe4\xe5"
    b"\xe6\xe7\xe8\xe9\xea\xf1\xf2\xf3\xf4\xf5\xf6\xf7\xf8\xf9\xfa\xff\xda"
    b"\x00\x0c\x03\x01\x00\x02\x11\x03\x11\x00?\x00(\xa2\x8a\x28\xff\xd9"
)


def _build_client(monkeypatch, tmp_path):
    client, data_dir = build_client(monkeypatch, tmp_path, auth_type="none")
    (data_dir / "cats").mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (64, 64), color="red")
    img.save(data_dir / "cats" / "cat.jpg")
    return client


def _assert_nonce_matches_csp(resp, label: str) -> None:
    assert resp.status_code == 200, f"{label}: expected 200, got {resp.status_code}"
    csp = resp.headers.get("Content-Security-Policy", "")
    header_nonces = _CSP_NONCE_RE.findall(csp)
    assert len(header_nonces) == 1, f"{label}: expected one nonce in CSP header, got {csp!r}"
    header_nonce = header_nonces[0]
    assert header_nonce, f"{label}: CSP header nonce is empty"

    html = resp.get_data(as_text=True)
    nonces = _NONCE_ATTR_RE.findall(html)
    assert nonces, f"{label}: no nonce= attributes in rendered HTML"
    assert set(nonces) == {header_nonce}, (
        f"{label}: rendered nonces {set(nonces)!r} do not match CSP header nonce {header_nonce!r}"
    )


def test_index_inline_script_nonce_matches_csp_header(monkeypatch, tmp_path):
    client = _build_client(monkeypatch, tmp_path)
    _assert_nonce_matches_csp(client.get("/"), "/")


def test_recent_inline_script_nonce_matches_csp_header(monkeypatch, tmp_path):
    client = _build_client(monkeypatch, tmp_path)
    _assert_nonce_matches_csp(client.get("/recent"), "/recent")


def test_nonce_is_per_request(monkeypatch, tmp_path):
    client = _build_client(monkeypatch, tmp_path)
    first = client.get("/")
    second = client.get("/")
    first_nonce = _CSP_NONCE_RE.search(first.headers["Content-Security-Policy"]).group(1)
    second_nonce = _CSP_NONCE_RE.search(second.headers["Content-Security-Policy"]).group(1)
    assert first_nonce != second_nonce, "nonce should be regenerated per request"
    _assert_nonce_matches_csp(second, "/ (second request)")


def test_index_has_no_inline_event_handlers(monkeypatch, tmp_path):
    # Inline on* attributes are silently dead under the nonce-only CSP.
    client = _build_client(monkeypatch, tmp_path)
    for path in ("/", "/cats", "/trash"):
        resp = client.get(path)
        assert resp.status_code == 200
        html = resp.get_data(as_text=True)
        offenders = _INLINE_HANDLER_RE.findall(html)
        assert not offenders, f"inline event handler attributes found in {path} markup: {offenders}"


def test_index_delete_and_tag_markup_carries_data_attributes(monkeypatch, tmp_path):
    # Delegated handlers bind via these data-* attributes.
    client = _build_client(monkeypatch, tmp_path)
    resp = client.get("/cats")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert 'data-delete-name="cat.jpg"' in html
    assert 'data-tag-path="cats/cat.jpg"' in html
    assert 'data-tag-name="cat.jpg"' in html


_EMPTY_TRASH_CONFIRM_RE = re.compile(
    r"confirm\(\s*['\"]Permanently delete all trashed items\?['\"]"
)
_PURGE_TRASH_CONFIRM_RE = re.compile(
    r"confirm\(\s*`Permanently delete all trashed items older than \$\{days\} days\?`"
)


def _assert_submit_confirm_wired(html: str, form_id: str, confirm_re: re.Pattern) -> None:
    # Markup checks alone would pass if the id stayed but the script binding was dropped,
    # so require the nonce script itself to bind a submit listener that confirms.
    assert f'id="{form_id}"' in html
    binding_re = re.compile(
        rf"getElementById\(\s*['\"]{form_id}['\"]\s*\)\s*\??\s*\.addEventListener\(\s*['\"]submit['\"]"
    )
    scripts = re.findall(r'<script nonce="[^"]+">(.*?)</script>', html, re.DOTALL)
    assert scripts, "no nonce-bearing script rendered on /trash"
    bound = [s for s in scripts if binding_re.search(s)]
    assert bound, f"no submit listener binds #{form_id} in any nonce script"
    # Pin the confirm to the listener body so moving confirm() elsewhere in the script fails the check.
    listener = bound[0][binding_re.search(bound[0]).start() :].split("});", 1)[0]
    assert confirm_re.search(listener), f"#{form_id} submit listener body does not call confirm() with the warning"


def test_trash_empty_confirm_is_wired_from_the_nonce_script(monkeypatch, tmp_path):
    client = _build_client(monkeypatch, tmp_path)
    resp = client.get("/trash")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "onsubmit=" not in html
    _assert_submit_confirm_wired(html, "emptyTrashForm", _EMPTY_TRASH_CONFIRM_RE)


def test_trash_purge_confirm_is_wired_from_the_nonce_script(monkeypatch, tmp_path):
    # The confirm interpolates the days field so the warning names what gets deleted.
    client = _build_client(monkeypatch, tmp_path)
    resp = client.get("/trash")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert 'name="days"' in html
    _assert_submit_confirm_wired(html, "purgeTrashForm", _PURGE_TRASH_CONFIRM_RE)


_PURGE_JS_FALLBACK_RE = re.compile(r"SERVER_DEFAULT_DAYS\s*=\s*['\"](\d+)['\"]")
_PURGE_JS_INT_TEST_RE = re.compile(r"const days = /(\^\S+\$)/\.test\(raw\)")
_PURGE_JS_CLAMP_RE = re.compile(r"Math\.max\(\s*(\d+)\s*,\s*Math\.min\(\s*(\d+)")
_PURGE_AUDIT_RETENTION_RE = re.compile(r'"retention_days":(\d+)')


def _reset_rate_limiters() -> None:
    # Clear shared sliding-window state so repeated test requests never trip 429
    # (/trash views 30/60s, /trash/purge posts 5/60s).
    from security import FALLBACK_LIMITER, _primary_limiter

    FALLBACK_LIMITER.reset()
    if _primary_limiter is not None and _primary_limiter is not FALLBACK_LIMITER:
        redis_client = getattr(_primary_limiter, "_client", None)
        prefix = getattr(_primary_limiter, "_prefix", "")
        if redis_client is not None and prefix:
            with contextlib.suppress(Exception):
                keys = list(redis_client.scan_iter(match=f"{prefix}:*"))
                if keys:
                    redis_client.delete(*keys)


def _purge_listener_script(html: str) -> str:
    scripts = re.findall(r'<script nonce="[^"]+">(.*?)</script>', html, re.DOTALL)
    bound = [
        s
        for s in scripts
        if re.search(
            r"getElementById\(\s*['\"]purgeTrashForm['\"]\s*\)\s*\??\s*\.addEventListener\(\s*['\"]submit['\"]", s
        )
    ]
    assert bound, "no submit listener binds #purgeTrashForm in any nonce script"
    return bound[0]


def _client_confirmed_days(script: str, value: str) -> str:
    # Replay the scraped listener logic on `value` with JS semantics: re.ASCII keeps \d ASCII-only, unlike Python's.
    default = _PURGE_JS_FALLBACK_RE.search(script).group(1)
    predicate = _PURGE_JS_INT_TEST_RE.search(script).group(1)
    low, high = (int(n) for n in _PURGE_JS_CLAMP_RE.search(script).groups())
    raw = value.strip()
    if re.match(predicate, raw, re.ASCII):
        return str(max(low, min(high, int(raw))))
    return default


def _server_retention_days_after_purge(client, csrf: str, days: str, caplog) -> str:
    _reset_rate_limiters()
    with caplog.at_level("INFO"):
        resp = client.post(
            "/trash/purge", data={"csrf_token": csrf, "days": days}, follow_redirects=False
        )
    assert resp.status_code == 302
    audit = [
        _PURGE_AUDIT_RETENTION_RE.search(record.message)
        for record in caplog.records
        if '"event":"trash_purge"' in record.message
        and '"outcome":"success"' in record.message
        and _PURGE_AUDIT_RETENTION_RE.search(record.message)
    ]
    assert audit, f"no trash_purge success audit event with retention_days for days={days!r}"
    return audit[-1].group(1)


def test_trash_purge_days_fallback_matches_server_default(monkeypatch, tmp_path, caplog):
    # The confirm must name the window the server actually applies: couple the
    # JS empty-days fallback literal to the retention_days the server records.
    _reset_rate_limiters()
    client = _build_client(monkeypatch, tmp_path)
    html = client.get("/trash").get_data(as_text=True)
    fallback = _PURGE_JS_FALLBACK_RE.search(html)
    assert fallback, "no empty-days fallback literal in the purge submit listener"

    csrf = re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)
    assert fallback.group(1) == _server_retention_days_after_purge(client, csrf, "", caplog) == "30"


@pytest.mark.parametrize("submitted", ["", "1e3", "2.5", "0", "-4", "4000", "007", " 12 "])
def test_trash_purge_confirm_names_server_applied_retention(
    monkeypatch, tmp_path, caplog, submitted
):
    # The confirm must echo what trash_purge will apply, not the raw field: values a
    # number input accepts but int() rejects (1e3, 2.5) purge at the default, and
    # out-of-range values are clamped. Scraping the shipped JS and comparing against
    # the audited retention catches drift on either side.
    _reset_rate_limiters()
    client = _build_client(monkeypatch, tmp_path)
    html = client.get("/trash").get_data(as_text=True)
    expected = _client_confirmed_days(_purge_listener_script(html), submitted)
    csrf = re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)
    assert _server_retention_days_after_purge(client, csrf, submitted, caplog) == expected


def test_purge_confirm_replay_matches_js_ascii_digits(monkeypatch, tmp_path):
    # JS \d rejects Unicode digits that Python int() parses, so the replay must fall back like the browser.
    _reset_rate_limiters()
    client = _build_client(monkeypatch, tmp_path)
    html = client.get("/trash").get_data(as_text=True)
    script = _purge_listener_script(html)
    default = _PURGE_JS_FALLBACK_RE.search(script).group(1)
    assert _client_confirmed_days(script, "١٢") == default
