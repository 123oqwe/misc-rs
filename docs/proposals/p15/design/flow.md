# 图规则 `flow`

## 0 一句话 {#flow-0}

`agent-flow` 只算不做：把任务的图和已经发生的事给它，它说出每一步现在该干什么；跑到一半能改图、换模型，只重做真正受影响的部分；断电后重算，答案一样。

## 条目对照

| 条目 | 在哪一节 | 卡 |
|---|---|---|
| RUN-02 | 1、4.1 | F02、F03、F07 |
| RUN-06 | 9.1、9.4 | F11、F12、F21 |
| GOAL-08 | 11 | F18 |
| ART-11 | 5.4、8.3 | F10、F16、V05 |
| LOOP-03 | 6.4、6.6 | F19、F20、F23、F24 |
| GRA-01 | 2.1、2.3 | F04、F05、F06、F19 |
| GRA-02 | 2.2、6.1、6.2、6.4 | F08、F17 |
| GRA-03 | 2.2 | F03、F24 |
| GRA-04 | 6.1、7 | F01、F08、F09 |
| GRA-05 | 10.1 | F13 |
| GRA-06 | 8.1、8.2、8.3、8.6 | F15、F16、F20、F23、F25、F26 |
| GRA-07 | 5.3 | F10、F20、F26 |
| GRA-08 | 2.1、8.1 | F03、F15、F25 |
| GRA-09 | 2.2、5.5 | F11、F20 |
| GRA-10 | 8.4、8.5 | F15、F16、F25、M36、R27 |
| WAIT-04 | 9.2、9.3、9.4 | F10、F22 |
| WAIT-05 | 9.1、9.4 | F12、F14、F22 |

## 1 编号、分级、版本 {#flow-1}

**做完是什么样**：拿到一个编号，就能说出它是哪一级、上级是谁、第几版、结束没有。

**怎么做**

| 级 | 代码 | 编号 | 父级 | 负责人 | 版本 | 结束状态 | 能怎么变 |
|---|---|---|---|---|---|---|---|
| 流程版本 | `flow`+`version` | 名字+整数 | 无 | 发布的人 | `version` | 停用 | 发布后内容不变，要改就发新版 |
| 运行 | `run` | `r…` | `(run, path)`，可空 | `owner` | `revision` | done incomplete failed canceled | 第 5 节；结束的能改图或重试再打开 |
| 计划版本 | `revision` | 运行+整数，从 1 起 | 运行 | 提改动的人 | 自己 | 被下一版换掉 | 只增 |
| 任务 | `node` | 路径 | 所在作用域 | `owner`，没写用运行的 | `gen` | done failed skipped canceled | 第 5.2 节的表 |
| 尝试 | `attempt` | 路径+整数 | 任务 | `using.agent` 或执行器 | 不变 | Ok Blocked Failed Unknown Canceled | 开始一次、结束一次 |
| 会话 | `session` | 见约定第 2 节 | 尝试 | 同上 | 一期的 | 一期的 | 归 `base` |
| 调用 | `call` | 一期的 | 会话 | 同上 | 不变 | 一期的，含“结果不明” | 归内核 |

“不明”不是结束：步骤停在 `held`，直到查清或你说了算。

- F-1 `Path`：根是空串。`p.node(id)`：根下是 `id`，否则 `p-id`。`p.item(n)`：`p-n`。**作用域**（一份正在跑的子图）也用路径当名字：map 第 3 项是 `research-3`，loop 第 2 轮是 `fix-2`，子流程就是步骤自己的路径。项从 0 数，轮从 1 数。
- F-2 尝试号在一条路径上**只增不减**，作废、重来、换轮都不从 1 重数。用到第几号记在 `RunState.tally[path].last`，步骤删掉也不清；第几次停下来（`nth`）同样记在那里、同样不清，不然删掉又加回来的步骤会认成旧的那条等待。理由：会话编号里没有“代”，从 1 重数会接上旧会话。
- F-3 会话编号由运行器拼（要算 sha256，本包没有这个库），本包只给 `Path`。`p.scope()` 是它所在的作用域：去掉最后一段，根下的是空串。拿着编号去问，任务的上级、版本、结束没有在 `RunState` 里，步骤的在 `nodes[路径]` 里，不另建一张表。

**为什么**：代、尝试、轮分开记，迟到的结果才认得出来。没选“每次重来换一个新路径”：名字越改越乱。

**现有代码**：一期只有会话和调用两级（`docs/04-spec/01-kernel-types.md`）。**套用还是自己写**：自己写，约 80 行（估计）。

**怎么测**：`path_join_no_collision`（步骤 `a`、`a_1` 和 map 第 1 项互不相同）；`attempt_number_survives_void`（作废两次，号是 1、2、3）；`nth_survives_remove_and_add_back`（删掉又加回来的 human 步骤，新开一条等待）；断电：`tally_same_after_replay`；不许误伤：`long_path_ok`（八层嵌套照样能用）。只拿编号反查：`an_id_alone_tells_level_parent_version_and_end`。

## 2 图 {#flow-2}

### 2.1 读进来 {#flow-2-1}

**做完是什么样**：你写的文件、规划 agent 给的 JSON、外部脚本的输出，走同一个入口；写错了一次列全，每条说清在哪、怎么改。

**怎么做**

```rust
pub fn read(raw: &Json, ctx: &CheckCtx) -> Result<Graph, Vec<Problem>>;  // graph.rs；里面就跑 check。TOML 由 flow_file 先转成 Json
pub struct Problem { pub at: String, pub msg: String }  // at 例：nodes.write.prompt
pub struct CheckCtx { pub names: BTreeMap<Field, BTreeSet<String>>, pub args: BTreeMap<String, Json>, pub inputs: Option<Json>, pub flow: Option<String> }
// Field = Role Agent Tool Model Executor Env Preset Skill Flow Checker Ext；某一类没给 = 这一类不查。args = 每个验收器的参数格式
/// 一条验收。写在图里是 { use = "tests", id = "unit", run = "cargo test" }
pub struct CheckSpec { pub use_: String /* 键名 use */, pub id: Option<String>, pub required: bool /* 默认 true */,
    pub if_unknown: IfUnknown /* ask（默认）| note */, pub args: Json /* 其余的键 */ }
```

- F-4 `read` 先逐个键核对再转成类型，再对读得出来的步骤跑 `check`：不认识的键和种类、缺必填、类型不对、图的毛病，收齐一起报，改一次就够。读坏的步骤当它在，不另报“没有这一步”。两类毛病排在一起，先后照图里的位置。
- F-5 省略的写成默认：`join=all`、`rest=cancel`、`optional=false`、`writes=unknown`；验收项 `required=true`、`if_unknown=ask`；`tries`、`limits` 留空，用任务的设置。存进事件的是补全后的图。
- F-6 **自动补依赖**：`join=all` 的步骤，模板（`prompt inputs args ask writes claims`、`wait` 的 `on`、`who.*`、`checks` 的参数，能写 `{{…}}` 的键全算）、`when`、`over`、`check.of` 里直接用到同一层的某一步，而它不在上游里，就补进 `needs`。`join` 是 any、at_least 时不补，报 C10。`body` 里用到外层的步骤，补在外面那个 map、loop 上。理由：漏写依赖好猜；any 补一条会改变意思。
- F-7 谁交的图都走 `read`，规则一样。流程编辑器交出同样的 JSON 就能替换。
- F-107 `CheckSpec` 除了 `use id required if_unknown`，其余的键原样收进 `args`。`CheckCtx` 的 `Checker` 和 `args` 来自 `verify::names()`（`verify.md` 1.1）：`use` 不认识报 C17；`args` 里的模板照 C09、C10、C13、C18 查；没有模板的键，对着那个验收器的参数格式查，报 C24。文件里带别的键不算 C03。验收时的替换由验收器做（V-2）。
- F-108 `who` 的每一项都能写模板，`map` 里就能一项一个模型、一个角色：`who = { model = "{{item.model}}", env = ["{{item.env}}"] }`。开始那一刻由 `look` 换好再交出去；换出来是 `null` 或空文字，就当没写，往上一层找；不是文字、列表里不是文字的，就绪时由推导落 `ended{GiveUp}`（`bad_input`，`who.model is <类型>, expected string`），和 F-60 的 `over` 一样。带模板的名字在 `check` 时查不了，开工选配置时查，没有就是 `missing_cap`。`who` 里的引用不进 `Input`（F-24）：换谁做，不作废已经做完的。`writes`、`claims` 也一样能写：`writes = ["out/{{item.name}}.md"]`，`map` 的各项就能同时各写各的；换出来出了工作区的，落 `ended{GiveUp}`，文字照 C22。

### 2.2 十种步骤 {#flow-2-2}

约定的九种，加一种 `ext`（编进程序里的步骤）。

| `kind` | 字段（带 * 必填） | 默认 | 谁推动 | 输出 |
|---|---|---|---|---|
| `agent` | `prompt`*、`inputs` | | 执行器 | 按 `out`；没写是最后一段话 |
| `tool` | `tool`*、`args` | `{}` | 执行器 | 工具结果 |
| `ext` | `use`*、`args` | `{}` | 扩展登记的执行器 | 同 tool |
| `check` | `of`*、`on_fail` | `rework` | 验收器 | `{pass, results}` |
| `wait` | `on`、`after_ms`、`until_ms`（至少一个）、`timeout_ms`、`on_timeout` | 不超时；`fail` | 等待模块 | 等来的内容；到点是 `null` |
| `human` | `ask`*、`options`、`timeout_ms`、`on_timeout` | 7 天（`[run] hold_days`，等待模块填）；`fail` | 待办 | 回答，按 `out` 查 |
| `choose` | `cases`*（`{pick, when}` 按顺序）、`default` | 无 | `decide` 自己 | `{pick}`；都不成立又没写 `default` 是 `null` |
| `map` | `over`*、`body`*、`at_once`、`max_items`、`pass`、`early` | 不限、1000、`all`、`false` | `decide` 自己 | 每项的结果，按列表顺序，没做成的位置是 `null` |
| `loop` | `body`*、`max_rounds`*、`until`、`stall` | 无；见 9.3 | `decide` 自己 | 最后一轮的结果 |
| `flow` | `name`、`version`、`inputs`；第 2B 批起 `name` 能换成 `graph`（F-118），两样正好写一个 | 开始时最新的发布版 | 驱动器取图 | 那条流程、那张图的 `output` |

- F-8 `on` 里的 `{{…}}` 先替换好，再放进 `OpenWait` 交给等待模块；替换以外的内容 `flow` 不看。`after_ms`、`until_ms` 是到点就算等到；`timeout_ms` 是等不到。`on_timeout` 只有 `fail` 和 `{use = 值}`（当作等来了这个值）。
- F-9 `check` 的 `on_fail = "rework"` 退回被验的步骤（5.4）；`"report"` 只交结论，自己算 `done`，给 loop 的 `until` 用。
- F-10 `who.agent` 写岗位名就是派给长期岗位，记忆、预算、权限用它自己的；写 `"auto"` 是开工时由系统挑一个（`team.md` A-86）；不写就是临时的。岗位忙，步骤排队；岗位停用了，运行器报 `missing_cap`，走 9.1。
- F-11 扩展能加四样东西，都不加新机制：新步骤 = `ext`；新条件、新停止办法 = 让一个 `ext` 或 `tool` 步骤交出真假，再用 `when`、`until` 去看；新验收器 = 登记 `Verifier`。

### 2.3 检查 {#flow-2-3}

`check(graph, ctx)`：用自己的栈，不递归；返回全部毛病，按图里的顺序。

| 号 | 文字（照抄，尖括号处填值） |
|---|---|
| C01 | `nodes.<id>: duplicate step` |
| C02 | `nodes[<n>].id: "<x>" must match [a-z][a-z0-9_]{0,23}` |
| C03 | `<at>: unknown key; did you mean "<k>"?`（差两个字母以内才带后半句） |
| C04 | `nodes.<id>.kind: unknown kind "<x>"`；`nodes.<id>.use: no extension provides "<x>"` |
| C05 | `<at>: required` |
| C06 | `nodes.<id>.needs: no step "<x>"` |
| C07 | `cycle: a -> b -> a`（写出整个环，从字母最小的开始）；`body` 里的环前面带位置：`nodes.fix.body: cycle: a -> b -> a` |
| C08 | `nodes.<id>.join: at_least <n> but only <m> needs` |
| C09 | `<at>: bad reference "<x>"; write {{steps.<id>.output}}, or {{{{ for a literal {{` |
| C10 | `<at>: uses "<x>" but does not need it` |
| C11 | `<at>: step "<x>" has no output field "<f>"` |
| C12 | `<at>: expected <t>, step "<x>" gives <u>` |
| C13 | `<at>: no input "<x>"` |
| C14 | `nodes.<id>.max_rounds: required, a loop must have a limit` |
| C15 | `<at>: graph has no steps` |
| C16 | `graph has <n> steps, limit 1000`；`<at>: nested <n> levels, limit 8` |
| C17 | `<at>: no <role> "<x>"` |
| C18 | `<at>: {{item}} only works inside a map`；`{{round}}`、`{{last}}` 换成 `a loop` |
| C19 | `<at>: unsupported keyword "<k>"` |
| C20 | `<at>: step "<x>" never picks "<v>"` |
| C21 | `nodes.<id>.name: flow "<x>" calls itself` |
| C22 | `nodes.<id>.writes: "<p>" is outside the workspace` |
| C23 | `nodes.<id>: needs "on", "after_ms" or "until_ms"` |
| C24 | `nodes.<id>.checks[<n>]: <参数格式的第一条错误，去掉开头的 output.>` |
| C25 | `<at>: expected <类型>, got <类型>` 等，说法照 F-22，例 `nodes.write.optional: expected boolean, got string` |
| C26 | `<at>: write exactly one of eq, ne, lt, le, gt, ge, in, exists` |
| C27 | `nodes.<id>: write exactly one of "name", "graph"`；`nodes.<id>.graph: expected one reference like {{steps.split.output}}` |
| C28 | `nodes.<id>.claims[<n>]: mode "use" needs a name like build:linux and a max from 1 to 1000`；`nodes.<id>.claims[<n>]: "max" only works with mode "use"` |

- F-12 C11、C12 只在上游写了 `out` 时查：`properties` 里没有就报；`over` 要 `array`，`lt le gt ge` 要数字或文字。没写 `out` 的不查；`tool` 步骤没写的，运行器在查以前先用工具自己写的 `output` 填上（`runner.md` R-194）。
- F-110 位置：C16 前半句和根上 C07 的 `at` 是空的，只有后面的文字；**C07 每层 `body` 各查各的**，套几层查几层，里面那层的 `at` 写成 `nodes.fix.body`，两层里重名的步骤不是同一步，不连着（理由：循环里面两步互相等，谁也开不了，任务一直 `active`，不花钱、不报错，也不说在等什么）；C15 是 `nodes` 或 `nodes.<id>.body.nodes`；C07 的 `a -> b` 是“a 要 b”；C16 的嵌套从第一层 `body` 数 1，根不算。C22 带模板的，开始时才查。引用了不存在的步骤是 C09。C03、C04、C05、C25、C26、C27、C28 在读入时查，其余在 `check` 里。没写 `max_rounds` 归 C14：读入时先当它空着，不另报 C05。
- F-13 C16 只防写错：map 展开、循环轮数不算在里面，它们看 5.5 的总闸。

**为什么**：十种步骤加一种边，盖住了清单里的全部结构。没选“脚本就是图”：运行中没法改，也没法在跑之前检查；两者做出来的质量谁好，没查到数据。

**现有代码**：没有图。报错的写法照 `docs/04-spec/12-errors.md`。**套用还是自己写**：自己写，`graph.rs` 约 350 行、`check.rs` 约 400 行（估计）。`petgraph` 的环错误只给一个点，省不下代码（`Rust选型/flow.md`）。

**怎么测**：`check_reports_all_at_once`（一张图五处错，出五条）；`bad_key_and_bad_ref_in_one_go`（两类错一次报全）；`cycle_text`；`unknown_kind_rejected`、`loop_without_limit_rejected`；`auto_need_added`；`deep_graph_no_stack_overflow`（1000 步一条链）；不许误伤：`minimal_graph_ok`（只有 `id kind prompt`）、`no_out_no_type_check`、`ext_kind_registered_ok`、`check_args_with_template_not_type_checked`。F-107、F-108：`check_spec_defaults`、`bad_check_args_reported`、`wait_on_template_is_filled_and_adds_need`、`who_from_item_per_map_item`、`changing_who_ref_keeps_done_step`、`map_items_write_their_own_files`（各项 `claims` 不撞，一起跑）。

## 3 取值、条件、输出格式 {#flow-3}

**做完是什么样**：上一步的结果原样填进下一步；网页里的花括号不会被当成模板；格式错了指到哪个字段。

**怎么做**

```rust
pub fn render(tpl: &Json, get: &dyn Fn(&Ref) -> Json) -> Json;  // 只走一遍
pub fn refs(tpl: &Json) -> Result<Vec<Ref>, Vec<Problem>>;  // 用到了哪些
pub fn quote(text: &str) -> String;  // 把 {{ 变成 {{{{
pub fn find(state: &RunState, at: &Path, r: &Ref) -> Json;  // 在这个作用域里取这个引用，规则是 F-18、F-19
pub fn eval(cond: &Cond, get: &dyn Fn(&Ref) -> Json) -> bool;
pub fn parse(raw: &Json) -> Result<Schema, Vec<Problem>>;  pub fn validate(s: &Schema, v: &Json) -> Vec<Problem>;
pub fn fill(decl: &BTreeMap<String, Json>, given: Json) -> Result<Json, Vec<Problem>>;  // F-119：流程的参数，补默认值、查格式
```

