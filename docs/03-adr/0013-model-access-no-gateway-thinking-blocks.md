# ADR-0013 模型接入：两种协议直连、不加网关、思考块规则

## 状态和日期
- 已定，2026-12-10。
- 生效：Phase 1（第 16 节第 5 步接真模型，第 8 步加第二种协议和中途换模型）。

## 背景
1. 要用真模型做完任务（R1-1），要两种协议、会话中途能换模型（R1-12、A7）。
2. 默认不往外发任何东西，只连配置里写的地址（R1-14、SEC8）。
3. 各家有怪癖：思考内容怎么回传、用量口径、错误码、上下文超长怎么报，都不一样。怪癖要写成数据，不写进代码分支（5.7）。
4. 路由（选模型、挂了换谁）不进内核和运行时（N19、第 10 节）。
5. 便宜模型写实现：`compat` 的键不封闭，就会各自临时造键（extensibility 第 10 条）。
6. 用量口径一旦写进 golden 日志就改不动（extensibility 第 9 条）。

## 决定
### 1 两种协议（STD1）
- `openai_compat`：`/chat/completions`，SSE。`anthropic`：`/v1/messages`，SSE。
- 重试在 Provider 里做：退避，认取消。只在同一个条目内、只对 `Transient`、`Overloaded` 重试；次数和退避写在 spec `07-std-providers.md`。重试不是内核的事（T4）。
- 重试的提示（4.2、STD1）：Provider 每次要重试前经增量出口报 `ModelDelta::Retry{attempt, class, delay_ms}`。运行时做两件事：给诊断出口（`Diagnostics`，RT1）写一行；发一条 `Progress::Warning`，原文 `model call failed (<class>); retrying in <秒，一位小数>s (attempt <n>)`，`<class>` 用 `FailClass` 序列化出来的名字。不落盘。理由：各种前端不开 `--debug` 也看得到“在重试”，不像卡死。
- HTTP 结果按一张固定的表归到 `FailClass` 里除 `Prepare` 外的七类：`ContextOverflow | Transient | Overloaded | Auth | Invalid | Refused | Cancelled`。`overflow_pattern` 命中的归 `ContextOverflow`。表的内容写在 spec `07-std-providers.md#failclass`。六个额度类的错误码（`contract_spend_limit_reached`、`credit_balance_exhausted`、`organization_spend_limit_exceeded`、`project_spend_limit_exceeded`、`api_key_spend_limit_exceeded`、`organization_usage_limit_exceeded`）归不重试的 `Auth`：它们走的是 429，不在表里会被当成限流白白重试。DeepSeek 的 `finish_reason = "aborted"`（生成被打断）报 `Overloaded`（信息 `the model stopped: aborted`），半截回答不当正常结束交出去。
- 模型因为上下文窗口用完而中断（Claude 的 `stop_reason = "model_context_window_exceeded"`；别家对应的报错或 `overflow_pattern` 命中）：Provider 一律报 `FailClass::ContextOverflow`，这次不完整的输出不落日志，用量照记；内核按 T4 强制压缩再重试。`StopReason` 不加新值；输出长度到顶（`max_tokens`、`length`）仍是 `MaxTokens`（第 6 节）。
- 回来的 `served_by` 记实际应答的模型。
- SSE 解析自己写：`provider/sse.rs`，带单条事件大小上限（D3）。
- HTTP 用 reqwest 0.13.5，`default-features = false`，开 `rustls`、`stream`、`json`、`socks`（D5）。`socks` 不带新依赖，lockfile 不变。TLS 库编不过时的退路见 ADR-0022。
- 建 HTTP 客户端（STD1 的 D5、5.7）：
  - agent-std 里建客户端只有一个函数，两种协议都用它；每个模型条目建一个客户端。
  - 代理：认标准的代理环境变量（`HTTPS_PROXY`、`HTTP_PROXY`、`ALL_PROXY`、`NO_PROXY`），这是 reqwest 的默认行为，不另写代码；HTTP 代理和 SOCKS 代理都认。`base_url` 的主机是本机回环地址（`localhost`、`127.0.0.0/8`、`::1`）时，建客户端时 `no_proxy()`，它是整个客户端的开关，不是按目的地的。
  - 根证书用系统的。没有系统根证书时（精简容器）客户端建不出来，连发往本机 `http://` 地址的也一样：Provider 报一句固定的英文，说明装 `ca-certificates` 或设 `SSL_CERT_FILE`（原文由 `07-std-providers.md` 定）；Phase 1 的 `doctor` 有一项 `tls`。
  - 超时三个，都能在模型条目里配（毫秒）：建连接、等响应头、流里两次收到字节之间的空闲。键是 `timeouts = { connect_ms, headers_ms, idle_ms }`，默认 5000、600000、300000，0 是不设上限（5.7）。
  - 服务器给的 `retry-after` 传到重试逻辑；退避时长的计算是纯函数，用暂停的时钟单测。
