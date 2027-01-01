# auto · 24 张主记录

[首页](goal.md) · [字段规则与全卡索引](goal-index.md) · [执行模板](goal-execute.md) · [依赖](goal-schedule.md) · [专题](goal-graph.md)

取 c5a21d0。条目中的“验收差异”是审议编号，纠正文义优先沿用原例，提议增量未生效。按原文件内 cases 从 1 开始，施工一栏左边为步骤，右边为用例位置，✓ 为原 expect: pass。点原件看完整输入和步骤，不以转述重写期望。

### P15-W01

**等待，开和关** · 批 1 · 无 kind · M · 13 轮 · 定控复 · [原件 L6](../../tasks/p15-1-auto.json#L6) · P15-G04 前定边界，批 1 验

- 设计 [模块 16.1](10-modules.md#L1422)，[读](../../tasks/p15-1-auto.json#L18) `auto-8-2`、`auto-8-3`、`flow-5-5`、`00-6`、`ledger-7-1`。W-56 里 wait、human、缺材料、conn 几行（含记 held），W-57（④ 找早到的归 P15-W02）、59、109。conns。
- 卡约 旧步骤重建等待后核对来源和代次，只有授权方能关闭批准等待。拒绝 用旧回调或其他会话回答释放新等待。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 12 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) WAIT-02、WAIT-03。片 books-1。功能点名 18.2，例名反查 18.2，场景 —。

**只补验收**　原约　等待的开启和关闭需与后续认账分开。建议补入 cases 和对应施工组。在现有测试文件里加重复打开、完成先到及取消竞争，保留单一胜者。理由与反例　重建等待键会让旧回执唤醒新订单。
**验收差异**　`review_w01_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。原任务开同一等待两次，结束与取消交错，只有一个生效终态，无双继续。另一订单同内容不同键仍可独立等待。取证 `crates/agent-runner/tests/auto/wait.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-F11、P15-R03。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-C33、P15-L07、P15-W21、P15-X06。
- [上游](../../tasks/p15-1-auto.json#L73) `open_wait` ← P15-F11、`apply` ← P15-R03、`WaitSpec` ← P15-G04、`rusqlite`。直接使用者 P15-W21、P15-L07、P15-C33、P15-W02、P15-C43。
- 写集 owns `crates/agent-runner/src/wait/store.rs`。tests `crates/agent-runner/tests/auto/wait.rs`、`crates/agent-runner/tests/auto/crash_wait.rs`。[change](../../tasks/p15-1-auto.json#L78) 0 项，[write](../../tasks/p15-1-auto.json#L79) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-auto.json#L70) 1。[挑战 4](../../tasks/_p15-challenges.json#L525)。外环[主责 / by](goal-outer.md) 0 / 8。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-auto.json#L81) 1=1,2、2=3,5、3=7,6、4=8,9、5=4,10、6=11,12。[点名](../../tasks/p15-1-auto.json#L19) 1 `open_again_returns_the_same_wait`、2 `rejected_open_leaves_no_row_and_opens_later`、3 `overdue_wait_closes_at_open`、4 `ask_wait_voids_its_ask_only_when_not_answered`、5 `late_close_marks_the_row_dropped`、6 `only_you_close_an_approval`、7 `keys_carry_their_source`、8 `human_and_material_steps_ask_and_hold_seven_days`、9 `conn_login_releases_blocked_step`、10 `readded_step_opens_new_wait`、11 `answer_after_restart_works`、12 `cut_around_open_opens_exactly_once`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test auto wait:: crash_wait::`。绿 同命令。

### P15-W21

**等待，到点和认账** · 批 1 · 无 kind · L · 14 轮 · 定控复 · [原件 L89](../../tasks/p15-1-auto.json#L89) · P15-G04 前定边界，批 1 验

- 设计 [模块 16.1](10-modules.md#L1422)，[读](../../tasks/p15-1-auto.json#L101) `auto-8-2`、`auto-8-3`、`flow-5-5`、`00-6`、`ledger-7-1`。W-56 里 answer、time、budget 几行，W-107。W-59 里谁先提交谁算。W-62（含 shift）、64、110，W-108 里 sweep 那一半（“先找一遍”归 P15-W02）。发布硬门在这里只证到“没有要开的会话、账上没动”，整机版在集成卡。
- 卡约 回答、超时和取消并发后仅首个提交生效，重启无重复唤醒。拒绝 按扫描时旧状态覆盖已经提交的回答。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 17 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) WAIT-02、WAIT-03。片 books-1。功能点名 18.2、18.3，例名反查 18.2、18.3，场景 —。

**只补验收**　原约　定时到期和认账可能与真实回音同到。建议补入 cases 和对应施工组。补同一订单的到期和回执双序，在事务两侧重启，检查接手记录。理由与反例　回音被吞或一件事跑两遍。
**验收差异**　`review_w21_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。分别先到期与先回执，各重送一次，按原胜者规则仅推进一次，等待时不占执行位。另一订单正常唤醒。取证 `crates/agent-runner/tests/auto/wait_due.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-W01。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-L09、P15-R14、P15-R17、P15-R20、P15-W02、P15-X06。
- [上游](../../tasks/p15-1-auto.json#L176) `open` ← P15-W01、`close_wait` ← P15-F11、`Faults` ← P15-G04、`Choices` ← P15-G03。直接使用者 P15-L09、P15-R42、P15-R30、P15-R43。
- 写集 edits `crates/agent-runner/src/wait/store.rs`、`crates/agent-runner/tests/auto/crash_wait.rs`。tests `crates/agent-runner/tests/auto/wait_due.rs`。[change](../../tasks/p15-1-auto.json#L181) 3 项，[write](../../tasks/p15-1-auto.json#L185) 0 项。
- 整卡附项 [benign](../../tasks/p15-1-auto.json#L173) 2。[挑战 4](../../tasks/_p15-challenges.json#L543)。外环[主责 / by](goal-outer.md) 0 / 12。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-auto.json#L186) 1=9,13,10,1,2、2=3,4,5、3=6,7,8、4=11,12、5=15,14、6=16,17。[点名](../../tasks/p15-1-auto.json#L102) 1 `callback_and_timeout_first_commit_wins`、2 `timeout_first_voids_your_ask`、3 `answer_need_hangs_on_the_oldest_question`、4 `answer_need_hangs_on_a_service_question`、5 `answer_already_given_closes_wait_at_once`、6 `time_need_fires_as_arrived`、7 `budget_blocked_has_one_ask`、8 `model_says_budget_becomes_ask`、9 `sweep_returns_the_earliest_due`、10 `paused_run_keeps_callback`、11 `shift_moves_only_the_default_holds`、12 `pause_and_resume_moves_default_waits`、13 `sweep_leaves_feed_and_file_waits_to_watch`、14 `idle_hour_costs_nothing`、15 `open_callback_wait_keeps_gateway_alive`、16 `cut_around_close_ends_once`、17 `random_open_callback_timeout_cancel_restart`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test auto wait_due:: crash_wait::`。绿 同命令。

### P15-W03

**流程文件读成图** · 批 2B · 无 kind · L · 38 轮 · 扩选替删组定控复 · [原件 L6](../../tasks/p15-2b-auto.json#L6) · P15-G03 前定边界，批 2B 验

- 设计 [模块 16.4](10-modules.md#L1481)，[读](../../tasks/p15-2b-auto.json#L18) `auto-9-1`、`auto-9-2`、`auto-12`、`flow-2-1`、`flow-2-3`。W-67–70、91、93。W-127 里流程文件那半。base.md B-288 里流程那张表。
- 卡约 流程文件编译后保留末步排除检查与默认参数，非法输入在启动前报告路径。拒绝 只在解析时读取禁止条款，图中丢失最终检查。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 23 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) WF-01。片 timer-2B。功能点名 19.1，例名反查 19.1、19.5，场景 —。

**另审增量**　原约　switches_can_be_off_for_one_flow 只设置失败后换做法的次数。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。若采用受审流程，定义文件只能请求比宿主更窄的范围，并保留原有角色、禁项、默认参数和强制检查。不要把 switches 或某个模板名复用为锁图标志。理由与反例　同一套次数可用于静态和动态流程，旧文件不能因升级突然失去功能。
**验收差异**　`review_w03_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。原 TOML 和 JSON 零改动同图。新约束在两种格式等义，不支持的声明指出字段位置，试图放宽宿主上限不能生效。取证 `crates/agent-runner/tests/auto/flow_read.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-F03、P15-F06。隐式等 P15-G06。解锁 P15-D34、P15-W04、P15-X13。
- [上游](../../tasks/p15-2b-auto.json#L118) `read` ← P15-F03、`check` ← P15-F06、`CheckSpec` ← P15-G03、`limits` ← P15-E34、`CLASSES` ← P15-P01、`toml`。直接使用者 P15-W04、P15-D34、P15-W05、P15-W17、P15-W19。
- 写集 owns `crates/agent-runner/src/flow_file/read.rs`、`crates/agent-runner/src/flow_file/compile.rs`。tests `crates/agent-runner/tests/auto/flow_read.rs`。fixtures `tests/data/keys/flow.toml`。[change](../../tasks/p15-2b-auto.json#L125) 0 项，[write](../../tasks/p15-2b-auto.json#L126) 2 项。
- 整卡附项 [benign](../../tasks/p15-2b-auto.json#L114) 3。[挑战 4](../../tasks/_p15-challenges.json#L527)。外环[主责 / by](goal-outer.md) 0 / 4。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-auto.json#L129) 1=21、2=7,8,10,18,19,22、3=3,4,5,6,1、4=13,14,15,16,9、5=11,17,12、6=20,23、7=2。[点名](../../tasks/p15-2b-auto.json#L19) 1 `three_examples_compile`、2 `every_flow_key_has_a_reader`、3 `one_step_flow_ok`、4 `deliver_checks_the_files_are_there`、5 `any_written_check_means_no_auto_done`、6 `a_flow_that_rules_something_out_is_checked_at_the_end`、7 `shorthand_fields_go_where_they_belong`、8 `durations_become_milliseconds`、9 `bad_duration_is_reported`、10 `flow_defaults_stay_below_the_step`、11 `prepare_keys_only_in_defaults`、12 `model_names_and_aliases_pass_through`、13 `error_has_line_number`、14 `all_problems_are_listed_at_once`、15 `error_inside_a_body_points_to_its_line`、16 `error_without_a_line_is_path_only`、17 `retries_are_built_into_steps_not_edges`、18 `toml_and_json_same_graph`、19 `yaml_is_named_once`、20 `from_run_roundtrip`、21 `newer_format_says_upgrade`、22 `every_old_format_same_graph`、23 `switches_can_be_off_for_one_flow`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test auto flow_read::`。绿 同命令。

### P15-W04

**流程的版本** · 批 2B · 无 kind · L · 39 轮 · 扩选替删组定控复 · [原件 L138](../../tasks/p15-2b-auto.json#L138) · P15-G03 前定边界，批 2B 验

- 设计 [模块 16.4](10-modules.md#L1481)，[读](../../tasks/p15-2b-auto.json#L150) `auto-11-1`、`auto-11-2`、`ledger-10`、`runner-4`、`flow-2-1`。W-80 里的 publish，先只查图和子流程。W-81–88（W-82、84 里规则那半归 P15-W17）。照流程建任务以前过 flow.md F-119（runner.md R-32）。
- 卡约 发布按内容换版，等待中的旧任务续跑原角色和检查，断电后无半发布版本。拒绝 恢复时按流程名读最新草稿替代固定版本。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 28 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) WF-03、WF-04。片 timer-2B。功能点名 19.3、19.4、19.5，例名反查 19.3、19.4，场景 —。

**另审增量**　原约　child_version_pinned、v1_waiting_while_v2_published 原例要求覆盖发布版本及在途隔离。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。受审版本将约束和递归子流程解析结果纳入身份比较。执行流遇到依赖缺失先停，不得借旧审批换未经审定的依赖。权限撤销仍用最新值。理由与反例　只比原文或流程名字会把相同源码对应的不同受审对象混为一份。
**验收差异**　`review_w04_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。原文未改但允许范围、子版本或实现绑定变动，需重审且旧任务不迁移。旧依赖缺失时不调替代实现，找回原依赖后原等待可继续。取证 `crates/agent-runner/tests/auto/flow_store.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-B47、P15-F24、P15-L12、P15-R24、P15-W03。隐式等 P15-G06、P15-X10、P15-X12。解锁 P15-A21、P15-A23、P15-D13、P15-N21、P15-R33、P15-W15、P15-X13、P15-X17、P15-X21、P15-X28、P15-X42。
- [上游](../../tasks/p15-2b-auto.json#L269) `compile` ← P15-W03、`fill` ← P15-F24、`task::outs` ← P15-B47、`stop::set` ← P15-L12、`App` ← P15-B12、`ask` ← P15-L07。直接使用者 P15-M39、P15-R33、P15-A21、P15-W17、P15-N21。
- 写集 owns `crates/agent-runner/src/flow_file/store.rs`。edits `crates/agent-runner/src/task/create.rs`。tests `crates/agent-runner/tests/auto/flow_store.rs`、`crates/agent-runner/tests/auto/crash_flow.rs`、`crates/agent-cli/tests/auto/task_run_flow.rs`。[change](../../tasks/p15-2b-auto.json#L276) 1 项，[write](../../tasks/p15-2b-auto.json#L278) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-auto.json#L266) 4。[挑战 5](../../tasks/_p15-challenges.json#L528)。外环[主责 / by](goal-outer.md) 0 / 34。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-auto.json#L280) 1=1,2,11,10,4、2=5,22,7、3=6,8,9,12,25、4=16,17,18,15,3、5=19,28,26,27、6=13,14,23,24、7=20,21。[点名](../../tasks/p15-2b-auto.json#L151) 1 `publish_makes_a_version_only_when_content_changes`、2 `check_errors_block_publish`、3 `broken_flow_from_a_pack_starts_nothing`、4 `publish_knows_what_a_pack_tool_returns`、5 `child_version_pinned`、6 `wrong_inputs_start_nothing`、7 `rollback_only_new_runs`、8 `v1_waiting_while_v2_published`、9 `publish_does_not_touch_running`、10 `publish_grants_nothing`、11 `your_nod_on_a_session_version_is_recorded`、12 `each_step_prepares_fresh_on_the_pinned_config`、13 `disable_by_you_stops_running_at_the_safe_point`、14 `disable_from_a_session_only_blocks_new_ones`、15 `unpublished_edits_still_run_the_published_one`、16 `builtin_changed_after_upgrade_publishes_next`、17 `rollback_of_a_pack_flow_sticks`、18 `broken_update_keeps_old_version_and_says_once`、19 `project_flow_names_carry_the_project`、20 `missing_version_is_asked_about_once`、21 `missing_version_can_switch_or_stop`、22 `publish_cut_is_all_or_nothing`、23 `disable_cut_never_leaves_it_runnable`、24 `cut_between_stop_and_disable_heals_on_enable`、25 `running_a_file_directly_uses_that_file`、26 `pack_update_does_not_touch_a_running_flow`、27 `turned_off_pack_takes_its_flows_along`、28 `pack_flow_keeps_its_own_role`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test auto flow_store:: crash_flow:: && cargo nextest run -p agent-cli --test auto task_run_flow::`。绿 同命令。

### P15-W02

**等外面的事。看在等什么** · 批 3 · 无 kind · L · 60 轮 · 定控复 · [原件 L6](../../tasks/p15-3-auto.json#L6) · 原批 3

- 设计 [模块 16.1](10-modules.md#L1422)，[读](../../tasks/p15-3-auto.json#L18) `auto-8-1`、`auto-8-2`、`auto-8-3`、`flow-5-5`、`00-8`。W-55、58、61、63、65、66、123，connect.md C-26 里 submit 说明那一句。W-57 ④ 和 W-108 里先找早到的。W-60 里算网址、验 mac、取键。wait::view 填上以后，任务视图和 task show 自己就印出来。
- 卡约 签名回调唤醒当前轮等待后重新核钱与权限，旧轮回调不得放行。拒绝 凭上轮相同键或等待前授权执行已撤权发送。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 30 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) WAIT-01、WAIT-02、WAIT-03、TRG-04。片 timer-3-1。功能点名 18.1、18.2、18.3，例名反查 18.1、18.2、18.3，场景 —。

**只补验收**　原约　签名回调按等待轮次接收，继续前须重核条件。建议补入 cases 和对应施工组。将 same_key_next_round_needs_new_event 和权限变化组合，分开断言接收事件与允许继续执行。理由与反例　有效签名代表来源，不代替本轮业务权限。
**验收差异**　`review_w02_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。旧轮事件零唤醒，新轮事件有效但撤权时后续外发零。恢复有效权限后按原等待状态继续一次，重放不能多做。取证 `crates/agent-runner/tests/auto/wait_on.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-C09、P15-C51、P15-C52、P15-R17、P15-R24、P15-W21。隐式等 P15-G07。解锁 P15-D13、P15-W09、P15-W10、P15-W16、P15-X17、P15-X21。
- [上游](../../tasks/p15-3-auto.json#L146) `open` ← P15-W01、`action::behind` ← P15-C52、`connect::takes` ← P15-C51、`named` ← P15-G07、`eval` ← P15-F04、`shape::material` ← P15-M05、`run_executor_suite` ← P15-D26、`hmac`。直接使用者 P15-W09、P15-W10、P15-W15。
- 写集 owns `crates/agent-runner/src/wait/on.rs`、`crates/agent-runner/src/wait/view.rs`。edits `crates/agent-runner/src/wait/store.rs`、`crates/agent-runner/tests/auto/crash_wait.rs`、`crates/agent-runner/src/tools/submit.rs`、`crates/agent-runner/src/exec/session.rs`。tests `crates/agent-runner/tests/auto/wait_on.rs`、`crates/agent-cli/tests/auto/task_show_waits.rs`。[change](../../tasks/p15-3-auto.json#L155) 5 项，[write](../../tasks/p15-3-auto.json#L161) 2 项。
- 整卡附项 [benign](../../tasks/p15-3-auto.json#L142) 3、[evidence](../../tasks/p15-3-auto.json#L143) 1。[挑战 6](../../tasks/_p15-challenges.json#L526)。外环[主责 / by](goal-outer.md) 0 / 12。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-auto.json#L164) 1=4,5,6,7,8,9、2=26,27,28,10,24、3=30,29、4=11,12,13,23、5=16,22、6=18,17,21,25、7=20,19、8=1,2,3,14,15。[点名](../../tasks/p15-3-auto.json#L19) 1 `view_lists_every_open_wait`、2 `view_covers_stops_that_are_not_waits`、3 `task_show_says_what_each_step_waits_for`、4 `callback_url_carries_a_mac`、5 `callback_ext_passes_contract_suite`、6 `wrong_mac_cannot_wake`、7 `callback_key_from_query`、8 `rerunnable_step_without_key_warns`、9 `keyed_or_once_only_callback_has_no_warning`、10 `old_round_callback_does_not_match`、11 `file_wait_counts_files_since_the_run_started`、12 `material_file_arrives_and_system_answers`、13 `system_never_answers_other_asks`、14 `woken_step_passes_the_gates_again`、15 `woken_step_sees_the_latest_grant_and_money`、16 `resume_message_says_what_happened`、17 `step_waits_for_a_reply_and_goes_on_in_the_same_chat`、18 `waiting_for_something_that_cannot_come_is_refused`、19 `old_things_are_not_an_early_reply`、20 `own_question_is_not_the_answer`、21 `no_reply_by_the_deadline_wakes_the_step`、22 `resume_content_is_marked_external`、23 `cut_around_system_answer_answers_once`、24 `cut_while_opening_still_finds_the_early_one`、25 `cut_after_submit_still_gets_the_reply`、26 `early_and_overdue_waits_close_at_open`、27 `parallel_waits_same_key_out_of_order`、28 `same_key_next_round_needs_new_event`、29 `reply_before_deadline_seen_after_wake_is_arrived`、30 `event_wait_takes_early_and_late_events`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test auto wait_on:: crash_wait:: && cargo nextest run -p agent-cli --test auto task_show_waits::`。绿 同命令。

### P15-W05

**规则的格式** · 批 3 · 无 kind · M · 60 轮 · 选删定控复 · [原件 L174](../../tasks/p15-3-auto.json#L174) · 原批 3

- 设计 [模块 16.2](10-modules.md#L1439)，[读](../../tasks/p15-3-auto.json#L186) `auto-1`、`auto-2`、`flow-3`、`auto-9-1`、`00-5`。W-1–4、102、115、127（规则那半）、138 的写法、139。
- 卡约 从规则解析到目标填充，事件正文只能作为数据，错误定位到字段。拒绝 二次展开事件文本，使其改选流程。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 20 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) TRG-01、TRG-06。片 timer-3-1。功能点名 11.5，例名反查 11.5，场景 —。

**保留理由**　用 `feed_or_field_that_is_not_there_is_refused` 锁住“五条规则各读一次，feed 写 github/prs。写 github/pr:o/r。写 github/prs:o/r。google/gmail_inbox 的 if 点 inputs.event.body.thread。crm/deals 的点 inputs.event.body.owner”的实际结果。与 `water_reminder_is_three_keys` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 二次展开事件文本，使其改选流程 仍能过，重开此卡断言与实跑证据。

- 等 P15-F04。隐式等 P15-G07。解锁 P15-W06、P15-W15、P15-X17。
- [上游](../../tasks/p15-3-auto.json#L273) `render` ← P15-F04、`refs` ← P15-F04、`material` ← P15-M05、`CLASSES` ← P15-P01、`compile` ← P15-W03、`jiff`。直接使用者 P15-W06、P15-W07、P15-W13。
- 写集 owns `crates/agent-runner/src/trigger/rule.rs`。tests `crates/agent-runner/tests/auto/trigger_rule.rs`。[change](../../tasks/p15-3-auto.json#L280) 0 项，[write](../../tasks/p15-3-auto.json#L281) 1 项。
- 整卡附项 [benign](../../tasks/p15-3-auto.json#L270) 6。[挑战 3](../../tasks/_p15-challenges.json#L529)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-auto.json#L283) 1=1,3,4、2=12,9,10,19,13、3=5,8,2、4=6,7、5=14,17,18,15,16、6=20。组外 11。[点名](../../tasks/p15-3-auto.json#L187) 1 `every_when_parses`、2 `feed_or_field_that_is_not_there_is_refused`、3 `water_reminder_is_three_keys`、4 `all_other_keys_are_known_and_typos_are_not`、5 `event_cannot_pick_flow`、6 `event_content_goes_in_as_data`、7 `filled_in_text_is_not_a_template_again`、8 `template_roots_are_only_inputs`、9 `shortest_interval_is_one_minute`、10 `min_every_in_config_lowers_the_floor`、11 `loop_can_wait_seconds` ✓、12 `all_problems_at_once`、13 `unknown_kind_in_never_is_named`、14 `end_when_path_must_be_in_out`、15 `agent_goal_rule_must_say_how_to_measure`、16 `your_own_goal_rule_needs_no_check`、17 `goal_without_end_when_needs_no_out`、18 `flow_rule_checks_the_flows_output`、19 `if_goes_only_on_event_like_whens`、20 `schedule_plus_events_without_look_is_mentioned`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test auto trigger_rule::`。绿 同命令。

### P15-W06

**时间** · 批 3 · 无 kind · L · 61 轮 · 定控复 · [原件 L291](../../tasks/p15-3-auto.json#L291) · 原批 3

- 设计 [模块 16.3](10-modules.md#L1468)，[读](../../tasks/p15-3-auto.json#L303) `auto-2`、`auto-1`。W-5–13，向量由写卡人给。
- 卡约 跨夏令时对照预览和实际时隙，跳过不存在的本地时刻，重叠只取首次。拒绝 按固定秒数推进本地日程导致秋季重复。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 18 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) TRG-01。片 timer-3-1。功能点名 11.1，例名反查 11.1，场景 —。

**保留理由**　用 `unsupported_cron_syntax_is_named` 锁住“各登记一次”的实际结果。与 `wed_is_not_w` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 按固定秒数推进本地日程导致秋季重复 仍能过，重开此卡断言与实跑证据。

- 等 P15-W05。隐式等 P15-G07。解锁 P15-W07、P15-W15、P15-X17。
- [上游](../../tasks/p15-3-auto.json#L382) `croner`、`jiff`、`TimeWhen` ← P15-W05、`Clock`。直接使用者 P15-W07、P15-W13、P15-W24、P15-W15。
- 写集 owns `crates/agent-runner/src/trigger/time.rs`。edits `crates/agent-runner/src/trigger/rule.rs`。tests `crates/agent-runner/tests/auto/trigger_time.rs`。[change](../../tasks/p15-3-auto.json#L387) 1 项，[write](../../tasks/p15-3-auto.json#L389) 1 项。
- 整卡附项 [benign](../../tasks/p15-3-auto.json#L379) 2。[挑战 3](../../tasks/_p15-challenges.json#L530)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-auto.json#L391) 1=4,3、2=8,7,6,5,9、3=1,2、4=10,11,18、5=12、6=13、7=14,15,16,17。[点名](../../tasks/p15-3-auto.json#L304) 1 `ny_spring_0230_skipped`、2 `ny_fall_0130_first_only`、3 `every_24h_ignores_dst`、4 `every_counts_from_its_grid`、5 `union_of_day_fields`、6 `sunday_is_0_and_7`、7 `wed_is_not_w`、8 `unsupported_cron_syntax_is_named`、9 `feb_30_rejected`、10 `at_in_gap_overlap_and_past`、11 `zone_name_is_checked_and_frozen`、12 `active_across_midnight`、13 `preview_shows_local_utc_and_hint`、14 `clock_back_one_hour_no_repeat`、15 `clock_was_2030_recovers`、16 `pace_rewinds_to_at_most_max_away`、17 `rewind_of_ten_seconds_triggers_recompute`、18 `no_local_zone_must_be_written`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test auto trigger_time::`。绿 同命令。

### P15-W07

**到点、开工、收尾** · 批 3 · 无 kind · L · 62 轮 · 选删定控复 · [原件 L400](../../tasks/p15-3-auto.json#L400) · 另审，若采纳在原批骨架前定兼容面，批 3

- 设计 [模块 16.2](10-modules.md#L1439)，[读](../../tasks/p15-3-auto.json#L412) `auto-3`、`auto-5`、`auto-1`、`runner-4`、`00-6`。第 3 节，含 W-114，W-112、113 里停用和建待办。enqueue 先做 W-33 的时间类、W-35。
- 卡约 离线补跑后在时隙提交前后重启，触发记录与实际任务逐一对应。拒绝 先建任务再独立记时隙，重启重复开工。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 29 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) TRG-01。片 timer-3-1。功能点名 04.5、11.1，例名反查 —，场景 —。

**另审增量**　原约　queued_row_rechecks_rule_before_starting 核规则修订，触发可直接以 Origin 建任务。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。执行时同时取规则保存上限和当前部署硬限制。未获准的自动执行按现有可解释跳过或等待处理，禁止降为目标文本或另发新任务。理由与反例　定时和通知可绕过交互入口，早先的登记许可不能保证今天仍可执行。
**验收差异**　`review_w07_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。规则有效且获准时一个 slot 只建一个任务。排队后撤销自动运行资格或改成禁委派，恢复时不新增目标任务、预算占款或消息唤醒，记录原因且不重复消费。取证 `crates/agent-runner/tests/auto/trigger_fire.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-R08、P15-W06。隐式等 P15-G07。解锁 P15-L21、P15-R43、P15-W10、P15-W11、P15-W23、P15-X17、P15-X30。
- [上游](../../tasks/p15-3-auto.json#L535) `create` ← P15-R08、`next_after` ← P15-W06、`fill` ← P15-W05、`approve::propose` ← P15-L08、`scoped` ← P15-R01、`stop::active` ← P15-L12。直接使用者 P15-W23、P15-W09、P15-W10、P15-W11、P15-L21、P15-R43、P15-W25。
- 写集 owns `crates/agent-runner/src/trigger/fire.rs`。tests `crates/agent-runner/tests/auto/trigger_fire.rs`、`crates/agent-runner/tests/auto/crash_trigger.rs`。[change](../../tasks/p15-3-auto.json#L542) 0 项，[write](../../tasks/p15-3-auto.json#L543) 1 项。
- 整卡附项 [benign](../../tasks/p15-3-auto.json#L532) 4。[挑战 5](../../tasks/_p15-challenges.json#L531)。外环[主责 / by](goal-outer.md) 0 / 10。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-auto.json#L545) 1=1,2,3、2=4,5,6,7、3=8,9,10,11,21,20、4=12,13、5=14,22,29、6=23,24、7=15,16,19、8=17,18,26、9=25,28,27。[点名](../../tasks/p15-3-auto.json#L413) 1 `due_rule_creates_exactly_one_task`、2 `whenever_rule_opens_a_low_priority_task`、3 `mail_text_in_the_goal_is_wrapped_and_not_yours`、4 `five_min_rule_offline_60_min_runs_once`、5 `beyond_window_skipped`、6 `weekly_report_runs_after_long_weekend`、7 `off_and_deleted_not_caught_up`、8 `slow_job_keeps_one_running_one_queued`、9 `queued_row_rechecks_rule_before_starting`、10 `stopped_time_slot_skipped_event_kept`、11 `event_outside_active_hours_waits`、12 `say_notify_wake_finish_at_once`、13 `end_times_and_end_at_end_the_rule`、14 `retried_task_of_a_rule_counts_once`、15 `cannot_start_is_recorded_and_told_once`、16 `one_bad_rule_does_not_block_99`、17 `stored_cron_that_stops_parsing_is_reported`、18 `missed_one_shot_is_caught_up_not_turned_off`、19 `rule_in_a_project_never_opened_still_fires`、20 `missed_on_ended_is_redone_at_boot_and_hourly`、21 `sweep_returns_next_wake_without_blocked_rows`、22 `failed_run_does_not_stop_the_rule`、23 `three_identical_results_turn_the_rule_off_and_ask`、24 `same_answer_is_fine_when_nothing_new_is_expected`、25 `old_firings_are_pruned_but_last_50_stay`、26 `clock_turned_back_does_not_fire_again`、27 `cut_around_sweep_commit_one_task_per_slot`、28 `enabled_rule_keeps_the_service_up`、29 `rule_with_end_when_is_quiet_until_it_is_met`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test auto trigger_fire:: crash_trigger::`。绿 同命令。

### P15-W08

**里面的事件、提到、因果链** · 批 3 · 无 kind · L · 64 轮 · 选删定控复 · [原件 L674](../../tasks/p15-3-auto.json#L674) · 原批 3

- 设计 [模块 16.2](10-modules.md#L1439)，[读](../../tasks/p15-3-auto.json#L686) `auto-4`、`auto-4-1`、`auto-5`、`act-8-2`、`00-6`。W-19–22、38。
- 卡约 事件消费与游标一同恢复，循环触发被停止，用户同期编辑仍触发。拒绝 只按路径忽略运行期间所有编辑。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 28 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) TRG-02、TRG-05。片 timer-3-1。功能点名 11.2、11.4，例名反查 11.2、11.4，场景 AT08。

**保留理由**　用 `cut_between_fire_and_cursor` 锁住“读事件那次写在 db.commit.before、db.commit.after 断电，重开再 sweep”的实际结果。与 `events_off_the_list_never_fire` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 只按路径忽略运行期间所有编辑 仍能过，重开此卡断言与实跑证据。

- 等 P15-C52、P15-P09、P15-W23。隐式等 P15-G07。解锁 P15-N05、P15-W09、P15-W10、P15-X17、P15-X21。
- [上游](../../tasks/p15-3-auto.json#L805) `named` ← P15-G07、`enqueue` ← P15-W23、`action::behind` ← P15-C52、`save::written` ← P15-P09、`page` ← P15-R47。直接使用者 P15-W09、P15-W10、P15-C15、P15-N05。
- 写集 owns `crates/agent-runner/src/trigger/events.rs`。edits `crates/agent-runner/src/task/view.rs`、`crates/agent-runner/src/trigger/fire.rs`。tests `crates/agent-runner/tests/auto/trigger_events.rs`。[change](../../tasks/p15-3-auto.json#L811) 2 项，[write](../../tasks/p15-3-auto.json#L814) 1 项。
- 整卡附项 [benign](../../tasks/p15-3-auto.json#L802) 8。[挑战 4](../../tasks/_p15-challenges.json#L532)。外环[主责 / by](goal-outer.md) 0 / 3。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-auto.json#L816) 1=1,2,3,4,7、2=5,6,8,28、3=9,10,11,12、4=13,14,15,16,17、5=23,24,25,26、6=27,21、7=18,19,20。组外 22。[点名](../../tasks/p15-3-auto.json#L687) 1 `every_listed_event_fires`、2 `check_failed_fires_once_a_round`、3 `events_off_the_list_never_fire`、4 `settled_is_not_done`、5 `lag_then_catch_up_no_repeat`、6 `rule_does_not_dig_up_old_events`、7 `arrivals_share_the_event_sequence`、8 `cut_between_fire_and_cursor`、9 `mention_whole_word_latin_substring_cjk`、10 `mention_notify_goes_into_this_turn`、11 `only_chat_and_channel_text_is_heard`、12 `same_message_heard_twice_fires_once`、13 `hops_add_up_along_the_chain`、14 `own_run_is_skipped_with_reason`、15 `own_true_allows_self_trigger`、16 `two_rules_ping_pong_stop`、17 `ninth_hop_turns_rule_off`、18 `twenty_first_start_in_an_hour_turns_rule_off`、19 `cap_is_per_object_and_can_be_off`、20 `rule_that_answers_itself_is_stopped`、21 `cut_right_after_commenting_starts_nothing_new`、22 `minute_rule_not_capped_by_per_hour` ✓、23 `own_file_write_does_not_retrigger`、24 `user_edit_while_run_is_writing_still_fires`、25 `user_edit_next_day_same_file_fires`、26 `own_write_window_edges`、27 `your_own_comment_still_wakes_the_rule`、28 `trim_loose_keeps_what_the_trigger_has_not_read`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test auto trigger_events::`。绿 同命令。

### P15-W09

**外部通知** · 批 3 · 无 kind · L · 65 轮 · 选删定控复 · [原件 L825](../../tasks/p15-3-auto.json#L825) · 原批 3

- 设计 [模块 16.2](10-modules.md#L1439)，[读](../../tasks/p15-3-auto.json#L837) `auto-8-2`、`auto-4`、`auto-5`、`auto-12`、`gateway-2`。W-23–26、W-137。W-60 里收回调（410、429、400）和 trigger::full。自己填头名字的 hmac W-121。
- 卡约 验签后持久化再响应，提交后断线重送只生成一次触发。拒绝 写库失败仍回成功使通知永久丢失。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 29 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) TRG-03。片 timer-3-1。功能点名 11.3，例名反查 11.3，场景 PT14。

**保留理由**　用 `cut_after_persist_before_reply` 锁住“分别在提交前、提交后回应发出前断电。重开后对方原样重发”的实际结果。与 `clock_off_4_min_ok` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 写库失败仍回成功使通知永久丢失 仍能过，重开此卡断言与实跑证据。

- 等 P15-B15、P15-W02、P15-W08。隐式等 P15-G07。解锁 P15-D13、P15-L21、P15-S11、P15-W11、P15-W13、P15-W15、P15-X17、P15-X21。
- [上游](../../tasks/p15-3-auto.json#L960) `hmac`、`subtle`、`Vault` ← P15-B15、`opened` ← P15-W02、`offer` ← P15-W08、`land` ← P15-W07。直接使用者 P15-W13、P15-W15、P15-S11、P15-L21。
- 写集 owns `crates/agent-runner/src/trigger/hook.rs`。edits `crates/agent-runner/src/trigger/rule.rs`、`crates/agent-std/src/mcp/spec.rs`、`crates/agent-runner/src/connect/cmd.rs`、`tests/data/keys/connection.toml`。tests `crates/agent-runner/tests/auto/trigger_hook.rs`。[change](../../tasks/p15-3-auto.json#L967) 4 项，[write](../../tasks/p15-3-auto.json#L972) 1 项。
- 整卡附项 [benign](../../tasks/p15-3-auto.json#L957) 4。[挑战 4](../../tasks/_p15-challenges.json#L533)。外环[主责 / by](goal-outer.md) 0 / 5。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-auto.json#L974) 1=4,1,2,10,5、2=6,7,8,9,29、3=3,11,12,14,15、4=20,21,22、5=16,17,18,19、6=13,26,27,28、7=23,24,25。[点名](../../tasks/p15-3-auto.json#L838) 1 `five_known_signatures_pass`、2 `one_changed_byte_is_bad_signature`、3 `new_is_202_repeat_is_200`、4 `checks_happen_in_order`、5 `disabled_rule_closes_the_door`、6 `old_timestamp_rejected`、7 `clock_off_4_min_ok`、8 `skew_and_size_are_configurable`、9 `max_kb_has_a_ceiling`、10 `form_and_plain_text_are_accepted`、11 `dedupe_number_per_scheme`、12 `resend_three_times_one_run`、13 `callback_before_the_wait_opens_is_kept`、14 `same_body_after_10_min_is_new`、15 `if_filters_before_firing`、16 `rules_sharing_a_door_must_agree`、17 `source_table_comes_from_the_connection_file`、18 `connection_opens_the_door`、19 `rule_and_connection_must_agree`、20 `reply_only_after_commit`、21 `store_fails_gives_503`、22 `cut_after_persist_before_reply`、23 `bodies_cleared_after_7_days`、24 `numbers_are_kept_90_days`、25 `clean_also_drops_old_firings`、26 `ended_run_callback_is_gone`、27 `callbacks_stop_at_a_thousand_per_run`、28 `callback_key_missing_from_body_is_400`、29 `hmac_with_a_header_you_name`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test auto trigger_hook::`。绿 同命令。

### P15-W10

**文件、拉取、对账** · 批 3 · 无 kind · L · 65 轮 · 选删定控复 · [原件 L983](../../tasks/p15-3-auto.json#L983) · 原批 3

- 设计 [模块 16.2](10-modules.md#L1439)，[读](../../tasks/p15-3-auto.json#L995) `auto-4-3`、`auto-4-2`、`auto-8-2`、`auto-8-3`、`connect-6`。W-27–31、103，W-108 里 watch 那一半。
- 卡约 重启后补扫完成写入的文件与漏拉事件，先对账再结算等待时限。拒绝 先推进游标再写事件造成重启漏件。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 30 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) TRG-04、TRG-09。片 timer-3-1。功能点名 11.3，例名反查 11.3，场景 AT08。

**保留理由**　用 `cut_between_event_and_scan_mark` 锁住“落事件那次写在提交前、后断电，重开再扫”的实际结果。与 `gitignored_files_are_not_seen` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 先推进游标再写事件造成重启漏件 仍能过，重开此卡断言与实跑证据。

- 等 P15-C09、P15-W02、P15-W07、P15-W08。隐式等 P15-G07、P15-X45。解锁 P15-C27、P15-D13、P15-R43、P15-W13、P15-X17、P15-X21。
- [上游](../../tasks/p15-3-auto.json#L1123) `ignore`、`connect::pull` ← P15-C09、`on_disk` ← P15-W02、`offer` ← P15-W08、`land` ← P15-W07、`wait_until` ← P15-G02。直接使用者 P15-W13、P15-W20、P15-C27。
- 写集 owns `crates/agent-runner/src/trigger/watch.rs`、`crates/agent-runner/src/trigger/files.rs`。edits `crates/agent-runner/src/wait/store.rs`、`crates/agent-runner/src/trigger/fire.rs`。tests `crates/agent-runner/tests/auto/trigger_watch.rs`。[change](../../tasks/p15-3-auto.json#L1130) 2 项，[write](../../tasks/p15-3-auto.json#L1133) 2 项。
- 整卡附项 [benign](../../tasks/p15-3-auto.json#L1120) 8。[挑战 6](../../tasks/_p15-challenges.json#L534)。外环[主责 / by](goal-outer.md) 0 / 19。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-auto.json#L1136) 1=1,2,4,3,12,11、2=5,6,9、3=13,14,10,30、4=7,8、5=15,16,17,18,19、6=20,21、7=22,23,24、8=25,26、9=27,28,29。[点名](../../tasks/p15-3-auto.json#L996) 1 `half_written_file_waits`、2 `many_changes_become_one_event`、3 `gitignored_files_are_not_seen`、4 `rename_save_editor_fires_once`、5 `slow_scan_stretches_the_interval`、6 `three_rules_one_root_scan_once`、7 `moved_in_old_file_seen_after_restart`、8 `file_wait_remembers_across_a_restart`、9 `missing_root_is_not_a_mass_deletion`、10 `registering_is_not_a_change`、11 `scan_mark_waits_for_unfinished_files`、12 `cut_between_event_and_scan_mark`、13 `too_many_files_is_refused`、14 `big_repo_narrow_glob_ok`、15 `pull_crash_before_commit_no_dup`、16 `moved_cursor_rolls_back_the_batch`、17 `first_pull_only_marks_the_start`、18 `backfill_for_a_wait_starts_no_rule`、19 `more_batches_are_pulled_at_once`、20 `feed_is_pulled_every_minute_unless_set`、21 `pull_errors_back_off_and_speak`、22 `reconcile_finds_missed_two`、23 `reconcile_never_reaches_before_enable`、24 `cannot_reconcile_says_so`、25 `last_user_gone_forgets_the_cursor`、26 `reenable_feed_rule_does_not_replay`、27 `file_and_feed_waits_time_out_only_after_a_look`、28 `dead_source_does_not_hold_a_wait_forever`、29 `paused_run_waits_are_not_watched`、30 `named_folder_is_watched_even_if_ignored`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test auto trigger_watch::`。绿 同命令。

### P15-W11

**看一眼、小本子、间隔** · 批 3 · 无 kind · L · 66 轮 · 选删定控复 · [原件 L1147](../../tasks/p15-3-auto.json#L1147) · 原批 3

- 设计 [模块 16.2](10-modules.md#L1439)，[读](../../tasks/p15-3-auto.json#L1159) `auto-6`、`auto-3`、`auto-1`、`runner-8`、`runner-15`。W-40–46，含 set_next。W-138，end.checks 跟到最后一步、on_ended 里看结论。W-46 的清理（look::clean，trigger::clean 已经在调）。
- 卡约 只读观察无变化不调模型，降价后通知与已见值一同恢复。拒绝 失败任务提前更新已见值吞掉下次降价通知。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 29 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) TRG-07、TRG-08。片 timer-3-1。功能点名 11.2，例名反查 11.2，场景 —。

**保留理由**　固定门槛、和上次比、头一眼、重试混在一起时，多说一次或少说一次的实现。用 `cut_around_task_end` 锁住“任务结束那次写在 db.commit.before、db.commit.after 断电，重开”的实际结果。与 `threshold_already_met_fires_at_once` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 失败任务提前更新已见值吞掉下次降价通知 仍能过，重开此卡断言与实跑证据。

- 等 P15-R18、P15-R26、P15-V02、P15-W07、P15-W09。隐式等 P15-G07。解锁 P15-W13、P15-W20、P15-W24、P15-X17、P15-X30。
- [上游](../../tasks/p15-3-auto.json#L1282) `direct` ← P15-R18、`put` ← P15-R26、`on_ended` ← P15-W07、`last` ← P15-V01、`run_executor_suite` ← P15-D26、`regex`。直接使用者 P15-W22、P15-W20。
- 写集 owns `crates/agent-runner/src/trigger/look.rs`。edits `crates/agent-runner/src/trigger/fire.rs`、`crates/agent-runner/src/task/view.rs`、`crates/agent-runner/src/task/shapes.rs`、`crates/agent-runner/src/drive/plan.rs`、`crates/agent-runner/src/drive/admit.rs`。tests `crates/agent-runner/tests/auto/trigger_look.rs`。[change](../../tasks/p15-3-auto.json#L1289) 5 项，[write](../../tasks/p15-3-auto.json#L1295) 1 项。
- 整卡附项 [benign](../../tasks/p15-3-auto.json#L1279) 3。[挑战 4](../../tasks/_p15-challenges.json#L535)。外环[主责 / by](goal-outer.md) 0 / 4。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-auto.json#L1297) 1=6,2、2=1,5,28、3=3,8,9,10,11,12,13,14,15、4=16,7,17,4,29、5=18,19,20、6=21,22、7=23,24,25,26、8=27。[点名](../../tasks/p15-3-auto.json#L1160) 1 `look_is_a_small_graph_without_model`、2 `changed_ext_passes_contract_suite`、3 `no_change_zero_model_calls`、4 `cron_while_the_event_run_is_working_waits_then_finds_nothing_new`、5 `look_must_be_read_only`、6 `now_from_pointer_regex_or_digest`、7 `selector_broken_is_reported`、8 `first_look_is_baseline`、9 `changed_compares_now_with_last`、10 `price_drop_tells_once`、11 `threshold_already_met_fires_at_once`、12 `fixed_threshold_tells_again_only_after_it_fails`、13 `notify_is_done_in_on_ended`、14 `third_drop_is_told_then_rule_ends`、15 `one_shot_look_tells`、16 `failed_run_keeps_seen`、17 `look_that_works_on_retry_is_told_once`、18 `pace_doubles_then_resets`、19 `model_next_is_clamped`、20 `without_look_no_change_status_counts`、21 `goal_rule_can_write_note`、22 `long_note_is_sent_back_and_note_stays_private`、23 `goal_rule_end_when_reads_result`、24 `end_checks_follow_the_plan_to_its_last_step`、25 `only_a_done_task_can_reach_the_goal`、26 `moving_measure_is_not_a_stall`、27 `unchanged_runs_are_hidden_and_cleared`、28 `rule_without_look_always_runs` ✓、29 `cut_around_task_end`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test auto trigger_look::`。绿 同命令。

### P15-W13

**管规则** · 批 3 · 无 kind · L · 67 轮 · 选删定控复 · [原件 L1308](../../tasks/p15-3-auto.json#L1308) · 原批 3

- 设计 [模块 16.2](10-modules.md#L1439)，[读](../../tasks/p15-3-auto.json#L1320) `auto-7`、`auto-14`、`auto-1`、`auto-8-2`、`00-7`。W-47–52、54、105、106、116、117，W-30 里登记时试拉的那一次。W-101 的 trigger，list 里带上 W-82 那句 flow 'x' is disabled。W-113 里点了以后。
- 卡约 规则改版后旧批准按钮无效，下一次实际执行服从最新授权。拒绝 用旧按钮批准扩大权限的新版本。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 30 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) TRG-06。片 timer-3-1。功能点名 11.5，例名反查 11.5，场景 —。

**只补验收**　原约　stop_and_delete_leave_nothing_behind 先让旧任务交完才找回，undelete_within_30_days 单测找回。建议补入 cases 和对应施工组。联测删除和恢复次序。删掉仍有旧运行的规则并在它结束前找回，按 W-44 和 W-49 区分旧回写与重新启用后的首次观察。理由与反例　若只看当前开关就会把已删记录写回，若收尾无条件清表又会抹掉新记录。
**验收差异**　`review_w13_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。旧任务先完、后完各跑一次，在删除和恢复之间重开。旧 note 不复活，找回从现在算且首次只记观察值，新记录不被旧收尾清掉，其他规则不变。取证 `crates/agent-runner/tests/auto/trigger_cmd.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-B53、P15-L07、P15-W09、P15-W10、P15-W11、P15-W15。隐式等 P15-G07、P15-X14、P15-X15、P15-X16、P15-X45、P15-X51。解锁 P15-A15、P15-C27、P15-D13、P15-R43、P15-W17、P15-W20、P15-W22、P15-W24、P15-W25、P15-X17、P15-X21、P15-X29。
- [上游](../../tasks/p15-3-auto.json#L1448) `yours` ← P15-B53、`propose` ← P15-L08、`more` ← P15-R10、`check` ← P15-W15、`feed_left` ← P15-W10、`preview` ← P15-W06、`parse` ← P15-W05、`agree` ← P15-W09、`begin` ← P15-W10。直接使用者 P15-W22、P15-W17、P15-W20、P15-X14、P15-A15。
- 写集 owns `crates/agent-runner/src/trigger/cmd.rs`、`crates/agent-cli/src/cmd/trigger.rs`。edits `crates/agent-runner/src/trigger/fire.rs`、`crates/agent-runner/src/approve/propose.rs`。tests `crates/agent-runner/tests/auto/trigger_cmd.rs`、`crates/agent-cli/tests/auto/cmd_trigger.rs`。[change](../../tasks/p15-3-auto.json#L1458) 2 项，[write](../../tasks/p15-3-auto.json#L1461) 2 项。
- 整卡附项 [benign](../../tasks/p15-3-auto.json#L1444) 3、[evidence](../../tasks/p15-3-auto.json#L1445) 3。[挑战 5](../../tasks/_p15-challenges.json#L536)。外环[主责 / by](goal-outer.md) 0 / 44。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-auto.json#L1464) 1=9,24、2=10,11,28,12,15、3=13,14,16,19、4=3,4,5,6,26、5=7,8,27,17、6=18,29,30、7=1,2、8=20,21,22、9=23,25。[点名](../../tasks/p15-3-auto.json#L1321) 1 `manual_cron_hook_same_checks`、2 `test_does_nothing_but_says`、3 `edit_voids_queued`、4 `stale_rev_conflicts`、5 `edit_that_needs_your_nod_keeps_the_old_rule_running`、6 `cut_in_edit_leaves_old_rule`、7 `reenable_does_not_catch_up`、8 `undelete_within_30_days`、9 `chat_user_present_daily_rule_no_ask`、10 `quoted_daily_rule_needs_no_click`、11 `web_words_are_not_your_quote`、12 `untrusted_registrars_are_proposed`、13 `rule_with_more_rights_asks_once`、14 `late_yes_still_runs_the_one_shot`、15 `child_agent_rule_waits_for_your_yes`、16 `yes_enables_exactly_once`、17 `session_reenable_after_you_disabled_asks`、18 `turned_off_rule_comes_back_only_if_you_say_so`、19 `revoked_grant_blocks_next_run`、20 `arrive_refuses_waits_that_need_you`、21 `manual_arrive_closes_callback_wait`、22 `tell_and_mute_control_notices_only`、23 `cli_short_form_and_file`、24 `mention_rule_says_when_it_starts_listening`、25 `cli_every_trigger_action_runs`、26 `who_is_noted_for_every_change`、27 `stop_and_delete_leave_nothing_behind`、28 `quoted_rule_after_a_web_page_tells_you_what_it_does`、29 `old_button_does_not_turn_on_a_changed_rule`、30 `old_button_never_revives_a_deleted_rule`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test auto trigger_cmd:: && cargo nextest run -p agent-cli --test auto cmd_trigger::`。绿 同命令。

### P15-W15

**发布前检查、和上一版比** · 批 3 · 无 kind · L · 66 轮 · 扩选替删组定控复 · [原件 L1670](../../tasks/p15-3-auto.json#L1670) · 另审，若采纳在原批骨架前定兼容面，批 3

- 设计 [模块 16.4](10-modules.md#L1481)，[读](../../tasks/p15-3-auto.json#L1682) `auto-10`、`auto-9-1`、`flow-2-3`、`auto-11-1`、`act-5-1`。W-75、78、79、94。把完整的检查和自动加的 sent 接进 publish。
- 卡约 发布前汇总流程及岗位冲突，比较新增外部动作，检查本身不产生发送和费用。拒绝 忽略岗位禁令让受限步骤通过发布。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 22 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) WF-02、WF-07。片 timer-3-1。功能点名 19.2，例名反查 19.2，场景 —。

**另审增量**　原约　已有流程静态检查、权限差异和不可达提示。固定分支与运行期返回图在原模式都合法。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。对申请固化的草稿递归列出允许步骤、分支、受审子版本、失败去向、必要检查与无法判定的动态来源。无法证明的生成图、动态身份或任意外发不能标记受审。理由与反例　单个样本通过不能证明其他路径都固定。
**验收差异**　`review_w15_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。两条预设分支、受限 map 和有界 loop 通过。把生成图藏在未走分支或让 fail 跳到未审流程，报告完整路径并拒绝严格发布，零外发和模型费用。取证 `crates/agent-runner/tests/auto/flow_check.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-L18、P15-V02、P15-W04、P15-W05、P15-W06、P15-W09。隐式等 P15-G07。解锁 P15-W13、P15-W16、P15-X17。
- [上游](../../tasks/p15-3-auto.json#L1777) `check` ← P15-F03、`would` ← P15-P05、`estimate` ← P15-L18、`doors` ← P15-W09、`touches_outside` ← P15-V02、`preview` ← P15-W06、`warn_keys` ← P15-W02。直接使用者 P15-W13、P15-W16。
- 写集 owns `crates/agent-runner/src/flow_file/check.rs`、`crates/agent-runner/src/flow_file/diff.rs`。edits `crates/agent-runner/src/flow_file/store.rs`。tests `crates/agent-runner/tests/auto/flow_check.rs`。[change](../../tasks/p15-3-auto.json#L1785) 1 项，[write](../../tasks/p15-3-auto.json#L1787) 2 项。
- 整卡附项 [benign](../../tasks/p15-3-auto.json#L1774) 7。[挑战 3](../../tasks/_p15-challenges.json#L537)。外环[主责 / by](goal-outer.md) 0 / 4。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-auto.json#L1790) 1=1,7,2、2=8、3=3,4、4=5,6、5=12,13、6=9,10,11、7=14,15、8=16,17,18、9=19,20,21,22。[点名](../../tasks/p15-3-auto.json#L1683) 1 `all_errors_listed_at_once`、2 `missing_things_are_errors`、3 `wait_on_a_door_nobody_opens`、4 `check_that_changes_outside_is_reported_before_publish`、5 `a_step_the_flow_itself_forbids_is_an_error`、6 `the_posts_own_bans_are_checked_too`、7 `graph_errors_come_through`、8 `check_by_name_reads_published`、9 `warnings_do_not_block`、10 `notes_do_not_block_publish`、11 `ordinary_test_command_as_check_publishes`、12 `a_ban_no_step_breaks_is_fine`、13 `a_step_that_may_never_run_is_only_a_note`、14 `report_has_plan_cost_next_and_not_reached`、15 `check_sends_nothing_and_costs_nothing`、16 `diff_lists_new_external_first`、17 `diff_covers_rules`、18 `diff_ignores_layout`、19 `outward_tool_without_checks_gets_sent`、20 `allowed_agent_send_adds_auto_to_done`、21 `own_and_read_only_steps_get_nothing`、22 `your_own_checks_are_kept_as_written`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test auto flow_check::`。绿 同命令。

### P15-W16

**试跑、样本、重放** · 批 3 · 无 kind · L · 67 轮 · 扩选替删组定控复 · [原件 L1802](../../tasks/p15-3-auto.json#L1802) · 另审，若采纳在原批骨架前定兼容面，批 3

- 设计 [模块 16.4](10-modules.md#L1481)，[读](../../tasks/p15-3-auto.json#L1814) `auto-10`、`auto-11`、`runner-1`、`flow-4-1`、`00-8`。W-76（含 --real）、77、90。publish_tested，把跑样本接在 publish 的事务前面（W-80）。
- 卡约 用样本重放失败分支不触及正式库，真实试跑只执行获准步骤。拒绝 重放时误发真实邮件。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 23 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) WF-02、WF-05。片 timer-3-1。功能点名 19.2、19.5，例名反查 19.2、19.5，场景 —。

**另审增量**　原约　samples_run_before_the_transaction 要求查试跑与提交间父子版本及授权变化，试跑能报告未覆盖分支。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。需要受审时把实现身份和有效约束纳入现有试跑快照，提交前复核。不能用 anyway 跳过硬约束。模拟结果和真实外部回执分栏。理由与反例　防止同名能力在批准或试跑后换义，模拟通过也不能作为已经发送的证据。
**验收差异**　`review_w16_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。用两组输入分别命中两枝。试跑中换关键工具实现或收窄上限时发布失败，版本、触发、授权不变。未改对象可发，默认试跑真实发送数始终为零。取证 `crates/agent-runner/tests/auto/flow_trial.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-W02、P15-W15。隐式等 P15-G07。解锁 P15-W17、P15-W19、P15-X17。
- [上游](../../tasks/p15-3-auto.json#L1914) `FakeProvider`、`Extra` ← P15-R37、`open` ← P15-R05、`check` ← P15-W15、`outside` ← P15-L05、`认出临时目录还有没有人在用`。直接使用者 P15-W17、P15-W18、P15-W19。
- 写集 owns `crates/agent-runner/src/flow_file/trial.rs`、`crates/agent-runner/src/flow_file/sample.rs`。edits `crates/agent-runner/src/flow_file/store.rs`。tests `crates/agent-runner/tests/auto/flow_trial.rs`。[change](../../tasks/p15-3-auto.json#L1921) 1 项，[write](../../tasks/p15-3-auto.json#L1923) 2 项。
- 整卡附项 [benign](../../tasks/p15-3-auto.json#L1911) 2。[挑战 6](../../tasks/_p15-challenges.json#L538)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-auto.json#L1926) 1=1,2,23、2=3,9、3=10,11,12,13、4=14,8、5=15,16,17,19、6=4,5、7=6,7、8=18、9=20,21,22。[点名](../../tasks/p15-3-auto.json#L1815) 1 `trial_makes_no_network_call`、2 `trial_leaves_the_real_db_alone`、3 `model_answers_come_from_sample_or_shape`、4 `real_sends_only_the_named_steps`、5 `real_over_try_usd_needs_yes`、6 `real_run_stops_at_the_agreed_amount`、7 `real_run_says_when_one_call_went_over`、8 `cheap_real_run_starts_at_once`、9 `read_only_offline_tool_runs_for_real`、10 `three_day_wait_finishes_fast`、11 `waits_take_sample_events_else_time_out`、12 `asks_pick_the_first_option`、13 `command_and_model_checks_count_as_pass_and_say_so`、14 `trial_stops_after_30_seconds`、15 `sample_mismatch_reported`、16 `not_ran_is_checked`、17 `unreached_branch_listed`、18 `samples_run_before_the_transaction`、19 `if_routes_to_two_flows`、20 `replay_reproduces_failure`、21 `replay_on_another_version_and_save`、22 `replay_touches_nothing_outside`、23 `trial_interrupted_leaves_db_clean`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test auto flow_trial::`。绿 同命令。

### P15-W17

**流程命令、导入导出** · 批 3 · 无 kind · L · 69 轮 · 扩选替删组定控复 · [原件 L1938](../../tasks/p15-3-auto.json#L1938) · 另审，若采纳在原批骨架前定兼容面，批 3

- 设计 [模块 16.4](10-modules.md#L1481)，[读](../../tasks/p15-3-auto.json#L1950) `auto-9-3`、`auto-11-3`、`auto-11-1`、`auto-14`、`auto-10`。W-73、74、89。W-101 的 flow，含 list --templates（W-92）、try --real，new "&lt;一句话&gt;"、new --like 归 P15-W18。换掉流程的规则接进 publish 的事务（W-53、80），自动发的先问、以前发布过的补问一次（W-84）。&#91;fail&#93;（W-119）。停用、启用流程（W-82）。route.md M-38 那句从这里开始说，model stats --about flows 接上命令（M-131）。
- 卡约 导入先落草稿，发布版本与关联规则原子切换，关停后旧规则不得擅自复活。拒绝 样本豁免同时跳过正式发布检查。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 29 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) WF-03、WF-05、WF-06。片 timer-3-1。功能点名 19.1、19.5，例名反查 19.5，场景 —。

**另审增量**　原约　new_from_run_takes_the_last_graph 和 save_from_run_makes_a_draft 保留生成步骤与未走分支，现无自动固化承诺。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。保留动态配方默认行为。另审显式固化路径，通过 P15-W15 判断可固定部分，未解决项留草稿供改写，再经 P15-W16 与原发布事务。只有聊天历史时先整理显式图。理由与反例　把一次展开结果复制成模板会丢掉其他输入的正确分支，还可能带出私密结果。
**验收差异**　`review_w17_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。临时图含生成器和未走分支，普通另存仍能生成。申请固化列出生成器且不发布，改成受审条件后两组输入均能试跑。新草稿不带实际结果、凭证、批准或外发回执。取证 `crates/agent-runner/tests/auto/flow_port.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-W13、P15-W16、P15-W19。隐式等 P15-G07、P15-X14、P15-X15、P15-X16、P15-X37、P15-X45、P15-X51。解锁 P15-C27、P15-D09、P15-D13、P15-D32、P15-T37、P15-W18、P15-X17、P15-X21、P15-X29。
- [上游](../../tasks/p15-3-auto.json#L2074) `publish` ← P15-W04、`publish_tested` ← P15-W16、`add` ← P15-W13、`propose` ← P15-L08、`alike` ← P15-M21、`toml`、`hint` ← P15-W04、`to_json` ← P15-W03。直接使用者 P15-W18、P15-C27、P15-X15、P15-D09、P15-S18。
- 写集 owns `crates/agent-runner/src/flow_file/cmd.rs`、`crates/agent-runner/src/flow_file/port.rs`、`crates/agent-cli/src/cmd/flow.rs`。edits `crates/agent-runner/src/flow_file/store.rs`、`crates/agent-runner/src/trigger/fire.rs`、`crates/agent-runner/src/route/way.rs`。tests `crates/agent-runner/tests/auto/flow_port.rs`、`crates/agent-runner/tests/auto/flow_cmd.rs`、`crates/agent-cli/tests/auto/cmd_flow.rs`。[change](../../tasks/p15-3-auto.json#L2083) 3 项，[write](../../tasks/p15-3-auto.json#L2087) 3 项。
- 整卡附项 [benign](../../tasks/p15-3-auto.json#L2070) 1、[evidence](../../tasks/p15-3-auto.json#L2071) 1。[挑战 4](../../tasks/_p15-challenges.json#L539)。外环[主责 / by](goal-outer.md) 0 / 38。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-auto.json#L2091) 1=1,3、2=4,5,6,7,24、3=9,21,22,23,17、4=10,11,29,28,12、5=13,14,15,16、6=25,26,27、7=2、8=8,18,19,20。[点名](../../tasks/p15-3-auto.json#L1951) 1 `new_from_run_takes_the_last_graph`、2 `suggest_saving_as_a_flow_once`、3 `save_from_run_makes_a_draft`、4 `export_carries_source_subflows_and_needs`、5 `import_makes_drafts_and_lists_missing`、6 `export_import_same_graph`、7 `import_does_not_overwrite_a_draft`、8 `cli_verbs_run`、9 `flow_rules_follow_publish`、10 `auto_published_template_asks_before_its_timer_runs`、11 `auto_publish_during_release_skips_the_old_line`、12 `from_shipped_goes_back_to_the_built_in_one`、13 `disabled_flow_stops_its_rules`、14 `session_enabling_a_flow_you_disabled_asks_first`、15 `resume_all_does_not_forget_who_disabled_it`、16 `session_reopens_a_flow_it_disabled_itself`、17 `session_publish_that_needs_you_leaves_a_draft`、18 `cli_templates_and_like`、19 `openagent_list_shows_flows`、20 `cli_try_real_says_the_cost_first`、21 `publish_runs_samples_and_anyway_skips_them`、22 `anyway_does_not_skip_checks`、23 `cut_during_publish_command`、24 `cut_during_import`、25 `flow_fail_asks_you_or_runs_the_other_one`、26 `cut_around_flow_fail`、27 `fail_ask_outlives_the_ending_and_its_answer_retries`、28 `session_cannot_turn_on_a_template_rule_itself`、29 `changed_pack_rule_asks_again_with_the_new_text`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test auto flow_port:: flow_cmd:: && cargo nextest run -p agent-cli --test auto cmd_flow::`。绿 同命令。

### P15-W18

**flow 工具和写流程的说明** · 批 3 · 无 kind · S · 70 轮 · 扩选替删组定控复 · [原件 L2102](../../tasks/p15-3-auto.json#L2102) · 后置至原批 3

- 设计 [模块 16.4](10-modules.md#L1481)，[读](../../tasks/p15-3-auto.json#L2114) `auto-9-3`、`auto-14`、`auto-10`、`auto-11-1`、`00-8`。W-71、72、100、136。W-101 里的 flow new "&lt;一句话&gt;"、flow new --like（W-92）。
- 卡约 对话创建有误流程只留草稿，发布展示费用并等待批准。拒绝 保存草稿即启动内嵌规则。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 10 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) WF-01。片 timer-3-1。功能点名 19.1、19.3，例名反查 19.1、19.3，场景 —。

**后批承接**　原约　flow 工具默认不展示，guide 提供可用格式、试跑和保存办法。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。待固化语义获批后再补指南，分别说明动态配方、受审版本和单次可恢复运行。无权用户不能靠自然语言改写取得发布资格。理由与反例　先确定底层规则再扩展对话，避免生成一条实际不存在的命令。
**验收差异**　`review_w18_handoff`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。以同一运行分别请求复用和固定，前者保留生成器，后者列出尚须确认的约束。未获准时只存草稿，版本、触发与外发次数不变。取证 `crates/agent-runner/tests/auto/tool_flow.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-W17。隐式等 P15-G07、P15-X15、P15-X37、P15-X45、P15-X51。解锁 P15-D13、P15-T37、P15-W25、P15-X17。
- [上游](../../tasks/p15-3-auto.json#L2162) `save` ← P15-W17、`run` ← P15-W16、`run_tool_suite` ← P15-D25、`parse_args`。直接使用者 P15-T37。
- 写集 owns `crates/agent-runner/src/tools/flow.rs`、`crates/agent-runner/src/flow_file/guide.md`。edits `crates/agent-runner/src/flow_file/cmd.rs`、`crates/agent-cli/src/cmd/flow.rs`、`crates/agent-cli/tests/auto/cmd_flow.rs`。tests `crates/agent-runner/tests/auto/tool_flow.rs`。[change](../../tasks/p15-3-auto.json#L2167) 3 项，[write](../../tasks/p15-3-auto.json#L2171) 2 项。
- 整卡附项 [benign](../../tasks/p15-3-auto.json#L2158) 1、[evidence](../../tasks/p15-3-auto.json#L2159) 1。[挑战 3](../../tasks/_p15-challenges.json#L540)。外环[主责 / by](goal-outer.md) 0 / 7。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-auto.json#L2174) 1=2,1,10、2=4,3、3=5,8、4=9、5=6,7。[点名](../../tasks/p15-3-auto.json#L2115) 1 `flow_tool_passes_contract_suite`、2 `flow_tool_is_not_on_by_default`、3 `tool_text_within_150_tokens`、4 `guide_examples_compile`、5 `session_writes_checks_and_tries`、6 `cli_new_from_one_sentence`、7 `cli_new_like_a_template`、8 `broken_flow_is_kept_as_a_draft_but_never_published`、9 `publish_waits_for_you_and_shows_the_cost`、10 `read_actions_need_no_approval`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test auto tool_flow:: && cargo nextest run -p agent-cli --test auto cmd_flow::`。绿 同命令。

### P15-W19

**模板库** · 批 3 · 无 kind · S · 68 轮 · 扩选替删组定控复 · [原件 L2181](../../tasks/p15-3-auto.json#L2181) · 原批 3

- 设计 [模块 16.4](10-modules.md#L1481)，[读](../../tasks/p15-3-auto.json#L2193) `auto-12`、`auto-9-2`、`auto-10`。W-92、93。
- 卡约 每份模板用样本试跑并对比不同入口的完成判据，外发动作须核送达判据。拒绝 只对手动发起补外发检查。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 5 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) WF-06、WF-07。片 timer-3-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `empty_output_is_incomplete` 锁住“跑完（假模型）”的实际结果。与 `sending_to_myself_needs_no_checks` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 只对手动发起补外发检查 仍能过，重开此卡断言与实跑证据。

- 等 P15-W16。隐式等 P15-G07。解锁 P15-W17、P15-X17。
- [上游](../../tasks/p15-3-auto.json#L2220) `run` ← P15-W16、`compile` ← P15-W03、`四份原文编进程序，不从盘上读`。直接使用者 —。
- 写集 owns `crates/agent-runner/src/flow_file/library/daily_research.toml`、`crates/agent-runner/src/flow_file/library/compare_quotes.toml`、`crates/agent-runner/src/flow_file/library/review_document.toml`、`crates/agent-runner/src/flow_file/library/weekly_report.toml`。edits `crates/agent-runner/src/flow_file/mod.rs`、`crates/agent-runner/src/flow_file/store.rs`。tests `crates/agent-runner/tests/auto/flow_library.rs`。[change](../../tasks/p15-3-auto.json#L2224) 2 项，[write](../../tasks/p15-3-auto.json#L2227) 4 项。
- 整卡附项 [benign](../../tasks/p15-3-auto.json#L2217) 1。[挑战 2](../../tasks/_p15-challenges.json#L541)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-auto.json#L2232) 1=1、2=5、3=2,3,4。[点名](../../tasks/p15-3-auto.json#L2194) 1 `every_template_checks_and_trials`、2 `empty_output_is_incomplete` ✓、3 `external_write_without_checks_gets_sent` ✓、4 `sending_to_myself_needs_no_checks` ✓、5 `same_checks_whoever_starts_it`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test auto flow_library::`。绿 同命令。

### P15-W20

**五种说法从头走到尾** · 批 3 · tests · M · 68 轮 · 选删定控复 · [原件 L2237](../../tasks/p15-3-auto.json#L2237) · 原批 3

- 设计 [模块 16.2](10-modules.md#L1439)，[读](../../tasks/p15-3-auto.json#L2249) `auto-13`、`auto-3`、`auto-6`、`auto-8-2`、`auto-7`。第 13 节第 1、2、3、5 句。第 4 句要用记忆，归 P15-N22。
- 卡约 等材料时重启后文件仍能唤醒，未送达则满七天才放弃对应步骤。拒绝 重启重置等待期限使缺件永久悬挂。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 10 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) GOAL-10。片 timer-3-1。功能点名 —，例名反查 —，场景 PT14。

**保留理由**　用 `restart_while_waiting_file_still_wakes` 锁住“关掉进程（任一提交点断电），重开后放进文件”的实际结果。与 `slow_but_moving_goal_continues` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 重启重置等待期限使缺件永久悬挂 仍能过，重开此卡断言与实跑证据。

- 等 P15-V02、P15-W11、P15-W13。隐式等 P15-G07。解锁 P15-X17。
- [上游](../../tasks/p15-3-auto.json#L2298) `add` ← P15-W13、`ended` ← P15-W11、`watch` ← P15-W10、`command` ← P15-V02、`标准库的 trace 量覆盖率，不装别的`、`FakeClock`。直接使用者 —。
- 写集 tests `crates/agent-runner/tests/auto/sayings.rs`。[change](../../tasks/p15-3-auto.json#L2305) 0 项，[write](../../tasks/p15-3-auto.json#L2306) 0 项。
- 整卡附项 [benign](../../tasks/p15-3-auto.json#L2294) 2。[挑战 3](../../tasks/_p15-challenges.json#L542)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-auto.json#L2307) 1=2、2=1、3=7,8,9、4=3、5=4,5,10、6=6。[点名](../../tasks/p15-3-auto.json#L2250) 1 `keep_going_until_covered`、2 `price_drop_tells_me`、3 `mention_reminds_me_once`、4 `missing_material_waits_for_the_file`、5 `material_wait_gives_up_that_step_after_seven_days`、6 `list_pause_expire_revoke_all_four`、7 `three_same_results_stop`、8 `slow_but_moving_goal_continues`、9 `stall_zero_turns_the_check_off`、10 `restart_while_waiting_file_still_wakes`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test auto sayings::`。绿 同命令。

### P15-W22

**timer 工具** · 批 3 · 无 kind · M · 70 轮 · 选删定控复 · [原件 L1553](../../tasks/p15-3-auto.json#L1553) · 原批 3

- 设计 [模块 16.2](10-modules.md#L1439)，[读](../../tasks/p15-3-auto.json#L1565) `auto-14`、`auto-7`、`auto-6`、`auto-8-2`、`00-11`。W-96–99、W-120、W-134。
- 卡约 同一问题的回答与定时同时到达，只在原会话继续一次并释放名额。拒绝 定时和回答各排一次恢复。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 19 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) TRG-08、TOOL-11。片 timer-3-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　时间只认样例那几种写法，换个时区、跨天就差一小时。用 `answer_and_timer_at_the_same_moment_close_once` 锁住“两种先后各来一遍。每种再断在先提交的那次的提交前、提交后，重开”的实际结果。与 `lead_with_a_daily_limit_schedules_its_team` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 定时和回答各排一次恢复 仍能过，重开此卡断言与实跑证据。

- 等 P15-W13。隐式等 P15-G07、P15-X15、P15-X16、P15-X45。解锁 P15-W25、P15-X17。
- [上游](../../tasks/p15-3-auto.json#L1649) `add` ← P15-W13、`set_next` ← P15-W11、`LogFacts` ← P15-R30、`watched` ← P15-R01、`run_tool_suite` ← P15-D25、`jiff`。直接使用者 P15-B58。
- 写集 owns `crates/agent-runner/src/tools/timer.rs`。edits `crates/agent-runner/src/trigger/fire.rs`、`crates/agent-runner/src/trigger/cmd.rs`、`crates/agent-runner/src/wait/store.rs`。tests `crates/agent-runner/tests/auto/tool_timer.rs`。[change](../../tasks/p15-3-auto.json#L1656) 3 项，[write](../../tasks/p15-3-auto.json#L1660) 1 项。
- 整卡附项 [benign](../../tasks/p15-3-auto.json#L1645) 6、[evidence](../../tasks/p15-3-auto.json#L1646) 1。[挑战 5](../../tasks/_p15-challenges.json#L544)。外环[主责 / by](goal-outer.md) 0 / 6。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-auto.json#L1662) 1=3,4,2,1、2=5,6,15,16、3=10,11,8,9、4=7、5=17,18,19、6=12,13,14。[点名](../../tasks/p15-3-auto.json#L1566) 1 `tool_passes_contract_suite`、2 `tool_text_within_150_tokens`、3 `returns_rfc3339_utc`、4 `each_time_form_and_action`、5 `setting_the_same_name_changes_it`、6 `quote_goes_along_with_the_rule`、7 `next_answers_with_the_interval_really_used`、8 `subagent_repeat_waits_for_you`、9 `lead_with_a_daily_limit_schedules_its_team`、10 `subagent_one_shot_sleeps_step`、11 `timer_in_step_frees_slot`、12 `timer_rings_while_the_question_is_still_open`、13 `your_answer_turns_the_timer_off`、14 `answer_and_timer_at_the_same_moment_close_once`、15 `cancel_own_timer_no_ask`、16 `register_cut_keeps_the_timer`、17 `daily_work_runs_with_the_terminal_closed`、18 `hourly_reminder_never_starts_a_task`、19 `closed_terminal_polls_at_most_hourly`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test auto tool_timer::`。绿 同命令。

### P15-W23

**同一件事只做一次** · 批 3 · 无 kind · M · 63 轮 · 选删定控复 · [原件 L556](../../tasks/p15-3-auto.json#L556) · 原批 3

- 设计 [模块 16.2](10-modules.md#L1439)，[读](../../tasks/p15-3-auto.json#L568) `auto-5`、`auto-3`、`auto-1`、`00-6`。W-33 里写了 object version 的和事件类，W-34、36、37、39，W-135。
- 卡约 同一报价经两路通知与定时到达只处理最新版，不合并另一客户。拒绝 用全局版本号去重而吞掉另一客户。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 20 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) TRG-05。片 timer-3-1。功能点名 11.4，例名反查 11.4，场景 —。

**保留理由**　合并、安静、间隔、乱序几条一起来时次序算错。用 `cut_while_marking_missed_tells_once` 锁住“断在，标了一半行的提交后。全标完、那句话发出以前。发出的提交后。各在 1 分钟以后重开，走 5 分钟”的实际结果。与 `different_customers_do_not_merge` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 用全局版本号去重而吞掉另一客户 仍能过，重开此卡断言与实跑证据。

- 等 P15-W07。隐式等 P15-G07。解锁 P15-W08、P15-X17。
- [上游](../../tasks/p15-3-auto.json#L655) `enqueue` ← P15-W07、`render` ← P15-F04、`scoped` ← P15-R01、`sha2`。直接使用者 P15-W08、P15-W24。
- 写集 edits `crates/agent-runner/src/trigger/fire.rs`、`crates/agent-runner/tests/auto/crash_trigger.rs`。tests `crates/agent-runner/tests/auto/trigger_dedupe.rs`。[change](../../tasks/p15-3-auto.json#L660) 2 项，[write](../../tasks/p15-3-auto.json#L663) 0 项。
- 整卡附项 [benign](../../tasks/p15-3-auto.json#L652) 8。[挑战 4](../../tasks/_p15-challenges.json#L545)。外环[主责 / by](goal-outer.md) 0 / 4。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-auto.json#L664) 1=2,1,3,4、2=19,20、3=5,6、4=7、5=8,9,18、6=11,12,13,14,15、7=10,17、8=16。[点名](../../tasks/p15-3-auto.json#L569) 1 `quote_from_two_channels_and_cron_once`、2 `slot_and_object_by_kind_of_source`、3 `different_customers_do_not_merge`、4 `events_without_look_are_not_merged_into_the_clock`、5 `settle_waits_for_quiet_but_not_forever`、6 `gap_only_delays`、7 `older_version_skipped`、8 `burst_of_900_all_run`、9 `big_import_is_said_once`、10 `ten_days_away_is_one_sentence`、11 `three_days_away_runs_every_one`、12 `waiting_in_line_is_not_being_away`、13 `old_file_dropped_in_while_running_still_fires`、14 `second_pull_after_coming_back_runs`、15 `stream_that_was_broken_is_not_being_away`、16 `missed_ones_run_when_you_ask`、17 `cut_while_marking_missed_tells_once`、18 `queue_is_capped_at_20000`、19 `cut_while_merging_never_leaves_two_queued`、20 `files_in_a_burst_go_together`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test auto trigger_dedupe:: crash_trigger::`。绿 同命令。

### P15-W24

**恢复备份、项目搬家以后，规则还是原样** · 批 3 · 无 kind · S · 68 轮 · 选删定控复 · [原件 L1476](../../tasks/p15-3-auto.json#L1476) · 原批 3

- 设计 [模块 16.2](10-modules.md#L1439)，[读](../../tasks/p15-3-auto.json#L1488) `auto-5`、`auto-7`、`auto-3`、`00-16`。W-104、W-118（含换人的 trigger::reassign），trigger::{rebase, moved, reassign}，都在调用方的事务里做。W-111，trigger disable、trigger delete 碰上更严的状态不改（改 trigger/cmd.rs）。
- 卡约 恢复或搬家后等待沿用新路径，重建游标不重放旧动作。拒绝 中途断电只搬规则，等待仍盯旧目录。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 9 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) TRG-06。片 timer-3-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　路径按开头几个字比，或者漏换了一处。用 `restore_and_move_are_all_or_nothing` 锁住“rebase、moved 各在 db.commit.before、db.commit.after 断一次电，重开后再调一次”的实际结果。与 `moved_folder_keeps_what_was_waiting` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 中途断电只搬规则，等待仍盯旧目录 仍能过，重开此卡断言与实跑证据。

- 等 P15-S41、P15-W11、P15-W13。隐式等 P15-G07。解锁 P15-A15、P15-N12、P15-S25、P15-X17、P15-X30。
- [上游](../../tasks/p15-3-auto.json#L1532) `restore` ← P15-S41、`run_missed` ← P15-W23、`next_after` ← P15-W06、`forget` ← P15-C09、`整段比路径，/a/bc 不会算在 /a/b 里`。直接使用者 P15-A15、P15-S25、P15-N12。
- 写集 owns `crates/agent-runner/src/trigger/moved.rs`。edits `crates/agent-runner/src/trigger/cmd.rs`、`crates/agent-runner/src/ops/restore.rs`、`crates/agent-cli/src/cmd/trigger.rs`、`crates/agent-cli/tests/auto/cmd_trigger.rs`。tests `crates/agent-runner/tests/auto/trigger_moved.rs`。[change](../../tasks/p15-3-auto.json#L1538) 4 项，[write](../../tasks/p15-3-auto.json#L1543) 1 项。
- 整卡附项 [benign](../../tasks/p15-3-auto.json#L1529) 1。[挑战 4](../../tasks/_p15-challenges.json#L546)。外环[主责 / by](goal-outer.md) 0 / 6。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-auto.json#L1545) 1=1,3、2=2、3=6,7,9、4=8、5=4,5。[点名](../../tasks/p15-3-auto.json#L1489) 1 `rebase_twice_same_as_once`、2 `restore_really_calls_rebase`、3 `look_rule_after_restore_records_only`、4 `stopping_never_loosens_a_rule`、5 `run_missed_from_the_command_line`、6 `moved_folder_keeps_the_rules_running`、7 `moved_folder_keeps_what_was_waiting`、8 `rules_follow_a_swapped_post`、9 `restore_and_move_are_all_or_nothing`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test auto trigger_moved:: && cargo nextest run -p agent-cli --test auto cmd_trigger::`。绿 同命令。

### P15-W25

**每天的活接着上一次做，只重做变了的** · 批 4 · 无 kind · L · 79 轮 · 选删定控复 · [原件 L6](../../tasks/p15-4-auto.json#L6) · 后置至原批 4

- 设计 [模块 16.2](10-modules.md#L1439)，[读](../../tasks/p15-4-auto.json#L18) `auto-1`、`auto-3`、`auto-5`、`memory-7-2`、`flow-8-3`。W-124、W-125。runner.md R-170 ③、R-171 里问 trigger::pending 的那一处。
- 卡约 次日复用上次任务，只重做变化对象，触发与续跑间断电不能重复开工。拒绝 全量重开导致未变对象也消耗模型调用。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 14 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) TRG-07、TRG-01。片 timer-4。功能点名 11.2，例名反查 11.2，场景 —。

**后批承接**　原约　again = last 只复用符合条件的上一成功任务，先记 firing 再在事务外核验来源。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。若引入严格版本，续跑前和核验完成提交时均核当前授权与已审依赖。被撤销的来源不能通过退回普通新任务重新启动。理由与反例　两次事务之间可能发生关停、改版或账号撤权。
**验收差异**　`review_w25_handoff`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。在来源核验期间停流程或换未审子版本，旧运行不复开，无新发送或计费许可。未改版的前后断电仍只重新执行变动项。取证 `crates/agent-runner/tests/auto/trigger_again.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-N15、P15-W13、P15-W18、P15-W22。隐式等 P15-G08、P15-X38、P15-X46、P15-X47。解锁 P15-D13、P15-W26、P15-X21、P15-X30。
- [上游](../../tasks/p15-4-auto.json#L82) `resume` ← P15-N15、`release` ← P15-W07、`Once` ← P15-R43、`skipped` ← P15-R01。直接使用者 —。
- 写集 owns `crates/agent-runner/src/trigger/again.rs`。edits `crates/agent-runner/src/trigger/rule.rs`、`crates/agent-runner/src/trigger/fire.rs`、`crates/agent-runner/src/trigger/watch.rs`、`crates/agent-runner/src/tools/timer.rs`、`crates/agent-runner/src/flow_file/guide.md`、`crates/agent-runner/src/drive/idle.rs`。tests `crates/agent-runner/tests/auto/trigger_again.rs`。[change](../../tasks/p15-4-auto.json#L87) 6 项，[write](../../tasks/p15-4-auto.json#L94) 1 项。
- 整卡附项 [benign](../../tasks/p15-4-auto.json#L78) 2、[evidence](../../tasks/p15-4-auto.json#L79) 1。[挑战 3](../../tasks/_p15-challenges.json#L547)。外环[主责 / by](goal-outer.md) 0 / 11。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-auto.json#L96) 1=9,11、2=7、3=1,2,5、4=3,6,14、5=8,10、6=13,12、7=4。[点名](../../tasks/p15-4-auto.json#L19) 1 `only_the_vendor_that_changed_is_done_again`、2 `a_new_vendor_adds_one_item`、3 `page_gone_does_not_break_tomorrow`、4 `sixty_days_on_one_task_keeps_its_limits`、5 `nothing_changed_costs_nothing_and_says_nothing`、6 `a_new_notice_is_told_the_same_day`、7 `without_a_usable_last_run_it_starts_a_new_one`、8 `the_last_one_still_running_goes_first`、9 `again_cannot_be_mixed_with_look_or_events`、10 `a_check_that_fails_is_tried_again_not_skipped`、11 `a_rule_without_again_still_starts_fresh` ✓、12 `cut_between_the_firing_and_the_resume`、13 `once_waits_for_the_resume_it_started`、14 `one_task_two_days_counts_each_day_once`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test auto trigger_again::`。绿 同命令。

### P15-W26

**天天重开的任务，今天这封照发，同一天不发两遍** · 批 4 · 无 kind · M · 81 轮 · 选删定控复 · [原件 L105](../../tasks/p15-4-auto.json#L105) · 原批 4

- 设计 [模块 16.2](10-modules.md#L1439)，[读](../../tasks/p15-4-auto.json#L117) `ledger-8-2`、`ledger-7-3`、`ledger-14`、`auto-1`、`memory-7-2`。ledger.md L-154，actions.turn，look、intend、biz_key、later_ 编号只认这一回。“你否过的”（L-47）也只看这一回。runs.turn 在 rebuild 里照抄。验收只数这一回的，合起来走一遍。
- 卡约 同一天重试不重发，连续三天各送一封且按当天回执验收。拒绝 沿用昨天的发送凭据冒充今天送达。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 8 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) TRG-07。片 timer-4。功能点名 —，例名反查 —，场景 —。

**保留理由**　把触发了几次当成第几回，清过旧行、手动继续以后就多发或少发。用 `daily_mail_goes_out_every_day` 锁住“三天的价格依次是 120、98、120。第二天那封发完、结果进了日志、步骤还没上报时强杀，重开。走到第三天做完”的实际结果。与 `yesterdays_unclear_mail_does_not_hold_today` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 沿用昨天的发送凭据冒充今天送达 仍能过，重开此卡断言与实跑证据。

- 等 P15-A13、P15-L21、P15-W25。隐式等 P15-G08、P15-X38、P15-X47。解锁 P15-D13、P15-X21、P15-X30。
- [上游](../../tasks/p15-4-auto.json#L158) `turn` ← P15-N15、`since` ← P15-L10、`later_of` ← P15-L19、`record` ← P15-A13。直接使用者 —。
- 写集 edits `crates/agent-runner/src/action/store.rs`、`crates/agent-runner/src/approve/later.rs`、`crates/agent-runner/src/approve/session.rs`、`crates/agent-runner/src/db/project.rs`。tests `crates/agent-runner/tests/auto/trigger_turn.rs`。[change](../../tasks/p15-4-auto.json#L163) 4 项，[write](../../tasks/p15-4-auto.json#L168) 0 项。
- 整卡附项 [benign](../../tasks/p15-4-auto.json#L154) 2、[evidence](../../tasks/p15-4-auto.json#L155) 1。[挑战 4](../../tasks/_p15-challenges.json#L548)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-auto.json#L169) 1=1,7,6、2=3、3=4、4=8、5=5,2。[点名](../../tasks/p15-4-auto.json#L118) 1 `daily_mail_goes_out_every_day`、2 `thirty_mornings_count_as_thirty` ✓、3 `same_day_retry_still_sends_once`、4 `no_standing_yes_asks_once_a_day`、5 `sent_check_counts_only_today`、6 `yesterdays_unclear_mail_does_not_hold_today`、7 `turn_zero_keeps_every_old_number` ✓、8 `rebuild_keeps_the_turn`。
- linux。红 `cargo nextest run -p agent-runner --features testkit --test auto trigger_turn::`。绿 同命令。
