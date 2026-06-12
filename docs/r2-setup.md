# R2 Setup

## Current Non-secret Configuration

- Bucket: `tyut-ebooks-collection-neo`
- rclone remote: `ebookneo-r2`
- read-only rclone remote: `ebookneo-r2-readonly`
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

## Upload Dry-run Result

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

Real upload is guarded behind an explicit `--execute` flag.

## Single-object Pilot Upload Result

Verified on 2026-06-12 with a single 18-byte current-snapshot file from the source repository:

```text
其他内容/@竞赛类/数学建模30种常用算法(Python代码)/0-1背包问题动态规划模型Python代码/基础0-1背包问题（动态规划）/input_assgin02_03.dat
```

Command:

```powershell
python tools\upload_objects.py `
  --manifest tmp\pilot-upload.jsonl `
  --source ..\TYUT-ebooks-collection-private `
  --remote ebookneo-r2 `
  --bucket tyut-ebooks-collection-neo `
  --sample 1 `
  --execute `
  --rclone 'E:\Workplace\SW-Tools\rclone-v1.74.3-windows-amd64\rclone.exe'
```

Observed:

- Mode: `EXECUTE`
- Manifest records: 1
- Unique uploads: 1
- Unique upload bytes: 18 B
- Uploaded objects: 1
- Remote listing showed `input_assgin02_03.dat`.
- Downloaded copy SHA256 matched source SHA256:
  `6A6A80E3B4DF4058D4B89CBEC2BEAF2F0F5EAB7E4A8E065A9AC34126AB286800`
- Pilot object was deleted after verification.
- Final bucket listing returned empty output.

The later owner-approved full migration upload started, failed partway through, and left a partial R2 object set. See "Full Upload Recovery State" below.

## Read-only Remote Permission Test

Verified on 2026-06-12 with the read-only remote `ebookneo-r2-readonly`.

Setup:

- Write-capable remote: `ebookneo-r2`
- Read-only remote: `ebookneo-r2-readonly`
- Temporary object: `permission-tests/readonly-download-test.txt`

Observed:

- `ebookneo-r2-readonly` is visible in `rclone listremotes`.
- Listing the empty bucket through `ebookneo-r2-readonly` succeeded.
- A 100-byte temporary object was uploaded with the write-capable remote.
- The read-only remote listed `readonly-download-test.txt`.
- `rclone lsjson --stat` through the read-only remote reported size `100`.
- Download through the read-only remote succeeded.
- Downloaded SHA256 matched:
  `EA0E024CA0830DBB09B25B4EA5D652A5D1C3C72B81E043AC24FD7C64250B4A37`
- Attempting to upload through `ebookneo-r2-readonly` failed with `403 AccessDenied`.
- The temporary object was deleted with the write-capable remote.
- Final listings for the bucket root and `permission-tests/` returned empty output.

## Directory Pilot Upload Result

Verified on 2026-06-12 with this current-snapshot source directory:

```text
资料/数据结构/数据结构史上最全题库/书课后习题/部分习题答案
```

Pilot manifest:

```text
tmp/pilot-directory-upload.jsonl
```

Command:

```powershell
python tools\upload_objects.py `
  --manifest tmp\pilot-directory-upload.jsonl `
  --source ..\TYUT-ebooks-collection-private `
  --remote ebookneo-r2 `
  --bucket tyut-ebooks-collection-neo `
  --sample 7 `
  --execute `
  --rclone 'E:\Workplace\SW-Tools\rclone-v1.74.3-windows-amd64\rclone.exe'
```

Observed:

- Mode: `EXECUTE`
- Manifest records: 7
- Unique uploads: 7
- Unique upload bytes: 17,091 B
- Uploaded objects: 7
- `rclone lsjson --stat` confirmed all 7 remote objects with matching sizes.
- Each uploaded object was downloaded back into `tmp/pilot-directory-downloads`.
- All 7 downloaded files matched the manifest SHA256 values.
- The 7 pilot objects were deleted after verification.
- Final bucket listing returned empty output.

