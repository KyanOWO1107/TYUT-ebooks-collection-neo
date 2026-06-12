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

## 添加资料的未来流程

当前还未实现上传工具。工具完成后，维护者应通过工具添加资料：

```text
1. 把资料放到本地 staging 目录。
2. 运行上传工具。
3. 工具上传到 R2。
4. 工具更新 manifest。
5. 提交 manifest 变更。
```

不能直接 `git add` 资料文件。

## 下载资料的未来流程

当前还未实现下载工具。工具完成后，协作者应通过只读凭据下载：

```text
1. 配置 R2 只读凭据。
2. 运行下载工具。
3. 下载到本地 downloads 目录。
4. 工具校验 sha256。
```

