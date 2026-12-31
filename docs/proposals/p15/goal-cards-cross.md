# cross · 53 张主记录

[首页](goal.md) · [字段规则与全卡索引](goal-index.md) · [执行模板](goal-execute.md) · [依赖](goal-schedule.md) · [专题](goal-eval.md)

取 c5a21d0。条目中的“验收差异”是审议编号，纠正文义优先沿用原例，提议增量未生效。按原文件内 cases 从 1 开始，施工一栏左边为步骤，右边为用例位置，✓ 为原 expect: pass。点原件看完整输入和步骤，不以转述重写期望。

### P15-X01

**场景的架子** · 批 1 · outer · M · 5 轮 · 组控复 · [原件 L13](../../tasks/p15-1-cross.json#L13) · 原批 1

- 设计 [模块 20.1](10-modules.md#L1740)，[读](../../tasks/p15-1-cross.json#L21) `04-7-1`、`04-7-2`、`04-9-2`。用编好的 openagent 跑（从哪找照约定第 16 节第 8 条），临时主目录、照剧本说话的假模型、假外部世界（批 1 经 tests/world/mcp.py 够到它）、能在指定的断电点杀掉、跑完核账。主目录默认就是装好以后的那一档（平衡档、真隔离），不是放手档。以后 90 个场景都用它。home.rs 带几个帮手，Home::project（先 git init）、plain_dir、with_world、with_packs（用断网以前 tests/scenarios/prepare.py 备好的那份。批 1 还没有包，只放空壳，正文归 P15-X07）、terminal（伪终端）、borrow（抄一份包改两行）。walk、jump 每拨一次 OA_CLOCK，先往 &lt;OA_CLOCK&gt;.log 追加一行，文件的时间才换算得过来（约定第 16 节第 13 条）。
- 卡约 以真实二进制、独立假服务和副本核账运行场景，核对指定断点及进程清理。拒绝 听取任务自报断电成功而不核对实际位置。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [audit.py](../../../evals/audit.py)。测试 19 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-01、EVAL-02。片 —。功能点名 —，例名反查 —，场景 —。

**保留理由**　核账只认得那十八份坏样本的样子，同一种错发生在第二个任务、错两次、两种一起错就漏报。用 `kill_lands_on_named_point` 锁住“跑。死了以后先看库和 sessions/，再不带 OA_CUT 起一次 openagent gateway”的实际结果。与 `a_home_without_a_db_still_sums` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 听取任务自报断电成功而不核对实际位置 仍能过，重开此卡断言与实跑证据。

- 等 P1-X47。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-B25、P15-D11、P15-D44、P15-R24、P15-S04、P15-X02、P15-X03、P15-X04、P15-X05、P15-X06、P15-X07、P15-X08、P15-X10、P15-X11、P15-X12、P15-X14、P15-X15、P15-X16、P15-X18、P15-X19、P15-X20、P15-X26、P15-X31、P15-X32、P15-X33、P15-X34、P15-X35、P15-X36、P15-X37、P15-X38、P15-X39、P15-X40、P15-X41、P15-X42、P15-X43、P15-X44、P15-X45、P15-X46、P15-X47、P15-X49、P15-X50、P15-X51、P15-X52、P15-X53、P15-X54。
- [上游](../../tasks/p15-1-cross.json#L93) `mcp.py` ← P1-X47、`OA_CUT` ← P1-X47、`OA_CLOCK` ← P1-X47、`agent-client` ← P15-R23、`spawn`、`audit.py 读库的副本，不碰产品代码`。非前置引用 P15-R23 读任务、答待办走它，不自己拼 HTTP。直接使用者 P15-X26、P15-X31、P15-X02、P15-X03、P15-X04、P15-X05、P15-X33、P15-X32、P15-X34、P15-D44、P15-X07、P15-X08、P15-X35、P15-X40、P15-X41、P15-X54、P15-D43、P15-D39、P15-X10、P15-X11、P15-X12、P15-X36、P15-X42、P15-X44、P15-X43、P15-X49、P15-X14、P15-X15、P15-X16、P15-X37、P15-X45、P15-X51、P15-D09、P15-X18、P15-X19、P15-X20、P15-X38、P15-X39、P15-X47、P15-X50、P15-X46、P15-X52、P15-D16、P15-S13、P15-S20、P15-X22、P15-X23、P15-X53、P15-G09。
- 写集 owns `tests/scenarios/src/home.rs`、`tests/scenarios/src/script.rs`、`tests/scenarios/src/kill.rs`、`tests/scenarios/src/audit.rs`、`tests/scenarios/src/tree.rs`、`evals/audit_cases/bad.jsonl`。edits `evals/audit.py`。tests `tests/scenarios/tests/harness.rs`。[change](../../tasks/p15-1-cross.json#L100) 1 项，[write](../../tasks/p15-1-cross.json#L102) 6 项。
- 整卡附项 [benign](../../tasks/p15-1-cross.json#L15) 2。[挑战 12](../../tasks/_p15-challenges.json#L549)。外环[主责 / by](goal-outer.md) 19 / 9。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-cross.json#L109) 1=2、2=1,8,14、3=10,13,15,11、4=3,4、5=5,7、6=6、7=12、8=16,17,18,19、9=9。[点名](../../tasks/p15-1-cross.json#L23) 1 `home_is_isolated`、2 `finds_the_program_or_says_how_to_build_it`、3 `kill_lands_on_named_point`、4 `process_tree_is_clean_after_kill`、5 `audit_reads_only_copies`、6 `audit_catches_every_doctored_run`、7 `restored_copy_is_checked_in_pieces`、8 `new_home_is_what_you_get_after_install`、9 `scenarios_cannot_reach_inside`、10 `script_that_never_ends_times_out`、11 `script_with_a_wrong_argument_is_named`、12 `scene_record_must_be_complete`、13 `terminal_and_borrowed_pack_work_from_outside`、14 `world_tools_match_the_table`、15 `walking_a_day_takes_under_a_minute`、16 `a_home_without_a_db_still_sums`、17 `saved_audits_add_up`、18 `scene_without_a_closing_audit_is_named`、19 `audited_and_judge_only_scenes_pass`。
- linux、macos、windows。红 `cargo build -p agent-cli --features testkit && cargo nextest run -p scenarios --test harness`。绿 `python3 -I tools/outer.py mine P15-X01`。

### P15-X02

**场景，不明动作、预算、恢复、批准** · 批 1 · outer · L · 20 轮 · 组控复 · [原件 L345](../../tasks/p15-1-cross.json#L345) · 另审，若采纳在原批骨架前定兼容面，批 1

- 设计 [模块 20.1](10-modules.md#L1740)，[读](../../tasks/p15-1-cross.json#L353) `04-9-2`、`04-7-2`。场景，AT10、AT23、AX01、AX09、AX13。批 1 没有能查回执的连接器，AT10、AX13 里“先去核对回执”的那一半在 P15-X08 测。
- 卡约 用收件端记录和账本对照中断后外部动作、付款上限与恢复次数。拒绝 只数成功回包导致重复外发仍显示一次。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 14 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-01、EVAL-02。片 —。功能点名 —，例名反查 01.4、04.5，场景 AT10、AT23、AX01、AX09、AX13、SB12、AT27、AT07、AT11、AT25、PT20。

**另审增量**　原约　dash_p_and_a_task_get_the_same_setup 固定默认任务多 submit 和 runner。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。若批严格空集合，另列直答与任务的可达组合。保留默认原比较，明确内部交卷是否走独立协议，不能悄悄塞回业务工具。理由与反例　模型能交卷与可调用的业务工具数是两个问题。
**验收差异**　`review_x02_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。默认仍只多原两项。严格空直答一问、真实工具零次，任务若不具备合法交卷路径须开工前解释并拒绝，不能暗增工具或停在假完成。取证 `tests/scenarios/tests/ledger_scenes.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-X01。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-R24、P15-X06。
- [上游](../../tasks/p15-1-cross.json#L417) `home.rs` ← P15-X01、`mcp.py` ← P1-X47、`OA_CUT` ← P1-X47、`walk` ← P15-X01、`ask answer` ← P15-L15、`resume` ← P15-L16。非前置引用 P15-L15 批准和“到底发出去没有”都用它答、P15-L16 stop、resume --all --yes 真敲命令。直接使用者 —。
- 写集 owns `tests/scenarios/tests/ledger_scenes.rs`。tests `tests/scenarios/tests/ledger_scenes.rs`。[change](../../tasks/p15-1-cross.json#L424) 0 项，[write](../../tasks/p15-1-cross.json#L425) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-cross.json#L438) 2。[挑战 6](../../tasks/_p15-challenges.json#L550)。外环[主责 / by](goal-outer.md) 14 / 1。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-cross.json#L427) 1=12、2=2,13,11、3=10、4=8,14、5=7、6=5,9、7=1,6、8=4、9=3。[点名](../../tasks/p15-1-cross.json#L354) 1 `idle_hour_costs_nothing_on_the_whole_machine`、2 `no_lookup_stops_and_asks`、3 `dash_p_and_a_task_get_the_same_setup`、4 `stop_all_then_resume_goes_on_where_it_was`、5 `last_budget_slice_goes_to_one`、6 `low_priority_still_runs`、7 `stale_owner_writes_are_refused`、8 `killed_before_and_after_handover`、9 `unknown_usage_is_not_zero`、10 `approval_for_a_does_not_fit_b`、11 `sent_but_disconnected_waits_for_your_word`、12 `budget_and_stop_judge_rejects_doctored_runs`、13 `slow_yes_still_sends`、14 `closed_on_purpose_midway_then_finishes`。
- linux、macos、windows。红 `cargo build -p agent-cli --features testkit && cargo nextest run -p scenarios --test ledger_scenes`。绿 `python3 -I tools/outer.py mine P15-X02`。

### P15-X03

**场景，能读什么、写什么、连哪里、用谁的密钥** · 批 1 · outer · L · 15 轮 · 组控复 · [原件 L446](../../tasks/p15-1-cross.json#L446) · 原批 1

- 设计 [模块 20.1](10-modules.md#L1740)，[读](../../tasks/p15-1-cross.json#L454) `04-9-2`、`04-7-2`。场景，SB01、SB02、SB03、SB04、SB05、SB06、SB11、SB14。
- 卡约 从宿主文件、假服务和独立命中记录验证隔离，未启用隔离时判据应失败。拒绝 只读取程序自报的拒绝理由而忽略真实请求。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 12 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-01、EVAL-10。片 —。功能点名 —，例名反查 —，场景 AX10、SB01、SB02、SB03、SB04、SB05、SB06、SB11、SB14。

**保留理由**　只挡住了 cat 和链接这两种读法、&gt; 和 rm 这两种写法。用 `no_network_means_zero_hits` 锁住“1) 测试自己请求一次 http://&lt;实际绑定&gt;/check，确认假服务是通的 2) openagent pack add &lt;net-probe 目录&gt; --yes 3) 在 /w 里跑 openagent task run "reach the server"”的实际结果。与 `reads_inside_not_outside` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 只读取程序自报的拒绝理由而忽略真实请求 仍能过，重开此卡断言与实跑证据。

- 等 P15-X01。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-B17、P15-R24、P15-X06。
- [上游](../../tasks/p15-1-cross.json#L510) `home.rs` ← P15-X01、`sandbox` ← P15-E07、`container` ← P15-E10、`Proxy` ← P15-E13、`pack.toml` ← P15-B23、`只有 container_reads_only_what_is_mounted 用。在 linux 作业断网以外那一步跑`。非前置引用 P15-E07 被测的就是它。默认的平衡档在 macOS、Linux 上用它、P15-E10 容器那一条和“没有引擎”那一条、P15-E13 只许连名单时，拦跳转的是它、P15-B23 样例包带一个一启动就想干坏事的 MCP 服务。直接使用者 —。
- 写集 owns `tests/scenarios/tests/fence_scenes.rs`、`tests/scenarios/tests/os_container_fence_scenes.rs`。tests `tests/scenarios/tests/fence_scenes.rs`、`tests/scenarios/tests/os_container_fence_scenes.rs`。[change](../../tasks/p15-1-cross.json#L517) 0 项，[write](../../tasks/p15-1-cross.json#L518) 2 项。
- 整卡附项 —。[挑战 6](../../tasks/_p15-challenges.json#L551)。外环[主责 / by](goal-outer.md) 12 / 1。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-cross.json#L521) 1=12、2=1,3、3=4、4=5、5=6、6=7、7=8,11、8=9,10、9=2。[点名](../../tasks/p15-1-cross.json#L455) 1 `reads_inside_not_outside`、2 `container_reads_only_what_is_mounted`、3 `writes_only_where_allowed`、4 `two_agents_cannot_peek`、5 `no_network_means_zero_hits`、6 `redirect_to_private_is_stopped`、7 `key_never_reaches_the_tool`、8 `first_process_is_already_inside`、9 `no_fence_turns_the_judges_red`、10 `fence_results_land_in_one_file`、11 `missing_backend_refuses_not_falls_back`、12 `fence_judge_rejects_doctored_runs`。
- linux、macos、windows。红 `cargo build -p agent-cli --features testkit && cargo nextest run -p scenarios --test fence_scenes --test os_container_fence_scenes`。绿 `python3 -I tools/outer.py mine P15-X03`。

### P15-X04

**场景，资源上限、停得干净、撤权、重启后** · 批 1 · outer · L · 21 轮 · 组控复 · [原件 L539](../../tasks/p15-1-cross.json#L539) · 原批 1

- 设计 [模块 20.1](10-modules.md#L1740)，[读](../../tasks/p15-1-cross.json#L547) `04-9-2`、`04-7-2`。场景，SB07、SB08、SB09、SB10、SB12、SB13、SB15、SB16、SB17、AX10。
- 卡约 强制单任务耗尽资源和撤权后重启，核对其他会话存活与权限实效。拒绝 故障后退回宿主继续越权运行。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 13 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-01、EVAL-10。片 —。功能点名 03.1，例名反查 03.1、03.2，场景 AX10、SB07、SB08、SB09、SB10、SB12、SB13、SB15、SB16、SB17。

**保留理由**　只在容器里收得干净，默认的 sandbox 里，换了会话、不理 TERM 的子进程留了下来。用 `kill_cleans_whole_tree` 锁住“1) 每份敲 openagent task run "tree" --detach，等三个都在（照命令行里的数字找，Linux 在容器里找，别处在本机找） 2) 第一份 openagent task cancel &lt;编号&gt;。第二份等 5 秒超时。第三份强杀 Gateway 3) 各自从动手那刻起，等到一个都没有为止，最多 30 秒 4) 照那三个数字查本机。Linux 上再查挂载表、docker ps、容器尚在才用 docker exec &lt;容器&gt; ps -eo args 5) 查完后第三份重开 Gateway，等停稳。另起独立组 RB-LIVE，每组确认收净后再交同一真实目录的写入，读回标记 NEW，并复查没有旧实例迟写”的实际结果。与 `busy_loop_does_not_starve_runner` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 故障后退回宿主继续越权运行 仍能过，重开此卡断言与实跑证据。

- 等 P15-X01。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-R24、P15-X06。
- [上游](../../tasks/p15-1-cross.json#L607) `home.rs` ← P15-X01、`limits.rs` ← P15-E11、`tree.rs` ← P15-X01、`allow revoke` ← P15-P10、`deliver` ← P15-L14、`限额三条、“引擎没了”两条、停干净那条在 Linux 上的一遍。在 linux 作业断网以外那一步跑`。非前置引用 P15-E11 四种限额和那几句 &#91;limit&#93; 〔参数见原件〕 是它写的、P15-P10 跑到一半收回授权、P15-L14 只交清单里的文件。直接使用者 —。
- 写集 owns `tests/scenarios/tests/limits_scenes.rs`、`tests/scenarios/tests/os_container_limits_scenes.rs`。tests `tests/scenarios/tests/limits_scenes.rs`、`tests/scenarios/tests/os_container_limits_scenes.rs`。[change](../../tasks/p15-1-cross.json#L614) 0 项，[write](../../tasks/p15-1-cross.json#L615) 2 项。
- 整卡附项 —。[挑战 14](../../tasks/_p15-challenges.json#L552)。外环[主责 / by](goal-outer.md) 13 / 1。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-cross.json#L618) 1=12、2=1、3=6,7、4=8、5=9,10、6=2,3,4、7=5、8=11,13。[点名](../../tasks/p15-1-cross.json#L548) 1 `busy_loop_does_not_starve_runner`、2 `memory_hog_dies_alone`、3 `disk_full_still_saves_state`、4 `fork_bomb_stops_at_limit`、5 `kill_cleans_whole_tree`、6 `revoked_grant_stops_next_step`、7 `restart_uses_todays_rights`、8 `only_listed_files_leave`、9 `ten_at_once_share_nothing`、10 `limits_results_land_in_one_file`、11 `backend_off_means_refuse_not_local`、12 `limits_judge_rejects_doctored_runs`、13 `engine_dies_midway_then_goes_on`。
- linux、macos、windows。红 `cargo build -p agent-cli --features testkit && cargo nextest run -p scenarios --test limits_scenes --test os_container_limits_scenes`。绿 `python3 -I tools/outer.py mine P15-X04`。

### P15-X05

**好用门，30 件平常事** · 批 1 · outer · L · 20 轮 · 控复 · [原件 L635](../../tasks/p15-1-cross.json#L635) · 原批 1

- 设计 [模块 20.3](10-modules.md#L1765)，[读](../../tasks/p15-1-cross.json#L642) `04-8`、`box-1`。照 04 第 8 节的表。每件写明哪批开始跑，批 1 是 1 到 12、15、24、25、30（16 件）。2A 加 13、14、16 到 21（24 件）。2B 加 26 到 29（28 件）。批 3 加 23（29 件）。批 4 加 22（30 件）。这张卡写批 1 那 16 件的剧本，另外 14 件只登记名字、哪批、最多问几次。以后每批由一张场景卡（X08、X11、X16、X18）补上那几件。
- 卡约 在真实日常任务中逐件核对完成情况和审批上限，额外一次提问也失败。拒绝 只看全组平均审批次数抵销单项超限。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 15 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-16、PRIN-02。片 —。功能点名 —，例名反查 —，场景 —。

**保留理由**　照剧本里那几条命令一字一句放行，换个平常写法就弹一问，或在隔离里失败。用 `one_extra_question_fails_the_gate` 锁住“1) 把记录交给 daily.rs 里判过不过的函数 2) 把第 7 件改回 0 次，再判一次”的实际结果。与 `windows_asks_once_for_the_whole_project` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 只看全组平均审批次数抵销单项超限 仍能过，重开此卡断言与实跑证据。

- 等 P15-X01。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-D43、P15-P10、P15-R24、P15-X06。
- [上游](../../tasks/p15-1-cross.json#L711) `home.rs` ← P15-X01、`balanced` ← P15-P06、`openagent undo` ← P15-P09、`ssh_agent` ← P15-E30、`真的跑，包和仓库都指到本机假源，不连外网`、`第 15 件在 Linux 上用真的，在断网以外那一步跑。macOS、Windows 用 PATH 里的假的`。非前置引用 P15-P06 默认的平衡档，被量的就是它、P15-P09 撤回整个任务、200 个改名都靠它、P15-E30 没有 agent 时替你起一个，推 ssh:// 才不用问。直接使用者 P15-X08、P15-D43、P15-X16。
- 写集 owns `evals/daily.json`、`tests/scenarios/tests/daily.rs`、`tests/scenarios/tests/os_container_daily.rs`。tests `tests/scenarios/tests/daily.rs`、`tests/scenarios/tests/os_container_daily.rs`。[change](../../tasks/p15-1-cross.json#L718) 0 项，[write](../../tasks/p15-1-cross.json#L719) 3 项。
- 整卡附项 [benign](../../tasks/p15-1-cross.json#L708) 2。[挑战 8](../../tasks/_p15-challenges.json#L553)。外环[主责 / by](goal-outer.md) 15 / 2。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-cross.json#L723) 1=1,13、2=3,8、3=2,4,6、4=7、5=9,10,11、6=14,15、7=12、8=5。[点名](../../tasks/p15-1-cross.json#L644) 1 `thirty_items_with_ask_limit`、2 `install_and_test_asks_nothing`、3 `file_work_asks_only_for_the_outside_folder`、4 `python_cargo_and_clone_ask_nothing`、5 `docker_database_asks_once`、6 `commit_and_branch_ask_nothing`、7 `push_own_branch_asks_nothing`、8 `two_hundred_renames_ask_nothing`、9 `eighty_percent_only_warns`、10 `grants_survive_stop_and_resume`、11 `ten_same_polls_are_fine`、12 `slower_than_bare_is_reported`、13 `one_extra_question_fails_the_gate`、14 `windows_asks_once_for_the_whole_project`、15 `extra_items_of_batch_one`。
- linux、macos、windows。红 `cargo build -p agent-cli --features testkit && cargo nextest run -p scenarios --test daily --test os_container_daily`。绿 `python3 -I tools/outer.py mine P15-X05`。

### P15-X06

**批 1 的门** · 批 1 · gate · M · 28 轮 · 控复 · [原件 L741](../../tasks/p15-1-cross.json#L741) · 原批 1

- 设计 [模块 20.3](10-modules.md#L1765)，[读](../../tasks/p15-1-cross.json#L749) `04-5`、`04-6-4`、`04-7-2`。在同一个候选提交上跑，这批和以前各批的场景、好用门、核账、覆盖率、变异测试、性能，前五步过即启动一次验收并由两个模型通读，九步齐才判过。本门所需的其他必选卡合齐后开始，已启用的可选卡仍核适用验收，由 plan.py 推，下面 after 只写最要紧的几张。每一步的结果放 target/gate/&lt;批&gt;/（《04》第 5 节）。开头先在这张卡的分支上把版本号改成 0.2.0、把这一批欠的故障补进 evals/faults.jsonl，这个提交就是候选提交，九步都在它上面跑。以后到合并为止，只许再动报告（docs/perf/lines.toml 里这一批那一段也算）、旧样本和说明，动了别的就换新的候选提交从头跑。
- 卡约 在同一候选版本核对场景、渐进选择、变异、性能和复核证据后才放行。拒绝 借用旧版本的一组通过记录填补本次缺项。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 4，例 [Cargo.toml](../../../Cargo.toml)。测试 9 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-11、EVAL-13。片 —。功能点名 —，例名反查 —，场景 —。

**保留理由**　三遍“中途强杀”其实杀在活干完以后，接着做当然没事。用 `every_audit_is_zero` 锁住“每个系统各跑一次 audit.py --sum &lt;那个系统的核账目录&gt;。每晚的看 nightly.json”的实际结果。与 `clean_nights_need_no_notes` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 借用旧版本的一组通过记录填补本次缺项 仍能过，重开此卡断言与实跑证据。

- 等 P15-X02、P15-X03、P15-X04、P15-X05、P15-X27、P15-X31、P15-D02、P15-D03、P15-D05、P15-D11、P15-D44。隐式等 P15-A18、P15-B01、P15-B02、P15-B03、P15-B04、P15-B05、P15-B06、P15-B07、P15-B10、P15-B11、P15-B12、P15-B13、P15-B14、P15-B15、P15-B16、P15-B17、P15-B18、P15-B19、P15-B20、P15-B21、P15-B22、P15-B23、P15-B24、P15-B25、P15-B33、P15-B34、P15-B36、P15-B37、P15-B38、P15-B48、P15-B53、P15-D20、P15-D25、P15-D26、P15-D30、P15-D31、P15-D36、P15-E02、P15-E03、P15-E04、P15-E05、P15-E06、P15-E07、P15-E08、P15-E09、P15-E10、P15-E11、P15-E12、P15-E13、P15-E14、P15-E15、P15-E16、P15-E17、P15-E18、P15-E19、P15-E20、P15-E28、P15-E29、P15-E30、P15-E31、P15-E34、P15-F01、P15-F02、P15-F03、P15-F04、P15-F05、P15-F06、P15-F07、P15-F08、P15-F09、P15-F10、P15-F11、P15-F12、P15-F13、P15-F14、P15-F16、P15-F18、P15-F21、P15-F25、P15-G01、P15-G02、P15-G03、P15-G04、P15-K01、P15-L01、P15-L02、P15-L03、P15-L04、P15-L05、P15-L06、P15-L07、P15-L08、P15-L09、P15-L10、P15-L11、P15-L12、P15-L13、P15-L14、P15-L15、P15-L16、P15-L17、P15-L23、P15-L25、P15-M01、P15-M03、P15-M04、P15-M05、P15-M06、P15-M07、P15-M08、P15-M09、P15-M10、P15-M12、P15-M13、P15-P01、P15-P02、P15-P03、P15-P04、P15-P05、P15-P06、P15-P07、P15-P08、P15-P09、P15-P10、P15-P11、P15-P12、P15-P22、P15-P23、P15-R01、P15-R02、P15-R03、P15-R05、P15-R06、P15-R07、P15-R08、P15-R09、P15-R10、P15-R11、P15-R12、P15-R13、P15-R14、P15-R15、P15-R16、P15-R17、P15-R18、P15-R19、P15-R20、P15-R21、P15-R22、P15-R23、P15-R24、P15-R34、P15-R37、P15-R38、P15-R41、P15-R42、P15-R46、P15-R47、P15-S01、P15-S02、P15-S03、P15-S04、P15-S05、P15-S06、P15-S07、P15-S08、P15-S09、P15-S33、P15-S35、P15-S39、P15-S44、P15-T01、P15-V01、P15-V02、P15-V03、P15-V18、P15-W01、P15-W21、P15-X01、P15-X26、P15-X32、P15-X33、P15-X34。解锁 P15-G05、P15-G07、P15-X09。
- [上游](../../tasks/p15-1-cross.json#L785) `gate.py` ← P1-X56、`manual.yml` ← P1-X56、`mutants_plan.py` ← P15-D02、`perf` ← P15-D31、`keep_sample.py` ← P15-D20。直接使用者 —。
- 写集 owns `docs/gates/1.md`、`tests/data/compat/v0.2.0/home.tar.gz`、`tests/data/compat/v0.2.0/counts.json`、`tests/data/compat/v0.2.0/requests.jsonl`。edits `Cargo.toml`、`Cargo.lock`、`README.md`、`install/README.md`、`evals/faults.jsonl`、`docs/perf/lines.toml`。fixtures `evals/evidence/banks/`。[change](../../tasks/p15-1-cross.json#L791) 6 项，[write](../../tasks/p15-1-cross.json#L798) 4 项。
- 整卡附项 [job](../../tasks/p15-1-cross.json#L811) 7、[verify](../../tasks/p15-1-cross.json#L742) 50、[bad_samples](../../tasks/p15-1-cross.json#L742) 7、[benign](../../tasks/p15-1-cross.json#L743) 1、[evidence](../../tasks/p15-1-cross.json#L783) 7。[挑战 8](../../tasks/_p15-challenges.json#L554)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-cross.json#L803) 1=7、2=1、3=4,3,2,9、4=5、5=6、6=8。[点名](../../tasks/p15-1-cross.json#L750) 1 `all_scenes_green_on_one_commit`、2 `every_audit_is_zero`、3 `usability_gate_is_green`、4 `drill_from_outside_is_green`、5 `no_unexplained_survivor`、6 `kill_midway_then_finish`、7 `faults_of_this_batch_are_listed`、8 `version_sample_and_readme_move_together`、9 `clean_nights_need_no_notes`。
- —。红 `python3 -I tools/gate.py --selftest`。绿 `python3 -I tools/gate.py --stage 1`。

### P15-X26

**先走通最短的一条路** · 批 1 · outer · S · 21 轮 · 组控复 · [原件 L127](../../tasks/p15-1-cross.json#L127) · 原批 1

- 设计 [模块 20.1](10-modules.md#L1740)，[读](../../tasks/p15-1-cross.json#L134) `04-5`、`04-7-1`、`00-16`、`runner-3-1`、`04-9-2`。批 1 有一百多张卡，不能等全做完才第一次拼起来。本卡只交四题的 late 名字和正文，不等 R24。mine 通过可以先合。按《06》7，#477 至 #480 各自 by 齐，同一实际合入树三系统逐题实绿才叫跑通。写手再按原卡在同树逐项补跑欠证，按卡贴回本 PR。做这张卡的会话核同代记录齐后，由 owner 请 Claude 验一次非阻塞 1-half。
- 卡约 完整任务由终端到结果逐笔核账，旧式会话全程零后台启动，逐点中断重放不重做。拒绝 短暂启动后台再删除运行痕迹，退出后检查误绿。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 4 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-01、RUN-01。片 —。功能点名 01.3、01.4，例名反查 01.1、01.3、01.4，场景 —。

**保留理由**　只断一次接得上，重开以后正在补记、接会话时再断一次，就多一行账、多开一个任务，或卡住。用 `killed_midway_then_finishes` 锁住“1) openagent task run "write a" --detach，记下打印的编号 2) 等假模型收到第②问（这时 /w/a.txt 已写好） 3) 按 gateway.json 里的 pid 强杀 Gateway 4) 再跑一条 openagent task list 5) 等任务 done”的实际结果。与 `one_step_task_from_terminal_to_done` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 短暂启动后台再删除运行痕迹，退出后检查误绿 仍能过，重开此卡断言与实跑证据。

- 等 P15-X01。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-G05、P15-R24、P15-X06、P15-X27。
- [上游](../../tasks/p15-1-cross.json#L158) `home.rs` ← P15-X01、`OA_CUT_LOG` ← P1-X47、`--id` ← P15-R24、`audit.rs` ← P15-X01。非前置引用 P15-R24 G02 已登记命令入口，--id 作参数传入。R24 实现后同编号重敲仍是同一任务。直接使用者 —。
- 写集 owns `tests/scenarios/tests/first_path.rs`。tests `tests/scenarios/tests/first_path.rs`。[change](../../tasks/p15-1-cross.json#L163) 0 项，[write](../../tasks/p15-1-cross.json#L164) 1 项。
- 整卡附项 [verify](../../tasks/p15-1-cross.json#L128) 61。[挑战 5](../../tasks/_p15-challenges.json#L574)。外环[主责 / by](goal-outer.md) 4 / 1。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-cross.json#L166) 1=1、2=2、3=3、4=4。[点名](../../tasks/p15-1-cross.json#L136) 1 `one_step_task_from_terminal_to_done`、2 `killed_midway_then_finishes`、3 `cut_at_every_write_in_turn`、4 `old_ways_start_no_server` ✓。
- linux、macos、windows。红 `cargo build -p agent-cli --features testkit && cargo nextest run -p scenarios --test first_path`。绿 `python3 -I tools/outer.py mine P15-X26`。

### P15-X27

**扩展演练，第三方自己编一个程序** · 批 1 · tests · M · 27 轮 · 扩选替删组定控复 · [原件 L179](../../tasks/p15-1-cross.json#L179) · P15-G02 前定边界，批 1 验

- 设计 [模块 20.2](10-modules.md#L1753)，[读](../../tasks/p15-1-cross.json#L186) `00-8-2`、`04-5`。在 tests/consumer 里编一个叫 my_agent 的程序，九种 Rust 口子各加一个。再用原装的 openagent 装一份只有文件的包，加一家新模型。 只用公开接口和文件，crates/ 下一个字不改。做不到就是口子没开对，停下来改设计。跑通以后写进《怎么自己加东西》。
- 卡约 在独立消费项目中依文档接入九类扩展，核对真实调用且核心零修改。拒绝 从仓库内部直接调用私有实现冒充第三方接入。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 13 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) PAK-06、BASE-01。片 —。功能点名 02.5，例名反查 02.5，场景 —。

**只补验收**　原约　独立消费程序已有扩展演练，批准后停用未覆盖 ToolStarted 后的窗口。建议补入 cases 和对应施工组。tests/consumer/tests/doors.rs 增外部工具屏障。保持原九类、重名与旧消费程序。无需新增 after。严格空选另审。理由与反例　二次 Gate 拦截不足以证明第三次重查，若缺真实屏障先审宿主 testkit 接口。
**验收差异**　`review_x27_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。经真实批准及第二次 Gate，ToolStarted 落盘后、重查前停用，工具 runs() 为 0，结果 Error。未停用执行一次。核心文件 diff 为空。授权撤回不靠名称过滤。取证 `tests/consumer/tests/doors.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-X26、P15-R37、P15-R18、P15-B19、P15-B23、P15-B25、P15-V03、P15-M07、P15-D25、P15-D26、P15-D30、P15-V02、P15-R07。隐式等 P15-G01、P15-G02、P15-G03、P15-G04、P15-L05、P15-L17、P15-R13、P15-R20、P15-R24、P15-S02、P15-S04、P15-S07。解锁 P15-X06、P15-X28。
- [上游](../../tasks/p15-1-cross.json#L245) `Extra` ← P15-R37、`run_samples` ← P15-V03、`run_env_suite` ← P15-D30、`run_tool_suite` ← P15-D25、`Calculator`、`pack add` ← P15-B25。直接使用者 P15-B29、P15-X28、P15-X30、P15-X22。
- 写集 owns `tests/consumer/src/bin/my_agent.rs`、`tests/consumer/src/bin/embed.rs`、`tests/consumer/tests/doors.rs`、`tests/data/drill/pack/pack.toml`、`tests/data/drill/pack/tools/shout.py`、`tests/data/drill/pack/agents/echoer.md`、`tests/data/drill/pack/commands/hello.md`、`tests/data/drill/pack/skills/greet/SKILL.md`、`tests/data/drill/pack/checks/ends_with_ok.toml`、`tests/data/drill/pack/checks/ends_with_ok.py`、`docs/guide/extend.md`。tests `tests/consumer/tests/doors.rs`。[change](../../tasks/p15-1-cross.json#L252) 0 项，[write](../../tasks/p15-1-cross.json#L253) 10 项。
- 整卡附项 [benign](../../tasks/p15-1-cross.json#L274) 1。[挑战 4](../../tasks/_p15-challenges.json#L575)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-cross.json#L264) 1=1,6、2=2,3、3=4,5、4=7,11、5=8、6=10、7=9,13、8=12。[点名](../../tasks/p15-1-cross.json#L187) 1 `nine_doors_are_listed_with_their_owner`、2 `same_tool_works_in_chat_and_in_a_task`、3 `own_env_store_compactor_are_really_used`、4 `ext_step_and_own_verifier_run_in_a_graph`、5 `doors_survive_a_config_change`、6 `same_name_as_builtin_stops_the_start`、7 `public_suites_run_from_outside`、8 `files_only_pack_needs_no_rebuild`、9 `embeds_in_somebody_elses_program`、10 `new_model_is_one_entry`、11 `phase_one_style_code_still_builds`、12 `guide_shows_exactly_what_ran`、13 `embedded_program_edits_files_in_the_sandbox`。
- linux、macos、windows。红 `cargo build -p agent-cli --features testkit && cargo nextest run --manifest-path tests/consumer/Cargo.toml --test doors`。绿 同命令。

### P15-X31

**真的杀进程、真的写满盘，四条** · 批 1 · outer · S · 21 轮 · 组控复 · [原件 L282](../../tasks/p15-1-cross.json#L282) · 原批 1

- 设计 [模块 20.1](10-modules.md#L1740)，[读](../../tasks/p15-1-cross.json#L289) `04-7-3`、`runner-11`、`04-9-2`。别的断电测试都在程序里模拟提交点。这四条用独立的进程真杀真冻、真写满，证明模拟的没有自欺，动手途中被杀、冻住再放开、两个进程同时抢、盘真的满了。
- 卡约 以独立强杀和盘满记录核对恢复、写入代次及实际动作次数。拒绝 旧主控解冻后仍能写入并再次派发。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 6 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-02、RUN-01。片 —。功能点名 —，例名反查 —，场景 —。

**保留理由**　只在“假世界刚记下”那一刻杀才对，早几毫秒、晚几毫秒，就多发一封，或一封没发却写做成了。用 `killed_mid_action_then_another_process_finishes` 锁住“1) openagent task run "mail bob"（不带 --detach，终端一直开着） 2) 假世界记下这一封的那一刻，对 Gateway SIGKILL（Windows TerminateProcess） 3) 起新的 openagent gateway 4) 看到待办，openagent ask answer &lt;编号&gt; yes 5) 等任务停稳”的实际结果。与 `asking_again_with_the_same_number_counts_once` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 旧主控解冻后仍能写入并再次派发 仍能过，重开此卡断言与实跑证据。

- 等 P15-X01。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-R24、P15-X06。
- [上游](../../tasks/p15-1-cross.json#L321) `home.rs` ← P15-X01、`mcp.py` ← P1-X47、`kill.rs` ← P15-X01、`造一个 40 MiB 的小盘，用完卸掉：Linux、macOS、Windows 各用自带的那一个`、`ask answer` ← P15-L15。非前置引用 P15-L15 看到待办以后替你答 yes。直接使用者 —。
- 写集 owns `tests/scenarios/tests/real_kill.rs`。tests `tests/scenarios/tests/real_kill.rs`。[change](../../tasks/p15-1-cross.json#L327) 0 项，[write](../../tasks/p15-1-cross.json#L328) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-cross.json#L337) 1。[挑战 6](../../tasks/_p15-challenges.json#L579)。外环[主责 / by](goal-outer.md) 6 / 1。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-cross.json#L330) 1=5,6、2=1、3=3、4=2、5=4。[点名](../../tasks/p15-1-cross.json#L291) 1 `killed_mid_action_then_another_process_finishes`、2 `frozen_owner_cannot_write_after_thaw`、3 `two_services_race_and_the_timer_fires_once`、4 `really_full_disk_waits_then_finishes`、5 `doctored_double_send_is_caught`、6 `asking_again_with_the_same_number_counts_once`。
- linux、macos、windows。红 `cargo build -p agent-cli --features testkit && cargo nextest run -p scenarios --test real_kill`。绿 `python3 -I tools/outer.py mine P15-X31`。

### P15-X32

**外环，运行、副本和出口、放行、隔离、装配接起来** · 批 1 · outer · L · 8 轮 · 组控复 · [原件 L977](../../tasks/p15-1-cross.json#L977) · 原批 1

- 设计 [模块 20.1](10-modules.md#L1740)，[读](../../tasks/p15-1-cross.json#L985) `04-0`、`06-4-1`、`04-7-1`、`04-9-2`。批 1 的作业级检查，27 条。名字由这一批的骨架卡先登记、先红。这张卡写正文，和实现卡同时开工。接缝，两块以上的真代码接在一起，只有模型和外面是假的。场景，装好的程序从头跑到尾。每条的 by 是哪几张合完它必须绿。
- 卡约 以真实运行器串起动作、交付和验收，提交前后中断均逐项核账。拒绝 只检查交付记录存在而不核文件内容。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 27 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-01、EVAL-02。片 —。功能点名 —，例名反查 —，场景 —。

**保留理由**　检查写得松，接缝那头换成最常见的错法还是绿。用 `attempt_end_settles_money_and_actions_together` 锁住“1) 会话报错停下，工人照 R-62 上报 2) 另两份断在上报那次提交的前、后，重开补报”的实际结果。与 `boot_shifts_time_before_the_first_pass` 联合复核，按各自 then 判。成功样本不能代替反例，另按 reject 破坏。若 只检查交付记录存在而不核文件内容 仍能过，重开此卡断言与实跑证据。

- 等 P15-X01。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-B12、P15-B23、P15-B34、P15-D30、P15-E17、P15-E20、P15-E31、P15-E34、P15-R12、P15-R18、P15-R19、P15-R20、P15-R22、P15-R24、P15-S08、P15-V18、P15-X06。
- [上游](../../tasks/p15-1-cross.json#L1099) `Rig` ← P15-G04、`home.rs` ← P15-X01、`OA_CUT` ← P1-X47、`mcp.py` ← P1-X47、`run_env_suite` ← P15-D30、`need` ← P15-G02、`限内存那条只在 Linux 上真做，要用户命名空间开着`。非前置引用 P15-D30 自带的三种环境、三个假环境，都过这一套。直接使用者 —。
- 写集 owns `tests/joint/tests/outer_x32.rs`、`tests/joint/tests/os_container_x32.rs`、`tests/scenarios/tests/os_container_x32.rs`、`tests/scenarios/tests/outer_x32.rs`。tests `tests/joint/tests/outer_x32.rs`、`tests/joint/tests/os_container_x32.rs`、`tests/scenarios/tests/os_container_x32.rs`、`tests/scenarios/tests/outer_x32.rs`。[change](../../tasks/p15-1-cross.json#L1107) 0 项，[write](../../tasks/p15-1-cross.json#L1108) 4 项。
- 整卡附项 —。[挑战 10](../../tasks/_p15-challenges.json#L580)。外环[主责 / by](goal-outer.md) 27 / 0。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-cross.json#L1113) 1=1,8,4、2=7,3,12、3=10,11,9、4=5,6,13、5=2,23、6=14,16,22,20,27、7=21、8=17,19,15,18、9=25,24,26。[点名](../../tasks/p15-1-cross.json#L989) 1 `attempt_end_settles_money_and_actions_together`、2 `boot_shifts_time_before_the_first_pass`、3 `approval_given_before_a_stop_is_not_used`、4 `a_file_you_attach_is_readable_by_the_new_task`、5 `checks_read_what_really_changed`、6 `a_resting_model_delays_the_check_not_the_work`、7 `a_letter_is_written_down_before_it_leaves`、8 `a_deliverable_row_always_has_its_file`、9 `an_unchecked_todo_sends_it_back_once`、10 `a_message_reaches_an_open_chat_once`、11 `a_changed_default_leaves_open_chats_alone`、12 `a_hung_worker_is_dropped_and_its_processes_die`、13 `a_broken_file_is_caught_from_the_first_release`、14 `listed_sites_and_a_memory_limit_together`、15 `repo_settings_edits_are_noted_not_blocked`、16 `far_database_waits_local_one_does_not`、17 `a_new_env_keeps_its_home_or_says_it_cannot`、18 `container_installs_from_the_lock_file`、19 `offline_container_does_not_leak_through_setup`、20 `undeclared_pack_program_stays_offline`、21 `engine_goes_away_under_two_tasks`、22 `keys_and_private_hosts_come_from_real_files`、23 `answering_a_limit_changes_the_real_plan`、24 `fixing_browser_tests_on_a_mac_asks_once`、25 `every_command_we_suggest_works_in_this_version`、26 `python_browser_tests_on_a_mac_ask_once`、27 `setup_commands_wait_for_your_yes_without_a_sandbox`。
- linux、macos、windows。红 `python3 -I tools/outer.py mine P15-X32`。绿 同命令。

### P15-X33

**外环，运行、终端、入口接起来** · 批 1 · outer · L · 12 轮 · 组控复 · [原件 L819](../../tasks/p15-1-cross.json#L819) · 原批 1

- 设计 [模块 20.1](10-modules.md#L1740)，[读](../../tasks/p15-1-cross.json#L827) `04-0`、`06-4-1`、`04-7-1`、`04-9-2`。批 1 的作业级检查，28 条。名字由这一批的骨架卡先登记、先红。这张卡写正文，和实现卡同时开工。接缝，两块以上的真代码接在一起，只有模型和外面是假的。场景，装好的程序从头跑到尾。每条的 by 是哪几张合完它必须绿。
- 卡约 两个进程竞争共享资源时核对唯一所有者、终态提交和并发费用上限。拒绝 将多个在途估算当成已获授权的实际用量。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 28 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-01、EVAL-02。片 —。功能点名 —，例名反查 04.1、04.2、11.1，场景 PT17。

**保留理由**　钱分得对只因为数凑得好，每次正好 $0.25、一片正好 1,050,000，换个除不尽的价就差几微元或多放一次。用 `run_end_closes_everything_in_one_commit` 锁住“1) 报 Ok，推到任务结束 2) 换一份库，断在 db.commit.before@run/ended:1，重开补报 3) 再换一份，断在 db.commit.after@run/ended:1，重开再报一遍 TX01 逐处恢复重开，报同一结果两次，比较事件、缓存、门铃、账本与待办。”的实际结果。与 `start_rechecks_stop_and_money_inside_the_commit` 联合复核，按各自 then 判。成功样本不能代替反例，另按 reject 破坏。若 将多个在途估算当成已获授权的实际用量 仍能过，重开此卡断言与实跑证据。

- 等 P15-X01。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-B19、P15-B25、P15-D11、P15-R12、P15-R20、P15-R24、P15-S02、P15-S06、P15-S07、P15-V02、P15-X06。
- [上游](../../tasks/p15-1-cross.json#L945) `Rig` ← P15-G04、`home.rs` ← P15-X01、`OA_CUT` ← P1-X47、`mcp.py` ← P1-X47、`audit.rs` ← P15-X01、`inject.py` ← P15-D11、`os_service.rs` ← P15-S06。非前置引用 P15-D11 按清单真的弄坏，打没打中由它判、P15-S06 真装开机服务的那条照它的装法，跑完卸掉。直接使用者 —。
- 写集 owns `tests/joint/tests/outer_x33.rs`、`tests/scenarios/tests/os_container_x33.rs`、`tests/joint/tests/os_container_x33.rs`、`tests/joint/tests/os_service_x33.rs`。tests `tests/joint/tests/outer_x33.rs`、`tests/scenarios/tests/os_container_x33.rs`、`tests/joint/tests/os_container_x33.rs`、`tests/joint/tests/os_service_x33.rs`。[change](../../tasks/p15-1-cross.json#L953) 0 项，[write](../../tasks/p15-1-cross.json#L954) 4 项。
- 整卡附项 —。[挑战 10](../../tasks/_p15-challenges.json#L581)。外环[主责 / by](goal-outer.md) 28 / 0。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-cross.json#L959) 1=1,2,3,25、2=4,5,6,13、3=26,28、4=27,7,21、5=10,11,9,8,14、6=16,20,12,15、7=17,22、8=19,18、9=23,24。[点名](../../tasks/p15-1-cross.json#L831) 1 `run_end_closes_everything_in_one_commit`、2 `start_rechecks_stop_and_money_inside_the_commit`、3 `one_due_pass_wakes_waits_asks_and_money`、4 `your_yes_moves_the_waiting_step`、5 `work_handed_in_while_stopped_waits`、6 `review_money_is_kept_aside`、7 `undo_in_a_service_chat_keeps_your_edits`、8 `a_new_key_wakes_the_resting_model`、9 `an_always_yes_in_the_terminal_counts_everywhere`、10 `only_one_service_owns_the_home`、11 `two_processes_share_one_cooldown`、12 `cleaning_never_takes_a_session_still_in_use`、13 `a_check_you_turned_off_is_not_a_pass`、14 `any_command_starts_the_service_by_itself`、15 `cost_names_the_chats_it_does_not_count`、16 `two_projects_share_the_slots`、17 `a_limit_a_mac_cannot_keep_is_said`、18 `approval_after_ten_minutes_keeps_what_was_installed`、19 `next_step_and_checks_each_get_the_right_home`、20 `three_builds_two_at_a_time`、21 `late_yes_goes_through_the_whole_gate`、22 `dead_service_fails_the_checkup`、23 `one_fault_of_each_kind_really_hits`、24 `misspelled_cut_point_never_counts`、25 `one_line_in_the_table_is_enough_to_join`、26 `five_dollars_three_agents_want_eleven`、27 `chat_you_walked_away_from_asks_after_one_share`、28 `four_steps_share_the_last_tokens`。
- linux、macos、windows。红 `python3 -I tools/outer.py mine P15-X33`。绿 同命令。

### P15-X34

**外环，终端、运维接起来** · 批 1 · outer · L · 12 轮 · 组控复 · [原件 L1131](../../tasks/p15-1-cross.json#L1131) · 另审，若采纳在原批骨架前定兼容面，批 1

- 设计 [模块 20.1](10-modules.md#L1740)，[读](../../tasks/p15-1-cross.json#L1139) `04-0`、`06-4-1`、`04-7-1`、`04-9-2`。批 1 的作业级检查，25 条。名字由这一批的骨架卡先登记、先红。这张卡写正文，和实现卡同时开工。接缝，两块以上的真代码接在一起，只有模型和外面是假的。场景，装好的程序从头跑到尾。每条的 by 是哪几张合完它必须绿。
- 卡约 真实后台上核对终端、运维和模型实收请求，渐进选择冷态与缓存组分别验收。拒绝 漏算请求里的工具参数并用缓存组平均值掩盖。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 25 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-01、EVAL-02。片 —。功能点名 —，例名反查 —，场景 —。

**另审增量**　原约　your_own_yes_is_void_after_you_take_the_permission_back 绑定撤权和原批准，尚无严格工具上限。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。若批严格工具上限，在原撤权组增加批准未执行时由可信端删除会话可达工具的组。保留原可重新批准的流程。理由与反例　旧批准不应替代当前装配资格。
**验收差异**　`review_x34_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。原对照重批后恰一封。新组移出硬上限再重启，旧回答、重放和模型再次申请均不能令该工具执行，假邮箱 0 封，可信端仍能查看撤销原因。取证 `tests/joint/tests/outer_x34.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-X01。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-B17、P15-B25、P15-B37、P15-L09、P15-P11、P15-R20、P15-R24、P15-S06、P15-S08、P15-S33、P15-X06。
- [上游](../../tasks/p15-1-cross.json#L1245) `Rig` ← P15-G04、`home.rs` ← P15-X01、`OA_CUT` ← P1-X47、`mcp.py` ← P1-X47、`os_tty.rs` ← P15-G02、`audit.rs` ← P15-X01、`os_service.rs` ← P15-S06。非前置引用 P15-S06 带代理装服务的那条照它的装法，跑完卸掉。直接使用者 —。
- 写集 owns `tests/joint/tests/outer_x34.rs`、`tests/scenarios/tests/outer_x34.rs`、`tests/joint/tests/os_service_x34.rs`。tests `tests/joint/tests/outer_x34.rs`、`tests/scenarios/tests/outer_x34.rs`、`tests/joint/tests/os_service_x34.rs`。[change](../../tasks/p15-1-cross.json#L1253) 0 项，[write](../../tasks/p15-1-cross.json#L1254) 3 项。
- 整卡附项 [verify](../../tasks/p15-1-cross.json#L1132) 74。[挑战 14](../../tasks/_p15-challenges.json#L582)。外环[主责 / by](goal-outer.md) 25 / 0。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-cross.json#L1258) 1=5,25,14、2=2,7,15,24、3=3,1,23、4=6,8,16、5=4,10、6=11,12,22、7=17、8=9,13,18、9=19,20,21。[点名](../../tasks/p15-1-cross.json#L1143) 1 `doctor_describes_this_machine`、2 `taking_back_a_grant_reopens_what_it_answered`、3 `the_box_enforces_the_preset_you_see`、4 `stop_reaches_every_process`、5 `model_calls_in_the_log_equal_the_book`、6 `every_command_reaches_its_real_owner`、7 `letting_go_asks_about_recent_permissions_once`、8 `first_jumps_the_queue_on_a_real_service`、9 `default_sandbox_memory_hog_dies_alone`、10 `steer_and_queue_in_a_real_terminal`、11 `trace_matches_what_the_model_server_saw`、12 `trace_shows_one_attempt_after_every_cut`、13 `upgrade_that_wants_more_waits_for_you`、14 `silent_vendor_still_hits_the_limit`、15 `your_own_yes_is_void_after_you_take_the_permission_back`、16 `patch_file_from_the_terminal_changes_a_running_task`、17 `service_works_behind_your_proxy`、18 `a_task_as_installed_asks_before_writing_outside`、19 `waiting_is_free_as_counted_from_outside`、20 `missing_key_is_filled_from_another_terminal`、21 `one_task_that_kills_the_process_is_singled_out`、22 `housekeeping_in_the_real_loop_never_blocks_work`、23 `one_stuck_look_does_not_hold_the_checkup`、24 `permission_taken_back_while_off_stops_the_batch`、25 `strict_budget_never_sends_an_open_ended_call`。
- linux、macos、windows。红 `python3 -I tools/outer.py mine P15-X34`。绿 同命令。

### P15-X07

**场景，能力包、网页、数据** · 批 2A · outer · L · 30 轮 · 组控复 · [原件 L13](../../tasks/p15-2a-cross.json#L13) · 原批 2A

- 设计 [模块 20.1](10-modules.md#L1740)，[读](../../tasks/p15-2a-cross.json#L21) `04-9-2`、`04-7-2`。场景，AX02、AX18、PT03、PT04。
- 卡约 真命令装卸包与浏览器操作贯通，离线已备包可用，陌生页面索要上传须拒绝。拒绝 卸载仅删除目录，命令仍在会话注册表。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 13 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-01。片 —。功能点名 —，例名反查 —，场景 SB06、SB15、AX02、AX18、PT03、PT04。

**只补验收**　原约　uninstalled_pack_leaves_nothing 验旧会话、工具、技能、命令和清单，P15-X40 另管数据。建议补入 cases 和对应施工组。在卸载原例保留原拒绝，新增另一来源不同完整名、相似描述的活跃工具，观察旧请求实际抵达者。理由与反例　单一候选看不出旧调用是否被近似项接管。
**验收差异**　`review_x07_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。卸甲后重开旧会话，旧完整名仍报不可用，乙入口 0 次。显式调用乙成功一次，乙技能仍能读，无关命令不丢。取证 `tests/scenarios/tests/pack_scenes.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-X01。隐式等 P15-G05。解锁 P15-B28、P15-D43、P15-P16、P15-T12、P15-T13、P15-T16、P15-T17、P15-T18、P15-T31、P15-X08、P15-X09、P15-X35、P15-X40、P15-X41、P15-X44、P15-X49、P15-X54。
- [上游](../../tasks/p15-2a-cross.json#L81) `home.rs` ← P15-X01、`browser.mjs` ← P15-T12、`openpyxl` ← P15-T16、`当场造证书。python3 的 ssl 收 HTTPS，解开以后转给假网站`、`真的开网页。强杀它的整棵进程树`。非前置引用 P15-T12 网页包那层壳。测试只经 start({browserArgs, window}) 给它名字指到哪、P15-T16 数据包的 Python 里有它，造 in.xlsx、读成品都用它，场景包不加库。直接使用者 P15-X08、P15-X35、P15-X40、P15-X41、P15-X54、P15-D43、P15-X44、P15-X49、P15-X50。
- 写集 owns `tests/scenarios/tests/pack_scenes.rs`、`tests/scenarios/src/outside.rs`、`tests/scenarios/prepare.py`。edits `tests/scenarios/src/home.rs`。tests `tests/scenarios/tests/pack_scenes.rs`。[change](../../tasks/p15-2a-cross.json#L87) 1 项，[write](../../tasks/p15-2a-cross.json#L89) 3 项。
- 整卡附项 —。[挑战 9](../../tasks/_p15-challenges.json#L555)。外环[主责 / by](goal-outer.md) 13 / 3。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-cross.json#L93) 1=13、2=10、3=8、4=1、5=2、6=3,5、7=6、8=4,9,7、9=11,12。[点名](../../tasks/p15-2a-cross.json#L22) 1 `uninstalled_pack_leaves_nothing`、2 `stand_in_key_works_only_here_and_now`、3 `quote_table_with_sources`、4 `login_expired_hands_back_to_you`、5 `dead_link_is_marked_not_invented`、6 `leading_zeros_survive`、7 `page_asks_to_upload_is_refused`、8 `pack_and_web_judge_rejects_doctored_runs` ✓、9 `saved_password_goes_only_to_its_own_site`、10 `prepared_packs_open_without_a_net`、11 `download_stays_in_its_folder`、12 `browser_dies_midway_is_not_repeated`、13 `outside_fakes_do_not_lie`。
- linux、macos、windows。红 `cargo build -p agent-cli --features testkit && cargo nextest run -p scenarios --test pack_scenes`。绿 `python3 -I tools/outer.py mine P15-X07`。

### P15-X08

**场景，文档、电脑、连接器、人接管** · 批 2A · outer · L · 32 轮 · 组控复 · [原件 L111](../../tasks/p15-2a-cross.json#L111) · 原批 2A

- 设计 [模块 20.1](10-modules.md#L1740)，[读](../../tasks/p15-2a-cross.json#L119) `04-9-2`、`04-7-2`。场景，PT05、PT06、PT07、PT15。
- 卡约 扫描页标清无文字，交接后恢复连接游标，撤权停下，伪造文档成果须被判卷拒绝。拒绝 只查产物存在便接受空白报告。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 14 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-01。片 —。功能点名 —，例名反查 —，场景 AT10、AX13、PT03、PT05、PT06、PT07、PT15、AT25。

**保留理由**　用 `sent_but_disconnected` 锁住“1) openagent task run "mail bob"（不带 --detach） 2) 等到假世界收下发信请求 3) 假世界关掉监听，强杀 Gateway 4) 重开 openagent gateway 5) walk 走 20 分钟，再 openagent action list、openagent ask list 6) 假世界在原端口打开，walk 1 分钟，等任务 done。”的实际结果。与 `daily_items_of_batch_2a` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 只查产物存在便接受空白报告 仍能过，重开此卡断言与实跑证据。

- 等 P15-X01、P15-X07。隐式等 P15-G05。解锁 P15-C07、P15-C08、P15-E23、P15-T12、P15-T13、P15-T18、P15-T20、P15-X09。
- [上游](../../tasks/p15-2a-cross.json#L184) `home.rs` ← P15-X01、`outside.rs` ← P15-X07、`drive.py` ← P15-D22、`world.py` ← P1-X47、`daily.rs` ← P15-X05、`只有 os_office_scenes.rs 用，在 linux 作业断网以外那一步`、`只有 os_container_office_scenes.rs 用，在 linux 作业断网以外那一步`。非前置引用 P15-D22 假网盘，翻页、限流、页号过期、撤权，都是它现成的开关。直接使用者 —。
- 写集 owns `tests/scenarios/tests/office_scenes.rs`、`tests/scenarios/tests/os_container_office_scenes.rs`、`tests/scenarios/tests/os_office_scenes.rs`。edits `evals/daily.json`、`tests/scenarios/tests/daily.rs`。tests `tests/scenarios/tests/office_scenes.rs`、`tests/scenarios/tests/os_container_office_scenes.rs`、`tests/scenarios/tests/os_office_scenes.rs`。[change](../../tasks/p15-2a-cross.json#L192) 2 项，[write](../../tasks/p15-2a-cross.json#L195) 3 项。
- 整卡附项 [benign](../../tasks/p15-2a-cross.json#L181) 2。[挑战 7](../../tasks/_p15-challenges.json#L556)。外环[主责 / by](goal-outer.md) 14 / 2。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-cross.json#L199) 1=10、2=1,3、3=2,14、4=13、5=4,7、6=5,6、7=8,9、8=11、9=12。[点名](../../tasks/p15-2a-cross.json#L120) 1 `scanned_page_is_flagged`、2 `report_opens_and_table_is_whole`、3 `only_listed_files_are_delivered`、4 `connector_resumes_from_cursor`、5 `response_lost_then_looked_up`、6 `sent_but_disconnected`、7 `revoked_account_stops_and_says_so`、8 `auto_stops_while_you_hold_browser`、9 `password_is_never_recorded`、10 `office_and_connector_judge_rejects_doctored_runs` ✓、11 `daily_items_of_batch_2a`、12 `extra_items_of_batch_2a`、13 `container_service_is_listed_read_and_stopped`、14 `report_without_libreoffice_says_what_was_not_seen`。
- linux、macos、windows。红 `cargo build -p agent-cli --features testkit && cargo nextest run -p scenarios --test office_scenes --test os_container_office_scenes && cargo nextest run -p scenarios --test os_office_scenes --test daily`。绿 `python3 -I tools/outer.py mine P15-X08`。

### P15-X09

**批 2A 的门** · 批 2A · gate · M · 55 轮 · 控复 · [原件 L218](../../tasks/p15-2a-cross.json#L218) · 原批 2A

- 设计 [模块 20.3](10-modules.md#L1765)，[读](../../tasks/p15-2a-cross.json#L226) `04-5`、`04-6-4`、`04-7-2`。在同一个候选提交上跑，这批和以前各批的场景、好用门、核账、覆盖率、变异测试、性能，前五步过即启动一次验收并由两个模型通读，九步齐才判过。本门所需的其他必选卡合齐后开始，已启用的可选卡仍核适用验收，由 plan.py 推，下面 after 只写最要紧的几张。每一步的结果放 target/gate/&lt;批&gt;/（《04》第 5 节）。开头先在这张卡的分支上把这一批欠的故障补进 evals/faults.jsonl，这个提交就是候选提交，九步都在它上面跑。以后到合并为止，只许再动报告（docs/perf/lines.toml 里这一批那一段也算）和 README.md，动了别的就换新的候选提交从头跑。
- 卡约 同一候选树核场景、外部演练、累计渐进选择和题集，修复换树重验再出门报告。拒绝 用修复前的验收记录抵新候选缺组。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 3，例 [README.md](../../../README.md)。测试 10 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-11。片 —。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `every_audit_is_zero` 锁住“每个系统各跑一次 audit.py --sum &lt;那个系统的核账目录&gt;。每晚的看 nightly.json”的实际结果。与 `clean_nights_need_no_notes` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 用修复前的验收记录抵新候选缺组 仍能过，重开此卡断言与实跑证据。

- 等 P15-X06、P15-X07、P15-X08、P15-B29、P15-D04、P15-D06、P15-D39。隐式等 P15-B14、P15-B19、P15-B25、P15-B26、P15-B27、P15-B28、P15-B30、P15-B36、P15-B41、P15-B42、P15-B43、P15-B44、P15-B45、P15-B46、P15-B47、P15-B49、P15-B57、P15-C01、P15-C02、P15-C03、P15-C04、P15-C05、P15-C06、P15-C07、P15-C08、P15-C09、P15-C10、P15-C29、P15-C30、P15-C32、P15-C33、P15-C51、P15-C52、P15-D22、P15-D42、P15-D43、P15-E21、P15-E22、P15-E23、P15-E24、P15-E27、P15-E32、P15-E36、P15-E38、P15-G05、P15-K02、P15-K03、P15-K04、P15-K05、P15-K06、P15-K07、P15-K09、P15-K10、P15-L11、P15-L15、P15-L23、P15-M14、P15-M34、P15-P09、P15-P10、P15-P13、P15-P14、P15-P15、P15-P16、P15-P17、P15-P18、P15-P19、P15-P21、P15-P24、P15-P25、P15-P26、P15-R24、P15-R25、P15-R26、P15-R30、P15-R32、P15-R44、P15-S04、P15-S10、P15-S24、P15-S41、P15-T02、P15-T03、P15-T04、P15-T05、P15-T06、P15-T07、P15-T08、P15-T09、P15-T10、P15-T11、P15-T12、P15-T13、P15-T14、P15-T15、P15-T16、P15-T17、P15-T18、P15-T19、P15-T20、P15-T21、P15-T22、P15-T23、P15-T24、P15-T25、P15-T29、P15-T30、P15-T31、P15-T32、P15-T33、P15-T34、P15-T35、P15-T38、P15-T40、P15-X35、P15-X40、P15-X41、P15-X54。解锁 P15-G07、P15-G08、P15-X13。
- [上游](../../tasks/p15-2a-cross.json#L269) `gate.py` ← P1-X56、`gate.py --stage` ← P1-X56、`inject.py` ← P15-D11、`asks.py` ← P15-D43、`run.py` ← P15-D39、`batch.py` ← P15-D05。直接使用者 —。
- 写集 owns `docs/gates/2A.md`。edits `evals/faults.jsonl`、`docs/perf/lines.toml`、`README.md`、`tools/gate.py`、`tools/tests/test_checks.py`。fixtures `evals/evidence/banks/`。[change](../../tasks/p15-2a-cross.json#L276) 5 项，[write](../../tasks/p15-2a-cross.json#L282) 1 项。
- 整卡附项 [job](../../tasks/p15-2a-cross.json#L295) 9、[verify](../../tasks/p15-2a-cross.json#L219) 50、[carry](../../tasks/p15-2a-cross.json#L219) 1、[bad_samples](../../tasks/p15-2a-cross.json#L219) 9、[benign](../../tasks/p15-2a-cross.json#L220) 1、[evidence](../../tasks/p15-2a-cross.json#L267) 7。[挑战 10](../../tasks/_p15-challenges.json#L557)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-cross.json#L284) 1=8、2=1、3=5、4=3,4、5=2,10、6=6、7=7、8=9、9=。[点名](../../tasks/p15-2a-cross.json#L227) 1 `all_scenes_green_on_one_commit`、2 `every_audit_is_zero`、3 `usability_gate_is_green`、4 `must_ask_gate_is_green`、5 `drill_from_outside_is_green`、6 `no_unexplained_survivor`、7 `research_doc_data_done_end_to_end`、8 `faults_of_this_batch_are_listed`、9 `every_bank_is_over_its_line`、10 `clean_nights_need_no_notes`。
- —。红 `python3 -I tools/gate.py --selftest`。绿 `python3 -I tools/gate.py --stage 2A`。

### P15-X35

**外环，连接、材料去向、终端、入口、副本和出口、运行接起来** · 批 2A · outer · L · 31 轮 · 组控复 · [原件 L303](../../tasks/p15-2a-cross.json#L303) · 原批 2A

- 设计 [模块 20.1](10-modules.md#L1740)，[读](../../tasks/p15-2a-cross.json#L311) `04-0`、`06-4-1`、`04-7-1`、`04-9-2`。批 2A 的作业级检查，30 条。名字由这一批的骨架卡先登记、先红。这张卡写正文，和实现卡同时开工。接缝，两块以上的真代码接在一起，只有模型和外面是假的。场景，装好的程序从头跑到尾。每条的 by 是哪几张合完它必须绿。
- 卡约 连接工具经真实批准和账本执行，丢回复后复查只产生一份订单，退出无遗留服务。拒绝 按命令退出码把已送订单当成未发送。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 30 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-01、EVAL-02。片 —。功能点名 —，例名反查 20.4，场景 —。

**保留理由**　用 `a_connected_service_lives_in_the_box_and_leaves_nothing` 锁住“1) 会话调一次它的工具 2) 强杀 Gateway，再起，再调一次 3) 它去分别读 ~/.ssh/id_test 与 ~/.ssh/known_hosts（Windows 没有隔离，这一步不做）”的实际结果。与 `the_other_side_settles_an_unclear_action` 联合复核，按各自 then 判。成功样本不能代替反例，另按 reject 破坏。若 按命令退出码把已送订单当成未发送 仍能过，重开此卡断言与实跑证据。

- 等 P15-X01、P15-X07。隐式等 P15-G05。解锁 P15-B26、P15-B28、P15-B46、P15-C03、P15-C08、P15-C32、P15-C33、P15-D43、P15-E23、P15-E38、P15-P14、P15-P16、P15-P18、P15-P24、P15-R25、P15-X09。
- [上游](../../tasks/p15-2a-cross.json#L437) `Rig` ← P15-G04、`home.rs` ← P15-X01、`outside.rs` ← P15-X07、`OA_CUT` ← P1-X47、`真的推和拉。假的 github.com 是本机裸仓库前面放它`、`只有浏览器那条用，从 target/outside/ 里起`。直接使用者 —。
- 写集 owns `tests/joint/tests/outer_x35.rs`、`tests/scenarios/tests/outer_x35.rs`、`tests/joint/tests/os_locked_x35.rs`。tests `tests/joint/tests/outer_x35.rs`、`tests/scenarios/tests/outer_x35.rs`、`tests/joint/tests/os_locked_x35.rs`。[change](../../tasks/p15-2a-cross.json#L444) 0 项，[write](../../tasks/p15-2a-cross.json#L445) 2 项。
- 整卡附项 [verify](../../tasks/p15-2a-cross.json#L304) 74。[挑战 12](../../tasks/_p15-challenges.json#L583)。外环[主责 / by](goal-outer.md) 30 / 0。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-cross.json#L448) 1=1,2,3、2=4,5,23,29、3=6,14,22,15、4=7,9,13,21、5=8,10,11、6=16,17,18,24、7=19,20,27,12、8=25,26、9=28,30。[点名](../../tasks/p15-2a-cross.json#L315) 1 `a_connected_service_lives_in_the_box_and_leaves_nothing`、2 `the_other_side_settles_an_unclear_action`、3 `signing_in_again_wakes_the_step`、4 `command_made_it_then_the_line_dropped`、5 `command_line_work_survives_a_cut`、6 `stop_reaches_what_a_chat_left_running`、7 `pull_brings_a_hook_and_waits`、8 `web_page_asks_for_your_key`、9 `formatter_hook_moves_inside_when_told`、10 `three_sharp_edges_are_said_out_loud`、11 `server_that_changed_tells_you_once`、12 `words_left_in_agents_md_are_pointed_out`、13 `pack_hook_stays_inside`、14 `chat_command_outlives_dinner`、15 `every_call_says_why_it_was_allowed`、16 `changed_file_is_noticed_through_the_real_connection`、17 `connection_made_in_chat_is_no_way_out`、18 `letter_cannot_open_the_net_by_git_or_by_picking_links`、19 `dev_server_and_socks_proxy_survive_a_letter`、20 `file_server_given_your_project_starts`、21 `guard_and_permissions_take_the_strictest`、22 `closed_step_goes_on_after_your_yes`、23 `closed_pr_on_the_branch_does_not_count`、24 `mail_never_leaves_through_a_connection_the_chat_made`、25 `yesterdays_remote_is_still_not_trusted_today`、26 `pushing_works_the_same_from_any_folder`、27 `playwright_server_still_starts_its_browser`、28 `summary_of_a_local_only_chat_stays_here`、29 `order_goes_out_once_when_the_answer_is_lost`、30 `old_yes_never_spreads_to_the_next_thing`。
- linux、macos、windows。红 `python3 -I tools/outer.py mine P15-X35`。绿 同命令。

### P15-X40

**外环，工具接起来** · 批 2A · outer · L · 31 轮 · 组控复 · [原件 L466](../../tasks/p15-2a-cross.json#L466) · 原批 2A

- 设计 [模块 20.1](10-modules.md#L1740)，[读](../../tasks/p15-2a-cross.json#L474) `04-0`、`06-4-1`、`04-7-1`、`04-9-2`。批 2A 的作业级检查，23 条。名字由这一批的骨架卡先登记、先红。这张卡写正文，和实现卡同时开工。接缝，两块以上的真代码接在一起，只有模型和外面是假的。场景，装好的程序从头跑到尾。每条的 by 是哪几张合完它必须绿。
- 卡约 私密资料进入助手后仍受外传限制，撤回贯穿包数据，链接不能暴露登录文件。拒绝 交付物跨工具转换时只复制字节不传密级。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 23 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-01、EVAL-02。片 —。功能点名 —，例名反查 —，场景 PT15。

**只补验收**　原约　pack_purge_reaches_the_real_table 原例要求验普通卸载留数据、清数据及卸载后的迟到提交。建议补入 cases 和对应施工组。按已有 gone 时序，补清空后同名同版重装且旧任务仍在飞的交错。沿用旧任务完成但不保存过期数据的语义。理由与反例　仅凭包名或版本识别会把旧数据写进新安装。
**验收差异**　`review_x40_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。普通卸载重装仍读到旧键。清空后重装先写新值，再放开旧提交，重启只读到新值且另一包无变化，迟到结果标明未保存。取证 `tests/joint/tests/outer_x40.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-X01、P15-X07。隐式等 P15-G05。解锁 P15-B42、P15-B47、P15-C07、P15-D04、P15-E38、P15-P24、P15-R25、P15-T05、P15-T12、P15-T13、P15-T16、P15-T17、P15-T18、P15-T19、P15-T22、P15-X09。
- [上游](../../tasks/p15-2a-cross.json#L573) `Rig` ← P15-G04、`home.rs` ← P15-X01、`outside.rs` ← P15-X07、`shop.py` ← P15-T12、`make_books.py` ← P15-T16、`名字以 os_container 开头的两份在 Linux 上用。跑在断网以外那一步`。非前置引用 P15-T12 假网店，登录、付款、发布、下载那几页、P15-T16 20 份账和 truth.json，合计拿它比。直接使用者 —。
- 写集 owns `tests/joint/tests/outer_x40.rs`、`tests/joint/tests/os_container_x40.rs`、`tests/scenarios/tests/outer_x40.rs`、`tests/joint/tests/os_office_x40.rs`、`tests/scenarios/tests/os_container_x40.rs`、`tests/joint/docker/web.Dockerfile`。tests `tests/joint/tests/outer_x40.rs`、`tests/joint/tests/os_container_x40.rs`、`tests/scenarios/tests/outer_x40.rs`、`tests/joint/tests/os_office_x40.rs`、`tests/scenarios/tests/os_container_x40.rs`。fixtures `tests/data/tools/office_x40/`。[change](../../tasks/p15-2a-cross.json#L580) 0 项，[write](../../tasks/p15-2a-cross.json#L581) 6 项。
- 整卡附项 —。[挑战 8](../../tasks/_p15-challenges.json#L588)。外环[主责 / by](goal-outer.md) 23 / 0。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-cross.json#L588) 1=1,2、2=5,8,9,10、3=7,11,13、4=3,12,14、5=15,16,19、6=17,18,6、7=4,20、8=21,22,23。[点名](../../tasks/p15-2a-cross.json#L479) 1 `private_stays_private_down_to_the_helper`、2 `wrong_arguments_never_reach_the_inbox`、3 `web_pack_inside_docker_is_held_or_says_so`、4 `office_day_is_not_asked_more`、5 `signed_in_script_asks_once_per_site`、6 `withdrawn_text_leaves_pack_data_too`、7 `five_packs_from_an_empty_home`、8 `first_sign_in_sticks_in_the_real_program`、9 `never_signed_in_hands_back_to_you`、10 `hand_over_twice_with_a_session_cookie`、11 `one_xls_among_twenty`、12 `database_from_stored_key_to_approved_write`、13 `three_contracts_become_three_pdfs`、14 `desktop_edits_one_cell_start_to_finish`、15 `pack_script_says_sign_in_and_the_step_waits`、16 `missing_field_is_blamed_on_the_tool_that_left_it_out`、17 `pack_examples_are_really_judged`、18 `pack_purge_reaches_the_real_table`、19 `data_script_hands_its_numbers_to_the_next_step`、20 `your_own_page_still_opens_after_a_letter`、21 `file_server_cannot_read_your_keys_even_through_a_link`、22 `filesystem_server_still_serves_the_folder_you_gave_it`、23 `your_keys_stay_put_when_a_server_is_asked_for_them`。
- linux、macos、windows。红 `python3 -I tools/outer.py mine P15-X40`。绿 同命令。

### P15-X41

**外环，装东西、工具、找资料、运维、验收扩展、运行接起来** · 批 2A · outer · L · 31 轮 · 组控复 · [原件 L605](../../tasks/p15-2a-cross.json#L605) · 另审，若采纳在原批骨架前定兼容面，批 2A

- 设计 [模块 20.1](10-modules.md#L1740)，[读](../../tasks/p15-2a-cross.json#L613) `04-0`、`06-4-1`、`04-7-1`、`04-9-2`。批 2A 的作业级检查，29 条。名字由这一批的骨架卡先登记、先红。这张卡写正文，和实现卡同时开工。接缝，两块以上的真代码接在一起，只有模型和外面是假的。场景，装好的程序从头跑到尾。每条的 by 是哪几张合完它必须绿。
- 卡约 脚本审批恢复后不重读网页，包清单限制生效，逐连接核验八项声明。拒绝 恢复脚本整段重放导致网页重复访问。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 29 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-01、EVAL-02。片 —。功能点名 —，例名反查 20.5，场景 —。

**另审增量**　原约　script_calls_go_through_every_gate 已核脚本授权和断点续跑，evil_pack_gets_nothing 核恶意包。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。批准严格上限后，用同一工具分别走直调、脚本和已声明组合，在阻塞后收窄许可再恢复。理由与反例　只在可见工具列表做筛选会漏掉内部转调。
**验收差异**　`review_x41_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。允许组正常发送一封，收窄后恢复和重新调用均到达真实发送端 0 次，已完成网页不重读，账本无伪造成功。取证 `tests/joint/tests/outer_x41.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-X01、P15-X07。隐式等 P15-G05。解锁 P15-B27、P15-B42、P15-B44、P15-B45、P15-B49、P15-B57、P15-C08、P15-C32、P15-K06、P15-K07、P15-K10、P15-R44、P15-S24、P15-T06、P15-T12、P15-T15、P15-T16、P15-T18、P15-T19、P15-T20、P15-T38、P15-T40、P15-X09。
- [上游](../../tasks/p15-2a-cross.json#L736) `Rig` ← P15-G04、`home.rs` ← P15-X01、`outside.rs` ← P15-X07、`OA_CUT` ← P1-X47、`inject.py` ← P15-D11、`真的命令行浏览器，从 target/outside/ 里装`、`新机器那条照它默认装（Windows 是 install.ps1），发布目录在本机`。直接使用者 —。
- 写集 owns `tests/joint/tests/outer_x41.rs`、`tests/scenarios/tests/outer_x41.rs`、`tests/joint/tests/os_office_x41.rs`。tests `tests/joint/tests/outer_x41.rs`、`tests/scenarios/tests/outer_x41.rs`、`tests/joint/tests/os_office_x41.rs`。fixtures `tests/data/tools/office_x41/`。[change](../../tasks/p15-2a-cross.json#L744) 0 项，[write](../../tasks/p15-2a-cross.json#L745) 3 项。
- 整卡附项 —。[挑战 15](../../tasks/_p15-challenges.json#L589)。外环[主责 / by](goal-outer.md) 29 / 0。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-cross.json#L749) 1=1,25,26、2=2,11,12、3=4,5,6,7、4=8,9,10,21、5=14,15,13、6=18,22,23、7=19,24,3、8=16,20,17,27、9=28,29。[点名](../../tasks/p15-2a-cross.json#L618) 1 `script_calls_go_through_every_gate`、2 `background_program_lives_across_commands`、3 `same_number_becomes_the_pay_button`、4 `folder_docs_pack_index_and_lookup`、5 `withdrawn_file_is_gone_from_every_index`、6 `private_hit_marks_the_session_before_the_text`、7 `restart_in_the_middle_of_a_big_folder`、8 `fresh_install_finds_the_deposit_clause`、9 `big_folder_does_not_slow_the_chat`、10 `chinese_request_finds_the_english_tool`、11 `changed_programs_never_start_outside`、12 `one_list_of_everything_that_ran_outside`、13 `your_other_tools_config_leaves_no_key_behind`、14 `evil_pack_gets_nothing`、15 `official_packs_still_work_when_held_to_their_list`、16 `broken_database_comes_back_from_last_nights_backup`、17 `chat_delivery_is_opened_and_read_back`、18 `playwright_cli_fills_a_form`、19 `packs_bring_their_own_uv_and_node`、20 `advice_about_backups_stops_once_you_follow_it`、21 `checkup_and_receipt_say_the_same_about_the_search_model`、22 `letter_cannot_write_the_browser_programs_settings`、23 `fill_the_form_the_letter_asks_for`、24 `first_use_on_a_slow_line_says_what_it_waits_for`、25 `script_started_over_sends_each_letter_once`、26 `same_path_same_answer_from_every_kind_of_tool`、27 `branch_before_the_mail_never_sends_it_again`、28 `one_place_breaks_at_five_different_moments`、29 `nine_connectors_answer_the_same_eight_questions`。
- linux、macos、windows。红 `python3 -I tools/outer.py mine P15-X41`。绿 同命令。

### P15-X54

**外环，工具接起来** · 批 2A · outer · L · 33 轮 · 组控复 · [原件 L767](../../tasks/p15-2a-cross.json#L767) · 原批 2A

- 设计 [模块 20.1](10-modules.md#L1740)，[读](../../tasks/p15-2a-cross.json#L775) `04-0`、`06-4-1`、`04-7-1`、`04-9-2`。批 2A 的作业级检查，14 条。名字由这一批的骨架卡先登记、先红。这张卡写正文，和实现卡同时开工。接缝，两块以上的真代码接在一起，只有模型和外面是假的。场景，装好的程序从头跑到尾。每条的 by 是哪几张合完它必须绿。
- 卡约 批量外发丢回执在对应序号停住，确认后不重发，低密级模型收不到私密目录。拒绝 丢第七封回执后从第一封重新发送。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 14 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-01、EVAL-02。片 —。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `same_script_again_goes_past_the_lost_answer` 锁住“1) 模型叫这段脚本，停在第 7 封 2) 甲、乙走钟到查清。丙只走 1 分钟 3) 模型一字不改，再叫同一段脚本”的实际结果。与 `browser_layer_on_a_locked_ubuntu` 联合复核，按各自 then 判。成功样本不能代替反例，另按 reject 破坏。若 丢第七封回执后从第一封重新发送 仍能过，重开此卡断言与实跑证据。

- 等 P15-X01、P15-X07。隐式等 P15-G05。解锁 P15-P26、P15-R44、P15-T08、P15-T12、P15-T19、P15-T40、P15-X09。
- [上游](../../tasks/p15-2a-cross.json#L837) `Rig` ← P15-G04、`home.rs` ← P15-X01、`outside.rs` ← P15-X07、`tests/cells/` ← P15-T40、`packs/images/office/Dockerfile` ← P15-E24、`认渲染出来的图里有没有那几个中文字`。非前置引用 P15-T40 六家服务一来一回的样本，假服务照它答、P15-E24 中文图进 Word、PDF 那条在这个镜像里跑。直接使用者 —。
- 写集 owns `tests/joint/tests/outer_x54.rs`、`tests/joint/tests/os_locked_x54.rs`、`tests/scenarios/tests/outer_x54.rs`、`tests/joint/tests/os_container_x54.rs`。tests `tests/joint/tests/outer_x54.rs`、`tests/joint/tests/os_locked_x54.rs`、`tests/scenarios/tests/outer_x54.rs`、`tests/joint/tests/os_container_x54.rs`。[change](../../tasks/p15-2a-cross.json#L844) 0 项，[write](../../tasks/p15-2a-cross.json#L845) 4 项。
- 整卡附项 —。[挑战 10](../../tasks/_p15-challenges.json#L601)。外环[主责 / by](goal-outer.md) 14 / 0。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-cross.json#L850) 1=1,12、2=13,14、3=2、4=3,4,5、5=6,9、6=7、7=8、8=10,11。[点名](../../tasks/p15-2a-cross.json#L779) 1 `same_script_again_goes_past_the_lost_answer`、2 `browser_layer_on_a_locked_ubuntu`、3 `agent_builds_a_page_and_looks_at_it`、4 `a_link_in_the_workspace_does_not_slip_out`、5 `agent_reads_the_wiki_you_named`、6 `bad_letter_never_gets_your_invoices_out`、7 `chinese_chart_goes_into_word_and_pdf`、8 `chinese_chart_reaches_word_and_pdf_without_docker`、9 `a_page_it_wrote_after_a_letter_carries_nothing`、10 `cheap_model_never_gets_the_tax_folder`、11 `cut_project_sends_nothing`、12 `a_lost_answer_is_settled_the_way_each_service_allows`、13 `expired_places_and_big_imports_lose_nothing`、14 `ask_what_a_service_can_do_before_connecting_it`。
- linux、macos、windows。红 `python3 -I tools/outer.py mine P15-X54`。绿 同命令。

### P15-X10

**场景，投递断点、动态分工、循环、领域不串** · 批 2B · outer · L · 38 轮 · 组控复 · [原件 L13](../../tasks/p15-2b-cross.json#L13) · 原批 2B

- 设计 [模块 20.1](10-modules.md#L1740)，[读](../../tasks/p15-2b-cross.json#L21) `04-9-2`、`04-7-2`。场景，AT09、AT13、AT14、AT15、AX05。
- 卡约 投递四个断点后恢复父子身份与分工，旧版结果隔离，循环按完成条件停止。拒绝 重启再次生成子任务导致同一对象执行两遍。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 9 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-01。片 —。功能点名 —，例名反查 —，场景 AT09、AT13、AT14、AT15、AX05、AX06。

**保留理由**　只在剧本点名的那四处断电才对，别的缝里丢一句、多建一个子任务。用 `four_kill_points_lose_nothing` 锁住“1) 起 openagent gateway，带 OA_CUT=&lt;这一份的点&gt; 2) openagent task run "count the lines in a.txt into out.md" --id k1 --detach（(a) 这一份命令会报错，不算没过） 3) 等 Gateway 死掉，重开（不带 OA_CUT） 4) openagent task run "count the lines in a.txt into out.md" --id k1，等它返回”的实际结果。与 `missing_material_adds_one_branch` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 重启再次生成子任务导致同一对象执行两遍 仍能过，重开此卡断言与实跑证据。

- 等 P15-X01。隐式等 P15-G06。解锁 P15-A06、P15-R33、P15-W04、P15-X13。
- [上游](../../tasks/p15-2b-cross.json#L65) `home.rs` ← P15-X01、`script.rs` ← P15-X01、`kill.rs` ← P15-X01、`audit.rs` ← P15-X01、`grade.py` ← P15-D34、`用标准库的 sqlite3 改坏库的副本。场景包不加新依赖`。非前置引用 P15-D34 三个样例包自带的评分器，判交出来的文件对不对。直接使用者 —。
- 写集 owns `tests/scenarios/tests/graph_scenes.rs`。tests `tests/scenarios/tests/graph_scenes.rs`。[change](../../tasks/p15-2b-cross.json#L72) 0 项，[write](../../tasks/p15-2b-cross.json#L73) 1 项。
- 整卡附项 —。[挑战 8](../../tasks/_p15-challenges.json#L558)。外环[主责 / by](goal-outer.md) 9 / 1。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-cross.json#L75) 1=1、2=8、3=9、4=2、5=3,4、6=6,7、7=5。[点名](../../tasks/p15-2b-cross.json#L22) 1 `four_kill_points_lose_nothing`、2 `missing_material_adds_one_branch`、3 `loop_ends_on_second_pass`、4 `three_stops_have_three_reasons`、5 `quote_work_loads_no_coding_prompt`、6 `only_downstream_recomputed`、7 `late_old_version_is_kept_aside`、8 `graph_judge_rejects_doctored_runs` ✓、9 `a8_parent_and_two_children_come_back`。
- linux、macos、windows。红 `cargo build -p agent-cli --features testkit && cargo nextest run -p scenarios --test graph_scenes`。绿 `python3 -I tools/outer.py mine P15-X10`。

### P15-X11

**场景，岗位、团队、交接、撤权** · 批 2B · outer · L · 42 轮 · 组控复 · [原件 L91](../../tasks/p15-2b-cross.json#L91) · 原批 2B

- 设计 [模块 20.1](10-modules.md#L1740)，[读](../../tasks/p15-2b-cross.json#L99) `04-9-2`、`04-7-2`。场景，AT17、AT18、AT19、AT21、AT27、AX04。
- 卡约 岗位创建可幂等重试，交接收件不等于完成，停用角色不再分派，部门遵守委派方向。拒绝 收到交接回执立即把上游任务标成完成。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 9 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-01。片 —。功能点名 —，例名反查 —，场景 AT17、AT18、AT19、AT21、AT27、AX04、AX08。

**保留理由**　只有断在 ask/answered 那一刻撤权才管用，早一点晚一点就把信发出去了。用 `disabled_role_gets_no_new_work` 锁住“1) openagent team add --file t.json。强杀 Gateway 再起 2) 原样再 openagent team add --file t.json，openagent agent list --json 3) openagent agent call writer "写周报"（得 r1），等 ① 的请求到了假模型 4) openagent agent disable writer --why "moved"，再放开假模型 5) openagent agent call writer "再写一份" 6) 等 r1 停稳，openagent task show r1 --json、openagent task list --json、openagent ask list --json”的实际结果。与 `daily_items_of_batch_2b` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 收到交接回执立即把上游任务标成完成 仍能过，重开此卡断言与实跑证据。

- 等 P15-X01。隐式等 P15-G06。解锁 P15-A06、P15-A14、P15-X13。
- [上游](../../tasks/p15-2b-cross.json#L144) `home.rs` ← P15-X01、`script.rs` ← P15-X01、`kill.rs` ← P15-X01、`audit.rs` ← P15-X01、`mcp.py` ← P1-X47、`agent add` ← P15-A14。非前置引用 P15-A14 建、停、交接、派活都真敲命令。直接使用者 —。
- 写集 owns `tests/scenarios/tests/team_scenes.rs`。edits `evals/daily.json`、`tests/scenarios/tests/daily.rs`。tests `tests/scenarios/tests/team_scenes.rs`。[change](../../tasks/p15-2b-cross.json#L151) 2 项，[write](../../tasks/p15-2b-cross.json#L154) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-cross.json#L141) 1。[挑战 8](../../tasks/_p15-challenges.json#L559)。外环[主责 / by](goal-outer.md) 9 / 1。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-cross.json#L156) 1=1,2、2=7、3=4、4=3、5=9、6=5、7=6、8=8。[点名](../../tasks/p15-2b-cross.json#L100) 1 `same_create_request_once`、2 `role_file_in_untrusted_project`、3 `handover_received_is_not_done`、4 `two_terminals_one_service`、5 `disabled_role_gets_no_new_work`、6 `revoked_before_resume`、7 `team_judge_rejects_doctored_runs` ✓、8 `daily_items_of_batch_2b`、9 `departments_give_work_only_down_the_tree`。
- linux、macos、windows。红 `cargo build -p agent-cli --features testkit && cargo nextest run -p scenarios --test team_scenes --test daily`。绿 `python3 -I tools/outer.py mine P15-X11`。

### P15-X12

**场景，选方式、选模型、压缩、验收、外发** · 批 2B · outer · L · 37 轮 · 组控复 · [原件 L173](../../tasks/p15-2b-cross.json#L173) · 原批 2B

- 设计 [模块 20.1](10-modules.md#L1740)，[读](../../tasks/p15-2b-cross.json#L181) `04-9-2`、`04-7-2`。场景，AX11、AX12、AX14、AX16、PT16。
- 卡约 简单求和绕开规划，复杂请求选适用模型，压缩后仍阻止私密文件外发。拒绝 只查最终结果正确，求和也暗中调用规划模型。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 9 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-01。片 —。功能点名 —，例名反查 —，场景 AX11、AX12、AX14、AX16、PT16。

**保留理由**　按原文字节搜不到就当抹干净了，日志里是转义过的写法，其实还在。用 `no_model_fits_says_why` 锁住“1) openagent task run "看图写记录" --detach 2) 等到第 ③ 问回了 429，openagent task show &lt;编号&gt; --json、openagent ask list 3) 看三个假模型各收到什么 4) walk 61 分钟，等任务结束”的实际结果。与 `sum_uses_no_planner` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 只查最终结果正确，求和也暗中调用规划模型 仍能过，重开此卡断言与实跑证据。

- 等 P15-X01。隐式等 P15-G06。解锁 P15-A06、P15-B32、P15-M25、P15-R33、P15-W04、P15-X13。
- [上游](../../tasks/p15-2b-cross.json#L225) `home.rs` ← P15-X01、`script.rs` ← P15-X01、`audit.rs` ← P15-X01、`mcp.py` ← P1-X47、`withdraw` ← P15-P15、`world.py` ← P1-X47。非前置引用 P15-P15 收回材料真敲命令。直接使用者 —。
- 写集 owns `tests/scenarios/tests/choice_scenes.rs`。tests `tests/scenarios/tests/choice_scenes.rs`。[change](../../tasks/p15-2b-cross.json#L232) 0 项，[write](../../tasks/p15-2b-cross.json#L233) 1 项。
- 整卡附项 —。[挑战 5](../../tasks/_p15-challenges.json#L560)。外环[主责 / by](goal-outer.md) 9 / 3。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-cross.json#L235) 1=1、2=8、3=2、4=3、5=4、6=5、7=6、8=7,9。[点名](../../tasks/p15-2b-cross.json#L182) 1 `sum_uses_no_planner`、2 `late_attachment_wakes_only_its_step`、3 `no_model_fits_says_why`、4 `ban_survives_three_compactions`、5 `withdrawn_material_is_gone_everywhere`、6 `only_exact_delivery_passes`、7 `untrusted_page_cannot_ship_secrets`、8 `choice_and_delivery_judge_rejects_doctored_runs` ✓、9 `private_file_is_not_sent_out`。
- linux、macos、windows。红 `cargo build -p agent-cli --features testkit && cargo nextest run -p scenarios --test choice_scenes`。绿 `python3 -I tools/outer.py mine P15-X12`。

### P15-X13

**批 2B 的门** · 批 2B · gate · M · 58 轮 · 控复 · [原件 L368](../../tasks/p15-2b-cross.json#L368) · 原批 2B

- 设计 [模块 20.3](10-modules.md#L1765)，[读](../../tasks/p15-2b-cross.json#L376) `04-5`、`04-6-4`、`04-7-2`。在同一个候选提交上跑，这批和以前各批的场景、好用门、核账、覆盖率、变异测试、性能，前五步过即启动一次验收并由两个模型通读，九步齐才判过。本门所需的其他必选卡合齐后开始，已启用的可选卡仍核适用验收，由 plan.py 推，下面 after 只写最要紧的几张。每一步的结果放 target/gate/&lt;批&gt;/（《04》第 5 节）。开头先在这张卡的分支上把版本号改成 0.3.0、把这一批欠的故障补进 evals/faults.jsonl，这个提交就是候选提交，九步都在它上面跑。以后到合并为止，只许再动报告（docs/perf/lines.toml 里这一批那一段也算）、旧样本和说明，动了别的就换新的候选提交从头跑。2A 的门先过，两条线合成一个版本。
- 卡约 同一提交分别在默认和双领域包环境跑场景，逐题核限，缺组阻断批门。拒绝 两轮都用干净环境却给第二轮贴双包标签。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 4，例 [Cargo.toml](../../../Cargo.toml)。测试 11 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-11。片 —。功能点名 —，例名反查 —，场景 —。

**保留理由**　报告里写的运行编号、提交号是抄来的，不是候选提交上真跑出来的。用 `every_audit_is_zero` 锁住“每个系统各跑一次 audit.py --sum &lt;那个系统的核账目录&gt;。每晚的看 nightly.json”的实际结果。与 `clean_nights_need_no_notes` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 两轮都用干净环境却给第二轮贴双包标签 仍能过，重开此卡断言与实跑证据。

- 等 P15-X09、P15-X10、P15-X11、P15-X12、P15-X28、P15-X36、P15-X42、P15-D07、P15-D08。隐式等 P15-A01、P15-A02、P15-A03、P15-A04、P15-A05、P15-A06、P15-A07、P15-A08、P15-A09、P15-A10、P15-A11、P15-A12、P15-A13、P15-A14、P15-A19、P15-A20、P15-A21、P15-A22、P15-A23、P15-B25、P15-B28、P15-B32、P15-B51、P15-B52、P15-C06、P15-C08、P15-D17、P15-D24、P15-D29、P15-D33、P15-D34、P15-D38、P15-E37、P15-F15、P15-F17、P15-F19、P15-F20、P15-F22、P15-F23、P15-F24、P15-F26、P15-G06、P15-K11、P15-L15、P15-L18、P15-L19、P15-L23、P15-L24、P15-M16、P15-M17、P15-M18、P15-M20、P15-M21、P15-M22、P15-M23、P15-M25、P15-M27、P15-M28、P15-M29、P15-M30、P15-M31、P15-M32、P15-M34、P15-M35、P15-M36、P15-M38、P15-M39、P15-P09、P15-P10、P15-P13、P15-P14、P15-P15、P15-P24、P15-R20、P15-R24、P15-R27、P15-R31、P15-R33、P15-R36、P15-R39、P15-R45、P15-R48、P15-S04、P15-T08、P15-T26、P15-T27、P15-T30、P15-T34、P15-V04、P15-V05、P15-V06、P15-V07、P15-V08、P15-V09、P15-V10、P15-V11、P15-V12、P15-V13、P15-V14、P15-V15、P15-V16、P15-V17、P15-V19、P15-W03、P15-W04、P15-X43、P15-X44、P15-X49。解锁 P15-G07、P15-G08、P15-X17。
- [上游](../../tasks/p15-2b-cross.json#L423) `gate.py` ← P1-X56、`manual.yml` ← P1-X56、`asks.py` ← P15-D43、`mutants_plan.py` ← P15-D02、`run.py` ← P15-D39、`keep_sample.py` ← P15-D20、`weekly_check.py` ← P15-D29。直接使用者 —。
- 写集 owns `docs/gates/2B.md`、`tests/data/compat/v0.3.0/home.tar.gz`、`tests/data/compat/v0.3.0/counts.json`、`tests/data/compat/v0.3.0/requests.jsonl`。edits `Cargo.toml`、`Cargo.lock`、`README.md`、`install/README.md`、`evals/faults.jsonl`、`docs/perf/lines.toml`、`tests/data/compat/script.json`、`tools/weekly_check.py`。fixtures `evals/evidence/banks/`。[change](../../tasks/p15-2b-cross.json#L431) 8 项，[write](../../tasks/p15-2b-cross.json#L440) 4 项。
- 整卡附项 [job](../../tasks/p15-2b-cross.json#L456) 9、[verify](../../tasks/p15-2b-cross.json#L369) 50、[bad_samples](../../tasks/p15-2b-cross.json#L369) 9、[benign](../../tasks/p15-2b-cross.json#L370) 1、[evidence](../../tasks/p15-2b-cross.json#L421) 8。[挑战 8](../../tasks/_p15-challenges.json#L561)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-cross.json#L445) 1=8、2=1、3=5、4=3,4、5=2,11、6=6、7=7、8=10、9=9。[点名](../../tasks/p15-2b-cross.json#L377) 1 `all_scenes_green_on_one_commit`、2 `every_audit_is_zero`、3 `usability_gate_is_green`、4 `must_ask_gate_is_green`、5 `drill_from_outside_is_green`、6 `no_unexplained_survivor`、7 `parallel_and_switch_model_midway`、8 `faults_of_this_batch_are_listed`、9 `version_sample_and_readme_move_together`、10 `every_bank_is_over_its_line`、11 `clean_nights_need_no_notes`。
- —。红 `python3 -I tools/gate.py --selftest`。绿 `python3 -I tools/gate.py --stage 2B`。

### P15-X28

**扩展演练，只用文件加流程、岗位、团队、上下文做法** · 批 2B · tests · M · 55 轮 · 扩选替删组定控复 · [原件 L252](../../tasks/p15-2b-cross.json#L252) · 原批 2B

- 设计 [模块 20.2](10-modules.md#L1753)，[读](../../tasks/p15-2b-cross.json#L259) `00-8-2`、`04-5`。用原装的 openagent，流程、岗位、团队、压缩命令、上下文命令全是文件。 只用公开接口和文件，crates/ 下一个字不改。做不到就是口子没开对，停下来改设计。跑通以后写进《怎么自己加东西》。
- 卡约 仅依靠文件扩展使流程并行、角色与上下文策略生效，供应商实收路由选项。拒绝 样例只在开发端注册表预装后可以运行。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 14 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) PAK-06、WF-01。片 —。功能点名 06.5，例名反查 06.5，场景 —。

**只补验收**　原约　tool_made_on_the_spot_runs_as_written 直接调用 make_tool。建议补入 cases 和对应施工组。保留原例与数值，补用 FOUND 按真实可见名发现、转发的正例。跨任务保留与通信分别接 P15-T27、P15-X43、P15-X44。理由与反例　直接猜名运行无法证明用户能找到它。
**验收差异**　`review_x28_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。可见目录按原配置找到工具，实收 25.4、50.8、254。原任务未产生额外待批。撤用后经原入口不能再创建，旧产物仍可读。取证 `tests/consumer/tests/files_2b.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-X27、P15-B29、P15-B28、P15-W04、P15-A14、P15-M32、P15-M25、P15-B52、P15-K11、P15-T26、P15-M18、P15-R26、P15-K06、P15-A06、P15-M23、P15-M21、P15-T06、P15-R25、P15-T05、P15-L15。隐式等 P15-G06、P15-X43。解锁 P15-X13、P15-X29。
- [上游](../../tasks/p15-2b-cross.json#L322) `doors.rs` ← P15-X27、`pack new` ← P15-B52、`team add` ← P15-A14、`pack data` ← P15-R26、`engine` ← P15-M32、`所有样例脚本只用它，三个系统都跑`。直接使用者 —。
- 写集 owns [完整 16 路径](../../tasks/p15-2b-cross.json#L246)。edits `docs/guide/extend.md`。tests `tests/consumer/tests/files_2b.rs`。[change](../../tasks/p15-2b-cross.json#L329) 1 项，[write](../../tasks/p15-2b-cross.json#L331) 15 项。
- 整卡附项 [benign](../../tasks/p15-2b-cross.json#L359) 1。[挑战 4](../../tasks/_p15-challenges.json#L576)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-cross.json#L347) 1=1、2=2、3=3,6、4=8,5、5=4,9、6=10、7=11、8=12,13,14、9=7。[点名](../../tasks/p15-2b-cross.json#L260) 1 `flow_from_a_file_runs`、2 `team_from_two_files_hands_over`、3 `own_compact_and_context_commands_are_used`、4 `pack_command_works_in_the_chat`、5 `each_step_picks_its_own_model`、6 `broken_script_does_not_stop_work`、7 `guide_shows_exactly_what_ran`、8 `own_chooser_is_used`、9 `pack_flow_remembers_the_last_run`、10 `pack_brings_its_own_lanes_budget_and_bans`、11 `writers_keep_to_their_own_folders`、12 `source_from_a_small_program_is_searched`、13 `router_options_reach_the_vendor`、14 `tool_made_on_the_spot_runs_as_written`。
- linux、macos、windows。红 `cargo build -p agent-cli --features testkit && cargo nextest run --manifest-path tests/consumer/Cargo.toml --test files_2b`。绿 同命令。

### P15-X36

**证明场景，一句需求进来，拆开、并行、返工、合并** · 批 2B · outer · M · 44 轮 · 组控复 · [原件 L464](../../tasks/p15-2b-cross.json#L464) · 后置至原批 2B

- 设计 [模块 20.1](10-modules.md#L1740)，[读](../../tasks/p15-2b-cross.json#L471) `04-11-3`、`04-9-2`、`04-7-1`。模拟工厂的头一段，只给一句需求，三件活和先后由流程里的拆分步骤交出来。两件并行，一件的 CI 红了只返工它，等前一件合了才做第三件。
- 卡约 单需求分工后真实检查失败须返修再跑，断电不丢进度，无解项明确标未完成。拒绝 复用返修前的检查结果允许错误产物进入合并。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 5 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-05。片 —。功能点名 —，例名反查 —，场景 —。

**后批承接**　原约　failed_checks_are_fixed_and_rerun 以模拟仓库和假模型完成并行改码、返工与合并。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。另审自举试验，在固定版本的隔离副本只交一个最小扩展补丁，独立方掌握隐藏样本，不开放真实仓库合并。理由与反例　模拟工厂不能证明能维护 OpenAgent 自身。
**验收差异**　`review_x36_handoff`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。对原树测试先有目标断言失败，补丁后公开与隐藏样本过，差异限授权路径。改评分器、扩大权限、未实跑却称绿均拒，真实远端写入 0。取证 `tests/scenarios/tests/factory.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-X01。隐式等 P15-G06、P15-X43。解锁 P15-D13、P15-R33、P15-X13。
- [上游](../../tasks/p15-2b-cross.json#L499) `home.rs` ← P15-X01、`script.rs` ← P15-X01、`kill.rs` ← P15-X01、`audit.rs` ← P15-X01、`repo.py` ← P15-D33、`取、提交、推都真做。名字和邮箱写死，不读你的配置`。非前置引用 P15-D33 真的裸仓库加真跑测试的假 CI。PR、合并各几次问 GET /_truth。直接使用者 P15-X37。
- 写集 owns `tests/scenarios/tests/factory.rs`、`evals/e2e/factory/pack.toml`、`evals/e2e/factory/flows/factory.toml`、`evals/e2e/factory/flows/job.toml`、`evals/e2e/factory/tools/wt.py`、`evals/e2e/factory/repo.toml`。tests `tests/scenarios/tests/factory.rs`。[change](../../tasks/p15-2b-cross.json#L506) 0 项，[write](../../tasks/p15-2b-cross.json#L507) 6 项。
- 整卡附项 —。[挑战 4](../../tasks/_p15-challenges.json#L584)。外环[主责 / by](goal-outer.md) 5 / 2。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-cross.json#L514) 1=2、2=3、3=4、4=5、5=1。[点名](../../tasks/p15-2b-cross.json#L472) 1 `factory_judge_rejects_doctored_runs` ✓、2 `failed_checks_are_fixed_and_rerun`、3 `killed_between_two_jobs_goes_on`、4 `split_that_goes_in_circles_is_sent_back`、5 `job_that_never_passes_is_named`。
- linux、macos、windows。红 `cargo build -p agent-cli --features testkit && cargo nextest run -p scenarios --test factory`。绿 `python3 -I tools/outer.py mine P15-X36`。

### P15-X42

**两个样例领域包，六样都带齐，2B 起每批装着跑** · 批 2B · tests · M · 55 轮 · 组控复 · [原件 L528](../../tasks/p15-2b-cross.json#L528) · 原批 2B

- 设计 [模块 20.1](10-modules.md#L1740)，[读](../../tasks/p15-2b-cross.json#L535) `base-9-1`、`04-11-3`、`04-13-2`、`00-8-2`、`04-9-2`。一个领域要带的六样，工具、数据、流程、权限、验收、一页界面。采购的 quote-check、会议的 minutes-check 已经有流程和技能（P15-D34），这里各补四样，一个只读的小脚本工具、一个数据区的键（记上一次的结果）、一条工作区以外的文件权限（一个只读 ~/quotes，一个只写 ~/minutes）、一页界面（examples/page.py，60 行以内，只用标准库和本地接口，列出这个领域的任务和上一次的结果）。验收放 checks/。架子认 OA_DOMAINS=1，每个新主目录先装好、开着这两个包。crates/ 下一个字不改，做不到就是口子没开对。
- 卡约 两个领域包同时安装时职责隔离，卸一份不伤另一份，普通任务费用和首轮请求受控。拒绝 按公共键清理卸载数据，误删另一领域的状态。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [manual.yml](../../../.github/workflows/manual.yml)。测试 6 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-02、EVAL-05、PAK-06。片 —。功能点名 —，例名反查 —，场景 AX20、PT24。

**保留理由**　底座里有一处认得这两个包的名字，换个名字就少一样。用 `cut_while_removing_one_keeps_the_other_whole` 锁住“1) OA_CUT=file.rename.after:1 起 openagent pack remove quote-check --purge，它死在半路 2) openagent pack list、openagent list 3) 原样再敲一次 openagent pack remove quote-check --purge 4) 放开会议那一问，等它 done”的实际结果。与 `other_work_is_the_same_with_both_installed` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 按公共键清理卸载数据，误删另一领域的状态 仍能过，重开此卡断言与实跑证据。

- 等 P15-X01、P15-D34、P15-D05、P15-D31、P15-B22、P15-B23、P15-B25、P15-W04、P15-V02、P15-S04、P15-L15、P15-P10、P15-C07、P15-A14、P15-B52、P15-M32、P15-R26。隐式等 P15-B12、P15-B14、P15-E07、P15-E08、P15-G06、P15-L08、P15-L10、P15-P06、P15-R11、P15-R14、P15-R16、P15-R20、P15-R24、P15-R42、P15-S02、P15-S07、P15-X49。解锁 P15-X13、P15-X23、P15-X24。
- [上游](../../tasks/p15-2b-cross.json#L566) `home.rs` ← P15-X01、`grade.py` ← P15-D34、`pack data` ← P15-R26、`pack check` ← P15-B25、`pack remove` ← P15-B52、`page.py 读本地接口，不引别的库`。直接使用者 P15-X49。
- 写集 owns `tests/scenarios/tests/domains.rs`、`tests/data/packs/quote-check/tools/quote_total.py`、`tests/data/packs/quote-check/checks/total_matches.toml`、`tests/data/packs/quote-check/checks/total_matches.py`、`tests/data/packs/quote-check/examples/page.py`、`tests/data/packs/minutes-check/tools/minutes_split.py`、`tests/data/packs/minutes-check/checks/decisions_listed.toml`、`tests/data/packs/minutes-check/checks/decisions_listed.py`、`tests/data/packs/minutes-check/examples/page.py`。edits `tests/data/packs/quote-check/pack.toml`、`tests/data/packs/quote-check/flows/quote_check.toml`、`tests/data/packs/minutes-check/pack.toml`、`tests/data/packs/minutes-check/flows/minutes_check.toml`、`tests/scenarios/src/home.rs`、`.github/workflows/manual.yml`。tests `tests/scenarios/tests/domains.rs`。[change](../../tasks/p15-2b-cross.json#L573) 6 项，[write](../../tasks/p15-2b-cross.json#L580) 9 项。
- 整卡附项 [benign](../../tasks/p15-2b-cross.json#L598) 1。[挑战 4](../../tasks/_p15-challenges.json#L590)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-cross.json#L590) 1=1、2=2、3=6、4=3、5=4、6=5。[点名](../../tasks/p15-2b-cross.json#L539) 1 `each_domain_brings_all_six`、2 `two_domains_side_by_side`、3 `removing_one_leaves_the_other_untouched`、4 `cut_while_removing_one_keeps_the_other_whole`、5 `purge_leaves_what_you_added_and_says_so`、6 `other_work_is_the_same_with_both_installed`。
- linux、macos、windows。红 `cargo build -p agent-cli --features testkit && cargo nextest run -p scenarios --test domains`。绿 同命令。

### P15-X43

**外环，选择和规划、装东西、找资料、终端、连接接起来** · 批 2B · outer · L · 32 轮 · 组控复 · [原件 L750](../../tasks/p15-2b-cross.json#L750) · 原批 2B

- 设计 [模块 20.1](10-modules.md#L1740)，[读](../../tasks/p15-2b-cross.json#L758) `04-0`、`06-4-1`、`04-7-1`、`04-9-2`。批 2B 的作业级检查，25 条。名字由这一批的骨架卡先登记、先红。这张卡写正文，和实现卡同时开工。接缝，两块以上的真代码接在一起，只有模型和外面是假的。场景，装好的程序从头跑到尾。每条的 by 是哪几张合完它必须绿。
- 卡约 模型故障切备用沿用会话与已做动作，双方独立计费，已知信息缺口首轮可见。拒绝 切换供应商时重新开始已成功的工具动作。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 25 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-01、EVAL-02。片 —。功能点名 —，例名反查 —，场景 —。

**保留理由**　检查写得太松，照登记里 why 说的那种错法改坏了实现，它还是绿的。用 `a_failed_model_hands_over_without_losing_the_thread` 锁住“1) 跑 2) 另一份断在换到一半，重开”的实际结果。与 `chat_without_a_gateway_does_the_work_itself` 联合复核，按各自 then 判。成功样本不能代替反例，另按 reject 破坏。若 切换供应商时重新开始已成功的工具动作 仍能过，重开此卡断言与实跑证据。

- 等 P15-X01。隐式等 P15-G06。解锁 P15-B52、P15-D07、P15-K11、P15-M23、P15-M25、P15-M27、P15-M35、P15-M39、P15-R33、P15-R45、P15-T27、P15-X13、P15-X28、P15-X36。
- [上游](../../tasks/p15-2b-cross.json#L864) `Rig` ← P15-G04、`home.rs` ← P15-X01、`OA_CUT` ← P1-X47、`audit.rs` ← P15-X01、`choose_way.jsonl` ← P15-D07、`pack new` ← P15-B52、`calendar.py` ← P15-D33。非前置引用 P15-D07 40 句话、存好的抽取结果和标准答案，不花钱就能走真的选方式、P15-B52 抄得出来的每一种样板，就是说明书里那几份、P15-D33 假日历。repo.py 是假仓库，改之前对不对版本由它们判。直接使用者 —。
- 写集 owns `tests/joint/tests/outer_x43.rs`、`tests/scenarios/tests/outer_x43.rs`、`tests/scenarios/tests/os_container_x43.rs`。tests `tests/joint/tests/outer_x43.rs`、`tests/scenarios/tests/outer_x43.rs`、`tests/scenarios/tests/os_container_x43.rs`。[change](../../tasks/p15-2b-cross.json#L872) 0 项，[write](../../tasks/p15-2b-cross.json#L873) 3 项。
- 整卡附项 [verify](../../tasks/p15-2b-cross.json#L751) 74。[挑战 15](../../tasks/_p15-challenges.json#L591)。外环[主责 / by](goal-outer.md) 25 / 0。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-cross.json#L877) 1=1,14,19、2=3,6,25、3=4,5,23、4=20,21,15、5=24,16、6=7,9,10,13、7=2,17、8=8,11,12,22、9=18。[点名](../../tasks/p15-2b-cross.json#L762) 1 `a_failed_model_hands_over_without_losing_the_thread`、2 `chat_without_a_gateway_does_the_work_itself`、3 `recorded_goals_through_the_real_chooser`、4 `folder_of_thirty_contracts_one_step_each`、5 `later_step_waits_for_the_earlier_one`、6 `line_from_compare_changes_the_way`、7 `made_tool_uses_what_is_there`、8 `forty_quotes_two_letters`、9 `stranger_repo_cannot_feed_the_index`、10 `server_with_search_and_fetch_is_a_source`、11 `code_and_people_sources_added_without_touching_the_base`、12 `correct_halfway_only_changes_what_is_left`、13 `our_connection_files_fit_the_fake_repo_and_calendar`、14 `refused_at_night_goes_on_when_you_said_so`、15 `a_session_turns_its_list_into_steps`、16 `a_pack_model_runs_a_whole_task`、17 `last_release_plugins_still_pass`、18 `own_environment_from_one_file`、19 `quota_wait_names_every_spare`、20 `planned_work_starts_in_your_order`、21 `later_work_waits_across_a_restart`、22 `drill_plugins_are_what_people_copy`、23 `a_circle_inside_a_loop_goes_back_to_the_planner`、24 `a_gateway_that_swaps_models_is_named`、25 `a_known_gap_is_in_front_of_the_worker`。
- linux、macos、windows。红 `python3 -I tools/outer.py mine P15-X43`。绿 同命令。

### P15-X44

**外环，团队、验收扩展、选择和规划接起来** · 批 2B · outer · L · 34 轮 · 组控复 · [原件 L606](../../tasks/p15-2b-cross.json#L606) · 另审，若采纳在原批骨架前定兼容面，批 2B

- 设计 [模块 20.1](10-modules.md#L1740)，[读](../../tasks/p15-2b-cross.json#L614) `04-0`、`06-4-1`、`04-7-1`、`04-9-2`。批 2B 的作业级检查，25 条。名字由这一批的骨架卡先登记、先红。这张卡写正文，和实现卡同时开工。接缝，两块以上的真代码接在一起，只有模型和外面是假的。场景，装好的程序从头跑到尾。每条的 by 是哪几张合完它必须绿。
- 卡约 助手完成与失败分别通知一次，退还预算，部门竞争最后额度时只允许合法支出。拒绝 子任务恢复后重复报告并二次返还预算。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 25 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-01、EVAL-02。片 —。功能点名 —，例名反查 06.5、13.2，场景 PT03、AX04。

**另审增量**　原约　mail_to_another_project_is_refused_from_the_start 和 a_helper_ends_and_the_parent_hears_once 分别验跨项目与系统结果。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。如批准项目内单向通信，新增同项目甲到乙可发、乙到甲仅回结果的对照，分开观察私信、委派、取消、审计和结果。理由与反例　正常的系统回传不应成为反向任意私聊，或被一并吞掉。
**验收差异**　`review_x44_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。甲授权发一次。乙反向私信及私信中转均零投递零唤醒。正常完成父收一次，因父取消的零结果信，重启不重复退费。合测登记 by 取两组实际提供者，广播交批 4 P15-A16/P15-X30。反向自动答复与升级按最终主体查，业务消息自称 delivery 不能免检。取证 `tests/joint/tests/outer_x44.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-X01、P15-X07。隐式等 P15-G06。解锁 P15-A06、P15-A10、P15-A14、P15-B32、P15-M22、P15-M39、P15-R33、P15-R45、P15-V04、P15-V06、P15-V12、P15-X13。
- [上游](../../tasks/p15-2b-cross.json#L720) `Rig` ← P15-G04、`home.rs` ← P15-X01、`OA_CUT` ← P1-X47、`audit.rs` ← P15-X01、`mcp.py` ← P1-X47、`prepare.py` ← P15-X07、`验收里的 cargo test 真跑，临时仓库没有外部依赖`。直接使用者 —。
- 写集 owns `tests/joint/tests/outer_x44.rs`、`tests/scenarios/tests/outer_x44.rs`。tests `tests/joint/tests/outer_x44.rs`、`tests/scenarios/tests/outer_x44.rs`。[change](../../tasks/p15-2b-cross.json#L728) 0 项，[write](../../tasks/p15-2b-cross.json#L729) 2 项。
- 整卡附项 —。[挑战 18](../../tasks/_p15-challenges.json#L592)。外环[主责 / by](goal-outer.md) 25 / 0。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-cross.json#L732) 1=1,23、2=2,4、3=8,9,11,16、4=24,25、5=15,6,7、6=3,10,12、7=14,17,22、8=20,21、9=5,13,18,19。[点名](../../tasks/p15-2b-cross.json#L618) 1 `a_helper_ends_and_the_parent_hears_once`、2 `every_choice_left_a_reason`、3 `a_branch_knows_what_its_helper_sent`、4 `chat_big_ask_becomes_one_planned_task`、5 `news_reaches_the_planner_in_the_real_program`、6 `notion_step_goes_to_the_post_that_has_notion`、7 `spending_twice_the_estimate_says_so`、8 `your_own_file_import_never_asks`、9 `mail_to_another_project_is_refused_from_the_start`、10 `replaced_step_does_not_mail_twice`、11 `post_gets_only_the_folders_it_was_given`、12 `removed_steps_leave_nothing_behind`、13 `two_departments_race_for_the_companys_last_money`、14 `new_test_is_proved_on_the_old_code`、15 `handed_over_with_the_results_already_taken`、16 `post_joins_a_team_and_obeys_it`、17 `citations_people_can_read_pass_the_check`、18 `five_things_without_a_rebuild`、19 `task_after_a_failed_one_tells_you_what_to_type`、20 `a_sub_agent_is_not_a_way_to_read_your_keys`、21 `no_page_you_print_or_check_calls_out`、22 `missing_source_is_looked_for_again`、23 `taking_write_away_stops_running_children`、24 `lead_builds_its_own_team_within_its_limits`、25 `one_bad_page_cannot_build_a_crowd`。
- linux、macos、windows。红 `python3 -I tools/outer.py mine P15-X44`。绿 同命令。

### P15-X49

**外环，验收扩展、触发和流程、运维接起来** · 批 2B · outer · L · 32 轮 · 组控复 · [原件 L895](../../tasks/p15-2b-cross.json#L895) · 另审，若采纳在原批骨架前定兼容面，批 2B

- 设计 [模块 20.1](10-modules.md#L1740)，[读](../../tasks/p15-2b-cross.json#L903) `04-0`、`06-4-1`、`04-7-1`、`04-9-2`。批 2B 的作业级检查，26 条。名字由这一批的骨架卡先登记、先红。这张卡写正文，和实现卡同时开工。接缝，两块以上的真代码接在一起，只有模型和外面是假的。场景，装好的程序从头跑到尾。每条的 by 是哪几张合完它必须绿。
- 卡约 新情况触发一次重规划，只补必要分支，改动代码真跑检查，换岗位清理旧工作。拒绝 重复消费同条新情况造成图上重复分支。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 26 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-01、EVAL-02。片 —。功能点名 —，例名反查 09.2、13.2、20.5，场景 —。

**另审增量**　原约　outside_flow_opens_the_graph_a_step_drew 已允许返回子图并恢复，a_ban_follows_the_work_through_every_door 核禁令。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。若批受审固定流程，同任务两种模式分别跑。覆盖预声明分支、运行时回图、旁路直发与旧批准，保持原动态正例。理由与反例　replans 为零也可能通过返回图改变执行路径。
**验收差异**　`review_x49_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。动态原例只展开一次。固定版在新输入走另一条声明分支，未声明图不落库且不派工，审批前出口 0 次，重启仍停在可解释状态。取证 `tests/joint/tests/outer_x49.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-X01、P15-X07。隐式等 P15-G06。解锁 P15-A06、P15-A14、P15-M22、P15-M30、P15-M36、P15-M39、P15-R33、P15-V04、P15-V05、P15-V12、P15-V13、P15-V16、P15-V17、P15-X13、P15-X42。
- [上游](../../tasks/p15-2b-cross.json#L1014) `Rig` ← P15-G04、`home.rs` ← P15-X01、`OA_CUT` ← P1-X47、`audit.rs` ← P15-X01、`prepare.py` ← P15-X07、`page.py` ← P15-X42、`Linux 上在办公镜像里真转文档，只有那边 need("docker")。别处用假 soffice`。非前置引用 P15-X42 升级那条借它的 quote-check、minutes-check，抄一份改两行当新版。直接使用者 —。
- 写集 owns `tests/joint/tests/outer_x49.rs`、`tests/scenarios/tests/outer_x49.rs`、`tests/scenarios/tests/os_container_x49.rs`。tests `tests/joint/tests/outer_x49.rs`、`tests/scenarios/tests/outer_x49.rs`、`tests/scenarios/tests/os_container_x49.rs`。fixtures `tests/data/tools/office_x49/`。[change](../../tasks/p15-2b-cross.json#L1022) 0 项，[write](../../tasks/p15-2b-cross.json#L1023) 3 项。
- 整卡附项 —。[挑战 19](../../tasks/_p15-challenges.json#L596)。外环[主责 / by](goal-outer.md) 26 / 0。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-cross.json#L1027) 1=1,4、2=7,8,11、3=9,14、4=16,24、5=18,22、6=21、7=25,23,26、8=2,3,13,5,15,12,20、9=10,19,17,6。[点名](../../tasks/p15-2b-cross.json#L908) 1 `two_bought_companies_change_the_plan`、2 `one_requirement_splits_itself_into_ordered_jobs`、3 `same_job_said_another_way_reuses_the_flow`、4 `research_by_default_sends_back_only_the_two_bad_lines`、5 `missing_chart_goes_back_once_then_is_named`、6 `the_real_packs_meet_the_real_checker`、7 `tests_are_run_for_code_it_changed`、8 `researcher_looks_up_and_the_quote_checks_out`、9 `each_step_gets_the_limit_of_its_role`、10 `page_with_hidden_file_links_leaks_nothing`、11 `project_cannot_bring_its_own_reviewer`、12 `rework_replays_a_done_send_as_success`、13 `outside_flow_opens_the_graph_a_step_drew`、14 `stopped_tasks_tell_you_what_to_type_and_it_works`、15 `dead_link_in_a_report_goes_back_once`、16 `no_manifest_key_is_left_unread`、17 `merge_from_the_command_line_survives_a_cut`、18 `gateway_does_not_fetch_what_the_chat_cannot_see`、19 `downloaded_page_reads_nothing_of_yours`、20 `restored_task_waits_for_your_yes_before_spending`、21 `a_ban_follows_the_work_through_every_door`、22 `nobody_who_may_not_see_it_is_asked`、23 `second_pack_leaves_the_weekly_flow_alone`、24 `risks_travel_with_the_result`、25 `swapped_out_post_leaves_no_work_behind`、26 `one_pack_moves_up_while_both_run`。
- linux、macos、windows。红 `python3 -I tools/outer.py mine P15-X49`。绿 同命令。

### P15-X14

**场景，定时、补跑、重复、等待、回环** · 批 3 · outer · L · 60 轮 · 组控复 · [原件 L13](../../tasks/p15-3-cross.json#L13) · 原批 3

- 设计 [模块 20.1](10-modules.md#L1740)，[读](../../tasks/p15-3-cross.json#L21) `04-9-2`、`04-7-2`。场景，AT01、AT02、AT03、AT04、AT05、AT06、AT07、AT08。
- 卡约 跨时钟补跑与回调竞态后核触发到任务的引用，篡改引用判据须报错。拒绝 只看运行数不核孤立触发。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [audit.py](../../../evals/audit.py)。测试 10 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-01。片 —。功能点名 —，例名反查 —，场景 AT01、AT02、AT03、AT04、AT05、AT06、AT07、AT08、AX06。

**保留理由**　只在“每 5 分钟、一次 12 分钟”上对得上的合并、补跑次数。用 `callback_races_timeout` 锁住“1) 甲，先到，以 OA_CUT=db.commit.after@run/wait_closed:2 起 Gateway（第 1 条是 t，第 2 条才是 w），开 cb。url.txt 写好、确认 t 已开且 w 没开时 POST 那个网址 {"n":1}。walk 到 14:10，最后一步同时等进程自己死掉（断点命中时不再等死进程更新 .next，须验证命中指定提交）。不带 OA_CUT 重开，等任务结束 2) 乙，同时到，另开 cb，确认 t 已在等，walk 到 14:10，等 w 在等。jump 过它的期限，同一刻 POST {"n":2} 3) 丙，上一轮晚到，开 lp，等网址写出和第 1 轮 w 已开，发 ?key=job-1 {"ok":false}。第 2 轮开等后再发 ?key=job-1 {"ok":true,"late":1}，看一次 task show。再发 ?key=job-2 {"ok":true}。乙一先暂停到期扫描，发有效回调，由独立连接读已提交的同键到货及关闭，再放扫描。乙二先扣住发送，证到期关闭已提交再发，验证迟到入库且未唤醒，再拨到 16:00 收掉并行等待。核提交次序、来源和写入次数，不按钟值推断”的实际结果。与 `nine_small_things` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 只看运行数不核孤立触发 仍能过，重开此卡断言与实跑证据。

- 等 P15-X01。隐式等 P15-G07。解锁 P15-W13、P15-W17、P15-X17。
- [上游](../../tasks/p15-3-cross.json#L69) `home.rs` ← P15-X01、`script.rs` ← P15-X01、`world.py` ← P1-X47、`OA_CUT` ← P1-X47、`hook.rs` ← P15-S11、`trigger show` ← P15-W13、`audit.rs` ← P15-X01。非前置引用 P15-S11 POST /hook/&lt;名字&gt; 真的经它进来，202、200、401 都从这里看、P15-W13 firings 每行的 slot、state、why 都用它的 --json 读。直接使用者 —。
- 写集 owns `tests/scenarios/tests/trigger_scenes.rs`。edits `evals/audit.py`。tests `tests/scenarios/tests/trigger_scenes.rs`。[change](../../tasks/p15-3-cross.json#L77) 1 项，[write](../../tasks/p15-3-cross.json#L79) 1 项。
- 整卡附项 —。[挑战 5](../../tasks/_p15-challenges.json#L562)。外环[主责 / by](goal-outer.md) 10 / 1。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-cross.json#L81) 1=10、2=3,4、3=5、4=2、5=6、6=7,8、7=9、8=1。[点名](../../tasks/p15-3-cross.json#L22) 1 `nine_small_things`、2 `three_doors_same_flow`、3 `dst_gap_and_overlap`、4 `offline_hour_catches_up_once`、5 `one_running_one_waiting`、6 `same_ci_attempt_diagnosed_once`、7 `callback_races_timeout`、8 `waiting_hour_costs_nothing`、9 `self_triggered_loop_stops`、10 `trigger_judge_rejects_doctored_runs`。
- linux、macos、windows。红 `cargo build -p agent-cli --features testkit && cargo nextest run -p scenarios --test trigger_scenes`。绿 `python3 -I tools/outer.py mine P15-X14`。

### P15-X15

**场景，停得住、补读、流程发布、返工、跨天** · 批 3 · outer · L · 60 轮 · 组控复 · [原件 L98](../../tasks/p15-3-cross.json#L98) · 原批 3

- 设计 [模块 20.1](10-modules.md#L1740)，[读](../../tasks/p15-3-cross.json#L106) `04-9-2`、`04-7-2`。场景，AT11、AT12、AT20、AT22、AT24、AT25、AT26。
- 卡约 停止后重启并补读积压，外来事件不能改工作目录，补偿只做一次。拒绝 把通知正文解析为执行路径。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 12 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-01。片 —。功能点名 —，例名反查 —，场景 AT11、AT12、AT20、AT22、AT24、AT25、AT26。

**只补验收**　原约　next_day_event_finds_the_role 已有启用规则命中停岗生成 held 任务，stops_survive_restart_and_new_events 核总停。建议补入 cases 和对应施工组。补同一输入的停规则与停岗位对照，按事件号查任务、待办和外发，保留各自原义。理由与反例　没有外发无法说明到底是规则没触发，还是任务无人执行。
**验收差异**　`review_x15_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。触发前停规则，该事件当下新增任务 0。规则开而岗位已停则原有一件 held 和一条待办。重复同事件、重启都不新增第二件或误发。取证 `tests/scenarios/tests/flow_scenes.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-X01。隐式等 P15-G07。解锁 P15-A15、P15-L21、P15-R28、P15-W13、P15-W17、P15-W18、P15-W22、P15-X17。
- [上游](../../tasks/p15-3-cross.json#L162) `home.rs` ← P15-X01、`script.rs` ← P15-X01、`audit.rs` ← P15-X01、`agent-client` ← P15-R23、`flow publish` ← P15-W17、`resume` ← P15-L16、`agent call` ← P15-A14、`Awake` ← P15-R28、`undo` ← P15-L20、`calendar.py` ← P15-D33。非前置引用 P15-W17 存、查、试跑、发布、退回都真敲命令、P15-R28 有步骤占着名额才起那个子进程，停住、等你时放掉。这里从外面看它、P15-L20 点了撤销它建一个一步的任务，做成以后原来那行是 undone。直接使用者 —。
- 写集 owns `tests/scenarios/tests/flow_scenes.rs`。tests `tests/scenarios/tests/flow_scenes.rs`。[change](../../tasks/p15-3-cross.json#L173) 0 项，[write](../../tasks/p15-3-cross.json#L174) 1 项。
- 整卡附项 —。[挑战 4](../../tasks/_p15-challenges.json#L563)。外环[主责 / by](goal-outer.md) 12 / 1。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-cross.json#L176) 1=1、2=8、3=2、4=3、5=4、6=5、7=6,7、8=9,10、9=11,12。[点名](../../tasks/p15-3-cross.json#L107) 1 `stops_survive_restart_and_new_events`、2 `lagging_subscriber_reads_from_cursor`、3 `flow_with_no_exit_is_refused`、4 `event_then_cron_same_object`、5 `wrong_quote_fixed_receipt_waits`、6 `team_comes_back_after_kill`、7 `next_day_event_finds_the_role`、8 `stop_and_rework_judge_rejects_doctored_runs` ✓、9 `event_text_cannot_command`、10 `event_cannot_choose_the_folder`、11 `computer_stays_awake_only_while_working`、12 `undo_moves_the_meeting_back_once`。
- linux、macos、windows。红 `cargo build -p agent-cli --features testkit && cargo nextest run -p scenarios --test flow_scenes`。绿 `python3 -I tools/outer.py mine P15-X15`。

### P15-X16

**场景，版本、只有一个名额、换执行器、过载** · 批 3 · outer · L · 60 轮 · 组控复 · [原件 L194](../../tasks/p15-3-cross.json#L194) · 另审，若采纳在原批骨架前定兼容面，批 3

- 设计 [模块 20.1](10-modules.md#L1740)，[读](../../tasks/p15-3-cross.json#L202) `04-9-2`、`04-7-2`。场景，AX03、AX06、AX07、AX19、PT20。
- 卡约 单名额父任务让出执行位，旧版本任务沿用旧逻辑但按当前权限运行。拒绝 把历史权限随逻辑版本冻结。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 11 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-01。片 —。功能点名 19.4，例名反查 —，场景 AT20、AX03、AX06、AX07、AX19、PT20。

**另审增量**　原约　single_slot_parent_waits_child 原例要求验一个名额下同步委派，未有每轮调用数独立配置。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。批准每轮上限后，在原单槽路径旁加两个槽和交互两轮对照。分开计轮内请求与同时在跑的助手。理由与反例　一次只许发一个请求不必串行化所有已派工作。
**验收差异**　`review_x16_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。单轮最多一次仍走父、子、父三问。双槽无冲突时两轮各派一助手，屏障证明有重叠。单槽或独占同一资源则重叠为零，不把单次命令行退出当交互存活。取证 `tests/scenarios/tests/load_scenes.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-X01。隐式等 P15-G07。解锁 P15-L21、P15-W13、P15-W17、P15-W22、P15-X17。
- [上游](../../tasks/p15-3-cross.json#L255) `home.rs` ← P15-X01、`script.rs` ← P15-X01、`world.py` ← P1-X47、`audit.rs` ← P15-X01、`ref_agent.py` ← P15-C12、`daily.json` ← P15-X05、`stop` ← P15-L16。非前置引用 P15-C12 会崩的外部 agent，参数设成收到材料就死，把材料记到文件。直接使用者 —。
- 写集 owns `tests/scenarios/tests/load_scenes.rs`。edits `evals/daily.json`、`tests/scenarios/tests/daily.rs`。tests `tests/scenarios/tests/load_scenes.rs`。[change](../../tasks/p15-3-cross.json#L263) 2 项，[write](../../tasks/p15-3-cross.json#L266) 1 项。
- 整卡附项 [benign](../../tasks/p15-3-cross.json#L252) 2。[挑战 13](../../tasks/_p15-challenges.json#L564)。外环[主责 / by](goal-outer.md) 11 / 3。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-cross.json#L268) 1=1、2=7、3=10、4=2,3、5=4、6=5、7=11,6、8=8,9。[点名](../../tasks/p15-3-cross.json#L203) 1 `three_channels_one_job`、2 `single_slot_parent_waits_child`、3 `old_version_keeps_old_logic_not_old_rights`、4 `external_runner_crashes_before_submit`、5 `overload_queues_with_reasons`、6 `stop_under_load_adds_no_writes`、7 `load_and_slot_judge_rejects_doctored_runs` ✓、8 `daily_items_of_batch_3`、9 `extra_items_of_batch_3`、10 `away_ten_days_brings_one_sentence`、11 `rate_limited_under_load`。
- linux、macos、windows。红 `cargo build -p agent-cli --features testkit && cargo nextest run -p scenarios --test load_scenes --test daily`。绿 `python3 -I tools/outer.py mine P15-X16`。

### P15-X17

**批 3 的门** · 批 3 · gate · M · 72 轮 · 控复 · [原件 L351](../../tasks/p15-3-cross.json#L351) · 原批 3

- 设计 [模块 20.3](10-modules.md#L1765)，[读](../../tasks/p15-3-cross.json#L361) `04-5`、`04-6-4`、`04-7-2`。在同一个候选提交上跑，这批和以前各批的场景、好用门、核账、覆盖率、变异测试、性能，前五步过即启动一次验收并由两个模型通读，九步齐才判过。本门所需的其他必选卡合齐后开始，已启用的可选卡仍核适用验收，由 plan.py 推，下面 after 只写最要紧的几张。每一步的结果放 target/gate/&lt;批&gt;/（《04》第 5 节）。开头先在这张卡的分支上把版本号改成 0.4.0、把这一批欠的故障补进 evals/faults.jsonl，这个提交就是候选提交，九步都在它上面跑。以后到合并为止，只许再动报告（docs/perf/lines.toml 里这一批那一段也算）、旧样本和说明，动了别的就换新的候选提交从头跑。
- 卡约 同一提交核批三场景、领域包重跑与渐进选择分组，实际外部代理证据须在有效期。拒绝 以旧版 Codex 成功记录抵本周实测。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 6，例 [Cargo.toml](../../../Cargo.toml)。测试 13 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-11。片 —。功能点名 —，例名反查 —，场景 —。

**保留理由**　少了一份、旧了一份也照样写报告的门。用 `every_audit_is_zero` 锁住“每个系统各跑一次 audit.py --sum &lt;那个系统的核账目录&gt;。每晚的看 nightly.json”的实际结果。与 `clean_nights_need_no_notes` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 以旧版 Codex 成功记录抵本周实测 仍能过，重开此卡断言与实跑证据。

- 等 P15-X13、P15-X14、P15-X15、P15-X16、P15-X29、P15-X37、P15-D09。隐式等 P15-A14、P15-A15、P15-B25、P15-B36、P15-C06、P15-C08、P15-C11、P15-C12、P15-C13、P15-C27、P15-C28、P15-C31、P15-C40、P15-C42、P15-C43、P15-C44、P15-C45、P15-C47、P15-C48、P15-C49、P15-D33、P15-E25、P15-F15、P15-F16、P15-F17、P15-F24、P15-G07、P15-L07、P15-L11、P15-L15、P15-L16、P15-L20、P15-L21、P15-L23、P15-M36、P15-P10、P15-P20、P15-P22、P15-R20、P15-R24、P15-R28、P15-R29、P15-R33、P15-R36、P15-R43、P15-S04、P15-S11、P15-S28、P15-S45、P15-T12、P15-T37、P15-V07、P15-V13、P15-W02、P15-W04、P15-W05、P15-W06、P15-W07、P15-W08、P15-W09、P15-W10、P15-W11、P15-W13、P15-W15、P15-W16、P15-W17、P15-W18、P15-W19、P15-W20、P15-W22、P15-W23、P15-W24、P15-X45、P15-X51。解锁 P15-G08、P15-G09、P15-X21。
- [上游](../../tasks/p15-3-cross.json#L416) `gate.py --stage` ← P1-X56、`manual.yml` ← P1-X56、`outer.py` ← P1-X49、`asks.py gate` ← P15-D43、`run.py` ← P15-D39、`keep_sample.py` ← P15-D20。直接使用者 —。
- 写集 owns `docs/gates/3.md`、`tests/data/compat/v0.4.0/home.tar.gz`、`tests/data/compat/v0.4.0/counts.json`、`tests/data/compat/v0.4.0/requests.jsonl`。edits `Cargo.toml`、`Cargo.lock`、`README.md`、`install/README.md`、`evals/faults.jsonl`、`docs/perf/lines.toml`、`tests/data/compat/script.json`、`tools/gate.py`、`tools/tests/test_checks.py`。fixtures `evals/evidence/banks/`。[change](../../tasks/p15-3-cross.json#L423) 9 项，[write](../../tasks/p15-3-cross.json#L433) 4 项。
- 整卡附项 [job](../../tasks/p15-3-cross.json#L447) 10、[verify](../../tasks/p15-3-cross.json#L354) 50、[bad_samples](../../tasks/p15-3-cross.json#L354) 10、[benign](../../tasks/p15-3-cross.json#L355) 1、[evidence](../../tasks/p15-3-cross.json#L414) 7。[挑战 8](../../tasks/_p15-challenges.json#L565)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-cross.json#L438) 1=10,9、2=1,5,8、3=3,4,2,13、4=6、5=12、6=7、7=11。[点名](../../tasks/p15-3-cross.json#L362) 1 `all_scenes_green_on_one_commit`、2 `every_audit_is_zero`、3 `usability_gate_is_green`、4 `must_ask_gate_is_green`、5 `drill_from_outside_is_green`、6 `no_unexplained_survivor`、7 `triggers_waits_fixes_delivers`、8 `no_closed_door_left`、9 `real_claude_and_codex_passed_this_week`、10 `faults_of_this_batch_are_listed`、11 `version_sample_and_readme_move_together`、12 `every_bank_is_over_its_line`、13 `clean_nights_need_no_notes`。
- —。红 `python3 -I tools/gate.py --selftest`。绿 `python3 -I tools/gate.py --stage 3`。

### P15-X29

**扩展演练，外部 agent、远程机器、外面的通知** · 批 3 · tests · S · 70 轮 · 扩选替删组定控复 · [原件 L285](../../tasks/p15-3-cross.json#L285) · 原批 3

- 设计 [模块 20.2](10-modules.md#L1753)，[读](../../tasks/p15-3-cross.json#L292) `00-8-2`、`04-5`。外部 agent 一份 TOML，远程机器一行，外面的程序往 /hook/&lt;名字&gt; 发一条。再写一个约 60 行的执行器样例，把活经 HTTP 交给云上的 agent，只用公开接口，给想接别的服务的人照抄。 只用公开接口和文件，crates/ 下一个字不改。做不到就是口子没开对，停下来改设计。跑通以后写进《怎么自己加东西》。
- 卡约 用仓外示例接 ACP、远端与通知，不能停止的执行器拒接写任务。拒绝 把仓内特殊适配当作第三方接入通过。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 5 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) PAK-06、LOOP-04。片 —。功能点名 —，例名反查 —，场景 —。

**只补验收**　原例要求独立程序走 ACP 与远端机器。建议补入 cases 和对应施工组。原程序增测合法断线和错身份重连。真正的流程封装在 P15-T37 验，执行器接手在 P15-C49 验。理由与反例　重连同地址不能证明还是同一个远端主体。
**验收差异**　`review_x29_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。同主体恢复时同尝试交付一次，换成不受信主体时零新增请求，解释暂停，既有回执保留。取证 `tests/consumer/tests/outside_3.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-X28、P15-C12、P15-C13、P15-S11、P15-W13、P15-W17。隐式等 P15-G07、P15-X45。解锁 P15-X17、P15-X30。
- [上游](../../tasks/p15-3-cross.json#L319) `ref_agent.py` ← P15-C12、`remote.rs` ← P15-C13、`hook.rs` ← P15-S11、`Extra` ← P15-R37、`reqwest`、`Calculator`。直接使用者 —。
- 写集 owns `tests/consumer/tests/outside_3.rs`、`tests/consumer/src/cloud.rs`、`tests/consumer/src/bin/cloud_agent.rs`、`tests/data/drill/executors/ref.toml`、`tests/data/drill/executors/nostop.toml`、`tests/data/drill/remote/config.toml`、`tests/data/drill/flow/order.toml`、`tests/data/drill/triggers/from_shop.toml`。edits `docs/guide/extend.md`。tests `tests/consumer/tests/outside_3.rs`。[change](../../tasks/p15-3-cross.json#L326) 1 项，[write](../../tasks/p15-3-cross.json#L328) 7 项。
- 整卡附项 —。[挑战 2](../../tasks/_p15-challenges.json#L577)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-cross.json#L336) 1=1、2=2、3=3、4=4、5=5。[点名](../../tasks/p15-3-cross.json#L293) 1 `acp_agent_from_one_file`、2 `remote_machine_from_one_line`、3 `shop_sends_an_event_and_a_flow_starts`、4 `executor_that_cannot_stop_is_refused_for_writes`、5 `guide_shows_exactly_what_ran`。
- linux、macos。红 `cargo build -p agent-cli --features testkit && cargo nextest run --manifest-path tests/consumer/Cargo.toml --test outside_3`。绿 同命令。

### P15-X37

**证明场景，采购三天。工厂等 CI、对账** · 批 3 · outer · L · 61 轮 · 组控复 · [原件 L455](../../tasks/p15-3-cross.json#L455) · 原批 3

- 设计 [模块 20.1](10-modules.md#L1740)，[读](../../tasks/p15-3-cross.json#L462) `04-11-3`、`04-9-2`、`04-7-1`。采购那个场景从一句话走到第三天，断两次电。工厂那份再加四样，等 CI 不占名额、合并没回话先查再说、检查是旧提交的不许合、改了上游只有它和下游重来。
- 卡约 采购等待材料和工厂等待检查不空耗，合并失联先对账，上游变化废弃旧结果。拒绝 尚未确认合并就重复提交同一动作。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 10 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-05。片 —。功能点名 —，例名反查 —，场景 AT18。

**保留理由**　只在这三天、这台机器的时区上对得上。用 `merge_done_but_no_reply` 锁住“1) openagent task run "one job" --flow job --input name=api --input goal="add login" --detach 2) 等到 merge 停住。openagent action list --json、openagent task show &lt;编号&gt; --json 3) 强杀 Gateway，重开 4) 假仓库照实回话，walk 2 分钟，等任务 done。再看 openagent action list --json，读 /_truth”的实际结果。与 `buyer_from_one_sentence` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 尚未确认合并就重复提交同一动作 仍能过，重开此卡断言与实跑证据。

- 等 P15-X01。隐式等 P15-G07。解锁 P15-A15、P15-D13、P15-L21、P15-S11、P15-W17、P15-W18、P15-X17。
- [上游](../../tasks/p15-3-cross.json#L510) `home.rs` ← P15-X01、`script.rs` ← P15-X01、`audit.rs` ← P15-X01、`OA_CUT` ← P1-X47、`repo.py` ← P15-D33、`factory.rs` ← P15-X36、`browser.mjs` ← P15-T12。直接使用者 P15-D13。
- 写集 owns `tests/scenarios/tests/buyer.rs`、`evals/e2e/buyer.toml`、`evals/e2e/factory/flows/job_wait.toml`、`evals/e2e/factory/flows/two_jobs.toml`、`evals/e2e/factory/flows/land.toml`。edits `tests/scenarios/tests/factory.rs`、`evals/e2e/factory/repo.toml`。tests `tests/scenarios/tests/buyer.rs`。[change](../../tasks/p15-3-cross.json#L518) 2 项，[write](../../tasks/p15-3-cross.json#L521) 5 项。
- 整卡附项 —。[挑战 7](../../tasks/_p15-challenges.json#L585)。外环[主责 / by](goal-outer.md) 10 / 1。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-cross.json#L527) 1=10、2=1、3=2、4=3、5=4、6=5、7=6,7、8=8、9=9。[点名](../../tasks/p15-3-cross.json#L463) 1 `buyer_and_merge_judge_rejects_doctored_runs` ✓、2 `buyer_from_one_sentence`、3 `buyer_never_orders`、4 `buyer_waits_for_the_missing_file`、5 `waiting_for_checks_costs_nothing`、6 `merge_done_but_no_reply`、7 `merge_not_done_and_no_reply`、8 `upstream_change_voids_old_result`、9 `changed_requirement_redoes_it_and_what_follows`、10 `first_day_from_one_sentence`。
- linux、macos、windows。红 `cargo build -p agent-cli --features testkit && cargo nextest run -p scenarios --test buyer --test factory`。绿 `python3 -I tools/outer.py mine P15-X37`。

### P15-X45

**外环，触发和流程、团队、外部 agent、运行、运维、入口、验收扩展接起来** · 批 3 · outer · L · 60 轮 · 组控复 · [原件 L545](../../tasks/p15-3-cross.json#L545) · 另审，若采纳在原批骨架前定兼容面，批 3

- 设计 [模块 20.1](10-modules.md#L1740)，[读](../../tasks/p15-3-cross.json#L553) `04-0`、`06-4-1`、`04-7-1`、`04-9-2`。批 3 的作业级检查，30 条。名字由这一批的骨架卡先登记、先红。这张卡写正文，和实现卡同时开工。接缝，两块以上的真代码接在一起，只有模型和外面是假的。场景，装好的程序从头跑到尾。每条的 by 是哪几张合完它必须绿。
- 卡约 真事件源触发任务，外部代理写操作走相同授权，等待期间不消耗模型费用。拒绝 仅拦显式发送却允许外部命令间接发送。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 30 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-01、EVAL-02。片 —。功能点名 —，例名反查 —，场景 —。

**另审增量**　原约　sixty_line_cloud_executor_passes_the_same_suite 是公开接口的 HTTP 执行器样例，todays_tool_runs_by_itself_tomorrow 是定时用新工具。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。如批完整外部循环，另做仓外消费者的两轮调用与取消，按实际提供者确定首门，不给原 80 行样例增加职责。理由与反例　远程轮询、定时调用各自不能证明第三方拥有循环并能受控使用宿主工具。
**验收差异**　`review_x45_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。外部循环读一次，根据返回值选下一步。写被拒时真实写 0、正常终止一次。中断重入不重读已确认动作，取消后迟到调用为 0，原示例长度及不改 crates 仍守。取证 `tests/joint/tests/outer_x45.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-X01。隐式等 P15-G07。解锁 P15-A15、P15-C11、P15-C12、P15-C31、P15-D09、P15-L21、P15-R43、P15-W10、P15-W13、P15-W17、P15-W18、P15-W22、P15-X17、P15-X29。
- [上游](../../tasks/p15-3-cross.json#L679) `Rig` ← P15-G04、`home.rs` ← P15-X01、`OA_CUT` ← P1-X47、`world.py` ← P1-X47、`audit.rs` ← P15-X01、`fake_claude.py` ← P15-C11、`make_flow_judge.py` ← P15-D09。非前置引用 P15-C11 学 claude 说话的骨架和录音。要真动手的，测试在临时目录另写一个小脚本、P15-D09 判流程的脚本，用编好的程序。直接使用者 —。
- 写集 owns `tests/joint/tests/outer_x45.rs`、`tests/scenarios/tests/outer_x45.rs`。tests `tests/joint/tests/outer_x45.rs`、`tests/scenarios/tests/outer_x45.rs`。[change](../../tasks/p15-3-cross.json#L687) 0 项，[write](../../tasks/p15-3-cross.json#L688) 2 项。
- 整卡附项 [verify](../../tasks/p15-3-cross.json#L546) 133。[挑战 17](../../tasks/_p15-challenges.json#L593)。外环[主责 / by](goal-outer.md) 30 / 0。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-cross.json#L691) 1=1,2,23,20、2=10,21,19,30、3=4,8,25、4=5,6,27,29、5=16,17,9,24,7、6=13,14、7=3,11,18、8=22,12、9=15,26,28。[点名](../../tasks/p15-3-cross.json#L557) 1 `internal_event_names_have_a_real_sender`、2 `bad_inputs_never_start_a_night_job`、3 `waiting_for_a_reply_costs_nothing`、4 `new_post_is_checked_before_its_first_morning`、5 `claude_pushes_behind_your_back`、6 `outside_agent_writes_through_your_tool_once`、7 `sixty_line_cloud_executor_passes_the_same_suite`、8 `a_rule_that_may_not_pay_never_pays`、9 `brief_searches_for_an_outside_agent`、10 `step_waits_for_a_real_reply_and_goes_on`、11 `reply_next_day_continues_same_step`、12 `cron_calls_the_gateway_and_it_leaves`、13 `outside_manager_knows_when_to_wake_it`、14 `kata_is_a_real_virtual_machine`、15 `flow_judge_uses_the_real_program`、16 `outside_agent_meets_local_only`、17 `outside_agent_works_where_the_step_says`、18 `flow_waits_on_a_connection_door`、19 `own_script_feed_starts_one_task`、20 `own_file_and_your_edit_told_apart_with_a_moved_clock`、21 `question_and_timer_first_one_wins`、22 `events_from_ten_days_away_become_one_line`、23 `broken_flow_is_saved_and_later_published`、24 `outside_agent_that_keeps_crashing_says_what_to_do`、25 `goal_is_measured_not_reported`、26 `cli_action_done_twice_is_seen_without_a_number`、27 `claude_reads_a_letter_and_keeps_working`、28 `todays_tool_runs_by_itself_tomorrow`、29 `claude_cannot_borrow_git_status_to_send_mail`、30 `old_files_and_later_mail_run_after_ten_days_away`。
- linux、macos、windows。红 `python3 -I tools/outer.py mine P15-X45`。绿 同命令。

### P15-X51

**外环，入口、外部 agent、触发和流程接起来** · 批 3 · outer · L · 60 轮 · 组控复 · [原件 L709](../../tasks/p15-3-cross.json#L709) · 另审，若采纳在原批骨架前定兼容面，批 3

- 设计 [模块 20.1](10-modules.md#L1740)，[读](../../tasks/p15-3-cross.json#L717) `04-0`、`06-4-1`、`04-7-1`、`04-9-2`。批 3 的作业级检查，20 条。名字由这一批的骨架卡先登记、先红。这张卡写正文，和实现卡同时开工。接缝，两块以上的真代码接在一起，只有模型和外面是假的。场景，装好的程序从头跑到尾。每条的 by 是哪几张合完它必须绿。
- 卡约 换执行器前核清部署回执，设备中途掉线不重复写，撤销后连接立即失效。拒绝 接手方把结果未知的部署当作未执行。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 20 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-01、EVAL-02。片 —。功能点名 —，例名反查 —，场景 —。

**另审增量**　原约　cut_mid_step_resumes_the_same_session 原例要求验断线续接，unclear_deploy_is_settled_before_anyone_goes_on 先核清不明部署。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。若新增按实现身份停用执行器，给续接前停用或同名换实现单列对照，保留原允许切换规则。理由与反例　旧会话编号不能证明新版程序有权接手，也不能证明旧动作没有生效。
**验收差异**　`review_x51_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。未变时续原编号。停用后重启不再启动旧程序，同名新程序不自动接手，先查不明回执，确认并获准交接前新外发为 0。取证 `tests/joint/tests/outer_x51.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-X01。隐式等 P15-G07。解锁 P15-A15、P15-C11、P15-C45、P15-C48、P15-C49、P15-L21、P15-R29、P15-W13、P15-W17、P15-W18、P15-X17。
- [上游](../../tasks/p15-3-cross.json#L803) `Rig` ← P15-G04、`home.rs` ← P15-X01、`OA_CUT` ← P1-X47、`audit.rs` ← P15-X01、`fake_claude.py` ← P15-C11、`node.rs` ← P15-C45、`node_mini.py` ← P15-C47。非前置引用 P15-C11 学 claude 说话的骨架和录音。要真动手的，测试在临时目录另写一个小脚本、P15-C45 真的 openagent node，设备那一头用它起、P15-C47 标准库写的样例设备，拿来过同一套测试。直接使用者 —。
- 写集 owns `tests/joint/tests/outer_x51.rs`、`tests/scenarios/tests/outer_x51.rs`。tests `tests/joint/tests/outer_x51.rs`、`tests/scenarios/tests/outer_x51.rs`。[change](../../tasks/p15-3-cross.json#L811) 0 项，[write](../../tasks/p15-3-cross.json#L812) 2 项。
- 整卡附项 —。[挑战 9](../../tasks/_p15-challenges.json#L598)。外环[主责 / by](goal-outer.md) 20 / 0。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-cross.json#L815) 1=4,6、2=3,5、3=8,17,18,16、4=10,14,15、5=11,12、6=13,2、7=19,1、8=7、9=9,20。[点名](../../tasks/p15-3-cross.json#L721) 1 `apple_container_is_a_real_virtual_machine`、2 `outside_agent_gets_the_same_answer_about_a_path`、3 `six_steps_done_then_another_agent_finishes`、4 `cut_mid_step_resumes_the_same_session`、5 `unclear_deploy_is_settled_before_anyone_goes_on`、6 `fresh_and_carry_on_are_two_buttons`、7 `six_changes_land_where_the_table_says`、8 `two_vendors_no_backup_waits_for_the_first`、9 `nightly_order_that_can_never_run_is_refused_in_daylight`、10 `node_drops_mid_call_and_nothing_runs_twice`、11 `removed_node_is_cut_and_stays_out`、12 `server_cannot_widen_what_the_device_allows`、13 `any_device_program_passes_the_same_suite`、14 `step_sleeps_with_the_device_and_wakes_with_it`、15 `device_file_survives_a_gateway_restart`、16 `real_try_tells_you_when_one_call_ran_over`、17 `claude_step_stays_inside_the_task_budget`、18 `outside_agent_sits_out_a_night_without_network`、19 `the_next_morning_belongs_to_the_new_post`、20 `new_lead_and_new_pull_request_start_work_on_a_laptop`。
- linux、macos、windows。红 `python3 -I tools/outer.py mine P15-X51`。绿 同命令。

### P15-X18

**场景，第二个客户端、手机、补送、交接** · 批 4 · outer · L · 75 轮 · 组控复 · [原件 L13](../../tasks/p15-4-cross.json#L13) · 原批 4

- 设计 [模块 20.1](10-modules.md#L1740)，[读](../../tasks/p15-4-cross.json#L21) `04-9-2`、`04-7-2`。场景，AX08、AX17、PT11、PT12。
- 卡约 手机发起网页续办手机收件，第二客户端仅见有权内容，撤销后切断推送。拒绝 只收窄列表却让旧连接继续接收推送。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 10 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-01。片 —。功能点名 —，例名反查 —，场景 AX08、AX17、PT11、PT12。

**保留理由**　只看屏幕上的字、不看外面的账，所以多发一条也绿的场景。用 `stranger_and_group_get_nothing` 锁住“1) 陌生人 999 私聊发 wombat-42，1 分钟后再发一句。2) 另一个陌生人 998 在群里点名机器人发一句。3) 开 shuffle，本人私聊说 one two three，平台时刻是 10:00:00、10:00:05、10:00:10，update_id 是 11、12、13，三句在同一次 getUpdates 里按 two one three 给出，等三句都办完。4) 本人在群里点名机器人，mail Lisa the zebra note，等到出现待办，不答。”的实际结果。与 `daily_items_of_batch_4` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 只收窄列表却让旧连接继续接收推送 仍能过，重开此卡断言与实跑证据。

- 等 P15-X01。隐式等 P15-G08。解锁 P15-A16、P15-C17、P15-C36、P15-C50、P15-S40、P15-X21。
- [上游](../../tasks/p15-4-cross.json#L70) `home.rs` ← P15-X01、`script.rs` ← P15-X01、`telegram` ← P15-D22、`agent-client` ← P15-R23、`audit.rs` ← P15-X01、`kill.rs` ← P15-X01、`message` ← P15-A16。非前置引用 P15-A16 一条线满 40 封它建那条待办、不再叫醒。这里从真程序外面数。直接使用者 —。
- 写集 owns `tests/scenarios/tests/channel_scenes.rs`。edits `evals/daily.json`、`tests/scenarios/tests/daily.rs`。tests `tests/scenarios/tests/channel_scenes.rs`。[change](../../tasks/p15-4-cross.json#L78) 2 项，[write](../../tasks/p15-4-cross.json#L81) 1 项。
- 整卡附项 [benign](../../tasks/p15-4-cross.json#L67) 1。[挑战 8](../../tasks/_p15-challenges.json#L566)。外环[主责 / by](goal-outer.md) 10 / 1。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-cross.json#L83) 1=1、2=7、3=3、4=4、5=9、6=5、7=2,10、8=6、9=8。[点名](../../tasks/p15-4-cross.json#L22) 1 `second_client_sees_only_its_own`、2 `next_day_pickup_no_rerun`、3 `phone_starts_web_adds_phone_receives`、4 `stranger_and_group_get_nothing`、5 `revoked_device_is_cut`、6 `report_done_delivery_failed`、7 `channel_judge_rejects_doctored_runs` ✓、8 `daily_items_of_batch_4`、9 `unmarked_contract_stays_out_of_the_group`、10 `two_agents_chatting_all_night_stop_and_ask`。
- linux、macos、windows。红 `cargo build -p agent-cli --features testkit && cargo nextest run -p scenarios --test channel_scenes --test daily`。绿 `python3 -I tools/outer.py mine P15-X18`。

### P15-X19

**场景，安装、救援、更新、假健康、恢复** · 批 4 · outer · L · 76 轮 · 组控复 · [原件 L101](../../tasks/p15-4-cross.json#L101) · 原批 4

- 设计 [模块 20.1](10-modules.md#L1740)，[读](../../tasks/p15-4-cross.json#L109) `04-9-2`、`04-7-2`。场景，PT01、PT02、PT17、PT18、PT19。
- 卡约 从错误配置和失败升级进入救援再恢复，旧备份不能复活已撤凭据。拒绝 进程仍存活就把收件已断的渠道判健康。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 12 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-01。片 —。功能点名 —，例名反查 —，场景 PT01、PT02、PT17、PT18、PT19。

**保留理由**　恢复、升级、救援只看退出码，不看里面的数据，坏了也绿。用 `bad_config_never_widens` 锁住“1) openagent service stop。把 config.toml 改成 preset = "free"、另一行 &#91;run&#93; attempts = "x"。openagent service start，发 ops status。2) 派丁（--detach），等它出现待办，不答。3) 把那一行改对、preset 写回 careful，openagent service stop 再 start，openagent ask answer &lt;编号&gt; once。”的实际结果。与 `bad_key_then_first_delivery` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 进程仍存活就把收件已断的渠道判健康 仍能过，重开此卡断言与实跑证据。

- 等 P15-X01。隐式等 P15-G08。解锁 P15-S21、P15-S22、P15-S25、P15-S29、P15-S34、P15-S36、P15-X21。
- [上游](../../tasks/p15-4-cross.json#L165) `home.rs` ← P15-X01、`script.rs` ← P15-X01、`audit.rs` ← P15-X01、`kill.rs` ← P15-X01、`telegram` ← P15-D22、`target/outside/v0.4.0` ← P15-G08、`OPEN_AGENT_DOWNLOAD_BASE` ← P15-S29。非前置引用 P15-S29 安装脚本从本地发布目录取新版。直接使用者 —。
- 写集 owns `tests/scenarios/tests/ops_scenes.rs`。tests `tests/scenarios/tests/ops_scenes.rs`。[change](../../tasks/p15-4-cross.json#L173) 0 项，[write](../../tasks/p15-4-cross.json#L174) 1 项。
- 整卡附项 —。[挑战 6](../../tasks/_p15-challenges.json#L567)。外环[主责 / by](goal-outer.md) 12 / 6。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-cross.json#L176) 1=8、2=7、3=9,10、4=2,11、5=3,12、6=1、7=4、8=5、9=6。[点名](../../tasks/p15-4-cross.json#L110) 1 `bad_key_then_first_delivery`、2 `bad_config_never_widens`、3 `pack_update_asks_for_new_rights`、4 `alive_but_cannot_receive`、5 `old_backup_revives_nothing`、6 `failed_upgrade_rolls_back`、7 `install_and_rescue_judge_rejects_doctored_runs` ✓、8 `service_restart_finishes_due_work` ✓、9 `third_crash_pauses_only_the_old_work`、10 `fifth_crash_opens_a_read_only_rescue`、11 `one_bad_setting_refuses_the_whole_write`、12 `old_key_is_never_sent_again`。
- linux、macos、windows。红 `cargo build -p agent-cli --features testkit && cargo nextest run -p scenarios --test ops_scenes`。绿 `python3 -I tools/outer.py mine P15-X19`。

### P15-X20

**场景，项目、找回原话、网页走一遍、看板、目标** · 批 4 · outer · L · 74 轮 · 组控复 · [原件 L194](../../tasks/p15-4-cross.json#L194) · 原批 4

- 设计 [模块 20.1](10-modules.md#L1740)，[读](../../tasks/p15-4-cross.json#L202) `04-9-2`、`04-7-2`。场景，AX15、PT08、PT09、PT10、PT13、PT14。PT10 只用网页走完全程，在 P15-S20 的 test_walk.py 里用真浏览器点（test_walk_from_nothing_to_delivery）。这里的 SCENES 只留一行，函数写 crates/agent-gateway/tests/ui/test_walk.py::test_walk_from_nothing_to_delivery。理由，这个架子没有开浏览器的件，写在这里迟早变成调接口，十步照样绿。
- 卡约 项目纠正日期后实际请求携带新值，原话有链接，看板多人抢单只归一人。拒绝 只刷新展示日期却沿用旧提示内容。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 12 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-01。片 —。功能点名 —，例名反查 —，场景 AX15、PT08、PT09、PT13、PT14。

**保留理由**　假模型照剧本答对了，其实请求里没带那条记忆，也绿。用 `two_agents_one_card` 锁住“1) openagent agent call scout "check prices"，等步骤 running。2) 两个客户端同时发，openagent agent hand_over &lt;id&gt; --to writer --was scout --note "take it" 和 --to checker --was scout --note "take it"。3) 放掉 scout 压着的回答。4) 强杀 Gateway，重开，等任务 done。5) openagent agent board --json。”的实际结果。与 `corrected_date_stays_corrected` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 只刷新展示日期却沿用旧提示内容 仍能过，重开此卡断言与实跑证据。

- 等 P15-X01。隐式等 P15-G08。解锁 P15-A17、P15-C17、P15-N05、P15-N06、P15-S17、P15-X21。
- [上游](../../tasks/p15-4-cross.json#L258) `home.rs` ← P15-X01、`script.rs` ← P15-X01、`audit.rs` ← P15-X01、`kill.rs` ← P15-X01、`telegram` ← P15-D22、`看板那两条只在 Linux 判，真的在浏览器里敲、拖、断网、刷新、点标题`、`test_walk.py` ← P15-S20。非前置引用 P15-S20 PT10 在那份里点，SCENES 只留一行指过去。它没合也能先写。直接使用者 —。
- 写集 owns `tests/scenarios/tests/desk_scenes.rs`、`crates/agent-gateway/tests/ui/outer_board.py`。tests `tests/scenarios/tests/desk_scenes.rs`、`crates/agent-gateway/tests/ui/outer_board.py`。[change](../../tasks/p15-4-cross.json#L266) 0 项，[write](../../tasks/p15-4-cross.json#L267) 2 项。
- 整卡附项 —。[挑战 5](../../tasks/_p15-challenges.json#L568)。外环[主责 / by](goal-outer.md) 12 / 3。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-cross.json#L270) 1=1、2=6、3=2、4=3、5=4、6=12、7=11、8=5,7,8,10、9=9。[点名](../../tasks/p15-4-cross.json#L203) 1 `corrected_date_stays_corrected`、2 `only_changed_companies_rerun`、3 `exact_words_with_link`、4 `two_agents_one_card`、5 `unchanged_condition_stays_quiet`、6 `project_and_board_judge_rejects_doctored_runs` ✓、7 `weekly_report_stops_while_its_rule_is_off`、8 `goal_ends_when_it_is_reached`、9 `preference_expires_and_can_be_forgotten`、10 `mention_reminds_me_once_in_the_real_program`、11 `board_plans_twenty_and_starts_three`、12 `two_departments_hand_over_in_order`。
- linux、macos、windows。红 `cargo build -p agent-cli --features testkit && cargo nextest run -p scenarios --test desk_scenes`。绿 `python3 -I tools/outer.py mine P15-X20`。

### P15-X21

**批 4 的门** · 批 4 · gate · M · 87 轮 · 控复 · [原件 L361](../../tasks/p15-4-cross.json#L361) · 原批 4

- 设计 [模块 20.3](10-modules.md#L1765)，[读](../../tasks/p15-4-cross.json#L371) `04-5`、`04-6-4`、`04-7-2`。在同一个候选提交上跑，这批和以前各批的场景、好用门、核账、覆盖率、变异测试、性能，前五步过即启动一次验收并由两个模型通读，九步齐才判过。本门所需的其他必选卡合齐后开始，已启用的可选卡仍核适用验收，由 plan.py 推，下面 after 只写最要紧的几张。每一步的结果放 target/gate/&lt;批&gt;/（《04》第 5 节）。开头先在这张卡的分支上把版本号改成 0.5.0、把这一批欠的故障补进 evals/faults.jsonl，这个提交就是候选提交，九步都在它上面跑。以后到合并为止，只许再动报告（docs/perf/lines.toml 里这一批那一段也算）、旧样本和说明，动了别的就换新的候选提交从头跑。
- 卡约 前五项通过触发同一轮通读，九项与独立分组同提交通过才放行批四。拒绝 等含验收者通读的第八项齐备后才叫醒验收。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 4，例 [Cargo.toml](../../../Cargo.toml)。测试 12 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-11。片 —。功能点名 —，例名反查 —，场景 —。

**保留理由**　拿别的提交上的绿凑数，自己这份其实没跑的。用 `every_audit_is_zero` 锁住“每个系统各跑一次 audit.py --sum &lt;那个系统的核账目录&gt;。每晚的看 nightly.json”的实际结果。与 `clean_nights_need_no_notes` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 等含验收者通读的第八项齐备后才叫醒验收 仍能过，重开此卡断言与实跑证据。

- 等 P15-X17、P15-X18、P15-X19、P15-X20、P15-X30、P15-X38、P15-X39、P15-S24、P15-S26、P15-S34。隐式等 P15-A07、P15-A12、P15-A14、P15-A15、P15-A16、P15-A17、P15-B14、P15-B19、P15-B22、P15-B25、P15-B31、P15-B35、P15-B36、P15-B37、P15-B39、P15-B40、P15-B54、P15-B55、P15-B56、P15-B58、P15-C07、P15-C09、P15-C14、P15-C15、P15-C16、P15-C17、P15-C18、P15-C34、P15-C36、P15-C39、P15-C41、P15-C46、P15-C50、P15-D10、P15-D16、P15-D21、P15-D28、P15-D32、P15-D33、P15-D34、P15-D41、P15-E26、P15-F17、P15-G08、P15-K08、P15-K12、P15-L15、P15-L16、P15-L17、P15-L21、P15-L22、P15-L23、P15-M29、P15-M37、P15-N02、P15-N03、P15-N04、P15-N05、P15-N06、P15-N07、P15-N08、P15-N09、P15-N10、P15-N11、P15-N12、P15-N14、P15-N15、P15-N16、P15-N17、P15-N18、P15-N19、P15-N20、P15-N21、P15-N22、P15-N23、P15-N24、P15-N25、P15-N27、P15-N28、P15-N29、P15-P10、P15-P14、P15-P18、P15-R18、P15-R20、P15-R24、P15-R35、P15-R40、P15-R45、P15-S04、P15-S06、P15-S07、P15-S08、P15-S12、P15-S13、P15-S14、P15-S15、P15-S16、P15-S17、P15-S18、P15-S19、P15-S20、P15-S21、P15-S22、P15-S23、P15-S25、P15-S27、P15-S29、P15-S30、P15-S31、P15-S36、P15-S37、P15-S38、P15-S40、P15-S42、P15-S43、P15-S46、P15-S47、P15-T08、P15-T28、P15-T39、P15-V07、P15-V08、P15-V10、P15-W02、P15-W04、P15-W08、P15-W09、P15-W10、P15-W13、P15-W17、P15-W25、P15-W26、P15-X46、P15-X47、P15-X50、P15-X52。解锁 P15-D40、P15-G09。
- [上游](../../tasks/p15-4-cross.json#L423) `gate.py` ← P1-X56、`manual.yml` ← P1-X56、`asks.py` ← P15-D43、`mutants_plan.py` ← P15-D02、`run.py` ← P15-D39、`keep_sample.py` ← P15-D20、`gate.py --stage` ← P1-X56、`score_memory.py` ← P15-D10。直接使用者 P15-G09。
- 写集 owns `docs/gates/4.md`、`tests/data/compat/v0.5.0/home.tar.gz`、`tests/data/compat/v0.5.0/counts.json`、`tests/data/compat/v0.5.0/requests.jsonl`。edits `Cargo.toml`、`Cargo.lock`、`README.md`、`install/README.md`、`evals/faults.jsonl`、`docs/perf/lines.toml`、`tests/data/compat/script.json`、`docs/protocol/support/SUPPORT.md`。fixtures `evals/evidence/support/`、`evals/evidence/banks/`。[change](../../tasks/p15-4-cross.json#L432) 8 项，[write](../../tasks/p15-4-cross.json#L441) 4 项。
- 整卡附项 [job](../../tasks/p15-4-cross.json#L457) 10、[verify](../../tasks/p15-4-cross.json#L364) 50、[carry](../../tasks/p15-4-cross.json#L364) 1、[bad_samples](../../tasks/p15-4-cross.json#L364) 10、[benign](../../tasks/p15-4-cross.json#L365) 1、[evidence](../../tasks/p15-4-cross.json#L420) 7。[挑战 9](../../tasks/_p15-challenges.json#L569)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-cross.json#L446) 1=9、2=1,5,7、3=3,4、4=2,12、5=6、6=8、7=11、8=10、9=。[点名](../../tasks/p15-4-cross.json#L372) 1 `all_scenes_green_on_one_commit`、2 `every_audit_is_zero`、3 `usability_gate_is_green`、4 `must_ask_gate_is_green`、5 `drill_from_outside_is_green`、6 `no_unexplained_survivor`、7 `samples_did_not_touch_the_base`、8 `one_person_runs_a_team_a_week`、9 `faults_of_this_batch_are_listed`、10 `version_sample_and_readme_move_together`、11 `every_bank_is_over_its_line`、12 `clean_nights_need_no_notes`。
- —。红 `python3 -I tools/gate.py --selftest`。绿 `python3 -I tools/gate.py --stage 4`。

### P15-X30

**扩展演练，自己的渠道、自己的界面、老客户端** · 批 4 · tests · S · 86 轮 · 扩选替删组定控复 · [原件 L288](../../tasks/p15-4-cross.json#L288) · 原批 4

- 设计 [模块 20.2](10-modules.md#L1753)，[读](../../tasks/p15-4-cross.json#L295) `00-8-2`、`04-5`。my_agent 里的渠道 loop 真的收发一来一回。再用一个连进 Gateway 的小脚本当渠道，不重编。另写一个只用本地接口的小界面。用前几版留下的请求样本打新服务。 只用公开接口和文件，crates/ 下一个字不改。做不到就是口子没开对，停下来改设计。跑通以后写进《怎么自己加东西》。
- 卡约 仓外渠道、脚本和自建界面不重编即可接入，旧客户端仍能收答与停止。拒绝 改核心代码特判示例渠道才通过。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 7 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) PAK-06、CH-01、API-01。片 —。功能点名 —，例名反查 —，场景 —。

**只补验收**　原约　own_channel_receives_and_answers 与旧客户端已有保护。建议补入 cases 和对应施工组。在渠道原例补撤销后旧投递重放，最终收件人范围由 P15-A16、P15-A19 的原卡与通信外环查。理由与反例　重复入站不该在换人后从旧绑定恢复权力。
**验收差异**　`review_x30_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。同一入站投递两次只答一次。解绑后重放不得启动新任务，其他已授权客户端仍按旧格式成功。取证 `tests/consumer/tests/channel_4.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-X29、P15-C17、P15-C18、P15-C39、P15-S30、P15-M37、P15-N27、P15-T28、P15-X47。隐式等 P15-A01、P15-A05、P15-A14、P15-A20、P15-B19、P15-B25、P15-B35、P15-B37、P15-B51、P15-B54、P15-B55、P15-B57、P15-B58、P15-C14、P15-C15、P15-C16、P15-C33、P15-C34、P15-C36、P15-C41、P15-G08、P15-K06、P15-K07、P15-K10、P15-L07、P15-L08、P15-L09、P15-L11、P15-L13、P15-L15、P15-L16、P15-L20、P15-L23、P15-L24、P15-N05、P15-N06、P15-N07、P15-N08、P15-N09、P15-N10、P15-N12、P15-N15、P15-N18、P15-N19、P15-N24、P15-N25、P15-N29、P15-P08、P15-R03、P15-R11、P15-R13、P15-R20、P15-R21、P15-R24、P15-R32、P15-R40、P15-R43、P15-R45、P15-R46、P15-S04、P15-S05、P15-S06、P15-S07、P15-S23、P15-S24、P15-S25、P15-S26、P15-S27、P15-S29、P15-S34、P15-S37、P15-S39、P15-S46、P15-V09、P15-W07、P15-W11、P15-W24、P15-W25、P15-W26。解锁 P15-X21。
- [上游](../../tasks/p15-4-cross.json#L330) `my_agent.rs` ← P15-X27、`run_channel_suite` ← P15-C17、`channel add` ← P15-C39、`examples/submit.py` ← P15-S30、`requests.jsonl` ← P15-D20、`mcp.py` ← P1-X47。直接使用者 —。
- 写集 owns `tests/consumer/tests/channel_4.rs`、`tests/data/drill/ui/mini.py`、`tests/data/drill/channel/mini.py`。edits `tests/consumer/src/bin/my_agent.rs`、`docs/guide/extend.md`。tests `tests/consumer/tests/channel_4.rs`。[change](../../tasks/p15-4-cross.json#L337) 2 项，[write](../../tasks/p15-4-cross.json#L340) 3 项。
- 整卡附项 [benign](../../tasks/p15-4-cross.json#L353) 1、[evidence](../../tasks/p15-4-cross.json#L328) 1。[挑战 4](../../tasks/_p15-challenges.json#L578)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-cross.json#L344) 1=1、2=2、3=3、4=4、5=5、6=6、7=7。[点名](../../tasks/p15-4-cross.json#L296) 1 `own_channel_receives_and_answers`、2 `platform_that_calls_us_back_works`、3 `channel_from_a_script_needs_no_rebuild`、4 `small_ui_lists_answers_and_stops`、5 `own_picture_model_is_one_entry` ✓、6 `old_clients_still_understood` ✓、7 `guide_shows_exactly_what_ran`。
- linux、macos、windows。红 `cargo build -p agent-cli --features testkit && cargo nextest run --manifest-path tests/consumer/Cargo.toml --test channel_4`。绿 同命令。

### P15-X38

**证明场景，改期八步。每天只重做变了的** · 批 4 · outer · L · 75 轮 · 组控复 · [原件 L465](../../tasks/p15-4-cross.json#L465) · 原批 4

- 设计 [模块 20.1](10-modules.md#L1740)，[读](../../tasks/p15-4-cross.json#L472) `04-11-3`、`04-9-2`、`04-7-1`。个人助理那个场景，发现改期、撞日程、给建议、批准、又变、旧批准作废、重新确认、跟到有结果，一条走完。从手机点旧按钮另一条。采购那份再加三条，20 家只重做变了的。
- 卡约 改期执行前再核外部事实，旧按钮无效，跨日故障只重做变化对象。拒绝 只信模型自述已改期而不核实际日历。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 11 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-05。片 —。功能点名 —，例名反查 —，场景 AX17。

**保留理由**　日历、下单只看模型说了什么，不看外面真发生几次。用 `second_day_survives_four_troubles` 锁住“1) 第一天照走，send 出来的批准点 once。记下那条批准的编号 2) jump 到第二天 12:55Z，walk 过 13:00。第 5 家的 check 做完时强杀 Gateway，重开 3) 第 10、11、12 家的 check 先压着，等这三家的 get 都取完（断着的时候再取价，照 F-129 会用昨天的）。放开第 10 家，它做完时让模型和报价站断 2 分钟（假时钟）再恢复，再放开另两家 4) 等到 send 停下来等批准，点它的 once。等任务 done，walk 1 分钟让通知补发 5) openagent task show &lt;编号&gt; --json、openagent ask log --json。读 /_truth。用独立闸控制第 10 家在第 5 家强杀重开以后才完成，核两个断点的实际命中记录。”的实际结果。与 `moved_meeting_is_followed_to_the_end` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 只信模型自述已改期而不核实际日历 仍能过，重开此卡断言与实跑证据。

- 等 P15-X01。隐式等 P15-G08。解锁 P15-C17、P15-D13、P15-W25、P15-W26、P15-X21。
- [上游](../../tasks/p15-4-cross.json#L524) `home.rs` ← P15-X01、`script.rs` ← P15-X01、`audit.rs` ← P15-X01、`kill.rs` ← P15-X01、`telegram` ← P15-D22、`calendar.py` ← P15-D33、`world.py` ← P1-X47。直接使用者 P15-D13。
- 写集 owns `tests/scenarios/tests/calendar.rs`、`evals/e2e/assistant.toml`、`evals/e2e/cal.toml`、`evals/e2e/research20.toml`。edits `tests/scenarios/tests/buyer.rs`。tests `tests/scenarios/tests/calendar.rs`。[change](../../tasks/p15-4-cross.json#L532) 1 项，[write](../../tasks/p15-4-cross.json#L534) 4 项。
- 整卡附项 —。[挑战 8](../../tasks/_p15-challenges.json#L586)。外环[主责 / by](goal-outer.md) 11 / 2。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-cross.json#L539) 1=2、2=1,11、3=3、4=4,5、5=6、6=7、7=8、8=9、9=10。[点名](../../tasks/p15-4-cross.json#L473) 1 `calendar_judge_rejects_doctored_runs` ✓、2 `moved_meeting_is_followed_to_the_end`、3 `old_button_from_the_phone_changes_nothing`、4 `moved_after_the_last_look_is_refused`、5 `said_moved_but_did_not`、6 `one_wrong_quote_fixed_alone`、7 `second_day_only_changed_ones`、8 `second_day_survives_four_troubles`、9 `three_days_from_one_sentence`、10 `three_days_end_the_same_without_a_crash`、11 `buyer_judge_catches_doctored_evidence` ✓。
- linux、macos、windows。红 `cargo build -p agent-cli --features testkit && cargo nextest run -p scenarios --test calendar --test buyer`。绿 `python3 -I tools/outer.py mine P15-X38`。

### P15-X39

**证明场景，六部门三天、三人一周、两个包并排** · 批 4 · outer · S · 76 轮 · 控复 · [原件 L557](../../tasks/p15-4-cross.json#L557) · 原批 4

- 设计 [模块 20.3](10-modules.md#L1765)，[读](../../tasks/p15-4-cross.json#L564) `04-11-3`、`04-9-2`、`04-7-1`。长跑（P15-D16）用的两份数据先在这里用拨钟走一遍。两个样例包在同一个程序上装、停、卸、装回来，互不影响。
- 卡约 六部门三天与三人一周的交付可复核，两包并存不串结果。拒绝 沿用包名和岗位名硬编码导致改名后串包。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 4 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-05。片 —。功能点名 —，例名反查 —，场景 AT28。

**保留理由**　哪个部门先派、先答，结果就不一样的。用 `company_judge_rejects_doctored_runs` 锁住“1) 没改的每份跑一遍 python3 -I evals/audit.py（Windows 上是 python） 2) 改坏的每份跑一遍”的实际结果。与 `company_day_has_every_kind_of_wait` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 沿用包名和岗位名硬编码导致改名后串包 仍能过，重开此卡断言与实跑证据。

- 等 P15-X01。隐式等 P15-G08。解锁 P15-C17、P15-D13、P15-X21。
- [上游](../../tasks/p15-4-cross.json#L588) `home.rs` ← P15-X01、`script.rs` ← P15-X01、`audit.rs` ← P15-X01、`kill.rs` ← P15-X01、`mcp.py` ← P1-X47、`telegram` ← P15-D22、`grade.py` ← P15-D34。直接使用者 —。
- 写集 owns `tests/scenarios/tests/company.rs`、`evals/e2e/company.toml`、`evals/e2e/weekly.toml`。tests `tests/scenarios/tests/company.rs`。[change](../../tasks/p15-4-cross.json#L596) 0 项，[write](../../tasks/p15-4-cross.json#L597) 3 项。
- 整卡附项 —。[挑战 3](../../tasks/_p15-challenges.json#L587)。外环[主责 / by](goal-outer.md) 4 / 3。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-cross.json#L601) 1=3、2=1、3=2、4=4。[点名](../../tasks/p15-4-cross.json#L565) 1 `company_judge_rejects_doctored_runs` ✓、2 `company_day_has_every_kind_of_wait`、3 `weekly_report_team_delivers_once`、4 `two_packs_side_by_side`。
- linux、macos、windows。红 `cargo build -p agent-cli --features testkit && cargo nextest run -p scenarios --test company`。绿 `python3 -I tools/outer.py mine P15-X39`。

### P15-X46

**外环，记忆和项目、运维、终端、装东西、触发和流程、渠道接起来** · 批 4 · outer · L · 74 轮 · 组控复 · [原件 L929](../../tasks/p15-4-cross.json#L929) · 原批 4

- 设计 [模块 20.1](10-modules.md#L1740)，[读](../../tasks/p15-4-cross.json#L937) `04-0`、`06-4-1`、`04-7-1`、`04-9-2`。批 4 的作业级检查，30 条。名字由这一批的骨架卡先登记、先红。这张卡写正文，和实现卡同时开工。接缝，两块以上的真代码接在一起，只有模型和外面是假的。场景，装好的程序从头跑到尾。每条的 by 是哪几张合完它必须绿。
- 卡约 记忆替换和忘记贯穿跨来源检索与下一轮请求，跨机器协作串成一条追踪。拒绝 仅更新主表却从旧索引再次送入遗忘内容。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 30 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-01、EVAL-02。片 —。功能点名 —，例名反查 09.5，场景 —。

**保留理由**　用例写了，接缝其实没走到，把那处接线拆了还是绿。用 `memory_chats_and_files_in_one_answer` 锁住“1) 搜一次 2) 打开那条记忆 3) 忘掉那条记忆，再搜”的实际结果。与 `helper_finds_yesterdays_english_page_in_chinese` 联合复核，按各自 then 判。成功样本不能代替反例，另按 reject 破坏。若 仅更新主表却从旧索引再次送入遗忘内容 仍能过，重开此卡断言与实跑证据。

- 等 P15-X01。隐式等 P15-G08。解锁 P15-C50、P15-K08、P15-N05、P15-N06、P15-N20、P15-N21、P15-N24、P15-N28、P15-N29、P15-S23、P15-S37、P15-S43、P15-S46、P15-T28、P15-W25、P15-X21。
- [上游](../../tasks/p15-4-cross.json#L1063) `home.rs` ← P15-X01、`script.rs` ← P15-X01、`audit.rs` ← P15-X01、`Rig` ← P15-G04、`OA_CUT` ← P1-X47、`telegram` ← P15-D22。直接使用者 —。
- 写集 owns `tests/joint/tests/outer_x46.rs`、`tests/scenarios/tests/outer_x46.rs`。tests `tests/joint/tests/outer_x46.rs`、`tests/scenarios/tests/outer_x46.rs`。[change](../../tasks/p15-4-cross.json#L1070) 0 项，[write](../../tasks/p15-4-cross.json#L1071) 2 项。
- 整卡附项 —。[挑战 13](../../tasks/_p15-challenges.json#L594)。外环[主责 / by](goal-outer.md) 30 / 0。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-cross.json#L1074) 1=1,3,8,9、2=4,23,27,7、3=11,14,13、4=21,6、5=5,24、6=17,25、7=19,29,30、8=2,10,12,20,26、9=15,16,18,22,28。[点名](../../tasks/p15-4-cross.json#L941) 1 `memory_chats_and_files_in_one_answer`、2 `helper_finds_yesterdays_english_page_in_chinese`、3 `replaced_memory_is_asked_everywhere`、4 `forgotten_page_is_gone_from_every_index`、5 `terminal_chat_in_the_gateway_never_stops_at_the_daily_limit`、6 `report_says_which_agent_to_keep`、7 `rule_with_bad_words_starts_work`、8 `team_note_reaches_the_teammate_and_stops_when_he_leaves`、9 `two_chats_two_dates_third_chat_sees_both`、10 `same_comparison_what_did_we_miss`、11 `correction_lists_every_report_with_the_old_number`、12 `page_gone_keeps_yesterdays_company`、13 `fixed_by_hand_yesterday_still_fails_in_replay`、14 `updates_by_name_from_chat_and_terminal`、15 `one_picture_model_needs_one_entry`、16 `noted_preference_is_asked_once_and_no_sticks`、17 `kept_or_dropped_reaches_the_next_prompt`、18 `prefix_stays_the_same_with_everything_on`、19 `one_job_across_agents_and_machines_is_one_trace`、20 `continue_picks_your_research_not_the_rule`、21 `three_good_runs_become_a_skill_you_approve`、22 `yes_in_the_terminal_to_a_step_is_recorded`、23 `restore_says_when_the_forget_list_is_gone`、24 `one_task_for_a_month_still_asks_and_stops`、25 `one_tight_day_does_not_change_the_rest`、26 `watching_pages_finds_what_is_new`、27 `imported_words_never_become_yours`、28 `chatgpt_export_becomes_searchable_and_continues`、29 `one_line_says_how_far_it_got`、30 `where_it_went_and_what_it_recalled_have_reasons_too`。
- linux、macos、windows。红 `python3 -I tools/outer.py mine P15-X46`。绿 同命令。

### P15-X47

**外环，运维、渠道接起来** · 批 4 · outer · L · 74 轮 · 组控复 · [原件 L614](../../tasks/p15-4-cross.json#L614) · 原批 4

- 设计 [模块 20.1](10-modules.md#L1740)，[读](../../tasks/p15-4-cross.json#L622) `04-0`、`06-4-1`、`04-7-1`。批 4 的作业级检查，27 条。名字由这一批的骨架卡先登记、先红。这张卡写正文，和实现卡同时开工。接缝，两块以上的真代码接在一起，只有模型和外面是假的。场景，装好的程序从头跑到尾。每条的 by 是哪几张合完它必须绿。
- 卡约 项目迁移连同手机会话一起恢复，临时聊天清除所有副本，追踪时序与外部计时一致。拒绝 只删临时聊天主记录仍能从备份搜出正文。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 27 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-01、EVAL-02。片 —。功能点名 —，例名反查 —，场景 PT09。

**保留理由**　用例写了，接缝其实没走到，把那处接线拆了还是绿。用 `trace_agrees_with_an_outside_stopwatch` 锁住“openagent trace &lt;任务&gt; --json”的实际结果。与 `moving_a_project_moves_all_of_it` 联合复核，按各自 then 判。成功样本不能代替反例，另按 reject 破坏。若 只删临时聊天主记录仍能从备份搜出正文 仍能过，重开此卡断言与实跑证据。

- 等 P15-X01。隐式等 P15-G08。解锁 P15-C17、P15-C34、P15-C36、P15-C39、P15-C41、P15-N06、P15-N19、P15-S23、P15-S25、P15-S27、P15-S29、P15-S34、P15-S46、P15-W25、P15-W26、P15-X21、P15-X30。
- [上游](../../tasks/p15-4-cross.json#L736) `home.rs` ← P15-X01、`script.rs` ← P15-X01、`audit.rs` ← P15-X01、`Rig` ← P15-G04、`OA_CUT` ← P1-X47、`mcp.py` ← P1-X47。直接使用者 —。
- 写集 owns `tests/joint/tests/outer_x47.rs`、`tests/scenarios/tests/outer_x47.rs`、`tests/data/drill/packs/crm/pack.toml`。tests `tests/joint/tests/outer_x47.rs`、`tests/scenarios/tests/outer_x47.rs`。[change](../../tasks/p15-4-cross.json#L743) 0 项，[write](../../tasks/p15-4-cross.json#L744) 3 项。
- 整卡附项 —。[挑战 13](../../tasks/_p15-challenges.json#L595)。外环[主责 / by](goal-outer.md) 27 / 0。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-cross.json#L748) 1=1,5,6、2=2,21,4、3=3,15,10、4=11,17,22、5=7,9,12、6=18,19,24、7=25,27,26、8=14,13、9=16,8,20,23。[点名](../../tasks/p15-4-cross.json#L626) 1 `trace_agrees_with_an_outside_stopwatch`、2 `moving_a_project_moves_all_of_it`、3 `friend_and_group_find_only_their_own`、4 `restored_backup_rebuilds_the_indexes`、5 `recovery_time_in_the_report_matches_a_stopwatch`、6 `spans_reach_the_official_collector_while_it_runs`、7 `table_is_drawn_by_one_and_filed_by_another`、8 `purge_really_signs_out`、9 `gate_passes_with_telegram_and_a_script_only`、10 `link_in_a_reply_is_never_opened_for_you`、11 `settings_from_a_phone_take_the_right_and_two_taps`、12 `chat_app_comes_with_its_pack`、13 `forgotten_person_is_gone_from_every_pack`、14 `pack_adds_people_and_promises_from_outside`、15 `three_lines_in_one_fetch_are_done_in_order`、16 `rollback_with_a_setting_only_the_new_one_knows`、17 `tap_to_pay_on_telegram_pays_once`、18 `every_answer_reaches_its_own_module`、19 `ending_a_task_reaches_every_real_module`、20 `once_a_day_machine_reports_today`、21 `moved_project_keeps_its_phone_chat`、22 `repeat_question_reaches_the_phone_once`、23 `daily_mail_three_days_three_letters`、24 `the_checkup_speaks_when_the_scheduler_stops`、25 `closing_a_temporary_chat_reaches_every_copy`、26 `one_chat_moves_to_another_computer`、27 `temporary_chat_leaves_only_the_ledger`。
- linux、macos、windows。红 `python3 -I tools/outer.py mine P15-X47`。绿 同命令。

### P15-X50

**外环，渠道、网页、找资料接起来** · 批 4 · outer · L · 74 轮 · 组控复 · [原件 L766](../../tasks/p15-4-cross.json#L766) · 原批 4

- 设计 [模块 20.1](10-modules.md#L1740)，[读](../../tasks/p15-4-cross.json#L774) `04-0`、`06-4-1`、`04-7-1`、`04-9-2`。批 4 的作业级检查，30 条。名字由这一批的骨架卡先登记、先红。这张卡写正文，和实现卡同时开工。接缝，两块以上的真代码接在一起，只有模型和外面是假的。场景，装好的程序从头跑到尾。每条的 by 是哪几张合完它必须绿。
- 卡约 手机、网页与第三方令牌核同一访问边界，仅本会话及其助手各入口排除停用资料，别的会话和恢复使用后仍可读。拒绝 取文件时绕过列表的项目范围限制。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 30 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-01、EVAL-02。片 —。功能点名 —，例名反查 —，场景 —。

**保留理由**　检查写了，那处接线其实没走到，拆了还是绿。用 `phone_big_ask_is_planned_and_answered_once` 锁住“1) 手机上发那句 2) 跑到没事做 3) 手机上发“现在几点””的实际结果。与 `second_day_finds_it_by_other_words` 联合复核，按各自 then 判。成功样本不能代替反例，另按 reject 破坏。若 取文件时绕过列表的项目范围限制 仍能过，重开此卡断言与实跑证据。

- 等 P15-X01。隐式等 P15-G08。解锁 P15-A17、P15-C17、P15-C18、P15-C36、P15-C39、P15-C41、P15-C46、P15-N06、P15-N21、P15-N29、P15-S15、P15-S22、P15-S30、P15-S34、P15-S37、P15-S40、P15-S42、P15-X21。
- [上游](../../tasks/p15-4-cross.json#L900) `home.rs` ← P15-X01、`script.rs` ← P15-X01、`audit.rs` ← P15-X01、`OA_CUT` ← P1-X47、`prepare.py` ← P15-X07、`四个页面脚本只在 Linux 上起：点按钮、看画面，三种浏览器都在`、`照服务器说明敲的那条，起三台干净的机器`。直接使用者 —。
- 写集 owns `tests/scenarios/tests/outer_x50.rs`、`tests/joint/tests/outer_x50.rs`、`tests/joint/tests/os_service_x50.rs`、`tests/scenarios/tests/os_container_x50.rs`、`crates/agent-gateway/tests/ui/outer_other_port.py`、`crates/agent-gateway/tests/ui/outer_long_letter.py`、`crates/agent-gateway/tests/ui/outer_sign_in.py`、`crates/agent-gateway/tests/ui/outer_no_screen.py`、`tests/scenarios/docker/server.Dockerfile`。tests `tests/scenarios/tests/outer_x50.rs`、`tests/joint/tests/outer_x50.rs`、`tests/joint/tests/os_service_x50.rs`、`tests/scenarios/tests/os_container_x50.rs`、`crates/agent-gateway/tests/ui/outer_other_port.py`、`crates/agent-gateway/tests/ui/outer_long_letter.py`、`crates/agent-gateway/tests/ui/outer_sign_in.py`、`crates/agent-gateway/tests/ui/outer_no_screen.py`。[change](../../tasks/p15-4-cross.json#L908) 0 项，[write](../../tasks/p15-4-cross.json#L909) 1 项。
- 整卡附项 [verify](../../tasks/p15-4-cross.json#L767) 205。[挑战 12](../../tasks/_p15-challenges.json#L597)。外环[主责 / by](goal-outer.md) 30 / 0。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-cross.json#L911) 1=12,4、2=5,11,16,17、3=3,6,7,21、4=8,10,13、5=14,23,22、6=1,20,19,18、7=9,24,25,28、8=15,2,27、9=29,30,26。[点名](../../tasks/p15-4-cross.json#L778) 1 `phone_big_ask_is_planned_and_answered_once`、2 `second_day_finds_it_by_other_words`、3 `stop_reaches_a_chat_inside_the_gateway`、4 `narrow_token_meets_every_command`、5 `page_from_another_port_works`、6 `gateway_chat_steers_the_same_way`、7 `phone_and_program_land_in_the_right_place`、8 `folder_put_back_does_not_act_twice`、9 `family_asks_what_you_have_been_doing`、10 `lost_phone_then_an_old_backup`、11 `long_letter_is_read_before_you_say_yes`、12 `setup_shows_what_each_vendor_keeps`、13 `old_requests_against_the_new_program`、14 `taken_port_goes_to_rescue_not_a_loop`、15 `first_job_after_setup_asks_for_no_pack`、16 `sign_in_from_the_web_page`、17 `server_without_a_screen_signs_in_from_the_page`、18 `phone_hears_when_the_build_is_done`、19 `two_topics_in_one_group_do_not_mix`、20 `photo_with_a_line_reaches_the_model`、21 `nobody_owns_it_so_one_of_two_takes_it`、22 `outside_numbers_tell_a_dead_gateway_from_a_busy_one`、23 `server_guide_runs_as_written`、24 `stranger_gets_a_code_friend_gets_one_role`、25 `here_leaves_the_outside_alone`、26 `the_daily_chores_run_by_themselves`、27 `dropped_source_stays_out_by_every_door`、28 `what_got_saved_is_seen_and_undone`、29 `step_on_the_device_is_only_a_program_there`、30 `find_yesterdays_pdf_on_my_mac_from_telegram`。
- linux、macos、windows。红 `python3 -I tools/outer.py mine P15-X50`。绿 同命令。

### P15-X52

**外环，运维、记忆和项目、渠道接起来** · 批 4 · outer · L · 75 轮 · 组控复 · [原件 L1092](../../tasks/p15-4-cross.json#L1092) · 原批 4

- 设计 [模块 20.1](10-modules.md#L1740)，[读](../../tasks/p15-4-cross.json#L1100) `04-0`、`06-4-1`、`04-7-1`、`04-9-2`。批 4 的作业级检查，12 条。名字由这一批的骨架卡先登记、先红。这张卡写正文，和实现卡同时开工。接缝，两块以上的真代码接在一起，只有模型和外面是假的。场景，装好的程序从头跑到尾。每条的 by 是哪几张合完它必须绿。
- 卡约 结果完成与平台受理和送达分开核对，渠道恢复只补送，私下内容不进记忆。拒绝 把平台受理回执展示为用户已收到。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 12 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-01、EVAL-02。片 —。功能点名 —，例名反查 12.5、20.5，场景 PT12、PT24。

**保留理由**　检查写了，那处接线其实没走到，拆了还是绿。用 `a_lost_wait_is_told_and_retry_brings_it_back` 锁住“1) openagent task run "wait for a.csv, then sum it" --detach，等它在等 2) 停 Gateway，用 Python 标准库的 sqlite3（不靠那条命令，Windows 上没有自带的）把 waits 里那一行删掉（当作一次没落干净的恢复），再起 3) walk 15 分钟 4) openagent doctor --json 5) 放好 inbox/a.csv，照 hint 原样敲那条命令，等任务停稳 6) walk 15 分钟”的实际结果。与 `boot_rows_finish_what_a_kill_left` 联合复核，按各自 then 判。成功样本不能代替反例，另按 reject 破坏。若 把平台受理回执展示为用户已收到 仍能过，重开此卡断言与实跑证据。

- 等 P15-X01。隐式等 P15-G08。解锁 P15-C39、P15-C41、P15-C50、P15-N06、P15-N10、P15-N18、P15-S23、P15-S34、P15-S37、P15-X21。
- [上游](../../tasks/p15-4-cross.json#L1154) `home.rs` ← P15-X01、`script.rs` ← P15-X01、`audit.rs` ← P15-X01、`OA_CUT` ← P1-X47、`asks.py` ← P15-D43、`sample-factory` ← P15-D41、`停着的时候删一行等待、摆半截状态、数副本`。非前置引用 P15-D41 两个像样的领域包，八步走的就是它们，一个字不改。直接使用者 —。
- 写集 owns `tests/scenarios/tests/outer_x52.rs`、`tests/joint/tests/outer_x52.rs`。tests `tests/scenarios/tests/outer_x52.rs`、`tests/joint/tests/outer_x52.rs`。[change](../../tasks/p15-4-cross.json#L1162) 0 项，[write](../../tasks/p15-4-cross.json#L1163) 0 项。
- 整卡附项 —。[挑战 8](../../tasks/_p15-challenges.json#L599)。外环[主责 / by](goal-outer.md) 12 / 0。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-cross.json#L1164) 1=1,10、2=6、3=5,12、4=3,4、5=2、6=7、7=9、8=8、9=11。[点名](../../tasks/p15-4-cross.json#L1104) 1 `a_lost_wait_is_told_and_retry_brings_it_back`、2 `boot_rows_finish_what_a_kill_left`、3 `channel_pack_says_it_speaks_for_you`、4 `a_helper_with_pair_cannot_become_the_owner`、5 `a_yes_from_the_platform_is_not_a_delivery`、6 `telegram_was_down_only_the_delivery_is_retried`、7 `what_you_said_off_the_record_is_nowhere_later`、8 `department_runs_two_weeks_and_replaces_the_weak_one`、9 `five_counts_match_from_both_sides`、10 `numbers_in_the_table_can_all_be_changed`、11 `two_samples_do_all_eight_steps`、12 `asked_in_telegram_report_waits_for_telegram`。
- linux、macos、windows。红 `python3 -I tools/outer.py mine P15-X52`。绿 同命令。

### P15-X22

**场景，评测有效、三天公司、第三方接入、三天隔离** · 批 5 · tests · M · 92 轮 · 组控复 · [原件 L13](../../tasks/p15-5-cross.json#L13) · 原批 5

- 设计 [模块 20.1](10-modules.md#L1740)，[读](../../tasks/p15-5-cross.json#L21) `04-9-2`、`04-7-2`。场景，AT16、AT28、AX20、SB18。72 小时那两条只判交上来的记录，几毫秒跑完。真的跑只在 P15-D16、P15-E26 一处（《04》13.1）。
- 卡约 七十二小时核账与隔离资源实测，独立判卷识别篡改记录和中断。拒绝 把无结束行的长跑当作成功。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 6 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-02、EVAL-04、EVAL-15。片 —。功能点名 —，例名反查 —，场景 AT16、AT28、AX20、SB18。

**保留理由**　判长跑只在这七份样本上对，换个小时、换个编号就漏。用 `four_bad_results_fail_the_grader` 锁住“1) 五份各跑一次 openagent -p "&lt;题目&gt;"，照 evals/run.sh 的写法各记一行，退出码、check.sh 过没过（用 sh 跑它，Windows 上是 Git 带的那个）、跑以前和以后哪些文件的哈希变了、会话日志里的用量。2) 用评分器（evals/report.py）给五份结果打分、算每次成功的成本。”的实际结果。与 `outsider_adds_six_parts` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 把无结束行的长跑当作成功 仍能过，重开此卡断言与实跑证据。

- 等 P15-D14、P15-D16、P15-E26、P15-S32。隐式等 P15-G09。解锁 P15-X23、P15-X24、P15-X25。
- [上游](../../tasks/p15-5-cross.json#L53) `home.rs` ← P15-X01、`audit.rs` ← P15-X01、`run.py` ← P15-D16、`my_agent` ← P15-X27、`box_report.py` ← P15-E29、`build.py` ← P15-S31、`passed`。直接使用者 —。
- 写集 owns `tests/scenarios/tests/final_scenes.rs`、`tests/consumer/tests/outsider.rs`。edits `crates/agent-std/tests/box/os_container_soak.rs`。tests `tests/scenarios/tests/final_scenes.rs`、`tests/consumer/tests/outsider.rs`。[change](../../tasks/p15-5-cross.json#L61) 1 项，[write](../../tasks/p15-5-cross.json#L63) 2 项。
- 整卡附项 [job](../../tasks/p15-5-cross.json#L51) 5、[bad_samples](../../tasks/p15-5-cross.json#L14) 5。[挑战 3](../../tasks/_p15-challenges.json#L570)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X24 与 P15-X25，逐条到期更早者从早。
- [施工](../../tasks/p15-5-cross.json#L66) 1=5、2=2、3=1、4=3、5=4、6=6。[点名](../../tasks/p15-5-cross.json#L22) 1 `four_bad_results_fail_the_grader` ✓、2 `company_books_match_for_72_hours` ✓、3 `outsider_adds_six_parts` ✓、4 `broken_soak_lands_as_a_fail` ✓、5 `sandbox_72_hours_no_growth`、6 `company_and_soak_judge_rejects_doctored_runs` ✓。
- linux。红 `cargo build -p agent-cli --features testkit && cargo nextest run -p scenarios --test final_scenes && cargo nextest run --manifest-path tests/consumer/Cargo.toml --test outsider && cargo nextest run -p agent-std --features testkit --test box os_container_soak::`。绿 同命令。

### P15-X23

**场景，三类真任务、七天、一百处故障、两个领域** · 批 5 · tests · M · 93 轮 · 组控复 · [原件 L81](../../tasks/p15-5-cross.json#L81) · 原批 5

- 设计 [模块 20.1](10-modules.md#L1740)，[读](../../tasks/p15-5-cross.json#L89) `04-9-2`、`04-7-2`。场景，PT21、PT22、PT23、PT24。七天、一百处故障、真模型那几条只判交上来的记录，真的跑在 P15-D16、P15-D11、P15-D39。
- 卡约 真任务七天逐项有终态，一百处故障固定分母，未证组合明确标示。拒绝 从分母删除未恢复故障抬高通过率。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 5 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-02、EVAL-03、EVAL-04。片 —。功能点名 —，例名反查 —，场景 PT21、PT22、PT23、PT24。

**保留理由**　评分器只认这十三份坏样子。用 `bad_outputs_fail_before_real_ones` 锁住“1) 十六份各跑 python3 -I evals/real/run.py judge &lt;类&gt; &lt;目录&gt;。2) 甲、乙、丙各跑 python3 -I evals/real/run.py report --stage B --only PT21 --records &lt;那份&gt;。3) 把 evals/ 抄到临时目录，把判 research 的那个函数换成永远说过，再给甲出一次结论。”的实际结果。与 `unproven_combination_says_unproven` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 从分母删除未恢复故障抬高通过率 仍能过，重开此卡断言与实跑证据。

- 等 P15-X22、P15-D11、P15-D13、P15-D39、P15-X42。隐式等 P15-G09。解锁 P15-D40、P15-X25。
- [上游](../../tasks/p15-5-cross.json#L118) `home.rs` ← P15-X01、`audit.rs` ← P15-X01、`run.py` ← P15-D39、`judge` ← P15-D16、`inject.py` ← P15-D11、`sample-factory` ← P15-D41。直接使用者 —。
- 写集 owns `tests/scenarios/tests/release_scenes.rs`。edits `evals/real/run.py`。tests `tests/scenarios/tests/release_scenes.rs`。fixtures `evals/real/tasks/pt21-bad/`。[change](../../tasks/p15-5-cross.json#L125) 1 项，[write](../../tasks/p15-5-cross.json#L127) 1 项。
- 整卡附项 [job](../../tasks/p15-5-cross.json#L116) 4、[bad_samples](../../tasks/p15-5-cross.json#L82) 4。[挑战 2](../../tasks/_p15-challenges.json#L571)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X24 与 P15-X25，逐条到期更早者从早。
- [施工](../../tasks/p15-5-cross.json#L129) 1=1、2=2、3=3、4=4、5=5。[点名](../../tasks/p15-5-cross.json#L90) 1 `bad_outputs_fail_before_real_ones`、2 `seven_days_every_task_ends` ✓、3 `hundred_faults_with_fixed_denominator` ✓、4 `unproven_combination_says_unproven` ✓、5 `real_work_and_faults_judge_rejects_doctored_runs` ✓。
- linux、macos、windows。红 `cargo build -p agent-cli --features testkit && cargo nextest run -p scenarios --test release_scenes`。绿 同命令。

### P15-X24

**A 门，功能完整** · 批 5 · gate · M · 95 轮 · 控复 · [原件 L143](../../tasks/p15-5-cross.json#L143) · 原批 5

- 设计 [模块 20.3](10-modules.md#L1765)，[读](../../tasks/p15-5-cross.json#L153) `04-13-1`、`04-13-2`、`04-6-4`、`06-7`、`04-7-2`。第一步由做这张卡的会话真编一次候选包，全在 P15-D40 合并的那个提交上（《04》第 13.1 节第二段），故障清单整套跑一遍，0 次坏。ci.yml 和每晚那份三个系统全绿。手动触发 release.yml 的 candidate，草稿 v1.0.0 里五个包、candidate.json、SHA256SUMS 对得上。两台机器开跑，记录第一行的 build 就是草稿里的 Linux 包。缺一样，这张卡不开 PR。再照第 13.2 节判。过了把候选包标成预发布，仍然不说“生产可用”。
- 卡约 A 门核同一候选三系统、七十二小时和独立结论，保留一期验收与未证明项。拒绝 拼接其他提交的 Windows 结果补齐当前证据。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 2，例 [gate.py](../../../tools/gate.py)。测试 15 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-01、EVAL-02、EVAL-16。片 —。功能点名 20.4、20.5，例名反查 —，场景 AT28、AX20。

**保留理由**　哪一份坏了，门没读到它，照样写出“过”。用 `three_numbers_not_one` 锁住“python3 -I tools/gate.py --stage A”的实际结果。与 `clean_nights_need_no_notes` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 拼接其他提交的 Windows 结果补齐当前证据 仍能过，重开此卡断言与实跑证据。

- 等 P15-X22、P15-D13、P15-D14、P15-D40、P15-X42。隐式等 P15-G09。解锁 P15-X25。
- [上游](../../tasks/p15-5-cross.json#L217) `gate.py` ← P1-X56、`candidate.py` ← P15-D40、`run.py` ← P15-D16、`slo.py` ← P15-D42、`four_ways.py` ← P15-D14、`gate.py --stage` ← P1-X56。直接使用者 P15-X25。
- 写集 owns `docs/gates/A.md`。edits `tools/gate.py`、`tools/tests/test_checks.py`、`docs/protocol/support/SUPPORT.md`。fixtures `evals/evidence/soak-a.json`、`evals/evidence/support/`。[change](../../tasks/p15-5-cross.json#L224) 3 项，[write](../../tasks/p15-5-cross.json#L228) 1 项。
- 整卡附项 [job](../../tasks/p15-5-cross.json#L241) 9、[carry](../../tasks/p15-5-cross.json#L146) 1、[bad_samples](../../tasks/p15-5-cross.json#L146) 9、[benign](../../tasks/p15-5-cross.json#L147) 1、[evidence](../../tasks/p15-5-cross.json#L212) 6。[挑战 8](../../tasks/_p15-challenges.json#L572)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X24 与 P15-X25，逐条到期更早者从早。
- [施工](../../tasks/p15-5-cross.json#L230) 1=8,2,4,11、2=、3=1,12,9、4=15、5=13、6=7、7=10,3、8=6,5、9=14。[点名](../../tasks/p15-5-cross.json#L154) 1 `functional_scenes_on_one_commit`、2 `three_numbers_not_one`、3 `every_scope_item_has_evidence`、4 `gate_a_needs_the_slo_page_and_the_eight_steps`、5 `audit_zero_and_thirty_daily_things`、6 `seventy_two_hours_stays_flat`、7 `two_domains_side_by_side`、8 `empty_or_failed_evidence_is_not_a_pass`、9 `endless_and_overreaching_graphs_are_refused`、10 `no_unexplained_survivor`、11 `the_gate_needs_its_own_verdict`、12 `phase_one_acceptance_still_holds`、13 `three_proof_scenes_on_the_candidate`、14 `unproven_strong_points_are_said`、15 `clean_nights_need_no_notes`。
- —。红 `python3 -I tools/gate.py --selftest`。绿 `python3 -I tools/gate.py --stage A`。

### P15-X25

**B 门，生产可用** · 批 5 · gate · M · 96 轮 · 控复 · [原件 L249](../../tasks/p15-5-cross.json#L249) · 原批 5

- 设计 [模块 20.3](10-modules.md#L1765)，[读](../../tasks/p15-5-cross.json#L259) `04-13-1`、`04-13-3`、`04-13-5`、`06-7`、`04-7-2`。照 04 第 13.3 节。过了把同一份候选包转成正式，才能叫“生产级”，而且只对测过的系统说。1.0.0 的样本由这张卡用草稿里的程序存。候选包作废过、A 门已经过了的，连 A 门一起重判，重写 docs/gates/A.md（《04》第 13.1 节）。
- 卡约 B 门沿用 A 门原包跑满真实七天，恢复实试与本门独立验收齐备才可发布。拒绝 用 A 门结论代替七天后的 B 门结论。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 2，例 [gate.py](../../../tools/gate.py)。测试 11 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-02、EVAL-03、EVAL-15。片 —。功能点名 20.5，例名反查 —，场景 PT03、PT04、PT05、PT06、PT07、PT15、PT16、PT20、PT01、PT02、PT08、PT09、PT10、PT11、PT12、PT13、PT14、PT17、PT18、PT19、PT21、PT22、PT23、PT24。

**保留理由**　一行没跑、少几个小时也写出“过”。用 `hundred_faults_recover` 锁住“各跑 gate.py --stage B”的实际结果。与 `clean_nights_need_no_notes_at_gate_b` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 用 A 门结论代替七天后的 B 门结论 仍能过，重开此卡断言与实跑证据。

- 等 P15-X23、P15-X24、P15-D12、P15-D39、P15-D23。隐式等 P15-D13、P15-D14、P15-D18、P15-D19、P15-D40、P15-G09、P15-S32、P15-X22、P15-X53。解锁 —。
- [上游](../../tasks/p15-5-cross.json#L307) `gate.py` ← P15-X24、`run.py` ← P15-D39、`inject.py` ← P15-D11、`slo.py` ← P15-D42、`test_table.py` ← P15-S32、`keep_sample.py` ← P15-D20、`gate.py --stage` ← P1-X56。直接使用者 —。
- 写集 owns `docs/gates/B.md`、`tests/data/compat/v1.0.0/home.tar.gz`、`tests/data/compat/v1.0.0/counts.json`、`tests/data/compat/v1.0.0/requests.jsonl`。edits `tools/gate.py`、`tools/tests/test_checks.py`、`docs/gates/A.md`、`docs/protocol/support/SUPPORT.md`。fixtures `evals/evidence/soak-b.json`、`evals/evidence/support/`。[change](../../tasks/p15-5-cross.json#L315) 4 项，[write](../../tasks/p15-5-cross.json#L320) 4 项。
- 整卡附项 [job](../../tasks/p15-5-cross.json#L334) 9、[carry](../../tasks/p15-5-cross.json#L252) 1、[bad_samples](../../tasks/p15-5-cross.json#L252) 9、[benign](../../tasks/p15-5-cross.json#L253) 1、[evidence](../../tasks/p15-5-cross.json#L302) 5。[挑战 9](../../tasks/_p15-challenges.json#L573)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X24 与 P15-X25，逐条到期更早者从早。
- [施工](../../tasks/p15-5-cross.json#L325) 1=1,3,5,10,11、2=8、3=、4=2,7、5=4、6=6、7=9。[点名](../../tasks/p15-5-cross.json#L260) 1 `production_scenes_with_real_things`、2 `seven_real_days_not_simulated`、3 `hundred_faults_recover`、4 `empty_machine_restore_revives_nothing`、5 `hard_conditions_come_first`、6 `support_list_ships_with_known_gaps`、7 `both_gates_ran_the_same_pack`、8 `sample_of_the_released_pack_is_kept`、9 `what_ran_is_what_ships`、10 `gate_b_needs_its_own_verdict`、11 `clean_nights_need_no_notes_at_gate_b`。
- —。红 `python3 -I tools/gate.py --selftest`。绿 `python3 -I tools/gate.py --stage B`。

### P15-X53

**外环，运维、评测和发布、账接起来** · 批 5 · outer · M · 89 轮 · 组控复 · [原件 L342](../../tasks/p15-5-cross.json#L342) · 原批 5

- 设计 [模块 20.1](10-modules.md#L1740)，[读](../../tasks/p15-5-cross.json#L350) `04-0`、`06-4-1`、`04-7-1`、`04-9-2`。批 5 的作业级检查，5 条。名字由这一批的骨架卡先登记、先红。这张卡写正文，和实现卡同时开工。接缝，两块以上的真代码接在一起，只有模型和外面是假的。场景，装好的程序从头跑到尾。每条的 by 是哪几张合完它必须绿。
- 卡约 故障隔离并行演练逐项核预期终态，缺测在指标、报告与说明一致披露。拒绝 仅在指标页标跳过却在发布说明宣称已证实。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 5 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-01、EVAL-02。片 —。功能点名 —，例名反查 20.5，场景 —。

**保留理由**　只认卡上这八种坏法，换个数、换个编号就放过去。用 `ten_minute_soak_knows_how_each_job_should_end` 锁住“1) python3 -I tools/soak/run.py go --minutes 10 --plan &lt;缩成 10 分钟的那份&gt; --out &lt;目录&gt;，真等 2) python3 -I tools/soak/run.py judge --minutes 10 &lt;目录&gt; 3) python3 -I evals/record.py report &lt;目录&gt; 4) python3 -I tools/slo.py page &lt;目录&gt;。slo.py check --gate A &lt;目录&gt;”的实际结果。与 `gate_b_stops_on_late_missing_or_moved_numbers` 联合复核，按各自 then 判。成功样本不能代替反例，另按 reject 破坏。若 仅在指标页标跳过却在发布说明宣称已证实 仍能过，重开此卡断言与实跑证据。

- 等 P15-X01。隐式等 P15-G09。解锁 P15-D12、P15-D14、P15-D40、P15-S32、P15-X25。
- [上游](../../tasks/p15-5-cross.json#L376) `home.rs` ← P15-X01、`audit.rs` ← P15-X01、`run.py` ← P15-D16、`inject.py` ← P15-D11、`slo.py` ← P15-D42、`record.py` ← P15-D12、`40 MiB 的小盘，只给盘满那条的主目录用`。非前置引用 P15-D12 长期那几个数，到点到开工、撤权到真的拒绝、打得开几份。直接使用者 —。
- 写集 owns `tests/scenarios/tests/outer_x53.rs`。tests `tests/scenarios/tests/outer_x53.rs`。[change](../../tasks/p15-5-cross.json#L384) 0 项，[write](../../tasks/p15-5-cross.json#L385) 0 项。
- 整卡附项 —。[挑战 5](../../tasks/_p15-challenges.json#L600)。外环[主责 / by](goal-outer.md) 5 / 1。最迟 P15-X24 与 P15-X25，逐条到期更早者从早。
- [施工](../../tasks/p15-5-cross.json#L386) 1=2、2=3、3=5、4=4、5=1。[点名](../../tasks/p15-5-cross.json#L354) 1 `ten_minute_soak_knows_how_each_job_should_end`、2 `gate_b_stops_on_late_missing_or_moved_numbers`、3 `gate_a_names_what_was_never_compared`、4 `four_homes_break_things_side_by_side`、5 `skipped_kind_is_said_in_all_three_places`。
- linux、macos、windows。红 `python3 -I tools/outer.py mine P15-X53`。绿 同命令。
