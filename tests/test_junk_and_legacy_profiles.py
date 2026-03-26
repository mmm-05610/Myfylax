import json
import os
import time

from fylax import main


def test_junk_delete_dry_run_and_real(sandbox, monkeypatch):
    src = sandbox["source"]
    dst = sandbox["target"]

    cfg = sandbox["config"]
    data = json.loads(cfg.read_text(encoding="utf-8"))
    data["profiles"]["default"] = {"rules": {}, "advanced_rules": []}
    cfg.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    junk = src / "setup_installer.exe"
    junk.write_text("x", encoding="utf-8")
    now = time.time()
    old_ts = now - (20 * 24 * 3600)
    os.utime(junk, (old_ts, old_ts))
    # ctime cannot be set directly on Windows; move "now" forward so age checks are deterministic.
    monkeypatch.setattr(time, "time", lambda: now + (20 * 24 * 3600))

    preview = main.organize_folder(
        str(src),
        mode="move",
        dry_run=True,
        delete_junk=True,
        junk_min_age_days=14,
        allow_dangerous=True,
        target_root=str(dst),
    )
    assert preview.get("would-deleted")

    actual = main.organize_folder(
        str(src),
        mode="move",
        dry_run=False,
        delete_junk=True,
        junk_min_age_days=14,
        allow_dangerous=True,
        target_root=str(dst),
    )
    assert actual.get("deleted")
    assert not junk.exists()


def test_get_profile_data_legacy_format(sandbox):
    cfg = sandbox["config"]
    legacy = {
        "active_profile": "default",
        "rules": {".txt": "Texts"},
        "advanced_rules": [{"type": "filename_pattern", "pattern": "a*", "destination": "A"}],
    }
    cfg.write_text(json.dumps(legacy, ensure_ascii=False, indent=2), encoding="utf-8")

    pdata = main.get_profile_data("default")
    assert pdata["rules"].get(".txt") == "Texts"
    assert pdata["advanced_rules"]


def test_set_active_profile_missing_returns_false(sandbox):
    assert main.set_active_profile("not_exists") is False


def test_get_available_profiles_no_config(tmp_path, monkeypatch):
    cfg = tmp_path / "missing_config.json"
    from fylax import main as main_module

    monkeypatch.setattr(main_module, "_get_config_path", lambda: str(cfg))
    assert main_module.get_available_profiles() == ["default"]
    assert main_module.get_active_profile_name() == "default"