- 模型请求带统一的思考强度档位 `off | low | medium | high`，各 Provider 按 `compat` 换成那一家的参数（RT1b）。`Off` 关不掉思考的地方取能发的最低档：`anthropic` 发 `output_config.effort = "low"`；`openai_compat` 的 `thinking_format = "openai"` 发 `"reasoning_effort": "low"`（不发时服务器的默认是中档，比 `Low` 还高）；`thinking_format = "deepseek"` 发 `"thinking": {"type": "disabled"}`。
- 发之前按厂商整形（`provider/shape.rs`）：加缓存标记、丢别家的思考块；图片块发不出去的，换成一行固定的占位文字，不让整次调用失败（4.5 第 5 步，规矩见下面第 7 节“图片”）。
- 非 `Ok` 的工具结果（`Error`、`Denied`、`Skipped`、`Unknown`），协议里有 `is_error` 的，四种都置真；`Denied`、`Skipped`、`Unknown` 另在最前面加一行固定的英文（4.5 第 4 步，原文见 ADR-0009）。

### 2 模型条目（5.7，`models.toml`，严格：不认识的键报错）
```toml
[models.deepseek]
vendor = "deepseek"
protocol = "openai_compat"
id = "<厂商的模型 id>"
base_url = "https://api.deepseek.com"
key = { env = "DEEPSEEK_API_KEY" }        # Phase 3：{ vault = "名字" }
window = 0                                 # 上下文窗口
price = { input = 0, output = 0, cache_read = 0, cache_write = 0 }   # 每百万 token，微元
caps = { images = false, parallel_tools = true, thinking = true }
compat = { thinking_replay = "all" }       # 这家的怪癖写成数据；键是封闭清单（G8）
options = { }                              # 原样带给厂商
```
- G8 `compat` 是封闭的键清单，一共六个键（骨架的 `Compat` 正好是这六个），不认识的键报错。挑的时候对过 pi 的 openai-completions compat：用得上的并进了下面的 `thinking_format`、`stream_usage`，别的不收（逐个的理由在 spec `07-std-providers.md`）：
  - `headers`：额外的请求头，值可写 `{env="名字"}`。
  - `thinking_replay = "all" | "last_turn" | "none"`：历史里的思考块回给厂商的范围。
  - `overflow_pattern`：判“上下文超长”的正则，给错误码不标准的厂商用；用 `regex`（线性时间，第 18 节）。读配置时就检查它能不能编译，编不过是配置错误（写错的正则不能悄悄失效）。
  - `thinking_format = "openai" | "deepseek" | "none"`：`openai_compat` 的思考参数和 `reasoning_content` 的写法，不写是 `openai`。
  - `stream_usage`：`openai_compat` 发不发 `stream_options.include_usage`，不写是发。
  - `prefix_mismatch = "drop_block" | "error"`：只有 `anthropic` 协议看（见第 6 节“思考块的前缀检查”）。
- 模型条目另有两样可选的：`timeouts = { connect_ms, headers_ms, idle_ms }`（默认 5000、600000、300000）；`price.above = { prompt_tokens, input, output, cache_read, cache_write }`：一次调用的提示 token（输入加缓存读、缓存写）大于 `prompt_tokens` 时，这一次调用四项都按这一档算。理由：有的模型提示超过一个门槛就整次按高价算，不建这一档，大提示时花费会少算几倍，预算上限就不准了；按时段打折不建模，多算在安全一侧（5.7）。

