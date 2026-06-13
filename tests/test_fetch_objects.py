import hashlib
import json
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

from tools.fetch_objects import (
    FetchPlan,
    build_fetch_plan,
    destination_path_for,
    execute_fetch_plan,
    remote_path_for,
)


class FetchObjectsTests(unittest.TestCase):
    def test_remote_path_for_joins_remote_bucket_and_object_key(self):
        record = {
            "path": "资料/a.pdf",
            "object_key": "objects/sha256/aa/bb/hash/a.pdf",
            "size": 123,
            "sha256": "a" * 64,
        }

        remote = remote_path_for("ebookneo-r2-readonly", "tyut-ebooks-collection-neo", record)

        self.assertEqual(
            remote,
            "ebookneo-r2-readonly:tyut-ebooks-collection-neo/objects/sha256/aa/bb/hash/a.pdf",
        )

    def test_destination_path_for_preserves_manifest_path_under_download_root(self):
        record = {
            "path": "资料/数据结构/答案.txt",
            "object_key": "objects/sha256/aa/bb/hash/答案.txt",
            "size": 123,
            "sha256": "a" * 64,
        }

        destination = destination_path_for(Path("downloads"), record)

        self.assertEqual(destination, Path("downloads") / "资料" / "数据结构" / "答案.txt")

    def test_build_fetch_plan_counts_all_records_and_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            manifest = Path(tmp) / "files.jsonl"
            records = [
                {
                    "path": "资料/a.txt",
                    "object_key": "objects/sha256/aa/aa/" + "a" * 64 + "/a.txt",
                    "size": 10,
                    "sha256": "a" * 64,
                },
                {
                    "path": "@课程列表/empty.txt",
                    "object_key": "objects/sha256/e3/b0/" + "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855" + "/empty.txt",
                    "size": 0,
                    "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
                },
            ]
            manifest.write_text(
                "".join(json.dumps(record, ensure_ascii=False) + "\n" for record in records),
                encoding="utf-8",
            )

            plan = build_fetch_plan(
                manifest,
                Path(tmp) / "downloads",
                "ebookneo-r2-readonly",
                "tyut-ebooks-collection-neo",
                execute=False,
            )

        self.assertIsInstance(plan, FetchPlan)
        self.assertEqual(plan.total_records, 2)
        self.assertEqual(plan.downloads, 1)
        self.assertEqual(plan.zero_byte_files, 1)
        self.assertEqual(plan.total_bytes, 10)
        self.assertFalse(plan.execute)

    def test_build_fetch_plan_filters_exact_manifest_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            manifest = Path(tmp) / "files.jsonl"
            records = [
                {
                    "path": "资料/a.txt",
                    "object_key": "objects/sha256/aa/aa/" + "a" * 64 + "/a.txt",
                    "size": 10,
                    "sha256": "a" * 64,
                },
                {
                    "path": "资料/b.txt",
                    "object_key": "objects/sha256/bb/bb/" + "b" * 64 + "/b.txt",
                    "size": 20,
                    "sha256": "b" * 64,
                },
            ]
            manifest.write_text(
                "".join(json.dumps(record, ensure_ascii=False) + "\n" for record in records),
                encoding="utf-8",
            )

            plan = build_fetch_plan(
                manifest,
                Path(tmp) / "downloads",
                "ebookneo-r2-readonly",
                "tyut-ebooks-collection-neo",
                execute=False,
                path_filters=("资料/b.txt",),
            )

        self.assertEqual(plan.total_records, 1)
        self.assertEqual(plan.downloads, 1)
        self.assertEqual(plan.total_bytes, 20)
        self.assertEqual(plan.items[0].manifest_path, "资料/b.txt")

    def test_build_fetch_plan_filters_include_paths_on_directory_boundary(self):
        with tempfile.TemporaryDirectory() as tmp:
            manifest = Path(tmp) / "files.jsonl"
            records = [
                {
                    "path": "资料/数据结构/a.txt",
                    "object_key": "objects/sha256/aa/aa/" + "a" * 64 + "/a.txt",
                    "size": 10,
                    "sha256": "a" * 64,
                },
                {
                    "path": "资料/数据结构学/b.txt",
                    "object_key": "objects/sha256/bb/bb/" + "b" * 64 + "/b.txt",
                    "size": 20,
                    "sha256": "b" * 64,
                },
                {
                    "path": "课件/数据结构/c.txt",
                    "object_key": "objects/sha256/cc/cc/" + "c" * 64 + "/c.txt",
                    "size": 30,
                    "sha256": "c" * 64,
                },
            ]
            manifest.write_text(
                "".join(json.dumps(record, ensure_ascii=False) + "\n" for record in records),
                encoding="utf-8",
            )

            plan = build_fetch_plan(
                manifest,
                Path(tmp) / "downloads",
                "ebookneo-r2-readonly",
                "tyut-ebooks-collection-neo",
                execute=False,
                include_filters=("资料/数据结构",),
            )

        self.assertEqual(plan.total_records, 1)
        self.assertEqual(plan.downloads, 1)
        self.assertEqual(plan.total_bytes, 10)
        self.assertEqual(plan.items[0].manifest_path, "资料/数据结构/a.txt")

    def test_execute_fetch_plan_downloads_and_verifies_sha256(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            download_root = root / "downloads"
            content = b"download me"
            digest = hashlib.sha256(content).hexdigest()
            remote_source = root / "remote.txt"
            remote_source.write_bytes(content)
            manifest = root / "files.jsonl"
            record = {
                "path": "资料/sample.txt",
                "object_key": f"objects/sha256/{digest[:2]}/{digest[2:4]}/{digest}/sample.txt",
                "size": len(content),
                "sha256": digest,
            }
            manifest.write_text(json.dumps(record, ensure_ascii=False) + "\n", encoding="utf-8")
            plan = build_fetch_plan(
                manifest,
                download_root,
                "ebookneo-r2-readonly",
                "tyut-ebooks-collection-neo",
                execute=True,
            )
            commands: list[list[str]] = []

            def runner(command: list[str]) -> None:
                commands.append(command)
                Path(command[3]).write_bytes(remote_source.read_bytes())

            result = execute_fetch_plan(plan, runner, rclone_exe="rclone")

        self.assertEqual(result.downloaded, 1)
        self.assertEqual(result.zero_byte_files, 0)
        self.assertEqual(result.verified, 1)
        self.assertEqual(
            commands,
            [
                [
                    "rclone",
                    "copyto",
                    f"ebookneo-r2-readonly:tyut-ebooks-collection-neo/objects/sha256/{digest[:2]}/{digest[2:4]}/{digest}/sample.txt",
                    str(download_root / "资料" / "sample.txt"),
                ]
            ],
        )

    def test_execute_fetch_plan_can_stream_with_cat(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            download_root = root / "downloads"
            content = b"stream download"
            digest = hashlib.sha256(content).hexdigest()
            manifest = root / "files.jsonl"
            record = {
                "path": "资料/光学 补充作业（1）：杨氏干涉.pdf",
                "object_key": f"objects/sha256/{digest[:2]}/{digest[2:4]}/{digest}/光学 补充作业（1）：杨氏干涉.pdf",
                "size": len(content),
                "sha256": digest,
            }
            manifest.write_text(json.dumps(record, ensure_ascii=False) + "\n", encoding="utf-8")
            plan = build_fetch_plan(
                manifest,
                download_root,
                "ebookneo-r2-readonly",
                "tyut-ebooks-collection-neo",
                execute=True,
            )
            commands: list[list[str]] = []

            def runner(command: list[str], stdout) -> None:
                commands.append(command)
                stdout.write(content)

            result = execute_fetch_plan(plan, runner, rclone_exe="rclone", transfer_mode="cat")

        self.assertEqual(result.downloaded, 1)
        self.assertEqual(result.zero_byte_files, 0)
        self.assertEqual(result.verified, 1)
        self.assertEqual(
            commands,
            [
                [
                    "rclone",
                    "cat",
                    f"ebookneo-r2-readonly:tyut-ebooks-collection-neo/objects/sha256/{digest[:2]}/{digest[2:4]}/{digest}/光学 补充作业（1）：杨氏干涉.pdf",
                ]
            ],
        )

    def test_execute_fetch_plan_limits_parallel_download_jobs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            download_root = root / "downloads"
            records = []
            remote_contents = {}
            for index in range(3):
                content = f"download {index}".encode("utf-8")
                digest = hashlib.sha256(content).hexdigest()
                object_key = f"objects/sha256/{digest[:2]}/{digest[2:4]}/{digest}/sample-{index}.txt"
                remote_path = f"ebookneo-r2-readonly:tyut-ebooks-collection-neo/{object_key}"
                records.append(
                    {
                        "path": f"资料/sample-{index}.txt",
                        "object_key": object_key,
                        "size": len(content),
                        "sha256": digest,
                    }
                )
                remote_contents[remote_path] = content
            manifest = root / "files.jsonl"
            manifest.write_text(
                "".join(json.dumps(record, ensure_ascii=False) + "\n" for record in records),
                encoding="utf-8",
            )
            plan = build_fetch_plan(
                manifest,
                download_root,
                "ebookneo-r2-readonly",
                "tyut-ebooks-collection-neo",
                execute=True,
            )
            lock = threading.Lock()
            first_pair_started = threading.Event()
            active = 0
            started = 0
            max_active = 0

            def runner(command: list[str]) -> None:
                nonlocal active, started, max_active
                with lock:
                    active += 1
                    started += 1
                    max_active = max(max_active, active)
                    if started == 2:
                        first_pair_started.set()
                    wait_for_pair = started <= 2
                if wait_for_pair:
                    first_pair_started.wait(timeout=1)
                time.sleep(0.03)
                Path(command[3]).write_bytes(remote_contents[command[2]])
                with lock:
                    active -= 1

            result = execute_fetch_plan(plan, runner, rclone_exe="rclone", jobs=2)

        self.assertEqual(result.downloaded, 3)
        self.assertEqual(result.verified, 3)
        self.assertEqual(max_active, 2)

    def test_execute_fetch_plan_creates_zero_byte_files_without_remote_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = root / "files.jsonl"
            empty_sha = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
            record = {
                "path": "@课程列表/empty.txt",
                "object_key": f"objects/sha256/e3/b0/{empty_sha}/empty.txt",
                "size": 0,
                "sha256": empty_sha,
            }
            manifest.write_text(json.dumps(record, ensure_ascii=False) + "\n", encoding="utf-8")
            download_root = root / "downloads"
            plan = build_fetch_plan(
                manifest,
                download_root,
                "ebookneo-r2-readonly",
                "tyut-ebooks-collection-neo",
                execute=True,
            )
            commands: list[list[str]] = []

            result = execute_fetch_plan(plan, commands.append, rclone_exe="rclone")
            empty_content = (download_root / "@课程列表" / "empty.txt").read_bytes()

        self.assertEqual(result.downloaded, 0)
        self.assertEqual(result.zero_byte_files, 1)
        self.assertEqual(result.verified, 1)
        self.assertEqual(commands, [])
        self.assertEqual(empty_content, b"")

    def test_script_path_cli_supports_dry_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = root / "files.jsonl"
            record = {
                "path": "sample.txt",
                "object_key": "objects/sha256/" + "/".join(["ab", "cd", "a" * 64, "sample.txt"]),
                "size": 12,
                "sha256": "a" * 64,
            }
            manifest.write_text(json.dumps(record) + "\n", encoding="utf-8")

            result = subprocess.run(
                [
                    sys.executable,
                    "tools/fetch_objects.py",
                    "--manifest",
                    str(manifest),
                    "--download-root",
                    str(root / "downloads"),
                    "--jobs",
                    "3",
                    "--sample",
                    "1",
                ],
                cwd=Path(__file__).resolve().parents[1],
                capture_output=True,
                text=True,
            )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Mode: DRY-RUN", result.stdout)

    def test_script_path_cli_supports_include_filter(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = root / "files.jsonl"
            records = [
                {
                    "path": "资料/数据结构/a.txt",
                    "object_key": "objects/sha256/" + "/".join(["ab", "cd", "a" * 64, "a.txt"]),
                    "size": 12,
                    "sha256": "a" * 64,
                },
                {
                    "path": "课件/数据结构/b.txt",
                    "object_key": "objects/sha256/" + "/".join(["ef", "12", "b" * 64, "b.txt"]),
                    "size": 34,
                    "sha256": "b" * 64,
                },
            ]
            manifest.write_text(
                "".join(json.dumps(record, ensure_ascii=False) + "\n" for record in records),
                encoding="utf-8",
            )

            result = subprocess.run(
                [
                    sys.executable,
                    "tools/fetch_objects.py",
                    "--manifest",
                    str(manifest),
                    "--download-root",
                    str(root / "downloads"),
                    "--include",
                    "资料/数据结构",
                    "--sample",
                    "2",
                ],
                cwd=Path(__file__).resolve().parents[1],
                capture_output=True,
                text=True,
            )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Manifest records: 1", result.stdout)
        self.assertIn("资料/数据结构/a.txt", result.stdout)
        self.assertNotIn("课件/数据结构/b.txt", result.stdout)


if __name__ == "__main__":
    unittest.main()
