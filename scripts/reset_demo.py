"""Delete only a marked isolated Demo Lab database, with explicit confirmation."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def reset_isolated_database(directory: Path, confirmed: bool):
    directory = directory.resolve()
    artifact_root = (ROOT / "artifacts").resolve()
    if artifact_root not in directory.parents:
        raise ValueError("Reset is restricted to a marked directory under this repository's artifacts folder.")
    marker = directory / "DEMO_LAB_ARTIFACT.json"
    if not marker.is_file() or json.loads(marker.read_text(encoding="utf-8-sig")).get("kind") != "echo-demo-lab":
        raise ValueError("Directory is not marked as an isolated Echo Demo Lab session.")
    if not confirmed:
        raise ValueError("Stop the demo services, then pass --confirm-delete-demo-state to delete this isolated demo's schedules, results, recordings and notifications.")
    for name in ("echo.db", "echo.db-wal", "echo.db-shm"):
        target = (directory / name).resolve()
        if target.parent != directory:
            raise ValueError("Refusing a database link outside the selected demo directory.")
        target.unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--confirm-delete-demo-state", action="store_true")
    args = parser.parse_args()
    reset_isolated_database(args.directory, args.confirm_delete_demo_state)
    print("Isolated Demo Lab state reset. Ordinary Echo data was not touched.")
