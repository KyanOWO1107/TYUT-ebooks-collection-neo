# 协作者从零开始下载资料

这份指南面向只需要下载资料的协作者。你需要两个本地仓库：

- `TYUT-ebooks-collection-neo`：资料索引仓库，只保存资源表和文档。
- `ebook-neo-desktop`：桌面客户端下载工具。

资料文件本体存放在 Cloudflare R2 私有 Bucket 中。没有只读 R2 凭据时，即使能看到本仓库，也不能直接下载 R2 文件。

## 1. 安装基础工具

需要安装：

- Git
- rclone
- Node.js 和 npm
- Rust 和 Cargo

rclone 可从官网下载安装包：`https://rclone.org/downloads/`。

当前 GUI 还处于开发运行阶段，暂未提供安装包，所以仍需要 Node.js、npm、Rust 和 Cargo。后续打包后，普通协作者可以省去这部分开发环境。

## 2. 配置只读 R2 remote

向维护者索取只读 R2 凭据：

- Account ID
- Access Key ID
- Secret Access Key
- Bucket 名称：`tyut-ebooks-collection-neo`

运行：

```bash
rclone config
```

建议 remote 名称使用：

```text
ebookneo-r2-readonly
```

配置要点：

```text
Storage: s3
Provider: Cloudflare
Access key ID: 维护者提供的 Access Key ID
Secret access key: 维护者提供的 Secret Access Key
Endpoint: https://<Account ID>.r2.cloudflarestorage.com
ACL: private 或留空
```

配置完成后测试：

```bash
rclone lsf ebookneo-r2-readonly:tyut-ebooks-collection-neo --max-depth 1
```

能列出内容或空输出且退出成功，说明只读 remote 可用。若返回 `AccessDenied`、`NoSuchBucket` 或连接失败，请检查 remote 名称、Endpoint、Access Key 和 Secret。

## 3. 克隆资料索引仓库

```bash
git clone <TYUT-ebooks-collection-neo 的 GitHub 地址>
```

进入仓库后可确认资源表存在：

```bash
cd TYUT-ebooks-collection-neo
git pull --ff-only
```

资源表路径为：

```text
manifests/files.jsonl
```

## 4. 克隆并运行 GUI

将 GUI 仓库克隆到和索引仓库并排的位置最省事：

```bash
git clone <ebook-neo-desktop 的 GitHub 地址>
cd ebook-neo-desktop
npm install
npm run tauri dev
```

推荐目录结构：

```text
Ebook/
  TYUT-ebooks-collection-neo/
  ebook-neo-desktop/
```

这种结构下 GUI 默认的“索引仓库”设置 `../TYUT-ebooks-collection-neo` 可以直接工作。

如果两个仓库不并排，请在 GUI 右侧设置里把“索引仓库”改成 `TYUT-ebooks-collection-neo` 的绝对路径。

## 5. 在 GUI 中下载

1. 确认右侧设置：
   - `索引仓库` 指向本地 `TYUT-ebooks-collection-neo`
   - `下载目录` 是你想保存资料的位置
   - `rclone` 是 `rclone` 或 rclone 可执行文件的绝对路径
   - `Remote` 是 `ebookneo-r2-readonly`
   - `Bucket` 是 `tyut-ebooks-collection-neo`
2. 点击“保存设置”。
3. 点击“更新资源表”，从 GitHub 拉取最新 manifest。
4. 搜索或在左侧目录中选择课程/分类。
5. 勾选需要的文件。
6. 点击“开始下载”。

下载时 GUI 会：

- 按资源表中的 `object_key` 从 R2 读取文件。
- 写入临时 `.ebook-neo-part` 文件。
- 校验文件大小和 sha256。
- 校验通过后才移动成最终文件名。

再次下载同一路径会覆盖同一个目标文件，不会生成重复副本。

## 常见问题

### GUI 找不到索引仓库

把“索引仓库”改成绝对路径，例如：

```text
E:\Workplace\LR\Ebook\TYUT-ebooks-collection-neo
```

### GUI 找不到 rclone

如果 `rclone` 没有加入 PATH，把“rclone”改成可执行文件绝对路径，例如：

```text
E:\Workplace\SW-Tools\rclone-v1.74.3-windows-amd64\rclone.exe
```

Linux/macOS 可填写类似：

```text
/usr/local/bin/rclone
```

### 更新资源表失败

GUI 使用的是：

```bash
git pull --ff-only
```

如果本地索引仓库有未提交修改，或分支不能快进，Git 会失败。普通协作者通常可以保持索引仓库不做本地修改，只通过 pull 更新。

