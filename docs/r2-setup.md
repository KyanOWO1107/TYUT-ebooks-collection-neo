# R2 Setup

## Current Non-secret Configuration

- Bucket: `tyut-ebooks-collection-neo`
- rclone remote: `ebookneo-r2`
- rclone executable: `E:\Workplace\SW-Tools\rclone-v1.74.3-windows-amd64\rclone.exe`

The current shell session does not resolve `rclone` through PATH, so commands should use the explicit executable path unless a new terminal confirms PATH is active.

## Smoke Test Result

Verified on 2026-06-12 with a temporary object:

```powershell
& 'E:\Workplace\SW-Tools\rclone-v1.74.3-windows-amd64\rclone.exe' copyto `
  'tmp\r2-smoke-test.txt' `
  'ebookneo-r2:tyut-ebooks-collection-neo/smoke-tests/r2-smoke-test.txt' -v
```

Observed:

- Upload succeeded.
- Listing `ebookneo-r2:tyut-ebooks-collection-neo/smoke-tests` showed `r2-smoke-test.txt`.
- Download back to `tmp\r2-smoke-test.downloaded.txt` succeeded.
- SHA256 matched:
  `EA0E024CA0830DBB09B25B4EA5D652A5D1C3C72B81E043AC24FD7C64250B4A37`
- Remote test object was deleted.
- Listing the `smoke-tests` prefix after deletion returned empty output.

No resource files were uploaded during this test.

## Next Step

The upload dry-run tool now exists as `tools/upload_objects.py`.

Verified on 2026-06-12:

```powershell
python tools\upload_objects.py `
  --manifest tmp\manifest-resources-full.jsonl `
  --source ..\TYUT-ebooks-collection-private `
  --remote ebookneo-r2 `
  --bucket tyut-ebooks-collection-neo `
  --sample 2
```

Observed:

- Mode: `DRY-RUN`
- Manifest records: 10,937
- Unique uploads: 10,064
- Unique upload bytes: 18.385 GiB
- R2 bucket listing remained empty after the dry-run.

The next R2 step should implement real upload behind an explicit `--execute` flag, starting with a tiny pilot manifest rather than the full manifest.