- F-14 写法：`{{` 可有空格、引用、可有空格、`}}`。引用 = 根加 `.段`；段是 `[A-Za-z0-9_-]+`，碰到数组时段是下标。根只有约定 5.2 的六种。
- F-15 要写字面的 `{{` 就写 `{{{{`；单独的 `}}` 原样。运行器把**你在对话里说的话**做成图之前先过 `quote`，不然一段带花括号的网页模板就让任务建不起来。
- F-16 整个字符串正好是一个引用，换成原来的值，类型不变；夹在文字里，字符串原样放，别的放紧凑 JSON。
- F-17 换进来的内容**不再找模板**：上一步的输出是外来文字，不能借它取别的值。
- F-18 取不到就是 `null`：上游被跳过、失败、还没做完，或者没这个字段。
- F-19 名字从里往外找：先本作用域，再外面包着它的步骤的上游。子流程是墙，只看得见自己的 `inputs`。`item`、`index`、`round`、`last` 找最近的那层 map、loop。`{{last.x.output}}` 是上一轮 `x` 的输出，没有上一轮就是 `null`。取值只有 `value::find` 一处写，就绪、开始、重算、展开都调它。
- F-20 条件一次只写一个算符。`eq ne` 比整个值；`lt le gt ge` 两边都是数字或都是文字（按字节序，日期写 `2026-01-31` 就能比），否则不成立；`in` 右边要是列表；`exists = true` 是“不是 `null`”。`all []` 成立，`any []` 不成立。**求值不会出错**，类型不对就是不成立。
- F-21 输出格式认 `type`（可以是列表）`properties required additionalProperties items enum const minimum maximum exclusiveMinimum exclusiveMaximum minLength maxLength minItems maxItems`；`title description default examples format $schema` 收下不查；`pattern uniqueItems minProperties maxProperties multipleOf` 也收下不查：它们只多加一条限制，少查一条不会认错结构，别的工具导出来的格式里又很常见。`anyOf oneOf allOf not $ref if then else` 这些不认就会判错结构，报 C19。
- F-22 错误文字：`output.items[2].name: expected string, got number`；`output.name: missing`；`output.x: not allowed`；`output.n: must be >= 1`；`output.kind: must be one of "a", "b"`；另有 `must be <= 10`、`must be > 0`、`must be < 5`、`length must be >= 3`、`length must be <= 2`、`expected string or null, got number`。数字按值比，1 等于 1.0，条件里的 `eq` 也是。最多 20 条，后面写 `and <n> more`。用自己的栈，最深 64 层，再深报 `<at>: too deep`。
- F-119 **参数先补齐、再查，不对就不开工**（第 2B 批）。`fill(decl, given)`，`decl` 是流程的 `[inputs.x]`，逐个参数看：没给、或者给的是 `null` 而它不收 `null` 的，用 `default`；没有 `default` 就报 `inputs.vendors: missing`。给了的照 `validate` 查；不合、给的又是一段文字，就把这段文字当 JSON 读一遍，读出来合格的用读出来的（`--input n=3` 是数字 3，`"true"` 是真），还不合就照 F-22 的话报，开头换成 `inputs.`：`inputs.n: expected number, got string`。没声明的键原样留着。最多 20 条。只有两处调它：照流程建任务以前（`runner.md` R-32），子流程展开以前（F-56，不合是 `GiveUp`，`bad_input`）。理由：不查的话，少给一个、把数字写成文字，任务照样建起来，跑到一半才坏；定时和外面通知开出来的，就是半夜坏。命令行、网页、通知送来的都是文字，能读准的替你读准，不用在哪个入口另写一套。

**为什么**：只取值、不算，图才能在跑之前查完。没选现成的模板和表达式库：只用得到一点点，却要跟着处理爆栈（<https://github.com/mitsuhiko/minijinja/issues/1075>）和 panic（<https://github.com/cel-rust/cel-rust/issues/473>）。没选 `jsonschema`：多带 35 个包，默认还会联网取引用。

**现有代码**：没有。**套用还是自己写**：`value.rs` 约 220 行，`schema.rs` 约 220 行（估计）。测试数据用 JSON Schema 官方测试集里对应这些关键字的样例（MIT，<https://github.com/json-schema-org/JSON-Schema-Test-Suite>），骨架卡放进 `tests/data/flow/json_schema/`，在 `THIRD_PARTY.md` 登记。

**怎么测**：`whole_ref_keeps_type`、`value_with_braces_not_rendered`、`missing_is_null`、`inner_name_wins`、`flow_is_a_wall`、`compare_mismatch_false`、`schema_official_cases`、`schema_error_text`、`depth_65_reported`；不许误伤：`quote_roundtrip`（带 `{{` 的用户原话进出一字不差）、`nullable_type_list_ok`。

## 4 状态和事件 {#flow-4}

### 4.1 状态比约定多哪些字段 {#flow-4-1}

**做完是什么样**：一个任务的全部情况就是一个 `RunState`，把事件从头折一遍就能得到。

**怎么做**：约定 5.3 的字段照旧（`scopes`、`nodes` 的值是 `Arc`，改法见 F-115），补下面这些。

```rust
pub struct RunState { /* 约定 5.3 的 */
    pub parent: Option<(RunId, Path)>, pub owner: String,  // RUN-02
    pub settings: Settings,  // 建任务时定死，set_limits 能改
    pub deadline_ms: Option<u64>, pub paused_ms: u64, pub starts: u32, // 总闸，5.5
    pub tally: BTreeMap<Path, Tally>,  // Tally { last: u32, nth: u32, paid: BTreeMap<u32, Spent> }，步骤删了也留着
    pub missing: Vec<Missing>, pub output: Option<Json>,  // 收尾时写：Missing { path, why }
    pub replans: u32,  // 因为新情况问过几次规划方，F-116
    pub unread: Option<String>,  // 见 F-31
}
pub struct Settings { pub rounds: u32 /*2*/, pub attempts: u32 /*3*/, pub switches: u32 /*2*/, pub parallel: u32 /*4*/,
    pub max_starts: u32 /*20000*/, pub max_nodes: u32 /*20000*/, pub hold_ms: u64 /*7 天，[run] hold_days*/,
    pub replans: u32 /*3，[run] replans*/ }
pub struct Scope { pub graph: Graph, pub inputs: Json, pub item: Option<Json>, pub flow: Option<FlowRef>,
    pub revs: BTreeMap<NodeId, u32> }  // 哪一步最后是第几版动的；没记 = 没动过
pub struct NodeState { /* 约定 5.3 的 */
    pub again: Again,  // Same（同一会话接着）| Fresh（新会话，头一次也是它）：下次怎么开始
    pub swap: bool,  // 在跑着，但用的东西改了，还没换（8.4）
    pub note: Option<String>,  // 要送进会话、还没收到回音的话
    pub then: Option<Then>,  // 停稳以后：Fresh Again Cancel Drop Fail(FailKind)
    pub stop: Option<StopMode>,  // soft 停在安全点 | now 马上
    pub bad: u32, pub fixes: u32, // 这一代失败了几次；这次尝试返工了几轮
    pub using: Option<Using>, pub spare: u32,  // 这次实际用什么；还剩几个备用模型
    pub input: Option<Input>, pub kept: bool,  // 开始时依据什么；手上的 output 是不是通过过的
    pub writes: Writes,  // 这次尝试定实的，`started` 带来；报告没写 `wrote` 时看它（F-38）
    pub made: u64, pub wrote: u64,  // 结果最后一次变了、最后一次真写了东西，各是第几号事件；0 = 没有
    pub started_ms: Option<u64>,
    pub mark: Option<Mark>, pub same: u32,  // 9.3
    pub given_up: bool, pub why: Option<String>, pub owner: Option<String>,
    pub order: Vec<u32>, pub base: u32,  // map 的项顺序；loop 从第几轮起算
    pub nth: u32,  // 第几次停下来等人、等事；等待和待办靠它去重
    pub news: Option<News>,  // 做的时候发现的、会改变计划的事，还没答；News { text, seq }，F-116
    pub keep: bool,  // 这次没做成就用手上那份结果，F-129
    pub results: Vec<CheckResult>,   // 它的 `evidence: Vec<Evidence>`；`Evidence`、`EvidenceKind` 照 `verify.md` 1.1，也放 `graph.rs`
}
pub struct WaitRef { pub id: Option<String>, pub spec: Json }  // 约定 5.3 的 wait 字段。spec = 等什么；id 开了等待才有
/// 这一步是依据什么做出来的。8.3 用它判断结果还算不算数。
pub struct Input { pub def: Json, pub refs: BTreeMap<String, Json>, pub from: BTreeMap<NodeId, From>, pub outer: u64 }
pub enum From { Open, Got { made: u64, files: u64 } }  // Open = 开始时它还没停稳
```

- F-23 `output` 只有在 `done` 时才给下游用，任务自己的 `output` 也一样。别的阶段留着的是上一次的东西，给人看，从 `left` 拿（F-91）。
- F-24 `def` = 这一步的种类字段加 `out`，原样不替换，去掉只管快慢和上限的 `at_once max_items max_rounds stall`。`refs` = 用到的引用里（`who checks writes claims` 里的不算），除直接上游以外的那些当时的值。`from` = 每个直接上游：开始时已停稳的记 `Got`，没停稳的记 `Open`。`Got.made` = 上游是 `done` 时它的 `made`，否则 0；重跑出来的和手上的一模一样，`made` 不变。`files` = 那个上游、它里面的步骤、它的全部上游里最大的 `wrote`。`outer` = 外面包着它的步骤的 `files` 最大值。

### 4.2 二十种事件 {#flow-4-2}

外壳：`Event { v: 1, seq, at_ms, by: String, body: Body }`。`Body` 用 `#[serde(tag = "type")]`，名字用下划线小写。

| 事件 | 字段 |
|---|---|
| `created` | `id parent owner graph inputs limits settings flow deadline_ms meta`；`meta` 是运行器的，原样存 |
| `patched` | `base revision ops why switch news`（`news` 见 F-117），加算好的结果 `put:[{scope,node}] del:[{scope,id}] outputs:[{scope,output}]` |
| `voided` | `items:[{path, how, why}]`，`how` 见 8.3 |
| `expanded` | `path order put:[{n,item,inputs,graph}] regraph:[n] drop:[路径] inputs flow`；`regraph` = 留着、但换成新 `body` 的项 |
| `chosen` | `path attempt plan changed:[{field,from,to}]` |
| `started` | `path attempt gen same input body writes limits spare due_ms`；`body` 是替换好的提示词或参数 |
| `reported` | `path attempt gen round outcome spent wrote next fail` |
| `late` | `path what gen attempt round body spent`；`what` = report、judge、wait |
| `judged` | `path attempt round results same mark output next fail`；`output` 是 `{pass, results}`，只有 `check` 步骤 `next = Done` 时才有 |
| `wait_opened` | `path wait kind due_ms` |
| `wait_closed` | `path wait how payload next fail`；`how` = arrived、due、time、dropped |
| `paused` | `why note`；`why` = user crash_loop time cap planned（`planned` 只在建任务的同一个事务里出现，`runner.md` R-198） |
| `resumed` | `shift_ms path`：停了、睡了多久；`path` 空 = 全部，否则只是这一步 |
| `cancel_asked` | `scope mode why`；`why` = user parent not_needed timeout overdue |
| `limits_changed` | `limits settings deadline_ms`，都是改完以后的整份，另带 `was` |
| `released` | `path next output final fail keep`；`keep` 见 F-129；`final` = 这是定论：`GiveUp` 不再等换做法，`Retry` 从头数、不算失败 |
| `owner_changed` | `path owner was`；空路径是整个任务 |
| `skipped` | `path why by:[步骤]`；`why` = when upstream_skipped upstream_failed |
| `round_started` | `path round base put:{inputs,graph}`；`put` 空 = 接着原来那一轮 |
| `ended` | `path next status output missing note reuse fail`；空路径 = 整个任务，否则是 `decide` 自己推完的那些步骤 |

- F-25 `spent` 是**这次尝试从头到现在的总数**，不是增量。折的时候加上“新总数减 `paid` 里的旧数”，再覆盖旧数，同一份报告送两遍也不多算。
- F-26 事件里写算好的结果（`put`、`next`、`output`），折的时候不再算一遍规则。以后规则改了，旧任务折出来不变。`started wait_opened expanded round_started` 和 choose、loop 的 `ended` 都带 `input`，折时记下，`started_ms` 空着就一起记。

### 4.3 怎么折 {#flow-4-3}

`evolve` 不会失败，不碰没提到的字段。每个事件都记 `seq`；阶段每次变成 `waiting held failed`，`nth` 取 `tally.nth+1`，两处一起记；离开 `stopping` 就清 `then stop`（去 `held` 的留 `then`）；`output artifacts` 真变了，`made=seq`。

| 事件 | 做什么 |
|---|---|
| `created` | 状态 `active`，`revision=1`，根作用域，所有步骤 `pending`，`gen=1`，`again=Fresh` |
| `patched` | 换掉、加上、删掉步骤定义；动过的步骤记 `revs`；新步骤 `pending`；在跑的改了时长，`due_ms` 加上新旧时长的差（暂停、合盖推过的不丢）；原来没写时长的，从 `started_ms` 加；改成没有时长的，`due_ms` 清空；`switch` 为真则 `switches+1` |
| `voided` | 逐条照 8.3 的表 |
| `expanded` | 步骤 `running`；第一次开始时按 `limits.time_ms` 记 `due_ms`，以后不改；记 `order`、`inputs`；`put` 建作用域；`drop` 下面的步骤照 8.3 的 `drop` |
| `chosen` | 记 `using spare`；`swap=false` |
| `started` | `running`（`check` 步骤是 `checking`）；记 `attempt`、`tally.last`、`input`、`writes`、`spare`、`due_ms`；`starts+1`；`kept=false`。`same` 为假：`round=0 fixes=0 note=空 mark=空`；为真：`round+1`；`again=Fresh` |
| `reported` | 记钱；`note` 清空；`outcome` 是 Ok 就记 `output artifacts`（带的 `data`、`risks`、`next` 状态里不存：`runner.md` R-107、R-228），`wrote` 为真记 `wrote=seq`；是 Blocked 就记 `wait={id: 空, spec: 它的 need detail files on timeout}`；再照 `next` |
| `late` | 只记钱 |
| `judged` | 记 `results same mark`，带 `output` 的也记下，再照 `next` |
| `wait_opened` | `waiting`，记 `wait.id due_ms` |
| `wait_closed` | `wait` 清空。`arrived`、`due`：`next` 是 Done、Check 就把 `payload` 记成 `output`，再照 `next`。`time`：回 `pending`。`dropped`：**只清 `wait`**，阶段、代、`nth` 都不动，去哪由紧跟着的那条事件定（F-45） |
| `paused` | 状态 `paused`；原来没停着才记 `paused_ms`（停着又换原因，恢复时照第一次算）；**步骤的阶段一个不动** |
| `resumed` | 状态 `active`，`paused` 清空；`running stopping held failed` 的 `due_ms` 往后推 `shift_ms`（不然周五暂停、周一恢复，停着待查的马上过期）；任务的 `deadline_ms` 不推，它是你写的“几点以前”。带 `path` 的只推这一步（在 `running` 时）和包着它的 map、loop、flow |
| `cancel_asked` | 见 F-29 |
| `limits_changed` `owner_changed` | 换成新的 |
| `released` | 有 `output` 就换；`next` 是 Rework、Retry 的 `kept=false`，不会拿旧结果顶；再照 `next` |
| `skipped` | `skipped`，记 `why` |
| `round_started` | 步骤 `running`，`due_ms` 同上，记 `round base`；`put` 建新一轮；上一轮没停的照 `drop`；上上轮以前的从状态里删掉，里面没答的 `news` 先挪给这个 loop（F-116） |
| `ended` | 空路径：写 `status output missing`，`paused` 清空。否则记 `output`，照 `next` |

- F-27 照 `next`：

| `next` | 折成 |
|---|---|
| `Done` | `done`，`kept=true`，`due` 清空 |
| `Check` | `checking`；从 `held` 来的 `round+1`，`fixes` 不加 |
| `Rework{note}` | 叶子步骤在 `running`、`checking` 时：`running`，`round+1`，`fixes+1`，记 `note`。在别的阶段（释放、退回）：`pending`，`again=Same`，记 `note`；只有嫌做得不好的（验收没过、`check_unknown`、`attention`、从 `done` 退回）才 `fixes+1`，等到了答复、查清了动作、修好了钥匙都不加。因为验收没过的，另记一条 `fails`。本来就是 `pending` 的：`again` 不变，话接在原来的 `note` 后面，中间空一行。`again` 已经是 `Fresh` 的（8.3 的 `fresh` 记下的：换了执行器、岗位）不改回 `Same`；在 `checking` 时是 `Fresh` 的也不回 `running`，回 `pending` 开新会话，话照 F-35 接在提示词后面。`check` 步骤：`pending`，`again=Fresh`。map、loop、flow：`running` |
| `Retry{at_ms}` | `final`：`bad=fixes=0`；否则记一条 `fails`，`bad+1`。`again=Fresh`；`at_ms` 不晚于 `at_ms(事件)` 就 `pending`，否则 `waiting`，`due=at_ms` |
| `Wait{why, due}` | `waiting`，`again=Same`，记 `due`。不算失败 |
| `Hold{why}` | `held`，`due = 现在 + hold_ms`（7 天，等人的一律这么久）；外部动作不明的不设 `due` |
| `GiveUp` | `failed`，记一条 `fails`（已经是 `failed` 的不再记），`due = 现在 + 24 小时`（等系统换做法，不是等人）；`final` 为真：`given_up=true`，`due` 清空 |
| `Stopped{then}` | Fresh：`pending`，`again=Fresh`。Again：`pending`，`gen+1`，`bad=fixes=0`，`again=Fresh`；这次交的是 Ok、又没有 `checks` 的，`kept=true`。Cancel：`canceled`。Drop：删掉这一条 |

