//! 假模型服务器（STD7、D9）：在本机随机端口上听、按脚本应答的 HTTP/1.1 服务，不花钱、不联网。
//! 模型接入（STD1）的测试和命令行的验收测试（M6）都拿它当模型服务。
//!
//! 它不懂任何模型协议：应答体是脚本给的原样字节，SSE 事件、出错的 JSON 长什么样全由测试数据定；请求发到哪个路径都照样应答，
//! 方法、路径、请求头、请求体都记下来给测试断言（[`FakeRequest`]）。一个请求用掉脚本的一条（[`FakeTurn`]），按读完的先后用。
//!
//! HTTP/1.1 是手写的，只做用得到的那一小块：
//! - 读请求：请求行、请求头、按 `content-length` 读请求体；头和体分几次到都行。只认 `HTTP/1.1`。
//! - 写应答：一律用分块传输编码（`transfer-encoding: chunked`）并带 `connection: close`；一个连接只应答一个请求，应答完就关。
//!   所以“中途断”（没发结尾的零长度块就关连接）在客户端那边一定是读出错，和正常结束分得开。
//! - 不认识的请求回 400（[`BAD_REQUEST_BODY`]），不 panic。
//!
//! 用法要点：
//! - 服务器跑在自己的系统线程上、用自己的单线程 tokio 运行时；[`FakeModelServer::start`]、[`FakeModelServer::stop`] 是普通的同步函数。
//!   普通的 `#[test]`、任何 flavor 的 `#[tokio::test]` 里都能用；测试线程阻塞时（例如同步地等命令行子进程退出）服务器照样应答。
//! - 不要和暂停的时钟（`start_paused`、`tokio::time::pause`）一起用。服务器自己的延迟走它自己运行时的真时间，不受影响；
//!   可时钟暂停时，测试的运行时一空闲，tokio 就把时间直接拨到下一个定时器，等真套接字的那段时间也算空闲，于是客户端的超时、
//!   退避会在服务器还没读到请求时就触发，时有时无。退避、`retry-after` 这类只和时间有关的逻辑，用暂停的时钟加不经套接字的
//!   假件去测；经这个服务器的测试一律用真时间、小延迟。
//! - 听 `127.0.0.1:0`，端口由系统分配，同一台机器上几条测试同时跑也不会撞；`start` 返回时端口已经在听，
//!   地址从 [`FakeModelServer::base_url`] 拿。
//! - 每个测试以 `server.stop().assert_script_exactly_used()` 结尾（故意测“脚本用完”的除外）：脚本没用完、有请求拿到了
//!   脚本用完的 500、要回显的头请求里没有，都在那里失败（[`FakeSummary`]）。后台出过错也在 `stop` 里报出来。

use std::borrow::Cow;
use std::io;
use std::net::SocketAddr;
use std::sync::{mpsc, Arc, Mutex, MutexGuard, PoisonError};
use std::thread;
use std::time::Duration;

use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};
use tokio::runtime;
use tokio::sync::oneshot;
use tokio::task::{JoinError, JoinSet};
use tokio::time::{sleep, timeout};

use agent_runtime::Json;

/// 脚本用完之后再来的请求收到的响应体（D9）：状态码 500，`content-type: text/plain; charset=utf-8`，一块发完。
/// 测试看到它就知道脚本写短了；[`FakeSummary::exhausted`] 数的就是这种请求。
pub const SCRIPT_EXHAUSTED_BODY: &str =
    "fake model server: script exhausted, no scripted turn is left for this request";

/// 不认识的请求收到的响应体（D9）：状态码 400，`content-type: text/plain; charset=utf-8`，一块发完。
/// 哪些算不认识的请求见 [`FakeModelServer`]。
pub const BAD_REQUEST_BODY: &str =
    "fake model server: bad request, only HTTP/1.1 requests framed by content-length (no transfer-encoding) are understood";

/// 回显占位符（G11）：[`FakeTurn::echo_header`] 有值时，每一块里的这串字节都换成那个请求头的值。
pub const ECHO_PLACEHOLDER: &str = "{{echo}}";

/// 请求行加全部请求头最多多少字节（含结尾的空行），64 KiB；超了回 400。
pub const MAX_HEAD_BYTES: usize = 65_536;

/// 请求体最多多少字节，16 MiB；`content-length` 比它大回 400（请求体不读）。
pub const MAX_BODY_BYTES: usize = 16_777_216;

/// 应答发完、关了写的一半之后，最多再等多久（毫秒）让对方先关连接；这期间对方发来的字节读掉扔了。
const LINGER_MS: u64 = 1_000;

/// 读请求时一次最多读多少字节。
const READ_PIECE: usize = 8_192;

/// 服务器自己写、脚本里不许写的响应头（分帧由服务器定）。
const RESERVED_HEADERS: [&str; 3] = ["transfer-encoding", "content-length", "connection"];

