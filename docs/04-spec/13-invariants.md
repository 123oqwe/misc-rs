# 13 红绿灯：每条不变量由哪个测试守着 {#invariants}

结论：
- 下面的总表 {#lights} 每行一条不变量（I1–I14、有测试守着的 R、RT、S、X、SEC 条目和安全相关的 G、D 条目、PRD 五例和门槛 G1 要的几样证据），写明破了它哪个测试变红。
- 一盏灯 = 一个测试文件里的一条用例，或 CI 的一个作业、一条栏杆规则。测试文件写全路径；用例名取自任务卡的 `cases.name`（向量卡写测试函数名和向量文件，内核模拟写检查名）。不是任务卡里的名字不进这张表。
- 门槛 G1 第 2 条要求“总表每一盏灯对应的测试文件都在仓库里”，查法见 {#lights-check}。
- 没有灯的条目和原因在 {#unlit}。
- 不变量的原文在 `docs/02-architecture.md` 第 3 节 3.10（I1–I14）和第 9 节（SEC）；内核的那 14 条怎么测见 `02-kernel-rules.md#invariants`、`#sim`。

## 1 总表 {#lights}

验收那几个文件（`crates/agent-cli/tests/a1_finish_task.rs` 到 `a7_switch_model.rs`、`os_a2_stop_resume.rs`）一个文件一个测试函数，表里在它们后面点的名字是函数里的检查点（断言消息以它开头），不是函数名。

查法的写法：模拟 = `crates/agent-kernel/tests/sim.rs` 的随机模拟；向量 = 冻结的规则向量文件；golden = `golden/v1/` 的日志重放；编译期 = 类型或签名保证；崩溃点 = 运行时在某次落盘失败后重开；验收 = `crates/agent-cli/tests/a*.rs`；CI = `.github/workflows/ci.yml` 的作业；栏杆 = `tools/check_rails.sh` 的规则。

### 1.1 内核 I1–I14 {#lights-kernel}

`sim.rs` 的五个测试函数是 `sim_fixed_seeds`、`i6_golden_placeholders`、`approval_crash_before_commit_is_not_duplicate`、`approval_crash_after_commit_is_rejected`、`sim_seed_407`；出错消息是 `seed <种子> step <步号>: <检查名>: <说明>`，检查名就是下表的编号。

| 编号 | 一句话 | 破了哪个测试变红 | 查法 | phase | 卡 |
|---|---|---|---|---|---|
| I1 | 没有落盘的 `ToolStarted` 就没有执行 | `crates/agent-kernel/tests/sim.rs` · `sim_fixed_seeds`（用例 `I1、I2`）；`crates/agent-kernel/tests/decide_gated.rs` · `gated`（`vectors/t05_gated.json`） | 模拟；向量 | 1 | P1-K14、P1-K05 |
| I2 | 一个调用最多开始一次 | `crates/agent-kernel/tests/sim.rs` · `sim_fixed_seeds`（用例 `I1、I2`）；`crates/agent-runtime/tests/crash_points.rs` · `after_model_done_with_calls`、`after_tool_started_with_blob`；`crates/agent-cli/tests/a3_approval_restart.rs` · `approve_again_does_nothing` | 模拟；崩溃点；验收 | 1 | P1-K14、P1-X02、P1-X06 |
| I3 | 恢复之后，每个已开始没结果的调用恰好一条 `ToolResult{Unknown}`，而且不重跑 | `crates/agent-kernel/tests/sim.rs` · `sim_fixed_seeds`（用例 `I3`）；`crates/agent-kernel/tests/decide_recover.rs` · `recover`（`vectors/t14_recover.json`）；`crates/agent-kernel/tests/prd_cases.rs` · `prd`（PROOF-02）；`crates/agent-runtime/tests/crash_points.rs` · `after_tool_started_with_blob`、`one_tool_done_one_running`、`after_cancel_now`、`after_custom_from_tool`；`crates/agent-cli/tests/a5_kill_mid_batch.rs` · `one_started_one_unknown`、`marker_written_once` | 模拟；向量；崩溃点；验收（真杀进程） | 1 | P1-K14、P1-K09、P1-K13、P1-X02、P1-X08 |
| I4 | 一次批准只生效一次；旧的 `susp_seq` 无效 | `crates/agent-kernel/tests/sim.rs` · `sim_fixed_seeds`（用例 `I4`）；`crates/agent-kernel/tests/decide_approval.rs` · `resume_approval`（`vectors/t06_resume_approval.json`）；`crates/agent-kernel/tests/prd_cases.rs` · `prd`（AUTH-07）；`crates/agent-cli/tests/a3_approval_restart.rs` · `approve_again_does_nothing` | 模拟；向量；验收 | 1 | P1-K14、P1-K06、P1-K13、P1-X06 |
| I5 | 增量折叠的状态 = 从头重放的状态；`decide` 只是（状态、输入、时间）的函数 | `crates/agent-kernel/tests/sim.rs` · `sim_fixed_seeds`（用例 `I5`）；`crates/agent-kernel/tests/golden_log.rs` · 11 个用例（`approval_edited_reject`、`approval_exec`、`budget_raise`、`chat_plain`、`compaction`、`crash_recover`、`end`、`stale_usage`、`stop_graceful_continue`、`stop_now_continue`、`tools_two_waves`，比 `state`） | 模拟；golden；编译期（`decide` 只拿 `&State`） | 1 | P1-K14、P1-X01 |
| I6 | 把内容换成占位符，状态不变；状态里不放出错文字 | `crates/agent-kernel/tests/sim.rs` · `sim_fixed_seeds`（用例 `I6`）、`i6_golden_placeholders` | 模拟；golden；编译期（`State` 没有内容字段，`StopCause` 不带文字） | 1 | P1-K14 |
| I7 | 每次调模型的视图 = 上一次的视图加中间新增的内容（压缩那一次除外）。前缀不变，厂商的缓存和 Claude 的思考块才一直有效；例外的几种情况见 `07-std-providers.md#thinking-prefix` | `crates/agent-kernel/tests/sim.rs` · `sim_fixed_seeds`（用例 `I7、I9、I12`） | 模拟 | 1 | P1-K14 |
| I8 | seq 连续，从 1 起 | `crates/agent-kernel/tests/sim.rs` · `sim_fixed_seeds`（用例 `I8`）；`crates/agent-kernel/tests/golden_log.rs` · 11 个用例（`read_log` 查 seq）；每个 decide 向量的期望事件 | 模拟；golden；向量 | 1 | P1-K14、P1-X01 |
| I9 | 下一次调模型之前，上一条助手消息里的每个调用恰好有一条结果 | `crates/agent-kernel/tests/sim.rs` · `sim_fixed_seeds`（用例 `I7、I9、I12`）；`crates/agent-kernel/tests/view.rs` · `view`（`vectors/view.json`） | 模拟；向量 | 1 | P1-K14、P1-K11 |
| I10 | 落了 `Suspended` 或 `Ended` 之后、`Resumed` 之前，不发新的 `Prepare`、`CallModel`、`Gate`、`Exec` | `crates/agent-kernel/tests/sim.rs` · `sim_fixed_seeds`（用例 `I10`）；`crates/agent-kernel/tests/decide_cancel.rs` · `cancel_graceful`、`cancel_now`、`cancel_end`；`crates/agent-kernel/tests/decide_model.rs` · `model_done`（T3.paused）；`crates/agent-kernel/tests/decide_tool_done.rs` · `tool_done`（T7.stopped） | 模拟；向量 | 1 | P1-K14、P1-K08、P1-K04、P1-K07 |
| I11 | `Compacted.upto` 一定是当时的合法切点 | `crates/agent-kernel/tests/sim.rs` · `sim_fixed_seeds`（用例 `I11`）；`crates/agent-kernel/tests/decide_prepared.rs` · `prepared`（T2.bad_cut） | 模拟；向量 | 1 | P1-K14、P1-K03 |
| I12 | 发给模型的视图不以助手消息结尾，也没有“有调用没结果”的助手消息 | `crates/agent-kernel/tests/sim.rs` · `sim_fixed_seeds`（用例 `I7、I9、I12`）；`crates/agent-kernel/tests/view.rs` · `view` | 模拟；向量 | 1 | P1-K14、P1-K11 |
| I13 | 不卡死：没有死锁；只等在途的回报时，设了步数上限就在有限步内停稳；只设花费上限时，每一步都记到正的花费才保证停稳；两个都没设时，停不停取决于模型 | `crates/agent-kernel/tests/sim.rs` · `sim_fixed_seeds`（用例 `I13`） | 模拟 | 1 | P1-K14 |
| I14 | 会话没 `Ended` 时，每个带用量的回报恰好落一条 `Usage` | `crates/agent-kernel/tests/sim.rs` · `sim_fixed_seeds`（用例 `I14`）；`crates/agent-kernel/tests/table.rs` · `stale_usage`（`vectors/u_stale_usage.json`）；`crates/agent-kernel/tests/golden_log.rs` · `stale_usage` | 模拟；向量；golden | 1 | P1-K14、P1-K13、P1-X01 |

### 1.2 运行时、存储、命令行的规矩 {#lights-runtime}

| 编号 | 一句话 | 破了哪个测试变红 | 查法 | phase | 卡 |
|---|---|---|---|---|---|
| RT7 停稳通知不漏 | 任何被接受的输入置“欠”；欠着且停稳就发一条 `Settled`，后面排着被拒的命令也照发 | `crates/agent-runtime/tests/driver.rs` · `settled_after_rejected_command`、`settled_each_input_and_dup_request` | 运行时测试 | 1 | P1-R09 |
| RT7 停稳通知不多 | 只有被拒的输入时不发 `Settled` | `crates/agent-runtime/tests/driver.rs` · `no_settled_for_rejected_alone` | 运行时测试 | 1 | P1-R09 |
| RT8 订阅流的 `head()`、`settled()` | 补发历史和实时事件分得开；`Lagged`、流结束都不改这两个值 | `crates/agent-runtime/tests/subscribe.rs` · `head_and_settled_some`、`settled_none_kept` | 运行时测试 | 1 | P1-R03 |
| 接受点 | `send`、`resume`、`cancel` 成功时返回接受点；重复的 `request_id` 返回原来的最后一条 | `crates/agent-runtime/tests/driver.rs` · `command_returns_accept_seq` | 运行时测试 | 1 | P1-R09 |
| R15 `start` 接手空会话 | 会话已在、日志是空的，`start` 接着当新会话开；不空才是 `Exists` | `crates/agent-runtime/tests/runtime.rs` · `start_adopts_empty_session` | 运行时测试 | 1 | P1-R10 |
| G5 扩展拿到的只读根和 Env 的那一份相同 | 装配把收到的 `ro_roots` 原样放进每个扩展的 `AssembleCtx.ro_roots`，顺序不变，传空的就是空的。`start`、`open` 传给装配的就是交给 `EnvFactory` 的那一份（`05-runtime-driver.md#assemble` 第 11 步、`#recover` 第 11 步） | `crates/agent-runtime/tests/assemble.rs` · `ro_roots_reach_extensions`；`crates/agent-runtime/tests/runtime.rs` · `ro_roots_reach_assembly` | 运行时测试 | 1 | P1-R08、P1-R10 |
| R21 压缩之后不拿压缩前的用量 | `Prepare` 交给压缩器的 `usage` 是从日志末尾往前找到的第一条 `call` 为 `None` 的 `Usage`；路上先碰到 `Compacted` 就是 `None`。刚压过的会话不会因为压缩前的用量再压一次 | `crates/agent-runtime/tests/exec_prepare.rs` · `usage_before_last_compaction_ignored`、`no_compaction_no_ext` | 运行时测试 | 1 | P1-R07 |
| R13 落盘失败就停 | 任何一次 `append` 失败，会话停，命令回 `Stopped`，之后能重新 `open` | `crates/agent-runtime/tests/driver.rs` · `append_failure_stops`、`stop_while_owed`；`crates/agent-runtime/tests/runtime.rs` · `driver_stop_then_reopen`；`crates/agent-runtime/tests/crash_points.rs` · `before_inbound`；`crates/agent-cli/tests/os_write_failure.rs` · `log_write_failure_is_not_success`、`blob_write_failure_is_not_published` | 运行时测试；崩溃点 | 1 | P1-R09、P1-R10、P1-X02、P1-S61 |
| R13 没拿锁的追加被拒 | JSONL 的 `append` 本进程没拿锁就是 `Locked{id}`，日志一个字节不动 | `crates/agent-std/tests/store_jsonl.rs` · `append_without_lock` | 存储测试 | 1 | P1-S41 |
| RT11 一个会话一个驱动 | 已经打开的会话再 `open` 是 `Locked`；两个句柄抢同一把锁，第二个拿不到 | `crates/agent-runtime/tests/runtime.rs` · `open_while_open_locked`；`crates/agent-std/tests/store_lock.rs` · `locked_same_store`、`locked_two_stores` | 运行时测试；存储测试 | 1 | P1-R10、P1-S43 |
| R1-2 先落盘再动手 | 任何落盘点崩溃，重开后已开始的调用不重跑，没结果的记 `Unknown` | `crates/agent-runtime/tests/crash_points.rs` · 12 个用例（`after_session_started`、`before_inbound`、`after_inbound`、`after_prepared`、`after_model_done_with_calls`、`waiting_for_approval`、`after_tool_started_with_blob`、`one_tool_done_one_running`、`after_last_tool_done`、`after_cancel_now`、`after_custom_from_tool`、`after_model_switch`）；`crates/agent-cli/tests/a5_kill_mid_batch.rs` · `one_started_one_unknown` | 崩溃点；验收 | 1 | P1-X02、P1-X08 |
| 真杀进程 | 进程死了锁放掉；杀在一批中间，续上记 `Unknown` | `crates/agent-std/tests/store_kill.rs` · `process_death_releases_lock`；`crates/agent-cli/tests/a5_kill_mid_batch.rs` · `marker_written_once`；`crates/agent-cli/tests/os_a2_stop_resume.rs` · `sigint_exit_six` | 存储测试；验收 | 1 | P1-S43、P1-X08、P1-X05 |
| S6 新版本的日志 | 日志版本比程序新：读出 `UnsupportedLogVersion`，命令行退出码 1 | `crates/agent-std/tests/store_jsonl.rs` · `newer_log_version`；`crates/agent-cli/tests/exit_codes.rs` · `store_usage_and_locked` | 存储测试；命令行测试 | 1 | P1-S41、P1-C02 |
| 旧日志 | `golden/v1/` 的 11 份日志照旧读得出、折叠出同样的状态、视图、对外状态 | `crates/agent-kernel/tests/golden_log.rs` · 11 个用例（名字同 I5 那一行） | golden | 1 | P1-X01 |
| R12 两档价格 | 提示 token 大于门槛时四项都按 `above` 算；等于门槛不算大于；没有 `above` 只用一档 | `crates/agent-std/tests/provider_usage.rs` · `cost_above_threshold`、`cost_at_threshold`、`cost_no_above` | 模型接入测试 | 1 | P1-S31 |
| `EnvError` 的文字只有一处 | 六句只来自 `Display`；闸门、工具、命令行都用它 | `crates/agent-runtime/tests/exec_gate.rs` · `env_error_text`；`crates/agent-std/tests/tools_write.rs` · `ro_and_outside`；`crates/agent-cli/tests/errors.rs` · `runtime_other_lines` | 运行时、工具、命令行测试 | 1 | P1-R05、P1-S48、P1-C08 |
| R1-15 截断溢出的全文存 Store | 工具输出超限时留头尾，全文成内容块，结果带引用 | `crates/agent-runtime/tests/exec_tool.rs` · `truncate_and_store_full`；`crates/agent-kernel/tests/truncate.rs` · `truncate`（`vectors/truncate.json`） | 运行时测试；向量 | 1 | P1-R06、P1-K12 |
| X26 平台代码只在 `os.rs`、`os_*.rs` | 别的 `.rs` 文件里没有按系统分的 `cfg`、没有 `std::os::` | CI `rails` · 栏杆 `os-only` | 栏杆 | 0 | P0-G01 |
| X3 测试只在 `tests/` 目录 | `crates/*/src/` 里没有按 `test` 分的 `cfg`（`16-ci-and-gates.md#test-conventions` 第 3 条、`#ci-rails` 第 9 条） | CI `rails` · 栏杆 `no-cfg-test` | 栏杆 | 0 | P0-G01 |
| X2 冻结清单 | 冻结的文件任务卡不许改；每个文件恰好归一张卡或冻结条目；冻结的 `.rs` 里没有 `todo!()` | CI `task-branch` · `tools/check_paths.py`；CI `plan` · `python3 -I -B tools/plan.py check`；CI `rails` · 栏杆 `frozen-stubs` | CI 脚本；栏杆 | 0 | P0-G05、P0-G01 |
| R1-14 断网能测 | 全部测试在没有网络的命名空间里照样通过 | CI `offline`（`sudo unshare -n` 里跑 `cargo nextest run --workspace --all-targets --locked --offline --no-tests=fail --profile ci --config-file "$RUNNER_TEMP/nextest-offline.toml"` 与 `cargo test --workspace --doc --locked --offline`） | CI | 1 | P0-G01 |
| R1-1 真模型做完一件任务 | 真模型、4 个工具，A1 的场景做完 | `crates/agent-cli/tests/a1_finish_task.rs` · `exit_zero`、`two_requests`、`one_read_ok`、`ends_idle`；`nightly.yml` 的作业 `a1-live`（仓库变量 `NIGHTLY_LIVE` 是 `true` 才跑） | 验收；每晚 | 1 | P1-X04、P1-X12 |
| 验收 A2 | 中途立刻停，再继续做完 | `crates/agent-cli/tests/a2_stop_resume.rs` · `cancel_now_interrupted`、`continue_exit_zero`、`log_kept`、`one_new_request`；`crates/agent-cli/tests/os_a2_stop_resume.rs` · `sigint_exit_six`、`sigint_then_continue` | 验收 | 1 | P1-X05 |
| 验收 A4 | 几个读并发，写同一个文件不乱 | `crates/agent-cli/tests/a4_parallel_reads_one_file.rs` · `stops_for_approval`、`reads_in_one_wave`、`writes_in_order`、`file_is_second` | 验收 | 1 | P1-X07 |
| 验收 A6 | 本地 MCP 服务直接用；Rust 写的测试扩展能拦、能注入、重开后状态还在 | `crates/agent-cli/tests/a6_mcp_and_extension.rs` · `mcp_call_ok`、`extension_denies_write`、`extension_injects`、`extension_state_survives_reopen` | 验收 | 1 | P1-X09 |
| 验收 A7 | 同一个会话中途换模型 | `crates/agent-cli/tests/a7_switch_model.rs` · `both_exit_zero`、`second_server_sees_history`、`one_log`、`switch_recorded` | 验收 | 1 | P1-X10 |

### 1.3 安全 SEC {#lights-sec}

| 编号 | 一句话 | 破了哪个测试变红 | 查法 | phase | 卡 |
|---|---|---|---|---|---|
| SEC1 | 层分可信和不可信；不可信的层只能加新名字；提示词只从可信层读；可信的配置目录和项目的 `.git` 进只读根，写文件的工具写不了 | `crates/agent-runtime/tests/registry.rs` · `overlay_untrusted_ignored`、`overlay_new_untrusted_inserted`、`overlay_trusted_replaces`；`crates/agent-std/tests/config_layers.rs` · `relative_entry_rejected`；`crates/agent-std/tests/config_load.rs` · `untrusted_project_files_ignored`、`trust_only_from_global`、`skill_trust`；`crates/agent-cli/tests/open.rs` · `ro_roots_trusted_project_dirs`、`ro_roots_untrusted_project_not_listed`、`ro_roots_global_inside_project`、`ro_roots_git_dir` | 运行时测试；配置测试；命令行测试 | 1 | P1-R01、P1-S01、P1-S06、P1-C09 |
| SEC2 | 子进程的环境变量走白名单；密钥只在 Provider 里用；出错信息里抹掉密钥 | `crates/agent-std/tests/env_local.rs` · `env_whitelist`；`crates/agent-std/tests/provider_classify.rs` · `scrub`；`crates/agent-std/tests/provider_anthropic.rs` · `key_echo_scrubbed`、`header_secret_scrubbed`、`header_secret_missing`；`crates/agent-std/tests/provider_openai_compat.rs` · `key_echo_scrubbed`、`header_secret_scrubbed`、`header_secret_missing`；`crates/agent-runtime/tests/links.rs` · `env_secrets` | Env、模型接入、运行时测试 | 1 | P1-S46、P1-S21、P1-S25、P1-S27、P1-R11、P1-S56 |
| SEC3 | `Custom.owner` 由运行时填 | `crates/agent-runtime/tests/links.rs` · `emit_owner_is_extension`；`crates/agent-cli/tests/a6_mcp_and_extension.rs` · `extension_state_survives_reopen` | 运行时测试；验收 | 1 | P1-R11、P1-X09 |
| SEC4 | 闸门取最严；钩子出错、超时算拒绝；钩子 3 只能删 | `crates/agent-runtime/tests/exec_gate.rs` · `strictest_wins`、`deny_stops_chain`、`hook_error_and_timeout`；`crates/agent-runtime/tests/exec_tool.rs` · `before_persist_fail_and_redact`；`crates/agent-runtime/tests/prd_safe03.rs` · `inbound_redacted`、`tool_result_redacted`、`injected_redacted`、`no_secret_in_log_or_requests`、`withheld_when_hook_fails`、`unknown_and_panic_text_is_redacted` | 运行时测试 | 1 | P1-R05、P1-R06、P1-X03 |
| SEC5 | 批准绑内容：凭证是 `susp_seq`，用过失效，执行前再过闸门；对话里说“可以”不算批准 | `crates/agent-kernel/tests/decide_approval.rs` · `resume_approval`；`crates/agent-kernel/tests/prd_cases.rs` · `prd`（AUTH-07、9.4）；`crates/agent-cli/tests/interactive.rs` · `chat_is_not_approval`；`crates/agent-cli/tests/a3_approval_restart.rs` · `approve_runs_original_once`、`approve_again_does_nothing` | 向量；命令行测试；验收 | 1 | P1-K06、P1-K13、P1-C07、P1-X06 |
| SEC6 | 判断不了的调用按 `External`，默认要问；MCP 工具一律 `External` + `Exclusive`、不带路径 | `crates/agent-std/tests/mcp_tool.rs` · `inspect`；`crates/agent-std/tests/ext_permissions.rs` · `mcp_prefix`；`crates/agent-cli/tests/a6_mcp_and_extension.rs` · `mcp_call_ok` | 扩展测试；验收 | 1 | P1-S15、P1-S07、P1-X09 |
| SEC7 | 工具清单和系统提示词在一次装配内固定 | `crates/agent-runtime/tests/assemble.rs` · `table_tools_and_prompt` | 运行时测试 | 1 | P1-R08 |
| SEC8 | 默认不外发；CI 里断网跑测试；每晚调真模型的作业默认不跑 | CI `offline`；`crates/agent-cli/tests/nightly_workflow.rs` · `live_jobs_gated`、`explore_needs_no_secret` | CI；文本断言 | 1 | P0-G01、P1-X12 |
| SEC9 | 外面来的内容带 `origin`：模型看得到来源；扩展从钩子 4 收到每条事件（含带 `origin` 的 `Inbound`），可以据此在钩子 2 收紧 | `crates/agent-std/tests/provider_shape.rs` · `origin_prefix`；`crates/agent-runtime/tests/exec_prepare.rs` · `inject_origin_and_order`；`crates/agent-runtime/tests/driver.rs` · `publish_then_hook4_then_effects` | 模型接入、运行时测试 | 1 | P1-S28、P1-R07、P1-R09 |
| SEC10 | 供应链：依赖白名单、cargo-deny、锁文件、钉死工具链；TLS 用 rustls | CI `deny`（`deny.toml` 的 `[bans] deny` 禁 `openssl`、`openssl-sys`、`native-tls`）；CI `rails` · 栏杆 `kernel-deps` | CI；栏杆 | 0 | P0-G01 |
| SEC12 | 资源有上限：子进程输出只留头尾、内容块单块和总量有上限、读文件有上限 | `crates/agent-std/tests/env_local.rs` · `capture_limits`；`crates/agent-std/tests/tools_bash.rs` · `capture_marker`；`crates/agent-std/tests/store_blobs.rs` · `too_large`、`quota`；`crates/agent-runtime/tests/exec_tool.rs` · `blob_quota`；`crates/agent-std/tests/tools_read.rs` · `too_large` | Env、存储、工具、运行时测试 | 1 | P1-S46、P1-S50、P1-S42、P1-R06、P1-S47 |
| R14 | `Env` 不降级：根目录或 shell 有问题，本地 Env 就建不起来；只读根不存在或是文件也照收（写它下面或它本身报 `ReadOnly`；别的路径检查错误（`os::root_problem`）仍让本地 Env 建不起来）；`resolve` 出根报错，只读根只许读（写的时候和只读根逐段比不分大小写，读的时候严格比），只读根在根目录里面时只读根优先；闸门把每个路径换成 `resolve` 之后的规范路径，报错的调用是 `Invalid` | `crates/agent-std/tests/env_local_path.rs` · `table_outside_rows`、`table_ro_rows`、`ro_root_inside_root`、`new_missing_root`、`new_root_is_file`、`missing_ro_root_refuses_write`、`file_ro_root_refuses_write`、`ro_root_write_check_ignores_case`、`ro_root_read_check_keeps_case`、`new_configured_shell_missing`；`crates/agent-runtime/tests/exec_gate.rs` · `allow_no_ext_canonical_path`、`resolve_errors` | 存储和 Env 测试；运行时测试 | 1 | P1-S44、P1-R05 |
| G7 | 权限档的路径比对：NFC 归一、不分大小写；`*` 不跨目录；每个路径单独匹配取最严；没有路径的调用只匹配不带 `paths` 的规则；路径先规范再比。Windows 上只收三种路径写法 | `crates/agent-std/tests/ext_permissions.rs` · `case_and_nfc`、`star_not_cross_dir`、`two_paths_strictest`、`pathless_bash`、`path_normalized`、`hook_native_path_under_temp_root`；`crates/agent-std/tests/os_env_local_path.rs` · `os_windows_rows` | 扩展测试；Env 测试（Windows） | 1 | P1-S07、P1-S44 |
| G12 | `SessionId` 只收 `[a-z0-9][a-z0-9_-]{0,63}`，而且不是 Windows 的保留设备名（三个系统都查） | `crates/agent-cli/tests/args.rs` · `empty_prompt_and_bad_id`；`crates/agent-runtime/tests/runtime.rs` · `bad_id`；`crates/agent-std/tests/store_lock.rs` · `lock_missing_and_bad_id`；`crates/agent-runtime/tests/links.rs` · `random_ids` | 命令行测试；运行时测试；存储测试 | 1 | P1-C01、P1-R10、P1-S43、P1-R11 |
| D1 | 内容块按会话放；read 只认本会话日志里引用过的 `blob:<hash>` | `crates/agent-std/tests/tools_read.rs` · `blob_path`；`crates/agent-std/tests/store_blobs.rs` · `per_session` | 工具测试；存储测试 | 1 | P1-S47、P1-S42 |
| G13 | MCP 工具一律 `External` + `Exclusive`、不带路径；客户端不声明 roots、sampling、elicitation；服务器发来的请求一律答 method-not-found | `crates/agent-std/tests/mcp_tool.rs` · `inspect`；`crates/agent-std/tests/mcp_handshake.rs` · `legacy_fallback_on_any_error`；`crates/agent-std/tests/mcp_frame.rs` · `server_request_and_notification` | 扩展测试 | 1 | P1-S15、P1-S14、P1-S13 |
| G15 | 批准提示显示工具名和完整的有效参数，不只是 `summary` | `crates/agent-cli/tests/print.rs` · `approval_prompt_text`；`crates/agent-cli/tests/run_oneshot.rs` · `approval_prompt_and_wrong_seq` | 命令行测试 | 1 | P1-C03、P1-C06 |
| G16 | 全局目录和会话目录在 Unix 上新建时权限是 0700，已有的不改；已有的、别的用户能进的要报出来 | `crates/agent-std/tests/os_store_jsonl.rs` · `os_private_dir`；`crates/agent-runtime/tests/os_selfcheck.rs` · `os 自测`（里面的 `create_private_dir_gives_every_new_directory_mode_0700`、`create_private_dir_leaves_an_existing_directory_alone`、`dir_private_problem_reports_group_or_other_permission_bits_on_unix_only`）；`crates/agent-cli/tests/os_doctor_private.rs` · `doctor_warns_on_open_home_and_sessions_dirs` | 存储测试（只在 Unix 上）；os 自测；命令行测试（只在 Unix 上） | 0、1 | P0-G03、P1-S41 |

### 1.4 PRD 五例 {#lights-prd}

| 例 | 一句话 | 破了哪个测试变红 | 查法 | phase | 卡 |
|---|---|---|---|---|---|
| PROOF-02 | 有 `Running` 的调用时恢复，记 `Unknown` 加 `Crashed`，续跑不重发那次 `Exec` | `crates/agent-kernel/tests/prd_cases.rs` · `prd`（`vectors/prd.json` 里以 `PROOF-02` 开头的向量） | 向量 | 1 | P1-K13 |
| AUTH-07 | 用旧的 seq 批准是 `StaleApproval` | `crates/agent-kernel/tests/prd_cases.rs` · `prd`（以 `AUTH-07` 开头的向量） | 向量 | 1 | P1-K13 |
| TASK-08 | 停着时来的消息只落 `Inbound`，不发任何事 | `crates/agent-kernel/tests/prd_cases.rs` · `prd`（以 `TASK-08` 开头的向量） | 向量 | 1 | P1-K13 |
| 9.4 | 等批准时说“可以”只落 `Inbound`，仍在等批准 | `crates/agent-kernel/tests/prd_cases.rs` · `prd`（以 `9.4` 开头的向量） | 向量 | 1 | P1-K13 |
| SAFE-03 | 秘密不进日志：钩子 3 在落盘前遮盖 | `crates/agent-runtime/tests/prd_safe03.rs` · `inbound_redacted`、`tool_result_redacted`、`injected_redacted`、`no_secret_in_log_or_requests`、`withheld_when_hook_fails`、`unknown_and_panic_text_is_redacted` | 运行时测试 | 1 | P1-X03 |

## 2 查灯在不在 {#lights-check}

门槛 G1 第 2 条：总表里每个测试文件都在仓库里。在仓库根目录跑，没有输出算过：

```sh
grep -o 'crates/[a-z-]*/tests/[a-z0-9_]*\.rs' docs/04-spec/13-invariants.md | sort -u | while read -r f; do
  test -f "$f" || echo "missing $f"
done
```

- 文件在由 CI 查；`cargo nextest` 只运行实际存在的测试，不核对本表列出的用例名——用例名对不对靠卡的测试照卡写和评审保证，CI 不校验名字。
- CI 作业和栏杆规则那几盏灯看 `.github/workflows/ci.yml` 的作业名和 `tools/check_rails.sh` 的规则名（`16-ci-and-gates.md#ci`、`#ci-rails`）。

## 3 没有灯的 {#unlit}

| 条目 | 为什么没有灯 | 以后怎么补 |
|---|---|---|
| SEC8 里“没有遥测、没有自动更新、只连配置里写的地址” | 是“没有做某件事”，测试证明不了；断网测试只证明测试不依赖网络 | 评审时看依赖清单和 `reqwest` 的用法；没有自动的灯 |
| SEC11 子会话的闸门、无人值守、深度、用量和预算 | Phase 2 的事（`14-phase2.md`），Phase 1 没有子会话 | Phase 2 的卡亮灯（P2-X02 和 `agents` 扩展的卡） |
| R1-16 | 已撤回（`docs/02-architecture.md` 第 19 节），没有要守的东西 | 无 |
| 门槛 G1 第 5 条：对 pi 的成绩表 | 每晚的作业只有仓库变量 `NIGHTLY_LIVE` 是 `true` 才跑，默认不跑（要花模型的钱） | owner 批准后打开；P1-X13 收门时看成绩表 |