### 3 接别的模型的三档（第 5.7 节的 X）
1. 只写配置：任何 OpenAI 兼容或 Anthropic 兼容的地址，包括本机起的网关或本地模型服务。
2. 外面放一个网关，把别的协议转成这两种。
3. 写一个新的 Rust Provider。

- D8 本项目不自带网关，三档接法不变。以后要网关先看 Bifrost，其次 LiteLLM。
- OpenRouter、LiteLLM 代理、Bifrost 这类网关都算第一档：只写配置，当成一个 OpenAI 兼容协议的模型条目（`base_url` 指过去），不写代码。harness 不内置、不依赖任何网关。
- 跨条目的路由和故障切换 harness 不做：会话中途换厂商会丢思考块和缓存（D7），自动切换等于悄悄降质量。要的话两条路：外面放网关（`served_by` 会记下实际是谁答的）；或者以后写一个“按顺序试几个条目”的 Provider 实现，在 Provider 表里加一行，不动内核。用户手动换模型一直可以（N22）。

### 4 用量（R12）
- `input_tokens` 只算不走缓存的；`cache_read`、`cache_write` 单列；`output_tokens` 含思考。
- 花费由 Provider 按 `served_by` 对应的模型条目的价格算，找不到用请求的条目；提示 token 超过 `price.above.prompt_tokens` 的那次调用按第二档算。
- 用量和花费只有一个出处：`provider/usage.rs` 的纯函数 `usage(model, entry, models, reported_id, tokens)` 和它调的 `cost_micros(price, tokens)`。两种协议的流解析只从各自的事件里取四个 token 数和回答里报的模型 id，再调它。理由：原来两种协议的流解析各算一遍，口径会分叉。

### 5 思考块（D6、D7）
- `Thinking { text, sig, provider }` 只存有明文的思考块；Anthropic 的 `redacted_thinking` 存成 `Opaque { provider, data }`，`data` 是厂商给的那个对象原样（3.2）。两种块的 `provider` 都记产生它的模型条目名。
- 发请求时三条都满足才回放（D7）：记下的条目在现在的模型表里还查得到；它和当前条目的 `protocol`、`base_url` 都相同；当前条目的 `thinking_replay` 允许。否则这个块不发（整块丢掉，不转成文字）。`Opaque` 也按这三条判断，回放时原样发回、在消息里的位置不变。
- 同一家换了一个模型，厂商收不收别的模型的思考块：写 `07-std-providers.md` 的人按官方文档核实，核实不了的记进 `docs/00-assumptions.md`。
- DeepSeek（`thinking_format = "deepseek"`）要求历史里每一轮都有 `reasoning_content` 时：思考未关闭（`effort` 不是 `Some(Off)`）的请求给缺 `Thinking` 的助手消息补空 `reasoning_content`，不因缺块而关闭思考（D7）。
- DeepSeek：走 OpenAI 格式的端点；模型名 `deepseek-flash`、`deepseek-v4-pro`；每条助手消息的 `reasoning_content` 存成 `Thinking` 块；请求里带工具时全部带回（`thinking_replay = "all"`）。

### 6 思考块的前缀检查（G8 的 `prefix_mismatch`）
- Claude 5.5 这一代的思考块绑在它前面的全部内容上（`system`、`tools`、之前每条消息），前面变了，带着这些思考块的请求可能被 400 拒掉，会话就调不通了。
- 模型条目的 `compat.prefix_mismatch = "drop_block" | "error"`，只有 `anthropic` 协议看，不写就什么都不发。写了这个键并且 `caps.thinking` 为真时，请求带上 `anthropic-beta: thinking-binding-controls-2026-08-01` 和 `thinking.block_binding.prefix_mismatch_behavior`；`headers` 里另有 `anthropic-beta` 时用逗号接在一起。
- 内置的三个 Claude 条目写 `"drop_block"`：对不上的思考块由厂商丢掉，请求照常成功，模型少了那一段推理。`"error"` 给测试用。
- 我们这边会变前缀的情况有四种：压缩；图片窗口滑动（第 7 节）；内容被擦除或读不到；重新打开会话时系统提示词或工具表变了。除此之外视图只在末尾增长（I7）。
- 没有采用“自己算出压缩前的思考块不回放”：那要让 Provider 知道压缩事件的 seq（动内核的视图、参考模型和向量），而且只管得了压缩一种情况。
- 代价：厂商丢了哪些块我们看不到；回答里厂商报的“丢了哪些块”Phase 1 不解析，写进诊断留到以后（第 11 节：`ModelDelta` 加一个变体）。

