from __future__ import annotations

import argparse
import hashlib
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.upload_objects import format_bytes, load_manifest_records

EMPTY_SHA256 = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"


@dataclass(frozen=True)
class FetchItem:
    manifest_path: str
    object_key: str
    sha256: str
    size: int
    remote_path: str
    destination_path: str


@dataclass(frozen=True)
class FetchPlan:
    total_records: int
    downloads: int
    zero_byte_files: int
    total_bytes: int
    execute: bool
    items: tuple[FetchItem, ...]
    zero_items: tuple[FetchItem, ...]


@dataclass(frozen=True)
class FetchResult:
    downloaded: int
    zero_byte_files: int
    verified: int


def remote_path_for(remote: str, bucket: str, record: dict[str, Any]) -> str:
    return f"{remote}:{bucket}/{record['object_key'].lstrip('/')}"


def destination_path_for(download_root: Path, record: dict[str, Any]) -> Path:
    relative = Path(record["path"])
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError(f"Unsafe manifest path: {record['path']}")
    return download_root / relative


def normalize_manifest_path(path: str) -> str:
    return path.replace("\\", "/").strip("/")


def path_matches_filters(
    manifest_path: str,
    path_filters: tuple[str, ...],
    include_filters: tuple[str, ...],
) -> bool:
    if not path_filters and not include_filters:
        return True

    normalized_path = normalize_manifest_path(manifest_path)
    exact_paths = {normalize_manifest_path(path) for path in path_filters}
    if normalized_path in exact_paths:
        return True

    for include in include_filters:
        normalized_include = normalize_manifest_path(include)
        if normalized_path == normalized_include or normalized_path.startswith(f"{normalized_include}/"):
            return True

    return False


def build_fetch_plan(
    manifest_path: Path,
    download_root: Path,
    remote: str,
    bucket: str,
    execute: bool,
    path_filters: tuple[str, ...] = (),
    include_filters: tuple[str, ...] = (),
) -> FetchPlan:
    records = load_manifest_records(manifest_path)
    items: list[FetchItem] = []
    zero_items: list[FetchItem] = []

    for record in records:
        if not path_matches_filters(record["path"], path_filters, include_filters):
            continue
        if record["size"] == 0:
            if record["sha256"] != EMPTY_SHA256:
                raise ValueError(f"0-byte record has non-empty sha256: {record['path']}")
            zero_items.append(
                FetchItem(
                    manifest_path=record["path"],
                    object_key=record["object_key"],
                    sha256=record["sha256"],
                    size=record["size"],
                    remote_path=remote_path_for(remote, bucket, record),
                    destination_path=str(destination_path_for(download_root, record)),
                )
            )
            continue
        items.append(
            FetchItem(
                manifest_path=record["path"],
                object_key=record["object_key"],
                sha256=record["sha256"],
                size=record["size"],
                remote_path=remote_path_for(remote, bucket, record),
                destination_path=str(destination_path_for(download_root, record)),
            )
        )

    return FetchPlan(
        total_records=len(items) + len(zero_items),
        downloads=len(items),
        zero_byte_files=len(zero_items),
        total_bytes=sum(item.size for item in items),
        execute=execute,
        items=tuple(items),
        zero_items=tuple(zero_items),
    )


def run_command(command: list[str]) -> None:
    subprocess.run(command, check=True)


def run_command_to_stdout(command: list[str], stdout) -> None:
    subprocess.run(command, stdout=stdout, check=True)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_download(path: Path, expected_size: int, expected_sha256: str, manifest_path: str) -> None:
    if not path.is_file():
        raise FileNotFoundError(f"Downloaded file does not exist: {path}")
    actual_size = path.stat().st_size
    if actual_size != expected_size:
        raise ValueError(f"Downloaded size mismatch for {manifest_path}: expected {expected_size}, got {actual_size}")
    actual_sha256 = sha256_file(path)
    if actual_sha256 != expected_sha256:
        raise ValueError(f"Downloaded sha256 mismatch for {manifest_path}: expected {expected_sha256}, got {actual_sha256}")


