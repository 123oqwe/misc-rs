# 07 以后再做：这一轮不做的测试和改进

来源：issue #212 正文、四条“不做”表、“其余契约测试的最小清单”、“和上一版比挪走的”、“12-21 验收时又看到的”，以及评论 #224、#287、#300、#307/#309、#310/#311。2026-12-31 按当前 1.5 卡片和已合 PR 逐条归档；卡片号均到 `docs/tasks/p15-*.json` 核过，PR 号均到 `git log` 核过。

归类四种：已排进 1.5（写卡号）；已做（写 PR 号）；以后再看（写什么时候再看）；不做（写理由）。

## 1 #212 正文：以后再做

| 编号 | 条目 | 归到 | 依据 |
|---|---|---|---|
| 1 | 压缩质量评分（压缩前后 agent 答得对不对） | 已排进 1.5 | P15-D08（阶段 2B；`after_compact` 30 题，`summary_only_is_compared_with_full_history`、`five_things_are_asked_apart`，真模型走 P15-D05） |
| 2 | 和 pi 比性能（同一台机器、同样的任务） | 已排进 1.5 | P15-D15（阶段 5 可选，不挡发布门；`seven_targets_come_from_task_rows` 含 P95，和 OpenClaw/pi 同模型同预算同交付比；Lobster、Workboard 等） |
| 3 | 其余契约测试（Provider、Tool、Extension、Compactor） | 已排进 1.5 | P15-D25（阶段 1；四套套件，`what` 写明“查什么照 #212 列好的清单”，`provider_event_after_the_end_fails` 等 12 个用例；另有 P15-D26 执行器契约） |
| 4 | 128 个会话那一档 | 以后再看 | 等 32 个会话那档先跑稳（#193 之后）；1.5 无对应卡（P15-D32 是 2200 会话的年数据目录，不是同开 128 会话压测） |
| 5 | Criterion 基准 | 以后再看 | 比例检查不够用时；现 P15-D31 用 `tools/perf_diff.py` 比例线，不加 Criterion 依赖 |
| 6a | proptest（原“proptest、Loom、Miri”拆开） | 已排进 1.5 | P15-F23（阶段 2B；G01/G03/G06 加 `proptest = "=1.12.0"`，F23 用 proptest 缩随机图失败样本）；P15-D02 另用 cargo-mutants |
| 6b | Loom、Miri（原“proptest、Loom、Miri”拆开） | 以后再看 | 出现按 Barrier 写明先后的测试抓不到的并发问题时；#216 已做 PR #265/#266，1.5 无 Loom/Miri 卡 |
| 7 | 加锁和恢复只读日志尾部、read(from) | 以后再看 | 有人报长会话打开慢时；1.5 无对应卡（P15-D32 只量一年数据目录整体性能） |
| 8 | CI 查红提交是不是真红 | 以后再看 | 有卡 PR 贴不出红的那次运行时；`lane.sh` 第 3 步、普通卡 #194、主干卡 #192 的现有机制保留 |
| 9 | 评测加压缩类的题 | 已排进 1.5 | P15-D08（阶段 2B；`after_compact` 30 题、`go_on` 10 对，压缩三次后对照完整历史；#232 第二套评测已做 PR #316/#317） |
| 10 | 一个会话坏了，list 整个失败 | 已排进 1.5 | P15-B53（阶段 1，`list_with_1000_sessions_uses_cache` 坏日志单独一行）+ P15-B19（`session_list_prints_title_state_cost_source` 显示 `cannot be read`）+ P15-B18（`list_shows_bad_separately`） |
| 11a | provider 没给用量时花费按 0 算：文档写明限制（评论 C1 #224） | 已做 | PR #281 写进 `docs/04-spec/07-std-providers.md` 的 {#usage} 第 8 条；行 11 其余实现见 11b |
| 11b | provider 没给用量时花费按 0 算：用量改可空、动内核类型 | 以后再看 | 有 provider 常不给用量时；1.5 无对应卡；P15-D26 只守住执行器 `unknown_cost_is_not_zero`，P15-M18 守 `usage::basis` 的 Unknown 不当免费 |
| 12 | 发版包在每个目标上真跑一次工具调用 | 已排进 1.5 | P15-D21（阶段 4；`release_smoke.py`，`release.yml` 五目标升级/回退+例子，`ci.yml` 的 `four_examples_same_file`、`clean_machine_to_first_job_in_five_minutes`） |
| 13 | 每个 PR 只对改动的代码跑变异测试（cargo mutants --in-diff） | 已做 | PR #361（P1-X45 新增 `mutants` PR 作业，`break.py` 定向补丁/关键卡全量差异变异）；后续夜间分段已排 P15-D02 |
| 14a | 夜间跑更多随机种子、长会话和多会话压测：更多随机种子/夜间故障 | 已排进 1.5 | P15-D03（阶段 1；`same_night_same_seed`、`failing_seed_is_printed`、`ten_faults_picked_from_ten_kinds`、`toxi_cuts_midstream`）+ P15-E26（阶段 4；每夜 20 分钟长跑） |
| 14b | 夜间跑更多随机种子、长会话和多会话压测：长会话和多会话压测 | 以后再看 | full 档发现过一次问题时；1.5 无专门卡（P15-E26 是隔离长跑，P15-D03 是随机图/乱序/故障） |
| 15 | read 工具读大文件只要一行也整个切行（crates/agent-std/src/tools/read.rs:129） | 以后再看 | 先在 full 档量 100 MB 文件的耗时和内存，量出来明显时；1.5 无卡（P15-T30 只管 read 日志范围与重复读） |
| 16 | crates/agent-cli/src/feed.rs 第 61、63 行的两个 BTreeMap 只增不减 | 以后再看 | Phase 3 常驻 agent 之前 |
| 17 | testkit 的 FixtureExt 什么都记 | 已做 | PR #252（#193 的 P1-X14 第二部分；`crates/agent-runtime/tests/perf.rs` 已用 `NoopExt`；FixtureExt 是测试件、生产不用，保持） |

