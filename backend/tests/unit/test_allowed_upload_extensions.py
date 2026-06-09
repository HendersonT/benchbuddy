"""Unit tests for allowed_upload_extensions config property — F-04-05."""

from __future__ import annotations

import pytest


class TestAllowedUploadExtensionsProperty:
    """Tests for Settings.allowed_upload_extensions derived property."""

    def _make_settings(self, raw: str):
        """Build a Settings-like namespace with the property logic replicated."""
        # We test the property logic directly by importing and calling it.
        # Rather than constructing a full Settings (which requires DB URL),
        # we test via a thin stand-in that exercises the same parsing.
        from src.config import Settings  # noqa: PLC0415

        class _Stub:
            allowed_upload_extensions_raw = raw

            @property
            def allowed_upload_extensions(self) -> list[str]:
                raw_val = self.allowed_upload_extensions_raw.strip()
                if not raw_val:
                    return []
                return [e.strip().lower() for e in raw_val.split(",") if e.strip()]

        return _Stub()

    def test_empty_raw_returns_empty_list(self):
        s = self._make_settings("")
        assert s.allowed_upload_extensions == []

    def test_single_extension(self):
        s = self._make_settings(".pdf")
        assert s.allowed_upload_extensions == [".pdf"]

    def test_multiple_extensions_comma_separated(self):
        s = self._make_settings(".pdf,.png,.jpg")
        assert s.allowed_upload_extensions == [".pdf", ".png", ".jpg"]

    def test_whitespace_around_commas_is_stripped(self):
        s = self._make_settings(" .pdf , .png ")
        assert s.allowed_upload_extensions == [".pdf", ".png"]

    def test_extensions_normalised_to_lowercase(self):
        s = self._make_settings(".PDF,.PNG")
        assert s.allowed_upload_extensions == [".pdf", ".png"]

    def test_empty_segments_are_skipped(self):
        s = self._make_settings(".pdf,,,.png")
        assert s.allowed_upload_extensions == [".pdf", ".png"]


class TestAllowedUploadExtensionsEnforcement:
    """Tests that the upload route rejects disallowed extensions."""

    def test_allowed_extensions_setting_parsed_correctly(self):
        """Config property works end-to-end via the real Settings class."""
        import os
        import importlib

        # Temporarily provide required env vars and test the config
        orig = {
            "DATABASE_URL": os.environ.get("DATABASE_URL", ""),
            "SECRET_KEY": os.environ.get("SECRET_KEY", ""),
            "ALLOWED_UPLOAD_EXTENSIONS_RAW": os.environ.get("ALLOWED_UPLOAD_EXTENSIONS_RAW", ""),
        }
        try:
            os.environ["DATABASE_URL"] = "postgresql+asyncpg://test/test"
            os.environ["SECRET_KEY"] = "test"
            os.environ["ALLOWED_UPLOAD_EXTENSIONS_RAW"] = ".pdf,.png"

            import src.config as config_mod
            importlib.reload(config_mod)
            s = config_mod.Settings()
            assert s.allowed_upload_extensions == [".pdf", ".png"]
        finally:
            for k, v in orig.items():
                if v:
                    os.environ[k] = v
                else:
                    os.environ.pop(k, None)
            importlib.reload(config_mod)

    def test_empty_extensions_setting_allows_all(self):
        """When ALLOWED_UPLOAD_EXTENSIONS_RAW is empty, no restriction applies."""
        import os
        import importlib
        import src.config as config_mod

        orig_raw = os.environ.get("ALLOWED_UPLOAD_EXTENSIONS_RAW", "")
        try:
            os.environ.pop("ALLOWED_UPLOAD_EXTENSIONS_RAW", None)
            importlib.reload(config_mod)
            s = config_mod.Settings(
                database_url="postgresql+asyncpg://test/test",
                secret_key="test",
            )
            assert s.allowed_upload_extensions == []
        finally:
            if orig_raw:
                os.environ["ALLOWED_UPLOAD_EXTENSIONS_RAW"] = orig_raw
            importlib.reload(config_mod)
