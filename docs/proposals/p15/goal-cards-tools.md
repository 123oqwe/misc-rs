# tools · 39 张主记录

[首页](goal.md) · [字段规则与全卡索引](goal-index.md) · [执行模板](goal-execute.md) · [依赖](goal-schedule.md) · [专题](goal-components.md)

取 c5a21d0。条目中的“验收差异”是审议编号，纠正文义优先沿用原例，提议增量未生效。按原文件内 cases 从 1 开始，施工一栏左边为步骤，右边为用例位置，✓ 为原 expect: pass。点原件看完整输入和步骤，不以转述重写期望。

### P15-T01

**按文件排队、写前查版本** · 批 1 · 无 kind · L · 19 轮 · 组控 · [原件 L6](../../tasks/p15-1-tools.json#L6) · 原批 1

- 设计 [模块 11.1](10-modules.md#L867)，[读](../../tasks/p15-1-tools.json#L18) `tools-1`、`00-9`、`act-8-5`。T-1 到 T-5、T-92、T-103。
- 卡约 多进程修改同一文件的不同路径时核对版本冲突及批量修改回滚。拒绝 锁只按原路径分组导致同一文件并发覆写。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 3，例 [read.rs](../../../crates/agent-std/src/tools/read.rs)。测试 25 例登记，已有精确测试路径 3。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) BASE-11。片 permit-1。功能点名 —，例名反查 17.3，场景 —。

**只补验收**　原约　文件可按键并发，同一文件别名受锁和版本检查，批量写另有排他规则。建议补入 cases 和对应施工组。先将 how.use 中 P15-P04 建 save/state.rs 改为 P15-G02 creates、P15-P02 owns、P15-P04 edits，仍按写集互斥。并列验证独立文件和同一目标的实际开始顺序，保留锁目录失效的既有退路。理由与反例　模型一轮发出多个请求不等于磁盘同时允许写。
**验收差异**　`review_t01_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。沿用 ten_files_one_wave、alias_same_key、two_processes_same_file。用屏障验证不同键能重叠、相同键不丢更新，重开仍看见成功版本。不能只数工具消息。取证 `crates/agent-std/tests/tools/tools_seen.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 —。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-B36、P15-P17、P15-X06。
- [上游](../../tasks/p15-1-tools.json#L127) `Keyed`、`locate`、`跨进程的文件锁，进程死了系统放掉`、`sha2`、`grants` ← P15-P04。非前置引用 P15-P04 它建的 save/state.rs 是能碰文件的地方。tools/ 里不许。直接使用者 P15-E20、P15-P17、P15-T30。
- 写集 owns `crates/agent-std/src/tools/seen.rs`。edits `crates/agent-std/src/tools/read.rs`、`crates/agent-std/src/tools/write.rs`、`crates/agent-std/src/tools/edit.rs`、`crates/agent-std/src/save/state.rs`。tests `crates/agent-std/tests/tools/tools_seen.rs`、`crates/agent-std/tests/tools/os_file_lock.rs`、`crates/agent-std/tests/tools_read.rs`、`crates/agent-std/tests/tools_write.rs`、`crates/agent-std/tests/tools_edit.rs`。[change](../../tasks/p15-1-tools.json#L133) 5 项，[write](../../tasks/p15-1-tools.json#L139) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-tools.json#L123) 5、[evidence](../../tasks/p15-1-tools.json#L124) 1。[挑战 5](../../tasks/_p15-challenges.json#L467)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-tools.json#L141) 1=1,2,3,4,25、2=5,6,7,8,9,12,18、3=10,11,24、4=14,15,16、5=21,19,20,22、6=23、7=13,17。[点名](../../tasks/p15-1-tools.json#L19) 1 `file_tools_report_keyed_with_raw_path`、2 `ten_files_one_wave`、3 `write_then_read_sees_new` ✓、4 `alias_same_key` ✓、5 `stale_write_refused`、6 `partial_read_and_own_writes_update_seen`、7 `same_content_is_success_without_writing`、8 `overwrite_unread_output_ok`、9 `seen_is_per_session_and_capped_at_4000`、10 `edit_keeps_other_change`、11 `edit_errors_say_when_file_changed`、12 `write_after_formatter_needs_one_read`、13 `two_processes_same_file`、14 `lock_gives_up_after_ten_seconds`、15 `other_buckets_and_released_lock_do_not_block`、16 `unusable_lock_dir_still_writes` ✓、17 `killed_holder_releases_lock` ✓、18 `resume_then_write_notes`、19 `multi_edit_all_or_nothing`、20 `multi_edit_write_failure_restores_old_content`、21 `multi_edit_is_exclusive_and_capped_at_50`、22 `multi_edit_locks_in_one_order`、23 `after_gives_new_content_without_writing`、24 `single_file_edit_unchanged` ✓、25 `only_write_and_edit_ask_for_real_values`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test tools_read --test tools_write --test tools_edit && cargo nextest run -p agent-std --features testkit --test tools tools_seen:: os_file_lock::`。绿 同命令。

### P15-T02

**find、ls 和遍历** · 批 2A · 无 kind · L · 48 轮 · 组控 · [原件 L6](../../tasks/p15-2a-tools.json#L6) · 原批 2A

- 设计 [模块 11.1](10-modules.md#L867)，[读](../../tasks/p15-2a-tools.json#L18) `tools-2`、`box-2-2`、`00-9`。二期卡 P2-S01、S03 加 T-7、T-8、T-10。
- 卡约 目录遍历在隐藏项开关切换后仍按真实文件名定位，检查阶段只读且无匹配项泄漏。拒绝 默认列出被隐藏目录里的文件。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 17 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) TOOL-01。片 hands-2A-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `find_param_errors` 锁住“inspect，{"pattern":"a&#91;"}。{"pattern":1}。{"x":1,"pattern":"a"}。{}。{"pattern":"a","all":"yes"}”的实际结果。与 `search_home_with_hidden_dirs_ok` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 默认列出被隐藏目录里的文件 仍能过，重开此卡断言与实跑证据。

- 等 —。隐式等 P15-G05。解锁 P15-T03、P15-X09。
- [上游](../../tasks/p15-2a-tools.json#L94) `ignore`、`globset`、`EnvError`、`parse_args`、`MemEnv`、`run_tool_suite` ← P15-D25。直接使用者 P15-T03。
- 写集 owns `crates/agent-std/src/tools/find.rs`、`crates/agent-std/src/tools/ls.rs`。tests `crates/agent-std/tests/tools/tools_find.rs`、`crates/agent-std/tests/tools/tools_ls.rs`。[change](../../tasks/p15-2a-tools.json#L101) 0 项，[write](../../tasks/p15-2a-tools.json#L102) 2 项。
- 整卡附项 [benign](../../tasks/p15-2a-tools.json#L91) 1。[挑战 3](../../tasks/_p15-challenges.json#L468)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-tools.json#L105) 1=8,9、2=2、3=7,6,1、4=3,4,5,16、5=10,13、6=14,15,12,11、7=17。[点名](../../tasks/p15-2a-tools.json#L19) 1 `find_by_file_name`、2 `find_glob_with_slash`、3 `find_stops_at_limit`、4 `find_nothing_says_how_many_skipped`、5 `find_hidden_with_all`、6 `find_all_includes_gitignored`、7 `find_reads_gitignore_above_start`、8 `find_param_errors`、9 `find_inspect_is_read_only`、10 `unreadable_folder_is_skipped`、11 `unreadable_start_is_an_error`、12 `search_outside_root_prints_absolute_paths`、13 `search_home_with_hidden_dirs_ok`、14 `ls_sorts_and_marks_dirs`、15 `ls_errors_and_limit`、16 `find_lists_links_but_does_not_follow`、17 `find_and_ls_pass_tool_suite`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test tools tools_find:: tools_ls::`。绿 同命令。

### P15-T03

**grep** · 批 2A · 无 kind · L · 52 轮 · 组控 · [原件 L114](../../tasks/p15-2a-tools.json#L114) · 原批 2A

- 设计 [模块 11.1](10-modules.md#L867)，[读](../../tasks/p15-2a-tools.json#L126) `tools-2`、`box-2-2`、`00-9`。二期卡 P2-S02 加 T-6、T-9。
- 卡约 按路径行号返回匹配文本，显式点名文件可查，换行格式不改变行尾命中。拒绝 把回车当正文导致同一模式只在一种系统命中。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 17 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) TOOL-01。片 hands-2A-1。功能点名 16.1，例名反查 16.1，场景 —。

**保留理由**　用 `grep_param_errors` 锁住“inspect，{"pattern":"("}。{"pattern":"a","glob":"a&#91;"}。{"pattern":"a","context":11}。{"pattern":"a","limit":0}。{"pattern":"a","all":1}”的实际结果。与 `grep_named_file_ignores_skip_rules` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 把回车当正文导致同一模式只在一种系统命中 仍能过，重开此卡断言与实跑证据。

- 等 P15-T02。隐式等 P15-G05。解锁 P15-X09。
- [上游](../../tasks/p15-2a-tools.json#L203) `walk` ← P15-T02、`regex`、`globset`、`不是 UTF-8 的字节换成 U+FFFD`、`run_tool_suite` ← P15-D25。直接使用者 —。
- 写集 owns `crates/agent-std/src/tools/grep.rs`。tests `crates/agent-std/tests/tools/tools_grep.rs`。[change](../../tasks/p15-2a-tools.json#L209) 0 项，[write](../../tasks/p15-2a-tools.json#L210) 1 项。
- 整卡附项 [benign](../../tasks/p15-2a-tools.json#L199) 2、[evidence](../../tasks/p15-2a-tools.json#L200) 1。[挑战 3](../../tasks/_p15-challenges.json#L469)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-tools.json#L212) 1=8、2=1,2,4,5,10、3=9,13,16、4=6、5=7、6=3,12,11,14,15、7=17。[点名](../../tasks/p15-2a-tools.json#L127) 1 `grep_prints_path_line_text`、2 `grep_context_and_limit`、3 `grep_nothing_found`、4 `literal_and_ignore_case`、5 `crlf_dollar_matches`、6 `whole_file_and_line_by_line_same`、7 `parallel_reads_keep_path_order`、8 `grep_param_errors`、9 `glob_filters_files`、10 `long_and_non_utf8_lines`、11 `binary_and_oversize_files_are_reported`、12 `grep_hidden_and_ignored_with_all`、13 `grep_named_file_ignores_skip_rules`、14 `grep_skips_unreadable_folder`、15 `grep_search_home_outside_root_ok`、16 `grep_does_not_read_links`、17 `grep_passes_tool_suite`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test tools tools_grep::`。绿 同命令。

### P15-T04

**挑工具的两个纯函数** · 批 2A · 无 kind · M · 31 轮 · 扩选删控 · [原件 L221](../../tasks/p15-2a-tools.json#L221) · 另审，若采纳在原批骨架前定兼容面，批 2A

- 设计 [模块 11.2](10-modules.md#L885)，[读](../../tasks/p15-2a-tools.json#L233) `tools-3`、`base-2-3`、`tools-7`、`00-11`。T-11 到 T-13 含 fit 总预算、T-17 按字的那部分。
- 卡约 先移除拒绝和缺能力项再按用户点名及相关性选工具，检索入口始终可用。拒绝 先截断后过滤，把已点名合法工具挤出目录。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 18 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CAT-04、CAT-05。片 hands-2A-1。功能点名 02.3，例名反查 02.3，场景 —。

**另审增量**　原约　named_tool_never_hidden 已区分 narrow 与 fit，默认最小集有条件保留发现入口。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。严格上限先于最小集和排序。按已获准入口计算可发现项，不能为了省字节自动授权 find_tool 或 use_tool。必需工具装不下且无合法调用路径时明确失败。理由与反例　展示预算不能决定执行权限，压缩工具定义也不能产生永远够不到的必需项。
**验收差异**　`review_t04_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。严格空可得到合法空结果。仅四工具可装下时不额外补入口，必需项超限且不允许转发时报缺口，打开合法目录后同一项可检索，拒绝项在各档均不出现。取证 `crates/agent-std/tests/tools/pick_narrow.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-K03。隐式等 P15-G05。解锁 P15-D04、P15-T05、P15-T06、P15-X09。
- [上游](../../tasks/p15-2a-tools.json#L312) `terms` ← P15-K03、`ToolInfo` ← P15-G05、`名字按字母排，不同会话拼出来的字一样，缓存能接着用`、`serde_json`。直接使用者 P15-D04、P15-D06、P15-T05、P15-T06、P15-M39、P15-T26、P15-V19。
- 写集 owns `crates/agent-std/src/pick/mod.rs`、`crates/agent-std/src/pick/rank.rs`。tests `crates/agent-std/tests/tools/pick_narrow.rs`、`crates/agent-std/tests/tools/pick_rank.rs`。[change](../../tasks/p15-2a-tools.json#L317) 0 项，[write](../../tasks/p15-2a-tools.json#L318) 2 项。
- 整卡附项 [benign](../../tasks/p15-2a-tools.json#L309) 4。[挑战 6](../../tasks/_p15-challenges.json#L470)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-tools.json#L321) 1=2,3,1,8,9,6、2=4,5,7,17,18、3=10,11、4=12,16、5=13,14,15。[点名](../../tasks/p15-2a-tools.json#L234) 1 `small_set_all_direct`、2 `large_group_hidden_whole`、3 `group_of_exactly_the_budget_is_direct`、4 `smallest_groups_first_until_full`、5 `named_pack_group_goes_first`、6 `named_tool_never_hidden`、7 `browser_group_fits_default_budget`、8 `configured_budget_moves_the_line`、9 `denied_and_lacking_are_removed_first`、10 `note_lists_groups_and_names`、11 `long_note_keeps_only_counts`、12 `rank_splits_words_and_chinese_pairs`、13 `rank_name_beats_tag_beats_description`、14 `rank_prefers_shorter_and_breaks_ties_by_name`、15 `rank_puts_the_cheaper_first_when_equal`、16 `rank_returns_nothing_for_no_match`、17 `search_provider_group_is_always_in_the_catalogue`、18 `five_packs_on_keep_the_everyday_tools`。
- —。红 `cargo nextest run -p agent-std --features testkit --test tools pick_narrow:: pick_rank::`。绿 同命令。

### P15-T05

**find_tool 和 use_tool** · 批 2A · 无 kind · L · 34 轮 · 扩选删控 · [原件 L328](../../tasks/p15-2a-tools.json#L328) · P15-G02 前定边界，批 2A 验

- 设计 [模块 11.2](10-modules.md#L885)，[读](../../tasks/p15-2a-tools.json#L341) `tools-3`、`base-2-3`、`tools-13`、`00-11`、`00-14-1`。T-14 到 T-16（含问你以前先查参数）、T-85、T-11 的分层装配和 C-12 的单连接补载。
- 卡约 从聊天查找长前缀工具，逐级取参数并调用实际目标，首次协作按需启动后台。拒绝 未启动后台时删掉协作发现入口，用户无法升级。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [tool.rs](../../../crates/agent-std/src/ext/mcp/tool.rs)。测试 26 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CAT-04、CAT-05、TOOL-11。片 hands-2A-1。功能点名 02.3，例名反查 02.3，场景 —。

**另审增量**　原约　use_tool_offered_when_hidden_or_make_tool 和 tool_added_later_works_at_once 原例要求覆盖动态新增、撤权及冷启动。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。严格装配区分允许指定全名与允许整个连接。按同一上限生成 required_tools、别名页、草稿列表与转发目标。无权限查询不请求远端，可信管理目录独立。理由与反例　若只给连接加前缀通配，服务器新增写操作可能落入只想给读工具的会话。
**验收差异**　`review_t05_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。只给 crm__get，服务新增 crm__delete，精确、模糊、别名分页和 use_tool 均不可取，删除请求零次。另给整组时新增项依旧可用且需过闸，首轮定义不变。取证 `crates/agent-std/tests/tools/tools_find_tool.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-B30、P15-C01、P15-C02、P15-F05、P15-K04、P15-T04。隐式等 P15-G05、P15-X40。解锁 P15-B47、P15-C32、P15-C40、P15-M23、P15-M39、P15-R25、P15-T06、P15-T09、P15-T26、P15-X09、P15-X28。
- [上游](../../tasks/p15-2a-tools.json#L453) `forward` ← P15-B30、`narrow` ← P15-T04、`catalog` ← P15-B14、`late` ← P15-C01、`never` ← P15-P05、`Embedder` ← P15-K04。直接使用者 P15-B47、P15-C32、P15-R25、P15-T09、P15-M23、P15-C40、P15-T28。
- 写集 owns `crates/agent-std/src/tools/find_tool.rs`、`crates/agent-std/src/tools/use_tool.rs`。edits `crates/agent-std/src/setup/build.rs`、`crates/agent-std/src/ext/mcp/tool.rs`、`crates/agent-std/src/setup/packs/run.rs`、`crates/agent-runner/src/extra.rs`。tests `crates/agent-std/tests/tools/tools_find_tool.rs`、`crates/agent-std/tests/tools/tools_use_tool.rs`、`crates/agent-runner/tests/tools/args_fit.rs`。[change](../../tasks/p15-2a-tools.json#L460) 4 项，[write](../../tasks/p15-2a-tools.json#L465) 2 项。
- 整卡附项 [benign](../../tasks/p15-2a-tools.json#L449) 3、[evidence](../../tasks/p15-2a-tools.json#L450) 1。[挑战 10](../../tasks/_p15-challenges.json#L471)。外环[主责 / by](goal-outer.md) 0 / 6。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-tools.json#L468) 1=12、2=1,2,3、3=4,5,10、4=6,7,8,9,22、5=13,14,15,16,19,21,26、6=17,18、7=20,11、8=24,23,25。[点名](../../tasks/p15-2a-tools.json#L342) 1 `find_tool_query_lists_at_most_eight`、2 `find_tool_shows_the_price_and_drafts`、3 `find_tool_attaches_parameters_for_three_or_fewer`、4 `find_tool_by_name_gives_everything`、5 `find_tool_bad_calls`、6 `find_tool_finds_tools_that_cannot_run_yet`、7 `find_tool_finds_skills`、8 `find_tool_shows_what_a_skill_misses`、9 `find_tool_lists_all_packs_without_a_query`、10 `find_tool_works_with_few_tools`、11 `use_tool_offered_when_hidden_or_make_tool`、12 `list_and_prompt_agree`、13 `three_steps_call`、14 `use_tool_same_gate`、15 `use_tool_unknown_targets`、16 `use_tool_bad_args_shows_schema`、17 `wrong_arguments_are_caught_before_you_are_asked`、18 `odd_schema_words_do_not_block`、19 `use_tool_passes_tool_changed_through`、20 `tool_added_later_works_at_once`、21 `use_tool_unknown_after_crash`、22 `calc_without_data_pack_ok`、23 `find_tool_and_use_tool_pass_tool_suite`、24 `real_assembly_hides_a_big_group`、25 `chooser_is_found_in_one_place`、26 `search_is_offered_once_there_is_a_provider`。
- —。红 `cargo nextest run -p agent-std --features testkit --test tools tools_find_tool:: tools_use_tool:: && cargo nextest run -p agent-runner --features testkit --test tools args_fit::`。绿 同命令。

### P15-T06

**pick 扩展，技能、成败统计** · 批 2A · 无 kind · L · 35 轮 · 扩选删控 · [原件 L478](../../tasks/p15-2a-tools.json#L478) · 原批 2A

- 设计 [模块 11.2](10-modules.md#L885)，[读](../../tasks/p15-2a-tools.json#L491) `tools-4`、`tools-3`、`base-9-4`、`00-8`、`base-10-1`。T-17 的成败加分和按意思排（find.md K-32）、T-18 到 T-22。T-17 里交给你自己的程序排（M-158，经 plug::ask）。
- 卡约 技能被点名时首轮可用，小目录无额外注入，大目录才引用持久化成功率调整排序。拒绝 用历史流行度压过用户明确选择的技能。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 24 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CAT-06、CAT-05。片 hands-2A-1。功能点名 —，例名反查 —，场景 AX02。

**保留理由**　用 `named_missing_suggests` 锁住“消息 /pdf-reprt 做周报。另一次 $dta-clean 一下”的实际结果。与 `common_word_is_not_a_name` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 用历史流行度压过用户明确选择的技能 仍能过，重开此卡断言与实跑证据。

- 等 P15-B48、P15-K02、P15-K04、P15-T04、P15-T05。隐式等 P15-G05、P15-X41。解锁 P15-M23、P15-T30、P15-T34、P15-X09、P15-X28。
- [上游](../../tasks/p15-2a-tools.json#L595) `by_words` ← P15-T04、`with_meaning` ← P15-K02、`Embedder` ← P15-K04、`ask` ← P15-B48、`rename_replace`、`own` ← P15-M05。直接使用者 P15-T30、P15-T34、P15-T27。
- 写集 owns `crates/agent-std/src/pick/ext.rs`、`crates/agent-std/src/pick/stats.rs`。edits `crates/agent-std/src/pick/rank.rs`。tests `crates/agent-std/tests/tools/pick_skills.rs`、`crates/agent-std/tests/tools/pick_stats.rs`、`crates/agent-std/tests/tools/pick_embed.rs`。[change](../../tasks/p15-2a-tools.json#L602) 1 项，[write](../../tasks/p15-2a-tools.json#L604) 2 项。
- 整卡附项 [benign](../../tasks/p15-2a-tools.json#L592) 3。[挑战 8](../../tasks/_p15-challenges.json#L472)。外环[主责 / by](goal-outer.md) 0 / 4。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-tools.json#L607) 1=1,2,3,5,6、2=4、3=8,7,9,10,11,12、4=19,20,21,23、5=13,14、6=15,16,17,18、7=24,22。[点名](../../tasks/p15-2a-tools.json#L492) 1 `named_skill_first`、2 `step_and_role_skills_count_as_named`、3 `at_most_three_named`、4 `named_missing_suggests`、5 `common_word_is_not_a_name`、6 `shell_words_are_not_skill_names`、7 `short_list_injects_nothing`、8 `hundred_skills_top5`、9 `one_injection_per_user_message`、10 `step_description_is_the_query`、11 `disabled_and_hidden_skills_stay_out`、12 `ties_go_project_yours_pack`、13 `success_rate_only_beyond_forty`、14 `success_rate_needs_five_uses`、15 `few_english_tools_are_found_from_chinese`、16 `skills_are_ranked_by_meaning_too`、17 `no_vectors_means_the_word_order`、18 `tool_vectors_are_kept`、19 `stats_written_every_twenty_calls_or_idle`、20 `stats_from_two_sessions_both_kept`、21 `broken_stats_file_is_ignored`、22 `pick_passes_extension_suite`、23 `calls_through_use_tool_count_for_the_real_tool`、24 `own_chooser_ranks_the_tools`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test tools pick_skills:: pick_stats:: pick_embed::`。绿 同命令。

### P15-T07

**网页转文字、来源** · 批 2A · 无 kind · M · 32 轮 · 选控复 · [原件 L616](../../tasks/p15-2a-tools.json#L616) · 原批 2A

- 设计 [模块 11.3](10-modules.md#L901)，[读](../../tasks/p15-2a-tools.json#L628) `tools-5`、`00-9`、`base-3-1`。T-28 到 T-30、T-134，page、locate、sources，含 T-32 里旧正文挪进 also。登记 quotes 归 T08。
- 卡约 多编码网页提取正文和真实来源，子会话引用跨重开仍能定位原句。拒绝 把重定向后的网址覆盖原始来源标识。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 13 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) TOOL-05、TOOL-11。片 hands-2A-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `sources_still_there_after_reopen` 锁住“丢掉 Store，重新打开同一个目录，sources”的实际结果。与 `gbk_page_readable` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 把重定向后的网址覆盖原始来源标识 仍能过，重开此卡断言与实跑证据。

- 等 —。隐式等 P15-G05。解锁 P15-K06、P15-N14、P15-T08、P15-T12、P15-T13、P15-V04、P15-V07、P15-V08、P15-X09。
- [上游](../../tasks/p15-2a-tools.json#L688) `htmd`、`encoding_rs`、`转换放在 16 MB 栈的线程里，嵌套深也不崩`、`MemStore`、`JsonlStore`。直接使用者 P15-K06、P15-T08、P15-T12、P15-T13、P15-V04、P15-V07、P15-V08、P15-N14。
- 写集 owns `crates/agent-std/src/net/text.rs`。tests `crates/agent-std/tests/tools/net_text.rs`。[change](../../tasks/p15-2a-tools.json#L694) 0 项，[write](../../tasks/p15-2a-tools.json#L695) 1 项。
- 整卡附项 [evidence](../../tasks/p15-2a-tools.json#L685) 1。[挑战 3](../../tasks/_p15-challenges.json#L473)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-tools.json#L697) 1=1,2、2=3,4、3=5、4=6,7,8,9、5=10,11,12,13。[点名](../../tasks/p15-2a-tools.json#L629) 1 `gbk_page_readable`、2 `charset_order_header_meta_bom_utf8`、3 `noise_tags_are_removed`、4 `article_or_main_taken_when_large_enough`、5 `ten_thousand_nested_divs`、6 `locate_ignores_space_width_and_quote_style`、7 `locate_sees_through_links_and_bold`、8 `locate_missing_quote_is_none`、9 `one_letter_off_is_still_not_found`、10 `sources_cover_child_sessions`、11 `sources_same_id_latest_record_wins`、12 `page_that_changed_in_place_keeps_both_texts`、13 `sources_still_there_after_reopen`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test tools net_text::`。绿 同命令。

### P15-T08

**fetch** · 批 2A · 无 kind · L · 36 轮 · 选控复 · [原件 L704](../../tasks/p15-2a-tools.json#L704) · 原批 2A

- 设计 [模块 11.3](10-modules.md#L901)，[读](../../tasks/p15-2a-tools.json#L716) `tools-5`、`tools-6`、`box-16`、`route-9-2`、`00-9`。T-26、T-27、T-31。pick 扩展登记 T-30 的 quotes。box.md E-151 里 said 由 fetch 填。
- 卡约 抓取先过地址保护，网页给可追踪引文，二进制存附件，登录页提示浏览器。拒绝 只检查初始网址，跳转后访问受限地址。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 22 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) TOOL-05。片 hands-2A-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `half_download_not_left` 锁住“各 fetch 一次，再重新取一次完整的”的实际结果。与 `big_file_points_to_curl` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 只检查初始网址，跳转后访问受限地址 仍能过，重开此卡断言与实跑证据。

- 等 P15-B12、P15-E12、P15-M05、P15-P13、P15-T07、P15-T10。隐式等 P15-G05、P15-X54。解锁 P15-D13、P15-D43、P15-K08、P15-N14、P15-P26、P15-T09、P15-T13、P15-T34、P15-X09、P15-X13、P15-X21。
- [上游](../../tasks/p15-2a-tools.json#L813) `Rules` ← P15-E12、`page` ← P15-T07、`take` ← P15-T10、`said` ← P15-P13、`image_media_type`、`material` ← P15-M05。直接使用者 P15-D43、P15-T09、P15-K08、P15-N14。
- 写集 owns `crates/agent-std/src/tools/fetch.rs`。edits `crates/agent-std/src/pick/ext.rs`。tests `crates/agent-std/tests/tools/tools_fetch.rs`。[change](../../tasks/p15-2a-tools.json#L820) 1 项，[write](../../tasks/p15-2a-tools.json#L822) 1 项。
- 整卡附项 [benign](../../tasks/p15-2a-tools.json#L809) 4、[evidence](../../tasks/p15-2a-tools.json#L810) 1。[挑战 4](../../tasks/_p15-challenges.json#L474)。外环[主责 / by](goal-outer.md) 0 / 27。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-tools.json#L824) 1=8,11,12,13,14、2=1,2,20、3=3,4,5、4=6,7,19、5=9,10、6=15,16,17,18、7=21,22。[点名](../../tasks/p15-2a-tools.json#L717) 1 `html_page_comes_with_source_header`、2 `same_page_an_hour_later_is_the_same_output`、3 `raw_and_plain_types_are_untouched`、4 `long_page_is_cut_by_lines`、5 `long_page_is_cut_by_bytes`、6 `binary_is_saved_as_attachment`、7 `big_file_points_to_curl`、8 `only_http_and_only_get`、9 `retry_after_up_to_30_seconds_once`、10 `whole_fetch_stops_at_60_seconds`、11 `guard_stops_metadata_and_private`、12 `intranet_page_you_typed_opens`、13 `address_from_a_page_stays_blocked`、14 `fetch_localhost_dev_server_ok`、15 `gone_page_marked`、16 `login_page_points_to_browser`、17 `js_page_points_to_browser`、18 `short_static_page_is_ok`、19 `half_download_not_left`、20 `source_survives_restart`、21 `quotes_registered_when_cited`、22 `fetch_passes_tool_suite`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test tools tools_fetch::`。绿 同命令。

### P15-T09

**search** · 批 2A · 无 kind · M · 41 轮 · 选控复 · [原件 L1214](../../tasks/p15-2a-tools.json#L1214) · 原批 2A

- 设计 [模块 11.3](10-modules.md#L901)，[读](../../tasks/p15-2a-tools.json#L1226) `tools-5`、`connect-2`、`tools-3`、`00-10-4`。T-23 到 T-25、T-99。
- 卡约 从指定搜索服务取结果并保存引用，未支持的过滤条件须说明，缺配置给出修复入口。拒绝 服务不支持日期过滤却宣称已筛选。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 14 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) TOOL-05。片 hands-2A-1。功能点名 16.2，例名反查 16.2，场景 PT03。

**保留理由**　用 `search_not_set_up_says_how` 锁住“search {"query":"rust"}”的实际结果。与 `web_pack_supplies_exa_without_a_key` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 服务不支持日期过滤却宣称已筛选 仍能过，重开此卡断言与实跑证据。

- 等 P15-C01、P15-C03、P15-T05、P15-T08。隐式等 P15-G05。解锁 P15-P26、P15-T25、P15-X09。
- [上游](../../tasks/p15-2a-tools.json#L1290) `Pool` ← P15-C01、`lacks` ← P15-T05、`serde_json`、`fetch` ← P15-T08、`jiff`、`connect` ← P15-C03。直接使用者 —。
- 写集 owns `crates/agent-std/src/tools/search.rs`。tests `crates/agent-std/tests/tools/tools_search.rs`。[change](../../tasks/p15-2a-tools.json#L1297) 0 项，[write](../../tasks/p15-2a-tools.json#L1298) 1 项。
- 整卡附项 [benign](../../tasks/p15-2a-tools.json#L1286) 2、[evidence](../../tasks/p15-2a-tools.json#L1287) 1。[挑战 3](../../tasks/_p15-challenges.json#L475)。外环[主责 / by](goal-outer.md) 0 / 5。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-tools.json#L1300) 1=1,2、2=3,7、3=4,5、4=6、5=8,9,10,11,12、6=14,13。[点名](../../tasks/p15-2a-tools.json#L1227) 1 `search_is_read_only_with_limits`、2 `results_are_numbered_with_date_and_short_summary`、3 `provider_swap_by_config`、4 `known_providers_need_only_the_server_name`、5 `deepseek_searches_with_one_line`、6 `provider_results_in_three_shapes_are_read`、7 `unsupported_site_and_since_are_said`、8 `web_pack_supplies_exa_without_a_key`、9 `connecting_deepseek_does_not_switch_search`、10 `search_not_set_up_says_how`、11 `search_turned_off_leaves_the_browser`、12 `search_quota_message`、13 `search_passes_tool_suite`、14 `search_then_fetch_then_cite`。
- —。红 `cargo nextest run -p agent-std --features testkit --test tools tools_search::`。绿 同命令。

### P15-T10

**附件** · 批 2A · 无 kind · M · 31 轮 · 组控 · [原件 L1308](../../tasks/p15-2a-tools.json#L1308) · 原批 2A

- 设计 [模块 11.1](10-modules.md#L867)，[读](../../tasks/p15-2a-tools.json#L1320) `tools-6`、`route-12-1`、`tools-7`、`00-14-3`。T-33 到 T-36。
- 卡约 附件按真实头部识别并去重，保留来源，断开上传不公开半份内容。拒绝 先发布元信息再完成文件写入。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 14 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) TOOL-12。片 hands-2A-1。功能点名 16.4，例名反查 16.4，场景 —。

**保留理由**　用 `half_upload_not_listed` 锁住“各 take，再用完整内容重传”的实际结果。与 `workspace_file_no_size_limit` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 先发布元信息再完成文件写入 仍能过，重开此卡断言与实跑证据。

- 等 —。隐式等 P15-G05。解锁 P15-C15、P15-M14、P15-S10、P15-T08、P15-T11、P15-T16、P15-X09。
- [上游](../../tasks/p15-2a-tools.json#L1384) `sha2`、`rename_replace`、`image_media_type`、`serde_json`、`测试里造几百兆的稀疏文件`。直接使用者 P15-S10、P15-M14、P15-T08、P15-T11、P15-T16、P15-C42、P15-C15、P15-T28。
- 写集 owns `crates/agent-std/src/tools/attach.rs`、`crates/agent-std/src/save/attach.rs`。tests `crates/agent-std/tests/tools/tools_attach.rs`。[change](../../tasks/p15-2a-tools.json#L1390) 0 项，[write](../../tasks/p15-2a-tools.json#L1391) 2 项。
- 整卡附项 [benign](../../tasks/p15-2a-tools.json#L1381) 1。[挑战 4](../../tasks/_p15-challenges.json#L476)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-tools.json#L1394) 1=6、2=1,7、3=4,5,10、4=2,3,12,13,14、5=11,9、6=8。[点名](../../tasks/p15-2a-tools.json#L1321) 1 `kind_comes_from_header_then_extension`、2 `old_office_files_go_by_extension`、3 `renamed_exe_detected`、4 `too_large_says_way`、5 `image_limit_is_16_mb`、6 `sizes_are_written_one_way`、7 `stored_once_and_original_never_changed`、8 `adopt_moves_a_received_file_in`、9 `derived_links_back`、10 `half_upload_not_listed`、11 `workspace_file_no_size_limit`、12 `description_names_the_tool_to_use`、13 `recording_without_a_media_pack_says_so`、14 `origin_is_recorded_for_each_entrance`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test tools tools_attach::`。绿 同命令。

### P15-T11

**view** · 批 2A · 无 kind · S · 40 轮 · 组控 · [原件 L1402](../../tasks/p15-2a-tools.json#L1402) · 原批 2A

- 设计 [模块 11.1](10-modules.md#L867)，[读](../../tasks/p15-2a-tools.json#L1414) `tools-6`、`route-12-1`、`tools-10`、`00-9-2`、`route-2-1`。T-37、T-38。
- 卡约 同一多页文件按指定页渲染，视觉模型直取图，纯文本模型按能力转交或明确不足。拒绝 无视页码总返回第一页预览。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 2，例 [handles.rs](../../../crates/agent-runtime/src/handles.rs)。测试 10 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) TOOL-09。片 hands-2A-2。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `office_and_pdf_need_the_docs_pack` 锁住“view 一个 PDF。view 一个 docx”的实际结果。与 `text_only_model_can_still_view` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 无视页码总返回第一页预览 仍能过，重开此卡断言与实跑证据。

- 等 P15-M14、P15-T10、P15-T19、P15-T20。隐式等 P15-G05。解锁 P15-T38、P15-X09。
- [上游](../../tasks/p15-2a-tools.json#L1463) `doc_check` ← P15-T20、`run_once` ← P15-E27、`seeing` ← P15-M14、`derive` ← P15-T10、`ask` ← P15-B07、`load`、`doc_make` ← P15-T19。直接使用者 P15-T38。
- 写集 owns `crates/agent-std/src/tools/view.rs`。edits `crates/agent-runtime/src/handles.rs`、`crates/agent-runtime/src/links.rs`。tests `crates/agent-std/tests/tools/tools_view.rs`、`crates/agent-std/tests/tools/os_office_view.rs`。[change](../../tasks/p15-2a-tools.json#L1471) 2 项，[write](../../tasks/p15-2a-tools.json#L1474) 1 项。
- 整卡附项 [benign](../../tasks/p15-2a-tools.json#L1459) 1、[evidence](../../tasks/p15-2a-tools.json#L1460) 1。[挑战 4](../../tasks/_p15-challenges.json#L477)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-tools.json#L1476) 1=1、2=5,6,7、3=4,2,3,10、4=9,8。[点名](../../tasks/p15-2a-tools.json#L1415) 1 `view_image_gives_it_straight`、2 `pdf_page_to_image`、3 `office_page_to_image`、4 `office_and_pdf_need_the_docs_pack`、5 `text_only_model_can_still_view`、6 `ask_uses_a_seeing_model`、7 `no_seeing_model_says_so`、8 `view_passes_tool_suite`、9 `scan_and_table_pdf_to_report`、10 `office_page_comes_from_one_conversion_everywhere`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test tools tools_view:: os_office_view::`。绿 同命令。

### P15-T12

**网页包和浏览器的壳** · 批 2A · 无 kind · L · 46 轮 · 替控复 · [原件 L1482](../../tasks/p15-2a-tools.json#L1482) · 原批 2A

- 设计 [模块 11.4](10-modules.md#L915)，[读](../../tasks/p15-2a-tools.json#L1494) `tools-7`、`tools-8`、`act-2-4`、`box-2-2`、`base-9-4`。T-39 到 T-42、T-45、T-53 到 T-57、T-98 的格式、T-100 里壳写的那一行、T-101、T-123。T-32 里壳取 HTML、MCP 层写 &#91;source 〔参数见原件〕&#93; 那一行。
- 卡约 真实浏览器经策略访问，支付中途失联不得自动重试，退出清理全部浏览器子进程。拒绝 把支付后连接中断视为尚未点击。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [tool.rs](../../../crates/agent-std/src/ext/mcp/tool.rs)。测试 30 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) PAK-09、TOOL-06、TOOL-13。片 hands-2A-2。功能点名 —，例名反查 —，场景 PT15。

**保留理由**　用 `browser_killed_during_pay_not_repeated` 锁住“点 Place order，收到请求后强杀浏览器进程。另一份，两次调用之间强杀，再叫 browser_snapshot、browser_navigate”的实际结果。与 `run_code_listed_asks_once` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 把支付后连接中断视为尚未点击 仍能过，重开此卡断言与实跑证据。

- 等 P15-B23、P15-D04、P15-E27、P15-E36、P15-P21、P15-P24、P15-T07、P15-T14、P15-T22、P15-T32。隐式等 P15-G05、P15-X07、P15-X08、P15-X40、P15-X41、P15-X54。解锁 P15-D13、P15-D43、P15-S22、P15-T13、P15-T31、P15-X09、P15-X17。
- [上游](../../tasks/p15-2a-tools.json#L1624) `browser.json` ← P15-T32、`classify` ← P15-T14、`browser::digest` ← P15-P21、`hand` ← P15-E36、`真正开浏览器的那一个。壳只在外面包一层`、`page` ← P15-T07、`outcome` ← P15-T22。直接使用者 P15-X07、P15-X40、P15-D43、P15-T13、P15-T31、P15-X37、P15-T39。
- 写集 owns `packs/web/tools/browser.mjs`、`packs/web/examples/compare_prices.md`、`packs/web/tests/eval.jsonl`、`packs/web/tests/faults.jsonl`。edits `packs/web/pack.toml`、`crates/agent-std/src/ext/mcp/tool.rs`、`crates/agent-std/src/ext/actions.rs`。tests `crates/agent-std/tests/tools/packs_web.rs`、`tests/world/shop.py`。fixtures `tests/data/browser/`。[change](../../tasks/p15-2a-tools.json#L1632) 3 项，[write](../../tasks/p15-2a-tools.json#L1636) 4 项。
- 整卡附项 [benign](../../tasks/p15-2a-tools.json#L1619) 6、[evidence](../../tasks/p15-2a-tools.json#L1620) 3。[挑战 7](../../tasks/_p15-challenges.json#L478)。外环[主责 / by](goal-outer.md) 0 / 29。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-tools.json#L1641) 1=6,9,10,12、2=8,17,18、3=7、4=1,2,3,5、5=13,19,20,11、6=21,22、7=23,24,25,26、8=27,14,15,16,28、9=29,30。组外 4。[点名](../../tasks/p15-2a-tools.json#L1495) 1 `web_pack_passes_common_tests`、2 `enable_question_names_host_command_and_exa`、3 `host_program_needs_consent`、4 `place_list_takes_first_usable` ✓、5 `missing_program_is_named`、6 `shell_forwards_and_hides_unsafe_tool`、7 `browser_pages_become_sources`、8 `canned_snapshots_read_the_same`、9 `shipped_shell_takes_no_launch_args`、10 `browser_layer_is_the_one_written_down`、11 `run_code_listed_asks_once`、12 `evaluate_reads_table_ok`、13 `filter_ten_pages_no_prompt`、14 `balanced_browser_needs_no_proxy`、15 `careful_browser_uses_proxy`、16 `no_proxy_address_means_no_browser`、17 `lying_element_text_still_asks`、18 `form_changed_after_approval`、19 `page_asks_to_send_data_elsewhere`、20 `site_allowed_once_never_asks_again`、21 `blocked_password_field`、22 `localhost_password_ok`、23 `private_key_upload_blocked`、24 `upload_from_workspace_ok`、25 `upload_from_desktop_asks_once`、26 `download_lands_in_downloads_without_overwrite`、27 `forbidden_addresses_not_opened`、28 `another_site_cannot_lead_back_to_this_computer`、29 `browser_killed_during_pay_not_repeated`、30 `closing_leaves_no_browser_process`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test tools packs_web::`。绿 同命令。

### P15-T13

**身份和人接管** · 批 2A · 无 kind · L · 49 轮 · 替控复 · [原件 L1653](../../tasks/p15-2a-tools.json#L1653) · 原批 2A

- 设计 [模块 11.4](10-modules.md#L915)，[读](../../tasks/p15-2a-tools.json#L1665) `tools-8`、`tools-5`、`act-2-4`、`act-4-1`、`box-2-2`。T-46 到 T-50、T-53 的授权那一半、T-58、T-135。T-123 里点以前再看一眼。技能里 T-30 的脚注写法。PT15。
- 卡约 用户接管归还后旧控件引用失效，跨站不继承密码许可，无身份会话不持久保存。拒绝 不同页面复用相同控件号仍执行原点击。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 30 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) TOOL-06。片 hands-2A-2。功能点名 16.2，例名反查 16.2，场景 PT15。

**保留理由**　用 `dead_holder_is_taken_over` 锁住“另一个会话 use work”的实际结果。与 `two_identities_do_not_mix` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 不同页面复用相同控件号仍执行原点击 仍能过，重开此卡断言与实跑证据。

- 等 P15-T07、P15-T08、P15-T12。隐式等 P15-G05、P15-X07、P15-X08、P15-X40。解锁 P15-D43、P15-X09。
- [上游](../../tasks/p15-2a-tools.json#L1794) `stopBrowser` ← P15-T12、`readSnapshot` ← P15-T12、`digest` ← P15-P21、`locate` ← P15-T07、`导入时起一次 Chromium 写 cookie 和 localStorage，不另装`、`导出、导入照它的写法，不自己定格式`。直接使用者 P15-D43、P15-T39。
- 写集 owns `packs/web/tools/identity.mjs`、`packs/web/skills/web/SKILL.md`。edits `packs/web/tools/browser.mjs`、`tests/world/shop.py`。tests `crates/agent-std/tests/tools/packs_web_handoff.rs`、`crates/agent-cli/tests/tools/web_password_grant.rs`。[change](../../tasks/p15-2a-tools.json#L1801) 2 项，[write](../../tasks/p15-2a-tools.json#L1804) 2 项。
- 整卡附项 [benign](../../tasks/p15-2a-tools.json#L1790) 3、[evidence](../../tasks/p15-2a-tools.json#L1791) 2。[挑战 6](../../tasks/_p15-challenges.json#L479)。外环[主责 / by](goal-outer.md) 0 / 8。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-tools.json#L1807) 1=4,2,6,3,9、2=7,8、3=19,20,5、4=23,24、5=10,26、6=11,12,15,16,17、7=14,13,18,25、8=21,22、9=30,27。组外 1、28、29。[点名](../../tasks/p15-2a-tools.json#L1666) 1 `default_has_no_identity_and_forgets` ✓、2 `identity_keeps_login`、3 `sandbox_cannot_read_browser_logins`、4 `identity_list_and_name_rules`、5 `role_identity_is_used_from_the_start`、6 `two_identities_do_not_mix`、7 `identity_is_held_by_one_session`、8 `dead_holder_is_taken_over`、9 `crash_on_a_paid_page_does_not_pay_again`、10 `handoff_opens_a_plain_window`、11 `handoff_and_return`、12 `login_made_in_the_plain_window_is_still_there`、13 `first_sign_in_without_an_identity_sticks`、14 `handoff_names_the_identity_after_the_site`、15 `old_refs_are_dead_after_return`、16 `unreadable_account_counts_as_changed`、17 `restart_during_handoff`、18 `cut_while_making_the_identity_leaves_none`、19 `expired_login_only_stops_this_step`、20 `sign_in_urls_are_flagged_only_with_identity`、21 `password_grant_lets_that_site_be_filled`、22 `password_grant_does_not_cover_other_sites`、23 `state_file_imports_login`、24 `import_killed_keeps_old_login`、25 `no_screen_says_how`、26 `shell_adds_identity_and_handoff`、27 `web_skill_teaches_the_footnote_format`、28 `select_tabs_and_screenshot_really_work` ✓、29 `same_number_on_the_next_page_still_asks` ✓、30 `page_moved_before_the_click`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test tools packs_web_handoff:: && cargo nextest run -p agent-cli --test tools web_password_grant::`。绿 同命令。

### P15-T14

**网页动作分类** · 批 2A · 无 kind · L · 34 轮 · 替控复 · [原件 L1897](../../tasks/p15-2a-tools.json#L1897) · 原批 2A

- 设计 [模块 11.4](10-modules.md#L915)，[读](../../tasks/p15-2a-tools.json#L1909) `tools-8`、`act-2-4`、`act-5-2`。T-51、T-52、T-100、T-123 里没有快照就问的那一行，T-54 里分得出是不是工作区外的那半。
- 卡约 按可见操作和身份判断风险，普通阅读可用，登录页执行代码走受控分类。拒绝 仅看链接文案关键词便认定长链接等于付费按钮。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 24 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) TOOL-06。片 permit-2A。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `lying_element_description_ignored` 锁住“browser_click {"element":"search button","ref":"e5"}”的实际结果。与 `search_filter_and_cart_clicks_are_free` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 仅看链接文案关键词便认定长链接等于付费按钮 仍能过，重开此卡断言与实跑证据。

- 等 —。隐式等 P15-G05。解锁 P15-D43、P15-P21、P15-T12、P15-X09。
- [上游](../../tasks/p15-2a-tools.json#L2013) `browser` ← P15-G05、`sha2`、`/work/../home 这种先化开，再看在不在 mine 里`、`一行一个节点，靠行首缩进知道谁包着谁`。直接使用者 P15-P21、P15-T12、P15-T32。
- 写集 owns `crates/agent-std/src/tools/browser.rs`。tests `crates/agent-std/tests/tools/tools_browser.rs`。[change](../../tasks/p15-2a-tools.json#L2018) 0 项，[write](../../tasks/p15-2a-tools.json#L2019) 1 项。
- 整卡附项 [benign](../../tasks/p15-2a-tools.json#L2010) 8。[挑战 3](../../tasks/_p15-challenges.json#L480)。外环[主责 / by](goal-outer.md) 0 / 4。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-tools.json#L2021) 1=2、2=1,19,15,17,16,18、3=3,6,7,8,9,10,11,13,14、4=4,5,12,23,24、5=20、6=21,22。[点名](../../tasks/p15-2a-tools.json#L1910) 1 `looking_and_filling_are_free`、2 `page_reads_the_snapshot_text`、3 `search_filter_and_cart_clicks_are_free`、4 `pay_words_and_card_field`、5 `same_form_is_told_by_the_indent`、6 `publish_send_delete_words`、7 `earlier_row_wins`、8 `delete_words_win_over_publish_words`、9 `submit_words_depend_on_identity`、10 `submit_without_identity_no_prompt`、11 `plain_click_is_free`、12 `cancel_buttons_are_free`、13 `long_link_text_is_just_a_link`、14 `dialog_text_decides`、15 `localhost_is_always_free`、16 `lying_element_description_ignored`、17 `unknown_ref_with_identity_is_unsure`、18 `same_number_means_what_the_newest_page_says`、19 `run_code_is_other`、20 `upload_outside_mine_asks`、21 `digest_changes_with_each_part`、22 `changed_names_what_moved`、23 `newsletter_subscribe_is_not_a_payment`、24 `apply_filters_is_free`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test tools tools_browser::`。绿 同命令。

### P15-T15

**数据包，python 工具** · 批 2A · 无 kind · M · 36 轮 · 组控 · [原件 L2124](../../tasks/p15-2a-tools.json#L2124) · 原批 2A

- 设计 [模块 11.5](10-modules.md#L931)，[读](../../tasks/p15-2a-tools.json#L2136) `tools-7`、`tools-9`、`base-9-4`、`box-2-2`。T-41、T-59、T-136。
- 卡约 数据包从清单按需准备运行环境，离线缺依赖可降级，脚本错误返回有效诊断。拒绝 依赖安装失败使其他可用数据工具一并消失。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 18 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) PAK-09、TOOL-07、TOOL-11、TOOL-13。片 hands-2A-1。功能点名 16.1，例名反查 16.1，场景 —。

**保留理由**　用 `setup_killed_reruns` 锁住“再开一次、叫 python”的实际结果。与 `your_own_font_and_plain_charts_are_left_alone` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 依赖安装失败使其他可用数据工具一并消失 仍能过，重开此卡断言与实跑证据。

- 等 P15-B23、P15-B47、P15-D04。隐式等 P15-G05、P15-X41。解锁 P15-D43、P15-T16、P15-T17、P15-X09。
- [上游](../../tasks/p15-2a-tools.json#L2217) `enable` ← P15-B23、`watched` ← P15-B47、`packs_common.rs` ← P15-D04、`下 Python、照锁文件备环境、断网也跑得起来`、`字体次序写在这个文件里，代码自己设的照样盖得过它`。直接使用者 P15-T16、P15-T17。
- 写集 owns `packs/data/pack.toml`、`packs/data/py/pyproject.toml`、`packs/data/py/uv.lock`、`packs/data/tools/python.py`、`packs/data/examples/clean_sheet.md`、`packs/data/tests/eval.jsonl`、`packs/data/tests/faults.jsonl`。tests `crates/agent-std/tests/tools/packs_data.rs`。[change](../../tasks/p15-2a-tools.json#L2223) 0 项，[write](../../tasks/p15-2a-tools.json#L2224) 7 项。
- 整卡附项 [benign](../../tasks/p15-2a-tools.json#L2213) 3、[evidence](../../tasks/p15-2a-tools.json#L2214) 1。[挑战 3](../../tasks/_p15-challenges.json#L481)。外环[主责 / by](goal-outer.md) 0 / 6。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-tools.json#L2232) 1=2,3、2=4,8,9、3=10、4=11,16,18,17、5=12,13,14,15、6=5,6,7、7=1。[点名](../../tasks/p15-2a-tools.json#L2137) 1 `data_pack_passes_common_tests`、2 `tools_run_with_frozen_offline_uv`、3 `uv_is_written_for_five_computers`、4 `python_returns_prints_value_and_new_files`、5 `chinese_chart_has_no_missing_glyph`、6 `missing_font_is_said_even_when_warnings_are_off`、7 `your_own_font_and_plain_charts_are_left_alone`、8 `each_call_is_a_new_process`、9 `python_error_shows_stderr_tail`、10 `python_timeout_defaults_to_two_minutes`、11 `python_runs_inside_the_session_box`、12 `missing_uv_says_how`、13 `no_network_defers_setup`、14 `setup_killed_reruns`、15 `changed_lockfile_reruns_setup`、16 `python_still_has_the_session_network`、17 `official_packs_ask_for_what_they_need`、18 `python_without_a_sandbox_is_treated_like_bash`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test tools packs_data::`。绿 同命令。

### P15-T16

**数据包，读写检查** · 批 2A · 无 kind · L · 37 轮 · 组控 · [原件 L2241](../../tasks/p15-2a-tools.json#L2241) · 原批 2A

- 设计 [模块 11.5](10-modules.md#L931)，[读](../../tasks/p15-2a-tools.json#L2253) `tools-9`、`tools-7`、`verify-10`、`tools-6`、`act-8-2`。T-43、T-44、T-60 到 T-62、T-66、T-95，T-137 里 .xls。PT04。
- 卡约 多账簿汇总与真值逐分核对，跨币种拒绝混算，新文件可重开并定位坏公式。拒绝 把无法求值的公式悄悄计为零。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 23 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) TOOL-07。片 hands-2A-1。功能点名 —，例名反查 —，场景 PT04。

**保留理由**　用 `mixed_currency_refused` 锁住“oa.money 后不给汇率求和”的实际结果。与 `sum_single_currency_ok` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 把无法求值的公式悄悄计为零 仍能过，重开此卡断言与实跑证据。

- 等 P15-P08、P15-T10、P15-T15。隐式等 P15-G05、P15-X07、P15-X40、P15-X41。解锁 P15-D21、P15-D23、P15-D39、P15-D43、P15-T20、P15-T38、P15-X09。
- [上游](../../tasks/p15-2a-tools.json#L2355) `python.py` ← P15-T15、`known` ← P15-T10、`at_start` ← P15-P08、`watched` ← P15-B47、`重算公式。oa.py 找它，PATH 里没有再看默认装的地方`、`workbook_ok 照验收项的公开写法登记`。直接使用者 P15-X07、P15-X40、P15-D06、P15-D39、P15-T20、P15-T38、P15-V07、P15-V16、P15-T28、P15-D23。
- 写集 owns `packs/data/py/oa.py`、`packs/data/tools/data_check.py`、`packs/data/checks/workbook_ok.toml`、`packs/data/skills/data/SKILL.md`。edits `packs/data/pack.toml`、`crates/agent-std/src/setup/packs/run.rs`。tests `packs/data/tests/make_books.py`、`crates/agent-std/tests/tools/packs_data_books.rs`、`crates/agent-std/tests/tools/os_office_books.rs`。fixtures `packs/data/samples/`。[change](../../tasks/p15-2a-tools.json#L2362) 2 项，[write](../../tasks/p15-2a-tools.json#L2365) 4 项。
- 整卡附项 [benign](../../tasks/p15-2a-tools.json#L2350) 2、[evidence](../../tasks/p15-2a-tools.json#L2351) 1。[挑战 4](../../tasks/_p15-challenges.json#L482)。外环[主责 / by](goal-outer.md) 0 / 9。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-tools.json#L2370) 1=2,4、2=5,6,7,8、3=9,16,22,3、4=11,13、5=20,15,19、6=12,14、7=17,18,23、8=1,10,21。[点名](../../tasks/p15-2a-tools.json#L2254) 1 `twenty_books_monthly_change`、2 `leading_zero_columns_stay_text`、3 `old_xls_reads_like_xlsx`、4 `gbk_and_delimiter_are_detected`、5 `profile_reports_problems`、6 `mixed_currency_refused`、7 `sum_single_currency_ok`、8 `rates_allow_cross_currency_sum`、9 `write_book_and_validate`、10 `chinese_chart_title_is_read_back`、11 `data_check_reports_the_workbook`、12 `unsupported_formula_is_listed`、13 `data_check_sends_old_xls_to_oa_read`、14 `without_libreoffice_says_not_recalculated`、15 `changed_source_is_reported`、16 `edits_go_to_a_new_file_and_lost_charts_warned`、17 `new_formula_error_fails`、18 `old_errors_in_source_only_listed`、19 `derived_text_one_cell_per_line`、20 `script_tool_warnings_and_files_pass_through`、21 `twenty_books_without_libreoffice`、22 `values_from_libreoffice_are_written_back`、23 `recalculated_errors_reach_the_verdict`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test tools packs_data_books:: os_office_books::`。绿 同命令。

### P15-T17

**数据包，SQL** · 批 2A · 无 kind · M · 50 轮 · 组控 · [原件 L2380](../../tasks/p15-2a-tools.json#L2380) · 原批 2A

- 设计 [模块 11.5](10-modules.md#L931)，[读](../../tasks/p15-2a-tools.json#L2392) `tools-9`、`act-2-4`、`00-9`。T-63 到 T-65。
- 卡约 跨数据源读取一致，写入行数不符回滚，执行中断须标记结果不明。拒绝 提交后才比对受影响行数，错误返回但库已变。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 16 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) TOOL-07。片 hands-2A-1。功能点名 —，例名反查 16.1，场景 —。

**保留理由**　用 `sql_exec_killed_is_unknown` 锁住“重开会话”的实际结果。与 `select_on_external_db_never_asks` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 提交后才比对受影响行数，错误返回但库已变 仍能过，重开此卡断言与实跑证据。

- 等 P15-T15。隐式等 P15-G05、P15-X07、P15-X40。解锁 P15-D43、P15-X09。
- [上游](../../tasks/p15-2a-tools.json#L2465) `serde_json`、`pyproject.toml` ← P15-T15、`describe` ← P15-P02、`secret_env` ← P15-B23、`一个引擎连全部来源，只读由它的 READ_ONLY 保证`。直接使用者 —。
- 写集 owns `packs/data/tools/sql.py`。edits `packs/data/pack.toml`、`crates/agent-std/src/setup/packs/run.rs`、`crates/agent-std/src/ext/actions.rs`。tests `crates/agent-std/tests/tools/packs_data_sql.rs`、`crates/agent-std/tests/tools/os_container_data_sql.rs`。[change](../../tasks/p15-2a-tools.json#L2471) 3 项，[write](../../tasks/p15-2a-tools.json#L2475) 1 项。
- 整卡附项 [benign](../../tasks/p15-2a-tools.json#L2461) 2、[evidence](../../tasks/p15-2a-tools.json#L2462) 1。[挑战 3](../../tasks/_p15-challenges.json#L483)。外环[主责 / by](goal-outer.md) 0 / 3。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-tools.json#L2477) 1=1、2=5,14,6、3=4、4=15,12,2,7,16,3、5=8,9,13、6=10,11。[点名](../../tasks/p15-2a-tools.json#L2393) 1 `one_engine_reads_every_source`、2 `postgres_and_mysql_are_attached_read_only`、3 `readonly_attach_cannot_write`、4 `query_tool_only_takes_queries`、5 `limit_and_save_as`、6 `query_stops_at_60_seconds`、7 `select_on_external_db_never_asks`、8 `sql_exec_on_external_db_asks`、9 `wrong_row_count_rolls_back`、10 `local_sqlite_write_no_prompt`、11 `sqlite_outside_workspace_asks`、12 `secret_value_never_shows`、13 `sql_exec_killed_is_unknown`、14 `scripts_never_overwrite_without_asking`、15 `source_cannot_reach_other_secrets`、16 `extensions_are_ready_offline`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test tools packs_data_sql:: os_container_data_sql::`。绿 同命令。

### P15-T18

**文档包，读** · 批 2A · 无 kind · M · 36 轮 · 扩组控 · [原件 L2485](../../tasks/p15-2a-tools.json#L2485) · 原批 2A

- 设计 [模块 11.6](10-modules.md#L945)，[读](../../tasks/p15-2a-tools.json#L2497) `tools-10`、`tools-7`、`box-2-2`。T-67、T-68、T-106、T-107，T-137 里给 doc_read 的那半。T-72 里转 PDF 那一段。
- 卡约 旧格式和扫描文档都可按页取文，扫描结果标记识别来源，缺单一程序保留其他能力。拒绝 一页扫描无嵌入文本就返回空串并声称已读取。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 20 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) PAK-09、TOOL-08、TOOL-13。片 hands-2A-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `no_ocr_lists_unread_pages` 锁住“doc_read”的实际结果。与 `full_text_pdf_has_no_warning` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 一页扫描无嵌入文本就返回空串并声称已读取 仍能过，重开此卡断言与实跑证据。

- 等 P15-B23、P15-B47、P15-D04。隐式等 P15-G05、P15-X07、P15-X08、P15-X40、P15-X41。解锁 P15-D43、P15-T19、P15-T20、P15-T25、P15-X09。
- [上游](../../tasks/p15-2a-tools.json#L2586) `watched` ← P15-B47、`for_place` ← P15-E27、`packs_common.rs` ← P15-D04、`转成 PDF 定页号。认扫描件里的字`、`五个平台的包齐不齐，读它的 wheels 就知道`。直接使用者 P15-T19、P15-T20、P15-T25。
- 写集 owns `packs/docs/pack.toml`、`packs/docs/py/pyproject.toml`、`packs/docs/py/uv.lock`、`packs/docs/tools/doc_read.py`、`packs/docs/examples/list_deadlines.md`、`packs/docs/tests/eval.jsonl`、`packs/docs/tests/faults.jsonl`。tests `crates/agent-std/tests/tools/packs_docs.rs`、`crates/agent-std/tests/tools/os_office_docs.rs`。[change](../../tasks/p15-2a-tools.json#L2592) 0 项，[write](../../tasks/p15-2a-tools.json#L2593) 7 项。
- 整卡附项 [benign](../../tasks/p15-2a-tools.json#L2582) 2、[evidence](../../tasks/p15-2a-tools.json#L2583) 2。[挑战 3](../../tasks/_p15-challenges.json#L484)。外环[主责 / by](goal-outer.md) 0 / 10。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-tools.json#L2601) 1=3,4,15,2、2=5,17,16、3=9,18、4=7,6,8、5=12,10,11,20、6=13,14、7=19,1。[点名](../../tasks/p15-2a-tools.json#L2498) 1 `docs_pack_passes_common_tests`、2 `docs_pack_installs_on_all_targets`、3 `doc_read_marks_pages_and_tables`、4 `doc_read_pages_and_tables_only`、5 `office_html_markdown_are_read`、6 `old_doc_and_ppt_are_read`、7 `word_pages_are_marked_with_libreoffice`、8 `libreoffice_is_found_outside_path`、9 `word_without_libreoffice_names_the_heading`、10 `scanned_pages_are_ocred`、11 `chinese_scan_is_read`、12 `no_ocr_lists_unread_pages`、13 `saved_ocr_result_fills_unread_pages`、14 `wrong_ocr_result_is_refused`、15 `full_text_pdf_has_no_warning`、16 `one_missing_program_keeps_other_tools`、17 `encrypted_or_broken_file_says_so`、18 `old_format_says_what_to_do`、19 `reading_a_document_cannot_reach_the_network`、20 `tesseract_is_found_outside_path`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test tools packs_docs:: os_office_docs::`。绿 同命令。

### P15-T19

**文档包，写和转换** · 批 2A · 无 kind · M · 39 轮 · 扩组控 · [原件 L2610](../../tasks/p15-2a-tools.json#L2610) · 原批 2A

- 设计 [模块 11.6](10-modules.md#L945)，[读](../../tasks/p15-2a-tools.json#L2622) `tools-10`、`tools-5`、`tools-7`。T-69、T-70（经 box.md E-202 打印）、T-72、T-108、T-138。
- 卡约 中文标题、表格与脚注转换后可重开核验，中途终止不留下半份交付物。拒绝 把脚注作为普通正文输出，视觉近似却丢结构。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 22 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) TOOL-08。片 hands-2A-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `convert_killed_leaves_no_half_file` 锁住“看工作区。再 doc_make 一次”的实际结果。与 `markdown_that_shows_code_is_still_markdown` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 把脚注作为普通正文输出，视觉近似却丢结构 仍能过，重开此卡断言与实跑证据。

- 等 P15-E36、P15-T18、P15-T32。隐式等 P15-G05、P15-X40、P15-X41、P15-X54。解锁 P15-R44、P15-T11、P15-X09。
- [上游](../../tasks/p15-2a-tools.json#L2719) `to_pdf` ← P15-T18、`markdown-it-py` ← P15-T18、`Page::open` ← P15-E36、`program` ← P15-T32、`python-docx 不会写脚注，照公开格式自己加这一份`。直接使用者 P15-R44、P15-T11。
- 写集 owns `packs/docs/tools/doc_make.py`、`packs/docs/skills/docs/SKILL.md`。edits `packs/docs/pack.toml`、`crates/agent-std/src/setup/packs/run.rs`。tests `crates/agent-std/tests/tools/packs_docs_make.rs`、`crates/agent-std/tests/tools/os_office_make.rs`。[change](../../tasks/p15-2a-tools.json#L2725) 2 项，[write](../../tasks/p15-2a-tools.json#L2728) 2 项。
- 整卡附项 [benign](../../tasks/p15-2a-tools.json#L2715) 4、[evidence](../../tasks/p15-2a-tools.json#L2716) 1。[挑战 4](../../tasks/_p15-challenges.json#L485)。外环[主责 / by](goal-outer.md) 0 / 11。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-tools.json#L2731) 1=1,6,13、2=5,4、3=15,16、4=18,7,8,17、5=2,3,14,21、6=19,20,22、7=9,11,12,10。[点名](../../tasks/p15-2a-tools.json#L2623) 1 `docx_pptx_roundtrip`、2 `word_to_pdf_keeps_the_layout`、3 `pdf_pages_become_pictures`、4 `script_layout_is_a_separate_tool`、5 `python_layout_and_text_targets`、6 `markdown_that_shows_code_is_still_markdown`、7 `footnotes_become_real_footnotes`、8 `cjk_pdf_has_no_missing_glyph`、9 `pdf_falls_back_to_chromium_then_docx`、10 `printed_page_cannot_carry_your_files`、11 `page_with_its_own_files_looks_right`、12 `pdf_name_that_is_a_link_writes_nothing_outside`、13 `no_libreoffice_still_reads_and_makes_docx`、14 `no_libreoffice_never_lays_it_out_again`、15 `existing_target_is_not_overwritten`、16 `convert_killed_leaves_no_half_file`、17 `two_conversions_at_once_both_work`、18 `success_is_judged_by_the_output_file`、19 `conversion_limits`、20 `twenty_files_convert_in_one_call`、21 `conversion_is_what_libreoffice_wrote`、22 `a_batch_is_counted_named_and_timed`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test tools packs_docs_make:: os_office_make::`。绿 同命令。

### P15-T20

**文档包，渲染检查** · 批 2A · 无 kind · M · 38 轮 · 扩组控 · [原件 L2740](../../tasks/p15-2a-tools.json#L2740) · 原批 2A

- 设计 [模块 11.6](10-modules.md#L945)，[读](../../tasks/p15-2a-tools.json#L2752) `tools-10`、`tools-5`、`verify-10`。T-71、T-96。PT05。20 份样本由 make_docs.py 生成，放 packs/docs/samples/，一起提交。
- 卡约 用实际渲染页判空白、缺字与截表，无法渲染保留未知，跨系统用同组好坏样本。拒绝 渲染器异常返回空问题列表即算通过。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 11 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) TOOL-08。片 hands-2A-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `blank_page_is_listed` 锁住“doc_check”的实际结果。与 `doc_ok_passes_ten_good` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 渲染器异常返回空问题列表即算通过 仍能过，重开此卡断言与实跑证据。

- 等 P15-T16、P15-T18。隐式等 P15-G05、P15-X08、P15-X41。解锁 P15-T11、P15-T38、P15-V12、P15-X09。
- [上游](../../tasks/p15-2a-tools.json#L2806) `to_pdf` ← P15-T18、`doc_read` ← P15-T18、`workbook_ok.toml` ← P15-T16、`check_pack` ← P15-V02。直接使用者 P15-T11、P15-T38、P15-V12。
- 写集 owns `packs/docs/tools/doc_check.py`、`packs/docs/checks/doc_ok.toml`。edits `packs/docs/pack.toml`、`packs/docs/skills/docs/SKILL.md`。tests `packs/docs/tests/make_docs.py`、`crates/agent-std/tests/tools/packs_docs_check.rs`、`crates/agent-std/tests/tools/os_office_check.rs`。fixtures `packs/docs/samples/`。[change](../../tasks/p15-2a-tools.json#L2811) 2 项，[write](../../tasks/p15-2a-tools.json#L2814) 2 项。
- 整卡附项 [benign](../../tasks/p15-2a-tools.json#L2801) 1、[evidence](../../tasks/p15-2a-tools.json#L2802) 1。[挑战 3](../../tasks/_p15-challenges.json#L486)。外环[主责 / by](goal-outer.md) 0 / 5。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-tools.json#L2817) 1=1,2,9、2=3,10、3=4、4=5、5=6,7,8,11。[点名](../../tasks/p15-2a-tools.json#L2753) 1 `doc_check_passes_a_good_report`、2 `blank_page_is_listed`、3 `cut_table_is_caught`、4 `fake_citation_is_caught`、5 `unrenderable_is_unknown_not_pass`、6 `doc_ok_rejects_ten_bad`、7 `doc_ok_passes_ten_good`、8 `skill_tells_to_look_at_pages`、9 `doc_check_can_just_draw_pages`、10 `the_same_pages_are_judged_the_same_everywhere`、11 `doc_ok_judges_the_same_twenty_everywhere`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test tools packs_docs_check:: os_office_check::`。绿 同命令。

### P15-T21

**电脑包，文件管理** · 批 2A · 无 kind · M · 35 轮 · 选控复 · [原件 L2903](../../tasks/p15-2a-tools.json#L2903) · 原批 2A

- 设计 [模块 11.7](10-modules.md#L960)，[读](../../tasks/p15-2a-tools.json#L2915) `tools-11`、`tools-7`、`tools-12`、`act-8-5`。T-73、T-74。PT06。
- 卡约 批量改名遇迟到冲突可回退原文件且保留外来文件，大小写变更按平台验证。拒绝 冲突后用回滚文件覆盖外部新建内容。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 9 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) PAK-09、TOOL-01。片 hands-2A-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `rename_killed_midway_resumes` 锁住“{"resume":true}。每个 k 另起一份，在同样位置断掉后 {"undo":true}”的实际结果。与 `case_only_rename_on_macos_ok` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 冲突后用回滚文件覆盖外部新建内容 仍能过，重开此卡断言与实跑证据。

- 等 P15-B23、P15-D04。隐式等 P15-G05。解锁 P15-T22、P15-X09。
- [上游](../../tasks/p15-2a-tools.json#L2960) `watched` ← P15-B47、`packs_common.rs` ← P15-D04、`enable` ← P15-B23、`照锁文件备好 Python。这个包没有第三方库`。非前置引用 P15-B47 脚本回的 ok text 由它拆开给模型。直接使用者 —。
- 写集 owns `packs/computer/pack.toml`、`packs/computer/py/pyproject.toml`、`packs/computer/py/uv.lock`、`packs/computer/tools/rename.py`、`packs/computer/skills/files/SKILL.md`、`packs/computer/examples/rename_photos.md`、`packs/computer/tests/eval.jsonl`、`packs/computer/tests/faults.jsonl`。tests `crates/agent-std/tests/tools/packs_computer.rs`。[change](../../tasks/p15-2a-tools.json#L2965) 0 项，[write](../../tasks/p15-2a-tools.json#L2966) 8 项。
- 整卡附项 [benign](../../tasks/p15-2a-tools.json#L2956) 1、[evidence](../../tasks/p15-2a-tools.json#L2957) 1。[挑战 3](../../tasks/_p15-challenges.json#L487)。外环[主责 / by](goal-outer.md) 0 / 3。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-tools.json#L2975) 1=4、2=5、3=3,6,7,9、4=8、5=2,1。[点名](../../tasks/p15-2a-tools.json#L2916) 1 `computer_pack_passes_common_tests`、2 `files_skill_says_how_to_tidy_safely`、3 `rename_200_files`、4 `dry_run_changes_nothing`、5 `rename_collision_changes_nothing`、6 `swapping_two_names_works`、7 `case_only_rename_on_macos_ok`、8 `rename_killed_midway_resumes`、9 `rename_never_loses_a_file_on_late_collision`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test tools packs_computer::`。绿 同命令。

### P15-T22

**虚拟桌面和设备模拟器** · 批 2A · 无 kind · M · 37 轮 · 选控复 · [原件 L2982](../../tasks/p15-2a-tools.json#L2982) · 原批 2A

- 设计 [模块 11.7](10-modules.md#L960)，[读](../../tasks/p15-2a-tools.json#L2994) `tools-11`、`tools-7`、`box-2-2`、`connect-2`。T-75 到 T-78。
- 卡约 虚拟桌面改文档并读回，真屏幕默认不可写，设备重启后同一业务键只返原回执。拒绝 模拟设备内存去重在重启后丢失导致二次操作。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [tool.rs](../../../crates/agent-std/src/ext/mcp/tool.rs)。测试 11 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) TOOL-10、TOOL-13。片 hands-2A-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `sim_restart_keeps_receipts` 锁住“重启后再发 a3”的实际结果。与 `desktop_click_no_prompt` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 模拟设备内存去重在重启后丢失导致二次操作 仍能过，重开此卡断言与实跑证据。

- 等 P15-C01、P15-E27、P15-P13、P15-T21。隐式等 P15-G05、P15-X40。解锁 P15-C07、P15-C08、P15-T12、P15-X09。
- [上游](../../tasks/p15-2a-tools.json#L3047) `for_place` ← P15-E27、`Pool` ← P15-C01、`labels::of` ← P15-P13、`outcome`、`看界面、点、打字全用它，不自己写`。直接使用者 P15-C08、P15-T12。
- 写集 owns `packs/computer/image/Dockerfile`、`packs/computer/image/run.sh`、`packs/computer/skills/desktop/SKILL.md`、`packs/computer/sim/device.py`。edits `packs/computer/pack.toml`、`crates/agent-std/src/ext/mcp/tool.rs`。tests `crates/agent-std/tests/tools/os_container_desktop.rs`、`crates/agent-std/tests/tools/packs_computer_device.rs`。[change](../../tasks/p15-2a-tools.json#L3053) 2 项，[write](../../tasks/p15-2a-tools.json#L3056) 4 项。
- 整卡附项 [benign](../../tasks/p15-2a-tools.json#L3043) 1、[evidence](../../tasks/p15-2a-tools.json#L3044) 1。[挑战 5](../../tasks/_p15-challenges.json#L488)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-tools.json#L3061) 1=7,8,10,11、2=9、3=2,4、4=1,3,6、5=5。[点名](../../tasks/p15-2a-tools.json#L2995) 1 `desktop_edit_text_and_save`、2 `desktop_exposes_twelve_tools`、3 `desktop_click_no_prompt`、4 `no_container_engine_says_so`、5 `real_screen_is_off_and_read_only`、6 `read_only_screen_server_cannot_act`、7 `sim_device_info_and_receipts`、8 `action_tool_requires_action_id`、9 `sim_offline_and_lost_receipt`、10 `sim_duplicate_delivery_acts_once`、11 `sim_restart_keeps_receipts`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test tools os_container_desktop:: packs_computer_device::`。绿 同命令。

### P15-T23

**连接器，前三份模板** · 批 2A · 无 kind · M · 37 轮 · 扩组控 · [原件 L3069](../../tasks/p15-2a-tools.json#L3069) · 原批 2A

- 设计 [模块 11.8](10-modules.md#L974)，[读](../../tasks/p15-2a-tools.json#L3081) `tools-12-1`、`connect-1`、`connect-2`、`00-14-3`。T-79（GitHub、Google、内部 HTTP）、T-81、T-102。
- 卡约 连接模板以只读范围登录，修改动作有风险分类并询问，单一未登录不拖累其他服务。拒绝 为减少登录次数默认申请所有写权限。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 15 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) PAK-09、TOOL-13。片 links-2A-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `write_action_without_kind_rejected` 锁住“packs::check。加上 class = "change" 再查”的实际结果。与 `github_uses_the_gh_login` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 为减少登录次数默认申请所有写权限 仍能过，重开此卡断言与实跑证据。

- 等 P15-B23、P15-C03、P15-C05、P15-C06、P15-D04。隐式等 P15-G05。解锁 P15-C07、P15-C10、P15-C32、P15-K11、P15-S22、P15-T24、P15-T25、P15-T40、P15-X09。
- [上游](../../tasks/p15-2a-tools.json#L3150) `spec::load` ← P15-C05、`logout` ← P15-C04、`biz_key` ← P15-C06、`check` ← P15-B21、`登录过它就不用再填 GitHub 的钥匙`、`Google 网盘照抄例①，内部接口照抄例②`。直接使用者 P15-T24、P15-T25、P15-C27。
- 写集 owns `packs/connectors/pack.toml`、`packs/connectors/connections/github.toml`、`packs/connectors/connections/google.toml`、`packs/connectors/connections/http.toml`、`packs/connectors/examples/triage_issues.md`、`packs/connectors/tests/eval.jsonl`、`packs/connectors/tests/faults.jsonl`。tests `crates/agent-std/tests/tools/packs_connectors.rs`。[change](../../tasks/p15-2a-tools.json#L3157) 0 项，[write](../../tasks/p15-2a-tools.json#L3158) 7 项。
- 整卡附项 [benign](../../tasks/p15-2a-tools.json#L3146) 3、[evidence](../../tasks/p15-2a-tools.json#L3147) 1。[挑战 3](../../tasks/_p15-challenges.json#L489)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-tools.json#L3166) 1=2,3,14、2=4,5,6、3=7,15、4=9,8,13、5=12,11、6=1。组外 10。[点名](../../tasks/p15-2a-tools.json#L3082) 1 `connectors_pack_passes_common_tests`、2 `each_template_lists`、3 `templates_prefer_mcp_and_share`、4 `default_scopes_are_read_only`、5 `google_help_opens_personal_mode`、6 `google_logout_revokes_at_google`、7 `github_uses_the_gh_login`、8 `message_text_can_be_edited_on_the_phone`、9 `write_action_without_kind_rejected`、10 `read_action_without_class_passes_check` ✓、11 `read_only_scope_can_still_read`、12 `github_read_page_write_revoke_against_fake`、13 `write_actions_ask_reads_do_not`、14 `unverified_templates_say_simulated`、15 `not_logged_in_says_how`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test tools packs_connectors::`。绿 同命令。

### P15-T24

**连接器，邮箱、Notion、Slack** · 批 2A · 无 kind · S · 43 轮 · 扩组控 · [原件 L3175](../../tasks/p15-2a-tools.json#L3175) · 原批 2A

- 设计 [模块 11.8](10-modules.md#L974)，[读](../../tasks/p15-2a-tools.json#L3187) `tools-12-1`、`connect-1`、`connect-2`。T-79、T-80。
- 卡约 邮箱、Notion 和 Slack 实际读写经模板分类，凭据不入命令，服务错误穿透正常状态码。拒绝 收到 Slack 的 HTTP 200 就忽略响应中的业务失败。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 5 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) PAK-09。片 links-2A-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `slack_200_with_error_is_a_failure` 锁住“调一个读工具。另一次发一条消息（已批）”的实际结果。与 `read_only_scope_can_still_read` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 收到 Slack 的 HTTP 200 就忽略响应中的业务失败 仍能过，重开此卡断言与实跑证据。

- 等 P15-T23。隐式等 P15-G05。解锁 P15-C10、P15-K11、P15-T29、P15-T40、P15-X09。
- [上游](../../tasks/p15-2a-tools.json#L3215) `github.toml` ← P15-T23、`spec::load` ← P15-C05、`unless` ← P15-C06、`技能里教怎么从它挑几个接口写成连接文件`。直接使用者 P15-T29。
- 写集 owns `packs/connectors/skills/connect/SKILL.md`、`packs/connectors/connections/mail.toml`、`packs/connectors/connections/notion.toml`、`packs/connectors/connections/slack.toml`。edits `packs/connectors/pack.toml`。tests `crates/agent-std/tests/tools/packs_connectors_office.rs`。[change](../../tasks/p15-2a-tools.json#L3220) 1 项，[write](../../tasks/p15-2a-tools.json#L3222) 4 项。
- 整卡附项 [benign](../../tasks/p15-2a-tools.json#L3212) 1。[挑战 2](../../tasks/_p15-challenges.json#L490)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-tools.json#L3227) 1=1,3、2=2、3=4、4=5。[点名](../../tasks/p15-2a-tools.json#L3188) 1 `each_template_lists`、2 `slack_200_with_error_is_a_failure`、3 `read_only_scope_can_still_read`、4 `mail_template_passes_password_by_env_only`、5 `connect_skill_covers_choose_check_fail`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test tools packs_connectors_office::`。绿 同命令。

### P15-T25

**连接器，AWS、Vercel、HubSpot、DeepSeek** · 批 2A · 无 kind · S · 44 轮 · 扩组控 · [原件 L3233](../../tasks/p15-2a-tools.json#L3233) · 原批 2A

- 设计 [模块 11.8](10-modules.md#L974)，[读](../../tasks/p15-2a-tools.json#L3245) `tools-12-1`、`connect-1`、`connect-2`。T-79、T-105。
- 卡约 云平台读写区分权限，缺命令只隔离对应连接，搜索请求与批准范围一致。拒绝 复用一次上传许可放行其他云平台的修改。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 8 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) PAK-09。片 hands-2A-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `missing_cli_only_breaks_that_connection` 锁住“列 aws 的工具。再调 Vercel 的读工具”的实际结果。与 `second_upload_to_deepseek_is_not_asked` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 复用一次上传许可放行其他云平台的修改 仍能过，重开此卡断言与实跑证据。

- 等 P15-T09、P15-T18、P15-T23。隐式等 P15-G05。解锁 P15-C10、P15-K11、P15-T40、P15-X09。
- [上游](../../tasks/p15-2a-tools.json#L3285) `load` ← P15-C05、`Pool` ← P15-C01、`each_template_lists` ← P15-T23、`doc_read` ← P15-T18、`借它自己的登录。测试里是假程序`。直接使用者 —。
- 写集 owns `packs/connectors/connections/aws.toml`、`packs/connectors/connections/vercel.toml`、`packs/connectors/connections/hubspot.toml`、`packs/connectors/connections/deepseek.toml`。edits `packs/connectors/pack.toml`。tests `crates/agent-std/tests/tools/packs_connectors_cloud.rs`。[change](../../tasks/p15-2a-tools.json#L3291) 1 项，[write](../../tasks/p15-2a-tools.json#L3293) 4 项。
- 整卡附项 [benign](../../tasks/p15-2a-tools.json#L3282) 2。[挑战 2](../../tasks/_p15-challenges.json#L491)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-tools.json#L3298) 1=1,7、2=2,6,3、3=8、4=4,5。[点名](../../tasks/p15-2a-tools.json#L3246) 1 `each_template_lists`、2 `default_is_read_only`、3 `cloud_writes_ask_reads_do_not`、4 `deepseek_reads_a_scanned_page`、5 `second_upload_to_deepseek_is_not_asked`、6 `read_only_scope_can_still_read`、7 `missing_cli_only_breaks_that_connection`、8 `search_goes_through_the_deepseek_connection`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test tools packs_connectors_cloud::`。绿 同命令。

### P15-T29

**连接器，通用邮箱的命令行工具** · 批 2A · 无 kind · S · 46 轮 · 扩组控 · [原件 L3463](../../tasks/p15-2a-tools.json#L3463) · 原批 2A

- 设计 [模块 11.8](10-modules.md#L974)，[读](../../tasks/p15-2a-tools.json#L3475) `tools-12-1`、`connect-8`、`00-9`。T-97。对着本机起的假 IMAP、SMTP 跑。
- 卡约 邮件按业务编号发送后可查询，正文送达再断线应先查，正文前拒绝可判失败。拒绝 发送后掉线自动生成新邮件编号重发。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 7 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) PAK-09。片 links-2A-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　只认样例那一种 GBK 主题，别的编码、别的结构就乱码或报错。用 `mail_cut_after_body_is_unknown` 锁住“经连接调一次发信”的实际结果。与 `list_and_read_do_not_send` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 发送后掉线自动生成新邮件编号重发 仍能过，重开此卡断言与实跑证据。

- 等 P15-T24。隐式等 P15-G05。解锁 P15-C10、P15-X09。
- [上游](../../tasks/p15-2a-tools.json#L3511) `找得到 Python 就用、没有就下，再跑 mail.py。脚本自己只用标准库的 imaplib smtplib email ssl`、`mail.toml` ← P15-T24、`cli_tool` ← P15-C06、`信的头和编号。中文主题照标准库的 email.header 解`。直接使用者 —。
- 写集 owns `packs/connectors/tools/mail.py`。edits `packs/connectors/connections/mail.toml`。tests `crates/agent-std/tests/tools/packs_mail.rs`。[change](../../tasks/p15-2a-tools.json#L3516) 1 项，[write](../../tasks/p15-2a-tools.json#L3518) 1 项。
- 整卡附项 [benign](../../tasks/p15-2a-tools.json#L3508) 1。[挑战 3](../../tasks/_p15-challenges.json#L495)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-tools.json#L3520) 1=3,6,7、2=2,5,1、3=4。[点名](../../tasks/p15-2a-tools.json#L3476) 1 `mail_sent_is_found_by_id`、2 `send_without_message_id_is_refused`、3 `list_and_read_do_not_send`、4 `mail_cut_after_body_is_unknown`、5 `refused_before_body_is_a_plain_error`、6 `only_the_standard_library_is_used`、7 `mail_needs_only_uv`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test tools packs_mail::`。绿 同命令。

### P15-T30

**read 认日志范围、重复读只说没变** · 批 2A · 无 kind · S · 52 轮 · 组控 · [原件 L833](../../tasks/p15-2a-tools.json#L833) · 原批 2A

- 设计 [模块 11.1](10-modules.md#L867)，[读](../../tasks/p15-2a-tools.json#L845) `tools-1`、`base-2-3`、`00-8`。T-93。
- 卡约 同会话同范围重复读取可省略，压缩后和其他会话须取全文，日志按记录范围返回。拒绝 按全局路径缓存导致新会话首次只见未改变。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [read.rs](../../../crates/agent-std/src/tools/read.rs)。测试 6 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) BASE-11。片 hands-2A-1。功能点名 08.3，例名反查 08.3，场景 —。

**保留理由**　说“没变”的时候其实变过，或上次的结果早不在请求里了。用 `another_chat_reads_in_full` 锁住“甲会话同样再读一次。乙会话 read a.txt”的实际结果。与 `changed_file_or_other_range_reads_full` 联合复核，按各自 then 判。合法输入保护不代替拒绝样本，另按 reject 破坏。若 按全局路径缓存导致新会话首次只见未改变 仍能过，重开此卡断言与实跑证据。

- 等 P15-B30、P15-T06。隐式等 P15-G05。解锁 P15-X09、P15-X13。
- [上游](../../tasks/p15-2a-tools.json#L877) `Seen` ← P15-T01、`LogView` ← P15-B30、`before_model` ← P15-T06、`too_large`。直接使用者 —。
- 写集 edits `crates/agent-std/src/tools/read.rs`、`crates/agent-std/src/tools/seen.rs`、`crates/agent-std/src/pick/ext.rs`。tests `crates/agent-std/tests/tools/tools_reread.rs`。[change](../../tasks/p15-2a-tools.json#L882) 4 项，[write](../../tasks/p15-2a-tools.json#L887) 0 项。
- 整卡附项 [benign](../../tasks/p15-2a-tools.json#L874) 3。[挑战 2](../../tasks/_p15-challenges.json#L496)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-tools.json#L888) 1=1,2,4、2=5,3。组外 6。[点名](../../tasks/p15-2a-tools.json#L846) 1 `second_read_says_unchanged`、2 `another_chat_reads_in_full`、3 `changed_file_or_other_range_reads_full`、4 `reread_after_compaction_is_full`、5 `log_range_read_returns_records`、6 `oversize_log_is_read_with_commands` ✓。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test tools tools_reread::`。绿 同命令。

### P15-T31

**存过的密码由壳填** · 批 2A · 无 kind · S · 50 轮 · 替控复 · [原件 L1819](../../tasks/p15-2a-tools.json#L1819) · 原批 2A

- 设计 [模块 11.4](10-modules.md#L915)，[读](../../tasks/p15-2a-tools.json#L1831) `tools-8`、`base-8`、`act-2-4`。T-104。
- 卡约 浏览器壳仅替匹配站点和对应框架填写已保存密钥，模型与导出文本只见占位符。拒绝 用顶层页面域名批准跨域框架中的密码框。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 10 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) TOOL-06。片 hands-2A-2。功能点名 —，例名反查 —，场景 PT15。

**保留理由**　index.toml 用正则凑着读，注释、引号、说明里的方括号一多就读错。用 `secret_bound_elsewhere_is_not_filled` 锁住“在 evil.test、localhost:&lt;端口&gt; 各填一次 shop_test。在 shop.test 填 loose”的实际结果。与 `saved_password_is_filled_by_the_shell` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 用顶层页面域名批准跨域框架中的密码框 仍能过，重开此卡断言与实跑证据。

- 等 P15-B36、P15-T12。隐式等 P15-G05、P15-X07。解锁 P15-D43、P15-T39、P15-X09。
- [上游](../../tasks/p15-2a-tools.json#L1880) `index.toml` ← P15-B36、`start` ← P15-T12、`browser.mjs` ← P15-T12、`只用标准库。取框所在的主机经 Playwright MCP`。直接使用者 P15-T39。
- 写集 owns `packs/web/tools/secrets.mjs`。edits `packs/web/tools/browser.mjs`。tests `crates/agent-std/tests/tools/packs_web_secret.rs`。[change](../../tasks/p15-2a-tools.json#L1885) 1 项，[write](../../tasks/p15-2a-tools.json#L1887) 1 项。
- 整卡附项 [benign](../../tasks/p15-2a-tools.json#L1876) 2、[evidence](../../tasks/p15-2a-tools.json#L1877) 1。[挑战 3](../../tasks/_p15-challenges.json#L497)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-tools.json#L1889) 1=1、2=2,3,4,8、3=9、4=10、5=6,7、6=5。[点名](../../tasks/p15-2a-tools.json#L1832) 1 `saved_password_is_filled_by_the_shell`、2 `secret_bound_elsewhere_is_not_filled`、3 `framed_password_box_counts_as_its_own_site`、4 `unknown_name_lists_what_fits`、5 `password_block_names_the_saved_secret`、6 `page_script_cannot_read_the_password`、7 `other_scripts_still_run_after_a_fill`、8 `verification_code_still_goes_to_you`、9 `short_password_does_not_blank_the_page`、10 `saved_files_do_not_keep_the_password`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test tools packs_web_secret::`。绿 同命令。

### P15-T32

**网页包，清单、装浏览器** · 批 2A · 无 kind · M · 35 轮 · 替控复 · [原件 L2029](../../tasks/p15-2a-tools.json#L2029) · 原批 2A

- 设计 [模块 11.4](10-modules.md#L915)，[读](../../tasks/p15-2a-tools.json#L2041) `tools-8`、`tools-7`、`base-9-4`、`box-3`。T-94、T-110、T-111。
- 卡约 安装优先复用可用浏览器，缺隔离能力时不开页并报告，启动失败不公布可用路径。拒绝 写入浏览器路径后才测试启动，失败仍显示可用。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 13 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) PAK-09、TOOL-06。片 hands-2A-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　包装脚本拼参数不加引号，路径里有空格、$、星号就断开或被展开。用 `setup_cut_is_finished_next_time` 锁住“各看 browser::program(dirs)。再开一次包”的实际结果。与 `installed_chrome_is_used_without_download` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 写入浏览器路径后才测试启动，失败仍显示可用 仍能过，重开此卡断言与实跑证据。

- 等 P15-B23、P15-C03。隐式等 P15-G05。解锁 P15-D21、P15-D43、P15-T12、P15-T19、P15-V10、P15-V12、P15-X09。
- [上游](../../tasks/p15-2a-tools.json#L2102) `ready` ← P15-B22、`browser.rs` ← P15-T14、`bwrap` ← P15-E05、`ci --ignore-scripts 照锁文件装`、`下 Chromium 用它自己带的 Playwright`。非前置引用 P15-T14 同一个文件，只填 program。直接使用者 P15-T12、P15-T19、P15-V10、P15-V12。
- 写集 owns `packs/web/pack.toml`、`packs/web/package.json`、`packs/web/package-lock.json`、`packs/web/tools/setup.mjs`。edits `crates/agent-std/src/tools/browser.rs`。tests `crates/agent-std/tests/tools/packs_web_setup.rs`。[change](../../tasks/p15-2a-tools.json#L2108) 1 项，[write](../../tasks/p15-2a-tools.json#L2110) 4 项。
- 整卡附项 [benign](../../tasks/p15-2a-tools.json#L2098) 2、[evidence](../../tasks/p15-2a-tools.json#L2099) 1。[挑战 3](../../tasks/_p15-challenges.json#L498)。外环[主责 / by](goal-outer.md) 0 / 7。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-tools.json#L2115) 1=2、2=3、3=1,5,4、4=6,9,10、5=7,8,13、6=11,12。[点名](../../tasks/p15-2a-tools.json#L2042) 1 `browser_path_published`、2 `web_pack_brings_node_for_five_computers`、3 `setup_outside_the_sandbox_is_asked_first`、4 `installed_chrome_is_used_without_download`、5 `chromium_keeps_its_own_layer_when_it_can`、6 `bwrap_holds_the_browser_when_chromium_cannot`、7 `no_layer_left_is_said_and_nothing_opens`、8 `missing_library_is_not_a_sandbox_problem`、9 `wrapper_arguments_are_exact`、10 `os_browser_in_bwrap_cannot_read_your_files`、11 `setup_cut_is_finished_next_time`、12 `sandbox_cannot_change_the_browser_program`、13 `browser_that_will_not_start_is_said_everywhere`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test tools packs_web_setup::`。绿 同命令。

### P15-T33

**脚本怎么算，协议、帮手进程、假模型** · 批 2A · 无 kind · L · 39 轮 · 扩选替删组控 · [原件 L892](../../tasks/p15-2a-tools.json#L892) · 原批 2A

- 设计 [模块 11.9](10-modules.md#L987)，[读](../../tasks/p15-2a-tools.json#L904) `tools-14-1`、`base-2-4`、`runner-9`。T-114，T-115 的取值。协议名 script、价格为 0 的模型条目。
- 卡约 隔离助手按脚本声明分批收集，结果按调用顺序回传，越界资源不可用，进程死亡可辨。拒绝 按并发完成次序拼接结果导致对象与回执错位。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 14 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) PAK-08。片 packs-2A-1。功能点名 —，例名反查 —，场景 —。

**只补验收**　原约　gather、每脚本累计和派工是不同门。建议补入 cases 和对应施工组。沿用既定边界分别补正反，脚本子调用照真实工具来源计数。理由与反例　把每组并发当累计总数会误拒正常长脚本，也能放过多组超额。
**验收差异**　`review_t33_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。按原协议分别给 gather 16 与超一项，每脚本累计 200 和第 201 次，合法边界按次完成，超限的那次不执行，脚本不能借转发直派工。取证 `crates/agent-std/tests/tools/script_engine.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-D36、P15-E08。隐式等 P15-G05。解锁 P15-T34、P15-X09。
- [上游](../../tasks/p15-2a-tools.json#L970) `monty`、`helper_main` ← P15-E09、`thirty_scripts_as_models_write_them` ← P15-D36、`reap` ← P15-E08、`Provider`。直接使用者 P15-T34、P15-T37。
- 写集 owns `crates/agent-std/src/script/mod.rs`、`crates/agent-std/src/script/wire.rs`、`crates/agent-std/src/script/monty.rs`、`crates/agent-std/src/script/model.rs`。tests `crates/agent-std/tests/tools/script_engine.rs`。fixtures `tests/data/script/`。[change](../../tasks/p15-2a-tools.json#L976) 0 项，[write](../../tasks/p15-2a-tools.json#L977) 4 项。
- 整卡附项 [benign](../../tasks/p15-2a-tools.json#L965) 1、[evidence](../../tasks/p15-2a-tools.json#L966) 1。[挑战 4](../../tasks/_p15-challenges.json#L499)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-tools.json#L982) 1=10,11、2=1,9、3=7,8、4=4,5,13、5=2,3,12、6=6,14。[点名](../../tasks/p15-2a-tools.json#L905) 1 `gather_is_one_batch_in_order`、2 `same_log_same_calls`、3 `diverged_replay_stops`、4 `script_has_no_files_no_network`、5 `runaway_script_does_not_take_the_app_down`、6 `call_limit_says_how_to_raise_it`、7 `values_follow_what_the_tool_declares`、8 `failed_call_raises_with_the_same_words`、9 `odd_tool_names_go_through_call`、10 `only_the_last_line_comes_back`、11 `syntax_error_points_at_the_line`、12 `waiting_lets_the_helper_go`、13 `killed_helper_is_reported`、14 `thirty_real_scripts_run`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test tools script_engine::`。绿 同命令。

### P15-T34

**run_script，脚本里叫已有的工具** · 批 2A · 无 kind · L · 40 轮 · 扩选替删组控 · [原件 L990](../../tasks/p15-2a-tools.json#L990) · 原批 2A

- 设计 [模块 11.9](10-modules.md#L987)，[读](../../tasks/p15-2a-tools.json#L1002) `tools-14-1`、`base-2-4`、`act-5-1`、`act-6-1`。T-113、T-115 到 T-117、T-121 的 drive。act.md P-115 真跑一遍。
- 卡约 脚本内外发复用直接调用的批准与费用链，结果未明则停，查清后接续不重发。拒绝 日志恢复时重新执行上一笔状态未明的外发。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 23 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) PAK-08。片 packs-2A-1。功能点名 —，例名反查 —，场景 —。

**只补验收**　原约　cut_off_script_goes_on_where_it_was、settled_send_lets_the_script_go_on 与 tools_a_script_may_not_call 原例要求验重放及禁派工。建议补入 cases 和对应施工组。补中途收回后续工具这一种恢复时序，区分已完成结果、结果不明与尚未开始的新调用。理由与反例　重放已记结果与允许下一笔产生副作用是分开的判断。
**验收差异**　`review_t34_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。脚本第一笔发信已确认，第二笔等待时撤掉工具，断电重开。首笔服务累计一次，后笔零次并有拒绝原因。未撤对照后笔恰一次，结果不明者继续等对账。取证 `crates/agent-std/tests/tools/script_gate.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-B26、P15-B43、P15-C01、P15-E23、P15-P09、P15-P13、P15-P14、P15-T06、P15-T08、P15-T33。隐式等 P15-G05。解锁 P15-B44、P15-B57、P15-T35、P15-X09、P15-X13。
- [上游](../../tasks/p15-2a-tools.json#L1103) `inside` ← P15-B43、`Engine` ← P15-T33、`changes_inside_a_script_are_one_step` ← P15-P08、`records` ← P15-B30、`stats.rs` ← P15-T06。直接使用者 P15-B44、P15-B57、P15-R44、P15-T35、P15-T26、P15-T37、P15-B56。
- 写集 owns `crates/agent-std/src/script/drive.rs`、`crates/agent-std/src/tools/run_script.rs`、`crates/agent-std/prompts/tools/run_script.md`。edits `crates/agent-std/src/pick/ext.rs`、`crates/agent-std/src/setup/names.rs`、`crates/agent-std/src/setup/build.rs`。tests `crates/agent-std/tests/tools/script_gate.rs`、`crates/agent-std/tests/tools/script_state.rs`、`crates/agent-std/tests/tools/crash_script.rs`。[change](../../tasks/p15-2a-tools.json#L1109) 3 项，[write](../../tasks/p15-2a-tools.json#L1113) 3 项。
- 整卡附项 [benign](../../tasks/p15-2a-tools.json#L1099) 3、[evidence](../../tasks/p15-2a-tools.json#L1100) 1。[挑战 7](../../tasks/_p15-challenges.json#L500)。外环[主责 / by](goal-outer.md) 0 / 8。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-tools.json#L1117) 1=8,23,19,22、2=1,2,14,21,20、3=5、4=3,4,15,16,17、5=6,18、6=7、7=9,12,13、8=10,11。[点名](../../tasks/p15-2a-tools.json#L1003) 1 `inner_send_asks_exactly_like_a_direct_send`、2 `your_hook_script_also_sees_inner_calls`、3 `state_follows_home`、4 `what_the_script_read_counts_against_the_chat`、5 `big_result_reaches_the_script_whole`、6 `unclear_call_stops_the_script`、7 `a_call_done_before_hands_back_the_old_result`、8 `two_records_in_the_parent_log`、9 `cut_off_script_goes_on_where_it_was`、10 `same_script_again_without_resume_goes_on`、11 `settled_send_lets_the_script_go_on`、12 `killed_while_waiting_resumes_the_same_ask`、13 `cut_off_between_two_records_is_filled_in`、14 `tools_a_script_may_not_call`、15 `undo_takes_back_the_whole_script`、16 `spending_inside_lands_on_the_outer_call`、17 `calls_count_for_the_real_tool`、18 `cancel_stops_the_script_and_its_call`、19 `turning_it_off_takes_it_away`、20 `forty_page_script_asks_nothing`、21 `allowed_recipient_is_not_asked_again_inside`、22 `fixed_start_grows_by_at_most_200_tokens`、23 `run_script_passes_tool_suite`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test tools script_gate:: script_state:: crash_script::`。绿 同命令。

### P15-T35

**包里的脚本工具、只给一个窄工具** · 批 2A · 无 kind · M · 44 轮 · 扩选替删组控 · [原件 L1128](../../tasks/p15-2a-tools.json#L1128) · 另审，若采纳在原批骨架前定兼容面，批 2A

- 设计 [模块 11.9](10-modules.md#L987)，[读](../../tasks/p15-2a-tools.json#L1140) `tools-14-3`、`tools-14-1`、`base-9-1`、`base-9-2`。T-118、T-12 里 made 那一行。清单的 from、uses 怎么用。
- 卡约 包脚本只调用声明范围内且策略允许的工具，更新扩大权限必须重新询问。拒绝 清单声明优先于用户显式拒绝。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 11 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) PAK-08。片 packs-2A-1。功能点名 —，例名反查 —，场景 —。

**另审增量**　原约　role_with_only_the_narrow_tool 保留 inner，profile_deny_beats_uses 拦拒绝，uses 可写服务通配。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。严格装配分别约束模型直接可用集和每个组合工具的内部依赖。多个包装器共用一项时按当前调用链验各自 uses 及宿主上限，通配是否自动接纳新成员由可信选择决定。理由与反例　只保存依赖名到单个包装器的映射，无法证明是哪个包装器在代用。
**验收差异**　`review_t35_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。甲乙均使用读取，仅甲声明发送。乙经共用依赖请求发送、直接猜名与转发均零发送。甲经批准发一次，停依赖后两者都不能再发，复用合法读取不受影响。取证 `crates/agent-std/tests/tools/packs_script_tool.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-T34。隐式等 P15-G05。解锁 P15-R44、P15-T26、P15-T37、P15-X09。
- [上游](../../tasks/p15-2a-tools.json#L1193) `drive` ← P15-T34、`inner` ← P15-B43、`gives` ← P15-B21、`add` ← P15-B22、`check_run_only_runs_selftest` ← P15-B23。直接使用者 P15-R44、P15-T26、P15-T37。
- 写集 owns `crates/agent-std/src/script/named.rs`。edits `crates/agent-std/src/setup/packs/check.rs`、`crates/agent-std/src/setup/packs/layer.rs`、`crates/agent-std/src/setup/plan.rs`、`crates/agent-std/src/pick/mod.rs`、`crates/agent-std/src/setup/packs/store.rs`。tests `crates/agent-std/tests/tools/packs_script_tool.rs`。[change](../../tasks/p15-2a-tools.json#L1199) 5 项，[write](../../tasks/p15-2a-tools.json#L1205) 1 项。
- 整卡附项 [benign](../../tasks/p15-2a-tools.json#L1189) 1、[evidence](../../tasks/p15-2a-tools.json#L1190) 1。[挑战 3](../../tasks/_p15-challenges.json#L501)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-tools.json#L1207) 1=6,2,7、2=1,3,11、3=4,5、4=9,8、5=10。[点名](../../tasks/p15-2a-tools.json#L1141) 1 `script_tool_runs_from_a_pack`、2 `enable_lists_what_it_can_call`、3 `call_outside_uses_is_blocked`、4 `role_with_only_the_narrow_tool`、5 `profile_deny_beats_uses`、6 `script_tool_without_uses_is_refused`、7 `more_uses_in_an_update_asks_again`、8 `missing_piece_of_uses_is_said`、9 `own_tools_share_one_line`、10 `selftest_of_a_script_tool_touches_nothing`、11 `script_tool_inside_its_uses_asks_nothing_more`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test tools packs_script_tool::`。绿 同命令。

### P15-T38

**对话里交文件，自己先打开看一遍** · 批 2A · 无 kind · M · 41 轮 · 扩组控 · [原件 L2824](../../tasks/p15-2a-tools.json#L2824) · 原批 2A

- 设计 [模块 11.6](10-modules.md#L945)，[读](../../tasks/p15-2a-tools.json#L2836) `verify-2-1`、`verify-1-1`、`tools-9`、`tools-10`、`ledger-12`。verify.md V-16a 里 on_deliver 的批 2A 那半（sources_open 归 P15-V04）。
- 卡约 聊天交付前回读成品，报告具体坏页或单元格，检查超时仍保留文件并说明。拒绝 仅看文件扩展名直接宣称内容无误。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 10 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) TOOL-08。片 judge-2A。功能点名 —，例名反查 —，场景 —。

**保留理由**　挑图的次序只对得上样例，毛病页多过 4 张、一共一两页、首页就是毛病页时挑错或重复。用 `cut_while_looking_keeps_the_file` 锁住“重开对话，openagent artifact list”的实际结果。与 `good_files_get_no_warning` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 仅看文件扩展名直接宣称内容无误 仍能过，重开此卡断言与实跑证据。

- 等 P15-L13、P15-T11、P15-T16、P15-T20、P15-V18。隐式等 P15-G05、P15-X41。解锁 P15-V04、P15-X09。
- [上游](../../tasks/p15-2a-tools.json#L2886) `view` ← P15-T11、`doc_check` ← P15-T20、`data_check` ← P15-T16、`file_ok` ← P15-V18、`run_once` ← P15-E27。直接使用者 —。
- 写集 owns `crates/agent-runner/src/verify/chat.rs`。edits `crates/agent-runner/src/verify/mod.rs`、`crates/agent-runner/src/tools/deliver.rs`。tests `crates/agent-runner/tests/tools/verify_chat.rs`、`crates/agent-runner/tests/tools/os_office_chat.rs`。fixtures `tests/data/tools/office_t38/`。[change](../../tasks/p15-2a-tools.json#L2892) 2 项，[write](../../tasks/p15-2a-tools.json#L2895) 1 项。
- 整卡附项 [benign](../../tasks/p15-2a-tools.json#L2881) 3、[evidence](../../tasks/p15-2a-tools.json#L2882) 1。[挑战 4](../../tasks/_p15-challenges.json#L503)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-tools.json#L2897) 1=6,3,8、2=1,2,7,10、3=4、4=5,9。[点名](../../tasks/p15-2a-tools.json#L2837) 1 `blank_page_and_bad_cell_are_named_in_chat`、2 `good_files_get_no_warning`、3 `closed_pack_is_said_in_one_line`、4 `without_libreoffice_it_says_what_was_not_seen`、5 `looking_stops_at_thirty_seconds`、6 `eleven_problems_become_ten_lines_and_a_count`、7 `a_model_that_cannot_see_gets_the_paths`、8 `a_task_leaves_it_to_the_final_check`、9 `cut_while_looking_keeps_the_file`、10 `chat_names_the_same_faults_on_every_system`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test tools verify_chat:: os_office_chat::`。绿 同命令。

### P15-T40

**九家每样都写全，每一格都验过** · 批 2A · 无 kind · L · 53 轮 · 扩组控 · [原件 L3305](../../tasks/p15-2a-tools.json#L3305) · 原批 2A

- 设计 [模块 11.8](10-modules.md#L974)，[读](../../tasks/p15-2a-tools.json#L3317) `tools-12-1`、`connect-7`、`connect-6`、`connect-4`。T-145 到 T-150，九家的写、流、做不到的话，每一格的样本，SUPPORT.md。
- 卡约 逐连接逐能力验证声明、实际结果和回执，任一缺格指明服务，复用登录不重复外发。拒绝 按通过总数判定，重复同一项填补其他服务漏测。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 23 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CON-10、CON-07。片 hands-2A-2。功能点名 —，例名反查 —，场景 —。

**保留理由**　编号、条数写死成样本里的那几个也能过。用 `sent_mail_is_found_after_a_cut` 锁住“重开，走到去查的时候。另一遍假 Gmail 前两次搜不到、第三次搜到”的实际结果。与 `default_sign_in_is_still_read_only` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 按通过总数判定，重复同一项填补其他服务漏测 仍能过，重开此卡断言与实跑证据。

- 等 P15-C10、P15-C51、P15-C52、P15-T23、P15-T24、P15-T25。隐式等 P15-G05、P15-X41、P15-X54。解锁 P15-X09。
- [上游](../../tasks/p15-2a-tools.json#L3418) `run_connector_suite` ← P15-C10、`table` ← P15-C05、`pull` ← P15-C51、`behind` ← P15-C52、`样本的开头照抄文档里的例子，编号、邮箱换成假的`。直接使用者 P15-X54、P15-D06。
- 写集 owns [完整 13 路径](../../tasks/p15-2a-tools.json#L3312)。edits `packs/connectors/connections/github.toml`、`packs/connectors/connections/google.toml`、`packs/connectors/connections/http.toml`、`packs/connectors/connections/mail.toml`、`packs/connectors/connections/notion.toml`、`packs/connectors/connections/slack.toml`、`packs/connectors/connections/aws.toml`、`packs/connectors/connections/vercel.toml`、`packs/connectors/connections/hubspot.toml`、`packs/connectors/connections/deepseek.toml`、`packs/connectors/skills/connect/SKILL.md`、`packs/connectors/pack.toml`。tests `crates/agent-runner/tests/tools/packs_connectors_matrix.rs`。[change](../../tasks/p15-2a-tools.json#L3424) 12 项，[write](../../tasks/p15-2a-tools.json#L3437) 13 项。
- 整卡附项 [benign](../../tasks/p15-2a-tools.json#L3414) 4、[evidence](../../tasks/p15-2a-tools.json#L3415) 1。[挑战 5](../../tasks/_p15-challenges.json#L505)。外环[主责 / by](goal-outer.md) 0 / 7。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-tools.json#L3451) 1=8、2=9、3=10,11,5,6,7、4=12,13、5=15,16、6=18,19、7=20,21,22、8=14,4,1,17、9=2,3,23。[点名](../../tasks/p15-2a-tools.json#L3318) 1 `every_cell_of_the_matrix_has_a_test`、2 `nine_services_pass_the_connector_suite`、3 `support_table_matches_the_templates`、4 `every_no_says_why`、5 `default_sign_in_is_still_read_only`、6 `one_sign_in_covers_three_google_services`、7 `only_gmail_ticked_still_knows_the_account`、8 `sent_mail_is_found_after_a_cut`、9 `gmail_lost_place_brings_every_new_mail`、10 `calendar_lost_place_lists_it_all_again`、11 `event_made_twice_is_still_one`、12 `own_comment_does_not_wake_the_pr_feed`、13 `a_new_pull_request_is_not_a_new_issue`、14 `every_feed_knows_its_own_changes`、15 `slack_short_page_is_not_the_end`、16 `slack_reply_in_a_thread_is_found`、17 `every_service_makes_edits_and_removes_or_says_so`、18 `ten_thousand_rows_do_not_stop_quietly`、19 `saved_but_503_is_not_done_twice`、20 `aws_makes_one_even_when_asked_twice`、21 `aws_sign_out_tells_about_old_keys`、22 `build_that_fails_later_is_noticed`、23 `a_new_connector_needs_only_two_files`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test tools packs_connectors_matrix::`。绿 同命令。

### P15-T26

**make_tool，写、试、当场用** · 批 2B · 无 kind · L · 49 轮 · 扩选替删组控 · [原件 L6](../../tasks/p15-2b-tools.json#L6) · 另审，若采纳在原批骨架前定兼容面，批 2B

- 设计 [模块 11.9](10-modules.md#L987)，[读](../../tasks/p15-2b-tools.json#L18) `tools-14`、`tools-3`、`runner-3`。T-86 到 T-89、T-122 的说明。find_tool 列草稿的 HostParts.late_list。
- 卡约 同一任务写、试、调用新工具，草案使用仍经权限门，复核者不读取作者对话。拒绝 以工具已试跑为由跳过首次实际执行批准。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 26 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) PAK-08。片 packs-2B。功能点名 —，例名反查 02.5，场景 —。

**另审增量**　原约　other_steps_of_the_task_can_use_it 默认同任务及子助手共享，works_in_a_direct_chat_too 在删除会话后清理。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。若要求单项立即删除，复用草稿归属和主程序的试用记录，单独提供作废单个草稿的受权操作。先使该版不可加载，再清受管文件，取消对应保留申请。其他步骤按自己的上限重查。理由与反例　等待工作目录清理无法立即撤回，保留申请的 drop 不负责删除。
**验收差异**　`review_t26_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。两个同名草稿分属不同任务。撤甲后其列表、子助手及重开均不可用，零执行。旧保留请求的撤销、重放和零安装交 P15-T27/P15-X28。乙仍能用，已安装同名包不被删除。没有造工具能力的四工具会话不能自授。取证 `crates/agent-runner/tests/tools/make_tool.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-M20、P15-T05、P15-T35。隐式等 P15-G06。解锁 P15-T27、P15-X13、P15-X28。
- [上游](../../tasks/p15-2b-tools.json#L131) `from` ← P15-T35、`drive` ← P15-T34、`ask_json` ← P15-M20、`rank` ← P15-T04、`check` ← P15-B21、`replace_file` ← P15-G02、`fits` ← P15-P14。直接使用者 P15-T27。
- 写集 owns `crates/agent-runner/src/tools/make_tool.rs`、`crates/agent-runner/src/made.rs`。edits `crates/agent-runner/src/extra.rs`。tests `crates/agent-runner/tests/tools/make_tool.rs`、`crates/agent-runner/tests/tools/crash_make_tool.rs`。[change](../../tasks/p15-2b-tools.json#L139) 1 项，[write](../../tasks/p15-2b-tools.json#L141) 2 项。
- 整卡附项 [benign](../../tasks/p15-2b-tools.json#L127) 2、[evidence](../../tasks/p15-2b-tools.json#L128) 1。[挑战 4](../../tasks/_p15-challenges.json#L492)。外环[主责 / by](goal-outer.md) 0 / 5。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-tools.json#L144) 1=8,7、2=6,9,10、3=11,12,26、4=13,14,15,16,5、5=17,18,19,20,22、6=1,3,4、7=2、8=23,25,21,24。[点名](../../tasks/p15-2b-tools.json#L19) 1 `write_try_use_in_same_task`、2 `run_once_then_it_is_a_tool`、3 `script_draft_asks_like_any_call`、4 `draft_that_took_another_path_runs_for_real`、5 `private_chat_does_not_send_its_tool_to_a_normal_model`、6 `uses_beyond_the_session_is_refused`、7 `make_tool_says_which_way_fits`、8 `similar_tool_suggested_first`、9 `declares_more_than_session_refused`、10 `draft_cannot_name_a_key_it_was_not_given`、11 `selftests_must_all_pass`、12 `selftests_run_without_network`、13 `review_does_not_see_the_conversation`、14 `review_inputs_are_run`、15 `review_saying_no_blocks_use`、16 `no_review_model_still_usable`、17 `edited_after_accept_must_retry`、18 `draft_use_needs_no_prompt`、19 `draft_use_goes_through_the_same_gate_as_bash`、20 `other_steps_of_the_task_can_use_it`、21 `use_counts_are_recorded`、22 `killed_between_try_and_accept`、23 `skill_draft_goes_the_same_three_steps`、24 `make_tool_passes_tool_suite`、25 `works_in_a_direct_chat_too`、26 `trial_without_a_sandbox_asks_first`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test tools make_tool:: crash_make_tool::`。绿 同命令。

### P15-T27

**make_tool，长期留下。用到的工具变了说得出** · 批 2B · 无 kind · M · 55 轮 · 扩选替删组控 · [原件 L155](../../tasks/p15-2b-tools.json#L155) · 另审，若采纳在原批骨架前定兼容面，批 2B

- 设计 [模块 11.9](10-modules.md#L987)，[读](../../tasks/p15-2b-tools.json#L167) `tools-14`、`ledger-10`、`base-9-4`。T-90、T-91、T-119、T-120。
- 卡约 通过复核的工具仅原项目持久可见，重开草案保留来源，依赖变化能被识别。拒绝 将项目私有工具作为全局包发布给其他任务。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [args.rs](../../../crates/agent-cli/src/args.rs)。测试 14 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) PAK-08。片 packs-2B。功能点名 —，例名反查 —，场景 —。

**另审增量**　原约　keep_only_proposes 与 changed_code_is_not_installed 核目录哈希，T-120 对上游参数变更允许继续运行。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。保留原有 do、drop 和仅项目可用。严格绑定另把实际依赖来源及参数契约随申请固定，审批、重开和使用时比对。只影响有变化的依赖，需重新试用时说清哪项。理由与反例　草稿代码不变也可能调用换过的依赖，单查目录哈希检测不到。
**验收差异**　`review_t27_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。提交保留申请后将 fetch 换成同名不同实现，旧批准安装零份。复试并新批准只装一份。兼容档仍按旧例报告参数变更，drop 后任务内可用且未装包。取证 `crates/agent-runner/tests/tools/make_tool_keep.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-B23、P15-B25、P15-L08、P15-T26。隐式等 P15-G06、P15-X43。解锁 P15-X13。
- [上游](../../tasks/p15-2b-tools.json#L232) `propose` ← P15-L08、`add` ← P15-B22、`draft` ← P15-T26、`tool-stats.json` ← P15-T06、`add_prompt_text` ← P15-B25。直接使用者 —。
- 写集 edits `crates/agent-runner/src/tools/make_tool.rs`、`crates/agent-std/src/script/named.rs`、`crates/agent-std/src/tools/find_tool.rs`、`crates/agent-std/src/pick/mod.rs`、`crates/agent-cli/src/cmd/pack.rs`、`crates/agent-cli/tests/base/pack_cmd.rs`、`crates/agent-cli/src/args.rs`。tests `crates/agent-runner/tests/tools/make_tool_keep.rs`。[change](../../tasks/p15-2b-tools.json#L238) 7 项，[write](../../tasks/p15-2b-tools.json#L246) 0 项。
- 整卡附项 [benign](../../tasks/p15-2b-tools.json#L228) 1、[evidence](../../tasks/p15-2b-tools.json#L229) 1。[挑战 4](../../tasks/_p15-challenges.json#L493)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-tools.json#L247) 1=3,4,14、2=1,2,5,11,12、3=6,7、4=13、5=8、6=9、7=10。[点名](../../tasks/p15-2b-tools.json#L168) 1 `keep_then_new_task_same_project`、2 `kept_skill_is_listed_only_in_this_project`、3 `keep_only_proposes`、4 `keep_without_review_refused`、5 `changed_code_is_not_installed`、6 `second_keep_bumps_patch_and_lists_new_permissions`、7 `kept_tool_can_be_opened_again_as_a_draft`、8 `changed_argument_is_named_when_it_fails`、9 `piece_that_is_off_says_how_to_turn_it_on`、10 `pack_list_shows_use_of_each_tool`、11 `drop_keeps_it_temporary`、12 `keep_approved_twice_installs_once`、13 `keep_from_direct_chat_carries_the_note`、14 `keep_has_no_global_choice`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test tools make_tool_keep:: && cargo nextest run -p agent-cli --test base pack_cmd::`。绿 同命令。

### P15-T37

**流程当工具、别的语言的脚本也能叫工具** · 批 3 · 无 kind · M · 71 轮 · 扩选替删组控 · [原件 L6](../../tasks/p15-3-tools.json#L6) · 另审，若采纳在原批骨架前定兼容面，批 3

- 设计 [模块 11.9](10-modules.md#L987)，[读](../../tasks/p15-3-tools.json#L18) `tools-14-2`、`tools-14-1`、`auto-11`。T-122 的 flow: 和 run 加 uses。
- 卡约 对话调用已发布流程，批准等待跨重启只交回一次结果，外部程序回调受同一权限与去重约束。拒绝 恢复时重建待办并再次发送已经确认的邮件。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 8 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) PAK-08。片 packs-3。功能点名 —，例名反查 —，场景 —。

**另审增量**　原约　published_flow_is_called_like_a_tool 与 killed_program_starts_over 走两种恢复路径。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。严格任务在启动流程工具及外部程序回调前核发布版本、实际依赖和父调用范围。未列出的子流程不得先创建运行再回滚，程序重启不能重置绑定。理由与反例　只看外层工具名会漏掉内部派工或程序重连后的新能力。
**验收差异**　`review_t37_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。分组一，许可流程 v1 完成一次，换同名 v2 后旧调用创建子任务零个。分组二，run 加 uses 的外部程序回调只在范围内执行，撤权后再连为零，旧发送回执仍只一份。取证 `crates/agent-std/tests/tools/packs_run_calls.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-T35、P15-W17、P15-W18。隐式等 P15-G07。解锁 P15-X17。
- [上游](../../tasks/p15-3-tools.json#L59) `flow` ← P15-W18、`drive` ← P15-T34、`wire` ← P15-T33、`uses` ← P15-T35、`for_place` ← P15-E27。直接使用者 —。
- 写集 owns `crates/agent-std/src/script/process.rs`。edits `crates/agent-std/src/script/named.rs`、`crates/agent-std/src/setup/packs/run.rs`、`crates/agent-runner/src/tools/flow.rs`。tests `crates/agent-std/tests/tools/packs_run_calls.rs`、`crates/agent-runner/tests/tools/flow_as_tool.rs`。[change](../../tasks/p15-3-tools.json#L65) 3 项，[write](../../tasks/p15-3-tools.json#L69) 1 项。
- 整卡附项 [verify](../../tasks/p15-3-tools.json#L7) 49、[benign](../../tasks/p15-3-tools.json#L55) 1、[evidence](../../tasks/p15-3-tools.json#L56) 1。[挑战 3](../../tasks/_p15-challenges.json#L502)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-tools.json#L71) 1=4,5、2=6、3=7、4=1,2,3。组外 8。[点名](../../tasks/p15-3-tools.json#L19) 1 `published_flow_is_called_like_a_tool`、2 `flow_that_waits_for_you_keeps_its_own_way`、3 `unpublished_flow_is_refused`、4 `outside_program_calls_back_through_the_gate`、5 `outside_program_cannot_leave_its_list`、6 `bad_line_from_the_program_ends_it`、7 `killed_program_starts_over`、8 `plain_run_tool_is_unchanged` ✓。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test tools packs_run_calls:: && cargo nextest run -p agent-runner --features testkit --test tools flow_as_tool::`。绿 同命令。

### P15-T28

**音视频包、media 工具** · 批 4 · 无 kind · L · 81 轮 · 选组控 · [原件 L125](../../tasks/p15-4-tools.json#L125) · 原批 4

- 设计 [模块 11.10](10-modules.md#L1002)，[读](../../tasks/p15-4-tools.json#L137) `tools-12-2`、`route-14`、`tools-7`。T-82 到 T-84。
- 卡约 媒体操作登记派生关系，失败清除半成品，私密附件不得发给普通服务。拒绝 转换失败后将半份文件登记为可用附件。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 15 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) TOOL-09、PAK-09、CAT-05。片 packs-4。功能点名 16.4，例名反查 16.4，场景 —。

**保留理由**　参数没经 shell，文件名却被 ffmpeg 当成选项、协议或序号。用 `half_output_removed` 锁住“看工作区，重做一次”的实际结果。与 `media_pack_absent_changes_nothing` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 转换失败后将半份文件登记为可用附件 仍能过，重开此卡断言与实跑证据。

- 等 P15-M37。隐式等 P15-G08、P15-X46。解锁 P15-X21、P15-X30。
- [上游](../../tasks/p15-4-tools.json#L206) `抽帧、转格式、剪、找静音全靠它，自己不写编解码`、`Media` ← P15-M37、`derive` ← P15-T10、`data_check.py` ← P15-T16、`lacks` ← P15-T05。直接使用者 —。
- 写集 owns `crates/agent-std/src/tools/media.rs`、`packs/media/pack.toml`、`packs/media/tools/media_file.py`、`packs/media/skills/media/SKILL.md`、`packs/media/examples/summarize_recording.md`、`packs/media/tests/eval.jsonl`、`packs/media/tests/faults.jsonl`。edits `crates/agent-std/src/setup/build.rs`。tests `crates/agent-std/tests/tools/tools_media.rs`、`crates/agent-std/tests/tools/packs_media.rs`、`crates/agent-std/tests/tools/os_media.rs`。[change](../../tasks/p15-4-tools.json#L212) 1 项，[write](../../tasks/p15-4-tools.json#L214) 7 项。
- 整卡附项 [benign](../../tasks/p15-4-tools.json#L202) 1、[evidence](../../tasks/p15-4-tools.json#L203) 1。[挑战 4](../../tasks/_p15-challenges.json#L494)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-tools.json#L222) 1=1,2,3,4、2=5,6,11、3=8,9,10、4=7、5=12,13、6=14,15。[点名](../../tasks/p15-4-tools.json#L138) 1 `frames_and_subtitles`、2 `no_subtitle_track_says_so`、3 `frames_are_capped_at_200`、4 `file_names_are_not_run_by_a_shell`、5 `media_ops_cover_audio_cut_crop_resize`、6 `png_converts_to_jpg`、7 `long_audio_split_and_join`、8 `not_configured_says_key`、9 `speak_and_image_results_are_derived_files`、10 `private_chat_is_not_sent_to_a_normal_service`、11 `half_output_removed`、12 `media_pack_absent_changes_nothing`、13 `attachment_line_offers_the_media_pack`、14 `long_media_tools_pass_tool_suite`、15 `each_pack_enable_and_run`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test tools tools_media:: packs_media:: os_media::`。绿 同命令。

### P15-T39

**浏览器画面，看得到，能接手** · 批 4 · 无 kind · L · 81 轮 · 替控复 · [原件 L6](../../tasks/p15-4-tools.json#L6) · 原批 4

- 设计 [模块 11.4](10-modules.md#L915)，[读](../../tasks/p15-4-tools.json#L18) `tools-8`、`act-2-4`、`runner-14`、`base-9-2`。T-139、T-140。T-58 那句话里多出来的一条路。runner.md R-195 里“你在网页上拿着”那一样。
- 卡约 人工接管期间拦代理操作，交还前清密码并复核账号，旧批准失效。拒绝 交还后沿用切换账号前的批准。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 18 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) TOOL-06。片 hands-4。功能点名 —，例名反查 —，场景 —。

**保留理由**　谁拿着浏览器，几件事挨得近时记乱，旧的 hold 还管用、超时以后还被拦。用 `browser_dies_while_you_hold_it` 锁住“Look。Input。agent 叫 browser_navigate”的实际结果。与 `look_never_starts_a_browser` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 交还后沿用切换账号前的批准 仍能过，重开此卡断言与实跑证据。

- 等 P15-R14、P15-T31。隐式等 P15-G08。解锁 P15-S42、P15-X21。
- [上游](../../tasks/p15-4-tools.json#L99) `import` ← P15-T13、`secrets.mjs` ← P15-T31、`browser.mjs` ← P15-T12、`session_is_idle` ← P15-R14、`held` ← P15-G08。直接使用者 P15-S42。
- 写集 owns `packs/web/tools/screen.mjs`。edits `packs/web/tools/browser.mjs`、`packs/web/tools/identity.mjs`、`crates/agent-std/src/tools/browser.rs`、`crates/agent-runner/src/exec/session.rs`、`crates/agent-std/tests/tools/packs_web_handoff.rs`、`tests/world/shop.py`。tests `crates/agent-std/tests/tools/packs_web_screen.rs`、`crates/agent-runner/tests/tools/browser_hold.rs`。[change](../../tasks/p15-4-tools.json#L105) 6 项，[write](../../tasks/p15-4-tools.json#L112) 1 项。
- 整卡附项 [benign](../../tasks/p15-4-tools.json#L95) 3、[evidence](../../tasks/p15-4-tools.json#L96) 1。[挑战 4](../../tasks/_p15-challenges.json#L504)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-tools.json#L114) 1=1,2,14、2=3,4,5、3=6,7,8、4=9,10,11,12、5=13、6=15,16、7=17、8=18。[点名](../../tasks/p15-4-tools.json#L19) 1 `look_returns_the_page_it_is_on`、2 `look_never_starts_a_browser`、3 `touches_reach_the_page_in_order`、4 `a_sign_in_popup_becomes_the_current_tab`、5 `a_dialog_is_shown_and_answered`、6 `agent_is_refused_while_you_hold_it`、7 `a_call_in_flight_finishes_first`、8 `the_last_take_wins`、9 `a_few_clicks_keep_the_page_and_make_no_identity`、10 `login_without_an_identity_is_kept_at_give_back`、11 `give_back_rereads_the_account_and_voids_approvals`、12 `typed_password_is_cleared_before_give_back`、13 `typed_keys_leave_no_trace`、14 `model_cannot_call_the_screen_tool`、15 `ten_quiet_minutes_give_it_back`、16 `browser_dies_while_you_hold_it`、17 `a_session_you_hold_is_not_closed`、18 `no_screen_points_to_the_console`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test tools packs_web_screen:: packs_web_handoff:: && cargo nextest run -p agent-runner --features testkit --test tools browser_hold::`。绿 同命令。
