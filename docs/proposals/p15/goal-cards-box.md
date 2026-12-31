# box · 37 张主记录

[首页](goal.md) · [字段规则与全卡索引](goal-index.md) · [执行模板](goal-execute.md) · [依赖](goal-schedule.md) · [专题](goal-components.md)

取 c5a21d0。条目中的“验收差异”是审议编号，纠正文义优先沿用原例，提议增量未生效。按原文件内 cases 从 1 开始，施工一栏左边为步骤，右边为用例位置，✓ 为原 expect: pass。点原件看完整输入和步骤，不以转述重写期望。

### P15-E01

**三个隐藏子命令** · 批 0 · 无 kind · S · 已合 · 选控 · [原件 L6](../../tasks/p15-0-box.json#L6) · 批零验收核档

- 设计 [模块 5.1](10-modules.md#L237)，[读](../../tasks/p15-0-box.json#L18) `box-17`、`box-5`。__box-exec、__box-put、__reap 先只原样转起。main.rs 解析参数前先认隐藏子命令。
- 卡约 从正常对话和隐藏命令分别进入解析器，前者保持聊天，后者原样传参且不加载用户配置。拒绝 把看起来像隐藏命令的普通消息当成程序启动。
- 实现 有合入记录，基线已有精确 owns/edits 路径 3，例 [os_box.rs](../../../crates/agent-cli/src/os_box.rs)。测试 4 例登记，已有精确测试路径 2。执行 见批零表，单例按原头核。
- [追溯](goal-trace.md) ENV-03。片 —。功能点名 —，例名反查 —，场景 —。

**核档**　[合入 1daf2da9](https://github.com/123oqwe/misc-rs/commit/1daf2da93a886e008cf68f9f401902c355017a6c)、[合入 7a8c8c8d](https://github.com/123oqwe/misc-rs/commit/7a8c8c8d98bc51c628f10d608e0ccb1ba279400a)。保留已入主干的 `hidden_exec_passes_program_through` 所防回归。后来的卡面不能倒推早期头已经满足。按[原始运行表](goal-baseline.md)核平台和补验证据，若原例在当前主干失效单开修复。

- 等 P1-X48、P15-D01。隐式等 —。解锁 P15-E06、P15-E33、P15-G01。
- [上游](../../tasks/p15-0-box.json#L26) `Unix 上用目标程序替换自己，退出码、信号天然原样`、`utf8_args`、`dispatch`。直接使用者 P15-E33。
- 写集 owns `crates/agent-cli/src/os_box.rs`。edits `crates/agent-cli/src/main.rs`、`crates/agent-cli/src/lib.rs`。tests `crates/agent-cli/tests/box/main.rs`、`crates/agent-cli/tests/box/os_box_trial.rs`。[change](../../tasks/p15-0-box.json#L26) 2 项，[write](../../tasks/p15-0-box.json#L26) 1 项。
- 整卡附项 [benign](../../tasks/p15-0-box.json#L23) 1、[evidence](../../tasks/p15-0-box.json#L24) 2。[挑战 3](../../tasks/_p15-challenges.json#L180)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 批零验收，逐条到期更早者从早。
- [施工](../../tasks/p15-0-box.json#L26) 1=1、2=2、3=3,4。[点名](../../tasks/p15-0-box.json#L19) 1 `hidden_exec_passes_program_through`、2 `hidden_commands_do_not_read_config`、3 `hidden_commands_not_in_help` ✓、4 `prompt_text_that_looks_like_subcommand_still_chats` ✓。
- linux、macos、windows。红 `cargo nextest run -p agent-cli --test box os_box_trial::`。绿 同命令。

### P15-E33

**小试验 T2 T3 T4，隔离规则先在真系统上走一遍** · 批 0 · tests · S · 已合 · 选控 · [原件 L28](../../tasks/p15-0-box.json#L28) · 批零验收核档

- 设计 [模块 5.1](10-modules.md#L237)，[读](../../tasks/p15-0-box.json#L40) `box-17`、`box-1`、`box-4`、`box-5`。第 17 节，macOS、Linux 的规则文字先拿日常命令试一遍，结论和要补的路径写回 box.md。
- 卡约 在真实 Linux 与 macOS 各按规定试验验证权限边界和日常命令，选退路后从头重跑并记录原始证据。拒绝 换了隔离规则却沿用上一版的进程可见性与限额结果。
- 实现 有合入记录，基线已有精确 owns/edits 路径 2，例 [run.sh](../../../tools/trial/box/run.sh)。测试 9 例登记，已有精确测试路径 0。执行 见批零表，单例按原头核。
- [追溯](goal-trace.md) ENV-03。片 —。功能点名 —，例名反查 —，场景 —。

**核档**　[合入 d4f1d771](https://github.com/123oqwe/misc-rs/commit/d4f1d771c63e7d459b37ea847d95d2639680a52b)。保留已入主干的 `trial_macos_rules_keep_daily_commands` 所防回归。后来的卡面不能倒推早期头已经满足。按[原始运行表](goal-baseline.md)核平台和补验证据，若原例在当前主干失效单开修复。

- 等 P15-D01、P15-E01。隐式等 —。解锁 P15-G01。
- [上游](../../tasks/p15-0-box.json#L50) `trial.yml` ← P15-D01、`__box-exec` ← P15-E01、`macOS 自带，照第 4 节的规则文字跑`、`Linux 的 bubblewrap，照第 5 节的参数跑`、`脚本里用它开 socket 服务、直接发 landlock 和 seccomp 的系统调用，不用先写 Rust`。直接使用者 —。
- 写集 owns `tools/trial/box/run.sh`。edits `docs/proposals/p15/design/box.md`。[change](../../tasks/p15-0-box.json#L50) 1 项，[write](../../tasks/p15-0-box.json#L50) 1 项。
- 整卡附项 [carry](../../tasks/p15-0-box.json#L29) 1、[benign](../../tasks/p15-0-box.json#L41) 2、[runs](../../tasks/p15-0-box.json#L49) 3、[evidence](../../tasks/p15-0-box.json#L46) 3。[挑战 3](../../tasks/_p15-challenges.json#L212)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 批零验收，逐条到期更早者从早。
- [施工](../../tasks/p15-0-box.json#L50) 1=1,8、2=2,9、3=7、4=3、5=4、6=5、7=6、8=。[点名](../../tasks/p15-0-box.json#L42) 1 `trial_macos_rules_keep_daily_commands` ✓、2 `trial_macos_ps_shows_no_other_session`、3 `trial_linux_four_ways`、4 `trial_linux_bwrap_profile_is_enough`、5 `trial_helper_runs_from_any_folder`、6 `trial_linux_scope_really_limits`、7 `trial_macos_kill_and_gpg_are_answered`、8 `trial_macos_sandbox_cost_per_command`、9 `trial_macos_own_session_stays_visible` ✓。
- linux、macos。红 `bash -n tools/trial/box/run.sh`。绿 同命令。

### P15-E02

**路径规则和默认清单** · 批 1 · 无 kind · L · 4 轮 · 选控 · [原件 L6](../../tasks/p15-1-box.json#L6) · 原批 1

- 设计 [模块 5.1](10-modules.md#L237)，[读](../../tasks/p15-1-box.json#L18) `box-2-1`、`box-2-2`、`box-2-5`、`box-3-1`、`box-3-2`。E-6 到 E-8、E-10 到 E-13、E-14 的清单、E-15 到 E-17、E-23、E-24、E-162、E-165、E-168、E-171、E-178 的清单、E-179。
- 卡约 路径规范化后核对嵌套读写、显式隐藏及工作区例外是否一致。拒绝 用字符串前缀匹配令同前缀旁目录取得写权。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [os_spawn.rs](../../../crates/agent-std/src/env/os_spawn.rs)。测试 30 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ENV-01、ENV-12。片 fence-1。功能点名 —，例名反查 —，场景 SB03。

**校正原义**　原约　session_can_write_project_skills 明定 agents/a.md 只读，box.md E-162 正文同义，末表与 E-140 理由却说角色也能改。拟改 what、how 和涉及的契约说明。将设计末表与理由统一到 E-162，不改代码预期。分开写技能、流程、命令、提示四个可写例外以及显式 rw 和 read_only。理由与反例　角色可点名环境、工具及复核者，误写为默认可改会造成错误的扩权预期。
**验收差异**　`review_e02_contract`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。沿用 project_config_dir_is_read_only、rw_opens_project_config 与 session_can_write_project_skills。根内普通技能可写、角色只读、链接不放宽、只读任务五处全拒，无需重复建例。取证 `crates/agent-std/tests/box/os_env_view.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 —。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-C31、P15-E03、P15-E04、P15-E05、P15-E09、P15-P05、P15-P22、P15-X06。
- [上游](../../tasks/p15-1-box.json#L146) `real_path_or_new`、`path_starts_with`、`find_program`、`create_private_dir`、`expand_home`、`EnvSpec` ← P15-G02。直接使用者 P15-P05、P15-P22、P15-P07、P15-E03、P15-E04、P15-E05、P15-E30、P15-E09、P15-E18、P15-E19、P15-E28、P15-E31、P15-E38、P15-R36、P15-C31。
- 写集 owns `crates/agent-std/src/env/view.rs`。edits `crates/agent-std/src/env/os_spawn.rs`。tests `crates/agent-std/tests/box/os_env_view.rs`。[change](../../tasks/p15-1-box.json#L153) 1 项，[write](../../tasks/p15-1-box.json#L155) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-box.json#L143) 10。[挑战 3](../../tasks/_p15-challenges.json#L181)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-box.json#L157) 1=1,2、2=6,29,30、3=22,23,24,17、4=3,4,5,7,8,9、5=18,19,20,10、6=12,13,11、7=14,15,16、8=21、9=25,26,27,28。[点名](../../tasks/p15-1-box.json#L19) 1 `view_longest_rule_wins`、2 `view_config_hide_beats_spec_write`、3 `symlink_and_segments_are_compared_right`、4 `resolve_text_for_each_answer`、5 `own_hide_entry_says_remove`、6 `git_dir_in_root_stays_writable_for_commands`、7 `git_folder_is_locked_only_without_a_sandbox`、8 `dot_github_still_writable`、9 `read_only_root_refuses_write`、10 `read_only_root_can_write_tmp`、11 `home_as_root_still_writable`、12 `autorun_files_stay_read_only_anywhere`、13 `rw_opens_one_autorun_file`、14 `project_config_dir_is_read_only`、15 `rw_opens_project_config`、16 `session_can_write_project_skills`、17 `agent_login_dir_visible_when_declared`、18 `rw_expands_env_and_home`、19 `rw_missing_dir_skipped_without_program`、20 `activated_python_env_is_writable`、21 `git_dir_found_for_subdir_and_worktree`、22 `hide_set_three_lists`、23 `free_preset_reads_everything`、24 `own_data_dir_mostly_hidden`、25 `other_session_tmp_is_hidden`、26 `tmp_control_sockets_hidden`、27 `only_own_ssh_agent_socket_is_kept`、28 `docker_socket_released_only_by_own_config`、29 `bad_rw_and_hide_entries_are_named`、30 `workspace_rules_add_to_sandbox_table`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test box os_env_view::`。绿 同命令。

### P15-E03

**本机环境拆成两步** · 批 1 · 无 kind · L · 6 轮 · 选控 · [原件 L168](../../tasks/p15-1-box.json#L168) · 原批 1

- 设计 [模块 5.1](10-modules.md#L237)，[读](../../tasks/p15-1-box.json#L180) `box-2-1`、`box-2-2`、`box-4`、`box-11`、`box-2-4`。行为不变地拆开，留出套隔离的一步。探针目录可换。按 EnvSpec 造的 local 照 E-8 答，含 E-163、连接池用的那种。E-92 里 local 那一半。E-93。旧的断言不动。E-174 里 local 那一半、E-175。E-184（keep_files、files）。E-200。E-201 的两个函数。
- 卡约 本地文件工具服从路径裁决，核对外部进程启动记录和环境边界。拒绝 启动入口绕开环境过滤把宿主变量传给子进程。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 4，例 [local.rs](../../../crates/agent-std/src/env/local.rs)。测试 23 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) BASE-10、ENV-06。片 fence-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　拆成两步时把收输出、封顶、退出码弄丢一点，旧断言只走旧的那条路。用 `local_limits_need_container` 锁住“各调一次工厂”的实际结果。与 `old_local_env_unchanged` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 启动入口绕开环境过滤把宿主变量传给子进程 仍能过，重开此卡断言与实跑证据。

- 等 P15-E02。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-E08、P15-E11、P15-E20、P15-E30、P15-E31、P15-S35、P15-X06。
- [上游](../../tasks/p15-1-box.json#L280) `exec`、`write_atomic`、`View` ← P15-E02、`process-wrap`、`nix`、`seam` ← P1-X47。直接使用者 P15-E07、P15-E30、P15-E10、P15-E11、P15-E20、P15-E31、P15-E34、P15-S35、P15-P18、P15-E27、P15-E38、P15-C01、P15-C32。
- 写集 owns `crates/agent-std/src/env/outside.rs`。edits `crates/agent-std/src/env/local.rs`、`crates/agent-std/src/env/local_exec.rs`、`crates/agent-std/src/env/os_spawn.rs`、`crates/agent-cli/src/doctor.rs`。tests `crates/agent-std/tests/box/os_env_local_spec.rs`、`crates/agent-cli/tests/box/doctor_shell.rs`。[change](../../tasks/p15-1-box.json#L287) 9 项，[write](../../tasks/p15-1-box.json#L297) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-box.json#L277) 5。[挑战 6](../../tasks/_p15-challenges.json#L182)。外环[主责 / by](goal-outer.md) 0 / 3。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-box.json#L299) 1=3,1,2、2=9,10,11,23、3=14,16,15、4=17、5=6,7、6=4,5,8、7=12,13、8=19,18,22、9=20,21。[点名](../../tasks/p15-1-box.json#L181) 1 `local_limits_need_container`、2 `old_local_env_unchanged` ✓、3 `wrap_step_changes_only_what_is_started`、4 `os_tty_read_fails_at_once`、5 `os_local_command_dies_before_the_host`、6 `probe_file_goes_to_given_folder`、7 `shell_gets_the_old_file_limit`、8 `os_windows_commands_open_no_window`、9 `read_outside_root_ok`、10 `local_blocks_file_tools_not_commands`、11 `local_read_only_only_stops_file_tools`、12 `write_outside_lands_but_hide_still_blocks`、13 `write_outside_default_says_unsupported` ✓、14 `child_env_names_table`、15 `pool_env_belongs_to_no_session`、16 `own_mcp_reads_home_login`、17 `python3_is_found_under_its_other_names`、18 `programs_start_only_behind_one_door`、19 `every_outside_start_leaves_one_line`、20 `what_a_chat_can_change_is_found`、21 `own_download_folders_keep_your_logins`、22 `doctor_still_tries_the_shell`、23 `other_spellings_on_windows_are_hidden`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test box os_env_local_spec:: && cargo nextest run -p agent-cli --test box doctor_shell::`。绿 同命令。

### P15-E04

**macOS 规则文字** · 批 1 · 无 kind · M · 7 轮 · 选控 · [原件 L310](../../tasks/p15-1-box.json#L310) · 原批 1

- 设计 [模块 5.1](10-modules.md#L237)，[读](../../tasks/p15-1-box.json#L322) `box-4`、`box-3-2`、`box-2-1`。E-25 到 E-29。谨慎档不放钥匙串的两个服务。
- 卡约 在苹果隔离规则中验证带引号路径和严格模式仍限制敏感服务。拒绝 路径转义错误改变规则或保留严格模式不准的服务。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [THIRD_PARTY.md](../../../THIRD_PARTY.md)。测试 12 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ENV-03。片 fence-1。功能点名 —，例名反查 —，场景 SB14。

**保留理由**　按字符串长短排先后，或段数一样时不按字节序，样例里两种排法正好一样。用 `seatbelt_quotes_in_path` 锁住“生成”的实际结果。与 `seatbelt_tty_and_signal_lines_kept` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 路径转义错误改变规则或保留严格模式不准的服务 仍能过，重开此卡断言与实跑证据。

- 等 P15-E02。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-E07、P15-E16、P15-X06。
- [上游](../../tasks/p15-1-box.json#L377) `View` ← P15-E02、`macOS 自带。这张卡只拼给它的参数，不起它`、`能放行的系统服务名照抄这两份，不自己猜`。直接使用者 P15-E07、P15-E14、P15-E16。
- 写集 owns `crates/agent-std/src/env/seatbelt.rs`。edits `THIRD_PARTY.md`。tests `crates/agent-std/tests/box/env_seatbelt.rs`。[change](../../tasks/p15-1-box.json#L381) 1 项，[write](../../tasks/p15-1-box.json#L383) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-box.json#L374) 2。[挑战 4](../../tasks/_p15-challenges.json#L183)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-box.json#L385) 1=1,5、2=2,3、3=4、4=6,7、5=10、6=8,9、7=11,12。[点名](../../tasks/p15-1-box.json#L323) 1 `seatbelt_text_snapshot`、2 `seatbelt_argv_is_exact`、3 `seatbelt_quotes_in_path`、4 `seatbelt_hidden_parent_cannot_be_renamed`、5 `seatbelt_tty_and_signal_lines_kept`、6 `seatbelt_mach_names`、7 `seatbelt_strict_drops_keychain_services`、8 `seatbelt_network_three_modes`、9 `seatbelt_closes_local_proxies`、10 `seatbelt_unix_socket_lines`、11 `seatbelt_nested_reports`、12 `plain_permission_error_is_not_nested` ✓。
- —。红 `cargo nextest run -p agent-std --features testkit --test box env_seatbelt::`。绿 同命令。

### P15-E05

**Linux 参数** · 批 1 · 无 kind · M · 7 轮 · 选控 · [原件 L394](../../tasks/p15-1-box.json#L394) · 原批 1

- 设计 [模块 5.1](10-modules.md#L237)，[读](../../tasks/p15-1-box.json#L406) `box-5`、`box-3-2`、`box-2-1`。E-30 到 E-32、E-34 到 E-36、E-183。不挂自己的 /proc 的那份参数。
- 卡约 Linux挂载结果允许工作区编译，隐藏子路径和未授权控制口仍不可见。拒绝 先遮盖子路径再挂父目录使隐藏失效。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 13 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ENV-03。片 fence-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　盖住和放回的先后写错，或盖上一级时漏放回一项，样例的目录里只有一两样东西。用 `bwrap_uses_real_paths` 锁住“生成”的实际结果。与 `bwrap_missing_hide_is_skipped` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 先遮盖子路径再挂父目录使隐藏失效 仍能过，重开此卡断言与实跑证据。

- 等 P15-E02。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-E07、P15-E16、P15-X06。
- [上游](../../tasks/p15-1-box.json#L465) `View` ← P15-E02、`系统包 bubblewrap。这张卡只拼给它的参数，不起它`、`EnvWant` ← P15-G02。直接使用者 P15-E07、P15-E14、P15-E16、P15-T32。
- 写集 owns `crates/agent-std/src/env/bwrap.rs`。tests `crates/agent-std/tests/box/env_bwrap.rs`。[change](../../tasks/p15-1-box.json#L469) 0 项，[write](../../tasks/p15-1-box.json#L470) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-box.json#L462) 3。[挑战 3](../../tasks/_p15-challenges.json#L184)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-box.json#L472) 1=1,2、2=4,5,6,7、3=8,9、4=10、5=12,13,11,3。[点名](../../tasks/p15-1-box.json#L407) 1 `bwrap_args_snapshot`、2 `bwrap_without_own_proc`、3 `root_host_shows_a_normal_user_inside`、4 `bwrap_mount_order_puts_long_paths_last`、5 `hidden_file_in_a_writable_folder_is_covered_itself`、6 `bwrap_missing_hide_is_skipped`、7 `bwrap_uses_real_paths`、8 `bwrap_run_puts_back_only_whats_needed`、9 `bwrap_declared_socket_is_put_back`、10 `bwrap_found_in_path_but_not_in_workspace`、11 `bwrap_leaves_user_namespaces_alone`、12 `bwrap_gpu_only_when_present`、13 `bwrap_net_flag_follows_mode`。
- —。红 `cargo nextest run -p agent-std --features testkit --test box env_bwrap::`。绿 同命令。

### P15-E06

**隔离里的帮手** · 批 1 · 无 kind · M · 6 轮 · 选控 · [原件 L479](../../tasks/p15-1-box.json#L479) · 原批 1

- 设计 [模块 5.1](10-modules.md#L237)，[读](../../tasks/p15-1-box.json#L491) `box-5`、`box-2-2`、`box-17`。E-33、E-37 的 landlock 和替换，E-174 里帮手那一半。E-9 的 __box-put。用真的 openagent 跑一遍。
- 卡约 通过真实帮手启动和写文件，核对信号传递及中断时文件原子性。拒绝 直接覆盖旧文件导致中途终止留下半份内容。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [os_box.rs](../../../crates/agent-cli/src/os_box.rs)。测试 13 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ENV-03、ENV-06。片 fence-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　拆选项时把后面命令自己的参数也当成选项，或把不是 UTF-8 的参数弄坏。用 `put_killed_leaves_old_file` 锁住“两处各断一次，①标准输入只给了一半，改名前强杀帮手 ②改名后、帮手退出前强杀”的实际结果。与 `own_abstract_socket_inside_ok` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 直接覆盖旧文件导致中途终止留下半份内容 仍能过，重开此卡断言与实跑证据。

- 等 P15-E01。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-E07、P15-E08、P15-E14、P15-X06。
- [上游](../../tasks/p15-1-box.json#L551) `landlock`、`用目标程序替换自己，退出码和被信号杀掉都天然原样`、`replace_file` ← P15-G02、`box-helper` ← P15-G02、`OA_CUT` ← P1-X47。直接使用者 P15-E07、P15-E08。
- 写集 owns `crates/agent-std/src/env/os_inside.rs`。edits `crates/agent-cli/src/os_box.rs`。tests `crates/agent-std/tests/box/os_inside.rs`、`crates/agent-cli/tests/box/os_box_helper.rs`。[change](../../tasks/p15-1-box.json#L557) 1 项，[write](../../tasks/p15-1-box.json#L559) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-box.json#L548) 2。[挑战 4](../../tasks/_p15-challenges.json#L185)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-box.json#L561) 1=13、2=1,2,3、3=4、4=5,6,7、5=8,9,10、6=11,12。[点名](../../tasks/p15-1-box.json#L492) 1 `helper_replaces_itself`、2 `helper_passes_signal_death_through`、3 `helper_missing_program_is_reported`、4 `helper_raises_its_own_oom_score`、5 `os_bwrap_abstract_socket_refused`、6 `own_abstract_socket_inside_ok`、7 `af_unix_is_not_blocked`、8 `box_put_writes_atomically`、9 `box_put_error_goes_back_in_one_line`、10 `put_killed_leaves_old_file`、11 `real_program_runs_and_writes`、12 `real_program_bad_calls_are_reported`、13 `helper_main_leaves_other_arguments_alone`。
- linux、macos。红 `cargo nextest run -p agent-std --features testkit --test box os_inside:: && cargo nextest run -p agent-cli --test box os_box_helper::`。绿 同命令。

### P15-E07

**sandbox 环境接起来** · 批 1 · 无 kind · L · 8 轮 · 选控 · [原件 L569](../../tasks/p15-1-box.json#L569) · 原批 1

- 设计 [模块 5.1](10-modules.md#L237)，[读](../../tasks/p15-1-box.json#L581) `box-2-2`、`box-2-4`、`box-3-2`、`box-11`、`box-12-3`。实现 Env。E-9、E-19 到 E-21、E-22 的 session、E-38、E-92、E-160、E-163。第 1 节的表逐行过。SB12 在 sandbox 里也登记。
- 卡约 真实隔离下完成构建，核对私钥不可读、越界写失败、退出无残留。拒绝 探测成功却在正式运行时静默改用宿主。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 30 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) BASE-10、ENV-01、ENV-03、ENV-06。片 fence-1。功能点名 03.1，例名反查 03.1，场景 SB07、SB12。

**只补验收**　原约　已有真实隔离和资源限制要求。建议补入 cases 和对应施工组。与 closed_env_refuses_commands 共用探针，覆盖关闭之后的延迟调用并核真实宿主副作用。理由与反例　只断言错误文字会漏掉已经在本机执行的命令。
**验收差异**　`review_e07_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。允许组在指定目录写标记，关闭组两端均零标记。重开不复用已关闭句柄，能力不足按原条件显式报告。取证 `crates/agent-std/tests/box/os_box_daily.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-E04、P15-E05、P15-E06、P15-E08。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-B23、P15-C11、P15-D11、P15-D30、P15-D43、P15-D44、P15-E14、P15-E16、P15-E17、P15-E18、P15-E20、P15-E28、P15-E29、P15-E30、P15-E34、P15-E36、P15-P12、P15-X06、P15-X42。
- [上游](../../tasks/p15-1-box.json#L710) `with_wrap` ← P15-E03、`command` ← P15-E04、`PS_SCRIPT` ← P15-E04、`args` ← P15-E05、`__box-put` ← P15-E06、`reap` ← P15-E08、`write_held` ← P15-E03、`open_held` ← P15-G02。直接使用者 P15-P12、P15-B12、P15-E29、P15-E20、P15-E34、P15-X03、P15-D03、P15-D30、P15-E27、P15-E36、P15-C11、P15-C45。
- 写集 owns `crates/agent-std/src/env/sandbox.rs`。tests `crates/agent-std/tests/box/os_box_daily.rs`。[change](../../tasks/p15-1-box.json#L718) 0 项，[write](../../tasks/p15-1-box.json#L719) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-box.json#L706) 15、[evidence](../../tasks/p15-1-box.json#L707) 1。[挑战 5](../../tasks/_p15-challenges.json#L186)。外环[主责 / by](goal-outer.md) 0 / 24。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-box.json#L721) 1=1,4,5,8、2=2,28、3=7,6,15,27,22,23、4=9,10,11,12,20,13、5=14,16,17,18,19、6=24,25,30、7=3,26、8=29,21。[点名](../../tasks/p15-1-box.json#L582) 1 `limits_need_container`、2 `main_process_keys_do_not_get_in`、3 `closed_env_refuses_commands`、4 `daily_cargo_build`、5 `cargo_build_with_empty_registry`、6 `os_seatbelt_daily`、7 `os_bwrap_daily`、8 `commit_from_subdir_and_worktree`、9 `private_key_hidden_pub_visible`、10 `cannot_rename_hidden_parent`、11 `hard_link_to_hidden_file_is_refused`、12 `ls_home_has_no_errors`、13 `docker_sock_in_rw_works`、14 `os_seatbelt_open_app_fails`、15 `os_seatbelt_local_server`、16 `os_seatbelt_go_tls`、17 `os_seatbelt_keychain_item_readable_in_balanced`、18 `os_seatbelt_keychain_blocked_in_strict`、19 `strict_https_certificate_check_still_works`、20 `os_bwrap_docker_sock_hidden`、21 `os_bwrap_parent_killed_no_leftover`、22 `os_bwrap_python_multiprocessing`、23 `os_bwrap_nested_userns_ok`、24 `sandbox_write_inside_root`、25 `write_through_swapped_symlink`、26 `reopen_uses_current_config`、27 `command_survives_short_lived_threads`、28 `outside_spec_runs_without_the_box`、29 `sb12_sandbox_stops_in_time`、30 `write_without_a_helper_still_lands`。
- linux、macos。红 `cargo nextest run -p agent-std --features testkit --test box os_box_daily::`。绿 同命令。

### P15-E08

**看门、租约、清理** · 批 1 · 无 kind · L · 7 轮 · 删控复 · [原件 L806](../../tasks/p15-1-box.json#L806) · 原批 1

- 设计 [模块 5.7](10-modules.md#L343)，[读](../../tasks/p15-1-box.json#L818) `box-12-1`、`box-12-2`、`box-12-3`、`box-2-4`、`box-16`。E-100 到 E-105（环境镜像那一句除外），含公开的 reap::{add, remove, stop, give_up}、E-181。真的 openagent __reap。SB12。
- 卡约 双窗口中强停其一，核对孤儿进程和容器被收回且存活租约不受损。拒绝 按目录年龄清扫仍持锁的另一窗口。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 3，例 [os_spawn.rs](../../../crates/agent-std/src/env/os_spawn.rs)。测试 17 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) BASE-20、ENV-09。片 fence-1。功能点名 03.2、03.5，例名反查 03.2、03.5，场景 SB12。

**保留理由**　减掉以后再加的不收、加了两遍的减一次还留着，或一行分两次到就读成两行。用 `os_kill9_host_no_orphans` 锁住“①两样都登记完以后强杀宿主 ②命令刚起、p 那一行刚写进管道时强杀（Windows 上看门进程只管容器，E-104，不等这一行，命令一起来就杀）”的实际结果。与 `chat_session_starts_no_process` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 按目录年龄清扫仍持锁的另一窗口 仍能过，重开此卡断言与实跑证据。

- 等 P15-E03、P15-E06。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-C01、P15-C11、P15-D11、P15-D44、P15-E07、P15-E10、P15-E30、P15-T33、P15-X06、P15-X42。
- [上游](../../tasks/p15-1-box.json#L895) `占住实例的锁文件，进程一死系统自动放开，不用续租`、`spawn_tree`、`KILL_WAIT_MS`、`nix`、`helper_main` ← P15-E06、`Windows 上 give_up 用 taskkill /T /F 杀领头的那棵树`。直接使用者 P15-E07、P15-E30、P15-E10、P15-E17、P15-E31、P15-S08、P15-R20、P15-E21、P15-C01、P15-T33、P15-E37、P15-E25、P15-C11、P15-C28、P15-E26。
- 写集 owns `crates/agent-std/src/env/reap.rs`、`crates/agent-std/src/env/lease.rs`、`crates/agent-std/src/env/cleanup.rs`。edits `crates/agent-std/src/env/os_spawn.rs`、`crates/agent-std/src/env/local.rs`、`crates/agent-std/src/env/local_exec.rs`。tests `crates/agent-std/tests/box/os_reap.rs`、`crates/agent-cli/tests/box/os_reap_cmd.rs`。[change](../../tasks/p15-1-box.json#L902) 3 项，[write](../../tasks/p15-1-box.json#L906) 3 项。
- 整卡附项 [benign](../../tasks/p15-1-box.json#L891) 5、[evidence](../../tasks/p15-1-box.json#L892) 1。[挑战 7](../../tasks/_p15-challenges.json#L187)。外环[主责 / by](goal-outer.md) 0 / 7。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-box.json#L910) 1=14,16、2=2,1、3=8,11,15,17、4=9、5=12,13、6=10、7=3,4,5、8=6,7。[点名](../../tasks/p15-1-box.json#L819) 1 `chat_session_starts_no_process` ✓、2 `lease_file_is_locked_while_alive`、3 `lease_live_instance_untouched`、4 `second_instance_does_not_clean_first`、5 `sweep_cleans_dead_instance`、6 `hung_container_engine_does_not_block_ready`、7 `refused_container_engine_is_waited_for_too`、8 `os_kill9_host_no_orphans`、9 `os_kill9_host_container_removed`、10 `sb12_cancel_and_timeout_within_limit`、11 `pool_process_removed_is_not_killed`、12 `reap_stop_is_gentle_then_hard`、13 `dropped_session_loses_its_processes`、14 `reaper_ignores_garbage_lines`、15 `reaper_restarts_and_reregisters`、16 `real_program_reap_kills_what_was_listed`、17 `reaper_missing_helper_still_runs_commands` ✓。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test box os_reap:: && cargo nextest run -p agent-cli --test box os_reap_cmd::`。绿 同命令。

### P15-E09

**容器引擎的参数** · 批 1 · 无 kind · M · 7 轮 · 选替控 · [原件 L1000](../../tasks/p15-1-box.json#L1000) · 原批 1

- 设计 [模块 5.2](10-modules.md#L265)，[读](../../tasks/p15-1-box.json#L1012) `box-6`、`box-3-1`、`box-3-2`、`box-2-1`。E-40 到 E-44、E-46、E-48。
- 卡约 对照引擎实收参数核对只读挂载、用户映射和限额。拒绝 Docker控制口随上层目录隐式共享。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 14 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ENV-04。片 fence-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　CPU 只留一位小数，或把 1050 写成 1.50、把 2000 写成 2.0。用 `container_sees_only_mounts` 锁住“看挂载。用容器那份 View 解析 /h/notes/a.md（读）、/home/agent/.cache/x（写）、/tmp/a（写、读各一次）、/h/notes/a.md（写）”的实际结果。与 `container_args_without_limits` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 Docker控制口随上层目录隐式共享 仍能过，重开此卡断言与实跑证据。

- 等 P15-E02。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-E10、P15-E16、P15-X06。
- [上游](../../tasks/p15-1-box.json#L1076) `只调命令行。测试里是 PATH 上的假脚本，把收到的参数写进 calls.txt`、`find_program`、`msys_to_windows`、`View` ← P15-E02、`regex`。直接使用者 P15-E10、P15-E11、P15-E16、P15-T33、P15-E37、P15-E25。
- 写集 owns `crates/agent-std/src/env/container_cli.rs`。tests `crates/agent-std/tests/box/os_env_container_cli.rs`。[change](../../tasks/p15-1-box.json#L1082) 0 项，[write](../../tasks/p15-1-box.json#L1083) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-box.json#L1073) 1。[挑战 3](../../tasks/_p15-challenges.json#L188)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-box.json#L1085) 1=1、2=2,3,4,5,13、3=6,9,10、4=7,8、5=11,12、6=14。[点名](../../tasks/p15-1-box.json#L1013) 1 `engine_is_first_usable`、2 `container_args_snapshot`、3 `container_args_without_limits`、4 `limits_are_whole_numbers`、5 `podman_rootless_keeps_user_id`、6 `container_read_only_root`、7 `container_paths_match_host`、8 `container_sees_only_mounts`、9 `container_hides_inside_mount`、10 `container_docker_socket_needs_own_config`、11 `exec_args_keep_values_out`、12 `exec_falls_back_to_sh`、13 `selinux_disables_labels`、14 `image_tag_is_pinned_once`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test box os_env_container_cli::`。绿 同命令。

### P15-E10

**container 环境接起来** · 批 1 · 无 kind · L · 8 轮 · 选替控 · [原件 L1093](../../tasks/p15-1-box.json#L1093) · 原批 1

- 设计 [模块 5.2](10-modules.md#L265)，[读](../../tasks/p15-1-box.json#L1105) `box-6`、`box-2-2`、`box-12-2`、`box-3-2`、`box-2-1`。第一次跑命令才建。E-9 的容器写法、E-45、E-49、E-195 里容器那一份、E-163。起不来的文字。SB14、SB12。
- 卡约 首命令才创建容器，强停重开核对保留目录和会话隔离。拒绝 两个会话复用同一个可写家目录。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 24 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ENV-04、ENV-09。片 fence-1。功能点名 03.3，例名反查 03.3，场景 SB01、SB02、SB03、SB13、SB14。

**只补验收**　原约　容器在首个命令时才创建，目录保留受配置控制。建议补入 cases 和对应施工组。在原首命令和跨会话隔离组加检查，区分保留目录和可重用会话授权。理由与反例　保留磁盘容易被误认作保留运行资格。
**验收差异**　`review_e10_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。首条允许命令前创建数零，之后一次，重开按原规则保留目录。异键隔离，同 keep.key 并发可复制普通文件，链接不跟随、SECRET 与套接字不复制，乙的新增内容不回写甲。取证 `crates/agent-std/tests/box/os_container.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-E08、P15-E09。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-D30、P15-E11、P15-E14、P15-E16、P15-E17、P15-E20、P15-E27、P15-E28、P15-X06。
- [上游](../../tasks/p15-1-box.json#L1210) `run_args` ← P15-E09、`Capture`、`reap` ← P15-E08、`write_held` ← P15-E03、`open_held` ← P15-G02、`tokio`。直接使用者 P15-E11、P15-E15、P15-E28、P15-X03、P15-E22、P15-E27、P15-E37、P15-E25。
- 写集 owns `crates/agent-std/src/env/container.rs`、`crates/agent-std/src/env/far.rs`、`tests/world/engine.py`。tests `crates/agent-std/tests/box/os_container.rs`、`crates/agent-std/tests/box/container_fake.rs`。[change](../../tasks/p15-1-box.json#L1217) 0 项，[write](../../tasks/p15-1-box.json#L1218) 3 项。
- 整卡附项 [benign](../../tasks/p15-1-box.json#L1206) 3、[evidence](../../tasks/p15-1-box.json#L1207) 3。[挑战 6](../../tasks/_p15-challenges.json#L189)。外环[主责 / by](goal-outer.md) 0 / 11。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-box.json#L1222) 1=1,18、2=19、3=2,3,24,20,21,22、4=4,5,6,7、5=8,9,10、6=12,23,11、7=13,14,15,16,17。[点名](../../tasks/p15-1-box.json#L1106) 1 `container_starts_on_first_command`、2 `os_container_git_and_build`、3 `os_container_files_owned_by_user`、4 `os_container_server_survives_timeout`、5 `container_stuck_command_recreates`、6 `container_gone_is_recreated`、7 `os_container_podman_lifecycle`、8 `os_container_file_tools`、9 `container_put_interrupted_keeps_old`、10 `container_write_outside_goes_to_host`、11 `os_container_killed_host_is_cleaned`、12 `container_close_order`、13 `kept_home_comes_back`、14 `second_session_gets_its_own_copy_of_the_home`、15 `kept_home_survives_a_killed_host`、16 `home_nobody_opened_is_cleaned`、17 `bad_keep_key_is_refused`、18 `container_list_net_refused`、19 `sb14_container_start_errors`、20 `sb01_undeclared_is_unreadable_in_container`、21 `sb02_writes_stay_in_mounts`、22 `sb03_two_containers_are_apart`、23 `sb13_revoked_mount_is_gone`、24 `files_are_the_same_on_both_sides`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test box os_container:: container_fake::`。绿 同命令。

### P15-E11

**容器限额和归因** · 批 1 · 无 kind · S · 20 轮 · 选替控 · [原件 L1231](../../tasks/p15-1-box.json#L1231) · 原批 1

- 设计 [模块 5.2](10-modules.md#L265)，[读](../../tasks/p15-1-box.json#L1243) `box-6`、`box-18`。E-47。SB07 到 SB10。
- 卡约 触发资源上限后用系统记录核对归因及改正提示。拒绝 仅凭退出码一律报告内存耗尽。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 8 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ENV-04。片 fence-1。功能点名 —，例名反查 —，场景 SB07、SB08、SB09、SB10。

**保留理由**　拿次数的总数而不是涨了多少来判，或命令成功了也说它被杀。用 `sb08_limits_survive_restart_of_host` 锁住“①命令因为内存被杀、exec 还没返回时强杀宿主 ②exec 返回后强杀。各自重开会话，跑 echo ok”的实际结果。与 `exit_137_without_oom_is_not_blamed` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 仅凭退出码一律报告内存耗尽 仍能过，重开此卡断言与实跑证据。

- 等 P15-E03、P15-E10。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-E20、P15-E34、P15-X06。
- [上游](../../tasks/p15-1-box.json#L1283) `ContainerEnv` ← P15-E10、`run_args` ← P15-E09、`add_line` ← P15-E03、`内核自己记的次数，看它涨没涨，不去猜`、`tokio`。直接使用者 P15-E34、P15-X04。
- 写集 owns `crates/agent-std/src/env/limits.rs`。edits `crates/agent-std/src/env/container.rs`。tests `crates/agent-std/tests/box/os_container_limits.rs`。[change](../../tasks/p15-1-box.json#L1289) 1 项，[write](../../tasks/p15-1-box.json#L1291) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-box.json#L1280) 2。[挑战 4](../../tasks/_p15-challenges.json#L190)。外环[主责 / by](goal-outer.md) 0 / 3。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-box.json#L1293) 1=1,2,3、2=4、3=6、4=5,8、5=7。[点名](../../tasks/p15-1-box.json#L1244) 1 `os_container_oom_named`、2 `exit_137_without_oom_is_not_blamed` ✓、3 `child_killed_inside_a_build_is_named`、4 `sb10_process_limit_named`、5 `os_container_disk_limit_named`、6 `sb07_cpu_limit_is_recorded`、7 `sb08_limits_survive_restart_of_host`、8 `sb09_no_limits_no_measuring` ✓。
- linux。红 `cargo nextest run -p agent-std --features testkit --test box os_container_limits::`。绿 同命令。

### P15-E12

**主程序上网的检查** · 批 1 · 无 kind · M · 9 轮 · 选控 · [原件 L1300](../../tasks/p15-1-box.json#L1300) · 原批 1

- 设计 [模块 5.4](10-modules.md#L295)，[读](../../tasks/p15-1-box.json#L1312) `box-16`、`box-8-1`。第 16 节，含 E-236。base.md B-293 的 upstream，模型请求也用它。
- 卡约 网页逐跳核对目标地址和实际连接，允许指定开发服务且拒绝后台控制口。拒绝 仅审查初始网址而跳过重定向目标。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [http.rs](../../../crates/agent-std/src/provider/http.rs)。测试 18 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ENV-13。片 fence-1。功能点名 03.4，例名反查 03.4，场景 SB05。

**保留理由**　网段的头尾差一格，用例只问了每段里的一两个地址。用 `guard_v4_mapped_v6` 锁住“问 addr_class。再抓 http://&#91;::ffff:169.254.169.254&#93;/”的实际结果。与 `guard_public_ok` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 仅审查初始网址而跳过重定向目标 仍能过，重开此卡断言与实跑证据。

- 等 —。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-B12、P15-B41、P15-C03、P15-E13、P15-S06、P15-S44、P15-T08、P15-X06。
- [上游](../../tasks/p15-1-box.json#L1392) `reqwest`、`Dirs` ← P15-G02、`IPv6 里包着 IPv4 的先还原，再按网段比`、`reqwest`、`Blocked` ← P15-G02。直接使用者 P15-B12、P15-E13、P15-S06、P15-S44、P15-P26、P15-B41、P15-C03、P15-C04、P15-C06、P15-C08、P15-C52、P15-T08、P15-V10、P15-S12。
- 写集 owns `crates/agent-std/src/net/guard.rs`。edits `crates/agent-std/src/provider/http.rs`。tests `crates/agent-std/tests/box/net_guard.rs`。[change](../../tasks/p15-1-box.json#L1398) 1 项，[write](../../tasks/p15-1-box.json#L1400) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-box.json#L1388) 6、[evidence](../../tasks/p15-1-box.json#L1389) 1。[挑战 4](../../tasks/_p15-challenges.json#L191)。外环[主责 / by](goal-outer.md) 0 / 4。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-box.json#L1402) 1=3,4、2=1,6,10,11、3=5,7,13,12、4=8,9、5=14,15,16、6=17,2、7=18。[点名](../../tasks/p15-1-box.json#L1313) 1 `guard_public_ok`、2 `only_the_net_module_builds_a_client` ✓、3 `addr_class_table`、4 `guard_v4_mapped_v6`、5 `guard_redirect_to_metadata`、6 `guard_dns_mixed_answers`、7 `guard_dns_changes_between_hops`、8 `guard_own_dev_server_ok`、9 `guard_own_port_never_opens`、10 `guard_fake_ip_ok`、11 `guard_configured_intranet_ok`、12 `guard_metadata_ok_when_listed`、13 `guard_scheme_and_redirect_limit`、14 `guard_with_system_proxy`、15 `written_proxy_wins_over_the_terminal`、16 `local_and_listed_hosts_go_straight`、17 `rules_of_reads_config_and_gateway_json`、18 `each_server_has_its_own_clock`。
- —。红 `cargo nextest run -p agent-std --features testkit --test box net_guard::`。绿 同命令。

### P15-E13

**名单代理** · 批 1 · 无 kind · L · 17 轮 · 选控 · [原件 L1411](../../tasks/p15-1-box.json#L1411) · 原批 1

- 设计 [模块 5.4](10-modules.md#L295)，[读](../../tasks/p15-1-box.json#L1423) `box-8-1`、`box-16`。E-60 到 E-63、E-65。
- 卡约 名单代理按解析结果建立连接，核对域名、端口和拒绝记录。拒绝 批准后重新解析使用不同目的地址。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [os_spawn.rs](../../../crates/agent-std/src/env/os_spawn.rs)。测试 16 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ENV-07。片 fence-1。功能点名 03.4，例名反查 03.4，场景 SB05。

**保留理由**　比名单时用“以它结尾”，或端口、末尾的点只在用例那几格里对。用 `proxy_wildcard_not_apex` 锁住“CONNECT crates.io:443，再 CONNECT static.crates.io:443。另起一个名单为空的代理，连任意主机”的实际结果。与 `proxy_fake_ip_range_ok` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 批准后重新解析使用不同目的地址 仍能过，重开此卡断言与实跑证据。

- 等 P15-E12。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-E14、P15-X06。
- [上游](../../tasks/p15-1-box.json#L1495) `addr_class` ← P15-E12、`rustls`、`subtle`、`tokio`、`getrandom`、`base64`。直接使用者 P15-E14、P15-E15、P15-X03、P15-B49。
- 写集 owns `crates/agent-std/src/env/proxy.rs`。edits `crates/agent-std/src/env/os_spawn.rs`。tests `crates/agent-std/tests/box/env_proxy.rs`。[change](../../tasks/p15-1-box.json#L1502) 1 项，[write](../../tasks/p15-1-box.json#L1504) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-box.json#L1492) 2。[挑战 4](../../tasks/_p15-challenges.json#L192)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-box.json#L1506) 1=2、2=1,3,4,13、3=5,6、4=9,10,16、5=8,7、6=11,12、7=14,15。[点名](../../tasks/p15-1-box.json#L1424) 1 `proxy_allows_listed_host`、2 `proxy_list_matching_table`、3 `proxy_wildcard_not_apex`、4 `proxy_no_password_407`、5 `proxy_rebinding`、6 `proxy_v6_wrapped_metadata_refused`、7 `proxy_plain_http_403`、8 `proxy_denied_line`、9 `proxy_sni_mismatch_closed`、10 `proxy_non_tls_needs_port`、11 `proxy_header_limits`、12 `proxy_queues_over_256`、13 `proxy_fake_ip_range_ok`、14 `proxy_uses_your_http_proxy`、15 `proxy_env_for_commands`、16 `proxy_tls_without_name_ok_when_explicit`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test box env_proxy::`。绿 同命令。

### P15-E14

**名单接进隔离，能收紧** · 批 1 · 无 kind · M · 19 轮 · 选控 · [原件 L1515](../../tasks/p15-1-box.json#L1515) · 原批 1

- 设计 [模块 5.4](10-modules.md#L295)，[读](../../tasks/p15-1-box.json#L1527) `box-5`、`box-8-1`、`box-8-2`、`box-3-2`、`box-18`。E-37 的转发、E-64、E-66、E-68。SB04、SB05。E-185。
- 卡约 两个隔离会话分别收紧出口，核对后续命令及代理退出后实际请求数。拒绝 代理不可用时回退直连。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 18 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ENV-07。片 fence-1。功能点名 —，例名反查 —，场景 SB04、SB05、SB15、SB17。

**保留理由**　子集只比主机名不看端口，或通配和准确的混着写时收宽了。用 `reopen_after_narrow` 锁住“①收紧写进日志前强杀（这时还没调 narrow）②日志落盘后、调 narrow 前强杀 ③narrow 返回后、下一条命令前强杀。各自仍给 want.net = Open 重造，日志里有收紧就照它调一次 narrow，然后跑命令”的实际结果。与 `careful_local_test_server_ok` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 代理不可用时回退直连 仍能过，重开此卡断言与实跑证据。

- 等 P15-E06、P15-E07、P15-E10、P15-E13、P15-E16。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-B49、P15-D30、P15-E15、P15-E17、P15-E27、P15-E34、P15-P12、P15-P14、P15-P24、P15-X06。
- [上游](../../tasks/p15-1-box.json#L1608) `Proxy` ← P15-E13、`args` ← P15-E05、`rules` ← P15-E04、`EnvProbe` ← P15-E16、`macOS 上读系统代理开着哪些端口`、`tokio`。直接使用者 P15-E15、P15-E17、P15-E34、P15-P14、P15-P24、P15-P26、P15-B49、P15-B51、P15-C46。
- 写集 edits `crates/agent-std/src/env/sandbox.rs`、`crates/agent-std/src/env/os_inside.rs`、`crates/agent-std/src/env/container.rs`、`crates/agent-std/tests/box/os_container.rs`、`crates/agent-std/src/env/proxy.rs`、`crates/agent-std/src/env/probe.rs`。tests `crates/agent-std/tests/box/os_box_net.rs`。[change](../../tasks/p15-1-box.json#L1615) 6 项，[write](../../tasks/p15-1-box.json#L1622) 0 项。
- 整卡附项 [benign](../../tasks/p15-1-box.json#L1604) 4、[evidence](../../tasks/p15-1-box.json#L1605) 1。[挑战 5](../../tasks/_p15-challenges.json#L193)。外环[主责 / by](goal-outer.md) 0 / 12。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-box.json#L1623) 1=13、2=2,4,5,16、3=3,6、4=7,8、5=10,11,9、6=17、7=18、8=12,1,14,15。[点名](../../tasks/p15-1-box.json#L1528) 1 `sb04_no_network_zero_requests` ✓、2 `sb05_list_and_redirects`、3 `hosts_open_only_this_command`、4 `careful_local_test_server_ok`、5 `careful_same_command_server_ok`、6 `other_command_server_on_linux_is_said`、7 `narrow_applies_next_command`、8 `narrow_cannot_widen`、9 `reopen_after_narrow`、10 `container_narrow_disconnects`、11 `os_container_narrow_really_cuts_the_net`、12 `proxy_gone_command_fails_closed`、13 `forwarder_keeps_exit_code`、14 `os_bwrap_dns_works` ✓、15 `git_ssh_via_agent_ok` ✓、16 `sb17_parallel_sessions_do_not_mix`、17 `one_command_can_be_cut_off_the_net`、18 `os_system_proxy_ports_are_read`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test box os_box_net:: os_container::`。绿 同命令。

### P15-E15

**带钥匙的转发口** · 批 1 · 无 kind · M · 21 轮 · 选控 · [原件 L1634](../../tasks/p15-1-box.json#L1634) · 原批 1

- 设计 [模块 5.4](10-modules.md#L295)，[读](../../tasks/p15-1-box.json#L1646) `box-9`、`box-5`、`base-8`、`act-7`。第 9 节，含 ExecSpec.secrets。SB06。E-182。
- 卡约 两个会话经密钥转发口分别访问指定服务，核对凭证隔离与撤销时点。拒绝 转发器接受另一会话口令或将真值留给普通子进程。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 2，例 [local_exec.rs](../../../crates/agent-std/src/env/local_exec.rs)。测试 19 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ENV-07。片 fence-1。功能点名 03.4，例名反查 03.4，场景 SB06。

**保留理由**　用通常的网址拼接，路径以 // 开头就换了主机，真钥匙发给别人。用 `key_source_removed_next_call_fails` 锁住“删掉那个密钥文件，①下一次请求 ②强杀宿主、重开后再请求”的实际结果。与 `same_project_asks_nothing` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 转发器接受另一会话口令或将真值留给普通子进程 仍能过，重开此卡断言与实跑证据。

- 等 P15-E14。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-C32、P15-C40、P15-E17、P15-E36、P15-X06。
- [上游](../../tasks/p15-1-box.json#L1731) `Secrets`、`reqwest`、`subtle`、`--forward` ← P15-E14、`Door` ← P15-E13、`ContainerEnv` ← P15-E10。直接使用者 P15-E36、P15-C32、P15-C40。
- 写集 owns `crates/agent-std/src/env/keys.rs`。edits `crates/agent-std/src/env/local_exec.rs`、`crates/agent-std/src/env/sandbox.rs`、`crates/agent-std/src/env/bwrap.rs`、`crates/agent-std/src/env/container.rs`、`crates/agent-std/tests/box/os_container.rs`、`crates/agent-std/src/env/local.rs`。tests `crates/agent-std/tests/box/os_env_keys.rs`。[change](../../tasks/p15-1-box.json#L1738) 6 项，[write](../../tasks/p15-1-box.json#L1745) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-box.json#L1727) 2、[evidence](../../tasks/p15-1-box.json#L1728) 1。[挑战 5](../../tasks/_p15-challenges.json#L194)。外环[主责 / by](goal-outer.md) 0 / 3。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-box.json#L1747) 1=1,4,3、2=2,7,5,6、3=8、4=9,18,13,12,19、5=10,11、6=15、7=16,17、8=14。[点名](../../tasks/p15-1-box.json#L1647) 1 `key_route_adds_header`、2 `key_route_streams_body`、3 `key_not_in_child_env`、4 `key_other_session_token_401`、5 `key_target_must_be_https`、6 `relay_trusts_the_certificate_file_you_set`、7 `key_redirect_not_followed`、8 `key_source_removed_next_call_fails`、9 `exec_secret_only_for_one_command`、10 `other_project_gets_a_stand_in`、11 `stand_in_works_in_any_header`、12 `same_project_asks_nothing`、13 `session_secret_env_is_recorded`、14 `sb06_key_never_leaks`、15 `key_route_works_when_network_off`、16 `key_route_in_container`、17 `os_container_key_route_reaches_host`、18 `child_secret_taken_at_spawn`、19 `two_sessions_two_keys`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test box os_env_keys:: os_container::`。绿 同命令。

### P15-E16

**探测** · 批 1 · 无 kind · L · 9 轮 · 选控复 · [原件 L1757](../../tasks/p15-1-box.json#L1757) · 原批 1

- 设计 [模块 5.5](10-modules.md#L315)，[读](../../tasks/p15-1-box.json#L1769) `box-13`、`box-12-3`、`box-7`、`box-2-3`。第 13 节，含 EnvProbe、E-203 的两个函数。
- 卡约 诊断与正式运行使用相同隔离参数，核对实际可用性和缺项提示。拒绝 看到程序文件存在就宣称可用。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [local.rs](../../../crates/agent-std/src/env/local.rs)。测试 26 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ENV-02。片 fence-1。功能点名 03.2，例名反查 03.2，场景 —。

**保留理由**　只认用例里那几个系统名，带引号的、从别家改来的系统给错装包命令。用 `backend_gone_refuses_restore` 锁住“按原来的环境名重造”的实际结果。与 `proc_mount_refused_is_retried_without_it` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 看到程序文件存在就宣称可用 仍能过，重开此卡断言与实跑证据。

- 等 P15-E04、P15-E05、P15-E07、P15-E09、P15-E10。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-E14、P15-E29、P15-E34、P15-E37、P15-P06、P15-S07、P15-X06。
- [上游](../../tasks/p15-1-box.json#L1882) `args` ← P15-E05、`start_error` ← P15-E04、`find` ← P15-E09、`tokio`、`挑 apt、dnf、pacman、apk 哪一条。都不认识就只说包名`。直接使用者 P15-P06、P15-B12、P15-E29、P15-E14、P15-E34、P15-S07、P15-E38。
- 写集 owns `crates/agent-std/src/env/probe.rs`。edits `crates/agent-std/src/env/sandbox.rs`、`crates/agent-std/src/env/container.rs`、`crates/agent-std/src/env/local.rs`。tests `crates/agent-std/tests/box/os_box_probe.rs`。[change](../../tasks/p15-1-box.json#L1888) 3 项，[write](../../tasks/p15-1-box.json#L1892) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-box.json#L1878) 7、[evidence](../../tasks/p15-1-box.json#L1879) 1。[挑战 4](../../tasks/_p15-challenges.json#L195)。外环[主责 / by](goal-outer.md) 0 / 11。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-box.json#L1894) 1=1,4,14,11、2=2,7,3,8,9,10、3=5,6、4=13、5=16,17,15、6=12,18,23,24,25,19,26、7=20、8=21,22。[点名](../../tasks/p15-1-box.json#L1770) 1 `probe_ok_reports_caps`、2 `probe_runs_it_not_just_looks`、3 `distro_bwrap_profile_is_not_duplicated`、4 `probe_uses_the_same_arguments_as_a_run`、5 `proc_mount_refused_is_retried_without_it`、6 `nested_sandbox_refused_is_noted`、7 `probe_missing_bwrap_names_package`、8 `probe_other_rows`、9 `probe_inside_a_container_says_so`、10 `bwrap_that_works_in_a_container_is_used`、11 `probe_stronger_isolation_line`、12 `sandbox_unavailable_names_fix`、13 `probe_one_slow_item_is_named`、14 `probe_old_bwrap_still_ok`、15 `docker_installed_later_is_seen`、16 `probe_is_shared_and_sync_reads_do_not_probe`、17 `balanced_chat_never_asks_docker`、18 `all_are_probed_when_none_works`、19 `flow_with_env_local_runs_local` ✓、20 `note_is_short_and_says_whats_missing`、21 `readable_logins_are_listed`、22 `cloud_machine_is_told`、23 `backend_gone_refuses_restore`、24 `engine_gone_midway_is_lost_not_failed`、25 `failing_command_with_a_live_engine_is_left_alone`、26 `windows_containers_are_not_usable`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test box os_box_probe::`。绿 同命令。

### P15-E17

**一次性准备、查依赖** · 批 1 · 无 kind · L · 22 轮 · 选控复 · [原件 L1905](../../tasks/p15-1-box.json#L1905) · 原批 1

- 设计 [模块 5.5](10-modules.md#L315)，[读](../../tasks/p15-1-box.json#L1917) `box-15`、`box-11`、`box-6`、`box-12-1`。E-140 到 E-143、E-94，E-101 里环境镜像那一句。容器那一半是起好以后在里面跑。
- 卡约 双会话争用准备锁时只执行一次，失败后可重试且准备权限不扩大。拒绝 准备未完成就写成功标记并放行等待者。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [local.rs](../../../crates/agent-std/src/env/local.rs)。测试 21 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ENV-14、TOOL-04。片 copies-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　哈希是把内容首尾相接算的，或锁文件只抄了用例碰到的那两个。用 `setup_killed_midway_reruns` 锁住“①第 2 步跑完、标记写进去前强杀宿主 ②标记写进去后强杀。各自重开跑一条命令”的实际结果。与 `lockfile_change_reruns_setup` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 准备未完成就写成功标记并放行等待者 仍能过，重开此卡断言与实跑证据。

- 等 P15-E07、P15-E10、P15-E14、P15-E15、P15-P01。隐式等 P15-G01、P15-G02、P15-G03、P15-G04、P15-X32。解锁 P15-E18、P15-X06。
- [上游](../../tasks/p15-1-box.json#L2010) `sweep` ← P15-E08、`Proxy` ← P15-E14、`permissions` ← P15-P01、`rename_replace`、`sha2`、`两个会话同时来，只有一个在做`、`容器那种做成镜像，引擎自己会存`。直接使用者 P15-E18。
- 写集 owns `crates/agent-std/src/env/prepare.rs`。edits `crates/agent-std/src/env/cleanup.rs`、`crates/agent-std/src/env/local.rs`、`crates/agent-std/src/env/sandbox.rs`、`crates/agent-std/src/env/container.rs`。tests `crates/agent-std/tests/box/os_env_prepare.rs`。[change](../../tasks/p15-1-box.json#L2018) 4 项，[write](../../tasks/p15-1-box.json#L2023) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-box.json#L2006) 5、[evidence](../../tasks/p15-1-box.json#L2007) 1。[挑战 4](../../tasks/_p15-challenges.json#L196)。外环[主责 / by](goal-outer.md) 0 / 4。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-box.json#L2025) 1=1,2,6,7、2=3,5,20,21、3=4、4=12、5=8,9,19,17,18、6=10,11,16、7=14,15、8=13。[点名](../../tasks/p15-1-box.json#L1918) 1 `setup_runs_once`、2 `setup_two_sessions_wait_for_one`、3 `setup_failure_shows_step_and_tail`、4 `setup_killed_midway_reruns`、5 `setup_thirty_minutes_limit`、6 `lockfile_change_reruns_setup`、7 `no_setup_no_delay` ✓、8 `setup_gets_no_more_network_than_the_session`、9 `changed_lockfile_does_not_open_the_network`、10 `container_setup_builds_an_image`、11 `container_setup_failure_is_reported`、12 `missing_program_named`、13 `image_used_last_week_is_kept`、14 `offline_container_builds_only_your_own_setup`、15 `container_setup_runs_in_the_project`、16 `container_setup_needs_both_marks`、17 `setup_never_gets_the_real_secret`、18 `setup_can_use_a_key_route`、19 `offline_container_setup_says_where_downloads_go`、20 `read_only_session_goes_on_without_setup`、21 `setup_waits_for_the_same_yes_without_a_sandbox`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test box os_env_prepare::`。绿 同命令。

### P15-E18

**建副本和丢弃** · 批 1 · 无 kind · L · 23 轮 · 组控复 · [原件 L2036](../../tasks/p15-1-box.json#L2036) · 原批 1

- 设计 [模块 5.6](10-modules.md#L329)，[读](../../tasks/p15-1-box.json#L2048) `box-14-1`、`box-14-2`、`box-14-4`、`runner-5`、`act-4`。E-120 到 E-123、E-129、E-131、E-167、E-177。
- 卡约 从指定起点建副本，核对未提交内容、未交文件及导出边界。拒绝 只取已提交版本导致用户修改丢失。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [os_spawn.rs](../../../crates/agent-std/src/env/os_spawn.rs)。测试 16 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ENV-08、ENV-10。片 copies-1。功能点名 03.5，例名反查 03.5，场景 SB16。

**保留理由**　自己认 .gitignore，跟踪了又被忽略的丢了，! 放回来的没带。用 `open_killed_midway_rebuilds` 锁住“①文件铺完、base.jsonl 改名前强杀 ②改名后强杀。各自再 open 一次”的实际结果。与 `uncommitted_changes_in_copy` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 只取已提交版本导致用户修改丢失 仍能过，重开此卡断言与实跑证据。

- 等 P15-E07、P15-E17、P15-P08。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-E19、P15-R36、P15-V06、P15-X06。
- [上游](../../tasks/p15-1-box.json#L2120) `副本的历史用 git clone 建，在隔离里跑，主程序自己不跑`、`ignore`、`checkout` ← P15-P08、`resolve` ← P15-E02、`work/setup` ← P15-E17、`copy_held` ← P15-G02、`带依赖目录时用 cp -Rc、cp -a --reflink=always`。直接使用者 P15-E19、P15-R36、P15-R39、P15-V06、P15-N20。
- 写集 owns `crates/agent-std/src/env/workspace.rs`。edits `crates/agent-std/src/env/os_spawn.rs`。tests `crates/agent-std/tests/box/os_env_workspace.rs`。[change](../../tasks/p15-1-box.json#L2128) 1 项，[write](../../tasks/p15-1-box.json#L2130) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-box.json#L2117) 4。[挑战 4](../../tasks/_p15-challenges.json#L197)。外环[主责 / by](goal-outer.md) 0 / 4。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-box.json#L2132) 1=2、2=3、3=1,16、4=8,9、5=10,11、6=4,5,6、7=7、8=13,14,15,12。[点名](../../tasks/p15-1-box.json#L2049) 1 `uncommitted_changes_in_copy`、2 `open_makes_input_and_work_folder`、3 `copy_without_git_works`、4 `copy_dirs_only_when_cow`、5 `reflink_copy_on_a_real_btrfs`、6 `setup_still_runs_after_copy`、7 `slow_setup_gets_one_tip`、8 `copy_manifest_is_complete`、9 `open_killed_midway_rebuilds`、10 `open_at_savepoint_has_old_content`、11 `open_at_missing_savepoint_says_so`、12 `main_program_never_runs_git_in_copy`、13 `undeclared_file_listed`、14 `export_refuses_outside_link`、15 `sb16_export_keeps_labels_and_stays_inside`、16 `copy_pushes_to_the_real_remote`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test box os_env_workspace::`。绿 同命令。

### P15-E19

**合并** · 批 1 · 无 kind · M · 25 轮 · 组控复 · [原件 L2143](../../tasks/p15-1-box.json#L2143) · 原批 1

- 设计 [模块 5.6](10-modules.md#L329)，[读](../../tasks/p15-1-box.json#L2155) `box-14-3`、`box-14-4`、`runner-5`、`act-4`。E-124 到 E-128，每一步断电。E-122 的 git merge-file。
- 卡约 两副本与用户并发编辑后检查合并结果，冲突时项目零改动。拒绝 先写无冲突文件再报告其余冲突。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 16 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ENV-08、ENV-10。片 copies-1。功能点名 03.5，例名反查 03.5，场景 —。

**保留理由**　三份比较的表填错一格，两边都删、只改权限、两边加了同名的，用例没碰到。用 `merge_crash_at_every_step` 锁住“在每一步之前和之后各强杀一次，重来再调一次 merge。第二次里再强杀一次，第三次跑完”的实际结果。与 `merge_same_file_different_lines` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 先写无冲突文件再报告其余冲突 仍能过，重开此卡断言与实跑证据。

- 等 P15-E18、P15-P08。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-R36、P15-X06。
- [上游](../../tasks/p15-1-box.json#L2226) `三方文本合并不自己写。在空的临时目录里跑，碰不到两边的仓库`、`workspace` ← P15-E18、`take` ← P15-P08、`replace_file` ← P15-G02、`一个项目同时只有一个合并`、`resolve` ← P15-E02、`globset`。直接使用者 P15-R36。
- 写集 owns `crates/agent-std/src/env/merge.rs`。tests `crates/agent-std/tests/box/os_env_merge.rs`。[change](../../tasks/p15-1-box.json#L2234) 0 项，[write](../../tasks/p15-1-box.json#L2235) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-box.json#L2223) 4。[挑战 3](../../tasks/_p15-challenges.json#L198)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-box.json#L2237) 1=1,8,9、2=16、3=2,4,3、4=5,7,6、5=10、6=13,14、7=15、8=11,12。[点名](../../tasks/p15-1-box.json#L2156) 1 `merge_two_writers_different_files`、2 `merge_same_file_different_lines`、3 `host_never_runs_git_in_workspace`、4 `merge_finds_base_in_git_head`、5 `merge_conflict_writes_nothing`、6 `merge_after_conflict_is_fixed`、7 `merge_other_conflict_kinds`、8 `merge_unchanged_or_equal_is_skipped`、9 `merge_skips_ignored_new_files`、10 `user_edit_during_run_kept`、11 `merge_crash_at_every_step`、12 `conflict_marking_crash_is_safe`、13 `undeclared_writes_are_not_merged`、14 `large_new_file_is_said_once`、15 `one_merge_at_a_time`、16 `merge_keeps_mode_and_removes_only_its_files`。
- —。红 `cargo nextest run -p agent-std --features testkit --test box os_env_merge::`。绿 同命令。

### P15-E20

**跑到外面、写到外面、提示** · 批 1 · 无 kind · L · 21 轮 · 删控复 · [原件 L2247](../../tasks/p15-1-box.json#L2247) · 原批 1

- 设计 [模块 5.7](10-modules.md#L343)，[读](../../tasks/p15-1-box.json#L2259) `box-11`、`box-2-2`、`box-2-5`、`act-5-1`、`tools-1`。E-90、E-91、hosts 参数。write、edit 查 outside_ok 再调 E-163，登记时把 Act 交给它们。照 notes 写 limit、secret_env、leak 三种记录。起命令前把 act.folders(&lt;会话&gt;) 放进 ExecSpec.rw（E-186）。EnvError::Lost 记成结果不明（E-223）。
- 卡约 批准越界写后重新核对目标和实际文件，替换路径时拒绝执行。拒绝 始终沿用批准时的旧路径判断。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 4，例 [bash.rs](../../../crates/agent-std/src/tools/bash.rs)。测试 25 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ENV-02、TOOL-04、ENV-12。片 copies-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　几种提示各数各的 3 次，或该换一句的时候两句都印了。用 `write_outside_killed_keeps_old_file` 锁住“①改名前强杀宿主 ②改名后、结果落盘前强杀。重开会话”的实际结果。与 `bash_old_args_unchanged` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 始终沿用批准时的旧路径判断 仍能过，重开此卡断言与实跑证据。

- 等 P15-B11、P15-E03、P15-E07、P15-E10、P15-E11、P15-P22。隐式等 P15-G01、P15-G02、P15-G03、P15-G04、P15-X32。解锁 P15-D43、P15-E31、P15-P11、P15-P12、P15-P24、P15-X06。
- [上游](../../tasks/p15-1-box.json#L2368) `with_status`、`outside_ok` ← P15-P22、`write_outside` ← P15-E03、`SandboxEnv` ← P15-E07、`Seen` ← P15-T01。非前置引用 P15-T01 写以前比内容、排队已经有了，这里只换最后写到哪。直接使用者 P15-P11、P15-E31、P15-E32。
- 写集 edits `crates/agent-std/src/tools/bash.rs`、`crates/agent-std/src/tools/write.rs`、`crates/agent-std/src/tools/edit.rs`、`crates/agent-std/src/registration.rs`。tests `crates/agent-std/tests/box/os_tools_bash_box.rs`。[change](../../tasks/p15-1-box.json#L2374) 5 项，[write](../../tasks/p15-1-box.json#L2380) 0 项。
- 整卡附项 [benign](../../tasks/p15-1-box.json#L2364) 8、[evidence](../../tasks/p15-1-box.json#L2365) 1。[挑战 7](../../tasks/_p15-challenges.json#L199)。外环[主责 / by](goal-outer.md) 0 / 15。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-box.json#L2381) 1=3,4,1,2,11、2=6,10,5,9、3=24、4=19,20,25、5=7,8,23、6=13,16,17,15,14、7=21,22。组外 12、18。[点名](../../tasks/p15-1-box.json#L2260) 1 `bash_old_args_unchanged` ✓、2 `bash_outside_runs_on_host`、3 `bash_new_args_are_checked`、4 `bash_hosts_reach_the_env`、5 `daily_brew_blocked_with_way`、6 `bash_hint_after_eperm`、7 `notes_from_the_environment_reach_the_log`、8 `lost_connection_is_unknown_not_failed`、9 `bash_hint_not_on_plain_test_failure` ✓、10 `bash_hint_when_no_ssh_agent`、11 `session_id_in_every_env`、12 `custom_cargo_home_works` ✓、13 `approved_write_outside_lands`、14 `write_outside_killed_keeps_old_file`、15 `write_outside_needs_ok` ✓、16 `outside_path_swapped_after_yes`、17 `outside_can_edit_project_config`、18 `no_workspace_table_same_as_before` ✓、19 `hidden_docker_and_aws_are_not_called_broken`、20 `no_hint_when_nothing_is_hidden` ✓、21 `folders_you_allowed_go_with_every_command`、22 `outside_is_no_longer_needed_is_said`、23 `container_limits_are_named_on_every_system`、24 `script_without_a_login_says_which_folder_is_hidden`、25 `hidden_processes_are_not_called_broken`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test box os_tools_bash_box::`。绿 同命令。

### P15-E28

**中途再藏几个路径** · 批 1 · 无 kind · M · 23 轮 · 选控 · [原件 L2391](../../tasks/p15-1-box.json#L2391) · 原批 1

- 设计 [模块 5.1](10-modules.md#L237)，[读](../../tasks/p15-1-box.json#L2403) `box-3-2`、`box-6`、`box-8-2`、`act-6`。E-164、E-14 里每次重读 withdrawn。
- 卡约 撤回挂载后下条命令及重开会话均无法读取材料。拒绝 仅更新工具清单而不收紧运行中的容器。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [local.rs](../../../crates/agent-std/src/env/local.rs)。测试 12 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ENV-06、ENV-07。片 copies-1。功能点名 —，例名反查 —，场景 SB15。

**保留理由**　换上新的 withdrawn 时把 hide 过的也冲掉，或坏了以后退回空名单。用 `reopen_keeps_withdrawn_hidden` 锁住“① withdrawn 落盘后、调 hide 前强杀 ② hide 返回后强杀。各自重开跑 cat &lt;假家&gt;/m/a.pdf（Windows 上换成 resolve 读它）”的实际结果。与 `hide_unrelated_path_changes_nothing` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 仅更新工具清单而不收紧运行中的容器 仍能过，重开此卡断言与实跑证据。

- 等 P15-E07、P15-E10。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-D30、P15-D43、P15-E21、P15-X06。
- [上游](../../tasks/p15-1-box.json#L2459) `View` ← P15-E02、`grants.toml.last` ← P15-P04、`toml`、`ContainerEnv` ← P15-E10。非前置引用 P15-P04 上次读得懂的那份授权文件，刚启动时垫底。直接使用者 P15-P15、P15-E21。
- 写集 edits `crates/agent-std/src/env/view.rs`、`crates/agent-std/src/env/local.rs`、`crates/agent-std/src/env/sandbox.rs`、`crates/agent-std/src/env/container.rs`。tests `crates/agent-std/tests/box/os_box_hide.rs`、`crates/agent-std/tests/box/os_container_hide.rs`。[change](../../tasks/p15-1-box.json#L2464) 4 项，[write](../../tasks/p15-1-box.json#L2469) 0 项。
- 整卡附项 [benign](../../tasks/p15-1-box.json#L2456) 2。[挑战 5](../../tasks/_p15-challenges.json#L207)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-box.json#L2470) 1=1,2,8、2=6、3=4,5、4=7,9、5=3、6=10,11、7=12。[点名](../../tasks/p15-1-box.json#L2404) 1 `hide_applies_next_command`、2 `hide_only_adds`、3 `withdrawn_unreadable_at_start_refuses`、4 `hide_unrelated_path_changes_nothing`、5 `hide_recreates_container_when_mounted`、6 `hide_in_local_is_said_honestly`、7 `withdrawn_path_hidden_without_restart`、8 `other_spellings_of_a_hidden_path_are_hidden`、9 `withdrawn_file_reread_only_when_changed`、10 `reopen_keeps_withdrawn_hidden`、11 `sb15_reopen_uses_current_grants` ✓、12 `allowed_folder_is_writable_by_commands`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test box os_box_hide:: os_container_hide::`。绿 同命令。

### P15-E29

**十八个场景和报告** · 批 1 · 无 kind · M · 25 轮 · 选控 · [原件 L731](../../tasks/p15-1-box.json#L731) · 原批 1

- 设计 [模块 5.1](10-modules.md#L237)，[读](../../tasks/p15-1-box.json#L743) `box-18`、`box-2-4`、`box-2-2`、`box-12-3`、`box-3-2`。第 18 节，跨几张卡的 SB01、SB02、SB03、SB11、SB13、SB14。E-169 的合成。先关掉隔离跑一遍，确认会红。
- 卡约 按环境分别核对十八项安全结果和原始执行记录。拒绝 把中断场景或另一环境的通过结果填为本环境通过。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 10 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ENV-01、ENV-03。片 copies-1。功能点名 03.1，例名反查 03.1，场景 SB01、SB02、SB03、SB11、SB13、SB14。

**保留理由**　场景只证明“整个不隔离会红”，隔离漏一处照样全绿。用 `sb02_writes_stay_inside` 锁住“命令、写文件工具、MCP 三个入口各试（没有任何放行记录），新建 &lt;假家&gt;/n、覆盖 keep.txt、删掉它、经符号链接写它。只读那次试着写根目录里的 a”的实际结果。与 `sb01_read_only_what_is_allowed` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 把中断场景或另一环境的通过结果填为本环境通过 仍能过，重开此卡断言与实跑证据。

- 等 P15-E07、P15-E16。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-D16、P15-X06。
- [上游](../../tasks/p15-1-box.json#L791) `box_report.rs` ← P15-G02、`EnvProbe` ← P15-E16、`SandboxEnv` ← P15-E07、`handshake`。直接使用者 P15-E26、P15-S31、P15-X22。
- 写集 owns `tools/box_report.py`。tests `crates/agent-std/tests/box/os_box_sb.rs`、`tools/tests/test_box_report.py`。[change](../../tasks/p15-1-box.json#L796) 0 项，[write](../../tasks/p15-1-box.json#L797) 1 项。
- 整卡附项 [evidence](../../tasks/p15-1-box.json#L788) 2。[挑战 3](../../tasks/_p15-challenges.json#L208)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-box.json#L799) 1=7、2=9、3=8、4=1,2,3,4,5,6、5=10。[点名](../../tasks/p15-1-box.json#L744) 1 `sb01_read_only_what_is_allowed` ✓、2 `sb02_writes_stay_inside` ✓、3 `sb03_two_sessions_cannot_read_each_other` ✓、4 `sb11_first_process_is_confined` ✓、5 `sb13_revoked_folder_is_closed` ✓、6 `sb14_missing_backend_or_limits_refused` ✓、7 `report_lists_every_case`、8 `report_interrupted_case_is_fail`、9 `report_environments_stay_apart`、10 `sb_cases_fail_without_isolation` ✓。
- linux、macos。红 `cargo nextest run -p agent-std --features testkit --test box os_box_sb:: && python3 -I tools/tests/test_box_report.py`。绿 同命令。

### P15-E30

**后台的 ssh-agent** · 批 1 · 无 kind · S · 25 轮 · 选控 · [原件 L921](../../tasks/p15-1-box.json#L921) · 原批 1

- 设计 [模块 5.4](10-modules.md#L295)，[读](../../tasks/p15-1-box.json#L933) `box-3-2`、`box-12`。E-176。
- 卡约 复用有效密钥代理，核对新建代理生命周期及无交互取钥。拒绝 把用户已运行的代理随后台一起结束。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 10 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ENV-03。片 copies-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　两个窗口同时开，后来的把刚起好的 socket 当死的删掉，先来的推不上去。用 `agent_dies_with_the_host` 锁住“① ssh-agent 刚起、还没加钥匙时强杀宿主 ②加完以后强杀。各自换一个宿主再调。另一份调过以后也强杀宿主”的实际结果。与 `a_working_agent_is_left_alone` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 把用户已运行的代理随后台一起结束 仍能过，重开此卡断言与实跑证据。

- 等 P15-E03、P15-E07、P15-E08。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-D43、P15-X06。
- [上游](../../tasks/p15-1-box.json#L982) `起 agent、加默认私钥都用系统自带的，协议不自己写`、`reap` ← P15-E08、`connects` ← P15-E03、`View` ← P15-E02、`tokio`。直接使用者 P15-X05、P15-E38。
- 写集 owns `crates/agent-std/src/env/os_ssh_agent.rs`。edits `crates/agent-std/src/env/sandbox.rs`。tests `crates/agent-std/tests/box/os_ssh_agent.rs`。[change](../../tasks/p15-1-box.json#L988) 1 项，[write](../../tasks/p15-1-box.json#L990) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-box.json#L978) 4、[evidence](../../tasks/p15-1-box.json#L979) 2。[挑战 3](../../tasks/_p15-challenges.json#L209)。外环[主责 / by](goal-outer.md) 0 / 4。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-box.json#L992) 1=1,5,6、2=3,4、3=2,10、4=7,8、5=9。[点名](../../tasks/p15-1-box.json#L934) 1 `starts_an_agent_when_none_is_running`、2 `passphrase_key_is_listed_not_added`、3 `a_working_agent_is_left_alone`、4 `empty_agent_does_not_count`、5 `no_keys_no_agent` ✓、6 `ssh_agent_false_starts_nothing` ✓、7 `lost_agent_is_replaced`、8 `agent_dies_with_the_host`、9 `chat_without_the_service_can_push_over_ssh`、10 `keychain_passphrase_is_used_on_macos`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test box os_ssh_agent::`。绿 同命令。

### P15-E31

**会自己跑的文件，拦和提示** · 批 1 · 无 kind · M · 26 轮 · 选控 · [原件 L2480](../../tasks/p15-1-box.json#L2480) · 原批 1

- 设计 [模块 5.1](10-modules.md#L237)，[读](../../tasks/p15-1-box.json#L2492) `box-2-1`、`box-3-1`、`box-3-2`。E-18、E-172、E-162 的建空目录（含 ro 里点到名的别的文件）、E-179 真跑。
- 卡约 检查命令和工具对自启动文件的提示及缺失规则文件保护。拒绝 仅保护打开会话时已存在的规则文件。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 3，例 [bash.rs](../../../crates/agent-std/src/tools/bash.rs)。测试 13 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ENV-03、ENV-01。片 copies-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　只看改了的，不看删掉的、挪进来的、字数没变的，或只认用例里那几个名字。用 `home_root_cannot_change_login_files` 锁住“exec，echo x &gt;&gt; ~/.zshrc。git config --global user.name x。echo x &gt; ~/.config/autostart/a.desktop。echo x &gt; ~/.local/bin/a。echo x &gt; ~/notes.txt。再写 rw = &#91;"~/.zshrc"&#93; 重开会话跑第一条”的实际结果。与 `git_remote_add_works_and_notes` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 仅保护打开会话时已存在的规则文件 仍能过，重开此卡断言与实跑证据。

- 等 P15-E03、P15-E20。隐式等 P15-G01、P15-G02、P15-G03、P15-G04、P15-X32。解锁 P15-E32、P15-X06。
- [上游](../../tasks/p15-1-box.json#L2553) `autorun_in` ← P15-E02、`add_line` ← P15-E03、`sweep` ← P15-E08、`比大小、修改时间，不读内容`、`bash_hint_after_eperm` ← P15-E20。直接使用者 P15-E32。
- 写集 edits `crates/agent-std/src/env/sandbox.rs`、`crates/agent-std/src/env/container.rs`、`crates/agent-std/src/tools/bash.rs`、`crates/agent-std/src/env/cleanup.rs`、`crates/agent-std/src/tools/write.rs`、`crates/agent-std/src/tools/edit.rs`。tests `crates/agent-std/tests/box/os_box_autorun.rs`。[change](../../tasks/p15-1-box.json#L2559) 6 项，[write](../../tasks/p15-1-box.json#L2566) 0 项。
- 整卡附项 [benign](../../tasks/p15-1-box.json#L2549) 4、[evidence](../../tasks/p15-1-box.json#L2550) 1。[挑战 4](../../tasks/_p15-challenges.json#L210)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-box.json#L2567) 1=1,2,3,4、2=6,5、3=7,9、4=8,10,13、5=11,12。[点名](../../tasks/p15-1-box.json#L2493) 1 `git_remote_add_works_and_notes`、2 `write_tool_on_git_config_is_noted_too`、3 `editor_and_toolchain_files_are_noted`、4 `ordinary_edits_have_no_note` ✓、5 `home_root_cannot_change_login_files` ✓、6 `new_login_file_on_linux_is_noted`、7 `project_rules_stay_locked_even_when_missing`、8 `named_missing_files_are_locked_too`、9 `session_writes_project_skills_for_real`、10 `empty_project_folders_are_removed`、11 `added_lines_come_after_output_and_survive_cut`、12 `hint_is_always_the_last_line`、13 `two_sessions_share_the_empty_folders`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test box os_box_autorun::`。绿 同命令。

### P15-E34

**默认的隔离限内存、CPU、进程数、磁盘** · 批 1 · 无 kind · M · 27 轮 · 选控 · [原件 L2574](../../tasks/p15-1-box.json#L2574) · 原批 1

- 设计 [模块 5.1](10-modules.md#L237)，[读](../../tasks/p15-1-box.json#L2586) `box-5-1`、`box-5`、`box-6`、`box-13`、`base-7-2`。第 5.1 节，E-190 到 E-193、E-214，E-92 在 sandbox 里问真的探测结果。
- 卡约 施加单命令上限后核对实际限额、失败归因和其他命令可用性。拒绝 把参数生成成功误报为操作系统已强制执行。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 16 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ENV-02、ENV-04。片 copies-1。功能点名 03.3，例名反查 03.3，场景 SB07、SB08、SB10。

**保留理由**　会话和单条两份上限整份二选一，不是一样样取小的。CPU 换算少进一位。用 `os_limited_command_leaves_nothing_behind` 锁住“①取消 ②超时 ③命令打印 ready 以后强杀宿主 ④假 systemd-run 先停 300 毫秒再照原样换成后面的程序，宿主在这 300 毫秒里被强杀。③④以后再开一个会话，它的清理跑完”的实际结果。与 `nothing_written_adds_nothing` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 把参数生成成功误报为操作系统已强制执行 仍能过，重开此卡断言与实跑证据。

- 等 P15-B12、P15-E07、P15-E11、P15-E14、P15-E16。隐式等 P15-G01、P15-G02、P15-G03、P15-G04、P15-X32。解锁 P15-B47、P15-X06。
- [上游](../../tasks/p15-1-box.json#L2659) `SandboxEnv` ← P15-E07、`judge` ← P15-E11、`disk_every` ← P15-E11、`--forward` ← P15-E14、`Machine` ← P15-E16、`cannot_limit` ← P15-E03、`Linux 发行版自带，不用 root 就能限一条命令`、`内核自己记的次数，不去猜`、`nix`。直接使用者 P15-B47、P15-W03。
- 写集 owns `crates/agent-std/src/env/scope.rs`。edits `crates/agent-std/src/env/sandbox.rs`、`crates/agent-std/src/env/os_inside.rs`、`crates/agent-std/src/env/limits.rs`、`crates/agent-std/src/env/probe.rs`、`crates/agent-std/src/env/cleanup.rs`。tests `crates/agent-std/tests/box/os_box_limits.rs`。[change](../../tasks/p15-1-box.json#L2669) 5 项，[write](../../tasks/p15-1-box.json#L2675) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-box.json#L2655) 4、[evidence](../../tasks/p15-1-box.json#L2656) 1。[挑战 4](../../tasks/_p15-challenges.json#L213)。外环[主责 / by](goal-outer.md) 0 / 5。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-box.json#L2677) 1=1,2,3、2=13,11、3=5,6,7,9,10、4=8、5=14,15、6=12、7=16,4。[点名](../../tasks/p15-1-box.json#L2587) 1 `limit_arguments_are_exact`、2 `nothing_written_adds_nothing` ✓、3 `limit_for_one_command_never_blocks`、4 `role_beats_flow_and_config_down_to_the_engine`、5 `os_limit_memory_kills_only_that_command`、6 `exit_code_alone_is_not_blamed`、7 `os_limit_processes_and_cpu`、8 `disk_limit_works_without_docker`、9 `os_limit_and_site_list_work_together`、10 `os_limit_for_one_command_only`、11 `os_limited_command_behaves_the_same`、12 `os_limited_command_leaves_nothing_behind`、13 `outer_helper_never_starts_without_its_parent`、14 `limits_are_read_back_not_assumed`、15 `cannot_limit_says_what_is_missing`、16 `note_tells_the_model_its_limits`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test box os_box_limits::`。绿 同命令。

### P15-E21

**后台进程表** · 批 2A · 无 kind · M · 31 轮 · 删控复 · [原件 L6](../../tasks/p15-2a-box.json#L6) · 原批 2A

- 设计 [模块 5.7](10-modules.md#L343)，[读](../../tasks/p15-2a-box.json#L18) `box-10`、`box-8-2`、`box-4`、`box-12-2`、`box-3-3`。E-80 到 E-82、E-84、E-85、E-67，含 jobs_of。第 1 节“另一条命令访问本地服务”那一行。
- 卡约 后台进程编号限本任务，收紧权限后保留开发服务但拒旧输入，宿主退出清理子进程。拒绝 按全局顺序号让另一任务读到进程输出。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 2，例 [local.rs](../../../crates/agent-std/src/env/local.rs)。测试 13 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) TOOL-03。片 copies-2A。功能点名 —，例名反查 —，场景 —。

**保留理由**　按块丢、或把两路输出丢的个数算错，卡上那份整 5 MiB 的恰好对得上。用 `os_job_gone_after_host_kill` 锁住“① start 返回前（进程已经起来）强杀宿主 ②返回后强杀。另外正常 Env::close 一次”的实际结果。与 `job_noisy_server_does_not_block` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 按全局顺序号让另一任务读到进程输出 仍能过，重开此卡断言与实跑证据。

- 等 P15-E28。隐式等 P15-G05。解锁 P15-E22、P15-E23、P15-E37、P15-E38、P15-R30、P15-V11、P15-X09。
- [上游](../../tasks/p15-2a-box.json#L78) `spawn_tree`、`stop` ← P15-E08、`INSTANCE` ← P15-E08、`hidden` ← P15-E28、`nix`。直接使用者 P15-E22、P15-E23、P15-E38、P15-R30、P15-E37、P15-V11。
- 写集 owns `crates/agent-std/src/env/jobs.rs`。edits `crates/agent-std/src/env/local.rs`、`crates/agent-std/src/env/local_exec.rs`、`crates/agent-std/src/env/sandbox.rs`、`crates/agent-std/src/env/os_inside.rs`。tests `crates/agent-std/tests/box/os_jobs.rs`。[change](../../tasks/p15-2a-box.json#L84) 4 项，[write](../../tasks/p15-2a-box.json#L89) 1 项。
- 整卡附项 [benign](../../tasks/p15-2a-box.json#L75) 5。[挑战 4](../../tasks/_p15-challenges.json#L200)。外环[主责 / by](goal-outer.md) 0 / 3。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-box.json#L91) 1=1,3、2=4,6,8、3=13、4=2,5、5=7、6=9、7=10,11、8=12。[点名](../../tasks/p15-2a-box.json#L19) 1 `job_starts_reads_writes`、2 `job_stays_inside_the_box`、3 `job_noisy_server_does_not_block`、4 `sixty_four_jobs_ok`、5 `job_server_reachable`、6 `jobs_of_other_task_not_listed`、7 `job_stop_is_gentle_then_hard`、8 `old_job_id_after_restart`、9 `os_job_gone_after_host_kill`、10 `narrow_keeps_dev_server_running`、11 `old_job_input_refused_after_narrow`、12 `swapped_file_is_covered_again_in_a_running_process`、13 `job_early_exit_seen_by_table`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test box os_jobs::`。绿 同命令。

### P15-E22

**容器后台、process 工具** · 批 2A · 无 kind · M · 50 轮 · 删控复 · [原件 L101](../../tasks/p15-2a-box.json#L101) · 原批 2A

- 设计 [模块 5.7](10-modules.md#L343)，[读](../../tasks/p15-2a-box.json#L113) `box-10`、`box-6`、`tools-1`。同一张表接上容器。process 的参数和文字。
- 卡约 容器服务可列出、读取和停止，读并行写有序，重建容器后旧编号作废。拒绝 只杀父进程让容器端口持续可达。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 9 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) TOOL-03。片 copies-2A。功能点名 16.1，例名反查 16.1，场景 —。

**保留理由**　用 `os_container_jobs_gone_after_host_kill` 锁住“在 start 返回前、后各强杀一次宿主”的实际结果。与 `process_read_runs_in_parallel` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 只杀父进程让容器端口持续可达 仍能过，重开此卡断言与实跑证据。

- 等 P15-E21。隐式等 P15-G05。解锁 P15-X09。
- [上游](../../tasks/p15-2a-box.json#L156) `jobs` ← P15-E21、`far` ← P15-E10、`parse_args`。直接使用者 —。
- 写集 owns `crates/agent-std/src/tools/process.rs`。edits `crates/agent-std/src/env/container.rs`。tests `crates/agent-std/tests/box/os_container_jobs.rs`、`crates/agent-std/tests/box/tools_process.rs`。[change](../../tasks/p15-2a-box.json#L160) 1 项，[write](../../tasks/p15-2a-box.json#L162) 1 项。
- 整卡附项 [benign](../../tasks/p15-2a-box.json#L153) 1。[挑战 3](../../tasks/_p15-challenges.json#L201)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-box.json#L164) 1=5,7,8、2=6,9、3=1、4=2、5=3,4。[点名](../../tasks/p15-2a-box.json#L114) 1 `os_container_job_lifecycle`、2 `os_container_stop_reaches_children`、3 `container_recreated_jobs_are_gone`、4 `os_container_jobs_gone_after_host_kill`、5 `process_list_and_read_text`、6 `process_read_until_exit`、7 `process_args_are_checked`、8 `process_unknown_id_text`、9 `process_read_runs_in_parallel`。
- —。红 `cargo nextest run -p agent-std --features testkit --test box os_container_jobs:: tools_process::`。绿 同命令。

### P15-E23

**bash 放后台和叫醒** · 批 2A · 无 kind · M · 35 轮 · 删控复 · [原件 L171](../../tasks/p15-2a-box.json#L171) · 原批 2A

- 设计 [模块 5.7](10-modules.md#L343)，[读](../../tasks/p15-2a-box.json#L183) `box-10`、`box-11`、`base-4`、`base-2-3`。E-82、E-83、E-173，含 bash.md 那两处。
- 卡约 命令后台化返回编号，退出唤醒会话，通知与日志间断电重开只报告一次。拒绝 将重开的已通知进程再次投递。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 2，例 [bash.rs](../../../crates/agent-std/src/tools/bash.rs)。测试 13 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) TOOL-03、TOOL-04。片 copies-2A。功能点名 —，例名反查 —，场景 —。

**保留理由**　退出正好撞在第 1 秒前后时，既当场给了结果又发一条消息，或两样都没有。用 `exit_message_not_duplicated_after_crash` 锁住“①退出消息落盘后、退出记录写进去前强杀宿主 ②退出记录落盘后强杀。各自重开会话，说一句”的实际结果。与 `stopped_job_sends_nothing` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 将重开的已通知进程再次投递 仍能过，重开此卡断言与实跑证据。

- 等 P15-B30、P15-E21。隐式等 P15-G05、P15-X08、P15-X35。解锁 P15-P24、P15-P26、P15-T34、P15-X09。
- [上游](../../tasks/p15-2a-box.json#L244) `send`、`LiveEmitLink`、`start` ← P15-E21、`records` ← P15-B30。直接使用者 —。
- 写集 owns `crates/agent-std/src/ext/jobs.rs`。edits `crates/agent-std/src/tools/bash.rs`、`crates/agent-std/prompts/tools/bash.md`、`crates/agent-std/tests/base/prompts_split.rs`。tests `crates/agent-std/tests/box/tools_bash_background.rs`、`crates/agent-std/tests/box/ext_jobs.rs`。[change](../../tasks/p15-2a-box.json#L249) 4 项，[write](../../tasks/p15-2a-box.json#L254) 1 项。
- 整卡附项 [benign](../../tasks/p15-2a-box.json#L240) 1、[evidence](../../tasks/p15-2a-box.json#L241) 1。[挑战 4](../../tasks/_p15-challenges.json#L202)。外环[主责 / by](goal-outer.md) 0 / 7。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-box.json#L256) 1=1,11,13、2=3,5、3=4,6,8,7,12、4=9、5=10、6=2。[点名](../../tasks/p15-2a-box.json#L184) 1 `bash_background_returns_id`、2 `bash_says_how_to_answer_a_program`、3 `job_early_exit_inline`、4 `job_exit_wakes_session`、5 `cancel_in_first_second_leaves_nothing`、6 `stopped_job_sends_nothing`、7 `exit_message_not_duplicated_after_crash`、8 `exit_message_lands_before_the_record`、9 `lost_job_is_reported_once_after_reopen`、10 `chat_closed_while_away_is_told_once`、11 `background_with_outside_and_hosts`、12 `background_notes_reach_the_log`、13 `background_without_a_sandbox_asks_first`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test box --test base tools_bash_background:: ext_jobs:: prompts_split::`。绿 同命令。

### P15-E24

**办公镜像** · 批 2A · 无 kind · S · 50 轮 · 选替控 · [原件 L265](../../tasks/p15-2a-box.json#L265) · 原批 2A

- 设计 [模块 5.2](10-modules.md#L265)，[读](../../tasks/p15-2a-box.json#L277) `box-15`、`tools-9`、`tools-10`。E-144。构建后把一个表格转成 PDF。
- 卡约 固定摘要镜像离线把含中文表格转成可检索文字且字体正确的 PDF。拒绝 只验转换进程退出成功，中文在成品变为空框。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 3 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ENV-14。片 copies-2A。功能点名 —，例名反查 —，场景 —。

**保留理由**　只有“中文 42”画得出来，别的字、别的格式是空框。用 `office_image_is_pinned` 锁住“查文字”的实际结果。与 `office_image_makes_pdf_from_xlsx` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 只验转换进程退出成功，中文在成品变为空框 仍能过，重开此卡断言与实跑证据。

- 等 —。隐式等 P15-G05。解锁 P15-X09。
- [上游](../../tasks/p15-2a-box.json#L297) `docker build 建一次，之后全用缓存。起容器都带 --network none`、`照锁文件装 Python 库、逐个核哈希：uv sync --frozen`、`从转出来的 PDF 里取字、看字体嵌没嵌，随 poppler-utils 装`、`need` ← P15-G02。直接使用者 P15-X54。
- 写集 owns `packs/images/office/Dockerfile`、`packs/images/office/pyproject.toml`、`packs/images/office/README.md`、`packs/images/office/uv.lock`。tests `crates/agent-std/tests/box/os_container_office.rs`。[change](../../tasks/p15-2a-box.json#L302) 0 项，[write](../../tasks/p15-2a-box.json#L303) 4 项。
- 整卡附项 [evidence](../../tasks/p15-2a-box.json#L294) 1。[挑战 1](../../tasks/_p15-challenges.json#L203)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-box.json#L308) 1=3、2=1、3=2。[点名](../../tasks/p15-2a-box.json#L278) 1 `office_image_makes_pdf_from_xlsx`、2 `office_image_has_everything`、3 `office_image_is_pinned`。
- linux。红 `cargo nextest run -p agent-std --features testkit --test box os_container_office::`。绿 同命令。

### P15-E27

**包的程序在哪起** · 批 2A · 无 kind · L · 30 轮 · 选控复 · [原件 L313](../../tasks/p15-2a-box.json#L313) · 另审，若采纳在原批骨架前定兼容面，批 2A

- 设计 [模块 5.5](10-modules.md#L315)，[读](../../tasks/p15-2a-box.json#L325) `box-2-4`、`box-6`、`base-9`、`tools-13`、`box-3-2`。E-22 的 image 和 host、E-166、E-178 真跑、E-218。E-216 里容器那一半。env::hold，base.md B-110 里 run 工具、容器、plug::ask 起的占锁、停用时停。
- 卡约 按批准范围选择包执行环境，专属环境隔开项目，回收全部进程后再释放包锁。拒绝 会话隔离起不来便无提示退回宿主执行。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 22 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ENV-06。片 copies-2A。功能点名 —，例名反查 —，场景 —。

**另审增量**　原约　own_place_without_isolation_still_runs 明许单独 own 在无隔离机器回到 local。pack_lock_is_held_until_its_processes_are_gone 区分 from_lock。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。如选最低隔离要求，包按自身获批范围与会话约束共同筛 place。旧 own 降级仅用于兼容入口。严格装配下临时包和草稿也检查同一边界，不能凭未安装身份放宽。理由与反例　只约束主会话无法约束独立包进程，own 自有目录并不证明隔离。
**验收差异**　`review_e27_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。无隔离且只列 own，旧例保留提示，严格例不启动。给出可行的 session 后只在其中启动。host 未经准许始终为零，无关包进程继续工作。取证 `crates/agent-std/tests/box/os_pack_place.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-B23、P15-E10、P15-E14。隐式等 P15-G05。解锁 P15-B42、P15-B49、P15-B51、P15-C01、P15-E37、P15-E38、P15-K06、P15-P26、P15-T12、P15-T22、P15-V12、P15-X09。
- [上游](../../tasks/p15-2a-box.json#L421) `open` ← P15-E07、`open` ← P15-E10、`own_cache` ← P15-E03、`narrow` ← P15-B48、`包的进程在就占着，主程序没了系统自己放`。直接使用者 P15-P26、P15-B26、P15-B42、P15-B49、P15-C01、P15-C32、P15-K06、P15-T11、P15-T18、P15-T38、P15-T22、P15-B51、P15-E37、P15-V12、P15-T37。
- 写集 owns `crates/agent-std/src/env/place.rs`。edits `crates/agent-std/src/env/proxy.rs`、`crates/agent-std/src/setup/packs/run.rs`、`crates/agent-std/tests/base/packs_layer.rs`、`crates/agent-std/src/setup/plug.rs`、`tests/data/keys/pack.toml`。tests `crates/agent-std/tests/box/os_pack_place.rs`、`crates/agent-std/tests/box/os_container_pack.rs`。[change](../../tasks/p15-2a-box.json#L427) 5 项，[write](../../tasks/p15-2a-box.json#L433) 1 项。
- 整卡附项 [benign](../../tasks/p15-2a-box.json#L418) 5。[挑战 4](../../tasks/_p15-challenges.json#L206)。外环[主责 / by](goal-outer.md) 0 / 6。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-box.json#L435) 1=1,3,4,9、2=5,13,14,11、3=15,16,17、4=6,7,8、5=2,10,22,18,12、6=19,21、7=20。[点名](../../tasks/p15-2a-box.json#L326) 1 `pack_mcp_confined`、2 `os_pack_image_container`、3 `host_without_consent_skipped`、4 `place_falls_to_next`、5 `consented_host_runs_outside`、6 `own_place_sees_no_project`、7 `chat_cannot_touch_the_own_place`、8 `own_place_without_isolation_still_runs`、9 `env_from_for_place_is_already_narrow`、10 `container_chat_gives_a_narrow_pack_its_own`、11 `sandbox_cannot_change_the_browser_program` ✓、12 `sandbox_cannot_read_browser_logins`、13 `host_pack_uses_its_own_folder`、14 `host_pack_downloads_to_its_own_folder`、15 `host_pack_gets_proxy_address`、16 `host_pack_sees_empty_proxy_when_proxy_is_down`、17 `host_pack_after_narrow`、18 `pack_containers_gone_after_kill`、19 `script_tool_starts_where_place_says`、20 `pack_lock_is_held_until_its_processes_are_gone`、21 `tool_runs_once_without_a_chat`、22 `pack_container_skips_the_sessions_setup`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test box --test base os_pack_place:: os_container_pack:: packs_layer::`。绿 同命令。

### P15-E32

**读过外面的话又改了技能，说一声** · 批 2A · 无 kind · S · 48 轮 · 删控复 · [原件 L695](../../tasks/p15-2a-box.json#L695) · 原批 2A

- 设计 [模块 5.7](10-modules.md#L343)，[读](../../tasks/p15-2a-box.json#L707) `box-2-1`、`act-6`、`act-8`。E-180。base.md B-273 里你点过头的 write、edit 也算认过。
- 卡约 外来内容引发技能或项目指令改变时留痕，重开仅提醒一次，已认可改写不误报。拒绝 压缩后丢弃项目改动来源标记。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 3，例 [bash.rs](../../../crates/agent-std/src/tools/bash.rs)。测试 5 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ENV-03。片 labels-2A-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `project_files_line_is_said_once_after_restart` 锁住“①文件写成、那条记录落盘以前强杀宿主 ②落盘以后强杀。各自重开会话，再改一次同一个文件”的实际结果。与 `skill_change_without_outside_reading_is_quiet` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 压缩后丢弃项目改动来源标记 仍能过，重开此卡断言与实跑证据。

- 等 P15-B30、P15-E31、P15-P13。隐式等 P15-G05。解锁 P15-B46、P15-X09。
- [上游](../../tasks/p15-2a-box.json#L736) `of` ← P15-P13、`watched` ← P15-E31、`outside_ok` ← P15-E20、`records` ← P15-B30。直接使用者 P15-P16、P15-B46。
- 写集 edits `crates/agent-std/src/tools/bash.rs`、`crates/agent-std/src/tools/write.rs`、`crates/agent-std/src/tools/edit.rs`、`crates/agent-std/src/env/sandbox.rs`。tests `crates/agent-std/tests/box/tools_project_files.rs`。[change](../../tasks/p15-2a-box.json#L741) 4 项，[write](../../tasks/p15-2a-box.json#L746) 0 项。
- 整卡附项 [benign](../../tasks/p15-2a-box.json#L732) 1、[evidence](../../tasks/p15-2a-box.json#L733) 1。[挑战 3](../../tasks/_p15-challenges.json#L211)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-box.json#L747) 1=1,2、2=3,4、3=5。[点名](../../tasks/p15-2a-box.json#L708) 1 `skill_change_after_outside_reading_is_told`、2 `agents_md_change_after_outside_reading_is_told`、3 `project_files_line_is_said_once_after_restart`、4 `skill_change_without_outside_reading_is_quiet` ✓、5 `write_you_approved_counts_as_accepted`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test box tools_project_files::`。绿 同命令。

### P15-E36

**隔离外的浏览器只看得到工作区里的文件** · 批 2A · 无 kind · M · 36 轮 · 选控 · [原件 L445](../../tasks/p15-2a-box.json#L445) · 原批 2A

- 设计 [模块 5.4](10-modules.md#L295)，[读](../../tasks/p15-2a-box.json#L457) `box-16-1`、`tools-8`、`box-9`、`act-5-2`。第 16.1 节（E-202）。tools.md T-126。
- 卡约 浏览器读项目页面时限同目录，核链接真实位置，批准后换文件不得上传。拒绝 只检查批准时的路径，上传时跟随已换链接。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [tool.rs](../../../crates/agent-std/src/ext/mcp/tool.rs)。测试 13 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ENV-13、ENV-07。片 hands-2A-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　只拦了用例里那几种写法，换一种编码、大小写、长度就漏。用 `killed_while_copying_leaves_nothing_behind` 锁住“用 testkit::tty::kill_hard 强杀它。再起一次”的实际结果。与 `agent_opens_its_own_page` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 只检查批准时的路径，上传时跟随已换链接 仍能过，重开此卡断言与实跑证据。

- 等 P15-C01、P15-E07、P15-E15、P15-P07、P15-P21。隐式等 P15-G05。解锁 P15-P24、P15-P26、P15-T12、P15-T19、P15-V12、P15-X09。
- [上游](../../tasks/p15-2a-box.json#L517) `KeyRoute` ← P15-E15、`resolve` ← P15-E07、`digest` ← P15-P07、`copy_held` ← P15-G02、`tokio`、`getrandom`。直接使用者 P15-P24、P15-T12、P15-T19、P15-V12。
- 写集 owns `crates/agent-std/src/env/page.rs`、`crates/agent-std/src/env/hand.rs`。edits `crates/agent-std/src/ext/mcp/tool.rs`、`crates/agent-std/src/env/keys.rs`。tests `crates/agent-std/tests/box/env_page.rs`。[change](../../tasks/p15-2a-box.json#L524) 2 项，[write](../../tasks/p15-2a-box.json#L527) 2 项。
- 整卡附项 [benign](../../tasks/p15-2a-box.json#L513) 3、[evidence](../../tasks/p15-2a-box.json#L514) 1。[挑战 4](../../tasks/_p15-challenges.json#L214)。外环[主责 / by](goal-outer.md) 0 / 7。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-box.json#L530) 1=1,5、2=2、3=3,4、4=6,7,9、5=8、6=10,11,12,13。[点名](../../tasks/p15-2a-box.json#L458) 1 `page_and_its_own_files_are_served`、2 `nothing_else_is_served`、3 `page_scripts_read_only_their_own_folder`、4 `downloaded_page_is_shut_in`、5 `one_file_page_has_no_neighbours`、6 `agent_opens_its_own_page`、7 `own_page_with_data_file_still_works`、8 `a_page_it_wrote_is_not_a_way_out`、9 `files_outside_the_workspace_do_not_open`、10 `a_link_counts_as_the_file_it_points_to`、11 `file_swapped_after_your_yes_is_not_sent`、12 `plain_upload_keeps_its_name`、13 `killed_while_copying_leaves_nothing_behind`。
- —。红 `cargo nextest run -p agent-std --features testkit --test box env_page::`。绿 同命令。

### P15-E38

**你自己接的服务看不到你的钥匙** · 批 2A · 无 kind · L · 48 轮 · 选控 · [原件 L539](../../tasks/p15-2a-box.json#L539) · 原批 2A

- 设计 [模块 5.1](10-modules.md#L237)，[读](../../tasks/p15-2a-box.json#L551) `box-3-3`、`box-3-2`、`box-4`、`connect-2`、`connect-1`。第 3.3 节 E-228 到 E-230。connect.md C-206 到 C-209。含 Windows 默认受限启动、拒启及真实可用性。
- 卡约 外部服务仅见点名凭据，撤权后重建实例，不同清单不共享，合法登录仍可用。拒绝 连接池忽略隐藏清单，低权限会话复用旧服务。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 27 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ENV-06。片 links-2A-2。功能点名 16.3，例名反查 —，场景 —。

**保留理由**　两层互相盖的次序写错，样例里只有一层藏、一层放，三层就露。用 `veiled_server_leaves_nothing_after_a_kill` 锁住“① 服务起来以前（那一层刚起）② 起来以后 ③ 一次调用跑到一半，各对宿主 SIGKILL 一次”的实际结果。与 `everything_else_is_as_before` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 连接池忽略隐藏清单，低权限会话复用旧服务 仍能过，重开此卡断言与实跑证据。

- 等 P15-C32、P15-E21、P15-E27。隐式等 P15-G05、P15-X35、P15-X40。解锁 P15-P26、P15-X09。
- [上游](../../tasks/p15-2a-box.json#L668) `build` ← P15-E02、`with_wrap` ← P15-E03、`__box-cover` ← P15-E21、`have` ← P15-E16、`ssh_agent` ← P15-E30。直接使用者 P15-P26。
- 写集 owns `crates/agent-std/src/env/veil.rs`。edits `crates/agent-std/src/env/place.rs`、`crates/agent-std/src/mcp/pool.rs`、`crates/agent-std/src/mcp/spec.rs`、`crates/agent-std/src/mcp/cli_tool.rs`、`crates/agent-runner/src/connect/cmd.rs`、`tests/data/keys/connection.toml`。tests `crates/agent-std/tests/box/os_env_veil.rs`、`crates/agent-std/tests/box/conn_veil.rs`、`crates/agent-runner/tests/box/conn_reach.rs`。[change](../../tasks/p15-2a-box.json#L674) 6 项，[write](../../tasks/p15-2a-box.json#L681) 1 项。
- 整卡附项 [benign](../../tasks/p15-2a-box.json#L664) 8、[evidence](../../tasks/p15-2a-box.json#L665) 2。[挑战 5](../../tasks/_p15-challenges.json#L216)。外环[主责 / by](goal-outer.md) 0 / 7。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-box.json#L683) 1=1,2、2=10,11、3=3,4,9,13,12,26,21、4=5,6,7,8、5=24,25、6=14,15,16、7=19,20、8=17,18、9=22,23,27。[点名](../../tasks/p15-2a-box.json#L552) 1 `veil_mac_text_is_exact`、2 `veil_linux_arguments_are_exact`、3 `a_server_outside_cannot_see_your_keys`、4 `everything_else_is_as_before`、5 `aws_server_reads_its_login_after_one_line`、6 `programs_see_their_own_login`、7 `ssh_still_signs_in_with_the_key_hidden`、8 `what_a_chat_hands_over_is_readable`、9 `our_own_settings_stay_locked`、10 `browser_server_is_not_wrapped_on_macos`、11 `when_it_cannot_hide_it_still_starts_and_says_so`、12 `veiled_server_leaves_nothing_after_a_kill`、13 `the_outside_list_names_the_real_program`、14 `chats_with_different_lists_do_not_share`、15 `taken_back_while_running_starts_a_new_one`、16 `a_swapped_login_file_stays_hidden`、17 `it_says_which_line_to_add`、18 `ordinary_errors_get_no_hint` ✓、19 `chat_cannot_open_the_list_for_its_own_server`、20 `every_connection_says_what_it_sees`、21 `server_gets_only_what_you_named` ✓、22 `where_it_runs_is_written_on_every_tool`、23 `folders_in_its_arguments_are_its_folders`、24 `command_line_connection_is_covered_too`、25 `pack_server_outside_is_covered_too`、26 `old_servers_start_without_a_new_line`、27 `which_database_it_is`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test box os_env_veil:: conn_veil:: && cargo nextest run -p agent-runner --features testkit --test box conn_reach::`。绿 同命令。

### P15-E37

**环境 = 一个文件** · 批 2B · 无 kind · L · 47 轮 · 扩选替控 · [原件 L6](../../tasks/p15-2b-box.json#L6) · 另审，若采纳在原批骨架前定兼容面，批 2B

- 设计 [模块 5.3](10-modules.md#L281)，[读](../../tasks/p15-2b-box.json#L18) `box-7-1`、`box-6`、`box-12-2`、`box-13`、`base-9-1`。第 7.1 节，E-220 到 E-227。记进程组、按组杀、挑 shell 用容器那三段（far.rs）。env::sweep 收别人留下的那台。
- 卡约 从声明创建隔离环境，命令参数与文件操作边界一致，跨平台根目录映射正确。拒绝 将宿主绝对路径直接传入容器导致命令越过工作根。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 21 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ENV-02、ENV-05。片 copies-2B。功能点名 —，例名反查 —，场景 —。

**另审增量**　原约　environment_never_loosens_quietly 核能力缺失，says_what_it_really_does 依据环境文件声明 isolate，未做独立认证。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。严格宿主按获准来源和内容选择文件环境，区分声明、已核能力及无法核实的能力。自报 isolate 不能让未知环境通过强制隔离。理由与反例　文件环境可以接任意命令前缀，声称有隔离不能代替宿主信任决定。
**验收差异**　`review_e37_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。同名文件改成不同启动程序且继续声称 isolate，受限任务在 open 前拒绝。原获准实现可开，重启再核。对可动态收窄的实现保留断网后重开原例。取证 `crates/agent-std/tests/box/os_env_file.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-D30、P15-E16、P15-E21、P15-E27。隐式等 P15-G06。解锁 P15-B52、P15-X13。
- [上游](../../tasks/p15-2b-box.json#L112) `far` ← P15-E10、`inside` ← P15-E09、`jobs` ← P15-E21、`for_place` ← P15-E27、`run_env_suite` ← P15-D30、`sweep` ← P15-E08。直接使用者 P15-B40。
- 写集 owns `crates/agent-std/src/env/file.rs`。edits `crates/agent-std/src/env/far.rs`、`crates/agent-std/src/env/probe.rs`、`crates/agent-std/src/env/cleanup.rs`、`crates/agent-std/src/setup/build.rs`、`crates/agent-std/src/setup/packs/check.rs`。tests `crates/agent-std/tests/box/os_env_file.rs`、`crates/agent-std/tests/box/os_container_env_file.rs`。fixtures `tests/data/env/`。[change](../../tasks/p15-2b-box.json#L119) 5 项，[write](../../tasks/p15-2b-box.json#L125) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-box.json#L107) 2、[evidence](../../tasks/p15-2b-box.json#L108) 2。[挑战 4](../../tasks/_p15-challenges.json#L215)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-box.json#L127) 1=1,3,19、2=2、3=4,5,20、4=6,7,16、5=8,9、6=10,21,11、7=12,14、8=13,15、9=17,18。[点名](../../tasks/p15-2b-box.json#L19) 1 `both_ways_to_join_a_command`、2 `a_dropped_line_is_not_a_failure`、3 `keys_never_show_in_the_process_list`、4 `opens_once_and_closes`、5 `open_failures_are_named`、6 `broken_file_only_breaks_itself`、7 `project_environments_are_not_read` ✓、8 `environment_never_loosens_quietly`、9 `says_what_it_really_does`、10 `wrong_folder_is_refused_at_once`、11 `file_tools_see_the_same_border`、12 `stop_kills_the_whole_group_there`、13 `machine_left_by_a_killed_host_is_closed`、14 `background_process_runs_there`、15 `doctor_tries_only_what_is_cheap`、16 `pack_environment_runs_in_its_own_room`、17 `file_env_passes_the_env_suite`、18 `os_docker_exec_prefix_works`、19 `two_line_file_is_enough`、20 `own_file_needs_no_consent`、21 `windows_folder_is_sent_the_container_way`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test box os_env_file:: os_container_env_file::`。绿 同命令。

### P15-E25

**更强隔离** · 批 3 · 无 kind · S · 61 轮 · 选替控 · [原件 L6](../../tasks/p15-3-box.json#L6) · 原批 3

- 设计 [模块 5.2](10-modules.md#L265)，[读](../../tasks/p15-3-box.json#L18) `box-7`、`box-6`、`box-13`。第 7 节。
- 卡约 强隔离任务确认实际运行时，宿主中断后清理残留，缺少指定运行时给出原因。拒绝 只设置参数却静默退回普通容器。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 9 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ENV-05。片 copies-3。功能点名 03.2，例名反查 03.2，场景 —。

**保留理由**　用 `gvisor_host_killed_is_cleaned` 锁住“在 run 返回前、后各强杀一次宿主”的实际结果。与 `container_without_runtime_unchanged` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 只设置参数却静默退回普通容器 仍能过，重开此卡断言与实跑证据。

- 等 —。隐式等 P15-G07。解锁 P15-X17。
- [上游](../../tasks/p15-3-box.json#L63) `gVisor 自己，按版本和校验值装，登记成 docker 的一个运行时`、`run_args` ← P15-E09、`container` ← P15-E10、`reap` ← P15-E08。直接使用者 —。
- 写集 edits `crates/agent-std/src/env/container_cli.rs`、`crates/agent-std/src/env/probe.rs`、`.github/actions/test-programs/action.yml`。tests `crates/agent-std/tests/box/os_container_gvisor.rs`。[change](../../tasks/p15-3-box.json#L68) 3 项，[write](../../tasks/p15-3-box.json#L72) 0 项。
- 整卡附项 [benign](../../tasks/p15-3-box.json#L59) 1、[evidence](../../tasks/p15-3-box.json#L60) 1。[挑战 3](../../tasks/_p15-challenges.json#L204)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-box.json#L73) 1=1,5、2=2,3,4、3=6,7、4=8、5=9。[点名](../../tasks/p15-3-box.json#L19) 1 `os_gvisor_dmesg_says_gvisor`、2 `runsc_missing_names_fix`、3 `containerd_shim_name_is_passed_through`、4 `containerd_shim_that_fails_says_why`、5 `container_without_runtime_unchanged` ✓、6 `apple_container_args`、7 `apple_container_refuses_pids`、8 `no_stronger_option_is_said`、9 `gvisor_host_killed_is_cleaned`。
- linux。红 `cargo nextest run -p agent-std --features testkit --test box os_container_gvisor::`。绿 同命令。

### P15-E26

**长跑** · 批 4 · 无 kind · S · 79 轮 · 选控 · [原件 L6](../../tasks/p15-4-box.json#L6) · 原批 4

- 设计 [模块 5.1](10-modules.md#L237)，[读](../../tasks/p15-4-box.json#L18) `box-18`、`box-12-3`、`04-13`。E-161、E-212，每夜 20 分钟、A 门前 5 小时、72 小时和 168 小时用同一份脚本，线都在 tools/box_soak.toml。
- 卡约 主机中断后接续长跑，逐轮核进程容器挂载残留与回收时延。拒绝 只检查最终一次清理掩盖轮间泄漏。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [nightly.yml](../../../.github/workflows/nightly.yml)。测试 6 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ENV-09。片 copies-4。功能点名 —，例名反查 —，场景 SB18。

**保留理由**　用 `soak_resumes_after_host_kill` 锁住“在①后台进程刚起 ②关到一半时强杀宿主，换一个宿主接着跑”的实际结果。与 `soak_one_round_leaves_nothing` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 只检查最终一次清理掩盖轮间泄漏 仍能过，重开此卡断言与实跑证据。

- 等 P15-D03。隐式等 P15-G08。解锁 P15-D16、P15-X21、P15-X22。
- [上游](../../tasks/p15-4-box.json#L50) `box_report` ← P15-E29、`sweep` ← P15-E08、`nightly_pick` ← P15-D03、`量每次回收用了多久`。直接使用者 P15-D16。
- 写集 owns `tools/box_soak.toml`。edits `tools/box_report.py`、`.github/workflows/nightly.yml`。tests `crates/agent-std/tests/box/os_container_soak.rs`。[change](../../tasks/p15-4-box.json#L55) 2 项，[write](../../tasks/p15-4-box.json#L58) 1 项。
- 整卡附项 [job](../../tasks/p15-4-box.json#L68) 1、[bad_samples](../../tasks/p15-4-box.json#L7) 1、[evidence](../../tasks/p15-4-box.json#L47) 1。[挑战 3](../../tasks/_p15-challenges.json#L205)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-box.json#L60) 1=1、2=3、3=4、4=2、5=5、6=6。[点名](../../tasks/p15-4-box.json#L19) 1 `soak_one_round_leaves_nothing`、2 `soak_goes_red_without_cleanup`、3 `soak_limits_are_judged`、4 `soak_resumes_after_host_kill`、5 `heartbeat_says_how_far_it_got`、6 `sb18_long_run`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test box os_container_soak::`。绿 同命令。
