import json
import tempfile
import unittest
from pathlib import Path

from tools.upload_objects import (
    UploadPlan,
    build_upload_plan,
    load_manifest_records,
    remote_path_for,
)


class UploadObjectsTests(unittest.TestCase):
    def test_load_manifest_records_rejects_missing_required_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            manifest = Path(tmp) / "files.jsonl"
            manifest.write_text(json.dumps({"path": "资料/a.pdf"}) + "\n", encoding="utf-8")

            with self.assertRaises(ValueError):
                load_manifest_records(manifest)

    def test_remote_path_for_joins_remote_bucket_and_object_key(self):
        record = {
            "path": "资料/a.pdf",
            "object_key": "objects/sha256/aa/bb/hash/a.pdf",
            "size": 123,
            "sha256": "a" * 64,
        }

        remote = remote_path_for("ebookneo-r2", "tyut-ebooks-collection-neo", record)

        self.assertEqual(
            remote,
            "ebookneo-r2:tyut-ebooks-collection-neo/objects/sha256/aa/bb/hash/a.pdf",
        )

    def test_build_upload_plan_deduplicates_by_sha256(self):
        with tempfile.TemporaryDirectory() as tmp:
            manifest = Path(tmp) / "files.jsonl"
            source_repo = Path(tmp) / "source"
            source_repo.mkdir()
            digest = "b" * 64
            records = [
                {
                    "path": "资料/a.pdf",
                    "object_key": "objects/sha256/bb/bb/hash/a.pdf",
                    "size": 10,
                    "sha256": digest,
                },
                {
                    "path": "资料/copy.pdf",
                    "object_key": "objects/sha256/bb/bb/hash/a.pdf",
                    "size": 10,
                    "sha256": digest,
                },
            ]
            manifest.write_text(
                "".join(json.dumps(record, ensure_ascii=False) + "\n" for record in records),
                encoding="utf-8",
            )

            plan = build_upload_plan(
                manifest,
                source_repo,
                "ebookneo-r2",
                "tyut-ebooks-collection-neo",
                execute=False,
            )

        self.assertIsInstance(plan, UploadPlan)
        self.assertEqual(plan.total_records, 2)
        self.assertEqual(plan.unique_uploads, 1)
        self.assertEqual(plan.total_bytes, 10)
        self.assertFalse(plan.execute)
        self.assertEqual(len(plan.items), 1)

    def test_build_upload_plan_skips_zero_byte_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            manifest = Path(tmp) / "files.jsonl"
            source_repo = Path(tmp) / "source"
            source_repo.mkdir()
            record = {
                "path": "@课程列表/empty",
                "object_key": "objects/sha256/e3/b0/hash/empty",
                "size": 0,
                "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
            }
            manifest.write_text(json.dumps(record, ensure_ascii=False) + "\n", encoding="utf-8")

            plan = build_upload_plan(
                manifest,
                source_repo,
                "ebookneo-r2",
                "tyut-ebooks-collection-neo",
                execute=False,
            )

        self.assertEqual(plan.total_records, 1)
        self.assertEqual(plan.unique_uploads, 0)
        self.assertEqual(plan.total_bytes, 0)
        self.assertEqual(plan.items, ())


if __name__ == "__main__":
    unittest.main()
