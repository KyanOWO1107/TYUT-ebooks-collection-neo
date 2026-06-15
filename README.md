# TYUT-ebooks-collection-neo

这是 `TYUT-ebooks-collection-private` 的新一代索引仓库。

核心原则：

- Git 只保存元数据、清单、说明文档和工具脚本。
- PDF、ZIP、PPT、图片、音频、视频、DOC 等资料本体不进入 Git。
- 资料本体存放在 Cloudflare R2 的私有 Bucket 中。
- 协作者通过受控只读凭据和独立 GUI 按需下载资料。
- 旧仓库在迁移完成前保持只读参考，不直接删除或改写。
- 初始迁移只基于旧仓库当前资料快照，不追溯历史 commit 中已删除或已改掉的旧文件。

## 为什么改

旧仓库已经不适合继续用 Git LFS 承载资料本体：

- 当前资料真实内容估算约 18.966 GiB。
- `.git/lfs` 本地缓存约 19.149 GiB。
- 工作区中约 9,496 个文件是 LFS pointer，不是真实内容。
- 本地 `main` 与 `origin/main` 没有共同 merge base，不能按普通分支分叉处理。

## 目标工作流

初始迁移：

```text
1. 只扫描旧仓库当前工作区/当前 HEAD 中仍存在的资料文件。
2. 不遍历 Git 历史。
3. 不上传历史 commit 里已经删除、替换、改名后不再使用的旧文件。
4. 从这个快照生成第一版 manifest。
```

添加资料：

```text
1. 维护者在本地原资料仓库整理、添加或删除资料文件。
2. neo 仓库工具从原资料仓库当前快照重新生成 manifest。
3. neo 仓库工具按 sha256 只上传 R2 中缺失的新对象。
4. 维护者提交并推送 neo 仓库中的 manifest、工具和说明变化。
```

下载资料：

```text
1. 协作者 git pull 最新 neo 索引仓库，或在 GUI 中点击“更新资源表”。
2. 协作者配置只读 R2 凭据。
3. 协作者通过独立 GUI 或 fetch 工具搜索、筛选并下载需要的资料。
4. 下载流程按 sha256 校验本地文件。
```

## 当前阶段

当前仓库已经建立架构、规则和迁移工具，并完成 R2 小范围试点。真实资料文件仍不进入 Git。

已完成：

- 旧仓库当前快照 dry-run manifest 扫描。
- R2 写入、只读权限和小目录上传试点。
- 只读下载工具和本地 manifest 校验工具。
- 全量迁移 runbook：`docs/full-migration-runbook.md`。
- 初始快照资料对象已上传到 R2，并记录迁移报告：`docs/migration-report-2026-06-12.md`。
- 2026-06-13 已从原资料仓库当前快照完成一次增量更新，记录见 `docs/update-report-2026-06-13.md`。

当前 R2 状态为 10,382 个对象，23,350,644,569 B / 21.747 GiB。`manifests/files.jsonl` 是当前正式索引。

## 桌面客户端

跨平台 GUI 已迁出为独立仓库 `ebook-neo-desktop`，使用 Tauri v2 + React + TypeScript。

GUI 仍通过本仓库的 `manifests/files.jsonl` 浏览和搜索资料，并可在本仓库目录执行 `git pull --ff-only` 更新资源表；下载时由 GUI 自身调用只读 R2 remote，不再依赖本仓库的 Python 下载工具。

协作者快速上手见：`docs/collaborator-quickstart.md`。

本仓库继续保留命令行维护工具：

- `tools/scan_manifest.py`：从原资料仓库当前快照生成 manifest。
- `tools/upload_objects.py`：上传 R2 中缺失的新对象。
- `tools/fetch_objects.py`：命令行下载入口，适合不使用 GUI 的协作者或维护者。
- `tools/verify_manifest.py`：校验本地下载结果。
