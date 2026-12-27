# P1-X47 独立复核材料

复核的提交：`e096d3c1f1b8f9d8694020082aba44d84d89cf19`（`git rev-parse HEAD` 一字不差）。
基线 `green_cmd` 在本提交上**不是绿的**，结论：**不过**。下面四类材料按《06》5.1 交付，供修好后由 X45 / mutants 重跑；材料本身不依赖写手自述。

## 一、逐个用例核对（22/22）

| # | 用例 | 测试位置 | 结论 | 证据 / 缺口 |
|---|---|---|---|---|
| 1 | file_time_follows_the_moved_clock | tests/testkit/seam.rs:318 | 部分过 | 拨钟换算与无 OA_CLOCK 两组断言齐；非 testkit 检查是源码扫 `mod testkit_impl` 之后，`"\".log\""` 这个 needle 在 seam.rs 里根本不存在（实际是 `"{}.log"`），该项空转；没有编译一个没开 testkit 的程序去搜 |
| 2 | any_stream_can_be_pulled_by_cursor | tests/world/test_world.py:49 | **不过** | 断言 `len(runs["pulls"]) == 3+1+1+1+2+1`（9 次），world.py 的 410 分支（world.py:423-425）只回 410 不 append，实际 8 次；其余分页/游标/429/truth 断言齐 |
| 3 | chaos_same_seed_same_order | tests/testkit/chaos.rs:10 | 过 | 同种子两遍逐条相等，种子 8 不同；断言位置齐（drop/dup 都是 10） |
| 4 | chaos_can_drop_and_repeat | tests/testkit/chaos.rs:28 | 过 | 丢 10、重 10、最多两次、总长 100；内容不变靠 clone 泛型未单独断言 |
| 5 | chaos_finds_a_planted_bug | tests/testkit/chaos.rs:44 | 过 | 错误计数 110 != 100；`diagnose` 的 index 用同一个 `first_duplicate` 算期望，略自证 |
| 6 | seam_swaps_only_what_you_name | tests/testkit/seam.rs:70 | 过 | 7 / 正文 4 / clear 2 / 新线程 7 / spawn_blocking 7 / 无 NEXTEST 两个 helper panic 且含 `fakes need cargo nextest` |
| 7 | cut_walks_every_point_in_turn | tests/testkit/seam.rs:113 | 过 | 4 点顺序、4 次 `power cut`、文件 old/new；新线程一份同结果 |
| 8 | cut_from_the_environment_kills_the_process | tests/testkit/seam.rs:190 | 过 | 子进程非正常退出、文件 first、OA_CUT_LOG 3 行最后 file.rename.before |
| 9 | leaks_sees_a_child_left_behind | tests/testkit/leaks.rs:46 | 过 | 报 pid 与命令；非 Windows 隔一层 sh 的 sleep 也报 |
| 10 | leaks_ignores_other_processes | tests/testkit/leaks.rs:85 | 部分过 | 报了 own、不报预设 other；没断言“只有 own”一份（同 pgid 并发多出来的进程不挡） |
| 11 | world_did_it_but_never_answered | tests/world/test_world.py:113 | 过 | 超时异常 + truth 订单 1 条/请求 1 行 did true fault |
| 12 | world_answered_but_did_nothing | tests/world/test_world.py:133 | 过 | 200 带 id + truth orders 空 + did false |
| 13 | same_number_twice_is_done_once_and_seen_twice | tests/world/test_world.py:149 | 过 | 3 行请求 did [T,F,T]、key [k1,k1,k2]、订单 2、第一次第二次回话逐字节相同 |
| 14 | mcp_front_reaches_the_world | tests/world/test_world.py:162 | 过 | 表里元数据逐格比；两次 send_email；取消后仍活；truth 2 行 CALL/send_email 带四键；OA_CLOCK 的 at_ms 等于文件数 |
| 15 | audit_clean_sample_is_all_zero | evals/audit.py selftest 开头 | 部分过 | 断言本身写到 1/2/3/7 为 0、8 条 not checked、CLI 退出 0；但 `--selftest` 整体在第 17 条自查处先挂（见 #17） |
| 16 | audit_catches_every_planted_case | evals/audit.py selftest bad_variant + validate_aud11 | 部分过 | 四份 in-process 变体每份 nonzero==[expected] 且 count==1；AUD11 有效/串号/缺号/复用四组；但坏样本不落文件、不走 CLI 退出 1；没有名为该用例的函数；“普通构建无探针”没断言；`Scope` 接口零测试 |
| 17 | audit_uses_no_product_code | evals/audit.py selftest | **不过** | `_scan_uses_only_stdlib(source)` 扫自己的源码，audit.py:478 的字符串常量 `"openagent"` + 源码含 `subprocess` 命中 `mentions openagent with subprocess`，`assert not _scan_uses_only_stdlib(source)` 红；空壳校验只断言 stub 退出 0 且缺标记，没有真拒绝 |
| 18 | pure_crate_is_seen_without_touching_disk | tests/testkit/probe.rs:52 | **不过** | probe_child 在 44、45 两行各调 `seen!(pure::next())`，日志带 file:line 两行不同，`assert_eq!(real.len(), 1, "同一处走两遍只记一行")` 实际 2；其余 probe 源码/rustc 无 P15-F03 检查齐 |
| 19 | two_threads_do_not_steal_each_others_counts | tests/testkit/probe.rs:147 | 过（依赖 #18 修好后的 seen 行为） | 50 轮两线程各 100 次，日志 2 行 real、无 fake |
| 20 | clock_file_moves_a_real_process | tests/testkit/seam.rs:239 | 过 | .next 写目标、未加满无行、加满 1 秒内 CLOCK 1797951600000、无 OA_CLOCK 真时间醒；文件写与子进程读有空窗回退 SystemTime 的小抖动风险 |
| 21 | seam_log_names_the_real_caller | tests/testkit/seam.rs:387 | **不过** | 第二份子进程 `OA_CUT=#99` 仍调 `cut::at` 两次：实现里 `cut_at` 先 `log_want`，`reachable.point` 的 arm 也照样命中写 `cut`，`!text2.lines().any(starts_with("want "))` 与 `!any("cut ")` 都红；另：不设 OA_SEAM_LOG 那遍没跑、`stub!("P15-R12")` 的 `not built yet: P15-R12` 文本没断言、非 testkit 只扫源码不编译 |
| 22 | first_remote_world_red | tests/world/test_world.py:271 | 部分过 | 两个内存 World 各跑两轮 did [T,F]、orders 1、第一份不被第二份污染；但没做“两次次序对换复跑”，也没有旧真相文件可复用，隔离只在同一进程内存里 |

