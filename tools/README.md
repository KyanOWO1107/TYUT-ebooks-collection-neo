# Tools

这里后续存放迁移和协作脚本。

计划工具：

- `scan`：从旧仓库生成 manifest，必须正确处理 Git LFS pointer。
- `upload`：按 manifest 上传真实对象到 R2。
- `fetch`：按 manifest 从 R2 下载资料。
- `verify`：校验本地文件和 manifest 中的 sha256。

当前阶段不放真实凭据，也不连接 R2。

