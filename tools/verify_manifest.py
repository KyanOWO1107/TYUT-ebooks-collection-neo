from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.fetch_objects import destination_path_for, sha256_file
from tools.upload_objects import format_bytes, load_manifest_records


@dataclass(frozen=True)
class VerificationIssue:
    kind: str
    path: str
    message: str


@dataclass(frozen=True)
class VerificationResult:
    total_records: int
    verified_files: int
    total_bytes: int
    issues: tuple[VerificationIssue, ...]

    @property
    def ok(self) -> bool:
        return not self.issues


def relative_manifest_path(download_root: Path, path: Path) -> str:
    return path.relative_to(download_root).as_posix()


def iter_local_files(download_root: Path) -> tuple[Path, ...]:
    if not download_root.exists():
        return ()
    return tuple(sorted(path for path in download_root.rglob("*") if path.is_file()))


def verify_manifest(manifest_path: Path, download_root: Path) -> VerificationResult:
    records = load_manifest_records(manifest_path)
    issues: list[VerificationIssue] = []
    expected_paths: set[str] = set()
    verified_files = 0
    total_bytes = 0

    for record in records:
        manifest_file_path = record["path"]
        expected_paths.add(manifest_file_path)
        destination = destination_path_for(download_root, record)
        if not destination.is_file():
            issues.append(VerificationIssue("missing", manifest_file_path, "file is missing"))
            continue

        expected_size = record["size"]
        actual_size = destination.stat().st_size
        if actual_size != expected_size:
            issues.append(
                VerificationIssue(
                    "size_mismatch",
                    manifest_file_path,
                    f"expected {expected_size}, got {actual_size}",
                )
            )
            continue

        expected_sha256 = record["sha256"]
        actual_sha256 = sha256_file(destination)
        if actual_sha256 != expected_sha256:
            issues.append(
                VerificationIssue(
                    "sha256_mismatch",
                    manifest_file_path,
                    f"expected {expected_sha256}, got {actual_sha256}",
                )
            )
            continue

        verified_files += 1
        total_bytes += expected_size

    for local_file in iter_local_files(download_root):
        relative_path = relative_manifest_path(download_root, local_file)
        if relative_path not in expected_paths:
            issues.append(VerificationIssue("extra", relative_path, "file is not present in manifest"))

    return VerificationResult(
        total_records=len(records),
        verified_files=verified_files,
        total_bytes=total_bytes,
        issues=tuple(issues),
    )


def print_result(result: VerificationResult) -> None:
    status = "OK" if result.ok else "FAILED"
    print(f"Status: {status}")
    print(f"Manifest records: {result.total_records}")
    print(f"Verified files: {result.verified_files}")
    print(f"Verified bytes: {result.total_bytes} ({format_bytes(result.total_bytes)})")
    print(f"Issues: {len(result.issues)}")
    for issue in result.issues:
        print(f"- {issue.kind}: {issue.path}: {issue.message}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Verify a local download tree against a JSONL manifest.")
    parser.add_argument("--manifest", required=True, type=Path, help="Path to files.jsonl.")
    parser.add_argument("--download-root", default=Path("downloads"), type=Path, help="Local download root.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    result = verify_manifest(args.manifest.resolve(), args.download_root.resolve())
    print_result(result)
    return 0 if result.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