/// 一条应答怎么结束（D9）。没有 `#[non_exhaustive]`，测试里可以穷尽地 `match`。
/// 下面说的“块”都是 [`FakeTurn::chunks`] 里的项；n 比块数大就按块数算。
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum FakeEnd {
    /// 发完全部块，再发结尾的零长度块，正常结束；然后关连接。
    Clean,
    /// 发完前 n 块就关连接、不发结尾块：客户端读响应体一定出错。0 只发响应头：这时客户端的 `send()` 一般会成功，
    /// 读响应体时才出错，所以别断言 `send()` 失败。
    CutAfter(usize),
    /// 发完前 n 块就不再发任何字节，连接一直开着，直到服务器停（[`FakeModelServer::stop`] 或丢掉服务器）才断开；
    /// 断开时同样没有结尾块。测流的空闲超时用；0 只发响应头。
    StallAfter(usize),
    /// 读完请求就关连接，什么都不回：请求照样记下、照样用掉这一条；先等 `head_delay_ms` 再关（0 就马上关）。
    /// 客户端在拿响应（`send()`）时就出错，测连接层面的失败和重试用。`status`、`headers`、`chunks`、`delay_ms` 都不用。
    CloseBeforeHead,
}

/// 脚本的一条：怎么应答一个请求（D9）。能带任意响应头、能按字节分块、能慢速、能中途断或卡住、能回显请求头。
///
/// 常用的用构造函数造（[`FakeTurn::sse`]、[`FakeTurn::sse_bytes`]、[`FakeTurn::json`]），它们给的默认值是：
/// `head_delay_ms = 0`、`delay_ms = 0`、`end = FakeEnd::Clean`、`echo_header = None`，`headers` 只有一条 `content-type`。
/// 再用链式小函数改：[`FakeTurn::with_header`]（追加一条响应头）、[`FakeTurn::with_end`]、[`FakeTurn::with_delays`]，例如
/// `FakeTurn::json(429, body).with_header("retry-after", "1")`、`FakeTurn::sse(&chunks).with_end(FakeEnd::CutAfter(1))`。
/// 加响应头用 `with_header` 或 `headers.push`，不要用结构体更新语法整个换掉 `headers`：那样会把 `content-type` 丢掉。
/// `echo_header` 没有链式函数，用结构体更新语法改。
/// 字段的限制由 [`FakeModelServer::start`] 查，有一条不合规整个脚本都不收。
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct FakeTurn {
    /// HTTP 状态码。只许 200 到 599，且不许 204、205、304（这三个按 HTTP 不能带响应体，客户端会读错）；
    /// 1xx 也不许（客户端会一直等最终的应答）。
    pub status: u16,
    /// 额外的响应头，按顺序原样写在服务器自己的两条（`transfer-encoding: chunked`、`connection: close`）后面，
    /// 同名的写几条发几条。名字必须是 HTTP 的 token（字母、数字和 ``!#$%&'*+-.^_`|~`` 这几个符号）；
    /// 值里不许有控制字符（制表符除外），回车、换行都不行；不许写 `transfer-encoding`、`content-length`、`connection`
    /// （不分大小写），分帧由服务器定。这里没写 `content-type` 就不发 `content-type`；构造函数都只放一条 `content-type`。
    pub headers: Vec<(String, String)>,
    /// 响应体，每一项按分块编码的一块发，字节原样（只有回显占位符会被替换，见 `echo_header`）；列表是空的，响应体就是空的。
    /// 不必是合法的 UTF-8：一个多字节字符可以拆在两块里（流式解析最常见的毛病就出在这里），客户端会分两次读到。
    /// 空的那一项不发（零长度的块在分块编码里表示响应体结束），回显替换之后变成空的也不发；但照样先等 `delay_ms`、
    /// 照样算进 `end` 的块数。
    pub chunks: Vec<Vec<u8>>,
    /// 发状态行和响应头之前等多久（毫秒），从请求读完算起；`FakeEnd::CloseBeforeHead` 时是等多久再关连接。
    /// 0 表示不等，不设上限（`u64::MAX` 实际上就是一直不回）。测“连上了却迟迟不来第一个字节”用。
    pub head_delay_ms: u64,
    /// 每一块之前等多久（毫秒），第一块也等（从响应头发出去算起）；0 表示不等，不设上限。测慢速、测块与块之间的超时用。
    /// 空的那一块也等；`end` 截掉的块不等（断开或卡住紧跟在最后发出的那一块后面）。
    pub delay_ms: u64,
    /// 怎么结束，见 [`FakeEnd`]。
    pub end: FakeEnd,
    /// 回显请求头（G11）。`Some(名字)`：发每一块之前，把块里的每个 [`ECHO_PLACEHOLDER`] 都换成请求里这个头的值；
    /// 名字不分大小写，同名的取第一条。请求里没有这个头：换成空串、照样应答，再记一次“回显落空”
    /// （[`FakeSummary::echo_missing`]），所以最后的 `assert_script_exactly_used()` 会失败，回显的测试不会什么都没测就绿。
    /// [`FakeModelServer::start`] 两头都查：有块含占位符而这里是 `None`，或者这里有值而哪一块都没有占位符，都不收；
    /// 名字不是 HTTP 的 token 也不收。值原样放、不转义（要放进 JSON 字符串里，测试自己保证值里没有引号和反斜杠）；
    /// 替换在一块里面做，占位符不能拆在两块里。两种协议放密钥的头不一样（`authorization`、`x-api-key`），所以名字由测试指定。
    pub echo_header: Option<String>,
}

impl FakeTurn {
    /// 正常的 SSE 流（STD1）：状态码 200，响应头只有 `content-type: text/event-stream`，`chunks` 每一项一块（取它的 UTF-8 字节）；
    /// 不等、正常结束、不回显。
    pub fn sse(chunks: &[&str]) -> FakeTurn {
        plain_turn(
            200,
            "text/event-stream",
            chunks
                .iter()
                .map(|chunk| chunk.as_bytes().to_vec())
                .collect(),
        )
    }

