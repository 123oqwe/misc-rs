# 第三方依赖和借用的做法

## 1 代码的来历

- 没有搬任何 rust-pi 的代码，全部文件照 spec 从零写。以后要搬（只在 Phase 1 第 5 步，属可选，见 `docs/02-architecture.md` 第 1 节 R0-4、第 16 节第 5 步），搬了哪些文件、从哪个仓库的哪个提交搬的，记在这里。
- 也没有从别的项目拷代码。下面第 3 节“借用的做法”借的是行为和约定，代码是照 spec 自己写的。

## 2 直接依赖

取自根 `Cargo.toml` 的 `[workspace.dependencies]`，版本全部用 `=` 钉死；间接依赖的版本在 `Cargo.lock`。许可证不凭记忆填：由 `cargo deny` 在 CI 上核对（配置 `deny.toml`，CI 的 `deny` 作业）。

| 名字 | 版本 | 谁用 | 做什么 | 许可证 |
|---|---|---|---|---|
| `async-trait` | 0.1.92 | agent-runtime、agent-std | 六个接口写成能当 trait 对象的异步 trait | 由 `cargo deny` 在 CI 上核对 |
| `tokio` | 1.54.1 | agent-runtime、agent-std、agent-cli | 异步运行时、信箱和广播、计时、子进程、信号 | 由 `cargo deny` 在 CI 上核对 |
| `serde` | 1.0.230（开 `derive`） | agent-kernel、agent-runtime、agent-std | 序列化 | 由 `cargo deny` 在 CI 上核对 |
| `serde_json` | 1.0.157（默认特性，不开 `preserve_order`） | 四个包 | JSON：日志、`--json`、模型协议 | 由 `cargo deny` 在 CI 上核对 |
| `toml` | 1.2.3 | agent-std | 配置文件 | 由 `cargo deny` 在 CI 上核对 |
| `clap` | 4.6.10（开 `derive`） | agent-cli | 命令行参数 | 由 `cargo deny` 在 CI 上核对 |
| `reqwest` | 0.13.5（关默认特性，开 `rustls`、`stream`、`json`、`socks`） | agent-std | 调模型的 HTTP 客户端 | 由 `cargo deny` 在 CI 上核对 |
| `process-wrap` | 11.1.0（关默认特性，开 `tokio1`、`process-group`、`job-object`、`kill-on-drop`） | agent-std | 起子进程、整组杀掉（Unix 进程组，Windows 作业对象） | 由 `cargo deny` 在 CI 上核对 |
| `sha2` | 0.11.3 | agent-std | 内容块的 sha256 | 由 `cargo deny` 在 CI 上核对 |
| `globset` | 0.4.22 | agent-std | 权限档 `paths` 的通配 | 由 `cargo deny` 在 CI 上核对 |
| `regex` | 1.13.2 | agent-std | `compat.overflow_pattern` 的正则 | 由 `cargo deny` 在 CI 上核对 |
| `unicode-normalization` | 0.1.26 | agent-std | 路径比对前的 NFC 归一 | 由 `cargo deny` 在 CI 上核对 |
| `dunce` | 1.0.5 | agent-runtime | 规范路径（Windows 上能写成普通路径的不带 `\\?\` 前缀） | 由 `cargo deny` 在 CI 上核对 |

- 内核 `agent-kernel` 的依赖传递闭包逐行列在 `crates/agent-kernel/deps.allow`，CI 的 `rails` 作业逐行比对。
- 不是程序的依赖、只在 CI 上用的：`cargo-nextest`、`cargo-deny` 的版本和各个 GitHub Action 的提交钉在 `.github/workflows/` 下的文件里。
- 仓库里的 Python 脚本（`model/`、`tools/`、`crates/agent-cli/tests/fixtures/mcp_echo.py`）只用 Python 3 的标准库；`tools/usegraph.py` 用到 `tomllib`，要 Python 3.11 以上。

## 3 借用的做法

| 做法 | 出处 | 在哪 |
|---|---|---|
| read、write、edit、bash 四个工具的行为（read 的偏移和行数、读图片；edit 保留换行符和 BOM；bash 的超时和输出流）照 pi | pi 的工具 | `docs/02-architecture.md` 第 6 节 STD4；`docs/04-spec/09-std-tools.md` |
| Windows 上找 Git for Windows 的 `bin\bash.exe` 当 shell，三个系统的 bash 工具只有一套说明 | Claude Code、pi 在 Windows 上同样找 Git Bash | 第 6 节 STD2；第 16 节 P0-6“已经核实” |
| Windows 上子进程环境变量的白名单：取 Codex 核心集合的超集 | Codex | 第 6 节 STD2 的 G11；ADR-0016 |
| 说明文件：每处按 `AGENTS.override.md`、`AGENTS.md`、`CLAUDE.md` 取第一个，总量上限 32 KiB。查找范围是自己定的：只读全局目录和会话根目录两处，不沿目录往上找 | `AGENTS.md` 的通行约定；32 KiB 的总量上限和 Codex 相同（Codex 是从仓库根到当前目录逐层拼，这里没有照搬） | 第 6 节 STD5；ADR-0012 |
| skills 的目录和 `SKILL.md` 的格式。不同的一点：不可信的项目层和全局重名时盖不掉全局的 | agentskills.io | 第 6 节 STD5；`docs/04-spec/10-std-extensions.md#skills` |
| MCP：本地 stdio 的标准工具；先发 `server/discover`（2026-07-28 版），对方回的不是新规范定义的错误或探测超时就退回 `initialize`（2025-11-25 版） | MCP 官方规范和它的兼容性条款 | 第 8 节 D4；ADR-0014 |
| 两种模型协议的请求、流和出错格式 | Anthropic Messages API、OpenAI Chat Completions、DeepSeek 的官方文档（每条事实带出处） | `docs/04-spec/07-std-providers.md` |
| SSE 样板（`crates/agent-std/tests/data/sse/doc_*`）照官方文档手写，不是真机录制 | Anthropic、OpenAI、DeepSeek 的官方文档 | ADR-0020；`docs/04-spec/07-std-providers.md` |

