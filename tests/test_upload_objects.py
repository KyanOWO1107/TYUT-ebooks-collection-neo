import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools.upload_objects import (
    UploadPlan,
    build_upload_plan,
    execute_upload_plan,
    load_remote_inventory,
    load_manifest_records,
    remote_path_for,
    run_text_command,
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

    def test_load_remote_inventory_returns_object_keys_and_sizes(self):
        commands: list[list[str]] = []

        def runner(command: list[str]) -> str:
            commands.append(command)
            return "sha256/aa/bb/hash/a.pdf;123\n"

        inventory = load_remote_inventory("rclone", "ebookneo-r2", "tyut-ebooks-collection-neo", runner=runner)

        self.assertEqual(inventory, {"objects/sha256/aa/bb/hash/a.pdf": 123})
        self.assertEqual(
            commands,
            [["rclone", "lsf", "-R", "--files-only", "--format", "ps", "ebookneo-r2:tyut-ebooks-collection-neo/objects"]],
        )

    def test_run_text_command_decodes_utf8_output(self):
        original_run = subprocess.run

        class Result:
            stdout = "sha256/aa/bb/hash/高等数学.pdf;123\n".encode("utf-8")

        def fake_run(command: list[str], **kwargs):
            return Result()

        try:
            subprocess.run = fake_run
            output = run_text_command(["rclone", "lsf"])
        finally:
            subprocess.run = original_run

        self.assertEqual(output, "sha256/aa/bb/hash/高等数学.pdf;123\n")

    def test_build_upload_plan_deduplicates_by_sha256(self):
        with tempfile.TemporaryDirectory() as tmp:
            manifest = Path(tmp) / "files.jsonl"
            source_repo = Path(tmp) / "source"
            (source_repo / "资料").mkdir(parents=True)
            content = b"same file"
            digest = hashlib.sha256(content).hexdigest()
            (source_repo / "资料" / "a.pdf").write_bytes(content)
            (source_repo / "资料" / "copy.pdf").write_bytes(content)
            records = [
                {
                    "path": "资料/a.pdf",
                    "object_key": f"objects/sha256/{digest[:2]}/{digest[2:4]}/{digest}/a.pdf",
                    "size": len(content),
                    "sha256": digest,
                },
                {
                    "path": "资料/copy.pdf",
                    "object_key": f"objects/sha256/{digest[:2]}/{digest[2:4]}/{digest}/a.pdf",
                    "size": len(content),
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
        self.assertEqual(plan.total_bytes, len(content))
        self.assertFalse(plan.execute)
        self.assertEqual(len(plan.items), 1)

    def test_build_upload_plan_uses_lfs_cached_object_for_pointer(self):
        with tempfile.TemporaryDirectory() as tmp:
            source_repo = Path(tmp) / "source"
            real_content = b"real pdf bytes"
            digest = hashlib.sha256(real_content).hexdigest()
            lfs_object = source_repo / ".git" / "lfs" / "objects" / digest[:2] / digest[2:4] / digest
            lfs_object.parent.mkdir(parents=True)
            lfs_object.write_bytes(real_content)
            source_file = source_repo / "资料" / "sample.pdf"
            source_file.parent.mkdir(parents=True)
            source_file.write_text(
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
            manifest = Path(tmp) / "files.jsonl"
            record = {
                "path": "资料/sample.pdf",
                "object_key": f"objects/sha256/{digest[:2]}/{digest[2:4]}/{digest}/sample.pdf",
                "size": len(real_content),
                "sha256": digest,
            }
            manifest.write_text(json.dumps(record, ensure_ascii=False) + "\n", encoding="utf-8")

            plan = build_upload_plan(
                manifest,
                source_repo,
                "ebookneo-r2",
                "tyut-ebooks-collection-neo",
                execute=False,
            )

        self.assertEqual(plan.items[0].source_path, str(lfs_object))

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

    def test_execute_upload_plan_invokes_runner_for_each_item(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "source.txt"
            content = b"upload me"
            source.write_bytes(content)
            digest = hashlib.sha256(content).hexdigest()
            item = {
                "path": "source.txt",
                "object_key": f"objects/sha256/{digest[:2]}/{digest[2:4]}/{digest}/source.txt",
                "size": len(content),
                "sha256": digest,
            }
            manifest = Path(tmp) / "files.jsonl"
            manifest.write_text(json.dumps(item) + "\n", encoding="utf-8")
            plan = build_upload_plan(
                manifest,
                Path(tmp),
                "ebookneo-r2",
                "tyut-ebooks-collection-neo",
                execute=True,
            )
            commands: list[list[str]] = []

            def runner(command: list[str]) -> None:
                commands.append(command)

            uploaded = execute_upload_plan(plan, runner, rclone_exe="rclone")

        self.assertEqual(uploaded, 1)
        self.assertEqual(
            commands,
            [
                [
                    "rclone",
                    "copyto",
                    str(source),
                    f"ebookneo-r2:tyut-ebooks-collection-neo/objects/sha256/{digest[:2]}/{digest[2:4]}/{digest}/source.txt",
                ]
            ],
        )

    def test_execute_upload_plan_can_stream_with_rcat(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "source.txt"
            content = b"stream me"
            source.write_bytes(content)
            digest = hashlib.sha256(content).hexdigest()
            item = {
                "path": "source.txt",
                "object_key": f"objects/sha256/{digest[:2]}/{digest[2:4]}/{digest}/source.txt",
                "size": len(content),
                "sha256": digest,
            }
            manifest = Path(tmp) / "files.jsonl"
            manifest.write_text(json.dumps(item) + "\n", encoding="utf-8")
            plan = build_upload_plan(
                manifest,
                Path(tmp),
                "ebookneo-r2",
                "tyut-ebooks-collection-neo",
                execute=True,
            )
            calls: list[tuple[list[str], bytes]] = []

            def runner(command: list[str], stdin) -> None:
                calls.append((command, stdin.read()))

            uploaded = execute_upload_plan(plan, runner, rclone_exe="rclone", transfer_mode="rcat")

        self.assertEqual(uploaded, 1)
        self.assertEqual(
            calls,
            [
                (
                    [
                        "rclone",
                        "rcat",
                        f"ebookneo-r2:tyut-ebooks-collection-neo/objects/sha256/{digest[:2]}/{digest[2:4]}/{digest}/source.txt",
                    ],
                    content,
                )
            ],
        )

    def test_execute_upload_plan_can_upload_with_multiple_jobs(self):
        with tempfile.TemporaryDirectory() as tmp:
            records = []
            for name, content in (("a.txt", b"alpha"), ("b.txt", b"beta")):
                source = Path(tmp) / name
                source.write_bytes(content)
                digest = hashlib.sha256(content).hexdigest()
                records.append(
                    {
                        "path": name,
                        "object_key": f"objects/sha256/{digest[:2]}/{digest[2:4]}/{digest}/{name}",
                        "size": len(content),
                        "sha256": digest,
                    }
                )
            manifest = Path(tmp) / "files.jsonl"
            manifest.write_text("".join(json.dumps(record) + "\n" for record in records), encoding="utf-8")
            plan = build_upload_plan(
                manifest,
                Path(tmp),
                "ebookneo-r2",
                "tyut-ebooks-collection-neo",
                execute=True,
            )
            commands: list[list[str]] = []

            def runner(command: list[str]) -> None:
                commands.append(command)

            uploaded = execute_upload_plan(plan, runner, rclone_exe="rclone", jobs=2)

        self.assertEqual(uploaded, 2)
        self.assertEqual(len(commands), 2)
        self.assertEqual({command[2] for command in commands}, {str(Path(tmp) / "a.txt"), str(Path(tmp) / "b.txt")})

    def test_execute_upload_plan_skips_existing_file_from_remote_inventory(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "source.txt"
            content = b"listed already"
            source.write_bytes(content)
            digest = hashlib.sha256(content).hexdigest()
            object_key = f"objects/sha256/{digest[:2]}/{digest[2:4]}/{digest}/source.txt"
            item = {
                "path": "source.txt",
                "object_key": object_key,
                "size": len(content),
                "sha256": digest,
            }
            manifest = Path(tmp) / "files.jsonl"
            manifest.write_text(json.dumps(item) + "\n", encoding="utf-8")
            plan = build_upload_plan(
                manifest,
                Path(tmp),
                "ebookneo-r2",
                "tyut-ebooks-collection-neo",
                execute=True,
            )

            def stat_runner(command: list[str]) -> dict[str, object]:
                raise AssertionError("stat_runner should not be called when remote inventory is provided")

            uploaded = execute_upload_plan(
                plan,
                lambda _: None,
                rclone_exe="rclone",
                skip_existing=True,
                stat_runner=stat_runner,
                remote_inventory={object_key: len(content)},
            )

        self.assertEqual(uploaded, 0)

    def test_execute_upload_plan_skips_existing_remote_file_with_matching_size(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "source.txt"
            content = b"already there"
            source.write_bytes(content)
            digest = hashlib.sha256(content).hexdigest()
            item = {
                "path": "source.txt",
                "object_key": f"objects/sha256/{digest[:2]}/{digest[2:4]}/{digest}/source.txt",
                "size": len(content),
                "sha256": digest,
            }
            manifest = Path(tmp) / "files.jsonl"
            manifest.write_text(json.dumps(item) + "\n", encoding="utf-8")
            plan = build_upload_plan(
                manifest,
                Path(tmp),
                "ebookneo-r2",
                "tyut-ebooks-collection-neo",
                execute=True,
            )
            stat_commands: list[list[str]] = []
            upload_commands: list[list[str]] = []

            def stat_runner(command: list[str]) -> dict[str, object]:
                stat_commands.append(command)
                return {"IsDir": False, "Size": len(content)}

            def runner(command: list[str]) -> None:
                upload_commands.append(command)

            uploaded = execute_upload_plan(
                plan,
                runner,
                rclone_exe="rclone",
                skip_existing=True,
                stat_runner=stat_runner,
            )

        self.assertEqual(uploaded, 0)
        self.assertEqual(upload_commands, [])
        self.assertEqual(
            stat_commands,
            [
                [
                    "rclone",
                    "lsjson",
                    "--stat",
                    f"ebookneo-r2:tyut-ebooks-collection-neo/objects/sha256/{digest[:2]}/{digest[2:4]}/{digest}/source.txt",
                ]
            ],
        )

    def test_execute_upload_plan_uploads_when_remote_stat_reports_missing_as_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "source.txt"
            content = b"not there yet"
            source.write_bytes(content)
            digest = hashlib.sha256(content).hexdigest()
            item = {
                "path": "source.txt",
                "object_key": f"objects/sha256/{digest[:2]}/{digest[2:4]}/{digest}/source.txt",
                "size": len(content),
                "sha256": digest,
            }
            manifest = Path(tmp) / "files.jsonl"
            manifest.write_text(json.dumps(item) + "\n", encoding="utf-8")
            plan = build_upload_plan(
                manifest,
                Path(tmp),
                "ebookneo-r2",
                "tyut-ebooks-collection-neo",
                execute=True,
            )
            upload_commands: list[list[str]] = []

            def stat_runner(command: list[str]) -> dict[str, object]:
                return {"IsDir": True, "Size": -1}

            def runner(command: list[str]) -> None:
                upload_commands.append(command)

            uploaded = execute_upload_plan(
                plan,
                runner,
                rclone_exe="rclone",
                skip_existing=True,
                stat_runner=stat_runner,
            )

        self.assertEqual(uploaded, 1)
        self.assertEqual(
            upload_commands,
            [
                [
                    "rclone",
                    "copyto",
                    str(source),
                    f"ebookneo-r2:tyut-ebooks-collection-neo/objects/sha256/{digest[:2]}/{digest[2:4]}/{digest}/source.txt",
                ]
            ],
        )

    def test_execute_upload_plan_rejects_existing_remote_size_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "source.txt"
            content = b"changed"
            source.write_bytes(content)
            digest = hashlib.sha256(content).hexdigest()
            item = {
                "path": "source.txt",
                "object_key": f"objects/sha256/{digest[:2]}/{digest[2:4]}/{digest}/source.txt",
                "size": len(content),
                "sha256": digest,
            }
            manifest = Path(tmp) / "files.jsonl"
            manifest.write_text(json.dumps(item) + "\n", encoding="utf-8")
            plan = build_upload_plan(
                manifest,
                Path(tmp),
                "ebookneo-r2",
                "tyut-ebooks-collection-neo",
                execute=True,
            )

            def stat_runner(command: list[str]) -> dict[str, object]:
                return {"IsDir": False, "Size": len(content) + 1}

            with self.assertRaises(ValueError):
                execute_upload_plan(
                    plan,
                    lambda _: None,
                    rclone_exe="rclone",
                    skip_existing=True,
                    stat_runner=stat_runner,
                )

    def test_execute_upload_plan_returns_zero_for_empty_plan(self):
        plan = UploadPlan(
            total_records=1,
            unique_uploads=1,
            total_bytes=1,
            execute=True,
            items=(),
        )

        uploaded = execute_upload_plan(plan, lambda _: None, rclone_exe="rclone")

        self.assertEqual(uploaded, 0)

    def test_execute_upload_plan_fails_when_source_file_is_missing(self):
        missing = Path("missing-file.pdf")
        plan = UploadPlan(
            total_records=1,
            unique_uploads=1,
            total_bytes=10,
            execute=True,
            items=(
                type(
                    "Item",
                    (),
                    {
                        "source_path": str(missing),
                        "remote_path": "ebookneo-r2:tyut-ebooks-collection-neo/objects/missing-file.pdf",
                    },
                )(),
            ),
        )

        with self.assertRaises(FileNotFoundError):
            execute_upload_plan(plan, lambda _: None, rclone_exe="rclone")

    def test_script_path_cli_supports_dry_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source"
            source.mkdir()
            source_file = source / "sample.txt"
            content = b"cli dry run"
            source_file.write_bytes(content)
            digest = hashlib.sha256(content).hexdigest()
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
                    "tools/upload_objects.py",
                    "--manifest",
                    str(manifest),
                    "--source",
                    str(source),
                    "--sample",
                    "1",
                ],
                cwd=Path(__file__).resolve().parents[1],
                capture_output=True,
                text=True,
            )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Mode: DRY-RUN", result.stdout)


if __name__ == "__main__":
    unittest.main()
