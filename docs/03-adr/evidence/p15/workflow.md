# 可持久工作流和运行中可改的动态工作流（调研，2026-12-22）

说明：原句从打开过的页面逐字复制（省掉了 Markdown 链接语法）。GitHub issue 是用户报告。

## 一、事实表

| 编号 | 事实 | 网址 | 原句 | 日期/版本 | 问题 |
|---|---|---|---|---|---|
| 1 | Claude Code 的 dynamic workflow 是一段 JavaScript 脚本，由 Claude 写、运行时后台执行 | https://code.claude.com/docs/en/workflows | A dynamic workflow is a JavaScript script that orchestrates many subagents at once. | 页面未标日期，2026-12-22 打开 | 1 |
| 2 | 脚本方式把循环、分支、中间结果放进代码，主对话只拿最终结果 | https://code.claude.com/docs/en/workflows | A workflow script holds the loop, the branching, and the intermediate results itself, so Claude's context holds only the final answer. | 页面未标日期，2026-12-22 打开 | 1 |
| 3 | 人可以在运行前看脚本原文 | https://code.claude.com/docs/en/workflows | read the script before deciding | 页面未标日期，2026-12-22 打开 | 1 |
| 4 | 脚本里禁用 Date.now()/Math.random()/new Date()，为了重启时重复同样的 agent() 调用 | https://code.claude.com/docs/en/workflows | `` Claude Code makes `Date.now()`, `Math.random()`, and a no-argument `new Date()` throw inside the script `` | 页面未标日期，2026-12-22 打开 | 2 |
| 5 | 恢复按启动顺序匹配：第一个 prompt 变了的 agent 和它之后的全部重跑，即使已完成 | https://code.claude.com/docs/en/workflows | The first agent whose prompt differs from the previous run, because you edited the script or an earlier agent returned something different, runs again, and so does every agent after it, even ones that completed. | 页面未标日期，2026-12-22 打开 | 2,5 |
| 6 | 运行中不接受用户输入；要阶段签字只能把每阶段拆成单独 workflow | https://code.claude.com/docs/en/workflows | For sign-off between stages, run each stage as its own workflow | 页面未标日期，2026-12-22 打开 | 3,5 |
| 7 | 单次运行上限 1,000 次 agent() 调用，防止失控循环 | https://code.claude.com/docs/en/workflows | `` 1,000 `agent()` calls per run `` | 页面未标日期，2026-12-22 打开 | 6 |
| 8 | 超过 25 个 agent 或预计超 150 万 token 时只警告，不暂停不限制 | https://code.claude.com/docs/en/workflows | The warning is advisory: it doesn't pause or limit the run. | 页面未标日期，2026-12-22 打开 | 6 |
| 9 | 官方示例把“连续两轮无进展就停”写在任务提示里 | https://code.claude.com/docs/en/workflows | two rounds in a row make no progress | 页面未标日期，2026-12-22 打开 | 6 |
| 10 | agent() 被停或遇不可恢复错误时得到 null | https://code.claude.com/docs/en/workflows | `` An `agent()` call resolves to `null` if you stop it mid-run or it hits an unrecoverable API error. `` | 页面未标日期，2026-12-22 打开 | 7 |
| 11 | 脚本里给某阶段指定的模型，按“单次调用参数”那一级参与解析 | https://code.claude.com/docs/en/workflows | A model the script names for a stage counts as the per-invocation model in that order. | 页面未标日期，2026-12-22 打开 | 8 |
| 12 | 子 agent 模型解析顺序：单次调用参数 > agent 定义的 model 字段 > 环境变量 > 主对话（或父子 agent）模型 | https://code.claude.com/docs/en/sub-agents | `` The per-invocation `model` parameter, which Claude can pass when it starts the subagent. `` | 页面未标日期，2026-12-22 打开 | 8 |
| 13 | Agent 工具可按单次调用传 effort（需 v2.1.292+） | https://code.claude.com/docs/en/sub-agents | `` it can also pass an `effort` parameter for that invocation. `` | 页面未标日期，2026-12-22 打开 | 8 |
| 14 | agent teams 的共享任务表：三种状态、可声明依赖，依赖完成自动解锁 | https://code.claude.com/docs/en/agent-teams | Tasks have three states: pending, in progress, and completed. A task can also depend on other tasks and shows as blocked in the task list until they're completed. | 页面未标日期，2026-12-22 打开 | 5 |
| 15 | 已知限制：队员有时不把任务标完成，下游一直被堵 | https://code.claude.com/docs/en/agent-teams | Task status can lag: teammates sometimes fail to mark tasks as completed, which blocks dependent tasks. | 页面未标日期，2026-12-22 打开 | 5,7 |
| 16 | /goal 每轮后由独立小模型判定 met / not yet / impossible；连续几轮不用工具就停 | https://code.claude.com/docs/en/goal | If Claude answers the evaluator several turns in a row without using a tool, Claude Code stops the loop and returns control to you with the goal still set. | 页面未标日期，2026-12-22 打开 | 6 |
| 17 | Stop hook 连续续跑 8 次后强制结束 | https://code.claude.com/docs/en/hooks | after stop hooks have continued the turn eight times in a row, Claude Code overrides the next block and ends the turn. | 页面未标日期，2026-12-22 打开 | 6 |
| 18 | 发布博客：进度边跑边存，中断后从断处继续 | https://claude.com/resources/articles/introducing-dynamic-workflows-in-claude-code | Progress is saved as the run goes, so a job that's interrupted picks up where it left off instead of starting over. | 2026-05-28 | 2 |
| 19 | 更新日志 2.1.259：修过恢复时同一批 agent 跑两份 | https://raw.githubusercontent.com/anthropics/claude-code/main/CHANGELOG.md | Fixed resuming a workflow run while its previous stopped run was still exiting, which could run duplicate copies of its agents | 版本 2.1.259（日志未标日期） | 2 |
| 20 | 更新日志 2.1.265：恢复时找不到运行日志改为明确报错，不再全部重跑 | https://raw.githubusercontent.com/anthropics/claude-code/main/CHANGELOG.md | a resume whose run journal is missing now fails with a clear error instead of rerunning every agent | 版本 2.1.265（日志未标日期） | 2 |
| 21 | 更新日志 2.1.283：模型降级期间启动的 workflow 曾让所有 agent 都用降级模型 | https://raw.githubusercontent.com/anthropics/claude-code/main/CHANGELOG.md | Fixed dynamic workflows started during a model fallback running every agent on the fallback model instead of retrying the configured model | 版本 2.1.283（日志未标日期） | 8 |
| 22 | 坑：脚本和 prompt 都没变，第二次恢复仍重跑了已完成的 agent（用户报告，未关） | https://github.com/anthropics/claude-code/issues/119255 | A second resume of the same workflow run re-ran agents that had already finished. | 2026-12-21 创建，open | 2 |
| 23 | 坑：Temporal.Now 绕过确定性护栏（用户报告，未关） | https://github.com/anthropics/claude-code/issues/110884 | `` `Temporal` is exposed to workflow scripts `` | 2026-11-18 创建，open | 2 |
| 24 | 坑：子 agent 的工具调用不返回就永远 running，没有超时（用户报告，未关） | https://github.com/anthropics/claude-code/issues/115031 | a subagent whose tool call never returns stays "running" forever | 2026-12-08 创建，open | 6,7 |
| 25 | 坑：脚本只拿到 null，分不清失败原因；改了一半的文件留在工作区（用户报告） | https://github.com/anthropics/claude-code/issues/114990 | `` It gets `null`, not an error type. `` | 2026-12-07 创建，open | 7 |
| 26 | 坑：大量 agent 调用被额度拒绝，运行仍报 completed（用户报告） | https://github.com/anthropics/claude-code/issues/118961 | a run whose agent calls a usage limit refused is reported as "completed" | 2026-12-20 创建，open | 7 |
| 27 | 坑：一次 Workflow 调用起了 59 个顶级模型 agent，23 分钟约 1.27 亿 token（用户报告） | https://github.com/anthropics/claude-code/issues/92691 | `` A single `Workflow` invocation spawned **59 frontier-tier agents** and consumed **~127M tokens in 23 minutes** `` | 2026-09-07 创建，closed not_planned | 6,8 |
| 28 | 用户报告：agent(prompt, opts) 接受单次 model/effort，但运行记录不记（官方文档没查到 effort 选项） | https://github.com/anthropics/claude-code/issues/92990 | `` accepts per-call `model` and `effort` overrides `` | 2026-09-09 创建，closed not_planned | 8 |
| 29 | Claude Managed Agents 的 dynamic workflows（beta）：同样是模型写程序、服务器后台跑 | https://platform.claude.com/docs/en/managed-agents/workflow-runs | A **workflow** is a program that an agent writes to run many agents and combine what they return. | 页面未标日期，2026-12-22 打开（beta 头 managed-agents-2026-04-01） | 1 |
| 30 | 官方明说：run 结果 completed 不代表活干成了，线程失败也可能 completed | https://platform.claude.com/docs/en/managed-agents/workflow-runs | `` A run can end `completed` even though work on its threads failed, or a thread couldn’t be created. `` | 页面未标日期，2026-12-22 打开 | 7 |
| 31 | 官方要求：同一份工作可能建多个线程，工具要可重复调用 | https://platform.claude.com/docs/en/managed-agents/workflow-runs | make the tools your agents call safe to call twice. | 页面未标日期，2026-12-22 打开 | 2,7 |
| 32 | 硬上限：单 run 共 1,000 个 agent（超了整个 run 报错）；同页限制表另有同时 64 线程、默认寿命 24 小时 | https://platform.claude.com/docs/en/managed-agents/workflow-runs | `` the server doesn’t start another agent, and the run ends with `thread_limit_error` `` | 页面未标日期，2026-12-22 打开 | 6 |
| 33 | define_outcome：独立 grader 按 rubric 打分，max_iterations 默认 3、最大 20 | https://platform.claude.com/docs/en/managed-agents/define-outcomes | max_iterations is optional. The default is 3 and the maximum is 20. | 页面未标日期，2026-12-22 打开 | 6 |
| 34 | LangGraph 对所有线程（含恢复中的）立即用最新图，不把 run 钉在旧版本 | https://docs.langchain.com/oss/python/langgraph/backward-compatibility | LangGraph applies the latest graph immediately to *every* thread, both new threads and threads that resume from a checkpoint. | 页面未标日期，2026-12-22 打开；最新版 1.3.5（2026-12-18） | 4 |
| 35 | 删除或改名节点后，停在该节点的线程恢复会失败 | https://docs.langchain.com/oss/python/langgraph/backward-compatibility | On resume, LangGraph cannot find the node by its saved name and the run fails. | 页面未标日期，2026-12-22 打开；最新版 1.3.5（2026-12-18） | 4,5 |
| 36 | 边不存进 checkpoint，可增删节点和边而不破坏恢复 | https://docs.langchain.com/oss/python/langgraph/graph-api | You can add or remove nodes and edges without breaking resume for existing threads. | 页面未标日期，2026-12-22 打开；最新版 1.3.5（2026-12-18） | 5 |
| 37 | 缓存结果和 resume 值按重放中的位置匹配，位置一变会错配 | https://docs.langchain.com/oss/python/langgraph/backward-compatibility | LangGraph matches cached results and resume values to calls by their position in the replay | 页面未标日期，2026-12-22 打开；最新版 1.3.5（2026-12-18） | 2,4 |
| 38 | 图 API 在 super-step 边界存 checkpoint，不在节点函数中间 | https://docs.langchain.com/oss/python/langgraph/graph-api | LangGraph saves checkpoints at super-step boundaries, not mid-function inside a node. | 页面未标日期，2026-12-22 打开；最新版 1.3.5（2026-12-18） | 2 |
| 39 | 中断恢复时整个节点从头重跑 | https://docs.langchain.com/oss/python/langgraph/interrupts | the runtime restarts the entire node from the beginning | 页面未标日期，2026-12-22 打开；最新版 1.3.5（2026-12-18） | 2,3 |
| 40 | 中断后无限期等人 | https://docs.langchain.com/oss/python/langgraph/interrupts | Graph waits indefinitely | 页面未标日期，2026-12-22 打开；最新版 1.3.5（2026-12-18） | 3 |
| 41 | 长时间中断后，执行有副作用的操作前要重读外部状态 | https://docs.langchain.com/oss/python/langgraph/interrupts | After a long interrupt, re-read external state | 页面未标日期，2026-12-22 打开；最新版 1.3.5（2026-12-18） | 3 |
| 42 | 同一步里某节点失败，已成功节点的写入保留，恢复不重跑 | https://docs.langchain.com/oss/python/langgraph/checkpointers | When you resume graph execution from that super-step you don't re-run the successful nodes. | 页面未标日期，2026-12-22 打开；最新版 1.3.5（2026-12-18） | 7 |
| 43 | durability=exit 时运行中崩溃无法恢复 | https://docs.langchain.com/oss/python/langgraph/checkpointers | intermediate state is not saved, so you cannot recover from system failures (like process crashes) mid-execution. | 页面未标日期，2026-12-22 打开；最新版 1.3.5（2026-12-18） | 2 |
| 44 | 递归上限默认 10,007 个 super-step | https://docs.langchain.com/oss/python/langgraph/graph-api | the default is 10,007 super-steps | 页面未标日期，2026-12-22 打开；最新版 1.3.5（2026-12-18） | 6 |
| 45 | error_handler 可做补偿（saga） | https://docs.langchain.com/oss/python/langgraph/fault-tolerance | useful for compensation flows (Saga patterns) | 页面未标日期，2026-12-22 打开；最新版 1.3.5（2026-12-18） | 7 |
| 46 | 本地没有记录不等于外部没执行；补偿前先查对方状态 | https://docs.langchain.com/oss/python/langgraph/fault-tolerance | Treat missing local state as unknown, not as proof the effect did not happen. | 页面未标日期，2026-12-22 打开；最新版 1.3.5（2026-12-18） | 7 |
| 47 | SqliteSaver 表：checkpoints(thread_id, checkpoint_ns, checkpoint_id, parent_checkpoint_id, type, checkpoint BLOB, metadata BLOB) 和 writes(…task_id, idx, channel, value) | https://raw.githubusercontent.com/langchain-ai/langgraph/main/libs/checkpoint-sqlite/langgraph/checkpoint/sqlite/__init__.py | CREATE TABLE IF NOT EXISTS writes ( | main 88bcebd3ff（2026-12-19） | 9 |
| 48 | 坑：durability=exit + 并行工具调用时，已批准的调用被再问并执行两次，或待批丢失（open） | https://github.com/langchain-ai/langgraph/issues/9676 | an approved call is asked again and runs twice, or a pending approval disappears | 2026-11-12 创建，open | 2,3 |
| 49 | 坑：节点重试会重跑已完成的 @task（open） | https://github.com/langchain-ai/langgraph/issues/9749 | Node retry reruns a completed @task | 2026-11-19 创建，open | 2 |
| 50 | RunState 可序列化后存数据库或队列 | https://raw.githubusercontent.com/openai/openai-agents-python/main/docs/human_in_the_loop.md | `` `RunState` is designed to be durable. Use `state.to_json()` or `state.to_string()` to store pending work in a database or queue `` | 页面未标日期，2026-12-22 打开；最新版 v0.29.0（2026-12-21） | 2,3 |
| 51 | 批准只是允许执行，不保证只执行一次 | https://raw.githubusercontent.com/openai/openai-agents-python/main/docs/human_in_the_loop.md | Approval permits a tool call to execute; it does not guarantee exactly-once execution. | 页面未标日期，2026-12-22 打开 | 2,3 |
| 52 | 结果不确定时记为 unknown，不要自动重放 | https://raw.githubusercontent.com/openai/openai-agents-python/main/docs/human_in_the_loop.md | record it as unknown and avoid automatic replay | 页面未标日期，2026-12-22 打开 | 7 |
| 53 | 长时间待批时，连同状态存 agent 定义或 SDK 的版本标记 | https://raw.githubusercontent.com/openai/openai-agents-python/main/docs/human_in_the_loop.md | store a version marker for your agent definitions or SDK alongside the serialized state | 页面未标日期，2026-12-22 打开 | 4 |
| 54 | 默认 max_turns = 10 | https://raw.githubusercontent.com/openai/openai-agents-python/main/src/agents/run_config.py | DEFAULT_MAX_TURNS = 10 | main，2026-12-22 打开 | 6 |
| 55 | OpenAI 文档：用代码编排比让模型编排在速度、成本、表现上更可预测 | https://raw.githubusercontent.com/openai/openai-agents-python/main/docs/multi_agent.md | While orchestrating via LLM is powerful, orchestrating via code makes tasks more deterministic and predictable | 页面未标日期，2026-12-22 打开 | 1 |
| 56 | OpenAI 的可视化画图产品 Agent Builder 已下线，迁到 Agents SDK 代码（页面没写原因，不推断） | https://developers.openai.com/api/docs/guides/agent-builder/migrate-from-agent-builder.md | Agent Builder shut down on November 30, 2026. | 下线日 2026-11-30 | 1 |
| 57 | LangGraph 函数式 API（代码写流程）没有静态图可视化 | https://docs.langchain.com/oss/python/langgraph/functional-api | has no static graph visualization | 页面未标日期，2026-12-22 打开；最新版 1.3.5（2026-12-18） | 1 |
| 58 | LangGraph 文档建议新 agent 优先用 Graph API | https://docs.langchain.com/oss/python/langgraph/functional-api | Prefer the Graph API for building new agents. | 页面未标日期，2026-12-22 打开；最新版 1.3.5（2026-12-18） | 1 |
| 59 | Send：分支数量运行时才知道时动态扇出 | https://docs.langchain.com/oss/python/langgraph/graph-api | the number of items is only known at runtime | 页面未标日期，2026-12-22 打开；最新版 1.3.5（2026-12-18） | 1,5 |
| 60 | 要求同输入下发出同样顺序的 Workflow API 调用 | https://docs.temporal.io/workflow-definition | any time your Workflow code is executed it makes the same Workflow API calls in the same sequence, given the same input. | 页面未标日期，2026-12-22 打开 | 2 |
| 61 | 事件历史上限 51,200 条或 50 MB，10,240 条或 10 MB 起警告 | https://docs.temporal.io/workflow-execution/limits | Event History is limited to 51,200 Events or 50 MB and will warn you after 10,240 Events or 10 MB. | 页面未标日期，2026-12-22 打开 | 2,6 |
| 62 | Continue-As-New：带状态开一个新的执行 | https://docs.temporal.io/workflow-execution/continue-as-new | Continue-As-New allows you to checkpoint your Workflow's state and start a fresh Workflow. | 页面未标日期，2026-12-22 打开 | 4,6 |
| 63 | Pinned 的 workflow 保证在同一个部署版本上跑完 | https://docs.temporal.io/worker-versioning | A **Pinned** Workflow is guaranteed to complete on a single Worker Deployment Version. | 页面未标日期，2026-12-22 打开 | 4 |
| 64 | patching：改动只对新执行生效，不打扰进行中的 | https://docs.temporal.io/patching | It applies a code change to new Workflow Executions while avoiding disruptive changes to in-progress Workflow Executions. | 页面未标日期，2026-12-22 打开 | 4 |
| 65 | timer 持久化；等待不占 worker 资源 | https://docs.temporal.io/workflow-execution/timers-delays | Workers consume no additional resources while waiting for a Timer to fire | 页面未标日期，2026-12-22 打开 | 3 |
| 66 | signal 要自带幂等键并在 workflow 里去重 | https://docs.temporal.io/handling-messages | For Signals, you should use a custom idempotency key | 页面未标日期，2026-12-22 打开 | 3 |
| 67 | 父执行关闭时子执行默认被 Terminate（可选 Abandon / Request Cancel） | https://docs.temporal.io/parent-close-policy | **Terminate** (default): the Child Workflow Execution is forcefully Terminated. | 页面未标日期，2026-12-22 打开 | 5,7 |
| 68 | 信号可早于等待到达，会持久保存到被接收 | https://docs.restate.dev/develop/ts/external-events | A signal can arrive before or after the invocation starts waiting for it. Restate stores each resolution durably until the invocation receives it. | 页面未标日期，2026-12-22 打开 | 3 |
| 69 | 不可变部署：请求在同一版本上开始和结束 | https://docs.restate.dev/services/versioning | Restate then makes sure that requests start and end on the same version | 页面未标日期，2026-12-22 打开 | 4 |
| 70 | 长跑的 handler 会迫使你一直保留旧部署 | https://docs.restate.dev/services/versioning | Avoid long-running handlers (days or months) - otherwise you need to keep old deployments around until all invocations complete. | 页面未标日期，2026-12-22 打开 | 4 |
| 71 | 竞速组合子把完成顺序记日志，保证重放确定 | https://docs.restate.dev/develop/ts/concurrent-tasks | log the order of completion, ensuring deterministic behavior during replays. | 页面未标日期，2026-12-22 打开 | 2,3 |
| 72 | saga：每步登记补偿，catch 里倒序执行 | https://docs.restate.dev/guides/sagas | In catch block, run compensations in reverse order and rethrow | 页面未标日期，2026-12-22 打开 | 7 |
| 73 | 系统库支持 Postgres 或 SQLite，生产推荐 Postgres | https://docs.dbos.dev/python/reference/configuration | This may be either Postgres or SQLite, though Postgres is recommended for production. | 页面未标日期，2026-12-22 打开；dbos-transact-py 3.9.0（2026-12-18） | 9 |
| 74 | workflow 函数必须确定性 | https://docs.dbos.dev/python/tutorials/workflow-tutorial | it should invoke the same steps with the same inputs in the same order | 页面未标日期，2026-12-22 打开；dbos-transact-py 3.9.0（2026-12-18） | 2 |
| 75 | 步骤至少执行一次，完成后不再重跑 | https://docs.dbos.dev/python/tutorials/workflow-tutorial | Steps are tried _at least once_ but are never re-executed after they complete. | 页面未标日期，2026-12-22 打开；dbos-transact-py 3.9.0（2026-12-18） | 2 |
| 76 | 挂起的 workflow 退出执行、不占内存线程队列（但默认关，见下一条） | https://docs.dbos.dev/python/tutorials/workflow-tutorial | `` A suspended workflow's execution exits and its status becomes `SUSPENDED`, so it uses no memory, threads, or queue capacity. `` | 页面未标日期，2026-12-22 打开；dbos-transact-py 3.9.0（2026-12-18） | 3 |
| 77 | 消息持久化；先到的消息 recv 时立即返回 | https://docs.dbos.dev/python/tutorials/workflow-communication | `` If a message is already waiting, `recv` returns it immediately. `` | 页面未标日期，2026-12-22 打开；dbos-transact-py 3.9.0（2026-12-18） | 3 |
| 78 | 恢复时只接管版本匹配的 workflow | https://docs.dbos.dev/python/tutorials/upgrading-workflows | it only recovers workflows whose version matches the current application version. | 页面未标日期，2026-12-22 打开；dbos-transact-py 3.9.0（2026-12-18） | 4 |
| 79 | rewind：丢弃某步起的记录、清输出、重新排队 | https://docs.dbos.dev/python/tutorials/workflow-management | DBOS discards the workflow's recorded steps from the selected step onward, clears its output, and re-enqueues it. | 页面未标日期，2026-12-22 打开；dbos-transact-py 3.9.0（2026-12-18） | 5 |
| 80 | operation_outputs 主键 (workflow_uuid, function_id)，另有 workflow_status、notifications、workflow_events 表 | https://raw.githubusercontent.com/dbos-inc/dbos-transact-py/main/dbos/_migration.py | PRIMARY KEY (workflow_uuid, function_id) | main 92efdb3172（2026-12-21） | 9 |
| 81 | DBOS 状态枚举：PENDING/SUCCESS/ERROR/MAX_RECOVERY_ATTEMPTS_EXCEEDED/CANCELLED/ENQUEUED/DELAYED/SUSPENDED | https://raw.githubusercontent.com/dbos-inc/dbos-transact-py/main/dbos/_sys_db.py | MAX_RECOVERY_ATTEMPTS_EXCEEDED = "MAX_RECOVERY_ATTEMPTS_EXCEEDED" | main，2026-12-22 打开 | 9 |
| 82 | 坑：SQLite 驱动到认领 UPDATE 才开事务，计数在 autocommit 里，并发上限被突破（已修） | https://github.com/dbos-inc/dbos-transact-py/issues/940 | driver opens the transaction only at the claim UPDATE, so the count runs in autocommit. | 2026-11-07 创建，11-09 关 | 9 |
| 83 | 坑：两个进程同时做首次迁移，报 table already exists（已修） | https://github.com/dbos-inc/dbos-transact-py/issues/922 | table already exists | 2026-10-26 创建，10-27 关 | 9 |
| 84 | DBOS 的挂起功能属于 Enterprise Extensions 包 | https://docs.dbos.dev/python/tutorials/workflow-tutorial | Suspending workflows is part of the DBOS Enterprise Extensions | 页面未标日期，2026-12-22 打开；dbos-transact-py 3.9.0（2026-12-18） | 3 |
| 85 | Inngest：waitForEvent 只看开始监听之后的事件，早到的不会唤醒 | https://www.inngest.com/docs-markdown/durable-execution/primitives/step-waitforevent | A matching event sent earlier will not resume this wait. | 页面未标日期，2026-12-22 打开 | 3 |
| 86 | 等待期间不占函数进程 | https://www.inngest.com/docs-markdown/durable-execution/primitives/step-waitforevent | without keeping your function process running while it waits. | 页面未标日期，2026-12-22 打开 | 3 |
| 87 | 恢复时用当前代码，按步骤 ID 复用结果 | https://www.inngest.com/docs-markdown/guides-and-advanced/versioning | When a run resumes, Inngest uses the current code and reuses results from completed steps whose IDs still match. | 页面未标日期，2026-12-22 打开 | 4 |
| 88 | 每函数最多 1,000 步 | https://www.inngest.com/docs-markdown/durable-execution/limits | 1,000 steps | 页面未标日期，2026-12-22 打开 | 6 |
| 89 | 单机 inngest start：队列和运行状态用内嵌 Redis 兼容库，持久化在 SQLite | https://www.inngest.com/docs-markdown/self-host-inngest | `` SQLite at `./.inngest/main.db` for persistence `` | 页面未标日期，2026-12-22 打开 | 9 |
| 90 | 事件可在 waitForEvent 之前发，会缓存到该步 | https://developers.cloudflare.com/workflows/build/events-and-parameters/ | `` The event will be buffered and delivered when the Workflow reaches the `waitForEvent` step with the matching `type`. `` | 页面未标日期，2026-12-22 打开 | 3 |
| 91 | waitForEvent 超时默认抛错、实例失败 | https://developers.cloudflare.com/workflows/build/events-and-parameters/ | the Workflow will throw an error and the instance will fail | 页面未标日期，2026-12-22 打开 | 3,7 |
| 92 | 步骤名就是缓存键 | https://developers.cloudflare.com/workflows/build/rules-of-workflows/ | Step names act as the "cache key" in your Workflow. | 页面未标日期，2026-12-22 打开 | 2 |
| 93 | waiting 状态的实例不占并发额度 | https://developers.cloudflare.com/workflows/reference/limits/ | do **not** count towards concurrency limits | 页面未标日期，2026-12-22 打开 | 3 |
| 94 | 从某步重启：之前步骤用缓存，该步及之后重跑 | https://developers.cloudflare.com/workflows/build/workers-api/ | the cached results of every earlier step are reused, while the target step and any steps that follow it run again | 页面未标日期，2026-12-22 打开 | 5 |
| 95 | rollback：给成功的步骤登记补偿，之后失败按步骤启动顺序的倒序执行 | https://developers.cloudflare.com/workflows/build/workers-api/ | registered rollbacks run in reverse step-start order | 页面未标日期，2026-12-22 打开 | 7 |
| 96 | Google ADK：图适合静态流程；复杂循环分支时图可能难维护 | https://adk.dev/graphs/dynamic/ | a graph-based approach may not suit your needs, or may become too unwieldy to manage. | 页面未标日期，2026-12-22 打开 | 1 |
| 97 | ADK 动态工作流恢复时跳过已成功子节点 | https://adk.dev/graphs/dynamic/ | Successful sub-nodes are automatically skipped when resuming the workflow | 页面未标日期，2026-12-22 打开 | 2 |
| 98 | pi-durable：task 是每步存 checkpoint 的持久状态机 | https://raw.githubusercontent.com/earendil-works/pi/main/packages/durable/README.md | a durable state machine that saves a checkpoint at every step | 页面未标日期；仓库 main 0e3a2b51a1（2026-12-22），包版本 1.11.0（2026-12-21） | 2,9 |
| 99 | effect sandwich：先提交意图，再做外部操作，再提交结果 | https://raw.githubusercontent.com/earendil-works/pi/main/packages/durable/docs/spec.md | commit intent phase | 页面未标日期；仓库 main 0e3a2b51a1（2026-12-22），包版本 1.11.0（2026-12-21） | 2 |
| 100 | 工具只有声明 replay: "safe" 才在崩溃后重跑，否则给模型一个 interrupted 错误 | https://raw.githubusercontent.com/earendil-works/pi/main/packages/durable/README.md | `` the tool reruns on reopen only when it is declared `replay: "safe"` `` | 页面未标日期；仓库 main 0e3a2b51a1（2026-12-22），包版本 1.11.0（2026-12-21） | 2,7 |
| 101 | 早到的信号保留，睡下时立刻醒；一个 key 只用一次 | https://raw.githubusercontent.com/earendil-works/pi/main/packages/durable/README.md | a value that arrives before the task sleeps on its key is kept, and the sleep wakes at once. | 页面未标日期；仓库 main 0e3a2b51a1（2026-12-22），包版本 1.11.0（2026-12-21） | 3 |
| 102 | 信号回执区分 delivered/duplicate/closed，closed 含“截止时间先到” | https://raw.githubusercontent.com/earendil-works/pi/main/packages/durable/README.md | or the deadline came first | 页面未标日期；仓库 main 0e3a2b51a1（2026-12-22），包版本 1.11.0（2026-12-21） | 3 |
| 103 | 运行时不校验信号发送者，要宿主自己认证 | https://raw.githubusercontent.com/earendil-works/pi/main/packages/durable/README.md | Nothing checks who sends a signal | 页面未标日期；仓库 main 0e3a2b51a1（2026-12-22），包版本 1.11.0（2026-12-21） | 3 |
| 104 | 缺定义或迁不了的任务不迁移不结束，保持阻塞 | https://raw.githubusercontent.com/earendil-works/pi/main/packages/durable/docs/spec.md | It never migrates or terminalizes a task because its definition is missing or unmigratable. | 页面未标日期；仓库 main 0e3a2b51a1（2026-12-22），包版本 1.11.0（2026-12-21） | 4 |
| 105 | 中止自底向上，每个任务撤销自己的效果 | https://raw.githubusercontent.com/earendil-works/pi/main/packages/durable/README.md | abort runs bottom-up | 页面未标日期；仓库 main 0e3a2b51a1（2026-12-22），包版本 1.11.0（2026-12-21） | 5,7 |
| 106 | SQLite 表：tasks(status 初版为 pending/running/waiting/completing/terminal，第 2 版迁移加 sleeping)、entries、submissions(request_id)、documents 等 | https://raw.githubusercontent.com/earendil-works/pi/main/packages/durable/src/storage/sqlite/migrations.ts | CHECK (status IN ('pending', 'running', 'waiting', 'completing', 'terminal')) | 页面未标日期；仓库 main 0e3a2b51a1（2026-12-22），包版本 1.11.0（2026-12-21） | 9 |
| 107 | WAL + synchronous=NORMAL：进程崩溃不丢，断电或宿主故障可能丢最新提交 | https://raw.githubusercontent.com/earendil-works/pi/main/packages/durable/README.md | commits survive process crashes; the newest may be lost on power or host failure. | 页面未标日期；仓库 main 0e3a2b51a1（2026-12-22），包版本 1.11.0（2026-12-21） | 9 |
| 108 | 一个存储同一时间只允许一个进程写 | https://raw.githubusercontent.com/earendil-works/pi/main/packages/durable/README.md | there is no cross-process locking | 页面未标日期；仓库 main 0e3a2b51a1（2026-12-22），包版本 1.11.0（2026-12-21） | 9 |
| 109 | pi-durable 仍是实验性质 | https://earendil.com/posts/pi-durable/ | Pi Durable is experimental, and the API might still change. | 2026-10-01 | 9 |
| 110 | 另一条路：dquickts（带堆快照的 QuickJS 分支，有 Rust 绑定）可把运行中的脚本整个序列化；快照只能在同一引擎构建上加载 | https://github.com/earendil-works/dquickts | A snapshot only loads into the same engine build | 仓库 pushed 2026-10-30 | 2 |