### 7 图片（4.5 第 5 步）
- 字节从哪来：运行时在发调用前读好，放进请求的 `images`（`BTreeMap<String, Arc<Vec<u8>>>`，键是内容块的 hash）；模型条目的 `caps.images` 为真才读，读不到的不放。Provider 只看请求里的数据，不碰 Store；表里没有字节的图片同样换成占位文字。运行时这一侧由 `links.rs` 的 `LiveModelLink` 读，它自己带一个 `Blobs`。
- 发不出去的换成一行固定的占位文字 `[An image was here but could not be sent to this model.]`（原文在 spec `12-errors.md`），不让整次调用失败。发不出去指：模型条目不收图；类型不在该协议的类型表里或单张超过该协议的字节上限（`anthropic` 7500000 字节，`openai_compat` 20971520 字节）；从文件头认不出类型和宽高、认出来的类型和内容块记的不一样、任何一条边超过 8000 像素；不在这次请求的图片窗口里。
- 图片窗口：一次请求最多发 20 张，取最新的，按 10 张一跳（候选图片 `n ≤ 20` 全发；否则从 `((n - 1) / 10 - 1) × 10` 号开始）；窗口里再从新往旧按字节数加，加到超过 15000000 字节（编码前）的那一张和比它旧的都换占位。理由：厂商对张数多的请求像素上限更严，整个请求也有字节上限；截图循环里有用的是最新的图；按 10 张一跳是为了不每来一张新图就让厂商的缓存和后面的思考块失效一次；文件头认不出来或太大的图，厂商会拒掉整个请求。
- 文件头怎么认、窗口怎么选在 `provider/image.rs`：`image_info(bytes)` 读 PNG、JPEG、GIF、WebP 的文件头；`pick_images(sizes)` 选窗口。
- 内置的 DeepSeek 条目 `caps.images = false`，先不开图片。理由：`deepseek-flash` 能看图，但它的限制和上面的通用规矩不一样（一次 15 张及以上时每边最多 4096 像素、`assistant` 消息里不能有图）；`deepseek-v4-pro` 不收图片。按模型条目配图片的张数和像素上限留到以后（第 11 节：`compat` 加键）。

### 8 密钥（G11、SEC2）
- 模型的 key 只在 Provider 里用。Provider 把密钥从任何出错信息里抹掉。
- 测试：两种协议各用自己的头（`authorization`、`x-api-key`）：假服务器把这个头原样回显，日志和 `--json` 输出里不许出现密钥（第 16 节第 5 步）。

## 候选
| 方案 | 好处 | 代价 | 为什么没选 |
|---|---|---|---|
| A 前面固定放一个网关（LiteLLM 或 Bifrost） | 一个入口接很多家，自带回退 | 多一个进程和一份配置；默认不外发、断网测试都要把它算进去 | D8；路由不进本项目（N19）。网关算第一档，用户自己放就行；跨条目自动切换会丢思考块和缓存，等于悄悄降质量 |
| B SSE 用现成库（eventsource-stream 或 reqwest-eventsource） | 少写代码 | eventsource-stream 2022 年后没发版，源码里没找到单条事件上限；reqwest-eventsource 依赖 reqwest 0.12，会带进两份 reqwest | D3 |
| C 每家怪癖写进代码分支 | 不用定键清单 | 新厂商只能改代码，“只写配置”这一档就不成立 | 5.7、G8 |
| D 思考块全部丢掉 | 实现最简单 | DeepSeek 带工具时不回传全部 `reasoning_content` 直接 400；Anthropic 要求工具续接时思考块原样回传 | 两家的硬约束 |
| E 什么都不做（只接一种协议、键开放、不管思考块） | 最少的活 | R1-12、A7 过不了；上面 C、D 的问题都在 | 不可接受 |

