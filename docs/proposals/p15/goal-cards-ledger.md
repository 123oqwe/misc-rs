# ledger · 29 张主记录

[首页](goal.md) · [字段规则与全卡索引](goal-index.md) · [执行模板](goal-execute.md) · [依赖](goal-schedule.md) · [专题](goal-gateway.md)

取 c5a21d0。条目中的“验收差异”是审议编号，纠正文义优先沿用原例，提议增量未生效。按原文件内 cases 从 1 开始，施工一栏左边为步骤，右边为用例位置，✓ 为原 expect: pass。点原件看完整输入和步骤，不以转述重写期望。

### P15-L92

**修 #407，五条测试的等法与 store_put 证据** · 批 0 · fix · S · 已合 · 控复 · [原件 L5](../../tasks/p15-0-ledger.json#L5) · 批零验收核档

- 设计 独立修复，[读](../../tasks/p15-0-ledger.json#L21) `06-5`。修 #407，按 #407 最后一张表改五条测试（含 cancel_kills）的等法，并把要看 OA_PERF 的 store_put_blob_vs_count 证据附上。断言和期望值一个字不动。
- 卡约 五条测试按 #407 最后一张表改完，好产品绿，弄坏对应产品处红在原断言上，断言和期望值一个字不动。store_put_blob_vs_count 的证据满足三系统 20 遍。拒绝 删断言、放宽期望值、滤掉错误输出、照 17e9d513 带进滤行比法或靠反复重跑遮住偶发红。
- 实现 有合入记录，基线已有精确 owns/edits 路径 4，例 [env_local.rs](../../../crates/agent-std/tests/env_local.rs)。测试 5 例登记，已有精确测试路径 0。执行 见批零表，单例按原头核。
- [追溯](goal-trace.md) —。片 —。功能点名 —，例名反查 —，场景 —。

**核档**　[合入 1d57243a](https://github.com/123oqwe/misc-rs/commit/1d57243a5d6318279f690ad2d51e453536172a2f)。保留已入主干的 `boundary_exit_keeps_code` 所防回归。后来的卡面不能倒推早期头已经满足。按[原始运行表](goal-baseline.md)核平台和补验证据，若原例在当前主干失效单开修复。

- 等 —。隐式等 —。解锁 —。
- [上游](../../tasks/p15-0-ledger.json#L86) —。直接使用者 —。
- 写集 edits `crates/agent-std/tests/env_local.rs`、`crates/agent-std/tests/mutation_gap_310.rs`、`crates/agent-std/tests/perf.rs`、`crates/agent-cli/tests/box/os_box_trial.rs`。[change](../../tasks/p15-0-ledger.json#L87) 6 项，[write](../../tasks/p15-0-ledger.json#L95) 0 项。
- 整卡附项 [evidence](../../tasks/p15-0-ledger.json#L101) 3。[挑战 1](../../tasks/_p15-challenges.json#L602)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 批零验收，逐条到期更早者从早。
- [施工](../../tasks/p15-0-ledger.json#L96) 1=1,2,3,4,5。[点名](../../tasks/p15-0-ledger.json#L30) 1 `boundary_exit_keeps_code` ✓、2 `cancel_drains_queued_chunks_into_capture` ✓、3 `background_killed` ✓、4 `cancel_kills` ✓、5 `reap_waits_for_stdin_eof` ✓。
- linux、macos、windows。红 `cargo nextest run --workspace --locked`。绿 同命令。

### P15-L93

**修 #435，同一刻多个拨钟等待者取消一个不丢 .next** · 批 0 · fix · S · 已合 · 控复 · [原件 L105](../../tasks/p15-0-ledger.json#L105) · 批零验收核档

- 设计 独立修复，[读](../../tasks/p15-0-ledger.json#L118) `06-5`。修 #435，wait_until_impl 的到期时刻改为按等待者计数，取消一个等待者不把同一刻的另一个等待者的 .next 抹掉。
- 卡约 两个等待者等同一刻，取消一个时 .next 仍是那一刻，另一个到点能醒。两个都取消才删 .next。不同刻取消早的留下晚的。拒绝 取消一个等待者把同一刻另一个还在等的 .next 抹掉，或集合仍只存有没有不记次数。
- 实现 有合入记录，基线已有精确 owns/edits 路径 2，例 [seam.rs](../../../crates/agent-runtime/src/seam.rs)。测试 3 例登记，已有精确测试路径 0。执行 见批零表，单例按原头核。
- [追溯](goal-trace.md) —。片 —。功能点名 —，例名反查 —，场景 —。

**核档**　[合入 aff1786e](https://github.com/123oqwe/misc-rs/commit/aff1786e350b7c27615cc58294c040fa35e6f883)。保留已入主干的 `same_deadline_cancel_one_keeps_next` 所防回归。后来的卡面不能倒推早期头已经满足。按[原始运行表](goal-baseline.md)核平台和补验证据，若原例在当前主干失效单开修复。

- 等 —。隐式等 —。解锁 —。
- [上游](../../tasks/p15-0-ledger.json#L163) —。直接使用者 —。
- 写集 edits `crates/agent-runtime/src/seam.rs`、`crates/agent-runtime/tests/testkit/seam.rs`。[change](../../tasks/p15-0-ledger.json#L164) 2 项，[write](../../tasks/p15-0-ledger.json#L168) 0 项。
- 整卡附项 [benign](../../tasks/p15-0-ledger.json#L121) 1、[evidence](../../tasks/p15-0-ledger.json#L174) 1。[挑战 2](../../tasks/_p15-challenges.json#L603)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 批零验收，逐条到期更早者从早。
- [施工](../../tasks/p15-0-ledger.json#L169) 1=1,2,3。[点名](../../tasks/p15-0-ledger.json#L128) 1 `same_deadline_cancel_one_keeps_next`、2 `cancelling_both_removes_next` ✓、3 `different_deadlines_cancel_early_keeps_late` ✓。
- —。红 `cargo nextest run -p agent-runtime --features testkit --test testkit seam::`。绿 同命令。

### P15-L94

**修 #451，store_list_vs_log_size 量三轮取中间** · 批 0 · fix · S · 已合 · 控复 · [原件 L178](../../tasks/p15-0-ledger.json#L178) · 批零验收核档

- 设计 独立修复，[读](../../tasks/p15-0-ledger.json#L193) `06-5`。修 #451，store_list_vs_log_size 改成整段量三轮，每轮大小两组日志都量，取三个比值的中间那轮。断言、报错的话和 3.0 一个字不动。
- 卡约 好产品设 OA_PERF 连跑 20 遍全绿。list 弄成读完整份日志就红在原来那条断言上。拒绝 放宽 3.0、改断言或报错的话、去掉一组日志、靠反复重跑遮住偶发红。
- 实现 有合入记录，基线已有精确 owns/edits 路径 1，例 [perf.rs](../../../crates/agent-std/tests/perf.rs)。测试 1 例登记，已有精确测试路径 0。执行 见批零表，单例按原头核。
- [追溯](goal-trace.md) —。片 —。功能点名 —，例名反查 —，场景 —。

**核档**　[合入 bef41963](https://github.com/123oqwe/misc-rs/commit/bef419639eec2f8c15e51564899b905e87e38cf9)。保留已入主干的 `store_list_vs_log_size` 所防回归。后来的卡面不能倒推早期头已经满足。按[原始运行表](goal-baseline.md)核平台和补验证据，若原例在当前主干失效单开修复。

- 等 —。隐式等 —。解锁 —。
- [上游](../../tasks/p15-0-ledger.json#L226) —。直接使用者 —。
- 写集 edits `crates/agent-std/tests/perf.rs`。[change](../../tasks/p15-0-ledger.json#L227) 1 项，[write](../../tasks/p15-0-ledger.json#L234) 0 项。
- 整卡附项 [evidence](../../tasks/p15-0-ledger.json#L245) 2。[挑战 1](../../tasks/_p15-challenges.json#L604)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 批零验收，逐条到期更早者从早。
- [施工](../../tasks/p15-0-ledger.json#L235) 1=1。[点名](../../tasks/p15-0-ledger.json#L208) 1 `store_list_vs_log_size` ✓。
- linux。红 `OA_PERF=quick cargo nextest run --release --locked -p agent-std --features testkit --test perf -E 'test(=store_list_vs_log_size)'`。绿 同命令。

### P15-L95

**修 #460，cancel_kills 命令不另起程序** · 批 0 · fix · S · 已合 · 控复 · [原件 L252](../../tasks/p15-0-ledger.json#L252) · 批零验收核档

- 设计 独立修复，[读](../../tasks/p15-0-ledger.json#L269) `06-5`。修 #460，cancel_kills 的命令改成 echo start; while &#91; ${SECONDS:-0} -lt 10 &#93;; do :; done，只改这一句命令，断言一个字不动。
- 卡约 好产品 Windows 3 台各 100 遍、Linux 与 macOS 各 20 遍全绿。cancelled 不置真、取消时不处理（if cancel_now ／／ timeout_now 改成 if timeout_now）、取消时照样置 cancelled 但不杀进程等它自己结束（两处 tree.kill_tree() 都不调、等领头进程去掉 1 秒限期）三处弄坏都红在原断言上。拒绝 滤掉错误输出再比、放宽断言、改期望值、靠反复重跑遮住偶发红。
- 实现 有合入记录，基线已有精确 owns/edits 路径 1，例 [env_local.rs](../../../crates/agent-std/tests/env_local.rs)。测试 1 例登记，已有精确测试路径 0。执行 见批零表，单例按原头核。
- [追溯](goal-trace.md) —。片 —。功能点名 —，例名反查 —，场景 —。

**核档**　[合入 2d0191ec](https://github.com/123oqwe/misc-rs/commit/2d0191ec75e615bc0ee085afa73a24b26e894892)。保留已入主干的 `cancel_kills` 所防回归。后来的卡面不能倒推早期头已经满足。按[原始运行表](goal-baseline.md)核平台和补验证据，若原例在当前主干失效单开修复。

- 等 —。隐式等 —。解锁 —。
- [上游](../../tasks/p15-0-ledger.json#L302) —。直接使用者 —。
- 写集 edits `crates/agent-std/tests/env_local.rs`。[change](../../tasks/p15-0-ledger.json#L303) 1 项，[write](../../tasks/p15-0-ledger.json#L310) 0 项。
- 整卡附项 [evidence](../../tasks/p15-0-ledger.json#L321) 2。[挑战 1](../../tasks/_p15-challenges.json#L605)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 批零验收，逐条到期更早者从早。
- [施工](../../tasks/p15-0-ledger.json#L311) 1=1。[点名](../../tasks/p15-0-ledger.json#L284) 1 `cancel_kills` ✓。
- linux、macos、windows。红 `cargo nextest run --locked -p agent-std --features testkit --test env_local -E 'test(=cancel_kills)'`。绿 同命令。

### P15-L01

**重复调用刹车** · 批 1 · 无 kind · M · 26 轮 · 删控复 · [原件 L6](../../tasks/p15-1-ledger.json#L6) · 原批 1

- 设计 [模块 9.4](10-modules.md#L709)，[读](../../tasks/p15-1-ledger.json#L18) `ledger-13`、`00-9`、`00-10-4`。L-102 到 L-107、L-129。
- 卡约 同一调用重过审批只计一次，跨重启检测重复结果并允许有进展的轮询。拒绝 每次复查都累计次数误停正常会话。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 17 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) LOOP-09。片 permit-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　几样轮着转时把头一圈也数进去，或只认两样一圈，三样一圈、起头不齐就数错。用 `count_survives_power_loss` 锁住“①第 19 个结果落盘前断电 ②第 19 个结果落盘后断电。各自重开，模型继续叫同样的”的实际结果。与 `polling_with_new_output_runs_thirty_times` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 每次复查都累计次数误停正常会话 仍能过，重开此卡断言与实跑证据。

- 等 P15-B04。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-D43、P15-X06。
- [上游](../../tasks/p15-1-ledger.json#L94) `Extension`、`view` ← P15-B04、`Injection` ← P15-B04、`hook_error` ← P15-B04、`FakeTool`、`serde_json`。直接使用者 —。
- 写集 owns `crates/agent-std/src/ext/breaker.rs`。tests `crates/agent-std/tests/ledger/ext_breaker_repeat.rs`。[change](../../tasks/p15-1-ledger.json#L101) 0 项，[write](../../tasks/p15-1-ledger.json#L102) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-ledger.json#L90) 5、[evidence](../../tasks/p15-1-ledger.json#L91) 1。[挑战 3](../../tasks/_p15-challenges.json#L264)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-ledger.json#L104) 1=1,4,8,7,9,10,11、2=3,5、3=2,6、4=12,13、5=15,16,14,17。[点名](../../tasks/p15-1-ledger.json#L19) 1 `third_same_call_is_told_once`、2 `twentieth_is_blocked_and_twenty_first_stops`、3 `three_in_one_batch_count_as_three`、4 `batch_that_jumps_past_three_still_reminds`、5 `same_call_through_the_gate_three_times_counts_once`、6 `count_survives_power_loss`、7 `changed_result_starts_over`、8 `order_of_keys_and_description_do_not_matter`、9 `another_call_or_your_message_breaks_the_row` ✓、10 `polling_with_new_output_runs_thirty_times` ✓、11 `edit_and_test_thirty_rounds` ✓、12 `two_calls_taking_turns_are_a_loop`、13 `cycle_with_a_status_call_is_waiting` ✓、14 `process_task_agent_and_listed_tools_are_not_counted`、15 `repeat_can_be_a_number_or_false`、16 `remind_is_only_a_default`、17 `waiting_with_sleep_is_not_a_loop`。
- —。红 `cargo nextest run -p agent-std --features testkit --test ledger ext_breaker_repeat::`。绿 同命令。

### P15-L02

**总停文件** · 批 1 · 无 kind · M · 11 轮 · 删控复 · [原件 L111](../../tasks/p15-1-ledger.json#L111) · 原批 1

- 设计 [模块 9.4](10-modules.md#L709)，[读](../../tasks/p15-1-ledger.json#L123) `ledger-10`、`04-10`、`00-14-1`、`act-2-1`。L-75、L-76。L-82 到 L-84 只出 read_stops、edit_stops、reset_stops 和扩展里的拦截，对话那半归 P15-B33。L-83 那三样的判断 breaker::waits_for_resume。
- 卡约 并发写入及断电后核对各范围停令，损坏时阻断对外操作。拒绝 损坏文件被解释成用户已全部恢复。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 12 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) BUD-05。片 permit-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　坏文件读到一半，就把已经读出来的几条当数，停了 team:a，却没有全停。用 `crash_while_writing_keeps_a_whole_file` 锁住“①临时文件写完、改名前断电 ②改名后断电。各自重开读，再加一次 all”的实际结果。与 `chat_can_edit_files_during_stop` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 损坏文件被解释成用户已全部恢复 仍能过，重开此卡断言与实跑证据。

- 等 P15-P02。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-B33、P15-L12、P15-L16、P15-R16、P15-S41、P15-X06。
- [上游](../../tasks/p15-1-ledger.json#L179) `replace_file` ← P15-G02、`抢 stops.lock，进程死了系统自己放`、`FakeClock`、`describe` ← P15-P02。直接使用者 P15-B33、P15-L04、P15-L12、P15-L16、P15-R16、P15-S41。
- 写集 edits `crates/agent-std/src/ext/breaker.rs`、`crates/agent-std/src/save/state.rs`。tests `crates/agent-std/tests/ledger/ext_breaker_stop.rs`。[change](../../tasks/p15-1-ledger.json#L184) 3 项，[write](../../tasks/p15-1-ledger.json#L188) 0 项。
- 整卡附项 [benign](../../tasks/p15-1-ledger.json#L176) 3。[挑战 4](../../tasks/_p15-challenges.json#L265)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-ledger.json#L189) 1=1,3,2、2=6,7,8、3=9,10,12,11、4=4,5。[点名](../../tasks/p15-1-ledger.json#L124) 1 `set_writes_these_bytes`、2 `cleared_list_survives_other_edits`、3 `seven_scopes_are_kept_apart`、4 `broken_file_stops_everything`、5 `resume_all_repairs_broken_file`、6 `two_writers_keep_both`、7 `busy_lock_gives_up_without_writing`、8 `crash_while_writing_keeps_a_whole_file`、9 `stop_blocks_outside_and_background_work_in_chat`、10 `chat_can_edit_files_during_stop`、11 `missing_file_means_not_stopped` ✓、12 `stopping_one_team_leaves_the_chat_alone`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test ledger ext_breaker_stop::`。绿 同命令。

### P15-L03

**账户、默认上限、价格** · 批 1 · 无 kind · L · 9 轮 · 控复 · [原件 L195](../../tasks/p15-1-ledger.json#L195) · 原批 1

- 设计 [模块 9.1](10-modules.md#L648)，[读](../../tasks/p15-1-ledger.json#L207) `ledger-1-1`、`ledger-3`、`ledger-4`、`ledger-14`、`00-6-2`。L-1 到 L-5a、L-112、L-25 到 L-29、L-155、one_call。
- 卡约 交接和子任务跨多级账户记账，父项不重复且日限额正确。拒绝 父任务同时按交接双方重复累加。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 24 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) BUD-01、BUD-03、BUD-07。片 books-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　输入、输出两项各自向上取整再相加，或先除后乘把零头丢了。用 `crash_around_open_unattend_and_carve` 锁住“每个都在 db.commit.before、db.commit.after 各断一次，重开后 open、unattend 各再调一次。reopen 只有提交前断的那份再调一次。carve 只有提交前断的那份再调一次，提交后断的不再调（它自己不去重，重发由转独立任务那条命令的请求编号挡住，在 P15-A07 的断电用例里测）”的实际结果。与 `waiting_time_is_not_running_time` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 父任务同时按交接双方重复累加 仍能过，重开此卡断言与实跑证据。

- 等 P15-R01。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-A07、P15-L04、P15-L17、P15-M08、P15-R08、P15-X06。
- [上游](../../tasks/p15-1-ledger.json#L310) `rusqlite`、`Tx` ← P15-R01、`accounts` ← P15-G04、`PriceAbove`、`Limits`、`jiff`。直接使用者 P15-L04、P15-L05、P15-L06、P15-L17、P15-M08、P15-R08、P15-L18、P15-A04、P15-A07、P15-A10、P15-A13、P15-A15、P15-S34、P15-N15、P15-R35、P15-A17。
- 写集 owns `crates/agent-runner/src/budget/accounts.rs`、`crates/agent-runner/src/budget/price.rs`。tests `crates/agent-runner/tests/ledger/budget_accounts.rs`。[change](../../tasks/p15-1-ledger.json#L317) 0 项，[write](../../tasks/p15-1-ledger.json#L318) 2 项。
- 整卡附项 [benign](../../tasks/p15-1-ledger.json#L307) 7。[挑战 9](../../tasks/_p15-challenges.json#L266)。外环[主责 / by](goal-outer.md) 0 / 5。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-ledger.json#L321) 1=21,22、2=1,2、3=7,8,9,24、4=3,4,5,20、5=10,11,14,15,16,17,18,6、6=12,13,19、7=23。[点名](../../tasks/p15-1-ledger.json#L208) 1 `chain_lists_every_account_once`、2 `handoff_charges_both_agents_and_the_parent_once`、3 `limit_set_later_sees_earlier_spend`、4 `daily_limit_comes_from_the_template_row`、5 `day_budget_follows_the_config`、6 `child_limit_is_one_more_lid`、7 `every_kind_of_limit_has_its_own_number`、8 `waiting_time_is_not_running_time`、9 `three_hundred_first_tries_are_no_retries`、10 `unattended_task_gets_the_defaults`、11 `your_own_limit_is_taken_as_is`、12 `resumed_task_gets_one_more_share`、13 `every_new_share_counts_from_zero`、14 `child_without_a_limit_only_uses_the_parents`、15 `attended_task_has_no_default_limit`、16 `leaving_sets_a_limit_from_now_on`、17 `chat_work_does_not_eat_daily_limit`、18 `phone_chat_counts_today_but_has_no_task_limit`、19 `carve_moves_exactly_that_much`、20 `raises_tells_up_from_down`、21 `one_call_price_table`、22 `risk_price_is_the_dearest_you_configured`、23 `crash_around_open_unattend_and_carve`、24 `no_limits_anywhere_never_blocks`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test ledger budget_accounts::`。绿 同命令。

### P15-L04

**预留、续片、退回** · 批 1 · 无 kind · L · 10 轮 · 控复 · [原件 L330](../../tasks/p15-1-ledger.json#L330) · 原批 1

- 设计 [模块 9.1](10-modules.md#L648)，[读](../../tasks/p15-1-ledger.json#L342) `ledger-1-2`、`ledger-3`、`flow-10-2`、`00-6-2`、`04-10`。L-6 到 L-15、L-118。L-156、L-157 里停下那一眼、L-158 里 hold 那半。
- 卡约 并发会话争用余量，实发按硬上界或独占核准，归还后再唤醒。拒绝 将候位估算直接当作发出多个请求的许可。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 27 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) BUD-01、BUD-03、BUD-07。片 books-1。功能点名 04.1、04.3，例名反查 04.1、04.3，场景 —。

**保留理由**　left ÷ 8 向上取整，或几个账户里拿了头一个、不是剩得最少的那个。用 `crash_around_hold_and_refill` 锁住“①第一次 hold 的提交前断 ②提交后、会话还没建时断 ③续片的提交前断 ④续片提交后、Resume 还没发时断。各自重开，再 hold 一次，发 Resume”的实际结果。与 `four_parallel_steps_all_start` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 将候位估算直接当作发出多个请求的许可 仍能过，重开此卡断言与实跑证据。

- 等 P15-F14、P15-L03、P15-M01。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-L05、P15-L08、P15-L17、P15-R12、P15-R16、P15-X06。
- [上游](../../tasks/p15-1-ledger.json#L457) `admit` ← P15-F14、`left` ← P15-L03、`one_call` ← P15-L03、`read_stops` ← P15-L02、`resume_budget`、`FakeProvider`、`out_cap` ← P15-M01。非前置引用 P15-L02 stops.json 怎么读、读不懂怎么办已经有了，check 不另解析。直接使用者 P15-L05、P15-L08、P15-R12、P15-R14、P15-R16、P15-C49。
- 写集 owns `crates/agent-runner/src/budget/hold.rs`。tests `crates/agent-runner/tests/ledger/budget_hold.rs`、`crates/agent-runner/tests/ledger/crash_budget.rs`。[change](../../tasks/p15-1-ledger.json#L465) 0 项，[write](../../tasks/p15-1-ledger.json#L466) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-ledger.json#L454) 5。[挑战 9](../../tasks/_p15-challenges.json#L267)。外环[主责 / by](goal-outer.md) 0 / 13。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-ledger.json#L468) 1=1,3,4,5、2=10,11、3=8,6,7,21,2、4=12,13,14,15,9、5=16,17,18、6=24,20,22,23、7=25,19、8=26,27。[点名](../../tasks/p15-1-ledger.json#L343) 1 `first_slice_exact_numbers`、2 `four_parallel_steps_all_start`、3 `slice_at_the_edges`、4 `outside_agents_take_a_bigger_share`、5 `the_tightest_account_decides`、6 `two_sessions_want_the_last_one`、7 `parents_waiting_on_children_do_not_lock_up`、8 `asking_again_replaces_the_old_hold`、9 `budget_stop_gets_a_new_slice`、10 `parked_session_gives_the_money_back`、11 `parent_waiting_for_a_child_keeps_its_money`、12 `steps_are_handed_out_in_slices`、13 `steps_are_not_reserved_between_sessions`、14 `hours_and_retries_also_run_out`、15 `free_model_needs_no_money`、16 `review_share_is_kept_for_review`、17 `no_review_no_reserve`、18 `review_part_follows_the_new_share`、19 `chat_nobody_watches_stops_after_one_share`、20 `check_before_each_model_call`、21 `two_sessions_want_the_last_tokens`、22 `tokens_are_held_for_the_next_call`、23 `small_token_limit_still_starts`、24 `strict_price_refuses_before_starting`、25 `strict_mode_refuses_a_call_with_no_upper_bound`、26 `thousand_random_rounds_never_exceed`、27 `crash_around_hold_and_refill`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test ledger budget_hold:: crash_budget::`。绿 同命令。

### P15-L05

**同一个记账点** · 批 1 · 无 kind · L · 11 轮 · 控复 · [原件 L478](../../tasks/p15-1-ledger.json#L478) · 原批 1

- 设计 [模块 9.1](10-modules.md#L648)，[读](../../tasks/p15-1-ledger.json#L490) `ledger-2`、`ledger-3`、`runner-6-1`、`04-10`、`base-6`。L-18 到 L-24、L-121，L-26 里厂商报了实际花费的那句，第 3 节五条红测试。L-156 里记账那半。
- 卡约 比对模型、钩子、工具和外部执行的日志与账本，崩溃补记恰一次。拒绝 重读累计用量时按全量再次收费。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 27 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) BUD-02、BUD-03。片 books-1。功能点名 04.2、04.3，例名反查 04.2、04.3，场景 —。

**保留理由**　压缩那一笔只在样例那种紧挨着的时候认得出。停在工具里的也补了一笔估价。用 `crash_around_settle` 锁住“记账的 db.commit.before、db.commit.after 各断一次。重开再从头折一遍记账。另组，真账先于日志，断在并回正序号前后再重放。另验父 parent 占款，结算前后断电，再送旧回执和 status 查询。联核跨午夜同一调用先 30 后 70，下一片新调用 10”的实际结果。与 `stopping_inside_a_tool_adds_nothing` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 重读累计用量时按全量再次收费 仍能过，重开此卡断言与实跑证据。

- 等 P15-B07、P15-L04、P15-M01。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-D43、P15-G05、P15-L06、P15-M20、P15-R13、P15-V13、P15-X06、P15-X27。
- [上游](../../tasks/p15-1-ledger.json#L605) `hold` ← P15-L04、`chain` ← P15-L03、`basis` ← P15-M01、`OneShot` ← P15-B07、`cost_micros`、`MemStore`。直接使用者 P15-L06、P15-L17、P15-R13、P15-V01、P15-M20、P15-M32、P15-W16、P15-N14、P15-N17、P15-N19、P15-N20。
- 写集 owns `crates/agent-runner/src/budget/spend.rs`。tests `crates/agent-runner/tests/ledger/budget_spend.rs`。[change](../../tasks/p15-1-ledger.json#L612) 0 项，[write](../../tasks/p15-1-ledger.json#L613) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-ledger.json#L602) 3。[挑战 12](../../tasks/_p15-challenges.json#L268)。外环[主责 / by](goal-outer.md) 0 / 10。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-ledger.json#L615) 1=1,12,14,27、2=2,3,4,5,13,17,6、3=20,21,22,19,25、4=10,11、5=7,8,9、6=15,16、7=18,23,24、8=26。[点名](../../tasks/p15-1-ledger.json#L491) 1 `four_kinds_in_one_log`、2 `spend_eats_the_hold_down_to_zero`、3 `each_call_renews_the_token_hold`、4 `late_usage_without_a_hold_is_still_booked`、5 `spend_after_midnight_stays_on_the_old_day`、6 `closing_reads_the_log_once_more`、7 `one_shot_is_booked_like_the_rest`、8 `one_shot_is_refused_without_calling`、9 `asking_about_a_finished_task_ignores_its_own_limit`、10 `cancelled_call_leaves_an_estimate`、11 `stopping_inside_a_tool_adds_nothing`、12 `children_are_counted_once`、13 `token_limit_leaves_out_cache_reads`、14 `paid_tool_is_booked_by_its_unit_price`、15 `external_agent_reports_a_running_total`、16 `spending_outside_a_task_counts_for_today`、17 `review_spend_uses_up_the_reserve`、18 `one_call_can_overshoot_but_no_second`、19 `unpriced_model_stops_at_estimate`、20 `provider_reported_cost_is_booked_as_is`、21 `a_name_outside_the_table_uses_the_asked_entry`、22 `guessed_usage_is_booked_as_about`、23 `free_model_stops_at_steps`、24 `hook_model_cost_is_counted`、25 `unpriced_local_model_works_by_default`、26 `crash_around_settle`、27 `a_branched_chat_is_not_billed_twice`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test ledger budget_spend::`。绿 同命令。

### P15-L06

**对账、提醒、到顶** · 批 1 · 无 kind · L · 15 轮 · 控复 · [原件 L625](../../tasks/p15-1-ledger.json#L625) · 原批 1

- 设计 [模块 9.1](10-modules.md#L648)，[读](../../tasks/p15-1-ledger.json#L637) `ledger-1-3`、`ledger-4`、`ledger-7-1`、`runner-4`、`04-8`。L-16、L-17、L-30 到 L-33。L-157。
- 卡约 对账修正并发欠额，同一预算只问一次，增额后从等待点恢复。拒绝 只更新账户余额不更新任务图中的步骤限额。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 26 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) BUD-01、BUD-07。片 books-1。功能点名 04.1，例名反查 04.1，场景 —。

**保留理由**　按子串找账户，run:r1 把 run:r10、agent:ann 把 agent:anna 那几行也加进来。用 `crash_between_answer_and_release` 锁住“这个事务的 db.commit.before、db.commit.after 各断一次。重开后用同一个请求编号再答一次”的实际结果。与 `reconcile_never_stops_a_task` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 只更新账户余额不更新任务图中的步骤限额 仍能过，重开此卡断言与实跑证据。

- 等 P15-F25、P15-L05、P15-L07。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-D43、P15-L21、P15-L22、P15-R12、P15-R14、P15-R19、P15-R20、P15-R22、P15-V01、P15-X06。
- [上游](../../tasks/p15-1-ledger.json#L748) `raise` ← P15-L03、`settle` ← P15-L05、`ask` ← P15-L07、`rebody` ← P15-L07、`set` ← P15-G03、`rusqlite`。直接使用者 P15-R19、P15-R20、P15-V01、P15-L22。
- 写集 owns `crates/agent-runner/src/budget/sweep.rs`。edits `crates/agent-runner/src/budget/spend.rs`。tests `crates/agent-runner/tests/ledger/budget_sweep.rs`、`crates/agent-runner/tests/ledger/budget_limits.rs`。[change](../../tasks/p15-1-ledger.json#L755) 1 项，[write](../../tasks/p15-1-ledger.json#L757) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-ledger.json#L745) 6。[挑战 8](../../tasks/_p15-challenges.json#L269)。外环[主责 / by](goal-outer.md) 0 / 15。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-ledger.json#L759) 1=3,4、2=1,2,5、3=6,7,8,9,20,21、4=10,11,18、5=12,13,14,26,25、6=15,16,17,19、7=22,23、8=24。[点名](../../tasks/p15-1-ledger.json#L638) 1 `reconcile_fixes_wrong_totals`、2 `whole_ledger_is_checked_once_a_day`、3 `reconcile_collects_holds_of_dead_attempts`、4 `unclaimed_one_shot_is_booked_as_estimate`、5 `reconcile_never_stops_a_task`、6 `warned_once_for_each_limit`、7 `warning_names_the_kind_that_ran_low`、8 `warning_says_whose_budget`、9 `daily_task_is_not_warned_every_day`、10 `background_task_stops_at_five_dollars`、11 `two_stuck_steps_share_one_ask`、12 `each_option_of_the_budget_ask`、13 `the_ask_says_how_to_change_every_run`、14 `step_limit_is_raised_in_the_graph_too`、15 `day_limit_clears_after_midnight`、16 `money_that_comes_back_frees_one_step`、17 `step_stuck_in_checking_still_counts_as_waiting`、18 `free_model_stops_at_the_daily_steps`、19 `price_stop_names_the_model`、20 `attended_task_over_limit_keeps_running`、21 `your_chat_is_told_in_its_own_words`、22 `alone_chat_goes_on_after_one_tap`、23 `you_come_back_and_it_goes_on_by_itself`、24 `three_hundred_item_map_finishes_under_defaults` ✓、25 `crash_between_answer_and_release`、26 `bad_amount_keeps_the_budget_ask_open`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test ledger budget_sweep:: budget_limits::`。绿 同命令。

### P15-L07

**待办** · 批 1 · 无 kind · L · 14 轮 · 选控复 · [原件 L770](../../tasks/p15-1-ledger.json#L770) · 原批 1

- 设计 [模块 9.2](10-modules.md#L674)，[读](../../tasks/p15-1-ledger.json#L782) `ledger-7-1`、`act-5-3`、`00-7`、`ledger-14`、`auto-8-2`。L-41 到 L-43、L-48、L-109、L-111 里作废待办那句、L-113、L-116、L-119、L-123、L-128。
- 卡约 多端同时回答同一待办，核对唯一胜者、事件和实际唤醒数。拒绝 在回答提交前先通知并放行两次。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 30 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ACT-10、ACT-12。片 books-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　几道检查的先后写反，会话来答一条已经了结的，得到 conflict 而不是 denied。用 `crash_around_ask_and_answer` 锁住“建和答各在 db.commit.before、db.commit.after 断一次。重开后同一个键再 ask、同一个回答再交”的实际结果。与 `user_and_system_can_always_answer` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 在回答提交前先通知并放行两次 仍能过，重开此卡断言与实跑证据。

- 等 P15-P07、P15-R01、P15-R46、P15-W01。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-A01、P15-A10、P15-L06、P15-L08、P15-L09、P15-L11、P15-L12、P15-L15、P15-L25、P15-M34、P15-N15、P15-R11、P15-R12、P15-R34、P15-R45、P15-S41、P15-V14、P15-V17、P15-V18、P15-W13、P15-X06、P15-X17、P15-X30。
- [上游](../../tasks/p15-1-ledger.json#L909) `open` ← P15-W01、`pick_label` ← P15-P07、`set` ← P15-G03、`post` ← P15-A18、`Tx` ← P15-R01、`rusqlite`、`find_answer` ← P15-G04。非前置引用 P15-A18 ask_user 的回答作为一条消息送回会话，键重了不会送两条。直接使用者 P15-L06、P15-L25、P15-L08、P15-L09、P15-L11、P15-L12、P15-L15、P15-R34、P15-V01、P15-P16、P15-C33、P15-S41、P15-M34、P15-W04、P15-L18、P15-L24、P15-M25、P15-R45、P15-A01、P15-A08、P15-A20、P15-A11、P15-V14、P15-V17、P15-P20、P15-C43、P15-G07、P15-C16、P15-S14、P15-N15、P15-A16。
- 写集 owns `crates/agent-runner/src/approve/store.rs`、`crates/agent-runner/src/approve/cmd.rs`。tests `crates/agent-runner/tests/ledger/approve_store.rs`。[change](../../tasks/p15-1-ledger.json#L917) 0 项，[write](../../tasks/p15-1-ledger.json#L918) 2 项。
- 整卡附项 [benign](../../tasks/p15-1-ledger.json#L906) 1。[挑战 5](../../tasks/_p15-challenges.json#L270)。外环[主责 / by](goal-outer.md) 0 / 16。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-ledger.json#L921) 1=1,4,2、2=5,8,9,10,7,30、3=3,21,22,23、4=12,13,20,28、5=17,18,19、6=14,15,16、7=26,24,25,27、8=11,6、9=29。[点名](../../tasks/p15-1-ledger.json#L783) 1 `ask_writes_row_notice_and_event_together`、2 `choices_carry_the_words_people_see`、3 `human_step_and_its_wait_with_the_real_functions`、4 `same_key_returns_the_same_ask`、5 `answer_checks_in_this_order`、6 `ask_brief_survives_the_answer`、7 `a_wrong_yes_can_be_taken_back_until_it_is_used`、8 `two_answers_at_once_only_one_wins`、9 `who_answered_in_plain_words`、10 `late_answer_to_voided_ask_is_conflict`、11 `finished_ask_forgets_the_body`、12 `attention_options`、13 `check_again_only_runs_the_checks`、14 `same_lack_from_more_steps_is_one_ask`、15 `note_only_releases_every_step_that_still_waits`、16 `waived_lists_what_you_let_go_in_this_tree`、17 `long_list_and_missing_flow_version`、18 `model_side_stops`、19 `container_and_task_limits`、20 `step_that_moved_on_voids_the_ask`、21 `each_kind_tells_the_right_module`、22 `rejected_answer_keeps_the_ask_open`、23 `ask_user_answer_without_wait_is_one_message`、24 `ending_a_run_voids_its_asks`、25 `resume_voids_only_that_run`、26 `voided_ask_sends_its_step_back`、27 `rebody_keeps_the_ask`、28 `crash_around_ask_and_answer`、29 `asks_are_found_without_reading_the_whole_table`、30 `user_and_system_can_always_answer`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test ledger approve_store::`。绿 同命令。

### P15-L08

**会话批准一去一回、命令变成待办** · 批 1 · 无 kind · L · 16 轮 · 选控复 · [原件 L1034](../../tasks/p15-1-ledger.json#L1034) · 原批 1

- 设计 [模块 9.2](10-modules.md#L674)，[读](../../tasks/p15-1-ledger.json#L1046) `ledger-7-2`、`ledger-7-1`、`runner-6-2`、`runner-3-1`、`00-7`。7.2 节、L-47、L-48 里谁要的那一行、L-51、L-110。命令变成待办 L-114、L-115。L-45 里的 body.once。
- 卡约 一批决策齐备且预算落实才交付会话，断电后命令不重复执行。拒绝 未获额度先消费批准，恢复后无法继续。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 24 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ACT-10。片 books-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　取走以后、送进会话以前还收改答，改答成功了，信也发了。用 `crash_around_approval` 锁住“①建待办的提交前 ②建待办提交后 ③回答提交后、还没开会话 ④Resumed{Approval} 落盘后、待办还没标 applied，各断一次。重开，没答的补答。另跑凭证组，给受影响的待办送过期、代答和重复答复，在写答复前后断电”的实际结果。与 `approved_on_day_three_still_runs` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 未获额度先消费批准，恢复后无法继续 仍能过，重开此卡断言与实跑证据。

- 等 P15-L04、P15-L07、P15-L25、P15-P07、P15-R06。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-B41、P15-B46、P15-C32、P15-D11、P15-D44、P15-L09、P15-L19、P15-R10、P15-R14、P15-R25、P15-R44、P15-S33、P15-T27、P15-X06、P15-X30、P15-X42。
- [上游](../../tasks/p15-1-ledger.json#L1149) `ask` ← P15-L07、`only_you` ← P15-P07、`regrant` ← P15-L25、`hold` ← P15-L04、`dispatch` ← P15-R06、`post` ← P15-A18、`resume_approval`。非前置引用 P15-A18 办成、没办成、你不同意，给会话送一句。直接使用者 P15-R10、P15-R38、P15-R14、P15-B41、P15-B46、P15-C32、P15-K07、P15-R44、P15-R25、P15-R26、P15-L19、P15-A10、P15-A20、P15-A22、P15-T27、P15-W07、P15-W13、P15-W17、P15-C50、P15-N24、P15-N09、P15-N12、P15-N18、P15-N21。
- 写集 owns `crates/agent-runner/src/approve/session.rs`、`crates/agent-runner/src/approve/propose.rs`。edits `crates/agent-runner/src/approve/store.rs`、`crates/agent-runner/src/approve/cmd.rs`。tests `crates/agent-runner/tests/ledger/approve_session.rs`、`crates/agent-runner/tests/ledger/approve_propose.rs`、`crates/agent-runner/tests/ledger/crash_ask.rs`。[change](../../tasks/p15-1-ledger.json#L1157) 2 项，[write](../../tasks/p15-1-ledger.json#L1160) 2 项。
- 整卡附项 [benign](../../tasks/p15-1-ledger.json#L1146) 4。[挑战 6](../../tasks/_p15-challenges.json#L271)。外环[主责 / by](goal-outer.md) 0 / 25。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-ledger.json#L1163) 1=1,20,3,2、2=4,5,23、3=7,8,9,10,21、4=6、5=11,16,17,18、6=13,14,12,22、7=24,15、8=19。[点名](../../tasks/p15-1-ledger.json#L1047) 1 `one_ask_for_each_waiting_call`、2 `asks_only_you_can_answer_are_marked`、3 `ask_says_who_wants_it_and_for_what`、4 `decisions_wait_for_the_whole_batch`、5 `decisions_carry_edits_and_wait_for_taken_back_ones`、6 `unused_answer_is_taken_by_the_new_attempt`、7 `settle_applies_what_was_delivered`、8 `stale_approval_is_told_apart`、9 `approved_on_day_three_still_runs`、10 `crash_around_approval`、11 `command_title_is_ours_not_the_agents`、12 `same_command_twice_is_one_ask`、13 `doing_a_command_runs_it_as_you`、14 `failed_command_stays_open_with_reason`、15 `dropped_command_tells_the_session_why`、16 `session_keeps_working_while_command_waits`、17 `view_and_revoke_from_session_need_no_ask`、18 `session_can_do_everything_else` ✓、19 `command_runs_once_across_crash`、20 `ask_body_carries_the_preview`、21 `taking_back_never_races_the_delivery`、22 `command_can_carry_its_own_words_and_be_edited`、23 `answers_are_marked_used_only_with_the_money`、24 `changed_proposal_replaces_the_old_one`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test ledger approve_session:: approve_propose:: crash_ask::`。绿 同命令。

### P15-L09

**到期和再提醒** · 批 1 · 无 kind · M · 18 轮 · 选控复 · [原件 L1173](../../tasks/p15-1-ledger.json#L1173) · 原批 1

- 设计 [模块 9.2](10-modules.md#L674)，[读](../../tasks/p15-1-ledger.json#L1185) `ledger-7-2`、`auto-8-2`、`route-8-1`、`04-10`。L-50、L-127（shift、clock）。
- 卡约 跨休眠和暂停后按有效时间提醒到期，逐类核对唤醒和关闭结果。拒绝 把关机时间计入等待导致提前拒绝。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 15 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ACT-10。片 books-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　clock 只看头一条待办。提醒的日子照 7 天写死，期限一改就不对。用 `crash_around_expiry` 锁住“sweep 的 db.commit.before、db.commit.after 各断一次。重开再 sweep”的实际结果。与 `asks_without_a_deadline_stay_open` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 把关机时间计入等待导致提前拒绝 仍能过，重开此卡断言与实跑证据。

- 等 P15-L07、P15-L08、P15-L25、P15-W21。隐式等 P15-G01、P15-G02、P15-G03、P15-G04、P15-X34。解锁 P15-M34、P15-R19、P15-R20、P15-X06、P15-X30。
- [上游](../../tasks/p15-1-ledger.json#L1252) `void` ← P15-L07、`regrant` ← P15-L25、`sweep` ← P15-W21、`post` ← P15-A18、`rusqlite`。非前置引用 P15-A18 到点替你答的那句话送进会话，键重了只有一条。直接使用者 P15-R19、P15-R42、P15-M34。
- 写集 owns `crates/agent-runner/src/approve/sweep.rs`。tests `crates/agent-runner/tests/ledger/approve_sweep.rs`。[change](../../tasks/p15-1-ledger.json#L1258) 0 项，[write](../../tasks/p15-1-ledger.json#L1259) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-ledger.json#L1249) 3。[挑战 3](../../tasks/_p15-challenges.json#L272)。外环[主责 / by](goal-outer.md) 0 / 7。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-ledger.json#L1261) 1=1,8、2=2,3,4,6,5,7,9、3=15、4=10,12、5=11、6=14,13。[点名](../../tasks/p15-1-ledger.json#L1186) 1 `reminded_on_days_one_three_and_six`、2 `approval_nobody_answered_counts_as_no`、3 `question_without_default_ends_after_7_days_and_step_goes_on`、4 `budget_ask_at_the_end_hands_over_what_is_done`、5 `step_waits_are_closed_by_the_wait_table`、6 `expired_agent_ask_tells_the_agent_with_no_answer`、7 `answer_nobody_handles_keeps_the_ask_open`、8 `asks_without_a_deadline_stay_open`、9 `longer_hold_days_waits_longer`、10 `shift_moves_only_default_deadlines`、11 `clock_skips_asks_without_one`、12 `paused_task_asks_wait_for_it`、13 `crash_around_expiry`、14 `due_asks_are_found_by_the_index`、15 `grant_added_elsewhere_answers_open_asks_at_the_next_sweep`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test ledger approve_sweep::`。绿 同命令。

### P15-L10

**外部动作账本** · 批 1 · 无 kind · L · 13 轮 · 控复 · [原件 L1270](../../tasks/p15-1-ledger.json#L1270) · P15-G04 前定边界，批 1 验

- 设计 [模块 9.3](10-modules.md#L694)，[读](../../tasks/p15-1-ledger.json#L1282) `ledger-8-1`、`ledger-8-2`、`flow-10-3`、`act-2-1`、`04-10`。L-55、L-57 到 L-64、of_step、L-74、L-90、L-108、L-111。L-154 里的 action::since。
- 卡约 外部动作发送前后断电，再启动按业务身份核账，不明结果不得直接重发。拒绝 会话更换生成新发送标识造成重复外发。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 30 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ACT-04、ACT-12。片 books-1。功能点名 05.4，例名反查 01.5、05.4，场景 —。

**校正原义**　原约　power_cut_at_four_places 的第二点用无 ToolStarted 夹具。拟改下列指明的字段。原例注明缺开始记录，保留 failed 换键。另在真实顺序补有 ToolStarted 无结果，进入 unknown，回执已结算另取断点。跨工具与连接更换时原键不足以保证不二付。若批准受控迁移，按 gateway 专题另验 uncertain_payment_blocks_provider_switch。理由与反例　把夹具的全知视角用于进程恢复会二次出款。
**验收差异**　`review_l10_contract`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。有开始、未见结果、查询不可用时 unknown 和零重发，查明没有才按协议重试。动作账已完成时重启两次累计仍只发一次。取证 `crates/agent-runner/tests/ledger/action_store.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-F14、P15-P02、P15-R01、P15-R03。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-C08、P15-C43、P15-D11、P15-D44、P15-L11、P15-L15、P15-L19、P15-P10、P15-R10、P15-R13、P15-R16、P15-R44、P15-R48、P15-V09、P15-V11、P15-X06、P15-X42。
- [上游](../../tasks/p15-1-ledger.json#L1409) `step` ← P15-F14、`describe` ← P15-P02、`Tx` ← P15-R01、`actions` ← P15-G04、`sha2`、`假外部世界 tests/world/world.py，它自己记真的收到几次`。直接使用者 P15-P10、P15-S39、P15-L11、P15-L15、P15-R10、P15-R13、P15-R16、P15-R18、P15-P18、P15-C08、P15-C52、P15-R44、P15-L19、P15-L24、P15-M22、P15-R48、P15-A13、P15-V09、P15-V11、P15-V15、P15-C48、P15-L20、P15-G07、P15-W26。
- 写集 owns `crates/agent-runner/src/action/store.rs`、`crates/agent-runner/src/action/gate.rs`、`crates/agent-runner/src/action/cmd.rs`。tests `crates/agent-runner/tests/ledger/action_store.rs`、`crates/agent-runner/tests/ledger/crash_action.rs`。[change](../../tasks/p15-1-ledger.json#L1416) 0 项，[write](../../tasks/p15-1-ledger.json#L1417) 3 项。
- 整卡附项 [benign](../../tasks/p15-1-ledger.json#L1406) 5。[挑战 6](../../tasks/_p15-challenges.json#L273)。外环[主责 / by](goal-outer.md) 0 / 26。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-ledger.json#L1421) 1=6,5,2,3、2=4、3=7,30、4=9,11,12,19,20,1、5=13,14,15,16,18,10,17、6=22,21、7=23,24,25、8=26,27、9=8,28,29。[点名](../../tasks/p15-1-ledger.json#L1283) 1 `only_outward_and_final_get_a_row`、2 `intent_is_a_full_row_before_the_tool_runs`、3 `intent_refused_without_reason_or_attempt`、4 `results_in_the_log_settle_the_row`、5 `key_stays_through_retry_restart_and_rework`、6 `line_break_in_the_target_is_a_space_in_the_key`、7 `no_intent_outlives_the_attempt`、8 `unknown_never_goes_straight_back`、9 `look_answers_in_this_order`、10 `replaced_step_does_not_send_again`、11 `steps_that_still_count_are_left_alone`、12 `find_sees_the_row_a_call_took_over`、13 `resend_with_a_new_text_asks_you`、14 `you_can_still_say_send_again`、15 `only_the_third_mail_goes_out`、16 `new_mail_sent_first_asks_once`、17 `failed_gets_a_new_key_absent_keeps_the_old`、18 `unsure_blocks_only_the_same_thing`、19 `two_mails_same_person_same_session`、20 `second_try_labels_mail_again_no_ask`、21 `dry_run_goes_into_the_ask`、22 `background_writes_are_off_in_this_build`、23 `list_of_what_already_happened`、24 `brief_by_id_is_read_only`、25 `step_view_includes_nested_steps`、26 `row_is_rebuilt_after_a_restore`、27 `first_send_after_a_restore_checks_first`、28 `power_cut_at_four_places`、29 `stop_cancel_lost_handle_and_restore_never_send_twice`、30 `close_hands_back_only_final_unknowns`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test ledger action_store:: crash_action::`。绿 同命令。

### P15-L11

**不明的动作去查** · 批 1 · 无 kind · L · 17 轮 · 控复 · [原件 L1433](../../tasks/p15-1-ledger.json#L1433) · 原批 1

- 设计 [模块 9.3](10-modules.md#L694)，[读](../../tasks/p15-1-ledger.json#L1445) `ledger-8-3`、`connect-5`、`runner-7`、`04-10`。L-65 到 L-69。L-62 里换新号那一种。
- 卡约 未知动作经查询或人工结论后，同步关闭待办并唤醒仍受阻的步骤。拒绝 第一次暂未找到就当作从未执行并重发。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 19 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ACT-04。片 books-1。功能点名 05.4，例名反查 05.4，场景 AT10、AX13。

**保留理由**　Search 型前几次里有一次答没有就记成 absent，或最后一次查不出也当成没有。用 `crash_around_the_conclusion` 锁住“结论那个事务的 db.commit.before、db.commit.after 各断一次。重开”的实际结果。与 `unclear_label_change_never_bothers_you` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 第一次暂未找到就当作从未执行并重发 仍能过，重开此卡断言与实跑证据。

- 等 P15-A18、P15-L07、P15-L10。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-C48、P15-D13、P15-D43、P15-L20、P15-L21、P15-P18、P15-R18、P15-R20、P15-R27、P15-X06、P15-X09、P15-X17、P15-X30。
- [上游](../../tasks/p15-1-ledger.json#L1528) `look` ← P15-L10、`ask` ← P15-L07、`post` ← P15-A18、`apply` ← P15-R03、`lookup` ← P15-G04。直接使用者 P15-R18、P15-R20、P15-P18、P15-R27、P15-C48、P15-L20、P15-L21。
- 写集 owns `crates/agent-runner/src/action/lookup.rs`。edits `crates/agent-runner/src/action/cmd.rs`、`crates/agent-runner/src/parts.rs`。tests `crates/agent-runner/tests/ledger/action_lookup.rs`。[change](../../tasks/p15-1-ledger.json#L1534) 2 项，[write](../../tasks/p15-1-ledger.json#L1537) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-ledger.json#L1525) 3。[挑战 4](../../tasks/_p15-challenges.json#L274)。外环[主责 / by](goal-outer.md) 0 / 23。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-ledger.json#L1539) 1=2,10、2=3,4,7,16,8、3=1,6,9,14,15、4=11,19、5=12,13,17、6=5、7=18。[点名](../../tasks/p15-1-ledger.json#L1446) 1 `four_looks_then_a_question`、2 `exact_lookup_decides_at_once`、3 `search_found_at_the_fifth_minute`、4 `search_says_absent_only_at_the_last_look`、5 `saved_errors_get_a_new_key`、6 `service_that_cannot_be_asked`、7 `offline_looks_do_not_count`、8 `first_answer_wakes_the_others`、9 `hourly_look_closes_the_question`、10 `due_actions_use_an_index`、11 `your_answer_settles_it`、12 `running_session_is_told_once`、13 `held_step_goes_on_when_all_are_settled`、14 `unclear_label_change_never_bothers_you`、15 `other_tools_run_while_checking`、16 `looks_go_on_while_everything_is_stopped`、17 `crash_around_the_conclusion`、18 `question_after_a_restore_offers_none`、19 `resolve_command_and_the_ask_end_the_same_way`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test ledger action_lookup::`。绿 同命令。

### P15-L12

**Gateway 里的总停和放开** · 批 1 · 无 kind · L · 15 轮 · 删控复 · [原件 L1548](../../tasks/p15-1-ledger.json#L1548) · 原批 1

- 设计 [模块 9.4](10-modules.md#L709)，[读](../../tasks/p15-1-ledger.json#L1560) `ledger-10`、`00-7`、`runner-6-6`、`act-4-3`、`04-10`。L-77 到 L-81、L-85 到 L-88、L-124，L-83 里 who 的 said_ms 和 over。
- 卡约 停令在盘满时仍生效，恢复后重新审批范围内尚未执行的调用。拒绝 写盘失败时先恢复内存中的放行状态。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 16 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) BUD-05。片 books-1。功能点名 04.5，例名反查 04.5，场景 —。

**保留理由**　范围按开头比，停 run:r1 连 r10 也停。团队只往上看一级。用 `crash_while_clearing_stays_stopped` 锁住“放开时，①改完待办前 ②改完待办后 ③收完授权、改文件前 ④改文件后，各断一次。重开看一眼，再放开一次”的实际结果。与 `approval_outside_the_scope_still_counts` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 写盘失败时先恢复内存中的放行状态 仍能过，重开此卡断言与实跑证据。

- 等 P15-L02、P15-L07。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-D40、P15-D43、P15-L21、P15-R12、P15-W04、P15-X06。
- [上游](../../tasks/p15-1-ledger.json#L1631) `edit_stops` ← P15-L02、`ask` ← P15-L07、`revoke` ← P15-P04、`note` ← P15-R03、`chain` ← P15-G04。直接使用者 P15-R20、P15-W04、P15-A23、P15-W07、P15-C13、P15-L21、P15-C16、P15-S14。
- 写集 owns `crates/agent-runner/src/stop/active.rs`、`crates/agent-runner/src/stop/cmd.rs`。tests `crates/agent-runner/tests/ledger/stop_active.rs`。[change](../../tasks/p15-1-ledger.json#L1637) 0 项，[write](../../tasks/p15-1-ledger.json#L1638) 2 项。
- 整卡附项 [benign](../../tasks/p15-1-ledger.json#L1628) 1。[挑战 4](../../tasks/_p15-challenges.json#L275)。外环[主责 / by](goal-outer.md) 0 / 12。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-ledger.json#L1641) 1=1,2,3,4、2=6,7、3=8、4=10,11,12,5,13,9、5=14,15,16。[点名](../../tasks/p15-1-ledger.json#L1561) 1 `now_and_drain`、2 `scope_matching_table`、3 `your_chat_is_not_covered_once_you_speak_again`、4 `unknown_scope_is_refused`、5 `unknown_name_is_accepted_and_clearing_nothing_changes_nothing`、6 `file_change_is_noticed_within_a_second`、7 `rewrite_within_the_same_second_is_noticed`、8 `stop_holds_in_memory_until_it_can_be_saved`、9 `full_disk_cannot_be_let_go_by_halves`、10 `approvals_from_before_the_stop_are_asked_again`、11 `approval_outside_the_scope_still_counts`、12 `dropped_grants_are_revoked_kept_ones_work`、13 `crash_while_clearing_stays_stopped`、14 `offline_resume_is_finished_at_next_start`、15 `stop_and_resume_both_while_the_service_is_down`、16 `crash_while_catching_up_an_offline_resume`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test ledger stop_active::`。绿 同命令。

### P15-L13

**交付物** · 批 1 · 无 kind · M · 14 轮 · 删组控复 · [原件 L1648](../../tasks/p15-1-ledger.json#L1648) · 原批 1

- 设计 [模块 9.5](10-modules.md#L731)，[读](../../tasks/p15-1-ledger.json#L1660) `ledger-12`、`ledger-14`、`04-10`、`00-7`、`runner-2-3`。L-96 到 L-100，ArtifactCmd。
- 卡约 并发交付同名文件后按版本和权限读取，过期清理保留共享引用。拒绝 清除单个记录时删除其他版本仍使用的内容。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 17 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ART-01。片 books-1。功能点名 09.1，例名反查 09.1，场景 SB16。

**保留理由**　团队只比直属的上级，隔两级就看不到。共享的对象按开头比，run:r7 的也给了 r70。用 `crash_between_rename_and_row` 锁住“①临时文件写到一半 ②改名后、写库前 ③写库提交后，各断一次。重开看一眼，再交一次”的实际结果。与 `child_reads_parent_artifact` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 清除单个记录时删除其他版本仍使用的内容 仍能过，重开此卡断言与实跑证据。

- 等 P15-R01、P15-R47。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-A12、P15-L14、P15-R17、P15-R20、P15-R38、P15-R45、P15-R48、P15-T38、P15-V16、P15-V18、P15-X06、P15-X30。
- [上游](../../tasks/p15-1-ledger.json#L1736) `rename_replace`、`sha2`、`Tx` ← P15-R01、`open_held` ← P15-G02、`propose` ← P15-G04、`labels::of` ← P15-G02。直接使用者 P15-L14、P15-L23、P15-R38、P15-R17、P15-V18、P15-S10、P15-R45、P15-R48、P15-A07、P15-A12、P15-V16、P15-S26、P15-N15、P15-N28、P15-N18、P15-A16。
- 写集 owns `crates/agent-runner/src/artifact/store.rs`。tests `crates/agent-runner/tests/ledger/artifact_store.rs`。[change](../../tasks/p15-1-ledger.json#L1743) 0 项，[write](../../tasks/p15-1-ledger.json#L1744) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-ledger.json#L1733) 1。[挑战 3](../../tasks/_p15-challenges.json#L276)。外环[主责 / by](goal-outer.md) 0 / 14。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-ledger.json#L1746) 1=1,2,4,6,3,5、2=7,17、3=12、4=10,11,9,8、5=15、6=13,14,16。[点名](../../tasks/p15-1-ledger.json#L1661) 1 `put_stores_bytes_under_their_hash`、2 `source_changing_while_copied_keeps_hash_true`、3 `source_swapped_for_a_link_is_not_kept`、4 `same_content_twice_is_one_row`、5 `back_to_an_old_text_is_a_new_version`、6 `two_children_deliver_the_same_name_at_once`、7 `inputs_are_filled_in`、8 `row_keeps_the_level_of_the_session`、9 `stranger_is_denied_until_shared`、10 `sharing_with_a_team_reaches_teams_below`、11 `session_shares_only_what_it_can_see`、12 `child_reads_parent_artifact`、13 `expired_files_go_rows_stay`、14 `files_of_a_task_use_an_index`、15 `session_deletes_its_own_tree_only`、16 `two_rows_share_one_file`、17 `crash_between_rename_and_row`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test ledger artifact_store::`。绿 同命令。

### P15-L14

**deliver 工具** · 批 1 · 无 kind · S · 23 轮 · 删组控复 · [原件 L1755](../../tasks/p15-1-ledger.json#L1755) · 原批 1

- 设计 [模块 9.5](10-modules.md#L731)，[读](../../tasks/p15-1-ledger.json#L1767) `ledger-12`、`verify-1-1`、`runner-14`。L-101。
- 卡约 从对话交付文件后按编号取回核对大小、版本与材料来源。拒绝 写入失败却返回可交付的成功编号。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 7 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ART-01。片 check-1。功能点名 —，例名反查 —，场景 SB16。

**保留理由**　大小四舍五入或直接去掉零头，1500 字节写成 1 KB。用 `directory_is_refused` 锁住“deliver {path: "report/"}”的实际结果。与 `broken_file_is_taken_with_a_warning` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 写入失败却返回可交付的成功编号 仍能过，重开此卡断言与实跑证据。

- 等 P15-L13、P15-R06、P15-V18。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-D26、P15-X06。
- [上游](../../tasks/p15-1-ledger.json#L1803) `put` ← P15-L13、`file_ok` ← P15-V18、`Control` ← P15-R06、`resolve`、`metadata`。直接使用者 P15-X04、P15-D20。
- 写集 owns `crates/agent-runner/src/tools/deliver.rs`。edits `crates/agent-runner/src/artifact/store.rs`。tests `crates/agent-runner/tests/ledger/tool_deliver.rs`。[change](../../tasks/p15-1-ledger.json#L1809) 1 项，[write](../../tasks/p15-1-ledger.json#L1811) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-ledger.json#L1800) 2。[挑战 4](../../tasks/_p15-challenges.json#L277)。外环[主责 / by](goal-outer.md) 0 / 7。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-ledger.json#L1813) 1=1、2=2,3、3=4,7、4=6,5。[点名](../../tasks/p15-1-ledger.json#L1768) 1 `deliver_answers_with_id_version_and_size`、2 `directory_is_refused`、3 `path_outside_is_refused`、4 `broken_file_is_taken_with_a_warning`、5 `works_in_a_plain_chat`、6 `inputs_come_from_the_brief`、7 `full_disk_is_said_as_it_is`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test ledger tool_deliver::`。绿 同命令。

### P15-L15

**ask、approve、action 命令和审计** · 批 1 · 无 kind · M · 22 轮 · 选控复 · [原件 L1819](../../tasks/p15-1-ledger.json#L1819) · 原批 1

- 设计 [模块 9.2](10-modules.md#L674)，[读](../../tasks/p15-1-ledger.json#L1831) `ledger-14`、`ledger-11`、`00-7`、`runner-16`、`00-14-1`。第 14 节命令行、L-54、L-89 到 L-95、L-125。
- 卡约 终端和机器输出对照真实审批决定，逐项核对身份与敏感信息遮盖。拒绝 文本输出遮盖但结构化输出泄漏待办正文。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 13 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ACT-04、ACT-10、ACT-12。片 chat-1。功能点名 05.4，例名反查 —，场景 —。

**保留理由**　数字只认整数，amount=2.5、amount=-3 报不是数。send=no 当成没填。用 `several_ids_one_already_gone` 锁住“openagent approve q1 q2 q3”的实际结果。与 `print_mode_still_exits_two` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 文本输出遮盖但结构化输出泄漏待办正文 仍能过，重开此卡断言与实跑证据。

- 等 P15-B36、P15-L07、P15-L10。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-D11、P15-D13、P15-D43、P15-D44、P15-X06、P15-X09、P15-X13、P15-X17、P15-X21、P15-X28、P15-X30、P15-X42。
- [上游](../../tasks/p15-1-ledger.json#L1891) `by_text` ← P15-L07、`brief` ← P15-L10、`call` ← P15-R23、`read_hidden` ← P15-B36、`one_line`、`Exit`。非前置引用 P15-R23 把命令发给 Gateway，断线重发也是它管。直接使用者 P15-X31、P15-X02。
- 写集 owns `crates/agent-cli/src/cmd/ask.rs`、`crates/agent-runner/src/approve/log.rs`。edits `crates/agent-runner/src/approve/cmd.rs`。tests `crates/agent-cli/tests/ledger/cmd_ask.rs`、`crates/agent-cli/tests/ledger/approve_log.rs`。[change](../../tasks/p15-1-ledger.json#L1898) 1 项，[write](../../tasks/p15-1-ledger.json#L1900) 2 项。
- 整卡附项 [benign](../../tasks/p15-1-ledger.json#L1887) 2、[evidence](../../tasks/p15-1-ledger.json#L1888) 1。[挑战 2](../../tasks/_p15-challenges.json#L278)。外环[主责 / by](goal-outer.md) 0 / 109。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-ledger.json#L1903) 1=1,12、2=2,3,4、3=5,6,7、4=13、5=8,9,11、6=10。[点名](../../tasks/p15-1-ledger.json#L1832) 1 `each_command_sends_exactly_this`、2 `approve_without_id`、3 `several_ids_one_already_gone`、4 `unknown_option_lists_the_choices`、5 `set_fills_in_the_typed_answer`、6 `wrong_value_is_told_before_sending`、7 `secret_is_never_typed_on_the_command_line`、8 `log_has_one_line_for_each_decision`、9 `body_and_secrets_are_not_shown`、10 `chat_approvals_are_listed_too`、11 `used_secret_names_are_listed_for_a_run`、12 `print_mode_still_exits_two` ✓、13 `session_output_has_the_same_facts_as_json`。
- —。红 `cargo nextest run -p agent-cli --test ledger cmd_ask:: approve_log::`。绿 同命令。

### P15-L16

**stop、resume 命令** · 批 1 · 无 kind · S · 23 轮 · 删控复 · [原件 L1911](../../tasks/p15-1-ledger.json#L1911) · 原批 1

- 设计 [模块 9.4](10-modules.md#L709)，[读](../../tasks/p15-1-ledger.json#L1923) `ledger-10`、`ledger-14`、`00-7`、`runner-16`。L-78、L-86 的确认、L-124 的命令行那半。
- 卡约 后台离线时先持久化停令，再启动核对目标范围和保留授权。拒绝 后台无应答就宣称已全面恢复。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 10 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) BUD-05。片 chat-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　Gateway 没开时放开一个范围，把别的范围也清掉，或 cleared 的起止时刻记错。用 `stop_says_so_when_the_file_cannot_be_locked` 锁住“openagent stop”的实际结果。与 `stop_works_without_the_service` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 后台无应答就宣称已全面恢复 仍能过，重开此卡断言与实跑证据。

- 等 P15-L02、P15-P04。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-B37、P15-B44、P15-D13、P15-D43、P15-S41、P15-X06、P15-X17、P15-X21、P15-X30。
- [上游](../../tasks/p15-1-ledger.json#L1972) `edit_stops` ← P15-L02、`gateway` ← P15-G02、`Remote` ← P15-R23、`list` ← P15-P04、`Exit`。非前置引用 P15-R23 把 Stop Set、Stop Clear 发过去，等 2 秒。直接使用者 P15-X02、P15-C13、P15-X15、P15-X16。
- 写集 owns `crates/agent-cli/src/cmd/stop.rs`。tests `crates/agent-cli/tests/ledger/cmd_stop.rs`。[change](../../tasks/p15-1-ledger.json#L1978) 0 项，[write](../../tasks/p15-1-ledger.json#L1979) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-ledger.json#L1968) 2、[evidence](../../tasks/p15-1-ledger.json#L1969) 1。[挑战 3](../../tasks/_p15-challenges.json#L279)。外环[主责 / by](goal-outer.md) 0 / 22。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-ledger.json#L1981) 1=1、2=2,3、3=4、4=6,10,5、5=7,8,9。[点名](../../tasks/p15-1-ledger.json#L1924) 1 `stop_writes_the_file_then_tells_the_service`、2 `service_does_not_answer`、3 `stop_says_so_when_the_file_cannot_be_locked`、4 `stop_works_when_the_disk_is_full`、5 `resume_on_a_full_disk_says_still_stopped`、6 `stop_works_without_the_service`、7 `resume_asks_once_about_recent_grants`、8 `resume_yes_keeps_all_grants`、9 `resume_one_scope_leaves_the_others`、10 `broken_file_is_repaired_by_one_command`。
- linux、macos、windows。红 `cargo nextest run -p agent-cli --test ledger cmd_stop::`。绿 同命令。

### P15-L17

**花费汇总和 cost 命令** · 批 1 · 无 kind · M · 23 轮 · 控复 · [原件 L1988](../../tasks/p15-1-ledger.json#L1988) · 原批 1

- 设计 [模块 9.1](10-modules.md#L648)，[读](../../tasks/p15-1-ledger.json#L2000) `ledger-5`、`ledger-2`、`ledger-14`、`ledger-1-1`、`runner-16`。L-37、L-130、L-131，CostCmd。
- 卡约 费用命令分组汇总与账本一致，区分估算和实收且不阻塞记账。拒绝 汇总遗漏无所属代理的费用。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 15 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) BUD-02、BUD-10。片 chat-1。功能点名 —，例名反查 —，场景 —。

**校正原义**　原约　费用命令要求跑真实 openagent，内部又要注入 Parts.gateway 闭包。拟改 what、how 和涉及的契约说明。明确本层用真实命令解析与 run_with(args, parts) 注入，在既有外环对真实子进程与传输取证。若要求本层直接启动子进程，先审夹具可行性。理由与反例　进程内闭包不会自动转移到另一进程，不能编造跨进程证据。
**验收差异**　`review_l17_contract`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。各视图总数对账且估算明确，假入口只替换传输。另核真进程退出码与输出来自同一账本，缺外部证据时不能报已联通。取证 `crates/agent-runner/tests/ledger/cost_report.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-B53、P15-L03、P15-L04。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-D13、P15-D32、P15-G05、P15-X06、P15-X21、P15-X27。
- [上游](../../tasks/p15-1-ledger.json#L2068) `rusqlite`、`set_limit` ← P15-L03、`outside` ← P15-L05、`call` ← P15-R23、`gateway` ← P15-G02、`clap`。非前置引用 P15-L05 试跑的花费已经进了同一张表，try: 开头的照样查、P15-R23 命令行怎么把命令发给 Gateway。直接使用者 —。
- 写集 owns `crates/agent-runner/src/budget/report.rs`、`crates/agent-cli/src/cmd/cost.rs`。tests `crates/agent-runner/tests/ledger/cost_report.rs`、`crates/agent-cli/tests/ledger/cmd_cost.rs`。[change](../../tasks/p15-1-ledger.json#L2075) 0 项，[write](../../tasks/p15-1-ledger.json#L2076) 2 项。
- 整卡附项 [benign](../../tasks/p15-1-ledger.json#L2064) 2、[evidence](../../tasks/p15-1-ledger.json#L2065) 1。[挑战 2](../../tasks/_p15-challenges.json#L280)。外环[主责 / by](goal-outer.md) 0 / 24。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-ledger.json#L2079) 1=1,2,15、2=5,9,4,6,7,8、3=3、4=12,13,14、5=10,11。[点名](../../tasks/p15-1-ledger.json#L2001) 1 `totals_by_each_view`、2 `spend_without_an_agent_is_listed_as_none`、3 `estimated_amounts_are_marked`、4 `tie_and_empty`、5 `since_and_all_runs`、6 `today_shows_what_it_all_cost_and_what_the_limit_sees`、7 `chats_outside_the_books_are_named`、8 `nothing_outside_the_books_adds_no_line`、9 `trial_spending_is_listed`、10 `watch_asks_every_two_seconds`、11 `slow_report_is_asked_less_often`、12 `limits_can_be_read_and_set`、13 `a_limit_on_a_role_stops_that_role`、14 `bad_amounts_are_refused`、15 `large_ledger_is_read_without_blocking`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test ledger cost_report:: && cargo nextest run -p agent-cli --test ledger cmd_cost::`。绿 同命令。

### P15-L23

**artifact 命令** · 批 1 · 无 kind · S · 26 轮 · 删组控复 · [原件 L2087](../../tasks/p15-1-ledger.json#L2087) · 原批 1

- 设计 [模块 9.5](10-modules.md#L731)，[读](../../tasks/p15-1-ledger.json#L2099) `ledger-14`、`ledger-12`、`runner-16`。第 14 节 artifact 命令行。
- 卡约 从终端按版本取回并比对交付物，目标已存在时需明确同意。拒绝 默认覆盖用户已有文件。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 7 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ART-01。片 chat-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `existing_file_is_not_overwritten_silently` 锁住“artifact get p1 --to out.md。另一份取到 big.bin”的实际结果。与 `output_goes_through_a_pipe_cleanly` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 默认覆盖用户已有文件 仍能过，重开此卡断言与实跑证据。

- 等 —。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-D13、P15-X06、P15-X09、P15-X13、P15-X17、P15-X21、P15-X30。
- [上游](../../tasks/p15-1-ledger.json#L2135) `ArtifactCmd` ← P15-L13、`gateway` ← P15-G02、`Remote` ← P15-R23、`目标已经有了就直接报错，不用先看再写`、`write`。非前置引用 P15-L13 列、取、共享、保留、删都是发它，命令行不碰库、P15-R23 发命令、拿回复。直接使用者 —。
- 写集 owns `crates/agent-cli/src/cmd/artifact.rs`。tests `crates/agent-cli/tests/ledger/cmd_artifact.rs`。[change](../../tasks/p15-1-ledger.json#L2141) 0 项，[write](../../tasks/p15-1-ledger.json#L2142) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-ledger.json#L2131) 1、[evidence](../../tasks/p15-1-ledger.json#L2132) 1。[挑战 2](../../tasks/_p15-challenges.json#L286)。外环[主责 / by](goal-outer.md) 0 / 15。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-ledger.json#L2144) 1=1,7、2=2,3、3=5,6、4=4。[点名](../../tasks/p15-1-ledger.json#L2100) 1 `list_and_filters`、2 `get_writes_the_same_bytes`、3 `existing_file_is_not_overwritten_silently`、4 `diff_shows_what_changed`、5 `share_keep_delete_reach_the_service`、6 `bad_share_target_is_refused`、7 `output_goes_through_a_pipe_cleanly`。
- —。红 `cargo nextest run -p agent-cli --test ledger cmd_artifact::`。绿 同命令。

### P15-L25

**点头以后，授权、改判、不重复问** · 批 1 · 无 kind · M · 15 轮 · 选控复 · [原件 L933](../../tasks/p15-1-ledger.json#L933) · 原批 1

- 设计 [模块 9.2](10-modules.md#L674)，[读](../../tasks/p15-1-ledger.json#L945) `ledger-7-1`、`act-5-3`、`ledger-14`、`04-10`。L-44 到 L-47，L-148。
- 卡约 同范围新授权仅代答匹配项，撤销后未用批准回到待办，凭证仍由本人确认。拒绝 将凭证请求也当作普通批量授权自动答复。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 16 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ACT-10。片 books-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　重看时自己另比了一遍范围，flow:weekly 的授权把别的流程、别的项目里发给同一个人的也答掉。用 `crash_between_grant_and_answer` 锁住“①写文件前断电 ②文件写完、回答提交前断电 ③回答提交后断电。重开，对账一遍授权”的实际结果。与 `changed_or_expired_ones_are_asked_again` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 将凭证请求也当作普通批量授权自动答复 仍能过，重开此卡断言与实跑证据。

- 等 P15-L07、P15-P04。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-L08、P15-L09、P15-P10、P15-X06。
- [上游](../../tasks/p15-1-ledger.json#L1016) `picked` ← P15-P07、`add` ← P15-P04、`check` ← P15-P04、`answer` ← P15-L07、`rusqlite`。直接使用者 P15-P10、P15-L08、P15-L09、P15-L20。
- 写集 owns `crates/agent-runner/src/approve/grant.rs`。edits `crates/agent-runner/src/approve/store.rs`、`crates/agent-runner/src/approve/cmd.rs`。tests `crates/agent-runner/tests/ledger/approve_grant.rs`。[change](../../tasks/p15-1-ledger.json#L1022) 2 项，[write](../../tasks/p15-1-ledger.json#L1025) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-ledger.json#L1013) 3。[挑战 4](../../tasks/_p15-challenges.json#L288)。外环[主责 / by](goal-outer.md) 0 / 4。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-ledger.json#L1027) 1=1,2、2=3、3=5,7,11,12,13,14,15,16,6,4、4=8、5=9,10。[点名](../../tasks/p15-1-ledger.json#L946) 1 `approve_options_do_what_picked_says`、2 `folder_choice_adds_a_grant_first`、3 `grant_that_cannot_be_saved_leaves_the_ask_open`、4 `crash_between_grant_and_answer`、5 `new_grant_answers_the_other_four`、6 `new_grant_leaves_what_only_you_can_answer`、7 `reclassified_tool_answers_its_open_asks`、8 `edited_arguments_keep_both_digests`、9 `rejected_thing_is_not_asked_again_in_a_new_session`、10 `changed_or_expired_ones_are_asked_again` ✓、11 `revoked_grant_takes_back_what_it_answered`、12 `your_own_yes_goes_when_you_take_the_permission_back`、13 `a_yes_no_permission_covered_stays`、14 `cut_between_taking_back_and_rechecking`、15 `taken_before_a_crash_is_taken_back_too`、16 `a_permission_that_ran_out_keeps_your_yes`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test ledger approve_grant::`。绿 同命令。

### P15-L18

**开工前估价** · 批 2B · 无 kind · M · 43 轮 · 控复 · [原件 L6](../../tasks/p15-2b-ledger.json#L6) · 原批 2B

- 设计 [模块 9.1](10-modules.md#L648)，[读](../../tasks/p15-2b-ledger.json#L18) `ledger-5`、`ledger-1-2`、`flow-10-2`、`ledger-7-1`。L-34 到 L-36、L-120，L-9 里等你点的那种 Wait。L-30 里花得比估的多、说一声（budget::mark）。
- 卡约 估价含循环与未知列表边界，超过设定额先确认，重启后同一估价只提示一次。拒绝 恰好到阈值即拦截，并在重启后重复询问。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 15 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) BUD-10。片 think-2B-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　套着的只乘了一层，loop 里的 map，高值没有两层都乘。并行两支的时间加在了一起。历史不是 20 次时取错了第几个。用 `restore_never_starts_what_you_have_not_approved` 锁住“照恢复备份那样 void_open(None, "restored from backup")，断在提交前、提交后各一份，重开（没提交的再做一遍）。放开总停，走 10 轮。再对新的那条点 start”的实际结果。与 `single_agent_shows_nothing` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 恰好到阈值即拦截，并在重启后重复询问 仍能过，重开此卡断言与实跑证据。

- 等 P15-M08。隐式等 P15-G06。解锁 P15-R33、P15-R45、P15-W15、P15-X13。
- [上游](../../tasks/p15-2b-ledger.json#L86) `one_call` ← P15-L03、`ask` ← P15-L07、`rebody` ← P15-L07、`pick` ← P15-M08、`rusqlite`。直接使用者 P15-R45、P15-R33、P15-W15。
- 写集 owns `crates/agent-runner/src/budget/estimate.rs`。edits `crates/agent-runner/src/budget/hold.rs`、`crates/agent-runner/src/budget/sweep.rs`、`crates/agent-runner/src/budget/spend.rs`。tests `crates/agent-runner/tests/ledger/budget_estimate.rs`。[change](../../tasks/p15-2b-ledger.json#L92) 3 项，[write](../../tasks/p15-2b-ledger.json#L96) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-ledger.json#L82) 2、[evidence](../../tasks/p15-2b-ledger.json#L83) 1。[挑战 3](../../tasks/_p15-challenges.json#L281)。外环[主责 / by](goal-outer.md) 0 / 4。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-ledger.json#L98) 1=1、2=3,2、3=4,5、4=6、5=8,7,9,10,14、6=15、7=11,13,12。[点名](../../tasks/p15-2b-ledger.json#L19) 1 `fixed_graph_without_history`、2 `line_from_history_has_no_bracket`、3 `history_replaces_the_guess`、4 `loop_branch_and_unknown_list`、5 `rework_and_subflows`、6 `single_agent_shows_nothing`、7 `large_estimate_starts_without_line`、8 `over_the_line_asks_before_spending`、9 `review_shows_the_plan_before_starting`、10 `ask_over_waits_longer_than_60s`、11 `cancel_at_the_question`、12 `restore_never_starts_what_you_have_not_approved`、13 `crash_around_start`、14 `asking_again_after_a_patch_keeps_the_same_ask`、15 `twice_the_estimate_is_said_once`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test ledger budget_estimate::`。绿 同命令。

### P15-L19

**先排队后办** · 批 2B · 无 kind · M · 38 轮 · 选控复 · [原件 L107](../../tasks/p15-2b-ledger.json#L107) · 另审，若采纳在原批骨架前定兼容面，批 2B

- 设计 [模块 9.2](10-modules.md#L674)，[读](../../tasks/p15-2b-ledger.json#L119) `ledger-7-3`、`ledger-7-2`、`flow-8-3`、`ledger-8-2`、`04-10`。L-49、L-52、L-53、L-117。
- 卡约 外发排入后续步骤而会话继续，修改内容使旧批准失效，按来源可追踪新步骤。拒绝 重排后继续执行已批准但已被替换的旧正文。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 16 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ACT-10。片 judge-2B-1。功能点名 —，例名反查 —，场景 —。

**另审增量**　原约　mail_is_queued_and_the_session_goes_on 会追加根 later_ 工具步，拒绝时还会改 optional。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。禁止改图的运行采用原调用处等待批准，复用已有必须原位等的分支。开排队前判定，不能等写出根节点后再拒绝。理由与反例　隐藏 task patch 仍挡不住宿主自己扩图。
**验收差异**　`review_l19_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。后台受限 agent 步骤请求外发，批准前只有原待办，根图无 later_ 且版本不增。重启后批准只发一次，拒绝零发送。普通任务继续按原例排队。取证 `crates/agent-runner/tests/ledger/approve_later.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-F15、P15-F17、P15-L08、P15-L10。隐式等 P15-G06。解锁 P15-L24、P15-V04、P15-V09、P15-V10、P15-X13。
- [上游](../../tasks/p15-2b-ledger.json#L190) `add` ← P15-F25、`replace` ← P15-F15、`take` ← P15-L08、`look` ← P15-L10、`sha2`。直接使用者 P15-L24、P15-V04、P15-V09、P15-V10、P15-W26。
- 写集 owns `crates/agent-runner/src/approve/later.rs`。edits `crates/agent-runner/src/approve/session.rs`、`crates/agent-runner/src/approve/store.rs`、`crates/agent-runner/src/drive/worker.rs`。tests `crates/agent-runner/tests/ledger/approve_later.rs`。[change](../../tasks/p15-2b-ledger.json#L196) 3 项，[write](../../tasks/p15-2b-ledger.json#L200) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-ledger.json#L187) 3。[挑战 5](../../tasks/_p15-challenges.json#L282)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-ledger.json#L202) 1=1,4,5,6、2=10,2,11、3=8,15、4=7、5=3,13,14、6=16、7=9、8=12。[点名](../../tasks/p15-2b-ledger.json#L120) 1 `mail_is_queued_and_the_session_goes_on`、2 `queued_mail_is_sent_byte_for_byte`、3 `new_attempt_lands_on_the_same_step`、4 `two_mails_to_one_person_are_two_steps`、5 `line_break_in_the_target_is_a_space_in_the_step_id`、6 `five_letters_approved_together`、7 `rejected_later_step_keeps_done`、8 `approved_later_step_failure_is_reported`、9 `later_steps_found_from_their_origin`、10 `these_still_stop_and_wait`、11 `background_sessions_always_suspend` ✓、12 `crash_while_queueing`、13 `approved_but_not_started_does_not_send_the_old_text`、14 `reused_origin_keeps_your_yes`、15 `yes_while_the_origin_still_runs_is_sent_at_once`、16 `redone_without_asking_again_drops_the_mail`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test ledger approve_later::`。绿 同命令。

### P15-L24

**服务器的问题在后台怎么等** · 批 2B · 无 kind · M · 54 轮 · 选控复 · [原件 L213](../../tasks/p15-2b-ledger.json#L213) · 原批 2B

- 设计 [模块 9.2](10-modules.md#L674)，[读](../../tasks/p15-2b-ledger.json#L225) `ledger-7-5`、`ledger-7-3`、`ledger-9`、`runner-9`、`auto-8-2`。7.5 节 L-122、L-126。在 connect::wire 里接上。
- 卡约 服务反问生成唯一待办，未答或过期不得发送，崩溃恢复后获答才执行一次。拒绝 把问题过期记作用户确认并发送邮件。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 11 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ACT-10。片 judge-2B-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　键里的摘要只算了它的话，参数换了收件人，旧的 yes 照样拿去用。用 `killed_before_the_reply_asks_once` 锁住“①排队的提交前 ②提交后、结果进日志前 ③later_620c770c 开了待办后 ④你答了、还没重发，各断一次。重开，没答的补答 yes”的实际结果。与 `approved_call_is_not_asked_about_again` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 把问题过期记作用户确认并发送邮件 仍能过，重开此卡断言与实跑证据。

- 等 P15-C30、P15-L19、P15-R18、P15-R30。隐式等 P15-G06。解锁 P15-X13、P15-X30。
- [上游](../../tasks/p15-2b-ledger.json#L276) `choices` ← P15-C30、`ask` ← P15-L07、`later` ← P15-L19、`Blocked` ← P15-R30、`stream` ← P15-R18、`post` ← P15-A18、`unattended` ← P15-L10。直接使用者 —。
- 写集 owns `crates/agent-runner/src/approve/server.rs`。edits `crates/agent-runner/src/connect/action.rs`、`crates/agent-runner/src/approve/sweep.rs`、`crates/agent-runner/src/parts.rs`。tests `crates/agent-runner/tests/ledger/ask_server.rs`。[change](../../tasks/p15-2b-ledger.json#L284) 3 项，[write](../../tasks/p15-2b-ledger.json#L288) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-ledger.json#L273) 3。[挑战 4](../../tasks/_p15-challenges.json#L287)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-ledger.json#L290) 1=1,4,5、2=10、3=2、4=3,11、5=8,9、6=6,7。[点名](../../tasks/p15-2b-ledger.json#L226) 1 `tool_step_waits_then_sends_once`、2 `approved_call_is_not_asked_about_again`、3 `agent_step_is_queued_and_goes_on`、4 `answer_is_used_once`、5 `nobody_answers_for_you`、6 `no_means_it_is_not_called_again`、7 `expired_is_not_done`、8 `chat_answer_within_ten_minutes_continues`、9 `late_chat_answer_tells_the_session`、10 `what_you_see_for_each_kind_of_question`、11 `killed_before_the_reply_asks_once`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test ledger ask_server::`。绿 同命令。

### P15-L20

**撤销和补偿** · 批 3 · 无 kind · M · 61 轮 · 控复 · [原件 L6](../../tasks/p15-3-ledger.json#L6) · 原批 3

- 设计 [模块 9.3](10-modules.md#L694)，[读](../../tasks/p15-3-ledger.json#L18) `ledger-9`、`connect-5`、`ledger-8-1`、`flow-10-3`、`04-10`。L-70 到 L-73。
- 卡约 完成回执生成补偿，整任务逆序撤销，重启后重复请求沿用原撤销结果。拒绝 第二项撤销失败仍继续向前撤销。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 13 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ACT-05。片 judge-3。功能点名 05.5，例名反查 05.5，场景 —。

**保留理由**　照编号或建的先后倒着撤，不是照做成的先后。用 `crash_while_undoing` 锁住“①第一件标 undone 的提交前 ②提交后 ③第二件的删除对方已收到、结果没落日志，各断一次。重开接着撤”的实际结果。与 `one_click_undo_does_not_ask_again` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 第二项撤销失败仍继续向前撤销 仍能过，重开此卡断言与实跑证据。

- 等 P15-C08、P15-L11、P15-R08。隐式等 P15-G07。解锁 P15-X17、P15-X30。
- [上游](../../tasks/p15-3-ledger.json#L78) `undo` ← P15-C08、`create` ← P15-R08、`direct` ← P15-R18、`from_session` ← P15-L25、`conclude` ← P15-L11、`unattended` ← P15-L10。直接使用者 P15-X15。
- 写集 owns `crates/agent-runner/src/action/undo.rs`。edits `crates/agent-runner/src/action/store.rs`、`crates/agent-runner/src/action/cmd.rs`、`crates/agent-runner/src/parts.rs`。tests `crates/agent-runner/tests/ledger/action_undo.rs`。[change](../../tasks/p15-3-ledger.json#L85) 3 项，[write](../../tasks/p15-3-ledger.json#L89) 1 项。
- 整卡附项 [benign](../../tasks/p15-3-ledger.json#L74) 2、[evidence](../../tasks/p15-3-ledger.json#L75) 1。[挑战 4](../../tasks/_p15-challenges.json#L283)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-ledger.json#L91) 1=1、2=2,3、3=5,6,4、4=7,8、5=9,10、6=12,11、7=13。[点名](../../tasks/p15-3-ledger.json#L19) 1 `undo_is_filled_when_the_action_is_done`、2 `one_click_undo_does_not_ask_again`、3 `undo_asked_by_an_agent_goes_through_the_gate`、4 `what_cannot_be_undone_says_so`、5 `undo_after_the_window_is_refused`、6 `undo_inside_the_window_works`、7 `undo_that_fails_leaves_the_original`、8 `second_undo_returns_the_one_already_there`、9 `whole_run_is_undone_backwards`、10 `second_failure_stops_and_asks`、11 `undo_step_written_in_a_flow` ✓、12 `crash_while_undoing`、13 `event_kinds_are_these_twenty_one`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test ledger action_undo::`。绿 同命令。

### P15-L21

**放开无人看管的外部写入** · 批 3 · 无 kind · S · 66 轮 · 控复 · [原件 L100](../../tasks/p15-3-ledger.json#L100) · 另审，若采纳在原批骨架前定兼容面，批 3

- 设计 [模块 9.3](10-modules.md#L694)，[读](../../tasks/p15-3-ledger.json#L112) `ledger-7-4`、`ledger-4`、`ledger-10`、`ledger-8-3`、`04-13-2`。L-56 的五份证据，然后改常量。
- 卡约 手动、定时与通知入口共享子权限和每日限额，回执不明不得重发。拒绝 仅手动入口检查全局停止开关。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 7 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ACT-10。片 judge-3。功能点名 —，例名反查 —，场景 AT11。

**另审增量**　原约　three_ways_in_give_the_same_result 在批 3 才打开无人看管外发，child_never_gets_more_than_the_parent 用的是角色型临时助手。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。启用新限制后补手动、时间及外部通知三入口联测，明确临时助手、点名岗位及该任务强制禁项的区别。保持 L-55 的原批次开关。理由与反例　若把临时助手的交集规则套给全部岗位，会与 A-31 冲突。
**验收差异**　`review_l21_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。默认点名岗位按自身授权，临时助手无权拒绝。严格部署明确禁发时三入口及转交岗位发送数全零，无待办能把硬拒绝改成许可。合规放开后按正常账本执行。取证 `crates/agent-runner/tests/ledger/unattended_writes.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-L06、P15-L11、P15-L12、P15-W07、P15-W09。隐式等 P15-G07、P15-X15、P15-X16、P15-X37、P15-X45、P15-X51。解锁 P15-D13、P15-W26、P15-X17、P15-X21。
- [上游](../../tasks/p15-3-ledger.json#L148) `unattended` ← P15-R16、`fire` ← P15-W07、`hook` ← P15-W09、`set` ← P15-L12、`conclude` ← P15-L11。直接使用者 —。
- 写集 edits `crates/agent-runner/src/action/gate.rs`、`crates/agent-runner/tests/ledger/action_store.rs`、`crates/agent-runner/tests/runner/ext.rs`、`tests/scenarios/tests/ledger_scenes.rs`、`docs/04-spec/19-ledger.md`。tests `crates/agent-runner/tests/ledger/unattended_writes.rs`。[change](../../tasks/p15-3-ledger.json#L154) 6 项，[write](../../tasks/p15-3-ledger.json#L161) 0 项。
- 整卡附项 [benign](../../tasks/p15-3-ledger.json#L144) 1、[evidence](../../tasks/p15-3-ledger.json#L145) 2。[挑战 5](../../tasks/_p15-challenges.json#L284)。外环[主责 / by](goal-outer.md) 0 / 31。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-ledger.json#L162) 1=7,3,4,5,1,2、2=6。[点名](../../tasks/p15-3-ledger.json#L113) 1 `three_ways_in_give_the_same_result` ✓、2 `child_never_gets_more_than_the_parent` ✓、3 `daily_limit_stops_background_writes`、4 `total_stop_covers_all_three_ways_in`、5 `unclear_receipt_is_never_sent_twice`、6 `the_sentence_is_gone`、7 `background_send_works_after_l21`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test ledger --test runner unattended_writes:: action_store:: ext:: && cargo build -p agent-cli --features testkit && cargo nextest run -p scenarios --test ledger_scenes slow_yes_still_sends`。绿 同命令。

### P15-L22

**钱紧时怎么取舍** · 批 4 · 无 kind · S · 78 轮 · 控复 · [原件 L6](../../tasks/p15-4-ledger.json#L6) · 原批 4

- 设计 [模块 9.1](10-modules.md#L648)，[读](../../tasks/p15-4-ledger.json#L18) `ledger-6`、`ledger-4`。L-38 的表和到顶那一行、L-39 的句子。别的接线归 P15-R35。
- 卡约 钱紧后压缩并发仍保必要步骤和指定模型，交接断电后状态与操作一致。拒绝 为省钱偷偷替换用户点名模型。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 9 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) BUD-08。片 think-4。功能点名 04.4，例名反查 —，场景 —。

**保留理由**　几条规则互相盖住，不急的任务里必需步骤试过一次还答 retry，或减半减到了 0。用 `crash_while_handing_over` 锁住“budget::short 那个事务的 db.commit.before、db.commit.after 各断一次。重开，b 还在等就再走一遍”的实际结果。与 `nothing_changes_below_the_line` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 为省钱偷偷替换用户点名模型 仍能过，重开此卡断言与实跑证据。

- 等 P15-L06。隐式等 P15-G08。解锁 P15-R35、P15-X21。
- [上游](../../tasks/p15-4-ledger.json#L61) `finish` ← P15-R10、`short` ← P15-L06、`thrift` ← P15-G08。直接使用者 P15-R35。
- 写集 owns `crates/agent-runner/src/budget/thrift.rs`。edits `crates/agent-runner/src/budget/sweep.rs`。tests `crates/agent-runner/tests/ledger/budget_thrift.rs`。[change](../../tasks/p15-4-ledger.json#L65) 1 项，[write](../../tasks/p15-4-ledger.json#L67) 1 项。
- 整卡附项 [benign](../../tasks/p15-4-ledger.json#L58) 2。[挑战 4](../../tasks/_p15-challenges.json#L285)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-ledger.json#L69) 1=2,1,6,7、2=4,5、3=3、4=8,9。[点名](../../tasks/p15-4-ledger.json#L19) 1 `nothing_changes_below_the_line`、2 `table_at_the_line`、3 `each_kind_has_its_own_sentence`、4 `optional_steps_give_way`、5 `required_steps_retry_once_when_not_urgent`、6 `halving_never_reaches_zero`、7 `named_model_is_not_swapped`、8 `not_urgent_task_hands_over_without_asking`、9 `crash_while_handing_over`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test ledger budget_thrift::`。绿 同命令。
