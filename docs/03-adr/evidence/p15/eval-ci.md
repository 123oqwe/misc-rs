# eval-ci：怎么证明 agent 底座可靠 + 怎么把 CI 钱降到最低

打开日期：2026-12-22。页面没写日期的，一律记作“页面未标日期，2026-12-22 打开”。

## 一、事实表

| 编号 | 事实 | 网址 | 原句（逐字） | 日期/版本 | 和哪个问题有关 |
|---|---|---|---|---|---|
| F1 | 每个 job 不足一分钟向上取整 | https://docs.github.com/en/billing/reference/actions-runner-pricing | "GitHub rounds the minutes and partial minutes each job uses up to the nearest whole minute." | 页面未标日期 | 1,2 |
| F2 | 标准 runner 单价：Linux x64 2核 $0.006/分，arm64 2核 $0.005，slim 1核 $0.002，Windows $0.010，macOS $0.062 | 同上 | "Linux 2-core (x64) \| `actions_linux` \| $0.006"；"Linux 2-core (arm64) \| `actions_linux_arm` \| $0.005"；"macOS 3-core or 4-core (M1 or Intel) \| `actions_macos` \| $0.062" | 页面未标日期 | 1 |
| F3 | 更大 runner：Linux x64 4核 $0.012、8核 $0.022、16核 $0.042；arm64 4核 $0.008、8核 $0.014；macOS 12核 $0.077 | 同上 | "Linux 4-core \| `linux_4_core` \| $0.012"；"Linux 4-core \| `linux_4_core_arm` \| $0.008" | 页面未标日期 | 1 |
| F4 | 更大 runner 只给 Team / Enterprise Cloud 的组织；公开仓库用它也收费 | 同上 | "Larger runners are only available for organizations and enterprises using the GitHub Team or GitHub Enterprise Cloud plans."；"Larger runners are not free for public repositories." | 页面未标日期 | 1 |
| F5 | 现在的免费额度是“金额”不是固定分钟：Free $12、Pro $18、Team $18、Enterprise $300；artifact Free 500MB / Pro 1GB；缓存每仓库 10GB | https://docs.github.com/en/billing/concepts/product-billing/github-actions | "The included compute usage is expressed as a monetary amount, not a fixed number of minutes or other usage units."；"\| GitHub Free \| 500 MB \| $12 USD \| 10 GB \|" | 页面未标日期 | 1 |
| F6 | 自托管 runner 和公开仓库的标准 runner 免费，不扣额度 | 同上 | "The following usage remains free independently and does not reduce the included compute usage: * Standard GitHub-hosted runners in public repositories. ... * Self-hosted runners." | 页面未标日期 | 1 |
| F7 | 2025-12-16 曾宣布自托管每分钟收 $0.002（原定 2026-03-01），后来推迟；页面没给新日期 | https://github.blog/changelog/2025-12-16-coming-soon-simpler-pricing-and-a-better-experience-for-github-actions/ | "We’re postponing the announced billing change for self-hosted GitHub Actions to take time to re-evaluate our approach." | 2025-12-16（后有更新） | 1 |
| F8 | 超额存储单价：artifact $0.25/GB/月，缓存 $0.07/GB/月；artifact 按小时累计，删掉也不退已累计的 | https://docs.github.com/en/billing/concepts/product-billing/github-actions | "Shared storage (artifacts and GitHub Packages) \| $0.25 USD"；"Actions cache \| $0.07 USD"；"does not remove charges already recorded for the time the storage existed." | 页面未标日期 | 1 |
| F9 | 没绑支付方式时，额度用完就直接停 | 同上 | "If your account does not have a valid payment method on file, usage is blocked once you consume the included compute usage." | 页面未标日期 | 1,2 |
| F10 | 私有仓库标准 runner 规格：ubuntu-latest 2核8GB；arm64 `ubuntu-24.04-arm` 2核8GB 可用；macos-latest 是 3核 M1 7GB | https://docs.github.com/en/actions/reference/runners/github-hosted-runners | "Linux 2 8 GB 14 GB arm64 ubuntu-24.04-arm , ubuntu-22.04-arm , ubuntu-26.04-arm"（表格去标签后） | 页面未标日期 | 1 |
| F11 | ubuntu-slim（1核、容器）超时 15 分钟，不适合重型构建 | 同上 | "The job timeout for single-CPU runners is 15 minutes."；"They are not suitable for typical heavyweight CI/CD builds." | 页面未标日期 | 1,2 |
| F12 | 并发上限：Free 计划总并发 20 个 job，macOS 最多 5 个 | https://docs.github.com/en/actions/reference/limits | "\| Standard GitHub-hosted runner \| Free \| 20 \| 5 \| Not applicable" | 页面未标日期 | 2 |
| F13 | job 默认超时 360 分钟 | https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax | "The maximum number of minutes to let a job run before GitHub automatically cancels it. Default: 360" | 页面未标日期 | 2 |
| F14 | concurrency 默认只保留一个 pending；`cancel-in-progress: true` 取消正在跑的；新的 `queue: max` 最多排 100 个，不能和 cancel-in-progress 同用 | https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency | "To also cancel any currently running job or workflow in the same concurrency group, specify `cancel-in-progress: true`."；"The combination of `queue: max` and `cancel-in-progress: true` is not allowed" | 页面未标日期 | 2 |
| F15 | 整个 workflow 被 paths/分支/提交信息过滤掉时，必过检查停在 Pending，挡合并 | https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/collaborating-on-repositories-with-code-quality-features/troubleshooting-required-status-checks | "Associated checks stay in a \"Pending\" state and block merging \| Avoid requiring workflows that can be skipped." | 页面未标日期 | 2 |
| F16 | job 级 `if` 跳过算 Success；依赖的 job 失败导致下游跳过时，下游“可能不挡合并” | 同上 | "A job is skipped by a conditional ... The job reports \"Success\""；"The dependent job is skipped and may not block merging \| Use `always()` with `needs` for required checks that depend on other jobs." | 页面未标日期 | 2 |
| F17 | success / skipped / neutral 都算通过 | 同上 | "Successful check statuses are `success`, `skipped`, and `neutral`." | 页面未标日期 | 2 |
| F18 | 必过检查必须在过去 7 天内在本仓库成功跑过 | 同上 | "A required status check must have completed successfully in the chosen repository during the past seven days." | 页面未标日期 | 2 |
| F19 | paths 过滤还有上限坑：diff 超 3000 文件且匹配文件不在前 3000 个时 workflow 不跑 | https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax | "If the generated diff contains more than 3,000 files and the files the workflow filter matches are not in the first 3,000 returned by the filter, the workflow will **not** run." | 页面未标日期 | 2 |
| F20 | merge queue 只给“组织拥有的公开仓库”或“GHEC 组织的私有仓库” | https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-a-merge-queue | "Pull request merge queues are available in any public repository owned by an organization, or in private repositories owned by organizations using GitHub Enterprise Cloud." | 页面未标日期 | 2 |
| F21 | 用 merge queue 必须让 workflow 响应 `merge_group` 事件，否则必过检查报不上来 | 同上 | "You **must** use the `merge_group` event to trigger your GitHub Actions workflow when a pull request is added to a merge queue." | 页面未标日期 | 2 |
| F22 | 分支保护 / 规则集：Free 只在公开仓库可用；私有仓库要 Pro/Team/GHEC | https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches ；https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets | "Protected branches are available in public repositories with GitHub Free and GitHub Free for organizations. Protected branches are also available in public and private repositories with GitHub Pro, GitHub Team, GitHub Enterprise Cloud" | 页面未标日期 | 2,7 |
| F23 | 缓存：7 天没访问就删；默认每仓库 10GB，按最久未访问淘汰 | https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching | "GitHub will remove any cache entries that have not been accessed in over 7 days."；"By default, the limit is 10 GB per repository" | 页面未标日期 | 2,3 |
| F24 | PR 触发生成的缓存挂在 merge ref 上，base 分支和别的 PR 读不到 | 同上 | "When a cache is created by a workflow run triggered on a pull request, the cache is created for the merge ref (`refs/pull/.../merge`). ... It cannot be restored by the base branch or other pull requests targeting that base branch." | 页面未标日期 | 2,3 |
| F25 | 定时任务在高负载时会延迟、甚至丢；公开仓库 60 天无活动自动停 | https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows | "If the load is sufficiently high enough, some queued jobs may be dropped."；"scheduled workflows are automatically disabled when no repository activity has occurred in 60 days." | 页面未标日期 | 2 |
| F26 | 自托管 runner 不保证干净环境；公开仓库几乎永远不该用 | https://docs.github.com/en/actions/reference/security/secure-use | "runners for GitHub do not have guarantees around running in ephemeral clean virtual machines, and can be persistently compromised by untrusted code in a workflow." | 页面未标日期 | 1 |
| F27 | nextest 版本 0.9.154；hash 分片完全确定，增删测试不会让别的测试换桶 | https://nexte.st/docs/ci-features/partitioning/ ；https://crates.io/api/v1/crates/cargo-nextest | "Unlike with sliced partitioning, adding or removing tests, or changing test filters, will never cause a test to fall into a different bucket." | 0.9.154，2026-12-14 | 3 |
| F28 | nextest 默认重试通过就算成功；`--flaky-result fail` 可让 flaky 判失败 | https://nexte.st/docs/features/retries/ | "By default, flaky tests are treated as ultimately successful."；"To fail a test run on flaky tests, pass in --flaky-result fail or set NEXTEST_FLAKY_RESULT=fail in the environment." | 0.9.131 起 | 3 |
| F29 | nextest 过滤表达式 `rdeps()` 能选“某 crate 及所有依赖它的 crate”的测试 | https://nexte.st/docs/filtersets/reference/ | "Include all tests in crates matching name-matcher, and all the crates that (possibly transitively) depend on name-matcher." | 页面未标日期 | 3 |
| F30 | nextest 不跑 doctest | https://nexte.st/docs/running/ | "Doctests are currently not supported because of limitations in stable Rust. For now, run doctests in a separate step with cargo test --doc." | 页面未标日期 | 3 |
| F31 | rust-cache 只缓存依赖，不缓存本 workspace 的 crate；自动关增量；超过一周的产物清掉 | https://github.com/Swatinem/rust-cache （README） | "In particular, the workspace crates themselves are not cached"；"this action automatically sets `CARGO_INCREMENTAL=0`"；"Any build artifacts with an `mtime` older than one week." | v2.9.3，2026-10-20 | 3 |
| F32 | sccache 缓不了要调链接器的 crate（bin/dylib/cdylib/proc-macro），默认也不缓增量编译 | https://github.com/mozilla/sccache （README） | "Crates that invoke the system linker cannot be cached. This includes `bin`, `dylib`, `cdylib`, and `proc-macro` crates"；"Incrementally compiled crates are not cached by default." | v0.22.0，2026-12-19 | 3 |
| F33 | sccache 用 GHA 缓存撞限流时照常编译但可能没存上；缓存上传限 200/分/仓库 | https://raw.githubusercontent.com/mozilla/sccache/main/docs/GHA.md ；F23 页面 | "In case sccache reaches the rate limit of the service, the build will continue, but the storage might not be performed." | 页面未标日期 | 3 |
| F34 | CI 缓存原则：缓依赖、别缓自己的 crate；关增量；关 debuginfo | https://matklad.github.io/2021/09/04/fast-rust-builds.html | "cache all the dependencies, but don’t cache project’s own crates."；"Disable incremental compilation." | 2021-09-04（较旧） | 3 |
| F35 | cargo-hakari 官方给的上限是累计 1.7 倍，前提是“中大型 workspace、几百个第三方依赖”；首次构建可能更慢 | https://docs.rs/cargo-hakari/latest/cargo_hakari/about/index.html | "On moderately large workspaces with several hundred third-party dependencies, a cumulative performance benefit of up to 1.7x has been seen."；"The first build in a workspace might take longer" | 0.9.39，2026-09-19 | 3 |
| F36 | determinator（算两个提交间哪些包受影响）仍在发版；cargo-guppy 命令行自称实验性 | https://github.com/guppy-rs/guppy | "`cargo-guppy`: an experimental command-line frontend for `guppy`"；determinator README："Figure out what packages in a Rust workspace changed between two commits." | determinator 0.13.0，2026-10-21；guppy 0.19.1，2026-09-24 | 3 |
| F37 | cargo-difftests 要 nightly；最后发版 0.6.1（2024-02），仓库最后推送 2024-05 | https://github.com/dnbln/cargo-difftests ；https://crates.io/api/v1/crates/cargo-difftests | README 前置条件："Nightly rust." | 2024-02-24 | 3 |
| F38 | 新出现的覆盖率选测工具 cargo-affected 自称“极早期”，让 CI 仍跑全量 | https://github.com/max-sixty/cargo-affected | "**Status: extremely early.**"；"CI should still run the full test suite." | 0.4.1，2026-09-18 | 3 |
| F39 | `--in-diff` 只测和改动重叠的变异；只改/删测试代码时一个变异都不跑；不能替代全量 | https://mutants.rs/in-diff.html | "a diff that only deletes or changes test code won’t cause any mutants to run"；"Incremental tests are helpful for giving faster feedback, but they’re not a substitute for a full test run." | 页面未标日期；cargo-mutants v27.1.0 2026-06-02 | 4 |
| F40 | 分片：所有片参数和分母必须一致；建议每片至少 10 个变异，8–32 片起步 | https://mutants.rs/shards.html | "All shards must be run with the same arguments, and the same sharding denominator n"；"8 to 32 shards might be a good place to start." | 页面未标日期 | 4 |
| F41 | `--baseline=skip` 只能在测试已确认通过时用，且要自己给 `--timeout`（不给则默认 300 秒） | https://mutants.rs/baseline.html ；https://mutants.rs/timeouts.html | "If you use --baseline=skip, you must make sure that the tests are actually passing"；"the test timeout default of 300 seconds will be used." | 页面未标日期 | 4 |
| F42 | 默认测试超时 = 基线的 5 倍，最少 20 秒 | https://mutants.rs/timeouts.html | "The default test timeout is 5 times the baseline test time, with a minimum of 20 seconds." | 页面未标日期 | 4 |
| F43 | **workspace 里每个变异默认只跑它所在包的测试**；要跨包抓得用 `--test-workspace=true` 或 `--test-package` | https://mutants.rs/workspaces.html | "By default, each mutant runs only the tests from the package that’s being mutated." | 页面未标日期 | 4 |
| F44 | cargo-mutants 的限制：测试必须封闭确定；看不懂 `#[cfg(target_os)]`；CI 建议 `--in-place`（不能和 `--jobs` 同用） | https://mutants.rs/limitations.html ；https://mutants.rs/ci.html ；https://mutants.rs/in-place.html | "cargo-mutants can only help if the test suite is hermetic"；"cargo-mutants does not yet understand conditional compilation"；"Use the --in-place option to avoid copying the tree." | 页面未标日期 | 4,5 |
| F45 | 提速：单独的 `mutants` profile 关 debug；退出码 2=有漏网变异，3=超时 | https://mutants.rs/performance.html ；https://mutants.rs/exit-codes.html | "Turning off debug symbols will make the builds faster"；"2: Found some mutants that were not covered by tests." | 页面未标日期 | 4 |
| F46 | Google：评审时只对改动代码做增量变异，过滤无用变异、限每行和每次评审的数量 | https://arxiv.org/abs/2102.11378 | "Mutation testing is done incrementally, mutating only changed code during code review, rather than the entire code base" | 2021-02（v2） | 4 |
| F47 | Google 踩过的坑：最初“没用”率约 80%，靠忽略规则降到约 15%；每行最多 1 个、每文件最多 7 个；约 70% 的 bug 和某个变异耦合 | https://testing.googleblog.com/2021/04/mutation-testing.html | "In the beginning, the Not Useful rate was around 80%"；"surfacing at most a single mutant per line and 7 per file"；"in around 70% of cases, a bug was coupled with a mutant." | 2021-04-12 | 4 |
| F48 | proptest-state-machine：参考状态机生成操作序列，和被测系统对拍，失败自动缩到最短序列 | https://proptest-rs.github.io/proptest/proptest/state-machine.html | "trying to discover a counter-example that breaks the defined properties of the system and attempts to shrink it to a minimal sequence of transitions" | crate 0.9.0，2026-10-10 | 5 |
| F49 | AWS S3 ShardStore：用可执行参考模型当规格，拦下 16 个问题（含崩溃一致性和并发） | https://www.amazon.science/publications/using-lightweight-formal-methods-to-validate-a-key-value-storage-node-in-amazon-s3 | "develops executable reference models as specifications to be checked against the implementation. Our work has prevented 16 issues from reaching production, including subtle crash consistency and concurrency problems" | 论文页（SOSP 2021；页面正文未核日期），2026-12-22 打开 | 5 |
| F50 | AWS Cedar：可执行模型 + 差分随机测试 + 性质测试，另抓出 21 个 bug | https://arxiv.org/abs/2407.01688 | "DRT and PBT helped us find and fix 21 additional bugs" | 2024-07 | 5 |
| F51 | loom 穷举内存模型下的交错，但不完整实现 C11（SeqCst 会误报、有漏报） | https://github.com/tokio-rs/loom | "Loom currently does not implement the full C11 memory model." | 0.7.3，2026-11-08 | 5 |
| F52 | shuttle 随机调度，通过不代表正确；它的 tokio 支持不全 | https://github.com/awslabs/shuttle ；wrappers/tokio/README.md | "Shuttle is not sound (a passing Shuttle test does not prove the code is correct)"；"Shuttle's tokio support does not currently model all tokio functionality." | 0.9.12，2026-12-11 | 5 |
| F53 | turmoil：单线程跑多台“主机”并注入网络/文件系统故障；文件系统模拟仍是 unstable 特性 | https://github.com/tokio-rs/turmoil ；https://docs.rs/turmoil/latest/turmoil/ | "runs multiple concurrent hosts within a single thread"；"Filesystem (unstable) Requires the unstable-fs feature." | 0.7.2，2026-04-24 | 5,9 |
| F54 | madsim：要把所有 I/O 换成模拟件，还要给 getrandom、tokio-postgres 等打补丁版 | https://github.com/madsim-rs/madsim | "All I/O-related interfaces must be mocked during the simulation, and all uncertainties should be eliminated." | 0.2.34，2025-10-11 | 5 |
| F55 | S2 踩坑：只用 turmoil 仍不确定（时间、随机、依赖里的 HashMap），要覆盖 libc 符号，并在 CI 里同种子跑两遍比日志 | https://s2.dev/blog/dst | "turmoil’s approach was not comprehensive enough to address what arbitrary dependencies may be doing!"；"we also added a “meta test” in CI that reruns the same seed, and compares TRACE-level logs." | 2025-04-02 | 5 |
| F56 | FoundationDB 的确定性模拟是和自研运行时 Flow 绑在一起的 | https://apple.github.io/foundationdb/testing.html | "Our simulation technology, called Simulation, is enabled by and tightly integrated with Flow" | 文档 8.0.1 | 5 |
| F57 | tokio 暂停时间：要 current_thread；空闲时自动快进；只有 `spawn_blocking` 在跑时才暂缓快进；std 的 Instant 不受影响 | https://docs.rs/tokio/latest/tokio/time/fn.pause.html | "If time is paused and the runtime has no work to do, the clock is auto-advanced to the next pending timer."；"When a blocking task is running, the clock’s auto-advance is temporarily inhibited."；"the Instant in std continues to work as normal." | tokio 1.55.0 | 5 |
| F58 | tokio-rusqlite 用自己开的后台线程执行 SQL | https://github.com/programatik29/tokio-rusqlite （src/lib.rs） | "A thread is spawned for each opened connection handle." | 页面未标日期 | 5 |
| F59 | Anthropic：起步 20–50 个来自真实失败的任务即可 | https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents | "20-50 simple tasks drawn from real failures is a great start." | 2026-01-09 | 6 |
| F60 | Anthropic：每次尝试叫 trial，要多次；pass@k 看“至少一次成”，pass^k 看“k 次全成” | 同上 | "we run multiple trials to produce more consistent results."；"pass^k measures the probability that all k trials succeed." | 2026-01-09 | 6 |
| F61 | 防评分器判错：参考解、能确定性评就确定性评、LLM 评分要人工校准并允许答 Unknown、读记录 | 同上 | "For each task, it’s useful to create a reference solution"；"We recommend choosing deterministic graders where possible"；"give the LLM a way out, like providing an instruction to return “Unknown”"；"You won't know if your graders are working well unless you read the transcripts and grades from many trials." | 2026-01-09 | 6 |
| F62 | 坑：评分 bug 能让分数从 95% 掉到 42%；试次间共享状态会污染结果 | 同上 | "Opus 4.5 initially scored 42% on CORE-Bench ... After fixing bugs and using a less constrained scaffold, Opus 4.5’s score jumped to 95%."（原文两句，中间省略）；"Each trial should be “isolated” by starting from a clean environment." | 2026-01-09 | 6 |
| F63 | 比两个系统：报标准误和置信区间，用配对差分析，做功效分析，相关题目要聚类标准误 | https://www.anthropic.com/research/statistical-approach-to-model-evals | "conducting a paired-differences test lets us eliminate the variance in question difficulty"；"A 95% confidence interval can be calculated from the SEM by adding and subtracting 1.96 × SEM" | 2024-11-19 | 6 |
| F64 | 基础设施配置本身能造成约 6 个百分点差距；3 个百分点内的榜单差别别当真 | https://www.anthropic.com/engineering/infrastructure-noise | "the gap between the most- and least-resourced setups on Terminal-Bench 2.0 was 6 percentage points (p < 0.01)."；"leaderboard differences below 3 percentage points deserve skepticism" | 2026-02-05 | 6 |
| F65 | OpenAI 托管的 Evals 平台已在 2026-11-30 下线，官方指向 Promptfoo | https://developers.openai.com/api/docs/deprecations.md | 表格行："Nov 30, 2026 \| Evals API and dashboard, Datasets, prompt optimizer, and graders for eval workflows \| Promptfoo"（去掉链接标记） | 公告 2026-06-03 | 6 |
| F66 | OpenAI 评测最佳实践仍在：按任务设计、记日志、自动化、人工校准；反模式是凭感觉 | https://developers.openai.com/api/docs/guides/evaluation-best-practices.md | "Vibe-based evals: Using \"it seems like it's working\" as an evaluation strategy, or waiting until you ship before implementing any evals." | 页面未标日期 | 6 |
| F67 | Promptfoo 2026-03 同意被 OpenAI 收购，称继续开源 | https://www.promptfoo.dev/blog/promptfoo-joining-openai/ | "Promptfoo will remain open source and we will continue to serve users and customers." | 2026-03-09 | 6 |
| F68 | Inspect（MIT）能接任意语言写的外部 agent（沙箱桥，代理模型请求），并能对它的工具调用做审批策略 | https://inspect.aisi.org.uk/agent-bridge.html | "Bridging to agents that run in a sandbox via the sandbox_agent_bridge() context manager (these agents can be written in any language)." | inspect-ai 0.3.298，2026-12-16 | 6 |
| F69 | LangSmith 自托管是 Enterprise 附加项 | https://docs.langchain.com/langsmith/self-hosted | "Self-hosted LangSmith is an add-on to the Enterprise plan" | 页面未标日期 | 6 |
| F70 | 许可证：tau2-bench MIT；terminal-bench、harbor、gorilla(含 BFCL)、webarena 为 Apache-2.0；inspect_ai、promptfoo MIT | https://api.github.com/repos/sierra-research/tau2-bench 等（`license.spdx_id`） | "MIT" / "Apache-2.0" | 2026-12-22 查 | 6 |
| F71 | GAIA 是门禁数据集，要同意不外传；466 题 | https://huggingface.co/api/datasets/gaia-benchmark/GAIA ；https://arxiv.org/abs/2311.12983 | "you agree to not reshare this dataset outside of a gated or private repository on the HF hub."；"we devise 466 questions" | 数据集 2025-10-28 改 | 6 |
| F72 | Terminal-Bench 更新很快：4.1（2026-11-03）共 66 题（另有 63 题 CPU-only 子集）；2.x→3→4 分数不可直接比 | https://github.com/harbor-framework/terminal-bench/releases ；https://vals.ai/benchmarks/terminal-bench-4-1 | "Version 4.1 keeps the 66 community-contributed, maintainer-reviewed tasks of Terminal-Bench 4.0 and updates their verifiers." | 2026-11-03 / 2026-12-21 | 6 |
| F73 | 一次跑 TB 4.1 的钱：第三方榜单每题每次约 $1.13–$14.56（前 15 名），单题耗时 20 分到 1 小时 22 分 | https://vals.ai/benchmarks/terminal-bench-4-1 | "Claude Sonnet 5.6 Mini-SWE-agent 62.63% $1.85 3.66m 29m39s"（列：Score / Cost / Test / Tokens / Duration） | 2026-12-21 | 6 |
| F74 | 次数惯例：TB 2.1 提交至少 5 次/题；Artificial Analysis 平均 3 次；tau2 2.0 记 1 次，1.x 文本建议至少 4 次 | https://github.com/harbor-framework/terminal-bench-2-1 ；https://artificialanalysis.ai/evaluations/terminalbench-v2-1 ；https://github.com/sierra-research/tau2-bench （docs/leaderboard-submission.md） | "you must run at least 5 trials per task"；"averaged over 3 repeats per task."；"For 1.x text, at least 4 trials per domain are strongly preferred." | 页面未标日期 | 6 |
| F75 | tau2 官方仓库自己承认没有全量跑的费用数据 | https://github.com/sierra-research/tau2-bench （docs/running-the-benchmark.md） | "add rough API cost and wall-clock time for a full text-v1," | 页面未标日期 | 6 |
| F76 | HAL（2025 年模型，已停更新模型）：GAIA 一次跑 $178.20（Sonnet 4.5，74.5%） | https://hal.cs.princeton.edu/ | "We have paused updating HAL leaderboard with new models" | 模型标注 2025-09 | 6 |
| F77 | GitHub Stacked PR 2026-10-06 GA，所有 github.com 套餐可用 | https://github.blog/changelog/2026-10-06-stacked-pull-requests-generally-available | "Stacked pull requests are available on all github.com plans and will be included in an upcoming GitHub Enterprise Server release." | 2026-10-06 | 7 |
| F78 | 栈里每个 PR 都按栈底的目标分支套规则和跑 CI | https://docs.github.com/en/pull-requests/get-started/about-stacked-prs | "CI checks triggered by pull requests on your default branch run for all pull requests in the stack, not just the bottom one." | 页面未标日期 | 7 |
| F79 | 只能自下而上合；合中间的会带上下面所有；要求全线性历史；squash=每 PR 一个提交 | https://docs.github.com/en/pull-requests/reference/stacked-pull-requests ；about 页 | "The stack has a **fully linear history** between its branches."；"**Squash** creates one clean, squashed commit per pull request."；"The pull requests below it merge too" | 页面未标日期 | 7 |
| F80 | 官方承认栈会成倍增加 CI 用量，给了按位置跑的字段；底部合并后其余自动变基 | https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/optimizing-ci-for-stacked-pull-requests | "Because a workflow runs once per pull request, a large stack multiplies your CI usage."；"Once the bottom pull request lands, the next pull request is rebased to target the stack base directly" | 页面未标日期 | 7 |
| F81 | 只支持同一仓库内的分支 | stacked-pull-requests 参考页 | "Cross-fork stacks are not supported." | 页面未标日期 | 7 |
| F82 | Graphite：免费档只支持个人账号仓库；组织仓库要 Starter $20/人/月（年付），Team $40 | https://graphite.com/pricing | "Personal account repos support"；"All GitHub Organization repos supported"；"Per user/month, billed annually" | 页面未标日期 | 7 |
| F83 | Bugbot 按量计费，平均每次 $1.00–1.50；规则学习也计费；超大 PR 直接跳过 | https://cursor.com/blog/may-2026-bugbot-changes ；https://cursor.com/docs/bugbot.md | "The average Bugbot run costs $1.00-$1.50, depending on PR size and complexity."；"each learning run counts toward Bugbot usage like a review." | 2026-05-11 | 8 |
| F84 | cubic：免费档每月 20 次评审；付费按座位+“评审行数”：Team $40/人/月（4 万行）、Pro $99（8 万）、Max $200（16 万）；加量 $20/万行 | https://docs.cubic.dev/account/subscription.md ；https://docs.cubic.dev/account/ai-review-usage.md ；https://www.cubic.dev/pricing | "The free plan includes 20 AI reviews per month"；"\| Team (paid) \| 40,000 \|"；"Flex capacity costs \$20 per 10,000 extra reviewed lines" | 页面未标日期 | 8 |
| F85 | CodeRabbit 按次：1 Carrot=$1；Essentials 每 25 个文件 1 个（不足进一）、Advanced 每 50 个文件 3 个，单次基础费上限 $5/$10；公开仓库免费评审 | https://docs.coderabbit.ai/management/plans.md ；https://www.coderabbit.ai/pricing | "a review of 26 files on Essentials uses two blocks and costs 2 Carrots."；"One Carrot has a list price of \$1."；"install it on a public repository, and receive free reviews for public repositories." | 页面未标日期 | 8 |
| F86 | Claude Code Review（托管）只给 Team/Enterprise，按 token 从 usage credits 扣，平均 $15–25；每次 push 触发会乘上 push 次数 | https://claude.com/blog/code-review ；https://code.claude.com/docs/en/code-review-costs.md ；code-review.md | "Reviews are billed on token usage and generally average $15–25, scaling with PR size and complexity."；"**After every push**: runs on each push, multiplying cost by the number of pushes" | 博客 2026-03-09 | 8 |
| F87 | Toxiproxy 能加延迟、RST、限量后断、切片等 | https://github.com/Shopify/toxiproxy | "Toxiproxy is a framework for simulating network conditions."；toxic 名：latency / reset_peer / limit_data / slicer / timeout | v2.13.0，2026-10-14 | 9 |
| F88 | fail crate：默认不生成代码，`failpoints` feature 打开；fail point 是全局的，官方建议单独测试二进制 | https://docs.rs/fail/latest/fail/ ；https://github.com/tikv/fail-rs | "Fail points are global resources, and Rust tests run in parallel"；"it is a best practice to put all fail point unit tests into their own binary." | 0.5.1（2022-10-08）；仓库 2026-11 仍有推送 | 9 |
| F89 | SQLite 自己的掉电测试靠模拟：换 VFS 打乱/损坏未 sync 的写，子进程随机崩溃，再跑 integrity_check；或在每个 I/O 点拍快照循环 | https://www.sqlite.org/testing.html | "A special VFS randomly reorders and corrupts the unsynchronized write operations"；"the point at which a snapshot is made is advanced until the SQLite operations being tested run to completion" | 页面更新 2026-04-21 | 9 |
| F90 | 磁盘满返回 SQLITE_FULL；`max_page_count` 可限库大小 | https://www.sqlite.org/rescode.html ；https://www.sqlite.org/pragma.html | "The SQLITE_FULL result code indicates that a write could not complete because the disk is full."；"Query or set the maximum number of pages in the database file." | 页面未核日期 | 9 |
| F91 | CrashMonkey 是测文件系统的实验项目，仓库 2022-10 后没推送 | https://github.com/utsaslab/crashmonkey | "CrashMonkey is a file-system agnostic record-replay-and-test framework."；徽章 "Version-Experimental" | 最后推送 2022-10-01 | 9 |
| F92 | LazyFS：FUSE 文件系统，只在应用 fsync 时落盘，可模拟掉电丢数据；研究原型，Linux | https://github.com/dsrhaslab/lazyfs | "only flushes data if explicitly requested by the application. This is useful for simulating power failures and losing unsynced data."；徽章 "status-research prototype" | 0.3.1，2026-05-07 | 9 |

