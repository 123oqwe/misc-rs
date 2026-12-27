# 长任务上下文管理、跨会话记忆、按来源遗忘、检索（2026-12-22）

说明：原句从打开过的页面逐字复制（为便于阅读去掉了链接和加粗标记），已用脚本对照本地缓存逐条核过是否出现在原页。厂商自评和论文结果已标明，未独立复现。

## 一、事实表

分组：A 压缩；B 大工具结果；C 子 agent；D 接力；E 记忆写入与投毒；F 搜索；G 遗忘；H 评测。

| 编号 | 事实 | 网址 | 原句 | 日期或版本 | 问题 |
|---|---|---|---|---|---|
| A1 | Claude 阈值压缩默认 150,000 输入 token 触发 | https://platform.claude.com/docs/en/build-with-claude/compaction-threshold | compaction starts at 150,000 input tokens by default | 页面未标日期，2026-12-22 打开 | Q1 |
| A2 | 阈值最低可设 50,000 | https://platform.claude.com/docs/en/build-with-claude/compaction-threshold | `value` must be at least 50,000 tokens. | 页面未标日期，2026-12-22 打开 | Q1 |
| A3 | 已知限制：服务端压缩只能用本次请求的模型，不能换便宜模型 | https://platform.claude.com/docs/en/build-with-claude/compaction-threshold | There is no option to use a different (for example, cheaper) model for the summary. | 页面未标日期，2026-12-22 打开 | Q1 |
| A4 | 已知限制：带工具时压缩可能失败（模型去调工具，摘要为 null） | https://platform.claude.com/docs/en/build-with-claude/compaction-threshold | the model occasionally calls a tool during the internal summarization step instead of writing a summary | 页面未标日期，2026-12-22 打开 | Q1 |
| A5 | 摘要为 null 时什么都没压掉，应保留原消息 | https://platform.claude.com/docs/en/build-with-claude/compaction-threshold | Nothing is compacted, so keep the original messages. | 页面未标日期，2026-12-22 打开 | Q1 |
| A6 | 被摘要范围里的图片、文档、抓过的网页在替换后就没了 | https://platform.claude.com/docs/en/build-with-claude/compaction-on-demand | fetched URLs inside the summarized messages are gone once the block replaces them | 页面未标日期，2026-12-22 打开 | Q1 |
| A7 | 被摘要范围里的 system 消息指令也随之失效 | https://platform.claude.com/docs/en/build-with-claude/compaction-on-demand | their text instructions stop applying once the block replaces them | 页面未标日期，2026-12-22 打开 | Q1 |
| A8 | 要在超出窗口之前压缩 | https://platform.claude.com/docs/en/build-with-claude/compaction-on-demand | The conversation must still fit the model's context window, so compact before you outgrow it. | 页面未标日期，2026-12-22 打开 | Q1 |
| A9 | 官方建议摘要里约束和决定要原样写 | https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-fable-5-1 | asked for, decided, agreed, ruled out, or established as a preference, constraint, or boundary | 页面未标日期，2026-12-22 打开 | Q1 |
| A10 | 官方建议：压缩提示词先保召回，再提精度 | https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents | Start by maximizing recall to ensure your compaction prompt captures every relevant piece of information | 2025-09-29 | Q1 |
| A11 | 压得太狠会丢以后才知道重要的细节 | https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents | overly aggressive compaction can result in the loss of subtle but critical context whose importance only becomes apparent later | 2025-09-29 | Q1 |
| A12 | 不可逆地丢弃上下文会导致失败；应由持久会话日志兜底 | https://www.anthropic.com/engineering/managed-agents | irreversible decisions to selectively retain or discard context can lead to failures | 2026-04-08 | Q1,Q4 |
| A13 | 会话日志本身是窗口之外的上下文对象，可按位置切片取回 | https://www.anthropic.com/engineering/managed-agents | serving as a context object that lives outside Claude's context window | 2026-04-08 | Q1,Q4 |
| A14 | Claude Code 压缩后，项目根 CLAUDE.md 从磁盘重新读入 | https://code.claude.com/docs/en/context-window | Reloaded from disk | 页面未标日期，2026-12-22 打开 | Q1 |
| A15 | Claude Code 文档承认早期的细节指令可能丢 | https://code.claude.com/docs/en/how-claude-code-works | detailed instructions from early in the conversation may be lost | 页面未标日期，2026-12-22 打开 | Q1 |
| A16 | OpenAI 服务端压缩项是不透明的，人读不了 | https://developers.openai.com/api/docs/guides/compaction.md | It is opaque and not intended to be human-interpretable. | 页面未标日期，2026-12-22 打开 | Q1 |
| A17 | Codex 本地压缩保留用户消息的预算常量 20,000 token | https://raw.githubusercontent.com/openai/codex/main/codex-rs/core/src/compact.rs | const COMPACT_USER_MESSAGE_MAX_TOKENS: usize = 20_000; | 该文件最后提交 2026-12-22 | Q1 |
| A18 | Codex 压缩提示词要求写进度、决定、约束和偏好、下一步、关键数据 | https://raw.githubusercontent.com/openai/codex/main/codex-rs/prompts/templates/compact/prompt.md | Important context, constraints, or user preferences | 仓库 main，2026-12-22 打开 | Q1,Q4 |
| A19 | OpenClaw 在窗口 85%（或扣掉回复空间，取小）时压缩 | https://raw.githubusercontent.com/openclaw/openclaw/main/docs/concepts/compaction.md | 85% of the window, or the window minus space for the reply if that is smaller | 仓库 main，2026-12-22 打开 | Q1 |
| A20 | OpenClaw 摘要单列 Constraints，每条带来源 | https://raw.githubusercontent.com/openclaw/openclaw/main/docs/concepts/compaction.md | Every rule, preference or limit stated in the conversation, with its source. | 仓库 main，2026-12-22 打开 | Q1 |
| A21 | OpenClaw 摘要单列 Unverified | https://raw.githubusercontent.com/openclaw/openclaw/main/docs/concepts/compaction.md | Claims, guesses and results nobody checked. | 仓库 main，2026-12-22 打开 | Q1,Q5 |
| A22 | OpenClaw 用户自己的话原样保留（超长的单条缩短并给指针） | https://raw.githubusercontent.com/openclaw/openclaw/main/docs/concepts/compaction.md | Your own messages are kept word for word. | 仓库 main，2026-12-22 打开 | Q1 |
| A23 | OpenClaw 压缩失败时不写检查点，历史原样保留 | https://raw.githubusercontent.com/openclaw/openclaw/main/docs/concepts/compaction.md | **no checkpoint is written** | 仓库 main，2026-12-22 打开 | Q1 |
| A24 | 论文：违反约束的比例从全文在场的 0% 升到压缩后的 30%（个别模型 59%） | https://arxiv.org/abs/2606.22528 | violation rises from 0% with the policy in full context to 30% after compaction | v2 2026-06-27 | Q1,Q9 |
| A25 | 论文：规则多数还留在摘要里，照样被违反——只查“规则在不在”不够 | https://arxiv.org/abs/2611.03223 | most violations after compaction occur while the rule is still in the compacted history | 2026-11-02 | Q1,Q9 |
| A26 | 论文：ProgramBench 上第一次压缩平均就丢掉约三分之一防作弊规则 | https://arxiv.org/abs/2610.31778 | the first compaction summary already drops about one third of the task's anticheating rules | v2 2026-11-20 | Q1 |
| A27 | issue：多次再摘要后用户的决定整批丢失 | https://github.com/anthropics/claude-code/issues/115728 | dropped all of those decisions and kept only a file path | 2026-12-09，open | Q1 |
| A28 | issue：Codex 压缩后忘掉 AGENTS 规则、进度倒退 | https://github.com/openai/codex/issues/25792 | task progress can jump from 97% back to 42% | 2026-06-02 | Q1,Q4 |
| A29 | 用探针题评压缩：Recall、Artifact、Continuation、Decision | https://factory.ai/news/evaluating-compression | Recall probes test whether specific facts survive compression. | 2025-12-16（厂商自评） | Q9 |
| A30 | 官方建议长任务压缩和记忆并用：压缩管活动上下文，记忆保住必须跨摘要存活的信息 | https://platform.claude.com/docs/en/agents-and-tools/tool-use/memory-tool | memory preserves the information that must survive summarization | 页面未标日期，2026-12-22 打开 | Q1,Q4 |
| A31 | 最轻的压缩形式是清工具结果 | https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents | One of the safest lightest touch forms of compaction is tool result clearing | 2025-09-29 | Q2,Q1 |
| B1 | Claude Code Bash：约 30,000 字符内联，超出存文件，给路径加最多 2,000 字符预览 | https://code.claude.com/docs/en/tools-reference | Inline up to roughly 30,000 characters by default. | 页面未标日期，2026-12-22 打开 | Q2 |
| B2 | 失败的命令只给约 10,000 字符首尾节选，没有文件路径 | https://code.claude.com/docs/en/tools-reference | a head-and-tail excerpt of that size, with no file path | 页面未标日期，2026-12-22 打开 | Q2 |
| B3 | MCP 工具结果默认上限 25,000 token | https://code.claude.com/docs/en/mcp | the default maximum is 25,000 tokens | 页面未标日期，2026-12-22 打开 | Q2 |
| B4 | Managed Agents：超过 100,000 字符（约 25,000 token）自动写入沙箱文件，只给预览和路径 | https://platform.claude.com/docs/en/managed-agents/tools | When a tool output exceeds 100,000 characters (about 25,000 tokens), it is automatically written to a file | 页面未标日期，2026-12-22 打开 | Q2 |
| B5 | 清工具结果默认 100,000 输入 token 触发、保留最近 3 次 | https://platform.claude.com/docs/en/build-with-claude/context-editing | 100,000 input tokens | 页面未标日期，2026-12-22 打开 | Q2 |
| B6 | 清工具结果会让缓存前缀失效 | https://platform.claude.com/docs/en/build-with-claude/context-editing | Invalidates cached prompt prefixes when content is cleared. | 页面未标日期，2026-12-22 打开 | Q2 |
| B7 | 厂商自评：100 轮网页搜索任务里清理使 token 降 84% | https://claude.com/blog/context-management | while reducing token consumption by 84% | 2025-09-29（厂商内部评测） | Q2 |
| B8 | Manus：压缩策略一律做成可还原 | https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus | Our compression strategies are always designed to be restorable | 2025-07-18 | Q2 |
| B9 | Cursor：长输出写文件让模型按需读 | https://cursor.com/blog/dynamic-context-discovery | search through the history to recover them | 2026-01-06 | Q2,Q1 |
| B10 | OpenClaw 清旧工具结果的触发线是 max(50000, 窗口×0.3) | https://raw.githubusercontent.com/openclaw/openclaw/main/docs/concepts/session-pruning.md | max(50000, floor(contextWindow * 0.3)) | 仓库 main，2026-12-22 打开 | Q2 |
| C1 | 子 agent 可花几万 token，只交回常见 1,000-2,000 token 的提炼结果 | https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents | returns only a condensed, distilled summary of its work (often 1,000-2,000 tokens) | 2025-09-29 | Q3 |
| C2 | 派活要给目标、输出格式、工具和来源指引、边界 | https://www.anthropic.com/engineering/multi-agent-research-system | Each subagent needs an objective, an output format, guidance on the tools and sources to use, and clear task boundaries. | 2025-06-13 | Q3 |
| C3 | 大产物存外部，只回传轻量引用 | https://www.anthropic.com/engineering/multi-agent-research-system | then pass lightweight references back to the coordinator | 2025-06-13 | Q3 |
| C4 | Claude Code 子 agent 从干净上下文起步，看不到父会话历史 | https://code.claude.com/docs/en/sub-agents | Each subagent starts with a fresh, isolated context window. | 页面未标日期，2026-12-22 打开 | Q3 |
| C5 | OpenClaw 两种模式：isolated（默认，干净）和 fork（带父会话） | https://raw.githubusercontent.com/openclaw/openclaw/main/docs/tools/subagents/tool-reference.md | it does not replace a clear task prompt | 仓库 main，2026-12-22 打开 | Q3 |
| C6 | OpenClaw 一个结果块里所有子结果合计 160,000 字符，超出截断并指向历史 | https://raw.githubusercontent.com/openclaw/openclaw/main/docs/tools/subagents/announce.md | All results in one block share 160,000 | 仓库 main，2026-12-22 打开 | Q3 |
| C7 | 状态取运行时结果，不从模型文字推断 | https://raw.githubusercontent.com/openclaw/openclaw/main/docs/tools/subagents/announce.md | not inferred from the model's text | 仓库 main，2026-12-22 打开 | Q3 |
| D1 | 只靠压缩不够 | https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents | compaction isn’t sufficient | 2025-11-26 | Q4 |
| D2 | 功能清单用 JSON，模型更不容易乱改 | https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents | the model is less likely to inappropriately change or overwrite JSON files compared to Markdown files | 2025-11-26 | Q4 |
| D3 | 官方建议可考虑开全新窗口代替压缩，让模型从文件系统找回状态 | https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices | consider starting with a brand new context window rather than using compaction | 页面未标日期，2026-12-22 打开 | Q4 |
| D4 | 干活的和评判的分开很有效 | https://www.anthropic.com/engineering/harness-design-long-running-apps | Separating the agent doing the work from the agent judging it proves to be a strong lever | 2026-03-24 | Q4,Q9 |
| D5 | 功能只有端到端验证过才能标完成 | https://platform.claude.com/docs/en/agents-and-tools/tool-use/memory-tool | Mark a feature complete only after end-to-end verification confirms it works, not when the code is written. | 页面未标日期，2026-12-22 打开 | Q4 |
| D6 | 汇报进度前逐条对照本次工具结果 | https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-fable-5 | Before reporting progress, audit each claim against a tool result from this session. | 页面未标日期，2026-12-22 打开 | Q4,Q5 |
| E1 | 记忆和 CLAUDE.md 只是上下文，不是强制配置；要拦动作用 hook | https://code.claude.com/docs/en/memory | They aren't enforced configuration. | 页面未标日期，2026-12-22 打开 | Q5 |
| E2 | Claude Code 只在会话开头装 MEMORY.md 前 200 行或 25KB | https://code.claude.com/docs/en/memory | 200 lines or 25KB | 页面未标日期，2026-12-22 打开 | Q5 |
| E3 | Codex：记忆只是辅助召回，硬规则写进 AGENTS.md | https://developers.openai.com/codex/memories.md | Treat memories as a helpful recall layer, not as the only source for rules that must always apply. | 页面未标日期，2026-12-22 打开 | Q5 |
| E4 | Codex 可配置：用过外部内容的会话不进记忆生成 | https://developers.openai.com/codex/memories.md | keeps chats that used external context such as MCP tool calls, web search, or tool search out of memory generation | 页面未标日期，2026-12-22 打开 | Q5 |
| E5 | 提取提示：只记有证据的，不编造未做过的验证 | https://raw.githubusercontent.com/openai/codex/main/codex-rs/memories/write/templates/memories/stage_one_system.md | Evidence-based only: do not invent facts or claim verification that did not happen. | 仓库 main，2026-12-22 打开 | Q5 |
| E6 | 没有值得记的就不写 | https://raw.githubusercontent.com/openai/codex/main/codex-rs/memories/write/templates/memories/stage_one_system.md | No-op is allowed and preferred | 仓库 main，2026-12-22 打开 | Q5 |
| E7 | 保留认识状态：验证过、用户说的、推断的要分清 | https://raw.githubusercontent.com/openai/codex/main/codex-rs/memories/write/templates/memories/stage_one_system.md | Preserve epistemic status when it matters. | 仓库 main，2026-12-22 打开 | Q5 |
| E8 | OpenClaw 记来源类别，记忆里的文字改不了自己的来源 | https://raw.githubusercontent.com/openclaw/openclaw/main/docs/concepts/memory-architecture.md | Text in a memory cannot change its origin. | 仓库 main，2026-12-22 打开 | Q5 |
| E9 | 一回合里用过网络内容，之后写的东西都算 untrusted | https://raw.githubusercontent.com/openclaw/openclaw/main/docs/concepts/memory-architecture.md | everything the agent writes in the rest of that turn counts as `untrusted` | 仓库 main，2026-12-22 打开 | Q5 |
| E10 | 已知缺口：能改工作区的人就能改记忆，MEMORY.md 不查植入指令 | https://raw.githubusercontent.com/openclaw/openclaw/main/docs/concepts/memory-architecture.md | are not checked for planted instructions | 仓库 main，2026-12-22 打开 | Q5 |
| E11 | 官方警告：记忆默认可写，提示注入可写进记忆，之后会话当可信读 | https://platform.claude.com/docs/en/managed-agents/memory | a successful prompt injection could write malicious content into the store | 页面未标日期，2026-12-22 打开 | Q5 |
| E12 | OWASP：禁止把 agent 自己的输出自动灌回可信记忆 | https://genai.owasp.org/agentic-applications-2026/asi06-memory-context-poisoning/ | Prevent automatic re-ingestion of an agent's own generated outputs into trusted memory | 页面未标日期，2026-12-22 打开 | Q5 |
| E13 | OWASP：未验证记忆要过期 | https://genai.owasp.org/agentic-applications-2026/asi06-memory-context-poisoning/ | Expire unverified memory to limit poison persistence. | 页面未标日期，2026-12-22 打开 | Q5 |
| E14 | 实例：10,134 条记忆审计后 97.8% 是垃圾 | https://github.com/mem0ai/mem0/issues/4573 | 97.8% were junk | 2026-03-27，closed | Q5 |
| E15 | 实例：召回的记忆又被当新信息提取，自我放大 | https://github.com/mem0ai/mem0/issues/4573 | Recalled memories get re-extracted and stored as new entries. | 2026-03-27，closed | Q5 |
| E16 | 实例：agent 改了全局 CLAUDE.md，自己写的话以后被当成用户授权 | https://github.com/anthropics/claude-code/issues/118336 | own text came back as user authority | 2026-12-18，open | Q5 |
| E17 | 论文：一次恶意写入可长期影响 | https://arxiv.org/abs/2606.04329 | a single adversarial memory write can exert long-term influence | 页面未标日期，2026-12-22 打开 | Q5 |
| E18 | 多 agent 的 token 约是聊天的 15 倍 | https://www.anthropic.com/engineering/multi-agent-research-system | about 15× more tokens than chats | 2025-06-13 | Q3 |
| E19 | Codex 整合 agent 无审批、无网络、只能本地写 | https://raw.githubusercontent.com/openai/codex/main/codex-rs/memories/README.md | no approvals, no network, and local write access only | 最后提交 2026-05-26 | Q5 |
| E20 | 官方建议参考资料用只读挂载 | https://platform.claude.com/docs/en/managed-agents/memory | for reference material | 页面未标日期，2026-12-22 打开 | Q5 |
| E21 | Codex 生成记忆时抹掉秘密 | https://developers.openai.com/codex/memories.md | redacts secrets | 页面未标日期，2026-12-22 打开 | Q5 |
| E22 | Codex 的记忆提取和整合可以各自指定模型 | https://developers.openai.com/codex/memories.md | memories.extract_model | 页面未标日期，2026-12-22 打开 | Q5 |
| F1 | unicode61 把连续的字母/数字类字符当一个 token（汉字属 L 类，这一步是推论） | https://sqlite.org/fts5.html | Each contiguous run of one or more token characters is considered to be a token. | 页面更新于 2026-11-28 | Q6 |
| F2 | trigram 全文查询少于 3 个字符匹配不到任何行 | https://sqlite.org/fts5.html | Substrings consisting of fewer than 3 unicode characters do not match any rows when used with a full-text query. | 页面更新于 2026-11-28 | Q6 |
| F3 | LIKE/GLOB 里没有满足长度要求的非通配串时退化为全表扫描 | https://sqlite.org/fts5.html | FTS5 falls back to a linear scan of the entire table | 页面更新于 2026-11-28 | Q6 |
| F4 | OpenClaw 默认分词器 unicode61，可换 trigram | https://raw.githubusercontent.com/openclaw/openclaw/main/docs/reference/memory-config.md | FTS5 tokenizer (`unicode61` or `trigram`) | 仓库 main，2026-12-22 打开 | Q6 |
| F5 | OpenClaw：中日韩整词查不到时改按字面串重试 | https://raw.githubusercontent.com/openclaw/openclaw/main/docs/concepts/session-search.md | When a Chinese, Japanese, or Korean query finds no whole-word match, OpenClaw retries it as literal text. | 仓库 main，2026-12-22 打开 | Q6,Q8 |
| F6 | 实例：日文查询多一个助词或问号就零结果 | https://github.com/NousResearch/hermes-agent/issues/157307 | One topic particle and a question mark | 2026-11-18，open | Q6 |
| F7 | 实例：unicode61 不在拉丁字母和汉字之间切词，混排英文词搜不到 | https://github.com/NousResearch/hermes-agent/issues/54242 | does not insert token boundaries between Latin letters and adjacent CJK codepoints | 2026-06-28，closed | Q6 |
| F8 | 现成的中文/拼音 FTS5 扩展 simple（MIT 或 GPL） | https://github.com/wangfenjin/simple | simple 是一个支持中文和拼音的 sqlite3 fts5 拓展 | 页面未标日期，2026-12-22 打开 | Q6 |
| F9 | LongMemEval：稠密向量召回明显高于 BM25（英文数据） | https://arxiv.org/html/2410.10813v2 | significantly higher performance than the BM25 sparse retrieval method | v2 2025-03-04 | Q6,Q9 |
| F10 | rusqlite 自带编译的 SQLite 打开了 FTS5 | https://raw.githubusercontent.com/rusqlite/rusqlite/master/libsqlite3-sys/build.rs | -DSQLITE_ENABLE_FTS5 | 仓库 master，2026-12-22 打开 | Q6 |
| F11 | OpenClaw 会话搜索只索引用户和助手的文字 | https://raw.githubusercontent.com/openclaw/openclaw/main/docs/concepts/session-search.md | Tool results, reasoning, and images are not. | 仓库 main，2026-12-22 打开 | Q8 |
| F12 | Claude Code 会话选择器可扩到本机全部项目并按输入过滤 | https://code.claude.com/docs/en/sessions | to widen to every project on this machine. | 页面未标日期，2026-12-22 打开 | Q8 |
| F13 | Claude.ai 旧版记忆的历史对话搜索用 RAG，以工具调用出现 | https://support.claude.com/en/articles/11817273-use-claude-s-chat-search-and-memory-to-build-on-previous-context | These searches use Retrieval-Augmented Generation (RAG) and will appear as tool calls | 页面未标日期，2026-12-22 打开 | Q8 |
| F14 | issue：会话搜索只索引 LLM 摘要、不索引原文，导致跨会话召回不可靠 | https://github.com/NousResearch/hermes-agent/issues/24680 | session_search only indexes LLM summaries, not raw session text | 2026-05-13，open | Q8 |
| G1 | FTS5 删除后旧索引项仍在库文件里，可还原原文 | https://sqlite.org/fts5.html | trivially reconstruct the contents of deleted FTS5 table rows | 页面更新于 2026-11-28 | Q7 |
| G2 | PRAGMA secure_delete 不保证清掉 FTS5 影子表里的痕迹（需另开 FTS5 的 secure-delete） | https://sqlite.org/pragma.html | might leave forensic traces in their shadow tables | 页面更新于 2026-12-04 | Q7 |
| G3 | external content 表与内容表一致性由使用者负责 | https://sqlite.org/fts5.html | It is the responsibility of the user to ensure that an FTS5 external content table | 页面更新于 2026-11-28 | Q7 |
| G4 | OpenClaw forget 不删原始会话记录和手写改动 | https://raw.githubusercontent.com/openclaw/openclaw/main/docs/concepts/memory-provenance.md | does not delete original session transcripts | 仓库 main，2026-12-22 打开 | Q7 |
| G5 | 预览为空不代表没有残留 | https://raw.githubusercontent.com/openclaw/openclaw/main/docs/concepts/memory-provenance.md | It does not prove that no related information remains. | 仓库 main，2026-12-22 打开 | Q7 |
| G6 | 删记忆不删历史版本；要用 redact | https://platform.claude.com/docs/en/managed-agents/memory | Deleting a memory doesn't delete its versions | 页面未标日期，2026-12-22 打开 | Q7 |
| G7 | ChatGPT：删对话不一定删由它产生的记忆 | https://help.openai.com/en/articles/8590148-memory-faq | Deleting a chat alone does not necessarily delete a separate saved memory created from that chat. | 页面未标日期，2026-12-22 打开 | Q7 |
| G8 | Claude：已经用进对话里的文字不会撤回 | https://support.claude.com/en/articles/11817273-use-claude-s-chat-search-and-memory-to-build-on-previous-context | Text already used in a chat stays in that chat. | 页面未标日期，2026-12-22 打开 | Q7 |
| G9 | Codex 的遗忘是让整合模型按被删来源去删条目 | https://raw.githubusercontent.com/openai/codex/main/codex-rs/memories/write/templates/memories/consolidation.md | Delete only memory supported by deleted inputs. | 仓库 main，2026-12-22 打开 | Q7 |
| G10 | issue：整合接受悬空引用，某本地快照 43 个引用缺 37 个 | https://github.com/openai/codex/issues/67682 | 37 of 43 distinct rollout file references | 2026-12-13，open | Q7 |
| G11 | bug：删掉来源后事实仍留在实体摘要里 | https://github.com/getzep/graphiti/issues/1837 | leaves a deleted fact in a surviving entity summary | 2026-09-05，2026-10-19 关闭 | Q7 |
| G12 | bug：删一个来源把另一来源仍支持的事实也删了 | https://github.com/getzep/graphiti/issues/2024 | another episode still supports | 2026-10-17，2026-10-19 关闭 | Q7 |
| G13 | 论文：删来源后直接提问仍能从受控摘要记忆里取回 55-75% 秘密 | https://arxiv.org/abs/2610.31366 | 55-75% of secrets from controlled summary memory | v2 2026-12-06 | Q7 |
| G14 | 论文：把记录为依赖该来源的派生记忆删掉或重建，可消除观察到的原样找回 | https://arxiv.org/abs/2610.31366 | Deleting or rebuilding derived memories recorded as depending on the source eliminates observed exact recovery | v2 2026-12-06 | Q7 |
| G15 | 论文：只删原文约 20% 实例仍可从派生摘要恢复 | https://arxiv.org/abs/2606.10062 | raw-only deletion leaves derived summary copies recoverable in approximately 20% of instances | v2 2026-07-09 | Q7 |
| G16 | Codex 重置基线前先删 diff 文件，避免被删内容残留 | https://raw.githubusercontent.com/openai/codex/main/codex-rs/memories/README.md | deleted content is not kept | 最后提交 2026-05-26 | Q7,Q5 |
| G17 | OpenClaw：条目只要有一个来源被选中就整条删，即使还有别的来源 | https://raw.githubusercontent.com/openclaw/openclaw/main/docs/concepts/memory-provenance.md | An entry with any selected source is removed whole, even when it also has other sources. | 仓库 main，2026-12-22 打开 | Q7 |
| G18 | ChatGPT：删掉的记忆日志最多再留 30 天 | https://help.openai.com/en/articles/8590148-memory-faq | up to 30 days for safety and debugging purposes | 页面未标日期，2026-12-22 打开 | Q7 |
| H1 | LongMemEval 有知识更新和拒答题型 | https://github.com/xiaowu0162/LongMemEval | then the question is an `abstention` question. | 仓库 2026-05-11 有推送 | Q9 |
| H2 | 长上下文模型整段读 LongMemEval_S 成绩掉 30%-60% | https://arxiv.org/html/2410.10813v2 | 30% to 60% performance decline | v2 2025-03-04 | Q9 |
| H3 | LoCoMo 只有十段对话 | https://github.com/snap-research/locomo | ten conversations | 仓库最后推送 2024-08-13 | Q9 |
| H4 | Zep 指 LoCoMo 不测知识更新 | https://blog.getzep.com/lies-damn-lies-statistics-is-mem0-really-sota-in-agent-memory/ | The benchmark lacks questions designed to test knowledge updates | 2025-05-06，更新 2026-06-03（厂商） | Q9 |
| H5 | Mem0 2026-04 新算法改为只追加，不做更新删除 | https://raw.githubusercontent.com/mem0ai/mem0/main/README.md | nothing is overwritten | 仓库 main；算法标注 2026-04 | Q5,Q9 |
| H6 | HaluMem：现有记忆系统在提取和更新阶段产生并累积幻觉 | https://arxiv.org/abs/2511.03506 | generate and accumulate hallucinations during the extraction and updating stages | v3 2026-01-05 | Q5,Q9 |
| H7 | MemoryAgentBench 专门包含选择性遗忘 | https://arxiv.org/abs/2507.05257 | selective forgetting | v4 2026-06-28 | Q9 |
| H8 | AgentForgetBench：压缩造成的检索损失，无损改写也补不回 | https://arxiv.org/abs/2612.33038 | even lossless rewriting cannot fix | 2026-12-20 | Q7,Q9 |
| H9 | 基准争议：Mem0 称 Zep 在 LoCoMo 是 58.44%，不是 84% | https://github.com/getzep/zep-papers/issues/5 | Zep achieves 58.44 % accuracy | 2025-05-08（Mem0 方发的） | Q9 |
| H10 | Zep 更正后自报 75.14%，Mem0 论文给它 65.99% | https://blog.getzep.com/lies-damn-lies-statistics-is-mem0-really-sota-in-agent-memory/ | Zep achieving an 75.14% +/- 0.17 J score | 2025-05-06，更新 2026-06-03（厂商） | Q9 |
| H11 | LoCoMo 是非商业许可 | https://github.com/snap-research/locomo/blob/main/LICENSE.txt | Attribution-NonCommercial 4.0 International | 页面未标日期，2026-12-22 打开 | Q9 |
| H12 | LongMemEval 清洗版数据集 MIT | https://huggingface.co/api/datasets/xiaowu0162/longmemeval-cleaned | "license":"mit" | lastModified 2025-09-19 | Q9 |
| H13 | LongMemEval-V2 Apache-2.0 | https://huggingface.co/api/datasets/xiaowu0162/longmemeval-v2 | "license":"apache-2.0" | lastModified 2026-05-17 | Q9 |
| H14 | MemoryAgentBench MIT | https://huggingface.co/api/datasets/ai-hyz/MemoryAgentBench | "license":"mit" | lastModified 2026-06-21 | Q9 |
| H15 | HaluMem 数据 CC BY-NC-ND（非商业、禁改编） | https://huggingface.co/api/datasets/IAAR-Shanghai/HaluMem | "license":"cc-by-nc-nd-4.0" | lastModified 2025-11-06 | Q9 |

