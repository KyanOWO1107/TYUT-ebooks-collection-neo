from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path


POINTER_HEADER = b"version https://git-lfs.github.com/spec/v1"


@dataclass(frozen=True)
class LfsPointer:
    oid: str
    size: int


def parse_lfs_pointer(content: bytes) -> LfsPointer | None:
    lines = content.splitlines()
    if not lines or lines[0] != POINTER_HEADER:
        return None

    oid: str | None = None
    declared_size: int | None = None
    for raw_line in lines[1:]:
        line = raw_line.decode("utf-8", errors="strict")
        if line.startswith("oid sha256:"):
            candidate = line.removeprefix("oid sha256:")
            if len(candidate) != 64 or any(char not in "0123456789abcdef" for char in candidate):
                return None
            oid = candidate
        elif line.startswith("size "):
            size_text = line.removeprefix("size ")
            if not size_text.isdecimal():
                return None
            declared_size = int(size_text)

    if oid is None or declared_size is None:
        return None
    return LfsPointer(oid=oid, size=declared_size)


def resolve_lfs_object_path(repo_root: Path, oid: str) -> Path:
    return repo_root / ".git" / "lfs" / "objects" / oid[:2] / oid[2:4] / oid


def sha256_file(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def normalized_relative_path(repo_root: Path, source_path: Path) -> str:
    return source_path.relative_to(repo_root).as_posix()


def object_key_for(path: Path, digest: str) -> str:
    return f"objects/sha256/{digest[:2]}/{digest[2:4]}/{digest}/{path.name}"


def real_source_for(repo_root: Path, source_path: Path) -> tuple[Path, int, str]:
    content = source_path.read_bytes()
    pointer = parse_lfs_pointer(content) if len(content) <= 512 else None
    if pointer is None:
        digest = hashlib.sha256(content).hexdigest()
        return source_path, len(content), digest

    object_path = resolve_lfs_object_path(repo_root, pointer.oid)
    if not object_path.is_file():
        raise FileNotFoundError(f"LFS object not found for {source_path}: {object_path}")

    actual_size = object_path.stat().st_size
    if actual_size != pointer.size:
        raise ValueError(
            f"LFS size mismatch for {source_path}: pointer says {pointer.size}, object has {actual_size}"
        )

    actual_digest = sha256_file(object_path)
    if actual_digest != pointer.oid:
        raise ValueError(f"LFS sha256 mismatch for {source_path}: expected {pointer.oid}, got {actual_digest}")

    return object_path, actual_size, actual_digest


def build_manifest_record(repo_root: Path, source_path: Path, updated_at: str) -> dict[str, object]:
    repo_root = repo_root.resolve()
    source_path = source_path.resolve()
    _, size, digest = real_source_for(repo_root, source_path)
    relative_path = normalized_relative_path(repo_root, source_path)
    return {
        "path": relative_path,
        "object_key": object_key_for(source_path, digest),
        "size": size,
        "sha256": digest,
        "storage": "r2",
        "visibility": "private",
        "updated_at": updated_at,
    }


def normalize_duplicate_object_keys(records: list[dict[str, object]]) -> list[dict[str, object]]:
    object_key_by_sha: dict[str, str] = {}
    normalized: list[dict[str, object]] = []
    for record in records:
        digest = record["sha256"]
        if not isinstance(digest, str):
            raise TypeError(f"sha256 must be a string: {digest!r}")
        canonical_object_key = object_key_by_sha.setdefault(digest, str(record["object_key"]))
        normalized_record = dict(record)
        normalized_record["object_key"] = canonical_object_key
        normalized.append(normalized_record)
    return normalized


def iter_source_files(repo_root: Path, include_roots: list[str] | None = None) -> list[Path]:
    ignored_parts = {".git"}
    allowed_roots: set[Path] | None = None
    if include_roots:
        allowed_roots = {Path(root) for root in include_roots}

    files: list[Path] = []
    for path in repo_root.rglob("*"):
        if not path.is_file():
            continue
        relative_path = path.relative_to(repo_root)
        if any(part in ignored_parts for part in relative_path.parts):
            continue
        if allowed_roots is not None and not any(
            relative_path == allowed_root or relative_path.is_relative_to(allowed_root)
            for allowed_root in allowed_roots
        ):
            continue
        files.append(path)
    return sorted(files, key=lambda item: item.relative_to(repo_root).as_posix())


def write_manifest(
    repo_root: Path,
    output_path: Path,
    limit: int | None = None,
    include_roots: list[str] | None = None,
) -> int:
    updated_at = date.today().isoformat()
    files = iter_source_files(repo_root, include_roots=include_roots)
    if limit is not None:
        files = files[:limit]

    records = normalize_duplicate_object_keys(
        [build_manifest_record(repo_root, source_path, updated_at) for source_path in files]
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="\n") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True))
            handle.write("\n")
    return len(files)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate a JSONL manifest from a Git/LFS resource repository.")
    parser.add_argument("--source", required=True, type=Path, help="Path to the source repository.")
    parser.add_argument("--output", required=True, type=Path, help="Path to write files.jsonl.")
    parser.add_argument("--limit", type=int, default=None, help="Optional maximum number of source files to scan.")
    parser.add_argument(
        "--include",
        action="append",
        default=None,
        help="Source-relative root to include. Repeat for multiple roots.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    source = args.source.resolve()
    if not source.is_dir():
        raise SystemExit(f"Source directory does not exist: {source}")
    count = write_manifest(source, args.output.resolve(), args.limit, include_roots=args.include)
    print(f"Wrote {count} manifest records to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
