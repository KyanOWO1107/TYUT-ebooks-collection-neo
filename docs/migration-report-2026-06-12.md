# Migration Report 2026-06-12

## Scope

This migration uploaded only the current source snapshot from `TYUT-ebooks-collection-private`. It did not enumerate historical commits, deleted files, or old LFS objects no longer present in the current snapshot.

The old source repository was not modified.

## Upload Result

Final R2 state:

- Bucket: `tyut-ebooks-collection-neo`
- Objects: 10,064
- Size: 19,740,368,879 B / 18.385 GiB

This matches the full dry-run baseline:

- Manifest records: 10,937
- Unique uploads: 10,064
- Unique upload bytes: 19,740,368,879 B / 18.385 GiB

The first full upload attempt failed on a valid Windows Unicode local path when using `rclone copyto`. Recovery used:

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

## Verification

Post-upload checks:

- `rclone size ebookneo-r2:tyut-ebooks-collection-neo`
  - Objects: 10,064
  - Size: 19,740,368,879 B / 18.385 GiB
- R2 inventory parsed by `load_remote_inventory`
  - Objects: 10,064
  - Size: 19,740,368,879 B
- Read-only remote listed `objects/sha256`.
- Source repository status stayed at its prior state:
  `main...origin/main [ahead 34, behind 33]`

Sample verification manifest:

- Path: `tmp/verify-upload-sample.jsonl`
- Records: 12
- Coverage: first manifest records, the original failed upload path around line 573, and final manifest records.
- Download mode: `tools/fetch_objects.py --transfer-mode cat`
- Downloaded objects: 11
- 0-byte local files: 1
- Verified files: 12
- Verified bytes: 25,029,030 B / 23.870 MiB
- `tools/verify_manifest.py` result: `Status: OK`, `Issues: 0`

## Notes

- Use `--transfer-mode rcat` for uploads from the Windows source repository.
- Use `--transfer-mode cat` for downloads to Windows paths when filenames include Unicode or punctuation that rclone may rewrite.
- `--skip-existing` is safe for recovery because it skips only existing R2 object keys whose size matches the manifest plan.
- `--jobs 4` materially improved full recovery throughput over serial upload.

## Remaining Decision

`tmp/manifest-resources-full.jsonl` is still ignored and not yet promoted into `manifests/files.jsonl`. Promote it only after the repository owner confirms that this first uploaded snapshot should become the committed index baseline.