- F-28 `fails` 每条是 `Fail { attempt, round, kind, note, using, switch, at_ms }`（`switch` = 下次要换备用），每步最多留最近 20 条，作废不清。`kind`、`note` 折的时候不重新判断：`outcome` 是 `Failed` 的用它带的；别的（不合 `out`、验收没过、打转、超时、`Unknown`、没人叫停的 `Canceled`、缺能力、`decide` 自己落的放弃）由 `decide` 算好，写在 `reported judged released wait_closed ended` 的 `fail: {kind, note}` 里，没有失败就省掉。
- F-29 命令是 `cancel{scope, mode, why}`：`why` 只收 `user`（没写就是它）和 `parent`（父任务结束带下来的，`team.md` A-37），原样写进事件；`not_needed timeout overdue` 是 `decide` 自己落的。`cancel_asked` 管 `scope` 自己和它下面的全部步骤（空 = 全部，另记 `cancel`）；这里面在等、带着等待编号的，落 `cancel_asked` 以前先各落一条 `wait_closed{dropped}`（F-45）。`why=timeout` 时，`scope` 自己的 `then` 是 `Fail(timeout)`，里面的是 `Cancel`：

| 阶段 | 变成 |
|---|---|
| `pending waiting held checking` | `canceled` |
| `running` | `stopping`，soft 的 `due = 现在 + 30 分钟`；map、loop、flow 要等里面都停稳 |
| `stopping` | `stop` 取更急的，成了 `now` 就清 `due`；`then` 改 `Cancel`（`overdue` 只改 `stop`，`Drop` 不改） |
| `failed` | `given_up=true`，`due` 清空 |
| 其余 | 不变 |

- F-30 已经结束的任务，折完一条后只要根作用域里有步骤没停稳（6.2），或者这条是 `released` 的 Done，状态就回 `active`，`cancel missing output` 清空，`switches=0`、`replans=0`、`starts=0`：同一个任务天天重开（`auto.md` W-124），不清的话，头几周问满 3 次以后再有新情况就不问了，每小时一次的约 40 天撞上 `max_starts`。只改标题不会重新打开，不会再通知一遍。
- F-31 不认识的事件类型或更大的 `v`：只记 `unread = 类型名`。之后 `decide` 一律拒，`todo` 为空。理由：旧程序猜不出新事件的意思。
- F-115 `evolve` 动 `scopes`、`nodes` 里的东西，一律走 `Arc::make_mut`，没动到的连指针都不变；推导、重算、`todo` 只读。为什么：每条命令都在副本上改，提交成功才换上去（`runner.md` R-21）；两万步整份抄一遍约 75 毫秒（估计），只抄动到的那一步就不占写线程。
- F-131 **`wait` 只在 `waiting` 时有。** 折完一条事件，这一步不在 `waiting`，`wait` 就清空，编号和 `spec` 都清。为什么：`reported{Blocked}` 先记下 `spec` 再照 `next` 走，正在停的步骤（F-39）会带着它回 `pending`；还没开出编号的缺材料步骤被作废，也带着它回 `pending`。留着的话，这一步下次退避进 `waiting`，`todo` 会照这份旧 `spec` 开一条没人要的等待，退避到点也回不来（F-49 只放 `wait` 空着的）。

**为什么**：“步骤完成”用 `ended` 带路径表示，种类仍是约定的 20 种。

**现有代码**：写法照 `crates/agent-kernel/src/tx.rs:46`（在草稿上落一条、折一条）、`crates/agent-kernel/src/codec.rs:154`（不认识的整条留着）。**套用还是自己写**：自己写，`event.rs` 加 `state.rs` 约 350 行、`evolve.rs` 约 400 行（估计）；没有现成的库能让图在运行中改、又不另起服务（`Rust选型/flow.md`）。

**怎么测**：向量文件 `states.json` 每种事件乘每种会遇到的阶段；`report_twice_counts_once`；`unknown_event_freezes_run`；`fold_on_a_copy_shares_the_rest`；`dropped_only_clears_the_wait`（F-131，`dropped` 不改阶段）；断电：`replay_equals_live`（任意长度的前缀重折，和当时的状态逐字段相同）；不许误伤：`finished_run_reopens_on_patch`。

## 5 命令 {#flow-5}

### 5.1 总规矩 {#flow-5-1}

- F-32 `decide` 四步：①任务级检查（下表二）；②命令自己的规则，**先查完再落事件**，每落一条就折进草稿；③有步骤的依据可能变了，就跑一遍重算（8.3）；④推导（6.3），直到推不出新的。四步的事件是一批，一次提交。
- F-33 三种回答：有事件；`Ok(空)` = 这件事已经做过了，驱动器当成功；`Err(Reject)` = 不能做，什么都没变。

`Reject` 和文字（接口错误码除注明外都是 `bad_request`）：

- `NotFound`：`no step "<path>"`、`no such run`（`not_found`）
- `Over`、`Paused`：`run is already <status>`、`run is paused: <why>`（`conflict`）
- `Phase`：`cannot <cmd> "<path>" while it is <phase>`；种类不对也用它：`cannot start "<path>": it is a wait step`（`conflict`，约定 14.2）
- `NotReady`：`"<path>" is waiting for <a, b>`；`Stale`：`attempt <n> of "<path>" is not current, expected <m>`
- `Conflict`：`the graph changed since revision <base>: <scope>/<id>`（只到步骤，F-76）；对已有的任务 `create`：`run already exists`（都是 `conflict`）
- `Invalid`：你的回答不合 `out`，文字照 F-22；等待和待办都留着，改了再答
- `BadGraph`：第一条毛病，带全部清单
- `Unread`：`run was written by a newer version (event "<x>")`（`incompatible`）

### 5.2 命令乘阶段 {#flow-5-2}

“空” = `Ok(空)`；“迟” = 落一条 `late`；“拒” = `Phase`；数字是规则号。

| 命令 | pending | running | checking | waiting | stopping | held | done | failed | skipped | canceled |
|---|---|---|---|---|---|---|---|---|---|---|
| `start` | 35 | 号相同空，否则拒 | 同左 | 拒 | 拒 | 拒 | 拒 | 拒 | 拒 | 拒 |
| `replan` | 拒 | 35 | 拒 | 拒 | 拒 | 拒 | 拒 | 拒 | 拒 | 拒 |
| `report` 号对得上 | 37 | 38 | 37 | 37 | 39 | 37 | 37 | 37 | 37 | 37 |
| `judge` 号对得上 | 空 | 空 | 41 | 空 | 空 | 空 | 空 | 空 | 空 | 空 |
| `open_wait` | 45 | 拒 | 拒 | 45 | 拒 | 拒 | 拒 | 拒 | 拒 | 拒 |
| `close_wait` | 迟 | 迟 | 迟 | 46 | 迟 | 迟 | 迟 | 迟 | 迟 | 迟 |
| `expand` | 56 | 56 | 拒 | 拒 | 拒 | 拒 | 拒 | 拒 | 拒 | 拒 |
| `release Done` | 47 | 拒 | 47 | 47 | 拒 | 47 | 47 | 47 | 47 | 47 |
| `release Rework`、`Retry` | 47 | 拒 | 拒 | 47 | 拒 | 47 | 47 | 47 | 拒 | 47 |
| `release Check` | 拒 | 拒 | 拒 | 拒 | 拒 | 47 | 拒 | 拒 | 拒 | 拒 |
| `release GiveUp` | 拒 | 拒 | 拒 | 47 | 拒 | 47 | 拒 | 47 | 空 | 空 |
| `release Hold` | 拒 | 拒 | 拒 | 拒 | 拒 | 空 | 拒 | 87 | 拒 | 拒 |
| `cancel` 一步 | 29 | 29 | 29 | 29 | 29 | 29 | 空 | 29 | 空 | 空 |

`report`、`judge` 号对不上，不管什么阶段都是迟；`own` 不管什么阶段都改。

没有任务时只收 `create`（34），`tick` 是空，别的 `NotFound`。有了任务：

| 命令 | active | paused | 结束了 |
|---|---|---|---|
| `create` | 拒 | 拒 | 拒 |
| `start` `replan` `expand` `open_wait` | 上表 | `Paused` | `Over` |
| `report` | 上表 | 上表 | 照 F-37：同一份、钱没变是空，否则迟 |
| `judge` `close_wait` | 上表 | 上表 | 迟 |
| `patch` `release` `set_limits` `own` | 上表、第 8 节；带 `news` 的 `patch` 看 F-117 | 同左 | 同左；重不重新打开看 F-30 |
| `pause` | 48 | 换成新原因 | `Over` |
| `resume` | 空 | 48 | `Over` |
| `cancel` | 29 | 29 | `Over` |
| `tick` | 49 | 49 | 空 |

### 5.3 开始和交结果 {#flow-5-3}

- F-34 `create`：跑 `check`（只查结构），有毛病就 `BadGraph`。落 `created`，接着推导。
- F-35 `start{path, attempt, gen, plan}`：阶段 `pending`、种类是 agent、tool、ext、check、6.1 判为就绪、`gen` 相同、`attempt` 正好是该用的号（`Same` 用原号，否则 `tally.last+1`）。落 `chosen`（和上次的 `using` 逐项比，不同的进 `changed`，第一次是空的）、`started`。开新会话而 `note` 里有话的，话接在 `body` 后面，空一行：对还没开始的步骤说的话不会丢。`Plan { using, writes, limits, spare, why, others, more }`，`more` 是运行器的，原样存；`writes` 由驱动器定实：只有只读工具就写 `none`。`replan{path, attempt, plan}`：在跑的这次尝试换了东西用，只落 `chosen`。
- F-36 号对得上 = `gen`、`attempt` 都等于步骤现在的；`report` 另要 `round` 不大于现在的，`judge` 要正好相等。路径没有这一步，但 `tally` 里有，算迟到；都没有才是 `NotFound`。
- F-37 这一轮已经交过，又来一份：先到的算，内容不比。`spent` 没变就 `Ok(空)`，变了落 `late` 把钱记上。
- F-38 在跑的步骤交结果（`wrote` 没报就看 `writes` 是不是 `none`；`Ok` 带 `state`：done progress no_change attention），`round` 小于现在的按 F-37，等于的看下表：

| `outcome` | `next` |
|---|---|
| Ok，结果超过 262144 字节 | 当 `bad_output`：`output is <n> bytes, limit 262144; save it to a file and return the path`；事件里不存正文，`outcome.output` 换成 `null`。`tool`、`ext` 步骤走不到这里：运行器上报以前已经把大结果存成交付物、换成编号（`runner.md` R-80） |
| Ok，不合 `out`（`state = no_change` 又没带输出的不查） | agent：`fixes < rounds` 就 `Rework{错误清单}`，否则照 9.1 的 `bad_output`；tool、ext：带 `state = attention` 的照下一行（事情做成了、结果丢了，`runner.md` R-80），别的 `GiveUp` |
| Ok，带 `back`（没有 `checks` 的步骤写到清单外、合并撞了，`runner.md` R-122、R-173） | 照“不合 `out`”那一行，清单换成 `back`：agent 是 `Rework{back}` 或 `bad_output`，tool、ext 是 `GiveUp` |
| Ok，`state = attention`（自己说要你看一眼） | `Hold{attention}`；输出已经记下，你点头就用它 |
| Ok | 有 `checks` 是 `Check`，没有是 `Done` |
| Blocked，`need = cap` | 当 `Failed{missing_cap}` |
| Blocked，别的（缺材料、缺登录、缺钱、等你回答、到点再来） | `Wait{blocked}`；`need detail files on timeout` 原样放进 `OpenWait` 的 `spec`，各等什么见 `auto.md` W-56 |
| Failed | 9.1 |
| Unknown，有外部动作 | `Hold{unknown_action}` |
| Unknown，没有外部动作 | `fixes < rounds` 就 `Rework{The last command may or may not have finished. Check the current state before you continue.}`，否则照 `crash` |
| Canceled，没人叫它停 | 照 `crash` |

- F-39 `stopping` 的步骤交结果，看 `then`：

| `then` | Ok | Failed、Blocked、Canceled | Unknown（外部） |
|---|---|---|---|
| Fresh | 照 F-38，当它按时交了 | `Stopped` | `Hold`，`then` 留着 |
| `Fail(k)` | 照 F-38 | 照 9.1 的 `k` | `Hold`，`then` 留着 |
| Again | `Stopped`；没有 `checks` 的记 `kept=true` | `Stopped` | `Hold`，`then` 留着 |
| Cancel | `Stopped`，结果留着给人看 | `Stopped` | `Stopped`；动作的账还在 `actions` 表里等核对 |
| Drop | `Stopped` | `Stopped` | `Stopped` |

- F-40 **迟到的结果**：钱照记，内容留在事件里，步骤状态一点不变。改过文件的，运行器告诉你一声、给看改动的命令（`runner.md` R-76）；对外做过的由 `ledger` 照常查回执。

### 5.4 验收没过，退给谁 {#flow-5-4}

- F-41 `judge`：必需项有一条 `fail` = 没过；没有 `fail` 但有 `unknown` = `Hold{check_unknown}`；否则过。非必需项只记下来。`on_fail=report` 的步骤一律 `Done`，`pass` = 必需项全过。
- F-42 自己带 `checks` 的 agent 步骤没过：`fixes < rounds` 且没在打转（9.3）→ `Rework`；否则照 9.1 的 `bad_output` 或 `stuck`。没过的那几条里点了名（`blame` 不空）的，先照 F-43 第 1 条退给点到的上游，它自己随下游作废、等它们交了再来，不算它返工（验收器只在汇总一排 map 结果时这样点名，`verify.md` V-21）；一个都留不下，才退给它自己。带 `checks` 的 tool、ext、wait、human 没过 → `GiveUp`。
- F-43 `check` 步骤（`on_fail=rework`）没过，先找该退给谁：
  1. 验收结果里点了名的（`CheckResult.blame`，路径），留下是 agent、`done`、并且在被验步骤里面或上游的；
  2. 没有就用 `of`；
  3. `of` 不是 agent，就顺着唯一的上游往回找第一个 agent；碰到分叉算找不到。

  找到的每一个，各落一条 `released`：按它自己的 `fixes`、`bad` 决定 `Rework`、`Retry` 或 `GiveUp`（`final=false`）。`check` 步骤回 `pending`。找不到就让 `check` 步骤 `GiveUp`，走“换做法”。
  map、loop、flow 自己带 `checks` 没过：同样按 `blame` 找里面的，找不到 `GiveUp`。
- F-44 退回的说明：`Checks failed:`，每条没过的一行 `- <id>: <note>`，最多 8000 字，超了写 `... <n> more`。

退回只动那几步和它们的下游（8.3）。例：20 家的汇总里两家没有出处，验收点名 `research-7-find`、`research-12-find`，就只有这两家接着原会话补，再汇总、再验。

### 5.5 等待、释放、暂停、总闸、时间 {#flow-5-5}

- F-45 `open_wait{path, wait, kind, due_ms}`：wait、human 步骤就绪时；或阶段已是 `waiting`（`blocked`）还没有编号时。`kind` 是 `auto.md` 等待表那九种之一，原样存，不看。编号相同再来一次是空，不同是拒。
  **半路走开，先收等待。** 步骤在 `waiting`、手上有等待编号，只有它自己那条 `close_wait`（等到了、到期了）算等完。别的事件要让它离开 `waiting`，或者连它一起删掉，不管是哪一种，都照下面这一条办，没有例外：
  1. **谁落、排在哪**：落那条事件的那段 `decide` 自己先落 `wait_closed{path, wait, how: dropped}`：每个这样的步骤一条，按路径从小到大，**紧挨在那条事件前面**，同一批、同一个事务。那条事件最后没落（命令被拒；过了总闸换成 `paused{cap}`，F-50），`dropped` 也不落：单独一条 `dropped` 会留下一个在 `waiting`、却什么都没在等的步骤。
  2. **怎么折、代怎么动**：`dropped` 只清 `wait`，阶段、代、`nth` 都不动（4.3）。去哪、代加不加，全由紧跟着的那条事件照它自己的表、按 `waiting` 那一格折：`cancel_asked` 是 `canceled`，代不变；`released` 照 `next`，代不变；`voided{again}` 是 `pending`，代加一；`drop` 是删掉。
  3. **哪些事件算**，一共五种，都调同一个函数，不各写各的：

  | 让它走开的事件 | 从哪来 | 先给谁落 `dropped` | 调 |
  |---|---|---|---|
  | `cancel_asked{scope}` | 命令 `cancel`；推导第 2、3 条（汇合够数、`early` 够数、跳过的 map、loop、flow）；`tick` 的 `timeout`、`overdue` | `scope` 自己和它下面的全部步骤 | `drops(scope, true)` |
  | `released{path}` | 命令 `release`（验收退回、`tick`、推导第 1 条落的 `released` 都落在 `done held failed` 上，碰不到在等的） | 这一步自己；map、loop、flow 里面的不动，不落 | `drops(path, false)` |
  | `voided` | 重算（8.3） | `again`、`recheck` 的那一步自己；`drop` 的那一步和它下面的全部 | 逐条 `drops(path, 是不是 drop)` |
  | `expanded`，`drop` 不空 | map 重新开始（F-61） | `drop` 掉的每一项下面的全部 | 逐项 `drops(项, true)` |
  | `round_started`，`put` 不空 | loop 开新一轮（F-63、F-47 的 `Retry`） | 上一轮里的全部 | `drops(上一轮, true)` |

  `drops` 写在 `decide/settle.rs`，签名在 6.3 的代码块里。

  4. **晚到的货**：`close_wait` 的编号和步骤手上的不一样（手上没有编号也算不一样），落 `late{what: wait}`，步骤一点不变，`payload` 不算到谁头上。只比编号，不比代：编号是等待表按（任务、路径、`nth`）给的，步骤再回来等，`nth` 加一，是新的一行、新的编号（第 7 节），旧编号再也对不上。等待表那边，那一行已经是 `dropped`，到货改不到行，照旧留在 `arrivals` 里；以后同一个键新开的等待认不认它，由 `auto.md` W-58 定，不归这里。
  5. **不带编号的等待**（退避、等限额、缺材料还没开出编号的）没有行要收，不落 `dropped`；后面那条事件照 `waiting` 那一格折，和带编号的走同一格。
  **为什么这样定**。排在前面：后面那条可能把步骤删掉（`drop`）或者停稳（`canceled`），`dropped` 排在后面就得对着一个已经没有、或者已经停稳的步骤折，`evolve` 要加特例。不改阶段：后面那条事件是照 `waiting` 判的，也得照 `waiting` 折。要是 `dropped` 先把步骤放回 `pending`，`voided{again}` 走的就是 `pending` 那一格、代不变，带编号的等待和不带编号的等待作废以后代不一样，`ledger.md` L-52 写的“换成新内容，代加一，旧待办作废”也落空；`release{Rework}` 在 5.2 是照 `waiting` 那一格收的，折的时候却成了 `pending` 那一格（话接在旧 `note` 后面、`again` 不变）。函数放 `settle.rs`：最早要用它的是推导（P15-F08），重算、取消、放行、`tick`、map、loop 都排在它后面，不用谁回头等谁。没选“`decide` 末尾统一补”：那要把事件插回一批的中间、再折一遍。没选“不落事件、让等待表自己比状态”：等待表只看事件（`runner.md` R-19），而且 `ask:` 的待办要在同一个事务里作废。