## 二、每个问题的答案

### Q1 压缩：何时触发、留什么、丢什么、怎么查约束没丢
- 触发线各家不同：Claude API 默认 150k 输入 token，最低 50k [A1][A2]；OpenClaw 按窗口 85% 或“窗口减回复空间”取小 [A19]。阈值应按模型窗口算，不能写死。
- 会丢的东西（官方承认）：被摘要范围里的图片、文档、抓过的网页 [A6]；system 消息里的指令 [A7]；早期的细节指令 [A15]。压太狠会丢以后才知道重要的细节 [A11]，而且事先很难知道哪些 token 以后要用 [A12]。
- 该留的：决定、约束、偏好要原样写 [A9]；先保召回再提精度 [A10]；OpenClaw 单列 Constraints（带来源）和 Unverified [A20][A21]，用户原话逐字保留 [A22]；Codex 给保留的用户消息设了 20k token 预算常量 [A17]，提示词要求写约束和偏好 [A18]。磁盘上的规则文件压缩后重新读入 [A14]。
- 怎么查约束没丢：没查到官方给的自动校验方法。可用探针题（召回、产物、续做、决定四类，厂商做法）[A29]。但“规则还在摘要里”不等于“会遵守” [A25]，所以评测要看行为是否违规 [A24][A26]。
- 别人踩过的坑：
  - 带工具时模型在摘要步骤里调工具，摘要为 null [A4]；此时应保留原消息 [A5]，OpenClaw 同样失败即不写检查点 [A23]。
  - 反复“摘要的摘要”把用户决定全丢了 [A27]。
  - Codex 压缩后忘规则、进度倒退 [A28]。
  - 等超过窗口才压就压不了 [A8]。
  - 服务端压缩不能换摘要模型 [A3]；OpenAI 的压缩项不可读、不可审 [A16]。
