import { invoke } from "@tauri-apps/api/core";
import { Download, Folder, RefreshCw, Search } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import "./App.css";
import {
  buildFolderSummaries,
  filterRecords,
  formatBytes,
  summarizeRecords,
  type ManifestRecord,
} from "./manifest";

type DownloadResult = {
  stdout: string;
  stderr: string;
};

const defaultDownloadSettings = {
  downloadRoot: "downloads/gui",
  pythonCommand: "python",
  rclonePath: "rclone",
  remote: "ebookneo-r2-readonly",
  bucket: "tyut-ebooks-collection-neo",
};

function App() {
  const [records, setRecords] = useState<ManifestRecord[]>([]);
  const [query, setQuery] = useState("");
  const [selectedPaths, setSelectedPaths] = useState<Set<string>>(new Set());
  const [activeFolder, setActiveFolder] = useState<string | null>(null);
  const [status, setStatus] = useState("正在加载 manifest...");
  const [isLoading, setIsLoading] = useState(true);
  const [isDownloading, setIsDownloading] = useState(false);
  const [downloadLog, setDownloadLog] = useState("等待选择...");
  const [downloadSettings, setDownloadSettings] = useState(defaultDownloadSettings);

  async function loadManifest() {
    setIsLoading(true);
    try {
      const loaded = await invoke<ManifestRecord[]>("load_manifest");
      setRecords(loaded);
      setSelectedPaths(new Set());
      setStatus(`已加载 ${loaded.length.toLocaleString()} 条记录`);
    } catch (error) {
      setStatus(error instanceof Error ? error.message : String(error));
    } finally {
      setIsLoading(false);
    }
  }

  useEffect(() => {
    loadManifest();
  }, []);

  const folders = useMemo(() => buildFolderSummaries(records), [records]);
  const summary = useMemo(() => summarizeRecords(records), [records]);
  const visibleRecords = useMemo(() => {
    const folderRecords = activeFolder
      ? records.filter((record) => record.path === activeFolder || record.path.startsWith(`${activeFolder}/`))
      : records;
    return filterRecords(folderRecords, query).slice(0, 500);
  }, [activeFolder, query, records]);
  const selectedRecords = useMemo(
    () => records.filter((record) => selectedPaths.has(record.path)),
    [records, selectedPaths],
  );
  const selectedBytes = selectedRecords.reduce((total, record) => total + record.size, 0);

  function togglePath(path: string) {
    setSelectedPaths((current) => {
      const next = new Set(current);
      if (next.has(path)) {
        next.delete(path);
      } else {
        next.add(path);
      }
      return next;
    });
  }

  function selectVisible() {
    setSelectedPaths((current) => {
      const next = new Set(current);
      for (const record of visibleRecords) {
        next.add(record.path);
      }
      return next;
    });
  }

  function clearSelection() {
    setSelectedPaths(new Set());
  }

  async function downloadSelected() {
    if (selectedRecords.length === 0 || isDownloading) {
      return;
    }

    setIsDownloading(true);
    setStatus(`正在下载 ${selectedRecords.length.toLocaleString()} 个文件...`);
    setDownloadLog(commandPreview);
    try {
      const result = await invoke<DownloadResult>("download_selected", {
        request: {
          paths: selectedRecords.map((record) => record.path),
          ...downloadSettings,
        },
      });
      const output = [result.stdout.trim(), result.stderr.trim()].filter(Boolean).join("\n\n");
      setDownloadLog(output || "下载命令执行完成。");
      setStatus(`下载完成：${selectedRecords.length.toLocaleString()} 个文件`);
    } catch (error) {
      setDownloadLog(error instanceof Error ? error.message : String(error));
      setStatus("下载失败");
    } finally {
      setIsDownloading(false);
    }
  }

  const commandPreview =
    selectedRecords.length === 1
      ? `${downloadSettings.pythonCommand} tools\\fetch_objects.py --manifest manifests\\files.jsonl --download-root ${downloadSettings.downloadRoot} --path '${selectedRecords[0].path}' --execute --transfer-mode cat`
      : `${downloadSettings.pythonCommand} tools\\fetch_objects.py --manifest manifests\\files.jsonl --download-root ${downloadSettings.downloadRoot} ${selectedRecords
          .slice(0, 3)
          .map((record) => `--path '${record.path}'`)
          .join(" ")}${selectedRecords.length > 3 ? " ..." : ""} --execute --transfer-mode cat`;

  return (
    <main className="app-shell">
      <aside className="sidebar" aria-label="资料分类">
        <div className="brand">
          <div className="brand-mark">EN</div>
          <div>
            <h1>Ebook Neo</h1>
            <p>TYUT R2 资料索引</p>
          </div>
        </div>

        <button className="folder-button all" onClick={() => setActiveFolder(null)} data-active={activeFolder === null}>
          <Folder size={18} />
          <span>全部资料</span>
          <strong>{summary.files.toLocaleString()}</strong>
        </button>

        <div className="folder-list">
          {folders.map((folder) => (
            <button
              className="folder-button"
              key={folder.path}
              onClick={() => setActiveFolder(folder.path)}
              data-active={activeFolder === folder.path}
            >
              <Folder size={18} />
              <span>{folder.path}</span>
              <strong>{folder.files.toLocaleString()}</strong>
            </button>
          ))}
        </div>
      </aside>

      <section className="workspace">
        <header className="toolbar">
          <div className="search-box">
            <Search size={18} />
            <input
              aria-label="搜索资料"
              value={query}
              onChange={(event) => setQuery(event.currentTarget.value)}
              placeholder="搜索路径、文件名或扩展名"
            />
          </div>
          <button className="icon-button" type="button" onClick={loadManifest} disabled={isLoading} title="重新加载">
            <RefreshCw size={18} />
          </button>
        </header>

        <section className="stats-grid" aria-label="资料统计">
          <div className="stat">
            <span>文件</span>
            <strong>{summary.files.toLocaleString()}</strong>
          </div>
          <div className="stat">
            <span>容量</span>
            <strong>{formatBytes(summary.bytes)}</strong>
          </div>
          <div className="stat">
            <span>分类</span>
            <strong>{summary.roots}</strong>
          </div>
          <div className="stat">
            <span>选中</span>
            <strong>{selectedRecords.length.toLocaleString()}</strong>
          </div>
        </section>

        <section className="content-grid">
          <div className="table-panel">
            <div className="panel-head">
              <div>
                <h2>{activeFolder ?? "全部资料"}</h2>
                <p>{status}</p>
              </div>
              <div className="selection-actions">
                <button type="button" onClick={selectVisible} disabled={visibleRecords.length === 0}>
                  选中当前列表
                </button>
                <button type="button" onClick={clearSelection} disabled={selectedPaths.size === 0}>
                  清空
                </button>
              </div>
            </div>

            <div className="resource-table" role="table" aria-label="资料列表">
              <div className="resource-row header" role="row">
                <span></span>
                <span>路径</span>
                <span>大小</span>
                <span>更新</span>
              </div>
              {visibleRecords.map((record) => (
                <label className="resource-row" key={record.path} role="row">
                  <input
                    type="checkbox"
                    checked={selectedPaths.has(record.path)}
                    onChange={() => togglePath(record.path)}
                  />
                  <span className="path-cell" title={record.path}>
                    {record.path}
                  </span>
                  <span>{formatBytes(record.size)}</span>
                  <span>{record.updatedAt}</span>
                </label>
              ))}
            </div>
          </div>

          <aside className="download-panel" aria-label="下载队列">
            <div className="panel-head compact">
              <h2>下载队列</h2>
              <p>{formatBytes(selectedBytes)}</p>
            </div>
            <div className="queue-list">
              {selectedRecords.slice(0, 8).map((record) => (
                <div className="queue-item" key={record.path}>
                  <span>{record.path.split("/").pop()}</span>
                  <small>{formatBytes(record.size)}</small>
                </div>
              ))}
              {selectedRecords.length === 0 && <p className="empty-state">从左侧列表选择文件后开始下载。</p>}
              {selectedRecords.length > 8 && <p className="empty-state">另有 {selectedRecords.length - 8} 个文件已选中。</p>}
            </div>
            <div className="settings-grid" aria-label="下载设置">
              <label>
                <span>下载目录</span>
                <input
                  value={downloadSettings.downloadRoot}
                  onChange={(event) =>
                    setDownloadSettings((settings) => ({ ...settings, downloadRoot: event.currentTarget.value }))
                  }
                />
              </label>
              <label>
                <span>Python</span>
                <input
                  value={downloadSettings.pythonCommand}
                  onChange={(event) =>
                    setDownloadSettings((settings) => ({ ...settings, pythonCommand: event.currentTarget.value }))
                  }
                />
              </label>
              <label>
                <span>rclone</span>
                <input
                  value={downloadSettings.rclonePath}
                  onChange={(event) =>
                    setDownloadSettings((settings) => ({ ...settings, rclonePath: event.currentTarget.value }))
                  }
                />
              </label>
              <label>
                <span>Remote</span>
                <input
                  value={downloadSettings.remote}
                  onChange={(event) =>
                    setDownloadSettings((settings) => ({ ...settings, remote: event.currentTarget.value }))
                  }
                />
              </label>
            </div>
            <pre className="command-preview">{selectedRecords.length > 0 ? downloadLog : "等待选择..."}</pre>
            <button
              className="primary-action"
              type="button"
              disabled={selectedRecords.length === 0 || isDownloading}
              onClick={downloadSelected}
            >
              <Download size={18} />
              {isDownloading ? "下载中" : "开始下载"}
            </button>
          </aside>
        </section>
      </section>
    </main>
  );
}

export default App;
