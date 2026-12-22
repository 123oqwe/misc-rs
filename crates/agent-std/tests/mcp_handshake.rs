use std::collections::HashMap;
use std::ops::Range;
use std::path::{Path, PathBuf};
use std::sync::{Arc, Mutex};
use std::time::Duration;

use async_trait::async_trait;
use serde_json::json;
use tokio::sync::mpsc;
use tokio::sync::mpsc::error::TryRecvError;

use agent_runtime::testkit::{tool_ctx, ExecScript, MemEnv, MemStore};
use agent_runtime::{
    Access, CancelSource, CancelToken, DirEntry, Env, EnvError, ExecCommand, ExecSpec, ExecStatus,
    ExtError, FileMeta, Json, OutputSink, OutputStream, Source, Store, Table, Tool, ToolOutcome,
};
use agent_std::config::mcp::McpServer;
use agent_std::ext::mcp::frame::{meta, Connection, Generation};
use agent_std::ext::mcp::handshake::{
    call_timeout_ms, handshake, list_tools, start, start_all, LiveServers, ToolDef,
};
use agent_std::ext::mcp::tool::McpTool;

fn connect() -> (Arc<Connection>, mpsc::Receiver<Vec<u8>>, OutputSink) {
    let (tx, rx) = mpsc::channel::<Vec<u8>>(64);
    let (sink, out) = OutputSink::channel(64);
    (Arc::new(Connection::new(tx, out)), rx, sink)
}

fn parse_line(line: &[u8]) -> Json {
    assert_eq!(line.last(), Some(&b'\n'));
    let body = &line[..line.len() - 1];
    assert!(!body.contains(&b'\n'));
    assert!(!body.contains(&b'\r'));
    serde_json::from_slice(body).unwrap()
}

fn line_bytes(value: Json) -> Vec<u8> {
    let mut bytes = serde_json::to_vec(&value).unwrap();
    bytes.push(b'\n');
    bytes
}

async fn send(sink: &OutputSink, value: Json) {
    sink.output(OutputStream::Stdout, line_bytes(value)).await;
}

fn discover_request() -> Json {
    json!({
        "jsonrpc": "2.0",
        "id": 1,
        "method": "server/discover",
        "params": {"_meta": meta()},
    })
}

fn initialize_request() -> Json {
    json!({
        "jsonrpc": "2.0",
        "id": 2,
        "method": "initialize",
        "params": {
            "protocolVersion": "2025-11-25",
            "capabilities": {},
            "clientInfo": {"name": "open-agent", "version": env!("CARGO_PKG_VERSION")},
        },
    })
}

fn modern_list_request(id: u64, cursor: Option<&str>) -> Json {
    let mut params = serde_json::Map::new();
    if let Some(cursor) = cursor {
        params.insert("cursor".to_string(), Json::String(cursor.to_string()));
    }
    params.insert("_meta".to_string(), meta());
    let params = Json::Object(params);
    json!({
        "jsonrpc": "2.0",
        "id": id,
        "method": "tools/list",
        "params": params,
    })
}

#[test]
fn call_timeout_values() {
    let bad: Result<u64, ExtError> = Err(ExtError {
        message: "[ext.mcp] call_timeout_ms must be a positive integer".to_string(),
    });
    assert_eq!(call_timeout_ms(&Json::Null), Ok(300_000));
    assert_eq!(call_timeout_ms(&json!({})), Ok(300_000));
    assert_eq!(
        call_timeout_ms(&json!({"call_timeout_ms": 50, "timeout_ms": 1})),
        Ok(50)
    );
    assert_eq!(call_timeout_ms(&json!({"call_timeout_ms": 0})), bad);
    assert_eq!(call_timeout_ms(&json!({"call_timeout_ms": "5"})), bad);
    assert_eq!(call_timeout_ms(&json!({"call_timeout_ms": 1.5})), bad);
}