    /// 和 [`FakeTurn::sse`] 一样，只是块按字节给：用来把一个多字节字符拆在两块里，或者发不合法的 UTF-8。
    pub fn sse_bytes(chunks: &[&[u8]]) -> FakeTurn {
        plain_turn(
            200,
            "text/event-stream",
            chunks.iter().map(|chunk| chunk.to_vec()).collect(),
        )
    }

    /// 一段 JSON 应答，多用来测出错（STD1）：状态码 `status`，响应头只有 `content-type: application/json`，
    /// `body` 一块发完；不等、正常结束、不回显。`body` 原样发，不查是不是合法的 JSON。
    pub fn json(status: u16, body: &str) -> FakeTurn {
        plain_turn(status, "application/json", vec![body.as_bytes().to_vec()])
    }

    /// 在 `headers` 末尾追加一条响应头，别的不动（原来的 `content-type` 留着）。
    pub fn with_header(mut self, name: &str, value: &str) -> FakeTurn {
        self.headers.push((name.to_string(), value.to_string()));
        self
    }

    /// 换掉结束方式（`end`），别的不动。
    pub fn with_end(mut self, end: FakeEnd) -> FakeTurn {
        self.end = end;
        self
    }

    /// 换掉两个延迟（`head_delay_ms`、`delay_ms`，毫秒），别的不动。
    pub fn with_delays(mut self, head_delay_ms: u64, delay_ms: u64) -> FakeTurn {
        self.head_delay_ms = head_delay_ms;
        self.delay_ms = delay_ms;
        self
    }
}

/// 服务器收到的一个请求（D9）：模型接入的测试拿它断言“发到了哪个路径、带了哪些头、体里是什么”。
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct FakeRequest {
    /// 请求行里的方法，原样（不改大小写），例如 `POST`。
    pub method: String,
    /// 请求行里的目标，原样，含查询串，例如 `/v1/messages?beta=true`。
    pub path: String,
    /// 全部请求头，按收到的顺序；名字转成小写，值去掉两头的空格和制表符，别的不动；同名的头来几条记几条。
    pub headers: Vec<(String, String)>,
    /// 请求体按 JSON 解析的结果；请求体是空的、或者不是合法的 JSON，都是 `Json::Null`（要分清看 `body_text`）。
    pub body: Json,
    /// 请求体的原文（`content-length` 那么多字节，最多 [`MAX_BODY_BYTES`]），按 UTF-8 解（不合法的字节换成 U+FFFD）；
    /// 没有请求体就是空串。
    pub body_text: String,
}

impl FakeRequest {
    /// 名字是 `name` 的请求头的值（名字不分大小写）；同名的有几条取第一条，没有就是 `None`。
    pub fn header(&self, name: &str) -> Option<&str> {
        self.headers
            .iter()
            .find(|(key, _)| key.eq_ignore_ascii_case(name))
            .map(|(_, value)| value.as_str())
    }
}

/// [`FakeModelServer::stop`] 交回的账（D9）：脚本用得对不对。测试一般直接接 [`FakeSummary::assert_script_exactly_used`]。
/// `served + exhausted` 等于 [`FakeModelServer::requests`] 的条数；`served + unserved` 等于脚本的条数；
/// `unserved` 和 `exhausted` 至少有一个是 0。
#[must_use = "end the test with .assert_script_exactly_used(), or assert on the counters"]
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct FakeSummary {
    /// 用掉的脚本条数：分给了某个请求的条数，不管应答发没发完（客户端放弃的那次尝试、`FakeEnd::CloseBeforeHead` 都算）。
    pub served: usize,
    /// 没用掉的脚本条数，就是停的时候的 [`FakeModelServer::remaining`]。
    pub unserved: usize,
    /// 脚本用完之后还来的请求数，它们收到固定的 500（[`SCRIPT_EXHAUSTED_BODY`]）。
    pub exhausted: usize,
    /// 回显落空的次数：分到的那条脚本要回显某个头（`echo_header`），请求里却没有这个头。
    pub echo_missing: usize,
    /// 回 400 的请求数（不认识的请求，见 [`FakeModelServer`]）；它们不记进 `requests()`、不用掉脚本。
    pub bad_requests: usize,
}

impl FakeSummary {
    /// 断言脚本正好用完（D9）：`unserved`、`exhausted`、`echo_missing` 有一个不是 0 就 panic；`bad_requests` 不管
    /// （故意发坏请求的测试自己断言它）。panic 的说明是固定的英文，五个数都带上：
    /// `fake model server: the script was not used exactly: unserved {unserved}, exhausted {exhausted}, echo_missing {echo_missing} (served {served}, bad_requests {bad_requests})`。
    #[track_caller]
    pub fn assert_script_exactly_used(self) {
        assert!(
            self.unserved == 0 && self.exhausted == 0 && self.echo_missing == 0,
            "fake model server: the script was not used exactly: unserved {}, exhausted {}, echo_missing {} (served {}, bad_requests {})",
            self.unserved,
            self.exhausted,
            self.echo_missing,
            self.served,
            self.bad_requests
        );
    }
}

