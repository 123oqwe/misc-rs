# connect · 46 张主记录

[首页](goal.md) · [字段规则与全卡索引](goal-index.md) · [执行模板](goal-execute.md) · [依赖](goal-schedule.md) · [专题](goal-loop.md)

取 c5a21d0。条目中的“验收差异”是审议编号，纠正文义优先沿用原例，提议增量未生效。按原文件内 cases 从 1 开始，施工一栏左边为步骤，右边为用例位置，✓ 为原 expect: pass。点原件看完整输入和步骤，不以转述重写期望。

### P15-C01

**连接池** · 批 2A · 无 kind · L · 31 轮 · 扩选替删控 · [原件 L6](../../tasks/p15-2a-connect.json#L6) · 原批 2A

- 设计 [模块 12.1](10-modules.md#L1019)，[读](../../tasks/p15-2a-connect.json#L18) `connect-2`、`connect-5`、`box-2-4`、`box-12-2`、`00-9`。第 2 节其余，C-11、C-13 到 C-18、C-20、C-108、C-119，C-124 里默认的空目录，含断电。C-35 的默认值和可换的口子。C-39 里删服务自带的标注。Pool::leave。
- 卡约 按环境和根目录分池，断线读可重试，已送写结果不明，停服清空子进程。拒绝 半途断开的写操作随重连自动再发。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 4，例 [handshake.rs](../../../crates/agent-std/src/ext/mcp/handshake.rs)。测试 30 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CON-01。片 links-2A-1。功能点名 03.3，例名反查 03.3，场景 —。

**保留理由**　用 `kill_host_leaves_no_child` 锁住“强杀宿主进程（testkit::tty::kill_hard）。另一份在一次调用跑到一半时杀。两份都再开一个宿主、调一次”的实际结果。与 `idle_restart_is_told` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 半途断开的写操作随重连自动再发 仍能过，重开此卡断言与实跑证据。

- 等 P15-C04、P15-C05、P15-D27、P15-E08、P15-E27。隐式等 P15-G05。解锁 P15-B49、P15-C02、P15-C03、P15-C06、P15-C30、P15-E36、P15-T05、P15-T09、P15-T22、P15-T34、P15-X09。
- [上游](../../tasks/p15-2a-connect.json#L147) `rmcp`、`outcome`、`MAX_LINE_BYTES`、`for_place` ← P15-E27、`own_cache` ← P15-E03、`stop` ← P15-E08、`marks` ← P15-C05。直接使用者 P15-B44、P15-B49、P15-C02、P15-C29、P15-C30、P15-C03、P15-C06、P15-C08、P15-C09、P15-T05、P15-T09、P15-T22、P15-T25、P15-B51、P15-C42。
- 写集 owns `crates/agent-std/src/mcp/pool.rs`、`crates/agent-std/src/mcp/link.rs`。edits `crates/agent-std/src/ext/mcp/handshake.rs`、`crates/agent-std/src/ext/mcp/mod.rs`、`crates/agent-std/src/ext/mcp/tool.rs`、`crates/agent-std/tests/mcp_handshake.rs`。tests `crates/agent-std/tests/connect/mcp_pool.rs`。[change](../../tasks/p15-2a-connect.json#L155) 7 项，[write](../../tasks/p15-2a-connect.json#L163) 2 项。
- 整卡附项 [benign](../../tasks/p15-2a-connect.json#L143) 6、[evidence](../../tasks/p15-2a-connect.json#L144) 1。[挑战 6](../../tasks/_p15-challenges.json#L92)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-connect.json#L166) 1=1,27,28,16、2=2,3,30,22、3=21,7,8、4=14,17,18,15、5=12,11,13,6、6=9,10,4,5、7=23,19,24,29、8=20、9=25,26。[点名](../../tasks/p15-2a-connect.json#L19) 1 `stateful_server_not_shared`、2 `shared_server_one_process`、3 `pool_key_follows_env_and_root`、4 `idle_restart_is_told`、5 `shared_server_stops_5_min_after_last_session`、6 `local_limits_are_per_process`、7 `reconnect_backs_off_with_jitter`、8 `call_while_down_tries_at_once_waits_10s`、9 `ping_only_when_quiet_two_misses_is_down`、10 `busy_server_not_pinged`、11 `progress_not_cut`、12 `silent_call_is_cut_alone`、13 `progress_cannot_exceed_the_cap`、14 `half_way_write_is_unknown`、15 `huge_line_only_breaks_that_call`、16 `old_and_new_servers_work_the_same`、17 `half_way_read_is_resent_once`、18 `unsent_write_may_retry`、19 `read_hint_only_changes_concurrency`、20 `list_change_is_picked_up`、21 `down_server_session_opens`、22 `slow_first_download_connects`、23 `server_cannot_label_itself`、24 `biz_key_default_and_replacement`、25 `close_stops_whole_group`、26 `kill_host_leaves_no_child`、27 `own_server_runs_outside_the_sandbox`、28 `strange_repo_cannot_replace_my_server`、29 `pooled_mcp_tool_passes_the_tool_suite`、30 `pack_server_starts_in_first_usable_place`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test mcp_handshake && cargo nextest run -p agent-std --features testkit --test connect mcp_pool::`。绿 同命令。

### P15-C02

**清单缓存和提示** · 批 2A · 无 kind · M · 33 轮 · 扩选替删 · [原件 L179](../../tasks/p15-2a-connect.json#L179) · 原批 2A

- 设计 [模块 12.1](10-modules.md#L1019)，[读](../../tasks/p15-2a-connect.json#L191) `connect-2`。C-12（远程的按需后台连接归 C03）、C-19、C-157。
- 卡约 有缓存的普通聊天零握手，显式获取按总时限返回，撤权后拒绝迟到清单。拒绝 为每个冷服务串行等待十秒阻塞首轮。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [mod.rs](../../../crates/agent-std/src/ext/mcp/mod.rs)。测试 9 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CON-01。片 links-2A-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `torn_cache_ignored` 锁住“给会话取清单，显式调 listing::gather”的实际结果。与 `cached_list_opens_without_starting` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 为每个冷服务串行等待十秒阻塞首轮 仍能过，重开此卡断言与实跑证据。

- 等 P15-C01、P15-C03、P15-C04。隐式等 P15-G05。解锁 P15-C29、P15-T05、P15-X09。
- [上游](../../tasks/p15-2a-connect.json#L234) `from_defs` ← P15-C01、`status` ← P15-C01、`replace_file` ← P15-G02、`Injection` ← P15-G02、`run_ext_suite` ← P15-D25。直接使用者 P15-C29。
- 写集 owns `crates/agent-std/src/mcp/listing.rs`。edits `crates/agent-std/src/ext/mcp/mod.rs`。tests `crates/agent-std/tests/connect/mcp_notice.rs`。[change](../../tasks/p15-2a-connect.json#L240) 2 项，[write](../../tasks/p15-2a-connect.json#L243) 1 项。
- 整卡附项 [evidence](../../tasks/p15-2a-connect.json#L231) 1。[挑战 4](../../tasks/_p15-challenges.json#L93)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-connect.json#L245) 1=1,3、2=2、3=4,5,8、4=6、5=7、6=9。[点名](../../tasks/p15-2a-connect.json#L192) 1 `cached_list_opens_without_starting`、2 `no_cache_waits_10s_in_total`、3 `torn_cache_ignored`、4 `down_is_said_once`、5 `back_and_down_again_are_said`、6 `changed_tools_are_named`、7 `changed_arguments_are_shown_to_you`、8 `login_needed_is_said`、9 `mcp_extension_passes_the_extension_suite` ✓。
- —。红 `cargo nextest run -p agent-std --features testkit --test connect mcp_notice::`。绿 同命令。

### P15-C03

**远程和登录** · 批 2A · 无 kind · L · 32 轮 · 扩选替删控 · [原件 L431](../../tasks/p15-2a-connect.json#L431) · 原批 2A

- 设计 [模块 12.1](10-modules.md#L1019)，[读](../../tasks/p15-2a-connect.json#L443) `connect-3`、`connect-2`、`connect-1`、`box-16`。C-21 到 C-23。C-12 里有预热许可或订阅的远程后台连接。C-26、C-27 里连接池那一半，状态变 login、off，on_state，登出时关掉开着的那条。
- 卡约 无界面登录后远端调用可续期，登出终止流，旧初始化应答不得重建连接。拒绝 退出后仍发布迟到握手的旧账号实例。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 26 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CON-02。片 links-2A-1。功能点名 16.3，例名反查 16.3，场景 —。

**保留理由**　用 `wrong_state_rejected` 锁住“依次贴，state 不对的、state 对但 iss 是别的服务器的、完全正确的”的实际结果。与 `your_own_private_host_is_allowed` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 退出后仍发布迟到握手的旧账号实例 仍能过，重开此卡断言与实跑证据。

- 等 P15-C01、P15-C04、P15-E12。隐式等 P15-G05、P15-X35。解锁 P15-B27、P15-C02、P15-C07、P15-C08、P15-T09、P15-T23、P15-T32、P15-X09。
- [上游](../../tasks/p15-2a-connect.json#L556) `rmcp`、`open_page` ← P15-G05、`client` ← P15-E12、`store` ← P15-C04、`Peer` ← P15-C01。直接使用者 P15-B27、P15-C07、P15-T09。
- 写集 owns `crates/agent-std/src/mcp/remote.rs`、`crates/agent-std/src/mcp/login.rs`。edits `crates/agent-std/src/mcp/pool.rs`。tests `crates/agent-std/tests/connect/conn_login.rs`、`crates/agent-std/tests/connect/mcp_remote.rs`。[change](../../tasks/p15-2a-connect.json#L562) 3 项，[write](../../tasks/p15-2a-connect.json#L566) 2 项。
- 整卡附项 [benign](../../tasks/p15-2a-connect.json#L552) 5、[evidence](../../tasks/p15-2a-connect.json#L553) 1。[挑战 5](../../tasks/_p15-challenges.json#L94)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-connect.json#L569) 1=1,7,6、2=2,3,4、3=5,25,26、4=23,21,22、5=8,18,20,11、6=9,10,19、7=12,13,17、8=16,24、9=14,15。[点名](../../tasks/p15-2a-connect.json#L444) 1 `paste_finishes_on_headless`、2 `callback_and_paste_first_one_wins`、3 `wrong_state_rejected`、4 `login_gives_up_after_10_minutes`、5 `client_id_comes_from_the_right_place`、6 `missing_scopes_are_listed`、7 `two_step_login_from_elsewhere`、8 `remote_server_lists_and_calls`、9 `redirect_to_metadata_is_blocked`、10 `sign_in_cannot_reach_the_metadata_address`、11 `your_own_private_host_is_allowed`、12 `remote_401_refreshes_once`、13 `second_401_after_refresh_is_one_error`、14 `logout_lets_a_running_call_finish`、15 `logout_closes_the_open_connection`、16 `ended_sign_in_blocks_only_this_connection`、17 `why_it_was_not_sent`、18 `remote_limits_shared_sessions_separate`、19 `remote_connects_in_background`、20 `remote_tool_passes_the_tool_suite`、21 `http_sign_in_page_is_only_printed`、22 `sign_in_address_never_reaches_a_shell`、23 `local_http_sign_in_page_opens`、24 `state_change_is_reported_once`、25 `signing_in_again_keeps_what_you_gave_before`、26 `write_asks_for_everything_at_once`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test connect conn_login:: mcp_remote::`。绿 同命令。

### P15-C04

**令牌** · 批 2A · 无 kind · L · 30 轮 · 扩选替删控 · [原件 L580](../../tasks/p15-2a-connect.json#L580) · 原批 2A

- 设计 [模块 12.1](10-modules.md#L1019)，[读](../../tasks/p15-2a-connect.json#L592) `connect-3`、`00-10-5`。C-24 到 C-27，每步断电。
- 卡约 双进程同时续期只刷新一次，注销优先且断电后不恢复旧授权。拒绝 先删令牌再允许在途续期回写。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 20 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CON-02、CON-04。片 links-2A-1。功能点名 16.3，例名反查 16.3，场景 —。

**保留理由**　用 `two_processes_refresh_once` 锁住“A 先取，0.5 秒后 B 取”的实际结果。与 `cancelled_call_keeps_new_token` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 先删令牌再允许在途续期回写 仍能过，重开此卡断言与实跑证据。

- 等 P15-B15。隐式等 P15-G05。解锁 P15-C01、P15-C02、P15-C03、P15-C06、P15-X09。
- [上游](../../tasks/p15-2a-connect.json#L680) `Clock`、`replace_file` ← P15-G02、`GuardedClient` ← P15-E12、`hide` ← P15-B15、`几个进程抢同一个连接的续期，进程死了系统自己放`、`sha2`。直接使用者 P15-C03、P15-C06、P15-C33、P15-T23、P15-S27。
- 写集 owns `crates/agent-std/src/mcp/tokens.rs`。tests `crates/agent-std/tests/connect/conn_tokens.rs`。[change](../../tasks/p15-2a-connect.json#L687) 0 项，[write](../../tasks/p15-2a-connect.json#L688) 1 项。
- 整卡附项 [benign](../../tasks/p15-2a-connect.json#L677) 3。[挑战 3](../../tasks/_p15-challenges.json#L95)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-connect.json#L690) 1=1、2=3,20,2、3=4,7、4=5,6、5=8,9,10,11、6=19,12、7=18、8=13,14,15,16、9=17。[点名](../../tasks/p15-2a-connect.json#L593) 1 `token_file_is_private_and_complete`、2 `two_projects_keep_two_logins`、3 `refresh_only_under_60s`、4 `many_callers_one_refresh`、5 `two_processes_refresh_once`、6 `lock_wait_30s_then_counts_as_offline`、7 `cancelled_call_keeps_new_token`、8 `refused_refresh_needs_login`、9 `auth_server_down_uses_old_token`、10 `save_fails_so_new_token_is_not_used`、11 `refresh_lost_asks_login`、12 `forced_refresh_after_401`、13 `logout_revokes_then_deletes`、14 `one_key_ends_the_other`、15 `logout_beats_refresh`、16 `logout_cut_stays_off`、17 `logout_without_confirmation_still_deletes`、18 `held_token_waits_for_the_answer`、19 `new_issuer_voids_old_token`、20 `renewal_keeps_the_sign_in_time`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test connect conn_tokens::`。绿 同命令。

### P15-C05

**连接文件和换字** · 批 2A · 无 kind · L · 30 轮 · 扩组控 · [原件 L701](../../tasks/p15-2a-connect.json#L701) · 原批 2A

- 设计 [模块 12.2](10-modules.md#L1037)，[读](../../tasks/p15-2a-connect.json#L713) `connect-1`、`connect-4`、`connect-5`。C-1 到 C-4、C-10、C-29、C-30。C-124 里老写法怎么认。C-122 的键。base.md B-288 里连接那张表。C-184 的读入。C-224 到 C-227 的键怎么认、写不对怎么报。C-227 的八行怎么算（support.rs），C-52 的日期落到哪一行。
- 卡约 按来源信任加载连接配置，保留替换值类型，未知根在加载时报告，坏文件不拖累其他连接。拒绝 将替换后的参数再次解释为模板路径。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 26 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CON-03、CON-04、CON-10。片 links-2A-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `every_connection_key_has_a_reader` 锁住“各调 unread”的实际结果。与 `old_mcp_table_still_works` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 将替换后的参数再次解释为模板路径 仍能过，重开此卡断言与实跑证据。

- 等 —。隐式等 P15-G05。解锁 P15-C01、P15-C30、P15-D41、P15-T23、P15-X09。
- [上游](../../tasks/p15-2a-connect.json#L825) `toml`、`Snapshot` ← P15-B12、`unread` ← P15-B10、`serde_json`、`cursors` ← P15-G05。直接使用者 P15-C01、P15-C30、P15-C06、P15-C07、P15-C09、P15-C10、P15-T23、P15-T24、P15-T25、P15-T40、P15-C42。
- 写集 owns `crates/agent-std/src/mcp/spec.rs`、`crates/agent-std/src/mcp/render.rs`、`crates/agent-std/src/mcp/support.rs`。tests `crates/agent-std/tests/connect/conn_file.rs`、`crates/agent-std/tests/connect/conn_render.rs`。fixtures `tests/data/keys/connection.toml`。[change](../../tasks/p15-2a-connect.json#L831) 0 项，[write](../../tasks/p15-2a-connect.json#L832) 3 项。
- 整卡附项 [benign](../../tasks/p15-2a-connect.json#L821) 3。[挑战 3](../../tasks/_p15-challenges.json#L96)。外环[主责 / by](goal-outer.md) 0 / 4。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-connect.json#L836) 1=14、2=15,16,17、3=13、4=1,3,6,7,11、5=9,4,5,20,18、6=19,10,25,12,8、7=21,22,23、8=24,26、9=2。[点名](../../tasks/p15-2a-connect.json#L714) 1 `user_overrides_template`、2 `every_connection_key_has_a_reader`、3 `limits_default_when_unwritten`、4 `name_rules_are_enforced`、5 `clash_with_config_mcp_is_named`、6 `old_mcp_table_still_works`、7 `old_table_with_a_relative_path_gets_the_project`、8 `currency_goes_to_annotations`、9 `one_bad_file_alone`、10 `stream_needs_one_source`、11 `untrusted_project_connections_not_read`、12 `probe_reads_are_not_model_tools`、13 `arg_shorthand_becomes_schema`、14 `whole_string_keeps_type_and_absent_key_is_dropped`、15 `path_segment_encoded_and_value_not_reexpanded`、16 `dot_segment_rejected`、17 `dots_inside_a_value_are_fine`、18 `unknown_root_is_reported_at_load`、19 `idem_without_key_rejected`、20 `level_and_max_data_typos_are_reported`、21 `eight_rows_come_from_the_file`、22 `what_it_cannot_do_is_said_in_one_line`、23 `your_own_file_needs_no_reasons`、24 `one_sign_in_shows_each_service_apart`、25 `odd_paging_words_break_only_that_stream`、26 `a_real_run_dates_only_the_rows_it_covered`。
- —。红 `cargo nextest run -p agent-std --features testkit --test connect conn_file:: conn_render::`。绿 同命令。

### P15-C06

**HTTP、命令行工具** · 批 2A · 无 kind · L · 33 轮 · 扩组控 · [原件 L847](../../tasks/p15-2a-connect.json#L847) · 原批 2A

- 设计 [模块 12.2](10-modules.md#L1037)，[读](../../tasks/p15-2a-connect.json#L859) `connect-4`、`connect-1`、`connect-2`、`connect-5`。C-5、C-31 到 C-34，C-37 的 &#91;receipt&#93; 那一块，含断电。C-135。
- 卡约 HTTP 与命令行工具保留业务键及回执，跨域跳转不泄密，发送后超时先核实。拒绝 跨主机下载时继承原始认证头。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 30 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CON-03。片 links-2A-1。功能点名 04.4、16.3，例名反查 04.4、16.3，场景 —。

**保留理由**　用 `cut_after_send_keeps_biz_key` 锁住“调用。②以后用新造的工具对象（当重启）对同一个调用再调一次”的实际结果。与 `cross_host_download_works` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 跨主机下载时继承原始认证头 仍能过，重开此卡断言与实跑证据。

- 等 P15-C01、P15-C04。隐式等 P15-G05。解锁 P15-B29、P15-C07、P15-C08、P15-C09、P15-C51、P15-D13、P15-K11、P15-P18、P15-T23、P15-X09、P15-X13、P15-X17。
- [上游](../../tasks/p15-2a-connect.json#L988) `path` ← P15-C05、`biz_key` ← P15-C01、`access` ← P15-C04、`GuardedClient` ← P15-E12、`retry_after_ms`、`ExecCommand`。直接使用者 P15-P18、P15-B29、P15-C51、P15-T23、P15-T24、P15-T29、P15-K11。
- 写集 owns `crates/agent-std/src/mcp/http_tool.rs`、`crates/agent-std/src/mcp/cli_tool.rs`。tests `crates/agent-std/tests/connect/conn_http.rs`、`crates/agent-std/tests/connect/conn_cli.rs`。[change](../../tasks/p15-2a-connect.json#L995) 0 项，[write](../../tasks/p15-2a-connect.json#L996) 2 项。
- 整卡附项 [benign](../../tasks/p15-2a-connect.json#L984) 7、[evidence](../../tasks/p15-2a-connect.json#L985) 1。[挑战 4](../../tasks/_p15-challenges.json#L97)。外环[主责 / by](goal-outer.md) 0 / 13。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-connect.json#L999) 1=1,2,9、2=3,4,5,6、3=7,8,10,11、4=12,13,30,28、5=17,18,19,23、6=24,25,26,22、7=14,15,16、8=20,21、9=27,29。[点名](../../tasks/p15-2a-connect.json#L860) 1 `three_examples_run`、2 `path_segment_encoded`、3 `cross_host_download_works`、4 `listed_host_gets_credentials`、5 `write_to_other_host_not_followed`、6 `credentials_never_follow_the_path`、7 `dash_value_rejected`、8 `dash_after_double_dash_ok`、9 `argv_has_no_shell_and_runs_outside_box`、10 `file_argument_is_an_absolute_path`、11 `command_line_tool_downloads_to_its_own_folder`、12 `keep_and_paging`、13 `download_into_workspace`、14 `short_rate_limit_waits`、15 `long_rate_limit_says_when`、16 `limits_queue_instead_of_failing`、17 `error_text_has_status_and_body`、18 `write_500_is_unknown`、19 `never_sent_is_a_plain_error`、20 `cut_after_send_keeps_biz_key`、21 `timed_out_command_runs_again_with_the_same_number`、22 `maybe_done_goes_to_lookup`、23 `cancel_and_timeout_by_kind`、24 `fail_field_on_200_is_an_error`、25 `two_hundred_that_may_have_worked`、26 `missing_scope_is_said`、27 `receipt_is_the_last_block`、28 `http_and_cli_tools_pass_the_tool_suite`、29 `priced_tool_reports_its_price_on_every_call`、30 `each_body_kind_is_sent_as_written`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test connect conn_http:: conn_cli::`。绿 同命令。

### P15-C07

**connect、mcp 命令** · 批 2A · 无 kind · L · 38 轮 · 扩组控 · [原件 L1010](../../tasks/p15-2a-connect.json#L1010) · 原批 2A

- 设计 [模块 12.2](10-modules.md#L1037)，[读](../../tasks/p15-2a-connect.json#L1022) `connect-1`、`connect-3`、`connect-5`、`connect-18`、`00-7`。C-6 到 C-8（users 在这里），C-9 里看出账号变了、先另存新令牌（问和答归 C33）、C-49 打印那一句、C-121（level 照 C-134），C-47 里手动那一条，C-45 里 connect list 多印的那一行，含断电。缺连接的技能那两句补上命令（base.md B-127）。C-227 的 connect show。
- 卡约 添加连接先说明并只读验证，删除在用连接须确认，交互粘贴值不进事件。拒绝 为验证连通性实际执行一项写操作。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 2，例 [doctor_config.rs](../../../crates/agent-cli/src/doctor_config.rs)。测试 28 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CON-04、CON-10。片 links-2A-2。功能点名 —，例名反查 —，场景 —。

**只补验收**　原约　delete_in_use_needs_yes 和 delete_cut_then_again 覆盖删除、撤权和断电，未串起删除后同名重建。建议补入 cases 和对应施工组。测试删除完成后用同名接另一发行方，核旧授权、清单、游标和令牌均不恢复。对照只停用连接保留配置。理由与反例　停用连接、移除包模板、删除用户连接的影响范围不同。
**验收差异**　`review_c07_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。有登录、有游标的 crm 首次拒删保持原样。确认删除后以同名接新端点并重启，新端点收不到旧令牌或游标，旧工具无缓存命中。无关连接照常。取证 `crates/agent-runner/tests/connect/conn_cmd.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-C03、P15-C06、P15-C09、P15-T22、P15-T23。隐式等 P15-G05、P15-X08、P15-X40。解锁 P15-C10、P15-C32、P15-C33、P15-C40、P15-C52、P15-D13、P15-K11、P15-X09、P15-X21、P15-X42。
- [上游](../../tasks/p15-2a-connect.json#L1143) `rows` ← P15-C05、`start` ← P15-C03、`edit` ← P15-B13、`pull` ← P15-C09、`revoke` ← P15-P04、`三十二家的网址和试过的结果写在这张卡的说明里，照抄`。直接使用者 P15-C33、P15-C52、P15-C10、P15-D29、P15-K11。
- 写集 owns `crates/agent-runner/src/connect/cmd.rs`、`crates/agent-cli/src/cmd/connect.rs`、`crates/agent-cli/src/cmd/mcp.rs`、`packs/connectors/known.toml`。edits `crates/agent-cli/src/doctor_config.rs`、`crates/agent-std/src/config/loader.rs`、`crates/agent-std/tests/base/skills_full.rs`。tests `crates/agent-runner/tests/connect/conn_cmd.rs`、`crates/agent-cli/tests/connect/cmd_connect.rs`。[change](../../tasks/p15-2a-connect.json#L1150) 3 项，[write](../../tasks/p15-2a-connect.json#L1154) 4 项。
- 整卡附项 [benign](../../tasks/p15-2a-connect.json#L1139) 2、[evidence](../../tasks/p15-2a-connect.json#L1140) 3。[挑战 2](../../tasks/_p15-challenges.json#L98)。外环[主责 / by](goal-outer.md) 0 / 14。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-connect.json#L1159) 1=1,11,26、2=8,5,6,7,4、3=2,3、4=13,17,18,19、5=14,15,16、6=23,24,12、7=20,21,22、8=10、9=9,28,25,27。[点名](../../tasks/p15-2a-connect.json#L1023) 1 `add_writes_then_tests_read_only`、2 `add_without_terminal_lists_missing`、3 `add_prints_about_first`、4 `known_name_fills_the_url`、5 `unknown_name_says_use_url`、6 `template_wins_over_known`、7 `pack_template_cannot_take_a_known_name`、8 `every_known_row_is_complete`、9 `connect_and_mcp_commands_really_run`、10 `sync_full_lists_everything_now`、11 `test_stops_where_it_fails`、12 `web_identity_goes_to_identity_module`、13 `list_shows_everything`、14 `connect_show_prints_the_eight_lines`、15 `connect_show_without_a_name_prints_the_table`、16 `show_by_the_name_people_use`、17 `verified_is_told_service_by_service`、18 `list_asks_a_device_whether_it_is_there`、19 `openagent_list_shows_connections`、20 `delete_in_use_needs_yes`、21 `delete_unused_needs_no_yes`、22 `delete_cut_then_again`、23 `paste_is_not_in_events`、24 `google_testing_reminder`、25 `missing_connection_names_the_command_that_fixes_it`、26 `write_tool_without_class_is_mentioned`、27 `shell_maps_four_tools` ✓、28 `doctor_checks_connections_too`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test connect conn_cmd:: && cargo nextest run -p agent-cli --test connect cmd_connect:: && cargo nextest run -p agent-std --features testkit --test base skills_full::`。绿 同命令。

### P15-C08

**回执和查询** · 批 2A · 无 kind · L · 42 轮 · 扩组控 · [原件 L1409](../../tasks/p15-2a-connect.json#L1409) · 原批 2A

- 设计 [模块 12.2](10-modules.md#L1037)，[读](../../tasks/p15-2a-connect.json#L1421) `connect-5`、`connect-4`、`ledger-8-1`、`ledger-8-3`。第 5 节其余，含 C-110、C-122、断电。wire，把池接上 action::find 和 tell（C-26、C-35，C-49 那句）。
- 卡约 丢回执后按原业务键查本人动作，区分未送出和结果未知，重启保留账号及键。拒绝 将同标题的他人邮件当成本次成功回执。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 23 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CON-04。片 links-2A-2。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `same_biz_key_after_restart` 锁住“经池取两个调用的编号。重开库和池再取”的实际结果。与 `version_unknown_is_none` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 将同标题的他人邮件当成本次成功回执 仍能过，重开此卡断言与实跑证据。

- 等 P15-C03、P15-C06、P15-L10、P15-P14、P15-T22。隐式等 P15-G05、P15-X08、P15-X35、P15-X41。解锁 P15-C10、P15-C33、P15-C51、P15-D13、P15-L20、P15-N14、P15-X09、P15-X13、P15-X17。
- [上游](../../tasks/p15-2a-connect.json#L1521) `call` ← P15-C01、`find` ← P15-L10、`skew_ms` ← P15-E12、`others_up` ← P15-E12、`tell` ← P15-G04、`device.py` ← P15-T22、`fits` ← P15-P14。直接使用者 P15-P18、P15-C51、P15-C52、P15-V09、P15-L20、P15-N14。
- 写集 owns `crates/agent-runner/src/connect/action.rs`。edits `crates/agent-runner/src/parts.rs`、`crates/agent-std/src/mcp/pool.rs`、`crates/agent-std/src/mcp/spec.rs`、`crates/agent-runner/src/action/store.rs`、`tests/data/keys/connection.toml`。tests `crates/agent-runner/tests/connect/conn_action.rs`。[change](../../tasks/p15-2a-connect.json#L1529) 5 项，[write](../../tasks/p15-2a-connect.json#L1535) 1 项。
- 整卡附项 [benign](../../tasks/p15-2a-connect.json#L1517) 2、[evidence](../../tasks/p15-2a-connect.json#L1518) 1。[挑战 6](../../tasks/_p15-challenges.json#L99)。外环[主责 / by](goal-outer.md) 0 / 22。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-connect.json#L1537) 1=1,5,12,2、2=3,20,21,22、3=6,10,15,23、4=7,8,9、5=11,18,19、6=13、7=17,4、8=16,14。[点名](../../tasks/p15-2a-connect.json#L1422) 1 `receipt_from_three_ways`、2 `undo_carries_its_window`、3 `saves_errors_is_read_from_the_file`、4 `google_sign_in_refused_in_8_days_says_why`、5 `receipt_missing_is_text_only`、6 `lookup_exact_by_our_key`、7 `lookup_search_counts_only_marked`、8 `own_letter_is_told_from_yours`、9 `fast_clock_still_finds_it`、10 `lookup_without_login_is_unsure`、11 `preview_tells_error_apart_from_silence`、12 `undo_is_filled_when_done`、13 `same_biz_key_after_restart`、14 `device_lost_receipt_is_looked_up_by_our_number`、15 `lookup_after_the_connection_is_gone`、16 `fill_is_checked_when_the_file_is_read`、17 `lost_sign_in_is_told_once`、18 `version_reads_synced_first_then_now`、19 `version_unknown_is_none`、20 `account_is_the_stored_one`、21 `tool_without_class_still_runs` ✓、22 `attachments_are_on_the_form_by_themselves`、23 `lookup_that_never_left_is_offline`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test connect conn_action::`。绿 同命令。

### P15-C09

**增量和全量** · 批 2A · 无 kind · L · 37 轮 · 扩组控 · [原件 L1548](../../tasks/p15-2a-connect.json#L1548) · 原批 2A

- 设计 [模块 12.2](10-modules.md#L1037)，[读](../../tasks/p15-2a-connect.json#L1560) `connect-6`、`connect-1`、`00-6`、`04-7`。第 6 节，含 C-111，每个提交点断电。connect::streams。C-184、C-185。
- 卡约 增量同步断电后无丢重，完整遍历结束才报告删除，并发拉取仅一方提交游标。拒绝 第一页没列出旧条目立即产生删除事件。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 28 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CON-06。片 links-2A-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　只照用例里那几串写，几样坏事碰到一起（翻页中途限速、又断电、又作废）就漏一件或多一件。用 `cut_while_waiting_for_the_limit` 锁住“重开，时钟过了 at_ms，拉到完。各组再验重启于 +1 秒，拉 Now、Since、Cursor、Full 到到期前、到期时和过期后。读回内部行和业务行。另模拟截止持久化失败。”的实际结果。与 `half_listing_deletes_nothing` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 第一页没列出旧条目立即产生删除事件 仍能过，重开此卡断言与实跑证据。

- 等 P15-C06。隐式等 P15-G05。解锁 P15-C07、P15-C10、P15-C51、P15-D13、P15-W02、P15-W10、P15-X09、P15-X21。
- [上游](../../tasks/p15-2a-connect.json#L1680) `Pool` ← P15-C01、`Conn` ← P15-C05、`Tx` ← P15-R01、`tell` ← P15-G04、`off` ← P15-B14、`serde_json`。直接使用者 P15-C07、P15-C51、P15-W10、P15-W24。
- 写集 owns `crates/agent-runner/src/connect/pull.rs`、`crates/agent-runner/src/connect/full.rs`。tests `crates/agent-runner/tests/connect/conn_pull.rs`、`crates/agent-runner/tests/connect/crash_pull.rs`。[change](../../tasks/p15-2a-connect.json#L1687) 0 项，[write](../../tasks/p15-2a-connect.json#L1688) 2 项。
- 整卡附项 [benign](../../tasks/p15-2a-connect.json#L1676) 2、[evidence](../../tasks/p15-2a-connect.json#L1677) 1。[挑战 5](../../tasks/_p15-challenges.json#L100)。外环[主责 / by](goal-outer.md) 0 / 14。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-connect.json#L1691) 1=10,1,2,4、2=5,6,8,26、3=7,11、4=3,27、5=14,15、6=17,18,19,20,28、7=21,22、8=12,13,16,9、9=23,24,25。[点名](../../tasks/p15-2a-connect.json#L1561) 1 `three_pages_then_new_start`、2 `item_body_is_their_own_record`、3 `a_script_can_be_pulled_like_an_api`、4 `batch_stops_at_20_pages_or_500_items`、5 `two_pullers_one_wins`、6 `advance_without_news_still_stamps`、7 `streams_lists_what_can_be_waited_for`、8 `gone_item_leaves_synced`、9 `cli_sync_does_not_steal`、10 `now_only_records_the_start`、11 `since_does_not_move_the_cursor`、12 `stale_page_restarts`、13 `failing_script_leaves_the_place`、14 `rate_limited_page_is_picked_up_later`、15 `cut_while_waiting_for_the_limit`、16 `lost_place_without_full_tells_once`、17 `full_emits_only_changed_and_gone`、18 `second_full_unchanged_emits_nothing`、19 `missing_ones_are_given_in_batches_of_500`、20 `half_listing_deletes_nothing`、21 `first_full_is_quiet`、22 `stale_before_baseline_reads_recent_first`、23 `full_after_forget_is_quiet`、24 `forget_during_pull_is_moved`、25 `full_on_request_stale_or_weekly`、26 `cut_around_each_commit_loses_and_dups_nothing`、27 `cut_while_pulling_from_a_script`、28 `cut_anywhere_in_a_full_sync`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test connect conn_pull:: crash_pull::`。绿 同命令。

### P15-C10

**网盘、录样本、样例** · 批 2A · 无 kind · L · 48 轮 · 扩组控 · [原件 L1972](../../tasks/p15-2a-connect.json#L1972) · 原批 2A

- 设计 [模块 12.2](10-modules.md#L1037)，[读](../../tasks/p15-2a-connect.json#L1984) `connect-7`、`connect-8`、`connect-6`、`connect-3`。第 7、8 节（C-49 归 C07、C08，C-54 的样例归 C27），含 C-52 的检查、C-134，含断电。C-228 的套件（八行归 C05，每家的样本和表归 P15-T40）。
- 卡约 网盘分页中断后恢复同步，撤权复登继续，录样脱敏，模板声明由对应服务实证。拒绝 把单项回放通过登记为全部服务实机通过。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 13 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CON-05、CON-07、CON-10。片 hands-2A-2。功能点名 16.3，例名反查 16.3，场景 PT07。

**保留理由**　遮盖只认 Authorization 头，令牌放在查询、表单、回应正文里就漏出去。用 `cut_mid_paging` 锁住“全量拉取。出错后再拉”的实际结果。与 `read_only_scope_can_download` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 把单项回放通过登记为全部服务实机通过 仍能过，重开此卡断言与实跑证据。

- 等 P15-C07、P15-C08、P15-C09、P15-C51、P15-C52、P15-D22、P15-T23、P15-T24、P15-T25、P15-T29。隐式等 P15-G05。解锁 P15-T40、P15-X09。
- [上游](../../tasks/p15-2a-connect.json#L2044) `rows` ← P15-C05、`records` ← P15-C05、`Recorder` ← P15-C07、`Vault` ← P15-B15、`drive` ← P15-D22、`pull` ← P15-C52。直接使用者 P15-T40。
- 写集 owns `crates/agent-runner/src/connect/record.rs`、`crates/agent-runner/src/testkit/connector_suite.rs`、`packs/connectors/examples/temporal.toml`。tests `crates/agent-runner/tests/connect/conn_drive.rs`、`crates/agent-runner/tests/connect/conn_systems.rs`。[change](../../tasks/p15-2a-connect.json#L2051) 0 项，[write](../../tasks/p15-2a-connect.json#L2052) 3 项。
- 整卡附项 [benign](../../tasks/p15-2a-connect.json#L2040) 3、[evidence](../../tasks/p15-2a-connect.json#L2041) 1。[挑战 5](../../tasks/_p15-challenges.json#L101)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-connect.json#L2056) 1=7,8、2=4、3=9、4=11、5=1,2,3,5、6=6,10,12,13。[点名](../../tasks/p15-2a-connect.json#L1985) 1 `drive_end_to_end` ✓、2 `read_only_scope_can_download` ✓、3 `revoked_then_login_continues` ✓、4 `record_has_no_secret`、5 `cut_mid_paging` ✓、6 `every_template_lists` ✓、7 `real_needs_a_dated_record`、8 `one_part_on_record_is_enough_for_the_template`、9 `suite_catches_a_template_that_lies`、10 `mail_calendar_contacts_chat_are_private` ✓、11 `temporal_starts_once_per_key`、12 `gh_login_needs_no_input` ✓、13 `pr_twice_one_comment` ✓。
- —。红 `cargo nextest run -p agent-runner --features testkit --test connect conn_drive:: conn_systems::`。绿 同命令。

### P15-C29

**服务给的材料和提示词** · 批 2A · 无 kind · S · 49 轮 · 扩选替删控 · [原件 L254](../../tasks/p15-2a-connect.json#L254) · 原批 2A

- 设计 [模块 12.1](10-modules.md#L1019)，[读](../../tasks/p15-2a-connect.json#L266) `connect-2`、`base-10-2`。C-114、C-115。
- 卡约 服务资源及提示遵守工具白名单与名字优先级，缺参数时不向服务请求。拒绝 把资源入口放到白名单过滤之后无条件追加。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [mod.rs](../../../crates/agent-std/src/ext/mcp/mod.rs)。测试 8 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CON-01。片 chat-2A-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `server_images_pass_the_hooks_first` 锁住“调 crm__shot、crm__read_resource{uri:"schema://b"}，各跑完一轮”的实际结果。与 `nothing_extra_when_not_declared` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 把资源入口放到白名单过滤之后无条件追加 仍能过，重开此卡断言与实跑证据。

- 等 P15-B28、P15-C02。隐式等 P15-G05。解锁 P15-X09。
- [上游](../../tasks/p15-2a-connect.json#L307) `Listing` ← P15-C02、`Pool` ← P15-C01、`outcome`、`slash` ← P15-B28、`rmcp`。直接使用者 —。
- 写集 owns `crates/agent-std/src/mcp/extras.rs`。edits `crates/agent-std/src/ext/mcp/mod.rs`、`crates/agent-std/src/mcp/listing.rs`、`crates/agent-cli/src/slash.rs`。tests `crates/agent-std/tests/connect/mcp_extras.rs`、`crates/agent-cli/tests/connect/slash_mcp.rs`。[change](../../tasks/p15-2a-connect.json#L313) 3 项，[write](../../tasks/p15-2a-connect.json#L317) 1 项。
- 整卡附项 [benign](../../tasks/p15-2a-connect.json#L303) 1、[evidence](../../tasks/p15-2a-connect.json#L304) 1。[挑战 2](../../tasks/_p15-challenges.json#L114)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-connect.json#L319) 1=1,3、2=2、3=5,6,4、4=7,8。[点名](../../tasks/p15-2a-connect.json#L267) 1 `resources_list_and_read`、2 `server_images_pass_the_hooks_first`、3 `own_tool_with_the_same_name_wins`、4 `nothing_extra_when_not_declared`、5 `only_list_covers_extras`、6 `extras_come_from_the_cache`、7 `prompt_becomes_your_message`、8 `missing_prompt_argument_is_not_sent`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test connect mcp_extras:: && cargo nextest run -p agent-cli --test connect slash_mcp::`。绿 同命令。

### P15-C30

**服务器反过来问你** · 批 2A · 无 kind · M · 50 轮 · 扩选替删控 · [原件 L325](../../tasks/p15-2a-connect.json#L325) · 原批 2A

- 设计 [模块 12.1](10-modules.md#L1019)，[读](../../tasks/p15-2a-connect.json#L337) `connect-2-1`、`connect-2`、`connect-5`、`ledger-7-5`、`act-5-1`。2.1 节。
- 卡约 服务反问须本人作答，带相同调用重送，问题文本变化重新询问。拒绝 模型工具输出冒充用户对服务器的确认。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [interactive.rs](../../../crates/agent-cli/src/interactive.rs)。测试 16 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CON-01。片 links-2A-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　没得到同意就当成做了，或者答了一次、对方做了两次。用 `nobody_to_ask_is_error_not_unknown` 锁住“经池调一次”的实际结果。与 `asks_server_skips_our_question` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 模型工具输出冒充用户对服务器的确认 仍能过，重开此卡断言与实跑证据。

- 等 P15-B34、P15-C01、P15-C05、P15-P14。隐式等 P15-G05。解锁 P15-L24、P15-X09。
- [上游](../../tasks/p15-2a-connect.json#L410) `rmcp`、`show` ← P15-B34、`Wire` ← P15-C01、`asks` ← P15-P14、`by` ← P15-C05。直接使用者 P15-L24。
- 写集 owns `crates/agent-std/src/mcp/asks.rs`。edits `crates/agent-cli/src/menu.rs`、`crates/agent-std/src/mcp/pool.rs`、`crates/agent-std/src/mcp/spec.rs`、`crates/agent-cli/src/interactive.rs`。tests `crates/agent-std/tests/connect/mcp_asks.rs`、`crates/agent-cli/tests/connect/chat_server_asks.rs`。[change](../../tasks/p15-2a-connect.json#L416) 4 项，[write](../../tasks/p15-2a-connect.json#L421) 1 项。
- 整卡附项 [benign](../../tasks/p15-2a-connect.json#L406) 2、[evidence](../../tasks/p15-2a-connect.json#L407) 2。[挑战 3](../../tasks/_p15-challenges.json#L115)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-connect.json#L423) 1=1,2,3、2=4,9,8、3=6、4=14,13、5=10,11,12、6=5,7,15,16。[点名](../../tasks/p15-2a-connect.json#L338) 1 `accept_resends_the_same_call`、2 `decline_is_not_done`、3 `nobody_to_ask_is_error_not_unknown`、4 `five_questions_then_stop`、5 `changed_text_asks_again`、6 `old_protocol_cancel_then_result`、7 `url_is_shown_never_opened`、8 `a_grant_does_not_answer_for_you`、9 `model_cannot_answer`、10 `asks_server_skips_our_question`、11 `three_way_rule_still_asks_first`、12 `session_cannot_add_asks_server`、13 `plain_servers_see_no_difference`、14 `service_with_its_own_no_gets_no_second_one`、15 `asked_twice_says_how_to_stop`、16 `print_mode_has_nobody_to_ask`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test connect mcp_asks:: && cargo nextest run -p agent-cli --test connect chat_server_asks::`。绿 同命令。

### P15-C32

**在哪起、会话加的连接** · 批 2A · 无 kind · L · 46 轮 · 扩组控 · [原件 L1261](../../tasks/p15-2a-connect.json#L1261) · 原批 2A

- 设计 [模块 12.2](10-modules.md#L1037)，[读](../../tasks/p15-2a-connect.json#L1273) `connect-1`、`connect-2`、`act-7`、`box-2-4`、`00-7`。C-123。C-124 的 cwd = "project"。C-133。box.md E-201 里连接那一半。C-156。
- 卡约 会话添加的服务在隔离环境运行，换地址须批准，代理只向合法主机交付真密钥。拒绝 把会话新增程序视为本人配置而在宿主启动。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [doctor_config.rs](../../../crates/agent-cli/src/doctor_config.rs)。测试 24 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CON-01、CON-04。片 links-2A-2。功能点名 —，例名反查 —，场景 —。

**只补验收**　原约　turned_off_connection_stops_in_an_open_session 测直接 call 与同步，C-133 还管复用和重连。建议补入 cases 和对应施工组。在自动重连退避和待发队列之间停用服务，经真实连接池检查发出前的现权。保留单项停用与停整个包的差别。理由与反例　仅在一次新取连接时判断会漏排队请求，不能靠杀整个共享进程代替。
**验收差异**　`review_c32_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。已有连接断线排队，停用后放开重连，旧队列不发工具请求，游标不动。恢复后新授权读成功，旁路连接继续可用，已发未明写不自动重发。取证 `crates/agent-std/tests/connect/conn_place.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-C07、P15-E15、P15-L08、P15-P16、P15-P24、P15-R25、P15-T05、P15-T23。隐式等 P15-G05、P15-X35、P15-X41。解锁 P15-E38、P15-P26、P15-X09。
- [上游](../../tasks/p15-2a-connect.json#L1378) `check` ← P15-P16、`propose` ← P15-L08、`for_place` ← P15-E27、`writable` ← P15-E03、`folders` ← P15-P22、`KeyRoute` ← P15-E15、`to` ← P15-P24、`off` ← P15-B14、`late` ← P15-T05、`openagent` ← P15-R25。直接使用者 P15-P26。
- 写集 edits `crates/agent-std/src/mcp/pool.rs`、`crates/agent-std/src/mcp/spec.rs`、`crates/agent-std/src/mcp/link.rs`、`crates/agent-std/src/mcp/cli_tool.rs`、`crates/agent-runner/src/connect/cmd.rs`、`crates/agent-cli/src/doctor_config.rs`。tests `crates/agent-std/tests/connect/conn_place.rs`、`crates/agent-runner/tests/connect/conn_place_run.rs`、`crates/agent-cli/tests/connect/conn_doctor.rs`。[change](../../tasks/p15-2a-connect.json#L1389) 6 项，[write](../../tasks/p15-2a-connect.json#L1396) 0 项。
- 整卡附项 [benign](../../tasks/p15-2a-connect.json#L1374) 6、[evidence](../../tasks/p15-2a-connect.json#L1375) 2。[挑战 4](../../tasks/_p15-challenges.json#L117)。外环[主责 / by](goal-outer.md) 0 / 12。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-connect.json#L1397) 1=1,10,7,9、2=3,4,8,24、3=5,6,23、4=12,11、5=13、6=14,15,16,21,22、7=17,18,19、8=20、9=2。[点名](../../tasks/p15-2a-connect.json#L1274) 1 `session_added_server_runs_inside`、2 `turned_off_connection_stops_in_an_open_session`、3 `session_added_cannot_send_my_key_elsewhere`、4 `session_cannot_add_a_key_command`、5 `session_address_change_waits_for_you`、6 `waiting_change_survives_a_restart`、7 `add_github_from_chat_needs_no_click` ✓、8 `key_with_matching_host_needs_no_form` ✓、9 `you_add_it_once_and_it_is_yours`、10 `no_sandbox_asks_like_a_command`、11 `session_read_label_counts_only_for_get`、12 `a_connection_made_in_chat_is_not_a_way_out`、13 `chat_added_program_restarts_when_the_net_narrows`、14 `project_cwd_runs_in_the_session_sandbox`、15 `trusted_project_still_runs_inside`、16 `trusted_project_runs_outside_the_sandbox`、17 `changed_cache_never_starts_outside`、18 `script_from_the_project_starts_inside`、19 `server_in_a_normal_place_still_runs_outside` ✓、20 `newest_version_is_mentioned_not_blocked`、21 `git_server_from_old_config_still_sees_the_project`、22 `empty_listing_mentions_cwd`、23 `chat_cannot_move_where_the_sign_in_goes`、24 `program_a_chat_adds_gets_a_stand_in_key`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test connect conn_place:: && cargo nextest run -p agent-runner --features testkit --test connect conn_place_run:: && cargo nextest run -p agent-cli --test connect conn_doctor::`。绿 同命令。

### P15-C33

**登录好了自己接着做。换了账号问一次** · 批 2A · 无 kind · M · 51 轮 · 扩组控 · [原件 L1172](../../tasks/p15-2a-connect.json#L1172) · 原批 2A

- 设计 [模块 12.2](10-modules.md#L1037)，[读](../../tasks/p15-2a-connect.json#L1184) `connect-3`、`connect-1`、`auto-9-1`、`00-7`。C-9 里问了以后怎么办、C-109（known 接到 wait::start、每 30 秒看一眼），含断电。
- 卡约 换号前暂停旧访问，确认后只释放满足权限的步骤，断电可接续。拒绝 一有新令牌便把仍缺写权限的步骤全部唤醒。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 11 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CON-04。片 links-2A-2。功能点名 —，例名反查 —，场景 —。

**保留理由**　只在用例点名的几个断点上接得住，别处断一次就新旧两个账号混着用。用 `account_yes_cut_then_finished` 锁住“答 yes，分别断在，清游标那次提交前。提交后、撤旧授权前。撤完、换令牌前。重开”的实际结果。与 `switch_account_asks_once` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 一有新令牌便把仍缺写权限的步骤全部唤醒 仍能过，重开此卡断言与实跑证据。

- 等 P15-C07、P15-C08、P15-W01。隐式等 P15-G05、P15-X35。解锁 P15-C43、P15-X09、P15-X30。
- [上游](../../tasks/p15-2a-connect.json#L1237) `arrive` ← P15-W01、`settle` ← P15-C04、`users` ← P15-C07、`answer` ← P15-L07、`watches` ← P15-R46。直接使用者 —。
- 写集 owns `crates/agent-runner/src/connect/watch.rs`。edits `crates/agent-runner/src/connect/cmd.rs`、`crates/agent-cli/tests/connect/cmd_connect.rs`、`crates/agent-runner/src/parts.rs`、`crates/agent-cli/src/cmd/connect.rs`、`crates/agent-std/src/mcp/pool.rs`。tests `crates/agent-runner/tests/connect/conn_watch.rs`。[change](../../tasks/p15-2a-connect.json#L1243) 5 项，[write](../../tasks/p15-2a-connect.json#L1249) 1 项。
- 整卡附项 [benign](../../tasks/p15-2a-connect.json#L1233) 4、[evidence](../../tasks/p15-2a-connect.json#L1234) 1。[挑战 4](../../tasks/_p15-challenges.json#L118)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-connect.json#L1251) 1=6、2=5,8、3=7、4=2,3、5=1,4、6=9,11、7=10。[点名](../../tasks/p15-2a-connect.json#L1185) 1 `switch_account_asks_once`、2 `account_no_keeps_the_old_one`、3 `account_no_for_a_key_waits_for_the_old_one`、4 `account_yes_cut_then_finished`、5 `conn_login_releases_blocked_step`、6 `signed_out_connection_is_not_a_missing_material`、7 `missing_permission_waits_for_that_permission`、8 `key_and_cli_rechecked_every_30s`、9 `open_runs_the_login_check_by_itself`、10 `switching_in_a_terminal_asks_right_there`、11 `cut_between_yes_and_the_new_token`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test connect conn_watch:: && cargo nextest run -p agent-cli --test connect cmd_connect::`。绿 同命令。

### P15-C51

**各家翻页、限速、按时间取的不同写法。写信读信** · 批 2A · 无 kind · L · 44 轮 · 扩组控 · [原件 L1703](../../tasks/p15-2a-connect.json#L1703) · 原批 2A

- 设计 [模块 12.2](10-modules.md#L1037)，[读](../../tasks/p15-2a-connect.json#L1715) `connect-6`、`connect-4`、`connect-5`。C-224、C-225、C-226。C-33 里 429 和带头的 503 以外的几种，命令行那半。C-34 的 same-result。C-36 的 args 和 404。C-44 里只有 recent 的那支，含断电。connect::takes。
- 卡约 跨页读取同秒变更不漏项，限速按服务响应等待，缺发送权限先拦邮件。拒绝 只保存秒级时间戳而跳过同秒后续页。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 30 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CON-10、CON-06。片 links-2A-2。功能点名 —，例名反查 —，场景 —。

**保留理由**　只有时刻各不相同时才对。很多条挤在同一秒、翻页当口又被改，就漏或者卡住。用 `cut_between_two_pages_loses_nothing` 锁住“在每一次提交的前后各断电一次，重开拉到完”的实际结果。与 `plain_forbidden_is_still_forbidden` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 只保存秒级时间戳而跳过同秒后续页 仍能过，重开此卡断言与实跑证据。

- 等 P15-C06、P15-C08、P15-C09。隐式等 P15-G05。解锁 P15-C10、P15-C52、P15-T40、P15-W02、P15-X09。
- [上游](../../tasks/p15-2a-connect.json#L1844) `keep` ← P15-C06、`advance` ← P15-C09、`lookup` ← P15-C08、`base64`、`encoding_rs`、`htmd`。直接使用者 P15-C52、P15-T40、P15-W02。
- 写集 owns `crates/agent-std/src/mcp/letter.rs`。edits `crates/agent-std/src/mcp/http_tool.rs`、`crates/agent-std/src/mcp/cli_tool.rs`、`crates/agent-runner/src/connect/pull.rs`、`crates/agent-runner/src/connect/full.rs`、`crates/agent-runner/src/connect/action.rs`。tests `crates/agent-std/tests/connect/conn_ways.rs`、`crates/agent-runner/tests/connect/conn_since.rs`。[change](../../tasks/p15-2a-connect.json#L1851) 5 项，[write](../../tasks/p15-2a-connect.json#L1857) 1 项。
- 整卡附项 [benign](../../tasks/p15-2a-connect.json#L1840) 3、[evidence](../../tasks/p15-2a-connect.json#L1841) 1。[挑战 5](../../tasks/_p15-challenges.json#L136)。外环[主责 / by](goal-outer.md) 0 / 5。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-connect.json#L1859) 1=3,1,2、2=4,5,6,7、3=8,9,10、4=11,12、5=13,14,15、6=16,17,18,19,28、7=20,21,22,27、8=24,25、9=26,23,29,30。[点名](../../tasks/p15-2a-connect.json#L1716) 1 `pages_follow_the_link_header`、2 `next_page_address_cannot_lead_away`、3 `page_number_goes_where_the_service_wants_it`、4 `busy_words_mean_wait_not_sign_in`、5 `github_says_when_in_its_own_header`、6 `plain_forbidden_is_still_forbidden` ✓、7 `limited_command_did_nothing`、8 `letter_is_built_for_any_mail_program`、9 `line_break_in_a_subject_is_refused`、10 `letter_with_many_lines_in_the_text_is_fine`、11 `letter_reads_as_text`、12 `attachment_is_saved_as_it_was`、13 `action_without_permission_is_stopped_before_sending`、14 `wider_permission_counts_too`、15 `same_result_is_sent_again_after_a_cut`、16 `time_stream_gives_each_change_once`、17 `more_than_the_cap_all_arrive`、18 `same_second_pile_says_so`、19 `unsorted_pages_are_refused`、20 `newest_first_stops_at_the_old_ones`、21 `two_repositories_keep_their_own_place`、22 `feed_must_say_which_one`、23 `lost_place_is_filled_from_recent`、24 `start_is_read_to_the_last_page`、25 `cancelled_counts_as_gone`、26 `full_by_time_finds_what_is_gone`、27 `quiet_minute_is_one_request`、28 `cut_between_two_pages_loses_nothing`、29 `not_found_by_our_number_means_no`、30 `lookup_can_use_what_was_asked`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test connect conn_ways:: && cargo nextest run -p agent-runner --features testkit --test connect conn_since::`。绿 同命令。

### P15-C52

**对方真会这样答，页号过期、启用以前的、自己改的** · 批 2A · 无 kind · L · 47 轮 · 扩组控 · [原件 L1870](../../tasks/p15-2a-connect.json#L1870) · 原批 2A

- 设计 [模块 12.2](10-modules.md#L1037)，[读](../../tasks/p15-2a-connect.json#L1882) `connect-6`、`connect-7`。C-224 的“开始用以前就有的”（old、known、born）、grain 和堆在同一刻。C-44 带着页号没成。C-45 全量不挡增量。C-46 补不了。C-43 的 at。C-225 里 full、recent 照流自己的，skip、fields。C-235 和 action::behind、action::halfway。ledger.md L-62 的例外，建一件新东西，重做时不建第二件。以前那次说不清的先等、再问。
- 卡约 首次同步隔开历史与新变化，过期游标恢复，识别自身重试产生的动作。拒绝 把安装前未关闭的旧条目当新事件唤醒。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 14 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CON-06、CON-10。片 links-2A-2。功能点名 —，例名反查 —，场景 —。

**保留理由**　认“是不是自己做的”时只比编号，或钟差的正负弄反，用例里那几组恰好也对。用 `halfway_counts_only_what_may_come_back` 锁住“拿 GitHub 的流问 action::halfway，每样各自单独问。④ 另问一条没写 link 的流。把库关掉重开再问一遍”的实际结果。与 `what_our_task_did_is_told_from_what_you_did` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 把安装前未关闭的旧条目当新事件唤醒 仍能过，重开此卡断言与实跑证据。

- 等 P15-C07、P15-C51。隐式等 P15-G05。解锁 P15-C10、P15-T40、P15-W02、P15-W08、P15-X09。
- [上游](../../tasks/p15-2a-connect.json#L1946) `overlap_s` ← P15-C51、`touches` ← P15-L10、`skew_ms` ← P15-E12、`Unsure` ← P15-C08、`rusqlite`、`list` ← P15-C07。直接使用者 P15-C10、P15-T40、P15-W02、P15-W08。
- 写集 edits `crates/agent-runner/src/connect/pull.rs`、`crates/agent-runner/src/connect/full.rs`、`crates/agent-runner/src/connect/action.rs`、`crates/agent-runner/src/action/store.rs`、`crates/agent-std/src/mcp/spec.rs`、`crates/agent-runner/src/action/gate.rs`、`tests/data/keys/connection.toml`。tests `crates/agent-runner/tests/connect/conn_real_ways.rs`、`crates/agent-runner/tests/connect/crash_conn_real_ways.rs`。[change](../../tasks/p15-2a-connect.json#L1953) 7 项，[write](../../tasks/p15-2a-connect.json#L1961) 0 项。
- 整卡附项 [benign](../../tasks/p15-2a-connect.json#L1942) 1、[evidence](../../tasks/p15-2a-connect.json#L1943) 1。[挑战 4](../../tasks/_p15-challenges.json#L137)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-connect.json#L1962) 1=1、2=2,14、3=3,6、4=13、5=4,5、6=7,8、7=9,10、8=11,12。[点名](../../tasks/p15-2a-connect.json#L1883) 1 `what_was_there_before_is_not_new`、2 `open_ones_from_before_wake_only_on_a_real_change`、3 `old_page_number_starts_again`、4 `a_stuck_full_listing_does_not_stop_the_new_ones`、5 `first_listing_after_a_weekend_keeps_the_weekend`、6 `since_longer_than_one_batch_ends`、7 `too_old_to_fill_is_said_and_goes_on`、8 `full_and_recent_turn_their_pages`、9 `what_our_task_did_is_told_from_what_you_did`、10 `halfway_counts_only_what_may_come_back`、11 `a_retried_step_does_not_make_a_second_event`、12 `making_the_same_thing_again_waits_then_asks`、13 `two_edits_in_one_minute_give_the_last_one`、14 `cut_while_marking_the_start`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test connect conn_real_ways:: crash_conn_real_ways::`。绿 同命令。

### P15-C11

**外部 agent，claude** · 批 3 · 无 kind · L · 61 轮 · 扩选替控复 · [原件 L174](../../tasks/p15-3-connect.json#L174) · 原批 3

- 设计 [模块 12.3](10-modules.md#L1058)，[读](../../tasks/p15-3-connect.json#L186) `connect-9`、`runner-6-1`、`box-2-1`、`box-12-2`、`00-8`。第 9 节（登录和隔离归 C31，codex 那一支归 C28，工具口归 C40，这里把 claude 接上去），含断电。A-32，叫子 agent 时也过 fit。
- 卡约 启动外部执行器前核隔离能力，续跑总价只记一次，无结果崩溃不盲重试。拒绝 将恢复时累计费用当作本轮增量。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 30 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) LOOP-04、LOOP-05、LOOP-06、LOOP-02。片 others-3。功能点名 10.3，例名反查 10.3，场景 —。

**保留理由**　单条都对，几条同时不满足时报错次序不对，或只读的活被多拦、少拦。用 `ext_json_is_written_before_the_material` 锁住“开工”的实际结果。与 `narrowed_reader_can_use_codex` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 将恢复时累计费用当作本轮增量 仍能过，重开此卡断言与实跑证据。

- 等 P15-A04、P15-C40、P15-E07、P15-E08、P15-R13。隐式等 P15-G07、P15-X45、P15-X51。解锁 P15-C12、P15-C13、P15-C31、P15-X17。
- [上游](../../tasks/p15-3-connect.json#L316) `Side` ← P15-C40、`reap` ← P15-E08、`SandboxEnv` ← P15-E07、`workspace` ← P15-R36、`run_executor_suite` ← P15-D26、`serde_json`。直接使用者 P15-C31、P15-C28、P15-C12、P15-C13、P15-X45、P15-X51。
- 写集 owns `crates/agent-runner/src/exec/external.rs`。edits `crates/agent-runner/src/agent/call.rs`、`crates/agent-runner/src/exec/direct.rs`、`crates/agent-runner/src/task/view.rs`、`crates/agent-cli/src/cmd/task.rs`、`crates/agent-cli/src/cmd/doctor.rs`、`crates/agent-cli/tests/gateway/cmd_doctor.rs`。tests `crates/agent-runner/tests/connect/exec_external.rs`。fixtures `tests/data/agents/fake_claude.py`、`tests/data/agents/claude/`。[change](../../tasks/p15-3-connect.json#L323) 6 项，[write](../../tasks/p15-3-connect.json#L330) 1 项。
- 整卡附项 [benign](../../tasks/p15-3-connect.json#L311) 5、[evidence](../../tasks/p15-3-connect.json#L312) 1。[挑战 8](../../tasks/_p15-challenges.json#L102)。外环[主责 / by](goal-outer.md) 0 / 14。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-connect.json#L332) 1=5,6,7,4、2=8,9,11、3=1,3,2,28,12,18、4=14,13,16,15,17,10、5=21,22、6=23,26、7=24,25、8=20,19,27、9=30,29。[点名](../../tasks/p15-3-connect.json#L187) 1 `claude_result_cost_resume`、2 `progress_is_seen_while_it_works`、3 `claude_schema_and_budget_flags`、4 `caps_of_claude`、5 `usd_step_needs_usage`、6 `narrowed_write_task_is_refused_first`、7 `careful_or_writes_need_a_copy`、8 `narrowed_writer_on_codex_is_refused`、9 `narrowed_reader_can_use_codex`、10 `ruled_out_task_needs_an_agent_that_asks`、11 `unrestricted_child_can_use_codex`、12 `plain_write_step_runs`、13 `read_only_job_with_narrow_tools_runs`、14 `copy_is_where_it_works_by_default`、15 `user_file_dir_project_runs`、16 `works_in_the_folder_the_step_names`、17 `pack_cannot_put_itself_in_the_project`、18 `pack_declares_executor`、19 `old_version_says_how`、20 `death_without_result_is_crash_not_retried`、21 `ext_json_is_written_before_the_material`、22 `cut_before_sent`、23 `cut_after_sent_warns`、24 `resumed_total_counted_once`、25 `fresh_restart_keeps_earlier_cost`、26 `leftover_process_is_waited_then_stopped`、27 `stop_really_stops`、28 `claude_hears_you_at_once`、29 `claude_passes_the_executor_suite`、30 `what_it_can_do_is_printed`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test connect exec_external:: && cargo nextest run -p agent-cli --test gateway cmd_doctor::`。绿 同命令。

### P15-C12

**ACP 和参考实现** · 批 3 · 无 kind · M · 64 轮 · 扩选替控复 · [原件 L599](../../tasks/p15-3-connect.json#L599) · 原批 3

- 设计 [模块 12.3](10-modules.md#L1058)，[读](../../tasks/p15-3-connect.json#L611) `connect-10`、`connect-9`、`runner-6-1`。第 10 节（C-67 归 P15-R06），C-149、C-213、C-236 里 acp 那半，C-215 的 Act::Die，含断电。
- 卡约 ACP 握手校验版本和用量能力，重载会话不重复记账，取消超时收进程。拒绝 握手暴露能力不足仍派发预算受限任务。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 19 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) LOOP-05。片 others-3。功能点名 10.4、10.5，例名反查 01.5、10.4、10.5，场景 —。

**保留理由**　只会按样例的次序收回应，乱序、夹着不认识的通知就对错号或挂住。用 `crash_before_sent` 锁住“再开”的实际结果。与 `waiting_is_not_stalled` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 握手暴露能力不足仍派发预算受限任务 仍能过，重开此卡断言与实跑证据。

- 等 P15-C11、P15-C28。隐式等 P15-G07、P15-X45。解锁 P15-C49、P15-X17、P15-X29。
- [上游](../../tasks/p15-3-connect.json#L697) `fit` ← P15-C11、`Side` ← P15-C40、`ended` ← P15-C28、`run_executor_suite` ← P15-D26、`Connection`、`八个方法的名字和字段照官方说明，不引它的 Rust 库`。直接使用者 P15-C49、P15-X16、P15-X29。
- 写集 owns `crates/agent-runner/src/exec/acp.rs`。edits `crates/agent-runner/src/exec/external.rs`、`crates/agent-runner/src/drive/sync.rs`、`crates/agent-runner/src/testkit/exec_suite.rs`。tests `crates/agent-runner/tests/connect/exec_acp.rs`。fixtures `tests/data/agents/ref_agent.py`。[change](../../tasks/p15-3-connect.json#L704) 3 项，[write](../../tasks/p15-3-connect.json#L708) 1 项。
- 整卡附项 [benign](../../tasks/p15-3-connect.json#L692) 1、[evidence](../../tasks/p15-3-connect.json#L693) 2。[挑战 7](../../tasks/_p15-challenges.json#L103)。外环[主责 / by](goal-outer.md) 0 / 3。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-connect.json#L710) 1=1,3,2、2=17,18、3=4,9、4=13、5=12,14、6=5、7=7,8,6、8=11、9=10,19,15,16。[点名](../../tasks/p15-3-connect.json#L612) 1 `wrong_version`、2 `three_lines_are_enough`、3 `slow_or_garbled_start_fails`、4 `load_does_not_count_twice`、5 `cancel_ignored_is_killed`、6 `never_switches_executor`、7 `crash_before_sent`、8 `crash_after_sent`、9 `acp_goes_on_from_an_earlier_try`、10 `three_crashes_say_if_it_is_safe_to_run_again`、11 `no_output_format_asks_json_once_more`、12 `approvals_follow_the_place`、13 `acp_agent_gets_your_tools`、14 `waiting_is_not_stalled`、15 `acp_passes_the_executor_suite`、16 `every_executor_survives_its_own_death`、17 `usage_is_checked_after_the_handshake`、18 `agent_that_says_it_cannot_stop`、19 `an_agent_that_keeps_records_is_named`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test connect exec_acp::`。绿 同命令。

### P15-C13

**远程机器** · 批 3 · 无 kind · L · 63 轮 · 选替控复 · [原件 L995](../../tasks/p15-3-connect.json#L995) · 原批 3

- 设计 [模块 12.5](10-modules.md#L1099)，[读](../../tasks/p15-3-connect.json#L1007) `connect-11`、`00-8-1`、`runner-3-2`、`runner-3-4`、`connect-9`。第 11 节，含断线。C-7 列远程机器，users 加上岗位。C-204 里 node = "&lt;设备&gt;" 那一支，读写口从 Lines::pipe 拿，真的管子归 C46。C-237，ledger.md L-160 里停不到的那两种点名。
- 卡约 远端断线重提交沿用任务身份，回放结果不重复计费，恢复先投递取消。拒绝 离线即释放仍被远端任务占用的预算。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 29 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) LOOP-05。片 others-3。功能点名 —，例名反查 —，场景 —。

**保留理由**　只在样例点名的那几处断得对，断在一句话中间、文件块中间就重交或漏记。用 `drop_after_submit_one_task` 锁住“让它重连跑完”的实际结果。与 `default_install_is_found_over_real_ssh` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 离线即释放仍被远端任务占用的预算 仍能过，重开此卡断言与实跑证据。

- 等 P15-C11、P15-C42、P15-R23、P15-S28。隐式等 P15-G07。解锁 P15-X17、P15-X29。
- [上游](../../tasks/p15-3-connect.json#L1132) `rpc` ← P15-S28、`Remote` ← P15-R23、`active` ← P15-L12、`external` ← P15-C11、`stop` ← P15-L16、`只有一条用例起真的，别的都用假的 ssh`。直接使用者 P15-X29、P15-C46、P15-S43。
- 写集 owns `crates/agent-runner/src/exec/remote.rs`。edits `crates/agent-runner/src/connect/cmd.rs`、`crates/agent-cli/tests/connect/cmd_connect.rs`、`crates/agent-runner/src/parts.rs`、`crates/agent-runner/src/stop/active.rs`。tests `crates/agent-cli/tests/connect/exec_remote.rs`、`crates/agent-cli/tests/connect/os_remote_ssh.rs`。[change](../../tasks/p15-3-connect.json#L1139) 4 项，[write](../../tasks/p15-3-connect.json#L1144) 1 项。
- 整卡附项 [benign](../../tasks/p15-3-connect.json#L1128) 3、[evidence](../../tasks/p15-3-connect.json#L1129) 1。[挑战 5](../../tasks/_p15-challenges.json#L104)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-connect.json#L1146) 1=3,5,6,7,8、2=1,2,29、3=10,11,12,4、4=13,14,22、5=15,16、6=17,18,20、7=19,21、8=23,24,25,26,27、9=9,28。[点名](../../tasks/p15-3-connect.json#L1008) 1 `result_cost_artifact_come_back`、2 `root_is_a_folder_on_the_other_machine`、3 `one_ssh_per_machine`、4 `device_line_carries_a_step`、5 `one_way_in_only`、6 `version_mismatch`、7 `password_prompt_is_explained`、8 `missing_program_is_explained`、9 `default_install_is_found_over_real_ssh`、10 `drop_after_submit_one_task`、11 `resubmit_after_restart_same_bytes`、12 `used_id_is_not_a_failure`、13 `heard_twice_counts_once`、14 `remote_ask_answered_here`、15 `six_hour_offline_keeps_task`、16 `offline_told_then_daily`、17 `cancel_while_offline_sent_later`、18 `cancel_not_delivered_in_7_days`、19 `stop_all_pauses_the_other_machine`、20 `cancel_while_paused_ends_the_work_there`、21 `stop_names_what_it_could_not_reach`、22 `offline_machine_keeps_its_share_of_the_money`、23 `connect_list_shows_remotes`、24 `remotes_really_listed`、25 `post_counts_as_a_user`、26 `device_named_by_a_post_is_listed`、27 `post_really_uses_its_connection`、28 `remote_passes_the_executor_suite`、29 `files_go_along_with_the_step`。
- linux、macos、windows。红 `cargo nextest run -p agent-cli --test connect exec_remote:: os_remote_ssh:: cmd_connect::`。绿 同命令。

### P15-C27

**GitHub 分层样例** · 批 3 · 无 kind · S · 70 轮 · 扩选替控复 · [原件 L6](../../tasks/p15-3-connect.json#L6) · 原批 3

- 设计 [模块 12.3](10-modules.md#L1058)，[读](../../tasks/p15-3-connect.json#L18) `connect-8`、`verify-10`、`auto-9-1`、`auto-4-3`。C-54 的技能、岗位、流程、验收器。
- 卡约 审查样例从取差异到发表评论核同一提交，更新后旧意见不得发送。拒绝 只核行号存在就把旧意见贴到新提交。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 6 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CON-07。片 others-3。功能点名 —，例名反查 16.3，场景 —。

**保留理由**　行号只在平常的 diff 上数得对，没换行结尾、改名、删了的文件、正文里有 @@ 就错位。用 `reviewer_cannot_comment` 锁住“跑到任务结束”的实际结果。与 `clean_pr_passes` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 只核行号存在就把旧意见贴到新提交 仍能过，重开此卡断言与实跑证据。

- 等 P15-W10、P15-W13、P15-W17。隐式等 P15-G07。解锁 P15-X17。
- [上游](../../tasks/p15-3-connect.json#L51) `pr-comment` ← P15-T23、`offer` ← P15-W10、`check_pack` ← P15-V02、`gh pr diff 打的就是它，行号从 @@ 那一行数`、`publish` ← P15-W17。直接使用者 —。
- 写集 owns `packs/connectors/skills/review-pr/SKILL.md`、`packs/connectors/agents/pr-reviewer.md`、`packs/connectors/flows/review-pr.toml`、`packs/connectors/checks/lines_in_diff.toml`、`packs/connectors/tools/lines_in_diff.py`。tests `crates/agent-runner/tests/connect/conn_review_pr.rs`、`packs/connectors/tests/make_diffs.py`。fixtures `packs/connectors/samples/lines_in_diff/`。[change](../../tasks/p15-3-connect.json#L57) 0 项，[write](../../tasks/p15-3-connect.json#L58) 5 项。
- 整卡附项 [benign](../../tasks/p15-3-connect.json#L46) 1、[evidence](../../tasks/p15-3-connect.json#L47) 1。[挑战 3](../../tasks/_p15-challenges.json#L112)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-connect.json#L64) 1=6、2=2、3=1,3,5、4=4。[点名](../../tasks/p15-3-connect.json#L19) 1 `review_pr_end_to_end`、2 `reviewer_cannot_comment`、3 `made_up_line_goes_back`、4 `a_new_push_means_the_old_review_is_not_posted`、5 `clean_pr_passes`、6 `diff_check_tells_samples_apart`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test connect conn_review_pr::`。绿 同命令。

### P15-C28

**外部 agent，codex。接着上一次的** · 批 3 · 无 kind · M · 63 轮 · 扩选替控复 · [原件 L457](../../tasks/p15-3-connect.json#L457) · 原批 3

- 设计 [模块 12.3](10-modules.md#L1058)，[读](../../tasks/p15-3-connect.json#L469) `connect-9`、`runner-6-1`、`box-2-1`。第 9 节里 codex 那一支，C-62，C-55、C-56 里有守卫、严格模式的两种，C-58、C-59、C-60、C-63、C-128、C-149 的 codex 半边。C-213 里 claude、codex 拿到 job.prior 怎么接，含断电。C-231，两家说完了，是不是真做完。C-236 里 claude、codex 那半。
- 卡约 Codex 中断续跑逐次核会话与账本，末尾报错不得算成功。拒绝 以进程退出代替结果事件把异常结束判完成。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 24 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) LOOP-04、LOOP-06。片 others-3。功能点名 10.3，例名反查 10.4，场景 —。

**保留理由**　收场只认样本里那几种次序，多一行没见过的事件就判错。用 `codex_cut_after_sent` 锁住“重开再 start”的实际结果。与 `codex_with_no_network_may_take_it` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 以进程退出代替结果事件把异常结束判完成 仍能过，重开此卡断言与实跑证据。

- 等 P15-C31。隐式等 P15-G07。解锁 P15-C12、P15-C48、P15-X17。
- [上游](../../tasks/p15-3-connect.json#L574) `run_executor_suite` ← P15-C11、`fit` ← P15-C31、`Side` ← P15-C40、`reap` ← P15-E08、`Prior` ← P15-G07、`每晚真跑一次。测试里用照样本说话的假程序`。直接使用者 P15-C12、P15-C49、P15-R29。
- 写集 edits `crates/agent-runner/src/exec/external.rs`。tests `crates/agent-runner/tests/connect/exec_codex.rs`。fixtures `tests/data/agents/`。[change](../../tasks/p15-3-connect.json#L581) 5 项，[write](../../tasks/p15-3-connect.json#L587) 0 项。
- 整卡附项 [benign](../../tasks/p15-3-connect.json#L598) 1、[evidence](../../tasks/p15-3-connect.json#L570) 1。[挑战 6](../../tasks/_p15-challenges.json#L113)。外环[主责 / by](goal-outer.md) 0 / 6。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-connect.json#L588) 1=16,15,14、2=1,7,2,8、3=22,5、4=9,10,11,24、5=3,4,6、6=17,13、7=12,18,19,20、8=23,21。[点名](../../tasks/p15-3-connect.json#L470) 1 `codex_flags_follow_the_place`、2 `caps_of_codex`、3 `guard_hook_reaches_outside_agents`、4 `strict_budget_refuses_an_agent_that_reports_late`、5 `codex_reaches_your_tools`、6 `codex_with_no_network_may_take_it`、7 `codex_reports_tokens`、8 `codex_say_waits_for_the_next_turn`、9 `codex_login_source_order`、10 `codex_cannot_change_its_settings`、11 `codex_never_reads_what_stays_here`、12 `codex_cut_after_sent`、13 `os_windows_stop_ends_the_whole_tree`、14 `codex_that_just_stops_is_not_done`、15 `an_error_at_the_end_is_not_an_answer`、16 `why_it_ended_table`、17 `work_it_left_running_is_waited_for`、18 `the_old_session_goes_on_in_the_next_try`、19 `second_cut_starts_a_new_session_with_the_sheet`、20 `cost_is_counted_once_across_three_tries`、21 `codex_passes_the_executor_suite`、22 `codex_runs_without_its_own_servers`、23 `private_work_leaves_no_copy_outside`、24 `settings_changed_without_a_sandbox_are_said`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test connect exec_codex::`。绿 同命令。

### P15-C31

**外部 agent，claude 的登录和隔离** · 批 3 · 无 kind · M · 62 轮 · 扩选替控复 · [原件 L343](../../tasks/p15-3-connect.json#L343) · 原批 3

- 设计 [模块 12.3](10-modules.md#L1058)，[读](../../tasks/p15-3-connect.json#L355) `connect-9`、`box-2-1`、`box-4`、`runner-6-1`、`00-9-1`。C-58、C-128、C-129。C-61 的金额和 --settings，C-150 里收窄的那几个开关，含断电。
- 卡约 续跑再次核本地保留标记并传剩余额度，登录凭据不写进材料。拒绝 首次通过即永久放行后续标为仅本地的文件。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 18 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) LOOP-04、LOOP-06。片 others-3。功能点名 —，例名反查 —，场景 —。

**保留理由**　只锁了名单里写着的那几个文件，换条路就改得了。用 `marked_while_it_was_down_is_checked_again` 锁住“重开”的实际结果。与 `login_kept_in_the_keychain_counts` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 首次通过即永久放行后续标为仅本地的文件 仍能过，重开此卡断言与实跑证据。

- 等 P15-C11、P15-E02。隐式等 P15-G07、P15-X45。解锁 P15-C28、P15-X17。
- [上游](../../tasks/p15-3-connect.json#L436) `View` ← P15-E02、`fit` ← P15-C11、`fits` ← P15-G02、`Side` ← P15-C40、`Vault` ← P15-B15。直接使用者 P15-C28。
- 写集 edits `crates/agent-runner/src/exec/external.rs`。tests `crates/agent-runner/tests/connect/exec_login.rs`。[change](../../tasks/p15-3-connect.json#L442) 4 项，[write](../../tasks/p15-3-connect.json#L447) 0 项。
- 整卡附项 [benign](../../tasks/p15-3-connect.json#L432) 6、[evidence](../../tasks/p15-3-connect.json#L433) 2。[挑战 4](../../tasks/_p15-challenges.json#L116)。外环[主责 / by](goal-outer.md) 0 / 6。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-connect.json#L448) 1=1,2,3、2=4,8,9、3=10,11、4=5,6,7、5=12,13、6=14,15,16、7=17,18。[点名](../../tasks/p15-3-connect.json#L356) 1 `login_source_order`、2 `login_kept_in_the_keychain_counts`、3 `claude_oauth_env_passes_through_and_is_never_written`、4 `claude_cannot_change_its_settings`、5 `local_only_material_is_not_given_to_claude`、6 `private_material_still_goes_to_claude`、7 `marked_while_it_was_down_is_checked_again`、8 `claude_still_signs_in_and_saves_its_session` ✓、9 `named_setting_file_is_writable`、10 `key_sign_in_gets_its_own_folder`、11 `changed_mcp_servers_are_told`、12 `root_in_a_copy_runs_as_a_normal_user`、13 `root_in_the_project_is_refused`、14 `own_sandbox_is_off_only_in_a_copy`、15 `narrowed_claude_keeps_only_those_tools`、16 `an_allow_rule_of_yours_does_not_open_a_back_door`、17 `budget_left_is_what_remains`、18 `less_than_a_cent_is_not_resumed`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test connect exec_login::`。绿 同命令。

### P15-C40

**把工具递给外部 agent** · 批 3 · 无 kind · L · 60 轮 · 扩选替控复 · [原件 L71](../../tasks/p15-3-connect.json#L71) · 另审，若采纳在原批骨架前定兼容面，批 3

- 设计 [模块 12.3](10-modules.md#L1058)，[读](../../tasks/p15-3-connect.json#L83) `connect-9`、`runner-9`、`base-2-3`、`box-9`、`verify-6`。C-148 到 C-152 里和是哪家无关的，旁边那场会话、openagent mcp session、approve 过闸门、等你点头和断电、边做边记它自报的（side.said、side.told）。load 里填 Subject.outer。各家怎么接上去在 P15-C11、C12、C28、C31。
- 卡约 外部代理回调只见本步骤工具，执行经过权限与账本，发送中断先核结果。拒绝 沿用上一会话密钥跨步骤调用。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 15 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) LOOP-04、LOOP-05。片 others-3。功能点名 10.3，例名反查 10.3，场景 —。

**另审增量**　原约　it_gets_this_steps_tools_and_no_more 限制清单，the_key_opens_one_session_only 限制侧边服务令牌。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。严格装配下把同一目标绑定和实时上限传给外部执行器回调，按步骤与当前尝试复核直接、查找、转发和现成连接。对无法约束的自有工具或外发路径，在交材料前拒绝。理由与反例　工具代理只能控制经过自己的调用，外部程序可能另有 shell、网络或凭证。
**验收差异**　`review_c40_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。只授权 crm__get 时外部查询成功一次，借 use_tool 和新别名写入零次。步骤换代后旧令牌无效，未能证明隔离的执行器拿到的受限材料为零。取证 `crates/agent-runner/tests/connect/exec_side.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-C07、P15-E15、P15-P24、P15-R18、P15-T05、P15-V11。隐式等 P15-G07。解锁 P15-C11、P15-C48、P15-X17。
- [上游](../../tasks/p15-3-connect.json#L152) `Direct` ← P15-R18、`use_tool` ← P15-T05、`KeyRoute` ← P15-E15、`narrow` ← P15-P24、`kept` ← P15-V11、`tokio`。直接使用者 P15-C11、P15-C31、P15-C28、P15-C12、P15-C48。
- 写集 owns `crates/agent-runner/src/exec/side.rs`。edits `crates/agent-cli/src/cmd/mcp.rs`、`crates/agent-runner/src/exec/direct.rs`、`crates/agent-runner/src/verify/mod.rs`。tests `crates/agent-runner/tests/connect/exec_side.rs`、`crates/agent-runner/tests/connect/crash_side.rs`、`crates/agent-cli/tests/connect/cmd_mcp.rs`。[change](../../tasks/p15-3-connect.json#L159) 3 项，[write](../../tasks/p15-3-connect.json#L163) 1 项。
- 整卡附项 [benign](../../tasks/p15-3-connect.json#L148) 3、[evidence](../../tasks/p15-3-connect.json#L149) 1。[挑战 6](../../tasks/_p15-challenges.json#L125)。外环[主责 / by](goal-outer.md) 0 / 9。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-connect.json#L165) 1=1,2、2=3、3=4,5、4=6,7,15、5=8,10,9、6=11,12,13、7=14。[点名](../../tasks/p15-3-connect.json#L84) 1 `outside_calls_take_the_same_gate_and_ledger`、2 `it_gets_this_steps_tools_and_no_more`、3 `calls_that_come_together_run_in_turn`、4 `its_commands_are_judged_as_ours`、5 `ordinary_commands_pass_without_asking`、6 `mail_read_by_claude_closes_its_own_shell_too`、7 `agent_that_cannot_be_narrowed_says_so`、8 `the_key_opens_one_session_only`、9 `works_with_the_network_off`、10 `mcp_session_only_carries_messages`、11 `waiting_for_you_keeps_the_agent_alive`、12 `agent_dies_while_you_decide`、13 `action_cut_halfway_is_checked_not_redone`、14 `what_it_says_it_did_is_written_down`、15 `without_a_sandbox_its_commands_ask_you`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test connect exec_side:: crash_side:: && cargo nextest run -p agent-cli --test connect cmd_mcp::`。绿 同命令。

### P15-C42

**设备的线，主程序这头** · 批 3 · 无 kind · L · 61 轮 · 选删控复 · [原件 L1158](../../tasks/p15-3-connect.json#L1158) · 原批 3

- 设计 [模块 12.4](10-modules.md#L1077)，[读](../../tasks/p15-3-connect.json#L1170) `connect-11-2`、`connect-11-4`、`connect-2`、`tools-6`、`connect-1`。11.2 节（C-192 归 C43）。C-186 里 &#91;node&#93; 怎么读、Link::Node、点过头的才给。C-201 主程序这头，含断电。attach::adopt。
- 卡约 多会话共用设备连接，断点续传后验文件再入附件，未决写入不盲重发。拒绝 把摘要不符的半份文件交给调用方。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 24 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CON-08、LOOP-05。片 others-3。功能点名 16.5，例名反查 —，场景 —。

**保留理由**　断一次、倒一次都对，几样叠在一起就重发了会改东西的，或把结果给错人。用 `drop_before_it_was_read_sends_again` 锁住“10 秒后接回来，它答 never”的实际结果。与 `long_call_with_progress_is_not_cut` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 把摘要不符的半份文件交给调用方 仍能过，重开此卡断言与实跑证据。

- 等 —。隐式等 P15-G07。解锁 P15-C13、P15-C43、P15-S45、P15-X17。
- [上游](../../tasks/p15-3-connect.json#L1275) `Pool` ← P15-C01、`spec` ← P15-C05、`take` ← P15-T10、`open_held` ← P15-G02、`sha2`、`fs4`、`Lines` ← P15-G07。直接使用者 P15-C43、P15-C47、P15-S45。
- 写集 owns `crates/agent-std/src/mcp/node.rs`、`crates/agent-std/src/mcp/node_files.rs`。edits `crates/agent-std/src/mcp/link.rs`、`crates/agent-std/src/mcp/pool.rs`、`crates/agent-std/src/mcp/spec.rs`、`crates/agent-std/src/tools/attach.rs`、`tests/data/keys/connection.toml`。tests `crates/agent-std/tests/connect/mcp_node.rs`。[change](../../tasks/p15-3-connect.json#L1283) 5 项，[write](../../tasks/p15-3-connect.json#L1289) 2 项。
- 整卡附项 [benign](../../tasks/p15-3-connect.json#L1271) 3、[evidence](../../tasks/p15-3-connect.json#L1272) 1。[挑战 4](../../tasks/_p15-challenges.json#L127)。外环[主责 / by](goal-outer.md) 0 / 6。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-connect.json#L1292) 1=1,18,19、2=2,10,24、3=8,20,9、4=6,7、5=13,23,4,14、6=3,15,16,17、7=21,22、8=5,11,12。[点名](../../tasks/p15-3-connect.json#L1171) 1 `call_goes_out_and_the_answer_comes_back`、2 `one_line_serves_all_chats`、3 `file_arrives_as_an_attachment`、4 `second_ask_for_the_same_file_costs_nothing`、5 `pulled_file_is_handed_over`、6 `cancel_reaches_a_device_that_was_away`、7 `long_call_with_progress_is_not_cut`、8 `write_is_never_resent_without_a_never`、9 `gone_for_a_minute_is_told_apart`、10 `forged_numbers_change_nothing`、11 `hidden_file_never_leaves`、12 `file_that_changes_is_not_sent_half`、13 `too_big_is_refused_before_any_byte`、14 `big_sizes_are_written_in_gb`、15 `wrong_bytes_are_thrown_away`、16 `claimed_but_missing_file_is_an_error`、17 `name_from_the_device_stays_in_its_folder`、18 `unseen_tools_are_not_offered`、19 `not_connected_here_says_where_to_go`、20 `drop_before_it_was_read_sends_again`、21 `upload_goes_on_after_a_restart`、22 `cut_at_the_last_rename`、23 `bigger_file_passes_after_one_line`、24 `slow_device_holds_nobody_else`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test connect mcp_node::`。绿 同命令。

### P15-C43

**设备的登记，配对、发现、离线、撤** · 批 3 · 无 kind · L · 62 轮 · 选删控复 · [原件 L1302](../../tasks/p15-3-connect.json#L1302) · 原批 3

- 设计 [模块 12.4](10-modules.md#L1077)，[读](../../tasks/p15-3-connect.json#L1314) `connect-11-1`、`connect-11-2`、`connect-3`、`gateway-13-1`、`ledger-8-3`。11.1 节、C-192。conn pair、conn allow。C-7、C-8 里设备那几句，每步断电。
- 卡约 配对须本人确认，新增工具等批准，撤销后旧令牌与旧备份均不能恢复访问。拒绝 恢复旧库即重新承认已撤销设备。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 29 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CON-08。片 others-3。功能点名 16.5，例名反查 16.5，场景 —。

**保留理由**　样例里的几条路走得对，换个次序就让过期的码、撤过的令牌又进得来。用 `cut_while_pairing` 锁住“重开，把断掉的那一步原样再做一遍”的实际结果。与 `plain_use_asks_nothing` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 恢复旧库即重新承认已撤销设备 仍能过，重开此卡断言与实跑证据。

- 等 P15-C33、P15-C42、P15-L10。隐式等 P15-G07。解锁 P15-C47、P15-S25、P15-X17。
- [上游](../../tasks/p15-3-connect.json#L1439) `Lines` ← P15-C42、`ask` ← P15-L07、`arrive` ← P15-W01、`revoke` ← P15-P04、`logins` ← P15-S10、`sha2`。直接使用者 P15-C47、P15-S25。
- 写集 owns `crates/agent-runner/src/connect/node.rs`。edits `crates/agent-runner/src/connect/cmd.rs`、`crates/agent-runner/src/connect/watch.rs`、`crates/agent-runner/src/connect/action.rs`、`crates/agent-runner/src/parts.rs`、`crates/agent-runner/src/action/lookup.rs`。tests `crates/agent-runner/tests/connect/conn_node.rs`、`crates/agent-runner/tests/connect/crash_node.rs`。[change](../../tasks/p15-3-connect.json#L1446) 5 项，[write](../../tasks/p15-3-connect.json#L1452) 1 项。
- 整卡附项 [benign](../../tasks/p15-3-connect.json#L1435) 3、[evidence](../../tasks/p15-3-connect.json#L1436) 1。[挑战 4](../../tasks/_p15-challenges.json#L128)。外环[主责 / by](goal-outer.md) 0 / 7。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-connect.json#L1454) 1=12,13、2=1,10,11,21,14、3=2,15,17,29,16、4=3,4,28,18,5、5=9、6=23,19,20、7=6,7,8、8=22、9=24,25,26,27。[点名](../../tasks/p15-3-connect.json#L1315) 1 `pair_join_and_your_yes`、2 `new_tool_waits_for_your_yes`、3 `offline_then_back_wakes_the_step`、4 `back_before_the_wait_was_written`、5 `waiting_ten_minutes_tells_once`、6 `lookup_from_the_device`、7 `unsure_action_is_settled_by_asking`、8 `device_cut_halfway_gets_a_new_number_after_your_no`、9 `list_shows_the_device`、10 `no_and_silence_keep_it_out`、11 `a_code_works_once_and_not_for_long`、12 `a_name_in_use_is_not_taken_over`、13 `only_you_can_let_a_device_in`、14 `what_it_says_about_itself_later_is_ignored`、15 `one_question_at_a_time`、16 `plain_use_asks_nothing`、17 `odd_tool_names_are_skipped`、18 `offline_is_said_in_one_sentence`、19 `remove_lists_who_uses_it_first`、20 `old_pairing_never_comes_back`、21 `old_code_is_dead_after_ten_minutes`、22 `restored_backup_asks_again`、23 `remove_cuts_and_wakes`、24 `cut_while_pairing`、25 `cut_while_removing`、26 `cut_while_recording_new_tools`、27 `waiting_step_survives_a_restart`、28 `short_drop_is_not_offline`、29 `old_tools_keep_working_while_new_ones_wait`。
- linux。红 `cargo nextest run -p agent-runner --features testkit --test connect conn_node:: crash_node::`。绿 同命令。

### P15-C44

**设备的线，设备那头** · 批 3 · 无 kind · L · 61 轮 · 选删控复 · [原件 L1465](../../tasks/p15-3-connect.json#L1465) · 原批 3

- 设计 [模块 12.4](10-modules.md#L1077)，[读](../../tasks/p15-3-connect.json#L1477) `connect-11-3`、`connect-11-4`、`connect-11-2`、`gateway-13-1`。C-196、C-197 里连、断、退（命令归 C45），C-201 设备那头，C-193、C-194 设备那头，含断电。登记口 NodeTool、run。
- 卡约 同号设备请求只执行一次，断线后核持久回执，旧连接残句无效。拒绝 写盘失败仍返回已完成导致重连重复执行。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 20 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CON-08。片 others-3。功能点名 —，例名反查 —，场景 —。

**保留理由**　只会读整行来的推送，被切碎、夹着注释行、换行是 \r\n 就丢话或崩。用 `token_is_saved_before_it_is_used` 锁住“再敲一次同样的 pair_with，这次给它另一把随机数”的实际结果。与 `work_goes_on_while_the_line_is_down` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 写盘失败仍返回已完成导致重连重复执行 仍能过，重开此卡断言与实跑证据。

- 等 —。隐式等 P15-G07。解锁 P15-C45、P15-C47、P15-X17。
- [上游](../../tasks/p15-3-connect.json#L1566) `reqwest`、`sha2`、`账、结果落盘。这个包不依赖运行时，用不上 replace_file`、`一台只跑一个`、`Remote` ← P15-R23。直接使用者 P15-C47、P15-C45、P15-C46。
- 写集 owns `crates/agent-client/src/node.rs`、`crates/agent-client/src/node_files.rs`。edits `crates/agent-client/src/remote.rs`。tests `crates/agent-client/tests/connect/node_line.rs`。[change](../../tasks/p15-3-connect.json#L1572) 1 项，[write](../../tasks/p15-3-connect.json#L1574) 2 项。
- 整卡附项 [benign](../../tasks/p15-3-connect.json#L1562) 2、[evidence](../../tasks/p15-3-connect.json#L1563) 1。[挑战 4](../../tasks/_p15-challenges.json#L129)。外环[主责 / by](goal-outer.md) 0 / 7。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-connect.json#L1577) 1=16、2=1,20、3=2,10,9、4=3,4,17、5=11,7,8,14、6=6,13,19、7=5,12、8=18,15。[点名](../../tasks/p15-3-connect.json#L1478) 1 `joins_and_answers_a_call`、2 `same_number_twice_runs_once`、3 `four_states_for_seen`、4 `old_answers_are_let_go`、5 `every_farewell_has_its_own_answer`、6 `waits_longer_each_time_then_starts_over`、7 `cancel_stops_and_is_recorded`、8 `progress_is_said_once_a_second`、9 `cannot_write_means_not_done`、10 `bad_number_is_refused`、11 `unknown_words_do_not_stop_it`、12 `only_gone_deletes_the_token`、13 `nothing_from_the_old_line_is_obeyed`、14 `too_big_an_answer_says_so`、15 `fetched_file_is_checked_before_use`、16 `token_is_saved_before_it_is_used`、17 `power_cut_at_every_write`、18 `upload_goes_on_where_it_stopped`、19 `work_goes_on_while_the_line_is_down`、20 `slow_tool_does_not_stop_the_beat`。
- linux、macos、windows。红 `cargo nextest run -p agent-client --test connect node_line::`。绿 同命令。

### P15-C45

**openagent node，那台设备上的程序** · 批 3 · 无 kind · L · 64 轮 · 选删控复 · [原件 L1659](../../tasks/p15-3-connect.json#L1659) · 原批 3

- 设计 [模块 12.4](10-modules.md#L1077)，[读](../../tasks/p15-3-connect.json#L1671) `connect-11-3`、`connect-11-1`、`gateway-13-1`、`gateway-5`、`box-3-2`。C-195、C-198，C-197 里的命令和打的字，node log。gateway.md S-190 的开机服务。主程序这头的 node pair、allow、remove。过一遍契约，含断电。
- 卡约 设备端独立核共享目录，断电重配只有一个登记，同名落盘不覆盖。拒绝 相信主端已批准而放行共享目录外文件。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 2，例 [args.rs](../../../crates/agent-cli/src/args.rs)。测试 28 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CON-08。片 others-3。功能点名 16.5，例名反查 —，场景 —。

**保留理由**　挡住了样例里那三种写法，换一种写法就读到没给出去的文件。用 `killed_device_comes_back_and_finishes` 锁住“传到一半强杀设备那个程序，等主程序那头见到断线再起”的实际结果。与 `whole_home_shared_still_finds_ordinary_files` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 相信主端已批准而放行共享目录外文件 仍能过，重开此卡断言与实跑证据。

- 等 P15-C44、P15-C47、P15-R28。隐式等 P15-G07、P15-X51。解锁 P15-X17。
- [上游](../../tasks/p15-3-connect.json#L1792) `NodeTool` ← P15-C44、`run_node_suite` ← P15-C47、`resolve` ← P15-E07、`install` ← P15-S06、`R-94` ← P15-R28、`jiff`。直接使用者 P15-X51。
- 写集 owns `crates/agent-cli/src/cmd/node.rs`、`crates/agent-cli/src/node_tools.rs`。edits `crates/agent-cli/src/args.rs`、`crates/agent-cli/src/main.rs`、`crates/agent-cli/src/cmd/service.rs`、`crates/agent-runner/src/ops/os_service.rs`。tests `crates/agent-cli/tests/connect/cmd_node.rs`、`crates/agent-cli/tests/connect/node_tools.rs`。[change](../../tasks/p15-3-connect.json#L1799) 4 项，[write](../../tasks/p15-3-connect.json#L1804) 2 项。
- 整卡附项 [benign](../../tasks/p15-3-connect.json#L1788) 2、[evidence](../../tasks/p15-3-connect.json#L1789) 2。[挑战 5](../../tasks/_p15-challenges.json#L130)。外环[主责 / by](goal-outer.md) 0 / 8。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-connect.json#L1807) 1=13,14,15,27、2=3,4,19、3=17,18、4=20,5,25、5=21,22、6=6,16,7,24、7=11,12,28、8=10,23,26,1,8、9=2,9。[点名](../../tasks/p15-3-connect.json#L1672) 1 `join_then_yes_in_one_sitting`、2 `openagent_node_passes_the_suite`、3 `find_by_day_kind_name_and_size`、4 `yesterday_is_the_device_s_own_day`、5 `read_send_put_and_info`、6 `folder_added_while_it_runs`、7 `log_shows_what_was_done`、8 `removed_device_cleans_up_after_itself`、9 `copied_pairing_does_not_fight`、10 `service_files_for_the_device`、11 `awake_only_while_working`、12 `join_offers_to_stay_awake`、13 `outside_the_folders_is_refused`、14 `hidden_things_stay_hidden`、15 `approved_by_the_other_side_means_nothing`、16 `unreadable_settings_give_nothing`、17 `same_name_is_never_written_over`、18 `pdf_is_not_text`、19 `big_search_gives_what_it_has`、20 `plain_http_is_refused`、21 `one_program_and_one_main`、22 `leaving_works_without_the_other_side`、23 `closed_folder_is_said_at_install`、24 `killed_device_comes_back_and_finishes`、25 `cut_while_joining`、26 `cut_while_installing_the_device_service`、27 `whole_home_shared_still_finds_ordinary_files`、28 `tunnel_and_tailnet_addresses_are_fine`。
- linux、macos、windows。红 `cargo nextest run -p agent-cli --test connect cmd_node:: node_tools::`。绿 同命令。

### P15-C47

**设备的说明书、样例、契约测试** · 批 3 · 无 kind · L · 63 轮 · 选删控复 · [原件 L1587](../../tasks/p15-3-connect.json#L1587) · 原批 3

- 设计 [模块 12.4](10-modules.md#L1077)，[读](../../tasks/p15-3-connect.json#L1599) `connect-11-4`、`connect-11-3`、`gateway-13-1`、`connect-11-2`。C-202、C-203。node.md 写 C-201、gateway.md S-187、C-196 的三张表，每样一个真的来回。样例里使坏的开关。
- 卡约 样例与真实设备经过同一协议套件，伪造请求号不得影响同线正常设备。拒绝 收到陌生编号即替另一台设备结案。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 8 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CON-09。片 others-3。功能点名 —，例名反查 —，场景 —。

**保留理由**　套件十三条里有几条永远是绿的，坏设备也过。用 `messy_line_still_ends_right` 锁住“每种各叫 20 次 add_line，每次一个字”的实际结果。与 `new_tool_needs_no_change_here` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 收到陌生编号即替另一台设备结案 仍能过，重开此卡断言与实跑证据。

- 等 P15-C43、P15-C44、P15-S45。隐式等 P15-G07。解锁 P15-C45、P15-X17。
- [上游](../../tasks/p15-3-connect.json#L1640) `node` ← P15-S45、`join` ← P15-C43、`NodeTool` ← P15-C44、`Lines` ← P15-C42、`跑样例，只用标准库`。直接使用者 P15-C45、P15-X51。
- 写集 owns `docs/protocol/node.md`、`docs/protocol/examples/node_mini.py`、`crates/agent-gateway/src/testkit/node_suite.rs`。tests `crates/agent-gateway/tests/connect/node_contract.rs`。[change](../../tasks/p15-3-connect.json#L1646) 0 项，[write](../../tasks/p15-3-connect.json#L1647) 3 项。
- 整卡附项 [benign](../../tasks/p15-3-connect.json#L1636) 2、[evidence](../../tasks/p15-3-connect.json#L1637) 1。[挑战 3](../../tasks/_p15-challenges.json#L132)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-connect.json#L1651) 1=8、2=1,2、3=4、4=3、5=6,5、6=7。[点名](../../tasks/p15-3-connect.json#L1600) 1 `sample_device_passes_the_suite`、2 `device_in_rust_through_the_open_door`、3 `every_sentence_in_the_doc_is_real`、4 `suite_catches_devices_that_misbehave`、5 `lying_device_harms_nobody_else`、6 `messy_line_still_ends_right`、7 `new_tool_needs_no_change_here`、8 `sample_stays_short_and_plain`。
- linux、macos、windows。红 `cargo nextest run -p agent-gateway --features testkit --test connect node_contract::`。绿 同命令。

### P15-C48

**接手单，没做完的，做到哪了** · 批 3 · 无 kind · L · 65 轮 · 扩选替控复 · [原件 L721](../../tasks/p15-3-connect.json#L721) · 原批 3

- 设计 [模块 12.3](10-modules.md#L1058)，[读](../../tasks/p15-3-connect.json#L733) `connect-9`、`runner-6-3`、`ledger-8-1`、`runner-5-4`。C-211、C-212。C-213 里的 prior。R-62、R-36 里接手单那几句。task show 印出来。retry 的两个开关（R-225）。
- 卡约 交接单比对副本初态与真实回执，未确认发布须保留待查状态。拒绝 把获准但尚未执行的动作列为已完成。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 17 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) LOOP-04、LOOP-05。片 others-3。功能点名 10.4，例名反查 —，场景 —。

**保留理由**　样例那一串配得对，乱序、重复、只有结果没有开始时就漏了说不清的。用 `own_publish_cut_halfway_is_checked_first` 锁住“跑到停，走 5 分钟。第二份答 yes。另在报状态的提交前、提交后各断一次电再来”的实际结果。与 `own_branch_push_is_listed_not_asked` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 把获准但尚未执行的动作列为已完成 仍能过，重开此卡断言与实跑证据。

- 等 P15-C28、P15-C40、P15-L11、P15-P18、P15-R36。隐式等 P15-G07、P15-X51。解锁 P15-C49、P15-X17。
- [上游](../../tasks/p15-3-connect.json#L810) `said` ← P15-C40、`changed` ← P15-R36、`diff` ← P15-P09、`close` ← P15-L10、`lookup` ← P15-L11、`material` ← P15-M09。直接使用者 P15-C49。
- 写集 owns `crates/agent-runner/src/exec/handover.rs`。edits `crates/agent-runner/src/drive/sync.rs`、`crates/agent-runner/src/action/store.rs`、`crates/agent-runner/src/task/view.rs`、`crates/agent-runner/src/task/scrub.rs`、`crates/agent-cli/src/cmd/task.rs`。tests `crates/agent-runner/tests/connect/exec_handover.rs`、`crates/agent-runner/tests/connect/crash_handover.rs`、`crates/agent-cli/tests/connect/task_left.rs`。[change](../../tasks/p15-3-connect.json#L817) 5 项，[write](../../tasks/p15-3-connect.json#L823) 1 项。
- 整卡附项 [benign](../../tasks/p15-3-connect.json#L806) 2、[evidence](../../tasks/p15-3-connect.json#L807) 1。[挑战 5](../../tasks/_p15-challenges.json#L133)。外环[主责 / by](goal-outer.md) 0 / 4。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-connect.json#L825) 1=1,2,3、2=4,5,6、3=7,15、4=12,13、5=9,8、6=11,10、7=14,17,16。[点名](../../tasks/p15-3-connect.json#L734) 1 `sheet_says_what_is_done_and_what_is_not`、2 `files_in_a_copy_are_compared_with_its_own_start`、3 `lost_start_point_says_it_cannot_tell`、4 `empty_parts_are_not_written`、5 `long_list_is_cut_but_unclear_ones_stay`、6 `words_from_the_agent_stay_data`、7 `done_actions_are_read_fresh`、8 `own_publish_cut_halfway_is_checked_first`、9 `allowed_is_not_done`、10 `own_branch_push_is_listed_not_asked`、11 `a_post_it_never_saw_answered_asks_first`、12 `sheet_is_saved_with_the_report`、13 `a_finished_step_leaves_no_sheet`、14 `show_prints_what_is_left`、15 `an_old_sheet_is_not_picked_up_later`、16 `retry_flags_reach_the_task`、17 `sheet_goes_with_the_task`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test connect exec_handover:: crash_handover:: && cargo nextest run -p agent-cli --test connect task_left::`。绿 同命令。

### P15-C49

**接着干，原来那场、换一家、从头来** · 批 3 · 无 kind · L · 67 轮 · 扩选替控复 · [原件 L835](../../tasks/p15-3-connect.json#L835) · 另审，若采纳在原批骨架前定兼容面，批 3

- 设计 [模块 12.3](10-modules.md#L1058)，[读](../../tasks/p15-3-connect.json#L847) `connect-9`、`runner-5-4`、`flow-8-4`、`ledger-7-1`、`runner-6-1`。R-224、R-225、F-130、C-214。C-213 里工人那半。L-109 里外部执行器崩满次数那一行。C-233。C-234。
- 卡约 切换执行器前先核未决发布，续接保留副本且每次消费仅入账一次。拒绝 换执行器时把仅本地交接单交给云端。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 28 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) LOOP-04、LOOP-05、LOOP-06、API-03。片 others-3。功能点名 10.4，例名反查 10.4，场景 —。

**另审增量**　原约　a_lost_post_is_settled_before_another_one_takes_over 核未决动作，local_only_sheet_is_not_given_to_a_cloud_agent 核交接范围。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。严格任务换执行器及继续旧会话前再核实现、许可、材料等级和必需能力。暂停到重试之间若候选被撤，不得沿用旧选项或旧环境句柄。理由与反例　展示换人选项时合格，不代表用户点下时仍合格。
**验收差异**　`review_c49_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。候选在待办生成后停用，点击旧选项和断电重开均零新进程、零材料外发。合法候选仅在前一外发已对账后接一次，保留原费用。取证 `crates/agent-runner/tests/connect/exec_carry.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-C12、P15-C48。隐式等 P15-G07、P15-X51。解锁 P15-R29、P15-X17。
- [上游](../../tasks/p15-3-connect.json#L968) `prior` ← P15-C48、`close` ← P15-C48、`cuts` ← P15-C28、`acp` ← P15-C12、`watchdog` ← P15-R19、`hold` ← P15-L04、`workspace` ← P15-R36。直接使用者 P15-R29。
- 写集 edits `crates/agent-runner/src/drive/copy.rs`、`crates/agent-runner/src/drive/admit.rs`、`crates/agent-runner/src/drive/judge.rs`、`crates/agent-runner/src/drive/worker.rs`、`crates/agent-runner/src/task/change.rs`、`crates/agent-runner/src/approve/store.rs`。tests `crates/agent-runner/tests/connect/exec_carry.rs`、`crates/agent-runner/tests/connect/crash_carry.rs`。[change](../../tasks/p15-3-connect.json#L976) 6 项，[write](../../tasks/p15-3-connect.json#L983) 0 项。
- 整卡附项 [benign](../../tasks/p15-3-connect.json#L964) 3、[evidence](../../tasks/p15-3-connect.json#L965) 1。[挑战 4](../../tasks/_p15-challenges.json#L134)。外环[主责 / by](goal-outer.md) 0 / 7。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-connect.json#L984) 1=1,2,3,4、2=5,6,28、3=9,7,16、4=10,12,27,11、5=13,14、6=15、7=17,18、8=19,20,21,25,26、9=22,23,24,8。[点名](../../tasks/p15-3-connect.json#L848) 1 `a_new_try_keeps_the_copy_and_the_start`、2 `changed_instructions_start_over`、3 `rejected_work_is_not_carried_on` ✓、4 `in_place_step_is_judged_from_its_first_start`、5 `in_place_work_follows_into_the_copy`、6 `copy_gone_means_no_old_session`、7 `two_processes_never_open_one_session` ✓、8 `os_windows_cut_run_is_booked_and_handed_over`、9 `cut_between_saving_and_starting`、10 `another_executor_gets_the_sheet_and_the_files`、11 `a_lost_post_is_settled_before_another_one_takes_over`、12 `openagent_is_a_name_too`、13 `fresh_starts_from_nothing`、14 `cut_around_a_fresh_retry`、15 `three_crashes_offer_another_executor`、16 `a_plain_crash_asks_nothing`、17 `hung_agent_is_nudged_once_then_reported`、18 `cut_after_the_rescue`、19 `task_cap_reaches_claude_without_step_usd`、20 `outside_agent_waits_in_place_for_more_money`、21 `cut_while_its_share_is_renewed`、22 `codex_going_over_is_booked_and_said`、23 `codex_cut_midway_is_booked_as_a_guess`、24 `claude_cut_before_its_result_is_booked_too`、25 `others_still_start_next_to_it`、26 `four_steps_one_is_claude_nobody_is_asked`、27 `local_only_sheet_is_not_given_to_a_cloud_agent`、28 `three_lines_get_all_of_it`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test connect exec_carry:: crash_carry::`。绿 同命令。

### P15-C14

**配对和权限** · 批 4 · 无 kind · L · 74 轮 · 扩选删控 · [原件 L105](../../tasks/p15-4-connect.json#L105) · 原批 4

- 设计 [模块 12.6](10-modules.md#L1113)，[读](../../tasks/p15-4-connect.json#L117) `connect-12`、`connect-13`、`00-7`、`00-6`。第 12 节，含 C-132、C-176 里认地方那半（C-77 归 C16，C-75 里发到私聊、C-127 里换掉内容归 C18），含断电。openagent channel 的命令行。
- 卡约 配对后按实际权限区分查看与批准，撤销即拒绝旧按钮，恢复取更严权限。拒绝 恢复旧备份重新启用已解除配对的账号。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 30 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CH-01。片 talk-4。功能点名 12.2，例名反查 12.2，场景 PT11。

**保留理由**　某一条路上忘了加 gen、或忘了收权限，单条用例碰不到的实现。用 `replace_is_all_or_nothing` 锁住“分别在那次提交前、提交后断电，重开”的实际结果。与 `paired_person_can_approve` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 恢复旧备份重新启用已解除配对的账号 仍能过，重开此卡断言与实跑证据。

- 等 —。隐式等 P15-G08。解锁 P15-C15、P15-C16、P15-C41、P15-S25、P15-S27、P15-S38、P15-X21、P15-X30。
- [上游](../../tasks/p15-4-connect.json#L246) `peers` ← P15-G08、`lane` ← P15-G08、`Tx` ← P15-R01、`dispatch` ← P15-R06、`call` ← P15-R23、`getrandom`。直接使用者 P15-C15、P15-C18、P15-C41、P15-S38、P15-S40、P15-S25。
- 写集 owns `crates/agent-runner/src/channel/pair.rs`、`crates/agent-cli/src/cmd/channel.rs`。tests `crates/agent-runner/tests/connect/channel_pair.rs`、`crates/agent-cli/tests/connect/cmd_channel.rs`。[change](../../tasks/p15-4-connect.json#L253) 0 项，[write](../../tasks/p15-4-connect.json#L254) 2 项。
- 整卡附项 [benign](../../tasks/p15-4-connect.json#L242) 5、[evidence](../../tasks/p15-4-connect.json#L243) 1。[挑战 4](../../tasks/_p15-challenges.json#L105)。外环[主责 / by](goal-outer.md) 0 / 19。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-connect.json#L257) 1=1,3、2=2,4,5,6,30,24、3=8,9,11,12,10,16、4=17,18,19,20、5=25、6=21,22,23、7=13,14,15、8=27,28、9=7,29,26。[点名](../../tasks/p15-4-connect.json#L118) 1 `stranger_gets_one_code`、2 `code_expires`、3 `three_codes_at_a_time`、4 `pair_by_address`、5 `first_is_owner_later_get_less`、6 `allow_writes_the_whole_set`、7 `allow_see_task_is_exactly_that`、8 `pair_then_task`、9 `paired_person_can_approve`、10 `name_of_who_answered`、11 `viewer_cannot_approve`、12 `missing_right_says_which`、13 `guest_sees_only_what_they_started`、14 `family_with_see_all_sees_everything`、15 `who_opened_this_chat_is_known`、16 `secrets_are_not_taken_in_a_channel`、17 `group_stranger_ignored`、18 `hear_group_reads_all`、19 `topic_is_a_place_of_its_own`、20 `hear_and_unpair_cover_the_topics`、21 `replace_moves_everything`、22 `replace_is_all_or_nothing`、23 `replace_of_an_unknown_address_changes_nothing`、24 `helper_lets_people_in_but_makes_no_owner`、25 `revoked_button_refused`、26 `unpair_all_cuts_every_channel`、27 `moved_folder_moves_the_chat_too`、28 `restored_pairings_take_the_stricter_side`、29 `channel_commands_really_run`、30 `my_second_account_is_me_too`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test connect channel_pair:: && cargo nextest run -p agent-cli --test connect cmd_channel::`。绿 同命令。

### P15-C15

**收件** · 批 4 · 无 kind · L · 76 轮 · 扩选删控 · [原件 L268](../../tasks/p15-4-connect.json#L268) · 原批 4

- 设计 [模块 12.6](10-modules.md#L1113)，[读](../../tasks/p15-4-connect.json#L280) `connect-13`、`connect-12`、`tools-6`、`runner-14`。第 13 节的 C-78 到 C-82、C-116，提交点断电。gateway.md S-148 的 place::find。C-138 里把回答送回去那一半（channel::said，task/session.rs 里的两处调用）。Inbox 的 heard since note（gateway.md S-173 收的那半）。C-125、channel::enabled 归 P15-C34。C-137、C-139、C-140 和 C-138 的其余归 P15-C36，这里 work 先照一条一条办。
- 卡约 收件与位置原子保存，重启不重复答复，其他问题之后的肯定句不代答旧批准。拒绝 先移动读取位置导致落盘失败后漏件。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 30 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CH-03、CH-05。片 talk-4。功能点名 —，例名反查 —，场景 PT11。

**保留理由**　只对着样例里那几句写的认话规则，把闲聊当成批准。用 `cut_around_the_put` 锁住“分别在提交前、提交后断电，重开，再 put 一次”的实际结果。与 `plain_sentence_starts_work` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 先移动读取位置导致落盘失败后漏件 仍能过，重开此卡断言与实跑证据。

- 等 P15-C14、P15-C16、P15-M37、P15-T10。隐式等 P15-G08。解锁 P15-C17、P15-C18、P15-C34、P15-C36、P15-S38、P15-X21、P15-X30。
- [上游](../../tasks/p15-4-connect.json#L409) `meet` ← P15-C14、`tell` ← P15-C16、`take` ← P15-T10、`transcribe` ← P15-M37、`send` ← P15-R22、`heard` ← P15-W08。直接使用者 P15-C34、P15-C17、P15-C36、P15-C35、P15-C38、P15-S38。
- 写集 owns `crates/agent-runner/src/channel/inbox.rs`、`crates/agent-runner/src/channel/talk.rs`、`crates/agent-runner/src/task/place.rs`。edits `crates/agent-runner/src/trigger/cmd.rs`、`crates/agent-runner/tests/auto/trigger_cmd.rs`、`crates/agent-runner/src/channel/outbox.rs`、`crates/agent-runner/src/task/session.rs`。tests `crates/agent-runner/tests/connect/channel_in.rs`、`crates/agent-runner/tests/connect/crash_channel_in.rs`。[change](../../tasks/p15-4-connect.json#L416) 4 项，[write](../../tasks/p15-4-connect.json#L421) 3 项。
- 整卡附项 [benign](../../tasks/p15-4-connect.json#L405) 3、[evidence](../../tasks/p15-4-connect.json#L406) 1。[挑战 5](../../tasks/_p15-challenges.json#L106)。外环[主责 / by](goal-outer.md) 0 / 9。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-connect.json#L425) 1=1,2,3,23、2=4,14,15,21、3=6,5,7,16、4=17,18、5=27,8、6=9,30,12,13、7=10,11、8=25,24,26,28,29、9=19,20,22。[点名](../../tasks/p15-4-connect.json#L281) 1 `put_saves_rows_and_position_together`、2 `cut_around_the_put`、3 `store_failure_does_not_advance`、4 `plain_sentence_starts_work`、5 `two_topics_are_two_chats`、6 `chat_answer_goes_back_to_the_phone`、7 `typing_on_the_web_does_not_ping_the_phone`、8 `first_matching_route_wins`、9 `typed_answers_count`、10 `form_is_filled_in_one_line`、11 `wrong_form_value_says_which`、12 `no_thanks_is_just_talk`、13 `yes_after_another_question_is_talk`、14 `reply_goes_to_running_task`、15 `cut_during_processing_does_it_once`、16 `answer_is_sent_once_after_a_cut`、17 `bad_message_does_not_block`、18 `stop_jumps_queue`、19 `attachment_saved_when_processed`、20 `voice_is_transcribed_when_configured`、21 `source_line_and_external_mark`、22 `log_is_kept_body_cleared_after_7_days`、23 `receiving_broken_for_five_minutes_is_told_once`、24 `guest_commands_show_only_their_own_tasks`、25 `each_slash_command_answers`、26 `person_with_pair_right_lets_someone_in`、27 `code_is_the_start_of_the_ask_id`、28 `notice_button_reaches_its_command`、29 `sign_in_finishes_from_the_phone`、30 `typed_yes_fits_every_kind_of_ask`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test connect --test auto channel_in:: crash_channel_in:: trigger_cmd::`。绿 同命令。

### P15-C16

**待发表** · 批 4 · 无 kind · L · 75 轮 · 扩选删控 · [原件 L437](../../tasks/p15-4-connect.json#L437) · 原批 4

- 设计 [模块 12.6](10-modules.md#L1113)，[读](../../tasks/p15-4-connect.json#L449) `connect-14`、`connect-15`、`connect-12`、`00-6`。第 14 节，含 C-112、C-131。C-77（含末尾那几行）。tell sweep on_ended pending。每个缝断电。
- 卡约 任务完成与待发同提交，重启先核发送中状态，按消息类型处置不确定结果。拒绝 把超时统一当拒收并盲目重发结果。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 30 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CH-03。片 talk-4。功能点名 12.5，例名反查 12.5，场景 PT12。

**保留理由**　状态表抄漏一格、多认一格，2000 个事件恰好没碰到的实现。用 `restart_marks_sending_unsure_first` 锁住“启动发送”的实际结果。与 `approval_resent_when_unsure` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 把超时统一当拒收并盲目重发结果 仍能过，重开此卡断言与实跑证据。

- 等 P15-C14。隐式等 P15-G08。解锁 P15-A17、P15-C15、P15-C17、P15-C18、P15-C34、P15-C36、P15-D13、P15-S25、P15-S26、P15-S34、P15-X21、P15-X30。
- [上游](../../tasks/p15-4-connect.json#L578) `outbox` ← P15-G06、`FakeChannel` ← P15-G08、`find_answer` ← P15-R46、`ask` ← P15-L07、`outcome` ← P15-V15、`tails` ← P15-R26、`active` ← P15-L12。直接使用者 P15-C15、P15-C34、P15-C18、P15-C36、P15-C50、P15-S26、P15-S34、P15-A17。
- 写集 owns `crates/agent-runner/src/channel/outbox.rs`。edits `crates/agent-runner/src/parts.rs`、`crates/agent-runner/src/task/view.rs`。tests `crates/agent-runner/tests/connect/outbox.rs`、`crates/agent-runner/tests/connect/crash_outbox.rs`。[change](../../tasks/p15-4-connect.json#L586) 2 项，[write](../../tasks/p15-4-connect.json#L589) 1 项。
- 整卡附项 [benign](../../tasks/p15-4-connect.json#L574) 4、[evidence](../../tasks/p15-4-connect.json#L575) 1。[挑战 6](../../tasks/_p15-challenges.json#L107)。外环[主责 / by](goal-outer.md) 0 / 18。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-connect.json#L591) 1=26、2=2、3=1,3,19,18、4=4,7,6、5=5,13,14,15、6=8,9,10,11,12、7=16,20,29,30,17、8=21,22,23,27、9=24,28,25。[点名](../../tasks/p15-4-connect.json#L450) 1 `done_and_notice_same_commit`、2 `same_key_is_told_once`、3 `subtask_does_not_talk`、4 `claim_then_result_with_epoch`、5 `restart_marks_sending_unsure_first`、6 `timeout_is_unsure`、7 `refused_send_is_not_unsure`、8 `never_resent_blindly`、9 `chat_answer_in_doubt_is_sent_once_more`、10 `approval_resent_when_unsure`、11 `unsure_result_asks_you`、12 `queryable_channel_checks_first`、13 `unsure_does_not_block_next`、14 `split_resends_only_missing`、15 `backoff_grows`、16 `five_failures_go_elsewhere`、17 `result_message_uses_the_same_headline`、18 `kept_lines_come_last_in_the_result`、19 `flow_result_goes_where_the_flow_says`、20 `no_next_target_keeps_trying`、21 `failed_needs_three_tries_and_24h`、22 `queued_over_weekend_is_sent_on_wake`、23 `old_final_rows_are_cleaned`、24 `delivery_says_where_it_is`、25 `rebase_twice_same_as_once`、26 `only_listed_transitions_happen`、27 `answered_ask_drops_queued_row`、28 `notice_way_becomes_one_button_and_works_once`、29 `blocked_bot_does_not_swallow_the_question`、30 `refused_result_can_be_sent_again`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test connect outbox:: crash_outbox::`。绿 同命令。

### P15-C17

**Telegram** · 批 4 · 无 kind · L · 79 轮 · 扩选删控 · [原件 L687](../../tasks/p15-4-connect.json#L687) · 原批 4

- 设计 [模块 12.6](10-modules.md#L1113)，[读](../../tasks/p15-4-connect.json#L699) `connect-16`、`connect-17`、`connect-13`、`connect-14`、`04-1-3`。第 16 节，C-102，C-139、C-176、C-177 里 Telegram 那一行，C-106 的契约套件，契约含断电。C-221 里 Telegram 那格。
- 卡约 Telegram 提交后推进偏移，话题往返不串线，失败输出无令牌。拒绝 把平台受理当作已读凭证。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 27 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CH-02。片 talk-4。功能点名 12.5，例名反查 —，场景 —。

**保留理由**　只认卡上那几种更新，真的字段一多就丢话的实现。用 `cut_mid_send` 锁住“断开后重启发送”的实际结果。与 `empty_polls_are_healthy` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 把平台受理当作已读凭证 仍能过，重开此卡断言与实跑证据。

- 等 P15-C15、P15-C16、P15-C34。隐式等 P15-G08、P15-X18、P15-X20、P15-X38、P15-X39、P15-X47、P15-X50。解锁 P15-C19、P15-C38、P15-C39、P15-C50、P15-D13、P15-S22、P15-X21、P15-X30。
- [上游](../../tasks/p15-4-connect.json#L816) `put` ← P15-C15、`open` ← P15-C34、`telegram` ← P15-D22、`FakeChannel` ← P15-G08、`reqwest`、`serde_json`。直接使用者 P15-C39、P15-C50、P15-C37、P15-C38、P15-C19、P15-C20、P15-X30。
- 写集 owns `crates/agent-gateway/src/channel/telegram.rs`、`crates/agent-runner/src/testkit/channel_suite.rs`。edits `crates/agent-runner/src/channel/inbox.rs`、`tests/world/chat.py`。tests `crates/agent-gateway/tests/connect/channel_telegram.rs`、`crates/agent-runner/tests/connect/channel_contract.rs`。[change](../../tasks/p15-4-connect.json#L823) 2 项，[write](../../tasks/p15-4-connect.json#L826) 2 项。
- 整卡附项 [benign](../../tasks/p15-4-connect.json#L812) 3、[evidence](../../tasks/p15-4-connect.json#L813) 2。[挑战 6](../../tasks/_p15-challenges.json#L108)。外环[主责 / by](goal-outer.md) 0 / 51。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-connect.json#L829) 1=25、2=4,5,6、3=13,15,16,17,23,19,14、4=10,11,21,12,18,3、5=22,26、6=7,8,9、7=20、8=2,1,27、9=24。[点名](../../tasks/p15-4-connect.json#L700) 1 `only_the_eight_methods`、2 `token_alone_is_enough`、3 `token_not_in_errors`、4 `offset_after_commit`、5 `updates_are_sorted_by_update_id`、6 `old_offset_is_not_sent_after_a_week`、7 `conflict_409_waits`、8 `receiving_can_break_alone`、9 `empty_polls_are_healthy`、10 `long_text_is_split_and_paced`、11 `telegram_never_previews_a_link`、12 `file_size_limits`、13 `photo_with_caption_is_one_message`、14 `quoted_message_comes_with_its_words`、15 `every_kind_of_file_comes_in`、16 `album_items_carry_one_mark`、17 `unknown_kind_is_not_dropped`、18 `topic_goes_out_and_back`、19 `plain_reply_thread_is_still_the_group`、20 `button_tap_answers_and_is_replaced`、21 `bad_html_still_delivered`、22 `no_delivered_or_read_receipts`、23 `block_and_unblock_are_told`、24 `telegram_passes_the_channel_suite`、25 `suite_catches_broken_channels`、26 `cut_mid_send`、27 `paired_person_acts_as_the_agent`。
- linux、macos、windows。红 `cargo nextest run -p agent-gateway --features testkit --test connect channel_telegram:: && cargo nextest run -p agent-runner --features testkit --test connect channel_contract::`。绿 同命令。

### P15-C18

**通知、批准、接力、桌面** · 批 4 · 无 kind · L · 77 轮 · 扩选删控 · [原件 L841](../../tasks/p15-4-connect.json#L841) · 原批 4

- 设计 [模块 12.6](10-modules.md#L1113)，[读](../../tasks/p15-4-connect.json#L853) `connect-15`、`connect-14`、`connect-12`。第 15 节其余（C-116 归 C15），C-75 里发到私聊，C-127 里换掉内容，C-113 里的 notify::check（命令 channel test 归 C39）、C-117、C-118、notify::local，断电。
- 卡约 手机长期授权和支付要求二次确认，群中私密内容转私聊，失效按钮不能再答。拒绝 桌面通知将不可信标题作为命令执行。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 29 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CH-04、CH-05、CH-06、ACT-10。片 talk-4。功能点名 12.2、12.5，例名反查 12.2、12.5，场景 AX17、PT14。

**保留理由**　跨零点的安静时段、到期刚好压在边上时算错一分钟的实现。用 `cut_while_merging` 锁住“在合并那次提交前、后各断电一次，重开跑完”的实际结果。与 `ask_due_tonight_still_sent` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 桌面通知将不可信标题作为命令执行 仍能过，重开此卡断言与实跑证据。

- 等 P15-C15、P15-C16。隐式等 P15-G08、P15-X50。解锁 P15-C36、P15-C39、P15-C41、P15-D13、P15-S17、P15-S22、P15-S34、P15-X21、P15-X30。
- [上游](../../tasks/p15-4-connect.json#L978) `round` ← P15-C16、`place` ← P15-C14、`fits` ← P15-P14、`pick_label` ← P15-P07、`edit` ← P15-B13、`reach` ← P15-R48。直接使用者 P15-B39、P15-C36、P15-C39、P15-C41、P15-C50、P15-S17。
- 写集 owns `crates/agent-runner/src/channel/notify.rs`、`crates/agent-runner/src/channel/desktop.rs`。edits `crates/agent-runner/src/channel/outbox.rs`、`crates/agent-runner/src/channel/inbox.rs`、`crates/agent-runner/src/task/reach.rs`。tests `crates/agent-runner/tests/connect/notify.rs`、`crates/agent-runner/tests/connect/handoff.rs`。[change](../../tasks/p15-4-connect.json#L985) 3 项，[write](../../tasks/p15-4-connect.json#L989) 2 项。
- 整卡附项 [benign](../../tasks/p15-4-connect.json#L974) 8、[evidence](../../tasks/p15-4-connect.json#L975) 3。[挑战 6](../../tasks/_p15-challenges.json#L109)。外环[主责 / by](goal-outer.md) 0 / 33。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-connect.json#L992) 1=1,2,3、2=4,5,6,7,8、3=9,27,14,15,16、4=10,17、5=11,12,13,29、6=24,25、7=21,22,23、8=18,19、9=20,28,26。[点名](../../tasks/p15-4-connect.json#L854) 1 `recipient_order`、2 `no_change_says_nothing`、3 `same_task_done_again_tells_again`、4 `quiet_hours_are_merged`、5 `ask_due_tonight_still_sent`、6 `reply_in_quiet_hours_sent`、7 `three_close_messages_become_one`、8 `cut_while_merging`、9 `ask_has_buttons_or_a_code`、10 `late_button_shows_result`、11 `edit_then_send_from_phone`、12 `edit_finds_the_text_argument`、13 `cut_during_phone_edit`、14 `open_button_needs_a_public_url`、15 `private_text_is_shown_by_default`、16 `private_hide_shows_title_only`、17 `forever_and_payment_take_two_taps`、18 `title_with_quotes_not_run`、19 `real_notice_program_never_runs_the_text`、20 `phone_web_phone`、21 `group_private_material_goes_to_dm`、22 `project_files_go_to_the_group_unasked`、23 `share_answers_are_remembered`、24 `private_answer_is_not_sent_to_a_guest`、25 `normal_answer_reaches_a_guest`、26 `channel_test_reports_failure`、27 `long_option_still_fits_the_button`、28 `tap_or_reply_marks_it_accepted`、29 `edit_on_a_command_goes_back_to_the_chat`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test connect notify:: handoff::`。绿 同命令。

### P15-C19

**Discord** · 批 4 · 无 kind · M · 选做 · 扩选删控 · [原件 L1761](../../tasks/p15-4-connect.json#L1761) · 原批 4（可选）

- 设计 [模块 12.6](10-modules.md#L1113)，[读](../../tasks/p15-4-connect.json#L1773) `connect-17-2`、`connect-17-1`、`connect-14`。C-101、C-102、C-104，契约含断电。
- 卡约 Discord 恢复补读并去重，编辑撤回可见，陌生私聊触发配对。拒绝 重试生成新消息编号导致同一结果发两次。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 9 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CH-07。片 talk-4。功能点名 —，例名反查 —，场景 —。

**保留理由**　只会重新登录、不会续接，或者续接被拒就死循环的实现。用 `messages_are_fetched_after_downtime` 锁住“开机”的实际结果。与 `new_direct_message_gets_a_code` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 重试生成新消息编号导致同一结果发两次 仍能过，重开此卡断言与实跑证据。

- 等 P15-C17、P15-C35、P15-C36。隐式等 P15-G08。解锁 —。
- [上游](../../tasks/p15-4-connect.json#L1819) `keep` ← P15-C35、`run_channel_suite` ← P15-C17、`gaps` ← P15-C36、`reqwest`、`sha2`。直接使用者 —。
- 写集 owns `crates/agent-gateway/src/channel/discord.rs`。tests `crates/agent-gateway/tests/connect/channel_discord.rs`。[change](../../tasks/p15-4-connect.json#L1825) 0 项，[write](../../tasks/p15-4-connect.json#L1826) 1 项。
- 整卡附项 [benign](../../tasks/p15-4-connect.json#L1814) 1、[evidence](../../tasks/p15-4-connect.json#L1815) 1。[挑战 3](../../tasks/_p15-challenges.json#L110)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-connect.json#L1828) 1=9、2=4、3=2,5、4=7、5=3、6=8,6、7=1。[点名](../../tasks/p15-4-connect.json#L1774) 1 `discord_passes_the_channel_suite`、2 `discord_never_previews_a_link`、3 `component_button_approves`、4 `messages_are_fetched_after_downtime`、5 `nonce_resend_returns_same`、6 `empty_content_says_why`、7 `long_text_and_big_file`、8 `edited_and_deleted_messages_are_told`、9 `new_direct_message_gets_a_code`。
- linux、macos、windows。红 `cargo nextest run -p agent-gateway --features testkit --test connect channel_discord::`。绿 同命令。

### P15-C20

**Slack** · 批 4 · 无 kind · M · 选做 · 扩选删控 · [原件 L1837](../../tasks/p15-4-connect.json#L1837) · 原批 4（可选）

- 设计 [模块 12.6](10-modules.md#L1113)，[读](../../tasks/p15-4-connect.json#L1849) `connect-17-2`、`connect-17-1`、`connect-14`。C-101 到 C-103、C-105，契约含断电。channel add slack 那段说明和两把密钥填反。C-219 里 Slack 那格。
- 卡约 Slack 先补历史和线程再收实时消息，按限速回执等待，平台业务失败不算发送。拒绝 只核 HTTP 成功而忽略业务失败标志。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 15 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CH-07。片 talk-4。功能点名 —，例名反查 —，场景 —。

**保留理由**　只翻一页历史，或者线程、频道的位置混着记的实现。用 `history_fills_the_gap` 锁住“开机”的实际结果。与 `typed_yes_still_works_on_slack` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 只核 HTTP 成功而忽略业务失败标志 仍能过，重开此卡断言与实跑证据。

- 等 P15-C35、P15-C36、P15-C39。隐式等 P15-G08。解锁 —。
- [上游](../../tasks/p15-4-connect.json#L1919) `keep` ← P15-C35、`run_channel_suite` ← P15-C17、`guides` ← P15-C39、`reqwest`、`retry_after_ms`。直接使用者 —。
- 写集 owns `crates/agent-gateway/src/channel/slack.rs`、`crates/agent-gateway/src/channel/slack-app.json`。edits `crates/agent-cli/tests/connect/cmd_channel.rs`。tests `crates/agent-gateway/tests/connect/channel_slack.rs`。[change](../../tasks/p15-4-connect.json#L1925) 1 项，[write](../../tasks/p15-4-connect.json#L1927) 2 项。
- 整卡附项 [benign](../../tasks/p15-4-connect.json#L1914) 1、[evidence](../../tasks/p15-4-connect.json#L1915) 1。[挑战 3](../../tasks/_p15-challenges.json#L111)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-connect.json#L1930) 1=4、2=2,9,10,11、3=8、4=5,6,7、5=3,12、6=14,13,15、7=1。[点名](../../tasks/p15-4-connect.json#L1850) 1 `slack_passes_the_channel_suite`、2 `slack_never_previews_a_link`、3 `block_button_approves`、4 `typed_yes_still_works_on_slack`、5 `history_fills_the_gap`、6 `thread_replies_are_fetched_too`、7 `live_message_waits_for_the_gap`、8 `metadata_finds_sent`、9 `rate_limit_waits_as_told`、10 `ok_false_is_not_sent`、11 `warning_is_kept_harmless_ones_are_not`、12 `changed_and_deleted_messages_are_told`、13 `missing_token_says_which`、14 `swapped_slack_keys_say_where_to_look`、15 `app_manifest_asks_for_no_more_than_we_use`。
- linux、macos、windows。红 `cargo nextest run -p agent-gateway --features testkit --test connect channel_slack:: && cargo nextest run -p agent-cli --test connect cmd_channel::`。绿 同命令。

### P15-C34

**渠道怎么登记、怎么起停** · 批 4 · 无 kind · M · 78 轮 · 扩选删控 · [原件 L603](../../tasks/p15-4-connect.json#L603) · 原批 4

- 设计 [模块 12.6](10-modules.md#L1113)，[读](../../tasks/p15-4-connect.json#L615) `connect-14`、`00-8`、`00-6`。C-126，channel::send_all、channel::receive_all，照配置造渠道、起收发、改了只重起那一个。两份登记并起来。写了 from = "outside" 的先报“还没做”，P15-C39 接上。C-125 的 channel::hook。channel::enabled。有话没发完 Gateway 不退（runner.md R-100）。
- 卡约 独立登记和重载渠道，回调只接管自己的入口，待发未清时服务不退出。拒绝 重启一个渠道时关闭其余在线渠道。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 11 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CH-03。片 talk-4。功能点名 —，例名反查 —，场景 —。

**保留理由**　一家反复改配置以后漏停、多起，或者把别家也带着重起。用 `channel_not_in_this_build_is_reported` 锁住“开机，给 telegram:1 发一条”的实际结果。与 `changed_channel_restarts_alone` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 重启一个渠道时关闭其余在线渠道 仍能过，重开此卡断言与实跑证据。

- 等 P15-C15、P15-C16。隐式等 P15-G08、P15-X47。解锁 P15-C17、P15-C39、P15-X21、P15-X30。
- [上游](../../tasks/p15-4-connect.json#L667) `Doors` ← P15-R37、`keep` ← P15-G08、`send` ← P15-C16、`serve` ← P15-C15、`latest` ← P15-B13、`tokio`。直接使用者 P15-C17、P15-C39。
- 写集 owns `crates/agent-runner/src/channel/run.rs`。edits `crates/agent-runner/src/parts.rs`、`crates/agent-runner/src/channel/inbox.rs`。tests `crates/agent-runner/tests/connect/channel_run.rs`。[change](../../tasks/p15-4-connect.json#L674) 2 项，[write](../../tasks/p15-4-connect.json#L677) 1 项。
- 整卡附项 [benign](../../tasks/p15-4-connect.json#L664) 2。[挑战 3](../../tasks/_p15-challenges.json#L119)。外环[主责 / by](goal-outer.md) 0 / 8。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-connect.json#L679) 1=1,3、2=4,5、3=2,7、4=6、5=8、6=9,10,11。[点名](../../tasks/p15-4-connect.json#L616) 1 `added_channel_works_like_the_built_in_ones`、2 `channel_not_in_this_build_is_reported`、3 `channels_you_did_not_set_up_stay_off`、4 `enabled_channel_keeps_the_service_up`、5 `resident_stays_up_while_a_message_waits`、6 `here_sends_but_never_listens`、7 `misspelled_channel_key_is_reported`、8 `changed_channel_restarts_alone`、9 `callback_only_platform_gets_in`、10 `big_channel_callback_is_refused`、11 `other_hook_names_are_left_alone`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test connect channel_run::`。绿 同命令。

### P15-C35

**长连接一份代码** · 批 4 · 无 kind · M · 选做 · 扩选删控 · [原件 L1170](../../tasks/p15-4-connect.json#L1170) · 原批 4（可选）

- 设计 [模块 12.6](10-modules.md#L1113)，[读](../../tasks/p15-4-connect.json#L1182) `connect-17-1`、`connect-13`、`connect-14`、`00-8`。C-142。四家可选的平台都用它。
- 卡约 长连接入库后确认，重连先补缺口再放实时消息，坏渠道不拖慢其他渠道。拒绝 磁盘尚未写入就向平台确认接收。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 9 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CH-07。片 talk-4。功能点名 —，例名反查 —，场景 —。

**保留理由**　只在写好的那几个断点上对、别处先回后存或丢帧的实现。用 `not_stored_is_not_confirmed` 锁住“重开。服务器把没回的重推”的实际结果。与 `other_channels_keep_running` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 磁盘尚未写入就向平台确认接收 仍能过，重开此卡断言与实跑证据。

- 等 P15-C36。隐式等 P15-G08。解锁 P15-C19、P15-C20、P15-C37、P15-C38。
- [上游](../../tasks/p15-4-connect.json#L1228) `tokio-tungstenite` ← P15-G08、`tokio-rustls`、`heard` ← P15-C15、`gaps` ← P15-C36、`Wire` ← P15-G08。直接使用者 P15-C37、P15-C38、P15-C19、P15-C20。
- 写集 owns `crates/agent-gateway/src/channel/socket.rs`、`crates/agent-gateway/tests/common/ws.rs`。tests `crates/agent-gateway/tests/connect/channel_socket.rs`。[change](../../tasks/p15-4-connect.json#L1234) 0 项，[write](../../tasks/p15-4-connect.json#L1235) 2 项。
- 整卡附项 [benign](../../tasks/p15-4-connect.json#L1223) 1、[evidence](../../tasks/p15-4-connect.json#L1224) 1。[挑战 4](../../tasks/_p15-challenges.json#L120)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-connect.json#L1238) 1=1、2=2,3、3=4,6,7、4=5、5=8、6=9。[点名](../../tasks/p15-4-connect.json#L1183) 1 `frames_come_in_order_and_answers_go_out`、2 `not_stored_is_not_confirmed`、3 `slow_disk_does_not_say_received`、4 `silent_connection_is_noticed`、5 `gap_is_put_before_live_lines`、6 `reconnect_waits_longer_each_time`、7 `bad_token_is_not_retried`、8 `goes_through_the_system_proxy`、9 `other_channels_keep_running`。
- linux、macos、windows。红 `cargo nextest run -p agent-gateway --features testkit --test connect channel_socket::`。绿 同命令。

### P15-C36

**手机上聊天，合并、文件、引用、改撤、进度** · 批 4 · 无 kind · L · 80 轮 · 扩选删控 · [原件 L1004](../../tasks/p15-4-connect.json#L1004) · 原批 4

- 设计 [模块 12.6](10-modules.md#L1113)，[读](../../tasks/p15-4-connect.json#L1016) `connect-13`、`connect-14`、`connect-15`、`runner-14`、`route-8-2`。C-137、C-139、C-140、C-147，C-138 里跟着发的文件、报错和 body.about（把回答送回去那一半归 P15-C15），C-177 里合成一句、认不出的回一句，C-96 里聊天的进度，C-89 里对话交的任务把文件直接发到手机，runner.md R-227 里对话交的任务那一行（用例在 P15-C50），C-101 里记位置那半（mark、Inbox::gaps）。聊天里点头开的包、改的预设当场能用（base.md B-232，网页那头 P15-S15 直接用），断电。
- 卡约 手机短消息按发送者和话题合并，编辑或撤回在安全点生效，引用维持外部来源。拒绝 把编辑后的肯定句解释成批准。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 29 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CH-03、CH-05、CH-06。片 talk-4。功能点名 —，例名反查 —，场景 —。

**保留理由**　只对样例里的时刻能分对、边界（正好 1.5、2、6 秒）或夹着别人时分错的实现。用 `cut_between_joining_and_sending` 锁住“重开，跑到停稳”的实际结果。与 `file_with_an_odd_kind_still_goes_in` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 把编辑后的肯定句解释成批准 仍能过，重开此卡断言与实跑证据。

- 等 P15-C15、P15-C16、P15-C18、P15-M35、P15-N02、P15-N03。隐式等 P15-G08、P15-X18、P15-X47、P15-X50。解锁 P15-C19、P15-C20、P15-C35、P15-C37、P15-C50、P15-S15、P15-S37、P15-X21、P15-X30。
- [上游](../../tasks/p15-4-connect.json#L1141) `said` ← P15-C15、`on_ended` ← P15-C16、`notify.rs` ← P15-C18、`interrupt` ← P15-M35、`shape::material` ← P15-M05、`memory::learn` ← P15-N02、`check` ← P15-N03、`aside` ← P15-R22。直接使用者 P15-C35、P15-C19、P15-S15。
- 写集 edits `crates/agent-runner/src/channel/talk.rs`、`crates/agent-runner/src/channel/inbox.rs`、`crates/agent-runner/src/channel/notify.rs`、`crates/agent-runner/src/task/session.rs`、`crates/agent-runner/src/task/reach.rs`、`crates/agent-runner/src/channel/outbox.rs`。tests `crates/agent-runner/tests/connect/channel_talk.rs`、`crates/agent-runner/tests/connect/crash_channel_talk.rs`。[change](../../tasks/p15-4-connect.json#L1150) 7 项，[write](../../tasks/p15-4-connect.json#L1158) 0 项。
- 整卡附项 [benign](../../tasks/p15-4-connect.json#L1137) 9、[evidence](../../tasks/p15-4-connect.json#L1138) 1。[挑战 4](../../tasks/_p15-challenges.json#L121)。外环[主责 / by](goal-outer.md) 0 / 13。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-connect.json#L1159) 1=1,2,6,9,8,7,10、2=11,3、3=12,4,5、4=17,18,19、5=20,21,22,23,24、6=25,27,14、7=15,16,13、8=28,29、9=26。[点名](../../tasks/p15-4-connect.json#L1017) 1 `three_quick_lines_are_one_turn`、2 `file_and_the_line_after_it_go_together`、3 `album_is_one_turn`、4 `unknown_kind_is_said`、5 `file_with_an_odd_kind_still_goes_in` ✓、6 `waits_at_most_six_seconds`、7 `commands_and_answers_do_not_wait` ✓、8 `another_person_ends_the_group` ✓、9 `far_apart_lines_stay_apart`、10 `late_line_does_not_reorder_what_is_done` ✓、11 `cut_between_joining_and_sending`、12 `place_remembers_where_it_got_to`、13 `old_answers_are_not_resent_after_a_month` ✓、14 `switching_chats_loses_no_answer`、15 `files_and_errors_come_back_too`、16 `a_job_given_on_the_phone_sends_its_files_there`、17 `quoting_an_old_result_names_the_task`、18 `quoted_stranger_is_marked_outside`、19 `quoted_or_forwarded_words_are_not_yours`、20 `edited_line_replaces_the_one_still_waiting`、21 `edit_while_working_interrupts_and_says_so`、22 `taken_back_line_is_not_done`、23 `edit_is_never_a_yes`、24 `edit_without_a_change_is_ignored`、25 `phone_picks_up_the_terminal_chat`、26 `a_pack_you_enabled_works_in_the_phone_chat`、27 `chats_are_not_listed_in_a_group`、28 `long_chat_turn_shows_one_progress_line`、29 `short_turn_has_no_progress_line` ✓。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test connect channel_talk:: crash_channel_talk::`。绿 同命令。

### P15-C37

**飞书** · 批 4 · 无 kind · L · 选做 · 扩选删控 · [原件 L1603](../../tasks/p15-4-connect.json#L1603) · 原批 4（可选）

- 设计 [模块 12.6](10-modules.md#L1113)，[读](../../tasks/p15-4-connect.json#L1615) `connect-17-2`、`connect-17-1`、`connect-14`。C-101 到 C-103、C-143、C-176 和 C-177 里飞书那一行，契约含断电。C-220 里飞书那格。
- 卡约 飞书断线后补回话题回复，重复提交沿用相同消息身份，按钮能批准。拒绝 仅补主聊天而漏掉话题内回复。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 11 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CH-07。片 talk-4。功能点名 —，例名反查 —，场景 —。

**保留理由**　只解得出那 6 帧，换个长度、拆包次序就错的编解码。用 `messages_during_downtime_are_fetched` 锁住“开机”的实际结果。与 `lark_address_works` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 仅补主聊天而漏掉话题内回复 仍能过，重开此卡断言与实跑证据。

- 等 P15-C35、P15-C36、P15-C39。隐式等 P15-G08。解锁 —。
- [上游](../../tasks/p15-4-connect.json#L1670) `keep` ← P15-C35、`run_channel_suite` ← P15-C17、`guides` ← P15-C39、`样本由它编出来，连来源和许可证放进仓库，编解码对着它测`、`reqwest`。直接使用者 —。
- 写集 owns `crates/agent-gateway/src/channel/feishu.rs`、`crates/agent-gateway/src/channel/feishu_frame.rs`。tests `crates/agent-gateway/tests/connect/channel_feishu.rs`。fixtures `tests/data/feishu/`。[change](../../tasks/p15-4-connect.json#L1676) 0 项，[write](../../tasks/p15-4-connect.json#L1677) 2 项。
- 整卡附项 [benign](../../tasks/p15-4-connect.json#L1664) 1、[evidence](../../tasks/p15-4-connect.json#L1665) 1。[挑战 4](../../tasks/_p15-challenges.json#L122)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-connect.json#L1680) 1=6,7、2=8,9、3=5,11、4=3,4、5=2、6=10、7=1。[点名](../../tasks/p15-4-connect.json#L1616) 1 `feishu_passes_the_channel_suite`、2 `card_button_approves`、3 `messages_during_downtime_are_fetched`、4 `topic_replies_are_fetched_too`、5 `same_uuid_is_sent_once`、6 `frames_match_the_official_ones`、7 `broken_frame_is_dropped`、8 `recalled_message_is_told`、9 `read_in_a_private_chat_is_told`、10 `wrong_secret_says_where_to_look`、11 `lark_address_works`。
- linux、macos、windows。红 `cargo nextest run -p agent-gateway --features testkit --test connect channel_feishu::`。绿 同命令。

### P15-C38

**企业微信** · 批 4 · 无 kind · M · 选做 · 扩选删控 · [原件 L1690](../../tasks/p15-4-connect.json#L1690) · 原批 4（可选）

- 设计 [模块 12.6](10-modules.md#L1113)，[读](../../tasks/p15-4-connect.json#L1702) `connect-17-2`、`connect-17-1`、`connect-14`。C-101、C-102、C-144，契约含断电。C-219 里企业微信那格。
- 卡约 企业微信解密附件逐字节一致，不可达人不记送成，离线缺口明确提示。拒绝 平台回报无效收件人却登记整批成功。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 8 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CH-07。片 talk-4。功能点名 —，例名反查 —，场景 —。

**保留理由**　按 16 字节去补位，或者补位不对也照删的解密。用 `late_card_update_becomes_a_message` 锁住“看手机上收到什么”的实际结果。与 `downtime_says_messages_may_be_lost` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 平台回报无效收件人却登记整批成功 仍能过，重开此卡断言与实跑证据。

- 等 P15-C17、P15-C35。隐式等 P15-G08。解锁 —。
- [上游](../../tasks/p15-4-connect.json#L1744) `Line` ← P15-C35、`run_channel_suite` ← P15-C17、`since` ← P15-C15、`aws-lc-rs`、`base64`。直接使用者 —。
- 写集 owns `crates/agent-gateway/src/channel/wecom.rs`。tests `crates/agent-gateway/tests/connect/channel_wecom.rs`。[change](../../tasks/p15-4-connect.json#L1750) 0 项，[write](../../tasks/p15-4-connect.json#L1751) 1 项。
- 整卡附项 [benign](../../tasks/p15-4-connect.json#L1739) 2、[evidence](../../tasks/p15-4-connect.json#L1740) 1。[挑战 3](../../tasks/_p15-challenges.json#L123)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-connect.json#L1753) 1=5、2=4,6、3=8、4=2,3、5=7、6=1。[点名](../../tasks/p15-4-connect.json#L1703) 1 `wecom_passes_the_channel_suite`、2 `template_card_button_approves`、3 `late_card_update_becomes_a_message`、4 `names_it_could_not_reach_is_not_sent`、5 `encrypted_file_is_opened`、6 `file_or_its_path_reaches_you`、7 `downtime_says_messages_may_be_lost`、8 `burst_is_spread_out_not_lost`。
- linux、macos、windows。红 `cargo nextest run -p agent-gateway --features testkit --test connect channel_wecom::`。绿 同命令。

### P15-C39

**channel add。你自己的程序当渠道** · 批 4 · 无 kind · L · 80 轮 · 扩选删控 · [原件 L1246](../../tasks/p15-4-connect.json#L1246) · 原批 4

- 设计 [模块 12.6](10-modules.md#L1113)，[读](../../tasks/p15-4-connect.json#L1258) `connect-17-3`、`connect-14`、`gateway-2-3`、`connect-17-1`、`connect-18`。17.3 节 C-145。logins.json 里只管一个渠道的令牌。C-146（先管 Telegram 和 --outside）。C-113 的命令 channel test。C-141 里“适配器不碰账”的检查。C-153。C-220 里你自己的程序那格。C-161 里没说关得了预览的写成点不开。pack new --kind channel。
- 卡约 外部程序通过独立渠道令牌收发，撤销即时生效，已取未答保留未知状态。拒绝 把传输接收确认记作最终送达。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 20 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CH-01、CH-07。片 talk-4。功能点名 —，例名反查 —，场景 —。

**只补验收**　原约　channel_program_comes_with_the_pack 测令牌轮换和卸载后列表，C-183 另明定卸载撤光配对。建议补入 cases 和对应施工组。用同一地址分别走停用再启用、移除再安装，观察旧配对能否答新待办，保留独立渠道同名保护。理由与反例　仅查渠道从列表消失，检测不到残留的本人身份。
**验收差异**　`review_c39_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。停用后旧令牌 401，重启启用经新令牌保留配对。卸载重装后旧地址未重配不能批准，动作零次，重新配对后合法动作仅一次，其他渠道不变。取证 `crates/agent-runner/tests/connect/channel_outside.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-B51、P15-C17、P15-C18、P15-C34、P15-S13。隐式等 P15-G08、P15-X47、P15-X50、P15-X52。解锁 P15-B39、P15-C20、P15-C37、P15-S40、P15-S42、P15-X21、P15-X30。
- [上游](../../tasks/p15-4-connect.json#L1348) `run.rs` ← P15-C34、`run_channel_suite` ← P15-C17、`check` ← P15-C18、`Serves` ← P15-B51、`pack_kit.rs` ← P15-B52、`auth.rs` ← P15-S01、`fs4`。直接使用者 P15-C37、P15-C20、P15-X30、P15-S42。
- 写集 owns `crates/agent-runner/src/channel/outside.rs`。edits `crates/agent-runner/src/channel/run.rs`、`crates/agent-gateway/src/auth.rs`、`crates/agent-gateway/src/channel/mod.rs`、`clients/js/openagent.js`、`crates/agent-cli/src/cmd/channel.rs`、`crates/agent-cli/tests/connect/cmd_channel.rs`、`crates/agent-cli/src/pack_kit.rs`。tests `crates/agent-runner/tests/connect/channel_outside.rs`、`crates/agent-gateway/tests/connect/http_channel.rs`。fixtures `tests/data/channel/echo.py`、`tests/data/drill/plugin/channel/`。[change](../../tasks/p15-4-connect.json#L1356) 7 项，[write](../../tasks/p15-4-connect.json#L1364) 1 项。
- 整卡附项 [benign](../../tasks/p15-4-connect.json#L1343) 4、[evidence](../../tasks/p15-4-connect.json#L1344) 3。[挑战 4](../../tasks/_p15-challenges.json#L124)。外环[主责 / by](goal-outer.md) 0 / 8。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-connect.json#L1366) 1=7,11、2=8,9、3=10,12,14、4=1,5,20、5=15、6=2,3,4、7=16,17,18,13、8=6、9=19。[点名](../../tasks/p15-4-connect.json#L1259) 1 `outside_program_becomes_a_channel`、2 `channel_program_comes_with_the_pack`、3 `paired_phone_still_approves`、4 `your_own_channel_is_not_taken_over`、5 `script_channel_passes_the_channel_suite`、6 `channel_template_passes_its_own_check`、7 `ok_means_stored`、8 `taken_and_never_answered_is_unsure`、9 `a_second_sent_only_adds_what_is_new`、10 `channel_token_opens_only_its_own_door`、11 `a_chat_cannot_speak_for_you_or_let_people_in`、12 `revoked_token_stops_at_once`、13 `program_that_went_away_is_said`、14 `idle_program_keeps_its_token`、15 `js_helper_does_the_same`、16 `add_walks_you_through`、17 `wrong_key_says_where_to_look`、18 `channel_test_really_runs`、19 `adapters_never_touch_the_books` ✓、20 `view_is_drawn_or_becomes_a_file`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test connect channel_outside:: && cargo nextest run -p agent-gateway --features testkit --test connect http_channel:: && cargo nextest run -p agent-cli --test connect cmd_channel::`。绿 同命令。

### P15-C41

**别人的聊天只够得着他自己的。谁能答哪条命令** · 批 4 · 无 kind · L · 84 轮 · 扩选删控 · [原件 L1378](../../tasks/p15-4-connect.json#L1378) · 原批 4

- 设计 [模块 12.6](10-modules.md#L1113)，[读](../../tasks/p15-4-connect.json#L1390) `connect-12`、`runner-3-1`、`ledger-7-1`、`memory-4-2`、`gateway-2-6`。C-162、runner.md R-181、ledger.md L-140、memory.md N-100。标签 peer:。
- 卡约 来宾限定自身会话、项目和记忆，子任务与重启后仍按原身份授权。拒绝 创建子任务后按所有者可见范围注入记忆。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 13 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CH-01。片 talk-4。功能点名 12.2，例名反查 —，场景 —。

**保留理由**　漏了某一条命令、某一种编号写法，家人就看得到你的东西的实现。用 `restart_keeps_the_chat_theirs` 锁住“各强杀一次，重开，他再问 主人在忙什么”的实际结果。与 `their_own_work_goes_on_as_before` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 创建子任务后按所有者可见范围注入记忆 仍能过，重开此卡断言与实跑证据。

- 等 P15-C14、P15-C18、P15-N05、P15-N06、P15-N24、P15-R38、P15-S38。隐式等 P15-G08、P15-X47、P15-X50、P15-X52。解锁 P15-X21、P15-X30。
- [上游](../../tasks/p15-4-connect.json#L1450) `rights::of` ← P15-S38、`sees` ← P15-C14、`samples.rs` ← P15-R25、`Origin::of` ← P15-R38、`find::who` ← P15-N05、`forever_and_payment_take_two_taps` ← P15-C18。直接使用者 —。
- 写集 edits `crates/agent-runner/src/rights.rs`、`crates/agent-runner/src/dispatch.rs`、`crates/agent-runner/src/channel/inbox.rs`、`crates/agent-runner/src/channel/notify.rs`、`crates/agent-runner/src/memory/cmd.rs`、`crates/agent-runner/src/route/brief.rs`。tests `crates/agent-runner/tests/connect/session_reach.rs`。[change](../../tasks/p15-4-connect.json#L1457) 6 项，[write](../../tasks/p15-4-connect.json#L1464) 0 项。
- 整卡附项 [benign](../../tasks/p15-4-connect.json#L1446) 4、[evidence](../../tasks/p15-4-connect.json#L1447) 1。[挑战 4](../../tasks/_p15-challenges.json#L126)。外环[主责 / by](goal-outer.md) 0 / 6。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-connect.json#L1465) 1=1,11、2=2,13,3,4、3=8,9,10、4=5,6、5=7、6=12。[点名](../../tasks/p15-4-connect.json#L1391) 1 `plain_words_show_only_their_own`、2 `every_command_from_their_chat_follows_the_table`、3 `their_own_work_goes_on_as_before`、4 `see_all_opens_the_same_doors_as_yours` ✓、5 `group_sees_the_groups_work`、6 `kid_with_a_post_uses_that_posts_memory` ✓、7 `hidden_project_is_not_found_by_id`、8 `child_of_a_guest_chat_is_no_way_round`、9 `unpaired_mid_chat_gets_nothing`、10 `restart_keeps_the_chat_theirs`、11 `your_phone_is_you` ✓、12 `settings_need_the_right_and_a_second_tap`、13 `no_right_to_task_reads_but_does_not_start`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test connect session_reach::`。绿 同命令。

### P15-C46

**把一整步交给设备。在那台上跑命令。带出那台的连接** · 批 4 · 无 kind · L · 82 轮 · 选删控复 · [原件 L6](../../tasks/p15-4-connect.json#L6) · 原批 4

- 设计 [模块 12.4](10-modules.md#L1077)，[读](../../tasks/p15-4-connect.json#L18) `connect-11-5`、`connect-11-3`、`connect-11`、`gateway-2-6`、`box-8-2`。11.5 节（exec/remote.rs 里从 Lines::pipe 拿读写口的那一支归 C13）、C-199、C-200，含断电。
- 卡约 主端派发到设备后失联重连仍为一项，设备无沙箱时不提供命令执行。拒绝 只检查主端沙箱而在裸设备上启动命令。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 14 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CON-08、LOOP-05。片 others-4。功能点名 —，例名反查 16.5，场景 —。

**保留理由**　只在“交过去以后”断线才对，管子刚开、结果刚写好时断就做两遍的实现。用 `line_drops_in_the_middle_one_task` 锁住“交过去以后断线 2 分钟。另一份强杀这头、再一份强杀那头，各自重开”的实际结果。与 `ssh_machines_work_as_before` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 只检查主端沙箱而在裸设备上启动命令 仍能过，重开此卡断言与实跑证据。

- 等 P15-S40。隐式等 P15-G08、P15-X50。解锁 P15-X21。
- [上游](../../tasks/p15-4-connect.json#L83) `exec/remote.rs` ← P15-C13、`app add` ← P15-S40、`openagent rpc` ← P15-S28、`Remote::stdio` ← P15-R23、`narrow` ← P15-E14、`NodeTool` ← P15-C44。直接使用者 —。
- 写集 edits `crates/agent-std/src/mcp/node.rs`、`crates/agent-client/src/node.rs`、`crates/agent-client/src/remote.rs`、`crates/agent-cli/src/node_tools.rs`、`crates/agent-cli/src/cmd/node.rs`、`crates/agent-runner/src/exec/remote.rs`。tests `crates/agent-cli/tests/connect/node_steps.rs`、`crates/agent-cli/tests/connect/os_node_run.rs`。[change](../../tasks/p15-4-connect.json#L90) 6 项，[write](../../tasks/p15-4-connect.json#L97) 0 项。
- 整卡附项 [benign](../../tasks/p15-4-connect.json#L79) 2、[evidence](../../tasks/p15-4-connect.json#L80) 1。[挑战 4](../../tasks/_p15-challenges.json#L131)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-connect.json#L98) 1=1,8、2=2,7,6、3=12,13、4=5,10,11,9,14、5=3,4。[点名](../../tasks/p15-4-connect.json#L19) 1 `whole_step_runs_on_the_device`、2 `waiting_there_is_answered_here`、3 `connections_over_there_come_along`、4 `its_number_goes_all_the_way`、5 `run_works_in_the_inbox`、6 `steps_off_is_said_once`、7 `without_answers_it_waits_for_you_there`、8 `a_step_there_is_only_a_program`、9 `no_sandbox_no_run`、10 `run_cannot_send_anything_out`、11 `run_stops_with_everything_it_started`、12 `line_drops_in_the_middle_one_task`、13 `ssh_machines_work_as_before` ✓、14 `offline_command_still_converts_a_file`。
- linux、macos、windows。红 `cargo nextest run -p agent-cli --test connect node_steps:: os_node_run::`。绿 同命令。

### P15-C50

**发出去以后，证明到哪一步。没送成只重送** · 批 4 · 无 kind · L · 81 轮 · 扩选删控 · [原件 L1474](../../tasks/p15-4-connect.json#L1474) · 原批 4

- 设计 [模块 12.6](10-modules.md#L1113)，[读](../../tasks/p15-4-connect.json#L1486) `connect-14`、`connect-14-1`、`connect-13`、`runner-4`、`00-7`。14.1 节，C-219 到 C-223（各家自己认什么随各自的卡）。task resend 的命令行和 task 工具的 resend。C-87 里 task list 的 STATUS 那半句。
- 卡约 补送只针对缺失结果和附件，不重跑工具，转给他人先获批准。拒绝 补送结果时再次执行原任务里的邮件工具。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 20 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CH-03。片 talk-4。功能点名 12.5，例名反查 —，场景 —。

**保留理由**　几行状态混着、换过几手以后，动错了行或多送一份。用 `cut_while_resending` 锁住“task resend 的那个事务提交前、提交后各断一次。重开，同一个命令编号再发一遍，跑发送”的实际结果。与 `unblocked_bot_works_as_before` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 补送结果时再次执行原任务里的邮件工具 仍能过，重开此卡断言与实跑证据。

- 等 P15-C17、P15-C36、P15-R48。隐式等 P15-G08、P15-X18、P15-X46、P15-X52。解锁 P15-X21。
- [上游](../../tasks/p15-4-connect.json#L1574) `step` ← P15-C16、`not_right` ← P15-C18、`reach` ← P15-R48、`propose` ← P15-L08、`MemoryCmd` ← P15-G08、`of` ← P15-S38、`telegram` ← P15-C17。非前置引用 P15-S38 task resend 归 task 那一项由它填。这里没有断言靠它，不用等。直接使用者 —。
- 写集 owns `crates/agent-runner/src/channel/again.rs`。edits `crates/agent-runner/src/channel/outbox.rs`、`crates/agent-runner/src/channel/inbox.rs`、`crates/agent-runner/src/tools/task.rs`、`crates/agent-cli/src/cmd/task.rs`、`crates/agent-cli/src/cmd/channel.rs`、`crates/agent-cli/tests/runner/task_cmd.rs`。tests `crates/agent-runner/tests/connect/again.rs`、`crates/agent-runner/tests/connect/crash_again.rs`。[change](../../tasks/p15-4-connect.json#L1582) 6 项，[write](../../tasks/p15-4-connect.json#L1589) 1 项。
- 整卡附项 [benign](../../tasks/p15-4-connect.json#L1570) 2、[evidence](../../tasks/p15-4-connect.json#L1571) 2。[挑战 5](../../tasks/_p15-challenges.json#L135)。外环[主责 / by](goal-outer.md) 0 / 7。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-connect.json#L1591) 1=7,11、2=8、3=9,10、4=1,2,20、5=3,12、6=5,6,13、7=14,16,17、8=18,15、9=19,4。[点名](../../tasks/p15-4-connect.json#L1487) 1 `resend_moves_the_message_and_nothing_else`、2 `only_what_did_not_arrive_is_sent_again`、3 `resend_to_another_place`、4 `list_says_done_not_delivered_yet`、5 `cleaned_rows_are_built_again_from_what_is_kept`、6 `tool_sent_mail_is_not_resent_here`、7 `sent_means_taken_not_delivered`、8 `late_delivered_and_read_fill_only_empty_marks`、9 `blocked_bot_is_known_before_sending`、10 `unblocked_bot_works_as_before`、11 `moved_and_merged_rows_lead_to_the_last_one`、12 `resend_of_a_merged_result_leaves_the_digest_alone`、13 `a_job_given_in_a_chat_shows_where_it_got`、14 `your_own_resend_is_not_asked`、15 `task_result_in_the_chat_has_a_not_right_button`、16 `sending_it_to_someone_else_waits_for_your_yes`、17 `a_guest_sends_only_his_own_to_himself`、18 `task_tool_offers_resend_and_says_when`、19 `resend_from_the_command_line`、20 `cut_while_resending`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test connect again:: crash_again:: && cargo nextest run -p agent-cli --test runner task_cmd::`。绿 同命令。
