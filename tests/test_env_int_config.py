"""Guarded numeric env-var parsing (issue #796)."""

from __future__ import annotations

import logging
import os
import subprocess
import sys
from pathlib import Path

import pytest

import llm_api
import thumbnails
from security import _env_int

ROOT = Path(__file__).resolve().parents[1]


def _run_import(code: str, extra_env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env.update(extra_env)
    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stderr
    return result


@pytest.mark.parametrize(
    "raw,expected", [("42", 42), (" 42 ", 42), ("1", 1), ("0", 0), ("-1", -1), ("-2", -2)]
)
def test_env_int_valid(monkeypatch, raw, expected):
    monkeypatch.setenv("TEST_ENV_INT", raw)
    assert _env_int("TEST_ENV_INT", 99) == expected


def test_env_int_unset_returns_default(monkeypatch):
    monkeypatch.delenv("TEST_ENV_INT_UNSET", raising=False)
    assert _env_int("TEST_ENV_INT_UNSET", 99) == 99


@pytest.mark.parametrize("raw", ["", "abc", "1.5", "12x"])
def test_env_int_malformed_returns_default_and_warns(monkeypatch, caplog, raw):
    monkeypatch.setenv("TEST_ENV_INT", raw)
    with caplog.at_level(logging.WARNING, logger="security"):
        assert _env_int("TEST_ENV_INT", 99) == 99
    assert any(
        "TEST_ENV_INT" in record.message and "99" in record.getMessage()
        for record in caplog.records
        if record.levelno >= logging.WARNING
    ), caplog.text


def test_env_int_negative_is_preserved_without_warning(monkeypatch, caplog):
    monkeypatch.setenv("TEST_ENV_INT", "-1")
    with caplog.at_level(logging.WARNING, logger="security"):
        assert _env_int("TEST_ENV_INT", 3600) == -1
    assert not caplog.records


def _restore_llm_env(monkeypatch):
    for name in ("LLM_BULK_DELETE_MAX_ITEMS", "LLM_DEDUP_MAX_REMOVALS"):
        monkeypatch.delenv(name, raising=False)
    llm_api.load_env_config()


def test_llm_api_load_env_config_malformed(monkeypatch):
    monkeypatch.setenv("LLM_BULK_DELETE_MAX_ITEMS", "abc")
    monkeypatch.setenv("LLM_DEDUP_MAX_REMOVALS", "xyz")
    try:
        llm_api.load_env_config()
        assert llm_api.LLM_BULK_DELETE_MAX_ITEMS == 500
        assert llm_api.LLM_DEDUP_MAX_REMOVALS == 200
    finally:
        _restore_llm_env(monkeypatch)


def test_llm_api_load_env_config_negative_is_valid(monkeypatch):
    monkeypatch.setenv("LLM_BULK_DELETE_MAX_ITEMS", "-1")
    monkeypatch.setenv("LLM_DEDUP_MAX_REMOVALS", "-2")
    try:
        llm_api.load_env_config()
        assert llm_api.LLM_BULK_DELETE_MAX_ITEMS == -1
        assert llm_api.LLM_DEDUP_MAX_REMOVALS == -2
    finally:
        _restore_llm_env(monkeypatch)


def test_llm_api_load_env_config_zero_is_valid(monkeypatch):
    monkeypatch.setenv("LLM_BULK_DELETE_MAX_ITEMS", "0")
    monkeypatch.setenv("LLM_DEDUP_MAX_REMOVALS", "0")
    try:
        llm_api.load_env_config()
        assert llm_api.LLM_BULK_DELETE_MAX_ITEMS == 0
        assert llm_api.LLM_DEDUP_MAX_REMOVALS == 0
    finally:
        _restore_llm_env(monkeypatch)


def test_llm_api_load_env_config_valid(monkeypatch):
    monkeypatch.setenv("LLM_BULK_DELETE_MAX_ITEMS", "123")
    monkeypatch.setenv("LLM_DEDUP_MAX_REMOVALS", "45")
    try:
        llm_api.load_env_config()
        assert llm_api.LLM_BULK_DELETE_MAX_ITEMS == 123
        assert llm_api.LLM_DEDUP_MAX_REMOVALS == 45
    finally:
        _restore_llm_env(monkeypatch)


def _restore_thumbnails_env(monkeypatch):
    monkeypatch.delenv("GALLERY_COVER_CACHE_TTL", raising=False)
    monkeypatch.delenv("GALLERY_AUTO_FOLDER_COVERS", raising=False)
    thumbnails.load_env_config()


def test_thumbnails_load_env_config_malformed(monkeypatch):
    monkeypatch.setenv("GALLERY_COVER_CACHE_TTL", "abc")
    try:
        thumbnails.load_env_config()
        assert thumbnails.FOLDER_COVER_CACHE_TTL == 3600
    finally:
        _restore_thumbnails_env(monkeypatch)


def test_thumbnails_load_env_config_zero_is_valid(monkeypatch):
    monkeypatch.setenv("GALLERY_COVER_CACHE_TTL", "0")
    try:
        thumbnails.load_env_config()
        assert thumbnails.FOLDER_COVER_CACHE_TTL == 0
    finally:
        _restore_thumbnails_env(monkeypatch)


def test_thumbnails_load_env_config_negative_clamped_to_zero(monkeypatch):
    monkeypatch.setenv("GALLERY_COVER_CACHE_TTL", "-1")
    try:
        thumbnails.load_env_config()
        assert thumbnails.FOLDER_COVER_CACHE_TTL == 0
    finally:
        _restore_thumbnails_env(monkeypatch)


def test_thumbnails_load_env_config_valid_and_auto_flag(monkeypatch):
    monkeypatch.setenv("GALLERY_COVER_CACHE_TTL", "123")
    monkeypatch.setenv("GALLERY_AUTO_FOLDER_COVERS", "true")
    try:
        thumbnails.load_env_config()
        assert thumbnails.FOLDER_COVER_CACHE_TTL == 123
        assert thumbnails.AUTO_FOLDER_COVERS_ENABLED is True
    finally:
        _restore_thumbnails_env(monkeypatch)


def test_app_malformed_env_falls_back(tmp_path):
    result = _run_import(
        (
            "import app\n"
            "print(app.app.config['PERMANENT_SESSION_LIFETIME'])\n"
            "print(app.app.config['MAX_CONTENT_LENGTH'])\n"
            "print(app.BULK_DELETE_MAX_ITEMS)\n"
            "print(app.BULK_DELETE_MAX_FOLDERS)\n"
            "print(app.BULK_DELETE_FOLDER_SIZE_CAP)\n"
        ),
        {
            "SECRET_KEY": "test-secret",
            "DATA_FOLDER": str(tmp_path),
            "SESSION_LIFETIME_DAYS": "abc",
            "MAX_UPLOAD_BYTES": "not-a-number",
            "BULK_DELETE_MAX_ITEMS": "0",
            "BULK_DELETE_MAX_FOLDERS": "-2",
            "BULK_DELETE_FOLDER_SIZE_CAP": "",
        },
    )
    assert result.stdout.splitlines() == [
        str(30 * 86400),
        str(2 * 1024**3),
        "0",
        "-2",
        str(10 * 1024**3),
    ]
    assert "Invalid SESSION_LIFETIME_DAYS='abc'" in result.stderr
    assert "BULK_DELETE_MAX_ITEMS" not in result.stderr
    assert "BULK_DELETE_MAX_FOLDERS" not in result.stderr


def test_app_valid_env(tmp_path):
    result = _run_import(
        (
            "import app\n"
            "print(app.app.config['PERMANENT_SESSION_LIFETIME'])\n"
            "print(app.app.config['MAX_CONTENT_LENGTH'])\n"
            "print(app.BULK_DELETE_MAX_ITEMS)\n"
            "print(app.BULK_DELETE_MAX_FOLDERS)\n"
            "print(app.BULK_DELETE_FOLDER_SIZE_CAP)\n"
        ),
        {
            "SECRET_KEY": "test-secret",
            "DATA_FOLDER": str(tmp_path),
            "SESSION_LIFETIME_DAYS": "2",
            "MAX_UPLOAD_BYTES": "12345",
            "BULK_DELETE_MAX_ITEMS": "7",
            "BULK_DELETE_MAX_FOLDERS": "3",
            "BULK_DELETE_FOLDER_SIZE_CAP": "999",
        },
    )
    assert result.stdout.splitlines() == [str(2 * 86400), "12345", "7", "3", "999"]


def test_gallery_scan_malformed_env_falls_back():
    result = _run_import(
        "import gallery_scan\nprint(gallery_scan.GALLERY_SCAN_LIMIT)\nprint(gallery_scan.GALLERY_SCAN_CACHE_TTL)\n",
        {"GALLERY_SCAN_LIMIT": "abc", "GALLERY_SCAN_CACHE_TTL": "xyz"},
    )
    assert result.stdout.splitlines() == ["5000", "10"]
    assert "Invalid GALLERY_SCAN_LIMIT='abc'" in result.stderr


def test_gallery_scan_negative_env_is_valid():
    result = _run_import(
        "import gallery_scan\nprint(gallery_scan.GALLERY_SCAN_LIMIT)\nprint(gallery_scan.GALLERY_SCAN_CACHE_TTL)\n",
        {"GALLERY_SCAN_LIMIT": "-1", "GALLERY_SCAN_CACHE_TTL": "-2"},
    )
    assert result.stdout.splitlines() == ["-1", "1"]
    assert "Invalid" not in result.stderr


def test_app_bulk_delete_zero_env_is_valid(tmp_path):
    result = _run_import(
        (
            "import app\n"
            "print(app.BULK_DELETE_MAX_ITEMS)\n"
            "print(app.BULK_DELETE_MAX_FOLDERS)\n"
            "print(app.BULK_DELETE_FOLDER_SIZE_CAP)\n"
        ),
        {
            "SECRET_KEY": "test-secret",
            "DATA_FOLDER": str(tmp_path),
            "BULK_DELETE_MAX_ITEMS": "0",
            "BULK_DELETE_MAX_FOLDERS": "0",
            "BULK_DELETE_FOLDER_SIZE_CAP": "0",
        },
    )
    assert result.stdout.splitlines() == ["0", "0", "0"]
    assert "Invalid BULK_DELETE" not in result.stderr


def test_app_bulk_delete_negative_env_is_valid(tmp_path):
    result = _run_import(
        (
            "import app\n"
            "print(app.BULK_DELETE_MAX_ITEMS)\n"
            "print(app.BULK_DELETE_MAX_FOLDERS)\n"
            "print(app.BULK_DELETE_FOLDER_SIZE_CAP)\n"
        ),
        {
            "SECRET_KEY": "test-secret",
            "DATA_FOLDER": str(tmp_path),
            "BULK_DELETE_MAX_ITEMS": "-1",
            "BULK_DELETE_MAX_FOLDERS": "-2",
            "BULK_DELETE_FOLDER_SIZE_CAP": "-3",
        },
    )
    assert result.stdout.splitlines() == ["-1", "-2", "-3"]
    assert "Invalid BULK_DELETE" not in result.stderr


def test_app_session_and_upload_zero_env_is_valid(tmp_path):
    result = _run_import(
        (
            "import app\n"
            "print(app.app.config['PERMANENT_SESSION_LIFETIME'])\n"
            "print(app.app.config['MAX_CONTENT_LENGTH'])\n"
        ),
        {
            "SECRET_KEY": "test-secret",
            "DATA_FOLDER": str(tmp_path),
            "SESSION_LIFETIME_DAYS": "0",
            "MAX_UPLOAD_BYTES": "0",
        },
    )
    assert result.stdout.splitlines() == ["0", "0"]
    assert "Invalid SESSION_LIFETIME_DAYS" not in result.stderr
    assert "Invalid MAX_UPLOAD_BYTES" not in result.stderr


def test_gallery_scan_zero_env_is_valid():
    result = _run_import(
        "import gallery_scan\nprint(gallery_scan.GALLERY_SCAN_LIMIT)\nprint(gallery_scan.GALLERY_SCAN_CACHE_TTL)\n",
        {"GALLERY_SCAN_LIMIT": "0", "GALLERY_SCAN_CACHE_TTL": "0"},
    )
    assert result.stdout.splitlines() == ["0", "1"]
    assert "Invalid" not in result.stderr


def test_gallery_scan_valid_env():
    result = _run_import(
        "import gallery_scan\nprint(gallery_scan.GALLERY_SCAN_LIMIT)\nprint(gallery_scan.GALLERY_SCAN_CACHE_TTL)\n",
        {"GALLERY_SCAN_LIMIT": "123", "GALLERY_SCAN_CACHE_TTL": "45"},
    )
    assert result.stdout.splitlines() == ["123", "45"]