## 二、每个问题的答案（[n] 是事实表编号）

### 1. 声明式图 还是 脚本
**各家怎么选**
- 脚本/代码派：Claude Code 和 Claude Managed Agents 都让模型写程序来编排 [1][29]；好处是循环、分支、中间结果都在代码里，不占模型上下文 [2]。OpenAI 文档也说代码编排比让模型临场编排更可预测 [55]（这句比的是“代码 对 LLM 决定”，不是“脚本 对 图”）。
- 图派：LangGraph 的 Graph API（注意：它的图也是用代码搭的，不是存成数据的），并建议新 agent 优先用它 [58]；动态扇出用 Send [59]。
- ADK 说图适合静态流程，复杂循环分支时图可能难维护 [96]。
- OpenAI 的可视化画图产品已下线 [56]。页面没给原因，不能当作“图路线失败”的证据。

**代价和对两个目标的影响**
- 让模型自己写：脚本路线已经上线在用 [1][29]。图路线让模型输出 JSON 图，这一点我没找到同等规模的官方案例，属于拿不准。
- 让人能看懂能改：脚本可以读原文 [3]，但改一处会让“第一个变了的调用”之后全部重跑 [5]；代码写的流程没有静态图 [57]。图能直接画、能按节点 diff（这是我的推断，不是引用）。

