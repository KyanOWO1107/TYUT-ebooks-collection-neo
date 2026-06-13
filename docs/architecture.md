# Architecture

## 设计目标

`TYUT-ebooks-collection-neo` 不是资料文件仓库，而是资料索引仓库。

Git 负责：

- 记录资料清单。
- 记录原始路径、大小、sha256、对象存储 key。
- 保存迁移和协作工具。
- 保存贡献规则、下架规则和验证报告。

R2 负责：

- 保存真实资料文件。
- 通过 S3 兼容 API 提供上传和下载。
- 初期保持私有 Bucket，不开放匿名访问。

## 数据边界

初始数据边界：

- 迁移基线是旧仓库当前工作区/当前 HEAD 的资料快照。
- 不扫描 Git 历史。
- 不上传历史 commit 中已删除、已替换、已改名后不再出现在当前快照里的文件。
- 后续新增或修改资料，从 neo 仓库的 manifest 版本开始追踪。

禁止进入 Git 的内容：

- PDF、ZIP、RAR、7Z。
- PPT/PPTX、DOC/DOCX、图片、音频、视频。
- R2 凭据、rclone 配置、`.env`。
- 本地下载缓存和迁移中间文件。

允许进入 Git 的内容：

- Markdown 文档。
- JSON/JSONL manifest。
- 小型脚本和测试。
- 不含敏感信息的示例配置。

## Manifest 模型

推荐主清单文件：`manifests/files.jsonl`。

第一版 `files.jsonl` 表示迁移时刻的当前资料快照，而不是旧仓库的全历史归档。

每行一条资料记录：

```json
{"path":"资料/高等数学/示例.pdf","object_key":"objects/sha256/ab/cd/abcdef/example.pdf","size":12345678,"sha256":"abcdef","storage":"r2","visibility":"private","updated_at":"2026-06-12"}
```

字段含义：

- `path`：面向用户的原始资料路径。
- `object_key`：R2 中的对象 key。
- `size`：真实文件字节数。
- `sha256`：真实文件内容哈希。
- `storage`：当前存储后端，初期固定为 `r2`。
- `visibility`：初期固定为 `private`。
- `updated_at`：索引更新时间。

## 对象 key 策略

推荐使用内容寻址：

```text
objects/sha256/<前2位>/<第3-4位>/<完整sha256>/<原文件名>
```

这样做的好处：

- 同一内容即使出现在多个课程目录，也只需要上传一次。
- 路径重命名不会导致对象重复。
- 可以直接用 sha256 校验下载结果。

生成 manifest 时，同一个 `sha256` 会复用第一次出现记录的 canonical `object_key`。这样重复内容的不同用户路径仍可各自保留在 `path` 字段中，但下载时都会指向同一个已上传 R2 对象。

## 私有访问策略

初期不启用公开访问，也不把 `r2.dev` 或自定义域名开放为公共下载入口。

建议分两类凭据：

- 维护者写入凭据：允许 `PutObject`、`HeadObject`、`GetObject`、`ListBucket`。
- 协作者只读凭据：允许 `GetObject` 和必要的 `HeadObject`。

所有凭据只放在本机或 CI Secret 中，不能写入 Git。