#[tokio::test]
async fn modern_handshake() {
    let (conn, mut rx, sink) = connect();
    let task = tokio::spawn({
        let conn = conn.clone();
        async move { handshake(&conn).await }
    });
    let first = rx.recv().await.unwrap();
    assert_eq!(parse_line(&first), discover_request());
    send(
        &sink,
        json!({
            "jsonrpc": "2.0",
            "id": 1,
            "result": {
                "resultType": "complete",
                "supportedVersions": ["2025-11-25", "2026-07-28"],
            },
        }),
    )
    .await;
    assert_eq!(task.await.unwrap(), Ok(Generation::Modern));
    assert_eq!(rx.try_recv(), Err(TryRecvError::Empty));
}

#[tokio::test]
async fn legacy_fallback_on_any_error() {
    for code in [-32601, -32602, -32000] {
        let (conn, mut rx, sink) = connect();
        let task = tokio::spawn({
            let conn = conn.clone();
            async move { handshake(&conn).await }
        });
        let first = rx.recv().await.unwrap();
        assert_eq!(parse_line(&first), discover_request());
        send(
            &sink,
            json!({"jsonrpc": "2.0", "id": 1, "error": {"code": code, "message": "nope"}}),
        )
        .await;
        let second = rx.recv().await.unwrap();
        assert_eq!(parse_line(&second), initialize_request());
        send(
            &sink,
            json!({
                "jsonrpc": "2.0",
                "id": 2,
                "result": {
                    "protocolVersion": "2025-06-18",
                    "capabilities": {},
                    "serverInfo": {"name": "s", "version": "1"},
                },
            }),
        )
        .await;
        let third = rx.recv().await.unwrap();
        assert_eq!(
            parse_line(&third),
            json!({"jsonrpc": "2.0", "method": "notifications/initialized"})
        );
        assert_eq!(task.await.unwrap(), Ok(Generation::Legacy));
    }
}

#[tokio::test(start_paused = true)]
async fn legacy_fallback_on_probe_timeout() {
    let (conn, mut rx, sink) = connect();
    let task = tokio::spawn({
        let conn = conn.clone();
        async move { handshake(&conn).await }
    });
    let first = rx.recv().await.unwrap();
    assert_eq!(parse_line(&first), discover_request());
    let discover_at = tokio::time::Instant::now();
    let second = rx.recv().await.unwrap();
    let initialize_at = tokio::time::Instant::now();
    assert_eq!(parse_line(&second), initialize_request());
    assert_eq!(
        initialize_at.duration_since(discover_at),
        Duration::from_millis(3000)
    );
    send(
        &sink,
        json!({
            "jsonrpc": "2.0",
            "id": 2,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "serverInfo": {"name": "s", "version": "1"},
            },
        }),
    )
    .await;
    let third = rx.recv().await.unwrap();
    assert_eq!(
        parse_line(&third),
        json!({"jsonrpc": "2.0", "method": "notifications/initialized"})
    );
    assert_eq!(task.await.unwrap(), Ok(Generation::Legacy));
    send(
        &sink,
        json!({
            "jsonrpc": "2.0",
            "id": 1,
            "result": {"supportedVersions": ["2026-07-28"]},
        }),
    )
    .await;
    for _ in 0..8 {
        tokio::task::yield_now().await;
    }
    assert_eq!(conn.closed(), None);
}

#[tokio::test]
async fn modern_errors_do_not_fall_back() {
    let cases = [
        (
            json!({"jsonrpc": "2.0", "id": 1, "error": {"code": -32022, "message": "bad version"}}),
            "server/discover failed: mcp error -32022: bad version",
        ),
        (
            json!({"jsonrpc": "2.0", "id": 1, "error": {"code": -32021, "message": "need cap"}}),
            "server/discover failed: mcp error -32021: need cap",
        ),
        (
            json!({
                "jsonrpc": "2.0",
                "id": 1,
                "result": {"supportedVersions": ["2027-01-01", 5, "2027-06-01"]},
            }),
            "no common protocol version (server supports: 2027-01-01, 2027-06-01)",
        ),
        (
            json!({"jsonrpc": "2.0", "id": 1, "result": {}}),
            "no common protocol version (server supports: )",
        ),
    ];
    for (response, expected) in cases {
        let (conn, mut rx, sink) = connect();
        let task = tokio::spawn({
            let conn = conn.clone();
            async move { handshake(&conn).await }
        });
        let first = rx.recv().await.unwrap();
        assert_eq!(parse_line(&first), discover_request());
        send(&sink, response).await;
        assert_eq!(task.await.unwrap(), Err(expected.to_string()));
        assert_eq!(rx.try_recv(), Err(TryRecvError::Empty));
    }
}

