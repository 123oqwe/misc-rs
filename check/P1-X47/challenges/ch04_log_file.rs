//! P1-X47 挑战 4（when:pr，hidden）：多进程多线程写同一个接缝记录文件。

use std::collections::BTreeSet;
use std::process::{Command, Stdio};

fn marks() {
    agent_runtime::mark!("cc.000");
    agent_runtime::mark!("cc.001");
    agent_runtime::mark!("cc.002");
    agent_runtime::mark!("cc.003");
    agent_runtime::mark!("cc.004");
    agent_runtime::mark!("cc.005");
    agent_runtime::mark!("cc.006");
    agent_runtime::mark!("cc.007");
    agent_runtime::mark!("cc.008");
    agent_runtime::mark!("cc.009");
    agent_runtime::mark!("cc.010");
    agent_runtime::mark!("cc.011");
    agent_runtime::mark!("cc.012");
    agent_runtime::mark!("cc.013");
    agent_runtime::mark!("cc.014");
    agent_runtime::mark!("cc.015");
    agent_runtime::mark!("cc.016");
    agent_runtime::mark!("cc.017");
    agent_runtime::mark!("cc.018");
    agent_runtime::mark!("cc.019");
    agent_runtime::mark!("cc.020");
    agent_runtime::mark!("cc.021");
    agent_runtime::mark!("cc.022");
    agent_runtime::mark!("cc.023");
    agent_runtime::mark!("cc.024");
    agent_runtime::mark!("cc.025");
    agent_runtime::mark!("cc.026");
    agent_runtime::mark!("cc.027");
    agent_runtime::mark!("cc.028");
    agent_runtime::mark!("cc.029");
    agent_runtime::mark!("cc.030");
    agent_runtime::mark!("cc.031");
    agent_runtime::mark!("cc.032");
    agent_runtime::mark!("cc.033");
    agent_runtime::mark!("cc.034");
    agent_runtime::mark!("cc.035");
    agent_runtime::mark!("cc.036");
    agent_runtime::mark!("cc.037");
    agent_runtime::mark!("cc.038");
    agent_runtime::mark!("cc.039");
    agent_runtime::mark!("cc.040");
    agent_runtime::mark!("cc.041");
    agent_runtime::mark!("cc.042");
    agent_runtime::mark!("cc.043");
    agent_runtime::mark!("cc.044");
    agent_runtime::mark!("cc.045");
    agent_runtime::mark!("cc.046");
    agent_runtime::mark!("cc.047");
    agent_runtime::mark!("cc.048");
    agent_runtime::mark!("cc.049");
    agent_runtime::mark!("cc.050");
    agent_runtime::mark!("cc.051");
    agent_runtime::mark!("cc.052");
    agent_runtime::mark!("cc.053");
    agent_runtime::mark!("cc.054");
    agent_runtime::mark!("cc.055");
    agent_runtime::mark!("cc.056");
    agent_runtime::mark!("cc.057");
    agent_runtime::mark!("cc.058");
    agent_runtime::mark!("cc.059");
    agent_runtime::mark!("cc.060");
    agent_runtime::mark!("cc.061");
    agent_runtime::mark!("cc.062");
    agent_runtime::mark!("cc.063");
    agent_runtime::mark!("cc.064");
    agent_runtime::mark!("cc.065");
    agent_runtime::mark!("cc.066");
    agent_runtime::mark!("cc.067");
    agent_runtime::mark!("cc.068");
    agent_runtime::mark!("cc.069");
    agent_runtime::mark!("cc.070");
    agent_runtime::mark!("cc.071");
    agent_runtime::mark!("cc.072");
    agent_runtime::mark!("cc.073");
    agent_runtime::mark!("cc.074");
    agent_runtime::mark!("cc.075");
    agent_runtime::mark!("cc.076");
    agent_runtime::mark!("cc.077");
    agent_runtime::mark!("cc.078");
    agent_runtime::mark!("cc.079");
    agent_runtime::mark!("cc.080");
    agent_runtime::mark!("cc.081");
    agent_runtime::mark!("cc.082");
    agent_runtime::mark!("cc.083");
    agent_runtime::mark!("cc.084");
    agent_runtime::mark!("cc.085");
    agent_runtime::mark!("cc.086");
    agent_runtime::mark!("cc.087");
    agent_runtime::mark!("cc.088");
    agent_runtime::mark!("cc.089");
    agent_runtime::mark!("cc.090");
    agent_runtime::mark!("cc.091");
    agent_runtime::mark!("cc.092");
    agent_runtime::mark!("cc.093");
    agent_runtime::mark!("cc.094");
    agent_runtime::mark!("cc.095");
    agent_runtime::mark!("cc.096");
    agent_runtime::mark!("cc.097");
    agent_runtime::mark!("cc.098");
    agent_runtime::mark!("cc.099");
    agent_runtime::mark!("cc.100");
    agent_runtime::mark!("cc.101");
    agent_runtime::mark!("cc.102");
    agent_runtime::mark!("cc.103");
    agent_runtime::mark!("cc.104");
    agent_runtime::mark!("cc.105");
    agent_runtime::mark!("cc.106");
    agent_runtime::mark!("cc.107");
    agent_runtime::mark!("cc.108");
    agent_runtime::mark!("cc.109");
    agent_runtime::mark!("cc.110");
    agent_runtime::mark!("cc.111");
    agent_runtime::mark!("cc.112");
    agent_runtime::mark!("cc.113");
    agent_runtime::mark!("cc.114");
    agent_runtime::mark!("cc.115");
    agent_runtime::mark!("cc.116");
    agent_runtime::mark!("cc.117");
    agent_runtime::mark!("cc.118");
    agent_runtime::mark!("cc.119");
    agent_runtime::mark!("cc.120");
    agent_runtime::mark!("cc.121");
    agent_runtime::mark!("cc.122");
    agent_runtime::mark!("cc.123");
    agent_runtime::mark!("cc.124");
    agent_runtime::mark!("cc.125");
    agent_runtime::mark!("cc.126");
    agent_runtime::mark!("cc.127");
    agent_runtime::mark!("cc.128");
    agent_runtime::mark!("cc.129");
    agent_runtime::mark!("cc.130");
    agent_runtime::mark!("cc.131");
    agent_runtime::mark!("cc.132");
    agent_runtime::mark!("cc.133");
    agent_runtime::mark!("cc.134");
    agent_runtime::mark!("cc.135");
    agent_runtime::mark!("cc.136");
    agent_runtime::mark!("cc.137");
    agent_runtime::mark!("cc.138");
    agent_runtime::mark!("cc.139");
    agent_runtime::mark!("cc.140");
    agent_runtime::mark!("cc.141");
    agent_runtime::mark!("cc.142");
    agent_runtime::mark!("cc.143");
    agent_runtime::mark!("cc.144");
    agent_runtime::mark!("cc.145");
    agent_runtime::mark!("cc.146");
    agent_runtime::mark!("cc.147");
    agent_runtime::mark!("cc.148");
    agent_runtime::mark!("cc.149");
    agent_runtime::mark!("cc.150");
    agent_runtime::mark!("cc.151");
    agent_runtime::mark!("cc.152");
    agent_runtime::mark!("cc.153");
    agent_runtime::mark!("cc.154");
    agent_runtime::mark!("cc.155");
    agent_runtime::mark!("cc.156");
    agent_runtime::mark!("cc.157");
    agent_runtime::mark!("cc.158");
    agent_runtime::mark!("cc.159");
    agent_runtime::mark!("cc.160");
    agent_runtime::mark!("cc.161");
    agent_runtime::mark!("cc.162");
    agent_runtime::mark!("cc.163");
    agent_runtime::mark!("cc.164");
    agent_runtime::mark!("cc.165");
    agent_runtime::mark!("cc.166");
    agent_runtime::mark!("cc.167");
    agent_runtime::mark!("cc.168");
    agent_runtime::mark!("cc.169");
    agent_runtime::mark!("cc.170");
    agent_runtime::mark!("cc.171");
    agent_runtime::mark!("cc.172");
    agent_runtime::mark!("cc.173");
    agent_runtime::mark!("cc.174");
    agent_runtime::mark!("cc.175");
    agent_runtime::mark!("cc.176");
    agent_runtime::mark!("cc.177");
    agent_runtime::mark!("cc.178");
    agent_runtime::mark!("cc.179");
    agent_runtime::mark!("cc.180");
    agent_runtime::mark!("cc.181");
    agent_runtime::mark!("cc.182");
    agent_runtime::mark!("cc.183");
    agent_runtime::mark!("cc.184");
    agent_runtime::mark!("cc.185");
    agent_runtime::mark!("cc.186");
    agent_runtime::mark!("cc.187");
    agent_runtime::mark!("cc.188");
    agent_runtime::mark!("cc.189");
    agent_runtime::mark!("cc.190");
    agent_runtime::mark!("cc.191");
    agent_runtime::mark!("cc.192");
    agent_runtime::mark!("cc.193");
    agent_runtime::mark!("cc.194");
    agent_runtime::mark!("cc.195");
    agent_runtime::mark!("cc.196");
    agent_runtime::mark!("cc.197");
    agent_runtime::mark!("cc.198");
    agent_runtime::mark!("cc.199");
}