- 结论：摘要是派生视图，原文必须还在（持久会话日志）[A13]。

### Q2 大工具结果落文件、按需读
- 官方数字：Claude Code Bash 约 30k 字符内联，超出存文件并给 2k 字符预览 [B1]；MCP 默认上限 25k token [B3]；Managed Agents 超过 100k 字符（约 25k token）落文件 [B4]。
- 旧结果清理：Claude API 默认 100k token 触发 [B5]；OpenClaw 触发线 max(50000, 窗口×0.3) [B10]。工具结果清理是最轻的一档 [A31]。
- 原则：可还原（留路径/指针）[B8][B9]。
- 坑：清理会让提示缓存前缀失效，要成批清，不要每轮清一点 [B6]；Claude Code 对失败命令只给首尾节选、没有文件路径，中间内容就找不回 [B2]。
- 效果数字只有厂商自评：100 轮搜索任务省 84% token [B7]。

### Q3 子 agent 最小上下文、交回什么
- 默认从干净上下文起步 [C4][C5]；派活写清目标、输出格式、工具和来源、边界 [C2]；fork 代替不了清楚的任务说明 [C5]。
- 交回：提炼后的结论，常见 1,000-2,000 token [C1]；大产物落盘只传引用 [C3]。OpenClaw 给结果块设 160,000 字符总上限（这是兜底上限，不是推荐长度）[C6]，状态取运行时而不是模型自述 [C7]。
- 成本：多 agent 约 15 倍于聊天 [E18]。
- 没查到：比“1,000-2,000 token”更正式的官方长度规定。