async fn handshake_after_probe_error(
    initialize_response: Option<Json>,
) -> Result<Generation, String> {
    let (conn, mut rx, sink) = connect();
    let task = tokio::spawn({
        let conn = conn.clone();
        async move { handshake(&conn).await }
    });
    let first = rx.recv().await.unwrap();
    assert_eq!(parse_line(&first), discover_request());
    send(
        &sink,
        json!({"jsonrpc": "2.0", "id": 1, "error": {"code": -32601, "message": "Method not found"}}),
    )
    .await;
    let second = rx.recv().await.unwrap();
    assert_eq!(parse_line(&second), initialize_request());
    match initialize_response {
        Some(response) => send(&sink, response).await,
        None => drop(sink),
    }
    task.await.unwrap()
}

#[tokio::test]
async fn legacy_initialize_failures() {
    let cases = [
        (
            Some(json!({
                "jsonrpc": "2.0",
                "id": 2,
                "result": {"protocolVersion": "2023-01-01"},
            })),
            "unsupported protocol version 2023-01-01",
        ),
        (
            Some(json!({
                "jsonrpc": "2.0",
                "id": 2,
                "error": {"code": -32603, "message": "boom"},
            })),
            "initialize failed: mcp error -32603: boom",
        ),
        (
            Some(json!({"jsonrpc": "2.0", "id": 2, "result": {}})),
            "unsupported protocol version null",
        ),
    ];
    for (response, expected) in cases {
        assert_eq!(
            handshake_after_probe_error(response).await,
            Err(expected.to_string())
        );
    }
    assert_eq!(
        handshake_after_probe_error(None).await,
        Err("server exited during the handshake".to_string())
    );
}