def execute_fetch_plan(
    plan: FetchPlan,
    runner,
    rclone_exe: str,
    transfer_mode: str = "copyto",
    jobs: int = 1,
) -> FetchResult:
    if transfer_mode not in {"copyto", "cat"}:
        raise ValueError(f"Unsupported transfer mode: {transfer_mode}")
    if jobs < 1:
        raise ValueError(f"jobs must be at least 1, got {jobs}")

    def download_item(item: FetchItem) -> None:
        destination = Path(item.destination_path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        if transfer_mode == "copyto":
            runner([rclone_exe, "copyto", item.remote_path, str(destination)])
        else:
            with destination.open("wb") as handle:
                runner([rclone_exe, "cat", item.remote_path], handle)
        verify_download(destination, item.size, item.sha256, item.manifest_path)

    if jobs == 1:
        for item in plan.items:
            download_item(item)
    else:
        with ThreadPoolExecutor(max_workers=jobs) as executor:
            list(executor.map(download_item, plan.items))

    zero_byte_files = 0
    for item in _zero_byte_items_from_plan(plan):
        destination = Path(item.destination_path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(b"")
        verify_download(destination, 0, EMPTY_SHA256, item.manifest_path)
        zero_byte_files += 1

    return FetchResult(
        downloaded=len(plan.items),
        zero_byte_files=zero_byte_files,
        verified=len(plan.items) + zero_byte_files,
    )


def _zero_byte_items_from_plan(plan: FetchPlan) -> tuple[FetchItem, ...]:
    return plan.zero_items


def print_plan(plan: FetchPlan, sample_count: int) -> None:
    mode = "EXECUTE" if plan.execute else "DRY-RUN"
    print(f"Mode: {mode}")
    print(f"Manifest records: {plan.total_records}")
    print(f"Downloads: {plan.downloads}")
    print(f"0-byte local files: {plan.zero_byte_files}")
    print(f"Download bytes: {plan.total_bytes} ({format_bytes(plan.total_bytes)})")
    if plan.items:
        print("Sample downloads:")
        for item in plan.items[:sample_count]:
            print(f"- {item.manifest_path}")
            print(f"  sha256: {item.sha256} {format_bytes(item.size)}")
            print(f"  from: {item.remote_path}")
            print(f"  to:   {item.destination_path}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Fetch objects from R2 using a JSONL manifest.")
    parser.add_argument("--manifest", required=True, type=Path, help="Path to files.jsonl.")
    parser.add_argument("--download-root", default=Path("downloads"), type=Path, help="Local download root.")
    parser.add_argument("--remote", default="ebookneo-r2-readonly", help="rclone read-only remote name.")
    parser.add_argument("--bucket", default="tyut-ebooks-collection-neo", help="R2 bucket name.")
    parser.add_argument("--sample", type=int, default=5, help="Number of planned downloads to print.")
    parser.add_argument(
        "--path",
        action="append",
        default=[],
        help="Download an exact manifest path. Repeat this option to select multiple files.",
    )
    parser.add_argument(
        "--include",
        action="append",
        default=[],
        help="Download files whose manifest paths are under this directory prefix. Repeat for multiple folders.",
    )
    parser.add_argument("--execute", action="store_true", help="Actually download objects.")
    parser.add_argument(
        "--jobs",
        type=int,
        default=1,
        help="Number of downloads to run concurrently. Default keeps the original serial behavior.",
    )
    parser.add_argument(
        "--transfer-mode",
        choices=("copyto", "cat"),
        default="copyto",
        help="Use copyto for normal path downloads or cat to stream remote bytes through stdout.",
    )
    parser.add_argument(
        "--rclone",
        default="rclone",
        help="Path to rclone executable. Use an absolute path if rclone is not in PATH.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    plan = build_fetch_plan(
        args.manifest.resolve(),
        args.download_root.resolve(),
        args.remote,
        args.bucket,
        execute=args.execute,
        path_filters=tuple(args.path),
        include_filters=tuple(args.include),
    )
    print_plan(plan, args.sample)
    if args.execute:
        runner = run_command if args.transfer_mode == "copyto" else run_command_to_stdout
        result = execute_fetch_plan(plan, runner, args.rclone, transfer_mode=args.transfer_mode, jobs=args.jobs)
        print(f"Downloaded objects: {result.downloaded}")
        print(f"0-byte local files: {result.zero_byte_files}")
        print(f"Verified files: {result.verified}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
