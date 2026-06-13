# Tools

这里后续存放迁移和协作脚本。

计划工具：

- `scan`：从旧仓库生成 manifest，必须正确处理 Git LFS pointer。
- `upload`：按 manifest 上传真实对象到 R2。
- `fetch`：按 manifest 从 R2 下载资料。
- `verify`：校验本地文件和 manifest 中的 sha256。

## scan_manifest.py

`scan_manifest.py` 只读扫描旧仓库，生成 JSONL manifest。它会识别 Git LFS pointer，并从旧仓库的 `.git/lfs/objects` 读取真实对象计算 sha256。

示例 dry-run：

```powershell
python tools\scan_manifest.py `
  --source ..\TYUT-ebooks-collection-private `
  --output tmp\manifest-resources-full.jsonl `
  --include '@课程列表' `
  --include '其他内容' `
  --include '教材' `
  --include '课件' `
  --include '资料'
```

`tmp/` 已被 `.gitignore` 忽略，dry-run 输出不会进入 Git。

2026-06-12 的只读全量扫描结果：

- 资源记录：10,937
- 原始记录总量：18.966 GiB
- sha256 去重后对象数：10,065
- sha256 去重后对象总量：18.385 GiB
- 重复记录：872

当前阶段不放真实凭据，也不连接 R2。

## upload_objects.py

`upload_objects.py` 读取 manifest 生成上传计划，默认不会写 R2。

示例：

```powershell
python tools\upload_objects.py `
  --manifest tmp\manifest-resources-full.jsonl `
  --source ..\TYUT-ebooks-collection-private `
  --remote ebookneo-r2 `
  --bucket tyut-ebooks-collection-neo `
  --sample 3
```

2026-06-12 的 dry-run 结果：

- Manifest records: 10,937
- Unique uploads: 10,064
- Unique upload bytes: 18.385 GiB
- 0 字节对象会保留在 manifest 中，但不会计划上传到 R2。
- R2 bucket 在 dry-run 后仍为空。

执行上传必须显式传入 `--execute`。如果当前终端没有 `rclone` PATH，需要用 `--rclone` 指定完整路径。

恢复或全量上传建议使用：

- `--transfer-mode rcat`：由 Python 打开源文件并通过 stdin 传给 `rclone rcat`，绕过 `rclone copyto` 在部分 Windows Unicode 本地路径上的解析问题。
- `--skip-existing`：执行前用 `rclone lsf -R --files-only --format ps` 读取一次 R2 现有对象清单；只有对象 key 已存在且大小和 manifest 计划一致时才跳过，大小不一致会直接失败。
- `--jobs 4`：可选并发上传数。默认 `--jobs 1` 保持串行；大量小文件恢复时可用较小并发值提升吞吐。

小范围 pilot 示例：

```powershell
python tools\upload_objects.py `
  --manifest tmp\pilot-upload.jsonl `
  --source ..\TYUT-ebooks-collection-private `
  --remote ebookneo-r2 `
  --bucket tyut-ebooks-collection-neo `
  --execute `
  --rclone 'E:\Workplace\SW-Tools\rclone-v1.74.3-windows-amd64\rclone.exe'
```

恢复全量上传示例：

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

2026-06-12 的 pilot 上传结果：

- Manifest records: 1
- Unique uploads: 1
- Upload bytes: 18 B
- Uploaded object: `objects/sha256/6a/6a/6a6a80e3b4df4058d4b89cbec2beaf2f0f5eab7e4a8e065a9ac34126ab286800/input_assgin02_03.dat`
- Downloaded copy SHA256 matched the source.
- Pilot object was deleted after verification.
- R2 bucket listing returned empty after cleanup.

目录级 pilot 示例：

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

2026-06-12 的目录级 pilot 上传结果：