## 二、每个问题的答案

带“推算”的是我用上面价格算的，不是页面原文。

### 1. 现在的计费

- 私有仓库标准 runner：Linux x64 $0.006、arm64 $0.005、slim $0.002、Windows $0.010、macOS $0.062（F2）。更大 runner 见 F3，只给 Team/GHEC 组织（F4）。
- 页面现在**不写倍率**，只给美元单价和“美元额度”：Free $12、Pro $18（F5）。推算：$12 = Linux x64 2000 分钟，或 arm64 2400 分钟，或 macOS 约 193 分钟；macOS 是 Linux x64 的约 10 倍，Windows 约 1.67 倍。
- 每个 job 向上取整到分钟（F1）。公开仓库标准 runner 和自托管 runner 不扣额度（F6）。自托管收费是“宣布后推迟”，没看到新日期（F7）。
- artifact Free 500MB、缓存每仓库 10GB（F5）；超出 $0.25 和 $0.07 每 GB/月（F8）。没绑卡额度用完即停（F9）。
- 别人踩过的坑：定价公告里的自托管收费引起反弹后撤回（F7）；自托管有持续被污染的风险（F26）。

### 2. 省钱做法和官方限制

- **concurrency 取消**：PR 分支用 `cancel-in-progress: true`；main 上不要取消（否则合并后的重检查会被下一次合并打断）。`queue: max` 不能和取消同用（F14）。
- **paths 过滤 vs 必过检查**：workflow 级过滤掉 → 检查一直 Pending，挡合并（F15）。job 级 `if` 跳过 → 报 Success（F16、F17）。依赖 job 失败导致下游 skipped 可能放行（F16），所以聚合门要写 `if: always()` 并显式检查 `needs.*.result`。另有 3000 文件上限（F19）。
- **merge queue**：个人账号仓库用不了；私有仓库要 GHEC 组织（F20）。用了还要加 `merge_group`（F21）。
- **套餐坑**：Free 的私有仓库连分支保护/规则集都没有，“必过检查”无法强制（F22）。
- **合并后跑重检查、夜间跑**：可行；但定时任务会延迟甚至丢，避开整点（F25）；缓存只能从本分支、base、默认分支读，PR 存的缓存别的 PR 读不到（F24），所以要让 main 上的跑来写缓存。
- **合并小任务**：按 job 取整（F1）。推算：6 个各 20 秒的 job 计 6 分钟；合成一个约 2 分钟的 job 计 2 分钟（还省掉 5 次 checkout/装工具链）。
- slim runner 单价最低但 15 分钟超时、不适合编译（F11），只适合做聚合门。
- 给每个 job 写 `timeout-minutes`，默认是 360（F13），一次挂死就是 $2.16（推算，Linux x64）。

