import json

from fylax import main


def _set_rules(sandbox, rules=None, advanced_rules=None):
    cfg = sandbox["config"]
    data = json.loads(cfg.read_text(encoding="utf-8"))
    data["profiles"]["default"] = {
        "rules": rules or {},
        "advanced_rules": advanced_rules or [],
    }
    cfg.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def test_profile_crud_and_active_switch(sandbox):
    assert main.save_profile("qa", {"rules": {".txt": "Texts"}, "advanced_rules": []}) is True
    assert "qa" in main.get_available_profiles()

    assert main.set_active_profile("qa") is True
    assert main.get_active_profile_name() == "qa"

    pdata = main.get_profile_data()
    assert pdata["rules"].get(".txt") == "Texts"


def test_delete_profile_constraints(sandbox):
    assert main.delete_profile("default") is False
    assert main.save_profile("to_delete", {"rules": {}, "advanced_rules": []}) is True

    assert main.set_active_profile("to_delete") is True
    assert main.delete_profile("to_delete") is False

    assert main.set_active_profile("default") is True
    assert main.delete_profile("to_delete") is True


def test_undo_last_operation_for_move_batch(sandbox):
    src = sandbox["source"]
    dst = sandbox["target"]
    _set_rules(sandbox, rules={".txt": "Texts"})

    (src / "a.txt").write_text("A", encoding="utf-8")
    (src / "b.txt").write_text("B", encoding="utf-8")

    main.organize_folder(
        str(src),
        include_subfolders=False,
        mode="move",
        dry_run=False,
        target_root=str(dst),
        allow_dangerous=True,
    )

    assert (dst / "Texts" / "a.txt").exists()
    assert (dst / "Texts" / "b.txt").exists()

    result = main.undo_last_operation()
    assert len(result["errors"]) == 0
    assert (src / "a.txt").exists()
    assert (src / "b.txt").exists()


def test_undo_when_no_log(sandbox):
    result = main.undo_last_operation()
    assert result["errors"] == []
    assert result["reverted"] == []
    assert result["info"]