The later owner-approved full migration upload started, failed partway through, and left a partial R2 object set. See "Full Upload Recovery State" below.

## Read-only Fetch Pilot Result

Verified on 2026-06-12 using `tools/fetch_objects.py` and the read-only remote `ebookneo-r2-readonly`.

Pilot manifest:

```text
tmp/pilot-directory-upload.jsonl
```

Dry-run command:

```powershell
python tools\fetch_objects.py `
  --manifest tmp\pilot-directory-upload.jsonl `
  --download-root downloads\pilot-directory `
  --remote ebookneo-r2-readonly `
  --bucket tyut-ebooks-collection-neo `
  --sample 2
```

Execute command:

```powershell
python tools\fetch_objects.py `
  --manifest tmp\pilot-directory-upload.jsonl `
  --download-root downloads\pilot-directory `
  --remote ebookneo-r2-readonly `
  --bucket tyut-ebooks-collection-neo `
  --sample 2 `
  --execute `
  --rclone 'E:\Workplace\SW-Tools\rclone-v1.74.3-windows-amd64\rclone.exe'
```

Observed:

- Mode: `EXECUTE`
- Manifest records: 7
- Downloads: 7
- 0-byte local files: 0
- Download bytes: 17,091 B
- Downloaded objects: 7
- Verified files: 7
- Local downloaded files under `downloads/pilot-directory`: 7
- Local downloaded bytes: 17,091 B
- The temporary R2 pilot objects were deleted after verification.
- Final bucket listing returned empty output.

Later full migration state is recorded below.

## Full Upload Recovery State

Verified on 2026-06-12 after the failed first full upload attempt:

- Current R2 bucket state:
  - Objects: 567
  - Size: 4,004,177,173 B / 3.729 GiB
- Failed manifest line: 573
- Failed source path:
  `课件/大学物理/下/24年物理下ppt/14/14/题/光学 补充作业（1）：杨氏干涉.pdf`
- Failed object key:
  `objects/sha256/a8/7c/a87cff43d8d770ba8af7ee55f5012706788630b20ae3d5ba746398e43f4c6faf/光学 补充作业（1）：杨氏干涉.pdf`
- Root cause: `rclone copyto` failed to resolve at least one valid Windows Unicode local source path, while Python could read the file and `rclone rcat` could upload the bytes.
- Recovery choice: keep the partial R2 objects, resume with streamed upload, and skip already uploaded objects only when their R2 size matches the manifest plan.
- Recovery completed:
  - Objects: 10,064
  - Size: 19,740,368,879 B / 18.385 GiB
  - Post-upload read-only sample verification passed with 12 manifest records and 0 issues.

Resume command:

```powershell
python tools\upload_objects.py `
  --manifest tmp\manifest-resources-full.jsonl `
  --source ..\TYUT-ebooks-collection-private `
  --remote ebookneo-r2 `
  --bucket tyut-ebooks-collection-neo `
  --sample 10 `
  --execute `
  --transfer-mode rcat `
  --skip-existing `
  --rclone 'E:\Workplace\SW-Tools\rclone-v1.74.3-windows-amd64\rclone.exe'
```

For read-only verification downloads on Windows paths, use `tools\fetch_objects.py --transfer-mode cat`. Plain `rclone copyto` can rewrite some Unicode punctuation in local filenames.

## Local Manifest Verification Result

Verified on 2026-06-12 using `tools/verify_manifest.py` against the read-only fetch pilot download tree.

Command:

```powershell
python tools\verify_manifest.py `
  --manifest tmp\pilot-directory-upload.jsonl `
  --download-root downloads\pilot-directory
```

Observed:

- Status: `OK`
- Manifest records: 7
- Verified files: 7
- Verified bytes: 17,091 B
- Issues: 0

This check is local only; it does not access R2 and does not modify the source repository.
