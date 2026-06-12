import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools.verify_manifest import (
    VerificationIssue,
    VerificationResult,
    verify_manifest,
)


class VerifyManifestTests(unittest.TestCase):
    def test_verify_manifest_accepts_matching_download_tree(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            download_root = root / "downloads"
            content = b"verified bytes"
            digest = hashlib.sha256(content).hexdigest()
            target = download_root / "资料" / "sample.txt"
            target.parent.mkdir(parents=True)
            target.write_bytes(content)
            manifest = root / "files.jsonl"
            record = {
                "path": "资料/sample.txt",
                "object_key": f"objects/sha256/{digest[:2]}/{digest[2:4]}/{digest}/sample.txt",
                "size": len(content),
                "sha256": digest,
            }
            manifest.write_text(json.dumps(record, ensure_ascii=False) + "\n", encoding="utf-8")

            result = verify_manifest(manifest, download_root)

        self.assertIsInstance(result, VerificationResult)
        self.assertTrue(result.ok)
        self.assertEqual(result.total_records, 1)
        self.assertEqual(result.verified_files, 1)
        self.assertEqual(result.total_bytes, len(content))
        self.assertEqual(result.issues, ())

    def test_verify_manifest_reports_missing_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            digest = hashlib.sha256(b"missing").hexdigest()
            manifest = root / "files.jsonl"
            record = {
                "path": "资料/missing.txt",
                "object_key": f"objects/sha256/{digest[:2]}/{digest[2:4]}/{digest}/missing.txt",
                "size": len(b"missing"),
                "sha256": digest,
            }
            manifest.write_text(json.dumps(record, ensure_ascii=False) + "\n", encoding="utf-8")

            result = verify_manifest(manifest, root / "downloads")

        self.assertFalse(result.ok)
        self.assertEqual(
            result.issues,
            (VerificationIssue(kind="missing", path="资料/missing.txt", message="file is missing"),),
        )

    def test_verify_manifest_reports_size_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            download_root = root / "downloads"
            content = b"abc"
            digest = hashlib.sha256(content).hexdigest()
            target = download_root / "资料" / "size.txt"
            target.parent.mkdir(parents=True)
            target.write_bytes(content)
            manifest = root / "files.jsonl"
            record = {
                "path": "资料/size.txt",
                "object_key": f"objects/sha256/{digest[:2]}/{digest[2:4]}/{digest}/size.txt",
                "size": len(content) + 1,
                "sha256": digest,
            }
            manifest.write_text(json.dumps(record, ensure_ascii=False) + "\n", encoding="utf-8")

            result = verify_manifest(manifest, download_root)

        self.assertFalse(result.ok)
        self.assertEqual(result.issues[0].kind, "size_mismatch")
        self.assertIn("expected 4, got 3", result.issues[0].message)

    def test_verify_manifest_reports_sha256_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            download_root = root / "downloads"
            target = download_root / "资料" / "hash.txt"
            target.parent.mkdir(parents=True)
            target.write_bytes(b"actual")
            manifest = root / "files.jsonl"
            record = {
                "path": "资料/hash.txt",
                "object_key": "objects/sha256/00/00/" + "0" * 64 + "/hash.txt",
                "size": len(b"actual"),
                "sha256": "0" * 64,
            }
            manifest.write_text(json.dumps(record, ensure_ascii=False) + "\n", encoding="utf-8")

            result = verify_manifest(manifest, download_root)

        self.assertFalse(result.ok)
        self.assertEqual(result.issues[0].kind, "sha256_mismatch")

    def test_verify_manifest_reports_extra_files_by_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            download_root = root / "downloads"
            content = b"known"
            digest = hashlib.sha256(content).hexdigest()
            known = download_root / "资料" / "known.txt"
            known.parent.mkdir(parents=True)
            known.write_bytes(content)
            extra = download_root / "资料" / "extra.txt"
            extra.write_bytes(b"extra")
            manifest = root / "files.jsonl"
            record = {
                "path": "资料/known.txt",
                "object_key": f"objects/sha256/{digest[:2]}/{digest[2:4]}/{digest}/known.txt",
                "size": len(content),
                "sha256": digest,
            }
            manifest.write_text(json.dumps(record, ensure_ascii=False) + "\n", encoding="utf-8")

            result = verify_manifest(manifest, download_root)

        self.assertFalse(result.ok)
        self.assertEqual(result.issues[-1].kind, "extra")
        self.assertEqual(result.issues[-1].path, "资料/extra.txt")

    def test_script_path_cli_returns_zero_when_manifest_matches(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            download_root = root / "downloads"
            content = b"cli verify"
            digest = hashlib.sha256(content).hexdigest()
            target = download_root / "sample.txt"
            target.parent.mkdir(parents=True)
            target.write_bytes(content)
            manifest = root / "files.jsonl"
            record = {
                "path": "sample.txt",
                "object_key": f"objects/sha256/{digest[:2]}/{digest[2:4]}/{digest}/sample.txt",
                "size": len(content),
                "sha256": digest,
            }
            manifest.write_text(json.dumps(record) + "\n", encoding="utf-8")

            result = subprocess.run(
                [
                    sys.executable,
                    "tools/verify_manifest.py",
                    "--manifest",
                    str(manifest),
                    "--download-root",
                    str(download_root),
                ],
                cwd=Path(__file__).resolve().parents[1],
                capture_output=True,
                text=True,
            )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Status: OK", result.stdout)


if __name__ == "__main__":
    unittest.main()
