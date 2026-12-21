//! SSE 解析（D3）：自己写，带单条事件大小上限，不用现成的库。

/// 一条 SSE 事件（D3）。
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct SseEvent {
    /// `event:` 行；没有就是默认的 message。
    pub event: Option<String>,
    /// `data:` 行，多行用换行连起来。
    pub data: String,
    /// `id:` 行。
    pub id: Option<String>,
}

/// SSE 解析出错（D3）。
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum SseError {
    /// 单条事件超了上限。
    EventTooLarge {
        /// 上限（字节）。
        limit: usize,
    },
    /// 不是合法的 UTF-8。
    NotUtf8,
}

/// 增量的 SSE 解析器（D3）：一块块喂字节，吐出完整的事件。
pub struct SseParser {
    max_event_bytes: usize,
    event_bytes: usize,
    line: Vec<u8>,
    pending_cr: bool,
    bom_probe: Vec<u8>,
    bom_done: bool,
    event: Option<String>,
    data: String,
    id: Option<String>,
    has_data: bool,
    failed: Option<SseError>,
}

impl SseParser {
    /// 新建；`max_event_bytes` 是单条事件的上限（D3）。
    pub fn new(max_event_bytes: usize) -> SseParser {
        SseParser {
            max_event_bytes,
            event_bytes: 0,
            line: Vec::new(),
            pending_cr: false,
            bom_probe: Vec::new(),
            bom_done: false,
            event: None,
            data: String::new(),
            id: None,
            has_data: false,
            failed: None,
        }
    }

    /// 喂一块字节，返回这块里凑齐的事件（D3）。这一块里出错之前已经凑齐了的事件先交出去，
    /// 错误记在 `error()` 里。
    pub fn push(&mut self, chunk: &[u8]) -> Result<Vec<SseEvent>, SseError> {
        if let Some(error) = &self.failed {
            return Err(error.clone());
        }
        let mut out = Vec::new();
        match self.push_inner(chunk, &mut out) {
            Ok(()) => Ok(out),
            Err(error) => {
                self.failed = Some(error.clone());
                if out.is_empty() {
                    Err(error)
                } else {
                    Ok(out)
                }
            }
        }
    }

    /// 解析器出过的错（`push` 先把这一块里凑齐的事件交出去、错存在这里）；还没出错是 `None`。
    pub fn error(&self) -> Option<SseError> {
        self.failed.clone()
    }

    /// 流结束：交出最后一条没以空行结尾的事件，有的话（D3）。
    pub fn finish(&mut self) -> Result<Option<SseEvent>, SseError> {
        if let Some(error) = &self.failed {
            return Err(error.clone());
        }
        let mut out = Vec::new();
        let result = self.finish_inner(&mut out);
        match result {
            Ok(()) => Ok(out.pop()),
            Err(error) => {
                self.failed = Some(error.clone());
                Err(error)
            }
        }
    }

    fn push_inner(&mut self, chunk: &[u8], out: &mut Vec<SseEvent>) -> Result<(), SseError> {
        let mut index = 0;
        while index < chunk.len() && !self.bom_done {
            self.bom_probe.push(chunk[index]);
            index += 1;
            let probe = &self.bom_probe;
            if [0xEFu8, 0xBB, 0xBF].starts_with(probe) {
                if probe.len() == 3 {
                    self.bom_probe.clear();
                    self.bom_done = true;
                }
            } else {
                let pending = std::mem::take(&mut self.bom_probe);
                self.bom_done = true;
                for byte in pending {
                    self.feed_byte(byte, out)?;
                }
            }
        }
        for &byte in &chunk[index..] {
            self.feed_byte(byte, out)?;
        }
        Ok(())
    }

    fn finish_inner(&mut self, out: &mut Vec<SseEvent>) -> Result<(), SseError> {
        if !self.bom_done && !self.bom_probe.is_empty() {
            let pending = std::mem::take(&mut self.bom_probe);
            for byte in pending {
                self.feed_byte(byte, out)?;
            }
            self.bom_done = true;
        }
        if self.pending_cr || !self.line.is_empty() {
            self.pending_cr = false;
            let line = std::mem::take(&mut self.line);
            self.process_line(&line, out)?;
        }
        if self.has_data {
            out.push(self.take_event());
        }
        Ok(())
    }

    fn take_event(&mut self) -> SseEvent {
        let data = std::mem::take(&mut self.data);
        let data = match data.strip_suffix('\n') {
            Some(trimmed) => trimmed.to_string(),
            None => data,
        };
        let event = SseEvent {
            event: self.event.take(),
            data,
            id: self.id.take(),
        };
        self.has_data = false;
        self.event_bytes = 0;
        event
    }

    fn count_byte(&mut self) -> Result<(), SseError> {
        self.event_bytes += 1;
        if self.event_bytes > self.max_event_bytes {
            return Err(SseError::EventTooLarge {
                limit: self.max_event_bytes,
            });
        }
        Ok(())
    }

    fn feed_byte(&mut self, byte: u8, out: &mut Vec<SseEvent>) -> Result<(), SseError> {
        if self.pending_cr {
            self.pending_cr = false;
            if byte == b'\n' {
                self.count_byte()?;
                self.end_line(out)?;
                return Ok(());
            }
            self.end_line(out)?;
        }
        if byte == b'\r' {
            self.count_byte()?;
            self.pending_cr = true;
        } else if byte == b'\n' {
            self.count_byte()?;
            self.end_line(out)?;
        } else {
            self.count_byte()?;
            self.line.push(byte);
        }
        Ok(())
    }

    fn end_line(&mut self, out: &mut Vec<SseEvent>) -> Result<(), SseError> {
        let line = std::mem::take(&mut self.line);
        self.process_line(&line, out)
    }

    fn process_line(&mut self, line: &[u8], out: &mut Vec<SseEvent>) -> Result<(), SseError> {
        if line.is_empty() {
            if self.has_data {
                out.push(self.take_event());
            }
            self.event = None;
            self.data.clear();
            self.id = None;
            self.has_data = false;
            self.event_bytes = 0;
            return Ok(());
        }
        let text = std::str::from_utf8(line).map_err(|_| SseError::NotUtf8)?;
        if text.starts_with(':') {
            return Ok(());
        }
        let (name, mut value) = match text.split_once(':') {
            Some((name, value)) => (name, value),
            None => (text, ""),
        };
        if let Some(stripped) = value.strip_prefix(' ') {
            value = stripped;
        }
        match name {
            "event" => self.event = Some(value.to_string()),
            "data" => {
                self.data.push_str(value);
                self.data.push('\n');
                self.has_data = true;
            }
            "id" if !value.contains('\0') => {
                self.id = Some(value.to_string());
            }
            _ => {}
        }
        Ok(())
    }
}
