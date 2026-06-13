# Update Report - 2026-06-13

This update refreshes `manifests/files.jsonl` from the current local snapshot of `TYUT-ebooks-collection-private`.

## Source Snapshot

- Source repository: `..\TYUT-ebooks-collection-private`
- Included roots: `@课程列表`, `其他内容`, `教材`, `课件`, `资料`
- Source working tree status before scanning: 26 deleted paths and 74 untracked paths.
- Scope remains current-snapshot-only. Deleted source paths are removed from the new manifest, and new source files under the included roots are added.

## Manifest Delta

- Previous manifest records: 10,937
- New manifest records: 11,290
- Record delta: +353
- Added paths: 378
- Removed paths: 25
- Same-path content changes: 0
- New manifest total logical bytes: 24,365,178,341 B / 22.692 GiB
- New unique non-empty objects: 10,382

## R2 Upload

- Remote before update: 10,064 objects, 19,740,368,879 B / 18.385 GiB
- New unique objects uploaded: 318
- New object bytes uploaded: 3,610,275,690 B / 3.362 GiB
- Remote after update: 10,382 objects, 23,350,644,569 B / 21.747 GiB

Upload command:

```powershell
python tools\upload_objects.py `
  --manifest tmp\manifest-resources-current.jsonl `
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

## Important Fix

The scanner now normalizes duplicate-content records so every repeated `sha256` reuses the same canonical `object_key`. Without this, duplicate files could point at object keys that were skipped by sha256 deduplication during upload, causing downloads of duplicate-content paths to fail.

## Verification

- `python -m unittest discover -s tests -v`: 41 tests passed.
- Full remote coverage check over the new manifest:
  - Remote objects: 10,382
  - Manifest unique non-empty object keys: 10,382
  - Missing object keys: 0
  - Size mismatches: 0
- Re-running upload with `--skip-existing` after the scanner fix uploaded 0 objects.
- Read-only R2 download sample:
  - Manifest records: 5
  - Download bytes: 51,794,079 B / 49.395 MiB
  - Downloaded objects: 5
  - Verified files: 5
- `python tools\verify_manifest.py --manifest tmp\verify-increment-sample.jsonl --download-root downloads\verify-increment-sample`: `Status: OK`, 0 issues.

Sample verified paths:

- `资料/金属工艺及工程材料/金属工艺-试卷/金属工艺（6.28）/69621874d6482903.png`
- `课件/随机过程/随机过程课件pdf版本/4.3平稳过程的谱分解.pdf`
- `教材/数据库原理与应用（数据库）/数据库系统概论第5版 对比度加强锐化版 (王珊, 萨师煊) .pdf`
- `课件/金属工艺及工程材料/金属工艺-PPT/第3章 钢的热处理 3.2 禁止外传到其他班级  禁止传上网.pdf`
- `课件/计量经济学/第2章123.pdf`