### 2. 恢复语义
| 做法 | 谁 | 要求什么 |
|---|---|---|
| 重放整段代码 + 按顺序匹配缓存 | Temporal [60]、DBOS [74]、Claude Code [5][4]、LangGraph 中断/函数式 [37] | 确定性；时间和随机数要走受控入口；副作用进 step/activity |
| 按步骤名/ID 缓存 | Cloudflare [92]、Inngest [87]、ADK [97] | 名字稳定且唯一 |
| 状态快照 | LangGraph super-step [38]、OpenAI RunState [50]、pi-durable [98]、dquickts 堆快照 [110] | 状态可序列化；快照和引擎/版本绑定 |

**幂等**：三种都不能保证外部副作用只做一次。DBOS 的步骤是“至少一次” [75]；OpenAI 明说批准不等于只执行一次 [51]；Claude Managed Agents 要求工具可重复调用 [31]；LangGraph 中断恢复会整个节点重跑 [39]。pi-durable 的办法最清楚：先提交意图，再做操作，再提交结果 [99]，工具只有声明可安全重放才自动重跑 [100]。

**别人踩过的坑**
- 脚本确定性护栏有漏洞 [23]。
- 没改任何东西，第二次恢复仍重跑已完成 agent [22]；更新日志修过重复跑两份 [19]、日志丢失时全部重跑 [20]。
- LangGraph：exit 模式中途崩溃无法恢复 [43]，并行工具 + 人工批准会重复执行或丢批准 [48]；节点重试重跑已完成 task [49]。
- 另外官方博客只笼统说进度会保存 [18]，细节以文档和 issue 为准。

