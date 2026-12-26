# 10 模块总表：从大到小

这份由 `工作底稿/写模块表.py` 从任务卡和设计生成，不手改。每张卡的细表在《10附_每张卡》；用现成的还是自己写，理由在《11_现成的用哪些》。

## 0 怎么看

从大到小四层：整个产品 → 17 块 → 98 个模块 → 606 张卡，9,772 个用例。脚本查过：每张卡归一个模块，每个新文件归一个模块，每个模块都有做法、测试、先失败的命令、完成标准；每条要做的都有卡。查缺的结果在第 3 节。

每个模块写六样：做完是什么样、怎么做、在哪个作业测、测什么、先失败的是哪几个、什么算做完。下面几条对所有模块都一样，不重复写：

- **先失败再写**：每张卡第一个提交只有测试，`try` 作业在 GitHub 上跑红，机器记下红在哪；第二个提交才写代码。
- **作业**：`quick`、`tools` 每次推送都跑；`linux` 断着网跑全部测试；有 Rust 测试的卡都另在 `windows` 上跑自己的测试，`macos` 看卡上写没写；最后 `gate` 汇总，审查机器人的结论写成 `bot-review`。两个都过才能排队；队列在最新的主干加这个 PR 的树上再跑一遍三个系统的全套，过了才合。
- **一张卡算做完**：用例都有同名测试、都绿；用到这个包的测试都绿；“不许误伤”都绿；用真的程序走一遍；没写过这段代码的模型对着卡复核。
- **一个模块算做完**：它的卡全合了，“做完是什么样”每一句都有用例，这一批末尾九步全过（《04》第 5 节）。

## 1 整个产品

| 门 | 版本 | 过了说明什么 | 主要条件 |
|---|---|---|---|
| A 门 | 1.0.0 预发布 | 功能完整 | 66 个功能场景；一期的验收和旧日志全过；核账十二条全是 0；好用门 30 件、该问门 24 件；72 小时不涨内存、不留残留；两套不同领域的包一起跑、能单独卸 |
| B 门 | 1.0.0 | 能在生产里用 | 24 个生产场景；三类真任务；168 小时；一百个位置的故障，恢复率的下界 99% 以上；生产指标前 7 样都有数、都在线内，后 7 样跑过的都在线内、不跑的在发布说明里点名；十类活各 3 题的那一遍一定跑过；计划里写了要真的那几样真的用过；从旧备份恢复到空机器，旧批准不会活；发的就是跑过七天的那份包 |

全文在《04》第 13 节。A 门过了仍然不说“生产可用”；只对测过的系统说。

## 2 先后：先开口子，再做功能

你要求先保证能扩展，再在上面做。排法就是这样：每批先合骨架（公共类型、空函数、登记口），再做功能；批末第二步就是从仓库外面把这一批开的口子真加一遍，`crates/` 动了一个文件都算不过，回去改接口。

| 批 | 做完能干什么 | 卡 | 用例 | 从外面加一遍的演练 | 门 |
|---|---|---|---|---|---|
| 0 | 新流程能用：13 个检查并成两个名字（测试一个不少）、红的证据、小试验有结论 | 22 | 356 | — | X48 切到新流程，D01 照它走完十二步 |
| 1 | 一个 agent 在说得清的隔离和权限里可靠地干活；强杀后重开接着做，钱不重算 | 195 | 3,222 | X27 | X06 |
| 2A | 能做真实的网页、数据、文档任务 | 114 | 1,984 | B29 | X09 |
| 2B | 该并行的并行，该换模型的换，几个 agent 分工 | 98 | 1,429 | X28 | X13 |
| 3 | 自己触发、等待、修复、交付 | 54 | 959 | X29 | X17 |
| 4 | 一个人管一支 agent 团队：网页、手机上看得见、停得住、批得了 | 108 | 1,691 | X30 | X21 |
| 5 | 过 A 门、B 门 | 15 | 131 | — | X24、X25 |

## 3 查缺

脚本查的，每次生成都重查：

| 查什么 | 有的／该有的 |
|---|---|
| 每个模块都有卡 | 98／98 |
| 每个模块都写了做完是什么样 | 98／98 |
| 每个模块都有测试文件 | 98／98 |
| 每个模块都指到设计的哪一节 | 91／91 |
| 每个模块都有出错或断电的用例 | 91／91 |
| 每个模块都有“不许误伤”的用例 | 90／90 |
| 每张卡都有用例和绿的命令 | 606／606 |
| 每张写代码的卡都有先失败的命令 | 484／484 |
| 范围表里要做的每一条都有卡 | 281／281 |
| 约定第 4 节写的每组文件都有卡管 | 160／160 |
| 每个接口都有公共测试 | 10／10 |
| “做完的标准”每一句都有用例顶着 | 500／500 |
| 顶着它的用例名都真有 | 1354／1354 |

## 4 会话底座

一期的运行时补上洞，内核不动；配置、密钥、能力包、对话界面都装在它上面。9 个模块，55 张卡，917 个用例。设计：`03_怎么做/base.md`。

### 4.1 一期运行时补洞

关得掉会话；扩展能排队做事；落盘前遮住密钥；能单独问一次模型；工具太多时只给一部分。内核一个文件都不改；只在运行时的六个接口上加带默认做法的方法。

