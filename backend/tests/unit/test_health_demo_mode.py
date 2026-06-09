from __future__ import annotations

def test_health_reports_demo_mode_from_app_env(monkeypatch):
    from src import main
    # demo_mode is derived purely from settings.app_env == "demo"
    monkeypatch.setattr(main.settings, "app_env", "demo", raising=False)
    assert main._is_demo_mode() is True
    monkeypatch.setattr(main.settings, "app_env", "production", raising=False)
    assert main._is_demo_mode() is False
