# Contributor Guide

## 当前规则

这个仓库不接收资料本体，只接收索引、文档和工具。

不要提交：

- PDF、ZIP、RAR、7Z。
- PPT/PPTX、DOC/DOCX。
- JPG、PNG、音频、视频。
- R2 凭据、rclone 配置、`.env`。
- 本地下载目录、缓存目录、迁移临时目录。

可以提交：

- `README.md`
- `docs/**/*.md`
- `manifests/**/*.json`
- `manifests/**/*.jsonl`
- `tools/**/*.py`
- `tools/**/*.ps1`
- 测试文件和示例配置，但不能包含真实密钥。

## 添加资料的维护者流程

维护者通过本仓库工具从原资料仓库当前快照更新资源表并上传缺失对象：

```text
1. 在原资料仓库整理、添加或删除资料。
2. 在本仓库运行 scan_manifest.py 重新生成 manifest。
3. 运行 upload_objects.py 上传 R2 中缺失的新对象。
4. 提交并推送 manifests/files.jsonl 和相关文档变更。
```

不能直接 `git add` 资料文件。

## 下载资料的协作者流程

协作者通过独立 GUI 或命令行工具使用只读凭据下载：

```text
1. 配置 R2 只读凭据。
2. 更新 TYUT-ebooks-collection-neo 索引仓库。
3. 使用 ebook-neo-desktop 搜索、选择并下载资料。
4. 下载流程校验文件大小和 sha256。
```

更短的 GUI 上手流程见：`docs/collaborator-quickstart.md`。
