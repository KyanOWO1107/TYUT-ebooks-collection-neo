# TYUT-ebooks-collection-neo

这是 `TYUT-ebooks-collection-private` 的新一代索引仓库。

核心原则：

- Git 只保存元数据、清单、说明文档和工具脚本。
- PDF、ZIP、PPT、图片、音频、视频、DOC 等资料本体不进入 Git。
- 资料本体存放在 Cloudflare R2 的私有 Bucket 中。
- 协作者通过受控凭据或后续脚本按需下载资料。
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
1. 维护者把文件放入本地 staging 目录。
2. 工具计算 sha256 和大小。
3. 工具上传文件到 R2 私有 Bucket。
4. 工具更新 manifests/files.jsonl。
5. Git 只提交 manifest 和说明变化。
```

下载资料：

```text
1. 协作者 git pull 最新索引。
2. 协作者配置只读 R2 凭据。
3. 工具按 manifest 下载需要的资料。
4. 工具按 sha256 校验本地文件。
```

## 当前阶段

当前仓库只建立架构和规则，尚未接入真实 R2 Bucket，也没有迁入任何资料文件。

下一阶段会先实现 dry-run 扫描和 manifest 生成，再做一个小目录的 R2 上传试点。