- F-46 `close_wait{path, wait, how, payload}`：编号对得上；对不上照 F-45 第 4 条落 `late`。`arrived` 而 `payload` 不合 `out`：human 回 `Invalid`，等你改；wait 是 `GiveUp`。wait、human：`arrived` → `payload` 当输出，有 `checks` 就 `Check`，否则 `Done`；`due` → `wait` 没写 `timeout_ms` 是 `Done`（输出 `null`）；写了的，和 `human` 不管写没写，都照 `on_timeout`：`fail`（没写就是它）是 `GiveUp`，`use` 当等到了。理由：`human` 没写期限也有默认的 7 天，到期当成等到了，就等于没人点头也放行。`blocked` 的步骤：`arrived` → `Rework{payload 的文字}`，回到同一个会话接着做；`due` → `GiveUp`。**回来时重新过三关**，等的时候都放掉了：等你答复两天，不该把项目的写锁也占两天。
- F-47 `release{path, next, output, keep}`（`keep` 可省，见 F-129）：人、对账说了算，都是 `final`。这一步在等、带着等待编号的，`released` 前面先落一条 `wait_closed{dropped}`（F-45）。`Done`、`GiveUp` 落在 map、loop、flow 上，里面还没停稳的由推导第 3 条接着叫停，`release` 自己不用管。`Done` 用给的 `output`，没给就用手上的，都没有就 `null`；叶子步骤的 `Rework` 要有过会话，没有就按 `Retry`；因 `check_unknown` 停着的，`Rework` 就是“没过”，照 F-42、F-43 退，不看次数；`Check` 只收因 `check_unknown` 停着的：缺的装好了，原样再验一遍，直接回 `checking`，不重做、不开会话，工具步骤、`check` 步骤、map 都一样；`check` 步骤的 `Done` 没给输出就记 `{pass: true}`。**已经做完的也收 `Done`**：给了 `output`、和手上的不一样，就换掉，下游照“依据变了”重算（8.3）；没给，或者给的一样，什么都不变，回空。理由：结果只差一点，你改两个字就行，不用叫它重做。`held` 里留着 `then` 的（Cancel Again Fresh Fail），放行一律照 `then` 走，不看 `next`，`final` 记假：超时的放行以后算失败一次，不从头数。**还没开始的（`pending`）也收**：agent 步骤的 `Rework` 把话接在 `note` 后面，其余的和 `Retry` 一样，改成开新会话；两种都不再拿旧结果顶；什么都不用变的回空。理由：你一口气给上下游都提了意见，先放的上游会让下游作废成 `pending`，它那句话不能丢。map、loop、flow 自己没有会话，`Rework` 照 F-27 回到 `running`，接着原来那一轮，里面的不动（到顶、加了额度就是这样接着做）；`Retry`：里面没成的步骤一起重来，成了的留着（P15-F17：先给里面 `failed`、`canceled` 的各落 `released{Retry}`，再落自己；loop 里的不落）；loop 是开新一轮，`base` 也挪到这一轮，重新给满 `max_rounds` 轮，不然一开就又到顶。
- F-109 任务结束以后，做完的步骤照样收 `release{Rework}`（你在记忆里改了一条事实，用到它的那步要重写）和换输出的 `release{Done}`，任务照 F-30 重新打开。一个事务里能先 `patch` 再发几条 `release`，一条折完折下一条，和分开提交的结果一样；先放上游还是先放下游，效果一样；中间折出来又收尾、又打开的，运行器只按这个事务最后的样子通知（`runner.md` R-19）。
- F-48 `pause{why}`、`resume`。暂停只让 `todo` 变空，驱动器就把在跑的停在安全点，**不上报**；恢复后 `todo` 又给 `Keep`，接着原会话。**暂停期间到的结果照收**，能收尾的收尾，只是不开新的。总停不写进任务状态，由 `ledger` 现算。
- F-49 `tick{slept_ms, path, parked}`：`slept_ms > 0` 且没暂停，先落 `resumed{shift_ms, path}`（只推 `due_ms`）：合盖、停机不带 `path`；一步等人、断网回来带 `path`。然后看 `due_ms` 到了的，`parked`（运行器给：在 `running`、但正停着等的）和包着它们的不看，它们的钟停着：`waiting` 且 `wait` 是空的（退避、等限额）→ `wait_closed{time}`，回 `pending`；`running` → `cancel_asked{now, timeout}`（它是 map、loop、flow 而里面有在等、带着编号的，先照 F-45 各落一条 `wait_closed{dropped}`）；`stopping` 等安全点超过 30 分钟 → `cancel_asked{now, overdue}`；`held`、`failed` → `released{GiveUp, final}`。到点的步骤按路径从小到大一个一个看，每落一条就折进草稿再看下一个：外层超时了，里面的已经跟着停，不再各落一条。`deadline_ms` 到了 → `paused{time}`；它只在你写了“几点以前”时才有，累计跑多久归 `ledger`。暂停时只做第一种。
- F-50 **总闸**：`starts` 到了 `max_starts`、展开后步骤总数要过 `max_nodes`，`start`、`expand` 改落一条 `paused{cap}`（`start` 的回答里就没有 `started`，不起工人），不报错也不算失败。别的命令推出来的展开和新一轮过了总闸：前面的事件照落，刚交的结果不丢，只把 `expanded`、`round_started` 换成 `paused{cap}`；为这两条先落的 `wait_closed{dropped}`（F-45）跟着一起不落，里面在等的照旧等着。你加大数字、恢复，接着跑。
- F-111 会话编号里尝试号只有三位。一步用完 999 次，再 `start` 就落 `ended{GiveUp}`：`"<path>" has been tried 999 times; replace it with a step that has a new id`，照常去换做法。
- F-51 `set_limits`：给什么改什么。`parallel` 改小，在跑的跑完。
- F-52 `own`：只改记录的负责人，在跑的不停；要换人做，用 `set who.agent`（8.5）。

**为什么**：“已经做过”回空、不回错，是因为驱动器断电后一定会重发。没过只退出错的那几步：Cloudflare 从选中的步骤起全部重跑（“the target step and any steps that follow it run again”，<https://developers.cloudflare.com/workflows/build/workers-api/>），不相干的也陪跑。

**现有代码**：分发和“先查完再落”照 `crates/agent-kernel/src/decide/mod.rs:22`。**套用还是自己写**：自己写，`decide/` 约 900 行（估计）。

**怎么测**：`decide.json` 里上面两张表每格至少一条；`cancel_vs_finish_first_commit_wins`；`result_during_pause_kept`；半路走开先收等待（F-45）：`leaving_a_wait_drops_it_first`（取消一步、取消全部、放行、换上游输出，晚到的是 `late`）；`late_result_never_changes_state`；`blame_two_of_twenty`；`check_of_tool_goes_back_to_agent`；`pass_on_second_check_ends_now`；断电：每条命令提交前后各断一次再重发，状态相同；不许误伤：`cap_pauses_not_fails`、`ok_after_soft_stop_is_kept`、`unknown_local_command_continues`、`parked_step_does_not_time_out`、`attention_accept_keeps_output`、`released_hold_follows_then`（Cancel Again Fresh Fail 各一）、`container_rework_keeps_its_round`、`done_step_reworked_after_run_ended`、`done_output_can_be_replaced`、`patch_then_two_releases_in_one_tx`、`note_on_a_step_that_has_not_started`、`two_notes_before_restart_both_arrive`、`bad_answer_can_be_corrected`。

## 6 推导：就绪、跳过、汇合、收尾 {#flow-6}

### 6.1 一步能不能开始 {#flow-6-1}

**做完是什么样**：上游一好，下游马上开始，不等同一批里慢的。

**怎么做**

```rust
pub enum Ready { Go, Wait(Vec<NodeId>), Skip { why: SkipWhy, by: Vec<NodeId> }, Dead }  // Dead = 作用域不活（F-53）；SkipWhy 就是 `skipped` 的 why
pub fn ready(state: &RunState, path: &Path) -> Ready;  // ready.rs
pub fn input(state: &RunState, path: &Path) -> Input;  // ready.rs；现在开始的话依据什么，F-24
```

- F-53 所在作用域要活着：根作用域没取消；里面的，外层步骤是 `running`，loop 只有最新一轮算。
- F-54 每个直接上游归成四种之一：

| 归成 | 哪些 |
|---|---|
| 成 | `done`；在根作用域里的，还要自己和里面都没有没答的 `news`（F-116）；写了 `optional` 而且失败、取消、跳过了的 |
| 空 | 没写 `optional`：条件不成立或跟着跳过的 `skipped`；因为不再需要而 `canceled` |
| 坏 | 没写 `optional`：`failed` 且已放弃；别的 `canceled`；因为上游失败而 `skipped` |
| 未完 | 其余，包括 `failed` 但还在等换做法的，和根作用域里 `done` 但带着没答的 `news` 的 |

- F-55 `join=all`：有坏 → 跳过（`upstream_failed`）；有未完 → 等；一个成的都没有 → 跳过（`upstream_skipped`）；否则看 `when`。没有上游，直接看 `when`。
  `any` = `at_least(1)`。`at_least(n)` **只数 `done`**：够 n 个 → 看 `when`；`done` 加上还在进行的够 n 个 → 等；不够了：有等换做法的 → 等，有坏 → 跳过（`upstream_failed`），否则跳过（`upstream_skipped`）。
  `when` 不成立 → 跳过（`when`），只靠它的下游跟着跳过。想让下游无论如何都跑，给这一步写 `optional`。
- F-56 `flow` 步骤就绪后由驱动器 `expand{path, got}`，`got` 是图加版本，或一句取不到的原因。取不到、`check` 有毛病、嵌套超过 8 层 → `GiveUp`（`bad_input`）；否则落 `expanded`。参数先过 F-119。名字、版本改了也走这条，新旧两份图的差别按 8.3 重算；只有 `inputs` 变了，`decide` 自己落 `expanded`，不用再取图。
- F-118 **一步交出来的图，当场展开**（第 2B 批）：`flow` 步骤的 `name` 换成 `graph = "{{steps.split.output}}"`，`graph` 整个就是一个引用，`version` 不写（C27）。就绪后一样给 `Expand{path}`；驱动器用 `value::find` 取出那个值，过 `graph::read`，再比权限（`runner.md` R-165），才发 `expand{path, got}`，`got` 里没有流程名和版本。展开以后和别的子流程一样：自己的 `inputs`、嵌套 8 层、总闸、8.3 的重算。展开过就在 `expanded` 里：断电、`release{Retry}` 都不再展开，只重来里面没成的；上游交出的图变了，照 8.3 比新旧两份，没变的步骤留着。 RT-D value::find 只取数据，提交展开前必须另过 R-165 来源检查。重复记录不重复开图，过期回包不能覆盖最新一代。
  - 图不能用（不是图、成环、名字不对、多要权限）：`got` 是全部毛病。照 F-43 的办法退给 `graph` 引用的那一步：它是 agent、`done`，就按它自己的 `fixes`、`bad` 落 `released`，说明以 `The graph you returned cannot be used:` 开头，下面一行一条；这个 `flow` 步骤留在 `pending`，等它重交。它不是 agent 的，这个 `flow` 步骤 `GiveUp`（`bad_input`）。
  - 理由：一个需求拆成几件有先有后的活，要做到那一步才知道怎么拆；`map` 只会一排互不相干的，已发布的流程又是死的。模型画图常错一处，退回去补一句，比叫规划方换做法便宜。

### 6.2 失败了要不要紧 {#flow-6-2}

- F-57 一步**多余**：有下游，而且每个直接下游要么是 any、at_least 已经够数的，要么自己也多余。一步失败了**不要紧**，是下面任何一条：写了 `optional`；有下游，而且每个直接下游都是 any、at_least，已经够数或者不算它也还凑得够；外层是 map，`pass` 不是 all，不算这一项也还凑得够；外层自己不要紧。别的都**要紧**。
- F-58 一步**停稳** = `done skipped canceled`，或 `failed` 且已放弃。作用域停稳 = 每步停稳。作用域**成** = 停稳，而且失败的、被你取消的、因上游失败而跳过的，在本作用域里看都不要紧。

### 6.3 推导的次序 {#flow-6-3}

```rust
pub fn derive(draft: &mut RunState, now_ms: u64) -> Derived;  // decide/settle.rs；每落一条就折进 draft
pub struct Derived { pub events: Vec<Body>, pub looked: u64 }  // looked = 看过多少次步骤，只给测试用
pub fn first(state: &RunState, path: &Path) -> Option<(u8, Vec<Body>)>;  // 这一步现在第一条能用的：第几条、落什么
pub(crate) fn drops(state: &RunState, top: &Path, below: bool) -> Vec<Body>;  // 半路走开先收等待，F-45；推导、重算、取消、放行、tick、map、loop 都调这一个
// top 是一步或一个作用域，空 = 整个任务。top 自己（below 为真：再加它下面的全部步骤）里，`waiting` 而且 `wait.id` 不空的，各一条 `wait_closed{how: dropped}`，按路径从小到大；一个都没有就是空的。只读，不折
```

- F-59 从上往下找第一条能用的，用一次，再从头来，直到都用不上。同一条里按路径从小到大。实现不真的从头扫，见 F-114。

| 次序 | 什么时候 | 落什么 |
|---|---|---|
| 1 | 失败、没放弃，而且不要紧，或者换做法次数用完 | `released{GiveUp, final}` |
| 2 | 汇合够数、`rest=cancel`，有多余又没停稳的上游；map 写了 `early` 且够数，还有没停稳的项 | 每个一条 `cancel_asked{soft, not_needed}`，它和它下面在等、带着等待编号的，先各落一条 `wait_closed{dropped}`（F-45）；`rest=keep` 不落，让它跑完，结果留档，不改已经开始的下游 |
| 3 | 6.1 判为跳过；或者 map、loop、flow 自己已经停稳，里面还有没停稳、又不在 `stopping` 的步骤 | 前一种落 `skipped`。后一种落一条 `cancel_asked{scope: 这一步, soft, not_needed}`，前面先落里面的 `wait_closed{dropped}`（F-45）。跳过的 map、loop、flow 里面还有东西的，就是先一条 `skipped`、再这一条 |
| 4 | 就绪、`kept` 为真、现在的 `Input` 和当时一样 | `ended{Done, reuse}`：直接用旧结果，不跑、不花钱。`checks` 后来改过的不算 |
| 5 | 就绪，`who`、`writes`、`claims` 里的模板换出来不能用（F-108） | `ended{GiveUp}`，`bad_input` |
| 6 | `choose` 就绪 | `ended{Done, {pick}}` |
| 7 | map、loop、flow 就绪 | 见 6.4 |
| 8 | map、loop、flow 里面都停稳 | 见 6.4 |
| 9 | map、loop、flow 里面花的钱到了它自己的 `limits`，且没有在跑的 | `ended{Hold{limit}}`，问你加不加；和 `ledger` 的到顶是同一条待办 |
| 10 | 整个任务停稳 | 见 6.5 |

  第 3 条后一半管的是：外层已经有了结局，里面却还有活着的步骤。四条路会走到这里：作废后没再开始就被跳过；作废后重新就绪、依据没变，用旧结果收掉（第 4 条）；停在自己的上限上（第 9 条），你选了收尾（`release{GiveUp}`）或直接放行（`release{Done}`）；停着等人到期放弃（F-49）。为什么要叫停：里面在等的步骤等待还开着，F-67 要哪里都没有在等的才收尾，一条没写期限的等待就能让任务永远收不了；不看 `stopping` 的，是因为它们已经被叫停过，再落一条什么都不变，推导会转不出来。

  暂停时不做 7，也不开新一轮。取消时步骤都已变成 `canceled`、`stopping`，3 到 7 自然用不上。`skipped{when}` 的 `by` 是空的。