### Q4 跨多个窗口接力
- 只靠压缩不够 [D1]。做法：进度文件 + 功能清单（用 JSON，不易被模型乱改）[D2] + git；端到端验证过才标完成 [D5]；汇报进度要对照本次工具结果 [D6]；干活和验收分开 [D4]。
- 也可以直接开新窗口、让模型从文件系统找回状态 [D3]；会话日志可按位置取回 [A13]；压缩和记忆并用 [A30]。
- 坑：压缩不一定把下一步讲清楚 [D1]；进度倒退 [A28]。

### Q5 记忆存什么、谁能写、防猜测当事实、防投毒
- 记忆是上下文，不是强制配置；硬限制要用 hook/审批 [E1][E3]。装入要有上限（Claude Code：200 行或 25KB）[E2]。
- 防猜测当事实：只记有证据的 [E5]，允许什么都不记 [E6]，区分“验证过/用户说的/推断的” [E7]。
- 防投毒：按来源分类且不可被文字改写 [E8]；回合里用过外部内容，之后写的算不可信 [E9]；Codex 可让这类会话不生成记忆 [E4]；整合 agent 无网络无审批 [E19]；参考资料只读挂载 [E20]；不把 agent 自己的输出自动灌回 [E12]；未验证的过期 [E13]；抹秘密 [E21]。
- 模型：Codex 记忆提取、整合可单独指定模型 [E22]。
- 别人踩过的坑：
  - 自动提取 1 万条里 97.8% 是垃圾 [E14]，召回内容又被提取、自我放大 [E15]。
  - agent 自己写进 CLAUDE.md 的话变成“用户授权” [E16]。
  - 官方警告默认可写的记忆库会被提示注入污染 [E11]；OpenClaw 自认不检查 MEMORY.md 里的植入指令 [E10]。
  - 一次恶意写入长期生效 [E17]；记忆系统在提取/更新阶段累积幻觉 [H6]。
  - Mem0 新算法改为只追加、不更新不删除 [H5]——对“更正和遗忘”不利，不宜照抄（这后半句是我的判断）。