## 理由和证据
1. DeepSeek 带 `tools` 时必须回传此前所有轮次的 `reasoning_content`，否则 400。证据：research-standards §6，已核（api-docs.deepseek.com，2026-12-10 读取）。
2. Anthropic 返回工具结果时，助手消息里的 thinking 块必须完整、未修改地回传，包括 `redacted_thinking`。证据：research-standards §7.1，已核。
3. 几家的用量口径不同：DeepSeek 的 `prompt_tokens` 含缓存命中，Anthropic 的 `input_tokens` 不含。证据：research-standards §6，已核；§7.1，已核（来自示例载荷）；extensibility 第 9 条。
4. `compat` 要封闭、要有 `headers`。证据：extensibility 第 10 条和场景 M1；基线 G8。
5. 网关的事实：Bifrost Apache-2.0、Go，响应带 `routing_info`；LiteLLM 除企业目录外 MIT，响应头带部署 id。证据：research-standards §8，已核。这是“以后先看谁”的依据，不是现在要引的依据。
6. eventsource-stream 0.2.3 最后发布 2022-02-17，源码里没找到单条事件缓冲上限；reqwest-eventsource 0.6.0 依赖 `reqwest ^0.12`。证据：research-rust §3，已核（crates.io 与源码）。
7. 重试放 Provider。证据：history `merged_checklist_and_rounds.md` 12-09 第十二问。
8. 密钥会被代理或网关回显进错误信息。证据：security F6；基线 G11。