- F-114 **名单**：落的事件必须和“每落一条就从头扫一遍”逐条相同，但不真的扫。能用的步骤放进一张按（次序、路径）排的名单，每次取最前面的，取出来用 `first` 再看一眼：不成立就丢，次序变了就放回去。开头每一步看一次；以后每落一条，只重看它碰得到的：
  1. 它动过的步骤；`expanded`、`round_started`、`cancel_asked` 一动一片的，整片；
  2. `needs` 里有它的，模板和条件里用到它的（隔着几步也能用到）；
  3. 外面包着它的每一层；
  4. 它让一个汇合够数了，那个汇合的全部上游，隔着几步的也算；它让写了 `early` 的 map 够数了，没停稳的各项。

  外层的“还有几步没停稳、成了几项”边落边记，不每次从头数；只在这一次推导里用，不进状态。`looked` = `first` 算一次加一，为了判断另外数到的步骤也各加一。为什么：`map` 1000 项、每项 4 步，从头扫要看约 2000 万次，10 到 20 秒都占着唯一的写线程，批准、停任务都排在后面（估计，没量过）。

### 6.4 map、loop、子流程 {#flow-6-4}

- F-60 **map 开始**：`over` 取值。不是列表 → `GiveUp`（`bad_input`，`over is <类型>, expected array`）；空列表 → `Done`，输出 `[]`；超过 `max_items` → `Hold{max_items}`（`240 items, max_items is 100`），不悄悄截断。否则落 `expanded`，每项一个作用域。
- F-61 **map 重新开始**（列表变了、内容改了）：新列表的每一项，按次序找一个值相等、还没被认领的旧项，找到就**原样留着**（编号不变）；找不到就用没用过的新编号；没人认领的旧项 `drop`，里面在等、带着等待编号的，`expanded` 前面先各落一条 `wait_closed{dropped}`（F-45）。`order` 按新列表排。`body` 改了，留下的项也换成新的（单独改过的那几项不换，进 `regraph` 的才换）。然后对留下的作用域跑重算（8.3）。
  - `retry_two_of_one_hundred_only` 以 100 份已编号输入核 F-47 的 Retry。只重试两个失败作用域，98 个成功项的编号、结果、版本和已完成事件不变。图内分批不代表创建 100 个 Agent。只对异常项追加研究时按失败项的稳定键构造后续清单，保留相同值的不同项，不能按值合并或重跑全部成功项。实际委派、授权和账由宿主负责。
- F-62 **map 结束**：每项都停稳。成的项数 `ok`，`pass=all` 要全部，`any`、`at_least(n)` 要 1、n。够 → `Done`，不够 → `GiveUp`，说明 `<x> of <n> items failed: research-3, research-7`。两种都带输出。**一项失败不影响别的项**；`early=true` 时够数就停掉其余的，它们的位置是 `null`。
- F-63 **loop 开始**：第一次开第 1 轮；作废后 `Input` 没变 → 接着原来那一轮；变了 → 开新一轮，`base` = 新轮号，`{{last}}` 看得到上一轮；上一轮里还在等、带着等待编号的，`round_started` 前面先各落一条 `wait_closed{dropped}`（F-45）。
- F-64 **loop 一轮停稳后**，从上往下第一条：①这一轮没成 → `GiveUp`；②`until` 成立 → `Done`；③没写 `until`、跑满 `max_rounds` → `Done`；④没进展（9.3）→ `GiveUp`（`stuck`）；⑤跑满 → `GiveUp`（`until not met after <n> rounds`，n 是这次给的轮数）；⑥开下一轮。都带最后一轮的输出。取消和时长到顶不等一轮跑完，由 F-29、F-49 直接停。
- F-65 作用域的结果：写了 `output` 就替换后用它；没写就看没有下游的步骤，一个就是它的输出，多个是 `{步骤名: 输出}`。
- F-66 外层步骤有 `out` 就查结果的格式，不合是 `GiveUp`；有 `checks` 是 `Check`。外层是 `stopping` 的，里面都停稳后：`then=Cancel` 落 `Stopped`，`Fail(timeout)` 落 `GiveUp`，留最后一份输出。`limits` 里的时长从第一次开始算，跨轮不清；容器回到 `pending`（作废、`Retry`、`reset`、`Stopped`）时 `due_ms` 清空，下次开始从那一刻重新算。

### 6.5 任务什么时候算什么 {#flow-6-5}

- F-67 根作用域停稳，任何地方都没有 `running checking waiting stopping held` 的步骤，也没有没答的 `news`（F-116），才落 `ended`。`status` 从上往下第一条：

| 条件 | `status` |
|---|---|
| 记了 `cancel` | `canceled` |
| 根作用域成 | `done` |
| 有能用的东西：有步骤 `done` 且带输出或文件，或没过的步骤手上有输出 | `incomplete` |
| 都没有 | `failed` |

  `missing` 列出每个要紧又没成的步骤和最后一条原因（因上游失败跳过的，写 `upstream_failed`）；`output` 照 F-65，缺的地方是 `null`。取消的任务也带上已有的东西。取消和收尾撞上：一个写线程，先提交的算；已经收尾再取消是 `Over`。

### 6.6 九种循环，一套机制 {#flow-6-6}

| 循环 | 写成什么图 | 除钱、时长、取消外，靠什么停 |
|---|---|---|
| 工具 | 一个 `agent` 步骤，会话自己转 | 步数 |
| 规划执行 | `plan` → `map(over = plan 的清单)` → `wrap` | 清单做完 |
| 验收修复 | `write`，带 `checks`；或后面接 `check(of=write)` | 过了；轮、尝试用完 |
| 调研补证据 | `loop { find, judge(on_fail=report) }`，`find` 里写 `{{last.judge.output}}`，`until` 看 `judge.pass` | 够了；没进展；`max_rounds` |
| 复核 | `loop { draft, review }`，`review` 交 `{ok, issues}` | `ok`；`max_rounds` |
| 等待恢复 | 中间放一个 `wait` | 等到、超时 |
| 监控 | `loop { wait(after_ms), look, act }`；常年的用触发规则，每次开新任务 | `until`；`max_rounds` |
| 重规划 | 失败后、或者做完的步骤带来新情况时，规划方交补丁（9.2、F-116） | 换做法 2 次；新情况 3 次 |
| 人参与 | `loop { draft, human }`，`until` 看回答 | 你点头；超时；`max_rounds` |

回头路只有 loop、返工、换做法三种，都有上限。

**为什么**：Airflow 默认的“全部成功”在分支汇合处会出错，官方说 “You almost never want to use all_success or all_failed downstream of a branching operation.”（<https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/dags.html>）；我们的 `all` 是“没有坏的，且至少成一个”，汇合处本来就对。map 默认要全成：少一家却说“做完了”是骗人；AWS 也这样（“The default percentage value is zero”，<https://docs.aws.amazon.com/step-functions/latest/dg/state-map-distributed.html>）。

**现有代码**：没有。**套用还是自己写**：`ready.rs` 约 250 行、`decide/settle.rs` 约 200 行、`decide/expand.rs`（map 和容器收尾）加 `decide/round.rs`（loop、子流程）约 350 行（估计）。

**怎么测**：`fast_branch_does_not_wait`；`join_after_choose_runs`；一步交出来的图：`step_graph_opens_with_its_order`、`bad_step_graph_goes_back_to_its_maker`、`step_graph_is_not_opened_twice`；`optional_failure_is_null`；`any_cancels_rest_and_its_upstream`、`rest_keep_finishes`、`spare_branch_gives_up_its_wait_before_it_is_cancelled`；`map_restart_gives_up_waits_of_items_that_left`、`new_round_and_timeout_give_up_waits_inside`；`map_one_failed_others_finish`、`map_empty`、`map_over_limit_holds`；`loop_order_*` 每条一个；`incomplete_lists_missing`；`held_blocks_finish`；名单（F-114）：`worklist_equals_full_scan`（300 个种子）、`worklist_finds_the_far_ones`、`thousand_items_looks_at_most_twenty_times`、`map_that_ends_in_one_go`；断电：一批里最后一条之前断，重来得到同一批；不许误伤：`skip_with_optional_continues`、`poll_loop_same_output_not_stuck`、`five_way_any_one_failure_is_not_asked`。

## 7 现在该做什么 {#flow-7}

**做完是什么样**：驱动器随时问 `todo`，照着补齐；重启后也只问它。

**怎么做**

| 步骤的样子 | `todo` 给 |
|---|---|
| `pending`，就绪，agent、tool、ext、check | `Start{path, gen, attempt, same}`：`same` 为真是接着原会话 |
| `pending`，就绪，wait、human；`waiting`，`wait` 里有 `spec`、还没有编号 | `OpenWait{path, spec}` |
| `pending`，就绪，flow | `Expand{path}` |
| `running`（叶子） | 有 `note` 是 `Nudge{.., swap}`，没有是 `Keep{.., swap}` |
| `checking` | `Check{path, attempt, round}` |
| `stopping`（叶子；定义已经被改图删掉的也算） | `Stop{path, attempt, mode}` |
| `held` | `Ask{path, why}` |
| `failed`，要紧，没放弃 | `Ask{path, why: NewWay}`（换个做法） |
| 根作用域里的一步 `done`，自己或里面有没答的 `news` | `Ask{path, why: Replan}`，整个任务只给一条（F-116） |
| 其余 | 没有 |

`OpenWait`、`Ask` 都带 `nth`：已经停着的（`waiting held failed`）是它自己的 `nth`；还在 `pending` 的 wait、human 步骤是 `tally.nth+1`，以前停没停过都一样。等待和待办按（任务、路径、`nth`）去重：同一步第二次停下来，是新的一条。等着 `w1` 的步骤被作废、取消以后再就绪，给的是 `nth` 加一的 `OpenWait`；照旧给原来那个 `nth`，等待表会回那条已经 `dropped` 的旧行、不开新的（`auto.md` W-57 ①），这一步就永远停在 `pending`。

- F-68 任务暂停：只给 `Stop`；`time`、`cap` 再加一条 `Ask{根, why}`，`nth` 用 `paused_ms` 的秒数；`crash_loop` 的待办由运行器建一条总的（R-88）。每种 `why` 问什么、能选什么、选了发什么命令，只在 `ledger.md` L-109 写一份。结束了、`unread`：空。
- F-69 每个 map 里，有步骤在 `running checking stopping` 的项最多 `at_once` 个；先给开了头的项，再按 `order` 开新的。任务的 `parallel`、名额、资源、预算归驱动器，`todo` 不替它砍：不然后面能跑的看不见。
- F-70 loop、map、flow 花到自己的上限后，里面的 `Start` 不给。
- F-71 `next_due(state, parked)`：F-49 会处理的那些 `due_ms` 和 `deadline_ms` 里最小的，`parked` 同 F-49。等材料、等回调的时间归 `waits` 表，不在这里。
- F-72 `look(state, path) -> Option<Look>`：开始前要看的东西一次给齐：步骤定义、替换好的 `body` 和 `who`（F-108）、`Input`、`note`、`fails`、合并后的 `limits` 和 `tries`。`start` 里用的是同一个函数。

**为什么**：不吐指令，就没有“指令发了一半”。**现有代码**：没有；内核是吐 `Effect` 的（`crates/agent-kernel/src/tx.rs:59`）。**套用还是自己写**：自己写，约 200 行（估计）。

**怎么测**：`states.json` 里每个状态都带期望的 `todo`；`todo_is_pure`；断电：`todo_after_replay_same`；不许误伤：`waiting_item_frees_at_once`（一项在等人，不占同时做的位置）。

## 8 改图 {#flow-8}

### 8.1 能怎么改 {#flow-8-1}

**做完是什么样**：跑到一半加步骤、换步骤、换模型，做完又不受影响的都留着。

**怎么做**：`patch { base, ops: Vec<PatchOp>, why, switch }`。`why` 必填。`switch=true` 是答复“换做法”的，算一次。每条都有 `scope`，省了就是根；写 `research-19` 就是只改那一项里面，写 `fix-2` 只改那一轮。

| 操作 | 字段 | 做什么 |
|---|---|---|
| `add` | `nodes`、`before` | 加步骤；`before` 里已有的步骤，`needs` 各补上新加的 |
| `remove` | `ids` | 删掉；下游的 `needs` 换成被删步骤自己的 `needs`，先后不乱 |
| `replace` | `node` | 同名的整个换掉 |
| `rewire` | `id`、`needs`、`join`、`rest`、`when` | 换依赖和汇合，没写的不动 |
| `set` | `id`、`fields`、`apply` | 改几个键，键写成 `prompt`、`who.model`、`limits.usd`；值是 `null` 就是删掉。`id` 空时认两个键：`output` 改作用域的结果；`parallel`（只在根上）改任务同时跑几步，同一批多落一条 `limits_changed`（F-51）；小于 1、写在别的作用域上的是 `BadGraph`：`parallel belongs to the whole task and must be 1 or more` |

- F-73 全部成功或全不改。按次序在草稿上做，做完对整张新图照 F-6 补依赖，再跑 `check`，有毛病 `BadGraph`，列全。同一句提示词，新建能过，改图也能过。
- F-74 名字、权限、预算由运行器在同一次提交里先查：用满的 `CheckCtx` 查新图；谁提的，权限不超过谁；加出来的步骤过预算。`flow` 只管结构。查一项、一轮里的图，先把它放回外层那一步的 `body` 位置，从根（或最近的子流程）一起查；单拿出来查，`{{item}}`、外层步骤会被当成写错。

### 8.2 你看到的版本过时了 {#flow-8-2}

- F-75 `base` 比现在小，不一定拒：**这次要动的步骤，在 `base` 之后没人动过，就照收；有一步动过或删了，整个回 `Conflict`。** “动”指 `set replace remove rewire` 点名的那一步、`before` 里的、`add` 重名的；改作用域自己的（`id` 空）记在空名字上。每个作用域给每一步只记一个数：最后是第几版动的，删掉的也留着。照收的是在现在的图上做，不是在旧图上做，所以别人改过的都还在；做完照 F-73 查整张新图。不按键合并。理由：任务自己会往图里加步骤（先排着、等你批的 `later_`，`ledger.md` L-52），规划方又要想一会儿才交，版本一变就拒会白想一次；两个人正好改同一步的不同键很少见，不值得给每个键记版本。
- F-76 `Conflict` 的文字是 `the graph changed since revision 2: /write`（斜杠前是作用域，根是空的），带现在的 `revision` 和撞上的那几步。谁在第几版改的、动了哪些键，由运行器从 `events` 里的 `patched` 读出来，写进 `task patch` 的回答。照着改两行再交就行。
- F-113 分两批做：第 1 批（F25）先有 `set`、`add`、F-75 和整张图的检查，加预算、换模型重试、加几个步骤都靠它。第 2B 批（F15）补上 `remove replace rewire` 和 `switch`。
- F-124 **改图写成 JSON 只有这一种样子**：操作名放在 `op`，别的键就是 8.1 那张表的一行，`scope` 不写是根。规划方答的 `ops`、`task` 工具的 `ops`、`patched` 事件里存的、`openagent task patch` 读的文件（`runner.md` R-191），都是它：

```json
{"base": 3, "why": "two vendors were bought", "ops": [
  {"op": "add", "nodes": [{"id": "facts", "kind": "agent", "prompt": "Check {{steps.write.output}}"}], "before": ["send"]},
  {"op": "remove", "ids": ["old_check"]},
  {"op": "replace", "node": {"id": "write", "kind": "agent", "prompt": "Write it shorter."}},
  {"op": "rewire", "id": "send", "needs": ["facts"], "join": "any"},
  {"op": "set", "scope": "research-19", "id": "find", "fields": {"prompt": "Look deeper at {{item}}.", "who.model": "m4"}, "apply": "now"}]}
```

  不认识的 `op`、多出来的键、少写的键都是 `BadGraph`，点名第几条，一次列全：`ops[1].op: unknown "delete"; use add, remove, replace, rewire or set`、`ops[2]: unknown key "step"; set takes scope, id, fields, apply`。理由：操作名放哪个键没有写死，规划方、命令行、测试会各写各的；悄悄丢掉一个写错的键，等于改了一半。
- F-77 `base` 大于现在的版本 → `BadGraph`（`no revision <n>`）。

### 8.3 哪些还算数 {#flow-8-3}

一句话：**一步的结果还算不算数，看它开始时依据的东西（`Input`）和现在的一不一样**，不看是哪种操作改的。

```rust
pub fn redo(before: &RunState, draft: &mut RunState, landed: &[Body], now_ms: u64) -> Vec<Body>;  // stale.rs
// before = 这条命令以前的状态，和 draft 比才知道这一版动了哪些键；landed = 刚落的事件，`apply` 从 `patched.ops` 里看
// 回的是：要先收掉的等待各一条 `wait_closed{dropped}`（F-45），最后最多一条 `voided`；回来时都已经折进 draft
```

- F-78 改图、退回、换输出（F-47）、map 重开、子流程换版之后，从动过的作用域开始，按先后看每一步，第一条对上的算：