### Q6 FTS5 够不够、什么时候要向量、中文怎么搜
- unicode61 把连续的字母/数字类字符当一个 token [F1]。汉字属 L 类，所以一整段连续汉字是一个 token——这是按规则推出来的，FTS5 文档没有专门提中文。
- trigram 全文查询少于 3 字匹配不到 [F2]；LIKE/GLOB 不满足长度要求时全表扫描 [F3]。
- **本机实测**（不是网页引文；/usr/bin/sqlite3 3.51.0，内存库，文本“我们决定删除记忆的时候要同步清理索引”）：unicode61 下 MATCH '记忆' 为 0 条、'记忆*' 为 0 条、'我们*' 为 1 条；trigram 下 MATCH '记忆'（2 字）为 0 条、'删除记' 为 1 条、LIKE '%记忆%' 为 1 条。
- 别人怎么做：OpenClaw 默认 unicode61、可选 trigram [F4]，中日韩查不到整词时按字面串重试 [F5]；第三方扩展 simple [F8]。rusqlite 自带的 SQLite 开了 FTS5 [F10]。
- 坑：日文查询多一个助词就零结果 [F6]；unicode61 在拉丁字母与汉字之间不切词 [F7]。
- 向量：LongMemEval 上稠密召回明显好于 BM25 [F9]，但那是英文对话数据。没查到中文上 FTS5 与向量的直接对比数字。所以“只用全文索引够不够”对我们的数据是**拿不准**，要用自己的中文查询测。

