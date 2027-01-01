# runner · 47 张主记录

[首页](goal.md) · [字段规则与全卡索引](goal-index.md) · [执行模板](goal-execute.md) · [依赖](goal-schedule.md) · [专题](goal-loop.md)

取 c5a21d0。条目中的“验收差异”是审议编号，纠正文义优先沿用原例，提议增量未生效。按原文件内 cases 从 1 开始，施工一栏左边为步骤，右边为用例位置，✓ 为原 expect: pass。点原件看完整输入和步骤，不以转述重写期望。

### P15-R01

**写线程和读连接** · 批 1 · 无 kind · M · 4 轮 · 控复 · [原件 L6](../../tasks/p15-1-runner.json#L6) · 原批 1

- 设计 [模块 8.1](10-modules.md#L514)，[读](../../tasks/p15-1-runner.json#L18) `runner-2-3`、`runner-1`、`runner-2-2`、`00-6`。Core、Ids、Bus、Faults。R-12 到 R-16（R-13 的 scoped 里内存那一半归 R03）。
- 卡约 多写者和慢读者并行时核对连续序号，只有提交成功后才通知并应答。拒绝 事务提交之前发送成功通知。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 14 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) RUN-01、RUN-03。片 db-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　scoped 只在卡上那一种套法对，里层失败把外层、兄弟写的也退了，或没退干净。用 `cut_before_commit_nothing_after` 锁住“写一次。不关，直接重开同一个库。这回不断电，把同样的写再做一次”的实际结果。与 `slow_read_does_not_block_write` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 事务提交之前发送成功通知 仍能过，重开此卡断言与实跑证据。

- 等 —。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-A01、P15-L03、P15-L07、P15-L10、P15-L13、P15-R02、P15-R03、P15-R46、P15-R47、P15-V01、P15-X06。
- [上游](../../tasks/p15-1-runner.json#L81) `rusqlite`、`写线程是标准库线程，闭包 panic 用它接住，线程不死`、`panic_text`、`getrandom`、`tokio`、`cut` ← P1-X47。直接使用者 P15-L03、P15-L07、P15-L10、P15-L13、P15-R47、P15-R46、P15-R02、P15-R03、P15-R06、P15-R07、P15-R09、P15-R11、P15-A18、P15-C09、P15-R26、P15-M27、P15-A01、P15-A10、P15-W07、P15-W23、P15-W22、P15-S45、P15-W25、P15-C14、P15-S29、P15-N02。
- 写集 owns `crates/agent-runner/src/core.rs`、`crates/agent-runner/src/db/writer.rs`、`crates/agent-runner/src/db/read.rs`。tests `crates/agent-runner/tests/runner/db_write.rs`、`crates/agent-runner/tests/runner/crash_db.rs`。[change](../../tasks/p15-1-runner.json#L88) 0 项，[write](../../tasks/p15-1-runner.json#L89) 3 项。
- 整卡附项 [benign](../../tasks/p15-1-runner.json#L78) 1。[挑战 6](../../tasks/_p15-challenges.json#L373)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-runner.json#L93) 1=1,3,4、2=8,9,14,10、3=5,6、4=2,7、5=11、6=12,13。[点名](../../tasks/p15-1-runner.json#L19) 1 `hundred_writers_get_unbroken_seq`、2 `failed_closure_leaves_nothing`、3 `dropped_call_still_commits`、4 `queue_holds_256_then_caller_waits`、5 `reply_comes_after_commit_and_bell`、6 `write_that_changes_nothing_rings_no_bell`、7 `scoped_undoes_only_its_own_part`、8 `slow_read_does_not_block_write`、9 `four_readers_and_they_cannot_write`、10 `reads_counts_statements_not_closures`、11 `one_transaction_one_time`、12 `cut_before_commit_nothing_after`、13 `cut_after_commit_everything_there`、14 `closed_db_says_closed`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test runner db_write:: crash_db::`。绿 同命令。

### P15-R02

**打开、迁移、备份** · 批 1 · 无 kind · L · 12 轮 · 控复 · [原件 L214](../../tasks/p15-1-runner.json#L214) · 原批 1

- 设计 [模块 8.1](10-modules.md#L514)，[读](../../tasks/p15-1-runner.json#L226) `runner-2-1`、`runner-2-2`、`runner-2-3`、`runner-1`。R-6 到 R-11、R-157，OpenError::exit。
- 卡约 从旧版迁移及中断重开后核对备份时点和新建库一致性。拒绝 备份失败仍改写原库结构。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 20 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) RUN-03。片 db-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　每份迁移各自提交，卡上只有一步要升，看不出来。升到第二步失败就留下半截。用 `cut_during_migration_can_try_again` 锁住“①第 2 份 SQL 里加完列以后，在提交前断电（db.commit.before），重开。②提交后断电（db.commit.after），重开”的实际结果。与 `writes_continue_while_backup_copies` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 备份失败仍改写原库结构 仍能过，重开此卡断言与实跑证据。

- 等 P15-R01。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-R05、P15-S24、P15-X06。
- [上游](../../tasks/p15-1-runner.json#L314) `rusqlite`、`Db` ← P15-R01、`v1.sql` ← P15-G04、`rename_replace`、`sync_dir`、`升级前那份备份的修改时间改成上次活着的时刻`、`测试里解开旧版样本 home.tar.gz。三个系统都自带`。直接使用者 P15-S07、P15-R05、P15-S24。
- 写集 owns `crates/agent-runner/src/db/open.rs`、`crates/agent-runner/src/db/migrate.rs`、`crates/agent-runner/src/db/backup.rs`。tests `crates/agent-runner/tests/runner/db_open.rs`。[change](../../tasks/p15-1-runner.json#L322) 0 项，[write](../../tasks/p15-1-runner.json#L323) 3 项。
- 整卡附项 [benign](../../tasks/p15-1-runner.json#L311) 1。[挑战 8](../../tasks/_p15-challenges.json#L374)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-runner.json#L327) 1=1,5,6、2=3,4,2、3=14,15、4=8,9,10、5=7,19,12,20,11、6=13,18、7=16,17。[点名](../../tasks/p15-1-runner.json#L227) 1 `new_and_empty_file_become_our_db`、2 `same_version_opens_without_backup`、3 `foreign_database_is_left_alone`、4 `newer_schema_refuses_and_names_both`、5 `every_connection_has_the_settings`、6 `no_wal_says_use_local_disk`、7 `old_db_is_backed_up_then_migrated`、8 `rebuilding_a_table_keeps_its_children`、9 `upgraded_schema_equals_fresh_schema`、10 `each_number_adds_exactly_these_tables`、11 `released_db_ends_up_the_same_as_a_new_one`、12 `backup_failure_stops_the_migration`、13 `cut_during_migration_can_try_again`、14 `backup_is_the_moment_it_started`、15 `writes_continue_while_backup_copies`、16 `full_disk_pauses_writes_then_recovers`、17 `corrupt_page_stops_and_names_the_backup`、18 `interrupted_backup_is_not_taken_for_a_backup`、19 `doing_says_backup_then_upgrade`、20 `backup_before_upgrade_carries_the_last_alive_time`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test runner db_open::`。绿 同命令。

### P15-R03

**事件、投影、收尾函数** · 批 1 · 无 kind · M · 12 轮 · 控复 · [原件 L336](../../tasks/p15-1-runner.json#L336) · 原批 1

- 设计 [模块 8.1](10-modules.md#L514)，[读](../../tasks/p15-1-runner.json#L348) `runner-2-4`、`runner-17`、`runner-2-3`、`flow-4-1`、`00-6`。R-17 到 R-19、R-21、R-154，R-13 的 Tx::scoped 退内存那一半，R-113、R-114。收尾函数循环 parts.rs 的 events steps left ended 四张表（R-204）。
- 卡约 父任务收尾时关键行失败整笔回滚，非关键通知失败只撤自身，重建等于在线投影。拒绝 将子任务取消失败按普通通知隔离仍提交父终态。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 17 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) RUN-03、OPS-05。片 db-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　某种命令次序下，边做边改的投影和从事件折出来的不一样。卡上那一个固定种子碰不到。用 `cut_around_the_final_commit` 锁住“①db.commit.before 断电。②db.commit.after 断电。各自重开再报一遍”的实际结果。与 `rework_days_later_does_not_count_the_gap` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 将子任务取消失败按普通通知隔离仍提交父终态 仍能过，重开此卡断言与实跑证据。

- 等 P15-F11、P15-R01、P15-R46、P15-R47。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-A18、P15-L10、P15-R06、P15-R08、P15-R09、P15-R11、P15-R32、P15-S05、P15-W01、P15-X06、P15-X30。
- [上游](../../tasks/p15-1-runner.json#L423) `release` ← P15-F11、`note` ← P15-R47、`run_ended` ← P15-R46、`scoped` ← P15-R01、`改状态只复制动到的那一步，4000 步的任务也不用整份抄`、`tell` ← P15-G04、`serde_json`、`Rig` ← P15-G04。直接使用者 P15-W01、P15-S05、P15-L11、P15-L12、P15-R06、P15-R08、P15-R09、P15-A18、P15-V03、P15-R32、P15-A05、P15-V15、P15-R40。
- 写集 owns `crates/agent-runner/src/db/project.rs`。tests `crates/agent-runner/tests/runner/db_project.rs`、`crates/agent-runner/tests/runner/trace.rs`。[change](../../tasks/p15-1-runner.json#L432) 0 项，[write](../../tasks/p15-1-runner.json#L433) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-runner.json#L420) 2。[挑战 8](../../tasks/_p15-challenges.json#L375)。外环[主责 / by](goal-outer.md) 0 / 5。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-runner.json#L435) 1=5,4,6、2=7,8、3=1,2,3、4=14,15、5=13,9,12、6=10,11、7=16,17。[点名](../../tasks/p15-1-runner.json#L349) 1 `two_hundred_commands_then_rebuild_is_equal`、2 `rebuild_without_old_rows_uses_created`、3 `trimmed_run_survives_rebuild`、4 `rejected_command_writes_nothing`、5 `events_line_up_with_the_run_stream`、6 `same_report_twice_changes_nothing`、7 `restarting_the_same_attempt_keeps_start_time`、8 `rework_days_later_does_not_count_the_gap`、9 `failing_hook_does_not_stop_the_run`、10 `full_disk_in_a_hook_rolls_all_back`、11 `constraint_error_in_a_hook_still_ends_the_task`、12 `hook_that_created_then_failed_leaves_nothing`、13 `hooks_run_once_per_thing`、14 `cache_changes_only_after_commit`、15 `copy_only_touches_the_changed_step`、16 `no_message_text_in_the_db`、17 `cut_around_the_final_commit`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test runner db_project:: trace::`。绿 同命令。

### P15-R05

**抢锁、届号、启动和退出** · 批 1 · 无 kind · M · 16 轮 · 控复 · [原件 L444](../../tasks/p15-1-runner.json#L444) · 原批 1

- 设计 [模块 8.7](10-modules.md#L617)，[读](../../tasks/p15-1-runner.json#L456) `runner-1`、`runner-11`、`runner-12-1`、`runner-13`。R-1 到 R-5，Busy::exit。
- 卡约 两个后台争同目录，核对唯一持锁者和换代后旧实例写入被拒。拒绝 旧实例只在启动时检查代次，交接后仍可写。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 10 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) RUN-01、RUN-08。片 drive-1。功能点名 01.1，例名反查 01.1，场景 —。

**保留理由**　只在本进程里记“已经拿过”的锁，同一个进程抢两次的样例能过，另一个进程照样抢得到。用 `open_after_a_crash_gets_a_new_epoch` 锁住“各自重开”的实际结果。与 `startup_order_is_fixed` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 旧实例只在启动时检查代次，交接后仍可写 仍能过，重开此卡断言与实跑证据。

- 等 P15-R02、P15-R11。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-R19、P15-R21、P15-R24、P15-R37、P15-S04、P15-X06。
- [上游](../../tasks/p15-1-runner.json#L503) `lock`、`系统管的锁：进程没了自动放，睡着不放`、`Db::open` ← P15-R02、`Driver` ← P15-R11、`call` ← P15-R06、`notify::local` ← P15-G04。非前置引用 P15-R06 命令从哪进来都走它，Runner 的 Control 只转一手。直接使用者 P15-D31、P15-S04、P15-R37、P15-R20、P15-R42、P15-R21、P15-R24、P15-S41、P15-W16。
- 写集 owns `crates/agent-runner/src/runner.rs`。tests `crates/agent-runner/tests/runner/runner_open.rs`。[change](../../tasks/p15-1-runner.json#L510) 0 项，[write](../../tasks/p15-1-runner.json#L511) 1 项。
- 整卡附项 —。[挑战 6](../../tasks/_p15-challenges.json#L376)。外环[主责 / by](goal-outer.md) 0 / 7。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-runner.json#L513) 1=1,2、2=6,10、3=3,4,8、4=5、5=7、6=9。[点名](../../tasks/p15-1-runner.json#L457) 1 `second_lock_is_held`、2 `unreadable_lock_file_is_an_error_not_free`、3 `startup_order_is_fixed`、4 `core_opens_without_a_new_epoch`、5 `newer_epoch_fences_the_old_runner`、6 `held_lock_exit_codes`、7 `here_only_runs_its_own_family`、8 `open_after_a_crash_gets_a_new_epoch`、9 `stuck_boot_says_where`、10 `here_is_named_when_it_holds_the_lock`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test runner runner_open::`。绿 同命令。

### P15-R06

**命令分派和去重** · 批 1 · 无 kind · M · 13 轮 · 选控 · [原件 L586](../../tasks/p15-1-runner.json#L586) · 另审，若采纳在原批骨架前定兼容面，批 1

- 设计 [模块 8.3](10-modules.md#L546)，[读](../../tasks/p15-1-runner.json#L598) `runner-3-1`、`runner-3-2`、`00-7`、`00-14`。R-22 到 R-27、R-141。propose 先接空函数，P15-L08 填。
- 卡约 跨入口重发同一写请求只执行一次，核对调用身份和审批结果。拒绝 提交成功回包丢失导致重试再次触发外部动作。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 14 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) API-01、RUN-04。片 db-1。功能点名 12.1，例名反查 12.1，场景 —。

**另审增量**　原约　session_can_submit_patch_pause_cancel 允许会话发控制命令，R-23 统一分档。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。如提供显式禁后台或禁委派，在可信分派入口识别等价命令及真实来源，普通会话不能借通用客户端、已有服务或批准回放扩权。管理员保留查询、撤销、停止。理由与反例　删掉模型工具名不能阻止其他命令入口，拒绝所有控制又会使旧任务失管。
**验收差异**　`review_r06_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。同一服务下，受限会话重发提交或变相新建均无新任务、外发或待批，管理员仍能查并取消旧任务。重启同验，无权限的查询也不得取得旧回复。取证 `crates/agent-runner/tests/runner/control.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-R03。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-L08、P15-L14、P15-P10、P15-R22、P15-R23、P15-S01、P15-X06。
- [上游](../../tasks/p15-1-runner.json#L661) `write` ← P15-R01、`state` ← P15-R03、`propose` ← P15-G04、`sha2`、`serde_json`、`tokio`。直接使用者 P15-P10、P15-P11、P15-S01、P15-L08、P15-L14、P15-R05、P15-R38、P15-R23、P15-R25、P15-A06、P15-C14、P15-S38。
- 写集 owns `crates/agent-client/src/api.rs`、`crates/agent-client/src/control.rs`、`crates/agent-runner/src/dispatch.rs`、`crates/agent-runner/src/db/requests.rs`。tests `crates/agent-runner/tests/runner/control.rs`。[change](../../tasks/p15-1-runner.json#L668) 0 项，[write](../../tasks/p15-1-runner.json#L669) 4 项。
- 整卡附项 [benign](../../tasks/p15-1-runner.json#L658) 4。[挑战 9](../../tasks/_p15-challenges.json#L377)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-runner.json#L674) 1=2、2=1,3,4,6,5、3=7、4=8,9,10、5=11,12、6=13、7=14。[点名](../../tasks/p15-1-runner.json#L599) 1 `envelope_round_trips`、2 `bad_envelopes_name_the_field`、3 `same_id_runs_once`、4 `reads_are_not_deduped`、5 `looking_leaves_nothing_behind`、6 `failed_command_is_tried_again`、7 `slow_command_waits_for_the_first`、8 `session_has_three_answers`、9 `session_cannot_settle_an_unknown_action`、10 `session_can_submit_patch_pause_cancel`、11 `hook_cannot_call_its_own_session`、12 `hook_may_send_to_other_session`、13 `caps_list_every_object`、14 `cut_between_commit_and_reply`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test runner control::`。绿 同命令。

### P15-R07

**推送** · 批 1 · 无 kind · S · 10 轮 · 控复 · [原件 L683](../../tasks/p15-1-runner.json#L683) · 原批 1

- 设计 [模块 8.1](10-modules.md#L514)，[读](../../tasks/p15-1-runner.json#L695) `runner-3-3`、`runner-2-3`、`00-7`。R-28 到 R-31。
- 卡约 从任意游标断线续订，慢读者不影响其他订阅且序号无漏重。拒绝 过滤掉的事件不推进游标导致重连重复读取。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 7 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) API-01。片 db-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　过滤和 Reset 只在样例那几组上对，只写种类、写几个前缀、挖过几段、位置正好在边上时吐错。用 `lost_position_gets_reset` 锁住“分别从 100、400、498、5000 开始读。再从 499、950 开始读”的实际结果。与 `reader_that_never_reads_does_not_hurt_others` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 过滤掉的事件不推进游标导致重连重复读取 仍能过，重开此卡断言与实跑证据。

- 等 P15-R47。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-R09、P15-R19、P15-S02、P15-X06、P15-X27。
- [上游](../../tasks/p15-1-runner.json#L730) `Bus` ← P15-R01、`page` ← P15-R47、`futures-util`、`tokio`。直接使用者 P15-S02、P15-R09、P15-R19。
- 写集 owns `crates/agent-runner/src/db/watch.rs`。tests `crates/agent-runner/tests/runner/watch.rs`。[change](../../tasks/p15-1-runner.json#L735) 0 项，[write](../../tasks/p15-1-runner.json#L736) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-runner.json#L727) 1。[挑战 3](../../tasks/_p15-challenges.json#L378)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-runner.json#L738) 1=1,2、2=3、3=4、4=6,5、5=7。[点名](../../tasks/p15-1-runner.json#L696) 1 `reconnect_from_any_seq_no_gap_no_dup`、2 `filter_by_prefix_and_kind`、3 `skipped_rows_still_move_the_position`、4 `lost_position_gets_reset`、5 `reader_that_never_reads_does_not_hurt_others`、6 `new_rows_arrive_without_asking_again`、7 `who_watches_a_stream_is_known_in_memory`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test runner watch::`。绿 同命令。

### P15-R08

**收任务、三种图** · 批 1 · 无 kind · M · 16 轮 · 组定控复 · [原件 L745](../../tasks/p15-1-runner.json#L745) · P15-G04 前定边界，批 1 验

- 设计 [模块 8.4](10-modules.md#L566)，[读](../../tasks/p15-1-runner.json#L757) `runner-4`、`runner-6-4`、`flow-5-2`、`00-5`、`00-14`。R-32 到 R-35、R-38、R-64。
- 卡约 任务已持久化才应答，重发不重复建任务，估价不留副作用。拒绝 创建任务后另开事务才写预算账户。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 17 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) RUN-04、LOOP-02。片 drive-1。功能点名 10.2，例名反查 10.2，场景 —。

**另审增量**　原约　create、estimate、patch 共用 vet。later_shapes_are_refused_by_name 的挡板到 P15-R33 即撤。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。若采纳严格运行约束，在任务创建时由宿主算出有效范围并随 created 保存。估价和提交共用结构判定，区分仅批次未就绪与部署明确禁用。理由与反例　若借用临时挡板，批 2B 就会自动恢复本应禁用的路径。
**验收差异**　`review_r08_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。默认原例不变。受限目标可选单步，显式合法图照收。禁止的图两入口都拒，runs、accounts、事件、规划模型请求不增。移除批次挡板后同一限制仍生效。取证 `crates/agent-runner/tests/runner/task.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-B13、P15-F06、P15-L03、P15-R03。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-A04、P15-B32、P15-L20、P15-M21、P15-R10、P15-R21、P15-S44、P15-V10、P15-W07、P15-X06。
- [上游](../../tasks/p15-1-runner.json#L832) `apply` ← P15-R03、`check` ← P15-F06、`set_limit` ← P15-L03、`needs_model` ← P15-G04、`quote` ← P15-F05、`active` ← P15-G04、`Apps` ← P15-B13、`shared_with` ← P15-G04、`sha2`。直接使用者 P15-S44、P15-R10、P15-R21、P15-B32、P15-M21、P15-M39、P15-A04、P15-A08、P15-A11、P15-V10、P15-W07、P15-L20、P15-N15、P15-N20。
- 写集 owns `crates/agent-runner/src/task/create.rs`、`crates/agent-runner/src/task/shapes.rs`。tests `crates/agent-runner/tests/runner/task.rs`。[change](../../tasks/p15-1-runner.json#L842) 0 项，[write](../../tasks/p15-1-runner.json#L843) 2 项。
- 整卡附项 [benign](../../tasks/p15-1-runner.json#L829) 4。[挑战 8](../../tasks/_p15-challenges.json#L379)。外环[主责 / by](goal-outer.md) 0 / 5。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-runner.json#L846) 1=15,14、2=1,2,3,4,17、3=5、4=6、5=7、6=9,10,11、7=8,12、8=13、9=16。[点名](../../tasks/p15-1-runner.json#L758) 1 `same_request_id_makes_one_run`、2 `two_bad_steps_are_both_reported`、3 `later_shapes_are_refused_by_name`、4 `braces_in_the_goal_stay_text`、5 `create_opens_accounts_with_the_limits`、6 `a_child_of_an_agent_may_not_change_its_method`、7 `artifact_named_in_the_input_is_shared_with_the_task`、8 `only_path_is_stored`、9 `fourth_level_of_children_is_refused`、10 `check_task_not_counted_as_depth`、11 `ten_thousand_active_tasks_ok`、12 `stopped_everything_still_accepts`、13 `estimate_leaves_nothing_behind`、14 `goal_output_format_lands_on_the_last_step`、15 `three_shapes`、16 `cut_around_create`、17 `submit_is_on_disk_before_the_reply`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test runner task::`。绿 同命令。

### P15-R09

**看任务** · 批 1 · 无 kind · M · 13 轮 · 组定控复 · [原件 L857](../../tasks/p15-1-runner.json#L857) · 原批 1

- 设计 [模块 8.4](10-modules.md#L566)，[读](../../tasks/p15-1-runner.json#L869) `runner-4`、`runner-5-2`、`runner-2-3`、`00-6`。R-36、R-46、R-134、R-139（take 除外）、R-156、R-190。verify::outcome、record::steps、wait::view 先是空的，照样接上。
- 卡约 历史裁剪后仍能核对结果、欠缺步骤与排队原因。拒绝 将查询错误表示成没有任务。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 17 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) RUN-04。片 drive-1。功能点名 01.4，例名反查 01.4，场景 —。

**保留理由**　几样同时有时谁先，只照样例那两对写，6 排在 4 前面、等回答排在钱后面也能过。用 `trim_is_all_or_nothing` 锁住“trim 的提交前、提交后各断一次，重开”的实际结果。与 `in_use_covers_waiting_tasks` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 将查询错误表示成没有任务 仍能过，重开此卡断言与实跑证据。

- 等 P15-R03、P15-R07。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-R10、P15-R11、P15-R24、P15-R39、P15-X06。
- [上游](../../tasks/p15-1-runner.json#L944) `state` ← P15-R03、`outcome` ← P15-G04、`asks` ← P15-G04、`active` ← P15-G04、`scoped` ← P15-R01、`note` ← P15-R03、`watch` ← P15-R07。直接使用者 P15-R10、P15-R11、P15-R39、P15-A13、P15-V15。
- 写集 owns `crates/agent-runner/src/task/view.rs`。tests `crates/agent-runner/tests/runner/task_view.rs`。[change](../../tasks/p15-1-runner.json#L952) 0 项，[write](../../tasks/p15-1-runner.json#L953) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-runner.json#L941) 2。[挑战 5](../../tasks/_p15-challenges.json#L380)。外环[主责 / by](goal-outer.md) 0 / 9。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-runner.json#L955) 1=6,1,2,14、2=5、3=3,4,15,16,17、4=10、5=7,11、6=12,13、7=8,9。[点名](../../tasks/p15-1-runner.json#L870) 1 `view_says_three_things_apart`、2 `view_shows_this_share_and_the_total`、3 `queued_step_says_why`、4 `view_carries_what_others_fill_in`、5 `list_pages_by_500_and_hides_checks`、6 `unknown_task_is_not_found`、7 `trimmed_task_still_shows_its_ending`、8 `in_use_covers_waiting_tasks`、9 `failed_lookup_is_an_error_not_an_empty_list`、10 `result_shows_what_is_missing_too`、11 `trim_is_all_or_nothing`、12 `old_one_off_sessions_are_cleaned`、13 `long_chat_drops_old_rounds`、14 `view_shows_the_last_notices`、15 `stopped_tasks_say_which_kind_and_what_to_type`、16 `stuck_behind_a_failed_task_says_what_to_type`、17 `running_tasks_have_no_next`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test runner task_view::`。绿 同命令。

### P15-R10

**改任务。task 工具** · 批 1 · 无 kind · M · 17 轮 · 组定控复 · [原件 L964](../../tasks/p15-1-runner.json#L964) · P15-G04 前定边界，批 1 验

- 设计 [模块 8.4](10-modules.md#L566)，[读](../../tasks/p15-1-runner.json#L976) `runner-4`、`flow-5-5`、`00-7`、`ledger-7-1`。R-37、R-131、R-174、其余写操作、task 工具。
- 卡约 运行中修改图时增权或减验需审批，冲突或断电不留下部分修改。拒绝 只审查新增权限而直接删除现有验收。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 24 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) API-03。片 drive-1。功能点名 —，例名反查 17.4，场景 —。

**另审增量**　原约　patch_that_drops_a_check_becomes_a_todo 中，某些减验可由本人同意，手工补丁也能直改。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。严格运行把超出已审定义的修改指向新草稿和重新审定，不把现有一次批准或操作者身份当作解锁。保留原模式的增权待批、冲突说明和合法重试。原义先用 P15-F25 纯候选和完整上下文合并报错，提交与预演共用。严格固化属于额外裁决。理由与反例　明示受审版本需要区分日常操作权与改版权。
**验收差异**　`review_r10_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。模型、用户命令及旧待办分别尝试去掉审批或换外发目标，严格运行图版本、下游就绪、外发均不变。原模式照原例可批，严格模式同一实现重试仍可走。取证 `crates/agent-runner/tests/runner/task_change.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-A18、P15-F25、P15-L08、P15-L10、P15-R08、P15-R09。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-D26、P15-R20、P15-R25、P15-R27、P15-R38、P15-R45、P15-V17、P15-X06。
- [上游](../../tasks/p15-1-runner.json#L1079) `vet` ← P15-R08、`patch` ← P15-F25、`release` ← P15-F11、`propose` ← P15-L08、`under` ← P15-L10、`post` ← P15-A18、`trimmed_ms` ← P15-R09。直接使用者 P15-R38、P15-M35、P15-R45、P15-V17、P15-W13、P15-L22。
- 写集 owns `crates/agent-runner/src/task/change.rs`、`crates/agent-runner/src/tools/task.rs`。tests `crates/agent-runner/tests/runner/task_change.rs`、`crates/agent-runner/tests/runner/tool_task.rs`。[change](../../tasks/p15-1-runner.json#L1087) 0 项，[write](../../tasks/p15-1-runner.json#L1088) 2 项。
- 整卡附项 [benign](../../tasks/p15-1-runner.json#L1076) 1。[挑战 7](../../tasks/_p15-challenges.json#L381)。外环[主责 / by](goal-outer.md) 0 / 8。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-runner.json#L1091) 1=3、2=12,14,15,16,17、3=1,2,6,7、4=4,5、5=8,10,11,24,22,23,9,18、6=13、7=19,20,21。[点名](../../tasks/p15-1-runner.json#L977) 1 `patch_with_a_bad_graph_changes_nothing`、2 `stale_patch_says_who_changed_what`、3 `every_reject_has_its_error_code`、4 `patch_with_more_rights_becomes_a_todo`、5 `patch_that_drops_a_check_becomes_a_todo`、6 `model_change_on_a_running_step_waits_for_next_attempt`、7 `parallel_can_change_halfway`、8 `retry_keeps_gen_and_done_steps`、9 `retry_redoes_one_step_that_was_done`、10 `trimmed_task_retry_says_when`、11 `retry_with_another_model`、12 `resume_all_only_wakes_the_crash_paused`、13 `finish_keeps_done_steps_and_is_incomplete`、14 `cancel_soft_and_now`、15 `first_moves_it_up_and_keeps_its_limits`、16 `first_on_a_finished_task_says_so`、17 `cancel_reply_lists_what_already_happened`、18 `release_moves_a_held_step`、19 `model_tool_is_always_the_session`、20 `own_task_needs_no_id`、21 `outside_a_task_the_id_is_required`、22 `cut_around_retry`、23 `cut_while_moving_it_to_the_front`、24 `retry_asks_for_the_current_config`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test runner task_change:: tool_task::`。绿 同命令。

### P15-R11

**调度循环和名额簿** · 批 1 · 无 kind · L · 15 轮 · 控复 · [原件 L1195](../../tasks/p15-1-runner.json#L1195) · P15-G04 前定边界，批 1 验

- 设计 [模块 8.5](10-modules.md#L582)，[读](../../tasks/p15-1-runner.json#L1207) `runner-5-1`、`runner-5-2`、`runner-5-3`、`flow-7`、`runner-1`。R-39 到 R-44、R-46 到 R-48、R-123、R-130，R-167 里排先后那一半、R-168 里数次数那一半。5.1 表里 Expand 一行归 R33，R-39 开头看配置那句归 R12。
- 卡约 多项目占满名额后核对公平调度，等待的父任务不阻塞子任务，停令仍可处理。拒绝 父任务一直占住全部可运行席位。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 30 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) BUD-04。片 drive-1。功能点名 04.4，例名反查 01.3、04.4，场景 —。

**只补验收**　原约　调度器持有名额并处理父子等待，关机后重建。建议补入 cases 和对应施工组。保留 single_slot_is_not_reserved 的优先级检查和八父等待用例，以假准入和预置任务统计各轮所占名额。理由与反例　不能从批量派发成功推断真有并发，也不能把模型的工具并发开关用作任务名额。
**验收差异**　`review_r11_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。预置父让位后子获名额，两个可用名额最多接两个已就绪子。满载可停，重启不多领名额。真实单槽等待与跨轮派工在 P15-A05、P15-A06 和联合演练验。在 parked_step_keeps_heavy_and_files 旁补 Env 停车，按 R-130 验逻辑槽归还、重资源仅在确认关闭后释放、文件占用继续有效。恢复再争，不能让冲突写抢入。取证 `crates/agent-runner/tests/runner/drive.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-F13、P15-L07、P15-R03、P15-R09。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-D11、P15-D44、P15-R05、P15-R12、P15-R13、P15-R28、P15-R34、P15-X06、P15-X30、P15-X42。
- [上游](../../tasks/p15-1-runner.json#L1334) `todo` ← P15-F09、`conflicts` ← P15-F13、`scoped` ← P15-R01、`Driver` ← P15-G04、`wait_until` ← P1-X47、`queue` ← P15-R09。直接使用者 P15-R05、P15-R34、P15-R12、P15-R41、P15-R13、P15-R42、P15-R21、P15-R22、P15-R28、P15-R29。
- 写集 owns `crates/agent-runner/src/drive/pass.rs`、`crates/agent-runner/src/drive/slots.rs`。tests `crates/agent-runner/tests/runner/drive.rs`。[change](../../tasks/p15-1-runner.json#L1341) 0 项，[write](../../tasks/p15-1-runner.json#L1342) 2 项。
- 整卡附项 [benign](../../tasks/p15-1-runner.json#L1331) 4。[挑战 9](../../tasks/_p15-challenges.json#L382)。外环[主责 / by](goal-outer.md) 0 / 21。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-runner.json#L1345) 1=28、2=1,2,3,30,25、3=4,29,6,5、4=8,9,23,24、5=13,17,18,26,14,27,15,16,7、6=10,11,12、7=19,20、8=21,22。[点名](../../tasks/p15-1-runner.json#L1208) 1 `failing_sweep_does_not_stop_the_rest`、2 `pass_starts_the_chores_and_goes_on`、3 `sweep_never_runs_work_itself`、4 `sleeps_to_the_nearest_time`、5 `idle_loop_sleeps`、6 `lost_wakeup_is_found_within_ten_minutes`、7 `ninth_task_waits_for_a_slot`、8 `single_slot_is_not_reserved`、9 `every_kind_of_slot_has_its_reason`、10 `eight_parents_waiting_for_children_do_not_lock`、11 `coming_back_does_not_queue`、12 `parked_step_keeps_heavy_and_files`、13 `short_task_is_not_stuck_behind_a_long_one`、14 `two_hundred_from_one_rule_do_not_crowd_you_out`、15 `three_hundred_from_one_project_do_not_block_another`、16 `one_project_alone_uses_every_slot`、17 `waiting_ten_minutes_moves_up`、18 `claim_waiter_is_not_overtaken_after_ten_minutes`、19 `waiting_for_a_person_is_not_time_spent`、20 `sleep_and_pause_push_the_clock`、21 `work_no_longer_wanted_is_stopped_quietly`、22 `total_stop_reaches_running_steps`、23 `full_slots_still_accept_answer_and_stop`、24 `restart_rebuilds_the_same_work`、25 `a_worker_that_keeps_vanishing_is_given_up`、26 `whenever_goes_after_the_others`、27 `the_one_you_moved_up_starts_next`、28 `one_bad_row_does_not_block_the_rest`、29 `pass_writes_when_it_finished`、30 `open_wait_todo_starts_the_wait`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test runner drive::`。绿 同命令。

### P15-R12

**开跑前的关口** · 批 1 · 无 kind · L · 18 轮 · 控复 · [原件 L1433](../../tasks/p15-1-runner.json#L1433) · P15-G04 前定边界，批 1 验

- 设计 [模块 8.5](10-modules.md#L582)，[读](../../tasks/p15-1-runner.json#L1445) `runner-5-4`、`runner-5-2`、`00-10`、`ledger-1-2`、`route-2-1`。R-34 的指纹、R-49 到 R-52、R-203、R-124、R-128、R-129、R-158（目录不在就等。换到新目录归 P15-R40）、R-151，没装过的项目下一轮先装好。
- 卡约 启动前逐关拒绝后核对资源、预算和尝试记录，条件恢复才启动。拒绝 门禁失败却遗留费用预留或文件占用。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 30 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) BUD-04、RUN-08。片 drive-1。功能点名 17.3，例名反查 17.3，场景 —。

**只补验收**　原约　switched_off_executor_keeps_the_step_queued 只覆盖派活前已经停用。R-49 先问 App::off，最终事务列出的复核项未点名执行器。建议补入 cases 和对应施工组。在准备完成、授权派发前切换执行器停用状态，核对 B-76 的派活检查，不在写事务内读取配置文件。保留停用无关执行器的对照。理由与反例　准备期间停用不能被旧探测结果盖掉，也不能随意改派。
**验收差异**　`review_r12_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。停用目标时不启动执行器，不新增 started、holds、claims，排队说明点名目标。重开后仍停，重新启用仅开一次。停用无关项则原步照常开始。取证 `crates/agent-runner/tests/runner/admit.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-B12、P15-B13、P15-B14、P15-L04、P15-L06、P15-L07、P15-L12、P15-M08、P15-P08、P15-R11、P15-R14、P15-R16、P15-R34、P15-S44。隐式等 P15-G01、P15-G02、P15-G03、P15-G04、P15-X32、P15-X33。解锁 P15-N12、P15-R20、P15-R22、P15-R24、P15-R27、P15-R31、P15-R36、P15-R40、P15-R41、P15-R45、P15-S06、P15-S39、P15-X06。
- [上游](../../tasks/p15-1-runner.json#L1573) `Driver` ← P15-R11、`plan` ← P15-B12、`pick` ← P15-M08、`hold` ← P15-L04、`take` ← P15-P08、`find` ← P15-S44。直接使用者 P15-S33、P15-R41、P15-R27、P15-R36、P15-A09、P15-A21、P15-R40。
- 写集 owns `crates/agent-runner/src/drive/admit.rs`。edits `crates/agent-runner/src/drive/pass.rs`、`crates/agent-runner/src/task/change.rs`、`crates/agent-runner/src/exec/session.rs`。tests `crates/agent-runner/tests/runner/admit.rs`、`crates/agent-runner/tests/runner/crash_drive.rs`。[change](../../tasks/p15-1-runner.json#L1580) 3 项，[write](../../tasks/p15-1-runner.json#L1584) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-runner.json#L1570) 6。[挑战 14](../../tasks/_p15-challenges.json#L383)。外环[主责 / by](goal-outer.md) 0 / 28。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-runner.json#L1586) 1=1,2,3,28、2=4,5,6,25,29、3=13,14,16,17,15、4=30、5=23,24,26、6=9,11,8,7,12、7=10、8=20,21,22、9=18,27,19。[点名](../../tasks/p15-1-runner.json#L1446) 1 `start_writes_everything_or_nothing`、2 `each_gate_that_fails_rolls_back`、3 `cap_pause_commits_without_hold`、4 `no_money_leaves_the_step_queued`、5 `no_money_takes_no_savepoint`、6 `switched_off_executor_keeps_the_step_queued`、7 `nomodel_starts_after_config_fix`、8 `config_change_does_not_touch_a_normal_run`、9 `two_projects_keep_their_own_config`、10 `missing_folder_waits_and_comes_back`、11 `a_rule_in_an_unloaded_project_still_fires`、12 `retry_after_auth_uses_the_new_config`、13 `path_names_are_resolved_before_compare`、14 `read_and_write_of_one_file_is_one_claim`、15 `two_of_three_builds_start_and_a_restart_still_counts_two`、16 `second_unknown_writer_waits_without_copies`、17 `child_writes_file_claimed_by_parent`、18 `labels_are_complete`、19 `bans_from_every_layer_add_up`、20 `key_fingerprint_kept_not_value`、21 `short_value_gets_no_fingerprint`、22 `missing_key_waits_then_starts`、23 `savepoint_before_a_writing_step`、24 `savepoint_failure_does_not_stop_step`、25 `work_is_accepted_but_not_started`、26 `cut_around_the_start_transaction`、27 `stored_bound_caps_the_new_session`、28 `queued_time_is_written_with_the_start`、29 `rest_of_the_graph_runs_while_one_step_waits`、30 `step_sent_back_after_a_late_check_takes_its_files_again`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test runner admit:: crash_drive::`。绿 同命令。

### P15-R13

**工人和读日志记账** · 批 1 · 无 kind · L · 16 轮 · 替组控复 · [原件 L1654](../../tasks/p15-1-runner.json#L1654) · 原批 1

- 设计 [模块 8.6](10-modules.md#L601)，[读](../../tasks/p15-1-runner.json#L1666) `runner-6-1`、`runner-6-3`、`ledger-2`、`ledger-8-1`、`runner-5-1`。R-53、R-54、R-61 到 R-63，R-168 的上报。
- 卡约 重连后从日志续账，提交结果前读到末尾，未确认动作不能标成完成。拒绝 先推进日志位置后记账导致断电漏费。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 20 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) LOOP-01、RUN-03、OPS-05。片 drive-1。功能点名 01.3、10.1、17.5，例名反查 01.3、10.1、17.5，场景 —。

**保留理由**　重接、补记时边上那一条算错，从 log_seq 后面第二条起读，或断电时攒着的那批只记了一半。用 `cut_around_the_report` 锁住“上报的提交前、提交后各断一次，重开，跑到没事做。另起独立组 RB-LIVE，分别在收到 leak、取消或没有退出凭据时报告，断在报告提交两侧，另给有效终止凭据 TX01 另测，断在留凭据后、销凭据提交前后。”的实际结果。与 `nothing_new_means_no_write` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 先推进日志位置后记账导致断电漏费 仍能过，重开此卡断言与实跑证据。

- 等 P15-L05、P15-L10、P15-R11、P15-R15。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-C11、P15-G05、P15-R14、P15-R26、P15-X06、P15-X27、P15-X30。
- [上游](../../tasks/p15-1-runner.json#L1753) `Store::read`、`spends` ← P15-L05、`action::close` ← P15-L10、`LogFacts` ← P15-R15、`slots` ← P15-R11、`MemStore`。直接使用者 P15-R19、P15-R20、P15-R21、P15-R26、P15-S43。
- 写集 owns `crates/agent-runner/src/drive/worker.rs`、`crates/agent-runner/src/drive/sync.rs`。tests `crates/agent-runner/tests/runner/worker.rs`。[change](../../tasks/p15-1-runner.json#L1760) 0 项，[write](../../tasks/p15-1-runner.json#L1761) 2 项。
- 整卡附项 [benign](../../tasks/p15-1-runner.json#L1750) 3。[挑战 10](../../tasks/_p15-challenges.json#L384)。外环[主责 / by](goal-outer.md) 0 / 9。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-runner.json#L1764) 1=1,2,3,13、2=4,7,5,6,18,8,9、3=16、4=10,17、5=12、6=11、7=14,15、8=19、9=20。[点名](../../tasks/p15-1-runner.json#L1667) 1 `spend_and_position_move_together`、2 `nothing_new_means_no_write`、3 `reconnect_continues_from_the_next_line`、4 `report_first_reads_the_log_to_the_end`、5 `unsettled_action_turns_the_report_into_unknown`、6 `unknown_you_said_to_leave_does_not_hold`、7 `intent_without_result_is_closed`、8 `wrote_follows_the_files_really_changed`、9 `money_goes_back_only_while_waiting`、10 `executor_only_reports`、11 `missing_ability_names_the_executor`、12 `stop_is_heard_while_the_model_is_silent`、13 `books_are_done_without_opening_the_session`、14 `stop_without_a_worker_reports_canceled`、15 `one_worker_panics_others_go_on`、16 `cut_around_the_report`、17 `doing_is_the_last_thing_it_said`、18 `unclear_change_does_not_hold_the_step`、19 `cleaning_is_timed`、20 `late_try_that_changed_files_is_told_once`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test runner worker::`。绿 同命令。

### P15-R14

**会话执行器** · 批 1 · 无 kind · L · 17 轮 · 替组控复 · [原件 L1775](../../tasks/p15-1-runner.json#L1775) · 另审，若采纳在原批骨架前定兼容面，批 1

- 设计 [模块 8.6](10-modules.md#L601)，[读](../../tasks/p15-1-runner.json#L1787) `runner-6-2`、`runner-6-1`、`ledger-7-2`、`ledger-1-2`、`runner-11`。R-55 到 R-60、R-153。session_is_idle（R-195 的函数）。开会话一律 AskMode::Suspend（ledger.md L-49）。
- 卡约 断电、批准或预算恢复后回到原会话，核对尝试号和交付次数。拒绝 将上一轮停稳结果当作本轮交付。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 30 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) LOOP-01、RUN-08。片 drive-1。功能点名 10.1，例名反查 10.1，场景 —。

**另审增量**　原约　原会话、重试号和断电恢复已有三十个用例。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。若引入严格绑定，执行前及批准后核对原会话的执行器、实际工具与授权世代，缺失时保持可解释的暂停。理由与反例　只认 session id 会让旧批准被同名新实现复用。
**验收差异**　`review_r14_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。保留 approval_round_trip、cut_at_every_step。批准前替换同名实现，恢复后旧授权零执行，原版仍在且授权有效时恰好一次。依赖变化不能冒充 deleted_session_folder_starts_a_new_try。取证 `crates/agent-runner/tests/runner/exec_session.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-B01、P15-B13、P15-L06、P15-L08、P15-R13、P15-W21。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-D11、P15-D44、P15-R12、P15-R17、P15-R18、P15-R19、P15-R20、P15-R21、P15-R22、P15-R27、P15-R30、P15-T39、P15-X06、P15-X42。
- [上游](../../tasks/p15-1-runner.json#L1915) `Runtime::open`、`evolve`、`settled`、`Session::close` ← P15-B01、`approve::take` ← P15-L08、`hold` ← P15-L04。直接使用者 P15-D26、P15-R18、P15-R22、P15-R30、P15-R27、P15-R28、P15-T39。
- 写集 owns `crates/agent-runner/src/exec/session.rs`。tests `crates/agent-runner/tests/runner/exec_session.rs`、`crates/agent-runner/tests/runner/crash_exec.rs`。[change](../../tasks/p15-1-runner.json#L1922) 0 项，[write](../../tasks/p15-1-runner.json#L1923) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-runner.json#L1912) 2。[挑战 9](../../tasks/_p15-challenges.json#L385)。外环[主责 / by](goal-outer.md) 0 / 25。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-runner.json#L1925) 1=1,2,27,5,25、2=16,6,9,8,7,12、3=13,15,14,10,11、4=17,18,28、5=19,29,20,30、6=21,22,26,4、7=3、8=24、9=23。[点名](../../tasks/p15-1-runner.json#L1788) 1 `new_attempt_uses_the_given_session_id`、2 `empty_log_is_taken_over`、3 `session_held_elsewhere_is_waited_for`、4 `waiting_inside_agent_tool_keeps_the_reservation`、5 `other_open_errors_become_a_failure`、6 `opening_line_already_answered_is_a_finished_round`、7 `crashed_session_gets_one_restart_note`、8 `paused_and_cancelled_sessions_go_on`、9 `ended_session_is_canceled`、10 `quota_wait_resumes_same_session`、11 `auth_fixed_resumes_same_session`、12 `transient_after_the_opening_line_is_retried_once`、13 `rework_line_carries_note_and_marks`、14 `erased_opening_is_sent_again_same_session`、15 `stopped_session_gets_the_line_before_resume`、16 `result_is_the_settle_after_our_line`、17 `budget_refill_is_absolute`、18 `budget_short_waits_in_the_same_session`、19 `approval_round_trip`、20 `voided_approval_ask_is_asked_again`、21 `answer_after_ten_minutes_reopens_the_session`、22 `background_process_keeps_the_session_open`、23 `cut_at_every_step`、24 `full_log_disk_waits_and_keeps_the_try`、25 `deleted_session_folder_starts_a_new_try`、26 `answered_in_the_chat_window_is_noticed`、27 `role_text_comes_before_the_first_line`、28 `runner_halt_is_not_a_failure`、29 `ask_shows_the_dry_run`、30 `answers_gone_before_the_hold_are_not_delivered`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test runner exec_session:: crash_exec::`。绿 同命令。

### P15-R15

**停稳以后怎么办** · 批 1 · 无 kind · M · 12 轮 · 替组控复 · [原件 L1937](../../tasks/p15-1-runner.json#L1937) · 原批 1

- 设计 [模块 8.6](10-modules.md#L601)，[读](../../tasks/p15-1-runner.json#L1949) `runner-7`、`runner-8`、`runner-6-4`。R-67 到 R-72。
- 卡约 对照最后修改时间和完成状态判断提醒，跨重启不重复催答。拒绝 以代码修改之前的成功测试当作当前验证。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 12 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) LOOP-07、LOOP-10。片 drive-1。功能点名 10.2，例名反查 —，场景 —。

**保留理由**　几条规则的先后，各条样例单独成立时都对。两条同时成立时答错，或提醒过了还提醒。用 `missing_submit_is_asked_twice_then_fails` 锁住“after_settle。另测 RT-D，同值文字和 submit 分开，重放上轮提交，再给本轮有效提交”的实际结果。与 `auto_check_needs_no_submit` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 以代码修改之前的成功测试当作当前验证 仍能过，重开此卡断言与实跑证据。

- 等 P15-M03、P15-M09。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-B33、P15-R13、P15-X06。
- [上游](../../tasks/p15-1-runner.json#L2004) `Status`、`FailClass`、`after_fail` ← P15-M03、`todo::open` ← P15-M09、`hook_error` ← P15-G02。直接使用者 P15-B33、P15-R13、P15-R17、P15-R18、P15-R30。
- 写集 owns `crates/agent-runner/src/drive/facts.rs`、`crates/agent-runner/src/drive/finish.rs`。tests `crates/agent-runner/tests/runner/finish.rs`。[change](../../tasks/p15-1-runner.json#L2010) 0 项，[write](../../tasks/p15-1-runner.json#L2011) 2 项。
- 整卡附项 [benign](../../tasks/p15-1-runner.json#L2001) 5。[挑战 9](../../tasks/_p15-challenges.json#L386)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-runner.json#L2014) 1=9、2=10、3=1,2,3、4=4,5,6,7,8,11、5=12。[点名](../../tasks/p15-1-runner.json#L1950) 1 `missing_submit_is_asked_twice_then_fails`、2 `auto_check_needs_no_submit`、3 `silent_finish_is_asked_once`、4 `open_todos_and_unchecked_code_are_one_message`、5 `only_a_successful_run_after_the_change_counts`、6 `docs_only_change_is_not_nudged`、7 `made_files_are_not_code`、8 `blocked_and_attention_are_not_nudged`、9 `every_other_stop_has_one_answer`、10 `failure_classes_map_one_to_one`、11 `nudges_are_remembered_by_the_log`、12 `chat_with_a_person_is_only_asked_for_an_answer`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test runner finish::`。绿 同命令。

### P15-R16

**会话里的 runner 扩展** · 批 1 · 无 kind · M · 14 轮 · 替组控复 · [原件 L2021](../../tasks/p15-1-runner.json#L2021) · 另审，若采纳在原批骨架前定兼容面，批 1

- 设计 [模块 8.6](10-modules.md#L601)，[读](../../tasks/p15-1-runner.json#L2033) `runner-6-6`、`runner-8`、`ledger-8-1`、`ledger-10`、`ledger-3`。R-117 到 R-119。
- 卡约 在最终参数批准后到实际发出间撤权或总停，核对意图和发送次数。拒绝 批准即发送，动作记录晚于外部请求。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 16 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) LOOP-02。片 drive-1。功能点名 —，例名反查 —，场景 —。

**另审增量**　原约　runner_sees_the_final_arguments 已检查最终实参，普通审批与强制的流程前置条件含义不同。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。启用先批后发约束时，调用前查宿主记录的本次审批，绑定流程版本、运行、节点、目标、正文和执行身份。已有许可或角色不得满足缺失的流程前置。理由与反例　有能力发送不代表现在已获这份内容的业务批准。
**验收差异**　`review_r16_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。相同内容和对象获批后允许一次。换收件人、改正文、撤权或换尝试后重放旧票，发送和新增外发意图均为零。先前已发的不重发。取证 `crates/agent-runner/tests/runner/ext.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-B03、P15-B06、P15-L02、P15-L04、P15-L10、P15-P05。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-D11、P15-D43、P15-D44、P15-R12、P15-R17、P15-R18、P15-R20、P15-X06、P15-X42。
- [上游](../../tasks/p15-1-runner.json#L2104) `check` ← P15-L04、`intend` ← P15-L10、`describe` ← P15-P02、`judge` ← P15-P05、`waits_for_resume` ← P15-L02、`recheck` ← P15-B06、`Verdict`、`assemble_with` ← P15-B03。直接使用者 P15-R17、P15-R18、P15-L21。
- 写集 owns `crates/agent-runner/src/tools/ext.rs`。tests `crates/agent-runner/tests/runner/ext.rs`。[change](../../tasks/p15-1-runner.json#L2113) 0 项，[write](../../tasks/p15-1-runner.json#L2114) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-runner.json#L2101) 2。[挑战 10](../../tasks/_p15-challenges.json#L387)。外环[主责 / by](goal-outer.md) 0 / 27。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-runner.json#L2116) 1=1,3、2=4,5、3=6、4=15,8,16、5=10,11,9,2、6=14、7=12、8=13。组外 7。[点名](../../tasks/p15-1-runner.json#L2034) 1 `model_is_not_called_when_money_or_stop_says_no`、2 `priced_tools_stop_when_the_money_runs_short`、3 `engine_gone_stops_before_the_next_model_call`、4 `runner_sees_the_final_arguments`、5 `intent_is_committed_before_the_tool_runs`、6 `unrecorded_action_is_not_done`、7 `read_only_calls_never_write_db` ✓、8 `done_or_unclear_action_is_not_repeated`、9 `approval_given_before_a_stop_is_asked_again`、10 `stop_after_the_gate_is_caught_before_the_tool`、11 `a_chat_you_spoke_in_after_a_stop_loses_only_three_things`、12 `submit_is_offered_to_steps_that_need_it`、13 `cut_between_intent_and_result`、14 `preview_error_stops_the_call_before_intent`、15 `background_write_is_refused_before_anyone_is_asked`、16 `approved_send_runs_after_you_walked_away`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test runner ext::`。绿 同命令。

### P15-R17

**submit 工具** · 批 1 · 无 kind · M · 18 轮 · 替组控复 · [原件 L2126](../../tasks/p15-1-runner.json#L2126) · 原批 1

- 设计 [模块 8.6](10-modules.md#L601)，[读](../../tasks/p15-1-runner.json#L2138) `runner-8`、`runner-7`、`flow-3`、`runner-6-6`。R-73 到 R-76。R-228 里收下、上报那半。
- 卡约 核验提交格式、证据存在性和验收对象，旧代次结果不能替换当前交付。拒绝 用别的任务的同名证据通过复核。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 15 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ART-02。片 drive-1。功能点名 09.2，例名反查 09.2，场景 —。

**保留理由**　四道检查的先后写反，样例每次只坏一处，看不出先报哪一条。用 `submitted_then_cut_is_not_lost` 锁住“重开，跑到没事做”的实际结果。与 `plain_step_can_report_blocked` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 用别的任务的同名证据通过复核 仍能过，重开此卡断言与实跑证据。

- 等 P15-F05、P15-L13、P15-R14、P15-R16、P15-R34、P15-V01、P15-W21。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-D26、P15-R20、P15-R26、P15-W02、P15-X06。
- [上游](../../tasks/p15-1-runner.json#L2205) `validate` ← P15-F05、`fold` ← P15-R15、`Emitter`、`get` ← P15-L13、`ext` ← P15-R16。直接使用者 P15-M34、P15-R26、P15-N03。
- 写集 owns `crates/agent-runner/src/tools/submit.rs`。tests `crates/agent-runner/tests/runner/submit.rs`。[change](../../tasks/p15-1-runner.json#L2211) 0 项，[write](../../tasks/p15-1-runner.json#L2212) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-runner.json#L2202) 4。[挑战 6](../../tasks/_p15-challenges.json#L388)。外环[主责 / by](goal-outer.md) 0 / 10。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-runner.json#L2214) 1=1,2、2=3,13、3=4,5、4=6,8、5=7,9,11,10,14、6=15。组外 12。[点名](../../tasks/p15-1-runner.json#L2139) 1 `bad_output_lists_every_path`、2 `blocked_needs_its_details`、3 `evidence_has_to_exist`、4 `review_must_name_the_same_subject`、5 `too_many_risks_are_sent_back`、6 `second_result_needs_replace`、7 `five_statuses_become_five_outcomes`、8 `result_before_a_rework_does_not_count`、9 `risks_and_next_travel_with_the_result`、10 `result_for_an_old_generation_is_only_logged`、11 `plain_step_can_report_blocked`、12 `plain_step_without_submit_is_done` ✓、13 `step_without_checks_needs_no_evidence`、14 `no_change_without_output_is_accepted`、15 `submitted_then_cut_is_not_lost`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test runner submit::`。绿 同命令。

### P15-R18

**直接跑工具** · 批 1 · 无 kind · M · 23 轮 · 替组控复 · [原件 L2223](../../tasks/p15-1-runner.json#L2223) · 另审，若采纳在原批骨架前定兼容面，批 1

- 设计 [模块 8.6](10-modules.md#L601)，[读](../../tasks/p15-1-runner.json#L2235) `runner-9`、`runner-6-1`、`runner-11`、`00-5`。R-77 到 R-80、R-140。
- 卡约 工具步骤不调用模型，仍过审批和动作账本，重启后按回执恢复。拒绝 把工具直跑当成豁免审批的路径。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 20 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) LOOP-02。片 drive-1。功能点名 10.2，例名反查 10.2，场景 —。

**另审增量**　原约　tool 步骤用 direct，原合同已要求经过闸门。单步流程也可没有模型。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。直接工具的实际目标、来源和作用域同样受宿主的严格范围约束，沿用 P15-R16 的动作判定。若环境无法限制通用命令的外发，不在受限步骤中提供该能力。保留 checked_action_finishes_the_tool_step 的未确认结束结果。若受控流程要求付款实收，另按图专题核 unconfirmed_done_does_not_ship。理由与反例　只检查模型输出会遗漏由固定图直接运行的写工具。
**验收差异**　`review_r18_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。可用的只读工具零模型完成。用计划夹具验未到审批节点的直接发送零外发，P15-B30 以钩子与假目标验证转发，账与真执行器接缝按 P15-X41 的场景另审独立增强。合规批准后有一笔正常回执，重开仍一笔。取证 `crates/agent-runner/tests/runner/exec_direct.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-B12、P15-B15、P15-B36、P15-L11、P15-R14、P15-R16、P15-R37。隐式等 P15-G01、P15-G02、P15-G03、P15-G04、P15-X32。解锁 P15-B47、P15-C40、P15-D13、P15-D26、P15-L24、P15-R44、P15-W11、P15-X06、P15-X21、P15-X27。
- [上游](../../tasks/p15-1-runner.json#L2322) `start` ← P15-R14、`last_tool` ← P15-R15、`find` ← P15-L10、`Extra` ← P15-R37、`put` ← P15-G04、`before_tool` ← P15-R16、`pass` ← P15-L11。直接使用者 P15-D26、P15-B47、P15-L24、P15-W11、P15-C40、P15-L20。
- 写集 owns `crates/agent-runner/src/exec/direct.rs`。edits `crates/agent-runner/src/extra.rs`。tests `crates/agent-runner/tests/runner/exec_direct.rs`。[change](../../tasks/p15-1-runner.json#L2330) 1 项，[write](../../tasks/p15-1-runner.json#L2332) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-runner.json#L2319) 1。[挑战 5](../../tasks/_p15-challenges.json#L389)。外环[主责 / by](goal-outer.md) 0 / 19。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-runner.json#L2334) 1=12、2=2,10,13、3=3,5,4,1,16、4=6,7,9,14、5=17,20、6=18,19,8、7=15,11。[点名](../../tasks/p15-1-runner.json#L2236) 1 `tool_step_costs_nothing`、2 `session_has_only_that_tool`、3 `output_is_shaped_by_what_the_tool_returned`、4 `a_page_is_handed_on_without_the_hour`、5 `structured_result_is_the_output`、6 `tool_results_become_outcomes`、7 `same_send_after_a_rework_is_done`、8 `same_send_without_the_old_log_gives_the_receipt`、9 `cut_after_already_done_is_still_done`、10 `needs_approval_still_stops`、11 `secret_in_a_file_is_masked_in_a_tool_step`、12 `bad_first_message_is_invalid`、13 `cargo_test_runs_without_asking`、14 `cut_while_the_tool_runs`、15 `ext_step_opens_no_session`、16 `answered_question_sends_the_same_call_again`、17 `checked_action_finishes_the_tool_step`、18 `lost_result_that_later_steps_need_is_shown_to_you`、19 `left_alone_action_with_a_needed_result_is_shown_too`、20 `cut_after_the_again_line_sends_once`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test runner exec_direct::`。绿 同命令。

### P15-R19

**看门狗。没活干就退** · 批 1 · 无 kind · M · 21 轮 · 控复 · [原件 L2344](../../tasks/p15-1-runner.json#L2344) · 原批 1

- 设计 [模块 8.5](10-modules.md#L582)，[读](../../tasks/p15-1-runner.json#L2356) `runner-10`、`runner-13`、`runner-5-2`、`runner-6-2`。R-81 到 R-84、R-100、R-121。ledger.md L-157 里看没看着那半。
- 卡约 模拟静默、活跃和待提醒任务，核对救援次数与自动退出条件。拒绝 仍有定时待办就因没有运行工人而退出。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 14 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) RUN-07、RUN-01。片 drive-1。功能点名 01.5，例名反查 —，场景 —。

**保留理由**　时限写死成 30 分钟，“满”写成“超过”，或工具的时限比 stall_minutes 早时还等满半小时。用 `cut_after_the_first_nudge` 锁住“重开。假模型再 Hang 30 分钟”的实际结果。与 `silent_command_with_timeout_is_left_alone` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 仍有定时待办就因没有运行工人而退出 仍能过，重开此卡断言与实跑证据。

- 等 P15-L06、P15-L09、P15-R05、P15-R07、P15-R14、P15-R21。隐式等 P15-G01、P15-G02、P15-G03、P15-G04、P15-X32。解锁 P15-B51、P15-R42、P15-R43、P15-X06。
- [上游](../../tasks/p15-1-runner.json#L2419) `tokio`、`worker` ← P15-R13、`clock` ← P15-L09、`drain` ← P15-R21、`watched` ← P15-R07、`alone` ← P15-L06、`give_up` ← P15-G02。直接使用者 P15-R42、P15-C49、P15-R43。
- 写集 owns `crates/agent-runner/src/drive/watchdog.rs`、`crates/agent-runner/src/drive/idle.rs`。edits `crates/agent-runner/src/drive/worker.rs`。tests `crates/agent-runner/tests/runner/watchdog.rs`、`crates/agent-runner/tests/runner/idle.rs`。[change](../../tasks/p15-1-runner.json#L2427) 1 项，[write](../../tasks/p15-1-runner.json#L2429) 2 项。
- 整卡附项 [benign](../../tasks/p15-1-runner.json#L2416) 6。[挑战 5](../../tasks/_p15-challenges.json#L390)。外环[主责 / by](goal-outer.md) 0 / 7。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-runner.json#L2432) 1=1,2,3,12、2=4,14、3=9,10,11、4=5,6,13,7,8。[点名](../../tasks/p15-1-runner.json#L2357) 1 `stuck_once_is_nudged_twice_is_reported`、2 `silent_command_with_timeout_is_left_alone`、3 `slow_but_alive_work_is_never_stuck` ✓、4 `tool_that_ignores_stop_does_not_hold_the_worker`、5 `idle_exit_needs_every_condition`、6 `an_ask_without_a_clock_lets_it_exit`、7 `started_by_hand_never_exits` ✓、8 `a_running_chore_is_finished_before_it_leaves`、9 `viewer_gone_a_minute_gets_default_limits`、10 `closing_the_window_does_not_cap_your_chat`、11 `leaving_a_chat_is_noted_and_undone_when_you_return`、12 `cut_after_the_first_nudge`、13 `an_ask_with_a_clock_keeps_it_up`、14 `dropped_handle_is_given_to_the_reaper`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test runner watchdog:: idle::`。绿 同命令。

### P15-R20

**重启恢复** · 批 1 · 无 kind · L · 19 轮 · 控复 · [原件 L2439](../../tasks/p15-1-runner.json#L2439) · 另审，若采纳在原批骨架前定兼容面，批 1

- 设计 [模块 8.7](10-modules.md#L617)，[读](../../tasks/p15-1-runner.json#L2451) `runner-11`、`runner-6-2`、`runner-5-2`、`00-16`、`runner-12-2`。R-85（第 ② 步归 P15-R42）、R-86 到 R-89、R-155、R-169（开头那条命令归 P15-R10。待办上的按钮在这张卡）、R-206 里常驻的小任务、断点表、随机断电模拟。
- 卡约 逐个恢复断电前状态，核对不重复外发、已交付结果复用和异常循环隔离。拒绝 重启时清除用户主动暂停的标志。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 28 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) RUN-05。片 drive-1。功能点名 01.1，例名反查 01.1，场景 —。

**另审增量**　原约　重启依事件与日志恢复，your_pause_stays_paused 和 cut_while_an_outside_action_runs 有各自用例。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。恢复时取创建时上限和当前硬性限制的交集，再决定能否派发。先核对既有外部意图，旧版本或绑定缺失要解释并等待，禁止自动降为开放模式。理由与反例　运行期间改配置或换二进制不能把停掉的能力重新打开，也不能抛弃旧账。
**验收差异**　`review_r20_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。创建受限任务后放宽默认值并重启，越界步骤仍不开。撤掉原执行器后不换默认，不明外发仍能查询，发送次数不增加。原实现可用且权限有效才续原运行。取证 `crates/agent-runner/tests/runner/crash_boot.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-A18、P15-L06、P15-L09、P15-L11、P15-L13、P15-R10、P15-R12、P15-R14、P15-R16、P15-R17、P15-R21、P15-R34、P15-V01、P15-W21。隐式等 P15-G01、P15-G02、P15-G03、P15-G04、P15-X32、P15-X33、P15-X34。解锁 P15-D11、P15-D13、P15-D43、P15-D44、P15-G05、P15-R42、P15-R44、P15-S06、P15-S33、P15-X06、P15-X13、P15-X17、P15-X21、P15-X27、P15-X30、P15-X42。
- [上游](../../tasks/p15-1-runner.json#L2572) `open` ← P15-R05、`report` ← P15-R13、`reconcile` ← P15-L06、`watch` ← P15-L11、`catch_up` ← P15-L12、`sweep` ← P15-E08。直接使用者 P15-R44。
- 写集 owns `crates/agent-runner/src/drive/boot.rs`。edits `crates/agent-runner/src/drive/pass.rs`、`crates/agent-runner/src/parts.rs`。tests `crates/agent-runner/tests/runner/crash_boot.rs`。[change](../../tasks/p15-1-runner.json#L2579) 2 项，[write](../../tasks/p15-1-runner.json#L2582) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-runner.json#L2568) 5、[evidence](../../tasks/p15-1-runner.json#L2569) 1。[挑战 7](../../tasks/_p15-challenges.json#L391)。外环[主责 / by](goal-outer.md) 0 / 63。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-runner.json#L2584) 1=17,18、2=4,9,19、3=21、4=22,23、5=15、6=11,28,26、7=12,14,27,13、8=1,2,3,5,6,7,8,10,16,24,25、9=20。[点名](../../tasks/p15-1-runner.json#L2452) 1 `start_committed_but_no_session` ✓、2 `session_open_but_nothing_said` ✓、3 `cut_while_the_model_or_a_local_tool_runs` ✓、4 `cut_while_an_outside_action_runs`、5 `approval_survives` ✓、6 `delivered_yes_is_settled_before_permissions_are_rechecked`、7 `finished_but_not_reported` ✓、8 `rework_line_lost_or_sent` ✓、9 `cancelled_while_an_outside_action_runs`、10 `ended_but_notice_not_sent` ✓、11 `three_bad_starts_pause_old_tasks`、12 `resume_after_a_crash_loop_names_the_culprit`、13 `every_button_after_a_crash_loop_does_something`、14 `busy_newcomer_does_not_get_the_blame`、15 `clean_restarts_never_pause_tasks`、16 `your_pause_stays_paused` ✓、17 `leftovers_are_put_right_in_order`、18 `a_broken_boot_row_does_not_hold_the_door`、19 `here_starts_only_the_always_rows`、20 `random_power_cuts_converge`、21 `one_bad_attempt_does_not_stop_the_boot`、22 `hung_container_engine_does_not_block_ready`、23 `ssh_agent_is_started_at_boot`、24 `moved_home_opens_and_continues` ✓、25 `run_here_and_resident_give_the_same_record` ✓、26 `cut_while_pausing_after_a_crash_loop`、27 `cut_while_trying_one_by_one`、28 `crash_loop_with_only_a_check_running`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test runner crash_boot::`。绿 同命令。

### P15-R21

**停机** · 批 1 · 无 kind · S · 18 轮 · 控复 · [原件 L2690](../../tasks/p15-1-runner.json#L2690) · 原批 1

- 设计 [模块 8.7](10-modules.md#L617)，[读](../../tasks/p15-1-runner.json#L2702) `runner-12-1`、`runner-11`、`runner-3-2`、`runner-17`。R-90 到 R-92、R-116。
- 卡约 携在途回答关机后在时限内退出，重开核对已付费回答和任务状态。拒绝 先断开模型再保存回答导致重启重新付费。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 8 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) RUN-10。片 drive-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　三段时限不管有没有人在等都等满，或者一个慢的把每一段都重数一遍，45 秒的样例看不出来。用 `cut_in_the_middle_of_shutdown` 锁住“重开”的实际结果。与 `tasks_look_the_same_after_restart` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 先断开模型再保存回答导致重启重新付费 仍能过，重开此卡断言与实跑证据。

- 等 P15-R05、P15-R08、P15-R14。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-R19、P15-R20、P15-R24、P15-R43、P15-S09、P15-X06、P15-X30。
- [上游](../../tasks/p15-1-runner.json#L2742) `run` ← P15-R05、`order` ← P15-R11、`report` ← P15-R13、`wait_stopped`、`rusqlite`、`create` ← P15-R08。直接使用者 P15-S09、P15-R19、P15-R43。
- 写集 owns `crates/agent-runner/src/drive/drain.rs`。edits `crates/agent-runner/src/dispatch.rs`。tests `crates/agent-runner/tests/runner/drain.rs`。[change](../../tasks/p15-1-runner.json#L2749) 1 项，[write](../../tasks/p15-1-runner.json#L2751) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-runner.json#L2739) 1。[挑战 3](../../tasks/_p15-challenges.json#L392)。外环[主责 / by](goal-outer.md) 0 / 4。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-runner.json#L2753) 1=1,6、2=4、3=2,3、4=5、5=7,8。[点名](../../tasks/p15-1-runner.json#L2703) 1 `stop_waits_for_the_answer_in_flight`、2 `stubborn_tool_cannot_hold_the_exit`、3 `a_chore_is_given_ten_seconds_then_dropped`、4 `command_during_shutdown_is_told_to_retry`、5 `immediate_stop_skips_the_wait`、6 `tasks_look_the_same_after_restart`、7 `cut_in_the_middle_of_shutdown`、8 `nothing_leaves_the_machine` ✓。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test runner drain::`。绿 同命令。

### P15-R22

**会话命令、分支、看实时内容** · 批 1 · 无 kind · L · 19 轮 · 控复 · [原件 L2761](../../tasks/p15-1-runner.json#L2761) · 原批 1

- 设计 [模块 8.8](10-modules.md#L632)，[读](../../tasks/p15-1-runner.json#L2773) `runner-14`、`runner-13`、`runner-6-2`、`act-8-3`。R-101、R-102、R-104（mode、files 除外）、R-105、R-120、R-142、R-148、R-195 里 24 小时那半（聊天和停在批准上的步骤）、session undo。ledger.md L-157 里 budget::heard。
- 卡约 中途分支后比较原日志与分支权限，删除临时会话须终止所属助手。拒绝 把来自另一会话的消息登记为用户亲自授权。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 30 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) API-03。片 drive-1。功能点名 12.3，例名反查 12.3，场景 —。

**保留理由**　分支点只对样例那几个 upto 找得对，并排的工具只回来一半也停、没答完的一轮算答完、upto 正好在线上差一条。用 `cut_while_closing_a_quiet_chat` 锁住“分别断在，命令停了、日志还没写。日志写了、还没 tell。tell 提交了、还没 close。重开，跑到停稳”的实际结果。与 `reopened_chat_only_connects_if_it_used_background_work` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 把来自另一会话的消息登记为用户亲自授权 仍能过，重开此卡断言与实跑证据。

- 等 P15-A18、P15-B13、P15-L06、P15-P09、P15-R06、P15-R12、P15-R14。隐式等 P15-G01、P15-G02、P15-G03、P15-G04、P15-X32。解锁 P15-B19、P15-B57、P15-N09、P15-P15、P15-R31、P15-R38、P15-S02、P15-X06。
- [上游](../../tasks/p15-1-runner.json#L2900) `evolve`、`subscribe`、`order` ← P15-R11、`start` ← P15-R14、`drain` ← P15-A18、`restore` ← P15-P09。直接使用者 P15-B19、P15-S02、P15-R38、P15-P13、P15-P15、P15-B28、P15-B57、P15-M35、P15-M36、P15-C15、P15-C36、P15-S15、P15-S46、P15-N09、P15-N25、P15-N17。
- 写集 owns `crates/agent-runner/src/task/session.rs`、`crates/agent-runner/src/task/fork.rs`。edits `crates/agent-runner/src/exec/session.rs`。tests `crates/agent-runner/tests/runner/session_cmd.rs`。[change](../../tasks/p15-1-runner.json#L2907) 1 项，[write](../../tasks/p15-1-runner.json#L2909) 2 项。
- 整卡附项 [benign](../../tasks/p15-1-runner.json#L2897) 5。[挑战 5](../../tasks/_p15-challenges.json#L393)。外环[主责 / by](goal-outer.md) 0 / 12。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-runner.json#L2912) 1=8、2=9,10,11,12,7,6、3=3,4,5、4=1,2、5=21,29、6=28,25,26,27,30、7=13,14,15,16,17,19,22、8=18,20、9=23,24。[点名](../../tasks/p15-1-runner.json#L2774) 1 `message_to_a_chat_arrives_once`、2 `reopened_chat_only_connects_if_it_used_background_work`、3 `same_send_twice_is_one_message`、4 `session_send_is_not_the_user`、5 `send_to_a_finished_step_says_retry`、6 `fork_leaves_the_original_byte_for_byte`、7 `fork_before_first_answer_is_conflict`、8 `branch_works_without_a_database`、9 `read_only_fork_can_only_read`、10 `fork_goes_on_working`、11 `fork_from_the_middle_of_a_turn`、12 `fork_from_the_middle_waits_for_you`、13 `chat_run_takes_no_slot_and_sleeps`、14 `chat_with_a_running_command_stays_open`、15 `browser_in_your_hands_keeps_it_open`、16 `closes_after_a_day_and_says_what_stopped`、17 `cut_while_closing_a_quiet_chat`、18 `step_waiting_a_day_with_a_running_command_is_closed`、19 `your_chat_is_level_zero_a_guest_is_not`、20 `stopping_everything_stops_what_a_chat_started`、21 `aside_reopens_what_was_open`、22 `config_change_does_not_lock_an_open_chat`、23 `open_session_is_followed_live`、24 `session_open_elsewhere_is_read_from_disk`、25 `session_can_undo_its_own_step`、26 `undoing_another_session_needs_your_click`、27 `session_in_use_cannot_be_deleted`、28 `compact_and_cancel_reach_the_session`、29 `cut_while_the_log_is_being_changed`、30 `deleting_a_chat_ends_its_helpers`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test runner session_cmd::`。绿 同命令。

### P15-R23

**客户端，找到 Gateway，两种走法** · 批 1 · 无 kind · M · 14 轮 · 选控 · [原件 L2924](../../tasks/p15-1-runner.json#L2924) · 原批 1

- 设计 [模块 8.3](10-modules.md#L546)，[读](../../tasks/p15-1-runner.json#L2936) `runner-3-4`、`runner-3-2`、`gateway-1-1`、`gateway-2-2`。R-126、R-127，R-148 的客户端那一半。
- 卡约 客户端跨重启续订且身份验证失败时不发送令牌。拒绝 仅凭服务地址匹配就发送凭证。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 10 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) API-01。片 db-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　以为一次读到的就是整条，一条事件分两截到、中文断在半个字、断在 id: 和 data: 之间，就丢一条或重一条。用 `same_id_after_drop_returns_first_reply` 锁住“call(task submit)”的实际结果。与 `no_server_is_none_not_error` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 仅凭服务地址匹配就发送凭证 仍能过，重开此卡断言与实跑证据。

- 等 P15-R06。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-A14、P15-C13、P15-R25、P15-S03、P15-S28、P15-X06。
- [上游](../../tasks/p15-1-runner.json#L2984) `reqwest`、`sha2`、`tokio`、`测试里的假服务用它，端口写 0 由系统给`、`Control` ← P15-R06。直接使用者 P15-X01、P15-S03、P15-S06、P15-L15、P15-L16、P15-L17、P15-L23、P15-R24、P15-R25、P15-A14、P15-C13、P15-C44、P15-X15、P15-S28、P15-C46、P15-C14、P15-X18。
- 写集 owns `crates/agent-client/src/remote.rs`。tests `crates/agent-client/tests/runner/remote.rs`。[change](../../tasks/p15-1-runner.json#L2990) 0 项，[write](../../tasks/p15-1-runner.json#L2991) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-runner.json#L2981) 2。[挑战 5](../../tasks/_p15-challenges.json#L394)。外环[主责 / by](goal-outer.md) 0 / 4。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-runner.json#L2993) 1=3,2、2=5,4,6、3=7、4=1,8、5=9、6=10。[点名](../../tasks/p15-1-runner.json#L2937) 1 `discover_call_watch`、2 `fake_server_never_gets_token`、3 `no_server_is_none_not_error`、4 `same_id_after_drop_returns_first_reply`、5 `gives_up_after_three_resends`、6 `slow_command_is_not_cut_off`、7 `other_protocol_is_incompatible`、8 `server_restart_watch_continues`、9 `session_feed_reconnects_after_last_entry`、10 `stdio_speaks_lines_and_ends_with_the_child`。
- linux、macos、windows。红 `cargo nextest run -p agent-client --test runner remote::`。绿 同命令。

### P15-R24

**openagent task 命令** · 批 1 · 无 kind · M · 22 轮 · 选控 · [原件 L3001](../../tasks/p15-1-runner.json#L3001) · 另审，若采纳在原批骨架前定兼容面，批 1

- 设计 [模块 8.3](10-modules.md#L546)，[读](../../tasks/p15-1-runner.json#L3013) `runner-16`、`runner-1`、`runner-4`、`runner-3-2`。R-110 到 R-112，R-190 的打印、R-191，R-5 里命令行那一半。task show 印 headline、Also done、每步的模型和理由（route.md M-130）、在等什么（auto.md W-55），没有的不印。
- 卡约 从终端提交到结果输出核对事件、退出码、原请求重发及唯一任务编号。拒绝 中止观察同时取消后台任务。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 17 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) RUN-09。片 chat-1。功能点名 —，例名反查 —，场景 —。

**另审增量**　原约　命令可拉起或连接服务，重发去重，可改图。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。如选择严格本地或锁图，调用前将受信限制传给服务选择和提交，普通模式仍按原命令。理由与反例　同一项目直接在终端执行也应受同样上限，不可借已有服务绕过。
**验收差异**　`review_r24_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。常规 killed_and_resent_is_one_task 仍过。严格本地遇需服务命令应给原因且连接零。锁图任务越界补丁图版本不变，合法手工取消仍能送达。取证 `crates/agent-cli/tests/runner/task_cmd.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-R05、P15-R09、P15-R12、P15-R21、P15-R37、P15-S02、P15-S03。隐式等 P15-G01、P15-G02、P15-G03、P15-G04、P15-X01、P15-X02、P15-X03、P15-X04、P15-X05、P15-X26、P15-X31、P15-X32、P15-X33、P15-X34。解锁 P15-B37、P15-D11、P15-D13、P15-D21、P15-D32、P15-D43、P15-D44、P15-G05、P15-M27、P15-R39、P15-R45、P15-R48、P15-S35、P15-W02、P15-W04、P15-X06、P15-X09、P15-X13、P15-X17、P15-X21、P15-X27、P15-X30、P15-X42。
- [上游](../../tasks/p15-1-runner.json#L3089) `Exit`、`cost_micros`、`StopSignals`、`connect` ← P15-S03、`lock` ← P15-R05、`watch` ← P15-R23、`events` ← P15-S02。直接使用者 P15-X26、P15-M27、P15-R39、P15-V15。
- 写集 owns `crates/agent-cli/src/cmd/task.rs`。tests `crates/agent-cli/tests/runner/task_cmd.rs`。[change](../../tasks/p15-1-runner.json#L3097) 0 项，[write](../../tasks/p15-1-runner.json#L3098) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-runner.json#L3086) 2、[evidence](../../tasks/p15-1-runner.json#L3087) 2。[挑战 3](../../tasks/_p15-challenges.json#L395)。外环[主责 / by](goal-outer.md) 0 / 275。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-runner.json#L3100) 1=17,3、2=6、3=1,2、4=4,5,8、5=9,12,13,10,11、6=14,15,16,7。[点名](../../tasks/p15-1-runner.json#L3014) 1 `every_state_has_its_exit_code`、2 `several_reasons_pick_the_first`、3 `bad_arguments_make_no_task`、4 `nothing_reachable_is_six`、5 `starting_server_is_waited_for`、6 `run_streams_then_prints_the_result`、7 `ctrl_c_only_stops_watching`、8 `killed_and_resent_is_one_task`、9 `subcommands_reach_the_task`、10 `patch_from_a_file_reaches_the_task`、11 `bad_patch_file_changes_nothing`、12 `show_prints_only_what_is_filled`、13 `stopped_task_prints_the_next_command`、14 `folder_held_by_something_else_is_seven`、15 `here_goes_through_the_server_when_held`、16 `here_leaves_its_name_while_it_runs`、17 `run_flags_land_in_the_submitted_task`。
- linux、macos、windows。红 `cargo nextest run -p agent-cli --test runner task_cmd::`。绿 同命令。

### P15-R34

**验收和停下来问你** · 批 1 · 无 kind · M · 17 轮 · 替组控复 · [原件 L1356](../../tasks/p15-1-runner.json#L1356) · P15-G04 前定边界，批 1 验

- 设计 [模块 8.6](10-modules.md#L601)，[读](../../tasks/p15-1-runner.json#L1368) `runner-5-1`、`runner-5-4`、`ledger-7-1`、`verify-1-1`、`verify-1-3`。R-125。5.1 表里 Check、Ask 两行，L-109 里第 1 批造得出来的每行一例。
- 卡约 复核失败只重验指定结果，确认前不结束任务，故障恢复后待办唯一。拒绝 检查器失联时默认通过并发布结果。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 10 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) RUN-04。片 drive-1。功能点名 —，例名反查 —，场景 —。

**另审增量**　原约　planner_gives_up_then_asks_once 验证失败后找规划方，现有强停单独处理。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。严格运行在调用规划方前识别禁止改图，复用 P15-F09 的耗尽结果，走已有待办或失败处置。保留验收复查与强停的原优先级。若受限，不发规划请求也要回答图。批 1 P15-R34 只验 NewWay 按原规则转待办，news 由 2B P15-R33 验按序号回空答，不能吞 Ask。理由与反例　只在写补丁时拒绝仍会泄露不必要材料并消耗模型预算。
**验收差异**　`review_r34_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。普通失败按原例问一次，受限失败时规划请求与费用均零。强停不发放行、替代或默认通过，重开后原待办仍唯一。取证 `crates/agent-runner/tests/runner/drive_judge.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-L07、P15-R11、P15-V01。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-B47、P15-R12、P15-R17、P15-R20、P15-X06。
- [上游](../../tasks/p15-1-runner.json#L1415) `check` ← P15-V01、`ask` ← P15-L07、`Driver` ← P15-R11、`judge` ← P15-F10、`replan` ← P15-G04。直接使用者 P15-B47。
- 写集 owns `crates/agent-runner/src/drive/judge.rs`。tests `crates/agent-runner/tests/runner/drive_judge.rs`。[change](../../tasks/p15-1-runner.json#L1421) 0 项，[write](../../tasks/p15-1-runner.json#L1422) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-runner.json#L1412) 2。[挑战 6](../../tasks/_p15-challenges.json#L405)。外环[主责 / by](goal-outer.md) 0 / 5。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-runner.json#L1424) 1=1、2=3,4、3=2,5、4=6,7、5=9、6=8、7=10。[点名](../../tasks/p15-1-runner.json#L1369) 1 `verdict_goes_to_the_step_with_its_savepoint`、2 `dead_checker_asks_user`、3 `later_check_is_not_judged`、4 `later_time_not_counted_in_two_hours`、5 `slow_check_with_timeout_is_awaited`、6 `answered_ask_releases_step`、7 `again_checks_without_running_the_step`、8 `planner_gives_up_then_asks_once`、9 `same_lack_from_two_steps_is_one_ask`、10 `cut_around_the_verdict`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test runner drive_judge::`。绿 同命令。

### P15-R37

**登记口** · 批 1 · 无 kind · M · 18 轮 · 扩选替删控 · [原件 L521](../../tasks/p15-1-runner.json#L521) · P15-G02 前定边界，批 1 验

- 设计 [模块 8.2](10-modules.md#L529)，[读](../../tasks/p15-1-runner.json#L533) `runner-1`、`00-8-2`、`00-10-1`、`runner-6-1`。R-149，Extra、builtin、Doors，core 自己造 Apps、并上自带的、查重名。
- 卡约 注册扩展后热换配置仍能调用，重名须报告双方并拒绝启动。拒绝 用最后注册者覆盖内建执行器。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 7 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) RUN-01。片 drive-1。功能点名 —，例名反查 —，场景 —。

**后批承接**　原约　Extra 是加法登记，builtin_and_ours_share_one_table 与 same_name_twice_stops_the_start 要求同名失败。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。先以不同名字登记执行器并用 who.executor 选择。需裁掉随程序编译的可选实现时再评审宿主构造入口，不改变默认重名拒绝，也不向扩展开放收尾事务表。理由与反例　现有登记已够选择，真正移除编译依赖是另一项工作。
**验收差异**　`review_r37_handoff`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。保留默认同名拒绝和配置热换原例。未来裁剪版只登记允许实现，指定缺失实现应明确不可用，旧任务不擅自换人，取消、核账仍可执行。取证 `crates/agent-runner/tests/runner/extra.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-B13、P15-R05、P15-R46、P15-V01。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-B19、P15-K02、P15-R18、P15-R24、P15-X06、P15-X27。
- [上游](../../tasks/p15-1-runner.json#L568) `Table`、`Source`、`Apps` ← P15-B13、`core` ← P15-R05、`库开好以前先给一个空格子，开好再填，扩展拿的是同一个`。直接使用者 P15-B19、P15-X27、P15-R18、P15-K02、P15-W16、P15-X29、P15-C34。
- 写集 owns `crates/agent-runner/src/extra.rs`。edits `crates/agent-runner/src/runner.rs`。tests `crates/agent-runner/tests/runner/extra.rs`。[change](../../tasks/p15-1-runner.json#L574) 2 项，[write](../../tasks/p15-1-runner.json#L577) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-runner.json#L565) 1。[挑战 3](../../tasks/_p15-challenges.json#L408)。外环[主责 / by](goal-outer.md) 0 / 9。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-runner.json#L579) 1=1、2=2,3、3=5,4、4=6,7。[点名](../../tasks/p15-1-runner.json#L534) 1 `builtin_and_ours_share_one_table`、2 `same_name_twice_stops_the_start`、3 `same_name_is_refused`、4 `runner_parts_need_no_app`、5 `asked_before_open_says_starting`、6 `extra_survives_config_change`、7 `nothing_extra_changes_nothing` ✓。
- —。红 `cargo nextest run -p agent-runner --features testkit --test runner extra::`。绿 同命令。

### P15-R38

**会话开任务，谁开的、权限比一比** · 批 1 · 无 kind · M · 26 轮 · 组定控复 · [原件 L1100](../../tasks/p15-1-runner.json#L1100) · P15-G04 前定边界，批 1 验

- 设计 [模块 8.4](10-modules.md#L566)，[读](../../tasks/p15-1-runner.json#L1112) `runner-4`、`runner-3-1`、`00-7`、`team-4`。R-150，Origin::of，task submit、estimate、session new 比权限。flow run 归 R33，trigger add 归 P15-W13。R-213。
- 卡约 子任务继承会话边界，增权需审批且单次批准不共享不可见文件。拒绝 批准一个动作就放开该会话所有材料。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 14 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) RUN-04、API-01。片 drive-1。功能点名 —，例名反查 —，场景 —。

**另审增量**　原约　Origin::of 和 more 区分提交人、会话及审批，流程那一半由 2B 的 P15-R33 接入。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。把宿主不可放宽的限制和一次可批准的扩权分开。为 session new、任务、估价及后续触发复用同一可信来源，拒绝客户端伪造。理由与反例　只检查角色或流程的普通权限会被已批准模板或代办身份穿透。
**验收差异**　`review_r38_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。旧的可批准增权仍只问一次。宿主禁派时会话提交普通单节点任务或改写 origin均无新运行、账户及可点击绕行的待办。重发老请求不暴露无权查看的编号。取证 `crates/agent-runner/tests/runner/task_origin.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-L13、P15-R10、P15-R22。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-A04、P15-C41、P15-R33、P15-S38、P15-X06。
- [上游](../../tasks/p15-1-runner.json#L1175) `more` ← P15-R10、`carry_out` ← P15-L08、`session` ← P15-R22、`dispatch` ← P15-R06、`labels` ← P15-G02、`put` ← P15-L13。直接使用者 P15-A04、P15-A22、P15-C41、P15-S38。
- 写集 owns `crates/agent-runner/src/task/origin.rs`。edits `crates/agent-runner/src/dispatch.rs`、`crates/agent-runner/src/task/create.rs`、`crates/agent-runner/src/task/session.rs`。tests `crates/agent-runner/tests/runner/task_origin.rs`。[change](../../tasks/p15-1-runner.json#L1182) 3 项，[write](../../tasks/p15-1-runner.json#L1186) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-runner.json#L1172) 2。[挑战 7](../../tasks/_p15-challenges.json#L409)。外环[主责 / by](goal-outer.md) 0 / 3。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-runner.json#L1188) 1=2,5,3、2=4,1,7、3=6,12,10、4=8,9,11、5=13,14。[点名](../../tasks/p15-1-runner.json#L1113) 1 `submit_with_more_rights_becomes_a_todo`、2 `session_submit_is_bound_to_itself`、3 `a_ban_said_in_chat_goes_with_the_work`、4 `submit_within_rights_needs_no_ask` ✓、5 `origin_cannot_be_written_in_the_command` ✓、6 `your_click_frees_rights_only`、7 `estimate_says_what_needs_your_ok`、8 `session_new_follows_the_same_rule`、9 `note_from_a_session_is_not_the_user`、10 `cut_between_the_click_and_the_run`、11 `note_reaches_the_running_step` ✓、12 `your_click_does_not_share_a_file_it_cannot_see`、13 `session_commands_touch_only_what_the_chat_sees`、14 `everyday_files_and_your_own_commands_never_ask`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test runner task_origin::`。绿 同命令。

### P15-R41

**磁盘、内存紧的时候少跑** · 批 1 · 无 kind · S · 26 轮 · 控复 · [原件 L1598](../../tasks/p15-1-runner.json#L1598) · 原批 1

- 设计 [模块 8.5](10-modules.md#L582)，[读](../../tasks/p15-1-runner.json#L1610) `runner-5-2`、`runner-5-4`、`00-16`。R-45，剩多少磁盘、多少可用内存，关口在开新尝试以前问一句。三个系统各怎么读。
- 卡约 磁盘或内存紧张时限制新派发，观察在途任务继续并在资源恢复后补发。拒绝 低内存直接终止正在执行的任务。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 5 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) BUD-04。片 drive-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　解析只认存好的那三段文字，换个页大小、行序、多几行或读不出数，就算错或者崩。用 `running_steps_survive_disk_full` 锁住“假模型继续回话。放开以后时钟走 60 秒”的实际结果。与 `unknown_memory_means_enough` 联合复核，按各自 then 判。合法输入保护不代替拒绝样本，另按 reject 破坏。若 低内存直接终止正在执行的任务 仍能过，重开此卡断言与实跑证据。

- 等 P15-R12。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-X06。
- [上游](../../tasks/p15-1-runner.json#L1638) `admit` ← P15-R12、`used` ← P15-R11、`macOS 上读可用内存。Windows 用 PowerShell 查，Linux 读 /proc/meminfo`、`Clock`。直接使用者 —。
- 写集 owns `crates/agent-runner/src/drive/os_load.rs`。edits `crates/agent-runner/src/drive/admit.rs`、`crates/agent-runner/src/drive/sync.rs`。tests `crates/agent-runner/tests/runner/os_load.rs`。[change](../../tasks/p15-1-runner.json#L1643) 2 项，[write](../../tasks/p15-1-runner.json#L1646) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-runner.json#L1635) 2。[挑战 4](../../tasks/_p15-challenges.json#L412)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-runner.json#L1648) 1=5、2=1、3=3,4、4=2。[点名](../../tasks/p15-1-runner.json#L1611) 1 `low_disk_queues_new_steps`、2 `running_steps_survive_disk_full`、3 `low_memory_runs_fewer`、4 `unknown_memory_means_enough` ✓、5 `reads_this_machine_memory`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test runner os_load::`。绿 同命令。

### P15-R42

**电脑关了、睡了，那段不算时长** · 批 1 · 无 kind · M · 22 轮 · 控复 · [原件 L2596](../../tasks/p15-1-runner.json#L2596) · 原批 1

- 设计 [模块 8.7](10-modules.md#L617)，[读](../../tasks/p15-1-runner.json#L2608) `runner-11`、`runner-12`、`runner-5-2`、`00-16`。R-85 第 ② 步、R-93、R-123 ② 整个停过的那一半，停了多久算出来，在一个事务里一次推够。gateway.lock 的修改时间什么时候改（R-2）。
- 卡约 跨休眠和断电校准到期时间，重复重启只补偿一次。拒绝 同一休眠时段在暂停与离线恢复时重复加时。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 13 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) RUN-05。片 drive-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　睡觉、关机、暂停各自推得对，叠在一起就推两遍或漏推一段。用 `sleep_then_cut_does_not_push_twice` 锁住“重开”的实际结果。与 `downtime_does_not_expire_holds` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 同一休眠时段在暂停与离线恢复时重复加时 仍能过，重开此卡断言与实跑证据。

- 等 P15-R19、P15-R20。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-D11、P15-D44、P15-X06、P15-X42。
- [上游](../../tasks/p15-1-runner.json#L2669) `slept` ← P15-R11、`shift` ← P15-W21、`approve::shift` ← P15-L09、`message::shift` ← P15-A18、`DirLock` ← P15-R05、`改锁文件的修改时间，三个系统都有`、`check` ← P15-R19。直接使用者 —。
- 写集 owns `crates/agent-runner/src/drive/shift.rs`。edits `crates/agent-runner/src/drive/boot.rs`、`crates/agent-runner/src/drive/pass.rs`、`crates/agent-runner/src/task/change.rs`。tests `crates/agent-runner/tests/runner/crash_shift.rs`。[change](../../tasks/p15-1-runner.json#L2677) 3 项，[write](../../tasks/p15-1-runner.json#L2681) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-runner.json#L2665) 5、[evidence](../../tasks/p15-1-runner.json#L2666) 2。[挑战 3](../../tasks/_p15-challenges.json#L413)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-runner.json#L2683) 1=1,10,9,12、2=2,7,8、3=4,5,3,6、4=13,11。[点名](../../tasks/p15-1-runner.json#L2609) 1 `downtime_does_not_expire_holds`、2 `long_run_then_short_stop_pushes_only_the_stop`、3 `downtime_shifts_agent_replies`、4 `eight_hours_asleep`、5 `small_clock_step_is_not_sleep`、6 `sleep_then_cut_does_not_push_twice`、7 `cut_while_pushing_the_clocks_loses_nothing`、8 `a_failed_start_keeps_the_last_alive_time`、9 `your_answer_beats_the_expiry_after_a_restart`、10 `eight_days_off_does_not_expire_your_asks`、11 `paused_task_keeps_its_whole_deadline` ✓、12 `clock_set_back_never_goes_negative` ✓、13 `paused_task_idle_is_counted_once`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test runner crash_shift::`。绿 同命令。

### P15-R46

**parts.rs，固定的表收成一处** · 批 1 · 无 kind · M · 6 轮 · 扩选替删控 · [原件 L142](../../tasks/p15-1-runner.json#L142) · 原批 1

- 设计 [模块 8.2](10-modules.md#L529)，[读](../../tasks/p15-1-runner.json#L154) `runner-2-4`、`runner-2-3`、`ledger-7-1`、`00-6`。R-204 到 R-208、R-219，六个循环函数、Chores（到点起一个小任务、不重叠、停机时等）、answers 怎么认人、两行抢一条时起不来、漏登记和核心点名上层的检查。类型、ALL、NONE 由 P15-G04 放好。
- 卡约 从注册表对照真实回调，核对执行顺序、关键回滚和重叠处理者拒绝。拒绝 未声明关键等级的回调默认为可忽略失败。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 10 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) RUN-03。片 db-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　家务的下一次几点只对样例那四种答法对，答了很久以后的被别的行带早了，或做得久的那段也算进间隔。用 `one_bad_row_only_loses_its_own_writes` 锁住“run_ended 各一次，提交 TX01 另测，原甲乙丙均登记为非关键。另把乙登记关键，Sql 和 Full 各跑。”的实际结果。与 `a_row_you_did_not_list_never_runs` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 未声明关键等级的回调默认为可忽略失败 仍能过，重开此卡断言与实跑证据。

- 等 P15-R01、P15-R47。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-L07、P15-R03、P15-R37、P15-S07、P15-X06、P15-X30。
- [上游](../../tasks/p15-1-runner.json#L201) `scoped` ← P15-R01、`Parts` ← P15-G04、`note` ← P15-R47。直接使用者 P15-R03、P15-C33、P15-K05、P15-S24、P15-R45、P15-A05、P15-A08、P15-S11、P15-R43、P15-C16、P15-S26、P15-S34、P15-N10。
- 写集 owns `crates/agent-runner/src/parts.rs`。tests `crates/agent-runner/tests/runner/parts.rs`。[change](../../tasks/p15-1-runner.json#L205) 0 项，[write](../../tasks/p15-1-runner.json#L206) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-runner.json#L198) 1。[挑战 5](../../tasks/_p15-challenges.json#L417)。外环[主责 / by](goal-outer.md) 0 / 10。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-runner.json#L208) 1=2,3,8、2=4,5、3=9,10、4=1,6,7。[点名](../../tasks/p15-1-runner.json#L155) 1 `tables_are_in_the_written_order` ✓、2 `one_bad_row_only_loses_its_own_writes`、3 `check_runs_only_reach_the_rows_marked_all`、4 `answer_goes_to_the_row_that_knows_it`、5 `two_rows_for_one_answer_are_found`、6 `every_hook_function_has_a_row` ✓、7 `the_core_names_no_module_above_it` ✓、8 `a_row_you_did_not_list_never_runs`、9 `a_chore_gets_the_core_and_never_overlaps`、10 `a_chore_that_fails_is_tried_again_and_said`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test runner parts::`。绿 同命令。

### P15-R47

**事件流水** · 批 1 · 无 kind · S · 5 轮 · 控复 · [原件 L101](../../tasks/p15-1-runner.json#L101) · 原批 1

- 设计 [模块 8.1](10-modules.md#L514)，[读](../../tasks/p15-1-runner.json#L113) `runner-2-4`、`runner-2-3`、`00-6`。R-16、R-20、R-115，Tx::note、流的编号、events::page。不碰图规则，推送（P15-R07）、别的模块记一笔都只要它。
- 卡约 按全局序和分流游标跨页读取，中断恢复后比对已提交事件集合。拒绝 使用流内序号翻全局页导致跨流遗漏。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 3 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) RUN-03。片 db-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　按前缀找用 LIKE，编号里的 _、% 当了通配符。或先取 500 行再过滤，后面的匹配行漏掉。用 `event_stream_works_without_graph_rules` 锁住“第二次写完以后让闭包返回错误，继续第三笔。另两份在第二笔各在 db.commit.before、db.commit.after 断电，重开且不续写。都用 events::page(rd, 0, &Filter::default(), 100) 读”的实际结果。与 `page_of_events_stops_at_500` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 使用流内序号翻全局页导致跨流遗漏 仍能过，重开此卡断言与实跑证据。

- 等 P15-R01。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-L13、P15-R03、P15-R07、P15-R46、P15-X06。
- [上游](../../tasks/p15-1-runner.json#L131) `scoped` ← P15-R01、`Rig` ← P15-G04、`serde_json`。直接使用者 P15-R46、P15-R03、P15-R07、P15-W08。
- 写集 owns `crates/agent-runner/src/db/events.rs`。tests `crates/agent-runner/tests/runner/db_events.rs`。[change](../../tasks/p15-1-runner.json#L135) 0 项，[write](../../tasks/p15-1-runner.json#L136) 1 项。
- 整卡附项 —。[挑战 2](../../tasks/_p15-challenges.json#L418)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-runner.json#L138) 1=1、2=2,3。[点名](../../tasks/p15-1-runner.json#L114) 1 `page_of_events_stops_at_500`、2 `two_streams_count_on_their_own`、3 `event_stream_works_without_graph_rules`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test runner db_events::`。绿 同命令。

### P15-R25

**openagent 工具和命令样例** · 批 2A · 无 kind · M · 40 轮 · 选控 · [原件 L109](../../tasks/p15-2a-runner.json#L109) · 另审，若采纳在原批骨架前定兼容面，批 2A

- 设计 [模块 8.3](10-modules.md#L546)，[读](../../tasks/p15-2a-runner.json#L121) `runner-3-5`、`runner-3-1`、`00-7`、`runner-3-2`、`tools-14-1`。R-136 到 R-138，从会话走一遍 R-23 的三档。R-174 里 openagent 工具那一半。
- 卡约 工具可通过检索发现，修改走提案与确认且只执行一次，错误字段返回有效样例。拒绝 把提案提交和用户确认都作为一次真实修改。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 13 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) API-01。片 chat-2A-1。功能点名 —，例名反查 —，场景 —。

**另审增量**　原约　openagent 可由 find_tool、use_tool 间接找到，两个 task.submit 帮助键只返回样例。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。将新限制施于真实 Cmd 和来源，不能只删帮助项。在受限会话中按动作筛帮助并复用 P15-R06、P15-R08、P15-R10 权限判断，管理端仍可查询。理由与反例　知道封装格式的人可以绕过模型可见列表。
**验收差异**　`review_r25_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。允许时查帮助不执行，提交一次建一个任务。禁用时直发、转发和先查帮助再发均不建任务或待办，拒绝后不能改投目标文本，重启一致。取证 `crates/agent-runner/tests/runner/tool_openagent.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-B37、P15-L08、P15-R10、P15-R23、P15-S24、P15-T05。隐式等 P15-G05、P15-X35、P15-X40。解锁 P15-B46、P15-C32、P15-D43、P15-R45、P15-S30、P15-S38、P15-X09、P15-X28。
- [上游](../../tasks/p15-2a-runner.json#L181) `dispatch` ← P15-R06、`carry_out` ← P15-L08、`Remote` ← P15-R23、`OPENAGENT_SANDBOX` ← P15-B37、`serde_json`、`find_tool` ← P15-T05、`backup` ← P15-S24。直接使用者 P15-C32、P15-D43、P15-C41、P15-S38、P15-S30。
- 写集 owns `crates/agent-client/src/samples.rs`、`crates/agent-runner/src/tools/openagent.rs`。edits `crates/agent-runner/src/dispatch.rs`。tests `crates/agent-runner/tests/runner/tool_openagent.rs`。[change](../../tasks/p15-2a-runner.json#L189) 1 项，[write](../../tasks/p15-2a-runner.json#L191) 2 项。
- 整卡附项 [benign](../../tasks/p15-2a-runner.json#L177) 3、[evidence](../../tasks/p15-2a-runner.json#L178) 2。[挑战 5](../../tasks/_p15-challenges.json#L396)。外环[主责 / by](goal-outer.md) 0 / 11。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-runner.json#L194) 1=2、2=3、3=1、4=4,5、5=10,6,7,8,9、6=11,12、7=13。[点名](../../tasks/p15-2a-runner.json#L122) 1 `help_lists_one_object`、2 `every_sample_parses_and_round_trips`、3 `every_path_in_a_command_is_answered`、4 `bad_field_returns_the_sample`、5 `task_command_fills_in_your_own_task`、6 `stop_clear_denied_with_command`、7 `propose_then_do_runs_once_as_user`、8 `propose_drop_tells_the_session`、9 `resend_after_crash_runs_once`、10 `reads_and_pauses_need_no_ask`、11 `slow_backup_waits_with_same_id`、12 `long_reply_is_readable_from_file`、13 `tool_is_found_not_shown`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test runner tool_openagent::`。绿 同命令。

### P15-R26

**能力包的数据区** · 批 2A · 无 kind · L · 34 轮 · 组定控复 · [原件 L203](../../tasks/p15-2a-runner.json#L203) · 原批 2A

- 设计 [模块 8.4](10-modules.md#L566)，[读](../../tasks/p15-2a-runner.json#L215) `runner-15`、`runner-8`、`runner-9`。R-106 到 R-109，R-162 的 pack data 和它的命令行。
- 卡约 包数据版本冲突阻止覆盖，卸载后迟到写无效，读取传播私密和外来标记。拒绝 描述符仍旧时覆盖后来写入的数据。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 21 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) PAK-11。片 hands-2A-1。功能点名 —，例名反查 —，场景 —。

**只补验收**　原约　removed_pack_gets_no_late_data 分测清除旧写、普通卸载、重装的新写。R-107 也管验收和人工放行。建议补入 cases 和对应施工组。让旧尝试交的 data 正等待验收，随后 purge、重装同名包并把键重建到相同版本，再经 Judge 或 release Done 落旧结果。用已存 gone 的先后判断，先于 expect 比较。理由与反例　版本号再次相等会掩盖跨清除边界的迟到写。
**验收差异**　`review_r26_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。旧步骤可 done 但注明未保存，重启后重装键的值与版本均不变。对照仅停用或普通卸载的已发尝试，合法提交仍把版本 7 变为 8。取证 `crates/agent-runner/tests/runner/pack_data.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-B23、P15-B25、P15-P13、P15-R13、P15-R17。隐式等 P15-G05。解锁 P15-B42、P15-R36、P15-W11、P15-X09、P15-X28、P15-X42。
- [上游](../../tasks/p15-2a-runner.json#L306) `scoped` ← P15-R01、`submit` ← P15-R17、`report` ← P15-R13、`labels` ← P15-P13、`propose` ← P15-L08、`remove` ← P15-B25。直接使用者 P15-X28、P15-X42、P15-R36、P15-W11、P15-C16。
- 写集 owns `crates/agent-runner/src/task/data.rs`。edits `crates/agent-runner/src/tools/submit.rs`、`crates/agent-runner/src/db/project.rs`、`crates/agent-runner/src/drive/sync.rs`、`crates/agent-cli/src/cmd/pack.rs`、`crates/agent-cli/tests/base/pack_cmd.rs`、`crates/agent-runner/src/task/view.rs`。tests `crates/agent-runner/tests/runner/pack_data.rs`。[change](../../tasks/p15-2a-runner.json#L313) 6 项，[write](../../tasks/p15-2a-runner.json#L320) 1 项。
- 整卡附项 [benign](../../tasks/p15-2a-runner.json#L303) 1。[挑战 3](../../tasks/_p15-challenges.json#L397)。外环[主责 / by](goal-outer.md) 0 / 3。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-runner.json#L322) 1=1,2、2=20、3=3,10,12,16,18、4=13,17,5、5=4,7,8、6=6,9、7=14,11,15,19、8=21。[点名](../../tasks/p15-2a-runner.json#L216) 1 `versions_count_up_and_guard_writes`、2 `value_at_limit_is_accepted`、3 `submit_writes_data_with_the_report`、4 `data_waits_for_the_checks`、5 `failed_step_leaves_data_alone`、6 `changed_key_sends_the_step_back`、7 `key_changed_during_the_check_is_one_more_round`、8 `your_ok_says_when_the_key_changed`、9 `direct_tool_retries_when_the_key_changed`、10 `step_cannot_write_another_pack`、11 `removed_pack_gets_no_late_data`、12 `rule_task_writes_under_the_rule`、13 `note_is_the_rule_notebook`、14 `purge_is_the_only_way_to_lose_it`、15 `old_key_still_serves_the_old_version`、16 `cut_before_the_report_leaves_no_data`、17 `note_over_4096_bytes_is_sent_back`、18 `step_reads_a_key_and_its_version`、19 `chat_cannot_erase_pack_data_by_itself`、20 `pack_data_from_the_command_line`、21 `data_from_a_web_page_keeps_its_mark`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test runner pack_data:: && cargo nextest run -p agent-cli --test base pack_cmd::`。绿 同命令。

### P15-R30

**停稳时还有东西没等到** · 批 2A · 无 kind · M · 32 轮 · 替组控复 · [原件 L332](../../tasks/p15-2a-runner.json#L332) · 原批 2A

- 设计 [模块 8.6](10-modules.md#L601)，[读](../../tasks/p15-2a-runner.json#L344) `runner-7`、`runner-5-2`、`runner-8`、`box-10`。R-132、R-133。R-61 里 project_files、tools_changed 那两句。
- 卡约 问题与计时器同时待决时释放名额并恢复同会话，开发服务不阻塞完成。拒绝 把后台常驻进程当成必须等待的任务。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 14 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) LOOP-07。片 drive-2A。功能点名 —，例名反查 —，场景 —。

**保留理由**　几样东西同时有时，只对用例里那一种次序。用 `cut_after_the_job_reminder` 锁住“#jobs-0 刚落盘就断电（后台进程也没了），重开”的实际结果。与 `notify_only_question_does_not_block` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 把后台常驻进程当成必须等待的任务 仍能过，重开此卡断言与实跑证据。

- 等 P15-E21、P15-R14。隐式等 P15-G05。解锁 P15-B44、P15-L24、P15-M34、P15-R31、P15-X09。
- [上游](../../tasks/p15-2a-runner.json#L407) `after_settle` ← P15-R15、`JobStatus` ← P15-E21、`session_is_idle` ← P15-R14、`start` ← P15-W21、`tell` ← P15-G05。直接使用者 P15-B44、P15-M34、P15-L24、P15-R31、P15-W22。
- 写集 edits `crates/agent-runner/src/drive/finish.rs`、`crates/agent-runner/src/drive/facts.rs`、`crates/agent-runner/src/drive/sync.rs`。tests `crates/agent-runner/tests/runner/finish_waits.rs`。[change](../../tasks/p15-2a-runner.json#L413) 3 项，[write](../../tasks/p15-2a-runner.json#L417) 0 项。
- 整卡附项 [benign](../../tasks/p15-2a-runner.json#L404) 4。[挑战 4](../../tasks/_p15-challenges.json#L401)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-runner.json#L418) 1=1,2,11、2=3,4、3=5、4=6,7,10,9,8、5=12,14,13。[点名](../../tasks/p15-2a-runner.json#L345) 1 `unanswered_question_blocks_then_resumes_same_session`、2 `notify_only_question_does_not_block`、3 `own_timer_waits_until_then`、4 `question_and_timer_are_reported_together`、5 `children_not_done_parks_the_step`、6 `background_job_mentioned_once`、7 `dev_server_does_not_hold_the_step`、8 `order_of_the_checks`、9 `cut_after_the_job_reminder`、10 `chat_session_is_not_asked_about_jobs`、11 `open_service_question_blocks_the_step`、12 `project_files_line_becomes_a_notice`、13 `changed_tools_line_becomes_a_notice`、14 `too_large_folder_line_sends_nothing`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test runner finish_waits::`。绿 同命令。

### P15-R32

**抹掉步骤输出和包的数据里的字** · 批 2A · 无 kind · M · 44 轮 · 组定控复 · [原件 L425](../../tasks/p15-2a-runner.json#L425) · 原批 2A

- 设计 [模块 8.4](10-modules.md#L566)，[读](../../tasks/p15-2a-runner.json#L437) `runner-14`、`runner-2-4`、`runner-2-3`、`flow-6-3`。R-144、R-202。
- 卡约 抹除后核库、预写日志与投影，旧输出不可复用，再次抹除不重复增版。拒绝 只改显示文本，底层预写日志保留原文。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 10 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) RUN-03、PAK-11。片 drive-2A。功能点名 —，例名反查 —，场景 —。

**保留理由**　在存着的那串 JSON 上直接替换，转义过的字换不掉，或把 JSON 换坏。用 `cut_around_scrub` 锁住“提交前、提交后各断电一次，重开，再抹一遍”的实际结果。与 `task_without_the_word_is_unchanged` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 只改显示文本，底层预写日志保留原文 仍能过，重开此卡断言与实跑证据。

- 等 P15-R03。隐式等 P15-G05。解锁 P15-N09、P15-P15、P15-R35、P15-X09、P15-X30。
- [上游](../../tasks/p15-2a-runner.json#L484) `rebuild` ← P15-R03、`redo` ← P15-F16、`rusqlite`、`serde_json`、`pack_data` ← P15-G05。直接使用者 P15-P15、P15-S46、P15-N09、P15-N25、P15-R35。
- 写集 owns `crates/agent-runner/src/task/scrub.rs`。tests `crates/agent-runner/tests/runner/task_scrub.rs`。[change](../../tasks/p15-2a-runner.json#L490) 0 项，[write](../../tasks/p15-2a-runner.json#L491) 1 项。
- 整卡附项 [benign](../../tasks/p15-2a-runner.json#L481) 1。[挑战 4](../../tasks/_p15-challenges.json#L403)。外环[主责 / by](goal-outer.md) 0 / 3。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-runner.json#L493) 1=1,5,6,7、2=2、3=8、4=3、5=4、6=9,10。[点名](../../tasks/p15-2a-runner.json#L438) 1 `scrubbed_word_not_in_db_and_step_not_reused`、2 `scrub_also_cleans_copies_in_other_tables`、3 `pack_data_loses_the_word_and_nothing_else`、4 `pack_files_are_listed_and_never_changed`、5 `running_task_is_not_touched`、6 `task_without_the_word_is_unchanged`、7 `projection_matches_after_scrub`、8 `scrub_of_a_cleaned_task_keeps_its_row`、9 `cut_around_scrub`、10 `cut_around_pack_data_scrub`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test runner task_scrub::`。绿 同命令。

### P15-R44

**后台任务里的脚本** · 批 2A · 无 kind · M · 51 轮 · 替组控复 · [原件 L6](../../tasks/p15-2a-runner.json#L6) · 另审，若采纳在原批骨架前定兼容面，批 2A

- 设计 [模块 8.6](10-modules.md#L601)，[读](../../tasks/p15-2a-runner.json#L18) `runner-6-2`、`ledger-8-1`、`ledger-8-2`、`runner-9`、`tools-14-1`。R-177、ledger.md L-137。R-79 里脚本工具和它的 uses、真的脚本钩子。
- 卡约 后台脚本等待审批时归还槽位，取消使内部待办失效，成本归原步骤。拒绝 恢复时只按收件人去重，吞掉第二封不同邮件。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 14 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) LOOP-02。片 packs-2A-1。功能点名 —，例名反查 —，场景 —。

**另审增量**　原约　后台脚本以内层会话逐次调用工具，重启会复用成功调用，已有取消及记账测试。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。将调用来源和外层硬上限传入每个内层动作。uses 叠加本次许可，恢复时已完成的读记录，尚未执行的按当前约束复查。理由与反例　直接工具入口受控时，嵌套脚本仍可能拥有不同的上下文和旧批准。
**验收差异**　`review_r44_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。允许的脚本读两次按原调用号返回。第一步后撤销发送资格并重开，首步不重跑，后一步无新增发送或付款，父账保留已花部分。取证 `crates/agent-runner/tests/runner/script_task.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-L08、P15-L10、P15-R18、P15-R20、P15-T19、P15-T35。隐式等 P15-G05、P15-X41、P15-X54。解锁 P15-X09。
- [上游](../../tasks/p15-2a-runner.json#L83) `drive` ← P15-T34、`inside` ← P15-B43、`from_session` ← P15-L08、`intend` ← P15-L10、`recover` ← P15-R20、`named` ← P15-T35、`doc_make` ← P15-T19。直接使用者 —。
- 写集 edits `crates/agent-runner/src/exec/session.rs`、`crates/agent-runner/src/exec/direct.rs`、`crates/agent-runner/src/drive/worker.rs`、`crates/agent-runner/src/tools/ext.rs`、`crates/agent-runner/src/action/store.rs`、`crates/agent-runner/tests/runner/exec_direct.rs`、`crates/agent-runner/src/drive/sync.rs`。tests `crates/agent-runner/tests/runner/script_task.rs`、`crates/agent-runner/tests/runner/crash_script_task.rs`。[change](../../tasks/p15-2a-runner.json#L91) 7 项，[write](../../tasks/p15-2a-runner.json#L99) 0 项。
- 整卡附项 [benign](../../tasks/p15-2a-runner.json#L79) 3、[evidence](../../tasks/p15-2a-runner.json#L80) 1。[挑战 6](../../tasks/_p15-challenges.json#L415)。外环[主责 / by](goal-outer.md) 0 / 5。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-runner.json#L100) 1=1,2、2=3,14,13、3=4,7、4=5,6、5=8、6=9,10、7=11,12。[点名](../../tasks/p15-2a-runner.json#L19) 1 `inner_ask_becomes_a_todo_and_frees_the_slot`、2 `waiting_inside_is_not_stuck`、3 `inner_mail_is_in_the_ledger_once`、4 `another_script_in_the_same_chat_is_recognized`、5 `resumed_script_knows_its_own_unclear_send`、6 `rerun_from_the_start_does_not_send_again`、7 `two_letters_to_one_person_in_a_resumed_script`、8 `gateway_restart_while_waiting_keeps_the_same_todo`、9 `rows_without_an_answer_are_closed`、10 `cancelled_step_voids_the_inner_todo`、11 `tool_step_can_be_a_script_tool`、12 `hook_and_guard_run_in_a_tool_step` ✓、13 `inner_spending_is_paid_by_the_step` ✓、14 `reading_script_writes_no_rows` ✓。
- linux、macos。红 `cargo nextest run -p agent-runner --features testkit --test runner script_task:: crash_script_task:: exec_direct::`。绿 同命令。

### P15-R27

**半路换做法** · 批 2B · 无 kind · M · 34 轮 · 替组控复 · [原件 L6](../../tasks/p15-2b-runner.json#L6) · 另审，若采纳在原批骨架前定兼容面，批 2B

- 设计 [模块 8.6](10-modules.md#L601)，[读](../../tasks/p15-2b-runner.json#L18) `runner-6-5`、`route-4-3`、`runner-4`。R-65、R-66、R-145。
- 卡约 安全边界换模型沿用同一尝试，未结动作和待批准项先处理，断点后只选一次。拒绝 在审批未完成时更换执行上下文并重复动作。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 7 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) API-03、LOOP-01、GRA-10。片 drive-2B。功能点名 —，例名反查 —，场景 —。

**另审增量**　原约　no_swap_while_waiting_for_approval 和 cut_in_the_middle_of_a_swap 保留可变任务的安全切换。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。受限任务把已审执行器、岗位和工作目录与运行时可改参数区分，先比有效范围再切换。收窄和撤权仍须及时生效。理由与反例　同一任务号下改身份可能带走另一主体获准的动作。
**验收差异**　`review_r27_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。获准模型在安全点换，原尝试只记一次。换成未审执行者不创建新尝试，不传材料。批准进行中或断电重试不使旧批准对新执行者生效。取证 `crates/agent-runner/tests/runner/switch.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-F09、P15-L11、P15-R10、P15-R12、P15-R14。隐式等 P15-G06。解锁 P15-M25、P15-M36、P15-R29、P15-R31、P15-R40、P15-X13。
- [上游](../../tasks/p15-2b-runner.json#L55) `todo` ← P15-F09、`plan_of` ← P15-R12、`start` ← P15-R14、`next` ← P15-G06、`watch` ← P15-L11、`decide`。直接使用者 P15-M25、P15-M36、P15-R31、P15-R29、P15-R40。
- 写集 owns `crates/agent-runner/src/drive/switch.rs`。edits `crates/agent-runner/src/drive/worker.rs`、`crates/agent-runner/src/task/change.rs`、`crates/agent-runner/tests/runner/task_change.rs`、`crates/agent-runner/src/drive/pass.rs`。tests `crates/agent-runner/tests/runner/switch.rs`。[change](../../tasks/p15-2b-runner.json#L62) 4 项，[write](../../tasks/p15-2b-runner.json#L67) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-runner.json#L51) 1、[evidence](../../tasks/p15-2b-runner.json#L52) 1。[挑战 4](../../tasks/_p15-challenges.json#L398)。外环[主责 / by](goal-outer.md) 0 / 5。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-runner.json#L69) 1=1,2、2=3、3=4,5、4=6、5=7。[点名](../../tasks/p15-2b-runner.json#L19) 1 `model_change_keeps_the_same_attempt`、2 `patch_for_the_next_attempt_leaves_the_session_alone` ✓、3 `no_swap_while_waiting_for_approval`、4 `fallback_keeps_session_and_attempt`、5 `no_fallback_reports_failure` ✓、6 `unclear_action_is_settled_before_switching`、7 `cut_in_the_middle_of_a_swap`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test runner switch:: task_change::`。绿 同命令。

### P15-R31

**岗位和子 agent 的接线** · 批 2B · 无 kind · L · 36 轮 · 组定控复 · [原件 L417](../../tasks/p15-2b-runner.json#L417) · 原批 2B

- 设计 [模块 8.4](10-modules.md#L566)，[读](../../tasks/p15-2b-runner.json#L429) `runner-6-6`、`runner-14`、`team-3`、`team-6`、`runner-5-2`。R-103、R-159、R-135、R-143（含 team.md A-100 中间两行）、R-130 的 Children。more 里换成 A-29 的 wider（R-37、R-150）。
- 卡约 父会话等待助手时让出槽位，恢复逐个结果只投一次，收窄岗位限制同步在跑子项。拒绝 只改未来分派权限，运行中助手仍可写旧目录。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 18 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) LOOP-01。片 team-2B-2。功能点名 —，例名反查 —，场景 —。

**保留理由**　收窄只管到第一层帮手，或把没变窄的也停了。用 `chat_gets_the_result_with_the_ending` 锁住“结束的那次提交前、提交后各断电一次，重开 RT-A 另用已绑定直接对话委派，300000 由两独立调用各占 150000，n=1000，重启后走实际调度，各做一次假模型请求，交换先后。 另跑 delivered_result_does_not_change_next_turn，重开 s1，确认收信，再发与任务无关的普通消息。”的实际结果。与 `user_message_wakes_a_waiting_parent` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 只改未来分派权限，运行中助手仍可写旧目录 仍能过，重开此卡断言与实跑证据。

- 等 P15-A02、P15-A03、P15-M30、P15-R12、P15-R22、P15-R27、P15-R30。隐式等 P15-G06。解锁 P15-A05、P15-A07、P15-A09、P15-A17、P15-M35、P15-M36、P15-X13。
- [上游](../../tasks/p15-2b-runner.json#L509) `bound` ← P15-A02、`next` ← P15-A03、`drain` ← P15-A18、`again` ← P15-R27、`children` ← P15-R30、`brief` ← P15-M30、`mark` ← P15-P13。直接使用者 P15-M35、P15-M39、P15-A05、P15-A07、P15-A17。
- 写集 owns `crates/agent-runner/src/task/link.rs`、`crates/agent-runner/src/drive/mail.rs`。edits `crates/agent-runner/src/drive/worker.rs`、`crates/agent-runner/src/drive/admit.rs`、`crates/agent-runner/src/tools/ext.rs`、`crates/agent-runner/src/task/change.rs`。tests `crates/agent-runner/tests/runner/drive_family.rs`。[change](../../tasks/p15-2b-runner.json#L517) 4 项，[write](../../tasks/p15-2b-runner.json#L522) 2 项。
- 整卡附项 [benign](../../tasks/p15-2b-runner.json#L505) 2、[evidence](../../tasks/p15-2b-runner.json#L506) 1。[挑战 9](../../tasks/_p15-challenges.json#L402)。外环[主责 / by](goal-outer.md) 0 / 3。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-runner.json#L525) 1=2,14,3、2=1,10,11、3=12、4=4,5,6,7、5=8,16,17、6=9、7=13、8=15,18。[点名](../../tasks/p15-2b-runner.json#L430) 1 `parent_done_talking_waits_for_children`、2 `message_to_running_step_delivered_once`、3 `note_without_a_running_step_opens_the_next_try`、4 `paused_agent_queues_disabled_agent_asks`、5 `a_replaced_post_finishes_and_the_next_try_goes_to_the_new_one`、6 `the_old_name_is_no_way_around_a_pause`、7 `a_friends_work_waits_when_his_post_is_swapped`、8 `narrowed_role_applies_on_reopen`、9 `wider_also_checks_where_it_can_write`、10 `user_message_wakes_a_waiting_parent`、11 `chat_gets_the_result_with_the_ending`、12 `mark_lands_before_material`、13 `detach_and_brief`、14 `mail_to_a_running_step_wakes_its_worker`、15 `a_new_try_is_told_what_already_went_out` ✓、16 `narrowed_role_swaps_too`、17 `narrowed_role_swaps_its_running_children`、18 `helpers_do_not_take_a_lane` ✓。
- —。红 `cargo nextest run -p agent-runner --features testkit --test runner drive_family::`。绿 同命令。

### P15-R33

**一句话的任务，先收下，再想怎么做** · 批 2B · 无 kind · L · 45 轮 · 替组控复 · [原件 L535](../../tasks/p15-2b-runner.json#L535) · 另审，若采纳在原批骨架前定兼容面，批 2B

- 设计 [模块 8.6](10-modules.md#L601)，[读](../../tasks/p15-2b-runner.json#L547) `runner-6-4`、`runner-5-1`、`runner-4`、`route-3-1`、`route-7-1`。R-146、R-32 里先问一句，去掉 R-32 “这一版还做不了的”那一道、R-19 里 way::hint（GOAL-03 在运行器这边的接线）。5.1 表里 Expand 一行。L-109 的 max_items、limit、flow 三行由驱动器真的开出待办。R-150 里流程的那一半。R-164 有新情况时问规划方。R-165 一步交出来的图。R-64 里 batch 的清单。
- 卡约 提交先返回，再异步选择执行方式，短句免规划，新情况询问恢复不重复建图。拒绝 规划等待占用正式会话名额导致其他任务饥饿。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 30 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) RUN-04、LOOP-02。片 think-2B-2。功能点名 —，例名反查 10.2，场景 —。

**另审增量**　原约　明确给图可跳过首轮规划，news、NewWay 和显式引用工具或模型返回图另走不同路径。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。去掉批次限制时保留永久限制。严格模式只展开已允的具名版本与预先声明的结构，工具结果和模型结果同查。不能降为其他形状或取消必审。若受限，不发规划请求也要回答图。批 1 P15-R34 只验 NewWay 按原规则转待办，news 由 2B P15-R33 验按序号回空答，不能吞 Ask。理由与反例　禁用自动规划或限制 replans 都不能单独阻断运行期造图。
**验收差异**　`review_r33_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。直接运行合规图无规划请求。模型和脚本均返回合法小图，受限时零新 expanded、零子派发，说明哪条限制生效。默认仍按 a_step_draws_the_next_steps_within_its_rights 执行且断电不重复。另保留 published_flow_runs_with_its_own_rights，严格时不能用已批准模板绕开禁止。取证 `crates/agent-runner/tests/runner/plan_first.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-A05、P15-A21、P15-F17、P15-F24、P15-F26、P15-L18、P15-M20、P15-M21、P15-M22、P15-R38、P15-W04。隐式等 P15-G06、P15-X10、P15-X12、P15-X36、P15-X43、P15-X44、P15-X49。解锁 P15-D13、P15-M36、P15-M39、P15-R45、P15-X13、P15-X17。
- [上游](../../tasks/p15-2b-runner.json#L675) `goal` ← P15-M20、`decide` ← P15-M21、`plan` ← P15-M22、`flow_file` ← P15-W04、`ask_first` ← P15-L18、`expand` ← P15-F17、`replans` ← P15-F26、`on_ended` ← P15-A05、`lend` ← P15-A04。直接使用者 P15-M36。
- 写集 owns `crates/agent-runner/src/drive/plan.rs`。edits `crates/agent-runner/src/drive/pass.rs`、`crates/agent-runner/src/task/create.rs`、`crates/agent-runner/src/task/shapes.rs`、`crates/agent-runner/src/tools/submit.rs`、`crates/agent-runner/tests/runner/task.rs`、`crates/agent-runner/tests/runner/task_change.rs`、`crates/agent-runner/src/route/brief.rs`。tests `crates/agent-runner/tests/runner/plan_first.rs`。[change](../../tasks/p15-2b-runner.json#L684) 7 项，[write](../../tasks/p15-2b-runner.json#L692) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-runner.json#L671) 6、[evidence](../../tasks/p15-2b-runner.json#L672) 1。[挑战 14](../../tasks/_p15-challenges.json#L404)。外环[主责 / by](goal-outer.md) 0 / 36。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-runner.json#L694) 1=1,9,8,10、2=7,25,6,16,17,18,15、3=3,5,4、4=2,26、5=19,20,24,21、6=11,14,12,23,13、7=30、8=27,28,29、9=22。[点名](../../tasks/p15-2b-runner.json#L548) 1 `list_of_ten_becomes_plan`、2 `batch_lists_everything_first`、3 `never_label_reaches_every_session`、4 `what_you_ruled_out_is_said_back_once`、5 `limits_from_the_sentence_only_tighten`、6 `at_most_four_think_at_once`、7 `goal_model_down_runs_solo`、8 `short_sentence_starts_without_model_call`、9 `named_way_skips_planning`、10 `map_of_1000_items_is_one_task`、11 `missing_flow_waits`、12 `flow_defaults_reach_the_session`、13 `published_flow_runs_with_its_own_rights`、14 `long_list_and_own_limit_become_asks`、15 `trigger_creates_without_waiting`、16 `user_patch_during_planning_wins`、17 `crash_while_planning_asks_once_more`、18 `crash_after_plan_commit_keeps_graph`、19 `review_flag_waits_for_your_click`、20 `review_flag_on_a_given_graph`、21 `crash_between_new_graph_and_the_question`、22 `what_the_hint_says_becomes_one_note`、23 `flow_allow_targets_are_expected_before_the_first_message`、24 `review_waits_for_the_list_and_follows_changes`、25 `plan_that_cannot_be_made_runs_solo`、26 `agent_child_does_not_look_for_a_new_way`、27 `news_asks_the_planner_once_and_goes_on`、28 `planner_that_cannot_answer_does_not_hold_the_task`、29 `cut_while_asking_about_news`、30 `a_step_draws_the_next_steps_within_its_rights`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test runner plan_first:: task:: task_change::`。绿 同命令。

### P15-R36

**副本接线** · 批 2B · 无 kind · M · 37 轮 · 替组控复 · [原件 L77](../../tasks/p15-2b-runner.json#L77) · 原批 2B

- 设计 [模块 8.6](10-modules.md#L601)，[读](../../tasks/p15-2b-runner.json#L89) `runner-5-4`、`box-14`。R-122、R-173。workspace::changed（box.md E-124），V-11 里在副本里干的那半。
- 卡约 并发写入分副本，冲突回原会话处理，合并关联正确提交，副本之间不可越权写入。拒绝 所有写者共享一个可写根导致交叉污染。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 14 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) API-03、LOOP-01、ENV-08、ENV-10。片 drive-2B。功能点名 —，例名反查 —，场景 —。

**保留理由**　三方合并接上以后，把你同时改的、被忽略的、改名的算错。用 `cut_in_the_middle_of_a_merge` 锁住“重开，跑到没事做。另起独立组 RB-LIVE，在合回前及重放前插入同路径旧写者，再测旧副本仍可写、同名异代退出和完全撤销”的实际结果。与 `one_writer_works_in_place` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 所有写者共享一个可写根导致交叉污染 仍能过，重开此卡断言与实跑证据。

- 等 P15-E18、P15-E19、P15-R12、P15-R26、P15-V11、P15-V18。隐式等 P15-G06。解锁 P15-A05、P15-C48、P15-D13、P15-R39、P15-V13、P15-X13、P15-X17。
- [上游](../../tasks/p15-2b-runner.json#L154) `workspace` ← P15-E18、`merge` ← P15-E19、`diff` ← P15-P08、`claims` ← P15-R12、`conflicts` ← P15-F13、`tail` ← P15-R26、`View` ← P15-E02、`clean` ← P15-V11。直接使用者 P15-A05、P15-V13、P15-C11、P15-C48、P15-C49。
- 写集 owns `crates/agent-runner/src/drive/copy.rs`。edits `crates/agent-runner/src/drive/worker.rs`、`crates/agent-runner/src/drive/admit.rs`、`crates/agent-runner/tests/runner/admit.rs`、`crates/agent-std/src/env/merge.rs`、`crates/agent-runner/src/verify/files.rs`。tests `crates/agent-runner/tests/runner/copy.rs`。[change](../../tasks/p15-2b-runner.json#L163) 5 项，[write](../../tasks/p15-2b-runner.json#L169) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-runner.json#L150) 3、[evidence](../../tasks/p15-2b-runner.json#L151) 1。[挑战 6](../../tasks/_p15-challenges.json#L407)。外环[主责 / by](goal-outer.md) 0 / 15。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-runner.json#L171) 1=1,2,3,9、2=4,5,7、3=6、4=8、5=10,11、6=12,13、7=14。[点名](../../tasks/p15-2b-runner.json#L90) 1 `second_writer_gets_a_copy_and_merges`、2 `one_writer_works_in_place` ✓、3 `role_or_outside_agent_always_gets_a_copy`、4 `conflict_goes_back_to_the_same_session`、5 `your_edit_during_merge_is_told_not_returned`、6 `cut_in_the_middle_of_a_merge`、7 `copy_tip_is_added_to_the_result`、8 `checks_in_a_copy_see_what_it_changed`、9 `copy_keeps_the_project_label`、10 `step_works_in_the_folder_it_names`、11 `root_inside_the_locked_folder_is_refused`、12 `outside_the_writes_list_goes_back`、13 `builds_and_commits_are_not_outside_writes`、14 `writer_cannot_change_the_folder_next_door`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test runner copy:: admit::`。绿 同命令。

### P15-R39

**从副本里取一个文件** · 批 2B · 无 kind · S · 55 轮 · 组定控复 · [原件 L181](../../tasks/p15-2b-runner.json#L181) · 原批 2B

- 设计 [模块 8.4](10-modules.md#L566)，[读](../../tasks/p15-2b-runner.json#L193) `runner-4`、`runner-16`、`box-14`。R-139 的 take，命令行 task result --take。
- 卡约 命令行仅取保留副本内文件，并发同名导出互不覆盖，内容逐字节匹配。拒绝 先探测空文件名再普通覆盖写，并发同名导出丢一份。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 3 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) API-03、ENV-08。片 drive-2B。功能点名 —，例名反查 —，场景 —。

**保留理由**　只对普通文件名对，怪名字拷丢、拷错或盖掉别的。用 `take_outside_the_copy_is_refused` 锁住“--take ../x、--take /etc/hosts、--take l、--take none.txt”的实际结果。与 `take_twice_at_once_keeps_both` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 先探测空文件名再普通覆盖写，并发同名导出丢一份 仍能过，重开此卡断言与实跑证据。

- 等 P15-R09、P15-R24、P15-R36。隐式等 P15-G06。解锁 P15-X13。
- [上游](../../tasks/p15-2b-runner.json#L214) `workspace` ← P15-E18、`result` ← P15-R09、`cmd` ← P15-R24、`同名就失败，两条同时敲也不会互相盖`。直接使用者 —。
- 写集 edits `crates/agent-runner/src/task/view.rs`、`crates/agent-cli/src/cmd/task.rs`、`crates/agent-cli/tests/runner/task_cmd.rs`。tests `crates/agent-runner/tests/runner/result_take.rs`。[change](../../tasks/p15-2b-runner.json#L219) 3 项，[write](../../tasks/p15-2b-runner.json#L223) 0 项。
- 整卡附项 [benign](../../tasks/p15-2b-runner.json#L210) 1、[evidence](../../tasks/p15-2b-runner.json#L211) 1。[挑战 2](../../tasks/_p15-challenges.json#L410)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-runner.json#L224) 1=1、2=2、3=3。[点名](../../tasks/p15-2b-runner.json#L194) 1 `result_take_from_kept_copy`、2 `take_outside_the_copy_is_refused`、3 `take_twice_at_once_keeps_both`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test runner result_take:: && cargo nextest run -p agent-cli --test runner task_cmd::`。绿 同命令。

### P15-R45

**先记着，等别的任务做完** · 批 2B · 无 kind · M · 56 轮 · 组定控复 · [原件 L230](../../tasks/p15-2b-runner.json#L230) · 原批 2B

- 设计 [模块 8.4](10-modules.md#L566)，[读](../../tasks/p15-2b-runner.json#L242) `runner-4`、`runner-5-1`、`ledger-7`、`00-7`。R-198 到 R-200，hold、after，前面的没做成时问你。
- 卡约 排队任务前置未完不占资源，前置失败只问一次，恢复后开工与移出队列一致。拒绝 等待前置期间持续占会话槽并阻止后台空闲退出。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 15 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) RUN-04、API-03。片 think-2B-2。功能点名 —，例名反查 —，场景 —。

**保留理由**　查绕圈只看“谁等谁”，忘了父子任务那一半，或把不绕的也拒了。用 `cut_around_hold_and_after` 锁住“各重开，走三轮”的实际结果。与 `resume_all_leaves_planned_ones` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 等待前置期间持续占会话槽并阻止后台空闲退出 仍能过，重开此卡断言与实跑证据。

- 等 P15-L07、P15-L13、P15-L18、P15-R10、P15-R12、P15-R24、P15-R25、P15-R33。隐式等 P15-G06、P15-X43、P15-X44。解锁 P15-A17、P15-X13、P15-X21、P15-X30。
- [上游](../../tasks/p15-2b-runner.json#L310) `pause` ← P15-F11、`ask` ← P15-L07、`resume` ← P15-R10、`run_ended` ← P15-R46、`post` ← P15-A18、`share` ← P15-L13、`ask_first` ← P15-L18。直接使用者 P15-A17。
- 写集 owns `crates/agent-runner/src/task/after.rs`。edits `crates/agent-runner/src/task/create.rs`、`crates/agent-runner/src/task/change.rs`、`crates/agent-runner/src/drive/pass.rs`、`crates/agent-cli/src/cmd/task.rs`、`crates/agent-cli/tests/runner/task_cmd.rs`、`crates/agent-runner/src/parts.rs`。tests `crates/agent-runner/tests/runner/task_after.rs`、`crates/agent-runner/tests/runner/crash_after.rs`。[change](../../tasks/p15-2b-runner.json#L318) 6 项，[write](../../tasks/p15-2b-runner.json#L325) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-runner.json#L306) 5、[evidence](../../tasks/p15-2b-runner.json#L307) 1。[挑战 4](../../tasks/_p15-challenges.json#L416)。外环[主责 / by](goal-outer.md) 0 / 9。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-runner.json#L327) 1=1,2,3,4、2=5,6,10、3=7,8、4=9、5=11、6=12,13、7=14、8=15。[点名](../../tasks/p15-2b-runner.json#L243) 1 `held_task_opens_nothing`、2 `planned_ones_start_in_the_order_you_gave`、3 `resume_all_leaves_planned_ones`、4 `held_task_is_not_stuck_work`、5 `second_waits_for_the_first`、6 `waiting_one_does_not_block_others`、7 `failed_first_asks_once`、8 `failed_again_asks_again`、9 `waiting_for_one_that_already_failed_asks_at_once`、10 `waiting_task_does_not_keep_the_gateway_up`、11 `circles_are_refused`、12 `session_can_order_its_own_work`、13 `published_flow_can_be_added_as_a_step`、14 `hold_and_after_from_the_command_line`、15 `cut_around_hold_and_after`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test runner task_after:: crash_after:: && cargo nextest run -p agent-cli --test runner task_cmd::`。绿 同命令。

### P15-R48

**一份东西送到哪一步了** · 批 2B · 无 kind · M · 57 轮 · 组定控复 · [原件 L338](../../tasks/p15-2b-runner.json#L338) · 原批 2B

- 设计 [模块 8.4](10-modules.md#L566)，[读](../../tasks/p15-2b-runner.json#L350) `runner-4`、`verify-9`、`ledger-12`、`connect-14`、`connect-14-1`。R-227，task::reach，task show 里那几行、TaskView 的 reach。
- 卡约 交付各阶段按各自证据展示最新状态，缺回执不得称已送达，清理后保留未知语义。拒绝 用本地生成完成代替对方收到的回执。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 10 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ART-02。片 judge-2B-1。功能点名 09.5，例名反查 —，场景 —。

**保留理由**　几张表一起有数时，停在哪一步、写哪句对不上那张八步的表。用 `no_receipt_is_never_called_delivered` 锁住“各 reach，读打印的那一行和 --json”的实际结果。与 `nothing_to_send_adds_no_line` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 用本地生成完成代替对方收到的回执 仍能过，重开此卡断言与实跑证据。

- 等 P15-L10、P15-L13、P15-P02、P15-R24、P15-V15。隐式等 P15-G06。解锁 P15-C50、P15-X13。
- [上游](../../tasks/p15-2b-runner.json#L398) `outbox` ← P15-G06、`actions` ← P15-L10、`artifacts` ← P15-L13、`outcome` ← P15-V15、`ActionDesc` ← P15-P02。直接使用者 P15-C18、P15-C50、P15-S17。
- 写集 owns `crates/agent-runner/src/task/reach.rs`。edits `crates/agent-runner/src/task/view.rs`、`crates/agent-cli/src/cmd/task.rs`、`crates/agent-cli/tests/verify/task_show_outcome.rs`。tests `crates/agent-runner/tests/runner/task_reach.rs`。[change](../../tasks/p15-2b-runner.json#L404) 3 项，[write](../../tasks/p15-2b-runner.json#L408) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-runner.json#L394) 2、[evidence](../../tasks/p15-2b-runner.json#L395) 1。[挑战 2](../../tasks/_p15-challenges.json#L419)。外环[主责 / by](goal-outer.md) 0 / 4。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-runner.json#L410) 1=1,5、2=10,4、3=3、4=2、5=9,6,7,8。[点名](../../tasks/p15-2b-runner.json#L351) 1 `eight_steps_each_from_its_own_table`、2 `things_sent_with_a_tool_are_listed_too`、3 `no_receipt_is_never_called_delivered`、4 `failed_check_does_not_hide_the_delivery`、5 `the_last_row_is_the_one_shown`、6 `nothing_to_send_adds_no_line`、7 `cleaned_records_are_not_called_unsent`、8 `three_hundred_files_are_four_reads`、9 `task_show_prints_one_line_per_thing`、10 `checked_by_a_later_step_counts`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test runner task_reach:: && cargo nextest run -p agent-cli --test verify task_show_outcome::`。绿 同命令。

### P15-R28

**不让睡** · 批 3 · 无 kind · S · 61 轮 · 控复 · [原件 L94](../../tasks/p15-3-runner.json#L94) · 原批 3

- 设计 [模块 8.7](10-modules.md#L617)，[读](../../tasks/p15-3-runner.json#L106) `runner-12-2`、`runner-10`。R-94。
- 卡约 有实际工作时持有系统防睡请求，任务退出或进程终止后释放。拒绝 主程序退出后辅助进程继续阻止睡眠。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 7 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) RUN-11。片 drive-3。功能点名 —，例名反查 —，场景 —。

**保留理由**　开开关关几次以后留下两个子进程，或该停的没停。用 `missing_helper_only_leaves_a_line` 锁住“跑三步”的实际结果。与 `keep_awake_off_starts_nothing` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 主程序退出后辅助进程继续阻止睡眠 仍能过，重开此卡断言与实跑证据。

- 等 P15-R11。隐式等 P15-G07、P15-X15。解锁 P15-C45、P15-X17。
- [上游](../../tasks/p15-3-runner.json#L143) `三个系统自带的，起一个子进程就行，跟着我们一起没`、`used` ← P15-R11、`session_is_idle` ← P15-R14。直接使用者 P15-C45、P15-X15。
- 写集 owns `crates/agent-runner/src/drive/os_power.rs`。edits `crates/agent-runner/src/drive/pass.rs`。tests `crates/agent-runner/tests/runner/sleep.rs`、`crates/agent-cli/tests/runner/os_keep_awake.rs`。[change](../../tasks/p15-3-runner.json#L147) 1 项，[write](../../tasks/p15-3-runner.json#L149) 1 项。
- 整卡附项 [benign](../../tasks/p15-3-runner.json#L139) 1、[evidence](../../tasks/p15-3-runner.json#L140) 1。[挑战 2](../../tasks/_p15-challenges.json#L399)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-runner.json#L151) 1=1,4、2=2,3、3=5、4=6,7。[点名](../../tasks/p15-3-runner.json#L107) 1 `keeps_awake_only_while_working`、2 `background_build_keeps_awake_on_mains`、3 `closed_after_a_day_lets_the_machine_sleep`、4 `keep_awake_off_starts_nothing`、5 `missing_helper_only_leaves_a_line`、6 `real_helper_goes_away_with_us`、7 `the_system_lists_our_request`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test runner sleep:: && cargo nextest run -p agent-cli --test runner os_keep_awake::`。绿 同命令。

### P15-R29

**断网和厂商故障** · 批 3 · 无 kind · M · 68 轮 · 控复 · [原件 L157](../../tasks/p15-3-runner.json#L157) · 原批 3

- 设计 [模块 8.7](10-modules.md#L617)，[读](../../tasks/p15-3-runner.json#L169) `runner-12-3`、`runner-6-5`、`runner-5-2`。R-95 到 R-97、R-152。外部 agent 连不上它那家（connect.md C-232）。
- 卡约 断网不耗尝试，本地模型继续工作，恢复后续原会话，认证错误立即失败。拒绝 一家厂商异常即暂停所有本地任务。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 14 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) RUN-11。片 timer-3-2。功能点名 01.5，例名反查 01.5，场景 —。

**保留理由**　探的时刻、说一次、24 小时是凑出来的，换个断法就多说一句或早报失败。用 `cut_while_offline` 锁住“重开”的实际结果。与 `one_provider_down_is_not_offline` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 一家厂商异常即暂停所有本地任务 仍能过，重开此卡断言与实跑证据。

- 等 P15-C49、P15-R27。隐式等 P15-G07、P15-X51。解锁 P15-X17。
- [上游](../../tasks/p15-3-runner.json#L232) `room` ← P15-M08、`target` ← P15-G02、`again` ← P15-R27、`park` ← P15-R11、`ended` ← P15-C28、`cuts` ← P15-C49、`notify::local` ← P15-G04。直接使用者 —。
- 写集 owns `crates/agent-runner/src/drive/offline.rs`。edits `crates/agent-runner/src/drive/worker.rs`、`crates/agent-runner/src/drive/admit.rs`、`crates/agent-runner/src/drive/plan.rs`、`crates/agent-runner/src/drive/judge.rs`。tests `crates/agent-runner/tests/runner/offline.rs`。[change](../../tasks/p15-3-runner.json#L240) 4 项，[write](../../tasks/p15-3-runner.json#L245) 1 项。
- 整卡附项 [benign](../../tasks/p15-3-runner.json#L229) 4。[挑战 5](../../tasks/_p15-challenges.json#L400)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-runner.json#L247) 1=2,3、2=1,6,7、3=4,5、4=8,9,14、5=10、6=11,12,13。[点名](../../tasks/p15-3-runner.json#L170) 1 `one_hour_offline_costs_no_try`、2 `probe_sends_no_key`、3 `one_provider_down_is_not_offline`、4 `local_model_works_offline`、5 `ten_minutes_offline_tells_you_once`、6 `flapping_network_still_finishes`、7 `cut_while_offline`、8 `half_hour_outage_costs_no_try`、9 `day_long_outage_is_reported`、10 `outage_does_not_use_up_new_ways`、11 `offline_hour_costs_claude_no_try`、12 `a_wrong_key_is_not_waited_for`、13 `cut_while_claude_waits`、14 `bad_request_still_fails_at_once` ✓。
- —。红 `cargo nextest run -p agent-runner --features testkit --test runner offline::`。绿 同命令。

### P15-R43

**办完就退。几点醒、为什么不能停** · 批 3 · 无 kind · M · 68 轮 · 控复 · [原件 L6](../../tasks/p15-3-runner.json#L6) · 原批 3

- 设计 [模块 8.5](10-modules.md#L582)，[读](../../tasks/p15-3-runner.json#L18) `runner-13`、`runner-5-1`、`gateway-1-1`、`gateway-2-5`、`00-16`。R-170、R-171。gateway.md S-145、S-146。
- 卡约 单次运行先扫描拉取并完成已开备份，再向管理器报告真实唤醒时间。拒绝 把等待人答复当作活跃工作导致永不退出。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 11 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) RUN-01、RUN-09。片 care-3。功能点名 —，例名反查 —，场景 —。

**保留理由**　定时叫的和一直开着的，做出来的东西不一样。用 `cut_during_once_goes_on_next_time` 锁住“强行断电。再 Until::Once 跑一次”的实际结果。与 `once_does_not_wait_for_people_or_the_outside` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 把等待人答复当作活跃工作导致永不退出 仍能过，重开此卡断言与实跑证据。

- 等 P15-R19、P15-R21、P15-S07、P15-S09、P15-W07、P15-W10、P15-W13。隐式等 P15-G07、P15-X45。解锁 P15-X17、P15-X30。
- [上游](../../tasks/p15-3-runner.json#L70) `others` ← P15-R19、`drain` ← P15-R21、`busy` ← P15-R46、`outside` ← P15-W07、`watching` ← P15-W21、`status` ← P15-S07、`run` ← P15-S04。直接使用者 P15-W25。
- 写集 edits `crates/agent-runner/src/runner.rs`、`crates/agent-runner/src/drive/idle.rs`、`crates/agent-runner/src/drive/pass.rs`、`crates/agent-runner/src/ops/status.rs`、`crates/agent-cli/src/cmd/gateway.rs`、`docs/protocol/server.md`。tests `crates/agent-runner/tests/runner/once.rs`、`crates/agent-cli/tests/runner/cmd_gateway_once.rs`。[change](../../tasks/p15-3-runner.json#L78) 6 项，[write](../../tasks/p15-3-runner.json#L85) 0 项。
- 整卡附项 [benign](../../tasks/p15-3-runner.json#L66) 3、[evidence](../../tasks/p15-3-runner.json#L67) 1。[挑战 3](../../tasks/_p15-challenges.json#L414)。外环[主责 / by](goal-outer.md) 0 / 3。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-runner.json#L86) 1=6、2=7,8、3=1,2,4,5、4=3、5=11,9,10。[点名](../../tasks/p15-3-runner.json#L19) 1 `once_does_what_is_due_then_leaves`、2 `once_pulls_and_scans_before_it_leaves`、3 `once_finishes_the_backup_it_started`、4 `once_does_not_wait_for_people_or_the_outside`、5 `cut_during_once_goes_on_next_time`、6 `next_wake_is_the_real_moment`、7 `holding_names_each_reason_in_order`、8 `a_clock_or_a_question_does_not_hold_the_machine`、9 `once_from_the_command_line_says_when_to_come_back`、10 `once_next_to_a_running_gateway_is_quiet`、11 `status_tells_an_outside_manager_when_to_wake_it`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test runner once:: && cargo nextest run -p agent-cli --test runner cmd_gateway_once::`。绿 同命令。

### P15-R35

**钱紧时省着花的接线** · 批 4 · 无 kind · M · 79 轮 · 控复 · [原件 L6](../../tasks/p15-4-runner.json#L6) · 原批 4

- 设计 [模块 8.5](10-modules.md#L582)，[读](../../tasks/p15-4-runner.json#L18) `runner-5-4`、`ledger-6`、`runner-5-2`、`runner-6-6`、`flow-8-1`。R-147。R-144 的清单加上 outbox、inbound。
- 卡约 额度紧张时先保必要步骤，仅替换默认模型，次日预算恢复后取消临时限速。拒绝 一次紧张就永久修改用户默认模型。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 12 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) BUD-08、RUN-03。片 think-4。功能点名 —，例名反查 —，场景 —。

**保留理由**　只对 82% 那一个数对，正好 80%、跨过去再加额度、重新给一份以后就错。用 `cut_around_the_patch_and_start` 锁住“派 b 的那次提交，①提交前（db.commit.before）断电。②提交后（db.commit.after）断电。各自重开再派”的实际结果。与 `small_model_only_replaces_the_default` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 一次紧张就永久修改用户默认模型 仍能过，重开此卡断言与实跑证据。

- 等 P15-F25、P15-L22、P15-M23、P15-R32。隐式等 P15-G08。解锁 P15-S46、P15-X21。
- [上游](../../tasks/p15-4-runner.json#L74) `thrift` ← P15-L22、`left` ← P15-L03、`patch` ← P15-F25、`policy` ← P15-M23、`swap` ← P15-R32。直接使用者 —。
- 写集 edits `crates/agent-runner/src/drive/pass.rs`、`crates/agent-runner/src/drive/admit.rs`、`crates/agent-runner/src/tools/ext.rs`、`crates/agent-runner/src/task/scrub.rs`。tests `crates/agent-runner/tests/runner/drive_thrift.rs`。[change](../../tasks/p15-4-runner.json#L80) 4 项，[write](../../tasks/p15-4-runner.json#L85) 0 项。
- 整卡附项 [benign](../../tasks/p15-4-runner.json#L70) 3、[evidence](../../tasks/p15-4-runner.json#L71) 1。[挑战 3](../../tasks/_p15-challenges.json#L406)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-runner.json#L86) 1=3,8、2=2,1、3=6,5、4=7,10、5=4,12,9、6=11。[点名](../../tasks/p15-4-runner.json#L19) 1 `optional_step_is_skipped_when_not_urgent`、2 `optional_step_waits_for_required_ones`、3 `parallel_is_halved_when_tight`、4 `running_sessions_are_told_once`、5 `reason_is_written_down`、6 `small_model_only_replaces_the_default`、7 `failed_step_gets_no_extra_retry_when_tight`、8 `below_the_line_nothing_is_patched` ✓、9 `seventieth_day_still_uses_the_usual_model`、10 `cut_around_the_patch_and_start`、11 `scrub_also_cleans_the_outbox`、12 `each_kind_that_runs_low_is_said_once`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test runner drive_thrift::`。绿 同命令。

### P15-R40

**项目搬走了，任务跟着走** · 批 4 · 无 kind · S · 74 轮 · 组定控复 · [原件 L94](../../tasks/p15-4-runner.json#L94) · 原批 4

- 设计 [模块 8.4](10-modules.md#L566)，[读](../../tasks/p15-4-runner.json#L106) `runner-5-4`、`runner-2-4`、`runner-6-2`、`runner-12-1`、`memory-7-1`。R-158 的 task::rebase，旧目录下的任务全换到新目录，在跑的停在安全点、换了目录再接着做。
- 卡约 项目迁移在安全点切换在途任务，完成后重做仍使用新根，邻近项目不变。拒绝 字符串前缀替换误改同名前缀的其他项目。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 5 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) RUN-08。片 memory-4。功能点名 —，例名反查 —，场景 —。

**保留理由**　按字头比目录，/a/bc 也跟着搬，或带斜杠、大小写不同的漏了。用 `crash_around_the_move` 锁住“rebase 那次提交前、提交后各断电一次，重开”的实际结果。与 `other_projects_are_not_touched` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 字符串前缀替换误改同名前缀的其他项目 仍能过，重开此卡断言与实跑证据。

- 等 P15-R12、P15-R27。隐式等 P15-G08。解锁 P15-N12、P15-X21、P15-X30。
- [上游](../../tasks/p15-4-runner.json#L134) `again` ← P15-R27、`rebuild` ← P15-R03、`claims` ← P15-R12、`moved` ← P15-G02。直接使用者 P15-N12。
- 写集 owns `crates/agent-runner/src/task/rebase.rs`。edits `crates/agent-runner/src/drive/pass.rs`。tests `crates/agent-runner/tests/runner/task_rebase.rs`。[change](../../tasks/p15-4-runner.json#L139) 1 项，[write](../../tasks/p15-4-runner.json#L141) 1 项。
- 整卡附项 [benign](../../tasks/p15-4-runner.json#L131) 1。[挑战 4](../../tasks/_p15-challenges.json#L411)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-runner.json#L143) 1=1,3、2=2、3=5、4=4。[点名](../../tasks/p15-4-runner.json#L107) 1 `moved_project_continues_where_it_was`、2 `running_step_moves_at_a_safe_point`、3 `finished_task_follows_the_move_then_resumes`、4 `crash_around_the_move`、5 `other_projects_are_not_touched`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test runner task_rebase::`。绿 同命令。
