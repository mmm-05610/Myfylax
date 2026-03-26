import json

import pytest

from fylax import main


def test_is_subpath_and_safe_join():
    assert main._is_subpath("C:/a/b", "C:/a") is True
    assert main._is_subpath("C:/x/b", "C:/a") is False

    safe = main._safe_join("C:/tmp", "a", "b")
    assert safe.replace("\\", "/").endswith("/tmp/a/b")

    with pytest.raises(ValueError):
        main._safe_join("C:/tmp/base", "..", "escape")


def test_ext_candidates_and_normalize_rules():
    cands = main._ext_candidates("backup.tar.gz")
    assert ".tar.gz" in cands
    assert ".gz" in cands

    norm = main._normalize_rules({"pdf": "Docs/PDF"})
    assert norm[".pdf"] == "Docs/PDF"

    with pytest.raises(ValueError):
        main._normalize_rules({".txt": "..\\bad"})


def test_looks_like_app_dir_and_collect_files(tmp_path):
    app_dir = tmp_path / "app"
    app_dir.mkdir()
    (app_dir / "bin").mkdir()
    assert main._looks_like_app_dir(str(app_dir)) is True

    base = tmp_path / "collect"
    base.mkdir()
    sub = base / "sub"
    sub.mkdir()
    hidden = base / ".hidden"
    hidden.mkdir()

    (base / "a.txt").write_text("a", encoding="utf-8")
    (sub / "b.txt").write_text("b", encoding="utf-8")
    (hidden / "c.txt").write_text("c", encoding="utf-8")

    files = main._collect_files(
        str(base),
        include_subfolders=True,
        skip_hidden=True,
        exclude_dirs=["sub"],
        exclude_files=["a.*"],
        max_depth=3,
    )
    names = {f for _d, f in files}
    assert "a.txt" not in names
    assert "b.txt" not in names


def test_organize_folder_invalid_mode_and_missing_folder(sandbox):
    with pytest.raises(ValueError):
        main.organize_folder("C:/tmp", mode="bad-mode")

    with pytest.raises(FileNotFoundError):
        main.organize_folder(str(sandbox["root"] / "not_exists"), mode="move")


def test_organize_folder_dangerous_rejected_via_patch(sandbox, monkeypatch):
    src = sandbox["source"]
    (src / "a.txt").write_text("x", encoding="utf-8")

    cfg = sandbox["config"]
    data = json.loads(cfg.read_text(encoding="utf-8"))
    data["profiles"]["default"] = {"rules": {".txt": "Texts"}, "advanced_rules": []}
    cfg.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    monkeypatch.setattr(main, "_is_dangerous_folder", lambda _p: True)
    with pytest.raises(ValueError):
        main.organize_folder(str(src), mode="move", dry_run=False, target_root=str(sandbox["target"]))