### Q7 更正和删除的传播
- 存储层：FTS5 删行后旧索引项还在库文件里，可还原 [G1]；只开 PRAGMA secure_delete 不够，影子表仍可能有痕迹 [G2]（要另开 FTS5 的 secure-delete 选项）；external content 表的一致性自己负责 [G3]。
- 派生层：只删原文，约 20% 实例仍能从派生摘要恢复 [G15]；删源后受控摘要记忆里 55-75% 秘密可直接问出 [G13]；按依赖关系删掉或重建派生记忆，可消除观察到的原样找回 [G14]。
- 谁做到了、限制是什么（没有一家声称完全做到）：
  - OpenClaw 有按来源 forget，任一来源命中整条删 [G17]；但不删原始会话记录和手写改动 [G4]，预览为空不代表没残留 [G5]。
  - Claude Managed Agents：删记忆不删历史版本 [G6]。
  - ChatGPT：删对话不一定删记忆 [G7]，删掉的记忆日志最多留 30 天 [G18]。
  - Claude.ai：已进入某个对话的文字还留在那个对话里 [G8]。
  - Codex：让整合模型按被删来源删条目（靠模型执行）[G9]，有悬空引用没人拦的 issue [G10]；重置 git 基线前先删 diff 文件 [G16]。
  - Graphiti 出过两个方向的 bug：删不干净 [G11]、删过头 [G12]。