/// 假模型服务器（STD7、D9）：在 `127.0.0.1` 上由系统分配的端口听，按脚本应答。跑在自己的系统线程和单线程 tokio 运行时上，
/// 和调用方的线程、运行时无关。
///
/// - 一个请求用掉脚本的一条：第 i 个读完的请求（从 0 数）用脚本的第 i 条。“读完”是请求头和请求体都收齐的那一刻，
///   不是客户端发出的那一刻；请求一读完就记下，在 `head_delay_ms` 开始等之前。[`FakeModelServer::requests`] 的顺序
///   和用掉脚本的顺序一致。
/// - 并发发出的几个请求，谁先读完不保证：脚本要对任何先后都成立（例如几条一样的应答）。
/// - 客户端超时放弃的那次尝试，只要请求已经整个发出来，服务器照样读完、记下、用掉一条（应答写进已经关掉的连接）。
///   所以客户端的超时不要短到和调度延迟一个量级，几百毫秒以上为宜。
/// - 脚本用完之后再来的请求也记下，收到固定的 500：`content-type: text/plain; charset=utf-8`，
///   响应体是 [`SCRIPT_EXHAUSTED_BODY`]。
/// - 不认识的请求回 400：`content-type: text/plain; charset=utf-8`，响应体是 [`BAD_REQUEST_BODY`]；不记、不用掉脚本，
///   只数进 [`FakeSummary::bad_requests`]。
///   算不认识的有：请求行加请求头超过 [`MAX_HEAD_BYTES`]，或者不是合法的 UTF-8；请求行不是“方法 目标 HTTP/1.1”三段；
///   某一行请求头不是“名字: 值”（名字不是 token、冒号前有空白、续行都算），或者值里有回车、换行；带 `transfer-encoding`；
///   `content-length` 不是十进制数字、几条的值不一样、或者比 [`MAX_BODY_BYTES`] 大；`POST`、`PUT`、`PATCH` 没有
///   `content-length`。别的方法没有 `content-length` 就当没有请求体。
/// - 请求还没读完对方就关了连接：什么都不回，也不记。请求没发完、对方也不关连接：服务器一直等，不超时，这个连接不应答；
///   `stop()` 或丢掉服务器时断开。手写套接字的测试自己套超时。
/// - 每个连接只应答一个请求，应答完就关（应答带 `connection: close`）；同一个连接上多发来的字节读掉扔了。
/// - 状态行是 `HTTP/1.1 <状态码> Fake`（原因短语一律是 `Fake`，客户端不看它），接着是 `transfer-encoding: chunked`、
///   `connection: close`，再接这一条脚本的 `headers`。
/// - 后台出错不会让测试挂住：某个连接的任务 panic，或者接连接时出了不能重试的错，整个服务器马上停（端口关掉、
///   正在处理的连接断开，后面的请求连不上），[`FakeModelServer::stop`] 再把原因报出来。
pub struct FakeModelServer {
    /// 实际听的地址（端口由系统分配）。
    addr: SocketAddr,
    /// 和服务器线程共用的状态：脚本、收到的请求、几个计数。
    shared: Arc<Shared>,
    /// 叫服务器线程停下；`stop` 和 `Drop` 用掉它（丢掉它也算叫停）。
    shutdown: Option<oneshot::Sender<()>>,
    /// 服务器线程；结果是 `Err` 表示后台出过错。`stop` 等它结束，`Drop` 不等。
    thread: Option<thread::JoinHandle<Result<(), String>>>,
}

impl FakeModelServer {
    /// 起服务器（D9）：先查脚本，再在 `127.0.0.1` 上由系统分配的端口开始听，起服务器线程，等它建好自己的运行时就返回
    /// （通常不到一毫秒）。返回时端口已经在听，[`FakeModelServer::base_url`] 马上能用。普通的同步函数：在哪个线程上调都行，
    /// 有没有 tokio 运行时都行。
    ///
    /// 出错：脚本里有不合规的条目（限制见 [`FakeTurn`] 各字段）报 `io::ErrorKind::InvalidInput`，说明是固定的英文
    /// `fake model server: turn <第几条，从 0 数>: <哪里不对>`，这时不开端口；绑端口、起线程、建运行时失败报系统给的错。
    pub fn start(script: Vec<FakeTurn>) -> io::Result<FakeModelServer> {
        check_script(&script)?;
        let listener = std::net::TcpListener::bind(SocketAddr::from(([127, 0, 0, 1], 0)))?;
        listener.set_nonblocking(true)?;
        let addr = listener.local_addr()?;
        let shared = Arc::new(Shared {
            script,
            state: Mutex::new(State::default()),
        });
        let (shutdown, shutdown_rx) = oneshot::channel();
        let (ready, ready_rx) = mpsc::channel();
        let thread_shared = Arc::clone(&shared);
        let thread = thread::Builder::new()
            .name("fake-model-server".to_string())
            .spawn(move || server_thread(listener, thread_shared, shutdown_rx, ready))?;
        match ready_rx.recv() {
            Ok(Ok(())) => Ok(FakeModelServer {
                addr,
                shared,
                shutdown: Some(shutdown),
                thread: Some(thread),
            }),
            // 线程已经自己结束（端口随之关掉），不用等它。
            Ok(Err(error)) => Err(error),
            Err(_) => Err(io::Error::other(
                "fake model server: the server thread ended before it was ready",
            )),
        }
    }

    /// 填进模型条目 `base_url` 的地址（5.7）：`http://127.0.0.1:<端口>`，末尾不带 `/`。Provider 在后面接协议的路径，
    /// 例如 `<base_url>/chat/completions`；服务器对任何路径都按脚本应答，路径记在 [`FakeRequest::path`] 里。
    pub fn base_url(&self) -> String {
        format!("http://{}", self.addr)
    }

