import json
import os
import time

from fylax import main


def _write_profile(sandbox, profile):
    cfg_path = sandbox["config"]
    data = json.loads(cfg_path.read_text(encoding="utf-8"))
    data["profiles"]["default"] = profile
    cfg_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def test_advanced_filename_pattern_enabled(sandbox):
    src = sandbox["source"]
    file_path = src / "customer_contract_v2.pdf"
    file_path.write_text("x", encoding="utf-8")

    rules = [
        {
            "type": "filename_pattern",
            "pattern": "*contract*",
            "destination": "Work/合同",
            "enabled": True,
        }
    ]
    adv = main._load_advanced_rules({"advanced_rules": rules})
    dest = main._match_advanced_rules(str(file_path), adv)
    assert dest == "Work/合同"


def test_advanced_filename_pattern_disabled(sandbox):
    src = sandbox["source"]
    file_path = src / "customer_contract_v2.pdf"
    file_path.write_text("x", encoding="utf-8")

    rules = [
        {
            "type": "filename_pattern",
            "pattern": "*contract*",
            "destination": "Work/合同",
            "enabled": False,
        }
    ]
    adv = main._load_advanced_rules({"advanced_rules": rules})
    dest = main._match_advanced_rules(str(file_path), adv)
    assert dest is None


def test_advanced_date_rule_older_than_days(sandbox):
    src = sandbox["source"]
    file_path = src / "old_note.txt"
    file_path.write_text("x", encoding="utf-8")

    old_ts = time.time() - (10 * 24 * 3600)
    os.utime(file_path, (old_ts, old_ts))

    rules = [
        {
            "type": "date",
            "condition": "older_than_days",
            "value": 5,
            "destination": "Archive/{{year}}/{{month_num}}",
            "enabled": True,
        }
    ]
    adv = main._load_advanced_rules({"advanced_rules": rules})
    dest = main._match_advanced_rules(str(file_path), adv)

    assert dest is not None
    assert dest.startswith("Archive/")


def test_advanced_size_rule_larger_than_kb(sandbox):
    src = sandbox["source"]
    file_path = src / "large.bin"
    file_path.write_bytes(b"a" * 4096)

    rules = [
        {
            "type": "size",
            "condition": "larger_than_kb",
            "value": 1,
            "destination": "Large Files",
            "enabled": True,
        }
    ]
    adv = main._load_advanced_rules({"advanced_rules": rules})
    dest = main._match_advanced_rules(str(file_path), adv)
    assert dest == "Large Files"


def test_extension_rule_normalization_and_compound_extension(sandbox):
    src = sandbox["source"]
    dst = sandbox["target"]

    _write_profile(
        sandbox,
        {
            "rules": {
                "tar.gz": "Archives/Compound",
                ".pdf": "Documents/PDFs",
            },
            "advanced_rules": [],
        },
    )

    (src / "backup.tar.gz").write_text("x", encoding="utf-8")
    (src / "report.PDF").write_text("x", encoding="utf-8")

    result = main.organize_folder(
        str(src),
        include_subfolders=False,
        mode="move",
        dry_run=False,
        target_root=str(dst),
        allow_dangerous=True,
    )

    assert len(result["errors"]) == 0
    assert (dst / "Archives" / "Compound" / "backup.tar.gz").exists()
    assert (dst / "Documents" / "PDFs" / "report.PDF").exists()
