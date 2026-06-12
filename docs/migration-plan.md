# Migration Plan

## Phase 0: 冻结旧仓库

- 暂停向 `TYUT-ebooks-collection-private` 继续提交或推送 LFS 内容。
- 保留旧仓库原目录，不在迁移脚本验证前删除任何文件。
- 记录当前状态：
  - `git status --short --branch`
  - `git rev-list --left-right --count origin/main...main`
  - `git lfs fsck`
  - `.git/lfs` 本地缓存大小
  - 当前 HEAD 文件清单

## Phase 1: Dry-run manifest

- 扫描旧仓库当前 HEAD 的文件路径。
- 识别 LFS pointer 文件。
- 对 pointer 文件从 `.git/lfs/objects` 找到真实对象。
- 对已展开文件直接读取真实内容。
- 生成 `manifests/files.jsonl`。
- 校验记录数、总大小、sha256 和对象 key。

当前 dry-run 工具已经能生成资源 manifest。2026-06-12 的只读全量扫描写入了本地忽略目录 `tmp/manifest-resources-full.jsonl`：

- 资源记录：10,937
- 原始记录总量：18.966 GiB
- sha256 去重后对象数：10,065
- sha256 去重后对象总量：18.385 GiB
- 重复记录：872

正式迁移前仍需决定是否把 0 字节占位文件、仓库说明文件、课程列表占位文件作为对象上传，还是只保留在 manifest 中。

## Phase 2: R2 试点

- 创建 R2 私有 Bucket。
- 创建维护者写入 token。
- 创建协作者只读 token。
- 只选择一个小目录试点上传。
- 从 R2 下载回临时目录并校验 sha256。

建议试点目录优先选 `其他内容/@指导` 或更小的单课程目录。不要从全量 manifest 直接开始上传。

## Phase 3: 全量迁移

- 按 manifest 批量上传对象。
- 已存在相同 sha256 的对象不重复上传。
- 每批上传后做 `HeadObject` 校验。
- 抽样下载并校验 sha256。
- 生成迁移报告。

## Phase 4: 新流程上线

- Git 只提交 manifest、工具和文档。
- 本地资料缓存放在 `downloads/`，不进入 Git。
- 新增资料必须通过工具上传 R2 并更新 manifest。
- 协作者只读下载，维护者单独持有写入权限。

## Phase 5: 旧仓库处理

迁移验证完成前，旧仓库只读保留。

后续选择：

- 保留旧仓库归档，接受旧 LFS 对象暂时仍占配额。
- 删除并重建旧仓库，以清理远端 LFS 对象，但会丢失 issue、star、fork 等 GitHub 数据。
- 联系 GitHub Support 请求清理已迁出 LFS 对象。
