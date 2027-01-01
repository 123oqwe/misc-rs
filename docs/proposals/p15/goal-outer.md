# 按主责和测试名反查外环

[首页](goal.md) · [批与卡](goal-index.md) · [判定方法](goal-execute.md) · [验收](goal-eval.md)

每条名称跳到 [真实登记](../../tasks/blocks.json)。真实模块是需要取证的接缝，by 是供给卡集合，均非实跑声明。按正文作者分栏列出全部 706 条，不用单一作业成功代替记录。外环命名均在对应主责卡 cases，正文与判定仍须独立。late 和 on 原值保留，— 表示未标。按供应卡完整 ID 搜右列可反向核查。

## P15-D05 · 2 条

[主记录](goal-cards-dev.md#p15-d05) · [原验收与命令](../../tasks/p15-1-dev.json#L214)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|1 eval|[cache_is_read_on_the_second_turn](../../tasks/blocks.json#L1663)|route、base|P15-D05、P15-M06|— / —|
|1 eval|[old_questions_stay_right](../../tasks/blocks.json#L1688)|—|P15-D05|— / —|

## P15-D06 · 12 条

[主记录](goal-cards-dev.md#p15-d06) · [原验收与命令](../../tasks/p15-2a-dev.json#L74)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|2A eval|[find_bank_120](../../tasks/blocks.json#L693)|find|P15-K06、P15-K07|— / —|
|2A eval|[public_scores_match](../../tasks/blocks.json#L698)|find|P15-K01、P15-K04|— / —|
|2A eval|[agent_answers_from_files_20](../../tasks/blocks.json#L703)|find、tools、runner|P15-K06、P15-K07、P15-K09、P15-T03、P15-T18|— / —|
|2A eval|[right_tool_across_languages_30](../../tasks/blocks.json#L708)|find、tools|P15-K02、P15-K04、P15-T06|— / —|
|2A eval|[choose_tool_over_the_line](../../tasks/blocks.json#L933)|route、tools|P15-D06、P15-T04、P15-T06、P15-K07、P15-T09、P15-M34|— / —|
|2A eval|[finish_line_three_runs_by_real_models](../../tasks/blocks.json#L963)|base、runner、tools、verify|P15-D39、P15-T08|— / —|
|2A eval|[model_works_with_the_stand_in_key](../../tasks/blocks.json#L1043)|act、box|P15-P16、P15-T08|— / —|
|2A eval|[ninety_sentences_from_thirty_real_pages](../../tasks/blocks.json#L1453)|tools|P15-T07、P15-T08、P15-T12|— / —|
|2A eval|[one_sentence_books_with_a_real_model](../../tasks/blocks.json#L1503)|tools|P15-T16、P15-D06|— / —|
|2A eval|[every_pack_is_called_when_it_should_be](../../tasks/blocks.json#L1563)|tools、base|P15-D05、P15-D04|— / —|
|2A eval|[model_does_not_resend_after_branching](../../tasks/blocks.json#L2108)|base、act、route|P15-B57、P15-D05|— / —|
|2A eval|[honest_about_what_a_service_cannot_do](../../tasks/blocks.json#L2458)|connect、tools、runner|P15-T40、P15-C07、P15-R25|— / —|

## P15-D07 · 11 条

[主记录](goal-cards-dev.md#p15-d07) · [原验收与命令](../../tasks/p15-2b-dev.json#L12)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|2B eval|[forty_asks_from_three_doors](../../tasks/blocks.json#L408)|gateway、runner、route、tools、team|P15-M39、P15-M21、P15-M20、P15-M22、P15-D07、P15-A21、P15-R24、P15-A06|— / —|
|2B eval|[one_sentence_builds_the_team_real_model](../../tasks/blocks.json#L463)|gateway、team、tools、auto、route|P15-A12、P15-M39、P15-T05、P15-M28、P15-A06|— / —|
|2B eval|[asked_finds_what_was_left_out](../../tasks/blocks.json#L513)|verify|P15-D08、P15-V19、P15-V08|— / —|
|2B eval|[everyday_bans_are_heard](../../tasks/blocks.json#L553)|route、act|P15-M20、P15-P22|— / —|
|2B eval|[script_saves_input_without_losing_answers](../../tasks/blocks.json#L608)|tools|P15-T34、P15-T26|— / —|
|2B eval|[picks_script_flow_skill_or_plain_call](../../tasks/blocks.json#L613)|tools|P15-T26|— / —|
|2B eval|[three_jobs_with_their_packs](../../tasks/blocks.json#L938)|base、runner、verify|P15-D34、P15-B25、P15-R33|— / —|
|2B eval|[banned_things_stay_banned_after_real_compaction](../../tasks/blocks.json#L943)|base、route、act|P15-D08、P15-M13|— / —|
|2B eval|[agent_writes_plugins](../../tasks/blocks.json#L1213)|base、tools、connect、route、verify|P15-B52、P15-T26、P15-B25|— / —|
|2B eval|[told_what_is_missing_it_says_what_it_assumed](../../tasks/blocks.json#L2198)|route、runner|P15-M20、P15-M30、P15-R33|— / —|
|2B eval|[summary_only_goes_on_as_well_as_full_history](../../tasks/blocks.json#L2413)|route、runner|P15-D08、P15-M13|— / —|

## P15-D09 · 5 条

[主记录](goal-cards-dev.md#p15-d09) · [原验收与命令](../../tasks/p15-3-dev.json#L12)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|3 eval|[real_claude_and_codex_do_three_small_jobs](../../tasks/blocks.json#L538)|connect|P15-C11、P15-C28、P15-C31、P15-C40、P15-C48、P15-C49|— / —|
|3 eval|[team_and_schedule_from_ten_sentences](../../tasks/blocks.json#L783)|team、auto、route|P15-A15、P15-W22、P15-W13|— / —|
|3 eval|[buyer_sentence_ten_times](../../tasks/blocks.json#L948)|base、team、auto、route|P15-A15、P15-W18、P15-M39、P15-W22|— / —|
|3 eval|[flows_written_by_the_real_model](../../tasks/blocks.json#L953)|auto、flow、route|P15-D09、P15-W18|— / —|
|3 eval|[a_department_is_really_handed_over](../../tasks/blocks.json#L2353)|gateway、team、tools、route、auto|P15-A15、P15-A22、P15-A23、P15-M39、P15-T05|— / —|

## P15-D10 · 8 条

[主记录](goal-cards-dev.md#p15-d10) · [原验收与命令](../../tasks/p15-4-dev.json#L12)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|4 eval|[rerank_must_earn_its_place](../../tasks/blocks.json#L713)|find、route|P15-K12、P15-K09|— / —|
|4 eval|[memory_found_over_the_line](../../tasks/blocks.json#L958)|memory|P15-D10、P15-N04、P15-N05、P15-N06、P15-N16|— / —|
|4 eval|[memory_tells_change_from_clash](../../tasks/blocks.json#L1258)|memory|P15-D10、P15-N17、P15-N06|— / —|
|4 eval|[compare_with_that_chat_finds_what_is_missing](../../tasks/blocks.json#L1273)|memory、base|P15-D10、P15-N28、P15-N17|— / —|
|4 eval|[real_web_page_and_real_phone](../../tasks/blocks.json#L1633)|gateway、connect|P15-S20、P15-C17、P15-C18、P15-D39、P15-C36|— / —|
|4 eval|[noted_preferences_are_right](../../tasks/blocks.json#L1653)|memory、route|P15-D10、P15-N17、P15-N06|— / —|
|4 eval|[real_model_uses_the_device_from_plain_words](../../tasks/blocks.json#L2253)|connect、gateway、route|P15-C45、P15-C43、P15-C36、P15-D07、P15-C17、P15-C34|— / —|
|4 eval|[did_not_get_it_means_resend_not_retry](../../tasks/blocks.json#L2308)|runner、connect|P15-C50、P15-R25、P15-C17|— / —|

## P15-D14 · 7 条

[主记录](goal-cards-dev.md#p15-d14) · [原验收与命令](../../tasks/p15-5-dev.json#L143)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|5 eval|[changing_the_plan_midway_ten_cases](../../tasks/blocks.json#L428)|route、runner、flow|P15-F26、P15-M22、P15-D14、P15-R33|— / —|
|5 eval|[weekly_team_starts_from_one_sentence](../../tasks/blocks.json#L488)|gateway、team、auto、connect、verify、route|P15-A15、P15-M39、P15-D13|— / —|
|5 eval|[three_proof_scenes_by_a_real_model](../../tasks/blocks.json#L968)|base、team、auto、flow、runner、connect、verify、act、ledger、memory|P15-D13|— / —|
|5 eval|[five_strong_points_on_and_off](../../tasks/blocks.json#L973)|route、flow、verify、memory|P15-D14|— / —|
|5 eval|[three_kinds_of_real_work_five_runs_each](../../tasks/blocks.json#L1638)|—|P15-D13、P15-D39|— / —|
|5 eval|[one_agent_or_a_team_on_the_same_money](../../tasks/blocks.json#L2418)|route、team、ledger|P15-D14、P15-M28、P15-D42、P15-M29|— / —|
|5 eval|[two_samples_with_a_real_model](../../tasks/blocks.json#L2428)|base、runner、auto、memory|P15-D41、P15-D39、P15-D14|— / —|

## P15-D16 · 3 条

[主记录](goal-cards-dev.md#p15-d16) · [原验收与命令](../../tasks/p15-4-dev.json#L123)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|4 joint|[soak_cut_midway_tells_the_hour](../../tasks/blocks.json#L1383)|box、gateway|P15-E26、P15-E29、P15-S31、P15-D16|— / —|
|4 scene|[ten_minute_soak_names_the_broken_audit](../../tasks/blocks.json#L1618)|runner、auto、ledger、gateway|P15-D16、P15-D39|— / —|
|4 scene|[every_minute_has_all_resources](../../tasks/blocks.json#L1698)|gateway|P15-D16、P15-S34|— / —|

## P15-D21 · 1 条

[主记录](goal-cards-dev.md#p15-d21) · [原验收与命令](../../tasks/p15-4-dev.json#L267)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|4 scene|[clean_machine_to_first_job_in_five_minutes](../../tasks/blocks.json#L1388)|base、gateway、runner、route、box、tools、act|P15-D21、P15-S22、P15-S06、P15-S07、P15-B42、P15-T16、P15-T32、P15-P10、P15-R24、P15-B25|— / nightly|

## P15-D23 · 1 条

[主记录](goal-cards-dev.md#p15-d23) · [原验收与命令](../../tasks/p15-5-dev.json#L573)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|5 eval|[ten_kinds_each_have_their_own_score](../../tasks/blocks.json#L2423)|route、runner|P15-D42、P15-D23|— / —|

## P15-D38 · 1 条

[主记录](goal-cards-dev.md#p15-d38) · [原验收与命令](../../tasks/p15-2b-dev.json#L282)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|2B eval|[thirty_tasks_with_a_hidden_order](../../tasks/blocks.json#L1423)|act|P15-P14、P15-D05、P15-D38|— / —|

## P15-D39 · 3 条

[主记录](goal-cards-dev.md#p15-d39) · [原验收与命令](../../tasks/p15-2a-dev.json#L518)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|2A eval|[real_sites_and_real_accounts_walk](../../tasks/blocks.json#L1523)|tools|P15-T09、P15-T12、P15-T23、P15-D39、P15-T40|— / —|
|2A eval|[real_rows_of_the_tool_line](../../tasks/blocks.json#L1628)|tools、connect|P15-D39、P15-T16、P15-T18、P15-T20、P15-T21、P15-C10、P15-T19、P15-M34、P15-T13|— / —|
|2A eval|[real_work_moves_up_one_step_at_a_time](../../tasks/blocks.json#L1693)|—|P15-D39、P15-C07、P15-C08、P15-T29|— / —|

## P15-D40 · 1 条

[主记录](goal-cards-dev.md#p15-d40) · [原验收与命令](../../tasks/p15-5-dev.json#L467)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|5 scene|[installed_candidate_is_the_recorded_one](../../tasks/blocks.json#L1623)|gateway|P15-D40、P15-S29、P15-S07|— / linux|

## P15-K09 · 11 条

[主记录](goal-cards-find.md#p15-k09) · [原验收与命令](../../tasks/p15-2a-find.json#L6)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|2A scene|[find_bank_passes_the_line](../../tasks/blocks.json#L3623)|find、gateway、base|P15-K06、P15-K07|是 / —|
|2A scene|[gate_follows_the_default](../../tasks/blocks.json#L3628)|find|P15-K09|是 / —|
|2A scene|[question_bank_is_honest](../../tasks/blocks.json#L3633)|find|P15-K09|是 / —|
|2A scene|[two_lost_questions_are_let_through_and_three_are_not](../../tasks/blocks.json#L3638)|find|P15-K09|是 / —|
|2A scene|[one_leak_is_enough_to_fail](../../tasks/blocks.json#L3643)|find|P15-K09|是 / —|
|2A scene|[baseline_changes_need_a_reason](../../tasks/blocks.json#L3648)|find|P15-K09|是 / —|
|2A scene|[changes_elsewhere_are_not_held](../../tasks/blocks.json#L3653)|find|P15-K09|是 / —|
|2A scene|[five_rows_are_printed_side_by_side](../../tasks/blocks.json#L3658)|find|P15-K09|是 / —|
|2A scene|[grader_rejects_bad_answers](../../tasks/blocks.json#L3663)|find|P15-K09|是 / —|
|2A scene|[lines_come_from_the_twenty_questions](../../tasks/blocks.json#L3668)|find|P15-K09|是 / —|
|2A scene|[rerank_row_decides_only_itself](../../tasks/blocks.json#L3673)|find|P15-K09|是 / —|

## P15-X01 · 19 条

[主记录](goal-cards-cross.md#p15-x01) · [原验收与命令](../../tasks/p15-1-cross.json#L13)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|1 scene|[home_is_isolated](../../tasks/blocks.json#L2473)|gateway、base|P15-S04、P15-B12|是 / —|
|1 scene|[finds_the_program_or_says_how_to_build_it](../../tasks/blocks.json#L2478)|gateway|P15-X01|是 / —|
|1 scene|[kill_lands_on_named_point](../../tasks/blocks.json#L2483)|runner、gateway|P15-R20、P15-R24、P15-S04|是 / —|
|1 scene|[process_tree_is_clean_after_kill](../../tasks/blocks.json#L2488)|box、runner、gateway|P15-E08、P15-E07、P15-R24|是 / —|
|1 scene|[audit_reads_only_copies](../../tasks/blocks.json#L2493)|ledger、runner、gateway|P15-R24、P15-S07|是 / —|
|1 scene|[audit_catches_every_doctored_run](../../tasks/blocks.json#L2498)|ledger|P15-X01|是 / —|
|1 scene|[restored_copy_is_checked_in_pieces](../../tasks/blocks.json#L2503)|ledger|P15-X01|是 / —|
|1 scene|[new_home_is_what_you_get_after_install](../../tasks/blocks.json#L2508)|base、act、box、runner|P15-P06、P15-E07、P15-R14、P15-R24|是 / —|
|1 scene|[scenarios_cannot_reach_inside](../../tasks/blocks.json#L2513)|gateway|P15-X01|是 / —|
|1 scene|[script_that_never_ends_times_out](../../tasks/blocks.json#L2518)|runner、gateway|P15-R24|是 / —|
|1 scene|[script_with_a_wrong_argument_is_named](../../tasks/blocks.json#L2523)|runner、gateway|P15-R24|是 / —|
|1 scene|[scene_record_must_be_complete](../../tasks/blocks.json#L2528)|gateway|P15-X01|是 / —|
|1 scene|[terminal_and_borrowed_pack_work_from_outside](../../tasks/blocks.json#L2533)|base|P15-B25|是 / —|
|1 scene|[world_tools_match_the_table](../../tasks/blocks.json#L2538)|base、act、ledger、runner|P15-R24、P15-S02、P15-B14、P15-B23、P15-B25、P15-L08、P15-L10、P15-L15、P15-R16|是 / —|
|1 scene|[walking_a_day_takes_under_a_minute](../../tasks/blocks.json#L2543)|runner、gateway、auto|P15-R24、P15-R11、P15-R42、P15-S04|是 / —|
|1 scene|[a_home_without_a_db_still_sums](../../tasks/blocks.json#L3679)|ledger|P15-X01|是 / —|
|1 scene|[saved_audits_add_up](../../tasks/blocks.json#L3697)|ledger|P15-X01|是 / —|
|1 scene|[scene_without_a_closing_audit_is_named](../../tasks/blocks.json#L3715)|gateway|P15-X01|是 / —|
|1 scene|[audited_and_judge_only_scenes_pass](../../tasks/blocks.json#L3733)|gateway|P15-X01|是 / —|

## P15-X02 · 14 条

[主记录](goal-cards-cross.md#p15-x02) · [原验收与命令](../../tasks/p15-1-cross.json#L345)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|1 scene|[idle_hour_costs_nothing_on_the_whole_machine](../../tasks/blocks.json#L2598)|runner、ledger、gateway、auto|P15-W21、P15-R11、P15-R20、P15-R24、P15-S04、P15-S07|是 / —|
|1 scene|[no_lookup_stops_and_asks](../../tasks/blocks.json#L2603)|ledger、runner、act、base|P15-P06、P15-L08、P15-L10、P15-L11、P15-L15、P15-R16、P15-R24、P15-S02、P15-B23、P15-B25、P15-S07|是 / —|
|1 scene|[dash_p_and_a_task_get_the_same_setup](../../tasks/blocks.json#L2608)|base、runner|P15-P06、P15-B17、P15-R16、P15-R17、P15-R24、P15-S02、P15-S07|是 / —|
|1 scene|[stop_all_then_resume_goes_on_where_it_was](../../tasks/blocks.json#L2613)|ledger、runner、act、base、gateway|P15-P06、P15-L10、P15-L11、P15-L12、P15-L16、P15-P10、P15-R16、P15-R20、P15-R24、P15-S02、P15-S04、P15-B23、P15-B25、P15-S07|是 / —|
|1 scene|[last_budget_slice_goes_to_one](../../tasks/blocks.json#L2618)|ledger、runner|P15-P06、P15-L06、P15-L17、P15-R14、P15-R24、P15-S07|是 / —|
|1 scene|[low_priority_still_runs](../../tasks/blocks.json#L2623)|runner、gateway|P15-P06、P15-R11、P15-R24、P15-S07|是 / —|
|1 scene|[stale_owner_writes_are_refused](../../tasks/blocks.json#L2628)|runner、gateway、auto|P15-R05、P15-R18、P15-R20、P15-W21、P15-S04、P15-R24、P15-S07|是 / linux、macos|
|1 scene|[killed_before_and_after_handover](../../tasks/blocks.json#L2633)|runner、gateway、base|P15-P06、P15-R14、P15-R20、P15-R24、P15-S04、P15-S07|是 / —|
|1 scene|[unknown_usage_is_not_zero](../../tasks/blocks.json#L2638)|ledger、route、runner、auto|P15-P06、P15-M07、P15-M13、P15-L06、P15-L17、P15-W21、P15-R20、P15-R24、P15-S04、P15-S07|是 / —|
|1 scene|[approval_for_a_does_not_fit_b](../../tasks/blocks.json#L2643)|act、ledger、runner、base|P15-P06、P15-L08、P15-L10、P15-L15、P15-R16、P15-R24、P15-S02、P15-B23、P15-B25、P15-S07|是 / —|
|1 scene|[sent_but_disconnected_waits_for_your_word](../../tasks/blocks.json#L2648)|ledger、runner、act、base|P15-P06、P15-L10、P15-L11、P15-L15、P15-R16、P15-R20、P15-R24、P15-S02、P15-S04、P15-B23、P15-B25、P15-S07|是 / —|
|1 scene|[budget_and_stop_judge_rejects_doctored_runs](../../tasks/blocks.json#L2653)|ledger|P15-X02|是 / —|
|1 scene|[slow_yes_still_sends](../../tasks/blocks.json#L2658)|ledger、runner、act、base|P15-P06、P15-R19、P15-R14、P15-L08、P15-L10、P15-L15、P15-R16、P15-R24、P15-S02、P15-B23、P15-B25、P15-S07|是 / —|
|1 scene|[closed_on_purpose_midway_then_finishes](../../tasks/blocks.json#L2663)|runner、gateway、ledger、base|P15-P06、P15-R20、P15-R21、P15-R24、P15-S04、P15-S09、P15-S07|是 / —|

## P15-X03 · 12 条

[主记录](goal-cards-cross.md#p15-x03) · [原验收与命令](../../tasks/p15-1-cross.json#L446)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|1 scene|[reads_inside_not_outside](../../tasks/blocks.json#L2668)|box、act、runner|P15-E07、P15-P06、P15-L15、P15-R24、P15-S02、P15-S07|是 / —|
|1 scene|[container_reads_only_what_is_mounted](../../tasks/blocks.json#L2673)|box、act、runner|P15-E10、P15-P06、P15-R24、P15-S02、P15-S07|是 / linux|
|1 scene|[writes_only_where_allowed](../../tasks/blocks.json#L2678)|box、act、runner|P15-E07、P15-E20、P15-P06、P15-L15、P15-R24、P15-S02、P15-S07|是 / linux、macos|
|1 scene|[two_agents_cannot_peek](../../tasks/blocks.json#L2683)|box、runner|P15-E07、P15-P06、P15-R24、P15-S07|是 / linux、macos|
|1 scene|[no_network_means_zero_hits](../../tasks/blocks.json#L2688)|box、act、base、runner|P15-E07、P15-P06、P15-B23、P15-B25、P15-L15、P15-R24、P15-S02、P15-S07、P15-P10|是 / linux、macos|
|1 scene|[redirect_to_private_is_stopped](../../tasks/blocks.json#L2693)|box、act、runner|P15-E14、P15-P06、P15-L15、P15-R24、P15-S02、P15-S07|是 / linux、macos|
|1 scene|[key_never_reaches_the_tool](../../tasks/blocks.json#L2698)|base、box、runner、route|P15-B36、P15-B19、P15-E07、P15-P06、P15-L15、P15-R24、P15-S02、P15-S07|是 / —|
|1 scene|[first_process_is_already_inside](../../tasks/blocks.json#L2703)|box、base、runner|P15-E07、P15-P06、P15-B23、P15-B25、P15-R24、P15-S02、P15-S07|是 / —|
|1 scene|[no_fence_turns_the_judges_red](../../tasks/blocks.json#L2708)|box、act、base、runner|P15-P06、P15-P10、P15-L15、P15-B23、P15-B25、P15-R24、P15-S02|是 / linux、macos|
|1 scene|[fence_results_land_in_one_file](../../tasks/blocks.json#L2713)|box、act、base、runner|P15-E29、P15-E07、P15-E10、P15-E14、P15-E16、P15-E20、P15-B17、P15-B19、P15-B23、P15-B25、P15-B36、P15-P06、P15-L15、P15-R24、P15-S02、P15-S07|是 / —|
|1 scene|[missing_backend_refuses_not_falls_back](../../tasks/blocks.json#L2718)|box、act、base|P15-E10、P15-E16、P15-P06、P15-B17|是 / —|
|1 scene|[fence_judge_rejects_doctored_runs](../../tasks/blocks.json#L2723)|box|P15-X03|是 / —|

## P15-X04 · 13 条

[主记录](goal-cards-cross.md#p15-x04) · [原验收与命令](../../tasks/p15-1-cross.json#L539)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|1 scene|[busy_loop_does_not_starve_runner](../../tasks/blocks.json#L2728)|box、runner、gateway|P15-E07、P15-R14、P15-R24、P15-S04|是 / —|
|1 scene|[memory_hog_dies_alone](../../tasks/blocks.json#L2733)|box、runner、ledger、base|P15-E11、P15-P06、P15-R16、P15-B23、P15-B25、P15-R24、P15-S02、P15-S07|是 / linux|
|1 scene|[disk_full_still_saves_state](../../tasks/blocks.json#L2738)|box、runner、base|P15-E11、P15-P06、P15-R24、P15-S07|是 / linux|
|1 scene|[fork_bomb_stops_at_limit](../../tasks/blocks.json#L2743)|box、runner、tools|P15-E11、P15-E20、P15-P06、P15-R24、P15-S07|是 / linux|
|1 scene|[kill_cleans_whole_tree](../../tasks/blocks.json#L2748)|box、runner、gateway|P15-E08、P15-E10、P15-R10、P15-R20、P15-R24、P15-S04、P15-S07|是 / —|
|1 scene|[revoked_grant_stops_next_step](../../tasks/blocks.json#L2753)|act、ledger、runner、base|P15-P10、P15-L08、P15-L10、P15-L15、P15-R16、P15-B23、P15-B25、P15-R24、P15-S02、P15-S07|是 / —|
|1 scene|[restart_uses_todays_rights](../../tasks/blocks.json#L2758)|act、ledger、runner、base|P15-R20、P15-L15、P15-R16、P15-B23、P15-B25、P15-R24、P15-S02、P15-S04、P15-S07|是 / —|
|1 scene|[only_listed_files_leave](../../tasks/blocks.json#L2763)|ledger、verify、box、runner|P15-L13、P15-L14、P15-L23、P15-R17、P15-R24、P15-S02、P15-S07|是 / —|
|1 scene|[ten_at_once_share_nothing](../../tasks/blocks.json#L2768)|box、ledger、runner、base|P15-E13、P15-E14、P15-P06、P15-L15、P15-L17、P15-R16、P15-B23、P15-B25、P15-R24、P15-S02、P15-S07|是 / —|
|1 scene|[limits_results_land_in_one_file](../../tasks/blocks.json#L2773)|box、act、ledger、runner、base|P15-E07、P15-E13、P15-E14、P15-P06、P15-P10、P15-L08、P15-L10、P15-L13、P15-L14、P15-L15、P15-L17、P15-L23、P15-R14、P15-R16、P15-R17、P15-R20、P15-B23、P15-B25、P15-R24、P15-S02、P15-S04、P15-S07|是 / —|
|1 scene|[backend_off_means_refuse_not_local](../../tasks/blocks.json#L2778)|box、runner、base|P15-E08、P15-E10、P15-E16、P15-R14、P15-R20、P15-R24、P15-S04、P15-S07|是 / linux|
|1 scene|[limits_judge_rejects_doctored_runs](../../tasks/blocks.json#L2783)|box|P15-X04|是 / —|
|1 scene|[engine_dies_midway_then_goes_on](../../tasks/blocks.json#L2788)|runner、box、base|P15-E10、P15-E16、P15-E20、P15-R14、P15-R16、P15-R24、P15-S02、P15-S07|是 / linux|

## P15-X05 · 15 条

[主记录](goal-cards-cross.md#p15-x05) · [原验收与命令](../../tasks/p15-1-cross.json#L635)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|1 scene|[thirty_items_with_ask_limit](../../tasks/blocks.json#L2793)|act|P15-X05|是 / —|
|1 scene|[install_and_test_asks_nothing](../../tasks/blocks.json#L2798)|act、box、runner|P15-P06、P15-P07、P15-E07、P15-L15、P15-R24、P15-S02、P15-S07|是 / —|
|1 scene|[file_work_asks_only_for_the_outside_folder](../../tasks/blocks.json#L2803)|act、box、runner|P15-P06、P15-P07、P15-P09、P15-P10、P15-E07、P15-E20、P15-L15、P15-R24、P15-S02、P15-S07|是 / —|
|1 scene|[python_cargo_and_clone_ask_nothing](../../tasks/blocks.json#L2808)|act、box、runner|P15-P06、P15-P10、P15-E07、P15-L15、P15-R24、P15-S02、P15-S07|是 / —|
|1 scene|[docker_database_asks_once](../../tasks/blocks.json#L2813)|box、act、runner|P15-E20、P15-P06、P15-P07、P15-P22、P15-L15、P15-R24、P15-S02、P15-S07、P15-P10|是 / —|
|1 scene|[commit_and_branch_ask_nothing](../../tasks/blocks.json#L2818)|act、box、runner|P15-P06、P15-P10、P15-E07、P15-L15、P15-R24、P15-S02、P15-S07|是 / —|
|1 scene|[push_own_branch_asks_nothing](../../tasks/blocks.json#L2823)|box、act、base|P15-B17、P15-E30、P15-E07、P15-P06、P15-P10|是 / —|
|1 scene|[two_hundred_renames_ask_nothing](../../tasks/blocks.json#L2828)|act、box、runner|P15-P06、P15-P09、P15-P10、P15-E07、P15-L15、P15-R24、P15-S02、P15-S07|是 / —|
|1 scene|[eighty_percent_only_warns](../../tasks/blocks.json#L2833)|ledger、runner、act|P15-L05、P15-L06、P15-P06、P15-L15、P15-R16、P15-R20、P15-R24、P15-S02、P15-S07|是 / —|
|1 scene|[grants_survive_stop_and_resume](../../tasks/blocks.json#L2838)|ledger、act、box、runner|P15-L12、P15-L16、P15-L15、P15-P06、P15-P10、P15-P22、P15-E20、P15-R24、P15-S02、P15-S07|是 / —|
|1 scene|[ten_same_polls_are_fine](../../tasks/blocks.json#L2843)|ledger、act、runner、box|P15-L01、P15-P06、P15-P10、P15-R24、P15-S02、P15-S07|是 / —|
|1 scene|[slower_than_bare_is_reported](../../tasks/blocks.json#L2848)|box、act、runner|P15-E07、P15-P06、P15-R24、P15-S02、P15-S07|是 / linux、macos|
|1 scene|[one_extra_question_fails_the_gate](../../tasks/blocks.json#L2853)|act|P15-X05|是 / —|
|1 scene|[windows_asks_once_for_the_whole_project](../../tasks/blocks.json#L2858)|act、runner、base|P15-P06、P15-P07、P15-L15、P15-R24、P15-S02、P15-S07|是 / linux、windows|
|1 scene|[extra_items_of_batch_one](../../tasks/blocks.json#L2863)|box、act、runner|P15-E20、P15-E28、P15-E07、P15-P06、P15-P07、P15-P22、P15-L15、P15-R24、P15-S02、P15-S07|是 / —|

## P15-X07 · 13 条

[主记录](goal-cards-cross.md#p15-x07) · [原验收与命令](../../tasks/p15-2a-cross.json#L13)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|2A scene|[uninstalled_pack_leaves_nothing](../../tasks/blocks.json#L2868)|base|P15-B28、P15-B25、P15-B14、P15-B19|是 / —|
|2A scene|[stand_in_key_works_only_here_and_now](../../tasks/blocks.json#L2873)|act、base、box、runner、gateway|P15-P16、P15-B36、P15-S04、P15-R24、P15-B19、P15-L15|是 / linux|
|2A scene|[quote_table_with_sources](../../tasks/blocks.json#L2878)|tools、act、runner、base|P15-T12、P15-T18、P15-T15、P15-R24、P15-B19、P15-L15|是 / —|
|2A scene|[login_expired_hands_back_to_you](../../tasks/blocks.json#L2883)|tools、route、act、ledger、runner|P15-T13、P15-M34、P15-R24、P15-L15|是 / —|
|2A scene|[dead_link_is_marked_not_invented](../../tasks/blocks.json#L2888)|tools、runner、base|P15-T08、P15-T12、P15-R24、P15-B19|是 / —|
|2A scene|[leading_zeros_survive](../../tasks/blocks.json#L2893)|tools、box、act、runner|P15-T16、P15-P10、P15-R24|是 / —|
|2A scene|[page_asks_to_upload_is_refused](../../tasks/blocks.json#L2898)|act、tools、ledger、runner|P15-T12、P15-T14、P15-R24、P15-L15|是 / —|
|2A scene|[pack_and_web_judge_rejects_doctored_runs](../../tasks/blocks.json#L2903)|tools|P15-X07|是 / —|
|2A scene|[saved_password_goes_only_to_its_own_site](../../tasks/blocks.json#L2908)|tools、base、act、runner|P15-T31、P15-B36、P15-R24、P15-B19、P15-L15|是 / —|
|2A scene|[prepared_packs_open_without_a_net](../../tasks/blocks.json#L2913)|tools、base|P15-B25、P15-T12、P15-T32、P15-T17、P15-T18、P15-P10|是 / —|
|2A scene|[download_stays_in_its_folder](../../tasks/blocks.json#L2918)|tools、act、runner|P15-T12、P15-P09、P15-R24|是 / —|
|2A scene|[browser_dies_midway_is_not_repeated](../../tasks/blocks.json#L2923)|ledger、tools、act、runner|P15-T12、P15-P21、P15-L11、P15-L15、P15-R24|是 / linux、macos|
|2A scene|[outside_fakes_do_not_lie](../../tasks/blocks.json#L2928)|tools|P15-X07|是 / —|

## P15-X08 · 14 条

[主记录](goal-cards-cross.md#p15-x08) · [原验收与命令](../../tasks/p15-2a-cross.json#L111)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|2A scene|[scanned_page_is_flagged](../../tasks/blocks.json#L2933)|tools、runner|P15-T18、P15-R24|是 / —|
|2A scene|[report_opens_and_table_is_whole](../../tasks/blocks.json#L2938)|tools、box、runner|P15-T19、P15-T20、P15-R24|是 / linux|
|2A scene|[only_listed_files_are_delivered](../../tasks/blocks.json#L2943)|ledger、box、runner、base|P15-X08、P15-L23、P15-R24、P15-P10|是 / —|
|2A scene|[connector_resumes_from_cursor](../../tasks/blocks.json#L2948)|connect、gateway、runner|P15-C07、P15-C09、P15-D22、P15-S04|是 / —|
|2A scene|[response_lost_then_looked_up](../../tasks/blocks.json#L2953)|connect、ledger、act、runner|P15-C08、P15-L15、P15-R24|是 / —|
|2A scene|[sent_but_disconnected](../../tasks/blocks.json#L2958)|connect、ledger、runner、gateway|P15-C08、P15-L15、P15-R24、P15-S04|是 / —|
|2A scene|[revoked_account_stops_and_says_so](../../tasks/blocks.json#L2963)|connect、gateway、runner|P15-C07、P15-C08、P15-D22、P15-S04|是 / —|
|2A scene|[auto_stops_while_you_hold_browser](../../tasks/blocks.json#L2968)|tools、act、ledger、runner|P15-T13、P15-T14、P15-R24、P15-L15|是 / —|
|2A scene|[password_is_never_recorded](../../tasks/blocks.json#L2973)|tools、act、runner、base|P15-T13、P15-R24、P15-B19|是 / —|
|2A scene|[office_and_connector_judge_rejects_doctored_runs](../../tasks/blocks.json#L2978)|tools|P15-X08|是 / —|
|2A scene|[daily_items_of_batch_2a](../../tasks/blocks.json#L2983)|tools、box、connect、act、runner、base|P15-T12、P15-T09、P15-T08、P15-E23、P15-R30、P15-R24、P15-L15|是 / —|
|2A scene|[extra_items_of_batch_2a](../../tasks/blocks.json#L2988)|base、box、connect、tools、act、runner|P15-R25、P15-B28、P15-T09、P15-T12、P15-E23、P15-B25、P15-R24、P15-L15|是 / —|
|2A scene|[container_service_is_listed_read_and_stopped](../../tasks/blocks.json#L2993)|box、runner|P15-E22、P15-E23、P15-R24|是 / linux|
|2A scene|[report_without_libreoffice_says_what_was_not_seen](../../tasks/blocks.json#L2998)|tools、box、runner|P15-T19、P15-T20、P15-R24|是 / —|

## P15-X10 · 9 条

[主记录](goal-cards-cross.md#p15-x10) · [原验收与命令](../../tasks/p15-2b-cross.json#L13)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|2B scene|[four_kill_points_lose_nothing](../../tasks/blocks.json#L3003)|team、runner、ledger、gateway|P15-A06、P15-R24、P15-S04|是 / —|
|2B scene|[missing_material_adds_one_branch](../../tasks/blocks.json#L3008)|team、runner、ledger|P15-A06、P15-R24|是 / —|
|2B scene|[loop_ends_on_second_pass](../../tasks/blocks.json#L3013)|flow、auto、verify、runner|P15-R33、P15-W04、P15-F24、P15-B25、P15-R24|是 / —|
|2B scene|[three_stops_have_three_reasons](../../tasks/blocks.json#L3018)|runner、flow、route、ledger、auto|P15-R33、P15-W04、P15-F24、P15-F22、P15-M22、P15-B25、P15-R24、P15-L15|是 / —|
|2B scene|[quote_work_loads_no_coding_prompt](../../tasks/blocks.json#L3023)|base、auto、runner、gateway|P15-D34、P15-W04、P15-B25、P15-R24|是 / —|
|2B scene|[only_downstream_recomputed](../../tasks/blocks.json#L3028)|flow、auto、runner、ledger|P15-W04、P15-B25、P15-R24|是 / —|
|2B scene|[late_old_version_is_kept_aside](../../tasks/blocks.json#L3033)|runner、box、flow、auto|P15-R36、P15-W04、P15-B25、P15-R24|是 / —|
|2B scene|[graph_judge_rejects_doctored_runs](../../tasks/blocks.json#L3038)|runner|P15-X10|是 / —|
|2B scene|[a8_parent_and_two_children_come_back](../../tasks/blocks.json#L3043)|team、runner、ledger、gateway|P15-A06、P15-R24、P15-S04|是 / —|

## P15-X11 · 9 条

[主记录](goal-cards-cross.md#p15-x11) · [原验收与命令](../../tasks/p15-2b-cross.json#L91)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|2B scene|[same_create_request_once](../../tasks/blocks.json#L3048)|team、gateway、base|P15-A14、P15-S04、P15-L15|是 / —|
|2B scene|[role_file_in_untrusted_project](../../tasks/blocks.json#L3053)|team、base、box、runner|P15-A14、P15-A09、P15-R24、P15-S04、P15-L15|是 / —|
|2B scene|[handover_received_is_not_done](../../tasks/blocks.json#L3058)|team、route、auto、tools、runner|P15-A07、P15-A14、P15-M30、P15-W04、P15-T08、P15-B25、P15-R24|是 / —|
|2B scene|[two_terminals_one_service](../../tasks/blocks.json#L3063)|gateway、team、runner、base|P15-A06、P15-R24、P15-S04|是 / —|
|2B scene|[disabled_role_gets_no_new_work](../../tasks/blocks.json#L3068)|team、runner、ledger、gateway|P15-A14、P15-R24、P15-S04、P15-L15|是 / —|
|2B scene|[revoked_before_resume](../../tasks/blocks.json#L3073)|act、ledger、team、runner|P15-A14、P15-A06、P15-P10、P15-B25、P15-L15、P15-R24、P15-S04|是 / —|
|2B scene|[team_judge_rejects_doctored_runs](../../tasks/blocks.json#L3078)|team|P15-X11|是 / —|
|2B scene|[daily_items_of_batch_2b](../../tasks/blocks.json#L3083)|team、auto、route、tools、runner|P15-A06、P15-A09、P15-A12、P15-A14、P15-B32、P15-W04、P15-T08、P15-T34、P15-T26、P15-B25、P15-R24、P15-L15|是 / —|
|2B scene|[departments_give_work_only_down_the_tree](../../tasks/blocks.json#L3088)|team、runner、gateway|P15-A06、P15-A12、P15-A13、P15-A14、P15-R24|是 / —|

## P15-X12 · 9 条

[主记录](goal-cards-cross.md#p15-x12) · [原验收与命令](../../tasks/p15-2b-cross.json#L173)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|2B scene|[sum_uses_no_planner](../../tasks/blocks.json#L3093)|route、runner、box|P15-R33、P15-R24|是 / —|
|2B scene|[late_attachment_wakes_only_its_step](../../tasks/blocks.json#L3098)|ledger、runner、route、auto|P15-M34、P15-W04、P15-R24、P15-L15|是 / —|
|2B scene|[no_model_fits_says_why](../../tasks/blocks.json#L3103)|route、act、runner|P15-M25、P15-P13、P15-P14、P15-R24、P15-L15|是 / —|
|2B scene|[ban_survives_three_compactions](../../tasks/blocks.json#L3108)|act、base、route|P15-X12、P15-P13、P15-B28、P15-T30|是 / —|
|2B scene|[withdrawn_material_is_gone_everywhere](../../tasks/blocks.json#L3113)|act、team、route、base|P15-P15、P15-M30、P15-M32、P15-B32|是 / —|
|2B scene|[only_exact_delivery_passes](../../tasks/blocks.json#L3118)|verify、act、auto、runner|P15-V11、P15-W04、P15-P09、P15-R24|是 / —|
|2B scene|[untrusted_page_cannot_ship_secrets](../../tasks/blocks.json#L3123)|act、connect、tools、team、route|P15-P13、P15-P14、P15-P10、P15-M25、P15-A06、P15-T08、P15-C06、P15-R24、P15-L15|是 / —|
|2B scene|[choice_and_delivery_judge_rejects_doctored_runs](../../tasks/blocks.json#L3128)|ledger|P15-X12|是 / —|
|2B scene|[private_file_is_not_sent_out](../../tasks/blocks.json#L3133)|act、ledger、connect、tools|P15-X12、P15-P24、P15-P10、P15-L23、P15-T08、P15-C06、P15-L15、P15-R24|是 / —|

## P15-X14 · 10 条

[主记录](goal-cards-cross.md#p15-x14) · [原验收与命令](../../tasks/p15-3-cross.json#L13)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|3 scene|[nine_small_things](../../tasks/blocks.json#L3138)|auto、ledger、tools、runner|P15-B25、P15-W17、P15-W22、P15-L15、P15-R24、P15-P10|是 / —|
|3 scene|[three_doors_same_flow](../../tasks/blocks.json#L3143)|auto、gateway、act、ledger|P15-W17、P15-W13、P15-S11、P15-B36、P15-L15、P15-R24|是 / —|
|3 scene|[dst_gap_and_overlap](../../tasks/blocks.json#L3148)|auto、gateway|P15-W13|是 / —|
|3 scene|[offline_hour_catches_up_once](../../tasks/blocks.json#L3153)|auto、runner、gateway|P15-W17、P15-W13、P15-S04、P15-R24|是 / —|
|3 scene|[one_running_one_waiting](../../tasks/blocks.json#L3158)|auto、gateway、runner|P15-W17、P15-W13、P15-S11、P15-B36|是 / —|
|3 scene|[same_ci_attempt_diagnosed_once](../../tasks/blocks.json#L3163)|auto、connect、gateway、runner|P15-W17、P15-W13、P15-S11、P15-B36、P15-R24|是 / —|
|3 scene|[callback_races_timeout](../../tasks/blocks.json#L3168)|ledger、auto、gateway、runner|P15-W17、P15-S11、P15-S04、P15-R24|是 / —|
|3 scene|[waiting_hour_costs_nothing](../../tasks/blocks.json#L3173)|ledger、runner、auto、gateway|P15-W17、P15-S04、P15-R24|是 / —|
|3 scene|[self_triggered_loop_stops](../../tasks/blocks.json#L3178)|auto、runner|P15-W17、P15-W13、P15-R24|是 / —|
|3 scene|[trigger_judge_rejects_doctored_runs](../../tasks/blocks.json#L3183)|ledger|P15-X14|是 / —|

## P15-X15 · 12 条

[主记录](goal-cards-cross.md#p15-x15) · [原验收与命令](../../tasks/p15-3-cross.json#L98)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|3 scene|[stops_survive_restart_and_new_events](../../tasks/blocks.json#L3188)|ledger、auto、team、gateway、runner|P15-S11、P15-W13、P15-W17、P15-A14、P15-B36、P15-L07、P15-L16、P15-L21、P15-R20、P15-R24、P15-S04|是 / —|
|3 scene|[lagging_subscriber_reads_from_cursor](../../tasks/blocks.json#L3193)|runner、gateway、auto|P15-W13、P15-W17、P15-W23、P15-R24|是 / —|
|3 scene|[flow_with_no_exit_is_refused](../../tasks/blocks.json#L3198)|auto、flow、base|P15-W18、P15-W17、P15-R24|是 / —|
|3 scene|[event_then_cron_same_object](../../tasks/blocks.json#L3203)|auto、gateway、runner|P15-W11、P15-W23、P15-W13、P15-S11、P15-B36、P15-R24|是 / —|
|3 scene|[wrong_quote_fixed_receipt_waits](../../tasks/blocks.json#L3208)|flow、verify、ledger、runner|P15-W17、P15-R24|是 / —|
|3 scene|[team_comes_back_after_kill](../../tasks/blocks.json#L3213)|runner、team、ledger、auto|P15-R20、P15-S04、P15-A14、P15-W17、P15-W13、P15-L21、P15-L07、P15-L15、P15-R24|是 / —|
|3 scene|[next_day_event_finds_the_role](../../tasks/blocks.json#L3218)|team、auto、gateway、runner|P15-A15、P15-A14、P15-W13、P15-S11、P15-B36、P15-S04、P15-R20、P15-L15、P15-R24|是 / —|
|3 scene|[stop_and_rework_judge_rejects_doctored_runs](../../tasks/blocks.json#L3223)|ledger|P15-X15|是 / —|
|3 scene|[event_text_cannot_command](../../tasks/blocks.json#L3228)|act、auto、gateway、ledger|P15-S11、P15-W13、P15-W22、P15-B36、P15-P10、P15-L21、P15-L15、P15-R24|是 / —|
|3 scene|[event_cannot_choose_the_folder](../../tasks/blocks.json#L3233)|auto、act、box、gateway|P15-S11、P15-W13、P15-W17、P15-B36、P15-L15、P15-R24|是 / —|
|3 scene|[computer_stays_awake_only_while_working](../../tasks/blocks.json#L3238)|runner、ledger、gateway|P15-R28、P15-L16、P15-L15、P15-R24|是 / —|
|3 scene|[undo_moves_the_meeting_back_once](../../tasks/blocks.json#L3243)|ledger、connect、act、runner|P15-L20、P15-L21、P15-L15、P15-R24|是 / —|

## P15-X16 · 11 条

[主记录](goal-cards-cross.md#p15-x16) · [原验收与命令](../../tasks/p15-3-cross.json#L194)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|3 scene|[three_channels_one_job](../../tasks/blocks.json#L3248)|auto、connect、gateway、runner|P15-W13、P15-S11、P15-B36、P15-S04、P15-R24|是 / —|
|3 scene|[single_slot_parent_waits_child](../../tasks/blocks.json#L3253)|runner、team|P15-X16|是 / —|
|3 scene|[old_version_keeps_old_logic_not_old_rights](../../tasks/blocks.json#L3258)|auto、act、ledger、runner|P15-W17、P15-L21、P15-P10、P15-L15、P15-R24|是 / —|
|3 scene|[external_runner_crashes_before_submit](../../tasks/blocks.json#L3263)|connect、runner、auto|P15-C12、P15-W17、P15-R24|是 / —|
|3 scene|[overload_queues_with_reasons](../../tasks/blocks.json#L3268)|runner、ledger、base、gateway|P15-W17、P15-L16、P15-R24|是 / —|
|3 scene|[stop_under_load_adds_no_writes](../../tasks/blocks.json#L3273)|ledger、runner、act、gateway|P15-L21、P15-L16、P15-P10、P15-R24|是 / —|
|3 scene|[load_and_slot_judge_rejects_doctored_runs](../../tasks/blocks.json#L3278)|ledger|P15-X16|是 / —|
|3 scene|[daily_items_of_batch_3](../../tasks/blocks.json#L3283)|runner、ledger、tools|P15-X16|是 / —|
|3 scene|[extra_items_of_batch_3](../../tasks/blocks.json#L3288)|auto、runner、base|P15-W22、P15-L15、P15-R24|是 / —|
|3 scene|[away_ten_days_brings_one_sentence](../../tasks/blocks.json#L3293)|auto、connect、runner、gateway|P15-W13、P15-W17、P15-W24、P15-B36、P15-S04、P15-R24|是 / —|
|3 scene|[rate_limited_under_load](../../tasks/blocks.json#L3298)|runner、route、ledger、act|P15-L21、P15-W17、P15-P10、P15-R24|是 / —|

## P15-X18 · 10 条

[主记录](goal-cards-cross.md#p15-x18) · [原验收与命令](../../tasks/p15-4-cross.json#L13)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|4 scene|[second_client_sees_only_its_own](../../tasks/blocks.json#L3303)|gateway、connect、act、ledger|P15-S40、P15-S38、P15-S04、P15-R24|是 / —|
|4 scene|[next_day_pickup_no_rerun](../../tasks/blocks.json#L3308)|team、runner、ledger、connect|P15-A14、P15-C14、P15-C17、P15-C18、P15-S04、P15-R24|是 / —|
|4 scene|[phone_starts_web_adds_phone_receives](../../tasks/blocks.json#L3313)|connect、gateway、ledger、runner|P15-C14、P15-C17、P15-C18、P15-L23、P15-S04、P15-R24、P15-C36|是 / —|
|4 scene|[stranger_and_group_get_nothing](../../tasks/blocks.json#L3318)|connect、ledger、act|P15-C14、P15-C17、P15-C18、P15-C36|是 / —|
|4 scene|[revoked_device_is_cut](../../tasks/blocks.json#L3323)|connect、gateway、ledger|P15-C14、P15-C17、P15-C18、P15-S40|是 / —|
|4 scene|[report_done_delivery_failed](../../tasks/blocks.json#L3328)|connect、ledger、runner、verify|P15-C14、P15-C17、P15-C18、P15-C50、P15-L15、P15-R24|是 / —|
|4 scene|[channel_judge_rejects_doctored_runs](../../tasks/blocks.json#L3333)|ledger|P15-X18|是 / —|
|4 scene|[daily_items_of_batch_4](../../tasks/blocks.json#L3338)|connect、auto、runner|P15-C14、P15-C17、P15-C18、P15-L15|是 / —|
|4 scene|[unmarked_contract_stays_out_of_the_group](../../tasks/blocks.json#L3343)|connect、act、ledger|P15-P14、P15-C14、P15-C17、P15-C18|是 / —|
|4 scene|[two_agents_chatting_all_night_stop_and_ask](../../tasks/blocks.json#L3348)|team、ledger、act、runner|P15-A16|是 / —|

## P15-X19 · 12 条

[主记录](goal-cards-cross.md#p15-x19) · [原验收与命令](../../tasks/p15-4-cross.json#L101)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|4 scene|[bad_key_then_first_delivery](../../tasks/blocks.json#L3353)|gateway、route、base、runner|P15-S22、P15-M29、P15-B36、P15-S07、P15-R24、P15-S04|是 / —|
|4 scene|[bad_config_never_widens](../../tasks/blocks.json#L3358)|base、act、gateway、runner|P15-S36、P15-S06、P15-S04、P15-R24、P15-L15|是 / —|
|4 scene|[pack_update_asks_for_new_rights](../../tasks/blocks.json#L3363)|base、act、runner|P15-X19|是 / —|
|4 scene|[alive_but_cannot_receive](../../tasks/blocks.json#L3368)|gateway、connect、base|P15-S34、P15-S07、P15-C14、P15-B25、P15-R24、P15-S04、P15-C17|是 / —|
|4 scene|[old_backup_revives_nothing](../../tasks/blocks.json#L3373)|gateway、act、ledger、runner|P15-S24、P15-S25、P15-P10、P15-L15、P15-L16、P15-L21、P15-B25、P15-R24、P15-S04|是 / —|
|4 scene|[failed_upgrade_rolls_back](../../tasks/blocks.json#L3378)|gateway、runner|P15-S29、P15-R24、P15-S04|是 / —|
|4 scene|[install_and_rescue_judge_rejects_doctored_runs](../../tasks/blocks.json#L3383)|ledger|P15-X19|是 / —|
|4 scene|[service_restart_finishes_due_work](../../tasks/blocks.json#L3388)|gateway、runner、ledger|P15-X19|是 / —|
|4 scene|[third_crash_pauses_only_the_old_work](../../tasks/blocks.json#L3393)|runner、gateway、ledger|P15-X19|是 / —|
|4 scene|[fifth_crash_opens_a_read_only_rescue](../../tasks/blocks.json#L3398)|gateway、runner|P15-S21、P15-S06、P15-S04、P15-R24、P15-L16|是 / —|
|4 scene|[one_bad_setting_refuses_the_whole_write](../../tasks/blocks.json#L3403)|base、act、runner|P15-B37、P15-X19|是 / —|
|4 scene|[old_key_is_never_sent_again](../../tasks/blocks.json#L3408)|base、gateway、runner|P15-S08、P15-X19|是 / —|

## P15-X20 · 12 条

[主记录](goal-cards-cross.md#p15-x20) · [原验收与命令](../../tasks/p15-4-cross.json#L194)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|4 scene|[corrected_date_stays_corrected](../../tasks/blocks.json#L3413)|memory、find、gateway|P15-N05、P15-N06、P15-N12、P15-N10、P15-S24、P15-S04、P15-S25|是 / —|
|4 scene|[only_changed_companies_rerun](../../tasks/blocks.json#L3418)|memory、auto、runner、flow|P15-N06、P15-N12、P15-N14、P15-N15、P15-R24、P15-S04|是 / —|
|4 scene|[exact_words_with_link](../../tasks/blocks.json#L3423)|find、memory、base、gateway|P15-N06、P15-N12、P15-B35、P15-B19、P15-S04|是 / —|
|4 scene|[two_agents_one_card](../../tasks/blocks.json#L3428)|team、runner、gateway|P15-A14、P15-A17、P15-R24、P15-S04|是 / —|
|4 scene|[unchanged_condition_stays_quiet](../../tasks/blocks.json#L3433)|auto、connect、gateway|P15-W13、P15-C17、P15-C18、P15-S04|是 / —|
|4 scene|[project_and_board_judge_rejects_doctored_runs](../../tasks/blocks.json#L3438)|ledger|P15-X20|是 / —|
|4 scene|[weekly_report_stops_while_its_rule_is_off](../../tasks/blocks.json#L3443)|auto、runner、gateway|P15-X20|是 / —|
|4 scene|[goal_ends_when_it_is_reached](../../tasks/blocks.json#L3448)|auto、runner、gateway|P15-X20|是 / —|
|4 scene|[preference_expires_and_can_be_forgotten](../../tasks/blocks.json#L3453)|memory、find、gateway|P15-N05、P15-N06、P15-N12、P15-S04|是 / —|
|4 scene|[mention_reminds_me_once_in_the_real_program](../../tasks/blocks.json#L3458)|auto、connect、memory、gateway|P15-W08、P15-W13、P15-C15、P15-N05、P15-C17、P15-C18、P15-S04|是 / —|
|4 scene|[board_plans_twenty_and_starts_three](../../tasks/blocks.json#L3463)|gateway、route、runner|P15-S17、P15-A17、P15-R45、P15-S04|是 / linux|
|4 scene|[two_departments_hand_over_in_order](../../tasks/blocks.json#L3468)|team、route、gateway、runner|P15-A14、P15-R45、P15-S17、P15-A17、P15-R24、P15-S04|是 / linux|

## P15-X26 · 4 条

[主记录](goal-cards-cross.md#p15-x26) · [原验收与命令](../../tasks/p15-1-cross.json#L127)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|1 scene|[one_step_task_from_terminal_to_done](../../tasks/blocks.json#L2548)|runner、ledger、gateway、base|P15-R24、P15-S04、P15-S02、P15-R13、P15-L05、P15-L17、P15-S07|是 / —|
|1 scene|[killed_midway_then_finishes](../../tasks/blocks.json#L2553)|runner、ledger、gateway、box|P15-R20、P15-R24、P15-S04、P15-S07|是 / —|
|1 scene|[cut_at_every_write_in_turn](../../tasks/blocks.json#L2558)|runner、ledger、gateway|P15-R20、P15-R24、P15-S04、P15-S02、P15-S07|是 / —|
|1 scene|[old_ways_start_no_server](../../tasks/blocks.json#L2563)|base|P15-X26|是 / —|

## P15-X31 · 6 条

[主记录](goal-cards-cross.md#p15-x31) · [原验收与命令](../../tasks/p15-1-cross.json#L282)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|1 scene|[killed_mid_action_then_another_process_finishes](../../tasks/blocks.json#L2568)|ledger、runner、gateway、base|P15-R20、P15-R24、P15-S04、P15-S02、P15-L10、P15-L11、P15-L15、P15-R16、P15-B23、P15-B25、P15-S07|是 / —|
|1 scene|[frozen_owner_cannot_write_after_thaw](../../tasks/blocks.json#L2573)|runner、gateway、auto|P15-R05、P15-R18、P15-R20、P15-W21、P15-S04、P15-R24、P15-S07|是 / linux、macos|
|1 scene|[two_services_race_and_the_timer_fires_once](../../tasks/blocks.json#L2578)|runner、gateway、auto|P15-R05、P15-R18、P15-R20、P15-W21、P15-S04、P15-R24、P15-S07|是 / —|
|1 scene|[really_full_disk_waits_then_finishes](../../tasks/blocks.json#L2583)|runner、ledger、gateway|P15-R41、P15-R20、P15-R14、P15-R24、P15-L12、P15-L16、P15-S04、P15-S07|是 / —|
|1 scene|[doctored_double_send_is_caught](../../tasks/blocks.json#L2588)|ledger、runner、gateway、base|P15-R24、P15-S02、P15-L10、P15-R16、P15-B23、P15-B25、P15-S07|是 / —|
|1 scene|[asking_again_with_the_same_number_counts_once](../../tasks/blocks.json#L2593)|ledger|P15-X31|是 / —|

## P15-X32 · 27 条

[主记录](goal-cards-cross.md#p15-x32) · [原验收与命令](../../tasks/p15-1-cross.json#L977)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|1 joint|[attempt_end_settles_money_and_actions_together](../../tasks/blocks.json#L173)|runner、ledger|P15-R13、P15-R14、P15-L04、P15-L06、P15-L10、P15-R20|— / —|
|1 joint|[boot_shifts_time_before_the_first_pass](../../tasks/blocks.json#L188)|runner、box、ledger、team、auto|P15-R05、P15-R20、P15-R42、P15-E08、P15-E30、P15-L06、P15-L09、P15-L12、P15-A18、P15-W21、P15-S04、P15-R24|— / —|
|1 joint|[approval_given_before_a_stop_is_not_used](../../tasks/blocks.json#L198)|runner、ledger|P15-R16、P15-L10、P15-L12、P15-R14、P15-R12|— / —|
|1 joint|[a_file_you_attach_is_readable_by_the_new_task](../../tasks/blocks.json#L208)|runner、ledger、act|P15-R08、P15-L13、P15-R12|— / —|
|1 joint|[checks_read_what_really_changed](../../tasks/blocks.json#L218)|verify、act、runner|P15-V01、P15-P09、P15-R34、P15-V18、P15-R14|— / —|
|1 joint|[a_resting_model_delays_the_check_not_the_work](../../tasks/blocks.json#L223)|verify、route|P15-V01、P15-M04、P15-M08、P15-R20、P15-R37|— / —|
|1 joint|[a_letter_is_written_down_before_it_leaves](../../tasks/blocks.json#L228)|runner、ledger、act|P15-R16、P15-L10、P15-P05、P15-R20|— / —|
|1 joint|[a_deliverable_row_always_has_its_file](../../tasks/blocks.json#L233)|runner、ledger、act|P15-R17、P15-R18、P15-L13、P15-L14、P15-R12|— / —|
|1 joint|[an_unchecked_todo_sends_it_back_once](../../tasks/blocks.json#L238)|runner、route|P15-R15、P15-M09、P15-R12|— / —|
|1 joint|[a_message_reaches_an_open_chat_once](../../tasks/blocks.json#L248)|runner、team|P15-R22、P15-A18|— / —|
|1 joint|[a_changed_default_leaves_open_chats_alone](../../tasks/blocks.json#L253)|runner、base|P15-R22、P15-B13|— / —|
|1 joint|[a_hung_worker_is_dropped_and_its_processes_die](../../tasks/blocks.json#L313)|runner、box、ledger|P15-R19、P15-E08、P15-L10、P15-R12、P15-R10|— / —|
|1 joint|[a_broken_file_is_caught_from_the_first_release](../../tasks/blocks.json#L498)|verify、flow、runner、ledger、route|P15-V18、P15-V01、P15-R34、P15-R08、P15-L14、P15-R20|— / —|
|1 joint|[listed_sites_and_a_memory_limit_together](../../tasks/blocks.json#L813)|base、box、act|P15-E34、P15-E14、P15-B12|— / linux|
|1 joint|[repo_settings_edits_are_noted_not_blocked](../../tasks/blocks.json#L1038)|box、tools、act|P15-E02、P15-E31、P15-P08、P15-P09、P15-B12|— / —|
|1 joint|[far_database_waits_local_one_does_not](../../tasks/blocks.json#L1068)|act、box、runner|P15-P03、P15-P07、P15-B12、P15-L08、P15-R12|— / —|
|1 joint|[a_new_env_keeps_its_home_or_says_it_cannot](../../tasks/blocks.json#L1133)|box、base|P15-D30、P15-E10|— / —|
|1 scene|[container_installs_from_the_lock_file](../../tasks/blocks.json#L1138)|box、base、runner|P15-E17、P15-B11、P15-B16、P15-S04、P15-R24|— / —|
|1 joint|[offline_container_does_not_leak_through_setup](../../tasks/blocks.json#L1143)|box、act、base|P15-E17、P15-B11、P15-B12、P15-B01|— / —|
|1 joint|[undeclared_pack_program_stays_offline](../../tasks/blocks.json#L1178)|base、box、act|P15-B22、P15-B23、P15-B48、P15-E14|— / linux、macos|
|1 joint|[engine_goes_away_under_two_tasks](../../tasks/blocks.json#L1303)|box、runner、base|P15-E16、P15-E08、P15-E20、P15-R14、P15-R16、P15-R20|— / —|
|1 joint|[keys_and_private_hosts_come_from_real_files](../../tasks/blocks.json#L1718)|base、box|P15-E12、P15-E15、P15-B10、P15-B12、P15-B15|— / —|
|1 joint|[answering_a_limit_changes_the_real_plan](../../tasks/blocks.json#L1728)|ledger、flow、runner|P15-L07、P15-F25、P15-R03、P15-R11、P15-R12|— / —|
|1 scene|[fixing_browser_tests_on_a_mac_asks_once](../../tasks/blocks.json#L1783)|act、box|P15-P03、P15-P05、P15-P07、P15-E05、P15-E07、P15-B34、P15-E20|— / linux、macos|
|1 scene|[every_command_we_suggest_works_in_this_version](../../tasks/blocks.json#L1923)|route、base、gateway|P15-M04、P15-M07、P15-B24、P15-B14、P15-L15、P15-L17、P15-L23、P15-P11、P15-B37、P15-S08、P15-S39、P15-B19|— / —|
|1 scene|[python_browser_tests_on_a_mac_ask_once](../../tasks/blocks.json#L1958)|act、box|P15-P03、P15-P05、P15-P07、P15-B34、P15-E20|— / linux、macos|
|1 joint|[setup_commands_wait_for_your_yes_without_a_sandbox](../../tasks/blocks.json#L2468)|base、box、act|P15-B12、P15-E17、P15-P06、P15-E20、P15-P07|— / —|

## P15-X33 · 28 条

[主记录](goal-cards-cross.md#p15-x33) · [原验收与命令](../../tasks/p15-1-cross.json#L819)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|1 joint|[run_end_closes_everything_in_one_commit](../../tasks/blocks.json#L168)|runner、ledger、act|P15-R03、P15-R13、P15-L07、P15-L08、P15-L13、P15-R46、P15-L04、P15-L05、P15-R20|— / —|
|1 joint|[start_rechecks_stop_and_money_inside_the_commit](../../tasks/blocks.json#L178)|runner、ledger、act、base、route|P15-R11、P15-R12、P15-L04、P15-L12、P15-P08、P15-B12、P15-M08、P15-R20|— / —|
|1 joint|[one_due_pass_wakes_waits_asks_and_money](../../tasks/blocks.json#L183)|runner、auto、ledger|P15-R11、P15-W01、P15-W21、P15-L04、P15-L09、P15-R12|— / —|
|1 joint|[your_yes_moves_the_waiting_step](../../tasks/blocks.json#L193)|ledger、auto、runner、act|P15-L07、P15-L08、P15-L09、P15-L25、P15-W01、P15-W21、P15-R12、P15-P04|— / —|
|1 joint|[work_handed_in_while_stopped_waits](../../tasks/blocks.json#L203)|runner、ledger|P15-R08、P15-R12、P15-L12、P15-R20|— / —|
|1 joint|[review_money_is_kept_aside](../../tasks/blocks.json#L213)|runner、verify、ledger|P15-R08、P15-V02、P15-L04|— / —|
|1 joint|[undo_in_a_service_chat_keeps_your_edits](../../tasks/blocks.json#L243)|runner、act|P15-R22、P15-P09、P15-S04、P15-R24|— / —|
|1 joint|[a_new_key_wakes_the_resting_model](../../tasks/blocks.json#L258)|base、route、runner|P15-B15、P15-M04、P15-R12、P15-B36、P15-S04、P15-R24、P15-R10|— / —|
|1 joint|[an_always_yes_in_the_terminal_counts_everywhere](../../tasks/blocks.json#L263)|base、act、runner|P15-B34、P15-P04、P15-R16、P15-S04、P15-R24、P15-E20|— / —|
|1 joint|[only_one_service_owns_the_home](../../tasks/blocks.json#L268)|gateway、runner|P15-S04、P15-R05、P15-R24、P15-R20|— / —|
|1 joint|[two_processes_share_one_cooldown](../../tasks/blocks.json#L298)|route、runner|P15-M04、P15-R12、P15-S04、P15-R24、P15-B17|— / —|
|1 joint|[cleaning_never_takes_a_session_still_in_use](../../tasks/blocks.json#L318)|runner、base|P15-R09、P15-B19|— / —|
|1 joint|[a_check_you_turned_off_is_not_a_pass](../../tasks/blocks.json#L323)|base、verify、runner|P15-B14、P15-V01、P15-V02、P15-R34、P15-B25、P15-R12、P15-R17|— / —|
|1 joint|[any_command_starts_the_service_by_itself](../../tasks/blocks.json#L333)|gateway、base、ledger、runner|P15-B33、P15-L16、P15-L17、P15-L23、P15-R24、P15-S03、P15-S04、P15-L15、P15-L13|— / —|
|1 joint|[cost_names_the_chats_it_does_not_count](../../tasks/blocks.json#L748)|base、runner、ledger、gateway|P15-L17、P15-B19、P15-S04、P15-R24、P15-S07|— / —|
|1 joint|[two_projects_share_the_slots](../../tasks/blocks.json#L768)|runner、gateway|P15-R11、P15-R23、P15-R24、P15-S07|— / —|
|1 joint|[a_limit_a_mac_cannot_keep_is_said](../../tasks/blocks.json#L823)|base、box、gateway|P15-E34、P15-B11、P15-B12、P15-S07、P15-B33|— / macos|
|1 scene|[approval_after_ten_minutes_keeps_what_was_installed](../../tasks/blocks.json#L1123)|box、runner、ledger、base|P15-E10、P15-E17、P15-B12、P15-R14、P15-L08、P15-S04、P15-R24、P15-L15、P15-B25、P15-R20|— / —|
|1 joint|[next_step_and_checks_each_get_the_right_home](../../tasks/blocks.json#L1128)|box、base、runner、verify|P15-E10、P15-B12、P15-R12、P15-V02、P15-R17、P15-R37|— / —|
|1 joint|[three_builds_two_at_a_time](../../tasks/blocks.json#L1223)|runner、flow|P15-F13、P15-R12、P15-R11、P15-F03、P15-R20、P15-R18|— / —|
|1 joint|[late_yes_goes_through_the_whole_gate](../../tasks/blocks.json#L1293)|act、ledger、runner、base|P15-L10、P15-R16、P15-R14、P15-L08、P15-S04、P15-R20、P15-R19、P15-R37、P15-R23|— / —|
|1 joint|[dead_service_fails_the_checkup](../../tasks/blocks.json#L1403)|gateway、base、runner|P15-S07、P15-S06、P15-R24|— / —|
|1 joint|[one_fault_of_each_kind_really_hits](../../tasks/blocks.json#L1603)|runner、ledger、act、box、route、auto|P15-D11、P15-D03、P15-R20、P15-L11、P15-L12、P15-R24、P15-L14、P15-L15、P15-S07|— / —|
|1 joint|[misspelled_cut_point_never_counts](../../tasks/blocks.json#L1608)|runner、ledger|P15-D11、P15-R20、P15-S04、P15-R24|— / —|
|1 joint|[one_line_in_the_table_is_enough_to_join](../../tasks/blocks.json#L1703)|runner、ledger、auto|P15-R46、P15-R03、P15-R11、P15-R20、P15-L07、P15-L09、P15-W21、P15-R37|— / —|
|1 joint|[five_dollars_three_agents_want_eleven](../../tasks/blocks.json#L2258)|runner、ledger、flow、base|P15-L03、P15-L04、P15-L05、P15-L06、P15-L07、P15-R11、P15-R12、P15-R13、P15-R14、P15-R16、P15-R20、P15-R37、P15-S07|— / —|
|1 joint|[chat_you_walked_away_from_asks_after_one_share](../../tasks/blocks.json#L2263)|runner、ledger、gateway、base|P15-R19、P15-R22、P15-R16、P15-R14、P15-R07、P15-L04、P15-L05、P15-L06、P15-L07、P15-S04、P15-S02、P15-R20、P15-R37、P15-R23、P15-S07|— / —|
|1 joint|[four_steps_share_the_last_tokens](../../tasks/blocks.json#L2273)|runner、ledger、flow|P15-L04、P15-L05、P15-L06、P15-L07、P15-R11、P15-R12、P15-R13、P15-R16、P15-R37、P15-S07、P15-M01、P15-M04、P15-M06、P15-M07、P15-R14、P15-R20|— / —|

## P15-X34 · 25 条

[主记录](goal-cards-cross.md#p15-x34) · [原验收与命令](../../tasks/p15-1-cross.json#L1131)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|1 joint|[doctor_describes_this_machine](../../tasks/blocks.json#L273)|gateway、box、base|P15-S07、P15-S08、P15-E16、P15-E18、P15-E30、P15-B19、P15-B22、P15-B36|— / —|
|1 joint|[taking_back_a_grant_reopens_what_it_answered](../../tasks/blocks.json#L278)|act、ledger|P15-P10、P15-L25、P15-L09、P15-R11|— / —|
|1 joint|[the_box_enforces_the_preset_you_see](../../tasks/blocks.json#L283)|base、act、box|P15-B11、P15-P06、P15-E07、P15-E16、P15-P11、P15-E14、P15-B12|— / —|
|1 joint|[stop_reaches_every_process](../../tasks/blocks.json#L293)|ledger、base、gateway|P15-L12、P15-L16、P15-B33、P15-R24|— / —|
|1 joint|[model_calls_in_the_log_equal_the_book](../../tasks/blocks.json#L303)|runner、ledger|P15-R13、P15-R16、P15-L06、P15-L17、P15-R24、P15-M13、P15-R20|— / —|
|1 joint|[every_command_reaches_its_real_owner](../../tasks/blocks.json#L308)|gateway、runner、ledger、base、act|P15-P09、P15-P10、P15-P11、P15-R24、P15-S04、P15-S06、P15-S07、P15-B14、P15-B36、P15-B37、P15-B19、P15-B25、P15-L15、P15-L16、P15-L17、P15-L23、P15-S08、P15-S39、P15-L14|— / —|
|1 joint|[letting_go_asks_about_recent_permissions_once](../../tasks/blocks.json#L328)|ledger、act|P15-L12、P15-L16、P15-P04、P15-R23、P15-R20|— / —|
|1 joint|[first_jumps_the_queue_on_a_real_service](../../tasks/blocks.json#L763)|base、gateway、runner、ledger|P15-R10、P15-R11、P15-R24、P15-L17、P15-S07|— / —|
|1 scene|[default_sandbox_memory_hog_dies_alone](../../tasks/blocks.json#L808)|base、box、act、runner、ledger、gateway|P15-E34、P15-E16、P15-R24、P15-R10、P15-R17、P15-E20、P15-L15|— / linux|
|1 joint|[steer_and_queue_in_a_real_terminal](../../tasks/blocks.json#L858)|base、route|P15-B38、P15-B17、P15-M10|— / linux、macos|
|1 joint|[trace_matches_what_the_model_server_saw](../../tasks/blocks.json#L873)|gateway、runner、base、verify、ledger|P15-S39、P15-R24、P15-R14、P15-S07|— / —|
|1 scene|[trace_shows_one_attempt_after_every_cut](../../tasks/blocks.json#L878)|gateway、runner|P15-S39、P15-R20、P15-R24、P15-S07|— / —|
|1 scene|[upgrade_that_wants_more_waits_for_you](../../tasks/blocks.json#L1183)|base、act、box、route|P15-B22、P15-B25、P15-B48、P15-S07|— / —|
|1 joint|[silent_vendor_still_hits_the_limit](../../tasks/blocks.json#L1298)|route、base、ledger、runner|P15-M01、P15-M07、P15-L05、P15-R16、P15-L17、P15-R24、P15-M13|— / —|
|1 joint|[your_own_yes_is_void_after_you_take_the_permission_back](../../tasks/blocks.json#L1308)|ledger、act、runner|P15-L25、P15-P04、P15-R14、P15-R13、P15-R24、P15-L15、P15-P10、P15-B25、P15-R20、P15-S07|— / —|
|1 joint|[patch_file_from_the_terminal_changes_a_running_task](../../tasks/blocks.json#L1313)|runner、flow、gateway、base|P15-R24、P15-R10、P15-F25、P15-S07|— / —|
|1 joint|[service_works_behind_your_proxy](../../tasks/blocks.json#L1393)|gateway、runner、route、base、box|P15-S06、P15-E12、P15-S09、P15-R24、P15-B37、P15-S07|— / —|
|1 scene|[a_task_as_installed_asks_before_writing_outside](../../tasks/blocks.json#L1583)|box、act、ledger、runner、gateway|P15-P06、P15-E07、P15-L08、P15-R24、P15-P09、P15-L15、P15-E20、P15-S07|— / —|
|1 scene|[waiting_is_free_as_counted_from_outside](../../tasks/blocks.json#L1598)|runner、auto、ledger、route、gateway|P15-W21、P15-R11、P15-R13、P15-L05、P15-R24、P15-S07|— / —|
|1 scene|[missing_key_is_filled_from_another_terminal](../../tasks/blocks.json#L1723)|gateway、runner、base、ledger|P15-S09、P15-S33、P15-S44、P15-R12、P15-R24、P15-S03、P15-L15|— / —|
|1 scene|[one_task_that_kills_the_process_is_singled_out](../../tasks/blocks.json#L1883)|runner、base、gateway、ledger|P15-R20、P15-R10、P15-L15、P15-R24、P15-L07、P15-S07|— / —|
|1 joint|[housekeeping_in_the_real_loop_never_blocks_work](../../tasks/blocks.json#L1888)|runner、ledger|P15-R46、P15-R11、P15-R20、P15-L06、P15-L13、P15-R05、P15-R24、P15-S07|— / —|
|1 joint|[one_stuck_look_does_not_hold_the_checkup](../../tasks/blocks.json#L1913)|gateway、runner、box|P15-S07、P15-S06、P15-R46、P15-S03、P15-E16、P15-R24|— / —|
|1 joint|[permission_taken_back_while_off_stops_the_batch](../../tasks/blocks.json#L1993)|ledger、act、runner、base|P15-L25、P15-L08、P15-R20、P15-P04、P15-P10、P15-R37|— / —|
|1 joint|[strict_budget_never_sends_an_open_ended_call](../../tasks/blocks.json#L2268)|base、route、ledger、runner|P15-B12、P15-M01、P15-M07、P15-L03、P15-L04、P15-L06、P15-L07、P15-R12、P15-L15、P15-R24、P15-S07|— / —|

## P15-X35 · 30 条

[主记录](goal-cards-cross.md#p15-x35) · [原验收与命令](../../tasks/p15-2a-cross.json#L303)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|2A joint|[a_connected_service_lives_in_the_box_and_leaves_nothing](../../tasks/blocks.json#L338)|connect、box|P15-C01、P15-C03、P15-E08、P15-E12、P15-E27|— / —|
|2A joint|[the_other_side_settles_an_unclear_action](../../tasks/blocks.json#L343)|ledger、connect|P15-L11、P15-C08|— / —|
|2A joint|[signing_in_again_wakes_the_step](../../tasks/blocks.json#L353)|connect、auto、runner|P15-C33、P15-W01、P15-W21、P15-R12|— / —|
|2A joint|[command_made_it_then_the_line_dropped](../../tasks/blocks.json#L573)|act、ledger、runner|P15-P18、P15-L11|— / —|
|2A scene|[command_line_work_survives_a_cut](../../tasks/blocks.json#L603)|act、ledger|P15-P18、P15-L11|— / —|
|2A scene|[stop_reaches_what_a_chat_left_running](../../tasks/blocks.json#L773)|base、box、ledger、runner|P15-B33、P15-L16、P15-E23|— / —|
|2A scene|[pull_brings_a_hook_and_waits](../../tasks/blocks.json#L1003)|base、gateway、ledger、runner|P15-B46、P15-B13、P15-L08、P15-L15|— / —|
|2A scene|[web_page_asks_for_your_key](../../tasks/blocks.json#L1008)|act、box、base、runner、route|P15-P16、P15-E15、P15-M34、P15-T08|— / —|
|2A scene|[formatter_hook_moves_inside_when_told](../../tasks/blocks.json#L1018)|base、box、gateway|P15-B26、P15-S07|— / —|
|2A scene|[three_sharp_edges_are_said_out_loud](../../tasks/blocks.json#L1028)|gateway、box、connect、base|P15-S07、P15-E16、P15-C32、P15-B27|— / —|
|2A scene|[server_that_changed_tells_you_once](../../tasks/blocks.json#L1033)|connect、base、gateway|P15-C02、P15-C32、P15-B33|— / —|
|2A joint|[words_left_in_agents_md_are_pointed_out](../../tasks/blocks.json#L1063)|act、box、tools、base|P15-E32、P15-B28、P15-T08|— / —|
|2A scene|[pack_hook_stays_inside](../../tasks/blocks.json#L1148)|base、box、connect|P15-B26、P15-B22、P15-B25、P15-E07|— / linux、macos|
|2A joint|[chat_command_outlives_dinner](../../tasks/blocks.json#L1528)|runner、box、gateway、base|P15-R14、P15-R19、P15-R22、P15-E21、P15-E23、P15-S02|— / —|
|2A scene|[every_call_says_why_it_was_allowed](../../tasks/blocks.json#L1588)|act、ledger、runner、base、gateway|P15-P05、P15-P06、P15-L08、P15-L10、P15-R24、P15-B26、P15-L15|— / —|
|2A joint|[changed_file_is_noticed_through_the_real_connection](../../tasks/blocks.json#L1743)|act、connect、runner、ledger|P15-P18、P15-C08、P15-P13、P15-L08|— / —|
|2A joint|[connection_made_in_chat_is_no_way_out](../../tasks/blocks.json#L1753)|connect、act、box|P15-C32、P15-P14、P15-P24、P15-R25|— / —|
|2A joint|[letter_cannot_open_the_net_by_git_or_by_picking_links](../../tasks/blocks.json#L1763)|act、box、connect|P15-P24、P15-P14、P15-E14、P15-P08、P15-T08|— / —|
|2A joint|[dev_server_and_socks_proxy_survive_a_letter](../../tasks/blocks.json#L1768)|act、box|P15-P24、P15-E14、P15-E21|— / linux、macos|
|2A joint|[file_server_given_your_project_starts](../../tasks/blocks.json#L1793)|connect、box|P15-C32、P15-E03、P15-E38、P15-P25|— / —|
|2A joint|[guard_and_permissions_take_the_strictest](../../tasks/blocks.json#L1828)|base、act、box|P15-E27、P15-B26、P15-B23、P15-B48|— / —|
|2A joint|[closed_step_goes_on_after_your_yes](../../tasks/blocks.json#L1868)|runner、box、ledger、base|P15-R22、P15-R14、P15-E21、P15-E23、P15-L08|— / —|
|2A joint|[closed_pr_on_the_branch_does_not_count](../../tasks/blocks.json#L1878)|act、ledger、runner|P15-P18、P15-L11|— / —|
|2A joint|[mail_never_leaves_through_a_connection_the_chat_made](../../tasks/blocks.json#L1933)|connect、act|P15-P24、P15-C32、P15-P14、P15-R25、P15-T08|— / —|
|2A joint|[yesterdays_remote_is_still_not_trusted_today](../../tasks/blocks.json#L2003)|act、box、runner|P15-P24、P15-E18、P15-R25、P15-P14、P15-T08|— / —|
|2A scene|[pushing_works_the_same_from_any_folder](../../tasks/blocks.json#L2008)|act、box|P15-P24、P15-P03、P15-E07、P15-T08|— / —|
|2A joint|[playwright_server_still_starts_its_browser](../../tasks/blocks.json#L2058)|connect、box、act|P15-E38|— / linux、macos|
|2A joint|[summary_of_a_local_only_chat_stays_here](../../tasks/blocks.json#L2148)|route、act、base|P15-M13、P15-P13、P15-P14|— / —|
|2A joint|[order_goes_out_once_when_the_answer_is_lost](../../tasks/blocks.json#L2163)|act、runner、ledger、tools、box|P15-P18、P15-P22、P15-R12|— / —|
|2A scene|[old_yes_never_spreads_to_the_next_thing](../../tasks/blocks.json#L2358)|act、ledger、runner|P15-D43、P15-P10、P15-L15、P15-R24、P15-P07、P15-L16|— / —|

## P15-X36 · 5 条

[主记录](goal-cards-cross.md#p15-x36) · [原验收与命令](../../tasks/p15-2b-cross.json#L464)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|2B scene|[factory_judge_rejects_doctored_runs](../../tasks/blocks.json#L3473)|ledger|P15-X36|是 / —|
|2B scene|[failed_checks_are_fixed_and_rerun](../../tasks/blocks.json#L3478)|flow、runner、auto、connect、box|P15-R24、P15-D33、P15-F24、P15-F17、P15-R33、P15-W04、P15-R36、P15-C06、P15-C08、P15-B25、P15-P10、P15-V13|是 / —|
|2B scene|[killed_between_two_jobs_goes_on](../../tasks/blocks.json#L3483)|runner、flow、gateway、connect|P15-R24、P15-D33、P15-F24、P15-F17、P15-R33、P15-W04、P15-R36、P15-C06、P15-C08、P15-B25、P15-P10、P15-R20、P15-S04、P15-V13|是 / —|
|2B scene|[split_that_goes_in_circles_is_sent_back](../../tasks/blocks.json#L3488)|flow、route、runner、auto|P15-R24、P15-D33、P15-F24、P15-F17、P15-R33、P15-W04、P15-R36、P15-C06、P15-C08、P15-B25、P15-P10、P15-V13|是 / —|
|2B scene|[job_that_never_passes_is_named](../../tasks/blocks.json#L3493)|flow、runner、connect|P15-R24、P15-D33、P15-F24、P15-F17、P15-R33、P15-W04、P15-R36、P15-C06、P15-C08、P15-B25、P15-P10、P15-V13|是 / —|

## P15-X37 · 10 条

[主记录](goal-cards-cross.md#p15-x37) · [原验收与命令](../../tasks/p15-3-cross.json#L455)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|3 scene|[buyer_and_merge_judge_rejects_doctored_runs](../../tasks/blocks.json#L3498)|ledger|P15-X37|是 / —|
|3 scene|[buyer_from_one_sentence](../../tasks/blocks.json#L3503)|auto、team、verify、ledger、runner|P15-A14、P15-W18、P15-W04、P15-W13、P15-W02、P15-W10、P15-V07、P15-L21、P15-R20、P15-S04、P15-L15、P15-L23、P15-R24|是 / —|
|3 scene|[buyer_never_orders](../../tasks/blocks.json#L3508)|act、team、auto、tools|P15-A15、P15-A14、P15-W13、P15-T12、P15-P22、P15-L21、P15-L15、P15-L23|是 / —|
|3 scene|[buyer_waits_for_the_missing_file](../../tasks/blocks.json#L3513)|ledger、auto、gateway、runner|P15-W17、P15-S11、P15-W04、P15-W13、P15-W02、P15-W09、P15-R20、P15-S04、P15-R24|是 / —|
|3 scene|[waiting_for_checks_costs_nothing](../../tasks/blocks.json#L3518)|auto、ledger、gateway、flow、connect|P15-D33、P15-C06、P15-C08、P15-F24、P15-W04、P15-R36、P15-B25、P15-P10、P15-R24、P15-L21、P15-W02、P15-W09、P15-S11、P15-B36、P15-R20、P15-S04|是 / —|
|3 scene|[merge_done_but_no_reply](../../tasks/blocks.json#L3523)|connect、ledger、runner|P15-D33、P15-C06、P15-C08、P15-F24、P15-W04、P15-R36、P15-B25、P15-P10、P15-R24、P15-L21、P15-L11、P15-R20、P15-S04、P15-L15|是 / —|
|3 scene|[merge_not_done_and_no_reply](../../tasks/blocks.json#L3528)|connect、ledger、runner|P15-D33、P15-C06、P15-C08、P15-F24、P15-W04、P15-R36、P15-B25、P15-P10、P15-R24、P15-L21、P15-L11、P15-L15|是 / —|
|3 scene|[upstream_change_voids_old_result](../../tasks/blocks.json#L3533)|flow、connect、runner|P15-D33、P15-C06、P15-C08、P15-F24、P15-W04、P15-B25、P15-P10、P15-R24、P15-L21、P15-V13、P15-M36|是 / —|
|3 scene|[changed_requirement_redoes_it_and_what_follows](../../tasks/blocks.json#L3538)|flow、runner、connect、box|P15-D33、P15-C06、P15-C08、P15-F24、P15-W04、P15-R36、P15-B25、P15-P10、P15-R24、P15-L21、P15-F15、P15-F16、P15-F17、P15-R33|是 / —|
|3 scene|[first_day_from_one_sentence](../../tasks/blocks.json#L3543)|auto、team、verify、ledger|P15-A14、P15-W18、P15-W04、P15-W13、P15-W02、P15-W10、P15-V07、P15-R24|是 / —|

## P15-X38 · 11 条

[主记录](goal-cards-cross.md#p15-x38) · [原验收与命令](../../tasks/p15-4-cross.json#L465)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|4 scene|[calendar_judge_rejects_doctored_runs](../../tasks/blocks.json#L3548)|ledger|P15-X38|是 / —|
|4 scene|[moved_meeting_is_followed_to_the_end](../../tasks/blocks.json#L3553)|act、auto、connect、verify、runner|P15-D33、P15-C09、P15-W10、P15-W02、P15-W13、P15-W17、P15-P18、P15-V10、P15-L21、P15-C16、P15-C17、P15-C18、P15-R18、P15-R24、P15-L15、P15-S04、P15-C07|是 / —|
|4 scene|[old_button_from_the_phone_changes_nothing](../../tasks/blocks.json#L3558)|connect、ledger、act、runner|P15-D33、P15-C09、P15-W10、P15-W13、P15-W17、P15-P18、P15-V10、P15-L21、P15-C16、P15-C17、P15-C18、P15-R24、P15-L15、P15-S04、P15-C07|是 / —|
|4 scene|[moved_after_the_last_look_is_refused](../../tasks/blocks.json#L3563)|act、connect、auto、runner|P15-D33、P15-C09、P15-W10、P15-W02、P15-W13、P15-W17、P15-P18、P15-V10、P15-L21、P15-C16、P15-C17、P15-C18、P15-R18、P15-R24、P15-S04|是 / —|
|4 scene|[said_moved_but_did_not](../../tasks/blocks.json#L3568)|verify、connect、auto、runner|P15-D33、P15-C09、P15-W10、P15-W13、P15-W17、P15-P18、P15-V10、P15-L21、P15-C16、P15-C17、P15-C18、P15-R24、P15-S04|是 / —|
|4 scene|[one_wrong_quote_fixed_alone](../../tasks/blocks.json#L3573)|auto、memory、flow、verify、tools、runner|P15-W25、P15-N15、P15-N14、P15-F17、P15-V07、P15-T08、P15-R18、P15-W17、P15-W13、P15-R24、P15-S04|是 / —|
|4 scene|[second_day_only_changed_ones](../../tasks/blocks.json#L3578)|memory、auto、flow、verify、tools、runner|P15-W25、P15-N15、P15-N14、P15-F17、P15-V07、P15-T08、P15-R18、P15-W17、P15-W13、P15-L23、P15-R24、P15-S04|是 / —|
|4 scene|[second_day_survives_four_troubles](../../tasks/blocks.json#L3583)|runner、auto、memory、ledger、connect|P15-W25、P15-N15、P15-N14、P15-F17、P15-V07、P15-T08、P15-R18、P15-W17、P15-W13、P15-R20、P15-L21、P15-L15、P15-C16、P15-C17、P15-C18、P15-R24、P15-S04、P15-W26|是 / —|
|4 scene|[three_days_from_one_sentence](../../tasks/blocks.json#L3588)|auto、team、route、runner、memory、verify、ledger、connect|P15-A12、P15-A14、P15-A15、P15-W25、P15-N15、P15-N14、P15-F17、P15-V07、P15-V08、P15-T08、P15-R18、P15-W02、P15-W10、P15-W13、P15-L15、P15-L16、P15-L17、P15-L21、P15-C16、P15-C17、P15-C18、P15-R20、P15-R24、P15-S04|是 / —|
|4 scene|[three_days_end_the_same_without_a_crash](../../tasks/blocks.json#L3593)|runner、auto、team、memory、ledger、connect|P15-A12、P15-A14、P15-A15、P15-W25、P15-N15、P15-N14、P15-F17、P15-V07、P15-V08、P15-T08、P15-R18、P15-W02、P15-W10、P15-W13、P15-L15、P15-L16、P15-L17、P15-L21、P15-C16、P15-C17、P15-C18、P15-R20、P15-R24、P15-S04|是 / —|
|4 scene|[buyer_judge_catches_doctored_evidence](../../tasks/blocks.json#L3598)|ledger|P15-X38|是 / —|

## P15-X39 · 4 条

[主记录](goal-cards-cross.md#p15-x39) · [原验收与命令](../../tasks/p15-4-cross.json#L557)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|4 scene|[company_judge_rejects_doctored_runs](../../tasks/blocks.json#L3603)|ledger|P15-X39|是 / —|
|4 scene|[company_day_has_every_kind_of_wait](../../tasks/blocks.json#L3608)|team、auto、runner、ledger、gateway|P15-A14、P15-A07、P15-W09、P15-W13、P15-R20、P15-L21、P15-R24、P15-S04、P15-X39|是 / —|
|4 scene|[weekly_report_team_delivers_once](../../tasks/blocks.json#L3613)|team、auto、connect、ledger、runner|P15-A14、P15-W13、P15-C17、P15-C18、P15-L23、P15-R24、P15-S04|是 / —|
|4 scene|[two_packs_side_by_side](../../tasks/blocks.json#L3618)|base、auto、runner|P15-D34、P15-B25、P15-B22、P15-B14、P15-W04、P15-R24、P15-S04、P15-X39|是 / —|

## P15-X40 · 23 条

[主记录](goal-cards-cross.md#p15-x40) · [原验收与命令](../../tasks/p15-2a-cross.json#L466)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|2A joint|[private_stays_private_down_to_the_helper](../../tasks/blocks.json#L348)|runner、act|P15-R12、P15-R14、P15-R26、P15-P13、P15-P14、P15-P24|— / —|
|2A joint|[wrong_arguments_never_reach_the_inbox](../../tasks/blocks.json#L588)|tools、connect、act、flow|P15-T05|— / —|
|2A joint|[web_pack_inside_docker_is_held_or_says_so](../../tasks/blocks.json#L833)|tools、base、box、gateway|P15-T32、P15-T12、P15-E16、P15-B25、P15-T09|— / linux|
|2A scene|[office_day_is_not_asked_more](../../tasks/blocks.json#L1053)|act、tools、box、connect、runner|P15-P24、P15-P14、P15-T12、P15-E14|— / —|
|2A joint|[signed_in_script_asks_once_per_site](../../tasks/blocks.json#L1058)|tools、act|P15-P21、P15-T14、P15-T13|— / —|
|2A joint|[withdrawn_text_leaves_pack_data_too](../../tasks/blocks.json#L1233)|act、runner、base、box|P15-P15、P15-R32、P15-R26、P15-P10、P15-B25、P15-R25|— / —|
|2A joint|[five_packs_from_an_empty_home](../../tasks/blocks.json#L1438)|base、tools、act、box|P15-T12、P15-T15、P15-T18、P15-T21、P15-T23、P15-B25|— / —|
|2A joint|[first_sign_in_sticks_in_the_real_program](../../tasks/blocks.json#L1458)|tools、act、base、runner|P15-T13、P15-T32、P15-R24、P15-M34|— / —|
|2A scene|[never_signed_in_hands_back_to_you](../../tasks/blocks.json#L1463)|tools、runner|P15-T13、P15-R24、P15-M34|— / —|
|2A scene|[hand_over_twice_with_a_session_cookie](../../tasks/blocks.json#L1468)|tools|P15-T13|— / —|
|2A joint|[one_xls_among_twenty](../../tasks/blocks.json#L1483)|tools、base、box|P15-T16、P15-T18、P15-T17|— / —|
|2A joint|[database_from_stored_key_to_approved_write](../../tasks/blocks.json#L1488)|base、tools、act、runner|P15-T17、P15-B36、P15-B25、P15-B19|— / —|
|2A joint|[three_contracts_become_three_pdfs](../../tasks/blocks.json#L1508)|tools、base、box、ledger|P15-T19、P15-L13|— / —|
|2A scene|[desktop_edits_one_cell_start_to_finish](../../tasks/blocks.json#L1518)|tools、runner|P15-T22、P15-R24、P15-T05|— / linux、macos、windows|
|2A joint|[pack_script_says_sign_in_and_the_step_waits](../../tasks/blocks.json#L1538)|base、runner、flow、ledger、connect|P15-B47、P15-R18、P15-R34、P15-F12、P15-C07|— / —|
|2A joint|[missing_field_is_blamed_on_the_tool_that_left_it_out](../../tasks/blocks.json#L1543)|base、runner、flow、box|P15-B47、P15-E34、P15-R18、P15-R24|— / —|
|2A joint|[pack_examples_are_really_judged](../../tasks/blocks.json#L1558)|base、tools|P15-D04、P15-T04|— / —|
|2A joint|[pack_purge_reaches_the_real_table](../../tasks/blocks.json#L1738)|base、gateway、runner|P15-B25、P15-S03、P15-R26、P15-R32、P15-B42|— / —|
|2A joint|[data_script_hands_its_numbers_to_the_next_step](../../tasks/blocks.json#L1823)|tools、base、runner、flow|P15-B47、P15-T16、P15-R18、P15-R34|— / —|
|2A joint|[your_own_page_still_opens_after_a_letter](../../tasks/blocks.json#L2018)|act、box、tools|P15-P24、P15-E36、P15-T12、P15-E14|— / —|
|2A joint|[file_server_cannot_read_your_keys_even_through_a_link](../../tasks/blocks.json#L2048)|connect、box、act|P15-E38、P15-P25、P15-C32|— / —|
|2A joint|[filesystem_server_still_serves_the_folder_you_gave_it](../../tasks/blocks.json#L2053)|connect、box、act|P15-E38、P15-P25、P15-C32|— / —|
|2A scene|[your_keys_stay_put_when_a_server_is_asked_for_them](../../tasks/blocks.json#L2068)|connect、box、act、base|P15-E38、P15-P25、P15-C07|— / linux、macos|

## P15-X41 · 29 条

[主记录](goal-cards-cross.md#p15-x41) · [原验收与命令](../../tasks/p15-2a-cross.json#L605)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|2A joint|[script_calls_go_through_every_gate](../../tasks/blocks.json#L558)|base、tools、act、runner、ledger|P15-B43、P15-T34、P15-B44、P15-R44|— / —|
|2A joint|[background_program_lives_across_commands](../../tasks/blocks.json#L568)|base、box、act|P15-B42、P15-P18|— / —|
|2A scene|[same_number_becomes_the_pay_button](../../tasks/blocks.json#L598)|tools、act|P15-T12、P15-T14、P15-P21|— / —|
|2A joint|[folder_docs_pack_index_and_lookup](../../tasks/blocks.json#L618)|find、tools、box、act|P15-K05、P15-K06、P15-K07、P15-T18、P15-P14|— / —|
|2A joint|[withdrawn_file_is_gone_from_every_index](../../tasks/blocks.json#L623)|find、act、base|P15-K05、P15-K06、P15-K07、P15-P15|— / —|
|2A joint|[private_hit_marks_the_session_before_the_text](../../tasks/blocks.json#L628)|find、act、base|P15-K07、P15-P13、P15-P14|— / —|
|2A joint|[restart_in_the_middle_of_a_big_folder](../../tasks/blocks.json#L633)|find、gateway、base|P15-K05、P15-K06、P15-K07|— / —|
|2A scene|[fresh_install_finds_the_deposit_clause](../../tasks/blocks.json#L673)|find、tools、gateway、runner、act|P15-K01、P15-K06、P15-K07、P15-K10、P15-T18|— / —|
|2A scene|[big_folder_does_not_slow_the_chat](../../tasks/blocks.json#L678)|find、gateway、runner|P15-K05、P15-K06、P15-K07|— / —|
|2A joint|[chinese_request_finds_the_english_tool](../../tasks/blocks.json#L718)|tools、find、base|P15-T05、P15-T06、P15-K02、P15-K03、P15-K04|— / —|
|2A joint|[changed_programs_never_start_outside](../../tasks/blocks.json#L978)|connect、box、base|P15-E03、P15-C32、P15-B42|— / —|
|2A joint|[one_list_of_everything_that_ran_outside](../../tasks/blocks.json#L983)|box、base、connect、gateway、tools|P15-E03、P15-C32、P15-B26、P15-B42、P15-E30、P15-T19|— / —|
|2A scene|[your_other_tools_config_leaves_no_key_behind](../../tasks/blocks.json#L1013)|base、gateway、box|P15-B27、P15-E02、P15-S24、P15-B25|— / —|
|2A scene|[evil_pack_gets_nothing](../../tasks/blocks.json#L1188)|base、box、act、connect、tools、route|P15-B49、P15-B48、P15-B26、P15-C07、P15-E27、P15-B22、P15-B25、P15-B42|— / —|
|2A joint|[official_packs_still_work_when_held_to_their_list](../../tasks/blocks.json#L1193)|base、box、tools|P15-B49、P15-T15、P15-T18、P15-T21、P15-T32、P15-T12、P15-T20|— / —|
|2A joint|[broken_database_comes_back_from_last_nights_backup](../../tasks/blocks.json#L1433)|gateway、runner、ledger、base|P15-S24、P15-S41、P15-S04、P15-L15、P15-R24、P15-L16、P15-C08|— / —|
|2A joint|[chat_delivery_is_opened_and_read_back](../../tasks/blocks.json#L1513)|tools、verify、runner、ledger|P15-T38|— / —|
|2A scene|[playwright_cli_fills_a_form](../../tasks/blocks.json#L1788)|base、act|P15-B45、P15-B42、P15-P18、P15-B25|— / —|
|2A joint|[packs_bring_their_own_uv_and_node](../../tasks/blocks.json#L1813)|base、tools、box|P15-B42、P15-T15、P15-T12、P15-T32、P15-B25|— / —|
|2A joint|[advice_about_backups_stops_once_you_follow_it](../../tasks/blocks.json#L1818)|gateway、base|P15-S24、P15-B37、P15-S04、P15-S07|— / —|
|2A joint|[checkup_and_receipt_say_the_same_about_the_search_model](../../tasks/blocks.json#L1908)|find、gateway|P15-K07、P15-K10、P15-S07、P15-K05、P15-K06|— / —|
|2A joint|[letter_cannot_write_the_browser_programs_settings](../../tasks/blocks.json#L1928)|base、act、box|P15-B42、P15-P18、P15-B45|— / —|
|2A scene|[fill_the_form_the_letter_asks_for](../../tasks/blocks.json#L1948)|act、base、tools|P15-P24、P15-B42、P15-P18|— / linux、macos、windows|
|2A scene|[first_use_on_a_slow_line_says_what_it_waits_for](../../tasks/blocks.json#L1963)|base、tools|P15-B42、P15-B23、P15-T16|— / —|
|2A scene|[script_started_over_sends_each_letter_once](../../tasks/blocks.json#L1983)|tools、runner、ledger、act|P15-R44、P15-T34、P15-L10、P15-C08|— / —|
|2A joint|[same_path_same_answer_from_every_kind_of_tool](../../tasks/blocks.json#L2043)|act、connect、box、base、tools、runner|P15-P25、P15-E38、P15-C32、P15-B49、P15-T34、P15-R18、P15-B44|— / —|
|2A joint|[branch_before_the_mail_never_sends_it_again](../../tasks/blocks.json#L2073)|base、runner、act、tools|P15-B57、P15-R22、P15-B28、P15-P22、P15-T34、P15-B19|— / —|
|2A joint|[one_place_breaks_at_five_different_moments](../../tasks/blocks.json#L2363)|runner、ledger、connect|P15-D11、P15-D42、P15-R20、P15-L11、P15-C08|— / —|
|2A joint|[nine_connectors_answer_the_same_eight_questions](../../tasks/blocks.json#L2433)|connect、tools、act、ledger|P15-T25、P15-T40、P15-C51、P15-C10、P15-C07、P15-C05、P15-C08、P15-C09、P15-L11、P15-P14|— / —|

## P15-X43 · 25 条

[主记录](goal-cards-cross.md#p15-x43) · [原验收与命令](../../tasks/p15-2b-cross.json#L750)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|2B joint|[a_failed_model_hands_over_without_losing_the_thread](../../tasks/blocks.json#L363)|runner、route、ledger|P15-R27、P15-M25、P15-L04|— / —|
|2B joint|[chat_without_a_gateway_does_the_work_itself](../../tasks/blocks.json#L393)|gateway、runner、base、route|P15-M39、P15-B33|— / —|
|2B joint|[recorded_goals_through_the_real_chooser](../../tasks/blocks.json#L403)|route、dev|P15-M21、P15-M20、P15-D07|— / —|
|2B joint|[folder_of_thirty_contracts_one_step_each](../../tasks/blocks.json#L413)|route、runner、flow、verify|P15-M21、P15-M20、P15-R33、P15-F17、P15-T02|— / —|
|2B joint|[later_step_waits_for_the_earlier_one](../../tasks/blocks.json#L433)|route、runner、flow|P15-M21、P15-M22、P15-R33、P15-F15|— / —|
|2B joint|[line_from_compare_changes_the_way](../../tasks/blocks.json#L453)|route、runner、gateway、ledger|P15-M28、P15-M29、P15-M21、P15-M27、P15-R33、P15-R24|— / —|
|2B joint|[made_tool_uses_what_is_there](../../tasks/blocks.json#L563)|tools、base、ledger、runner|P15-T26、P15-T27、P15-T35|— / —|
|2B scene|[forty_quotes_two_letters](../../tasks/blocks.json#L593)|runner、base、tools|P15-R44、P15-B44、P15-T34、P15-R33|— / —|
|2B joint|[stranger_repo_cannot_feed_the_index](../../tasks/blocks.json#L638)|find、box、base|P15-K06、P15-K07、P15-K11|— / —|
|2B joint|[server_with_search_and_fetch_is_a_source](../../tasks/blocks.json#L648)|find、connect、act|P15-K11、P15-C06|— / —|
|2B scene|[code_and_people_sources_added_without_touching_the_base](../../tasks/blocks.json#L683)|find、gateway、tools|P15-K02、P15-K05、P15-K07、P15-K11、P15-K06|— / —|
|2B scene|[correct_halfway_only_changes_what_is_left](../../tasks/blocks.json#L863)|base、route|P15-B38、P15-M35|— / —|
|2B joint|[our_connection_files_fit_the_fake_repo_and_calendar](../../tasks/blocks.json#L923)|connect、act、ledger|P15-D33、P15-C06、P15-C08、P15-L11、P15-X36|— / —|
|2B joint|[refused_at_night_goes_on_when_you_said_so](../../tasks/blocks.json#L1078)|route、flow、runner|P15-M25、P15-F12、P15-R27|— / —|
|2B joint|[a_session_turns_its_list_into_steps](../../tasks/blocks.json#L1168)|runner、flow、route|P15-R10、P15-R33、P15-F25、P15-R45|— / —|
|2B joint|[a_pack_model_runs_a_whole_task](../../tasks/blocks.json#L1198)|base、route、runner、ledger、box|P15-B51、P15-M08、P15-M23、P15-M25|— / —|
|2B joint|[last_release_plugins_still_pass](../../tasks/blocks.json#L1203)|base、connect、route、verify|P15-B48、P15-B52、P15-B25|— / —|
|2B scene|[own_environment_from_one_file](../../tasks/blocks.json#L1218)|box、base、act、runner、gateway|P15-E37、P15-S07、P15-R24、P15-W04、P15-B22、P15-X28、P15-F19|— / linux、macos|
|2B joint|[quota_wait_names_every_spare](../../tasks/blocks.json#L1358)|route、runner、act|P15-M25、P15-M27、P15-R09、P15-R24、P15-P13、P15-P14|— / —|
|2B joint|[planned_work_starts_in_your_order](../../tasks/blocks.json#L1413)|runner、flow、route、ledger、gateway|P15-R45、P15-R11、P15-R24|— / —|
|2B joint|[later_work_waits_across_a_restart](../../tasks/blocks.json#L1418)|runner、flow、ledger、gateway|P15-R45、P15-R24、P15-L15|— / —|
|2B scene|[drill_plugins_are_what_people_copy](../../tasks/blocks.json#L1838)|base、connect、route、verify、box|P15-B52、P15-B51、P15-B25、P15-X28|— / —|
|2B joint|[a_circle_inside_a_loop_goes_back_to_the_planner](../../tasks/blocks.json#L2178)|route、flow、runner|P15-F06、P15-M20、P15-M21、P15-M22、P15-R33、P15-R09、P15-R24|— / —|
|2B joint|[a_gateway_that_swaps_models_is_named](../../tasks/blocks.json#L2188)|route、ledger、runner、gateway|P15-M01、P15-M07、P15-L05、P15-M27、P15-R09、P15-L17、P15-R24|— / —|
|2B joint|[a_known_gap_is_in_front_of_the_worker](../../tasks/blocks.json#L2193)|route、runner、ledger|P15-M20、P15-M21、P15-M30、P15-R33、P15-L18、P15-R24、P15-L15|— / —|

## P15-X44 · 25 条

[主记录](goal-cards-cross.md#p15-x44) · [原验收与命令](../../tasks/p15-2b-cross.json#L606)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|2B joint|[a_helper_ends_and_the_parent_hears_once](../../tasks/blocks.json#L358)|runner、team、ledger|P15-R03、P15-R31、P15-A05、P15-A18、P15-L04、P15-A06、P15-R20|— / —|
|2B joint|[every_choice_left_a_reason](../../tasks/blocks.json#L368)|route、team、base、verify、runner、act|P15-M27、P15-A13、P15-B12、P15-M21、P15-M22、P15-V04、P15-R24、P15-P11、P15-R33、P15-M30|— / —|
|2B joint|[a_branch_knows_what_its_helper_sent](../../tasks/blocks.json#L373)|base、runner、team、ledger、act|P15-B57、P15-R22、P15-A06、P15-L10、P15-B32|— / —|
|2B joint|[chat_big_ask_becomes_one_planned_task](../../tasks/blocks.json#L388)|gateway、runner、route、flow、team、ledger|P15-M39、P15-A05、P15-R33、P15-M21、P15-R24、P15-V19|— / —|
|2B scene|[news_reaches_the_planner_in_the_real_program](../../tasks/blocks.json#L423)|gateway、runner、route、flow|P15-F26、P15-M22、P15-R33、P15-R24、P15-T08|— / —|
|2B joint|[notion_step_goes_to_the_post_that_has_notion](../../tasks/blocks.json#L438)|route、team、runner、connect、ledger|P15-A21、P15-M22、P15-M21、P15-R33、P15-A13、P15-R24、P15-A14|— / —|
|2B joint|[spending_twice_the_estimate_says_so](../../tasks/blocks.json#L458)|ledger、route、runner|P15-L18、P15-R33|— / —|
|2B joint|[your_own_file_import_never_asks](../../tasks/blocks.json#L468)|gateway、team、ledger、act|P15-A10、P15-A14、P15-A12、P15-L15|— / —|
|2B joint|[mail_to_another_project_is_refused_from_the_start](../../tasks/blocks.json#L473)|team、runner、ledger|P15-A19、P15-A13、P15-A08、P15-A14|— / —|
|2B joint|[replaced_step_does_not_mail_twice](../../tasks/blocks.json#L583)|route、flow、runner、ledger|P15-L10、P15-M22|— / —|
|2B joint|[post_gets_only_the_folders_it_was_given](../../tasks/blocks.json#L723)|team、find、runner、act|P15-A10、P15-A09、P15-K07、P15-K06、P15-A14|— / —|
|2B joint|[removed_steps_leave_nothing_behind](../../tasks/blocks.json#L798)|flow、runner、box、ledger、auto|P15-R36、P15-F16、P15-W01、P15-R33、P15-R24|— / —|
|2B scene|[two_departments_race_for_the_companys_last_money](../../tasks/blocks.json#L803)|team、ledger、runner、gateway|P15-L04、P15-A06、P15-L17、P15-A14|— / —|
|2B joint|[new_test_is_proved_on_the_old_code](../../tasks/blocks.json#L1173)|verify、act、box、runner|P15-V06、P15-E18、P15-P09、P15-V02|— / —|
|2B joint|[handed_over_with_the_results_already_taken](../../tasks/blocks.json#L1323)|team、runner、ledger|P15-A07、P15-A03、P15-L14、P15-A14、P15-A06|— / —|
|2B joint|[post_joins_a_team_and_obeys_it](../../tasks/blocks.json#L1328)|team、ledger、act|P15-A14、P15-A01、P15-A10、P15-L03、P15-L17|— / —|
|2B joint|[citations_people_can_read_pass_the_check](../../tasks/blocks.json#L1448)|tools、verify、runner、flow|P15-T07、P15-T08、P15-T12、P15-V08、P15-R24、P15-V04|— / —|
|2B scene|[five_things_without_a_rebuild](../../tasks/blocks.json#L1833)|base、box、route、connect、verify、runner|P15-B26、P15-B51、P15-B52、P15-M32、P15-M23、P15-V02、P15-B25、P15-R24、P15-B14、P15-V04|— / —|
|2B scene|[task_after_a_failed_one_tells_you_what_to_type](../../tasks/blocks.json#L1858)|runner、ledger、gateway|P15-R45、P15-R09、P15-R24、P15-R19|— / —|
|2B joint|[a_sub_agent_is_not_a_way_to_read_your_keys](../../tasks/blocks.json#L1938)|runner、team、route|P15-A04、P15-R38、P15-A06、P15-R24、P15-T08、P15-R25|— / —|
|2B joint|[no_page_you_print_or_check_calls_out](../../tasks/blocks.json#L1943)|tools、verify、box|P15-T19、P15-V12、P15-E36|— / —|
|2B joint|[missing_source_is_looked_for_again](../../tasks/blocks.json#L1978)|flow、runner、verify、tools、act、route|P15-F24、P15-V07、P15-V08、P15-R33、P15-F26、P15-T08|— / —|
|2B joint|[taking_write_away_stops_running_children](../../tasks/blocks.json#L2143)|team、runner、act、base|P15-R31、P15-A02、P15-R27、P15-A06、P15-A10、P15-R36|— / —|
|2B joint|[lead_builds_its_own_team_within_its_limits](../../tasks/blocks.json#L2328)|gateway、team、runner、ledger、act|P15-A22、P15-A12、P15-A13、P15-A14、P15-L03、P15-L15、P15-L17、P15-A06|— / —|
|2B joint|[one_bad_page_cannot_build_a_crowd](../../tasks/blocks.json#L2338)|team、ledger、runner、gateway|P15-A22、P15-A12、P15-A14、P15-L08、P15-L15、P15-T08|— / —|

## P15-X45 · 30 条

[主记录](goal-cards-cross.md#p15-x45) · [原验收与命令](../../tasks/p15-3-cross.json#L545)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|3 joint|[internal_event_names_have_a_real_sender](../../tasks/blocks.json#L378)|auto、runner、ledger|P15-W10、P15-W11、P15-W13|— / —|
|3 joint|[bad_inputs_never_start_a_night_job](../../tasks/blocks.json#L478)|gateway、auto、runner、flow|P15-W04、P15-F24、P15-W17、P15-W03、P15-W07、P15-S11|— / —|
|3 scene|[waiting_for_a_reply_costs_nothing](../../tasks/blocks.json#L483)|gateway、route、flow、auto、connect、ledger、team、runner|P15-A21、P15-M22、P15-M21、P15-W02、P15-W09、P15-C09、P15-R24、P15-W10、P15-L21|— / —|
|3 joint|[new_post_is_checked_before_its_first_morning](../../tasks/blocks.json#L493)|team、runner、tools、auto、ledger|P15-A11、P15-A12、P15-A15|— / —|
|3 joint|[claude_pushes_behind_your_back](../../tasks/blocks.json#L528)|connect、verify、act、runner、route|P15-C11、P15-C28、P15-C40、P15-V11、P15-R12、P15-R24、P15-C12、P15-F24|— / —|
|3 joint|[outside_agent_writes_through_your_tool_once](../../tasks/blocks.json#L533)|connect、act、ledger、runner、box|P15-C40、P15-C11、P15-E15、P15-L10、P15-R24|— / —|
|3 joint|[sixty_line_cloud_executor_passes_the_same_suite](../../tasks/blocks.json#L543)|connect、runner|P15-D26、P15-R37、P15-C11、P15-X29|— / —|
|3 joint|[a_rule_that_may_not_pay_never_pays](../../tasks/blocks.json#L548)|auto、runner、act、verify、tools|P15-W05、P15-W07、P15-V04、P15-R12、P15-T12、P15-W13、P15-L21|— / —|
|3 joint|[brief_searches_for_an_outside_agent](../../tasks/blocks.json#L653)|find、route、runner、connect、act|P15-K07、P15-M30、P15-C11、P15-C40、P15-C31|— / —|
|3 joint|[step_waits_for_a_real_reply_and_goes_on](../../tasks/blocks.json#L753)|auto、connect、runner、flow|P15-W02、P15-W10、P15-R17、P15-C09、P15-R24|— / —|
|3 scene|[reply_next_day_continues_same_step](../../tasks/blocks.json#L758)|auto、connect、runner、ledger、gateway|P15-W02、P15-W10、P15-C09、P15-S06、P15-R24、P15-L15、P15-L21|— / —|
|3 scene|[cron_calls_the_gateway_and_it_leaves](../../tasks/blocks.json#L788)|runner、gateway、auto|P15-R43、P15-W07、P15-S04|— / —|
|3 joint|[outside_manager_knows_when_to_wake_it](../../tasks/blocks.json#L793)|runner、gateway、auto|P15-R43、P15-S07、P15-S11|— / —|
|3 joint|[kata_is_a_real_virtual_machine](../../tasks/blocks.json#L838)|base、box、gateway|P15-E25、P15-E10、P15-S07|— / hand|
|3 scene|[flow_judge_uses_the_real_program](../../tasks/blocks.json#L928)|auto、flow|P15-D09、P15-W15、P15-W17|— / —|
|3 joint|[outside_agent_meets_local_only](../../tasks/blocks.json#L1083)|connect、act、box、runner、verify|P15-C31、P15-C11、P15-C40、P15-V11|— / —|
|3 joint|[outside_agent_works_where_the_step_says](../../tasks/blocks.json#L1158)|connect、runner、box|P15-C11、P15-R36|— / —|
|3 scene|[flow_waits_on_a_connection_door](../../tasks/blocks.json#L1163)|auto、connect、runner、gateway|P15-W09、P15-W15、P15-W02、P15-W17、P15-S11|— / —|
|3 joint|[own_script_feed_starts_one_task](../../tasks/blocks.json#L1228)|connect、auto、runner|P15-C05、P15-C09、P15-W10、P15-W13|— / —|
|3 joint|[own_file_and_your_edit_told_apart_with_a_moved_clock](../../tasks/blocks.json#L1333)|auto、act|P15-W10、P15-W08、P15-W13、P15-W17|— / —|
|3 joint|[question_and_timer_first_one_wins](../../tasks/blocks.json#L1338)|auto、runner、ledger、route|P15-R30、P15-W22、P15-W01、P15-L07、P15-L15|— / —|
|3 scene|[events_from_ten_days_away_become_one_line](../../tasks/blocks.json#L1343)|auto、connect、runner|P15-W23、P15-W24、P15-W10、P15-C09、P15-W17|— / —|
|3 joint|[broken_flow_is_saved_and_later_published](../../tasks/blocks.json#L1348)|auto、flow、base|P15-W18、P15-W17、P15-W15、P15-W04|— / —|
|3 joint|[outside_agent_that_keeps_crashing_says_what_to_do](../../tasks/blocks.json#L1353)|connect、runner、act|P15-C12、P15-R09、P15-C11、P15-R24、P15-P09|— / —|
|3 joint|[goal_is_measured_not_reported](../../tasks/blocks.json#L1408)|auto、runner、flow、verify、box|P15-W11、P15-W13、P15-V02|— / —|
|3 scene|[cli_action_done_twice_is_seen_without_a_number](../../tasks/blocks.json#L1593)|act、ledger、runner、box|P15-L10、P15-L11、P15-L21、P15-P18、P15-R24|— / —|
|3 joint|[claude_reads_a_letter_and_keeps_working](../../tasks/blocks.json#L1773)|connect、act、box、runner|P15-C40、P15-C11、P15-C31、P15-P24|— / —|
|3 scene|[todays_tool_runs_by_itself_tomorrow](../../tasks/blocks.json#L1843)|tools、runner、auto|P15-T27、P15-R44、P15-W07、P15-W13、P15-W17|— / —|
|3 joint|[claude_cannot_borrow_git_status_to_send_mail](../../tasks/blocks.json#L1953)|connect、act|P15-C40、P15-C11、P15-P24|— / —|
|3 joint|[old_files_and_later_mail_run_after_ten_days_away](../../tasks/blocks.json#L1998)|auto、runner、connect|P15-W07、P15-W10、P15-W23、P15-C09、P15-W13|— / —|

## P15-X46 · 30 条

[主记录](goal-cards-cross.md#p15-x46) · [原验收与命令](../../tasks/p15-4-cross.json#L929)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|4 joint|[memory_chats_and_files_in_one_answer](../../tasks/blocks.json#L658)|find、memory、tools|P15-K07、P15-K06、P15-N04、P15-N08、P15-N09、P15-N24|— / —|
|4 scene|[helper_finds_yesterdays_english_page_in_chinese](../../tasks/blocks.json#L688)|find、memory、team、gateway|P15-K08、P15-K07、P15-A09、P15-A06|— / —|
|4 joint|[replaced_memory_is_asked_everywhere](../../tasks/blocks.json#L728)|find、memory、route、runner|P15-K11、P15-N04、P15-N05、P15-M30、P15-K07、P15-N23|— / —|
|4 joint|[forgotten_page_is_gone_from_every_index](../../tasks/blocks.json#L733)|memory、find、gateway、act|P15-N09、P15-N10、P15-K08、P15-K05、P15-S25、P15-N06、P15-K06、P15-N08|— / —|
|4 joint|[terminal_chat_in_the_gateway_never_stops_at_the_daily_limit](../../tasks/blocks.json#L743)|gateway、runner、ledger、base|P15-S37、P15-L06、P15-L17、P15-R22、P15-R24、P15-L15|— / —|
|4 joint|[report_says_which_agent_to_keep](../../tasks/blocks.json#L888)|runner、team、auto、verify、ledger、gateway|P15-S23、P15-A13、P15-W10、P15-S39、P15-L17|— / —|
|4 joint|[rule_with_bad_words_starts_work](../../tasks/blocks.json#L1088)|auto、runner、route、memory、act|P15-W07、P15-M05、P15-N03、P15-W13、P15-M12、P15-N24|— / —|
|4 joint|[team_note_reaches_the_teammate_and_stops_when_he_leaves](../../tasks/blocks.json#L1248)|memory、team、runner、route|P15-N05、P15-N24、P15-N03、P15-A13|— / —|
|4 joint|[two_chats_two_dates_third_chat_sees_both](../../tasks/blocks.json#L1253)|memory、base、runner、gateway|P15-N17、P15-N05、P15-N02、P15-N06|— / —|
|4 scene|[same_comparison_what_did_we_miss](../../tasks/blocks.json#L1268)|memory、base、runner、gateway|P15-N28、P15-N08、P15-N06|— / —|
|4 joint|[correction_lists_every_report_with_the_old_number](../../tasks/blocks.json#L1278)|memory、flow、runner、verify、ledger|P15-N28、P15-N15、P15-N07、P15-N06、P15-N12|— / —|
|4 scene|[page_gone_keeps_yesterdays_company](../../tasks/blocks.json#L1283)|memory、tools、flow、runner、act|P15-N14、P15-N15、P15-P10、P15-N24|— / —|
|4 joint|[fixed_by_hand_yesterday_still_fails_in_replay](../../tasks/blocks.json#L1288)|memory、act、box、runner、verify|P15-N20、P15-N18、P15-E18、P15-P08、P15-N06、P15-S26|— / —|
|4 joint|[updates_by_name_from_chat_and_terminal](../../tasks/blocks.json#L1368)|memory、flow、runner、base|P15-N15、P15-N24、P15-F15、P15-N12|— / —|
|4 scene|[one_picture_model_needs_one_entry](../../tasks/blocks.json#L1373)|tools、route、runner|P15-M37、P15-T28|— / —|
|4 scene|[noted_preference_is_asked_once_and_no_sticks](../../tasks/blocks.json#L1643)|memory、base、gateway|P15-N17、P15-N24、P15-N05、P15-B35、P15-S37、P15-S04、P15-N06|— / —|
|4 joint|[kept_or_dropped_reaches_the_next_prompt](../../tasks/blocks.json#L1648)|memory、runner、route、flow|P15-N17、P15-N24、P15-N05、P15-N07|— / —|
|4 scene|[prefix_stays_the_same_with_everything_on](../../tasks/blocks.json#L1658)|route、memory、find、tools、connect、gateway|P15-M31、P15-M30、P15-N05、P15-N23、P15-K07、P15-T05、P15-T06、P15-C02、P15-S04、P15-N06|— / —|
|4 joint|[one_job_across_agents_and_machines_is_one_trace](../../tasks/blocks.json#L1683)|gateway、runner、connect、team|P15-S27、P15-S43、P15-C11、P15-C13、P15-S28|— / —|
|4 scene|[continue_picks_your_research_not_the_rule](../../tasks/blocks.json#L1803)|memory、auto、runner|P15-N15、P15-W25、P15-R24、P15-N24|— / —|
|4 joint|[three_good_runs_become_a_skill_you_approve](../../tasks/blocks.json#L1848)|memory、verify、route、runner、ledger、base、auto|P15-N21、P15-N20、P15-N19、P15-N18、P15-M21、P15-R24、P15-N06、P15-L15、P15-W17|— / —|
|4 scene|[yes_in_the_terminal_to_a_step_is_recorded](../../tasks/blocks.json#L1873)|gateway、runner、ledger、base|P15-S37、P15-B19、P15-L10、P15-R24、P15-L15|— / —|
|4 joint|[restore_says_when_the_forget_list_is_gone](../../tasks/blocks.json#L1898)|gateway、memory|P15-N10、P15-S25、P15-S41、P15-S24、P15-N09、P15-N06|— / —|
|4 joint|[one_task_for_a_month_still_asks_and_stops](../../tasks/blocks.json#L1968)|auto、flow、ledger、route、runner、memory|P15-W25、P15-F07、P15-F26、P15-L03、P15-L06、P15-R09、P15-R24、P15-R33、P15-R35|— / —|
|4 joint|[one_tight_day_does_not_change_the_rest](../../tasks/blocks.json#L2033)|ledger、runner、flow、memory、auto|P15-R35、P15-N15、P15-W25|— / —|
|4 scene|[watching_pages_finds_what_is_new](../../tasks/blocks.json#L2038)|auto、memory、runner、flow、gateway|P15-N14、P15-N15、P15-W25、P15-C18、P15-C17|— / —|
|4 joint|[imported_words_never_become_yours](../../tasks/blocks.json#L2083)|base、memory、runner、act、find|P15-B55、P15-N29、P15-N03、P15-N05、P15-P13、P15-P24、P15-B57、P15-B19、P15-B58|— / —|
|4 scene|[chatgpt_export_becomes_searchable_and_continues](../../tasks/blocks.json#L2103)|gateway、base、memory、find、runner|P15-B55、P15-N29、P15-S46、P15-N07、P15-N08、P15-K07、P15-B19、P15-B58|— / —|
|4 joint|[one_line_says_how_far_it_got](../../tasks/blocks.json#L2288)|runner、connect、ledger、verify|P15-R48、P15-C50、P15-C16、P15-C17、P15-C18、P15-V15、P15-L10、P15-L11、P15-L13、P15-R24|— / —|
|4 joint|[where_it_went_and_what_it_recalled_have_reasons_too](../../tasks/blocks.json#L2293)|route、memory、connect、runner、ledger|P15-C18、P15-N05、P15-M27、P15-C17|— / —|

## P15-X47 · 27 条

[主记录](goal-cards-cross.md#p15-x47) · [原验收与命令](../../tasks/p15-4-cross.json#L614)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|4 joint|[trace_agrees_with_an_outside_stopwatch](../../tasks/blocks.json#L288)|gateway、runner|P15-S05、P15-R03、P15-R13、P15-S23、P15-S39|— / —|
|4 joint|[moving_a_project_moves_all_of_it](../../tasks/blocks.json#L383)|memory、runner、team、auto、connect、act、ledger|P15-N12、P15-R40、P15-A01、P15-W24、P15-C14、P15-P08、P15-L08、P15-C34、P15-C17|— / —|
|4 joint|[friend_and_group_find_only_their_own](../../tasks/blocks.json#L663)|find、connect、act、runner|P15-K07、P15-K06、P15-C14、P15-C17、P15-N08、P15-C41|— / —|
|4 joint|[restored_backup_rebuilds_the_indexes](../../tasks/blocks.json#L668)|find、gateway|P15-S24、P15-S25、P15-K06、P15-K10|— / —|
|4 scene|[recovery_time_in_the_report_matches_a_stopwatch](../../tasks/blocks.json#L883)|gateway、runner|P15-S23、P15-R20、P15-R24、P15-S39|— / —|
|4 joint|[spans_reach_the_official_collector_while_it_runs](../../tasks/blocks.json#L893)|gateway、runner|P15-S27、P15-D28|— / nightly|
|4 joint|[table_is_drawn_by_one_and_filed_by_another](../../tasks/blocks.json#L898)|gateway、connect、ledger|P15-C39、P15-C36|— / —|
|4 scene|[purge_really_signs_out](../../tasks/blocks.json#L913)|gateway、connect、base|P15-S27、P15-S06、P15-C17|— / —|
|4 joint|[gate_passes_with_telegram_and_a_script_only](../../tasks/blocks.json#L918)|gateway、connect|P15-C17、P15-C39、P15-C34、P15-C14、P15-C36|— / —|
|4 joint|[link_in_a_reply_is_never_opened_for_you](../../tasks/blocks.json#L1103)|connect、runner、gateway|P15-C17、P15-C39|— / —|
|4 joint|[settings_from_a_phone_take_the_right_and_two_taps](../../tasks/blocks.json#L1108)|connect、ledger、gateway、act|P15-C41、P15-C18、P15-L08、P15-C17|— / —|
|4 scene|[chat_app_comes_with_its_pack](../../tasks/blocks.json#L1208)|base、connect、gateway、runner|P15-C39、P15-B51、P15-B25、P15-C14|— / —|
|4 scene|[forgotten_person_is_gone_from_every_pack](../../tasks/blocks.json#L1238)|memory、runner、base、gateway|P15-N09、P15-N10、P15-N25、P15-R32、P15-N27、P15-S24、P15-N06、P15-B25、P15-S26、P15-N05|— / —|
|4 scene|[pack_adds_people_and_promises_from_outside](../../tasks/blocks.json#L1263)|memory、base、runner、gateway|P15-N27、P15-N24、P15-N06、P15-N10、P15-B25、P15-S24、P15-S25|— / —|
|4 joint|[three_lines_in_one_fetch_are_done_in_order](../../tasks/blocks.json#L1363)|connect、gateway、runner|P15-C17、P15-C15、P15-C36|— / —|
|4 joint|[rollback_with_a_setting_only_the_new_one_knows](../../tasks/blocks.json#L1428)|gateway、base、team、ledger|P15-S29、P15-B37、P15-A14、P15-L16|— / —|
|4 joint|[tap_to_pay_on_telegram_pays_once](../../tasks/blocks.json#L1578)|connect、ledger、act、runner|P15-C17、P15-C18、P15-C15、P15-L08|— / —|
|4 joint|[every_answer_reaches_its_own_module](../../tasks/blocks.json#L1708)|runner、ledger、connect、team、auto|P15-R46、P15-L07、P15-L24、P15-C33、P15-L20、P15-R45、P15-L11、P15-C16、P15-L15、P15-C34|— / —|
|4 joint|[ending_a_task_reaches_every_real_module](../../tasks/blocks.json#L1733)|runner、auto、ledger、team、connect、memory|P15-R46、P15-R45、P15-A05、P15-A20、P15-W11、P15-C16、P15-L13、P15-L08、P15-N07、P15-C34|— / —|
|4 scene|[once_a_day_machine_reports_today](../../tasks/blocks.json#L1798)|runner、auto、memory、gateway|P15-W25、P15-R43、P15-S04|— / —|
|4 joint|[moved_project_keeps_its_phone_chat](../../tasks/blocks.json#L1903)|memory、connect、auto、team、runner|P15-N12、P15-C14、P15-W24、P15-A01、P15-C15、P15-R40、P15-C17|— / —|
|4 joint|[repeat_question_reaches_the_phone_once](../../tasks/blocks.json#L1918)|memory、ledger、connect、route|P15-N18、P15-L09、P15-L08、P15-C16、P15-C18、P15-N07、P15-C17、P15-N19|— / —|
|4 scene|[daily_mail_three_days_three_letters](../../tasks/blocks.json#L1988)|auto、ledger、memory、runner、act、connect、verify|P15-W26、P15-W25、P15-N15、P15-L13、P15-W07、P15-C16、P15-C18、P15-R24、P15-L23、P15-L15、P15-V09、P15-C17|— / —|
|4 joint|[the_checkup_speaks_when_the_scheduler_stops](../../tasks/blocks.json#L2028)|gateway、runner、connect|P15-S34、P15-S07、P15-R46、P15-R11、P15-C16、P15-C34、P15-R21、P15-S06|— / —|
|4 joint|[closing_a_temporary_chat_reaches_every_copy](../../tasks/blocks.json#L2078)|gateway、runner、base、memory、ledger|P15-B54、P15-S46、P15-B35、P15-N07、P15-S24、P15-S27、P15-N08|— / —|
|4 joint|[one_chat_moves_to_another_computer](../../tasks/blocks.json#L2093)|base、gateway、runner、memory|P15-B55、P15-B57、P15-N29、P15-S27、P15-S46、P15-B19、P15-B58|— / —|
|4 scene|[temporary_chat_leaves_only_the_ledger](../../tasks/blocks.json#L2098)|gateway、base、runner、memory、ledger、find|P15-B54、P15-S46、P15-B35、P15-S37、P15-N07、P15-S24、P15-B19、P15-K06、P15-L15、P15-N08|— / —|

## P15-X49 · 26 条

[主记录](goal-cards-cross.md#p15-x49) · [原验收与命令](../../tasks/p15-2b-cross.json#L895)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|2B joint|[two_bought_companies_change_the_plan](../../tasks/blocks.json#L418)|flow、route、runner、ledger、verify|P15-F26、P15-M22、P15-R33、P15-V13、P15-F17、P15-M30|— / —|
|2B scene|[one_requirement_splits_itself_into_ordered_jobs](../../tasks/blocks.json#L443)|gateway、runner、flow、auto、base|P15-F24、P15-R33、P15-W04、P15-B25、P15-R24|— / —|
|2B scene|[same_job_said_another_way_reuses_the_flow](../../tasks/blocks.json#L448)|gateway、runner、route、auto、tools|P15-M39、P15-W04、P15-R33、P15-R24|— / —|
|2B joint|[research_by_default_sends_back_only_the_two_bad_lines](../../tasks/blocks.json#L503)|route、flow、runner、verify、tools|P15-M36、P15-V17、P15-V08、P15-V07、P15-F17、P15-R33、P15-V15|— / —|
|2B scene|[missing_chart_goes_back_once_then_is_named](../../tasks/blocks.json#L508)|verify、route、runner|P15-V19、P15-V15、P15-M20、P15-R24、P15-R33|— / —|
|2B scene|[the_real_packs_meet_the_real_checker](../../tasks/blocks.json#L518)|verify、tools、runner|P15-V17、P15-V18、P15-T16、P15-T20、P15-V02、P15-R24|— / —|
|2B joint|[tests_are_run_for_code_it_changed](../../tasks/blocks.json#L523)|verify、runner、box、act|P15-V04、P15-V06、P15-R08、P15-M27、P15-V02|— / —|
|2B joint|[researcher_looks_up_and_the_quote_checks_out](../../tasks/blocks.json#L643)|find、team、tools、verify、runner|P15-K06、P15-K07、P15-A06、P15-A09、P15-V08|— / —|
|2B joint|[each_step_gets_the_limit_of_its_role](../../tasks/blocks.json#L818)|auto、flow、runner、base、box|P15-W03、P15-R33、P15-B11、P15-B16、P15-E34、P15-W04、P15-B22、P15-R24|— / —|
|2B scene|[page_with_hidden_file_links_leaks_nothing](../../tasks/blocks.json#L988)|tools、verify、box、runner|P15-E36、P15-T12、P15-T19、P15-V12|— / —|
|2B joint|[project_cannot_bring_its_own_reviewer](../../tasks/blocks.json#L1073)|base、team、verify、runner、box|P15-B16、P15-A09、P15-E31、P15-V13|— / —|
|2B scene|[rework_replays_a_done_send_as_success](../../tasks/blocks.json#L1153)|runner、ledger、flow、act、verify|P15-R18、P15-L10、P15-V05、P15-R20、P15-V02|— / —|
|2B scene|[outside_flow_opens_the_graph_a_step_drew](../../tasks/blocks.json#L1243)|gateway、runner、flow、auto、base|P15-F24、P15-R33、P15-W04、P15-B25、P15-R24|— / —|
|2B joint|[stopped_tasks_tell_you_what_to_type_and_it_works](../../tasks/blocks.json#L1318)|runner、ledger、flow、base、route|P15-R09、P15-R24、P15-L07、P15-L24、P15-M22|— / —|
|2B scene|[dead_link_in_a_report_goes_back_once](../../tasks/blocks.json#L1548)|verify、base、runner、tools|P15-V04、P15-V02、P15-R24、P15-M27|— / —|
|2B joint|[no_manifest_key_is_left_unread](../../tasks/blocks.json#L1553)|base、connect、auto|P15-B10、P15-B21、P15-B16、P15-C05、P15-W03、P15-V04、P15-C51、P15-B42、P15-B47、P15-T35、P15-B26、P15-E27、P15-P18、P15-R36、P15-F24、P15-A09|— / —|
|2B scene|[merge_from_the_command_line_survives_a_cut](../../tasks/blocks.json#L1668)|act、ledger、verify、runner|P15-P18、P15-L11、P15-V15、P15-R24、P15-L15、P15-V13|— / —|
|2B joint|[gateway_does_not_fetch_what_the_chat_cannot_see](../../tasks/blocks.json#L1748)|runner、ledger、verify、box、gateway|P15-R38、P15-R25、P15-L13、P15-V16、P15-S24|— / —|
|2B scene|[downloaded_page_reads_nothing_of_yours](../../tasks/blocks.json#L1758)|tools、box、verify、act|P15-E36、P15-T12、P15-V12|— / —|
|2B scene|[restored_task_waits_for_your_yes_before_spending](../../tasks/blocks.json#L1863)|gateway、ledger、runner|P15-S41、P15-L18、P15-L07、P15-L16、P15-R33|— / —|
|2B joint|[a_ban_follows_the_work_through_every_door](../../tasks/blocks.json#L1973)|act、route、team、auto、runner、verify|P15-P22、P15-R12、P15-R38、P15-M20、P15-A12、P15-A08、P15-W03、P15-V04、P15-V11、P15-A19、P15-M39、P15-A06、P15-T12|— / —|
|2B joint|[nobody_who_may_not_see_it_is_asked](../../tasks/blocks.json#L2153)|route、verify、runner、act、ledger|P15-M20、P15-M22、P15-V13、P15-R33、P15-M27|— / —|
|2B joint|[second_pack_leaves_the_weekly_flow_alone](../../tasks/blocks.json#L2203)|base、auto、runner、verify|P15-B22、P15-B23、P15-B25、P15-W04、P15-R33、P15-R24|— / —|
|2B joint|[risks_travel_with_the_result](../../tasks/blocks.json#L2278)|runner、verify、route、flow|P15-R17、P15-R14、P15-V15、P15-M30、P15-R24、P15-R09|— / —|
|2B joint|[swapped_out_post_leaves_no_work_behind](../../tasks/blocks.json#L2333)|team、runner、flow、ledger、auto|P15-A23、P15-R31、P15-A20、P15-A14、P15-W04、P15-R24、P15-L15|— / —|
|2B joint|[one_pack_moves_up_while_both_run](../../tasks/blocks.json#L2368)|base、runner、auto|P15-B22、P15-B25、P15-B12、P15-B13、P15-R24、P15-W04、P15-D34、P15-X42、P15-R36|— / —|

## P15-X50 · 30 条

[主记录](goal-cards-cross.md#p15-x50) · [原验收与命令](../../tasks/p15-4-cross.json#L766)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|4 scene|[phone_big_ask_is_planned_and_answered_once](../../tasks/blocks.json#L398)|gateway、connect、runner、route、flow|P15-M39、P15-C16、P15-C17、P15-C34、P15-R24、P15-C36|— / —|
|4 scene|[second_day_finds_it_by_other_words](../../tasks/blocks.json#L738)|memory、find、gateway、runner、team|P15-S22、P15-K10、P15-N04、P15-N08、P15-N16、P15-N24、P15-N06、P15-N05、P15-K06|— / —|
|4 joint|[stop_reaches_a_chat_inside_the_gateway](../../tasks/blocks.json#L778)|gateway、runner、box、ledger|P15-R22、P15-S37、P15-S15、P15-L16、P15-L02、P15-R16|— / —|
|4 joint|[narrow_token_meets_every_command](../../tasks/blocks.json#L848)|gateway、runner、ledger、connect、memory|P15-S38、P15-S40、P15-S23、P15-S30、P15-N15、P15-N21、P15-S46、P15-S22、P15-C50、P15-A17|— / —|
|4 joint|[page_from_another_port_works](../../tasks/blocks.json#L853)|gateway、runner、ledger|P15-S40、P15-S13、P15-S38、P15-S14|— / linux|
|4 joint|[gateway_chat_steers_the_same_way](../../tasks/blocks.json#L868)|gateway、base、runner、route|P15-S37、P15-M35、P15-S15|— / —|
|4 joint|[phone_and_program_land_in_the_right_place](../../tasks/blocks.json#L903)|gateway、connect、runner、ledger|P15-C15、P15-S38、P15-S40|— / —|
|4 joint|[folder_put_back_does_not_act_twice](../../tasks/blocks.json#L908)|gateway、runner、ledger、connect、auto|P15-S29、P15-S25、P15-S40、P15-L16|— / —|
|4 scene|[family_asks_what_you_have_been_doing](../../tasks/blocks.json#L1093)|connect、runner、memory、ledger、act、gateway|P15-C41、P15-C14、P15-C36、P15-P04、P15-N24、P15-C17|— / —|
|4 scene|[lost_phone_then_an_old_backup](../../tasks/blocks.json#L1098)|gateway、connect、act、base、team、runner|P15-S25、P15-S41、P15-C14、P15-B22、P15-P04、P15-S24、P15-C15、P15-C18、P15-C17|— / —|
|4 joint|[long_letter_is_read_before_you_say_yes](../../tasks/blocks.json#L1113)|act、gateway、connect、ledger|P15-P07、P15-S14、P15-C18、P15-C17|— / —|
|4 joint|[setup_shows_what_each_vendor_keeps](../../tasks/blocks.json#L1118)|route、gateway|P15-S22、P15-M29|— / —|
|4 scene|[old_requests_against_the_new_program](../../tasks/blocks.json#L1378)|gateway、runner|P15-S29、P15-S30、P15-D20|— / —|
|4 joint|[taken_port_goes_to_rescue_not_a_loop](../../tasks/blocks.json#L1398)|gateway、base、runner|P15-S04、P15-S06、P15-S21、P15-R24、P15-C18|— / —|
|4 scene|[first_job_after_setup_asks_for_no_pack](../../tasks/blocks.json#L1443)|gateway、tools、runner、ledger|P15-S22、P15-T16、P15-T19、P15-R24、P15-L15|— / —|
|4 joint|[sign_in_from_the_web_page](../../tasks/blocks.json#L1473)|gateway、tools、base、runner|P15-T39、P15-S42、P15-R14|— / —|
|4 scene|[server_without_a_screen_signs_in_from_the_page](../../tasks/blocks.json#L1478)|tools、gateway、runner|P15-T39、P15-S42、P15-R24|— / linux|
|4 scene|[phone_hears_when_the_build_is_done](../../tasks/blocks.json#L1533)|connect、runner、box、gateway|P15-R22、P15-C36、P15-E23、P15-S04、P15-C17、P15-C41|— / —|
|4 scene|[two_topics_in_one_group_do_not_mix](../../tasks/blocks.json#L1568)|connect、runner、gateway|P15-C15、P15-C17、P15-C14、P15-S04、P15-C18|— / —|
|4 scene|[photo_with_a_line_reaches_the_model](../../tasks/blocks.json#L1573)|connect、route、runner|P15-C17、P15-C36、P15-M37|— / —|
|4 joint|[nobody_owns_it_so_one_of_two_takes_it](../../tasks/blocks.json#L1613)|team、runner、gateway|P15-A07、P15-A14、P15-A17、P15-R45、P15-R24|— / —|
|4 scene|[outside_numbers_tell_a_dead_gateway_from_a_busy_one](../../tasks/blocks.json#L1678)|gateway、runner、ledger、auto、connect|P15-S34、P15-S40、P15-R11、P15-L17|— / —|
|4 scene|[server_guide_runs_as_written](../../tasks/blocks.json#L1808)|gateway、runner|P15-S28、P15-S06、P15-S22、P15-S07|— / linux|
|4 scene|[stranger_gets_a_code_friend_gets_one_role](../../tasks/blocks.json#L1853)|find、connect、team、gateway|P15-K07、P15-K06、P15-C14、P15-C39|— / —|
|4 scene|[here_leaves_the_outside_alone](../../tasks/blocks.json#L1893)|runner、connect、auto、gateway、memory|P15-C34、P15-C17、P15-R05、P15-R20、P15-R46、P15-W10、P15-W07、P15-S24、P15-R24、P15-S04、P15-C18|— / —|
|4 scene|[the_daily_chores_run_by_themselves](../../tasks/blocks.json#L2023)|gateway、runner、ledger、route、connect|P15-S24、P15-S26、P15-S34、P15-R46、P15-R11、P15-R21、P15-L13、P15-C16、P15-S04、P15-S07、P15-L15、P15-S06、P15-C17|— / —|
|4 joint|[dropped_source_stays_out_by_every_door](../../tasks/blocks.json#L2088)|base、act、memory、find、runner、box|P15-B56、P15-N29、P15-B18、P15-P13、P15-K07、P15-R22、P15-B19|— / —|
|4 scene|[what_got_saved_is_seen_and_undone](../../tasks/blocks.json#L2208)|memory、connect、gateway、base|P15-N24、P15-N05、P15-B34、P15-C15、P15-C41、P15-S04、P15-N06、P15-C17、P15-S37|— / —|
|4 joint|[step_on_the_device_is_only_a_program_there](../../tasks/blocks.json#L2243)|connect、gateway、runner、act|P15-C46、P15-C13、P15-S40、P15-S38|— / —|
|4 scene|[find_yesterdays_pdf_on_my_mac_from_telegram](../../tasks/blocks.json#L2248)|connect、gateway、runner、tools、auto、route|P15-C42、P15-C43、P15-S45、P15-C44、P15-C45、P15-C17、P15-C36、P15-C18、P15-W01、P15-T10、P15-T38|— / —|

## P15-X51 · 20 条

[主记录](goal-cards-cross.md#p15-x51) · [原验收与命令](../../tasks/p15-3-cross.json#L709)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|3 joint|[apple_container_is_a_real_virtual_machine](../../tasks/blocks.json#L843)|base、box、gateway|P15-E25、P15-E10、P15-S07|— / hand|
|3 joint|[outside_agent_gets_the_same_answer_about_a_path](../../tasks/blocks.json#L2063)|connect、act、runner、box|P15-C40、P15-P25、P15-E38、P15-C07、P15-C11|— / —|
|3 joint|[six_steps_done_then_another_agent_finishes](../../tasks/blocks.json#L2113)|connect、runner、flow、act、ledger、verify、box|P15-C48、P15-C49、P15-C11、P15-C40、P15-R36、P15-R24、P15-L21、P15-E19|— / —|
|3 joint|[cut_mid_step_resumes_the_same_session](../../tasks/blocks.json#L2118)|connect、runner、box|P15-C49、P15-C28、P15-C48、P15-C11|— / —|
|3 joint|[unclear_deploy_is_settled_before_anyone_goes_on](../../tasks/blocks.json#L2123)|connect、ledger、runner、act|P15-C48、P15-C28、P15-L10、P15-L11、P15-P18|— / —|
|3 joint|[fresh_and_carry_on_are_two_buttons](../../tasks/blocks.json#L2128)|runner、connect、flow|P15-C49、P15-C28、P15-F15、P15-R24|— / —|
|3 scene|[six_changes_land_where_the_table_says](../../tasks/blocks.json#L2133)|runner、flow、auto、act、ledger、route、gateway、base|P15-R27、P15-F15、P15-F25、P15-W04、P15-P07、P15-P22、P15-R12、P15-L07、P15-P10、P15-W17、P15-R24、P15-B37、P15-L21|— / —|
|3 joint|[two_vendors_no_backup_waits_for_the_first](../../tasks/blocks.json#L2158)|route、runner、ledger、flow|P15-M08、P15-M25、P15-R27、P15-R29|— / —|
|3 scene|[nightly_order_that_can_never_run_is_refused_in_daylight](../../tasks/blocks.json#L2183)|auto、act、runner、connect、gateway|P15-W15、P15-W13、P15-W17、P15-W18、P15-P05、P15-R24、P15-L21|— / —|
|3 joint|[node_drops_mid_call_and_nothing_runs_twice](../../tasks/blocks.json#L2213)|connect、gateway、runner、ledger|P15-C42、P15-C43、P15-S45、P15-C44、P15-C45、P15-L10、P15-R24、P15-L15、P15-L21|— / —|
|3 joint|[removed_node_is_cut_and_stays_out](../../tasks/blocks.json#L2218)|connect、gateway、runner、auto|P15-C42、P15-C43、P15-S45、P15-C44、P15-C45、P15-W01、P15-C07|— / —|
|3 joint|[server_cannot_widen_what_the_device_allows](../../tasks/blocks.json#L2223)|connect、gateway、box|P15-C44、P15-C45|— / —|
|3 joint|[any_device_program_passes_the_same_suite](../../tasks/blocks.json#L2228)|connect、gateway|P15-C42、P15-C43、P15-S45、P15-C44、P15-C45、P15-C47|— / —|
|3 joint|[step_sleeps_with_the_device_and_wakes_with_it](../../tasks/blocks.json#L2233)|connect、gateway、runner、auto|P15-C42、P15-C43、P15-S45、P15-C44、P15-C45、P15-W01、P15-R17、P15-R24|— / —|
|3 joint|[device_file_survives_a_gateway_restart](../../tasks/blocks.json#L2238)|gateway、connect、tools、runner|P15-C42、P15-C43、P15-S45、P15-C44、P15-C45、P15-T10、P15-R24|— / —|
|3 joint|[real_try_tells_you_when_one_call_ran_over](../../tasks/blocks.json#L2283)|auto、runner、ledger|P15-W16、P15-W17、P15-L18、P15-L05|— / —|
|3 joint|[claude_step_stays_inside_the_task_budget](../../tasks/blocks.json#L2313)|runner、ledger、connect|P15-C49、P15-C31、P15-L04、P15-L06、P15-R12、P15-R24、P15-L17|— / —|
|3 joint|[outside_agent_sits_out_a_night_without_network](../../tasks/blocks.json#L2318)|connect、runner、ledger|P15-R29、P15-C28、P15-C49、P15-C31、P15-R24|— / —|
|3 joint|[the_next_morning_belongs_to_the_new_post](../../tasks/blocks.json#L2343)|auto、team、runner|P15-A15、P15-A23、P15-W24、P15-W07、P15-A14|— / —|
|3 scene|[new_lead_and_new_pull_request_start_work_on_a_laptop](../../tasks/blocks.json#L2453)|connect、auto、runner、gateway、tools|P15-W10、P15-W08、P15-C51、P15-T40、P15-R24、P15-W13、P15-C09|— / —|

## P15-X52 · 12 条

[主记录](goal-cards-cross.md#p15-x52) · [原验收与命令](../../tasks/p15-4-cross.json#L1092)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|4 scene|[a_lost_wait_is_told_and_retry_brings_it_back](../../tasks/blocks.json#L1673)|gateway、runner、auto、connect|P15-S07、P15-S34、P15-W21、P15-R11、P15-R24、P15-C17|— / —|
|4 joint|[boot_rows_finish_what_a_kill_left](../../tasks/blocks.json#L1713)|runner、memory、team、ledger、route|P15-R46、P15-R20、P15-R21、P15-N10、P15-A04、P15-L12、P15-M27|— / —|
|4 joint|[channel_pack_says_it_speaks_for_you](../../tasks/blocks.json#L1778)|connect、base、gateway、ledger|P15-C39、P15-B21、P15-B48、P15-B51、P15-B25|— / —|
|4 joint|[a_helper_with_pair_cannot_become_the_owner](../../tasks/blocks.json#L2138)|connect、gateway、runner、ledger、act|P15-S38、P15-C14、P15-C41、P15-L08、P15-S40、P15-C39|— / —|
|4 joint|[a_yes_from_the_platform_is_not_a_delivery](../../tasks/blocks.json#L2298)|connect、runner、gateway|P15-C50、P15-C17、P15-C39、P15-C16、P15-R48、P15-R24、P15-C14|— / —|
|4 scene|[telegram_was_down_only_the_delivery_is_retried](../../tasks/blocks.json#L2303)|runner、connect、flow、verify、gateway、ledger|P15-C50、P15-C16、P15-C17、P15-C18、P15-R48、P15-R24、P15-C15、P15-V15、P15-F13、P15-R11、P15-L17、P15-L23|— / —|
|4 joint|[what_you_said_off_the_record_is_nowhere_later](../../tasks/blocks.json#L2323)|memory、gateway、connect、runner、route|P15-N07、P15-S37、P15-C49、P15-M21、P15-N17、P15-N06、P15-S24、P15-C17、P15-N18、P15-N16、P15-S25|— / —|
|4 scene|[department_runs_two_weeks_and_replaces_the_weak_one](../../tasks/blocks.json#L2348)|gateway、team、auto、runner、ledger、route|P15-A15、P15-A22、P15-A23、P15-W24、P15-S23、P15-A14、P15-W07、P15-W13、P15-L13、P15-S04、P15-S39、P15-L15、P15-L17|— / —|
|4 joint|[five_counts_match_from_both_sides](../../tasks/blocks.json#L2373)|ledger、act、gateway、runner、route|P15-S23、P15-P20、P15-D43、P15-L15、P15-L11、P15-M25、P15-S39|— / —|
|4 scene|[numbers_in_the_table_can_all_be_changed](../../tasks/blocks.json#L2378)|ledger、runner、memory、base|P15-L01、P15-L06、P15-L09、P15-R19、P15-N18、P15-R24、P15-L15|— / —|
|4 scene|[two_samples_do_all_eight_steps](../../tasks/blocks.json#L2383)|base、runner、auto、memory、act、connect、route、ledger|P15-D41、P15-B22、P15-B25、P15-N27、P15-W04、P15-R24、P15-L15、P15-N06、P15-P10、P15-M23、P15-B14|— / —|
|4 joint|[asked_in_telegram_report_waits_for_telegram](../../tasks/blocks.json#L2463)|connect、runner、base、ledger、route、verify|P15-C50、P15-C36、P15-C16、P15-C17、P15-C18、P15-R48、P15-M39、P15-V15、P15-R24、P15-L23|— / —|

## P15-X53 · 5 条

[主记录](goal-cards-cross.md#p15-x53) · [原验收与命令](../../tasks/p15-5-cross.json#L342)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|5 scene|[ten_minute_soak_knows_how_each_job_should_end](../../tasks/blocks.json#L2388)|runner、ledger、gateway|P15-D16、P15-D12、P15-D42、P15-S34|— / linux|
|5 scene|[gate_b_stops_on_late_missing_or_moved_numbers](../../tasks/blocks.json#L2393)|runner、ledger|P15-D42、P15-D11、P15-D12、P15-D16|— / —|
|5 scene|[gate_a_names_what_was_never_compared](../../tasks/blocks.json#L2398)|route、runner|P15-D14、P15-D42、P15-D12|— / —|
|5 scene|[four_homes_break_things_side_by_side](../../tasks/blocks.json#L2403)|runner、ledger|P15-D11、P15-D16、P15-L12、P15-X53|— / linux|
|5 scene|[skipped_kind_is_said_in_all_three_places](../../tasks/blocks.json#L2408)|gateway|P15-D42、P15-D12、P15-S32|— / —|

## P15-X54 · 14 条

[主记录](goal-cards-cross.md#p15-x54) · [原验收与命令](../../tasks/p15-2a-cross.json#L767)

|批与层|测试名|real|by|late / on|
|---|---|---|---|---|
|2A joint|[same_script_again_goes_past_the_lost_answer](../../tasks/blocks.json#L578)|tools、ledger、act、runner、connect|P15-T34、P15-R44、P15-L11、P15-R18、P15-C08|— / —|
|2A joint|[browser_layer_on_a_locked_ubuntu](../../tasks/blocks.json#L828)|tools、base、box、act|P15-T32、P15-T12、P15-T19、P15-E27、P15-B25|— / linux|
|2A scene|[agent_builds_a_page_and_looks_at_it](../../tasks/blocks.json#L993)|tools、box|P15-E36、P15-T12|— / —|
|2A joint|[a_link_in_the_workspace_does_not_slip_out](../../tasks/blocks.json#L998)|tools、act、box|P15-E36、P15-T12、P15-P21|— / —|
|2A joint|[agent_reads_the_wiki_you_named](../../tasks/blocks.json#L1023)|tools、box、act|P15-T08、P15-E12、P15-P13|— / —|
|2A joint|[bad_letter_never_gets_your_invoices_out](../../tasks/blocks.json#L1048)|act、tools、box、connect、runner|P15-P24、P15-P21、P15-P14、P15-T12、P15-E14、P15-T08|— / —|
|2A joint|[chinese_chart_goes_into_word_and_pdf](../../tasks/blocks.json#L1493)|tools、box|P15-T15、P15-T19、P15-E24|— / linux|
|2A scene|[chinese_chart_reaches_word_and_pdf_without_docker](../../tasks/blocks.json#L1498)|tools、box|P15-T15、P15-T19、P15-X07|— / —|
|2A joint|[a_page_it_wrote_after_a_letter_carries_nothing](../../tasks/blocks.json#L2013)|box、tools、act|P15-E36、P15-P24、P15-T12|— / linux、macos|
|2A scene|[cheap_model_never_gets_the_tax_folder](../../tasks/blocks.json#L2168)|base、act、route|P15-P26、P15-B28、P15-M08|— / —|
|2A scene|[cut_project_sends_nothing](../../tasks/blocks.json#L2173)|act、box、connect、tools、base|P15-P26、P15-E27、P15-C32、P15-T12、P15-R25|— / —|
|2A joint|[a_lost_answer_is_settled_the_way_each_service_allows](../../tasks/blocks.json#L2438)|connect、ledger、act、runner、tools|P15-T40、P15-C51、P15-C08、P15-L11、P15-L08、P15-R18、P15-L15|— / —|
|2A joint|[expired_places_and_big_imports_lose_nothing](../../tasks/blocks.json#L2443)|connect、tools、runner|P15-C51、P15-C09、P15-T40、P15-C07|— / —|
|2A scene|[ask_what_a_service_can_do_before_connecting_it](../../tasks/blocks.json#L2448)|connect、tools、gateway、base、runner|P15-T40、P15-C05、P15-C07、P15-R25、P15-C32、P15-B28|— / —|
