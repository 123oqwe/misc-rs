# base · 55 张主记录

[首页](goal.md) · [字段规则与全卡索引](goal-index.md) · [执行模板](goal-execute.md) · [依赖](goal-schedule.md) · [专题](goal-components.md)

取 c5a21d0。条目中的“验收差异”是审议编号，纠正文义优先沿用原例，提议增量未生效。按原文件内 cases 从 1 开始，施工一栏左边为步骤，右边为用例位置，✓ 为原 expect: pass。点原件看完整输入和步骤，不以转述重写期望。

### P15-B01

**关闭会话、宿主句柄** · 批 1 · 无 kind · L · 4 轮 · 控复 · [原件 L6](../../tasks/p15-1-base.json#L6) · 原批 1

- 设计 [模块 4.1](10-modules.md#L66)，[读](../../tasks/p15-1-base.json#L18) `base-1-1`、`base-1-2`、`00-9`。第 1.1（B-7 除外）、1.2 节，含 B-226 锁文件里写进程号。
- 卡约 关闭忙碌会话后重开，旧流完整结束且锁与子进程均已释放。拒绝 仅关闭订阅就返回，另一窗口仍拿不到锁。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 5，例 [driver.rs](../../../crates/agent-runtime/src/driver.rs)。测试 15 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) BASE-04、BASE-12。片 session-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　只在样例那几个时刻关得干净。换个时刻关，回执说没收下、日志里却有。用 `panic_uses_the_same_exit` 锁住“等会话退出”的实际结果。与 `close_releases_lock_and_reopens` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 仅关闭订阅就返回，另一窗口仍拿不到锁 仍能过，重开此卡断言与实跑证据。

- 等 —。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-B02、P15-B13、P15-B43、P15-R14、P15-X06。
- [上游](../../tasks/p15-1-base.json#L85) `tokio`、`wait_stopped`、`get_session`、`spawn_session`、`lock_holder` ← P15-G02。直接使用者 P15-P09、P15-B02、P15-B13、P15-B17、P15-R14、P15-B43、P15-B54。
- 写集 edits `crates/agent-runtime/src/driver.rs`、`crates/agent-runtime/src/subscribe.rs`、`crates/agent-runtime/src/runtime.rs`、`crates/agent-std/src/store/jsonl_lock.rs`、`crates/agent-std/tests/store_lock.rs`。tests `crates/agent-runtime/tests/base/close.rs`。[change](../../tasks/p15-1-base.json#L91) 9 项，[write](../../tasks/p15-1-base.json#L101) 0 项。
- 整卡附项 —。[挑战 3](../../tasks/_p15-challenges.json#L37)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-base.json#L102) 1=1,2,3,4,5,8、2=6,7,11、3=15,14,9、4=10、5=12,13。[点名](../../tasks/p15-1-base.json#L19) 1 `close_releases_lock_and_reopens`、2 `close_with_full_mailbox`、3 `close_finishes_the_write_in_progress`、4 `close_while_model_running`、5 `running_tool_becomes_unknown_after_close`、6 `exit_steps_in_order`、7 `panic_uses_the_same_exit`、8 `caller_gives_up_close_still_finishes`、9 `closing_twice_is_harmless`、10 `subscribers_end_cleanly`、11 `write_failure_keeps_old_stop_message`、12 `log_write_failed_is_told_apart`、13 `lock_file_names_its_holder`、14 `tool_cannot_close_its_own_session`、15 `lookup_only_returns_open_sessions`。
- linux、macos、windows。红 `cargo nextest run -p agent-runtime --features testkit --test base close:: && cargo nextest run -p agent-std --features testkit --test store_lock`。绿 同命令。

### P15-B02

**事件钩子排队** · 批 1 · 无 kind · M · 5 轮 · 控复 · [原件 L109](../../tasks/p15-1-base.json#L109) · 原批 1

- 设计 [模块 4.1](10-modules.md#L66)，[读](../../tasks/p15-1-base.json#L121) `base-1-3`、`base-14-2`。第 1.3 节。改 B-173 ① 的断言。
- 卡约 慢扩展阻塞期间仍能调用工具，放开后逐个核对事件顺序和数量。拒绝 队列满时丢掉最早的记录换取响应速度。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [driver.rs](../../../crates/agent-runtime/src/driver.rs)。测试 10 例登记，已有精确测试路径 1。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) BASE-18。片 session-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　一个扩展出错或超时以后跳号、重送，或者几个扩展的进度混在一起。用 `timeout_records_hook_failed_and_goes_on` 锁住“发 hi，推 1 秒”的实际结果。与 `final_events_delivered_before_close` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 队列满时丢掉最早的记录换取响应速度 仍能过，重开此卡断言与实跑证据。

- 等 P15-B01。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-B04、P15-X06。
- [上游](../../tasks/p15-1-base.json#L168) `tokio`、`run_hook4`、`guarded`、`spawn` ← P15-B01、`hook_ctx` ← P15-G02。直接使用者 P15-B04。
- 写集 owns `crates/agent-runtime/src/after.rs`。edits `crates/agent-runtime/src/driver.rs`。tests `crates/agent-runtime/tests/base/on_event_queue.rs`、`crates/agent-runtime/tests/driver.rs`。[change](../../tasks/p15-1-base.json#L174) 3 项，[write](../../tasks/p15-1-base.json#L178) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-base.json#L165) 2。[挑战 3](../../tasks/_p15-challenges.json#L38)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-base.json#L180) 1=1,3,4,2、2=5,6,10、3=7,8。组外 9。[点名](../../tasks/p15-1-base.json#L122) 1 `slow_on_event_does_not_block`、2 `on_event_catches_up_in_order`、3 `two_extensions_do_not_wait_for_each_other`、4 `tool_starts_while_queue_is_behind`、5 `timeout_records_hook_failed_and_goes_on`、6 `hook_failed_does_not_loop`、7 `slow_exit_is_bounded`、8 `final_events_delivered_before_close`、9 `old_history_is_not_replayed` ✓、10 `hook4_blocks_and_hook_failed_once`。
- —。红 `cargo nextest run -p agent-runtime --features testkit --test driver && cargo nextest run -p agent-runtime --features testkit --test base on_event_queue::`。绿 同命令。

### P15-B03

**重开能换、工具可见** · 批 1 · 无 kind · L · 9 轮 · 控复 · [原件 L186](../../tasks/p15-1-base.json#L186) · P15-G02 前定边界，批 1 验

- 设计 [模块 4.1](10-modules.md#L66)，[读](../../tasks/p15-1-base.json#L198) `base-2-1`、`base-2-2`、`base-11`、`00-9`。第 2.1（含 B-227 搬了家）、2.2 节。prompt 接在 system 后。
- 卡约 切换工具后重开，以日志和下一请求共同验证可见集合。拒绝 装配失败也记入新名单，下次重开误用。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 2，例 [runtime.rs](../../../crates/agent-runtime/src/runtime.rs)。测试 17 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) BASE-05、BASE-06。片 session-1。功能点名 10.1，例名反查 10.1，场景 —。

**只补验收**　原约　visible_table 的空列表对表中工具与扩展工具有不同默认值，switch_tools_then_reopen_plain 只覆盖非空变更。建议补入 cases 和对应施工组。增测 Names.tools 只有 !&#42; 的普通会话，从有工具切到无工具再无参数重开，保留老日志空列表原意。理由与反例　整套拒绝可复用旧匹配规则，需确认重开不会把扩展工具补回来。
**验收差异**　`review_b03_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。表和扩展各供一个工具，切换后两轮假模型均能直答，收到零个定义，猜名执行零次。再设 Names.tools 为 &#91;"!&#42;","read"&#93; 仅恢复 read，旧式空列表仍按原表断言。取证 `crates/agent-runtime/tests/base/reopen.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 —。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-B12、P15-B20、P15-R16、P15-X06。
- [上游](../../tasks/p15-1-base.json#L274) `current_model`、`open_inner`、`valid_tool_name`、`MemStore`、`visible` ← P15-G02。直接使用者 P15-B20、P15-R16。
- 写集 owns `crates/agent-runtime/src/names.rs`。edits `crates/agent-runtime/src/runtime.rs`、`crates/agent-runtime/src/assemble.rs`。tests `crates/agent-runtime/tests/base/reopen.rs`。[change](../../tasks/p15-1-base.json#L280) 3 项，[write](../../tasks/p15-1-base.json#L284) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-base.json#L271) 3。[挑战 3](../../tasks/_p15-challenges.json#L39)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-base.json#L286) 1=10、2=11,14,12,13,15、3=2,3,4,5,8、4=6,9、5=7,17。组外 1、16。[点名](../../tasks/p15-1-base.json#L199) 1 `open_without_overrides_writes_nothing_new` ✓、2 `switch_tools_then_reopen_plain`、3 `only_changed_names_are_recorded`、4 `last_switch_wins_and_hooks_see_it`、5 `failed_assemble_keeps_old_names`、6 `want_is_never_written`、7 `prompt_is_recorded_and_appended`、8 `refresh_takes_current_tools`、9 `moved_root_reopens_the_same_session`、10 `visible_table`、11 `tool_order_is_stable`、12 `duplicate_or_bad_name_fails_with_both_sources`、13 `named_missing_tool_is_still_an_error`、14 `unused_duplicate_does_not_block`、15 `missing_tool_still_opens`、16 `reopen_reads_v0_1_0_log` ✓、17 `environment_note_is_in_the_system_prompt`。
- linux、macos、windows。红 `cargo nextest run -p agent-runtime --features testkit --test base reopen::`。绿 同命令。

### P15-B04

**注入和看请求** · 批 1 · 无 kind · M · 6 轮 · 控复 · [原件 L293](../../tasks/p15-1-base.json#L293) · 原批 1

- 设计 [模块 4.1](10-modules.md#L66)，[读](../../tasks/p15-1-base.json#L305) `base-3-1`、`base-1-2`、`00-9`。第 3.1 节。compact_next 的强制位。B-175 里的 labels。
- 卡约 压缩后扩展看到最终请求，单次注入跨中断仍只发一次。拒绝 调用前崩溃丢掉已准备的注入。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 4，例 [prepare.rs](../../../crates/agent-runtime/src/effects/prepare.rs)。测试 17 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) BASE-09。片 session-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　只有一个扩展、一条注入时对。几条混着来，tail 少数、次序乱，或一次性的进了历史。用 `once_survives_crash_between_prepare_and_call` 锁住“①在它落盘前断电 ②落盘后、请求发出前断电。各自重开，再 Resume{Continue}”的实际结果。与 `no_injection_no_change` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 调用前崩溃丢掉已准备的注入 仍能过，重开此卡断言与实跑证据。

- 等 P15-B02。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-B05、P15-B24、P15-B26、P15-L01、P15-M10、P15-N23、P15-X06。
- [上游](../../tasks/p15-1-base.json#L380) `run_hooks`、`messages`、`FakeCompactor`、`fail_append`、`SessionMem` ← P15-G02、`After` ← P15-B02。直接使用者 P15-B05、P15-L01、P15-M10、P15-P13、P15-N23。
- 写集 edits `crates/agent-runtime/src/effects/prepare.rs`、`crates/agent-runtime/src/effects/model.rs`、`crates/agent-runtime/src/effect_ctx.rs`、`crates/agent-runtime/src/handles.rs`。tests `crates/agent-runtime/tests/base/inject.rs`。[change](../../tasks/p15-1-base.json#L387) 5 项，[write](../../tasks/p15-1-base.json#L393) 0 项。
- 整卡附项 [benign](../../tasks/p15-1-base.json#L377) 1。[挑战 5](../../tasks/_p15-challenges.json#L40)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-base.json#L394) 1=1,2、2=8,9、3=3、4=4,5,17、5=6,7、6=12,13,14。组外 10、11、15、16。[点名](../../tasks/p15-1-base.json#L306) 1 `hook_sees_view`、2 `view_is_none_outside_before_model`、3 `message_labels_reach_hooks_and_the_compactor`、4 `view_is_after_compaction`、5 `compact_next_failure_does_not_stop_chat`、6 `refill_after_compaction_pays_once`、7 `kept_summary_is_used_once`、8 `emit_owner_is_the_extension`、9 `hook_error_splits_real_text`、10 `persist_hook_can_read_image_bytes` ✓、11 `permanent_injection_stays` ✓、12 `once_is_not_in_next_request`、13 `once_text_is_capped_in_log`、14 `once_survives_crash_between_prepare_and_call`、15 `runtime_does_not_add_source_line` ✓、16 `no_injection_no_change` ✓、17 `compact_next_without_cut_warns`。
- —。红 `cargo nextest run -p agent-runtime --features testkit --test base inject::`。绿 同命令。

### P15-B05

**落盘前全覆盖** · 批 1 · 无 kind · L · 7 轮 · 控复 · [原件 L402](../../tasks/p15-1-base.json#L402) · 原批 1

- 设计 [模块 4.1](10-modules.md#L66)，[读](../../tasks/p15-1-base.json#L414) `base-4`、`00-9`。第 4 节，除去图片暂存和记号换回。Secrets::scoped 在运行时开会话那一处（B-94）。
- 卡约 从回答、摘要到扩展事件逐项搜密钥，并核对工具收到原始参数。拒绝 只遮盖普通文本，嵌套字段仍落盘。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 6，例 [ingest.rs](../../../crates/agent-runtime/src/ingest.rs)。测试 17 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) BASE-19、ACT-06。片 session-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　拿序列化后的整段 JSON 去替换，真值带引号、反斜杠、换行时对不上，漏进日志。用 `held_args_after_restart` 锁住“① AssistantMessage 落盘前断电 ②落盘后断电。各自重开。②里批准 c3_0，接着假模型用同样参数再叫一次并批准”的实际结果。与 `hash_and_uuid_untouched` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 只遮盖普通文本，嵌套字段仍落盘 仍能过，重开此卡断言与实跑证据。

- 等 P15-B04。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-B06、P15-B43、P15-X06。
- [上游](../../tasks/p15-1-base.json#L489) `redact`、`find_call`、`FixtureExt`、`hook_ctx` ← P15-B04、`filtered` ← P15-G02。直接使用者 P15-B06、P15-B43。
- 写集 edits `crates/agent-runtime/src/ingest.rs`、`crates/agent-runtime/src/links.rs`、`crates/agent-runtime/src/effects/model.rs`、`crates/agent-runtime/src/effects/gate.rs`、`crates/agent-runtime/src/runtime.rs`、`crates/agent-runtime/src/effects/prepare.rs`。tests `crates/agent-runtime/tests/base/persist_all.rs`。[change](../../tasks/p15-1-base.json#L495) 6 项，[write](../../tasks/p15-1-base.json#L502) 0 项。
- 整卡附项 [benign](../../tasks/p15-1-base.json#L486) 2。[挑战 5](../../tasks/_p15-challenges.json#L41)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-base.json#L503) 1=2,10、2=14,15、3=12,13、4=4,5,7,8、5=6,11、6=9,1,3。组外 16、17。[点名](../../tasks/p15-1-base.json#L415) 1 `known_secret_never_on_disk`、2 `only_used_secrets_are_masked`、3 `a_session_can_have_its_own_secrets`、4 `persist_scope_picks_sources`、5 `assistant_text_can_be_rewritten`、6 `bad_rewrite_counts_as_hook_error`、7 `thinking_can_be_withheld_whole`、8 `changed_args_run_with_the_original`、9 `held_args_after_restart`、10 `extension_cannot_write_rt_labels`、11 `hook_failure_on_answer_keeps_the_turn`、12 `summary_goes_through_the_hook`、13 `summary_hook_failure_fails_prepare`、14 `custom_record_masked_per_leaf`、15 `broken_custom_rewrite_is_withheld`、16 `hash_and_uuid_untouched` ✓、17 `legacy_ext_not_called_for_assistant` ✓。
- —。红 `cargo nextest run -p agent-runtime --features testkit --test base persist_all::`。绿 同命令。

### P15-B06

**再查一遍、图片暂存、记号换回** · 批 1 · 无 kind · L · 8 轮 · 控复 · [原件 L511](../../tasks/p15-1-base.json#L511) · 原批 1

- 设计 [模块 4.1](10-modules.md#L66)，[读](../../tasks/p15-1-base.json#L523) `base-3-2`、`base-4`、`00-14-1`、`00-9`。第 3.2 节（含 B-202），B-37、B-44。
- 卡约 批准后撤权再调工具，执行数为零且拒收图片不落盘。拒绝 用批准时的权限替代执行前复查。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 3，例 [exec.rs](../../../crates/agent-runtime/src/effects/exec.rs)。测试 17 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) BASE-19。片 session-1。功能点名 —，例名反查 —，场景 —。

**校正原义**　原约　how.red 的批准后不再问扩展与 notes 和一期批准后重过 Gate 冲突。拟改下列指明的字段。how.red 改为“批准后已有第二次 Gate，ToolStarted 后真正执行前缺 recheck=true 的第三次检查”。不改 red_cmd。理由与反例　把第二遍当第三遍就算出了 Denied 也没有验证最后窗口。
**验收差异**　`review_b06_contract`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。保留 recheck_denies_after_revoke，真实调用走到第三遍前撤权，拒绝为 Error，工具运行 0 次。仍授权时执行 1 次。取证 `crates/agent-runtime/tests/base/recheck.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-B05。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-B36、P15-P07、P15-P22、P15-R16、P15-X06。
- [上游](../../tasks/p15-1-base.json#L599) `hooks`、`Blobs`、`alias`、`approved`、`mask` ← P15-B05。直接使用者 P15-P22、P15-P07、P15-B14、P15-B36、P15-R16、P15-P18。
- 写集 edits `crates/agent-runtime/src/effects/exec.rs`、`crates/agent-runtime/src/effects/gate.rs`、`crates/agent-runtime/src/handles.rs`。tests `crates/agent-runtime/tests/base/recheck.rs`。[change](../../tasks/p15-1-base.json#L605) 4 项，[write](../../tasks/p15-1-base.json#L610) 0 项。
- 整卡附项 [benign](../../tasks/p15-1-base.json#L596) 4。[挑战 4](../../tasks/_p15-challenges.json#L42)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-base.json#L611) 1=1,2,3,4,12、2=5、3=16,17、4=13,8,9,6、5=10,11。组外 7、14、15。[点名](../../tasks/p15-1-base.json#L524) 1 `recheck_denies_after_revoke`、2 `recheck_view_is_fresh`、3 `recheck_failure_is_a_denial`、4 `other_extensions_are_asked_once`、5 `cancel_wins_over_recheck`、6 `marker_restored_after_restart`、7 `marker_from_web_not_unmasked` ✓、8 `marker_that_cannot_be_restored`、9 `marker_in_command_runs_as_plain_text`、10 `rejected_image_not_stored`、11 `oversized_image_is_not_kept`、12 `recheck_ask_still_runs`、13 `env_file_roundtrip`、14 `marker_is_plain_text_for_other_tools` ✓、15 `hidden_write_is_refused_before_extensions` ✓、16 `outside_write_reaches_extensions`、17 `tool_without_permissions_reports_blocked`。
- linux、macos、windows。红 `cargo nextest run -p agent-runtime --features testkit --test base recheck::`。绿 同命令。

### P15-B07

**一次性调模型、图片判断** · 批 1 · 无 kind · M · 10 轮 · 控复 · [原件 L618](../../tasks/p15-1-base.json#L618) · 原批 1

- 设计 [模块 4.1](10-modules.md#L66)，[读](../../tasks/p15-1-base.json#L630) `base-5-1`、`base-5-2`、`base-5-3`、`00-9`。第 5 节，含 B-218。
- 卡约 一次性调用换模型后按实际能力发图，费用回到发起者。拒绝 仅凭首选模型判视觉能力并漏记回退费用。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 5，例 [runtime.rs](../../../crates/agent-runtime/src/runtime.rs)。测试 14 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) BASE-08、BASE-17。片 session-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　只认样例那四种回答。先后写反，或字符串里有花括号就切错。用 `one_shot_no_model` 锁住“各调一次”的实际结果。与 `default_request_bytes_unchanged` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 仅凭首选模型判视觉能力并漏记回退费用 仍能过，重开此卡断言与实跑证据。

- 等 —。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-L05、P15-P19、P15-P21、P15-X06。
- [上游](../../tasks/p15-1-base.json#L693) `LiveModelLink`、`load_images`、`requests`、`OneShot` ← P15-G02、`serde_json`。直接使用者 P15-L05、P15-P19、P15-P21、P15-T11。
- 写集 owns `crates/agent-runtime/src/oneshot.rs`。edits `crates/agent-runtime/src/runtime.rs`、`crates/agent-runtime/src/links.rs`、`crates/agent-runtime/src/effects/model.rs`、`crates/agent-runtime/src/effect_ctx.rs`、`crates/agent-runtime/src/effects/exec.rs`。tests `crates/agent-runtime/tests/base/one_shot.rs`。[change](../../tasks/p15-1-base.json#L699) 5 项，[write](../../tasks/p15-1-base.json#L705) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-base.json#L690) 2。[挑战 5](../../tasks/_p15-challenges.json#L43)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-base.json#L707) 1=7,8,2、2=10,11、3=4,5,6、4=9,12、5=3。组外 1、13、14。[点名](../../tasks/p15-1-base.json#L631) 1 `default_request_bytes_unchanged` ✓、2 `new_request_fields_reach_provider`、3 `model_note_goes_to_diagnostics_only`、4 `tool_model_usage_in_result`、5 `hook_model_usage_custom`、6 `cancel_stops_ask_and_call`、7 `one_shot_picks_the_model`、8 `one_shot_no_model`、9 `one_shot_carries_images`、10 `one_shot_reads_fenced_json`、11 `one_shot_bad_json_is_not_error`、12 `image_follows_actual_model`、13 `fallback_provider_decides_about_images` ✓、14 `no_vision_model_at_all_still_runs` ✓。
- —。红 `cargo nextest run -p agent-runtime --features testkit --test base one_shot::`。绿 同命令。

### P15-B10

**配置的键、目录和读取** · 批 1 · 无 kind · M · 7 轮 · 扩选替删组控 · [原件 L714](../../tasks/p15-1-base.json#L714) · P15-G02 前定边界，批 1 验

- 设计 [模块 4.2](10-modules.md#L91)，[读](../../tasks/p15-1-base.json#L726) `base-6-1`、`base-7-2`、`00-10-4`、`00-10-5`、`box-2-1`。B-56、B-79、B-82，B-176 的键，第 6.1 节的 dirs，B-220。B-288 里对表的两个函数。
- 卡约 不可信项目与全局配置同开，核对路径、全部报错行和最终生效值。拒绝 从未信任目录加载工作区授权。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 2，例 [loader.rs](../../../crates/agent-std/src/config/loader.rs)。测试 15 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CAT-03。片 setup-1。功能点名 02.1，例名反查 02.1，场景 —。

**另审增量**　原约　配置按层读取，旧文件可用，项目有独立信任检查。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。如开放严格装配，把策略放在可信宿主或本人全局指定范围，解析时保留未指定与显式空值。由项目、包、角色提供的选项只可收窄，错误不回默认全开。理由与反例　用空向量表示继承会让刻意留空失效，项目可写输入也不应决定宿主上限。
**验收差异**　`review_b10_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。相同项目测试省略、空、四工具三份输入，重读保留三种结果。项目声称放宽或把格式写坏时不发越权请求，不写全局配置。取证 `crates/agent-std/tests/base/config_keys.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 —。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-B11、P15-B15、P15-B16、P15-B21、P15-B24、P15-P14、P15-S04、P15-X06。
- [上游](../../tasks/p15-1-base.json#L794) `load`、`project_trusted`、`toml`、`serde`、`Problem` ← P15-G02。直接使用者 P15-B11、P15-B15、P15-B16、P15-B21、P15-S04、P15-C05。
- 写集 owns `crates/agent-std/src/config/keys.rs`、`crates/agent-std/src/setup/dirs.rs`。edits `crates/agent-std/src/config/loader.rs`、`crates/agent-std/src/config/layers.rs`。tests `crates/agent-std/tests/base/config_keys.rs`。[change](../../tasks/p15-1-base.json#L800) 3 项，[write](../../tasks/p15-1-base.json#L804) 2 项。
- 整卡附项 [benign](../../tasks/p15-1-base.json#L791) 1。[挑战 2](../../tasks/_p15-challenges.json#L44)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-base.json#L807) 1=1,2、2=3,4,5、3=9,6,7,8、4=12,13、5=10,14,11。组外 15。[点名](../../tasks/p15-1-base.json#L727) 1 `load_reports_all_problems`、2 `two_problems_in_one_file_sorted_by_line`、3 `unknown_key_suggests`、4 `suggestion_distance_is_two`、5 `keys_nobody_reads_are_named`、6 `every_documented_key_parses`、7 `finished_release_leaves_no_later_keys` ✓、8 `container_size_table`、9 `missing_keys_use_documented_defaults`、10 `lookup_order_table`、11 `workspace_table_only_from_global_config`、12 `dirs_table`、13 `project_root_and_trust`、14 `untrusted_project_config_is_ignored`、15 `v0_1_0_files_still_load` ✓。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test base config_keys::`。绿 同命令。

### P15-B11

**合并和默认清单** · 批 1 · 无 kind · L · 13 轮 · 扩选替删组控 · [原件 L814](../../tasks/p15-1-base.json#L814) · P15-G02 前定边界，批 1 验

- 设计 [模块 4.2](10-modules.md#L91)，[读](../../tasks/p15-1-base.json#L826) `base-6-2`、`00-10-1`、`00-10-2`、`act-3-2`、`team-4`。第 6.2 节，含 B-176 到 B-178、B-212（接 ENV-12）、B-219 的 probe_list、B-229 的合并。
- 卡约 多层配置合并后，对照来源、最长工作区匹配和强制权限扩展。拒绝 把低优先级工具列表拼回高优先级清单。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 30 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) BASE-01、BASE-03、BASE-07。片 setup-1。功能点名 02.1，例名反查 02.1，场景 —。

**另审增量**　原约　own_tools_are_on_by_default 默认加宿主工具，plan_names_every_tool_and_server 明定整份 read 仍附 gh__&#42; 与 lab__&#42;。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。旧入口原样。选择严格装配时先照旧解析来源和名字，再把已解析的候选、MCP、FOUND 及内部依赖分别与宿主给的上限和已有 bound 取交，Why 记被排除原因。后台缺必需提交能力时阻断。理由与反例　只替换默认列表不构成硬白名单，工具为空与后台不能交付也要分开。
**验收差异**　`review_b11_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。同一注册表在兼容档保留旧结果。本卡仅用登记桩核计划与 Why。严格空零项，明选四个仅得 read write edit bash。运行期发现交 P15-T05/P15-B30，造工具交 P15-T26/P15-X28，必需 submit 缺失零启动由 P15-R12/P15-X27 对应场景验。取证 `crates/agent-std/tests/base/setup_plan.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-B10、P15-M01、P15-P06。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-A02、P15-B12、P15-B20、P15-E20、P15-P11、P15-X06。
- [上游](../../tasks/p15-1-base.json#L954) `resolve` ← P15-P06、`small` ← P15-M01、`Dirs` ← P15-B10、`Source`、`real_path`。直接使用者 P15-P11、P15-B12、P15-M36、P15-A02、P15-A09。
- 写集 owns `crates/agent-std/src/setup/plan.rs`、`crates/agent-std/src/setup/names.rs`。tests `crates/agent-std/tests/base/setup_plan.rs`。[change](../../tasks/p15-1-base.json#L960) 0 项，[write](../../tasks/p15-1-base.json#L961) 2 项。
- 整卡附项 [benign](../../tasks/p15-1-base.json#L951) 5。[挑战 3](../../tasks/_p15-challenges.json#L45)。外环[主责 / by](goal-outer.md) 0 / 5。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-base.json#L964) 1=1,2,3,28、2=4,5,6,7,14,26、3=8、4=9,10,11、5=18,19,20,21,27,22,23、6=12,13,15,24、7=16,17,25,29、8=30。[点名](../../tasks/p15-1-base.json#L827) 1 `merge_order_table`、2 `list_is_taken_whole`、3 `role_is_picked_before_the_rest`、4 `env_list_takes_first_usable`、5 `preset_fills_unless_written`、6 `written_env_lifts_the_no_shell_rule`、7 `plan_reads_probe_only`、8 `probe_list_table`、9 `workspace_longest_path_wins`、10 `workspace_path_is_normalized`、11 `workspace_sets_env_and_rules`、12 `prepare_keys_come_from_role_flow_and_config`、13 `heavy_table`、14 `unprobed_env_is_not_blocked`、15 `pack_data_dir_is_writable_when_enabled`、16 `unknown_names_say_where_from`、17 `model_outside_allow_list_is_blocked`、18 `tools_plus_minus`、19 `own_tools_are_on_by_default`、20 `missing_default_tools_dropped_silently`、21 `permissions_cannot_be_removed`、22 `default_extensions_are_all_registered`、23 `plan_names_every_tool_and_server`、24 `project_config_dir_ro_by_preset`、25 `no_allow_list_allows_all`、26 `v0_1_0_config_works`、27 `role_can_add_to_the_default_tools`、28 `plan_carries_the_role_text`、29 `purpose_names_and_missing_efforts_are_resolved`、30 `default_bash_and_packs_do_not_stop_background_work`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test base setup_plan::`。绿 同命令。

### P15-B12

**load、build、快照副本** · 批 1 · 无 kind · L · 14 轮 · 扩选替删组控 · [原件 L974](../../tasks/p15-1-base.json#L974) · P15-G02 前定边界，批 1 验

- 设计 [模块 4.2](10-modules.md#L91)，[读](../../tasks/p15-1-base.json#L986) `base-6-1`、`base-6-3`、`base-9-6`、`00-10-1`、`00-10-5`。第 6.1 节（B-58 除外），B-68 到 B-70（snap::read）、B-179。registration.rs 登记 local sandbox container 三个环境（box.md 2.1、E-23）。登记时交 calls、模型表、BoxConfig、EnvProbe、Secrets（B-57）。B-256。ledger.md L-158 里装配那半。
- 卡约 用同一配置经命令行和后台装配，再从持久副本复跑，核对摘要和预算。拒绝 以当前修改过的文件代替已固定副本。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 2，例 [registration.rs](../../../crates/agent-std/src/registration.rs)。测试 26 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) BASE-02、CAT-02。片 setup-1。功能点名 —，例名反查 —，场景 —。

**另审增量**　原约　build_order_and_duplicate 拦同名覆盖，digest_changes_with_content_layer_or_pack 核配置及包变动。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。保留 Duplicate。确需替换时先登记独立名称，由可信宿主指定某个用途使用的唯一实现，记录所选注册名与来源，不另设同名覆盖口。使用现有配置和包摘要，只给缺来源标识的宿主实现补可核版本。理由与反例　不能用注册次序决定旧名称现在执行谁，也不能把所有配置变更都当成实现变更。
**验收差异**　`review_b12_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。第二个 read 仍拒绝。显式选另名实现时实际调用仅命中新实现，重建后相同。目标缺失或自报为内置时拒绝绑定，旧实现执行零次。取证 `crates/agent-std/tests/base/setup_load.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-B03、P15-B11、P15-B15、P15-B16、P15-E12、P15-M06、P15-M07。隐式等 P15-G01、P15-G02、P15-G03、P15-G04、P15-X32。解锁 P15-B13、P15-B14、P15-B17、P15-B20、P15-B23、P15-D11、P15-D44、P15-E34、P15-M14、P15-P11、P15-P12、P15-R12、P15-R18、P15-T08、P15-X06、P15-X42。
- [上游](../../tasks/p15-1-base.json#L1098) `merge` ← P15-B11、`Vault` ← P15-B15、`Role` ← P15-B16、`Calls` ← P15-M04、`ro_roots`、`sha2`、`SandboxEnv` ← P15-E07、`EnvProbe` ← P15-E16、`upstream` ← P15-E12。直接使用者 P15-P11、P15-P12、P15-B13、P15-B14、P15-B19、P15-R12、P15-C05、P15-W04、P15-M25、P15-B31、P15-B58、P15-B39、P15-N27。
- 写集 owns `crates/agent-std/src/setup/load.rs`、`crates/agent-std/src/setup/build.rs`、`crates/agent-std/src/setup/snap.rs`、`crates/agent-std/src/setup/roots.rs`。edits `crates/agent-std/src/registration.rs`、`crates/agent-std/tests/std_register.rs`。tests `crates/agent-std/tests/base/setup_load.rs`、`crates/agent-std/tests/base/os_setup_env.rs`。[change](../../tasks/p15-1-base.json#L1108) 3 项，[write](../../tasks/p15-1-base.json#L1112) 4 项。
- 整卡附项 [benign](../../tasks/p15-1-base.json#L1095) 4。[挑战 4](../../tasks/_p15-challenges.json#L46)。外环[主责 / by](goal-outer.md) 0 / 15。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-base.json#L1117) 1=1,19,24,20、2=10,11、3=2,3,4,5,18、4=21,22,23,25、5=6,7,8,9,26、6=12,13、7=14,15,16,17。[点名](../../tasks/p15-1-base.json#L987) 1 `load_has_no_side_effects`、2 `build_order_and_duplicate`、3 `act_and_calls_are_shared`、4 `both_protocols_get_the_shared_calls`、5 `strict_budget_caps_every_request`、6 `listed_environment_falls_back_and_says_so`、7 `someone_elses_environment_is_opened_not_probed`、8 `work_keeps_its_home_and_checks_start_clean`、9 `plan_says_whose_project_and_which_preset`、10 `digest_ignores_path_and_time`、11 `digest_changes_with_content_layer_or_pack`、12 `snapshot_roundtrip`、13 `snapshot_copy_crash_points`、14 `gc_keeps_repinned_config`、15 `gc_age_limit`、16 `gc_skips_when_host_cannot_answer`、17 `gc_without_host_list_deletes_nothing`、18 `host_parts_new_reads_a_saved_key`、19 `trusted_project_reads_everything`、20 `environment_files_come_from_you_or_a_pack`、21 `a_default_home_opens_its_session_in_the_sandbox`、22 `workspace_longest_prefix`、23 `untrusted_project_cannot_loosen`、24 `untrusted_project_adds_only`、25 `setup_from_untrusted_project_is_ignored`、26 `docker_socket_line_is_printed_at_start`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test std_register && cargo nextest run -p agent-std --features testkit --test base setup_load:: os_setup_env::`。绿 同命令。

### P15-B13

**热换和改配置** · 批 1 · 无 kind · L · 15 轮 · 扩选替删组控 · [原件 L1128](../../tasks/p15-1-base.json#L1128) · P15-G02 前定边界，批 1 验

- 设计 [模块 4.2](10-modules.md#L91)，[读](../../tasks/p15-1-base.json#L1140) `base-6-3`、`base-7-3`、`base-6-1`、`00-10-5`。B-58、B-70 的 Apps::reopen、B-71、B-72、B-210，第 7.3 节。
- 卡约 热换后新旧会话各用对应配置，已撤权限对旧会话立即生效。拒绝 把撤权也冻结进旧会话快照。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 20 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CAT-02、CAT-03。片 setup-1。功能点名 —，例名反查 —，场景 —。

**另审增量**　原约　reopen_missing_snapshot_uses_current 允许副本遗失后警告并用当前配置，running_session_keeps_snapshot 保留在跑会话。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。兼容恢复不变。严格任务在调用方核对原绑定与当前有效权限，副本丢失且无法核实所需实现时退回阻塞原因，禁止拿最新同名项续跑。保留可验证的无关步骤。理由与反例　更换主题和更换外发服务的后果不同，不能一律换新或整单重跑。
**验收差异**　`review_b13_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。固定发送工具后删除副本并改成同名新端点，严格恢复对两个端点均零发送，显示受影响步骤。普通旧会话仍有原警告，同一绑定可续跑。取证 `crates/agent-std/tests/base/setup_apps.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-B01、P15-B12、P15-B24。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-B17、P15-B31、P15-B46、P15-R08、P15-R12、P15-R14、P15-R22、P15-R37、P15-S09、P15-X06。
- [上游](../../tasks/p15-1-base.json#L1228) `build` ← P15-B12、`clear` ← P15-M04、`toml`、`config.lock 排队，不改名不删`、`replace_file` ← P15-G02、`close` ← P15-B01、`skill_lacks` ← P15-B24。直接使用者 P15-B37、P15-B17、P15-B25、P15-S09、P15-R37、P15-R08、P15-B28、P15-B46、P15-C07、P15-B31、P15-C34、P15-C18、P15-S36。
- 写集 owns `crates/agent-std/src/setup/apps.rs`、`crates/agent-std/src/setup/edit.rs`。tests `crates/agent-std/tests/base/setup_apps.rs`。[change](../../tasks/p15-1-base.json#L1236) 0 项，[write](../../tasks/p15-1-base.json#L1237) 2 项。
- 整卡附项 [benign](../../tasks/p15-1-base.json#L1225) 2。[挑战 3](../../tasks/_p15-challenges.json#L47)。外环[主责 / by](goal-outer.md) 0 / 3。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-base.json#L1240) 1=1,19,6,20、2=2,3、3=4,5,8,7,9、4=15、5=10,11,12、6=13,14,16,17,18。[点名](../../tasks/p15-1-base.json#L1141) 1 `reload_only_when_files_change`、2 `bad_edit_keeps_old`、3 `reopen_missing_snapshot_uses_current`、4 `running_session_keeps_snapshot`、5 `config_change_does_not_lock_an_open_chat`、6 `two_projects_keep_their_own_config`、7 `idle_project_is_dropped`、8 `old_app_closes_with_its_last_session`、9 `revoke_applies_to_running_session`、10 `set_keeps_comments`、11 `set_without_value_removes_the_line`、12 `set_that_would_touch_more_is_refused`、13 `set_bad_value_not_written`、14 `edit_conflict_is_detected`、15 `changed_model_entry_is_tried_at_once`、16 `undo_restores`、17 `only_ten_backups_are_kept`、18 `write_crash_points`、19 `untouched_config_never_reloads_or_warns`、20 `skill_shows_up_once_its_program_is_there`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test base setup_apps::`。绿 同命令。

### P15-B14

**目录和停用名单** · 批 1 · 无 kind · M · 15 轮 · 扩选替删组控 · [原件 L1248](../../tasks/p15-1-base.json#L1248) · P15-G02 前定边界，批 1 验

- 设计 [模块 4.2](10-modules.md#L91)，[读](../../tasks/p15-1-base.json#L1260) `base-7-1`、`base-3-2`、`00-14-1`、`act-5-1`。第 7.1 节，含 B-211（和 list &lt;种类&gt; &lt;名字&gt; 打全）。App::off 收十二类（岗位、流程不进名单，B-76）。
- 卡约 两个窗口同时停用不同能力，重开及已批准未执行的调用均受限。拒绝 后写者覆盖前一项停用记录。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 2，例 [run.rs](../../../crates/agent-cli/src/run.rs)。测试 16 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CAT-01。片 setup-1。功能点名 02.1，例名反查 02.1，场景 —。

**校正原义**　原约　B-65 允许整份替换扩展，B-66 只明保 permissions，B-76 靠 off 复查。卡内 notes 特意让时间或长度变化。拟改 what、how 和涉及的契约说明。官方入口确保停用检查不可由删除 off 或停用它自身而失效。保持原扩展顺序，可在常驻检查处兜底。外部写入同时间同长度也须识别，写事务内只用已同步的内存状态。模型和厂商从仅 plan 检查补到实际发送前，P15-M08、P15-M25 复用。B-78 注释区分临时助手与自带授权的岗位。off_between_approval_and_run 是第二遍 Gate，拒绝为 Denied。how.use 对 P15-B06 保持 wait:false。第三遍另交 P15-X27。理由与反例　否则默认扩展组合以外的会话和粗粒度时间戳会漏掉已经生效的停用，违反共同约定 10.6。
**验收差异**　`review_b14_contract`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。全量替换扩展后使 bash 等批准，用同长名单原子替换且固定时间，另一进程批准，结果 Denied 且命令零执行，read 正常。重启仍拒，恢复名单可用。模型真实发送交批 1 的调用入口，选好备用后停厂商零新请求交 2B 的 P15-M25/P15-B32，P15-B14 不等它们。保留 broken_off_file_keeps_tools 和独立 runtime 的原例。取证 `crates/agent-std/tests/base/setup_catalog.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-B12、P15-B24。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-B23、P15-B53、P15-D11、P15-D13、P15-D43、P15-D44、P15-R12、P15-X06、P15-X09、P15-X21、P15-X42。
- [上游](../../tasks/p15-1-base.json#L1332) `App` ← P15-B12、`rechecks` ← P15-B06、`Doors` ← P15-G04、`Source`、`list_table`、`replace_file` ← P15-G02。非前置引用 P15-B06 真要跑以前再问一遍 off。直接使用者 P15-B53、P15-B25、P15-V02、P15-C32、P15-C09、P15-S24、P15-T05、P15-N27。
- 写集 owns `crates/agent-std/src/setup/catalog.rs`、`crates/agent-std/src/setup/off.rs`、`crates/agent-cli/src/cmd/list.rs`。edits `crates/agent-cli/src/run.rs`、`crates/agent-cli/tests/run_oneshot.rs`。tests `crates/agent-std/tests/base/setup_catalog.rs`、`crates/agent-cli/tests/base/cmd_list.rs`。[change](../../tasks/p15-1-base.json#L1339) 2 项，[write](../../tasks/p15-1-base.json#L1342) 3 项。
- 整卡附项 [benign](../../tasks/p15-1-base.json#L1329) 2。[挑战 3](../../tasks/_p15-challenges.json#L48)。外环[主责 / by](goal-outer.md) 0 / 8。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-base.json#L1346) 1=2,4、2=1、3=8,9,10,11,12、4=13,14,15、5=7,5,6,3。组外 16。[点名](../../tasks/p15-1-base.json#L1261) 1 `catalog_has_all_kinds`、2 `missing_shows_what_is_missing`、3 `one_item_shows_needs_rights_and_cost`、4 `ambiguous_name_needs_pack`、5 `list_without_gateway_says_so`、6 `list_asks_each_kind_for_its_own_list`、7 `list_shows_doors_and_who_added_them`、8 `off_applies_to_open_session`、9 `off_by_server_and_pack`、10 `off_between_approval_and_run`、11 `off_hidden_after_reopen`、12 `off_covers_every_kind`、13 `off_file_crash_points`、14 `two_writers_do_not_lose_an_entry`、15 `broken_off_file_keeps_tools`、16 `skill_and_role_do_not_widen` ✓。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test base setup_catalog:: && cargo nextest run -p agent-cli --test run_oneshot && cargo nextest run -p agent-cli --test base cmd_list::`。绿 同命令。

### P15-B15

**密钥，取、存、轮换** · 批 1 · 无 kind · L · 10 轮 · 删控复 · [原件 L1355](../../tasks/p15-1-base.json#L1355) · 原批 1

- 设计 [模块 4.3](10-modules.md#L108)，[读](../../tasks/p15-1-base.json#L1367) `base-8`、`base-6-4`、`base-15-4`、`00-9`。第 8 节的 B-85、B-86（含换了钥匙就让停着的模型马上能用）、B-88 到 B-90、B-92 到 B-94，B-72c。
- 卡约 轮换后在同一会话核对下一认证头和跨账号隔离，索引无明文。拒绝 用厂商名缓存密钥导致两个账号互串。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 2，例 [anthropic.rs](../../../crates/agent-std/src/provider/anthropic.rs)。测试 18 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) BASE-14。片 setup-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　原地改写密钥文件，或值和索引只写了一个，断一下旧钥匙就没了。用 `cmd_timeout` 锁住“取一次”的实际结果。与 `wide_permission_tightened` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 用厂商名缓存密钥导致两个账号互串 仍能过，重开此卡断言与实跑证据。

- 等 P15-B10、P15-M04。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-B12、P15-B19、P15-B24、P15-B36、P15-C04、P15-P16、P15-R18、P15-S07、P15-S09、P15-S44、P15-W09、P15-X06。
- [上游](../../tasks/p15-1-base.json#L1447) `key_changed` ← P15-M04、`Dirs` ← P15-B10、`replace_file` ← P15-G02、`命令直接起，不经过 shell`、`FakeClock`。直接使用者 P15-B12、P15-B36、P15-B53、P15-S06、P15-S44、P15-S08、P15-P16、P15-C04、P15-C10、P15-W09、P15-C31、P15-N03。
- 写集 owns `crates/agent-std/src/setup/secrets.rs`。edits `crates/agent-std/src/provider/anthropic.rs`、`crates/agent-std/src/provider/openai_compat.rs`。tests `crates/agent-std/tests/base/setup_secrets.rs`。[change](../../tasks/p15-1-base.json#L1453) 2 项，[write](../../tasks/p15-1-base.json#L1456) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-base.json#L1444) 4。[挑战 3](../../tasks/_p15-challenges.json#L49)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-base.json#L1458) 1=1,2,3,14,18,10、2=7,8,9,5,6、3=15、4=4、5=11,17,12,16,13。[点名](../../tasks/p15-1-base.json#L1368) 1 `three_sources`、2 `cmd_timeout`、3 `cmd_cached_then_expires`、4 `auth_failure_clears_cache_once`、5 `rotate_applies_next_call`、6 `new_key_frees_the_stopped_model`、7 `secret_index_has_no_value`、8 `names_that_differ_only_in_case_are_refused`、9 `index_keeps_hosts_on_one_line`、10 `two_accounts_same_vendor`、11 `host_mismatch_is_problem`、12 `expiry_reminders`、13 `env_names_lists_every_reference`、14 `env_missing_falls_back_to_file`、15 `wide_permission_tightened`、16 `expired_secret_still_used`、17 `no_hosts_no_limit`、18 `env_key_wins_over_file`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test base setup_secrets::`。绿 同命令。

### P15-B16

**角色和命令文件** · 批 1 · 无 kind · M · 9 轮 · 选删组控 · [原件 L1759](../../tasks/p15-1-base.json#L1759) · 原批 1

- 设计 [模块 4.6](10-modules.md#L156)，[读](../../tasks/p15-1-base.json#L1771) `base-7-2`、`base-10-2`、`base-2-2`、`team-5`、`00-10-5`。B-80（含七个内置角色、B-229 的三个键）、B-81、B-131、B-134。B-288 里角色那张表。
- 卡约 加载正确和错误角色文件后运行命令，核对诊断及权限上界。拒绝 允许项目角色替换自有角色并自动授权。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 11 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CAT-03。片 setup-1。功能点名 02.4，例名反查 02.4，场景 —。

**保留理由**　换进来的字里又有 $2 就再换一遍，或参数带引号、多个空白时切错。用 `every_role_key_has_a_reader` 锁住“各调 unread”的实际结果。与 `two_new_efforts_are_read` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 允许项目角色替换自有角色并自动授权 仍能过，重开此卡断言与实跑证据。

- 等 P15-B10。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-A09、P15-B12、P15-B17、P15-B28、P15-V13、P15-X06。
- [上游](../../tasks/p15-1-base.json#L1823) `parse_scalar`、`Role` ← P15-G02、`LayerDir` ← P15-B10、`overlay`、`regex`。直接使用者 P15-B12、P15-B17、P15-B20、P15-B28、P15-A01、P15-A09、P15-A21、P15-V13。
- 写集 owns `crates/agent-std/src/config/roles.rs`、`crates/agent-std/src/config/commands.rs`。tests `crates/agent-std/tests/base/config_roles.rs`、`crates/agent-std/tests/base/config_commands.rs`。fixtures `tests/data/keys/role.toml`。[change](../../tasks/p15-1-base.json#L1829) 0 项，[write](../../tasks/p15-1-base.json#L1830) 2 项。
- 整卡附项 [benign](../../tasks/p15-1-base.json#L1819) 1。[挑战 3](../../tasks/_p15-challenges.json#L50)。外环[主责 / by](goal-outer.md) 0 / 4。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-base.json#L1833) 1=1,11,4,2、2=3、3=5,6,7、4=8、5=9、6=10。[点名](../../tasks/p15-1-base.json#L1772) 1 `role_file_full_parse`、2 `every_role_key_has_a_reader`、3 `role_file_errors_table`、4 `role_tools_patterns_accepted`、5 `seven_builtin_roles`、6 `own_role_beats_builtin`、7 `project_role_cannot_replace_yours`、8 `command_expansion_table`、9 `command_name_and_label`、10 `command_file_cannot_grant`、11 `two_new_efforts_are_read`。
- —。红 `cargo nextest run -p agent-std --features testkit --test base config_roles:: config_commands::`。绿 同命令。

### P15-B17

**命令行变薄、一次性调用** · 批 1 · 无 kind · L · 18 轮 · 选控复 · [原件 L1841](../../tasks/p15-1-base.json#L1841) · 原批 1

- 设计 [模块 4.7](10-modules.md#L170)，[读](../../tasks/p15-1-base.json#L1853) `base-13-1`、`base-13-2`、`base-2-1`、`base-1-1`、`00-10-1`。第 13.1、13.2 节，B-7。--pack 归 P15-B25。
- 卡约 相同请求编号在崩溃后重试，核对一次副作用与完整结果文件。拒绝 写出半份结果即标为完成。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 14，例 [open.rs](../../../crates/agent-cli/src/open.rs)。测试 23 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) BASE-02、BASE-03、BASE-05、BASE-16。片 chat-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　十样全写时对。只写几样、或两边都写时漏掉一样，或让文件压过命令行。用 `result_file_is_never_half_written` 锁住“①新内容写到临时文件、改名前杀掉进程 ②改名后杀掉”的实际结果。与 `old_session_table_unchanged` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 写出半份结果即标为完成 仍能过，重开此卡断言与实跑证据。

- 等 P15-B12、P15-B13、P15-B16、P15-B20、P15-F05、P15-P09。隐式等 P15-G01、P15-G02、P15-G03、P15-G04、P15-X03、P15-X34。解锁 P15-B19、P15-B25、P15-B33、P15-B37、P15-D43、P15-X06。
- [上游](../../tasks/p15-1-base.json#L1954) `current` ← P15-B13、`diff` ← P15-P09、`replace_file` ← P15-G02、`schema` ← P15-F05、`intro` ← P15-B16、`close` ← P15-B01。直接使用者 P15-B37、P15-B33、P15-S28。
- 写集 owns `crates/agent-cli/src/job.rs`。edits [完整 14 路径](../../tasks/p15-1-base.json#L1849)。tests `crates/agent-cli/tests/base/job.rs`。[change](../../tasks/p15-1-base.json#L1961) 14 项，[write](../../tasks/p15-1-base.json#L1976) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-base.json#L1950) 3、[evidence](../../tasks/p15-1-base.json#L1951) 1。[挑战 5](../../tasks/_p15-challenges.json#L51)。外环[主责 / by](goal-outer.md) 0 / 6。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-base.json#L1978) 1=21,20,17、2=1,2,3、3=4,5,6,7、4=8,9,10,11、5=12,13、6=14,18,19、7=22,23、8=16、9=15。[点名](../../tasks/p15-1-base.json#L1854) 1 `job_file_equals_flags`、2 `flags_beat_job_file`、3 `prompt_from_stdin`、4 `result_written_on_failure`、5 `result_file_is_never_half_written`、6 `result_lists_artifacts`、7 `changed_is_null_when_nobody_kept_track`、8 `request_id_twice_runs_once`、9 `bad_request_id_is_refused`、10 `kill_then_same_command_continues`、11 `chat_home_is_kept_under_its_own_id`、12 `decide_partial_refused`、13 `decide_mixed`、14 `schema_retry_once`、15 `last_event_reaches_extension_before_exit`、16 `refresh_and_missing_extension`、17 `old_session_table_unchanged` ✓、18 `exit_codes_unchanged`、19 `json_stream_unchanged`、20 `upgrade_notice_printed_once`、21 `plan_notes_go_to_stderr_first`、22 `role_text_is_the_first_block`、23 `another_role_on_resume_reaches_the_model`。
- linux、macos、windows。红 `cargo nextest run -p agent-cli --test open --test a2_stop_resume --test a6_mcp_and_extension --test a3_approval_restart --test a4_parallel_reads_one_file --test a5_kill_mid_batch --test run_oneshot --test interactive --test os_interactive_signals && cargo nextest run -p agent-cli --test base job::`。绿 同命令。

### P15-B18

**全列、删除、抹正文** · 批 1 · 无 kind · M · 14 轮 · 删控复 · [原件 L1990](../../tasks/p15-1-base.json#L1990) · 原批 1

- 设计 [模块 4.8](10-modules.md#L194)，[读](../../tasks/p15-1-base.json#L2002) `base-12-2`、`00-9`、`base-14-2`。第 12.2 节的 Store 三个方法。
- 卡约 抹除后重开并检查摘要、共享内容及其他会话仍可用。拒绝 删除共享文件导致未抹除的会话无法回放。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 3，例 [jsonl.rs](../../../crates/agent-std/src/store/jsonl.rs)。测试 11 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) BASE-15。片 session-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　只抹了正文，同一句还留在思考块、嵌套的参数、第二份摘要或没人引用的内容文件里。用 `delete_crash_points` 锁住“①删完一个内容文件后断电 ②内容目录删完、日志删前断电 ③日志删后、清锁文件前断电。各自再 delete 一次”的实际结果。与 `erased_session_still_opens` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 删除共享文件导致未抹除的会话无法回放 仍能过，重开此卡断言与实跑证据。

- 等 —。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-B53、P15-D30、P15-M13、P15-N09、P15-P15、P15-X06。
- [上游](../../tasks/p15-1-base.json#L2054) `lock`、`scan`、`replace_file` ← P15-G02、`Gone`。直接使用者 P15-B53、P15-D30、P15-P15、P15-B28、P15-B35、P15-B55、P15-B56、P15-N07、P15-N08、P15-N09。
- 写集 edits `crates/agent-std/src/store/jsonl.rs`、`crates/agent-std/src/store/jsonl_log.rs`、`crates/agent-std/src/store/jsonl_blobs.rs`。tests `crates/agent-std/tests/base/store_erase.rs`。[change](../../tasks/p15-1-base.json#L2059) 3 项，[write](../../tasks/p15-1-base.json#L2063) 0 项。
- 整卡附项 [benign](../../tasks/p15-1-base.json#L2051) 1。[挑战 4](../../tasks/_p15-challenges.json#L52)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-base.json#L2064) 1=1、2=2、3=3,4,5、4=6,7,9、5=8,10、6=11。[点名](../../tasks/p15-1-base.json#L2003) 1 `list_shows_bad_separately`、2 `default_store_methods` ✓、3 `delete_removes_session`、4 `delete_locked_refused`、5 `delete_crash_points`、6 `erase_keeps_structure`、7 `erase_covers_summary`、8 `shared_blob_is_kept`、9 `erase_locked_or_unknown`、10 `erase_crash_points`、11 `erased_session_still_opens`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test base store_erase::`。绿 同命令。

### P15-B19

**会话列表、doctor 改用装配** · 批 1 · 无 kind · M · 22 轮 · 删控复 · [原件 L2149](../../tasks/p15-1-base.json#L2149) · 原批 1

- 设计 [模块 4.8](10-modules.md#L194)，[读](../../tasks/p15-1-base.json#L2161) `base-12-1`、`base-12-2`、`base-13-2`、`base-6-4`、`base-13-4`。openagent session 命令（B-159、B-167、B-224）、旧会话去哪个存储找（B-152、B-153）、B-59、B-72d、B-166。会话列表的函数在 P15-B53。runner.md R-218 里不开的那半。
- 卡约 同一项目从会话命令、后台、诊断核对配置摘要及实际存储位置。拒绝 按当前默认存储删除同号旧会话。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 3，例 [run.rs](../../../crates/agent-cli/src/run.rs)。测试 14 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) BASE-15。片 chat-1。功能点名 —，例名反查 02.1、10.1、12.3，场景 —。

**保留理由**　session fork 抄到一半断电，留下一个打得开、却少了后半段的新会话。用 `doctor_uses_same_problems` 锁住“openagent doctor，再 openagent -p hi”的实际结果。与 `chats_and_copies_open_without_the_gateway` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 按当前默认存储删除同号旧会话 仍能过，重开此卡断言与实跑证据。

- 等 P15-B15、P15-B17、P15-B38、P15-B53、P15-R22、P15-R37。隐式等 P15-G01、P15-G02、P15-G03、P15-G04、P15-X33。解锁 P15-B26、P15-B29、P15-B34、P15-D32、P15-D43、P15-X06、P15-X09、P15-X21、P15-X27、P15-X30。
- [上游](../../tasks/p15-1-base.json#L2225) `list` ← P15-B53、`branch` ← P15-R22、`load` ← P15-B12、`Extra` ← P15-R37。直接使用者 —。
- 写集 owns `crates/agent-cli/src/cmd/session.rs`。edits `crates/agent-cli/src/run.rs`、`crates/agent-cli/src/doctor_config.rs`、`crates/agent-cli/src/doctor.rs`。tests `crates/agent-cli/tests/base/session_cmd.rs`。[change](../../tasks/p15-1-base.json#L2230) 3 项，[write](../../tasks/p15-1-base.json#L2234) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-base.json#L2245) 1、[evidence](../../tasks/p15-1-base.json#L2222) 1。[挑战 4](../../tasks/_p15-challenges.json#L53)。外环[主责 / by](goal-outer.md) 0 / 22。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-base.json#L2236) 1=5,6、2=7、3=3,4,10、4=12,14、5=2,13,1、6=8,9,11。[点名](../../tasks/p15-1-base.json#L2162) 1 `cli_gateway_doctor_same_digest`、2 `doctor_uses_same_problems`、3 `store_name_from_config`、4 `old_session_found_in_its_own_store`、5 `session_list_prints_title_state_cost_source`、6 `session_delete_and_export`、7 `typed_lines_go_with_the_session`、8 `session_fork_makes_a_copy`、9 `session_fork_refused`、10 `a_step_of_a_task_is_not_opened_here`、11 `chats_and_copies_open_without_the_gateway`、12 `main_with_runs_like_main`、13 `doctor_reports_secret_state`、14 `real_program_is_its_own_helper`。
- linux、macos、windows。红 `cargo nextest run -p agent-cli --test base session_cmd::`。绿 同命令。

### P15-B20

**提示词拆分** · 批 1 · 无 kind · S · 16 轮 · 选删组 · [原件 L2246](../../tasks/p15-1-base.json#L2246) · 批 1 放行前确认，原卡交付

- 设计 [模块 4.6](10-modules.md#L156)，[读](../../tasks/p15-1-base.json#L2258) `base-11`、`base-2-1`、`route-3-1`、`route-9-2`、`00-11`。第 11 节（B-222 只放前一句）。
- 卡约 切换角色和项目后核对模型实收提示的规约、工具名与预算。拒绝 非仓库写作任务仍加载编程指令。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 5，例 [system.md](../../../crates/agent-std/prompts/system.md)。测试 10 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) BASE-13。片 setup-1。功能点名 08.2，例名反查 08.2，场景 —。

**沿用新线**　原约　旧快照只写 merge-config。#510 已改 evidence 和 notes。拟改 evidence、notes。保留新三条线和 outside_paths 原始轨迹，禁止按旧说明删线。理由与反例　总平均过仍可能损坏基本题，或脚本文件被误删。
**验收差异**　`review_b20_evidence`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。逐题 12×3 全过、20×3 不低于同轮原提示、merge-config 十次均值不高于 6 且至少 10 次调用的最多一次。无授权标未跑，禁止用假模型判真线。取证 `crates/agent-std/tests/base/prompts_split.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-B03、P15-B11、P15-B12。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-B17、P15-M39、P15-X06。
- [上游](../../tasks/p15-1-base.json#L2312) `prompt` ← P15-B03、`coding` ← P15-B16、`builtin`、`三份正文逐字照抄。没批真模型的钱，照 B-150 只拆分的那一份`。直接使用者 —。
- 写集 owns `crates/agent-std/prompts/coding.md`、`crates/agent-std/prompts/general.md`。edits `crates/agent-std/prompts/system.md`、`crates/agent-std/prompts/tools/bash.md`、`crates/agent-std/src/setup/plan.rs`、`crates/agent-std/src/setup/dirs.rs`、`crates/agent-std/src/config/prompts.rs`、`crates/agent-std/tests/config_prompts.rs`、`docs/04-spec/06-registry-config.md`。tests `crates/agent-std/tests/base/prompts_split.rs`。[change](../../tasks/p15-1-base.json#L2317) 7 项，[write](../../tasks/p15-1-base.json#L2325) 2 项。
- 整卡附项 [evidence](../../tasks/p15-1-base.json#L2302) 6。[挑战 3](../../tasks/_p15-challenges.json#L54)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-base.json#L2328) 1=1,6,4、2=2,3、3=8,9,5、4=7、5=10。[点名](../../tasks/p15-1-base.json#L2259) 1 `prompt_by_role`、2 `prompt_auto_git`、3 `prompt_none`、4 `prompt_user_override`、5 `old_lines_are_verbatim` ✓、6 `prompt_has_no_cleanup_words`、7 `bash_says_there_is_no_terminal`、8 `shared_paragraphs_are_copied`、9 `prompt_names_only_tools_it_has`、10 `prompt_token_budget`。
- —。红 `cargo nextest run -p agent-std --features testkit --test config_prompts && cargo nextest run -p agent-std --features testkit --test base prompts_split::`。绿 同命令。

### P15-B21

**包清单和检查** · 批 1 · 无 kind · L · 16 轮 · 扩选替删组控 · [原件 L2337](../../tasks/p15-1-base.json#L2337) · 原批 1

- 设计 [模块 4.4](10-modules.md#L123)，[读](../../tasks/p15-1-base.json#L2349) `base-9-1`、`base-9-2`、`base-9-3`、`base-9-4`、`00-5-4`。第 9.1 节，B-98 和 B-203 的查、B-100（不含 --run）、B-113 到 B-115。connections/ 里没写 class 的、known、&#91;data&#93; keys。&#91;needs&#93; setup 里 place = "host" 的写法（B-182）、currency（B-183）。&#91;&#91;tool&#93;&#93; net、&#91;limits&#93; 在哪管用的提醒、timeout_ms 取小的（B-231）。B-122 那句提醒。B-288 里包那张表。B-298 的 gives。B-111 的那句提醒。
- 卡约 静态检查包时列出能力、未满足条件和权限，全程无进程启动。拒绝 为识别命令能力而先执行安装脚本。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 28 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) PAK-01、CAT-07、CAT-08。片 setup-1。功能点名 02.2、20.3，例名反查 02.2，场景 —。

**保留理由**　键的类型写错时悄悄当没写，权限、上限就这样丢了，或者报错不说是哪个键。用 `missing_required_field_table` 锁住“各 check 一次”的实际结果。与 `unknown_key_only_warns` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 为识别命令能力而先执行安装脚本 仍能过，重开此卡断言与实跑证据。

- 等 P15-B10。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-B22、P15-B48、P15-X06。
- [上游](../../tasks/p15-1-base.json#L2470) `toml`、`semver`、`Problem` ← P15-B10、`real_path`、`manifest` ← P15-G02。直接使用者 P15-B22、P15-B23、P15-B25、P15-B48、P15-V02、P15-B27、P15-T35、P15-T23、P15-D34、P15-T26、P15-N27。
- 写集 owns `crates/agent-std/src/setup/packs/manifest.rs`、`crates/agent-std/src/setup/packs/check.rs`。tests `crates/agent-std/tests/base/packs_check.rs`。fixtures `tests/data/keys/pack.toml`。[change](../../tasks/p15-1-base.json#L2476) 0 项，[write](../../tasks/p15-1-base.json#L2477) 2 项。
- 整卡附项 [benign](../../tasks/p15-1-base.json#L2466) 1。[挑战 4](../../tasks/_p15-challenges.json#L55)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-base.json#L2480) 1=1,2,13,10、2=3,19,4,5、3=7,9,8、4=6、5=15,14,16,18,17、6=12,11,27,28、7=20,21、8=24,22,23,26、9=25。[点名](../../tasks/p15-1-base.json#L2350) 1 `four_line_pack_is_valid`、2 `missing_required_field_table`、3 `full_manifest_reads_every_key`、4 `every_key_has_a_reader`、5 `unknown_error_kind_is_refused`、6 `check_runs_nothing`、7 `check_finds_each_problem`、8 `python3_under_another_name_is_enough`、9 `semver_ranges_table`、10 `must_understand_unknown_refused`、11 `shipped_config_toml_is_not_read`、12 `missing_test_material_is_a_reminder`、13 `unknown_key_only_warns`、14 `secret_outside_the_list_is_reported`、15 `connection_write_without_class_refused`、16 `tool_known_key_is_read`、17 `tool_that_does_not_say_its_files_is_mentioned`、18 `tool_currency_key_is_read`、19 `setup_entry_can_ask_for_the_host`、20 `dropped_data_key_is_mentioned`、21 `taken_short_name_is_mentioned`、22 `gives_lists_everything_the_pack_can_do`、23 `commands_that_hold_keys_count_as_outside`、24 `new_sections_are_read`、25 `writer_is_warned_before_you_are`、26 `service_with_a_key_on_a_port_is_mentioned`、27 `install_hints_do_not_block_enabling`、28 `limits_that_need_a_container_are_mentioned`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test base packs_check::`。绿 同命令。

### P15-B22

**包的装、升级、回退、删** · 批 1 · 无 kind · L · 19 轮 · 扩选替删组控 · [原件 L2491](../../tasks/p15-1-base.json#L2491) · 另审，若采纳在原批骨架前定兼容面，批 1

- 设计 [模块 4.4](10-modules.md#L123)，[读](../../tasks/p15-1-base.json#L2503) `base-9-2`、`base-9-6`、`base-9-1`、`tools-7`、`base-9-3`。B-101 到 B-109（B-107 的读目录在内，B-108 只管文件）、B-114 记进锁文件、B-122、B-182（含隔离外跑的那种）。packs::on、packs::ready。B-111、B-112 的归谁、改名在启用时记进 names。
- 卡约 扩权升级经差异批准后切换版本，任一写入点中断均能恢复一致状态。拒绝 升级前沿用旧授权直接启用新增网络能力。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 30 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) PAK-02、PAK-10。片 setup-1。功能点名 02.5，例名反查 —，场景 PT17。

**另审增量**　原约　remove_with_dependents 检查包依赖，same_version_different_content 允许显式 --replace，rollback_no_prompt 保留回退。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。严格绑定下在变更前按包实际来源和内容列出受影响引用，分清直接依赖和只提示的配置。替换不能原地覆盖仍在用的旧内容，保留原件或先拒绝该次替换。强删后不可换同名依赖顶上。理由与反例　同版本不同内容会破坏旧快照和已批动作的对应关系，依赖检查也不能靠短名。
**验收差异**　`review_b22_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。任务占用 v1，替换为同号不同内容，旧任务看到原件或可解释阻塞。另包同名不受影响。普通删除有依赖时仍拒绝，强制删除后依赖方零调用，重启不改归属。取证 `crates/agent-std/tests/base/packs_store.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-B21、P15-P04。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-B23、P15-B27、P15-B41、P15-D04、P15-D13、P15-S08、P15-X06、P15-X21、P15-X42。
- [上游](../../tasks/p15-1-base.json#L2632) `check` ← P15-B21、`replace_file` ← P15-G02、`rename_replace`、`revoke` ← P15-P04、`config.lock 排队。它不改名、不删`、`sha2`、`copy_held` ← P15-G02。直接使用者 P15-B23、P15-B25、P15-S08、P15-B26、P15-B27、P15-B41、P15-B42、P15-B45、P15-D04、P15-T35、P15-T32、P15-T27、P15-S22、P15-N21。
- 写集 owns `crates/agent-std/src/setup/packs/store.rs`、`crates/agent-std/src/setup/packs/lock.rs`。tests `crates/agent-std/tests/base/packs_store.rs`。[change](../../tasks/p15-1-base.json#L2640) 0 项，[write](../../tasks/p15-1-base.json#L2641) 2 项。
- 整卡附项 [benign](../../tasks/p15-1-base.json#L2628) 2、[evidence](../../tasks/p15-1-base.json#L2629) 1。[挑战 6](../../tasks/_p15-challenges.json#L56)。外环[主责 / by](goal-outer.md) 0 / 12。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-base.json#L2644) 1=4,5、2=1,6,20,21、3=7,8,10,11,28,9、4=12,13,14,15,16、5=22,17、6=18,19、7=23,29,2,3,27、8=24,26,25、9=30。[点名](../../tasks/p15-1-base.json#L2504) 1 `add_enable_use_remove`、2 `clashing_tool_name_is_written_at_enable`、3 `second_pack_does_not_take_the_short_name`、4 `tree_hash_is_stable`、5 `size_limits`、6 `crash_table`、7 `asks_once_with_the_whole_list`、8 `answers_one_by_one_are_kept`、9 `same_kind_is_said_on_one_line`、10 `unenforceable_limits_are_said`、11 `no_terminal_installs_without_enabling`、12 `upgrade_more_permission_asks_only_diff`、13 `upgrade_asks_about_a_key_a_hook_or_a_setup`、14 `upgrade_same_permission_is_silent`、15 `rollback_no_prompt`、16 `same_version_different_content`、17 `pack_flag_does_not_install`、18 `remove_keeps_data_unless_purge`、19 `remove_with_dependents`、20 `sha256_mismatch_installs_nothing`、21 `two_adds_at_once_both_land`、22 `changed_pack_does_not_block_others`、23 `official_pack_enabled_by_name`、24 `setup_runs_once`、25 `two_at_once_prepare_once`、26 `host_setup_needs_consent`、27 `signature_is_reserved_not_checked`、28 `skill_only_pack_no_prompt`、29 `ignored_host_version_is_remembered_per_version`、30 `list_carries_the_example_line`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test base packs_store::`。绿 同命令。

### P15-B23

**包接进装配、改名、run 工具** · 批 1 · 无 kind · L · 20 轮 · 扩选替删组控 · [原件 L2655](../../tasks/p15-1-base.json#L2655) · 原批 1

- 设计 [模块 4.4](10-modules.md#L123)，[读](../../tasks/p15-1-base.json#L2667) `base-9-1`、`base-9-2`、`base-9-3`、`base-9-6`、`box-2-4`。B-97、B-98 的换、B-100 的 --run、B-104、B-110 到 B-112、B-181、B-182 里第一次用到再补跑、B-183、B-203、B-212，only_in。OA_IDENTITY、OA_SCOPES、B-231。
- 卡约 同名工具按包稳定解析，撤销其中一个包后旧会话仍能用另一个。拒绝 同名工具共享授权导致被停用工具仍可运行。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [mod.rs](../../../crates/agent-std/src/ext/mcp/mod.rs)。测试 30 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) PAK-02、CAT-07。片 setup-1。功能点名 02.2，例名反查 —，场景 SB03。

**只补验收**　原约　partial_grant_hides_tool 测装配，disable_hits_open_session 测整包停用，B-110 还要求少给权限立即生效。建议补入 cases 和对应施工组。另测活跃包单独收回一项 granted，在原会话下一次调用及批准后的再查都使用实际包和当前授权，不等重开。理由与反例　整包仍启用时，只查 active 会让已撤单项继续运行。
**验收差异**　`review_b23_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。包 p 的联网工具等批准，本地工具不需联网。收回 net 再批准，联网进程和请求均零，本地工具与另一包同类工具仍成功。重开后只缺该项。取证 `crates/agent-std/tests/base/packs_layer.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-B12、P15-B14、P15-B22、P15-B48、P15-E07、P15-P04。隐式等 P15-G01、P15-G02、P15-G03、P15-G04、P15-X32。解锁 P15-B25、P15-B26、P15-B29、P15-B42、P15-B47、P15-B49、P15-D11、P15-D44、P15-E27、P15-R26、P15-T12、P15-T15、P15-T18、P15-T21、P15-T23、P15-T27、P15-T32、P15-V02、P15-X06、P15-X27、P15-X42。
- [上游](../../tasks/p15-1-base.json#L2795) `on` ← P15-B22、`notes` ← P15-B21、`scopes` ← P15-P04、`assembly`、`secrets` ← P15-G02、`add_usage`。直接使用者 P15-X03、P15-P25、P15-T35、P15-T15、P15-T17、P15-T21。
- 写集 owns `crates/agent-std/src/setup/packs/layer.rs`、`crates/agent-std/src/setup/packs/run.rs`。edits `crates/agent-std/src/setup/load.rs`、`crates/agent-std/src/setup/off.rs`、`crates/agent-std/src/setup/build.rs`、`crates/agent-std/src/ext/mcp/mod.rs`。tests `crates/agent-std/tests/base/packs_layer.rs`。[change](../../tasks/p15-1-base.json#L2802) 4 项，[write](../../tasks/p15-1-base.json#L2807) 2 项。
- 整卡附项 [benign](../../tasks/p15-1-base.json#L2792) 3。[挑战 4](../../tasks/_p15-challenges.json#L57)。外环[主责 / by](goal-outer.md) 0 / 21。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-base.json#L2810) 1=1,2,23,3、2=14,8,19,9、3=20,27,4,29、4=5,6,18、5=7,30、6=10,11,12,13、7=24,25,26、8=21,22、9=15,28,16。组外 17。[点名](../../tasks/p15-1-base.json#L2668) 1 `run_tool_protocol`、2 `run_tool_uses_session_env`、3 `pack_timeout_caps_every_tool`、4 `effect_to_class_table`、5 `grant_only_narrows`、6 `partial_grant_hides_tool`、7 `disable_hits_open_session`、8 `two_packs_same_name`、9 `tool_name_clash_is_renamed_for_good`、10 `place_table`、11 `host_place_is_asked_separately`、12 `sandbox_cannot_change_the_browser_program`、13 `sandbox_cannot_read_browser_logins`、14 `only_in_limits_projects`、15 `waiting_setup_runs_at_first_use`、16 `check_run_only_runs_selftest`、17 `pack_config_toml_changes_nothing` ✓、18 `grant_missing_leaves_the_rest`、19 `own_name_beats_pack_silently`、20 `mcp_tool_keeps_server_description`、21 `role_identity_reaches_pack_server`、22 `pack_server_is_told_the_scopes`、23 `only_two_variables_are_replaced`、24 `unlisted_secret_blocks_only_that_item`、25 `listed_but_unsaved_secret_shows_missing`、26 `secret_you_gave_a_pack_server_works`、27 `config_only_replaces_and_plus_adds`、28 `missing_program_is_said_when_used`、29 `pack_data_level_goes_to_its_tools`、30 `pack_cost_limit_stops_its_tools`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test base packs_layer::`。绿 同命令。

### P15-B24

**技能补全** · 批 1 · 无 kind · M · 11 轮 · 选删组控 · [原件 L2822](../../tasks/p15-1-base.json#L2822) · 原批 1

- 设计 [模块 4.6](10-modules.md#L156)，[读](../../tasks/p15-1-base.json#L2834) `base-10-1`、`base-3-1`、`base-7-2`、`base-9-1`。第 10.1 节，含那 100 份样本和取样脚本、B-233。
- 卡约 技能列表按依赖和预算裁剪，核对省略数及按需读取正文。拒绝 首轮把所有技能正文一起发给模型。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 3，例 [skills.rs](../../../crates/agent-std/src/config/skills.rs)。测试 16 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) PAK-03。片 setup-1。功能点名 02.4，例名反查 02.4，场景 —。

**只补验收**　原约　skill_body_is_not_preloaded 和 disabled_skill_not_listed_but_kept 区分说明、正文与禁止模型自动选取。建议补入 cases 和对应施工组。补项目技能被移走后重新加载的用例，分清删源文件、停用、禁自动调用，保留原会话已读历史。理由与反例　停止推荐不能作为物理删除证明，正文也不授予工具权限。
**验收差异**　`review_b24_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。新建唯一技能，首轮有说明无正文，读一次能见正文。移走目录再加载，技能表与候选均无该项，旧记录仍在且无隐式工具执行。恢复文件后重新出现。取证 `crates/agent-std/tests/base/skills_full.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-B04、P15-B10、P15-B15、P15-M10。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-B13、P15-B14、P15-B28、P15-B42、P15-X06。
- [上游](../../tasks/p15-1-base.json#L2907) `parse_frontmatter`、`instructions` ← P15-M10、`scan_skill_dir`、`100 份公开样本，连标准读法的结果一起进仓库`。直接使用者 P15-B13。
- 写集 edits `crates/agent-std/src/config/skills.rs`、`crates/agent-std/src/ext/skills.rs`、`crates/agent-std/src/config/loader.rs`。tests `crates/agent-std/tests/base/skills_full.rs`。fixtures `tests/data/skills100/`。[change](../../tasks/p15-1-base.json#L2912) 3 项，[write](../../tasks/p15-1-base.json#L2916) 0 项。
- 整卡附项 [benign](../../tasks/p15-1-base.json#L2903) 3。[挑战 6](../../tasks/_p15-challenges.json#L58)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-base.json#L2917) 1=2、2=1、3=16,15、4=3,7,10、5=8,9,5、6=6,4、7=11,12,13,14。[点名](../../tasks/p15-1-base.json#L2835) 1 `skill_metadata_parse`、2 `multi_line_value_is_joined`、3 `disabled_skill_not_listed_but_kept`、4 `skill_body_is_not_preloaded` ✓、5 `model_is_told_where_a_new_skill_goes`、6 `skill_list_truncated_with_count`、7 `skill_missing_bin_reported`、8 `skill_missing_an_account_says_how_to_add_it`、9 `skill_with_everything_in_place_is_listed`、10 `name_folder_mismatch` ✓、11 `allowed_tools_changes_nothing` ✓、12 `subdir_agents_md_loaded_once` ✓、13 `instructions_come_back_after_compaction` ✓、14 `large_instructions_are_cut` ✓、15 `skill_unknown_key_loads` ✓、16 `hundred_public_skills_parse`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test base skills_full::`。绿 同命令。

### P15-B25

**pack 命令** · 批 1 · 无 kind · M · 22 轮 · 扩选替删组控 · [原件 L2927](../../tasks/p15-1-base.json#L2927) · 原批 1

- 设计 [模块 4.4](10-modules.md#L123)，[读](../../tasks/p15-1-base.json#L2939) `base-9-2`、`base-9-3`、`base-13-2`、`00-12`。B-103、B-105 的提示，B-111 的那一行，B-107 的 --pack 选项，B-114 的 --ignore-host-version。--json、--purge（两处都抹，早先普通卸载过的也抹得掉）。装包不用重启。B-108 里没有快照引用就删版本目录。pack check 先查清单（packs::check），再跑样本（verify/pack.rs 的 check_pack，verify.md V-72）。
- 卡约 终端升级及回退后核对锁、权限差异与新会话可见性。拒绝 非交互安装时默认同意全部新增授权。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 2，例 [args.rs](../../../crates/agent-cli/src/args.rs)。测试 20 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) PAK-01、PAK-02。片 chat-1。功能点名 02.5，例名反查 02.5，场景 PT17。

**只补验收**　原约　temporary_pack_for_one_run 验技能临时可见，P15-B22 的 pack_flag_does_not_install 只对比锁文件和目录。建议补入 cases 和对应施工组。补真实终端选择含执行能力的临时包，验证打印权限、只覆盖这次装配、命令结束后恢复安装来源，沿用 B-107 的本人同意语义。理由与反例　只测说明类技能看不出代码来源、权限提示和旧版本是否复原。
**验收差异**　`review_b25_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。已安装 p 返回 OLD，本人用 --pack 指向同名目录返回 NEW，提示列出所需权限。再次普通启动得到 OLD，锁文件与已安装树不变，没有第二份长期登记。取证 `crates/agent-cli/tests/base/pack_cmd.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-B17、P15-B23、P15-B38、P15-V02。隐式等 P15-G01、P15-G02、P15-G03、P15-G04、P15-X01、P15-X33、P15-X34。解锁 P15-B37、P15-B41、P15-B52、P15-D11、P15-D13、P15-D21、P15-D34、P15-D41、P15-D43、P15-D44、P15-R26、P15-T27、P15-X06、P15-X09、P15-X13、P15-X17、P15-X21、P15-X27、P15-X30、P15-X42。
- [上游](../../tasks/p15-1-base.json#L3028) `add` ← P15-B22、`check` ← P15-B21、`check_pack` ← P15-V02、`off` ← P15-B14、`gateway` ← P15-G02、`with` ← P15-B13、`clap`。直接使用者 P15-X27、P15-D04、P15-R26、P15-B52、P15-X42、P15-D34、P15-T27、P15-D41。
- 写集 owns `crates/agent-cli/src/cmd/pack.rs`。edits `crates/agent-cli/src/args.rs`、`crates/agent-cli/src/open.rs`、`crates/agent-std/src/setup/snap.rs`。tests `crates/agent-cli/tests/base/pack_cmd.rs`。[change](../../tasks/p15-1-base.json#L3036) 3 项，[write](../../tasks/p15-1-base.json#L3040) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-base.json#L3024) 3、[evidence](../../tasks/p15-1-base.json#L3025) 1。[挑战 5](../../tasks/_p15-challenges.json#L59)。外环[主责 / by](goal-outer.md) 0 / 73。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-base.json#L3042) 1=1,2,3,7,8,14,15、2=16,17,18,11,20、3=19、4=4、5=5、6=9,10,12,13、7=6。[点名](../../tasks/p15-1-base.json#L2940) 1 `add_prompt_text`、2 `taken_name_is_said_without_asking`、3 `pick_one_by_one_in_the_terminal`、4 `temporary_pack_for_one_run`、5 `pack_added_while_running_needs_no_restart`、6 `version_dirs_go_when_no_snapshot_needs_them`、7 `upgrade_prompt_shows_diff_only`、8 `json_never_prompts`、9 `purge_clears_dir_and_table`、10 `kept_data_can_be_erased_later`、11 `unknown_pack_name`、12 `purge_crash_then_again`、13 `disable_cut_in_the_middle_never_keeps_the_yes`、14 `skill_pack_installs_without_question`、15 `pack_for_one_project_only`、16 `check_json_output`、17 `pack_check_runs_the_samples_too`、18 `ignore_host_version_works`、19 `colon_names_go_to_the_off_list`、20 `disable_pin_rollback_from_the_command_line`。
- linux、macos、windows。红 `cargo nextest run -p agent-cli --test base pack_cmd::`。绿 同命令。

### P15-B33

**对话里收工、收后台消息、总停** · 批 1 · 无 kind · L · 23 轮 · 选控复 · [原件 L3052](../../tasks/p15-1-base.json#L3052) · 原批 1

- 设计 [模块 4.7](10-modules.md#L170)，[读](../../tasks/p15-1-base.json#L3064) `base-15-1`、`base-15-2`、`base-6-2`、`base-15-4`、`runner-7`。第 15.1、15.2 节。B-205。B-207 里给你看的那句。B-219 的对话和 -p。
- 卡约 普通聊天不连后台，后台来信在批准结束且入会话后才确认。拒绝 提前确认使断线后永久丢信。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 4，例 [interactive.rs](../../../crates/agent-cli/src/interactive.rs)。测试 18 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) BASE-16。片 chat-1。功能点名 —，例名反查 —，场景 —。

**校正原义**　原约　plain_chat_never_connects、B-189 与 R-102 枚举数量不齐。拟改下列指明的字段。保留六项输入，把 memory 对应行为在 R-102 补明。保持纯对话与确需 Gateway 的命令分流。理由与反例　仅查五条会漏一条意外拉起。
**验收差异**　`review_b33_contract`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。逐项执行原 plain_chat_never_connects，无需服务时 connect 次数 0。显式需后台的合法对照仍能连，启动依 S-37 组合另判。取证 `crates/agent-cli/tests/base/chat_settle.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-B17、P15-B38、P15-L02、P15-R15。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-S35、P15-X06。
- [上游](../../tasks/p15-1-base.json#L3145) `after_settle` ← P15-R15、`read_stops` ← P15-L02、`waker` ← P15-B38、`connect` ← P15-S03、`hook_error` ← P15-G02、`run_with` ← P15-B17。非前置引用 P15-S03 第一次用到后台功能才去连、去拉起。直接使用者 P15-S35。
- 写集 owns `crates/agent-cli/src/settle.rs`、`crates/agent-cli/src/mail.rs`。edits `crates/agent-cli/src/interactive.rs`、`crates/agent-cli/src/oneshot.rs`、`crates/agent-cli/src/feed.rs`、`crates/agent-cli/src/run.rs`。tests `crates/agent-cli/tests/base/chat_settle.rs`、`crates/agent-cli/tests/base/chat_mail.rs`、`crates/agent-cli/tests/base/chat_stop.rs`。[change](../../tasks/p15-1-base.json#L3152) 4 项，[write](../../tasks/p15-1-base.json#L3157) 2 项。
- 整卡附项 [benign](../../tasks/p15-1-base.json#L3141) 5、[evidence](../../tasks/p15-1-base.json#L3142) 1。[挑战 7](../../tasks/_p15-challenges.json#L67)。外环[主责 / by](goal-outer.md) 0 / 6。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-base.json#L3160) 1=1,2,13,14、2=11,7,8,15、3=16,6、4=3,4,12、5=5、6=9,18、7=10、8=17。[点名](../../tasks/p15-1-base.json#L3065) 1 `silent_stop_asks_once`、2 `oneshot_checks_before_stop`、3 `mail_arrives_at_prompt`、4 `mail_waits_for_approval`、5 `reconnect_after_lost_subscription`、6 `autostart_off_prints_hint`、7 `stop_all_cancels_within_a_second`、8 `draining_leaves_background_commands_and_names_them`、9 `stopped_loop_reads_like_plain_words`、10 `chat_says_what_it_has_cost`、11 `oneshot_refuses_while_stopped`、12 `mail_acked_after_reopen`、13 `answer_nudge_not_sent_twice`、14 `question_in_chat_is_not_nudged` ✓、15 `chat_goes_on_after_stop`、16 `plain_chat_never_connects` ✓、17 `prompt_does_not_wait_for_the_probe`、18 `project_file_notes_are_printed`。
- linux、macos、windows。红 `cargo nextest run -p agent-cli --test base chat_settle:: chat_mail:: chat_stop::`。绿 同命令。

### P15-B34

**批准菜单、/preset、工具行、价格可以不写** · 批 1 · 无 kind · L · 24 轮 · 选控复 · [原件 L3170](../../tasks/p15-1-base.json#L3170) · 原批 1

- 设计 [模块 4.7](10-modules.md#L170)，[读](../../tasks/p15-1-base.json#L3182) `base-15-3`、`base-15-4`、`act-5-3`、`act-3-2`、`base-14-2`。第 15.3 节（含 B-228 工具行）、B-195 和条目的 prompt。B-169 里压缩完那句。改 B-173 ③⑥⑨ 的断言。
- 卡约 批准菜单编辑参数后核对实际调用、授权范围和费用展示。拒绝 修改参数后仍执行修改前的命令。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 13，例 [interactive.rs](../../../crates/agent-cli/src/interactive.rs)。测试 26 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) BASE-05、BASE-16。片 chat-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　工具行只认样例里的 path、command。几个键都有时挑错，汉字、控制字符截坏。用 `grant_saved_crash_before_approve` 锁住“①grants.toml 改名前断电 ②改名后、Resumed 落盘前断电。重开”的实际结果。与 `y_still_means_once` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 修改参数后仍执行修改前的命令 仍能过，重开此卡断言与实跑证据。

- 等 P15-B19、P15-B38、P15-M01、P15-M13、P15-P04、P15-P06、P15-P07。隐式等 P15-G01、P15-G02、P15-G03、P15-G04、P15-X32。解锁 P15-B28、P15-B44、P15-C30、P15-X06。
- [上游](../../tasks/p15-1-base.json#L3295) `picked` ← P15-P07、`add` ← P15-P04、`compact` ← P15-M13、`ask` ← P15-B38、`one_line`、`preset` ← P15-P06。直接使用者 P15-B28、P15-B44、P15-C30、P15-P20。
- 写集 owns `crates/agent-cli/src/menu.rs`、`crates/agent-cli/src/switch.rs`。edits [完整 13 路径](../../tasks/p15-1-base.json#L3178)。tests `crates/agent-cli/tests/base/approve_menu.rs`、`crates/agent-std/tests/base/price_optional.rs`。[change](../../tasks/p15-1-base.json#L3302) 13 项，[write](../../tasks/p15-1-base.json#L3316) 2 项。
- 整卡附项 [benign](../../tasks/p15-1-base.json#L3291) 5、[evidence](../../tasks/p15-1-base.json#L3292) 1。[挑战 4](../../tasks/_p15-challenges.json#L68)。外环[主责 / by](goal-outer.md) 0 / 4。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-base.json#L3319) 1=24,9、2=13,12,22,21,14,15、3=17,18,23,19、4=16、5=2,20、6=1,3,7,8、7=4,6,5、8=25,26、9=10,11。[点名](../../tasks/p15-1-base.json#L3183) 1 `menu_flow_choice_saves_grant`、2 `menu_without_ask_record`、3 `batch_is_answered_together`、4 `edit_runs_changed_args`、5 `v_shows_the_whole_text`、6 `bad_edit_asks_again`、7 `grant_write_fails_approves_once`、8 `grant_saved_crash_before_approve`、9 `deny_mode_says_how`、10 `preset_switch_keeps_history`、11 `preset_same_env_does_not_reopen`、12 `cloud_model_without_key_is_error` ✓、13 `entry_prompt_too_long_is_named`、14 `cost_shows_the_model_that_answered`、15 `reported_cost_is_shown_without_a_price`、16 `compaction_says_before_and_after`、17 `tool_line_is_readable`、18 `slow_and_failed_calls_say_so`、19 `what_was_saved_is_printed_whole`、20 `y_still_means_once` ✓、21 `all_zero_price_is_free` ✓、22 `unknown_price_model_runs`、23 `json_output_is_unchanged` ✓、24 `ask_deny_from_config_and_overrides`、25 `twelve_invitations_are_one_answer`、26 `all_at_once_shows_every_command_in_full`。
- linux、macos、windows。红 `cargo nextest run -p agent-cli --test open --test print --test run_oneshot --test feed --test oneshot --test interactive --test os_interactive_signals && cargo nextest run -p agent-cli --test base approve_menu:: && cargo nextest run -p agent-std --features testkit --test base price_optional:: && cargo nextest run -p agent-runtime --features testkit --test exec_gate --test runtime`。绿 同命令。

### P15-B36

**密钥，遮盖、隐藏输入、secret 命令** · 批 1 · 无 kind · M · 20 轮 · 删控复 · [原件 L1465](../../tasks/p15-1-base.json#L1465) · 原批 1

- 设计 [模块 4.3](10-modules.md#L108)，[读](../../tasks/p15-1-base.json#L1477) `base-8`、`base-4`、`base-15-4`、`act-7`。第 8 节的 B-87、B-91、B-180，B-37 的 mask 和 unmask 真实现，B-197 的 read_hidden。
- 卡约 隐藏输入并取用密钥，核对终端、日志无真值而目标文件准确还原。拒绝 把外来文本中的同名记号也还原为密钥。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 14 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ACT-06、BASE-14。片 setup-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　一把钥匙是另一把的开头、或互相包含时，留下半截真值，或换不回原样。用 `secret_never_in_error` 锁住“各触发一次，收集错误文字和诊断”的实际结果。与 `short_or_unused_values_stay_plain` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 把外来文本中的同名记号也还原为密钥 仍能过，重开此卡断言与实跑证据。

- 等 P15-B06、P15-B15、P15-T01。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-B27、P15-B31、P15-B37、P15-D13、P15-D43、P15-L15、P15-M29、P15-R18、P15-S08、P15-S33、P15-T31、P15-X06、P15-X09、P15-X17、P15-X21。
- [上游](../../tasks/p15-1-base.json#L1542) `Vault` ← P15-B15、`restores_secrets` ← P15-B06、`crossterm`、`sha2`、`spawn`、`钥匙串只当一条普通命令`。直接使用者 P15-B37、P15-S08、P15-L15、P15-B27、P15-T31、P15-M29、P15-B31、P15-B55、P15-B40、P15-N18。
- 写集 owns `crates/agent-std/src/setup/secret_mask.rs`、`crates/agent-cli/src/os_hidden.rs`、`crates/agent-cli/src/cmd/secret.rs`。edits `crates/agent-std/src/setup/secrets.rs`。tests `crates/agent-std/tests/base/secret_mask.rs`、`crates/agent-cli/tests/base/os_hidden.rs`、`crates/agent-cli/tests/base/cmd_secret.rs`。[change](../../tasks/p15-1-base.json#L1549) 1 项，[write](../../tasks/p15-1-base.json#L1551) 3 项。
- 整卡附项 [benign](../../tasks/p15-1-base.json#L1538) 2、[evidence](../../tasks/p15-1-base.json#L1539) 1。[挑战 4](../../tasks/_p15-challenges.json#L70)。外环[主责 / by](goal-outer.md) 0 / 20。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-base.json#L1555) 1=11,1,2、2=10,14、3=4,5,12、4=13,7,3,6、5=8,9。[点名](../../tasks/p15-1-base.json#L1478) 1 `secret_names_in_markers`、2 `hidden_token_masked_everywhere`、3 `secret_never_in_error`、4 `secret_set_reads_stdin_not_args`、5 `secret_set_records_the_project`、6 `keychain_reference`、7 `remove_lists_users_and_removes`、8 `hidden_input_not_echoed`、9 `hidden_input_from_pipe`、10 `marker_is_restored_exactly`、11 `short_or_unused_values_stay_plain`、12 `host_and_expiry_can_be_set_and_changed`、13 `secret_list_shows_no_value`、14 `write_and_edit_put_the_real_key_back`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test base secret_mask:: && cargo nextest run -p agent-cli --test base os_hidden:: cmd_secret::`。绿 同命令。

### P15-B37

**命令行认得自己是谁起的** · 批 1 · 无 kind · M · 24 轮 · 选控复 · [原件 L1563](../../tasks/p15-1-base.json#L1563) · 另审，若采纳在原批骨架前定兼容面，批 1

- 设计 [模块 4.7](10-modules.md#L170)，[读](../../tasks/p15-1-base.json#L1575) `base-13-2`、`00-7`、`runner-3-1`、`act-4-1`、`00-12`。B-186、B-201。openagent config get/set/undo/trust。
- 卡约 分别从本人终端和会话启动命令行，核对审批待办和调用身份。拒绝 把会话子进程当用户直接批准。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [run.rs](../../../crates/agent-cli/src/run.rs)。测试 9 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ACT-01、BASE-16、CAT-03。片 chat-1。功能点名 —，例名反查 —，场景 —。

**另审增量**　原约　session_shell_pending_says_ask 管 pack enable，daemon_and_new_chat_drop_the_variables 允许子命令新开会话。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。B-201 旧用法保留。严格宿主不得让模型启动的子进程借 --pack、--yes 或新会话取得管理权限。管理通道由宿主认证并在隔离层排除凭据，不能靠环境变量识别本人。理由与反例　--pack 在本人终端等于同意，去掉变量或换启动方式就能破坏单靠命令行标记的假设。
**验收差异**　`review_b37_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。本人显式临时加载可用。同一动作从严格会话、嵌套进程和去掉身份变量的子进程发起，均无新授权、包进程和管理写入。无法隔离时拒给该会话任意宿主执行权。取证 `crates/agent-cli/tests/base/who.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-B17、P15-B25、P15-B36、P15-L16、P15-P10、P15-R24。隐式等 P15-G01、P15-G02、P15-G03、P15-G04、P15-X34。解锁 P15-B46、P15-R25、P15-X06、P15-X21、P15-X30。
- [上游](../../tasks/p15-1-base.json#L1620) `By` ← P15-G04、`undo` ← P15-B13、`connect` ← P15-S03、`secret` ← P15-B36、`run_with` ← P15-B17。直接使用者 P15-B46、P15-R25、P15-A14。
- 写集 owns `crates/agent-cli/src/who.rs`、`crates/agent-cli/src/cmd/config.rs`。edits `crates/agent-cli/src/run.rs`。tests `crates/agent-cli/tests/base/who.rs`。[change](../../tasks/p15-1-base.json#L1626) 1 项，[write](../../tasks/p15-1-base.json#L1628) 2 项。
- 整卡附项 [benign](../../tasks/p15-1-base.json#L1616) 2、[evidence](../../tasks/p15-1-base.json#L1617) 1。[挑战 3](../../tasks/_p15-challenges.json#L71)。外环[主责 / by](goal-outer.md) 0 / 7。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-base.json#L1631) 1=8,9,6、2=1,7、3=2、4=3,4、5=5。[点名](../../tasks/p15-1-base.json#L1576) 1 `sandbox_shell_told_to_use_tool`、2 `session_shell_acts_as_the_session`、3 `session_shell_pending_says_ask`、4 `session_shell_denied_says_how`、5 `daemon_and_new_chat_drop_the_variables`、6 `own_terminal_is_the_user`、7 `sandbox_shell_can_still_list` ✓、8 `config_get_set_undo`、9 `config_trust_shows_before_it_asks`。
- linux、macos、windows。红 `cargo nextest run -p agent-cli --test base who::`。绿 同命令。

### P15-B38

**对话的输入行** · 批 1 · 无 kind · L · 18 轮 · 选控复 · [原件 L1639](../../tasks/p15-1-base.json#L1639) · 原批 1

- 设计 [模块 4.7](10-modules.md#L170)，[读](../../tasks/p15-1-base.json#L1651) `base-13-4`、`base-15-2`、`base-13-3`。第 13.4 节（B-206、B-213、B-214、B-252、B-253）。
- 卡约 后台来信、粘贴和中断交错时核对输入、历史和终端恢复。拒绝 来信切走半行输入又将它作为独立消息发出。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [interactive.rs](../../../crates/agent-cli/src/interactive.rs)。测试 19 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) BASE-16。片 chat-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　样例里的按键都对，退格、叫醒、后台来话、批准搅在一起时丢字或串行。用 `sigterm_restores_terminal` 锁住“①发 SIGTERM（Windows 上是 Ctrl-Break，和关窗口走同一处）②把 before_read 换成会 panic 的”的实际结果。与 `half_typed_text_survives_message` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 来信切走半行输入又将它作为独立消息发出 仍能过，重开此卡断言与实跑证据。

- 等 —。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-B19、P15-B25、P15-B33、P15-B34、P15-X06。
- [上游](../../tasks/p15-1-base.json#L1736) `crossterm`、`unicode-segmentation`、`unicode-width`、`pick` ← P15-D27、`read_line`、`counts_as_answer`、`读键盘放在普通线程里，主循环照常跑`、`/edit 写长的`。直接使用者 P15-B33、P15-B34、P15-D31、P15-B35。
- 写集 owns `crates/agent-cli/src/input.rs`。edits `crates/agent-cli/src/interactive.rs`。tests `crates/agent-cli/tests/base/os_input_line.rs`。[change](../../tasks/p15-1-base.json#L1745) 1 项，[write](../../tasks/p15-1-base.json#L1747) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-base.json#L1732) 3、[evidence](../../tasks/p15-1-base.json#L1733) 1。[挑战 5](../../tasks/_p15-challenges.json#L72)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-base.json#L1749) 1=1,2,8、2=3,9、3=6,5、4=10、5=11,12,13,14,15、6=7、7=16,17,18,19、8=4。[点名](../../tasks/p15-1-base.json#L1652) 1 `paste_three_lines_is_one_message`、2 `long_line_over_4096_kept`、3 `up_arrow_recalls_last`、4 `edit_command_sends_what_you_saved`、5 `half_typed_text_survives_message`、6 `stop_all_wakes_the_prompt`、7 `sigterm_restores_terminal`、8 `piped_stdin_unchanged` ✓、9 `private_chat_not_in_history`、10 `ctrl_c_stops_then_quits`、11 `typing_while_it_works_steers`、12 `alt_enter_waits_until_done`、13 `stop_gives_back_what_was_not_sent`、14 `killed_with_a_queued_line_keeps_it_in_history`、15 `nothing_changes_until_you_type`、16 `windows_paste_burst_is_one`、17 `pasted_accents_and_emoji_arrive_whole`、18 `letting_go_of_shift_first_types_one_letter`、19 `cursor_stays_right_after_the_line_wraps`。
- linux、macos、windows。红 `cargo nextest run -p agent-cli --test base os_input_line::`。绿 同命令。

### P15-B48

**问别人的程序一句。没点头的不生效** · 批 1 · 无 kind · M · 19 轮 · 扩选替删组控 · [原件 L3332](../../tasks/p15-1-base.json#L3332) · 原批 1

- 设计 [模块 4.4](10-modules.md#L123)，[读](../../tasks/p15-1-base.json#L3344) `base-9-2`、`base-10-3`、`base-9-1`。B-296 里每次起一个进程的那种、B-297、B-298 的 strip、B-299。B-295 算给多窄的函数，这一批只填网络。
- 卡约 用外部扩展完成一次协议往返，核对保留名称、授权和默认断网。拒绝 清单没有网址却继承宿主网络。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 11 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) PAK-01、PAK-05。片 setup-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　样例里六样都没点才拿得干净。只点了一半时漏掉一样，或连点过的也拿掉。用 `plug_failures_are_told_apart` 锁住“各 ask 一次”的实际结果。与 `everything_you_allowed_works` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 清单没有网址却继承宿主网络 仍能过，重开此卡断言与实跑证据。

- 等 P15-B21。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-B23、P15-B26、P15-B49、P15-M32、P15-T06、P15-V02、P15-X06。
- [上游](../../tasks/p15-1-base.json#L3398) `gives` ← P15-B21、`Env`、`ExecSpec` ← P15-G02、`serde_json`。直接使用者 P15-B26、P15-B49、P15-E27、P15-T06、P15-K11、P15-M21、P15-M23、P15-M28、P15-M32。
- 写集 owns `crates/agent-std/src/setup/plug.rs`、`crates/agent-std/src/setup/packs/gives.rs`、`crates/agent-std/src/setup/packs/narrow.rs`。tests `crates/agent-std/tests/base/plug_ask.rs`、`crates/agent-std/tests/base/packs_gives.rs`。fixtures `tests/data/plugin/v1/`。[change](../../tasks/p15-1-base.json#L3403) 0 项，[write](../../tasks/p15-1-base.json#L3404) 3 项。
- 整卡附项 [benign](../../tasks/p15-1-base.json#L3393) 3、[evidence](../../tasks/p15-1-base.json#L3394) 1。[挑战 4](../../tasks/_p15-challenges.json#L82)。外环[主责 / by](goal-outer.md) 0 / 6。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-base.json#L3408) 1=1、2=2、3=3、4=4,5、5=6,8,7、6=9,10,11。[点名](../../tasks/p15-1-base.json#L3345) 1 `one_json_in_one_json_out`、2 `plug_failures_are_told_apart`、3 `yesterdays_samples_still_read`、4 `narrow_follows_the_manifest`、5 `error_says_what_the_pack_did_not_ask_for`、6 `six_things_you_did_not_allow_stay_off`、7 `everything_you_allowed_works`、8 `role_keeps_working_without_the_loose_keys`、9 `builtin_names_cannot_be_taken`、10 `official_pack_keeps_its_names`、11 `your_own_files_may_do_all_that`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test base plug_ask:: packs_gives::`。绿 同命令。

### P15-B53

**会话列表的函数** · 批 1 · 无 kind · M · 20 轮 · 删控复 · [原件 L2072](../../tasks/p15-1-base.json#L2072) · 原批 1

- 设计 [模块 4.8](10-modules.md#L194)，[读](../../tasks/p15-1-base.json#L2084) `base-12-2`、`base-6-4`、`memory-2-1`、`base-13-4`。sessions 模块全部函数，B-155、B-156、B-159、B-185、B-223，加核原话的两个小函数 said、yours（memory.md N-101）。命令行归 P15-B19。
- 卡约 千会话列表增量更新与重建一致，抹除后搜索和历史不再返回旧正文。拒绝 删除日志内容却保留索引里的原始标题。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 10 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) BASE-15。片 setup-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　缓存和真相对不上，月初月末、抹过变短、索引坏了一半时，列出来的是旧的。用 `typed_lines_crash_points` 锁住“sessions::delete 删 s1，①新文件写好、改名前断电 ②改名后、删日志前断电。各自再删一次”的实际结果。与 `list_with_1000_sessions_uses_cache` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 删除日志内容却保留索引里的原始标题 仍能过，重开此卡断言与实跑证据。

- 等 P15-B14、P15-B18、P15-M05。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-A04、P15-B19、P15-L17、P15-N03、P15-N09、P15-S08、P15-S23、P15-S39、P15-W13、P15-X06。
- [上游](../../tasks/p15-1-base.json#L2132) `list_all` ← P15-B18、`App` ← P15-B14、`mask` ← P15-B15、`own` ← P15-M05、`replace_file` ← P15-G02、`messages`。直接使用者 P15-B19、P15-S39、P15-S08、P15-A04、P15-W13、P15-B54、P15-B55、P15-B58、P15-B56、P15-S23、P15-S26、P15-N03、P15-N09。
- 写集 owns `crates/agent-std/src/setup/sessions.rs`。tests `crates/agent-std/tests/base/sessions.rs`。[change](../../tasks/p15-1-base.json#L2139) 0 项，[write](../../tasks/p15-1-base.json#L2140) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-base.json#L2129) 2。[挑战 4](../../tasks/_p15-challenges.json#L86)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-base.json#L2142) 1=1,2、2=3,4,5,6、3=7、4=8,9、5=10。[点名](../../tasks/p15-1-base.json#L2085) 1 `row_title_source_and_cost`、2 `filter_and_order`、3 `index_rebuild_equal`、4 `index_rewrites_only_changed_months`、5 `list_with_1000_sessions_uses_cache`、6 `recent_fifty_leave_old_months_alone`、7 `typed_lines_crash_points`、8 `expire_skips_sessions_in_use`、9 `seen_at_equals_request_sent`、10 `only_your_own_words_count_as_said`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test base sessions::`。绿 同命令。

### P15-B26

**外部脚本钩子** · 批 2A · 无 kind · L · 36 轮 · 扩替控 · [原件 L6](../../tasks/p15-2a-base.json#L6) · 原批 2A

- 设计 [模块 4.5](10-modules.md#L143)，[读](../../tasks/p15-2a-base.json#L18) `base-10-3`、`base-3-2`、`base-2-2`、`00-14-1`、`connect-10`。第 10.3 节，含 B-235。包清单里 &#91;&#91;hook&#93;&#93; place 的读法，和开包时隔离外那一行（B-140）。B-140 里会加载项目文件的那句提醒。
- 卡约 钩子收到带会话的事件，拒绝结论阻止相应发送，无钩子时不启动额外进程。拒绝 把退出码二当普通日志继续调用模型。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [doctor_config.rs](../../../crates/agent-cli/src/doctor_config.rs)。测试 28 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) PAK-05。片 packs-2A-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `append_outside_tool_results_is_ignored` 锁住“说一句，叫两次工具”的实际结果。与 `hook_crash_denies_once` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 把退出码二当普通日志继续调用模型 仍能过，重开此卡断言与实跑证据。

- 等 P15-B04、P15-B19、P15-B23、P15-B47、P15-B48、P15-P11。隐式等 P15-G05、P15-X35。解锁 P15-B29、P15-B46、P15-B49、P15-B52、P15-P26、P15-T34、P15-X09。
- [上游](../../tasks/p15-2a-base.json#L139) `ask` ← P15-B48、`hold` ← P15-E27、`describe` ← P15-P12、`add` ← P15-B22、`Extension`。直接使用者 P15-P26、P15-B49、P15-B52、P15-B40。
- 写集 owns `crates/agent-std/src/ext/hooks.rs`。edits `crates/agent-std/src/setup/packs/manifest.rs`、`crates/agent-std/src/setup/packs/store.rs`、`crates/agent-cli/src/doctor_config.rs`、`crates/agent-cli/src/cmd/explain.rs`。tests `crates/agent-std/tests/base/ext_hooks.rs`、`crates/agent-cli/tests/base/hook_doctor.rs`。[change](../../tasks/p15-2a-base.json#L145) 4 项，[write](../../tasks/p15-2a-base.json#L150) 1 项。
- 整卡附项 [benign](../../tasks/p15-2a-base.json#L135) 7、[evidence](../../tasks/p15-2a-base.json#L136) 1。[挑战 4](../../tasks/_p15-challenges.json#L60)。外环[主责 / by](goal-outer.md) 0 / 8。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-base.json#L152) 1=1,12,13,17,27、2=2,4,8,26,9,3,11,15,28、3=21、4=5,10、5=6,7、6=22,23,24、7=16,25、8=14,19,20、9=18。[点名](../../tasks/p15-2a-base.json#L19) 1 `hook_stdin_shape_table`、2 `hook_exit_2_denies`、3 `night_rule_stops_only_its_own_sends`、4 `hook_decision_table`、5 `before_model_and_persist_chain`、6 `formatter_output_reaches_the_model`、7 `append_outside_tool_results_is_ignored`、8 `hook_crash_denies_once`、9 `hook_failure_kinds`、10 `other_points_warn_once`、11 `recheck_does_not_run_scripts`、12 `hook_env_and_size_limit`、13 `pack_hook_runs_with_the_sessions_commands`、14 `pack_hook_cannot_write_outside`、15 `turned_off_pack_takes_its_hook_along`、16 `host_hook_of_a_pack_runs_after_your_yes`、17 `your_own_hook_still_runs_on_this_machine`、18 `hook_that_loads_project_files_is_mentioned`、19 `project_config_cannot_escape_through_a_hook`、20 `shipped_hook_examples_run_inside` ✓、21 `hook_filters`、22 `answers_can_be_rewritten_before_they_are_saved`、23 `submitted_results_pass_the_script_too`、24 `broken_answer_hook_keeps_the_answer`、25 `untrusted_project_hooks_ignored`、26 `hook_crash_allow`、27 `no_hooks_no_processes` ✓、28 `session_hook_waits_for_the_same_yes_without_a_sandbox`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test base ext_hooks:: && cargo nextest run -p agent-cli --test base hook_doctor::`。绿 同命令。

### P15-B27

**从现成格式导入** · 批 2A · 无 kind · M · 40 轮 · 扩选替删组控 · [原件 L164](../../tasks/p15-2a-base.json#L164) · 原批 2A

- 设计 [模块 4.4](10-modules.md#L123)，[读](../../tasks/p15-2a-base.json#L176) `base-9-5`、`base-9-2`、`base-10-1`、`base-7-2`。第 9.5 节，含 B-274。B-239。
- 卡约 从外部插件导入后用原权限链运行工具，密钥入库，重复导入不再建副本。拒绝 把原配置明文密钥保存在新包锁文件。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 2，例 [run.rs](../../../crates/agent-cli/src/run.rs)。测试 15 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) PAK-07。片 packs-2A-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `same_file_again_makes_no_second_key` 锁住“装”的实际结果。与 `plain_keys_of_yours_are_only_mentioned` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 把原配置明文密钥保存在新包锁文件 仍能过，重开此卡断言与实跑证据。

- 等 P15-B22、P15-B36、P15-C03。隐式等 P15-G05、P15-X41。解锁 P15-B29、P15-B41、P15-B49、P15-X09。
- [上游](../../tasks/p15-2a-base.json#L245) `add` ← P15-B22、`Vault` ← P15-B36、`check` ← P15-B21、`照官方写法读，样本内容自己写`、`serde_json`、`connect` ← P15-C03。直接使用者 —。
- 写集 owns `crates/agent-std/src/setup/packs/import.rs`。edits `crates/agent-std/src/setup/packs/store.rs`、`crates/agent-cli/src/cmd/pack.rs`、`crates/agent-cli/src/run.rs`、`crates/agent-cli/src/doctor_config.rs`。tests `crates/agent-std/tests/base/packs_import.rs`、`crates/agent-cli/tests/base/import_doctor.rs`。fixtures `tests/data/import/`。[change](../../tasks/p15-2a-base.json#L252) 4 项，[write](../../tasks/p15-2a-base.json#L257) 1 项。
- 整卡附项 [benign](../../tasks/p15-2a-base.json#L241) 2。[挑战 4](../../tasks/_p15-challenges.json#L61)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-base.json#L259) 1=8、2=1,10,13,6、3=11,14、4=2、5=7,9、6=12、7=15、8=3,5、9=4。[点名](../../tasks/p15-2a-base.json#L177) 1 `import_claude_plugin`、2 `imported_pack_may_reach_any_site`、3 `keys_move_into_your_secret_store`、4 `same_file_again_makes_no_second_key`、5 `plain_keys_of_yours_are_only_mentioned`、6 `imported_plugin_tool_is_judged_like_any_other`、7 `import_agent_plugin`、8 `format_order`、9 `claude_variables`、10 `unknown_names_are_listed`、11 `their_settings_are_not_read`、12 `import_mcp_only`、13 `imported_pack_is_ordinary`、14 `skills_from_other_installers_just_work`、15 `a_source_without_a_manifest_gets_a_name_and_a_version`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test base packs_import:: && cargo nextest run -p agent-cli --test base import_doctor::`。绿 同命令。

### P15-B28

**对话里的命令** · 批 2A · 无 kind · L · 40 轮 · 选控复 · [原件 L270](../../tasks/p15-2a-base.json#L270) · 原批 2A

- 设计 [模块 4.7](10-modules.md#L170)，[读](../../tasks/p15-2a-base.json#L282) `base-10-2`、`base-13-3`、`base-15-4`、`route-1-3`、`act-7`。第 10.2 节（flow: 除外）、B-168、B-169（压缩那句归 P15-B34）、B-200（echoes 除外）、B-225。对话里填密钥（B-197）。
- 卡约 对话切换模型要核可见级别，失败可回原会话，启包期间既有服务不中断。拒绝 先替换模型再校验，恢复时私密历史流向新模型。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 3，例 [interactive.rs](../../../crates/agent-cli/src/interactive.rs)。测试 28 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) PAK-04。片 chat-2A-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `switch_crash_points` 锁住“①关掉后、装配记录落盘前断电 ②落盘后断电。各自 --resume”的实际结果。与 `path_like_text_is_sent` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 先替换模型再校验，恢复时私密历史流向新模型 仍能过，重开此卡断言与实跑证据。

- 等 P15-B16、P15-B24、P15-B34、P15-P09、P15-P14、P15-P16。隐式等 P15-G05、P15-X07、P15-X35。解锁 P15-B29、P15-B32、P15-B46、P15-B52、P15-B57、P15-C29、P15-D43、P15-X09、P15-X13、P15-X28。
- [上游](../../tasks/p15-2a-base.json#L403) `apply` ← P15-B34、`branch` ← P15-R22、`expand` ← P15-B16、`NeedAsk` ← P15-P16、`erase` ← P15-B18、`restore` ← P15-P09、`fits` ← P15-P14、`current` ← P15-B13。直接使用者 P15-B29、P15-B57、P15-C29、P15-B32、P15-B52、P15-B35、P15-B56。
- 写集 owns `crates/agent-cli/src/slash.rs`。edits `crates/agent-cli/src/interactive.rs`、`crates/agent-cli/src/switch.rs`、`crates/agent-cli/src/open.rs`、`crates/agent-cli/src/oneshot.rs`、`crates/agent-cli/src/mail.rs`。tests `crates/agent-cli/tests/base/slash.rs`。[change](../../tasks/p15-2a-base.json#L412) 5 项，[write](../../tasks/p15-2a-base.json#L418) 1 项。
- 整卡附项 [benign](../../tasks/p15-2a-base.json#L399) 4、[evidence](../../tasks/p15-2a-base.json#L400) 1。[挑战 5](../../tasks/_p15-challenges.json#L62)。外环[主责 / by](goal-outer.md) 0 / 7。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-base.json#L420) 1=1,23,24、2=2,3,4、3=5,6,7,12、4=8,9,10,11、5=13,15,14、6=16,17,18,19、7=20,25、8=21,22、9=26,27,28。[点名](../../tasks/p15-2a-base.json#L283) 1 `slash_table`、2 `unknown_command_message`、3 `skill_and_command_expansion_labels`、4 `skill_that_misses_something_is_not_hidden`、5 `model_switch_in_chat`、6 `model_switch_failure_restores`、7 `model_switch_cannot_reopen_says_how`、8 `switch_waits_for_unknown_action`、9 `model_switch_refused_when_it_may_not_see_this_chat`、10 `resume_with_a_model_that_may_not_see_it`、11 `switch_while_running`、12 `switch_crash_points`、13 `compact_stop_resume`、14 `project_files_line_is_printed` ✓、15 `undo_and_cost_call_shared_functions`、16 `fork_goes_on_in_a_copy`、17 `retry_replaces_the_last_message`、18 `fork_that_cannot_be_made_stays_here`、19 `fork_crash_loses_nothing`、20 `secret_asked_in_chat`、21 `erase_note_applied_before_next_round`、22 `erase_note_done_after_restart`、23 `path_like_text_is_sent` ✓、24 `text_with_leading_space_sent` ✓、25 `yes_no_key_ask_reads_no_value`、26 `pack_you_just_enabled_works_in_this_chat`、27 `turning_on_a_pack_keeps_the_preset_you_chose`、28 `enabling_a_pack_never_kills_a_running_server`。
- linux、macos、windows。红 `cargo nextest run -p agent-cli --test base slash::`。绿 同命令。

### P15-B29

**扩展演练，脚本钩子、MCP、连接文件、命令行程序、别家格式** · 批 2A · tests · M · 48 轮 · 扩替控 · [原件 L431](../../tasks/p15-2a-base.json#L431) · 原批 2A

- 设计 [模块 4.5](10-modules.md#L143)，[读](../../tasks/p15-2a-base.json#L443) `base-10-4`、`base-9-4`、`base-6-1`、`base-2-2`。第 10.4 节。只用公开接口和文件，crates/ 一个字不改。做不到就是口子没开对，停下来改设计。样例包、钩子脚本、连接文件、命令行程序的声明、别家的插件都放 tests/data/drill/。
- 卡约 消费者只靠配置引入研究包、钩子与服务，离线演练可核输出，未装扩展的请求保持原样。拒绝 演示依赖开发树私有注册代码，外部消费者无法复现。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 11 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) PAK-06。片 —。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `research_pack_offline` 锁住“叫 fetch_page”的实际结果。与 `consumer_without_extra_unchanged` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 演示依赖开发树私有注册代码，外部消费者无法复现 仍能过，重开此卡断言与实跑证据。

- 等 P15-B19、P15-B23、P15-B26、P15-B27、P15-B28、P15-B45、P15-C06。隐式等 P15-G05。解锁 P15-X09、P15-X28。
- [上游](../../tasks/p15-2a-base.json#L497) `my_agent` ← P15-X27、`known` ← P15-B45、`class` ← P15-C06、`need` ← P15-G02、`起假服务器、假程序，读它们记下的行数`、`read` ← P15-B28。直接使用者 —。
- 写集 edits `docs/guide/extend.md`。tests `tests/consumer/tests/extra.rs`。fixtures `tests/data/drill/claude-plugin/`、`tests/data/drill/connections/`、`tests/data/drill/hooks/`、`tests/data/drill/program/`、`tests/data/drill/research/`。[change](../../tasks/p15-2a-base.json#L504) 1 项，[write](../../tasks/p15-2a-base.json#L506) 0 项。
- 整卡附项 [benign](../../tasks/p15-2a-base.json#L492) 1。[挑战 3](../../tasks/_p15-challenges.json#L63)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-base.json#L507) 1=1,2、2=4,5、3=3、4=6、5=7,10、6=8,9、7=11。[点名](../../tasks/p15-2a-base.json#L444) 1 `research_pack_four_tools`、2 `research_pack_offline`、3 `script_hook_from_outside`、4 `own_mcp_server_from_config`、5 `connection_file_is_enough`、6 `program_from_one_declaration`、7 `foreign_plugin_comes_in`、8 `guide_shows_exactly_what_ran`、9 `every_file_door_has_a_section`、10 `grant_goes_with_the_pack`、11 `consumer_without_extra_unchanged` ✓。
- linux、macos。红 `cargo nextest run --manifest-path tests/consumer/Cargo.toml --test extra`。绿 同命令。

### P15-B30

**工具太多时只给一部分、调用转发** · 批 2A · 无 kind · M · 30 轮 · 控复 · [原件 L516](../../tasks/p15-2a-base.json#L516) · P15-G02 前定边界，批 2A 验

- 设计 [模块 4.1](10-modules.md#L66)，[读](../../tasks/p15-2a-base.json#L528) `base-2-3`、`tools-3`、`00-9`。第 2.3 节，含 LogView::records 和 AssembleCtx.log。
- 卡约 隐藏工具同时消失于请求和提示，转发后以真实目标及参数过批准，旧日志可查。拒绝 只裁剪工具定义，系统提示仍泄露隐藏项。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 6，例 [assemble.rs](../../../crates/agent-runtime/src/assemble.rs)。测试 13 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CAT-01。片 session-2A。功能点名 —，例名反查 —，场景 —。

**另审增量**　原约　forwarded_call_runs_the_real_tool 已核真实名称，late_tool_goes_through_the_same_gate 允许合法延迟工具。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。严格档在 find_call 对转发前入口和真实目标分别验范围，未列目标在问 late 前排除。审批到执行之间重解时比受信来源与代次，不接受同名换实现。保留旧 pick 回落规则。理由与反例　用户同意的目标可能在两次解析之间被换掉，调用名和参数相同也不足以证明仍是原对象。
**验收差异**　`review_b30_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。固定同一调用号与参数，让第一次解析返回 A，批准后同名返回 B。两端执行均零，无额外批准。两次都是 A 时只跑一次。越界未知名的 late 计数为零。取证 `crates/agent-runtime/tests/base/runtime_pick.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 —。隐式等 P15-G05。解锁 P15-B43、P15-E23、P15-E32、P15-T05、P15-T30、P15-X09。
- [上游](../../tasks/p15-2a-base.json#L588) `pick` ← P15-G02、`hooks`、`find_call`、`Gone`。直接使用者 P15-B43、P15-E23、P15-E32、P15-T05、P15-T30、P15-T34。
- 写集 edits `crates/agent-runtime/src/assemble.rs`、`crates/agent-runtime/src/runtime.rs`、`crates/agent-runtime/src/handles.rs`、`crates/agent-runtime/src/effects/model.rs`、`crates/agent-runtime/src/effects/gate.rs`、`crates/agent-runtime/src/effects/exec.rs`。tests `crates/agent-runtime/tests/base/runtime_pick.rs`。fixtures `tests/data/requests/no_pick.json`。[change](../../tasks/p15-2a-base.json#L593) 6 项，[write](../../tasks/p15-2a-base.json#L600) 0 项。
- 整卡附项 [benign](../../tasks/p15-2a-base.json#L584) 2。[挑战 7](../../tasks/_p15-challenges.json#L64)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-base.json#L601) 1=1,2,10、2=8、3=7、4=3,4、5=5,13、6=6、7=9、8=11,12。[点名](../../tasks/p15-2a-base.json#L529) 1 `hidden_tool_absent_from_request_and_prompt`、2 `tool_info_is_right`、3 `forwarded_call_runs_the_real_tool`、4 `forward_only_once`、5 `forward_to_unknown_tool_not_executed`、6 `forwarded_bad_args_show_parameters`、7 `gone_tool_answers_with_reason`、8 `pick_panics_shows_everything`、9 `forwarded_call_unknown_after_crash`、10 `no_pick_no_change` ✓、11 `log_range_reads_compacted_part`、12 `log_records_picks_owner_and_kind`、13 `late_tool_goes_through_the_same_gate`。
- —。红 `cargo nextest run -p agent-runtime --features testkit --test base runtime_pick::`。绿 同命令。

### P15-B41

**从 GitHub、网址装技能和包** · 批 2A · 无 kind · L · 43 轮 · 扩选替删组控 · [原件 L611](../../tasks/p15-2a-base.json#L611) · 原批 2A

- 设计 [模块 4.4](10-modules.md#L123)，[读](../../tasks/p15-2a-base.json#L623) `base-9-6`、`base-9-2`、`base-9-5`、`box-16`。第 9.6 节 B-236 到 B-238、B-240。
- 卡约 远端安装及更新以确认时的内容落锁，传输中断重试可恢复，拒绝隐藏字符。拒绝 批准后重新拉取浮动分支并直接安装新内容。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 15 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) PAK-02、PAK-07。片 packs-2A-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `cut_while_fetching` 锁住“重开，再装一次”的实际结果。与 `emoji_and_other_scripts_are_fine` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 批准后重新拉取浮动分支并直接安装新内容 仍能过，重开此卡断言与实跑证据。

- 等 P15-B22、P15-B25、P15-B27、P15-E12、P15-L08。隐式等 P15-G05。解锁 P15-B42、P15-B45、P15-X09。
- [上游](../../tasks/p15-2a-base.json#L692) `add` ← P15-B22、`client` ← P15-E12、`hidden` ← P15-P07、`propose` ← P15-L08、`只取那一次提交，用你机器上已有的登录`、`similar`。直接使用者 P15-B42、P15-B45、P15-B55。
- 写集 owns `crates/agent-std/src/setup/packs/fetch.rs`。edits `crates/agent-std/src/setup/packs/check.rs`、`crates/agent-std/src/setup/packs/store.rs`、`crates/agent-std/src/setup/packs/import.rs`、`crates/agent-cli/src/cmd/pack.rs`、`crates/agent-cli/tests/base/pack_cmd.rs`、`crates/agent-runner/src/dispatch.rs`。tests `crates/agent-std/tests/base/packs_fetch.rs`、`crates/agent-runner/tests/base/pack_ask.rs`。[change](../../tasks/p15-2a-base.json#L699) 6 项，[write](../../tasks/p15-2a-base.json#L706) 1 项。
- 整卡附项 [benign](../../tasks/p15-2a-base.json#L688) 3、[evidence](../../tasks/p15-2a-base.json#L689) 1。[挑战 5](../../tasks/_p15-challenges.json#L75)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-base.json#L708) 1=1,4、2=2、3=3,5、4=8,9、5=7,10、6=12,14、7=6、8=11,13、9=15。[点名](../../tasks/p15-2a-base.json#L624) 1 `skill_from_a_github_link`、2 `repo_with_many_skills_lets_you_pick`、3 `zip_link_works_without_git`、4 `private_repo_uses_your_own_git_login`、5 `download_tricks_are_refused`、6 `session_cannot_point_at_your_network`、7 `web_skill_asks_once_and_shows_what_it_says`、8 `hidden_characters_are_refused`、9 `emoji_and_other_scripts_are_fine`、10 `local_skill_folder_still_does_not_ask` ✓、11 `what_you_approved_is_what_gets_installed`、12 `update_shows_what_changed`、13 `approved_update_is_the_one_you_saw`、14 `nothing_updates_by_itself`、15 `cut_while_fetching`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test base packs_fetch:: && cargo nextest run -p agent-runner --features testkit --test base pack_ask:: && cargo nextest run -p agent-cli --test base pack_cmd::`。绿 同命令。

### P15-B42

**外面的命令行程序，点一下就装，会留后台的点一次头** · 批 2A · 无 kind · L · 45 轮 · 扩选替删组控 · [原件 L720](../../tasks/p15-2a-base.json#L720) · 另审，若采纳在原批骨架前定兼容面，批 2A

- 设计 [模块 4.4](10-modules.md#L123)，[读](../../tasks/p15-2a-base.json#L732) `base-9-7`、`base-9-1`、`base-10-1`、`box-12`、`base-9-2`。第 9.7 节 B-241 到 B-243、B-264、B-265。box.md E-201 里 &#91;&#91;program&#93;&#93; 那一半。B-110 里 &#91;&#91;program&#93;&#93;、准备命令占锁、停用时停。B-108 第 3 步的等。
- 卡约 安装程序核摘要与用户确认，跨会话隔离后台进程，卸包或崩溃后回收。拒绝 程序被替换仍沿用上次启动许可。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 30 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) PAK-02、PAK-03。片 packs-2A-2。功能点名 —，例名反查 —，场景 —。

**另审增量**　原约　programs_go_away_with_the_pack 明定 a、b 同名程序按启用顺序选择，停 a 后由 b 顶上。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。保留普通 PATH 顺序。若严格调用依赖指定程序，实际启动时核获准来源与版本，原程序停用时拒绝代跑。任意 shell 仍靠环境隔离，不能按命令文本声称保证来源。理由与反例　包工具名称未变，实际二进制可能因停包或本机升级而变化。
**验收差异**　`review_b42_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。普通例停 a 后 b 可用。固定 a 的受管调用停 a 后两个程序新增启动均零，重开亦然。显式换 b、通过原审批后只启动 b 一次，清理仍等旧进程退出。取证 `crates/agent-std/tests/base/packs_get.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-B23、P15-B24、P15-B41、P15-E27、P15-P18、P15-R26。隐式等 P15-G05、P15-X40、P15-X41。解锁 P15-B45、P15-D21、P15-K10、P15-X09。
- [上游](../../tasks/p15-2a-base.json#L861) `ready` ← P15-B22、`FetchCx` ← P15-B41、`program_runs` ← P15-P18、`hold` ← P15-E27、`kill`、`macOS 上靠它看进程的环境变量`。直接使用者 P15-B45、P15-K10、P15-S19、P15-S22。
- 写集 owns `crates/agent-std/src/setup/packs/get.rs`、`crates/agent-std/src/setup/os_keep.rs`。edits `crates/agent-std/src/setup/packs/layer.rs`、`crates/agent-cli/src/cmd/pack.rs`、`crates/agent-cli/tests/base/pack_cmd.rs`、`crates/agent-std/src/setup/packs/store.rs`、`crates/agent-runner/src/dispatch.rs`、`crates/agent-runner/tests/base/pack_ask.rs`。tests `crates/agent-std/tests/base/packs_get.rs`。[change](../../tasks/p15-2a-base.json#L868) 6 项，[write](../../tasks/p15-2a-base.json#L875) 2 项。
- 整卡附项 [benign](../../tasks/p15-2a-base.json#L857) 6、[evidence](../../tasks/p15-2a-base.json#L858) 1。[挑战 6](../../tasks/_p15-challenges.json#L76)。外环[主责 / by](goal-outer.md) 0 / 12。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-base.json#L878) 1=6,3,4,2、2=5、3=7,12,11,13,15,30、4=8,9,10,14、5=1,17,20,18,28、6=23,21,22,19、7=27,24,25,26、8=16、9=29。[点名](../../tasks/p15-2a-base.json#L733) 1 `missing_program_is_installed_with_one_click`、2 `admin_commands_are_printed_not_run`、3 `declined_install_changes_nothing`、4 `failed_install_shows_why`、5 `the_command_you_saw_is_the_one_that_runs`、6 `already_there_asks_nothing`、7 `program_comes_down_to_the_packs_own_folder`、8 `machines_own_program_is_used_when_new_enough`、9 `your_newer_program_wins_in_the_chat`、10 `whole_program_serves_only_host_commands`、11 `same_program_is_downloaded_once`、12 `wrong_checksum_is_not_used`、13 `failed_download_says_the_other_way`、14 `programs_cannot_be_swapped_from_inside`、15 `no_build_for_this_computer_says_so`、16 `programs_go_away_with_the_pack`、17 `program_needs_its_own_yes`、18 `swapped_program_is_not_trusted`、19 `program_downloads_to_its_own_folder`、20 `own_config_program_needs_no_question`、21 `program_does_not_read_a_config_from_the_project`、22 `program_cannot_write_its_own_config`、23 `program_uploads_a_workspace_file`、24 `two_chats_do_not_share_a_browser`、25 `stubborn_background_program_is_stopped_too`、26 `background_program_is_collected_after_a_kill`、27 `strict_sessions_do_not_use_it`、28 `in_a_container_it_runs_inside`、29 `openclaw_requirements_are_understood`、30 `cut_during_download`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test base packs_get:: && cargo nextest run -p agent-cli --test base pack_cmd:: && cargo nextest run -p agent-runner --features testkit --test base pack_ask::`。绿 同命令。

### P15-B43

**会话里面再开一个会话** · 批 2A · 无 kind · L · 39 轮 · 控复 · [原件 L890](../../tasks/p15-2a-base.json#L890) · 原批 2A

- 设计 [模块 4.1](10-modules.md#L66)，[读](../../tasks/p15-2a-base.json#L902) `base-2-4`、`base-2-3`、`base-2-1`、`tools-14-1`。第 2.4 节 B-260 到 B-262、Shown.inner。tools.md T-121 的那条栏杆。
- 卡约 嵌套会话共用父环境与凭证屏障且各记日志，内层调用仍经授权，停止及恢复保持父子关系。拒绝 父层已许可便跳过内层真实工具的权限检查。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 6，例 [runtime.rs](../../../crates/agent-runtime/src/runtime.rs)。测试 14 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) BASE-06。片 session-2A。功能点名 —，例名反查 —，场景 —。

**只补验收**　原约　inner_only_tools_are_hidden_but_usable 与 killed_inside_reopens_both 分别验借用和恢复。建议补入 cases 和对应施工组。补合并场景，内部会话等待期间收回父会话能力，重启保留 home 与 via 但重新过现权，不把内部依赖暴露给外层。理由与反例　内层借用的是父环境和工具，已排队调用不能借恢复继续使用撤销前的批准。
**验收差异**　`review_b43_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。内层停在待批，父撤用后重开并答旧批准，真实工具运行零次、父仍可执行无关调用。对照不撤销只执行一次，外层始终不能直调。取证 `crates/agent-runtime/tests/base/inside.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-B01、P15-B05、P15-B30。隐式等 P15-G05。解锁 P15-T34、P15-X09。
- [上游](../../tasks/p15-2a-base.json#L966) `Shown` ← P15-B30、`close` ← P15-B01、`filtered` ← P15-B05、`start_inner`、`is_session_id`、`sha2`。直接使用者 P15-B44、P15-R44、P15-T34、P15-T35。
- 写集 owns `crates/agent-runtime/src/inside.rs`。edits `crates/agent-runtime/src/runtime.rs`、`crates/agent-runtime/src/assemble.rs`、`crates/agent-runtime/src/driver.rs`、`crates/agent-runtime/src/handles.rs`、`crates/agent-std/src/setup/sessions.rs`、`tools/check_rails.sh`、`tools/rails_selftest.sh`。tests `crates/agent-runtime/tests/base/inside.rs`、`crates/agent-std/tests/base/sessions_inside.rs`。[change](../../tasks/p15-2a-base.json#L973) 7 项，[write](../../tasks/p15-2a-base.json#L981) 1 项。
- 整卡附项 [job](../../tasks/p15-2a-base.json#L994) 2、[bad_samples](../../tasks/p15-2a-base.json#L891) 2、[benign](../../tasks/p15-2a-base.json#L963) 2。[挑战 4](../../tasks/_p15-challenges.json#L77)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-base.json#L983) 1=3、2=1、3=2,5、4=4,14、5=6,9、6=7、7=8,11、8=10、9=12,13。[点名](../../tasks/p15-2a-base.json#L903) 1 `inner_session_borrows_env_and_tools`、2 `inner_session_copies_the_settings`、3 `inner_id_is_stable_and_short`、4 `home_and_via_point_at_the_outermost`、5 `only_gating_extensions_are_loaded`、6 `inner_only_tools_are_hidden_but_usable`、7 `waiting_inside_keeps_the_parent_running`、8 `parent_stops_inner_first`、9 `fourth_level_is_refused`、10 `inner_sessions_are_not_listed_but_travel_along`、11 `killed_inside_reopens_both`、12 `rail_catches_a_direct_tool_run`、13 `rail_lets_a_wrapper_pass_its_own_call_on` ✓、14 `without_inner_sessions_nothing_changes` ✓。
- linux、macos、windows。红 `cargo nextest run -p agent-runtime --features testkit --test base inside:: && cargo nextest run -p agent-std --features testkit --test base sessions_inside::`。绿 同命令。

### P15-B44

**对话里答脚本里面的批准** · 批 2A · 无 kind · M · 51 轮 · 选控复 · [原件 L995](../../tasks/p15-2a-base.json#L995) · 原批 2A

- 设计 [模块 4.7](10-modules.md#L170)，[读](../../tasks/p15-2a-base.json#L1007) `base-15-3`、`tools-14-1`、`base-2-4`、`base-15-1`、`ledger-10`。B-266。B-228 里 ask_user 那两行。B-188 里 R-132 那句。ledger.md L-82 里总停时退掉会话自己的 MCP 服务那一半（调 Pool::leave，P15-C01）。
- 卡约 脚本内批准回到对话，重开保留同一问题，改写后只执行确认内容，单次模式立即拒绝。拒绝 界面显示新参数却把原参数传给脚本。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 2，例 [interactive.rs](../../../crates/agent-cli/src/interactive.rs)。测试 10 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) BASE-16。片 chat-2A-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `reopened_chat_asks_the_same_question` 锁住“杀掉对话。openagent resume。接着跑。批准”的实际结果。与 `chat_without_scripts_looks_the_same` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 界面显示新参数却把原参数传给脚本 仍能过，重开此卡断言与实跑证据。

- 等 P15-B34、P15-L16、P15-R30、P15-T34。隐式等 P15-G05、P15-X41。解锁 P15-X09。
- [上游](../../tasks/p15-2a-base.json#L1055) `show` ← P15-B34、`script_asks` ← P15-T34、`inside` ← P15-B43、`leave` ← P15-C01、`jobs` ← P15-R30。直接使用者 —。
- 写集 edits `crates/agent-cli/src/interactive.rs`、`crates/agent-cli/src/menu.rs`、`crates/agent-cli/src/print.rs`、`crates/agent-cli/src/settle.rs`。tests `crates/agent-cli/tests/base/chat_script_ask.rs`。[change](../../tasks/p15-2a-base.json#L1061) 4 项，[write](../../tasks/p15-2a-base.json#L1066) 0 项。
- 整卡附项 [benign](../../tasks/p15-2a-base.json#L1052) 1。[挑战 4](../../tasks/_p15-challenges.json#L78)。外环[主责 / by](goal-outer.md) 0 / 3。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-base.json#L1067) 1=1、2=2,3、3=4、4=6、5=5,7、6=9、7=10、8=8。[点名](../../tasks/p15-2a-base.json#L1008) 1 `chat_answers_an_ask_from_inside`、2 `rejecting_inside_reaches_the_script`、3 `edited_inside_runs_what_you_wrote`、4 `print_mode_denies_inside_at_once`、5 `inner_calls_fold_into_one_line`、6 `reopened_chat_asks_the_same_question`、7 `chat_without_scripts_looks_the_same` ✓、8 `stop_all_takes_the_chats_own_servers_down`、9 `questions_and_notes_are_printed_whole`、10 `oneshot_mentions_background_jobs`。
- linux、macos、windows。红 `cargo nextest run -p agent-cli --test base chat_script_ask::`。绿 同命令。

### P15-B45

**从 npm、PyPI 装命令行程序** · 批 2A · 无 kind · M · 46 轮 · 扩选替删组控 · [原件 L1077](../../tasks/p15-2a-base.json#L1077) · 原批 2A

- 设计 [模块 4.4](10-modules.md#L123)，[读](../../tasks/p15-2a-base.json#L1089) `base-9-7`、`base-9-6`、`base-9-2`、`box-11`。B-263。box.md E-91 里点名会留后台的那一句。
- 卡约 从包源安装精确版本并落锁，完整性错误不生效，安装脚本另取同意，可回滚。拒绝 解析最新版后安装时再解析导致版本漂移。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [bash.rs](../../../crates/agent-std/src/tools/bash.rs)。测试 13 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) PAK-02。片 packs-2A-2。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `cut_while_installing_is_finished_next_time` 锁住“在写锁文件以前、ci 做到一半各断电一次。重开”的实际结果。与 `install_scripts_run_when_you_say_so` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 解析最新版后安装时再解析导致版本漂移 仍能过，重开此卡断言与实跑证据。

- 等 P15-B41、P15-B42。隐式等 P15-G05、P15-X41。解锁 P15-B29、P15-X09。
- [上游](../../tasks/p15-2a-base.json#L1150) `seen` ← P15-B41、`find` ← P15-B42、`add` ← P15-B22、`取包、出锁文件、照锁文件装。你的 .npmrc 和登录它自己读`、`PyPI 那一半出锁文件、照着装`、`toml`。直接使用者 P15-B29。
- 写集 owns `crates/agent-std/src/setup/packs/npm.rs`、`crates/agent-std/src/setup/packs/known_cli.toml`。edits `crates/agent-std/src/setup/packs/fetch.rs`、`crates/agent-std/src/setup/packs/get.rs`、`crates/agent-std/src/tools/bash.rs`。tests `crates/agent-std/tests/base/packs_npm.rs`。[change](../../tasks/p15-2a-base.json#L1157) 3 项，[write](../../tasks/p15-2a-base.json#L1161) 2 项。
- 整卡附项 [benign](../../tasks/p15-2a-base.json#L1146) 2、[evidence](../../tasks/p15-2a-base.json#L1147) 2。[挑战 4](../../tasks/_p15-challenges.json#L79)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-base.json#L1164) 1=1,2、2=3,10、3=4,5、4=6,7、5=9、6=11,8、7=12、8=13。[点名](../../tasks/p15-2a-base.json#L1090) 1 `exact_version_is_installed_and_locked`、2 `newest_is_looked_up_once_and_pinned`、3 `wrong_integrity_installs_nothing`、4 `install_scripts_are_listed_not_run`、5 `install_scripts_run_when_you_say_so`、6 `skill_comes_with_a_line_on_top`、7 `known_program_gets_its_declaration`、8 `update_and_rollback_like_any_pack`、9 `pypi_command_installs_with_uv`、10 `package_without_a_command_is_refused`、11 `private_registry_from_your_npmrc_works`、12 `cut_while_installing_is_finished_next_time`、13 `keeping_program_in_the_sandbox_says_why`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test base packs_npm::`。绿 同命令。

### P15-B46

**信任过的项目变了，先用旧的，问你一次** · 批 2A · 无 kind · L · 52 轮 · 扩选替删组控 · [原件 L1174](../../tasks/p15-2a-base.json#L1174) · 另审，若采纳在原批骨架前定兼容面，批 2A

- 设计 [模块 4.2](10-modules.md#L91)，[读](../../tasks/p15-2a-base.json#L1186) `base-6-3`、`base-7-3`、`00-7`、`ledger-7-2`、`box-2-2`。第 6.3 节的 B-273。
- 卡约 项目拉取了放宽权限的钩子，交互与后台先守旧配置，只对确切变更询问一次。拒绝 以目录为单位永久记住同意，后续换脚本直接运行。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [interactive.rs](../../../crates/agent-cli/src/interactive.rs)。测试 14 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CAT-03、PAK-05。片 chat-2A-1。功能点名 —，例名反查 —，场景 —。

**另审增量**　原约　every_key_says_if_it_loosens 要求每个配置键标明能否放宽，answered_but_changed_again_is_asked_again 绑定确切变更。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。若增加装配策略或实现选择，纳入同一变更分类。对宿主专属键直接拒绝项目覆盖，允许项目请求的扩展仅在现有上限内按原确认机制处理。理由与反例　不能让已信任项目通过改映射或恢复默认扩大有效授权。
**验收差异**　`review_b46_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。项目将已选实现换为另一个或删除收窄项，未确认不切换，第二次变化旧确认无效。仅改无关说明不新增待办，重开仍受宿主上限约束。取证 `crates/agent-std/tests/base/setup_trust.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-B13、P15-B26、P15-B28、P15-B37、P15-E32、P15-L08、P15-R25、P15-S09。隐式等 P15-G05、P15-X35。解锁 P15-X09。
- [上游](../../tasks/p15-2a-base.json#L1250) `current` ← P15-B13、`trust` ← P15-B37、`follow` ← P15-E32、`propose` ← P15-L08、`replace_file` ← P15-G02、`sha2`。直接使用者 —。
- 写集 owns `crates/agent-std/src/setup/trust.rs`。edits `crates/agent-std/src/config/keys.rs`、`crates/agent-std/src/setup/apps.rs`、`crates/agent-std/src/setup/edit.rs`、`crates/agent-cli/src/interactive.rs`、`crates/agent-runner/src/drive/pass.rs`。tests `crates/agent-std/tests/base/setup_trust.rs`、`crates/agent-runner/tests/base/trust_ask.rs`、`crates/agent-cli/tests/base/cmd_trust.rs`。[change](../../tasks/p15-2a-base.json#L1257) 5 项，[write](../../tasks/p15-2a-base.json#L1263) 1 项。
- 整卡附项 [benign](../../tasks/p15-2a-base.json#L1246) 3、[evidence](../../tasks/p15-2a-base.json#L1247) 1。[挑战 4](../../tasks/_p15-challenges.json#L80)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-base.json#L1265) 1=14,3、2=7、3=4,5,2、4=9,10、5=1,6、6=8、7=12,13、8=11。[点名](../../tasks/p15-2a-base.json#L1187) 1 `pulled_hook_waits_for_your_yes`、2 `every_loosening_part_is_noticed`、3 `ordinary_changes_never_ask` ✓、4 `old_script_keeps_running_until_you_answer`、5 `removed_guard_still_guards`、6 `no_is_remembered_and_can_be_changed`、7 `first_look_is_quiet`、8 `your_own_config_set_is_not_asked`、9 `answered_but_changed_again_is_asked_again`、10 `cut_while_saving_the_answer`、11 `background_task_uses_the_old_and_leaves_one_question`、12 `dash_p_says_it_and_goes_on`、13 `a_chat_cannot_accept_for_you`、14 `every_key_says_if_it_loosens`。
- —。红 `cargo nextest run -p agent-std --features testkit --test base setup_trust:: && cargo nextest run -p agent-runner --features testkit --test base trust_ask:: && cargo nextest run -p agent-cli --test base cmd_trust::`。绿 同命令。

### P15-B47

**包里写的输出格式、错误表、上限真的管用** · 批 2A · 无 kind · L · 35 轮 · 扩选替删组控 · [原件 L1427](../../tasks/p15-2a-base.json#L1427) · P15-G03 前定边界，批 2A 验

- 设计 [模块 4.4](10-modules.md#L123)，[读](../../tasks/p15-2a-base.json#L1439) `base-9-1`、`runner-9`、`box-5-1`、`tools-2`。B-289、B-290，B-231 里内存、进程数接进默认隔离。runner.md R-194，R-80 里照种类停、等的那半。
- 卡约 包工具返回格式错误时保留已发生的外部动作并暂停，放行后下游读取认可数据。拒绝 格式校验失败触发重新发送已经发出的邮件。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 17 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) PAK-01。片 hands-2A-1。功能点名 —，例名反查 06.3，场景 —。

**只补验收**　原约　tool_step_borrows_the_tools_own_format 在 2A 已需 C11。建议补入 cases 和对应施工组。how.use 指向 P15-F06 的早校验，接入包真实 out_type，保留验证失败后外部动作记录。理由与反例　等 2B 的 P15-F19 来兜会使本卡绿依赖未来代码。
**验收差异**　`review_b47_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。工具声明 price，引用 output.prise，提交当场拒绝，无任务与调用。合法 price 通过，执行后格式错误仍保留动作并暂停。取证 `crates/agent-std/tests/base/packs_result.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-B23、P15-E34、P15-R18、P15-R34、P15-T05。隐式等 P15-G05、P15-X40。解锁 P15-B26、P15-T15、P15-T18、P15-W04、P15-X09。
- [上游](../../tasks/p15-2a-base.json#L1515) `args_fit` ← P15-T05、`limits` ← P15-E34、`last_tool` ← P15-R18、`held` ← P15-R34、`ToolOutcome`。直接使用者 P15-T15、P15-T16、P15-T18、P15-T21、P15-W04。
- 写集 owns `crates/agent-std/src/setup/packs/result.rs`。edits `crates/agent-std/src/setup/packs/layer.rs`、`crates/agent-std/src/setup/packs/run.rs`、`crates/agent-runner/src/exec/direct.rs`、`crates/agent-runner/src/task/create.rs`、`crates/agent-runner/src/task/change.rs`。tests `crates/agent-std/tests/base/packs_result.rs`、`crates/agent-runner/tests/base/exec_direct_pack.rs`。[change](../../tasks/p15-2a-base.json#L1521) 5 项，[write](../../tasks/p15-2a-base.json#L1527) 1 项。
- 整卡附项 [benign](../../tasks/p15-2a-base.json#L1512) 3。[挑战 5](../../tasks/_p15-challenges.json#L81)。外环[主责 / by](goal-outer.md) 0 / 4。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-base.json#L1529) 1=9、2=1,2,3,4、3=5、4=6,7,8、5=11,13,12、6=14,17,16、7=15、8=10。[点名](../../tasks/p15-2a-base.json#L1440) 1 `output_must_match_its_schema`、2 `official_format_is_checked_on_its_data`、3 `extra_fields_and_no_schema_are_left_alone`、4 `script_without_data_works_as_before`、5 `finished_outside_action_is_not_called_a_failure`、6 `error_table_adds_the_fix_and_retries_once`、7 `only_passing_trouble_is_tried_again`、8 `outside_actions_are_not_repeated_by_us`、9 `first_matching_row_wins`、10 `cut_while_waiting_or_before_the_report`、11 `mcp_and_script_tools_follow_the_same_table`、12 `pack_action_keys_reach_the_gate`、13 `pack_limits_reach_every_command`、14 `tool_step_stops_for_a_sign_in`、15 `tool_step_borrows_the_tools_own_format`、16 `next_step_reads_the_scripts_data`、17 `finished_step_with_a_bad_output_is_shown_to_you`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test base packs_result:: && cargo nextest run -p agent-runner --features testkit --test base exec_direct_pack::`。绿 同命令。

### P15-B49

**包的进程只拿到清单写的网址和文件** · 批 2A · 无 kind · L · 49 轮 · 扩选替删组控 · [原件 L1539](../../tasks/p15-2a-base.json#L1539) · 原批 2A

- 设计 [模块 4.4](10-modules.md#L123)，[读](../../tasks/p15-2a-base.json#L1551) `base-9-1`、`box-8-2`、`box-2-1`、`box-2-4`、`base-9-2`。B-295 的名单和文件、box.md E-216 里 sandbox 的名单和文件、E-217。B-110 里停 MCP 服务。
- 卡约 包进程同时受清单和会话权限约束，撤用后关闭驻留服务，未声明网络一律离线。拒绝 把主会话可读的整个家目录直接交给包。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 14 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) PAK-02。片 packs-2A-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　只藏用例里那几个名字、换个文件名就漏的写法。用 `undeclared_net_means_offline` 锁住“三样各跑一次。会话自己的 bash 连一次”的实际结果。与 `the_file_you_named_can_be_read` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 把主会话可读的整个家目录直接交给包 仍能过，重开此卡断言与实跑证据。

- 等 P15-B23、P15-B26、P15-B27、P15-B48、P15-C01、P15-E14、P15-E27。隐式等 P15-G05、P15-X41。解锁 P15-X09。
- [上游](../../tasks/p15-2a-base.json#L1616) `short_of` ← P15-B48、`for_command` ← P15-E14、`Proxy` ← P15-E13、`for_place` ← P15-E27、`pool` ← P15-C01、`landlock`、`hook` ← P15-B26。直接使用者 P15-B51。
- 写集 edits `crates/agent-std/src/setup/packs/narrow.rs`、`crates/agent-std/src/env/sandbox.rs`、`crates/agent-std/src/env/proxy.rs`、`crates/agent-std/src/env/view.rs`、`crates/agent-std/src/mcp/pool.rs`。tests `crates/agent-std/tests/base/os_pack_narrow.rs`。[change](../../tasks/p15-2a-base.json#L1624) 6 项，[write](../../tasks/p15-2a-base.json#L1631) 0 项。
- 整卡附项 [benign](../../tasks/p15-2a-base.json#L1612) 7、[evidence](../../tasks/p15-2a-base.json#L1613) 1。[挑战 4](../../tasks/_p15-challenges.json#L83)。外环[主责 / by](goal-outer.md) 0 / 3。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-base.json#L1632) 1=3,9、2=4,6,5、3=8,14、4=2、5=1,7、6=10,11、7=13。组外 12。[点名](../../tasks/p15-2a-base.json#L1552) 1 `undeclared_net_means_offline`、2 `listed_sites_only_for_that_pack`、3 `pack_sees_only_what_it_wrote_down`、4 `the_file_you_named_can_be_read`、5 `folder_you_agreed_to_is_open_for_that_run`、6 `named_file_must_be_visible_to_the_chat`、7 `resident_server_says_why_it_cannot_see_a_file`、8 `common_programs_start_with_home_hidden`、9 `read_home_means_what_the_chat_sees`、10 `free_preset_still_holds_packs`、11 `packs_that_asked_still_work`、12 `your_own_config_is_untouched` ✓、13 `turning_a_pack_off_stops_its_servers`、14 `narrow_adds_no_slow_step`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test base os_pack_narrow::`。绿 同命令。

### P15-B57

**从发信以前分出去，记得后来发过什么** · 批 2A · 无 kind · L · 49 轮 · 删控复 · [原件 L1276](../../tasks/p15-2a-base.json#L1276) · 原批 2A

- 设计 [模块 4.8](10-modules.md#L194)，[读](../../tasks/p15-2a-base.json#L1288) `runner-14`、`act-5-3`、`act-5-2`、`base-13-3`。runner.md R-221（帮手做过的归 P15-B32、P15-S46）、R-222。act.md 5.3 的 did 记录。
- 卡约 从外发前分支并重启，分支及助手识别后续已发送对象，批量重复外发只询问一次。拒绝 按分支日志截点截掉原会话后续已送达记录。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 2，例 [permissions.rs](../../../crates/agent-std/src/ext/permissions.rs)。测试 26 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) API-03。片 chat-2A-2。功能点名 —，例名反查 —，场景 —。

**保留理由**　收件人拆分、只留最后一次这两步写错，样例碰巧过了。用 `cut_while_branching` 锁住“branch 断在 log.append.before、log.append.after 各一次。重开。再分一次”的实际结果。与 `branch_after_the_mail_carries_nothing` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 按分支日志截点截掉原会话后续已送达记录 仍能过，重开此卡断言与实跑证据。

- 等 P15-B28、P15-P18、P15-R22、P15-T34。隐式等 P15-G05、P15-X41。解锁 P15-B32、P15-B54、P15-X09、P15-X30。
- [上游](../../tasks/p15-2a-base.json#L1400) `branch` ← P15-R22、`Actions` ← P15-P07、`judge` ← P15-P05、`run_script` ← P15-T34、`fork` ← P15-B28、`ToolStarted`、`抄附件：同一块盘上系统自己会写时复制，不引库`、`check` ← P15-P18。直接使用者 P15-B32、P15-B54、P15-B58、P15-B56、P15-S46。
- 写集 owns `crates/agent-std/src/setup/done.rs`。edits `crates/agent-runner/src/task/fork.rs`、`crates/agent-std/src/ext/actions.rs`、`crates/agent-std/src/ext/permissions.rs`、`crates/agent-std/src/setup/plan.rs`、`crates/agent-cli/src/interactive.rs`。tests `crates/agent-std/tests/base/act_done.rs`、`crates/agent-runner/tests/base/fork_done.rs`、`crates/agent-cli/tests/base/fork_done.rs`。[change](../../tasks/p15-2a-base.json#L1409) 6 项，[write](../../tasks/p15-2a-base.json#L1416) 1 项。
- 整卡附项 [benign](../../tasks/p15-2a-base.json#L1396) 6、[evidence](../../tasks/p15-2a-base.json#L1397) 1。[挑战 5](../../tasks/_p15-challenges.json#L90)。外环[主责 / by](goal-outer.md) 0 / 5。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-base.json#L1418) 1=1,2、2=3、3=4,5,7,8,9,24、4=10,26、5=11,13,14,15,17,25、6=12,20,18、7=21,22,23。组外 6、16、19。[点名](../../tasks/p15-2a-base.json#L1289) 1 `unasked_send_leaves_a_record`、2 `stopped_for_lack_of_rights_leaves_a_record`、3 `later_actions_table`、4 `branch_carries_what_happened_later`、5 `attachments_come_along_with_the_branch`、6 `branch_after_the_mail_carries_nothing` ✓、7 `branch_of_a_branch_keeps_both`、8 `first_line_can_be_refitted`、9 `mail_sent_inside_a_script_counts`、10 `note_reaches_you_and_the_model`、11 `second_mail_asks_once_then_goes`、12 `resending_to_twenty_asks_once`、13 `same_content_is_said`、14 `free_preset_asks_too`、15 `no_is_no_until_you_say_yes`、16 `nobody_else_is_asked_about` ✓、17 `one_of_two_people_already_got_it`、18 `unknown_helper_asks_once_for_each_person`、19 `ordinary_chat_is_as_before` ✓、20 `deploy_again_after_branching_is_free`、21 `helper_of_the_branch_asks_too`、22 `helper_is_not_asked_again`、23 `cannot_ask_says_how`、24 `cut_while_branching`、25 `still_asks_after_a_restart`、26 `retry_after_a_sent_mail`。
- —。红 `cargo nextest run -p agent-std --features testkit --test base act_done:: && cargo nextest run -p agent-runner --features testkit --test base fork_done:: && cargo nextest run -p agent-cli --test base fork_done::`。绿 同命令。

### P15-B32

**/agents、flow: 命令、对话里换备用、叫子 agent 时用的是这个对话的模型** · 批 2B · 无 kind · M · 53 轮 · 选控复 · [原件 L6](../../tasks/p15-2b-base.json#L6) · 原批 2B

- 设计 [模块 4.7](10-modules.md#L170)，[读](../../tasks/p15-2b-base.json#L18) `base-10-2`、`base-13-3`、`base-15-1`、`route-4-3`、`team-3`。B-135、B-187，B-190 最后一句。runner.md R-221 里帮手做过的（helpers）、/retry 只说过一句的。
- 卡约 对话启动流程且子助手沿用会话选定模型，切换备用后保留行动记录。拒绝 始终读取全局默认模型派给临时助手。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 2，例 [interactive.rs](../../../crates/agent-cli/src/interactive.rs)。测试 16 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) PAK-04。片 chat-2B。功能点名 —，例名反查 —，场景 —。

**只补验收**　原约　fallback_switches_model_in_chat 保住会话，fallback_blocked_by_unknown_action 拦不明外发。原例未串起切换与已用单次批准。建议补入 cases 和对应施工组。联用 P15-M25 与 P15-P07。先一次批准完成一次动作，再触发同会话切备用。只续对话，不复用原调用的批准，受限备用在发送前复核。理由与反例　保留行动记录不应变成允许换模型后再次执行。
**验收差异**　`review_b32_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。主模型给甲发信并获 once，服务确认后主模型限额。获准备用收到原结果，再以新调用号提出不同正文，批准前累计仅一封。若备用被停则备用零请求。崩溃恢复不重投原动作。取证 `crates/agent-cli/tests/base/slash_team.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-A06、P15-B28、P15-B57、P15-M23、P15-M25、P15-R08。隐式等 P15-G06、P15-X12、P15-X44。解锁 P15-X13。
- [上游](../../tasks/p15-2b-base.json#L90) `may_switch` ← P15-M25、`Calls` ← P15-M06、`list_text` ← P15-A06、`slash` ← P15-B28、`branch_as` ← P15-B57、`submit` ← P15-R08、`rusqlite`。直接使用者 —。
- 写集 edits `crates/agent-cli/src/slash.rs`、`crates/agent-cli/src/interactive.rs`、`crates/agent-cli/src/mail.rs`、`crates/agent-cli/src/oneshot.rs`、`crates/agent-cli/src/cmd/session.rs`、`crates/agent-runner/src/task/fork.rs`。tests `crates/agent-cli/tests/base/slash_team.rs`。[change](../../tasks/p15-2b-base.json#L98) 6 项，[write](../../tasks/p15-2b-base.json#L105) 0 项。
- 整卡附项 [benign](../../tasks/p15-2b-base.json#L86) 2、[evidence](../../tasks/p15-2b-base.json#L87) 2。[挑战 10](../../tasks/_p15-challenges.json#L66)。外环[主责 / by](goal-outer.md) 0 / 3。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-base.json#L106) 1=1,2、2=3、3=4,8,10,5,6、4=11,12、5=7,13、6=14、7=15,16。组外 9。[点名](../../tasks/p15-2b-base.json#L19) 1 `command_starts_flow`、2 `untrusted_flow_command_refused`、3 `agents_does_not_start_the_service`、4 `fallback_switches_model_in_chat`、5 `listed_refusal_switches_in_chat`、6 `your_chooser_is_asked_in_a_chat_too`、7 `mail_waits_while_a_call_is_open`、8 `fallback_blocked_by_unknown_action`、9 `plain_command_unaffected` ✓、10 `pricier_model_is_said_in_chat`、11 `quota_in_chat_continues_at_reset`、12 `talking_again_retries_a_limited_model`、13 `typing_during_a_wait_lets_the_call_go`、14 `helpers_get_what_this_chat_is_using`、15 `mail_sent_by_a_helper_is_remembered_too`、16 `starting_over_remembers_too`。
- —。红 `cargo nextest run -p agent-cli --test base slash_team::`。绿 同命令。

### P15-B51

**包带的常驻服务。包带模型** · 批 2B · 无 kind · L · 47 轮 · 扩选替删组控 · [原件 L116](../../tasks/p15-2b-base.json#L116) · 原批 2B

- 设计 [模块 4.4](10-modules.md#L123)，[读](../../tasks/p15-2b-base.json#L128) `base-9-8`、`box-5`、`route-5-3`、`connect-2`。第 9.8 节，box.md E-219，route.md M-183。
- 卡约 包服务就绪后才接模型请求，跨会话复用，空闲回收，重启换新凭据。拒绝 健康检查未成功便把用户首条请求送给服务。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 13 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) PAK-06。片 packs-2B。功能点名 —，例名反查 —，场景 —。

**只补验收**　原约　turning_a_pack_off_lets_the_answer_finish 原例要求覆盖停用和清数据时等在途回答，B-300 还规定升级时停旧服务。建议补入 cases 和对应施工组。补已有两会话复用一服务时升级的顺序，区分旧流收尾、禁止分派新请求和新版本就绪。理由与反例　同一服务名下若直接复用旧进程，模型条目已更新也可能把下一请求发给原服务。
**验收差异**　`review_b51_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。旧流尚未结束时升级，旧流只交一次，旧服务不收后续新请求。新服务就绪后收到新会话请求，旧进程按原时限退出，重启后不复活旧实例。取证 `crates/agent-std/tests/base/os_pack_serve.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-E27、P15-M07、P15-R19。隐式等 P15-G06。解锁 P15-B52、P15-C39、P15-X13、P15-X30。
- [上游](../../tasks/p15-2b-base.json#L189) `target` ← P15-M06、`for_place` ← P15-E27、`narrow` ← P15-B49、`--forward` ← P15-E14、`pool` ← P15-C01、`mode` ← P15-S04、`reqwest`。非前置引用 P15-B49 断网、只通名单、看得到哪些文件，照它给的、P15-C01 停的次序、连着崩的间隔照它的做法。直接使用者 P15-B52、P15-C39。
- 写集 owns `crates/agent-std/src/setup/packs/serve.rs`。edits `crates/agent-std/src/provider/calls.rs`、`crates/agent-std/src/env/os_inside.rs`、`crates/agent-std/src/env/sandbox.rs`、`crates/agent-runner/src/drive/idle.rs`、`crates/agent-gateway/src/mode.rs`、`crates/agent-gateway/tests/gateway/gateway_boot.rs`。tests `crates/agent-std/tests/base/os_pack_serve.rs`。[change](../../tasks/p15-2b-base.json#L197) 6 项，[write](../../tasks/p15-2b-base.json#L204) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-base.json#L185) 2、[evidence](../../tasks/p15-2b-base.json#L186) 1。[挑战 4](../../tasks/_p15-challenges.json#L84)。外环[主责 / by](goal-outer.md) 0 / 5。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-base.json#L206) 1=1,6,13、2=4,5、3=7,8、4=2、5=3、6=12、7=9,11、8=10。[点名](../../tasks/p15-2b-base.json#L129) 1 `service_starts_once_and_stops_when_idle`、2 `socket_reaches_a_service_with_no_network`、3 `service_on_a_socket_opens_no_port`、4 `service_that_never_gets_ready`、5 `taken_port_is_tried_again`、6 `slow_service_is_waited_for`、7 `killed_service_comes_back`、8 `killed_host_leaves_no_service`、9 `always_service_lives_with_the_gateway`、10 `channel_service_gets_a_fresh_token_each_start`、11 `service_that_keeps_stopping_is_said_once`、12 `turning_a_pack_off_lets_the_answer_finish`、13 `ready_path_is_asked_until_it_says_yes`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test base os_pack_serve:: && cargo nextest run -p agent-gateway --features testkit --test gateway gateway_boot::`。绿 同命令。

### P15-B52

**pack new 抄样板，pack check --run 自测** · 批 2B · 无 kind · M · 48 轮 · 扩选替删组控 · [原件 L216](../../tasks/p15-2b-base.json#L216) · 原批 2B

- 设计 [模块 4.4](10-modules.md#L123)，[读](../../tasks/p15-2b-base.json#L228) `base-9-4`、`base-10-3`、`base-9-8`、`base-9-2`。第 9.4 节里 B-303、B-304。第 9.2 节 B-319 里卸载以后列出还指着它的那几行。样板放 tests/data/drill/plugin/&lt;种类&gt;/。
- 卡约 样板包可从空目录生成并实跑，损坏项定位到规则，移除前列出仍在引用的配置。拒绝 只验清单语法就声称模型服务已可用。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 4，例 [Cargo.toml](../../../crates/agent-cli/Cargo.toml)。测试 9 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) PAK-06。片 packs-2B。功能点名 —，例名反查 —，场景 —。

**校正原义**　原约　accept 写移除前列依赖，B-319 与实际命令输出时点不同。拟改下列指明的字段。accept 明写“移除前计算，按原命令移除后列出仍在引用的位置”。无副作用的移除前预览另审。已有 --purge 仍按 B-108，普通卸载只做 1、2、4，不推迟既定清理。理由与反例　把事后报告当可取消预检会误导使用者。
**验收差异**　`review_b52_contract`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。保留 removing_a_pack_lists_what_still_points_at_it。预置外部引用，移除后报告列全，生成物与配置不误删。另审预检时才要求未确认零变动。取证 `crates/agent-cli/tests/base/pack_kit.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-B25、P15-B26、P15-B28、P15-B51、P15-D25、P15-D30、P15-E37、P15-M29、P15-M32、P15-V03。隐式等 P15-G06、P15-X43。解锁 P15-X13、P15-X28、P15-X42。
- [上游](../../tasks/p15-2b-base.json#L274) `run_tool_suite` ← P15-D25、`run_env_suite` ← P15-D30、`run_verifier_suite` ← P15-V03、`check` ← P15-M29、`up` ← P15-B51、`remove` ← P15-B25、`样板编进程序，不用另带文件`、`switch` ← P15-B28、`hooks` ← P15-B26。直接使用者 P15-X28、P15-X42、P15-X43、P15-C39。
- 写集 owns `crates/agent-cli/src/pack_kit.rs`。edits `crates/agent-cli/src/cmd/pack.rs`、`crates/agent-cli/Cargo.toml`、`crates/agent-runtime/Cargo.toml`、`crates/agent-runner/Cargo.toml`、`crates/agent-runtime/src/lib.rs`、`crates/agent-runtime/src/testkit/mod.rs`、`crates/agent-runner/src/verify/suite.rs`、`crates/agent-std/src/setup/packs/layer.rs`。tests `crates/agent-cli/tests/base/pack_kit.rs`。fixtures `tests/data/drill/plugin/`。[change](../../tasks/p15-2b-base.json#L284) 8 项，[write](../../tasks/p15-2b-base.json#L293) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-base.json#L269) 1、[evidence](../../tasks/p15-2b-base.json#L270) 1。[挑战 3](../../tasks/_p15-challenges.json#L85)。外环[主责 / by](goal-outer.md) 0 / 4。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-base.json#L295) 1=2,5、2=1,3,6、3=4、4=7,8、5=9。[点名](../../tasks/p15-2b-base.json#L229) 1 `every_kind_passes_its_own_check`、2 `templates_are_the_drill_files`、3 `broken_plugin_says_which_rule`、4 `run_stays_inside_the_pack_limits`、5 `new_refuses_to_overwrite`、6 `skill_only_pack_has_nothing_to_run`、7 `model_service_is_asked_a_real_question`、8 `pack_cannot_call_its_model_local`、9 `removing_a_pack_lists_what_still_points_at_it`。
- linux、macos、windows。红 `cargo nextest run -p agent-cli --test base pack_kit::`。绿 同命令。

### P15-B31

**上次能用的配置、安全启动** · 批 4 · 无 kind · M · 76 轮 · 扩选替删组控 · [原件 L6](../../tasks/p15-4-base.json#L6) · 原批 4

- 设计 [模块 4.2](10-modules.md#L91)，[读](../../tasks/p15-4-base.json#L18) `base-6-4`、`base-6-3`、`base-8`、`base-13-2`、`gateway-11-2`。B-72a、B-72b。B-204 的两条不许误伤。
- 卡约 损坏配置后安全启动只读上次成功打开会话的快照，无快照不发请求。拒绝 仅解析通过便覆盖上次可用配置。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 3，例 [run.rs](../../../crates/agent-cli/src/run.rs)。测试 9 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CAT-02。片 care-4。功能点名 —，例名反查 —，场景 —。

**保留理由**　--safe 只躲开了乱码，别的坏法照样开不起来。用 `crash_while_writing_last_good_keeps_old` 锁住“①临时文件写完、改名前断电 ②改名后断电”的实际结果。与 `safe_changes_no_file` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 仅解析通过便覆盖上次可用配置 仍能过，重开此卡断言与实跑证据。

- 等 P15-B13、P15-B36、P15-S41。隐式等 P15-G08。解锁 P15-B39、P15-B58、P15-S36、P15-S37、P15-X21。
- [上游](../../tasks/p15-4-base.json#L63) `snap` ← P15-B12、`Apps` ← P15-B13、`Vault` ← P15-B36、`finish_restore` ← P15-S41、`rename_replace`。直接使用者 P15-B58、P15-B39、P15-S36、P15-S37。
- 写集 owns `crates/agent-std/src/setup/last_good.rs`。edits `crates/agent-std/src/setup/apps.rs`、`crates/agent-cli/src/run.rs`、`crates/agent-cli/src/open.rs`、`crates/agent-cli/src/args.rs`。tests `crates/agent-std/tests/base/setup_last_good.rs`、`crates/agent-cli/tests/base/safe_mode.rs`。[change](../../tasks/p15-4-base.json#L69) 4 项，[write](../../tasks/p15-4-base.json#L74) 1 项。
- 整卡附项 [benign](../../tasks/p15-4-base.json#L59) 3、[evidence](../../tasks/p15-4-base.json#L60) 1。[挑战 4](../../tasks/_p15-challenges.json#L65)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-base.json#L76) 1=1,4,6、2=2、3=3,5,7。组外 8、9。[点名](../../tasks/p15-4-base.json#L19) 1 `last_good_is_the_one_that_opened_a_session`、2 `gc_never_removes_last_good`、3 `safe_uses_last_good_model`、4 `broken_config_never_becomes_last_good`、5 `safe_without_last_good_says_what_is_missing`、6 `crash_while_writing_last_good_keeps_old`、7 `safe_changes_no_file`、8 `version_and_help_ignore_restore` ✓、9 `chat_opens_right_after_restore` ✓。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test base setup_last_good:: && cargo nextest run -p agent-cli --test base safe_mode::`。绿 同命令。

### P15-B35

**记忆和项目的开关** · 批 4 · 无 kind · M · 82 轮 · 扩选替删组控 · [原件 L81](../../tasks/p15-4-base.json#L81) · 原批 4

- 设计 [模块 4.2](10-modules.md#L91)，[读](../../tasks/p15-4-base.json#L93) `base-13-3`、`base-6-4`、`memory-2-4`、`memory-6-1`、`00-10-1`。B-198、B-199，B-200 里调 echoes 那一句。B-307。
- 卡约 会话删除跨重启清除关联记忆，擦除未完成前拦新记忆，保留选项单测。拒绝 只删主记录未清除回声副本。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 2，例 [args.rs](../../../crates/agent-cli/src/args.rs)。测试 15 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) PAK-04。片 memory-4。功能点名 —，例名反查 —，场景 —。

**保留理由**　答案只认用例里那几种写法。用 `session_delete_crash_points` 锁住“① 拿到锁后、memory forget 发出前断电 ②发出后、会话删掉前断电 ③会话删掉后断电。①②再跑一次同一条命令”的实际结果。与 `no_flags_no_change` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 只删主记录未清除回声副本 仍能过，重开此卡断言与实跑证据。

- 等 P15-N09、P15-N12、P15-N24、P15-N25。隐式等 P15-G08。解锁 P15-N20、P15-N22、P15-S37、P15-X21、P15-X30。
- [上游](../../tasks/p15-4-base.json#L161) `memory` ← P15-N06、`find` ← P15-N12、`echoes` ← P15-N09、`slash` ← P15-B28、`InputPrinter` ← P15-B38、`lock` ← P15-B18。非前置引用 P15-N06 /memory search 这些原样转给它，不另写。直接使用者 P15-B54、P15-N20、P15-N22。
- 写集 edits `crates/agent-cli/src/args.rs`、`crates/agent-cli/src/slash.rs`、`crates/agent-cli/src/interactive.rs`、`crates/agent-cli/src/cmd/session.rs`、`crates/agent-std/src/setup/dirs.rs`、`crates/agent-std/src/setup/load.rs`。tests `crates/agent-cli/tests/base/memory_flags.rs`、`crates/agent-std/tests/base/setup_extra_layer.rs`。[change](../../tasks/p15-4-base.json#L168) 6 项，[write](../../tasks/p15-4-base.json#L175) 0 项。
- 整卡附项 [benign](../../tasks/p15-4-base.json#L157) 2、[evidence](../../tasks/p15-4-base.json#L158) 1。[挑战 4](../../tasks/_p15-challenges.json#L69)。外环[主责 / by](goal-outer.md) 0 / 4。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-base.json#L176) 1=1、2=2,3,15、3=4,5,13、4=6,7,8、5=14、6=9,10。组外 11、12。[点名](../../tasks/p15-4-base.json#L94) 1 `private_flag_labels_session`、2 `memory_and_project_commands_forward`、3 `slash_memory_talks_about_this_chat`、4 `noted_line_and_the_three_answers`、5 `a_failed_answer_can_be_given_again`、6 `session_delete_forgets_memory`、7 `session_delete_can_keep_memories`、8 `session_delete_crash_points`、9 `extra_layer_overrides_without_touching_files`、10 `extra_layer_missing_dir`、11 `pending_erase_stops_new_memory` ✓、12 `no_flags_no_change` ✓、13 `noted_never_holds_up_the_chat`、14 `erase_takes_echoes_too`、15 `slash_project_name_switches`。
- —。红 `cargo nextest run -p agent-cli --test base memory_flags:: && cargo nextest run -p agent-std --features testkit --test base setup_extra_layer::`。绿 同命令。

### P15-B39

**使用说明，上手、许可、接服务、出错** · 批 4 · 无 kind · M · 81 轮 · 扩选控 · [原件 L627](../../tasks/p15-4-base.json#L627) · 原批 4

- 设计 [模块 4.9](10-modules.md#L217)，[读](../../tasks/p15-4-base.json#L639) `base-13-5`、`00-12`、`00-10-4`。第 13.5 节（B-215 的四份、B-216）。
- 卡约 按上手指南真实执行首个工作，错误指令点名，示例输出不当命令执行。拒绝 只做参数解析而不验证实际交付。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 6 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) BASE-16。片 chat-4。功能点名 —，例名反查 —，场景 —。

**保留理由**　命令都对，人照着做还是卡住。用 `made_up_command_is_named` 锁住“跑同一个检查”的实际结果。与 `placeholders_and_output_are_skipped` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 只做参数解析而不验证实际交付 仍能过，重开此卡断言与实跑证据。

- 等 P15-B31、P15-C39、P15-S22。隐式等 P15-G08。解锁 P15-B40、P15-X21。
- [上游](../../tasks/p15-4-base.json#L671) `Args`、`load` ← P15-B12、`setup` ← P15-S22、`docs/guide` ← P15-G08、`notify` ← P15-C18、`safe` ← P15-B31。直接使用者 P15-B40。
- 写集 owns `docs/guide/start.md`、`docs/guide/allow.md`、`docs/guide/connect.md`、`docs/guide/fix.md`。tests `crates/agent-cli/tests/base/guide_commands.rs`。[change](../../tasks/p15-4-base.json#L678) 0 项，[write](../../tasks/p15-4-base.json#L679) 4 项。
- 整卡附项 [benign](../../tasks/p15-4-base.json#L667) 1、[evidence](../../tasks/p15-4-base.json#L668) 1。[挑战 3](../../tasks/_p15-challenges.json#L73)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-base.json#L684) 1=1,4,5、2=3、3=2、4=6。[点名](../../tasks/p15-4-base.json#L640) 1 `every_guide_command_parses`、2 `every_guide_command_really_runs`、3 `start_guide_gets_the_first_job_done`、4 `made_up_command_is_named` ✓、5 `placeholders_and_output_are_skipped` ✓、6 `six_guides_are_short`。
- —。红 `cargo nextest run -p agent-cli --test base guide_commands::`。绿 同命令。

### P15-B40

**使用说明，自动化、不写代码的做法** · 批 4 · 无 kind · S · 82 轮 · 扩选控 · [原件 L691](../../tasks/p15-4-base.json#L691) · 原批 4

- 设计 [模块 4.9](10-modules.md#L217)，[读](../../tasks/p15-4-base.json#L703) `base-13-5`、`base-8`、`base-10-3`、`box-7`、`route-10`。第 13.5 节（B-215 的两份、B-217）。
- 卡约 实跑钩子和配置配方，风险命令询问，正常调用放行，手机号遮盖而订单号保留。拒绝 统一抹去全部数字令订单内容丢失。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 7 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) PAK-06。片 chat-4。功能点名 —，例名反查 —，场景 —。

**保留理由**　遮号码的做法只认得测试里那个号码。用 `firewall_recipe_only_asks` 锁住“跑一次”的实际结果。与 `firewall_recipe_leaves_normal_calls_alone` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 统一抹去全部数字令订单内容丢失 仍能过，重开此卡断言与实跑证据。

- 等 P15-B39。隐式等 P15-G08。解锁 P15-X21。
- [上游](../../tasks/p15-4-base.json#L739) `docs/guide` ← P15-B39、`hooks` ← P15-B26、`secret` ← P15-B36、`engine` ← P15-M32、`environments` ← P15-E37。直接使用者 —。
- 写集 owns `docs/guide/automate.md`、`docs/guide/recipes.md`。tests `crates/agent-cli/tests/base/guide_recipes.rs`。[change](../../tasks/p15-4-base.json#L745) 0 项，[write](../../tasks/p15-4-base.json#L746) 2 项。
- 整卡附项 [benign](../../tasks/p15-4-base.json#L735) 2、[evidence](../../tasks/p15-4-base.json#L736) 1。[挑战 2](../../tasks/_p15-challenges.json#L74)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-base.json#L749) 1=1、2=2,3,4、3=5,6,7。[点名](../../tasks/p15-4-base.json#L704) 1 `recipe_secrets_are_read`、2 `recipe_hooks_answer_in_our_format`、3 `firewall_recipe_only_asks`、4 `firewall_recipe_leaves_normal_calls_alone`、5 `recipe_configs_load`、6 `recipe_automate_table_accepts_five_rows`、7 `recipe_masks_phone_numbers_in_answers`。
- —。红 `cargo nextest run -p agent-cli --test base guide_recipes::`。绿 同命令。

### P15-B54

**临时对话** · 批 4 · 无 kind · L · 84 轮 · 删控复 · [原件 L185](../../tasks/p15-4-base.json#L185) · 原批 4

- 设计 [模块 4.8](10-modules.md#L194)，[读](../../tasks/p15-4-base.json#L197) `base-12-3`、`base-13-3`、`memory-2-4`、`act-8-3`。第 12.3 节。终端接着 Gateway 时 /keep、/sources 换成哪条命令（runner.md R-223）。
- 卡约 临时对话关窗或意外中断后清理助手副本，转为普通时保住在途结果。拒绝 清扫失联会话时连活跃临时聊天一起删除。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 3，例 [jsonl_line.rs](../../../crates/agent-std/src/store/jsonl_line.rs)。测试 19 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) API-06。片 chat-4。功能点名 12.3，例名反查 12.3，场景 —。

**保留理由**　有一种关法或换法漏删，或把平常对话也扫掉。用 `killed_temporary_chat_is_gone_next_time` 锁住“openagent 开一个平常的对话，等提示符出来，再等后台那一趟做完”的实际结果。与 `sweep_leaves_the_living_alone` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 清扫失联会话时连活跃临时聊天一起删除 仍能过，重开此卡断言与实跑证据。

- 等 P15-B57、P15-S37。隐式等 P15-G08。解锁 P15-S46、P15-X21、P15-X30。
- [上游](../../tasks/p15-4-base.json#L282) `branch_as` ← P15-B57、`delete` ← P15-B53、`lock_holder` ← P15-B01、`diff` ← P15-P08、`chat_gateway` ← P15-S37、`memory` ← P15-B35。直接使用者 P15-S46。
- 写集 owns `crates/agent-std/src/setup/temp.rs`。edits `crates/agent-std/src/store/jsonl_line.rs`、`crates/agent-cli/src/args.rs`、`crates/agent-cli/src/slash.rs`、`crates/agent-cli/src/interactive.rs`、`crates/agent-cli/src/chat_gateway.rs`。tests `crates/agent-std/tests/base/setup_temp.rs`、`crates/agent-cli/tests/base/temp_chat.rs`。[change](../../tasks/p15-4-base.json#L289) 5 项，[write](../../tasks/p15-4-base.json#L295) 1 项。
- 整卡附项 [benign](../../tasks/p15-4-base.json#L278) 4、[evidence](../../tasks/p15-4-base.json#L279) 1。[挑战 5](../../tasks/_p15-challenges.json#L87)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-base.json#L297) 1=1,5、2=4、3=11,17、4=2,6,3、5=9,10,7、6=12,13,15,16、7=14,8、8=18。组外 19。[点名](../../tasks/p15-4-base.json#L198) 1 `temporary_chat_lives_apart`、2 `closing_deletes_and_says_what_stays`、3 `helpers_called_from_a_terminal_chat_are_cleared_too`、4 `left_line_table`、5 `temp_is_for_typing`、6 `window_closed_counts_as_closing`、7 `killed_temporary_chat_is_gone_next_time`、8 `memory_cannot_be_turned_on_here`、9 `sweep_leaves_the_living_alone`、10 `ordinary_chats_are_never_swept`、11 `cut_while_wiping`、12 `keep_makes_it_ordinary`、13 `keep_moves_what_is_still_coming`、14 `fork_and_retry_stay_temporary`、15 `keep_too_early_says_why`、16 `cut_while_keeping_loses_nothing`、17 `file_it_wrote_can_still_be_undone`、18 `through_the_gateway_it_asks_the_gateway`、19 `without_temp_nothing_changes` ✓。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test base setup_temp:: && cargo nextest run -p agent-cli --test base temp_chat::`。绿 同命令。

### P15-B55

**把以前的对话搬进来，一个对话单独带走** · 批 4 · 无 kind · L · 78 轮 · 删控复 · [原件 L307](../../tasks/p15-4-base.json#L307) · 原批 4

- 设计 [模块 4.8](10-modules.md#L194)，[读](../../tasks/p15-4-base.json#L319) `base-12-4`、`base-12-5`、`runner-14`、`00-9`。第 12.4 节里搬进来的那一半（B-314 归 P15-B58），B-318。命令行先问 Gateway、不行自己导（runner.md R-223）。
- 卡约 流式导入去重并遮盖粘贴的密钥，中途重启不留半份导出。拒绝 导入中断后重放已落盘对话造成重复。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [jsonl_log.rs](../../../crates/agent-std/src/store/jsonl_log.rs)。测试 19 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) API-07、BASE-15。片 chat-4。功能点名 12.3，例名反查 —，场景 —。

**保留理由**　从 current_node 往上走的写法碰巧对了样例。用 `import_cut_at_every_step` 锁住“在每个 log.append、blob.write 前后和删旧的前后各断一次。重开看列表。同一条命令再敲一次。另跑凭证组，导入缺标记历史、含短码附件及其摘要，断在复扫前后”的实际结果。与 `one_bad_line_does_not_stop_the_rest` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 导入中断后重放已落盘对话造成重复 仍能过，重开此卡断言与实跑证据。

- 等 —。隐式等 P15-G08。解锁 P15-B58、P15-X21、P15-X30。
- [上游](../../tasks/p15-4-base.json#L404) `Row` ← P15-B53、`erase` ← P15-B18、`mask` ← P15-B36、`fetch` ← P15-B41、`Ended`、`serde_json`。直接使用者 P15-B58。
- 写集 owns `crates/agent-std/src/setup/import.rs`、`crates/agent-std/src/setup/import_read.rs`。edits `crates/agent-std/src/setup/sessions.rs`、`crates/agent-std/src/store/jsonl_log.rs`、`crates/agent-cli/src/cmd/session.rs`。tests `crates/agent-std/tests/base/setup_import.rs`、`crates/agent-cli/tests/base/session_import.rs`。fixtures `tests/data/chats/`。[change](../../tasks/p15-4-base.json#L411) 3 项，[write](../../tasks/p15-4-base.json#L415) 2 项。
- 整卡附项 [benign](../../tasks/p15-4-base.json#L399) 2、[evidence](../../tasks/p15-4-base.json#L400) 1。[挑战 4](../../tasks/_p15-challenges.json#L88)。外环[主责 / by](goal-outer.md) 0 / 3。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-base.json#L418) 1=1,2,9、2=3,4,5,6,7、3=8,10、4=12,16、5=13,15,14、6=18、7=17,11、8=19。[点名](../../tasks/p15-4-base.json#L320) 1 `chatgpt_zip_comes_in`、2 `split_export_and_lost_end`、3 `claude_export_comes_in`、4 `coding_agents_folders_come_in`、5 `plain_lines_come_in`、6 `unknown_file_says_what_i_know`、7 `one_bad_line_does_not_stop_the_rest`、8 `one_chat_is_written_before_the_next_is_read`、9 `written_as_exactly_these_events`、10 `pasted_key_is_masked`、11 `an_export_from_someone_else_is_stripped`、12 `yesterdays_chats_stay_on_top`、13 `same_export_twice_changes_nothing`、14 `import_cut_at_every_step`、15 `busy_one_is_named`、16 `wrong_import_is_taken_out_in_one_go`、17 `own_chat_comes_back_whole`、18 `export_cut_leaves_no_half`、19 `import_goes_to_the_gateway_first`。
- —。红 `cargo nextest run -p agent-std --features testkit --test base setup_import:: && cargo nextest run -p agent-cli --test base session_import::`。绿 同命令。

### P15-B56

**这个对话用过哪些资料，哪样别再用** · 批 4 · 无 kind · L · 80 轮 · 删控复 · [原件 L514](../../tasks/p15-4-base.json#L514) · 原批 4

- 设计 [模块 4.8](10-modules.md#L194)，[读](../../tasks/p15-4-base.json#L526) `base-12-5`、`act-6-4`、`act-5-1`、`route-1-3`。第 12.5 节（B-318 除外）。
- 卡约 停用资料后本对话及助手不再注入，其他对话仍可访问，重启保留禁用。拒绝 只在主会话列表隐藏却仍交给助手。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [permissions.rs](../../../crates/agent-std/src/ext/permissions.rs)。测试 17 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) API-08。片 chat-4。功能点名 —，例名反查 —，场景 —。

**保留理由**　说抹掉了，内容块、摘要或锁文件旁边还有原文。用 `cut_between_blocking_and_erasing` 锁住“断在 away 落盘前、落盘后、erase 改名后。重开看单子。同一条再敲一次”的实际结果。与 `build_still_reads_the_file` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 只在主会话列表隐藏却仍交给助手 仍能过，重开此卡断言与实跑证据。

- 等 —。隐式等 P15-G08。解锁 P15-N29、P15-S47、P15-X21。
- [上游](../../tasks/p15-4-base.json#L603) `erase` ← P15-B18、`labels` ← P15-P15、`judge` ← P15-P05、`slash` ← P15-B28、`inner` ← P15-T34、`forget_typed` ← P15-B53、`stop` ← P15-B57。直接使用者 P15-S47、P15-N29。
- 写集 owns `crates/agent-std/src/setup/sources.rs`。edits `crates/agent-std/src/ext/labels.rs`、`crates/agent-std/src/ext/permissions.rs`、`crates/agent-std/src/setup/plan.rs`、`crates/agent-cli/src/cmd/session.rs`、`crates/agent-cli/src/slash.rs`。tests `crates/agent-std/tests/base/setup_sources.rs`、`crates/agent-cli/tests/base/chat_sources.rs`。[change](../../tasks/p15-4-base.json#L611) 5 项，[write](../../tasks/p15-4-base.json#L617) 1 项。
- 整卡附项 [benign](../../tasks/p15-4-base.json#L599) 2、[evidence](../../tasks/p15-4-base.json#L600) 1。[挑战 4](../../tasks/_p15-challenges.json#L89)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-base.json#L619) 1=1,2,3、2=4,5,6、3=7,8,16,15、4=9,12,13,14、5=10,11、6=17。[点名](../../tasks/p15-4-base.json#L527) 1 `every_kind_shows_once`、2 `new_kinds_need_no_change_here`、3 `script_and_helper_reads_are_told_apart`、4 `list_is_printed_like_this`、5 `look_shows_what_it_read_then`、6 `bad_number_and_empty_list`、7 `dropped_text_is_gone_and_stays_out`、8 `your_words_beside_a_file_are_named_first`、9 `page_and_connection_stay_out_too`、10 `helper_cannot_read_it_either`、11 `use_again_opens_the_door`、12 `build_still_reads_the_file`、13 `the_same_file_in_another_chat_is_untouched`、14 `private_mark_does_not_go_down`、15 `cut_between_blocking_and_erasing`、16 `dropped_memory_leaves_no_words`、17 `open_elsewhere_says_where`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test base setup_sources:: && cargo nextest run -p agent-cli --test base chat_sources::`。绿 同命令。

### P15-B58

**搬进来的旧对话，接着聊** · 批 4 · 无 kind · M · 79 轮 · 删控复 · [原件 L428](../../tasks/p15-4-base.json#L428) · 原批 4

- 设计 [模块 4.8](10-modules.md#L194)，[读](../../tasks/p15-4-base.json#L440) `base-12-4`、`runner-14`、`auto-7`。B-314，原件只读、抄一份接着聊、用你现在的设置开。“这是旧对话”那句压不掉。保留期只管原件（B-313 最后一条、B-159）。旧话不算你说的（memory.md N-101）。
- 卡约 继续导入对话时只写副本，压缩后原话仍为历史资料且不继承授权。拒绝 导入的工作目录或权限直接控制新会话。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [open.rs](../../../crates/agent-cli/src/open.rs)。测试 11 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) API-07。片 chat-4。功能点名 —，例名反查 —，场景 —。

**保留理由**　抄出来的那份还带着原件的设置，只是用例没看到那一样。用 `cut_while_copying_an_imported_chat` 锁住“session fork 断在抄日志以前、写了一半、写完。各重开再敲一次”的实际结果。与 `kept_time_counts_from_the_import` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 导入的工作目录或权限直接控制新会话 仍能过，重开此卡断言与实跑证据。

- 等 P15-B31、P15-B55。隐式等 P15-G08。解锁 P15-S46、P15-X21、P15-X30。
- [上游](../../tasks/p15-4-base.json#L492) `branch_as` ← P15-B57、`imported` ← P15-B55、`plan` ← P15-B12、`yours` ← P15-B53、`opened` ← P15-B31、`timer` ← P15-W22。直接使用者 P15-S46。
- 写集 edits `crates/agent-std/src/setup/import.rs`、`crates/agent-std/src/setup/sessions.rs`、`crates/agent-std/src/ext/actions.rs`、`crates/agent-cli/src/cmd/session.rs`、`crates/agent-cli/src/open.rs`、`crates/agent-runner/src/exec/session.rs`。tests `crates/agent-std/tests/base/setup_import_go_on.rs`、`crates/agent-cli/tests/base/session_import_go_on.rs`。[change](../../tasks/p15-4-base.json#L499) 6 项，[write](../../tasks/p15-4-base.json#L506) 0 项。
- 整卡附项 [benign](../../tasks/p15-4-base.json#L488) 2、[evidence](../../tasks/p15-4-base.json#L489) 1。[挑战 4](../../tasks/_p15-challenges.json#L91)。外环[主责 / by](goal-outer.md) 0 / 3。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-base.json#L507) 1=1、2=5,6,7,8,9,10、3=3,2、4=4、5=11。[点名](../../tasks/p15-4-base.json#L441) 1 `nobody_can_write_into_the_original`、2 `old_words_are_not_yours`、3 `old_words_stay_old_after_a_compaction`、4 `kept_time_counts_from_the_import`、5 `go_on_in_a_copy`、6 `go_on_where_the_code_is`、7 `imported_file_does_not_pick_the_folder`、8 `rights_in_an_export_do_not_come_along`、9 `a_mail_already_sent_travels_with_the_chat`、10 `cut_while_copying_an_imported_chat`、11 `work_in_the_gateway_counts_too`。
- —。红 `cargo nextest run -p agent-std --features testkit --test base setup_import_go_on:: && cargo nextest run -p agent-cli --test base session_import_go_on::`。绿 同命令。
