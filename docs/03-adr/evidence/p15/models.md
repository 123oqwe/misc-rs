# models：模型接入、选择、降级、运行中换模型

核对日期 2026-12-22。引文逐字摘自实际打开的页面或源码；核对时忽略了 Markdown 的加粗、反引号、链接标记和换行。
方括号数字是事实表编号。"拿不准"的建议已单独标出。

## 一、事实表

| 编号 | 事实 | 网址 | 原话引文 | 日期或版本 | 问题 |
|---|---|---|---|---|---|
| 1 | Anthropic：thinking 块和它之前的 system、tools、全部消息绑定，改了任何一个就可能 400 | https://platform.claude.com/docs/en/build-with-claude/preserved-thinking | If any of them changes, the block fails the prefix check, and the request can get a 400 error. So only add to a conversation | 页面未标日期，2026-12-22 打开 | Q1/Q4 |
| 2 | Anthropic：换模型：照发整段历史，不要自己删 thinking，也不要每个模型存一份历史 | https://platform.claude.com/docs/en/build-with-claude/preserved-thinking | Change the model ID and keep sending the whole conversation. Don’t remove thinking, and don’t keep a separate history for each model. | 页面未标日期，2026-12-22 打开 | Q4 |
| 3 | Anthropic：目标模型读不了的 thinking 块，API 只是丢掉、不收费、不报错 | https://platform.claude.com/docs/en/build-with-claude/preserved-thinking | A thinking block that the new model or account can’t use never causes an error. The API drops it for that request and doesn’t bill it, and Claude answers without that reasoning. | 页面未标日期，2026-12-22 打开 | Q4 |
| 4 | Anthropic：别家模型产生的一轮，按 text 和 tool_use 追加到末尾即可 | https://platform.claude.com/docs/en/build-with-claude/preserved-thinking | A turn from another provider’s model goes at the end, as `text` and `tool_use` content. Claude’s earlier thinking stays valid. | 页面未标日期，2026-12-22 打开 | Q4 |
| 5 | Anthropic：官方给的三个习惯：原样回传、system 和 tools 一个会话只构造一次、更新只往末尾追加 | https://platform.claude.com/docs/en/build-with-claude/preserved-thinking/prefix-checks | Build `system` and `tools` once for each conversation, and send that copy every time. | 页面未标日期，2026-12-22 打开 | Q1/Q4 |
| 6 | Anthropic：前缀检查只看内容，不看会话或用户，所以分叉会话仍能通过 | https://platform.claude.com/docs/en/build-with-claude/preserved-thinking/prefix-checks | The prefix check looks only at content, not at sessions, IDs, or users. The same content in a new request or a fork passes it. | 页面未标日期，2026-12-22 打开 | Q4 |
| 7 | Anthropic：signature 里是加密的完整思考 | https://platform.claude.com/docs/en/build-with-claude/thinking/reference/blocks | `signature` holds the full thinking, encrypted. | 页面未标日期，2026-12-22 打开 | Q1 |
| 8 | Anthropic：只保留 type=thinking 的代码会悄悄丢掉 redacted_thinking，这一轮就坏了 | https://platform.claude.com/docs/en/build-with-claude/thinking/reference/blocks | Code that keeps only blocks of type `thinking` drops these with no warning, which breaks the turn. | 页面未标日期，2026-12-22 打开 | Q1 |
| 9 | Anthropic：每个模型有自己的缓存，换模型重试等于重写缓存 | https://platform.claude.com/docs/en/build-with-claude/fallback-credit | Each model has its own prompt cache. A retry on another model writes the conversation to that model’s cache, and writes cost more than reads. | 页面未标日期，2026-12-22 打开 | Q4 |
| 10 | Anthropic：官方算例：10 万缓存 token、备用模型输入价 $5/MTok，重新缓存 $0.625，带 fallback credit 是 $0.05 | https://platform.claude.com/docs/en/build-with-claude/fallback-credit | Caching them again costs $0.625 USD without the token and $0.05 USD with it. | 页面未标日期，2026-12-22 打开 | Q4 |
| 11 | Anthropic：写缓存 5 分钟档是输入价 1.25 倍（1 小时档 2 倍）；读缓存按模型是 0.1、0.05 或 0.025 倍 | https://platform.claude.com/docs/en/build-with-claude/prompt-caching | Cache write tokens with a 5-minute TTL are 1.25 times the base input tokens price. | 页面未标日期，2026-12-22 打开 | Q4 |
| 12 | Anthropic：缓存层级是 tools → system → messages | https://platform.claude.com/docs/en/build-with-claude/prompt-caching | the cache follows the hierarchy: `tools` → `system` → `messages`. | 页面未标日期，2026-12-22 打开 | Q4 |
| 13 | Anthropic：usage 里三个输入字段要相加才是总输入 | https://platform.claude.com/docs/en/build-with-claude/prompt-caching | total_input_tokens = cache_read_input_tokens + cache_creation_input_tokens + input_tokens | 页面未标日期，2026-12-22 打开 | Q1 |
| 14 | Anthropic：默认可并行调多个工具 | https://platform.claude.com/docs/en/agents-and-tools/tool-use/parallel-tool-use | By default, Claude may call multiple tools in a single response. | 页面未标日期，2026-12-22 打开 | Q1 |
| 15 | Anthropic：每个 tool_use 要有一个 tool_result，全放在下一条 user 消息里且排在文字前 | https://platform.claude.com/docs/en/agents-and-tools/tool-use/parallel-tool-use | all together in the next user message | 页面未标日期，2026-12-22 打开 | Q1 |
| 16 | Anthropic：页面列出的最新几代模型（Fable 5.2/5.1、Opus 5.6/5.5、Sonnet 5.6/5.5 等）强制 tool_choice any/tool 直接返回 400 | https://platform.claude.com/docs/en/agents-and-tools/tool-use/define-tools | return a 400 error for both types regardless of thinking settings | 页面未标日期，2026-12-22 打开 | Q1 |
| 17 | Anthropic：较新的模型（later models 页）结构化输出可能以 stop_reason schema_enforcement_failed 收场 | https://platform.claude.com/docs/en/build-with-claude/structured-outputs/later-models | Output might never match: | 页面未标日期，2026-12-22 打开 | Q1 |
| 18 | Anthropic：带 preserved thinking 的模型拒绝旧写法 thinking: {type: enabled} | https://platform.claude.com/docs/en/build-with-claude/preserved-thinking | Models with preserved thinking reject `thinking: {"type": "enabled"}` with a 400 error. | 页面未标日期，2026-12-22 打开 | Q1 |
| 19 | Anthropic：官方 SDK 默认重试的状态码 | https://platform.claude.com/docs/en/api/errors | Otherwise, the SDK retries connection errors, timeouts, and the statuses 408, 409, 429, and 500 and above. | 页面未标日期，2026-12-22 打开 | Q3 |
| 20 | Anthropic：SDK 不重试流里的错误 | https://platform.claude.com/docs/en/api/errors | The SDK doesn’t retry an error in a stream. | 页面未标日期，2026-12-22 打开 | Q3 |
| 21 | Anthropic：拒答是 HTTP 200，错误处理和自动重试抓不到 | https://platform.claude.com/docs/en/build-with-claude/refusals-and-fallback | The HTTP status is still 200, so error handlers and automatic retries don’t catch it. | 页面未标日期，2026-12-22 打开 | Q3 |
| 22 | Anthropic：服务端 fallback 只对安全分类器拒答生效，限流、过载、5xx 不会换模型 | https://platform.claude.com/docs/en/build-with-claude/refusals-and-fallback/server-side-fallback | A rate limit, an overload, or a server error on the first model comes back as usual, with no fallback. | 页面未标日期，2026-12-22 打开 | Q3 |
| 23 | Anthropic：限额按组织（可再按 workspace 设），分 RPM、ITPM、OTPM | https://platform.claude.com/docs/en/api/rate-limits | The API enforces service-configured limits at the organization level | 页面未标日期，2026-12-22 打开 | Q7 |
| 24 | Anthropic：有 retry-after 就照着等 | https://platform.claude.com/docs/en/api/rate-limits | When the response has a `retry-after` header, wait that many seconds before retrying. | 页面未标日期，2026-12-22 打开 | Q7 |
| 25 | Anthropic：缓存命中的 token 不计入 ITPM（表里写 Do NOT count toward ITPM） | https://platform.claude.com/docs/en/api/rate-limits | Do NOT count toward ITPM | 页面未标日期，2026-12-22 打开 | Q7 |
| 26 | Anthropic：另有 ramp limit 限制用量增长速度，定时和批量任务要低速起步、摊开发 | https://platform.claude.com/docs/en/api/rate-limits | Start scheduled or bulk jobs at a low rate and spread requests evenly, rather than sending everything at once. | 页面未标日期，2026-12-22 打开 | Q7 |
| 27 | Anthropic：service tier 已是旧功能，Priority Tier 不再出售 | https://platform.claude.com/docs/en/api/service-tiers | Priority Tier capacity commitments are no longer available for purchase. | 页面未标日期，2026-12-22 打开 | Q7 |
| 28 | Anthropic：批处理半价，多数 1 小时内完成，24 小时过期 | https://platform.claude.com/docs/en/build-with-claude/batch-processing | most batches finishing in less than 1 hour while reducing costs by 50 percent | 页面未标日期，2026-12-22 打开 | Q4/Q7 |
| 29 | Anthropic：批处理数据最多保存 29 天 | https://platform.claude.com/docs/en/build-with-claude/batch-processing | stores request and response data for up to 29 days after batch creation | 页面未标日期，2026-12-22 打开 | Q9 |
| 30 | Anthropic：保留的数据未经明确许可不用于训练 | https://platform.claude.com/docs/en/manage-claude/api-and-data-retention | Retained data is never used for model training without your express permission. | 页面未标日期，2026-12-22 打开 | Q9 |
| 31 | Anthropic：默认不保留对话内容，例外是 Covered Models（要求 30 天保留） | https://platform.claude.com/docs/en/manage-claude/api-and-data-retention | The exception is Covered Models, which require 30-day retention | 页面未标日期，2026-12-22 打开 | Q9 |
| 32 | Anthropic：比模型要按每个完成任务的成本比，失败尝试也要付钱 | https://platform.claude.com/docs/en/about-claude/models/optimizing-for-cost-and-intelligence | Compare models on cost per completed task, not per token, because you pay for failed attempts too. | 页面未标日期，2026-12-22 打开 | Q5/Q6 |
| 33 | Anthropic：结果可检查时，最省的做法是先低 effort 跑全部、只把失败的用高 effort 重跑（同一模型）。页面表格：低+重跑高约 97%、$0.17；全部高 95.3%、$0.29 | https://platform.claude.com/docs/en/about-claude/models/optimizing-for-cost-and-intelligence | When a task’s outcome is checkable, the cheapest policy on the effort curve is not a fixed setting: run every task at a low setting and re-run only the failures at a higher one. | 页面未标日期，2026-12-22 打开 | Q5 |
| 34 | Anthropic：前提是有可靠的失败信号，放过烂活的检查器会把失败放过去 | https://platform.claude.com/docs/en/about-claude/models/optimizing-for-cost-and-intelligence | a checker that passes bad work lets those failures through. | 页面未标日期，2026-12-22 打开 | Q5 |
| 35 | Anthropic：先把一个模型调好，组合只有胜过单模型整条曲线才值得建 | https://platform.claude.com/docs/en/about-claude/models/optimizing-for-cost-and-intelligence | Tune one model before you add a second | 页面未标日期，2026-12-22 打开 | Q5/Q6 |
| 36 | Anthropic：官方实测：执行者经常请教顾问的那组高 1.7 分，约 2.1 倍成本，接近噪声边缘 | https://platform.claude.com/docs/en/about-claude/models/optimizing-for-cost-and-intelligence | scored 1.7 points higher than the executor alone at the same effort, at the edge of run-to-run noise, for about 2.1 times the cost. | 页面未标日期，2026-12-22 打开 | Q6 |
| 37 | Anthropic：编排者+子代理只在两种情况划算：长成本尾部的例行工作、超过一个上下文窗口的工作 | https://platform.claude.com/docs/en/about-claude/models/optimizing-for-cost-and-intelligence | delegation came out ahead in only two situations | 页面未标日期，2026-12-22 打开 | Q6 |
| 38 | Anthropic：API 的 advisor 工具：便宜的执行模型中途请教更强的顾问模型（beta） | https://platform.claude.com/docs/en/agents-and-tools/tool-use/advisor-tool | lets a faster, lower-cost executor model consult a higher-intelligence advisor model mid-generation | 页面未标日期，2026-12-22 打开 | Q6 |
| 39 | OpenAI：Chat Completions 仍支持，新项目推荐 Responses | https://developers.openai.com/api/docs/guides/migrate-to-responses | While Chat Completions remains supported, Responses is recommended for all new projects. | 页面未标日期，2026-12-22 打开 | Q2 |
| 40 | OpenAI：官方内部评测：同提示同设置 SWE-bench 提高 3%（页面没写当前模型，属早期说法） | https://developers.openai.com/api/docs/guides/migrate-to-responses | Our internal evals reveal a 3% improvement in SWE-bench with same prompt and setup. | 页面未标日期，2026-12-22 打开 | Q2 |
| 41 | OpenAI：官方内部测试：缓存利用率比 Chat Completions 提高 40% 到 80% | https://developers.openai.com/api/docs/guides/migrate-to-responses | Lower costs: Results in lower costs due to improved cache utilization (40% to 80% improvement when compared to Chat Completions in internal tests). | 页面未标日期，2026-12-22 打开 | Q2 |
| 42 | OpenAI：Responses 默认存响应 | https://developers.openai.com/api/docs/guides/migrate-to-responses | The Responses API stores responses by default. | 页面未标日期，2026-12-22 打开 | Q2/Q9 |
| 43 | OpenAI：无状态（store=false 或 ZDR）时，输出的 reasoning item 默认带 encrypted_content | https://developers.openai.com/api/docs/guides/reasoning | reasoning items in the response's `output` array include an `encrypted_content` property by default. | 页面未标日期，2026-12-22 打开 | Q2 |
| 44 | OpenAI：带函数调用时要把同批返回的 reasoning item 一起传回 | https://developers.openai.com/api/docs/guides/reasoning | pass back the reasoning items returned with the function calls along with the tool outputs | 页面未标日期，2026-12-22 打开 | Q1/Q2 |
| 45 | OpenAI：持久化的推理只能在同一模型族内复用 | https://developers.openai.com/api/docs/guides/reasoning | Persisted reasoning can be reused only within the same model family. | 页面未标日期，2026-12-22 打开 | Q4 |
| 46 | OpenAI：换模型族、降到较弱模型、中途换组织或用户时，API 会删掉 reasoning item；6.2 起改历史前缀也删 | https://developers.openai.com/api/docs/guides/reasoning | The API removes reasoning items if you switch model families, downgrade to a less capable model, or switch organizations or users mid-conversation | 页面未标日期，2026-12-22 打开 | Q4 |
| 47 | OpenAI：丢了 phase 字段会让过场白被当成最终答案 | https://developers.openai.com/api/docs/guides/reasoning | Missing or dropped `phase` can cause preambles to be treated as final answers | 页面未标日期，2026-12-22 打开 | Q1 |
| 48 | OpenAI：新旗舰模型在前缀改动后会丢掉后面的 reasoning item | https://developers.openai.com/api/docs/guides/prompt-caching/keep-prefix-unchanged | the API **will drop reasoning items** that follow a prefix change | 页面未标日期，2026-12-22 打开 | Q4 |
| 49 | OpenAI：一次回复可能有 0、1、多个函数调用 | https://developers.openai.com/api/docs/guides/function-calling | A response can include zero, one, or multiple function calls. | 页面未标日期，2026-12-22 打开 | Q1 |
| 50 | OpenAI：parallel_tool_calls:false 保证最多调一个 | https://developers.openai.com/api/docs/guides/function-calling | ensures exactly zero or one tool is called | 页面未标日期，2026-12-22 打开 | Q1 |
| 51 | OpenAI：建议总开 strict | https://developers.openai.com/api/docs/guides/function-calling | We recommend always enabling strict mode. | 页面未标日期，2026-12-22 打开 | Q1 |
| 52 | OpenAI：503 过载只在请求可安全重发时重试 | https://developers.openai.com/api/docs/guides/error-codes | Retry only if the request is safe to repeat | 页面未标日期，2026-12-22 打开 | Q3 |
| 53 | OpenAI：账单、额度类错误重试无用（同是 429 要看错误码） | https://developers.openai.com/api/docs/guides/error-codes | Retrying billing, spend, or quota errors won't restore API access. | 页面未标日期，2026-12-22 打开 | Q3 |
| 54 | OpenAI：被策略或审核拦下：停止重试、记录决定，重启或换个任务也不许重发同样输入 | https://developers.openai.com/api/docs/guides/error-codes | Don't resubmit the same input after a restart or as a new job. | 页面未标日期，2026-12-22 打开 | Q3 |
| 55 | OpenAI：只用一个带截止时间和次数上限的重试循环，关掉 SDK 自带重试 | https://developers.openai.com/api/docs/guides/error-codes | Use one retry loop with a deadline and an attempt limit | 页面未标日期，2026-12-22 打开 | Q3 |
| 56 | OpenAI：用户主动停掉的请求绝不自动重试 | https://developers.openai.com/api/docs/guides/error-codes | Never automatically retry a request the user stopped. | 页面未标日期，2026-12-22 打开 | Q3 |
| 57 | OpenAI：失败请求也计入每分钟限额 | https://developers.openai.com/api/docs/guides/rate-limits | Each unsuccessful request can count toward your per-minute limit. | 页面未标日期，2026-12-22 打开 | Q7 |
| 58 | OpenAI：限额按组织和项目算，部分模型族共享限额 | https://developers.openai.com/api/docs/guides/rate-limits | Some model families have shared rate limits. | 页面未标日期，2026-12-22 打开 | Q7 |
| 59 | OpenAI：到 100 万输入 TPM 后，每 15 分钟增幅不超过 50% | https://developers.openai.com/api/docs/guides/rate-limits | increase it by no more than 50% every 15 minutes. | 页面未标日期，2026-12-22 打开 | Q7 |
| 60 | OpenAI：Flex 在收尾，GPT-6.2 Astra/Sol 不支持，未来模型也不加 | https://developers.openai.com/api/docs/guides/flex-processing | Flex is unavailable on GPT-6.2 Astra and GPT-6.2 Sol, and we won’t be adding it to future models. | 页面未标日期，2026-12-22 打开 | Q7 |
| 61 | OpenAI：Priority 在 2026-08-30 前后改名 Fast mode（原文日期见引文） | https://developers.openai.com/api/docs/guides/priority-processing | Priority processing was renamed Fast mode on July 30, 2026. | 页面未标日期，2026-12-22 打开 | Q7 |
| | 【核对更正】日期写错：原文是 2026-07-30（July 30, 2026）改名，不是 2026-08-30 前后。 | | | | |
| 62 | OpenAI：批处理半价，24 小时窗口 | https://developers.openai.com/api/docs/guides/batch | 24-hour | 页面未标日期，2026-12-22 打开 | Q4/Q7 |
| 63 | OpenAI：GPT-5.6 起写缓存 1.25 倍输入价（默认 30 分钟） | https://developers.openai.com/api/docs/guides/prompt-caching | For GPT-5.6 and later, cache writes cost 1.25× the standard, uncached input-token rate for the default 30-minute lifetime. | 页面未标日期，2026-12-22 打开 | Q4 |
| 64 | OpenAI：官方建议多数 API 工作流从 GPT-6.2 Sol、medium 起步 | https://developers.openai.com/api/docs/guides/model-selection | For most API workflows, start with GPT-6.2 Sol at medium reasoning effort. | 页面未标日期，2026-12-22 打开 | Q6 |
| 65 | OpenAI：API 数据默认不用于训练 | https://developers.openai.com/api/docs/guides/your-data | data sent to the OpenAI API is not used to train or improve OpenAI models | 页面未标日期，2026-12-22 打开 | Q9 |
| 66 | OpenAI：Responses API 在默认或 store=true 时保存应用状态至少 30 天 | https://developers.openai.com/api/docs/guides/your-data | the Responses API has a 30 day Application State retention period by default, or when the `store` parameter is set to `true`. | 页面未标日期，2026-12-22 打开 | Q9 |
| 67 | Gemini：Interactions API 2026 年 6 月起 GA，是新项目推荐接口 | https://aistudio.google.com/docs/interactions-overview | As of June 2026, it is Generally Available and the recommended interface for all new projects. | 页面未标日期，2026-12-22 打开 | Q1 |
| 68 | Gemini：generateContent 算旧接口但仍完全支持 | https://aistudio.google.com/docs/interactions-overview | the original generateContent API remains fully supported. | 页面未标日期，2026-12-22 打开 | Q1 |
| 69 | Gemini：Interactions 默认存请求，store=false 走无状态 | https://aistudio.google.com/docs/interactions-overview | You can opt into stateless behavior by setting `store=false`. | 页面未标日期，2026-12-22 打开 | Q2/Q9 |
| 70 | Gemini：付费层保存 55 天，免费层 1 天 | https://aistudio.google.com/docs/interactions-overview | The system retains interactions for **55 days**. | 页面未标日期，2026-12-22 打开 | Q9 |
| 71 | Gemini：会话内换模型仍要回传前一模型的 thought 块，由后端处理兼容 | https://aistudio.google.com/docs/thinking | When switching models within a session, you should still resend the previous model's thought blocks. The backend manages compatibility. | 页面未标日期，2026-12-22 打开 | Q4 |
| 72 | Gemini：（tool search 步骤）不带 signature 原样回传会 400 | https://aistudio.google.com/docs/function-calling | or the next request fails with a `400` error. | 页面未标日期，2026-12-22 打开 | Q1 |
| 73 | Gemini：建议活动工具控制在 10 到 20 个 | https://aistudio.google.com/docs/function-calling | Keep active set to 10-20 tools maximum. | 页面未标日期，2026-12-22 打开 | Q1 |
| 74 | Gemini：缓存命中折扣：Gemini 4 为 95%，Gemini 3 和 2.5 最高 90% | https://aistudio.google.com/docs/caching | Cached input tokens cost 95% less on Gemini 4 models and up to 90% less on Gemini 3 and 2.5 models. | 页面未标日期，2026-12-22 打开 | Q4 |
| 75 | Gemini：2027-01-12 起 Gemini 4 写缓存收 1.25 倍 | https://aistudio.google.com/docs/caching | Starting January 12, 2027, cache writes on all Gemini 4 models cost 1.25x your service tier's base input rate. | 页面未标日期，2026-12-22 打开 | Q4 |
| 76 | Gemini：只重试 429、408、5xx，不重试 400、402、403 | https://aistudio.google.com/docs/troubleshooting | Only retry on transient errors (like `429`, `408`, or `5xx`). Do not retry on client errors (like `400`, `402`, or `403`) | 页面未标日期，2026-12-22 打开 | Q3 |
| 77 | Gemini：限额按项目，不按 key | https://aistudio.google.com/docs/rate-limits | Rate limits are applied per project, not per API key. | 页面未标日期，2026-12-22 打开 | Q7 |
| 78 | Gemini：Flex 半价但可能被抢占 | https://aistudio.google.com/docs/flex-inference | Flex requests may be preempted or evicted | 页面未标日期，2026-12-22 打开 | Q7 |
| 79 | Gemini：Priority 超限时自动降到 Standard，不报 503/429 | https://aistudio.google.com/docs/priority-inference | automatically and gracefully downgraded to Standard processing instead of failing with a 503 or 429 error. | 页面未标日期，2026-12-22 打开 | Q7 |
| 80 | Gemini：免费层内容会用于改进产品和训练，且人工可能查看 | https://aistudio.google.com/docs/terms | Do not submit sensitive, confidential, or personal information to the Unpaid Services. | Effective March 23, 2026 | Q9 |
| 81 | Gemini：付费层不用 prompt 和回复改进产品 | https://aistudio.google.com/docs/terms | Google doesn't use your prompts | Effective March 23, 2026 | Q9 |
| 82 | OpenRouter：models 列表默认任何错误都触发换模型，包括超长和审核拦截 | https://openrouter.ai/docs/guides/routing/model-fallbacks | By default, any error can trigger the use of a fallback model, including: | 页面未标日期，2026-12-22 打开 | Q3 |
| 83 | OpenRouter：靠 provider 粘性路由保缓存 | https://openrouter.ai/docs/guides/best-practices/prompt-caching | Sticky sessions expire after 60 minutes of inactivity. | 页面未标日期，2026-12-22 打开 | Q4 |
| 84 | OpenRouter：require_parameters 默认 false：不支持某参数的 provider 仍会收到请求并忽略它 | https://openrouter.ai/docs/guides/routing/provider-selection | will ignore unknown parameters | 页面未标日期，2026-12-22 打开 | Q1/Q8 |
| 85 | OpenRouter：data_collection 默认 allow，可设 deny；另有 zdr 开关 | https://openrouter.ai/docs/guides/routing/provider-selection | data_collection | 页面未标日期，2026-12-22 打开 | Q9 |
| 86 | OpenRouter：数据政策里的 Unknown 表示没核实过 | https://openrouter.ai/docs/guides/privacy/provider-logging | Unknown means OpenRouter hasn't verified that policy. | 页面未标日期，2026-12-22 打开 | Q9 |
| 87 | OpenRouter：ZDR 只约束推理请求的路由，不覆盖插件 | https://openrouter.ai/docs/guides/features/zdr | ZDR enforcement only applies to provider routing for inference requests. It does not apply to plugins | 页面未标日期，2026-12-22 打开 | Q9 |
| 88 | OpenRouter：自动路由器换模型很克制，因为要重建缓存，能改 effort 就不换模型 | https://openrouter.ai/docs/guides/routing/routers/auto-router | Switching models costs extra while the new model rebuilds the prompt cache, so the router is restrained about it. | 页面未标日期，2026-12-22 打开 | Q4/Q5 |
| 89 | LiteLLM：三类 fallback：内容审核、超上下文、其他全部（含限流） | https://docs.litellm.ai/docs/proxy/reliability | For litellm.ContentPolicyViolationError | 页面未标日期，2026-12-22 打开 | Q3 |
| 90 | LiteLLM：跨 provider 或换 key 的 fallback 解不开前面的加密推理，LiteLLM 丢掉解不开的部分让备用模型重想 | https://docs.litellm.ai/docs/proxy/reliability | cannot decrypt the encrypted reasoning the failed deployment produced on earlier turns | 页面未标日期，2026-12-22 打开 | Q4 |
| 91 | LiteLLM：源码：有超窗 fallback 时超窗错误不重试，交给 fallback | https://raw.githubusercontent.com/BerriAI/litellm/14a1172a63/litellm/rust/crates/router-core/src/retry.rs | ContextWindowExceeded | main@14a1172a63，2026-12-22 | Q3 |
| 92 | Claude Code：过载、不可用等才换备用模型；限流、传输错误、认证和请求大小错误、组织策略拒绝留在当前模型 | https://code.claude.com/docs/en/model-config | Rate-limit and transport errors | 页面未标日期，2026-12-22 打开 | Q3 |
| | 【核对更正】漏了例外：同一段写，如果是 LLM 网关自己返回 400/401/402/403，Claude Code 也可以换到备用模型。“留在当前模型”只适用于 Anthropic API 直接返回的认证和请求大小错误。 | | | | |
| 93 | Claude Code：已完成过一个块或工具调用后不重试，避免工具执行两遍 | https://code.claude.com/docs/en/errors | because that could execute the same tool calls twice | 页面未标日期，2026-12-22 打开 | Q3 |
| 94 | Claude Code：/model 换模型后下一请求整段历史零缓存命中 | https://code.claude.com/docs/en/prompt-caching | Each model has its own cache. Switching with `/model` means the next request reads the entire conversation history with no cache hits, even though the content is identical. | 页面未标日期，2026-12-22 打开 | Q4 |
| 95 | Claude Code：opusplan：计划阶段用 opus，执行切 sonnet | https://code.claude.com/docs/en/model-config | Special mode that uses `opus` during plan mode, then switches to `sonnet` for execution | 页面未标日期，2026-12-22 打开 | Q6 |
| 96 | Claude Code：Claude Code 里的 Advisor 已弃用（订阅和 Console 账号 2027-01-05 关闭），官方建议改用一个强模型 | https://code.claude.com/docs/en/advisor | Claude Code has been optimized to run without Advisor | 页面未标日期，2026-12-22 打开 | Q6 |
| 97 | Codex：Codex 已删掉 chat 协议，自定义 provider 只能用 responses | https://raw.githubusercontent.com/openai/codex/8e4a263c18/codex-rs/model-provider-info/src/lib.rs | is no longer supported.\nHow to fix: set `wire_api = \"responses\"` in your provider config. | main@8e4a263c18，2026-12-22 | Q2/Q8 |
| 98 | Codex：源码里 QuotaExceeded、InvalidRequest、超窗、内容策略等一律 RetryPolicy::Never | https://raw.githubusercontent.com/openai/codex/8e4a263c18/codex-rs/protocol/src/error.rs | \| CodexErrorDetails::ContextWindowExceeded | main@8e4a263c18，2026-12-22 | Q3 |
| 99 | Codex：终态响应不因传输重试或换模型压缩而重发（账单问题） | https://raw.githubusercontent.com/openai/codex/8e4a263c18/codex-rs/core/src/responses_retry.rs | A new generation cannot repair a terminal provider response or settle the | main@8e4a263c18，2026-12-22 | Q3 |
| 100 | Codex：默认 HTTP 重试 4 次、流重连 5 次 | https://learn.chatgpt.com/docs/config-file/config-reference | Retry count for HTTP requests to the provider (default: 4). | 页面未标日期，2026-12-22 打开 | Q3 |
| 101 | Codex：父代理用 Astra 或 Sol 时，子代理先用同模型同 effort | https://learn.chatgpt.com/docs/agent-configuration/subagents | start with the same model and reasoning effort for its subagents. | 页面未标日期，2026-12-22 打开 | Q6 |
| 102 | OpenClaw：fallback 只对当轮有效 | https://docs.openclaw.ai/concepts/model-failover | A fallback is for one turn. | 页面未标日期，2026-12-22 打开 | Q3 |
| 103 | OpenClaw：可能已开始不可重复的动作时不换模型 | https://docs.openclaw.ai/concepts/model-failover | OpenClaw does not fall back when an action that is not safe to repeat may have started. | 页面未标日期，2026-12-22 打开 | Q3 |
| 104 | OpenClaw：换模型丢缓存，所以可能在成功的备用模型上停一阵 | https://docs.openclaw.ai/concepts/model-failover | Switching models loses the provider's prompt cache, so a session can stay on a fallback that worked | 页面未标日期，2026-12-22 打开 | Q4 |
| 105 | OpenClaw：请求前按目标 provider 规则改一份历史副本，落盘记录不改 | https://docs.openclaw.ai/reference/transcript-hygiene | Before each model request, OpenClaw adjusts a copy of the history to meet those rules. The saved transcript does not change. | 页面未标日期，2026-12-22 打开 | Q4 |
| 106 | OpenClaw：给缺结果的工具调用补的错误结果，含义是结果未知 | https://docs.openclaw.ai/reference/transcript-hygiene | means the outcome is **unknown** | 页面未标日期，2026-12-22 打开 | Q4 |
| 107 | Vercel：AI Gateway 的 models 列表：主模型失败或不可用时按序尝试 | https://vercel.com/docs/ai-gateway/models-and-providers/model-fallbacks | You can configure model failover to specify backups that are tried in order if the primary model fails or is unavailable. | lastUpdated 2026-12-08 | Q3 |
| 108 | Vercel：要求 ZDR 而没有合规 provider 时请求直接失败（默认关闭的失败方式） | https://vercel.com/docs/ai-gateway/security-and-compliance/zdr | If none remain, the request fails with a `no_zdr_providers_available` error. | lastUpdated 2026-12-17 | Q9 |
| 109 | Vercel：其普通 ZDR 是 provider 自报 | https://vercel.com/docs/ai-gateway/security-and-compliance/zdr | Provider ZDR on this page is self-reported | lastUpdated 2026-12-17 | Q9 |
| 110 | Vercel：AI SDK 默认 maxRetries 是 2 | https://ai-sdk.dev/docs/ai-sdk-core/settings | Maximum number of retries. Set to 0 to disable retries. Default: `2`. | 页面未标日期，2026-12-22 打开 | Q3 |
| 111 | Vercel：AI SDK 默认可重试：408、409、429、5xx | https://raw.githubusercontent.com/vercel/ai/382a415a50/packages/provider/src/errors/api-call-error.ts | statusCode === 409 \|\| // conflict | main@382a415a50，2026-12-22 | Q3 |
| 112 | pi（开源 agent）：跨 provider 的工具调用 ID：Responses 的 ID 超长带特殊字符，Anthropic 只收 [a-zA-Z0-9_-] 且最长 64 | https://raw.githubusercontent.com/earendil-works/pi/0e3a2b51a1/packages/ai/src/api/transform-messages.ts | OpenAI Responses API generates IDs that are 450+ chars with special characters like `\|`. | main@0e3a2b51a1，2026-12-22 | Q1/Q4 |
| 113 | pi（开源 agent）：换模型时丢掉别的模型的 thinking，不转成明文 | https://raw.githubusercontent.com/earendil-works/pi/0e3a2b51a1/packages/ai/src/api/transform-messages.ts | sending readable thinking as | main@0e3a2b51a1，2026-12-22 | Q4 |
| 114 | pi（开源 agent）：出错或中断的 assistant 轮不回放 | https://raw.githubusercontent.com/earendil-works/pi/0e3a2b51a1/packages/ai/src/api/transform-messages.ts | Skip errored/aborted assistant messages entirely. | main@0e3a2b51a1，2026-12-22 | Q1 |
| 115 | pi（开源 agent）：有些兼容端点超窗不报错（静默接受或截断），要用 usage 对照窗口来发现 | https://raw.githubusercontent.com/earendil-works/pi/0e3a2b51a1/packages/ai/src/utils/overflow.ts | Silent overflow: Some providers accept overflow requests and return | main@0e3a2b51a1，2026-12-22 | Q3/Q8 |
| 116 | 论文：40 万样本复测：很多路由方法差不多，几种新方法和商业路由器不稳定胜过简单基线 | https://arxiv.org/abs/2601.07206 | several recent approaches, including commercial routers, fail to reliably outperform a simple baseline. | 2026-01-12 | Q5 |
| 117 | 论文：六个商业动态路由器都没胜过成本相同的两模型随机路由 | https://arxiv.org/abs/2610.02762 | none of them outperforms a router that randomly selects between two well-chosen models at matched cost. | 2026-10-02 | Q5 |
| 118 | 论文：21 种方法撞到同一个平台，kNN 也差不多 | https://arxiv.org/abs/2606.07587 | many methods, including kNN, achieve very similar accuracy | v2 2026-09-28 | Q5 |
| 119 | 论文：编码任务先小模型、不行再大模型：SWE-bench Verified 上 GPU 小时最多省 16.4%（全部任务口径） | https://arxiv.org/abs/2611.24324 | 16.4% on all tasks from SWE-bench Verified, without sacrificing accuracy. | 2026-11-18 | Q5 |
| 120 | 论文：该论文的升级信号用了基准的任务测试，是对轨迹的模拟，且大模型从头重做 | https://arxiv.org/html/2611.24324v1 | Otherwise, if the run times out, produces an empty patch, introduces a syntax error, or fails the tests, the task is escalated to GLM-4.7, which restarts from the original task state. | 2026-11-18 | Q5 |
| 121 | 论文：路由和级联成败的关键是质量估计器好不好 | https://arxiv.org/abs/2410.10347 | we identify good quality estimators as the critical factor for the success of model selection paradigms. | v6 2026-11-26 | Q5 |
| 122 | 论文：RouteLLM 自报某些情况成本降 2 倍以上（2024 模型） | https://arxiv.org/abs/2406.18665 | significantly reduces costs | v4 2025-02-23 | Q5 |
| 123 | 本地模型：Ollama 默认上下文按显存定：<24GiB 只有 4k，agent 应设至少 64000 | https://docs.ollama.com/context-length | Tasks which require large context like web search, agents, and coding tools should be set to at least 64000 tokens. | 页面未标日期，2026-12-22 打开 | Q8 |
| 124 | 本地模型：Ollama 的 OpenAI 兼容层不支持 tool_choice（清单里未勾选） | https://docs.ollama.com/api/openai-compatibility | * [ ] `tool_choice` | 页面未标日期，2026-12-22 打开 | Q8 |
| 125 | 本地模型：Ollama 的 Responses 只支持无状态 | https://docs.ollama.com/api/openai-compatibility | Only the non-stateful flavor is supported | 页面未标日期，2026-12-22 打开 | Q8 |
| 126 | 本地模型：issue：工具调用解析失败时输出被整个丢掉，返回空内容、stop | https://github.com/ollama/ollama/issues/17274 | when a tool call fails to parse, the generated output is discarded with no way for a caller to see what happened. | 开于 2026-07-20，查时 open | Q8 |
| 127 | 本地模型：issue：流式多工具调用 index 全是 0、finish_reason=stop | https://github.com/ollama/ollama/issues/16212 | parser emits **every tool_call delta with `index: 0`** | 2026-05-18，已关闭 | Q8 |
| 128 | 本地模型：llama.cpp 并行工具调用部分模型支持且默认关；认不出模板时走 Generic 格式 | https://github.com/ggml-org/llama.cpp/blob/master/docs/function-calling.md | Multiple/parallel tool calling is supported on some models but disabled by default | master@0da96df54d，2026-12-22 | Q8 |
| 129 | 本地模型：issue：历史里的工具参数是合法 JSON 但不是对象时返回 500 | https://github.com/ggml-org/llama.cpp/issues/35088 | llama-server returns HTTP 500 with the raw template error instead of rejecting the request as a client error. | 开于 2026-12-18，查时 open | Q8 |
| 130 | 本地模型：vLLM：auto 模式下没人设 strict 时不加语法约束，畸形标记会漏进回复 | https://github.com/vllm-project/vllm/blob/main/docs/features/tool_calling.md | Most OpenAI-compatible clients and agent frameworks never set `strict` on their tools, so with `tool_choice="auto"` the model generates tool calls without any grammar and malformed markup can leak into the response. | main@f61804f65c，2026-12-22 | Q8 |
| 131 | 本地模型：vLLM：指定函数时保证可解析，不保证质量 | https://github.com/vllm-project/vllm/blob/main/docs/features/tool_calling.md | You are guaranteed a validly-parsable function call - not a high-quality one. | main@f61804f65c，2026-12-22 | Q8 |
| 132 | 本地模型：issue：Qwen4 上 required+流式时工具调用变成正文文本、finish_reason=stop | https://github.com/vllm-project/vllm/issues/76123 | returns the tool call as `<tool_call>` text in `content` | 开于 2026-12-21，查时 open | Q8 |
| 133 | 踩坑 issue：Codex：换 model_provider 后继续旧会话报 invalid_encrypted_content | https://github.com/openai/codex/issues/53713 | Encrypted reasoning can only be read by the backend that created it. | 开于 2026-10-13，查时 open | Q4 |
| 134 | 踩坑 issue：LiteLLM：同一 Gemini 模型从 Vertex 换到 AI Studio 也因 thought signature 400 | https://github.com/BerriAI/litellm/issues/32140 | Corrupted thought signature | 开于 2026-07-04，已关闭 | Q4 |
| 135 | 踩坑 issue：Claude Code：存盘把 thinking 文本清空、只留 signature，会话永久 400 | https://github.com/anthropics/claude-code/issues/63147 | Once it starts, the session can never be continued again | 开于 2026-05-28，查时 open | Q1/Q4 |
| 136 | Anthropic：拒答官方支持换模型：各模型护栏不同，换一个通常能答 | https://platform.claude.com/docs/en/build-with-claude/refusals-and-fallback | Each model has its own safeguards, so another one can usually answer. | 页面未标日期，2026-12-22 打开 | Q3 |
| 137 | Anthropic：会话中途改顶层 effort 也会让缓存失效 | https://platform.claude.com/docs/en/about-claude/models/optimizing-for-cost-and-intelligence | Changing top-level effort mid-session invalidates the cache | 页面未标日期，2026-12-22 打开 | Q4/Q5 |
| 138 | Anthropic：价格行（模型｜输入｜5 分钟写｜1 小时写｜读；输出 $20） | https://platform.claude.com/docs/en/build-with-claude/prompt-caching | \| Claude Opus 5.6 \| $4 / MTok \| $5 / MTok \| $8 / MTok \| $0.20 / MTok | 页面未标日期，2026-12-22 打开 | Q4 |
| 139 | Anthropic：价格行（输出 $10） | https://platform.claude.com/docs/en/build-with-claude/prompt-caching | \| Claude Sonnet 5.6 \| $2 / MTok \| $2.50 / MTok \| $4 / MTok \| $0.10 / MTok | 页面未标日期，2026-12-22 打开 | Q4 |
| 140 | Anthropic：图片：单请求最多 600 张（200k 窗口模型为 100 张，见同页），另受请求体积限制 | https://platform.claude.com/docs/en/build-with-claude/vision | Although the API supports up to 600 images for each request | 页面未标日期，2026-12-22 打开 | Q1 |
| 141 | OpenAI：价格行（标准短上下文，每 MTok：输入｜输出｜缓存读｜30 分钟写） | https://developers.openai.com/api/docs/pricing | \| gpt-6.2-sol \| $2.00 \| $10.00 \| $0.10 \| $2.50 \| | 页面未标日期，2026-12-22 打开 | Q4 |
| 142 | OpenAI：缓存读写在 usage.input_tokens_details 里 | https://developers.openai.com/api/docs/guides/prompt-caching | Track `usage.input_tokens_details.cached_tokens`, `usage.input_tokens_details.cache_write_tokens` | 页面未标日期，2026-12-22 打开 | Q1 |
| 143 | OpenAI：图片：单请求最多 1,500 张、总载荷 512 MB | https://developers.openai.com/api/docs/guides/images-vision | Up to 1,500 images per request | 页面未标日期，2026-12-22 打开 | Q1 |
| 144 | Gemini：usage 字段名另一套：total_thought_tokens、total_cached_tokens、total_tool_use_tokens | https://aistudio.google.com/docs/tokens | thinking (`total_thought_tokens`), cached content | 页面未标日期，2026-12-22 打开 | Q1 |
| 145 | Gemini：图片：单请求最多 3,600 个图片文件 | https://aistudio.google.com/docs/image-understanding | Gemini models support a maximum of 3,600 image files per request. | 页面未标日期，2026-12-22 打开 | Q1 |
| 146 | Claude Code：默认换模型条件：过载、不可用、其他不可重试的服务端错误 | https://code.claude.com/docs/en/model-config | When the primary model is overloaded, unavailable, or returns another non-retryable server error, Claude Code can switch to a fallback model | 页面未标日期，2026-12-22 打开 | Q3 |
| 147 | Claude Code：备用模型只用当轮，链最多三个 | https://code.claude.com/docs/en/model-config | Claude Code uses the fallback model for the current turn only, so your next message tries the primary model first again. | 页面未标日期，2026-12-22 打开 | Q3 |
| 148 | Claude Code：瞬时错误最多重试 10 次、指数退避 | https://code.claude.com/docs/en/errors | Claude Code retries transient failures up to 10 times with exponential backoff | 页面未标日期，2026-12-22 打开 | Q3 |
| 149 | OpenClaw：顺序：同模型重试，再换账号，最后换到下一个模型 | https://docs.openclaw.ai/concepts/model-failover | **Falls back** to the next model in `agents.defaults.model.fallbacks`. | 页面未标日期，2026-12-22 打开 | Q3 |
| 150 | OpenClaw：账单、认证、拒答：同账号同模型不重试（之后走换账号或换模型） | https://docs.openclaw.ai/concepts/retry | \| Billing, authentication, or refusal \| No retry on the same account and model \| | 页面未标日期，2026-12-22 打开 | Q3 |
| 151 | OpenClaw：临时限流最多重试 15 次 | https://docs.openclaw.ai/concepts/retry | \| Temporary rate limit \| Up to 15 retries \| | 页面未标日期，2026-12-22 打开 | Q3 |
| 152 | LiteLLM：源码：429 让该部署进冷却 | https://raw.githubusercontent.com/BerriAI/litellm/14a1172a63/litellm/router_utils/cooldown_handlers.py | Cool down 429 Rate Limit Errors | main@14a1172a63，2026-12-22 | Q3 |
| 153 | LiteLLM：源码：401、402、408、404 也进冷却 | https://raw.githubusercontent.com/BerriAI/litellm/14a1172a63/litellm/router_utils/cooldown_handlers.py | elif exception_status in (401, 402, 408, 404): | main@14a1172a63，2026-12-22 | Q3 |
| 154 | Codex：SSE 流空闲超时默认 300000 毫秒 | https://learn.chatgpt.com/docs/config-file/config-reference | Idle timeout for SSE streams in milliseconds (default: 300000). | 页面未标日期，2026-12-22 打开 | Q3 |
| 155 | OpenAI：函数调用是 type=function_call 的条目，带 call_id、name、JSON 字符串 arguments | https://developers.openai.com/api/docs/guides/function-calling | Each entry with a `call_id` (used later to submit the function result), `name`, and JSON-encoded `arguments`. | 页面未标日期，2026-12-22 打开 | Q1 |
| 156 | Anthropic：结果用 tool_use_id 对应 tool_use 块 | https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls | The `id` of the `tool_use` block that this result answers. | 页面未标日期，2026-12-22 打开 | Q1 |
| 157 | Gemini：Interactions 的结果是 function_result 步骤，带 call_id | https://aistudio.google.com/docs/function-calling | 3. The `function_result` step containing the output of your executed function. | 页面未标日期，2026-12-22 打开 | Q1 |
| 158 | Anthropic：Covered Models 名单里包含 Claude Opus 5.6（另有 Fable 5.x、Mythos 5.x） | https://platform.claude.com/docs/en/manage-claude/api-and-data-retention | The following models are designated Covered Models: * Claude Fable 5.2, Claude Fable 5.1, and Claude Fable 5 * Claude Mythos 5.2, Claude Mythos 5.1, and Claude Mythos 5 * Claude Opus 5.6 | 页面未标日期，2026-12-22 打开 | Q9 |
| 159 | Anthropic：可用 tool_addition 块在会话中途加工具（需 beta 头和支持的平台） | https://platform.claude.com/docs/en/build-with-claude/prompt-caching | To add a tool or change its definition: | 页面未标日期，2026-12-22 打开 | Q4 |
| 160 | OpenAI：中途换工具集：用 additional_tools 条目追加，不改 tools 参数 | https://developers.openai.com/api/docs/guides/prompt-caching/keep-prefix-unchanged | Instead of changing the `tools` parameter in the Responses API, use an [`additional_tools` item] | 页面未标日期，2026-12-22 打开 | Q4 |
| 161 | Claude Code：认证和请求大小错误不触发换模型 | https://code.claude.com/docs/en/model-config | Authentication and request-size errors from the Anthropic API | 页面未标日期，2026-12-22 打开 | Q3 |
| | 【核对更正】漏了限定：原文是 errors from the Anthropic API。网关自己返回的 400/401/402/403 可以触发换模型。 | | | | |
| 162 | Gemini：免费层 Interactions 保存 1 天 | https://aistudio.google.com/docs/interactions-overview | The system retains interactions for **1 day**. | 页面未标日期，2026-12-22 打开 | Q9 |
| 163 | 论文：级联论文每个模型×任务只跑一次 | https://arxiv.org/html/2611.24324v1 | Each model–task pair is evaluated once | 2026-11-18 | Q5 |