## 2 #212 正文：不做

| 编号 | 条目 | 归到 | 依据 |
|---|---|---|---|
| 18 | 测试数量检查（少于某个数就红） | 不做 | 数量说明不了质量；删关键测试加无关测试也能凑数。#194 改成按名单查关键测试真的跑了 |
| 19 | 内核的嵌入式（no_std）改造 | 不做 | 产品不跑在嵌入式上；no_std 是内核不碰 IO 的栏杆（ADR-0003），rails 在查 |
| 20 | 真的把磁盘写满的测试 | 已排进 1.5 | 原不做理由：CI 造不出、代价大，写失败先用 `ulimit -f`（#221 已做 PR #293）。1.5 的 P15-X31（阶段 1）用真的写满盘 `really_full_disk_waits_then_finishes` 兜这一条 |
| 21 | 全仓库固定的覆盖率门槛（95%、100%） | 不做 | 逼出凑数的测试；#205 只用覆盖率找没人测的代码（#287/#300/#307/#309/#310/#311 的盲区测试见 PR #305/#308/#313/#314/#315） |

## 3 #212 正文：和上一版比挪走的

| 编号 | 条目 | 归到 | 依据 |
|---|---|---|---|
| 22 | 新的 lane_sim 场景（原在“不做”） | 已做 | PR #257（#214，P1-X18；跑道自测补假 gh、补合并等待场景并进 CI `plan`） |
| 23 | proptest（从“不做”挪到“以后再做”） | 已排进 1.5 | 同 6a：P15-F23 用 proptest（P15-G01/G03/G06 加依赖）；Loom/Miri 仍以后再看 |
| 24 | 评测加续跑类的题（由 #232 做） | 已做 | PR #316/#317（#232 第二套评测 12 道题；续跑/多轮题）；另 P15-D08 已排 `go_on` 10 对 |

## 4 其余契约测试的最小清单

