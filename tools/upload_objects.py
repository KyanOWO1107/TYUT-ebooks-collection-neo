from __future__ import annotations

import argparse
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.scan_manifest import real_source_for


REQUIRED_FIELDS = {"path", "object_key", "size", "sha256"}


@dataclass(frozen=True)
class UploadItem:
    source_path: str
    object_key: str
    sha256: str
    size: int
    remote_path: str


@dataclass(frozen=True)
class UploadPlan:
    total_records: int
    unique_uploads: int
    total_bytes: int
    execute: bool
    items: tuple[UploadItem, ...]


def load_manifest_records(manifest_path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    with manifest_path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            stripped = line.strip()
            if not stripped:
                continue
            record = json.loads(stripped)
            missing = REQUIRED_FIELDS - set(record)
            if missing:
                missing_text = ", ".join(sorted(missing))
                raise ValueError(f"{manifest_path}:{line_number} missing required fields: {missing_text}")
            if not isinstance(record["path"], str):
                raise ValueError(f"{manifest_path}:{line_number} path must be a string")
            if not isinstance(record["object_key"], str):
                raise ValueError(f"{manifest_path}:{line_number} object_key must be a string")
            if not isinstance(record["sha256"], str) or len(record["sha256"]) != 64:
                raise ValueError(f"{manifest_path}:{line_number} sha256 must be a 64-character string")
            if not isinstance(record["size"], int) or record["size"] < 0:
                raise ValueError(f"{manifest_path}:{line_number} size must be a non-negative integer")
            records.append(record)
    return records


def remote_path_for(remote: str, bucket: str, record: dict[str, Any]) -> str:
    return f"{remote}:{bucket}/{record['object_key'].lstrip('/')}"


def source_object_path(source_repo: Path, record: dict[str, Any]) -> Path:
    source_path = source_repo / record["path"]
    real_path, size, digest = real_source_for(source_repo, source_path)
    if size != record["size"]:
        raise ValueError(f"Manifest size mismatch for {record['path']}: expected {record['size']}, got {size}")
    if digest != record["sha256"]:
        raise ValueError(f"Manifest sha256 mismatch for {record['path']}: expected {record['sha256']}, got {digest}")
    return real_path


def build_upload_plan(
    manifest_path: Path,
    source_repo: Path,
    remote: str,
    bucket: str,
    execute: bool,
) -> UploadPlan:
    records = load_manifest_records(manifest_path)
    unique_by_sha: dict[str, UploadItem] = {}

    for record in records:
        if record["size"] == 0:
            continue
        digest = record["sha256"]
        if digest in unique_by_sha:
            continue
        real_path = source_object_path(source_repo, record)
        unique_by_sha[digest] = UploadItem(
            source_path=str(real_path),
            object_key=record["object_key"],
            sha256=digest,
            size=record["size"],
            remote_path=remote_path_for(remote, bucket, record),
        )

    items = tuple(unique_by_sha.values())
    return UploadPlan(
        total_records=len(records),
        unique_uploads=len(items),
        total_bytes=sum(item.size for item in items),
        execute=execute,
        items=items,
    )


def run_command(command: list[str]) -> None:
    subprocess.run(command, check=True)


def run_command_with_stdin(command: list[str], stdin) -> None:
    subprocess.run(command, stdin=stdin, check=True)


def run_json_command(command: list[str]) -> dict[str, object]:
    parsed = json.loads(run_text_command(command))
    if not isinstance(parsed, dict):
        raise ValueError(f"Expected JSON object from command: {' '.join(command)}")
    return parsed


def run_json_list_command(command: list[str]) -> list[dict[str, object]]:
    parsed = json.loads(run_text_command(command))
    if not isinstance(parsed, list):
        raise ValueError(f"Expected JSON list from command: {' '.join(command)}")
    records: list[dict[str, object]] = []
    for index, item in enumerate(parsed):
        if not isinstance(item, dict):
            raise ValueError(f"Expected object at JSON list index {index} from command: {' '.join(command)}")
        records.append(item)
    return records


def run_text_command(command: list[str]) -> str:
    result = subprocess.run(command, check=True, capture_output=True)
    return result.stdout.decode("utf-8")


def load_remote_inventory(
    rclone_exe: str,
    remote: str,
    bucket: str,
    runner=run_text_command,
) -> dict[str, int]:
    prefix = f"{remote}:{bucket}/objects"
    output = runner([rclone_exe, "lsf", "-R", "--files-only", "--format", "ps", prefix])
    inventory: dict[str, int] = {}
    for line_number, line in enumerate(output.splitlines(), start=1):
        if not line:
            continue
        path, separator, size_text = line.rpartition(";")
        if not separator or not path:
            raise ValueError(f"Remote inventory line {line_number} is not in path;size format")
        try:
            size = int(size_text)
        except ValueError as exc:
            raise ValueError(f"Remote inventory line {line_number} has invalid size: {size_text}") from exc
        inventory[f"objects/{path.lstrip('/')}"] = size
    return inventory


def existing_remote_file_matches_size(item: UploadItem, remote_stat: dict[str, object]) -> bool:
    is_dir = remote_stat.get("IsDir")
    size = remote_stat.get("Size")
    if is_dir is False:
        if not isinstance(size, int):
            raise ValueError(f"Remote stat has invalid size for {item.remote_path}: {size}")
        if size != item.size:
            raise ValueError(f"Remote size mismatch for {item.remote_path}: expected {item.size}, got {size}")
        return True
    return False


def execute_upload_plan(
    plan: UploadPlan,
    runner,
    rclone_exe: str,
    transfer_mode: str = "copyto",
    skip_existing: bool = False,
    stat_runner=None,
    remote_inventory: dict[str, int] | None = None,
    jobs: int = 1,
) -> int:
    if transfer_mode not in {"copyto", "rcat"}:
        raise ValueError(f"Unsupported transfer mode: {transfer_mode}")
    if jobs < 1:
        raise ValueError(f"jobs must be at least 1, got {jobs}")
    if stat_runner is None:
        stat_runner = run_json_command

    upload_items: list[UploadItem] = []
    for item in plan.items:
        source_path = Path(item.source_path)
        if not source_path.is_file():
            raise FileNotFoundError(f"Upload source does not exist: {source_path}")
        if skip_existing:
            if remote_inventory is None:
                remote_stat = stat_runner([rclone_exe, "lsjson", "--stat", item.remote_path])
                if existing_remote_file_matches_size(item, remote_stat):
                    continue
            elif item.object_key in remote_inventory:
                remote_size = remote_inventory[item.object_key]
                if remote_size != item.size:
                    raise ValueError(
                        f"Remote size mismatch for {item.remote_path}: expected {item.size}, got {remote_size}"
                    )
                continue
        upload_items.append(item)

    def upload_item(item: UploadItem) -> None:
        source_path = Path(item.source_path)
        if transfer_mode == "copyto":
            runner([rclone_exe, "copyto", str(source_path), item.remote_path])
        else:
            with source_path.open("rb") as handle:
                runner([rclone_exe, "rcat", item.remote_path], handle)

    if jobs == 1:
        for item in upload_items:
            upload_item(item)
    else:
        with ThreadPoolExecutor(max_workers=jobs) as executor:
            list(executor.map(upload_item, upload_items))
    return len(upload_items)


def format_bytes(size: int) -> str:
    if size >= 1024**3:
        return f"{size / 1024**3:.3f} GiB"
    if size >= 1024**2:
        return f"{size / 1024**2:.3f} MiB"
    if size >= 1024:
        return f"{size / 1024:.3f} KiB"
    return f"{size} B"


def print_plan(plan: UploadPlan, sample_count: int) -> None:
    mode = "EXECUTE" if plan.execute else "DRY-RUN"
    print(f"Mode: {mode}")
    print(f"Manifest records: {plan.total_records}")
    print(f"Unique uploads: {plan.unique_uploads}")
    print(f"Unique upload bytes: {plan.total_bytes} ({format_bytes(plan.total_bytes)})")
    if plan.items:
        print("Sample uploads:")
        for item in plan.items[:sample_count]:
            print(f"- {item.sha256} {format_bytes(item.size)}")
            print(f"  from: {item.source_path}")
            print(f"  to:   {item.remote_path}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Plan object uploads from a JSONL manifest.")
    parser.add_argument("--manifest", required=True, type=Path, help="Path to files.jsonl.")
    parser.add_argument("--source", required=True, type=Path, help="Path to the source resource repository.")
    parser.add_argument("--remote", default="ebookneo-r2", help="rclone remote name.")
    parser.add_argument("--bucket", default="tyut-ebooks-collection-neo", help="R2 bucket name.")
    parser.add_argument("--sample", type=int, default=5, help="Number of planned uploads to print.")
    parser.add_argument("--execute", action="store_true", help="Actually upload objects.")
    parser.add_argument(
        "--jobs",
        type=int,
        default=1,
        help="Number of uploads to run concurrently. Default keeps the original serial behavior.",
    )
    parser.add_argument(
        "--skip-existing",
        action="store_true",
        help="Before upload, skip a remote object only when rclone reports an existing file with the expected size.",
    )
    parser.add_argument(
        "--transfer-mode",
        choices=("copyto", "rcat"),
        default="copyto",
        help="Use copyto for normal path uploads or rcat to stream file bytes through stdin.",
    )
    parser.add_argument(
        "--rclone",
        default="rclone",
        help="Path to rclone executable. Use an absolute path if rclone is not in PATH.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    plan = build_upload_plan(
        args.manifest.resolve(),
        args.source.resolve(),
        args.remote,
        args.bucket,
        execute=args.execute,
    )
    print_plan(plan, args.sample)
    remote_inventory = None
    if args.execute and args.skip_existing:
        remote_inventory = load_remote_inventory(args.rclone, args.remote, args.bucket)
        print(f"Existing remote objects: {len(remote_inventory)}")
    if args.execute:
        runner = run_command if args.transfer_mode == "copyto" else run_command_with_stdin
        uploaded = execute_upload_plan(
            plan,
            runner,
            args.rclone,
            transfer_mode=args.transfer_mode,
            skip_existing=args.skip_existing,
            remote_inventory=remote_inventory,
            jobs=args.jobs,
        )
        print(f"Uploaded objects: {uploaded}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