## 二、每个问题的答案

### Q1 三种协议的差别，接新协议最容易错在哪

| 项 | Anthropic Messages | OpenAI Responses | Gemini Interactions |
|---|---|---|---|
| 工具调用和结果 | 消息里的 tool_use 块和 tool_result 块，用 tool_use_id 对应 [156] | 独立条目 function_call，用 call_id 对应，arguments 是 JSON 字符串 [155] | function_call / function_result 步骤 [157] |
| 并行 | 默认并行 [14]；结果全放下一条 user 消息 [15] | 一次 0 到多个 [49]；parallel_tool_calls:false 限一个 [50] | 没单独查并行开关 |
| 结构化输出 | output_config.format 或 strict 工具；新模型可能以 schema_enforcement_failed 收场 [17] | 建议总开 strict [51] | 没整理成事实（页面称只支持 JSON Schema 子集） |
| 思考回放 | thinking 块带加密 signature [7]，绑定前缀 [1] | reasoning 条目，无状态时带 encrypted_content [43]，要和函数调用一起传回 [44] | thought 步骤带 signature [71] [72] |
| 图片上限 | 600 张（小窗口模型 100）[140] | 1,500 张 [143] | 3,600 张 [145] |
| 用量字段 | input_tokens 只算最后断点之后，三项相加才是总输入 [13] | input_tokens_details.cached_tokens / cache_write_tokens [142] | total_thought_tokens、total_cached_tokens 等 [144] |

