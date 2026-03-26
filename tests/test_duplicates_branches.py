from fylax import main


def _mk_same(src, names):
    for n in names:
        (src / n).write_text("same", encoding="utf-8")


def test_duplicate_skip_action_and_keep_shortest(sandbox):
    src = sandbox["source"]
    nested = src / "very" / "long" / "path"
    nested.mkdir(parents=True)

    _mk_same(src, ["a.txt"])
    (nested / "b.txt").write_text("same", encoding="utf-8")

    duplicates = main.find_duplicate_files(str(src), include_subfolders=True, min_file_size=0)
    result = main.handle_duplicates(
        duplicates,
        action="skip",
        keep_criteria="shortest_path",
        dry_run=False,
    )
    assert len(result["errors"]) == 0
    assert result["skipped"]


def test_duplicate_delete_action_non_dry(sandbox):
    src = sandbox["source"]
    _mk_same(src, ["x.txt", "y.txt"])

    duplicates = main.find_duplicate_files(str(src), include_subfolders=False, min_file_size=0)
    result = main.handle_duplicates(
        duplicates,
        action="delete",
        keep_criteria="largest_path",
        dry_run=False,
    )
    assert len(result["errors"]) == 0
    assert len(result["deleted"]) == 1
