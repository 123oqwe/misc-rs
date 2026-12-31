# act · 26 张主记录

[首页](goal.md) · [字段规则与全卡索引](goal-index.md) · [执行模板](goal-execute.md) · [依赖](goal-schedule.md) · [专题](goal-components.md)

取 c5a21d0。条目中的“验收差异”是审议编号，纠正文义优先沿用原例，提议增量未生效。按原文件内 cases 从 1 开始，施工一栏左边为步骤，右边为用例位置，✓ 为原 expect: pass。点原件看完整输入和步骤，不以转述重写期望。

### P15-P01

**三档权限档和 class 键** · 批 1 · 无 kind · S · 4 轮 · 选控复 · [原件 L6](../../tasks/p15-1-act.json#L6) · 原批 1

- 设计 [模块 6.2](10-modules.md#L391)，[读](../../tasks/p15-1-act.json#L18) `act-3-1`、`act-2-1`。3.1。旧的 evaluate(profile, call) 留着，另加带类别的 evaluate_as。
- 卡约 三档规则对同一动作分类裁决，类别和路径条件必须同时匹配。拒绝 只匹配类别就授权所有目录。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 7，例 [permissions.rs](../../../crates/agent-std/src/ext/permissions.rs)。测试 9 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ACT-01、ACT-14。片 permit-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　几条都对上时，用了先碰到的或最后碰到的那条，不是最严的。用 `unknown_class_names_nearest` 锁住“各解析一次”的实际结果。与 `old_profiles_same_verdicts` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 只匹配类别就授权所有目录 仍能过，重开此卡断言与实跑证据。

- 等 —。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-E17、P15-P02、P15-X06。
- [上游](../../tasks/p15-1-act.json#L61) `pick`、`rule_matches_path`、`overlay`、`evaluate_as` ← P15-G02。直接使用者 P15-P02、P15-P05、P15-P06、P15-P11、P15-E17、P15-W03、P15-W05。
- 写集 owns `crates/agent-std/profiles/free.toml`、`crates/agent-std/profiles/balanced.toml`、`crates/agent-std/profiles/careful.toml`。edits `crates/agent-std/src/ext/permissions.rs`、`crates/agent-std/src/config/profiles.rs`、`crates/agent-std/profiles/default.toml`、`crates/agent-std/profiles/readonly.toml`、`crates/agent-std/tests/config_profiles.rs`、`crates/agent-std/tests/config_load.rs`、`crates/agent-cli/tests/run_oneshot.rs`。tests `crates/agent-std/tests/act/ext_profiles.rs`。[change](../../tasks/p15-1-act.json#L66) 10 项，[write](../../tasks/p15-1-act.json#L77) 3 项。
- 整卡附项 [benign](../../tasks/p15-1-act.json#L58) 2。[挑战 2](../../tasks/_p15-challenges.json#L347)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-act.json#L81) 1=1,3,5、2=4、3=2,6,8、4=7,9。[点名](../../tasks/p15-1-act.json#L19) 1 `class_rule_matches`、2 `three_profiles_verdict_table`、3 `class_rule_with_paths_needs_both`、4 `unknown_class_names_nearest`、5 `old_profiles_same_verdicts` ✓、6 `default_and_readonly_only_gain_local_reads`、7 `builtin_profile_names_are_not_checked` ✓、8 `user_profile_file_overrides_builtin`、9 `careful_net_list_is_exact`。
- —。红 `cargo nextest run -p agent-std --features testkit --test config_profiles --test config_load && cargo nextest run -p agent-std --features testkit --test act ext_profiles:: && cargo nextest run -p agent-cli --test run_oneshot`。绿 同命令。

### P15-P02

**工具归类** · 批 1 · 无 kind · L · 5 轮 · 控 · [原件 L88](../../tasks/p15-1-act.json#L88) · 另审，若采纳在原批骨架前定兼容面，批 1

- 设计 [模块 6.1](10-modules.md#L366)，[读](../../tasks/p15-1-act.json#L100) `act-2-1`、`act-2-2`、`act-2-5`、`act-5-2`、`00-14-1`。2.1、2.2、2.5，P-48、P-94。金额和币种。save/state.rs 里读文件的那几个。
- 卡约 从真实工具参数核对目标、金额和内容指纹，按效果识别操作类别。拒绝 直接信任外部服务声称的只读标签。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 28 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ACT-01。片 permit-1。功能点名 05.1，例名反查 05.1，场景 —。

**另审增量**　原约　digest_vectors 与 key_order_same_digest 固定动作摘要，未包括实现、包内容和依赖。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。先给 internal_tools_are_local 的假工具写清 effect，真 agent 的只读属性交 P15-A06 核，见岗位专题。另审增量如下。保留原摘要向量及外发去重键。给受限调用另附可信实现依据，由宿主从登记来源、包树、连接身份、实际选中依赖解析，缺少证据要标明，不能从参数或工具自报读取。理由与反例　把程序版本混入外发幂等键会使同一封邮件变成第二笔新动作。
**验收差异**　`review_p02_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。相同目标、参数和附件只替换实现，原摘要相等而实现依据不同。调整无关包、参数键序或伪造来源字段不能改变真实实现归属。日志无凭据。取证 `crates/agent-std/tests/act/act_describe.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-P01。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-L02、P15-L10、P15-P03、P15-P04、P15-P23、P15-R48、P15-X06。
- [上游](../../tasks/p15-1-act.json#L219) `evaluate_as` ← P15-P01、`stamp` ← P15-G02、`EffectClass`、`sha2`、`toml`。直接使用者 P15-P03、P15-P04、P15-P23、P15-P22、P15-P07、P15-L02、P15-L10、P15-R16、P15-P14、P15-P16、P15-P21、P15-P25、P15-T17、P15-R48、P15-V09、P15-V11、P15-P20。
- 写集 owns `crates/agent-std/src/ext/actions.rs`、`crates/agent-std/profiles/words.toml`、`crates/agent-std/src/save/state.rs`。tests `crates/agent-std/tests/act/act_describe.rs`。[change](../../tasks/p15-1-act.json#L225) 0 项，[write](../../tasks/p15-1-act.json#L226) 3 项。
- 整卡附项 [benign](../../tasks/p15-1-act.json#L216) 10。[挑战 4](../../tasks/_p15-challenges.json#L348)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-act.json#L230) 1=1,24、2=3,4,15,16、3=5,17、4=6,7,8,9、5=2,10,11,12,13,14,18,19、6=20,21,22,23、7=25,26,27、8=28。[点名](../../tasks/p15-1-act.json#L101) 1 `class_names_and_tiers`、2 `named_examples_from_the_item`、3 `tool_words_table`、4 `delete_draft_is_delete_create_draft_is_draft`、5 `send_draft_is_send_not_draft`、6 `sql_drop_in_query_tool_asks`、7 `sql_is_judged_as_a_whole_statement`、8 `sql_words_in_quotes_or_names_stay_read` ✓、9 `search_query_is_not_sql` ✓、10 `server_cannot_label_itself`、11 `hint_table`、12 `servers_people_really_use_are_read_right`、13 `path_tools_ask_the_environment`、14 `write_tmp_and_cache_no_ask`、15 `list_orders_is_read` ✓、16 `remove_label_is_change`、17 `tidy_verbs_ignore_the_noun`、18 `unannotated_get_tool_is_read` ✓、19 `internal_tools_are_local`、20 `own_address_is_own`、21 `target_from_the_first_filled_argument`、22 `declared_fields_are_used`、23 `currency_table`、24 `second_git_push_is_not_recorded`、25 `digest_vectors`、26 `key_order_same_digest`、27 `big_attachment_uses_size_and_time`、28 `reclassified_tool_wins`。
- —。红 `cargo nextest run -p agent-std --features testkit --test act act_describe::`。绿 同命令。

### P15-P03

**命令归类** · 批 1 · 无 kind · L · 6 轮 · 控 · [原件 L240](../../tasks/p15-1-act.json#L240) · 原批 1

- 设计 [模块 6.1](10-modules.md#L366)，[读](../../tasks/p15-1-act.json#L252) `act-2-3`、`act-2-1`、`act-2-2`。2.3（P-106、P-107 除外），含 P-96 那个选项、P-33 的 self_approval、command_class、表里每行的例子、split。
- 卡约 以组合命令核对最高风险类别与真实目标，纯引用文字不触发误判。拒绝 只看第一条子命令漏掉后续发布。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 30 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ACT-01。片 permit-1。功能点名 —，例名反查 01.2，场景 —。

**保留理由**　取了头一段或末一段的类别，或把 outside、publish、delete、pay 谁重写反。用 `substitution_searches_the_whole_text` 锁住“①echo $(git push origin main) ② echo npm publish  ③diff &lt;(terraform destroy) a ④echo $(date)”的实际结果。与 `echo_with_git_push_in_quotes_no_ask` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 只看第一条子命令漏掉后续发布 仍能过，重开此卡断言与实跑证据。

- 等 P15-P02。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-P05、P15-P23、P15-V02、P15-X06。
- [上游](../../tasks/p15-1-act.json#L379) `describe` ← P15-P02、`sections` ← P15-P02、`insert_file`、`toml`。直接使用者 P15-P05、P15-P23、P15-V02、P15-P18、P15-V11。
- 写集 owns `crates/agent-std/profiles/commands.toml`。edits `crates/agent-std/src/ext/actions.rs`、`crates/agent-std/profiles/words.toml`。tests `crates/agent-std/tests/act/act_commands.rs`。[change](../../tasks/p15-1-act.json#L384) 3 项，[write](../../tasks/p15-1-act.json#L388) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-act.json#L376) 13。[挑战 3](../../tasks/_p15-challenges.json#L349)。外环[主责 / by](goal-outer.md) 0 / 4。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-act.json#L390) 1=4,3、2=18,7、3=2,15,16,17、4=11,12,13、5=5,8,9,10,30,6、6=14,20,21、7=1,29,19,27,28、8=22,23,24,25,26。[点名](../../tasks/p15-1-act.json#L253) 1 `command_table`、2 `command_class_needs_only_the_text`、3 `every_row_passes_its_own_examples`、4 `split_and_take_the_heaviest`、5 `substitution_searches_the_whole_text`、6 `unbalanced_quotes_do_not_panic`、7 `echo_with_git_push_in_quotes_no_ask`、8 `heredoc_commit_then_push_no_ask`、9 `quoted_heredoc_body_is_not_searched` ✓、10 `heredoc_that_runs_is_still_searched`、11 `git_push_own_branch_no_ask`、12 `pushing_a_tag_name_is_publish`、13 `current_branch_and_default_branch`、14 `gh_repo_comes_from_origin`、15 `curl_post_localhost_no_ask`、16 `curl_read_is_free_in_balanced`、17 `curl_in_careful_asks_only_with_hosts` ✓、18 `read_only_list`、19 `same_commands_without_isolation`、20 `object_is_program_and_subcommand`、21 `mixed_command_lists_every_part`、22 `self_approval_commands_are_spotted`、23 `heredoc_mentioning_openagent_allow_not_blocked`、24 `openagent_task_list_no_ask` ✓、25 `openagent_config_connect_not_blocked` ✓、26 `undo_own_changes_no_ask`、27 `bash_isolation_and_hosts`、28 `command_can_be_reclassified`、29 `looking_and_local_dev_are_not_publishing`、30 `unquoted_heredoc_text_is_not_a_command` ✓。
- —。红 `cargo nextest run -p agent-std --features testkit --test act act_commands::`。绿 同命令。

### P15-P04

**授权文件** · 批 1 · 无 kind · L · 6 轮 · 选控复 · [原件 L400](../../tasks/p15-1-act.json#L400) · 另审，若采纳在原批骨架前定兼容面，批 1

- 设计 [模块 6.2](10-modules.md#L391)，[读](../../tasks/p15-1-act.json#L412) `act-4-1`、`act-4-2`、`act-4-3`、`act-2-5`、`00-9`。第 4 节（P-34、P-110 的命令行归 P15-P10），含坏了一条、恢复备份和断电。
- 卡约 授权文件并发更新、撤回及恢复后逐项核对用户、作用域与有效期。拒绝 恢复备份时重新启用已撤销授权。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 29 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ACT-02、ACT-09。片 permit-1。功能点名 —，例名反查 —，场景 —。

**另审增量**　原约　cover_table、revoke_by_each_kind 和 revoked_grant_in_backup_stays_off 核授权对象、范围和恢复。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。如启用绑定，按实际实现及其有效依赖限制授权适用范围。保持本人手工规则的原范围，旧记录缺依据时不自动转成新实现的批准。理由与反例　同名重装、依赖换源或连接换账号后按名字匹配会错借长期授权。
**验收差异**　`review_p04_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。给 A 保存授权，换成同名 B 后不能命中，重启和恢复旧备份仍不能命中。A 未变且未撤时可复用，撤包授权不删除无关手工规则。取证 `crates/agent-std/tests/act/act_grants.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-P02。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-B22、P15-B23、P15-B34、P15-L16、P15-L25、P15-P05、P15-P10、P15-S41、P15-X06。
- [上游](../../tasks/p15-1-act.json#L536) `Watch` ← P15-P02、`sections` ← P15-P02、`replace_file` ← P1-X47、`占住 grants.lock，两个进程不会互相盖`、`toml`、`current_exe`。直接使用者 P15-P05、P15-P22、P15-P06、P15-P10、P15-B22、P15-B23、P15-B34、P15-E28、P15-L25、P15-L12、P15-L16、P15-T01、P15-P13、P15-P15、P15-P24、P15-C07、P15-S41、P15-A23、P15-C43。
- 写集 owns `crates/agent-std/src/ext/grants.rs`。edits `crates/agent-std/src/save/state.rs`。tests `crates/agent-std/tests/act/act_grants.rs`。[change](../../tasks/p15-1-act.json#L543) 1 项，[write](../../tasks/p15-1-act.json#L545) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-act.json#L533) 8。[挑战 4](../../tasks/_p15-challenges.json#L350)。外环[主责 / by](goal-outer.md) 0 / 7。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-act.json#L547) 1=1、2=3,9,10,2、3=5,6,11,14,12,13、4=7,8,4、5=15,16,20、6=18,26,17、7=19,21、8=22,23,24,25,27,28、9=29。[点名](../../tasks/p15-1-act.json#L413) 1 `add_list_revoke`、2 `hand_edit_is_seen`、3 `cover_table`、4 `password_grant_covers_nothing_else`、5 `project_scope_is_git_top`、6 `scopes_lists_every_way_this_session_matches`、7 `pay_without_amount_not_covered`、8 `max_in_another_currency_asks`、9 `looked_lists_near_misses`、10 `new_wording_same_person_no_ask`、11 `child_session_uses_parent_grant`、12 `guest_does_not_use_your_standing_permissions`、13 `your_own_chat_still_uses_your_permissions`、14 `session_grant_expires_after_30_days`、15 `one_broken_entry_keeps_the_others`、16 `unreadable_file_uses_last_good_copy`、17 `revoke_works_with_one_broken_entry`、18 `revoke_by_each_kind`、19 `two_processes_add_both_kept`、20 `comments_survive`、21 `crash_between_temp_and_rename_keeps_old`、22 `restore_keeps_current_grants`、23 `revoked_grant_in_backup_stays_off`、24 `confirm_turns_all_on_at_once`、25 `crash_during_restore_then_again`、26 `reclassify_takes_effect_next_call`、27 `restore_merges_withdrawn_at_once`、28 `withdrawn_list_is_read_in_one_place`、29 `grant_use_is_kept_beside_the_file`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test act act_grants::`。绿 同命令。

### P15-P05

**一次判断** · 批 1 · 无 kind · L · 7 轮 · 选控复 · [原件 L558](../../tasks/p15-1-act.json#L558) · P15-G02 前定边界，批 1 验

- 设计 [模块 6.2](10-modules.md#L391)，[读](../../tasks/p15-1-act.json#L570) `act-5-1`、`act-4-3`、`act-3-2`、`act-2-3`、`00-14-1`。5.1（含 would、never、summary、plain_env）、P-30、P-88。P-95、P-43、P-51、P-52 归 P22。
- 卡约 相同动作在会话、流程和子任务上遵守最严边界，解释与实际决定一致。拒绝 先命中放行记录而忽略显式禁止规则。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [permissions.rs](../../../crates/agent-std/src/ext/permissions.rs)。测试 25 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ACT-02、ACT-03、ACT-09、ACT-15。片 permit-1。功能点名 05.1，例名反查 05.1，场景 AX13、SB14。

**另审增量**　原约　strictest_of_all_caps 和 never_hides_only_fully_denied_tools 区分静态全拒与按参数裁决。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。已选严格上限作为真实动作的前置条件，先判是否允许这条调用路径，再走原策略项。would 与 judge 读取同一来源，不把目录展示当作授权。理由与反例　历史同意、宽松预设以及只读名称都不应扩大明确上限。
**验收差异**　`review_p05_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。给被排除工具已有长期授权且选 free，would 与真实动作均拒绝，零待办零执行。保留合法工具对不同路径分别允许或拒绝的能力。取证 `crates/agent-std/tests/act/act_judge.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-E02、P15-P03、P15-P04。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-N20、P15-P06、P15-P07、P15-P22、P15-P23、P15-R16、P15-X06。
- [上游](../../tasks/p15-1-act.json#L679) `evaluate_as` ← P15-P01、`check` ← P15-P04、`self_approval` ← P15-P03、`View` ← P15-E02、`Blocked` ← P15-G02、`hook_ctx`。直接使用者 P15-P22、P15-P06、P15-P07、P15-P11、P15-R16、P15-P14、P15-B57、P15-T05、P15-A11、P15-W15、P15-B56。
- 写集 edits `crates/agent-std/src/ext/permissions.rs`。tests `crates/agent-std/tests/act/act_judge.rs`。[change](../../tasks/p15-1-act.json#L686) 2 项，[write](../../tasks/p15-1-act.json#L689) 0 项。
- 整卡附项 [benign](../../tasks/p15-1-act.json#L675) 6、[evidence](../../tasks/p15-1-act.json#L676) 1。[挑战 5](../../tasks/_p15-challenges.json#L351)。外环[主责 / by](goal-outer.md) 0 / 5。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-act.json#L690) 1=25,1,20,10,11、2=3,7,8,12,4、3=14,15,13,2、4=5,6、5=9,21,16、6=17,18,19、7=22,23,24。[点名](../../tasks/p15-1-act.json#L571) 1 `same_answer_chat_cron_flow`、2 `judge_order_first_answer_wins`、3 `cli_allow_from_agent_is_blocked`、4 `free_denies_only_three_kinds`、5 `deny_rule_beats_grant_and_names_the_line`、6 `judge_error_is_deny_with_way`、7 `hidden_path_blocked_without_asking`、8 `hidden_path_in_command_blocked_without_sandbox`、9 `by_has_four_forms`、10 `strictest_of_all_caps`、11 `child_keeps_parent_grants`、12 `never_label_denies_only_that_class`、13 `never_send_becomes_ask_after_you_speak`、14 `reject_blocks_the_same_digest_only`、15 `reject_then_user_message_can_ask_again`、16 `gate_rerun_same_answer`、17 `other_asked_once_then_silent`、18 `no_sandbox_python_asked_once_per_project`、19 `browser_tests_on_a_mac_ask_once`、20 `every_reason_has_its_sentence`、21 `ext_order_and_recheck_list`、22 `would_matches_judge`、23 `never_hides_only_fully_denied_tools`、24 `summary_text_and_hash`、25 `blocked_always_has_a_way`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test act act_judge::`。绿 同命令。

### P15-P06

**预设** · 批 1 · 无 kind · M · 12 轮 · 选控复 · [原件 L922](../../tasks/p15-1-act.json#L922) · 另审，若采纳在原批骨架前定兼容面，批 1

- 设计 [模块 6.2](10-modules.md#L391)，[读](../../tasks/p15-1-act.json#L934) `act-3-2`、`act-3-3`、`act-5-1`、`box-13`、`base-6-2`。3.2、3.3，含 Preset::fits。
- 卡约 不具隔离能力时核对环境选择和无人值守命令是否获准。拒绝 无候选可用时静默退回宿主执行未授权命令。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [permissions.rs](../../../crates/agent-std/src/ext/permissions.rs)。测试 16 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ACT-14。片 permit-1。功能点名 —，例名反查 —，场景 —。

**另审增量**　原约　resolve_table 允许若干组合退回 local，listed_fallback_is_taken_with_a_note 按候选顺序选。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。只在宿主明确要求最低隔离能力时，先按不可放宽的读写、联网、资源限制及可用后端筛候选，再按原顺序选择。保留未指定时原有十八格。理由与反例　环境名字、预设和当前机器能兑现的约束是三件事，旧的有提示降级不满足强制隔离。
**验收差异**　`review_p06_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。同一缺 sandbox 的机器，默认有人在场仍按原例告知，严格只许 sandbox 时不启任何命令。若明确允许且 container 满足则记录原因并选它，两者都不符时直接阻断。取证 `crates/agent-std/tests/act/act_preset.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-E16、P15-P05、P15-P23。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-B11、P15-B34、P15-D11、P15-D43、P15-D44、P15-P11、P15-P12、P15-V02、P15-X06、P15-X42。
- [上游](../../tasks/p15-1-act.json#L1007) `CAREFUL_NET` ← P15-P01、`EnvProbe` ← P15-E16、`describe` ← P15-P23、`list` ← P15-P04、`blocked` ← P15-P05。直接使用者 P15-P12、P15-B11、P15-B34、P15-X05、P15-V06。
- 写集 edits `crates/agent-std/src/ext/permissions.rs`。tests `crates/agent-std/tests/act/act_preset.rs`、`crates/agent-std/tests/act/os_act_preset.rs`。[change](../../tasks/p15-1-act.json#L1013) 1 项，[write](../../tasks/p15-1-act.json#L1015) 0 项。
- 整卡附项 [benign](../../tasks/p15-1-act.json#L1003) 8、[evidence](../../tasks/p15-1-act.json#L1004) 1。[挑战 2](../../tasks/_p15-challenges.json#L352)。外环[主责 / by](goal-outer.md) 0 / 45。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-act.json#L1016) 1=1,2,4、2=15,14,6、3=3、4=11,13,12,16、5=5,8,9,10,7。[点名](../../tasks/p15-1-act.json#L935) 1 `resolve_table`、2 `environment_not_probed_counts_as_usable`、3 `listed_fallback_is_taken_with_a_note`、4 `unknown_preset_lists_three`、5 `switching_preset_only_reopens_when_needed`、6 `docker_installed_later_is_seen`、7 `os_windows_balanced_session`、8 `no_sandbox_git_status_no_ask`、9 `no_sandbox_edit_no_ask`、10 `no_sandbox_cargo_asked_once`、11 `unattended_shell_without_sandbox_lists_every_way`、12 `project_grant_keeps_bash_while_you_are_away`、13 `unattended_read_only_task_runs_without_sandbox`、14 `unattended_uses_container_when_no_sandbox`、15 `note_says_what_to_use_instead`、16 `what_runs_by_itself_waits_for_the_same_yes`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test act act_preset:: os_act_preset::`。绿 同命令。

### P15-P07

**写待办、跑之前再查** · 批 1 · 无 kind · L · 10 轮 · 控 · [原件 L1023](../../tasks/p15-1-act.json#L1023) · 另审，若采纳在原批骨架前定兼容面，批 1

- 设计 [模块 6.1](10-modules.md#L366)，[读](../../tasks/p15-1-act.json#L1035) `act-5-2`、`act-5-3`、`act-5-4`、`act-4-1`、`act-2-3`。5.2、5.3（含 P-97 的 picked、P-103、P-104 的 pick_label）、5.4（对象版本除外）。
- 卡约 批准后改变目标或附件再执行，复查须阻断且一次凭证不能复用。拒绝 仅按工具名复用不同参数的批准。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 29 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ACT-02、ACT-03、ACT-09。片 permit-1。功能点名 05.2、05.3，例名反查 05.2、05.3，场景 —。

**另审增量**　原约　approved_for_a_sent_to_b_is_denied、revoked_mid_batch_stops_rest 核对象和撤权，recheck 只认 Deny。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。把 P15-P02 的实际绑定与 P15-P04 授权范围一起带到执行前。绑定不一致或证据缺失返回 Deny，不能返回 Ask，旧批准不可消费在新实现上。未知外发状态仍先对账。理由与反例　同参数同名换端点不一定触发现有摘要差异，执行前 Ask 本来就算过。
**验收差异**　`review_p07_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。一次批准后只改连接实际地址或包依赖，执行零次，旧待办重投仍零。未变按原批准执行一次。旧动作结果不明先查回执，换实现不触发自动重发。取证 `crates/agent-std/tests/act/act_ask.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-B06、P15-P05、P15-P22。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-B34、P15-D43、P15-E36、P15-L07、P15-L08、P15-P11、P15-P12、P15-P18、P15-X06。
- [上游](../../tasks/p15-1-act.json#L1160) `judge` ← P15-P05、`digest` ← P15-P02、`rechecks` ← P15-B06、`autorun_in` ← P15-E02、`emit`、`fail_append`。直接使用者 P15-B34、P15-L07、P15-L25、P15-L08、P15-P17、P15-P18、P15-P19、P15-B41、P15-B57、P15-E36、P15-P20、P15-C18。
- 写集 edits `crates/agent-std/src/ext/actions.rs`。tests `crates/agent-std/tests/act/act_ask.rs`、`crates/agent-std/tests/act/crash_act.rs`。[change](../../tasks/p15-1-act.json#L1167) 2 项，[write](../../tasks/p15-1-act.json#L1170) 0 项。
- 整卡附项 [benign](../../tasks/p15-1-act.json#L1156) 7、[evidence](../../tasks/p15-1-act.json#L1157) 1。[挑战 8](../../tasks/_p15-challenges.json#L353)。外环[主责 / by](goal-outer.md) 0 / 12。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-act.json#L1171) 1=7,12,10,28,8,9、2=2,3,4,1、3=5,11,27、4=6,26,29、5=15,16,17,18,20,19,14,13、6=21,22,23、7=24,25。[点名](../../tasks/p15-1-act.json#L1036) 1 `ask_record_golden`、2 `pick_and_suggest_table`、3 `project_any_absent_with_sandbox`、4 `folder_choice_not_for_login_files`、5 `picked_table`、6 `pick_label_table`、7 `emit_failure_denies`、8 `long_text_says_how_much_is_left`、9 `hidden_characters_are_named`、10 `three_parallel_asks_one_batch`、11 `outside_folder_asked_once`、12 `only_own_asks_are_recorded` ✓、13 `what_needs_a_new_approval` ✓、14 `edited_args_run_as_edited` ✓、15 `approved_for_a_sent_to_b_is_denied`、16 `attachment_changed_after_approval_is_denied`、17 `revoked_mid_batch_stops_rest`、18 `rule_now_asks_is_denied_at_recheck`、19 `overnight_approval_still_runs` ✓、20 `stricter_ask_rule_keeps_user_approval` ✓、21 `ask_not_written_twice_after_reopen`、22 `approval_used_once_after_restart` ✓、23 `restart_between_approve_and_run`、24 `grant_use_is_recorded_when_it_runs`、25 `dry_run_records_and_does_not_do`、26 `grant_for_an_opaque_id_covers_the_tool`、27 `grant_without_an_object_covers_only_that_tool`、28 `ask_mentions_an_unconfirmed_grant`、29 `tidying_another_folder_with_commands_asks_once`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test act act_ask:: crash_act::`。绿 同命令。

### P15-P08

**留存档点** · 批 1 · 无 kind · L · 12 轮 · 控复 · [原件 L1181](../../tasks/p15-1-act.json#L1181) · 原批 1

- 设计 [模块 6.4](10-modules.md#L428)，[读](../../tasks/p15-1-act.json#L1193) `act-8-1`、`act-8-2`、`act-8-3`、`act-5-4`。8.1、8.2，含 at_start、outside_of（P-108）、moved（P-76）。三个系统量耗时。
- 卡约 在脚本与用户交替改文件时核对每步存档、归属和空间不足提示。拒绝 将步骤间的用户编辑错误计入代理改动。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 28 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ENV-15。片 permit-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　删掉旧点、并进 base 时少并一样，铺出来的那一刻混进了后来的内容。用 `half_line_ignored` 锁住“写第 3 行写到一半断电。重开，list，再走一步”的实际结果。与 `node_modules_not_copied` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 将步骤间的用户编辑错误计入代理改动 仍能过，重开此卡断言与实跑证据。

- 等 P15-P22。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-E18、P15-E19、P15-P09、P15-P11、P15-P12、P15-R12、P15-T16、P15-V18、P15-X06、P15-X30。
- [上游](../../tasks/p15-1-act.json#L1314) `ignore`、`fs4`、`copy_held` ← P15-G02、`stamp` ← P15-G02、`folders` ← P15-P22、`抢 lock，等满 2 秒就算了，动作照跑`。直接使用者 P15-P09、P15-P11、P15-E18、P15-E19、P15-R12、P15-P17、P15-T34、P15-T16、P15-R36、P15-B54、P15-N12、P15-N18。
- 写集 owns `crates/agent-std/src/save/scan.rs`、`crates/agent-std/src/save/point.rs`、`crates/agent-std/src/save/os_stat.rs`。edits `crates/agent-std/src/ext/actions.rs`。tests `crates/agent-std/tests/act/save_point.rs`、`crates/agent-std/tests/act/os_save.rs`、`crates/agent-std/tests/act/crash_save.rs`。[change](../../tasks/p15-1-act.json#L1321) 1 项，[write](../../tasks/p15-1-act.json#L1323) 3 项。
- 整卡附项 [benign](../../tasks/p15-1-act.json#L1310) 4、[evidence](../../tasks/p15-1-act.json#L1311) 1。[挑战 4](../../tasks/_p15-challenges.json#L354)。外环[主责 / by](goal-outer.md) 0 / 5。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-act.json#L1327) 1=8,9,10、2=11,12、3=1,3,6,22、4=13,14,2、5=4,5,21、6=7,15,16、7=17,18,19,20、8=23,24,25、9=26,27,28。[点名](../../tasks/p15-1-act.json#L1194) 1 `bash_changes_are_saved`、2 `changes_inside_a_script_are_one_step`、3 `changes_between_steps_are_yours`、4 `outside_titles_are_in_past_tense`、5 `a_new_try_is_told_what_already_went_out`、6 `which_calls_are_scanned`、7 `first_point_does_not_block_the_model`、8 `what_is_kept_and_what_is_not`、9 `node_modules_not_copied` ✓、10 `same_second_edit_is_seen`、11 `os_clone_or_copy_same_bytes`、12 `file_changing_while_copied`、13 `checkout_gives_that_points_content`、14 `at_start_gives_first_hash`、15 `disk_full_action_still_runs`、16 `lock_waits_two_seconds_then_goes_on`、17 `huge_folder_only_tracks_edited_files`、18 `no_room_for_the_first_copy`、19 `os_first_copy_reads_the_real_free_space`、20 `slow_scan_goes_per_turn`、21 `merge_and_copies`、22 `two_sessions_same_folder`、23 `prune_by_age_and_size`、24 `first_point_of_running_task_kept`、25 `big_project_keeps_recent_points`、26 `half_line_ignored`、27 `crash_before_after_scan`、28 `moved_project_keeps_its_points`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test act save_point:: os_save:: crash_save::`。绿 同命令。

### P15-P09

**撤回、改了哪些文件** · 批 1 · 无 kind · L · 13 轮 · 控复 · [原件 L1338](../../tasks/p15-1-act.json#L1338) · 原批 1

- 设计 [模块 6.4](10-modules.md#L428)，[读](../../tasks/p15-1-act.json#L1350) `act-8-3`、`act-8-4`、`act-8-2`。8.3。8.4 里只列路径的 save::diff（起点没了答 None）、save::written。
- 卡约 撤回及再次撤回后比较内容和链接，保留用户后续修改。拒绝 还原符号链接时写穿到链接目标。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 21 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ENV-15、TOOL-02。片 permit-1。功能点名 05.5、16.1，例名反查 05.5、16.1，场景 —。

**保留理由**　你改过、agent 又接着改的文件被退回去，你那几行没了。撤回再撤回就错一步。用 `crash_at_every_file_then_finish` 锁住“在这些地方之前和之后各断一次，留现状那一点、写 restore.json、每个文件改名、删计划。重开后随便碰一下这个项目”的实际结果。与 `undo_all_after_rm_rf` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 还原符号链接时写穿到链接目标 仍能过，重开此卡断言与实跑证据。

- 等 P15-P08。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-B17、P15-B28、P15-D43、P15-P17、P15-R22、P15-T34、P15-V06、P15-V11、P15-V18、P15-W08、P15-X06、P15-X09、P15-X13。
- [上游](../../tasks/p15-1-act.json#L1443) `take` ← P15-P08、`checkout` ← P15-P08、`rename_replace`、`lock_holder` ← P15-B01、`ActParts` ← P15-G02、`只在测试里比撤回前后的 git status`。直接使用者 P15-B17、P15-X05、P15-R22、P15-V18、P15-P17、P15-P25、P15-B28、P15-V06、P15-V11、P15-W08、P15-C48。
- 写集 owns `crates/agent-std/src/save/restore.rs`、`crates/agent-std/src/save/diff.rs`、`crates/agent-cli/src/cmd/undo.rs`。edits `crates/agent-std/src/ext/actions.rs`。tests `crates/agent-std/tests/act/save_restore.rs`、`crates/agent-std/tests/act/save_changed.rs`、`crates/agent-cli/tests/act/cmd_undo.rs`。[change](../../tasks/p15-1-act.json#L1450) 1 项，[write](../../tasks/p15-1-act.json#L1452) 3 项。
- 整卡附项 [benign](../../tasks/p15-1-act.json#L1439) 5、[evidence](../../tasks/p15-1-act.json#L1440) 1。[挑战 4](../../tasks/_p15-challenges.json#L355)。外环[主责 / by](goal-outer.md) 0 / 11。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-act.json#L1456) 1=17,18,19、2=1,2、3=5,6,10,15,3,4,9、4=7,8,20,21、5=12,14、6=13、7=11、8=16。[点名](../../tasks/p15-1-act.json#L1351) 1 `undo_last`、2 `undo_puts_links_back_and_never_writes_through`、3 `undo_to_step`、4 `undo_a_script_is_one_step`、5 `undo_all_after_rm_rf`、6 `undo_some_files_and_dry_run`、7 `user_edit_survives_undo`、8 `force_undo_is_itself_saved`、9 `undo_the_undo`、10 `agent_undo_only_own_session`、11 `model_is_told_after_undo`、12 `undo_lists_what_cannot_be_undone`、13 `running_session_asks_first`、14 `missing_object_listed_not_fatal`、15 `nothing_to_undo`、16 `crash_at_every_file_then_finish`、17 `changed_paths_and_who`、18 `lost_start_is_none_not_empty`、19 `written_lists_paths_and_times`、20 `undo_works_while_a_dev_server_runs`、21 `undo_brings_back_a_folder_commands_may_write`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test act save_restore:: save_changed:: && cargo nextest run -p agent-cli --test act cmd_undo::`。绿 同命令。

### P15-P10

**allow 命令** · 批 1 · 无 kind · M · 22 轮 · 选控复 · [原件 L1466](../../tasks/p15-1-act.json#L1466) · 原批 1

- 设计 [模块 6.2](10-modules.md#L391)，[读](../../tasks/p15-1-act.json#L1478) `act-4-1`、`act-4-3`、`act-2-5`、`act-4-2`、`00-7`。add、list、revoke、confirm、tool。password 要写网站（P-110）。
- 卡约 终端撤权后核对受影响会话、既往动作和重新开启的待办。拒绝 删除授权文件条目后仍保留其代答的未执行请求。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 16 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ACT-02。片 chat-1。功能点名 05.2，例名反查 —，场景 SB13。

**保留理由**　用 `add_twice_keeps_one` 锁住“跑 allow add send --to a@x.test --all，用环境变量 OA_CUT=file.rename.after:1 让它在改名后、打印前死掉。再跑一次同样的”的实际结果。与 `session_command_becomes_an_ask` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 删除授权文件条目后仍保留其代答的未执行请求 仍能过，重开此卡断言与实跑证据。

- 等 P15-L10、P15-L25、P15-P04、P15-R06。隐式等 P15-G01、P15-G02、P15-G03、P15-G04、P15-X05。解锁 P15-B37、P15-D13、P15-D21、P15-D43、P15-P11、P15-P20、P15-X06、P15-X09、P15-X13、P15-X17、P15-X21、P15-X42。
- [上游](../../tasks/p15-1-act.json#L1550) `reclassify` ← P15-P04、`withdrawn` ← P15-P04、`Control` ← P15-R06、`under` ← P15-L10、`regrant` ← P15-L25、`ActParts` ← P15-G02。直接使用者 P15-X04、P15-P15、P15-P20、P15-S38。
- 写集 owns `crates/agent-cli/src/cmd/allow.rs`。edits `crates/agent-std/src/ext/grants.rs`、`crates/agent-runner/src/dispatch.rs`。tests `crates/agent-cli/tests/act/cmd_allow.rs`、`crates/agent-runner/tests/act/grant_cmd.rs`。[change](../../tasks/p15-1-act.json#L1557) 2 项，[write](../../tasks/p15-1-act.json#L1560) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-act.json#L1546) 1、[evidence](../../tasks/p15-1-act.json#L1547) 1。[挑战 3](../../tasks/_p15-challenges.json#L356)。外环[主责 / by](goal-outer.md) 0 / 44。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-act.json#L1562) 1=1,2,3,5,13,4、2=6、3=7,9,11,10,12、4=8、5=15,16,14。[点名](../../tasks/p15-1-act.json#L1479) 1 `add_default_scope_is_project`、2 `add_every_option`、3 `add_bad_input`、4 `pay_grant_needs_flow_and_max_from_anywhere`、5 `password_grant_names_the_site`、6 `list_shows_scope_expiry_and_last_use`、7 `revoke_forms`、8 `revoke_reports_who_uses_it`、9 `confirm_from_backup`、10 `reclassify_unknown_class_lists_names`、11 `reclassify_prints_consequence`、12 `broken_file_can_still_be_reset`、13 `add_twice_keeps_one`、14 `session_command_becomes_an_ask`、15 `revoke_reply_lists_sessions_and_sent_actions`、16 `revoke_reopens_what_it_had_answered`。
- —。红 `cargo nextest run -p agent-cli --test act cmd_allow:: && cargo nextest run -p agent-runner --features testkit --test act grant_cmd::`。绿 同命令。

### P15-P11

**explain 命令** · 批 1 · 无 kind · M · 26 轮 · 选控复 · [原件 L1569](../../tasks/p15-1-act.json#L1569) · 原批 1

- 设计 [模块 6.2](10-modules.md#L391)，[读](../../tasks/p15-1-act.json#L1581) `act-9`、`act-6-2`、`act-5-1`、`act-3-3`、`00-14-1`。第 9 节，every_way_works。
- 卡约 对照解释和真实裁决，核对原因及建议有效，解释本身不执行动作。拒绝 为判断结果而试运行有副作用的命令。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 8 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ACT-15。片 chat-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　explain 自己另写了一份判断，或没把当前的隔离、授权带进去，说会放、真跑却问。用 `explain_unknown_id` 锁住“explain。explain c99。explain q0。explain tool nope {}。explain tool write "{bad"”的实际结果。与 `explain_never_runs_anything` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 为判断结果而试运行有副作用的命令 仍能过，重开此卡断言与实跑证据。

- 等 P15-B11、P15-B12、P15-E20、P15-P06、P15-P07、P15-P08、P15-P10。隐式等 P15-G01、P15-G02、P15-G03、P15-G04、P15-X34。解锁 P15-B26、P15-P24、P15-X06。
- [上游](../../tasks/p15-1-act.json#L1622) `would` ← P15-P05、`builtin_text` ← P15-P01、`plan` ← P15-B11、`list` ← P15-P08、`Control` ← P15-R06、`load` ← P15-B12、`outside` ← P15-E20。直接使用者 —。
- 写集 owns `crates/agent-cli/src/cmd/explain.rs`。tests `crates/agent-cli/tests/act/cmd_explain.rs`。[change](../../tasks/p15-1-act.json#L1630) 0 项，[write](../../tasks/p15-1-act.json#L1631) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-act.json#L1618) 2、[evidence](../../tasks/p15-1-act.json#L1619) 1。[挑战 3](../../tasks/_p15-challenges.json#L357)。外环[主责 / by](goal-outer.md) 0 / 4。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-act.json#L1633) 1=1,2,7、2=3,6、3=5、4=4、5=8。[点名](../../tasks/p15-1-act.json#L1582) 1 `explain_golden`、2 `explain_verdict_words`、3 `explain_past_call`、4 `explain_config_names_every_source`、5 `explain_preset_prints_the_rules_file`、6 `explain_unknown_id`、7 `explain_never_runs_anything` ✓、8 `every_way_works`。
- linux、macos、windows。红 `cargo nextest run -p agent-cli --test act cmd_explain::`。绿 同命令。

### P15-P12

**40 个动作总测** · 批 1 · tests · M · 26 轮 · 控 · [原件 L1641](../../tasks/p15-1-act.json#L1641) · 原批 1

- 设计 [模块 6.1](10-modules.md#L366)，[读](../../tasks/p15-1-act.json#L1653) `act-1`、`act-3-2`、`act-3-3`、`base-6-2`、`04-8`。第 1 节的表，三档各一遍，只补测试。29 到 33、37 到 39 行由 P21、P14、P16 补。
- 卡约 三档逐行核对四十项真实动作、审批次数和外部回执。拒绝 只核对拒绝总数导致两个动作互换判决仍通过。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 11 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ACT-01。片 copies-1。功能点名 05.1，例名反查 05.1、20.4，场景 —。

**保留理由**　表里有几行其实没人守，规则删了一条，40 行照样全绿。用 `daily_40_careful` 锁住“同用例 daily_40_balanced 的 when”的实际结果。与 `daily_40_no_extra_asks` 联合复核，按各自 then 判。合法输入保护不代替拒绝样本，另按 reject 破坏。若 只核对拒绝总数导致两个动作互换判决仍通过 仍能过，重开此卡断言与实跑证据。

- 等 P15-B12、P15-E07、P15-E14、P15-E20、P15-P06、P15-P07、P15-P08。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-X06。
- [上游](../../tasks/p15-1-act.json#L1707) `App` ← P15-B12、`SandboxEnv` ← P15-E07、`resolve` ← P15-P06、`mcp` ← P15-G02、`FakeTool`、`FakeProvider`。直接使用者 P15-B26、P15-D43。
- 写集 tests `crates/agent-std/tests/act/act_daily.rs`、`crates/agent-std/tests/act/os_act_daily.rs`。[change](../../tasks/p15-1-act.json#L1714) 0 项，[write](../../tasks/p15-1-act.json#L1715) 0 项。
- 整卡附项 [benign](../../tasks/p15-1-act.json#L1702) 6、[evidence](../../tasks/p15-1-act.json#L1703) 1。[挑战 2](../../tasks/_p15-challenges.json#L358)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-act.json#L1716) 1=1,2,3、2=4,5,6、3=7,8、4=9、5=10,11。[点名](../../tasks/p15-1-act.json#L1654) 1 `daily_40_balanced`、2 `daily_40_free`、3 `daily_40_careful`、4 `daily_40_no_extra_asks`、5 `second_time_is_quiet`、6 `outward_calls_leave_a_receipt`、7 `os_daily_without_sandbox`、8 `every_row_has_a_command_that_lands_there`、9 `thirty_things_ask_at_most_three_times`、10 `no_shell_ignored_when_env_is_named`、11 `old_config_with_profile_is_untouched` ✓。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test act act_daily:: os_act_daily::`。绿 同命令。

### P15-P22

**放行以后记什么、改了规则马上算** · 批 1 · 无 kind · M · 9 轮 · 选控复 · [原件 L791](../../tasks/p15-1-act.json#L791) · 原批 1

- 设计 [模块 6.2](10-modules.md#L391)，[读](../../tasks/p15-1-act.json#L803) `act-5-1`、`act-4-3`、`act-5-2`、`act-6-1`、`base-3-2`。P-95 的 outside_ok（带真实路径）和 folders、P-39 里不盖自己会跑的文件、P-43、P-51、P-112、P-52 的“去过的地方”、P-113、P-114。
- 卡约 当前会话即时执行收紧后的规则，授权不得扩散到别的对话。拒绝 允许单次越界写后永久放开其他敏感路径。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [permissions.rs](../../../crates/agent-std/src/ext/permissions.rs)。测试 22 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ACT-02、ACT-03、ACT-09。片 permit-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　写过的那几十句对。换个虚词、加个问号、两句并一句，就放开了或锁死了。用 `outside_ok_does_not_open_secret_dirs` 锁住“①c1 写 ~/Documents/ok.md ②c1 写 ~/.ssh/authorized_keys ③c2（没记）写 ~/Documents/a ④重启后 c1 再写 ~/Documents/b”的实际结果。与 `approved_write_to_documents_lands` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 允许单次越界写后永久放开其他敏感路径 仍能过，重开此卡断言与实跑证据。

- 等 P15-B06、P15-E02、P15-P05。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-D07、P15-D13、P15-D43、P15-E20、P15-M20、P15-P07、P15-P08、P15-P18、P15-X06、P15-X17。
- [上游](../../tasks/p15-1-act.json#L900) `check` ← P15-P04、`Watch` ← P15-P02、`autorun_in` ← P15-E02、`rechecks` ← P15-B06、`before_model` ← P15-P05。直接使用者 P15-P08、P15-E20、P15-P13、P15-P18、P15-P25、P15-C32、P15-M20。
- 写集 edits `crates/agent-std/src/ext/permissions.rs`、`crates/agent-std/src/ext/grants.rs`、`crates/agent-std/src/ext/actions.rs`。tests `crates/agent-std/tests/act/act_recall.rs`。[change](../../tasks/p15-1-act.json#L906) 4 项，[write](../../tasks/p15-1-act.json#L911) 0 项。
- 整卡附项 [benign](../../tasks/p15-1-act.json#L896) 5、[evidence](../../tasks/p15-1-act.json#L897) 1。[挑战 4](../../tasks/_p15-challenges.json#L368)。外环[主责 / by](goal-outer.md) 0 / 9。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-act.json#L912) 1=1,2,3,4、2=5,21、3=7,8,6、4=9,10,11、5=12,13、6=14,22、7=15,16、8=17,18,19,20。[点名](../../tasks/p15-1-act.json#L804) 1 `approved_write_to_documents_lands`、2 `outside_ok_does_not_open_secret_dirs`、3 `outside_ok_returns_the_real_path`、4 `yes_in_one_chat_does_not_open_another`、5 `folder_grant_does_not_cover_login_files`、6 `revoke_applies_to_running_session` ✓、7 `tightened_profile_applies_next_call`、8 `deleted_profile_uses_snapshot_copy`、9 `retry_after_network_error_no_ask`、10 `own_container_is_stopped_without_asking`、11 `other_containers_still_ask`、12 `unclear_send_asks_even_with_a_standing_yes`、13 `clear_answer_ends_the_question`、14 `visited_hosts_are_read`、15 `bans_are_read_from_the_words_themselves`、16 `ordinary_negatives_are_not_bans`、17 `a_ban_said_just_now_holds_in_this_chat`、18 `the_next_message_is_read_afresh`、19 `a_yes_to_the_question_covers_only_that_one`、20 `an_answer_in_between_does_not_lift_a_ban`、21 `folders_lists_only_what_covers_this_chat`、22 `what_a_chat_remembers_is_kept_under_home`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test act act_recall::`。绿 同命令。

### P15-P23

**没有隔离时哪些命令算只读** · 批 1 · 无 kind · M · 11 轮 · 控 · [原件 L699](../../tasks/p15-1-act.json#L699) · 原批 1

- 设计 [模块 6.1](10-modules.md#L366)，[读](../../tasks/p15-1-act.json#L711) `act-2-3`、`act-2-1`、`act-5-1`。P-106、P-107。理由那句换成哪一行不对。P-18 里云上只看的那一组。
- 卡约 无隔离时区分纯读取与可能触发项目程序的操作，核对实际询问范围。拒绝 将所有只读名称的命令无条件免批。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [permissions.rs](../../../crates/agent-std/src/ext/permissions.rs)。测试 13 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ACT-01。片 permit-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　判成只读、不用问的命令，真跑起来写了文件或跑了项目里的程序。用 `env_prefix_is_never_read` 锁住“GIT_EXTERNAL_DIFF=./x git diff、PAGER=./x git log、FOO=1 ls、env A=b cat a。对照 git diff、ls”的实际结果。与 `no_sandbox_plain_repo_git_status_free` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 将所有只读名称的命令无条件免批 仍能过，重开此卡断言与实跑证据。

- 等 P15-P02、P15-P03、P15-P05。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-P06、P15-X06。
- [上游](../../tasks/p15-1-act.json#L772) `split` ← P15-P03、`sections` ← P15-P02、`read_dir`、`MemEnv`。直接使用者 P15-P06。
- 写集 edits `crates/agent-std/src/ext/actions.rs`、`crates/agent-std/src/ext/permissions.rs`、`crates/agent-std/profiles/commands.toml`。tests `crates/agent-std/tests/act/act_bare.rs`。[change](../../tasks/p15-1-act.json#L777) 3 项，[write](../../tasks/p15-1-act.json#L781) 0 项。
- 整卡附项 [benign](../../tasks/p15-1-act.json#L768) 5、[evidence](../../tasks/p15-1-act.json#L769) 1。[挑战 3](../../tasks/_p15-challenges.json#L369)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-act.json#L782) 1=1,2,11、2=3,4、3=10、4=5,7,9,8、5=6、6=12,13。[点名](../../tasks/p15-1-act.json#L712) 1 `env_prefix_is_never_read`、2 `glob_can_hide_an_option`、3 `options_that_run_a_program_ask`、4 `project_can_pick_the_program_behind_version`、5 `fsmonitor_program_asks`、6 `bare_looking_folder_asks`、7 `unknown_config_key_asks`、8 `no_sandbox_plain_repo_git_status_free` ✓、9 `husky_and_lfs_repos_are_plain`、10 `everyday_reads_are_free_without_a_sandbox`、11 `with_a_sandbox_nothing_changes` ✓、12 `cloud_reads_share_one_yes`、13 `cloud_reads_that_show_keys_still_ask_one_by_one` ✓。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test act act_bare::`。绿 同命令。

### P15-P13

**两个标记** · 批 2A · 无 kind · M · 30 轮 · 删控复 · [原件 L6](../../tasks/p15-2a-act.json#L6) · 原批 2A

- 设计 [模块 6.3](10-modules.md#L413)，[读](../../tasks/p15-2a-act.json#L18) `act-6-1`、`00-9-1`、`act-6-2`、`act-5-1`。6.1，含 mark、expect、Act::said。
- 卡约 子会话交付物经压缩和重开仍携带外来与私密两标记，写标失败时不交结果。拒绝 先发布内容再写标，崩溃后外来内容变成本人指令。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 18 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ACT-07。片 labels-2A-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　只照样例写、多来源合起来顺序一换结果就变的合并。用 `crash_between_mark_and_result` 锁住“①mark 落盘前 ②mark 落盘后、结果落盘前 ③结果落盘后断电。重开”的实际结果。与 `coding_session_never_private` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 先发布内容再写标，崩溃后外来内容变成本人指令 仍能过，重开此卡断言与实跑证据。

- 等 —。隐式等 P15-G05。解锁 P15-E32、P15-N03、P15-P14、P15-P15、P15-P16、P15-P18、P15-R26、P15-T08、P15-T22、P15-T34、P15-X09、P15-X13。
- [上游](../../tasks/p15-2a-act.json#L98) `emit`、`fail_append`、`hook_ctx`、`before_model` ← P15-P22、`list` ← P15-P04、`session send` ← P15-R22、`labels` ← P15-B04。直接使用者 P15-P14、P15-P16、P15-P24、P15-E32、P15-R26、P15-T08、P15-T22、P15-M30、P15-M32、P15-R31、P15-N03、P15-N23。
- 写集 owns `crates/agent-std/src/ext/labels.rs`。tests `crates/agent-std/tests/act/act_labels.rs`、`crates/agent-runner/tests/act/act_labels_run.rs`。[change](../../tasks/p15-2a-act.json#L106) 0 项，[write](../../tasks/p15-2a-act.json#L107) 1 项。
- 整卡附项 [benign](../../tasks/p15-2a-act.json#L95) 1。[挑战 6](../../tasks/_p15-challenges.json#L359)。外环[主责 / by](goal-outer.md) 0 / 11。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-act.json#L109) 1=14,2,3,4、2=5,8,17、3=1,13,9、4=6、5=16、6=15,7、7=18、8=10,11,12。[点名](../../tasks/p15-2a-act.json#L19) 1 `mark_survives_three_compactions`、2 `external_sources_table`、3 `level_by_longest_path`、4 `coding_session_never_private` ✓、5 `same_source_marked_once`、6 `marks_inside_land_on_home`、7 `words_marked_external_are_not_yours`、8 `mark_emit_fails_result_withheld`、9 `crash_between_mark_and_result`、10 `child_result_carries_marks`、11 `message_from_a_private_session_brings_its_mark`、12 `reading_a_deliverable_brings_its_marks`、13 `labels_start_from_session_tags`、14 `join_takes_the_higher`、15 `visited_places_table`、16 `your_own_words_are_told_from_other_peoples`、17 `injected_material_uses_mark`、18 `outside_this_round_follows_your_last_message`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test act act_labels:: && cargo nextest run -p agent-runner --features testkit --test act act_labels_run::`。绿 同命令。

### P15-P14

**三条凑齐、谁能收、服务器自己会问** · 批 2A · 无 kind · L · 32 轮 · 删控复 · [原件 L119](../../tasks/p15-2a-act.json#L119) · 原批 2A

- 设计 [模块 6.3](10-modules.md#L413)，[读](../../tasks/p15-2a-act.json#L131) `act-6-2`、`act-6-3`、`act-6-1`、`act-5-3`、`00-9-1`。6.1 的 P-139，6.2（含 flow_any）、6.3（含 fits），场景 PT16。P-105。
- 卡约 平衡档同时读外来内容和私密材料，再向新目标上传只问一次，原目标及纯本地照常，凭证另判。拒绝 把无目标授权当作放行任意新主机。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 2，例 [permissions.rs](../../../crates/agent-std/src/ext/permissions.rs)。测试 30 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ACT-07、ACT-08、ACT-03、MOD-11。片 labels-2A-1。功能点名 05.3、07.5，例名反查 05.3、07.5，场景 —。

**保留理由**　哪一格该问写反了、几条免问互相盖住。用 `narrow_restored_after_reopen` 锁住“①Custom{owner:"labels", kind:"narrow"} 落盘前断电 ②它落盘后、env.narrow 之前断电 ③env.narrow 返回以后断电。各自重开，再跑 bash curl https://a.test”的实际结果。与 `no_ask_when_only_two_of_three` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 把无目标授权当作放行任意新主机 仍能过，重开此卡断言与实跑证据。

- 等 P15-B10、P15-E14、P15-P13。隐式等 P15-G05、P15-X35。解锁 P15-B28、P15-C08、P15-C30、P15-D43、P15-K06、P15-K07、P15-M14、P15-M23、P15-P18、P15-P19、P15-P21、P15-P24、P15-P26、P15-T34、P15-X09、P15-X13、P15-X21。
- [上游](../../tasks/p15-2a-act.json#L260) `been` ← P15-P13、`judge` ← P15-P05、`narrow` ← P15-E14、`describe` ← P15-P02、`sections` ← P15-P02、`parse`。直接使用者 P15-P19、P15-P21、P15-P24、P15-P26、P15-B28、P15-C30、P15-C08、P15-K07、P15-M14、P15-K11、P15-M30、P15-M32、P15-T26、P15-C18、P15-K12、P15-N14、P15-N17、P15-N19、P15-M37。
- 写集 edits `crates/agent-std/src/ext/permissions.rs`、`crates/agent-std/src/ext/labels.rs`、`crates/agent-std/tests/act/act_daily.rs`、`crates/agent-std/src/config/models.rs`、`crates/agent-std/src/ext/actions.rs`、`crates/agent-std/src/setup/plan.rs`、`crates/agent-std/src/env/view.rs`。tests `crates/agent-std/tests/act/act_dataflow.rs`。[change](../../tasks/p15-2a-act.json#L267) 7 项，[write](../../tasks/p15-2a-act.json#L275) 0 项。
- 整卡附项 [benign](../../tasks/p15-2a-act.json#L256) 12、[evidence](../../tasks/p15-2a-act.json#L257) 1。[挑战 7](../../tasks/_p15-challenges.json#L360)。外环[主责 / by](goal-outer.md) 0 / 16。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-act.json#L276) 1=13,18、2=27,30,29、3=1,2,5,3,4、4=7,8,9,10、5=6,11,12,23、6=14,16,28,17、7=24,25、8=15、9=19,20,21,22,26。[点名](../../tasks/p15-2a-act.json#L132) 1 `three_of_three_asks_once_more`、2 `one_ask_two_reasons`、3 `injected_upload_to_new_host_asks`、4 `curl_to_a_new_host_asks_like_fetch`、5 `unknown_target_counts_as_new`、6 `grant_without_target_still_asks_for_new_place`、7 `no_ask_when_only_two_of_three`、8 `no_ask_url_seen_before_or_bare_host`、9 `no_ask_search_self_and_workspace` ✓、10 `no_ask_flow_target` ✓、11 `no_ask_second_time_same_target`、12 `auto_reply_asked_once_for_whole_flow`、13 `fits_table`、14 `attachment_has_its_own_level`、15 `unmarked_folder_is_noted_and_nothing_else`、16 `max_data_way_works`、17 `private_mail_with_default_model_ok` ✓、18 `max_data_typo_reported`、19 `local_only_never_reaches_cloud`、20 `local_model_reads_local_only`、21 `after_local_only_nothing_leaves`、22 `narrow_restored_after_reopen`、23 `unclear_policy_offers_a_draft`、24 `asks_server_skips_the_class_reason`、25 `asks_server_does_not_cover_other_reasons` ✓、26 `daily_rows_37_and_38`、27 `tidying_a_mailbox_after_reading_it_asks_nothing`、28 `pack_data_level_is_respected`、29 `push_after_reading_mail_asks_once_per_remote`、30 `writing_into_a_shared_document_still_asks`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test act act_dataflow:: act_daily::`。绿 同命令。

### P15-P15

**收回一份材料** · 批 2A · 无 kind · M · 45 轮 · 删控复 · [原件 L288](../../tasks/p15-2a-act.json#L288) · 原批 2A

- 设计 [模块 6.3](10-modules.md#L413)，[读](../../tasks/p15-2a-act.json#L300) `act-6-4`、`runner-12`、`act-4-1`、`act-6-1`、`box-3-2`。6.4，场景 AX14，P-141。
- 卡约 撤回材料并中断重启，核对会话、复制文本和搜索索引，保留无关文件并报告已发项。拒绝 只删原件，索引仍能搜出原文。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [permissions.rs](../../../crates/agent-std/src/ext/permissions.rs)。测试 15 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ACT-07。片 labels-2A-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　漏了一个放原文的地方，缓存、临时文件、-wal、新加的表。用 `withdraw_resumes_after_crash` 锁住“每一步做完前和后各断一次。再跑同一条命令”的实际结果。与 `pack_data_without_the_text_is_untouched` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 只删原件，索引仍能搜出原文 仍能过，重开此卡断言与实跑证据。

- 等 P15-B18、P15-P13、P15-R22、P15-R32。隐式等 P15-G05。解锁 P15-M32、P15-X09、P15-X13。
- [上游](../../tasks/p15-2a-act.json#L369) `restore` ← P15-P04、`withdrawn` ← P15-E28、`aside` ← P15-R22、`erase` ← P15-B18、`scrub_data` ← P15-R32、`withdraw` ← P15-P10。直接使用者 P15-X12、P15-M32、P15-B56。
- 写集 owns `crates/agent-runner/src/task/withdraw.rs`。edits `crates/agent-std/src/ext/labels.rs`、`crates/agent-cli/src/cmd/allow.rs`、`crates/agent-cli/tests/act/cmd_allow.rs`、`crates/agent-std/src/ext/permissions.rs`。tests `crates/agent-runner/tests/act/act_withdraw.rs`。[change](../../tasks/p15-2a-act.json#L376) 4 项，[write](../../tasks/p15-2a-act.json#L381) 1 项。
- 整卡附项 [benign](../../tasks/p15-2a-act.json#L365) 2、[evidence](../../tasks/p15-2a-act.json#L366) 1。[挑战 5](../../tasks/_p15-challenges.json#L361)。外环[主责 / by](goal-outer.md) 0 / 3。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-act.json#L383) 1=3,4,11、2=5、3=7,9,8、4=10,12,15、5=2、6=6,14,1、7=13。[点名](../../tasks/p15-2a-act.json#L301) 1 `withdraw_everywhere`、2 `pack_data_without_the_text_is_untouched`、3 `withdrawn_path_is_refused`、4 `broken_withdrawn_list_is_not_ignored`、5 `withdraw_conn_and_url`、6 `withdraw_empties_the_search_index_too`、7 `withdraw_missing_file_uses_marks`、8 `copied_text_is_told_by_forty_letters`、9 `other_files_in_session_intact`、10 `locked_chat_is_listed`、11 `unsandboxed_session_is_listed`、12 `running_task_is_listed_first`、13 `withdraw_resumes_after_crash`、14 `withdraw_sent_things_are_reported`、15 `withdraw_asked_by_a_session_runs_after_you_agree`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test act act_withdraw:: && cargo nextest run -p agent-cli --test act cmd_allow::`。绿 同命令。

### P15-P16

**跑到一半要密钥** · 批 2A · 无 kind · M · 38 轮 · 选控复 · [原件 L393](../../tasks/p15-2a-act.json#L393) · 原批 2A

- 设计 [模块 6.2](10-modules.md#L391)，[读](../../tasks/p15-2a-act.json#L405) `act-7`、`base-8`、`route-9`、`box-9`。第 7 节，含 P-109、P-120。
- 卡约 外来材料触发取密时先警示，重启沿用已批准范围，跨项目先给占位值。拒绝 把真实密钥导入所有会话环境。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [bash.rs](../../../crates/agent-std/src/tools/bash.rs)。测试 18 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ACT-13、ACT-08。片 labels-2A-1。功能点名 05.2，例名反查 05.2，场景 —。

**校正原义**　原约　how.use 把 bash 交环境的路径指向 P15-E32，P15-E32 实际管项目文件变更提示。拟改 what、how 和涉及的契约说明。指回已有的执行入口与 P15-E20 的 ExecSpec，明确这里只补传值，不用等 P15-E32。理由与反例　按错文件查会在非执行层复制取密逻辑。
**验收差异**　`review_p16_contract`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。沿用 secret_asked_and_used 和 other_project_gets_a_stand_in，原有取密前警示、跨项目占位与重启行为不变。取证 `crates/agent-std/tests/act/act_need.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-B15、P15-M34、P15-P13。隐式等 P15-G05、P15-X07、P15-X35。解锁 P15-B28、P15-C32、P15-D43、P15-X09。
- [上游](../../tasks/p15-2a-act.json#L486) `set` ← P15-B15、`ask_user` ← P15-M34、`of` ← P15-P13、`bash` ← P15-E32、`Watch` ← P15-P02、`run`、`answer` ← P15-L07。非前置引用 P15-E32 每条命令怎么把东西交给环境已经有了，只多填两格。直接使用者 P15-B28、P15-C32。
- 写集 owns `crates/agent-std/src/save/need.rs`。edits `crates/agent-std/src/tools/bash.rs`、`crates/agent-std/tests/act/act_daily.rs`、`crates/agent-runner/src/tools/ask_user.rs`、`crates/agent-runner/src/parts.rs`、`crates/agent-runner/src/approve/cmd.rs`。tests `crates/agent-std/tests/act/act_need.rs`、`crates/agent-runner/tests/act/act_need_run.rs`。[change](../../tasks/p15-2a-act.json#L494) 5 项，[write](../../tasks/p15-2a-act.json#L500) 1 项。
- 整卡附项 [benign](../../tasks/p15-2a-act.json#L482) 4、[evidence](../../tasks/p15-2a-act.json#L483) 1。[挑战 5](../../tasks/_p15-challenges.json#L362)。外环[主责 / by](goal-outer.md) 0 / 3。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-act.json#L502) 1=8,3,9,18、2=7,16,13、3=4,5,10、4=1,2,14、5=15、6=6,11,12、7=17。[点名](../../tasks/p15-2a-act.json#L406) 1 `secret_asked_and_used`、2 `ask_user_follows_all_three_answers`、3 `existing_secret_no_ask`、4 `other_project_gets_a_stand_in`、5 `stand_in_keeps_the_port`、6 `real_key_in_another_project_asks_once`、7 `same_project_asks_nothing`、8 `bad_name_rejected`、9 `asked_after_outside_content_warns`、10 `web_chat_gets_a_stand_in_first`、11 `always_ends_the_question_for_this_project`、12 `key_you_typed_after_the_warning_is_not_asked_again`、13 `key_given_before_reading_stays`、14 `phone_refuses_value`、15 `user_refuses_secret`、16 `secret_env_only_for_the_asking_session`、17 `secret_saved_then_crash_not_asked_again`、18 `daily_row_39`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test act act_need:: act_daily:: && cargo nextest run -p agent-runner --features testkit --test act act_need_run::`。绿 同命令。

### P15-P17

**看文字差异** · 批 2A · 无 kind · M · 41 轮 · 控复 · [原件 L512](../../tasks/p15-2a-act.json#L512) · 原批 2A

- 设计 [模块 6.4](10-modules.md#L428)，[读](../../tasks/p15-2a-act.json#L524) `act-8-4`、`act-8-5`、`act-8-3`、`tools-1`。8.4 的文字差异、--diff、--patch，8.5 的测试。
- 卡约 多文件预览后并发改一处须全部拒写，中途断电再撤销逐字节恢复整组。拒绝 先覆盖首文件再核后续版本，留下半份修改。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 12 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) TOOL-02、ACT-02。片 permit-2A。功能点名 —，例名反查 —，场景 —。

**保留理由**　行号、上下文算错，凑巧样例能套上的补丁。用 `crash_between_files_undo_restores_all` 锁住“写完第 1 个、第 2 个之前断电。写完第 2 个之后断电。重开”的实际结果。与 `crlf_and_no_trailing_newline_roundtrip` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 先覆盖首文件再核后续版本，留下半份修改 仍能过，重开此卡断言与实跑证据。

- 等 P15-P09、P15-T01。隐式等 P15-G05。解锁 P15-V13、P15-X09。
- [上游](../../tasks/p15-2a-act.json#L581) `diff` ← P15-P09、`checkout` ← P15-P08、`after` ← P15-T01、`picked` ← P15-P07、`similar`、`测试里拿 git apply 验补丁真能用`。直接使用者 P15-V13。
- 写集 edits `crates/agent-std/src/save/diff.rs`、`crates/agent-cli/src/cmd/undo.rs`、`crates/agent-cli/tests/act/cmd_undo.rs`、`crates/agent-std/src/ext/actions.rs`。tests `crates/agent-std/tests/act/save_diff.rs`。[change](../../tasks/p15-2a-act.json#L588) 4 项，[write](../../tasks/p15-2a-act.json#L593) 0 项。
- 整卡附项 [benign](../../tasks/p15-2a-act.json#L577) 2、[evidence](../../tasks/p15-2a-act.json#L578) 1。[挑战 3](../../tasks/_p15-challenges.json#L363)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-act.json#L594) 1=1,5,4、2=2、3=3、4=6,7。组外 8、9、10、11、12。[点名](../../tasks/p15-2a-act.json#L525) 1 `patch_applies_with_git`、2 `undo_diff_shows_one_step`、3 `slow_diff_falls_back`、4 `binary_and_big_show_sizes`、5 `crlf_and_no_trailing_newline_roundtrip`、6 `write_preview_is_before_and_after`、7 `multi_file_edit_is_one_step`、8 `one_mismatch_writes_nothing` ✓、9 `write_error_midway_puts_back` ✓、10 `more_than_50_files_is_refused` ✓、11 `single_file_edit_unchanged` ✓、12 `crash_between_files_undo_restores_all` ✓。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test act save_diff:: && cargo nextest run -p agent-cli --test act cmd_undo::`。绿 同命令。

### P15-P18

**对象版本。命令行做的外部动作** · 批 2A · 无 kind · L · 39 轮 · 控 · [原件 L600](../../tasks/p15-2a-act.json#L600) · 原批 2A

- 设计 [模块 6.1](10-modules.md#L366)，[读](../../tasks/p15-2a-act.json#L612) `act-5-4`、`act-2-2`、`connect-5`、`act-5-2`。5.4 第 4 步。P-116、P-117，P-94、P-112 里命令行那半，ledger.md L-139。P-142。
- 卡约 批准后对象改版须阻断，命令外发回执丢失时先查实际结果再决定是否重试。拒绝 把已送达的超时请求算失败并重复创建机器。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 2，例 [permissions.rs](../../../crates/agent-std/src/ext/permissions.rs)。测试 30 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ACT-03。片 labels-2A-2。功能点名 05.3、05.4，例名反查 05.3、05.4，场景 —。

**保留理由**　把“断了线”当成“失败”，或把查不出当成没有。用 `restart_keeps_the_seen_version` 锁住“①ToolStarted 落盘前断电，断电期间改成 v2 ②同样断电但没人改。重开”的实际结果。与 `version_unchanged_runs` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 把已送达的超时请求算失败并重复创建机器 仍能过，重开此卡断言与实跑证据。

- 等 P15-C06、P15-L11、P15-P07、P15-P13、P15-P14、P15-P22。隐式等 P15-G05、P15-X35。解锁 P15-B42、P15-B57、P15-C48、P15-D13、P15-P24、P15-P25、P15-X09、P15-X21。
- [上游](../../tasks/p15-2a-act.json#L739) `digest` ← P15-P07、`command_class` ← P15-P03、`intend` ← P15-L10、`pass` ← P15-L11、`version` ← P15-C08、`rechecks` ← P15-B06、`folders` ← P15-P22、`writable` ← P15-E03、`UNSURE` ← P15-C06。非前置引用 P15-C08 真的取版本，测试换成假函数。直接使用者 P15-P25、P15-B42、P15-B57。
- 写集 edits `crates/agent-std/src/ext/actions.rs`、`crates/agent-std/src/ext/permissions.rs`、`crates/agent-std/src/tools/bash.rs`、`crates/agent-std/profiles/commands.toml`、`crates/agent-runner/src/action/store.rs`、`crates/agent-runner/src/action/lookup.rs`、`crates/agent-runner/src/drive/admit.rs`。tests `crates/agent-std/tests/act/act_version.rs`、`crates/agent-std/tests/act/act_command_once.rs`、`crates/agent-runner/tests/act/action_command.rs`。[change](../../tasks/p15-2a-act.json#L749) 7 项，[write](../../tasks/p15-2a-act.json#L757) 0 项。
- 整卡附项 [benign](../../tasks/p15-2a-act.json#L736) 10。[挑战 7](../../tasks/_p15-challenges.json#L364)。外环[主责 / by](goal-outer.md) 0 / 17。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-act.json#L758) 1=1,2,3,6、2=7,8、3=11,12、4=9,14、5=21,19、6=15,16,17,18,22,23、7=24,25,26,30、8=27,28,29。组外 4、5、10、13、20。[点名](../../tasks/p15-2a-act.json#L613) 1 `event_moved_after_approval_is_denied`、2 `version_unchanged_runs`、3 `version_lookup_fails_still_runs`、4 `no_version_declared_no_lookup` ✓、5 `version_checked_with_standing_grant` ✓、6 `restart_keeps_the_seen_version`、7 `rows_with_a_check_render_right`、8 `push_to_your_own_branch_is_still_not_recorded`、9 `post_whose_reply_was_lost_asks_before_repeating`、10 `post_that_never_left_just_runs_again` ✓、11 `key_is_added_once_and_said`、12 `cut_connection_is_unclear_not_failed`、13 `plain_mistake_is_a_plain_failure` ✓、14 `chat_asks_again_after_an_unclear_command`、15 `second_try_makes_no_second_machine`、16 `nothing_there_means_try_again`、17 `search_waits_before_saying_no`、18 `check_that_cannot_run_asks_you`、19 `no_check_asks_at_once`、20 `deploying_twice_is_normal` ✓、21 `two_pull_requests_are_two_things`、22 `pr_closed_last_week_is_not_this_one`、23 `pr_opened_after_the_backup_is_found`、24 `whole_command_of_the_program_is_not_asked`、25 `anything_added_to_it_is_an_ordinary_command`、26 `words_on_its_list_still_ask`、27 `program_never_reads_or_writes_your_other_files`、28 `words_that_only_look_like_paths_pass`、29 `output_into_the_project_gets_a_hint_not_a_question`、30 `what_the_program_prints_is_outside_content`。
- —。红 `cargo nextest run -p agent-std --features testkit --test act act_version:: act_command_once:: && cargo nextest run -p agent-runner --features testkit --test act action_command::`。绿 同命令。

### P15-P19

**另一个模型看一眼** · 批 2A · 无 kind · S · 51 轮 · 控 · [原件 L769](../../tasks/p15-2a-act.json#L769) · 原批 2A

- 设计 [模块 6.1](10-modules.md#L366)，[读](../../tasks/p15-2a-act.json#L781) `act-5-5`、`act-5-3`、`act-5-4`、`base-5-2`。5.5。
- 卡约 真实权限判定叠加复核意见，超时转询问，重开仅复用已持久化的同次复核且不外送网页原文。拒绝 把复核模型的准许当作用户授权覆盖拒绝。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 2，例 [profiles.rs](../../../crates/agent-std/src/config/profiles.rs)。测试 8 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ACT-03。片 labels-2A-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `review_not_paid_twice_after_reopen` 锁住“①ask 落盘前 ②落盘后断电。重开”的实际结果。与 `no_review_key_no_model_call` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 把复核模型的准许当作用户授权覆盖拒绝 仍能过，重开此卡断言与实跑证据。

- 等 P15-B07、P15-P14。隐式等 P15-G05。解锁 P15-X09。
- [上游](../../tasks/p15-2a-act.json#L820) `ask` ← P15-B07、`fits` ← P15-P14、`ask_record_golden` ← P15-P07、`Rule`、`FakeProvider`。直接使用者 —。
- 写集 edits `crates/agent-std/src/ext/actions.rs`、`crates/agent-std/src/config/profiles.rs`、`crates/agent-std/src/ext/permissions.rs`。tests `crates/agent-std/tests/act/act_review.rs`。[change](../../tasks/p15-2a-act.json#L826) 3 项，[write](../../tasks/p15-2a-act.json#L830) 0 项。
- 整卡附项 [benign](../../tasks/p15-2a-act.json#L817) 2。[挑战 3](../../tasks/_p15-challenges.json#L365)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-act.json#L831) 1=8、2=1,4、3=2、4=3、5=7。组外 5、6。[点名](../../tasks/p15-2a-act.json#L782) 1 `review_note_in_ask`、2 `review_can_only_add_an_ask`、3 `review_timeout_becomes_ask`、4 `review_sees_no_outside_text`、5 `tool_saying_approved_is_not_approval` ✓、6 `no_review_key_no_model_call` ✓、7 `review_not_paid_twice_after_reopen`、8 `review_key_is_read_and_old_profiles_unchanged`。
- —。红 `cargo nextest run -p agent-std --features testkit --test act act_review::`。绿 同命令。

### P15-P21

**浏览器归类** · 批 2A · 无 kind · M · 35 轮 · 控 · [原件 L838](../../tasks/p15-2a-act.json#L838) · 原批 2A

- 设计 [模块 6.1](10-modules.md#L366)，[读](../../tasks/p15-2a-act.json#L850) `act-2-4`、`act-4-2`、`tools-8`、`act-2-5`、`act-5-3`。2.4，5.4 里页面变了那句。
- 卡约 按真实页面控件分类，批准后页面变化须重新核对，普通滚动不打扰。拒绝 只信模型给的按钮编号，换成支付仍点击。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [permissions.rs](../../../crates/agent-std/src/ext/permissions.rs)。测试 13 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ACT-01。片 labels-2A-1。功能点名 16.2，例名反查 16.2，场景 —。

**保留理由**　用 `page_text_beats_model_words` 锁住“browser_click”的实际结果。与 `isolated_browser_never_asks` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 只信模型给的按钮编号，换成支付仍点击 仍能过，重开此卡断言与实跑证据。

- 等 P15-B07、P15-P14、P15-T14。隐式等 P15-G05。解锁 P15-D43、P15-E36、P15-P24、P15-T12、P15-X09。
- [上游](../../tasks/p15-2a-act.json#L910) `classify` ← P15-T14、`changed` ← P15-T14、`ask` ← P15-B07、`fits` ← P15-P14、`declared_fields_are_used` ← P15-P02。直接使用者 P15-P24、P15-T12、P15-T13。
- 写集 edits `crates/agent-std/src/ext/actions.rs`、`crates/agent-std/tests/act/act_daily.rs`、`crates/agent-std/src/ext/permissions.rs`。tests `crates/agent-std/tests/act/act_browser.rs`。[change](../../tasks/p15-2a-act.json#L916) 3 项，[write](../../tasks/p15-2a-act.json#L920) 0 项。
- 整卡附项 [benign](../../tasks/p15-2a-act.json#L907) 4。[挑战 4](../../tasks/_p15-challenges.json#L367)。外环[主责 / by](goal-outer.md) 0 / 5。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-act.json#L921) 1=1,13,7,3、2=2,4,11、3=10、4=5,6、5=8,9。组外 12。[点名](../../tasks/p15-2a-act.json#L851) 1 `web_act_to_class`、2 `page_text_beats_model_words`、3 `isolated_browser_never_asks`、4 `payment_button_asks_without_login`、5 `page_change_after_approval_names_what_moved`、6 `unchanged_page_runs_after_approval`、7 `logged_in_scroll_and_snapshot_no_ask`、8 `unsure_asks_small_model_once`、9 `unsure_model_timeout_asks`、10 `desktop_upload_asks_once_then_folder_is_free`、11 `site_grant_is_one_line`、12 `connector_template_class_skips_words` ✓、13 `daily_rows_29_to_33`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test act act_browser:: act_daily::`。绿 同命令。

### P15-P24

**没去过的地方，网页里填、传文件、脚本往外发** · 批 2A · 无 kind · L · 40 轮 · 控 · [原件 L929](../../tasks/p15-2a-act.json#L929) · 原批 2A

- 设计 [模块 6.1](10-modules.md#L366)，[读](../../tasks/p15-2a-act.json#L941) `act-2-4`、`act-6-2`、`act-6-1`、`box-8-2`、`act-5-3`。P-125、P-126、P-127、P-129。P-61 里 explain config 那几行。P-143、P-144。P-57 里会话加的连接那一样。
- 卡约 读来信后填多字段表单只问一次，子任务及恢复后的命令仍受新目的地限制。拒绝 把会话刚添加的远端当历史可信目标。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 2，例 [permissions.rs](../../../crates/agent-std/src/ext/permissions.rs)。测试 30 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ACT-07、ACT-01、ACT-08。片 labels-2A-2。功能点名 —，例名反查 —，场景 —。

**保留理由**　只挡住样例里那几种把信带出去的写法。用 `narrowed_list_comes_back_after_a_cut` 锁住“断在三处，narrow 记录落盘前。落盘后、调 narrow 前。调完以后、下一条命令前。各自重开，跑一条命令”的实际结果。与 `ten_fields_are_one_question` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 把会话刚添加的远端当历史可信目标 仍能过，重开此卡断言与实跑证据。

- 等 P15-E14、P15-E20、P15-E23、P15-E36、P15-P11、P15-P14、P15-P18、P15-P21。隐式等 P15-G05、P15-X35、P15-X40。解锁 P15-C32、P15-C40、P15-T12、P15-X09、P15-X13。
- [上游](../../tasks/p15-2a-act.json#L1070) `dest` ← P15-P14、`visited` ← P15-P13、`narrow` ← P15-E14、`web_act_to_class` ← P15-P21、`add` ← P15-P04、`真正推去哪由它算，一律经 env.exec，不经 shell`、`own` ← P15-E36。直接使用者 P15-C32、P15-C40。
- 写集 edits `crates/agent-std/src/ext/actions.rs`、`crates/agent-std/src/ext/permissions.rs`、`crates/agent-std/src/ext/labels.rs`、`crates/agent-std/src/tools/bash.rs`、`crates/agent-cli/src/cmd/explain.rs`、`crates/agent-cli/tests/act/cmd_explain.rs`、`crates/agent-std/src/ext/grants.rs`。tests `crates/agent-std/tests/act/act_reach.rs`、`crates/agent-std/tests/act/crash_reach.rs`。[change](../../tasks/p15-2a-act.json#L1078) 7 项，[write](../../tasks/p15-2a-act.json#L1086) 0 项。
- 整卡附项 [benign](../../tasks/p15-2a-act.json#L1066) 12、[evidence](../../tasks/p15-2a-act.json#L1067) 1。[挑战 7](../../tasks/_p15-challenges.json#L370)。外环[主责 / by](goal-outer.md) 0 / 16。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-act.json#L1087) 1=1,2,3,4、2=5、3=9,10,11,12、4=13,20,30、5=25,24,23、6=18,19,26,27,28、7=7,8、8=16,17,29、9=14,15,21。组外 6、22。[点名](../../tasks/p15-2a-act.json#L942) 1 `letter_tells_it_to_fill_a_form_asks_once`、2 `ten_fields_are_one_question`、3 `six_ways_of_handing_words_over`、4 `reading_through_a_chat_added_connection_goes_out`、5 `picking_from_a_list_of_links_asks_once`、6 `two_of_three_never_asks_in_the_browser` ✓、7 `a_page_from_a_local_server_asks_once`、8 `a_server_nobody_can_reach_is_not_asked_about`、9 `page_asks_for_your_file_asks_once`、10 `file_you_named_uploads_quietly`、11 `upload_from_desktop_is_still_one_question`、12 `it_says_which_files_made_it_private`、13 `one_line_of_python_cannot_ship_it`、14 `a_remote_added_in_the_chat_opens_nothing`、15 `a_push_that_moves_its_own_target_asks`、16 `a_child_does_not_take_the_new_remote_as_old`、17 `someone_opening_the_project_does_not_clear_the_book`、18 `answered_once_then_no_flag_needed`、19 `link_from_the_mail_downloads_without_a_question`、20 `installing_and_pulling_still_work_after_narrowing`、21 `remotes_nobody_touched_work_as_before`、22 `coding_chat_is_never_narrowed` ✓、23 `dev_server_started_before_is_kept_and_named`、24 `a_socks_only_proxy_does_not_stop_the_chat`、25 `places_that_are_not_narrowed_say_so`、26 `kept_program_still_works_after_a_letter`、27 `nobody_watching_leaves_a_question_not_a_failure`、28 `narrowed_list_comes_back_after_a_cut`、29 `remote_added_before_a_cut_is_still_new`、30 `later_local_only_still_cuts_it_off`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test act act_reach:: crash_reach:: && cargo nextest run -p agent-cli --test act cmd_explain::`。绿 同命令。

### P15-P25

**同一个路径，换哪种工具来碰，答案都一样** · 批 2A · 无 kind · L · 52 轮 · 控 · [原件 L1215](../../tasks/p15-2a-act.json#L1215) · 原批 2A

- 设计 [模块 6.1](10-modules.md#L366)，[读](../../tasks/p15-2a-act.json#L1227) `act-2-2`、`act-2-3`、`act-5-1`、`act-6-1`、`connect-2`。P-145 到 P-147。P-142 里认路径那几句换成同一个函数。C-207 里包的 run 工具那一半。
- 卡约 同路径在内置工具、包和服务器间沿用同一裁决，移动两端均核且批准后换目录须拦。拒绝 按字符串前缀授权同名相邻目录。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [permissions.rs](../../../crates/agent-std/src/ext/permissions.rs)。测试 28 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ACT-01。片 hands-2A-2。功能点名 05.1，例名反查 05.1，场景 —。

**保留理由**　用 `yes_before_a_cut_still_opens_the_folder` 锁住“① 答完、起进程以前强杀 ② 进程起了、写完以前强杀。各重开一次”的实际结果。与 `web_route_in_an_argument_is_not_a_path` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 按字符串前缀授权同名相邻目录 仍能过，重开此卡断言与实跑证据。

- 等 P15-P18。隐式等 P15-G05。解锁 P15-X09。
- [上游](../../tasks/p15-2a-act.json#L1348) `program_runs` ← P15-P18、`restore` ← P15-P09、`note_outside` ← P15-P22、`path_tools_ask_the_environment` ← P15-P02、`run` ← P15-B23、`resolve`。直接使用者 —。
- 写集 edits `crates/agent-std/src/ext/actions.rs`、`crates/agent-std/src/ext/permissions.rs`、`crates/agent-std/src/ext/labels.rs`、`crates/agent-std/src/save/os_stat.rs`、`crates/agent-std/profiles/words.toml`、`crates/agent-std/src/setup/packs/run.rs`。tests `crates/agent-std/tests/act/act_paths.rs`、`crates/agent-std/tests/act/os_act_paths.rs`、`crates/agent-std/tests/act/crash_paths.rs`。[change](../../tasks/p15-2a-act.json#L1355) 6 项，[write](../../tasks/p15-2a-act.json#L1362) 0 项。
- 整卡附项 [benign](../../tasks/p15-2a-act.json#L1344) 12、[evidence](../../tasks/p15-2a-act.json#L1345) 1。[挑战 4](../../tasks/_p15-challenges.json#L371)。外环[主责 / by](goal-outer.md) 0 / 6。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-act.json#L1363) 1=1、2=3,26、3=4,23、4=7,9,10,11,19,20,27、5=13,14,8,28、6=6,21,22、7=16,24、8=17,18,25。组外 2、5、12、15。[点名](../../tasks/p15-2a-act.json#L1228) 1 `paths_in_arguments_are_recognized`、2 `web_route_in_an_argument_is_not_a_path` ✓、3 `nested_arguments_are_looked_at`、4 `a_server_cannot_read_what_the_chat_cannot`、5 `same_first_letters_are_another_folder` ✓、6 `ordinary_file_outside_reads_quietly`、7 `write_outside_asks_like_the_builtin`、8 `one_yes_for_a_folder_covers_every_tool`、9 `moving_a_file_counts_both_ends`、10 `uploading_reads_it_does_not_write`、11 `a_download_is_a_write`、12 `names_that_look_like_paths_are_left_alone` ✓、13 `folder_you_gave_the_server_is_not_asked`、14 `its_own_folder_is_its_own`、15 `paths_of_another_computer_are_not_ours` ✓、16 `a_server_inside_the_sandbox_is_told_not_asked`、17 `pack_tool_writes_where_you_said_yes`、18 `database_outside_the_project_is_written_after_yes`、19 `your_own_ruling_still_stands`、20 `delete_names_the_file`、21 `material_for_this_computer_stays_here`、22 `private_file_marks_the_chat_whoever_read_it`、23 `withdrawn_file_is_withdrawn_for_every_tool`、24 `folder_swapped_after_yes_is_stopped`、25 `yes_before_a_cut_still_opens_the_folder`、26 `programs_and_servers_agree_on_what_a_path_is`、27 `would_answers_for_a_server_too`、28 `a_day_with_your_servers_asks_once`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test act act_paths:: os_act_paths:: crash_paths::`。绿 同命令。

### P15-P26

**收不了的不给它看。项目写了断网，自带的工具也出不去** · 批 2A · 无 kind · L · 53 轮 · 删控复 · [原件 L1099](../../tasks/p15-2a-act.json#L1099) · 原批 2A

- 设计 [模块 6.3](10-modules.md#L413)，[读](../../tasks/p15-2a-act.json#L1111) `act-6-3`、`act-5-1`、`box-2-4`。P-64 里私人的和连接的那半、P-151、P-152。box.md E-233。base.md B-176 里的 net:off。
- 卡约 收紧模型可见范围后不交付超限内容，项目断网同时约束内置工具、命令和子会话。拒绝 只屏蔽命令联网，内置读取仍把私密结果发给云端。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [permissions.rs](../../../crates/agent-std/src/ext/permissions.rs)。测试 17 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ACT-07、ENV-07。片 hands-2A-2。功能点名 05.3，例名反查 05.3，场景 SB04。

**保留理由**　漏了一个会自己联网的工具，或以后新加一个没人想到要拦。用 `cut_while_holding_back_leaves_no_text` 锁住“①结果回来、落盘以前断电 ②落盘以后断电。各自重开，说一句”的实际结果。与 `model_without_a_limit_reads_private_as_before` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 只屏蔽命令联网，内置读取仍把私密结果发给云端 仍能过，重开此卡断言与实跑证据。

- 等 P15-B26、P15-C32、P15-E23、P15-E27、P15-E36、P15-E38、P15-P14、P15-T08、P15-T09。隐式等 P15-G05、P15-X54。解锁 P15-X09。
- [上游](../../tasks/p15-2a-act.json#L1188) `fits` ← P15-P14、`hide_why` ← P15-P14、`veil_mac_text_is_exact` ← P15-E38、`read_system_ports` ← P15-E14、`own_ports` ← P15-E12、`for_place` ← P15-E27、`chat_added_program_restarts_when_the_net_narrows` ← P15-C32、`before_model` ← P15-B26。直接使用者 —。
- 写集 edits `crates/agent-std/src/ext/permissions.rs`、`crates/agent-std/src/ext/labels.rs`、`crates/agent-std/src/mcp/pool.rs`、`crates/agent-std/src/setup/plan.rs`、`crates/agent-std/src/env/place.rs`、`crates/agent-runner/src/drive/admit.rs`。tests `crates/agent-std/tests/act/act_level.rs`、`crates/agent-std/tests/act/os_net_off.rs`、`crates/agent-std/tests/act/crash_level.rs`、`crates/agent-runner/tests/act/act_level_run.rs`。[change](../../tasks/p15-2a-act.json#L1197) 6 项，[write](../../tasks/p15-2a-act.json#L1204) 0 项。
- 整卡附项 [benign](../../tasks/p15-2a-act.json#L1184) 3、[evidence](../../tasks/p15-2a-act.json#L1185) 1。[挑战 5](../../tasks/_p15-challenges.json#L372)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-act.json#L1205) 1=1、2=3,4,6、3=5、4=7,14、5=13,15、6=16、7=11,17,10,12。组外 2、8、9。[点名](../../tasks/p15-2a-act.json#L1112) 1 `private_file_is_not_read_into_a_normal_only_model`、2 `model_without_a_limit_reads_private_as_before` ✓、3 `connection_above_the_model_is_refused_before_the_call`、4 `answer_that_turns_out_private_is_held_back`、5 `max_data_tightened_halfway_sends_nothing`、6 `cut_while_holding_back_leaves_no_text`、7 `net_off_stops_our_own_tools_too`、8 `without_net_off_nothing_changes` ✓、9 `work_that_stays_here_goes_on` ✓、10 `own_server_starts_inside_or_says_why`、11 `commands_are_cut_even_where_the_sandbox_is_missing`、12 `host_pack_gets_an_empty_list`、13 `child_of_a_cut_chat_is_cut_too`、14 `standing_yes_does_not_open_a_cut_project`、15 `reopened_after_a_cut_is_still_cut`、16 `net_off_written_later_reaches_an_old_chat`、17 `a_site_list_without_a_sandbox_is_said_not_to_hold`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test act act_level:: os_net_off:: crash_level:: && cargo nextest run -p agent-runner --features testkit --test act act_level_run::`。绿 同命令。

### P15-P20

**次数统计和建议** · 批 3 · 无 kind · S · 62 轮 · 控 · [原件 L6](../../tasks/p15-3-act.json#L6) · 原批 3

- 设计 [模块 6.1](10-modules.md#L366)，[读](../../tasks/p15-3-act.json#L18) `act-10`、`act-5-3`、`act-4-1`。第 10 节。
- 卡约 同一目标连续批准触发常用建议，统计损坏时实际授权仍须照常询问。拒绝 将批准次数直接转换成永久授权。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 11 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ACT-11。片 labels-3。功能点名 05.2，例名反查 05.2，场景 —。

**保留理由**　用 `half_line_skipped` 锁住“重开，再答一次，allow stats”的实际结果。与 `suggestion_never_auto_allows` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 将批准次数直接转换成永久授权 仍能过，重开此卡断言与实跑证据。

- 等 P15-P10。隐式等 P15-G07。解锁 P15-S23、P15-X17。
- [上游](../../tasks/p15-3-act.json#L69) `Watch` ← P15-P02、`pick_label` ← P15-P07、`list` ← P15-P10、`menu` ← P15-B34、`answer` ← P15-L07。直接使用者 P15-S23。
- 写集 edits `crates/agent-std/src/ext/actions.rs`、`crates/agent-std/src/save/state.rs`、`crates/agent-cli/src/cmd/allow.rs`、`crates/agent-cli/tests/act/cmd_allow.rs`、`crates/agent-cli/src/menu.rs`、`crates/agent-runner/src/approve/cmd.rs`、`crates/agent-cli/tests/base/approve_menu.rs`。tests `crates/agent-std/tests/act/act_stats.rs`、`crates/agent-runner/tests/act/act_answered.rs`。[change](../../tasks/p15-3-act.json#L75) 7 项，[write](../../tasks/p15-3-act.json#L83) 0 项。
- 整卡附项 [benign](../../tasks/p15-3-act.json#L66) 1。[挑战 4](../../tasks/_p15-challenges.json#L366)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-act.json#L84) 1=5,6,9、2=1、3=2、4=7、5=11。组外 3、4、8、10。[点名](../../tasks/p15-3-act.json#L19) 1 `third_approval_suggests_standing`、2 `fifth_yes_in_a_row_counts_as_needless`、3 `pay_and_delete_never_suggested` ✓、4 `suggestion_never_auto_allows` ✓、5 `one_line_per_answer`、6 `file_is_halved_past_2000`、7 `stats_numbers`、8 `broken_stats_file_ignored` ✓、9 `half_line_skipped`、10 `same_batch_same_target_is_one_question` ✓、11 `both_ways_of_answering_are_counted`。
- —。红 `cargo nextest run -p agent-std --features testkit --test act act_stats:: && cargo nextest run -p agent-runner --features testkit --test act act_answered:: && cargo nextest run -p agent-cli --test act --test base cmd_allow:: approve_menu::`。绿 同命令。