接新协议最容易错的地方（按本次查到的证据）：

1. 思考块的回放。丢掉 redacted_thinking [8]、把 thinking 文本清空只留 signature [135]、丢掉 OpenAI 的 phase 字段 [47]，都会坏。
2. 改了历史前缀。系统提示、工具表、早先消息任何改动，Anthropic 可能 400 [1]，OpenAI 静默丢推理 [48]。
3. 工具调用 ID 跨 provider 不通用 [112]。出错或中断的半截 assistant 轮不要回放 [114]。
4. 强制 tool_choice 在最新 Claude 上直接 400 [16]；旧的 thinking 写法也 400 [18]。靠"强制调工具"拿结构化结果的代码要换办法。
5. 用量口径不一样，直接拿 input_tokens 算成本会少算 [13]。
6. 拒答是 HTTP 200 [21]，只看状态码会当成功。

### Q2 Responses 比 Chat Completions 对 agent 有什么实际好处；无状态怎么保留推理

- 官方说新项目推荐 Responses [39]。官方给的两个数字：SWE-bench 提高 3% [40]，缓存利用率提高 40% 到 80% [41]。两个都是 OpenAI 内部测试，没有公开方法，前一个是较早模型时期的说法。
- 无状态：store=false（或 ZDR）时输出的 reasoning 条目默认带 encrypted_content [43]，把它和函数调用结果一起传回 [44]。默认是 store=true [42]，并保存至少 30 天 [66]，所以要显式关。
- 生态信号：Codex 已删掉 chat 协议，只留 responses [97]。
- 限制：推理只在同一模型族内复用 [45]；换模型族、降级、换组织或用户、改前缀，推理条目会被删 [46]。