### 3. Rust 专有

- **nextest**：分片用 `hash:`（稳定）或 `slice:`（均匀），可“编译一次、多机跑归档”（F27）；`retries` 默认把 flaky 当成功，必须配 `flaky-result = "fail"`（F28）；“只跑受影响”可用 `rdeps(crate)`（F29）；doctest 要另跑（F30）。
  - 坑：分片每片都要重新启动 runner 并各自取整计费；小项目分片只省墙钟、不省钱（推断，依据 F1）。
- **rust-cache / sccache**：rust-cache 只缓依赖（F31），和 matklad 的原则一致（F34）。sccache 缓不了 bin/proc-macro 和增量（F32），还可能撞 GHA 缓存限流（F33）。**没查到** 2026 年的官方实测对比数字。
- **cargo-hakari**：收益上限 1.7 倍针对几百个依赖的中大型 workspace（F35）。
- **只测受影响 crate**：determinator/guppy 在维护（F36）；cargo-difftests 停滞且要 nightly（F37）；cargo-affected 极早期（F38）。crates.io 上还有 cargo-delta 0.5.1（2026-12-07）、cargo-rail 0.32.0（2026-10-16），用户量小，没深查。

### 4. 变异测试

- PR 上 `--in-diff`（F39）；大跑用 `--shard k/n`，参数一致，每片至少 10 个（F40）；测试已在前一步通过时用 `--baseline=skip` + 显式 `--timeout`（F41、F42）。
- 官方建议：CI 里 `--in-place`（F44）；`mutants` profile 关 debug（F45）。
- **最容易踩的坑**：workspace 里默认只跑“被变异的那个包”的测试（F43）。内核若靠别的 crate 里的集成测试覆盖，会报一堆假漏网。
- 其他坑：只改测试的 PR 一个变异都不跑（F39），删弱测试会漏过；看不懂 `cfg(target_os)`，macOS 专用沙箱代码在 Linux 上会全报漏网（F44）；flaky 测试让结果失真（F44）。
- Google：只变异评审中的改动代码（F46）；噪声是头号问题，“没用”率从约 80% 压到约 15%，每行 1 个、每文件 7 个（F47）。cargo-mutants 的文档里没查到同样的按行限量功能。