### 3. 等时间、等事件、等人
- **事件先到**：Restate 持久保存到被接收 [68]；Cloudflare 缓存到对应步骤 [90]；DBOS recv 立即返回 [77]；pi-durable 保留并立刻唤醒 [101]。**反例** Inngest：早到的事件不会唤醒 [85]。
- **超时和事件同时到**：我没找到哪家官方文档专门讲“同时”。pi-durable 的回执里，截止时间先到就回 closed [102]，即“先提交者赢”。Restate 用日志记录完成顺序 [71]。超时默认行为也要选：Cloudflare 默认抛错让实例失败 [91]。
- **不占资源**：Temporal [65]、Inngest [86]、Cloudflare [93]、DBOS（挂起是企业版功能，开源默认让等待中的 workflow 留在内存）[76][84]。
- **等人**：LangGraph 无限期等 [40]，恢复后要重读外部状态 [41]；Claude Code workflow 运行中不接受用户输入 [6]。
- **安全**：signal 要幂等键去重 [66]；运行时不替你认证发送者 [103]。

### 4. 改版本，跑着的旧版本怎么办
- 钉住旧版：Temporal Pinned [63]；Restate 不可变部署 [69]（代价：长任务逼你一直留旧部署 [70]）；DBOS 只恢复版本匹配的 [78]。
- 打补丁分支：Temporal patching [64]。
- 用最新代码：LangGraph [34]、Inngest [87]。坑：改名/删节点后恢复失败 [35]；按位置匹配会错配 [37]。
- 其他手段：Continue-As-New 带状态开新执行 [62]；把版本号和状态一起存 [53]；缺定义就停在原地不乱迁 [104]。