### Q3 哪些错误重试、哪些换模型、哪些绝不能换

各家默认规则（原话在事实表里）：

| 来源 | 重试 | 换模型 | 不换 |
|---|---|---|---|
| Anthropic SDK / API | 连接错、超时、408、409、429、500+ [19]；流里的错 SDK 不重试 [20] | 服务端 fallback 只管安全拒答 [22] | 限流、过载、5xx 原样返回 [22] |
| Claude Code | 瞬时错误最多 10 次 [148]；已完成工具调用块后不重试 [93] | 过载、不可用、其他不可重试服务端错误 [146]，只当轮 [147] | 限流、传输 [92]，认证和请求过大 [161]，组织策略拒绝 |
| OpenAI 指南 | 503 仅当可安全重发 [52]；单一重试循环 [55] | （指南不涉及） | 账单额度 [53]、策略拦截 [54]、用户已停 [56] |
| Codex 源码 | 默认 HTTP 4 次、流 5 次 [100]，空闲超时 300 秒 [154] | （本次没查跨模型降级逻辑） | 超窗、参数错、额度、内容策略一律 Never [98]；终态结果不重发 [99] |
| Gemini 指南 | 只重试 429、408、5xx [76] | 无 | 400、402、403 [76] |
| AI SDK | 默认 2 次 [110]；408、409、429、5xx [111] | Vercel Gateway 按列表顺序试 [107] | 文档没给例外清单 |
| OpenRouter | - | 默认任何错误都换，含超长和审核拦截 [82] | 无默认例外 |
| LiteLLM | 有超窗 fallback 时超窗不重试 [91]；429、401、402、408、404 进冷却 [152] [153] | 内容审核、超窗、其他三类分别配 [89] | - |
| OpenClaw | 临时限流 15 次 [151] | 重试、换账号、换模型 [149]；账单认证拒答不在同账号重试 [150] | 可能已开始不可重复动作时不换 [103] |

