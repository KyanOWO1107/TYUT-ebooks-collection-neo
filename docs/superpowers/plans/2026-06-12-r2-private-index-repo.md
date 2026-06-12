# R2 Private Index Repository Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a clean Git index repository for TYUT resources where Git stores metadata and Cloudflare R2 stores private file objects.

**Architecture:** The repository starts with documentation, ignore rules, and manifest conventions only. Later tasks will add tested tools for scanning the old LFS repository, uploading objects to R2, downloading with read-only credentials, and verifying sha256 hashes.

**Tech Stack:** Git, Markdown, JSON Lines manifests, Cloudflare R2, S3-compatible tooling, rclone or Python scripts in later phases.

---

### Task 1: Repository Skeleton

**Files:**

- Create: `README.md`
- Create: `.gitignore`
- Create: `docs/architecture.md`
- Create: `docs/r2-explained.md`
- Create: `docs/migration-plan.md`
- Create: `docs/contributor-guide.md`
- Create: `manifests/README.md`
- Create: `tools/README.md`

- [x] **Step 1: Write ignore rules that block resource binaries**

The `.gitignore` file blocks secrets, local caches, staging directories, and resource binaries such as PDF, ZIP, PPT, DOC, images, audio, video, and executables.

- [x] **Step 2: Document the repository purpose**

The `README.md` file states that Git stores metadata only, R2 stores file bodies, and the current phase does not migrate real resources.

- [x] **Step 3: Document the architecture**

The architecture document defines Git/R2 responsibilities, manifest fields, object key strategy, and private access boundaries.

- [x] **Step 4: Document R2 versus OSS/COS**

The R2 explanation document describes why R2 is simpler for this stage and why OSS/COS cost models are harder to reason about.

- [x] **Step 5: Document the migration phases**

The migration plan records freeze, dry-run manifest, R2 pilot, full migration, rollout, and old repository handling phases.

### Task 2: Future Scan Tool

**Files:**

- Create: `tools/scan_manifest.py`
- Create: `tests/test_scan_manifest.py`

- [x] **Step 1: Write tests for LFS pointer detection**

Create fixtures with a normal text file, a hydrated binary-like sample, and a Git LFS pointer file containing `version`, `oid sha256`, and `size` lines.

- [x] **Step 2: Implement pointer parsing**

Implement a parser that returns `oid` and declared size only when all required Git LFS pointer fields are valid.

- [x] **Step 3: Resolve pointer objects from `.git/lfs/objects`**

Map a sha256 oid to `.git/lfs/objects/<first2>/<next2>/<oid>` and fail loudly when the object is missing.

- [x] **Step 4: Emit JSONL manifest records**

For each source path, calculate or resolve real sha256, size, object key, storage, visibility, and updated date.

- [x] **Step 5: Verify dry-run totals**

Run the scanner on the old repository in read-only mode and compare totals with the known planning baseline.

Verified 2026-06-12:

```text
python -m unittest tests.test_scan_manifest -v
Ran 6 tests in 0.062s
OK

python tools\scan_manifest.py --source ..\TYUT-ebooks-collection-private --output tmp\manifest-resources-full.jsonl --include '@课程列表' --include '其他内容' --include '教材' --include '课件' --include '资料'
Wrote 10937 manifest records to tmp\manifest-resources-full.jsonl
```

Full dry-run totals:

- Raw size: 18.966 GiB
- Unique sha256 objects: 10,065
- Unique object size: 18.385 GiB
- Duplicate records: 872

### Task 3: Future R2 Pilot

**Files:**

- Create: `docs/r2-setup.md`
- Create: `tools/upload_objects.py`
- Create later: `tools/fetch_objects.py`
- Create later: `tools/verify_manifest.py`

- [x] **Step 1: Document private Bucket setup**

Write exact Cloudflare dashboard steps for private Bucket creation and read/write token separation.

Current non-secret configuration:

- Bucket: `tyut-ebooks-collection-neo`
- rclone remote: `ebookneo-r2`
- rclone executable: `E:\Workplace\SW-Tools\rclone-v1.74.3-windows-amd64\rclone.exe`

Smoke test verified upload, list, download, SHA256 match, delete, and post-delete empty listing for a temporary object.

- [x] **Step 2: Implement upload dry-run**

The upload tool must show planned R2 keys without writing unless an explicit `--execute` flag is present.

