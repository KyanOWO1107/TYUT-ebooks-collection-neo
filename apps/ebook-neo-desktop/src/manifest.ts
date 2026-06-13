export type ManifestRecord = {
  path: string;
  objectKey: string;
  sha256: string;
  size: number;
  storage: string;
  updatedAt: string;
  visibility: string;
};

export type CollectionSummary = {
  files: number;
  bytes: number;
  roots: number;
};

export type FolderSummary = {
  path: string;
  files: number;
  bytes: number;
};

export type ThemeMode = "light" | "dark";

export type AppSettings = {
  downloadRoot: string;
  pythonCommand: string;
  rclonePath: string;
  remote: string;
  bucket: string;
  downloadJobs: number;
  theme: ThemeMode;
};

export const defaultAppSettings: AppSettings = {
  downloadRoot: "downloads/gui",
  pythonCommand: "python",
  rclonePath: "rclone",
  remote: "ebookneo-r2-readonly",
  bucket: "tyut-ebooks-collection-neo",
  downloadJobs: 4,
  theme: "light",
};

export function themeAttribute(theme: string): ThemeMode {
  return theme === "dark" ? "dark" : "light";
}

export function clampDownloadJobs(jobs: number): number {
  if (!Number.isFinite(jobs)) {
    return defaultAppSettings.downloadJobs;
  }
  return Math.min(16, Math.max(1, Math.trunc(jobs)));
}

export function mergeAppSettings(settings: Partial<AppSettings>): AppSettings {
  return {
    ...defaultAppSettings,
    ...settings,
    downloadJobs: clampDownloadJobs(settings.downloadJobs ?? defaultAppSettings.downloadJobs),
    theme: themeAttribute(settings.theme ?? defaultAppSettings.theme),
  };
}

export function summarizeRecords(records: ManifestRecord[]): CollectionSummary {
  const roots = new Set(records.map((record) => record.path.split("/")[0]).filter(Boolean));
  return {
    files: records.length,
    bytes: records.reduce((total, record) => total + record.size, 0),
    roots: roots.size,
  };
}

export function buildFolderSummaries(records: ManifestRecord[]): FolderSummary[] {
  const byRoot = new Map<string, FolderSummary>();

  for (const record of records) {
    const root = record.path.split("/")[0] || record.path;
    const summary = byRoot.get(root) ?? { path: root, files: 0, bytes: 0 };
    summary.files += 1;
    summary.bytes += record.size;
    byRoot.set(root, summary);
  }

  return Array.from(byRoot.values());
}

export function filterRecords(records: ManifestRecord[], query: string): ManifestRecord[] {
  const normalizedQuery = query.trim().toLocaleLowerCase();
  if (!normalizedQuery) {
    return records;
  }

  return records.filter((record) => record.path.toLocaleLowerCase().includes(normalizedQuery));
}

export function formatBytes(bytes: number): string {
  const units = ["B", "KiB", "MiB", "GiB", "TiB"];
  let value = bytes;
  let unitIndex = 0;

  while (value >= 1024 && unitIndex < units.length - 1) {
    value /= 1024;
    unitIndex += 1;
  }

  if (unitIndex === 0) {
    return `${value} B`;
  }

  return `${value.toFixed(3)} ${units[unitIndex]}`;
}
