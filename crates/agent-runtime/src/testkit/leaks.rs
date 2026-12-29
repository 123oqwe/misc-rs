//! 测试完了看有没有留下自己起的进程（P1-X47）。

use std::collections::{HashMap, HashSet};
use std::fmt;
use std::process::Command;
use std::sync::Mutex;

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

fn snapshot() -> Result<Vec<Row>, String> {
    if is_windows() {
        let output = Command::new("powershell")
            .args([
                "-NoProfile",
                "-Command",
                "Get-CimInstance Win32_Process | Where-Object { $_.ProcessId -ne $PID } | ForEach-Object { \"$($_.ProcessId) $($_.ParentProcessId) $($_.CommandLine)\" }",
            ])
            .output();
        let output = output.map_err(|error| format!("process inspection failed: {error}"))?;
        if !output.status.success() {
            return Err(format!(
                "process inspection failed: {}",
                String::from_utf8_lossy(&output.stderr).trim()
            ));
        }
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
            if command.contains("Get-CimInstance Win32_Process") {
                continue;
            }
            rows.push(Row {
                pid,
                ppid,
                pgid: None,
                command,
            });
        }
        Ok(rows)
    } else {
        let args: Vec<&str> = if std::env::consts::OS == "linux" {
            vec!["-eo", "pid=,ppid=,pgid=,args="]
        } else {
            vec!["-axo", "pid=,ppid=,pgid=,command="]
        };
        let output = Command::new("ps")
            .args(args)
            .output()
            .map_err(|error| format!("process inspection failed: {error}"))?;
        if !output.status.success() {
            return Err(format!(
                "process inspection failed: {}",
                String::from_utf8_lossy(&output.stderr).trim()
            ));
        }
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
            if command.contains("pid=,ppid=,pgid=") {
                continue;
            }
            rows.push(Row {
                pid,
                ppid,
                pgid: Some(pgid),
                command,
            });
        }
        Ok(rows)
    }
}

pub struct Leaks {
    baseline: HashSet<u32>,
    tracked_groups: Mutex<HashSet<u32>>,
    self_pid: u32,
    self_pgid: Option<u32>,
}

impl Leaks {
    pub fn start() -> Self {
        let rows = snapshot().expect("leaks: process inspection failed");
        let self_pid = std::process::id();
        let self_pgid = rows
            .iter()
            .find(|row| row.pid == self_pid)
            .and_then(|row| row.pgid);
        Leaks {
            baseline: rows.iter().map(|row| row.pid).collect(),
            tracked_groups: Mutex::new(HashSet::new()),
            self_pid,
            self_pgid,
        }
    }

    pub fn watch_group(&self, pgid: u32) {
        self.tracked_groups
            .lock()
            .unwrap_or_else(|e| e.into_inner())
            .insert(pgid);
    }

    pub fn leftovers(&self) -> Vec<Leak> {
        let rows = snapshot().expect("leaks: process inspection failed");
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
        let tracked = self
            .tracked_groups
            .lock()
            .unwrap_or_else(|e| e.into_inner());
        let mut found: Vec<Leak> = rows
            .into_iter()
            .filter(|row| {
                row.pid != self.self_pid
                    && !self.baseline.contains(&row.pid)
                    && (owned.contains(&row.pid)
                        || row.pgid.is_some_and(|pgid| tracked.contains(&pgid))
                        || (row.ppid == 1
                            && row.pgid.is_some_and(|pgid| Some(pgid) == self.self_pgid)))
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