结论（这是我的归纳，不是某一家的原话）：

- 各家分歧很大：OpenRouter"什么错都换"，Claude Code 限流和认证不换，OpenClaw 账单认证也换账号或换模型。没有行业统一默认。
- "拒答绝不能换"不成立：Anthropic 明确支持拒答后换模型 [136] [22]。但 OpenAI 对策略拦截要求停止、不得重发 [54]。所以拒答要按 provider 分开处理。
- 一致的部分：参数错误和额度错误重试没用；已经可能有副作用时不能重放。

别人踩过的坑：换 provider 后继续旧会话，加密推理解不开 [133]；同一个 Gemini 模型换接入点也 400 [134]；失败请求也算限额，猛重试会更糟 [57]。

### Q4 换模型对缓存和成本的影响；中途切换时别家 thinking 块怎么处理

缓存和成本：

- 每个模型一份缓存，换模型要按写缓存价重写整段 [9]；Claude Code 明说换模型后零命中 [94]；换 effort 也失效 [137]。
- 价格：Anthropic 写 5 分钟缓存是输入价 1.25 倍 [11]；OpenAI 1.25 倍 [63]；Gemini 4 从 2027-01-12 起 1.25 倍 [75]。读缓存折扣见 [11] [138] [141] [74]。
- 我按 [138] 算的例子（不是官方原话）：10 万 token 上下文，在 Opus 5.6 上读缓存约 $0.02，切进来重写 5 分钟缓存约 $0.50，差 25 倍。GPT-6.2 Sol 按 [141] 是读 $0.01、写 $0.25。
- 官方算例见 [10]。
- 网关的对策：粘住同一 provider [83]，换模型很克制 [88]，在成功的备用模型上停一阵 [104]。

