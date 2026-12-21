#![cfg(unix)]

use std::path::{Path, PathBuf};
use std::process::{Command, Output};
use std::sync::atomic::{AtomicU32, Ordering};
use std::time::{SystemTime, UNIX_EPOCH};

use agent_std::testkit::{FakeModelServer, FakeTurn};
use serde_json::Value;

const BIN: &str = env!("CARGO_BIN_EXE_openagent");

static TEMP_COUNT: AtomicU32 = AtomicU32::new(0);

struct TempDir {
    path: PathBuf,
}

impl TempDir {
    fn new(label: &str) -> TempDir {
        let nanos = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_or(0, |since| since.subsec_nanos());
        let count = TEMP_COUNT.fetch_add(1, Ordering::Relaxed);
        let name = format!(
            "os-write-failure-{label}-{}-{count}-{nanos}",
            std::process::id()
        );
        let path = std::env::temp_dir().join(name);
        std::fs::create_dir(&path).expect("create the temporary directory");
        TempDir { path }
    }

    fn path(&self) -> &Path {
        &self.path
    }
}

impl Drop for TempDir {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.path);
    }
}

struct Env {
    home: PathBuf,
    user: PathBuf,
    work: PathBuf,
}

fn prepare(label: &str) -> (TempDir, Env) {
    let tmp = TempDir::new(label);
    let home = tmp.path().join("home");
    let user = tmp.path().join("user");
    let work = tmp.path().join("work");
    for dir in [&home, &user, &work] {
        std::fs::create_dir_all(dir).expect("create the test directory");
    }
    let env = Env {
        home: agent_runtime::os::real_path(&home).expect("real home"),
        user: agent_runtime::os::real_path(&user).expect("real user"),
        work: agent_runtime::os::real_path(&work).expect("real work"),
    };
    (tmp, env)
}

fn write_models(env: &Env, server: &FakeModelServer) {
    let text = format!(
        "[models.fake]\n\
         vendor = \"test\"\n\
         protocol = \"openai_compat\"\n\
         id = \"fake-model\"\n\
         base_url = \"{}\"\n\
         key = {{ env = \"OPEN_AGENT_TEST_KEY\" }}\n\
         window = 128000\n\
         price = {{ input = 0, output = 0, cache_read = 0, cache_write = 0 }}\n\
         caps = {{ images = false, parallel_tools = true, thinking = false }}\n",
        server.base_url()
    );
    std::fs::write(env.home.join("models.toml"), text).expect("write models.toml");
}

fn write_config_profile(env: &Env) {
    std::fs::write(
        env.home.join("config.toml"),
        "model = \"fake\"\nprofile = \"wf\"\n",
    )
    .expect("write config.toml");
    std::fs::create_dir_all(env.home.join("profiles")).expect("create the profiles dir");
    std::fs::write(
        env.home.join("profiles").join("wf.toml"),
        "default = \"allow\"\n",
    )
    .expect("write wf.toml");
}

fn spawn(env: &Env, args: &[&str]) -> Output {
    Command::new(BIN)
        .args(args)
        .current_dir(&env.work)
        .env("OPEN_AGENT_HOME", &env.home)
        .env("HOME", &env.user)
        .env("USERPROFILE", &env.user)
        .env("OPEN_AGENT_TEST_KEY", "test-key")
        .env_remove("ANTHROPIC_API_KEY")
        .env_remove("DEEPSEEK_API_KEY")
        .output()
        .expect("run openagent")
}

