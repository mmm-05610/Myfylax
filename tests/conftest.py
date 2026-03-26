import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"

if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))


@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    """Create an isolated workspace for config/undo/source/target tests."""
    from fylax import main

    cfg_path = tmp_path / "config.json"
    undo_path = tmp_path / "undo_log.json"

    cfg_data = {
        "active_profile": "default",
        "profiles": {
            "default": {
                "rules": {},
                "advanced_rules": [],
            }
        },
    }
    cfg_path.write_text(json.dumps(cfg_data, ensure_ascii=False, indent=2), encoding="utf-8")

    monkeypatch.setattr(main, "_get_config_path", lambda: str(cfg_path))
    monkeypatch.setattr(main, "_get_undo_log_path", lambda: str(undo_path))

    source = tmp_path / "source"
    target = tmp_path / "target"
    source.mkdir()
    target.mkdir()

    return {
        "root": tmp_path,
        "config": cfg_path,
        "undo": undo_path,
        "source": source,
        "target": target,
    }