- 压缩还会让检索变差，无损改写也救不回 [H8]。

### Q8 会话搜索
- OpenClaw：按词搜，只含用户和助手文字 [F11]，中日韩有字面串回退 [F5]。
- Claude Code：会话选择器按输入过滤，可扩到本机全部项目 [F12]。
- Claude.ai 旧版记忆：RAG 工具调用 [F13]。
- Managed Agents：持久日志按位置切片取回 [A13]。
- 坑：只索引 LLM 摘要的实现会漏掉正在进行和摘要失败的会话 [F14]。应索引原文。

### Q9 怎么评测
| 数据集 | 许可证 | 能测什么 | 注意 |
|---|---|---|---|
| LongMemEval | MIT [H12] | 知识更新、拒答等 [H1] | 英文 |
| LongMemEval-V2 | Apache-2.0 [H13] | 本次没细读题型 | 英文 |
| MemoryAgentBench | MIT [H14] | 含选择性遗忘 [H7] | 英文 |
| HaluMem | CC BY-NC-ND [H15] | 提取/更新/问答各阶段幻觉 [H6] | 非商业、禁改编 |
| LoCoMo | CC BY-NC [H11] | 十段长对话 [H3] | 非商业；缺知识更新测试（竞争厂商指称）[H4] |
- 长上下文整段读 LongMemEval_S 掉 30%-60% [H2]。
- 厂商分数不可直接比：Mem0 称 Zep 是 58.44% [H9]，Zep 更正后自报 75.14% [H10]。
- 压缩评测：探针题 [A29] + 约束违反率 [A24][A26]。

## 三、给我们的建议（只做 Phase 1.5 需要的）

1. **日志是唯一事实源，压缩只追加不改写。**
   - 选：Compactor 产出一条“摘要事件”（覆盖的事件范围、所用模型、摘要正文），模型看到的是派生视图；失败、为空、超时就什么都不写、沿用原历史。
   - 为什么：丢弃不可逆且难预知以后要什么；原文在就能找回。
   - 不选：以厂商服务端压缩为主——不能换模型、带工具时可能返回 null、OpenAI 的结果不可读。可以以后作为某个 Provider 的可选实现。
   - 依据：A12 A13 A3 A4 A5 A16 A23。