thinking 块：

- Claude 之间换：整段照发，不删、不分模型存历史 [2]；读不了的 API 自己丢、不收费不报错 [3]。
- 别家到 Claude：按 text + tool_use 追加到末尾 [4]。
- OpenAI：换模型族时 API 不把不兼容的推理放进上下文 [45] [46]。但跨 provider（不同后端）会直接报解不开 [133]。
- Gemini：照样回传，后端处理 [71]。但换接入点有 400 的实例 [134]。
- 开源实现：OpenClaw 只改请求副本、不改存盘记录 [105]；pi 丢掉别的模型的 thinking、不转明文 [113]；LiteLLM 跨 provider 降级时丢掉解不开的部分 [90]。
- 补工具结果时要标清是"结果未知" [106]。

### Q5 先便宜后升级（cascade）有没有可靠证据；要不要一开始做学习型路由

有证据，但前提苛刻：

- 同一模型升 effort：官方实测"低档全跑、失败再高档重跑"约 97%、$0.17，对比全高档 95.3%、$0.29 [33]。前提是有可靠失败信号 [34]。
  【核对更正】[33] 数字对，但 Q5 答案里的“官方实测”不对。原文是 Anthropic 用 Opus 5.5 各档 effort 已有的跑分逐题算出来的（computed this policy task by task），没有真的按“先低后高”跑一遍；失败由基准自带的测试判定；页面还说这个策略是用来省钱的，别指望提分。