### 5. 运行中加任务、改任务、作废下游
- LangGraph：可增删节点和边 [36]，但不能动正停着的节点名 [35]。
- DBOS：rewind 丢掉某步起的记录重跑 [79]。Cloudflare：从某步重启，之后全部重跑 [94]。
- Claude Code：改脚本后重启，从第一个变化处起全部重跑 [5]；运行中不接受输入 [6]。
- agent teams：任务表可带依赖、自动解锁 [14]，但状态靠队员自己标，会滞后 [15]。
- Temporal 父子：父关闭时子默认终止 [67]；pi-durable 中止自底向上 [105]。
- **没查到**：哪家把“按依赖关系只作废受影响的下游”做成现成功能。上面的 rewind/restart 都是按“步骤顺序之后”重跑。

### 6. 保证循环停得下来
- 次数：Claude Code 1,000 次 agent() [7]；Managed Agents 1,000 agent 及寿命上限 [32]；LangGraph 默认 10,007 [44]（很松）；OpenAI max_turns 10 [54]；Inngest 1,000 步 [88]；Temporal 事件历史上限 [61]。
- 花费：Claude Code 的大规模提示只是警告 [8]。实际出过 59 个顶级模型 agent 烧 1.27 亿 token 的报告 [27]。
- 没进展：Claude Code 示例靠提示词 [9]；/goal 有独立评判，并在连续几轮不用工具时停 [16]；Stop hook 8 次上限 [17]；define_outcome 默认 3 轮、最多 20 [33]。
- 坑：工具不返回时 agent 永远 running，上面这些次数上限都管不到 [24]。必须有墙钟超时。

