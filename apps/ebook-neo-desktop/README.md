# Ebook Neo Desktop

这是 `TYUT-ebooks-collection-neo` 的跨平台桌面客户端，技术栈为 Tauri v2、React、TypeScript 和 Vite。

当前 MVP 用于协作者私有下载：

- 读取仓库中的 `manifests/files.jsonl`。
- 按根目录浏览资料统计。
- 搜索、勾选单个文件或当前列表。
- 调用仓库已有的 `tools/fetch_objects.py` 从 Cloudflare R2 只读 remote 下载。

当前版本不包含上传、更新 manifest、账号管理或公开下载功能。

## 前置条件

所有平台都需要：

- Node.js 和 npm。
- Rust 和 Cargo。
- Python。Linux/macOS 常见命令是 `python3`，Windows 常见命令是 `python`。
- rclone，并且已经配置只读 R2 remote。

默认下载设置：

```text
download root: downloads/gui
python: python
rclone: rclone
remote: ebookneo-r2-readonly
bucket: tyut-ebooks-collection-neo
```

如果 Windows 上 `rclone` 没有进入 PATH，可以在应用右侧设置里填完整路径，例如：

```text
E:\Workplace\SW-Tools\rclone-v1.74.3-windows-amd64\rclone.exe
```

Linux/macOS 协作者通常可以保持 `rclone`，并把 Python 改成 `python3`。

## 开发命令

在本目录运行：

```bash
npm install
npm run tauri dev
```

常用验证：

```bash
npm test
npm run build
```

Rust 后端验证在 `src-tauri` 中运行：

```bash
cargo test
cargo check
```

如果 Windows 上并行编译占用内存过高，可以限制 Cargo 并发：

```powershell
$env:CARGO_BUILD_JOBS='1'; cargo test
$env:CARGO_BUILD_JOBS='1'; cargo check
```

## 下载行为

点击“开始下载”后，应用会在仓库根目录执行等价命令：

```bash
python tools/fetch_objects.py --manifest manifests/files.jsonl --download-root downloads/gui --remote ebookneo-r2-readonly --bucket tyut-ebooks-collection-neo --execute --transfer-mode cat --rclone rclone --path <manifest-path>
```

下载工具会按 manifest 中的 `sha256` 校验文件。再次下载同一文件时，本地已有且校验正确的文件会被跳过，不会重复占用额外空间。

## 已知边界

- 下载设置暂不持久化，重启应用后回到默认值。
- 下载过程当前是同步执行，命令完成后展示 stdout/stderr。
- 选择粒度目前是文件和当前可见列表，后续可以扩展为目录级队列。
- 更新 R2 对象和 manifest 仍使用命令行工具，暂不放入 GUI。
