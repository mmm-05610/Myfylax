from fylax import main


def test_find_and_move_duplicates(sandbox):
    src = sandbox["source"]

    (src / "a.txt").write_text("same", encoding="utf-8")
    (src / "b.txt").write_text("same", encoding="utf-8")
    (src / "c.txt").write_text("different", encoding="utf-8")

    duplicates = main.find_duplicate_files(
        str(src),
        include_subfolders=False,
        skip_hidden=True,
        min_file_size=0,
    )

    assert len(duplicates) == 1

    result = main.handle_duplicates(
        duplicates,
        action="move_to_folder",
        duplicate_folder="Duplicates",
        keep_criteria="first",
        dry_run=False,
    )

    assert len(result["errors"]) == 0
    moved_count = len(result["moved"])
    assert moved_count == 1

    moved_target_a = src / "Duplicates" / "a.txt"
    moved_target_b = src / "Duplicates" / "b.txt"
    assert moved_target_a.exists() or moved_target_b.exists()


def test_duplicate_dry_run_delete(sandbox):
    src = sandbox["source"]

    (src / "x.bin").write_bytes(b"abc")
    (src / "y.bin").write_bytes(b"abc")

    duplicates = main.find_duplicate_files(str(src), include_subfolders=False, min_file_size=0)

    result = main.handle_duplicates(
        duplicates,
        action="delete",
        dry_run=True,
    )

    assert len(result["would-deleted"]) == 1
    assert (src / "x.bin").exists()
    assert (src / "y.bin").exists()