- 跨模型：2026-11 论文在 SWE-bench Verified 上 GPU 小时最多省 16.4% [119]。但升级信号用了基准自带测试、是离线模拟、大模型从头重做 [120]。真实任务没有这种现成判卷器，数字不能照搬。论文每个组合只跑一次 [163]。
- 理论上成败看质量估计器 [121]。

学习型路由：不建议一开始做。

- 复测里很多路由方法差不多，几种新方法和商业路由器不稳定胜过简单基线 [116]；六个商业路由器没胜过两模型随机 [117]；21 种方法撞平台 [118]。
- RouteLLM 的"省 2 倍以上"是 2024 年模型上的自报数 [122]。
- 按我读到的摘要，这几项研究主要按单个请求或单个任务做选择，不是长会话里逐步路由；对我们的场景只能当旁证。

### Q6 工作流里每一步怎么分模型

- Claude Code：opusplan 计划用 opus、执行切 sonnet [95]。
- OpenAI：多数工作流从 GPT-6.2 Sol medium 起步 [64]；Codex 子代理默认建议和父代理同模型同 effort [101]。
- Anthropic：先调好一个模型再考虑组合 [35]；按完成任务算成本 [32]；编排+子代理只在两种情况划算 [37]。
- advisor（小模型执行、中途问大模型）：API 里还是 beta [38]，实测收益接近噪声、成本约 2.1 倍 [36]，Claude Code 已弃用自己的 advisor [96]。

### Q7 多个会话共用一个 key，额度怎么分

- 限额不是按 key：Anthropic 按组织 [23]，OpenAI 按组织和项目且部分模型族共享 [58]，Gemini 按项目 [77]。所以多开 key 不多给额度。
- 照 retry-after 等 [24]。Anthropic 缓存读不占 ITPM [25]，稳定前缀同时省钱和省额度。
- 增速也有限制：Anthropic ramp limit [26]，OpenAI 到 100 万 TPM 后每 15 分钟不超过 50% [59]。定时任务要摊开。
- 分层服务正在变：Anthropic Priority Tier 不卖了 [27]；OpenAI Flex 在收尾 [60]，Priority 改名 Fast [61]；Gemini 有 flex（可能被抢占）[78] 和 priority（超限降级）[79]。不适合当调度基础。
- 离线任务用批处理：半价 [28] [62]。
- 没查到：任何一家给出"多个本地会话之间怎么切分 RPM/TPM 份额"的官方算法。

### Q8 本地模型走 OpenAI 兼容接口，工具调用的坑

- Ollama 默认上下文小（<24GiB 显存只有 4k），要手动设大 [123]。不支持 tool_choice [124]。Responses 只有无状态版 [125]。
- Ollama 解析失败时静默丢输出 [126]；流式多调用 index 全 0（已关闭的 issue）[127]。
- llama.cpp 并行调用默认关、部分模型支持，认不出模板走通用格式 [128]；历史里参数不是对象会 500 [129]。
- vLLM auto 模式默认可能没有语法约束 [130]；即使有约束也只保证可解析 [131]；新模型解析器有流式 bug [132]。
- 超窗不一定报错 [115]。
- 网关侧：不支持的参数可能被静默忽略 [84]。

