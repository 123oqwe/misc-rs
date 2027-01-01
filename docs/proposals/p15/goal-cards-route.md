# route · 32 张主记录

[首页](goal.md) · [字段规则与全卡索引](goal-index.md) · [执行模板](goal-execute.md) · [依赖](goal-schedule.md) · [专题](goal-components.md)

取 c5a21d0。条目中的“验收差异”是审议编号，纠正文义优先沿用原例，提议增量未生效。按原文件内 cases 从 1 开始，施工一栏左边为步骤，右边为用例位置，✓ 为原 expect: pass。点原件看完整输入和步骤，不以转述重写期望。

### P15-M01

**模型资料和费用** · 批 1 · 无 kind · M · 5 轮 · 选控 · [原件 L6](../../tasks/p15-1-route.json#L6) · 原批 1

- 设计 [模块 10.2](10-modules.md#L764)，[读](../../tasks/p15-1-route.json#L18) `route-5-1`、`route-5-2`、`route-2-2`、`base-15-3`、`00-8`。M-17、M-59 到 M-65（M-61 只加两条 Claude，M-63 的 usage::{priced_as, charged, basis}）、M-149 的记账。ledger.md L-158 的 usage::{out_cap, bound}。
- 卡约 模型切换和长缓存命中后对照实际应答方、厂商报价和未知价格标识。拒绝 把缺价格项自动当作免费。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 2，例 [models.toml](../../../crates/agent-std/models.toml)。测试 20 例登记，已有精确测试路径 1。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) MOD-04、MOD-13。片 wire-1。功能点名 07.4，例名反查 07.4，场景 —。

**只补验收**　原约　模型能力说明含 tools 与 parallel_tools，计费按实际应答方。建议补入 cases 和对应施工组。保留字段语义，能力项只表示协议支持。明确执行并发仍受宿主约束。理由与反例　把模型支持标志解释成调度许可会使单轮和实际并发混淆。
**验收差异**　`review_m01_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。只验能力表能表达 tools=true、parallel_tools=false，缺省与显式值按原约。真实单次委派交 P15-A04、P15-M36 和 P15-X16 的相应层。取证 `crates/agent-std/tests/route/provider_catalog.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 —。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-B11、P15-B34、P15-L04、P15-L05、P15-M06、P15-M07、P15-M08、P15-M13、P15-M14、P15-M17、P15-X06。
- [上游](../../tasks/p15-1-route.json#L105) `cost_micros`、`parse`、`CacheTtl` ← P15-G02、`reqwest`。直接使用者 P15-B11、P15-L04、P15-L05、P15-M06、P15-M07、P15-M08、P15-M13、P15-M14、P15-M17、P15-M23、P15-M29、P15-M32。
- 写集 owns `crates/agent-std/src/provider/catalog.rs`。edits `crates/agent-std/models.toml`、`crates/agent-std/src/provider/usage.rs`。tests `crates/agent-std/tests/route/provider_catalog.rs`、`crates/agent-std/tests/provider_usage.rs`。[change](../../tasks/p15-1-route.json#L110) 3 项，[write](../../tasks/p15-1-route.json#L114) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-route.json#L102) 3。[挑战 3](../../tasks/_p15-challenges.json#L289)。外环[主责 / by](goal-outer.md) 0 / 4。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-route.json#L116) 1=2,1,3,4,17,18、2=5、3=19,20、4=7,8,6、5=9,10,11、6=12,15,16,13,14。[点名](../../tasks/p15-1-route.json#L19) 1 `every_key_known_or_unsure`、2 `builtin_has_new_entries_and_keeps_old`、3 `checked_today_values_are_written`、4 `missing_caps_mean_no_except_tools` ✓、5 `effort_levels_default_and_clamp`、6 `tiered_price_example` ✓、7 `one_hour_cache_writes_cost_double`、8 `long_cache_writes_use_the_entry_rate`、9 `served_by_prices_the_answering_model`、10 `a_stranger_answering_is_kept_by_name`、11 `dated_id_is_the_same_model`、12 `reported_cost_beats_the_table`、13 `missing_usage_is_guessed_not_zero`、14 `output_cap_is_what_is_really_sent`、15 `unpriced_is_unknown_not_free` ✓、16 `unknown_price_model_runs` ✓、17 `bad_tier_names_line` ✓、18 `phase1_models_toml_still_loads` ✓、19 `small_model_is_same_vendor_same_key`、20 `offered_drops_unnamed_pack_models`。
- —。红 `cargo nextest run -p agent-std --features testkit --test provider_usage && cargo nextest run -p agent-std --features testkit --test route provider_catalog::`。绿 同命令。

### P15-M03

**报错翻成十六种** · 批 1 · 无 kind · M · 8 轮 · 扩替控 · [原件 L124](../../tasks/p15-1-route.json#L124) · 原批 1

- 设计 [模块 10.1](10-modules.md#L749)，[读](../../tasks/p15-1-route.json#L136) `route-4-1`、`runner-6-5`、`flow-9-1`、`00-6`。M-39 到 M-41。http::Reply 多交出响应头。现有断言不动。
- 卡约 从原始错误和重启日志分别判定错误类型与恢复时间，结果一致。拒绝 把余额不足统一当成可短时重试的限流。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 2，例 [classify.rs](../../../crates/agent-std/src/provider/classify.rs)。测试 11 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) MOD-06。片 wire-1。功能点名 07.3，例名反查 07.3，场景 —。

**保留理由**　先后次序对着九个样例凑出来，两三种头一起来就取错那个时刻。用 `only_last_bracket_counts` 锁住“told::read，① a &#91;billing&#93; b &#91;other&#93;。② x &#91;foo&#93; y &#91;bad_output&#93;。③ x &#91;quota until soon&#93;。④ plain text”的实际结果。与 `old_classify_assertions_unchanged` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 把余额不足统一当成可短时重试的限流 仍能过，重开此卡断言与实跑证据。

- 等 —。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-M04、P15-M17、P15-R15、P15-X06。
- [上游](../../tasks/p15-1-route.json#L187) `classify`、`retry_after_ms`、`jiff`、`after_fail` ← P15-G04。直接使用者 P15-M04、P15-M06、P15-M07、P15-R15、P15-M17、P15-M29、P15-M37。
- 写集 owns `crates/agent-std/src/provider/told.rs`、`crates/agent-runner/src/route/fail.rs`。edits `crates/agent-std/src/provider/classify.rs`、`crates/agent-std/src/provider/http.rs`。tests `crates/agent-std/tests/route/provider_told.rs`、`crates/agent-runner/tests/route/route_fail.rs`。[change](../../tasks/p15-1-route.json#L192) 2 项，[write](../../tasks/p15-1-route.json#L195) 2 项。
- 整卡附项 [benign](../../tasks/p15-1-route.json#L184) 1。[挑战 6](../../tasks/_p15-challenges.json#L290)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-route.json#L198) 1=1,2、2=6,7、3=5,11、4=8,9,10、5=4,3。[点名](../../tasks/p15-1-route.json#L137) 1 `marks_roundtrip`、2 `only_last_bracket_counts`、3 `after_fail_translates_every_class` ✓、4 `after_fail_reads_the_mark`、5 `vendor_words_give_the_right_class`、6 `recovery_time_first_readable_wins`、7 `recovery_time_out_of_range_ignored`、8 `long_wait_becomes_a_quota_mark`、9 `spend_and_billing_marks`、10 `only_a_missing_model_is_missing_cap`、11 `old_classify_assertions_unchanged` ✓。
- —。红 `cargo nextest run -p agent-std --features testkit --test route provider_told:: && cargo nextest run -p agent-runner --features testkit --test route route_fail::`。绿 同命令。

### P15-M04

**共用冷却和调用记录** · 批 1 · 无 kind · L · 9 轮 · 选控 · [原件 L205](../../tasks/p15-1-route.json#L205) · 原批 1

- 设计 [模块 10.2](10-modules.md#L764)，[读](../../tasks/p15-1-route.json#L217) `route-4-2`、`route-13-2`、`00-6`、`04-1`。M-44 到 M-48、M-132 的写。断电两例。
- 卡约 多进程共用冷却状态，到期每个进程先放一个、成了再放别的，并写调用记录。拒绝 各进程各记各的冷却照发，或到时把等着的一齐放出去，重复触发限流。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 24 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) BUD-06、MOD-06。片 wire-1。功能点名 07.3，例名反查 07.3，场景 —。

**保留理由**　单个动作都对，几种原因、几个条目叠在一起时停短了、放早了。用 `half_written_cooldown_file_is_ignored` 锁住“Calls::open 这个目录，enter(e1)，再 told 一次限额，重开”的实际结果。与 `exactly_two_minutes_is_waited` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 各进程各记各的冷却照发，或到时把等着的一齐放出去，重复触发限流 仍能过，重开此卡断言与实跑证据。

- 等 P15-M03。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-B15、P15-M06、P15-M07、P15-M08、P15-M27、P15-M37、P15-X06。
- [上游](../../tasks/p15-1-route.json#L321) `mark` ← P15-M03、`retry`、`rename_replace`、`抢 cooldowns.lock。进程死了系统放锁`、`tokio`、`FakeClock`。直接使用者 P15-B12、P15-B13、P15-B15、P15-M06、P15-M07、P15-M08、P15-M18、P15-M27、P15-M29、P15-M37。
- 写集 owns `crates/agent-std/src/provider/calls.rs`。tests `crates/agent-std/tests/route/provider_calls.rs`。[change](../../tasks/p15-1-route.json#L328) 0 项，[write](../../tasks/p15-1-route.json#L329) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-route.json#L318) 4。[挑战 7](../../tasks/_p15-challenges.json#L291)。外环[主责 / by](goal-outer.md) 0 / 5。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-route.json#L331) 1=9,7,8、2=2,5,3,4,6,23、3=1,11,12、4=10,13,14、5=15,16,20,19,22,21、6=17,18、7=24。[点名](../../tasks/p15-1-route.json#L218) 1 `ten_calls_one_429_one_probe`、2 `enter_waits_short_cooldown_and_says_so`、3 `long_cooldown_returns_without_waiting`、4 `bad_key_or_no_credit_is_not_waited_out`、5 `exactly_two_minutes_is_waited`、6 `cancel_while_waiting_returns_cancelled`、7 `other_model_same_account_not_blocked`、8 `spend_cap_blocks_the_whole_account`、9 `how_long_each_reason_waits`、10 `three_disconnects_in_a_row_cool_down`、11 `cap_halves_after_429_and_grows_back`、12 `never_limited_has_no_cap` ✓、13 `waiting_counts_into_the_retry_budget`、14 `without_cooldown_keeps_six_attempts` ✓、15 `second_process_sees_the_cooldown`、16 `two_writers_keep_both_cooldowns`、17 `clear_reaches_the_other_process`、18 `key_changed_frees_every_account_that_uses_it`、19 `half_written_cooldown_file_is_ignored`、20 `quota_cooldown_survives_restart`、21 `auth_cooldown_stays_in_memory`、22 `locked_file_falls_back_to_memory`、23 `quota_wakes_at_reset`、24 `done_appends_one_short_line`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test route provider_calls::`。绿 同命令。

### P15-M05

**来源行、材料包装、格式清洗** · 批 1 · 无 kind · M · 8 轮 · 扩替控 · [原件 L340](../../tasks/p15-1-route.json#L340) · 原批 1

- 设计 [模块 10.1](10-modules.md#L749)，[读](../../tasks/p15-1-route.json#L352) `route-6-2`、`route-9-2`、`base-5-1`、`00-5`、`route-5-1`。M-70、M-72、M-102、M-103 的函数、M-147、M-159、M-160。改 B-173 列的那几行旧断言。
- 卡约 模型实收内容中材料来源边界完整，单个错误工具不阻断其他工具。拒绝 网页内容可提前结束材料区并冒充用户原话。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 5，例 [shape.rs](../../../crates/agent-std/src/provider/shape.rs)。测试 22 例登记，已有精确测试路径 3。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) MOD-03、CTX-02。片 wire-1。功能点名 08.2，例名反查 08.2，场景 —。

**保留理由**　结尾标记换个写法就能从资料里逃出去，或者转义时把正文改坏了。用 `tool_with_a_top_level_union_is_flattened` 锁住“schema::tool 各过一遍”的实际结果。与 `free_form_schema_still_works` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 网页内容可提前结束材料区并冒充用户原话 仍能过，重开此卡断言与实跑证据。

- 等 —。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-B53、P15-M06、P15-M07、P15-M14、P15-T08、P15-X06。
- [上游](../../tasks/p15-1-route.json#L447) `replay_thinking`、`client`、`Cleaned` ← P15-G02、`FakeModelServer`、`serde_json`。直接使用者 P15-B53、P15-M06、P15-M07、P15-M14、P15-T06、P15-T08、P15-M16、P15-M20、P15-M30、P15-V13、P15-W02、P15-W05、P15-C36。
- 写集 owns `crates/agent-std/src/provider/schema.rs`。edits `crates/agent-std/src/provider/shape.rs`、`crates/agent-std/src/provider/anthropic.rs`、`crates/agent-std/src/provider/openai_compat.rs`、`crates/agent-std/tests/provider_anthropic.rs`、`crates/agent-std/tests/provider_openai_compat.rs`。tests `crates/agent-std/tests/route/provider_schema.rs`、`crates/agent-std/tests/provider_shape.rs`、`crates/agent-std/tests/mutation_gap_300_provider.rs`、`crates/agent-std/tests/mutation_gap_307_309.rs`。[change](../../tasks/p15-1-route.json#L453) 5 项，[write](../../tasks/p15-1-route.json#L459) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-route.json#L444) 6。[挑战 6](../../tasks/_p15-challenges.json#L292)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-route.json#L461) 1=1,2,6、2=3、3=4,5、4=7,8、5=17,19,20,18、6=9,10,11,21,22、7=15,16、8=12、9=13,14。[点名](../../tasks/p15-1-route.json#L353) 1 `schema_keywords_are_cleaned`、2 `nullable_and_oneof_become_anyof`、3 `limits_move_into_description`、4 `recursive_schema_goes_into_the_prompt`、5 `free_form_schema_still_works`、6 `conforming_schema_is_left_alone`、7 `tool_with_a_top_level_union_is_flattened`、8 `good_tool_schema_keeps_its_bytes`、9 `extension_message_gets_a_source_line`、10 `image_placeholder_names_the_entry`、11 `images_come_back_on_a_model_that_sees` ✓、12 `redirect_to_another_host_is_not_followed` ✓、13 `one_bad_tool_does_not_stop_the_chat`、14 `other_bad_requests_are_reported_as_before`、15 `entry_prompt_follows_the_model`、16 `two_thousand_byte_prompt_is_sent_whole`、17 `material_wraps_with_from_and_ref`、18 `own_words_leave_the_material_out`、19 `material_cannot_be_closed_from_inside`、20 `material_cannot_be_escaped_from_the_url`、21 `a_picture_it_cannot_take_is_not_blamed_on_the_model`、22 `a_picture_left_out_says_why`。
- —。红 `cargo nextest run -p agent-std --features testkit --test provider_shape --test mutation_gap_300_provider --test mutation_gap_307_309 --test provider_anthropic --test provider_openai_compat && cargo nextest run -p agent-std --features testkit --test route provider_schema::`。绿 同命令。

### P15-M06

**anthropic 补齐** · 批 1 · 无 kind · L · 11 轮 · 扩替控 · [原件 L473](../../tasks/p15-1-route.json#L473) · 原批 1

- 设计 [模块 10.1](10-modules.md#L749)，[读](../../tasks/p15-1-route.json#L485) `route-6-2`、`route-4-1`、`base-5-1`、`00-5`、`route-4-2`。M-39、M-41、M-43 接到报错上，M-42、M-63 的那行诊断和实际花费、M-69、M-71、M-143、M-148、M-149。旧请求逐字节不变。
- 卡约 核对供应商实收格式、工具、缓存请求及流中断后的实际用量。拒绝 中途断流就丢弃已经上报的费用。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 2，例 [anthropic.rs](../../../crates/agent-std/src/provider/anthropic.rs)。测试 20 例登记，已有精确测试路径 2。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) MOD-03。片 wire-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　max_tokens 和缓存断点只有样例那几格对，low、正好 32000、tail 是 3 时错。用 `schema_failure_twice_is_bad_output` 锁住“调一次”的实际结果。与 `old_requests_byte_identical` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 中途断流就丢弃已经上报的费用 仍能过，重开此卡断言与实跑证据。

- 等 P15-M01、P15-M04、P15-M05。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-B12、P15-D25、P15-M14、P15-M31、P15-X06。
- [上游](../../tasks/p15-1-route.json#L572) `mark_for` ← P15-M03、`Calls` ← P15-M04、`charged` ← P15-M01、`clean` ← P15-M05、`retry`、`FakeEnd`。直接使用者 P15-D25、P15-B32、P15-B51。
- 写集 edits `crates/agent-std/src/provider/anthropic.rs`、`crates/agent-std/src/provider/anthropic_stream.rs`。tests `crates/agent-std/tests/provider_anthropic.rs`、`crates/agent-std/tests/provider_anthropic_stream.rs`。[change](../../tasks/p15-1-route.json#L579) 5 项，[write](../../tasks/p15-1-route.json#L585) 0 项。
- 整卡附项 [benign](../../tasks/p15-1-route.json#L569) 2。[挑战 6](../../tasks/_p15-challenges.json#L293)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-route.json#L586) 1=2,20,3,1、2=4、3=5,6、4=11,14,15、5=7,8、6=19、7=13、8=16,18,17、9=9,10,12。[点名](../../tasks/p15-1-route.json#L486) 1 `old_requests_byte_identical` ✓、2 `format_goes_to_output_config`、3 `named_tool_choice_becomes_a_line`、4 `max_tokens_follows_effort`、5 `tail_moves_the_cache_breakpoint`、6 `one_hour_cache_is_asked_for`、7 `schema_failure_is_sent_again_once`、8 `schema_failure_twice_is_bad_output`、9 `empty_thinking_delta_resets_idle` ✓、10 `redacted_thinking_keeps_its_place` ✓、11 `empty_key_sends_no_auth_header`、12 `cut_stream_keeps_reported_usage` ✓、13 `answer_without_usage_gets_a_guess`、14 `long_wait_429_is_tagged_and_not_retried`、15 `billing_error_is_tagged`、16 `anthropic_goes_through_calls`、17 `one_real_429_holds_the_other_session`、18 `overload_is_told_once_after_retries`、19 `provider_reported_cost_is_used`、20 `free_form_format_is_asked_in_words`。
- —。红 `cargo nextest run -p agent-std --features testkit --test provider_anthropic --test provider_anthropic_stream`。绿 同命令。

### P15-M07

**openai_compat 补齐** · 批 1 · 无 kind · L · 11 轮 · 扩替控 · [原件 L597](../../tasks/p15-1-route.json#L597) · 原批 1

- 设计 [模块 10.1](10-modules.md#L749)，[读](../../tasks/p15-1-route.json#L609) `route-6-2`、`route-6-4`、`route-4-1`、`route-4-2`、`route-6-3`。M-39、M-41、M-43 接到报错上，M-63 的那行诊断和实际花费、M-69、M-77、M-143、M-148、M-152。旧请求逐字节不变。
- 卡约 兼容协议并发工具按标识分流，核对异常响应、冷却和费用回传。拒绝 按相同工具索引合并两个不同调用。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 2，例 [openai_compat.rs](../../../crates/agent-std/src/provider/openai_compat.rs)。测试 19 例登记，已有精确测试路径 2。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) MOD-03。片 wire-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　工具调用只认样例那种编号法，网关换一种就把两个调用的参数串在一起。用 `output_tokens_but_nothing_is_bad_output` 锁住“调一次”的实际结果。与 `old_requests_byte_identical` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 按相同工具索引合并两个不同调用 仍能过，重开此卡断言与实跑证据。

- 等 P15-M01、P15-M04、P15-M05。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-B12、P15-B51、P15-D25、P15-M14、P15-M16、P15-X06、P15-X27。
- [上游](../../tasks/p15-1-route.json#L692) `mark_for` ← P15-M03、`Calls` ← P15-M04、`charged` ← P15-M01、`clean` ← P15-M05、`retry`、`call_index`。直接使用者 P15-D25、P15-M16、P15-M31。
- 写集 edits `crates/agent-std/src/provider/openai_compat.rs`、`crates/agent-std/src/provider/openai_stream.rs`。tests `crates/agent-std/tests/provider_openai_compat.rs`、`crates/agent-std/tests/provider_openai_stream.rs`。[change](../../tasks/p15-1-route.json#L699) 6 项，[write](../../tasks/p15-1-route.json#L706) 0 项。
- 整卡附项 [benign](../../tasks/p15-1-route.json#L689) 2。[挑战 5](../../tasks/_p15-challenges.json#L294)。外环[主责 / by](goal-outer.md) 0 / 6。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-route.json#L707) 1=2,18,1,5、2=3,4、3=11,10、4=6,8、5=7、6=9、7=14,16,12,17、8=13,15,19。[点名](../../tasks/p15-1-route.json#L610) 1 `old_requests_byte_identical` ✓、2 `format_uses_response_format_or_the_last_message`、3 `named_tool_choice_is_sent_or_faked`、4 `max_tokens_and_tail_add_nothing_by_default`、5 `cache_ttl_changes_nothing_elsewhere` ✓、6 `tool_index_all_zero_split_by_id`、7 `reasoning_details_are_merged_and_sent_back`、8 `output_tokens_but_nothing_is_bad_output`、9 `page_instead_of_a_stream_is_named`、10 `non_object_history_args_are_wrapped`、11 `empty_key_sends_no_auth_header`、12 `cut_stream_keeps_reported_usage` ✓、13 `long_reset_429_is_tagged_and_not_retried`、14 `insufficient_quota_is_billing`、15 `compat_goes_through_calls`、16 `provider_reported_cost_is_used`、17 `answer_without_usage_gets_a_guess`、18 `free_form_format_is_asked_in_words_too`、19 `call_line_names_timeout_and_rate_limit`。
- —。红 `cargo nextest run -p agent-std --features testkit --test provider_openai_compat --test provider_openai_stream`。绿 同命令。

### P15-M08

**选模型，硬条件和点名** · 批 1 · 无 kind · L · 13 轮 · 选替控 · [原件 L717](../../tasks/p15-1-route.json#L717) · 原批 1

- 设计 [模块 10.3](10-modules.md#L779)，[读](../../tasks/p15-1-route.json#L729) `route-2-1`、`route-1-1`、`route-4-2`、`act-6-3`、`00-9`。M-2、M-10 到 M-16、M-142、M-155、M-185，room。M-25 只接上 labels::fits，它第 2A 批才有真的，拦下的用例归 M23。2.2、2.3 也归 M23，先用主模型。
- 卡约 根据硬条件和显式候补选型，点名模型冷却时等待并报告原因。拒绝 未获许可就跨厂商发送任务。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 18 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) MOD-02、MOD-05、MOD-11。片 drive-1。功能点名 07.2、07.5，例名反查 07.2、07.5，场景 —。

**只补验收**　原约　硬条件先行，点名不可用时等待，按 first_failed_condition_is_reported 解释。建议补入 cases 和对应施工组。复用硬过滤并补发送前停用的交接。P15-M08 只测候选，实际最后检查在共享调用入口。理由与反例　候选通过与准备发送之间可能已撤权。
**验收差异**　`review_m08_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。筛选时已停厂商无候选。点名等待不自动改投。交出候选后停用时由实际发送入口联合 P15-B14 观测新请求零次。取证 `crates/agent-runner/tests/route/route_pick.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-F18、P15-L03、P15-M01、P15-M04。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-L18、P15-M23、P15-M25、P15-M27、P15-R12、P15-V13、P15-X06。
- [上游](../../tasks/p15-1-route.json#L808) `one_call` ← P15-L03、`small` ← P15-M01、`Calls` ← P15-M04、`choose` ← P15-F18、`fits` ← P15-G02、`app_with` ← P15-G04。直接使用者 P15-R12、P15-L18、P15-M23、P15-M25、P15-V13、P15-R29。
- 写集 owns `crates/agent-runner/src/route/pick.rs`。tests `crates/agent-runner/tests/route/route_pick.rs`。[change](../../tasks/p15-1-route.json#L815) 0 项，[write](../../tasks/p15-1-route.json#L816) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-route.json#L805) 5。[挑战 5](../../tasks/_p15-challenges.json#L295)。外环[主责 / by](goal-outer.md) 0 / 5。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-route.json#L818) 1=18、2=1,2,7,15、3=6、4=3,4、5=8,14、6=10,11,12,9,16,17,5、7=13。[点名](../../tasks/p15-1-route.json#L730) 1 `unknown_model_lists_known`、2 `unknown_at_name_lists_three`、3 `none_fits_lists_all`、4 `first_failed_condition_is_reported`、5 `allow_deny_and_fallback_take_vendor_and_local`、6 `exactly_fits_window_and_budget`、7 `pinned_model_always_used`、8 `pinned_cooling_waits`、9 `cooling_is_the_last_reason`、10 `unpinned_looks_for_the_next_one`、11 `other_vendor_takes_over_only_when_named`、12 `pack_model_only_when_named`、13 `third_fallback_still_used`、14 `empty_fallback_switches_nothing`、15 `at_strong_without_role_uses_main`、16 `at_small_is_not_pinned`、17 `no_labels_any_model`、18 `room_reports_the_cooldown`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test route route_pick::`。绿 同命令。

### P15-M09

**todo 工具** · 批 1 · 无 kind · S · 11 轮 · 选替组控 · [原件 L827](../../tasks/p15-1-route.json#L827) · 原批 1

- 设计 [模块 10.6](10-modules.md#L828)，[读](../../tasks/p15-1-route.json#L839) `route-8-1`、`00-8`、`00-5`。M-94。
- 卡约 更新待办后重开对照未完成项，非法更新保留整份旧表。拒绝 拒绝超长清单之前先清空已有内容。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 8 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CTX-01。片 wire-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　取的是最后一次调用、不是最后一次成功的。open_in 和 open 各写各的规矩。用 `list_comes_back_from_the_log` 锁住“从日志重开同一个会话，读 todo::open(events)”的实际结果。与 `fifty_items_accepted` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 拒绝超长清单之前先清空已有内容 仍能过，重开此卡断言与实跑证据。

- 等 —。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-D25、P15-M12、P15-R15、P15-X06。
- [上游](../../tasks/p15-1-route.json#L878) `parse_args`、`Event`、`run_tool_suite` ← P15-G02。直接使用者 P15-M12、P15-R15、P15-C48。
- 写集 owns `crates/agent-std/src/tools/todo.rs`。tests `crates/agent-std/tests/route/tools_todo.rs`。[change](../../tasks/p15-1-route.json#L882) 0 项，[write](../../tasks/p15-1-route.json#L883) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-route.json#L875) 2、[evidence](../../tasks/p15-1-route.json#L876) 1。[挑战 3](../../tasks/_p15-challenges.json#L296)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-route.json#L885) 1=1,2,4,5、2=3,6、3=7,8。[点名](../../tasks/p15-1-route.json#L840) 1 `todo_replaces_the_whole_list`、2 `done_items_are_not_open`、3 `fifty_one_items_rejected_and_old_list_kept`、4 `fifty_items_accepted`、5 `empty_list_clears`、6 `unknown_state_rejected`、7 `list_comes_back_from_the_log`、8 `todo_passes_the_tool_contract` ✓。
- —。红 `cargo nextest run -p agent-std --features testkit --test route tools_todo::`。绿 同命令。

### P15-M10

**时间行、子目录说明** · 批 1 · 无 kind · M · 10 轮 · 选替组控 · [原件 L890](../../tasks/p15-1-route.json#L890) · 原批 1

- 设计 [模块 10.6](10-modules.md#L828)，[读](../../tasks/p15-1-route.json#L902) `route-12-2`、`base-12-1`、`00-8`、`00-5`。M-128、M-129。base.md B-129。
- 卡约 跨日重开和压缩后核对时间行、目录说明出现次数与请求前缀。拒绝 重开会话每轮重复注入当天时间。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [instructions.rs](../../../crates/agent-std/src/ext/instructions.rs)。测试 12 例登记，已有精确测试路径 1。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CTX-02、CTX-07。片 wire-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　日期按 UTC 或固定差几小时算，换夏令时那天、半小时的时区差一天。用 `clock_line_not_repeated_after_restart` 锁住“同一天重开会话接着跑”的实际结果。与 `clock_keeps_prefix_bytes` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 重开会话每轮重复注入当天时间 仍能过，重开此卡断言与实跑证据。

- 等 P15-B04。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-B24、P15-M30、P15-M31、P15-X06。
- [上游](../../tasks/p15-1-route.json#L959) `Injection` ← P15-B04、`jiff`、`project_instructions`、`zone` ← P15-G02。直接使用者 P15-B24。
- 写集 owns `crates/agent-std/src/ext/clock.rs`。edits `crates/agent-std/src/ext/instructions.rs`。tests `crates/agent-std/tests/route/ext_clock.rs`、`crates/agent-std/tests/ext_instructions.rs`、`crates/agent-std/tests/route/os_clock_zone.rs`。[change](../../tasks/p15-1-route.json#L964) 2 项，[write](../../tasks/p15-1-route.json#L967) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-route.json#L955) 2、[evidence](../../tasks/p15-1-route.json#L956) 1。[挑战 4](../../tasks/_p15-challenges.json#L297)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-route.json#L969) 1=1,2,5,4、2=3、3=7,6,12、4=8,9,10,11。[点名](../../tasks/p15-1-route.json#L903) 1 `date_line_once_per_day`、2 `new_day_or_new_zone_adds_a_line`、3 `gap_over_30_minutes`、4 `clock_keeps_prefix_bytes`、5 `no_time_of_day_in_the_line`、6 `real_clock_reads_this_machines_zone` ✓、7 `clock_line_not_repeated_after_restart`、8 `subdirectory_instructions_injected_once`、9 `long_instructions_are_truncated_and_say_so`、10 `instructions_come_back_after_compaction`、11 `shell_only_directory_adds_nothing` ✓、12 `clock_passes_the_extension_contract` ✓。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test ext_instructions && cargo nextest run -p agent-std --features testkit --test route ext_clock:: os_clock_zone::`。绿 同命令。

### P15-M12

**压缩，钉住和检查** · 批 1 · 无 kind · M · 15 轮 · 选替组控 · [原件 L975](../../tasks/p15-1-route.json#L975) · 原批 1

- 设计 [模块 10.6](10-modules.md#L828)，[读](../../tasks/p15-1-route.json#L987) `route-10`、`route-9-1`、`base-11`。M-110 到 M-112 的纯函数。compact.md 照 M-111 改写。
- 卡约 多次压缩后逐项核对用户原话与限制，拒绝虚构路径和缺节摘要。拒绝 把外部材料混进用户指令固定区。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [compact.md](../../../crates/agent-std/prompts/compact.md)。测试 13 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CTX-04。片 setup-1。功能点名 08.4，例名反查 08.4，场景 —。

**保留理由**　每条一样长时放得对，长短不一时多放一条、漏掉最新的，或截坏一个汉字。用 `invented_path_fails_check` 锁住“check”的实际结果。与 `only_user_origin_is_pinned` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 把外部材料混进用户指令固定区 仍能过，重开此卡断言与实跑证据。

- 等 P15-M09。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-M13、P15-X06。
- [上游](../../tasks/p15-1-route.json#L1046) `open_in` ← P15-M09、`Label` ← P15-G02、`regex`、`ModelMessage`。直接使用者 P15-M13。
- 写集 owns `crates/agent-std/src/compact/pins.rs`、`crates/agent-std/src/compact/check.rs`。edits `crates/agent-std/prompts/compact.md`。tests `crates/agent-std/tests/route/compact_pins.rs`。[change](../../tasks/p15-1-route.json#L1051) 1 项，[write](../../tasks/p15-1-route.json#L1053) 2 项。
- 整卡附项 [benign](../../tasks/p15-1-route.json#L1043) 2。[挑战 3](../../tasks/_p15-challenges.json#L298)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-route.json#L1056) 1=1,2,3、2=4,5,6、3=7、4=8,10,11,12,13、5=9。[点名](../../tasks/p15-1-route.json#L988) 1 `pinned_block_copies_user_words`、2 `only_user_origin_is_pinned`、3 `pins_respect_both_caps`、4 `brief_sections_and_state_are_kept`、5 `injected_memory_ids_kept`、6 `skill_in_use_is_named_after_compaction`、7 `limits_survive_three_compactions`、8 `good_summary_passes_the_check`、9 `prompt_and_check_ask_for_the_same_sections`、10 `invented_path_fails_check`、11 `missing_section_or_reference_fails`、12 `thirty_percent_boundary`、13 `unfinished_answer_fails`。
- —。红 `cargo nextest run -p agent-std --features testkit --test route compact_pins::`。绿 同命令。

### P15-M13

**压缩，阶梯、分块、退回** · 批 1 · 无 kind · M · 16 轮 · 选替组控 · [原件 L1063](../../tasks/p15-1-route.json#L1063) · 原批 1

- 设计 [模块 10.6](10-modules.md#L828)，[读](../../tasks/p15-1-route.json#L1075) `route-10`、`route-9-3`、`00-8`、`base-5-1`。M-112 到 M-117，含 compact::note。登记时换成阶梯。断电一例。
- 卡约 按可见权限逐档压缩并校验，失败后机械回退且旧日志可恢复。拒绝 为节约费用将敏感内容发给没有查看权的小模型。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 2，例 [registration.rs](../../../crates/agent-std/src/registration.rs)。测试 16 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CTX-04。片 setup-1。功能点名 08.4，例名反查 08.4，场景 —。

**保留理由**　压缩线和切点只在 200000 的窗口上算得对，小窗口、大窗口压晚了或留错了。用 `crash_during_compaction_keeps_log` 锁住“各自重开会话”的实际结果。与 `short_session_never_compacts` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 为节约费用将敏感内容发给没有查看权的小模型 仍能过，重开此卡断言与实跑证据。

- 等 P15-B18、P15-M01、P15-M12。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-B34、P15-D25、P15-M31、P15-S02、P15-X06。
- [上游](../../tasks/p15-1-route.json#L1147) `SummaryCompactor`、`pinned` ← P15-M12、`small` ← P15-M01、`of` ← P15-G02、`fits` ← P15-G02、`run_compactor_suite` ← P15-G02。直接使用者 P15-B34、P15-S02、P15-M25、P15-M31。
- 写集 owns `crates/agent-std/src/compact/ladder.rs`。edits `crates/agent-std/src/registration.rs`、`crates/agent-std/src/store/jsonl_log.rs`。tests `crates/agent-std/tests/route/compact_ladder.rs`。[change](../../tasks/p15-1-route.json#L1154) 2 项，[write](../../tasks/p15-1-route.json#L1157) 1 项。
- 整卡附项 [benign](../../tasks/p15-1-route.json#L1143) 3、[evidence](../../tasks/p15-1-route.json#L1144) 1。[挑战 6](../../tasks/_p15-challenges.json#L299)。外环[主责 / by](goal-outer.md) 0 / 6。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-route.json#L1159) 1=1,2、2=3,4,5,16,8、3=6、4=7、5=9、6=10,11、7=12,13,15、8=14。[点名](../../tasks/p15-1-route.json#L1076) 1 `short_session_never_compacts`、2 `recent_tail_is_kept_unless_forced`、3 `small_model_down_uses_main`、4 `failed_check_is_retried_with_the_problems`、5 `summary_goes_only_to_a_model_that_may_see_it`、6 `both_models_down_is_mechanical`、7 `erased_text_leaves_a_plain_summary`、8 `cancel_stops_with_an_error`、9 `oversized_material_is_summarised_in_parts`、10 `too_long_after_every_step_says_so`、11 `larger_model_exists_is_not_an_error`、12 `crash_during_compaction_keeps_log`、13 `summary_compactor_passes_the_contract` ✓、14 `note_says_before_and_after`、15 `old_compact_tests_unchanged` ✓、16 `cheap_model_of_the_same_key_summarises`。
- —。红 `cargo nextest run -p agent-std --features testkit --test route compact_ladder::`。绿 同命令。

### P15-M14

**附件进上下文** · 批 2A · 无 kind · M · 33 轮 · 扩替控 · [原件 L6](../../tasks/p15-2a-route.json#L6) · 原批 2A

- 设计 [模块 10.1](10-modules.md#L749)，[读](../../tasks/p15-2a-route.json#L18) `route-12-1`、`route-5-1`、`act-6-3`、`base-5-1`、`00-5`。M-60 的图片上限、M-125 到 M-127，含 catalog::seeing。
- 卡约 附件进入请求前检查可见性并合计限制预算，超限文件仅列标题路径，损坏表格仍可定位。拒绝 逐个附件分别分配上下文五分之一。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 3，例 [image.rs](../../../crates/agent-std/src/provider/image.rs)。测试 11 例登记，已有精确测试路径 1。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CTX-06。片 labels-2A-2。功能点名 —，例名反查 —，场景 —。

**保留理由**　数值列当成字比大小，97 比 100 大。带引号、带逗号的格子把列数错开。用 `broken_csv_still_attached` 锁住“放进上下文”的实际结果。与 `small_file_is_whole` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 逐个附件分别分配上下文五分之一 仍能过，重开此卡断言与实跑证据。

- 等 P15-B12、P15-M01、P15-M05、P15-M06、P15-M07、P15-P14、P15-T10。隐式等 P15-G05。解锁 P15-M16、P15-M30、P15-M35、P15-T11、P15-X09。
- [上游](../../tasks/p15-2a-route.json#L69) `size` ← P15-T10、`open_held` ← P15-G02、`image_not_shown` ← P15-M05、`offered` ← P15-M01、`fits` ← P15-P14、`image_info`。直接使用者 P15-T11、P15-M16、P15-M30、P15-M35、P15-M37。
- 写集 owns `crates/agent-std/src/provider/attach.rs`。edits `crates/agent-std/src/provider/image.rs`、`crates/agent-std/src/provider/catalog.rs`、`crates/agent-std/src/provider/anthropic.rs`、`crates/agent-std/src/provider/openai_compat.rs`。tests `crates/agent-std/tests/route/provider_attach.rs`、`crates/agent-std/tests/provider_image.rs`。[change](../../tasks/p15-2a-route.json#L76) 4 项，[write](../../tasks/p15-2a-route.json#L81) 1 项。
- 整卡附项 [benign](../../tasks/p15-2a-route.json#L66) 1。[挑战 4](../../tasks/_p15-challenges.json#L300)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-route.json#L83) 1=1,3,4、2=5,7、3=6、4=9、5=8,2、6=11、7=10。[点名](../../tasks/p15-2a-route.json#L19) 1 `every_attachment_has_a_header_line`、2 `dropped_files_reach_the_chat_request`、3 `small_file_is_whole`、4 `long_text_keeps_head_and_tail`、5 `csv_gets_a_table_summary`、6 `office_and_audio_files_are_named_only`、7 `broken_csv_still_attached`、8 `images_over_the_limits_become_placeholders`、9 `model_without_eyes_is_told_about_view`、10 `seeing_prefers_the_same_key_then_cheaper`、11 `attachments_share_at_most_a_fifth`。
- —。红 `cargo nextest run -p agent-std --features testkit --test provider_image && cargo nextest run -p agent-std --features testkit --test route provider_attach::`。绿 同命令。

### P15-M34

**ask_user** · 批 2A · 无 kind · M · 37 轮 · 选替组控 · [原件 L92](../../tasks/p15-2a-route.json#L92) · 原批 2A

- 设计 [模块 10.6](10-modules.md#L828)，[读](../../tasks/p15-2a-route.json#L104) `route-8-1`、`ledger-7-1`、`ledger-7-4`、`runner-6-5`、`00-8`。M-88 到 M-93、M-144。
- 卡约 提问生成唯一待办并释放等待，答案压缩后仍送达，普通肯定回复不授予权限。拒绝 把对问题的回答自动当作工具批准。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 17 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) GOAL-02。片 drive-2A。功能点名 06.2，例名反查 06.2，场景 —。

**保留理由**　待办的键只用问题的字拼，同一句问两次就并成一条。或只用调用号，两个会话串了。用 `crash_after_ask_no_duplicate` 锁住“重开，同一个调用再执行一次”的实际结果。与 `notify_does_not_hold_the_step` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 把对问题的回答自动当作工具批准 仍能过，重开此卡断言与实跑证据。

- 等 P15-L07、P15-L09、P15-R30。隐式等 P15-G05。解锁 P15-D43、P15-P16、P15-X09、P15-X13。
- [上游](../../tasks/p15-2a-route.json#L180) `ask` ← P15-L07、`sweep` ← P15-L09、`finish` ← P15-R30、`submit` ← P15-R17、`check` ← P15-G05、`tell` ← P15-G04。直接使用者 P15-P16。
- 写集 owns `crates/agent-runner/src/tools/ask_user.rs`。tests `crates/agent-runner/tests/route/ask_user.rs`、`crates/agent-runner/tests/route/crash_ask_user.rs`。[change](../../tasks/p15-2a-route.json#L187) 0 项，[write](../../tasks/p15-2a-route.json#L188) 1 项。
- 整卡附项 [benign](../../tasks/p15-2a-route.json#L176) 3、[evidence](../../tasks/p15-2a-route.json#L177) 1。[挑战 4](../../tasks/_p15-challenges.json#L315)。外环[主责 / by](goal-outer.md) 0 / 7。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-route.json#L190) 1=1,2,16、2=4,5、3=6,7、4=10,11,12、5=3、6=8,9,13、7=14,15。组外 17。[点名](../../tasks/p15-2a-route.json#L105) 1 `ask_returns_at_once_and_files_one_question`、2 `empty_question_rejected`、3 `ask_user_yes_no_secret_has_no_input`、4 `direct_chat_asks_without_a_database`、5 `question_in_a_phone_chat_is_answered_by_the_next_line`、6 `notify_creates_no_ask`、7 `notify_does_not_hold_the_step`、8 `other_steps_run_while_waiting`、9 `answer_survives_compaction`、10 `default_used_after_24_hours`、11 `no_default_waits_seven_days`、12 `question_survives_a_weekend`、13 `yes_is_not_a_grant`、14 `crash_after_ask_no_duplicate`、15 `crash_after_answer_delivers_once`、16 `ask_user_passes_the_tool_contract`、17 `missing_ability_leaves_a_draft_and_says_what_is_missing` ✓。
- —。红 `cargo nextest run -p agent-runner --features testkit --test route ask_user:: crash_ask_user::`。绿 同命令。

### P15-M16

**Responses，请求和历史** · 批 2B · 无 kind · L · 47 轮 · 扩替控 · [原件 L6](../../tasks/p15-2b-route.json#L6) · 原批 2B

- 设计 [模块 10.1](10-modules.md#L749)，[读](../../tasks/p15-2b-route.json#L18) `route-6-3`、`route-6-2`、`route-1-3`、`base-5-1`、`route-4-2`。M-73、M-74、M-76 的强度，M-143、M-147、M-148、M-149 的第三种协议。
- 卡约 供应商请求禁止存储，历史推理项仅回原端点，跨端点转交仍保留普通对话原文。拒绝 只按模型名判断端点，把内部推理项发送给另一服务。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 12 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) MOD-03。片 wire-2B。功能点名 —，例名反查 —，场景 —。

**只补验收**　原约　Responses 适配器约束请求并分端点保留历史。建议补入 cases 和对应施工组。在原请求样本区分单轮调用标志与后续调度。工具定义为空时不靠旧历史补回工具。理由与反例　供应商偏好不代替宿主保证。
**验收差异**　`review_m16_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。录制请求核字段按能力开关改变。不从旧历史生成未授权定义。响应解析及两轮回放交 P15-M17、P15-M18，第二次批准与并发限制由宿主验。取证 `crates/agent-std/tests/route/provider_responses.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-M07、P15-M14。隐式等 P15-G06。解锁 P15-M18、P15-X13。
- [上游](../../tasks/p15-2b-route.json#L74) `retry`、`SseParser`、`Calls` ← P15-M07、`clean` ← P15-M05、`image_limits` ← P15-M14、`ResponsesStream` ← P15-G06、`fake_server` ← P15-D24。非前置引用 P15-D24 认得第三种协议的假服务器，发出去的正文原样留着。直接使用者 P15-M18。
- 写集 owns `crates/agent-std/src/provider/openai_responses.rs`。tests `crates/agent-std/tests/route/provider_responses.rs`。[change](../../tasks/p15-2b-route.json#L82) 0 项，[write](../../tasks/p15-2b-route.json#L83) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-route.json#L70) 1、[evidence](../../tasks/p15-2b-route.json#L71) 1。[挑战 5](../../tasks/_p15-challenges.json#L301)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-route.json#L85) 1=1,2,12、2=6、3=7,8、4=3,9、5=4,10,11、6=5。[点名](../../tasks/p15-2b-route.json#L19) 1 `request_body_has_exactly_these_fields`、2 `fixed_head_is_the_first_developer_message`、3 `format_and_tool_choice_are_mapped`、4 `options_cannot_override_store`、5 `responses_drops_only_the_blamed_tool`、6 `history_maps_to_items`、7 `reasoning_item_goes_back_to_the_same_endpoint_only`、8 `message_phase_is_sent_back`、9 `effort_off_sends_the_lowest_level`、10 `twelve_hour_cache_is_asked_for`、11 `empty_key_sends_no_auth_header`、12 `plain_history_is_not_rewritten`。
- —。红 `cargo nextest run -p agent-std --features testkit --test route provider_responses::`。绿 同命令。

### P15-M17

**Responses，流** · 批 2B · 无 kind · M · 48 轮 · 扩替控 · [原件 L93](../../tasks/p15-2b-route.json#L93) · 原批 2B

- 设计 [模块 10.1](10-modules.md#L749)，[读](../../tasks/p15-2b-route.json#L105) `route-6-3`、`route-4-1`、`base-5-1`、`00-5`。M-43，M-75、M-76 的用量，M-63 的实际花费和估用量。
- 卡约 流式回复分别累加文字、推理与用量，截断原因准确，缓存输入不重复计费。拒绝 将缓存命中同时记入普通输入数量。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 8 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) MOD-03。片 wire-2B。功能点名 —，例名反查 —，场景 —。

**保留理由**　事件正好一块一条时才对，拆在字中间、几条并成一块就错。用 `stream_cut_is_transient` 锁住“喂给解析器，然后收尾”的实际结果。与 `unknown_event_ignored` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 将缓存命中同时记入普通输入数量 仍能过，重开此卡断言与实跑证据。

- 等 P15-M01、P15-M03。隐式等 P15-G06。解锁 P15-M18、P15-X13。
- [上游](../../tasks/p15-2b-route.json#L144) `OpenAiStream`、`charged` ← P15-M01、`guess` ← P15-M01、`mark_for` ← P15-M03、`classify`、`usage`。直接使用者 —。
- 写集 owns `crates/agent-std/src/provider/openai_responses_stream.rs`。tests `crates/agent-std/tests/route/provider_responses_stream.rs`。[change](../../tasks/p15-2b-route.json#L151) 0 项，[write](../../tasks/p15-2b-route.json#L152) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-route.json#L141) 1。[挑战 3](../../tasks/_p15-challenges.json#L302)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-route.json#L154) 1=1,3、2=2、3=7,8、4=4、5=5,6。[点名](../../tasks/p15-2b-route.json#L106) 1 `text_reasoning_and_usage_are_streamed`、2 `two_calls_with_split_arguments`、3 `unknown_event_ignored`、4 `stream_cut_is_transient`、5 `incomplete_reasons_map_to_stop_reasons`、6 `failed_and_error_events_are_errors`、7 `cached_tokens_are_taken_out_of_input`、8 `responses_reported_cost_is_used`。
- —。红 `cargo nextest run -p agent-std --features testkit --test route provider_responses_stream::`。绿 同命令。

### P15-M18

**各家条目、样本、契约** · 批 2B · 无 kind · M · 49 轮 · 选控 · [原件 L161](../../tasks/p15-2b-route.json#L161) · 原批 2B

- 设计 [模块 10.2](10-modules.md#L764)，[读](../../tasks/p15-2b-route.json#L173) `route-6-4`、`route-6-5`、`route-6-1`、`route-5-1`、`00-8`。6.4 的表、M-61 的三条、M-67、M-78、M-79、M-151。三种协议的整套契约。真机先问。
- 卡约 逐协议回放多轮工具调用，参数和编号不串，断流标为可重试且无额外枚举请求。拒绝 用最后一段工具参数覆盖此前分片。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 4，例 [models.toml](../../../crates/agent-std/models.toml)。测试 12 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) MOD-03、MOD-12。片 wire-2B。功能点名 07.1，例名反查 07.1，场景 —。

**保留理由**　只认样本里那几种报错写法，厂商换个字段就当成说完了。用 `responses_goes_through_calls` 锁住“① 正常调一次。② calls.told(m, {Quota, Some(now+3600000)}) 以后再调一次”的实际结果。与 `gateway_on_this_machine_is_not_local` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 用最后一段工具参数覆盖此前分片 仍能过，重开此卡断言与实跑证据。

- 等 P15-D24、P15-M16、P15-M17。隐式等 P15-G06。解锁 P15-M38、P15-X13、P15-X28。
- [上游](../../tasks/p15-2b-route.json#L230) `run_provider_suite` ← P15-D25、`OpenAiResponses` ← P15-M16、`fake_server` ← P15-D24、`Calls` ← P15-M04、`没批钱、没显卡时照它手写样本，注明网址`。直接使用者 P15-M38。
- 写集 edits `crates/agent-std/models.toml`、`crates/agent-std/tests/config_models.rs`、`crates/agent-cli/tests/doctor_config.rs`、`crates/agent-std/tests/provider_live.rs`。tests `crates/agent-std/tests/route/provider_vendors.rs`。fixtures `tests/data/vendors/`。[change](../../tasks/p15-2b-route.json#L236) 5 项，[write](../../tasks/p15-2b-route.json#L242) 0 项。
- 整卡附项 [benign](../../tasks/p15-2b-route.json#L225) 3、[evidence](../../tasks/p15-2b-route.json#L226) 2。[挑战 3](../../tasks/_p15-challenges.json#L303)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-route.json#L243) 1=1。组外 2、3、4、5、6、7、8、9、10、11、12。[点名](../../tasks/p15-2b-route.json#L174) 1 `builtin_entries_follow_the_vendor_table`、2 `protocol_address_key_and_caps_are_independent` ✓、3 `new_vendor_by_config_only` ✓、4 `router_options_are_passed_and_no_model_list` ✓、5 `gateway_on_this_machine_is_not_local` ✓、6 `every_vendor_has_all_ten_samples` ✓、7 `six_odd_streams_are_read_right` ✓、8 `all_three_protocols_pass_the_contract` ✓、9 `live_checks_do_not_run_by_default` ✓、10 `responses_replays_three_rounds` ✓、11 `responses_goes_through_calls` ✓、12 `router_and_local_servers_replay_recorded_streams` ✓。
- —。红 `cargo nextest run -p agent-std --features testkit --test config_models --test provider_live && cargo nextest run -p agent-std --features testkit --test route provider_vendors:: && cargo nextest run -p agent-cli --test doctor_config`。绿 同命令。

### P15-M20

**按格式问一次，一句话变目标** · 批 2B · 无 kind · M · 39 轮 · 选组定控 · [原件 L248](../../tasks/p15-2b-route.json#L248) · 原批 2B

- 设计 [模块 10.5](10-modules.md#L810)，[读](../../tasks/p15-2b-route.json#L260) `route-7-1`、`route-3-1`、`ledger-7-1`、`00-8`、`flow-9-1`。M-30、M-80 到 M-84、M-170，M-186 里 ask_json、goal 那行。M-171 的那句话怎么写（记进库在 P15-R33）。
- 卡约 简单目标直接生成，复杂要求解析为约束与检查。两次格式无效返回 Bad，建任务回退原话并保留禁项。拒绝 把禁止触碰目录的约束改写成实际操作步骤。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 18 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) GOAL-01、GOAL-03。片 think-2B-1。功能点名 06.1，例名反查 06.1，场景 —。

**保留理由**　quick 的词表只认样例那几句，换个说法就当成简单活，禁令、上限没人抽。用 `bad_json_twice_falls_back` 锁住“goal::goal 一段需要抽取的话”的实际结果。与 `chitchat_has_no_plan` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 把禁止触碰目录的约束改写成实际操作步骤 仍能过，重开此卡断言与实跑证据。

- 等 P15-F05、P15-L05、P15-P22、P15-V01、P15-V02。隐式等 P15-G06。解锁 P15-M21、P15-M22、P15-R33、P15-T26、P15-X13。
- [上游](../../tasks/p15-2b-route.json#L339) `one_shot` ← P15-L05、`validate` ← P15-F05、`banned` ← P15-P22、`own` ← P15-M05、`names` ← P15-V01、`jiff`。直接使用者 P15-M21、P15-M22、P15-M39、P15-R33、P15-T26。
- 写集 owns `crates/agent-runner/src/route/ask_json.rs`、`crates/agent-runner/src/route/goal.rs`。tests `crates/agent-runner/tests/route/route_goal.rs`。[change](../../tasks/p15-2b-route.json#L346) 0 项，[write](../../tasks/p15-2b-route.json#L347) 2 项。
- 整卡附项 [benign](../../tasks/p15-2b-route.json#L336) 3。[挑战 4](../../tasks/_p15-challenges.json#L304)。外环[主责 / by](goal-outer.md) 0 / 10。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-route.json#L350) 1=1,2、2=8,9,18、3=3,10,4,5、4=6,17,15、5=11,12,7,13,14、6=16。[点名](../../tasks/p15-2b-route.json#L261) 1 `short_plain_ask_needs_no_model`、2 `chitchat_has_no_plan`、3 `limits_from_words`、4 `waiting_is_read_from_the_words`、5 `batch_is_read_from_the_words`、6 `bad_json_twice_falls_back`、7 `bans_survive_a_failed_extraction`、8 `second_try_is_told_what_was_wrong`、9 `still_bad_after_second_try_is_an_error`、10 `invented_constraint_moves_to_open`、11 `never_send_gives_label_and_check`、12 `bans_missed_by_the_small_model_are_added`、13 `never_touch_dir_gives_check_only`、14 `dont_email_one_client_still_sends_others`、15 `uncheckable_condition_still_delivers`、16 `budget_only_gets_tighter`、17 `no_money_or_no_network_still_takes_the_task`、18 `private_ask_skips_a_normal_small_model`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test route route_goal::`。绿 同命令。

### P15-M21

**选方式** · 批 2B · 无 kind · M · 43 轮 · 选组定控 · [原件 L358](../../tasks/p15-2b-route.json#L358) · 另审，若采纳在原批骨架前定兼容面，批 2B

- 设计 [模块 10.5](10-modules.md#L810)，[读](../../tasks/p15-2b-route.json#L370) `route-3-1`、`route-3-3`、`route-2-3`、`route-9-1`、`runner-6-4`。M-29、M-31 到 M-33、M-37、M-161、M-172。
- 卡约 先过滤权限不足的做法，简单问题直达，独立读取可并行，等待型任务进入受控流程。拒绝 存在产物即跳过用户要求的新工作。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 18 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) GOAL-03、GOAL-04、GOAL-09。片 think-2B-2。功能点名 06.3，例名反查 06.3，场景 —。

**另审增量**　原约　先排除不合格的做法，等待和清单可让任务进入流程。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。把允许、点名才用、强制指定与禁用区分为宿主策略项。路由只排序合格做法，不能更改策略。理由与反例　只有可选项和必走项分开才能保证强制采购流程。
**验收差异**　`review_m21_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。强制 v3 且缺依赖时报告阻塞，自动选择次数为零。可选且不匹配时仍走原单人路径。取证 `crates/agent-runner/tests/route/route_way.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-M20、P15-M23、P15-M27、P15-R08、P15-V07。隐式等 P15-G06。解锁 P15-N18、P15-R33、P15-X13、P15-X28。
- [上游](../../tasks/p15-2b-route.json#L449) `shape` ← P15-R08、`calc` ← P15-V07、`weights` ← P15-M23、`kind` ← P15-M27、`ask` ← P15-B48、`Goal` ← P15-M20。直接使用者 P15-D07、P15-R33、P15-W17、P15-N07、P15-N18、P15-N19。
- 写集 owns `crates/agent-runner/src/route/way.rs`。tests `crates/agent-runner/tests/route/route_way.rs`。[change](../../tasks/p15-2b-route.json#L456) 0 项，[write](../../tasks/p15-2b-route.json#L457) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-route.json#L446) 5。[挑战 7](../../tasks/_p15-challenges.json#L305)。外环[主责 / by](goal-outer.md) 0 / 13。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-route.json#L459) 1=1,4,17,12、2=2,5,6,7、3=9,10、4=8、5=3,15,13、6=14、7=18、8=16。组外 11。[点名](../../tasks/p15-2b-route.json#L371) 1 `five_examples_pick_the_way`、2 `four_linked_steps_or_big_material_are_planned`、3 `pure_arithmetic_calls_no_model`、4 `first_matching_row_wins`、5 `waiting_work_gets_a_planned_flow`、6 `batch_of_unknown_size_lists_first`、7 `your_numbers_move_the_lines`、8 `a_rule_line_picks_the_way`、9 `things_you_may_not_do_are_removed_first`、10 `user_named_way_wins`、11 `simple_ask_makes_no_extra_call` ✓、12 `extract_fails_falls_back_to_solo`、13 `existing_deliverables_do_not_skip_work`、14 `smart_compares_the_eligible_ways`、15 `what_you_wrote_beats_the_way_defaults`、16 `alike_counts_the_same_finished_work`、17 `short_question_not_planned`、18 `own_chooser_picks_the_way`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test route route_way::`。绿 同命令。

### P15-M22

**规划方，出图、换做法** · 批 2B · 无 kind · M · 44 轮 · 选组定控 · [原件 L469](../../tasks/p15-2b-route.json#L469) · 另审，若采纳在原批骨架前定兼容面，批 2B

- 设计 [模块 10.5](10-modules.md#L810)，[读](../../tasks/p15-2b-route.json#L481) `route-7-2`、`route-3-2`、`flow-8-1`、`flow-9-2`、`00-8`。M-34、M-35、M-85 到 M-87、M-156、M-163、M-164。常量 GRAPH_HELP。
- 卡约 规划图通过真实结构检查，每个助手有理由，私密材料只给合格模型，返工耗尽换方案。拒绝 把含私密材料的改图请求交给低密级备用规划者。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 24 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) GOAL-03、GOAL-04。片 think-2B-2。功能点名 06.4、17.1，例名反查 06.4、17.1，场景 —。

**另审增量**　原约　规划方产图并支持换做法，已有 new_way_cannot_drop_the_failed_check。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。在调用规划方前先查当前图的变更许可，返回图再核一次。禁止改图的失败按原定出口或暂停。理由与反例　关闭 news 并不关闭失败后的 NewWay。
**验收差异**　`review_m22_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。锁定时重复失败不调用自由规划器，验收仍挂在原步骤。动态时允许合法补丁，越权补丁不落盘。取证 `crates/agent-runner/tests/route/route_planner.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-F15、P15-F22、P15-F26、P15-M20、P15-V04。隐式等 P15-G06、P15-X44、P15-X49。解锁 P15-R33、P15-X13。
- [上游](../../tasks/p15-2b-route.json#L584) `ask_json` ← P15-M20、`check` ← P15-F06、`left` ← P15-F22、`for_kind` ← P15-V04、`under` ← P15-L10、`roster` ← P15-G06。直接使用者 P15-R33。
- 写集 owns `crates/agent-runner/src/route/planner.rs`。tests `crates/agent-runner/tests/route/route_planner.rs`、`crates/agent-runner/tests/route/crash_planner.rs`。[change](../../tasks/p15-2b-route.json#L591) 0 项，[write](../../tasks/p15-2b-route.json#L592) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-route.json#L581) 3。[挑战 7](../../tasks/_p15-challenges.json#L306)。外环[主责 / by](goal-outer.md) 0 / 13。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-route.json#L594) 1=1,18、2=4,5,6,24,7、3=2,3、4=20,21、5=8,9,22、6=14,10,11,16,23、7=12,13、8=19,17。组外 15。[点名](../../tasks/p15-2b-route.json#L482) 1 `plan_gives_a_graph_with_a_reason_per_agent_step`、2 `missing_review_is_added_without_another_call`、3 `review_already_there_is_not_added_twice`、4 `same_job_split_is_sent_back_once`、5 `lint_second_time_passes`、6 `separate_jobs_are_not_flagged`、7 `one_step_for_too_much_is_sent_back`、8 `replan_sees_the_step_not_the_chat`、9 `replan_is_told_what_already_went_out`、10 `replan_same_graph_rejected_once`、11 `new_way_cannot_drop_the_failed_check`、12 `provider_down_is_not_no_way`、13 `plan_with_private_material_stays_with_who_may_see_it`、14 `broken_patch_is_rejected_once`、15 `refused_step_does_not_go_to_the_planner` ✓、16 `planner_cannot_add_permission_or_budget`、17 `replan_crash_before_patch_asks_again`、18 `plan_that_cannot_be_made_is_an_error`、19 `after_rework_runs_out_it_chooses_again`、20 `planner_is_told_which_checks_fit`、21 `planner_is_told_who_and_what_is_available`、22 `news_gets_a_patch_or_a_keep`、23 `bad_answer_to_news_is_an_error_not_a_keep`、24 `same_work_twice_is_sent_back_once`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test route route_planner:: crash_planner::`。绿 同命令。

### P15-M23

**用途表、策略、打分** · 批 2B · 无 kind · M · 40 轮 · 选替控 · [原件 L605](../../tasks/p15-2b-route.json#L605) · 原批 2B

- 设计 [模块 10.3](10-modules.md#L779)，[读](../../tasks/p15-2b-route.json#L617) `route-2-2`、`route-2-3`、`route-2-4`、`route-5-1`、`act-6-3`。M-17 到 M-23。M-25、M-26 拦下的用例。
- 卡约 在同一预算下依用途和可见级别筛选并排序，外部策略失效时回退可解释规则。拒绝 直接采用外部返回的首选项而跳过权限筛选。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 24 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) MOD-05、MOD-08、GOAL-06、MOD-11。片 think-2B-1。功能点名 07.2、07.5，例名反查 07.2，场景 —。

**只补验收**　原约　策略按用途给已有候选排序，错误时可退到内置选择。建议补入 cases 和对应施工组。核对排序器返回过期身份与项外候选时重新应用硬条件，不能以分数取得权限。理由与反例　外部排序返回期间清单可能已变。
**验收差异**　`review_m23_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。候选 A 被停用、合法 B 仍在时 A 出站为零。允许替代才选 B。全部失效则返回无候选。取证 `crates/agent-runner/tests/route/route_policy.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-M08、P15-P14、P15-T05、P15-T06。隐式等 P15-G06、P15-X43。解锁 P15-B32、P15-M21、P15-M28、P15-M36、P15-R35、P15-V13、P15-X13、P15-X28。
- [上游](../../tasks/p15-2b-route.json#L720) `misfit` ← P15-M08、`small` ← P15-M01、`choose` ← P15-F18、`Stats` ← P15-M27、`ask` ← P15-B48、`choose` ← P15-T05。非前置引用 P15-M27 90 天内做成几次、中位多久，从它给的那份取。直接使用者 P15-M21、P15-M28、P15-R35。
- 写集 owns `crates/agent-runner/src/route/policy.rs`。edits `crates/agent-runner/src/route/pick.rs`、`crates/agent-runner/src/drive/admit.rs`。tests `crates/agent-runner/tests/route/route_policy.rs`。[change](../../tasks/p15-2b-route.json#L727) 3 项，[write](../../tasks/p15-2b-route.json#L731) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-route.json#L717) 5。[挑战 6](../../tasks/_p15-challenges.json#L307)。外环[主责 / by](goal-outer.md) 0 / 3。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-route.json#L733) 1=1,2、2=4,5,17,18,23、3=6、4=7,9,10、5=11,12,13,14、6=19,21,22,24,20。组外 3、8、15、16。[点名](../../tasks/p15-2b-route.json#L618) 1 `design_goes_strong`、2 `extract_goes_small`、3 `code_stays_main` ✓、4 `review_picks_a_different_model`、5 `review_with_one_model_still_runs`、6 `effort_follows_the_highest_writer_and_the_model`、7 `policy_orders_the_candidates`、8 `unknown_price_still_usable` ✓、9 `first_matching_route_rule_wins`、10 `way_only_rule_is_skipped_for_models`、11 `smart_score_is_written_out`、12 `records_and_scores_move_the_estimate`、13 `waiting_and_acting_lower_the_score`、14 `equal_scores_sort_by_name`、15 `private_never_goes_to_a_normal_entry` ✓、16 `local_only_stays_on_this_machine` ✓、17 `review_prefers_another_vendor`、18 `private_report_is_reviewed_at_home`、19 `own_chooser_orders_the_candidates`、20 `your_chooser_is_asked_when_a_step_starts`、21 `chooser_that_only_ranks_tools_leaves_models_alone`、22 `pack_chooser_only_when_named`、23 `review_never_goes_to_an_unnamed_pack_model`、24 `broken_chooser_falls_back_to_rules`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test route route_policy::`。绿 同命令。

### P15-M25

**换备用、换前检查** · 批 2B · 无 kind · L · 46 轮 · 选替控复 · [原件 L742](../../tasks/p15-2b-route.json#L742) · 原批 2B

- 设计 [模块 10.4](10-modules.md#L796)，[读](../../tasks/p15-2b-route.json#L754) `route-4-3`、`route-1-3`、`route-4-1`、`runner-6-5`、`base-15-3`。M-5 到 M-9、M-49 到 M-55、M-179，M-185 里等的那句怎么说。
- 卡约 切备用前拦截未结动作，正常切换保留上下文，原工具不重做，拒绝后无第二请求。拒绝 一遇结果未明就换供应商重放动作。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 23 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) MOD-06、MOD-07。片 think-2B-1。功能点名 07.3、07.4，例名反查 07.3、07.4，场景 —。

**只补验收**　原约　已有 unknown_outcome_blocks_the_switch，切换保留会话和账。建议补入 cases 和对应施工组。补备用、一次性请求和重试发送前复查真实端点与实时禁令。与 P15-B14 共享判断。理由与反例　未决外发和已撤权依赖都可能在切换期间发生。
**验收差异**　`review_m25_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。主模型超时后先撤备用，备用请求数为零。原调用不重复收费。允许时备用只调用一次。取证 `crates/agent-runner/tests/route/route_fallback.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-M08、P15-M27、P15-R27。隐式等 P15-G06、P15-X12、P15-X43。解锁 P15-B32、P15-M36、P15-X13、P15-X28。
- [上游](../../tasks/p15-2b-route.json#L853) `swap` ← P15-R27、`spare` ← P15-M08、`steps` ← P15-M27、`Ladder` ← P15-M13、`approve` ← P15-L07、`compact_next` ← P15-B12。直接使用者 P15-B32、P15-M36。
- 写集 owns `crates/agent-runner/src/route/fallback.rs`。edits `crates/agent-runner/src/drive/switch.rs`、`crates/agent-std/src/config/keys.rs`。tests `crates/agent-runner/tests/route/route_fallback.rs`、`crates/agent-runner/tests/route/crash_fallback.rs`。[change](../../tasks/p15-2b-route.json#L860) 2 项，[write](../../tasks/p15-2b-route.json#L863) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-route.json#L850) 5。[挑战 5](../../tasks/_p15-challenges.json#L308)。外环[主责 / by](goal-outer.md) 0 / 8。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-route.json#L865) 1=1,6、2=7,8,9,11、3=10,12,13,15、4=19,20、5=21,4、6=23。组外 2、3、5、14、16、17、18、22。[点名](../../tasks/p15-2b-route.json#L755) 1 `unknown_outcome_blocks_the_switch`、2 `a_to_b_to_a_same_bytes` ✓、3 `other_vendor_gets_no_thinking_or_opaque` ✓、4 `too_big_for_the_new_model_compacts_first`、5 `system_switches_only_at_boundaries` ✓、6 `switch_to_pricier_model_not_blocked`、7 `fallback_keeps_session`、8 `overloaded_missing_and_down_switch_in_place`、9 `fourth_spare_is_not_tried`、10 `fallback_says_who_took_over`、11 `next_round_goes_back_to_the_main_model`、12 `quota_without_a_spare_waits`、13 `without_a_fallback_it_never_changes_vendor`、14 `named_backup_takes_over_at_once` ✓、15 `quota_wait_says_why_no_spare_fits`、16 `refusal_sends_no_second_request` ✓、17 `refusal_asks_you_not_planner` ✓、18 `user_can_switch_after_refusal` ✓、19 `listed_refusal_goes_on_with_the_backup`、20 `auth_and_billing_stop_unless_listed`、21 `too_long_looks_for_a_bigger_window`、22 `quota_wait_survives_restart` ✓、23 `crash_between_switch_and_continue`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test route route_fallback:: crash_fallback::`。绿 同命令。

### P15-M27

**表现统计、每个任务一条记录** · 批 2B · 无 kind · M · 33 轮 · 选替控 · [原件 L873](../../tasks/p15-2b-route.json#L873) · 原批 2B

- 设计 [模块 10.3](10-modules.md#L779)，[读](../../tasks/p15-2b-route.json#L885) `route-13-1`、`route-13-2`、`runner-2-3`、`00-6`、`verify-11`。M-130 到 M-133，含 record::{kind, steps}（steps 带 F-103 的 choices 一格，runner.md R-36）（填上以后 task show 自己就多印两行）。读 M-132 的行。--about review 的名单调 verify::to_review。
- 卡约 崩溃恢复后每任务一条路由记录，展示实际作答模型，统计与模型目录分开。拒绝 按最初选定项统计，备用实际成本被记到主模型。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 19 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) MOD-09、GOAL-05。片 think-2B-1。功能点名 06.5，例名反查 06.5，场景 —。

**保留理由**　中位数取中间两个的平均、P95 向下取整、速度把首字算进去，只在样例那几个数上碰巧对。用 `record_written_once_after_crash` 锁住“重开，record::catch_up 补漏，连着跑两遍”的实际结果。与 `stats_dir_readonly_chat_still_works` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 按最初选定项统计，备用实际成本被记到主模型 仍能过，重开此卡断言与实跑证据。

- 等 P15-M04、P15-M08、P15-R24、P15-V03。隐式等 P15-G06、P15-X43。解锁 P15-M21、P15-M25、P15-M28、P15-M29、P15-M30、P15-V17、P15-X13。
- [上游](../../tasks/p15-2b-route.json#L969) `Line` ← P15-M04、`seam` ← P15-G04、`to_review` ← P15-V03、`task_cmd` ← P15-R24、`note` ← P15-R01、`按日期文件名挑 14 天内的，删满 30 天的`。直接使用者 P15-M21、P15-M23、P15-M25、P15-M28、P15-M29、P15-M30、P15-V17。
- 写集 owns `crates/agent-runner/src/route/stats.rs`、`crates/agent-runner/src/route/record.rs`。edits `crates/agent-runner/src/parts.rs`。tests `crates/agent-runner/tests/route/route_stats.rs`、`crates/agent-runner/tests/route/route_record.rs`、`crates/agent-runner/tests/route/crash_record.rs`、`crates/agent-cli/tests/route/cmd_task_why.rs`。[change](../../tasks/p15-2b-route.json#L976) 1 项，[write](../../tasks/p15-2b-route.json#L978) 2 项。
- 整卡附项 [benign](../../tasks/p15-2b-route.json#L966) 1。[挑战 4](../../tasks/_p15-challenges.json#L309)。外环[主责 / by](goal-outer.md) 0 / 9。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-route.json#L981) 1=10,12,13,15,14,17,16、2=18、3=3、4=4,5,6、5=2,1、6=7,11、7=8、8=19,9。[点名](../../tasks/p15-2b-route.json#L886) 1 `record_written_once_after_crash`、2 `record_has_the_facts_and_no_bodies`、3 `task_show_says_why_and_whether_it_was_worth_it`、4 `task_show_says_why_a_check_was_not_run`、5 `task_show_names_who_really_answered`、6 `waiting_step_lists_every_model`、7 `kind_of_a_run`、8 `few_samples_say_not_enough`、9 `review_lists_overruled_and_five_to_check`、10 `p95_of_twenty_calls`、11 `finished_work_is_counted_by_kind_and_model`、12 `nineteen_calls_give_no_p95`、13 `old_files_are_dropped`、14 `half_line_ignored`、15 `bad_line_skipped`、16 `stats_dir_readonly_chat_still_works` ✓、17 `stats_are_kept_apart_from_the_catalog`、18 `timeouts_and_rate_limits_are_counted_apart`、19 `repeated_work_is_named`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test route route_stats:: route_record:: crash_record:: && cargo nextest run -p agent-cli --test route cmd_task_why::`。绿 同命令。

### P15-M28

**离线比模型、比方式** · 批 2B · 无 kind · M · 44 轮 · 选替控 · [原件 L991](../../tasks/p15-2b-route.json#L991) · 原批 2B

- 设计 [模块 10.3](10-modules.md#L779)，[读](../../tasks/p15-2b-route.json#L1003) `route-13-3`、`route-2-3`、`00-9`。M-24、M-134、M-166。
- 卡约 在离线同题条件比较各策略的成功数与单位成功费用，只给建议不改用户权重。拒绝 以总尝试数为分母低估失败较多方案的成本。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 9 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) GOAL-06、MOD-05。片 think-2B-1。功能点名 06.5，例名反查 06.5，场景 —。

**保留理由**　只试了几组权重，或同样好时随手取一组，换份案例建议就不对。用 `bad_case_line_is_named` 锁住“compare”的实际结果。与 `compare_goes_nowhere_on_the_network` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 以总尝试数为分母低估失败较多方案的成本 仍能过，重开此卡断言与实跑证据。

- 等 P15-M23、P15-M27。隐式等 P15-G06。解锁 P15-D07、P15-D14、P15-M29、P15-X13。
- [上游](../../tasks/p15-2b-route.json#L1046) `pick` ← P15-M23、`Stats` ← P15-M27、`compare` ← P15-G06、`serde_json`、`ask` ← P15-B48。直接使用者 P15-D07、P15-M29、P15-D14。
- 写集 owns `crates/agent-runner/src/route/compare.rs`。edits `crates/agent-runner/src/route/pick.rs`。tests `crates/agent-runner/tests/route/route_compare.rs`。[change](../../tasks/p15-2b-route.json#L1052) 1 项，[write](../../tasks/p15-2b-route.json#L1054) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-route.json#L1043) 1。[挑战 3](../../tasks/_p15-challenges.json#L310)。外环[主责 / by](goal-outer.md) 0 / 3。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-route.json#L1056) 1=6、2=1,5、3=2、4=4,3、5=7、6=8、7=9。[点名](../../tasks/p15-2b-route.json#L1004) 1 `four_strategies_on_thirty_cases`、2 `smart_does_not_see_the_case_itself`、3 `suggests_weights_and_changes_nothing`、4 `equal_pass_rate_takes_the_cheaper`、5 `compare_goes_nowhere_on_the_network`、6 `bad_case_line_is_named`、7 `own_chooser_is_the_fifth_row`、8 `four_ways_on_thirty_cases`、9 `your_own_finished_tasks_are_cases`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test route route_compare::`。绿 同命令。

### P15-M29

**健康检查和 model 命令** · 批 2B · 无 kind · M · 45 轮 · 选控 · [原件 L1065](../../tasks/p15-2b-route.json#L1065) · 原批 2B

- 设计 [模块 10.2](10-modules.md#L764)，[读](../../tasks/p15-2b-route.json#L1077) `route-4-4`、`route-5-1`、`route-13-2`、`gateway-8`、`00-9`。M-56 到 M-58、M-153、M-176、M-151 的那句警告。四个子命令真跑一遍。
- 卡约 常规健康检查不生成文本，深检实问，变更凭据后刷新状态，命令与接口无密钥回显。拒绝 复用旧凭据成功缓存掩盖新配置失效。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 2，例 [models.rs](../../../crates/agent-std/src/config/models.rs)。测试 17 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) MOD-04、MOD-10、MOD-12。片 think-2B-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　只认样例那几种回法，换一家的写法就说成“连不上”或当成通了。用 `check_names_which_failure` 锁住“check”的实际结果。与 `check_clears_cooldown` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 复用旧凭据成功缓存掩盖新配置失效 仍能过，重开此卡断言与实跑证据。

- 等 P15-B36、P15-M27、P15-M28。隐式等 P15-G06。解锁 P15-B52、P15-D07、P15-M38、P15-S22、P15-X13、P15-X21。
- [上游](../../tasks/p15-2b-route.json#L1154) `mark_for` ← P15-M03、`clear` ← P15-M04、`load` ← P15-M27、`run` ← P15-M28、`secret_mask` ← P15-B36、`builtin` ← P15-M01、`reqwest`。直接使用者 P15-B52、P15-D07、P15-M38、P15-S22、P15-S34。
- 写集 owns `crates/agent-runner/src/route/health.rs`、`crates/agent-cli/src/cmd/model.rs`、`crates/agent-runner/src/route/cmd.rs`。edits `crates/agent-std/src/config/models.rs`、`crates/agent-std/src/provider/calls.rs`、`crates/agent-runner/src/route/pick.rs`、`crates/agent-std/models.toml`。tests `crates/agent-runner/tests/route/route_health.rs`、`crates/agent-runner/tests/route/model_cmd.rs`、`crates/agent-cli/tests/route/cmd_model.rs`。[change](../../tasks/p15-2b-route.json#L1162) 4 项，[write](../../tasks/p15-2b-route.json#L1167) 3 项。
- 整卡附项 [benign](../../tasks/p15-2b-route.json#L1150) 2、[evidence](../../tasks/p15-2b-route.json#L1151) 1。[挑战 3](../../tasks/_p15-challenges.json#L311)。外环[主责 / by](goal-outer.md) 0 / 4。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-route.json#L1171) 1=1,6,3、2=2,10,11、3=4,5、4=7、5=8,9、6=12、7=13,14、8=15,16、9=17。[点名](../../tasks/p15-2b-route.json#L1078) 1 `healthy_model_reports_id_and_ms`、2 `check_names_which_failure`、3 `gateway_marked_local_is_called_out`、4 `models_404_is_unknown_and_deep_sends_one_token`、5 `deep_asks_even_when_the_list_is_fine`、6 `check_gives_up_after_ten_seconds`、7 `ollama_small_context_is_used`、8 `check_clears_cooldown`、9 `new_key_or_changed_entry_clears_at_once` ✓、10 `failed_check_is_visible_to_pick`、11 `nothing_polls_on_a_timer`、12 `model_list_marks_what_you_should_doubt`、13 `model_list_says_what_the_vendor_keeps`、14 `every_builtin_entry_says_what_the_vendor_keeps`、15 `four_model_subcommands_run`、16 `compare_reads_your_own_tasks`、17 `model_works_over_the_api`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test route route_health:: model_cmd:: && cargo nextest run -p agent-cli --test route cmd_model::`。绿 同命令。

### P15-M30

**材料包** · 批 2B · 无 kind · L · 34 轮 · 选替组控 · [原件 L1182](../../tasks/p15-2b-route.json#L1182) · 原批 2B

- 设计 [模块 10.6](10-modules.md#L828)，[读](../../tasks/p15-2b-route.json#L1194) `route-9-1`、`route-9-2`、`route-12-2`、`act-6-3`、`00-8`。M-98 到 M-101（含替外部 agent 先搜的 Found for this step）、M-107、M-108、M-145、M-154。长文件的摘要（M-157）归 P15-M32。runner.md R-228 里给下游那行。
- 卡约 任务材料按可见级别组装，保留必做与禁项，标记先落盘，崩溃重建内容一致。拒绝 材料包先写正文后写密级，重启时丢失限制。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 2，例 [instructions.rs](../../../crates/agent-std/src/ext/instructions.rs)。测试 30 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CTX-01、CTX-02、BUD-09。片 think-2B-1。功能点名 08.1、08.2，例名反查 08.1、08.2，场景 —。

**只补验收**　原约　材料按可见级别组装，撤材料时新开会话。建议补入 cases 和对应施工组。补充跨助手复用缓存时的同项目不同身份反例，保留允许共享的公共前缀。理由与反例　消息被禁不等于材料也隔离，缓存键不能只看任务名。
**验收差异**　`review_m30_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。两个助手共用公共约束，甲的私有材料和已撤回内容在乙的模型请求与摘要中均为零。取证 `crates/agent-runner/tests/route/route_brief.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-M10、P15-M14、P15-M27。隐式等 P15-G06、P15-X49。解锁 P15-M32、P15-R31、P15-X13。
- [上游](../../tasks/p15-2b-route.json#L1322) `blocks` ← P15-M14、`for_step` ← P15-K07、`kind` ← P15-M27、`join` ← P15-P13、`fits` ← P15-P14、`material` ← P15-M05、`brief` ← P15-G04。非前置引用 P15-K07 替外部 agent 先搜一次。测试里换成假的。直接使用者 P15-M31、P15-M32、P15-R31。
- 写集 owns `crates/agent-runner/src/route/brief.rs`。edits `crates/agent-std/src/ext/instructions.rs`、`crates/agent-std/src/ext/labels.rs`、`crates/agent-std/src/registration.rs`、`crates/agent-runner/src/drive/admit.rs`。tests `crates/agent-runner/tests/route/route_brief.rs`、`crates/agent-runner/tests/route/crash_brief.rs`。[change](../../tasks/p15-2b-route.json#L1330) 4 项，[write](../../tasks/p15-2b-route.json#L1335) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-route.json#L1318) 4、[evidence](../../tasks/p15-2b-route.json#L1319) 1。[挑战 6](../../tasks/_p15-challenges.json#L312)。外环[主责 / by](goal-outer.md) 0 / 10。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-route.json#L1337) 1=1,2,7,23,24,28、2=3,6,9、3=4,5,15,14、4=10,11,22、5=8,12,13、6=18,19,21,20、7=17,26,25,30,29、8=27、9=16。[点名](../../tasks/p15-2b-route.json#L1195) 1 `sections_come_in_order_and_empty_ones_are_left_out`、2 `plain_question_has_no_headings` ✓、3 `outside_values_in_a_step_prompt_are_wrapped`、4 `upstream_risks_travel_with_the_output`、5 `review_step_is_told_which_version`、6 `your_own_flow_values_stay_plain`、7 `chosen_way_is_said_to_the_worker`、8 `must_and_never_always_there`、9 `what_was_unclear_reaches_the_worker`、10 `filter_dedupe_sort_and_check_evidence`、11 `given_file_swapped_for_a_link_is_left_out`、12 `left_out_is_listed`、13 `oversize_fixed_part_is_saved_to_a_file`、14 `parent_history_not_copied`、15 `exported_chat_is_listed_not_pasted`、16 `revoked_material_starts_a_new_session`、17 `siblings_share_first_block`、18 `existing_results_are_reused`、19 `similar_work_is_three_lines`、20 `outside_agent_gets_what_was_found`、21 `before_lists_outside_commands`、22 `local_only_never_in_cloud_brief`、23 `standing_rules_in_must`、24 `scheduled_task_says_when_it_was_due`、25 `private_note_marks_session_first`、26 `plain_material_marks_nothing`、27 `private_subdirectory_notes_mark_first`、28 `memory_down_still_builds`、29 `rebuild_after_crash_same_bytes`、30 `crash_between_mark_and_material`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test route route_brief:: crash_brief::`。绿 同命令。

### P15-M31

**窗口、缓存断点、占用统计** · 批 2B · 无 kind · M · 51 轮 · 选控 · [原件 L1348](../../tasks/p15-2b-route.json#L1348) · 原批 2B

- 设计 [模块 10.2](10-modules.md#L764)，[读](../../tasks/p15-2b-route.json#L1360) `route-9-3`、`route-9-4`、`route-13-4`、`00-5`。M-104 到 M-107、M-135、M-136。
- 卡约 按实际模型窗口预留回复空间，大结果保留引用，缓存断点和用量核对供应商输入。拒绝 把共享前缀用量整份重复分摊给每个片段。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [anthropic.rs](../../../crates/agent-std/src/provider/anthropic.rs)。测试 8 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CTX-03、CTX-08、BUD-09。片 think-2B-1。功能点名 08.3，例名反查 08.3，场景 —。

**保留理由**　各自四舍五入，五样加起来差一两个 token。或缓存读没算进去。用 `just_below_the_line_does_not_compact` 锁住“已用 70903 和 70904 各跑一次压缩器”的实际结果。与 `large_result_stays_a_reference` 联合复核，按各自 then 判。合法输入保护不代替拒绝样本，另按 reject 破坏。若 把共享前缀用量整份重复分摊给每个片段 仍能过，重开此卡断言与实跑证据。

- 等 P15-M06、P15-M10、P15-M13。隐式等 P15-G06。解锁 P15-M35、P15-X13。
- [上游](../../tasks/p15-2b-route.json#L1399) `build_body`、`cache_ttl` ← P15-M07、`Ladder` ← P15-M13、`Brief` ← P15-M30、`sections`。非前置引用 P15-M30 材料包头一块是兄弟都一样的，断点打在它末尾。直接使用者 P15-M35。
- 写集 owns `crates/agent-std/src/provider/gauge.rs`。edits `crates/agent-std/src/provider/anthropic.rs`、`crates/agent-std/src/compact/ladder.rs`。tests `crates/agent-std/tests/route/provider_gauge.rs`。[change](../../tasks/p15-2b-route.json#L1405) 2 项，[write](../../tasks/p15-2b-route.json#L1408) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-route.json#L1396) 2。[挑战 4](../../tasks/_p15-challenges.json#L313)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-route.json#L1410) 1=1、2=2、3=6、4=7,8、5=5、6=4,3。[点名](../../tasks/p15-2b-route.json#L1361) 1 `compaction_line_numbers`、2 `just_below_the_line_does_not_compact`、3 `large_result_stays_a_reference` ✓、4 `fixed_head_hash_is_stable` ✓、5 `first_brief_block_gets_its_own_breakpoint`、6 `split_shares_usage_by_bytes`、7 `cache_hit_ratio`、8 `unused_material_share`。
- —。红 `cargo nextest run -p agent-std --features testkit --test route provider_gauge::`。绿 同命令。

### P15-M32

**能换的上下文做法** · 批 2B · 无 kind · M · 47 轮 · 选替组控 · [原件 L1418](../../tasks/p15-2b-route.json#L1418) · 原批 2B

- 设计 [模块 10.6](10-modules.md#L828)，[读](../../tasks/p15-2b-route.json#L1430) `route-11`、`base-5-1`、`act-6-3`、`00-8`。M-118 到 M-123、M-146、M-157。
- 卡约 内置与可替换上下文引擎共用必留项和撤回约束，无配置时请求字节不变。拒绝 允许扩展压缩器删除禁止事项以满足长度。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 17 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) CTX-05。片 think-2B-1。功能点名 08.5，例名反查 08.5，场景 —。

**只补验收**　原约　命令可替换上下文引擎，必留项和超时回退已规划。建议补入 cases 和对应施工组。验命令排队时撤销材料后，重试和内置回退均从当前允许内容重建。理由与反例　老引擎的成功结果可能已过期。
**验收差异**　`review_m32_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。延迟返回旧正文再撤材料，下一请求不含该正文，仍带必验条件。合法引擎输出保持原样。取证 `crates/agent-runner/tests/route/route_engine.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-B48、P15-M30、P15-P15。隐式等 P15-G06。解锁 P15-B52、P15-X13、P15-X28、P15-X42。
- [上游](../../tasks/p15-2b-route.json#L1507) `ask` ← P15-B48、`brief` ← P15-M30、`one_shot` ← P15-L05、`small` ← P15-M01、`withdraw` ← P15-P15、`of` ← P15-P13、`fits` ← P15-P14、`run_compactor_suite` ← P15-D25。直接使用者 P15-X28、P15-B40。
- 写集 owns `crates/agent-runner/src/route/engine.rs`、`crates/agent-std/src/compact/command.rs`。edits `crates/agent-runner/src/route/brief.rs`、`crates/agent-runner/src/task/withdraw.rs`。tests `crates/agent-runner/tests/route/route_engine.rs`。fixtures `tests/data/context/`。[change](../../tasks/p15-2b-route.json#L1516) 2 项，[write](../../tasks/p15-2b-route.json#L1519) 2 项。
- 整卡附项 [benign](../../tasks/p15-2b-route.json#L1503) 3。[挑战 4](../../tasks/_p15-challenges.json#L314)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-route.json#L1522) 1=1,9、2=6,7、3=5,2,10、4=8、5=17,3,4、6=13,14、7=12,11、8=15,16。[点名](../../tasks/p15-2b-route.json#L1431) 1 `same_cases_pass_both_engines`、2 `your_engine_serves_helpers_and_the_retry_after_a_cut`、3 `one_process_per_call_with_these_ops`、4 `engine_only_gets_the_ops_it_takes`、5 `engine_cannot_drop_must`、6 `declared_forgets_gets_private`、7 `keeps_but_cannot_forget_gets_normal_only`、8 `engine_timeout_uses_builtin`、9 `no_engine_configured_same_bytes` ✓、10 `pack_context_only_when_named`、11 `revoked_material_not_reused`、12 `cache_key_tracks_content_and_version`、13 `long_file_comes_with_one_shared_summary`、14 `no_summary_never_stops_the_step`、15 `forget_by_source_twice_same`、16 `withdrawn_file_leaves_no_summary`、17 `command_compactor_passes_the_contract`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test route route_engine::`。绿 同命令。

### P15-M35

**插话** · 批 2B · 无 kind · M · 54 轮 · 选组定控 · [原件 L1532](../../tasks/p15-2b-route.json#L1532) · 原批 2B

- 设计 [模块 10.5](10-modules.md#L810)，[读](../../tasks/p15-2b-route.json#L1544) `route-8-2`、`runner-14`、`route-12-1`、`00-5`。M-95 到 M-97。runner.md R-104 的 mode 和 files，session send、task note 都接上。session cancel 的 back。
- 卡约 插话按模式进入下一轮或等待队列，不中断在途工具，停止时归还排队内容。拒绝 把排队消息提前塞入当前执行中的模型调用。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 13 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) GOAL-07。片 think-2B-2。功能点名 06.4，例名反查 06.4，场景 —。

**保留理由**　按“包含某几个字”认，把正经的要求当成问进度或新任务。用 `queued_message_survives_restart` 锁住“断电，重开，停稳”的实际结果。与 `progress_question_costs_nothing` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 把排队消息提前塞入当前执行中的模型调用 仍能过，重开此卡断言与实跑证据。

- 等 P15-M14、P15-M31、P15-M39、P15-R31。隐式等 P15-G06、P15-X43。解锁 P15-C36、P15-X13。
- [上游](../../tasks/p15-2b-route.json#L1603) `post` ← P15-A18、`send` ← P15-R22、`drain` ← P15-R31、`blocks` ← P15-M14、`split` ← P15-M31、`note` ← P15-R10。直接使用者 P15-C36、P15-S37。
- 写集 owns `crates/agent-runner/src/route/interject.rs`。edits `crates/agent-runner/src/drive/mail.rs`、`crates/agent-runner/src/task/change.rs`、`crates/agent-runner/src/task/session.rs`、`crates/agent-cli/src/cmd/task.rs`、`crates/agent-cli/tests/runner/task_cmd.rs`、`crates/agent-runner/src/message/store.rs`。tests `crates/agent-runner/tests/route/route_interject.rs`。[change](../../tasks/p15-2b-route.json#L1610) 6 项，[write](../../tasks/p15-2b-route.json#L1617) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-route.json#L1600) 4。[挑战 3](../../tasks/_p15-challenges.json#L316)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-route.json#L1619) 1=3,5,6,7、2=4,12、3=1,9、4=2、5=10、6=8,11、7=13。[点名](../../tasks/p15-2b-route.json#L1545) 1 `each_mode_enters_at_its_time`、2 `files_go_in_the_same_message`、3 `progress_question_costs_nothing`、4 `new_work_prefix_makes_a_new_task`、5 `unsure_goes_to_worker`、6 `direct_chat_is_not_sorted` ✓、7 `phone_and_web_chat_are_not_sorted` ✓、8 `read_means_a_reply_covers_it`、9 `queued_message_survives_restart`、10 `stopping_gives_back_what_was_queued`、11 `session_get_says_where_the_context_went`、12 `replying_new_splits_the_last_message_off`、13 `note_takes_a_mode_on_the_command_line`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test route route_interject:: && cargo nextest run -p agent-cli --test runner task_cmd::`。绿 同命令。

### P15-M36

**换东西的全表测试，和几条从头到尾的** · 批 2B · tests · L · 54 轮 · 选组定控 · [原件 L1629](../../tasks/p15-2b-route.json#L1629) · 另审，若采纳在原批骨架前定兼容面，批 2B

- 设计 [模块 10.5](10-modules.md#L810)，[读](../../tasks/p15-2b-route.json#L1641) `route-1`、`route-3-1`、`route-7-2`、`flow-8`、`00-10`。1.1 的表每行一例，@small 各写一处。M-1 到 M-4、M-142。way_end_to_end.rs 三条从头到尾，M-29 选的方式真到了干活的模型、M-85 补的审查真有人做、M-116 分到压缩以前。auto.md W-84、W-88 里子流程在真的驱动器上走到的那一半（展开归 P15-R33，它排在 P15-W04 后面）。runner.md R-37 里整步换掉的。
- 卡约 从命令行到执行中切换模型及岗位逐条核最终生效范围，崩溃不重复切换，错误图明确失败。拒绝 本次临时覆盖被写回岗位默认配置。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 29 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) MOD-01、MOD-02、MOD-07、GRA-10。片 judge-2B-2。功能点名 07.4，例名反查 07.4、19.4，场景 —。

**另审增量**　原约　按来源逐项测切换。包含一人并行读和实际分工。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。把工具种数、单轮请求、执行重叠、子任务计数分开测。保留原并发默认值，严格串行单测另审。理由与反例　一名助手不要求同轮多次调用。模型参数不能强制执行串行。
**验收差异**　`review_m36_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。交互父每轮一次、两轮异步派工，各子工具并发峰值一，资源足时子任务有重叠。单槽能等一个，单次模式仍等结果。取证 `crates/agent-runner/tests/route/swap_table.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-A01、P15-A06、P15-A09、P15-M23、P15-M25、P15-R27、P15-R31、P15-R33、P15-V13。隐式等 P15-G06、P15-X49。解锁 P15-D13、P15-X13、P15-X17。
- [上游](../../tasks/p15-2b-route.json#L1765) `plan` ← P15-B11、`replan` ← P15-R27、`next` ← P15-M25、`plan` ← P15-R33、`review` ← P15-V13、`branch` ← P15-R22、`app_with` ← P15-G04。直接使用者 —。
- 写集 tests `crates/agent-runner/tests/route/swap_table.rs`、`crates/agent-runner/tests/route/way_end_to_end.rs`。[change](../../tasks/p15-2b-route.json#L1773) 0 项，[write](../../tasks/p15-2b-route.json#L1774) 0 项。
- 整卡附项 [benign](../../tasks/p15-2b-route.json#L1761) 2。[挑战 10](../../tasks/_p15-challenges.json#L317)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-route.json#L1775) 1=1,2,3,4,5,6,7,8,9,10、2=15,16,17,18,19、3=12,13,14,11,22,23,20、4=21、5=24,25,26、6=27,28,29。[点名](../../tasks/p15-2b-route.json#L1642) 1 `cli_flag`、2 `chat_model`、3 `flow_step`、4 `map_item`、5 `agent_call`、6 `role_file`、7 `agent_post`、8 `task_flag`、9 `defaults`、10 `by_purpose`、11 `on_retry`、12 `patch_now`、13 `patch_next`、14 `patch_restart`、15 `need_only`、16 `effort_only_keeps_the_role_model`、17 `model_wins_but_need_still_binds`、18 `unknown_name_rejected_at_load_and_at_patch`、19 `at_small_works_everywhere_a_model_goes`、20 `every_change_says_what_and_why`、21 `other_settings_swap_like_models`、22 `patch_now_crash_then_swaps`、23 `change_model_keeps_done_steps`、24 `five_quotes_are_read_in_parallel_by_one_agent`、25 `design_without_review_is_checked_by_someone_else`、26 `fork_before_compaction_sends_the_original`、27 `taking_a_step_out_takes_its_checks_along_and_asks`、28 `missing_version_blocks_then_import_resumes`、29 `broken_flow_inside_a_running_task_is_not_asked_about`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test route swap_table:: way_end_to_end::`。绿 同命令。

### P15-M38

**加新模型的命令** · 批 2B · 无 kind · S · 55 轮 · 选控 · [原件 L1784](../../tasks/p15-2b-route.json#L1784) · 原批 2B

- 设计 [模块 10.2](10-modules.md#L764)，[读](../../tasks/p15-2b-route.json#L1796) `route-5-1`、`route-5-3`、`route-6-4`、`base-10-1`、`00-9`。M-150，openagent model add &lt;厂商&gt;/&lt;模型&gt;，约 120 行。
- 卡约 按需查询新增模型，名称冲突带厂商前缀，离线只给模板，原配置逐字不变。拒绝 同名模型直接覆盖已有服务与密钥引用。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 7 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) MOD-12。片 think-2B-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　目录里的字直接拼进 TOML，一个引号就能多出一段配置。用 `existing_entry_is_never_overwritten` 锁住“add openai/gpt-6.2-sol。另把一个表里没有的模型连着 add 两次”的实际结果。与 `nothing_is_fetched_unless_asked` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 同名模型直接覆盖已有服务与密钥引用 仍能过，重开此卡断言与实跑证据。

- 等 P15-M18、P15-M29。隐式等 P15-G06。解锁 P15-X13。
- [上游](../../tasks/p15-2b-route.json#L1833) `parse`、`replace_file` ← P15-G02、`openai_responses` ← P15-M18、`model_cmd` ← P15-M29、`toml_edit`、`jiff`。直接使用者 —。
- 写集 owns `crates/agent-runner/src/route/add.rs`。edits `crates/agent-cli/src/cmd/model.rs`、`crates/agent-runner/src/route/cmd.rs`、`crates/agent-cli/tests/route/cmd_model.rs`。tests `crates/agent-runner/tests/route/route_add.rs`。[change](../../tasks/p15-2b-route.json#L1840) 3 项，[write](../../tasks/p15-2b-route.json#L1844) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-route.json#L1829) 1、[evidence](../../tasks/p15-2b-route.json#L1830) 1。[挑战 4](../../tasks/_p15-challenges.json#L319)。外环[主责 / by](goal-outer.md) 0 / 0。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-route.json#L1846) 1=1、2=2,3、3=5、4=4,6,7。[点名](../../tasks/p15-2b-route.json#L1797) 1 `new_model_is_written_with_unsure_marks`、2 `name_taken_by_another_vendor_gets_a_prefix`、3 `existing_entry_is_never_overwritten`、4 `session_can_add_a_model`、5 `offline_prints_a_template`、6 `nothing_is_fetched_unless_asked`、7 `model_add_runs_from_the_command_line`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test route route_add:: && cargo nextest run -p agent-cli --test route cmd_model::`。绿 同命令。

### P15-M39

**对话里把大活交成任务。认出已有的流程** · 批 2B · 无 kind · M · 51 轮 · 选组定控 · [原件 L1852](../../tasks/p15-2b-route.json#L1852) · 另审，若采纳在原批骨架前定兼容面，批 2B

- 设计 [模块 10.5](10-modules.md#L810)，[读](../../tasks/p15-2b-route.json#L1864) `runner-4`、`route-3`、`tools-3`、`base-11`、`tools-14-1`。runner.md R-163。M-162。M-28 里第 2B 批才加的三句。tools.md T-109。
- 卡约 复杂对话只提交一次任务，恢复不重复，已有流程可跨语言发现，普通聊天无额外询问。拒绝 每轮简单对话都调用流程识别模型。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [system.md](../../../crates/agent-std/prompts/system.md)。测试 12 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) GOAL-03、GOAL-04。片 think-2B-2。功能点名 06.3，例名反查 —，场景 PT20。

**另审增量**　原约　对话可以发现并交接到相似的既有流程，重放交接仅一次。若获批准，建议在 what、contract.accept/reject、how 和 cases 中写明下列规则。明确禁用自动匹配、只可点名和强制版本的分支。提交沿用任务级不可放宽约束。理由与反例　不能凭相同标题或相似语义启动未指定的替代流程。
**验收差异**　`review_m39_bounded`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。要求 v3、仅 v4 可用时零替代，给出原因。允许选择时匹配原样，断电重试仍只交一次。取证 `crates/agent-runner/tests/route/chat_submit.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-A05、P15-B20、P15-R33、P15-T05。隐式等 P15-G06、P15-X43、P15-X44、P15-X49。解锁 P15-M35、P15-X13。
- [上游](../../tasks/p15-2b-route.json#L1921) `create` ← P15-R08、`link` ← P15-R31、`ask_json` ← P15-M20、`Embedder` ← P15-K04、`with_meaning` ← P15-K02、`terms` ← P15-T04、`get` ← P15-W04。直接使用者 —。
- 写集 edits `crates/agent-runner/src/tools/task.rs`、`crates/agent-runner/src/drive/plan.rs`、`crates/agent-runner/src/route/way.rs`、`crates/agent-runner/src/route/goal.rs`、`crates/agent-std/src/tools/find_tool.rs`、`crates/agent-std/prompts/system.md`、`crates/agent-std/tests/base/prompts_split.rs`、`crates/agent-runner/tests/route/route_way.rs`。tests `crates/agent-runner/tests/route/chat_submit.rs`、`crates/agent-runner/tests/route/way_flow.rs`。[change](../../tasks/p15-2b-route.json#L1929) 8 项，[write](../../tasks/p15-2b-route.json#L1938) 0 项。
- 整卡附项 [benign](../../tasks/p15-2b-route.json#L1917) 1、[evidence](../../tasks/p15-2b-route.json#L1918) 2。[挑战 12](../../tasks/_p15-challenges.json#L320)。外环[主责 / by](goal-outer.md) 0 / 11。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-route.json#L1939) 1=1,4、2=2,3、3=5、4=10,7、5=6,8,9、6=11、7=12。[点名](../../tasks/p15-2b-route.json#L1865) 1 `chat_hands_big_work_over`、2 `no_gateway_means_do_it_here`、3 `more_rights_wait_for_your_click`、4 `same_call_after_a_cut_is_one_task`、5 `the_paragraph_gains_three_sentences`、6 `same_job_in_other_words_uses_your_flow`、7 `short_or_other_language_ask_still_finds_the_flow`、8 `looks_alike_but_is_another_job`、9 `private_ask_is_matched_only_by_who_may_see_it`、10 `ordinary_sentence_asks_nothing_about_flows` ✓、11 `full_name_with_missing_inputs_asks_for_them`、12 `find_tool_lists_flows`。
- linux。红 `cargo nextest run -p agent-runner --features testkit --test route chat_submit:: way_flow:: route_way:: && cargo nextest run -p agent-std --features testkit --test base prompts_split::`。绿 同命令。

### P15-M37

**语音、图像，和你自己的向量服务** · 批 4 · 无 kind · M · 74 轮 · 扩选替控 · [原件 L6](../../tasks/p15-4-route.json#L6) · 原批 4

- 设计 [模块 10.7](10-modules.md#L849)，[读](../../tasks/p15-4-route.json#L18) `route-14`、`00-9`、`route-4-2`、`ledger-7-1`。第 14 节。
- 卡约 音频成为任务文本且转录成本只记一次，向量服务乱序返回仍按原输入对应。拒绝 中断重试重复计入同一份音频费用。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [models.rs](../../../crates/agent-std/src/config/models.rs)。测试 17 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) MOD-14。片 wire-4。功能点名 —，例名反查 —，场景 —。

**保留理由**　只算了整分钟、向下取整，或把字符数当字节数。用 `cut_around_booking_a_transcript` 锁住“转完以后，分别断在 budget::settle 那次提交的前、后。重开，跑到没事做”的实际结果。与 `chat_without_media_config_starts` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 中断重试重复计入同一份音频费用 仍能过，重开此卡断言与实跑证据。

- 等 P15-M04。隐式等 P15-G08。解锁 P15-C15、P15-K12、P15-T28、P15-X21、P15-X30。
- [上游](../../tasks/p15-4-route.json#L94) `send`、`enter` ← P15-M04、`mark_for` ← P15-M03、`fits` ← P15-P14、`blocks` ← P15-M14、`reqwest`、`Blobs`。直接使用者 P15-C15、P15-K12、P15-T28。
- 写集 owns `crates/agent-std/src/media.rs`。edits `crates/agent-std/src/provider/attach.rs`、`crates/agent-std/tests/route/provider_attach.rs`、`crates/agent-std/src/config/models.rs`、`crates/agent-runner/src/route/brief.rs`、`crates/agent-runner/src/task/session.rs`。tests `crates/agent-std/tests/route/media.rs`、`crates/agent-runner/tests/route/brief_media.rs`。[change](../../tasks/p15-4-route.json#L102) 5 项，[write](../../tasks/p15-4-route.json#L108) 1 项。
- 整卡附项 [benign](../../tasks/p15-4-route.json#L90) 1、[evidence](../../tasks/p15-4-route.json#L91) 1。[挑战 5](../../tasks/_p15-challenges.json#L318)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-route.json#L110) 1=9,10,11,14、2=7,8,12、3=1,2、4=5,3,4、5=6、6=13、7=15,16,17。[点名](../../tasks/p15-4-route.json#L19) 1 `embed_order_restored`、2 `embed_batches_of_96_and_checks_dimensions`、3 `transcript_without_times_invents_none`、4 `transcript_with_times_keeps_each_sentence`、5 `too_big_audio`、6 `speech_and_image_are_stored_as_blobs`、7 `errors_limits_and_privacy_are_the_same_as_chat`、8 `retries_at_most_three_and_never_regenerates_a_cut_answer`、9 `not_configured_says_how`、10 `the_only_one_configured_is_used`、11 `embed_and_rerank_are_named_in_find`、12 `empty_key_sends_no_auth_header`、13 `cost_is_recorded_from_the_price`、14 `chat_without_media_config_starts` ✓、15 `dropped_audio_is_transcribed_when_configured`、16 `audio_given_to_a_task_costs_and_arrives_as_text`、17 `cut_around_booking_a_transcript`。
- —。红 `cargo nextest run -p agent-std --features testkit --test route media:: provider_attach:: && cargo nextest run -p agent-runner --features testkit --test route brief_media::`。绿 同命令。
