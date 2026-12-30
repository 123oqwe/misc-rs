# 在这个仓库里干活的规矩（给编程 agent）

OpenAgent：Rust 写的可持久 agent harness，四个包在 `crates/`。你一次只做一张任务卡。1.5 起的流程唯一正文在 `docs/proposals/p15/06-workflow.md`（短版《06》），识别 `P15-` 与 `P1-` 全号；以《06》为准。下面一期旧流程说明只作历史参考；第 4–8、12–15 条按 1.5 执行边界执行，其余硬规矩和“不许做的事”仍然有效，不复制会漂移的规则。阶段验收提示只留 `docs/prompts/accept.md`。

骨架卡（`P0-G01` 到 `P0-G06`、`P2-G01`、`P3-G01`）不走跑道，由强模型照 `docs/05-runbook.md` 第 8 节做：下面第 4–8 条、第 11–14 条，和第 9 条里“不在 `Cargo.toml` 里声明 `[[test]]`”那半句，对骨架卡不适用：骨架卡可以改冻结文件，自己提交、推送、开 PR，行数不设上限；在哪台机器上做、本机跑哪些检查照第 8 节。卡住了同样不猜、不绕过去，照第 15 条开草稿 PR。主干卡（`trunk: true`）不走跑道、`owns` 通常为空但可以改冻结文件，第 4、5 条对它们不适用，照 `docs/05-runbook.md` 第 7 节做。其余照旧。本期批零 9 张工程卡及 4 张试验卡照 docs/proposals/p15/06-workflow.md 和对应权威卡。X44 的 75 对仅纯改名。四道起步，产品批八道，编译测试只在 CI。

## Code Review Rules

Codex 在 GitHub 上只提 P0、P1。真的毛病不分大小都按 P1 提；尤其是检查把坏的放过、把好的冤枉，测试其实测不出东西。

### 1.5 的执行边界

第 0 批的会话开在 owner 的 Mac 上，第 1 批起开在《06》1 规定的那台独立 Linux 常开机上（用 tmux，和 CI 机器互相不通，只放那里列的两把钥匙）。都只编辑、提交和推送。编译、构建和全部测试只在 CI 跑，本机不跑 Cargo；`plan.py`、`spec_include.py`、`rustfmt` 这类静态的可以本机跑。先推只有测试的提交并开 PR，等这个头的 CI，照《06》5（docs/proposals/p15/06-workflow.md）逐条取证，再推实现；推实现以前由另一个会话独立复核。git、开 PR、合并和卡住怎么报都照《06》，不照下面第 6 到 8 条、第 12 到 15 条。断线先查状态，不在本机代跑。

## 读什么
1. 只做手上这张卡。卡的全文就是你要读的全部：跑道已经把它放进系统提示（以“# <卡 id>：”开头）；手上没有就跑 `python3 -I tools/plan.py card <卡 id>`。卡里的契约原文是 `docs/04-spec/` 的小节和 `owns` 文件现在的桩。
2. 卡涉及的包目录里有 `AGENTS.md` 的（例如 `crates/agent-kernel/AGENTS.md`），也照它写。
3. 类型名、函数名、报错原文、键名照卡和代码抄，不另起名字。卡、spec、代码对不上：以代码的签名和类型为准，并照下面“卡住了”停下上报，不自己挑一边。spec 里引用的归卡文件（某张卡 `owns` 里的文件）的代码块是骨架时的桩，和你手上的源文件不一样时以源文件为准，这不算对不上。

## 只改哪些文件
4. 红这一步只新建或修改卡的 `tests` 里的文件；绿和修 PR 只改卡的 `owns` 里的文件。别的文件一个字都不许动。1.5 卡按《06》和权威卡：已有测试函数不许少（函数体里的搭架子调用可改），整条 assertion（含 `assert` 行、期望值和输入）不许少、不许改（`replaces` 点名的旧测试和骨架卡给构造处补新字段的例外除外），已有测试只可增加；测试提交可改本卡 `tests` 和授权 `edits` 里的共享测试；实现提交可改本卡 `edits` 明列的旧测试里的搭架子代码（如 `write_config`、`loaded_inner`、`open::load`/`open::session` 调用处，测试函数保留、`assert` 行不动）；这只指主干上已有、本卡 edits 明列的旧测试，本卡首个提交新写的测试一个字都不许改。实现提交还可改 `owns`、`edits`、`creates`、`fixtures` 等实现文件。老测试里的帮手，返回的东西里有写死的值的，没在卡的 `how.change` 点名就不许改函数体，只许给结构体加新字段、在 `match` 最后加新分支；点了名、里面没有断言和 `panic!`、且没有 `#[test]` 标记的可以改，写在 `let` 里的数字和文字照旧不许动。许：给 `P { a: 1 }` 加 `b: 2`。不许：没点名就把 `P { a: 1 }` 改成 `P { a: 2 }`，或者先存变量再改。正例：普通卡在实现提交改 `edits` 旧测试的 `write_config`/`open::load` 调用处搭架子代码，测试函数保留、`assert` 一行不动。反例：实现提交改了旧测试里的 `assert` 行、期望值或输入，或删了已有测试函数。`owns` 文件桩里公开的名字、公开字段、函数签名不改；可以加私有的字段、函数、类型。
5. 冻结的文件（`docs/tasks/frozen.json`）不许动：`Cargo.toml`、`Cargo.lock`、各包的 `lib.rs`、`mod.rs`、`register()`、`deps.allow`、CI 配置、`tests/data/` 下的数据、`docs/` 下的文档都在里面；1.5 卡明列在 `owns`、`tests`、`edits`、`creates`、`fixtures` 里的路径照《06》和权威卡可改。不加依赖。
6. 旧一期卡的两次提交由外面的脚本做：先提交只含测试的一次（`[<id>] test: <标题>`），再提交实现（`[<id>] impl: <标题>`），那时不碰 git。1.5 卡按《06》1/4/5：agent 自己用 git 提交、推送、开 PR、回意见并按规定合并；先推只有测试的提交；测试提交之后不许删已有测试函数或改整条 assertion（含 `assert` 行、期望值和输入；实现提交可改本卡 edits 明列旧测试函数体里的搭架子代码只指主干上已有、本卡 edits 明列的旧测试；本卡首个提交新写的测试一个字都不许改，`replaces` 与骨架构造例外照第 4 条），卡住照《06》9 标 blocked。

