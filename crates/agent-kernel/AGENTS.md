# agent-kernel 写法（给执行模型看）

结论：这个包是无条件的 `#![no_std]`，只用 `alloc`。下面每条都由编译器、clippy 或 CI 的脚本查，违反了 PR 过不了。

## 1 每个文件的开头

```rust
use crate::prelude::*;
```

- `prelude` 里有：`String`、`ToString`、`Vec`、`Box`、`BTreeMap`、`BTreeSet`、`format!`、`vec!`、serde 的 `Serialize` 和 `Deserialize`、本包全部公共类型、decide 用的 `Tx`。
- 缺什么先看 `prelude.rs`。`prelude.rs` 是冻结文件（X2），不许改。

## 2 能用的和不能用的

| 要做的事 | 用这个 | 不许用 |
|---|---|---|
| 字符串 | `String`、`&str`、`format!` | `std::string` |
| 列表 | `Vec`、切片 | 无 |
| 映射、集合 | `BTreeMap`、`BTreeSet` | `HashMap`、`HashSet`（no_std 里没有，也不许引别的包补） |
| 取第几个 | `.get(i)`、`.first()`、`.last()`、`.split_first()`、`.iter()` | `a[i]`、`&a[i..j]`（`clippy::indexing_slicing`） |
| 处理 `Option`、`Result` | `match`、`if let`、`let`-`else`、`?`、`.unwrap_or(默认值)` | `.unwrap()`、`.expect("说明")` |
| 匹配枚举 | `match` 把每个变体写出来 | `_ =>`（`clippy::wildcard_enum_match_arm`） |
| 出错 | 返回 `Err(Reject::Unexpected)` 这样的拒绝原因，或返回占位值 | `panic!`、`unreachable!`、`todo!`、`unimplemented!`、`assert!`（都会 panic） |
| 加法、减法 | `checked_add`、`saturating_add`、`saturating_sub` | 可能溢出的 `+`、`-`（溢出在调试构建里会 panic） |
| 时间、编号 | 从参数里拿（`now_ms`、事件的 `seq`） | 时钟、随机数、环境变量 |
| 调试输出 | 在 `tests/` 里看结果 | `println!`、`dbg!`、`eprintln!` |

- 不许写 `extern crate std`，没有例外（X3，CI 查）。
- 不许 `unsafe`（`#![forbid(unsafe_code)]`）。
- 不许加依赖。依赖只有 `serde` 和 `serde_json`，传递闭包和 `deps.allow` 逐行一致（X14）。
- 不许开 `serde_json/preserve_order`（X14）。

## 3 测试

- 测试只放 `tests/`，源码里不写 `#[cfg(test)]`（X3）。
- 测试是普通程序，可以用 std；但只能用本包的公共接口。
- 测试数据在 `tests/data/vectors/` 和 `tests/data/golden/v1/`，归 CODEOWNERS 管，不许改。

## 4 序列化约定（S1–S6）

- 事件信封是 `Event { v, seq, at_ms, body }`，`v` 现在是 1（`LOG_VERSION`）。
- 带数据的枚举一律 `#[serde(tag = "type")]`，变体名照 Rust 写（大驼峰），字段名蛇形。只有单元变体的枚举写成字符串；例外只有 `GrantBy`，它也带 `#[serde(tag = "type")]`，写成 `{"type":"Rule"}` 或 `{"type":"Approval"}`。
- `Option` 字段：`#[serde(default, skip_serializing_if = "Option::is_none")]`。`Vec`、`Labels`：`#[serde(default)]`，总是写出来。
- 列表里不用元组，用带名字段的结构（例如 `GateItem { call, outcome }`）。
- `Block` 和 `EventBody` 的反序列化手写在 `codec.rs`：不认识的 `type` 整条留成 `Unknown(Json)`，写回原样。
- 以后加的字段一律 `#[serde(default)]`；给已有枚举加变体要把 `v` 加一。

## 5 decide 怎么写（K1）

- `decide/mod.rs` 只做分派，冻结，不许改。每条规则一个 `pub(crate) fn`，签名是 `fn(tx: &mut Tx, 输入的字段) -> Result<(), Reject>`。
- 规则只读 `tx.state()`（草稿状态），用 `tx.emit(事件体)` 产生事件，用 `tx.effect(要做的事)` 发要做的事。
- 返回 `Err(reject)` 就整体拒绝，不产生任何事件。所以先查完能不能收，再产生事件。
- 接受但什么都不产生，返回 `Ok(())`。
- 公共函数在 `decide/common.rs`：`step`（K3）、`advance`（K4）。预算只在 `step` 里查。

## 6 桩和压警告

- 内核的桩返回占位值，不 panic，不写 `todo!()`（X15）。
- 骨架必须 0 警告：CI 里 clippy 是 `-D warnings`。压“没人用”（`dead_code`）只有两种写法：
  1. `#[expect(dead_code, reason = "P0-2 桩：<什么时候删>")]`：只放在“第一个调用者和它归同一张任务卡”的条目上。那张卡接上调用之后，编译器报这条期望落空（`unfulfilled_lint_expectations`），就在那张卡的实现提交里删掉这个属性。内核现在有 4 个，都归主干卡 P1-K02：
     - `src/tx.rs` 的 `struct Tx` 上：`#[expect(dead_code, reason = "P0-2 桩：主干任务实现 emit、规则用上草稿状态之后删掉这一行")]`。
     - `src/tx.rs` 的第二个 `impl Tx`（`state`、`emit`、`effect`）上：`#[expect(dead_code, reason = "P0-2 桩：规则接上调用之后删掉这一行")]`。
     - `src/decide/common.rs` 的 `step`、`advance` 上各一个：`#[expect(dead_code, reason = "P0-2 桩：规则接上调用之后删掉这一行")]`。
  2. `#[allow(dead_code, reason = "骨架")]`：别的条目一律用这个，免得一张卡为了删别人文件里的一行而越界。门 G1 的栏杆脚本查全仓库不再有带“骨架”字样的 `allow(dead_code)`，由收尾的主干卡统一清掉。内核现在没有这种。
- 别的 lint：clippy 报了先改代码。要压，必须写 `#[allow(clippy::<名字>, reason = "<真实理由>")]`，并写进 PR 说明；理由里不许写“骨架”。冻结的公开类型不为过 lint 改形状。内核现在有 2 个，留着不动：
  - `src/wire.rs` 的 `Update` 上：`#[allow(clippy::large_enum_variant, reason = "事件是这个枚举的主要内容；把它装箱只会让每条事件多一次分配")]`。
  - `src/decide/model.rs` 的 `model_done` 上：`#[allow(clippy::too_many_arguments, reason = "参数和 Input::ModelDone 的字段一一对应")]`。
- `src/` 里不许写不带 `reason` 的 `allow` 或 `expect`。
- `tests/common/mod.rs` 开头的 `#![allow(dead_code)]` 是冻结的测试资产（每个测试入口只用到一部分运行器），不动。
