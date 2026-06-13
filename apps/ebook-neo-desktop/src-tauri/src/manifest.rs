use serde::{Deserialize, Serialize};
use std::fs;
use std::path::{Path, PathBuf};
use std::process::Command;

#[derive(Debug, Deserialize)]
struct RawManifestRecord {
    path: String,
    object_key: String,
    sha256: String,
    size: u64,
    storage: String,
    updated_at: String,
    visibility: String,
}

#[derive(Debug, PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ManifestRecord {
    pub path: String,
    pub object_key: String,
    pub sha256: String,
    pub size: u64,
    pub storage: String,
    pub updated_at: String,
    pub visibility: String,
}

impl From<RawManifestRecord> for ManifestRecord {
    fn from(raw: RawManifestRecord) -> Self {
        Self {
            path: raw.path,
            object_key: raw.object_key,
            sha256: raw.sha256,
            size: raw.size,
            storage: raw.storage,
            updated_at: raw.updated_at,
            visibility: raw.visibility,
        }
    }
}

pub fn parse_manifest_jsonl(input: &str) -> Result<Vec<ManifestRecord>, String> {
    input
        .lines()
        .enumerate()
        .filter(|(_, line)| !line.trim().is_empty())
        .map(|(index, line)| {
            let raw: RawManifestRecord = serde_json::from_str(line)
                .map_err(|error| format!("Invalid manifest JSON on line {}: {}", index + 1, error))?;
            Ok(ManifestRecord::from(raw))
        })
        .collect()
}

fn default_manifest_path() -> Result<PathBuf, String> {
    let root = neo_root()?;
    let path = root.join("manifests/files.jsonl");
    if path.is_file() {
        Ok(path)
    } else {
        Err(format!("Could not find {}", path.display()))
    }
}

fn load_manifest_from_path(path: &Path) -> Result<Vec<ManifestRecord>, String> {
    let contents = fs::read_to_string(path).map_err(|error| format!("Failed to read {}: {}", path.display(), error))?;
    parse_manifest_jsonl(&contents)
}

#[tauri::command]
pub fn load_manifest() -> Result<Vec<ManifestRecord>, String> {
    let path = default_manifest_path()?;
    load_manifest_from_path(&path)
}

#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct DownloadRequest {
    pub paths: Vec<String>,
    pub download_root: String,
    pub python_command: String,
    pub rclone_path: String,
    pub remote: String,
    pub bucket: String,
}

#[derive(Debug, PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct DownloadResult {
    pub stdout: String,
    pub stderr: String,
}

fn neo_root() -> Result<PathBuf, String> {
    let mut current_dir = std::env::current_dir().map_err(|error| error.to_string())?;

    loop {
        if current_dir.join("tools/fetch_objects.py").is_file()
            && current_dir.join("manifests/files.jsonl").is_file()
        {
            return Ok(current_dir);
        }

        if !current_dir.pop() {
            return Err("Could not find TYUT-ebooks-collection-neo root from the current app directory".to_string());
        }
    }
}

fn build_fetch_command_args(request: &DownloadRequest) -> Result<Vec<String>, String> {
    if request.paths.is_empty() {
        return Err("Select at least one file before downloading".to_string());
    }
    if request.python_command.trim().is_empty() {
        return Err("Python command is required".to_string());
    }
    if request.rclone_path.trim().is_empty() {
        return Err("rclone path is required".to_string());
    }

    let mut args = vec![
        "tools/fetch_objects.py".to_string(),
        "--manifest".to_string(),
        "manifests/files.jsonl".to_string(),
        "--download-root".to_string(),
        request.download_root.clone(),
        "--remote".to_string(),
        request.remote.clone(),
        "--bucket".to_string(),
        request.bucket.clone(),
        "--execute".to_string(),
        "--transfer-mode".to_string(),
        "cat".to_string(),
        "--rclone".to_string(),
        request.rclone_path.clone(),
    ];

    for path in &request.paths {
        args.push("--path".to_string());
        args.push(path.clone());
    }

    Ok(args)
}

#[tauri::command]
pub fn download_selected(request: DownloadRequest) -> Result<DownloadResult, String> {
    let root = neo_root()?;
    let args = build_fetch_command_args(&request)?;
    let output = Command::new(&request.python_command)
        .args(args)
        .current_dir(root)
        .output()
        .map_err(|error| format!("Failed to start download command: {}", error))?;

    let result = DownloadResult {
        stdout: String::from_utf8_lossy(&output.stdout).into_owned(),
        stderr: String::from_utf8_lossy(&output.stderr).into_owned(),
    };

    if output.status.success() {
        Ok(result)
    } else {
        Err(format!(
            "Download command failed with status {}.\n{}\n{}",
            output.status, result.stdout, result.stderr
        ))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn parses_jsonl_manifest_records() {
        let input = r#"{"path":"资料/a.pdf","object_key":"objects/a.pdf","sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","size":123,"storage":"r2","updated_at":"2026-06-12","visibility":"private"}
{"path":"课件/b.pptx","object_key":"objects/b.pptx","sha256":"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","size":456,"storage":"r2","updated_at":"2026-06-12","visibility":"private"}
"#;

        let records = parse_manifest_jsonl(input).expect("manifest should parse");

        assert_eq!(records.len(), 2);
        assert_eq!(records[0].path, "资料/a.pdf");
        assert_eq!(records[0].object_key, "objects/a.pdf");
        assert_eq!(records[1].size, 456);
    }

    #[test]
    fn builds_fetch_command_args_for_selected_paths() {
        let request = DownloadRequest {
            paths: vec!["资料/a.pdf".to_string(), "课件/b.pptx".to_string()],
            download_root: "downloads/gui".to_string(),
            python_command: "python".to_string(),
            rclone_path: "rclone".to_string(),
            remote: "ebookneo-r2-readonly".to_string(),
            bucket: "tyut-ebooks-collection-neo".to_string(),
        };

        let args = build_fetch_command_args(&request).expect("args should build");

        assert_eq!(
            args,
            vec![
                "tools/fetch_objects.py",
                "--manifest",
                "manifests/files.jsonl",
                "--download-root",
                "downloads/gui",
                "--remote",
                "ebookneo-r2-readonly",
                "--bucket",
                "tyut-ebooks-collection-neo",
                "--execute",
                "--transfer-mode",
                "cat",
                "--rclone",
                "rclone",
                "--path",
                "资料/a.pdf",
                "--path",
                "课件/b.pptx",
            ]
        );
    }

    #[test]
    fn rejects_empty_download_selection() {
        let request = DownloadRequest {
            paths: Vec::new(),
            download_root: "downloads/gui".to_string(),
            python_command: "python".to_string(),
            rclone_path: "rclone".to_string(),
            remote: "ebookneo-r2-readonly".to_string(),
            bucket: "tyut-ebooks-collection-neo".to_string(),
        };

        let error = build_fetch_command_args(&request).expect_err("empty selection should fail");

        assert_eq!(error, "Select at least one file before downloading");
    }
}
