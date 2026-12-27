//! 测试完了看有没有留下自己起的进程（P1-X47）。

use std::collections::{HashMap, HashSet};
use std::fmt;
use std::process::Command;

#[derive(Debug, Clone)]
pub struct Leak {
    pub pid: u32,
    pub command: String,
}

impl fmt::Display for Leak {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "pid {} {}", self.pid, self.command)
    }
}

#[derive(Debug, Clone)]
struct Row {
    pid: u32,
    ppid: u32,
    pgid: Option<u32>,
    command: String,
}

fn is_windows() -> bool {
    std::env::consts::OS == "windows"
}

fn snapshot() -> Vec<Row> {
    if is_windows() {
        let output = Command::new("powershell")
            .args([
                "-NoProfile",
                "-Command",
                "Get-CimInstance Win32_Process | ForEach-Object { \"$($_.ProcessId) $($_.ParentProcessId) $($_.CommandLine)\" }",
            ])
            .output();
        let Ok(output) = output else {
            return Vec::new();
        };
        let text = String::from_utf8_lossy(&output.stdout);
        let mut rows = Vec::new();
        for line in text.lines() {
            let mut parts = line.trim().splitn(3, ' ');
            let Some(pid) = parts.next().and_then(|s| s.parse::<u32>().ok()) else {
                continue;
            };
            let Some(ppid) = parts.next().and_then(|s| s.parse::<u32>().ok()) else {
                continue;
            };
            let command = parts.next().unwrap_or("").to_string();
            rows.push(Row {
                pid,
                ppid,
                pgid: None,
                command,
            });
        }
        rows
    } else {
        let args: Vec<&str> = if std::env::consts::OS == "linux" {
            vec!["-eo", "pid=,ppid=,pgid=,args="]
        } else {
            vec!["-axo", "pid=,ppid=,pgid=,command="]
        };
        let output = Command::new("ps").args(args).output();
        let Ok(output) = output else {
            return Vec::new();
        };
        let text = String::from_utf8_lossy(&output.stdout);
        let mut rows = Vec::new();
        for line in text.lines() {
            let mut parts = line.split_whitespace();
            let Some(pid) = parts.next().and_then(|s| s.parse::<u32>().ok()) else {
                continue;
            };
            let Some(ppid) = parts.next().and_then(|s| s.parse::<u32>().ok()) else {
                continue;
            };
            let Some(pgid) = parts.next().and_then(|s| s.parse::<u32>().ok()) else {
                continue;
            };
            let command = parts.collect::<Vec<_>>().join(" ");
            rows.push(Row {
                pid,
                ppid,
                pgid: Some(pgid),
                command,
            });
        }
        rows
    }
}

pub struct Leaks {
    baseline: HashSet<u32>,
    self_pid: u32,
    self_pgid: Option<u32>,
}

impl Leaks {
    pub fn start() -> Self {
        let rows = snapshot();
        let self_pid = std::process::id();
        let self_pgid = rows
            .iter()
            .find(|row| row.pid == self_pid)
            .and_then(|row| row.pgid);
        Leaks {
            baseline: rows.into_iter().map(|row| row.pid).collect(),
            self_pid,
            self_pgid,
        }
    }

    pub fn leftovers(&self) -> Vec<Leak> {
        let rows = snapshot();
        let parents: HashMap<u32, u32> = rows.iter().map(|row| (row.pid, row.ppid)).collect();
        let mut owned: HashSet<u32> = HashSet::new();
        owned.insert(self.self_pid);
        for row in &rows {
            let mut cursor = row.pid;
            let mut steps = 0;
            while steps < 64 {
                steps += 1;
                let Some(parent) = parents.get(&cursor).copied() else {
                    break;
                };
                if parent == self.self_pid {
                    owned.insert(row.pid);
                    break;
                }
                if parent == 0 || parent == cursor {
                    break;
                }
                cursor = parent;
            }
        }
        let mut found: Vec<Leak> = rows
            .into_iter()
            .filter(|row| {
                row.pid != self.self_pid
                    && !self.baseline.contains(&row.pid)
                    && (owned.contains(&row.pid)
                        || (self.self_pgid.is_some() && row.pgid == self.self_pgid))
            })
            .map(|row| Leak {
                pid: row.pid,
                command: row.command,
            })
            .collect();
        found.sort_by_key(|leak| leak.pid);
        found
    }
}
