# Fylax Full Testing Guide

This project now includes a complete automated test suite for the core engine and profile/rule behavior.

## 1) Test Scope

Automated test coverage includes:
- Rule engine (filename/date/size/enable-switch behavior)
- Core organize flow (move/copy/dry-run/unknown/preserve-tree/collision/target-root/protected files)
- Undo log and rollback behavior
- Profile CRUD and active profile switching
- Duplicate-file scan and handling
- Full work_documents 17-rule regression

GUI visual behavior is not fully headless-testable. Keep GUI checks as a manual acceptance step.

## 2) One-Click Full Automation (Windows)

From project root, run:

- tests/run_all_tests.bat

What it does:
1. Runs full pytest suite
2. Runs targeted work_documents regression
3. Runs coverage for core engine module fylax.main
4. Writes full log to tests/full_test_report.log

## 3) Command-Line Manual Run

From project root:

- python -m pytest -q
- python -m pytest -q tests/test_work_documents_profile.py
- python -m pytest --cov=fylax.main --cov-report=term-missing

## 4) Expected Pass Criteria

- Full suite: all tests pass (currently 24 passed, 1 skipped)
- work_documents regression: pass
- No failing assertions in organize/undo/duplicate/profile modules

## 5) GUI Manual Acceptance Checklist

Recommended after automated tests:
1. Open app and verify profile is work_documents.
2. Set source and target folders.
3. Enable auto-monitor mode and click start.
4. Create files matching 17 rules and verify destination folders.
5. Toggle auto-monitor off during a cycle and verify graceful stop.
6. Click undo and verify rollback behavior matches current design.
7. Confirm activity log messages are clear and continuous.

## 6) Troubleshooting

- If pytest is missing:
  - install: pip install -r requirements-dev.txt
- If GUI import is skipped:
  - install customtkinter in the active environment
- If tests fail in temp directories due safety guard:
  - test suite already uses allow_dangerous=True only in sandboxed tests