| 次序 | 情况 | `how` |
|---|---|---|
| 1 | 定义没了 | `drop` |
| 2 | `skipped`，重判 6.1 结果变了；或者因为不再需要（`not_needed`）被 `canceled`，而它的汇合现在又不够数了 | `again` |
| 3 | `failed canceled held`，这一版动过它的定义（只改了 `title`、`optional`、`limits.*` 和 `at_once max_items max_rounds stall` 的不算；因为 `check_unknown` 停着、只改了 `checks` 的也不算，照旧停着，你点 `again`（`release{Check}`）就用新的验：到顶停着的要等 `release` 才接着做，`ledger.md` L-109 的 `add`、`raise` 就是补丁加 `release`） | `reset` |
| 4 | 开始时已停稳的上游，现在又没停稳；或者 `needs` 多了、少了 | `again` |
| 5 | `def`、`refs`、`from`、`outer` 有一处不同（`Open` 的不比） | `again` |
| 6 | `when` 这一版改了，现在不成立 | `again` |
| 7 | `checks` 这一版改了，阶段是 `done`、`checking` | `recheck` |
| 8 | `who` 这一版改了、或 `apply = restart`，在跑 | `swap` 或 `fresh`，见 8.5 |

  `again` 之后都是 `again=Fresh`。`pending` 的只看两样：要接着原会话（`Same`）而 4、5 成立的，改成 `Fresh`；`checks` 改了的，`kept=false`。map、loop、flow 里面有东西变了：自己已经结束的 `reopen`，下游按 4 走；自己是 `pending` 的 `kept=false`。这样一层层往外，到根为止。
- F-79 在跑的 loop 不因为 `body`、`until` 改了而作废：比 `def` 时不看这两个键，新的 `def` 跟着下一条 `round_started` 或收尾的 `ended` 里的 `input` 记下。`body` 下一轮生效；`until max_rounds stall` 在这一轮停稳后判断时就用新的。

| `how` | `pending` | `running` 叶子 | map、loop、flow | `checking waiting` | `stopping held` | `done failed canceled skipped` |
|---|---|---|---|---|---|---|
| `again` | `again=Fresh`，代不变 | `stopping`，`then=Again` | `pending`，代加一，**里面的不动**，重开时再对 | `pending`，代加一 | `then=Again` | `pending`，代加一，`bad=fixes=0`；`done` 的 `kept` 仍是真 |
| `reset` | 不会 | 不会 | 同左 | 不会 | `held` 同右；外部动作不明的不动 | `pending`，代加一，`bad=fixes=0`，`given_up=false` |
| `fresh` | 不会 | `stopping`，`then=Fresh` | 不会 | `again=Fresh` | 不动 | 不动 |
| `swap` | 不会 | `swap=true` | 不会 | 不动 | 不动 | 不动 |
| `recheck` | `kept=false` | 不会 | `checking` | `checking`，`round+1` | 不动 | `checking`，`round+1`，`kept=false` |
| `reopen` | `kept=false` | 不会 | `running` | | | 同左 |
| `drop` | 删 | `stopping`，`then=Drop` | 连里面一起 | 删 | `then=Drop`；`held` 删 | 删 |

在等、带着等待编号的步骤被 `again`、`recheck`、`drop`（连 `drop` 掉的 map、loop、flow 里面的）：`redo` 先照 F-45 给它们各落一条 `wait_closed{dropped}`，都排在那条 `voided` 前面，再折 `voided`。所以上表 `checking waiting` 那一列，带编号的等待和不带编号的等待走的是同一格：`again` 都是 `pending`、代加一，重新就绪时开的是 `nth` 加一的新等待，旧编号的到货是 `late`。map、loop、flow 被 `again` 时里面的不动：里面在等的照旧等着，等待也还开着，到了货照收；到它重开、真要 `drop` 掉哪几步时（F-61、F-63）才落。

- F-112 被改图叫停的都是 `soft`，`due = 现在 + 30 分钟`，过了点照 F-49 催。
- F-80 `again` 之后重新就绪时，6.3 第 4 条再比一次：上游重跑出来一模一样，这一步就直接沿用。上游**写过文件**的，`files` 一定变，不会沿用。话一样，文件可能不一样。

例（调研 20 家，做完 18 家，发现另外两家被收购）：规划方 `set` 掉 `research` 的 `over`，把那两家的值换成 `{name, acquired_by}`。18 家的值没变，原样留着；两个新项编号 20、21，去查收购方；`summary` 和 `accept` 等它们做完，重新汇总、再验一次。

### 8.4 在跑的怎么换 {#flow-8-4}

- F-81 `set` 的 `apply`，只对 `who.*` 有用：`now`（默认）= 停在安全点，同一个会话换完接着做；`next` = 下次尝试再用；`restart` = 停下，开新会话接着做，文件留不留见 F-130；`fields` 空着也行，就是原样重启这一步。都不算失败次数。
- F-82 `now`：`swap=true` 一直留着，`Keep`、`Nudge` 带着它；驱动器发 `replan`、落了 `chosen` 才清掉。之前断电，重启后再换一遍。

### 8.5 能换的每一项 {#flow-8-5}

这里是点名改一个任务的。改全局默认、流程、岗位、包各对谁生效，见约定 10.6。

| 换什么 | 键 | 还没开始 | 正在跑的那次尝试 | 已经做完 |
|---|---|---|---|---|
| 模型、思考强度、角色、工具、技能 | `who.model` `effort` `role` `tools` `skills` | 直接用新的 | 安全点换，同一会话接着做 | 不动 |
| 环境、预设 | `who.env` `who.preset` | 同上 | 同上；换不了的由 `base` 报错，改走 `restart` | 不动 |
| 执行器、岗位、目录 | `who.executor` `who.agent` `who.root` | 同上 | 一定是 `restart`：会话、记忆都不是一份；文件留给接手的（F-130） | 不动 |
| 备用模型、条件 | `who.fallback` `who.need` | 同上 | 不停，下次选的时候用 | 不动 |
| 预算、时长、步数 | `limits.*` | 同上 | 不停，马上生效 | 不动；到顶停着的接着跑 |
| 并行数 | 任务的 `parallel`、map 的 `at_once` | 同上 | 不停；改小了，在跑的跑完 | 不动 |
| 验收方式 | `checks` | 同上 | 不停，交结果时用新的 | 重新验，不重做 |
| 轮数、尝试次数 | `tries.*` | 同上 | 不停，马上生效 | 失败的重新打开 |
| 做什么 | `prompt args inputs out over body` | 同上 | 停下，新会话重做（loop 见 F-79） | 作废重做 |
| 先后和条件 | `needs join rest when` | 重新判断 | 依据没变就不停 | 依据没变就不动 |
| 名字、可选 | `title` `optional` | 同上 | 不停 | 不动 |

- F-83 每次换都留三样：`patched`（谁、为什么、改了哪些键）、`chosen.changed`（从什么换到什么）、`plan.why`。自动换备用模型也走 `chosen`。
- F-130 **换执行器、换岗位，换的是谁来做，不是从头做。** `restart` 只管会话：开一场新的。文件留不留由运行器定（`runner.md` R-224）：这一步依据的东西（`Input`，F-24，里面没有 `who`）没变，就留着，新来的先拿到接手单（`connect.md` C-211）；改了 `prompt args inputs out`、换了 `who.root` 的，从头铺。`failed`、`held` 的步骤换执行器走 F-78 第 3 行，代加一，依据没变，也留着。断电：新的执行器在 `patched` 里，文件在盘上，重开后照样接得起来。理由：换一家的原因多半是上一家崩了、限额了，做完的那几步没有错。
- F-84 想让做完的步骤换个模型重做：`set` 加 `release{Retry}`。光换 `who` 不动已完成的。

### 8.6 三种图分开 {#flow-8-6}

- **产品运行图**：`RunState`，版本是 `revision`，按 8.1 改，每一版都无环；权限不超过提的人。它来自的流程发布后不变，发新版不影响在跑的。
- **开发 PR 依赖图**：仓库的 `docs/tasks`，版本是 git 提交，合并 PR 的人能改，不进运行器。
- **个人世界图**：三期自己的数据，版本、权限、更新规则三期定。本包不存，不留接口。

**为什么**：整段重跑太贵：DBOS 从选中的步骤起全部作废（“DBOS discards the workflow's recorded steps from the selected step onward”，<https://docs.dbos.dev/python/tutorials/workflow-management>）。做法来自增量编译：记下每步读了什么，输入没变就沿用；重跑后输出一样，下游不动（Salsa、rustc、Bazel）。和它们不同的一点：模型每次结果不一样，所以先比输入，不靠重跑来比；写过外面的步骤不许靠重跑来验证。原话 “If it's the same as last time, we can backdate the result”（<https://salsa-rs.github.io/salsa/reference/algorithm.html>）。库用不上：它们要求同样的输入一定算出同样的结果。这一节风险最高：参考模型先写，随机模拟重点压。没选“每种操作各写一套”：容易漏。

**现有代码**：没有。**套用还是自己写**：`stale.rs` 约 250 行、`decide/patch.rs` 约 400 行（估计）。

**怎么测**：`keep_18_of_20`；`two_branches_only_changed_one_reruns`；`stale_base_table`；`stale_base_on_another_step_is_taken`；`swap_survives_crash`；`rerun_same_output_reuses_downstream`、`writer_rerun_never_reuses`；三个形状：`diamond_redoes_the_meeting_step_once`、`middle_rerun_same_output_stops_there`、`reading_another_upstream_redoes_only_it`；`remove_keeps_order`；`patch_during_stop`；`changed_or_removed_step_gives_up_its_wait_first`、`spare_branch_that_was_waiting_comes_back_with_a_new_wait`；断电：`patched` 和 `voided` 同一批，不会只有一半；不许误伤：`change_model_keeps_done_steps`、`title_change_touches_nothing`。

## 9 再来一次 {#flow-9}

### 9.1 失败了怎么办 {#flow-9-1}

**做完是什么样**：该等的等，该换的换，该停的停，次数和间隔都有数。

**怎么做**：`retry::next(kind, until_ms, bad, max, spare, now) -> Next`。`bad` 含这一次；`gap(b) = min(b × 4^(bad−1), 10 分钟)`；给了 `until_ms` 且更晚就用它。`spare > 0` 才谈得上换备用模型。

| 种类 | 没到上限 | 到了上限 |
|---|---|---|
| `transient` `timeout` `bad_output` | 隔 `gap(10 秒)`、立即、立即；第二次起换备用 | `GiveUp` |
| `overloaded` | 有备用立即换；没有隔 `gap(30 秒)` | `GiveUp` |
| `quota` | 有备用立即换；没有就 `Wait`，到恢复的时刻；不知道几点，15 分钟后再试 | 有备用时 `GiveUp`；等待不计次数 |
| `too_long` `stuck` | 立即，换备用（`too_long` 由 `route` 挑窗口更大的） | `GiveUp` |
| `tool` `env` `crash` | 隔 `gap(10 秒)`，不换模型 | `GiveUp` |
| `missing_cap` | 有备用立即换；没有是 `Hold{no_cap}` | `GiveUp` |
| `auth` `billing` | `Hold`：修好了接着做 | 同左 |
| `bad_input` `refused` `denied` | `GiveUp`，不试、不换 | 同左 |

- F-85 三层上限：返工 2 轮、尝试 3 次、换做法 2 次，一步最坏 27 次往返。
- F-129（第 4 批）**重跑一遍看看，没看成就用手上的。** `release{next: Retry}` 多一个可省的 `keep`，只有规则到点接着上一次做时给（`memory.md` 7.2 第 3 步），只对 `done` 的 `tool` 步骤有用，别的当没写。`released` 带着它，折成 `NodeState.keep`。`started` 时 `input` 和手上那份结果当时的不一样，就清掉：依据变了，旧的顶不了。以后照上表该等的等、该试的试；算出来是 `GiveUp`、`keep` 还在的，改成 `Done`：`output`、`made` 不动，`fail` 照写。变成 `done` 就清掉。
  - `made` 没变，下游照 F-80 沿用，不花钱。断电：`keep` 在事件里，重折出来一样。
  - 理由：20 家里一家的网站坏了一天，`map` 默认要全成，整张表就交不出来，第二天还得全价重来。没写 `keep` 的照旧算失败：你点名重做的没做成，要让你知道。
- F-86 停下来等人的（`held`）一律 7 天，`[run] hold_days` 能改，提醒归 `ledger`；失败以后等系统自己换做法的，24 小时。到期只放弃这一步，任务照样收尾。**收尾不丢东西**，手上的结果都在，随时能重试。只有外部动作不明没有期限：不能把“可能已经付了款”当没发生。

### 9.2 看证据决定下一步 {#flow-9-2}

| 看到什么 | 决定 | 谁做 |
|---|---|---|
| 必需的验收全过 | 立即结束，不多跑一轮 | F-41 |
| 有一条没过，能说出是哪步 | 只退那步 | F-43 |
| 退了几轮、换了几次还不过 | 换做法：`Ask{NewWay}`，带这步的 `fails` | 运行器叫规划方；它交补丁，或者说放弃 |
| 一批里成了一部分 | 成的留着，只重做没成的 | F-62、F-47 |
| 缺材料、缺授权、缺钱 | 等；别的分支照跑 | F-38 |
| 连着两次一模一样 | 不再退同一个会话 | 9.3 |
| 做成了，还带来一件会改变计划的事 | 不算失败；问一次规划方，图改不改由它说 | F-116 |
| 都试完了 | 停，交出已有的 | 6.5 |

- F-87 换做法的答复有三种：`patch{switch=true}`；规划方出不来、你说再试就 `release{Retry}`；`release{GiveUp}`。补丁交了、那步没动过，就再问一次，次数照算。规划方出不来（出错、说没办法），驱动器发 `release{Hold{new_way}}`：步骤从 `failed` 转 `held`，从这时起是等你，照 7 天算；重启后 `todo` 给的还是这条 `Ask`，看到阶段是 `held` 就只建待办，不再叫一次规划方。
- F-116 **做成了，还发现一件会改变计划的事**（第 2B 批）。`Outcome::Ok` 带一个可省的 `news`（一两句话，`runner.md` R-164）。`reported` 折的时候照它换掉 `NodeState.news`，没带就清空，`seq` 是这条事件的号；`started`、`voided` 清空。**没答** = 那一步是 `done`、`news` 有值，而且任务的 `replans` 小于 `settings.replans`（默认 3，`[run] replans`，0 就是从不问）。下面两种不算没答，只留在事件里：外面包着它的那个根步骤已经停稳、又不是 `done` 的（没做成又放弃了、取消、跳过）；任务记了 `cancel` 的。理由：问只在那个根步骤 `done` 时才问，它没做成，换做法时 `left` 已经给规划方看过，以后再没有谁会来问；照样算着，任务就一直“进行中”，一件待办都没有。
  - 没答以前，根作用域里它的下游先不开（F-54；`any`、`at_least` 也不数它，当它还在进行），任务也不收尾（F-67）；别的分支、同一批里别的项照跑。**只管根作用域**：一批的某一项、循环的一轮、子流程里面，它后面的步骤照跑，等外面那一步停稳了一起问。理由：问只在外面那步 `done` 时才问，里面先停住，外面就永远不会 `done`，两边互相等，任务卡死。循环删掉旧的一轮以前，那一轮没答的 `news` 挪到这个循环自己身上：字接在后面，用 `; ` 隔开，`seq` 用大的；不挪，第一轮的发现到第三轮就没了。
  - 什么时候问：根作用域里有一步 `done`，自己或里面有没答的 → `todo` 给一条 `Ask{path: 那一步, nth: replans + 1, why: Replan}`，几步都有就取路径最小的那步。`news(state) -> Vec<(Path, News)>`（`todo.rs`）给出这一刻该问的全部，一次问完。批量里要等这一批都停稳才问。那一步没做成的走 `NewWay`，`left` 的 `done` 里带着 `news`，规划方一样看得到。
  - 不占换做法的次数，不算失败，不建待办。到了次数的 `news` 只留在事件里，任务照跑到底。
  - 理由：20 家里 5 家带来新情况，来一条问一条就是五次；下游先开工，图一改又白做一遍，汇总和验收的钱付两次。
- F-117 答复是一条 `patch`，多一个可省的 `news: [seq…]`：看过的是哪几条。`ops` 空着就是“不用改”，只有带着 `news` 才许空，不带的报 `BadGraph`（`ops: required`）；空的不看 `base`、`revision` 不加、不走 8.3。折 `patched` 时把点到的几条清空，`replans` 加一，`switches` 不动；推导的名单（F-114）把那几步和外面包着它们的每一层都算动过。点到的已经一条都不剩（重发、断电再来）→ `Ok(空)`，图不改第二遍。`base` 撞了照回 `Conflict`，那几条还算没答，下一轮再问。

### 9.3 原地打转 {#flow-9-3}

```rust
pub struct Mark { pub output: Option<Json>, pub failed: Vec<String> }  // 这一轮交了什么、哪几条没过（排好序）
pub fn step(prev: Option<&Mark>, now: &Mark, same: u32) -> u32;  // 完全相同 same+1，否则 0
pub fn stuck(same: u32, limit: u32) -> bool;  // limit>0 且 same>=limit
```

- F-88 返工：`limit=1`，和上一轮完全一样就直接开新尝试（`stuck`）。loop：`limit=stall`，默认 2（连着三轮一样）；`body` 里有 `wait` 或 `human` 的默认 0 = 不查，轮询本来就该每次一样。
- F-89 打转只决定“换个办法”，不叫人。管住花费的是轮数、钱、时长；“几轮一样就停”没查到可靠的数字，2 是我们定的。

### 9.4 隔离区 {#flow-9-4}

- F-90 不另建队列。`failed`、`incomplete` 的任务和里面没成的步骤就是隔离区，编号、业务编号、历史都不变。看原因用 `left`；重放用 `release{Retry}`，只重做没成的；放弃用 `release{GiveUp}` 或取消。
- F-91 `left(state) -> Left { status, done:[{path, output, artifacts, news}], missing:[{path, why, output, artifacts}], tried:[{path, fails}], waiting:[{path, why}], next:[..] }`（`story.rs`），停下时交给你、换做法时交给规划方，是同一份。`next` 是现在能做的命令。`missing` 里的 `output`、`artifacts` 是没过、但手上有的稿子。