### 5. 状态机和并发测试

代价从低到高（代价高低是我的判断）：

1. **参考模型对拍**：proptest-state-machine（F48）；AWS 的两个案例证明“可执行参考模型 + 随机对拍”有效（F49、F50）。Python 侧同类工具是 Hypothesis 的 `RuleBasedStateMachine`（官方页 https://hypothesis.readthedocs.io/en/latest/stateful.html ，原句 "compare one implementation of it to a simplified in memory model of its behaviour"，页面未标日期）。
2. **tokio 自带的确定性**：current_thread + 暂停时间（F57）；`rng_seed` 只在 `tokio_unstable` 下有（https://docs.rs/tokio/latest/tokio/runtime/struct.Builder.html ，原句 "Available on tokio_unstable only."，1.55.0）。
3. **shuttle / loom**：只对自己写的同步原语或小段并发逻辑有用；loom 不完整（F51），shuttle 不保证、tokio 支持不全（F52）。
4. **turmoil / madsim**：面向多节点网络；turmoil 的文件模拟还不稳定（F53）；madsim 要换掉所有 I/O 依赖（F54）。
5. **完整确定性模拟（FDB/S2 式）**：FDB 是和自研运行时绑定的（F56）；S2 即使用 turmoil 也还要覆盖 libc 才确定（F55）。