## 后果
- 好：换厂商、加本地模型多数只改配置；花费按实际应答的模型算；思考块不会被发错厂商。
- 坏：SSE 解析和两种协议的流式拼装要自己写、自己测（D9 的假模型服务器要能分块、中途断、慢速）。
- 未核实、试跑时确认（D6、O9）：DeepSeek 上下文超长的报错长什么样（先用 `overflow_pattern` 兜）。原来一起列着的“一次回答能不能带多个工具调用”已经对着官方文档核实：能。
- 对后面 phase：Phase 3 的 key 换成 `{ vault = "名字" }`：P3-0 给 `KeyRef` 加 `Vault(String)`；宿主里实现 `Secrets` 的是 `VaultSecrets`（`agent-host/src/secrets.rs`，第 20 步的主干卡把宿主原来用的 `EnvSecrets` 换成它；原来写在 `keys.rs` 里，改成一个文件只归一步，N122），取出明文交给 Provider（只有 Provider 调 `Secrets::get`），明文在 Provider 里是普通的 `String`，用完就丢，HTTP 客户端里的那份副本清不掉；命令行用的 `EnvSecrets::get` 遇到它回 `Err(SecretError{message: "vault keys are only available in agentd"})`（P3-12，见 ADR-0018）。加密环境里的模型（attested 协议）卡在 Anchor 的 Q-G1-13（O4），第 22c 步做了才有，P3-0 不建它的桩（P3-I）。
- 撤回或改掉的旧决定：v1.1 `compat` 只有 `send_thinking_back` 一个键（extensibility 场景 M1 记录），改成 G8 的封闭清单。重试时给调用方什么提示原来没定，现在发 `Progress::Warning`（4.2）。
- 已知限制和代价：操作系统设置里配的代理（不是环境变量）不认（第 16 节 P0-6）；子进程的环境变量白名单也带代理变量，代理地址里带账号密码时模型跑的命令能读到（SEC2，见 ADR-0016）。
- 这一轮改掉的（先写原来的说法）：
  - reqwest 原来只开 `rustls`、`stream`、`json`，草稿里“`socks` 现在不开”没有采用。理由：不开的话，设了 `ALL_PROXY=socks5` 代理的机器上请求直接失败（N120）。
  - 代理、回环地址、根证书、三个超时、`retry-after` 原来都没写。理由：本机网关和假模型服务器都在回环地址上，设了代理的机器上这些请求不该送去代理（N120）。
  - G11 的回显测试原来只回显 `Authorization`；Anthropic 协议的密钥在 `x-api-key` 里，只测一种会悄悄什么都没测（N120）。
  - 4.5 第 5 步原来是“按模型能力丢图片”；现在换成一行占位文字。理由：图片现在能由工具和调用方直接存进来，一张发不出去的图片会让这个会话以后每一次模型调用都失败（N120）。
  - 图片字节怎么到 Provider：原来定的是“请求保持骨架的样子、Provider 自己想办法”；现在由运行时把字节读进请求的 `images`，Provider 不碰 Store。理由：照原来的写法 Provider 拿不到字节，图片发不出去。没有采用“请求里放一个 `blobs: Blobs`”：Provider 应当只看请求里的数据，测试不用起 Store，agent-std 的 Provider 也不用认识 Store 的错误（4.5、N122）。
  - Phase 3 的 `{ vault = "名字" }` 原来只在配置的注释里写了一句，谁取、怎么交给 Provider、命令行遇到怎么办都没写；现在写明（见上面“对后面 phase”，P3-12、N122）。
  - 图片的张数和大小：原来 `anthropic` 发前 100 张、`openai_compat` 张数不限，不查像素；现在一次最多 20 张最新的、总字节有上限、每张先从文件头认类型和宽高（第 7 节）。理由：一张厂商不收的图留在历史里，之后每次调用都失败（N122）。
  - `Off` 档在 OpenAI 写法下原来什么都不发；现在发最低档 `low`。理由：不发时服务器默认的中档比 `Low` 还高（N122）。
  - 六个额度类的错误码原来当限流反复重试；现在归不重试的 `Auth`。DeepSeek 的 `aborted` 原来当正常结束，现在报 `Overloaded`（N122）。
  - 用量和花费原来由两种协议的流解析各算一遍；现在由 `usage.rs` 的一个共用函数算。价格原来只有一档，提示超过门槛的那一档表达不了；现在加 `price.above`（5.7、N122）。
  - `compat` 原来另加三个键；现在六个，加 `thinking_format`、`stream_usage`、`prefix_mismatch`。`overflow_pattern` 原来没说什么时候检查，现在读配置时就编译检查，写错的正则不能悄悄失效。超时的键名和默认值原来交给 spec 定，现在是 `timeouts` 的三个键（5.7、N122）。
  - 思考块的前缀检查是新加的：原来不知道 Claude 5.5 这一代的思考块绑着前缀，压缩之后带着旧思考块的请求可能被拒（G8、N122）。
  - 文件：模型接入原来每种协议的活都在一个文件里；现在加四个文件 `http.rs`（建客户端、发请求）、`shape.rs`（按厂商整形）、`anthropic_stream.rs`、`openai_stream.rs`（两种流解析），后来又加 `image.rs`、`usage.rs`，各归一张卡。理由：一个文件装不进一张卡（第 17 节、N122）。
  - 这一批（`prefix_mismatch`、图片窗口、`Off` 档、额度类错误码、`aborted`、共用的用量函数）是晚发现的：模型接入的 spec 第一波没有逐条对着三家官方文档核过，事后逐条核对时才查出来（N122）。
- 原来交回架构师的四条，基线已答：思考块回不回放按 D7 的三条判断（条目还查得到、`protocol` 和 `base_url` 相同、`thinking_replay` 允许），不看 `vendor`；`redacted_thinking` 存成 `Opaque`（3.2）；上下文窗口用完一律报 `ContextOverflow`，`StopReason` 不加新值（第 6 节）；`compat` 的键名 G8 已列出，一共六个（见上面第 2 节）。

## 没定的
没有。原来那一条（G8 说取 pi 的 compat 里“用得上的”键，具体键名没列）已由基线 G8 定：`compat` 是封闭的六个键（见上面第 2 节），对过 pi 的 openai-completions compat，用得上的并进了 `thinking_format`、`stream_usage`，别的不收（5.7、N122）；骨架的 `Compat` 正好是这六个键。

## 什么时候重新考虑
1. 需要的回退、负载均衡用外面的网关解决不了，必须进进程时：先考虑“按顺序试几个条目”的 Provider 实现，在 Provider 表里加一行，不动内核。
2. 有一家厂商的怪癖不能用 `compat` 的封闭键表达时（先加键，加不了就写新 Provider）。
3. 试跑确认 DeepSeek 上下文超长的报错和现在的写法不符时（O9）。
4. Phase 3 要接加密环境里的模型时（Q-G1-13 有结论）。
