# OpenAgent 的 Bugbot 规则

照下面每条查这个 PR 的改动。违反了就在那一行留评论，开头写“违反第 <n> 条”。每条是一句规则加一个反例。

怎么认这个 PR 是哪张卡：标题以 `[<id>]` 开头，分支是 `task/<id>`。卡在 `docs/tasks/*.json` 里；每个文件归哪张卡，按任务卡的 `owns`（实现文件）和 `tests`（测试文件）判断（`python3 -I tools/plan.py card <id>`，或 `docs/tasks/*.json`）；冻结文件在 `docs/tasks/frozen.json`。`<id>` 里带 `-G` 的是骨架卡，卡里 `trunk` 为 `true` 的是主干卡：这两种不受第 7、8 条限制。

1. 内核不用 std：`crates/agent-kernel/src/` 里只许用 `core` 和 `alloc`，不许出现 `use std`、`std::` 路径或 `extern crate std`。
   反例：`use std::collections::HashMap;`
2. 内核不用 unsafe：`crates/agent-kernel/src/` 里不许有 `unsafe` 块、`unsafe fn` 或 `unsafe impl`。
   反例：`let s = unsafe { core::str::from_utf8_unchecked(bytes) };`
3. 内核不用 unwrap、expect、panic：出错时返回错误值，或者走规则里写好的分支。
   反例：`let n: u64 = text.parse().unwrap();`
4. 内核不用下标：取元素和切片都用返回 `Option` 的 `get`、`first`、`split_first` 这类方法。
   反例：`let first = items[0];`
5. 内核的 `match` 不许用 `_ =>` 兜底枚举：每个变体写出名字，以后加了新变体，编译器才会指出漏处理的地方。
   反例：
   ```rust
   match mode {
       CancelMode::Graceful => cancel::cancel_graceful(&mut tx),
       _ => cancel::cancel_now(&mut tx),
   }
   ```
6. 不留 `todo!()`：任务卡的 PR 改过的源文件里不许再有 `todo!()`（骨架卡新建的桩除外；全仓库在门槛 G1 由 `tools/check_rails.sh --gate g1` 统一查）。
   反例：卡的 `owns` 里某个文件实现了一个函数，同一个文件里另一个函数还是 `todo!()`。
7. 只改这张卡的文件：任务卡的 PR 只许改这张卡 `owns`、`tests` 里的文件（`python3 -I tools/plan.py card <id>`，或 `docs/tasks/*.json`），不许改冻结文件（例如 `Cargo.toml`、`Cargo.lock`、各包的 `lib.rs` 和 `mod.rs`、`register()`、`deps.allow`、CI 配置、`tests/data/` 下的数据），也不许改别的卡的文件。
   反例：标题以 `[P1-K05]` 开头的 PR 改了 `crates/agent-kernel/src/lib.rs`。
8. 实现不改测试：PR 的第一个提交（`[<id>] test:`）之后的提交不许改 `crates/*/tests/` 下的任何文件（下面写明的例外除外）；测试错了只能交给强模型重做两次提交。；老测试里的帮手，返回的东西里有写死的值的，没在卡的 `how.change` 点名就不许改函数体，只许给结构体加新字段、在 `match` 最后加新分支；点了名、里面没有断言和 `panic!` 的可以改，写在 `let` 里的数字和文字照旧不许动。许：给 `P { a: 1 }` 加 `b: 2`。不许：没点名就把 `P { a: 1 }` 改成 `P { a: 2 }`，或者先存变量再改。