“SQLite + tokio”的坑：
- 暂停时间时，只有 `spawn_blocking` 会阻止快进（F57）；tokio-rusqlite 用自己的线程（F58）。推断：DB 还在干活时虚拟时钟可能跳到下一个定时器，测出假超时。
- 推断：SQL 里的 `datetime('now')` 和 `std::time` 不受 tokio 时钟控制（后半句见 F57），时间要从应用层注入。
- madsim 能否模拟 SQLite 的 C 层 I/O：**没查到**。

### 6. agent 评测

- **任务数**：起步 20–50（F59）。**每题次数**：Anthropic 只说要多次（F60）；实践值 3–5（F74）。
- **比两个系统**：同一批题做配对差，报置信区间，做功效分析（F63）；基础设施要对齐，小差距别信（F64）。
  - 推算（二项近似、不配对、通过率约 70%、95% 置信、80% 功效）：要分辨 10 个百分点，每组约 330 次试跑；每组 60 次（12 题×5）只能分辨约 23 个百分点。配对能降低需要量（F63）。同一题的多次试跑相关，有效样本比次数少。
- **防评分器判错**：F61、F62。
- **公开榜单**：Terminal-Bench 是唯一直接测“agent+harness 在终端干活”的（F72，判断）。版本换得快，分数不能跨版本比。GAIA 门禁数据（F71）。HAL 有历史费用（F76）。tau2 无官方费用（F75）。**没查到** BFCL、WebArena 一次跑完的官方费用；GAIA 只有 F76 的第三方数。
  - 推算：TB 4.1 66 题 × 每题 $1.85（F73 的 Sonnet 5.6 行）≈ $122/遍，跑 5 遍 ≈ $610；用的是别人的 harness（Mini-SWE-agent）的费用，换 harness 会变。单题 20–80 分钟，需要容器环境，不适合本机。
