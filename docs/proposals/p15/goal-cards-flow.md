# flow · 26 张主记录

[首页](goal.md) · [字段规则与全卡索引](goal-index.md) · [执行模板](goal-execute.md) · [依赖](goal-schedule.md) · [专题](goal-graph.md)

取 c5a21d0。条目中的“验收差异”是审议编号，纠正文义优先沿用原例，提议增量未生效。按原文件内 cases 从 1 开始，施工一栏左边为步骤，右边为用例位置，✓ 为原 expect: pass。点原件看完整输入和步骤，不以转述重写期望。

### P15-F01

**参考模型** · 批 1 · tests · L · 4 轮 · 定复 · [原件 L6](../../tasks/p15-1-flow.json#L6) · 原批 1

- 设计 [模块 7.4](10-modules.md#L497)，[读](../../tasks/p15-1-flow.json#L18) `flow-12`、`flow-4`、`flow-5`、`flow-6`、`flow-8`。F-104。自查用 --selftest。
- 卡约 独立参考模型逐条处理命令并重放，核对状态、超时和等待解除。拒绝 修改被测实现后自动同步参考答案。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 11 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) GRA-04。片 graph-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　上游只照卡上九种组合归类，你取消的 canceled、at_least(2)、写了 optional 的归错了也过。用 `model_selftest_catches_a_broken_rule` 锁住“各跑一次 flow_model.py --selftest --inner（--inner = 不再跑这一条，不然自己套自己，没有完）”的实际结果。与 `model_ready_table` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 修改被测实现后自动同步参考答案 仍能过，重开此卡断言与实跑证据。

- 等 —。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-F02、P15-X06。
- [上游](../../tasks/p15-1-flow.json#L69) `Tx`、`evolve`、`flow_model` ← P15-G03、`每条命令在副本上做。模型不求快`。直接使用者 P15-F02。
- 写集 owns `model/flow_model.py`。[change](../../tasks/p15-1-flow.json#L74) 0 项，[write](../../tasks/p15-1-flow.json#L75) 1 项。
- 整卡附项 —。[挑战 4](../../tasks/_p15-challenges.json#L217)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-flow.json#L77) 1=1、2=6、3=3、4=5,4、5=7、6=2,8,11、7=9,10。[点名](../../tasks/p15-1-flow.json#L19) 1 `model_ready_table`、2 `model_command_table_answers_every_cell`、3 `model_settle_uses_first_matching_row`、4 `model_stale_base_rows`、5 `model_stale_rows`、6 `model_retry_rows`、7 `model_todo_and_next_due`、8 `model_replay_equals_live`、9 `model_selftest_catches_a_broken_rule`、10 `model_stays_small_and_plain`、11 `model_gives_up_the_wait_before_a_step_leaves`。
- —。红 `python3 -I -B model/flow_model.py --selftest`。绿 同命令。

### P15-F02

**生成向量** · 批 1 · tests · M · 5 轮 · 定复 · [原件 L86](../../tasks/p15-1-flow.json#L86) · 原批 1

- 设计 [模块 7.4](10-modules.md#L497)，[读](../../tasks/p15-1-flow.json#L98) `flow-12`、`flow-5-2`、`flow-4-2`、`flow-6-3`。F-105。改坏模型里一条规则，生成的文件要变。
- 卡约 两次生成向量逐字节相同，删去命令状态组合时明确失败。拒绝 跳过无输出组合后仍报告全表覆盖。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 7 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) RUN-02。片 graph-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　该标 1 的向量标成了 2B，批 1 的测试悄悄少跑几格，照样全绿。用 `missing_cell_fails_the_generator` 锁住“跑生成器”的实际结果。与 `two_runs_are_byte_identical` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 跳过无输出组合后仍报告全表覆盖 仍能过，重开此卡断言与实跑证据。

- 等 P15-F01。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-F07、P15-X06。
- [上游](../../tasks/p15-1-flow.json#L133) `flow_model` ← P15-F01、`bfs`、`dump_vectors_one_per_line`、`common` ← P15-G03、`自测里建临时仓库，看手改的文件会不会被列出来`。直接使用者 P15-F07、P15-F11、P15-F25、P15-F15、P15-F20。
- 写集 owns `model/gen_flow.py`、`tests/data/flow/decide.json`、`tests/data/flow/states.json`。[change](../../tasks/p15-1-flow.json#L139) 0 项，[write](../../tasks/p15-1-flow.json#L140) 3 项。
- 整卡附项 —。[挑战 3](../../tasks/_p15-challenges.json#L218)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-flow.json#L144) 1=5、2=2,3、3=1,4、4=6,7。[点名](../../tasks/p15-1-flow.json#L99) 1 `two_runs_are_byte_identical`、2 `table_has_every_cell`、3 `missing_cell_fails_the_generator`、4 `every_event_type_has_a_state`、5 `samples_are_shortest_and_small`、6 `broken_rule_changes_the_files`、7 `hand_edited_vector_is_noticed`。
- —。红 `python3 -I -B model/gen_flow.py --selftest`。绿 `python3 -I -B model/gen_flow.py --selftest && python3 -I -B model/gen_flow.py && git diff --exit-code -- crates/agent-flow/tests/data`。

### P15-F03

**编号、读图** · 批 1 · 无 kind · L · 5 轮 · 组定控 · [原件 L150](../../tasks/p15-1-flow.json#L150) · 原批 1

- 设计 [模块 7.1](10-modules.md#L447)，[读](../../tasks/p15-1-flow.json#L162) `flow-2-1`、`flow-2-2`、`00-5-2`、`flow-2-3`。F-4 到 F-11、F-107 的类型和读入、F-108 的读入。C03、C04、C05、C25、C26、C28（F-128）。读完调 check（F-4）。
- 卡约 不同提交入口读同一张图，核对隐式依赖和错误位置，接入结构检查后联合报错。拒绝 子图中的外层引用漏加依赖。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 15 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) RUN-02、GRA-03、GRA-08。片 graph-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `read_reports_all_at_once` 锁住“graph::read”的实际结果。与 `auto_need_skips_what_is_already_upstream` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 子图中的外层引用漏加依赖 仍能过，重开此卡断言与实跑证据。

- 等 P15-F04。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-F06、P15-F09、P15-W03、P15-X06。
- [上游](../../tasks/p15-1-flow.json#L229) `refs` ← P15-F04、`Path` ← P15-F04、`Graph` ← P15-G03、`check` ← P15-G03、`serde_json`、`serde`。直接使用者 P15-F06、P15-F09、P15-F25、P15-W03、P15-F20、P15-W15。
- 写集 owns `crates/agent-flow/src/graph.rs`。tests `crates/agent-flow/tests/flow/graph_read.rs`。[change](../../tasks/p15-1-flow.json#L236) 0 项，[write](../../tasks/p15-1-flow.json#L237) 1 项。
- 整卡附项 [carry](../../tasks/p15-1-flow.json#L151) 1、[benign](../../tasks/p15-1-flow.json#L226) 1。[挑战 4](../../tasks/_p15-challenges.json#L219)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-flow.json#L239) 1=1,2,14、2=3,4,5,6,7、3=11,12,13,15、4=8,9,10、5=。[点名](../../tasks/p15-1-flow.json#L163) 1 `missing_keys_get_defaults`、2 `kinds_read_with_defaults`、3 `read_reports_all_at_once`、4 `unknown_key_hint_only_when_close`、5 `nested_body_errors_say_where`、6 `wrong_type_says_expected`、7 `use_without_a_max_is_refused`、8 `auto_need_added`、9 `auto_need_skips_what_is_already_upstream`、10 `auto_need_from_body_goes_to_outer_step`、11 `check_spec_defaults`、12 `check_spec_without_use_is_reported`、13 `who_reads_one_name_or_a_list_or_a_template`、14 `same_json_from_any_author_reads_the_same`、15 `condition_needs_exactly_one_operator`。
- —。红 `cargo nextest run -p agent-flow --test flow graph_read::`。绿 同命令。

### P15-F04

**取值和条件** · 批 1 · 无 kind · M · 4 轮 · 组定控 · [原件 L246](../../tasks/p15-1-flow.json#L246) · 原批 1

- 设计 [模块 7.1](10-modules.md#L447)，[读](../../tasks/p15-1-flow.json#L258) `flow-1`、`flow-3`、`00-5-2`、`flow-4-1`。F-1 到 F-3 的路径。F-14 到 F-20。
- 卡约 用上游结果填入下游参数，核对原始类型、作用域及外来文本不再展开。拒绝 对网页里的花括号进行第二次模板替换。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 16 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) GRA-01。片 graph-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `value_with_braces_not_rendered` 锁住“render "Page: {{steps.web.output}}" 和 "{{steps.web.output}}"”的实际结果。与 `long_path_ok` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 对网页里的花括号进行第二次模板替换 仍能过，重开此卡断言与实跑证据。

- 等 —。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-F03、P15-F06、P15-F07、P15-F08、P15-F18、P15-W05、P15-X06。
- [上游](../../tasks/p15-1-flow.json#L329) `serde_json`、`Ref` ← P15-G03、`找 {{、}} 用它就够，不引模板库、不引正则`。直接使用者 P15-F03、P15-F06、P15-F07、P15-F08、P15-F09、P15-F18、P15-V01、P15-F24、P15-W02、P15-W05、P15-W23。
- 写集 owns `crates/agent-flow/src/ids.rs`、`crates/agent-flow/src/value.rs`。tests `crates/agent-flow/tests/flow/ids.rs`、`crates/agent-flow/tests/flow/value.rs`。[change](../../tasks/p15-1-flow.json#L333) 0 项，[write](../../tasks/p15-1-flow.json#L334) 2 项。
- 整卡附项 [benign](../../tasks/p15-1-flow.json#L326) 2。[挑战 2](../../tasks/_p15-challenges.json#L220)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-flow.json#L337) 1=1,2、2=8,9、3=3,4,5,6,7、4=14,15,16、5=10、6=11,12,13。[点名](../../tasks/p15-1-flow.json#L259) 1 `path_join_no_collision`、2 `long_path_ok`、3 `whole_ref_keeps_type`、4 `embedded_ref_becomes_text`、5 `value_with_braces_not_rendered`、6 `quote_roundtrip`、7 `literal_braces`、8 `refs_lists_what_is_used`、9 `bad_refs_are_reported`、10 `missing_is_null`、11 `inner_name_wins`、12 `flow_is_a_wall`、13 `nearest_map_and_loop`、14 `compare_mismatch_false`、15 `eq_ne_in_exists`、16 `all_any_not`。
- —。红 `cargo nextest run -p agent-flow --test flow ids:: value::`。绿 同命令。

### P15-F05

**输出格式** · 批 1 · 无 kind · M · 4 轮 · 组定控 · [原件 L345](../../tasks/p15-1-flow.json#L345) · 原批 1

- 设计 [模块 7.1](10-modules.md#L447)，[读](../../tasks/p15-1-flow.json#L357) `flow-3`、`flow-2-3`。F-21、F-22。
- 卡约 在提交结果之前逐字段核对格式边界、嵌套深度和不支持的约束。拒绝 遇到未知格式约束直接跳过并接受结果。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 9 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) GRA-01。片 graph-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `schema_error_text` 锁住“validate {"n":0,"kind":"c","x":1,"items":&#91;{"name":"ok"},{},{"name":7}&#93;}。另一份 validate {}”的实际结果。与 `bounds_accept_the_edge` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 遇到未知格式约束直接跳过并接受结果 仍能过，重开此卡断言与实跑证据。

- 等 —。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-B17、P15-F10、P15-M20、P15-R17、P15-T05、P15-X06。
- [上游](../../tasks/p15-1-flow.json#L401) `十五个关键字的好坏样例，骨架卡已经抄进 tests/data/flow/json_schema/`、`Problem` ← P15-G03、`serde_json`、`minLength 数的是字，不是字节`。直接使用者 P15-B17、P15-F10、P15-R08、P15-R17、P15-V01、P15-F17、P15-F19、P15-M20。
- 写集 owns `crates/agent-flow/src/schema.rs`。tests `crates/agent-flow/tests/flow/schema.rs`、`crates/agent-flow/tests/flow/schema_official.rs`。fixtures `tests/data/flow/json_schema/`。[change](../../tasks/p15-1-flow.json#L406) 0 项，[write](../../tasks/p15-1-flow.json#L407) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-flow.json#L397) 2。[挑战 3](../../tasks/_p15-challenges.json#L221)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-flow.json#L409) 1=7、2=5,6、3=2,8、4=3,4、5=9,1。[点名](../../tasks/p15-1-flow.json#L358) 1 `schema_official_cases`、2 `schema_error_text`、3 `bound_error_texts`、4 `bounds_accept_the_edge`、5 `nullable_type_list_ok`、6 `integer_and_number`、7 `unsupported_keyword_named`、8 `at_most_twenty_errors`、9 `depth_65_reported`。
- —。红 `cargo nextest run -p agent-flow --test flow schema:: schema_official::`。绿 同命令。

### P15-F06

**图检查，结构** · 批 1 · 无 kind · L · 6 轮 · 组定控 · [原件 L416](../../tasks/p15-1-flow.json#L416) · P15-G03 前定边界，批 1 验

- 设计 [模块 7.1](10-modules.md#L447)，[读](../../tasks/p15-1-flow.json#L428) `flow-2-3`、`flow-2-1`、`flow-3`、`flow-10-1`。2.3 的 C01、C02、C06 到 C10、C13 到 C16、C18、C22、C23，F-110。模板查到 who、on、checks、writes 里（F-6、F-8、F-107）。读坏了的也一起报（F-4）。
- 卡约 执行前同时报告读入和结构问题，合法嵌套同名步骤不误判成环。拒绝 首个坏键使其他合法节点里的坏引用不再检查。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 19 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) GRA-01。片 graph-1。功能点名 17.1，例名反查 17.1，场景 —。

**校正原义**　原约　当前重结构，C11、C17 部分逻辑排到 2B。拟改下列指明的字段。what、contract.accept 与 how.steps 增加给定 out_type 时 C11 缺字段，以及给定工具表时 C17 的 Tool 子集。复用 check_shape.rs，空上下文不猜未知名。理由与反例　P15-R10 要同时拒 needs.zz 与未知工具，P15-B47 更早于 P15-F19 使用输出字段。
**验收差异**　`review_f06_contract`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。合法 price 可读。错误 prise 和工具表无此名分别定位。needs.zz 与工具错同时报两处。不给表时不误报未知名，原结构反例仍红。取证 `crates/agent-flow/tests/flow/check_shape.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-F03、P15-F04、P15-F13。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-F11、P15-F19、P15-F25、P15-R08、P15-W03、P15-X06。
- [上游](../../tasks/p15-1-flow.json#L511) `read` ← P15-F03、`refs` ← P15-F04、`norm` ← P15-F13、`CheckCtx` ← P15-G03。直接使用者 P15-F11、P15-F21、P15-R08、P15-W03、P15-F15、P15-F19、P15-M22。
- 写集 owns `crates/agent-flow/src/check.rs`。edits `crates/agent-flow/src/graph.rs`。tests `crates/agent-flow/tests/flow/check_shape.rs`。[change](../../tasks/p15-1-flow.json#L516) 1 项，[write](../../tasks/p15-1-flow.json#L518) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-flow.json#L508) 5。[挑战 3](../../tasks/_p15-challenges.json#L222)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-flow.json#L520) 1=13,14,19、2=15,5,6,7、3=3,4,16、4=1,9,8,10,11,12、5=18,2,17。[点名](../../tasks/p15-1-flow.json#L429) 1 `minimal_graph_ok`、2 `check_reports_all_at_once`、3 `cycle_text`、4 `same_names_in_two_layers_are_not_a_cycle`、5 `loop_without_limit_rejected`、6 `max_rounds_can_be_huge`、7 `unknown_kind_rejected` ✓、8 `uses_without_need`、9 `bad_reference_text`、10 `unknown_input_reported`、11 `loop_words_outside_a_loop`、12 `template_words_inside_nested_loops_ok`、13 `empty_graph_and_empty_body`、14 `size_and_depth_limits`、15 `wait_needs_something_to_wait_for`、16 `deep_graph_no_stack_overflow`、17 `bad_key_and_bad_ref_in_one_go`、18 `writes_with_template_waits_for_the_start`、19 `step_id_must_match`。
- —。红 `cargo nextest run -p agent-flow --test flow check_shape::`。绿 同命令。

### P15-F07

**事件和折叠** · 批 1 · 无 kind · L · 6 轮 · 定控复 · [原件 L527](../../tasks/p15-1-flow.json#L527) · P15-G03 前定边界，批 1 验

- 设计 [模块 7.2](10-modules.md#L464)，[读](../../tasks/p15-1-flow.json#L539) `flow-4`、`flow-8-3`、`flow-1`、`00-5-3`。F-23 到 F-31、F-115、F-131，8.3 第二张表。
- 卡约 乱序和重复结果经重放后与在线状态及费用完全一致。拒绝 旧轮结果重写已确认输出或重复计费。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 29 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) RUN-02。片 graph-1。功能点名 01.2，例名反查 01.2，场景 —。

**另审增量**　原约　created_sets_everything_up 和 replay_equals_live 覆盖图状态，现有 switches、replans 是次数。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。以下严格规则只在另审通过、许可约束可在纯图层持久回放时适用。首选沿用原图层输出、由 P15-R34 和 P15-R33 接住，不能吞掉 Ask。若图层要判断锁定，随 P15-G03 规定可重放的只读约束，旧事件缺省按旧规则解释。将本轮计数与不因重开而放宽的约束分开。理由与反例　重开会清计数，不能借清计数解除限制。
**验收差异**　`review_f07_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。同一受限任务在线折叠、从零重放和收尾后重开，约束一致。旧向量结果不变，缺失新证据的运行不能被冒充为已审严格版本。取证 `crates/agent-flow/tests/flow/evolve.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-F02、P15-F04。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-F08、P15-X06。
- [上游](../../tasks/p15-1-flow.json#L662) `is_known`、`diff`、`states.json` ← P15-F02、`find` ← P15-F04、`只抄动到的那一步，别的连指针都不变`。直接使用者 P15-F08、P15-F09、P15-F16。
- 写集 owns `crates/agent-flow/src/event.rs`、`crates/agent-flow/src/evolve.rs`。tests `crates/agent-flow/tests/flow/evolve.rs`、`crates/agent-flow/tests/flow/event_codec.rs`。[change](../../tasks/p15-1-flow.json#L668) 0 项，[write](../../tasks/p15-1-flow.json#L669) 2 项。
- 整卡附项 [benign](../../tasks/p15-1-flow.json#L659) 1。[挑战 6](../../tasks/_p15-challenges.json#L223)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-flow.json#L672) 1=3,1,23、2=4,5,8、3=9,6,10,11,12,13,16,7、4=17,19,28,22,25、5=14,15,21、6=27,29、7=24,2,26,18,20。[点名](../../tasks/p15-1-flow.json#L540) 1 `all_twenty_events_round_trip` ✓、2 `state_vectors_match`、3 `created_sets_everything_up`、4 `report_twice_counts_once`、5 `late_result_never_changes_state`、6 `output_kept_but_only_done_is_used`、7 `judged_output_becomes_the_step_output`、8 `made_changes_only_with_content`、9 `next_done_clears_due`、10 `next_rework_depends_on_where_it_came_from`、11 `next_retry_waits_or_goes_now`、12 `hold_and_give_up_clocks`、13 `fails_keep_last_twenty`、14 `cancel_by_phase`、15 `overdue_only_hurries`、16 `stopped_then_goes_where_asked`、17 `started_again_and_started_fresh`、18 `voided_by_phase`、19 `nth_survives_remove_and_add_back`、20 `an_id_alone_tells_level_parent_version_and_end`、21 `resumed_pushes_the_right_clocks`、22 `finished_run_reopens_on_patch`、23 `unknown_event_freezes_run`、24 `fold_on_a_copy_shares_the_rest`、25 `tally_same_after_replay`、26 `replay_equals_live`、27 `rework_does_not_undo_a_pending_restart`、28 `patched_time_limit_moves_due`、29 `dropped_only_clears_the_wait`。
- —。红 `cargo nextest run -p agent-flow --test flow evolve:: event_codec::`。绿 同命令。

### P15-F08

**就绪和推导** · 批 1 · 无 kind · L · 7 轮 · 定控复 · [原件 L681](../../tasks/p15-1-flow.json#L681) · 原批 1

- 设计 [模块 7.2](10-modules.md#L464)，[读](../../tasks/p15-1-flow.json#L693) `flow-6-1`、`flow-6-2`、`flow-6-3`、`flow-6-5`、`flow-4-1`。F-53 到 F-55、F-57 到 F-59、F-65、F-67。F-114 的名单。F-45 的 drops，推导第 2、3 条用它先收等待。
- 卡约 分支汇合时对照全图扫描，核对取消范围和千项就绪集合。拒绝 获胜分支取消仍有其他消费者的公共上游。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 29 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) GRA-02、GRA-04。片 graph-1。功能点名 17.2，例名反查 17.2、17.3，场景 —。

**保留理由**　用 `crash_before_last_event_gives_same_batch` 锁住“只折前 0、1、2 条就断电。没提交的全丢，从原来的事件重折再推导”的实际结果。与 `skip_with_optional_continues` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 获胜分支取消仍有其他消费者的公共上游 仍能过，重开此卡断言与实跑证据。

- 等 P15-F04、P15-F07、P15-F13。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-F09、P15-F10、P15-F11、P15-F16、P15-X06。
- [上游](../../tasks/p15-1-flow.json#L816) `evolve` ← P15-F07、`find` ← P15-F04、`norm` ← P15-F13、`seeds` ← P15-G03、`名单就是按（次序、路径）排的集合，每次取最前面的`。直接使用者 P15-F09、P15-F11、P15-F16、P15-F21、P15-F26、P15-F17、P15-F24、P15-F22。
- 写集 owns `crates/agent-flow/src/ready.rs`、`crates/agent-flow/src/decide/settle.rs`。tests `crates/agent-flow/tests/flow/ready.rs`、`crates/agent-flow/tests/flow/settle.rs`。[change](../../tasks/p15-1-flow.json#L822) 0 项，[write](../../tasks/p15-1-flow.json#L823) 2 项。
- 整卡附项 [benign](../../tasks/p15-1-flow.json#L813) 3。[挑战 4](../../tasks/_p15-challenges.json#L224)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-flow.json#L826) 1=1,17、2=2,3,6,16、3=4,5、4=18,19,20,21,7、5=11,12,8,9,10,22,29、6=14,13,15,26,28,27、7=23,24,25。[点名](../../tasks/p15-1-flow.json#L694) 1 `fast_branch_does_not_wait`、2 `all_join_skips_or_runs`、3 `at_least_counts_only_done`、4 `join_after_choose_runs`、5 `choose_without_match`、6 `optional_failure_is_null`、7 `skip_with_optional_continues`、8 `any_cancels_rest_and_its_upstream`、9 `shared_upstream_is_not_cancelled`、10 `rest_keep_finishes`、11 `five_way_any_one_failure_is_not_asked`、12 `failure_waits_until_switches_run_out`、13 `same_input_reuses_old_result`、14 `input_records_what_it_is_based_on`、15 `who_that_is_not_text_gives_up`、16 `ext_output_drives_when`、17 `nothing_starts_in_a_dead_scope`、18 `scope_result`、19 `run_status_table`、20 `incomplete_lists_missing`、21 `held_blocks_finish`、22 `crash_before_last_event_gives_same_batch`、23 `worklist_equals_full_scan`、24 `worklist_finds_the_far_ones`、25 `thousand_items_looks_at_most_twenty_times`、26 `writes_that_resolve_outside_gives_up`、27 `use_name_that_becomes_a_path_gives_up`、28 `reuse_wins_over_bad_who`、29 `spare_branch_gives_up_its_wait_before_it_is_cancelled`。
- —。红 `cargo nextest run -p agent-flow --test flow ready:: settle::`。绿 同命令。

### P15-F09

**开始、现在该做什么** · 批 1 · 无 kind · L · 8 轮 · 定控复 · [原件 L835](../../tasks/p15-1-flow.json#L835) · 另审，若采纳在原批骨架前定兼容面，批 1

- 设计 [模块 7.2](10-modules.md#L464)，[读](../../tasks/p15-1-flow.json#L847) `flow-7`、`flow-5-3`、`flow-5-5`、`flow-2-1`、`00-5-4`。F-35、F-50、F-111、第 7 节。look 换好 who、on、writes、claims（F-8、F-108）。
- 卡约 同一事件前缀重放后调度清单相同，重复开始不增加尝试号。拒绝 查询就绪项时推进状态造成下次漏发。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 24 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) GRA-04。片 graph-1。功能点名 —，例名反查 —，场景 —。

**另审增量**　原约　todo_by_phase 会为重要失败返回 NewWay，F-116 的 news 另走 Replan。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。以下严格规则只在另审通过、许可约束可在纯图层持久回放时适用。首选沿用原图层输出、由 P15-R34 和 P15-R33 接住，不能吞掉 Ask。严格模式不发未获准的换图请求，保留正常重试、验收与合法等待。不能完成时沿用现有失败或需人处理的结果，不能留活任务却没有可做项。理由与反例　只在调用规划方处退出会让 todo 永远重新提出相同请求。
**验收差异**　`review_f09_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。普通模式失败仍可出现 NewWay。固定模式耗尽允许重试后无换图请求，给出失败或有去处的等待。重折后可做项相同，不空转，不误报成功。取证 `crates/agent-flow/tests/flow/start.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-F03、P15-F08。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-F11、P15-F16、P15-F21、P15-F25、P15-R27、P15-X06。
- [上游](../../tasks/p15-1-flow.json#L950) `derive` ← P15-F08、`Input` ← P15-F08、`render` ← P15-F04、`evolve` ← P15-F07、`emit`、`read` ← P15-F03。直接使用者 P15-F10、P15-F11、P15-F16、P15-F25、P15-R11、P15-F17、P15-F20、P15-R27。
- 写集 owns `crates/agent-flow/src/decide/start.rs`、`crates/agent-flow/src/todo.rs`。edits `crates/agent-flow/src/decide/mod.rs`。tests `crates/agent-flow/tests/flow/start.rs`、`crates/agent-flow/tests/flow/todo.rs`。[change](../../tasks/p15-1-flow.json#L957) 1 项，[write](../../tasks/p15-1-flow.json#L959) 2 项。
- 整卡附项 [benign](../../tasks/p15-1-flow.json#L947) 3。[挑战 6](../../tasks/_p15-challenges.json#L225)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-flow.json#L962) 1=18、2=1,6,19、3=10,13,17,11,12,24、4=14,15,16、5=2,3,4,5,22、6=7,8、7=9,23、8=20,21。[点名](../../tasks/p15-1-flow.json#L848) 1 `start_writes_chosen_then_started`、2 `second_try_says_what_changed`、3 `attempt_number_survives_void`、4 `same_session_keeps_number`、5 `start_twice_is_harmless`、6 `start_refusals`、7 `cap_pauses_not_fails`、8 `attempt_999_gives_up_and_asks_for_a_new_id`、9 `replan_records_and_clears_swap`、10 `todo_by_phase`、11 `open_wait_carries_filled_spec`、12 `wait_on_template_is_filled_and_adds_need`、13 `paused_run_only_stops`、14 `waiting_item_frees_at_once`、15 `at_once_prefers_items_already_begun`、16 `container_out_of_money_starts_nothing_inside`、17 `next_due_skips_parked`、18 `who_from_item_per_map_item`、19 `look_gives_everything_at_once`、20 `todo_is_pure`、21 `todo_after_replay_same`、22 `note_goes_into_a_new_attempt`、23 `unread_run_refuses_and_todo_is_empty`、24 `unimportant_failure_is_not_asked`。
- —。红 `cargo nextest run -p agent-flow --test flow start:: todo::`。绿 同命令。

### P15-F10

**交结果、验收** · 批 1 · 无 kind · L · 10 轮 · 定控复 · [原件 L972](../../tasks/p15-1-flow.json#L972) · 原批 1

- 设计 [模块 7.2](10-modules.md#L464)，[读](../../tasks/p15-1-flow.json#L984) `flow-5-2`、`flow-5-3`、`flow-5-4`、`flow-9-1`、`flow-9-3`。F-36 到 F-44。
- 卡约 晚到及重复结果不改已提交结论，验收退回只重做受影响步骤。拒绝 用迟到的通过结果覆盖新一轮失败。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 30 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) ART-11、GRA-07、WAIT-04。片 graph-1。功能点名 17.5、18.4，例名反查 17.5、18.4，场景 —。

**保留理由**　用 `same_report_twice` 锁住“重折后①同一份报告再报一次。②报一份只有 spent 变成 130 的。③报一份 spent 仍是 130、输出换成 "w" 的。④让 b 也做完、任务 done，再把②那份原样发一次，然后发一份 spent 变成 150 的”的实际结果。与 `big_output_reworked_as_file` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 用迟到的通过结果覆盖新一轮失败 仍能过，重开此卡断言与实跑证据。

- 等 P15-F05、P15-F08、P15-F12、P15-F16。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-F11、P15-F21、P15-X06。
- [上游](../../tasks/p15-1-flow.json#L1111) `next` ← P15-F12、`stuck` ← P15-F12、`validate` ← P15-F05、`stale` ← P15-F16、`decide` ← P15-F09。直接使用者 P15-F11、P15-R34、P15-F24。
- 写集 owns `crates/agent-flow/src/decide/report.rs`、`crates/agent-flow/src/decide/judge.rs`。tests `crates/agent-flow/tests/flow/report.rs`、`crates/agent-flow/tests/flow/judge.rs`。[change](../../tasks/p15-1-flow.json#L1117) 0 项，[write](../../tasks/p15-1-flow.json#L1118) 2 项。
- 整卡附项 [benign](../../tasks/p15-1-flow.json#L1108) 6。[挑战 5](../../tasks/_p15-challenges.json#L226)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-flow.json#L1121) 1=1,2,14、2=3,4、3=5,6,7,8、4=9,10,11,12,13,15、5=16,17,18、6=19,20,21,22,23,24,29、7=25,26,27,28,30。[点名](../../tasks/p15-1-flow.json#L985) 1 `ok_without_checks_finishes_the_run`、2 `ok_with_checks_goes_to_checking`、3 `same_report_twice`、4 `late_from_old_gen_or_attempt`、5 `big_output_reworked_as_file`、6 `output_must_match_out`、7 `no_change_without_output_skips_out_check`、8 `attention_holds_with_output`、9 `blocked_waits_and_counts_nothing`、10 `blocked_cap_is_a_failure`、11 `unknown_action_holds`、12 `unknown_local_command_continues`、13 `canceled_by_nobody_is_a_crash`、14 `wrote_defaults_from_writes`、15 `held_step_does_not_stop_siblings`、16 `ok_after_soft_stop_is_kept`、17 `stopping_step_reports`、18 `cancel_vs_finish_first_commit_wins`、19 `judge_verdicts`、20 `rework_note_text`、21 `rework_then_new_try`、22 `same_result_twice_is_stuck`、23 `tool_that_fails_checks_gives_up`、24 `judge_again_or_for_old_round`、25 `report_step_only_reports`、26 `blame_two_of_twenty`、27 `blame_outside_is_ignored`、28 `check_of_tool_goes_back_to_agent`、29 `pass_on_second_check_ends_now`、30 `middle_step_is_not_left_stale`。
- —。红 `cargo nextest run -p agent-flow --test flow report:: judge::`。绿 同命令。

### P15-F11

**暂停、取消、释放、等待、到点** · 批 1 · 无 kind · L · 11 轮 · 定控复 · [原件 L1131](../../tasks/p15-1-flow.json#L1131) · 原批 1

- 设计 [模块 7.2](10-modules.md#L464)，[读](../../tasks/p15-1-flow.json#L1143) `flow-5-2`、`flow-5-5`、`flow-9-2`、`flow-9-4`、`flow-4-3`。F-34、F-45 到 F-52、F-86、F-87 的 release{Hold}、F-90、F-109。5.2 全表的测试。
- 卡约 暂停、恢复和取消穿过等待状态，核对时钟补偿及待办关闭顺序。拒绝 先迁出步骤才撤销等待导致残留可答待办。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 30 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) RUN-06、GRA-09。片 graph-1。功能点名 01.2，例名反查 01.2，场景 —。

**保留理由**　用 `resend_after_crash_is_same` 锁住“每条命令两种断法，提交前断（重折，再发）。提交后没收到回音就断（重折，同一条再发）”的实际结果。与 `unknown_role_name_is_not_checked_here` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 先迁出步骤才撤销等待导致残留可答待办 仍能过，重开此卡断言与实跑证据。

- 等 P15-F06、P15-F08、P15-F09、P15-F10、P15-F12、P15-F16。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-F21、P15-F22、P15-R03、P15-W01、P15-X06。
- [上游](../../tasks/p15-1-flow.json#L1270) `check` ← P15-F06、`decide` ← P15-F09、`judge` ← P15-F10、`next` ← P15-F12、`decide.json` ← P15-F02、`drops` ← P15-F08。直接使用者 P15-W01、P15-W21、P15-R03、P15-R10、P15-F22、P15-R45。
- 写集 owns `crates/agent-flow/src/decide/run.rs`、`crates/agent-flow/src/decide/release.rs`、`crates/agent-flow/src/wait.rs`。tests `crates/agent-flow/tests/flow/run.rs`、`crates/agent-flow/tests/flow/release.rs`、`crates/agent-flow/tests/flow/wait.rs`、`crates/agent-flow/tests/flow/table.rs`。[change](../../tasks/p15-1-flow.json#L1277) 0 项，[write](../../tasks/p15-1-flow.json#L1278) 3 项。
- 整卡附项 [benign](../../tasks/p15-1-flow.json#L1267) 11。[挑战 5](../../tasks/_p15-challenges.json#L227)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-flow.json#L1282) 1=1,2,3、2=4,5,6,7,30、3=16,17,18,19、4=9,10,13,8、5=14,11,12,15,26,29、6=20,21,22,23,24、7=25、8=27,28。[点名](../../tasks/p15-1-flow.json#L1144) 1 `create_checks_then_starts`、2 `create_refuses_a_bad_graph`、3 `unknown_role_name_is_not_checked_here`、4 `open_wait_once_per_number`、5 `answer_becomes_output`、6 `time_up_three_ways`、7 `blocked_step_continues_same_session`、8 `leaving_a_wait_drops_it_first`、9 `release_done_uses_what_there_is`、10 `done_output_can_be_replaced`、11 `release_rework_needs_a_session`、12 `release_check_goes_back_to_checking`、13 `attention_accept_keeps_output`、14 `released_hold_follows_then`、15 `done_step_reworked_after_run_ended`、16 `pause_and_resume`、17 `result_during_pause_kept`、18 `set_limits_changes_only_what_is_given`、19 `own_moves_only_the_record`、20 `sleep_does_not_eat_time`、21 `parked_step_does_not_time_out`、22 `tick_wakes_and_times_out`、23 `hold_expires_then_retry_works`、24 `unknown_action_never_expires`、25 `no_way_holds_seven_days_and_planner_not_called_again`、26 `retry_after_failed_run_continues`、27 `command_table`、28 `resend_after_crash_is_same`、29 `note_on_a_step_that_has_not_started`、30 `bad_answer_can_be_corrected`。
- —。红 `cargo nextest run -p agent-flow --test flow run:: release:: wait:: table::`。绿 同命令。

### P15-F12

**重试、打转** · 批 1 · 无 kind · S · 5 轮 · 定控复 · [原件 L1293](../../tasks/p15-1-flow.json#L1293) · 原批 1

- 设计 [模块 7.2](10-modules.md#L464)，[读](../../tasks/p15-1-flow.json#L1305) `flow-9-1`、`flow-9-3`、`flow-5-4`。9.1 的表、F-85、F-88、F-89。
- 卡约 按失败类别核对重试间隔、备用模型和重复交付停机条件。拒绝 遇到明确拒绝仍切换模型重试。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 9 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) RUN-06、WAIT-05。片 graph-1。功能点名 18.5，例名反查 18.5，场景 —。

**保留理由**　用 `refused_never_switches_model` 锁住“retry::next”的实际结果。与 `rework_with_new_wording_is_not_stuck` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 遇到明确拒绝仍切换模型重试 仍能过，重开此卡断言与实跑证据。

- 等 —。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-F10、P15-F11、P15-X06。
- [上游](../../tasks/p15-1-flow.json#L1348) `Next` ← P15-G03、`bad 到 400 时 4 的次方会溢出，用它封住再和 10 分钟取小`、`retry_after_ms`。直接使用者 P15-F10、P15-F11、P15-F24。
- 写集 owns `crates/agent-flow/src/retry.rs`、`crates/agent-flow/src/progress.rs`。tests `crates/agent-flow/tests/flow/retry.rs`、`crates/agent-flow/tests/flow/progress.rs`。[change](../../tasks/p15-1-flow.json#L1352) 0 项，[write](../../tasks/p15-1-flow.json#L1353) 2 项。
- 整卡附项 [benign](../../tasks/p15-1-flow.json#L1345) 1。[挑战 2](../../tasks/_p15-challenges.json#L228)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-flow.json#L1356) 1=1,4、2=6、3=2,5、4=3、5=7,8,9。[点名](../../tasks/p15-1-flow.json#L1306) 1 `retry_table_before_the_limit`、2 `retry_table_with_a_spare_model`、3 `retry_table_at_the_limit`、4 `gap_is_capped`、5 `refused_never_switches_model`、6 `later_known_time_wins`、7 `same_mark_counts_up`、8 `rework_with_new_wording_is_not_stuck`、9 `stuck_limits`。
- —。红 `cargo nextest run -p agent-flow --test flow retry:: progress::`。绿 同命令。

### P15-F13

**资源撞不撞** · 批 1 · 无 kind · M · 4 轮 · 定控复 · [原件 L1363](../../tasks/p15-1-flow.json#L1363) · 原批 1

- 设计 [模块 7.2](10-modules.md#L464)，[读](../../tasks/p15-1-flow.json#L1375) `flow-10-1`、`flow-2-3`、`00-5-1`。F-92 到 F-95，F-127。
- 卡约 调度前核对同一资源别名冲突和副本并发，读写关系双向一致。拒绝 路径字符串不同就同时批准两个写入。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 15 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) GRA-05。片 graph-1。功能点名 17.3，例名反查 —，场景 —。

**保留理由**　用 `outside_workspace_is_refused` 锁住“norm”的实际结果。与 `read_read_ok` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 路径字符串不同就同时批准两个写入 仍能过，重开此卡断言与实跑证据。

- 等 —。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-F06、P15-F08、P15-R11、P15-X06。
- [上游](../../tasks/p15-1-flow.json#L1442) `Claim` ← P15-G03、`conflicts`、`拆路径自己按 / 走一遍。标准库的 Path 要看平台，这里不能用`。直接使用者 P15-F06、P15-F08、P15-R11、P15-R36。
- 写集 owns `crates/agent-flow/src/claims.rs`。tests `crates/agent-flow/tests/flow/claims.rs`。[change](../../tasks/p15-1-flow.json#L1446) 0 项，[write](../../tasks/p15-1-flow.json#L1447) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-flow.json#L1439) 5。[挑战 3](../../tasks/_p15-challenges.json#L229)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-flow.json#L1449) 1=3,4、2=1、3=2,5,6,7,11,13,14,15,10,8,9,12。[点名](../../tasks/p15-1-flow.json#L1376) 1 `writes_become_claims`、2 `glob_widens`、3 `norm_cleans_paths`、4 `outside_workspace_is_refused`、5 `alias_paths_conflict`、6 `tree_covers_file`、7 `other_kinds_match_exactly`、8 `third_use_waits_and_the_smaller_max_wins`、9 `a_writer_still_gets_it_alone`、10 `conflicts_is_symmetric`、11 `read_read_ok`、12 `a_thousand_may_use_it`、13 `other_copy_ok`、14 `sibling_dirs_ok`、15 `src_ab_not_under_src_a`。
- —。红 `cargo nextest run -p agent-flow --test flow claims::`。绿 同命令。

### P15-F14

**预算和外部动作的算式** · 批 1 · 无 kind · S · 8 轮 · 定控复 · [原件 L1454](../../tasks/p15-1-flow.json#L1454) · 原批 1

- 设计 [模块 7.2](10-modules.md#L464)，[读](../../tasks/p15-1-flow.json#L1466) `flow-10-2`、`flow-10-3`、`ledger-8`。10.2、10.3。
- 卡约 预算不足不能超额派发，外部动作不明时重试请求被拒。拒绝 把不明动作等同于已确认失败而允许再次发送。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 8 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) WAIT-05。片 graph-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `short_or_wait` 锁住“admit，别人占着、等了 59999 毫秒。别人占着、等了 60000。没有别人、等了 0。别人占着、等了 60000、busy 是真”的实际结果。与 `no_limit_always_go` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 把不明动作等同于已确认失败而允许再次发送 仍能过，重开此卡断言与实跑证据。

- 等 —。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-L04、P15-L10、P15-X06。
- [上游](../../tasks/p15-1-flow.json#L1505) `ActionState` ← P15-G03、`金额取到最大值也不许溢出，加、减、乘都用饱和的`。直接使用者 P15-L04、P15-L10。
- 写集 owns `crates/agent-flow/src/budget.rs`、`crates/agent-flow/src/action.rs`。tests `crates/agent-flow/tests/flow/budget.rs`、`crates/agent-flow/tests/flow/action.rs`。[change](../../tasks/p15-1-flow.json#L1508) 0 项，[write](../../tasks/p15-1-flow.json#L1509) 2 项。
- 整卡附项 [benign](../../tasks/p15-1-flow.json#L1502) 3。[挑战 3](../../tasks/_p15-challenges.json#L230)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-flow.json#L1512) 1=1,3,4,5、2=2、3=6,7,8。[点名](../../tasks/p15-1-flow.json#L1467) 1 `slice_table`、2 `short_or_wait`、3 `no_limit_always_go`、4 `free_model_go`、5 `go_never_over_left`、6 `action_table`、7 `unknown_cannot_start_again`、8 `failed_can_start_again`。
- —。红 `cargo nextest run -p agent-flow --test flow budget:: action::`。绿 同命令。

### P15-F16

**重算哪些还算数** · 批 1 · 无 kind · L · 9 轮 · 组定控复 · [原件 L1517](../../tasks/p15-1-flow.json#L1517) · 原批 1

- 设计 [模块 7.3](10-modules.md#L485)，[读](../../tasks/p15-1-flow.json#L1529) `flow-8-3`、`flow-8-4`、`flow-8-5`、`flow-4-1`、`flow-6-3`。F-78 到 F-82、F-112。菱形、重跑没变、换了上游三个形状都要测。在等的步骤被作废、删掉，先收等待（F-45）。
- 卡约 改动一条分支后检查汇合点失效次数和无关输出复用情况。拒绝 把有写副作用的步骤按输出相同直接复用。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 24 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) GRA-06、ART-11、GRA-10。片 graph-1。功能点名 17.4，例名反查 17.4，场景 —。

**保留理由**　用 `swap_survives_crash` 锁住“三个地方断电重折，voided{swap} 之后。驱动器换好、还没发 replan。replan 之后”的实际结果。与 `change_model_keeps_done_steps` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 把有写副作用的步骤按输出相同直接复用 仍能过，重开此卡断言与实跑证据。

- 等 P15-F08、P15-F09。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-D13、P15-F10、P15-F11、P15-F17、P15-F25、P15-X06、P15-X17。
- [上游](../../tasks/p15-1-flow.json#L1632) `input` ← P15-F08、`ready` ← P15-F08、`evolve` ← P15-F07、`todo` ← P15-F09、`前后两份状态里没动过的步骤，指针相同就不用逐键比`、`drops` ← P15-F08。直接使用者 P15-F10、P15-F25、P15-R32、P15-F15、P15-F17。
- 写集 owns `crates/agent-flow/src/stale.rs`。tests `crates/agent-flow/tests/flow/stale.rs`、`crates/agent-flow/tests/flow/swap.rs`。[change](../../tasks/p15-1-flow.json#L1639) 0 项，[write](../../tasks/p15-1-flow.json#L1640) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-flow.json#L1629) 5。[挑战 3](../../tasks/_p15-challenges.json#L232)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-flow.json#L1642) 1=2,4,6、2=3,5,7,18、3=1,8,9、4=17,20,22,11,21、5=14,15,16,13、6=10、7=12,19、8=23,24。[点名](../../tasks/p15-1-flow.json#L1530) 1 `stale_table`、2 `two_branches_only_changed_one_reruns`、3 `rerun_same_output_reuses_downstream`、4 `diamond_redoes_the_meeting_step_once`、5 `middle_rerun_same_output_stops_there`、6 `reading_another_upstream_redoes_only_it`、7 `writer_rerun_never_reuses`、8 `retried_upstream_reopens_skipped`、9 `changed_checks_only_recheck`、10 `container_reopens_up_to_the_root`、11 `waiting_to_continue_turns_fresh`、12 `patch_during_stop`、13 `swap_survives_crash`、14 `change_table_running_and_done`、15 `set_model_then_retry_reruns_done_step`、16 `change_model_keeps_done_steps`、17 `title_change_touches_nothing`、18 `changing_who_ref_keeps_done_step`、19 `stopped_by_a_change_is_soft_then_hurried`、20 `raising_a_limit_leaves_a_held_step_for_release`、21 `spare_branch_comes_back_when_needed_again`、22 `held_for_an_unknown_check_is_not_redone_when_checks_change`、23 `changed_or_removed_step_gives_up_its_wait_first`、24 `spare_branch_that_was_waiting_comes_back_with_a_new_wait`。
- —。红 `cargo nextest run -p agent-flow --test flow stale:: swap::`。绿 同命令。

### P15-F18

**选择函数** · 批 1 · 无 kind · S · 12 轮 · 定控复 · [原件 L1749](../../tasks/p15-1-flow.json#L1749) · 原批 1

- 设计 [模块 7.2](10-modules.md#L464)，[读](../../tasks/p15-1-flow.json#L1761) `flow-11`、`flow-3`。第 11 节。
- 卡约 选择结果随候选顺序变化仍稳定，逐项说明未满足的硬条件。拒绝 点名模型缺失后擅自用评分最高者。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 9 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) GOAL-08。片 graph-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `pin_missing_is_not_replaced` 锁住“choose”的实际结果。与 `no_must_everything_allowed` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 点名模型缺失后擅自用评分最高者 仍能过，重开此卡断言与实跑证据。

- 等 P15-F04。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-A13、P15-M08、P15-X06。
- [上游](../../tasks/p15-1-flow.json#L1804) `eval` ← P15-F04、`Choice` ← P15-G03、`三个键一次比完，不引排序库`。直接使用者 P15-M08、P15-M23、P15-A13。
- 写集 owns `crates/agent-flow/src/choose.rs`。tests `crates/agent-flow/tests/flow/choose.rs`。[change](../../tasks/p15-1-flow.json#L1808) 0 项，[write](../../tasks/p15-1-flow.json#L1809) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-flow.json#L1801) 2。[挑战 3](../../tasks/_p15-challenges.json#L234)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-flow.json#L1811) 1=1,2、2=3,9、3=4,5,6,7,8。[点名](../../tasks/p15-1-flow.json#L1762) 1 `pin_wins`、2 `pin_missing_is_not_replaced`、3 `first_failed_need_reported`、4 `prefer_then_score`、5 `tie_by_id`、6 `take_three`、7 `no_must_everything_allowed`、8 `unknown_prefer_name_ignored`、9 `nobody_passes_must`。
- —。红 `cargo nextest run -p agent-flow --test flow choose::`。绿 同命令。

### P15-F21

**随机模拟，基础** · 批 1 · tests · L · 26 轮 · 定控复 · [原件 L1816](../../tasks/p15-1-flow.json#L1816) · 原批 1

- 设计 [模块 7.4](10-modules.md#L497)，[读](../../tasks/p15-1-flow.json#L1828) `flow-12`、`flow-5`、`flow-7`、`flow-6`。F-106，不含改图、map、loop。查 J1 到 J15。出错自动缩短。证据，漏掉 kept 时 J10 变红。
- 卡约 在随机乱序与崩溃重放中核对每步不变量和缩小反例的可复现性。拒绝 缩小后换成另一种失败也算复现原错误。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 10 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) RUN-06。片 graph-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `crash_at_three_points` 锁住“断后只留事件，重折，照 todo 补”的实际结果。与 `two_notes_before_restart_both_arrive` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 缩小后换成另一种失败也算复现原错误 仍能过，重开此卡断言与实跑证据。

- 等 P15-F09、P15-F10、P15-F11。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-F23、P15-X06。
- [上游](../../tasks/p15-1-flow.json#L1877) `seeds` ← P15-G03、`ready` ← P15-F08、`check` ← P15-F06、`crash`、`seeds 收的是 Fn，覆盖次数要用它累加`。直接使用者 P15-D03、P15-F22、P15-F23。
- 写集 tests `crates/agent-flow/tests/flow/sim.rs`、`crates/agent-flow/tests/common/world.rs`。[change](../../tasks/p15-1-flow.json#L1883) 0 项，[write](../../tasks/p15-1-flow.json#L1884) 0 项。
- 整卡附项 [benign](../../tasks/p15-1-flow.json#L1872) 1、[evidence](../../tasks/p15-1-flow.json#L1873) 1。[挑战 6](../../tasks/_p15-challenges.json#L237)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-flow.json#L1885) 1=6、2=1,4,5、3=2,3、4=7、5=8,9、6=10。[点名](../../tasks/p15-1-flow.json#L1829) 1 `sim_300_seeds_hold`、2 `crash_at_three_points`、3 `money_adds_up_with_lost_and_late_reports`、4 `resend_changes_nothing`、5 `every_seed_ends`、6 `same_seed_same_story`、7 `the_world_is_not_too_kind`、8 `broken_rules_turn_red`、9 `shrunk_case_still_breaks_same_rule`、10 `two_notes_before_restart_both_arrive`。
- —。红 `cargo nextest run -p agent-flow --test flow sim::`。绿 同命令。

### P15-F25

**改图，改几个键、加步骤** · 批 1 · 无 kind · M · 10 轮 · 组定控复 · [原件 L1652](../../tasks/p15-1-flow.json#L1652) · P15-G03 前定边界，批 1 验

- 设计 [模块 7.3](10-modules.md#L485)，[读](../../tasks/p15-1-flow.json#L1664) `flow-8-1`、`flow-8-2`、`flow-8-3`、`flow-8-4`、`flow-8-5`。F-75、F-76、F-113、F-124。F-73、F-77、F-81、F-83 里 set 和 add 用到的。
- 卡约 两人并发改图时核对实际受影响依赖与版本，冲突时图和事件均不变。拒绝 只查显式节点使间接改写覆盖较新的依赖。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 15 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) GRA-06、GRA-08、GRA-10。片 graph-1。功能点名 17.4，例名反查 17.4，场景 —。

**另审增量**　原约　patch_is_all_or_nothing 支持 set 和 add，set 可改 who、检查及输出，add.before 会写其他节点。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。以下严格规则只在另审通过、许可约束可在纯图层持久回放时适用。首选沿用原图层输出、由 P15-R34 和 P15-R33 接住，不能吞掉 Ask。若有锁图，统一检查完整候选图和受影响步骤，禁止改拓扑、替换受审绑定、删必审或新增旁路。批准、取消、收紧预算等控制按原有命令保留。理由与反例　只拦新增节点挡不住改提示词、条件或执行器。
**验收差异**　`review_f25_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。默认模式合法 set、add 仍通过。受限模式混交一个可改项及一个违规项时零 patched、零 voided、版本不增，重折不变。合法收紧上限仍生效。取证 `crates/agent-flow/tests/flow/patch.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-F06、P15-F09、P15-F16。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-F15、P15-F26、P15-L06、P15-R10、P15-R35、P15-X06。
- [上游](../../tasks/p15-1-flow.json#L1731) `read` ← P15-F03、`redo` ← P15-F16、`decide` ← P15-F09、`decide.json` ← P15-F02、`serde_json`。直接使用者 P15-R10、P15-F15、P15-F26、P15-L19、P15-A07、P15-R35。
- 写集 owns `crates/agent-flow/src/decide/patch.rs`。tests `crates/agent-flow/tests/flow/patch.rs`。[change](../../tasks/p15-1-flow.json#L1737) 0 项，[write](../../tasks/p15-1-flow.json#L1738) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-flow.json#L1728) 3。[挑战 6](../../tasks/_p15-challenges.json#L241)。外环[主责 / by](goal-outer.md) 0 / 4。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-flow.json#L1740) 1=2,6,7,14、2=1,4,10,5、3=3、4=12,13、5=8,9、6=11,15。[点名](../../tasks/p15-1-flow.json#L1665) 1 `add_with_before`、2 `set_writes_and_deletes_keys`、3 `patch_one_item_only`、4 `patch_is_all_or_nothing`、5 `unknown_op_or_key_is_named`、6 `future_base_refused`、7 `names_are_left_to_the_runner`、8 `apply_now_next_restart`、9 `change_leaves_three_traces`、10 `set_prompt_adds_the_missing_need`、11 `patched_and_voided_commit_together`、12 `stale_base_on_the_same_step_is_refused`、13 `stale_base_on_another_step_is_taken`、14 `raising_a_limit_keeps_the_step_running`、15 `patch_vectors_batch_one`。
- —。红 `cargo nextest run -p agent-flow --test flow patch::`。绿 同命令。

### P15-F15

**改图，删、换、改依赖** · 批 2B · 无 kind · M · 36 轮 · 组定控复 · [原件 L6](../../tasks/p15-2b-flow.json#L6) · P15-G03 前定边界，批 2B 验

- 设计 [模块 7.3](10-modules.md#L485)，[读](../../tasks/p15-2b-flow.json#L18) `flow-8-1`、`flow-8-2`、`flow-8-4`、`flow-8-5`、`flow-8-3`。F-73 里的 remove replace rewire、switch，F-83 其余的，F-124 的另外三种操作。
- 卡约 删节点保持前后依赖顺序，换节点仅记一次，改线只作用于指定关系。拒绝 汇合是 all 的，删除中间节点时下游直接失去原上游约束。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 8 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) GRA-06、GRA-08、GRA-10。片 graph-2B。功能点名 17.4，例名反查 —，场景 —。

**另审增量**　原约　remove、replace、rewire 在批 2B 补入 P15-F25 已有的补丁实现。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。以下严格规则只在另审通过、许可约束可在纯图层持久回放时适用。首选沿用原图层输出、由 P15-R34 和 P15-R33 接住，不能吞掉 Ask。三个分支沿用同一约束判断，检查实际修改的节点与依赖，含删除后重接、同名替换和 join 条件，不另做一条可绕过的快捷路径。理由与反例　保留节点名或检查名也可能让审批依赖失效。
**验收差异**　`review_f15_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。普通 remove_keeps_order 保留。分别删审批节点、同名换成空步骤、将审批汇合改为 any，受限图均不增加 revision、patched 或可运行的发送步骤。取证 `crates/agent-flow/tests/flow/patch_ops.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-F25。隐式等 P15-G06。解锁 P15-D13、P15-F20、P15-F22、P15-F23、P15-L19、P15-M22、P15-N15、P15-X13、P15-X17。
- [上游](../../tasks/p15-2b-flow.json#L57) `patch` ← P15-F25、`redo` ← P15-F16、`check` ← P15-F06、`decide.json` ← P15-F02。直接使用者 P15-F23、P15-L19、P15-N15。
- 写集 edits `crates/agent-flow/src/decide/patch.rs`。tests `crates/agent-flow/tests/flow/patch_ops.rs`。[change](../../tasks/p15-2b-flow.json#L62) 1 项，[write](../../tasks/p15-2b-flow.json#L64) 0 项。
- 整卡附项 [benign](../../tasks/p15-2b-flow.json#L54) 1。[挑战 4](../../tasks/_p15-challenges.json#L231)。外环[主责 / by](goal-outer.md) 0 / 5。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-flow.json#L65) 1=1、2=6,3、3=5、4=2、5=7,8,4。[点名](../../tasks/p15-2b-flow.json#L19) 1 `remove_keeps_order`、2 `stale_base_table`、3 `switch_counts_once`、4 `patch_then_two_releases_in_one_tx` ✓、5 `rewire_changes_only_what_is_written`、6 `replace_swaps_the_whole_step`、7 `one_sample_reads_all_five_ops`、8 `patch_vectors_batch_two`。
- —。红 `cargo nextest run -p agent-flow --test flow patch_ops:: patch::`。绿 同命令。

### P15-F17

**批量** · 批 2B · 无 kind · L · 33 轮 · 组定控复 · [原件 L157](../../tasks/p15-2b-flow.json#L157) · P15-G03 前定边界，批 2B 验

- 设计 [模块 7.3](10-modules.md#L485)，[读](../../tasks/p15-2b-flow.json#L169) `flow-6-4`、`flow-6-1`、`flow-6-3`、`flow-5-5`、`flow-10-1`。F-60 到 F-62、F-66。F-114 里 map 的那几条。F-42 里“点了名的先退给上游”那半句。drop 掉的项先收等待（F-45）。
- 卡约 大批量展开后重启匹配原对象，结果逐项核，崩溃恢复不留下重复分派。拒绝 用数组新序号配对旧结果，顺序变化后串项。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 19 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) GRA-02。片 graph-2B。功能点名 —，例名反查 —，场景 —。

**只补验收**　原约　固定图也能按输入展开批量。建议补入 cases 和对应施工组。只补 cases，在现有批量步骤内比较零、二和超过并发槽的输入，不开放任意 patch。理由与反例　把一次跑出的两条分支写成固定图会漏下一次的第三家。
**验收差异**　`review_f17_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。同一规则输入 0、2、5 家，调查子步骤实际数各为 0、2、5，路径唯一，汇总不提前。无异常沿原空集规则走，已完成的项重放不重复完成。取证 `crates/agent-flow/tests/flow/map.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-F16。隐式等 P15-G06。解锁 P15-D13、P15-F24、P15-F26、P15-L19、P15-R33、P15-V05、P15-V08、P15-X13、P15-X17、P15-X21。
- [上游](../../tasks/p15-2b-flow.json#L252) `derive` ← P15-F08、`redo` ← P15-F16、`validate` ← P15-F05、`todo` ← P15-F09、`drops` ← P15-F08。直接使用者 P15-F24、P15-R33、P15-V05、P15-V08。
- 写集 owns `crates/agent-flow/src/decide/expand.rs`。edits `crates/agent-flow/src/decide/judge.rs`、`crates/agent-flow/src/decide/release.rs`、`model/flow_model.py`、`tests/data/flow/decide.json`、`tests/data/flow/states.json`。tests `crates/agent-flow/tests/flow/map.rs`。[change](../../tasks/p15-2b-flow.json#L258) 5 项，[write](../../tasks/p15-2b-flow.json#L264) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-flow.json#L249) 2。[挑战 5](../../tasks/_p15-challenges.json#L233)。外环[主责 / by](goal-outer.md) 0 / 13。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-flow.json#L266) 1=1,2,3,4,17,18、2=7,12,5、3=8,6、4=9,10、5=11,13,19、6=14、7=15,16。[点名](../../tasks/p15-2b-flow.json#L170) 1 `map_starts_every_item`、2 `map_empty`、3 `map_over_must_be_a_list`、4 `map_over_limit_holds`、5 `map_of_900_ok`、6 `map_that_ends_in_one_go`、7 `map_one_failed_others_finish`、8 `map_early_stops_the_rest`、9 `map_restart_matches_old_items`、10 `map_body_change_keeps_edited_item`、11 `map_over_max_nodes_pauses`、12 `at_once_can_shrink_halfway`、13 `container_result_is_checked`、14 `container_retry_redoes_only_failed`、15 `container_check_blames_inside`、16 `a_step_that_blames_upstream_sends_only_those_back`、17 `map_expand_across_crash`、18 `map_items_write_their_own_files`、19 `map_restart_gives_up_waits_of_items_that_left`。
- —。红 `cargo nextest run -p agent-flow --test flow map::`。绿 同命令。

### P15-F19

**图检查，类型、名字、扩展** · 批 2B · 无 kind · M · 41 轮 · 组定控 · [原件 L418](../../tasks/p15-2b-flow.json#L418) · P15-G03 前定边界，批 2B 验

- 设计 [模块 7.1](10-modules.md#L447)，[读](../../tasks/p15-2b-flow.json#L430) `flow-2-3`、`flow-2-1`、`flow-3`、`verify-1-1`。C11、C12、C17、C19 到 C21、C24，F-12。验收项的名字和参数（F-107）。
- 卡约 装载前核角色、扩展名、输入输出类型和递归引用，错误逐项定位。拒绝 漏检流程自调用，错误图仍进入调度。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 11 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) GRA-01、LOOP-03。片 graph-2B。功能点名 17.1，例名反查 17.1，场景 —。

**校正原义**　原约　no_output_field 原在此首验 C11。拟改下列指明的字段。C11 完整提前时该例原输入原断言改 expect: pass，并为之交独立反破坏。C17 的非工具、其余类型与递归仍由本卡实现，检查组合用例是否仍有新红点。理由与反例　不先切分会倒置首红或重复实现校验。
**验收差异**　`review_f19_contract`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。no_output_field 首绿时删字段检查应点名红，还原后绿。unknown_names_reported 继续覆盖非工具名，未给集合不误判。若不批改期则按图专题的窄拆方案。取证 `crates/agent-flow/tests/flow/check_names.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-F06。隐式等 P15-G06。解锁 P15-A21、P15-V17、P15-X13。
- [上游](../../tasks/p15-2b-flow.json#L481) `check` ← P15-F06、`validate` ← P15-F05、`parse` ← P15-F05、`CheckCtx` ← P15-G03。直接使用者 P15-A21、P15-V17。
- 写集 edits `crates/agent-flow/src/check.rs`。tests `crates/agent-flow/tests/flow/check_names.rs`。[change](../../tasks/p15-2b-flow.json#L486) 1 项，[write](../../tasks/p15-2b-flow.json#L488) 0 项。
- 整卡附项 [benign](../../tasks/p15-2b-flow.json#L478) 4。[挑战 3](../../tasks/_p15-challenges.json#L235)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-flow.json#L489) 1=1,2,3、2=4,5,6、3=7,10,11、4=8,9。[点名](../../tasks/p15-2b-flow.json#L431) 1 `unknown_names_reported`、2 `names_not_given_are_not_checked`、3 `ext_kind_registered_ok`、4 `no_output_field`、5 `wrong_output_type`、6 `no_out_no_type_check`、7 `out_with_unsupported_keyword`、8 `when_names_a_pick_that_never_comes`、9 `flow_calls_itself`、10 `bad_check_args_reported`、11 `check_args_with_template_not_type_checked`。
- —。红 `cargo nextest run -p agent-flow --test flow check_names::`。绿 同命令。

### P15-F20

**从头到尾的例子** · 批 2B · tests · M · 54 轮 · 定复 · [原件 L495](../../tasks/p15-2b-flow.json#L495) · 原批 2B

- 设计 [模块 7.4](10-modules.md#L497)，[读](../../tasks/p15-2b-flow.json#L507) `flow-6-6`、`flow-8-3`、`flow-9-2`、`flow-5-4`、`flow-6-4`。8.3 的 20 家，从 news 开始。迟到不覆盖。第二次验收过了就停。6.6 每种循环一张图。
- 卡约 完整示例验证批量保留、循环达标停止与等待恢复，核对全部本批向量均实际执行。拒绝 只遍历成功向量而漏掉要求失败的路径。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 13 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) GRA-06、GRA-07、GRA-09、LOOP-03。片 graph-2B。功能点名 18.4，例名反查 17.4、17.5，场景 —。

**只补验收**　原约　keep_18_of_20 把两个旧值替换成两个新值，仍是 20 项。P15-F17 原例要求验按值匹配和重排。建议补入 cases 和对应施工组。按《12》另加 20 变 19。第 7 与第 12 家按人类序号，对应初始编号 6 和 11，合为一个不等于任一旧值的新对象，其余 18 份值不变。理由与反例　两项各替换不能验证合并后长度、排序和迟到结果。
**验收差异**　`review_f20_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。核 expanded 只 drop 6、11，只 put 新编号 20，最终 19 项，18 个旧编号无新增 started，合并对象只做一次。改图前后重折，再交两份旧结果，均不改新输出，汇总只读有效 19 项。取证 `crates/agent-flow/tests/flow/cases_graph.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-F15、P15-F24、P15-F26。隐式等 P15-G06。解锁 P15-X13。
- [上游](../../tasks/p15-2b-flow.json#L566) `read` ← P15-F03、`todo` ← P15-F09、`news` ← P15-F26、`states.json` ← P15-F02。直接使用者 —。
- 写集 tests `crates/agent-flow/tests/flow/cases_graph.rs`、`crates/agent-flow/tests/flow/cases_loops.rs`。[change](../../tasks/p15-2b-flow.json#L571) 0 项，[write](../../tasks/p15-2b-flow.json#L572) 0 项。
- 整卡附项 —。[挑战 2](../../tasks/_p15-challenges.json#L236)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-flow.json#L573) 1=3,4,11、2=1,2、3=5,6,7,8,9,10,12、4=13。[点名](../../tasks/p15-2b-flow.json#L508) 1 `keep_18_of_20`、2 `blamed_two_redo_then_summary_once`、3 `late_old_result_does_not_overwrite`、4 `second_check_passes_and_stops`、5 `tool_loop_is_one_agent_step`、6 `plan_then_map_then_wrap`、7 `research_until_enough`、8 `draft_and_review_until_ok`、9 `monitor_until_changed`、10 `wait_then_continue`、11 `replan_after_failure`、12 `human_in_the_loop`、13 `all_2b_vectors_match`。
- —。红 `cargo nextest run -p agent-flow --test flow cases_graph:: cases_loops::`。绿 同命令。

### P15-F22

**停下时交代清楚** · 批 2B · 无 kind · M · 42 轮 · 定控复 · [原件 L579](../../tasks/p15-2b-flow.json#L579) · 原批 2B

- 设计 [模块 7.2](10-modules.md#L464)，[读](../../tasks/p15-2b-flow.json#L591) `flow-9-1`、`flow-9-2`、`flow-9-4`、`flow-9-3`、`flow-6-5`。F-91。9.2 每行一例，9.1 每类失败从头走到尾。
- 卡约 部分分支等待不冻结其他分支，结束时由状态还原已交、缺项、原因与下一步。拒绝 把等待项从缺项名单移除导致错误报完工。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 10 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) WAIT-04、WAIT-05。片 graph-2B。功能点名 01.5、18.5，例名反查 01.5、18.4、18.5，场景 —。

**保留理由**　用 `left_reads_only_the_state` 锁住“断电重折后再 left”的实际结果。与 `quota_wait_does_not_use_tries` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 把等待项从缺项名单移除导致错误报完工 仍能过，重开此卡断言与实跑证据。

- 等 P15-F11、P15-F15、P15-F26。隐式等 P15-G06。解锁 P15-M22、P15-X13。
- [上游](../../tasks/p15-2b-flow.json#L638) `ready` ← P15-F08、`news` ← P15-F26、`release` ← P15-F11、`world` ← P15-F21。直接使用者 P15-M22。
- 写集 owns `crates/agent-flow/src/story.rs`。tests `crates/agent-flow/tests/flow/story.rs`、`crates/agent-flow/tests/flow/rework_policy.rs`。[change](../../tasks/p15-2b-flow.json#L643) 0 项，[write](../../tasks/p15-2b-flow.json#L644) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-flow.json#L635) 1。[挑战 3](../../tasks/_p15-challenges.json#L238)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-flow.json#L646) 1=1、2=2,3、3=9,10、4=4,5,6,7,8。[点名](../../tasks/p15-2b-flow.json#L592) 1 `left_tells_the_whole_story`、2 `left_keeps_partial_output`、3 `left_reads_only_the_state`、4 `first_fail_second_pass_ends` ✓、5 `every_failure_kind_end_to_end` ✓、6 `quota_wait_does_not_use_tries` ✓、7 `worst_case_is_27_trips` ✓、8 `new_way_that_misses_is_asked_again` ✓、9 `one_branch_waits_others_go_on`、10 `giving_up_ends_with_what_there_is`。
- —。红 `cargo nextest run -p agent-flow --test flow story:: rework_policy::`。绿 同命令。

### P15-F23

**随机模拟，改图、批量、循环** · 批 2B · tests · M · 54 轮 · 定复 · [原件 L653](../../tasks/p15-2b-flow.json#L653) · 原批 2B

- 设计 [模块 7.4](10-modules.md#L497)，[读](../../tasks/p15-2b-flow.json#L665) `flow-12`、`flow-8-3`、`flow-8-2`、`flow-6-4`。F-106 其余部分，带改图、map、loop 的图上再查 J1 到 J15，加 J16。F-114 的名单也在这里再比一遍。
- 卡约 随机执行图修改、展开和循环后校验输入绑定、旧补丁重提与保留项，注入破坏须命中不变量。拒绝 保留已完成标记却丢掉其对应输入版本。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 8 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) GRA-06、LOOP-03。片 graph-2B。功能点名 —，例名反查 —，场景 —。

**保留理由**　世界太温和，产品真漏一条规矩，三百个种子也碰不到。用 `crash_between_patch_and_redo` 锁住“重折，照 todo 补”的实际结果。与 `sim_graph_300_seeds_hold` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 保留已完成标记却丢掉其对应输入版本 仍能过，重开此卡断言与实跑证据。

- 等 P15-F15、P15-F21、P15-F24、P15-F26。隐式等 P15-G06。解锁 P15-X13。
- [上游](../../tasks/p15-2b-flow.json#L705) `world` ← P15-F21、`Choices` ← P15-G03、`patch` ← P15-F15、`proptest`。直接使用者 —。
- 写集 edits `crates/agent-flow/tests/common/world.rs`。tests `crates/agent-flow/tests/flow/sim_graph.rs`。[change](../../tasks/p15-2b-flow.json#L710) 1 项，[write](../../tasks/p15-2b-flow.json#L712) 0 项。
- 整卡附项 [evidence](../../tasks/p15-2b-flow.json#L701) 1。[挑战 3](../../tasks/_p15-challenges.json#L239)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-flow.json#L713) 1=1,5、2=2,3、3=4、4=6、5=7,8。[点名](../../tasks/p15-2b-flow.json#L666) 1 `sim_graph_300_seeds_hold`、2 `untouched_done_steps_start_once`、3 `done_steps_match_their_input`、4 `worklist_equals_full_scan_with_loops`、5 `taken_stale_patch_equals_resubmitted`、6 `crash_between_patch_and_redo`、7 `losing_kept_turns_j10_red`、8 `stale_rules_broken_turn_red`。
- —。红 `cargo nextest run -p agent-flow --test flow sim_graph::`。绿 同命令。

### P15-F24

**循环、子流程** · 批 2B · 无 kind · L · 36 轮 · 组定控复 · [原件 L275](../../tasks/p15-2b-flow.json#L275) · P15-G03 前定边界，批 2B 验

- 设计 [模块 7.3](10-modules.md#L485)，[读](../../tasks/p15-2b-flow.json#L287) `flow-6-4`、`flow-6-1`、`flow-6-3`、`flow-9-3`、`flow-8-3`。F-56、F-63、F-64。9.3 的 loop 那半。一步交出来的图 F-118，C27。流程的参数补默认值 F-119。开新一轮先收上一轮的等待（F-45）。
- 卡约 循环失败带回末轮结果，轮询允许相同输出，重试重置计时且子图仅开一次。拒绝 沿用失败轮的截止时间使新尝试立即超时。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 26 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) LOOP-03、GRA-03。片 graph-2B。功能点名 17.2，例名反查 17.2，场景 —。

**另审增量**　原约　name_or_graph_exactly_one 只保证具名子流程和结果图二选一。预定义循环另有上限。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。以下严格规则只在另审通过、许可约束可在纯图层持久回放时适用。首选沿用原图层输出、由 P15-R34 和 P15-R33 接住，不能吞掉 Ask。允许锁定版本的子流程与已声明有限循环。按运行约束区分具名子流程和上游结果生成图，嵌套各层不得重新放宽。理由与反例　统一禁掉 Expand 会同时误杀合法子流程，放开 Expand 又接受运行中注入的新图。
**验收差异**　`review_f24_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。预定义子流程在 map 中可按原版执行，循环到达条件即停。将内层替换为返回图时受限分支不展开，重放已准许的展开不触发第二次执行。取证 `crates/agent-flow/tests/flow/loop_step.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-F17。隐式等 P15-G06。解锁 P15-D13、P15-F20、P15-F23、P15-F26、P15-R33、P15-W04、P15-X13、P15-X17。
- [上游](../../tasks/p15-2b-flow.json#L398) `expand` ← P15-F17、`eval` ← P15-F04、`judge` ← P15-F10、`stuck` ← P15-F12、`drops` ← P15-F08。直接使用者 P15-W04、P15-F26。
- 写集 owns `crates/agent-flow/src/decide/round.rs`。edits `crates/agent-flow/src/graph.rs`、`crates/agent-flow/src/schema.rs`。tests `crates/agent-flow/tests/flow/loop_step.rs`、`crates/agent-flow/tests/flow/subflow.rs`。[change](../../tasks/p15-2b-flow.json#L404) 2 项，[write](../../tasks/p15-2b-flow.json#L407) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-flow.json#L395) 2。[挑战 5](../../tasks/_p15-challenges.json#L240)。外环[主责 / by](goal-outer.md) 0 / 17。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-flow.json#L409) 1=1,2,3,4,5,6,7、2=8,23,24,25,9,26、3=13,14,15、4=10,11,16、5=21,12、6=20,17,18,19、7=22。[点名](../../tasks/p15-2b-flow.json#L288) 1 `loop_order_round_failed`、2 `loop_order_until_met`、3 `loop_order_full_without_until`、4 `loop_order_stuck`、5 `loop_order_full`、6 `loop_order_next_round`、7 `poll_loop_same_output_not_stuck`、8 `loop_reopened`、9 `loop_body_change_waits_next_round`、10 `subflow_runs_and_returns`、11 `subflow_that_cannot_run`、12 `subflow_inputs_change_needs_no_fetch`、13 `container_timeout_keeps_last_output`、14 `container_own_limit_asks`、15 `container_rework_keeps_its_round` ✓、16 `expand_twice_across_crash`、17 `step_graph_opens_with_its_order`、18 `bad_step_graph_goes_back_to_its_maker`、19 `step_graph_is_not_opened_twice`、20 `name_or_graph_exactly_one`、21 `subflow_inputs_are_filled_and_checked`、22 `expand_vectors_match`、23 `loop_retry_opens_a_new_round`、24 `retried_loop_gets_all_its_rounds_again`、25 `retried_loop_gets_a_fresh_clock`、26 `new_round_and_timeout_give_up_waits_inside`。
- —。红 `cargo nextest run -p agent-flow --test flow loop_step:: subflow::`。绿 同命令。

### P15-F26

**做到一半有新情况，问一次再接着走** · 批 2B · 无 kind · M · 40 轮 · 定控复 · [原件 L72](../../tasks/p15-2b-flow.json#L72) · P15-G03 前定边界，批 2B 验

- 设计 [模块 7.2](10-modules.md#L464)，[读](../../tasks/p15-2b-flow.json#L84) `flow-9-2`、`flow-6-1`、`flow-7`、`flow-8-1`。F-116、F-117。news(state) 写在 todo.rs。
- 卡约 收集新情况后在安全边界等待一次重规划，末步不抢先结束，超次数继续执行。拒绝 批量对象尚未停稳便逐条触发重规划。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 11 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) GRA-06、GRA-07。片 graph-2B。功能点名 —，例名反查 —，场景 —。

**另审增量**　原约　fourth_news_does_not_stop_the_task 原例要求 replans 为零不发新情况询问，补丁答复另有版本和序号。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。以下严格规则只在另审通过、许可约束可在纯图层持久回放时适用。首选沿用原图层输出、由 P15-R34 和 P15-R33 接住，不能吞掉 Ask。严格模式抑制待处理 news 的重规划需求，保留原报告及可见说明，不把旧的重规划答复应用到当前受限定义。理由与反例　只拒绝最终补丁会让末步或 map 下游永远等一条永远不会发出的答复。
**验收差异**　`review_f26_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。固定图末步和批量项报告 news，事件仍可追溯，零 Ask Replan，下游正常完成或按必需条件停。原模式一个批次一次询问，重启不重改。取证 `crates/agent-flow/tests/flow/news.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-F17、P15-F24、P15-F25。隐式等 P15-G06。解锁 P15-F20、P15-F22、P15-F23、P15-M22、P15-R33、P15-X13。
- [上游](../../tasks/p15-2b-flow.json#L137) `patch` ← P15-F25、`round` ← P15-F24、`derive` ← P15-F08、`News` ← P15-G03。直接使用者 P15-F20、P15-F22、P15-R33。
- 写集 edits `crates/agent-flow/src/evolve.rs`、`crates/agent-flow/src/ready.rs`、`crates/agent-flow/src/decide/settle.rs`、`crates/agent-flow/src/todo.rs`、`crates/agent-flow/src/decide/patch.rs`。tests `crates/agent-flow/tests/flow/news.rs`。[change](../../tasks/p15-2b-flow.json#L142) 5 项，[write](../../tasks/p15-2b-flow.json#L148) 0 项。
- 整卡附项 [benign](../../tasks/p15-2b-flow.json#L133) 2、[evidence](../../tasks/p15-2b-flow.json#L134) 1。[挑战 4](../../tasks/_p15-challenges.json#L242)。外环[主责 / by](goal-outer.md) 0 / 5。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-flow.json#L149) 1=1,7、2=5,9,11、3=2,3、4=6、5=4,8,10。[点名](../../tasks/p15-2b-flow.json#L85) 1 `news_holds_the_next_step_until_answered`、2 `one_question_for_a_whole_batch`、3 `news_inside_a_loop_or_a_two_step_item_does_not_stop_it`、4 `patch_with_news_adds_two_branches`、5 `last_step_with_news_does_not_end_the_task`、6 `failed_step_goes_the_other_way`、7 `empty_patch_needs_news`、8 `conflict_leaves_the_question_open`、9 `fourth_news_does_not_stop_the_task`、10 `answering_twice_changes_the_graph_once`、11 `no_news_changes_nothing` ✓。
- linux。红 `cargo nextest run -p agent-flow --test flow news::`。绿 同命令。
