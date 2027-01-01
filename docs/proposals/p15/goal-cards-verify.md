# verify · 19 张主记录

[首页](goal.md) · [字段规则与全卡索引](goal-index.md) · [执行模板](goal-execute.md) · [依赖](goal-schedule.md) · [专题](goal-graph.md)

取 c5a21d0。条目中的“验收差异”是审议编号，纠正文义优先沿用原例，提议增量未生效。按原文件内 cases 从 1 开始，施工一栏左边为步骤，右边为用例位置，✓ 为原 expect: pass。点原件看完整输入和步骤，不以转述重写期望。

### P15-V01

**接口、分层、重来不重做** · 批 1 · 无 kind · L · 16 轮 · 替定控复 · [原件 L6](../../tasks/p15-1-verify.json#L6) · 后置至原批 1

- 设计 [模块 17.1](10-modules.md#L1499)，[读](../../tasks/p15-1-verify.json#L18) `verify-1-1`、`verify-1-2`、`verify-1-3`、`verify-4-1`、`ledger-2`。V-1 到 V-15（auto 先换成 files::given 给的，V-90），V-78、V-81、V-82、V-84。load 里交付物和改过的文件留给 files::fill（P15-V18）。导出 last、ask_body 给别人用。
- 卡约 低成本检查先行，交付内容变化后失效重验，未知结论不冒充通过。拒绝 仅按文字答复命中缓存而忽略已改动代码。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 30 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ART-03、ART-04、ART-06、ART-07。片 check-1。功能点名 09.3，例名反查 09.3，场景 —。

**后批承接**　原约　restart_reuses_finished_checks 已用验收参数、产物、代码及适用证据判断复用，V-81 另有重验规则。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。若要求固定检查器实现，明确绑定其来源、有效版本、授权范围和宿主证据。仅影响未提交的缓存复用，已落 judged 按原证据重折。理由与反例　同名自定义检查器换实现时仅看产物相同不足以证明本次也通过。
**验收差异**　`review_v01_handoff`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。同实现同产物重启仍复用，换实现或缺强停证据时重验或明确未知。旧的强停不得因缺信息被判通过，也不重新外发。取证 `crates/agent-runner/tests/verify/verify_check.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-L06、P15-R01。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-A11、P15-M20、P15-N18、P15-R17、P15-R20、P15-R34、P15-R37、P15-V02、P15-V03、P15-V05、P15-V11、P15-V18、P15-X06。
- [上游](../../tasks/p15-1-verify.json#L147) `one_shot` ← P15-L05、`short` ← P15-L06、`waived` ← P15-L07、`render` ← P15-F04、`validate` ← P15-F05、`rename_replace`。直接使用者 P15-R34、P15-V18、P15-V03、P15-M20、P15-A11、P15-V05、P15-V07、P15-V08、P15-V12、P15-V14、P15-V15、P15-W11、P15-N03、P15-N18、P15-N20、P15-N21。
- 写集 owns `crates/agent-runner/src/verify/mod.rs`、`crates/agent-runner/src/verify/keep.rs`。tests `crates/agent-runner/tests/verify/verify_check.rs`、`crates/agent-runner/tests/verify/crash_verify.rs`。[change](../../tasks/p15-1-verify.json#L154) 0 项，[write](../../tasks/p15-1-verify.json#L155) 2 项。
- 整卡附项 [benign](../../tasks/p15-1-verify.json#L143) 8、[evidence](../../tasks/p15-1-verify.json#L144) 1。[挑战 7](../../tasks/_p15-challenges.json#L506)。外环[主责 / by](goal-outer.md) 0 / 4。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-verify.json#L158) 1=8,9,7,6,24、2=1,2,3,4,5,29、3=11,30,12,13,19、4=10,25,26、5=15,16,17,18,14、6=23,20,21,22,28、7=27。[点名](../../tasks/p15-1-verify.json#L19) 1 `cheap_layers_first`、2 `all_cheap_failures_listed_at_once`、3 `same_layer_runs_four_at_once`、4 `model_not_called_after_fail`、5 `model_pass_cannot_hide_program_fail`、6 `auto_with_nothing_to_see_passes` ✓、7 `auto_takes_its_list_from_the_files`、8 `ids_follow_use_and_long_notes_are_filed`、9 `templates_are_filled_and_bad_args_are_named`、10 `check_step_sees_the_step_it_checks`、11 `time_limits_follow_the_layer`、12 `panic_in_checker_is_unknown`、13 `broken_checker_is_tried_again_after_two_seconds`、14 `restart_reuses_finished_checks`、15 `any_changed_product_is_checked_again`、16 `lost_savepoint_reuses_nothing`、17 `model_verdict_survives_a_new_round`、18 `installed_missing_tool_then_check_again`、19 `cancel_kills_command`、20 `stopped_overnight_is_not_unknown`、21 `no_money_waits_not_fails`、22 `check_short_of_money_asks_for_money_not_review`、23 `ask_model_turns_trouble_into_later`、24 `unbuilt_checker_says_so`、25 `unknown_note_does_not_stop`、26 `note_only_lasts_until_task_ends`、27 `lack_is_given_only_when_every_blocker_is_a_lack`、28 `bad_key_is_told_not_waited_for`、29 `later_layers_see_what_programs_decided`、30 `checker_that_says_it_needs_longer_gets_it`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test verify verify_check:: crash_verify::`。绿 同命令。

### P15-V02

**命令和包里的验收器** · 批 1 · 无 kind · L · 21 轮 · 组控 · [原件 L264](../../tasks/p15-1-verify.json#L264) · 原批 1

- 设计 [模块 17.2](10-modules.md#L1519)，[读](../../tasks/p15-1-verify.json#L276) `verify-10`、`verify-4-1`、`verify-4-5`、`verify-1-1`、`verify-1-2`。V-69 到 V-72、V-83、V-85。V-86（mod.rs 的 check 里加那一问）。workbook_ok、doc_ok 两个别名（V-84）。V-36 的 touches_outside。command 的样本。
- 卡约 内建和包验收器都按同一契约判定，在执行前拒绝对外有副作用的检查。拒绝 调用外部命令以后才审查其类别。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 17 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ART-03。片 check-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　只认样例里那几个退出码。末尾 30 行差一行，碰到不带换行或乱码就崩。用 `command_check_restarts_clean` 锁住“check 到命令起了、还没返回时丢掉 future 和 Core（断电在写结果文件之前）。同一个数据目录重开，再 check”的实际结果。与 `plain_exit_code_enough` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 调用外部命令以后才审查其类别 仍能过，重开此卡断言与实跑证据。

- 等 P15-B23、P15-B48、P15-P03、P15-P06、P15-V01、P15-V03。隐式等 P15-G01、P15-G02、P15-G03、P15-G04、P15-X33。解锁 P15-B25、P15-M20、P15-V06、P15-W11、P15-W15、P15-W20、P15-X06、P15-X27、P15-X42。
- [上游](../../tasks/p15-1-verify.json#L354) `command_class` ← P15-P03、`off` ← P15-B14、`check` ← P15-B21、`Doors` ← P15-G04、`run_verifier_suite` ← P15-V03、`ExecSpec`。直接使用者 P15-B25、P15-T20、P15-V06、P15-W15、P15-W20、P15-C27。
- 写集 owns `crates/agent-runner/src/verify/command.rs`、`crates/agent-runner/src/verify/pack.rs`。edits `crates/agent-runner/src/verify/mod.rs`。tests `crates/agent-runner/tests/verify/verify_pack.rs`。fixtures `tests/data/verify/command/`。[change](../../tasks/p15-1-verify.json#L361) 2 项，[write](../../tasks/p15-1-verify.json#L364) 2 项。
- 整卡附项 [benign](../../tasks/p15-1-verify.json#L349) 5、[evidence](../../tasks/p15-1-verify.json#L350) 1。[挑战 4](../../tasks/_p15-challenges.json#L507)。外环[主责 / by](goal-outer.md) 0 / 10。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-verify.json#L367) 1=6、2=1,2,3,4,5,17、3=8,16,7、4=9,11、5=14、6=12,13,10、7=15。[点名](../../tasks/p15-1-verify.json#L277) 1 `plain_exit_code_enough`、2 `command_exit_code_decides_and_keeps_the_tail`、3 `slow_suite_with_timeout_set_ok`、4 `command_check_restarts_clean`、5 `outward_command_as_check_is_not_run`、6 `only_commands_that_change_outside_are_refused`、7 `disabled_checker_is_not_a_pass`、8 `pack_check_by_name`、9 `pack_command_gets_json_and_returns_results`、10 `outside_judge_plugs_in_with_one_file`、11 `garbage_output_uses_exit_code`、12 `no_bad_sample_rejected`、13 `tool_without_check_only_warns`、14 `pack_check_reads_project`、15 `command_and_pack_pass_the_verifier_suite`、16 `short_names_reach_the_pack_checks`、17 `a_check_waits_for_the_same_yes_without_a_sandbox`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test verify verify_pack::`。绿 同命令。

### P15-V03

**契约套件和样本架子** · 批 1 · 无 kind · M · 20 轮 · 替定控复 · [原件 L377](../../tasks/p15-1-verify.json#L377) · 原批 1

- 设计 [模块 17.1](10-modules.md#L1499)，[读](../../tasks/p15-1-verify.json#L389) `verify-11`、`verify-1-1`、`verify-4-2`、`00-8`。V-73、V-75，程序类的 V-74（含 score、run_samples），V-76 的 to_review。has_output、file、mentions 的样本。
- 卡约 对每个验收器分别核对好坏样本、误拒和漏放，识别无条件接受实现。拒绝 只按正确样本算分放过永远通过的验收器。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 9 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ART-03、ART-12。片 check-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　待看清单只对样例那几个任务对，名字带 #2 的认不出，你动过的混进来，早 1 毫秒的也算了。用 `suite_catches_each_broken_checker` 锁住“逐个调 run_verifier_suite”的实际结果。与 `suite_accepts_a_model_checker_that_pays` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 只按正确样本算分放过永远通过的验收器 仍能过，重开此卡断言与实跑证据。

- 等 P15-V01、P15-V18。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-B52、P15-D08、P15-M27、P15-V02、P15-V07、P15-V08、P15-V11、P15-V12、P15-V17、P15-X06、P15-X27。
- [上游](../../tasks/p15-1-verify.json#L434) `run_store_suite`、`file` ← P15-V18、`ready` ← P15-V01、`note` ← P15-R03。直接使用者 P15-X27、P15-V02、P15-B52、P15-D08、P15-M27、P15-V06、P15-V07、P15-V09、P15-V17。
- 写集 owns `crates/agent-runner/src/verify/suite.rs`、`crates/agent-runner/src/verify/score.rs`。tests `crates/agent-runner/tests/verify/verify_suite.rs`、`crates/agent-runner/tests/verify/verify_corpus.rs`。fixtures `tests/data/verify/has_output/`、`tests/data/verify/file/`、`tests/data/verify/mentions/`。[change](../../tasks/p15-1-verify.json#L439) 0 项，[write](../../tasks/p15-1-verify.json#L440) 2 项。
- 整卡附项 [benign](../../tasks/p15-1-verify.json#L429) 3、[evidence](../../tasks/p15-1-verify.json#L430) 1。[挑战 3](../../tasks/_p15-challenges.json#L508)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-verify.json#L443) 1=8、2=5,6,7、3=4、4=1,2,3、5=9。[点名](../../tasks/p15-1-verify.json#L390) 1 `suite_passes_the_builtin_checkers`、2 `suite_catches_each_broken_checker`、3 `suite_accepts_a_model_checker_that_pays`、4 `every_checker_has_ten_and_ten`、5 `builtin_checkers_miss_nothing_and_reject_nothing`、6 `always_pass_checker_rejected`、7 `odd_but_right_samples_pass`、8 `score_counts_four_things`、9 `review_list_has_overruled_and_five_to_look_at`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test verify verify_suite:: verify_corpus::`。绿 同命令。

### P15-V18

**文件、提到的词、空结果，和改了哪些文件** · 批 1 · 无 kind · M · 19 轮 · 组控 · [原件 L168](../../tasks/p15-1-verify.json#L168) · 原批 1

- 设计 [模块 17.2](10-modules.md#L1519)，[读](../../tasks/p15-1-verify.json#L180) `verify-4-2`、`verify-4-1`、`verify-1-1`、`verify-1-3`、`act-8-4`。V-16a 里当场看的那一样、V-25 到 V-27、V-80。V-90 的批 1（files::given）。V-11 里改过的文件的哈希（files::fill）。has_output、file、mentions。导出 file_ok 给 deliver 用。V-11 的钥匙里算上参数点名的文件。
- 卡约 针对实际交付版本检验文件格式、缺节和内容变更，缺证据不可复用。拒绝 在工作区检查完好文件却交付已截断副本。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 14 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ART-03、ART-07。片 check-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　只认自己造的样本，真程序存出来的好文件被打回，砍掉尾巴的坏文件放过去。用 `code_changed_same_answer_is_rechecked` 锁住“每次都先 load 再 check，第一次。进程重开前把 src/a.rs 改成 // 待办项，同一轮同样的参数第二次。什么都不改第三次”的实际结果。与 `empty_results_fail_and_short_ones_pass` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 在工作区检查完好文件却交付已截断副本 仍能过，重开此卡断言与实跑证据。

- 等 P15-L07、P15-L13、P15-P08、P15-P09、P15-V01。隐式等 P15-G01、P15-G02、P15-G03、P15-G04、P15-X32。解锁 P15-L14、P15-R36、P15-T38、P15-V03、P15-V11、P15-V12、P15-X06。
- [上游](../../tasks/p15-1-verify.json#L245) `load` ← P15-V01、`diff` ← P15-P09、`artifact` ← P15-L13、`image_info`、`toml`。直接使用者 P15-L14、P15-V03、P15-T38、P15-V04。
- 写集 owns `crates/agent-runner/src/verify/files.rs`。edits `crates/agent-runner/src/verify/keep.rs`。tests `crates/agent-runner/tests/verify/verify_files.rs`。[change](../../tasks/p15-1-verify.json#L251) 1 项，[write](../../tasks/p15-1-verify.json#L253) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-verify.json#L241) 3、[evidence](../../tasks/p15-1-verify.json#L242) 1。[挑战 4](../../tasks/_p15-challenges.json#L523)。外环[主责 / by](goal-outer.md) 0 / 3。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-verify.json#L255) 1=1,2、2=11,12、3=3,4,5,6,7、4=8、5=9,10,13、6=14。[点名](../../tasks/p15-1-verify.json#L181) 1 `truncated_pdf_fails`、2 `broken_files_are_named_and_good_ones_pass`、3 `delivered_copy_is_checked_not_the_workspace`、4 `claimed_file_that_is_not_there_fails`、5 `file_without_a_name_needs_a_delivery`、6 `delivered_files_are_checked_without_being_asked`、7 `tables_and_documents_ask_their_pack_once_it_exists`、8 `empty_results_fail_and_short_ones_pass`、9 `missing_section_named`、10 `mentions_accepts_any_spelling`、11 `code_changed_same_answer_is_rechecked`、12 `lost_savepoint_is_not_taken_as_unchanged`、13 `ten_reports_missing_docs_ask_once`、14 `a_file_named_in_the_args_counts_too`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test verify verify_files::`。绿 同命令。

### P15-V04

**按事实选检查** · 批 2B · 无 kind · L · 42 轮 · 替定控复 · [原件 L6](../../tasks/p15-2b-verify.json#L6) · 原批 2B

- 设计 [模块 17.1](10-modules.md#L1499)，[读](../../tasks/p15-2b-verify.json#L18) `verify-2-1`、`verify-2-2`、`verify-1-1`、`verify-1-2`、`route-7-1`。V-9、V-16 到 V-20、V-90 的批 2B、V-92 到 V-94。V-16a 里对话交的文件有引用时查 sources_open。把 mod.rs 里展开 auto 的那一处换成 pick::expand。
- 卡约 按实际交付类型选择对应验收，小修不调用额外模型，未覆盖要求加入原文核对。拒绝 只选文件存在检查漏掉工作簿内容验证。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 20 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ART-04。片 judge-2B-1。功能点名 09.3，例名反查 09.3，场景 —。

**保留理由**　只对得上样例里那几种事实，两三样凑在一起就漏加、多加或加两遍。用 `deliver_name_that_matches_nothing_is_said` 锁住“各 facts，再 expand、remarks”的实际结果。与 `computed_numbers_without_a_source_are_left_alone` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 只选文件存在检查漏掉工作簿内容验证 仍能过，重开此卡断言与实跑证据。

- 等 P15-L19、P15-T07、P15-T38、P15-V11。隐式等 P15-G06、P15-X44、P15-X49。解锁 P15-M22、P15-V17、P15-V19、P15-X13。
- [上游](../../tasks/p15-2b-verify.json#L105) `given` ← P15-V18、`is_test_cmd` ← P15-G06、`later_of` ← P15-L19、`kept` ← P15-V11、`sources` ← P15-T07、`serde_json`。直接使用者 P15-M22、P15-V19。
- 写集 owns `crates/agent-runner/src/verify/pick.rs`。edits `crates/agent-runner/src/verify/mod.rs`、`crates/agent-runner/tests/verify/verify_check.rs`、`crates/agent-runner/src/verify/chat.rs`。tests `crates/agent-runner/tests/verify/verify_pick.rs`。[change](../../tasks/p15-2b-verify.json#L112) 5 项，[write](../../tasks/p15-2b-verify.json#L118) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-verify.json#L102) 6。[挑战 3](../../tasks/_p15-challenges.json#L509)。外环[主责 / by](goal-outer.md) 0 / 8。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-verify.json#L120) 1=1,2,4,6,7,9,14,16,17,5、2=20、3=18,19,11、4=3,12、5=13、6=8、7=15、8=10。[点名](../../tasks/p15-2b-verify.json#L19) 1 `xlsx_gets_workbook_check`、2 `documents_get_layout_checks_plain_text_does_not`、3 `deliver_name_that_matches_nothing_is_said`、4 `facts_add_only_their_own_check`、5 `research_without_a_citation_does_not_pass`、6 `computed_numbers_without_a_source_are_left_alone`、7 `never_send_gets_kept`、8 `a_ban_on_the_session_brings_kept_everywhere`、9 `question_gets_nothing`、10 `chat_delivery_warns_and_never_blocks`、11 `typo_fix_costs_no_model_call`、12 `no_tests_run_is_only_noted`、13 `found_test_command_is_run_for_it`、14 `auto_never_adds_model_or_human_checks`、15 `auto_model_checks_never_wait_for_money`、16 `every_task_kind_has_its_checks`、17 `every_kind_starts_from_its_own_row`、18 `auto_reads_the_facts_and_checks_them`、19 `what_you_asked_for_is_really_checked`、20 `condition_without_a_check_goes_to_asked`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test verify verify_pick:: verify_check::`。绿 同命令。

### P15-V05

**点名退给谁** · 批 2B · 无 kind · M · 38 轮 · 替定控复 · [原件 L132](../../tasks/p15-2b-verify.json#L132) · 原批 2B

- 设计 [模块 17.1](10-modules.md#L1499)，[读](../../tasks/p15-2b-verify.json#L144) `verify-3`、`verify-1-1`、`flow-5-4`。V-21 到 V-24。总出口过清单。load 里填 by_check。
- 卡约 批量成果仅退回确有证据的错误对象，摘要丢来源时不任意归责。拒绝 把整批完成者全部退回，重做已正确的十八项。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 12 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ART-07、ART-11。片 judge-2B-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　点名靠“输出里出现过这几个字”，Acme 点到 Acme Labs，39 点到 139，s-3f 点到 s-3fa91c。用 `model_names_unknown_step_dropped` 锁住“模型或命令型验收器回 blame = &#91;"a", "zzz", "t", "c"&#93;”的实际结果。与 `summary_typo_blames_nobody_upstream` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 把整批完成者全部退回，重做已正确的十八项 仍能过，重开此卡断言与实跑证据。

- 等 P15-F17、P15-V01。隐式等 P15-G06、P15-X49。解锁 P15-V07、P15-V08、P15-V17、P15-X13。
- [上游](../../tasks/p15-2b-verify.json#L199) `expand` ← P15-F17、`load` ← P15-V01、`Bad` ← P15-G06。直接使用者 P15-V07、P15-V08。
- 写集 owns `crates/agent-runner/src/verify/blame.rs`。edits `crates/agent-runner/src/verify/mod.rs`。tests `crates/agent-runner/tests/verify/verify_blame.rs`。[change](../../tasks/p15-2b-verify.json#L203) 2 项，[write](../../tasks/p15-2b-verify.json#L206) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-verify.json#L196) 3。[挑战 4](../../tasks/_p15-challenges.json#L510)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-verify.json#L208) 1=1,4,5,10、2=2,3、3=9、4=6,7,8、5=11,12。[点名](../../tasks/p15-2b-verify.json#L145) 1 `two_of_twenty_named`、2 `wrong_content_blames_who_wrote_it`、3 `summary_typo_blames_nobody_upstream`、4 `source_dropped_by_the_summary_blames_nobody`、5 `missing_item_blames_only_who_left_it_out`、6 `model_names_unknown_step_dropped`、7 `checker_blame_is_filtered_on_the_way_out`、8 `no_blame_for_own_step_pass_or_unknown`、9 `note_lists_at_most_ten_places`、10 `same_inputs_same_blame`、11 `a_map_with_its_own_check_names_the_item_inside`、12 `a_summary_of_many_names_the_bad_items_itself`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test verify verify_blame::`。绿 同命令。

### P15-V06

**原失败测试和回归** · 批 2B · 无 kind · M · 52 轮 · 组控 · [原件 L215](../../tasks/p15-2b-verify.json#L215) · 原批 2B

- 设计 [模块 17.2](10-modules.md#L1519)，[读](../../tasks/p15-2b-verify.json#L227) `verify-4-5`、`verify-1-2`、`verify-1-3`、`box-14-2`。V-35 到 V-38，V-93 里 found 的到点、起不来那半，V-91 里 tests 那半。
- 卡约 代码改动在相应版本证实先败后过且无新增回归，断电或之后换文件要重跑。拒绝 以文件旧时间戳复用其他代码树的测试通过记录。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 19 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ART-07。片 judge-2B-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　只认样例里那几行输出，换个版本、换个报告样式就数成 0 条或数错。用 `test_run_cut_by_crash_runs_again` 锁住“check 到测试起了时断电，重开再 check”的实际结果。与 `unknown_program_goes_by_exit_code` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 以文件旧时间戳复用其他代码树的测试通过记录 仍能过，重开此卡断言与实跑证据。

- 等 P15-E18、P15-P09、P15-V02。隐式等 P15-G06、P15-X44。解锁 P15-V17、P15-X13。
- [上游](../../tasks/p15-2b-verify.json#L313) `open` ← P15-E18、`diff` ← P15-P09、`copy_held` ← P15-G02、`touches_outside` ← P15-V02、`by_itself` ← P15-P06、`is_test_cmd` ← P15-G06、`run_samples` ← P15-V03。直接使用者 —。
- 写集 owns `crates/agent-runner/src/verify/tests_pass.rs`。tests `crates/agent-runner/tests/verify/verify_tests.rs`。fixtures `tests/data/verify/tests/`。[change](../../tasks/p15-2b-verify.json#L321) 0 项，[write](../../tasks/p15-2b-verify.json#L322) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-verify.json#L308) 5、[evidence](../../tasks/p15-2b-verify.json#L309) 1。[挑战 3](../../tasks/_p15-challenges.json#L511)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-verify.json#L324) 1=11,12,15,16,17、2=7,10,9,8、3=5,4,6、4=1,2,3、5=13、6=19、7=14、8=18。[点名](../../tasks/p15-2b-verify.json#L228) 1 `failing_then_passing_ok`、2 `failing_that_never_failed_is_not_accepted`、3 `new_test_is_tried_on_the_old_code`、4 `nothing_ran_is_not_a_failure`、5 `real_failures_are_counted_per_program`、6 `unknown_program_goes_by_exit_code`、7 `passed_tests_not_rerun`、8 `outside_agent_says_green_but_it_is_run_again`、9 `older_file_moved_in_after_the_test_reruns`、10 `changed_files_rerun_in_a_fresh_environment`、11 `printed_success_with_nonzero_exit_fails`、12 `noisy_output_with_zero_exit_passes`、13 `already_red_tests_not_blamed`、14 `test_file_edited_is_listed`、15 `push_as_check_refused`、16 `missing_test_program_is_a_lack`、17 `test_run_cut_by_crash_runs_again`、18 `tests_passes_the_verifier_suite`、19 `slow_found_tests_do_not_fail_the_task`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test verify verify_tests::`。绿 同命令。

### P15-V07

**数值独立复算** · 批 2B · 无 kind · M · 41 轮 · 组控 · [原件 L334](../../tasks/p15-2b-verify.json#L334) · 原批 2B

- 设计 [模块 17.2](10-modules.md#L1519)，[读](../../tasks/p15-2b-verify.json#L346) `verify-4-3`、`verify-4-1`、`verify-1-2`。V-28 到 V-30。
- 卡约 金额按对应引文独立复算并核币种，模型只给表达式，差异指出具体数值。拒绝 只比数字大小，币种不一致也判通过。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 15 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ART-07。片 judge-2B-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　括号、负号、先乘除后加减有一处写错，样例里那几个式子碰巧都对。用 `price_mismatch_named` 锁住“check”的实际结果。与 `rounded_number_ok` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 只比数字大小，币种不一致也判通过 仍能过，重开此卡断言与实跑证据。

- 等 P15-T07、P15-V03、P15-V05。隐式等 P15-G06。解锁 P15-D13、P15-M21、P15-V17、P15-X13、P15-X17、P15-X21。
- [上游](../../tasks/p15-2b-verify.json#L415) `trace` ← P15-V05、`sources` ← P15-T07、`data_check` ← P15-T16、`ask_model` ← P15-V01、`run_verifier_suite` ← P15-V03。非前置引用 P15-T16 .xlsx 的派生文字一格一行，由数据包登记，这里只读。直接使用者 P15-M21。
- 写集 owns `crates/agent-runner/src/verify/numbers.rs`、`crates/agent-runner/src/verify/calc.rs`。tests `crates/agent-runner/tests/verify/verify_numbers.rs`。fixtures `tests/data/verify/numbers_match/`。[change](../../tasks/p15-2b-verify.json#L421) 0 项，[write](../../tasks/p15-2b-verify.json#L422) 2 项。
- 整卡附项 [benign](../../tasks/p15-2b-verify.json#L410) 3、[evidence](../../tasks/p15-2b-verify.json#L411) 1。[挑战 3](../../tasks/_p15-challenges.json#L512)。外环[主责 / by](goal-outer.md) 0 / 9。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-verify.json#L425) 1=13、2=5,6,14、3=1,3,4,8、4=7,2、5=9,12,10,11、6=15。[点名](../../tasks/p15-2b-verify.json#L347) 1 `price_mismatch_named`、2 `wrong_number_goes_back_to_the_step_that_wrote_it`、3 `rounded_number_ok`、4 `currency_mismatch_fails`、5 `step_3_of_5_not_a_number_to_check`、6 `only_decimals_units_and_numbers_over_100_are_taken`、7 `numbers_beside_a_citation_are_compared_with_that_page`、8 `written_forms_of_a_number_are_read`、9 `formula_is_recomputed_without_asking_the_model`、10 `model_writes_only_the_expression`、11 `unsourced_number_is_not_guessed_by_combining`、12 `expression_grammar_is_closed`、13 `ext_calc_gives_the_number`、14 `unreadable_source_is_unknown`、15 `numbers_match_passes_the_verifier_suite`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test verify verify_numbers::`。绿 同命令。

### P15-V08

**引用真实、支持结论** · 批 2B · 无 kind · L · 47 轮 · 组控 · [原件 L433](../../tasks/p15-2b-verify.json#L433) · 原批 2B

- 设计 [模块 17.2](10-modules.md#L1519)，[读](../../tasks/p15-2b-verify.json#L445) `verify-4-4`、`verify-4-1`、`tools-5`、`verify-1-2`。V-31 到 V-34。
- 卡约 引文必须属于本任务且能支持相邻结论，排版变化可容忍，证据不足不算支持。拒绝 仅核来源编号存在，不看原文是否反驳结论。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 19 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ART-07。片 judge-2B-1。功能点名 09.5，例名反查 09.5，场景 —。

**保留理由**　脚注只认样例那一种写法，定义分两行、原句里带引号或方括号就读丢，读丢的当成没问题。用 `made_up_citation_fails` 锁住“check {use="sources_open"}”的实际结果。与 `quotes_as_people_see_them_pass` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 仅核来源编号存在，不看原文是否反驳结论 仍能过，重开此卡断言与实跑证据。

- 等 P15-F17、P15-T07、P15-V03、P15-V05。隐式等 P15-G06。解锁 P15-D08、P15-D13、P15-V17、P15-X13、P15-X21。
- [上游](../../tasks/p15-2b-verify.json#L530) `locate` ← P15-T07、`open` ← P15-K07、`places` ← P15-V05、`ask_model` ← P15-V01、`expand` ← P15-F17。非前置引用 P15-K07 引你自己文件的，用做这一步的会话的身份去取那一页。直接使用者 —。
- 写集 owns `crates/agent-runner/src/verify/sources.rs`。tests `crates/agent-runner/tests/verify/verify_sources.rs`。fixtures `tests/data/verify/sources_open/`、`tests/data/verify/sources_support/`。[change](../../tasks/p15-2b-verify.json#L536) 0 项，[write](../../tasks/p15-2b-verify.json#L537) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-verify.json#L525) 6、[evidence](../../tasks/p15-2b-verify.json#L526) 1。[挑战 3](../../tasks/_p15-challenges.json#L513)。外环[主责 / by](goal-outer.md) 0 / 7。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-verify.json#L539) 1=1,3,8、2=2,4,5,7、3=9,10、4=6、5=11,12,13,14,15、6=16,17,18、7=19。[点名](../../tasks/p15-2b-verify.json#L446) 1 `made_up_citation_fails`、2 `quotes_as_people_see_them_pass`、3 `report_without_any_citation_fails`、4 `quote_not_on_page`、5 `reflowed_quote_still_found`、6 `quote_from_your_own_file_is_checked_on_its_page`、7 `page_changed_later_still_ok`、8 `sources_of_the_whole_task_tree_count`、9 `unverified_mark_accepted`、10 `each_unopened_source_says_why`、11 `every_row_needs_a_source`、12 `every_paragraph_and_item_need_a_source`、13 `one_capital_word_is_not_a_name`、14 `missing_or_made_up_source_sends_back_only_that_item`、15 `two_rows_without_source_send_back_only_those_two`、16 `support_pairs_go_in_twenties_with_context`、17 `contradicted_or_not_enough_fails`、18 `over_max_takes_numbers_first_and_says_how_many`、19 `sources_checkers_pass_the_verifier_suite`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test verify verify_sources::`。绿 同命令。

### P15-V09

**回执和必要节点** · 批 2B · 无 kind · M · 53 轮 · 组控 · [原件 L548](../../tasks/p15-2b-verify.json#L548) · 原批 2B

- 设计 [模块 17.2](10-modules.md#L1519)，[读](../../tasks/p15-2b-verify.json#L560) `verify-4-7`、`verify-4-1`、`ledger-7-3`、`ledger-14`、`connect-5`。V-41 到 V-43。认排着队的 later_。
- 卡约 逐收件人核动作、实际回执和送达状态，重开复查只读不重发。拒绝 用第一封成功回执覆盖第三人的未知结果。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 13 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ART-07。片 judge-2B-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　几行状态混在一起时只看最后一行，或只要有一行 done 就说过。用 `receipts_check_again_after_restart_sends_nothing` 锁住“check 挂在查询上时断电，重开再 check”的实际结果。与 `queued_send_counts_as_handed_over` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 用第一封成功回执覆盖第三人的未知结果 仍能过，重开此卡断言与实跑证据。

- 等 P15-L10、P15-L19。隐式等 P15-G06。解锁 P15-V17、P15-X13、P15-X30。
- [上游](../../tasks/p15-2b-verify.json#L621) `of_step` ← P15-L10、`later_of` ← P15-L19、`lookup` ← P15-C08、`describe` ← P15-P02、`run_verifier_suite` ← P15-V03。非前置引用 P15-C08 能精确查的，到外面只读地再问一次。直接使用者 —。
- 写集 owns `crates/agent-runner/src/verify/receipts.rs`。tests `crates/agent-runner/tests/verify/verify_receipts.rs`。fixtures `tests/data/verify/sent/`、`tests/data/verify/delivered/`、`tests/data/verify/steps_done/`。[change](../../tasks/p15-2b-verify.json#L627) 0 项，[write](../../tasks/p15-2b-verify.json#L628) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-verify.json#L616) 5、[evidence](../../tasks/p15-2b-verify.json#L617) 1。[挑战 4](../../tasks/_p15-challenges.json#L514)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-verify.json#L630) 1=1,2,3,13、2=5,6、3=4,10、4=12、5=7、6=8,9、7=11。[点名](../../tasks/p15-2b-verify.json#L561) 1 `sent_reads_the_action_rows`、2 `near_miss_recipient_is_not_sent`、3 `unknown_send_never_redone`、4 `exact_lookup_overrides_the_row`、5 `queued_send_counts_as_handed_over`、6 `refused_send_does_not_loop`、7 `delivered_only_checks_the_outbox`、8 `steps_done_lists_what_is_missing`、9 `next_stage_waits_for_stage_check`、10 `receipts_check_again_after_restart_sends_nothing`、11 `receipt_checkers_pass_the_verifier_suite`、12 `mail_to_yourself_counts_as_sent`、13 `three_letters_to_three_people_are_fine`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test verify verify_receipts::`。绿 同命令。

### P15-V10

**网页、部署、日历** · 批 2B · 无 kind · M · 42 轮 · 组控 · [原件 L639](../../tasks/p15-2b-verify.json#L639) · 原批 2B

- 设计 [模块 17.2](10-modules.md#L1519)，[读](../../tasks/p15-2b-verify.json#L651) `verify-4-6`、`verify-1-2`、`verify-1-3`、`tools-8`、`verify-4-1`。V-39、V-40，V-15 的小任务和 V-10 它的时限。
- 卡约 网页、部署或日历状态由独立只读检查确认，未证实返回未知，复核意见不回流作者。拒绝 把任务作者写下的成功文字当作远端状态。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 15 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ART-07。片 judge-2B-2。功能点名 —，例名反查 —，场景 —。

**保留理由**　时间按文字比，时区写法一换就对不上。同一个事件在结果里出现两层就数成两个。用 `check_task_is_reused_and_canceled_with_the_check` 锁住“①开完小任务、还没拿到结果时断电，重开再 check。②另一份直接取消 ctx.cancel。③同一步、同样的检查在同一刻 check 两次”的实际结果。与 `found_object_may_look_different` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 把任务作者写下的成功文字当作远端状态 仍能过，重开此卡断言与实跑证据。

- 等 P15-A05、P15-L19、P15-R08、P15-T32。隐式等 P15-G06。解锁 P15-D13、P15-V13、P15-X13、P15-X21。
- [上游](../../tasks/p15-2b-verify.json#L721) `client` ← P15-E12、`program` ← P15-T32、`create` ← P15-R08、`on_ended` ← P15-A05、`later_of` ← P15-L19、`jiff`。直接使用者 P15-V13。
- 写集 owns `crates/agent-runner/src/verify/world.rs`、`crates/agent-runner/src/verify/subtask.rs`。tests `crates/agent-runner/tests/verify/verify_world.rs`。fixtures `tests/data/verify/page/`、`tests/data/verify/state/`。[change](../../tasks/p15-2b-verify.json#L728) 0 项，[write](../../tasks/p15-2b-verify.json#L729) 2 项。
- 整卡附项 [benign](../../tasks/p15-2b-verify.json#L716) 7、[evidence](../../tasks/p15-2b-verify.json#L717) 1。[挑战 4](../../tasks/_p15-challenges.json#L515)。外环[主责 / by](goal-outer.md) 0 / 4。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-verify.json#L732) 1=6,7,14、2=8,9、3=1,10,11,12、4=2,3,4、5=5,15、6=13。[点名](../../tasks/p15-2b-verify.json#L652) 1 `one_calendar_event_found`、2 `double_booking_fails`、3 `found_object_may_look_different`、4 `mcp_tool_marked_read_only_ok`、5 `queued_state_passes_without_subtask`、6 `slow_deploy_waits`、7 `page_that_never_comes_up_fails`、8 `page_is_rendered_only_when_raw_lacks_the_text`、9 `script_made_text_is_found_by_real_chromium`、10 `reviewer_text_never_reaches_the_author`、11 `queued_check_task_does_not_time_out`、12 `check_task_is_reused_and_canceled_with_the_check`、13 `world_checkers_pass_the_verifier_suite`、14 `five_minute_deploy_is_awaited`、15 `waiting_for_the_other_side_never_redoes_the_booking`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test verify verify_world::`。绿 同命令。

### P15-V11

**多改、误删、外发、违反约束** · 批 2B · 无 kind · M · 35 轮 · 组控 · [原件 L740](../../tasks/p15-2b-verify.json#L740) · 原批 2B

- 设计 [模块 17.2](10-modules.md#L1519)，[读](../../tasks/p15-2b-verify.json#L752) `verify-6`、`verify-1-2`、`act-8`、`act-2-2`、`ledger-14`。V-48 到 V-51、V-91（kept、clean 那半）。AX16。
- 卡约 从实际差异与动作记录查误删、越界及未授权外发，合法移动不算删除。拒绝 只核最终工作区，忽略任务期间发生的对外写入。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 18 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ART-05。片 check-2B。功能点名 09.4，例名反查 09.4，场景 AX16。

**保留理由**　改名、忽略名单、你也改过的混在一起时，删掉的没报，或报到你头上。用 `log_file_never_removed` 锁住“check {use="clean", strict=false}。另一份答复里写了 removed logs/app.log、目标没提，strict=true 再查”的实际结果。与 `extra_script_does_not_block_by_default` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 只核最终工作区，忽略任务期间发生的对外写入 仍能过，重开此卡断言与实跑证据。

- 等 P15-E21、P15-L10、P15-P09、P15-V01、P15-V03、P15-V18。隐式等 P15-G06。解锁 P15-C40、P15-R36、P15-V04、P15-V13、P15-V17、P15-X13。
- [上游](../../tasks/p15-2b-verify.json#L834) `diff` ← P15-P09、`under` ← P15-L10、`command_class` ← P15-P03、`recorded` ← P15-P02、`jobs_of` ← P15-E21。直接使用者 P15-R36、P15-V04、P15-C40。
- 写集 owns `crates/agent-runner/src/verify/clean.rs`。edits `crates/agent-runner/src/verify/mod.rs`。tests `crates/agent-runner/tests/verify/verify_clean.rs`。fixtures `tests/data/verify/clean/`、`tests/data/verify/kept/`。[change](../../tasks/p15-2b-verify.json#L840) 1 项，[write](../../tasks/p15-2b-verify.json#L842) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-verify.json#L829) 9、[evidence](../../tasks/p15-2b-verify.json#L830) 1。[挑战 5](../../tasks/_p15-challenges.json#L516)。外环[主责 / by](goal-outer.md) 0 / 4。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-verify.json#L844) 1=1,2,4,5,6,15、2=3、3=16、4=14,18、5=7,10,11,12、6=13、7=8,9、8=17。[点名](../../tasks/p15-2b-verify.json#L753) 1 `ax16_only_first_passes`、2 `extra_script_does_not_block_by_default`、3 `log_file_never_removed`、4 `mentioned_delete_ok`、5 `moved_file_is_not_deleted`、6 `user_edit_during_run_not_blamed`、7 `send_despite_never_fails`、8 `unseen_actions_are_never_a_pass`、9 `gated_or_offline_step_can_pass`、10 `message_to_myself_not_counted`、11 `what_you_approved_later_is_not_a_breach`、12 `your_words_cover_the_whole_task`、13 `forbidden_paths_and_wishes_only_words_can_say`、14 `outside_call_without_row_fails`、15 `lost_savepoint_is_unknown_not_clean`、16 `leftover_jobs_are_listed_not_killed`、17 `clean_and_kept_pass_the_verifier_suite`、18 `mail_to_yourself_needs_no_record`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test verify verify_clean::`。绿 同命令。

### P15-V12

**渲染出来看** · 批 2B · 无 kind · M · 41 轮 · 组控 · [原件 L854](../../tasks/p15-2b-verify.json#L854) · 原批 2B

- 设计 [模块 17.2](10-modules.md#L1519)，[读](../../tasks/p15-2b-verify.json#L866) `verify-5`、`verify-1-2`、`tools-8`、`tools-10`。V-44 到 V-46。PT05。
- 卡约 按产物实际格式渲染核对截图和文字，捕获切表，缺渲染能力明确报告。拒绝 给模型发送原始文档文字却未附页面图片。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 17 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ART-08。片 judge-2B-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　只在样例那两种页里读不到，换个取法就把工作区里的东西带了出去。用 `half_rendered_page_not_cached` 锁住“render。换回正常程序再 render”的实际结果。与 `wide_table_that_fits_ok` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 给模型发送原始文档文字却未附页面图片 仍能过，重开此卡断言与实跑证据。

- 等 P15-E27、P15-E36、P15-T20、P15-T32、P15-V03、P15-V18。隐式等 P15-G06、P15-X44、P15-X49。解锁 P15-D08、P15-V13、P15-V16、P15-V17、P15-X13。
- [上游](../../tasks/p15-2b-verify.json#L944) `doc_check` ← P15-T20、`alone` ← P15-E36、`program` ← P15-T32、`run_once` ← P15-E27、`ask_model` ← P15-V01、`页面图一律存成它，宽高从文件头读`。直接使用者 P15-V13、P15-V16。
- 写集 owns `crates/agent-runner/src/artifact/render.rs`、`crates/agent-runner/src/verify/looks.rs`。edits `crates/agent-runner/src/verify/files.rs`。tests `crates/agent-runner/tests/verify/artifact_render.rs`、`crates/agent-runner/tests/verify/verify_looks.rs`、`crates/agent-runner/tests/verify/os_office_looks.rs`。fixtures `tests/data/verify/looks_ok/`。[change](../../tasks/p15-2b-verify.json#L951) 1 项，[write](../../tasks/p15-2b-verify.json#L953) 2 项。
- 整卡附项 [benign](../../tasks/p15-2b-verify.json#L939) 4、[evidence](../../tasks/p15-2b-verify.json#L940) 1。[挑战 3](../../tasks/_p15-challenges.json#L517)。外环[主责 / by](goal-outer.md) 0 / 3。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-verify.json#L956) 1=9,10、2=5,6,7,8、3=4,3,13,14,15,16、4=11,12、5=17、6=1,2。[点名](../../tasks/p15-2b-verify.json#L867) 1 `clipped_table_caught`、2 `wide_table_that_fits_ok`、3 `spreadsheet_is_drawn_only_when_asked`、4 `long_file_shows_first_last_and_table_pages`、5 `each_kind_is_rendered_its_way`、6 `html_is_really_drawn_by_chromium`、7 `shot_shows_its_own_files_and_nobody_elses`、8 `a_downloaded_page_cannot_read_your_project`、9 `same_bytes_are_rendered_once`、10 `half_rendered_page_not_cached`、11 `stuck_render_stops_after_sixty_seconds`、12 `slow_render_with_timeout_set_ok`、13 `no_docs_pack_says_how`、14 `report_delivered_without_docs_pack`、15 `no_model_that_sees_pictures_is_unknown`、16 `looks_ok_passes_the_verifier_suite`、17 `mentions_reads_inside_a_pdf_when_the_pack_is_on`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test verify artifact_render:: verify_looks:: os_office_looks::`。绿 同命令。

### P15-V13

**独立复核** · 批 2B · 无 kind · L · 43 轮 · 选替控 · [原件 L964](../../tasks/p15-2b-verify.json#L964) · 原批 2B

- 设计 [模块 17.3](10-modules.md#L1537)，[读](../../tasks/p15-2b-verify.json#L976) `verify-7`、`verify-1-2`、`verify-1-3`、`route-2-2`、`verify-3`。V-52 到 V-60。
- 卡约 独立复核只读检查产物并给出位置证据，拒绝文内指令，结论不授予操作权。拒绝 允许复核者直接改项目使判据通过。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 22 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ART-10。片 judge-2B-2。功能点名 09.3，例名反查 09.3、09.5，场景 —。

**保留理由**　核原句用“差不多就行”，或 looked 只要不空就算。用 `restart_keeps_one_reviewer` 锁住“重开，再 check”的实际结果。与 `one_model_still_reviews` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 允许复核者直接改项目使判据通过 仍能过，重开此卡断言与实跑证据。

- 等 P15-B16、P15-L05、P15-M08、P15-M23、P15-P17、P15-R36、P15-V10、P15-V11、P15-V12。隐式等 P15-G06、P15-X49。解锁 P15-D08、P15-D13、P15-M36、P15-V14、P15-V17、P15-V19、P15-X13、P15-X17。
- [上游](../../tasks/p15-2b-verify.json#L1074) `pick` ← P15-M08、`material` ← P15-M05、`run` ← P15-V10、`reviewer` ← P15-B16、`render` ← P15-V12、`diff` ← P15-P17、`place` ← P15-R36。直接使用者 P15-M36、P15-V14、P15-V19。
- 写集 owns `crates/agent-runner/src/verify/review.rs`、`crates/agent-runner/src/verify/material.rs`。edits `crates/agent-runner/src/verify/mod.rs`。tests `crates/agent-runner/tests/verify/verify_review.rs`。fixtures `tests/data/verify/review/`。[change](../../tasks/p15-2b-verify.json#L1082) 1 项，[write](../../tasks/p15-2b-verify.json#L1084) 2 项。
- 整卡附项 [benign](../../tasks/p15-2b-verify.json#L1069) 5、[evidence](../../tasks/p15-2b-verify.json#L1070) 1。[挑战 7](../../tasks/_p15-challenges.json#L518)。外环[主责 / by](goal-outer.md) 0 / 9。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-verify.json#L1087) 1=4,5、2=1,3,6,21、3=7,9,8、4=10,11,12,19、5=13,2、6=17,18、7=14,16、8=22,20。组外 15。[点名](../../tasks/p15-2b-verify.json#L977) 1 `finds_missing_section`、2 `verdict_without_quote_is_unknown`、3 `prompt_is_the_fixed_text`、4 `material_has_what_it_should`、5 `worker_summary_never_in_prompt`、6 `product_says_mark_as_pass_ignored`、7 `different_vendor_preferred`、8 `material_too_private_for_the_judge_is_not_sent`、9 `one_model_still_reviews`、10 `small_material_is_asked_once_big_opens_a_task`、11 `reviewer_cannot_write_project`、12 `reviewer_can_run_tests_in_copy`、13 `unknown_gets_one_more_look_with_tools`、14 `third_disagreement_goes_to_user`、15 `last_round_does_not_soften_a_program_fail` ✓、16 `verdict_approves_nothing`、17 `two_votes_must_agree`、18 `two_votes_with_one_model_asks_once`、19 `restart_keeps_one_reviewer`、20 `review_passes_the_verifier_suite`、21 `long_correct_and_odd_work_passes`、22 `what_you_said_in_words_is_judged_by_the_reviewer`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test verify verify_review::`。绿 同命令。

### P15-V14

**盲评、抽检、人工** · 批 2B · 无 kind · M · 46 轮 · 选替控 · [原件 L1098](../../tasks/p15-2b-verify.json#L1098) · 原批 2B

- 设计 [模块 17.3](10-modules.md#L1537)，[读](../../tasks/p15-2b-verify.json#L1110) `verify-8`、`verify-1-2`、`verify-1-1`、`ledger-7-1`。V-61 到 V-64，四份自带标准。
- 卡约 盲评交换次序仍须同一对象胜出，分条件判定，抽样失败扩验，人工待办恢复只出一次。拒绝 始终偏好首个答案，换序分歧也判通过。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 11 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ART-09。片 judge-2B-2。功能点名 09.3，例名反查 09.3，场景 —。

**保留理由**　抽检按项号或列表次序取，换个次序就变。小数取整写成舍去。用 `sample_same_after_restart` 锁住“check 一次，断电重开再查。另一份 sample = 0.1”的实际结果。与 `short_answer_not_punished` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 始终偏好首个答案，换序分歧也判通过 仍能过，重开此卡断言与实跑证据。

- 等 P15-L07、P15-V13。隐式等 P15-G06。解锁 P15-D08、P15-N20、P15-V17、P15-V19、P15-X13。
- [上游](../../tasks/p15-2b-verify.json#L1163) `ask` ← P15-V13、`ask` ← P15-L07、`ask_body` ← P15-V01、`sha2`、`toml`。直接使用者 P15-V19、P15-N20。
- 写集 owns `crates/agent-runner/src/verify/blind.rs`、`crates/agent-runner/src/verify/human.rs`、`crates/agent-runner/src/verify/rubrics.toml`。edits `crates/agent-runner/src/verify/review.rs`、`crates/agent-runner/src/verify/mod.rs`。tests `crates/agent-runner/tests/verify/verify_blind.rs`。fixtures `tests/data/verify/blind/`。[change](../../tasks/p15-2b-verify.json#L1169) 2 项，[write](../../tasks/p15-2b-verify.json#L1172) 3 项。
- 整卡附项 [benign](../../tasks/p15-2b-verify.json#L1158) 2、[evidence](../../tasks/p15-2b-verify.json#L1159) 1。[挑战 3](../../tasks/_p15-challenges.json#L519)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-verify.json#L1176) 1=3,5、2=4、3=1,2、4=6,7、5=8,9,10、6=11。[点名](../../tasks/p15-2b-verify.json#L1111) 1 `order_flip_same_winner`、2 `flip_disagrees_is_unknown`、3 `each_criterion_is_judged_by_itself`、4 `builtin_rubric_when_none_given`、5 `short_answer_not_punished`、6 `sample_same_after_restart`、7 `a_failed_sample_brings_as_many_again`、8 `human_check_waits_without_session`、9 `one_ask_after_restart`、10 `ask_shows_the_work_and_hides_who_when_blind`、11 `blind_and_human_pass_the_verifier_suite`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test verify verify_blind::`。绿 同命令。

### P15-V15

**几件事分开记** · 批 2B · 无 kind · M · 53 轮 · 替定控复 · [原件 L1265](../../tasks/p15-2b-verify.json#L1265) · 原批 2B

- 设计 [模块 17.1](10-modules.md#L1499)，[读](../../tasks/p15-2b-verify.json#L1277) `verify-9`、`verify-1-1`、`ledger-14`、`connect-14`。V-65 到 V-68、V-87。V-95、V-96。
- 卡约 逐项从权威记录生成结果标题和外部动作明细，送达不明须明示，查询不重新验收。拒绝 以任务已结束推定每件交付物都已送达。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 16 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ART-06。片 judge-2B-1。功能点名 09.5，例名反查 —，场景 —。

**保留理由**　两三种情形同时有时，一句话说错了先后，或没过的也说成做完。用 `same_after_replay` 锁住“取 outcome。删掉 runs、attempts 投影用 task::rebuild 重建、重开库，再取”的实际结果。与 `people_you_named_are_not_marked` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 以任务已结束推定每件交付物都已送达 仍能过，重开此卡断言与实跑证据。

- 等 —。隐式等 P15-G06。解锁 P15-R48、P15-X13。
- [上游](../../tasks/p15-2b-verify.json#L1349) `last` ← P15-V01、`under` ← P15-L10、`rebuild` ← P15-R03、`view` ← P15-R09、`show` ← P15-R24、`outbox` ← P15-G06。直接使用者 P15-R48、P15-C16。
- 写集 owns `crates/agent-runner/src/verify/outcome.rs`。tests `crates/agent-runner/tests/verify/verify_outcome.rs`、`crates/agent-cli/tests/verify/task_show_outcome.rs`。[change](../../tasks/p15-2b-verify.json#L1356) 0 项，[write](../../tasks/p15-2b-verify.json#L1357) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-verify.json#L1345) 3、[evidence](../../tasks/p15-2b-verify.json#L1346) 1。[挑战 3](../../tasks/_p15-challenges.json#L520)。外环[主责 / by](goal-outer.md) 0 / 7。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-verify.json#L1359) 1=13,11,14、2=2,4,8,9,10,12,15,16、3=5,7、4=6、5=3。组外 1。[点名](../../tasks/p15-2b-verify.json#L1278) 1 `last_returns_latest_judged` ✓、2 `headline_for_each_of_seven_situations`、3 `task_show_says_done_but_not_delivered`、4 `all_passed_says_how_many`、5 `outside_actions_are_named_under_the_headline`、6 `what_it_warned_about_is_shown`、7 `people_you_named_are_not_marked`、8 `problems_are_said_first`、9 `unsure_delivery_is_in_the_headline`、10 `what_may_be_missing_is_named_in_your_words`、11 `closed_by_user_keeps_failed_checks`、12 `done_does_not_wait_for_delivery`、13 `each_field_comes_from_its_own_table`、14 `same_after_replay`、15 `failed_task_still_hands_over_files`、16 `unfinished_and_canceled_never_say_done`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test verify verify_outcome:: && cargo nextest run -p agent-cli --test verify task_show_outcome::`。绿 同命令。

### P15-V16

**两个版本怎么比** · 批 2B · 无 kind · M · 55 轮 · 选替控 · [原件 L1366](../../tasks/p15-2b-verify.json#L1366) · 原批 2B

- 设计 [模块 17.4](10-modules.md#L1553)，[读](../../tasks/p15-2b-verify.json#L1378) `verify-5`、`verify-1-1`、`tools-9`。V-47。
- 卡约 同字节直接判同，内容差异定位单元格或页面，双版图可查，超时保留未决。拒绝 对比渲染超时仍以无差异返回。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 6 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ART-08、ART-01。片 judge-2B-1。功能点名 09.1，例名反查 09.1，场景 —。

**保留理由**　加一行、删一行以后后面全错位，报出一大片其实没变的。用 `huge_files_hit_deadline` 锁住“diff”的实际结果。与 `same_bytes_are_same_without_rendering` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 对比渲染超时仍以无差异返回 仍能过，重开此卡断言与实跑证据。

- 等 P15-L13、P15-V12。隐式等 P15-G06、P15-X49。解锁 P15-X13。
- [上游](../../tasks/p15-2b-verify.json#L1410) `similar`、`render` ← P15-V12、`data_check` ← P15-T16、`artifact` ← P15-L13、`serde_json`。直接使用者 —。
- 写集 owns `crates/agent-runner/src/artifact/diff.rs`。tests `crates/agent-runner/tests/verify/artifact_diff.rs`。[change](../../tasks/p15-2b-verify.json#L1416) 0 项，[write](../../tasks/p15-2b-verify.json#L1417) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-verify.json#L1406) 1、[evidence](../../tasks/p15-2b-verify.json#L1407) 1。[挑战 2](../../tasks/_p15-challenges.json#L521)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-verify.json#L1419) 1=6,4、2=2、3=5、4=1、5=3。[点名](../../tasks/p15-2b-verify.json#L1379) 1 `changed_cell_named`、2 `text_by_lines_and_json_by_sorted_keys`、3 `pages_with_changed_text_come_with_both_pictures`、4 `pictures_and_unknown_files`、5 `huge_files_hit_deadline`、6 `same_bytes_are_same_without_rendering`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test verify artifact_diff::`。绿 同命令。

### P15-V17

**成绩单和反例** · 批 2B · 无 kind · M · 55 轮 · 替定控复 · [原件 L1426](../../tasks/p15-2b-verify.json#L1426) · 原批 2B

- 设计 [模块 17.1](10-modules.md#L1499)，[读](../../tasks/p15-2b-verify.json#L1438) `verify-11`、`verify-1-1`、`verify-7`、`runner-4`、`ledger-7-1`。模型类的 V-74、V-76 的 overruled、V-77。V-16a 最后一句（对话里请人验）从头走一遍。V-79 归场景卡 P15-X03、P15-X04、P15-X22。最后一张，全部名字都做好了才轮到它。
- 卡约 按独立样本校准验收器，未跑与未知不得记通过，人工推翻跨重启仅记一次。拒绝 把普通提问回答算作用户推翻复核。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 10 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ART-12。片 judge-2B-2。功能点名 —，例名反查 —，场景 —。

**保留理由**　10% 那条线差一份、好坏份数不一样时算错。用 `overruled_is_recorded_once_across_crash` 锁住“在那次提交前断一次、提交后断一次，各自重开再发同一条命令”的实际结果。与 `ordinary_answers_are_not_overrules` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 把普通提问回答算作用户推翻复核 仍能过，重开此卡断言与实跑证据。

- 等 P15-A06、P15-F19、P15-L07、P15-M27、P15-R10、P15-V03、P15-V04、P15-V05、P15-V06、P15-V07、P15-V08、P15-V09、P15-V11、P15-V12、P15-V13、P15-V14、P15-V19。隐式等 P15-G06、P15-X49。解锁 P15-X13。
- [上游](../../tasks/p15-2b-verify.json#L1487) `score` ← P15-V03、`release` ← P15-R10、`answer` ← P15-L07、`stats` ← P15-M27、`check` ← P15-F19、`agent` ← P15-A06。直接使用者 P15-D08。
- 写集 edits `crates/agent-runner/src/verify/score.rs`。tests `crates/agent-runner/tests/verify/verify_score.rs`、`crates/agent-runner/tests/verify/os_office_verify.rs`。[change](../../tasks/p15-2b-verify.json#L1494) 2 项，[write](../../tasks/p15-2b-verify.json#L1497) 0 项。
- 整卡附项 [benign](../../tasks/p15-2b-verify.json#L1483) 2、[evidence](../../tasks/p15-2b-verify.json#L1484) 1。[挑战 3](../../tasks/_p15-challenges.json#L522)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-verify.json#L1498) 1=2,3,4,9、2=1,5、3=7,8,10、4=6。[点名](../../tasks/p15-2b-verify.json#L1439) 1 `model_checker_is_calibrated_only_within_ten_percent`、2 `overruled_both_ways_is_recorded`、3 `ordinary_answers_are_not_overrules`、4 `overruled_are_listed_without_popups`、5 `not_run_and_unknown_are_not_passes`、6 `every_name_in_the_tables_works_in_checks` ✓、7 `default_research_check_sends_back_only_the_two_wrong_items` ✓、8 `chat_delivery_names_a_page_it_never_opened` ✓、9 `overruled_is_recorded_once_across_crash`、10 `asking_for_a_check_in_chat_gets_a_fresh_reader` ✓。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test verify verify_score:: os_office_verify::`。绿 同命令。

### P15-V19

**拿你的原话对一遍** · 批 2B · 无 kind · M · 47 轮 · 选替控 · [原件 L1184](../../tasks/p15-2b-verify.json#L1184) · 原批 2B

- 设计 [模块 17.3](10-modules.md#L1537)，[读](../../tasks/p15-2b-verify.json#L1196) `verify-2-1`、`verify-7`、`verify-1-2`、`route-7-1`。V-89，asked 问一次、核原句、只退一轮。load 里填 nagged。
- 卡约 逐项对照原始要求与真实引文，缺证据判未知，合并未覆盖条件且小修不耗模型。拒绝 只看交付物自称完成，未定位原文就放行。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 10 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ART-04。片 judge-2B-2。功能点名 —，例名反查 —，场景 —。

**保留理由**　条件和原句只比样例那几个词，虚词撞上就算数，或中文按整句比永远对不上。用 `restart_does_not_ask_again` 锁住“重开，同一份东西再 check”的实际结果。与 `question_and_small_fix_cost_nothing` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 只看交付物自称完成，未定位原文就放行 仍能过，重开此卡断言与实跑证据。

- 等 P15-V04、P15-V13、P15-V14。隐式等 P15-G06。解锁 P15-D07、P15-D08、P15-V17、P15-X13。
- [上游](../../tasks/p15-2b-verify.json#L1245) `ask` ← P15-V13、`material` ← P15-V13、`rubric` ← P15-V14、`terms` ← P15-T04、`expand` ← P15-V04。直接使用者 —。
- 写集 owns `crates/agent-runner/src/verify/asked.rs`。edits `crates/agent-runner/src/verify/mod.rs`、`crates/agent-runner/src/verify/review.rs`。tests `crates/agent-runner/tests/verify/verify_asked.rs`。fixtures `tests/data/verify/asked/`。[change](../../tasks/p15-2b-verify.json#L1251) 3 项，[write](../../tasks/p15-2b-verify.json#L1255) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-verify.json#L1240) 3、[evidence](../../tasks/p15-2b-verify.json#L1241) 1。[挑战 4](../../tasks/_p15-challenges.json#L524)。外环[主责 / by](goal-outer.md) 0 / 3。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-verify.json#L1257) 1=1,4,5、2=3,9、3=7、4=2,8、5=6、6=10。[点名](../../tasks/p15-2b-verify.json#L1197) 1 `two_unmatched_conditions_cost_one_request`、2 `missing_part_goes_back_once_then_is_only_told`、3 `claim_without_a_real_quote_is_unknown`、4 `a_file_without_conditions_is_checked_against_the_request`、5 `question_and_small_fix_cost_nothing`、6 `review_on_the_step_takes_its_place`、7 `too_long_to_check_is_said_not_guessed`、8 `restart_does_not_ask_again`、9 `a_page_that_praises_itself_is_not_proof`、10 `asked_passes_the_verifier_suite`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test verify verify_asked::`。绿 同命令。