### 7. 子任务失败、部分成功、补偿
- 表达方式：Claude Code 用 null [10]，坑是分不清原因、半改的文件留着 [25]。
- 部分成功：LangGraph 保留同一步里已成功节点的写入 [42]。
- “完成”不等于“成功”：Managed Agents 官方承认 [30]；Claude Code 有同类报告 [26]。
- 补偿：Restate 倒序补偿 [72]；Cloudflare 按步骤启动倒序 [95]；LangGraph error_handler [45]。前提是先分清“没做”和“不知道做没做” [46][52]。

### 8. 每一步换模型
- Claude Code：脚本里按阶段指定模型 [11]，解析顺序 [12]；Agent 工具可传 effort [13]。**workflow 的 agent() 的 effort 选项在官方文档里没查到**，只有用户 issue 提到 [28]。
- 坑：没指定就继承主模型，扇出时很贵 [27]；记录里不记实际用的模型 [28]；降级状态曾扩散到整个 workflow [21]。

### 9. 单机只用 SQLite
可当参考的真实结构：
1. **DBOS** [80][81]：`workflow_status`（状态机）+ `operation_outputs(workflow_uuid, function_id, output, error)`（步骤结果）+ `notifications`（消息收件箱）+ `workflow_events`。支持 SQLite，但生产推荐 Postgres [73]。
2. **pi-durable** [106]：`conversations / entries / tasks / submissions / documents`；task 状态机 pending → running → waiting|sleeping → completing → terminal；单进程写 [108]；仍是实验性 [109]。
3. **LangGraph SqliteSaver** [47]：`checkpoints`（带 parent_checkpoint_id，可分叉）+ `writes`（每个任务的写入）。
4. Inngest 单机版也用 SQLite 做持久化，但队列和运行状态走内嵌 Redis 兼容库 [89]。