**为什么**：混在一起会误事：Claude Code 的流程里 agent 失败只回 `null`，分不清原因（<https://github.com/anthropics/claude-code/issues/114990>）。备用模型是你点名写的，先换它不算替你做主。

**现有代码**：单次请求的重试和 `Retry-After` 一期已有，`crates/agent-std/src/provider/http.rs:70`；本包只管整次尝试。错误分类 `crates/agent-std/src/provider/classify.rs:35`，由 `route` 翻成 16 种。**套用还是自己写**：`retry.rs` 加 `progress.rs` 约 150 行、`story.rs` 约 150 行（估计）；退避公式几行，不用库。

**怎么测**：`retry_table_*` 每格一例；`gap_is_capped`；`first_fail_second_pass_ends`；`refused_never_switches_model`；`hold_expires_then_retry_works`；`no_way_holds_seven_days_and_planner_not_called_again`；`left_keeps_partial_output`；新情况：`news_holds_the_next_step_until_answered`、`one_question_for_a_whole_batch`；断电：在等退避时重启，到点照样继续；不许误伤：`quota_wait_does_not_use_tries`、`rework_with_new_wording_is_not_stuck`、`fourth_news_does_not_stop_the_task`。

## 10 资源、预算、外部动作 {#flow-10}

### 10.1 资源撞不撞 {#flow-10-1}

**做完是什么样**：两个 agent 不会盖掉对方的改动；不相干的照样一起跑。

**怎么做**

```rust
pub struct Claim { pub res: String, pub mode: Mode /* Read | Write | Use */, pub max: Option<u32> /* 只有 Use 有，F-127 */ }
pub fn of(writes: &Writes, claims: &[Claim], ws: &str) -> Vec<Claim>;  // ws = 工作区编号，副本各有各的
pub fn norm(res: &str) -> Result<String, Problem>;
pub fn conflicts(a: &Claim, b: &Claim) -> bool;
pub enum Room { Free, Busy /* 撞了 */, Full { used: u32, max: u32 } }
pub fn room(new: &Claim, held: &[Claim]) -> Room;  // 先用 conflicts 逐个比，再数同名的 Use
```