## 4 手写、没有引库的

| 手写的 | 在哪 | 为什么不引库 |
|---|---|---|
| SSE 解析，带单条事件大小上限 | `crates/agent-std/src/provider/sse.rs` | ADR-0013、ADR-0022：`eventsource-stream` 2022 年后没发版、源码里没有单条事件上限；`reqwest-eventsource` 会带进第二份 reqwest |
| MCP 客户端（stdio、只做工具） | `crates/agent-std/src/ext/mcp/` | ADR-0014、ADR-0022：`rmcp` 版本变得快、非可选依赖多、自己起子进程不走 `Env`。Phase 3 接远程 MCP 时再引 |
| base64（标准字母表、带 `=` 补齐，RFC 4648 第 4 节，用第 10 节的测试向量验） | `crates/agent-std/src/provider/shape.rs` | ADR-0022：只为一个二十来行的编码函数不多钉一个直接依赖（`base64` 包现在只是间接依赖）；`docs/04-spec/07-std-providers.md#images` |
| 图片文件头的解析：认 PNG、JPEG、GIF、WebP 的类型和宽高，只读文件头，不解码像素 | `crates/agent-std/src/provider/image.rs` | ADR-0022：只要类型和宽高，读文件头就够，不引图片库；`docs/04-spec/07-std-providers.md#image-size` |
| `SKILL.md` 开头字段的解析（只认一个子集） | `crates/agent-std/src/config/skills.rs` | ADR-0022：不加 YAML 库 |
| 测试件内存 Store 里的 SHA-256 | `crates/agent-runtime/src/testkit/mem_store.rs` | 运行时包的依赖里没有 `sha2`（`sha2` 只给 agent-std） |
