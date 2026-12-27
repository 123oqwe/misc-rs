//! 残留进程检查空壳（红提交）。

use std::fmt;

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

pub struct Leaks;

impl Leaks {
    pub fn start() -> Self {
        Leaks
    }

    pub fn leftovers(&self) -> Vec<Leak> {
        Vec::new()
    }
}
