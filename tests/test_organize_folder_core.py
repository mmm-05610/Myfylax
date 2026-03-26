import json
import os

from fylax import main


def _set_profile(sandbox, rules=None, advanced_rules=None):
    cfg_path = sandbox["config"]
    data = json.loads(cfg_path.read_text(encoding="utf-8"))
    data["profiles"]["default"] = {
        "rules": rules or {},
        "advanced_rules": advanced_rules or [],
    }
    cfg_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def test_dry_run_copy_and_move(sandbox):
    src = sandbox["source"]
    dst = sandbox["target"]
    _set_profile(sandbox, rules={".pdf": "Docs"})

    (src / "a.pdf").write_text("content", encoding="utf-8")

    preview = main.organize_folder(
        str(src),
        mode="copy",
        dry_run=True,
        target_root=str(dst),
        allow_dangerous=True,
    )
    would = preview.get("would-copied", [])
    assert any(name == "a.pdf" and str(dest).replace("\\", "/").rstrip("/") == "Docs" for name, dest in would)
    assert (src / "a.pdf").exists()

    actual = main.organize_folder(
        str(src),
        mode="move",
        dry_run=False,
        target_root=str(dst),
        allow_dangerous=True,
    )
    assert len(actual["errors"]) == 0
    assert (dst / "Docs" / "a.pdf").exists()
    assert not (src / "a.pdf").exists()


def test_unknown_destination_fallback(sandbox):
    src = sandbox["source"]
    dst = sandbox["target"]
    _set_profile(sandbox, rules={})

    (src / "mystery.xyz").write_text("x", encoding="utf-8")

    main.organize_folder(
        str(src),
        mode="move",
        dry_run=False,
        unknown_destination="Misc",
        target_root=str(dst),
        allow_dangerous=True,
    )

    assert (dst / "Misc" / "mystery.xyz").exists()


def test_protected_extensions_are_skipped(sandbox):
    src = sandbox["source"]
    dst = sandbox["target"]
    _set_profile(sandbox, rules={".exe": "Executables"})

    (src / "tool.exe").write_text("x", encoding="utf-8")

    result = main.organize_folder(
        str(src),
        mode="move",
        dry_run=False,
        target_root=str(dst),
        allow_dangerous=True,
    )

    assert ("tool.exe", None) in result["skipped"]
    assert (src / "tool.exe").exists()


def test_target_root_must_exist(sandbox):
    src = sandbox["source"]
    _set_profile(sandbox, rules={".txt": "Texts"})
    (src / "a.txt").write_text("x", encoding="utf-8")

    bad_target = sandbox["root"] / "not_exists"

    try:
        main.organize_folder(
            str(src),
            mode="move",
            dry_run=False,
            target_root=str(bad_target),
            allow_dangerous=True,
        )
        assert False, "Expected ValueError for non-existing target_root"
    except ValueError as e:
        assert "Target root is not a directory" in str(e)


def test_preserve_tree_structure(sandbox):
    src = sandbox["source"]
    dst = sandbox["target"]
    _set_profile(sandbox, rules={".txt": "Texts"})

    sub = src / "a" / "b"
    sub.mkdir(parents=True)
    (sub / "nested.txt").write_text("x", encoding="utf-8")

    main.organize_folder(
        str(src),
        include_subfolders=True,
        preserve_tree=True,
        mode="move",
        dry_run=False,
        target_root=str(dst),
        allow_dangerous=True,
    )

    assert (dst / "Texts" / "a" / "b" / "nested.txt").exists()


def test_min_age_days_skip_recent_files(sandbox):
    src = sandbox["source"]
    dst = sandbox["target"]
    _set_profile(sandbox, rules={".txt": "Texts"})

    f = src / "recent.txt"
    f.write_text("x", encoding="utf-8")

    result = main.organize_folder(
        str(src),
        mode="move",
        dry_run=False,
        min_age_days=1,
        target_root=str(dst),
        allow_dangerous=True,
    )

    assert ("recent.txt", None) in result["skipped"]
    assert f.exists()


def test_collision_renaming(sandbox):
    src = sandbox["source"]
    dst = sandbox["target"]
    _set_profile(sandbox, rules={".txt": "Texts"})

    target_dir = dst / "Texts"
    target_dir.mkdir(parents=True, exist_ok=True)
    (target_dir / "same.txt").write_text("old", encoding="utf-8")
    (src / "same.txt").write_text("new", encoding="utf-8")

    main.organize_folder(
        str(src),
        mode="move",
        dry_run=False,
        target_root=str(dst),
        allow_dangerous=True,
    )

    assert (target_dir / "same.txt").exists()
    assert (target_dir / "same (1).txt").exists()
