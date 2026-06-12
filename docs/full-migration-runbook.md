# Full Migration Readiness Runbook

This document records the gate, recovery path, and verification evidence for the first full current-snapshot migration from `TYUT-ebooks-collection-private` to the private R2 bucket.

The repository owner approved the first full upload. The first attempt failed partway through and left a partial R2 object set; recovery completed with streamed upload and skip-existing checks.

## Current Decision

Status: full current-snapshot object upload completed. `tmp/manifest-resources-full.jsonl` is still ignored and has not yet been promoted into `manifests/files.jsonl`.

The migration scope is the old repository's current resource snapshot only. Do not enumerate old Git history, deleted files, replaced files, or old LFS objects that no longer appear in the current snapshot.

## Verified Evidence

Verified on 2026-06-12:

- Unit tests: `python -m unittest discover -s tests -v` passed with 35 tests after recovery tooling changes.
- Full upload dry-run:
  - Manifest records: 10,937
  - Unique uploads: 10,064
  - Unique upload bytes: 19,740,368,879 B / 18.385 GiB
- R2 partial state after the failed first full upload:
  - Objects: 567
  - Size: 4,004,177,173 B / 3.729 GiB
  - `load_remote_inventory` parsed the same 567 objects and total byte count using `rclone lsf -R --files-only --format ps`.
- R2 final state after recovery:
  - Objects: 10,064
  - Size: 19,740,368,879 B / 18.385 GiB
- R2 read-only remote `ebookneo-r2-readonly` has already been verified for list, stat, download, and write denial.
- Directory pilot upload passed:
  - 7 uploaded objects
  - 17,091 B
  - 7/7 remote stat size checks
  - 7/7 downloaded SHA256 checks
  - pilot objects deleted after verification
- Read-only fetch pilot passed:
  - 7 downloaded objects
  - 7 verified files
  - 17,091 B
- Local manifest verification passed:
  - 7 manifest records
  - 7 verified files
  - 17,091 B
  - 0 issues
- Post-upload sample verification passed:
  - Manifest: `tmp/verify-upload-sample.jsonl`
  - 12 records
  - 11 downloaded objects
  - 1 zero-byte local file
  - 25,029,030 B / 23.870 MiB verified
  - `tools\verify_manifest.py` reported `Status: OK` and `Issues: 0`
- Old repository status remained its prior state:
  `main...origin/main [ahead 34, behind 33]`

## Required Preflight Gates

Run these immediately before any full upload:

```powershell
git -C ..\TYUT-ebooks-collection-private status --short --branch
git -C ..\TYUT-ebooks-collection-private lfs fsck
python -m unittest discover -s tests -v
& 'E:\Workplace\SW-Tools\rclone-v1.74.3-windows-amd64\rclone.exe' lsf 'ebookneo-r2:tyut-ebooks-collection-neo'
& 'E:\Workplace\SW-Tools\rclone-v1.74.3-windows-amd64\rclone.exe' lsf 'ebookneo-r2-readonly:tyut-ebooks-collection-neo'
python tools\upload_objects.py `
  --manifest tmp\manifest-resources-full.jsonl `
  --source ..\TYUT-ebooks-collection-private `
  --remote ebookneo-r2 `
  --bucket tyut-ebooks-collection-neo `
  --sample 10
```

Stop if any of these are true:

- The old repository has unexpected working tree changes.
- `git lfs fsck` reports missing or corrupt local LFS objects.
- Tests fail.
- The R2 bucket state differs from the intended resume state.
- Either rclone remote fails to list the bucket.
- The full dry-run totals differ unexpectedly from the recorded baseline.

## Final Dry-run Command

```powershell
python tools\upload_objects.py `
  --manifest tmp\manifest-resources-full.jsonl `
  --source ..\TYUT-ebooks-collection-private `
  --remote ebookneo-r2 `
  --bucket tyut-ebooks-collection-neo `
  --sample 10
```

Expected baseline:

- Manifest records: 10,937
- Unique uploads: 10,064
- Unique upload bytes: 19,740,368,879 B / 18.385 GiB

## Completed Recovery Upload Command

This command completed the recovery upload. It avoids the Windows Unicode local-path failure seen with `rclone copyto` by streaming source bytes with `rclone rcat`. It also skips existing R2 objects only after loading a remote inventory and confirming the object size matches the manifest plan.

```powershell
python tools\upload_objects.py `
  --manifest tmp\manifest-resources-full.jsonl `
  --source ..\TYUT-ebooks-collection-private `
  --remote ebookneo-r2 `
  --bucket tyut-ebooks-collection-neo `
  --sample 10 `
  --execute `
  --jobs 4 `
  --transfer-mode rcat `
  --skip-existing `
  --rclone 'E:\Workplace\SW-Tools\rclone-v1.74.3-windows-amd64\rclone.exe'
```

Use `--jobs 1` or omit `--jobs` for the original serial behavior. Use a small value such as `--jobs 4` for recovery if the serial process is too slow on many small files.

The upload tool resolves Git LFS pointers to real cached LFS objects before uploading. Do not replace it with a plain working-tree `rclone copy`, because many old-repository files are LFS pointer files.

Do not use plain `rclone copyto` for the full recovery path. The first full attempt failed on a valid Windows Unicode source path:

```text
课件/大学物理/下/24年物理下ppt/14/14/题/光学 补充作业（1）：杨氏干涉.pdf
```

Python could read the file and `rclone rcat` could upload the same bytes successfully, while `rclone copyto` and `rclone lsjson --stat` against the local path failed with a local path lookup error.

## Post-upload Verification

After full upload, verify R2 totals and run a bounded read-only fetch sample:

```powershell
& 'E:\Workplace\SW-Tools\rclone-v1.74.3-windows-amd64\rclone.exe' lsf 'ebookneo-r2:tyut-ebooks-collection-neo/objects/sha256'
python tools\fetch_objects.py `
  --manifest tmp\manifest-resources-full.jsonl `
  --download-root downloads\verify-full-sample `
  --remote ebookneo-r2-readonly `
  --bucket tyut-ebooks-collection-neo `
  --sample 10 `
  --transfer-mode cat
```

Do not run a full fetch by default. Start with a bounded sample or selected directory, then expand verification only if storage, time, and network budget are acceptable.

For a selected verification manifest:

```powershell
python tools\fetch_objects.py `
  --manifest tmp\pilot-directory-upload.jsonl `
  --download-root downloads\verify-pilot `
  --remote ebookneo-r2-readonly `
  --bucket tyut-ebooks-collection-neo `
  --execute `
  --rclone 'E:\Workplace\SW-Tools\rclone-v1.74.3-windows-amd64\rclone.exe'

python tools\verify_manifest.py `
  --manifest tmp\pilot-directory-upload.jsonl `
  --download-root downloads\verify-pilot
```

## Pause And Recovery Rules

- If upload fails before completion, stop and inspect the failing object path and rclone error.
- Do not delete old-repository files to "fix" upload failures.
- Do not delete the R2 bucket unless the owner explicitly chooses a clean retry.
- If a partial upload exists, choose one of two explicit paths:
  - Resume with `--transfer-mode rcat --skip-existing` after confirming already uploaded objects are valid.
  - Clean the partial R2 prefix and rerun from an empty bucket, only after explicit owner approval.
- Record the chosen path in `docs/r2-setup.md` before continuing.

## Completion Criteria

The full migration is not complete until all of these are true:

- Full upload command exits 0.
- A post-upload verification sample passes through read-only fetch.
- Local manifest verification passes for the fetched sample.
- R2 object counts and bytes are recorded.
- `manifests/files.jsonl` is promoted from ignored `tmp/` output into Git if the owner approves.
- A migration report is committed.
- Old repository remains unchanged unless the owner separately approves an archival or cleanup phase.
