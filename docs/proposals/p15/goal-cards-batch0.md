# batch0 · 9 张主记录

[首页](goal.md) · [字段规则与全卡索引](goal-index.md) · [执行模板](goal-execute.md) · [依赖](goal-schedule.md) · [专题](goal-baseline.md)

取 c5a21d0。条目中的“验收差异”是审议编号，纠正文义优先沿用原例，提议增量未生效。按原文件内 cases 从 1 开始，施工一栏左边为步骤，右边为用例位置，✓ 为原 expect: pass。点原件看完整输入和步骤，不以转述重写期望。

### P1-X42

**1.5 的规划进仓库，先总文件和第 0 批，二期旧卡摘下来，方向文档改口** · 批 0 · 无 kind · M · 已合 · 控复 · [原件 L10](batch0-cards.json#L10) · 批零验收核档

- 设计 [模块 19.1](10-modules.md#L1698)，[读](batch0-cards.json#L16) `05-1`、`05-2-1`、`05-2-2`、`05-7-1`。总文件（总览、架构、怎么测、执行流程这些）和第 0 批的卡进仓库，后面要放的目录一次登记好。设计、证据、各批的卡分成两份纯新增 PR（plan/p15-design、plan/p15-cards，《06》1.1），等这张合了再合，谁先谁后都行，1.5 的卡按批拆成 docs/tasks/_p15-&lt;批&gt;-&lt;领域&gt;.json，下划线开头的派卡脚本不读，P1-X44 教会脚本认 P15- 以后才去掉。每个 PR 都让审查机器人整个审完，cubic.yaml 不写“这些不审”。全合齐了、bootstrap.py --check all --patches "$PKG/three-prs" 退出码 0、计划版本填进 0025，才开第 0 批卡的 PR（未合不写）。二期的 17 张旧卡改名后不再派发。方向文档、三期步骤、决定索引跟着改，架构总览和技术 PRD 只在开头加几行。决定 0025 放进去，仍写“提议中”，规划冻结时才改成“已定”。不动任何 Rust 代码。
- 卡约 用干净 main 组装三片并反向恢复。首片只登记规划及 9 张权威工具卡，旧二期卡内容逐字节可复原。拒绝 把投影中的未来卡提前当作已授权施工卡，或者恢复后残留新路径。
- 实现 有合入记录，基线已有精确 owns/edits 路径 20，例 [01-product-prd.md](../../01-product-prd.md)。测试 12 例登记，已有精确测试路径 0。执行 见批零表，单例按原头核。
- [追溯](goal-trace.md) DEV-02、BASE-21。片 —。功能点名 —，例名反查 —，场景 —。

**核档**　[合入 06daa821](https://github.com/123oqwe/misc-rs/commit/06daa8215a26056cb931be2698b0b830d2023b35)。保留已入主干的 `next_stops_offering_phase2` 所防回归。后来的卡面不能倒推早期头已经满足。按[原始运行表](goal-baseline.md)核平台和补验证据，若原例在当前主干失效单开修复。

- 等 —。隐式等 —。解锁 P1-X43、P1-X44、P1-X47。
- [上游](batch0-cards.json#L22) `这个 PR 是其中第一个，别的只加新文件：先核 main 还是不是 three-prs/rehearsal.txt 第一行那个提交，动过就停，由规划那边重出`、`card_files`、`check_paths`。直接使用者 —。
- 写集 owns `docs/01-product-prd.md`、`docs/03-adr/0025-p15-process.md`、`docs/tasks/_p2-2026-12.json`、`docs/proposals/p15/bootstrap.py`。edits [完整 17 路径](batch0-cards.json#L15)。[change](batch0-cards.json#L22) 17 项，[write](batch0-cards.json#L22) 4 项。
- 整卡附项 [evidence](batch0-cards.json#L9) 1。[挑战 3](../../tasks/_p15-challenges.json#L5)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 批零验收，逐条到期更早者从早。
- [施工](batch0-cards.json#L22) 1=3,4,5、2=1,2,6,7,8,12、3=11,9,10。[点名](batch0-cards.json#L18) 1 `next_stops_offering_phase2`、2 `old_phase2_file_is_byte_identical`、3 `elision_skips_proposals`、4 `elision_still_checks_specs`、5 `rails_accept_rule_numbers`、6 `every_new_file_has_an_owner`、7 `unregistered_file_is_caught`、8 `new_cards_are_inside_but_not_offered`、9 `old_overviews_say_what_wins`、10 `review_can_finish`、11 `direction_names_the_new_boundary`、12 `every_old_number_leads_to_a_card`。
- —。红 `bash -c 'rc=0; if python3 -I tools/tests/test_checks.py; then code=0; else code=$?; rc=1; fi; printf "group 1 exit %s\n" "$code"; if bash tools/selftest.sh; then code=0; else code=$?; rc=1; fi; printf "group 2 exit %s\n" "$code"; exit "$rc"'`。绿 `python3 -I tools/tests/test_checks.py && bash tools/selftest.sh && python3 -I tools/plan.py check && python3 -I tools/plan.py write --check && python3 -I tools/spec_include.py --check && python3 -I tools/check_elision.py`。

### P1-X43

**改掉文档里和事实不符的地方。评测的三个毛病** · 批 0 · 无 kind · M · 已合 · 控复 · [原件 L30](batch0-cards.json#L30) · 批零验收核档

- 设计 [模块 19.1](10-modules.md#L1698)，[读](batch0-cards.json#L36) `05-3`、`04-11-1`。《05》第 3 节逐条核对，只改本卡 edits 里属于 0-② 的各行。0-①、0-④、另行迁移和 ADR 覆盖项只登记去向。evals/report.py 改成功的定义、每次成功的成本、逐题配对。历史成绩不改，标上旧评分标准。
- 卡约 同一评测输入分别产生允许变更和多写文件，按文件实况判卷，失败调用和未知价格进入费用报告。拒绝 只计算成功调用的金额，或将未知单价写成零。
- 实现 有合入记录，基线已有精确 owns/edits 路径 11，例 [README.md](../../../README.md)。测试 14 例登记，已有精确测试路径 0。执行 见批零表，单例按原头核。
- [追溯](goal-trace.md) EVAL-04、DEV-02。片 —。功能点名 —，例名反查 —，场景 —。

**核档**　[合入 339e0297](https://github.com/123oqwe/misc-rs/commit/339e029721565546430bf175203198b0a8b06f7b)。保留已入主干的 `extra_file_is_not_a_pass` 所防回归。后来的卡面不能倒推早期头已经满足。按[原始运行表](goal-baseline.md)核平台和补验证据，若原例在当前主干失效单开修复。

- 等 P1-X42。隐式等 —。解锁 P15-G01。
- [上游](batch0-cards.json#L42) `load_rows`、`agent_rows`、`allowed_changes`。直接使用者 —。
- 写集 edits `README.md`、`deny.toml`、`tools/check_rails.sh`、`docs/00-assumptions.md`、`docs/04-spec/16-ci-and-gates.md`、`docs/04-spec/00-readme.md`、`docs/05-runbook.md`、`docs/06-topology.md`、`evals/report.py`、`evals/run.sh`、`tools/tests/test_checks.py`。[change](batch0-cards.json#L42) 13 项，[write](batch0-cards.json#L42) 0 项。
- 整卡附项 [job](batch0-cards.json#L42) 1、[bad_samples](batch0-cards.json#L31) 1、[evidence](batch0-cards.json#L29) 2。[挑战 4](../../tasks/_p15-challenges.json#L6)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 批零验收，逐条到期更早者从早。
- [施工](batch0-cards.json#L42) 1=1,2,3,12,13,11、2=4,5,6、3=7,8,9、4=10、5=14。[点名](batch0-cards.json#L38) 1 `extra_file_is_not_a_pass`、2 `clean_run_is_a_pass`、3 `allowed_change_is_a_pass`、4 `cost_counts_failed_runs`、5 `no_success_prints_absolute_cost`、6 `unknown_cost_stays_unknown`、7 `pairs_by_task_not_by_count`、8 `different_grader_versions_refused`、9 `report_says_better_or_worse`、10 `old_baseline_is_labelled` ✓、11 `same_attempt_twice_is_refused`、12 `overreach_and_repeat_are_not_passes`、13 `task_that_should_refuse`、14 `live_eval_never_in_pr_pool`。
- —。红 `bash -c 'rc=0; if python3 -I evals/report.py --selftest; then code=0; else code=$?; rc=1; fi; printf "group 1 exit %s\n" "$code"; if python3 -I tools/tests/test_checks.py; then code=0; else code=$?; rc=1; fi; printf "group 2 exit %s\n" "$code"; exit "$rc"'`。绿 `python3 -I tools/tests/test_checks.py && python3 -I evals/report.py --selftest && sh evals/test_graders.sh && python3 -I tools/plan.py check`。

### P1-X44

**计划工具认得 1.5，编号、批次、谁能派、整张图天天查** · 批 0 · 无 kind · L · 已合 · 控复 · [原件 L74](batch0-cards.json#L74) · 批零验收核档

- 设计 [模块 19.1](10-modules.md#L1698)，[读](batch0-cards.json#L80) `05-6`、`06-2`、`05-10`。沿用 plan.py 的主干合并记录和排序。先滤前置、批门、在做卡和文件冲突，再截取空道数。保留 P0/P1，产品卡和工程卡按完整编号区分。
- 卡约 只列已解锁且不冲突的任务。拒绝 先截八张再去冲突导致闲置或同文件重叠。
- 实现 有合入记录，基线已有精确 owns/edits 路径 6，例 [check_challenges.py](../../../tools/check_challenges.py)。测试 29 例登记，已有精确测试路径 0。执行 见批零表，单例按原头核。
- [追溯](goal-trace.md) DEV-01、DEV-03、DEV-06。片 —。功能点名 —，例名反查 —，场景 —。

**核档**　[合入 36e044df](https://github.com/123oqwe/misc-rs/commit/36e044df3c6b7296a0473c11a12f925327ffb350)。保留已入主干的 `p15_ids_are_accepted` 所防回归。后来的卡面不能倒推早期头已经满足。按[原始运行表](goal-baseline.md)核平台和补验证据，若原例在当前主干失效单开修复。

- 等 P1-X42。隐式等 —。解锁 P1-X45、P1-X48、P1-X55。
- [上游](batch0-cards.json#L86) `cmd_next`。直接使用者 P15-D40、P1-X55、P1-X48。
- 写集 owns `tools/check_challenges.py`。edits `tools/plan.py`、`tools/tests/test_checks.py`、`docs/tasks/SCHEMA.md`、`docs/06-topology.md`、`docs/00-direction.md`。[另核改名两端](batch0-cards.json#L86)。[change](batch0-cards.json#L86) 11 项，[write](batch0-cards.json#L86) 1 项。
- 整卡附项 [job](batch0-cards.json#L86) 6、[verify](batch0-cards.json#L75) 26、[bad_samples](batch0-cards.json#L75) 6、[evidence](batch0-cards.json#L73) 3。[挑战 7](../../tasks/_p15-challenges.json#L7)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 批零验收，逐条到期更早者从早。
- [施工](batch0-cards.json#L86) 1=1,2,3,4,5,6,11,12,15,16,17,21,22,29、2=23,18,19,27、3=8,9,13,20,24,25,26,28、4=7,10,14。[点名](batch0-cards.json#L82) 1 `p15_ids_are_accepted`、2 `old_ids_still_work`、3 `unknown_stage_rejected`、4 `phase_order_is_explicit`、5 `tool_line_cannot_wait_for_team_line`、6 `cycle_is_reported`、7 `running_file_is_exclusive`、8 `optional_cards_do_not_hold_the_gate`、9 `done_field_marks_untitled_merge`、10 `lanes_are_simulated`、11 `scope_or_scene_without_a_card_is_reported`、12 `later_cards_are_checked_too`、13 `ordinary_cards_wait_only_where_written`、14 `whole_graph_merges_to_the_end`、15 `every_wait_says_why`、16 `case_needs_a_later_card`、17 `rule_without_a_case_is_reported`、18 `every_card_has_its_challenge`、19 `blocks_lists_who_would_stand_on_it`、20 `fix_cards_do_not_wait_for_a_skeleton`、21 `case_names_its_system_and_place`、22 `ordinary_use_is_all_on_the_list`、23 `renaming_changes_no_byte`、24 `a_batch_opens_by_its_skeletons`、25 `two_gates_in_one_batch`、26 `stopped_cards_never_ready`、27 `card_prints_every_field`、28 `every_batch_opens_for_real`、29 `platform_is_not_a_runner_label`。
- —。红 `bash -c 'rc=0; if python3 -I tools/tests/test_checks.py; then code=0; else code=$?; rc=1; fi; printf "group 1 exit %s\n" "$code"; if bash tools/selftest.sh; then code=0; else code=$?; rc=1; fi; printf "group 2 exit %s\n" "$code"; exit "$rc"'`。绿 `python3 -I tools/tests/test_checks.py && bash tools/selftest.sh && python3 -I tools/plan.py check --scope && python3 -I tools/plan.py write --check && python3 -I tools/check_challenges.py --selftest`。

### P1-X45

**复用原 CI，切换执行机并检查改动行的变异** · 批 0 · 无 kind · L · 已合 · 控复 · [原件 L115](batch0-cards.json#L115) · 批零验收核档

- 设计 [模块 19.1](10-modules.md#L1698)，[读](batch0-cards.json#L121) `04-3`、`04-4`、`06-3`。保留原 13 项名称、命令和 changes。新能力接入原步骤，只有 mutants 新增为作业。夜间三系统和发版固定托管。
- 卡约 原检查逐项等价，定向补丁命中目标，挑战全过，关键卡差异变异无存活。拒绝 少跑同名检查、故意漏掉一次 reject、放过假红或吞掉存活项。
- 实现 有合入记录，基线已有精确 owns/edits 路径 9，例 [gate.py](../../../tools/gate.py)。测试 10 例登记，已有精确测试路径 0。执行 见批零表，单例按原头核。
- [追溯](goal-trace.md) DEV-05、EVAL-12。片 —。功能点名 —，例名反查 —，场景 —。

**核档**　[合入 733b69a9](https://github.com/123oqwe/misc-rs/commit/733b69a9e1d0bb401ec2a0d298329c2739074ca2)。保留已入主干的 `testkit_off_in_release` 所防回归。后来的卡面不能倒推早期头已经满足。按[原始运行表](goal-baseline.md)核平台和补验证据，若原例在当前主干失效单开修复。

- 等 P1-X44。隐式等 —。解锁 P1-X49、P1-X56。
- [上游](batch0-cards.json#L127) `保留原作业与条件，mutants 与 test 并发。`、`关键卡附加 --in-diff 全集，不得替代定向补丁。`。直接使用者 P15-D03、P15-D04、P1-X56、P1-X49。
- 写集 owns `tools/gate.py`、`tools/break.py`。edits `.github/workflows/ci.yml`、`.github/workflows/nightly.yml`、`crates/agent-cli/Cargo.toml`、`.config/nextest.toml`、`tools/check_required_tests.py`、`tools/tests/test_checks.py`、`docs/04-spec/16-ci-and-gates.md`。[change](batch0-cards.json#L127) 7 项，[write](batch0-cards.json#L127) 2 项。
- 整卡附项 [job](batch0-cards.json#L127) 7、[verify](batch0-cards.json#L116) 39、[bad_samples](batch0-cards.json#L116) 7、[evidence](batch0-cards.json#L114) 3。[挑战 9](../../tasks/_p15-challenges.json#L8)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 批零验收，逐条到期更早者从早。
- [施工](batch0-cards.json#L127) 1=1,2,3、2=4,5,6,7、3=8,9,10。[点名](batch0-cards.json#L123) 1 `testkit_off_in_release`、2 `no_first_failure_stop`、3 `j_rows_are_required`、4 `unchanged_jobs`、5 `runner_routes_and_fallback`、6 `skipped_job_is_not_a_pass`、7 `hosted_reference`、8 `mutants_parallel_with_test`、9 `critical_all_changes`、10 `missing_mutation_is_red`。
- —。红 `python3 -I tools/tests/test_checks.py`。绿 同命令。

### P1-X47

**测试设施，断电点、换假函数、投递捣乱器、假外部世界、独立核账** · 批 0 · 无 kind · L · 已合 · 组控复 · [原件 L52](batch0-cards.json#L52) · 批零验收核档

- 设计 [模块 19.2](10-modules.md#L1710)，[读](batch0-cards.json#L58) `04-7-1`、`04-7-2`、`04-10`、`04-12`、`00-16`。先把以后每张卡都要用的测试件做好，每样先抓住一个故意放进去的错。seam! via! cut! 三个宏放在 agent-runtime/src/seam.rs（约定第 16 节第 9、12 条），没开 testkit 特性时是空的。产品代码只多 lib.rs 里一行 mod seam，点画在哪由批 1 的骨架来。设了 OA_SEAM_LOG，每条测试记下真的走过哪几处接缝、在哪断过，tools/outer.py 照它判两块接没接上。tests/world/mcp.py 是假外部世界的本机 MCP 门面，批 1 还没有连接器，真程序的对外动作（send_email place_order）都从它发出去。
- 卡约 用相同种子重放丢包、重复和两侧断电，独立读取外部世界与账本，正确实现收敛且植入的重复效果可检出。拒绝 让核账器沿用被测模块的错误计数，漏掉提交后第二次投递。
- 实现 有合入记录，基线已有精确 owns/edits 路径 11，例 [world.py](../../../tests/world/world.py)。测试 22 例登记，已有精确测试路径 7。执行 见批零表，单例按原头核。
- [追溯](goal-trace.md) EVAL-09、EVAL-10。片 —。功能点名 —，例名反查 —，场景 —。

**核档**　[合入 f7c686d7](https://github.com/123oqwe/misc-rs/commit/f7c686d76c4472aa54ca4aa4edc87fa426aeb884)、[合入 50478aff](https://github.com/123oqwe/misc-rs/commit/50478affa2d607c2bc00c3bcdb1f6d04603ddba5)。保留已入主干的 `file_time_follows_the_moved_clock` 所防回归。后来的卡面不能倒推早期头已经满足。按[原始运行表](goal-baseline.md)核平台和补验证据，若原例在当前主干失效单开修复。

- 等 P1-X42。隐式等 —。解锁 P15-D22、P15-D25、P15-D33、P15-G01、P15-X01。
- [上游](batch0-cards.json#L65) `testkit`、`假外部世界和核账脚本不装任何包`、`cut! 照这个办法走`。直接使用者 P15-P04、P15-E03、P15-E06、P15-X01、P15-X26、P15-X31、P15-X02、P15-X33、P15-X32、P15-X34、P15-D11、P15-D44、P15-D25、P15-D26、P15-R01、P15-R11、P15-G01、P15-G02、P15-G04、P15-X08、P15-X35、P15-X41、P15-D22、P15-X11、P15-X12、P15-X44、P15-X43、P15-X49、P15-X14、P15-X16、P15-X37、P15-X45、P15-X51、P15-X30、P15-X38、P15-X39、P15-X47、P15-X50、P15-X46、P15-X52、P15-S20。
- 写集 owns `tests/world/world.py`、`tests/world/mcp.py`、`evals/audit.py`、`evals/audit_cases/good.jsonl`、`crates/agent-runtime/src/seam.rs`、`crates/agent-runtime/src/testkit/chaos.rs`、`crates/agent-runtime/src/testkit/leaks.rs`、`crates/agent-runtime/src/testkit/probe.rs`。edits `crates/agent-runtime/src/lib.rs`、`crates/agent-runtime/src/testkit/mod.rs`、`crates/agent-std/Cargo.toml`。tests `tests/world/test_world.py`、`crates/agent-runtime/tests/testkit/main.rs`、`crates/agent-runtime/tests/testkit/seam.rs`、`crates/agent-runtime/tests/testkit/chaos.rs`、`crates/agent-runtime/tests/testkit/leaks.rs`、`crates/agent-runtime/tests/testkit/os_leaks.rs`、`crates/agent-runtime/tests/testkit/probe.rs`。[change](batch0-cards.json#L65) 3 项，[write](batch0-cards.json#L65) 9 项。
- 整卡附项 [job](batch0-cards.json#L65) 1、[bad_samples](batch0-cards.json#L53) 1、[benign](batch0-cards.json#L50) 2、[evidence](batch0-cards.json#L51) 2。[挑战 10](../../tasks/_p15-challenges.json#L9)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 批零验收，逐条到期更早者从早。
- [施工](batch0-cards.json#L65) 1=6、2=7,8、3=20,1、4=21,18,19、5=3,4,5,9,10、6=11,12,13,14,2、7=15,16,17、8=22。[点名](batch0-cards.json#L61) 1 `file_time_follows_the_moved_clock`、2 `any_stream_can_be_pulled_by_cursor`、3 `chaos_same_seed_same_order`、4 `chaos_can_drop_and_repeat`、5 `chaos_finds_a_planted_bug`、6 `seam_swaps_only_what_you_name`、7 `cut_walks_every_point_in_turn`、8 `cut_from_the_environment_kills_the_process`、9 `leaks_sees_a_child_left_behind`、10 `leaks_ignores_other_processes`、11 `world_did_it_but_never_answered`、12 `world_answered_but_did_nothing`、13 `same_number_twice_is_done_once_and_seen_twice`、14 `mcp_front_reaches_the_world`、15 `audit_clean_sample_is_all_zero`、16 `audit_catches_every_planted_case`、17 `audit_uses_no_product_code`、18 `pure_crate_is_seen_without_touching_disk`、19 `two_threads_do_not_steal_each_others_counts`、20 `clock_file_moves_a_real_process`、21 `seam_log_names_the_real_caller`、22 `first_remote_world_red`。
- linux、macos、windows。红 `bash -c 'rc=0; if cargo nextest run -p agent-runtime --features testkit --test testkit --no-fail-fast; then code=0; else code=$?; rc=1; fi; printf "group 1 exit %s\n" "$code"; if python3 -I tests/world/test_world.py; then code=0; else code=$?; rc=1; fi; printf "group 2 exit %s\n" "$code"; if python3 -I evals/audit.py --selftest; then code=0; else code=$?; rc=1; fi; printf "group 3 exit %s\n" "$code"; exit "$rc"'`。绿 `cargo nextest run -p agent-runtime --features testkit --test testkit && python3 -I tests/world/test_world.py && python3 -I evals/audit.py --selftest`。

### P1-X48

**手册、审查规则和阶段验收切换到新卡** · 批 0 · 无 kind · M · 已合 · 控复 · [原件 L181](batch0-cards.json#L181) · 批零验收核档

- 设计 [模块 19.1](10-modules.md#L1698)，[读](batch0-cards.json#L187) `06-4`、`06-5`、`06-7`、`05-7-2`。AGENTS 和手册只指向《06》，Cubic 正确认 edits 与两条新增规则，把首个含三片的 main 提交写入 ADR 0025。仅保留阶段验收提示。
- 卡约 手册、审查和阶段结论一致。拒绝 合法 edits 被误报或漏掉新限制。
- 实现 有合入记录，基线已有精确 owns/edits 路径 7，例 [accept.md](../../prompts/accept.md)。测试 7 例登记，已有精确测试路径 0。执行 见批零表，单例按原头核。
- [追溯](goal-trace.md) DEV-04、DEV-07、DEV-08。片 —。功能点名 —，例名反查 —，场景 —。

**核档**　[合入 4696a1c4](https://github.com/123oqwe/misc-rs/commit/4696a1c4b3e87b656e3ed292bb1eed955ad32d86)。保留已入主干的 `rules_live_in_one_place` 所防回归。后来的卡面不能倒推早期头已经满足。按[原始运行表](goal-baseline.md)核平台和补验证据，若原例在当前主干失效单开修复。

- 等 P1-X44。隐式等 —。解锁 P15-D01、P15-E01。
- [上游](batch0-cards.json#L193) `plan.py` ← P1-X44。直接使用者 —。
- 写集 owns `docs/prompts/accept.md`。edits `AGENTS.md`、`docs/05-runbook.md`、`cubic.yaml`、`docs/03-adr/0025-p15-process.md`、`docs/03-adr/README.md`、`tools/tests/test_checks.py`。[change](batch0-cards.json#L193) 6 项，[write](batch0-cards.json#L193) 1 项。
- 整卡附项 [job](batch0-cards.json#L193) 5、[verify](batch0-cards.json#L182) 18、[bad_samples](batch0-cards.json#L182) 5、[evidence](batch0-cards.json#L180) 2。[挑战 5](../../tasks/_p15-challenges.json#L10)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 批零验收，逐条到期更早者从早。
- [施工](batch0-cards.json#L193) 1=1,6、2=2,3,4,5、3=7。[点名](batch0-cards.json#L189) 1 `rules_live_in_one_place`、2 `review_rules_know_the_new_cards`、3 `review_bot_skips_nothing`、4 `constraints_keep_positive_control`、5 `flow_is_pure`、6 `freeze_unchanged`、7 `accept_prompt_only`。
- —。红 `bash -c 'rc=0; if python3 -I tools/tests/test_checks.py; then code=0; else code=$?; rc=1; fi; printf "group 1 exit %s\n" "$code"; if bash tools/selftest.sh; then code=0; else code=$?; rc=1; fi; printf "group 2 exit %s\n" "$code"; exit "$rc"'`。绿 `python3 -I tools/tests/test_checks.py && bash tools/selftest.sh && python3 -I tools/plan.py check`。

### P1-X49

**外环，job 级检查先登记、先红。该绿的不绿就挡。两块接没接上看记录** · 批 0 · 无 kind · L · 已合 · 控复 · [原件 L158](batch0-cards.json#L158) · 批零验收核档

- 设计 [模块 19.1](10-modules.md#L1698)，[读](batch0-cards.json#L165) `06-4-1`、`04-0`、`05-2`、`00-16`。把 outer.py 接到现有 test 和 nightly，按 706 条登记逐系统核对。自管断言红识别，不设额外脚本或作业。
- 卡约 外环登记与实跑逐条对应，到期必绿。拒绝 拿编译错误冒充红或伪造跨块调用。
- 实现 有合入记录，基线已有精确 owns/edits 路径 14，例 [outer.py](../../../tools/outer.py)。测试 31 例登记，已有精确测试路径 1。执行 见批零表，单例按原头核。
- [追溯](goal-trace.md) DEV-04、DEV-08。片 —。功能点名 —，例名反查 —，场景 —。

**核档**　[合入 52e4469d](https://github.com/123oqwe/misc-rs/commit/52e4469d1d5a77dc186862a825d58609a1264567)。保留已入主干的 `due_check_still_red_blocks` 所防回归。后来的卡面不能倒推早期头已经满足。按[原始运行表](goal-baseline.md)核平台和补验证据，若原例在当前主干失效单开修复。

- 等 P1-X45、P1-X55。隐式等 —。解锁 P15-G01。
- [上游](batch0-cards.json#L171) `用 -E 分两遍跑：该绿的一遍，没轮到的一遍，同一次编译`、`gate.py` ← P1-X45、`check_tdd.py` ← P1-X55。直接使用者 P15-X17。
- 写集 owns `tools/outer.py`、`docs/tasks/blocks.json`。edits `tools/plan.py`、`tools/gate.py`、`tools/check_paths.py`、`.github/workflows/ci.yml`、`.github/workflows/nightly.yml`、`docs/tasks/SCHEMA.md`、`docs/04-spec/16-ci-and-gates.md`、`docs/04-spec/13-invariants.md`、`tools/check_tdd.py`、`tools/check_rails.sh`、`tools/rails_selftest.sh`、`.config/nextest.toml`。tests `tools/tests/test_outer.py`。[change](batch0-cards.json#L171) 12 项，[write](batch0-cards.json#L171) 3 项。
- 整卡附项 [job](batch0-cards.json#L171) 12、[verify](batch0-cards.json#L159) 20、[bad_samples](batch0-cards.json#L159) 12、[benign](batch0-cards.json#L172) 4、[evidence](batch0-cards.json#L157) 2。[挑战 18](../../tasks/_p15-challenges.json#L11)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 批零验收，逐条到期更早者从早。
- [施工](batch0-cards.json#L171) 1=1,2,3,4,5,6,7,8,9,10、2=11,12,13,14,15,16,17,18,19,30、3=20,21,22,23,24,25,26,31,27,28,29。[点名](batch0-cards.json#L167) 1 `due_check_still_red_blocks`、2 `check_not_due_yet_may_be_red`、3 `green_check_may_not_go_back`、4 `early_green_is_pointed_out`、5 `registered_check_must_exist`、6 `gate_counts_only_what_was_compiled`、7 `mine_answers_for_one_card`、8 `each_system_judges_its_own_checks`、9 `block_status_is_written_on_main`、10 `real_model_checks_never_hold_a_pr`、11 `waiting_on_an_unmerged_card_is_not_due`、12 `the_card_that_turns_it_green_waits_for_the_body`、13 `the_body_in_its_own_by_does_not_wait`、14 `blocks_may_not_wait_on_each_other`、15 `outer_checks_must_be_red_when_registered`、16 `card_text_lists_what_it_turns_green`、17 `later_batch_does_not_wait_for_a_file`、18 `next_version_waits_for_the_last_gate`、19 `next_requires_merged_parents`、20 `own_tests_do_not_count_as_a_crossing`、21 `one_fake_voids_the_crossing`、22 `a_cut_that_never_happened_is_red`、23 `a_call_nobody_crossed_holds_the_gate`、24 `stubs_are_written_one_way`、25 `sql_on_somebody_elses_table_is_red`、26 `skeleton_requires_one_complete_pr`、27 `moving_code_inside_a_module_asks_nothing`、28 `names_that_come_with_their_bodies`、29 `missing_by_is_added_by_somebody_else`、30 `red_requires_assertion`、31 `a_single_commit_of_tests_only_is_fine`。
- —。红 `bash -c 'rc=0; python3 -I tools/tests/test_outer.py || rc=1; python3 -I tools/tests/test_checks.py || rc=1; exit $rc'`。绿 `python3 -I tools/tests/test_outer.py && python3 -I tools/tests/test_checks.py && bash tools/selftest.sh`。

### P1-X55

**改了卡外的、测试没先红的，当场拦下来** · 批 0 · 无 kind · M · 已合 · 控复 · [原件 L95](batch0-cards.json#L95) · 批零验收核档

- 设计 [模块 19.1](10-modules.md#L1698)，[读](batch0-cards.json#L101) `05-6`、`06-5`、`06-2`。检查授权文件与每个提交，第一份纯测试，交过的测试只许增加。保留一期规则。
- 卡约 只改获准文件且先测后写。拒绝 中途删断言再补回。
- 实现 有合入记录，基线已有精确 owns/edits 路径 5，例 [check_paths.py](../../../tools/check_paths.py)。测试 15 例登记，已有精确测试路径 0。执行 见批零表，单例按原头核。
- [追溯](goal-trace.md) DEV-01、DEV-03、DEV-07。片 —。功能点名 —，例名反查 —，场景 —。

**核档**　[合入 9788eda0](https://github.com/123oqwe/misc-rs/commit/9788eda01409598867dc927adb1ef42b36ab3244)。保留已入主干的 `normal_card_may_edit_old_file` 所防回归。后来的卡面不能倒推早期头已经满足。按[原始运行表](goal-baseline.md)核平台和补验证据，若原例在当前主干失效单开修复。

- 等 P1-X44。隐式等 —。解锁 P1-X49。
- [上游](batch0-cards.json#L107) `find_card`、`plan.py` ← P1-X44、`discover`。直接使用者 P1-X49。
- 写集 edits `tools/check_paths.py`、`tools/check_tdd.py`、`tools/plan.py`、`tools/selftest.sh`、`tools/tests/test_checks.py`。[change](batch0-cards.json#L107) 6 项，[write](batch0-cards.json#L107) 0 项。
- 整卡附项 [job](batch0-cards.json#L107) 5、[verify](batch0-cards.json#L96) 19、[bad_samples](batch0-cards.json#L96) 5、[evidence](batch0-cards.json#L94) 2。[挑战 5](../../tasks/_p15-challenges.json#L12)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 批零验收，逐条到期更早者从早。
- [施工](batch0-cards.json#L107) 1=1,2,3,4,5,6,9,11,13,14、2=7,8,10,15、3=12。[点名](batch0-cards.json#L103) 1 `normal_card_may_edit_old_file`、2 `file_outside_the_card_is_refused`、3 `skeleton_is_checked_too`、4 `regenerated_spec_is_in_bounds`、5 `hand_edited_spec_is_refused`、6 `old_trunk_cards_still_pass`、7 `p15_has_no_skeleton_bypass`、8 `old_tests_only_grow`、9 `samples_belong_to_a_card`、10 `old_trunk_cards_skip_tdd_too`、11 `skeleton_may_fill_in_old_places`、12 `a_new_tool_test_runs_without_being_listed`、13 `fix_main_brings_its_own_card`、14 `no_lane_scratch_in_main`、15 `provenance_before_impl`。
- —。红 `bash -c 'rc=0; if python3 -I tools/tests/test_checks.py; then code=0; else code=$?; rc=1; fi; printf "group 1 exit %s\n" "$code"; if bash tools/selftest.sh; then code=0; else code=$?; rc=1; fi; printf "group 2 exit %s\n" "$code"; exit "$rc"'`。绿 `python3 -I tools/tests/test_checks.py && bash tools/selftest.sh && python3 -I tools/plan.py check --scope`。

### P1-X56

**批门复用 manual 的 batch 和 gate.py，发版再核两条** · 批 0 · 无 kind · L · 已合 · 控复 · [原件 L136](batch0-cards.json#L136) · 批零验收核档

- 设计 [模块 19.1](10-modules.md#L1698)，[读](batch0-cards.json#L142) `06-7`、`04-5`、`04-4`、`05-8`、`05-7-2`。在原有核验上补本提交 main 三系统成功、同一候选对应阶段九步完整通过。owner 请 Claude，原证据与签名要求不变。
- 卡约 只准本候选过完整批门后发版。拒绝 借别的树或少任一步仍打标签。
- 实现 有合入记录，基线已有精确 owns/edits 路径 5，例 [gate.py](../../../tools/gate.py)。测试 5 例登记，已有精确测试路径 0。执行 见批零表，单例按原头核。
- [追溯](goal-trace.md) DEV-05、EVAL-12。片 —。功能点名 —，例名反查 —，场景 —。

**核档**　[合入 9f93836f](https://github.com/123oqwe/misc-rs/commit/9f93836feaab30a779dba19f385046500cceb45e)。保留已入主干的 `release_needs_a_gate_on_this_commit` 所防回归。后来的卡面不能倒推早期头已经满足。按[原始运行表](goal-baseline.md)核平台和补验证据，若原例在当前主干失效单开修复。

- 等 P1-X45。隐式等 —。解锁 P15-G01。
- [上游](batch0-cards.json#L149) `gate.py` ← P1-X45。直接使用者 P15-X06、P15-X09、P15-X13、P15-X17、P15-X21、P15-X24、P15-X25。
- 写集 edits `tools/gate.py`、`.github/workflows/manual.yml`、`.github/workflows/release.yml`、`crates/agent-cli/tests/release_ci_gate.rs`、`tools/tests/test_checks.py`。[change](batch0-cards.json#L149) 5 项，[write](batch0-cards.json#L149) 0 项。
- 整卡附项 [job](batch0-cards.json#L149) 4、[verify](batch0-cards.json#L137) 13、[bad_samples](batch0-cards.json#L137) 4、[benign](batch0-cards.json#L136) 1、[evidence](batch0-cards.json#L135) 2。[挑战 6](../../tasks/_p15-challenges.json#L13)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 批零验收，逐条到期更早者从早。
- [施工](batch0-cards.json#L149) 1=2,3,4,5、2=1。[点名](batch0-cards.json#L144) 1 `release_needs_a_gate_on_this_commit`、2 `one_system_missing_is_named`、3 `nine_steps_or_no_tag`、4 `a_result_edited_by_hand_is_named`、5 `full_batch_on_this_commit_passes`。
- —。红 `python3 -I tools/tests/test_checks.py`。绿 同命令。