Verified 2026-06-12:

```text
python -m unittest discover -s tests -v
Ran 10 tests in 0.094s
OK

python tools\upload_objects.py --manifest tmp\manifest-resources-full.jsonl --source ..\TYUT-ebooks-collection-private --remote ebookneo-r2 --bucket tyut-ebooks-collection-neo --sample 2
Mode: DRY-RUN
Manifest records: 10937
Unique uploads: 10064
Unique upload bytes: 19740368879 (18.385 GiB)
```

The tool skips 0-byte records for upload while preserving them in manifest totals. The R2 bucket listing remained empty after the dry-run.

- [x] **Step 3: Implement one-directory pilot upload**

Upload a small selected directory, check each object with `HeadObject`, then write a pilot report.

Partial pilot verified 2026-06-12 with one 18-byte current-snapshot file:

```text
python tools\upload_objects.py --manifest tmp\pilot-upload.jsonl --source ..\TYUT-ebooks-collection-private --remote ebookneo-r2 --bucket tyut-ebooks-collection-neo --sample 1 --execute --rclone E:\Workplace\SW-Tools\rclone-v1.74.3-windows-amd64\rclone.exe
Uploaded objects: 1
```

The uploaded object was listed, downloaded, SHA256-verified, then deleted. Final bucket listing returned empty output. This proves the single-object upload path, but it is not yet a directory pilot.

Directory pilot verified 2026-06-12 with this source directory:

```text
资料/数据结构/数据结构史上最全题库/书课后习题/部分习题答案
```

```text
python tools\upload_objects.py --manifest tmp\pilot-directory-upload.jsonl --source ..\TYUT-ebooks-collection-private --remote ebookneo-r2 --bucket tyut-ebooks-collection-neo --sample 7 --execute --rclone E:\Workplace\SW-Tools\rclone-v1.74.3-windows-amd64\rclone.exe
Uploaded objects: 7
```

Directory pilot totals:

- Manifest records: 7
- Unique uploads: 7
- Upload bytes: 17,091 B
- Remote object check: 7/7 `rclone lsjson --stat` size matches
- Download verification: 7/7 SHA256 matches
- Cleanup: 7 pilot objects deleted
- Final R2 bucket listing returned empty output

- [x] **Step 4: Implement read-only fetch**

Download pilot objects with read-only credentials into `downloads/` and verify sha256.

Implemented `tools/fetch_objects.py` and verified on 2026-06-12 with `ebookneo-r2-readonly`.

```text
python tools\fetch_objects.py --manifest tmp\pilot-directory-upload.jsonl --download-root downloads\pilot-directory --remote ebookneo-r2-readonly --bucket tyut-ebooks-collection-neo --sample 2 --execute --rclone E:\Workplace\SW-Tools\rclone-v1.74.3-windows-amd64\rclone.exe
Downloaded objects: 7
0-byte local files: 0
Verified files: 7
```

Fetch pilot totals:

- Manifest records: 7
- Downloads: 7
- Download bytes: 17,091 B
- Verified files: 7
- Local downloaded files: 7
- Local downloaded bytes: 17,091 B
- Cleanup: 7 temporary R2 pilot objects deleted
- Final R2 bucket listing returned empty output

- [x] **Step 4.5: Implement local manifest verification**

Verify the fetched pilot download tree without accessing R2.

Implemented `tools/verify_manifest.py` and verified on 2026-06-12:

```text
python tools\verify_manifest.py --manifest tmp\pilot-directory-upload.jsonl --download-root downloads\pilot-directory
Status: OK
Manifest records: 7
Verified files: 7
Verified bytes: 17091 (16.690 KiB)
Issues: 0
```

- [x] **Step 5: Decide full migration readiness**

Proceed only when pilot upload, fetch, and verification all pass.

Readiness recorded on 2026-06-12 in `docs/full-migration-runbook.md`.

Decision:

- Technical chain is ready for an owner-approved full current-snapshot upload.
- Full upload has not started.
- Preflight gates must be rerun immediately before execution.
- Owner approval is still required before running the full `--execute` command.

Later status update:

- The owner later approved the full current-snapshot upload.
- The first full upload attempt failed after partially uploading objects to R2.
- Current recovery state and command are maintained in `docs/full-migration-runbook.md`; follow that runbook rather than the earlier "not started" status above.
