# OpenAgent

Rust 写的可持久 agent harness：一份结构只追加的事件日志是唯一真相，内核只做决定，运行时只管执行。命令叫 `openagent`（cargo 的包名是 `agent-cli`），macOS、Linux、Windows 都支持。交互模式、`-p` 单次运行、`sessions`、`list`、`doctor` 都能用；`--resume`、`--continue`、`--approve`、`--reject`、`--end`、`--max-steps`、`--max-cost`、`--model`、`--profile` 这些参数见 `openagent --help`。

## 怎么装
仓库公开时一条命令装好，私有时（现在）两条命令：先下载发布包，再从下载的目录装；命令原文只在 [install/README.md](install/README.md)。

## 安全边界
- 没有沙箱。批准一条 `bash`，它就有你的全部用户权限，也能上网。
- 在别人的项目里，看着无害的命令也可能执行对方的代码，例如 `npm test`、`make`。压缩包带来的仓库里，`git status` 也算。
- 不要在主目录里直接运行。`read` 默认不用批准，主目录里的文件（包括 `~/.ssh`）都能读到，读到的内容会发给模型厂商。
- 项目里的 `AGENTS.md` 和 skill 说明会进提示词，可能诱导模型。批准之前看清楚要执行什么。
- 只把自己信得过的项目列进 `[trust] projects`。列进去以后，项目里的配置能启动程序，也能改权限档。
- 默认没有步数和花费上限。长任务自己加 `--max-steps`、`--max-cost`。

## 目录
| 目录 | 是什么 |
|---|---|
| `crates/agent-kernel` | 内核：只做决定的纯函数，`#![no_std]` |
| `crates/agent-runtime` | 运行时：六个接口、驱动循环、订阅、平台代码 `os.rs`、测试件 |
| `crates/agent-std` | 默认实现：模型接入、jsonl 存储、本地环境、四个工具、扩展、配置和提示词文件 |
| `crates/agent-cli` | 命令行 `openagent` |
| `model/` | 内核的参考模型（Python），生成向量、golden 日志和两张表 |
| `docs/` | 方向、假设、架构、技术 PRD、ADR、spec、任务卡、执行手册 |
| `tools/` | 检查脚本、出卡和跑道脚本、打包脚本 |
| `install/`、`.github/workflows/` | 安装脚本；CI（`ci.yml`）和发布（`release.yml`） |

## 从哪读起
1. `docs/00-direction.md`：方向、架构一览和 phase 划分。
2. `docs/04-spec/00-readme.md`：spec 怎么读、文件清单、权威顺序。
3. `docs/05-runbook.md`：一张任务卡怎么从开工做到合并。写代码的 agent 先读 `AGENTS.md`。
4. `docs/02-architecture.md`（架构总览）、`docs/00-assumptions.md`（没核实的事）、`THIRD_PARTY.md`（依赖和借用的做法）。

## 编译和测试
工具链由 `rust-toolchain.toml` 钉死，第一次在仓库里跑 cargo 时 rustup 会联网装它。第一行编程序（发布作业 `release.yml` 用的是同一条加 `--release --target`），其余五行和 CI 的作业逐字一致（`docs/04-spec/16-ci-and-gates.md#ci`）：
```sh
cargo build --locked -p agent-cli    # 编出 target/debug/openagent
cargo nextest run --workspace --all-targets --locked --no-tests=fail
cargo test --workspace --doc --locked
cargo fmt --all -- --check
cargo clippy --workspace --all-targets --locked -- -D warnings
sh tools/check_rails.sh
```
跑一个测试文件：`cargo test -p <包> --test <文件名不带 .rs>`；`-p agent-runtime`、`-p agent-std` 要加 `--features testkit`。合并的证据只认 CI。