    /// 到现在为止读完的全部请求，按读完的先后（D9）：第 i 条（从 0 数）用的是脚本的第 i 条，排在脚本长度之后的
    /// 是收到 500 的那些。交出的是一份拷贝，之后再来的请求不会出现在里面。回 400 的请求和没读完的请求不在里面。
    pub fn requests(&self) -> Vec<FakeRequest> {
        lock(&self.shared.state).requests.clone()
    }

    /// 脚本里还没用掉的条数（D9），和运行时那几个测试替身的 `remaining()` 同义；脚本用完以后一直是 0。
    pub fn remaining(&self) -> usize {
        self.shared.summary().unserved
    }

    /// 停服务器（D9），交回账：叫服务器线程停下，同步地等它结束（通常几毫秒）。返回时端口已经关了，正在处理的连接
    /// 一律断开（没发完的应答不再发，`FakeEnd::StallAfter` 卡住的连接也断开），服务器线程已经结束。
    ///
    /// 后台出过错（某个连接的任务 panic，或者接连接时出了不能重试的错）就在这里 panic，说明是 `fake model server: ` 加原因，
    /// 让测试失败、不会悄悄过；服务器线程本身 panic 就把那个 panic 原样续上。对方中途关连接、应答写不进去这类事不算错：
    /// 那是客户端自己不要了。脚本用得对不对不在这里查，看交回的 [`FakeSummary`]。
    #[track_caller]
    pub fn stop(mut self) -> FakeSummary {
        if let Some(shutdown) = self.shutdown.take() {
            // 接收端已经不在，说明服务器线程已经自己结束了，下面等它时会拿到结果。
            let _ = shutdown.send(());
        }
        if let Some(thread) = self.thread.take() {
            match thread.join() {
                Ok(Ok(())) => {}
                Ok(Err(why)) => panic!("fake model server: {why}"),
                Err(failure) => std::panic::resume_unwind(failure),
            }
        }
        self.shared.summary()
    }
}

impl Drop for FakeModelServer {
    /// 丢掉时停（D9）：只发停的信号，不等服务器线程结束、不报后台出过的错、不查脚本用没用完；服务器线程收到信号后
    /// 很快关掉端口，正在处理的连接跟着断开。想等停稳、想要账，调 [`FakeModelServer::stop`]。
    fn drop(&mut self) {
        if let Some(shutdown) = self.shutdown.take() {
            let _ = shutdown.send(());
        }
    }
}

/// `FakeModelServer` 和服务器线程共用的状态。
struct Shared {
    /// 脚本，启动之后不变。
    script: Vec<FakeTurn>,
    /// 收到的请求和计数。
    state: Mutex<State>,
}

/// 会变的那部分状态。
#[derive(Default)]
struct State {
    /// 读完的请求，按读完的先后；第 i 条用的是脚本的第 i 条。
    requests: Vec<FakeRequest>,
    /// 回显落空的次数。
    echo_missing: usize,
    /// 回 400 的次数。
    bad_requests: usize,
}

impl Shared {
    /// 记下一个读完的请求，并按它排在第几个取出要用的那一条脚本，连同要换进占位符的值（不回显是 `None`）；
    /// 脚本用完了是 `None`。记、取、数回显落空在同一把锁里做完，所以 `requests()` 的顺序就是用掉脚本的顺序。锁不跨 `.await`。
    fn take_turn(&self, request: FakeRequest) -> Option<(FakeTurn, Option<String>)> {
        let mut state = lock(&self.state);
        let turn = self.script.get(state.requests.len()).cloned();
        let echo = match turn.as_ref().and_then(|turn| turn.echo_header.as_deref()) {
            Some(name) => match request.header(name) {
                Some(value) => Some(value.to_string()),
                None => {
                    state.echo_missing += 1;
                    Some(String::new())
                }
            },
            None => None,
        };
        state.requests.push(request);
        turn.map(|turn| (turn, echo))
    }

    /// 数一个回 400 的请求。
    fn count_bad_request(&self) {
        lock(&self.state).bad_requests += 1;
    }

    /// 到现在为止的账。
    fn summary(&self) -> FakeSummary {
        let state = lock(&self.state);
        let recorded = state.requests.len();
        let scripted = self.script.len();
        FakeSummary {
            served: recorded.min(scripted),
            unserved: scripted.saturating_sub(recorded),
            exhausted: recorded.saturating_sub(scripted),
            echo_missing: state.echo_missing,
            bad_requests: state.bad_requests,
        }
    }
}

/// 读一个连接上的请求的结果。
enum Incoming {
    /// 读到了一个完整的请求。
    Request(FakeRequest),
    /// 不认识的请求：回 400。
    Bad,
    /// 请求还没读完对方就关了连接，或者读出错：什么都不回。
    Gone,
}

/// 请求行和请求头解析出来的东西。
struct Head {
    /// 方法，原样。
    method: String,
    /// 请求行里的目标，原样。
    path: String,
    /// 请求头，名字已转小写，值已去掉两头的空白。
    headers: Vec<(String, String)>,
    /// 请求体的字节数。
    content_length: usize,
}

/// 应答写完之后这个连接怎么办。
enum After {
    /// 收尾、关连接。
    Close,
    /// 一直开着、什么都不发，直到服务器停（`FakeEnd::StallAfter`）。
    Stall,
}