- **许可证**：F70、F71。
- **框架**：Inspect 能在沙箱里接任意语言的 agent（F68）；promptfoo 现属 OpenAI、仍开源（F67）；OpenAI 托管 Evals 已下线（F65）；LangSmith 自托管要企业版（F69）；Braintrust 自托管时 UI/认证仍由他们托管（https://www.braintrust.dev/docs/guides/self-hosting ，原句 "Braintrust provides the managed UI, authentication, and platform updates."，页面未标日期；该页写明自托管指南面向已在运行 data plane 的组织）。

### 7. Stacked PR

- 已 GA（F77）。规则和 CI 按栈底目标分支算（F78），自下而上合、要线性历史、squash 一 PR 一提交（F79），只限同仓库（F81）。
- 坑：CI 成倍增加（F80）；底部合并后其余自动变基（F80），推断会再触发一轮 CI。
- **自己会踩的坑（推断，依据 F16+F79）**：为省钱让重检查只在栈顶跑（其他层用 job `if` 跳过=Success），再从中间合，下面几层就没经过重检查。
- Graphite：个人仓库免费，组织仓库付费（F82）。

### 8. 评审机器人

| 机器人 | 计费 | 一次大约多少钱 | 依据 |
|---|---|---|---|
| Bugbot | 按量 | 官方均值 $1.00–1.50 | F83 |
| cubic | 座位费 + 评审行数 | 推算：Team 档用满时 400 行 PR 约 $0.40；超量部分约 $0.80。免费档 20 次/月 | F84 |
| CodeRabbit | 按次按文件 | ≤25 文件 $1（Essentials）；公开仓库免费 | F85 |
| Claude Code Review 托管 | token，仅 Team/Enterprise | 官方均值 $15–25 | F86 |