| 编号 | 条目 | 归到 | 依据 |
|---|---|---|---|
| C-1 | Provider：正常回复；流式回复；工具调用；参数解析失败；取消和超时；返回用量；流中途断开；正常结束后不再产生事件 | 已排进 1.5 | P15-D25（阶段 1；`run_provider_suite`，`Play` 覆盖 Text/ToolCall/BadArgs/NoUsage/CutAtThird/Hang；`provider_event_after_the_end_fails`、`provider_cut_midway_is_an_error`、`defaults_pass_all_four`） |
| C-2 | Tool：参数合法性；inspect() 和实际执行一致；取消；错误映射；大结果；权限拒绝时没有副作用 | 已排进 1.5 | P15-D25（`tool_whose_inspect_lies_fails`、`a_tool_that_refuses_the_good_call_fails`、`denied_tool_leaves_no_trace`、`tool_that_ignores_cancel_fails`；case 清单见卡 `what` 照 #212） |
| C-3 | Extension：多个扩展的执行顺序；一个扩展报错后的处理；多个权限决定取最严的；脱敏的结果不被后面的扩展恢复；重开后恢复自己的状态 | 已排进 1.5 | P15-D25（`strictest_decision_wins`、`later_extension_cannot_unmask`、`extension_state_survives_reopen`） |
| C-4 | Compactor：没超预算时不压缩；压缩后的总长在上限以内；压缩失败时会话照常可用；取消 | 已排进 1.5 | P15-D25（`compactor_failure_keeps_the_session`、`defaults_pass_all_four`；`run_compactor_suite`） |

## 5 12-21 验收时又看到的

| 编号 | 条目 | 归到 | 依据 |
|---|---|---|---|
| 25a | 12-21 验收：每来一个输入，每个派发出去的 effect 都深拷贝一次 | 已做 | PR #275（P1-R13；日志改 Arc，派发只克隆 Arc，`copies_per_wave <= 1`） |
| 25b | 12-21 验收：每来一个输入，State 整份克隆至少 4 次 | 以后再看 | 等有实测数据再动；PR #275 只消掉每 effect 的日志深拷贝，State 多次克隆仍在（1.5 无卡） |
| 26 | 12-21 验收：request_ids 和 cuts 只增不减 | 以后再看 | 等有实测数据再动；1.5 无卡 |
| 27 | 12-21 验收：重新打开会话以后日志在内存里有两份 | 以后再看 | 等有实测数据再动；1.5 无卡 |
| 28 | 12-21 验收：取一个内容块要把整份日志重读一遍 | 以后再看 | 等有实测数据再动；1.5 无卡 |
| 29 | 12-21 验收：每次调模型都把历史里的全部图片重新读进内存 | 已做 | PR #295（P1-R20；一次调模型只读一遍日志，只编码要发的图） |
| 30 | 12-21 验收：openai_compat 和 anthropic 约 250 行重复 | 以后再看 | 等有实测数据再动；1.5 的 P15-M06/P15-M07 各自补齐，不做合并 |
| 31 | 12-21 验收：start_inner、open_inner 太长，四个钩子调用代码几乎一样，测试里 52 份 TempDir | 以后再看 | 等有实测数据再动；1.5 无对应重构卡 |

## 6 评论里不补测试的行