fn temp_dir(tag: &str) -> std::path::PathBuf {
    let dir = std::env::temp_dir().join(format!("oa-check-{tag}-{}", std::process::id()));
    let _ = std::fs::remove_dir_all(&dir);
    std::fs::create_dir_all(&dir).expect("create temp dir");
    dir
}

#[test]
#[ignore]
fn log_child() {
    let mut handles = Vec::new();
    for _ in 0..4 {
        handles.push(std::thread::spawn(|| marks()));
    }
    for handle in handles {
        handle.join().unwrap();
    }
}

#[test]
fn concurrent_writers_keep_lines_whole() {
    let dir = temp_dir("ch04");
    let exe = std::env::current_exe().expect("current_exe");
    let mut children = Vec::new();
    for index in 0..4 {
        let child = Command::new(&exe)
            .args(["--exact", "log_child", "--ignored", "--nocapture"])
            .env("OA_SEAM_LOG", &dir)
            .env("NEXTEST_BINARY_ID", "challenge_log_file")
            .env("NEXTEST_TEST_NAME", format!("child{index}"))
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .spawn()
            .expect("spawn child");
        children.push(child);
    }
    let mut handles = Vec::new();
    for _ in 0..4 {
        handles.push(std::thread::spawn(|| marks()));
    }
    for handle in handles {
        handle.join().unwrap();
    }
    for mut child in children {
        let status = child.wait().expect("wait child");
        assert!(status.success(), "child failed");
    }
    let mut names = BTreeSet::new();
    let mut line_count = 0usize;
    for entry in std::fs::read_dir(&dir).expect("read dir") {
        let path = entry.expect("entry").path();
        if path.extension().and_then(|ext| ext.to_str()) != Some("log") {
            continue;
        }
        let text = std::fs::read_to_string(&path).expect("read log");
        for line in text.lines() {
            line_count += 1;
            let parts: Vec<&str> = line.split_whitespace().collect();
            assert!(
                parts.len() == 4 && parts[0] == "fn" && parts[2] == "real" && parts[3].contains(':'),
                "malformed log line: {line:?}"
            );
            assert!(
                parts[3]
                    .rsplit_once(':')
                    .map(|(_, number)| number.parse::<u32>().is_ok())
                    .unwrap_or(false),
                "missing line number: {line:?}"
            );
            names.insert(parts[1].to_string());
        }
    }
    assert!(line_count >= 200, "expected lines, got {line_count}");
    let expected: BTreeSet<String> = (0..200).map(|i| format!("cc.{i:03}")).collect();
    assert_eq!(names, expected, "each of 200 mark! sites appears once after dedup");
}
