import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from tools.scan_manifest import (
    build_manifest_record,
    iter_source_files,
    parse_lfs_pointer,
    resolve_lfs_object_path,
    write_manifest,
)


class ScanManifestTests(unittest.TestCase):
    def test_parse_valid_lfs_pointer(self):
        pointer = "\n".join(
            [
                "version https://git-lfs.github.com/spec/v1",
                "oid sha256:" + "a" * 64,
                "size 12345",
                "",
            ]
        )

        parsed = parse_lfs_pointer(pointer.encode("utf-8"))

        self.assertEqual(parsed.oid, "a" * 64)
        self.assertEqual(parsed.size, 12345)

    def test_rejects_non_lfs_pointer(self):
        parsed = parse_lfs_pointer(b"ordinary file content")

        self.assertIsNone(parsed)

    def test_resolve_lfs_object_path_uses_git_lfs_layout(self):
        repo = Path("repo")
        oid = "abcdef" + "0" * 58

        resolved = resolve_lfs_object_path(repo, oid)

        self.assertEqual(
            resolved,
            repo / ".git" / "lfs" / "objects" / "ab" / "cd" / oid,
        )

    def test_build_manifest_record_for_plain_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "资料" / "sample.txt"
            source.parent.mkdir()
            source.write_bytes(b"hello manifest")
            digest = hashlib.sha256(b"hello manifest").hexdigest()

            record = build_manifest_record(root, source, "2026-06-12")

        self.assertEqual(record["path"], "资料/sample.txt")
        self.assertEqual(record["sha256"], digest)
        self.assertEqual(record["size"], len(b"hello manifest"))
        self.assertEqual(record["storage"], "r2")
        self.assertEqual(record["visibility"], "private")
        self.assertEqual(record["updated_at"], "2026-06-12")
        self.assertEqual(
            record["object_key"],
            f"objects/sha256/{digest[:2]}/{digest[2:4]}/{digest}/sample.txt",
        )
        json.dumps(record, ensure_ascii=False)

    def test_build_manifest_record_for_lfs_pointer_uses_cached_object(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            real_content = b"real file content"
            digest = hashlib.sha256(real_content).hexdigest()
            lfs_object = root / ".git" / "lfs" / "objects" / digest[:2] / digest[2:4] / digest
            lfs_object.parent.mkdir(parents=True)
            lfs_object.write_bytes(real_content)

            source = root / "资料" / "sample.pdf"
            source.parent.mkdir()
            source.write_text(
                "\n".join(
                    [
                        "version https://git-lfs.github.com/spec/v1",
                        f"oid sha256:{digest}",
                        f"size {len(real_content)}",
                        "",
                    ]
                ),
                encoding="utf-8",
            )

            record = build_manifest_record(root, source, "2026-06-12")

        self.assertEqual(record["path"], "资料/sample.pdf")
        self.assertEqual(record["sha256"], digest)
        self.assertEqual(record["size"], len(real_content))

    def test_iter_source_files_can_limit_to_resource_roots(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text("metadata", encoding="utf-8")
            (root / "资料").mkdir()
            (root / "资料" / "sample.pdf").write_bytes(b"pdf")
            (root / "课件").mkdir()
            (root / "课件" / "slides.pptx").write_bytes(b"ppt")

            files = iter_source_files(root, include_roots=["资料"])

        self.assertEqual([path.name for path in files], ["sample.pdf"])

    def test_write_manifest_reuses_object_key_for_duplicate_sha256(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = root / "资料" / "a.txt"
            second = root / "资料" / "b.txt"
            first.parent.mkdir()
            first.write_bytes(b"same content")
            second.write_bytes(b"same content")
            output = root / "manifest.jsonl"

            write_manifest(root, output, include_roots=["资料"])

            records = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]

        self.assertEqual(len(records), 2)
        self.assertEqual(records[0]["sha256"], records[1]["sha256"])
        self.assertEqual(records[0]["object_key"], records[1]["object_key"])


if __name__ == "__main__":
    unittest.main()