#[tokio::test]
async fn list_tools_paging() {
    let (conn, mut rx, sink) = connect();
    let task = tokio::spawn({
        let conn = conn.clone();
        async move {
            list_tools(&conn, Generation::Modern, "s")
                .await
                .map(|(tools, _)| tools)
        }
    });
    let first = rx.recv().await.unwrap();
    assert_eq!(parse_line(&first), modern_list_request(1, None));
    send(
        &sink,
        json!({
            "jsonrpc": "2.0",
            "id": 1,
            "result": {"tools": [{"name": "a"}], "nextCursor": "c2"},
        }),
    )
    .await;
    let second = rx.recv().await.unwrap();
    assert_eq!(parse_line(&second), modern_list_request(2, Some("c2")));
    send(
        &sink,
        json!({
            "jsonrpc": "2.0",
            "id": 2,
            "result": {
                "resultType": "complete",
                "tools": [{"name": "b", "description": "B"}],
                "nextCursor": "",
            },
        }),
    )
    .await;
    assert_eq!(
        task.await.unwrap(),
        Ok(vec![
            ToolDef {
                name: "a".to_string(),
                raw: json!({"name": "a"}),
            },
            ToolDef {
                name: "b".to_string(),
                raw: json!({"name": "b", "description": "B"}),
            },
        ])
    );
    assert_eq!(rx.try_recv(), Err(TryRecvError::Empty));

    let (conn2, mut rx2, sink2) = connect();
    let task2 = tokio::spawn({
        let conn = conn2.clone();
        async move {
            list_tools(&conn, Generation::Legacy, "s")
                .await
                .map(|(tools, _)| tools)
        }
    });
    let first_legacy = rx2.recv().await.unwrap();
    assert_eq!(
        parse_line(&first_legacy),
        json!({"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}})
    );
    send(
        &sink2,
        json!({
            "jsonrpc": "2.0",
            "id": 1,
            "result": {"resultType": "whatever", "tools": []},
        }),
    )
    .await;
    assert_eq!(task2.await.unwrap(), Ok(Vec::<ToolDef>::new()));
    assert_eq!(rx2.try_recv(), Err(TryRecvError::Empty));
}

async fn list_tools_with_response(
    server: &str,
    response: Json,
) -> Result<(Vec<ToolDef>, Vec<String>), String> {
    let server = server.to_string();
    let (conn, mut rx, sink) = connect();
    let task = tokio::spawn({
        let conn = conn.clone();
        async move { list_tools(&conn, Generation::Modern, &server).await }
    });
    let first = rx.recv().await.unwrap();
    assert_eq!(parse_line(&first), modern_list_request(1, None));
    send(&sink, response).await;
    task.await.unwrap()
}

#[tokio::test]
async fn list_tools_errors() {
    let error = list_tools_with_response(
        "s",
        json!({
            "jsonrpc": "2.0",
            "id": 1,
            "error": {"code": -32603, "message": "x"},
        }),
    )
    .await;
    assert_eq!(
        error,
        Err("tools/list failed: mcp error -32603: x".to_string())
    );

    let bad_type = list_tools_with_response(
        "s",
        json!({
            "jsonrpc": "2.0",
            "id": 1,
            "result": {"resultType": "incomplete", "tools": []},
        }),
    )
    .await;
    assert_eq!(
        bad_type,
        Err("unexpected resultType incomplete in tools/list".to_string())
    );

    let no_array = list_tools_with_response(
        "s",
        json!({
            "jsonrpc": "2.0",
            "id": 1,
            "result": {},
        }),
    )
    .await;
    assert_eq!(
        no_array,
        Err("tools/list returned no tools array".to_string())
    );

    let bad_name = list_tools_with_response(
        "s",
        json!({
            "jsonrpc": "2.0",
            "id": 1,
            "result": {"tools": [{"name": "a b"}]},
        }),
    )
    .await;
    assert_eq!(
        bad_name,
        Ok((
            Vec::new(),
            vec!["skipped tool a b: the name is not valid for model providers".to_string()],
        ))
    );

    let duplicate = list_tools_with_response(
        "s",
        json!({
            "jsonrpc": "2.0",
            "id": 1,
            "result": {"tools": [{"name": "a"}, {"name": "a"}]},
        }),
    )
    .await;
    assert_eq!(duplicate, Err("duplicate tool name a".to_string()));

    let nameless = list_tools_with_response(
        "s",
        json!({
            "jsonrpc": "2.0",
            "id": 1,
            "result": {"tools": [{"title": "x"}]},
        }),
    )
    .await;
    assert_eq!(
        nameless,
        Err("tools/list returned a tool without a name".to_string())
    );
}

#[tokio::test]
async fn list_tools_page_limit() {
    let (conn, mut rx, sink) = connect();
    let task = tokio::spawn({
        let conn = conn.clone();
        async move {
            list_tools(&conn, Generation::Modern, "s")
                .await
                .map(|(tools, _)| tools)
        }
    });
    for _ in 0..1000 {
        let request = parse_line(&rx.recv().await.unwrap());
        assert_eq!(
            request.get("method").and_then(Json::as_str),
            Some("tools/list")
        );
        let id = request.get("id").cloned().unwrap_or(Json::Null);
        send(
            &sink,
            json!({
                "jsonrpc": "2.0",
                "id": id,
                "result": {"tools": [], "nextCursor": "n"},
            }),
        )
        .await;
    }
    assert_eq!(
        task.await.unwrap(),
        Err("tools/list returned more than 1000 pages".to_string())
    );
    assert_eq!(rx.try_recv(), Err(TryRecvError::Empty));
}

#[tokio::test]
async fn start_spec_and_failed_to_start() {
    let mem = Arc::new(MemEnv::new(PathBuf::from("/w")));
    mem.push_script(ExecScript::Fail {
        error: EnvError::Spawn {
            message: "no such program".to_string(),
        },
    });
    let env: Arc<dyn Env> = mem.clone();
    let server = McpServer {
        command: "srv".to_string(),
        args: vec!["--stdio".to_string()],
        env: vec!["TOKEN".to_string()],
    };
    let result = start("s1", &server, &env, &LiveServers::new()).await;
    assert_eq!(
        result.err(),
        Some("failed to start: Spawn { message: \"no such program\" }".to_string())
    );
    let execs = mem.take_execs();
    assert_eq!(execs.len(), 1);
    let spec = &execs[0];
    assert_eq!(
        spec.command,
        ExecCommand::Program {
            program: "srv".to_string(),
            args: vec!["--stdio".to_string()],
        }
    );
    assert_eq!(spec.cwd, None);
    assert_eq!(spec.pass_env, vec!["TOKEN".to_string()]);
    assert_eq!(spec.timeout_ms, None);
    assert!(spec.stdin.is_some());
    assert_eq!(mem.remaining(), 0);
}

#[derive(Default)]
struct FakeState {
    scripts: HashMap<String, usize>,
    execs: Vec<String>,
    received: HashMap<String, Vec<Json>>,
    stdin_closed: HashMap<String, usize>,
    returned: HashMap<String, usize>,
    cancelled: HashMap<String, usize>,
}

struct FakeEnv {
    state: Mutex<FakeState>,
}

impl FakeEnv {
    fn new() -> FakeEnv {
        FakeEnv {
            state: Mutex::new(FakeState::default()),
        }
    }

    fn lock(&self) -> std::sync::MutexGuard<'_, FakeState> {
        self.state.lock().unwrap_or_else(|e| e.into_inner())
    }

    fn push_script(&self, program: &str) {
        *self.lock().scripts.entry(program.to_string()).or_insert(0) += 1;
    }

    fn take_script(&self, program: &str) {
        let mut state = self.lock();
        state.execs.push(program.to_string());
        let left = {
            let entry = state.scripts.entry(program.to_string()).or_insert(0);
            assert!(*entry > 0, "FakeEnv: no script left for {program}");
            *entry -= 1;
            *entry
        };
        if left == 0 {
            state.scripts.remove(program);
        }
    }

    fn remaining(&self) -> usize {
        self.lock().scripts.values().sum()
    }

    fn exec_count(&self) -> usize {
        self.lock().execs.len()
    }

    fn received(&self, program: &str) -> Vec<Json> {
        self.lock()
            .received
            .get(program)
            .cloned()
            .unwrap_or_default()
    }

    fn stdin_closed(&self, program: &str) -> usize {
        self.lock().stdin_closed.get(program).copied().unwrap_or(0)
    }

    fn returned(&self, program: &str) -> usize {
        self.lock().returned.get(program).copied().unwrap_or(0)
    }

    fn cancelled(&self, program: &str) -> usize {
        self.lock().cancelled.get(program).copied().unwrap_or(0)
    }

    fn record(&self, program: &str, message: &Json) {
        self.lock()
            .received
            .entry(program.to_string())
            .or_default()
            .push(message.clone());
    }

    fn mark_stdin_closed(&self, program: &str) {
        *self
            .lock()
            .stdin_closed
            .entry(program.to_string())
            .or_insert(0) += 1;
    }

    fn mark_returned(&self, program: &str) {
        *self.lock().returned.entry(program.to_string()).or_insert(0) += 1;
    }

    fn mark_cancelled(&self, program: &str) {
        *self
            .lock()
            .cancelled
            .entry(program.to_string())
            .or_insert(0) += 1;
    }

    async fn answer(&self, program: &str, message: &Json, out: &OutputSink) {
        let method = message.get("method").and_then(Json::as_str).unwrap_or("");
        let id = message.get("id").cloned().unwrap_or(Json::Null);
        match (program, method) {
            ("a" | "names" | "dup", "server/discover") => {
                send(
                    out,
                    json!({
                        "jsonrpc": "2.0",
                        "id": id,
                        "result": {
                            "resultType": "complete",
                            "supportedVersions": ["2026-07-28"],
                        },
                    }),
                )
                .await;
            }
            ("a", "tools/list") => {
                send(
                    out,
                    json!({
                        "jsonrpc": "2.0",
                        "id": id,
                        "result": {"tools": [{"name": "t"}]},
                    }),
                )
                .await;
            }
            ("names", "tools/list") => {
                send(
                    out,
                    json!({
                        "jsonrpc": "2.0",
                        "id": id,
                        "result": {"tools": [
                            {"name": "ok_1"},
                            {"name": "has.dot"},
                            {"name": "y".repeat(65)},
                            {"name": "z".repeat(61)},
                            {"name": "z".repeat(62)},
                        ]},
                    }),
                )
                .await;
            }
            ("dup", "tools/list") => {
                send(
                    out,
                    json!({
                        "jsonrpc": "2.0",
                        "id": id,
                        "result": {"tools": [{"name": "ok_1"}, {"name": "ok_1"}]},
                    }),
                )
                .await;
            }
            ("b", "server/discover") => {
                send(
                    out,
                    json!({
                        "jsonrpc": "2.0",
                        "id": id,
                        "error": {"code": -32022, "message": "bad"},
                    }),
                )
                .await;
            }
            ("slow", "server/discover") => {
                send(
                    out,
                    json!({
                        "jsonrpc": "2.0",
                        "id": id,
                        "error": {"code": -32601, "message": "Method not found"},
                    }),
                )
                .await;
            }
            _ => {}
        }
    }
}

#[async_trait]
impl Env for FakeEnv {
    fn root(&self) -> &Path {
        Path::new("/w")
    }

    fn resolve(&self, path: &str, _access: Access) -> Result<PathBuf, EnvError> {
        Err(EnvError::NotFound {
            path: path.to_string(),
        })
    }

    async fn exec(
        &self,
        spec: ExecSpec,
        out: OutputSink,
        cancel: CancelToken,
    ) -> Result<ExecStatus, EnvError> {
        let program = match &spec.command {
            ExecCommand::Program { program, .. } => program.clone(),
            ExecCommand::Shell { command } => {
                panic!("FakeEnv only runs programs, got shell {command}")
            }
        };
        self.take_script(&program);
        let mut stdin = spec.stdin.expect("FakeEnv needs stdin");
        let mut buf: Vec<u8> = Vec::new();
        loop {
            match stdin.recv().await {
                Some(chunk) => {
                    buf.extend_from_slice(&chunk);
                    while let Some(pos) = buf.iter().position(|&b| b == b'\n') {
                        let mut line: Vec<u8> = buf.drain(..=pos).collect();
                        line.pop();
                        let message: Json =
                            serde_json::from_slice(&line).expect("valid request line");
                        self.record(&program, &message);
                        self.answer(&program, &message, &out).await;
                    }
                }
                None => {
                    self.mark_stdin_closed(&program);
                    break;
                }
            }
        }
        match program.as_str() {
            "a" | "b" | "names" | "dup" => {
                self.mark_returned(&program);
                Ok(ExecStatus {
                    code: Some(0),
                    timed_out: false,
                    cancelled: false,
                    output: Default::default(),
                })
            }
            "slow" => {
                cancel.cancelled().await;
                self.mark_cancelled(&program);
                self.mark_returned(&program);
                Ok(ExecStatus {
                    code: None,
                    timed_out: false,
                    cancelled: true,
                    output: Default::default(),
                })
            }
            other => panic!("FakeEnv: unknown program {other}"),
        }
    }

    async fn read(&self, path: &Path, _range: Option<Range<u64>>) -> Result<Vec<u8>, EnvError> {
        Err(EnvError::NotFound {
            path: path.display().to_string(),
        })
    }

    async fn write(&self, path: &Path, _bytes: &[u8]) -> Result<(), EnvError> {
        Err(EnvError::NotFound {
            path: path.display().to_string(),
        })
    }

    async fn metadata(&self, path: &Path) -> Result<FileMeta, EnvError> {
        Err(EnvError::NotFound {
            path: path.display().to_string(),
        })
    }

    async fn read_dir(&self, path: &Path) -> Result<Vec<DirEntry>, EnvError> {
        Err(EnvError::NotFound {
            path: path.display().to_string(),
        })
    }
}

async fn wait_for(mut cond: impl FnMut() -> bool) {
    for _ in 0..200 {
        if cond() {
            return;
        }
        tokio::task::yield_now().await;
    }
    assert!(cond());
}

#[tokio::test(start_paused = true)]
async fn start_all_order_and_failure() {
    let fake = Arc::new(FakeEnv::new());
    let env: Arc<dyn Env> = fake.clone();
    let server_a = McpServer {
        command: "a".to_string(),
        args: Vec::new(),
        env: Vec::new(),
    };
    let server_b = McpServer {
        command: "b".to_string(),
        args: Vec::new(),
        env: Vec::new(),
    };

    let mut only_a = Table::new();
    only_a
        .add(
            "a",
            server_a.clone(),
            Source::Code {
                package: "test".to_string(),
            },
        )
        .unwrap();
    fake.push_script("a");
    let servers = start_all(&only_a, &env, &LiveServers::new()).await.unwrap();
    assert_eq!(servers.len(), 1);
    assert_eq!(servers[0].name, "a");
    assert_eq!(servers[0].generation, Generation::Modern);
    assert_eq!(
        servers[0].tools,
        vec![ToolDef {
            name: "t".to_string(),
            raw: json!({"name": "t"}),
        }]
    );
    assert!(servers[0].process.is_some());
    drop(servers);
    wait_for(|| fake.returned("a") == 1).await;
    assert_eq!(fake.stdin_closed("a"), 1);
    assert_eq!(fake.cancelled("a"), 0);

    let mut both = Table::new();
    both.add(
        "b",
        server_b.clone(),
        Source::Code {
            package: "test".to_string(),
        },
    )
    .unwrap();
    both.add(
        "a",
        server_a.clone(),
        Source::Code {
            package: "test".to_string(),
        },
    )
    .unwrap();
    fake.push_script("a");
    fake.push_script("b");
    let result = start_all(&both, &env, &LiveServers::new()).await;
    assert_eq!(
        result.err(),
        Some(ExtError {
            message: "mcp server b: server/discover failed: mcp error -32022: bad".to_string(),
        })
    );
    wait_for(|| fake.returned("a") == 2).await;
    assert_eq!(fake.stdin_closed("a"), 2);
    assert_eq!(fake.cancelled("a"), 0);
    assert_eq!(fake.received("a").len(), 4);
    assert_eq!(fake.received("b").len(), 1);

    let empty: Table<McpServer> = Table::new();
    let none = start_all(&empty, &env, &LiveServers::new()).await.unwrap();
    assert!(none.is_empty());
    assert_eq!(fake.exec_count(), 3);
    assert_eq!(fake.remaining(), 0);
}

#[tokio::test(start_paused = true)]
async fn handshake_timeout_then_forced_shutdown() {
    let fake = Arc::new(FakeEnv::new());
    let env: Arc<dyn Env> = fake.clone();
    fake.push_script("slow");
    let server = McpServer {
        command: "slow".to_string(),
        args: Vec::new(),
        env: Vec::new(),
    };
    let began = tokio::time::Instant::now();
    let result = start("slow", &server, &env, &LiveServers::new()).await;
    assert_eq!(
        result.err(),
        Some("handshake timed out after 10000 ms".to_string())
    );
    assert_eq!(began.elapsed(), Duration::from_millis(10000));
    wait_for(|| fake.stdin_closed("slow") == 1).await;
    assert_eq!(fake.cancelled("slow"), 0);
    tokio::time::advance(Duration::from_millis(1999)).await;
    for _ in 0..50 {
        tokio::task::yield_now().await;
    }
    assert_eq!(fake.cancelled("slow"), 0);
    tokio::time::advance(Duration::from_millis(1)).await;
    wait_for(|| fake.cancelled("slow") == 1).await;
    assert_eq!(fake.returned("slow"), 1);
    assert_eq!(fake.remaining(), 0);
}

#[tokio::test(start_paused = true)]
async fn call_timeout_then_cancel_then_drop() {
    let fake = Arc::new(FakeEnv::new());
    let env: Arc<dyn Env> = fake.clone();
    fake.push_script("a");
    let server = start(
        "a",
        &McpServer {
            command: "a".to_string(),
            args: Vec::new(),
            env: Vec::new(),
        },
        &env,
        &LiveServers::new(),
    )
    .await
    .unwrap();
    let tool_def = server.tools[0].clone();
    let server = Arc::new(server);
    let t = McpTool::new(server.clone(), tool_def, 50);
    let store: Arc<dyn Store> = Arc::new(MemStore::new());
    let mut ctx = tool_ctx(Arc::new(MemEnv::new(PathBuf::from("/w"))), store);
    let source = CancelSource::new();
    ctx.cancel = source.token();

    let out = t.run(ctx.clone(), json!({})).await;
    assert_eq!(
        out,
        ToolOutcome::Unknown {
            note: "mcp call timed out after 50 ms".to_string(),
        }
    );

    let task = tokio::spawn({
        let ctx = ctx.clone();
        async move { t.run(ctx, json!({})).await }
    });
    tokio::time::sleep(Duration::from_millis(10)).await;
    source.cancel();
    let out = task.await.unwrap();
    assert_eq!(
        out,
        ToolOutcome::Unknown {
            note: "mcp call cancelled before the server answered".to_string(),
        }
    );

    drop(server);
    wait_for(|| fake.stdin_closed("a") == 1).await;
    assert_eq!(fake.returned("a"), 1);
    assert_eq!(fake.cancelled("a"), 0);
    assert_eq!(fake.remaining(), 0);
    let cancelled: Vec<Json> = fake
        .received("a")
        .into_iter()
        .filter(|m| m.get("method").and_then(Json::as_str) == Some("notifications/cancelled"))
        .collect();
    assert_eq!(cancelled.len(), 2);
    assert_eq!(cancelled[0]["params"]["reason"].as_str(), Some("timeout"));
    assert_eq!(cancelled[1]["params"]["reason"].as_str(), Some("cancelled"));
}

#[tokio::test(start_paused = true)]
async fn tools_list_skips_invalid_names() {
    let fake = Arc::new(FakeEnv::new());
    let env: Arc<dyn Env> = fake.clone();
    let server = McpServer {
        command: "names".to_string(),
        args: Vec::new(),
        env: Vec::new(),
    };
    let mut table = Table::new();
    table
        .add(
            "a",
            server,
            Source::Code {
                package: "test".to_string(),
            },
        )
        .unwrap();
    fake.push_script("names");
    let servers = start_all(&table, &env, &LiveServers::new())
        .await
        .expect("server starts");
    assert_eq!(servers.len(), 1);
    let names: Vec<String> = servers[0]
        .tools
        .iter()
        .map(|tool| tool.name.clone())
        .collect();
    assert_eq!(names, vec!["ok_1".to_string(), "z".repeat(61)]);
    let y = "y".repeat(65);
    let z = "z".repeat(62);
    assert_eq!(
        servers[0].skipped,
        vec![
            "skipped tool has.dot: the name is not valid for model providers".to_string(),
            format!("skipped tool {y}: the name is not valid for model providers"),
            format!("skipped tool {z}: the name is not valid for model providers"),
        ]
    );
    drop(servers);
    wait_for(|| fake.returned("names") == 1).await;

    let dup = McpServer {
        command: "dup".to_string(),
        args: Vec::new(),
        env: Vec::new(),
    };
    let mut dup_table = Table::new();
    dup_table
        .add(
            "a",
            dup,
            Source::Code {
                package: "test".to_string(),
            },
        )
        .unwrap();
    fake.push_script("dup");
    let result = start_all(&dup_table, &env, &LiveServers::new()).await;
    assert_eq!(
        result.err().map(|error| error.message),
        Some("mcp server a: duplicate tool name ok_1".to_string())
    );
}

#[tokio::test]
async fn live_servers_reaches_zero_after_close() {
    let fake = Arc::new(FakeEnv::new());
    let env: Arc<dyn Env> = fake.clone();
    let live = LiveServers::new();
    fake.push_script("a");
    let server = start(
        "a",
        &McpServer {
            command: "a".to_string(),
            args: Vec::new(),
            env: Vec::new(),
        },
        &env,
        &live,
    )
    .await
    .unwrap();
    drop(server);
    live.wait_empty(Duration::from_secs(5)).await;
    assert_eq!(fake.returned("a"), 1);
    assert_eq!(fake.stdin_closed("a"), 1);
    assert_eq!(fake.remaining(), 0);
}

#[tokio::test(start_paused = true)]
async fn live_servers_empty_returns_at_once() {
    let live = LiveServers::new();
    let began = tokio::time::Instant::now();
    live.wait_empty(Duration::from_secs(3600)).await;
    assert_eq!(began.elapsed(), Duration::ZERO);
}
