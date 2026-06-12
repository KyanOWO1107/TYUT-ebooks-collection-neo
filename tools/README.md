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