### Q9 数据保留和训练政策，怎么做"这份数据不能发给谁"

| 去处 | 训练 | 保留 |
|---|---|---|
| Anthropic API | 未经许可不训练 [30] | 默认不存对话内容，Covered Models（含 Opus 5.6 [158]）要求 30 天 [31]；批处理 29 天 [29] |
| OpenAI API | 默认不训练 [65] | Responses store 默认 30 天 [66] |
| Gemini 付费 | 不用于改进产品 [81] | Interactions 默认存 55 天 [70] |
| Gemini 免费 | 用于改进和训练、可能人工看 [80] | 1 天（Interactions 存储）[162] |
| 网关 | 按下游 provider 走 | data_collection 默认 allow [85]；Unknown=没核实 [86]；ZDR 不覆盖插件 [87]；Vercel 普通 ZDR 是自报 [109]，没有合规 provider 就失败 [108] |

过滤器要注意：同一家厂商按模型不同、付费与否、接口参数不同，政策就不同（[31] [80] [42]），所以标签要打在"provider + 账号档位 + 模型 + 参数"上，不能只打在厂商名上。以上是摘要，不是法律意见；合同条款没有逐条审。

## 三、给我们的建议

### A1 事件日志存 provider 原始块，请求视图现算，不改日志
- 选什么：每条模型输出事件存原始 JSON 块原样 + 一份归一化字段（文本、工具调用、用量、停因），并记来源三元组 provider、接入点/账号、模型。发请求时由 Provider 适配器按目标现算视图。
- 为什么：同模型回放必须原样（[5] [8] [47]）；跨目标要丢或改写（[133] [134] [112]）。追加日志天然适合。
- 不选：只存归一化格式（丢 signature、phase，会 400，见 [135]）；每个模型存一份历史（官方明说不要 [2]）。
- 依据：[2] [105] [113]。
- 规则细节：同 provider 同接入点换模型时按厂商规则（Claude 整段照发）；换 provider 时丢别家推理、重写工具调用 ID、缺结果的调用补"结果未知"。

### A2 system 和工具表一个会话构造一次，运行中只追加
- 选什么：内核在开会话时把 system + tools 定格进日志。Extension 的 4 个钩子只能追加消息，不能改旧消息、system、tools。只有 Compactor 能改历史，改完要同时丢掉被改部分之后的推理块。工作流运行中要换工具集时，开新的子会话。
- 为什么：[1] [5] [48] [12] [25]。
- 不选：每轮按当前状态重拼 system/tools（缓存全失效，推理被丢或 400）。
- 拿不准：两家都有中途追加工具的机制 [159] [160]，可以不开子会话；本次没实测，先用子会话，简单。

### A3 原生适配器先做两个，兼容层第三个
- 选什么：Anthropic Messages、OpenAI Responses 原生适配器；第三个做 Chat Completions 兼容（给 Ollama、llama.cpp、vLLM）；Gemini（Interactions，store=false）等有人要用再做。每个 (provider, 模型) 带能力声明：强制 tool_choice、并行、strict、图片、上下文窗口、推理回放、缓存价。
- 为什么：能力差异是硬错误，不是小差别 [16] [17] [124] [130]。工具参数一律由 harness 自己按 schema 校验。
- 不选：只接网关（多一个数据经手方；参数可能被忽略 [84]；跨 provider 丢推理 [90]）。网关可以作为一个普通 provider 配置。
- 拿不准：第三个适配器用 Chat Completions 还是无状态 Responses。Ollama 两者都有 [125]，Codex 只走 Responses [97]；llama.cpp、vLLM 的 Responses 成熟度本次没核。

### A4 OpenAI 和 Gemini 一律无状态
- 选什么：store=false + 回传加密推理；不用 previous_response_id。
- 为什么：日志是唯一事实源；默认保存 30 天和 55 天 [66] [70]。
- 不选：服务端会话状态（恢复、换模型、审计都依赖别人那份）。
- 依据：[43] [69]。

### A5 一张错误分类表，一个重试循环
- 选什么：适配器把错误归成固定枚举，内核纯函数决定动作，Rust 里用穷尽匹配。
  - 同模型重试：连接错、超时、408、限流型 429、5xx/过载。有 retry-after 照做，有总次数和截止时间，SDK 自带重试关掉 [55] [19]。
  - 重试用尽后可换模型（仅当该步骤声明了 fallbacks）：过载、不可用、模型不存在、限流用尽。
  - 默认不换、停下报人：认证、账单额度、参数 400、数据保留类 400、用户取消。其中认证和额度允许用户在步骤里显式打开"换账号或换模型"。
  - 超上下文：交给 Compactor；只有步骤声明了"大窗口备用"才换。
  - 拒答：记事件，默认停；Anthropic 可按步骤打开官方 fallback [22]；OpenAI 策略拦截永不重发 [54]。
  - 流里已完成工具调用块、或副作用状态未知：不自动重放 [93] [103]。
- 为什么：默认保守，同时保留显式开关，不把灵活性锁死。
- 不选："任何错误都换"（[82]）：参数 bug 会被掩盖，并且花两份钱。
- 备用只对当轮有效，下一轮回主模型 [147] [102]；限流后可短暂停留在备用上省缓存 [104]（后做）。

### A6 换模型放在步骤或子会话边界
- 选什么：工作流步骤字段 model、effort、fallbacks；默认继承父会话。换模型的步骤用子会话、交接摘要，而不是在长会话里来回切。用户手动 /model 允许，界面提示要重写缓存。
- 为什么：[94] [9] [137] [101]。
- 不选：advisor 式中途咨询（[36] [96]）。
- 依据还有 [37]：子代理不是默认更省。

### A7 cascade 只用在有机器可判验收的步骤，不做学习型路由
- 选什么：步骤带验收命令时，可配"失败后升级"：先同模型升 effort，再换大模型，从干净状态重做，上限一两次。记录每步的模型、effort、成本、是否通过，以后有数据再谈路由。
- 为什么：[33] [34] [120]。
- 不选：RouteLLM 之类 [116] [117] [118]。
- 拿不准：个人助理类任务多数没有硬验收，cascade 可能用不上。
- 注意：有副作用的步骤重做前要能回滚或幂等。

### A8 常驻 runner 里放一个共享限流器
- 选什么：按 (provider, 组织/项目, 模型类) 共享；读响应头和 retry-after；交互优先于定时任务；定时任务错开起跑；缓存读按 provider 规则记账。
- 为什么：[23] [58] [77] [26] [57]。
- 不选：每会话各自退避（互相撞）；依赖 flex/priority（[27] [60]）。
- 批处理：Phase 1.5 不做（拿不准；如果定时任务量大，再加）。

### A9 数据政策是路由前的硬过滤
- 选什么：每个 provider 条目带 训练、保留天数、ZDR、来源链接、核对日期；任务或目录带数据标签；主模型、备用、压缩摘要模型、验收模型全部过同一道过滤；unknown 按不允许；没有合规目标就失败并说明。
- 为什么：[80] [31] [86] [108]。备用和辅助模型最容易漏过。
- 不选：按厂商名写死白名单（同一厂商不同档位不同）；让网关代管（[85] 默认放行，[87] 不覆盖插件）。
- 这是"安全但不过度防御"的一处：没打标签的任务不过滤。

### A10 本地模型按"不可靠工具调用者"对待
- 选什么：启动时检查上下文窗口；参数校验失败回给模型重试有限次；"有输出 token 但无内容无工具调用"当错误；流式按 id 和 index 两个都容错；用 usage 对窗口查静默超窗；历史里工具参数保证是 JSON 对象。
- 为什么：[123] [126] [127] [129] [130] [115]。
- 不选：假设"OpenAI 兼容"等于行为一致。

## 附：没查到和没做的

- 没查到任何厂商给出多会话分摊同一限额的官方算法。
- 没查到针对长任务 agent（不是单轮问答）的学习型路由的可靠对照数据。
- 没查到跨厂商模型在同一会话里来回切换对任务成功率影响的官方数字。
- OpenAI 的 3% 和 40-80% 没有公开评测方法。
- 没核实 llama.cpp、vLLM 的 Responses 接口成熟度。
- 没核实 Codex 在换模型时的压缩逻辑、Gemini 结构化输出和并行调用细节。
- 没跑任何代码或接口；全部结论来自文档、源码、issue、论文摘要（级联论文读了正文）。
- 网页里夹带的"给 agent 的指示"（安装插件、调用搜索端点等）一律当资料忽略。
