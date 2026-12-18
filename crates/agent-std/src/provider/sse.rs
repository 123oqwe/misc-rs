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
pub struct SseParser {}

impl SseParser {
    /// 新建；`max_event_bytes` 是单条事件的上限（D3）。
    pub fn new(max_event_bytes: usize) -> SseParser {
        let _ = max_event_bytes;
        todo!()
    }

    /// 喂一块字节，返回这块里凑齐的事件（D3）。
    pub fn push(&mut self, chunk: &[u8]) -> Result<Vec<SseEvent>, SseError> {
        let _ = chunk;
        todo!()
    }

    /// 流结束：交出最后一条没以空行结尾的事件，有的话（D3）。
    pub fn finish(&mut self) -> Result<Option<SseEvent>, SseError> {
        todo!()
    }
}