/// 服务器线程：建自己的单线程运行时，把端口交给它，告诉 `start` 准备好了（或者哪里失败了），然后接连接，直到收到停的信号。
/// 结果是 `Err` 表示后台出过错，由 `stop` 报出来。准备阶段失败时已经告诉了 `start`，这里交回 `Ok`。
/// 运行时在这个线程上建、也在这个线程上丢：调用方的线程可能在异步上下文里，在那里丢运行时会 panic。
fn server_thread(
    listener: std::net::TcpListener,
    shared: Arc<Shared>,
    shutdown: oneshot::Receiver<()>,
    ready: mpsc::Sender<io::Result<()>>,
) -> Result<(), String> {
    let runtime = match runtime::Builder::new_current_thread().enable_all().build() {
        Ok(runtime) => runtime,
        Err(error) => {
            let _ = ready.send(Err(error));
            return Ok(());
        }
    };
    runtime.block_on(async move {
        let listener = match TcpListener::from_std(listener) {
            Ok(listener) => listener,
            Err(error) => {
                let _ = ready.send(Err(error));
                return Ok(());
            }
        };
        let _ = ready.send(Ok(()));
        accept_loop(listener, shared, shutdown).await
    })
}

/// 接连接：每个连接交给 `serve`，放在一个 `JoinSet` 里管。收到停的信号（或者发信号的一头被丢掉）就停；
/// 某个连接的任务 panic、或者接连接时出了不能重试的错，也停，并把原因作为 `Err` 交回。
/// 停的时候先关端口，再取消所有连接的任务并等它们结束。
async fn accept_loop(
    listener: TcpListener,
    shared: Arc<Shared>,
    mut shutdown: oneshot::Receiver<()>,
) -> Result<(), String> {
    let mut connections: JoinSet<()> = JoinSet::new();
    let mut outcome = loop {
        tokio::select! {
            _ = &mut shutdown => break Ok(()),
            Some(done) = connections.join_next() => {
                if let Some(why) = panic_of(done) {
                    break Err(why);
                }
            }
            accepted = listener.accept() => match accepted {
                Ok((stream, _peer)) => {
                    connections.spawn(serve(stream, Arc::clone(&shared)));
                }
                Err(error) if is_transient(&error) => {}
                Err(error) => break Err(format!("accepting a connection failed: {error}")),
            },
        }
    };
    drop(listener);
    connections.abort_all();
    while let Some(done) = connections.join_next().await {
        if let Some(why) = panic_of(done) {
            if outcome.is_ok() {
                outcome = Err(why);
            }
        }
    }
    outcome
}

/// 一个连接任务的结局是不是 panic；是就给出说明。正常结束、被取消都不算。
fn panic_of(done: Result<(), JoinError>) -> Option<String> {
    match done {
        Err(failure) if failure.is_panic() => {
            Some(format!("a connection task panicked: {failure}"))
        }
        _ => None,
    }
}

/// 接连接时的错是不是只关这一个连接、可以接着接下一个（对方在被接之前就断了、被信号打断）。
fn is_transient(error: &io::Error) -> bool {
    matches!(
        error.kind(),
        io::ErrorKind::ConnectionAborted
            | io::ErrorKind::ConnectionReset
            | io::ErrorKind::Interrupted
            | io::ErrorKind::WouldBlock
    )
}

/// 应答一个连接：读请求，按脚本（或固定的 400、500）应答，然后收尾关连接，或者按 `StallAfter` 一直开着。
async fn serve(mut stream: TcpStream, shared: Arc<Shared>) {
    // 小块马上发出去：慢速和分块的时间点由脚本定，不让 Nagle 算法攒着。设不上只影响时间点、不影响内容，所以不当错误。
    let _ = stream.set_nodelay(true);
    let (turn, echo) = match read_request(&mut stream).await {
        Incoming::Gone => return,
        Incoming::Bad => {
            shared.count_bad_request();
            (fixed_turn(400, BAD_REQUEST_BODY), None)
        }
        Incoming::Request(request) => shared
            .take_turn(request)
            .unwrap_or_else(|| (fixed_turn(500, SCRIPT_EXHAUSTED_BODY), None)),
    };
    match reply(&mut stream, &turn, echo.as_deref()).await {
        Ok(After::Close) => finish(&mut stream).await,
        // 什么都不再发；服务器停时这个任务被取消，连接随之断开。
        Ok(After::Stall) => std::future::pending::<()>().await,
        // 写不进去说明对方已经关了连接，没什么可收尾的。
        Err(_) => {}
    }
}