坑：按 push 触发会把费用乘上 push 次数（F86）；cubic 的增量评审也计行数（ai-review-usage 页原句 "Incremental reviews count only newly reviewed changes"）。本机 `/code-review` 任何套餐可用（code-review.md，F86 同页）。

### 9. 混沌测试

- 网络：Toxiproxy（F87），要起一个外部 Go 进程；适合测 Provider 的 HTTP/流式路径。
- 进程内故障点：fail crate（F88）。坑：全局状态，要单独测试二进制。
- 磁盘满：`max_page_count` → SQLITE_FULL（F90）。
- 掉电：SQLite 自己用模拟 VFS 和逐 I/O 点快照（F89）。CrashMonkey 是测文件系统的，不适合（F91）。LazyFS 能测应用漏 fsync，但要 Linux+FUSE（F92）。
- “GitHub 托管 runner 上能否直接挂 LazyFS”：**没查到**。

## 三、给我们的建议

前提（没核实，拿不准）：仓库是个人账号名下；公开还是私有、什么套餐我不知道。下面按“私有、预算紧”写。

| # | 选什么 | 为什么 | 没选的和原因 | 依据 |
|---|---|---|---|---|
| A1 | PR 门 = **一个** Linux job：fmt → clippy → 编译 → nextest → doctest → in-diff 变异，串行、前面失败就停；外加一个 slim 聚合门（可选） | 按 job 取整；只装一次工具链 | 拆多个小 job：多付取整和重复安装。job 多了才需要聚合门 | F1,F2,F11,F30 |
| A2 | 先用 x64；arm64 单价低 17%，跑两周对比墙钟再换（拿不准） | 没有我们代码的速度数据 | Windows/macOS 做 PR 门：贵 1.7 倍/10 倍 | F2,F10 |
| A3 | macOS 只给沙箱等平台代码：合并到 main 后、且相关路径变了才跑，外加每周一次 | 本机优先要覆盖 macOS，但最贵 | 每个 PR 跑 macOS | F2,F12 |
| A4 | PR 用 `concurrency` 取消旧跑；每个 job 写 `timeout-minutes` | 白送的省钱 | main 上也取消：会打断合并后检查 | F13,F14 |
| A5 | 必过的 workflow 不写 workflow 级 `paths`；路径判断放进 job/step；聚合门 `if: always()` 且检查 needs 结果 | 避免 Pending 卡死和 skipped 误放行 | workflow 级 paths | F15,F16,F19 |
| A6 | 不指望 merge queue；main 的 push 触发全量检查，红了先修 | 个人仓库没有 merge queue | 为此建 GHEC 组织：不划算。若要强制必过检查而仓库是 Free 私有，需要升 Pro 或公开（拿不准，Pro 价格没查） | F20,F21,F22 |
| A7 | rust-cache，`save-if` 只在 main；CI profile 关 debuginfo | 官方原则一致；防 PR 缓存挤满 10GB | sccache（缓不了 bin、多一层限流风险）；cargo-hakari（依赖规模不到）。两者都在缓存命中实测不够时再试 | F23,F24,F31–F35 |
| A8 | PR 上跑整个 workspace 的测试，不做选测。套件超过约 5 分钟再加 `rdeps` 过滤（5 分钟是我定的线） | 漏测比几分钟贵 | cargo-difftests、cargo-affected（停滞/极早期）；determinator 要写 Rust 代码接，现在不值 | F29,F36–F38 |
| A9 | nextest：`retries=2` + `flaky-result="fail"` | flaky 可见又不掩盖；变异测试也需要封闭测试 | 默认重试（静默放过） | F28,F44 |
| A10 | 不分片。单个 job 超过约 15 分钟墙钟再 `hash:` 分 2–4 片并用归档（阈值是我定的） | 分片不省钱 | 一开始就矩阵分片 | F1,F27 |
| A11 | 变异：PR 用 `--in-diff --in-place --baseline=skip --timeout N`，放在测试通过后的同一 job；给内核配 `test_workspace=true` 或 `test_package`；每阶段末手动/夜间全量分片一次，用 `--iterate` 补测试 | 对应官方建议和 workspace 陷阱 | PR 跑全量：太贵；只靠 in-diff：删弱测试会漏 | F39–F45 |
| A12 | 照 Google 做降噪：日志、指标等明确无价值的点在配置里排除并写理由；漏网清单进评审，不追 100% 分数（拿不准：具体排除清单要看首次全量结果） | 噪声会让人不看结果 | 设硬性变异分数门 | F46,F47 |
| A13 | 内核（纯函数）用 **Rust 参考模型 + proptest-state-machine**。参考模型故意写得笨，单独由另一个人/模型按规格写 | 内核是纯函数，最便宜、收益最大；同语言无桥接 | Python 参考模型：多一套序列化桥和 CI 工具链。Lean 式证明（Cedar）：过度 | F48–F50 |
| A14 | 运行时：真代码 + 假 Provider/Env/Store，current_thread + `start_paused`，时间和随机数从接口注入；CI 里同种子跑两遍比事件日志 | 我们已有接口，换假件就行；S2 的元测试能查出不确定 | madsim（换依赖太多）、turmoil（单机产品没有多节点网络）、FDB 式自研运行时 | F54–F57 |
| A15 | 调度器若用 SQLite：测试里同步调用 rusqlite 或包 `spawn_blocking`，不要用自带线程的包装再配暂停时间 | 避免虚拟时钟乱跳（推断，要写一个小测试证实） | tokio-rusqlite + paused time | F57,F58 |
| A16 | loom/shuttle 暂不上；只有手写了无锁结构或复杂锁协议时，对那一小块用 shuttle | 成本高、覆盖面小 | 全运行时跑 shuttle-tokio：支持不全 | F51,F52 |
| A17 | 崩溃测试自己写三个：① JSONL 日志在**每个字节处截断**后重放；② 在每个“写日志/fsync/调外部”处放 fail point，子进程 abort 后重启查不变量（尤其外部回执不重复执行）；③ SQLite `max_page_count` 造磁盘满，JSONL 写入用假 Store 注入 ENOSPC | 单机程序最省事，直接对应我们的风险 | CrashMonkey（测文件系统）；LazyFS（阶段末验证 fsync 时再考虑）；Toxiproxy（假 Provider 先能覆盖断流，夜间真 HTTP 路径再加） | F87–F92 |
| A18 | 评测：自建 30 题左右（真实失败来源），每题有参考解和确定性结果检查；每题 5 次，报 pass@1 和 pass^5，对比用配对差+95% 区间；运行器用现有命令行 + 一个小脚本写 JSONL | 20–50 即可起步；简单脚本够用 | 12 题一票定胜负（只能看大差距）；OpenAI Evals（已下线）；LangSmith/Braintrust（托管/企业） | F59–F65,F69 |
| A19 | 评测不进 PR 必过门；改提示词/内核循环时手动触发，发版前跑一次；先确定性假模型回归进 PR 门 | 真模型评测花钱且抖 | 每 PR 跑真模型 | F64,F73 |
| A20 | 对外对标只用 Terminal-Bench 子集，阶段末在云沙箱跑；接法用 Inspect 沙箱桥或 Harbor（选哪个拿不准，要做一次小试） | 唯一贴近 harness 的 | τ²/BFCL（测模型或客服对话）、GAIA/WebArena（测网页任务） | F68,F70–F74 |
| A21 | 用原生 `gh stack`，层数控制在 2–4；重检查对**每一层**都跑，省钱靠缓存和取消，不靠只跑栈顶 | 免费、和保护规则一致 | Graphite（组织仓库付费）；只跑栈顶（有漏合风险） | F77–F82 |
| A22 | 评审机器人只留一个，PR 就绪时触发一次，关掉逐 push 触发；草稿阶段用本机评审 | 费用随触发次数走 | Claude Code Review 托管（贵一个量级且要 Team）；两个机器人并开 | F83–F86 |

**推算的 PR 成本**：一个 8 分钟的 Linux x64 job = $0.048；$12 额度约 250 次这样的跑（8 分钟是假设值，不是实测）。