fn spawn_limited(env: &Env, args: &[&str]) -> Output {
    Command::new("sh")
        .args(["-c", r#"trap "" XFSZ; ulimit -f 200; exec "$0" "$@""#, BIN])
        .args(args)
        .current_dir(&env.work)
        .env("OPEN_AGENT_HOME", &env.home)
        .env("HOME", &env.user)
        .env("USERPROFILE", &env.user)
        .env("OPEN_AGENT_TEST_KEY", "test-key")
        .env_remove("ANTHROPIC_API_KEY")
        .env_remove("DEEPSEEK_API_KEY")
        .output()
        .expect("run openagent under sh ulimit")
}

fn stderr_of(output: &Output) -> String {
    String::from_utf8(output.stderr.clone())
        .expect("stderr is UTF-8")
        .replace('\r', "")
}

fn sse_turn(chunks: &[String]) -> FakeTurn {
    let refs: Vec<&str> = chunks.iter().map(String::as_str).collect();
    FakeTurn::sse(&refs)
}

fn text_turn(text: &str) -> FakeTurn {
    sse_turn(&[
        format!("data: {{\"id\":\"chatcmpl-1\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[{{\"index\":0,\"delta\":{{\"role\":\"assistant\",\"content\":\"{text}\"}},\"finish_reason\":null}}]}}\n\n"),
        "data: {\"id\":\"chatcmpl-1\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[{\"index\":0,\"delta\":{},\"finish_reason\":\"stop\"}]}\n\n".to_string(),
        "data: {\"id\":\"chatcmpl-1\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[],\"usage\":{\"prompt_tokens\":1,\"completion_tokens\":1,\"total_tokens\":2}}\n\n".to_string(),
        "data: [DONE]\n\n".to_string(),
    ])
}

fn tool_turn(name: &str, args: &str) -> FakeTurn {
    let escaped = args.replace('\\', "\\\\").replace('"', "\\\"");
    sse_turn(&[
        format!("data: {{\"id\":\"chatcmpl-2\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[{{\"index\":0,\"delta\":{{\"role\":\"assistant\",\"content\":null,\"tool_calls\":[{{\"index\":0,\"id\":\"call_1\",\"type\":\"function\",\"function\":{{\"name\":\"{name}\",\"arguments\":\"{escaped}\"}}}}]}},\"finish_reason\":null}}]}}\n\n"),
        "data: {\"id\":\"chatcmpl-2\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[{\"index\":0,\"delta\":{},\"finish_reason\":\"tool_calls\"}]}\n\n".to_string(),
        "data: {\"id\":\"chatcmpl-2\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[],\"usage\":{\"prompt_tokens\":1,\"completion_tokens\":1,\"total_tokens\":2}}\n\n".to_string(),
        "data: [DONE]\n\n".to_string(),
    ])
}

fn big_text_and_tool_turn() -> FakeTurn {
    let big = "x".repeat(600_000);
    let args = r#"{"command":"touch marker"}"#.replace('\\', "\\\\").replace('"', "\\\"");
    sse_turn(&[
        format!("data: {{\"id\":\"chatcmpl-2\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[{{\"index\":0,\"delta\":{{\"role\":\"assistant\",\"content\":\"{big}\"}},\"finish_reason\":null}}]}}\n\n"),
        format!("data: {{\"id\":\"chatcmpl-2\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[{{\"index\":0,\"delta\":{{\"tool_calls\":[{{\"index\":0,\"id\":\"call_1\",\"type\":\"function\",\"function\":{{\"name\":\"bash\",\"arguments\":\"{args}\"}}}}]}},\"finish_reason\":\"tool_calls\"}}]}}\n\n"),
        "data: {\"id\":\"chatcmpl-2\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[],\"usage\":{\"prompt_tokens\":1,\"completion_tokens\":1,\"total_tokens\":2}}\n\n".to_string(),
        "data: [DONE]\n\n".to_string(),
    ])
}

fn read_events(env: &Env, id: &str) -> Vec<Value> {
    let path = env.home.join("sessions").join(format!("{id}.jsonl"));
    let text = std::fs::read_to_string(&path).expect("read the session log");
    let mut events = Vec::new();
    for line in text.lines() {
        let value: Value = serde_json::from_str(line).expect("a log line");
        if let Some(arr) = value["events"].as_array() {
            for event in arr {
                events.push(event.clone());
            }
        }
    }
    events
}

#[test]
fn log_write_failure_is_not_success() {
    let (_tmp, env) = prepare("log-write-failure");
    let server = FakeModelServer::start(vec![big_text_and_tool_turn(), text_turn("recovered")])
        .expect("start server");
    write_models(&env, &server);
    write_config_profile(&env);

    let first = spawn_limited(&env, &["--session-id", "wf1", "-p", "go"]);
    let stderr = stderr_of(&first);
    assert!(
        !env.work.join("marker").exists(),
        "log_write_failure_is_not_success: marker must not be touched after a failed append"
    );
    assert_eq!(
        server.requests().len(),
        1,
        "log_write_failure_is_not_success: server got 1 request before the failed append"
    );
    assert_eq!(
        first.status.code(),
        Some(6),
        "log_write_failure_is_not_success: expected exit 6, got {:?} {stderr}",
        first.status.code()
    );
    assert!(
        stderr.contains("the session stopped: could not write the session log"),
        "log_write_failure_is_not_success: stderr missing stop line: {stderr}"
    );

    let second = spawn(&env, &["--resume", "wf1", "--continue"]);
    let stderr2 = stderr_of(&second);
    assert_eq!(
        second.status.code(),
        Some(0),
        "log_write_failure_is_not_success: resume exited {:?} {stderr2}",
        second.status.code()
    );
    assert_eq!(
        server.requests().len(),
        2,
        "log_write_failure_is_not_success: server got 2 requests after resume"
    );
    let events = read_events(&env, "wf1");
    let assistants: Vec<&Value> = events
        .iter()
        .filter(|event| event["body"]["type"] == "AssistantMessage")
        .collect();
    assert_eq!(
        assistants.len(),
        1,
        "log_write_failure_is_not_success: exactly one AssistantMessage"
    );
    let content = assistants[0]["body"]["content"]
        .as_array()
        .expect("assistant content is an array");
    assert!(
        content
            .iter()
            .any(|block| block["type"] == "Text" && block["text"] == "recovered"),
        "log_write_failure_is_not_success: AssistantMessage text is recovered"
    );
    server.stop().assert_script_exactly_used();
}

#[test]
fn blob_write_failure_is_not_published() {
    let (_tmp, env) = prepare("blob-write-failure");
    std::fs::write(env.work.join("big.txt"), "x".repeat(600_000)).expect("write big.txt");
    let server = FakeModelServer::start(vec![
        tool_turn("read", r#"{"path":"big.txt"}"#),
        text_turn("done"),
    ])
    .expect("start server");
    write_models(&env, &server);
    write_config_profile(&env);

    let _ = spawn_limited(&env, &["--session-id", "wf2", "-p", "go"]);
    let blob_dir = env.home.join("sessions").join("wf2.blobs");
    match std::fs::read_dir(&blob_dir) {
        Ok(entries) => {
            for entry in entries {
                let entry = entry.expect("blob dir entry");
                let name = entry.file_name().to_string_lossy().into_owned();
                if name.starts_with(".tmp-") {
                    continue;
                }
                let bytes = std::fs::read(entry.path()).expect("read blob");
                assert_eq!(
                    agent_std::store::jsonl_line::sha256_hex(&bytes),
                    name,
                    "blob_write_failure_is_not_published: blob file name is its sha256"
                );
            }
        }
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => {}
        Err(error) => panic!("blob_write_failure_is_not_published: read blobs dir: {error}"),
    }
    let events = read_events(&env, "wf2");
    let mut storage_errors = 0;
    for event in &events {
        if event["body"]["type"] != "ToolResult" {
            continue;
        }
        if event["body"]["status"] == "Error" {
            let blocks = event["body"]["content"]
                .as_array()
                .expect("ToolResult content is an array");
            if blocks.iter().any(|block| {
                block["type"] == "Text"
                    && block["text"]
                        .as_str()
                        .is_some_and(|text| text.starts_with("storage error: "))
            }) {
                storage_errors += 1;
            }
        }
        let Some(content) = event["body"]["content"].as_array() else {
            continue;
        };
        for block in content {
            if block["type"] != "Ref" {
                continue;
            }
            let hash = block["blob"]["hash"]
                .as_str()
                .expect("ref blob hash is a string");
            let path = blob_dir.join(hash);
            assert!(
                path.is_file(),
                "blob_write_failure_is_not_published: referenced blob {hash} must exist"
            );
            let bytes = std::fs::read(&path).expect("read referenced blob");
            assert_eq!(
                agent_std::store::jsonl_line::sha256_hex(&bytes),
                hash,
                "blob_write_failure_is_not_published: referenced blob hash must match"
            );
        }
    }
    assert_eq!(
        storage_errors, 1,
        "blob_write_failure_is_not_published: one ToolResult reports the storage error"
    );
    assert_eq!(
        server.requests().len(),
        2,
        "blob_write_failure_is_not_published: server got 2 requests"
    );
}