- Source directory: `资料/数据结构/数据结构史上最全题库/书课后习题/部分习题答案`
- Manifest records: 7
- Unique uploads: 7
- Upload bytes: 17,091 B
- `rclone lsjson --stat` confirmed all 7 remote objects with matching sizes.
- All 7 downloaded copies matched manifest SHA256 values.
- Pilot objects were deleted after verification.
- R2 bucket listing returned empty after cleanup.

## fetch_objects.py

`fetch_objects.py` 读取 manifest，从 R2 下载对象到本地 `downloads/`。默认只展示下载计划，执行下载必须显式传入 `--execute`。

在 Windows 上遇到中文或特殊标点文件名时，建议使用 `--transfer-mode cat`。该模式由 Python 创建本地文件，再通过 `rclone cat` 读取远端字节，避免 `rclone copyto` 改写本地文件名。

示例 dry-run：

```powershell
python tools\fetch_objects.py `
  --manifest tmp\pilot-directory-upload.jsonl `
  --download-root downloads\pilot-directory `
  --remote ebookneo-r2-readonly `
  --bucket tyut-ebooks-collection-neo `
  --sample 2
```

部分下载可以按 manifest 中的原始路径筛选：

- `--path '资料/数据结构/1_数据结构雨课堂题(1).pdf'`：只下载这个文件。
- `--include '资料/数据结构'`：下载这个目录下的全部文件；匹配会停在目录边界，不会误选 `资料/数据结构学/...`。
- `--path` 和 `--include` 都可以重复传入；筛选后的文件仍会恢复到原始目录结构。

部分目录 dry-run 示例：

```powershell
python tools\fetch_objects.py `
  --manifest manifests\files.jsonl `
  --download-root downloads\selection `
  --remote ebookneo-r2-readonly `
  --bucket tyut-ebooks-collection-neo `
  --include '资料/数据结构' `
  --sample 3
```

单文件 dry-run 示例：

```powershell
python tools\fetch_objects.py `
  --manifest manifests\files.jsonl `
  --download-root downloads\selection `
  --remote ebookneo-r2-readonly `
  --bucket tyut-ebooks-collection-neo `
  --path '资料/数据结构/1_数据结构雨课堂题(1).pdf' `
  --sample 1
```

执行下载：

```powershell
python tools\fetch_objects.py `
  --manifest tmp\pilot-directory-upload.jsonl `
  --download-root downloads\pilot-directory `
  --remote ebookneo-r2-readonly `
  --bucket tyut-ebooks-collection-neo `
  --sample 2 `
  --execute `
  --transfer-mode cat `
  --jobs 4 `
  --rclone 'E:\Workplace\SW-Tools\rclone-v1.74.3-windows-amd64\rclone.exe'
```

`--jobs` 控制同时下载的对象数量。默认 `--jobs 1` 保持串行；GUI 默认传入 `--jobs 4`，适合一般宽带和小批量选择。如果遇到网络不稳定、R2 请求过多或本机磁盘压力较大，可以调低。

2026-06-12 的只读下载 pilot 结果：

- Manifest records: 7
- Downloads: 7
- 0-byte local files: 0
- Download bytes: 17,091 B
- Downloaded objects: 7
- Verified files: 7
- Local downloaded files: 7
- Local downloaded bytes: 17,091 B
- The temporary R2 pilot objects were deleted after verification.
- Final R2 bucket listing returned empty output.

## verify_manifest.py

`verify_manifest.py` 只读校验本地下载目录是否和 manifest 一致。它会检查：

- manifest 中的每个文件都存在。
- 本地文件大小和 manifest `size` 一致。
- 本地文件 SHA256 和 manifest `sha256` 一致。
- 下载目录里没有 manifest 之外的额外文件。

示例：

```powershell
python tools\verify_manifest.py `
  --manifest tmp\pilot-directory-upload.jsonl `
  --download-root downloads\pilot-directory
```

2026-06-12 的 pilot 校验结果：

- Status: `OK`
- Manifest records: 7
- Verified files: 7
- Verified bytes: 17,091 B
- Issues: 0