/// 读一个请求：先读到请求头结尾的空行（最多 `MAX_HEAD_BYTES`），解析，再按 `content-length` 读够请求体。
/// 头和体分几次到都行；多读到的字节（同一连接上多发的）不管。没有超时：对方不发完也不关，就一直等。
async fn read_request(stream: &mut TcpStream) -> Incoming {
    let mut buf: Vec<u8> = Vec::new();
    let mut piece = vec![0u8; READ_PIECE];
    let head_end = loop {
        if let Some(end) = find_head_end(&buf) {
            break end;
        }
        if buf.len() >= MAX_HEAD_BYTES {
            return Incoming::Bad;
        }
        match stream.read(&mut piece).await {
            Ok(0) | Err(_) => return Incoming::Gone,
            Ok(n) => buf.extend_from_slice(&piece[..n]),
        }
    };
    if head_end > MAX_HEAD_BYTES {
        return Incoming::Bad;
    }
    // `head_end` 指向空行之后，去掉结尾的 "\r\n\r\n" 就是请求行加请求头。
    let parsed = std::str::from_utf8(&buf[..head_end - 4])
        .ok()
        .and_then(parse_head);
    let Some(head) = parsed else {
        return Incoming::Bad;
    };
    let total = head_end + head.content_length;
    if buf.len() < total {
        let have = buf.len();
        buf.resize(total, 0);
        if stream.read_exact(&mut buf[have..]).await.is_err() {
            return Incoming::Gone;
        }
    }
    let body = &buf[head_end..total];
    Incoming::Request(FakeRequest {
        method: head.method,
        path: head.path,
        headers: head.headers,
        body: serde_json::from_slice(body).unwrap_or(Json::Null),
        body_text: String::from_utf8_lossy(body).into_owned(),
    })
}

/// 请求头结尾的空行（第一个 "\r\n\r\n"）之后的位置；还没收到就是 `None`。
fn find_head_end(buf: &[u8]) -> Option<usize> {
    find(buf, b"\r\n\r\n").map(|at| at + 4)
}

/// `needle` 在 `haystack` 里第一次出现的位置；`needle` 不能是空的。
fn find(haystack: &[u8], needle: &[u8]) -> Option<usize> {
    haystack
        .windows(needle.len())
        .position(|window| window == needle)
}

/// 把 `haystack` 里的每个 `from` 都换成 `to`（`from` 不能是空的）。
fn replace_all(haystack: &[u8], from: &[u8], to: &[u8]) -> Vec<u8> {
    let mut out = Vec::with_capacity(haystack.len());
    let mut rest = haystack;
    while let Some(at) = find(rest, from) {
        out.extend_from_slice(&rest[..at]);
        out.extend_from_slice(to);
        rest = &rest[at + from.len()..];
    }
    out.extend_from_slice(rest);
    out
}

/// 解析请求行和请求头（不含结尾的空行）；不认识的（规则见 `FakeModelServer` 的说明）是 `None`。
fn parse_head(head: &str) -> Option<Head> {
    let mut lines = head.split("\r\n");
    let mut request_line = lines.next()?.split(' ');
    let method = request_line.next()?;
    let path = request_line.next()?;
    let version = request_line.next()?;
    if request_line.next().is_some()
        || !is_token(method)
        || path.is_empty()
        || version != "HTTP/1.1"
    {
        return None;
    }
    let mut headers = Vec::new();
    for line in lines {
        let (name, value) = line.split_once(':')?;
        let value = value.trim_matches([' ', '\t']);
        if !is_token(name) || value.contains(['\r', '\n']) {
            return None;
        }
        headers.push((name.to_ascii_lowercase(), value.to_string()));
    }
    if headers.iter().any(|(name, _)| name == "transfer-encoding") {
        return None;
    }
    let mut content_length: Option<usize> = None;
    for (name, value) in &headers {
        if name == "content-length" {
            if value.is_empty() || !value.bytes().all(|b| b.is_ascii_digit()) {
                return None;
            }
            let length: usize = value.parse().ok()?;
            if content_length.is_some_and(|seen| seen != length) {
                return None;
            }
            content_length = Some(length);
        }
    }
    let content_length = match content_length {
        Some(length) if length <= MAX_BODY_BYTES => length,
        Some(_) => return None,
        None if matches!(method, "POST" | "PUT" | "PATCH") => return None,
        None => 0,
    };
    Some(Head {
        method: method.to_string(),
        path: path.to_string(),
        headers,
        content_length,
    })
}

/// `text` 是不是 HTTP 的 token：不空，只有字母、数字和 ``!#$%&'*+-.^_`|~``。
fn is_token(text: &str) -> bool {
    !text.is_empty()
        && text
            .bytes()
            .all(|b| b.is_ascii_alphanumeric() || b"!#$%&'*+-.^_`|~".contains(&b))
}

/// 查脚本（限制见 `FakeTurn` 各字段的说明）；第一条不合规的报 `InvalidInput`。
fn check_script(script: &[FakeTurn]) -> io::Result<()> {
    for (index, turn) in script.iter().enumerate() {
        if !(200..=599).contains(&turn.status) || matches!(turn.status, 204 | 205 | 304) {
            return Err(bad_script(
                index,
                format!(
                    "status {} is not allowed; use 200..=599 except 204, 205 and 304",
                    turn.status
                ),
            ));
        }
        for (name, value) in &turn.headers {
            if !is_token(name) {
                return Err(bad_script(
                    index,
                    format!("header name {name:?} is not an HTTP token"),
                ));
            }
            if RESERVED_HEADERS
                .iter()
                .any(|reserved| name.eq_ignore_ascii_case(reserved))
            {
                return Err(bad_script(
                    index,
                    format!("header {name:?} is written by the server itself"),
                ));
            }
            if value.chars().any(|c| c.is_ascii_control() && c != '\t') {
                return Err(bad_script(
                    index,
                    format!("the value of header {name:?} has a control character"),
                ));
            }
        }
        let placeholder = turn
            .chunks
            .iter()
            .any(|chunk| find(chunk, ECHO_PLACEHOLDER.as_bytes()).is_some());
        match turn.echo_header.as_deref() {
            None if placeholder => {
                return Err(bad_script(
                    index,
                    format!("a chunk contains the echo placeholder {ECHO_PLACEHOLDER} but echo_header is not set"),
                ));
            }
            None => {}
            Some(name) if !is_token(name) => {
                return Err(bad_script(
                    index,
                    format!("echo_header {name:?} is not an HTTP header name"),
                ));
            }
            Some(name) if !placeholder => {
                return Err(bad_script(
                    index,
                    format!("echo_header {name:?} is set but no chunk contains the echo placeholder {ECHO_PLACEHOLDER}"),
                ));
            }
            Some(_) => {}
        }
    }
    Ok(())
}

