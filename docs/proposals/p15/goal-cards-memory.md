# memory · 26 张主记录

[首页](goal.md) · [字段规则与全卡索引](goal-index.md) · [执行模板](goal-execute.md) · [依赖](goal-schedule.md) · [专题](goal-components.md)

取 c5a21d0。条目中的“验收差异”是审议编号，纠正文义优先沿用原例，提议增量未生效。按原文件内 cases 从 1 开始，施工一栏左边为步骤，右边为用例位置，✓ 为原 expect: pass。点原件看完整输入和步骤，不以转述重写期望。

### P15-N02

**存、改、连线** · 批 4 · 无 kind · L · 74 轮 · 选删控 · [原件 L6](../../tasks/p15-4-memory.json#L6) · 原批 4

- 设计 [模块 14.1](10-modules.md#L1221)，[读](../../tasks/p15-4-memory.json#L18) `memory-1-1`、`memory-1-3`、`memory-2-2`、`memory-2-3`、`00-6`。第 1 节（cache/history.db 归 N07，1.4 归 N27），N-11 到 N-13，N-77、N-79。store::{links, rivals}。N-108 那张表。
- 卡约 并发修订只有一个版本生效，旧版保留关联但退出检索，断电后同样唯一。拒绝 只新增版本而保留旧版活跃索引。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 23 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) MEM-01、MEM-02、MSG-05。片 memory-4。功能点名 15.1，例名反查 15.1，场景 —。

**保留理由**　撞上同名条目时次序判反，或只认样例里的依据组合，候选碰候选、过期碰更软、见过没见过混着来。用 `kept_preference_moves_over_in_one_step` 锁住“你 edit P1，只给编号，①不断电 ②断在 db.commit.before ③断在 db.commit.after，各自重开”的实际结果。与 `no_key_still_saved` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 只新增版本而保留旧版活跃索引 仍能过，重开此卡断言与实跑证据。

- 等 P15-K03。隐式等 P15-G08。解锁 P15-C36、P15-N03、P15-N04、P15-N07、P15-N11、P15-N14、P15-X21。
- [上游](../../tasks/p15-4-memory.json#L117) `v5.sql` ← P15-G08、`terms::index` ← P15-K03、`Tx` ← P15-R01、`rusqlite`。直接使用者 P15-C36、P15-S15、P15-N03、P15-N27、P15-N04、P15-N24、P15-N07、P15-N11、P15-N14、P15-N28、P15-N29、P15-N17。
- 写集 owns `crates/agent-runner/src/memory/store.rs`、`crates/agent-runner/src/memory/noted.rs`。tests `crates/agent-runner/tests/memory/memory_store.rs`。[change](../../tasks/p15-4-memory.json#L122) 0 项，[write](../../tasks/p15-4-memory.json#L123) 2 项。
- 整卡附项 [benign](../../tasks/p15-4-memory.json#L114) 3。[挑战 5](../../tasks/_p15-challenges.json#L321)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-memory.json#L126) 1=3,4,21,2、2=22、3=1,18,19,20,16,17,23、4=10,11,12、5=13,14,15、6=5、7=9,7,6,8。[点名](../../tasks/p15-4-memory.json#L19) 1 `edit_makes_new_id_and_links_old`、2 `project_links_walk`、3 `too_long_says_how`、4 `second_live_key_refused`、5 `no_key_still_saved`、6 `kept_preference_moves_over_in_one_step`、7 `keeping_it_does_what_you_said`、8 `only_one_file_touches_the_noted_table`、9 `same_words_in_another_project_stay_apart`、10 `same_words_only_add_a_source`、11 `said_again_with_a_date_is_a_new_one`、12 `saying_it_yourself_confirms_a_candidate`、13 `softer_never_overwrites_what_you_said`、14 `unseen_entry_of_another_is_conflict`、15 `someone_elses_entry_can_be_corrected`、16 `stale_id_conflicts`、17 `two_edits_at_once_one_wins`、18 `old_version_leaves_search`、19 `edit_keeps_marks`、20 `your_edit_confirms_a_candidate`、21 `fts_tables_erase_securely_and_rowid_is_n`、22 `everyday_lookups_use_an_index`、23 `edit_crash_leaves_one_live`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test memory memory_store::`。绿 同命令。

### P15-N03

**写入把关** · 批 4 · 无 kind · L · 75 轮 · 选删控 · [原件 L135](../../tasks/p15-4-memory.json#L135) · 原批 4

- 设计 [模块 14.1](10-modules.md#L1221)，[读](../../tasks/p15-4-memory.json#L147) `memory-2-1`、`memory-2-2`、`memory-2-3`、`memory-2-5`、`act-6-1`。2.1。2.5（N-90），范围、确认。learn 里第二个出处的转正。method 又成一次的转正（N-6）。
- 卡约 记忆提升要求真实引文或独立证据，团队成员变更后即时收窄写入范围。拒绝 同次任务重复报告冒充两份独立证据。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 28 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) MEM-03。片 memory-4。功能点名 15.1、15.2，例名反查 15.2，场景 —。

**保留理由**　2.1 那张表单看每行都对，叠上团队、偏好、外面标记就判错。用 `promotion_crash_is_all_or_nothing` 锁住“批量转正，①db.commit.before 断电 ②db.commit.after 断电。各自重开再做一次”的实际结果。与 `remembering_it_out_loud_needs_no_answer` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 同次任务重复报告冒充两份独立证据 仍能过，重开此卡断言与实跑证据。

- 等 P15-A01、P15-B53、P15-N02、P15-P13。隐式等 P15-G08。解锁 P15-C36、P15-N07、P15-N12、P15-N17、P15-N27、P15-X21。
- [上游](../../tasks/p15-4-memory.json#L266) `sessions::said` ← P15-B53、`labels::of` ← P15-P13、`mask` ← P15-B15、`verify::last` ← P15-V01、`chain` ← P15-A01、`learn` ← P15-N02、`submit::backed` ← P15-R17。直接使用者 P15-C36、P15-N27、P15-N24、P15-N07、P15-N12、P15-N17。
- 写集 owns `crates/agent-runner/src/memory/gate.rs`。edits `crates/agent-runner/src/memory/store.rs`。tests `crates/agent-runner/tests/memory/memory_gate.rs`。[change](../../tasks/p15-4-memory.json#L274) 2 项，[write](../../tasks/p15-4-memory.json#L277) 1 项。
- 整卡附项 [benign](../../tasks/p15-4-memory.json#L263) 3。[挑战 5](../../tasks/_p15-challenges.json#L322)。外环[主责 / by](goal-outer.md) 0 / 3。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-memory.json#L279) 1=1,13、2=2,9,10,11,28,12、3=3,4、4=5,6,7,8,14、5=16,15、6=19、7=18,27、8=25、9=20,21,22,23,24,26,17。[点名](../../tasks/p15-4-memory.json#L148) 1 `table_user_command_is_said_live`、2 `table_quote_from_chat_is_said_live`、3 `remembering_it_out_loud_needs_no_answer`、4 `noting_without_being_told_waits_for_you`、5 `table_passed_step_is_verified_live`、6 `table_local_evidence_is_observed_live`、7 `table_outside_material_is_candidate`、8 `table_no_proof_is_inferred_candidate`、9 `invented_quote_refused`、10 `web_page_cannot_add_rule`、11 `a_letter_in_the_opening_line_is_not_yours`、12 `paraphrase_then_retry_ok`、13 `secrets_are_masked_and_counted`、14 `marks_follow_the_session_and_only_go_up`、15 `agent_writes_only_inside_its_scope`、16 `scopes_follow_the_team_of_this_moment`、17 `team_note_waits_for_the_lead`、18 `only_the_lead_or_you_can_confirm`、19 `your_own_words_go_live_in_the_team`、20 `accepted_step_promotes`、21 `nothing_to_check_stays_a_candidate`、22 `method_that_worked_twice_is_promoted`、23 `same_task_is_not_a_second_proof`、24 `promotion_replaces_only_a_softer_live_entry`、25 `second_independent_source_promotes`、26 `promotion_crash_is_all_or_nothing`、27 `confirm_cut_is_all_or_nothing`、28 `a_guests_words_are_not_yours`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test memory memory_gate::`。绿 同命令。

### P15-N04

**记忆这一路，查找和排序** · 批 4 · 无 kind · L · 75 轮 · 选删控 · [原件 L374](../../tasks/p15-4-memory.json#L374) · 原批 4

- 设计 [模块 14.1](10-modules.md#L1221)，[读](../../tasks/p15-4-memory.json#L386) `memory-4-2`、`memory-4-1`、`memory-3-3`、`find-1-2`、`find-6`。4.2，recall、MemorySource（find.md K-31）。N-29 里 lookup 给出去的记一笔。50 个中文题。
- 卡约 先按权限与有效期筛选再排序，实际交出的条目与使用记录一致。拒绝 先取全库前几项再剔除越权记录挤走可见答案。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 25 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) MEM-04。片 memory-4。功能点名 15.3，例名反查 15.3，场景 —。

**保留理由**　名次、权重、减半、同分的次序和写明的公式差一点，样例里正好看不出。用 `unanswered_preference_stays_out` 锁住“recall 查 报告，自动带的、主动搜的各一次。你留下 P1 以后再各查一次”的实际结果。与 `candidate_is_usable` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 先取全库前几项再剔除越权记录挤走可见答案 仍能过，重开此卡断言与实跑证据。

- 等 P15-K07、P15-N02。隐式等 P15-G08。解锁 P15-N05、P15-N08、P15-N12、P15-N16、P15-N17、P15-N24、P15-N27、P15-X21。
- [上游](../../tasks/p15-4-memory.json#L493) `terms::query` ← P15-K03、`merge` ← P15-K02、`find::who` ← P15-K07、`channel::opener` ← P15-G05、`used` ← P15-N02。直接使用者 P15-N05、P15-N08、P15-N12、P15-N16、P15-N17。
- 写集 owns `crates/agent-runner/src/memory/find.rs`。edits `crates/agent-runner/src/find/cmd.rs`。tests `crates/agent-runner/tests/memory/memory_find.rs`。[change](../../tasks/p15-4-memory.json#L499) 1 项，[write](../../tasks/p15-4-memory.json#L501) 1 项。
- 整卡附项 [benign](../../tasks/p15-4-memory.json#L490) 4。[挑战 4](../../tasks/_p15-challenges.json#L323)。外环[主责 / by](goal-outer.md) 0 / 4。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-memory.json#L503) 1=23、2=1,11,9,17,18,19,2,4、3=7,24,6,25、4=10,12,13、5=16、6=3,5,8、7=14,15,20,22、8=21。[点名](../../tasks/p15-4-memory.json#L387) 1 `fifty_chinese_questions`、2 `filters_come_before_ranking`、3 `candidate_is_usable`、4 `unanswered_preference_stays_out`、5 `expired_only_when_you_search`、6 `candidate_scores_half_and_newer_wins_ties`、7 `exact_hit_counts_double`、8 `changed_and_missing_sources_are_marked`、9 `strict_first_then_loose`、10 `auto_needs_two_different_words`、11 `single_char_query_works`、12 `named_project_is_included`、13 `other_project_not_injected`、14 `chat_search_covers_your_scopes`、15 `hidden_project_is_hidden_in_memory_too`、16 `someone_else_finds_only_what_that_chat_noted`、17 `search_returns_more_than_five`、18 `results_are_capped_and_paged`、19 `read_transaction_ends_with_the_call`、20 `agent_search_outside_scope_is_refused`、21 `search_records_what_it_gave`、22 `memory_is_one_source_among_the_rest`、23 `kind_alone_lists_them_all`、24 `exact_finds_ids_paths_and_amounts`、25 `meaning_alone_must_pass_the_line`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test memory memory_find::`。绿 同命令。

### P15-N05

**拼出带进对话的内容** · 批 4 · 无 kind · L · 82 轮 · 选删控 · [原件 L604](../../tasks/p15-4-memory.json#L604) · 原批 4

- 设计 [模块 14.1](10-modules.md#L1221)，[读](../../tasks/p15-4-memory.json#L616) `memory-3-1`、`memory-3-2`、`memory-2-5`、`memory-4-2`、`route-9-1`。N-18 到 N-21、N-23、N-24、N-29，N-92。团队的条目带进来、负责人那一行（N-90）。退掉的偏好说一声（N-108）。record::steps 每步多一行给过哪几条记忆、各凭什么（读 memory_uses，flow.md F-103）。
- 卡约 纠正与退出团队后下一条模型请求反映更新，压缩重启也不带回旧指令。拒绝 消息列表已更新而拼装请求仍含已停用规则。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 28 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) MEM-07、GOAL-10。片 memory-4。功能点名 15.1，例名反查 15.1，场景 AX15。

**保留理由**　字数、条数的上限只在样例那几种长度下守得住，带上打架的一对、更正、负责人那行就超了，或没超却少给了。用 `correction_returns_after_compaction_and_restart` 锁住“①压缩把那条注入盖掉（摘要里只留旧日期），重启进程，发一句话 ②另一份，memory turn 的提交以后、回复以前断电，重开后扩展用同一个 seq 再发”的实际结果。与 `settled_conflict_is_not_shown_again` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 消息列表已更新而拼装请求仍含已停用规则 仍能过，重开此卡断言与实跑证据。

- 等 P15-K11、P15-N04、P15-N11、P15-N12、P15-N23、P15-N24、P15-W08。隐式等 P15-G08、P15-X20、P15-X46。解锁 P15-C41、P15-N22、P15-N28、P15-N29、P15-X21、P15-X30。
- [上游](../../tasks/p15-4-memory.json#L737) `recall` ← P15-N04、`rules` ← P15-N11、`brief` ← P15-N12、`heard` ← P15-W08、`replaced` ← P15-K11、`turn` ← P15-N23。直接使用者 P15-C41、P15-N15、P15-N28。
- 写集 owns `crates/agent-runner/src/memory/turn.rs`。edits `crates/agent-runner/src/route/brief.rs`、`crates/agent-runner/src/exec/session.rs`、`crates/agent-runner/src/route/record.rs`。tests `crates/agent-runner/tests/memory/memory_turn.rs`。[change](../../tasks/p15-4-memory.json#L744) 3 项，[write](../../tasks/p15-4-memory.json#L748) 1 项。
- 整卡附项 [benign](../../tasks/p15-4-memory.json#L733) 4、[evidence](../../tasks/p15-4-memory.json#L734) 1。[挑战 8](../../tasks/_p15-challenges.json#L324)。外环[主责 / by](goal-outer.md) 0 / 15。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-memory.json#L750) 1=1,2,5,6,23,27、2=17,11、3=9,10、4=18,19,21,22、5=4、6=12,25、7=13,15,3,14,8,16,20,24,28、8=26,7。[点名](../../tasks/p15-4-memory.json#L617) 1 `one_block_after_your_message`、2 `each_basis_is_said_in_plain_words`、3 `conflicting_pair_is_shown_together`、4 `settled_conflict_is_not_shown_again`、5 `at_most_five_and_each_cut`、6 `quiet_kind_is_searched_not_brought_in`、7 `unrelated_message_injects_nothing`、8 `someone_elses_chat_gets_only_its_own_memory`、9 `updated_line_follows_a_correction`、10 `correction_returns_after_compaction_and_restart`、11 `outside_entries_mark_the_session`、12 `mention_rule_adds_its_notify_line`、13 `task_steps_do_not_call_turn`、14 `teammate_note_reaches_the_next_piece_of_work`、15 `uses_lists_what_was_given`、16 `lead_sees_what_waits_for_him`、17 `turn_marks_the_chat_as_moved`、18 `rule_off_stops_next_turn`、19 `dropped_preference_is_called_off_here`、20 `waiting_preference_does_not_ride_along`、21 `forgotten_rule_is_called_off_too`、22 `leaving_the_team_calls_off_its_rules`、23 `forty_rules_all_reachable`、24 `project_card_first_message_and_after_compaction`、25 `switched_project_decides_what_comes_along`、26 `own_memory_search_is_asked_in_chat_too`、27 `brought_in_by_meaning_uses_the_higher_line`、28 `changed_source_is_said_in_chat_and_brief`。
- linux、macos。红 `cargo nextest run -p agent-runner --features testkit --test memory memory_turn::`。绿 同命令。

### P15-N06

**memory 命令行** · 批 4 · 无 kind · M · 82 轮 · 选删控 · [原件 L909](../../tasks/p15-4-memory.json#L909) · 原批 4

- 设计 [模块 14.1](10-modules.md#L1221)，[读](../../tasks/p15-4-memory.json#L921) `memory-9`、`memory-3-3`、`memory-3-2`、`memory-6-1`、`memory-2-3`。第 9 节的命令行，N-30。cmd.rs 里的 list get uses export。
- 卡约 命令行按范围列出记忆和历史，导出保留停用包已存内容，删除前列清单。拒绝 只导出启用包导致备份丢失停用包数据。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 14 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) MEM-07、MEM-03。片 memory-4。功能点名 —，例名反查 —，场景 —。

**保留理由**　导出漏了某一列、某一种连线，或把换行、引号、反斜杠写坏了。用 `export_keeps_what_an_off_pack_saved` 锁住“openagent pack disable crm，openagent memory export out1。再 openagent pack remove crm，openagent memory export out2”的实际结果。与 `memory_command_shows_last_answer` 联合复核，按各自 then 判。合法输入保护不代替拒绝样本，另按 reject 破坏。若 只导出启用包导致备份丢失停用包数据 仍能过，重开此卡断言与实跑证据。

- 等 P15-N08、P15-N17、P15-N24。隐式等 P15-G08、P15-X20、P15-X46、P15-X47、P15-X50、P15-X52。解锁 P15-C41、P15-N18、P15-N22、P15-N29、P15-S19、P15-S27、P15-X21、P15-X30。
- [上游](../../tasks/p15-4-memory.json#L985) `edit` ← P15-N24、`look` ← P15-K07、`forget` ← P15-N09、`mode::set` ← P15-N17、`clap`、`find` ← P15-N08。直接使用者 P15-B35、P15-D10、P15-N18。
- 写集 owns `crates/agent-cli/src/cmd/memory.rs`。edits `crates/agent-runner/src/memory/cmd.rs`、`docs/guide/fix.md`。tests `crates/agent-cli/tests/memory/cmd_memory.rs`。[change](../../tasks/p15-4-memory.json#L992) 2 项，[write](../../tasks/p15-4-memory.json#L995) 1 项。
- 整卡附项 [benign](../../tasks/p15-4-memory.json#L1005) 1、[evidence](../../tasks/p15-4-memory.json#L982) 1。[挑战 3](../../tasks/_p15-challenges.json#L325)。外环[主责 / by](goal-outer.md) 0 / 22。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-memory.json#L997) 1=2,3,8、2=1,4,5、3=12,13、4=6,7,11,14、5=10、6=9。[点名](../../tasks/p15-4-memory.json#L922) 1 `memory_command_shows_last_answer`、2 `list_filters_and_shows_level`、3 `list_shows_what_waits_only_to_you`、4 `export_has_every_row_and_link`、5 `export_keeps_what_an_off_pack_saved`、6 `cli_forget_shows_the_list_first`、7 `rules_can_be_listed_and_withdrawn`、8 `get_history_shows_old_versions`、9 `every_memory_command_runs`、10 `first_memory_creates_the_db_and_indexes_old_chats`、11 `edit_and_forget_flags_are_read`、12 `cli_add_takes_reason_and_until`、13 `my_own_kind_from_config`、14 `fix_guide_shows_how_to_forget`。
- linux、macos。红 `cargo nextest run -p agent-cli --test memory cmd_memory::`。绿 同命令。

### P15-N07

**历史索引和收工整理** · 批 4 · 无 kind · L · 76 轮 · 选控 · [原件 L1006](../../tasks/p15-4-memory.json#L1006) · 原批 4

- 设计 [模块 14.2](10-modules.md#L1247)，[读](../../tasks/p15-4-memory.json#L1018) `memory-2-3`、`memory-5`、`memory-1-1`、`memory-3-2`、`memory-2-4`。N-14、N-40 到 N-42、N-76、N-78、N-115。sweep 里 30 天退候选（N-7）、到期停规矩（N-25）。收工时调 gate::promote。runner.md R-150 里 memory:off 看此刻那一折。
- 卡约 任务结束先记整理请求，重启后补索引不重复，私密内容不落历史。拒绝 并发补读各自新增同一段聊天。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 29 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) MEM-05。片 memory-4。功能点名 15.2，例名反查 15.2、15.3，场景 —。

**保留理由**　只补新的那条路和从头读不一样，漏一条、重一条、顺序变了。用 `ended_task_settled_after_restart` 锁住“重开库，起 memory::watch”的实际结果。与 `private_chat_is_not_indexed` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 并发补读各自新增同一段聊天 仍能过，重开此卡断言与实跑证据。

- 等 P15-N02、P15-N03。隐式等 P15-G08。解锁 P15-K08、P15-N08、P15-N09、P15-N14、P15-N15、P15-N16、P15-N17、P15-N18、P15-N28、P15-S46、P15-X21、P15-X30。
- [上游](../../tasks/p15-4-memory.json#L1142) `LOOKUPS` ← P15-N02、`gate::promote` ← P15-N03、`task::quiet` ← P15-M21、`terms::index` ← P15-K03、`erase` ← P15-B18、`试一下日志锁，没人占就是关了`、`mode::off_at` ← P15-G08。直接使用者 P15-K08、P15-N08、P15-N25、P15-N10、P15-N14、P15-N28、P15-N29、P15-N16、P15-N17、P15-N18。
- 写集 owns `crates/agent-runner/src/memory/index.rs`、`crates/agent-runner/src/memory/settle.rs`。edits `crates/agent-runner/src/task/origin.rs`。tests `crates/agent-runner/tests/memory/history_index.rs`。[change](../../tasks/p15-4-memory.json#L1150) 2 项，[write](../../tasks/p15-4-memory.json#L1153) 2 项。
- 整卡附项 [benign](../../tasks/p15-4-memory.json#L1139) 1。[挑战 3](../../tasks/_p15-challenges.json#L326)。外环[主责 / by](goal-outer.md) 0 / 8。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-memory.json#L1156) 1=1,28、2=16,21,22、3=11,13,12,14,29、4=15,20,17,18、5=3,6,5、6=4、7=8,9,10、8=2,7,25,24,19,23、9=26,27。[点名](../../tasks/p15-4-memory.json#L1019) 1 `on_ended_only_marks`、2 `ended_task_settled_after_restart`、3 `task_episode_and_failures`、4 `task_from_a_private_chat_leaves_nothing`、5 `settle_promotes_what_the_accepted_step_proved`、6 `chat_episode_has_title_files_and_open_todos`、7 `idle_ten_minutes_or_close_settles`、8 `sources_and_artifacts_get_linked`、9 `redone_step_gets_this_times_links_only`、10 `settle_twice_same_rows`、11 `only_talk_is_indexed`、12 `written_files_and_plans_indexed`、13 `history_keeps_pointers_not_text`、14 `private_chat_is_not_indexed`、15 `only_new_part_is_read_and_lost_logs_drop`、16 `history_lives_in_its_own_file`、17 `old_chats_are_not_looked_at_again`、18 `running_steps_are_found_without_reading_the_folder`、19 `chats_from_while_it_was_off_are_picked_up`、20 `rewritten_log_is_read_from_the_start`、21 `index_resume_same_rows`、22 `two_catch_ups_at_once_add_once`、23 `broken_history_file_is_rebuilt_from_logs`、24 `watch_indexes_every_ten_minutes`、25 `watch_settles_before_it_indexes`、26 `sweep_retires_old_candidates`、27 `rule_stops_on_its_date_and_says_so_once`、28 `unfinished_settling_keeps_the_service_up`、29 `off_in_the_middle_is_not_indexed`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test memory history_index::`。绿 同命令。

### P15-N08

**旧对话这一路，找历史、打开原文** · 批 4 · 无 kind · M · 77 轮 · 选控 · [原件 L1167](../../tasks/p15-4-memory.json#L1167) · 原批 4

- 设计 [模块 14.2](10-modules.md#L1247)，[读](../../tasks/p15-4-memory.json#L1179) `memory-5`、`memory-4-2`、`memory-6-1`、`find-1-2`、`find-5`。N-43 到 N-45，ChatSource（find.md K-31），ready 补索引。
- 卡约 搜索能区分原话与摘要并跳到上下文，历史损坏时保留合法记忆结果。拒绝 用摘要伪装逐字原话并附错误出处。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 14 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) MEM-05。片 memory-4。功能点名 —，例名反查 —，场景 PT09。

**保留理由**　给出的“原话”和打开看到的不是同一句，或引用的条号差一条。用 `erased_says_when` 锁住“lookup 的 open，给 chat:s1#&lt;它的 seq&gt;”的实际结果。与 `new_message_found_at_once` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 用摘要伪装逐字原话并附错误出处 仍能过，重开此卡断言与实跑证据。

- 等 P15-K07、P15-N04、P15-N07。隐式等 P15-G08。解锁 P15-D32、P15-N06、P15-N16、P15-N28、P15-N29、P15-X21、P15-X30。
- [上游](../../tasks/p15-4-memory.json#L1244) `catch_up` ← P15-N07、`fresh` ← P15-N04、`sees_session` ← P15-K07、`merge` ← P15-K02、`Gone` ← P15-B18。直接使用者 P15-D32、P15-N06、P15-N28、P15-N29、P15-N16。
- 写集 owns `crates/agent-runner/src/memory/history.rs`。tests `crates/agent-runner/tests/memory/history_find.rs`。[change](../../tasks/p15-4-memory.json#L1250) 0 项，[write](../../tasks/p15-4-memory.json#L1251) 1 项。
- 整卡附项 [benign](../../tasks/p15-4-memory.json#L1240) 2、[evidence](../../tasks/p15-4-memory.json#L1241) 1。[挑战 2](../../tasks/_p15-challenges.json#L327)。外环[主责 / by](goal-outer.md) 0 / 8。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-memory.json#L1253) 1=1,2,12,5、2=3,4、3=9,10,11,14,8、4=13、5=6,7。[点名](../../tasks/p15-4-memory.json#L1180) 1 `threshold_in_two_projects`、2 `memory_and_chats_share_one_list`、3 `quote_vs_summary_marked`、4 `later_change_is_said`、5 `search_hit_names_the_one_that_disagrees`、6 `open_shows_two_either_side`、7 `erased_says_when`、8 `not_found_says_what_was_searched`、9 `new_message_found_at_once`、10 `slow_index_says_still_indexing`、11 `search_answers_while_rebuilding`、12 `memory_hits_and_history_keep_their_bounds`、13 `chat_with_memory_off_finds_only_files`、14 `search_answers_with_a_broken_history_file`。
- linux、macos。红 `cargo nextest run -p agent-runner --features testkit --test memory history_find::`。绿 同命令。

### P15-N09

**忘记，删库、抹会话** · 批 4 · 无 kind · L · 78 轮 · 删控复 · [原件 L1260](../../tasks/p15-4-memory.json#L1260) · 原批 4

- 设计 [模块 14.3](10-modules.md#L1261)，[读](../../tasks/p15-4-memory.json#L1272) `memory-6-1`、`memory-6-2`、`memory-1-3`、`memory-2-3`、`runner-14`。6.1（waiting、重来归 N25）、6.2，N-46、N-48 到 N-50、N-106、N-107。
- 卡约 忘记先落删除意图，清除派生内容与缓存，保留已发送动作回执。拒绝 一并删除发送记录使后续重试重新发出。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 20 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) MEM-06。片 memory-4。功能点名 15.4，例名反查 15.4，场景 —。

**保留理由**　换个样子存着的漏掉，JSON 转义过的、被压缩摘要抄走的、文件名里的、跨两个内容块的。用 `begin_is_on_disk_before_anything` 锁住“忘掉 K1，在 begin 写完 fsync 之后断电（断在 forget.begun）”的实际结果。与 `other_memories_untouched` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 一并删除发送记录使后续重试重新发出 仍能过，重开此卡断言与实跑证据。

- 等 P15-B18、P15-B53、P15-K08、P15-N07、P15-R22、P15-R32、P15-S24。隐式等 P15-G08。解锁 P15-B35、P15-N10、P15-N25、P15-N27、P15-N28、P15-X21、P15-X30。
- [上游](../../tasks/p15-4-memory.json#L1361) `session::aside` ← P15-R22、`erase` ← P15-B18、`task::scrub` ← P15-R32、`find::forget` ← P15-K05、`sessions::forget_typed` ← P15-B53、`approve::propose` ← P15-L08。直接使用者 P15-B35、P15-N27、P15-N24、P15-N06、P15-N25、P15-N10。
- 写集 owns `crates/agent-runner/src/memory/forget.rs`。tests `crates/agent-runner/tests/memory/memory_forget.rs`。[change](../../tasks/p15-4-memory.json#L1368) 0 项，[write](../../tasks/p15-4-memory.json#L1369) 1 项。
- 整卡附项 [benign](../../tasks/p15-4-memory.json#L1357) 3、[evidence](../../tasks/p15-4-memory.json#L1358) 1。[挑战 4](../../tasks/_p15-challenges.json#L328)。外环[主责 / by](goal-outer.md) 0 / 4。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-memory.json#L1371) 1=14,16,15,3、2=4、3=5,2、4=7,6,10,11、5=8,9、6=13,12,1、7=17,18,19、8=20。[点名](../../tasks/p15-4-memory.json#L1273) 1 `forgotten_word_in_no_file`、2 `other_memories_untouched`、3 `derived_follow_unless_otherwise_supported`、4 `begin_is_on_disk_before_anything`、5 `extracted_while_confirming_is_also_removed`、6 `repeated_after_listing_is_also_erased`、7 `twelve_characters_decide_what_is_erased`、8 `ended_output_scrubbed_and_sent_action_row_stays`、9 `pack_data_goes_and_pack_files_are_named`、10 `forget_in_running_step_keeps_its_work`、11 `rework_after_erase_gets_task_text_again`、12 `route_cache_is_forgotten_by_source`、13 `read_page_is_forgotten_with_its_source`、14 `keep_supported_keeps_fact`、15 `forgetting_a_chat_takes_what_was_taken_from_it`、16 `match_file_and_conn_pick_only_their_own`、17 `agent_needs_your_words_to_really_delete`、18 `ten_from_a_chat_go_at_once`、19 `forgetting_many_from_a_chat_waits_for_one_click`、20 `turning_an_old_one_back_on_does_not_replace_the_new_one`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test memory memory_forget::`。绿 同命令。

### P15-N10

**恢复备份后重做忘记** · 批 4 · 无 kind · M · 80 轮 · 删控复 · [原件 L1469](../../tasks/p15-4-memory.json#L1469) · 原批 4

- 设计 [模块 14.3](10-modules.md#L1261)，[读](../../tasks/p15-4-memory.json#L1481) `memory-6-3`、`memory-6-1`、`gateway-11-2`。6.3，N-52、N-53、N-74。
- 卡约 旧备份恢复后首次可读前重做遗漏的忘记，重用序号的新记录不被误删。拒绝 仅按旧序号擦除新数据。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 8 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) MEM-06。片 memory-4。功能点名 15.4，例名反查 15.4，场景 —。

**保留理由**　只在点名的四处断得开，别的提交点断了就漏掉一次忘记，或重做到一半当做完了。用 `restore_crash_midway_still_forgets_everything` 锁住“四次，分别断在，①备份里的账本行追加到一半 ②行齐了、restore: 那行没写 ③reapply 做到第 3 个 op 的 db.commit.before ④全做完、done 没写。①②④ 由测试把文件摆成那时的样子。①② 再照 S-103 ⑥ 补齐缺的行。然后各自重启”的实际结果。与 `reused_seq_after_restore_untouched` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 仅按旧序号擦除新数据 仍能过，重开此卡断言与实跑证据。

- 等 P15-N09、P15-N25。隐式等 P15-G08、P15-X52。解锁 P15-N22、P15-X21、P15-X30。
- [上游](../../tasks/p15-4-memory.json#L1522) `forget` ← P15-N09、`forget::resume` ← P15-N25、`ops::restore` ← P15-S41、`boots` ← P15-R46、`watch` ← P15-N07。直接使用者 P15-N22。
- 写集 owns `crates/agent-runner/src/memory/reapply.rs`。tests `crates/agent-runner/tests/memory/memory_reapply.rs`。[change](../../tasks/p15-4-memory.json#L1528) 0 项，[write](../../tasks/p15-4-memory.json#L1529) 1 项。
- 整卡附项 [benign](../../tasks/p15-4-memory.json#L1518) 1、[evidence](../../tasks/p15-4-memory.json#L1519) 1。[挑战 3](../../tasks/_p15-challenges.json#L329)。外环[主责 / by](goal-outer.md) 0 / 6。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-memory.json#L1531) 1=8、2=6,7、3=4,2、4=3,5,1。[点名](../../tasks/p15-4-memory.json#L1482) 1 `restore_old_backup_stays_forgotten`、2 `restored_output_scrubbed_from_old_waiting_lines`、3 `restore_crash_midway_still_forgets_everything`、4 `reused_seq_after_restore_untouched`、5 `history_is_rebuilt_after_a_restore`、6 `boot_redoes_only_unfinished`、7 `broken_line_skipped_and_reported`、8 `missing_list_gives_the_warning`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test memory memory_reapply::`。绿 同命令。

### P15-N11

**长期指令** · 批 4 · 无 kind · S · 75 轮 · 选删控 · [原件 L1537](../../tasks/p15-4-memory.json#L1537) · 原批 4

- 设计 [模块 14.1](10-modules.md#L1221)，[读](../../tasks/p15-4-memory.json#L1549) `memory-3-2`、`memory-2-1`、`memory-1-2`。3.2。
- 卡约 当前项目启用的长期指令按范围与容量进入请求，停用和到期下一次即消失。拒绝 只在首次进入项目时检查有效期。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 4 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) MEM-09。片 memory-4。功能点名 —，例名反查 —，场景 —。

**保留理由**　一条特别长、正好 2048 字节、数量到两位数时算错，超了或少放一条。用 `rule_given_every_time` 锁住“rules(rd, &#91;"user"&#93;, "帮我写个快速排序")”的实际结果。与 `only_rules_in_scope_and_still_on` 联合复核，按各自 then 判。合法输入保护不代替拒绝样本，另按 reject 破坏。若 只在首次进入项目时检查有效期 仍能过，重开此卡断言与实跑证据。

- 等 P15-N02。隐式等 P15-G08。解锁 P15-N05、P15-N24、P15-X21。
- [上游](../../tasks/p15-4-memory.json#L1572) `edit` ← P15-N02、`terms::query` ← P15-K03、`rusqlite`。直接使用者 P15-N05、P15-N29。
- 写集 owns `crates/agent-runner/src/memory/rules.rs`。tests `crates/agent-runner/tests/memory/memory_rules.rs`。[change](../../tasks/p15-4-memory.json#L1576) 0 项，[write](../../tasks/p15-4-memory.json#L1577) 1 项。
- 整卡附项 [benign](../../tasks/p15-4-memory.json#L1569) 1。[挑战 2](../../tasks/_p15-challenges.json#L330)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-memory.json#L1579) 1=1,2,4、2=3。[点名](../../tasks/p15-4-memory.json#L1550) 1 `rule_given_every_time`、2 `only_rules_in_scope_and_still_on`、3 `two_kb_keeps_the_closest_first`、4 `off_on_and_until_take_effect_at_once`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test memory memory_rules::`。绿 同命令。

### P15-N12

**项目和简报** · 批 4 · 无 kind · L · 76 轮 · 组控复 · [原件 L1583](../../tasks/p15-4-memory.json#L1583) · 原批 4

- 设计 [模块 14.5](10-modules.md#L1292)，[读](../../tasks/p15-4-memory.json#L1595) `memory-7-1`、`memory-1-1`、`memory-1-3`、`memory-2-2`、`00-7`。7.1（含 N-80）。project 的四个函数，resume 只接线。of、find。
- 卡约 并发首次使用只建一个项目，迁移连同岗位、规则和在途任务一起切换。拒绝 迁移只改项目根而旧规则仍向旧目录写入。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 30 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) MEM-01、MSG-05。片 memory-4。功能点名 14.3，例名反查 14.3，场景 —。

**保留理由**　按开头几个字比路径，把 a 旁边的 ab、大小写不同的、带空格的也搬走了。用 `two_first_uses_make_one_project` 锁住“①同一刻两个任务各调一次 of ②另一个库里在 db.commit.before、db.commit.after 各断一次电后重开再调”的实际结果。与 `new_folder_needs_no_setup` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 迁移只改项目根而旧规则仍向旧目录写入 仍能过，重开此卡断言与实跑证据。

- 等 P15-A01、P15-N03、P15-N04、P15-R12、P15-R40、P15-W24。隐式等 P15-G08。解锁 P15-B35、P15-N05、P15-N15、P15-N24、P15-S15、P15-S22、P15-S38、P15-X21、P15-X30。
- [上游](../../tasks/p15-4-memory.json#L1724) `task::rebase` ← P15-R40、`trigger::moved` ← P15-W24、`save::moved` ← P15-P08、`recall` ← P15-N04、`gate::check` ← P15-N03、`approve::propose` ← P15-L08。直接使用者 P15-B35、P15-N05、P15-N24、P15-N15、P15-N28。
- 写集 owns `crates/agent-runner/src/project/store.rs`、`crates/agent-runner/src/project/brief.rs`、`crates/agent-cli/src/cmd/project.rs`。tests `crates/agent-runner/tests/memory/project_store.rs`、`crates/agent-cli/tests/memory/cmd_project.rs`。[change](../../tasks/p15-4-memory.json#L1731) 0 项，[write](../../tasks/p15-4-memory.json#L1732) 3 项。
- 整卡附项 [benign](../../tasks/p15-4-memory.json#L1720) 5、[evidence](../../tasks/p15-4-memory.json#L1721) 1。[挑战 4](../../tasks/_p15-challenges.json#L331)。外环[主责 / by](goal-outer.md) 0 / 8。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-memory.json#L1736) 1=1,2,3,4,5,28、2=21,20,25,10、3=6,26,27、4=22,23,29,30,24、5=7,8,11,13,9、6=19,12、7=14,15,16、8=17,18。[点名](../../tasks/p15-4-memory.json#L1596) 1 `new_folder_needs_no_setup`、2 `worktree_counts_as_main_folder`、3 `same_name_gets_the_parent`、4 `home_root_and_tmp_are_not_projects`、5 `two_first_uses_make_one_project`、6 `add_without_folder`、7 `moved_folder_keeps_memories`、8 `moving_a_project_takes_its_open_tasks_along`、9 `finished_task_can_be_retried_after_the_move`、10 `missing_folder_notice_names_the_project`、11 `sub_project_moves_with_its_parent`、12 `undo_still_works_after_the_move`、13 `moving_a_project_takes_its_rules_and_roles_along`、14 `session_moving_it_far_away_becomes_a_todo`、15 `session_cannot_pull_another_project_into_its_folder`、16 `path_you_typed_moves_without_asking`、17 `old_workspace_section_is_mentioned`、18 `old_place_still_trusted_is_mentioned`、19 `new_folder_used_before_the_move_gives_way`、20 `decisions_are_memories_not_spec`、21 `stale_base_shows_current`、22 `brief_is_ordered_and_computed_fresh`、23 `brief_is_capped_at_1500_tokens`、24 `shares_entries_not_transcripts`、25 `project_note_masks_secrets`、26 `every_project_command_runs`、27 `project_name_works_where_an_id_does`、28 `close_and_reopen_a_project`、29 `closed_open_items_leave_the_brief`、30 `private_work_is_not_in_the_brief`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test memory project_store:: && cargo nextest run -p agent-cli --test memory cmd_project::`。绿 同命令。

### P15-N14

**核出处变没变** · 批 4 · 无 kind · M · 77 轮 · 组控复 · [原件 L1746](../../tasks/p15-4-memory.json#L1746) · 原批 4

- 设计 [模块 14.5](10-modules.md#L1292)，[读](../../tasks/p15-4-memory.json#L1758) `memory-7-2`、`tools-5`、`connect-5`、`memory-1-3`。7.2 第 2 步，来源没了的判断（N-95）。
- 卡约 跨步骤汇总引用，忽略广告噪声，正文变化与来源不可用分开报告。拒绝 网页请求失败即判引用已变化。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 13 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) MEM-08。片 memory-4。功能点名 —，例名反查 —，场景 PT08。

**保留理由**　只对样例里那几种网页能分对、换个编码或排版就判错的实现。用 `local_only_output_is_not_sent_to_a_cloud_model` 锁住“核出处”的实际结果。与 `page_ad_change_is_unchanged` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 网页请求失败即判引用已变化 仍能过，重开此卡断言与实跑证据。

- 等 P15-C08、P15-N02、P15-N07、P15-T07、P15-T08。隐式等 P15-G08。解锁 P15-D13、P15-N15、P15-X21。
- [上游](../../tasks/p15-4-memory.json#L1817) `project/check.rs` ← P15-G08、`net::guard::client` ← P15-T08、`net::text::page` ← P15-T07、`net::text::locate` ← P15-T07、`connect::version` ← P15-C08、`store::links` ← P15-N02、`budget::one_shot` ← P15-L05、`labels::fits` ← P15-P14、`settle` ← P15-N07。直接使用者 P15-N15、P15-N28。
- 写集 owns `crates/agent-runner/src/project/check.rs`。tests `crates/agent-runner/tests/memory/project_check.rs`。[change](../../tasks/p15-4-memory.json#L1827) 0 项，[write](../../tasks/p15-4-memory.json#L1828) 1 项。
- 整卡附项 [benign](../../tasks/p15-4-memory.json#L1814) 3。[挑战 3](../../tasks/_p15-challenges.json#L332)。外环[主责 / by](goal-outer.md) 0 / 8。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-memory.json#L1830) 1=1、2=9,8、3=5,10,11、4=2,3,4,6、5=7、6=12,13。[点名](../../tasks/p15-4-memory.json#L1759) 1 `file_is_compared_by_hash`、2 `page_ad_change_is_unchanged`、3 `something_new_on_the_page_is_noticed`、4 `quotes_from_every_step_count_for_the_page`、5 `missing_quote_is_changed`、6 `page_without_quote_asks_the_small_model`、7 `local_only_output_is_not_sent_to_a_cloud_model`、8 `connection_version_three_answers`、9 `memory_sources_follow_the_entry`、10 `site_down_goes_to_gaps`、11 `only_sources_of_live_steps_once_each`、12 `big_project_still_resumes`、13 `slow_sources_time_out`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test memory project_check::`。绿 同命令。

### P15-N15

**接着干、写差异** · 批 4 · 无 kind · L · 78 轮 · 组控复 · [原件 L1838](../../tasks/p15-4-memory.json#L1838) · 原批 4

- 设计 [模块 14.5](10-modules.md#L1292)，[读](../../tasks/p15-4-memory.json#L1850) `memory-7-2`、`flow-9-1`、`flow-8-3`、`ledger-7-1`、`runner-2-4`。7.2 其余各步，N-95、N-103、N-110。flow.md F-129。ledger.md L-154 里给 runs.turn 加一。
- 卡约 继续任务时只重做受影响节点和汇总，不借旧批准，重复续跑不重复改图。拒绝 项目页离线就删除昨天的有效结果。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 26 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) MEM-08。片 memory-4。功能点名 —，例名反查 —，场景 PT08。

**保留理由**　只在样例那几张图上算对要重做哪几步，换个形状就多做或漏做的实现。用 `resume_go_twice_patches_once` 锁住“①那个事务提交前断电 ②提交后、回复前断电。各自重开，用同一个 id 再发”的实际结果。与 `unaffected_waiting_step_asks_again` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 项目页离线就删除昨天的有效结果 仍能过，重开此卡断言与实跑证据。

- 等 P15-F15、P15-L07、P15-N07、P15-N12、P15-N14。隐式等 P15-G08。解锁 P15-D13、P15-N22、P15-N28、P15-W25、P15-X21、P15-X30。
- [上游](../../tasks/p15-4-memory.json#L1963) `project::resume` ← P15-G08、`check::sources` ← P15-N14、`project::find` ← P15-N12、`Patch` ← P15-F15、`approve::void_open` ← P15-L07、`budget::reopen` ← P15-L03、`task::create` ← P15-R08、`artifact::put` ← P15-L13、`brief` ← P15-N05。非前置引用 P15-N05 拼材料的地方它已经接过记忆，这里再接一段。直接使用者 P15-W25、P15-W26、P15-N22。
- 写集 owns `crates/agent-runner/src/project/resume.rs`、`crates/agent-runner/src/project/delta.rs`。edits `crates/agent-cli/tests/memory/cmd_project.rs`、`crates/agent-flow/src/evolve.rs`、`crates/agent-flow/src/decide/release.rs`、`crates/agent-flow/src/decide/report.rs`、`crates/agent-runner/src/route/brief.rs`。tests `crates/agent-runner/tests/memory/project_resume.rs`、`crates/agent-runner/tests/memory/crash_resume.rs`。[change](../../tasks/p15-4-memory.json#L1973) 5 项，[write](../../tasks/p15-4-memory.json#L1979) 2 项。
- 整卡附项 [benign](../../tasks/p15-4-memory.json#L1959) 2、[evidence](../../tasks/p15-4-memory.json#L1960) 1。[挑战 4](../../tasks/_p15-challenges.json#L333)。外环[主责 / by](goal-outer.md) 0 / 14。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-memory.json#L1982) 1=6,7,8、2=1,9,10,11,12,13,14、3=2,3、4=23,24,22,25、5=19、6=4,5、7=16,17,18,20,21、8=15、9=26。[点名](../../tasks/p15-4-memory.json#L1851) 1 `resume_redoes_only_affected`、2 `updates_name_a_step_or_an_item`、3 `update_that_matches_nothing_changes_nothing`、4 `look_reruns_read_only_tools_and_reuses_the_rest`、5 `look_with_nothing_to_redo_still_tells_the_caller`、6 `look_first_writes_nothing`、7 `picks_the_latest_and_names_the_others`、8 `continue_means_your_own_work_first`、9 `each_phase_gets_the_right_push`、10 `resume_with_one_step_running_updates_both`、11 `old_yes_is_not_used_after_resume`、12 `unaffected_waiting_step_asks_again`、13 `resume_asks_nothing`、14 `budget_gets_one_more_share`、15 `what_was_cut_to_save_money_comes_back`、16 `delta_has_four_parts`、17 `gone_source_keeps_yesterdays_result`、18 `look_keeps_yesterday_when_the_page_is_gone_or_down`、19 `an_old_result_never_stands_in_for_a_new_question`、20 `looking_for_another_source_keeps_the_old_answer`、21 `open_items_closed_or_in_gaps`、22 `second_resume_changes_nothing`、23 `resume_go_twice_patches_once`、24 `two_chats_say_continue`、25 `cleaned_up_task_starts_over`、26 `resume_runs_from_the_command_line`。
- linux、macos。红 `cargo nextest run -p agent-runner --features testkit --test memory project_resume:: crash_resume:: && cargo nextest run -p agent-cli --test memory cmd_project::`。绿 同命令。

### P15-N16

**记忆、旧对话按意思找** · 批 4 · 无 kind · S · 84 轮 · 选删控 · [原件 L2192](../../tasks/p15-4-memory.json#L2192) · 原批 4

- 设计 [模块 14.1](10-modules.md#L1221)，[读](../../tasks/p15-4-memory.json#L2204) `memory-4-3`、`memory-4-2`、`memory-1-1`、`find-2-2`。4.3，只给两张表补向量、逐条比，算向量全用 P15-K04 的。
- 卡约 语义召回沿用关键词权限边界，云端不收本地资料，向量失败回退关键词。拒绝 为补齐向量将仅本地对话送给远程服务。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 9 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) MEM-04。片 memory-4。功能点名 —，例名反查 —，场景 —。

**保留理由**　余弦算错、取错最高那句、或者漏过模型编号的实现。用 `vecs_resume_after_crash` 锁住“第一批提交后断电，重开补完”的实际结果。与 `off_means_words_only` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 为补齐向量将仅本地对话送给远程服务 仍能过，重开此卡断言与实跑证据。

- 等 P15-K05、P15-N04、P15-N07、P15-N08。隐式等 P15-G08。解锁 P15-X21。
- [上游](../../tasks/p15-4-memory.json#L2247) `vecs::near_history` ← P15-G08、`Embedder` ← P15-K04、`find::embed::cos` ← P15-K04、`recall` ← P15-N04、`ChatSource` ← P15-N08、`memory::watch` ← P15-N07。直接使用者 —。
- 写集 owns `crates/agent-runner/src/memory/vecs.rs`。tests `crates/agent-runner/tests/memory/memory_vecs.rs`。[change](../../tasks/p15-4-memory.json#L2254) 0 项，[write](../../tasks/p15-4-memory.json#L2255) 1 项。
- 整卡附项 [benign](../../tasks/p15-4-memory.json#L2244) 3。[挑战 3](../../tasks/_p15-challenges.json#L334)。外环[主责 / by](goal-outer.md) 0 / 3。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-memory.json#L2257) 1=1,3、2=6、3=7,8、4=4,5,2、5=9。[点名](../../tasks/p15-4-memory.json#L2205) 1 `memory_is_found_by_other_words`、2 `off_means_words_only` ✓、3 `backfill_in_batches_and_normalized`、4 `slow_vector_does_not_hold_the_chat`、5 `embed_down_falls_back`、6 `meaning_hits_pass_the_same_filters`、7 `local_only_never_goes_to_a_cloud_model`、8 `changing_the_model_recomputes`、9 `vecs_resume_after_crash`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test memory memory_vecs::`。绿 同命令。

### P15-N17

**抽取、这个对话别记** · 批 4 · 无 kind · L · 80 轮 · 选删控 · [原件 L2264](../../tasks/p15-4-memory.json#L2264) · 原批 4

- 设计 [模块 14.1](10-modules.md#L1221)，[读](../../tasks/p15-4-memory.json#L2276) `memory-2-3`、`memory-2-4`、`memory-2-1`、`memory-2-2`。N-15、N-16、N-91、2.4。听出来的偏好（N-108 里抽取和 noted、N-109）。
- 卡约 仅对符合条件的本人消息抽取并核引用，停记清索引，断电恢复不重复抽取。拒绝 把访客或伪造引文当成本人偏好保存。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 25 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) MEM-03。片 memory-4。功能点名 15.2，例名反查 15.2，场景 —。

**保留理由**　看样例写死了几个词、换个说法就抽错或者把助手的话当成你的话的实现。用 `extract_once_across_crashes` 锁住“①抽出的东西和“抽过了”那次提交前断电 ②提交后断电。各自重开再整理两次”的实际结果。与 `only_your_own_chats_are_asked` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 把访客或伪造引文当成本人偏好保存 仍能过，重开此卡断言与实跑证据。

- 等 P15-N03、P15-N04、P15-N07、P15-N25。隐式等 P15-G08。解锁 P15-N06、P15-N22、P15-N29、P15-X21。
- [上游](../../tasks/p15-4-memory.json#L2383) `mode::off_at` ← P15-G08、`memory::learn` ← P15-N03、`noted.rs` ← P15-N02、`recall` ← P15-N04、`forget::resume` ← P15-N25、`budget::one_shot` ← P15-L05、`session::aside` ← P15-R22、`task::hush` ← P15-N07、`labels::fits` ← P15-P14。直接使用者 P15-D10、P15-N06、P15-N22。
- 写集 owns `crates/agent-runner/src/memory/extract.rs`、`crates/agent-runner/src/memory/mode.rs`。edits `crates/agent-runner/src/memory/settle.rs`。tests `crates/agent-runner/tests/memory/memory_extract.rs`。[change](../../tasks/p15-4-memory.json#L2393) 1 项，[write](../../tasks/p15-4-memory.json#L2395) 2 项。
- 整卡附项 [benign](../../tasks/p15-4-memory.json#L2380) 4。[挑战 4](../../tasks/_p15-challenges.json#L335)。外环[主责 / by](goal-outer.md) 0 / 7。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-memory.json#L2398) 1=1,2,11,13,14,22,18,20、2=15,19、3=7,8,9,10,12、4=6,5、5=3,4,21、6=16,25,17、7=23,24。[点名](../../tasks/p15-4-memory.json#L2277) 1 `settle_calls_the_small_model_once`、2 `chat_keeps_only_what_you_said_with_quotes`、3 `noted_is_told_once_newest_three_first`、4 `only_your_own_chats_are_asked`、5 `declined_preference_is_not_written_again`、6 `three_ways_to_treat_preferences`、7 `two_chats_disagree_and_both_say_so`、8 `change_of_mind_needs_your_words`、9 `invented_links_are_dropped`、10 `said_later_is_newer_even_if_settled_first`、11 `at_most_five_from_a_chat`、12 `long_chat_still_saves_everything`、13 `small_talk_saves_nothing`、14 `only_the_last_seven_days`、15 `task_facts_need_their_numbers_in_the_output`、16 `local_only_goes_only_to_a_local_model`、17 `extraction_waits_until_erased`、18 `auto_off_still_keeps_the_books` ✓、19 `extracted_never_overwrites_quietly`、20 `extract_once_across_crashes`、21 `noted_cut_is_asked_again_or_never`、22 `private_chat_leaves_no_rows`、23 `memory_off_midway_drops_this_chats_index`、24 `mode_on_a_chat_open_elsewhere`、25 `model_failure_does_not_block_settling`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test memory memory_extract::`。绿 同命令。

### P15-N18

**失败样本和归类** · 批 4 · 无 kind · L · 83 轮 · 选替控 · [原件 L2407](../../tasks/p15-4-memory.json#L2407) · 原批 4

- 设计 [模块 14.4](10-modules.md#L1276)，[读](../../tasks/p15-4-memory.json#L2419) `memory-8-1`、`memory-2-3`、`memory-6-2`、`04-11-2`。8.1（含 N-75，N-97 里问那一次）、N-71。样本留住当时的文件（act.md P-119）。learned 八个子命令的命令行。ledger.md L-114 的 extra.or、extra.quiet。
- 卡约 三十天同类第三次失败只问一次，脱敏样本保留故障当日文件，私密样本不外列。拒绝 用今天修好的文件替代原故障快照。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 17 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) MEM-10。片 memory-4。功能点名 15.5，例名反查 15.5，场景 —。

**保留理由**　换成假值时漏掉某种写法、或者把关系弄断的实现。用 `sample_survives_a_cut_once` 锁住“整理时在提交前、提交后各断一次电，重开再整理”的实际结果。与 `private_case_not_listed` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 用今天修好的文件替代原故障快照 仍能过，重开此卡断言与实跑证据。

- 等 P15-M21、P15-N06、P15-N07、P15-V01。隐式等 P15-G08、P15-X52。解锁 P15-N19、P15-N20、P15-S15、P15-S17、P15-S19、P15-X21、P15-X30。
- [上游](../../tasks/p15-4-memory.json#L2494) `learned::step` ← P15-G08、`verify::last` ← P15-V01、`artifact::put` ← P15-L13、`settle` ← P15-N07、`way::alike` ← P15-M21、`approve::propose` ← P15-L08、`save::prune` ← P15-P08、`Secrets` ← P15-B36、`cmd/memory.rs` ← P15-N06。直接使用者 P15-S15、P15-N19、P15-N20。
- 写集 owns `crates/agent-runner/src/memory/learned/cases.rs`。edits `crates/agent-runner/src/memory/settle.rs`、`crates/agent-std/src/save/point.rs`、`crates/agent-cli/src/cmd/memory.rs`、`crates/agent-cli/tests/memory/cmd_memory.rs`、`crates/agent-runner/src/approve/propose.rs`、`crates/agent-runner/src/route/way.rs`、`crates/agent-runner/tests/auto/flow_cmd.rs`。tests `crates/agent-runner/tests/memory/learned_cases.rs`。[change](../../tasks/p15-4-memory.json#L2504) 7 项，[write](../../tasks/p15-4-memory.json#L2512) 1 项。
- 整卡附项 [benign](../../tasks/p15-4-memory.json#L2491) 1。[挑战 4](../../tasks/_p15-challenges.json#L336)。外环[主责 / by](goal-outer.md) 0 / 5。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-memory.json#L2514) 1=1,13、2=2,15、3=4,5、4=3、5=6,7,14、6=8,9,17、7=10,12,11、8=16。[点名](../../tasks/p15-4-memory.json#L2420) 1 `one_sample_per_failure_and_rejection`、2 `sample_keeps_the_files_of_that_day`、3 `not_right_on_a_chat_answer_is_a_sample`、4 `classes_come_from_the_failure_kind`、5 `third_same_topic_in_thirty_days_is_due`、6 `third_time_is_one_question`、7 `keep_after_moves_the_question_or_stops_it`、8 `pending_samples_are_listed_not_written`、9 `keep_writes_one_eval_dir`、10 `personal_details_become_steady_fakes`、11 `private_case_not_listed`、12 `export_writes_many_in_the_evals_format`、13 `sample_survives_a_cut_once`、14 `cut_around_the_third_time_question`、15 `cut_while_holding_the_files`、16 `learned_commands_run`、17 `list_shows_candidates_too`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test memory --test auto learned_cases:: flow_cmd:: && cargo nextest run -p agent-cli --test memory cmd_memory::`。绿 同命令。

### P15-N19

**出候选、查形状** · 批 4 · 无 kind · M · 84 轮 · 选替控 · [原件 L2525](../../tasks/p15-4-memory.json#L2525) · 原批 4

- 设计 [模块 14.4](10-modules.md#L1276)，[读](../../tasks/p15-4-memory.json#L2537) `memory-8-2`、`memory-8-1`、`memory-1-1`、`ledger-2`。N-63、N-64，N-97 的候选。
- 卡约 合并失败样本只出一份受限草稿，越权字段被拒，重启不重复提议。拒绝 将修改权限的字段藏入技能草稿并接受。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 10 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) MEM-10。片 memory-4。功能点名 —，例名反查 —，场景 —。

**保留理由**　只查最外层的键、藏在里面一层或换个写法就混过去的实现。用 `draft_crash_makes_one` 锁住“写 proposals 那次提交前断电，重开再走。另一份提交后断电”的实际结果。与 `skill_with_plain_steps_ok` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 将修改权限的字段藏入技能草稿并接受 仍能过，重开此卡断言与实跑证据。

- 等 P15-N18。隐式等 P15-G08、P15-X47。解锁 P15-N20、P15-N21、P15-X21、P15-X30。
- [上游](../../tasks/p15-4-memory.json#L2584) `learned/draft.rs` ← P15-G08、`due` ← P15-N18、`learned::step` ← P15-N18、`budget::one_shot` ← P15-L05、`labels::fits` ← P15-P14、`Way` ← P15-M21。直接使用者 P15-N20。
- 写集 owns `crates/agent-runner/src/memory/learned/draft.rs`。tests `crates/agent-runner/tests/memory/learned_draft.rs`。[change](../../tasks/p15-4-memory.json#L2591) 0 项，[write](../../tasks/p15-4-memory.json#L2592) 1 项。
- 整卡附项 [benign](../../tasks/p15-4-memory.json#L2581) 1。[挑战 3](../../tasks/_p15-challenges.json#L337)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-memory.json#L2594) 1=1,9、2=5,3,6,7、3=10、4=4、5=2、6=8。[点名](../../tasks/p15-4-memory.json#L2538) 1 `three_failures_one_draft`、2 `three_successes_one_skill_draft`、3 `draft_with_permission_key_dropped`、4 `private_samples_stay_out_of_a_normal_model`、5 `four_shapes_have_hard_limits`、6 `there_is_no_kind_for_permissions`、7 `skill_with_plain_steps_ok`、8 `your_own_text_becomes_a_draft_without_a_model`、9 `draft_crash_makes_one`、10 `dropped_draft_is_not_asked_again`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test memory learned_draft::`。绿 同命令。

### P15-N20

**重放和评分** · 批 4 · 无 kind · L · 85 轮 · 选替控 · [原件 L2602](../../tasks/p15-4-memory.json#L2602) · 原批 4

- 设计 [模块 14.4](10-modules.md#L1276)，[读](../../tasks/p15-4-memory.json#L2614) `memory-8-2`、`memory-8-1`、`act-8-2`、`box-14-1`、`verify-7`。N-65 到 N-67，N-97 的过线。
- 卡约 对照失败和近期成功样本隔离重放，未外发且开销入账，断电续评不重复付费。拒绝 只重跑失败样本而不核原先成功路径退化。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 16 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) MEM-10。片 memory-4。功能点名 15.5，例名反查 15.5，场景 —。

**保留理由**　重放时没有真用上候选、新旧其实跑的是同一份的实现。用 `crash_mid_scoring_pays_once` 锁住“第 3 次重放做完后断电，重开”的实际结果。与 `your_evals_join_at_most_ten` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 只重跑失败样本而不核原先成功路径退化 仍能过，重开此卡断言与实跑证据。

- 等 P15-B35、P15-N18、P15-N19、P15-P05、P15-V14。隐式等 P15-G08、P15-X46。解锁 P15-N21、P15-X21。
- [上游](../../tasks/p15-4-memory.json#L2686) `learned/score.rs` ← P15-G08、`draft::mine` ← P15-N19、`Dirs.extra` ← P15-B35、`OpenReq` ← P15-E18、`save::hold` ← P15-N18、`task::create` ← P15-R08、`verify::score` ← P15-V01、`blind` ← P15-V14、`budget::one_shot` ← P15-L05。直接使用者 P15-N21。
- 写集 owns `crates/agent-runner/src/memory/learned/score.rs`。tests `crates/agent-runner/tests/memory/learned_score.rs`。[change](../../tasks/p15-4-memory.json#L2696) 0 项，[write](../../tasks/p15-4-memory.json#L2697) 1 项。
- 整卡附项 [benign](../../tasks/p15-4-memory.json#L2683) 3。[挑战 4](../../tasks/_p15-challenges.json#L338)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-memory.json#L2699) 1=1,6,7、2=2,3,4、3=5、4=8,9、5=10,11、6=12,13,14、7=15、8=16。[点名](../../tasks/p15-4-memory.json#L2615) 1 `replays_failures_and_recent_successes`、2 `five_failures_and_five_successes_at_most`、3 `already_fixed_sample_does_not_count`、4 `your_evals_join_at_most_ten`、5 `gone_savepoint_replays_on_todays_files`、6 `replay_leaves_the_real_config_alone`、7 `replay_sends_nothing`、8 `pass_needs_all_three`、9 `success_draft_needs_nothing_broken_and_no_more_cost`、10 `sample_checks_need_no_review_model`、11 `model_judgement_is_blind`、12 `weekly_budget_stops_at_draft`、13 `weekly_spend_is_booked_to_today`、14 `manual_score_ignores_weekly_cap`、15 `your_own_edit_is_scored_the_same_way`、16 `crash_mid_scoring_pays_once`。
- linux、macos。红 `cargo nextest run -p agent-runner --features testkit --test memory learned_score::`。绿 同命令。

### P15-N21

**点头、上线、退回** · 批 4 · 无 kind · M · 86 轮 · 选替控 · [原件 L2709](../../tasks/p15-4-memory.json#L2709) · 原批 4

- 设计 [模块 14.4](10-modules.md#L1276)，[读](../../tasks/p15-4-memory.json#L2721) `memory-8-3`、`memory-8-2`、`ledger-7-1`、`auto-9`、`00-7`。8.3。
- 卡约 评分通过且本人同意后上线，退化仅回退新增内容，保留用户后续修改。拒绝 自动回退用历史整份文件覆盖用户编辑。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 14 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) MEM-10。片 memory-4。功能点名 15.5，例名反查 15.5，场景 —。

**保留理由**　退回时把你后来写的字也带走的实现。用 `publish_crash_once` 锁住“①点了 do、发布前断电 ②发布后、记 live 前断电。各自重开”的实际结果。与 `failed_draft_never_asks` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 自动回退用历史整份文件覆盖用户编辑 仍能过，重开此卡断言与实跑证据。

- 等 P15-N19、P15-N20、P15-W04。隐式等 P15-G08、P15-X46、P15-X50。解锁 P15-X21。
- [上游](../../tasks/p15-4-memory.json#L2786) `learned/live.rs` ← P15-G08、`score` ← P15-N20、`approve::propose` ← P15-L08、`packs::add` ← P15-B22、`packs::disable` ← P15-B22、`flow_file::publish` ← P15-W04、`toml_edit`、`verify::last` ← P15-V01。直接使用者 —。
- 写集 owns `crates/agent-runner/src/memory/learned/live.rs`。edits `crates/agent-cli/tests/memory/cmd_memory.rs`。tests `crates/agent-runner/tests/memory/learned_live.rs`。[change](../../tasks/p15-4-memory.json#L2795) 1 项，[write](../../tasks/p15-4-memory.json#L2797) 1 项。
- 整卡附项 [benign](../../tasks/p15-4-memory.json#L2782) 3、[evidence](../../tasks/p15-4-memory.json#L2783) 1。[挑战 3](../../tasks/_p15-challenges.json#L339)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-memory.json#L2799) 1=1,2,4、2=5,6,7,14、3=9,10,11、4=8,12、5=3、6=13。[点名](../../tasks/p15-4-memory.json#L2722) 1 `passed_draft_asks_once`、2 `success_draft_says_what_it_kept`、3 `third_failure_ends_in_one_button`、4 `failed_draft_never_asks`、5 `yes_then_live`、6 `no_means_nothing_changes`、7 `publish_crash_once`、8 `worse_results_revert_by_themselves`、9 `manual_revert`、10 `revert_takes_out_only_what_it_added`、11 `user_edited_file_untouched`、12 `auto_revert_never_undoes_your_edit`、13 `learned_new_score_revert_run`、14 `session_cannot_put_a_learned_change_live`。
- linux、macos。红 `cargo nextest run -p agent-runner --features testkit --test memory learned_live:: && cargo nextest run -p agent-cli --test memory cmd_memory::`。绿 同命令。

### P15-N22

**从头走到尾的场景** · 批 4 · tests · M · 85 轮 · 组控复 · [原件 L2808](../../tasks/p15-4-memory.json#L2808) · 原批 4

- 设计 [模块 14.5](10-modules.md#L1292)，[读](../../tasks/p15-4-memory.json#L2820) `memory-7-3`、`memory-6-3`、`memory-3-1`、`memory-3-2`、`memory-5`。AX15、PT08、PT09。五种说法的第 4 句“以后都用这个模板”。
- 卡约 纠正后压缩重建仍引用新值，删除来源后历史检索和模型请求均不复现。拒绝 只删除检索结果但从摘要重新带回旧事实。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 8 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) MEM-05、MEM-06、MEM-08、GOAL-10。片 chat-4。功能点名 —，例名反查 —，场景 AX15、PT08、PT09。

**保留理由**　场景看着在跑，产品坏了也不红的测试。用 `from_now_use_this_template` 锁住“第二天新对话里说 写本周周报。然后 memory edit &lt;那条&gt; --off 再说一次。最后 --on 打开它，停掉 Gateway（没登记开机自启），另开一个对话说 写本周周报”的实际结果。与 `ax15_correction_survives_compaction_and_reindex` 联合复核，按各自 then 判。合法输入保护不代替拒绝样本，另按 reject 破坏。若 只删除检索结果但从摘要重新带回旧事实 仍能过，重开此卡断言与实跑证据。

- 等 P15-B35、P15-N05、P15-N06、P15-N10、P15-N15、P15-N17、P15-N28。隐式等 P15-G08。解锁 P15-X21。
- [上游](../../tasks/p15-4-memory.json#L2862) `装好的程序，全部用例只敲命令、只看屏幕、磁盘和模型收到的请求`、`project::resume` ← P15-N15、`affected::of` ← P15-N28、`memory::reapply` ← P15-N10、`/memory` ← P15-B35、`mode::set` ← P15-N17。直接使用者 —。
- 写集 tests `crates/agent-cli/tests/memory/memory_scenes.rs`。[change](../../tasks/p15-4-memory.json#L2869) 0 项，[write](../../tasks/p15-4-memory.json#L2870) 0 项。
- 整卡附项 [benign](../../tasks/p15-4-memory.json#L2857) 1、[evidence](../../tasks/p15-4-memory.json#L2858) 1。[挑战 2](../../tasks/_p15-challenges.json#L340)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-memory.json#L2871) 1=7,6、2=1,2、3=3、4=4,8、5=5。[点名](../../tasks/p15-4-memory.json#L2821) 1 `ax15_correction_survives_compaction_and_reindex`、2 `ax15_deleted_source_never_returns`、3 `pt08_two_new_reports_redo_only_what_changed`、4 `pt09_find_the_threshold_then_forget`、5 `from_now_use_this_template`、6 `deleting_a_chat_forgets_what_came_from_it`、7 `slash_memory_shows_last_answer`、8 `told_not_to_remember_and_it_stops`。
- linux、macos。红 `cargo nextest run -p agent-cli --test memory memory_scenes::`。绿 同命令。

### P15-N23

**记忆扩展和超时** · 批 4 · 无 kind · M · 76 轮 · 选删控 · [原件 L513](../../tasks/p15-4-memory.json#L513) · 原批 4

- 设计 [模块 14.1](10-modules.md#L1221)，[读](../../tasks/p15-4-memory.json#L525) `memory-3-1`、`memory-2-4`、`base-3-1`、`00-9`。N-17、N-22，2.4 里不读那一半，N-113、N-116 里扩展带 away、project 那两句。对面用假的 Control。
- 卡约 每轮传入最新项目和排除项，记忆服务超时聊天仍继续，停用后不再调用。拒绝 复用上轮项目造成切换后继续取旧项目资料。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 13 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) MEM-07。片 memory-4。功能点名 —，例名反查 —，场景 —。

**只补验收**　原约　unanswered_turn_is_sent_again 内含跨轮迟到组，memory_off_in_the_log_stops_turns 区分停读与只停记。建议补入 cases 和对应施工组。同一入站序号保持不变，在返回前改变允许读取的作用域，再核 N-17 的作用域和请求代次。不能只比较 seq。理由与反例　旧响应可能在同一轮的后续工具往返才到达，仅按序号识别会漏掉读权限收缩。
**验收差异**　`review_n23_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。用假 Control 挂住首答，再使日志中的模式禁止读取，旧内容、来源标记与下一次查询均零。对照仅停记录仍可读取，未改作用域的同序号重试仍按原例成功。取证 `crates/agent-runner/tests/memory/memory_ext.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-B04。隐式等 P15-G08。解锁 P15-N05、P15-X21。
- [上游](../../tasks/p15-4-memory.json#L586) `memory` ← P15-G08、`MemoryCmd` ← P15-G08、`mode::project_at` ← P15-G08、`HookCtx.view` ← P15-B04、`labels::mark` ← P15-P13、`Control` ← P15-G05、`第一轮等 2 秒，以后等 1 秒`。直接使用者 P15-N05、P15-N29。
- 写集 owns `crates/agent-runner/src/memory/ext.rs`。tests `crates/agent-runner/tests/memory/memory_ext.rs`。[change](../../tasks/p15-4-memory.json#L594) 0 项，[write](../../tasks/p15-4-memory.json#L595) 1 项。
- 整卡附项 [benign](../../tasks/p15-4-memory.json#L582) 3、[evidence](../../tasks/p15-4-memory.json#L583) 1。[挑战 3](../../tasks/_p15-challenges.json#L341)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-memory.json#L597) 1=1,3、2=4,5,2,6、3=7,8,9、4=10,11、5=13,12。[点名](../../tasks/p15-4-memory.json#L526) 1 `turn_once_per_user_message`、2 `unanswered_turn_is_sent_again`、3 `seen_lists_ids_already_in_view`、4 `slow_server_two_seconds`、5 `server_down_chat_continues`、6 `slow_first_turn_still_gets_standing_rules`、7 `no_db_no_connect`、8 `private_chat_is_not_read_into`、9 `memory_off_in_the_log_stops_turns`、10 `turn_carries_what_this_chat_dropped`、11 `switched_project_goes_with_every_turn`、12 `memory_extension_passes_contract_suite` ✓、13 `marks_in_the_reply_are_put_on_the_chat_first`。
- linux、macos。红 `cargo nextest run -p agent-runner --features testkit --test memory memory_ext::`。绿 同命令。

### P15-N24

**memory 工具和命令那一层** · 批 4 · 无 kind · M · 81 轮 · 选删控 · [原件 L761](../../tasks/p15-4-memory.json#L761) · 原批 4

- 设计 [模块 14.1](10-modules.md#L1221)，[读](../../tasks/p15-4-memory.json#L773) `memory-9`、`memory-3-2`、`memory-2-1`、`00-7`、`00-11`。N-72，第 9 节的四个函数（list get uses export 归 N06），N-25、N-28 的回话。搜和打开归 P15-N04、P15-N08。
- 卡约 工具与命令同样核范围和授权，同号重试只记一次，私密聊天不读写。拒绝 工具编辑绕过命令层的确认规则。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 25 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) MEM-07、MEM-03。片 memory-4。功能点名 —，例名反查 —，场景 —。

**保留理由**　工具说明写着不许、代码里其实能走到的动作。用 `add_retried_with_same_id_saves_once` 锁住“提交以后、回复以前断电。重开，用同一个 id 再发”的实际结果。与 `long_text_via_deliver` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 工具编辑绕过命令层的确认规则 仍能过，重开此卡断言与实跑证据。

- 等 P15-N04、P15-N11、P15-N12、P15-N25、P15-N27。隐式等 P15-G08、P15-X46。解锁 P15-B35、P15-C41、P15-N05、P15-N06、P15-N28、P15-X21、P15-X30。
- [上游](../../tasks/p15-4-memory.json#L882) `MemoryCmd` ← P15-G08、`gate::check` ← P15-N03、`store::edit` ← P15-N02、`memory::forget` ← P15-N09、`App.kinds` ← P15-N27、`project::of` ← P15-N12、`mode::project_at` ← P15-G08、`mode::set` ← P15-G08、`channel::tell` ← P15-G04、`approve::propose` ← P15-L08。直接使用者 P15-N06、P15-N28。
- 写集 owns `crates/agent-runner/src/tools/memory.rs`、`crates/agent-runner/src/memory/cmd.rs`。edits `crates/agent-runner/src/memory/store.rs`。tests `crates/agent-runner/tests/memory/tool_memory.rs`。[change](../../tasks/p15-4-memory.json#L893) 2 项，[write](../../tasks/p15-4-memory.json#L896) 2 项。
- 整卡附项 [benign](../../tasks/p15-4-memory.json#L878) 2、[evidence](../../tasks/p15-4-memory.json#L879) 1。[挑战 5](../../tasks/_p15-challenges.json#L342)。外环[主责 / by](goal-outer.md) 0 / 12。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-memory.json#L899) 1=1,17,20、2=3,12,14,25,11,19,16,22,13、3=4,15、4=2,7,23,8,9、5=5,6、6=10,24、7=21,18。[点名](../../tasks/p15-4-memory.json#L774) 1 `tool_actions_and_no_more`、2 `short_id_must_be_unique`、3 `add_without_key_lists_three_similar`、4 `tool_says_it_waits_for_you`、5 `what_was_saved_is_told_with_an_undo`、6 `undo_brings_the_old_one_back`、7 `changing_a_kept_preference_needs_your_word`、8 `a_session_cannot_reach_what_waits_for_you`、9 `turning_it_back_on_from_a_chat_waits_for_you`、10 `tool_writes_and_shows_links`、11 `long_text_via_deliver`、12 `standing_instruction_saved_for_this_project`、13 `tool_follows_the_project_you_switched_to`、14 `first_task_or_memory_makes_the_project`、15 `rule_reply_says_it_is_not_a_lock`、16 `tool_waits_for_a_pending_forget`、17 `private_chat_tool_neither_reads_nor_writes`、18 `off_is_the_only_switch_it_gets`、19 `add_retried_with_same_id_saves_once`、20 `memory_tool_passes_contract_suite`、21 `a_click_on_the_forget_ask_really_forgets`、22 `tool_obeys_off_written_in_the_chat`、23 `agent_edit_goes_through_the_same_gate`、24 `the_tool_can_page_past_five`、25 `reason_scope_and_due_are_kept`。
- linux、macos。红 `cargo nextest run -p agent-runner --features testkit --test memory tool_memory::`。绿 同命令。

### P15-N25

**忘记，没抹完的、断电** · 批 4 · 无 kind · M · 79 轮 · 删控复 · [原件 L1382](../../tasks/p15-4-memory.json#L1382) · 原批 4

- 设计 [模块 14.3](10-modules.md#L1261)，[读](../../tasks/p15-4-memory.json#L1394) `memory-6-1`、`memory-6-2`、`memory-2-3`、`runner-14`、`base-12-2`。waiting、forget::resume 和 6.1 的断电表，N-47、N-51、N-73。
- 卡约 占用中的会话延迟擦除，断电重启继续清理，重建索引不得复活原文。拒绝 只清当前库，任务结束时又写回被忘记内容。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 11 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) MEM-06。片 memory-4。功能点名 —，例名反查 —，场景 —。

**保留理由**　只在八个写好的断点上对，别处断了会留一份原文的实现。用 `crash_at_each_step_then_done` 锁住“八次，分别断在，① begin 只写了半行 ② begin 写完、删库提交前 ③ more 写完、提交前 ④ runner.db 提交后、删 cache/history.db 前 ⑤ 历史索引删了、抹会话前 ⑥ 抹完 s2、还没抹 s4 ⑦ 开场话抹了、会话还没接上 ⑧ 旧页没冲、done 没写。每次重开后调 forget::resume(core)”的实际结果。与 `other_chats_still_save_while_one_is_erased` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 只清当前库，任务结束时又写回被忘记内容 仍能过，重开此卡断言与实跑证据。

- 等 P15-N09。隐式等 P15-G08。解锁 P15-B35、P15-N10、P15-N17、P15-N24、P15-X21、P15-X30。
- [上游](../../tasks/p15-4-memory.json#L1447) `memory::forget` ← P15-N09、`forget::resume` ← P15-G08、`memory::watch` ← P15-N07、`catch_up` ← P15-N07、`session::aside` ← P15-R22、`task::scrub` ← P15-R32、`cut::at` ← P15-G02。直接使用者 P15-N10、P15-N17。
- 写集 edits `crates/agent-runner/src/memory/forget.rs`、`crates/agent-runner/src/memory/store.rs`、`crates/agent-runner/src/memory/index.rs`、`crates/agent-runner/src/memory/settle.rs`。tests `crates/agent-runner/tests/memory/memory_forget_wait.rs`、`crates/agent-runner/tests/memory/crash_memory_forget.rs`。[change](../../tasks/p15-4-memory.json#L1455) 4 项，[write](../../tasks/p15-4-memory.json#L1460) 0 项。
- 整卡附项 [benign](../../tasks/p15-4-memory.json#L1443) 2、[evidence](../../tasks/p15-4-memory.json#L1444) 1。[挑战 2](../../tasks/_p15-challenges.json#L343)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-memory.json#L1461) 1=1,3、2=4,2、3=5,9,6、4=8,7、5=11、6=10。[点名](../../tasks/p15-4-memory.json#L1395) 1 `output_of_running_task_scrubbed_when_it_ends`、2 `pack_data_written_back_later_goes_too`、3 `locked_chat_erased_later`、4 `open_chat_erased_at_next_message`、5 `open_chat_does_not_save_it_again`、6 `other_chats_still_save_while_one_is_erased` ✓、7 `words_you_typed_stay_unless_asked`、8 `reindex_skips_what_is_being_forgotten`、9 `user_can_teach_again`、10 `crash_at_each_step_then_done`、11 `readers_delay_page_flush`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test memory memory_forget_wait:: crash_memory_forget::`。绿 同命令。

### P15-N27

**自己加种类和关系** · 批 4 · 无 kind · M · 80 轮 · 选删控 · [原件 L290](../../tasks/p15-4-memory.json#L290) · 原批 4

- 设计 [模块 14.1](10-modules.md#L1221)，[读](../../tasks/p15-4-memory.json#L302) `memory-1-4`、`memory-1-1`、`memory-2-1`、`memory-2-2`、`base-9-1`。1.4（N-88、N-89），base.md B-270。
- 卡约 不同包的同名种类分开存放，改版后链接指向新版，断电时条目与连线同存亡。拒绝 仅以短名称定位种类让两个包共用记录。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 10 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) MEM-02。片 memory-4。功能点名 —，例名反查 —，场景 —。

**保留理由**　给自带的和登记的种类走了两条路，规矩不一样的实现。用 `links_and_entry_land_together` 锁住“两份各在 db.commit.before、db.commit.after 断电，重开看库，再直接调一次同样的 learn、edit（不经分派，没有请求编号去重）”的实际结果。与 `pack_off_keeps_what_was_saved` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 仅以短名称定位种类让两个包共用记录 仍能过，重开此卡断言与实跑证据。

- 等 P15-N03、P15-N04、P15-N09。隐式等 P15-G08。解锁 P15-D41、P15-N24、P15-X21、P15-X30。
- [上游](../../tasks/p15-4-memory.json#L349) `Kinds` ← P15-G08、`packs::check` ← P15-B21、`setup::load` ← P15-B12、`App::off` ← P15-B14、`gate::check` ← P15-N03、`store::links` ← P15-N02、`memory::forget` ← P15-N09。直接使用者 P15-D41、P15-N24。
- 写集 owns `crates/agent-std/src/config/kinds.rs`。edits `crates/agent-std/src/config/keys.rs`、`crates/agent-std/src/setup/packs/manifest.rs`、`crates/agent-std/src/setup/load.rs`、`crates/agent-runner/src/memory/gate.rs`、`crates/agent-runner/src/memory/store.rs`。tests `crates/agent-runner/tests/memory/memory_kinds.rs`、`crates/agent-std/tests/memory/config_kinds.rs`。[change](../../tasks/p15-4-memory.json#L357) 5 项，[write](../../tasks/p15-4-memory.json#L363) 1 项。
- 整卡附项 [benign](../../tasks/p15-4-memory.json#L346) 2。[挑战 3](../../tasks/_p15-challenges.json#L344)。外环[主责 / by](goal-outer.md) 0 / 3。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-memory.json#L365) 1=1,2,9、2=8、3=3,7、4=4、5=6、6=5,10。[点名](../../tasks/p15-4-memory.json#L303) 1 `pack_kind_is_saved_changed_and_forgotten`、2 `same_short_name_in_two_places_stays_apart`、3 `unknown_kind_or_field_is_named`、4 `confirm_kind_waits_for_you`、5 `link_follows_a_new_version`、6 `system_links_cannot_be_written`、7 `pack_off_keeps_what_was_saved`、8 `bad_declarations_stop_the_pack_not_the_program`、9 `nothing_declared_changes_nothing` ✓、10 `links_and_entry_land_together`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test memory memory_kinds:: && cargo nextest run -p agent-std --features testkit --test memory config_kinds::`。绿 同命令。

### P15-N28

**旧数还在谁那里、整场对话的目录** · 批 4 · 无 kind · L · 83 轮 · 组控复 · [原件 L1994](../../tasks/p15-4-memory.json#L1994) · 原批 4

- 设计 [模块 14.5](10-modules.md#L1292)，[读](../../tasks/p15-4-memory.json#L2006) `memory-7-4`、`memory-7-5`、`memory-7-2`、`memory-1-3`、`memory-6-1`。7.4、7.5（N-93、N-94、N-96）。
- 卡约 纠正记忆后点名真实使用旧值的任务，重做后消除对应过期提示。拒绝 按关键词猜测使用关系而漏报正在运行的步骤。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 14 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) MEM-05、MEM-08。片 memory-4。功能点名 —，例名反查 —，场景 —。

**保留理由**　在圈、菱形、多次换版的连线上漏报或重报的实现。用 `correction_stands_when_cut_before_the_answer` 锁住“①更正提交以后、算 affected 以前断电，重开再开一个新对话 ②keep 那次提交以前、以后各断一次电”的实际结果。与 `unused_fact_adds_no_lines` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 按关键词猜测使用关系而漏报正在运行的步骤 仍能过，重开此卡断言与实跑证据。

- 等 P15-N05、P15-N07、P15-N08、P15-N09、P15-N15、P15-N24。隐式等 P15-G08、P15-X46。解锁 P15-N22、P15-X21。
- [上游](../../tasks/p15-4-memory.json#L2071) `affected::of` ← P15-G08、`check::live` ← P15-N14、`store::links` ← P15-N02、`memory::used` ← P15-N05、`catch_up` ← P15-N07、`ChatSource::open` ← P15-N08、`project/brief.rs` ← P15-N12、`memory/cmd.rs` ← P15-N24、`artifact::list` ← P15-L13、`find::who` ← P15-K07。直接使用者 P15-N22。
- 写集 owns `crates/agent-runner/src/project/affected.rs`、`crates/agent-runner/src/memory/outline.rs`。edits `crates/agent-runner/src/project/resume.rs`、`crates/agent-runner/src/project/brief.rs`、`crates/agent-runner/src/memory/history.rs`、`crates/agent-runner/src/memory/cmd.rs`、`crates/agent-cli/tests/memory/cmd_project.rs`。tests `crates/agent-runner/tests/memory/project_affected.rs`、`crates/agent-runner/tests/memory/memory_outline.rs`。[change](../../tasks/p15-4-memory.json#L2082) 5 项，[write](../../tasks/p15-4-memory.json#L2088) 2 项。
- 整卡附项 [benign](../../tasks/p15-4-memory.json#L2067) 1、[evidence](../../tasks/p15-4-memory.json#L2068) 1。[挑战 4](../../tasks/_p15-challenges.json#L345)。外环[主责 / by](goal-outer.md) 0 / 3。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-memory.json#L2091) 1=1,8,9、2=2、3=3,4,5、4=6,10,7、5=11,12、6=13,14。[点名](../../tasks/p15-4-memory.json#L2007) 1 `correction_names_the_work_that_used_it`、2 `running_step_is_found_by_what_it_was_given`、3 `redone_work_drops_off`、4 `forget_and_expiry_are_found_too`、5 `out_of_date_stays_on_the_project_card`、6 `keep_marks_only_that_task`、7 `keep_typed_in_the_terminal_marks_it`、8 `unused_fact_adds_no_lines`、9 `long_lists_are_cut_and_say_so`、10 `correction_stands_when_cut_before_the_answer`、11 `whole_chat_lists_turns_decisions_and_versions`、12 `long_chat_comes_in_pages`、13 `closed_chats_stay_closed`、14 `search_points_at_the_whole_chat`。
- linux、macos。红 `cargo nextest run -p agent-runner --features testkit --test memory project_affected:: memory_outline:: && cargo nextest run -p agent-cli --test memory cmd_project::`。绿 同命令。

### P15-N29

**搬进来的旧对话搜得到。说了别再用的不带进来** · 批 4 · 无 kind · M · 85 轮 · 选控 · [原件 L2100](../../tasks/p15-4-memory.json#L2100) · 原批 4

- 设计 [模块 14.2](10-modules.md#L1247)，[读](../../tasks/p15-4-memory.json#L2112) `memory-5`、`memory-3-1`、`base-12-4`、`base-12-5`、`find-6`。N-112、N-113。find.md K-19 第 2 条里“这个对话说过别再用”。
- 卡约 导入聊天能搜索但不触发模型，停用来源的新版和助手读取跨重启仍被排除。拒绝 只按旧版本编号拦截导致更新后重新注入。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 12 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) API-07、API-08。片 chat-4。功能点名 —，例名反查 —，场景 —。

**保留理由**　三处去掉的写法不一样，换一条路又带回来的实现。用 `cut_while_indexing_an_import` 锁住“第二批提交前、后各断电一次。重开补完”的实际结果。与 `imported_chats_cost_no_model` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 只按旧版本编号拦截导致更新后重新注入 仍能过，重开此卡断言与实跑证据。

- 等 P15-B56、P15-N05、P15-N06、P15-N08、P15-N17。隐式等 P15-G08、P15-X46、P15-X50。解锁 P15-X21、P15-X30。
- [上游](../../tasks/p15-4-memory.json#L2168) `sources::of` ← P15-B56、`catch_up` ← P15-N07、`ChatSource` ← P15-N08、`memory::rules` ← P15-N11、`store::links` ← P15-N02、`find::look` ← P15-K07、`memory/ext.rs` ← P15-N23。直接使用者 —。
- 写集 edits `crates/agent-runner/src/memory/index.rs`、`crates/agent-runner/src/memory/settle.rs`、`crates/agent-runner/src/memory/history.rs`、`crates/agent-runner/src/memory/turn.rs`、`crates/agent-runner/src/route/brief.rs`、`crates/agent-runner/src/find/look.rs`。tests `crates/agent-runner/tests/memory/memory_imported.rs`、`crates/agent-runner/tests/memory/crash_memory_imported.rs`。[change](../../tasks/p15-4-memory.json#L2176) 6 项，[write](../../tasks/p15-4-memory.json#L2183) 0 项。
- 整卡附项 [benign](../../tasks/p15-4-memory.json#L2164) 2、[evidence](../../tasks/p15-4-memory.json#L2165) 1。[挑战 3](../../tasks/_p15-challenges.json#L346)。外环[主责 / by](goal-outer.md) 0 / 4。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-memory.json#L2184) 1=1、2=2、3=3、4=6,7,12、5=8,10。组外 4、5、9、11。[点名](../../tasks/p15-4-memory.json#L2113) 1 `imported_words_are_found`、2 `imported_chats_cost_no_model`、3 `longer_import_is_read_again_from_the_start`、4 `a_copy_is_settled_for_new_words_only` ✓、5 `forgetting_an_imported_chat` ✓、6 `dropped_memory_stays_out_here`、7 `newer_version_and_rules_stay_out_too`、8 `dropped_document_is_left_out_of_search`、9 `other_chats_still_get_it` ✓、10 `helper_does_not_get_it_back`、11 `cut_while_indexing_an_import` ✓、12 `still_out_after_a_restart`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test memory memory_imported:: crash_memory_imported::`。绿 同命令。