- F-92 写法：`file:<ws>/<路径>`、`tree:<ws>/<目录>/`、别的 `<种类>:<编号>`（`account:stripe`、`page:notion/abc`）。种类任意小写名，不用登记。`claims` 里没写种类的当工作区里的路径，等于 `file:<ws>/<路径>`，末尾带 `/` 的是 `tree`，由 `of` 换。
- F-93 `writes`：`unknown` → 整个工作区一条写；`none` → 没有；`list` → 每条一个写，末尾带 `/` 是目录，带 `*` 的退到星号前最近的目录。
- F-94 `norm`：`\` 换 `/`，去掉 `.` 和重复的 `/`，算掉 `..`，出了工作区报 C22。符号链接、大小写、字符归一要看磁盘，由运行器先换成真实路径再给。
- F-95 撞：至少一个是写，而且同一个 `file`；或一个是 `tree`、另一个在它下面；或两个 `tree` 有包含关系；或别的种类完全相同。**不同 `ws` 永远不撞**。
- F-127 **一起用，最多几个。** `claims = [{ res = "build:linux", mode = "use", max = 2 }]`：同名的在用满 `max` 个，后来的排着，原因还是 `claims`。名字自己起，能写模板：`writers:{{inputs.repo}}` 就是一个仓一份名额。几处写的 `max` 不一样，按在用的和新来的里面最小的算。`use` 不挡 `use`，也不挡 `read`；有人 `write` 同一个名字，照 F-95 撞。一步对一个名字只算一个；`map` 的每一项是一步，各算各的。`room` 是纯函数，断电由 `runner.md` R-203 管。理由：“编译最多同时 2 个”“一个仓最多 3 个写手”用读和写表达不出来，用 `heavy` 又是全机一个数，会把浏览器、容器也一起限住。不加调度插件：谁先谁后已经有 R-47，缺的只是“几个”。只数写了它的那几步：它用 `agent` 叫出来的帮手是别的任务，不占这个名额（占的话，等着帮手的几步会互相卡住）；想连帮手一起封住，把分工画进图里，`map` 的每一项各占一个，再给这一步的 `tools` 写 `["-agent"]`。
- F-128 `use` 的 `max` 是 1 到 1000 的整数，名字要是 `<种类>:<编号>`，不能是文件、目录；`read`、`write` 不许带 `max`。读入时查，报 C28；`res` 里有模板的，换出来才查名字，不对就照 F-108 落 `GiveUp`，文字也是 C28。理由：漏写 `max` 的话，不管当成 1 还是不限，都有人会猜错；占文件要的是读和写，“三个人同时写一个文件”没有意思。
- F-96 排队只防“同时写”。另外两道归别人：一是写之前看版本（`tools.md` T-3、T-4）：`write` 碰到读过、后来又变了的文件就不写，回 `file changed since you read it: <path>; read it again`；没读过的照写，多一行提示，原来那版留着能撤；`edit` 不受这条管，永远在当前内容上找原文，找得到就改。二是副本合回来时按基线三方合并（`box.md` 第 14 节）。

**为什么**：不知道写哪就占整个工作区，是清单要的；但只占**自己那个工作区**，各用副本的不受影响。没选锁文件：重启后不知道是谁的。**现有代码**：一批工具调用内的冲突判断 `crates/agent-kernel/src/wave.rs:18`，照它的“读读不撞”。**套用还是自己写**：约 200 行（估计）。

**怎么测**：`alias_paths_conflict`（`src/a.rs`、`./src/../src/a.rs`、`src\a.rs`）；`tree_covers_file`；`glob_widens`；对称性（`conflicts(a,b) == conflicts(b,a)`，随机 1 万对）；`third_use_waits_and_the_smaller_max_wins`、`use_without_a_max_is_refused`；不许误伤：`read_read_ok`、`other_copy_ok`、`sibling_dirs_ok`、`src_ab_not_under_src_a`。

### 10.2 预算 {#flow-10-2}

算式照 `ledger` 的 L-7 到 L-9，单位百万分之一美元：

```rust
pub fn slice(left: Option<u64>, one: u64) -> u64;  // one = 估一次调用多少钱。None = 不限，给 8×one；否则 min(max(left/8, 2×one), left−one)
pub enum Admit { Go { slice: u64, hold: u64 }, Wait, Short }
pub fn admit(left: Option<u64>, one: u64, others_hold: bool, busy: bool /* 钱没花掉，只是被真在跑的占着；由 L 算好传进来，ledger.md L-9 */, waited_ms: u64) -> Admit;
```

- F-97 `left >= one` 或不限 → `Go`，`hold = slice + one`，不超过 `left`（`slice` 可以是 0）；`left < one`：别人占着预留，而且等了不到 60 秒、或者 `busy` 为真 → `Wait`；否则 `Short`。`one=0` → `Go{0,0}`。全部用饱和加减。
- F-98 `Short` 只停这一步（`Blocked{budget}`），别的照跑；加了额度接着做，不算失败。

### 10.3 外部动作 {#flow-10-3}

`action::step(from: Option<ActionState>, ev: ActionEvent) -> Result<ActionState, Reject>`。状态表只在这里，`ledger.md` 第 8 节引用它：

`没有 —Start→ intended`；`intended —Ok→ done`、`—Fail→ failed`、`—Lost→ unknown`（没回音、断电）；`unknown —Found→ done`、`—Absent→ absent`；`failed`、`absent —Start→ intended`；`done —Undone→ undone`。从七种起点乘七种事件，其余 40 格都是拒。

- F-99 `Found`、`Absent` 来自查询，也来自你说的“做了”“没做”。`unknown` 不能直接 `Start`，规则和理由在 `ledger.md` 第 8 节，这里只留状态表。库从备份恢复、要补一行时，先走 `Start` 再走 `Ok` 或 `Lost`，表不用加格。拒的文字：`cannot apply <ev> to an action that is <state>`，两个名字都小写，例 `cannot apply start to an action that is unknown`。

**现有代码**：没有。**套用还是自己写**：两块共约 150 行（估计）。**怎么测**（10.2、10.3）：`slice_table`（`ledger` 给的数：余 5.00、一次 0.35，片 0.70、预留 1.05）；`go_never_over_left`（随机 1000 组）；`action_table` 49 格；不许误伤：`no_limit_always_go`、`free_model_go`、`failed_can_start_again`。

## 11 一个选择函数 {#flow-11}

**做完是什么样**：选模型、选 agent、选渠道，问同一个函数，答同一种话：选了谁、为什么、别人为什么没选上；工具被挡在外面，也写着为什么。

**怎么做**

```rust
pub enum What { Way, Model, Tool, Skill, Agent, Flow, Context, Memory, Env, Executor, Check, Channel }
pub struct Cand { pub id: String, pub has: Json, pub score: Vec<i64> }  // has：它有什么；score：越大越好，先比前面的
pub struct Need { pub what: What, pub pin: Option<String>, pub must: Vec<(String, Cond)>, pub prefer: Vec<String>, pub take: u32 }
pub struct Choice { pub what: What, pub picks: Vec<String>, pub why: String, pub others: Vec<(String, String)> }
pub fn choose(need: &Need, cands: &[Cand]) -> Choice;
```

- F-100 `must` 每条是（给人看的名字，条件），条件用第 3 节的，对着 `has` 求值：引用写 `item.<字段>`，`item` 就是 `has`，例 `{ ref = "item.tools", eq = true }`。不成立就出局，原因记 `<名字> not met`，记第一条。
- F-101 `pin`（你点名的）：在而且过了 `must` → 就它，`why = pinned`。不在 → `picks` 空，`why = "<x>" not found`；没过 → `picks` 空，`why = "<x>": <名字> not met`。不悄悄换别人。
- F-102 剩下的先按 `prefer` 里的次序，再按 `score` 从大到小，再按 `id`；取前 `take` 个。`why` 是 `first in prefer`、`best score [9, 0]`、`only one left`、`nothing left` 之一；没轮上的记 `ranked <n>`，从 1 数。
- F-103 十二种选择都答得出“选了谁、为什么、没选谁、为什么”，写法一样（名字配一句理由），但不硬塞进一个函数：
  - 有好几个候选、要由程序排出先后的，走 `choose`，存下 `Choice`：模型（`route::pick`）、岗位（`agent::pick`）、渠道（C-89）。候选和分数由那个领域准备。
  - 一层盖一层、谁写了听谁的，走 `App::plan`，存下 `Why{什么、值、从哪来、理由}`：角色、技能、预设、环境、执行器、单个工具。环境写了一串的，取第一个能用的。
  - 只去掉用不了的、剩下的给模型自己挑：工具（`Shown.gone` 里一个名字一句理由，T-11）、技能（T-21）、记忆（用了哪几条查得到，`memory.md` 3.3 节）、上下文（材料包末尾的 `Not included: …`，M-99）。理由：看说明挑，模型比按词打分准；程序替它挑错了，它连补救的机会都没有。
  - 照表办的：任务方式和要不要用现成流程（M-29，`WayPick.why`）、验收方式（V-19）。
  - 看的地方只有两处：`openagent explain`（现在会怎么选）、`task show`（那一次怎么选的）。

**为什么**：你要的是每次选择都说得清，不是十二处都调同一段代码。真要排名的只有三处；别的硬套进来，得先编出分数，反而说不清。**现有代码**：没有。**套用还是自己写**：约 120 行（估计）。

**怎么测**：`pin_wins`、`pin_missing_is_not_replaced`、`first_failed_need_reported`、`tie_by_id`、`take_three`；不许误伤：`no_must_everything_allowed`、`unknown_prefer_name_ignored`。

## 12 参考模型、向量、随机模拟 {#flow-12}

**做完是什么样**：实现写错一条规则，测试就红。

**怎么做**

- F-104 `model/flow_model.py`：只用标准库；规则不算注释和空行不超过 600 行，文件末尾的自测不算在内。写：6.1、6.2 的判断，6.3 的推导，5.2 的两张表，8.2 的“动过没有”，8.3 的重算，9.1 的表，`todo`、`next_due`。简化：模板不替换，`refs` 直接给值；`out`、`checks` 用“合不合格”一个真假代替。第 3、10、11 节、2.3、9.3 和 F-116 到 F-118、F-129 不写进模型，用写卡人手写的例子。
- F-105 `model/gen_flow.py`：从小图（最多 5 步，含一个 map 或 loop）做有上限的广度搜索，每种（命令、阶段、走到的分支）留一个最短的样本。写两个文件到 `tests/data/flow/`：`decide.json`（给状态、命令、时间，要事件或拒绝；5.2 两张表每格至少一条，生成器自己数，缺一格就报错）、`states.json`（给事件，要状态、`todo`、`next_due`）。向量里的图不写模板和 `out`；`Rework` 的 `note`、`judged.mark` 两样不比：模型里它们只有合不合格一个真假，Rust 这边另有手写的用例。每条都带 `name cmd phase branch stage`：各测试按 `cmd` 取自己那几条，`stage` 是 `2B` 的等那一批。跑两次结果一样，CI 重新生成再比。
- F-106 `crates/agent-flow/tests/sim.rs`：Rust 随机模拟。种子 1 到 300，每个种子随机一张 3 到 12 步的图，外面的世界随机：乱序、重复、迟到、各种失败、改图、暂停、取消、加上限、合盖、你给做完的步骤换输出、交结果时带 `news`（第 2B 批）。每一步在三个地方随机断电：提交前、提交后动手前、动手后没回音；断电后只从事件重建，再照 `todo` 补。
  - **每个随机选择都从一串 `Vec<u32>` 里按次序取，取完给 0**：图长什么样、下一件事是什么、在哪断电都算。0 永远是最平常的那个（正常做完、不断电、不改图），所以串越短，故事越简单。
  - 这串数（0 到 2000 个）由 `proptest` 生成，每个种子开一个 `TestRunner`（`rng_seed = Fixed(种子)`，不存回归文件；`max_shrink_iters` 写 10000，默认只有用例数的四倍，长的串缩到一半就停，https://docs.rs/proptest/latest/proptest/test_runner/struct.Config.html ），走 `run_one`：出错就自动缩到最短，**缩的时候只认还违反同一条不变量的**。打印种子、缩完的串、第几步、哪条不变量、前 5 条事件；照着补成一条有名字的用例。
  - 同一个种子跑两遍，日志（命令、事件、断电的地方）逐字节一样。每晚换一段种子，打印出来。

```rust
// tests/common/mod.rs，骨架卡写好
pub struct Choices { /* 那串数和取到第几个 */ }
impl Choices { pub fn new(list: Vec<u32>) -> Choices;  pub fn pick(&mut self, n: u32) -> u32; }  // 0 到 n-1
pub struct Broken { pub rule: String, pub at: u32, pub log: Vec<String> }  // 哪条、第几步、日志
pub struct Shrunk { pub seed: u64, pub was: usize /* 原来那串有几个数 */, pub list: Vec<u32>, pub before: Broken, pub after: Broken }
pub fn seeds(range: RangeInclusive<u64>, f: impl Fn(&mut Choices) -> Result<(), Broken>) -> Vec<Shrunk>;  // 全部跑完再回，空 = 都过
```

每一步都查：

| 号 | 不变量 |
|---|---|
| J1 | 从头折事件 = 现在的状态；`seq` 连续 |
| J2 | 同一个状态、命令、时刻，结果相同；`start report judge open_wait close_wait` 重发一次，步骤不变、钱不多算 |
| J3 | 一条路径上，`same` 为假的 `started` 的尝试号比以前用过的都大（接着原会话的用原号）；同一时刻最多一次在跑 |
| J4 | 每次尝试的每一轮最多有一条 `reported`；`late` 前后，步骤状态一样 |
| J5 | 步骤开始时，6.1 判为就绪 |
| J6 | `todo` 和阶段对得上：叶子步骤 `running` 必有 `Keep` 或 `Nudge`（暂停时除外），`stopping` 必有 `Stop`；map、loop、flow 自己没有 |
| J7 | 没收尾的任务：`todo` 非空，或有 `next_due`，或有步骤在等外面，或你按了暂停 |
| J8 | `done` 的任务，要紧的步骤个个 `done` 或不需要做 |
| J9 | 收尾时没有在跑、在停、在等、停着待查的 |
| J10 | 一步做完以后，只要依据没变、没人对它 `release`、也没被验收点名退回，就不再有新的 `started`（做完以前的重试、返工不算） |
| J11 | `done` 的步骤，`input` 和现在重算的一样 |
| J12 | 花费等于各次尝试最后一次报的总数之和 |
| J13 | 外部动作不明的步骤，没人发话就不会再开始 |
| J14 | 图的每一版都过 `check`；动过图的 `patched`，`revision` 每次加一（`ops` 空的不加，F-117） |
| J15 | 每个种子在上限次数内停下来 |
| J16 | `base` 过时、照收了的补丁，和照现在的版本重交一遍，图相同 |

**为什么**：内核就是这么做的，一期证明有用。失败的例子动辄几十步，只给种子缩不短，所以生成和缩短的是那串数：“If the test fails, finds the minimal failing test case.”（<https://docs.rs/proptest/1.12.0/proptest/test_runner/struct.TestRunner.html>）。没选 `proptest-state-machine`：不合法的命令 `decide` 本来就会拒，用不着它管前提。**现有代码**：`model/kernel_model.py`、`model/gen_vectors.py`、`crates/agent-kernel/tests/sim.rs`（写法）、`crates/agent-kernel/tests/common/mod.rs:89`（向量跑法，一次报全部失败）、`.github/workflows/ci.yml` 的 `model` 作业。**套用还是自己写**：Python 两个共约 1000 行，`sim.rs` 约 900 行（估计），搜索照抄；生成和缩短用 `proptest 1.12.0`，只在测试里，只开 `std`。

**怎么测**：故意在模型里改坏一条规则，生成的文件必须变；故意在 `evolve` 里漏掉 `kept`，J10 必须红；`shrunk_case_still_breaks_same_rule`、`same_seed_same_story`。

## 限制

| 限制 | 挡什么 | 会误伤什么 | 默认 | 怎么放行 | 证明不误伤的用例 |
|---|---|---|---|---|---|
| 图要过检查（2.3） | 跑起来才发现写错 | 少见但合理的写法 | 开 | 照报错改；没写 `out` 就不查类型 | `no_out_no_type_check` |
| 循环必须写 `max_rounds` | 永远转下去 | 想一直盯着的事 | 必填，数字不限 | 写大一点，或用触发规则每次开新任务 | `max_rounds_can_be_huge` |
| 单张图 1000 步、嵌套 8 层 | 写错的巨图 | 很大的手写图 | 1000、8 | 用 `map`、子流程，展开的不算 | `map_of_900_ok` |
| 一个任务开始 20000 次、展开 20000 步，一个列表 1000 项 | 失控的分叉 | 很大的正经任务 | 到顶是停下来问，不是失败，不截断 | `[run] max_starts`、`max_nodes`，步骤里写 `max_items`；加大再恢复，什么都不丢 | `cap_pauses_not_fails` |
| 返工 2、尝试 3、换做法 2 | 无底洞 | 多试几次就能成的 | `[run]` 的数 | 步骤里写 `tries`，或收尾后重试 | `retry_after_failed_run_continues` |
| 新情况最多问规划方 3 次（F-116） | 改来改去停不下来 | 真的一波接一波有新情况 | 3，每个任务 | `[run] replans` 改大；到了次数任务照跑，你随时能自己改图 | `fourth_news_does_not_stop_the_task` |
| 不知道写哪就占整个工作区 | 互相覆盖 | 其实不相干的两步 | 只在同一个工作区里 | 写 `writes`，或各用副本 | `other_copy_ok` |
| 步骤结果 256 KiB | 撑大状态和提示词 | 结果本来就大 | 262144 字节 | 存成文件交路径；会先退回去改 | `big_output_reworked_as_file` |
| 外部动作不明就停这一步 | 重复付款、重复发信 | 其实没发出去的 | 只停这一步，别的照跑 | 自动查回执；或你说做了、没做、重来 | `held_step_does_not_stop_siblings` |
| 停着等你 7 天后放弃这一步 | 无人看管的任务永远挂着 | 休假没看的人 | 7 天；等系统换做法的 24 小时；外部动作不明的没有期限；合盖、关机不算 | `[run] hold_days` 改大；收尾后 `task retry` 接着做，东西都在 | `hold_expires_then_retry_works` |

## 要别人提供

骨架卡先放（批次 1）：`lib.rs` 的栏杆照 `crates/agent-kernel/src/lib.rs:8-10`；第 1、2、4 节的全部类型，`report` 命令带可省的 `back`（F-38）；约定 5.1 的函数和 `graph::read`、`look`、`left` 的空函数；`decide/mod.rs` 的分发；`deps.allow`；`tests/common/mod.rs` 的向量跑法和 `Choices Broken Shrunk seeds`（F-106，写好，不是空的）；`agent-flow` 的 `Cargo.toml`：`serde` 加开 `rc`（状态里有 `Arc`，向量才读得进来），`[dev-dependencies]` 加 `proptest`（`=1.12.0`，只开 `std`）。还有 `state.rs`、`settle::{derive, first}` 和 `Derived`、`ready::{ready, input}` 和 `Ready`、`stale::redo`、`value::find`、`Path::{node, item, scope}`、`progress::step` 的空函数、第 3 节和第 11 节的类型、`tests/data/flow/json_schema/`（F-21 每个关键字一份官方样例，`THIRD_PARTY.md` 登记 MIT）。批次 2B 的 `decide/expand.rs`、`decide/round.rs`、`story.rs` 先放空函数，返回“什么都没有”。`model/` 两个脚本的壳：`--selftest` 没有用例就退出 0；CI 的 `model` 作业跑两个 `--selftest`，再跑 `gen_flow.py` 并比对。

| 归谁 | 要什么 |
|---|---|
| R | 用户原话先过 `value::quote`；第一条消息用 `started.body`；`Start{same}` 接着原会话，也要过三关；`Keep{swap}` 换完发 `replan`；`stopping` 的有限时间内一定报 `Canceled`，杀不掉也报；离开 `running checking stopping` 就放掉 `claims`；`writes` 定实、`report` 带 `wrote`；资源名先换成真实路径；`Ask{NewWay}`：阶段是 `failed` 就叫规划方，带 `left`，它没办法就发 `release{Hold{new_way}}`；阶段是 `held` 就建待办；`Ask{Replan}`：叫规划方，用带 `news` 的 `patch` 答，怎么都要答（R-164）；`map` 里每项的 `who` 用 `look` 换好的；断网不报失败；会话里的工具不能对“外部动作不明”的步骤 `release` |
| W | `wait_closed{dropped}` 时收掉那条等待，`ask:` 的待办同一个事务里作废（哪五种事件前面会有这一条，见 F-45）；早到的先存着 |
| V | `CheckResult.blame`；`check` 能重复做；换了 `checks` 会带新的 `round` 再来一次；`names()` 给出每个验收器的参数格式 |
| L | `actions`、预算用 10.2、10.3 的函数 |
| M | 报错翻成 16 种；知道几点恢复就填 `until_ms`；`Plan.spare` |
| T、E | F-96 的写前查版本；副本三方合并 |
| D | CI 的 `model` 作业加跑 `flow_model.py`、`gen_flow.py` 的 `--selftest`，再跑 `gen_flow.py` 并比对；`agent-flow` 的 `deps.allow` 检查和变异测试 |

## 要改约定

都已收进约定。

## 拿不准

- “只重做受影响的”，做法有先例（第 8 节），用在会改图、结果又不固定的任务上没查到先例。模拟专门压它；真实任务里 `wrote` 说不清时按写过算，会多跑，不会少跑。
- 参考模型 600 行可能紧。超了就把 9.1 的表挪成手写例子（8.2 现在只剩一个判断，挪了省不下几行）。
- `stall` 的 2、等换做法的 24 小时、退避的间隔是按常识定的，跑一周真任务再调。
- 状态里留着全部步骤的输出。20000 步、每步 10 KB 约 200 MB，没量过；平常几百步的任务几兆。每条命令不再整份抄（F-115），内存里只有一份。量出来还是太大，就把旧作用域的输出挪出内存。

## 卡片草稿

测试文件都在 `crates/agent-flow/tests/`。

```json
[
{"id":"P15-F01","title":"参考模型","stage":"1","tier":"strong","size":"L","kind":"tests","owns":["model/flow_model.py"],"tests":[],"after":[],"covers":["GRA-04"],"what":"F-104；自查用 `--selftest`"},
{"id":"P15-F02","title":"生成向量","stage":"1","tier":"strong","size":"M","kind":"tests","owns":["model/gen_flow.py","tests/data/flow/decide.json","tests/data/flow/states.json"],"tests":[],"after":["P15-F01"],"covers":["RUN-02"],"what":"F-105；改坏模型里一条规则，生成的文件要变"},
{"id":"P15-F03","title":"编号、读图","stage":"1","tier":"normal","size":"L","owns":["crates/agent-flow/src/graph.rs"],"tests":["graph_read.rs"],"after":["P15-F04"],"covers":["RUN-02","GRA-03","GRA-08"],"what":"F-4 到 F-11、F-107 的类型和读入、F-108 的读入；C03、C04、C05、C25、C26、C28（F-128）；读完调 `check`（F-4）"},
{"id":"P15-F04","title":"取值和条件","stage":"1","tier":"normal","size":"M","owns":["crates/agent-flow/src/ids.rs","crates/agent-flow/src/value.rs"],"tests":["ids.rs","value.rs"],"after":[],"covers":["GRA-01"],"what":"F-1 到 F-3 的路径；F-14 到 F-20"},
{"id":"P15-F05","title":"输出格式","stage":"1","tier":"normal","size":"M","owns":["crates/agent-flow/src/schema.rs"],"tests":["schema.rs","schema_official.rs"],"after":[],"covers":["GRA-01"],"what":"F-21、F-22"},
{"id":"P15-F06","title":"图检查：结构","stage":"1","tier":"normal","size":"L","owns":["crates/agent-flow/src/check.rs"],"edits":["crates/agent-flow/src/graph.rs"],"tests":["check_shape.rs"],"after":["P15-F03","P15-F04","P15-F13"],"covers":["GRA-01"],"what":"2.3 的 C01、C02、C06 到 C10、C13 到 C16、C18、C22、C23，F-110；模板查到 who、on、checks、writes 里（F-6、F-8、F-107）；读坏了的也一起报（F-4）"},
{"id":"P15-F07","title":"事件和折叠","stage":"1","tier":"strong","size":"L","owns":["crates/agent-flow/src/event.rs","crates/agent-flow/src/evolve.rs"],"tests":["evolve.rs","event_codec.rs"],"after":["P15-F02","P15-F04"],"covers":["RUN-02"],"what":"F-23 到 F-31、F-115、F-131，8.3 第二张表"},
{"id":"P15-F08","title":"就绪和推导","stage":"1","tier":"strong","size":"L","owns":["crates/agent-flow/src/ready.rs","crates/agent-flow/src/decide/settle.rs"],"tests":["ready.rs","settle.rs"],"after":["P15-F04","P15-F07","P15-F13"],"covers":["GRA-02","GRA-04"],"what":"F-53 到 F-55、F-57 到 F-59、F-65、F-67；F-114 的名单；F-45 的 `drops`，推导第 2、3 条用它先收等待"},
{"id":"P15-F09","title":"开始、现在该做什么","stage":"1","tier":"strong","size":"L","owns":["crates/agent-flow/src/decide/start.rs","crates/agent-flow/src/todo.rs"],"edits":["crates/agent-flow/src/decide/mod.rs"],"tests":["start.rs","todo.rs"],"after":["P15-F08","P15-F03"],"covers":["GRA-04"],"what":"F-35、F-50、F-111、第 7 节；look 换好 who、on、writes、claims（F-8、F-108）"},
{"id":"P15-F10","title":"交结果、验收","stage":"1","tier":"strong","size":"L","owns":["crates/agent-flow/src/decide/report.rs","crates/agent-flow/src/decide/judge.rs"],"tests":["report.rs","judge.rs"],"after":["P15-F05","P15-F08","P15-F12","P15-F16"],"covers":["ART-11","GRA-07","WAIT-04"],"what":"F-36 到 F-44"},
{"id":"P15-F11","title":"暂停、取消、释放、等待、到点","stage":"1","tier":"strong","size":"L","owns":["crates/agent-flow/src/decide/run.rs","crates/agent-flow/src/decide/release.rs","crates/agent-flow/src/wait.rs"],"tests":["run.rs","release.rs","wait.rs","table.rs"],"after":["P15-F08","P15-F09","P15-F10","P15-F12","P15-F16","P15-F06"],"covers":["RUN-06","GRA-09"],"what":"F-34、F-45 到 F-52、F-86、F-87 的 release{Hold}、F-90、F-109；5.2 全表的测试"},
{"id":"P15-F12","title":"重试、打转","stage":"1","tier":"normal","size":"S","owns":["crates/agent-flow/src/retry.rs","crates/agent-flow/src/progress.rs"],"tests":["retry.rs","progress.rs"],"after":[],"covers":["RUN-06","WAIT-05"],"what":"9.1 的表、F-85、F-88、F-89"},
{"id":"P15-F13","title":"资源撞不撞","stage":"1","tier":"normal","size":"M","owns":["crates/agent-flow/src/claims.rs"],"tests":["claims.rs"],"after":[],"covers":["GRA-05"],"what":"F-92 到 F-95，F-127"},
{"id":"P15-F14","title":"预算和外部动作的算式","stage":"1","tier":"normal","size":"S","owns":["crates/agent-flow/src/budget.rs","crates/agent-flow/src/action.rs"],"tests":["budget.rs","action.rs"],"after":[],"covers":["WAIT-05"],"what":"10.2、10.3"},
{"id":"P15-F15","title":"改图：删、换、改依赖","stage":"2B","tier":"strong","size":"M","owns":[],"edits":["crates/agent-flow/src/decide/patch.rs","crates/agent-flow/tests/patch.rs"],"tests":["crates/agent-flow/tests/patch_ops.rs"],"after":["P15-F25"],"covers":["GRA-06","GRA-08","GRA-10"],"what":"F-73 里的 `remove replace rewire`、`switch`，F-83 其余的，F-124 的另外三种操作"},
{"id":"P15-F26","title":"做到一半有新情况，问一次再接着走","stage":"2B","tier":"strong","size":"M","owns":[],"edits":["crates/agent-flow/src/evolve.rs","crates/agent-flow/src/ready.rs","crates/agent-flow/src/decide/settle.rs","crates/agent-flow/src/todo.rs","crates/agent-flow/src/decide/patch.rs"],"tests":["news.rs"],"after":["P15-F17","P15-F24","P15-F25"],"covers":["GRA-06","GRA-07"],"what":"F-116、F-117；`news(state)` 写在 `todo.rs`"},
{"id":"P15-F16","title":"重算哪些还算数","stage":"1","tier":"strong","size":"L","owns":["crates/agent-flow/src/stale.rs"],"tests":["stale.rs","swap.rs"],"after":["P15-F08","P15-F09"],"covers":["GRA-06","ART-11","GRA-10"],"what":"F-78 到 F-82、F-112；菱形、重跑没变、换了上游三个形状都要测；在等的步骤被作废、删掉，先收等待（F-45）"},
{"id":"P15-F25","title":"改图：改几个键、加步骤","stage":"1","tier":"strong","size":"M","owns":["crates/agent-flow/src/decide/patch.rs"],"tests":["patch.rs"],"after":["P15-F06","P15-F16","P15-F09"],"covers":["GRA-06","GRA-08","GRA-10"],"what":"F-75、F-76、F-113、F-124；F-73、F-77、F-81、F-83 里 `set` 和 `add` 用到的"},
{"id":"P15-F17","title":"批量","stage":"2B","tier":"strong","size":"L","owns":["crates/agent-flow/src/decide/expand.rs"],"edits":["crates/agent-flow/src/decide/judge.rs","crates/agent-flow/src/decide/release.rs","model/flow_model.py","tests/data/flow/decide.json","tests/data/flow/states.json"],"tests":["map.rs"],"after":["P15-F16"],"covers":["GRA-02"],"what":"F-60 到 F-62、F-66；F-114 里 map 的那几条；F-42 里“点了名的先退给上游”那半句；`drop` 掉的项先收等待（F-45）"},
{"id":"P15-F24","title":"循环、子流程","stage":"2B","tier":"strong","size":"L","owns":["crates/agent-flow/src/decide/round.rs"],"edits":["crates/agent-flow/src/graph.rs","crates/agent-flow/src/schema.rs"],"tests":["loop_step.rs","subflow.rs"],"after":["P15-F17"],"covers":["LOOP-03","GRA-03"],"what":"F-56、F-63、F-64；9.3 的 loop 那半；一步交出来的图 F-118，C27；流程的参数补默认值 F-119；开新一轮先收上一轮的等待（F-45）"},
{"id":"P15-F18","title":"选择函数","stage":"1","tier":"normal","size":"S","owns":["crates/agent-flow/src/choose.rs"],"tests":["choose.rs"],"after":["P15-F04"],"covers":["GOAL-08"],"what":"第 11 节"},
{"id":"P15-F19","title":"图检查：类型、名字、扩展","stage":"2B","tier":"normal","size":"M","owns":[],"edits":["crates/agent-flow/src/check.rs"],"tests":["check_names.rs"],"after":["P15-F06"],"covers":["GRA-01","LOOP-03"],"what":"C11、C12、C17、C19 到 C21、C24，F-12；验收项的名字和参数（F-107）"},
{"id":"P15-F20","title":"从头到尾的例子","stage":"2B","tier":"normal","size":"M","kind":"tests","owns":[],"tests":["cases_graph.rs","cases_loops.rs"],"after":["P15-F15","P15-F24","P15-F26"],"covers":["GRA-06","GRA-07","GRA-09","LOOP-03"],"what":"8.3 的 20 家，从 `news` 开始；迟到不覆盖；第二次验收过了就停；6.6 每种循环一张图"},
{"id":"P15-F21","title":"随机模拟：基础","stage":"1","tier":"strong","size":"L","kind":"tests","owns":[],"tests":["sim.rs","common/world.rs"],"after":["P15-F09","P15-F10","P15-F11"],"covers":["RUN-06"],"what":"F-106，不含改图、map、loop；查 J1 到 J15；出错自动缩短。证据：漏掉 kept 时 J10 变红"},
{"id":"P15-F22","title":"停下时交代清楚","stage":"2B","tier":"normal","size":"M","owns":["crates/agent-flow/src/story.rs"],"tests":["story.rs","rework_policy.rs"],"after":["P15-F11","P15-F15","P15-F26"],"covers":["WAIT-04","WAIT-05"],"what":"F-91；9.2 每行一例，9.1 每类失败从头走到尾"},
{"id":"P15-F23","title":"随机模拟：改图、批量、循环","stage":"2B","tier":"strong","size":"M","kind":"tests","owns":[],"edits":["crates/agent-flow/tests/common/world.rs"],"tests":["sim_graph.rs"],"after":["P15-F15","P15-F21","P15-F24","P15-F26"],"covers":["GRA-06","LOOP-03"],"what":"F-106 其余部分：带改图、map、loop 的图上再查 J1 到 J15，加 J16；F-114 的名单也在这里再比一遍"}
]
```