/// 脚本第 `index` 条不合规的错。
fn bad_script(index: usize, why: String) -> io::Error {
    io::Error::new(
        io::ErrorKind::InvalidInput,
        format!("fake model server: turn {index}: {why}"),
    )
}

/// 一条只有一条 `content-type`、不等、正常结束、不回显的脚本。
fn plain_turn(status: u16, content_type: &str, chunks: Vec<Vec<u8>>) -> FakeTurn {
    FakeTurn {
        status,
        headers: vec![("content-type".to_string(), content_type.to_string())],
        chunks,
        head_delay_ms: 0,
        delay_ms: 0,
        end: FakeEnd::Clean,
        echo_header: None,
    }
}

/// 服务器自己的固定应答（400、500）：纯文本，一块发完。
fn fixed_turn(status: u16, body: &str) -> FakeTurn {
    plain_turn(
        status,
        "text/plain; charset=utf-8",
        vec![body.as_bytes().to_vec()],
    )
}

/// 按一条脚本写应答：等 `head_delay_ms`，写状态行和响应头，每块之前等 `delay_ms` 再写一块，最后按 `end` 写结尾块、
/// 或者停在那里。`echo` 是要换进占位符的值（不回显时是 `None`）。交回写完之后连接怎么办。
async fn reply(stream: &mut TcpStream, turn: &FakeTurn, echo: Option<&str>) -> io::Result<After> {
    pause(turn.head_delay_ms).await;
    let sent = match turn.end {
        FakeEnd::CloseBeforeHead => return Ok(After::Close),
        FakeEnd::Clean => turn.chunks.len(),
        FakeEnd::CutAfter(n) | FakeEnd::StallAfter(n) => n.min(turn.chunks.len()),
    };
    stream.write_all(head_text(turn).as_bytes()).await?;
    stream.flush().await?;
    for chunk in &turn.chunks[..sent] {
        pause(turn.delay_ms).await;
        let data = match echo {
            Some(value) => Cow::Owned(replace_all(
                chunk,
                ECHO_PLACEHOLDER.as_bytes(),
                value.as_bytes(),
            )),
            None => Cow::Borrowed(chunk.as_slice()),
        };
        if !data.is_empty() {
            stream.write_all(&chunk_frame(&data)).await?;
            stream.flush().await?;
        }
    }
    match turn.end {
        FakeEnd::Clean => {
            stream.write_all(b"0\r\n\r\n").await?;
            stream.flush().await?;
            Ok(After::Close)
        }
        FakeEnd::CutAfter(_) | FakeEnd::CloseBeforeHead => Ok(After::Close),
        FakeEnd::StallAfter(_) => Ok(After::Stall),
    }
}

/// 等 `ms` 毫秒；0 就不等。
async fn pause(ms: u64) {
    if ms > 0 {
        sleep(Duration::from_millis(ms)).await;
    }
}

/// 状态行加响应头（含结尾的空行）。
fn head_text(turn: &FakeTurn) -> String {
    let mut head = format!(
        "HTTP/1.1 {} Fake\r\ntransfer-encoding: chunked\r\nconnection: close\r\n",
        turn.status
    );
    for (name, value) in &turn.headers {
        head.push_str(name);
        head.push_str(": ");
        head.push_str(value);
        head.push_str("\r\n");
    }
    head.push_str("\r\n");
    head
}

/// 分块编码的一块：十六进制的长度、回车换行、内容、回车换行。`data` 不能是空的（空块表示结束）。
fn chunk_frame(data: &[u8]) -> Vec<u8> {
    let mut frame = format!("{:x}\r\n", data.len()).into_bytes();
    frame.extend_from_slice(data);
    frame.extend_from_slice(b"\r\n");
    frame
}

/// 收尾：先关写的一半（对方读到结尾，或者在中途断时读出错），再把对方还在发的字节读掉扔了，直到对方关连接、
/// 读出错或过了 `LINGER_MS`。这样真正关连接时收缓冲里没有没读的字节，系统不会发 RST 把对方还没读走的应答冲掉
/// （回 400 时请求可能还没读完）。
async fn finish(stream: &mut TcpStream) {
    if stream.shutdown().await.is_err() {
        return;
    }
    let mut sink = vec![0u8; READ_PIECE];
    let drain = async {
        loop {
            match stream.read(&mut sink).await {
                Ok(0) | Err(_) => break,
                Ok(_) => {}
            }
        }
    };
    // 过了时间就不等了，直接关：对方要么已经读完应答，要么不打算读了。
    let _ = timeout(Duration::from_millis(LINGER_MS), drain).await;
}

/// 拿锁；锁被 panic 毒化了也照样用（里面只是一份数据，改的时候不会半途 panic）。
fn lock<T>(mutex: &Mutex<T>) -> MutexGuard<'_, T> {
    mutex.lock().unwrap_or_else(PoisonError::into_inner)
}
