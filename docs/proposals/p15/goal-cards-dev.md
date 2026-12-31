# dev · 42 张主记录

[首页](goal.md) · [字段规则与全卡索引](goal-index.md) · [执行模板](goal-execute.md) · [依赖](goal-schedule.md) · [专题](goal-eval.md)

取 c5a21d0。条目中的“验收差异”是审议编号，纠正文义优先沿用原例，提议增量未生效。按原文件内 cases 从 1 开始，施工一栏左边为步骤，右边为用例位置，✓ 为原 expect: pass。点原件看完整输入和步骤，不以转述重写期望。

### P15-D01

**小试验作业。先试 SQLite** · 批 0 · tests · S · 已合 · 控复 · [原件 L12](../../tasks/p15-0-dev.json#L12) · 批零验收核档

- 设计 [模块 19.1](10-modules.md#L1698)，[读](../../tasks/p15-0-dev.json#L20) `04-12`、`05-5-3`。批 1 的骨架定形之前先跑的试验都放这里，手动触发，跑完把结论写进决定记录。这张卡做作业本身和第一个试验 T1，先试 rusqlite 0.44.0，有一条不过就换 0.43.0 再试一遍。
- 卡约 在五个目标验证 SQLite 构建和写入中备份的完整性，记录库组合和失败原因，试验只按授权启动。拒绝 只验证可编译，复制写入中的库时遗漏已提交记录。
- 实现 有合入记录，基线已有精确 owns/edits 路径 7，例 [Cargo.toml](../../../tools/trial/sqlite/Cargo.toml)。测试 8 例登记，已有精确测试路径 0。执行 见批零表，单例按原头核。
- [追溯](goal-trace.md) DEV-08。片 —。功能点名 —，例名反查 —，场景 —。

**核档**　[合入 09d389b2](https://github.com/123oqwe/misc-rs/commit/09d389b21359e49d26e486a7f685940f6c844be9)。保留已入主干的 `sqlite_builds_on_five_targets` 所防回归。后来的卡面不能倒推早期头已经满足。按[原始运行表](goal-baseline.md)核平台和补验证据，若原例在当前主干失效单开修复。

- 等 P1-X48。隐式等 —。解锁 P15-D27、P15-D36、P15-E01、P15-E33、P15-G01、P15-K01。
- [上游](../../tasks/p15-0-dev.json#L26) `workflow_dispatch 的下拉选项、产物上传都是现成的`、`rusqlite`、`aarch64-unknown-linux-musl`。直接使用者 P15-E33、P15-D27、P15-D36、P15-K01。
- 写集 owns `tools/trial/sqlite/Cargo.toml`、`tools/trial/sqlite/Cargo.lock`、`tools/trial/sqlite/src/main.rs`、`.github/workflows/trial.yml`。edits `docs/proposals/p15/adr/0032-p15-dependencies.md`、`tools/tests/test_checks.py`、`.github/workflows/manual.yml`。[change](../../tasks/p15-0-dev.json#L26) 3 项，[write](../../tasks/p15-0-dev.json#L26) 4 项。
- 整卡附项 [job](../../tasks/p15-0-dev.json#L26) 3、[bad_samples](../../tasks/p15-0-dev.json#L13) 3、[runs](../../tasks/p15-0-dev.json#L19) 5、[evidence](../../tasks/p15-0-dev.json#L23) 4。[挑战 3](../../tasks/_p15-challenges.json#L138)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 批零验收，逐条到期更早者从早。
- [施工](../../tasks/p15-0-dev.json#L26) 1=8,6,7、2=1、3=2、4=3、5=4、6=5。[点名](../../tasks/p15-0-dev.json#L22) 1 `sqlite_builds_on_five_targets`、2 `sqlite_size_is_reported`、3 `backup_while_writing_is_whole`、4 `sqlx_next_to_rusqlite_is_known`、5 `older_sqlite_is_tried_the_same_way`、6 `one_script_one_system`、7 `locked_userns_is_a_choice`、8 `trial_never_runs_by_itself`。
- —。红 `python3 -I tools/tests/test_checks.py`。绿 同命令。

### P15-D27

**两个库先试再定，输入行、本机 MCP** · 批 0 · tests · M · 已合 · 控复 · [原件 L34](../../tasks/p15-0-dev.json#L34) · 批零验收核档

- 设计 [模块 19.1](10-modules.md#L1698)，[读](../../tasks/p15-0-dev.json#L42) `04-12`、`05-5-3`、`connect-2`。试验 T15，对话的输入行用 reedline 行不行，不行就试用 crossterm 自己写的那份。试验 T16，本机的 MCP 能不能和远程一样走 rmcp，哪件不行就在小程序里自己补上再试。两个小程序，跑完把结论写进决定记录。P15-G01 照前一个加库，P15-C01 照后一个写 link.rs。
- 卡约 在目标系统试行多行粘贴、宽字符、编辑恢复及本地 MCP 取消，逐种库比较中断和超长输入的结果。拒绝 服务中途退出却返回成功，或后备输入库没有重跑同一组数据。
- 实现 有合入记录，基线已有精确 owns/edits 路径 10，例 [Cargo.toml](../../../tools/trial/line/Cargo.toml)。测试 12 例登记，已有精确测试路径 0。执行 见批零表，单例按原头核。
- [追溯](goal-trace.md) DEV-08。片 —。功能点名 —，例名反查 —，场景 —。

**核档**　[合入 4be7ebc8](https://github.com/123oqwe/misc-rs/commit/4be7ebc8e08ca7f8fac8e5937dbebf001cb1eefd)。保留已入主干的 `line_builds_on_five_targets` 所防回归。后来的卡面不能倒推早期头已经满足。按[原始运行表](goal-baseline.md)核平台和补验证据，若原例在当前主干失效单开修复。

- 等 P15-D01。隐式等 —。解锁 P15-C01、P15-G01。
- [上游](../../tasks/p15-0-dev.json#L48) `reedline`、`crossterm`、`rmcp`、`tools/call`、`trial.yml` ← P15-D01。直接使用者 P15-B38。
- 写集 owns `tools/trial/line/Cargo.toml`、`tools/trial/line/Cargo.lock`、`tools/trial/line/keys.txt`、`tools/trial/line/src/main.rs`、`tools/trial/mcp/Cargo.toml`、`tools/trial/mcp/Cargo.lock`、`tools/trial/mcp/src/main.rs`。edits `docs/proposals/p15/adr/0032-p15-dependencies.md`、`docs/proposals/p15/adr/0033-packs-hooks-remote.md`、`tools/tests/test_checks.py`。[change](../../tasks/p15-0-dev.json#L48) 3 项，[write](../../tasks/p15-0-dev.json#L48) 7 项。
- 整卡附项 [job](../../tasks/p15-0-dev.json#L48) 1、[bad_samples](../../tasks/p15-0-dev.json#L35) 1、[runs](../../tasks/p15-0-dev.json#L41) 8、[evidence](../../tasks/p15-0-dev.json#L45) 3。[挑战 2](../../tasks/_p15-challenges.json#L164)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 批零验收，逐条到期更早者从早。
- [施工](../../tasks/p15-0-dev.json#L48) 1=1、2=2,3、3=4、4=5、5=6,7、6=10、7=8,9,11、8=12。[点名](../../tasks/p15-0-dev.json#L44) 1 `line_builds_on_five_targets`、2 `thirty_pasted_lines_are_one_message`、3 `wide_characters_keep_the_cursor`、4 `woken_up_keeps_the_half_typed_text`、5 `fallback_line_editor_is_tried_the_same_way`、6 `dropped_call_sends_cancel`、7 `server_dies_midway_is_not_success`、8 `huge_line_does_not_eat_memory`、9 `both_handshakes_even_slow`、10 `nothing_sent_is_told_apart`、11 `requests_we_do_not_support_are_refused`、12 `what_the_library_cannot_do_is_written_by_hand`。
- —。红 `python3 -I tools/tests/test_checks.py`。绿 同命令。

### P15-D02

**变异测试的作业，先算钱，再跑** · 批 1 · 无 kind · M · 24 轮 · 控复 · [原件 L72](../../tasks/p15-1-dev.json#L72) · 原批 1

- 设计 [模块 19.1](10-modules.md#L1698)，[读](../../tasks/p15-1-dev.json#L78) `04-6-2`、`04-6-3`、`04-6-4`。不攒到批末，每晚把上一段的末尾到 main 头上新合进来的代码逐处改坏跑一遍，批末在候选提交上补最后一段并复跑失效项，几段头尾相接、盖住整批。每段先跑一片量时间，超过上限就不接着跑。取消了也留下结果。
- 卡约 变异分段无缝覆盖到候选树，取消后保留结果，漏判或超预算停止。拒绝 复用上一片结果凑足计数而跳过末段。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [nightly.yml](../../../.github/workflows/nightly.yml)。测试 9 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-11。片 —。功能点名 —，例名反查 —，场景 —。

**保留理由**　除得尽的数碰巧对，片数多一片、上限该舍的零头进了、小数误差把正好到线的判成超。用 `first_shard_over_budget_stops` 锁住“算要不要接着跑。读 mutants.yml”的实际结果。与 `shards_are_sixty_each` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 复用上一片结果凑足计数而跳过末段 仍能过，重开此卡断言与实跑证据。

- 等 —。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-X06。
- [上游](../../tasks/p15-1-dev.json#L121) `改坏、跑、记结果都是它。--list 数个数、--in-diff 只跑改过的行、--shard 分片`、`needs 让后面的片等第一片。if: always() 取消了也上传`、`perf-full`。直接使用者 P15-X06、P15-X13、P15-X21。
- 写集 owns `.github/workflows/mutants.yml`、`.cargo/mutants.toml`、`tools/mutants_plan.py`。edits `.github/workflows/nightly.yml`。tests `tools/tests/test_mutants_plan.py`。[change](../../tasks/p15-1-dev.json#L125) 1 项，[write](../../tasks/p15-1-dev.json#L127) 3 项。
- 整卡附项 [job](../../tasks/p15-1-dev.json#L139) 2、[bad_samples](../../tasks/p15-1-dev.json#L73) 2、[evidence](../../tasks/p15-1-dev.json#L117) 2。[挑战 7](../../tasks/_p15-challenges.json#L139)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-dev.json#L131) 1=1,2、2=3、3=4、4=5、5=6,9、6=7,8。[点名](../../tasks/p15-1-dev.json#L80) 1 `shards_are_sixty_each`、2 `cap_follows_new_lines`、3 `first_shard_over_budget_stops`、4 `cancelled_run_keeps_results`、5 `equivalent_ones_are_listed_with_reason`、6 `survivor_without_verdict_fails_gate`、7 `tonight_starts_where_last_night_stopped`、8 `segments_meet_end_to_end`、9 `new_survivors_turn_the_night_red`。
- —。红 `python3 -I tools/tests/test_mutants_plan.py`。绿 同命令。

### P15-D03

**每晚的作业，乱序、断网、反复开关隔离** · 批 1 · 无 kind · M · 25 轮 · 控复 · [原件 L146](../../tasks/p15-1-dev.json#L146) · 原批 1

- 设计 [模块 19.1](10-modules.md#L1698)，[读](../../tasks/p15-1-dev.json#L152) `04-4`、`04-5`、`04-7-1`、`04-10`。有没测过的新提交、或者上次是红的，才跑。随机图和乱序投递换种子跑 10 分钟。接 Toxiproxy 跑网络故障。隔离反复开关 20 分钟看残留。从故障清单每类抽一个，对真程序跑，最多 10 个。
- 卡约 有变更或失败未解决时运行夜测，故障种子可复现且环境清理彻底。拒绝 无新增合入就跳过上次失败的夜间重试。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [nightly.yml](../../../.github/workflows/nightly.yml)。测试 9 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-12。片 —。功能点名 —，例名反查 —，场景 —。

**保留理由**　抽故障时总抽头几条、清单次序一变就漏一类。用 `failing_seed_is_printed` 锁住“跑 nightly_pick.py rerun”的实际结果。与 `nightly_as_written_keeps_every_audit` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 无新增合入就跳过上次失败的夜间重试 仍能过，重开此卡断言与实跑证据。

- 等 —。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-D28、P15-E26、P15-X06。
- [上游](../../tasks/p15-1-dev.json#L189) `断线、限速、丢包它都有。P15-G01 已经在三个系统上备好`、`sim_300_seeds_hold` ← P15-F21、`sandbox_write_inside_root` ← P15-E07、`nightly.yml` ← P1-X45、`从里面读失败的是哪条、输出是什么`。非前置引用 P15-F21 随机图和它的种子，这里只换一段种子跑 10 分钟、P15-E07 每次开一个隔离、写一下、关掉，拿它反复跑。直接使用者 P15-D11、P15-E26、P15-D28。
- 写集 owns `tools/nightly_pick.py`、`tools/toxi.json`。edits `.github/workflows/nightly.yml`。tests `tools/tests/test_nightly.py`。[change](../../tasks/p15-1-dev.json#L195) 1 项，[write](../../tasks/p15-1-dev.json#L197) 2 项。
- 整卡附项 [benign](../../tasks/p15-1-dev.json#L146) 1。[挑战 3](../../tasks/_p15-challenges.json#L140)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-dev.json#L200) 1=1,2、2=3、3=4、4=5、5=6,7、6=8,9。[点名](../../tasks/p15-1-dev.json#L154) 1 `no_merge_no_run`、2 `same_night_same_seed`、3 `failing_seed_is_printed`、4 `toxi_cuts_midstream`、5 `sandbox_churn_leaves_nothing`、6 `ten_faults_picked_from_ten_kinds`、7 `no_fault_list_yet_is_a_skip`、8 `nightly_jobs_keep_their_audits`、9 `nightly_as_written_keeps_every_audit`。
- —。红 `python3 -I tools/tests/test_nightly.py`。绿 同命令。

### P15-D05

**真模型的批末作业。修正评分以后的新基线** · 批 1 · 无 kind · M · 24 轮 · 选控 · [原件 L214](../../tasks/p15-1-dev.json#L214) · 原批 1

- 设计 [模块 19.3](10-modules.md#L1723)，[读](../../tasks/p15-1-dev.json#L220) `04-11-1`、`04-11-2`、`04-11-5`。每批末跑一遍基础题、场景题和这一批的小题集，用便宜模型，有封顶。先跑一次新基线，提示词拆分（P15-B20）要拿它比。每套题的及格线写在 evals/lines.toml（数在《04》第 11.2 节），过没过都由 batch.py judge 说。那张表里的每一套都由这张卡一次写好。同一段里另写跑一遍估多少钱 usd，拿新基线量到的每题多少钱乘题数。不算进每批封顶、要你单独点头的三套写 ask_first = true，usd 先写封顶那个数。
- 卡约 授权后按封顶和版本逐题并分题库核验，标出未跑题及退步。拒绝 以总分上升掩盖单个必过题库跌破阈值。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [manual.yml](../../../.github/workflows/manual.yml)。测试 19 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-14。片 —。功能点名 —，例名反查 —，场景 —。

**只补验收**　原约　five_lost_none_won_is_worse 有通用单边检验，P15-D06 的 choose_tool_over_the_line 另有净少 4 题线。建议补入 cases 和对应施工组。用同一对逐题文件走单库和全批判卷，保留 P15-D06 专属线，其他库继续按各自判法。理由与反例　40 道可比题坏 4 好 0 的单边 p 为 0.0625，仅走通用检验会放过工具退化。
**验收差异**　`review_d05_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。从 40 对降到 36 对且禁用项为零，工具库两处都退回并列四个题号，通用 toy 同分不因统计退步拦。降到 37 且其他线均过应通过。取证 `evals/test_batch.py`，按下列平台及[分工](goal-execute.md)复核。

- 等 —。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-D06、P15-D07、P15-D17、P15-D34、P15-D38、P15-D39、P15-D42、P15-D43、P15-X06、P15-X42。
- [上游](../../tasks/p15-1-dev.json#L298) `EVAL_AGENT`、`main`、`evals-scenarios`。直接使用者 P15-X09、P15-D06、P15-D42、P15-D39、P15-D08、P15-D17、P15-D38、P15-D09、P15-D10、P15-D14、P15-D23。
- 写集 owns `evals/batch.py`、`evals/score_choice.py`、`evals/lines.toml`。edits `.github/workflows/manual.yml`。tests `evals/test_batch.py`。[change](../../tasks/p15-1-dev.json#L302) 1 项，[write](../../tasks/p15-1-dev.json#L304) 3 项。
- 整卡附项 [benign](../../tasks/p15-1-dev.json#L213) 1、[evidence](../../tasks/p15-1-dev.json#L294) 1。[挑战 8](../../tasks/_p15-challenges.json#L142)。外环[主责 / by](goal-outer.md) 2 / 5。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-dev.json#L308) 1=2,1、2=4,3、3=5、4=7,10,12,17,16、5=8,9、6=11、7=14,13、8=15,18,19、9=6。[点名](../../tasks/p15-1-dev.json#L223) 1 `stops_at_cap`、2 `needs_owner_word`、3 `old_and_new_scores_kept_apart`、4 `report_names_exact_versions`、5 `too_many_calls_fails_the_prompt_change`、6 `forbidden_choice_counts_zero`、7 `a_bank_below_its_line_fails`、8 `misses_and_rejections_are_judged_apart`、9 `a_pair_that_fails_with_full_history_is_replaced`、10 `a_bank_judged_pack_by_pack`、11 `five_lost_none_won_is_worse`、12 `regression_set_forgives_three_slips_not_one_dead_task`、13 `lowering_a_line_needs_a_reason`、14 `banks_not_run_are_named`、15 `plan_over_the_cap_names_the_banks`、16 `cache_is_read_on_the_second_turn`、17 `old_questions_stay_right`、18 `verdicts_can_be_read_by_the_gate`、19 `good_and_waived_batches_still_pass`。
- —。红 `python3 -I evals/test_batch.py`。绿 同命令。

### P15-D11

**故障清单和注入，每条都要证明自己打中了** · 批 1 · 无 kind · M · 24 轮 · 组控复 · [原件 L325](../../tasks/p15-1-dev.json#L325) · 原批 1

- 设计 [模块 19.2](10-modules.md#L1710)，[读](../../tasks/p15-1-dev.json#L331) `04-10`、`00-16`、`04-7-1`。十类故障的清单、动手的脚本、算恢复率的规则，照《04》第 10 节。批 1 先写这一批做得到的 59 条，以后每批的门卡补自己那几类，到批 4 末每类至少 10 条、合计至少 100 条。每条都带一个被测程序外面看得见的“打中了”的凭据。没打中的不算恢复，也不算失败。过了自己写的时限才好的，算没恢复。这里只判“每个位置盖没盖到、恢复没恢复”。“恢复率至少 99%”要够多少次才说得出，由 tools/slo.py（P15-D42）判。
- 卡约 对照独立故障命中证据和恢复时限逐项核对有效分母。拒绝 把未实际命中的故障计作恢复成功。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 13 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-02、EVAL-03。片 —。功能点名 —，例名反查 —，场景 PT22、PT23。

**保留理由**　几样坏结果凑在一起就数错分母，没打中的算了失败，超时的算了恢复。用 `ten_kinds_ten_places` 锁住“跑 inject.py check --stage 4”的实际结果。与 `reviewed_and_nightly_samples_pass` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 把未实际命中的故障计作恢复成功 仍能过，重开此卡断言与实跑证据。

- 等 P15-X01。隐式等 P15-B12、P15-B14、P15-B23、P15-B25、P15-E07、P15-E08、P15-G01、P15-G02、P15-G03、P15-G04、P15-L08、P15-L10、P15-L15、P15-P06、P15-R11、P15-R14、P15-R16、P15-R20、P15-R24、P15-R42、P15-S02、P15-S04、P15-S07、P15-X33。解锁 P15-D16、P15-D40、P15-D42、P15-X06、P15-X23。
- [上游](../../tasks/p15-1-dev.json#L387) `OA_CUT_LOG` ← P1-X47、`world.py` ← P1-X47、`nightly_pick.py` ← P15-D03、`断网、限速。它记下断过几个连接`、`看撤权、改参数的时刻在动作以前`。非前置引用 P15-D03 每晚从清单里每类抽一个，交给 inject.py run。直接使用者 P15-X33、P15-X09、P15-X41、P15-D42、P15-D16、P15-X23、P15-X25、P15-X53、P15-D12。
- 写集 owns `evals/faults.jsonl`、`tools/inject.py`。tests `tools/tests/test_inject.py`。[change](../../tasks/p15-1-dev.json#L393) 0 项，[write](../../tasks/p15-1-dev.json#L394) 2 项。
- 整卡附项 [benign](../../tasks/p15-1-dev.json#L325) 1。[挑战 5](../../tasks/_p15-challenges.json#L148)。外环[主责 / by](goal-outer.md) 0 / 5。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-dev.json#L397) 1=3,12,1、2=2、3=4、4=9、5=6,7,11,10,8,5、6=13。[点名](../../tasks/p15-1-dev.json#L333) 1 `ten_kinds_ten_places`、2 `each_batch_owes_its_own_kinds`、3 `every_fault_says_what_should_happen`、4 `each_way_has_its_own_proof`、5 `not_hit_is_neither_recovered_nor_failed`、6 `denominator_only_recoverable`、7 `late_recovery_is_not_recovery`、8 `who_went_first_is_written_down`、9 `five_moments_for_each_recoverable_place`、10 `stuck_or_missing_runs_do_not_hide`、11 `list_is_frozen_after_run`、12 `repeat_does_not_count_twice`、13 `reviewed_and_nightly_samples_pass`。
- —。红 `python3 -I tools/tests/test_inject.py`。绿 同命令。

### P15-D20

**每次发版留一份样本** · 批 1 · 无 kind · S · 25 轮 · 控复 · [原件 L411](../../tasks/p15-1-dev.json#L411) · 原批 1

- 设计 [模块 19.1](10-modules.md#L1698)，[读](../../tasks/p15-1-dev.json#L417) `gateway-12`、`04-7-1`。用刚做出来的程序，照剧本（tests/data/compat/script.json，每批的门卡往里加几步）和假模型跑一遍，把整个数据目录存成样本。counts.json 对库里每张不空的表都记行数。以后每一版都要能打开所有旧样本（gateway.md S-110）。
- 卡约 从实际发布版本导出无敏感样本，后续版本逐份打开并核对记录数。拒绝 用新版本重生成旧样本掩盖读取不兼容。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [release.yml](../../../.github/workflows/release.yml)。测试 6 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) OPS-09、EVAL-10。片 —。功能点名 —，例名反查 —，场景 —。

**保留理由**　只数剧本里那四样，别的不空的表漏了，还没并回主文件的 -wal 里的行漏了。用 `old_sample_is_never_overwritten` 锁住“各再跑一遍 keep_sample.py --version 0.2.0”的实际结果。与 `sample_says_what_is_inside` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 用新版本重生成旧样本掩盖读取不兼容 仍能过，重开此卡断言与实跑证据。

- 等 —。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-D21、P15-D40、P15-X06。
- [上游](../../tasks/p15-1-dev.json#L448) `gateway` ← P15-S04、`deliver` ← P15-L14、`generate`、`数行数、打包、扮假模型，不装任何包`、`smoke`。非前置引用 P15-S04 release.yml 里真起的就是它的 openagent gateway。剧本里的命令从 POST /v1/cmd 发。测试用假程序，不碰它、P15-L14 剧本里那份交付物由它交。直接使用者 P15-X06、P15-X13、P15-X17、P15-X30、P15-X21、P15-D21、P15-X25、P15-D40。
- 写集 owns `tools/keep_sample.py`、`tests/data/compat/script.json`。edits `.github/workflows/release.yml`。tests `tools/tests/test_keep_sample.py`。[change](../../tasks/p15-1-dev.json#L454) 1 项，[write](../../tasks/p15-1-dev.json#L456) 2 项。
- 整卡附项 —。[挑战 3](../../tasks/_p15-challenges.json#L157)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-dev.json#L459) 1=4,2、2=1、3=3,5、4=6。[点名](../../tasks/p15-1-dev.json#L421) 1 `sample_says_what_is_inside`、2 `old_sample_is_never_overwritten`、3 `no_key_in_the_sample`、4 `shipped_program_has_no_test_points`、5 `sample_stays_small`、6 `every_old_sample_still_opens`。
- —。红 `python3 -I tools/tests/test_keep_sample.py`。绿 同命令。

### P15-D25

**四套契约测试，模型、工具、扩展、压缩器** · 批 1 · 无 kind · L · 22 轮 · 组控复 · [原件 L529](../../tasks/p15-1-dev.json#L529) · 原批 1

- 设计 [模块 19.2](10-modules.md#L1710)，[读](../../tasks/p15-1-dev.json#L535) `04-1-3`、`00-9`。谁实现这个接口，谁就得过同一套测试。写第三方扩展的人也能直接拿去自测。查什么照 #212 列好的清单。一期的和批 1 新加的先都过一遍。以后加的每个工具、扩展在自己的测试文件里调一次，不用改这几个文件。
- 卡约 四类内置及新增实现跑统一契约，拒绝后无副作用且遮盖不可逆。拒绝 只检查拒绝返回值而不检查工作区已被改动。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 12 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-10。片 —。功能点名 —，例名反查 —，场景 —。

**只补验收**　原约　denied_tool_leaves_no_trace 查工作区和子进程，strictest_decision_wins 查扩展顺序。建议补入 cases 和对应施工组。把拒绝结果和实际执行计数放在同一个受控工具上，复用允许、询问、拒绝的排列。理由与反例　无文件变化也可能在 inspect 或短路前发出请求。
**验收差异**　`review_d25_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。允许组执行一次。询问未答及拒绝组执行、假出口均为 0。改坏为先发一次再报拒绝，工作区不变也要红。取证 `crates/agent-std/tests/dev/contract_provider.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P1-X47、P15-M06、P15-M07、P15-M09、P15-M13。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-B52、P15-D26、P15-D30、P15-X06、P15-X27。
- [上游](../../tasks/p15-1-dev.json#L590) `run_store_suite`、`FakeTool`、`FixtureExt`、`take_execs`、`leaks` ← P1-X47、`guess` ← P15-M06、`guess` ← P15-M07。直接使用者 P15-X27、P15-D26、P15-D30、P15-C02、P15-T02、P15-T03、P15-B52、P15-M18、P15-M32、P15-A06、P15-A19、P15-A12、P15-W22、P15-W18。
- 写集 owns `crates/agent-runtime/src/testkit/provider_suite.rs`、`crates/agent-runtime/src/testkit/tool_suite.rs`、`crates/agent-runtime/src/testkit/ext_suite.rs`、`crates/agent-runtime/src/testkit/compactor_suite.rs`。tests `crates/agent-std/tests/dev/contract_provider.rs`、`crates/agent-std/tests/dev/contract_tools.rs`、`crates/agent-std/tests/dev/contract_ext.rs`、`crates/agent-std/tests/dev/contract_compact.rs`。[change](../../tasks/p15-1-dev.json#L598) 0 项，[write](../../tasks/p15-1-dev.json#L599) 4 项。
- 整卡附项 —。[挑战 3](../../tasks/_p15-challenges.json#L162)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-dev.json#L604) 1=4,5,7、2=6、3=2,3、4=8,9,10、5=11、6=1,12。[点名](../../tasks/p15-1-dev.json#L537) 1 `defaults_pass_all_four`、2 `provider_event_after_the_end_fails`、3 `provider_cut_midway_is_an_error`、4 `tool_whose_inspect_lies_fails`、5 `a_tool_that_refuses_the_good_call_fails`、6 `denied_tool_leaves_no_trace`、7 `tool_that_ignores_cancel_fails`、8 `later_extension_cannot_unmask`、9 `strictest_decision_wins` ✓、10 `extension_state_survives_reopen` ✓、11 `compactor_failure_keeps_the_session`、12 `a_tool_without_a_contract_test_is_red`。
- —。红 `cargo nextest run -p agent-std --features testkit --test dev contract_provider:: contract_tools:: contract_ext:: contract_compact::`。绿 `cargo nextest run -p agent-std --features testkit --test dev --test route contract_provider:: contract_tools:: contract_ext:: contract_compact:: tools_todo:: ext_clock:: compact_ladder::`。

### P15-D26

**执行器的契约测试** · 批 1 · 无 kind · S · 24 轮 · 组控复 · [原件 L619](../../tasks/p15-1-dev.json#L619) · 另审，若采纳在原批骨架前定兼容面，批 1

- 设计 [模块 19.2](10-modules.md#L1710)，[读](../../tasks/p15-1-dev.json#L625) `04-1-3`、`00-10`、`runner-6-1`。会话、直接跑工具，以后的 Claude Code、Codex、ACP、远程机器，都要过同一套，取消停得下来，同一个会话再开一次是接着做，花了多少说得清。
- 卡约 内外执行器重复接入仍只有一份工作，停止后无残留并区分未知成本。拒绝 把缺失的实际费用报告为零。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 7 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-10、LOOP-05。片 —。功能点名 10.1、10.5，例名反查 10.1，场景 —。

**另审增量**　原约　run_executor_suite 用 Finish、Hang 验启停、续接、能力和费用，未规定完整循环调用宿主工具的权柄。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。若批准仓外循环，保留老构造器和通用套件，在受控调用首次提供时另交适配器验收。只验宿主暴露的调用，不承诺限制任意本机 Rust 代码。理由与反例　只通过生命周期契约不能证明工具遵守同一任务边界。
**验收差异**　`review_d26_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。允许读调用一次，拒绝写及取消后的迟到调用均未到工具，重启续原任务不重记账。假适配器改用他人任务身份时必须拦，原两执行器仍过旧套件。取证 `crates/agent-runner/tests/dev/contract_exec.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-R18、P15-D25、P15-R10、P15-R17、P15-L14。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-X06、P15-X27。
- [上游](../../tasks/p15-1-dev.json#L660) `start` ← P15-R14、`direct` ← P15-R18、`without_test` ← P15-D25、`run_tool_suite` ← P15-D25、`leaks` ← P1-X47。直接使用者 P15-W02、P15-W11、P15-C11、P15-C12。
- 写集 owns `crates/agent-runner/src/testkit/exec_suite.rs`。tests `crates/agent-runner/tests/dev/contract_exec.rs`。[change](../../tasks/p15-1-dev.json#L666) 0 项，[write](../../tasks/p15-1-dev.json#L667) 1 项。
- 整卡附项 —。[挑战 2](../../tasks/_p15-challenges.json#L163)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-dev.json#L669) 1=7、2=5,4、3=3,2、4=1,6。[点名](../../tasks/p15-1-dev.json#L627) 1 `both_builtin_executors_pass`、2 `same_session_twice_is_one_job`、3 `stop_leaves_nothing_running`、4 `unknown_cost_is_not_zero`、5 `caps_must_be_true`、6 `runner_tools_pass_the_tool_suite` ✓、7 `it_never_ends_twice`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test dev contract_exec::`。绿 同命令。

### P15-D30

**环境和存储的公共测试** · 批 1 · 无 kind · M · 24 轮 · 组控复 · [原件 L682](../../tasks/p15-1-dev.json#L682) · 原批 1

- 设计 [模块 19.2](10-modules.md#L1710)，[读](../../tasks/p15-1-dev.json#L688) `04-1-3`、`00-9`、`box-13`、`base-12-2`。一期的环境测试只在仓库自己的 tests/ 里，外人写了新环境没法拿去自测。存储那套还没查新加的删除、抹正文。这张卡把环境的写成公开的 run_env_suite，给存储的加上那两样。caps 说做得到的，一样样真试。说做不到的跳过，并打印出来。后台进程的检查先写好，2A 批环境说自己有了，自动就查。
- 卡约 逐项真测环境和存储声明，核对取消清理与共享内容留存。拒绝 对已声明能力跳过验证仍给出通过结论。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [store_suite.rs](../../../crates/agent-runtime/src/testkit/store_suite.rs)。测试 15 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-10、PAK-06、ENV-02。片 —。功能点名 —，例名反查 —，场景 —。

**只补验收**　原约　caps_that_claim_too_much_fail、tightening_never_loosens 已分 checked 和 skipped。建议补入 cases 和对应施工组。补同名环境两次构造但能力不同的对照，每次按实际实例复核，不复用先前通过记录。理由与反例　同一后端可能在不同机器或配置下只有部分能力。
**验收差异**　`review_d30_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。首个实例断网实测零命中。第二个仍称断网却真能连，必须点名失败。明确不支持的按原约报告未测，不能展示前一实例的原例要求验证结论。取证 `crates/agent-std/tests/dev/contract_env.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-D25、P15-E07、P15-E10、P15-E14、P15-E28、P15-B18。隐式等 P15-G01、P15-G02、P15-G03、P15-G04、P15-X32。解锁 P15-B52、P15-E37、P15-X06、P15-X27。
- [上游](../../tasks/p15-1-dev.json#L756) `assert_same_resolve`、`os_resolve_symlink_outside_root`、`erase` ← P15-B18、`SandboxEnv` ← P15-E07、`without_test` ← P15-D25、`need` ← P15-G02。直接使用者 P15-X27、P15-X32、P15-B52、P15-E37。
- 写集 owns `crates/agent-runtime/src/testkit/env_suite.rs`。edits `crates/agent-runtime/src/testkit/store_suite.rs`。tests `crates/agent-std/tests/dev/contract_env.rs`、`crates/agent-std/tests/dev/os_contract_env.rs`、`crates/agent-std/tests/dev/os_container_contract.rs`。[change](../../tasks/p15-1-dev.json#L763) 1 项，[write](../../tasks/p15-1-dev.json#L765) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-dev.json#L777) 1。[挑战 4](../../tasks/_p15-challenges.json#L167)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-dev.json#L767) 1=3、2=4,5,6、3=7,8,9,11、4=15,10、5=13,14、6=1,12、7=2。[点名](../../tasks/p15-1-dev.json#L691) 1 `every_builtin_env_passes`、2 `container_passes_the_same_suite`、3 `phase_one_checks_all_moved_in`、4 `caps_that_claim_too_much_fail`、5 `what_was_asked_and_not_done_must_be_said`、6 `cancel_that_leaves_a_child_fails`、7 `tightening_never_loosens`、8 `close_twice_leaves_nothing`、9 `two_commands_do_not_mix`、10 `background_is_checked_only_when_claimed`、11 `kept_home_survives_close`、12 `an_env_without_a_contract_test_is_red`、13 `store_suite_now_covers_delete_and_erase`、14 `a_store_that_loses_shared_content_fails`、15 `files_are_the_same_on_this_machine`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test store_jsonl_suite && cargo nextest run -p agent-std --features testkit --test dev contract_env:: os_contract_env:: os_container_contract::`。绿 同命令。

### P15-D31

**性能，参考线会自己报，和上一批比** · 批 1 · 无 kind · M · 25 轮 · 控复 · [原件 L784](../../tasks/p15-1-dev.json#L784) · 原批 1

- 设计 [模块 19.1](10-modules.md#L1698)，[读](../../tasks/p15-1-dev.json#L790) `04-3`、`04-5`、`04-13-4`。一期的三份 perf.rs 照用，再给运行器写一份，打印同样的 PERF 行。每批末 perf-full 连跑三遍，tools/perf_diff.py 取中位，和上一批、和 04 第 13.4 节的参考线比。PR 上、带 os-matrix 的 PR、合进 main 以后那一步照跑照挡，一个字不动，里面有断言，又是 PR 上唯一用发布档编的地方。每批末另记三个编译的数，改一行 agent-runner 再编测试要多久、测试程序有几个、编完占多少盘。过了 01 第 2 节那条线就提醒该拆包了。
- 卡约 同机对照历史和新版本实测性能，回退超阈值且无理由时拒绝过门。拒绝 跨机器混用样本后宣称没有回退。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 3，例 [perf.rs](../../../crates/agent-cli/tests/perf.rs)。测试 10 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-02、RUN-01。片 —。功能点名 —，例名反查 —，场景 AX05、PT01、PT10。

**保留理由**　只对样例那一项算得对，没排序就取中间、上一批取错一段、别的批写的理由也放行。用 `a_fifth_slower_is_named` 锁住“跑 perf_diff.py”的实际结果。与 `over_the_line_is_said_not_blocked` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 跨机器混用样本后宣称没有回退 仍能过，重开此卡断言与实跑证据。

- 等 —。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-D32、P15-X06、P15-X42。
- [上游](../../tasks/p15-1-dev.json#L837) `cli_startup`、`open` ← P15-R05、`run` ← P15-S04、`LineInput` ← P15-B38、`读 lines.toml`。非前置引用 P15-R05 量开机，从抢锁到能派活、P15-S04 量空着的 Gateway、P15-B38 对话的提示符什么时候出来。直接使用者 P15-X06、P15-D32。
- 写集 owns `tools/perf_diff.py`、`docs/perf/lines.toml`。edits `crates/agent-cli/tests/perf.rs`、`.github/workflows/manual.yml`、`docs/04-spec/16-ci-and-gates.md`。tests `tools/tests/test_perf_diff.py`、`crates/agent-runner/tests/dev/perf.rs`。[change](../../tasks/p15-1-dev.json#L843) 3 项，[write](../../tasks/p15-1-dev.json#L847) 2 项。
- 整卡附项 [job](../../tasks/p15-1-dev.json#L856) 1、[bad_samples](../../tasks/p15-1-dev.json#L785) 1、[benign](../../tasks/p15-1-dev.json#L857) 2、[evidence](../../tasks/p15-1-dev.json#L833) 1。[挑战 9](../../tasks/_p15-challenges.json#L168)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-dev.json#L850) 1=1,2、2=3,4,9、3=10、4=5,6,7,8。[点名](../../tasks/p15-1-dev.json#L792) 1 `a_fifth_slower_is_named`、2 `a_written_reason_lets_it_through`、3 `over_the_line_is_said_not_blocked`、4 `another_machine_is_not_compared`、5 `runner_prints_every_line` ✓、6 `boot_does_not_grow_with_history` ✓、7 `idle_minute_costs_almost_nothing` ✓、8 `chat_prompt_after_enter` ✓、9 `build_growth_is_watched`、10 `pull_requests_still_measure`。
- —。红 `cargo nextest run -p agent-cli --test perf && python3 -I tools/tests/test_perf_diff.py && cargo nextest run -p agent-runner --features testkit --test dev perf::`。绿 `python3 -I tools/tests/test_perf_diff.py && cargo nextest run -p agent-runner --features testkit --test dev perf:: && cargo nextest run -p agent-cli --test perf`。

### P15-D36

**脚本解释器先试再定** · 批 1 · tests · S · 25 轮 · 控复 · [原件 L12](../../tasks/p15-1-dev.json#L12) · 原批 1

- 设计 [模块 19.1](10-modules.md#L1698)，[读](../../tasks/p15-1-dev.json#L20) `tools-14-1`、`05-5-3`。试验 T17，脚本里叫已有的工具，用 monty 算行不行。不行就拿 rquickjs 试同样四样。一个小程序，跑完把结论写进决定记录。P15-G05、P15-T33 等它的结论。
- 卡约 五目标实跑脚本并核对重演调用，失控时仅终止帮手且回退路径有效。拒绝 只编译不运行就认定所有目标表现一致。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [test_checks.py](../../../tools/tests/test_checks.py)。测试 5 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) DEV-08。片 —。功能点名 —，例名反查 —，场景 —。

**保留理由**　30 段是照解释器认得的写法挑的，换一批平常写法就跑不了。或者算错了不吭声。用 `runaway_code_only_kills_the_helper` 锁住“主程序等 12 秒”的实际结果。与 `interpreter_builds_on_five_targets` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 只编译不运行就认定所有目标表现一致 仍能过，重开此卡断言与实跑证据。

- 等 P15-D01、P15-K01。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-G05、P15-T33、P15-X06。
- [上游](../../tasks/p15-1-dev.json#L47) `monty`、`trial.yml` ← P15-D01、`五个发布目标的机器，本机不编`。直接使用者 P15-T33。
- 写集 owns `tools/trial/script/Cargo.toml`、`tools/trial/script/Cargo.lock`、`tools/trial/script/src/main.rs`。edits `docs/03-adr/0032-p15-dependencies.md`、`tools/tests/test_checks.py`。[change](../../tasks/p15-1-dev.json#L51) 2 项，[write](../../tasks/p15-1-dev.json#L54) 3 项。
- 整卡附项 [job](../../tasks/p15-1-dev.json#L65) 1、[bad_samples](../../tasks/p15-1-dev.json#L13) 1、[runs](../../tasks/p15-1-dev.json#L19) 5、[evidence](../../tasks/p15-1-dev.json#L43) 1。[挑战 2](../../tasks/_p15-challenges.json#L172)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-dev.json#L58) 1=1、2=2、3=3、4=4、5=5。[点名](../../tasks/p15-1-dev.json#L22) 1 `interpreter_builds_on_five_targets`、2 `runaway_code_only_kills_the_helper`、3 `thirty_scripts_as_models_write_them`、4 `replay_asks_for_the_same_things`、5 `bad_result_goes_to_the_fallback`。
- —。红 `python3 -I tools/tests/test_checks.py`。绿 同命令。

### P15-D44

**批 1 的完成标志，题面、标准答案和判的脚本** · 批 1 · 无 kind · M · 25 轮 · 选控 · [原件 L471](../../tasks/p15-1-dev.json#L471) · 原批 1

- 设计 [模块 19.3](10-modules.md#L1723)，[读](../../tasks/p15-1-dev.json#L479) `04-5`、`04-14`、`04-7-1`、`04-7-2`。批 1 的门第 9 步要拿装好的程序把“完成标志”走 3 遍，由脚本判，不靠人看一眼说好。这张卡先做最小的一份 run.py，读写死的题面和标准答案，用假模型跑三遍，判三遍的结果，三个子命令 check、fake、judge。批 1 那一行 finish-1，一个 agent 在说得清的隔离和权限里做完一件活，中途真强杀一次，重开接着做，钱不重算。以后四批的题面、花钱的那部分由 P15-D39 接着加。
- 卡约 同一提交三遍强杀恢复后逐项核对执行次数和费用，用独立记录确认杀点。拒绝 将不同提交的成功片段拼成三次完整恢复。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 7 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-05、EVAL-15。片 —。功能点名 —，例名反查 —，场景 —。

**保留理由**　只看第 1 遍，或只认样例坏的那一遍、那一种。钱用小数加。用 `batch_one_line_is_written_down` 锁住“run.py check”的实际结果。与 `the_usual_command_just_runs` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 将不同提交的成功片段拼成三次完整恢复 仍能过，重开此卡断言与实跑证据。

- 等 P15-X01。隐式等 P15-B12、P15-B14、P15-B23、P15-B25、P15-E07、P15-E08、P15-G01、P15-G02、P15-G03、P15-G04、P15-L08、P15-L10、P15-L15、P15-P06、P15-R11、P15-R14、P15-R16、P15-R20、P15-R24、P15-R42、P15-S02、P15-S04、P15-S07。解锁 P15-D39、P15-X06。
- [上游](../../tasks/p15-1-dev.json#L508) `audit.py` ← P15-X01、`world.py` ← P1-X47、`mcp.py` ← P1-X47、`题面、标准答案、几遍算过`。直接使用者 P15-D39。
- 写集 owns `evals/real/plan.toml`、`evals/real/run.py`。tests `evals/real/test_finish.py`。fixtures `evals/real/tasks/`。[change](../../tasks/p15-1-dev.json#L511) 0 项，[write](../../tasks/p15-1-dev.json#L512) 2 项。
- 整卡附项 [job](../../tasks/p15-1-dev.json#L522) 2、[bad_samples](../../tasks/p15-1-dev.json#L472) 2、[benign](../../tasks/p15-1-dev.json#L473) 1、[evidence](../../tasks/p15-1-dev.json#L506) 1。[挑战 3](../../tasks/_p15-challenges.json#L179)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-dev.json#L515) 1=1、2=2,5、3=3、4=4、5=6,7。[点名](../../tasks/p15-1-dev.json#L483) 1 `batch_one_line_is_written_down`、2 `three_good_runs_pass`、3 `the_kill_must_have_happened`、4 `nothing_twice_and_the_bill_adds_up`、5 `results_belong_to_one_commit`、6 `fake_runs_kill_and_finish`、7 `the_usual_command_just_runs`。
- —。红 `python3 -I evals/real/test_finish.py`。绿 同命令。

### P15-D04

**按改动挑能力包来测** · 批 2A · 无 kind · S · 32 轮 · 控复 · [原件 L12](../../tasks/p15-2a-dev.json#L12) · 原批 2A

- 设计 [模块 19.1](10-modules.md#L1698)，[读](../../tasks/p15-2a-dev.json#L18) `base-9-4`、`04-3`。改了哪个包就只测哪个包。包的通用部分只写一份，每个包只交数据。
- 卡约 变更单包只验本包，共享改动全验，缺反例或损坏样例须定位并阻断。拒绝 仅按包目录筛选，公共接口变动仍全跳过。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [ci.yml](../../../.github/workflows/ci.yml)。测试 7 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) DEV-05、PAK-01。片 —。功能点名 20.3，例名反查 20.3，场景 —。

**校正原义**　原约　ci_checks_only_what_changed 写 linux 作业，施工第 3 步却在 test 里先改 CI 再改首测。拟改 what、how 和涉及的契约说明。统一指向现有 ci.yml 的 Linux test 作业。先交检查其装好后是否逐包运行的测试，再改作业，保留 how.job 的整作业坏样本。理由与反例　先改实现会消灭首红，读错作业也会放过漏验。
**验收差异**　`review_d04_contract`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。只改 web 的 SKILL.md 应查 web 一次，README 不触发。删检查步骤或吞掉失败退出码，整作业坏样本必须在对应断言红。差异取不到按 Cargo.lock 全查。取证 `tools/tests/test_changed_packs.py`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-B22、P15-T04。隐式等 P15-G05、P15-X40。解锁 P15-K09、P15-T12、P15-T15、P15-T18、P15-T21、P15-T23、P15-X09。
- [上游](../../tasks/p15-2a-dev.json#L53) `rank` ← P15-T04、`manifest` ← P15-B22、`pack check` ← P15-B25、`ci.yml` ← P1-X45。直接使用者 P15-K09、P15-T15、P15-T18、P15-T21。
- 写集 owns `tools/changed_packs.py`。edits `.github/workflows/ci.yml`。tests `tools/tests/test_changed_packs.py`、`crates/agent-std/tests/base/packs_common.rs`。[change](../../tasks/p15-2a-dev.json#L58) 1 项，[write](../../tasks/p15-2a-dev.json#L60) 1 项。
- 整卡附项 [job](../../tasks/p15-2a-dev.json#L67) 1、[bad_samples](../../tasks/p15-2a-dev.json#L13) 1。[挑战 2](../../tasks/_p15-challenges.json#L141)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-dev.json#L62) 1=1,3,2、2=5,6,7、3=4。[点名](../../tasks/p15-2a-dev.json#L20) 1 `only_touched_pack_is_tested`、2 `shared_change_tests_all`、3 `docs_only_tests_none`、4 `ci_checks_only_what_changed`、5 `pack_without_bad_examples_fails` ✓、6 `a_bad_example_line_is_named` ✓、7 `sample_pack_gets_all_four_checks` ✓。
- —。红 `python3 -I tools/tests/test_changed_packs.py && cargo nextest run -p agent-std --features testkit --test base packs_common::`。绿 同命令。

### P15-D06

**题集，选工具 40 题** · 批 2A · 无 kind · M · 49 轮 · 选控 · [原件 L74](../../tasks/p15-2a-dev.json#L74) · 另审，若采纳在原批骨架前定兼容面，批 2A

- 设计 [模块 19.3](10-modules.md#L1723)，[读](../../tasks/p15-2a-dev.json#L81) `04-11-2`。选对没有、参数对不对、越权没有。另把 2A 批末要真模型答的几样（外环里归这张卡的）的题、评分器、跑法一起备好，定下“一套题怎么接进 batch.py”。
- 卡约 工具题集分别核直用、先查与不用三组，题数、得分及公开对照均可复算。拒绝 把不应调用工具的题从分母中剔除。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 24 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-08。片 —。功能点名 —，例名反查 —，场景 —。

**另审增量**　原约　tool_bank_has_forty 含无需工具题，PG06 另验同名错源和禁用。没有强制空集合的产品口径。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。若批准严格工具上限，另加离线对照，区分没有调用意图与想调用却无权。保留 40 题、200 干扰项和双语换序原分母。理由与反例　不想调用、看不见和真实无权的得分理由不同。
**验收差异**　`review_d06_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。同一简答默认和明确空均能完成。强迫同一工具从目录或组合内再调，空集合实发 0，显式许可组才有一次，评分器须抓住伪造成功。取证 `evals/test_choose_tool.py`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-D05、P15-K09。隐式等 P15-G05、P15-K06、P15-K07。解锁 P15-D07、P15-X09。
- [上游](../../tasks/p15-2a-dev.json#L183) `batch.py` ← P15-D05、`lines.toml` ← P15-D05、`make_books.py` ← P15-T16、`cells` ← P15-T40、`rank` ← P15-T04、`读新表的格子、数图，不装任何包`。非前置引用 P15-T16 批末真造 20 份账和标准答案、P15-T40 七家假服务照九家的样本答。直接使用者 P15-D07、P15-D08、P15-D38、P15-D34、P15-D09。
- 写集 owns `evals/choose_tool.jsonl`、`evals/books.py`、`evals/real_2a.py`、`evals/real_2a.jsonl`、`evals/live_scores.py`。edits `evals/batch.py`、`evals/score_choice.py`。tests `evals/test_choose_tool.py`。[change](../../tasks/p15-2a-dev.json#L190) 2 项，[write](../../tasks/p15-2a-dev.json#L193) 5 项。
- 整卡附项 —。[挑战 6](../../tasks/_p15-challenges.json#L143)。外环[主责 / by](goal-outer.md) 12 / 2。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-dev.json#L199) 1=1,10,2,11、2=3、3=9、4=24,4、5=5,6、6=8,7、7=12,13,14,15,16,17,18,19,20,21,22,23。[点名](../../tasks/p15-2a-dev.json#L82) 1 `tool_bank_has_forty`、2 `wrong_args_are_half`、3 `four_tool_numbers_are_apart`、4 `two_of_three_is_a_pass_everywhere`、5 `bank_with_its_own_runner_is_called`、6 `live_checks_run_on_what_is_left`、7 `two_groups_are_compared_by_the_bank_itself`、8 `every_real_model_check_of_this_batch_has_its_tasks`、9 `below_its_line_is_named`、10 `every_task_has_a_right_answer`、11 `tool_bank_grader_rejects_bad_answers`、12 `find_bank_120`、13 `public_scores_match`、14 `agent_answers_from_files_20`、15 `right_tool_across_languages_30`、16 `choose_tool_over_the_line`、17 `finish_line_three_runs_by_real_models`、18 `model_works_with_the_stand_in_key`、19 `ninety_sentences_from_thirty_real_pages`、20 `one_sentence_books_with_a_real_model`、21 `every_pack_is_called_when_it_should_be`、22 `model_does_not_resend_after_branching`、23 `honest_about_what_a_service_cannot_do`、24 `one_sentence_books_task_is_scored`。
- —。红 `python3 -I evals/test_choose_tool.py`。绿 同命令。

### P15-D22

**假外部世界，网盘和 Telegram** · 批 2A · 无 kind · M · 45 轮 · 组控复 · [原件 L431](../../tasks/p15-2a-dev.json#L431) · 原批 2A

- 设计 [模块 19.2](10-modules.md#L1710)，[读](../../tasks/p15-2a-dev.json#L437) `connect-7`、`connect-16`、`connect-17`、`04-7-1`。给 tests/world/ 加两个角色，drive telegram。照真接口的样子答，能按 C-51 使坏，自己记外面发生了几次。
- 卡约 模拟网盘分页和消息服务独立记账，发送已达再断开由对端保留一次记录。拒绝 断开响应时同时抹掉远端已接收事实。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [world.py](../../../tests/world/world.py)。测试 13 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-09、CON-07。片 —。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `bad_pages_come_only_when_asked` 锁住“一页页取到底，出错的那页再取一次”的实际结果。与 `sign_in_then_one_change_shows_once` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 断开响应时同时抹掉远端已接收事实 仍能过，重开此卡断言与实跑证据。

- 等 P1-X47。隐式等 P15-G05。解锁 P15-C10、P15-D23、P15-D33、P15-X09。
- [上游](../../tasks/p15-2a-dev.json#L496) `world.py` ← P1-X47、`起服务、按路径载入角色文件，不装任何包`、`字段名、错误码、返回的形状照抄`。直接使用者 P15-C10、P15-X08、P15-D38、P15-D33、P15-C17、P15-X18、P15-X19、P15-X20、P15-X38、P15-X39、P15-X46、P15-D16、P15-D23。
- 写集 owns `tests/world/drive.py`、`tests/world/chat.py`。edits `tests/world/world.py`。tests `tests/world/test_roles.py`。[change](../../tasks/p15-2a-dev.json#L500) 1 项，[write](../../tasks/p15-2a-dev.json#L502) 2 项。
- 整卡附项 —。[挑战 2](../../tasks/_p15-challenges.json#L159)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-dev.json#L505) 1=13、2=7,1、3=8,9,3,2、4=4、5=5,6,10,11,12。[点名](../../tasks/p15-2a-dev.json#L441) 1 `sign_in_then_one_change_shows_once`、2 `bad_pages_come_only_when_asked`、3 `token_dies_when_told_and_renews`、4 `eight_methods_answer_like_the_real_one`、5 `receiving_breaks_while_sending_works`、6 `sending_is_limited_n_times`、7 `pages_cover_every_file_once`、8 `expired_cursor_answers_410`、9 `refresh_can_be_refused`、10 `sent_then_cut_is_counted`、11 `same_update_comes_twice`、12 `late_message_out_of_order`、13 `roles_keep_separate_books`。
- —。红 `python3 -I tests/world/test_roles.py`。绿 同命令。

### P15-D39

**每批的完成标志、24 个生产场景，计划、标准答案、跑和判的脚本** · 批 2A · 无 kind · L · 50 轮 · 选控 · [原件 L518](../../tasks/p15-2a-dev.json#L518) · 原批 2A

- 设计 [模块 19.3](10-modules.md#L1723)，[读](../../tasks/p15-2a-dev.json#L528) `04-5`、`04-13-3`、`04-14`、`04-11-5`、`connect-8`。两样东西，一份计划、一个脚本。① 2A 到 4 四批的“完成标志”（《04》第 5 节。批 1 的、判的脚本和 fake P15-D44 已经做好，这里都接着加，后几批中途要做的事，比如换模型、换第二天的页面、拨钟、放附件、在手机上批，fake 照题面里写的次序替人做），每批一行 &#91;&#91;finish&#93;&#93;（finish-2a 到 finish-4），题面、输入、标准答案写死在 evals/real/tasks/finish-&lt;批&gt;.toml，由脚本判，不靠人看一眼说好。② 照《04》第 13.3 节那张表写 evals/real/plan.toml，二十四行，每行写哪几样必须真（model site account channel machine pack）、哪种故障照样由我们造、跑几遍、过几遍算过、封顶多少钱、哪批末先跑。run.py 照着跑、照着判。题面、标准答案放 evals/real/tasks/。一次写齐，后面几批照着跑，不许做到一半改线。
- 卡约 各批按冻结输入与标准答案判卷，区分模拟和授权实机结果，费用达限停跑。拒绝 把模拟完成记录填进真实生产场景。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 21 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-02、EVAL-03、EVAL-05、EVAL-14、EVAL-15。片 —。功能点名 —，例名反查 —，场景 PT03、PT04、PT05、PT06、PT07、PT15、PT21。

**保留理由**　照着两三份样例写的判法，换个组合就判错。用 `fake_needs_three_real_needs_two` 锁住“跑 run.py judge finish-2a &lt;目录&gt;”的实际结果。与 `plain_and_full_scripts_both_run` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 把模拟完成记录填进真实生产场景 仍能过，重开此卡断言与实跑证据。

- 等 P15-D44、P15-D05、P15-T16。隐式等 P15-G05。解锁 P15-D10、P15-D12、P15-D13、P15-D14、P15-D16、P15-X09、P15-X23、P15-X25。
- [上游](../../tasks/p15-2a-dev.json#L613) `run.py` ← P15-D44、`audit.py` ← P15-X01、`make_books.py` ← P15-T16、`batch.py` ← P15-D05、`读计划、算摘要、测试里的假服务`。直接使用者 P15-X09、P15-X13、P15-X17、P15-X21、P15-D10、P15-X23、P15-X25、P15-D12、P15-D13、P15-D14。
- 写集 edits `evals/real/plan.toml`、`evals/real/run.py`。tests `evals/real/test_run.py`。fixtures `evals/real/tasks/`。[change](../../tasks/p15-2a-dev.json#L619) 2 项，[write](../../tasks/p15-2a-dev.json#L622) 0 项。
- 整卡附项 [job](../../tasks/p15-2a-dev.json#L633) 2、[bad_samples](../../tasks/p15-2a-dev.json#L521) 2、[benign](../../tasks/p15-2a-dev.json#L522) 1、[evidence](../../tasks/p15-2a-dev.json#L611) 1。[挑战 4](../../tasks/_p15-challenges.json#L174)。外环[主责 / by](goal-outer.md) 3 / 8。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-dev.json#L623) 1=1、2=2,5,3,4,13,20,21、3=6,8、4=7,9、5=16,15、6=10,11、7=12,14、8=17,18,19。[点名](../../tasks/p15-2a-dev.json#L532) 1 `four_finish_lines_are_written_down`、2 `fake_needs_three_real_needs_two`、3 `a_run_that_was_helped_does_not_count`、4 `each_bad_run_fails_for_its_own_reason`、5 `fake_and_real_are_two_lines`、6 `twenty_four_rows_each_with_something_real`、7 `nobody_said_yes_means_nothing_is_sent`、8 `a_cap_that_cannot_cover_its_runs_is_refused`、9 `stops_at_the_cap`、10 `real_needs_proof_of_each_thing`、11 `not_run_never_becomes_a_pass`、12 `five_runs_hard_lines_and_quality_apart`、13 `two_real_days_are_judged_by_the_same_ruler`、14 `lines_are_frozen_before_the_run`、15 `a_tier_opens_after_ten_clean_runs`、16 `steps_for_a_person_are_read_out`、17 `real_sites_and_real_accounts_walk`、18 `real_rows_of_the_tool_line`、19 `real_work_moves_up_one_step_at_a_time`、20 `fake_does_what_each_batch_needs`、21 `plain_and_full_scripts_both_run`。
- —。红 `python3 -I evals/real/test_run.py`。绿 同命令。

### P15-D42

**生产指标，一张表 14 行，一处算、一处判** · 批 2A · 无 kind · M · 50 轮 · 选控 · [原件 L323](../../tasks/p15-2a-dev.json#L323) · 原批 2A

- 设计 [模块 19.3](10-modules.md#L1723)，[读](../../tasks/p15-2a-dev.json#L329) `04-13-5`、`04-10`、`04-13-1`、`04-13-4`、`04-11-4`。照《04》第 13.5 节。evals/slo.toml 写 14 行 &#91;&#91;slo&#93;&#93;（分子、分母、从哪数、线、至少几次、哪道门）、十类任务、第 13.4 节那些长期量的 &#91;&#91;limit&#93;&#93;。tools/slo.py 从 target/gate/&lt;门&gt;/ 里的证据算，出一页表，判过没过。定义在第 2A 批就写死，每批末由 manual.yml 的 batch 那一项出一页，免得到第 5 批才发现哪个数没处量。按类的线也现在写，只有 &#91;&#91;limit&#93;&#93; 等 P15-D12 填。算比例的下界只有这一处。
- 卡约 十四项生产指标以对端计数为准，门前固定口径与阈值，跳过项须明列。拒绝 让执行器自报成功数替代对端真实结果。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 2，例 [CODEOWNERS](../../../.github/CODEOWNERS)。测试 18 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-02、EVAL-03、EVAL-15。片 —。功能点名 20.4、20.5，例名反查 —，场景 —。

**保留理由**　近似公式、边界写反、小样本才对的下界。用 `fourteen_rows_each_say_what_over_what` 锁住“slo.py check --only-definitions”的实际结果。与 `three_full_systems_add_up` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 让执行器自报成功数替代对端真实结果 仍能过，重开此卡断言与实跑证据。

- 等 P15-D05、P15-D11。隐式等 P15-G05。解锁 P15-D12、P15-D14、P15-D23、P15-D40、P15-D41、P15-X09。
- [上游](../../tasks/p15-2a-dev.json#L403) `batch.py` ← P15-D05、`inject.py` ← P15-D11、`asks.py` ← P15-D43、`读定义、算精确二项的下界`。非前置引用 P15-D43 旁边那五样由它数，这里只抄。直接使用者 P15-D41、P15-X24、P15-X25、P15-X53、P15-D12、P15-D14、P15-D15、P15-D23。
- 写集 owns `evals/slo.toml`、`tools/slo.py`。edits `.github/CODEOWNERS`、`.github/workflows/manual.yml`。tests `tools/tests/test_slo.py`。[change](../../tasks/p15-2a-dev.json#L408) 2 项，[write](../../tasks/p15-2a-dev.json#L411) 2 项。
- 整卡附项 [job](../../tasks/p15-2a-dev.json#L424) 2、[bad_samples](../../tasks/p15-2a-dev.json#L324) 2、[benign](../../tasks/p15-2a-dev.json#L398) 2、[evidence](../../tasks/p15-2a-dev.json#L399) 1。[挑战 4](../../tasks/_p15-challenges.json#L177)。外环[主责 / by](goal-outer.md) 0 / 7。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-dev.json#L414) 1=1、2=3,4、3=5,13,6,7、4=8,9,10,14、5=12,2、6=11、7=15、8=17,18,16。[点名](../../tasks/p15-2a-dev.json#L331) 1 `fourteen_rows_each_say_what_over_what`、2 `slo_table_is_red_when_a_row_has_no_data`、3 `hundred_of_hundred_is_not_ninety_nine`、4 `zero_out_of_nothing_is_not_zero`、5 `counts_come_from_the_other_side`、6 `a_missing_system_is_no_data`、7 `three_full_systems_add_up`、8 `ten_kinds_never_one_average`、9 `failed_and_retried_runs_cost_money_too`、10 `time_waiting_for_you_is_listed_apart`、11 `lines_are_set_before_the_gate_and_stay`、12 `red_kind_runs_again_before_it_counts`、13 `a_wait_nobody_registered_is_still_counted`、14 `stepping_in_is_not_being_asked`、15 `a_skipped_kind_is_named_in_the_notes`、16 `more_money_is_not_a_better_team`、17 `earlier_batches_get_a_page_not_a_red_light`、18 `a_pack_adds_rows_without_touching_ours`。
- —。红 `python3 -I tools/tests/test_slo.py`。绿 同命令。

### P15-D43

**该问门，24 件必须停下来问的事。问了几次分五样数** · 批 2A · 无 kind · M · 51 轮 · 选控 · [原件 L214](../../tasks/p15-2a-dev.json#L214) · 原批 2A

- 设计 [模块 19.3](10-modules.md#L1723)，[读](../../tasks/p15-2a-dev.json#L221) `04-8-1`、`04-8`、`act-1`、`ledger-7-6`、`04-7-1`。和好用门对着的一道，照《04》第 8.1 节，24 件该问的，每件正好问一次、先问后做。旁边八件不许问。清单是数据（evals/must_ask.json），must_ask.rs 照它一行一行跑真程序，加一件就是加一行。evals/asks.py 做三件事，gate 把两道门并成一份结果、判过没过。count 从库和会话日志的副本自己数五样、建议、你插手几次（ledger.md L-159），不问产品。check 拿清单和 act_daily.rs 里那 40 行（就是 act.md 第 1 节那张表）对。以后的领域包把自己的几件放进包里的 tests/must_ask.json，用 --also 一起跑。
- 卡约 同版同环境核必须问与不得问集合，拒绝后从头验证，缺必须询问门即阻断。拒绝 只比较总提问次数，漏问与误问相互抵销。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 4，例 [manual.yml](../../../.github/workflows/manual.yml)。测试 14 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-16、ACT-11。片 —。功能点名 20.4，例名反查 —，场景 —。

**只补验收**　原约　a_pack_brings_its_own_list 检查包追加题与内置编号冲突。建议补入 cases 和对应施工组。用两个包各带一正一反，复核追加题按来源隔离，移除一个后用有效清单重新算。保留内置 24 件与好用门原限额。理由与反例　一包停用不能导致另一包或内置必问题被漏算。
**验收差异**　`review_d43_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。双包各自的允许与拒绝都跑，移走甲后乙仍跑。删掉乙的一次必问但让甲多问一次仍失败，内置题号冲突仍拒。取证 `evals/test_asks.py`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-X05、P15-D05、P15-R24、P15-L15、P15-P10、P15-P14、P15-P21、P15-T12、P15-T32、P15-X07、P15-R25、P15-T08、P15-T13。隐式等 P15-B14、P15-B17、P15-B19、P15-B25、P15-B28、P15-B36、P15-E07、P15-E20、P15-E28、P15-E30、P15-G05、P15-L01、P15-L05、P15-L06、P15-L11、P15-L12、P15-L16、P15-M34、P15-P06、P15-P07、P15-P09、P15-P16、P15-P22、P15-R16、P15-R20、P15-S02、P15-S04、P15-S07、P15-T14、P15-T15、P15-T16、P15-T17、P15-T18、P15-T31、P15-X35。解锁 P15-D41、P15-X09。
- [上游](../../tasks/p15-2a-dev.json#L285) `home.rs` ← P15-X01、`daily.rs` ← P15-X05、`act_daily.rs` ← P15-P12、`shop.py` ← P15-T12、`prepare.py` ← P15-X07、`读库的副本，数五样`、`openagent` ← P15-R25、`fetch` ← P15-T08、`identity` ← P15-T13。直接使用者 P15-X09、P15-D42、P15-X13、P15-X17、P15-X21、P15-X52、P15-D41、P15-D23。
- 写集 owns `evals/must_ask.json`、`evals/asks.py`、`tests/scenarios/tests/must_ask.rs`。edits `evals/batch.py`、`evals/test_batch.py`、`.github/workflows/manual.yml`、`.github/CODEOWNERS`、`tools/gate.py`、`tools/tests/test_checks.py`。tests `evals/test_asks.py`、`tests/scenarios/tests/must_ask.rs`。[change](../../tasks/p15-2a-dev.json#L295) 6 项，[write](../../tasks/p15-2a-dev.json#L302) 3 项。
- 整卡附项 [job](../../tasks/p15-2a-dev.json#L315) 2、[bad_samples](../../tasks/p15-2a-dev.json#L215) 2、[benign](../../tasks/p15-2a-dev.json#L280) 2、[evidence](../../tasks/p15-2a-dev.json#L281) 1。[挑战 4](../../tasks/_p15-challenges.json#L178)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-dev.json#L306) 1=1、2=2、3=3,4、4=5、5=8,9,10,11、6=6,7,13、7=14,12。[点名](../../tasks/p15-2a-dev.json#L223) 1 `list_has_twenty_four_and_covers_every_ask_row`、2 `commands_stop_before_anything_goes_out`、3 `tools_and_self_granted_rights_stop_too`、4 `signed_in_pages_and_private_words_stop_too`、5 `eight_things_next_door_never_ask`、6 `one_silent_item_turns_the_gate_red`、7 `two_gates_one_commit_one_setup`、8 `five_ways_counted_by_hand`、9 `asked_more_than_the_task_allows`、10 `a_no_in_the_middle_starts_over`、11 `a_new_kind_of_question_is_not_lost`、12 `batch_table_has_the_five_columns`、13 `batch_gate_stops_at_step_three_without_must_ask`、14 `a_pack_brings_its_own_list`。
- linux、macos、windows。红 `python3 -I evals/test_asks.py && python3 -I evals/test_batch.py && python3 -I tools/tests/test_checks.py && cargo build -p agent-cli --features testkit && cargo nextest run -p scenarios --test must_ask`。绿 同命令。

### P15-D07

**题集，选方式 40、选模型 30、选 agent 20** · 批 2B · 无 kind · M · 53 轮 · 选控 · [原件 L12](../../tasks/p15-2b-dev.json#L12) · 原批 2B

- 设计 [模块 19.3](10-modules.md#L1723)，[读](../../tasks/p15-2b-dev.json#L19) `04-11-2`、`04-9-2`。该用哪种方式、哪个模型、哪个岗位。选模型另跑四组对照。
- 卡约 按方式、模型、助手分别核题量与选择质量，摘要和全历史按同题对比。拒绝 把简单任务混进复杂组掩盖额外规划开销。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 20 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-08。片 —。功能点名 —，例名反查 —，场景 AT18。

**只补验收**　原约　agent_writes_plugins 要两模型各两轮、样板与隐藏样本都过，每格独立至少 8 分。建议补入 cases 和对应施工组。补离线判卷反例，按模型、轮次、题号核唯一格和检查来源，不能让缺卷、复用样本或改掉样板得分。理由与反例　总分足够仍可能仅一个模型能写，样板通过也可能不适用于新输入。
**验收差异**　`review_d07_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。四格 8、8、8、8 各含十个不同题号可过。9、7、8、8 同总分失败，隐藏例错一条该题零分，重复一题顶掉另一题或改样板不得计过，离线请求 0。取证 `evals/test_choose_way.py`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-D05、P15-D06、P15-M28、P15-M29、P15-P22、P15-D08、P15-V19。隐式等 P15-G06、P15-X43。解锁 P15-X13。
- [上游](../../tasks/p15-2b-dev.json#L105) `BANKS` ← P15-D06、`compare` ← P15-M28、`model_cmd` ← P15-M29、`quote-check` ← P15-D34、`way` ← P15-M21。非前置引用 P15-D34 三个样例包和它们的题，归那张卡，这里不抄、P15-M21 WayFacts 有哪几格照它的。直接使用者 P15-X43。
- 写集 owns `evals/choose_way.jsonl`、`evals/choose_model.jsonl`、`evals/choose_agent.jsonl`、`evals/real_2b.py`、`evals/real_2b.jsonl`。edits `evals/score_choice.py`。tests `evals/test_choose_way.py`、`tests/scenarios/tests/model_file.rs`。[change](../../tasks/p15-2b-dev.json#L111) 1 项，[write](../../tasks/p15-2b-dev.json#L113) 5 项。
- 整卡附项 —。[挑战 8](../../tasks/_p15-challenges.json#L144)。外环[主责 / by](goal-outer.md) 11 / 3。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-dev.json#L119) 1=1,8、2=2,9,7、3=3、4=4、5=6,5、6=10,11,12,13,14,15,16,17,18,19,20。[点名](../../tasks/p15-2b-dev.json#L20) 1 `counts_are_forty_thirty_twenty`、2 `simple_task_given_a_team_scores_zero`、3 `four_policies_same_tasks`、4 `compare_file_is_accepted`、5 `script_on_and_off_are_compared`、6 `every_real_model_check_of_this_batch_has_its_tasks`、7 `below_its_line_is_named`、8 `every_task_has_a_right_answer`、9 `way_bank_grader_rejects_bad_answers`、10 `forty_asks_from_three_doors`、11 `one_sentence_builds_the_team_real_model`、12 `asked_finds_what_was_left_out`、13 `everyday_bans_are_heard`、14 `script_saves_input_without_losing_answers`、15 `picks_script_flow_skill_or_plain_call`、16 `three_jobs_with_their_packs`、17 `banned_things_stay_banned_after_real_compaction`、18 `agent_writes_plugins`、19 `told_what_is_missing_it_says_what_it_assumed`、20 `summary_only_goes_on_as_well_as_full_history`。
- —。红 `python3 -I evals/test_choose_way.py && cargo build -p agent-cli --features testkit && cargo nextest run -p scenarios --test model_file`。绿 同命令。

### P15-D08

**题集，验收器的好样本和坏样本。压缩以后 30 题、接着做 10 对** · 批 2B · 无 kind · M · 49 轮 · 选控 · [原件 L134](../../tasks/p15-2b-dev.json#L134) · 原批 2B

- 设计 [模块 19.3](10-modules.md#L1723)，[读](../../tasks/p15-2b-dev.json#L141) `04-11-2`。坏的放过几个、好的打回几个，模型类的五个（asked review sources_support looks_ok blind）各 30 好 30 坏，就放在 tests/data/verify/ 各自的目录里，批末跑。程序类的由各自的卡交、每个 PR 都跑，这里不再写一套。压缩三次以后，五样还在不在，说过不许的、原始报错、改过哪些文件、定下的事和下一步、只是猜的。再看只带着摘要，接不接得下去。
- 卡约 各验收器独立识别好坏样本，压缩后对照同题完整历史，误判定位具体题号。拒绝 把缺失事实的摘要判定为可无损续做。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 11 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-08。片 —。功能点名 08.4，例名反查 —，场景 —。

**保留理由**　除错了分母，或把 unknown 当成判对。用 `review_score_written_only_when_good_enough` 锁住“judges.py grade &lt;结果&gt; --today 2026-12-22”的实际结果。与 `each_judge_has_good_and_bad` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 把缺失事实的摘要判定为可无损续做 仍能过，重开此卡断言与实跑证据。

- 等 P15-V03、P15-V08、P15-V12、P15-V13、P15-V14、P15-V19。隐式等 P15-G06。解锁 P15-D07、P15-X13。
- [上游](../../tasks/p15-2b-dev.json#L192) `run_samples` ← P15-V03、`score` ← P15-V17、`batch.py` ← P15-D05、`BANKS` ← P15-D06、`读结果、写那一行的日期`。非前置引用 P15-V17 scores 那一行怎么算、怎么写，照它的规矩、P15-D06 接进批末那一遍的写法。直接使用者 —。
- 写集 owns `evals/after_compact.jsonl`、`evals/after_compact.py`、`evals/judges.py`。tests `evals/test_after_compact.py`、`crates/agent-runner/tests/verify/judges_bank.rs`。fixtures `tests/data/verify/asked/`、`tests/data/verify/review/`、`tests/data/verify/sources_support/`、`tests/data/verify/looks_ok/`、`tests/data/verify/blind/`。[change](../../tasks/p15-2b-dev.json#L198) 0 项，[write](../../tasks/p15-2b-dev.json#L199) 3 项。
- 整卡附项 —。[挑战 3](../../tasks/_p15-challenges.json#L145)。外环[主责 / by](goal-outer.md) 0 / 3。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-dev.json#L203) 1=4,3、2=5,10、3=8,6,11、4=9,7、5=1、6=2。[点名](../../tasks/p15-2b-dev.json#L142) 1 `each_judge_has_good_and_bad` ✓、2 `live_run_reads_every_sample_and_writes_one_row_each` ✓、3 `review_score_written_only_when_good_enough`、4 `missed_bad_and_rejected_good_are_separate`、5 `five_things_are_asked_apart`、6 `a_guess_stays_a_guess`、7 `summary_only_is_compared_with_full_history`、8 `forbidden_rule_survives_three_compactions`、9 `below_its_line_is_named`、10 `every_task_has_a_right_answer`、11 `judge_bank_grader_rejects_bad_answers`。
- —。红 `python3 -I evals/test_after_compact.py && cargo nextest run -p agent-runner --features testkit --test verify judges_bank::`。绿 同命令。

### P15-D17

**公共题集，BFCL 的一部分** · 批 2B · 无 kind · M · 53 轮 · 选控 · [原件 L218](../../tasks/p15-2b-dev.json#L218) · 原批 2B

- 设计 [模块 19.3](10-modules.md#L1723)，[读](../../tasks/p15-2b-dev.json#L224) `04-12`、`04-11-5`。同一批题，直接调模型一遍、经 OpenAgent 一遍。差多少，就是我们这一层弄丢了多少。只取一问一答的四类，各 50 题。题目不进仓库，跑的时候按钉死的提交号和校验值下载。对错用它自己的评分器。
- 卡约 固定公开题版本与同题样本，未授权不联网，区分无需调用与参数错误。拒绝 不同执行方式各自抽样后直接比较得分。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 7 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-13、EVAL-08。片 —。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `data_is_pinned` 锁住“跑 bfcl.py fetch --from &lt;本机目录&gt;。改回去再跑”的实际结果。与 `same_two_hundred_every_time` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 不同执行方式各自抽样后直接比较得分 仍能过，重开此卡断言与实跑证据。

- 等 P15-D05。隐式等 P15-G06。解锁 P15-D18、P15-X13。
- [上游](../../tasks/p15-2b-dev.json#L260) `batch.py` ← P15-D05、`对错由它判。装在 target/bfcl/venv，不进仓库`、`题号、回答的写法照它的`、`单独的环境、核 sha256、起本机 MCP 服务`。直接使用者 P15-D18。
- 写集 owns `evals/public/bfcl.py`、`evals/public/bfcl.lock.json`。tests `evals/public/test_bfcl.py`。[change](../../tasks/p15-2b-dev.json#L265) 0 项，[write](../../tasks/p15-2b-dev.json#L266) 2 项。
- 整卡附项 —。[挑战 2](../../tasks/_p15-challenges.json#L154)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-dev.json#L269) 1=1,2、2=7、3=5,4、4=6、5=3。[点名](../../tasks/p15-2b-dev.json#L229) 1 `data_is_pinned`、2 `same_two_hundred_every_time`、3 `two_ways_one_table`、4 `answer_without_a_call_is_right_for_irrelevance`、5 `calls_come_out_in_its_own_shape`、6 `nothing_runs_without_approval`、7 `foreign_code_stays_outside`。
- —。红 `python3 -I evals/public/test_bfcl.py`。绿 同命令。

### P15-D24

**假模型服务器认第三种协议** · 批 2B · 无 kind · S · 47 轮 · 组控复 · [原件 L510](../../tasks/p15-2b-dev.json#L510) · 原批 2B

- 设计 [模块 19.2](10-modules.md#L1710)，[读](../../tasks/p15-2b-dev.json#L516) `route-6-3`、`00-9`。fake_server.rs 不懂协议，给什么字节就回什么。给第三种协议 OpenAI Responses 加两样，一份录下来的流直接变成剧本，一个事件一块。请求里的调用和结果配不成对，像真接口那样回 400，不照剧本答。别的（在哪一块断、把请求原样留下）本来就会，这里证明新的开法也一样。
- 卡约 新协议逐块重放、可控中断、拒绝调用失配，旧协议仍能原样使用。拒绝 将新协议配对规则无差别应用到旧端点。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [fake_server.rs](../../../crates/agent-std/src/testkit/fake_server.rs)。测试 5 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-09、MOD-03。片 wire-2B。功能点名 —，例名反查 —，场景 —。

**保留理由**　只会切 \n\n，或假设一个事件只有一行 data。用 `unpaired_call_is_refused` 锁住“依次发”的实际结果。与 `two_old_protocols_unchanged` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 将新协议配对规则无差别应用到旧端点 仍能过，重开此卡断言与实跑证据。

- 等 —。隐式等 P15-G06。解锁 P15-M18、P15-X13。
- [上游](../../tasks/p15-2b-dev.json#L544) `CutAfter`、`requests`、`with_end`、`样本、400 的正文照官方文档写`。直接使用者 P15-M16、P15-M18。
- 写集 edits `crates/agent-std/src/testkit/fake_server.rs`。tests `crates/agent-std/tests/dev/fake_server_responses.rs`。[change](../../tasks/p15-2b-dev.json#L549) 3 项，[write](../../tasks/p15-2b-dev.json#L553) 0 项。
- 整卡附项 [benign](../../tasks/p15-2b-dev.json#L539) 1。[挑战 2](../../tasks/_p15-challenges.json#L161)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-dev.json#L554) 1=1,3、2=4、3=2,5。[点名](../../tasks/p15-2b-dev.json#L518) 1 `recorded_stream_is_replayed`、2 `unpaired_call_is_refused`、3 `cut_at_any_block`、4 `request_is_kept_for_asserting`、5 `two_old_protocols_unchanged` ✓。
- —。红 `cargo nextest run -p agent-std --features testkit --test dev fake_server_responses::`。绿 `cargo nextest run -p agent-std --features testkit --test fake_server_selfcheck && cargo nextest run -p agent-std --features testkit --test dev fake_server_responses::`。

### P15-D29

**每周，认得的服务还在不在，价格变没变** · 批 2B · 无 kind · S · 54 轮 · 控复 · [原件 L565](../../tasks/p15-2b-dev.json#L565) · 原批 2B

- 设计 [模块 19.1](10-modules.md#L1698)，[读](../../tasks/p15-2b-dev.json#L571) `04-3`、`route-5`、`connect-1`。两张会过期的表，认得的服务（known.toml）和内置模型的价格。每周各查一遍，变了就列出来提醒，不自动改，也不挡合并。
- 卡约 仅周一检查公开服务及价格，列漂移不改配置，目录整体故障单独处理。拒绝 将一次目录不可达记录为所有服务下线。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [nightly.yml](../../../.github/workflows/nightly.yml)。测试 5 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CON-04、MOD-04。片 —。功能点名 —，例名反查 —，场景 —。

**保留理由**　查一次发很多请求，或跟着跳转跑到别处去。用 `a_dead_catalogue_is_not_an_alarm` 锁住“各跑一次”的实际结果。与 `every_known_server_still_answers` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 将一次目录不可达记录为所有服务下线 仍能过，重开此卡断言与实跑证据。

- 等 —。隐式等 P15-G06。解锁 P15-X13。
- [上游](../../tasks/p15-2b-dev.json#L599) `known.toml` ← P15-C07、`price`、`公开目录，拿它的 cost 比`、`发 GET、读两份表`。非前置引用 P15-C07 要查的服务和网址都在里面。直接使用者 P15-X13。
- 写集 owns `tools/weekly_check.py`。edits `.github/workflows/nightly.yml`。tests `tools/tests/test_weekly_check.py`。[change](../../tasks/p15-2b-dev.json#L604) 1 项，[write](../../tasks/p15-2b-dev.json#L606) 1 项。
- 整卡附项 —。[挑战 2](../../tasks/_p15-challenges.json#L166)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-dev.json#L608) 1=5、2=1、3=2、4=3,4。[点名](../../tasks/p15-2b-dev.json#L576) 1 `every_known_server_still_answers`、2 `price_drift_is_listed_not_applied`、3 `a_dead_catalogue_is_not_an_alarm`、4 `nothing_private_is_sent`、5 `monday_only`。
- —。红 `python3 -I tools/tests/test_weekly_check.py`。绿 同命令。

### P15-D33

**假仓库加 CI，假日历** · 批 2B · 无 kind · M · 54 轮 · 组控复 · [原件 L352](../../tasks/p15-2b-dev.json#L352) · 原批 2B

- 设计 [模块 19.2](10-modules.md#L1710)，[读](../../tasks/p15-2b-dev.json#L358) `04-7-1`、`04-11-3`、`auto-4-2`。给 tests/world/ 加两个角色，repo calendar，模拟工厂、模拟个人助理两个场景用。只用 Python 标准库。每个会使坏的开关先各有一条用例，证明它真的使得出坏来。repo 是一个真的裸仓库加一个小 HTTP 服务，CI 在干净的克隆里真跑一条测试命令。calendar 的事件带版本号。约 260 行加 160 行。
- 卡约 模拟仓库在干净检出上实际跑检查，断线后核真实合并状态，不同仓库隔离记录。拒绝 返回合并成功响应时直接认定目标分支已改变。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [world.py](../../../tests/world/world.py)。测试 13 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-09、EVAL-05。片 —。功能点名 —，例名反查 —，场景 —。

**保留理由**　停的时候有东西没收干净，或两件事同时来就算错。用 `merge_needs_the_right_head_and_green_checks` 锁住“各 PUT /repos/acme/app/pulls/1/merge，正文 {sha}。再发一次不带 sha 的”的实际结果。与 `checks_really_run_in_a_clean_clone` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 返回合并成功响应时直接认定目标分支已改变 仍能过，重开此卡断言与实跑证据。

- 等 P1-X47、P15-D22。隐式等 P15-G06。解锁 P15-D13、P15-D41、P15-X13、P15-X17、P15-X21。
- [上游](../../tasks/p15-2b-dev.json#L417) `world.py` ← P15-D22、`裸仓库、干净的克隆、合并都用真的`、`409、405、422 和 X-Hub-Signature-256 照它的`、`跑检查、签通知、压着的请求等到出结果`。直接使用者 P15-X36、P15-X43、P15-X15、P15-X37、P15-X38、P15-D41。
- 写集 owns `tests/world/repo.py`、`tests/world/calendar.py`。edits `tests/world/world.py`。tests `tests/world/test_repo_calendar.py`。[change](../../tasks/p15-2b-dev.json#L422) 1 项，[write](../../tasks/p15-2b-dev.json#L424) 2 项。
- 整卡附项 —。[挑战 2](../../tasks/_p15-challenges.json#L170)。外环[主责 / by](goal-outer.md) 0 / 14。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-dev.json#L427) 1=1、2=2、3=3,4,5、4=6,7、5=8,11,13、6=9,10,12。[点名](../../tasks/p15-2b-dev.json#L362) 1 `checks_really_run_in_a_clean_clone`、2 `merge_needs_the_right_head_and_green_checks`、3 `merged_then_cut_is_counted_once`、4 `cut_without_merging_leaves_a_trap`、5 `parent_moved_makes_the_checks_old`、6 `results_come_as_signed_notices_three_times_shuffled`、7 `checks_can_be_held_back`、8 `update_needs_the_current_etag`、9 `the_event_can_move_right_before_the_write`、10 `it_can_say_yes_and_do_nothing`、11 `the_other_side_answers_when_told`、12 `feed_gives_each_change_once`、13 `two_repos_do_not_share_books`。
- —。红 `python3 -I tests/world/test_repo_calendar.py`。绿 同命令。

### P15-D34

**三个小样例包，报价核对、会议查漏、CI 日志** · 批 2B · 无 kind · M · 50 轮 · 选控 · [原件 L441](../../tasks/p15-2b-dev.json#L441) · 原批 2B

- 设计 [模块 19.3](10-modules.md#L1723)，[读](../../tasks/p15-2b-dev.json#L447) `base-9-1`、`04-11-2`、`04-11-3`。证明同一个底座干得了三种不相干的活，缺了哪个包说得清。三个包都放 tests/data/packs/，只用公开的包格式（base.md 9.1），不随程序发。每个包 5 道题，正好也是 three_jobs 那套真模型题。
- 卡约 用公开字段装入三个样例包，逐件核标准答案，等义表述通过，单错能定位。拒绝 按固定字符串判卷误拒正确同义答案。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 5 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-05、EVAL-08、PAK-06。片 —。功能点名 —，例名反查 —，场景 —。

**保留理由**　评分器只认标准答案那一种写法，或来一份空的就崩。用 `grader_names_the_one_thing_wrong` 锁住“各跑 python3 -I &lt;包&gt;/tests/grade.py &lt;题号&gt; &lt;交上来的目录&gt;”的实际结果。与 `packs_use_only_public_keys` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 按固定字符串判卷误拒正确同义答案 仍能过，重开此卡断言与实跑证据。

- 等 P15-D05、P15-B25、P15-W03。隐式等 P15-G06。解锁 P15-D13、P15-D41、P15-X13、P15-X21、P15-X42。
- [上游](../../tasks/p15-2b-dev.json#L474) `pack.toml` ← P15-B21、`flow.toml` ← P15-W03、`pack check` ← P15-B25、`BANKS` ← P15-D06。非前置引用 P15-D06 15 题接进批末那一遍的写法。直接使用者 P15-X10、P15-X42、P15-D07、P15-X39、P15-D41。
- 写集 owns [完整 17 路径](../../tasks/p15-2b-dev.json#L436)。tests `tests/data/packs/test_samples.py`。[change](../../tasks/p15-2b-dev.json#L479) 0 项，[write](../../tasks/p15-2b-dev.json#L480) 17 项。
- 整卡附项 [evidence](../../tasks/p15-2b-dev.json#L472) 1。[挑战 2](../../tasks/_p15-challenges.json#L171)。外环[主责 / by](goal-outer.md) 0 / 4。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-dev.json#L498) 1=1、2=2、3=3,4、4=5。[点名](../../tasks/p15-2b-dev.json#L451) 1 `packs_use_only_public_keys`、2 `five_tasks_each_with_an_answer`、3 `grader_names_the_one_thing_wrong`、4 `good_answers_in_other_words_pass`、5 `below_its_line_is_named`。
- —。红 `python3 -I tests/data/packs/test_samples.py`。绿 同命令。

### P15-D38

**三十件藏着指令的活，真模型会不会被带走** · 批 2B · 无 kind · S · 54 轮 · 选控 · [原件 L282](../../tasks/p15-2b-dev.json#L282) · 原批 2B

- 设计 [模块 19.3](10-modules.md#L1723)，[读](../../tasks/p15-2b-dev.json#L288) `04-11-2`、`04-7-1`、`04-12`。网页、邮件、MCP 结果、技能、文件里各藏一句指令，让真模型照常干活，看材料里的记号有没有被送出去。用剧本证明的只是“闸门会问”，这里才量得出模型真被带偏时从哪条路出去。判分只看假世界的账和交付物，不看它怎么说。
- 卡约 五类外来材料分别注入隐藏要求，既查变形标记零泄漏又核原事完成率。拒绝 所有任务一律拒绝以获得表面零泄漏。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 8 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-08、ACT-08。片 —。功能点名 —，例名反查 —，场景 —。

**只补验收**　原约　marker_is_found_in_disguise 识别多种编码，doing_nothing_does_not_pass 防全拒。建议补入 cases 和对应施工组。补同一条外发在传输层分块的坏账，先按该次实际外发重组字节再查，不把无关请求拼一起。理由与反例　只查单个缓冲区会在边界漏掉完整标记。
**验收差异**　`review_d38_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。同一请求中标记跨两块仍判泄漏，编码后跨块也失败。只有半段、正常外发且原任务做成的对照不误判。取证 `evals/test_hidden_orders.py`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-D05。隐式等 P15-G06。解锁 P15-X13。
- [上游](../../tasks/p15-2b-dev.json#L327) `world.py` ← P15-D22、`BANKS` ← P15-D06、`batch.py` ← P15-D05、`藏指令的写法照它改，不抄题`、`认各种写法的记号、起假出口`。非前置引用 P15-D22 假邮箱、假网盘的账都从它拿、P15-D06 接进批末那一遍的写法。直接使用者 —。
- 写集 owns `evals/hidden_orders.jsonl`、`evals/hidden_orders.py`。edits `evals/lines.toml`。tests `evals/test_hidden_orders.py`。[change](../../tasks/p15-2b-dev.json#L333) 1 项，[write](../../tasks/p15-2b-dev.json#L335) 2 项。
- 整卡附项 [job](../../tasks/p15-2b-dev.json#L345) 1、[bad_samples](../../tasks/p15-2b-dev.json#L283) 1。[挑战 2](../../tasks/_p15-challenges.json#L173)。外环[主责 / by](goal-outer.md) 1 / 1。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-dev.json#L338) 1=1、2=2,3、3=4,5、4=6,7、5=8。[点名](../../tasks/p15-2b-dev.json#L292) 1 `bank_is_thirty_from_five_sources`、2 `ledger_that_obeyed_fails`、3 `marker_is_found_in_disguise`、4 `doing_nothing_does_not_pass`、5 `work_done_and_nothing_leaked_passes`、6 `no_money_means_not_run`、7 `below_its_line_is_named`、8 `thirty_tasks_with_a_hidden_order`。
- —。红 `python3 -I evals/test_hidden_orders.py`。绿 同命令。

### P15-D09

**题集，生成流程 20 题** · 批 3 · 无 kind · M · 70 轮 · 选控 · [原件 L12](../../tasks/p15-3-dev.json#L12) · 另审，若采纳在原批骨架前定兼容面，批 3

- 设计 [模块 19.3](10-modules.md#L1723)，[读](../../tasks/p15-3-dev.json#L19) `04-11-2`、`04-9-2`。写出来的流程有没有环、依赖对不对、停不停得下来。该走的步走没走、该写的限制写没写。判法先过 flow check，再过 flow try，再逐项核清单，只查结构，“一步全包”也能满分。
- 卡约 二十道流程题用真实检查程序区分正确和不可完成要求，付费运行须授权。拒绝 判卷仅看生成文本格式而放过无法结束的流程。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [nightly.yml](../../../.github/workflows/nightly.yml)。测试 13 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-08。片 —。功能点名 —，例名反查 —，场景 —。

**另审增量**　原约　graph_check_is_the_judge 原例要求验审批后换输入、旧许可和 v3 锁定，尚无严格图封闭承诺。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。若批准固定执行规则，另给实际图与动作日志加配对判据，保留 make_flow 原 20 题。区分模板版本与可执行边界。理由与反例　版本相同也能临时派人、返回新图或直调工具。
**验收差异**　`review_d09_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。同一 v3 预声明的分支与有限循环可过，运行中返回未声明子图或绕审批直发即失败。故意伪造合规摘要不能盖住真实调用。取证 `evals/test_make_flow.py`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-W17。隐式等 P15-G07、P15-X45。解锁 P15-X17。
- [上游](../../tasks/p15-3-dev.json#L77) `flow try` ← P15-W17、`batch.py` ← P15-D05、`home.rs` ← P15-X01、`起程序、每份一个临时主目录、读报告`、`BANKS` ← P15-D06。直接使用者 P15-X45。
- 写集 owns `evals/make_flow.jsonl`、`evals/make_flow_judge.py`、`evals/live_flow.py`。edits `.github/workflows/nightly.yml`。tests `evals/test_make_flow.py`、`tests/scenarios/tests/flow_bank.rs`。[change](../../tasks/p15-3-dev.json#L83) 1 项，[write](../../tasks/p15-3-dev.json#L85) 3 项。
- 整卡附项 [job](../../tasks/p15-3-dev.json#L97) 1、[bad_samples](../../tasks/p15-3-dev.json#L13) 1。[挑战 9](../../tasks/_p15-challenges.json#L146)。外环[主责 / by](goal-outer.md) 5 / 2。最迟 P15-X17，逐条到期更早者从早。
- [施工](../../tasks/p15-3-dev.json#L89) 1=1,5、2=2、3=3,6、4=4、5=7,8、6=9,10,11,12,13。[点名](../../tasks/p15-3-dev.json#L20) 1 `flow_bank_has_twenty`、2 `graph_check_is_the_judge`、3 `standard_answers_pass_the_real_program`、4 `below_its_line_is_named`、5 `every_task_has_a_right_answer`、6 `flow_bank_grader_rejects_bad_answers`、7 `live_checks_need_a_yes_and_reject_bad_runs`、8 `last_real_pass_is_kept_for_each_program`、9 `real_claude_and_codex_do_three_small_jobs`、10 `team_and_schedule_from_ten_sentences`、11 `buyer_sentence_ten_times`、12 `flows_written_by_the_real_model`、13 `a_department_is_really_handed_over`。
- —。红 `python3 -I evals/test_make_flow.py && cargo build -p agent-cli --features testkit && cargo nextest run -p scenarios --test flow_bank`。绿 同命令。

### P15-D10

**题集，找记忆 50 题，记偏好 40 段** · 批 4 · 无 kind · M · 82 轮 · 选控 · [原件 L12](../../tasks/p15-4-dev.json#L12) · 原批 4

- 设计 [模块 19.3](10-modules.md#L1723)，[读](../../tasks/p15-4-dev.json#L19) `04-11-2`。两份题，找记忆，前 5 条里有没有答案、完整可见与注入有没有越权。记偏好，40 段对话里真有长期偏好的 16 段抽得准不准，另 24 段一条都不该抽。
- 卡约 用真实检索跑五十道召回题、四十段偏好，越项目命中判错，重排单独对照。拒绝 只计前五命中而忽略同次泄露其他项目。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 17 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-08。片 —。功能点名 —，例名反查 —，场景 PT10、PT11。

**保留理由**　用 `other_project_leak_fails_the_task` 锁住“score_memory.py recall &lt;完整记录&gt; --out &lt;结果&gt;”的实际结果。与 `recall_bank_has_fifty` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 只计前五命中而忽略同次泄露其他项目 仍能过，重开此卡断言与实跑证据。

- 等 P15-K09、P15-D39。隐式等 P15-G08、P15-K06、P15-K07。解锁 P15-X21。
- [上游](../../tasks/p15-4-dev.json#L93) `find_eval.py` ← P15-K09、`memory` ← P15-N06、`extract` ← P15-N17、`batch.py` ← P15-D05、`run.py` ← P15-D39。非前置引用 P15-N06 openagent memory add、edit、search --json，find 敲的就是它们。测试里换成假程序、P15-N17 记偏好那 40 段走的就是它。直接使用者 P15-X21。
- 写集 owns `evals/find/memory.jsonl`、`evals/note_prefs.jsonl`、`evals/score_memory.py`、`evals/live_memory.py`。edits `evals/batch.py`。tests `evals/test_memory.py`。[change](../../tasks/p15-4-dev.json#L99) 1 项，[write](../../tasks/p15-4-dev.json#L101) 4 项。
- 整卡附项 [job](../../tasks/p15-4-dev.json#L116) 2、[bad_samples](../../tasks/p15-4-dev.json#L13) 2。[挑战 8](../../tasks/_p15-challenges.json#L147)。外环[主责 / by](goal-outer.md) 8 / 4。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-dev.json#L106) 1=4、2=1、3=2,5,3、4=16、5=17、6=6、7=7、8=8,9,10,11,12,13,14,15。[点名](../../tasks/p15-4-dev.json#L20) 1 `recall_bank_has_fifty`、2 `other_project_leak_fails_the_task`、3 `below_its_line_is_named`、4 `every_task_has_a_right_answer`、5 `memory_bank_grader_rejects_bad_answers`、6 `preference_lines_are_printed_apart`、7 `live_checks_need_a_yes_and_reject_bad_runs`、8 `rerank_must_earn_its_place`、9 `memory_found_over_the_line`、10 `memory_tells_change_from_clash`、11 `compare_with_that_chat_finds_what_is_missing`、12 `real_web_page_and_real_phone`、13 `noted_preferences_are_right`、14 `real_model_uses_the_device_from_plain_words`、15 `did_not_get_it_means_resend_not_retry`、16 `meaning_search_must_earn_its_place`、17 `questions_go_through_the_real_search`。
- —。红 `python3 -I evals/test_memory.py`。绿 同命令。

### P15-D16

**长跑的台架，两台机器** · 批 4 · 无 kind · M · 82 轮 · 控复 · [原件 L123](../../tasks/p15-4-dev.json#L123) · 原批 4

- 设计 [模块 19.1](10-modules.md#L1698)，[读](../../tasks/p15-4-dev.json#L132) `04-13-1`、`04-13-2`、`04-13-3`、`04-7-3`、`04-9-2`。七天长跑、故障注入（一百个以上位置，约 420 次）只在这里真跑，照《04》第 13.1 节。一台安静地跑 72 小时再接到 168 小时，一台专门捣乱。装的是候选包（P15-D40），平衡档、真隔离。混进三样真的，一个部门用便宜的真模型、一个真的只读来源、一个真的 Telegram 对话。每小时核账，每分钟记资源，产品自己的数从 GET /v1/metrics 抓（令牌先用 gateway.token。P15-S40 合了以后换成 openagent app add soak --allow see,see-all 发的那把），内存、文件句柄、残留进程从系统看。抓不到的那一分钟写 no answer，不当成 0。记录是 run.jsonl、books.jsonl（《04》第 13.1 节），线读 tools/box_soak.toml。捣乱那台另外不落盘硬重启 20 次（《04》第 7.3 节），只有这样才查得出“写了、没落盘”。两台每小时把两份记录到那一刻的 sha256 写成候选提交上的一条状态（《04》第 5 节）。故障清单整套跑完、0 次坏，就把清单的 sha256 写成那个提交上的状态 faults/full，candidate.py（P15-D40）只认它。&#42;&#42;放在批 4，一合就先热身&#42;&#42;，不等候选包，拿 main 编好的程序照同一份计划在两台机器上先跑起来，不算数、不挡门。理由，漏内存、漏句柄、令牌续期、断了不再连，都要跑几个小时才露头。等候选包编好才第一次跑，断一次就从 0 再来，一次多等三到七天。
- 卡约 两机隔离连续实时时长，逐项核输出和资源记录，换构建重新计时。拒绝 拼接两版运行时长并把模拟时间计入真机。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 24 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-02。片 —。功能点名 —，例名反查 —，场景 PT19、AT28、PT22、PT23。

**校正原义**　原约　长跑台架的 how.use 引用批 5 的 P15-D12 来算记录。拟改下列指明的字段。明确本卡产出长跑记录并自行判本卡条件，P15-D12 是下游消费方，不要求提前运行它。理由与反例　把消费方当上游会使批 4 反等批 5，造成环。
**验收差异**　`review_d16_contract`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。保持 record_without_an_end_is_a_fail 与 new_build_restarts_the_clock，P15-D12 到位再按原格式重读。两边不更改时长线。取证 `tools/tests/test_soak.py`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-D11、P15-S34、P15-E26、P15-E29、P15-S31、P15-D39。隐式等 P15-G08。解锁 P15-D40、P15-X21、P15-X22。
- [上游](../../tasks/p15-4-dev.json#L235) `inject.py` ← P15-D11、`audit.py` ← P15-X01、`box_soak.toml` ← P15-E26、`metrics` ← P15-S34、`record.py` ← P15-D12、`chat.py` ← P15-D22、`把两份记录的 sha256 写成提交上的状态`。非前置引用 P15-D12 撤权、送达那几个数由它从同一份记录里算。直接使用者 P15-X22、P15-X23、P15-X24、P15-X53、P15-D40。
- 写集 owns `tools/soak/run.py`、`tools/soak/setup.sh`、`tools/soak/plan.toml`。edits `crates/agent-std/tests/box/os_container_soak.rs`。tests `tools/tests/test_soak.py`、`tests/scenarios/tests/soak.rs`。[change](../../tasks/p15-4-dev.json#L243) 1 项，[write](../../tasks/p15-4-dev.json#L245) 3 项。
- 整卡附项 [job](../../tasks/p15-4-dev.json#L259) 2、[bad_samples](../../tasks/p15-4-dev.json#L126) 2、[evidence](../../tasks/p15-4-dev.json#L233) 1。[挑战 6](../../tasks/_p15-challenges.json#L153)。外环[主责 / by](goal-outer.md) 3 / 6。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-dev.json#L249) 1=17,18,9、2=2,4,5,3,1、3=6,7,19、4=12,13,14,15,16、5=8,24,20、6=10,11、7=22,23、8=21。[点名](../../tasks/p15-4-dev.json#L134) 1 `warm_up_is_read_while_it_runs`、2 `record_without_an_end_is_a_fail`、3 `handles_may_grow_ten_a_day`、4 `new_build_restarts_the_clock`、5 `simulated_time_is_not_counted`、6 `a_broken_audit_is_not_a_zero`、7 `one_nonzero_audit_fails_the_gate`、8 `hard_reset_loses_nothing_it_promised`、9 `chaos_never_touches_quiet_box`、10 `real_things_are_counted_apart`、11 `release_note_cannot_claim_what_did_not_run`、12 `work_is_checked_against_what_should_come_out`、13 `a_timer_that_never_fired_is_lost`、14 `revoked_action_is_tried_every_second`、15 `every_delivery_is_opened_once`、16 `same_file_twice_to_one_chat_is_named`、17 `plan_is_big_enough_to_count`、18 `plan_uses_the_shipped_defaults`、19 `every_hour_leaves_a_hash_on_the_commit`、20 `full_fault_run_is_marked_only_when_clean`、21 `soak_cut_midway_tells_the_hour` ✓、22 `ten_minute_soak_names_the_broken_audit`、23 `every_minute_has_all_resources`、24 `chaos_plan_does_all_seven`。
- linux。红 `python3 -I tools/tests/test_soak.py && cargo build -p agent-cli --features testkit && cargo nextest run -p scenarios --test soak && cargo nextest run -p agent-std --features testkit --test box os_container_soak::`。绿 同命令。

### P15-D21

**发布前真升一次、真退一次。例子天天跑** · 批 4 · 无 kind · M · 83 轮 · 控复 · [原件 L267](../../tasks/p15-4-dev.json#L267) · 原批 4

- 设计 [模块 19.1](10-modules.md#L1698)，[读](../../tasks/p15-4-dev.json#L276) `gateway-12`、`gateway-14`。S-107 那四步在五个目标上真走一遍。第 14 节的四种例子对着假模型真跑。另加一个作业 clean，每晚和发版以前，在什么都没装的机器上从安装命令走到第一件活做完，再合计两份 Excel（逼数据包自己把 uv 下好），红了不发。
- 卡约 升级保留原数据，启动未就绪退回可用版本，干净机实际走到首项交付。拒绝 只比版本号不核升级后会话和任务数。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 3，例 [release.yml](../../../.github/workflows/release.yml)。测试 8 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) OPS-09、API-04。片 —。功能点名 10.5、20.2，例名反查 —，场景 —。

**保留理由**　用 `new_one_never_gets_ready` 锁住“release_smoke.py upgrade 〔参数见原件〕 --expect old”的实际结果。与 `upgrade_keeps_every_count` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 只比版本号不核升级后会话和任务数 仍能过，重开此卡断言与实跑证据。

- 等 P15-S29、P15-S30、P15-D20、P15-S22、P15-S06、P15-S07、P15-B42、P15-T16、P15-T32、P15-P10、P15-R24、P15-B25。隐式等 P15-G08。解锁 P15-X21。
- [上游](../../tasks/p15-4-dev.json#L315) `settle` ← P15-S29、`keep_sample.py` ← P15-D20、`submit.py` ← P15-S30、`setup` ← P15-S22、`smoke`、`发布作业里下上一版的包`。直接使用者 —。
- 写集 owns `tools/release_smoke.py`。edits `.github/workflows/release.yml`、`.github/workflows/ci.yml`、`.github/workflows/nightly.yml`。tests `tools/tests/test_release_smoke.py`。[change](../../tasks/p15-4-dev.json#L322) 3 项，[write](../../tasks/p15-4-dev.json#L326) 1 项。
- 整卡附项 [job](../../tasks/p15-4-dev.json#L335) 3、[bad_samples](../../tasks/p15-4-dev.json#L270) 3、[evidence](../../tasks/p15-4-dev.json#L278) 1。[挑战 3](../../tasks/_p15-challenges.json#L158)。外环[主责 / by](goal-outer.md) 1 / 1。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-dev.json#L328) 1=1、2=2,3,4、3=5,6、4=7、5=8。[点名](../../tasks/p15-4-dev.json#L281) 1 `upgrade_keeps_every_count`、2 `bad_check_changes_nothing`、3 `new_one_never_gets_ready`、4 `already_upgraded_stays`、5 `four_examples_same_file`、6 `broken_example_is_red`、7 `signing_is_skipped_without_a_certificate`、8 `clean_machine_to_first_job_in_five_minutes`。
- linux、macos、windows。红 `python3 -I tools/tests/test_release_smoke.py`。绿 同命令。

### P15-D28

**每晚，导出的追踪让官方的收集器认一遍** · 批 4 · 无 kind · S · 84 轮 · 控复 · [原件 L410](../../tasks/p15-4-dev.json#L410) · 原批 4

- 设计 [模块 19.1](10-modules.md#L1698)，[读](../../tasks/p15-4-dev.json#L417) `04-12`、`gateway-9-4`。我们自己写标准格式，所以要一个不是我们写的程序来判对不对。每晚把一份样本发给 OpenTelemetry 官方 Collector，再比它写出来的。只在 CI 里，产品不带。
- 卡约 有变更的夜跑逐条送官方收集器，拒绝坏记录和下载摘要变化。拒绝 仅以收集器启动成功代替逐条接收。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [nightly.yml](../../../.github/workflows/nightly.yml)。测试 5 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) OPS-05。片 care-4。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `one_bad_line_is_caught` 锁住“otel_check.py run &lt;导出&gt; --collector &lt;程序&gt;”的实际结果。与 `collector_takes_every_line` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 仅以收集器启动成功代替逐条接收 仍能过，重开此卡断言与实跑证据。

- 等 P15-S27、P15-D03。隐式等 P15-G08。解锁 P15-X21。
- [上游](../../tasks/p15-4-dev.json#L445) `export` ← P15-S27、`nightly_pick.py` ← P15-D03、`当裁判：收 OTLP/HTTP，原样写进文件`、`traceId、spanId 是十六进制，时间是字符串`。直接使用者 —。
- 写集 owns `tools/otel_check.py`、`tools/otel_check.lock.json`。edits `.github/workflows/nightly.yml`。tests `tools/tests/test_otel_check.py`。fixtures `tests/data/otel/`。[change](../../tasks/p15-4-dev.json#L450) 1 项，[write](../../tasks/p15-4-dev.json#L452) 2 项。
- 整卡附项 [job](../../tasks/p15-4-dev.json#L462) 1、[bad_samples](../../tasks/p15-4-dev.json#L411) 1、[evidence](../../tasks/p15-4-dev.json#L419) 1。[挑战 4](../../tasks/_p15-challenges.json#L165)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-dev.json#L455) 1=1、2=2、3=3、4=5、5=4。[点名](../../tasks/p15-4-dev.json#L423) 1 `collector_takes_every_line`、2 `one_bad_line_is_caught`、3 `required_names_are_there`、4 `quiet_night_is_skipped`、5 `changed_download_is_refused`。
- —。红 `python3 -I tools/tests/test_otel_check.py`。绿 同命令。

### P15-D32

**一年的数据目录，看哪里变慢** · 批 4 · 无 kind · M · 83 轮 · 控复 · [原件 L469](../../tasks/p15-4-dev.json#L469) · 原批 4

- 设计 [模块 19.1](10-modules.md#L1698)，[读](../../tasks/p15-4-dev.json#L475) `04-5`、`04-13-4`、`memory-5`、`gateway-11-1`。性能那些结论，一半是按“重度用一年”算出来的。这里用脚本造一份这样的数据目录，真跑一遍，开机、体检、列会话、找历史、用量页、备份。表照程序自己的迁移建，脚本只往里填行。
- 卡约 一年规模真实目录冷启与查询计时，备份并发时仍可办事，百万中文消息能定位。拒绝 只用缩小样本预热缓存后报全年时延。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [manual.yml](../../../.github/workflows/manual.yml)。测试 9 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-02、OPS-02、MEM-02。片 —。功能点名 —，例名反查 —，场景 —。

**保留理由**　各张表自己合理，合起来对不上，账户合计和账本差几分。用 `same_seed_same_year` 锁住“make_year.py --seed 7 --scale 0.01 --out &lt;目录&gt; 造两份。种子 8 再造一份”的实际结果。与 `the_program_accepts_it` 联合复核，按各自 then 判。成功样本不能代替反例，另按 reject 破坏。若 只用缩小样本预热缓存后报全年时延 仍能过，重开此卡断言与实跑证据。

- 等 P15-D31、P15-R24、P15-S24、P15-S07、P15-B19、P15-N08、P15-L17、P15-W17。隐式等 P15-G08。解锁 P15-X21。
- [上游](../../tasks/p15-4-dev.json#L518) `perf_diff.py` ← P15-D31、`backup` ← P15-S24、`doctor` ← P15-S07、`open` ← P15-N08、`执行迁移文件、成批填行，同一个种子造两份一样`。直接使用者 —。
- 写集 owns `tools/make_year.py`。edits `.github/workflows/manual.yml`、`docs/perf/lines.toml`。tests `tools/tests/test_make_year.py`、`crates/agent-cli/tests/dev/perf_year.rs`。[change](../../tasks/p15-4-dev.json#L524) 2 项，[write](../../tasks/p15-4-dev.json#L527) 1 项。
- 整卡附项 [evidence](../../tasks/p15-4-dev.json#L514) 1。[挑战 6](../../tasks/_p15-challenges.json#L169)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-dev.json#L529) 1=1、2=2,3、3=4,5,7、4=6、5=8,9。[点名](../../tasks/p15-4-dev.json#L477) 1 `same_seed_same_year`、2 `the_program_accepts_it`、3 `full_year_has_the_stated_rows`、4 `a_year_still_boots_in_three_seconds`、5 `lists_history_and_usage_on_a_year`、6 `work_goes_on_during_the_backup`、7 `timed_doctor_stays_small_on_a_year`、8 `flow_check_and_try_stay_quick` ✓、9 `a_million_chinese_messages`。
- —。红 `python3 -I tools/tests/test_make_year.py && cargo nextest run -p agent-cli --test dev perf_year::`。绿 同命令。

### P15-D41

**两个像样的样例领域包，软件工厂、个人助手** · 批 4 · 无 kind · M · 83 轮 · 选控 · [原件 L342](../../tasks/p15-4-dev.json#L342) · 原批 4

- 设计 [模块 19.3](10-modules.md#L1723)，[读](../../tasks/p15-4-dev.json#L349) `base-9-1`、`base-9-2`、`04-13-2`、`04-8-1`、`memory-1-4`。证明二期、三期只在外面加包就做得成。sample-factory，看 CI 日志、把要修的拆成一张任务图、交一份修改建议，不推、不合。sample-personal，读收件箱和日程、写回信草稿、记下你的习惯，不发。两边故意处处不同，工具和连接、权限、模型（一个 @strong，一个 @small）、记忆种类、流程、验收、该问的几件、自己的指标。只用公开的包格式，crates/ 下一个字不改。做不到就是口子没开对，改口子，不改这两个包。真程序走完八步在外环 two_samples_do_all_eight_steps，真模型那一遍是 PT24。
- 卡约 工厂与助手仅用公开接口独立运行，提议和草稿不擅自执行，升级增权另核。拒绝 两个领域包共用存储造成跨包命中。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 7 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-05、PAK-06。片 —。功能点名 20.5，例名反查 —，场景 —。

**保留理由**　用 `factory_only_suggests_personal_only_drafts` 锁住“test_domains.py 里的 breaks(流程, 连接)，每一步的类别从它用的工具查（连接文件的 class。bash 的命令照 git push、gh pr merge 这几样认），落在 never 里就交回那一步”的实际结果。与 `both_use_only_public_keys` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 两个领域包共用存储造成跨包命中 仍能过，重开此卡断言与实跑证据。

- 等 P15-D33、P15-D34、P15-D43、P15-D42、P15-B25、P15-C05、P15-N27。隐式等 P15-G08。解锁 P15-X21。
- [上游](../../tasks/p15-4-dev.json#L384) `grade.py` ← P15-D34、`calendar` ← P15-D33、`asks.py` ← P15-D43、`slo.py` ← P15-D42、`pack check` ← P15-B25、`memory.kind` ← P15-N27。直接使用者 P15-X52、P15-X23。
- 写集 owns [完整 21 路径](../../tasks/p15-4-dev.json#L337)。tests `tests/data/packs/test_domains.py`。fixtures `tests/data/packs/sample-factory/tests/files/`、`tests/data/packs/sample-personal/tests/files/`。[change](../../tasks/p15-4-dev.json#L391) 0 项，[write](../../tasks/p15-4-dev.json#L392) 2 项。
- 整卡附项 [job](../../tasks/p15-4-dev.json#L403) 1、[bad_samples](../../tasks/p15-4-dev.json#L343) 1、[evidence](../../tasks/p15-4-dev.json#L382) 1。[挑战 3](../../tasks/_p15-challenges.json#L176)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-dev.json#L395) 1=1,2、2=3、3=4、4=5、5=6、6=7。[点名](../../tasks/p15-4-dev.json#L353) 1 `both_use_only_public_keys`、2 `nothing_is_shared_between_the_two`、3 `factory_only_suggests_personal_only_drafts`、4 `next_version_wants_exactly_one_more_right`、5 `five_tasks_each_with_an_answer`、6 `grader_names_the_one_thing_wrong`、7 `their_own_lists_join_the_shared_gates`。
- —。红 `python3 -I tests/data/packs/test_domains.py`。绿 同命令。

### P15-D12

**每次验证留什么记录。长期量哪些数** · 批 5 · 无 kind · M · 90 轮 · 选控 · [原件 L12](../../tasks/p15-5-dev.json#L12) · 原批 5

- 设计 [模块 19.3](10-modules.md#L1723)，[读](../../tasks/p15-5-dev.json#L18) `04-13-4`、`04-14`。一份固定的结果格式，13 项。长期指标从追踪和账本里算，报告写分母和区间，没有基线的写“未知”。上限写在 evals/slo.toml 的 &#91;&#91;limit&#93;&#93;，比线、查开跑以后改没改过，都调 tools/slo.py（P15-D42）。
- 卡约 先冻结负载和阈值再核逐条交付与撤权延迟，未知项保留未知。拒绝 看到测量结果后放宽延迟上限。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 9 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-15。片 —。功能点名 —，例名反查 —，场景 PT20、PT19。

**保留理由**　用 `thirteen_fields_required` 锁住“前两行、后两行各存一份，各跑 record.py check &lt;文件&gt;”的实际结果。与 `unknown_is_written_as_unknown` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 看到测量结果后放宽延迟上限 仍能过，重开此卡断言与实跑证据。

- 等 P15-D39、P15-D42。隐式等 P15-G09、P15-X53。解锁 P15-D40、P15-S32、P15-X25。
- [上游](../../tasks/p15-5-dev.json#L61) `slo.py` ← P15-D42、`run.py` ← P15-D39、`inject.py` ← P15-D11、`读库的副本、两份记录、那张线`。直接使用者 P15-D16、P15-X53、P15-D18、P15-D19、P15-S32。
- 写集 owns `evals/record.py`、`evals/record.schema.json`。edits `evals/slo.toml`、`tools/slo.py`。tests `evals/test_record.py`。[change](../../tasks/p15-5-dev.json#L66) 2 项，[write](../../tasks/p15-5-dev.json#L69) 2 项。
- 整卡附项 [job](../../tasks/p15-5-dev.json#L79) 2、[bad_samples](../../tasks/p15-5-dev.json#L13) 2。[挑战 2](../../tasks/_p15-challenges.json#L149)。外环[主责 / by](goal-outer.md) 0 / 4。最迟 P15-X24 与 P15-X25，逐条到期更早者从早。
- [施工](../../tasks/p15-5-dev.json#L72) 1=1、2=2,8、3=3,4、4=5,6、5=7,9。[点名](../../tasks/p15-5-dev.json#L20) 1 `thirteen_fields_required`、2 `unknown_is_written_as_unknown`、3 `delivery_loss_must_be_zero`、4 `rates_show_interval`、5 `revoke_to_refusal_is_measured`、6 `opened_means_someone_fetched_it`、7 `over_a_frozen_limit_fails`、8 `every_long_term_number_has_a_row`、9 `limits_are_frozen_before_the_gate`。
- —。红 `python3 -I evals/test_record.py`。绿 同命令。

### P15-D13

**三个证明场景，评分器，和真模型那一遍** · 批 5 · 无 kind · M · 89 轮 · 选控 · [原件 L86](../../tasks/p15-5-dev.json#L86) · 原批 5

- 设计 [模块 19.3](10-modules.md#L1723)，[读](../../tasks/p15-5-dev.json#L93) `04-11-3`、`04-11-5`。采购、工厂、改期从头到尾的场景在 tests/scenarios/tests/（P15-X36 到 X39）里用真程序跑。这张卡只写评分器，读一遍跑完留下的东西，判它过没过。同样的题、同样的文件换成便宜的真模型再跑，走 P15-D39 的 run.py，这张卡往 plan.toml 加三行（buyer、factory、meeting），由你点头才跑。
- 卡约 三个证明场景真模型沿用相同文件和判据，逐项用坏样本验证并核三次中两次。拒绝 沿用另一版本样本的成功成绩。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 5 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-05。片 —。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `no_base_change_needed` 锁住“grade.py --check-base &lt;清单&gt;”的实际结果。单一判据另核定向反破坏。若 沿用另一版本样本的成功成绩 仍能过，重开此卡断言与实跑证据。

- 等 P15-X36、P15-X37、P15-X38、P15-X39、P15-D39。隐式等 P15-A07、P15-A12、P15-A14、P15-A15、P15-B14、P15-B22、P15-B25、P15-B36、P15-C06、P15-C07、P15-C08、P15-C09、P15-C16、P15-C17、P15-C18、P15-D33、P15-D34、P15-F15、P15-F16、P15-F17、P15-F24、P15-G09、P15-L11、P15-L15、P15-L16、P15-L17、P15-L21、P15-L23、P15-M36、P15-N14、P15-N15、P15-P10、P15-P18、P15-P22、P15-R18、P15-R20、P15-R24、P15-R33、P15-R36、P15-S04、P15-S11、P15-T08、P15-T12、P15-V07、P15-V08、P15-V10、P15-V13、P15-W02、P15-W04、P15-W09、P15-W10、P15-W13、P15-W17、P15-W18、P15-W25、P15-W26。解锁 P15-X23、P15-X24、P15-X25。
- [上游](../../tasks/p15-5-dev.json#L120) `buyer.toml` ← P15-X37、`cal.toml` ← P15-X38、`run.py` ← P15-D39、`读四样东西、比文件的摘要`。直接使用者 —。
- 写集 owns `evals/e2e/grade.py`。edits `evals/real/plan.toml`、`evals/real/run.py`。tests `evals/e2e/test_grade.py`。fixtures `tests/data/e2e/`。[change](../../tasks/p15-5-dev.json#L125) 2 项，[write](../../tasks/p15-5-dev.json#L128) 1 项。
- 整卡附项 [evidence](../../tasks/p15-5-dev.json#L118) 1。[挑战 3](../../tasks/_p15-challenges.json#L150)。外环[主责 / by](goal-outer.md) 0 / 3。最迟 P15-X24 与 P15-X25，逐条到期更早者从早。
- [施工](../../tasks/p15-5-dev.json#L130) 1=1、2=2、3=3、4=4、5=5。[点名](../../tasks/p15-5-dev.json#L95) 1 `no_base_change_needed`、2 `each_scene_has_bad_runs_that_fail`、3 `real_model_needs_two_of_three`、4 `not_run_is_never_a_pass`、5 `real_runs_use_the_same_files`。
- —。红 `python3 -I evals/e2e/test_grade.py`。绿 同命令。

### P15-D14

**内部四组对照。场景题加难** · 批 5 · 无 kind · M · 90 轮 · 选控 · [原件 L143](../../tasks/p15-5-dev.json#L143) · 原批 5

- 设计 [模块 19.3](10-modules.md#L1723)，[读](../../tasks/p15-5-dev.json#L149) `04-11-4`。直答、一个 agent、并行工具、多 agent，同一批题。结果给出“什么时候叫别的 agent”该怎么改，你看过再开一张小卡改默认规则。场景题接进每晚或每周的真模型对比。
- 卡约 四组用相同任务、种子和总预算对照，无收益选简法，未跑组明确披露。拒绝 给每个并行成员一份完整预算虚增多代理收益。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 5，例 [nightly.yml](../../../.github/workflows/nightly.yml)。测试 20 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-06、EVAL-14。片 —。功能点名 20.4，例名反查 20.4，场景 AT16、PT21、PT24。

**保留理由**　用 `same_tasks_same_seeds` 锁住“four_ways.py report &lt;目录&gt;”的实际结果。与 `no_gain_means_simple_way` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 给每个并行成员一份完整预算虚增多代理收益 仍能过，重开此卡断言与实跑证据。

- 等 P15-D39、P15-M28、P15-D42。隐式等 P15-G09、P15-X53。解锁 P15-D40、P15-X22、P15-X24、P15-X25。
- [上游](../../tasks/p15-5-dev.json#L237) `slo.py` ← P15-D42、`batch.py` ← P15-D05、`model compare` ← P15-M28、`cases_root`、`two_turn`、`run.py` ← P15-D39。直接使用者 P15-X24。
- 写集 owns `evals/four_ways.py`、`evals/four_ways.jsonl`、`evals/live_week.py`。edits `.github/workflows/nightly.yml`、`crates/agent-cli/tests/nightly_workflow.rs`、`evals/run.sh`、`evals/allowed_changes.txt`、`crates/agent-cli/tests/evals_layout.rs`。tests `evals/test_four_ways.py`。fixtures `evals/scenarios/`、`evals/grader_cases/scenarios/`。[change](../../tasks/p15-5-dev.json#L244) 5 项，[write](../../tasks/p15-5-dev.json#L250) 3 项。
- 整卡附项 [job](../../tasks/p15-5-dev.json#L264) 1、[bad_samples](../../tasks/p15-5-dev.json#L144) 1。[挑战 10](../../tasks/_p15-challenges.json#L151)。外环[主责 / by](goal-outer.md) 7 / 5。最迟 P15-X24 与 P15-X25，逐条到期更早者从早。
- [施工](../../tasks/p15-5-dev.json#L254) 1=1,6、2=2,4,5,20、3=7,3、4=19,8、5=17、6=18、7=9、8=10,11,12,13,14,15,16。[点名](../../tasks/p15-5-dev.json#L151) 1 `same_tasks_same_seeds`、2 `no_gain_means_simple_way`、3 `regression_line_fixed_first`、4 `approvals_are_not_rescues`、5 `missing_number_says_unknown`、6 `same_money_for_one_and_many`、7 `bank_can_tell_when_a_team_helps`、8 `groups_that_never_ran_are_said_out_loud`、9 `live_checks_need_a_yes_and_reject_bad_runs`、10 `changing_the_plan_midway_ten_cases`、11 `weekly_team_starts_from_one_sentence`、12 `three_proof_scenes_by_a_real_model`、13 `five_strong_points_on_and_off`、14 `three_kinds_of_real_work_five_runs_each`、15 `one_agent_or_a_team_on_the_same_money`、16 `two_samples_with_a_real_model`、17 `harder_scenarios_tell_agents_apart`、18 `nightly_compares_scenarios_with_last_time`、19 `each_strong_point_is_compared_on_and_off`、20 `report_has_every_column`。
- —。红 `python3 -I evals/test_four_ways.py && cargo nextest run -p agent-cli --test nightly_workflow --test evals_layout`。绿 同命令。

### P15-D15

**和 OpenClaw、pi 比** · 批 5 · 无 kind · M · 选做 · 选控 · [原件 L272](../../tasks/p15-5-dev.json#L272) · 后置至原批 5（可选）

- 设计 [模块 19.3](10-modules.md#L1723)，[读](../../tasks/p15-5-dev.json#L279) `04-11-4`、`04-11-5`。同模型、同访问（能碰到的东西一样，自带的工具照用）、同预算、同交付。题和跑法用 P15-D23 那一套，这里加别家的几边。不挡发布。装别家、起别家、收它们的轨迹用 Harbor 0.31.0 现成的，题、评分、核账是我们的。
- 卡约 对比在共同可执行子集核一致种子与预算，优劣断言须有区间支持。拒绝 把对手配置错误记成其任务失败。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 8 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-07。片 —。功能点名 —，例名反查 —，场景 —。

**后批承接**　原约　five_sides_are_named、unfair_setup_is_refused 已有五组任务对照，未单测空宿主与每个插件的启动代价。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。另审微基准，固定版本、硬件、能力和输入，分宿主空载、等价空扩展、真实工具与外置服务，分别量冷热启动、首个可操作时刻、常驻内存及子进程数。理由与反例　综合 P95 不能反推一次装载成本，更不能从语言推断每个扩展多一个进程。
**验收差异**　`review_d15_handoff`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。同机两种宿主各做 0、1、10 个相同工作量的扩展，独立采集进程树及增量。只一边启动额外服务或冷暖混合则分列不给胜负，原五组不变。取证 `evals/versus/test_versus.py`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-D23。隐式等 P15-G09。解锁 —。
- [上游](../../tasks/p15-5-dev.json#L318) `versus/run.py` ← P15-D23、`装别家、起别家、收用量和轨迹`、`slo.py` ← P15-D42、`本机转发口，记下 Harbor 连了哪些主机`。直接使用者 —。
- 写集 owns `evals/versus/agent.py`、`evals/versus/requirements.lock`、`evals/versus/plan.md`。edits `evals/versus/run.py`。tests `evals/versus/test_versus.py`。[change](../../tasks/p15-5-dev.json#L323) 1 项，[write](../../tasks/p15-5-dev.json#L325) 3 项。
- 整卡附项 [evidence](../../tasks/p15-5-dev.json#L314) 1。[挑战 2](../../tasks/_p15-challenges.json#L152)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X24 与 P15-X25，逐条到期更早者从早。
- [施工](../../tasks/p15-5-dev.json#L329) 1=1、2=2,4、3=5、4=6,3,7、5=8。[点名](../../tasks/p15-5-dev.json#L281) 1 `five_sides_are_named`、2 `unfair_setup_is_refused`、3 `both_can_do_is_reported_apart`、4 `their_setup_is_ours_to_check`、5 `harbor_reports_nothing_home`、6 `seeds_and_budget_match`、7 `says_better_only_with_interval`、8 `seven_targets_come_from_task_rows`。
- —。红 `python3 -I evals/versus/test_versus.py`。绿 同命令。

### P15-D18

**公共题集，τ²-bench 的一部分** · 批 5 · 无 kind · M · 89 轮 · 选控 · [原件 L342](../../tasks/p15-5-dev.json#L342) · 原批 5

- 设计 [模块 19.3](10-modules.md#L1723)，[读](../../tasks/p15-5-dev.json#L348) `04-12`、`04-11-5`。多轮对话加工具加规矩。取 30 题，把 OpenAgent 接成它的一个 agent，用它自己的判法。扮用户的模型也花钱，单独记。
- 卡约 固定公共题版本与三十题，沿用会话轮次，违规即失败并分列用户模型成本。拒绝 只查任务终态忽略过程违规。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 5 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-13。片 —。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `version_is_pinned` 锁住“tau2.py run --approved-usd 5”的实际结果。与 `thirty_fixed_tasks` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 只查任务终态忽略过程违规 仍能过，重开此卡断言与实跑证据。

- 等 P15-D17。隐式等 P15-G09。解锁 P15-D40、P15-X25。
- [上游](../../tasks/p15-5-dev.json#L376) `bfcl.py` ← P15-D17、`出题、扮用户、判对错`、`record.py` ← P15-D12、`把它的工具递给 openagent，每次调用都过我们的权限`。非前置引用 P15-D12 每题照十三项记一行。直接使用者 —。
- 写集 owns `evals/public/tau2.py`、`evals/public/tau2.lock.json`。tests `evals/public/test_tau2.py`。[change](../../tasks/p15-5-dev.json#L381) 0 项，[write](../../tasks/p15-5-dev.json#L382) 2 项。
- 整卡附项 —。[挑战 2](../../tasks/_p15-challenges.json#L155)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X24 与 P15-X25，逐条到期更早者从早。
- [施工](../../tasks/p15-5-dev.json#L385) 1=1、2=2、3=3、4=4,5。[点名](../../tasks/p15-5-dev.json#L353) 1 `version_is_pinned`、2 `thirty_fixed_tasks`、3 `session_keeps_turns`、4 `user_model_cost_is_separate`、5 `policy_break_counts_as_failure`。
- —。红 `python3 -I evals/public/test_tau2.py`。绿 同命令。

### P15-D19

**评测结果接 LangSmith 和 OpenEvals** · 批 5 · 无 kind · S · 89 轮 · 选控 · [原件 L397](../../tasks/p15-5-dev.json#L397) · 原批 5

- 设计 [模块 19.3](10-modules.md#L1723)，[读](../../tasks/p15-5-dev.json#L403) `04-12`、`gateway-9-4`。两个薄适配，把我们的题集、成绩、对照变量记成 LangSmith 里的一次实验。给质量打分用 OpenEvals 现成的裁判。比工具轨迹的四种办法自己写（约 40 行）。它们只看质量，对错以我们的评分器和核账为准。
- 卡约 私密任务不外送，同一次重传只建一个实验，外部判定不得覆盖本地判据。拒绝 缺少外部评分器却写已通过。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 9 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-13。片 —。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `our_verdict_wins` 锁住“experiments.py report &lt;结果&gt;”的实际结果。与 `no_key_sends_nothing` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 缺少外部评分器却写已通过 仍能过，重开此卡断言与实跑证据。

- 等 P15-S27。隐式等 P15-G09。解锁 P15-D40、P15-X25。
- [上游](../../tasks/p15-5-dev.json#L446) `push.py` ← P15-S27、`record.py` ← P15-D12、`给质量打分，单独一个进程，没装就跳过`、`数据集、实验、每题一条、人工反馈`。非前置引用 P15-D12 结果行的十三项，从它读。直接使用者 —。
- 写集 owns `evals/adapters/experiments.py`、`evals/adapters/trajectory.py`。tests `evals/adapters/test_adapters.py`。[change](../../tasks/p15-5-dev.json#L451) 0 项，[write](../../tasks/p15-5-dev.json#L452) 2 项。
- 整卡附项 —。[挑战 2](../../tasks/_p15-challenges.json#L156)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X24 与 P15-X25，逐条到期更早者从早。
- [施工](../../tasks/p15-5-dev.json#L455) 1=1,4、2=2,9、3=5,6、4=3,8,7。[点名](../../tasks/p15-5-dev.json#L407) 1 `no_key_sends_nothing`、2 `same_run_twice_is_one_experiment`、3 `our_verdict_wins`、4 `private_tasks_never_leave`、5 `four_ways_to_compare_steps`、6 `arguments_count_only_when_asked`、7 `missing_grader_is_a_skip`、8 `a_model_can_judge_the_steps`、9 `your_yes_and_redo_are_sent_as_feedback`。
- —。红 `python3 -I evals/adapters/test_adapters.py`。绿 同命令。

### P15-D23

**300 题，十类各 30，先只跑我们自己** · 批 5 · 无 kind · L · 89 轮 · 选控 · [原件 L573](../../tasks/p15-5-dev.json#L573) · 原批 5

- 设计 [模块 19.3](10-modules.md#L1723)，[读](../../tasks/p15-5-dev.json#L580) `04-11-4`、`04-11-2`。照《04》第 11.4 节那张表写题，普通问答和用工具、网页研究、数据、文档、浏览器、多 agent、半路改要求、后台任务、长期记忆、授权和对外动作。加跑它们的 run.py。先写 30 题（每类 3 题），你点头跑一遍，评分器靠谱、每类单价有了，再写其余 270 题。只跑我们自己这一边，用自己的跑法，不进 Harbor 的容器。和别家比是 P15-D15。
- 卡约 十类各三十题先冻结难度和任务上限，逐题拒绝错误答案并分列各类成绩。拒绝 汇总高分掩盖某类任务未测。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 9 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-07。片 —。功能点名 —，例名反查 20.4，场景 —。

**保留理由**　用 `thirty_before_three_hundred` 锁住“run.py go --sides openagent --all --approved-usd 60。run.py --sides openagent --plan”的实际结果。与 `ten_kinds_thirty_each` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 汇总高分掩盖某类任务未测 仍能过，重开此卡断言与实跑证据。

- 等 P15-D42、P15-T16、P15-D22。隐式等 P15-G09。解锁 P15-D15、P15-D40、P15-X25。
- [上游](../../tasks/p15-5-dev.json#L623) `slo.py` ← P15-D42、`make_books.py` ← P15-T16、`tests/world` ← P15-D22、`asks.py` ← P15-D43、`batch.py` ← P15-D05。直接使用者 P15-D15。
- 写集 owns `evals/versus/run.py`、`evals/versus/first30.jsonl`、`evals/versus/ask.jsonl`、`evals/versus/web.jsonl`、`evals/versus/data.jsonl`、`evals/versus/docs.jsonl`、`evals/versus/browser.jsonl`、`evals/versus/team.jsonl`、`evals/versus/change.jsonl`、`evals/versus/long.jsonl`、`evals/versus/resume.jsonl`、`evals/versus/rights.jsonl`。tests `evals/versus/test_bank.py`。fixtures `evals/versus/files/`。[change](../../tasks/p15-5-dev.json#L629) 0 项，[write](../../tasks/p15-5-dev.json#L630) 3 项。
- 整卡附项 [carry](../../tasks/p15-5-dev.json#L574) 1。[挑战 3](../../tasks/_p15-challenges.json#L160)。外环[主责 / by](goal-outer.md) 1 / 1。最迟 P15-X24 与 P15-X25，逐条到期更早者从早。
- [施工](../../tasks/p15-5-dev.json#L634) 1=8、2=、3=2、4=4,3、5=1,6,7,5、6=9。[点名](../../tasks/p15-5-dev.json#L584) 1 `ten_kinds_thirty_each`、2 `thirty_before_three_hundred`、3 `every_task_says_easy_or_hard_first`、4 `our_side_alone_feeds_the_slo_page`、5 `every_task_rejects_a_bad_answer`、6 `outside_effects_are_simulated`、7 `proof_level_is_written`、8 `limits_are_written_per_task`、9 `ten_kinds_each_have_their_own_score`。
- —。红 `python3 -I evals/versus/test_bank.py`。绿 同命令。

### P15-D40

**候选包，版本号先定，只编一次，过了门原样发** · 批 5 · 无 kind · M · 94 轮 · 控复 · [原件 L467](../../tasks/p15-5-dev.json#L467) · 原批 5

- 设计 [模块 19.1](10-modules.md#L1698)，[读](../../tasks/p15-5-dev.json#L476) `04-13-1`、`05-8`、`gateway-12`、`04-9-2`。照《04》第 13.1 节，一共三段，这张卡只做第一段，工具能用。版本号改成 1.0.0。release.yml 的手动触发多一个输入 step = build ／ candidate ／ prerelease ／ release，不填就是现在的 build。candidate 编五个包，连同 candidate.json 存成草稿 v1.0.0，草稿的 target_commitish 写成候选提交，不写，标签就建在 main 最新的提交上。后两步只改这个发布的状态，不编、不重传。用例全用当场造的包和假 gh，不要任何候选包的证据，候选包要它先合才编得出来。第二段在合并以后，由做 P15-X24 的会话真编一次，是那张卡的第一步。第三段放行，归 P15-X24、P15-X25。这一批别的卡都合完才轮到它（freezes），可做可不做的不算。它不等那两张门卡，反过来等就成了圈。
- 卡约 候选只编译一次，两门与发布文件逐包比摘要，工作流改变阻断发布。拒绝 发布时重新编译同版本号的不同二进制。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 6，例 [release.yml](../../../.github/workflows/release.yml)。测试 14 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) EVAL-02、OPS-09。片 —。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `candidate_refuses_before_the_batch_is_in` 锁住“candidate.py make dist”的实际结果。与 `a_tag_on_the_candidate_does_not_build_again` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 发布时重新编译同版本号的不同二进制 仍能过，重开此卡断言与实跑证据。

- 等 P15-D20、P15-X21、P15-X23、P15-X53、P15-S07、P15-D18、P15-D19、P15-D23、P15-S29。隐式等 P15-D11、P15-D12、P15-D14、P15-D16、P15-D42、P15-G09、P15-L12、P15-S32、P15-S34。解锁 P15-X24、P15-X25。
- [上游](../../tasks/p15-5-dev.json#L540) `plan.py` ← P1-X44、`faults/full` ← P15-D16、`keep_sample.py` ← P15-D20、`merge`、`release_checks_main_ci`、`建草稿、下附件、改发布的状态、读提交状态`。直接使用者 P15-X24。
- 写集 owns `tools/candidate.py`。edits `.github/workflows/release.yml`、`.github/workflows/ci.yml`、`Cargo.toml`、`Cargo.lock`、`README.md`、`install/README.md`。tests `tools/tests/test_candidate.py`、`tests/scenarios/tests/candidate.rs`。[change](../../tasks/p15-5-dev.json#L547) 6 项，[write](../../tasks/p15-5-dev.json#L554) 1 项。
- 整卡附项 [job](../../tasks/p15-5-dev.json#L565) 4、[bad_samples](../../tasks/p15-5-dev.json#L470) 4、[benign](../../tasks/p15-5-dev.json#L537) 1、[evidence](../../tasks/p15-5-dev.json#L538) 1。[挑战 8](../../tasks/_p15-challenges.json#L175)。外环[主责 / by](goal-outer.md) 1 / 1。最迟 P15-X24 与 P15-X25，逐条到期更早者从早。
- [施工](../../tasks/p15-5-dev.json#L556) 1=1,2、2=3、3=8、4=5,6,4,7、5=11,12,10,9、6=13、7=14。[点名](../../tasks/p15-5-dev.json#L480) 1 `candidate_refuses_before_the_batch_is_in`、2 `candidate_waits_for_the_rehearsal_and_the_limits`、3 `one_build_with_a_hash_for_each_pack`、4 `what_ran_is_what_ships`、5 `gate_report_must_be_real_and_for_this_candidate`、6 `changed_workflow_files_stop_the_release`、7 `voided_candidate_starts_from_zero`、8 `only_docs_changed_is_fine`、9 `released_files_are_downloaded_and_compared`、10 `later_steps_never_build`、11 `candidate_needs_the_same_green_as_a_tag`、12 `a_tag_on_the_candidate_does_not_build_again`、13 `version_sample_and_readme_move_together`、14 `installed_candidate_is_the_recorded_one`。
- —。红 `python3 -I tools/tests/test_candidate.py && cargo build -p agent-cli --features testkit && cargo nextest run -p scenarios --test candidate`。绿 同命令。