**坑**：SQLite 驱动默认事务开得晚，“先读后写”会读在事务外 [82]；两个进程同时首次迁移会撞 [83]；WAL + NORMAL 断电可能丢最新提交 [107]。

## 三、给我们的建议

前提（我的假设）：单用户、本机、一个常驻运行器进程是唯一写者；内核保持纯函数。下面的默认数值都是起点值，需要实测。

**A1 用“数据图”做唯一的工作流定义，不内嵌脚本引擎。**
- 选什么：节点 + 边 + 显式的 loop 节点和 map 节点，JSON 表达；模型通过工具提交图或图补丁；分支条件只认节点的结构化输出里的枚举标签或布尔值，不做表达式语言。
- 为什么：需求明确是“运行中改图”；图补丁天然可记日志、可审批、可画出来；内核纯函数直接读图做决定。
- 没选脚本：要在 Rust 里嵌 JS 引擎，自己做确定性护栏（有漏洞案例），缓存按调用顺序匹配，中途改脚本会大面积重跑。没选堆快照：快照绑死引擎构建。没选“两套都支持”：两套恢复语义，过度工程。
- 代价：复杂控制流不如脚本顺手，靠 map、loop、“节点返回图补丁”补。
- 依据：[5][23][57][96][110]。**拿不准**：模型写 JSON 图的质量没有查到对比数据，先做一个小实验（同一批任务看一次通过率）。

**A2 恢复 = 折叠事件日志，不重放任何用户代码。**
- 选什么：节点结果按 (run_id, node_id, generation, round) 存；重启时纯函数从日志折出状态，已有结果的不再跑。
- 为什么：不需要确定性要求，也不会因为顺序变化错配。
- 没选代码重放（Temporal/DBOS 式）：它的前提是确定性代码，我们没有用户代码要重放。没选只存最新快照：丢历史，改图、作废时说不清。
- 依据：[60][37][5][80]。

