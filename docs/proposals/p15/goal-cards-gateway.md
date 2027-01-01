# gateway · 47 张主记录

[首页](goal.md) · [字段规则与全卡索引](goal-index.md) · [执行模板](goal-execute.md) · [依赖](goal-schedule.md) · [专题](goal-gateway.md)

取 c5a21d0。条目中的“验收差异”是审议编号，纠正文义优先沿用原例，提议增量未生效。按原文件内 cases 从 1 开始，施工一栏左边为步骤，右边为用例位置，✓ 为原 expect: pass。点原件看完整输入和步骤，不以转述重写期望。

### P15-S01

**本地接口和鉴权** · 批 1 · 无 kind · L · 14 轮 · 扩控复 · [原件 L6](../../tasks/p15-1-gateway.json#L6) · 原批 1

- 设计 [模块 18.1](10-modules.md#L1570)，[读](../../tasks/p15-1-gateway.json#L18) `gateway-2-1`、`gateway-2-3`、`00-13`、`00-14`、`runner-3-1`。2.1（文件、登录、取图除外）、S-22、S-23、S-25 到 S-27。
- 卡约 实际命令接口核对请求源和令牌，拒绝时控制层零调用。拒绝 只凭有效令牌放行不受信任页面。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 18 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) API-02。片 gate-1。功能点名 12.1，例名反查 12.1，场景 —。

**只补验收**　原约　入口核令牌和来源，拒绝时不调用 Control。建议补入 cases 和对应施工组。补旧会话重放时请求体携带伪造来源和更宽限制，入口只接受受信身份。理由与反例　不能让客户端自己选择宿主权限。
**验收差异**　`review_s01_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。伪造字段不能覆盖按令牌取得的 by，错误令牌进入 Control 零次。跨主体重发与编号隔离交 P15-R06、P15-R08。取证 `crates/agent-gateway/tests/gateway/http_api.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-R06。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-S02、P15-S04、P15-S11、P15-X06。
- [上游](../../tasks/p15-1-gateway.json#L98) `axum`、`subtle`、`getrandom`、`create_private_dir`、`served` ← P15-R06、`replace_file` ← P15-G02。直接使用者 P15-S04、P15-S10、P15-S11、P15-C39、P15-S12。
- 写集 owns `crates/agent-gateway/src/http.rs`、`crates/agent-gateway/src/auth.rs`。tests `crates/agent-gateway/tests/gateway/http_api.rs`、`crates/agent-gateway/tests/gateway/http_auth.rs`。[change](../../tasks/p15-1-gateway.json#L105) 0 项，[write](../../tasks/p15-1-gateway.json#L106) 2 项。
- 整卡附项 [benign](../../tasks/p15-1-gateway.json#L95) 5。[挑战 6](../../tasks/_p15-challenges.json#L420)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-gateway.json#L109) 1=1,2,18、2=11,12、3=5,6,7,8,9,10、4=13、5=4,3、6=15,16,14。组外 17。[点名](../../tasks/p15-1-gateway.json#L19) 1 `cmd_reaches_control_with_token`、2 `every_error_code_has_its_status`、3 `starting_says_try_again`、4 `health_proves_it_knows_the_token`、5 `rebinding_host_rejected`、6 `foreign_origin_rejected_before_token`、7 `loopback_hosts_and_same_origin_pass`、8 `ssh_forwarded_port_works`、9 `public_url_origin_accepted`、10 `token_in_query_ignored`、11 `gateway_token_is_private_and_stable`、12 `half_written_token_replaced`、13 `wrong_tokens_never_lock_out_owner`、14 `web_responses_carry_security_headers`、15 `large_flow_file_accepted`、16 `oversized_or_wrong_type_is_bad_request`、17 `axum_has_no_json_or_query_features` ✓、18 `retry_after_drop_returns_first_reply`。
- linux、macos、windows。红 `cargo nextest run -p agent-gateway --features testkit --test gateway http_api:: http_auth::`。绿 同命令。

### P15-S02

**推送** · 批 1 · 无 kind · M · 20 轮 · 扩控复 · [原件 L117](../../tasks/p15-1-gateway.json#L117) · 原批 1

- 设计 [模块 18.1](10-modules.md#L1570)，[读](../../tasks/p15-1-gateway.json#L129) `gateway-2-2`、`runner-3-3`、`00-13`、`runner-2-3`、`gateway-2-1`。2.2，含压缩那条的 text。
- 卡约 任务和会话共用事件流，断线续传日志无漏重，临时片段不重放。拒绝 把历史文字片段与已保存整句重复推送。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 16 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) API-02。片 gate-1。功能点名 12.1，例名反查 12.1，场景 —。

**保留理由**　读完旧的、开始等新的那一瞬写进来的行漏了。两样合着推时把会话的号当成事件的号。用 `server_restart_client_continues` 锁住“在同一个库上起新服务，再写 2 行（11、12）。客户端用 after=7 重连”的实际结果。与 `slow_page_does_not_slow_others` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 把历史文字片段与已保存整句重复推送 仍能过，重开此卡断言与实跑证据。

- 等 P15-M13、P15-R07、P15-R22、P15-S01。隐式等 P15-G01、P15-G02、P15-G03、P15-G04、P15-X33。解锁 P15-D11、P15-D43、P15-D44、P15-G05、P15-R24、P15-X06、P15-X27、P15-X42。
- [上游](../../tasks/p15-1-gateway.json#L200) `watch` ← P15-R07、`session` ← P15-R22、`note` ← P15-M13、`axum`、`futures-util`。直接使用者 P15-R24、P15-S45、P15-S13、P15-S37。
- 写集 owns `crates/agent-gateway/src/push.rs`。tests `crates/agent-gateway/tests/gateway/http_push.rs`。[change](../../tasks/p15-1-gateway.json#L206) 0 项，[write](../../tasks/p15-1-gateway.json#L207) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-gateway.json#L197) 2。[挑战 3](../../tasks/_p15-challenges.json#L421)。外环[主责 / by](goal-outer.md) 0 / 41。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-gateway.json#L209) 1=1,4、2=3,5,14,15、3=2,13、4=7,9,11,12,10、5=6、6=8。组外 16。[点名](../../tasks/p15-1-gateway.json#L130) 1 `sse_frame_is_id_and_data`、2 `heartbeat_every_15s`、3 `resume_from_any_seq_no_gap_no_dup`、4 `cleaned_position_sends_reset`、5 `server_restart_client_continues`、6 `one_stream_carries_session_too`、7 `session_stream_replays_log_then_live`、8 `compaction_event_carries_its_line`、9 `fragments_are_not_replayed`、10 `stream_off_sends_whole_answers_only`、11 `live_changes_and_settled_are_pushed`、12 `session_open_elsewhere_is_read_only`、13 `shutdown_closes_open_streams`、14 `slow_page_does_not_slow_others`、15 `eight_tabs_still_can_send`、16 `stream_needs_the_token` ✓。
- —。红 `cargo nextest run -p agent-gateway --features testkit --test gateway http_push::`。绿 同命令。

### P15-S03

**找到和拉起 Gateway** · 批 1 · 无 kind · L · 18 轮 · 扩控复 · [原件 L218](../../tasks/p15-1-gateway.json#L218) · 另审，若采纳在原批骨架前定兼容面，批 1

- 设计 [模块 18.1](10-modules.md#L1570)，[读](../../tasks/p15-1-gateway.json#L230) `gateway-1-1`、`runner-13`、`runner-3-4`、`gateway-2-3`、`runner-1`。S-4 到 S-6、R-98、R-99。S-132 里 connect 那一半、S-133 里等着的那句。换新的那个函数（命令行的 --replace 归 P15-S09）。
- 卡约 两个终端首次请求只启动一个后台，核对旧端口身份和关闭终端后的存活。拒绝 重用失效地址并向未经验证的进程发令牌。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 23 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) API-02、OPS-02。片 gate-1。功能点名 12.1，例名反查 12.1，场景 —。

**另审增量**　原约　可发现正在运行的 Gateway，按需启动并校验身份。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。若产品需要严格本地，在查找、复用或拉起前判断是否允许。保留标准用户自动接入。理由与反例　autostart=false 与不准连接语义不同。
**验收差异**　`review_s03_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。严格产品在后台存活和不存在时均零连接、零启动、零关闭他人进程。普通产品仍可复用。取证 `crates/agent-gateway/tests/gateway/gateway_connect.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-R23、P15-S04。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-A14、P15-R24、P15-S07、P15-S09、P15-S33、P15-S39、P15-X06。
- [上游](../../tasks/p15-1-gateway.json#L331) `Remote` ← P15-R23、`run` ← P15-S04、`os_service` ← P15-G04、`Command`、`Unix 上不跟着终端收 Ctrl-C。Windows 用 creation_flags`。直接使用者 P15-B37、P15-B33、P15-S35、P15-S07、P15-S09、P15-S33、P15-R24、P15-A14、P15-S28、P15-S37。
- 写集 owns `crates/agent-gateway/src/connect.rs`、`crates/agent-gateway/src/os_spawn.rs`。tests `crates/agent-gateway/tests/gateway/gateway_connect.rs`、`crates/agent-gateway/tests/gateway/os_gateway_spawn.rs`。[change](../../tasks/p15-1-gateway.json#L337) 0 项，[write](../../tasks/p15-1-gateway.json#L338) 2 项。
- 整卡附项 [benign](../../tasks/p15-1-gateway.json#L327) 3、[evidence](../../tasks/p15-1-gateway.json#L328) 1。[挑战 5](../../tasks/_p15-challenges.json#L422)。外环[主责 / by](goal-outer.md) 0 / 4。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-gateway.json#L341) 1=2,4、2=5,3,1,7,8,11,12、3=6、4=9,10,16,17、5=13,14,15、6=21,22、7=18,19,20,23。[点名](../../tasks/p15-1-gateway.json#L231) 1 `two_terminals_start_one_server`、2 `running_server_is_reused`、3 `fake_server_on_old_port_never_gets_token`、4 `slow_health_counts_as_absent`、5 `pid_zero_means_not_running`、6 `here_is_named_when_it_holds_the_lock`、7 `stale_gateway_json_after_kill`、8 `leftover_here_is_overwritten`、9 `spawned_server_is_detached_with_log`、10 `windows_server_has_a_console_and_no_window`、11 `broken_binary_reports_log_path`、12 `ten_seconds_without_answer`、13 `starting_server_is_waited_for`、14 `stuck_boot_says_where`、15 `closing_server_is_waited_out`、16 `ctrl_c_in_chat_keeps_server`、17 `closing_terminal_keeps_tasks`、18 `compatible_old_server_is_used_with_notice`、19 `idle_incompatible_server_is_replaced`、20 `busy_incompatible_server_is_not_killed`、21 `replace_swaps_even_when_busy`、22 `shutdown_wait_stops_at_45s`、23 `installed_service_is_restarted`。
- linux、macos、windows。红 `cargo nextest run -p agent-gateway --features testkit --test gateway gateway_connect:: os_gateway_spawn::`。绿 同命令。

### P15-S04

**gateway 命令** · 批 1 · 无 kind · L · 17 轮 · 扩控复 · [原件 L350](../../tasks/p15-1-gateway.json#L350) · 原批 1

- 设计 [模块 18.1](10-modules.md#L1570)，[读](../../tasks/p15-1-gateway.json#L362) `gateway-1-1`、`gateway-7`、`runner-1`、`gateway-2-1`。S-1 到 S-3（网页令牌作废那句归 P15-S10）、S-171、S-7、gateway::here（S-132）、S-71 里“不退出”那一半、S-73 的 boots.json。
- 卡约 启动时先开放健康查询，数据库异常时仍可诊断且失败竞争者无写入。拒绝 未取得锁仍覆写获胜者的连接文件。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 17 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) OPS-02。片 gate-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　先写成 JSON 再遮密钥，值里的引号、反斜杠、换行被转义以后对不上，原样留在日志里。用 `cut_while_rewriting_gateway_json_keeps_old` 锁住“子进程启动，在写完临时文件、改名之前强杀。再正常起一次”的实际结果。与 `last_port_taken_is_not_fatal` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 未取得锁仍覆写获胜者的连接文件 仍能过，重开此卡断言与实跑证据。

- 等 P15-B10、P15-R05、P15-S01。隐式等 P15-G01、P15-G02、P15-G03、P15-G04、P15-X01。解锁 P15-D11、P15-D13、P15-D43、P15-D44、P15-G05、P15-S03、P15-S41、P15-X06、P15-X09、P15-X13、P15-X17、P15-X21、P15-X27、P15-X30、P15-X42。
- [上游](../../tasks/p15-1-gateway.json#L439) `lock` ← P15-R05、`gateway` ← P15-S01、`StopSignals`、`replace_file` ← P15-G02、`Secrets` ← P15-G02、`read` ← P15-B10。直接使用者 P15-D20、P15-D31、P15-S03、P15-S33、P15-B51、P15-R43、P15-S21。
- 写集 owns `crates/agent-gateway/src/mode.rs`、`crates/agent-cli/src/cmd/gateway.rs`。tests `crates/agent-gateway/tests/gateway/gateway_boot.rs`、`crates/agent-cli/tests/gateway/cmd_gateway.rs`。[change](../../tasks/p15-1-gateway.json#L446) 0 项，[write](../../tasks/p15-1-gateway.json#L447) 2 项。
- 整卡附项 [benign](../../tasks/p15-1-gateway.json#L435) 2、[evidence](../../tasks/p15-1-gateway.json#L436) 1。[挑战 4](../../tasks/_p15-challenges.json#L423)。外环[主责 / by](goal-outer.md) 0 / 103。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-gateway.json#L450) 1=1,3、2=7,8,9,10,11、3=4,6,15、4=2,17、5=5、6=14、7=12,13、8=16。[点名](../../tasks/p15-1-gateway.json#L363) 1 `door_opens_before_database`、2 `loser_touches_nothing`、3 `gateway_json_has_these_fields`、4 `clean_exit_keeps_port_zeroes_pid`、5 `here_adds_and_removes_one_key`、6 `cut_while_rewriting_gateway_json_keeps_old`、7 `port_choice_order`、8 `fixed_port_taken_exits_1`、9 `service_with_a_taken_port_goes_to_rescue`、10 `last_port_taken_is_not_fatal`、11 `foreground_prints_address`、12 `log_is_json_masked_and_rotated`、13 `log_has_no_prompts`、14 `boots_are_recorded`、15 `killed_while_opening_can_start_again`、16 `broken_data_keeps_the_process_up`、17 `chat_works_while_gateway_runs`。
- linux、macos、windows。红 `cargo nextest run -p agent-gateway --features testkit --test gateway gateway_boot:: && cargo nextest run -p agent-cli --test gateway cmd_gateway::`。绿 同命令。

### P15-S05

**五段计时** · 批 1 · 无 kind · S · 17 轮 · 控复 · [原件 L460](../../tasks/p15-1-gateway.json#L460) · 原批 1

- 设计 [模块 18.7](10-modules.md#L1680)，[读](../../tasks/p15-1-gateway.json#L472) `gateway-9-1`、`runner-17`、`runner-2-2`、`flow-4-1`。9.1。
- 卡约 以事件与重启时间轴对照排队、等待及执行时长，排除休眠区间。拒绝 重复开始事件打开重叠计时段。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 7 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) OPS-06。片 drive-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　几步交错、同一段里关了两次机、没开就来关的，样例里没有，算错也全绿。用 `restart_in_the_middle_is_still_one_part` 锁住“把这些事件交给 parts”的实际结果。与 `late_report_changes_nothing` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 重复开始事件打开重叠计时段 仍能过，重开此卡断言与实跑证据。

- 等 P15-R03。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-S07、P15-S39、P15-X06、P15-X30。
- [上游](../../tasks/p15-1-gateway.json#L507) `apply` ← P15-R03、`Rig` ← P15-G04、`Event` ← P15-G03。直接使用者 P15-S39、P15-S07、P15-S08、P15-S23、P15-S27。
- 写集 owns `crates/agent-runner/src/trace/spans.rs`。tests `crates/agent-runner/tests/gateway/trace_spans.rs`。[change](../../tasks/p15-1-gateway.json#L511) 0 项，[write](../../tasks/p15-1-gateway.json#L512) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-gateway.json#L504) 1。[挑战 3](../../tasks/_p15-challenges.json#L424)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-gateway.json#L514) 1=1、2=2,5、3=4、4=7,6,3。[点名](../../tasks/p15-1-gateway.json#L473) 1 `three_parts_are_separate`、2 `second_start_does_not_open_twice`、3 `other_steps_and_attempts_are_left_alone`、4 `skipped_and_ended_close_everything`、5 `late_report_changes_nothing`、6 `three_spans_add_up`、7 `restart_in_the_middle_is_still_one_part`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test gateway trace_spans::`。绿 同命令。

### P15-S06

**开机服务** · 批 1 · 无 kind · L · 23 轮 · 替控复 · [原件 L601](../../tasks/p15-1-gateway.json#L601) · 原批 1

- 设计 [模块 18.4](10-modules.md#L1626)，[读](../../tasks/p15-1-gateway.json#L613) `gateway-5`、`gateway-1-1`、`gateway-7`、`runner-12-1`。第 5 节，含 S-57 的试读和局域网试连（doctor 也调）、S-170 的代理、S-172 里命令打的那一行。写文件、调系统命令在 ops/os_service.rs，--fix、引导、健康页也用它。
- 卡约 安装服务后强停重启恢复任务，卸载保留数据，未经同意不保存凭证。拒绝 启动失败仍标成已安装且不恢复原有状态。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 30 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) OPS-02。片 gate-1。功能点名 —，例名反查 —，场景 PT02。

**保留理由**　路径里有空格、&、%、引号时服务文件写坏，样例的 PATH 太干净，看不出没转义。用 `kill_9_then_tasks_resume` 锁住“强杀 Gateway”的实际结果。与 `declining_keys_still_installs` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 启动失败仍标成已安装且不恢复原有状态 仍能过，重开此卡断言与实跑证据。

- 等 P15-E12、P15-R12、P15-R20、P15-S07、P15-S09。隐式等 P15-G01、P15-G02、P15-G03、P15-G04、P15-X33、P15-X34。解锁 P15-D21、P15-S08、P15-S29、P15-X06、P15-X21、P15-X30。
- [上游](../../tasks/p15-1-gateway.json#L742) `Linux：装、起、停、没登录也跑`、`macOS：装、起、停`、`Windows：计划任务，不要管理员`、`Remote` ← P15-R23、`doctor` ← P15-S07、`Vault` ← P15-B15、`upstream` ← P15-E12。直接使用者 P15-X33、P15-X34、P15-S08、P15-C45、P15-S37、P15-S22、P15-S29。
- 写集 owns `crates/agent-cli/src/cmd/service.rs`、`crates/agent-runner/src/ops/os_service.rs`。edits `crates/agent-cli/src/cmd/doctor.rs`、`crates/agent-cli/src/cmd/gateway.rs`、`crates/agent-gateway/src/connect.rs`、`crates/agent-runner/src/parts.rs`。tests `crates/agent-cli/tests/gateway/service_files.rs`、`crates/agent-cli/tests/gateway/os_service.rs`。[change](../../tasks/p15-1-gateway.json#L750) 4 项，[write](../../tasks/p15-1-gateway.json#L755) 2 项。
- 整卡附项 [benign](../../tasks/p15-1-gateway.json#L738) 7、[evidence](../../tasks/p15-1-gateway.json#L739) 4。[挑战 5](../../tasks/_p15-challenges.json#L425)。外环[主责 / by](goal-outer.md) 0 / 13。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-gateway.json#L758) 1=1,2,3,12,13、2=5,6,7,8,9,23、3=10,11、4=16,17,19,15、5=21,22,20、6=30、7=24,25、8=27,26,29,28、9=4,14,18。[点名](../../tasks/p15-1-gateway.json#L614) 1 `linux_unit_matches_sample`、2 `mac_plist_matches_sample`、3 `windows_task_matches_sample`、4 `service_sees_the_terminals_path`、5 `saves_keys_only_after_asking`、6 `declining_keys_still_installs`、7 `proxy_from_the_terminal_is_kept`、8 `no_proxy_no_question`、9 `install_replaces_running_server`、10 `install_waits_while_starting`、11 `failed_start_is_rolled_back`、12 `no_linger_still_installs`、13 `no_systemd_says_what_to_do`、14 `stop_stays_stopped`、15 `dead_service_is_said_by_any_command`、16 `windows_stop_disables_task_first`、17 `windows_start_enables_task_first`、18 `kill_9_then_tasks_resume`、19 `status_reports_five_things`、20 `installed_flag_follows_install`、21 `uninstall_keeps_data`、22 `purge_needs_the_word_delete`、23 `install_twice_is_fine`、24 `mac_protected_folders_named`、25 `mac_denied_folder_is_named_too`、26 `mac_lan_address_named`、27 `only_lan_addresses_are_probed`、28 `two_rows_of_one_item_come_out_as_one`、29 `unreachable_everywhere_is_not_a_permission`、30 `every_command_restarts_the_service_not_the_process`。
- linux、macos、windows。红 `cargo nextest run -p agent-cli --test gateway service_files:: os_service::`。绿 同命令。

### P15-S07

**体检十二项** · 批 1 · 无 kind · L · 19 轮 · 控复 · [原件 L830](../../tasks/p15-1-gateway.json#L830) · 原批 1

- 设计 [模块 18.5](10-modules.md#L1642)，[读](../../tasks/p15-1-gateway.json#L842) `gateway-6-1`、`gateway-8`、`00-14`、`box-13`。S-60（含 full 才扫库）、S-177、S-62、S-136、S-66 的 stops。--probe 里后几批才有的先记 off。
- 卡约 逐项核对十二项诊断与退出码，单项超时不得截断后续报告。拒绝 把临时后台可用误判为已安装服务健康。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 30 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) OPS-04。片 gate-1。功能点名 20.2，例名反查 20.2，场景 PT18。

**保留理由**　“停着又说不出在等什么”只对样例那两种判得对，换个搭配就漏报或冤枉。用 `server_down_is_off_not_fail` 锁住“各跑 openagent doctor”的实际结果。与 `idle_machine_is_all_ok` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 把临时后台可用误判为已安装服务健康 仍能过，重开此卡断言与实跑证据。

- 等 P15-B15、P15-E16、P15-R46、P15-S03、P15-S05。隐式等 P15-G01、P15-G02、P15-G03、P15-G04、P15-X33。解锁 P15-D11、P15-D21、P15-D32、P15-D40、P15-D43、P15-D44、P15-G05、P15-R43、P15-S06、P15-S08、P15-S09、P15-S24、P15-S31、P15-S33、P15-S35、P15-X06、P15-X21、P15-X27、P15-X30、P15-X42。
- [上游](../../tasks/p15-1-gateway.json#L970) `all_checks`、`probe` ← P15-E16、`backup` ← P15-R02、`parts` ← P15-S05、`connect` ← P15-S03、`rusqlite`。直接使用者 P15-S06、P15-S08、P15-S24、P15-R43、P15-D32、P15-S21、P15-S22、P15-S34、P15-S31。
- 写集 owns `crates/agent-runner/src/ops/doctor.rs`、`crates/agent-runner/src/ops/status.rs`、`crates/agent-cli/src/cmd/doctor.rs`。tests `crates/agent-runner/tests/gateway/ops_doctor.rs`、`crates/agent-cli/tests/gateway/cmd_doctor.rs`。[change](../../tasks/p15-1-gateway.json#L977) 0 项，[write](../../tasks/p15-1-gateway.json#L978) 3 项。
- 整卡附项 [benign](../../tasks/p15-1-gateway.json#L966) 7、[evidence](../../tasks/p15-1-gateway.json#L967) 1。[挑战 5](../../tasks/_p15-challenges.json#L426)。外环[主责 / by](goal-outer.md) 0 / 93。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-gateway.json#L982) 1=6、2=7,8,23,24、3=9,10,11、4=12,13,15,16,17,18,14、5=19,20,21、6=28,27,29、7=1,2,3,4,5,22,30、8=25,26。[点名](../../tasks/p15-1-gateway.json#L843) 1 `twelve_items_in_order`、2 `idle_machine_is_all_ok`、3 `server_down_is_off_not_fail`、4 `borrowed_gateway_does_not_hide_a_dead_service`、5 `only_fail_sets_exit_1`、6 `hung_item_times_out_others_fine`、7 `missing_key_stops_only_that_model`、8 `broken_pack_stops_only_that_pack`、9 `stale_scheduler_fails_ready`、10 `a_step_waiting_for_nothing_fails_the_checkup`、11 `steps_that_say_why_are_not_stuck`、12 `isolation_missing_names_install_command`、13 `doctor_prints_each_isolation_level`、14 `doctor_says_what_cannot_be_limited`、15 `doctor_names_locked_ssh_keys`、16 `doctor_says_copy_dirs_not_used`、17 `isolation_note_is_printed_as_is`、18 `doctor_says_what_commands_can_read`、19 `storage_flags_damage_and_loose_token`、20 `timed_doctor_never_scans_the_database`、21 `slow_scan_is_not_a_warning`、22 `fast_items_print_before_slow_ones`、23 `delivery_and_budget_report_problems`、24 `default_run_costs_nothing`、25 `probe_tells_cost_first_and_cleans_up`、26 `probe_marks_later_items_off`、27 `session_can_read_status_and_doctor`、28 `status_reports_protocol_and_busy`、29 `slots_follow_who_is_really_working`、30 `doctor_without_a_server_changes_nothing`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test gateway ops_doctor:: && cargo nextest run -p agent-cli --test gateway cmd_doctor::`。绿 同命令。

### P15-S08

**修复和诊断包** · 批 1 · 无 kind · M · 27 轮 · 控复 · [原件 L1057](../../tasks/p15-1-gateway.json#L1057) · 原批 1

- 设计 [模块 18.5](10-modules.md#L1642)，[读](../../tasks/p15-1-gateway.json#L1069) `gateway-6-1`、`gateway-9-2`、`runner-17`、`00-14`、`box-13`。S-61（除了“配置退回上一份好的”）、S-63。
- 卡约 先列修复项再经确认逐项执行，诊断包只含允许字段且不主动外发。拒绝 导出诊断时无预览直接附加原始对话。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 12 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) OPS-04。片 gate-1。功能点名 —，例名反查 —，场景 —。

**只补验收**　原约　诊断包按字段选择并且修复须确认。建议补入 cases 和对应施工组。不扩大诊断包字段。组件来源与依赖只在授权列表查看，诊断不启动被禁组件。理由与反例　用户判断能否删除需要原因，诊断不能成为执行入口。
**验收差异**　`review_s08_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。在普通列表能查出来源和依赖的前提下，诊断包仍只含原白名单，秘密标记零命中。无服务启动和密钥读取。取证 `crates/agent-runner/tests/gateway/ops_fix.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-B22、P15-B36、P15-B53、P15-S06、P15-S07。隐式等 P15-G01、P15-G02、P15-G03、P15-G04、P15-X32、P15-X34。解锁 P15-X06、P15-X21。
- [上游](../../tasks/p15-1-gateway.json#L1126) `Fix` ← P15-S07、`sweep` ← P15-E08、`list` ← P15-B53、`install` ← P15-S06、`mask` ← P15-B15、`parts` ← P15-S05、`mask` ← P15-B36、`on` ← P15-B22。直接使用者 P15-S21、P15-S36。
- 写集 owns `crates/agent-runner/src/ops/fix.rs`、`crates/agent-runner/src/ops/bundle.rs`。edits `crates/agent-cli/src/cmd/doctor.rs`、`crates/agent-cli/tests/gateway/cmd_doctor.rs`。tests `crates/agent-runner/tests/gateway/ops_fix.rs`、`crates/agent-runner/tests/gateway/ops_bundle.rs`。[change](../../tasks/p15-1-gateway.json#L1135) 2 项，[write](../../tasks/p15-1-gateway.json#L1138) 2 项。
- 整卡附项 [benign](../../tasks/p15-1-gateway.json#L1122) 2、[evidence](../../tasks/p15-1-gateway.json#L1123) 1。[挑战 4](../../tasks/_p15-challenges.json#L427)。外环[主责 / by](goal-outer.md) 0 / 4。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-gateway.json#L1141) 1=1,5、2=2,6、3=3、4=4、5=7,10,11、6=8,9、7=12。[点名](../../tasks/p15-1-gateway.json#L1070) 1 `fix_lists_then_asks`、2 `fix_clears_dead_leftovers_only`、3 `fix_sweeps_only_abandoned_envs`、4 `fix_rebuilds_index_and_service_file`、5 `fix_never_touches_your_things`、6 `fix_interrupted_then_again`、7 `bundle_has_only_listed_fields`、8 `bundle_has_no_canary`、9 `bundle_raw_log_needs_flag_and_preview`、10 `bundle_enough_to_find_seeded_bug`、11 `bundle_sends_nothing`、12 `fix_and_bundle_run_from_the_command_line`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test gateway ops_fix:: ops_bundle:: && cargo nextest run -p agent-cli --test gateway cmd_doctor::`。绿 同命令。

### P15-S09

**补密钥、改配置、关门** · 批 1 · 无 kind · M · 21 轮 · 控复 · [原件 L1150](../../tasks/p15-1-gateway.json#L1150) · 原批 1

- 设计 [模块 18.5](10-modules.md#L1642)，[读](../../tasks/p15-1-gateway.json#L1162) `gateway-1-2`、`gateway-4-7`、`gateway-2-5`、`runner-4`、`00-7`。连上以后补缺（S-10）。S-91、ops link、shutdown、openagent gateway --replace。取值、指纹在 P15-S44。从提交到模型的整条路归 P15-S33。
- 卡约 补交密钥和修改配置须来自授权方，后台关闭前先回成功，核对实际落盘。拒绝 自动使用另一终端的不同密钥补缺。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 13 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) OPS-02、UI-06。片 gate-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　改好了文件、还没答复就断电，同一条重发又备份一遍，undo 退回的是已经改过的那份。用 `terminal_with_other_key_does_not_fill` 锁住“持另一把密钥的终端连上来走补缺。再换持原来那把的终端连一次。再对那两个各 connect 一次”的实际结果。与 `gap_is_filled_by_a_later_terminal` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 自动使用另一终端的不同密钥补缺 仍能过，重开此卡断言与实跑证据。

- 等 P15-B13、P15-B15、P15-R21、P15-S03、P15-S07、P15-S44。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-B46、P15-R43、P15-S06、P15-S10、P15-S33、P15-S41、P15-X06。
- [上游](../../tasks/p15-1-gateway.json#L1221) `undo` ← P15-B13、`replace` ← P15-S03、`drain` ← P15-R21、`give` ← P15-S44。直接使用者 P15-S10、P15-S19、P15-S21、P15-S29。
- 写集 owns `crates/agent-runner/src/ops/config.rs`、`crates/agent-runner/src/ops/link.rs`。edits `crates/agent-gateway/src/connect.rs`、`crates/agent-gateway/src/mode.rs`、`crates/agent-cli/src/cmd/gateway.rs`、`crates/agent-cli/tests/gateway/cmd_gateway.rs`、`crates/agent-gateway/tests/gateway/gateway_connect.rs`、`crates/agent-gateway/tests/gateway/gateway_boot.rs`、`crates/agent-runner/src/ops/env.rs`、`crates/agent-runner/tests/gateway/ops_env.rs`。tests `crates/agent-runner/tests/gateway/ops_config.rs`。[change](../../tasks/p15-1-gateway.json#L1226) 8 项，[write](../../tasks/p15-1-gateway.json#L1235) 2 项。
- 整卡附项 —。[挑战 3](../../tasks/_p15-challenges.json#L428)。外环[主责 / by](goal-outer.md) 0 / 3。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-gateway.json#L1238) 1=1,2、2=3、3=4,5,6,7、4=9,8、5=12,10、6=11,13。[点名](../../tasks/p15-1-gateway.json#L1163) 1 `gap_is_filled_by_a_later_terminal`、2 `auth_failure_forgets_the_filled_value`、3 `terminal_with_other_key_does_not_fill`、4 `config_set_reads_whole_before_write`、5 `accepting_a_changed_project_is_a_command_too`、6 `config_undo_restores`、7 `session_config_change_waits_for_you`、8 `keys_links_and_shutdown_are_yours_only` ✓、9 `login_code_is_fresh_each_time`、10 `shutdown_replies_then_stops`、11 `gateway_replace_from_the_command_line`、12 `first_signal_drains_second_stops_now`、13 `broken_config_keeps_gateway_up`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test gateway ops_config:: ops_env:: && cargo nextest run -p agent-cli --test gateway cmd_gateway:: && cargo nextest run -p agent-gateway --features testkit --test gateway gateway_connect:: gateway_boot::`。绿 同命令。

### P15-S33

**密钥走到底** · 批 1 · 无 kind · M · 27 轮 · 控复 · [原件 L1247](../../tasks/p15-1-gateway.json#L1247) · 原批 1

- 设计 [模块 18.5](10-modules.md#L1642)，[读](../../tasks/p15-1-gateway.json#L1259) `gateway-1-2`、`runner-4`、`00-7`。1.2，任务从哪个终端提交，模型收到的就是哪一把。缺了等、重启后不换账号。ops/env.rs 里补上 S-13 那条提醒、选了 use the current one 以后怎么算。
- 卡约 两个终端分别提交并重启，核对实际模型收到对应账户密钥且无持久泄露。拒绝 重启后默选最后登录账户继续遗留任务。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 13 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) OPS-02。片 gate-1。功能点名 —，例名反查 —，场景 PT18。

**保留理由**　几个任务交错着跑时串了钥匙，按最后连上的终端取，或会话一重开就换了一把。用 `after_restart_waits_then_resumes_when_terminal_connects` 锁住“强杀 Gateway，从没有密钥的环境重启。之后带同一把密钥的终端发 give_env”的实际结果。与 `same_key_everywhere_asks_nothing` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 重启后默选最后登录账户继续遗留任务 仍能过，重开此卡断言与实跑证据。

- 等 P15-B36、P15-L08、P15-R20、P15-S03、P15-S07、P15-S09。隐式等 P15-G01、P15-G02、P15-G03、P15-G04、P15-X34。解锁 P15-X06。
- [上游](../../tasks/p15-1-gateway.json#L1320) `find` ← P15-S44、`admit` ← P15-R12、`run` ← P15-S04、`connect_with` ← P15-S03、`FakeModelServer`。直接使用者 —。
- 写集 edits `crates/agent-cli/tests/gateway/cmd_gateway.rs`、`crates/agent-runner/src/ops/env.rs`。tests `crates/agent-gateway/tests/gateway/gateway_env.rs`。[change](../../tasks/p15-1-gateway.json#L1326) 2 项，[write](../../tasks/p15-1-gateway.json#L1329) 0 项。
- 整卡附项 [benign](../../tasks/p15-1-gateway.json#L1316) 2、[evidence](../../tasks/p15-1-gateway.json#L1317) 1。[挑战 5](../../tasks/_p15-challenges.json#L452)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-gateway.json#L1330) 1=6、2=10,11、3=1,2,3,4,5,7,8,9,12,13。[点名](../../tasks/p15-1-gateway.json#L1260) 1 `task_uses_key_of_its_own_terminal` ✓、2 `same_key_everywhere_asks_nothing` ✓、3 `values_never_in_db_log_or_reply` ✓、4 `missing_key_waits_with_secret_ask` ✓、5 `any_command_fills_the_missing_key` ✓、6 `first_unattended_use_suggests_saving`、7 `after_restart_waits_then_resumes_when_terminal_connects` ✓、8 `restart_never_switches_account_silently` ✓、9 `two_accounts_come_back_each_with_its_own_key` ✓、10 `use_current_answers_all_tasks_once`、11 `a_third_key_is_asked_about_again`、12 `same_key_two_terminals_no_ask` ✓、13 `doctor_probe_really_runs_a_task` ✓。
- linux、macos、windows。红 `cargo nextest run -p agent-gateway --features testkit --test gateway gateway_env:: && cargo nextest run -p agent-cli --test gateway cmd_gateway::`。绿 同命令。

### P15-S35

**能同时打开的文件数** · 批 1 · 无 kind · S · 27 轮 · 替控复 · [原件 L770](../../tasks/p15-1-gateway.json#L770) · 原批 1

- 设计 [模块 18.4](10-modules.md#L1626)，[读](../../tasks/p15-1-gateway.json#L782) `gateway-1-1`、`gateway-6-1`、`00-3`。S-131。
- 卡约 高并发连接时核对后台可用文件数和子命令继承上限。拒绝 将后台调高的文件限制泄漏给普通命令。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [main.rs](../../../crates/agent-cli/src/main.rs)。测试 5 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) OPS-02。片 chat-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　只对样例那四种数字对，硬上限在 65536 上面、软硬相等、减半减过了头反而设低。用 `refused_number_is_halved` 锁住“raise(None)”的实际结果。与 `commands_keep_the_old_limit` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 将后台调高的文件限制泄漏给普通命令 仍能过，重开此卡断言与实跑证据。

- 等 P15-B33、P15-E03、P15-R24、P15-S07。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-X06。
- [上游](../../tasks/p15-1-gateway.json#L811) `nix`、`keep_files` ← P15-E03、`spawn` ← P15-S03、`mail` ← P15-B33。直接使用者 —。
- 写集 owns `crates/agent-cli/src/os_limits.rs`。edits `crates/agent-cli/src/main.rs`、`crates/agent-cli/src/cmd/gateway.rs`、`crates/agent-gateway/src/connect.rs`、`crates/agent-runner/src/ops/doctor.rs`。tests `crates/agent-cli/tests/gateway/os_limits.rs`。[change](../../tasks/p15-1-gateway.json#L816) 4 项，[write](../../tasks/p15-1-gateway.json#L821) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-gateway.json#L807) 1、[evidence](../../tasks/p15-1-gateway.json#L808) 1。[挑战 3](../../tasks/_p15-challenges.json#L454)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-gateway.json#L823) 1=1、2=2、3=3,5、4=4。[点名](../../tasks/p15-1-gateway.json#L783) 1 `soft_limit_goes_up`、2 `refused_number_is_halved`、3 `many_connections_do_not_run_out`、4 `server_started_by_a_chat_knows_the_first_number`、5 `commands_keep_the_old_limit` ✓。
- linux、macos。红 `cargo nextest run -p agent-cli --test gateway os_limits::`。绿 同命令。

### P15-S39

**openagent trace，一个任务每一步** · 批 1 · 无 kind · M · 27 轮 · 控复 · [原件 L520](../../tasks/p15-1-gateway.json#L520) · 原批 1

- 设计 [模块 18.7](10-modules.md#L1680)，[读](../../tasks/p15-1-gateway.json#L532) `gateway-9-2`、`gateway-9-1`、`route-10`。9.2（走进子任务、送达那一段归 P15-S23），R-116 归这里。
- 卡约 以事件和请求原件核对跟踪时间、故障阶段及脱敏回放，观察不扰动运行。拒绝 读取追踪时重放真实网络请求。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 11 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) OPS-05、OPS-06。片 care-1。功能点名 20.1，例名反查 20.1，场景 —。

**保留理由**　工具的用时按挨着的两条配对，几个工具并排跑、先叫的后回来，就张冠李戴。用 `restarted_attempt_is_still_one` 锁住“openagent trace &lt;任务&gt; --json”的实际结果。与 `tracing_does_not_disturb_running_task` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 读取追踪时重放真实网络请求 仍能过，重开此卡断言与实跑证据。

- 等 P15-B53、P15-R12、P15-S03、P15-S05。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-S23、P15-S27、P15-X06、P15-X30。
- [上游](../../tasks/p15-1-gateway.json#L584) `parts` ← P15-S05、`seen_at` ← P15-B53、`under` ← P15-L10、`AssistantMessage`。直接使用者 P15-S14、P15-S17、P15-S23、P15-S27。
- 写集 owns `crates/agent-runner/src/trace/view.rs`、`crates/agent-runner/src/trace/why.rs`、`crates/agent-cli/src/cmd/trace.rs`。tests `crates/agent-runner/tests/gateway/trace_view.rs`、`crates/agent-cli/tests/gateway/cmd_trace.rs`。[change](../../tasks/p15-1-gateway.json#L589) 0 项，[write](../../tasks/p15-1-gateway.json#L590) 3 项。
- 整卡附项 [benign](../../tasks/p15-1-gateway.json#L580) 1、[evidence](../../tasks/p15-1-gateway.json#L581) 1。[挑战 5](../../tasks/_p15-challenges.json#L458)。外环[主责 / by](goal-outer.md) 0 / 9。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-gateway.json#L594) 1=1,2,7、2=3,4,10、3=6,5、4=8,9,11。[点名](../../tasks/p15-1-gateway.json#L533) 1 `trace_prints_every_step_with_times`、2 `step_and_json_flags`、3 `every_fail_kind_has_words_and_action`、4 `died_at_stage_comes_from_last_event`、5 `what_model_saw_matches_sent_request`、6 `play_keys_move_and_quit`、7 `restarted_attempt_is_still_one`、8 `tracing_does_not_disturb_running_task`、9 `half_written_log_still_plays`、10 `reply_carries_words_and_buttons`、11 `trace_sends_nothing`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test gateway trace_view:: && cargo nextest run -p agent-cli --test gateway cmd_trace::`。绿 同命令。

### P15-S44

**这个任务用哪把钥匙** · 批 1 · 无 kind · S · 17 轮 · 控复 · [原件 L993](../../tasks/p15-1-gateway.json#L993) · 原批 1

- 设计 [模块 18.5](10-modules.md#L1642)，[读](../../tasks/p15-1-gateway.json#L1005) `gateway-1-2`、`runner-4`、`00-6`。1.2 的取值、指纹（S-8、S-9、S-123）和待办那句话。补缺表本身。关口（P15-R12）只要这几个函数，不用等 Gateway 的补缺、改设置、关门。
- 卡约 核对提交、排队和子任务取钥来源，指纹不符时必须报告缺失。拒绝 仅按变量名缓存令不同账户任务共用同一密钥。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 8 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) OPS-02。片 drive-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　四处的次序和指纹各自对，合在一起就错，指纹对不上时停在那一处报缺，不接着往下找。上级带的也去比指纹。用 `mismatched_fingerprint_counts_as_missing` 锁住“给这次尝试取值。再把密钥文件删掉取一次。再把 Gateway 环境里的乙也拿掉取一次。最后给一个没记过指纹的任务取一次”的实际结果。与 `child_uses_parents_key` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 仅按变量名缓存令不同账户任务共用同一密钥 仍能过，重开此卡断言与实跑证据。

- 等 P15-B15、P15-E12、P15-R08。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-R12、P15-S09、P15-X06。
- [上游](../../tasks/p15-1-gateway.json#L1044) `env_names` ← P15-B15、`NewRun` ← P15-R08、`print_of` ← P15-R08、`upstream` ← P15-E12。直接使用者 P15-S09、P15-S33、P15-R12。
- 写集 owns `crates/agent-runner/src/ops/env.rs`。tests `crates/agent-runner/tests/gateway/ops_env.rs`。[change](../../tasks/p15-1-gateway.json#L1049) 0 项，[write](../../tasks/p15-1-gateway.json#L1050) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-gateway.json#L1041) 1。[挑战 3](../../tasks/_p15-challenges.json#L463)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-gateway.json#L1052) 1=1,2,3,4,5、2=6,7、3=8。[点名](../../tasks/p15-1-gateway.json#L1006) 1 `submit_env_carries_referenced_vars`、2 `lookup_order_is_fixed`、3 `scheduled_commands_get_the_proxy_too`、4 `child_uses_parents_key`、5 `each_session_gets_its_tasks_key`、6 `mismatched_fingerprint_counts_as_missing`、7 `two_accounts_of_one_name_are_both_kept`、8 `a_task_not_started_yet_still_knows_its_key`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test gateway ops_env::`。绿 同命令。

### P15-S10

**文件、交付物、登录** · 批 2A · 无 kind · L · 51 轮 · 扩控复 · [原件 L6](../../tasks/p15-2a-gateway.json#L6) · 原批 2A

- 设计 [模块 18.1](10-modules.md#L1570)，[读](../../tasks/p15-2a-gateway.json#L18) `gateway-2-1`、`gateway-2-3`、`gateway-2-4`、`tools-6`、`gateway-2-5`。2.1 的文件、S-15、S-24、S-124（连同 S-3 里端口被占就全作废）、2.4（ui --at 除外）。openagent ui 放在 cmd/gateway.rs。
- 卡约 上传文件按内容校验，网页交付物隔离控制台存储，轮换登录后旧凭证失效。拒绝 让不受信任的 HTML 产物与控制台共享登录域。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 26 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) API-02。片 web-2A。功能点名 —，例名反查 —，场景 AT27。

**保留理由**　用 `half_upload_not_listed` 锁住“连接断开”的实际结果。与 `html_artifact_interactive_works` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 让不受信任的 HTML 产物与控制台共享登录域 仍能过，重开此卡断言与实跑证据。

- 等 P15-S09、P15-T10。隐式等 P15-G05。解锁 P15-S28、P15-S40、P15-S45、P15-X09。
- [上游](../../tasks/p15-2a-gateway.json#L131) `take` ← P15-T10、`link` ← P15-S09、`Auth` ← P15-S01、`open_page` ← P15-G05、`replace_file` ← P15-G02、`ArtifactCmd` ← P15-L13。直接使用者 P15-C43、P15-S28、P15-S45、P15-S13、P15-S47、P15-S40。
- 写集 owns `crates/agent-gateway/src/files.rs`、`crates/agent-gateway/src/login.rs`。edits `crates/agent-gateway/src/auth.rs`、`crates/agent-runner/src/ops/link.rs`、`crates/agent-cli/src/cmd/gateway.rs`、`crates/agent-gateway/src/mode.rs`。tests `crates/agent-gateway/tests/gateway/http_files.rs`、`crates/agent-gateway/tests/gateway/http_login.rs`、`crates/agent-cli/tests/gateway/cmd_ui.rs`。[change](../../tasks/p15-2a-gateway.json#L138) 4 项，[write](../../tasks/p15-2a-gateway.json#L143) 2 项。
- 整卡附项 [benign](../../tasks/p15-2a-gateway.json#L127) 6、[evidence](../../tasks/p15-2a-gateway.json#L128) 2。[挑战 4](../../tasks/_p15-challenges.json#L429)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-gateway.json#L146) 1=1,2,3,4、2=5,6、3=7,8,9、4=10,13,16、5=14,15,19,20,21、6=17,18,22,24、7=11,12,23、8=25,26。[点名](../../tasks/p15-2a-gateway.json#L19) 1 `uploaded_file_is_saved_by_attach`、2 `upload_too_large_says_way`、3 `upload_name_cannot_leave_folder`、4 `half_upload_not_listed`、5 `download_code_is_single_use_and_short`、6 `text_and_images_preview_as_themselves`、7 `html_artifact_cannot_read_console_storage`、8 `html_artifact_interactive_works`、9 `network_allowed_for_that_artifact_only`、10 `login_link_works_once`、11 `ui_opens_browser_with_code_in_fragment`、12 `foreground_gateway_prints_login_link`、13 `browser_token_is_stored_hashed`、14 `revoked_browser_is_cut_at_once`、15 `revoking_one_keeps_others`、16 `login_file_survives_cut`、17 `taken_port_voids_browser_logins`、18 `rescue_port_voids_browser_logins_too`、19 `unused_login_ends_after_30_days`、20 `browser_in_use_stays_signed_in`、21 `new_token_keeps_browsers`、22 `listen_without_public_url_refused`、23 `listen_and_link_only_with_public_url`、24 `plain_http_lan_url_starts_with_warning`、25 `page_before_the_console_says_so`、26 `new_token_from_the_command_line`。
- linux、macos、windows。红 `cargo nextest run -p agent-gateway --features testkit --test gateway http_files:: http_login:: && cargo nextest run -p agent-cli --test gateway cmd_ui::`。绿 同命令。

### P15-S24

**备份** · 批 2A · 无 kind · L · 39 轮 · 删控复 · [原件 L156](../../tasks/p15-2a-gateway.json#L156) · 原批 2A

- 设计 [模块 18.6](10-modules.md#L1662)，[读](../../tasks/p15-2a-gateway.json#L168) `gateway-11-1`、`runner-2-1`、`00-10`、`runner-2-3`。11.1（含 S-125、S-175），S-99 里自己到点做的那一行（parts.rs 的 chores），体检 storage 里“3 天没备份成功”和“在同一块盘上”那两句。
- 卡约 备份按开始瞬间冻结库与日志，崩溃不留可见半包，默认排除密钥值。拒绝 逐文件取最新版本混入快照后产生的任务。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 28 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) OPS-08。片 care-2A。功能点名 20.2，例名反查 20.2，场景 PT19。

**保留理由**　清单漏写了文件，验的时候只对清单，照样说验过。用 `crash_mid_backup_leaves_no_backup` 锁住“重启后 backup list，再做一次备份”的实际结果。与 `writes_continue_while_backup_copies` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 逐文件取最新版本混入快照后产生的任务 仍能过，重开此卡断言与实跑证据。

- 等 P15-R02、P15-S07。隐式等 P15-G05、P15-X41。解锁 P15-D32、P15-N09、P15-R25、P15-S41、P15-X09、P15-X21、P15-X30。
- [上游](../../tasks/p15-2a-gateway.json#L289) `backup_to` ← P15-R02、`chores` ← P15-R46、`Item` ← P15-S07、`Dirs` ← P15-B14、`没变的文件和上一份备份共用一份，三个系统都有`、`sha2`。直接使用者 P15-S41、P15-R25、P15-D32。
- 写集 owns `crates/agent-runner/src/ops/backup.rs`、`crates/agent-cli/src/cmd/backup.rs`、`crates/agent-runner/src/ops/os_same_disk.rs`。edits `crates/agent-cli/src/cmd/config.rs`、`crates/agent-runner/src/parts.rs`、`crates/agent-runner/src/ops/mod.rs`。tests `crates/agent-runner/tests/gateway/ops_backup.rs`、`crates/agent-cli/tests/gateway/cmd_backup.rs`。[change](../../tasks/p15-2a-gateway.json#L296) 3 项，[write](../../tasks/p15-2a-gateway.json#L300) 3 项。
- 整卡附项 [benign](../../tasks/p15-2a-gateway.json#L285) 3、[evidence](../../tasks/p15-2a-gateway.json#L286) 1。[挑战 3](../../tasks/_p15-challenges.json#L443)。外环[主责 / by](goal-outer.md) 0 / 16。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-gateway.json#L304) 1=19、2=1,2,7,20,21,28、3=3,4,5,6、4=9,10,22,23、5=8,24,25、6=11,12,26、7=17、8=14,15,16,18、9=27,13。[点名](../../tasks/p15-2a-gateway.json#L169) 1 `backup_is_the_moment_it_started`、2 `writes_continue_while_backup_copies`、3 `log_is_cut_at_the_last_newline`、4 `log_growing_during_the_copy_is_still_cut`、5 `log_rewritten_or_deleted_during_copy`、6 `backup_under_load_has_every_intent`、7 `manifest_is_last_and_complete`、8 `crash_mid_backup_leaves_no_backup`、9 `second_backup_costs_little_space`、10 `every_seventh_is_a_real_copy`、11 `daily_and_keep_seven`、12 `nobody_asks_and_the_backup_is_there`、13 `daily_backup_is_verified_the_same_day`、14 `three_days_without_success_is_reported`、15 `same_disk_backup_is_mentioned`、16 `folder_on_the_same_disk_is_said_once_when_you_set_it`、17 `backup_goes_where_you_said_and_comes_back`、18 `unplugged_disk_is_a_failed_backup`、19 `every_data_file_is_classified`、20 `pack_data_is_in_the_backup`、21 `absent_files_are_backed_up_as_empty`、22 `secret_values_only_when_asked`、23 `browser_logins_stay_out_of_the_backup`、24 `flipped_byte_detected`、25 `deep_verify_opens_it_for_real`、26 `deep_verify_runs_weekly`、27 `list_and_delete_one`、28 `backups_do_not_overlap`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test gateway ops_backup:: && cargo nextest run -p agent-cli --test gateway cmd_backup::`。绿 同命令。

### P15-S41

**恢复，库、配置、授权，断电接着做** · 批 2A · 无 kind · L · 52 轮 · 删控复 · [原件 L315](../../tasks/p15-2a-gateway.json#L315) · 原批 2A

- 设计 [模块 18.6](10-modules.md#L1662)，[读](../../tasks/p15-2a-gateway.json#L327) `gateway-11-2`、`gateway-11-1`、`ledger-10`、`base-13-2`。11.2 里第 2A 批的那一半，S-101、S-102、S-103 的 ①③⑤、S-104、S-105、S-126、S-127，S-128 的 stops.json 和 off.toml，断电那张表。restore、--before-upgrade。main.rs 一进来先接着做完（B-204）。救援那句话里写出最近一份备份。自己开库的命令碰到坏库，那句话加上 openagent restore（R-11）。
- 卡约 从救援模式恢复库、配置与授权，断电后接续，恢复期间拒绝并发会话。拒绝 只在拿锁前看恢复标志，排队写入覆盖还原数据。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 2，例 [main.rs](../../../crates/agent-cli/src/main.rs)。测试 30 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) OPS-08。片 care-2A。功能点名 —，例名反查 20.2，场景 —。

**只补验收**　原约　恢复期间拒并发会话，恢复断电能续。建议补入 cases 和对应施工组。核恢复后临时依赖过期与仍有效两种情况，先重核再开放执行。另审 S-102、S-128、S-157 冲突。不可比或重做停用失败先保持受影响范围停，无法定界才全停。清单仍列原因，保留同家可读的正常例外。理由与反例　旧库可打开不能推出原工作目录和凭据仍有效。
**验收差异**　`review_s41_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。恢复半途再断一次，默认全停，零启动零发送。显式 resume --all 或满足条件的 --resume 后有效依赖按原编号续，过期项暂停，无外发，无重复执行。取证 `crates/agent-runner/tests/gateway/crash_restore.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-L02、P15-L07、P15-L16、P15-P04、P15-S04、P15-S09、P15-S24。隐式等 P15-G05。解锁 P15-B31、P15-S25、P15-W24、P15-X09。
- [上游](../../tasks/p15-2a-gateway.json#L457) `verify` ← P15-S24、`void_open` ← P15-L07、`restore` ← P15-P04、`read_stops` ← P15-L02、`lock` ← P15-R05、`rename_replace`。直接使用者 P15-W24、P15-B31、P15-S21、P15-S25、P15-S29、P15-N10。
- 写集 owns `crates/agent-runner/src/ops/restore.rs`。edits `crates/agent-cli/src/cmd/backup.rs`、`crates/agent-cli/src/main.rs`、`crates/agent-cli/src/open.rs`、`crates/agent-gateway/src/mode.rs`、`crates/agent-runner/src/db/open.rs`。tests `crates/agent-runner/tests/gateway/crash_restore.rs`、`crates/agent-cli/tests/gateway/cmd_restore.rs`、`crates/agent-cli/tests/gateway/restore_first.rs`。fixtures `tests/data/compat`。[change](../../tasks/p15-2a-gateway.json#L464) 5 项，[write](../../tasks/p15-2a-gateway.json#L470) 1 项。
- 整卡附项 [benign](../../tasks/p15-2a-gateway.json#L452) 3、[evidence](../../tasks/p15-2a-gateway.json#L453) 1。[挑战 5](../../tasks/_p15-challenges.json#L460)。外环[主责 / by](goal-outer.md) 0 / 4。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-gateway.json#L472) 1=4、2=18,19,22,25,16,17、3=5、4=6,8,9,10,7、5=11,12,15,20、6=13,14,21,24,3、7=26,23、8=27,28,29,30、9=1,2。[点名](../../tasks/p15-2a-gateway.json#L328) 1 `rescue_names_the_backup_and_it_comes_back`、2 `own_db_command_names_the_restore_command`、3 `restore_goes_back_and_keeps_the_old`、4 `restore_refuses_while_in_use`、5 `kept_files_stay_in_place`、6 `starts_stopped_after_restore`、7 `older_db_put_back_by_hand_stays_stopped` ✓、8 `restore_resume_flag_starts_at_once`、9 `cleared_stop_stays_cleared`、10 `unreadable_old_db_is_said`、11 `email_sent_after_backup_is_not_resent`、12 `restored_human_step_asks_again`、13 `restore_same_machine_keeps_grants`、14 `revoked_grant_stays_off`、15 `only_boot_since_backup_keeps_asks`、16 `newer_backup_refused_older_migrated`、17 `hostile_backup_stays_inside`、18 `cut_while_copying_leaves_data_alone`、19 `cut_between_moves_is_finished_later`、20 `cut_during_migration_or_transaction_redone`、21 `cut_after_transaction_skips_it`、22 `leftover_tmp_is_trash`、23 `restore_killed_at_every_step`、24 `restore_then_resume_sends_nothing_twice`、25 `stuck_item_is_named_then_finished`、26 `files_only_moves_without_opening`、27 `restore_is_finished_before_the_command`、28 `restore_in_progress_refuses_commands`、29 `restore_seen_after_session_lock`、30 `chat_during_restore_waits`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test gateway crash_restore:: && cargo nextest run -p agent-cli --test gateway cmd_restore:: restore_first::`。绿 同命令。

### P15-S11

**外部通知的入口** · 批 3 · 无 kind · M · 66 轮 · 扩控复 · [原件 L6](../../tasks/p15-3-gateway.json#L6) · 原批 3

- 设计 [模块 18.1](10-modules.md#L1570)，[读](../../tasks/p15-3-gateway.json#L18) `gateway-2-1`、`auto-4-2`、`gateway-2-3`、`gateway-6-1`。GET POST /hook/&lt;名字&gt;，先问渠道，再把整份 HookReq 交给触发。边收边数（S-137）。体检的 schedule，漏了几次、为什么、回调收满了。
- 卡约 HTTP 原始签名字节交给触发器，提交前断线可重送，超限请求在读取时中止。拒绝 先重编码正文破坏签名再交验签。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 14 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) API-02。片 timer-3-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `hook_cut_before_commit_is_accepted_on_resend` 锁住“发一次（得 503 could not save it; send it again 或连接断开）。重启后原样再发”的实际结果。与 `plain_hooks_still_go_to_the_trigger` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 先重编码正文破坏签名再交验签 仍能过，重开此卡断言与实跑证据。

- 等 P15-S01、P15-W09。隐式等 P15-G07、P15-X37。解锁 P15-D13、P15-X17、P15-X29。
- [上游](../../tasks/p15-3-gateway.json#L81) `accept` ← P15-W09、`full` ← P15-W09、`Site` ← P15-S01、`tokio`、`health` ← P15-R46。直接使用者 P15-X14、P15-X29。
- 写集 owns `crates/agent-gateway/src/hook.rs`、`crates/agent-runner/src/ops/schedule.rs`。edits `crates/agent-runner/tests/gateway/ops_doctor.rs`、`crates/agent-runner/src/parts.rs`。tests `crates/agent-gateway/tests/gateway/http_hook.rs`。[change](../../tasks/p15-3-gateway.json#L87) 2 项，[write](../../tasks/p15-3-gateway.json#L90) 2 项。
- 整卡附项 [benign](../../tasks/p15-3-gateway.json#L78) 4。[挑战 3](../../tasks/_p15-challenges.json#L430)。外环[主责 / by](goal-outer.md) 0 / 15。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-gateway.json#L93) 1=1,2,5,6,7,10,11、2=3,8、3=4,9、4=12、5=13,14。[点名](../../tasks/p15-3-gateway.json#L19) 1 `signed_bytes_reach_accept_untouched`、2 `accept_status_is_passed_through`、3 `huge_hook_body_is_cut_while_reading`、4 `slow_hook_is_cut_and_queue_gives_up_politely`、5 `channel_answers_its_own_callback`、6 `plain_hooks_still_go_to_the_trigger`、7 `callback_key_reaches_the_trigger`、8 `big_hook_body_within_rule_limit`、9 `burst_of_hooks_waits_its_turn`、10 `hooks_are_not_rate_limited_as_wrong_tokens`、11 `hook_still_checks_host`、12 `hook_cut_before_commit_is_accepted_on_resend`、13 `doctor_names_the_task_whose_callbacks_are_full`、14 `schedule_names_what_was_missed`。
- —。红 `cargo nextest run -p agent-gateway --features testkit --test gateway http_hook:: && cargo nextest run -p agent-runner --features testkit --test gateway ops_doctor::`。绿 同命令。

### P15-S28

**openagent rpc 和服务器** · 批 3 · 无 kind · M · 62 轮 · 扩控复 · [原件 L101](../../tasks/p15-3-gateway.json#L101) · 原批 3

- 设计 [模块 18.1](10-modules.md#L1570)，[读](../../tasks/p15-3-gateway.json#L113) `gateway-13`、`00-8-1`、`00-7`、`runner-3-4`、`gateway-1-2`。第 13 节。S-28 的 openagent ui --at。全局选项 --at。
- 卡约 SSH 断开后任务继续，重连从游标续看，普通会话不得代答所有者问题。拒绝 将本机传入环境直接转给远端服务。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 3，例 [args.rs](../../../crates/agent-cli/src/args.rs)。测试 16 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ENV-11。片 others-3。功能点名 —，例名反查 —，场景 —。

**保留理由**　有的命令经 rpc 走样，少了字段、错误码换了。用 `link_drops_midtask_then_resume_no_gap` 锁住“起新的 rpc，watch {after: 7}”的实际结果。与 `input_closed_exits_0_server_keeps` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 将本机传入环境直接转给远端服务 仍能过，重开此卡断言与实跑证据。

- 等 P15-R23、P15-S10。隐式等 P15-G07。解锁 P15-C13、P15-X17。
- [上游](../../tasks/p15-3-gateway.json#L186) `stdio` ← P15-R23、`connect` ← P15-S03、`open_page` ← P15-S10、`run_with` ← P15-B17、`登录、加密、断线都交给它。配置里写了 cmd 的换成你写的那条`、`base64`。直接使用者 P15-C13、P15-C46。
- 写集 owns `crates/agent-cli/src/cmd/rpc.rs`、`docs/protocol/server.md`。edits `crates/agent-client/src/remote.rs`、`crates/agent-cli/src/cmd/gateway.rs`、`crates/agent-cli/src/args.rs`、`crates/agent-cli/src/run.rs`、`crates/agent-cli/src/main.rs`。tests `crates/agent-cli/tests/gateway/rpc.rs`。[change](../../tasks/p15-3-gateway.json#L193) 5 项，[write](../../tasks/p15-3-gateway.json#L199) 2 项。
- 整卡附项 [benign](../../tasks/p15-3-gateway.json#L182) 2、[evidence](../../tasks/p15-3-gateway.json#L183) 1。[挑战 4](../../tasks/_p15-challenges.json#L447)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-gateway.json#L202) 1=1,2,9、2=5,6,7,8、3=3,13,12、4=4、5=10,11、6=16、7=15、8=14。[点名](../../tasks/p15-3-gateway.json#L114) 1 `hello_is_the_first_line`、2 `one_envelope_per_line_both_ways`、3 `tilde_root_is_this_machines_home`、4 `file_round_trip`、5 `watch_streams_events`、6 `input_closed_exits_0_server_keeps`、7 `closing_ssh_keeps_task_running`、8 `link_drops_midtask_then_resume_no_gap`、9 `rpc_starts_the_server_when_absent`、10 `banner_lines_skipped`、11 `old_server_says_incompatible`、12 `owner_over_ssh_may_answer_session_may_not`、13 `give_env_not_forwarded`、14 `server_doc_has_the_working_steps`、15 `ssh_ui_tunnels_to_the_other_machine`、16 `at_flag_talks_to_the_other_machine`。
- linux、macos、windows。红 `cargo nextest run -p agent-cli --test gateway rpc::`。绿 同命令。

### P15-S45

**设备连进来的路** · 批 3 · 无 kind · M · 62 轮 · 扩控复 · [原件 L212](../../tasks/p15-3-gateway.json#L212) · 原批 3

- 设计 [模块 18.1](10-modules.md#L1570)，[读](../../tasks/p15-3-gateway.json#L224) `gateway-13-1`、`gateway-2-3`、`gateway-2-2`、`connect-11-4`、`connect-11-1`。S-187 到 S-189。S-22、S-23 里设备的令牌，含断电。
- 卡约 设备令牌只开对应通道，新连接接管后旧线失效，移除立即断开。拒绝 以有效设备令牌访问另一设备文件。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 19 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CON-08、API-02。片 others-3。功能点名 16.5，例名反查 —，场景 —。

**保留理由**　只在卡上点名的几条路上挡，多出来的路没人挡。用 `join_twice_with_the_same_token_is_fine` 锁住“重开，同一个码、同一把令牌再 join。最后一份换一把令牌来”的实际结果。与 `quiet_line_lives_behind_a_60_second_proxy` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 以有效设备令牌访问另一设备文件 仍能过，重开此卡断言与实跑证据。

- 等 P15-C42、P15-S10。隐式等 P15-G07。解锁 P15-C47、P15-X17。
- [上游](../../tasks/p15-3-gateway.json#L309) `Lines` ← P15-C42、`edit_logins` ← P15-S10、`check` ← P15-G07、`push` ← P15-S02、`Bus` ← P15-R01。直接使用者 P15-C47。
- 写集 owns `crates/agent-gateway/src/node.rs`。edits `crates/agent-gateway/src/auth.rs`、`crates/agent-gateway/src/http.rs`。tests `crates/agent-gateway/tests/gateway/http_node.rs`。[change](../../tasks/p15-3-gateway.json#L315) 2 项，[write](../../tasks/p15-3-gateway.json#L318) 1 项。
- 整卡附项 [benign](../../tasks/p15-3-gateway.json#L305) 4、[evidence](../../tasks/p15-3-gateway.json#L306) 1。[挑战 3](../../tasks/_p15-challenges.json#L464)。外环[主责 / by](goal-outer.md) 0 / 6。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-gateway.json#L320) 1=1,12,9、2=2,19、3=3,4,10、4=11,13,16、5=14,8、6=6,7,17,18、7=5,15。[点名](../../tasks/p15-3-gateway.json#L225) 1 `line_beats_and_says_hello`、2 `your_yes_arrives_on_the_open_line`、3 `say_goes_to_the_right_device`、4 `file_blocks_go_both_ways`、5 `leaving_is_the_same_as_being_removed`、6 `gone_is_said_only_when_sure`、7 `device_token_opens_only_its_own_doors`、8 `wrong_codes_are_slowed_down`、9 `newer_device_is_told_what_to_do`、10 `limits_answer_with_their_own_code`、11 `silent_device_is_dropped`、12 `second_line_takes_over`、13 `flooded_line_is_cut`、14 `join_twice_with_the_same_token_is_fine`、15 `restart_needs_no_new_pairing`、16 `quiet_line_lives_behind_a_60_second_proxy`、17 `device_unused_for_two_months_still_connects`、18 `other_tokens_work_as_before`、19 `connected_device_keeps_the_gateway_up`。
- linux。红 `cargo nextest run -p agent-gateway --features testkit --test gateway http_node::`。绿 同命令。

### P15-S12

**控制台骨架** · 批 4 · 无 kind · L · 76 轮 · 选删控 · [原件 L6](../../tasks/p15-4-gateway.json#L6) · 原批 4

- 设计 [模块 18.2](10-modules.md#L1596)，[读](../../tasks/p15-4-gateway.json#L18) `gateway-3-1`、`gateway-2-1`、`gateway-2-3`、`box-13`。3.1，嵌进 vendor/ 里的文件（由第 4 批骨架照试验 T13 放好）和 /v1/image。S-32 到 S-35 没有页面看不出来，用例在 P15-S14。
- 卡约 内嵌控制台资源逐字节核验，图片代理先验令牌再限制来源与大小。拒绝 未授权时先访问目标再回拒绝。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 12 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) UI-01。片 web-4。功能点名 —，例名反查 —，场景 —。

**保留理由**　查危险写法的那段正则只认卡上的写法，换行、拼字就漏。用 `ui_has_no_dangerous_calls` 锁住“扫源码”的实际结果。与 `image_proxy_fetches_an_image` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 未授权时先访问目标再回拒绝 仍能过，重开此卡断言与实跑证据。

- 等 P15-S13。隐式等 P15-G08。解锁 P15-S14、P15-S15、P15-S17、P15-S19、P15-S21、P15-S36、P15-X21。
- [上游](../../tasks/p15-4-gateway.json#L74) `connect` ← P15-S13、`SHA256SUMS` ← P15-G08、`Site` ← P15-S01、`client` ← P15-E12、`网页文件编进程序，运行时不用找目录`。直接使用者 P15-S14。
- 写集 owns `crates/agent-gateway/src/ui_files.rs`、`crates/agent-gateway/ui/index.html`、`crates/agent-gateway/ui/app.js`、`crates/agent-gateway/ui/style.css`。edits `crates/agent-gateway/src/files.rs`、`crates/agent-cli/tests/gateway/cmd_ui.rs`。tests `crates/agent-gateway/tests/gateway/ui_files.rs`。[change](../../tasks/p15-4-gateway.json#L80) 2 项，[write](../../tasks/p15-4-gateway.json#L83) 4 项。
- 整卡附项 [benign](../../tasks/p15-4-gateway.json#L70) 1、[evidence](../../tasks/p15-4-gateway.json#L71) 1。[挑战 2](../../tasks/_p15-challenges.json#L431)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-gateway.json#L88) 1=1,5,2、2=6,7,3、3=4,8、4=9,10,11,12。[点名](../../tasks/p15-4-gateway.json#L19) 1 `every_ui_file_is_embedded`、2 `vendor_files_match_recorded_hashes` ✓、3 `ui_has_no_dangerous_calls`、4 `ui_never_names_an_outside_origin`、5 `etag_is_the_version`、6 `root_serves_the_console_without_token`、7 `ui_command_prints_only_the_address`、8 `every_js_command_has_a_sample`、9 `image_proxy_fetches_an_image`、10 `image_proxy_refuses_non_images_and_too_big`、11 `image_proxy_will_not_reach_inside`、12 `image_proxy_needs_the_token`。
- —。红 `cargo nextest run -p agent-gateway --features testkit --test gateway ui_files:: && cargo nextest run -p agent-cli --test gateway cmd_ui::`。绿 同命令。

### P15-S13

**JS 客户端和共用的块** · 批 4 · 无 kind · L · 75 轮 · 扩控复 · [原件 L95](../../tasks/p15-4-gateway.json#L95) · 原批 4

- 设计 [模块 18.1](10-modules.md#L1570)，[读](../../tasks/p15-4-gateway.json#L107) `gateway-3-1`、`gateway-3-2`、`gateway-3-3`、`gateway-2-2`、`gateway-14`。S-116、S-134、3.2。
- 卡约 断连重试沿用请求编号，富文本按元素展示，危险链接不可点，批准目标始终可见。拒绝 按原始 HTML 渲染模型回复。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 22 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) API-04、UI-07。片 gate-4。功能点名 —，例名反查 —，场景 —。

**保留理由**　只挡住卡上那几种写法，换个写法脚本就跑起来。用 `client_resends_with_same_id` 锁住“call 一条暂停命令”的实际结果。与 `normal_content_not_masked` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 按原始 HTML 渲染模型回复 仍能过，重开此卡断言与实跑证据。

- 等 —。隐式等 P15-G08。解锁 P15-C39、P15-S12、P15-S14、P15-S15、P15-S17、P15-S19、P15-S21、P15-S30、P15-S36、P15-X21。
- [上游](../../tasks/p15-4-gateway.json#L203) `marked.mjs` ← P15-G08、`events` ← P15-S02、`upload` ← P15-S10、`clock` ← P15-X01、`preact.mjs` ← P15-G08、`三种浏览器一个写法。页面自己的钟用 page.clock 拨`。直接使用者 P15-S12、P15-S14、P15-S15、P15-S16、P15-S17、P15-S18、P15-S19、P15-S20、P15-S42、P15-S47、P15-S30。
- 写集 owns `clients/js/openagent.js`、`crates/agent-gateway/ui/parts.js`、`crates/agent-gateway/ui/text.js`。tests `crates/agent-gateway/tests/ui/conftest.py`、`crates/agent-gateway/tests/ui/test_parts.py`。[change](../../tasks/p15-4-gateway.json#L210) 0 项，[write](../../tasks/p15-4-gateway.json#L211) 3 项。
- 整卡附项 [benign](../../tasks/p15-4-gateway.json#L199) 2、[evidence](../../tasks/p15-4-gateway.json#L200) 1。[挑战 4](../../tasks/_p15-challenges.json#L432)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-gateway.json#L215) 1=1、2=2,3、3=4、4=5,6,7,8,9、5=10,11,12,13、6=14,15,22、7=16,17,18、8=20,21,19。[点名](../../tasks/p15-4-gateway.json#L108) 1 `client_calls_and_watches`、2 `client_resumes_after_silence`、3 `client_resends_with_same_id`、4 `client_uploads_and_links`、5 `markdown_becomes_elements_not_html`、6 `half_open_code_fence_renders`、7 `table_with_pipe_in_code`、8 `raw_html_shown_as_text`、9 `javascript_link_not_clickable`、10 `private_text_masked_until_clicked`、11 `normal_content_not_masked`、12 `always_show_survives_reload`、13 `mask_setting_off_shows_everything`、14 `approval_target_always_visible`、15 `keyboard_only_approve`、16 `plain_words_first_details_folded`、17 `every_error_has_a_button`、18 `every_blocked_way_is_a_button`、19 `form_draws_one_box_per_field`、20 `only_deletes_ask_are_you_sure`、21 `undo_sends_the_reverse`、22 `fixed_words_come_from_one_table`。
- —。红 `python3 -m pytest -q crates/agent-gateway/tests/ui/test_parts.py`。绿 同命令。

### P15-S14

**总览、活动、审批** · 批 4 · 无 kind · L · 77 轮 · 选删控 · [原件 L225](../../tasks/p15-4-gateway.json#L225) · 原批 4

- 设计 [模块 18.2](10-modules.md#L1596)，[读](../../tasks/p15-4-gateway.json#L237) `gateway-4-1`、`gateway-4-2`、`gateway-4-6`、`gateway-3-1`、`gateway-2-2`。4.1、4.2、4.6。
- 卡约 审批双击和中途刷新只应用一次，失联保留内容，授权目标在手机上可核对。拒绝 刷新后换请求编号重复执行批准。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 29 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) UI-01、UI-05。片 web-4。功能点名 12.4，例名反查 12.4，场景 —。

**保留理由**　页面自己数、自己加，数和服务端对不上。用 `reload_mid_action_applies_once` 锁住“刷新页面。如果卡还在再点一次”的实际结果。与 `what_you_approve_is_never_behind_a_click` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 刷新后换请求编号重复执行批准 仍能过，重开此卡断言与实跑证据。

- 等 P15-S12、P15-S13。隐式等 P15-G08。解锁 P15-S15、P15-S16、P15-S22、P15-X21。
- [上游](../../tasks/p15-4-gateway.json#L361) `connect` ← P15-S13、`Undo` ← P15-S13、`localStorage` ← P15-S12、`form` ← P15-L07、`clear` ← P15-L12、`why` ← P15-S39。直接使用者 P15-S15、P15-S16。
- 写集 owns `crates/agent-gateway/ui/pages/home.js`、`crates/agent-gateway/ui/pages/approvals.js`。edits `crates/agent-gateway/ui/app.js`、`crates/agent-gateway/ui/style.css`、`crates/agent-gateway/ui/parts.js`。tests `crates/agent-gateway/tests/ui/test_home.py`。[change](../../tasks/p15-4-gateway.json#L368) 3 项，[write](../../tasks/p15-4-gateway.json#L372) 2 项。
- 整卡附项 [benign](../../tasks/p15-4-gateway.json#L357) 2、[evidence](../../tasks/p15-4-gateway.json#L358) 2。[挑战 4](../../tasks/_p15-challenges.json#L433)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-gateway.json#L375) 1=1,2,3、2=4,6、3=15,16,14、4=8,9,13、5=17,7、6=24,25,5,23、7=10,11,12,26、8=22,20,21,27,28,29、9=18,19。[点名](../../tasks/p15-4-gateway.json#L238) 1 `home_shows_five_numbers_and_three_tables`、2 `home_empty`、3 `home_error`、4 `home_phone_width`、5 `typed_answer_gets_one_box_per_field`、6 `nav_moves_below_720px`、7 `stop_everything_is_one_click`、8 `one_stream_per_page`、9 `only_the_changed_item_is_refetched`、10 `double_click_sends_one_id`、11 `reload_mid_action_applies_once`、12 `conflict_shows_server_sentence`、13 `lost_connection_keeps_content`、14 `not_signed_in_page`、15 `login_code_is_wiped_from_address`、16 `address_from_url_is_ignored`、17 `upgrade_reloads_once_and_keeps_typing`、18 `activity_lists_who_did_what`、19 `activity_empty`、20 `grants_listed_and_revoked`、21 `unknown_action_can_be_resolved`、22 `answered_tab_keeps_used_void_and_expired`、23 `service_question_shows_its_words_and_full_address`、24 `approval_card_shows_all_facts`、25 `what_you_approve_is_never_behind_a_click`、26 `approve_all_in_batch_once`、27 `approvals_empty`、28 `approvals_error`、29 `approvals_phone_width`。
- —。红 `python3 -m pytest -q crates/agent-gateway/tests/ui/test_home.py`。绿 同命令。

### P15-S15

**聊天和项目** · 批 4 · 无 kind · L · 84 轮 · 选删控 · [原件 L386](../../tasks/p15-4-gateway.json#L386) · 原批 4

- 设计 [模块 18.2](10-modules.md#L1596)，[读](../../tasks/p15-4-gateway.json#L398) `gateway-4-3`、`gateway-2-2`、`gateway-3-2`、`route-1-1`、`gateway-4-6`。4.3。session title（runner.md R-161）。网页上点头开的包当场能用（base.md B-232，重开那一半是 P15-C36 写的）。
- 卡约 跨终端占用时网页只读，重连不拼错半条消息，重问先停旧轮。拒绝 关闭网页标签即取消仍在工作的后台任务。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 25 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) UI-02。片 web-4。功能点名 —，例名反查 —，场景 —。

**保留理由**　断在别的地方就漏一句、重一句。用 `reconnect_drops_half_message` 锁住“断网再恢复，让回话写完”的实际结果。与 `external_image_shown_by_click` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 关闭网页标签即取消仍在工作的后台任务 仍能过，重开此卡断言与实跑证据。

- 等 P15-C36、P15-N12、P15-N18、P15-S12、P15-S13、P15-S14。隐式等 P15-G08、P15-X50。解锁 P15-S20、P15-S42、P15-S47、P15-X21。
- [上游](../../tasks/p15-4-gateway.json#L506) `fork` ← P15-R22、`aside` ← P15-R22、`lexer` ← P15-S13、`options` ← P15-S14、`noted` ← P15-N02、`learned` ← P15-N18、`chat` ← P15-C36。直接使用者 P15-S42。
- 写集 owns `crates/agent-gateway/ui/pages/chat.js`。edits `crates/agent-runner/src/task/session.rs`、`crates/agent-std/src/setup/sessions.rs`。tests `crates/agent-gateway/tests/ui/test_chat.py`。[change](../../tasks/p15-4-gateway.json#L514) 3 项，[write](../../tasks/p15-4-gateway.json#L518) 1 项。
- 整卡附项 [benign](../../tasks/p15-4-gateway.json#L502) 3、[evidence](../../tasks/p15-4-gateway.json#L503) 1。[挑战 4](../../tasks/_p15-challenges.json#L434)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-gateway.json#L520) 1=3,4,8,9,23,16、2=5,10,11,12,13,14、3=1,7,6,22,17、4=2,15、5=19,20、6=21、7=18,24、8=25。[点名](../../tasks/p15-4-gateway.json#L399) 1 `chat_empty`、2 `renamed_chat_keeps_its_title`、3 `chat_streams_and_stops`、4 `scroll_follows_only_at_bottom`、5 `compaction_shows_as_one_gray_line`、6 `noted_line_sits_above_the_box`、7 `three_ways_to_interrupt`、8 `reconnect_drops_half_message`、9 `chat_open_in_terminal_is_read_only`、10 `external_image_shown_by_click`、11 `show_all_in_this_chat_is_remembered`、12 `attached_images_render`、13 `tool_calls_are_one_line`、14 `approve_inside_chat`、15 `session_list_actions`、16 `chat_error`、17 `chat_phone_width`、18 `project_page_shows_what_is_known`、19 `branch_from_a_sentence_and_go_on`、20 `asking_again_stops_the_old_one_first`、21 `not_right_next_to_an_answer_is_saved`、22 `choices_beside_the_box_are_for_this_chat`、23 `closing_the_page_keeps_it_working`、24 `make_and_edit_a_project`、25 `pack_you_enabled_from_the_page_works_in_that_chat`。
- —。红 `python3 -m pytest -q crates/agent-gateway/tests/ui/test_chat.py`。绿 同命令。

### P15-S16

**agent 和团队** · 批 4 · 无 kind · M · 85 轮 · 选删控 · [原件 L531](../../tasks/p15-4-gateway.json#L531) · 原批 4

- 设计 [模块 18.2](10-modules.md#L1596)，[读](../../tasks/p15-4-gateway.json#L543) `gateway-4-4`、`team-11`、`gateway-3-1`、`gateway-3-2`。4.4。
- 卡约 网页修改成员冲突展示双方版本，批准编辑后的提案创建对应团队。拒绝 基于旧版本保存时覆盖另一客户端刚收紧的权限。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 12 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) UI-03。片 web-4。功能点名 12.4，例名反查 —，场景 —。

**保留理由**　委托的次数、成几次、花多少只在样例那三个任务上对。用 `stale_edit_shows_both` 锁住“点保存。看过两边的差异，点用自己的那边”的实际结果。与 `team_empty` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 基于旧版本保存时覆盖另一客户端刚收紧的权限 仍能过，重开此卡断言与实跑证据。

- 等 P15-S14、P15-S17。隐式等 P15-G08。解锁 P15-S20、P15-X21。
- [上游](../../tasks/p15-4-gateway.json#L598) `graph` ← P15-S17、`Can` ← P15-S13、`board` ← P15-A17、`replace` ← P15-A23、`diff` ← P15-S14。直接使用者 —。
- 写集 owns `crates/agent-gateway/ui/pages/team.js`。tests `crates/agent-gateway/tests/ui/test_team.py`。[change](../../tasks/p15-4-gateway.json#L604) 0 项，[write](../../tasks/p15-4-gateway.json#L605) 1 项。
- 整卡附项 [evidence](../../tasks/p15-4-gateway.json#L595) 1。[挑战 1](../../tasks/_p15-challenges.json#L435)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-gateway.json#L607) 1=1,10,6、2=2,3,11、3=4、4=5、5=7,12、6=8,9。[点名](../../tasks/p15-4-gateway.json#L544) 1 `team_empty`、2 `create_and_edit_an_agent`、3 `form_shows_what_it_may_do`、4 `stale_edit_shows_both`、5 `pause_disable_archive_rollback`、6 `each_agent_shows_how_it_did_lately`、7 `team_tree_is_drawn`、8 `delegations_of_last_7_days`、9 `proposal_can_be_edited_or_rejected`、10 `team_error`、11 `team_phone_width`、12 `make_edit_and_disable_a_team`。
- —。红 `python3 -m pytest -q crates/agent-gateway/tests/ui/test_team.py`。绿 同命令。

### P15-S17

**任务图和运行** · 批 4 · 无 kind · L · 84 轮 · 选删控 · [原件 L615](../../tasks/p15-4-gateway.json#L615) · 原批 4

- 设计 [模块 18.2](10-modules.md#L1596)，[读](../../tasks/p15-4-gateway.json#L627) `gateway-4-5`、`gateway-2-1`、`gateway-9-2`、`team-11`、`gateway-3-1`。4.5 的看板、运行、交付物。S-196。
- 卡约 看板展示聚合进度与实际步骤，可交互产物读不到控制台存储。拒绝 回放进度时允许按钮直接改变历史任务。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 22 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) UI-04。片 web-4。功能点名 12.4，例名反查 12.4，场景 —。

**保留理由**　用 `html_artifact_cannot_read_console_storage` 锁住“打开预览”的实际结果。与 `html_artifact_interactive_works` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 回放进度时允许按钮直接改变历史任务 仍能过，重开此卡断言与实跑证据。

- 等 P15-A17、P15-C18、P15-N18、P15-S12、P15-S13。隐式等 P15-G08、P15-X20。解锁 P15-S16、P15-S18、P15-S42、P15-X21。
- [上游](../../tasks/p15-4-gateway.json#L723) `board` ← P15-A17、`why` ← P15-S39、`reach` ← P15-R48、`conftest.py` ← P15-S13、`算节点放哪、边怎么拐，自己不写排版`、`not_right` ← P15-C18。直接使用者 P15-S16、P15-S18。
- 写集 owns `crates/agent-gateway/ui/graph.js`、`crates/agent-gateway/ui/pages/runs.js`。edits `crates/agent-gateway/ui/parts.js`。tests `crates/agent-gateway/tests/ui/test_runs.py`。[change](../../tasks/p15-4-gateway.json#L730) 1 项，[write](../../tasks/p15-4-gateway.json#L732) 2 项。
- 整卡附项 [benign](../../tasks/p15-4-gateway.json#L719) 1、[evidence](../../tasks/p15-4-gateway.json#L720) 1。[挑战 2](../../tasks/_p15-challenges.json#L436)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-gateway.json#L735) 1=1,2,20、2=3、3=4,5,6,21、4=7,8,10,22、5=9,11、6=12,13、7=15,16、8=14,17,18,19。[点名](../../tasks/p15-4-gateway.json#L628) 1 `runs_empty`、2 `board_has_seven_lanes_and_no_drag`、3 `board_buttons_manage_work_not_started_yet`、4 `graph_shows_steps_and_live_status`、5 `expanded_batch_is_one_node`、6 `over_300_nodes_starts_as_list`、7 `step_detail_shows_everything`、8 `step_detail_shows_where_the_time_went`、9 `failed_step_has_five_ways`、10 `buttons_follow_server_fields`、11 `pause_resume_cancel_and_note`、12 `replay_bar_is_read_only`、13 `branch_from_the_bar`、14 `artifacts_preview_compare_keep_delete`、15 `each_file_shows_how_far_it_got`、16 `send_again_and_send_elsewhere`、17 `not_right_next_to_a_result_is_saved`、18 `html_artifact_interactive_works`、19 `html_artifact_cannot_read_console_storage`、20 `runs_error`、21 `runs_phone_width`、22 `watch_a_running_agent_step`。
- —。红 `python3 -m pytest -q crates/agent-gateway/tests/ui/test_runs.py`。绿 同命令。

### P15-S18

**流程和定时** · 批 4 · 无 kind · L · 85 轮 · 选删控 · [原件 L746](../../tasks/p15-4-gateway.json#L746) · 后置至原批 4

- 设计 [模块 18.2](10-modules.md#L1596)，[读](../../tasks/p15-4-gateway.json#L758) `gateway-4-5`、`gateway-3-1`、`gateway-3-2`、`auto-10`、`auto-11-1`。4.5 其余。
- 卡约 网页先建草稿再发布，定时试跑不真触发，回调地址可见而密钥隐藏。拒绝 点击试跑实际启用定时并产生外部动作。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 15 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) UI-04。片 web-4。功能点名 —，例名反查 —，场景 —。

**后批承接**　原约　网页先存草稿再发布，触发器可试跑。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。按后端实际状态分别显示编辑中、已发布、执行规则锁定、已启用触发器和正在跑。理由与反例　界面不能把保存成功说成已固定或已自动运行。
**验收差异**　`review_s18_handoff`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。保存动态草稿不产生启用记录，禁用规则后仍可手动运行已发布版。取证 `crates/agent-gateway/tests/ui/test_flows.py`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-S17。隐式等 P15-G08。解锁 P15-S20、P15-X21。
- [上游](../../tasks/p15-4-gateway.json#L826) `flow` ← P15-W17、`graph.js` ← P15-S17、`openagent.js` ← P15-S13、`走到 499、500 毫秒看发没发 flow check`。直接使用者 —。
- 写集 owns `crates/agent-gateway/ui/pages/flows.js`。tests `crates/agent-gateway/tests/ui/test_flows.py`。[change](../../tasks/p15-4-gateway.json#L831) 0 项，[write](../../tasks/p15-4-gateway.json#L832) 1 项。
- 整卡附项 [benign](../../tasks/p15-4-gateway.json#L822) 1、[evidence](../../tasks/p15-4-gateway.json#L823) 1。[挑战 2](../../tasks/_p15-challenges.json#L437)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-gateway.json#L834) 1=1,12、2=2,13、3=3、4=4,5,6、5=7、6=8,9,10,11、7=14,15。[点名](../../tasks/p15-4-gateway.json#L759) 1 `flows_empty_offers_templates`、2 `text_edit_checks_after_500ms`、3 `three_ways_make_drafts`、4 `publish_screen_shows_the_facts`、5 `failed_sample_can_still_publish`、6 `versions_disable_enable_rollback`、7 `import_export_and_run_form`、8 `trigger_shows_next_and_past`、9 `trigger_test_enable_delete`、10 `webhook_shows_address_hides_secret`、11 `waiting_things_can_be_closed`、12 `flows_error`、13 `flows_phone_width`、14 `make_a_schedule_from_the_page`、15 `make_an_event_rule_from_the_page`。
- —。红 `python3 -m pytest -q crates/agent-gateway/tests/ui/test_flows.py`。绿 同命令。

### P15-S19

**用量和设置** · 批 4 · 无 kind · L · 84 轮 · 选删控 · [原件 L843](../../tasks/p15-4-gateway.json#L843) · 后置至原批 4

- 设计 [模块 18.2](10-modules.md#L1596)，[读](../../tasks/p15-4-gateway.json#L855) `gateway-4-7`、`gateway-2-3`、`gateway-6-1`、`gateway-3-2`、`connect-5`。4.7。
- 卡约 设置整份校验，失败不改配置，撤销客户端后核实际连接与权限。拒绝 表单有错仍提前写入其他合法字段。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 24 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) UI-06。片 web-4。功能点名 12.4，例名反查 12.4，场景 —。

**后批承接**　原约　设置校验和用户撤权在控制台可见。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。配置界面展示候选、实际实现及范围，危险操作显示依赖和保留数据。理由与反例　用户要能分辨停用和卸载，防误删。
**验收差异**　`review_s19_handoff`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。冲突配置不落盘。取消卸载保持包与数据不变。只停用时历史仍可查。取证 `crates/agent-gateway/tests/ui/test_settings.py`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-K10、P15-N06、P15-N18、P15-S12、P15-S13、P15-S22、P15-S23、P15-S26。隐式等 P15-G08。解锁 P15-S20、P15-X21。
- [上游](../../tasks/p15-4-gateway.json#L958) `step` ← P15-S22、`config` ← P15-S09、`report` ← P15-S23、`sizes` ← P15-S26、`Undo` ← P15-S13、`setup` ← P15-B42。直接使用者 —。
- 写集 owns `crates/agent-gateway/ui/pages/settings.js`。tests `crates/agent-gateway/tests/ui/test_settings.py`。[change](../../tasks/p15-4-gateway.json#L965) 0 项，[write](../../tasks/p15-4-gateway.json#L966) 1 项。
- 整卡附项 [evidence](../../tasks/p15-4-gateway.json#L955) 1。[挑战 2](../../tasks/_p15-challenges.json#L438)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-gateway.json#L968) 1=1,17,18、2=2,24、3=3,4、4=5,6,7,8、5=9,10,20,21、6=22,23、7=14,15,16,19、8=11,12,13。[点名](../../tasks/p15-4-gateway.json#L856) 1 `settings_tabs_empty`、2 `usage_by_day_model_agent_step`、3 `add_provider_tries_it_at_once`、4 `secret_typed_on_the_page_stays_hidden`、5 `bad_setting_is_refused_whole`、6 `preset_change_can_be_undone`、7 `only_common_keys_as_form`、8 `revoke_a_browser_here`、9 `pending_pairing_approved_from_page`、10 `paste_login_url_from_elsewhere`、11 `check_updates_only_when_clicked`、12 `health_page_fixes_and_bundles`、13 `machines_show_and_open`、14 `memory_search_and_forget`、15 `memory_tab_shows_folders_and_samples`、16 `unanswered_preferences_come_first`、17 `settings_error`、18 `settings_phone_width`、19 `memory_edit_uses_and_export_on_the_page`、20 `connection_added_tried_and_removed_on_the_page`、21 `device_is_seen_and_removed_on_the_page`、22 `pack_turned_on_off_and_back_on_the_page`、23 `pack_from_a_link_on_the_page`、24 `usage_shows_slots_and_who_is_limited`。
- —。红 `python3 -m pytest -q crates/agent-gateway/tests/ui/test_settings.py`。绿 同命令。

### P15-S20

**三种浏览器走一遍** · 批 4 · tests · M · 86 轮 · 选删控 · [原件 L979](../../tasks/p15-4-gateway.json#L979) · 原批 4

- 设计 [模块 18.2](10-modules.md#L1596)，[读](../../tasks/p15-4-gateway.json#L991) `gateway-3-3`、`gateway-3-1`、`gateway-3-2`、`gateway-4-5`、`gateway-2-3`。3.3。
- 卡约 三种浏览器两种尺寸走到交付，两标签竞争批准只能产生一次外部效果。拒绝 仅桌面 Chromium 通过就算全部尺寸引擎通过。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 2，例 [manual.yml](../../../.github/workflows/manual.yml)。测试 14 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) UI-01、UI-07。片 web-4。功能点名 —，例名反查 12.3，场景 AX17、PT10。

**保留理由**　用 `walk_09_offline_30s_no_gap` 锁住“断网 30 秒（页面时钟）、恢复”的实际结果。与 `walk_runs_in_three_engines_two_sizes` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 仅桌面 Chromium 通过就算全部尺寸引擎通过 仍能过，重开此卡断言与实跑证据。

- 等 P15-S15、P15-S16、P15-S18、P15-S19、P15-S21、P15-S22。隐式等 P15-G08。解锁 P15-X21。
- [上游](../../tasks/p15-4-gateway.json#L1055) `conftest.py` ← P15-S13、`OA_BIN` ← P15-X01、`_truth` ← P1-X47、`走完那一条以后核十二条账，都要是 0`、`三种浏览器一套写法。set_offline 断网，page.clock 走页面的钟`。直接使用者 P15-X20。
- 写集 edits `crates/agent-gateway/tests/ui/conftest.py`、`.github/workflows/manual.yml`、`.github/workflows/nightly.yml`。tests `crates/agent-gateway/tests/ui/test_walk.py`。[change](../../tasks/p15-4-gateway.json#L1061) 3 项，[write](../../tasks/p15-4-gateway.json#L1063) 0 项。
- 整卡附项 [evidence](../../tasks/p15-4-gateway.json#L1051) 1。[挑战 5](../../tasks/_p15-challenges.json#L439)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-gateway.json#L1064) 1=1、2=2,3,4,5、3=6,7,8、4=9,10、5=11,12,13、6=14。[点名](../../tasks/p15-4-gateway.json#L992) 1 `walk_runs_in_three_engines_two_sizes`、2 `walk_01_link_login`、3 `walk_02_chat_stream_image_stop`、4 `walk_03_approve_then_second_tab_conflicts`、5 `walk_04_edit_then_approve`、6 `walk_05_agent_and_team`、7 `walk_06_one_sentence_flow`、8 `walk_07_schedule_try_disable`、9 `walk_08_stop_all_and_release`、10 `walk_09_offline_30s_no_gap`、11 `walk_10_bad_setting_refused`、12 `walk_11_rescue_then_back`、13 `walk_12_artifact_view_download_compare`、14 `walk_from_nothing_to_delivery`。
- —。红 `python3 -m pytest -q crates/agent-gateway/tests/ui/test_walk.py`。绿 同命令。

### P15-S21

**救援模式** · 批 4 · 无 kind · M · 78 轮 · 控复 · [原件 L1388](../../tasks/p15-4-gateway.json#L1388) · 原批 4

- 设计 [模块 18.5](10-modules.md#L1642)，[读](../../tasks/p15-4-gateway.json#L1400) `gateway-7`、`gateway-1-1`、`base-6-4`、`runner-2-1`、`runner-12-1`。第 7 节，S-71 到 S-74，进救援、出救援、救援里能做什么。
- 卡约 连续崩溃或损坏数据库仅开放救援与修复，恢复前无发送或任务启动。拒绝 救援端点只读但后台调度仍在触发。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 12 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) OPS-03。片 web-4。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `five_crashes_enter_rescue_and_stay_up` 锁住“起服务。另一份只有 4 次这样的。另一份 5 次里有一次活了正好 10 分钟”的实际结果。与 `clean_restarts_not_counted` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 救援端点只读但后台调度仍在触发 仍能过，重开此卡断言与实跑证据。

- 等 P15-S12、P15-S13。隐式等 P15-G08、P15-X19。解锁 P15-S20、P15-S40、P15-X21。
- [上游](../../tasks/p15-4-gateway.json#L1457) `boots.json` ← P15-S04、`restore` ← P15-S41、`doctor` ← P15-S07、`config` ← P15-S09、`bundle` ← P15-S08、`local` ← P15-G04。直接使用者 P15-S40。
- 写集 owns `crates/agent-gateway/src/rescue.rs`、`crates/agent-gateway/ui/pages/rescue.js`。edits `crates/agent-gateway/src/mode.rs`、`crates/agent-gateway/ui/app.js`、`crates/agent-gateway/tests/ui/test_home.py`。tests `crates/agent-gateway/tests/gateway/rescue.rs`。[change](../../tasks/p15-4-gateway.json#L1464) 3 项，[write](../../tasks/p15-4-gateway.json#L1468) 2 项。
- 整卡附项 [benign](../../tasks/p15-4-gateway.json#L1453) 2、[evidence](../../tasks/p15-4-gateway.json#L1454) 1。[挑战 3](../../tasks/_p15-challenges.json#L440)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-gateway.json#L1471) 1=1,3、2=2,8、3=4,7,5、4=6,10、5=11,9、6=12。[点名](../../tasks/p15-4-gateway.json#L1401) 1 `no_usable_config_enters_rescue`、2 `corrupt_db_still_serves_page`、3 `newer_db_enters_rescue`、4 `five_crashes_enter_rescue_and_stay_up`、5 `rescue_starts_even_when_the_port_is_taken`、6 `try_again_after_five_crashes_continues_in_place`、7 `clean_restarts_not_counted` ✓、8 `rescue_answers_look_and_fix_only`、9 `rescue_runs_and_sends_nothing`、10 `fixed_config_recovers_without_restart`、11 `restore_from_the_rescue_page_continues_in_place`、12 `rescue_page_shows_what_and_how`。
- linux、macos、windows。红 `cargo nextest run -p agent-gateway --features testkit --test gateway rescue:: && python3 -m pytest -q crates/agent-gateway/tests/ui/test_home.py`。绿 同命令。

### P15-S22

**首次引导** · 批 4 · 无 kind · L · 80 轮 · 控复 · [原件 L1867](../../tasks/p15-4-gateway.json#L1867) · 原批 4

- 设计 [模块 18.5](10-modules.md#L1642)，[读](../../tasks/p15-4-gateway.json#L1879) `gateway-8`、`gateway-5`、`route-4-4`、`gateway-6-1`、`base-8`。第 8 节（含 S-167 一次开五个包），含在容器里默认 free，和总览页上“还差哪几步”那一块。
- 卡约 中途退出引导后按真实配置继续，试错密钥不回显，不装可选包也能交付首项。拒绝 仅按引导进度文件跳过已失效配置。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [interactive.rs](../../../crates/agent-cli/src/interactive.rs)。测试 23 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) OPS-01。片 web-4。功能点名 —，例名反查 —，场景 PT01、PT18。

**保留理由**　用 `quit_midway_then_continue` 锁住“再跑 openagent setup”的实际结果。与 `existing_config_not_overwritten` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 仅按引导进度文件跳过已失效配置 仍能过，重开此卡断言与实跑证据。

- 等 P15-C17、P15-C18、P15-K10、P15-M29、P15-N12、P15-S14、P15-T12、P15-T23。隐式等 P15-G08、P15-X19、P15-X50。解锁 P15-B39、P15-D21、P15-S19、P15-S20、P15-X21。
- [上游](../../tasks/p15-4-gateway.json#L1980) `check` ← P15-M29、`enable` ← P15-B22、`ready` ← P15-B42、`install` ← P15-S06、`doctor` ← P15-S07、`yes_no`。直接使用者 P15-B39、P15-D21、P15-S19。
- 写集 owns `crates/agent-runner/src/ops/setup.rs`、`crates/agent-cli/src/cmd/setup.rs`。edits `crates/agent-gateway/ui/pages/home.js`、`crates/agent-gateway/tests/ui/test_home.py`、`crates/agent-cli/src/interactive.rs`、`crates/agent-gateway/src/mode.rs`、`docs/protocol/server.md`。tests `crates/agent-runner/tests/gateway/setup.rs`、`crates/agent-cli/tests/gateway/cmd_setup.rs`。[change](../../tasks/p15-4-gateway.json#L1987) 5 项，[write](../../tasks/p15-4-gateway.json#L1993) 2 项。
- 整卡附项 [benign](../../tasks/p15-4-gateway.json#L1976) 2、[evidence](../../tasks/p15-4-gateway.json#L1977) 1。[挑战 2](../../tasks/_p15-challenges.json#L441)。外环[主责 / by](goal-outer.md) 0 / 7。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-gateway.json#L1996) 1=3,8,9、2=4,6,7、3=2、4=13,11、5=23,21、6=5,18,16,15,1,12、7=10,17,19、8=20,14、9=22。[点名](../../tasks/p15-4-gateway.json#L1880) 1 `enter_through_all_steps`、2 `search_or_browser_can_be_left_out_alone`、3 `found_key_and_local_model_listed_first`、4 `home_directory_gets_its_own_folder`、5 `empty_folder_gets_a_job_that_needs_nothing`、6 `isolation_step_names_the_install`、7 `setup_in_container_offers_free`、8 `each_bad_key_kind_has_its_own_words`、9 `key_is_not_echoed_and_kept_private`、10 `yes_flag_asks_nothing`、11 `quit_midway_then_continue`、12 `packs_get_ready_behind_you_and_after_a_kill`、13 `done_is_read_from_reality`、14 `home_shows_the_missing_steps`、15 `existing_config_not_overwritten`、16 `no_channel_no_service_still_finishes`、17 `bare_openagent_offers_setup`、18 `probe_failure_is_named`、19 `search_model_step_never_blocks`、20 `setup_steps_can_be_sent_from_the_page`、21 `background_step_from_the_page_hands_over`、22 `server_doc_uses_setup`、23 `phone_step_ends_with_a_test_message`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test gateway setup:: && cargo nextest run -p agent-cli --test gateway cmd_setup:: && python3 -m pytest -q crates/agent-gateway/tests/ui/test_home.py`。绿 同命令。

### P15-S23

**运行报告** · 批 4 · 无 kind · M · 78 轮 · 控复 · [原件 L2008](../../tasks/p15-4-gateway.json#L2008) · 原批 4

- 设计 [模块 18.7](10-modules.md#L1680)，[读](../../tasks/p15-4-gateway.json#L2020) `gateway-9-3`、`gateway-9-2`、`route-10`。9.3。9.2 里走进子任务、送达那一段。
- 卡约 与手算核任务成功分母、重试和批准分类，送达耗时按待发表回执。拒绝 拿工作结束时间冒充实际送达时间。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 14 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) OPS-06。片 care-4。功能点名 20.1，例名反查 —，场景 —。

**保留理由**　用 `report_counts_backlog_and_recovery` 锁住“出报告”的实际结果。与 `report_with_no_runs_is_friendly` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 拿工作结束时间冒充实际送达时间 仍能过，重开此卡断言与实跑证据。

- 等 P15-A13、P15-B53、P15-P20、P15-S39。隐式等 P15-G08、P15-X46、P15-X47、P15-X52。解锁 P15-S19、P15-X21、P15-X30。
- [上游](../../tasks/p15-4-gateway.json#L2084) `records` ← P15-A13、`worn` ← P15-P20、`view` ← P15-S39、`parts` ← P15-S05、`sessions` ← P15-B53。直接使用者 P15-S19。
- 写集 owns `crates/agent-runner/src/trace/report.rs`。edits `crates/agent-runner/src/trace/view.rs`、`crates/agent-cli/src/cmd/trace.rs`、`crates/agent-runner/tests/gateway/trace_view.rs`、`crates/agent-cli/tests/gateway/cmd_trace.rs`。tests `crates/agent-runner/tests/gateway/trace_report.rs`。[change](../../tasks/p15-4-gateway.json#L2090) 4 项，[write](../../tasks/p15-4-gateway.json#L2095) 1 项。
- 整卡附项 [benign](../../tasks/p15-4-gateway.json#L2080) 2、[evidence](../../tasks/p15-4-gateway.json#L2081) 1。[挑战 3](../../tasks/_p15-challenges.json#L442)。外环[主责 / by](goal-outer.md) 0 / 6。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-gateway.json#L2097) 1=1,2,11、2=9,10、3=7,8、4=3,5、5=4、6=6,12、7=14,13。[点名](../../tasks/p15-4-gateway.json#L2021) 1 `report_matches_hand_computed`、2 `small_denominator_shows_counts`、3 `report_counts_repeats_delegations_misses`、4 `report_counts_backlog_and_recovery`、5 `report_counts_retries_context_and_first_pass`、6 `questions_are_split_five_ways`、7 `each_agent_has_its_own_line`、8 `report_and_org_list_say_the_same`、9 `report_since_and_flow_filter`、10 `each_flow_version_has_its_own_line`、11 `report_with_no_runs_is_friendly`、12 `counting_never_changes_what_is_asked`、13 `play_goes_into_a_helper_and_works_on_chats`、14 `delivering_is_read_from_the_outbox`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test gateway trace_report:: trace_view:: && cargo nextest run -p agent-cli --test gateway cmd_trace::`。绿 同命令。

### P15-S25

**恢复的另一半和换电脑** · 批 4 · 无 kind · L · 77 轮 · 删控复 · [原件 L2106](../../tasks/p15-4-gateway.json#L2106) · 原批 4

- 设计 [模块 18.6](10-modules.md#L1662)，[读](../../tasks/p15-4-gateway.json#L2118) `gateway-11-2`、`gateway-11-1`、`ledger-10`、`memory-6-3`、`base-9-2`。11.2 里第 4 批的那一半，S-128 的岗位、团队、规则、流程，S-103 的 ②④⑥⑦（缺的密钥、目录、包，跳过了什么），S-157（设备那一行，在恢复的事务里调 node::restored，交回来的几项补进 logins.json）、S-158。清掉一个包以后列出哪几份备份还有它的数据（S-95 那句，base.md B-108）。
- 卡约 恢复旧库保留后续停止和忘记记录，重启不重放外发，迁移后不连回旧主机。拒绝 从备份复活已撤销手机令牌。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 14 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) OPS-08。片 care-4。功能点名 —，例名反查 16.5，场景 —。

**只补验收**　原约　恢复较旧备份保留后续停用和遗忘。建议补入 cases 和对应施工组。同时恢复同名重装和旧版绑定。保留旧标识，检查停用与撤权优先。另审 S-102、S-128、S-157 冲突。不可比或重做停用失败先保持受影响范围停，无法定界才全停。清单仍列原因，保留同家可读的正常例外。理由与反例　恢复历史不能复活已清除代次的外部动作。
**验收差异**　`review_s25_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。旧备份 + 新撤权 + 同名重装，恢复后旧投递为零、旧授权不转移。合法新身份可重新获准。取证 `crates/agent-runner/tests/gateway/restore_rest.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-A20、P15-A23、P15-C14、P15-C16、P15-C43、P15-S41、P15-W24。隐式等 P15-G08、P15-X19、P15-X47。解锁 P15-S26、P15-S29、P15-X21、P15-X30。
- [上游](../../tasks/p15-4-gateway.json#L2183) `restore` ← P15-S41、`restored` ← P15-C14、`node` ← P15-C43、`disable` ← P15-A20、`replace` ← P15-A23、`rebase` ← P15-W24。直接使用者 P15-S26、P15-S29。
- 写集 edits `crates/agent-runner/src/ops/restore.rs`、`crates/agent-runner/src/ops/backup.rs`、`crates/agent-runner/src/ops/link.rs`、`crates/agent-cli/src/cmd/pack.rs`。tests `crates/agent-runner/tests/gateway/restore_rest.rs`、`crates/agent-cli/tests/gateway/cmd_pack_backups.rs`。[change](../../tasks/p15-4-gateway.json#L2190) 4 项，[write](../../tasks/p15-4-gateway.json#L2195) 0 项。
- 整卡附项 [benign](../../tasks/p15-4-gateway.json#L2179) 2、[evidence](../../tasks/p15-4-gateway.json#L2180) 1。[挑战 5](../../tasks/_p15-challenges.json#L444)。外环[主责 / by](goal-outer.md) 0 / 9。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-gateway.json#L2196) 1=1、2=8、3=2,3,4、4=9,13、5=11,12、6=5、7=6、8=7,14、9=10。[点名](../../tasks/p15-4-gateway.json#L2119) 1 `missing_forget_list_is_said_before_anything_moves`、2 `stops_made_after_backup_survive_restore`、3 `a_swap_made_after_the_backup_stays_made`、4 `resume_lists_how_to_lift_each`、5 `restore_does_not_replay_events_or_messages`、6 `restore_keeps_newer_forget_list`、7 `report_lists_what_is_missing`、8 `every_right_says_how_it_comes_back`、9 `revoked_phone_and_tightened_settings_stay_that_way`、10 `purging_a_pack_says_which_backups_still_have_it`、11 `restored_backup_does_not_bring_a_device_back`、12 `new_host_does_not_send_you_home`、13 `unchanged_rights_come_back_as_they_were`、14 `cut_in_the_added_steps_is_redone`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test gateway restore_rest:: && cargo nextest run -p agent-cli --test gateway cmd_pack_backups::`。绿 同命令。

### P15-S26

**清理和磁盘** · 批 4 · 无 kind · L · 79 轮 · 删控复 · [原件 L2208](../../tasks/p15-4-gateway.json#L2208) · 原批 4

- 设计 [模块 18.6](10-modules.md#L1662)，[读](../../tasks/p15-4-gateway.json#L2220) `gateway-10`、`ledger-9`、`runner-2-3`。第 10 节（含“清过历史的不能重试”那句、S-135、S-186），parts.rs 的 chores 加 os_disk::due、clean::due 两行。openagent clean 放在 cmd/backup.rs。
- 卡约 清理避开在用文件和备份，低磁盘时挡新任务仍保普通聊天，异常后继续清除。拒绝 只按修改时间误删使用中的产物。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 28 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) OPS-07。片 care-4。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `crash_between_rows_and_files` 锁住“重启后再跑一次 clean --yes。另一份停住时另起一边，在同一个任务里交内容一样的 c.txt，最多等它 1 秒（写对的在等那把锁，交不完）就放行，再等两边都做完”的实际结果。与 `dry_run_deletes_nothing` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 只按修改时间误删使用中的产物 仍能过，重开此卡断言与实跑证据。

- 等 P15-C16、P15-S25。隐式等 P15-G08。解锁 P15-S19、P15-S34、P15-X21、P15-X30。
- [上游](../../tasks/p15-4-gateway.json#L2341) `chores` ← P15-R46、`fs4`、`expire` ← P15-B53、`orphans` ← P15-L13、`tell` ← P15-C16、`holding` ← P15-S25。直接使用者 P15-S19、P15-S34。
- 写集 owns `crates/agent-runner/src/ops/clean.rs`、`crates/agent-runner/src/ops/os_disk.rs`。edits `crates/agent-cli/src/cmd/backup.rs`、`crates/agent-runner/src/task/change.rs`、`crates/agent-runner/src/ops/status.rs`、`crates/agent-runner/src/parts.rs`、`docs/guide/fix.md`。tests `crates/agent-runner/tests/gateway/ops_clean.rs`、`crates/agent-runner/tests/gateway/os_disk.rs`、`crates/agent-cli/tests/gateway/cmd_clean.rs`。[change](../../tasks/p15-4-gateway.json#L2348) 5 项，[write](../../tasks/p15-4-gateway.json#L2354) 2 项。
- 整卡附项 [benign](../../tasks/p15-4-gateway.json#L2337) 7、[evidence](../../tasks/p15-4-gateway.json#L2338) 1。[挑战 4](../../tasks/_p15-challenges.json#L445)。外环[主责 / by](goal-outer.md) 0 / 3。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-gateway.json#L2357) 1=1、2=2,3,4,5,9,10,14、3=6,7,11,26,28、4=12,13,8、5=25,22、6=27,15,16,18、7=20、8=23,19,21、9=24。组外 17。[点名](../../tasks/p15-4-gateway.json#L2221) 1 `dry_run_deletes_nothing`、2 `defaults_decide_what_goes`、3 `fix_guide_shows_how_to_clean`、4 `live_run_never_cleaned`、5 `open_project_can_still_continue`、6 `things_in_use_stay`、7 `kept_artifact_stays`、8 `cleanup_then_retry_says_why`、9 `old_one_off_sessions_are_cleaned`、10 `long_chat_drops_old_rounds`、11 `crash_between_rows_and_files`、12 `leftover_temp_files_go`、13 `old_request_rows_are_dropped_daily`、14 `clean_waits_for_backup`、15 `low_disk_notice_names_the_biggest`、16 `low_disk_stops_new_not_running`、17 `chat_works_when_low` ✓、18 `min_free_gb_zero_turns_it_off`、19 `secret_expiry_is_told_once`、20 `status_shows_where_space_goes`、21 `waiting_queue_is_told_once`、22 `session_clean_becomes_one_click`、23 `daily_clean_when_idle`、24 `the_two_rows_run_by_themselves`、25 `clean_one_run_says_which_backups`、26 `leftover_pictures_are_cleaned`、27 `os_disk_reads_real_space`、28 `drafts_are_removed_with_the_task_dir`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test gateway ops_clean:: os_disk:: && cargo nextest run -p agent-cli --test gateway cmd_clean::`。绿 同命令。

### P15-S27

**导出、删除、追踪边跑边送、LangSmith** · 批 4 · 无 kind · L · 83 轮 · 控复 · [原件 L2496](../../tasks/p15-4-gateway.json#L2496) · 原批 4

- 设计 [模块 18.7](10-modules.md#L1680)，[读](../../tasks/p15-4-gateway.json#L2508) `gateway-9-4`、`gateway-11-3`、`gateway-9-1`。9.4（含 S-153）、11.3。S-56 里 --purge 以前先断干净。
- 卡约 跨步骤追踪沿同一根标识，重发编号稳定，私密正文不得外送，清空前先登出。拒绝 项目文件指定地址就自动导出追踪。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [loader.rs](../../../crates/agent-std/src/config/loader.rs)。测试 25 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) OPS-05、OPS-06、OPS-08。片 care-4。功能点名 20.1，例名反查 —，场景 —。

**保留理由**　用 `export_half_written_leaves_no_file` 锁住“看输出位置。原样再导一次”的实际结果。与 `no_key_only_prints` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 项目文件指定地址就自动导出追踪 仍能过，重开此卡断言与实跑证据。

- 等 P15-C14、P15-N06、P15-S39。隐式等 P15-G08、P15-X47。解锁 P15-D19、P15-D28、P15-S43、P15-S46、P15-X21、P15-X30。
- [上游](../../tasks/p15-4-gateway.json#L2616) `view` ← P15-S39、`parts` ← P15-S05、`sha2`、`load_config_toml`、`logout` ← P15-C04、`段名、字段名照登记表写，不自己起名`。直接使用者 P15-D28、P15-S43、P15-D19。
- 写集 owns `crates/agent-runner/src/ops/export.rs`、`crates/agent-runner/src/trace/push.rs`、`crates/agent-cli/src/cmd/export.rs`、`evals/langsmith/push.py`。edits `crates/agent-cli/src/cmd/service.rs`、`crates/agent-runner/src/parts.rs`、`crates/agent-std/src/config/loader.rs`。tests `crates/agent-runner/tests/gateway/ops_export.rs`、`crates/agent-runner/tests/gateway/trace_push.rs`、`crates/agent-cli/tests/gateway/cmd_export.rs`、`crates/agent-cli/tests/gateway/cmd_purge.rs`、`evals/langsmith/test_push.py`。[change](../../tasks/p15-4-gateway.json#L2623) 3 项，[write](../../tasks/p15-4-gateway.json#L2627) 4 项。
- 整卡附项 [benign](../../tasks/p15-4-gateway.json#L2612) 3、[evidence](../../tasks/p15-4-gateway.json#L2613) 1。[挑战 8](../../tasks/_p15-challenges.json#L446)。外环[主责 / by](goal-outer.md) 0 / 5。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-gateway.json#L2632) 1=1,3,5、2=6,4,8,2、3=7,9、4=20、5=10,12,11,13,14、6=15,17、7=16、8=18、9=21,22,23,25。组外 19、24。[点名](../../tasks/p15-4-gateway.json#L2509) 1 `export_line_has_the_listed_fields`、2 `export_has_no_text_by_default`、3 `private_text_never_exported`、4 `export_ids_are_stable`、5 `export_half_written_leaves_no_file`、6 `otlp_lines_match_spec`、7 `otlp_names_follow_the_standard`、8 `children_share_the_root_trace`、9 `spans_carry_the_2026_names`、10 `push_converts_to_three_run_types`、11 `push_twice_same_ids`、12 `no_key_only_prints`、13 `push_asks_before_sending`、14 `otlp_push_posts_line_by_line`、15 `spans_go_out_as_steps_finish`、16 `outage_loses_nothing_and_blocks_nothing`、17 `cut_between_sending_and_moving_on`、18 `project_file_cannot_send_your_traces_away`、19 `no_address_means_no_request` ✓、20 `export_all_and_one_leave_secrets_behind`、21 `purge_signs_out_first`、22 `purge_names_what_would_not_sign_out`、23 `purge_cut_then_again`、24 `purge_with_nothing_connected_is_as_before` ✓、25 `purge_lets_the_devices_go`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test gateway ops_export:: trace_push:: && cargo nextest run -p agent-cli --test gateway cmd_export:: cmd_purge:: && python3 -I evals/langsmith/test_push.py`。绿 同命令。

### P15-S29

**升级检查和回退。整个目录换回旧的** · 批 4 · 无 kind · L · 78 轮 · 替控复 · [原件 L2702](../../tasks/p15-4-gateway.json#L2702) · 原批 4

- 设计 [模块 18.4](10-modules.md#L1626)，[读](../../tasks/p15-4-gateway.json#L2714) `gateway-12`、`gateway-11-2`、`base-11`、`gateway-11-1`。第 12 节，含 macOS 换班后再查一遍授权。openagent update（S-144）。S-152 restore --here。
- 卡约 在副本重放旧请求，升级失败按数据写入边界回退，旧登录和已执行动作不得复活。拒绝 新库写入后直接切回旧程序。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 2，例 [install.sh](../../../install/install.sh)。测试 28 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) OPS-09。片 care-4。功能点名 20.2，例名反查 —，场景 —。

**保留理由**　用 `power_loss_between_swap_and_start` 锁住“直接运行 openagent”的实际结果。与 `renamed_config_key_still_works` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 新库写入后直接切回旧程序 仍能过，重开此卡断言与实跑证据。

- 等 P15-S06、P15-S25。隐式等 P15-G08、P15-X19、P15-X47。解锁 P15-D21、P15-D40、P15-X21、P15-X30。
- [上游](../../tasks/p15-4-gateway.json#L2836) `finish_restore` ← P15-S41、`backup_to` ← P15-R01、`read_dir` ← P15-S06、`replace` ← P15-S09、`reconcile` ← P15-S25、`openagent update 和安装脚本问同一处，跟着 /latest 的跳转拿版本号`。直接使用者 P15-X19、P15-D21。
- 写集 owns `crates/agent-runner/src/ops/upgrade.rs`、`crates/agent-cli/src/cmd/update.rs`。edits `install/install.sh`、`install/install.ps1`、`crates/agent-cli/src/cmd/gateway.rs`、`crates/agent-runner/src/ops/restore.rs`、`crates/agent-cli/src/cmd/backup.rs`、`crates/agent-std/src/config/keys.rs`。tests `crates/agent-runner/tests/gateway/ops_upgrade.rs`、`crates/agent-runner/tests/gateway/restore_here.rs`、`crates/agent-cli/tests/gateway/cmd_upgrade.rs`。fixtures `tests/data/compat`。[change](../../tasks/p15-4-gateway.json#L2843) 6 项，[write](../../tasks/p15-4-gateway.json#L2850) 2 项。
- 整卡附项 [benign](../../tasks/p15-4-gateway.json#L2831) 5、[evidence](../../tasks/p15-4-gateway.json#L2832) 2。[挑战 6](../../tasks/_p15-challenges.json#L448)。外环[主责 / by](goal-outer.md) 0 / 5。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-gateway.json#L2853) 1=4,5,1、2=12,11、3=13,8、4=6,7,9,10,24、5=14,15,16,22,23、6=19,20,21、7=25,26,27,28、8=2,3,17,18。[点名](../../tasks/p15-4-gateway.json#L2715) 1 `every_old_release_opens`、2 `old_requests_are_replayed_in_a_clean_home` ✓、3 `a_changed_field_is_caught_by_replay` ✓、4 `check_data_works_on_a_copy`、5 `check_data_keeps_the_last_alive_time`、6 `failed_check_does_not_swap`、7 `broken_new_version_rolls_back`、8 `mac_access_is_checked_again_after_upgrade`、9 `keeps_new_if_db_already_written`、10 `power_loss_between_swap_and_start`、11 `old_pack_disabled_not_blocking`、12 `renamed_config_key_still_works`、13 `slow_migration_is_not_a_failure`、14 `rollback_flag_swaps_back`、15 `rollback_lets_the_old_version_read_your_settings_first`、16 `settings_both_versions_know_are_left_alone`、17 `before_upgrade_stops_only_three_files` ✓、18 `rollback_does_not_bring_back_forgotten` ✓、19 `no_update_check_on_its_own`、20 `update_runs_the_new_versions_own_installer`、21 `already_newest_says_so`、22 `rollback_after_real_work_does_not_replay_it`、23 `older_version_that_cannot_stop_them_again_is_said`、24 `auto_rollback_keeps_the_days_the_machine_was_off`、25 `restore_here_voids_and_replays_nothing`、26 `old_logins_do_not_come_back_with_the_folder`、27 `restore_here_cut_anywhere_finishes`、28 `saying_no_to_here_changes_nothing`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test gateway ops_upgrade:: restore_here:: && cargo nextest run -p agent-cli --test gateway cmd_upgrade::`。绿 同命令。

### P15-S30

**接口说明、样例、例子** · 批 4 · 无 kind · L · 82 轮 · 扩控复 · [原件 L2863](../../tasks/p15-4-gateway.json#L2863) · 原批 4

- 设计 [模块 18.1](10-modules.md#L1570)，[读](../../tasks/p15-4-gateway.json#L2875) `gateway-14`、`gateway-13`、`00-7`、`00-14`、`gateway-2-3`。第 14 节，样例从 samples.rs 生成，连四种例子。
- 卡约 所有命令样本可往返，新增字段不破坏旧客户端，四份示例都能实际派发并接事件。拒绝 字段改名时只更新说明而不跑历史请求。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 10 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) API-04。片 web-4。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `every_command_has_request_and_reply` 锁住“对照 samples/”的实际结果。与 `client_ignores_new_fields` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 字段改名时只更新说明而不跑历史请求 仍能过，重开此卡断言与实跑证据。

- 等 P15-R25、P15-S13、P15-S40。隐式等 P15-G08、P15-X50。解锁 P15-D21、P15-X21、P15-X30。
- [上游](../../tasks/p15-4-gateway.json#L2924) `samples` ← P15-R25、`watch` ← P15-S13、`app` ← P15-S40、`serde_json`、`跑另外三份例子，各只用自带的东西`。直接使用者 P15-X30、P15-D21。
- 写集 owns `docs/protocol/README.md`、`docs/protocol/examples/submit.mjs`、`docs/protocol/examples/submit.py`、`docs/protocol/examples/submit.sh`、`crates/agent-client/examples/submit.rs`、`docs/protocol/fields.txt`。edits `crates/agent-cli/tests/gateway/cmd_app.rs`。tests `crates/agent-client/tests/gateway/protocol_samples.rs`。fixtures `docs/protocol/samples/`。[change](../../tasks/p15-4-gateway.json#L2930) 1 项，[write](../../tasks/p15-4-gateway.json#L2932) 6 项。
- 整卡附项 [benign](../../tasks/p15-4-gateway.json#L2919) 1、[evidence](../../tasks/p15-4-gateway.json#L2920) 2。[挑战 2](../../tasks/_p15-challenges.json#L449)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-gateway.json#L2939) 1=1,2,3、2=7、3=6,8、4=9,10、5=4,5。[点名](../../tasks/p15-4-gateway.json#L2876) 1 `samples_regenerate_identical`、2 `every_command_has_request_and_reply`、3 `samples_roundtrip`、4 `unknown_field_named_in_error` ✓、5 `client_ignores_new_fields` ✓、6 `readme_covers_the_contract`、7 `fields_are_only_added`、8 `min_protocol_cannot_rise_too_early`、9 `four_examples_run_against_fake`、10 `js_client_has_no_dependencies`。
- —。红 `cargo nextest run -p agent-client --test gateway protocol_samples:: && cargo nextest run -p agent-cli --test gateway cmd_app::`。绿 同命令。

### P15-S31

**支持范围表，生成和显示** · 批 4 · 无 kind · S · 79 轮 · 扩控复 · [原件 L2946](../../tasks/p15-4-gateway.json#L2946) · 原批 4

- 设计 [模块 18.1](10-modules.md#L1570)，[读](../../tasks/p15-4-gateway.json#L2958) `gateway-15`、`base-2-3`、`gateway-6-1`。S-119 到 S-122，脚本、嵌进程序、体检里的显示。还没证据的全写 not tested。
- 卡约 支持表逐行从证据生成，未运行与未通过分列并和诊断一致。拒绝 缺少平台证据时默认展示通过。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 9 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) OPS-10。片 web-4。功能点名 —，例名反查 20.4，场景 —。

**保留理由**　用 `no_evidence_means_not_tested` 锁住“生成”的实际结果。与 `untested_platform_still_runs` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 缺少平台证据时默认展示通过 仍能过，重开此卡断言与实跑证据。

- 等 P15-S07。隐式等 P15-G08。解锁 P15-D16、P15-S32、P15-X21。
- [上游](../../tasks/p15-4-gateway.json#L3001) `各系统作业的结果，原样读，不另定格式`、`box_report` ← P15-E29、`doctor` ← P15-S07、`把表编进程序，没有网也看得到`。直接使用者 P15-X22、P15-S32。
- 写集 owns `docs/protocol/support/build.py`、`docs/protocol/support/SUPPORT.md`。edits `crates/agent-cli/src/cmd/doctor.rs`、`crates/agent-cli/tests/gateway/cmd_doctor.rs`。tests `docs/protocol/support/test_build.py`。[change](../../tasks/p15-4-gateway.json#L3006) 2 项，[write](../../tasks/p15-4-gateway.json#L3009) 2 项。
- 整卡附项 [job](../../tasks/p15-4-gateway.json#L3019) 1、[bad_samples](../../tasks/p15-4-gateway.json#L2947) 1、[benign](../../tasks/p15-4-gateway.json#L2998) 1。[挑战 2](../../tasks/_p15-challenges.json#L450)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-gateway.json#L3012) 1=1、2=2,3,4、3=9,6、4=5、5=7,8。[点名](../../tasks/p15-4-gateway.json#L2959) 1 `table_is_built_from_three_sources`、2 `three_states_from_evidence`、3 `no_evidence_means_not_tested`、4 `not_run_is_not_a_pass`、5 `hand_edited_table_fails_ci`、6 `isolation_line_says_dont_run_untrusted`、7 `doctor_first_line_says_which_row`、8 `untested_platform_still_runs`、9 `each_kind_of_work_has_its_own_row`。
- —。红 `cargo nextest run -p agent-cli --test gateway cmd_doctor:: && python3 -I docs/protocol/support/test_build.py`。绿 同命令。

### P15-S34

**出事自己来找你。给外面看的数** · 批 4 · 无 kind · M · 80 轮 · 删控复 · [原件 L2368](../../tasks/p15-4-gateway.json#L2368) · 原批 4

- 设计 [模块 18.6](10-modules.md#L1662)，[读](../../tasks/p15-4-gateway.json#L2380) `gateway-6-1`、`gateway-6-2`、`connect-12`、`base-7-1`。6.2（含 S-178 的 GET /v1/metrics），parts.rs 的 watches 加 ops::watch::watch 一行。S-66 的自动停和复查、体检里 mcp tools channels models 前几批空着的几格（连同 --probe）、“没有办法找到你”那句。
- 卡约 连续异常和恢复各通知一次，低磁盘及时告警，指标对照手工采样。拒绝 将空闲无新消息的渠道判为断线。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 20 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) OPS-04。片 care-4。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `a_stuck_scheduler_is_reported` 锁住“各开机，走 15 分钟。测试不直接调体检的函数”的实际结果。与 `one_flap_sends_nothing` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 将空闲无新消息的渠道判为断线 仍能过，重开此卡断言与实跑证据。

- 等 P15-C16、P15-C18、P15-S26。隐式等 P15-G08、P15-X19、P15-X47、P15-X50、P15-X52。解锁 P15-D16、P15-D40、P15-S40、P15-X21、P15-X30。
- [上游](../../tasks/p15-4-gateway.json#L2468) `doctor` ← P15-S07、`tell` ← P15-C16、`due` ← P15-S26、`check` ← P15-M29、`Chores` ← P15-R46、`accounts` ← P15-L03。直接使用者 P15-D16、P15-S40。
- 写集 owns `crates/agent-runner/src/ops/watch.rs`、`crates/agent-gateway/src/metrics.rs`。edits `crates/agent-runner/src/ops/status.rs`、`crates/agent-gateway/src/http.rs`、`crates/agent-runner/tests/gateway/ops_doctor.rs`、`crates/agent-runner/src/parts.rs`、`crates/agent-std/src/setup/off.rs`。tests `crates/agent-runner/tests/gateway/ops_watch.rs`、`crates/agent-runner/tests/gateway/ops_numbers.rs`、`crates/agent-gateway/tests/gateway/metrics.rs`。[change](../../tasks/p15-4-gateway.json#L2475) 5 项，[write](../../tasks/p15-4-gateway.json#L2481) 2 项。
- 整卡附项 [benign](../../tasks/p15-4-gateway.json#L2464) 6、[evidence](../../tasks/p15-4-gateway.json#L2465) 1。[挑战 6](../../tasks/_p15-challenges.json#L453)。外环[主责 / by](goal-outer.md) 0 / 7。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-gateway.json#L2484) 1=1,2,3,4、2=5、3=6,7,11、4=9,10、5=8,13、6=14,15,12、7=16,20、8=17,18,19。[点名](../../tasks/p15-4-gateway.json#L2381) 1 `watch_needs_two_bad_rounds`、2 `one_flap_sends_nothing`、3 `recovery_sends_one_more`、4 `disk_alert_does_not_wait_second_round`、5 `alerts_also_cover_timeouts_late_triggers_stops_and_spend`、6 `bad_model_is_skipped`、7 `recovered_part_comes_back_by_itself`、8 `sleeping_device_is_not_a_fault`、9 `the_checkup_row_runs_by_itself_and_looks_again_every_minute`、10 `a_stuck_scheduler_is_reported`、11 `one_bad_mcp_stops_only_itself`、12 `no_way_to_reach_you_is_a_warning`、13 `probe_covers_models_mcp_packs_and_channels`、14 `half_dead_channel_is_told_once_and_keeps_sending`、15 `quiet_channel_is_not_a_dead_one`、16 `numbers_for_outside_match_a_hand_count`、17 `scrape_is_the_same_numbers_in_text`、18 `what_is_not_known_is_left_out`、19 `quiet_machine_answers_too`、20 `plain_status_costs_nothing_more`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test gateway ops_watch:: ops_numbers:: ops_doctor:: && cargo nextest run -p agent-gateway --features testkit --test gateway metrics::`。绿 同命令。

### P15-S36

**配置坏了，用上一份好的** · 批 4 · 无 kind · S · 85 轮 · 控复 · [原件 L1480](../../tasks/p15-4-gateway.json#L1480) · 原批 4

- 设计 [模块 18.5](10-modules.md#L1642)，[读](../../tasks/p15-4-gateway.json#L1492) `gateway-7`、`gateway-6-1`、`base-6-4`、`00-16`。S-70、S-75，S-61 里“配置退回上一份好的”那样，页面顶上的黄条。
- 卡约 坏配置整份退回上次可用配置，说明出错行，权限不放宽。拒绝 将损坏配置里的宽权限拼进旧版回退配置。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [interactive.rs](../../../crates/agent-cli/src/interactive.rs)。测试 5 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) OPS-03。片 web-4。功能点名 —，例名反查 —，场景 —。

**只补验收**　原约　读取失败整份退到 last-good，不能放宽权限。建议补入 cases 和对应施工组。补回退配置引用现已停用的工具和受限环境。理由与反例　配置副本可信不代表此刻仍有操作权限。
**验收差异**　`review_s36_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。旧配置可加载，权限收紧仍在，停用工具零执行。不能恢复指定隔离时保持暂停。取证 `crates/agent-runner/tests/gateway/last_good.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-B31、P15-S12、P15-S13。隐式等 P15-G08、P15-X19。解锁 P15-X21。
- [上游](../../tasks/p15-4-gateway.json#L1519) `last_good` ← P15-B31、`apply` ← P15-S08、`current` ← P15-B13。直接使用者 —。
- 写集 edits `crates/agent-runner/src/ops/status.rs`、`crates/agent-runner/src/ops/fix.rs`、`crates/agent-gateway/ui/app.js`、`crates/agent-cli/src/interactive.rs`、`crates/agent-cli/tests/gateway/cmd_doctor.rs`、`crates/agent-gateway/tests/ui/test_home.py`、`crates/agent-std/src/setup/apps.rs`、`crates/agent-cli/src/cmd/gateway.rs`。tests `crates/agent-runner/tests/gateway/last_good.rs`、`crates/agent-cli/tests/gateway/chat_last_good.rs`。[change](../../tasks/p15-4-gateway.json#L1523) 8 项，[write](../../tasks/p15-4-gateway.json#L1532) 0 项。
- 整卡附项 [evidence](../../tasks/p15-4-gateway.json#L1516) 1。[挑战 1](../../tasks/_p15-challenges.json#L455)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-gateway.json#L1533) 1=1、2=2、3=4、4=5、5=3。[点名](../../tasks/p15-4-gateway.json#L1493) 1 `bad_config_runs_on_last_good_whole`、2 `fix_puts_back_the_last_good_config`、3 `rescue_never_widens_permissions` ✓、4 `chat_offers_last_working_settings`、5 `yellow_bar_names_the_bad_line`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test gateway last_good:: && cargo nextest run -p agent-cli --test gateway chat_last_good:: cmd_doctor:: && python3 -m pytest -q crates/agent-gateway/tests/ui/test_home.py`。绿 同命令。

### P15-S37

**终端也走 Gateway** · 批 4 · 无 kind · L · 83 轮 · 选控复 · [原件 L1541](../../tasks/p15-4-gateway.json#L1541) · 另审，若采纳在原批骨架前定兼容面，批 4

- 设计 [模块 18.3](10-modules.md#L1612)，[读](../../tasks/p15-4-gateway.json#L1553) `gateway-16`、`gateway-2-2`、`base-13-3`、`runner-14`、`connect-13`。第 16 节，含正在跑时的回车、排队、停下退回（base.md B-252、B-253 接着 Gateway 那一半）。终端用上 session new 的 from（P15-C36 写好的），memory。
- 卡约 终端按需接入已有网关，普通单次问答无后台启动，迁移断线仍保同一会话。拒绝 每次单句命令都强制拉起网关。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 3，例 [interactive.rs](../../../crates/agent-cli/src/interactive.rs)。测试 17 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) API-02、UI-02。片 chat-4。功能点名 —，例名反查 —，场景 —。

**另审增量**　原约　终端能接入已有网关，单次问答无需启动后台。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。与 P15-S03/P15-R24 共用严格本地选择。移入已开后台前检查该产品和目标是否兼容。理由与反例　切换入口不能换掉最初限制。
**验收差异**　`review_s37_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。已有监听时严格本地不交接，原进程仍活。标准模式同一会话照常迁移。取证 `crates/agent-cli/tests/gateway/chat_gateway.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-B31、P15-B35、P15-C36。隐式等 P15-G08、P15-X46、P15-X50、P15-X52。解锁 P15-B54、P15-X21、P15-X30。
- [上游](../../tasks/p15-4-gateway.json#L1630) `run`、`Feed`、`session` ← P15-S02、`connect` ← P15-S03、`read_dir` ← P15-S06、`interject` ← P15-M35、`safe` ← P15-B31。直接使用者 P15-B54。
- 写集 owns `crates/agent-cli/src/chat_gateway.rs`。edits `crates/agent-cli/src/interactive.rs`、`crates/agent-runner/src/task/session.rs`、`crates/agent-cli/src/args.rs`、`crates/agent-cli/src/slash.rs`、`crates/agent-cli/src/run.rs`。tests `crates/agent-cli/tests/gateway/chat_gateway.rs`。[change](../../tasks/p15-4-gateway.json#L1638) 5 项，[write](../../tasks/p15-4-gateway.json#L1644) 1 项。
- 整卡附项 [benign](../../tasks/p15-4-gateway.json#L1626) 4、[evidence](../../tasks/p15-4-gateway.json#L1627) 1。[挑战 6](../../tasks/_p15-challenges.json#L456)。外环[主责 / by](goal-outer.md) 0 / 8。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-gateway.json#L1646) 1=1,2,3,5、2=4、3=7,8,9、4=12,14,15、5=13、6=10,11、7=16,17、8=6。[点名](../../tasks/p15-4-gateway.json#L1554) 1 `terminal_joins_a_running_gateway`、2 `no_gateway_means_nothing_changes`、3 `always_starts_one`、4 `folder_the_gateway_cannot_read_opens_here`、5 `terminal_stays_out_of_a_sick_gateway`、6 `one_shot_never_touches_the_gateway` ✓、7 `web_goes_on_with_a_terminal_chat`、8 `phone_chat_opens_in_the_terminal`、9 `answering_a_step_in_the_terminal_is_on_the_books`、10 `moving_in_keeps_the_same_chat`、11 `cut_while_moving_in`、12 `settings_commands_work_the_same`、13 `typing_in_a_gateway_chat_steers_or_waits`、14 `terminal_keeps_its_own_path`、15 `switches_typed_in_the_terminal_reach_the_gateway`、16 `closing_the_window_keeps_working`、17 `gateway_dies_and_comes_back`。
- linux、macos、windows。红 `cargo nextest run -p agent-cli --test gateway chat_gateway::`。绿 同命令。

### P15-S38

**命令要哪一项权限。一句话去哪** · 批 4 · 无 kind · L · 77 轮 · 扩控复 · [原件 L1657](../../tasks/p15-4-gateway.json#L1657) · 原批 4

- 设计 [模块 18.1](10-modules.md#L1570)，[读](../../tasks/p15-4-gateway.json#L1669) `gateway-2-6`、`connect-12`、`runner-4`、`00-7`。S-150。S-148 里你写的程序那一半（place::find 归 P15-C15）。runner.md R-150 你写的程序那一行。Filter.who。
- 卡约 命令逐项核授权和项目范围，事件流同样过滤，代答命令须同时具备两项权利。拒绝 只有答复权也能批准本无权执行的命令。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 16 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) API-02、API-04。片 talk-4。功能点名 —，例名反查 —，场景 —。

**只补验收**　原约　命令和事件按来源、项目、组合权利检查。建议补入 cases 和对应施工组。把流程别名、嵌套转发、消息改收件人归一到最终动作再验，保留 R15-S38-1。理由与反例　只检查外层名字会把可看变成可执行。
**验收差异**　`review_s38_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。相同请求号换主体不返回旧内容。有读权限无派发权时转发写入为零，合法组合不误拦。取证 `crates/agent-runner/tests/gateway/app_rights.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-C14、P15-C15、P15-N12、P15-R25、P15-R38。隐式等 P15-G08。解锁 P15-C41、P15-S40、P15-S46、P15-X21。
- [上游](../../tasks/p15-4-gateway.json#L1740) `sees` ← P15-C14、`find` ← P15-C15、`dispatch` ← P15-R06、`Origin` ← P15-R38、`fits` ← P15-P10、`samples` ← P15-R25。直接使用者 P15-C41、P15-C50、P15-S46、P15-S40。
- 写集 owns `crates/agent-runner/src/rights.rs`。edits `crates/agent-runner/src/dispatch.rs`、`crates/agent-runner/src/db/watch.rs`、`crates/agent-runner/src/task/origin.rs`、`crates/agent-runner/src/channel/pair.rs`、`crates/agent-runner/src/tools/ext.rs`。tests `crates/agent-runner/tests/gateway/app_rights.rs`、`crates/agent-runner/tests/gateway/crash_app_rights.rs`。[change](../../tasks/p15-4-gateway.json#L1747) 5 项，[write](../../tasks/p15-4-gateway.json#L1753) 1 项。
- 整卡附项 [benign](../../tasks/p15-4-gateway.json#L1737) 2。[挑战 9](../../tasks/_p15-challenges.json#L457)。外环[主责 / by](goal-outer.md) 0 / 6。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-gateway.json#L1755) 1=1、2=3,4,16、3=5,6、4=7、5=8,9,2、6=11,12、7=13、8=10,15,14。[点名](../../tasks/p15-4-gateway.json#L1670) 1 `every_command_asks_for_the_listed_right`、2 `pair_right_lets_in_but_gives_nothing_more`、3 `lookout_app_cannot_answer_for_you`、4 `owner_right_lifts_stops_and_decides_failed_steps`、5 `app_sees_only_what_it_started`、6 `project_app_sees_only_that_project`、7 `watch_gives_only_what_it_may_see`、8 `saying_do_to_a_command_ask_needs_both_rights`、9 `wider_task_from_an_app_waits_for_you`、10 `one_function_says_where_a_sentence_goes` ✓、11 `program_may_leave_out_the_chat`、12 `cut_between_opening_a_chat_and_sending`、13 `private_words_are_held_back`、14 `app_does_everything_it_was_given` ✓、15 `owner_and_phone_are_never_narrowed` ✓、16 `device_codes_are_only_yours`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test gateway app_rights:: crash_app_rights::`。绿 同命令。

### P15-S40

**你写的程序，发令牌、收窄、别的来源的网页** · 批 4 · 无 kind · L · 81 轮 · 扩控复 · [原件 L1766](../../tasks/p15-4-gateway.json#L1766) · 原批 4

- 设计 [模块 18.1](10-modules.md#L1570)，[读](../../tasks/p15-4-gateway.json#L1778) `gateway-2-6`、`gateway-2-3`、`gateway-0`、`connect-12`、`gateway-4-8`。S-149、S-151、S-147 那张表、S-23 里带 app 键的。
- 卡约 程序令牌一次展示，撤销立即切断推送与文件访问，跨来源只放登记页。拒绝 网页跨域许可同时被当成程序授权。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 14 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) API-02、API-04。片 web-4。功能点名 —，例名反查 —，场景 —。

**只补验收**　原约　令牌撤销覆盖推送和文件，已有同名程序重建代际负例。建议补入 cases 和对应施工组。补撤销到事件出队之间的离线重连对照。沿用现有代次，不再发明第二个账户 ID。理由与反例　新连接可能被误当旧订阅者。
**验收差异**　`review_s40_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。同名新主体接不到旧队列的内容。同代有效订阅可继续，撤销后的令牌不能取产物。取证 `crates/agent-gateway/tests/gateway/http_app.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-C39、P15-S10、P15-S21、P15-S34、P15-S38。隐式等 P15-G08、P15-X18、P15-X50。解锁 P15-C46、P15-S30、P15-S47、P15-X21。
- [上游](../../tasks/p15-4-gateway.json#L1841) `check` ← P15-S38、`pair` ← P15-C14、`login` ← P15-S10、`reopen` ← P15-S21、`numbers` ← P15-S34、`getrandom`。直接使用者 P15-C46、P15-S47、P15-S30。
- 写集 owns `crates/agent-cli/src/cmd/app.rs`。edits `crates/agent-runner/src/ops/link.rs`、`crates/agent-gateway/src/auth.rs`、`crates/agent-gateway/src/http.rs`、`crates/agent-gateway/src/push.rs`、`crates/agent-gateway/src/files.rs`。tests `crates/agent-gateway/tests/gateway/http_app.rs`、`crates/agent-cli/tests/gateway/cmd_app.rs`。[change](../../tasks/p15-4-gateway.json#L1848) 5 项，[write](../../tasks/p15-4-gateway.json#L1854) 1 项。
- 整卡附项 [benign](../../tasks/p15-4-gateway.json#L1838) 2。[挑战 8](../../tasks/_p15-challenges.json#L459)。外环[主责 / by](goal-outer.md) 0 / 9。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-gateway.json#L1856) 1=1、2=2、3=3,4,14、4=5,6、5=7、6=8,11、7=9、8=10,12,13。[点名](../../tasks/p15-4-gateway.json#L1779) 1 `app_add_prints_the_token_once`、2 `owner_needs_your_yes_in_the_terminal`、3 `each_way_in_gets_its_default_rights`、4 `gateway_says_who_it_is`、5 `same_name_again_changes_only_what_you_wrote`、6 `removed_app_is_cut_at_once`、7 `cut_while_adding_an_app`、8 `pushes_and_files_follow_the_same_line`、9 `owner_app_can_leave_rescue_while_the_books_open`、10 `listed_origin_page_works`、11 `numbers_need_the_right_token`、12 `unlisted_origin_stays_out`、13 `own_console_and_scripts_see_no_difference`、14 `app_idle_for_a_month_still_works`。
- —。红 `cargo nextest run -p agent-gateway --features testkit --test gateway http_app:: && cargo nextest run -p agent-cli --test gateway cmd_app::`。绿 同命令。

### P15-S42

**网页控制台里的浏览器画面** · 批 4 · 无 kind · M · 85 轮 · 扩控复 · [原件 L1072](../../tasks/p15-4-gateway.json#L1072) · 原批 4

- 设计 [模块 18.1](10-modules.md#L1570)，[读](../../tasks/p15-4-gateway.json#L1084) `gateway-4-8`、`gateway-2-1`、`gateway-2-3`、`gateway-3-1`、`tools-8`。4.8，S-168、S-169。
- 卡约 画面接管按视口还原坐标，第二窗口或重启使旧控制失效，输入不入日志。拒绝 网关重启后旧窗口仍能发控制操作。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 16 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) UI-02。片 web-4。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `gateway_restart_voids_the_hold` 锁住“拿旧的 hold 发 input。look（测试直接发这两条请求，不用页面）”的实际结果。与 `picture_stays_folded_until_you_ask` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 网关重启后旧窗口仍能发控制操作 仍能过，重开此卡断言与实跑证据。

- 等 P15-C39、P15-S15、P15-S17、P15-T39。隐式等 P15-G08、P15-X50。解锁 P15-X21。
- [上游](../../tasks/p15-4-gateway.json#L1157) `screen` ← P15-T39、`chat.js` ← P15-S15、`connect` ← P15-S13、`channel` ← P15-C39、`三种浏览器各跑一遍界面用例`。直接使用者 —。
- 写集 owns `crates/agent-gateway/src/screen.rs`、`crates/agent-gateway/ui/browser.js`。edits `crates/agent-gateway/ui/pages/chat.js`、`crates/agent-gateway/ui/pages/runs.js`、`crates/agent-runner/src/runner.rs`、`tests/world/shop.py`。tests `crates/agent-gateway/tests/gateway/http_browser.rs`、`crates/agent-gateway/tests/ui/test_browser.py`、`crates/agent-gateway/tests/gateway/os_browser_restart.rs`。[change](../../tasks/p15-4-gateway.json#L1163) 4 项，[write](../../tasks/p15-4-gateway.json#L1168) 2 项。
- 整卡附项 [benign](../../tasks/p15-4-gateway.json#L1153) 2、[evidence](../../tasks/p15-4-gateway.json#L1154) 1。[挑战 5](../../tasks/_p15-challenges.json#L461)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-gateway.json#L1171) 1=1,2,4、2=5,3、3=7,11,13,15、4=9,10,16、5=8,14,12、6=6。[点名](../../tasks/p15-4-gateway.json#L1085) 1 `four_requests_one_route`、2 `typed_text_is_not_in_requests_or_logs`、3 `channel_token_cannot_see_the_browser`、4 `oversized_input_is_refused`、5 `closed_and_elsewhere_are_told_apart`、6 `gateway_restart_voids_the_hold`、7 `picture_stays_folded_until_you_ask`、8 `you_sign_in_on_the_page_and_it_goes_on`、9 `clicks_land_where_you_see_them`、10 `chosen_words_are_sent_once`、11 `hidden_page_stops_asking`、12 `second_window_takes_over`、13 `watch_page_has_the_same_picture`、14 `open_question_is_still_yours_to_answer`、15 `dialog_and_window_states_are_said`、16 `browser_picture_phone_width`。
- linux、macos、windows。红 `cargo nextest run -p agent-gateway --features testkit --test gateway http_browser:: os_browser_restart:: && python3 -m pytest -q crates/agent-gateway/tests/ui/test_browser.py`。绿 同命令。

### P15-S43

**追踪号交给外面的程序** · 批 4 · 无 kind · S · 86 轮 · 控复 · [原件 L2644](../../tasks/p15-4-gateway.json#L2644) · 原批 4

- 设计 [模块 18.7](10-modules.md#L1680)，[读](../../tasks/p15-4-gateway.json#L2656) `gateway-9-4`、`connect-11`、`runner-6-1`。S-179，配了 &#91;trace&#93; otlp 才给命令、外部 agent、另一台机器带上追踪号。外面带来的接在最上面。
- 卡约 启用后外部程序与远端机器沿用追踪，重启同一步保持编号，坏父标识不阻任务。拒绝 默认向每个子进程注入追踪变量。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 5 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) OPS-06。片 care-4。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `same_step_same_number_after_a_kill` 锁住“强杀，重开，接着做完。另一份让它没做成、重来一次”的实际结果。与 `no_trace_variable_unless_you_turned_it_on` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 默认向每个子进程注入追踪变量 仍能过，重开此卡断言与实跑证据。

- 等 P15-S27。隐式等 P15-G08、P15-X46。解锁 P15-X21。
- [上游](../../tasks/p15-4-gateway.json#L2684) `export` ← P15-S27、`worker` ← P15-R13、`remote` ← P15-C13、`claude -p 这类程序自己就认`。直接使用者 —。
- 写集 edits `crates/agent-runner/src/drive/worker.rs`、`crates/agent-runner/src/exec/remote.rs`、`crates/agent-runner/src/task/create.rs`、`crates/agent-cli/src/cmd/task.rs`、`crates/agent-runner/src/ops/export.rs`。tests `crates/agent-runner/tests/gateway/trace_parent.rs`、`crates/agent-cli/tests/gateway/cmd_task_trace.rs`。[change](../../tasks/p15-4-gateway.json#L2689) 5 项，[write](../../tasks/p15-4-gateway.json#L2695) 0 项。
- 整卡附项 [benign](../../tasks/p15-4-gateway.json#L2680) 1、[evidence](../../tasks/p15-4-gateway.json#L2681) 1。[挑战 4](../../tasks/_p15-challenges.json#L462)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-gateway.json#L2696) 1=1、2=2、3=4,5、4=3。[点名](../../tasks/p15-4-gateway.json#L2657) 1 `no_trace_variable_unless_you_turned_it_on`、2 `same_step_same_number_after_a_kill`、3 `another_machine_joins_the_same_trace`、4 `a_trace_from_outside_sits_on_top`、5 `bad_trace_value_is_ignored`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test gateway trace_parent:: && cargo nextest run -p agent-cli --test gateway cmd_task_trace::`。绿 同命令。

### P15-S46

**临时对话、导入、用过的资料，Gateway 那一半** · 批 4 · 无 kind · L · 85 轮 · 选控复 · [原件 L1180](../../tasks/p15-4-gateway.json#L1180) · 另审，若采纳在原批骨架前定兼容面，批 4

- 设计 [模块 18.3](10-modules.md#L1612)，[读](../../tasks/p15-4-gateway.json#L1192) `runner-14`、`gateway-4-3`、`gateway-2-1`、`base-12-3`。runner.md R-220、R-223，R-221 里子 agent 做成的那一半。auto.md W-142。备份里不带临时对话的字（S-96 ②）。base.md B-314 里 Gateway 那一半，分出一份、不许往原件上写。
- 卡约 临时聊天关闭清理助手残留，已明确交接的任务继续，备份与账本无正文。拒绝 会话保留后仍按临时状态清扫助手。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 21 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) API-06、API-07、API-08、UI-02。片 chat-4。功能点名 12.3，例名反查 —，场景 —。

**另审增量**　原约　临时聊天清助手残留，显式移交继续。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。如新增草稿作废，聊天关闭和移交时明确临时组件归属。禁止把整个私有工作区默认为长期包。理由与反例　临时资料可能跟随转交泄漏到普通会话。
**验收差异**　`review_s46_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。关闭后另一次会话找不到草稿。批准转交只传必要定义和许可引用，日志备份不含临时正文。取证 `crates/agent-runner/tests/gateway/ops_chats.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-A19、P15-B54、P15-B58、P15-N07、P15-R35、P15-S27、P15-S38。隐式等 P15-G08、P15-X46、P15-X47。解锁 P15-S47、P15-X21、P15-X30。
- [上游](../../tasks/p15-4-gateway.json#L1284) `scrub` ← P15-R32、`wipe` ← P15-B54、`helpers` ← P15-B57、`aside` ← P15-R22、`left` ← P15-A19、`check` ← P15-S38、`line` ← P15-B58。直接使用者 P15-S47。
- 写集 owns `crates/agent-runner/src/ops/chats.rs`。edits `crates/agent-runner/src/task/session.rs`、`crates/agent-runner/src/task/scrub.rs`、`crates/agent-runner/src/trigger/cmd.rs`、`crates/agent-runner/src/ops/backup.rs`、`crates/agent-runner/src/parts.rs`、`crates/agent-cli/tests/base/temp_chat.rs`。tests `crates/agent-runner/tests/gateway/ops_chats.rs`、`crates/agent-runner/tests/gateway/crash_ops_chats.rs`。[change](../../tasks/p15-4-gateway.json#L1292) 6 项，[write](../../tasks/p15-4-gateway.json#L1299) 1 项。
- 整卡附项 [benign](../../tasks/p15-4-gateway.json#L1280) 5、[evidence](../../tasks/p15-4-gateway.json#L1281) 1。[挑战 6](../../tasks/_p15-challenges.json#L465)。外环[主责 / by](goal-outer.md) 0 / 5。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-gateway.json#L1301) 1=1、2=2,4、3=3、4=5,6,7,8,9、5=10,11,12,13、6=14、7=15,16、8=17,18,19、9=20,21。[点名](../../tasks/p15-4-gateway.json#L1193) 1 `temporary_chat_leaves_no_words_in_the_books`、2 `closing_takes_its_helpers_along`、3 `work_you_handed_over_goes_on`、4 `helper_that_will_not_stop_waits_for_the_sweep`、5 `waiting_helper_is_not_swept`、6 `quiet_for_a_day_is_closed`、7 `full_day_is_over_and_nobody_spins`、8 `half_an_hour_only_rests`、9 `a_chat_you_left_open_is_still_there_in_the_evening`、10 `restart_clears_what_was_left`、11 `cut_at_every_step_of_closing`、12 `killed_terminal_chat_is_swept`、13 `helpers_of_a_terminal_chat_are_cleared`、14 `nothing_temporary_is_in_a_backup`、15 `four_commands_and_who_may`、16 `same_import_twice_is_harmless`、17 `gateway_branch_lists_what_helpers_sent`、18 `gateway_fork_of_an_imported_chat_uses_your_settings`、19 `sending_to_an_imported_original_is_a_conflict`、20 `keep_brings_along_what_is_still_coming`、21 `a_kept_chats_helper_survives_a_terminal_sweep`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test gateway ops_chats:: crash_ops_chats:: && cargo nextest run -p agent-cli --test base temp_chat::`。绿 同命令。

### P15-S47

**网页上，临时对话、导入、用过的资料** · 批 4 · 无 kind · M · 86 轮 · 选控复 · [原件 L1313](../../tasks/p15-4-gateway.json#L1313) · 原批 4

- 设计 [模块 18.3](10-modules.md#L1612)，[读](../../tasks/p15-4-gateway.json#L1325) `gateway-4-3`、`gateway-2-1`、`base-12-3`、`base-12-5`。S-193 到 S-195，新开时选记不记、留不留。上传导入。右边一栏看这个对话用过什么。
- 卡约 网页关闭标签不等于关闭临时聊天，导入原件只读，续聊进入副本。拒绝 上传中断留下可见半份聊天或在原件写新消息。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 9 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) API-06、API-07、API-08、UI-02。片 chat-4。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `cut_upload_is_cleaned_up` 锁住“重开。走 25 小时”的实际结果。与 `closing_the_tab_is_not_closing_the_chat` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 上传中断留下可见半份聊天或在原件写新消息 仍能过，重开此卡断言与实跑证据。

- 等 P15-B56、P15-S15、P15-S40、P15-S46。隐式等 P15-G08。解锁 P15-X21。
- [上游](../../tasks/p15-4-gateway.json#L1369) `chats` ← P15-S46、`files` ← P15-S10、`upload` ← P15-S13、`sources` ← P15-B56、`app` ← P15-S40。直接使用者 —。
- 写集 edits `crates/agent-gateway/src/files.rs`、`crates/agent-gateway/ui/pages/chat.js`。tests `crates/agent-gateway/tests/gateway/http_import.rs`、`crates/agent-gateway/tests/ui/test_chat_manage.py`。[change](../../tasks/p15-4-gateway.json#L1375) 2 项，[write](../../tasks/p15-4-gateway.json#L1378) 0 项。
- 整卡附项 [benign](../../tasks/p15-4-gateway.json#L1365) 1、[evidence](../../tasks/p15-4-gateway.json#L1366) 2。[挑战 3](../../tasks/_p15-challenges.json#L466)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-gateway.json#L1379) 1=5,6、2=1,3、3=2、4=4,7、5=8、6=9。[点名](../../tasks/p15-4-gateway.json#L1326) 1 `new_chat_can_forget_or_vanish`、2 `keep_and_close_from_the_page`、3 `closing_the_tab_is_not_closing_the_chat`、4 `import_from_the_page`、5 `too_big_or_not_yours_to_import`、6 `cut_upload_is_cleaned_up`、7 `imported_chat_goes_on_in_a_copy`、8 `what_this_chat_used_is_on_the_right`、9 `branch_page_says_what_already_went_out`。
- —。红 `cargo nextest run -p agent-gateway --features testkit --test gateway http_import:: && python3 -m pytest -q crates/agent-gateway/tests/ui/test_chat_manage.py`。绿 同命令。

### P15-S32

**支持范围表，填真结果** · 批 5 · 无 kind · S · 91 轮 · 扩控复 · [原件 L6](../../tasks/p15-5-gateway.json#L6) · 原批 5

- 设计 [模块 18.1](10-modules.md#L1570)，[读](../../tasks/p15-5-gateway.json#L18) `gateway-15`、`box-14`、`box-15`。第 15 节，三个系统的 SB01 到 SB18、评测、发布冒烟的真结果。
- 卡约 支持表逐行回查实际系统、模型与日期，缺测显式披露，承诺行必须实测。拒绝 以模拟模型结果填写真机已验证。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 7 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) OPS-10。片 care-5。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `rows_we_promised_must_be_tested` 锁住“各跑 test_table.py 的检查。gate.py --stage B 用的也是它”的实际结果。与 `check_passes_on_the_shipped_table` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 以模拟模型结果填写真机已验证 仍能过，重开此卡断言与实跑证据。

- 等 P15-D12、P15-S31。隐式等 P15-G09、P15-X53。解锁 P15-D40、P15-X22、P15-X25。
- [上游](../../tasks/p15-5-gateway.json#L54) `build.py` ← P15-S31、`record.py` ← P15-D12、`Python 自带的，读 targets.toml`。直接使用者 P15-X25。
- 写集 owns `docs/protocol/support/targets.toml`。edits `docs/protocol/support/SUPPORT.md`。tests `docs/protocol/support/test_table.py`。[change](../../tasks/p15-5-gateway.json#L58) 1 项，[write](../../tasks/p15-5-gateway.json#L60) 1 项。
- 整卡附项 [benign](../../tasks/p15-5-gateway.json#L50) 1、[evidence](../../tasks/p15-5-gateway.json#L51) 1。[挑战 2](../../tasks/_p15-challenges.json#L451)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X24 与 P15-X25，逐条到期更早者从早。
- [施工](../../tasks/p15-5-gateway.json#L62) 1=2、2=1,3,4,5,6,7。[点名](../../tasks/p15-5-gateway.json#L19) 1 `every_tested_row_has_evidence` ✓、2 `rows_we_promised_must_be_tested`、3 `isolation_rows_cover_three_systems` ✓、4 `limits_and_rollback_sections_present` ✓、5 `smoke_results_are_listed` ✓、6 `check_passes_on_the_shipped_table` ✓、7 `model_rows_come_from_real_records` ✓。
- —。红 `python3 -I docs/protocol/support/test_table.py`。绿 同命令。