- **怎么做**：第 1 节 控制一个会话 {#base-1}；第 2 节 重开时换东西，工具一样地管 {#base-2}；第 3 节 钩子看得见、说得清 {#base-3}；第 4 节 落盘前处理盖住所有内容 {#base-4}；第 5 节 调模型 {#base-5}；第 14.1 节 `14-phase2.md` 怎么用 {#base-14-1}；第 14.2 节 旧测试的最小改动 {#base-14-2}。全部自己写。要写的：13 处补洞，约 1,490 行。
- **在哪测**：`linux`；`macos`（B01 B03 B06 B43）；`windows`（B01 B03 B06 B43）。11 个测试文件，134 个用例：正常 80、出错 31、断电 5、不许误伤 18。
- **先失败的**，如：`once_survives_crash_between_prepare_and_call`、`held_args_after_restart`、`marker_restored_after_restart`、`panic_uses_the_same_exit`、`write_failure_keeps_old_stop_message`、`log_write_failed_is_told_apart`。
- **不许误伤**，如：`final_events_delivered_before_close`、`hook4_blocks_and_hook_failed_once`、`unused_duplicate_does_not_block`。
- **做完的标准**：
  - 会话用完就能关，锁和子进程一起放掉。 `close_releases_lock_and_reopens`、`exit_steps_in_order`、`idle_restart_is_told`、`stopped_job_sends_nothing`
  - 宿主按编号拿到完整的控制。 `lookup_only_returns_open_sessions`、`view_is_after_compaction`
  - 慢钩子不拖住 agent。 `slow_on_event_does_not_block`、`tool_starts_while_queue_is_behind`、`two_extensions_do_not_wait_for_each_other`
  - 旧会话默认原样接着跑。 `open_without_overrides_writes_nothing_new`、`reopen_reads_v0_1_0_log`、`missing_tool_still_opens`
  - 明说要换才换，换了有记录。 `open_without_overrides_writes_nothing_new`、`switch_tools_then_reopen_plain`、`only_changed_names_are_recorded`
  - 工具不管哪来的，开关写法一样。 `visible_table`、`plan_names_every_tool_and_server`
  - 一个工具里面再叫别的工具，照样过闸门、能停下来等你。 `waiting_inside_keeps_the_parent_running`
  - 扩展在调模型前能看到要发什么。 `hook_sees_view`、`view_is_after_compaction`
  - 它加的话标明来源，也能只加这一次。 `runtime_does_not_add_source_line`、`extension_message_gets_a_source_line`、`once_is_not_in_next_request`、`permanent_injection_stays`
  - 批准过的动作跑之前再查一遍。 `recheck_denies_after_revoke`、`recheck_view_is_fresh`、`recheck_failure_is_a_denial`
  - 写进日志的每段文字、每张图都先过同一道处理。 `server_images_pass_the_hooks_first`、`rejected_image_not_stored`
  - 密钥真值换成 `[secret:名字]`，你文件里的真值不会因此被改坏。 `known_secret_never_on_disk`、`env_file_roundtrip`、`marker_restored_after_restart`、`marker_is_restored_exactly`
  - 工具和扩展能自己问模型，钱算在这次会话里。 `tool_model_usage_in_result`、`hook_model_usage_custom`、`hook_model_cost_is_counted`
  - 不开会话也能问一次，要 JSON 就给 JSON。 `one_shot_picks_the_model`、`one_shot_reads_fenced_json`、`one_shot_bad_json_is_not_error`
- **卡**：批 1：B01 B02 B03 B04 B05 B06 B07；批 2A：B30 B43。

### 4.2 配置和装配

读全局、项目两层配置，合成一份；改了热换，开着的对话不受影响；读不懂时用上一份能用的。每个项目一份 `App`，按内容摘要认；登记表是唯一的插口，自带的和你加的走同一个门。

- **怎么做**：第 6 节 装配搬进库 {#base-6}；第 7 节 一本目录和配置 {#base-7}。用一部分：`toml`（一期已有）。要写的：合并、热换、停用名单、装配，其中一部分是从命令行搬过来，约 1,520 行。
- **在哪测**：`linux`；`macos`（B10 B11 B12 B13 B14 B31）；`windows`（B10 B11 B12 B13 B14 B31）。14 个测试文件，145 个用例：正常 85、出错 32、断电 6、不许误伤 22。
- **先失败的**，如：`snapshot_copy_crash_points`、`write_crash_points`、`off_file_crash_points`、`load_reports_all_problems`、`two_problems_in_one_file_sorted_by_line`、`unknown_key_suggests`。
- **不许误伤**，如：`v0_1_0_files_still_load`、`written_env_lifts_the_no_shell_rule`、`unprobed_env_is_not_blocked`。
- **做完的标准**：
  - 读配置、建名字表、合并只有一份代码。 `cli_gateway_doctor_same_digest`、`dash_p_and_a_task_get_the_same_setup`
  - 改配置、装包、换密钥都不用重启。 `config_change_does_not_lock_an_open_chat`、`rotate_applies_next_call`、`pack_added_while_running_needs_no_restart`
  - 你信任过的项目，后来多了会跑程序、会放宽的设置，先用旧的，问你一次。 `pulled_hook_waits_for_your_yes`
  - 十四类能力都能列、能查、能停。 `catalog_has_all_kinds`、`missing_shows_what_is_missing`、`off_covers_every_kind`
  - 改配置先查再写，能退回。 `set_bad_value_not_written`、`set_keeps_comments`、`edit_conflict_is_detected`、`undo_restores`
  - 用真的程序走 3 遍（步骤在附表）。
- **卡**：批 1：B10 B11 B12 B13 B14；批 2A：B46；批 4：B31 B35。

### 4.3 密钥

从环境、文件、外部命令取；它取出来用过的真值（8 个字以上），写日志、发给模型前都换成记号。一条 `cmd = "op read …"` 就能接 1Password、sops、age、系统钥匙串。

- **怎么做**：第 8 节 密钥 {#base-8}。用一部分：外部命令 `op` `sops` `age` `security` `secret-tool`；关回显用 `crossterm`。要写的：取、存、轮换、遮盖，约 330 行。
- **在哪测**：`linux`；`macos`；`windows`。4 个测试文件，32 个用例：正常 21、出错 5、不许误伤 6。
- **先失败的**，如：`cmd_timeout`、`names_that_differ_only_in_case_are_refused`、`host_mismatch_is_problem`、`secret_never_in_error`、`secret_set_reads_stdin_not_args`。
- **不许误伤**，如：`wide_permission_tightened`、`expired_secret_still_used`、`no_hosts_no_limit`。
- **做完的标准**：
  - 密钥可以来自环境变量、只有你能读的文件、外部命令。 `three_sources`、`wide_permission_tightened`、`cmd_timeout`
  - 同一家能有几个账号。 `two_accounts_same_vendor`
  - 换了、删了，下一次调用就生效。 `rotate_applies_next_call`
  - 用真的程序走 1 遍（步骤在附表）。
- **卡**：批 1：B15 B36。

### 4.4 能力包

一个文件夹装下工具、技能、角色、流程、检查；能装、停、升级、回退、卸干净。包就是文件，不用重新编译；装之前先看清它要什么权限；能从 Claude Code 插件、Agent Plugins 的格式导入。

- **怎么做**：第 9 节 能力包 {#base-9}。用一部分：公开格式：`SKILL.md`、Claude Code 插件、Agent Plugins；`semver`。要写的：清单、检查、装配、回退，约 1,820 行。
- **在哪测**：`linux`；`macos`；`windows`。17 个测试文件，245 个用例：正常 125、出错 72、断电 10、不许误伤 38。
- **先失败的**，如：`crash_table`、`purge_crash_then_again`、`disable_cut_in_the_middle_never_keeps_the_yes`、`missing_required_field_table`、`every_key_has_a_reader`、`unknown_error_kind_is_refused`。
- **不许误伤**，如：`unknown_key_only_warns`、`changed_pack_does_not_block_others`、`skill_only_pack_no_prompt`。
- **做完的标准**：
  - `openagent pack add <目录>`，看清它要什么权限，点头就能用。 `add_prompt_text`、`asks_once_with_the_whole_list`、`add_enable_use_remove`
  - 能停、固定、回退、删干净。 `disable_hits_open_session`、`upgrade_same_permission_is_silent`、`rollback_no_prompt`、`remove_keeps_data_unless_purge`
  - 官方的、你自己的都是同一种目录。 `official_pack_enabled_by_name`、`web_pack_passes_common_tests`、`data_pack_passes_common_tests`、`add_enable_use_remove`
  - npm、PyPI 上的命令行也一样装，版本锁死。 `exact_version_is_installed_and_locked`
  - 会在后台留一个进程的命令行，点一次头以后能一条条用下去，会话关了就收干净。 `missing_program_is_installed_with_one_click`
  - 包的程序只拿得到清单里写明的网址、文件和钥匙。 `pack_sees_only_what_it_wrote_down`、`undeclared_net_means_offline`、`unlisted_secret_blocks_only_that_item`
  - 升级多要一样，先停下问你。 `upgrade_asks_about_a_key_a_hook_or_a_setup`
  - 不会 Rust，也能抄一份样板写个插件，自己先测一遍。 `every_kind_passes_its_own_check`
  - 用真的程序走 10 遍（步骤在附表）。
- **卡**：批 1：B21 B22 B23 B25 B48；批 2A：B27 B41 B42 B45 B47 B49；批 2B：B51 B52。

### 4.5 脚本钩子和第三方入口

不写 Rust 也能在四个时刻插一脚；写 Rust 的，用公开接口编自己的程序。脚本从标准输入收 JSON、从标准输出回话，和 Claude Code 的钩子一个用法；`main_with(args, extra)` 是给写 Rust 的人的入口。

- **怎么做**：第 2.2 节 工具可见范围 {#base-2-2}；第 10 节 技能、命令、脚本钩子、第三方代码 {#base-10}。全部自己写。要写的：四个关口、超时、一行 JSON 的收发，约 950 行。
- **在哪测**：`linux`；`macos`；`windows`（B26）。3 个测试文件，39 个用例：正常 22、出错 9、不许误伤 8。
- **先失败的**，如：`append_outside_tool_results_is_ignored`、`hook_failure_kinds`、`pack_hook_cannot_write_outside`、`project_config_cannot_escape_through_a_hook`、`submitted_results_pass_the_script_too`。
- **不许误伤**，如：`hook_crash_denies_once`、`turned_off_pack_takes_its_hook_along`、`host_hook_of_a_pack_runs_after_your_yes`。
- **做完的标准**：
  - 放个文件夹多一项技能，放个 `.md` 多一条命令，写个脚本能插进四个关口，会 Rust 的在自己仓库里加工具。 `disabled_skill_not_listed_but_kept`、`slash_table`、`hook_stdin_shape_table`、`main_with_runs_like_main`
  - 用真的程序走 1 遍（步骤在附表）。
- **卡**：批 2A：B26 B29。

### 4.6 角色、命令、技能、提示词

`agents/*.md`、`commands/*.md`、`SKILL.md` 三种文件，写了就能用。技能先只给名字和一句话，用到才读全文。

- **怎么做**：第 7.2 节 配置键、角色、命令 {#base-7-2}；第 10.1 节 技能 {#base-10-1}；第 11 节 提示词 {#base-11}。用一部分：`SKILL.md` 的公开格式。要写的：读法一期已有，这次修“一个值写成几行，后面几行丢了”。
- **在哪测**：`linux`；`macos`（B24）；`windows`（B24）。4 个测试文件，37 个用例：正常 26、出错 7、不许误伤 4。
- **先失败的**，如：`every_role_key_has_a_reader`、`role_file_errors_table`、`project_role_cannot_replace_yours`、`command_file_cannot_grant`、`skill_missing_bin_reported`。
- **不许误伤**，如：`two_new_efforts_are_read`、`skill_with_everything_in_place_is_listed`、`skill_unknown_key_loads`。
- **做完的标准**：
  - 通用的规矩一份，编程和一般办事各加几句。 `prompt_by_role`、`prompt_auto_git`
  - 调用次数接近 Pi，不再绕路写脚本。 `too_many_calls_fails_the_prompt_change`
  - 用真的程序走 1 遍（步骤在附表）。
- **卡**：批 1：B16 B20 B24。

### 4.7 对话和命令行

打字聊天；批准菜单；收后台消息；粘贴多行算一条。只在终端里才开输入行，管道、脚本照旧一行一条。

- **怎么做**：第 10.2 节 斜杠命令 {#base-10-2}；第 13 节 命令行 {#base-13}；第 15 节 对话里的收尾、消息、总停、批准 {#base-15}。用一部分：`reedline 0.53.0`（先过试验 T15）；`crossterm`。要写的：输入行接线；菜单、命令、收信、收工，约 500 行。
- **在哪测**：`linux`；`macos`（B37 B38 B17 B28 B33 B34 B44）；`windows`（B37 B38 B17 B28 B33 B34 B44）。11 个测试文件，146 个用例：正常 82、出错 28、断电 11、不许误伤 25。
- **先失败的**，如：`sigterm_restores_terminal`、`killed_with_a_queued_line_keeps_it_in_history`、`result_file_is_never_half_written`、`sandbox_shell_told_to_use_tool`、`session_shell_denied_says_how`、`private_chat_not_in_history`。
- **不许误伤**，如：`own_terminal_is_the_user`、`sandbox_shell_can_still_list`、`half_typed_text_survives_message`。
- **做完的标准**：
  - 外面的程序能把它当一次函数调用。 `job_file_equals_flags`、`prompt_from_stdin`、`result_written_on_failure`、`request_id_twice_runs_once`
  - 对话里能换模型、压缩、停、撤。 `model_switch_in_chat`、`compact_stop_resume`、`model_is_told_after_undo`、`undo_and_cost_call_shared_functions`
  - 粘 20 行是一条消息。 `paste_three_lines_is_one_message`、`windows_paste_burst_is_one`
  - 上箭头翻以前说过的。 `up_arrow_recalls_last`
  - 打到一半来了后台的话，打的字还在。 `half_typed_text_survives_message`、`mail_arrives_at_prompt`
  - 它正在跑，你也能说话：回车当场告诉它，Alt+回车等它做完再说。 `typing_while_it_works_steers`、`alt_enter_waits_until_done`、`stop_gives_back_what_was_not_sent`
  - 没说话就停会自己补一句。 `silent_stop_asks_once`
  - 后台的结果自己回来。 `mail_arrives_at_prompt`、`mail_waits_for_approval`、`reconnect_after_lost_subscription`、`mail_acked_after_reopen`
  - 总停一秒内停下。 `stop_all_cancels_within_a_second`、`stop_all_wakes_the_prompt`
  - 批准能选“以后都行”。 `menu_flow_choice_saves_grant`、`batch_is_answered_together`
  - 密钥遮着输。 `hidden_input_not_echoed`、`secret_asked_in_chat`、`yes_no_key_ask_reads_no_value`
  - 没写价格的模型也能用。 `unknown_price_model_runs`
  - 用真的程序走 8 遍（步骤在附表）。
- **卡**：批 1：B17 B33 B34 B37 B38；批 2A：B28 B44；批 2B：B32。

### 4.8 会话日志

一期的日志照用；加上全列、删除、抹掉正文、分支。一个会话一个 JSONL 文件，抹掉的地方留着编号和结构。

- **怎么做**：第 12 节 存储和会话列表 {#base-12}；第 13.3 节 对话里的命令 {#base-13-3}。全部自己写。要写的：三个改动，约 1,790 行。
- **在哪测**：`linux`；`macos`（B18 B53 B19 B54 B56）；`windows`（B18 B53 B19 B54 B56）。14 个测试文件，127 个用例：正常 66、出错 29、断电 12、不许误伤 20。
- **先失败的**，如：`delete_crash_points`、`erase_crash_points`、`typed_lines_crash_points`、`delete_locked_refused`、`erase_locked_or_unknown`、`doctor_uses_same_problems`。
- **不许误伤**，如：`erased_session_still_opens`、`list_with_1000_sessions_uses_cache`、`recent_fifty_leave_old_months_alone`。
- **做完的标准**：
  - 会话列表能看标题、状态、花费、来源。 `session_list_prints_title_state_cost_source`、`row_title_source_and_cost`
  - 能删、能抹掉一段正文。 `delete_removes_session`、`session_delete_and_export`、`erase_keeps_structure`、`erase_covers_summary`
  - 换存储只改一行配置。 `store_name_from_config`、`old_session_found_in_its_own_store`
  - 临时对话关掉就删。 `closing_deletes_and_says_what_stays`、`temporary_chat_leaves_no_words_in_the_books`
  - 断电留下的，下次开机也删。 `killed_temporary_chat_is_gone_next_time`、`restart_clears_what_was_left`
  - 它已经发出去的、写进项目的照留，关的时候列一句。 `closing_deletes_and_says_what_stays`、`left_line_table`
  - 在 ChatGPT、Claude、Claude Code、Codex 里聊过的搬进来，看得到、搜得到，能从那里接着聊。 `chatgpt_zip_comes_in`、`claude_export_comes_in`、`coding_agents_folders_come_in`、`imported_words_are_found`、`go_on_in_a_copy`
  - 同一份导两遍，不会多出来。 `same_export_twice_changes_nothing`、`import_cut_at_every_step`
  - 旧对话里的话，不当成你现在的吩咐。 `old_words_are_not_yours`
  - 一处看全这个对话读过什么：文件、网页、记忆、旧对话、连着的服务、你传的附件，各带级别和时刻。 `every_kind_shows_once`、`list_is_printed_like_this`
  - 不想让它再用的，点一下，读到的原文就抹掉，它也不会再去读这一份（项目里的脚本、编译照样能打开它，要彻底挡住，用 `openagent allow withdraw <路径>`）。 `dropped_text_is_gone_and_stays_out`、`dropped_memory_stays_out_here`
  - 用真的程序走 6 遍（步骤在附表）。
- **卡**：批 1：B18 B19 B53；批 2A：B57；批 4：B54 B55 B56 B58。

### 4.9 使用说明

六份短文档，加一份“怎么自己加东西”。文档里的每条命令都拿真的参数解析过一遍，对不上就红。

- **怎么做**：第 13.5 节 使用说明（第 4 批） {#base-13-5}。全部自己写。要写的：文档和一个测试。
- **在哪测**：`linux`。2 个测试文件，12 个用例：正常 8、出错 2、不许误伤 2。
- **先失败的**，如：`made_up_command_is_named`、`firewall_recipe_only_asks`。
- **不许误伤**，如：`placeholders_and_output_are_skipped`、`firewall_recipe_leaves_normal_calls_alone`。
- **做完的标准**：
  - 新来的人照着做，每条命令都跑得通；想加自己的东西，照《怎么自己加》一次就成。 `every_guide_command_really_runs`、`guide_shows_exactly_what_ran`
  - 装好以后照着说明书能做成事。 `start_guide_gets_the_first_job_done`
  - 说明书里的命令一条都不会敲错。 `every_guide_command_parses`、`made_up_command_is_named`
  - 用真的程序走 2 遍（步骤在附表）。
- **卡**：批 4：B39 B40。

## 5 隔离和环境

命令在哪跑、能碰什么、跑完收干净。7 个模块，37 张卡，572 个用例。设计：`03_怎么做/box.md`。
整块的标准：下表就是验收标准。√ = 直接成：不许弹窗，也不许失败。

### 5.1 本机隔离：macOS、Linux

工作区能写，私钥、云账号和浏览器登录看不见（`gh`、npm 这类登录默认看得到，谨慎档才藏），网络照常或按名单。一份路径规则，换算成 macOS 的规则文字和 Linux 的参数；`git commit`、装依赖、起本地服务照常。

- **怎么做**：第 2 节 开工前定好范围 {#box-2}；第 3 节 能写哪、看不到哪 {#box-3}；第 4 节 macOS 的隔离 {#box-4}；第 5 节 Linux 的隔离 {#box-5}；第 8.2 节 收紧 {#box-8-2}；第 12.3 节 时限和退回 {#box-12-3}。用一部分：系统的 `sandbox-exec`、发行版的 `bwrap`、`landlock 0.4.8`（只管抽象 socket）、`systemd-run`（Linux 上限内存、CPU）。要写的：路径规则、换算、隔离里的帮手，约 860 行。
- **在哪测**：`linux`；`macos`（E01 E33 E02 E03 E06 E07 E29 E26 E38 E28 E31 E34）；`windows`（E01 E02 E03 E26 E38 E28 E31 E34）；`tools`（E29）。20 个测试文件，217 个用例：正常 78、出错 73、断电 10、不许误伤 56。
- **先失败的**，如：`put_killed_leaves_old_file`、`os_bwrap_parent_killed_no_leftover`、`reopen_uses_current_config`、`view_config_hide_beats_spec_write`、`symlink_and_segments_are_compared_right`、`resolve_text_for_each_answer`。
- **不许误伤**，如：`prompt_text_that_looks_like_subcommand_still_chats`、`git_dir_in_root_stays_writable_for_commands`、`dot_github_still_writable`。
- **做完的标准**：
  - 会话开始前，能写哪、看不到哪、网络、限额、谁的，都定在它自己的环境对象里。 `sb17_parallel_sessions_do_not_mix`、`sb13_revoked_folder_is_closed`、`own_data_dir_mostly_hidden`、`limits_need_container`
  - 第一个进程起来就受限。 `sb11_first_process_is_confined`
  - `read`、`write`、`edit` 和命令行看到的边界一样。 `sb01_read_only_what_is_allowed`、`sb02_writes_stay_inside`、`private_key_hidden_pub_visible`、`write_outside_needs_ok`
  - 命令、包带来的 MCP、后台进程、浏览器都受限。 `sb02_writes_stay_inside`、`job_stays_inside_the_box`、`pack_mcp_confined`、`careful_browser_uses_proxy`
  - 两个会话的临时文件、登录状态互相看不到。 `sb03_two_sessions_cannot_read_each_other`、`sb03_two_containers_are_apart`、`default_has_no_identity_and_forgets`、`identity_is_held_by_one_session`
  - 不同项目用不同的档、环境、网络、审批规则。 `workspace_longest_path_wins`、`workspace_path_is_normalized`、`workspace_sets_env_and_rules`
  - 常用工具不用任何配置就能写自己的缓存。 `cargo_build_with_empty_registry`、`rw_expands_env_and_home`、`os_seatbelt_daily`、`os_bwrap_daily`
  - 私钥、云账号、浏览器登录、我们自己的令牌读不到。 `private_key_hidden_pub_visible`、`hide_set_three_lists`、`own_data_dir_mostly_hidden`、`sandbox_cannot_read_browser_logins`
  - 别的照常读。 `read_outside_root_ok`、`sb01_read_only_what_is_allowed`、`os_seatbelt_daily`、`os_bwrap_daily`
  - 你自己配的服务照旧在隔离外跑。 `everything_else_is_as_before`、`old_servers_start_without_a_new_line`
  - agent 读不到的那几处，它替 agent 也读不到。 `a_server_outside_cannot_see_your_keys`
  - 命令在 `/usr/bin/sandbox-exec` 里跑，内核按规则文件拦。 `seatbelt_argv_is_exact`、`os_seatbelt_daily`
  - 装了系统包 `bubblewrap` 就能用，不要 root。 `trial_linux_bwrap_profile_is_enough`、`os_bwrap_daily`、`probe_missing_bwrap_names_package`
  - 默认的隔离也限得住：一条命令吃光内存，死的是它自己，旁边的命令和主程序照常。 `os_limit_memory_kills_only_that_command`
  - 限不住的机器当场说缺什么、怎么补。 `cannot_limit_says_what_is_missing`
  - 会话中途能从“通”变“名单”再变“断”，不能反过来。 `narrow_applies_next_command`、`reopen_after_narrow`、`narrow_cannot_widen`
  - 用真的程序走 10 遍（步骤在附表）；从头到尾的场景 X22。
- **卡**：批 0：E01 E33；批 1：E02 E03 E04 E05 E06 E07 E28 E29 E31 E34；批 2A：E38；批 4：E26。

### 5.2 容器和更强隔离

Windows 走容器或 WSL2；要更强的换 gVisor、Kata、苹果 `container`。拼命令行参数，容器带标签认领，崩了能收。

- **怎么做**：第 6 节 容器 {#box-6}；第 7 节 更强隔离 {#box-7}；第 15 节 镜像和一次性准备 {#box-15}。直接用：`docker`、`podman`、苹果 `container`、gVisor 的 `runsc`；限内存、CPU 用引擎自己的参数。要写的：拼参数、认领、收走。
- **在哪测**：`linux`；`macos`（E09 E10）；`windows`（E09 E10）。6 个测试文件，58 个用例：正常 27、出错 19、断电 5、不许误伤 7。
- **先失败的**，如：`container_put_interrupted_keeps_old`、`os_container_killed_host_is_cleaned`、`kept_home_survives_a_killed_host`、`container_sees_only_mounts`、`container_hides_inside_mount`、`container_docker_socket_needs_own_config`。
- **不许误伤**，如：`container_args_without_limits`、`os_container_git_and_build`、`os_container_files_owned_by_user`。
- **做完的标准**：
  - 写 `env = "container"`，命令全在一个一次性的容器里跑：没挂的看不到，超了限额只死它自己，用完就删。 `sb01_undeclared_is_unreadable_in_container`、`os_container_oom_named`、`container_close_order`、`container_starts_on_first_command`
  - 装进家目录的，同一个任务再开还在。 `kept_home_comes_back`
  - 两条能走通的路，各要改一行配置。
  - 角色、流程里写明要什么程序、准备命令，第一次做，以后直接用。 `prepare_keys_come_from_role_flow_and_config`、`flow_defaults_reach_the_session`、`setup_from_untrusted_project_is_ignored`、`setup_runs_once`、`missing_program_named`
  - 用真的程序走 5 遍（步骤在附表）。
- **卡**：批 1：E09 E10 E11；批 2A：E24；批 3：E25。

### 5.3 环境写成一个文件

写一个文件，命令就换台机器、换家沙盒跑；断了线说不清的不当失败。接在命令前面的一段；脚本和密钥走标准输入的头，退出码从末行认；那边得看得到同一个目录、路径也一样；看不到的不接，改用 `[remote.<名字>]`。

- **怎么做**：第 7.1 节 换一种环境：写一个文件 {#box-7-1}。用一部分：各家自己的命令行、`ssh`、`docker exec`。要写的：前缀怎么接、怎么停、怎么收，约 330 行。
- **在哪测**：`linux`；`macos`；`windows`。2 个测试文件，21 个用例：正常 10、出错 8、断电 1、不许误伤 2。
- **先失败的**，如：`machine_left_by_a_killed_host_is_closed`、`a_dropped_line_is_not_a_failure`、`keys_never_show_in_the_process_list`、`open_failures_are_named`。
- **不许误伤**，如：`two_line_file_is_enough`、`own_file_needs_no_consent`。
- **做完的标准**：
  - 写一个文件，命令就换个地方跑：别的机器、别家的沙盒都行，不用编程序。 `both_ways_to_join_a_command`、`two_line_file_is_enough`
  - 做不到的当场说，断了线不装作失败。 `environment_never_loosens_quietly`、`a_dropped_line_is_not_a_failure`
  - 用真的程序走 2 遍（步骤在附表）。
- **卡**：批 2B：E37。

### 5.4 出网和密钥转发

默认能上网；要收紧时按名单；钥匙默认不进隔离：这个项目存的，它要了才给这条对话的命令，别的项目存的、读过外面内容以后要的，先给假口令，由转发口换上真的。转发口只认你登记过的主机，看不见加密内容。

- **怎么做**：第 8 节 网络：通、名单、断 {#box-8}；第 9 节 密钥怎么给到命令 {#box-9}；第 16 节 主程序自己上网 {#box-16}。全部自己写。要写的：名单代理、带钥匙的转发口、主程序上网的检查，约 640 行。
- **在哪测**：`linux`；`macos`（E30 E13 E14 E15）；`windows`（E30 E13 E14 E15）。6 个测试文件，94 个用例：正常 35、出错 33、断电 5、不许误伤 21。
- **先失败的**，如：`agent_dies_with_the_host`、`reopen_after_narrow`、`proxy_gone_command_fails_closed`、`passphrase_key_is_listed_not_added`、`guard_v4_mapped_v6`、`guard_redirect_to_metadata`。
- **不许误伤**，如：`a_working_agent_is_left_alone`、`no_keys_no_agent`、`chat_without_the_service_can_push_over_ssh`。
- **做完的标准**：
  - 平衡档不管网络。 `resolve_table`
  - 谨慎档只能连名单里的域名，连别的会告诉你怎么放行。 `resolve_table`、`sb05_list_and_redirects`、`proxy_denied_line`
  - 默认一把钥匙都不进隔离。 `main_process_keys_do_not_get_in`、`private_key_hidden_pub_visible`、`child_env_names_table`、`exec_args_keep_values_out`
  - 要用钥匙的命令走本机转发口，由主程序加上。 `key_route_adds_header`、`key_not_in_child_env`、`stand_in_works_in_any_header`、`key_route_works_when_network_off`
  - 抓网页、回调、下载、远程 MCP 用同一个客户端。 `only_the_net_module_builds_a_client`、`guard_stops_metadata_and_private`、`redirect_to_metadata_is_blocked`、`sign_in_cannot_reach_the_metadata_address`
  - 网页骗不动它去碰云凭证地址或我们自己的控制口。 `guard_redirect_to_metadata`、`guard_dns_changes_between_hops`、`guard_own_port_never_opens`、`guard_v4_mapped_v6`
  - 它做的网页，它自己打得开、看得到，也能印成 PDF、截图。 `agent_opens_its_own_page`
  - 页里藏的本机文件一个也带不出来。 `printed_page_cannot_carry_your_files`
  - 用真的程序走 6 遍（步骤在附表）。
- **卡**：批 1：E12 E13 E14 E15 E30；批 2A：E36。

### 5.5 探测和准备

看这台机器能用哪种隔离；依赖装一次，下次直接用。探测真跑一条小命令，不猜。

- **怎么做**：第 2.3 节 分几级，怎么选 {#box-2-3}；第 13 节 探测 {#box-13}。全部自己写。要写的：看这台机器有哪种隔离；依赖装一次，约 260 行。
- **在哪测**：`linux`；`macos`；`windows`。4 个测试文件，69 个用例：正常 25、出错 24、断电 3、不许误伤 17。
- **先失败的**，如：`backend_gone_refuses_restore`、`setup_killed_midway_reruns`、`pack_containers_gone_after_kill`、`probe_runs_it_not_just_looks`、`probe_missing_bwrap_names_package`、`probe_other_rows`。
- **不许误伤**，如：`proc_mount_refused_is_retried_without_it`、`bwrap_that_works_in_a_container_is_used`、`probe_old_bwrap_still_ok`。
- **做完的标准**：
  - 条目里的八级都有写法，用不了时知道缺什么。 `chat_session_starts_no_process`、`os_gvisor_dmesg_says_gvisor`、`remote_passes_the_executor_suite`、`sandbox_unavailable_names_fix`
  - `openagent doctor` 一行一档：能不能用、缺什么、怎么装。 `doctor_prints_each_isolation_level`、`isolation_missing_names_install_command`
  - 用真的程序走 2 遍（步骤在附表）。
- **卡**：批 1：E16 E17；批 2A：E27。

### 5.6 工作副本

几个 agent 各改各的副本，最后合回来，撞了说清楚。整份复制（系统支持时瞬间完成），不碰你的仓库索引。

- **怎么做**：第 14 节 工作区副本 {#box-14}。用一部分：三方合并用 `git merge-file`。要写的：建、比、合。
- **在哪测**：`linux`；`macos`（E18）；`windows`（E18）。2 个测试文件，32 个用例：正常 13、出错 8、断电 3、不许误伤 8。
- **先失败的**，如：`open_killed_midway_rebuilds`、`merge_crash_at_every_step`、`conflict_marking_crash_is_safe`、`open_at_missing_savepoint_says_so`、`main_program_never_runs_git_in_copy`、`export_refuses_outside_link`。
- **不许误伤**，如：`uncommitted_changes_in_copy`、`copy_without_git_works`、`undeclared_file_listed`。
- **做完的标准**：
  - 一个写手直接在你的项目里改。 `one_writer_works_in_place`
  - 两个以上同时改，各拿一份副本，做完自动合回来。 `second_writer_gets_a_copy_and_merges`、`merge_two_writers_different_files`
  - 撞了先让写它的 agent 自己改。 `conflict_goes_back_to_the_same_session`
- **卡**：批 1：E18 E19。

### 5.7 进程和清理

超时、取消、被杀以后，一个进程、一个容器都不留（macOS 上自己脱离进程组的，强杀后可能留下）；命令能放后台。一个小看门进程；锁文件判断主人还在不在。

- **怎么做**：第 10 节 后台进程 {#box-10}；第 11 节 bash 加固 {#box-11}；第 12 节 生命周期：租约、强杀不残留、清理 {#box-12}。用一部分：`nix`、标准库的文件锁、`process-wrap`（一期已有）。要写的：看门进程、租约、清理、后台表。
- **在哪测**：`linux`；`macos`（E08 E20 E21 E23 E32）；`windows`（E08 E20 E21 E23 E32）。9 个测试文件，81 个用例：正常 27、出错 23、断电 10、不许误伤 21。
- **先失败的**，如：`os_kill9_host_no_orphans`、`os_kill9_host_container_removed`、`real_program_reap_kills_what_was_listed`、`hung_container_engine_does_not_block_ready`、`refused_container_engine_is_waited_for_too`、`reaper_ignores_garbage_lines`。
- **不许误伤**，如：`chat_session_starts_no_process`、`lease_live_instance_untouched`、`second_instance_does_not_clean_first`。
- **做完的标准**：
  - `bash` 带 `background: true` 返回一个编号。 `bash_background_returns_id`
  - 进程退出时原来的会话自动收到一条消息。 `job_exit_wakes_session`
  - 会话关了它就停。 `os_job_gone_after_host_kill`
  - 超时、输出照一期。 `bash_old_args_unchanged`、`old_local_env_unchanged`
  - 多三个参数。 `bash_new_args_are_checked`、`bash_hosts_reach_the_env`、`bash_outside_runs_on_host`、`bash_background_returns_id`
  - 失败时告诉模型下一步怎么走。 `bash_hint_after_eperm`、`daily_brew_blocked_with_way`、`bash_hint_when_no_ssh_agent`、`sb05_list_and_redirects`
  - 正常结束、取消、被强杀，都不留进程、容器、挂载、临时目录。 `soak_one_round_leaves_nothing`、`soak_goes_red_without_cleanup`、`os_kill9_host_no_orphans`、`sweep_cleans_dead_instance`
  - 用真的程序走 4 遍（步骤在附表）。
- **卡**：批 1：E08 E20；批 2A：E21 E22 E23 E32。

## 6 动作、授权、撤回

认出“这是在干什么”，决定放、问、还是拦；改错了能撤回。4 个模块，26 张卡，515 个用例。设计：`03_怎么做/act.md`。

### 6.1 认出这是在干什么

读、改自己的、往外发、花钱、删外面的、改权限……十来类。工具自己报；命令按表认；每一行都带正例反例，加一行当场知道认不认得。

- **怎么做**：第 1 节 先列一天里的 40 个动作 {#act-1}；第 2 节 动作分四级 {#act-2}；第 5 节 一次判断和一次批准 {#act-5}；第 10 节 别让人批到麻木 {#act-10}。全部自己写。要写的：类别、命令表、归类函数、每行的正反例，约 1,800 行。
- **在哪测**：`linux`；`macos`（P23 P07 P12 P21 P24 P25）；`windows`（P23 P07 P12 P21 P24 P25）。19 个测试文件，231 个用例：正常 76、出错 62、断电 11、不许误伤 82。
- **先失败的**，如：`ask_not_written_twice_after_reopen`、`approval_used_once_after_restart`、`restart_between_approve_and_run`、`delete_draft_is_delete_create_draft_is_draft`、`send_draft_is_send_not_draft`、`sql_drop_in_query_tool_asks`。
- **不许误伤**，如：`sql_words_in_quotes_or_names_stay_read`、`search_query_is_not_sql`、`write_tmp_and_cache_no_ask`。
- **做完的标准**：
  - 下表就是验收标准。 `daily_40_balanced`、`daily_40_free`、`daily_40_careful`、`local_only_never_reaches_cloud`
  - 放 = 直接做。 `daily_40_no_extra_asks`
  - 记 = 直接做，留回执（命令行的回执是什么，见 P-94）。 `outward_calls_leave_a_receipt`、`only_outward_and_final_get_a_row`、`results_in_the_log_settle_the_row`
  - 问 = 问一次，能选“以后都行”（付款除外，P-34）。 `second_time_is_quiet`、`pick_and_suggest_table`、`pay_grant_needs_flow_and_max_from_anywhere`
  - 拦 = 不做，给办法。 `cli_allow_from_agent_is_blocked`、`every_way_works`、`deny_rule_beats_grant_and_names_the_line`
  - 没人在场时，“问”进待办，别的步骤照跑（`ledger.md` 7 节）。 `agent_step_is_queued_and_goes_on`、`rest_of_the_graph_runs_while_one_step_waits`
  - 类别按有隔离写。
  - 没有隔离时（放手档、3.3），没命中命令表的命令从 `run` 变成 `outside`，别的不变（P-7）。 `same_commands_without_isolation`、`daily_40_free`、`internal_tools_are_local`
  - 每次工具调用算出一个类别，写进日志、待办、`explain`。 `ask_record_golden`、`explain_past_call`
  - 工具、插件、浏览器、自动化走同一个函数。 `imported_plugin_tool_is_judged_like_any_other`、`same_answer_chat_cron_flow`
  - 同一个路径，内置工具、MCP、命令行工具、包的程序来碰，答案都一样。 `a_server_cannot_read_what_the_chat_cannot`、`write_outside_asks_like_the_builtin`
  - 同类的事批一次管一段时间。 `second_time_is_quiet`、`new_wording_same_person_no_ask`、`session_grant_expires_after_30_days`、`no_sandbox_cargo_asked_once`
  - 你能看到自己被打断了多少次，照建议减少。 `stats_numbers`、`one_line_per_answer`、`third_approval_suggests_standing`
  - 用真的程序走 5 遍（步骤在附表）。
- **卡**：批 1：P02 P03 P07 P12 P23；批 2A：P18 P19 P21 P24 P25；批 3：P20。

### 6.2 授权、权限档、批准绑定

三档预设；答过“以后都行”的下次不问；批的是 A 就只能做 A。批准绑定动作的摘要，改一个字就作废；每次都说得出是哪条规则、怎么放行。

- **怎么做**：第 2.5 节 你来改判 {#act-2-5}；第 3 节 三档预设 {#act-3}；第 4 节 授权 {#act-4}；第 5.1 节 判断的顺序 {#act-5-1}；第 7 节 跑到一半要密钥 {#act-7}；第 9 节 被挡住时给出路 {#act-9}。全部自己写。要写的：判断顺序、授权文件、绑定、收回、说清楚，约 1,500 行。
- **在哪测**：`linux`；`macos`（P04 P05 P22 P06 P11 P16）；`windows`（P04 P05 P22 P06 P11 P16）。11 个测试文件，143 个用例：正常 63、出错 39、断电 5、不许误伤 36。
- **先失败的**，如：`crash_between_temp_and_rename_keeps_old`、`crash_during_restore_then_again`、`gate_rerun_same_answer`、`unknown_class_names_nearest`、`password_grant_covers_nothing_else`、`pay_without_amount_not_covered`。
- **不许误伤**，如：`old_profiles_same_verdicts`、`builtin_profile_names_are_not_checked`、`new_wording_same_person_no_ask`。
- **做完的标准**：
  - 改一个词就换一档。 `explain_config_names_every_source`、`resolve_table`、`switching_preset_only_reopens_when_needed`
  - 每档的规则是一份能打开看的文件。 `explain_preset_prints_the_rules_file`、`user_profile_file_overrides_builtin`
  - 你答过的“以后都行”都在一个能手改的文件里，每条写着给谁、对什么、到什么时候、从哪次批准来的。 `grant_that_cannot_be_saved_leaves_the_ask_open`、`hand_edit_is_seen`、`add_every_option`
  - 对话、后台、定时、流程、子 agent、直接工具步骤，走的是同一个函数。 `same_answer_chat_cron_flow`、`needs_approval_still_stops`
  - 同样的输入永远同样的答案。 `gate_rerun_same_answer`、`same_answer_chat_cron_flow`
  - 缺钥匙时 agent 说要什么、给谁用、为什么。 `secret_asked_and_used`、`ask_user_follows_all_three_answers`
  - 你在终端或网页上遮着输。 `secret_typed_on_the_page_stays_hidden`
  - 它只知道名字和“好了”。 `secret_asked_and_used`
  - 任何拦截都是同一种写法，办法照抄就能用。 `every_way_works`、`max_data_way_works`
  - `openagent explain` 说清一个动作会怎样、为什么。 `explain_golden`、`explain_verdict_words`、`explain_past_call`
  - 用真的程序走 6 遍（步骤在附表）。
- **卡**：批 1：P01 P04 P05 P06 P10 P11 P22；批 2A：P16。

### 6.3 来源标签和收回材料

读过外面内容、碰过私人数据、又要往外发，三样凑齐才多问一次；给错了的材料能收回来。标签跟着材料走，不靠模型自觉。

- **怎么做**：第 6 节 两个标记：外面来的、私人的 {#act-6}。全部自己写。要写的：标记怎么来、怎么跟、三样凑齐，约 670 行。
- **在哪测**：`linux`；`macos`；`windows`。8 个测试文件，80 个用例：正常 28、出错 29、断电 5、不许误伤 18。
- **先失败的**，如：`crash_between_mark_and_result`、`narrow_restored_after_reopen`、`withdraw_resumes_after_crash`、`words_marked_external_are_not_yours`、`mark_emit_fails_result_withheld`、`your_own_words_are_told_from_other_peoples`。
- **不许误伤**，如：`coding_session_never_private`、`no_ask_when_only_two_of_three`、`no_ask_url_seen_before_or_bare_host`。
- **做完的标准**：
  - 会话知道自己读过外面的内容没有、碰过多私的数据。 `external_sources_table`、`level_by_longest_path`
  - 压缩、交接、存记忆、交付以后还知道。 `mark_survives_three_compactions`、`reading_a_deliverable_brings_its_marks`、`row_keeps_the_level_of_the_session`
  - 你只要配一次目录或连接，多数人一次都不用配。 `level_by_longest_path`、`mail_calendar_contacts_chat_are_private`、`coding_session_never_private`
  - 用真的程序走 3 遍（步骤在附表）。
- **卡**：批 2A：P13 P14 P15 P26。

### 6.4 存档点和撤回

跑命令前留一份；说一声就退回去；看得到改了哪些字。按文件内容存，不碰你的 git。

- **怎么做**：第 8 节 存档点 {#act-8}。用一部分：`similar 3.3.0` 比文字。要写的：扫描、存、还原，约 1,140 行。
- **在哪测**：`linux`；`macos`；`windows`。7 个测试文件，61 个用例：正常 30、出错 15、断电 5、不许误伤 11。
- **先失败的**，如：`half_line_ignored`、`crash_before_after_scan`、`moved_project_keeps_its_points`、`same_second_edit_is_seen`、`file_changing_while_copied`、`disk_full_action_still_runs`。
- **不许误伤**，如：`node_modules_not_copied`、`two_sessions_same_folder`、`first_point_of_running_task_kept`。
- **做完的标准**：
  - agent 第一次动你的文件之前，先留一份。 `first_point_does_not_block_the_model`、`bash_changes_are_saved`
  - 之后每一步一个点。 `bash_changes_are_saved`、`slow_scan_goes_per_turn`
  - 命令行改的、一次改多个文件的，都能撤。 `undo_all_after_rm_rf`、`multi_file_edit_is_one_step`、`undo_last`
  - 用真的程序走 3 遍（步骤在附表）。
- **卡**：批 1：P08 P09；批 2A：P17。

## 7 任务图的规则

纯函数：图长什么样、下一步能做什么、改了图哪些要重做。4 个模块，26 张卡，415 个用例。设计：`03_怎么做/flow.md`。

### 7.1 图的格式和检查

十种步骤加一种边；跑之前查出环、缺输入、循环没写上限。图是数据，不是代码；模板只取值不计算。

- **怎么做**：第 1 节 编号、分级、版本 {#flow-1}；第 2 节 图 {#flow-2}；第 3 节 取值、条件、输出格式 {#flow-3}。全部自己写。要写的：编号、图、取值、格式、检查，约 1,270 行。
- **在哪测**：`linux`。7 个测试文件，70 个用例：正常 21、出错 35、不许误伤 14。
- **先失败的**，如：`read_reports_all_at_once`、`unknown_key_hint_only_when_close`、`nested_body_errors_say_where`、`wrong_type_says_expected`、`use_without_a_max_is_refused`。
- **不许误伤**，如：`auto_need_skips_what_is_already_upstream`、`long_path_ok`、`quote_roundtrip`。
- **做完的标准**：
  - 拿到一个编号，就能说出它是哪一级、上级是谁、第几版、结束没有。 `an_id_alone_tells_level_parent_version_and_end`、`path_join_no_collision`
  - 你写的文件、规划 agent 给的 JSON、外部脚本的输出，走同一个入口。 `same_json_from_any_author_reads_the_same`、`toml_and_json_same_graph`、`two_bad_steps_are_both_reported`、`patch_with_a_bad_graph_changes_nothing`
  - 写错了一次列全，每条说清在哪、怎么改。 `read_reports_all_at_once`、`check_reports_all_at_once`、`bad_key_and_bad_ref_in_one_go`、`unknown_key_hint_only_when_close`
  - 上一步的结果原样填进下一步。 `whole_ref_keeps_type`、`embedded_ref_becomes_text`、`start_writes_chosen_then_started`
  - 网页里的花括号不会被当成模板。 `value_with_braces_not_rendered`、`quote_roundtrip`
  - 格式错了指到哪个字段。 `schema_error_text`、`bound_error_texts`、`output_must_match_out`
- **卡**：批 1：F03 F04 F05 F06；批 2B：F19。

### 7.2 推导：下一步做什么

开始、交结果、验收、重试、等待、暂停、取消，全是纯函数。和一期内核同一个写法：命令进、事件出、折叠成状态。

- **怎么做**：第 4 节 状态和事件 {#flow-4}；第 5 节 命令 {#flow-5}；第 6.1 节 一步能不能开始 {#flow-6-1}；第 6.5 节 任务什么时候算什么 {#flow-6-5}；第 7 节 现在该做什么 {#flow-7}；第 9 节 再来一次 {#flow-9}；第 10 节 资源、预算、外部动作 {#flow-10}；第 11 节 一个选择函数 {#flow-11}。全部自己写。要写的：事件、折叠、就绪、结算、重试、等待、资源、选择，约 2,620 行。
- **在哪测**：`linux`。21 个测试文件，204 个用例：正常 130、出错 26、断电 10、不许误伤 38。
- **先失败的**，如：`tally_same_after_replay`、`replay_equals_live`、`crash_before_last_event_gives_same_batch`、`late_result_never_changes_state`、`unknown_event_freezes_run`、`rework_does_not_undo_a_pending_restart`。
- **不许误伤**，如：`finished_run_reopens_on_patch`、`skip_with_optional_continues`、`shared_upstream_is_not_cancelled`。
- **做完的标准**：
  - 一个任务的全部情况就是一个 `RunState`，把事件从头折一遍就能得到。 `replay_equals_live`、`state_vectors_match`、`tally_same_after_replay`
  - 上游一好，下游马上开始，不等同一批里慢的。 `fast_branch_does_not_wait`
  - 驱动器随时问 `todo`，照着补齐。 `todo_by_phase`、`start_committed_but_no_session`、`work_no_longer_wanted_is_stopped_quietly`、`restart_rebuilds_the_same_work`
  - 重启后也只问它。 `todo_after_replay_same`、`restart_rebuilds_the_same_work`、`crash_at_three_points`、`start_twice_is_harmless`
  - 该等的等，该换的换，该停的停，次数和间隔都有数。 `retry_table_before_the_limit`、`retry_table_with_a_spare_model`、`retry_table_at_the_limit`、`every_failure_kind_end_to_end`
  - 两个 agent 不会盖掉对方的改动。 `alias_paths_conflict`、`every_kind_of_slot_has_its_reason`、`second_writer_gets_a_copy_and_merges`、`two_processes_same_file`
  - 不相干的照样一起跑。 `read_read_ok`、`sibling_dirs_ok`、`other_copy_ok`、`map_items_write_their_own_files`
  - 选模型、选 agent、选渠道，问同一个函数，答同一种话：选了谁、为什么、别人为什么没选上。 `need_only`、`each_hard_condition_rules_a_post_out`、`recipient_order`、`denied_and_lacking_are_removed_first`、`prefer_then_score`、`first_failed_need_reported`
  - 工具被挡在外面，也写着为什么。 `denied_and_lacking_are_removed_first`
  - 用真的程序走 1 遍（步骤在附表）。
- **卡**：批 1：F07 F08 F09 F10 F11 F12 F13 F14 F18；批 2B：F22 F26。

### 7.3 改图和重算

跑到一半加步骤、换模型、改依赖；只重做受影响的。记下每步读了什么，输入没变就沿用。

- **怎么做**：第 6 节 推导：就绪、跳过、汇合、收尾 {#flow-6}；第 8 节 改图 {#flow-8}。全部自己写。要写的：改图、重算、批量、循环、子流程。
- **在哪测**：`linux`。7 个测试文件，92 个用例：正常 62、出错 12、断电 5、不许误伤 13。
- **先失败的**，如：`swap_survives_crash`、`patched_and_voided_commit_together`、`map_expand_across_crash`、`stale_base_table`、`writer_rerun_never_reuses`、`patch_is_all_or_nothing`。
- **不许误伤**，如：`patch_then_two_releases_in_one_tx`、`change_model_keeps_done_steps`、`title_change_touches_nothing`。
- **做完的标准**：
  - 跑到一半加步骤、换步骤、换模型，做完又不受影响的都留着。 `change_model_keeps_done_steps`、`replan_after_failure`、`two_branches_only_changed_one_reruns`、`untouched_done_steps_start_once`
- **卡**：批 1：F16 F25；批 2B：F15 F17 F24。

### 7.4 参考模型和随机模拟

一份 Python 写的规则，和 Rust 逐条对；随机图跑几万步找违反规矩的。出错自动缩成最短的例子。

- **怎么做**：第 4.2 节 二十种事件 {#flow-4-2}；第 5.1 节 总规矩 {#flow-5-1}；第 5.4 节 验收没过，退给谁 {#flow-5-4}；第 6.2 节 失败了要不要紧 {#flow-6-2}；第 6.6 节 九种循环，一套机制 {#flow-6-6}；第 8.6 节 三种图分开 {#flow-8-6}；第 12 节 参考模型、向量、随机模拟 {#flow-12}。用一部分：`proptest 1.12.0`（只在测试里）。要写的：参考模型、向量、随机模拟，约 3,350 行。
- **在哪测**：`tools`（F01 F02）；`linux`（F20 F21 F23）。5 个测试文件，49 个用例：正常 37、出错 9、断电 2、不许误伤 1。
- **先失败的**，如：`crash_at_three_points`、`crash_between_patch_and_redo`、`model_selftest_catches_a_broken_rule`、`missing_cell_fails_the_generator`、`broken_rule_changes_the_files`。
- **不许误伤**，如：`two_notes_before_restart_both_arrive`。
- **做完的标准**：
  - 实现写错一条规则，测试就红。 `broken_rules_turn_red`、`stale_rules_broken_turn_red`、`losing_kept_turns_j10_red`、`broken_rule_changes_the_files`
  - 用真的程序走 2 遍（步骤在附表）。
- **卡**：批 1：F01 F02 F21；批 2B：F20 F23。

## 8 运行器

把图真的跑起来：排队、派活、断电接着跑。8 个模块，47 张卡，700 个用例。设计：`03_怎么做/runner.md`。

### 8.1 数据库

一个 SQLite 文件；只有一条写的线；事件、当前状态、要发的动作同一次提交。每批一个建表文件，升级前先备份。

- **怎么做**：第 2 节 数据库 {#runner-2}；第 3.3 节 推送 {#runner-3-3}；第 17 节 追踪 {#runner-17}。直接用：`rusqlite 0.44.0`（SQLite 编进程序）。要写的：写线程、升级、投影、备份，约 600 行。
- **在哪测**：`linux`；`macos`（R02）；`windows`（R02）。7 个测试文件，61 个用例：正常 38、出错 12、断电 6、不许误伤 5。
- **先失败的**，如：`cut_before_commit_nothing_after`、`cut_after_commit_everything_there`、`event_stream_works_without_graph_rules`、`failed_closure_leaves_nothing`、`closed_db_says_closed`、`foreign_database_is_left_alone`。
- **不许误伤**，如：`slow_read_does_not_block_write`、`writes_continue_while_backup_copies`、`rework_days_later_does_not_count_the_gap`。
- **做完的标准**：
  - 断电后打开就能用。 `cut_before_commit_nothing_after`、`cut_after_commit_everything_there`、`cut_during_migration_can_try_again`、`every_connection_has_the_settings`
  - 升级前留一份。 `old_db_is_backed_up_then_migrated`、`backup_failure_stops_the_migration`
  - `core.db.write(|tx| ..)` 要么全成，要么一点没动。 `failed_closure_leaves_nothing`、`cut_before_commit_nothing_after`、`cut_after_commit_everything_there`、`full_disk_in_a_hook_rolls_all_back`
  - 谁触发的、花了多少、交付了什么、验收怎么说，一个编号串起来，看得出慢在哪。 `three_spans_add_up`、`trace_prints_every_step_with_times`、`result_shows_what_is_missing_too`
- **卡**：批 1：R01 R02 R03 R07 R47。

### 8.2 登记口

执行方、验收器、渠道，别人加的和自带的走同一个门；自己的模块在哪个时刻被叫，收在一份固定的表里，加一样能力核心不改。一个 `Extra`，十种口子十个方法（第十种是资料来源，2A 加）；重名就起不来，写明是哪两家。

- **怎么做**：第 1 节 进程：一个数据目录，一个调度者 {#runner-1}。全部自己写。要写的：登记方法、重名就起不来，约 200 行。
- **在哪测**：`linux`。2 个测试文件，17 个用例：正常 7、出错 8、不许误伤 2。
- **先失败的**，如：`one_bad_row_only_loses_its_own_writes`、`two_rows_for_one_answer_are_found`、`every_hook_function_has_a_row`、`the_core_names_no_module_above_it`、`a_chore_that_fails_is_tried_again_and_said`。
- **不许误伤**，如：`a_row_you_did_not_list_never_runs`、`nothing_extra_changes_nothing`。
- **做完的标准**：
  - 在外面写的执行方、验收器、渠道，登记一行就能用，和自带的待遇一样；重名时起不来，写明是哪两家。 `builtin_and_ours_share_one_table`、`ext_step_and_own_verifier_run_in_a_graph`、`own_channel_receives_and_answers`、`same_name_twice_stops_the_start`
  - `openagent gateway` 常驻。 `started_by_hand_never_exits`、`idle_exit_needs_every_condition`
  - `openagent task run --here` 跑一次就退。 `here_only_runs_its_own_family`、`here_leaves_its_name_while_it_runs`
  - 同一套代码。 `run_here_and_resident_give_the_same_record`
  - 同一个数据目录起两个，只有一个能干活。 `second_lock_is_held`、`held_lock_exit_codes`、`two_services_race_and_the_timer_fires_once`、`newer_epoch_fences_the_old_runner`
  - 直接对话不碰它。 `chat_works_while_gateway_runs`、`old_ways_start_no_server`
- **卡**：批 1：R37 R46。

### 8.3 命令和客户端

命令行、网页、手机、别的程序，用同一套命令。每条命令带编号，重发不会做两遍。

- **怎么做**：第 3 节 对外的命令和推送 {#runner-3}；第 16 节 命令行和退出码 {#runner-16}。全部自己写。要写的：命令类型、去重、推送、找到 Gateway，约 950 行。
- **在哪测**：`linux`；`macos`（R23 R24）；`windows`（R23 R24）。4 个测试文件，54 个用例：正常 23、出错 14、断电 6、不许误伤 11。
- **先失败的**，如：`cut_between_commit_and_reply`、`same_id_after_drop_returns_first_reply`、`server_restart_watch_continues`、`bad_envelopes_name_the_field`、`session_has_three_answers`、`session_cannot_settle_an_unknown_action`。
- **不许误伤**，如：`reads_are_not_deduped`、`looking_leaves_nothing_behind`、`session_can_submit_patch_pause_cancel`。
- **做完的标准**：
  - 命令行、网页、渠道、工具发同一种命令。 `subcommands_reach_the_task`、`cmd_reaches_control_with_token`、`notice_way_becomes_one_button_and_works_once`、`reads_and_pauses_need_no_ask`
  - 断线重发不会做两遍。 `same_id_runs_once`、`slow_command_waits_for_the_first`、`cut_between_commit_and_reply`、`same_id_after_drop_returns_first_reply`
  - 命令行、对话进程、别的仓库里的程序，几行代码就能交任务、收事件。 `run_streams_then_prints_the_result`、`two_terminals_one_service`、`four_examples_run_against_fake`、`embeds_in_somebody_elses_program`
  - 管本机和管另一台机器写法一样。 `discover_call_watch`、`stdio_speaks_lines_and_ends_with_the_child`、`ssh_ui_tunnels_to_the_other_machine`
  - 你说“接上 Notion”，它自己就办了。 `add_github_from_chat_needs_no_click`
  - 该你点头的变成一条待办。 `propose_then_do_runs_once_as_user`、`session_has_three_answers`、`submit_with_more_rights_becomes_a_todo`
  - 脚本只看退出码就知道下一步。 `every_state_has_its_exit_code`、`several_reasons_pick_the_first`、`bad_arguments_make_no_task`、`folder_held_by_something_else_is_seven`
  - 命令断了原样重发就行。 `killed_and_resent_is_one_task`、`same_id_after_drop_returns_first_reply`
  - 用真的程序走 4 遍（步骤在附表）。
- **卡**：批 1：R06 R23 R24；批 2A：R25。

### 8.4 任务的收、看、改

交一句话或一张图；看得到做到哪；跑到一半能改。收下就落库，回编号；改要带版本，撞了说清楚。

- **怎么做**：第 4 节 任务：提交、查看、改 {#runner-4}；第 15 节 能力包的数据区 {#runner-15}。全部自己写。要写的：收、看、改、数据区，约 600 行。
- **在哪测**：`linux`；`macos`（R39 R40）；`windows`（R39 R40）。13 个测试文件，154 个用例：正常 80、出错 40、断电 12、不许误伤 22。
- **先失败的**，如：`cut_around_create`、`trim_is_all_or_nothing`、`cut_around_retry`、`two_bad_steps_are_both_reported`、`later_shapes_are_refused_by_name`、`only_path_is_stored`。
- **不许误伤**，如：`braces_in_the_goal_stay_text`、`check_task_not_counted_as_depth`、`ten_thousand_active_tasks_ok`。
- **做完的标准**：
  - 你说的话、定时、外部通知、别的 agent，都是同一条 `task submit`。 `three_doors_same_flow`、`session_submit_is_bound_to_itself`
  - 先落盘再回“收下了”。 `submit_is_on_disk_before_the_reply`、`reply_comes_after_commit_and_bell`
  - 包有自己的一小块数据，跟着库备份、抹除。 `pack_data_is_in_the_backup`、`restore_goes_back_and_keeps_the_old`、`step_cannot_write_another_pack`、`purge_is_the_only_way_to_lose_it`
  - 步骤成功才写进去。 `data_waits_for_the_checks`、`failed_step_leaves_data_alone`、`key_changed_during_the_check_is_one_more_round`、`your_ok_says_when_the_key_changed`、`cut_before_the_report_leaves_no_data`
  - 用真的程序走 4 遍（步骤在附表）。
- **卡**：批 1：R08 R09 R10 R38；批 2A：R26 R32；批 2B：R31 R39 R45 R48；批 4：R40。

### 8.5 排队和名额

同时跑几个、谁先谁后、机器忙不忙、钱够不够。没活时睡着，有事叫醒，不空转。

- **怎么做**：第 5 节 调度 {#runner-5}；第 10 节 卡住能发现 {#runner-10}；第 13 节 对话进程和 Gateway {#runner-13}。全部自己写。要写的：一轮一轮派活、名额、关口、看门狗，约 900 行。
- **在哪测**：`linux`；`macos`（R12 R41）；`windows`（R12 R41）。9 个测试文件，102 个用例：正常 67、出错 6、断电 5、不许误伤 24。
- **先失败的**，如：`restart_rebuilds_the_same_work`、`cut_around_the_start_transaction`、`cut_during_once_goes_on_next_time`、`a_worker_that_keeps_vanishing_is_given_up`、`one_bad_row_does_not_block_the_rest`、`each_gate_that_fails_rolls_back`。
- **不许误伤**，如：`single_slot_is_not_reserved`、`one_project_alone_uses_every_slot`、`waiting_for_a_person_is_not_time_spent`。
- **做完的标准**：
  - 该开始的马上开始，该醒的准时醒。 `sweep_never_runs_work_itself`、`idle_loop_sleeps`、`sleeps_to_the_nearest_time`
  - 一个出错不耽误别的。 `failing_sweep_does_not_stop_the_rest`、`one_bad_row_does_not_block_the_rest`
  - 没有“永远在跑”的。 `stuck_once_is_nudged_twice_is_reported`、`tool_that_ignores_stop_does_not_hold_the_worker`、`silent_command_with_timeout_is_left_alone`、`dead_checker_asks_user`
  - 卡住先自己救一次，再换一次尝试，才找你。 `stuck_once_is_nudged_twice_is_reported`、`tool_that_ignores_stop_does_not_hold_the_worker`、`every_failure_kind_end_to_end`、`planner_gives_up_then_asks_once`
  - 第一次用到时它自己起来。 `one_step_task_from_terminal_to_done`、`server_started_by_a_chat_knows_the_first_number`
  - 两个终端用同一个。 `two_terminals_one_service`、`running_server_is_reused`
  - 没事干自己退。 `idle_exit_needs_every_condition`、`an_ask_without_a_clock_lets_it_exit`
  - 用真的程序走 2 遍（步骤在附表）。
- **卡**：批 1：R11 R12 R19 R41；批 3：R43；批 4：R35。

### 8.6 干活和收尾

开会话做一步；停稳了看交没交、等不等；不行换做法。每次尝试一个新会话，编号先落库再开工。

- **怎么做**：第 6 节 执行一次尝试 {#runner-6}；第 7 节 停稳以后 {#runner-7}；第 8 节 `submit`：按格式交结果 {#runner-8}；第 9 节 直接跑一个工具 {#runner-9}。全部自己写。要写的：开会话、读日志记账、停稳以后怎么办、交结果，约 1,350 行。
- **在哪测**：`linux`；`macos`（R14 R44 R27 R36）；`windows`（R14 R27 R36）。14 个测试文件，202 个用例：正常 102、出错 43、断电 21、不许误伤 36。
- **先失败的**，如：`cut_around_the_verdict`、`cut_around_the_report`、`cut_at_every_step`、`dead_checker_asks_user`、`unsettled_action_turns_the_report_into_unknown`、`missing_ability_names_the_executor`。
- **不许误伤**，如：`later_time_not_counted_in_two_hours`、`slow_check_with_timeout_is_awaited`、`nothing_new_means_no_write`。
- **做完的标准**：
  - 待办还开着、改了文件没验证、什么都没说就停，会被提醒一次。 `open_todos_and_unchecked_code_are_one_message`、`only_a_successful_run_after_the_change_counts`、`silent_finish_is_asked_once`、`nudges_are_remembered_by_the_log`
  - 还是这样就照实收下。 `open_todos_and_unchecked_code_are_one_message`、`nudges_are_remembered_by_the_log`
  - 没有依据的“做好了”交不上来。 `evidence_has_to_exist`
  - `tool` 步骤不叫模型、不花钱，但权限、批准、脱敏、断电后的“结果不明”和 agent 调工具一样。 `secret_in_a_file_is_masked_in_a_tool_step`、`tool_step_costs_nothing`、`needs_approval_still_stops`、`cut_while_the_tool_runs`
  - 用真的程序走 4 遍（步骤在附表）。
- **卡**：批 1：R13 R14 R15 R16 R17 R18 R34；批 2A：R30 R44；批 2B：R27 R33 R36。

### 8.7 重启恢复和停机

断电、死机、睡一觉、断网以后接着做，不重复发。文件锁加届号；先认领，再查外面，再开工。

- **怎么做**：第 11 节 重启后接着干 {#runner-11}；第 12 节 停机、睡眠、断网 {#runner-12}。全部自己写。要写的：抢锁、届号、恢复、停机、断网、睡眠，约 600 行。
- **在哪测**：`linux`；`macos`（R05 R20 R42 R21 R28）；`windows`（R05 R20 R42 R21 R28）。7 个测试文件，80 个用例：正常 30、出错 14、断电 20、不许误伤 16。
- **先失败的**，如：`open_after_a_crash_gets_a_new_epoch`、`start_committed_but_no_session`、`session_open_but_nothing_said`、`second_lock_is_held`、`unreadable_lock_file_is_an_error_not_free`、`newer_epoch_fences_the_old_runner`。
- **不许误伤**，如：`busy_newcomer_does_not_get_the_blame`、`clean_restarts_never_pause_tasks`、`your_pause_stays_paused`。
- **做完的标准**：
  - 断电、重启后，任务、等待、待批、额度、整个团队都在，接着干。 `random_power_cuts_converge`、`approval_survives`、`idle_hour_costs_nothing_on_the_whole_machine`、`team_comes_back_after_kill`
  - 你停掉的不会又跑起来。 `your_pause_stays_paused`、`stops_survive_restart_and_new_events`、`cancelled_while_an_outside_action_runs`
  - 把大家弄崩的那一个点得出名，别的照做。 `resume_after_a_crash_loop_names_the_culprit`
  - 用真的程序走 4 遍（步骤在附表）。
- **卡**：批 1：R05 R20 R21 R42；批 3：R28 R29。

### 8.8 后台会话

网页、手机上的聊天；从某一句分叉；看实时内容。和终端里的会话是同一种日志。

- **怎么做**：第 14 节 会话里的控制 {#runner-14}。全部自己写。要写的：会话命令、分叉、实时内容，约 250 行。
- **在哪测**：`linux`。1 个测试文件，30 个用例：正常 17、出错 6、断电 2、不许误伤 5。
- **先失败的**，如：`cut_while_closing_a_quiet_chat`、`cut_while_the_log_is_being_changed`、`send_to_a_finished_step_says_retry`、`fork_before_first_answer_is_conflict`、`fork_from_the_middle_waits_for_you`。
- **不许误伤**，如：`reopened_chat_only_connects_if_it_used_background_work`、`chat_with_a_running_command_stays_open`、`browser_in_your_hands_keeps_it_open`。
- **做完的标准**：
  - 任务跑着时能插话、停、分支出去看看。 `note_reaches_the_running_step`、`cancel_soft_and_now`、`fork_leaves_the_original_byte_for_byte`
- **卡**：批 1：R22。

## 9 账本

钱、批准、对外动作、总停、交付物，都和任务状态同一次提交。5 个模块，25 张卡，423 个用例。设计：`03_怎么做/ledger.md`。

### 9.1 预算和花费

先占后花，到顶就停下等你；一分钱都算得到是哪一步花的。一个账本、一个记账点；整棵任务树一个池子。

- **怎么做**：第 1 节 账户和预留 {#ledger-1}；第 2 节 所有花钱的地方走同一个记账点 {#ledger-2}；第 3 节 价格不明、免费模型、单次花超 {#ledger-3}；第 4 节 默认上限、提醒、到顶 {#ledger-4}；第 5 节 开工前估价，跑的时候看得见 {#ledger-5}；第 6 节 钱不够时怎么取舍 {#ledger-6}。全部自己写。要写的：账户、预留、记账点、对账、估价、省着花，约 1,770 行。
- **在哪测**：`linux`。10 个测试文件，143 个用例：正常 101、出错 8、断电 7、不许误伤 27。
- **先失败的**，如：`crash_around_open_unattend_and_carve`、`crash_around_hold_and_refill`、`crash_around_settle`、`parents_waiting_on_children_do_not_lock_up`、`hours_and_retries_also_run_out`、`chat_nobody_watches_stops_after_one_share`。
- **不许误伤**，如：`waiting_time_is_not_running_time`、`three_hundred_first_tries_are_no_retries`、`your_own_limit_is_taken_as_is`。
- **做完的标准**：
  - 今天、项目、团队、岗位、角色、任务、某一步都能各设一个上限，谁先到顶谁生效。 `the_tightest_account_decides`、`create_opens_accounts_with_the_limits`、`approved_team_gets_trigger_and_limits_at_once`、`a_limit_on_a_role_stops_that_role`、`project_name_works_where_an_id_does`
  - 子任务花的钱一定算在父任务头上。 `children_are_counted_once`、`handoff_charges_both_agents_and_the_parent_once`
  - 几个 agent 同时抢最后一份钱，只有一个拿到。 `two_sessions_want_the_last_one`
  - 一个会话最多比给它的那一片多花一次模型调用。 `one_call_can_overshoot_but_no_second`、`thousand_random_rounds_never_exceed`
  - 断在哪一步，账都会自己对回来。 `crash_around_hold_and_refill`、`crash_around_settle`、`reconcile_fixes_wrong_totals`、`whole_ledger_is_checked_once_a_day`
  - 每一步、每个模型、每个 agent 花多少都查得到。 `totals_by_each_view`、`spend_without_an_agent_is_listed_as_none`、`four_kinds_in_one_log`
  - 和厂商账单对不上的都标了“约”。 `estimated_amounts_are_marked`、`cancelled_call_leaves_an_estimate`、`provider_reported_cost_is_booked_as_is`
  - 不知道价格的、免费的模型都停得住。 `unpriced_model_stops_at_estimate`、`free_model_stops_at_steps`、`free_model_stops_at_the_daily_steps`
  - 没人看着的任务不会一夜烧光额度。 `unattended_task_gets_the_defaults`、`background_task_stops_at_five_dollars`、`viewer_gone_a_minute_gets_default_limits`、`daily_limit_stops_background_writes`
  - 到顶停下来问，点一下“再加 5 美元”就从断的地方接着做。 `background_task_stops_at_five_dollars`、`each_option_of_the_budget_ask`
  - 要叫好几个 agent 的任务，开跑前显示“大概 6 个 agent，0.8 到 3 美元，10 到 25 分钟”，不拦。 `fixed_graph_without_history`、`line_from_history_has_no_bracket`、`large_estimate_starts_without_line`、`single_agent_shows_nothing`
  - 跑的时候看得到哪步最贵。 `totals_by_each_view`、`watch_asks_every_two_seconds`
  - 今天一共花了多少、没人看着的花了多少，分开写。 `today_shows_what_it_all_cost_and_what_the_limit_sees`
  - 额度用到八成以后先省着花，把必须做的做完。 `running_sessions_are_told_once`、`parallel_is_halved_when_tight`、`optional_step_is_skipped_when_not_urgent`、`optional_step_waits_for_required_ones`
  - 用真的程序走 2 遍（步骤在附表）。
- **卡**：批 1：L03 L04 L05 L06 L17；批 2B：L18；批 4：L22。

### 9.2 批准

电脑、网页、手机答的是同一件事；没答到就排着，别的接着做。待办和任务状态同一次提交；批准过期等于没做，绝不替你点头；它自己提的问题到期没人答，就替你选一个接着做。

- **怎么做**：第 7 节 待办：要人回答的都进一个收件箱 {#ledger-7}；第 8.2 节 认出“这件已经做过了” {#ledger-8-2}；第 11 节 审计 {#ledger-11}；第 14 节 命令和表 {#ledger-14}。全部自己写。要写的：待办、到期、批准一去一回、先排队后办，约 1,150 行。
- **在哪测**：`linux`。10 个测试文件，125 个用例：正常 73、出错 24、断电 9、不许误伤 19。
- **先失败的**，如：`crash_around_ask_and_answer`、`crash_between_grant_and_answer`、`cut_between_taking_back_and_rechecking`、`answer_checks_in_this_order`、`two_answers_at_once_only_one_wins`、`late_answer_to_voided_ask_is_conflict`。
- **不许误伤**，如：`user_and_system_can_always_answer`、`changed_or_expired_ones_are_asked_again`、`a_yes_no_permission_covered_stays`。
- **做完的标准**：
  - 要人点头的事都在 `openagent ask list` 里，手机上也能点。 `ask_writes_row_notice_and_event_together`、`session_output_has_the_same_facts_as_json`、`ask_has_buttons_or_a_code`、`paired_person_can_approve`
  - 不因为在后台就被拒或放行。 `background_sessions_always_suspend`
  - 有的服务（Gmail）办事前自己要问一句。
  - 后台任务也接得住：它的话原样给你看，你答了它才做，别的活照跑。 `tool_step_waits_then_sends_once`、`agent_step_is_queued_and_goes_on`、`what_you_see_for_each_kind_of_question`、`nobody_answers_for_you`
  - 直接对话里当场问，归 C。 `url_is_shown_never_opened`、`changed_text_asks_again`、`a_grant_does_not_answer_for_you`
  - 这些天打断了你几次，哪些是该问的、哪些是多余的，分得开。 `questions_are_split_five_ways`、`five_ways_counted_by_hand`、`fifth_yes_in_a_row_counts_as_needless`、`a_new_kind_of_question_is_not_lost`
  - 它自己解决了几件、因为没权限停下几件，也写着。 `questions_are_split_five_ways`、`five_ways_counted_by_hand`
  - 能回答“上周谁批了往外发东西、发给谁、用的哪个账号”，但默认看不到正文和密钥。 `log_has_one_line_for_each_decision`、`body_and_secrets_are_not_shown`、`chat_approvals_are_listed_too`
  - 用真的程序走 1 遍（步骤在附表）。
- **卡**：批 1：L07 L08 L09 L15 L25；批 2B：L19 L24。

### 9.3 对外动作账本

先记再做；不明就查；能撤的给撤。每个动作一个业务编号，断线后拿它去查，不盲目重发。

- **怎么做**：第 7.4 节 什么时候放开无人看管的外部写入 {#ledger-7-4}；第 8 节 外部动作的账本 {#ledger-8}；第 9 节 补偿 {#ledger-9}。全部自己写。要写的：先记再做、不明就查、撤销，约 800 行。
- **在哪测**：`linux`。5 个测试文件，69 个用例：正常 45、出错 8、断电 5、不许误伤 11。
- **先失败的**，如：`power_cut_at_four_places`、`stop_cancel_lost_handle_and_restore_never_send_twice`、`crash_around_the_conclusion`、`intent_refused_without_reason_or_attempt`、`replaced_step_does_not_send_again`、`unsure_blocks_only_the_same_thing`。
- **不许误伤**，如：`only_outward_and_final_get_a_row`、`steps_that_still_count_are_left_alone`、`you_can_still_say_send_again`。
- **做完的标准**：
  - 发邮件、下单、发布，断电、超时、重试、换了步骤都不会做两遍。 `replaced_step_does_not_send_again`
  - 说不清的先去查，查不到问你（终端里直接对话没有这本账，再做会先问你，`act.md` P-112）。 `four_looks_then_a_question`、`exact_lookup_decides_at_once`、`service_that_cannot_be_asked`、`unclear_send_asks_even_with_a_standing_yes`
  - 做错了的外部动作，能撤的一键撤销，撤不了的明说、给出回执和下一步。 `one_click_undo_does_not_ask_again`、`what_cannot_be_undone_says_so`、`undo_after_the_window_is_refused`、`list_of_what_already_happened`
  - 用真的程序走 3 遍（步骤在附表）。
- **卡**：批 1：L10 L11；批 3：L20 L21。

### 9.4 总停和刹车

一条命令全停下，重启也不会自己跑起来；同一个调用转圈时拦住。一个文件说了算，程序死了也能停。

- **怎么做**：第 10 节 停得住 {#ledger-10}；第 13 节 同样的调用反复做就刹住 {#ledger-13}。全部自己写。要写的：总停文件、放开、重复调用刹车，约 550 行。
- **在哪测**：`linux`；`macos`（L02 L16）；`windows`（L02 L16）。4 个测试文件，55 个用例：正常 31、出错 9、断电 4、不许误伤 11。
- **先失败的**，如：`count_survives_power_loss`、`crash_while_writing_keeps_a_whole_file`、`crash_while_clearing_stays_stopped`、`twentieth_is_blocked_and_twenty_first_stops`、`two_calls_taking_turns_are_a_loop`、`broken_file_stops_everything`。
- **不许误伤**，如：`polling_with_new_output_runs_thirty_times`、`edit_and_test_thirty_rounds`、`cycle_with_a_status_call_is_waiting`。
- **做完的标准**：
  - `openagent stop`，一两秒内不再开新的、不再问模型、不再开始往外做。 `file_change_is_noticed_within_a_second`、`total_stop_reaches_running_steps`、`stop_all_cancels_within_a_second`
  - 手上的几秒内停掉，对话里开着的后台命令一起停。 `stop_all_cancels_within_a_second`、`stopping_everything_stops_what_a_chat_started`、`stop_really_stops`
  - 停不到的当场点名（L-160）。 `stop_names_what_it_could_not_reach`、`stop_writes_the_file_then_tells_the_service`
  - 重启后还停着，Gateway 没开也能停。 `stop_works_without_the_service`、`stop_all_then_resume_goes_on_where_it_was`
  - 放开后接着原来那次做，有风险的先问你。 `total_stop_reaches_running_steps`、`stop_all_then_resume_goes_on_where_it_was`、`approvals_from_before_the_stop_are_asked_again`、`resume_asks_once_about_recent_grants`、`stop_all_pauses_the_other_machine`
  - 模型拿同样的参数连着调同一个工具、**每次结果也一样**，第 3 次提醒，第 20 次拦下，拦了还来就停下这一轮。 `third_same_call_is_told_once`、`twentieth_is_blocked_and_twenty_first_stops`
  - 几样轮着来的，按圈数，次数一样。 `two_calls_taking_turns_are_a_loop`、`cycle_with_a_status_call_is_waiting`
  - 3 和 20 都是默认值，能改。 `remind_is_only_a_default`、`repeat_can_be_a_number_or_false`
  - 直接对话里也有。 `ext_order_and_recheck_list`、`twentieth_is_blocked_and_twenty_first_stops`
  - 结果在变就不算打转。 `changed_result_starts_over`、`polling_with_new_output_runs_thirty_times`
  - 用真的程序走 2 遍（步骤在附表）。
- **卡**：批 1：L01 L02 L12 L16。

### 9.5 交付物

做出来的东西有编号、有版本、说得出从哪来。按内容存，和任务一起提交。

- **怎么做**：第 12 节 交付物 {#ledger-12}。全部自己写。要写的：编号、版本、来历，约 300 行。
- **在哪测**：`linux`；`macos`（L13 L14）；`windows`（L13 L14）。3 个测试文件，31 个用例：正常 18、出错 8、断电 1、不许误伤 4。
- **先失败的**，如：`crash_between_rename_and_row`、`source_swapped_for_a_link_is_not_kept`、`stranger_is_denied_until_shared`、`session_shares_only_what_it_can_see`。
- **不许误伤**，如：`child_reads_parent_artifact`、`broken_file_is_taken_with_a_warning`、`works_in_a_plain_chat`。
- **做完的标准**：
  - 每个文件有编号、版本和来历，能看上一版。 `deliver_answers_with_id_version_and_size`、`same_content_twice_is_one_row`、`inputs_are_filled_in`、`list_and_filters`
  - 验收过的和交到你手里的是同一份字节。 `delivered_copy_is_checked_not_the_workspace`、`get_writes_the_same_bytes`、`source_changing_while_copied_keeps_hash_true`、`any_changed_product_is_checked_again`
  - 用真的程序走 1 遍（步骤在附表）。
- **卡**：批 1：L13 L14 L23。

## 10 模型和上下文

接各家模型、挑哪个、坏了换谁、给它看什么。7 个模块，32 张卡，528 个用例。设计：`03_怎么做/route.md`。

### 10.1 模型协议

Anthropic、OpenAI 新旧两种接口，盖住绝大多数厂商。断在哪一块、报的什么错都翻成同一套。

- **怎么做**：第 4.1 节 报错翻成十六种 {#route-4-1}；第 6 节 协议 {#route-6}；第 9.2 节 来源分层 {#route-9-2}；第 12.1 节 附件怎么放 {#route-12-1}。全部自己写。要写的：Responses 一套；另两种补齐；报错、附件、格式清洗。
- **在哪测**：`linux`。14 个测试文件，103 个用例：正常 61、出错 28、不许误伤 14。
- **先失败的**，如：`only_last_bracket_counts`、`recovery_time_out_of_range_ignored`、`tool_with_a_top_level_union_is_flattened`、`redirect_to_another_host_is_not_followed`、`one_bad_tool_does_not_stop_the_chat`。
- **不许误伤**，如：`old_classify_assertions_unchanged`、`free_form_schema_still_works`、`conforming_schema_is_left_alone`。
- **做完的标准**：
  - OpenAI 的新模型开着思考也能用工具。 `builtin_entries_follow_the_vendor_table`、`request_body_has_exactly_these_fields`、`responses_replays_three_rounds`、`reasoning_item_goes_back_to_the_same_endpoint_only`
  - 换厂商只换条目。 `new_vendor_by_config_only`、`protocol_address_key_and_caps_are_independent`
  - 丢进来的图、文件、表格，模型看得到该看的，大的不会撑爆。 `dropped_files_reach_the_chat_request`、`csv_gets_a_table_summary`、`long_text_keeps_head_and_tail`、`images_over_the_limits_become_placeholders`
  - 用真的程序走 1 遍（步骤在附表）。
- **卡**：批 1：M03 M05 M06 M07；批 2A：M14；批 2B：M16 M17。

### 10.2 模型资料和用量

窗口、价格、会不会看图；用了多少；`model add` 一条命令加新模型。敲了才去公开目录取，取来写成普通条目，拿不准的标出来。

- **怎么做**：第 4.2 节 同一个账号共用冷却 {#route-4-2}；第 4.4 节 健康检查 {#route-4-4}；第 5 节 模型资料和费用 {#route-5}；第 6.1 节 四件事分开 {#route-6-1}；第 6.4 节 各家怎么接 {#route-6-4}；第 6.5 节 怎么验 {#route-6-5}；第 9.3 节 窗口怎么分 {#route-9-3}；第 9.4 节 省钱 {#route-9-4}；第 13.2 节 模型的实际表现 {#route-13-2}；第 13.4 节 上下文花在哪 {#route-13-4}。用一部分：models.dev 的数据。要写的：条目、核价、冷却和调用记录、占用统计，约 3,000 行。
- **在哪测**：`linux`；`macos`（M04 M29 M38）；`windows`（M04 M29 M38）。9 个测试文件，88 个用例：正常 57、出错 14、断电 2、不许误伤 15。
- **先失败的**，如：`half_written_cooldown_file_is_ignored`、`quota_cooldown_survives_restart`、`bad_tier_names_line`、`long_cooldown_returns_without_waiting`、`bad_key_or_no_credit_is_not_waited_out`。
- **不许误伤**，如：`dated_id_is_the_same_model`、`unknown_price_model_runs`、`phase1_models_toml_still_loads`。
- **做完的标准**：
  - 选模型要看的都在一张表里，没核实的标出来。 `every_key_known_or_unsure`、`model_list_marks_what_you_should_doubt`
  - 加新模型敲一条命令，或改一段配置。 `new_model_is_written_with_unsure_marks`、`new_vendor_by_config_only`、`model_add_runs_from_the_command_line`
  - 钱记得准，不知道就写不知道。 `tiered_price_example`、`reported_cost_beats_the_table`、`unpriced_is_unknown_not_free`、`reported_cost_is_shown_without_a_price`
  - 用真的程序走 4 遍（步骤在附表）。
- **卡**：批 1：M01 M04；批 2B：M18 M29 M31 M38。

### 10.3 选模型

每一步可以用不同的模型：你点名的优先，没点名的默认按规则和用途挑，想按价格、做成率打分就把 `[route] policy` 改成 `smart`。先过硬条件（会不会看图、准不准收私人数据），再排；记下为什么选它。

- **怎么做**：第 1 节 在哪换，什么时候生效 {#route-1}；第 2 节 选模型 {#route-2}；第 13 节 留依据、看表现 {#route-13}。全部自己写。要写的：硬条件、策略、打分、统计、离线比较，约 450 行。
- **在哪测**：`linux`；`macos`（M27）；`windows`（M27）。7 个测试文件，70 个用例：正常 44、出错 12、断电 2、不许误伤 12。
- **先失败的**，如：`record_written_once_after_crash`、`half_line_ignored`、`unknown_model_lists_known`、`unknown_at_name_lists_three`、`none_fits_lists_all`。
- **不许误伤**，如：`exactly_fits_window_and_budget`、`pinned_model_always_used`、`third_fallback_still_used`。
- **做完的标准**：
  - 流程的某一步、叫子 agent、运行中改图、对话里，都能直接换模型，换错了能换回来。 `flow_step`、`agent_call`、`patch_now`、`a_to_b_to_a_same_bytes`
  - 点名就用你点的。 `pinned_model_always_used`、`pinned_cooling_waits`
  - 没点名按用途选。 `design_goes_strong`、`extract_goes_small`、`code_stays_main`、`review_picks_a_different_model`
  - 没有能用的，说清差什么、怎么补。 `none_fits_lists_all`、`first_failed_condition_is_reported`、`unknown_model_lists_known`
  - 为什么选了它、花了多少、值不值，都查得到。 `task_show_says_why_and_whether_it_was_worth_it`、`record_has_the_facts_and_no_bodies`
  - 以后改规则有数据。 `record_has_the_facts_and_no_bodies`、`few_samples_say_not_enough`、`suggests_weights_and_changes_nothing`、`records_and_scores_move_the_estimate`
- **卡**：批 1：M08；批 2B：M23 M27 M28。

### 10.4 备用和冷却

忙了等、坏了换、拒答不乱换；换之前查历史能不能带过去。一处冷却全体共用；换了谁写进记录。

- **怎么做**：第 4 节 出错、限速、冷却 {#route-4}。全部自己写。要写的：冷却、换谁、换前检查。
- **在哪测**：`linux`。2 个测试文件，23 个用例：正常 10、出错 6、断电 2、不许误伤 5。
- **先失败的**，如：`quota_wait_survives_restart`、`crash_between_switch_and_continue`、`unknown_outcome_blocks_the_switch`、`fourth_spare_is_not_tried`、`without_a_fallback_it_never_changes_vendor`。
- **不许误伤**，如：`system_switches_only_at_boundaries`、`switch_to_pricier_model_not_blocked`、`named_backup_takes_over_at_once`。
- **做完的标准**：
  - 十个会话用同一把钥匙，一个撞到限速，别的不再去撞。 `one_real_429_holds_the_other_session`、`ten_calls_one_429_one_probe`、`second_process_sees_the_cooldown`
  - 限额到了，到点自己接着做。 `quota_without_a_spare_waits`、`quota_wait_survives_restart`、`quota_wakes_at_reset`
  - 换了备用会告诉你换成了谁。 `fallback_says_who_took_over`、`every_change_says_what_and_why`
- **卡**：批 2B：M25。

### 10.5 想怎么做

一句话变成目标；按固定规则挑：直接算、直接答、一个 agent、几个 agent 分头做、一张图，或你发布过的流程；做不下去换做法。能证明一次并行读或一段脚本足够时留在单会话。其余按 M-29 选择，数量阈值由 M-161 管。需要等人或强制审查时保留相应流程和验收。

- **怎么做**：第 1.1 节 在哪写 {#route-1-1}；第 1.2 节 换别的东西 {#route-1-2}；第 1.3 节 历史怎么带 {#route-1-3}；第 3 节 先用什么方式做 {#route-3}；第 7 节 一句话变目标、换做法 {#route-7}；第 8.2 节 插话 {#route-8-2}。全部自己写。要写的：目标、选方式、出图、插话，约 1,290 行。
- **在哪测**：`linux`。9 个测试文件，114 个用例：正常 62、出错 30、断电 4、不许误伤 18。
- **先失败的**，如：`replan_crash_before_patch_asks_again`、`queued_message_survives_restart`、`patch_now_crash_then_swaps`、`bad_json_twice_falls_back`、`bans_survive_a_failed_extraction`、`still_bad_after_second_try_is_an_error`。
- **不许误伤**，如：`chitchat_has_no_plan`、`dont_email_one_client_still_sends_others`、`uncheckable_condition_still_delivers`。
- **做完的标准**：
  - 算差价不开 agent。 `five_examples_pick_the_way`、`pure_arithmetic_calls_no_model`
  - 比五份报价一次并行读完。 `five_quotes_are_read_in_parallel_by_one_agent`、`five_examples_pick_the_way`
  - 调研十个对手分头做。 `five_examples_pick_the_way`、`list_of_ten_becomes_plan`
  - 复杂设计有任务图和独立审查。 `design_without_review_is_checked_by_someone_else`、`missing_review_is_added_without_another_call`
  - “比一下这十家，别联系他们，周五前给我表格，别超过 3 美元”，四样都记住、都管用。 `limits_from_words`、`never_label_reaches_every_session`、`limits_from_the_sentence_only_tighten`、`facts_add_only_their_own_check`
  - 随口问一句，不会冒出大计划。 `chitchat_has_no_plan`、`short_question_not_planned`、`simple_ask_makes_no_extra_call`
  - 用真的程序走 2 遍（步骤在附表）。
- **卡**：批 2B：M20 M21 M22 M35 M36 M39。

### 10.6 上下文

每一步只给它要的材料；快满了先压缩，要紧的原话钉住；问你一句再接着做。新内容只加在后面，缓存不白写；压缩、找材料都能换成你的程序。

- **怎么做**：第 8 节 提问、待办、插话 {#route-8}；第 9 节 材料包 {#route-9}；第 10 节 压缩 {#route-10}；第 11 节 能换的上下文做法 {#route-11}；第 12 节 附件和时间 {#route-12}。全部自己写。要写的：材料包、压缩、外接口、提问、时间行，约 990 行。
- **在哪测**：`linux`；`macos`（M10 M32）；`windows`（M10 M32）。11 个测试文件，113 个用例：正常 66、出错 20、断电 8、不许误伤 19。
- **先失败的**，如：`list_comes_back_from_the_log`、`clock_line_not_repeated_after_restart`、`crash_during_compaction_keeps_log`、`fifty_one_items_rejected_and_old_list_kept`、`unknown_state_rejected`、`invented_path_fails_check`。
- **不许误伤**，如：`fifty_items_accepted`、`empty_list_clears`、`clock_keeps_prefix_bytes`。
- **做完的标准**：
  - 缺关键信息才问，问的时候别的照做。 `ask_returns_at_once_and_files_one_question`、`other_steps_run_while_waiting`
  - 改正在做的、加活、问进度，三样不会弄混。 `new_work_prefix_makes_a_new_task`、`progress_question_costs_nothing`、`unsure_goes_to_worker`
  - 每一步只拿到它要的东西，你说的限制一条不少，外面来的内容标得清清楚楚。 `parent_history_not_copied`、`must_and_never_always_there`、`html_page_comes_with_source_header`、`material_cannot_be_closed_from_inside`
  - 对话再长也接得下去。 `oversized_material_is_summarised_in_parts`、`both_models_down_is_mechanical`、`larger_model_exists_is_not_an_error`
  - 你定的限制不丢。 `limits_survive_three_compactions`、`pinned_block_copies_user_words`、`brief_sections_and_state_are_kept`、`pins_respect_both_caps`
  - 压坏了能退回，能找到原文。 `fork_before_compaction_sends_the_original`、`log_range_read_returns_records`
  - 想用自己的检索、排序、摘要，或整个换掉，写一个脚本就行。 `same_cases_pass_both_engines`、`one_process_per_call_with_these_ops`、`command_compactor_passes_the_contract`、`engine_only_gets_the_ops_it_takes`
  - 第二天接着聊，它知道日期变了。 `date_line_once_per_day`、`new_day_or_new_zone_adds_a_line`
  - 定时任务知道自己几点该跑。 `scheduled_task_says_when_it_was_due`
  - 用真的程序走 5 遍（步骤在附表）。
- **卡**：批 1：M09 M10 M12 M13；批 2A：M34；批 2B：M30 M32。

### 10.7 语音、图像，你自己的向量服务

听、说、画，按各家接口调；想用自己的向量、重排服务也走它。和聊天模型同一张表、同一个账。

- **怎么做**：第 14 节 向量、语音、图像 {#route-14}。全部自己写。要写的：三种接口、记账，约 350 行。
- **在哪测**：`linux`。2 个测试文件，17 个用例：正常 9、出错 6、断电 1、不许误伤 1。
- **先失败的**，如：`cut_around_booking_a_transcript`、`embed_batches_of_96_and_checks_dimensions`、`too_big_audio`、`errors_limits_and_privacy_are_the_same_as_chat`。
- **不许误伤**，如：`chat_without_media_config_starts`。
- **做完的标准**：
  - 四样各配一段就能用，云上和本机都行，花的钱进同一本账。 `speak_and_image_results_are_derived_files`、`voice_is_transcribed_when_configured`、`empty_key_sends_no_auth_header`、`cost_is_recorded_from_the_price`
  - 用真的程序走 1 遍（步骤在附表）。
- **卡**：批 4：M37。

## 11 工具和能力包

文件、网页、浏览器、表格、文档、电脑、音视频。10 个模块，39 张卡，640 个用例。设计：`03_怎么做/tools.md`。
整块的标准：六个包随程序一起发。走过引导的，五个已经开好，直接说活就行（`gateway.md` S-167）。没走引导的，用到哪个开哪个，问一次。缺什么说得清，别的照用。

### 11.1 文件和搜索

找、看、改；别人刚改过的先提醒再写。全走 `Env`，所以在隔离、容器、远程机器上一样用。

- **怎么做**：第 1 节 读写文件 {#tools-1}；第 2 节 找文件、管文件 {#tools-2}；第 6 节 附件和看图 {#tools-6}；第 13 节 小工具 {#tools-13}。用一部分：`ignore 0.4.35`（只用它判断 `.gitignore`）、`regex`。要写的：排队、版本检查、遍历、按行搜、附件、看图，约 1,350 行。
- **在哪测**：`linux`；`macos`；`windows`。12 个测试文件，89 个用例：正常 54、出错 19、断电 3、不许误伤 13。
- **先失败的**，如：`killed_holder_releases_lock`、`resume_then_write_notes`、`half_upload_not_listed`、`stale_write_refused`、`edit_errors_say_when_file_changed`、`two_processes_same_file`。
- **不许误伤**，如：`overwrite_unread_output_ok`、`write_after_formatter_needs_one_read`、`other_buckets_and_released_lock_do_not_block`。
- **做完的标准**：
  - 一次改 20 个文件是同时写的。 `ten_files_one_wave`、`file_tools_report_keyed_with_raw_path`
  - 两个会话改同一个文件，后写的会被告知，不会悄悄盖掉别人的。 `two_processes_same_file`、`stale_write_refused`、`seen_is_per_session_and_capped_at_4000`、`edit_keeps_other_change`
  - 不靠 `bash` 就能列目录、按名字找、按内容搜，结果带路径和行号。 `ls_sorts_and_marks_dirs`、`find_by_file_name`、`grep_prints_path_line_text`
  - 你从命令行、网页、手机发来的文件，都知道是什么、从哪来、又生成了什么。 `origin_is_recorded_for_each_entrance`、`kind_comes_from_header_then_extension`、`derived_links_back`
  - 图片、PDF、Office 能直接看。 `pdf_page_to_image`、`office_page_to_image`、`view_image_gives_it_straight`
  - 清单上九样都做得到。 `nine_small_things`、`find_tool_lists_all_packs_without_a_query`
  - 用真的程序走 3 遍（步骤在附表）。
- **卡**：批 1：T01；批 2A：T02 T03 T10 T11 T30。

### 11.2 按需给工具和技能

接了几百个工具也不撑爆上下文：先给名字，用到再给说明。按字、按意思两份名次合起来排，用本机的检索小模型，不叫聊天模型。

- **怎么做**：第 3 节 工具多了怎么给 {#tools-3}；第 4 节 挑技能 {#tools-4}。全部自己写。要写的：目录、查找、说明、调用、技能排序，约 940 行。
- **在哪测**：`linux`；`macos`（T06）；`windows`（T06）。8 个测试文件，68 个用例：正常 45、出错 12、断电 1、不许误伤 10。
- **先失败的**，如：`use_tool_unknown_after_crash`、`find_tool_bad_calls`、`list_and_prompt_agree`、`use_tool_same_gate`。
- **不许误伤**，如：`small_set_all_direct`、`named_tool_never_hidden`、`browser_group_fits_default_budget`。
- **做完的标准**：
  - 平时模型直接看到全部工具。 `small_set_all_direct`、`browser_group_fits_default_budget`
  - 接上几个大服务以后，它看到一张目录，查找、看说明、调用三步拿到。 `large_group_hidden_whole`、`note_lists_groups_and_names`、`list_and_prompt_agree`、`three_steps_call`
  - 批准和直接叫一模一样。 `use_tool_same_gate`
  - 装了 100 个技能也不乱，你点名的一定先用。 `hundred_skills_top5`、`named_skill_first`、`disabled_and_hidden_skills_stay_out`
  - 用真的程序走 1 遍（步骤在附表）。
- **卡**：批 2A：T04 T05 T06。

### 11.3 读网页、搜索

网页转成文字，每段记着来源；搜索默认不要钥匙。页面当资料，不当命令。

- **怎么做**：第 5 节 上网：搜、读、留来源 {#tools-5}。用一部分：`htmd 0.8.1`、`encoding_rs`；搜索服务：Exa（自带）、Tavily、Brave、DeepSeek，用哪家写在 `[search]`。要写的：抓、转、分段、留来源、搜索表，约 750 行。
- **在哪测**：`linux`；`macos`（T07 T08）；`windows`（T07 T08）。3 个测试文件，49 个用例：正常 28、出错 12、断电 3、不许误伤 6。
- **先失败的**，如：`sources_still_there_after_reopen`、`half_download_not_left`、`source_survives_restart`、`ten_thousand_nested_divs`、`locate_missing_quote_is_none`、`one_letter_off_is_still_not_found`。
- **不许误伤**，如：`big_file_points_to_curl`、`intranet_page_you_typed_opens`、`fetch_localhost_dev_server_ok`。
- **做完的标准**：
  - `search` 找到网址，`fetch` 读成干净的文字，引用带链接、抓取时间和原句。 `web_skill_teaches_the_footnote_format`、`results_are_numbered_with_date_and_short_summary`、`noise_tags_are_removed`、`search_then_fetch_then_cite`
  - 页面没了就说没了。 `gone_page_marked`、`dead_link_is_marked_not_invented`
  - 用真的程序走 3 遍（步骤在附表）。
- **卡**：批 2A：T07 T08 T09。

### 11.4 浏览器

点、填、下载；登录过期交给你，在控制台看得到那一页、随时接手；付款前停下。在一个壳里起，你的日常浏览器不碰；读到的动作先归类。

- **怎么做**：第 8 节 网页包：浏览器 {#tools-8}。直接用：`@playwright/mcp 0.0.88`。要写的：壳、身份、人接管、动作归类，约 900 行。
- **在哪测**：`linux`；`macos`；`windows`。9 个测试文件，125 个用例：正常 49、出错 44、断电 8、不许误伤 24。
- **先失败的**，如：`browser_killed_during_pay_not_repeated`、`dead_holder_is_taken_over`、`crash_on_a_paid_page_does_not_pay_again`、`host_program_needs_consent`、`missing_program_is_named`、`shipped_shell_takes_no_launch_args`。
- **不许误伤**，如：`run_code_listed_asks_once`、`evaluate_reads_table_ok`、`balanced_browser_needs_no_proxy`。
- **做完的标准**：
  - 能打开网页、点、填、选、开多个标签、上传下载、截图。 `select_tabs_and_screenshot_really_work`、`filter_ten_pages_no_prompt`、`upload_from_workspace_ok`
  - 用自己的浏览器，不碰你平时那个。 `default_has_no_identity_and_forgets`、`identity_keeps_login`、`handoff_opens_a_plain_window`
  - 要登录时把窗口交给你，弄完它接着干。 `handoff_opens_a_plain_window`、`handoff_and_return`、`expired_login_only_stops_this_step`、`auto_stops_while_you_hold_browser`
  - 只有付款、发布、删除、用你的账号发东西才问。 `payment_button_asks_without_login`、`publish_send_delete_words`、`three_profiles_verdict_table`、`filter_ten_pages_no_prompt`
  - 用真的程序走 8 遍（步骤在附表）。
- **卡**：批 2A：T12 T13 T14 T31 T32；批 4：T39。

### 11.5 表格和数据

读写 CSV、XLSX，查 SQL，画图；前导零不丢、币种不混。一个固定版本的 Python 环境；做完有检查器核数。

- **怎么做**：第 9 节 数据包 {#tools-9}。直接用：pandas、duckdb、openpyxl、xlrd、xlsxwriter。要写的：python 工具、读写检查、SQL，约 900 行。
- **在哪测**：`linux`；`macos`；`windows`。6 个测试文件，57 个用例：正常 29、出错 19、断电 2、不许误伤 7。
- **先失败的**，如：`setup_killed_reruns`、`sql_exec_killed_is_unknown`、`missing_font_is_said_even_when_warnings_are_off`、`python_error_shows_stderr_tail`、`python_timeout_defaults_to_two_minutes`。
- **不许误伤**，如：`your_own_font_and_plain_charts_are_left_alone`、`python_still_has_the_session_network`、`official_packs_ask_for_what_they_need`。
- **做完的标准**：
  - 丢给它 20 份 Excel，它找出每月支出为什么变，给新表、图和一页说明。 `twenty_books_monthly_change`
  - 原件不动。 `twenty_books_monthly_change`、`edits_go_to_a_new_file_and_lost_charts_warned`、`scripts_never_overwrite_without_asking`
  - 用真的程序走 3 遍（步骤在附表）。
- **卡**：批 2A：T15 T16 T17。

### 11.6 文档

读 PDF、Word、PPT、扫描件；写报告；渲染出来核对。每个事实带页码；没读到的写明没读到。

- **怎么做**：第 10 节 文档包 {#tools-10}。直接用：`mammoth`、`python-docx`、`python-pptx`、`openpyxl`、`pypdf`、`pdfplumber`；外部程序 LibreOffice、tesseract。要写的：取页码、选格式、核对，约 1,150 行。
- **在哪测**：`linux`；`macos`；`windows`。9 个测试文件，63 个用例：正常 32、出错 19、断电 2、不许误伤 10。
- **先失败的**，如：`convert_killed_leaves_no_half_file`、`cut_while_looking_keeps_the_file`、`no_ocr_lists_unread_pages`、`wrong_ocr_result_is_refused`、`encrypted_or_broken_file_says_so`。
- **不许误伤**，如：`full_text_pdf_has_no_warning`、`one_missing_program_keeps_other_tools`、`markdown_that_shows_code_is_still_markdown`。
- **做完的标准**：
  - PDF、Word、PPT、网页、Markdown 都能读，知道在第几页（Word 没装 LibreOffice 时说在哪个标题下）。 `word_pages_are_marked_with_libreoffice`、`word_without_libreoffice_names_the_heading`、`office_html_markdown_are_read`、`doc_read_marks_pages_and_tables`
  - 能生成 Word、PDF、PPT。 `docx_pptx_roundtrip`、`cjk_pdf_has_no_missing_glyph`
  - 交之前自己打开看一遍。 `skill_tells_to_look_at_pages`、`documents_get_layout_checks_plain_text_does_not`、`doc_check_passes_a_good_report`、`scan_and_table_pdf_to_report`
  - 用真的程序走 5 遍（步骤在附表）。
- **卡**：批 2A：T18 T19 T20 T38。

### 11.7 整理文件、虚拟桌面、设备

整理文件；在虚拟桌面里点窗口；设备先接模拟器。真桌面默认看不到也点不了，自己加一个四行的小文件才能看，只能看。

- **怎么做**：第 11 节 电脑包 {#tools-11}。直接用：`agent-desktop 1.4.1`。要写的：文件管理、虚拟桌面、设备模拟器，约 600 行。
- **在哪测**：`linux`；`macos`；`windows`。3 个测试文件，20 个用例：正常 10、出错 6、断电 2、不许误伤 2。
- **先失败的**，如：`rename_killed_midway_resumes`、`sim_restart_keeps_receipts`、`rename_collision_changes_nothing`、`rename_never_loses_a_file_on_late_collision`、`no_container_engine_says_so`。
- **不许误伤**，如：`case_only_rename_on_macos_ok`、`desktop_click_no_prompt`。
- **做完的标准**：
  - 批量改名、整理文件夹有稳妥做法。 `rename_200_files`、`rename_collision_changes_nothing`、`rename_killed_midway_resumes`、`files_skill_says_how_to_tidy_safely`
  - 要点图形界面时，在容器里的虚拟桌面上点，不动你的屏幕。 `desktop_edit_text_and_save`、`desktop_exposes_twelve_tools`、`no_container_engine_says_so`、`real_screen_is_off_and_read_only`
  - 用真的程序走 2 遍（步骤在附表）。
- **卡**：批 2A：T21 T22。

### 11.8 连接器模板

邮箱、网盘、日历、GitHub、Slack、Notion、AWS、Vercel、HubSpot；三十二家“认得的服务”敲名字就能加，Google、GitHub、Slack 这几家要先自己建应用。一家一个文件，不写代码。

- **怎么做**：第 12 节 连接器包和音视频包 {#tools-12}。直接用：各家自己的 HTTP 接口和官方 MCP。要写的：模板和名单。
- **在哪测**：`linux`；`macos`；`windows`。5 个测试文件，58 个用例：正常 23、出错 20、断电 4、不许误伤 11。
- **先失败的**，如：`sent_mail_is_found_after_a_cut`、`slack_reply_in_a_thread_is_found`、`aws_makes_one_even_when_asked_twice`、`write_action_without_kind_rejected`、`not_logged_in_says_how`、`slack_200_with_error_is_a_failure`。
- **不许误伤**，如：`github_uses_the_gh_login`、`read_action_without_class_passes_check`、`read_only_scope_can_still_read`。
- **做完的标准**：
  - 说一句“连上我的 GitHub”，登录一次就能用。 `add_github_from_chat_needs_no_click`、`github_uses_the_gh_login`
  - 用真的程序走 2 遍（步骤在附表）。
- **卡**：批 2A：T23 T24 T25 T29 T40。

### 11.9 脚本和现写工具

一小段脚本里叫很多次已有的工具；跑通了就变成一个新工具，试过当场能用，留下来要你点头。脚本当“模型”，里面每一次叫工具都过同一个闸门；权限不比它自己大。

- **怎么做**：第 14 节 agent 自己写工具 {#tools-14}。用一部分：`monty 1.7.0`（先过试验 T17）。要写的：协议、上限、断了接着做；写、试、登记、长期留下。
- **在哪测**：`linux`；`macos`；`windows`。10 个测试文件，96 个用例：正常 40、出错 37、断电 10、不许误伤 9。
- **先失败的**，如：`killed_helper_is_reported`、`a_call_done_before_hands_back_the_old_result`、`cut_off_script_goes_on_where_it_was`、`diverged_replay_stops`、`script_has_no_files_no_network`、`runaway_script_does_not_take_the_app_down`。
- **不许误伤**，如：`thirty_real_scripts_run`、`forty_page_script_asks_nothing`、`allowed_recipient_is_not_asked_again_inside`。
- **做完的标准**：
  - 缺个工具，它当场写一个、试过、就在这个任务里用。 `write_try_use_in_same_task`、`selftests_must_all_pass`、`other_steps_of_the_task_can_use_it`
  - 新工具能叫已有的工具，里面每一次照样过批准、记账、留来源。 `write_try_use_in_same_task`
  - 想长期留着，问你一次。 `keep_only_proposes`、`keep_then_new_task_same_project`、`drop_keeps_it_temporary`
  - 用真的程序走 6 遍（步骤在附表）。
- **卡**：批 2A：T33 T34 T35；批 2B：T26 T27；批 3：T37。

### 11.10 音视频

听录音出摘要；剪；配音。分段上传，长的不断。

- **怎么做**：第 12.2 节 音视频包（第 4 批，可选） {#tools-12-2}。用一部分：外部程序 `ffmpeg`；模型走各家接口。要写的：壳、分段、拼回，约 350 行。
- **在哪测**：`linux`；`macos`；`windows`。3 个测试文件，15 个用例：正常 9、出错 4、断电 1、不许误伤 1。
- **先失败的**，如：`half_output_removed`、`no_subtitle_track_says_so`、`file_names_are_not_run_by_a_shell`、`not_configured_says_key`。
- **不许误伤**，如：`media_pack_absent_changes_nothing`。
- **做完的标准**：
  - 录音转文字、文字转语音、视频抽帧取字幕、图片裁剪转格式、生图。 `png_converts_to_jpg`、`media_ops_cover_audio_cut_crop_resize`、`long_audio_split_and_join`、`speak_and_image_results_are_derived_files`、`frames_and_subtitles`
  - 用真的程序走 1 遍（步骤在附表）。
- **卡**：批 4：T28。

## 12 连接、外部 agent、远程、渠道

接外面的服务、别家的 agent、另一台机器、手机。6 个模块，46 张卡，936 个用例。设计：`03_怎么做/connect.md`。

### 12.1 MCP：本机和远程

每个会话一条自己的连接，写了 `share = true` 的才几个会话共用（自带的模板都写了）；断了自己连；登录、续期；服务器反过来问你的话原样给你看。断在半路算“不知道”，去查，不当成功。

- **怎么做**：第 2 节 连接池：断了自己接，会话各用各的 {#connect-2}；第 3 节 远程 MCP、登录、续期、撤销 {#connect-3}。用一部分：`rmcp`（传输、登录、消息格式；本机那半先过试验 T16，做不到的那几件自己写）。要写的：连接池、令牌、断线判断、反问，约 1,390 行。
- **在哪测**：`linux`；`macos`（C01 C29 C30 C03 C04）；`windows`（C01 C29 C30 C03 C04）。9 个测试文件，109 个用例：正常 48、出错 37、断电 7、不许误伤 17。
- **先失败的**，如：`kill_host_leaves_no_child`、`torn_cache_ignored`、`two_processes_refresh_once`、`call_while_down_tries_at_once_waits_10s`、`silent_call_is_cut_alone`、`progress_cannot_exceed_the_cap`。
- **不许误伤**，如：`idle_restart_is_told`、`busy_server_not_pinged`、`progress_not_cut`。
- **做完的标准**：
  - 一个 MCP 服务坏了，会话照开，好了自动能用。 `down_server_session_opens`、`call_while_down_tries_at_once_waits_10s`、`reconnect_backs_off_with_jitter`
  - 两个会话用同一个服务，互相踩不到。 `stateful_server_not_shared`、`remote_limits_shared_sessions_separate`
  - Gmail 要你确认才发，它的原话摆到你面前，你点了它才发。 `asks_server_skips_our_question`、`accept_resends_the_same_call`、`decline_is_not_done`、`a_grant_does_not_answer_for_you`
  - 打开浏览器点同意。 `callback_and_paste_first_one_wins`、`local_http_sign_in_page_opens`
  - 没有桌面就在别处打开，把最后的网址贴回来。 `paste_finishes_on_headless`、`two_step_login_from_elsewhere`
  - 以后自己续，登出立刻停用。 `logout_closes_the_open_connection`、`logout_lets_a_running_call_finish`、`logout_revokes_then_deletes`
  - 用真的程序走 6 遍（步骤在附表）。
- **卡**：批 2A：C01 C02 C03 C04 C29 C30。

### 12.2 HTTP、命令行连接

没有 MCP 的服务，写一个 TOML 就接上；回执、增量、全量都管。查询和写入分开标，后台任务里对外的写入都进动作账本。

- **怎么做**：第 1 节 连接文件 {#connect-1}；第 4 节 不写代码，把 HTTP 接口和命令行变成工具 {#connect-4}；第 5 节 会写的动作：查有没有做成、回执、撤销 {#connect-5}；第 6 节 增量同步 {#connect-6}；第 7 节 真的数据源和能重放的模拟 {#connect-7}。全部自己写。要写的：连接文件、换字、回执、增量、全量，约 2,640 行。
- **在哪测**：`linux`；`macos`（C06 C07 C33 C32 C51）；`windows`（C06 C07 C33 C32 C51）。19 个测试文件，227 个用例：正常 88、出错 90、断电 16、不许误伤 33。
- **先失败的**，如：`cut_after_send_keeps_biz_key`、`delete_cut_then_again`、`account_yes_cut_then_finished`、`every_connection_key_has_a_reader`、`name_rules_are_enforced`、`clash_with_config_mcp_is_named`。
- **不许误伤**，如：`old_mcp_table_still_works`、`dots_inside_a_value_are_fine`、`your_own_file_needs_no_reasons`。
- **做完的标准**：
  - 一个连接写一次，工具、岗位、流程一起用。 `post_really_uses_its_connection`、`post_counts_as_a_user`
  - 写几行，模型就多一个工具。 `three_examples_run`、`probe_reads_are_not_model_tools`
  - 账本（`ledger.md` 第 8 节）要的都写在连接文件里。 `declared_fields_are_used`、`lookup_exact_by_our_key`、`receipt_from_three_ways`、`undo_is_filled_when_done`
  - 只取变了的，不丢不重。 `three_pages_then_new_start`、`cut_around_each_commit_loses_and_dups_nothing`、`two_pullers_one_wins`
  - 随时能全量对一遍。 `sync_full_lists_everything_now`、`full_emits_only_changed_and_gone`
  - Google 网盘和 GitHub 用真账号跑通。 `real_needs_a_dated_record`、`drive_end_to_end`
  - 同样的过程在 CI 里不联网能重放。 `drive_end_to_end`、`revoked_then_login_continues`、`cut_mid_paging`
  - 一家服务能做到哪八样、做不到的为什么，连上以前就看得到。 `connect_show_prints_the_eight_lines`、`what_it_cannot_do_is_said_in_one_line`、`every_no_says_why`
  - 写着能做的，每一样都有测试。 `every_cell_of_the_matrix_has_a_test`、`nine_services_pass_the_connector_suite`、`suite_catches_a_template_that_lies`
  - 用真的程序走 12 遍（步骤在附表）。
- **卡**：批 2A：C05 C06 C07 C08 C09 C10 C32 C33 C51 C52。

### 12.3 外部 agent

Claude Code、Codex 当执行方；会说 ACP 的写三行就接：goose、OpenCode、Pi、ZeroClaw、Deep Agents。它们只在自己的隔离里干活，成果由我们验收；花费报不准的写“不知道”。

- **怎么做**：第 8 节 常见外部系统和 GitHub 分层样例 {#connect-8}；第 9 节 外部 agent：Claude Code、Codex 当一个步骤 {#connect-9}；第 10 节 ACP v1 和参考实现 {#connect-10}。用一部分：ACP 第 1 版协议；`claude -p`、`codex exec --json`。要写的：两家的读法、ACP 最小客户端、参考实现，约 1,310 行。
- **在哪测**：`linux`；`macos`（C40 C11 C31 C28 C12 C48 C49）；`windows`（C40 C11 C31 C28 C12 C48 C49）。14 个测试文件，157 个用例：正常 66、出错 47、断电 22、不许误伤 22。
- **先失败的**，如：`agent_dies_while_you_decide`、`action_cut_halfway_is_checked_not_redone`、`ext_json_is_written_before_the_material`、`reviewer_cannot_comment`、`made_up_line_goes_back`、`a_new_push_means_the_old_review_is_not_posted`。
- **不许误伤**，如：`clean_pr_passes`、`ordinary_commands_pass_without_asking`、`works_with_the_network_off`。
- **做完的标准**：
  - 十样系统同一种接法。 `every_template_lists`、`temporal_starts_once_per_key`
  - 模板内容归 T（T-79），这里定走哪条路。
  - 步骤写 `executor = "claude"` 就由它做，进度、花费、结果回到同一个任务。 `progress_is_seen_while_it_works`、`claude_result_cost_resume`、`resumed_total_counted_once`
  - 它用得上你接好的工具，你说过不许做的它也做不了。 `outside_calls_take_the_same_gate_and_ledger`、`its_commands_are_judged_as_ours`、`ruled_out_task_needs_an_agent_that_asks`
  - 它半路死了，做完了什么、改了哪些文件、哪样说不清，都列给你看。 `sheet_says_what_is_done_and_what_is_not`、`show_prints_what_is_left`、`own_publish_cut_halfway_is_checked_first`
  - 原来那场能接就接，接不上的，新开一场或换一家，都从那里接着做。 `the_old_session_goes_on_in_the_next_try`、`a_new_try_keeps_the_copy_and_the_start`、`another_executor_gets_the_sheet_and_the_files`
  - 会说 ACP 的 agent，写三行声明就能接。 `three_lines_are_enough`、`acp_passes_the_executor_suite`
  - 用真的程序走 10 遍（步骤在附表）。
- **卡**：批 3：C11 C12 C27 C28 C31 C40 C48 C49。

### 12.4 你的设备

主程序在云上，家里的 Mac 不开端口也连得上：找文件、收发文件、在那台上跑一步；睡着了照实说，醒了接着做。设备自己连出来，当成一个连接，过同一道闸门；每次调用有编号，断了先问再说；能给什么只听那台的。

- **怎么做**：第 11.1 节 你的设备自己连出来：配对、在不在、撤 {#connect-11-1}；第 11.2 节 一次调用、一个文件：断了不丢，不做两遍 {#connect-11-2}；第 11.3 节 设备那一头 {#connect-11-3}；第 11.4 节 线上的每一句话，和一份能抄的样例 {#connect-11-4}；第 11.5 节 把一整步交给设备 {#connect-11-5}。用一部分：话照 MCP 说，类型用 `rmcp` 的；线用已有的推送加 `POST`。要写的：编号和对账、传文件、配对和撤、设备端、自带的工具、契约测试，约 2,870 行。
- **在哪测**：`linux`；`macos`（C42 C44 C47 C45 C46）；`windows`（C42 C44 C47 C45 C46）。9 个测试文件，123 个用例：正常 43、出错 51、断电 15、不许误伤 14。
- **先失败的**，如：`drop_before_it_was_read_sends_again`、`upload_goes_on_after_a_restart`、`cut_at_the_last_rename`、`write_is_never_resent_without_a_never`、`gone_for_a_minute_is_told_apart`、`forged_numbers_change_nothing`。
- **不许误伤**，如：`long_call_with_progress_is_not_cut`、`bigger_file_passes_after_one_line`、`slow_device_holds_nobody_else`。
- **做完的标准**：
  - 主程序在云上，家里的 Mac 不开端口也连得上，你点过头它才算数。 `root_is_a_folder_on_the_other_machine`、`one_ssh_per_machine`、`result_cost_artifact_come_back`
  - 睡着、断网的时候照实说，回来了活自己接着做。 `drop_after_submit_one_task`、`resubmit_after_restart_same_bytes`、`six_hour_offline_keeps_task`、`heard_twice_counts_once`
  - 不想要了，一条命令当场断干净。 `pair_join_and_your_yes`、`join_then_yes_in_one_sitting`、`no_and_silence_keep_it_out`、`only_you_can_let_a_device_in`
  - 调用做到一半断了线，接上以后拿得到结果，一件事不做两遍。 `offline_is_said_in_one_sentence`、`offline_then_back_wakes_the_step`、`waiting_step_survives_a_restart`、`short_drop_is_not_offline`
  - 传到一半的文件从断的地方接着传。 `remove_cuts_and_wakes`、`cut_while_removing`、`old_pairing_never_comes_back`、`removed_device_cleans_up_after_itself`
  - 那台能给什么，只有坐在它前面的人说了算。 `write_is_never_resent_without_a_never`、`drop_before_it_was_read_sends_again`、`same_number_twice_runs_once`、`messy_line_still_ends_right`
  - 主程序就是被人拿下了，也多拿不到一个文件夹。 `upload_goes_on_after_a_restart`、`upload_goes_on_where_it_stopped`、`killed_device_comes_back_and_finishes`
  - 别人照一份文档、抄一个一百多行的脚本，就能把自己的设备接进来。 `outside_the_folders_is_refused`、`approved_by_the_other_side_means_nothing`、`folder_added_while_it_runs`
  - 写得对不对，跑一条测试就知道。 `approved_by_the_other_side_means_nothing`、`hidden_things_stay_hidden`、`whole_home_shared_still_finds_ordinary_files`
  - 流程里写 `executor = "remote:mac"`，这一步就在家里那台上做，结果、花费、待办照样回来。 `sample_device_passes_the_suite`、`every_sentence_in_the_doc_is_real`、`sample_stays_short_and_plain`、`device_in_rust_through_the_open_door`
  - 用真的程序走 7 遍（步骤在附表）。
- **卡**：批 3：C42 C43 C44 C45 C47；批 4：C46。

### 12.5 远程机器

一行配置，把活派到另一台机器。那台上也是同一个程序，走 ssh；断了接着连，不重做。

- **怎么做**：第 11 节 远程机器 {#connect-11}。直接用：系统的 `ssh`。要写的：派活、接着看、收结果、救援，约 300 行。
- **在哪测**：`linux`；`macos`；`windows`。2 个测试文件，29 个用例：正常 9、出错 12、断电 5、不许误伤 3。
- **先失败的**，如：`drop_after_submit_one_task`、`resubmit_after_restart_same_bytes`、`heard_twice_counts_once`、`one_way_in_only`、`version_mismatch`、`password_prompt_is_explained`。
- **不许误伤**，如：`default_install_is_found_over_real_ssh`、`remote_ask_answered_here`、`six_hour_offline_keeps_task`。
- **做完的标准**：
  - 配 `[remote.box] ssh = "me@box"`、`root = "~/proj"`，步骤写 `executor = "remote:box"`。 `suite_catches_devices_that_misbehave`、`sample_device_passes_the_suite`
  - 断网接着看，不做两遍。 `whole_step_runs_on_the_device`、`waiting_there_is_answered_here`、`line_drops_in_the_middle_one_task`
  - 用真的程序走 1 遍（步骤在附表）。
- **卡**：批 3：C13。

### 12.6 手机和聊天软件

Telegram 必做并真测；飞书、企业微信、Slack、Discord 同一种写法，可选，不挡门；都进同一个 Gateway：派活、聊天、批准、收结果。收到先落盘再回；发到一半断了，拿对方的消息编号去核对；别的平台由外面的程序连进来。

- **怎么做**：第 12 节 渠道：谁在说话、能做什么 {#connect-12}；第 13 节 收：先存下来，再说收到 {#connect-13}；第 14 节 发：一张待发表 {#connect-14}；第 15 节 什么时候打扰你 {#connect-15}；第 16 节 Telegram {#connect-16}；第 17 节 聊天平台：同一种写法 {#connect-17}。用一部分：`tokio-tungstenite`（长连接）；加密用程序里已有的 `rustls`、`aws-lc-rs`。要写的：配对、收件、待发、通知、一份长连接、各家的翻译，约 3,760 行。
- **在哪测**：`linux`；`macos`（C14 C15 C16 C34 C17 C18 C36 C35 C39 C37 C38 C19 C20）；`windows`（C14 C15 C16 C34 C17 C18 C36 C35 C39 C37 C38 C19 C20）。23 个测试文件，291 个用例：正常 130、出错 83、断电 28、不许误伤 50。
- **先失败的**，如：`replace_is_all_or_nothing`、`cut_around_the_put`、`cut_during_processing_does_it_once`、`stranger_gets_one_code`、`code_expires`、`three_codes_at_a_time`。
- **不许误伤**，如：`paired_person_can_approve`、`family_with_see_all_sees_everything`、`hear_group_reads_all`。
- **做完的标准**：
  - 陌生人只得到一个配对码。 `stranger_gets_one_code`、`group_stranger_ignored`
  - 能做什么一项项给。 `first_is_owner_later_get_less`、`allow_writes_the_whole_set`、`missing_right_says_which`、`viewer_cannot_approve`
  - 别人在聊天里怎么问，都只看得到他自己的。 `plain_words_show_only_their_own`
  - 每句话正好办一次。 `put_saves_rows_and_position_together`、`cut_around_the_put`、`cut_during_processing_does_it_once`、`store_failure_does_not_advance`、`cut_between_joining_and_sending`、`three_quick_lines_are_one_turn`
  - 从哪来、谁说的、变成了什么都查得到。 `log_is_kept_body_cleared_after_7_days`、`source_line_and_external_mark`、`quoting_an_old_result_names_the_task`
  - 任务完成和“要告诉你”是同一次提交。 `done_and_notice_same_commit`
  - 连不上就补发，说不清的不盲目再发。 `no_next_target_keeps_trying`、`refused_send_is_not_unsure`、`never_resent_blindly`、`timeout_is_unsure`
  - 对方只说收下了，就写收下了，不写送到了。 `sent_means_taken_not_delivered`、`no_receipt_is_never_called_delivered`
  - 没送成的只重送，一次模型都不叫。 `resend_moves_the_message_and_nothing_else`、`only_what_did_not_arrive_is_sent_again`
  - 该说的说一次，夜里攒着，没变化不响。 `same_key_is_told_once`、`quiet_hours_are_merged`、`no_change_says_nothing`
  - 手机上能批、能改、能收文件。 `paired_person_can_approve`、`edit_then_send_from_phone`、`phone_web_phone`
  - 填一个令牌就能用。 `token_alone_is_enough`
  - Telegram 能点按钮批准，不用公网地址。 `phone_web_phone`、`telegram_passes_the_channel_suite`
  - 别的平台写个小程序连上 Gateway 就能用，不用重编。 `outside_program_becomes_a_channel`、`script_channel_passes_the_channel_suite`、`channel_from_a_script_needs_no_rebuild`
  - 用真的程序走 18 遍（步骤在附表）。
- **卡**：批 4：C14 C15 C16 C17 C18 C19 C20 C34 C35 C36 C37 C38 C39 C41 C50。

## 13 子 agent、岗位、团队

谁叫谁、谁能做什么、活怎么交接。4 个模块，23 张卡，318 个用例。设计：`03_怎么做/team.md`。

### 13.1 叫子 agent

叫一个来帮忙，等它或不等它；能指定模型、工具、预算。子任务就是任务图里的一棵，临时叫来的，权限不超过叫它的人；岗位用你批给它的那份。

- **怎么做**：第 2 节 `agent` 工具：叫人干活 {#team-2}；第 4 节 权限、钱、期限、取消怎么往下传 {#team-4}；第 5 节 角色文件 {#team-5}。全部自己写。要写的：叫、等、收结果、转交、权限取交集，约 1,250 行。
- **在哪测**：`linux`；`macos`（A02 A04 A05 A06）；`windows`（A02 A04 A06）。10 个测试文件，87 个用例：正常 46、出错 17、断电 7、不许误伤 17。
- **先失败的**，如：`cut_around_call_leaves_exactly_one_child`、`cut_around_child_end_keeps_end_and_message_together`、`delivery_survives_a_cut_at_every_seam`、`wider_names_each_thing_that_got_looser`、`chat_that_cannot_be_exported_creates_nothing`、`each_refusal_is_exact_and_creates_nothing`。
- **不许误伤**，如：`role_wants_extra_tool_still_starts`、`narrower_or_equal_is_not_wider`、`call_without_chat_carries_nothing`。
- **做完的标准**：
  - 一个工具，能等、放后台、交给岗位、接着问、一次开几个、取消。 `each_way_of_asking_returns_its_form`、`three_parallel_researchers_ask_nothing`、`list_status_and_cancel_touch_only_what_they_name`
  - 每次都能临时换配置。 `unwritten_settings_come_from_the_caller_and_written_ones_land`、`call_makes_one_child_with_title_and_limits`
  - 临时子 agent 每一层只会更窄。 `random_three_layers_only_ever_get_narrower`、`narrowed_call_still_runs`、`bound_is_recomputed_when_a_post_above_narrows`
  - 岗位用你批给它的那份。 `post_bound_ignores_the_caller_but_keeps_its_marks`、`post_keeps_own_rights_when_called_by_readonly_parent`、`widened_role_gives_posts_nothing_new`、`self_edit_adding_tool_waits`
  - 父任务一停，下面全停。 `stopping_the_top_stops_every_level_below`、`parent_end_cancels_unkept_children`
  - 写一个文件就多一种角色。 `files_only_pack_needs_no_rebuild`、`running_session_keeps_snapshot`
  - 自带七个。 `five_added_roles_have_the_listed_tools_and_text`
  - 谁也不能靠改角色文件给自己加权限。 `widened_role_gives_posts_nothing_new`、`temporary_sub_agent_uses_the_current_file_but_never_exceeds_parent`、`untrusted_project_role_is_ignored_and_two_new_keys_are_read`
  - 用真的程序走 1 遍（步骤在附表）。
- **卡**：批 2B：A02 A04 A05 A06 A07 A09。

### 13.2 岗位和团队

一句话建一整队，长期在；停用、复制、接着开；给一个岗位一个部门，它自己招人、换人。岗位是带版本的数据；你自己改的不问，agent 提的、超出它自己权限才问你。

- **怎么做**：第 1 节 岗位、角色、团队、会话、尝试 {#team-1}；第 6 节 建、改、停、删岗位 {#team-6}；第 7 节 团队 {#team-7}；第 8 节 找合适的 agent {#team-8}。全部自己写。要写的：岗位存法、提案、试岗、团队、找人、转正、换人、成绩，约 2,200 行。
- **在哪测**：`linux`；`macos`（A01 A12 A14）；`windows`（A01 A12 A14）。15 个测试文件，158 个用例：正常 71、出错 42、断电 12、不许误伤 33。
- **先失败的**，如：`cut_around_a_new_version_keeps_both_or_neither`、`same_request_after_restart_adds_nothing`、`cut_around_approval_keeps_limits_and_live_together`、`stale_base_merges_unless_the_same_key_was_changed`、`team_tree_refuses_cycles_and_a_sixth_level`、`team_key_on_edit_checks_the_team_and_the_lead`。
- **不许误伤**，如：`paused_agent_finishes_current_attempt`、`sleep_does_not_move_the_date_you_wrote`、`create_within_rights_asks_nothing`。
- **做完的标准**：
  - 五样东西各存各的。 `two_edits_then_rollback_to_first_is_version_four`、`agent_is_in_one_team_and_chain_walks_up`、`narrow_edit_keeps_session`、`role_text_edit_needs_no_approval`
  - 岗位闲着时只是库里一行，不开进程、不占模型。 `fifty_idle_posts_cost_nothing`
  - 能改、能回到旧版本。 `two_edits_then_rollback_to_first_is_version_four`、`undo_line_from_the_notice_runs_as_written`、`rolled_back_post_next_day_uses_the_current_version`
  - 你说一句，或有权的 agent 提一下，岗位就建好。 `create_within_rights_asks_nothing`、`one_wider_agent_proposes_the_whole_batch`、`org_tool_text_is_exact_and_passes_the_contract`
  - 没超过建它的人的权限不用点头。 `create_within_rights_asks_nothing`、`one_wider_agent_proposes_the_whole_batch`、`boss_edits_member_at_once`
  - 超了的，一条待办写清多了什么、试岗如何。 `one_wider_agent_proposes_the_whole_batch`、`over_rights_runs_trial_and_puts_the_result_in_the_ask`、`no_trial_task_says_so`、`failed_trial_still_reaches_user`
  - 临时叫来的帮手做得好，一句话留下当长期岗位。 `promoted_helper_keeps_what_it_ran_with`、`promoting_never_widens`、`running_helper_goes_on_after_promotion`
  - 换人只要一步，旧的把手上的做完，后面的活全归新的。 `swap_moves_everything_in_one_commit`、`a_replaced_post_finishes_and_the_next_try_goes_to_the_new_one`、`a_swap_moves_the_schedules_too`
  - 你说一句，岗位、团队、定时、上限一起建好。 `a_week_runs_by_itself_and_asks_nothing`、`approved_team_gets_trigger_and_limits_at_once`、`bad_second_trigger_builds_nothing`、`one_call_builds_a_team_of_three_and_asks_nothing`
  - 第二天它自己开始干。 `next_day_work_goes_to_the_post`、`a_week_runs_by_itself_and_asks_nothing`
  - 给一个岗位一个部门，它在你给的钱和权限里自己招人、派活、换人，不用一次次问你。 `post_fills_in_what_it_left_out`、`fifty_first_agent_waits_for_you`、`swap_within_your_team_asks_nothing`
  - 写 `to: "auto"`，系统挑一个能干、有空、没超额的，并说明为什么。 `auto_gives_the_task_to_the_post_and_says_why`、`auto_pick_is_written_with_the_task`、`six_questions_each_find_the_right_post`
  - 每个岗位做成几次、退回几次、花多少、为什么没成，负责人自己看得到。 `record_counts_what_a_person_would`、`list_and_get_carry_the_record`、`report_and_org_list_say_the_same`
  - 用真的程序走 3 遍（步骤在附表）。
- **卡**：批 2B：A01 A10 A11 A12 A13 A14 A20 A21 A22 A23；批 3：A15。

### 13.3 agent 之间传话

传话、问话、等回话，不丢不重。和任务状态同一次提交。

- **怎么做**：第 3 节 结果一定送到 {#team-3}；第 9 节 消息 {#team-9}。全部自己写。要写的：存、送、唤醒、到期、边界，约 950 行。
- **在哪测**：`linux`。8 个测试文件，62 个用例：正常 35、出错 12、断电 7、不许误伤 8。
- **先失败的**，如：`cut_between_send_and_ack_only_acks`、`cut_while_crossing_cancel_closes_both_or_neither`、`cut_around_post_keeps_row_and_note_together`、`a_post_woken_by_a_banned_task_is_banned_too`、`message_at_the_last_moment_is_not_lost`、`failed_wake_retries_then_tells_you`。
- **不许误伤**，如：`request_started_in_time_is_never_chased`、`user_reply_resets_hops`、`closed_lid_does_not_escalate`。
- **做完的标准**：
  - 父会话在等、在忙、关了、被杀了、开在另一个终端里，结果都只收到一次。 `delivery_survives_a_cut_at_every_seam`、`background_result_after_week_still_arrives`、`message_to_a_chat_arrives_once`、`user_message_during_wait_is_heard`
  - 两个 agent 不用同时在线也能说上话。 `next_day_reply_five_sends_one_task`、`two_agents_asking_each_other_both_move_on`
  - 四种来往各有确认、期限和去重。 `request_started_in_time_is_never_chased`、`request_not_started_in_an_hour_tells_the_caller_why`、`hand_over_not_started_in_an_hour_tells_both`、`unanswered_question_goes_to_the_boss_then_to_you`、`next_day_reply_five_sends_one_task`、`same_call_sent_again_is_the_same_child`
  - 不会聊到半夜把钱花光。 `eight_hops_stop_waking_and_ask_you`、`forty_on_one_thread_without_you_stops_and_asks`、`more_than_sixty_an_hour_wait_and_drip_every_ten_minutes`
- **卡**：批 1：A18；批 2B：A03 A08 A19；批 4：A16。

### 13.4 看板

谁在做什么、做成几件、花了多少。从账里算，不另记。

- **怎么做**：第 10 节 只有一方对外答复 {#team-10}；第 11 节 工作看板 {#team-11}。全部自己写。要写的：六件事分开记、看板数据，约 420 行。
- **在哪测**：`linux`。2 个测试文件，11 个用例：正常 6、出错 2、断电 1、不许误伤 2。
- **先失败的**，如：`parent_gone_next_day_still_one_send_and_one_charge`、`failed_notice_retries_only_the_notice`、`every_task_has_exactly_one_owner`。
- **不许误伤**，如：`child_approval_reaches_user_directly`、`board_works_while_all_slots_full`。
- **做完的标准**：
  - 五个子 agent 干活，你只收到一份答复。 `only_the_top_task_tells_you`、`child_message_to_user_goes_to_its_lead`
  - 通知没发出去只重发通知。 `failed_notice_retries_only_the_notice`
  - 五十个 agent、两百个任务，一眼看清谁在干什么、卡在哪、等谁。 `board_shows_every_field_in_at_most_eight_queries`、`lane_is_the_first_that_matches_from_the_top`、`agent_board_prints_the_lanes`
- **卡**：批 4：A17。

## 14 记忆和项目

记住、找到、忘干净、从失败里学、隔天接着干。5 个模块，26 张卡，446 个用例。设计：`03_怎么做/memory.md`。

### 14.1 记忆：写、找、带进对话

记你说过的，带着原话和日期；改了就换掉旧的；每次回答能查给过它哪几条。按字、按意思两样找，都用检索那一块的切词、向量、合并；向量存同一个库。

- **怎么做**：第 1 节 存什么 {#memory-1}；第 2 节 写进来 {#memory-2}；第 3 节 放进对话 {#memory-3}；第 4 节 找 {#memory-4}；第 9 节 命令、工具、配置 {#memory-9}。用一部分：SQLite 自带的 FTS5。要写的：存改、把关、查找、带进对话、抽取，约 1,860 行。
- **在哪测**：`linux`；`macos`（N23 N05 N24 N06）。12 个测试文件，204 个用例：正常 128、出错 36、断电 10、不许误伤 30。
- **先失败的**，如：`kept_preference_moves_over_in_one_step`、`edit_crash_leaves_one_live`、`promotion_crash_is_all_or_nothing`、`too_long_says_how`、`second_live_key_refused`、`only_one_file_touches_the_noted_table`。
- **不许误伤**，如：`no_key_still_saved`、`same_words_in_another_project_stay_apart`、`someone_elses_entry_can_be_corrected`。
- **做完的标准**：
  - 一条记忆说得清是谁说的、什么时候、凭什么、对谁有效。 `each_basis_is_said_in_plain_words`、`shares_entries_not_transcripts`、`other_project_not_injected`、`export_has_every_row_and_link`
  - 项目里的决定、证据、交付物能顺着连线走到。 `project_links_walk`、`sources_and_artifacts_get_linked`
  - 想多记一种东西（人、欠谁一个答复），写几行配置就行。 `pack_kind_is_saved_changed_and_forgotten`
  - 不弹窗。 `internal_tools_are_local`、`daily_40_balanced`、`daily_40_no_extra_asks`
  - 你说的、验过的直接生效。 `table_user_command_is_said_live`、`table_quote_from_chat_is_said_live`、`table_passed_step_is_verified_live`、`accepted_step_promotes`
  - 别的先当候选，用到时说明没证实。 `table_outside_material_is_candidate`、`table_no_proof_is_inferred_candidate`、`one_block_after_your_message`、`each_basis_is_said_in_plain_words`
  - 例外只有一样：它从聊天里听出来的偏好，你点头以前不用，下次打开对话时用一行字问你留不留。 `noted_line_and_the_three_answers`
  - 进了哪个团队，就看得到那个团队记下的。 `teammate_note_reaches_the_next_piece_of_work`
  - 离开了当场看不到。 `scopes_follow_the_team_of_this_moment`
  - 不用提醒，它就知道你的习惯和项目现状。 `from_now_use_this_template`、`one_block_after_your_message`、`project_card_first_message_and_after_compaction`
  - 每次回答能查给过它哪几条。 `uses_lists_what_was_given`、`memory_command_shows_last_answer`、`slash_memory_shows_last_answer`、`search_records_what_it_gave`
  - 两条记忆打架，写在一起给它，说清哪条新。 `conflicting_pair_is_shown_together`
  - 中文、英文、编号、文件名都搜得到。 `substring_3000_random`、`query_builds_phrases_and_prefix`、`index_folds_width_and_case`、`written_files_and_plans_indexed`
  - 别的项目的东西不会自己混进来，但你问就找得到。 `other_project_not_injected`、`chat_search_covers_your_scopes`、`named_project_is_included`、`threshold_in_two_projects`
  - 用真的程序走 4 遍（步骤在附表）。
- **卡**：批 4：N02 N03 N04 N05 N06 N11 N16 N17 N23 N24 N27。

### 14.2 找历史

“上次那个怎么做的”，找得到原文。索引单独一个文件，坏了从日志重建。

- **怎么做**：第 5 节 找回以前的对话和文件 {#memory-5}。全部自己写。要写的：索引、收工整理、打开原文，约 400 行。
- **在哪测**：`linux`；`macos`（N07 N08）；`windows`（N07）。4 个测试文件，55 个用例：正常 36、出错 9、断电 5、不许误伤 5。
- **先失败的**，如：`ended_task_settled_after_restart`、`settle_twice_same_rows`、`index_resume_same_rows`、`broken_history_file_is_rebuilt_from_logs`、`erased_says_when`、`not_found_says_what_was_searched`。
- **不许误伤**，如：`private_chat_is_not_indexed`、`new_message_found_at_once`、`search_answers_while_rebuilding`。
- **做完的标准**：
  - 问“上次说的门槛是多少”，拿到原话、链接、日期，后来改过的一并说。 `pt09_find_the_threshold_then_forget`、`later_change_is_said`、`quote_vs_summary_marked`
  - 找不到就说找不到。 `not_found_says_what_was_searched`
  - 用真的程序走 2 遍（步骤在附表）。
- **卡**：批 4：N07 N08 N29。

### 14.3 忘记

说忘就搜不到、带不进来：记忆和索引都删，在这台电脑上恢复旧备份也不会回来；你自己当初说的那句话要另点一下才抹，交付物和你的文件只列给你看。从来源一路删到派生的；删完再搜一遍证明。

- **怎么做**：第 6 节 忘记 {#memory-6}。全部自己写。要写的：从来源删到派生、恢复后重做，约 470 行。
- **在哪测**：`linux`；`macos`；`windows`。4 个测试文件，39 个用例：正常 24、出错 6、断电 3、不许误伤 6。
- **先失败的**，如：`begin_is_on_disk_before_anything`、`crash_at_each_step_then_done`、`restore_crash_midway_still_forgets_everything`、`turning_an_old_one_back_on_does_not_replace_the_new_one`、`pack_data_written_back_later_goes_too`、`locked_chat_erased_later`。
- **不许误伤**，如：`other_memories_untouched`、`keep_supported_keeps_fact`、`ten_from_a_chat_go_at_once`。
- **做完的标准**：
  - 说忘掉，几秒内搜不到、带不进来，磁盘上也没有。 `forgotten_word_in_no_file`、`ax15_deleted_source_never_returns`、`pt09_find_the_threshold_then_forget`、`readers_delay_page_flush`
  - 在这台电脑上恢复旧备份它也回不来。 `restore_old_backup_stays_forgotten`、`restore_crash_midway_still_forgets_everything`、`restored_output_scrubbed_from_old_waiting_lines`、`history_is_rebuilt_after_a_restore`
  - 管不了的照实列。 `ended_output_scrubbed_and_sent_action_row_stays`、`forgotten_word_in_no_file`、`output_of_running_task_scrubbed_when_it_ends`、`locked_chat_erased_later`
  - 用真的程序走 3 遍（步骤在附表）。
- **卡**：批 4：N09 N10 N25。

### 14.4 从失败里学

做砸的攒起来，写出候选改法，老题重跑，好了才给你点头。只改文字和参数，不给自己加权限。

- **怎么做**：第 8 节 从结果里学 {#memory-8}。全部自己写。要写的：归类、出候选、重放、上线、退回，约 800 行。
- **在哪测**：`linux`；`macos`（N20 N21）。4 个测试文件，57 个用例：正常 38、出错 5、断电 6、不许误伤 8。
- **先失败的**，如：`sample_survives_a_cut_once`、`cut_around_the_third_time_question`、`cut_while_holding_the_files`、`draft_with_permission_key_dropped`、`private_samples_stay_out_of_a_normal_model`、`there_is_no_kind_for_permissions`。
- **不许误伤**，如：`private_case_not_listed`、`skill_with_plain_steps_ok`、`your_evals_join_at_most_ten`。
- **做完的标准**：
  - 同一类错犯了三次，它自己写出一个改法，在副本里重放证明有用，请你点一次头。 `third_failure_ends_in_one_button`、`passed_draft_asks_once`
  - 上线后变差自动退回。 `worse_results_revert_by_themselves`、`revert_takes_out_only_what_it_added`、`auto_revert_never_undoes_your_edit`
  - 做成三次的活，问你一次：存成流程，还是写成技能。 `third_time_is_one_question`、`success_draft_says_what_it_kept`
  - 没选以前不花钱。 `third_time_is_one_question`
  - 用真的程序走 1 遍（步骤在附表）。
- **卡**：批 4：N18 N19 N20 N21。

### 14.5 项目，隔天接着干

今天说“接着做”，只重做变了的，写清和上次差在哪。出处存着原句和版本，先查变没变。

- **怎么做**：第 1.3 节 怎么连 {#memory-1-3}；第 7 节 项目和接着干 {#memory-7}。全部自己写。要写的：项目、简报、核出处、写差异，约 900 行。
- **在哪测**：`linux`；`macos`（N12 N15 N28 N22）；`windows`（N12）。8 个测试文件，91 个用例：正常 67、出错 9、断电 3、不许误伤 12。
- **先失败的**，如：`two_first_uses_make_one_project`、`resume_go_twice_patches_once`、`correction_stands_when_cut_before_the_answer`、`session_moving_it_far_away_becomes_a_todo`、`session_cannot_pull_another_project_into_its_folder`、`stale_base_shows_current`。
- **不许误伤**，如：`new_folder_needs_no_setup`、`moved_folder_keeps_memories`、`path_you_typed_moves_without_asking`。
- **做完的标准**：
  - 项目不用先建。 `first_task_or_memory_makes_the_project`、`new_folder_needs_no_setup`、`two_first_uses_make_one_project`
  - 第二天在新对话里说“继续”，它说清上次到哪、哪些变了，只重做受影响的，交一份写明差异和缺口的新报告。 `pt08_two_new_reports_redo_only_what_changed`、`look_first_writes_nothing`、`resume_redoes_only_affected`、`delta_has_four_parts`
  - 改了一个数，当场说清哪几份旧活用过它。 `correction_names_the_work_that_used_it`
  - 以前一整场讨论说了什么、定了什么、交过哪几版，能一次列出来。 `whole_chat_lists_turns_decisions_and_versions`
  - 用真的程序走 4 遍（步骤在附表）。
- **卡**：批 4：N12 N14 N15 N22 N28。

## 15 找资料

按字、按意思一起找：文件夹、项目文档、记忆、旧对话、网页、连着的服务。7 个模块，12 张卡，162 个用例。设计：`03_怎么做/find.md`。

### 15.1 来源的口子和合并

几路资料一次搜；再加一路，和自带的走同一个门。每路只交名次，按名次合并，不比分数；一路慢、一路坏不拖住别的。

- **怎么做**：第 1 节 一套检索，一路一个来源 {#find-1}。全部自己写。要写的：口子、登记、合并、拼回、公共测试。
- **在哪测**：`linux`。2 个测试文件，12 个用例：正常 7、出错 2、不许误伤 3。
- **先失败的**，如：`two_sources_with_one_name_refuse_to_start`、`close_line_drops_only_meaning_hits`。
- **不许误伤**，如：`source_that_only_searches_is_enough`、`naming_one_source_lifts_the_share`、`english_question_order_is_not_hurt`。
- **做完的标准**：
  - 几路资料一次搜，一路坏了别的照给。 `slow_source_does_not_hold_the_others`、`broken_program_costs_only_itself`
  - 加一路和自带的走同一个门。 `every_source_passes_the_same_suite`、`program_source_answers_the_same_questions`
  - 用真的程序走 1 遍（步骤在附表）。
- **卡**：批 2A：K02。

### 15.2 切词和切段

搜到的是答得上的那一小段，知道是哪份、哪一节。中文按两个字切；一段不超过 1200 字节，照页、标题、段落断；段落头由代码拼。

- **怎么做**：第 3 节 切词和切段 {#find-3}。全部自己写。要写的：切词、切段、段落头，约 180 行。
- **在哪测**：`linux`。2 个测试文件，14 个用例：正常 10、出错 2、不许误伤 2。
- **先失败的**，如：`query_syntax_is_escaped`、`words_are_cut_in_one_file_only`。
- **不许误伤**，如：`loose_drops_common_words`、`short_sections_stay_apart`。
- **做完的标准**：
  - 搜到的是答得上的那一小段，不是半页不相干的话。 `pieces_put_together_are_the_text`、`breaks_come_at_blank_lines_then_sentences`、`neighbours_are_joined_once`
  - 表格每一段都看得出是哪一列。 `table_pieces_repeat_the_header`
- **卡**：批 2A：K03。

### 15.3 本机小模型

换个说法、换种语言也找得到；不联网、不花钱、不外发。随安装带一个 124 MB 的包，用到才载入，5 分钟没人用就放掉；没有它照样按字找。

- **怎么做**：第 1.1 节 放哪 {#find-1-1}；第 2 节 本机小模型 {#find-2}。用一部分：`rten 0.28.0`；模型 `bekko-embedding-v1-a8m`（备选 `granite-embedding-97m-multilingual-r2`，试验 T19 定）。要写的：切 token、排队、int8、下载和核对。
- **在哪测**：`tools`（K01 K10）；`macos`；`windows`；`linux`（K04 K10）。14 个测试文件，35 个用例：正常 19、出错 10、断电 2、不许误伤 4。
- **先失败的**，如：`cut_during_the_model_download`、`cut_while_swapping_the_packs_is_fixed_by_running_again`、`a_target_where_both_are_too_slow_is_named`、`license_and_origin_are_written_down`、`changed_upstream_file_stops_the_build`。
- **不许误伤**，如：`a_question_jumps_the_queue`、`too_long_text_is_cut_not_refused`、`install_works_with_and_without_the_model`。
- **做完的标准**：
  - 按意思找默认就开着，在本机算。 `works_by_meaning_with_nothing_configured`、`nothing_is_downloaded_while_running`、`real_model_matches_on_this_system`
  - 没有模型，照样按字找。 `no_model_still_finds_words_and_says_so_once`、`install_works_with_and_without_the_model`
  - 用真的程序走 4 遍（步骤在附表）。
- **卡**：批 1：K01；批 2A：K04 K10。

### 15.4 索引文件和后台

文件改了跟着变，删了、忘了一处不剩；后台不拖慢聊天。一路一个 SQLite 文件，坏了自己重建；一份文档的新旧在一个事务里换。

- **怎么做**：第 4 节 索引文件和后台 {#find-4}。用一部分：SQLite 自带的 FTS5。要写的：索引、看变化、补向量、忘记，约 540 行。
- **在哪测**：`linux`。2 个测试文件，14 个用例：正常 5、出错 4、断电 2、不许误伤 3。
- **先失败的**，如：`cut_between_pieces_and_vectors`、`cut_in_the_middle_of_forgetting`、`broken_index_file_is_rebuilt_alone`、`full_disk_keeps_the_old_index`、`withdrawn_file_is_not_read_back`。
- **不许误伤**，如：`touched_but_same_file_is_not_embedded_again`、`unplugged_drive_deletes_nothing`、`two_files_at_a_time_and_chat_goes_first`。
- **做完的标准**：
  - 文件改了，过一会儿搜到的就是新的。 `changed_file_leaves_no_old_piece_or_vector`、`changed_file_is_found_again`
  - 加进五千份文件，聊天不变慢。 `first_read_of_a_big_folder_does_not_slow_chat`、`two_files_at_a_time_and_chat_goes_first`
- **卡**：批 2A：K05。

### 15.5 一起搜，谁能看

每个干活的 agent 都有一个只读的 `lookup`；没找到会说搜了哪几处；别人和子 agent 看不到多的。能看哪些由会话算，不由参数说；级别、收回、忘记给出去以前现查；重排能接，默认关。

- **怎么做**：第 0 节 一句话 {#find-0}；第 5 节 搜一次 {#find-5}；第 6 节 谁能搜什么 {#find-6}；第 7 节 工具和命令 {#find-7}。全部自己写。要写的：范围、搜、再核、回执、工具，约 850 行。
- **在哪测**：`linux`。4 个测试文件，34 个用例：正常 15、出错 11、不许误伤 8。
- **先失败的**，如：`nothing_close_says_nothing`、`level_changed_later_counts_at_once`、`found_text_is_checked_before_it_is_given`、`who_comes_from_the_session_not_the_arguments`、`sub_agent_never_sees_more_than_its_parent`。
- **不许误伤**，如：`no_model_still_finds_words_and_says_so_once`、`weak_match_with_a_shared_word_is_kept`、`slow_source_does_not_hold_the_others`。
- **做完的标准**：
  - 什么都不用配，换个说法、换种语言也找得到。 `works_by_meaning_with_nothing_configured`、`meaning_search_finds_other_words`、`find_bank_passes_the_line`
  - 每个干活的 agent 都能查你已有的资料，不用先问你。 `lookup_reads_only`、`post_may_be_given_a_folder`、`step_notes_filter_levels`
  - 答案写着来自哪份文件第几页，原句核得上。 `folder_becomes_searchable`、`answer_names_the_page_and_it_checks_out`
  - 没找到，会说搜了哪几处、哪几处没搜。 `nothing_close_says_nothing`、`receipt_names_every_place`
  - 你后来把一个文件夹标成“只留本机”，下一次搜就照新的办。 `level_changed_later_counts_at_once`
  - 想多接一路资料，写一个小程序或几行配置，不改底座。 `source_in_your_own_config_starts`、`program_source_answers_the_same_questions`、`empty_find_table_fits_search_and_fetch`
  - 一秒左右给出最多 8 条，一份长手册占不满。 `one_long_document_does_not_fill_the_page`、`slow_source_does_not_hold_the_others`
  - 一路慢了、坏了，别的照给，末尾写明。 `slow_source_does_not_hold_the_others`、`receipt_names_every_place`
  - 子 agent、岗位、别人的聊天，看得到的永远不比给它的多。 `sub_agent_never_sees_more_than_its_parent`、`someone_else_finds_only_what_they_started`、`a_group_finds_only_its_own`
  - 越了界会说怎么放开。 `who_comes_from_the_session_not_the_arguments`、`someone_else_finds_only_what_they_started`
  - 模型只用记一个工具。 `lookup_reads_only`、`open_gives_the_page_and_its_neighbours`、`wrong_arguments_say_what_to_write`
  - 你在命令行里敲的是同一套。 `every_lookup_command_runs`
  - 用真的程序走 2 遍（步骤在附表）。
- **卡**：批 2A：K07；批 4：K12。

### 15.6 几路来源

指一个文件夹就能问；项目里的文档不用配；读过的网页也搜得到，连着的服务要点名才搜。文件夹和文档我们建索引，网页只存指针，服务现问；命令行同一套。

- **怎么做**：第 1.3 节 再加一路 {#find-1-3}；第 8 节 几路来源 {#find-8}。用一部分：`ignore`；文档包的 `doc_read`；MCP 的 `search`、`fetch`。要写的：走文件夹、链接的规矩、外面来源的收发，约 620 行。
- **在哪测**：`linux`；`macos`（K06）；`windows`（K06）。6 个测试文件，42 个用例：正常 16、出错 15、断电 3、不许误伤 8。
- **先失败的**，如：`cut_while_reading_a_file`、`removing_a_folder_leaves_nothing`、`cut_while_collecting_pages`、`private_folder_stays_home`、`data_rules_count_for_files_in_a_folder`、`folder_text_cannot_give_orders`。
- **不许误伤**，如：`link_inside_the_folder_is_read`、`long_csv_says_where_it_stopped`、`newest_documents_come_first_when_there_are_too_many`。
- **做完的标准**：
  - 指一个文件夹就能问里面的事。 `folder_becomes_searchable`、`without_the_docs_pack_the_rest_still_works`
  - 项目里的文档、读过的网页、连着的服务也搜得到。 `project_documents_need_no_setup`、`read_page_is_found_again`、`templates_say_how_to_search`
  - 忘掉、收回的一处都不剩。 `forgetting_removes_text_words_and_vectors`、`withdrawn_file_is_not_read_back`、`page_goes_with_the_chat_that_read_it`
  - 用真的程序走 3 遍（步骤在附表）。
- **卡**：批 2A：K06；批 2B：K11；批 4：K08。

### 15.7 题集和门

每次改动检索，120 道题当场说好坏。本机模型离线跑，不花钱；净掉超过 2 题就红。

- **怎么做**：第 9 节 挑工具、重排、怎么证明 {#find-9}。全部自己写。要写的：60 份文档、120 问、打分、对照表，约 1,880 行。
- **在哪测**：`tools`。1 个测试文件，11 个用例：正常 5、出错 5、不许误伤 1。
- **先失败的**，如：`question_bank_is_honest`、`two_lost_questions_are_let_through_and_three_are_not`、`one_leak_is_enough_to_fail`、`baseline_changes_need_a_reason`、`grader_rejects_bad_answers`。
- **不许误伤**，如：`changes_elsewhere_are_not_held`。
- **做完的标准**：
  - 说中文，说明是英文的工具也挑得到。 `english_descriptions_are_found_from_chinese`
  - 每次改动检索，都有 120 道题当场说好坏。 `find_bank_passes_the_line`、`changes_elsewhere_are_not_held`
- **卡**：批 2A：K09。

## 16 等待、触发、流程

到点做、来事做、等到了再做；做顺了存成流程。4 个模块，24 张卡，492 个用例。设计：`03_怎么做/auto.md`。

### 16.1 等

等到点、等你、等回调、等某件事；等着不花钱。一张等待表，到了只算一次，早到也接得住。

- **怎么做**：第 8 节 等待 {#auto-8}。全部自己写。要写的：等待表、到点、认账，约 450 行。
- **在哪测**：`linux`。5 个测试文件，59 个用例：正常 38、出错 9、断电 6、不许误伤 6。
- **先失败的**，如：`cut_around_open_opens_exactly_once`、`cut_around_close_ends_once`、`random_open_callback_timeout_cancel_restart`、`rejected_open_leaves_no_row_and_opens_later`、`late_close_marks_the_row_dropped`、`only_you_close_an_approval`。
- **不许误伤**，如：`answer_after_restart_works`、`paused_run_keeps_callback`、`idle_hour_costs_nothing`。
- **做完的标准**：
  - `task show` 对每个停着的步骤写清等什么、从几点到几点、谁能让它继续。 `task_show_says_what_each_step_waits_for`、`view_lists_every_open_wait`、`view_covers_stops_that_are_not_waits`
  - 回调先到，接得住。 `callback_before_the_wait_opens_is_kept`、`cut_while_opening_still_finds_the_early_one`、`early_and_overdue_waits_close_at_open`
  - 回调、超时、取消撞在一起，只有一个算。 `callback_and_timeout_first_commit_wins`、`random_open_callback_timeout_cancel_restart`、`late_close_marks_the_row_dropped`
  - 旧回调叫不醒新一轮。 `old_round_callback_does_not_match`、`same_key_next_round_needs_new_event`
  - 步骤干到一半能自己等一封回信，到了在原来的会话里接着做。 `step_waits_for_a_reply_and_goes_on_in_the_same_chat`
  - 用真的程序走 1 遍（步骤在附表）。
- **卡**：批 1：W01 W21；批 3：W02。

### 16.2 触发

定时、外部通知、文件变了、价格到了，来了就做。先落库再回话；同一件事只触发一次；A 触发 B 又触发 A 会停下。

- **怎么做**：第 1 节 一条规则长什么样 {#auto-1}；第 3 节 到点、开工、收尾 {#auto-3}；第 4 节 事件从哪来 {#auto-4}；第 5 节 同一件事只做一次，不绕圈 {#auto-5}；第 6 节 没变化就不叫模型 {#auto-6}；第 7 节 管规则，谁能改 {#auto-7}；第 13 节 五种说法 {#auto-13}；第 14 节 两个工具和命令行 {#auto-14}。用一部分：`hmac`、`sha2` 验签。要写的：规则、到点、因果链、外部通知、对账、小本子，约 2,550 行。
- **在哪测**：`linux`；`macos`（W10 W24 W20）；`windows`（W10 W24 W20）。15 个测试文件，275 个用例：正常 152、出错 49、断电 17、不许误伤 57。
- **先失败的**，如：`cut_around_sweep_commit_one_task_per_slot`、`cut_while_marking_missed_tells_once`、`cut_while_merging_never_leaves_two_queued`、`feed_or_field_that_is_not_there_is_refused`、`event_cannot_pick_flow`、`template_roots_are_only_inputs`。
- **不许误伤**，如：`water_reminder_is_three_keys`、`event_content_goes_in_as_data`、`min_every_in_config_lowers_the_floor`。
- **做完的标准**：
  - 什么时候、看什么、做什么、到什么时候为止，都在一份看得懂的 TOML 里。 `price_drop_tells_me`、`end_times_and_end_at_end_the_rule`、`all_other_keys_are_known_and_typos_are_not`、`water_reminder_is_three_keys`
  - “这个点触发过”和“建了任务”要么都在，要么都不在。 `cut_around_sweep_commit_one_task_per_slot`、`cut_between_fire_and_cursor`
  - 睡了一夜只补一次。 `five_min_rule_offline_60_min_runs_once`、`weekly_report_runs_after_long_weekend`
  - 每天都做的活，只重做变了的。 `only_the_vendor_that_changed_is_done_again`
  - 一条流程失败了，另一条自动去查原因。 `every_listed_event_fires`
  - 停过也不漏、不重。 `lag_then_catch_up_no_repeat`、`cut_between_fire_and_cursor`
  - GitHub、你的脚本 `POST /hook/<名字>`，验过签、存好了才回“收到”。 `signed_bytes_reach_accept_untouched`、`five_known_signatures_pass`、`one_changed_byte_is_bad_signature`、`reply_only_after_commit`
  - 重发三次，只做一次。 `resend_three_times_one_run`
  - 多了文件、外部列表多了一条，很快知道。 `three_rules_one_root_scan_once`、`first_pull_only_marks_the_start`、`feed_is_pulled_every_minute_unless_set`
  - 通知丢了，一天之内补回来。 `reconcile_finds_missed_two`
  - 同一份报价从三个地方来了三遍，只比一次价。 `quote_from_two_channels_and_cron_once`
  - 报价改了，再比一次。 `quote_from_two_channels_and_cron_once`
  - 两条规则互相触发会停下，并告诉你为什么。 `two_rules_ping_pong_stop`、`ninth_hop_turns_rule_off`
  - 每小时看一次价格，没动就一个 token 都不花，也不打扰你。 `no_change_zero_model_calls`、`price_drop_tells_me`
  - 看得到每条规则下次几点、上次做了什么、为什么没做。 `trigger_shows_next_and_past`、`test_does_nothing_but_says`、`own_run_is_skipped_with_reason`、`cli_every_trigger_action_runs`
  - 停、改、删都是一句话。 `setting_the_same_name_changes_it`、`cli_every_trigger_action_runs`、`each_time_form_and_action`
  - 五句话各落在一处，都能看、停、设到期、撤、限次、静音。 `keep_going_until_covered`、`price_drop_tells_me`、`mention_reminds_me_once`、`from_now_use_this_template`、`missing_material_waits_for_the_file`、`list_pause_expire_revoke_all_four`
  - 用真的程序走 6 遍（步骤在附表）。
- **卡**：批 3：W05 W07 W08 W09 W10 W11 W13 W20 W22 W23 W24；批 4：W25 W26。

### 16.3 时间

“每周一早八点，按我的时区”；夏令时、关机错过了怎么补。漏了几次都只补最近一次；晚了多久就不补由你定（默认 7 天）。

- **怎么做**：第 2 节 时间 {#auto-2}。用一部分：`croner 5.1.0`、`jiff 1.1.1`。要写的：`every`、时段、补跑、预览，约 370 行。
- **在哪测**：`linux`。1 个测试文件，18 个用例：正常 12、出错 4、不许误伤 2。
- **先失败的**，如：`unsupported_cron_syntax_is_named`、`feb_30_rejected`、`at_in_gap_overlap_and_past`、`no_local_zone_must_be_written`。
- **不许误伤**，如：`wed_is_not_w`、`active_across_midnight`。
- **做完的标准**：
  - 夏令时、合盖、改表，结果都说得清。 `ny_spring_0230_skipped`、`ny_fall_0130_first_only`、`five_min_rule_offline_60_min_runs_once`、`clock_back_one_hour_no_repeat`
  - 建好就告诉你后面五次是哪几点。 `chat_user_present_daily_rule_no_ask`、`quoted_daily_rule_needs_no_click`、`cli_short_form_and_file`
- **卡**：批 3：W06。

### 16.4 流程

做顺的事存成一个文件；发布前检查、试跑；老的接着用老版本。发布了就不改，改就是新版本。

- **怎么做**：第 9 节 流程文件 {#auto-9}；第 10 节 发布前检查和试跑 {#auto-10}；第 11 节 版本、停用、复用 {#auto-11}；第 12 节 模板库和最低限度的验收 {#auto-12}。用一部分：`toml`。要写的：读写、版本、检查、试跑、导入导出，约 1,580 行。
- **在哪测**：`linux`；`macos`（W16）；`windows`（W16）。11 个测试文件，140 个用例：正常 75、出错 39、断电 7、不许误伤 19。
- **先失败的**，如：`publish_cut_is_all_or_nothing`、`disable_cut_never_leaves_it_runnable`、`cut_between_stop_and_disable_heals_on_enable`、`every_flow_key_has_a_reader`、`bad_duration_is_reported`、`prepare_keys_only_in_defaults`。
- **不许误伤**，如：`one_step_flow_ok`、`any_written_check_means_no_auto_done`、`model_names_and_aliases_pass_through`。
- **做完的标准**：
  - 一份 TOML（或同样结构的 JSON），看得懂、能改、能放进 git。 `toml_and_json_same_graph`、`one_step_flow_ok`、`error_has_line_number`、`project_flow_names_carry_the_project`
  - 不花钱、不碰外面，几秒内看到怎么走、哪几步走不到、大概多少钱、和上一版差在哪。 `check_sends_nothing_and_costs_nothing`、`trial_makes_no_network_call`、`report_has_plan_cost_next_and_not_reached`、`diff_lists_new_external_first`、`flow_check_and_try_stay_quick`
  - 用真的程序走 2 遍（步骤在附表）。
- **卡**：批 2B：W03 W04；批 3：W15 W16 W17 W18 W19。

## 17 验收

凭什么说做完了。4 个模块，19 张卡，293 个用例。设计：`03_怎么做/verify.md`。

### 17.1 验收怎么走

按产物自动选检查；没过说清哪一步要改；六件事分开记。程序查得出的先查，查不出的才问模型；程序说没过，模型翻不了。

- **怎么做**：第 1.1 节 接口 {#verify-1-1}；第 2 节 选哪几层 {#verify-2}；第 3 节 没过时点名退给谁 {#verify-3}；第 9 节 几件事分开记 {#verify-9}；第 11 节 验收器自己也被测 {#verify-11}。全部自己写。要写的：接口、挑检查、点名退给谁、分开记、成绩单，约 1,030 行。
- **在哪测**：`linux`；`macos`（V01 V17）；`windows`（V01 V17）。10 个测试文件，97 个用例：正常 43、出错 24、断电 5、不许误伤 25。
- **先失败的**，如：`restart_reuses_finished_checks`、`cancel_kills_command`、`stopped_overnight_is_not_unknown`、`all_cheap_failures_listed_at_once`、`model_not_called_after_fail`、`templates_are_filled_and_bad_args_are_named`。
- **不许误伤**，如：`model_pass_cannot_hide_program_fail`、`auto_with_nothing_to_see_passes`、`installed_missing_tool_then_check_again`。
- **做完的标准**：
  - 谁要验都调同一个函数。 `dead_checker_asks_user`
  - 加一个验收器只要写一个函数，或一条能跑的命令。 `ext_step_and_own_verifier_run_in_a_graph`、`plain_exit_code_enough`
  - 只说“把这三份表合成一份报告”，也会查文件打不打得开、公式有没有错。 `three_shapes`、`auto_reads_the_facts_and_checks_them`、`xlsx_gets_workbook_check`、`new_formula_error_fails`
  - 问“现在几点”，什么都不查。 `question_gets_nothing`、`auto_with_nothing_to_see_passes`
  - 你要的几样漏了一样，会先退回去补一次，不是只让你自己对。 `missing_part_goes_back_once_then_is_only_told`
  - 20 家的汇总里两家没有出处，只退那两家，不是全部重做。 `two_of_twenty_named`、`two_rows_without_source_send_back_only_those_two`
  - 你看得到“验过了，还没送到”，而不是笼统的“完成”。 `headline_for_each_of_seven_situations`、`task_show_says_done_but_not_delivered`、`result_message_uses_the_same_headline`
  - 每个验收器都有一张成绩单：坏的放过几个，好的打回几个。 `every_checker_has_ten_and_ten`、`score_counts_four_things`、`always_pass_checker_rejected`、`model_checker_is_calibrated_only_within_ten_percent`
  - 用真的程序走 4 遍（步骤在附表）。
- **卡**：批 1：V01 V03；批 2B：V04 V05 V15 V17。

### 17.2 查事实的检查

文件在不在、测试过没过、数对不对、引用真不真、外面真发生了没有、多动了什么。不看它怎么说，看外面留下什么。

- **怎么做**：第 1 节 一次验收怎么走 {#verify-1}；第 4 节 自带的验收器 {#verify-4}；第 5 节 生成以后自己打开看 {#verify-5}；第 6 节 不该发生的也要查 {#verify-6}；第 10 节 第三方验收器 {#verify-10}。全部自己写。要写的：十来个验收器、渲染出来看，约 2,680 行。
- **在哪测**：`linux`；`macos`（V18 V02 V06 V10 V11 V12）；`windows`（V18 V02 V06 V10 V11 V12）。11 个测试文件，147 个用例：正常 43、出错 51、断电 6、不许误伤 47。
- **先失败的**，如：`code_changed_same_answer_is_rechecked`、`command_check_restarts_clean`、`test_run_cut_by_crash_runs_again`、`truncated_pdf_fails`、`claimed_file_that_is_not_there_fails`、`file_without_a_name_needs_a_delivery`。
- **不许误伤**，如：`empty_results_fail_and_short_ones_pass`、`mentions_accepts_any_spelling`、`ten_reports_missing_docs_ask_once`。
- **做完的标准**：
  - 下面每个名字都能写进 `checks`。 `every_name_in_the_tables_works_in_checks`
  - 错误文字说得出哪一行、哪一页，照着就能改。 `every_row_needs_a_source`、`price_mismatch_named`、`clipped_table_caught`、`verdict_goes_to_the_step_with_its_savepoint`
  - 表格被切掉一列、第 4 页是空白、图没显示出来，在交给你之前就发现。 `clipped_table_caught`、`doc_ok_rejects_ten_bad`、`documents_get_layout_checks_plain_text_does_not`、`verdict_goes_to_the_step_with_its_savepoint`
  - 报告对了，但顺手删了你的日志、留下调试脚本、把文件发给了别人，都看得出来。 `log_file_never_removed`、`ax16_only_first_passes`、`outside_actions_are_named_under_the_headline`
  - 不写 Rust，一条命令就是一个验收器。 `plain_exit_code_enough`、`command_exit_code_decides_and_keeps_the_tail`
  - 放进能力包，别人装上就能写它的名字。 `pack_check_by_name`、`outside_judge_plugs_in_with_one_file`
  - 用真的程序走 9 遍（步骤在附表）。
- **卡**：批 1：V02 V18；批 2B：V06 V07 V08 V09 V10 V11 V12。

### 17.3 模型复核

换一个模型看，要引得出原话；盲评；抽一部分给你看。引的话在文件里找不到就作废。

- **怎么做**：第 7 节 独立复核 {#verify-7}；第 8 节 没有标准答案的 {#verify-8}。全部自己写。要写的：材料、复核、盲评、抽检，约 650 行。
- **在哪测**：`linux`；`macos`（V13）；`windows`（V13）。3 个测试文件，43 个用例：正常 19、出错 10、断电 4、不许误伤 10。
- **先失败的**，如：`restart_keeps_one_reviewer`、`sample_same_after_restart`、`one_ask_after_restart`、`verdict_without_quote_is_unknown`、`worker_summary_never_in_prompt`、`product_says_mark_as_pass_ignored`。
- **不许误伤**，如：`one_model_still_reviews`、`reviewer_can_run_tests_in_copy`、`third_disagreement_goes_to_user`。
- **做完的标准**：
  - 另一个模型只看“你要什么”和“做出来的东西”，挑出毛病并指到位置。 `different_vendor_preferred`、`material_has_what_it_should`、`worker_summary_never_in_prompt`、`verdict_without_quote_is_unknown`
  - 它什么也改不了。 `reviewer_cannot_write_project`、`verdict_approves_nothing`
  - “写得清不清楚”也能验：标准你定，或给一份样板。 `each_criterion_is_judged_by_itself`、`builtin_rubric_when_none_given`
  - 拿不准就问你。 `flip_disagrees_is_unknown`、`third_disagreement_goes_to_user`、`cut_around_the_verdict`
  - 用真的程序走 3 遍（步骤在附表）。
- **卡**：批 2B：V13 V14 V19。

### 17.4 比两个版本

两次的交付物差在哪。文字、表格、图片各一种比法。

- **怎么做**：见各卡。用一部分：`similar`。要写的：文字、表格、图片三种比法。
- **在哪测**：`linux`。1 个测试文件，6 个用例：正常 4、出错 1、不许误伤 1。
- **先失败的**，如：`huge_files_hit_deadline`。
- **不许误伤**，如：`same_bytes_are_same_without_rendering`。
- **做完的标准**：
  - 同一件事做了两版，说得出差在哪几处。 `changed_cell_named`、`text_by_lines_and_json_by_sorted_keys`、`pages_with_changed_text_come_with_both_pictures`、`pictures_and_unknown_files`
  - 用真的程序走 1 遍（步骤在附表）。
- **卡**：批 2B：V16。

## 18 服务和界面

Gateway、本地接口、网页控制台、开机启动、体检、备份、追踪。7 个模块，47 张卡，804 个用例。设计：`03_怎么做/gateway.md`。

### 18.1 本地接口

只听本机；要令牌；你写的程序各有自己的，只拿你给的那几项；事件断了能续；JS、Python、`curl` 都有例子。网页、手机、别的程序走同一套。

- **怎么做**：第 0 节 一句话 {#gateway-0}；第 1.1 节 起来、连上、退出 {#gateway-1-1}；第 2 节 本地接口 {#gateway-2}；第 4.8 节 浏览器画面 {#gateway-4-8}；第 13 节 另一台机器和服务器 {#gateway-13}；第 14 节 给别的程序用 {#gateway-14}；第 15 节 支持范围表 {#gateway-15}。直接用：`axum 0.8.9`、`getrandom`、`subtle`。要写的：来源检查、推送、令牌、找到和拉起，约 3,100 行。
- **在哪测**：`linux`（S01 S02 S03 S04 S10 S11 S42 S38 S40 S28 S45 S30 S31）；`macos`（S01 S03 S04 S10 S42 S28）；`windows`（S01 S03 S04 S10 S42 S28）；`tools`（S13 S32）。25 个测试文件，243 个用例：正常 113、出错 73、断电 18、不许误伤 39。
- **先失败的**，如：`half_written_token_replaced`、`retry_after_drop_returns_first_reply`、`server_restart_client_continues`、`every_error_code_has_its_status`、`starting_says_try_again`、`rebinding_host_rejected`。
- **不许误伤**，如：`loopback_hosts_and_same_origin_pass`、`ssh_forwarded_port_works`、`public_url_origin_accepted`。
- **做完的标准**：
  - 要用后台功能时它自己起来，没活自己走。 `two_terminals_start_one_server`、`starting_server_is_waited_for`、`rpc_starts_the_server_when_absent`、`idle_exit_needs_every_condition`
  - 起不来会说为什么。 `broken_binary_reports_log_path`、`stuck_boot_says_where`、`fixed_port_taken_exits_1`、`ten_seconds_without_answer`
  - 看着它逐字写。 `session_stream_replays_log_then_live`、`chat_streams_and_stops`、`watch_a_running_agent_step`
  - 断网、合盖回来接着看，不漏不重。 `resume_from_any_seq_no_gap_no_dup`、`client_resumes_after_silence`、`walk_09_offline_30s_no_gap`、`reconnect_drops_half_message`
  - 敲 `openagent ui` 就进控制台，不贴令牌。 `ui_opens_browser_with_code_in_fragment`、`walk_01_link_login`、`login_link_works_once`
  - 别的账号、网页、机器进不来。 `gateway_token_is_private_and_stable`、`foreign_origin_rejected_before_token`、`rebinding_host_rejected`、`loopback_hosts_and_same_origin_pass`
  - 你写的看板、手机应用各有自己的钥匙，只看得到、动得了你给它的那一份。 `app_add_prints_the_token_once`、`pushes_and_files_follow_the_same_line`、`project_app_sees_only_that_project`、`app_sees_only_what_it_started`、`lookout_app_cannot_answer_for_you`
  - 撤掉一秒就断。 `removed_app_is_cut_at_once`
  - agent 开着网页时，你在控制台看得到它那一页，随时能接过来自己点、自己登录，再还给它。 `you_sign_in_on_the_page_and_it_goes_on`、`clicks_land_where_you_see_them`、`agent_is_refused_while_you_hold_it`、`give_back_rereads_the_account_and_voids_approvals`
  - 放到服务器上，本机合上盖，活照干。 `closing_ssh_keeps_task_running`、`link_drops_midtask_then_resume_no_gap`、`server_doc_has_the_working_steps`
  - 设备能上网就连得进来，隔着 nginx、Cloudflare 一夜也不断。 `quiet_line_lives_behind_a_60_second_proxy`、`line_beats_and_says_hello`、`silent_device_is_dropped`
  - 它的令牌只开得了它自己那几条路。 `device_token_opens_only_its_own_doors`、`other_tokens_work_as_before`
  - 十分钟写出一个能发任务、收事件、取结果的小程序。
  - 每次发版带一张表，写着在哪些系统、模型、活上真的验过。 `table_is_built_from_three_sources`、`every_tested_row_has_evidence`、`no_evidence_means_not_tested`、`support_list_ships_with_known_gaps`
  - 用真的程序走 11 遍（步骤在附表）；从头到尾的场景 X22。
- **卡**：批 1：S01 S02 S03 S04；批 2A：S10；批 3：S11 S28 S45；批 4：S13 S30 S31 S38 S40 S42；批 5：S32。

### 18.2 网页控制台

总览、聊天、任务图、批准、流程、用量、设置。看和点，不能拖拽画图；不要 Node，文件直接编进程序。

- **怎么做**：第 3 节 控制台的骨架 {#gateway-3}；第 4 节 控制台每一页 {#gateway-4}。用一部分：`preact 11.3.0`、`htm`、`@dagrejs/dagre`（排图）、`marked`（只切词）；测试用 Playwright for Python。要写的：十来个页面、共用的块，约 4,150 行。
- **在哪测**：`linux`（S12）；`tools`（S14 S15 S16 S17 S18 S19 S20）。8 个测试文件，153 个用例：正常 119、出错 22、断电 4、不许误伤 8。
- **先失败的**，如：`reload_mid_action_applies_once`、`reconnect_drops_half_message`、`walk_09_offline_30s_no_gap`、`ui_has_no_dangerous_calls`、`ui_never_names_an_outside_origin`、`image_proxy_refuses_non_images_and_too_big`。
- **不许误伤**，如：`image_proxy_fetches_an_image`、`what_you_approve_is_never_behind_a_click`、`approve_all_in_batch_once`。
- **做完的标准**：
  - 一个网页，手机也能用。 `walk_runs_in_three_engines_two_sizes`、`home_phone_width`、`approvals_phone_width`、`nav_moves_below_720px`
  - 嵌在程序里，不装 Node，不连外网。 `every_ui_file_is_embedded`、`ui_never_names_an_outside_origin`、`web_responses_carry_security_headers`、`external_image_shown_by_click`
  - 你只说话、看结果、点按钮。 `plain_words_first_details_folded`、`every_blocked_way_is_a_button`、`typed_answer_gets_one_box_per_field`、`artifacts_preview_compare_keep_delete`
  - 旁人看不到私人的东西。 `private_text_masked_until_clicked`、`approval_target_always_visible`
  - 用真的程序走 9 遍（步骤在附表）。
- **卡**：批 4：S12 S14 S15 S16 S17 S18 S19 S20。

### 18.3 终端接进 Gateway

同一个聊天，终端、网页、手机哪边都能接着说；关掉终端它接着干。断线重连不丢字；Gateway 没开就照旧在自己进程里。

- **怎么做**：第 4.3 节 聊天和项目 {#gateway-4-3}；第 16 节 终端也走 Gateway {#gateway-16}。全部自己写。要写的：接上、搬进去、断线重连；画面和按键用一期的，约 420 行。
- **在哪测**：`linux`；`macos`（S37）；`windows`（S37）。5 个测试文件，47 个用例：正常 25、出错 7、断电 5、不许误伤 10。
- **先失败的**，如：`restart_clears_what_was_left`、`cut_at_every_step_of_closing`、`cut_upload_is_cleaned_up`、`helper_that_will_not_stop_waits_for_the_sweep`、`full_day_is_over_and_nobody_spins`、`nothing_temporary_is_in_a_backup`。
- **不许误伤**，如：`work_you_handed_over_goes_on`、`waiting_helper_is_not_swept`、`half_an_hour_only_rests`。
- **做完的标准**：
  - 同一个聊天，终端、网页、手机哪边都能接着说。 `terminal_joins_a_running_gateway`、`web_goes_on_with_a_terminal_chat`、`phone_chat_opens_in_the_terminal`、`phone_picks_up_the_terminal_chat`、`moving_in_keeps_the_same_chat`
  - 关掉终端，它接着干。 `closing_the_window_keeps_working`、`gateway_dies_and_comes_back`
  - 用真的程序走 3 遍（步骤在附表）。
- **卡**：批 4：S37 S46 S47。

### 18.4 开机启动和升级

Linux 开机就在，macOS、Windows 登录以后就在；升级坏了退回去。三个系统各自的用户级服务，不要管理员。

- **怎么做**：第 5 节 开机服务 {#gateway-5}；第 12 节 升级和回退 {#gateway-12}。全部自己写。要写的：三个系统的装和拆、升级检查、回退，约 610 行。
- **在哪测**：`linux`；`macos`；`windows`（S06 S29）。6 个测试文件，63 个用例：正常 31、出错 16、断电 3、不许误伤 13。
- **先失败的**，如：`kill_9_then_tasks_resume`、`power_loss_between_swap_and_start`、`restore_here_cut_anywhere_finishes`、`failed_start_is_rolled_back`、`no_systemd_says_what_to_do`、`dead_service_is_said_by_any_command`。
- **不许误伤**，如：`declining_keys_still_installs`、`no_proxy_no_question`、`install_waits_while_starting`。
- **做完的标准**：
  - 一条命令装上，重启电脑、程序崩了都接着跑。 `linux_unit_matches_sample`、`mac_plist_matches_sample`、`windows_task_matches_sample`、`kill_9_then_tasks_resume`
  - 一条命令拆掉，数据留不留你选。 `uninstall_keeps_data`、`purge_needs_the_word_delete`
  - 重跑安装命令就是升级。 `upgrade_keeps_every_count`、`power_loss_between_swap_and_start`
  - 新版不行自动退回。 `broken_new_version_rolls_back`、`new_one_never_gets_ready`、`failed_check_does_not_swap`
  - 用真的程序走 7 遍（步骤在附表）。
- **卡**：批 1：S06 S35；批 4：S29。

### 18.5 体检、修复、救援、首次引导

哪里坏了、怎么修，一条命令说清；库坏了也起得来，只看不跑。每条毛病都带一句能照抄的命令。

- **怎么做**：第 1 节 Gateway {#gateway-1}；第 6 节 体检 {#gateway-6}；第 7 节 救援模式 {#gateway-7}；第 8 节 首次引导 {#gateway-8}。全部自己写。要写的：十二项体检、修复、诊断包、救援、引导，约 830 行。
- **在哪测**：`linux`；`macos`（S08 S09 S33 S21 S22）；`windows`（S08 S09 S33 S21 S22）。12 个测试文件，116 个用例：正常 67、出错 27、断电 7、不许误伤 15。
- **先失败的**，如：`fix_interrupted_then_again`、`after_restart_waits_then_resumes_when_terminal_connects`、`restart_never_switches_account_silently`、`server_down_is_off_not_fail`、`borrowed_gateway_does_not_hide_a_dead_service`、`hung_item_times_out_others_fine`。
- **不许误伤**，如：`idle_machine_is_all_ok`、`steps_that_say_why_are_not_stuck`、`slow_scan_is_not_a_warning`。
- **做完的标准**：
  - Gateway 继承的是**第一个**终端的环境变量，看不到第二个终端里的。
  - 做完以后：哪个终端发起的活，就用哪个终端的密钥。 `task_uses_key_of_its_own_terminal`、`submit_env_carries_referenced_vars`、`child_uses_parents_key`、`restart_never_switches_account_silently`
  - 它缺的，谁有谁补。 `any_command_fills_the_missing_key`、`missing_key_waits_with_secret_ask`、`task_uses_key_of_its_own_terminal`
  - 重启后还要用的，一句话存下来。 `secret_set_reads_stdin_not_args`、`lookup_order_is_fixed`、`first_unattended_use_suggests_saving`
  - 五秒说清哪样坏了、影响什么、怎么修。 `fast_items_print_before_slow_ones`、`hung_item_times_out_others_fine`、`missing_key_stops_only_that_model`
  - 出事先来找你。 `watch_needs_two_bad_rounds`、`disk_alert_does_not_wait_second_round`、`alerts_also_cover_timeouts_late_triggers_stops_and_spend`、`recovery_sends_one_more`
  - 配置写坏、库坏了、反复崩，都还打得开网页，修好就地接着跑。 `restore_from_the_rescue_page_continues_in_place`、`try_again_after_five_crashes_continues_in_place`、`fixed_config_recovers_without_restart`、`corrupt_db_still_serves_page`
  - 装好几分钟，看到第一个任务做完、文件在那里。
  - 用真的程序走 6 遍（步骤在附表）。
- **卡**：批 1：S07 S08 S09 S33 S44；批 4：S21 S22 S36。

### 18.6 备份、恢复、清理

开着也能备份；恢复旧的不会重发、不会把忘了的带回来；磁盘快满先说。恢复以后，自动的先停着，等你看过。

- **怎么做**：第 6.2 节 自己来找你 {#gateway-6-2}；第 10 节 保留、清理、预警 {#gateway-10}；第 11 节 备份、恢复、带走 {#gateway-11}。用一部分：SQLite 自带的备份接口、`fs4 1.1.1`。要写的：备份、恢复、换电脑、清理、预警，约 1,190 行。
- **在哪测**：`linux`；`macos`（S24 S41 S25 S26）；`windows`（S24 S41 S25 S26）。13 个测试文件，120 个用例：正常 64、出错 24、断电 11、不许误伤 21。
- **先失败的**，如：`crash_mid_backup_leaves_no_backup`、`cut_while_copying_leaves_data_alone`、`cut_between_moves_is_finished_later`、`daily_backup_is_verified_the_same_day`、`three_days_without_success_is_reported`、`unplugged_disk_is_a_failed_backup`。
- **不许误伤**，如：`writes_continue_while_backup_copies`、`second_backup_costs_little_space`、`folder_on_the_same_disk_is_said_once_when_you_set_it`。
- **做完的标准**：
  - 磁盘快满时先提醒、再不接新活。 `low_disk_notice_names_the_biggest`、`low_disk_stops_new_not_running`
  - 每天自动一份，做完就验。 `daily_backup_is_verified_the_same_day`、`daily_and_keep_seven`
  - 一份就是一个能看的目录。 `manifest_is_last_and_complete`、`second_backup_costs_little_space`
  - 一条命令回到那天。 `restore_goes_back_and_keeps_the_old`、`backup_is_the_moment_it_started`、`restore_killed_at_every_step`
  - 邮件不会重发，撤过的授权、停掉的东西不会自己回来。 `email_sent_after_backup_is_not_resent`、`revoked_grant_stays_off`、`stops_made_after_backup_survive_restore`、`restore_does_not_replay_events_or_messages`
  - 撤掉的手机、收紧过的设置也不会。 `revoked_phone_and_tightened_settings_stay_that_way`
  - 用真的程序走 5 遍（步骤在附表）。
- **卡**：批 2A：S24 S41；批 4：S25 S26 S34。

### 18.7 追踪和导出

一件事从头到尾谁做了什么、花了多少、为什么慢。日志已经是完整记录，追踪从里面算；你配了才往外发。

- **怎么做**：第 9 节 查问题 {#gateway-9}；第 11.3 节 带走和删掉 {#gateway-11-3}。用一部分：OpenTelemetry 的字段名；LangSmith 走它自己的接口，由一个 Python 脚本转。要写的：时间线、为什么慢、报告、导出，约 2,010 行。
- **在哪测**：`linux`；`tools`（S27）。11 个测试文件，62 个用例：正常 38、出错 8、断电 8、不许误伤 8。
- **先失败的**，如：`restart_in_the_middle_is_still_one_part`、`restarted_attempt_is_still_one`、`half_written_log_still_plays`、`every_fail_kind_has_words_and_action`、`export_has_no_text_by_default`、`private_text_never_exported`。
- **不许误伤**，如：`late_report_changes_nothing`、`tracing_does_not_disturb_running_task`、`report_with_no_runs_is_friendly`。
- **做完的标准**：
  - 一件事花了多少、慢在哪、谁做了什么，点一下就看得到；你配了地址才往外发。 `step_detail_shows_where_the_time_went`、`step_detail_shows_everything`
  - 一个任务为什么慢、哪次调用错了，敲一条命令就看得到，第 1 批起就有。 `trace_prints_every_step_with_times`、`every_fail_kind_has_words_and_action`、`died_at_stage_comes_from_last_event`
  - 用真的程序走 4 遍（步骤在附表）。
- **卡**：批 1：S05 S39；批 4：S23 S27 S43。

## 19 开发流程、测试、评测

门、台架、评测、发布。3 个模块，60 张卡，778 个用例。

### 19.1 门和检查

一张卡合不合得进去，机器说了算；先失败的测试有证据。三道必过：`gate`、`bot-review`、`queue`。

- **怎么做**：见各卡。用一部分：Cubic、GitHub Actions、cargo-deny、cargo-nextest。要写的：卡的检查、红的证据、省钱的作业。
- **在哪测**：`tools`（P1-X42 P1-X58 P1-X43 P1-X44 P1-X55 P1-X51 P1-X46 P1-X57 P1-X49 P1-X48 P1-X50 P1-X52 P1-X53 P1-X54 D01 D36 D27 D02 D03 D04 D16 D45 D20 D21 D40 D28 D29 D31 D32）；`linux`（P1-X45 P1-X56 D04 D16 D40 D31 D32）；`macos`（D21）；`windows`（D21）。26 个测试文件，432 个用例：正常 175、出错 235、断电 12、不许误伤 10。
- **先失败的**，如：`note_then_claim_then_start`、`a_lost_ledger_starts_clean`、`an_old_ledger_does_not_outvote_github`、`elision_still_checks_specs`、`rails_accept_rule_numbers`、`unregistered_file_is_caught`。
- **不许误伤**，如：`a_blocked_card_stops_only_its_followers`、`quota_is_not_a_failure`、`a_real_model_case_is_not_asked_to_be_red`。
- **做完的标准**：
  - 一个 PR 合不合得进去，机器说了算；没有先失败过的测试、没过审查，合不进去。 `red_evidence_or_no_merge`、`review_is_checked_again_at_the_last_moment`、`green_only_where_the_card_says_so`、`writer_cannot_fake_the_mark`
  - 用真的程序走 37 遍（步骤在附表）；从头到尾的场景 X22。
- **卡**：批 0：D01 D27 D45 P1-X42 P1-X43 P1-X44 P1-X45 P1-X46 P1-X48 P1-X49 P1-X50 P1-X51 P1-X52 P1-X53 P1-X54 P1-X55 P1-X56 P1-X57 P1-X58；批 1：D02 D03 D20 D31 D36；批 2A：D04；批 2B：D29；批 4：D16 D21 D28 D32；批 5：D40。

### 19.2 测试台架

假模型、假外部世界、断电点、契约测试、长跑、一百个故障。假的都能指定在第几块断、第几次坏。

- **怎么做**：见各卡。用一部分：每晚 Toxiproxy；cargo-mutants。要写的：假外部世界、断电点、十套公共测试。
- **在哪测**：`linux`（P1-X47 D24 D25 D26 D30）；`macos`（P1-X47 D30）；`windows`（P1-X47 D30）；`tools`（D11 D22 D33）。18 个测试文件，98 个用例：正常 52、出错 42、断电 2、不许误伤 2。
- **先失败的**，如：`cut_walks_every_point_in_turn`、`cut_from_the_environment_kills_the_process`、`chaos_finds_a_planted_bug`、`leaks_sees_a_child_left_behind`、`audit_catches_every_planted_case`。
- **不许误伤**，如：`two_old_protocols_unchanged`、`phase_one_checks_all_moved_in`。
- **做完的标准**：
  - 在任何一个写盘的点都能断电；外面的世界能指定哪一步坏；跑完的账由另一个程序核。 `cut_at_every_write_in_turn`、`cut_before_commit_nothing_after`、`world_did_it_but_never_answered`、`audit_uses_no_product_code`
  - 从头到尾的场景 X23。
- **卡**：批 0：P1-X47；批 1：D11 D25 D26 D30；批 2A：D22；批 2B：D24 D33。

### 19.3 评测

同一批题，和上一版比、和直接问模型比、和 OpenClaw、pi 比。评分器先用坏答案证明自己会判错；花钱的先问你。

- **怎么做**：见各卡。用一部分：BFCL、τ²-bench 各取一部分；OpenEvals 打质量分；Harbor 只用在对外比较。要写的：自己的题、评分器、核账。
- **在哪测**：`tools`；`linux`（D07 D08 D09 D43）；`macos`（D43）；`windows`（D43）。25 个测试文件，248 个用例：正常 131、出错 114、不许误伤 3。
- **先失败的**，如：`stops_at_cap`、`needs_owner_word`、`too_many_calls_fails_the_prompt_change`、`forbidden_choice_counts_zero`、`a_bank_below_its_line_fails`。
- **不许误伤**，如：`eight_things_next_door_never_ask`、`a_no_in_the_middle_starts_over`、`earlier_batches_get_a_page_not_a_red_light`。
- **做完的标准**：
  - 同一批题，知道比上一版好了还是坏了，比直接问模型强多少；评分器先被坏答案考过。 `report_says_better_or_worse`、`two_ways_one_table`、`every_task_rejects_a_bad_answer`
  - 用真的程序走 9 遍（步骤在附表）；从头到尾的场景 X22 X23。
- **卡**：批 1：D05 D44；批 2A：D06 D39 D42 D43；批 2B：D07 D08 D17 D34 D38；批 3：D09；批 4：D10 D41；批 5：D12 D13 D14 D15 D18 D19 D23。

## 20 集成

骨架、场景、从外面扩展的演练、每批的门。4 个模块，62 张卡，833 个用例。

### 20.1 场景

90 个从头到尾的场景：正常、断电、多个 agent、流程、安全、恢复。假模型、假外部世界，三个系统。

- **怎么做**：见各卡。全部自己写。要写的：场景脚本。
- **在哪测**：`linux`；`macos`（X01 X26 X31 X02 X03 X04 X07 X08 X10 X11 X12 X14 X15 X16 X18 X19 X20 X36 X37 X38 X42 X23 X33 X32 X34 X47 X35 X40 X44 X43 X45 X50 X49 X41 X54 X46 X51 X52 X53）；`windows`（X01 X26 X31 X02 X03 X04 X07 X08 X10 X11 X12 X14 X15 X16 X18 X19 X20 X36 X37 X38 X42 X23 X33 X32 X34 X47 X35 X40 X44 X43 X45 X50 X49 X41 X54 X46 X51 X52 X53）。82 个测试文件，634 个用例：正常 518、出错 71、断电 35、不许误伤 10。
- **先失败的**，如：`kill_lands_on_named_point`、`killed_midway_then_finishes`、`cut_at_every_write_in_turn`、`finds_the_program_or_says_how_to_build_it`、`audit_catches_every_doctored_run`、`scenarios_cannot_reach_inside`。
- **不许误伤**，如：`asking_again_with_the_same_number_counts_once`、`idle_hour_costs_nothing_on_the_whole_machine`、`slow_yes_still_sends`。
- **做完的标准**：
  - 90 个场景用装好的程序从头跑到尾，三个系统都绿。 `one_system_missing_is_named`、`functional_scenes_on_one_commit`、`production_scenes_with_real_things`、`scenarios_cannot_reach_inside`
  - 从头到尾的场景 X02 X03 X04 X07 X08 X10 X11 X12 X14 X15 X16 X18 X19 X20 X23。
- **卡**：批 1：X01 X02 X03 X04 X26 X31 X32 X33 X34；批 2A：X07 X08 X35 X40 X41 X54；批 2B：X10 X11 X12 X36 X42 X43 X44 X49；批 3：X14 X15 X16 X37 X45 X51；批 4：X18 X19 X20 X38 X46 X47 X50 X52；批 5：X22 X23 X53。

### 20.2 从外面扩展的演练

站在外面照文档把每一种口子真加一遍。`crates/` 一个字不许动；过不了就回去改接口。

- **怎么做**：见各卡。全部自己写。要写的：一个第三方程序、一个只有文件的包。
- **在哪测**：`linux`；`macos`；`windows`（X27 X28 X30）。4 个测试文件，39 个用例：正常 34、出错 2、不许误伤 3。
- **先失败的**，如：`same_name_as_builtin_stops_the_start`、`executor_that_cannot_stop_is_refused_for_writes`。
- **不许误伤**，如：`phase_one_style_code_still_builds`、`broken_script_does_not_stop_work`、`old_clients_still_understood`。
- **做完的标准**：
  - 站在仓库外面，照文档把每种东西真加一遍，`crates/` 一个文件都不用动。 `nine_doors_are_listed_with_their_owner`、`files_only_pack_needs_no_rebuild`、`guide_shows_exactly_what_ran`、`drill_from_outside_is_green`
- **卡**：批 1：X27；批 2B：X28；批 3：X29；批 4：X30。

### 20.3 每批的门

场景、演练、好用门、核账、变异、性能，全过才打标签。《04》第 5 节九步。

- **怎么做**：见各卡。全部自己写。要写的：—。
- **在哪测**：`linux`（X05 X39）；`macos`（X05 X39）；`windows`（X05 X39）；`tools`（X06 X09 X13 X17 X21 X24 X25）。3 个测试文件，93 个用例：正常 52、出错 37、断电 2、不许误伤 2。
- **先失败的**，如：`hundred_faults_recover`、`empty_machine_restore_revives_nothing`、`one_extra_question_fails_the_gate`、`every_audit_is_zero`、`faults_of_this_batch_are_listed`。
- **不许误伤**，如：`windows_asks_once_for_the_whole_project`、`extra_items_of_batch_one`。
- **做完的标准**：
  - 《04》第 5 节九步全过，才打标签开下一批。 `nine_steps_or_no_tag`
  - 用真的程序走 40 遍（步骤在附表）。
- **卡**：批 1：X05 X06；批 2A：X09；批 2B：X13；批 3：X17；批 4：X21 X39；批 5：X24 X25。

### 20.4 骨架

先把这一批共用的类型、空函数、表、依赖放好，后面的卡才能并行。每批一张，一个人写。

- **怎么做**：见各卡。全部自己写。要写的：—。
- **在哪测**：`linux`；`macos`；`windows`。0 个测试文件，67 个用例：正常 61、出错 5、断电 1。
- **先失败的**，如：`replace_file_is_whole_or_absent`、`flow_has_no_std_and_no_io`、`rails_catch_the_new_breaks`、`missing_program_is_red_only_where_it_must_be_there`。
- **做完的标准**：
  - 骨架合进来以后，同一批的卡只等 `after` 里写明的那几张，也不抢同一个文件。 `ordinary_cards_wait_only_where_written`、`two_cards_one_file_may_run_side_by_side`、`creates_matches_cards`
  - 用真的程序走 20 遍（步骤在附表）。
- **卡**：批 1：G01 G02 G03 G04；批 2A：G05；批 2B：G06；批 3：G07；批 4：G08；批 5：G09。
