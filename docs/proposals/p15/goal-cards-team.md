# team · 23 张主记录

[首页](goal.md) · [字段规则与全卡索引](goal-index.md) · [执行模板](goal-execute.md) · [依赖](goal-schedule.md) · [专题](goal-team.md)

取 c5a21d0。条目中的“验收差异”是审议编号，纠正文义优先沿用原例，提议增量未生效。按原文件内 cases 从 1 开始，施工一栏左边为步骤，右边为用例位置，✓ 为原 expect: pass。点原件看完整输入和步骤，不以转述重写期望。

### P15-A18

**收件箱的存取** · 批 1 · 无 kind · S · 13 轮 · 组控复 · [原件 L6](../../tasks/p15-1-team.json#L6) · 原批 1

- 设计 [模块 13.3](10-modules.md#L1188)，[读](../../tasks/p15-1-team.json#L18) `team-9`、`team-3`、`team-1`、`00-6`。A-77 的 shift、A-80，post drain ack shift，to 是 Session、Run 的。首行照 A-57。键撞上返回原来那条。断电前后各一例。
- 卡约 任务换会话后收件箱按原序送达，断电重投和重复确认不增消息。拒绝 以旧会话编号投递导致重试步骤收不到消息。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 9 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) MSG-02。片 db-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　单条都对，凑在一起就错，换了尝试信就丢、ack 收走别人的、同一毫秒到的两封次序乱。用 `cut_around_post_keeps_row_and_note_together` 锁住“①在 db.commit.before 断电，重开同一个库，再 post 一遍。②换一个空库，在 db.commit.after 断电，重开，再 post 一遍”的实际结果。与 `drain_returns_this_sessions_mail_oldest_first` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 以旧会话编号投递导致重试步骤收不到消息 仍能过，重开此卡断言与实跑证据。

- 等 P15-R03。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-A03、P15-A04、P15-L11、P15-R10、P15-R20、P15-R22、P15-X06。
- [上游](../../tasks/p15-1-team.json#L60) `NewMessage` ← P15-G04、`note` ← P15-R03、`Reader` ← P15-R01、`rusqlite`。直接使用者 P15-L07、P15-L08、P15-L09、P15-L11、P15-R10、P15-R42、P15-R22、P15-L24、P15-M35、P15-R45、P15-R31、P15-A03、P15-A05、P15-A08。
- 写集 owns `crates/agent-runner/src/message/store.rs`。tests `crates/agent-runner/tests/team/message_store.rs`。[change](../../tasks/p15-1-team.json#L65) 0 项，[write](../../tasks/p15-1-team.json#L66) 1 项。
- 整卡附项 —。[挑战 3](../../tasks/_p15-challenges.json#L31)。外环[主责 / by](goal-outer.md) 0 / 3。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-team.json#L68) 1=2,3、2=1、3=4、4=5,6、5=7、6=8,9。[点名](../../tasks/p15-1-team.json#L19) 1 `drain_returns_this_sessions_mail_oldest_first`、2 `session_mail_is_stored_and_leaves_one_note`、3 `same_key_returns_the_first_message_and_changes_nothing`、4 `ack_marks_only_that_sessions_mail_and_twice_is_fine`、5 `run_mail_follows_the_step_to_its_new_session`、6 `run_mail_without_a_step_goes_to_the_first_running_one_in_graph_order`、7 `shift_pushes_only_the_clocks_not_due_before_sleep`、8 `cut_around_post_keeps_row_and_note_together`、9 `cut_around_ack_and_shift_applies_each_once`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test team message_store::`。绿 同命令。

### P15-A01

**岗位、团队的存法和版本** · 批 2B · 无 kind · M · 33 轮 · 选替删组控 · [原件 L6](../../tasks/p15-2b-team.json#L6) · 原批 2B

- 设计 [模块 13.2](10-modules.md#L1163)，[读](../../tasks/p15-2b-team.json#L18) `team-1`、`00-6`、`00-7`、`team-6`、`ledger-7-1`。第 1 节，含 A-84、A-89 里 find 那半。A-100 里 now 和 gate 答 Next。A-5 里写 narrowed 那条归 A10。A-83 归 A08、A10。
- 卡约 岗位编辑和回滚均留独立版本，团队暂停再恢复各人原状态，继承上层禁项。拒绝 团队恢复统一改为启用，先前被停的人也接新任务。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 16 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) AGT-01、AGT-02、AGT-10。片 team-2B-1。功能点名 13.1，例名反查 13.1，场景 AT17。

**只补验收**　原约　岗位与团队存档和版本、状态继承、沿 next 追到最后一岗已有测试。建议补入 cases 和对应施工组。把三件事放一起验。甲换乙，乙所在上级团队暂停，随后停用。只测 gate 的纯读取结果。理由与反例　只查看旧名或只看接替者本人的开关，会把部门的禁令丢掉。
**验收差异**　`review_a01_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。旧名指向最终岗，重新查有效状态从 Hold 到 Off，恢复团队后仍服从本人更严状态。重开版本数不变。运行派发交 P15-A20/P15-A23。取证 `crates/agent-runner/tests/team/agent_store.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-L07、P15-R01。隐式等 P15-G06。解锁 P15-A02、P15-M36、P15-N03、P15-N12、P15-X13、P15-X30。
- [上游](../../tasks/p15-2b-team.json#L90) `agents` ← P15-G06、`Tx` ← P15-R01、`by_text` ← P15-L07、`roles` ← P15-B16、`rusqlite`。直接使用者 P15-A02、P15-A08、P15-A19、P15-A09、P15-A10、P15-A13、P15-N03。
- 写集 owns `crates/agent-runner/src/agent/spec.rs`、`crates/agent-runner/src/agent/store.rs`。tests `crates/agent-runner/tests/team/agent_store.rs`、`crates/agent-runner/tests/team/crash_agent.rs`。[change](../../tasks/p15-2b-team.json#L96) 0 项，[write](../../tasks/p15-2b-team.json#L97) 2 项。
- 整卡附项 [benign](../../tasks/p15-2b-team.json#L87) 2。[挑战 3](../../tasks/_p15-challenges.json#L14)。外环[主责 / by](goal-outer.md) 0 / 3。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-team.json#L100) 1=1,2、2=3、3=4,5,6,7、4=8,9,10,11、5=12,13、6=14、7=15。组外 16。[点名](../../tasks/p15-2b-team.json#L19) 1 `two_edits_then_rollback_to_first_is_version_four`、2 `origin_records_who_which_call_and_the_grounds`、3 `stale_base_merges_unless_the_same_key_was_changed`、4 `team_tree_refuses_cycles_and_a_sixth_level`、5 `agent_is_in_one_team_and_chain_walks_up`、6 `team_key_on_edit_checks_the_team_and_the_lead`、7 `boss_never_ends_up_under_its_own_post`、8 `gate_takes_the_strictest_state_up_the_chain`、9 `team_pause_and_resume_restores_each_member`、10 `gate_follows_a_replaced_post_to_the_last_one`、11 `paused_agent_finishes_current_attempt`、12 `find_gives_the_plan_with_team_fallbacks`、13 `bans_of_a_post_and_its_teams_add_up`、14 `moved_folder_gives_one_new_version`、15 `cut_around_a_new_version_keeps_both_or_neither`、16 `sleep_does_not_move_the_date_you_wrote` ✓。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test team agent_store:: crash_agent::`。绿 同命令。

### P15-A02

**权限上限，取交集、比宽窄** · 批 2B · 无 kind · M · 34 轮 · 选组控复 · [原件 L109](../../tasks/p15-2b-team.json#L109) · P15-G04 前定边界，批 2B 验

- 设计 [模块 13.1](10-modules.md#L1143)，[读](../../tasks/p15-2b-team.json#L121) `team-4`、`team-1`、`act-5`、`base-6-2`、`00-9`。A-27 到 A-32。
- 卡约 岗位、团队、调用者共同限制可用工具与写入范围，材料标记随委派传播。拒绝 多个范围取并集，子任务新增父级禁用的工具。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 10 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) AGT-06。片 team-2B-1。功能点名 13.1，例名反查 —，场景 —。

**另审增量**　原约　post_bound_ignores_the_caller_but_keeps_its_marks 与 narrow_never_looks_at_the_executor 明确岗位独立、适配另判。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。保留临时助手按父范围收窄、长期岗位按自身权限的默认值，额外传递不可放宽的宿主约束。执行器能否落实限制仍交适配检查。理由与反例　不能把一次委派视为共享全部权限，也不能误删点名岗位的独立能力。
**验收差异**　`review_a02_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。只比较 narrow、wider、bound 的结果。只读父下默认仅岗位保留写入上限，宿主禁写则都禁。来源标记跨两跳保持。执行效果交 P15-A04、P15-C11。取证 `crates/agent-runner/tests/team/bound.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-A01、P15-B11。隐式等 P15-G06。解锁 P15-A04、P15-A09、P15-R31、P15-X13。
- [上游](../../tasks/p15-2b-team.json#L169) `Bound` ← P15-G02、`gate` ← P15-A01、`merge` ← P15-B11、`按段比目录，/pq 不会当成在 /p 里`。直接使用者 P15-R31、P15-A04、P15-A09、P15-A10、P15-A23。
- 写集 owns `crates/agent-runner/src/agent/bound.rs`。tests `crates/agent-runner/tests/team/bound.rs`。[change](../../tasks/p15-2b-team.json#L174) 0 项，[write](../../tasks/p15-2b-team.json#L175) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-team.json#L166) 2。[挑战 2](../../tasks/_p15-challenges.json#L15)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-team.json#L177) 1=1,2,10、2=3,4、3=5,6,7、4=8,9。[点名](../../tasks/p15-2b-team.json#L122) 1 `role_wants_extra_tool_still_starts`、2 `tools_and_connections_need_both_sides`、3 `env_writes_hidden_and_net_take_the_stricter`、4 `profiles_and_marks_only_stack_up`、5 `wider_names_each_thing_that_got_looser`、6 `narrower_or_equal_is_not_wider`、7 `random_three_layers_only_ever_get_narrower`、8 `bound_is_recomputed_when_a_post_above_narrows`、9 `post_bound_ignores_the_caller_but_keeps_its_marks`、10 `narrow_never_looks_at_the_executor`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test team bound::`。绿 同命令。

### P15-A03

**送达判断和 message 命令** · 批 2B · 无 kind · M · 34 轮 · 组控复 · [原件 L183](../../tasks/p15-2b-team.json#L183) · 另审，若采纳在原批骨架前定兼容面，批 2B

- 设计 [模块 13.3](10-modules.md#L1188)，[读](../../tasks/p15-2b-team.json#L195) `team-3`、`team-9`、`team-1`、`runner-13`。A-20 的文字，A-22 到 A-24，A-57，A-60，A-73。post 接上 To 的另外四种（A-52 归 A19）。
- 卡约 已取结果不重发，迟答可识别，撤销和问题交叉断电后两边状态一致。拒绝 只关闭提问端而保留可继续处理的旧回复。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 14 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) AGT-06、MSG-02。片 team-2B-1。功能点名 14.1，例名反查 14.1，场景 —。

**另审增量**　原约　现有结果入箱、迟答和取消有明确来源，子结果必须可靠送达。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。新增定向消息限制时，在消息命令和入箱处按可信来源区分业务消息与系统交付、取消、审批、审计。不能让调用者凭自报 kind 或 re 伪造回执。先纠正身份解释。程序 user:app: 不得仅因前缀等同本人，核 A-23 与 A-31。理由与反例　禁止横向聊天不应吞掉子结果，放通任意名为答复的消息又会漏管。
**验收差异**　`review_a03_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。只回父时普通同级私信和伪造 delivery 不落业务信、不唤醒。真实子结果断电重投只入箱一次，取消和审批照达。取证 `crates/agent-runner/tests/team/deliver.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-A18。隐式等 P15-G06。解锁 P15-R31、P15-X13。
- [上游](../../tasks/p15-2b-team.json#L257) `drain` ← P15-A18、`send`、`evolve`、`wake` ← P15-G06、`tell` ← P15-G04。直接使用者 P15-R31、P15-A04、P15-A05、P15-A06、P15-A07、P15-A08、P15-A19、P15-A16。
- 写集 owns `crates/agent-runner/src/message/cmd.rs`、`crates/agent-runner/src/message/deliver.rs`。edits `crates/agent-runner/src/message/store.rs`。tests `crates/agent-runner/tests/team/deliver.rs`、`crates/agent-runner/tests/team/crash_message.rs`。[change](../../tasks/p15-2b-team.json#L263) 1 项，[write](../../tasks/p15-2b-team.json#L265) 2 项。
- 整卡附项 —。[挑战 3](../../tasks/_p15-challenges.json#L16)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-team.json#L268) 1=1,2、2=3,4,11、3=5、4=7,8、5=9,10,13、6=14、7=6,12。[点名](../../tasks/p15-2b-team.json#L196) 1 `result_text_has_header_body_and_footer`、2 `long_body_keeps_head_and_tail`、3 `seen_id_is_acked_not_sent_again`、4 `open_agent_call_for_that_child_means_later`、5 `sent_form_marks_agent_mail_as_information`、6 `shuffled_and_repeated_delivery_lands_exactly_once`、7 `post_reaches_team_agent_parent_and_user`、8 `step_gone_goes_to_owner_then_chat_then_you`、9 `old_revision_is_said_in_the_first_line`、10 `late_answer_is_marked_and_cancel_crosses_question`、11 `mail_in_opening_is_not_sent_again`、12 `cut_between_send_and_ack_only_acks`、13 `cut_while_crossing_cancel_closes_both_or_neither`、14 `message_list_gives_what_nobody_took`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test team deliver:: crash_message::`。绿 同命令。

### P15-A04

**叫子 agent 落库** · 批 2B · 无 kind · L · 35 轮 · 选组控复 · [原件 L277](../../tasks/p15-2b-team.json#L277) · P15-G04 前定边界，批 2B 验

- 设计 [模块 13.1](10-modules.md#L1143)，[读](../../tasks/p15-2b-team.json#L289) `team-2`、`team-4`、`runner-4`、`ledger-1-1`、`team-3`。A-8 到 A-13（委托检查和 Others that fit 归 A13），A-19，A-31 到 A-36，A-81。建 cmd.rs，动作各接到自己文件里的函数，还没到的是骨架的空函数。
- 卡约 临时助手按获准材料和上限建唯一子任务，禁止导出不落库，材料就绪才可调度。拒绝 先唤醒子任务再把交接文件改为正式名。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 24 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) AGT-06、AGT-07。片 team-2B-1。功能点名 13.4，例名反查 13.4、13.5，场景 —。

**另审增量**　原约　call_without_chat_carries_nothing、post_keeps_own_rights_when_called_by_readonly_parent 分开测试材料与权限。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。运行中追问的 Run/Session 投递应指向已在上游的 P15-A18，P15-A03 增加其他地址类型。另审如下。明确禁委派时在创建和导出聊天前核受信上限。本卡用已解析目标和上限检查新建、追问与点名。自动筛选与转交实测分别交 P15-A13、P15-A07，授权委派不自动授权上下文导出。理由与反例　只关聊天快照挡不住调用岗位，允许调用岗位也不能据此复制资料。
**验收差异**　`review_a04_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。只允许 x 派 y 时子任务一条，没要求转聊天则无副本。禁止的新建或追问无新增运行、快照、占款及送信，原受限材料不能随重试带出。取证 `crates/agent-runner/tests/team/agent_call.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-A02、P15-A18、P15-B53、P15-R08、P15-R38。隐式等 P15-G06。解锁 P15-A05、P15-A06、P15-A07、P15-A08、P15-A13、P15-C11、P15-X13。
- [上游](../../tasks/p15-2b-team.json#L393) `create` ← P15-R08、`narrow` ← P15-A02、`post` ← P15-A03、`Origin` ← P15-R38、`export` ← P15-B53、`raise` ← P15-L03。非前置引用 P15-A03 还在跑的，追问当一封信送进它的会话。直接使用者 P15-R33、P15-A06、P15-A07、P15-A19、P15-A13。
- 写集 owns `crates/agent-runner/src/agent/call.rs`、`crates/agent-runner/src/agent/cmd.rs`。edits `crates/agent-runner/src/dispatch.rs`。tests `crates/agent-runner/tests/team/agent_call.rs`、`crates/agent-runner/tests/team/crash_call.rs`。[change](../../tasks/p15-2b-team.json#L400) 1 项，[write](../../tasks/p15-2b-team.json#L402) 2 项。
- 整卡附项 [benign](../../tasks/p15-2b-team.json#L390) 5。[挑战 11](../../tasks/_p15-challenges.json#L17)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-team.json#L405) 1=1,2,3、2=9,11,16、3=14,15、4=13,21,12,23、5=22、6=17,18,19、7=5,6,7,4、8=8、9=10,24,20。[点名](../../tasks/p15-2b-team.json#L290) 1 `call_makes_one_child_with_title_and_limits`、2 `child_links_to_its_caller_and_takes_priority_from_it`、3 `same_call_sent_again_is_the_same_child`、4 `cut_around_call_leaves_exactly_one_child`、5 `chat_gives_the_conversation_as_a_file`、6 `call_without_chat_carries_nothing`、7 `chat_that_cannot_be_exported_creates_nothing`、8 `left_over_chat_copies_are_removed`、9 `each_refusal_is_exact_and_creates_nothing`、10 `a_call_cannot_hand_over_a_file_the_chat_cannot_see`、11 `the_first_failing_check_is_the_one_reported`、12 `unwritten_settings_come_from_the_caller_and_written_ones_land`、13 `narrowed_call_still_runs`、14 `twenty_first_unfinished_child_is_refused`、15 `map_of_100_is_one_child`、16 `lead_worker_researcher_fits`、17 `follow_up_to_a_running_child_goes_into_its_session`、18 `follow_up_to_a_stopped_child_reuses_the_session`、19 `follow_up_refusals_are_exact_and_change_nothing`、20 `post_keeps_own_rights_when_called_by_readonly_parent`、21 `a_ban_said_in_chat_reaches_the_sub_agent`、22 `child_spend_reaches_parent_and_post_and_budget_is_a_ceiling`、23 `only_a_lone_waited_writer_shares_the_folder`、24 `list_get_and_cancel_commands`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test team agent_call:: crash_call::`。绿 同命令。

### P15-A05

**子任务结束、卡住，父任务结束** · 批 2B · 无 kind · M · 38 轮 · 选组控复 · [原件 L416](../../tasks/p15-2b-team.json#L416) · 另审，若采纳在原批骨架前定兼容面，批 2B

- 设计 [模块 13.1](10-modules.md#L1143)，[读](../../tasks/p15-2b-team.json#L428) `team-3`、`team-4`、`runner-2-4`、`runner-5-2`、`runner-5-4`。A-20、A-21、A-25、A-26（提醒归 A08）、A-37、A-72。
- 卡约 子任务完成与结果入信箱同提交，父任务结束同步取消未保留子项，断电无孤儿。拒绝 吞掉取消写入异常仍提交父任务完成。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 17 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) AGT-06、AGT-08。片 team-2B-2。功能点名 13.5，例名反查 04.5、13.5，场景 —。

**另审增量**　原约　交付随子任务终态入箱，父结束时取消未保留的子项。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。严格通信下另标系统结果、停止和业务消息。保留任务须显式转交受信主体并重新核权。理由与反例　禁私聊不能把父永远挂起，存活的子任务不能借旧父授权继续做事。
**验收差异**　`review_a05_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。正常完成一次入箱，正文不能伪造状态。因父结束取消的原例仍只留事件，零结果信。父停止后未移交者零新动作。授权移交者仅按新限制继续。断电再交不重复。取证 `crates/agent-runner/tests/team/agent_end.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-A04、P15-R31、P15-R36。隐式等 P15-G06。解锁 P15-A06、P15-A08、P15-M39、P15-R33、P15-V10、P15-X13、P15-X30。
- [上游](../../tasks/p15-2b-team.json#L504) `report` ← P15-A03、`post` ← P15-A18、`link` ← P15-R31、`parts` ← P15-R46、`apply` ← P15-R03、`place` ← P15-R36。直接使用者 P15-R33、P15-V10。
- 写集 owns `crates/agent-runner/src/agent/end.rs`。edits `crates/agent-runner/src/drive/admit.rs`。tests `crates/agent-runner/tests/team/agent_end.rs`、`crates/agent-runner/tests/team/crash_deliver.rs`、`crates/agent-runner/tests/team/crash_end.rs`。[change](../../tasks/p15-2b-team.json#L511) 1 项，[write](../../tasks/p15-2b-team.json#L513) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-team.json#L501) 4。[挑战 7](../../tasks/_p15-challenges.json#L18)。外环[主责 / by](goal-outer.md) 0 / 3。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-team.json#L515) 1=1,3,12,15,14,2,10、2=6、3=4,8,7、4=9,11,5,17、5=13、6=16。[点名](../../tasks/p15-2b-team.json#L429) 1 `child_end_writes_one_delivery_in_the_same_commit`、2 `tail_lines_travel_with_the_delivery`、3 `delivery_status_comes_from_the_run_not_the_words`、4 `stuck_child_says_what_it_needs_once`、5 `parent_cancel_sends_no_deliveries`、6 `check_task_sends_no_delivery`、7 `parent_done_talking_waits_for_children`、8 `children_already_reported_stuck_do_not_hold_the_parent`、9 `parent_end_cancels_unkept_children`、10 `kept_child_writes_to_its_new_owner`、11 `stopping_the_top_stops_every_level_below`、12 `background_result_after_week_still_arrives`、13 `session_approval_covers_children`、14 `parallel_writers_both_merged`、15 `cut_around_child_end_keeps_end_and_message_together`、16 `delivery_survives_a_cut_at_every_seam`、17 `cut_around_parent_end_leaves_no_orphan`。
- linux、macos。红 `cargo nextest run -p agent-runner --features testkit --test team agent_end:: crash_deliver:: crash_end::`。绿 同命令。

### P15-A06

**agent 工具** · 批 2B · 无 kind · M · 45 轮 · 选组控复 · [原件 L524](../../tasks/p15-2b-team.json#L524) · P15-G04 前定边界，批 2B 验

- 设计 [模块 13.1](10-modules.md#L1143)，[读](../../tasks/p15-2b-team.json#L536) `team-2`、`team-3`、`team-12`、`runner-5-2`、`00-11`。第 2 节，A-14 到 A-18，/agents。
- 卡约 助手工具区分对话和单次模式等待行为，岗位暂停不空等，缺负责人或预算须拒绝。拒绝 单次模式提前返回导致助手结果无人接收。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 16 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) AGT-06、AGT-07。片 team-2B-2。功能点名 13.4，例名反查 13.4，场景 AT13。

**只补验收**　原约　three_parallel_researchers_ask_nothing 同轮叫三人，a8_parallel_then_follow_up 是慢者未完、快者返回后再补人。建议补入 cases 和对应施工组。在 agent 工具测试里改用每轮仅一条工具请求的假回复，分两轮发两个独立 wait=false，再对照一次 wait=true 和单答模式。用闩锁计开始与结束，保留原协议。理由与反例　一轮请求数、等待方式和不同任务的执行重叠是三件事。
**验收差异**　`review_a06_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。保留真实 ReadOnly 和可并行申报，同 P15-P02 的可控假件分开验。交互且名额充足时，在甲未结束前看到乙开始，共两个子号且各回一次。单答把异步请求转成等结果，不能先退出。单槽对照由 P15-R11、P15-R31 核真实准入，不能靠工具返回顺序证明并发。取证 `crates/agent-runner/tests/team/tool_agent.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-A04、P15-A05、P15-A07。隐式等 P15-G06、P15-X10、P15-X11、P15-X12、P15-X44、P15-X49。解锁 P15-B32、P15-M36、P15-V17、P15-X13、P15-X28。
- [上游](../../tasks/p15-2b-team.json#L609) `call` ← P15-A04、`Waits` ← P15-A03、`Control` ← P15-R06、`ToolCtx`、`run_tool_suite` ← P15-D25、`hand_over` ← P15-A07。直接使用者 P15-B32、P15-V17。
- 写集 owns `crates/agent-runner/src/tools/agent.rs`。tests `crates/agent-runner/tests/team/tool_agent.rs`。[change](../../tasks/p15-2b-team.json#L616) 0 项，[write](../../tasks/p15-2b-team.json#L617) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-team.json#L605) 2、[evidence](../../tasks/p15-2b-team.json#L606) 1。[挑战 15](../../tasks/_p15-challenges.json#L19)。外环[主责 / by](goal-outer.md) 0 / 20。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-team.json#L619) 1=1、2=2,5,10、3=4、4=6,7,8,11、5=9,14、6=3,16,13、7=12,15。[点名](../../tasks/p15-2b-team.json#L537) 1 `agent_tool_text_is_exact_and_passes_the_contract`、2 `each_way_of_asking_returns_its_form`、3 `list_status_and_cancel_touch_only_what_they_name`、4 `waiting_reports_every_30_seconds_and_holds_no_slot`、5 `paused_post_does_not_make_you_wait`、6 `user_message_during_wait_is_heard`、7 `ctrl_c_cancels_only_the_waited_child`、8 `closed_terminal_or_stopped_parent_leaves_children`、9 `one_shot_mode_waits_even_when_asked_not_to`、10 `three_parallel_researchers_ask_nothing`、11 `death_while_waiting_does_not_start_a_second_child`、12 `a8_parallel_then_follow_up`、13 `agents_command_lists_or_says_no_background`、14 `child_cost_is_reported_once_in_chat_and_never_in_a_task`、15 `child_without_the_right_hands_in_blocked`、16 `keep_and_hand_over_from_the_tool`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test team tool_agent::`。绿 同命令。

### P15-A07

**留下和转交** · 批 2B · 无 kind · M · 37 轮 · 选组控复 · [原件 L629](../../tasks/p15-2b-team.json#L629) · 另审，若采纳在原批骨架前定兼容面，批 2B

- 设计 [模块 13.1](10-modules.md#L1143)，[读](../../tasks/p15-2b-team.json#L641) `team-4`、`team-9`、`ledger-1-1`、`runner-14`。A-38、A-39、A-62、A-94。
- 卡约 保留子任务同步转预算，交接带上已取结果，断电后负责人和唯一通知一起生效。拒绝 先改负责人再另发消息，恢复后新负责人无交接。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 13 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) AGT-08、MSG-01。片 team-2B-2。功能点名 13.5、14.2，例名反查 13.5、14.2，场景 —。

**另审增量**　原约　keep 会解绑并转预算，hand_over 会改负责人和未完成步骤并发一条交接消息。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。严格产品在提交时按最终负责人核派活边、允许转交范围和材料可见性，保留硬禁项。对解绑单独核长期保留资格。理由与反例　若只查首次派工，获准接收的人可以再把任务交给未获准对象。
**验收差异**　`review_a07_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。拒绝中转时负责人、父链、额度和投递行均不变。合法转交沿用 cut_around_hand_over_changes_owner_and_sends_once，旧结果不覆盖新负责人。取证 `crates/agent-runner/tests/team/agent_hand.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-A04、P15-L03、P15-R31。隐式等 P15-G06。解锁 P15-A06、P15-A08、P15-A13、P15-A17、P15-D13、P15-X13、P15-X21。
- [上游](../../tasks/p15-2b-team.json#L700) `detach` ← P15-R31、`carve` ← P15-L03、`post` ← P15-A03、`set` ← P15-F25、`share` ← P15-L13、`lend` ← P15-A04。直接使用者 P15-A06、P15-A17。
- 写集 owns `crates/agent-runner/src/agent/hand.rs`。tests `crates/agent-runner/tests/team/agent_hand.rs`、`crates/agent-runner/tests/team/crash_hand.rs`。[change](../../tasks/p15-2b-team.json#L706) 0 项，[write](../../tasks/p15-2b-team.json#L707) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-team.json#L697) 3。[挑战 3](../../tasks/_p15-challenges.json#L20)。外环[主责 / by](goal-outer.md) 0 / 4。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-team.json#L709) 1=2,1,4、2=3,12、3=5,9,10,11、4=6,13、5=7,8。[点名](../../tasks/p15-2b-team.json#L642) 1 `keep_detaches_and_moves_the_money`、2 `keep_without_owner_or_budget_is_refused`、3 `keep_more_than_left_is_refused`、4 `keep_an_ended_child_or_a_chat_child`、5 `hand_over_checks_who_you_think_owns_it`、6 `hand_over_moves_owner_steps_and_sends_the_note`、7 `hand_over_brings_the_results_already_taken`、8 `hand_over_with_no_children_adds_nothing`、9 `owner_boss_caller_and_you_can_hand_over`、10 `idle_task_can_be_taken_by_a_colleague`、11 `two_hand_overs_at_once_only_one_wins`、12 `cut_around_keep_moves_both_or_neither`、13 `cut_around_hand_over_changes_owner_and_sends_once`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test team agent_hand:: crash_hand::`。绿 同命令。

### P15-A08

**唤醒、到期、升级** · 批 2B · 无 kind · L · 42 轮 · 组控复 · [原件 L717](../../tasks/p15-2b-team.json#L717) · 原批 2B

- 设计 [模块 13.3](10-modules.md#L1188)，[读](../../tasks/p15-2b-team.json#L729) `team-9`、`team-3`、`runner-5-2`、`ledger-7-1`、`team-1`。第 9 节的表，A-24 第 4 条和 A-26 的提醒，A-58、A-59、A-61、A-78、A-82，A-83 里唤醒那句，A-63 的 8 跳（答了怎样归 A20），A-100 里来信那行。
- 卡约 待回复消息到期按层级升级，故障行不阻挡其余唤醒，机器休眠不误报超时。拒绝 休眠恢复时用墙钟差一次跨过所有升级层级。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 24 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) MSG-01、MSG-02。片 team-2B-2。功能点名 13.1、14.2、14.4，例名反查 13.1、14.2、14.4，场景 —。

**校正原义**　原约　what 将八跳后的答复交 P15-A20，notes 却交 P15-A10，P15-A10 明写不实现 on_answer。拟改下列指明的字段。只把 notes 的 P15-A10 改为 P15-A20。P15-A08 的 wake 负责停唤醒和建待办，P15-A20 的 state 负责消费回答。理由与反例　两份实施说明会让同一个答案有两个处理者，或无人接收。
**验收差异**　`review_a08_contract`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。保留 eight_hops_stop_waking_and_ask_you 的第八跳零新任务、一条待办。P15-A20 的 hops_answer_lets_them_go_on_or_closes_the_thread 分别验继续和停止，不在 P15-A08 复制答复逻辑。取证 `crates/agent-runner/tests/team/message_wake.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-A04、P15-A05、P15-A07。隐式等 P15-G06。解锁 P15-A16、P15-A20、P15-X13。
- [上游](../../tasks/p15-2b-team.json#L832) `post` ← P15-A03、`create` ← P15-R08、`gate` ← P15-A01、`parts` ← P15-R46、`ask` ← P15-L07、`shift` ← P15-A18。直接使用者 P15-A20、P15-A16。
- 写集 owns `crates/agent-runner/src/message/wake.rs`。edits `crates/agent-runner/src/agent/end.rs`。tests `crates/agent-runner/tests/team/message_wake.rs`、`crates/agent-runner/tests/team/crash_wake.rs`。[change](../../tasks/p15-2b-team.json#L839) 1 项，[write](../../tasks/p15-2b-team.json#L841) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-team.json#L829) 4。[挑战 3](../../tasks/_p15-challenges.json#L21)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-team.json#L843) 1=3,2,4,23、2=14,15,24,16、3=5,1,20,6、4=22,21、5=7,8,13,19、6=9,10,11、7=12、8=17,18。[点名](../../tasks/p15-2b-team.json#L730) 1 `next_day_reply_five_sends_one_task`、2 `fifty_idle_posts_cost_nothing`、3 `three_questions_one_wake_task`、4 `a_post_woken_by_a_banned_task_is_banned_too`、5 `silent_wake_replies_with_its_last_words`、6 `message_at_the_last_moment_is_not_lost`、7 `unanswered_question_goes_to_the_boss_then_to_you`、8 `two_agents_asking_each_other_both_move_on`、9 `request_not_started_in_an_hour_tells_the_caller_why`、10 `request_started_in_time_is_never_chased`、11 `hand_over_not_started_in_an_hour_tells_both`、12 `failed_wake_retries_then_tells_you`、13 `one_broken_mail_row_does_not_hold_up_the_rest`、14 `mail_to_a_stopped_post_goes_back_once`、15 `mail_to_a_replaced_post_goes_where_it_is_read`、16 `wake_in_an_unloaded_project_waits_one_round`、17 `eight_hops_stop_waking_and_ask_you`、18 `user_reply_resets_hops`、19 `closed_lid_does_not_escalate`、20 `ten_quick_questions_all_answered`、21 `unread_result_is_reminded_on_day_one_and_seven`、22 `chat_mail_nobody_takes_is_told_once`、23 `cut_between_store_wake_send_and_ack`、24 `result_for_a_stopped_post_is_kept_and_you_are_told`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test team message_wake:: crash_wake::`。绿 同命令。

### P15-A09

**五个角色、角色改了岗位怎么跟** · 批 2B · 无 kind · S · 41 轮 · 选组控复 · [原件 L918](../../tasks/p15-2b-team.json#L918) · 原批 2B

- 设计 [模块 13.1](10-modules.md#L1143)，[读](../../tasks/p15-2b-team.json#L930) `team-5`、`team-1`、`team-4`、`base-7`、`team-6`。第 5 节，agent::role::limits(上限, 角色, 写法) -&gt; (Bound, 多出来的)，和开工时说一次多出来的。岗位自己写的交给会话（A-104）。
- 卡约 角色改文案后新尝试见最新版，扩大能力不自动授予岗位，临时助手受父级限制。拒绝 项目角色文件覆盖用户指定的独立复核者。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 7 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) AGT-04、AGT-10。片 team-2B-2。功能点名 —，例名反查 —，场景 —。

**只补验收**　原约　岗位追踪角色文字，扩大能力不自动继承，临时助手受父限制。建议补入 cases 和对应施工组。同名角色先改文字再加有风险工具，把角色名、岗位名、实跑权限分别做断言。理由与反例　把长期身份等同于角色文件会让项目文字变动成为提权途径。
**验收差异**　`review_a09_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。新尝试看见新文案，不多出未批工具。临时调用取当前可信文件仍受父约束，已批岗位按已批上限执行。取证 `crates/agent-runner/tests/team/agent_role.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-A02、P15-B16、P15-R31。隐式等 P15-G06。解锁 P15-A10、P15-M36、P15-X13。
- [上游](../../tasks/p15-2b-team.json#L965) `narrow` ← P15-A02、`roles` ← P15-B16、`find` ← P15-A01、`tell` ← P15-G04、`plan_of` ← P15-R12、`plan` ← P15-B11。直接使用者 —。
- 写集 owns `crates/agent-runner/src/agent/role.rs`。edits `crates/agent-runner/src/drive/admit.rs`。tests `crates/agent-runner/tests/team/agent_role.rs`。[change](../../tasks/p15-2b-team.json#L972) 2 项，[write](../../tasks/p15-2b-team.json#L975) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-team.json#L962) 1。[挑战 2](../../tasks/_p15-challenges.json#L22)。外环[主责 / by](goal-outer.md) 0 / 7。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-team.json#L977) 1=7,4,5,6、2=2、3=3,1。[点名](../../tasks/p15-2b-team.json#L931) 1 `role_text_edit_needs_no_approval`、2 `a_post_works_with_its_own_settings_and_words`、3 `widened_role_gives_posts_nothing_new`、4 `untrusted_project_role_is_ignored_and_two_new_keys_are_read`、5 `review_uses_your_reviewer_not_the_projects`、6 `five_added_roles_have_the_listed_tools_and_text`、7 `temporary_sub_agent_uses_the_current_file_but_never_exceeds_parent`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test team agent_role::`。绿 同命令。

### P15-A10

**建岗位，没超的直接建，超了的等你点** · 批 2B · 无 kind · L · 42 轮 · 选替删组控 · [原件 L983](../../tasks/p15-2b-team.json#L983) · 另审，若采纳在原批骨架前定兼容面，批 2B

- 设计 [模块 13.2](10-modules.md#L1163)，[读](../../tasks/p15-2b-team.json#L995) `team-6`、`team-1`、`team-4`、`team-5`、`ledger-7-1`。A-5 写 narrowed，A-6，A-44（触发归 A15）、A-45、A-74，A-48 里你点头、点 edit 那半（on_answer 归 A20），A-83 里点头那句。
- 卡约 权限内直接建岗并关联预算，越权先批准再同事务生效，同请求恢复只建一次。拒绝 等批准期间预先创建可派工账号。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 20 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) AGT-03。片 team-2B-2。功能点名 13.2，例名反查 13.2，场景 —。

**另审增量**　原约　权限内可直接建岗，越界按现行来源与批准规则办。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。若产品允许叫固定岗却禁建岗，进入 add、edit、copy 共用的授权路径前先核能否持久创建和改权。后续转正复用该结论。理由与反例　允许用一个岗位并不等于允许自己造一个可长期执行的身份。
**验收差异**　`review_a10_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。默认 create_within_rights_asks_nothing 保持。硬禁时即使内容在本人范围内，也无新岗位、版本、限额或能解除硬禁的待办。仅缺普通授权仍走原审批。取证 `crates/agent-runner/tests/team/agent_propose.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-A09、P15-A13、P15-L07。隐式等 P15-G06、P15-X44。解锁 P15-A11、P15-A20、P15-X13。
- [上游](../../tasks/p15-2b-team.json#L1082) `edit` ← P15-A01、`wider` ← P15-A02、`propose` ← P15-L08、`scoped` ← P15-R01、`set_limit` ← P15-L03、`allowed` ← P15-A13。直接使用者 P15-A20、P15-A11、P15-A12、P15-A22、P15-A23、P15-A15、P15-A16。
- 写集 owns `crates/agent-runner/src/agent/propose.rs`。edits `crates/agent-runner/src/agent/cmd.rs`。tests `crates/agent-runner/tests/team/agent_propose.rs`、`crates/agent-runner/tests/team/crash_propose.rs`。[change](../../tasks/p15-2b-team.json#L1089) 1 项，[write](../../tasks/p15-2b-team.json#L1091) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-team.json#L1079) 6。[挑战 4](../../tasks/_p15-challenges.json#L23)。外环[主责 / by](goal-outer.md) 0 / 4。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-team.json#L1093) 1=1,3,16、2=4、3=5,2,9、4=6,18,17、5=12,13,7,11,8,10,20、6=19,14,15。[点名](../../tasks/p15-2b-team.json#L996) 1 `create_within_rights_asks_nothing`、2 `post_names_only_sources_it_can_reach`、3 `same_name_same_content_is_success_different_is_refused`、4 `one_bad_reference_fails_the_whole_batch`、5 `one_wider_agent_proposes_the_whole_batch`、6 `approval_applies_everything_in_one_commit`、7 `self_edit_adding_tool_waits`、8 `only_you_can_lift_a_ban`、9 `a_post_made_under_a_ban_keeps_it`、10 `edit_waiting_for_you_meets_a_newer_version`、11 `each_kind_of_widening_waits_and_strangers_are_refused`、12 `boss_edits_member_at_once`、13 `self_edit_text_takes_effect`、14 `narrow_edit_keeps_session`、15 `self_edit_after_web_page_notifies_with_undo`、16 `same_request_after_restart_adds_nothing`、17 `cut_around_approval_keeps_limits_and_live_together`、18 `approval_with_edit_applies_what_you_changed`、19 `editing_a_post_takes_in_the_wider_role`、20 `chat_widens_an_old_post_without_asking`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test team agent_propose:: crash_propose::`。绿 同命令。

### P15-A11

**试岗** · 批 2B · 无 kind · M · 43 轮 · 选替删组控 · [原件 L1210](../../tasks/p15-2b-team.json#L1210) · 原批 2B

- 设计 [模块 13.2](10-modules.md#L1163)，[读](../../tasks/p15-2b-team.json#L1222) `team-6`、`team-5`、`act-5`、`verify-1`、`runner-5-4`。A-47。
- 卡约 未保存岗位可试权限，重复提案只运行一次试岗并结算一次，不提前建正式岗。拒绝 重开相同待办时再次扣除试岗费用。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 9 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) AGT-03。片 team-2B-2。功能点名 —，例名反查 13.2，场景 —。

**只补验收**　原约　试岗可以不创建正式岗位，重复提案只跑一次。建议补入 cases 和对应施工组。在试岗结果提交前后重启，同一提案重发，检查临时身份没有进正式名单。理由与反例　试岗成功不能变成已经长期获权。
**验收差异**　`review_a11_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。同一提案只结算一次，批准前正式岗位数与版本数不增加，正确批准后由 P15-A10 验建岗。取证 `crates/agent-runner/tests/team/agent_trial.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-A10、P15-V01。隐式等 P15-G06。解锁 P15-A12、P15-A14、P15-X13。
- [上游](../../tasks/p15-2b-team.json#L1265) `would` ← P15-P05、`make` ← P15-A10、`create` ← P15-R08、`check` ← P15-V01、`rebody` ← P15-L07。直接使用者 P15-A12。
- 写集 owns `crates/agent-runner/src/agent/trial.rs`。edits `crates/agent-runner/src/agent/propose.rs`、`crates/agent-runner/src/agent/end.rs`。tests `crates/agent-runner/tests/team/agent_trial.rs`。[change](../../tasks/p15-2b-team.json#L1271) 2 项，[write](../../tasks/p15-2b-team.json#L1274) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-team.json#L1262) 1。[挑战 3](../../tasks/_p15-challenges.json#L24)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-team.json#L1276) 1=1,7、2=6、3=2,3、4=4,8,9、5=5。[点名](../../tasks/p15-2b-team.json#L1223) 1 `permission_table_asks_the_gate_eight_things`、2 `over_rights_runs_trial_and_puts_the_result_in_the_ask`、3 `no_trial_task_says_so`、4 `failed_trial_still_reaches_user`、5 `within_rights_runs_no_ability_trial_until_asked`、6 `within_rights_post_still_gets_the_free_table`、7 `unsaved_form_can_be_tried_without_creating`、8 `cut_around_trial_result_leaves_one_ask`、9 `same_proposal_twice_runs_the_trial_once`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test team agent_trial::`。绿 同命令。

### P15-A12

**团队和 org 工具，一次建整队** · 批 2B · 无 kind · M · 45 轮 · 选替删组控 · [原件 L1283](../../tasks/p15-2b-team.json#L1283) · 原批 2B

- 设计 [模块 13.2](10-modules.md#L1163)，[读](../../tasks/p15-2b-team.json#L1295) `team-7`、`team-6`、`team-1`、`ledger-1-1`、`ledger-12`。第 7 节（A-52 归 A19），第 6 节的工具说明和参数，A-88。triggers 和带触发的测试在 A15。
- 卡约 整队创建前核全部禁项及委派边，坏输入不留半队，私有团队共享受范围约束。拒绝 部分成员已落库后才发现未知限制类型。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 13 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) AGT-03、AGT-09。片 team-2B-2。功能点名 13.2，例名反查 —，场景 AT18、AT19。

**校正原义**　原约　org 管岗位和团队，整批核验后提交。换人规则写 org 可传 undo，本卡和 P15-A15 精确参数均未列。拟改 what、how 和涉及的契约说明。先以冻结参数和 CLI 撤销为准，核定是否保留工具撤销。若保留则另审两版参数，加互斥和长度检查。P15-A12 不能假设 P15-T05 已合，显式 +org。以下属另审新增。区分可用 agent 派活、可用 org 管岗、可借 message 叫醒。批量添加按实际每项动作复用管理权限判断。理由与反例　仅禁新增一个岗位却让建队夹带会绕过同一限制。
**验收差异**　`review_a12_contract`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。先验精确表与 CLI、工具的支持差异，真实撤换操作由 P15-A23 交。另审组再验下列情况。默认三人建队成功。严格禁止新增其中一岗则整批不落，岗位、团队、限额增量全零。批 3 P15-A15 再验触发器。取证 `crates/agent-runner/tests/team/team_build.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-A11、P15-A20、P15-L13。隐式等 P15-G06。解锁 P15-A14、P15-A15、P15-A22、P15-A23、P15-D13、P15-X13、P15-X21。
- [上游](../../tasks/p15-2b-team.json#L1356) `make` ← P15-A10、`state` ← P15-A20、`fit` ← P15-A11、`allowed` ← P15-A13、`put` ← P15-L13、`run_tool_suite` ← P15-D25。直接使用者 P15-A22、P15-A14。
- 写集 owns `crates/agent-runner/src/agent/team.rs`、`crates/agent-runner/src/tools/org.rs`。edits `crates/agent-runner/src/agent/store.rs`、`crates/agent-runner/src/artifact/store.rs`。tests `crates/agent-runner/tests/team/team_build.rs`、`crates/agent-runner/tests/team/crash_team.rs`。[change](../../tasks/p15-2b-team.json#L1363) 2 项，[write](../../tasks/p15-2b-team.json#L1366) 2 项。
- 整卡附项 [benign](../../tasks/p15-2b-team.json#L1352) 3、[evidence](../../tasks/p15-2b-team.json#L1353) 1。[挑战 3](../../tasks/_p15-challenges.json#L25)。外环[主责 / by](goal-outer.md) 0 / 10。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-team.json#L1369) 1=1、2=2,3,12,9,8、3=4、4=10,11、5=5,6,7、6=13。[点名](../../tasks/p15-2b-team.json#L1296) 1 `org_tool_text_is_exact_and_passes_the_contract`、2 `one_call_builds_a_team_of_three_and_asks_nothing`、3 `a_bad_member_builds_nothing`、4 `unknown_kind_in_never_builds_nothing`、5 `member_prompt_opens_with_rules_role_prompt_roster_and_shared`、6 `post_writes_only_its_root_and_extra_folders`、7 `shared_file_of_private_team_readable`、8 `team_cap_does_not_stop_other_teams`、9 `six_departments_of_fifteen_keep_their_walls_and_stay`、10 `several_departments_get_written_edges`、11 `one_team_still_gives_work_freely`、12 `cut_around_team_build_then_resend_keeps_counts`、13 `org_runs_every_other_action`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test team team_build:: crash_team::`。绿 同命令。

### P15-A13

**找合适的 agent** · 批 2B · 无 kind · M · 39 轮 · 选替删组控 · [原件 L1577](../../tasks/p15-2b-team.json#L1577) · 另审，若采纳在原批骨架前定兼容面，批 2B

- 设计 [模块 13.2](10-modules.md#L1163)，[读](../../tasks/p15-2b-team.json#L1589) `team-8`、`team-2`、`flow-11`、`team-4`。第 8 节，含 A-98 的 record.rs（名单里带上它归 A22）、on_ended 里记的那条 finished。把 allowed 和 Others that fit 接进 A-10。A-100 里叫人、转交那行。
- 卡约 按能力与历史选可委派岗位，新人有公平入口，不合规委派不换负责人也不发信。拒绝 只按历史成绩选择已停用的最佳岗位。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 19 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) AGT-05。片 team-2B-2。功能点名 13.3，例名反查 13.3，场景 —。

**另审增量**　原约　allowed 查跨项目和 assign，call.rs 另沿 parent_run 防环，across 单管跨项目，默认对话允许发往任意岗位。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。按需在派活判断加入宿主允许边，先过滤再排序，同样供点名、自动、替换后的最终岗位和转交使用。保留默认消息的 across 判断。保留 P15-G06 创建的 end.rs 与 P15-A05、P15-A08 的已有收尾分支。串行叠加后同跑三原组。理由与反例　明确禁派时不能通过评分最好的人、旧别名或自动回退临时助手绕过。
**验收差异**　`review_a13_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。默认 delegation_follows_project_team_tree_and_written_edges 不变。严格名单中落选的岗位即便评分最高也不出现在候选，旧别名解析后不合规拒绝且不建任务。取证 `crates/agent-runner/tests/team/agent_find.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-A04、P15-A07、P15-F18。隐式等 P15-G06。解锁 P15-A10、P15-A19、P15-A21、P15-S23、P15-W26、P15-X13。
- [上游](../../tasks/p15-2b-team.json#L1672) `choose` ← P15-F18、`gate` ← P15-A01、`call` ← P15-A04、`share` ← P15-L03、`since` ← P15-L10、`outcome` ← P15-R09。直接使用者 P15-A19、P15-A10、P15-A20、P15-A12、P15-A22、P15-A23、P15-A21、P15-W26、P15-S23、P15-A17。
- 写集 owns `crates/agent-runner/src/agent/find.rs`、`crates/agent-runner/src/agent/record.rs`。edits `crates/agent-runner/src/agent/call.rs`、`crates/agent-runner/src/agent/hand.rs`、`crates/agent-runner/src/agent/end.rs`。tests `crates/agent-runner/tests/team/agent_find.rs`。[change](../../tasks/p15-2b-team.json#L1679) 3 项，[write](../../tasks/p15-2b-team.json#L1683) 2 项。
- 整卡附项 [benign](../../tasks/p15-2b-team.json#L1669) 4。[挑战 4](../../tasks/_p15-challenges.json#L26)。外环[主责 / by](goal-outer.md) 0 / 7。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-team.json#L1686) 1=2,8、2=1,3、3=4,5、4=6,7、5=15,19、6=16,17,18、7=9,10、8=12,11,13,14。[点名](../../tasks/p15-2b-team.json#L1590) 1 `six_questions_each_find_the_right_post`、2 `each_hard_condition_rules_a_post_out`、3 `ties_break_team_words_load_cost_name`、4 `record_counts_what_a_person_would`、5 `newcomer_has_a_record_too`、6 `fifty_posts_cost_as_many_queries_as_one`、7 `picking_follows_the_same_record`、8 `pinned_post_is_never_swapped`、9 `disabled_post_names_up_to_two_others_that_fit`、10 `replaced_name_leads_to_the_new_post`、11 `nobody_fits_falls_back_to_temporary`、12 `auto_gives_the_task_to_the_post_and_says_why`、13 `auto_pick_is_written_with_the_task`、14 `cut_around_pick_leaves_both_or_neither`、15 `delegation_follows_project_team_tree_and_written_edges`、16 `cannot_delegate_back_up_the_chain`、17 `child_can_question_lead`、18 `same_agent_twice_in_parallel_ok` ✓、19 `hand_over_follows_the_same_edges`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test team agent_find::`。绿 同命令。

### P15-A14

**agent、team 命令行** · 批 2B · 无 kind · M · 48 轮 · 选替删组控 · [原件 L1765](../../tasks/p15-2b-team.json#L1765) · 另审，若采纳在原批骨架前定兼容面，批 2B

- 设计 [模块 13.2](10-modules.md#L1163)，[读](../../tasks/p15-2b-team.json#L1777) `team-6`、`team-1`、`00-12`、`00-7`、`runner-16`。第 6 节的命令行（board 归 A17）。A-85、A-93。
- 卡约 命令行团队导入导出可回放，通知撤销行可直接运行，会话请求重启用户停岗须审批。拒绝 会话借命令行入口冒充本人恢复被停岗位。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 15 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) AGT-03、AGT-09。片 team-2B-2。功能点名 13.5，例名反查 —，场景 —。

**另审增量**　原约　命令行支持导入、使用、转正和换人，会话重开本人停岗会进待办。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。受限会话通过命令行调用与工具请求共享来源和宿主上限，个人直接管理保留原权利。理由与反例　模型可以经命令绕开工具的显示名单。
**验收差异**　`review_a14_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。普通本人操作和导入回放不变。严格禁止临时委派时，会话借 CLI 派临时工零子运行，允许的指定 writer 可接一次。被禁建岗时 promote 和整队导入零新增。取证 `crates/agent-cli/tests/team/cmd_agent.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-A11、P15-A12、P15-A22、P15-A23、P15-R23、P15-S03。隐式等 P15-G06、P15-X11、P15-X44、P15-X49。解锁 P15-D13、P15-X13、P15-X17、P15-X21、P15-X28、P15-X30、P15-X42。
- [上游](../../tasks/p15-2b-team.json#L1846) `connect` ← P15-S03、`call` ← P15-R23、`OPENAGENT_SESSION` ← P15-B37、`TeamCmd` ← P15-A12、`List` ← P15-A22。直接使用者 P15-X11、P15-X28、P15-X15。
- 写集 owns `crates/agent-cli/src/cmd/agent.rs`、`crates/agent-cli/src/cmd/team.rs`。tests `crates/agent-cli/tests/team/cmd_agent.rs`。[change](../../tasks/p15-2b-team.json#L1852) 0 项，[write](../../tasks/p15-2b-team.json#L1853) 2 项。
- 整卡附项 [benign](../../tasks/p15-2b-team.json#L1842) 3、[evidence](../../tasks/p15-2b-team.json#L1843) 1。[挑战 2](../../tasks/_p15-challenges.json#L27)。外环[主责 / by](goal-outer.md) 0 / 34。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-team.json#L1856) 1=1,14、2=2,13、3=3,4、4=5、5=6,12、6=7,8,9、7=10,11。组外 15。[点名](../../tasks/p15-2b-team.json#L1778) 1 `every_agent_and_team_action_has_a_command`、2 `add_list_show_and_stop_from_the_terminal_ask_nothing`、3 `server_errors_are_printed_as_is_with_exit_one`、4 `undo_line_from_the_notice_runs_as_written`、5 `work_commands_really_run`、6 `promote_and_swap_from_the_terminal`、7 `team_commands_really_run`、8 `a_post_moves_into_a_team_and_out_again`、9 `moving_to_nowhere_or_taking_the_lead_away_is_refused`、10 `team_in_a_file_goes_in_and_comes_out_the_same`、11 `same_file_twice_adds_no_version`、12 `waiting_lists_results_nobody_has_picked_up`、13 `a_session_shell_reopening_what_you_stopped_becomes_a_todo`、14 `first_command_starts_the_background_process`、15 `openagent_list_shows_standing_agents` ✓。
- linux、macos、windows。红 `cargo nextest run -p agent-cli --test team cmd_agent::`。绿 同命令。

### P15-A19

**message 工具和送达规则** · 批 2B · 无 kind · S · 53 轮 · 组控复 · [原件 L854](../../tasks/p15-2b-team.json#L854) · P15-G04 前定边界，批 2B 验

- 设计 [模块 13.3](10-modules.md#L1188)，[读](../../tasks/p15-2b-team.json#L866) `team-9`、`team-7`、`team-10`、`00-11`。message 工具，A-52、A-67。A-65 里跨项目那句（用 P15-A13 的 allowed）。
- 卡约 按用户、上级和团队关系投递，跨项目受名单限制，改投上级经重启只送一次。拒绝 负责人停用后改投未获跨项目许可的代理。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 7 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) MSG-02、MSG-03。片 team-2B-2。功能点名 14.1，例名反查 14.1，场景 —。

**校正原义**　原约　what 和设计 A-65 写 allowed，P15-A13 的签名、P15-A19 notes、how.steps 与 mail_inside_the_project_is_free 只要求 across。拟改下列指明的字段。把跨项目消息判断统一写成 across。派活和转交走 allowed 核 assign，只有新派活另查防环。负责人换人或转上级时按最终收件人重查跨项目权限和适用的 A-31。理由与反例　混用会错误拒绝同项目互信，或漏掉改投后的跨项目越界。
**验收差异**　`review_a19_contract`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。沿用 x 只能委派 y 但能与 z 互信的原例。保留 team_mail_climbs_when_the_lead_is_disabled，新收件人在 p2 且未许可时 messages、唤醒数均不增加。无须修改断言。取证 `crates/agent-runner/tests/team/tool_message.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-A13。隐式等 P15-G06。解锁 P15-S46、P15-X13。
- [上游](../../tasks/p15-2b-team.json#L901) `post` ← P15-A03、`across` ← P15-A13、`now` ← P15-A01、`lend` ← P15-A04、`run_tool_suite` ← P15-D25、`tell` ← P15-G04。直接使用者 P15-S46。
- 写集 owns `crates/agent-runner/src/tools/message.rs`。edits `crates/agent-runner/src/message/cmd.rs`、`crates/agent-runner/src/message/store.rs`。tests `crates/agent-runner/tests/team/tool_message.rs`、`crates/agent-runner/tests/team/crash_climb.rs`。[change](../../tasks/p15-2b-team.json#L907) 2 项，[write](../../tasks/p15-2b-team.json#L910) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-team.json#L898) 2。[挑战 4](../../tasks/_p15-challenges.json#L32)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-team.json#L912) 1=1,4、2=3、3=5,6、4=2,7。[点名](../../tasks/p15-2b-team.json#L867) 1 `message_tool_text_is_exact_and_passes_the_contract`、2 `team_mail_climbs_when_the_lead_is_disabled`、3 `child_message_to_user_goes_to_its_lead`、4 `top_task_message_to_user_reaches_you`、5 `another_project_needs_the_talk_list`、6 `mail_inside_the_project_is_free`、7 `cut_around_climbing_mail_sends_it_once`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test team tool_message:: crash_climb::`。绿 同命令。

### P15-A20

**停用、暂停、归档、复制、接着开** · 批 2B · 无 kind · M · 44 轮 · 选替删组控 · [原件 L1102](../../tasks/p15-2b-team.json#L1102) · 原批 2B

- 设计 [模块 13.2](10-modules.md#L1163)，[读](../../tasks/p15-2b-team.json#L1114) `team-6`、`team-1`、`team-9`、`team-8`、`ledger-7-1`。A-46（列出触发归 A15）、A-49、A-75、A-76，岗位和团队一样。A-48 的 on_answer，agent:nobody: 和 agent:hops: 两种（A-63 的待办答了怎样）。已经更严的状态不改（A-2）。A-100 里打开旧的、停下的那一步归谁、按旧名字停用改它多说一句。
- 卡约 停用不接受新派工，用户暂停不可自行恢复，重新开放时积压消息合并唤醒。拒绝 被暂停的代理用自身命令重新启用岗位。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 16 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) AGT-03。片 team-2B-2。功能点名 —，例名反查 —，场景 —。

**只补验收**　原约　暂停、停用、归档、恢复有独立状态，不能重开本人停过的岗。建议补入 cases 和对应施工组。叠加已保留系统结果、普通信与在途尝试，核暂停转停用再恢复。紧急全停另走原通路。理由与反例　退掉普通信时若丢掉已有交付，已完成工作会被重复做。
**验收差异**　`review_a20_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。暂停时普通信积存，改停用退普通信，交付保留。恢复后待交付结果只达一次，归档后 pause 不会放宽。成员不能越过用户重开。取证 `crates/agent-runner/tests/team/agent_state.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-A08、P15-A10。隐式等 P15-G06。解锁 P15-A12、P15-S25、P15-X13、P15-X30。
- [上游](../../tasks/p15-2b-team.json#L1185) `beyond` ← P15-A10、`pick` ← P15-A13、`sweep` ← P15-A08、`ask` ← P15-L07、`propose` ← P15-L08、`by_text` ← P15-L07。直接使用者 P15-A12、P15-A22、P15-A23、P15-S25。
- 写集 owns `crates/agent-runner/src/agent/state.rs`。edits `crates/agent-runner/src/agent/cmd.rs`、`crates/agent-runner/src/agent/propose.rs`、`crates/agent-runner/src/agent/end.rs`、`crates/agent-runner/src/message/wake.rs`、`crates/agent-runner/src/stop/active.rs`。tests `crates/agent-runner/tests/team/agent_state.rs`、`crates/agent-runner/tests/team/crash_state.rs`。[change](../../tasks/p15-2b-team.json#L1192) 5 项，[write](../../tasks/p15-2b-team.json#L1198) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-team.json#L1182) 3。[挑战 5](../../tasks/_p15-challenges.json#L33)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-team.json#L1200) 1=15,11、2=1,2、3=3,4,12、4=7,14、5=16、6=8,9、7=10,13、8=5,6。[点名](../../tasks/p15-2b-team.json#L1115) 1 `disabled_agent_has_one_ask`、2 `paused_and_disabled_posts_say_different_things`、3 `enable_again_releases_held_steps`、4 `opening_it_again_gives_the_name_back`、5 `stopped_halfway_after_a_swap_asks_nobody`、6 `stopping_by_the_old_name_says_who_goes_on`、7 `mail_kept_while_paused_wakes_it_on_resume`、8 `agent_resumes_what_it_paused_itself`、9 `agent_cannot_reopen_what_you_stopped`、10 `copy_and_archive`、11 `reason_for_stopping_is_kept_and_said`、12 `cut_around_reopen_releases_all_or_none`、13 `copy_of_a_wider_post_waits_for_you`、14 `mail_waiting_for_a_paused_post_goes_back_when_it_is_disabled`、15 `pausing_an_archived_post_changes_nothing`、16 `hops_answer_lets_them_go_on_or_closes_the_thread`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test team agent_state:: crash_state::`。绿 同命令。

### P15-A21

**图里也能自动挑岗位。给规划方的名单** · 批 2B · 无 kind · M · 43 轮 · 选替删组控 · [原件 L1697](../../tasks/p15-2b-team.json#L1697) · 另审，若采纳在原批骨架前定兼容面，批 2B

- 设计 [模块 13.2](10-modules.md#L1163)，[读](../../tasks/p15-2b-team.json#L1709) `team-8`、`route-7-2`、`runner-5-4`。A-86、A-87。A-100 里名单不列旧的。
- 卡约 图中自动选岗核可用连接与派工权，重试保持原岗，替换后不再选旧岗。拒绝 把自动选择标记当成具体岗位名落库。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 7 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) AGT-05。片 team-2B-2。功能点名 —，例名反查 —，场景 —。

**另审增量**　原约　auto_with_nobody_fitting_still_runs 默认找不到岗位可以退到临时助手。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。把固定拓扑和固定人选分开。明确要求受审岗位时，筛候选并核最终绑定，缺人进入已有可解释等待或拒绝，不能退临时。理由与反例　同一张图内仍可能自动换身份。
**验收差异**　`review_a21_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。普通 auto 无候选照原例运行。受限步骤遇岗位被换掉或停用，零临时任务、零越权模型请求，恢复获准岗位后仅原步骤启动。取证 `crates/agent-runner/tests/team/agent_roster.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-A13、P15-F19、P15-W04。隐式等 P15-G06。解锁 P15-R33、P15-X13。
- [上游](../../tasks/p15-2b-team.json#L1746) `pick` ← P15-A13、`allowed` ← P15-A13、`admit` ← P15-R12、`store` ← P15-W04、`roles` ← P15-B16、`CheckCtx` ← P15-F19。直接使用者 —。
- 写集 owns `crates/agent-runner/src/agent/roster.rs`。edits `crates/agent-runner/src/drive/admit.rs`、`crates/agent-runner/src/task/create.rs`。tests `crates/agent-runner/tests/team/agent_roster.rs`。[change](../../tasks/p15-2b-team.json#L1753) 2 项，[write](../../tasks/p15-2b-team.json#L1756) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-team.json#L1742) 1、[evidence](../../tasks/p15-2b-team.json#L1743) 1。[挑战 3](../../tasks/_p15-challenges.json#L34)。外环[主责 / by](goal-outer.md) 0 / 3。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-team.json#L1758) 1=1,2、2=3、3=6、4=5、5=7,4。[点名](../../tasks/p15-2b-team.json#L1710) 1 `auto_step_goes_to_the_post_with_the_connection`、2 `auto_with_nobody_fitting_still_runs`、3 `next_try_keeps_the_same_post`、4 `replaced_post_is_off_the_list_and_auto_moves_on`、5 `auto_is_not_a_name`、6 `cut_around_an_auto_start`、7 `roster_lists_only_what_the_sender_can_use`。
- linux。红 `cargo nextest run -p agent-runner --features testkit --test team agent_roster::`。绿 同命令。

### P15-A22

**临时帮手转正。名单里带成绩。人数到顶先问你** · 批 2B · 无 kind · M · 46 轮 · 选替删组控 · [原件 L1377](../../tasks/p15-2b-team.json#L1377) · 另审，若采纳在原批骨架前定兼容面，批 2B

- 设计 [模块 13.2](10-modules.md#L1163)，[读](../../tasks/p15-2b-team.json#L1389) `team-6`、`team-7`、`team-8`、`team-1`、`ledger-7-1`。A-97。A-95 里没写就照提的岗位填的几样、A-96 的人数（都在 propose.rs）。List、Get 带上 A-98 的成绩，谁看不到。
- 卡约 帮手转正沿用实跑配置且不中断当前任务，恢复旧岗也计人数，外人看不到成绩明细。拒绝 只在新建时检查人数，重启旧岗位突破上限。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 13 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) AGT-11、AGT-03。片 team-2B-2。功能点名 13.2，例名反查 —，场景 —。

**另审增量**　原约　转正从实际尝试提取配置，权限重审，不复制聊天和记忆，不改变原子任务。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。保留 promote 的含义。若本次只准临时使用，禁止转正。允许转正也只把已核实可长期解析的依赖写入新配置，临时草稿、一次性凭证不得隐式升格。理由与反例　保留一个运行中的任务与创建以后能重用的新身份有不同费用、数据与授权。
**验收差异**　`review_a22_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。保留 running_helper_goes_on_after_promotion 与 cut_around_promotion_leaves_one_or_none。用只有任务内可用的工具做负例，列明依赖且零建岗。去掉或另获长期安装后重试只建一次，原任务去向和结算不动。本卡用依赖可持久化与否的夹具，无须等 P15-T27。转正待批后撤建岗权，重开点原待办仍零新增。有效授权仍允许原工作清理后批准。取证 `crates/agent-runner/tests/team/agent_promote.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-A12。隐式等 P15-G06。解锁 P15-A14、P15-X13。
- [上游](../../tasks/p15-2b-team.json#L1448) `beyond` ← P15-A10、`records` ← P15-A13、`set` ← P15-A20、`team` ← P15-A12、`of` ← P15-R38、`propose` ← P15-L08。直接使用者 P15-A14。
- 写集 owns `crates/agent-runner/src/agent/promote.rs`。edits `crates/agent-runner/src/agent/cmd.rs`、`crates/agent-runner/src/agent/propose.rs`、`crates/agent-runner/src/agent/state.rs`、`crates/agent-runner/src/agent/team.rs`、`crates/agent-runner/src/tools/org.rs`。tests `crates/agent-runner/tests/team/agent_promote.rs`。[change](../../tasks/p15-2b-team.json#L1455) 5 项，[write](../../tasks/p15-2b-team.json#L1461) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-team.json#L1445) 4。[挑战 5](../../tasks/_p15-challenges.json#L35)。外环[主责 / by](goal-outer.md) 0 / 4。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-team.json#L1463) 1=1,5、2=3、3=2,4、4=6,7,8、5=9,11、6=10、7=12,13。[点名](../../tasks/p15-2b-team.json#L1390) 1 `promoted_helper_keeps_what_it_ran_with`、2 `promoting_never_widens`、3 `promote_refusals_are_exact_and_build_nothing`、4 `running_helper_goes_on_after_promotion`、5 `cut_around_promotion_leaves_one_or_none`、6 `post_fills_in_what_it_left_out`、7 `planner_for_the_team_asks_nothing`、8 `your_own_posts_are_not_filled_in` ✓、9 `fifty_first_agent_waits_for_you`、10 `opening_a_stopped_one_counts_too`、11 `you_can_build_as_many_as_you_like` ✓、12 `list_and_get_carry_the_record`、13 `strangers_see_names_not_records`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test team agent_promote::`。绿 同命令。

### P15-A23

**换人一步到位** · 批 2B · 无 kind · M · 46 轮 · 选替删组控 · [原件 L1472](../../tasks/p15-2b-team.json#L1472) · 另审，若采纳在原批骨架前定兼容面，批 2B

- 设计 [模块 13.2](10-modules.md#L1163)，[读](../../tasks/p15-2b-team.json#L1484) `team-6`、`team-1`、`team-8`、`runner-7`、`ledger-7-1`。A-99（定时规则归 A15）、A-103。A-100 从头到尾走一遍。
- 卡约 换岗同次迁移应移项并核团队禁令，撤销仅还原原迁移内容，后续费用归新岗。拒绝 按新岗全部记录撤销，误动交接后新建任务。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 16 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) AGT-11、AGT-03。片 team-2B-2。功能点名 13.2，例名反查 —，场景 —。

**另审增量**　原约　换人同事务移交，超权或丢禁项要批准，部分在途工作不移交。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。严格模式要表达是否允许跟接替者。只按原岗的约束随工作保留，换人不能改成允许新岗。普通别名照原规则再查最终目标。理由与反例　只留岗位名会使交接成为未审批的实现替换。
**验收差异**　`review_a23_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。普通接替与回滚只迁回原迁移集。严格指定原岗的工作不得静默交给接任者，停在可解释状态。断电后不多扣费，不带走 peer 工作。次日规则归 P15-A15。撤换只回迁该次变动，工具参数分歧见 P15-A12。真正终端在 P15-A14 交。取证 `crates/agent-runner/tests/team/agent_replace.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-A12、P15-W04。隐式等 P15-G06。解锁 P15-A14、P15-A15、P15-S25、P15-X13。
- [上游](../../tasks/p15-2b-team.json#L1555) `wider` ← P15-A02、`beyond` ← P15-A10、`set` ← P15-A20、`record` ← P15-A13、`list` ← P15-P04、`active` ← P15-L12。直接使用者 P15-A15、P15-S16、P15-S25。
- 写集 owns `crates/agent-runner/src/agent/replace.rs`。edits `crates/agent-runner/src/agent/store.rs`。tests `crates/agent-runner/tests/team/agent_replace.rs`。[change](../../tasks/p15-2b-team.json#L1562) 1 项，[write](../../tasks/p15-2b-team.json#L1564) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-team.json#L1552) 4。[挑战 6](../../tasks/_p15-challenges.json#L36)。外环[主责 / by](goal-outer.md) 0 / 4。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-team.json#L1566) 1=7、2=1,10、3=3、4=2,4,5,6,14、5=11,12、6=8,9、7=13,15、8=16。[点名](../../tasks/p15-2b-team.json#L1485) 1 `swap_moves_everything_in_one_commit`、2 `swap_within_your_team_asks_nothing`、3 `deputy_takes_over_without_a_loop`、4 `swap_that_widens_or_drops_a_ban_waits`、5 `a_ban_on_the_team_counts_when_swapping_across_teams`、6 `swapping_out_what_you_stopped_waits_for_you`、7 `swap_refusals_are_exact`、8 `swapping_back_undoes_it`、9 `undo_puts_back_only_what_moved`、10 `cut_around_a_swap_is_all_or_nothing`、11 `stopped_steps_and_kept_mail_go_on_with_the_new_one`、12 `friends_held_work_is_not_handed_over`、13 `reply_names_what_does_not_move`、14 `you_can_swap_any_two_without_a_question`、15 `swap_after_reading_outside_tells_you_with_undo`、16 `your_own_work_moves_without_a_question`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test team agent_replace::`。绿 同命令。

### P15-A15

**整队带定时，建之前先试，第二天找对岗位** · 批 3 · 无 kind · M · 69 轮 · 选替删组控 · [原件 L6](../../tasks/p15-3-team.json#L6) · 另审，若采纳在原批骨架前定兼容面，批 3

- 设计 [模块 13.2](10-modules.md#L1163)，[读](../../tasks/p15-3-team.json#L18) `team-7`、`team-6`、`auto-7`、`runner-11`。org 加 triggers。A-44 第 3 步在保存点里试跑触发、第 5 步建触发，A-48 点头时一起建。A-46 停用时列出触发。A-99 里定时规则跟着换。第 7 节带触发走一遍。岗位在、停用、归档、回滚过，重启后各一次。
- 卡约 团队获准后岗位、规则、限额一起生效，换岗后次日任务到达现任。拒绝 批准事务中断只写定时规则而未激活岗位。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 14 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) AGT-09、AGT-10。片 team-3。功能点名 —，例名反查 —，场景 —。

**另审增量**　原约　建队带规则可同次生效，次日随换人而派。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。若补 org 撤换需与 P15-A12 同步精确表，保留 triggers 和长度上限。严格指定本人、允许跟随岗位交接两种选择分开。登记和触发时都核对实际接手者与来源约束。理由与反例　定时运行会在原上下文消失后叫醒另一位执行者。
**验收差异**　`review_a15_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。按原合同跟随时次日只派新岗一次。硬限定原岗时接任者零启动，提示授权者处理。重放不重复提问或再开旧运行。取证 `crates/agent-runner/tests/team/agent_next_day.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-A12、P15-A23、P15-W13、P15-W24。隐式等 P15-G07、P15-X15、P15-X37、P15-X45、P15-X51。解锁 P15-D13、P15-X17、P15-X21。
- [上游](../../tasks/p15-3-team.json#L81) `add` ← P15-W13、`reassign` ← P15-W24、`propose` ← P15-A10、`replace` ← P15-A23、`set_limit` ← P15-L03。直接使用者 —。
- 写集 edits `crates/agent-runner/src/agent/propose.rs`、`crates/agent-runner/src/agent/team.rs`、`crates/agent-runner/src/agent/state.rs`、`crates/agent-runner/src/agent/replace.rs`、`crates/agent-runner/src/tools/org.rs`、`crates/agent-runner/tests/team/team_build.rs`。tests `crates/agent-runner/tests/team/agent_next_day.rs`。[change](../../tasks/p15-3-team.json#L87) 6 项，[write](../../tasks/p15-3-team.json#L94) 0 项。
- 整卡附项 [benign](../../tasks/p15-3-team.json#L78) 2。[挑战 6](../../tasks/_p15-challenges.json#L28)。外环[主责 / by](goal-outer.md) 0 / 11。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-team.json#L95) 1=4,14、2=3、3=7,11,5、4=2,1,12、5=6、6=8,9、7=10,13。[点名](../../tasks/p15-3-team.json#L19) 1 `approved_team_gets_trigger_and_limits_at_once`、2 `proposed_team_has_no_trigger_yet`、3 `bad_second_trigger_builds_nothing`、4 `org_tool_gains_triggers`、5 `a_week_runs_by_itself_and_asks_nothing`、6 `lead_hires_someone_for_a_daily_job_without_a_click`、7 `next_day_work_goes_to_the_post`、8 `disabling_lists_the_schedules_that_point_at_it`、9 `disabled_or_archived_post_next_day_asks_once_each`、10 `a_swap_moves_the_schedules_too`、11 `rolled_back_post_next_day_uses_the_current_version`、12 `cut_around_approval_keeps_triggers_and_live_together`、13 `cut_around_a_swap_with_schedules`、14 `find_tool_finds_org_and_message` ✓。
- —。红 `cargo nextest run -p agent-runner --features testkit --test team agent_next_day:: team_build::`。绿 同命令。

### P15-A16

**消息的边界** · 批 4 · 无 kind · M · 81 轮 · 组控复 · [原件 L6](../../tasks/p15-4-team.json#L6) · 另审，若采纳在原批骨架前定兼容面，批 4

- 设计 [模块 13.3](10-modules.md#L1188)，[读](../../tasks/p15-4-team.json#L18) `team-9`、`team-4`、`team-1`、`team-3`。A-63、A-64、A-66，A-65 里广播那半。
- 卡约 无人介入的对谈达到四十条暂停询问，放行时断电不丢消息也不授新权。拒绝 借转发者身份让消息隐式扩大收件者权限。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 8 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) MSG-04。片 team-4。功能点名 14.4，例名反查 14.4，场景 —。

**另审增量**　原约　team_broadcast_reaches_the_lead_unless_everyone 与限流合并处理广播，talk 并非任意有向私聊表。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。仅对启用严格通信的团队，在发送、展开广播、积压释放和唤醒前按最终收件人重核业务边及改投来源，禁止借同主题转发。理由与反例　单点权限判断在广播扩散、岗位更换和延迟释放时会过时。
**验收差异**　`review_a16_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。只允许 x 到 y 的业务消息，y 回发、经团队转给 z 或撤销后释放的旧信都不得触发不合规唤醒。默认同项目互发仍通过，系统结果和审计仍达。取证 `crates/agent-runner/tests/team/message_limits.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-A08。隐式等 P15-G08、P15-X18。解锁 P15-X21。
- [上游](../../tasks/p15-4-team.json#L57) `sweep` ← P15-A08、`on_answer` ← P15-A10、`drain` ← P15-A03、`ask` ← P15-L07、`get` ← P15-L13。直接使用者 P15-X18。
- 写集 owns `crates/agent-runner/src/message/limits.rs`。edits `crates/agent-runner/src/message/store.rs`、`crates/agent-runner/src/message/wake.rs`。tests `crates/agent-runner/tests/team/message_limits.rs`。[change](../../tasks/p15-4-team.json#L63) 2 项，[write](../../tasks/p15-4-team.json#L66) 1 项。
- 整卡附项 [benign](../../tasks/p15-4-team.json#L54) 2。[挑战 3](../../tasks/_p15-challenges.json#L29)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-team.json#L68) 1=1、2=2、3=3,8、4=4、5=6,5、6=7。[点名](../../tasks/p15-4-team.json#L19) 1 `forty_on_one_thread_without_you_stops_and_asks`、2 `more_than_sixty_an_hour_wait_and_drip_every_ten_minutes`、3 `burst_of_100_all_delivered`、4 `only_the_latest_unread_progress_is_kept`、5 `cross_team_same_project_ok` ✓、6 `team_broadcast_reaches_the_lead_unless_everyone`、7 `a_message_never_grants_anything`、8 `cut_while_releasing_held_mail_loses_none`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test team message_limits::`。绿 同命令。

### P15-A17

**六件事分开记，看板数据** · 批 4 · 无 kind · M · 77 轮 · 组定控 · [原件 L76](../../tasks/p15-4-team.json#L76) · 原批 4

- 设计 [模块 13.4](10-modules.md#L1203)，[读](../../tasks/p15-4-team.json#L88) `team-10`、`team-11`、`team-9`、`connect-14`。第 10 节（A-67 里 message 那半归 A19）、第 11 节，openagent agent board。
- 卡约 顶层结果只通知一次，子任务批准独立可达，看板区分完成和未送达。拒绝 重试通知时重新执行已结算的子任务。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 11 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) MSG-03、MSG-06。片 web-4。功能点名 14.5，例名反查 14.5，场景 —。

**保留理由**　用 `parent_gone_next_day_still_one_send_and_one_charge` 锁住“重开跑完”的实际结果。与 `child_approval_reaches_user_directly` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 重试通知时重新执行已结算的子任务 仍能过，重开此卡断言与实跑证据。

- 等 P15-A07、P15-C16、P15-R31、P15-R45。隐式等 P15-G08、P15-X20、P15-X50。解锁 P15-S17、P15-X21。
- [上游](../../tasks/p15-4-team.json#L139) `brief` ← P15-R31、`delivery` ← P15-C16、`after` ← P15-R45、`records` ← P15-A13、`hand_over` ← P15-A07、`share` ← P15-L03。直接使用者 P15-S16、P15-S17。
- 写集 owns `crates/agent-runner/src/agent/trail.rs`、`crates/agent-runner/src/agent/board.rs`。edits `crates/agent-runner/src/agent/cmd.rs`、`crates/agent-cli/src/cmd/agent.rs`、`crates/agent-cli/tests/team/cmd_agent.rs`。tests `crates/agent-runner/tests/team/agent_trail.rs`、`crates/agent-runner/tests/team/agent_board.rs`。[change](../../tasks/p15-4-team.json#L146) 3 项，[write](../../tasks/p15-4-team.json#L150) 2 项。
- 整卡附项 [benign](../../tasks/p15-4-team.json#L136) 2。[挑战 4](../../tasks/_p15-challenges.json#L30)。外环[主责 / by](goal-outer.md) 0 / 5。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-team.json#L153) 1=3,1,2、2=4,5、3=7、4=6,10、5=8,9、6=11。[点名](../../tasks/p15-4-team.json#L89) 1 `only_the_top_task_tells_you`、2 `child_approval_reaches_user_directly` ✓、3 `six_moments_fill_in_one_by_one`、4 `failed_notice_retries_only_the_notice`、5 `parent_gone_next_day_still_one_send_and_one_charge`、6 `board_shows_every_field_in_at_most_eight_queries`、7 `lane_is_the_first_that_matches_from_the_top`、8 `done_but_not_delivered_is_marked_on_the_card`、9 `every_task_has_exactly_one_owner`、10 `board_works_while_all_slots_full`、11 `agent_board_prints_the_lanes`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test team agent_trail:: agent_board:: && cargo nextest run -p agent-cli --test team cmd_agent::`。绿 同命令。