| 编号 | 条目 | 归到 | 依据 |
|---|---|---|---|
| C1 | 评论 C1：来自 #224，provider 没给用量当 0 已按 issue 写进 `07-std-providers.md` 的 {#usage} 第 8 条（PR #281） | 已做 | PR #281；实现改动见主表 11b（以后再看） |
| C2-01 | 0. 明确不补的编译期测试件：`crates/agent-runtime/src/assert_send.rs` 0/34：编译期 `Send`/`Sync` 断言函数，运行时不被调用，也不该为了“覆盖”而制造调用。保留即可，不补测试，写入 #212 说明。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-02 | 2. crates/agent-std/src/env/local_files.rs：57,66,69,73：`read` 在 `metadata` 成功之后的 `read`/`open`/`seek`/`read_exact` 失败。需要文件在两步之间被删/截断的竞态或底层 I/O 故障，没有稳定的跨平台注入点。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-03 | 2. crates/agent-std/src/env/local_files.rs：105-109：写失败后清理临时文件，且 `remove_file` 再失败、临时文件是只读的分支。需要同时注入 rename 失败、删除失败和只读临时文件；Unix 删只读文件仍成功，Windows 语义不同，无法跨平台稳定触发。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-04 | 2. crates/agent-std/src/env/local_files.rs：139,143：临时文件 `write_all`/`sync_all` 失败。需要磁盘满/配额等 I/O 故障注入。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-05 | 2. crates/agent-std/src/env/local_files.rs：152：把目标原有权限设到临时文件失败。需要权限/文件系统故障。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-06 | 2. crates/agent-std/src/env/local_files.rs：158：`rename_replace` 失败且目标在 `metadata` 与 rename 之间消失（`existing_permissions` 为 `None`）。TOCTOU 竞态，不可稳定复现。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-07 | 2. crates/agent-std/src/env/local_files.rs：162：只读判断后的闭括号区域；`readonly` 为真的路径已由 163-170 用例走到，此行为编译区域切分产物，无独立语句。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-08 | 2. crates/agent-std/src/env/local_files.rs：171-178：只读目标改可写后第二次 rename 失败，以及句柄 `set_permissions` 失败。第一次 rename 对只读“文件”失败是 Windows 专属行为，再叠加第二次失败，无法跨平台稳定构造。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-09 | 2. crates/agent-std/src/env/local_files.rs：183：`sync_dir` 失败。目录 fsync 的 I/O 错误不可注入。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-10 | 2. crates/agent-std/src/env/local_files.rs：207,213：`read_dir` 迭代中 `next_entry` / `file_type` 出错。需要目录迭代中途文件系统故障或删除竞态。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-11 | 3. crates/agent-std/src/store/jsonl_lock.rs：43-45：`File::try_lock` 返回 `TryLockError::Error`。文件已成功打开且不是 `WouldBlock`，需要底层文件系统锁错误，不可注入。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-12 | 3. crates/agent-std/src/store/jsonl_lock.rs：82-83：拿到锁后 `set_len` 失败。需要文件系统 I/O 故障。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-13 | 3. crates/agent-std/src/store/jsonl_lock.rs：85-86：截半行后 `sync_data` 失败。需要 I/O 故障注入。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-14 | 4. crates/agent-std/src/store/jsonl_log.rs：43-44：`create` 后 `sync_dir` 失败，不可注入。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-15 | 4. crates/agent-std/src/store/jsonl_log.rs：114-115：append 打开成功后 `file.metadata()` 失败，不可注入。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-16 | 4. crates/agent-std/src/store/jsonl_log.rs：132：append 写失败后的恢复分支里 `sync_data` 失败；同时需要写失败和恢复文件句柄打开成功，I/O 故障注入。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-17 | 4. crates/agent-std/src/store/jsonl_log.rs：195-196：`list` 目录迭代 `next_entry` 出错，需要迭代中故障。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-18 | 4. crates/agent-std/src/store/jsonl_log.rs：213：逻辑上不可达。`read_first_line` 只在遇到换行时返回 `Some`，而 `scan` 对空行/无事件行都返回 `Err`；`scan` 成功时 `events` 不可能为空。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-19 | 4. crates/agent-std/src/store/jsonl_log.rs：248-249 与 257-258 中未覆盖的那一组：哪一组执行取决于平台打开目录的语义（Unix 覆盖 257-258，Windows 覆盖 248-249），同一用例已保证两平台都通过。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-20 | 5. crates/agent-std/src/ext/instructions.rs：109：不可达防御分支。guard 已要求 `error.error_len().is_none()`（末尾不完整 UTF-8），`bytes[..valid_up_to()]` 按定义一定是合法 UTF-8，内层 `from_utf8` 不会返回 `Err(_)`。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-21 | 6. crates/agent-std/src/store/jsonl_blobs.rs：102-103：`dir.try_exists()` 失败，需要权限/文件系统错误。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-22 | 6. crates/agent-std/src/store/jsonl_blobs.rs：106-107：`create_private_dir(blob_dir)` 失败。Unix 可用只读父目录触发，但 Windows 目录只读属性不阻止创建；不可跨平台稳定触发。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-23 | 6. crates/agent-std/src/store/jsonl_blobs.rs：111-112：新建 blob 目录后 `sync_dir` 失败，不可注入。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-24 | 6. crates/agent-std/src/store/jsonl_blobs.rs：155-157：`scan_used` 目录迭代 `next_entry` 出错。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-25 | 6. crates/agent-std/src/store/jsonl_blobs.rs：162：目录项名不是 UTF-8。需要平台原始字节文件名，check_rails 禁止在非 `os*.rs` 测试里用 `std::os`。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-26 | 6. crates/agent-std/src/store/jsonl_blobs.rs：168-169：`scan_used` 里 `entry.metadata()` 失败（目录迭代中故障）。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-27 | 6. crates/agent-std/src/store/jsonl_blobs.rs：177-179：`scan_used` 的 `read_dir` 非 NotFound 错误。把 blob 目录换成普通文件时会先在 `put` 里读 target 失败（Unix 返回 `NotADirectory`），到不了这里；两平台路径不同，无稳定共同触发。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-28 | 7. crates/agent-cli/src/doctor.rs：235：`probe_write` 在 `create_private_dir` 成功后写探针失败，需要目录写权限限制（Unix 权限位/平台差异）。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-29 | 7. crates/agent-cli/src/doctor.rs：252-256：`dir_private_problem` 返回 Err（读目录权限属性失败），不可稳定注入。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-30 | 7. crates/agent-cli/src/doctor.rs：272-278：两个句柄之间锁不互斥的 `warn` 分支，只在网络文件系统等环境出现。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-31 | 7. crates/agent-cli/src/doctor.rs：305-310：探针第一把锁 `WouldBlock`/`TryLockError::Error`。探针文件名含 pid+纳秒随机名，测试无法预先锁住它。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-32 | 7. crates/agent-cli/src/doctor.rs：314-315：第二个句柄 `Ok(false)`（锁不互斥）或 `TryLockError::Error`，同样属文件系统行为。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-33 | 7. crates/agent-cli/src/doctor.rs：319：`unlock()` 失败。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-34 | 7. crates/agent-cli/src/doctor.rs：332：`open_lock_file` 失败（在可写目录里新建随机探针名，需权限故障）。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-35 | 7. crates/agent-cli/src/doctor.rs：343：未配置 shell 且完全找不到 shell。Unix 固定回退 `/bin/sh`；Windows 结果取决于宿主是否安装 Git Bash，不可稳定构造。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-36 | 7. crates/agent-cli/src/doctor.rs：361-364,392-394,399,438-439：`SHELL_TIMEOUT`（10 秒）超时相关闭包/分支；需要能跨平台挂住 10 秒的 shell，并且用例要等满 10 秒，慢且依赖外部程序。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-37 | 7. crates/agent-cli/src/doctor.rs：376：`spawn` 失败；`find_shell` 已要求候选存在，构造“存在但 spawn 失败”（非可执行/exec 格式错误）是平台特定行为。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-38 | 7. crates/agent-cli/src/doctor.rs：383：`stdout` 为 `None` 分支；代码固定 `Stdio::piped()`，不可达。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-39 | 7. crates/agent-cli/src/doctor.rs：388-389：stdout 读线程创建失败（OS 资源故障）。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-40 | 7. crates/agent-cli/src/doctor.rs：397：读 stdout 线程返回 I/O 错误。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-41 | 7. crates/agent-cli/src/doctor.rs：403：子进程被信号杀死、无退出码分支；需平台特定方式让 shell 被信号终止。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-42 | 7. crates/agent-cli/src/doctor.rs：409-411：shell 退出 0 但输出不是 `ok`；需要跨平台的假 shell 可执行文件（无保证有的解释器/包装脚本）。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-43 | 7. crates/agent-cli/src/doctor.rs：442-443：`try_wait` 返回 I/O 错误。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-44 | 7. crates/agent-cli/src/doctor.rs：450-453：`stop(child)` 只在超时/I/O 失败分支调用，依赖上面的超时/错误路径。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-45 | 8. crates/agent-cli/src/run.rs：24-29：tokio 多线程运行时 `Builder::build` 失败（线程/资源耗尽），不可注入。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-46 | 8. crates/agent-cli/src/run.rs：47-50：`std::env::current_dir()` 失败；需在进程运行中删除当前目录的竞态，且跨平台不可靠。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-47 | 8. crates/agent-cli/src/run.rs：56-60：`os::real_path(&cwd)` 失败；同样，依赖 cwd 在两步之间消失。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-48 | 8. crates/agent-cli/src/run.rs：114：`Feed::start` 失败（`StopSignals::new` 注册停止信号失败），OS 信号注册错误不可注入。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-49 | 8. crates/agent-cli/src/run.rs：129：交互模式续预算时 `feed.resume` 失败，需要交互输入与存储追加失败同时发生。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-50 | 8. crates/agent-cli/src/run.rs：198：`DebugDiagnostics::line` 中 `stderr.lock()` 失败（互斥锁中毒）分支区域；正常路径已由现有 `--debug` 用例覆盖，中毒不可构造。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-51 | 9. crates/agent-cli/src/feed.rs：87-88：`StopSignals::new()` 注册停止信号失败，OS 级错误不可注入。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-52 | 9. crates/agent-cli/src/feed.rs：230：`stop_signal()` 返回 `Err`（信号监听断开/出错），依赖 OS 信号通道错误。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-53 | 9. crates/agent-cli/src/feed.rs：248：`handle_event` 对 `event.seq <= max` 的去重早退；正常订阅流按 seq 递增且不重放旧事件，构造重复事件需要底层流异常。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-54 | 9. crates/agent-cli/src/feed.rs：300,303,305,306,307,308：`catch_up` 的 `Progress`/`Lagged`/`Settled`/其他/`Err`/`None` 分支。`catch_up` 只读补发 backlog（全是 `Event`），`Progress` 不落盘，`Lagged` 只在实时广播积压且 backlog 已读完时出现，此时 `max` 已到 `head` 直接返回；`Err`/`None` 需底层会话流异常终止。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-55 | 9. crates/agent-cli/src/feed.rs：325,328,329,331,332,335,339：`resubscribe` 的 `Progress`/`Lagged` 循环/`Settled`/其他/错误/`None` 分支，同样依赖实时广播积压与流异常；现有 lagged 用例已覆盖主重订阅路径。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-56 | 9. crates/agent-cli/src/feed.rs：346 之外 `read_first_settled` 的 351（`Progress`，不落盘且在 backlog 之后才可能来）、355-358（`Lagged`，同样）、360（其他 `Ok`）、361（`Err`）、362（`None`）。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-57 | 9. crates/agent-cli/src/feed.rs：376：`signals_closed` 为真后 `pending()` 分支；只有在 `wait_settled` 里先收到一次信号监听 `Err`（434-435）后才会走到，而信号监听错误不可注入。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-58 | 9. crates/agent-cli/src/feed.rs：415：`wait_settled` 中 `Lagged` 后 `settled()` 为 `Some` 且 `--json` 时打印 `Settled` 的分支；需精确时序（重订阅后立刻停稳且 json 模式），现有 lagged 用例未命中该组合。424（流提前结束 `None`）、426（`Some(Ok(_))` 其他更新）、434（信号监听错误）。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-59 | 9. crates/agent-cli/src/feed.rs：444-446：收到第二个 `CancelMode::Now` 时 `std::process::exit(6)`；在进程内测试会直接杀掉测试进程，只能由现有 `os_*.rs` 的子进程信号用例覆盖或专门子进程用例覆盖，本文件不构造。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-60 | 9. crates/agent-cli/src/feed.rs：459-460：`handle_signal` 里 `Session::cancel` 被拒（`Rejected`）的分支；需要停止信号到达时会话已不可取消（如已结束）的精确时序。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-61 | 9. crates/agent-cli/src/feed.rs：462：`handle_signal` 里 `Session::cancel` 返回 `Failed`（如存储追加失败）的分支；需要子进程发信号与存储故障注入同时发生，进程内难以稳定构造。 | 不做 | 原话写明理由（#287 覆盖率盲区明确不补；同组其余盲区行由 PR #305 补） |
| C2-S1 | 评论 C2 §1 crates/agent-kernel/src/wire.rs 新用例覆盖：31,32,36-41,43 已全部由 `wire_json.rs` 覆盖；无遗留行 | 已做 | PR #305（P1-X27 #287 覆盖率盲区补测试） |
| C2-S2 | 评论 C2 §2 crates/agent-std/src/env/local_files.rs 新用例覆盖：新用例覆盖 40、81-86、92-94、119-123、163-170 | 已做 | PR #305（P1-X27 #287 覆盖率盲区补测试） |
| C2-S3 | 评论 C2 §3 crates/agent-std/src/store/jsonl_lock.rs 新用例覆盖：新用例覆盖 24-26、37-38、68-69、78-79 | 已做 | PR #305（P1-X27 #287 覆盖率盲区补测试） |
| C2-S4 | 评论 C2 §4 crates/agent-std/src/store/jsonl_log.rs 新用例覆盖：新用例覆盖 21-22、66-68、108-109、160-162、210-211、257-258/248-249、264-269、273-282 | 已做 | PR #305（P1-X27 #287 覆盖率盲区补测试） |
| C2-S5 | 评论 C2 §5 crates/agent-std/src/ext/instructions.rs 新用例覆盖：新用例覆盖 88、93、96、100-101、123-127 | 已做 | PR #305（P1-X27 #287 覆盖率盲区补测试） |
| C2-S6 | 评论 C2 §6 crates/agent-std/src/store/jsonl_blobs.rs 新用例覆盖：新用例覆盖 42-44、204-206、170/172 目录跳过 | 已做 | PR #305（P1-X27 #287 覆盖率盲区补测试） |
| C2-S7 | 评论 C2 §7 crates/agent-cli/src/doctor.rs 新用例覆盖：新用例覆盖 162、196-198、226、280、349、402/404/406 | 已做 | PR #305（P1-X27 #287 覆盖率盲区补测试） |
| C2-S8 | 评论 C2 §8 crates/agent-cli/src/run.rs 新用例覆盖：新用例覆盖 42、141-146、148、150、151、170 | 已做 | PR #305（P1-X27 #287 覆盖率盲区补测试） |
| C2-S9 | 评论 C2 §9 crates/agent-cli/src/feed.rs 新用例覆盖：新用例覆盖 115、154、191、205、219 等覆盖行 | 已做 | PR #305（P1-X27 #287 覆盖率盲区补测试） |
| C3-1 | 评论 C3 #300：`provider/image.rs:46` `n<16`→`n<=16`（img_46_le）：等价。n==16 时任何已知格式分支（VP8 需 30、VP8L 需 25、VP8X 需 30、未知返回 None）都返回 None；行为边界已由 `webp_outer_length_boundary_truncated` 覆盖。 | 不做 | 原话写明等价/不可达；同组其余缺口已由 PR #308 补 |
| C3-2 | 评论 C3 #300：`provider/image.rs:103` `p+2>n`→`p+2>=n`（img_103_ge）：等价。p+2==n 时后续要么 len<2 报错、要么 SOF 越界、要么跳过 n 返回 None；行为已由 `jpeg_truncated_length_field_rejected` 覆盖。 | 不做 | 原话写明等价/不可达；同组其余缺口已由 PR #308 补 |
| C3-3 | 评论 C3 #300：`provider/anthropic.rs:435` Thinking guard assistant→true（an_435_thinking_true）：公开 `Provider::stream` 不可达（`replay_thinking` 先过滤所有非 assistant 的 Thinking/Opaque）；行为已由 `push_block_user_thinking_skipped` 覆盖。 | 不做 | 原话写明等价/不可达；同组其余缺口已由 PR #308 补 |
| C4-1 | 评论 C4 #307/#309：classify.rs:68 删 `400 \| 404 \| 422` 分支：后续 `400..=499` 与 `_ => Invalid` 仍给出 Invalid，等价。 | 不做 | 原话写明等价/不可达；同组其余缺口已由 PR #313 补 |
| C4-2 | 评论 C4 #307/#309：classify.rs:75 删 `400..=499` 分支：落到 `_ => Invalid`，等价。 | 不做 | 原话写明等价/不可达；同组其余缺口已由 PR #313 补 |
| C4-3 | 评论 C4 #307/#309：sse.rs:126 `&&` 改 `\|\|`：与 `bom_done => bom_probe.is_empty()` 不变量等价。 | 不做 | 原话写明等价/不可达；同组其余缺口已由 PR #313 补 |
| C4-4 | 评论 C4 #307/#309：anthropic_stream.rs:215 删 `content_block_stop` 分支：与 `_ => Ok(Vec::new())` 等价。 | 不做 | 原话写明等价/不可达；同组其余缺口已由 PR #313 补 |
| C4-5 | 评论 C4 #307/#309：shape.rs:69 `>` 改 `>=`：边界位置必为 Inbound，其 Thinking 块本来就返回 false，等价。 | 不做 | 原话写明等价/不可达；同组其余缺口已由 PR #313 补 |
| C4-6 | 评论 C4 #307/#309：另 #309 的 base64 位运算 OR 改 XOR 2 条为等价 | 不做 | 原话写明等价；其余由 PR #313 补 |
| C5-1 | 评论 C5 #310/#311：`compact/none.rs:18` NoneCompactor 原本就返回 Ok(None)（issue 已标等价）。 | 不做 | 原话写明等价/不可达；同组其余缺口已由 PR #314/#315 补 |
| C5-2 | 评论 C5 #310/#311：`local_exec.rs:411` `<`→`<=`：`head.len()==head_limit` 时 room=0，分支空操作，等价。 | 不做 | 原话写明等价/不可达；同组其余缺口已由 PR #314/#315 补 |
| C5-3 | 评论 C5 #310/#311：`local_exec.rs:417` `\|\|`→`&&`：`tail_limit==0` 时截空与提前返回结果相同，等价。 | 不做 | 原话写明等价/不可达；同组其余缺口已由 PR #314/#315 补 |
| C5-4 | 评论 C5 #310/#311：`local_exec.rs:422` `>`→`>=`：相等时 `drain(..0)` 空操作，等价。 | 不做 | 原话写明等价/不可达；同组其余缺口已由 PR #314/#315 补 |
| C5-5 | 评论 C5 #310/#311：`local_exec.rs:175` `&&`→`\|\|`：正常退出缓存同一结果，`wait_error` 路径公开 API 造不出，不可观测。 | 不做 | 原话写明等价/不可达；同组其余缺口已由 PR #314/#315 补 |
| C5-6 | 评论 C5 #310/#311：`tool.rs` 105/107/110 的 base64 `\|`→`^`：位移后位不重叠，等价（3）。 | 不做 | 原话写明等价/不可达；同组其余缺口已由 PR #314/#315 补 |
| C5-7 | 评论 C5 #310/#311：`instructions.rs:60` `>`→`>=`：`body.len()==MAX_BYTES` 时 truncate(32768) 本来就是空操作，等价。 | 不做 | 原话写明等价/不可达；同组其余缺口已由 PR #314/#315 补 |
| C5-8 | 评论 C5 #310/#311：`instructions.rs:70/72`、`skills.rs:52/54` 删 `tools`/`redacts` 字段：表达式带 `..Assembly::default()`，默认就是空/false，等价（4）。 | 不做 | 原话写明等价/不可达；同组其余缺口已由 PR #314/#315 补 |
| C5-9 | 评论 C5 #310/#311：`permissions.rs:46` guard 改 false：`normalize_path("")` 同样得到 `.`，等价。 | 不做 | 原话写明等价/不可达；同组其余缺口已由 PR #314/#315 补 |
