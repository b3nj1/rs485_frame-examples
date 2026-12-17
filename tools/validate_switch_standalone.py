"""Validate the switch.yaml / switch_secondary.yaml standalone test harness through a real
`esphome config` run, across the four target platforms in
hayward/aqualogic/tests/switch/test.*.yaml.

These packages aren't wired into any example-device*.yaml yet (that's separate follow-up work), so
tools/validate_examples.py's entry-point sweep doesn't exercise them. This script is the analogous
check for that standalone harness: same local-patching approach as validate_examples.py
(minus the external_components handling: the component is built into stock ESPHome), but against
hayward/aqualogic/tests/switch/test.*.yaml instead of the example-device*.yaml entry points.

Usage:
    python3 tools/validate_switch_standalone.py
"""

import argparse
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

REPO_ROOT = Path(__file__).resolve().parent.parent
HARNESS_DIRS = [
    REPO_ROOT / "hayward" / "aqualogic" / "tests" / "switch",
    REPO_ROOT / "hayward" / "aqualogic" / "tests" / "response_monitor",
]
# The harness's test.*.yaml files !include ../../{switch,switch_secondary,bus}.yaml (relative to
# hayward/aqualogic/tests/switch/), so each per-platform run needs the whole family directory
# alongside it, not just the harness subdirectory in isolation.
FAMILY_DIR = REPO_ROOT / "hayward" / "aqualogic"

def validate_one(test_file: Path, workdir: Path) -> tuple[bool, str]:
    case_dir = workdir / test_file.parent.name / test_file.stem / "hayward" / "aqualogic"
    shutil.copytree(FAMILY_DIR, case_dir)
    run_dir = case_dir / "tests" / test_file.parent.name

    result = subprocess.run(
        ["esphome", "config", test_file.name],
        cwd=run_dir,
        capture_output=True,
        text=True,
    )
    return result.returncode == 0, result.stdout + result.stderr


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.parse_args()

    if shutil.which("esphome") is None:
        print("error: `esphome` not found on PATH -- pip install esphome first.", file=sys.stderr)
        return 2

    test_files = sorted(f for d in HARNESS_DIRS for f in d.glob("test.*.yaml"))
    if not test_files:
        print(f"error: no test.*.yaml files found under {HARNESS_DIRS}", file=sys.stderr)
        return 2

    failures = []
    with tempfile.TemporaryDirectory(prefix="rs485_frame_validate_switch_") as tmp:
        workdir = Path(tmp)
        for test_file in test_files:
            ok, output = validate_one(test_file, workdir)
            status = "OK" if ok else "FAIL"
            print(f"[{status}] {test_file.parent.name}/{test_file.name}")
            if not ok:
                failures.append(test_file.name)
                print(output)

    if failures:
        print(f"\n{len(failures)} platform(s) failed validation:", file=sys.stderr)
        for f in failures:
            print(f"  - {f}", file=sys.stderr)
        return 1

    print(f"\nAll {len(test_files)} platform configs validated OK.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