## 二、contract 与 bad_samples

- `contract.groups`：8 组正好覆盖 1..22 各一次，与 how.steps 8 段的 green 列表逐项一致。
- `contract.accept`：种子重放/丢包重复（3,4,5）、两侧断电（1,7,8,20）、独立读外部世界与账本（11-17）、收敛与植入重复可检出（5,13,16）分散覆盖；没有“同种子跨断电/重启收敛”的整体重放用例。
- `contract.reject`（让核账器沿用被测模块错误计数、漏掉提交后第二次投递）：由 `audit_catches_every_planted_case` 的 rule2 变体守（第二笔同 key did=true 必须报 2 为 1）；见 `patches/reject/`。
- `bad_samples: [22]`：22 号用例的坏样本是“预设失败那一轮/旧真相复用”，测试里第二轮预设 did=false 有断言，但无共享真相文件，靠 `fg-14` 才把“复用旧真相”做成会红的行为。

## 三、生产代码三处改动与 seam/记录代码

- `crates/agent-runtime/src/lib.rs`：只多 `pub mod seam;` 一行（卡写 `mod seam`，集成测试要用公开模块，pub 必要）。
- `crates/agent-runtime/src/testkit/mod.rs`：登记 `pub mod chaos/leaks/probe` 必要；额外加 `Scope`（约 52 行）对应卡第 7 步 AUD11 接口，但与用例 16 声称的 AUD11 行为没有一条测试，`next_seq`/`close` 边界没人调。
- `crates/agent-std/Cargo.toml`：`testkit = ["agent-runtime/testkit", "tokio/net"]` 与卡 edits 完全一致，不多。
- `seam.rs` 没开 testkit：环境变量与记录代码都只在 `#[cfg(feature="testkit")] mod testkit_impl` 里（静态核对 var_os/var 全部在该模块内）；宏的 testkit 块编译掉；`stub!` 的非 testkit 分支仍 panic `not built yet: {id}`（保留骨架报错，不是空块）；`wait_until/now_ms/file_ms` 非 testkit 分支不读环境变量。但测试只做源码 marker 扫描，没真编一份没开 testkit 的二进制搜字符串。
- **范围外改动/规则冲突**：测试提交 `07b588d` 改了冻结且不在批 0 可改范围里的 `docs/04-spec/04-runtime-contracts.md`（+55 行，把 mod.rs 的 Scope 抄进 include 块）。`crates/agent-runtime/src/testkit/mod.rs` 不在任何有效卡的 owns 里（spec_include 只读非 `_` 开头的 docs/tasks/*.json），不动这份冻结文档 `spec_include.py --check` 就会 STALE，动它又违反 AGENTS 第 4、5 条与卡的可改范围；卡没写明谁负责，按第 12 条应停下澄清。
- **行数上限**：卡 `size: L`、无 `max_lines`，默认 600；实现提交 e096d3c 新增 2205 行，owns 文件合计 2468 行，超限。

## 四、when:pr 挑战检查与材料清单

manifest.json 是机器可读清单，四类材料目录：

- `patches/break/`：3 个改坏不同产品位置的补丁（chaos 种子、seam file_ms、world 幂等），各点名用例与断言。
- `patches/reject/`：contract.reject 补丁（audit.py rule2 按 identity 只留第一笔，漏掉提交后第二次投递）。
- `patches/first_green/`：fg-01..fg-14 覆盖 1..22 每条首绿，每个补丁点名会红的用例和断言文本。
- `challenges/`：7 条没有现成 case 的 when:pr 挑战（index 2-8）：
  - 2 property：`ch02_cut_threads.rs`（8 线程 ×100 ×50 轮，seen 800、fail 第 500 次恰好一次）
  - 3 hidden：`ch03_seen_lock.rs`（嵌套 seen! 与 panic 后各 10 秒不锁死，日志有 real）
  - 4 hidden：`ch04_log_file.rs`（4 子进程 + 父各 4 线程 ×200 mark 写同一文件，逐行解析+去重=200 名单）
  - 5 reference：`ch05_audit_reference.py`（提交号种子 300 份混合账 + 笨数法 + 空壳入口拒绝；静态看会在 ask 改参数那份上抓到 audit.py 把同一次 rule3 记两遍，基线预期红）
  - 6 mutation：`ch06_run.sh` + `ch06-aud11-global.patch` + `ch06_aud11_scope.rs`（全局会话/全局序号变异；基线过、变异红、还原过；另核 audit 无库时 8 条 not checked）
  - 7 mutation：`ch07_acceptance_gate.py`（本机自述拒、远端断言+同头复跑收、只返回非零拒）
  - 8 mutation：`ch08_run.sh` + `ch08-first-remote-world-reverse.patch`（反转 answered_did_nothing 分支，红在“每次仅见预设结果”，还原再绿）

`challenges/run_challenges.sh` 是串行跑法。所有补丁已用 `git apply --check` 对 e096d3c 验证能打上；Rust/Python 挑战文件只做了 rustfmt 解析与 py_compile，本机没有跑 cargo 或任何测试。