**A3 有外部副作用的步骤按“意图 → 执行 → 结果”记。**
- 选什么：执行前先落意图和幂等键（run/node/generation/round，不含重试次数）；重启发现只有意图 → 工具声明可重放才重跑，否则记 unknown，先查对方状态，查不了就问人。
- 为什么：任何一家都不保证只做一次。
- 没选“一律重跑”：会重复发消息/付款。没选“一律问人”：只读工具也打断，过度防御。
- 依据：[99][100][51][52][46]。

**A4 等待做成日志里的一条记录，外加持久收件箱。**
- 选什么：wait{key, deadline, on_timeout}；事件先写进收件箱（可早到），按事件 id 去重，一个事件只消费一次；事件和超时由唯一写者串行追加，先写入的赢，后到的回 closed；超时走 on_timeout 边，不默认让整个 run 失败；等待期间不留进程/线程；本地 API 和消息渠道要认证发送者；批准绑定到具体的节点 generation 和参数。
- 为什么：早到不丢；单写者让竞态自然消失。
- 没选 Inngest 式“只收监听后的事件”：人回复快时会丢。没选在工具调用里阻塞等：占资源且重启就丢。
- 依据：[68][90][101][102][85][103][66][41]。

**A5 版本：run 启动时把图整份复制进自己的日志。**
- 选什么：模板改了只影响新 run；在跑的 run 只能被针对它的补丁修改。事件带 schema 版本，运行器读到不认识的版本就停住并报告，不猜。
- 为什么：这是最小的“钉版本”，不用多版本部署。
- 没选 LangGraph 式“恢复时用最新定义”：改名就坏。没选 patch 分支/蓝绿：是为多机代码部署设计的。
- 依据：[63][69][34][35][104][53]。注意：运行器二进制升级后节点类型语义变化，仍需靠 schema/节点版本号拦住。

**A6 运行中改图 = 追加一条补丁事件。**
- 选什么：补丁带 base_revision（不符就拒绝）；操作只有 加节点/加边、改未开始节点、取消、作废(node)。作废 = 该节点和图上可达下游 generation+1，旧结果保留在日志；正在跑的下游自底向上取消；已经发生的外部操作列出来给人看，不自动撤销。校验：非 loop 处不许成环；补丁不能扩大 run 已授予的工具权限和预算。
- 为什么：可审计、可回看，模型和人走同一个入口。
- 没选原地改状态表：没有历史。没选“某步之后全部重跑”（DBOS rewind、Cloudflare restart）：并行分支里无关节点也会重花钱。
- 依据：[79][94][36][105]。“按依赖作废”没查到现成做法，是我的设计，需重点测。

**A7 停机保证放在运行器里，派发节点前强制检查。**
- 选什么：loop 节点必须写 max_rounds（起点 3）；run 级 max 节点启动次数（起点 1,000）、token/费用上限、总寿命；每个节点墙钟超时（含工具调用）；连续 2 轮产出指纹相同或没有工具调用 → 停并交给人；进程崩溃重启次数上限。到上限是“暂停等人加额度”，不是直接丢掉成果。
- 为什么：提示词和警告拦不住。
- 没选只靠提示词写“无进展就停”、没选只警告。没选复杂的语义进展评分：先用便宜的确定性信号，需要时加一个独立评判节点。
- 依据：[7][8][27][24][16][33][32][9]。指纹相同这条对模型输出可能很少触发，**拿不准**。

**A8 节点结果是带类型的枚举，run 状态从节点推出。**
- 选什么：succeeded / failed{原因} / timed_out / cancelled / unknown / skipped；汇合策略 all / any / settled；必需节点没成功，run 不能是 succeeded。补偿就用普通的失败边接补偿节点。
- 为什么：null 和笼统的 completed 都坑过人。
- 没选自动 saga 引擎：图本身能表达倒序补偿，且 LLM 任务的副作用多数要人判断。**拿不准**：如果以后编程工厂里有大量可机械回滚的操作，再加节点级 undo。
- 依据：[25][30][26][95][72][46]。

**A9 模型写在节点上，实际用了什么写进日志。**
- 选什么：节点字段 model、effort、fallback[]（可空）；解析顺序 节点 > agent 定义 > run 默认 > 全局默认；每次调用记解析后的模型、effort、是否降级；降级只管这一次调用，下一次先试原模型；继承强模型做大扇出时受 A7 费用上限约束。
- 没选“只能在 agent 定义上配”：做不到每步换。没选自动按难度选模型：没有依据，先不做。
- 依据：[11][12][13][28][21][27]。

**A10 存储：继续用现有的追加日志当唯一事实，暂不为工作流另立 SQLite 事实库。**
- 选什么：每个 workflow run 一份 JSONL（走同一个 Store 接口）；一条“提交”写一行，启动时截掉残缺尾行；意图和结果、批准这类记录 fsync。子 agent 是独立会话，run 日志只记会话 id 和 attempt id，重启时对账。等跨 run 查询变慢（网页控制台、大量定时任务）再加一个可删可重建的 SQLite 索引。
- 为什么：单写者下，日志的追加顺序就是事务顺序；两个事实源要处理双写不一致。
- 没选现在就上 SQLite 事实库：查询和跨对象事务更强，但和现有会话日志形成双写。何时改选：需要多写进程，或一次提交必须同时改多个 run。
- 如果仍选 SQLite：表 run、node_instance(run_id,node_id,generation,round,status,result) 主键前四列、wait(deadline)、inbox(UNIQUE(event_id))、patch(revision)；WAL；先读后写一律 BEGIN IMMEDIATE；迁移加锁；批准和副作用记录用 synchronous=FULL（FULL 这条是我的推断，没引用来源）。
- 依据：[108][82][83][107][106]。**拿不准**：单写者 + JSONL 是否够用，取决于控制台的查询需求。

## 四、没查到 / 没验证
- Claude Code 官方文档里 workflow agent() 的 effort 选项。
- Cloudflare 重新部署后，在跑实例用哪版代码。
- Temporal 对“timer 和 signal 同时到”的明确规则。
- 按依赖关系只作废下游的现成实现；把图当作每个 run 可改数据并让模型生成的成熟产品。
- Claude Code 文档和更新日志条目的发布日期。
- OpenAI 关闭 Agent Builder 的原因。
- GitHub issue 是用户报告，我没有复现；open/closed 状态是 2026-12-22 看到的。
