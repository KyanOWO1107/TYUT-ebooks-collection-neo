# Manifests

这里保存资料索引，不保存资料本体。

计划文件：

- `files.jsonl`：每行一个资料文件记录。
- `courses.json`：后续按课程组织索引时再添加。

`files.jsonl` 的每条记录应至少包含：

```json
{"path":"资料/高等数学/示例.pdf","object_key":"objects/sha256/ab/cd/abcdef/example.pdf","size":12345678,"sha256":"abcdef","storage":"r2","visibility":"private","updated_at":"2026-06-12"}
```