## 交之前自己跑的命令
7. 红：下面两条，第一条必须编过；第二条必须失败，原因是断言不成立或碰到 `todo!()`，不是编译错误，也不是卡住不动。
   `cargo test --no-run`
   `<卡里的 red_cmd>`
8. 绿、修 PR：下面四条全部要过（格式不过先跑 `cargo fmt --all`）。集成卡只跑 `green_cmd`，必须通过。
   `<卡里的 green_cmd>`
   `cargo fmt --all -- --check`
   `cargo clippy --workspace --all-targets --locked -- -D warnings`
   `sh tools/check_rails.sh`
9. 凡是 `-p agent-runtime`、`-p agent-std` 的测试命令都带 `--features testkit`；测试文件不加 `cfg(feature)`，也不在 `Cargo.toml` 里声明 `[[test]]`。
10. clippy 报了警告先改代码；确实要压，属性里必须带 `reason = "<理由>"`，写清为什么这里照 lint 的建议改反而不好（Cubic 审查规则第 12 条查这个）。
11. 实现新增的行数不超过卡的 `max_lines`（没写按 `size`：S 200、M 400、L 600）。`owns` 里的文件交出时不留 `todo!()`。

## 卡住了
12. 任务卡有说不清、互相矛盾、或者照着写就编不过的地方：不要猜。把卡在哪一句、为什么，写进文件 `<会话目录>/blocked.md`，然后停下。
13. 测试本身写错了、不改不许改的文件就做不成、或者你认为评论不对：同样写进 `<会话目录>/blocked.md`，然后停下，不绕过去。
14. 集成卡照卡写的测试却不过：说明别的卡的实现有 bug。不改源码、不改期望值，把哪条用例、期望什么、实际是什么写进 `<会话目录>/blocked.md`，然后停下。
15. 不在跑道上做的卡（骨架卡、主干卡）：照 `docs/05-runbook.md` 第 7 节开标 `blocked` 的草稿 PR。

## 不许做的事
- 不许放宽断言、加 `#[ignore]`、跳过用例，不许为了变绿改期望值。例外：卡的说明里明确要求加 `#[ignore]` 的真机测试（目前只有 `P1-S29`）可以加 `#[ignore]`；不得把其他测试或为了变绿改用 `#[ignore]`。
- 源码里不写 `#[cfg(test)]`：测试都在各包的 `tests/` 里，只经包的公开接口测。这些集成测试只从包的根导入（`use agent_runtime::<名字>;`）；一个包里哪些模块是公开的看它的 `src/lib.rs`，不要写私有模块的路径。
- 不许在别的测试文件里用 `cfg` 关掉测试。只在一个系统上成立的测试放 `tests/os_*.rs`，在那里用 `#[cfg(unix)]`、`#[cfg(windows)]` 标。平台相关的写法（`cfg(windows)`、`cfg(unix)`、`cfg(target_os`、`cfg(target_family`、`std::os::`）只许写在名叫 `os.rs`、`os_*.rs` 的文件里。
- 内核（`crates/agent-kernel/src/`）不用 `std`、`unsafe`、`unwrap`、`expect`、`panic!`、下标取值、`_ =>` 兜底枚举。
- `crates/*/src/tools/`、`crates/*/src/ext/` 里不用 `std::fs`、`tokio::fs`、`std::process`、`tokio::process`，一律经 `Env`。
- 密钥（API key、令牌、`Authorization` 头的值）不进日志、报错、事件、提示词。
- 测试不用固定端口（绑 `127.0.0.1:0`），路径用临时目录拼（不写死 `/tmp`、盘符），不调 `set_var`、`remove_var`。
- 测试函数的名字不另起：一个用例一个测试函数，用例名是 `snake_case` 的就用它当函数名；用例名是中文的（Phase 2 的卡），起一个 `snake_case` 的函数名，并在函数上面一行写注释 `// 用例：<用例名>`。例外：集成卡（id 里是 `-X`）写明“测试函数一个”并给出函数名的，照卡写：几个用例是这个函数里依次的检查点（同一个会话前后几次运行，拆不开），每个检查点的断言消息以用例名开头。
- 代码注释只引用 `docs/02-architecture.md` 编号表里的编号和它的节号。
