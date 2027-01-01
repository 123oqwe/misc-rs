# find · 12 张主记录

[首页](goal.md) · [字段规则与全卡索引](goal-index.md) · [执行模板](goal-execute.md) · [依赖](goal-schedule.md) · [专题](goal-components.md)

取 c5a21d0。条目中的“验收差异”是审议编号，纠正文义优先沿用原例，提议增量未生效。按原文件内 cases 从 1 开始，施工一栏左边为步骤，右边为用例位置，✓ 为原 expect: pass。点原件看完整输入和步骤，不以转述重写期望。

### P15-K01

**小试验 T19，本机小模型跑不跑得动、许可证清不清楚** · 批 1 · 无 kind · M · 24 轮 · 选替 · [原件 L6](../../tasks/p15-1-find.json#L6) · 原批 1

- 设计 [模块 15.3](10-modules.md#L1339)，[读](../../tasks/p15-1-find.json#L18) `find-2-1`、`find-2-2`、`04-12`、`00-3`。K-5 里怎么挑、K-6 的打包脚本和测试用的样本。两个候选模型在五个平台真跑一遍。造一个运算种类一样的小号模型进仓库，CI 不联网靠它。
- 卡约 五目标实测分词、向量、吞吐与内存，按许可证和可运行性选型。拒绝 只凭单平台最快值选取来源不清模型。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 11 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) FIND-01。片 find-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　切词只对仓库里那 200 句对，少见的字、合起来的音标、连着的表情切错。用 `a_target_where_both_are_too_slow_is_named` 锁住“照结果写 ADR-0032，改 tools/trial/embed/，那一台再跑一遍。另一份，五台上两个都不过”的实际结果。与 `five_targets_build_with_the_model_runner` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 只凭单平台最快值选取来源不清模型 仍能过，重开此卡断言与实跑证据。

- 等 P15-D01。隐式等 P15-G01、P15-G02、P15-G03、P15-G04。解锁 P15-D36、P15-G05、P15-K04、P15-K09、P15-X06。
- [上游](../../tasks/p15-1-find.json#L71) `rten`、`trial.yml` ← P15-D01、`打包脚本只用标准库。官方的编号和参考向量在手动作业里由官方库算好存下来`、`两个候选模型都用上游发布的文件，原样不改`。直接使用者 P15-K09、P15-K04。
- 写集 owns `tools/trial/embed/Cargo.toml`、`tools/trial/embed/Cargo.lock`、`tools/trial/embed/src/main.rs`、`tools/make_search_model.py`。edits `docs/03-adr/0032-p15-dependencies.md`。tests `tools/tests/test_make_search_model.py`、`tests/data/find/tiny/model.onnx`、`tests/data/find/tiny/tokens.bin`、`tests/data/find/tiny/model.toml`、`tests/data/find/tiny/LICENSE`、`tests/data/find/tiny/vectors.json`、`tests/data/find/tokens.jsonl`、`tests/data/find/tokens.bin`、`tests/data/find/vectors_real.json`。[change](../../tasks/p15-1-find.json#L76) 1 项，[write](../../tasks/p15-1-find.json#L78) 4 项。
- 整卡附项 [job](../../tasks/p15-1-find.json#L93) 3、[bad_samples](../../tasks/p15-1-find.json#L7) 3、[runs](../../tasks/p15-1-find.json#L69) 5、[evidence](../../tasks/p15-1-find.json#L67) 1。[挑战 3](../../tasks/_p15-challenges.json#L252)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X06，逐条到期更早者从早。
- [施工](../../tasks/p15-1-find.json#L83) 1=9,10、2=6,7,8、3=11、4=1、5=2、6=3、7=4、8=5。[点名](../../tasks/p15-1-find.json#L19) 1 `five_targets_build_with_the_model_runner`、2 `official_token_ids_are_reproduced`、3 `vectors_match_the_reference_run`、4 `speed_and_memory_stay_inside_the_line`、5 `a_target_where_both_are_too_slow_is_named`、6 `license_and_origin_are_written_down`、7 `clear_license_comes_before_a_better_score`、8 `fewer_failed_targets_come_before_a_better_score`、9 `search_model_pack_can_be_rebuilt`、10 `changed_upstream_file_stops_the_build`、11 `tiny_model_uses_every_operator`。
- linux、macos、windows。红 `python3 -I tools/tests/test_make_search_model.py`。绿 同命令。

### P15-K02

**来源的口子、登记、合并** · 批 2A · 无 kind · M · 33 轮 · 扩替组控 · [原件 L94](../../tasks/p15-2a-find.json#L94) · 原批 2A

- 设计 [模块 15.1](10-modules.md#L1312)，[读](../../tasks/p15-2a-find.json#L106) `find-1-2`、`find-1-3`、`find-5`、`find-9`、`00-8-2`。K-2、K-3 的 Rust 那种和公共测试、K-16 到 K-18、K-32 的纯函数。
- 卡约 新来源与现有来源跑同套契约，按排名合并，点名来源时仍保留合理次序。拒绝 直接拼接不同量纲的来源原始分数。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 12 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) FIND-02。片 find-2A-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　名次从 0 数、同一条在一个名单里出现两次多加一回、拼段时贪心的方向反了，样例都过。用 `two_sources_with_one_name_refuse_to_start` 锁住“起 Runner”的实际结果。与 `source_that_only_searches_is_enough` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 直接拼接不同量纲的来源原始分数 仍能过，重开此卡断言与实跑证据。

- 等 P15-R37。隐式等 P15-G05。解锁 P15-K07、P15-T06、P15-X09。
- [上游](../../tasks/p15-2a-find.json#L162) `FindSource` ← P15-G05、`Twice` ← P15-R37、`async-trait`、`folder::sources` ← P15-G05。直接使用者 P15-K05、P15-K07、P15-T06、P15-K11、P15-M39、P15-N04、P15-N08。
- 写集 owns `crates/agent-std/src/find/fuse.rs`、`crates/agent-runner/src/find/mod.rs`、`crates/agent-runner/src/testkit/source_suite.rs`。edits `crates/agent-runner/src/extra.rs`。tests `crates/agent-std/tests/find/find_fuse.rs`、`crates/agent-runner/tests/find/find_door.rs`。[change](../../tasks/p15-2a-find.json#L167) 1 项，[write](../../tasks/p15-2a-find.json#L169) 3 项。
- 整卡附项 [benign](../../tasks/p15-2a-find.json#L158) 3、[evidence](../../tasks/p15-2a-find.json#L159) 1。[挑战 2](../../tasks/_p15-challenges.json#L253)。外环[主责 / by](goal-outer.md) 0 / 3。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-find.json#L173) 1=4,5,6、2=7,11,12、3=8,9,10、4=2,3、5=1。[点名](../../tasks/p15-2a-find.json#L107) 1 `every_source_passes_the_same_suite`、2 `source_that_only_searches_is_enough`、3 `two_sources_with_one_name_refuse_to_start`、4 `ranks_not_raw_scores_are_merged`、5 `exact_number_beats_close_meaning`、6 `ties_put_the_newer_first_and_never_flip`、7 `close_line_drops_only_meaning_hits`、8 `neighbours_are_joined_once`、9 `one_long_document_does_not_fill_the_page`、10 `naming_one_source_lifts_the_share`、11 `english_descriptions_are_found_from_chinese`、12 `english_question_order_is_not_hurt`。
- —。红 `cargo nextest run -p agent-std --features testkit --test find find_fuse:: && cargo nextest run -p agent-runner --features testkit --test find find_door::`。绿 同命令。

### P15-K03

**切词和切段** · 批 2A · 无 kind · M · 30 轮 · 组控 · [原件 L180](../../tasks/p15-2a-find.json#L180) · 原批 2A

- 设计 [模块 15.2](10-modules.md#L1326)，[读](../../tasks/p15-2a-find.json#L192) `find-3`、`find-1-1`、`memory-4-1`、`tools-10`。memory.md 4.1 的切词（全仓库一份）、K-11、K-12。
- 卡约 中日韩短词可命中，分段遵守自然边界，截短标题仍指向正确原文。拒绝 按字节截取多字节字符导致索引与查询不一致。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 14 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) FIND-01。片 find-2A-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `query_syntax_is_escaped` 锁住“strict 和 loose 两种模式依次查，&#42;、a:b、(x、NEAR(a b)、say "hi、AND OR NOT、空串、""、^x、-x、terms:abc”的实际结果。与 `loose_drops_common_words` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 按字节截取多字节字符导致索引与查询不一致 仍能过，重开此卡断言与实跑证据。

- 等 —。隐式等 P15-G05。解锁 P15-K05、P15-N02、P15-T04、P15-X09。
- [上游](../../tasks/p15-2a-find.json#L255) `rusqlite`、`英文、数字怎么分词归它，我们只管把中日韩文切成两个字`、`断段落只在字的边界断，不会切出半个字`、`DocKind` ← P15-G05。直接使用者 P15-K05、P15-K06、P15-T04、P15-N02、P15-N04、P15-N07、P15-N11。
- 写集 owns `crates/agent-std/src/find/terms.rs`、`crates/agent-std/src/find/chunk.rs`。tests `crates/agent-std/tests/find/find_terms.rs`、`crates/agent-std/tests/find/find_chunk.rs`。[change](../../tasks/p15-2a-find.json#L260) 0 项，[write](../../tasks/p15-2a-find.json#L261) 2 项。
- 整卡附项 [benign](../../tasks/p15-2a-find.json#L252) 2。[挑战 3](../../tasks/_p15-challenges.json#L254)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-find.json#L264) 1=1,2、2=3,5,4、3=6,7、4=11、5=10,13,9、6=12、7=14、8=8。[点名](../../tasks/p15-2a-find.json#L193) 1 `index_splits_cjk_into_bigrams`、2 `index_folds_width_and_case`、3 `query_builds_phrases_and_prefix`、4 `substring_3000_random`、5 `query_syntax_is_escaped`、6 `strict_requires_every_segment_loose_takes_any`、7 `loose_drops_common_words`、8 `words_are_cut_in_one_file_only`、9 `pieces_put_together_are_the_text`、10 `breaks_come_at_blank_lines_then_sentences`、11 `sections_are_named_by_page_heading_or_line`、12 `table_pieces_repeat_the_header`、13 `short_sections_stay_apart`、14 `header_is_short_and_keeps_name_and_date`。
- —。红 `cargo nextest run -p agent-std --features testkit --test find find_terms:: find_chunk::`。绿 同命令。

### P15-K04

**本机算向量** · 批 2A · 无 kind · L · 31 轮 · 选替控 · [原件 L274](../../tasks/p15-2a-find.json#L274) · 原批 2A

- 设计 [模块 15.3](10-modules.md#L1339)，[读](../../tasks/p15-2a-find.json#L286) `find-2-2`、`find-2-1`、`find-1-1`、`00-16`。K-5 的 builtin、off，K-8 到 K-10，切 token、载入、核对、排队、放掉、int8。floors.toml 先放估的数。
- 卡约 本地模型按需加载空闲释放，长文本截短后与官方向量对照，模型失效可退化。拒绝 首次启动就常驻加载模型且闲置不释放。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 12 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) FIND-01。片 find-2A-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　只在那 200 句上切得对，换别的字、合并次序相同时先合哪对就错。用 `a_changed_model_file_is_not_used` 锁住“各算一次。看 state”的实际结果。与 `a_question_jumps_the_queue` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 首次启动就常驻加载模型且闲置不释放 仍能过，重开此卡断言与实跑证据。

- 等 P15-K01。隐式等 P15-G05。解锁 P15-K05、P15-K10、P15-T05、P15-T06、P15-X09。
- [上游](../../tasks/p15-2a-find.json#L343) `rten`、`sha2`、`vectors.json` ← P15-K01、`wait_until` ← P15-G02、`rten 里崩了也只当没有模型`、`有人等着的排到后台前面。切 token 时挑下一对也用它`。直接使用者 P15-K05、P15-K10、P15-T05、P15-T06、P15-M39、P15-K12、P15-N16。
- 写集 owns `crates/agent-std/src/find/tokens.rs`、`crates/agent-std/src/find/embed.rs`、`crates/agent-std/src/find/floors.toml`。tests `crates/agent-std/tests/find/find_tokens.rs`、`crates/agent-std/tests/find/find_embed.rs`、`crates/agent-std/tests/find/os_model_embed.rs`。[change](../../tasks/p15-2a-find.json#L350) 0 项，[write](../../tasks/p15-2a-find.json#L351) 3 项。
- 整卡附项 [benign](../../tasks/p15-2a-find.json#L339) 2、[evidence](../../tasks/p15-2a-find.json#L340) 1。[挑战 4](../../tasks/_p15-challenges.json#L255)。外环[主责 / by](goal-outer.md) 0 / 3。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-find.json#L355) 1=1、2=3,11、3=2,10、4=9,6、5=4,5,8、6=7、7=12。[点名](../../tasks/p15-2a-find.json#L287) 1 `tokens_match_the_official_ones`、2 `tiny_model_gives_the_reference_vectors`、3 `int8_keeps_the_order`、4 `model_comes_on_first_use_and_goes_after_five_minutes`、5 `a_question_jumps_the_queue`、6 `a_changed_model_file_is_not_used`、7 `crash_inside_the_model_is_no_vector`、8 `slow_first_load_does_not_hold_the_question`、9 `no_model_answers_missing_and_off`、10 `too_long_text_is_cut_not_refused`、11 `model_with_a_line_and_one_without`、12 `real_model_matches_on_this_system`。
- linux、macos、windows。红 `cargo nextest run -p agent-std --features testkit --test find find_tokens:: find_embed:: os_model_embed::`。绿 同命令。

### P15-K05

**索引文件和后台** · 批 2A · 无 kind · L · 41 轮 · 删控复 · [原件 L364](../../tasks/p15-2a-find.json#L364) · 原批 2A

- 设计 [模块 15.4](10-modules.md#L1353)，[读](../../tasks/p15-2a-find.json#L376) `find-4`、`find-1-2`、`find-3`、`runner-1`、`00-16`。K-13、K-14、K-37。
- 卡约 先开放词索引再补向量，撤回期间迟到结果作废，磁盘拔出不清除已有索引。拒绝 向量计算完成时重新写入已被遗忘的文档。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 14 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) FIND-01。片 find-2A-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　只在点名的那两处断得开，别的提交点断了留下半份、多一份。用 `cut_between_pieces_and_vectors` 锁住“每次断了重开，读完”的实际结果。与 `touched_but_same_file_is_not_embedded_again` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 向量计算完成时重新写入已被遗忘的文档 仍能过，重开此卡断言与实跑证据。

- 等 P15-K03、P15-K04。隐式等 P15-G05。解锁 P15-K06、P15-K07、P15-N16、P15-X09。
- [上游](../../tasks/p15-2a-find.json#L439) `rusqlite`、`fs4`、`terms::index` ← P15-K03、`Embedder` ← P15-K04、`find::all` ← P15-K02、`watches` ← P15-R46。非前置引用 P15-K02 现在有哪几路只问它。测试换成假的。直接使用者 P15-K07、P15-K08、P15-N09。
- 写集 owns `crates/agent-runner/src/find/index.rs`、`crates/agent-runner/src/find/keep.rs`。edits `crates/agent-runner/src/parts.rs`。tests `crates/agent-runner/tests/find/find_index.rs`、`crates/agent-runner/tests/find/crash_find_index.rs`。[change](../../tasks/p15-2a-find.json#L446) 1 项，[write](../../tasks/p15-2a-find.json#L448) 2 项。
- 整卡附项 [benign](../../tasks/p15-2a-find.json#L436) 3。[挑战 3](../../tasks/_p15-challenges.json#L256)。外环[主责 / by](goal-outer.md) 0 / 7。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-find.json#L451) 1=14,6、2=1,2,3,4、3=5,7、4=9,8、5=10,11、6=12,13。[点名](../../tasks/p15-2a-find.json#L377) 1 `words_are_searchable_before_vectors`、2 `changed_file_leaves_no_old_piece_or_vector`、3 `touched_but_same_file_is_not_embedded_again`、4 `cut_between_pieces_and_vectors`、5 `old_model_rows_are_filled_again`、6 `broken_index_file_is_rebuilt_alone`、7 `unplugged_drive_deletes_nothing`、8 `full_disk_keeps_the_old_index`、9 `two_files_at_a_time_and_chat_goes_first`、10 `forgetting_removes_text_words_and_vectors`、11 `cut_in_the_middle_of_forgetting`、12 `withdrawn_file_is_not_read_back`、13 `withdrawn_while_being_read_is_thrown_away`、14 `index_file_is_private_and_never_backed_up`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test find find_index:: crash_find_index::`。绿 同命令。

### P15-K06

**文件夹、项目文档、lookup 命令行** · 批 2A · 无 kind · L · 45 轮 · 扩组控 · [原件 L614](../../tasks/p15-2a-find.json#L614) · 原批 2A

- 设计 [模块 15.6](10-modules.md#L1390)，[读](../../tasks/p15-2a-find.json#L626) `find-8-1`、`find-8-2`、`find-4`、`find-7`、`tools-10`。K-26 的命令行、K-27、K-28。拿题集量出两条线，照 K-5 定默认开还是关，P15-K09 的门在这张卡变绿。
- 卡约 文件夹与项目文档由命令行检索到准确页码和邻页，私密文件留在本机。拒绝 打开命中页使用错误偏移，引用与原文错位。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 21 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) FIND-01、FIND-02。片 find-2A-2。功能点名 —，例名反查 —，场景 —。

**保留理由**　只认顶层 .gitignore，子目录里的、感叹号放行的、末尾带斜杠的判错。用 `cut_while_reading_a_file` 锁住“断电，重开，读完。另一次把索引文件截断”的实际结果。与 `link_inside_the_folder_is_read` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 打开命中页使用错误偏移，引用与原文错位 仍能过，重开此卡断言与实跑证据。

- 等 P15-E27、P15-K05、P15-K07、P15-P14、P15-T07。隐式等 P15-G05、P15-K09、P15-X41。解锁 P15-D06、P15-D10、P15-K10、P15-K12、P15-X09、P15-X28、P15-X30。
- [上游](../../tasks/p15-2a-find.json#L719) `ignore`、`encoding_rs`、`toml_edit`、`packs::run_once` ← P15-E27、`open_held` ← P15-G02、`chunk::sections` ← P15-K03、`find::look` ← P15-K07、`find_eval.py` ← P15-K09、`locate` ← P15-T07。直接使用者 —。
- 写集 owns `crates/agent-runner/src/find/folder.rs`、`crates/agent-cli/src/cmd/lookup.rs`。edits `crates/agent-std/src/find/floors.toml`、`crates/agent-std/src/find/embed.rs`、`crates/agent-std/src/config/keys.rs`、`crates/agent-std/tests/base/config_keys.rs`、`crates/agent-runner/tests/find/find_look.rs`、`tools/make_search_model.py`、`docs/03-adr/0032-p15-dependencies.md`、`tests/data/find/tiny/model.onnx`、`tests/data/find/tiny/vectors.json`、`tests/data/find/tokens.bin`。tests `crates/agent-runner/tests/find/find_folder.rs`、`crates/agent-runner/tests/find/crash_find_folder.rs`、`crates/agent-runner/tests/find/os_find_folder.rs`、`crates/agent-cli/tests/find/cmd_lookup.rs`。[change](../../tasks/p15-2a-find.json#L729) 9 项，[write](../../tasks/p15-2a-find.json#L739) 2 项。
- 整卡附项 [benign](../../tasks/p15-2a-find.json#L715) 5、[evidence](../../tasks/p15-2a-find.json#L716) 2。[挑战 4](../../tasks/_p15-challenges.json#L257)。外环[主责 / by](goal-outer.md) 0 / 20。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-find.json#L742) 1=2,3,9、2=11、3=1,4,18,16,12、4=5,6,7,8、5=13,15,17,10、6=19,20、7=21、8=14。[点名](../../tasks/p15-2a-find.json#L627) 1 `folder_becomes_searchable`、2 `changed_file_is_found_again`、3 `meaning_search_finds_other_words`、4 `answer_names_the_page_and_it_checks_out`、5 `project_folder_stays_in_its_project`、6 `private_folder_stays_home`、7 `data_rules_count_for_files_in_a_folder`、8 `folder_text_cannot_give_orders`、9 `hidden_and_ignored_files_are_skipped`、10 `link_out_of_the_folder_is_not_read`、11 `link_inside_the_folder_is_read`、12 `long_csv_says_where_it_stopped`、13 `project_documents_need_no_setup`、14 `default_follows_the_trial_target_by_target`、15 `newest_documents_come_first_when_there_are_too_many`、16 `without_the_docs_pack_the_rest_still_works`、17 `first_read_of_a_big_folder_does_not_slow_chat`、18 `documents_are_read_offline_outside_any_chat`、19 `cut_while_reading_a_file`、20 `removing_a_folder_leaves_nothing`、21 `every_lookup_command_runs`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test find find_folder:: crash_find_folder:: os_find_folder:: find_look:: && cargo nextest run -p agent-cli --test find cmd_lookup:: && cargo nextest run -p agent-std --features testkit --test base config_keys::`。绿 同命令。

### P15-K07

**一起搜、谁能看、lookup 工具** · 批 2A · 无 kind · L · 42 轮 · 选组控 · [原件 L459](../../tasks/p15-2a-find.json#L459) · 原批 2A

- 设计 [模块 15.5](10-modules.md#L1366)，[读](../../tasks/p15-2a-find.json#L471) `find-5`、`find-6`、`find-7`、`find-2-2`、`act-6-3`。K-15、K-19 到 K-26、K-31 要的那几样、K-35（含 base.md B-230 那一行）、K-36、K-38。
- 卡约 多来源检索受可见范围限制，慢来源不拖累其他结果，本地查询不外发内容。拒绝 先生成全量摘录再过滤，私密内容进入回执。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 28 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) FIND-01。片 find-2A-1。功能点名 —，例名反查 —，场景 PT09。

**保留理由**　单看每条规矩都对，几条叠在一起就漏，岗位加私人团队加藏起来的目录。用 `nothing_close_says_nothing` 锁住“搜“服务器续费日期””的实际结果。与 `no_model_still_finds_words_and_says_so_once` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 先生成全量摘录再过滤，私密内容进入回执 仍能过，重开此卡断言与实跑证据。

- 等 P15-K02、P15-K05、P15-P14。隐式等 P15-G05、P15-X41。解锁 P15-D06、P15-D10、P15-K06、P15-K08、P15-K10、P15-K11、P15-K12、P15-N04、P15-N08、P15-X09、P15-X30。
- [上游](../../tasks/p15-2a-find.json#L591) `fuse::merge` ← P15-K02、`keep::catch_up` ← P15-K05、`labels::fits` ← P15-P14、`channel::opener` ← P15-G05、`approve::propose` ← P15-L08、`来源名、引用排好次序再发编号，两次搜才一个样`。直接使用者 P15-K06、P15-K11、P15-M30、P15-V08、P15-N04、P15-N06、P15-N08、P15-N28、P15-N29。
- 写集 owns `crates/agent-runner/src/find/who.rs`、`crates/agent-runner/src/find/look.rs`、`crates/agent-runner/src/find/cmd.rs`、`crates/agent-runner/src/tools/lookup.rs`。edits `crates/agent-std/src/setup/plan.rs`。tests `crates/agent-runner/tests/find/find_who.rs`、`crates/agent-runner/tests/find/find_look.rs`、`crates/agent-runner/tests/find/tool_lookup.rs`。[change](../../tasks/p15-2a-find.json#L598) 1 项，[write](../../tasks/p15-2a-find.json#L600) 4 项。
- 整卡附项 [benign](../../tasks/p15-2a-find.json#L587) 7、[evidence](../../tasks/p15-2a-find.json#L588) 1。[挑战 4](../../tasks/_p15-challenges.json#L258)。外环[主责 / by](goal-outer.md) 0 / 24。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-find.json#L605) 1=1,4,3,5,6,2,13、2=7,8,9、3=15,16,18,20、4=21,22,27、5=10,11,12,17,19、6=23,24,14、7=25,26,28。[点名](../../tasks/p15-2a-find.json#L472) 1 `works_by_meaning_with_nothing_configured`、2 `no_model_still_finds_words_and_says_so_once`、3 `several_ways_to_say_it_are_all_tried`、4 `header_is_found_by_words_and_by_meaning`、5 `nothing_close_says_nothing`、6 `weak_match_with_a_shared_word_is_kept`、7 `receipt_names_every_place`、8 `slow_source_does_not_hold_the_others`、9 `dates_are_a_filter_not_a_hint`、10 `level_changed_later_counts_at_once`、11 `found_text_is_checked_before_it_is_given`、12 `local_only_hits_are_counted_not_shown`、13 `changing_the_model_never_mixes`、14 `who_comes_from_the_session_not_the_arguments`、15 `post_may_be_given_a_folder`、16 `sub_agent_never_sees_more_than_its_parent`、17 `someone_else_finds_only_what_they_started`、18 `a_group_finds_only_its_own`、19 `someone_you_trust_can_see_all`、20 `one_project_when_you_name_it`、21 `open_gives_the_page_and_its_neighbours`、22 `same_path_in_two_places_asks_which`、23 `wrong_arguments_say_what_to_write`、24 `lookup_reads_only`、25 `opening_line_names_sources_without_counts`、26 `step_notes_filter_levels`、27 `memory_like_source_sits_beside_the_rest`、28 `nothing_rewrites_the_question`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test find find_who:: find_look:: tool_lookup::`。绿 同命令。

### P15-K09

**检索题集和门（先写、先红）** · 批 2A · outer · M · 43 轮 · 控复 · [原件 L6](../../tasks/p15-2a-find.json#L6) · 原批 2A

- 设计 [模块 15.7](10-modules.md#L1405)，[读](../../tasks/p15-2a-find.json#L18) `find-9`、`04-11-2`、`06-4-1`。K-34，60 份文档、120 问、打分、五行对照、逐题比基线、算两条线。
- 卡约 检索门分别判断跨语言、改写、无答案及泄漏，验证坏答案能被判卷器拒绝。拒绝 用总体高分掩盖一条未授权命中。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 1，例 [ci.yml](../../../.github/workflows/ci.yml)。测试 11 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) FIND-01。片 find-2A-1。功能点名 —，例名反查 —，场景 —。

**保留理由**　只对样例里那几组分数判得对，恰好压线、恰好差 2 题时判反。用 `question_bank_is_honest` 锁住“find_eval.py --lint”的实际结果。与 `changes_elsewhere_are_not_held` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 用总体高分掩盖一条未授权命中 仍能过，重开此卡断言与实跑证据。

- 等 P15-D04、P15-K01。隐式等 P15-G05。解锁 P15-D06、P15-D10、P15-K06、P15-K10、P15-K12、P15-X09。
- [上游](../../tasks/p15-2a-find.json#L71) `脚本只用标准库`、`changed_packs.py` ← P15-D04、`make_search_model.py` ← P15-K01、`文档和题都这样存，改一题只动一行`。直接使用者 P15-K06、P15-K10、P15-D10、P15-K12。
- 写集 owns `evals/find/docs.jsonl`、`evals/find/questions.jsonl`、`evals/find/baseline.json`、`tools/find_eval.py`。edits `.github/workflows/ci.yml`。tests `tools/tests/test_find_eval.py`。[change](../../tasks/p15-2a-find.json#L76) 1 项，[write](../../tasks/p15-2a-find.json#L78) 4 项。
- 整卡附项 [job](../../tasks/p15-2a-find.json#L93) 4、[bad_samples](../../tasks/p15-2a-find.json#L7) 4、[benign](../../tasks/p15-2a-find.json#L66) 1。[挑战 5](../../tasks/_p15-challenges.json#L260)。外环[主责 / by](goal-outer.md) 11 / 12。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-find.json#L83) 1=3、2=9,5、3=8、4=2、5=4,6、6=10,11、7=7、8=1。[点名](../../tasks/p15-2a-find.json#L19) 1 `find_bank_passes_the_line`、2 `gate_follows_the_default`、3 `question_bank_is_honest`、4 `two_lost_questions_are_let_through_and_three_are_not`、5 `one_leak_is_enough_to_fail`、6 `baseline_changes_need_a_reason`、7 `changes_elsewhere_are_not_held`、8 `five_rows_are_printed_side_by_side`、9 `grader_rejects_bad_answers`、10 `lines_come_from_the_twenty_questions`、11 `rerank_row_decides_only_itself`。
- —。红 `python3 -I tools/tests/test_find_eval.py`。绿 同命令。

### P15-K10

**模型包、官方包，下载、安装、发布** · 批 2A · 无 kind · M · 52 轮 · 选替控 · [原件 L753](../../tasks/p15-2a-find.json#L753) · 原批 2A

- 设计 [模块 15.3](10-modules.md#L1339)，[读](../../tasks/p15-2a-find.json#L765) `find-2-1`、`find-2-2`、`base-9-2`、`base-9-7`、`gateway-12`。K-6 的发布、K-7。lookup model get，status、doctor 里模型那一行。记第一份基线。官方包也进发布包、装到程序旁边（base.md B-182），卸载说明和规格 16 的 1.13 节跟着写上。
- 卡约 模型包下载中断可续装，无模型仍可检索，已发布版本不可变，保留用户包。拒绝 发布时覆盖同版本文件使旧锁指向其他模型。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 6，例 [install.sh](../../../install/install.sh)。测试 12 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) FIND-01。片 packs-2A-2。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `cut_during_the_model_download` 锁住“各重开，看 status，再敲 model get”的实际结果。与 `install_works_with_and_without_the_model` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 发布时覆盖同版本文件使旧锁指向其他模型 仍能过，重开此卡断言与实跑证据。

- 等 P15-B42、P15-K04、P15-K06、P15-K09。隐式等 P15-G05、P15-K07、P15-X41。解锁 P15-S19、P15-S22、P15-X09、P15-X30。
- [上游](../../tasks/p15-2a-find.json#L822) `get` ← P15-B42、`flate2` ← P15-G05、`embed::PACK` ← P15-K04、`check_existing`、`发布模型包。测试里换成假的`、`find_eval.py` ← P15-K09。直接使用者 —。
- 写集 owns `crates/agent-runner/src/find/model.rs`。edits `install/install.sh`、`install/install.ps1`、`install/README.md`、`tools/package.sh`、`docs/04-spec/16-ci-and-gates.md`、`.github/workflows/release.yml`、`crates/agent-cli/src/cmd/lookup.rs`、`crates/agent-cli/tests/find/cmd_lookup.rs`、`evals/find/baseline.json`、`crates/agent-runner/src/parts.rs`。tests `crates/agent-runner/tests/find/find_model.rs`、`tools/tests/test_install_model.py`。[change](../../tasks/p15-2a-find.json#L829) 10 项，[write](../../tasks/p15-2a-find.json#L840) 1 项。
- 整卡附项 [job](../../tasks/p15-2a-find.json#L850) 1、[bad_samples](../../tasks/p15-2a-find.json#L754) 1、[benign](../../tasks/p15-2a-find.json#L818) 2、[evidence](../../tasks/p15-2a-find.json#L819) 2。[挑战 5](../../tasks/_p15-challenges.json#L261)。外环[主责 / by](goal-outer.md) 0 / 4。最迟 P15-X09，逐条到期更早者从早。
- [施工](../../tasks/p15-2a-find.json#L842) 1=2,3、2=6,5,11、3=12,4、4=8,10,9、5=1、6=7。[点名](../../tasks/p15-2a-find.json#L766) 1 `install_works_with_and_without_the_model`、2 `model_get_puts_it_in_place`、3 `wrong_checksum_leaves_what_was_there`、4 `cut_during_the_model_download`、5 `a_chat_asks_before_downloading`、6 `new_number_keeps_the_old_one_for_going_back`、7 `published_number_cannot_change`、8 `official_packs_are_installed_beside_the_program`、9 `cut_while_swapping_the_packs_is_fixed_by_running_again`、10 `someone_elses_packs_folder_is_left_alone`、11 `nothing_is_downloaded_while_running`、12 `doctor_and_status_say_the_same`。
- linux、macos、windows。红 `cargo nextest run -p agent-runner --features testkit --test find find_model:: && cargo nextest run -p agent-cli --test find cmd_lookup:: && python3 -I tools/tests/test_install_model.py`。绿 同命令。

### P15-K11

**外面的来源，小程序和连接** · 批 2B · 无 kind · M · 52 轮 · 扩组控 · [原件 L6](../../tasks/p15-2b-find.json#L6) · 原批 2B

- 设计 [模块 15.6](10-modules.md#L1390)，[读](../../tasks/p15-2b-find.json#L18) `find-1-3`、`find-8-4`、`connect-1`、`connect-4`、`route-2-1`。K-3 的小程序和连接两种、K-4、K-30。五份官方模板写上 &#91;find&#93;。
- 卡约 外部来源通过公共契约，故障可回落，查询正确转义，未许可的包无启动。拒绝 沿用其他包的运行许可调用新增数据来源。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 16 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) FIND-02。片 find-2B。功能点名 —，例名反查 —，场景 —。

**只补验收**　原约　a_pack_brings_a_source 和 replacing_memory_falls_back_when_it_breaks 分别验包来源与替代失败。建议补入 cases 和对应施工组。对替换记忆检索的来源加停用再查询的对照，仍按现有可见范围和总时限走内置路径。区分停检索实现与关记忆本身。理由与反例　替代来源不是存储，停用后不能由旧检索句柄继续起进程，也不能失去内置权限过滤。
**验收差异**　`review_k11_edge`。给定本卡原验收夹具与上述条件，按下列输入操作，逐项断言。原来源命中一次，停包后发新查询，外部进程新增零次，允许的内置记录仍可见，跨项目记录为零。重启同样，重新启用后才可调原来源。取证 `crates/agent-runner/tests/find/find_outside.rs`，按下列平台及[分工](goal-execute.md)复核。

- 等 P15-C06、P15-C07、P15-K07、P15-T23、P15-T24、P15-T25。隐式等 P15-G06、P15-X43。解锁 P15-N05、P15-X13、P15-X28。
- [上游](../../tasks/p15-2b-find.json#L90) `plug::ask` ← P15-B48、`render` ← P15-C06、`run_source_suite` ← P15-K02、`look` ← P15-K07、`labels::fits` ← P15-P14、`有这两个工具的服务，写一个空的 [find] 就能搜`、`test` ← P15-C07。直接使用者 P15-N05。
- 写集 owns `crates/agent-runner/src/find/outside.rs`。edits `crates/agent-std/src/mcp/spec.rs`、`crates/agent-runner/src/find/mod.rs`、`crates/agent-runner/src/find/look.rs`、`crates/agent-runner/src/connect/cmd.rs`、`packs/connectors/connections/google.toml`、`packs/connectors/connections/slack.toml`、`packs/connectors/connections/github.toml`、`packs/connectors/connections/notion.toml`、`packs/connectors/connections/hubspot.toml`、`tests/data/keys/connection.toml`。tests `crates/agent-runner/tests/find/find_outside.rs`。[change](../../tasks/p15-2b-find.json#L98) 10 项，[write](../../tasks/p15-2b-find.json#L109) 1 项。
- 整卡附项 [benign](../../tasks/p15-2b-find.json#L86) 3、[evidence](../../tasks/p15-2b-find.json#L87) 1。[挑战 5](../../tasks/_p15-challenges.json#L262)。外环[主责 / by](goal-outer.md) 0 / 4。最迟 P15-X13，逐条到期更早者从早。
- [施工](../../tasks/p15-2b-find.json#L111) 1=1,4、2=2,3、3=5,6,16、4=7,8,9、5=10,11、6=12,13,14,15。[点名](../../tasks/p15-2b-find.json#L19) 1 `program_source_answers_the_same_questions`、2 `source_in_your_own_config_starts`、3 `project_folder_cannot_start_a_program`、4 `broken_program_costs_only_itself`、5 `replacing_memory_falls_back_when_it_breaks`、6 `replacement_cannot_widen_the_scope`、7 `empty_find_table_fits_search_and_fetch`、8 `outside_source_is_asked_only_by_name`、9 `always_source_is_asked_every_time`、10 `private_question_never_leaves_for_an_outside_source`、11 `tool_that_can_write_is_refused`、12 `templates_say_how_to_search`、13 `a_quote_in_the_question_does_not_break_the_drive_search`、14 `a_bot_key_says_why_it_cannot_search`、15 `an_address_in_a_result_cannot_move_the_login`、16 `a_pack_brings_a_source`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test find find_outside::`。绿 同命令。

### P15-K08

**读过的网页** · 批 4 · 无 kind · S · 77 轮 · 扩组 · [原件 L6](../../tasks/p15-4-find.json#L6) · 原批 4

- 设计 [模块 15.6](10-modules.md#L1390)，[读](../../tasks/p15-4-find.json#L18) `find-8-3`、`find-1-2`、`memory-5`。K-29。借 P15-N07 扫日志的那一趟。
- 卡约 网页入历史索引只保留可用最新版，删除来源会话同步移除，重启不重复。拒绝 页面已删仍能通过旧网页引用取回。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 5 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) FIND-02。片 memory-4。功能点名 —，例名反查 —，场景 —。

**保留理由**　用 `cut_while_collecting_pages` 锁住“重开，走完”的实际结果。与 `read_page_is_found_again` 联合复核，按各自 then 判。故障前后与正常结束须分别取证。若 页面已删仍能通过旧网页引用取回 仍能过，重开此卡断言与实跑证据。

- 等 P15-K07、P15-N07、P15-T08。隐式等 P15-G08、P15-X46。解锁 P15-N09、P15-X21。
- [上游](../../tasks/p15-4-find.json#L44) `index::catch_up` ← P15-N07、`index::put` ← P15-K05、`Source` ← P15-T08。直接使用者 —。
- 写集 owns `crates/agent-runner/src/find/web.rs`。edits `crates/agent-runner/src/memory/index.rs`、`crates/agent-runner/src/find/mod.rs`。tests `crates/agent-runner/tests/find/find_web.rs`。[change](../../tasks/p15-4-find.json#L48) 2 项，[write](../../tasks/p15-4-find.json#L51) 1 项。
- 整卡附项 —。[挑战 2](../../tasks/_p15-challenges.json#L259)。外环[主责 / by](goal-outer.md) 0 / 2。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-find.json#L53) 1=1,2、2=3、3=4、4=5。[点名](../../tasks/p15-4-find.json#L19) 1 `read_page_is_found_again`、2 `only_good_pages_and_the_latest_are_kept`、3 `page_goes_with_the_chat_that_read_it`、4 `missing_page_text_is_dropped`、5 `cut_while_collecting_pages`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test find find_web::`。绿 同命令。

### P15-K12

**重排、你自己的向量服务** · 批 4 · 无 kind · S · 83 轮 · 选组控 · [原件 L59](../../tasks/p15-4-find.json#L59) · 原批 4

- 设计 [模块 15.5](10-modules.md#L1366)，[读](../../tasks/p15-4-find.json#L71) `find-9`、`find-2-1`、`route-14`。K-33。K-5 里写你自己的 &#91;media.&#42;&#93; 条目那一种。
- 卡约 私有向量和重排仅收到授权片段，重排超时沿原顺序，费用归本任务。拒绝 先把全部候选发出再本地剔除私有项。
- 实现 无本卡合入，基线已有精确 owns/edits 路径 0。测试 6 例登记，已有精确测试路径 0。执行 没有本卡交付头，同名旧件不计。
- [追溯](goal-trace.md) FIND-01。片 find-4。功能点名 15.3，例名反查 15.3，场景 —。

**保留理由**　用 `own_service_gets_800_ms_and_only_what_it_may` 锁住“后台补完。普通会话搜两次，服务 799 毫秒回、永远不回。带 mark:local_only 的会话搜一次。把 max_data 改成 private 重来”的实际结果。与 `rerank_down_keeps_the_order` 联合复核，按各自 then 判。另核合法输入，错误原因必须与原例一致。若 先把全部候选发出再本地剔除私有项 仍能过，重开此卡断言与实跑证据。

- 等 P15-K07、P15-K09、P15-M37。隐式等 P15-G08、P15-K06。解锁 P15-X21。
- [上游](../../tasks/p15-4-find.json#L103) `embed` ← P15-M37、`labels::fits` ← P15-P14、`Embedder` ← P15-K04、`find_eval.py` ← P15-K09。直接使用者 —。
- 写集 edits `crates/agent-std/src/media.rs`、`crates/agent-std/src/find/embed.rs`、`crates/agent-std/src/setup/build.rs`、`crates/agent-runner/src/find/look.rs`、`crates/agent-std/tests/find/find_embed.rs`。tests `crates/agent-runner/tests/find/find_rerank.rs`。[change](../../tasks/p15-4-find.json#L108) 5 项，[write](../../tasks/p15-4-find.json#L114) 0 项。
- 整卡附项 [benign](../../tasks/p15-4-find.json#L99) 1、[evidence](../../tasks/p15-4-find.json#L100) 1。[挑战 4](../../tasks/_p15-challenges.json#L263)。外环[主责 / by](goal-outer.md) 0 / 1。最迟 P15-X21，逐条到期更早者从早。
- [施工](../../tasks/p15-4-find.json#L115) 1=1、2=2、3=4,3、4=5、5=6。[点名](../../tasks/p15-4-find.json#L72) 1 `own_embedding_service_replaces_the_builtin`、2 `own_service_gets_800_ms_and_only_what_it_may`、3 `rerank_down_keeps_the_order`、4 `no_rerank_unless_you_ask`、5 `rerank_gets_only_what_it_may_see`、6 `rerank_cost_is_recorded`。
- —。红 `cargo nextest run -p agent-runner --features testkit --test find find_rerank:: && cargo nextest run -p agent-std --features testkit --test find find_embed::`。绿 同命令。
