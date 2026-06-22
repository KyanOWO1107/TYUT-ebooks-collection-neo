# Update Report - 2026-06-22

This update refreshes `manifests/files.jsonl` for the Ebook Neo Desktop 1.0.0 release from the current local snapshot of `TYUT-ebooks-collection-private`.

## Source Snapshot

- Source repository: `..\TYUT-ebooks-collection-private`
- Included roots: `@课程列表`, `其他内容`, `教材`, `课件`, `资料`
- Source working tree status before scanning: local branch still diverged from `origin/main`; new untracked resources were present under `资料/毛概`, `资料/移动应用软件与开发技术`, and `资料/近代史`.
- Scope remains current-snapshot-only. No old deleted Git history was migrated.

## Manifest Delta

- Previous manifest records: 11,290
- New manifest records: 11,304
- Record delta: +14
- Added paths: 14
- Removed paths: 0
- Same-path content changes: 0
- New non-empty object keys: 14
- New object bytes: 43,099,677 B / 41.103 MiB
- New manifest unique non-empty objects: 10,396

Added paths:

- `资料/毛概/2026年毛中特期末主观题复习参考.doc`
- `资料/移动应用软件与开发技术/HarmonyOS应用开发者基础资料1781518260.pdf`
- `资料/近代史/18年近代史.pdf`
- `资料/近代史/18年近代史答案.pdf`
- `资料/近代史/19年近代史.pdf`
- `资料/近代史/19年近代史答案.pdf`
- `资料/近代史/21年近代史.pdf`
- `资料/近代史/21年近代史答案.pdf`
- `资料/近代史/22年近代史.pdf`
- `资料/近代史/22年近代史答案.pdf`
- `资料/近代史/23年近代史.pdf`
- `资料/近代史/23年近代史答案.pdf`
- `资料/近代史/24年近代史.pdf`
- `资料/近代史/24年近代史答案.pdf`

## R2 Upload

- Remote before update: 10,382 objects, 23,350,644,569 B / 21.747 GiB
- New unique objects uploaded: 14
- New object bytes uploaded: 43,099,677 B / 41.103 MiB
- Remote after update: 10,396 objects, 23,393,744,246 B / 21.787 GiB

Upload command:

```powershell
python tools\upload_objects.py `
  --manifest tmp\manifest-resources-release-1.0.0.jsonl `
  --source ..\TYUT-ebooks-collection-private `
  --remote ebookneo-r2 `
  --bucket tyut-ebooks-collection-neo `
  --sample 5 `
  --execute `
  --jobs 4 `
  --transfer-mode rcat `
  --skip-existing `
  --rclone 'E:\Workplace\SW-Tools\rclone-v1.74.3-windows-amd64\rclone.exe'
```

## Verification

- `python -m unittest discover -s tests -v`: 41 tests passed.
- Full remote coverage check over the new manifest:
  - Manifest unique non-empty object keys: 10,396
  - Remote objects: 10,396
  - Missing object keys: 0
  - Size mismatches: 0
- Read-only R2 download sample of 5 newly added paths:
  - Manifest records: 5
  - Download bytes: 8,870,949 B / 8.460 MiB
  - Downloaded objects: 5
  - Verified files: 5
- `python tools\verify_manifest.py --manifest tmp\release-1.0.0-added-sample.jsonl --download-root downloads\release-1.0.0-added-sample`: `Status: OK`, 0 issues.

Sample verified paths:

- `资料/毛概/2026年毛中特期末主观题复习参考.doc`
- `资料/移动应用软件与开发技术/HarmonyOS应用开发者基础资料1781518260.pdf`
- `资料/近代史/18年近代史.pdf`
- `资料/近代史/18年近代史答案.pdf`
- `资料/近代史/19年近代史.pdf`