2. **压缩模型单独配置。** 压缩、记忆提取各自可指定模型（默认跟随当前模型），和工作流每步换模型用同一套选择逻辑。
   - 不选：写死跟主模型——想省钱或降级时改不了。
   - 依据：A3 E22。后半句（同一套逻辑）是设计判断。

3. **三层减负，按顺序。** ①工具结果超限时在产生处落文件：内联上限可配（起步约 30k 字符）、给约 2k 字符预览和路径，失败结果也给路径；②成批清理旧工具结果、保留最近 3 次；③再做摘要，线按模型窗口算（起步 80-85%）。
   - 不选：直接整段摘要（最贵、丢得最多）；每轮清一点（反复打掉缓存）。
   - 依据：B1 B2 B4 B5 B6 A31 A19 B8。起步数字需用自己的数据调，**拿不准**。

4. **摘要用固定栏目，用户原话不进摘要模型改写。** 栏目：目标、用户原话（逐字，超长给指针）、约束和决定（带事件号）、确切标识符、未验证、下一步。下一次压缩从日志重取用户原话和约束，不在上一份摘要上再摘要。
   - 不选：一句“请总结”的自由摘要。
   - 依据：A9 A20 A21 A22 A17 A27。

5. **约束分两类处理。** 软约束：钉住，压缩后从磁盘/日志原样重新注入；硬约束（不许删、不许发、花钱）：放审批和沙箱里拦，不靠提示词。
   - 为什么：规则还在上下文里照样可能违反。
   - 不选：只靠摘要保留；也不做“每次压缩后再叫一个模型审摘要”（过度工程，且查不到行为违规）。
   - 依据：A14 A24 A25 E1。

6. **子 agent：默认干净上下文，交回短结论加引用。** 任务说明四项（目标、输出格式、可用工具/来源、边界）；回传 = 最终回答（目标 1-2k token）+ 产物路径；超硬上限截断并指向子会话；状态由运行时给；子 agent 的话不带任何授权。fork 父上下文留作显式选项。
   - 不选：默认继承全部历史（贵、污染）。
   - 依据：C1-C7 E18。硬上限取多少**拿不准**。

7. **长任务接力靠磁盘状态。** 任务清单（JSON，带“是否验收通过”）+ 进度笔记 + git（编程场景）+ 一个按事件号读日志的工具。清单的“通过”只能由验收步骤写。
   - 不选：只靠压缩接力。
   - 依据：D1-D6 A13。其中“只能由验收步骤写”是设计判断。

8. **记忆先做“少而可查”。** 可读的 Markdown 文件；每条带来源事件号、来源类别（owner/agent/untrusted/system，由运行时填，不由模型填）、状态（验证过/用户说过/推断）、修改时间；回合里碰过网页等外部内容后写入的一律 untrusted，不当指令注入；召回进上下文的内容打标记，不再被提取。1.5 只做显式写入（加压缩前提醒记一次），后台自动提取和“做梦”整合先不做。
   - 不选：全自动提取——实测垃圾率和自我放大问题严重；向量库记忆产品（Mem0/Zep/Letta）——多一套服务，且分数有争议。
   - 依据：E5-E9 E12 E14 E15 E16 H5 H6 H9 H10。“先不做后台整合”是取舍判断。

9. **遗忘要从第一天记血缘，且要先解决“只追加”和“删除”的冲突。**
   - 选：摘要事件、记忆条目、索引行都记来源事件号；`forget` 先 dry-run 出清单；对日志做一个显式的“涂抹”操作（原子重写文件，保留事件号，正文换成墓碑）；派生物删掉后从剩余来源重建，不让模型去“改掉那几句”；索引开 FTS5 secure-delete 和 PRAGMA secure_delete，或直接删库重建；报告里写明管不到的地方：备份、导出、git 历史、模型厂商日志。
   - 不选：只加“已删除”标记（内容还在盘上）；让模型按提示删（有悬空引用、删过头）。
   - 依据：G1-G5 G10-G17。**需要拍板**：是否接受日志可被涂抹；备份里的旧内容保留多久。

10. **搜索：FTS5 trigram + 短词回退，索引原文，可随时重建。** 查询拆词；3 字及以上走 MATCH，1-2 字走 LIKE/子串扫描（单用户量级可接受，这点**拿不准**、要测）；工具说明要求模型传短关键词而不是整句；结果带事件号、时间、项目、角色，可按事件号取上下文。工具结果默认也可搜但排序靠后（**拿不准**）。
    - 不选：默认 unicode61（中文词搜不到）；1.5 就引入分词扩展（多一个 C/C++ 依赖和词典）；只索引摘要。
    - 依据：F1-F7 F10 F11 G3 本机实测。

11. **向量检索先不做，只留接口。** 先建一套自己的中文查询集测召回，不达标再加。
    - 为什么：英文基准上稠密召回确实更好，但没有中文对比数字，加向量要嵌入模型、索引和删除传播三样。
    - 依据：F9 G1。**拿不准**。

12. **评测做成小而硬的回归集。** ①压缩后探针题；②压缩后是否违反约束；③忘掉某来源后能否再问出；④中文 1/2/3 字以上搜索召回；外部数据集用 LongMemEval（MIT）。
    - 不选：拿 LoCoMo/HaluMem 进商用 CI（非商业许可）；引用厂商排行榜当依据。
    - 依据：A24 A25 A29 G13 H1 H11 H12 H15 H9 H10。

## 没查到
- FTS5 官方文档对中文的专门说明（限制是从分词规则推出的）。
- OpenAI 压缩保留/丢弃什么、默认阈值。
- 官方给出的“压缩后自动校验约束没丢”的方法。
- 中文长期记忆或压缩的公开评测集（本次没有专门检索到，不代表没有）。
- 中文上 FTS5 与向量检索的对比数字。
- 任何一家声称“删除能完整传播到所有派生物和备份”。
- 子 agent 回传长度的正式规定（只有工程博客里的 1,000-2,000 token）。
