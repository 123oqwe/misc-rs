# 16 CI 和门槛

结论：
- CI 只有一个工作流 `.github/workflows/ci.yml`，在 `pull_request` 和 `push` 到 `main`（含 `release/**` 分支）时跑 16 个作业（含只在 push main 跑的 `block-status`），其中 14 个是必过检查的名字（{#ci}）：原有 13 项加 `mutants`。另一个 `changes` 作业不是必过检查，它判断这个 PR 要不要跑 macOS、Windows；`mutants` 作业只在 PR 上跑，核独立复核材料与改动行变异。
- 另有只手动手触发的工作流 `.github/workflows/manual.yml`（`workflow_dispatch`，不是必过检查）：`provider-live` 跑门槛 G1 的真机对照（用运行者自己的 `ANTHROPIC_API_KEY`、`DEEPSEEK_API_KEY`），`rails-g1` 跑 `sh tools/check_rails.sh --gate g1`，`compat-gen` 用 v0.1.0 发布包里的程序生成五个兼容样本（artifact `compat-v0.1.0`），`perf-full` 跑 full 档性能报告（{#perf}），`evals-scenarios` 用真模型跑一遍 12 道 `scenarios` 题，成绩表写进该次运行的 Summary，结果 JSONL 和失败时留下的 openagent 目录作为 artifact 上传；见 {#ci-nightly} 后的手动工作流说明。
- 只要跑一次的检查（格式、clippy、cargo-deny、栏杆、文档、任务卡、参考模型、断网）只在 Linux 上跑；全套测试在 `push` 到 `main` 时 Linux、macOS、Windows 三个系统都跑，PR 上默认只跑 Linux，`changes` 作业说 `os=true`（改到它列出的跨平台路径，或者 PR 带 `os-matrix` 标签）时才跑 macOS、Windows。
- `ci.yml` 在 P0-G01 定下原有 13 项与 `changes`，P1-X45 只换执行机的 `runs-on` 并新增 `mutants`（必过检查共 14 项）。要用到后面的骨架 PR 才有的文件的步骤，用“那个文件存在才跑”挡住（{#ci-start}）。
- 门槛 G0–G3 各查什么、用什么命令：第 2 节。验收 A1–A8：第 3 节。
- `ci.yml`、`deny.toml`、`tools/check_rails.sh` 的原文在 {#ci-files}。三个文件都已在 CI 上实跑过（2026-12-27 时 800 多遍）。

## 1 CI 的作业 {#ci}

- 触发：`pull_request`（每个 PR 每次推送）和 `push` 到 `main` 或 `release/**`（每次合并之后/发版分支）。没有定时，不用 merge queue。跑道乐观合并（`docs/05-runbook.md` 第 5 节）：PR 的 CI 全绿就合，不在最新的 main 上再跑一遍；`push` 到 `main` 的那遍是兜底，红了跑道停下等它修好（第 1 步不开工，第 7、9 步等）。`push` 的那遍三个系统照样全跑（只指 `push` 到 `main`；PR 上默认只跑 Linux，见下表 `changes` 一行）；`concurrency` 让 main 上同一时刻最多一遍在跑、一遍在等，连着合几个只测最新的那个。
- 必过检查：下表“什么时候跑”一栏写“每个 PR 都跑”的全部作业名，逐字抄进仓库设置（`docs/05-runbook.md` 1.1 第 4 项）。一共 14 个：`fmt`、`clippy`、`deny`、`rails`、`docs`、`plan`、`task-branch`、`model`、`offline`、`test ubuntu-24.04`、`test macos-15`、`test windows-2025`、`bot-review`、`mutants`。每晚和定时跑的（{#ci-nightly}）不算。`changes` 不是必过检查（下表的“什么时候跑”不写“每个 PR 都跑”），必过检查仍是 14 项。Cubic 自己的检查项 `cubic · AI code reviewer` 不设必过；必过的是 `bot-review`（作业键仍是 `cubic-review` 不改，避免分支保护、gate.py 和老测试按旧键认）。`bot-review` 的审查机器人放一张表，一家一行：显示名、登录名、应用名、怎么算审过这一版；CodeRabbit 判法：`commits/<head>/check-runs` 里 `app.slug == "coderabbitai"` 最大编号的 `completed`/`success`/`output.title == "Finished"`，且 `issues/<PR>/comments` 里 `coderabbitai[bot]` 总结的 `final_review_risk_coverage` 里 `coveredCommitId == head`、`kind == "reviewed"`，review 正文 `cr-comment:v1:<24 位>` 只要不在行内评论里就要有非机器人 PR 留言写着编号和结果。表里登记四家：Cubic、Codex 都必须审过这一版，CodeRabbit、Cursor Bugbot 可有可无（应用 `cursor`、名字正好 `Cursor Bugbot` 的检查 `completed`、结论 `success` 或 `neutral`、标题正好 `Bugbot Review`；`Error` 或别的名字不算；审了不算数、没审不拦）。Cubic 判法要两样都有：① `commits/<head>/check-runs` 里 `app.slug == "cubic-dev-ai"` 最新一次检查 `status == "completed"`、`conclusion == "success"`、`output.title == "AI review completed"`；② `pulls/<PR>/reviews` 里有 `cubic-dev-ai[bot]` 的 `commit_id == head`，正文第一行（去掉 HTML 注释）是含 `issues found`、`issue remains` 或 `issues were addressed` 的粗体摘要（全量 `across N files` 与增量 `and verified against the latest diff` 都算）。差一样就不算；额度用完、没跑成、取消、还在跑只用于报错分类（`can't start this review`、`monthly review limit`、`couldn't run`、`cancelled` 等），不决定过不过，审查正文不整段扫。摘要里的 issue 数：`new/found` 数按选中审查（`pull_request_review_id`）的行内根评论核，`existing/remain` 数可用同一 PR 上更早 Cubic 审查的根评论补足；选中审查的根评论数少于 `found` 数或两边可用根评论总数少于摘要总数要红。Codex 判法：`issues/<PR>/comments` 里 `chatgpt-codex-connector[bot]` 且 `type == "Bot"` 留言里的 `codex-review-state:v1` 标记，`code_review.commit_sha == head` 且 `status == completed`；先看这一版状态，`completed` 就不管以前的额度留言；没审完这一版且 Codex 最新留言是额度用完才报“Codex 额度用完了，要 owner 定”；审的是旧版、在跑、没跑成都算没审。Codex 说 `has_any_findings=true` 或 Cursor Bugbot 检查结论 `neutral` 时，整个 PR 上至少要有它一条写在代码旁边的根评论，否则红（话里写“它说有意见，还没看到”；只看有没有，不数条数）。表外机器人不算审过；它写审查正文或 PR 留言时打印“某某还没登记，它写在总评里的意见要人看”，不拦。Cubic 和 Codex 都审过这一版，且这个 PR 上所有机器人（`user.type == "Bot"`，不管在不在表里）写在代码旁边的根评论都要有非机器人线内回复，才过；失败话第一行按实际写 `Codex 审过；Cubic 没审`（或审过、在跑、没跑成、额度用完、只审了旧头、没请等），再写哪几条没处理；哪家说额度用完了单独写“某某额度用完了，要 owner 定”。CodeRabbit 自己的检查标题不是 Finished 时它那条路不算过，但同一版上已经提出、还没回复的意见仍算该版未处理意见；CodeRabbit 不审不再单独挡合并。触发：等除 `bot-review` 外的必过检查全绿先用 `oa.py ask` 叫 Codex 深查，再按 runbook 1.1.2/第 4 节叫 Cubic（头一次 `@cubic-dev-ai review this PR`，改完只叫 `@cubic-dev-ai incremental review`），完成后只重跑本 job；CodeRabbit 若开着自动审照旧。分支保护不勾“合并前分支必须是最新的”，不开 merge queue（乐观合并，`docs/05-runbook.md` 1.1 第 5、7、9 项）。私有的 Free 套餐没有分支保护，必过检查拦不住合并，不支持。
- 跳过的作业、跳过的步骤，GitHub 都算通过：作业整个跳过时状态记成 Success，不挡合并（GitHub 文档 “Using conditions to control job execution”，2026-12-10 查的）。
- 每个作业的步骤都用 bash（Windows 上是 Git Bash），部署冒烟里 Windows 专用的步骤用 `pwsh`。
- 工具链：每个跑 cargo 的作业（fmt、clippy、deny、rails、offline 和三个系统的 test；docs、plan、task-branch、model 不用 Rust 工具链）先读 `rust-toolchain.toml` 的 `channel`，`rustup toolchain install "$channel" --profile minimal`（fmt 加 `--component rustfmt`，clippy 加 `--component clippy`）。只在这一个版本上编：根 `Cargo.toml` 的 `rust-version` 是 `1.100`，只承诺仓库钉的 1.100.1，CI 不另在更老的版本上编。理由：原来的 1.95 来由只是本机原来的 rustc 是 1.95，没有任何使用方要它；没人要的兼容承诺会一直卡住内核和运行时能用的写法，还多一个执行模型要过的作业。
- 不设 `RUSTFLAGS` 环境变量：它会盖掉 `.cargo/config.toml`，Windows 的静态 C 运行库在那里。
- 三个 `test` 作业（`test`、`test-macos`、`test-windows`）在作业级设 `CARGO_PROFILE_DEV_DEBUG: line-tables-only` 和 `CARGO_PROFILE_TEST_DEBUG: line-tables-only`：target 小得多，panic 回溯仍有文件和行号。`offline` 作业的 `cargo test` 走的是 `0`，早就是这么设的。

| 作业名（必过检查的名字） | 什么时候跑 | 系统 | 命令原文 | 红了说明什么 |
|---|---|---|---|---|
| `fmt` | 每个 PR 都跑 | `ubuntu-24.04` | `cargo fmt --all -- --check` | 有文件没按 rustfmt 排版。跑 `cargo fmt --all` 再提交 |
| `clippy` | 每个 PR 都跑 | `ubuntu-24.04` | `cargo clippy --workspace --all-targets --locked -- -D warnings` | clippy 有警告（全部当错误）。先改代码；要压必须在属性里带 `reason`（{#lint-exceptions}） |
| `deny` | 每个 PR 都跑 | `ubuntu-24.04` | `cargo deny --locked check` | 依赖有已知漏洞；许可证不在 `deny.toml` 的允许清单里；有版本写 `*` 的依赖；依赖不是从 crates.io 来的 |
| `rails` | 每个 PR 都跑 | `ubuntu-24.04` | `sh tools/check_rails.sh`；`sh tools/rails_selftest.sh`；`git ls-files '*.sh' 'tools/lane_sim/*' \| xargs shellcheck -S warning`；`"$RUNNER_TEMP/actionlint/actionlint"` | 输出里 `violation [<规则名>]` 那一条，规则见 {#ci-rails}。`error [<规则名>]` 是检查自己跑不起来（例如 `cargo tree` 失败），退出码 2；`rails_selftest.sh` 报 `FAIL <用例>` 是栏杆本身抓不到该抓的违规；`shellcheck` 报的是仓库里 shell 脚本的告警（`-S warning` 起），`actionlint` 报工作流文件或 `run:` 里脚本的问题 |
| `docs` | 每个 PR 都跑 | `ubuntu-24.04` | `python3 -I tools/spec_include.py --check`；`python3 -I tools/check_elision.py` | 指向冻结文件的 include 代码块和源码不一致（骨架卡、主干卡里跑不带参数的那条重写）。指向归卡文件（某张卡 `owns` 里的文件）的代码块是骨架那一刻的桩，实现合进来之后不跟着变，`--check` 只查文件在、代码块在，不比内容，最后打一行跳过了几个（`docs/04-spec/00-readme.md` 的 include 规矩）；`docs/`、`crates/` 下的 `.md`、`.rs`、tasks 目录内 JSON 或第 0 批权威卡有省略写法。合法 JSON 逐字符串解码，每行最多报一次，混合转义不改变“等待补件”判据。读取或枚举出错退 2 |
| `plan` | 每个 PR 都跑 | `ubuntu-24.04` | `python3 -I tools/plan.py check`；`python3 -I tools/plan.py write --check`；`sh tools/selftest.sh` | 任务卡、冻结清单、文件归属对不上（X18：每个文件有且只有一张卡管，plan.py check 查（没人管 0 个））。`docs/06-topology.md` 里的生成块过期：跑 `python3 -I tools/plan.py write` 重新生成，它只生成这一个文件里的生成块。生成块只由任务卡和冻结清单算出，不看工作树里有哪些文件，所以只有改了卡或冻结清单的 PR 会让它过期，加测试文件的任务 PR 不会；“文件归属：共 <n> 个文件，冻结 <n> 个，归卡 <n> 个，没人管 <n> 个”那行只在 `plan.py check` 的输出里 |
| `task-branch` | 每个 PR 都跑（`push` 到 `main` 时整个作业跳过，算通过） | `ubuntu-24.04` | `python3 -I tools/check_paths.py --task "$TASK" --base "origin/$BASE_REF" --head HEAD`；`python3 -I tools/check_tdd.py --task "$TASK" --base "origin/$BASE_REF" --head HEAD`；`python3 -I tools/check_code.py --base "origin/$BASE_REF" --head HEAD`。`TASK` 由 `sh tools/card_id.sh "$HEAD_REF" "$PR_TITLE"` 算出：分支名是 `task/<id>` 就取 `<id>`；PR 标题（`github.event.pull_request.title`）以 `[P<n>-<X><nn>]`（卡号末尾可带一个小写后缀，`[a-z]?`，如 `[P1-S29a]`）开头而分支不是 `task/<该卡号>` 时这一步失败；两边都没有卡号的 PR 只跑 `python3 -I tools/check_paths.py --no-card --base "origin/$BASE_REF" --head HEAD` 和 `python3 -I tools/check_code.py --base "origin/$BASE_REF" --head HEAD`（前者：改动里任何一个文件在 `crates/` 下就逐个打印并以 1 退出：没有卡号的 PR 不许改 `crates/`，发版改版本号也要有卡；不按分支名前缀做白名单。后者按写代码规矩检查新增改动）。`BASE_REF` 是 PR 的目标分支 | 改了这张卡管不到的文件；不是“第一个提交只改测试、之后不改测试”的两次提交（骨架卡、集成卡、主干卡的规矩见 `docs/tasks/SCHEMA.md` 第 4 节）；没有卡号的 PR 改了 `crates/`；`check_code.py` 发现本次新加或改过的代码违反写代码规矩，或把现有超标名单的数改大 |
| `model` | 每个 PR 都跑 | `ubuntu-24.04` | 在 `model/` 里：`python3 -I -B explore.py --quick --json "$RUNNER_TEMP/explore_quick.json"`；`python3 -I -B gen_vectors.py`；`python3 -I -B gen_tables.py`；`python3 -I -B gen_golden.py`。回到仓库根：`git status --porcelain -- crates/agent-kernel/tests/data docs/04-spec/_generated` 必须没有输出 | 参考模型穷举出违规或卡死（`explore.py` 退出码 1）；向量覆盖不全（`gen_vectors.py` 退出码 1）；向量、golden 日志、两张表和仓库里的不一样，或者多出了没提交的文件 |
| `offline` | 每个 PR 都跑 | `ubuntu-24.04` | 先清理 runner 上不用的预装目录（`free disk space` 一步：`/usr/local/lib/android`、`/usr/share/dotnet`，实测清理后剩 29G 到 33G，要求至少 20G；跑完测试后剩 26G）；`cargo fetch --locked` 后 `python3 -I tools/outer.py filter --on linux --not-due --config-blocking-out "$RUNNER_TEMP/nextest-offline.toml" > /dev/null` 生成配置；然后 `sudo unshare -n -- sh -c 'ip link set lo up && runuser -u "$1" -- env PATH="$2" HOME="$3" CARGO_HOME="$4" RUSTUP_HOME="$5" CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0 cargo nextest run --workspace --all-targets --locked --offline --no-tests=fail --profile ci --config-file "$6" && runuser -u "$1" -- env PATH="$2" HOME="$3" CARGO_HOME="$4" RUSTUP_HOME="$5" CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0 cargo test --workspace --doc --locked --offline' sh "$(id -un)" "$PATH" "$HOME" "${CARGO_HOME:-$HOME/.cargo}" "${RUSTUP_HOME:-$HOME/.rustup}" "$RUNNER_TEMP/nextest-offline.toml"`（`CARGO_PROFILE_DEV_DEBUG=0`、`CARGO_PROFILE_TEST_DEBUG=0` 不生成调试信息，test 档也关，target 小得多）；最后一步 `disk after tests` 打印 `df -h /`（`if: always()`）；换带过滤 nextest 是因《06》第 66 行要求未到期预期红单列，过滤只去掉未到期检查，其余测试一条不少，文档测试另行跑 | 没有网时测试失败：测试或代码偷偷联网（假模型服务器之外），或者有依赖不在锁文件里；链接器 bus error 或 `No space left on device` 是 runner 盘满 |
| `changes` | PR 上每次都跑（`push` 到 `main` 时也跑）；不是必过检查 | `ubuntu-24.04` | 内联脚本：`push` 到 `main` 时输出 `os=true`；PR 上用 `gh pr view` 读标签，有 `os-matrix`、或者卡的 `os`/用例/外环写着要 macOS、Windows 就输出 `os=true`，否则 `git diff --name-only HEAD^1 HEAD --` 对 15 条 glob 路径（`crates/*/src/**/os.rs`、`crates/*/src/**/os_*.rs`、`crates/*/tests/os_*.rs`、`crates/*/tests/*/os_*.rs`、`tests/*/tests/os_*.rs`、`crates/agent-std/src/env/**`、`crates/agent-std/src/store/**`、`crates/agent-std/src/ext/mcp/**`、`crates/agent-cli/src/os_signals.rs`、`install/**`、`tools/package.sh`、`.github/workflows/**`、`.cargo/config.toml`、`rust-toolchain.toml`、`Cargo.lock`），命中就输出 `os=true` 并把命中的文件打印到日志，否则 `os=false` | 这一步失败不算红（不是必过检查）；`test-macos`、`test-windows` 的条件里有 `needs.changes.result != 'success'`，所以它失败时两个系统照样跑 |
| `test ubuntu-24.04` | 每个 PR 都跑 | `ubuntu-24.04` | 见下面“`test` 作业的步骤” | 见下面 |
| `test macos-15` | `push` 到 `main`/`release/**` 时跑；PR 上改到 `changes` 列出的路径、或者带 `os-matrix` 标签时跑，否则跳过（跳过算通过）。花费见 {#ci-cost} | `macos-15` | 见下面“`test` 作业的步骤” | 见下面 |
| `test windows-2025` | `push` 到 `main`/`release/**` 时跑；PR 上改到 `changes` 列出的路径、或者带 `os-matrix` 标签时跑，否则跳过（跳过算通过） | `windows-2025` | 见下面“`test` 作业的步骤” | 见下面 |
| `bot-review`（键 `cubic-review`） | 每个 PR 都跑（`push` 到 `main` 时整个作业跳过，算通过）；PR push 后按 runbook 1.1.2：检查全绿 → `oa.py ask` 叫 Codex 深查 → Cubic（首次 review this PR，改完 incremental review），完成后只重跑本作业 | `ubuntu-24.04` | 内联脚本：BOTS 表四行（Codex、Cubic 必须，CodeRabbit、Cursor Bugbot 可有可无）：CodeRabbit 路找 `commits/<head>/check-runs` 里 `app.slug == "coderabbitai"` 最大编号的 `completed`/`success`/`output.title == "Finished"`，以及 `issues/<PR>/comments` 里 `coderabbitai[bot]` 总结的 `final_review_risk_coverage`（`coveredCommitId == head`、`kind == "reviewed"`），这个 PR 每条 CodeRabbit 行内根评论要有非机器人线内回复，review 正文 `cr-comment:v1:<24 位>` 中不在行内评论里的每条要有非机器人 PR 留言写着编号和结果；Codex 路查 `issues/<PR>/comments` 里 `chatgpt-codex-connector[bot]` 且 `type == "Bot"` 的 `codex-review-state:v1` 标记（`code_review.commit_sha == head` 且 `status == completed`；这一版 completed 就不管旧额度留言，没审完且最新留言是额度用完才报；旧版/在跑/没跑成算没审）；Cursor Bugbot 认应用 `cursor`、名字正好 `Cursor Bugbot` 的检查 `completed`、结论 `success`/`neutral`、标题正好 `Bugbot Review`；Codex 说 `has_any_findings=true` 或 Cursor Bugbot 结论 `neutral` 时整个 PR 上一条它的行内根评论都没有也要红（只看有没有，不数条数）；Cubic 路要两样都有：`commits/<head>/check-runs` 最新 `app.slug == "cubic-dev-ai"` 检查 completed/success/标题 `AI review completed`，且 `pulls/<PR>/reviews` 有 `commit_id == head` 的摘要第一行（全量/增量）；差一样不算；额度用完/没跑成/取消/在跑只写报错；摘要 issue 数按 `pull_request_review_id` 核这条审查的新发现根评论，`existing/remain` 可用同一 PR 上更早 Cubic 审查的根评论补足；表外机器人不算审过，它写审查正文/PR 留言只打印“还没登记”不拦；Cubic 和 Codex 都审过这一版，这个 PR 上所有机器人（`user.type == "Bot"`，不管在不在表里）的行内根评论都要有非机器人线内回复；无审查最多等 45 秒；失败时头一行写 `Codex 审过；Cubic 没请`（或实际状态）再写没处理和原因，哪家额度用完写“某某额度用完了，要 owner 定” | Cubic 或 Codex 没审这一版、或任一家还有未处理的行内/正文意见；Cubic 额度用完/没跑成/取消/只审旧头、CodeRabbit 有意见没留言、表外机器人行内意见没人回也要红。合并被这一项拦住；除 `bot-review` 外的必过检查全绿、Codex 深查完后再按 1.1.2 叫 Cubic，意见处理完对最后 head 重跑本作业 |
| `mutants` | 每个带卡的 PR 都跑（`push` 到 `main` 时跳过）；纯测试首轮跳过，纯补测卡照跑，换头重跑 | `mutants` 执行机，未设变量用 `ubuntu-24.04`；自建只接 `oa-linux-mutants` 的 big3、big4 | 跑 `python3 -I tools/break.py run`：从固定 `check/<卡号>` 读 `check.json`，核两处以上不同产品补丁、单独 reject、首绿保护用例、PR 挑战与关键卡全量差异变异，隔离回放并核原始断言与退出码；关键卡的 `unviable` 名单与编译错误原因、`zero_enumeration` 记录都按包分开写全 | 复核材料缺项、旧头、补丁打不上、点名断言没红、还原不绿、存活变异或管道掩盖退出码 |
| `outer`（原 test 与每晚里的外环步骤，不是独立作业） | 三个系统 test 作业各有 `python3 -I tools/outer.py gate --on <linux/macos/windows>`；每晚多 `--on nightly`；`changes` 额外匹配 `crates/*/tests/*/os_*.rs`；`push` 也跑 `release/**` | 各系统自己的运行机 | 读 `docs/tasks/blocks.json` 的 706 条登记，按已合卡计算到期，比结果里的测试名、提交、树、跳过行；核 `OA_SEAM_LOG` 的跨块真调用（异步调用的调与被调两头都要有 `mark!` 记号才认）、`cut`、`stub` 与源码里的表写；`filter --on` 给未到期检查单独一遍，红了不挡 | 到期检查缺跑、跳过或失败；已绿回退；到期骨架还剩空函数；别家写了别人的表；跨块调用拿同包或假的充数 |

执行机：`fmt`、`deny`、`rails`、`docs`、`plan`、`task-branch`、`model`、`changes`、`bot-review`（键 `cubic-review`）用 `LINUX_SMALL_RUNNER`；`test ubuntu-24.04`、`offline`、`clippy` 用 `LINUX_RUNNER`；`mutants` 用 `MUTANTS_RUNNER`；`test macos-15` 用 `MAC_RUNNER`；`test windows-2025` 固定 `windows-2025`。变量为空时回退到原来的托管标签，自建忙时不切托管。自建位每 120 秒查在线标签，连续 600 秒无在线才删对应变量；查询失败不推断掉线。变量被删后，旧标签上还在排队的运行取消一次并在同头用回退标签重跑一次，核新运行归属。

`test` 作业的步骤（三个系统共用 `ci.yml` 里的 YAML 锚点 `test_steps`，按顺序；`cargo nextest` 按系统分成两步，`check_required_tests.py` 只在 Linux 上跑）：

| 步骤名 | 命令原文 | 红了说明什么 |
|---|---|---|
| `free disk space` | Linux 上先删掉镜像里用不到的两个预装目录（`/usr/local/lib/android`、`/usr/share/dotnet`，实测清理后剩 29G 到 33G，跑完测试后剩 26G 到 27G），前后打印 `df -h /`。只看这两个，因为实测 `/opt/ghc`、`/usr/local/share/boost` 是空的（不到 0.01 秒、一个字节都没删），`/usr/local/.ghcup` 和 `/opt/hostedtoolcache/CodeQL` 只腾 4G 和 1G | 盘被预装工具占满时编 debug 和 perf 的 release 报 `No space left on device` |
| `cargo nextest (linux)` | `cargo nextest run --workspace --all-targets --locked --no-tests=fail --profile ci --config-file "$RUNNER_TEMP/nextest-ci.toml"` | 有测试失败，或者一个测试都没有（`--no-tests=fail`）。`--profile ci` 把 JUnit 写到 `target/nextest/ci/junit.xml`（`.config/nextest.toml`） |
| `cargo nextest (macos, windows)` | `cargo nextest run --workspace --all-targets --locked --no-tests=fail --profile ci --config-file "$RUNNER_TEMP/nextest-ci.toml"` | 有测试失败，或者一个测试都没有（`--no-tests=fail`） |
| `check_required_tests.py` | `python3 -I tools/check_required_tests.py target/nextest/ci/junit.xml` | 关键测试的名单（`docs/04-spec/13-invariants.md` 总表的 I 行与 J 行第 3 列 + `tools/required_tests.txt`）里有项没在 JUnit 里出现或者不是通过：被改名、删掉、`#[cfg]` 挡掉、特性没合上没编进去，或者被跳过；同一条有多次结果时按最坏的算 |
| `cargo test --doc` | `cargo test --workspace --doc --locked` | 文档注释里的代码例子编不过或跑不过（nextest 不跑这些） |
| `testkit_selfcheck` | `cargo test -p agent-runtime --features testkit --test testkit_selfcheck --locked`（只在 macOS、Windows 上跑：Linux 上全量 nextest 已经跑过它，`tools/required_tests.txt` 的三行 `*` 保证它真的跑了） | 运行时的测试件（假件、内存 Store、Store 套件）坏了 |
| `os_selfcheck` | `cargo test -p agent-runtime --test os_selfcheck --locked`（只在 macOS、Windows 上跑：Linux 上全量 nextest 已经跑过它，`tools/required_tests.txt` 的三行 `*` 保证它真的跑了） | `agent_runtime::os` 在这个系统上的行为不对 |
| `fake_server_selfcheck` | `cargo test -p agent-std --features testkit --test fake_server_selfcheck --locked`（只在 macOS、Windows 上跑：Linux 上全量 nextest 已经跑过它，`tools/required_tests.txt` 的三行 `*` 保证它真的跑了） | 假模型服务器坏了 |
| `deploy smoke` 各步骤 | 照 {#ci-files} 里 `ci.yml` 的原文：`tools/package.sh` 打包 → `install/install.sh --from`（Windows 是 `install\install.ps1 -From`）装进临时目录 → `openagent --version`、`openagent doctor`；Windows 另在 Restricted 执行策略下照用户的方式再装一次；另有坏包、外来同名程序、坏包覆盖安装和升级不动用户数据的反例 | 打包脚本、安装脚本或编出来的程序在这个系统上不能用；`doctor` 有 `fail`；安装反例没按预期拒绝或动了旧版本/用户数据 |
| `perf`、`perf summary` | 只在 Linux 上跑，命令和写法见 {#perf} | 性能测试失败（第 2 波各修复卡打开的比例检查或正确性断言不过） |
| `disk after tests` | 只在 Linux 上跑，`df -h /`（`if: always()`） | 只报数，不会因为盘没法红 |

- 两个自测点名各跑一次：它们在 `Cargo.toml` 里声明了 `required-features = ["testkit"]`。全量跑里 `testkit` 特性靠 dev-dependencies 合上（agent-std 的 dev-dependencies 开 `agent-runtime/testkit`，agent-cli 的开 `agent-std/testkit`）；合不上时 cargo 会悄悄跳过它们，点名跑能保证它们真的跑了。`agent-cli` 的 `testkit` 特性默认关闭，只由显式 `--features testkit` 打开，发布构建不带它；`.config/nextest.toml` 的 `default` 与 `ci` 档都写 `fail-fast = false`，首错不掩盖后面的失败。
- 部署冒烟用的是 nextest 编出来的 `target/debug/openagent`（Windows 是 `openagent.exe`），不再编一次。

`tools/gate.py` 只读核验器：`jobs` 按事件、系统、提交核对同一次运行的作业与测试身份，拒绝取消、条件误跳、同名少测试、不同尝试拼接以及不适用系统的跳过行；`routes` 展开四个执行机变量并核对普通、跨平台、标签 PR 与 main 的作业路由；`compare` 核同树自建结果与逐系统测试名、多重数、镜像；`parity` 现在一律拒绝，命令会打印“还没接上真实记录”；compare_exports 尚未接入，离线比对逻辑留待以后接上真实记录；`unchanged` 核原有作业未变；`main-proof` 拒绝被顶掉的主干运行证明门卡通过。

### 1.1 fmt 和 clippy 的确切命令 {#ci-fmt-clippy}

```sh
cargo fmt --all -- --check
cargo clippy --workspace --all-targets --locked -- -D warnings
```

- 和 `tools/lane.sh` 里 `LANE_FMT_CMD`、`LANE_CLIPPY_CMD` 的默认值一字不差。
- clippy 是全工作区、全部目标；`testkit` 特性靠 dev-dependencies 合上，不另加 `--features`。
- 不开 `pedantic`、`nursery`、`cargo` 这些 lint 组：骨架必须在 CI 上一次过，没在本机跑过的 lint 组不加。

### 1.2 栏杆脚本的每一条 {#ci-rails}

`tools/check_rails.sh`（POSIX sh）把全部 grep 类的检查和内核依赖白名单对比收在一起。CI 的 `rails` 作业和执行机（`tools/lane.sh`）都调它：

```sh
sh tools/check_rails.sh             # 每个 PR 都查的那些
sh tools/check_rails.sh --gate g1   # 另加门槛 G1 的五条，只在过门槛 G1 时跑
```

- 失败时每条打印 `violation [<规则名>]: <一句说明>`，下面每行一处命中：`文件:行号:那一行`。
- 退出码：0 全过；1 有违反；2 用法错，或者某条检查自己跑不起来。
- 要用的命令：`cargo`、`grep`（用到 `-r`、`-I`、`--include`、`--exclude-dir`，GNU 和 BSD 的 grep 都有）、`find`、`sed`、`sort`、`diff`、`awk`；`frozen-stubs` 另要 `python3`。

每条规则和它的完整命令（在仓库根目录跑；脚本里就是这些命令）：

1. `kernel-deps`：内核依赖的传递闭包和 `crates/agent-kernel/deps.allow` 逐行一致（现在是 11 个包：`itoa`、`memchr`、`proc-macro2`、`quote`、`serde`、`serde_core`、`serde_derive`、`serde_json`、`syn`、`unicode-ident`、`zmij`）。
   ```sh
   cargo tree -p agent-kernel -e normal --prefix none --locked | sed 's/ .*//' | grep -v -e '^agent-kernel$' -e '^$' | sort -u > deps.txt
   sort -u crates/agent-kernel/deps.allow | diff - deps.txt
   ```
2. `preserve-order`：全工作区不许开 `serde_json/preserve_order`。两处都查：清单里（注释不算），和依赖图里（可能是别的包打开的）。
   ```sh
   find . -name Cargo.toml -not -path './target/*' -not -path './.git/*' -exec grep -nHE '^[^#]*preserve_order' {} +
   cargo tree --workspace --all-features --target all -e features -i serde_json --locked | grep -n 'preserve_order'
   ```
3. `kernel-no-std`：内核源码里没有 `extern crate std`。
   ```sh
   grep -rn --include='*.rs' 'extern crate std' crates/agent-kernel/src
   ```
4. `kernel-lints`：`crates/agent-kernel/src/lib.rs` 里还有 `#![no_std]`、`#![forbid(unsafe_code)]` 和 5 条 clippy `deny`（`clippy::wildcard_enum_match_arm`、`clippy::unwrap_used`、`clippy::expect_used`、`clippy::panic`、`clippy::indexing_slicing`）。`#![no_std]`、`#![forbid(unsafe_code)]` 用 `grep -qx '#!\[no_std\]'`、`grep -qx '#!\[forbid(unsafe_code)\]'` 整行查（方括号在 BRE 里要转义，脚本里就是这样；注释里出现不算）；5 条 clippy `deny` 只在 `#![deny(` 到 `)]` 的块里找：`sed -n '/^#!\[deny($/,/^)\]$/p' crates/agent-kernel/src/lib.rs | grep -qF '<那一条>'`。`lib.rs` 还是 P0-G01 的一行占位时跳过。
5. `tools-ext-io`：工具和扩展不直接碰文件系统、不直接起进程，一律经 `Env`。
   ```sh
   grep -rnE --include='*.rs' 'std::fs|tokio::fs|std::process|tokio::process' crates/*/src/tools crates/*/src/ext
   ```
6. `os-only`：平台相关的写法只在名叫 `os.rs` 或 `os_*.rs` 的文件里（含 `tests/os_*.rs`）。别的 `.rs` 文件里没有按系统分的 `cfg`（`cfg(windows)`、`cfg(unix)`、`cfg(target_os`、`cfg(target_family`，也查 `cfg!(`、`cfg_attr(`、`not(windows)` 这类写法），也没有 `std::os::`。
   ```sh
   find crates -type f -name '*.rs' ! -name os.rs ! -name 'os_*.rs' -not -path '*/target/*' -exec grep -nHE 'cfg(_attr)?!?\([^)]*(windows|unix|target_os|target_family)|std::os::' {} +
   ```
7. `no-ruling-refs`、`no-design-paths`：仓库里的文件只引用 `docs/02-architecture.md` 里的编号和节号，不引用设计期的裁决编号，也不指向设计期的工作目录。两个模式在脚本里写成不会命中脚本自己的样子（见 {#ci-files} 的原文）。明确的裁决引用在每个目录都查，含编号前置或后置、中文编号词、括号、Markdown 标点、段内换行、大小写及全角形式。原文照查，另查可见文本中的成对强调（含前置编号）及转义连字符。引用块空行、标题、列表项和表格单元格分开，合法 JSON 字符串各自解码，命中指向起始源行，读错退出 2。只有 `docs/proposals/p15/`、1.5 分批卡与挑战表的裸编号按记忆规则处理。查的是仓库里全部文本文件（跳过 `.git`、`target`、`__pycache__`）。
8. `frozen-stubs`：`docs/tasks/frozen.json` 列的冻结文件（`.rs`）里没有 `todo!()`、`unimplemented!()`。glob 的写法和 `tools/plan.py` 一样（`*` 不跨 `/`，`**` 跨目录），脚本直接用 `plan.py` 的 `glob_re` 和 `walk_files`。`docs/tasks/frozen.json` 不在时跳过（P0-G05 之前）。
9. `no-cfg-test`：测试只写在各包的 `tests/` 目录，`crates/*/src/` 里没有按 `test` 分的 `cfg`（`cfg(test)`、`cfg(not(test))`、`cfg(any(test, <别的条件>))`、`cfg_attr(not(test), <属性>)`、`cfg!(test)` 都算；`cfg(feature = "testkit")` 不算）。注释里写了这几种写法也会命中，源码的注释里不要写。
   ```sh
   grep -rnE --include='*.rs' 'cfg(_attr)?!?\((.*[(, ])?test[,)]' crates/*/src
   ```
10. `consumer-no-testkit`：`tests/consumer` 只用各包的公开接口，不开任何 crate 的 `testkit` 特性：`cargo tree -p consumer-check -e normal,features --locked` 的输出里没有 `feature "testkit"`。
   ```sh
   cargo tree -p consumer-check -e normal,features --locked | grep 'feature "testkit"'
   ```
11. `no-set-var`：`crates/` 下的 `.rs` 里不出现 `set_var`、`remove_var` 这两个名字（直接调、`env::set_var`、`use std::env` 的单行或跨行导入、改名导入都算），也没有 `use std::env::*` 的通配导入。带下划线的标识符（例如 `my_set_var`）不算；整行是注释的不算（行首是 `//`、`/*`、`*`、`*/` 的行按注释跳过）。对应 {#test-conventions} 第 5 条；同一个进程里并行跑的别的测试会受影响。
   ```sh
   grep -rnE --include='*.rs' '(^|[^A-Za-z0-9_])(set_var|remove_var)([^A-Za-z0-9_]|$)' crates | grep -vE '^[^:]+:[0-9]+: *(//|/\*|\*)'
   grep -rnE --include='*.rs' 'use std::env::\*' crates | grep -vE '^[^:]+:[0-9]+: *(//|/\*|\*)'
   ```
12. `no-fake-assert`：`crates/`、`tests/`、`evals/` 下的 `.rs` 里不许自己定义或用 `use` 加 `as` 改名引进和标准库断言同名的宏：`assert`、`assert_eq`、`assert_ne`、`debug_assert`、`debug_assert_eq`、`debug_assert_ne`、`assert_matches`、`matches`、`panic`、`unreachable`、`todo`、`unimplemented`。带 `r#` 的、`macro_rules !` 中间有空白或换行的也认；注释和字符串里的不算；`assert_sorted` 这种带后缀的自定义断言照旧准写。

`--gate g1` 另加的五条（只搜源码；文档里可以引用这两句）：

1. `g1-todo`：`grep -rnF --include='*.rs' 'todo!(' crates` 没有输出。
2. `g1-phase0-message`：`grep -rnF --include='*.rs' 'this command is not available in this build' crates` 没有输出。
3. `g1-skeleton-allow`：`grep -rnE --include='*.rs' 'reason *= *"[^"]*(骨架|桩)' crates` 没有输出（带“骨架”或“桩”理由的 `allow`、`expect`，含内核 `tx.rs`、`decide/common.rs` 里理由以 `P0-2 桩` 开头的 `expect(dead_code)`）。
4. `g1-unused-deps`：`grep -n 'unused_dependencies *= *"allow"' Cargo.toml` 没有输出。
5. `g1-version`：根 `Cargo.toml` 的 `[workspace.package]` 的 `version` 是 `0.1.x`。

### 1.3 每项检查从哪个 PR 起跑 {#ci-start}

规矩：一项检查从“它要读的输入第一次全都存在”的那个 PR 起跑。`ci.yml` 在 P0-G01 一次定稿，后面骨架 PR 才有的输入当时会跳过；现在文件都在，`ci.yml` 里不再因为输入文件不在而跳过步骤（`if` 按事件、卡号、系统跳过的不算），只有 `rails` 脚本自己里面还挡的两条。

| 检查 | 在哪个作业 | 起跑的 PR | 怎么挡（用哪个文件） |
|---|---|---|---|
| `cargo fmt --all -- --check` | `fmt` | P0-G01 | 不挡 |
| `cargo clippy --workspace --all-targets --locked -- -D warnings` | `clippy` | P0-G01 | 不挡 |
| `cargo deny --locked check` | `deny` | P0-G01 | 不挡 |
| 栏杆 `kernel-deps`、`preserve-order`、`kernel-no-std`、`tools-ext-io`、`os-only`、`no-ruling-refs`、`no-design-paths`、`no-cfg-test` | `rails` | P0-G01 | 不挡 |
| 栏杆 `kernel-lints` | `rails` | P0-G02 | 脚本里：`crates/agent-kernel/src/lib.rs` 还是一行占位就跳过 |
| 栏杆 `frozen-stubs` | `rails` | P0-G05 | 脚本里：`docs/tasks/frozen.json` 不在就跳过 |
| 栏杆 `consumer-no-testkit` | `rails` | P1-X21 | 不挡 |
| 栏杆 `no-set-var` | `rails` | P1-X33 | 不挡 |
| 栏杆 `no-fake-assert` | `rails` | P1-X15 | 不挡 |
| `shellcheck`、`actionlint` | `rails` | P1-X15 | 不挡 |
| `spec_include.py --check`、`check_elision.py` | `docs` | P0-G01 | 不挡 |
| `plan.py check`、`plan.py write --check` | `plan` | P0-G05 | 不挡 |
| `check_paths.py` | `task-branch` | P0-G05 | 不挡；`push` 到 `main` 时整个作业跳过；`tools/card_id.sh` 算不出卡号（既不是 `task/<id>` 分支，标题也不带 `[P<n>-<X><nn>]` 卡号，可带一个小写后缀）时不跳过，改跑 `check_paths.py --no-card`（E） |
| `check_tdd.py` | `task-branch` | P0-G05 | 不挡；`push` 到 `main` 时整个作业跳过；`tools/card_id.sh` 算不出卡号（既不是 `task/<id>` 分支，标题也不带 `[P<n>-<X><nn>]` 卡号，可带一个小写后缀）时这一步跳过 |
| `check_code.py` | `task-branch` | 本次 | 不挡；`push` 到 `main` 时整个作业跳过；按 PR 相对目标分支新增或改过的代码查写代码规矩，现有超标项登记在 `docs/proposals/p15/12-coding-baseline.json`，名单里的数只许减、不许加 |
| 参考模型三步 | `model` | P0-G05 | 不挡 |
| 断网测试 | `offline` | P0-G01 | 不挡 |
| `cargo nextest`、`cargo test --doc` | `test`（三个系统） | P0-G01 | 不挡 |
| `check_required_tests.py` | `test`（Linux） | P1-X15 | 不挡（只在 Linux 上跑） |
| `testkit_selfcheck` | `test`（三个系统） | P0-G01 起对着占位空跑（0 个测试）；真的测试从 P0-G03 起 | 不挡 |
| `os_selfcheck` | `test`（三个系统） | P0-G03 | 不挡 |
| `fake_server_selfcheck` | `test`（三个系统） | P0-G01 起对着占位空跑（0 个测试）；真的测试从 P0-G04 起 | 不挡 |
| 部署冒烟四步 | `test`（三个系统） | P0-G06 | 不挡 |
| 发布构建 `release.yml` | 不在 PR 上跑 | P0-G06 合并后手动触发一次 | 不适用：它只在 tag、手动、每周定时时跑 |

### 1.4 每个 PR 合并后 CI 里真在查什么 {#ci-after-pr}

| 合并了哪个 PR | 主干上的东西 | 真在查的（不是跳过的） |
|---|---|---|
| P0-G01 | 工作区、锁文件、工具链、四个包的清单；四个包各一个占位入口；两个自测文件的占位；CI、栏杆脚本、文档 | `fmt`、`clippy`、`deny`、`rails` 的七条、`docs` 两条、`offline`、`test` 三个系统的 `cargo nextest`（0 个测试）、`cargo test --doc` 和 `testkit_selfcheck`、`fake_server_selfcheck` 两步（对着占位，0 个测试） |
| P0-G02 | 加内核全部源码和 `codec_roundtrip.rs` | 上一行全部；加 `kernel-lints`；`test` 里第一次有测试（`codec_roundtrip`） |
| P0-G03 | 加运行时全部源码、testkit、两个自测 | 上一行全部；加 `os_selfcheck` 一步；`testkit_selfcheck` 这一步第一次跑真的测试 |
| P0-G04 | 加 agent-std、agent-cli 的全部源码和资产、假模型服务器和它的自测、`deploy_smoke.rs` | 上一行全部；`fake_server_selfcheck` 这一步第一次跑真的测试；nextest 里有 `deploy_smoke`；`tools-ext-io`、`os-only` 第一次查到这两个包 |
| P0-G05 | 加参考模型、向量、golden、SSE 样板、任务卡、冻结清单、读任务卡的脚本、生成文件、CODEOWNERS | 上一行全部；加 `plan` 两步、`task-branch` 两步、`model` 三步、`frozen-stubs`；nextest 里有 `vectors_parse` |
| P0-G06 | 加 `release.yml`、两个安装脚本和说明、`tools/package.sh` | 上一行全部；加部署冒烟四步。Phase 0 结束时全部检查都在跑 |

P0-G01 合并后，四个包只有占位（`lib.rs` 是一行 `//! 占位：真内容由后面的骨架 PR 换上。`；`agent-cli` 是 `main.rs`，多一行 `fn main() {}`；清单里声明了 `[[test]]` 的 `crates/agent-runtime/tests/testkit_selfcheck.rs`、`crates/agent-std/tests/fake_server_selfcheck.rs` 也是同样的一行占位）。每项检查在占位上过不过：

1. `fmt`：过。占位文件是排好版的。
2. `clippy`：预期过。四个包的 `Cargo.toml` 写全了依赖，全部依赖都会编一遍；占位里没有代码，没有可报的警告；没用上的依赖由根 `Cargo.toml` 的 `unused_dependencies = "allow"` 压住。没在 CI 上实跑过。
3. `deny`：要先有“四个包不发布”这个骨架改动才过。没有 `publish = false` 时，四个包没有 `license` 字段，许可证检查会报它们；本仓库包之间的 path 依赖也会被当成版本写 `*` 的依赖。
4. `rails`：`kernel-deps` 只看 `Cargo.toml` 和锁文件，占位上照样比（预期过）；`preserve-order` 同理；`kernel-no-std`、`tools-ext-io`、`os-only`、`no-cfg-test` 没有可查的源码，过；`kernel-lints` 跳过；`no-ruling-refs`、`no-design-paths` 查 P0-G01 的文档和脚本，预期过；`frozen-stubs` 跳过。
5. `docs`：P0-G01 的 spec（`00`、`12`、`13`、`14`、`15`、`16`）只 include P0-G01 的文件（本文件 include 的三个都是），`--check` 过；`check_elision.py` 查 `docs/`、`crates/`，预期过。
6. `plan`、`task-branch`、`model`：脚本和数据还不在，步骤跳过，作业是绿的。
7. `offline`：`cargo test --workspace --offline` 在没有测试的工作区上退出码 0。
8. `test` 三个系统：`cargo nextest` 报 0 个测试、`--no-tests=warn`（Phase 0 当时；现在 CI 用 `fail`）让它以 0 退出；`cargo test --doc` 在三个库占位上没有文档测试，退出码 0；`testkit_selfcheck`、`fake_server_selfcheck` 两步对着占位空跑，0 个测试，退出码 0；`os_selfcheck`、部署冒烟跳过。

### 1.5 每晚和定时跑的 {#ci-nightly}

不是必过检查，不挡合并。

| 工作流 | 什么时候 | 做什么 | 谁建 |
|---|---|---|---|
| `.github/workflows/nightly.yml` | 每晚 | 三项，各是一个作业。不调模型的一项（作业 `explore`）在 `ubuntu-24.04`、`macos-15`、`windows-2025` 三个固定托管系统上跑完整测试套件与文档测试，再在 `model/` 里把参考模型完整穷举一次（`python3 -I -B explore.py --seed "$(date -u +%Y%m%d)000000" --json "$RUNNER_TEMP/explore_full.json"`），不要密钥，不看 `NIGHTLY_LIVE`，每晚换种子。调真模型的两项（`a1-live`、`evals`）只有仓库/ fork 变量 `NIGHTLY_LIVE` 等于 `true` 时才跑，而且持密钥的步骤只认 `github.ref == 'refs/heads/main'`，候选分支开了变量也拿不到密钥。三平台与发版都不读执行机变量，固定 GitHub 托管。 | Phase 1 第 9 步的卡。调真模型的两项要 `DEEPSEEK_API_KEY`，由各自 fork/运行者在自己的 Actions secrets 配置（`docs/05-runbook.md` 1.1 第 13 项）；原仓库不存 key；`NIGHTLY_LIVE` 由各自 fork 的 Variables 设置，不设就是不跑 |
| `.github/workflows/release.yml` | 每周一 03:17（UTC）定时；推 `v*` 的 tag；手动 | 五个平台编包、各自冒烟；只有 tag 触发才建 Release（{#release}） | P0-G06 |

手动触发的工作流 `.github/workflows/manual.yml`（`workflow_dispatch`，不是必过检查）：
- `provider-live`：在 `ubuntu-24.04` 上装仓库钉的工具链，用 `g1-manual` environment 的 secrets `G1_ANTHROPIC_API_KEY`、`G1_DEEPSEEK_API_KEY`（映射成测试环境变量 `ANTHROPIC_API_KEY`、`DEEPSEEK_API_KEY`）跑 `cargo test -p agent-std --features testkit --test provider_live -- --ignored --nocapture`，并把 `crates/agent-std/tests/data/sse/` 作为 artifact `provider-live-sse` 上传（作业带 `environment: g1-manual`；原仓库不保存 key；跑的人在自己的 fork 的 `g1-manual` environment 配置自己的这两个 secrets，建议设 Required reviewers；名字与 nightly 的仓库级 `DEEPSEEK_API_KEY` 不同，去掉 `environment:` 或 environment 不存在时拿不到密钥、不会 fallback）。
- `rails-g1`：在 `ubuntu-24.04` 上跑 `sh tools/check_rails.sh --gate g1`。
- `compat-gen`：`ubuntu-24.04`、30 分钟。用 `GH_TOKEN` 下载 `v0.1.0` 的 `openagent-x86_64-unknown-linux-musl.tar.gz` 和 `SHA256SUMS`，按 `SHA256SUMS` 核对 sha256 后解包到 `dl/`；用 `OA_BIN=$PWD/dl/openagent`、`OA_COMPAT_GEN=$PWD/out` 跑 `cargo test -p agent-cli --test compat_v0_1_0 --locked -- --exact generate`，生成 completed、waiting-approval、interrupted、compacted、with-blobs 五个场景；把 `out/` 传成 artifact `compat-v0.1.0`（`if-no-files-found: error`）。
- `perf-full`：`ubuntu-24.04`、60 分钟，装仓库钉的工具链、rust-cache 和 `cargo-nextest@0.9.152`；跑 `OA_PERF=full cargo nextest run --release --locked -p agent-std -p agent-runtime -p agent-cli --features agent-runtime/testkit --test perf --no-capture --no-fail-fast 2>&1 | tee perf.txt`，再把 `PERF` 开头的行写进 `$GITHUB_STEP_SUMMARY`（{#perf}）。不要 `environment`、不要 key。
- `evals-scenarios`：`ubuntu-24.04`、90 分钟、`environment: g1-manual`。第一步先查 `G1_DEEPSEEK_API_KEY` 在不在，不在就报错退出（在编译之前）；然后装仓库钉的工具链、rust-cache、`cargo build --release --locked -p agent-cli`、node 24 和 `pi@1.9.0`（和 nightly 的 `evals` 作业同一套 action 钉版）。跑题前先 `EVAL_AGENT=none EVAL_RUNS=1 sh evals/run.sh scenarios` 确认是 `total 0/12`；再 `DEEPSEEK_API_KEY` 取自 `secrets.G1_DEEPSEEK_API_KEY`（`manual` 工作流里自动允许真实运行），`EVAL_AGENT="openagent pi"`、`EVAL_RUNS=1`、`EVAL_OUT`、`EVAL_KEEP` 和 `EVAL_TRACE` 放在 `$RUNNER_TEMP` 下跑 `sh evals/run.sh scenarios`。成绩表用 `python3 -I evals/report.py <jsonl>` 写进 `$GITHUB_STEP_SUMMARY`（不加 `--gate`，`scenarios` 两边次数不同）。上传前用 python 查 `EVAL_OUT`、`EVAL_KEEP` 和 `EVAL_TRACE` 里有没有密钥原文，有就不上传并报错（不打印内容）；没有就上传 `evals-scenarios`（含 `evals-trace/`，保留 14 天）。跑题那一步失败或超时也走到成绩表和上传（`if: always()`）。`both` 不含这个作业；它花的是 `g1-manual` environment 里 `G1_DEEPSEEK_API_KEY` 的钱。
- 手动触发时可传输入 `job`：`provider-live`、`rails-g1`、`compat-gen`、`perf-full`、`evals-scenarios` 或 `both`（默认 `both`，不含 `compat-gen`、`perf-full` 和 `evals-scenarios`）。该文件必须先合入 main；之后在发版/卡分支上手动触发（`gh workflow run manual.yml --ref <分支> -f job=<job>` 或 Actions UI）。

参考模型穷举（作业 `explore`）每晚换种子：
- 理由：`--seed` 是随机运行的起始种子，一次最多 1000000 次、种子连着取；日期后面补六个 0，相邻两晚的种子段不重叠。不换种子每晚跑的是同一批；花一个参数，把一项白跑的作业换成对冻结的内核设计的持续抽查。每晚大约 10 分钟 Linux。
- 换的只是随机运行那一段：种子从 `seed` 起一个一个往上取（`seed`、`seed + 1`、`seed + 2`，直到 `seed + runs - 1`），每次运行的长度在 10 到 `--length`（默认 70）之间随机；`--runs`（默认 1000000）是上限，按时间截断（整次默认 570 秒）。广度搜索（`wide`、`deep` 两种字母表）和收尾抽查不看 `--seed`（收尾抽查看 `--sample-seed`，默认 1），每晚一样。
- 失败时怎么用种子重现：作业以退出码 1 结束，输出里每种违规一段：`[<种类>] <说明>`，下一行是细节，再下一行 `来源：随机种子 <种子>，ddmin 缩短`，后面是缩短后的动作序列；最后一行是“合计：违规种类 n”开头的汇总。同样的来源也写在 `explore_full.json` 的 `violations.<种类>.source` 里（`args.seed` 是那一晚的起始种子）。在本机的 `model/` 里跑 `python3 -I -B explore.py --profiles '' --seed <种子> --runs 1`，只重跑这一个种子，不做广度搜索；`--length` 要和那一晚的一样（作业不改它，默认 70）。
- 来源不是随机种子的两种：`BFS[<字母表>]（字母表上限内最短）` 是广度搜索找到的，打印出来的动作序列本身就能重现，不用种子；`BFS[<字母表>] 收尾抽查` 是收尾抽查找到的，不打印动作序列，它和 `--seed` 无关（抽样看 `--sample-seed`），重跑同一条命令再看。
- 同一种违规先被广度搜索或收尾抽查找到时，随机运行的种子不打印。几个种子撞上同一种违规时，只报缩短之前动作序列最短的那一个种子。

### 1.6 CI 花费 {#ci-cost}

钱的事只写不定。

- 价钱（GitHub 文档 “Actions runner pricing”，https://docs.github.com/en/billing/reference/actions-runner-pricing ，2026-12-10 查的）：标准 runner 每分钟 Linux 2 核 x64 $0.006，Windows 2 核 x64 $0.010，macOS 3 核或 4 核 $0.062。按 Linux 折算的倍率：Windows 约 1.7 倍，macOS 约 10.3 倍。这一页没有写“倍率”这个词，倍率是按单价算出来的。
- 私有仓库用套餐里的分钟数，超出按上面的价钱计费。公开仓库用标准 runner 不计费：这一页没写，没核实。
- PR 上默认只跑 Linux（`test ubuntu-24.04`）；改到 `changes` 作业列出的跨平台路径、或者带 `os-matrix` 标签时才跑 `test macos-15`、`test windows-2025`。`push` 到 `main` 的那遍三个系统都跑全套测试。按上面两条的倍率，PR 上默认只跑 Linux 就是省分钟的主要开关。
- 省机时的三处（#321，实测在 PR https://github.com/123oqwe/openagent/pull/327）：两个作业的 `free disk space` 只删实测又大又快的两个目录（一遍 `test ubuntu-24.04` 加 `offline` 一共少删 5 个目录，其中两个是空的）；`test` 三个作业的调试信息降到 `line-tables-only`；Linux 上不再重复跑三个自测点名步骤（全量 nextest 已经跑过，`tools/required_tests.txt` 的三行 `*` 守着）。
- 一遍 CI 和各 phase 大概花多少的估算见 `docs/05-runbook.md` 1.5。

### 1.7 长期保留的 lint 例外 {#lint-exceptions}

规矩：冻结的公开类型不为过 lint 改形状，带理由地 `allow`；真毛病改代码。clippy 报了先改代码，要压必须在属性里带 `reason`（Cubic 审查规则第 12 条查没带的；执行模型不写 PR 正文，所以理由只写在属性里）。下表是现在全部的例外（`grep -rn 'clippy::' crates --include='*.rs'` 和根 `Cargo.toml` 的 `[workspace.lints.clippy]`；属性分几行写，搜 `allow(clippy` 搜不全）。

| 条目 | lint 名 | 理由（原文） |
|---|---|---|
| 根 `Cargo.toml` 的 `[workspace.lints.clippy]`：`result_large_err = "allow"` | `result_large_err` | 错误类型是冻结的公开类型，带着排错要用的字段，只在出错这条冷路径上传递；不为这条 lint 把它们装箱。 |
| `crates/agent-kernel/src/wire.rs` 的 `Update` | `large_enum_variant` | 事件是这个枚举的主要内容；把它装箱只会让每条事件多一次分配 |
| `crates/agent-kernel/src/decide/model.rs` 的 `model_done` | `too_many_arguments` | 参数和 Input::ModelDone 的字段一一对应 |
| `crates/agent-runtime/src/assemble.rs` 的 `assemble` | `too_many_arguments` | 参数是一次装配的全部输入，各从运行时的不同地方来；为这条 lint 包成结构体，两处调用反而各要多造一个只用一次的值 |
| `crates/agent-cli/src/args.rs` 的 `Parsed` | `large_enum_variant` | 每个进程只造一个；把参数装箱只多一次分配，换不来什么 |

- 不算例外的：内核 `lib.rs` 的 `deny` 是栏杆，不是压警告；`crates/agent-kernel/tests/common/mod.rs` 的 `#![allow(dead_code)]` 是测试共用代码（每个测试文件只用到一部分）；骨架期间带“骨架”或“桩”理由的 `allow(dead_code)`、`expect(dead_code)` 到门槛 G1 必须没有（{#g1}）。

### 1.8 测试约定 {#test-conventions}

1. 要监听的测试一律绑 `127.0.0.1:0`，由系统分配端口，不用固定端口。理由：8 条跑道在同一台机器上并行跑测试，固定端口会撞。
2. 只在一个系统上有意义的测试放进 `tests/os_*.rs`（例如 `crates/agent-runtime/tests/os_selfcheck.rs`），只有这种文件里能写 `cfg(unix)`、`cfg(windows)`。别的测试文件不许用 `cfg` 在某个系统上关掉或跳过测试。
3. 测试都在各包的 `tests/` 目录里，源码里不写 `#[cfg(test)]`。
4. 路径用临时目录拼，不写死 `/tmp`、`/home`、盘符；比较路径前先过 `agent_runtime::os::real_path`。比较子进程输出前去掉 `\r`。
5. 测试不改自己进程的环境变量（不调 `std::env::set_var`、`remove_var`）；要变的值当参数传，或者只设在子进程的 `Command` 上。由 {#ci-rails} 的 `no-set-var` 检查。
6. 测试里要跑 shell 命令，只用 `echo printf cat sleep exit true false pwd cd mkdir`，并且只经 `ExecCommand::Shell` 交给 Env。
7. 用假件的测试结束时断言脚本正好用完（`remaining() == 0`），或断言调用次数；用假模型服务器的以 `server.stop().assert_script_exactly_used()` 结尾。
8. `-p agent-runtime`、`-p agent-std` 的测试命令都带 `--features testkit`；`-p agent-kernel`、`-p agent-cli` 的不带（agent-cli 经 dev-dependencies 拿到 `agent-std/testkit`）。

### 1.9 Python 3 {#ci-python}

- MCP 的验收测试（A6）要 Python 3，三个系统的 `test` 作业都要有。
- 先用 runner 镜像自带的，`test` 作业里有一步 `python3 --version || python --version` 把版本打出来。
- 没在真的 CI 上核过，缺了就加 `actions/setup-python`。
- 测试按顺序试 `python3`、`python`，取第一个能跑且是 Python 3 的（`11-cli.md` 第 10 节）；都不行就失败，不跳过。
- `docs`、`plan`、`task-branch`、`model` 四个作业只在 `ubuntu-24.04` 上跑，用 `python3`。

### 1.10 本机验证到哪一步 {#local-verification}

`docs/02-architecture.md` 第 15 节的原话：

> 本机（macOS，Apple 芯片）做过的：用仓库钉的 1.100.1、完整的依赖清单和锁文件，`cargo check` 把整个工作区的全部目标（含测试代码）编过，0 个错误、0 条警告；`cargo clippy` 查过整个工作区，0 条警告；`cargo fmt --check` 没有要改的。测试只运行了四个文件，全部通过：内核的 `codec_roundtrip`（13 个）和 `vectors_parse`（3 个）、运行时测试件的自检 `testkit_selfcheck`（71 个）、agent-std 假服务端的自检 `fake_server_selfcheck`（27 个）。别的测试（含 `os_selfcheck`、`deploy_smoke`）都没有运行过；它们的第一次运行、Linux 和 Windows 上的编译、`cargo deny` 都在 Phase 0 的 CI 上。

那次编译之后（2026-12-14）又改过 4 个代码文件（N127、N137），没在本机编过，由 Phase 0 的 CI 验（`docs/02-architecture.md` 第 15 节）。

### 1.11 没在本机验证过的命令 {#ci-unverified}

本机不跑 CI。下表是 Phase 0 当时还没有核实的命令；各自按最后一列写的 PR 或时机在 CI 上第一次跑过，保留作历史。

| 命令或配置 | 没核实的是什么 | 依据 | 怎么核实 |
|---|---|---|---|
| `cargo deny --locked check` 和 `deny.toml` | 键名照 cargo-deny 文档写（`[graph] targets`、`all-features`；`[advisories] ignore`；`[licenses] allow`、`confidence-threshold`、`private = { ignore = true }`；`[bans] multiple-versions`、`wildcards`、`allow-wildcard-paths`、`deny`（禁 `openssl`、`openssl-sys`、`native-tls` 三个包：TLS 只用 rustls，SEC10；每项写成 `{ crate = "<包名>", use-instead = "rustls" }`）；`[sources] unknown-registry`、`unknown-git`），没跑过；只在 Windows、Android、wasm 上用的几十个包本机没有源码，许可证没核过 | cargo-deny 文档（2026-12-10）；锁文件里各包的许可证 | P0-G01 的 `deny` 作业；缺的许可证加进 `allow` |
| `cargo nextest run --workspace --all-targets --locked --no-tests=fail` | 现在 CI 用 `--no-tests=fail`（Phase 0 曾写 `warn`，已标成历史） | nextest 文档 “Running tests” | P1-X15（#250）的 `test` 作业，已跑过；P0-G01 那时跑的是 `warn` |
| `cargo test --workspace --doc --locked` | agent-cli 只有可执行文件时（P0-G01）`--doc` 会不会报“没有库” | 没查到文档 | P0-G01 的 `test` 作业 |
| `offline` 作业那条 `sudo unshare -n` | `runuser` 在 runner 上有没有；`CARGO_HOME`、`RUSTUP_HOME` 是不是镜像设的那两个目录；网络命名空间里 rustup 会不会想联网 | Ubuntu 的 util-linux 带 `runuser`；runner 用户有免密码的 sudo | P0-G01 的 `offline` 作业 |
| `taiki-e/install-action` 装 `cargo-nextest@0.9.152`、`cargo-deny@0.22.3` | 这两个版本在三个系统上都有现成的程序 | 那个提交里的工具清单里有这两个版本 | P0-G01 的 `deny`、`test` 作业 |
| `Swatinem/rust-cache` v2.9.3 | 和 `rustup` 装的钉版工具链一起用没问题；PR 存的缓存只有同一个 PR 能取，`push` 到 `main` 那遍存的缓存之后的 PR 都能取到 | action 的 `action.yml`；GitHub 文档 “Dependency caching” 的 Restrictions for accessing a cache | 看第二次推送、合并后下一个 PR 的作业时间 |
| 三个系统上的 `--features testkit`、bash | Windows 上 Git Bash 跑 cargo、参数写法和 Linux 一样 | runner 镜像清单里有 Git Bash | P0-G03 的 `test windows-2025` |
| 跳过的作业 | `push` 到 `main` 时 `task-branch` 整个作业跳过、算通过 | GitHub 文档 “Using conditions to control job execution” | 第一次合并后看 main 上那遍（P0-G02） |
| `hashFiles('<文件>')` 挡步骤 | 文件不在时返回空串 | GitHub 文档的上下文可用性表（`steps.if` 可用 `hashFiles`；`jobs.<id>.if` 不能用，所以只挡步骤） | P0-G01 的 CI：被挡的步骤显示为跳过 |
| `model` 作业的重新生成 | 生成器在 runner 的 Python（Ubuntu 24.04 系统自带的 3.12.3，`model` 作业不另装；本机生成时是 3.15）上和本机的输出逐字节相同 | `model/README.md` 说结果确定 | P0-G05 的 `model` 作业 |
| 部署冒烟四步 | 照安装和发布作者给的步骤抄的；Windows PowerShell 5.1 上的行为、Restricted 策略是否生效 | 本机只用假程序演练过 | P0-G06 的 `test` 三个系统 |
| runner 镜像带 Python 3、Windows 上有没有 `python3` 这个命令 | 镜像清单写了带 Python | runner-images 的清单 | P0-G01 的 `test` 作业里打印的版本 |

### 1.12 配置文件原文 {#ci-files}

三个文件都已在 CI 上实跑过（2026-12-27 时 800 多遍）。注：`.github/workflows/ci.yml` 里的旧注释（如 P0-G01 最终内容）是历史记录，不改；以本节和 CI 实际结果为准。`clippy.toml` 没有建：现在没有要配的项（lint 的开关在根 `Cargo.toml` 的 `[workspace.lints]` 和内核的 `lib.rs` 里），没有要配的就不建这个文件。

`.github/workflows/ci.yml`：

<!-- include: .github/workflows/ci.yml -->
````yaml
# CI：每个 PR、每次合进 main 之后都跑（docs/04-spec/16-ci-and-gates.md#ci）。
#
# 已在 CI 上实跑过（见 docs/04-spec/16-ci-and-gates.md#ci）。
#
# 作业名就是必过检查的名字：fmt、clippy、deny、rails、docs、plan、task-branch、model、offline、
# test ubuntu-24.04、test macos-15、test windows-2025、bot-review、mutants。改名要同时改 16-ci-and-gates.md#ci 的表、
# docs/05-runbook.md 1.1 第 4 项和仓库设置里的必过检查。changes 不是必过检查，必过检查仍是上面 14 项。
#
# 规矩：
#   - 不许设 RUSTFLAGS 环境变量：它会盖掉 .cargo/config.toml（Windows 的静态 C 运行库在那里）。
#   - 工具链版本只看 rust-toolchain.toml，这里不写死。
#   - 这个文件在 P0-G01 就是最终内容。后面骨架 PR 才有的文件的步骤以前会跳过，现在文件都在，条件去掉了
#     （16-ci-and-gates.md#ci-start 写了每一项从哪个 PR 起跑）。
#   - 需要读分支名和 PR 提交的两项（check_paths.py、check_tdd.py）只在 pull_request 上跑；main 上整个作业跳过。
#   - main 上的那遍（push）是乐观合并的兜底：合并前不在最新的 main 上重跑，合并之后在这里跑；红了，跑道的第 7 步
#     停下等它修好（tools/lane.sh 的 follow_main）。三个系统照样全跑只指 push 到 main：PR 上默认只跑 Linux，
#     changes 作业说 os=true（改到它列出的路径，或者带 os-matrix 标签）时才跑 macOS、Windows。
#   - 各 phase 的骨架卡可以改这个文件，只许加这个 phase 要的作业和参数。
#
# action 钉到完整的提交 SHA（行尾注释是版本号），2026-12-10 用 gh api 查的：
#   actions/checkout v7.0.1：和 release.yml 同一个 SHA。
#   taiki-e/install-action v2.90.19：gh api repos/taiki-e/install-action/git/ref/tags/v2.90.19 直接指向提交。
#   Swatinem/rust-cache v2.9.3：那个 tag 是带注释的 tag，再用 gh api repos/Swatinem/rust-cache/git/tags/<sha> 取到提交。
# 装的工具也钉版本：cargo-nextest 0.9.152、cargo-deny 0.22.3（cargo-deny 0.22 要 Rust 1.95 以上，钉的 1.100.1 够）。

name: ci

on:
  pull_request: {}
  push:
    branches: [main, 'release/**']

permissions:
  contents: read

# 同一个 PR 推了新提交，取消还在跑的旧的那次；main 上的不取消。main 上连着合了几个：同一组里最多一遍在跑、
# 一遍在等，等着的那遍被更新的提交顶掉（GitHub 的 concurrency 规则），所以只测最新的 main，不会一个合并跑一遍。
concurrency:
  group: ci-${{ github.event_name }}-${{ github.event.pull_request.number || github.ref }}
  cancel-in-progress: ${{ github.event_name == 'pull_request' }}

env:
  CARGO_TERM_COLOR: never

defaults:
  run:
    # Windows 上 bash 是 Git Bash。
    shell: bash

jobs:
  fmt:
    runs-on: ${{ vars.LINUX_SMALL_RUNNER || 'ubuntu-24.04' }}
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          persist-credentials: false
      - name: toolchain
        run: |
          channel=$(sed -n 's/^channel *= *"\([^"]*\)".*/\1/p' rust-toolchain.toml)
          if [ -z "$channel" ]; then
            echo "::error::no channel found in rust-toolchain.toml"
            exit 1
          fi
          rustup toolchain install "$channel" --profile minimal --component rustfmt
          rustup run "$channel" rustc --version
      - name: cargo fmt
        run: cargo fmt --all -- --check

  clippy:
    runs-on: ${{ vars.LINUX_RUNNER || 'ubuntu-24.04' }}
    timeout-minutes: 45
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          persist-credentials: false
      - name: toolchain
        run: |
          channel=$(sed -n 's/^channel *= *"\([^"]*\)".*/\1/p' rust-toolchain.toml)
          if [ -z "$channel" ]; then
            echo "::error::no channel found in rust-toolchain.toml"
            exit 1
          fi
          rustup toolchain install "$channel" --profile minimal --component clippy
          rustup run "$channel" rustc --version
      - uses: Swatinem/rust-cache@d1527c8f67ef9af357290475d4af4b0fab8f12e0 # v2.9.3
      # 和 tools/lane.sh 的 LANE_CLIPPY_CMD 一字不差。不加 pedantic、nursery 这类 lint 组。
      - name: cargo clippy
        run: cargo clippy --workspace --all-targets --locked -- -D warnings

  deny:
    runs-on: ${{ vars.LINUX_SMALL_RUNNER || 'ubuntu-24.04' }}
    timeout-minutes: 15
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          persist-credentials: false
      - name: toolchain
        run: |
          channel=$(sed -n 's/^channel *= *"\([^"]*\)".*/\1/p' rust-toolchain.toml)
          if [ -z "$channel" ]; then
            echo "::error::no channel found in rust-toolchain.toml"
            exit 1
          fi
          rustup toolchain install "$channel" --profile minimal
          rustup run "$channel" rustc --version
      - uses: taiki-e/install-action@b1bff72f9b577aab3eca17ec2d85fb5926c2c457 # v2.90.19
        with:
          tool: cargo-deny@0.22.3
      # 四项都查：advisories、bans、licenses、sources（配置在 deny.toml）。--locked 是 cargo-deny 的公共参数，写在子命令前面。
      - name: cargo deny
        run: cargo deny --locked check

  rails:
    runs-on: ${{ vars.LINUX_SMALL_RUNNER || 'ubuntu-24.04' }}
    timeout-minutes: 15
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          persist-credentials: false
      - name: toolchain
        run: |
          channel=$(sed -n 's/^channel *= *"\([^"]*\)".*/\1/p' rust-toolchain.toml)
          if [ -z "$channel" ]; then
            echo "::error::no channel found in rust-toolchain.toml"
            exit 1
          fi
          rustup toolchain install "$channel" --profile minimal
          rustup run "$channel" rustc --version
      # 全部 grep 类的栏杆和内核依赖白名单对比；门槛 G1 的那几条不在这里（只在过门时跑 --gate g1）。
      - name: check_rails.sh
        run: sh tools/check_rails.sh
      - name: rails_selftest.sh
        run: sh tools/rails_selftest.sh
      # 仓库里的全部 shell 脚本（含 tools/lane_sim/ 下的假命令）过 shellcheck -S warning。
      - uses: taiki-e/install-action@b1bff72f9b577aab3eca17ec2d85fb5926c2c457 # v2.90.19
        with:
          tool: shellcheck@0.12.0
      - name: shellcheck
        run: git ls-files '*.sh' 'tools/lane_sim/*' | xargs shellcheck -S warning
      # .github/workflows/ 下全部工作流过 actionlint；PATH 上有上一步装的 shellcheck，run: 里的脚本顺带查。
      - name: actionlint
        run: |
          dir="$RUNNER_TEMP/actionlint"
          mkdir -p "$dir"
          curl -fsSL -o "$dir/actionlint_1.7.12_linux_amd64.tar.gz" https://github.com/rhysd/actionlint/releases/download/v1.7.12/actionlint_1.7.12_linux_amd64.tar.gz
          curl -fsSL -o "$dir/actionlint_1.7.12_checksums.txt" https://github.com/rhysd/actionlint/releases/download/v1.7.12/actionlint_1.7.12_checksums.txt
          grep 'actionlint_1.7.12_linux_amd64.tar.gz' "$dir/actionlint_1.7.12_checksums.txt" > "$dir/sum"
          (cd "$dir" && sha256sum -c sum)
          tar -xzf "$dir/actionlint_1.7.12_linux_amd64.tar.gz" -C "$dir" actionlint
          "$dir/actionlint"

  docs:
    runs-on: ${{ vars.LINUX_SMALL_RUNNER || 'ubuntu-24.04' }}
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          persist-credentials: false
      - name: python
        run: python3 --version
      - name: spec_include.py --check
        run: python3 -I tools/spec_include.py --check
      - name: check_elision.py
        run: python3 -I tools/check_elision.py

  plan:
    runs-on: ${{ vars.LINUX_SMALL_RUNNER || 'ubuntu-24.04' }}
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          persist-credentials: false
      - name: plan.py check
        run: python3 -I tools/plan.py check
      - name: plan.py write --check
        run: python3 -I tools/plan.py write --check
      - name: selftest.sh
        run: |
          set +e
          sh tools/selftest.sh > "$RUNNER_TEMP/plan-selftest.log" 2>&1
          rc=$?
          cat "$RUNNER_TEMP/plan-selftest.log"
          exit $rc
      - name: upload plan selftest log
        if: always()
        uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2
        with:
          name: plan-selftest
          path: ${{ runner.temp }}/plan-selftest.log
          if-no-files-found: warn
          retention-days: 7

  task-branch:
    # 要读 PR 的分支名和 PR 自己的提交；main 上没有这些，整个作业跳过（算通过）。
    if: github.event_name == 'pull_request'
    runs-on: ${{ vars.LINUX_SMALL_RUNNER || 'ubuntu-24.04' }}
    timeout-minutes: 10
    permissions:
      contents: read
      pull-requests: read
      issues: read
    steps:
      # 检出 PR 的最后一个提交本身（不是 GitHub 造的合并提交），拿全部历史，origin/<目标分支> 才在。
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          ref: ${{ github.event.pull_request.head.sha }}
          fetch-depth: 0
          persist-credentials: false
      # 卡号取自分支名 task/<id>，也读 PR 标题：标题以 [P<n>-<X><nn>]（末尾可带一个小写后缀）开头、分支却不是 task/<同一个卡号> 时这一步失败。
      - name: card id from branch and title
        id: card
        env:
          HEAD_REF: ${{ github.head_ref }}
          PR_TITLE: ${{ github.event.pull_request.title }}
        run: sh tools/card_id.sh "$HEAD_REF" "$PR_TITLE" >> "$GITHUB_OUTPUT"
      - name: check_paths.py
        if: steps.card.outputs.id != ''
        env:
          GH_TOKEN: ${{ github.token }}
          TASK: ${{ steps.card.outputs.id }}
          BASE_REF: ${{ github.base_ref }}
        run: python3 -I tools/check_paths.py --task "$TASK" --base "origin/$BASE_REF" --head HEAD
      # 没有卡号的 PR 不许改 crates/（issue #320）：看改了什么文件，不按分支名前缀做白名单。
      - name: check_paths.py (no card)
        if: steps.card.outputs.id == ''
        env:
          GH_TOKEN: ${{ github.token }}
          BASE_REF: ${{ github.base_ref }}
        run: python3 -I tools/check_paths.py --no-card --base "origin/$BASE_REF" --head HEAD
      - name: check_tdd.py
        if: steps.card.outputs.id != ''
        env:
          TASK: ${{ steps.card.outputs.id }}
          BASE_REF: ${{ github.base_ref }}
          GH_TOKEN: ${{ github.token }}
        run: python3 -I tools/check_tdd.py --task "$TASK" --base "origin/$BASE_REF" --head HEAD
      - name: check_code.py
        env:
          BASE_REF: ${{ github.base_ref }}
        run: python3 -I tools/check_code.py --base "origin/$BASE_REF" --head HEAD

  model:
    runs-on: ${{ vars.LINUX_SMALL_RUNNER || 'ubuntu-24.04' }}
    timeout-minutes: 30
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          persist-credentials: false
      # 冒烟跑一次穷举器；再重新生成向量、golden 日志、两张表，和仓库里的逐字节相同（没有改动、没有多出来的文件）。
      - name: explore.py --quick
        working-directory: model
        run: python3 -I -B explore.py --quick --json "$RUNNER_TEMP/explore_quick.json"
      - name: regenerate vectors, tables, golden logs
        working-directory: model
        run: |
          python3 -I -B gen_vectors.py
          python3 -I -B gen_tables.py
          python3 -I -B gen_golden.py
      - name: generated files are up to date
        run: |
          changed=$(git status --porcelain -- crates/agent-kernel/tests/data docs/04-spec/_generated)
          if [ -n "$changed" ]; then
            echo "$changed"
            git diff --stat -- crates/agent-kernel/tests/data docs/04-spec/_generated
            echo "::error::files generated by model/ differ from the repository; rerun the generators (model/README.md) and commit the result"
            exit 1
          fi

  offline:
    runs-on: ${{ vars.LINUX_RUNNER || 'ubuntu-24.04' }}
    timeout-minutes: 60
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          fetch-depth: 0
          persist-credentials: false
      - name: toolchain
        run: |
          channel=$(sed -n 's/^channel *= *"\([^"]*\)".*/\1/p' rust-toolchain.toml)
          if [ -z "$channel" ]; then
            echo "::error::no channel found in rust-toolchain.toml"
            exit 1
          fi
          rustup toolchain install "$channel" --profile minimal
          rustup run "$channel" rustc --version
      # runner 的盘只有几十 GB；全工作区编测试（target/debug）曾把盘写满（链接器 bus error、测试报 No space left on device）。
      # 先删掉镜像里用不到的预装目录，再把 dev/test 的调试信息关掉（下面跑测试时的 CARGO_PROFILE_DEV_DEBUG=0、CARGO_PROFILE_TEST_DEBUG=0）。
      - name: free disk space
        run: |
          df -h /
          sudo rm -rf /usr/local/lib/android /usr/share/dotnet
          df -h /
      - uses: Swatinem/rust-cache@d1527c8f67ef9af357290475d4af4b0fab8f12e0 # v2.9.3
      # 先在有网的时候把全部依赖的源码拿下来，并装好 nextest（整名过滤只它支持）。
      - name: cargo fetch
        run: cargo fetch --locked
      - uses: taiki-e/install-action@b1bff72f9b577aab3eca17ec2d85fb5926c2c457 # v2.90.19
        with:
          tool: cargo-nextest@0.9.152
      - name: filter without network expression
        run: python3 -I tools/outer.py filter --on linux --not-due --config-blocking-out "$RUNNER_TEMP/nextest-offline.toml" > /dev/null
      # 再在没有网的网络命名空间里跑全部测试：里面先把回环网卡打开（测试要监听 127.0.0.1:0），
      # 再换回 runner 用户跑 cargo（工具链和依赖缓存都在这个用户的目录里）。
      - name: cargo test without network
        run: |
          sudo unshare -n -- sh -c 'ip link set lo up && runuser -u "$1" -- env PATH="$2" HOME="$3" CARGO_HOME="$4" RUSTUP_HOME="$5" CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0 cargo nextest run --workspace --all-targets --locked --offline --no-tests=fail --profile ci --config-file "$6" && runuser -u "$1" -- env PATH="$2" HOME="$3" CARGO_HOME="$4" RUSTUP_HOME="$5" CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0 cargo test --workspace --doc --locked --offline' \
            sh "$(id -un)" "$PATH" "$HOME" "${CARGO_HOME:-$HOME/.cargo}" "${RUSTUP_HOME:-$HOME/.rustup}" "$RUNNER_TEMP/nextest-offline.toml"
      - name: disk after tests
        if: always()
        run: df -h /

  block-status:
    if: always() && github.event_name == 'push' && github.ref == 'refs/heads/main'
    needs: [test, test-macos, test-windows]
    runs-on: ${{ vars.LINUX_SMALL_RUNNER || 'ubuntu-24.04' }}
    timeout-minutes: 15
    permissions:
      contents: read
      actions: read
      statuses: write
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          fetch-depth: 0
          persist-credentials: false
      - uses: actions/download-artifact@9000827ccba6bdab643e8b6fd33ac0654aef8333 # v8.0.2
        with:
          pattern: outer-results-*
          path: target/outer/results
      - name: outer.py report
        env:
          GH_TOKEN: ${{ github.token }}
        run: python3 -I tools/outer.py report --on linux --results target/outer/results

  changes:
    # 判断这个 PR 要不要跑 macOS、Windows（16-ci-and-gates.md#ci）。不是必过检查。
    # PR 上：带 os-matrix 标签（用 API 读，建 PR 时带的标签第一遍就生效），或者卡的 os/用例/外环写着要
    # macOS、Windows，或者改到下面列出的路径，就输出 os=true；都不是就输出 os=false，两个系统跳过。
    # push 到 main 时直接 os=true（三个系统全跑）。
    # 这一步失败时 test-macos、test-windows 照样跑（它们的条件里有 needs.changes.result != 'success'）。
    runs-on: ${{ vars.LINUX_SMALL_RUNNER || 'ubuntu-24.04' }}
    timeout-minutes: 10
    permissions:
      contents: read
      pull-requests: read
    outputs:
      os: ${{ steps.detect.outputs.os }}
    steps:
      # PR 上检出的是 GitHub 造的合并提交，HEAD^1 是目标分支，git diff HEAD^1 HEAD 就是这个 PR 改的文件。
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          fetch-depth: 2
          persist-credentials: false
      - name: detect os-matrix paths
        id: detect
        env:
          GH_TOKEN: ${{ github.token }}
          PR: ${{ github.event.pull_request.number }}
          REPO: ${{ github.repository }}
        run: |
          if [ "${{ github.event_name }}" != "pull_request" ]; then
            echo "not a pull_request: os=true"
            echo "os=true" >> "$GITHUB_OUTPUT"
            exit 0
          fi
          labels=$(gh pr view "$PR" --repo "$REPO" --json labels --jq '.labels[].name')
          if printf '%s\n' "$labels" | grep -x os-matrix >/dev/null; then
            echo "label os-matrix: os=true"
            echo "os=true" >> "$GITHUB_OUTPUT"
            exit 0
          fi
          case "${GITHUB_HEAD_REF:-}" in
            task/*)
              card="${GITHUB_HEAD_REF#task/}"
              if python3 -I - "$card" <<'INLINE'
          import glob, json, sys
          card = sys.argv[1]
          want = False
          for f in glob.glob("docs/tasks/*.json") + ["docs/proposals/p15/batch0-cards.json"]:
              try:
                  data = json.load(open(f, encoding="utf-8"))
              except (OSError, ValueError):
                  continue
              for t in data.get("tasks") or []:
                  if isinstance(t, dict) and t.get("id") == card:
                      systems = list(t.get("os") or []) + [x for c in t.get("cases") or [] if isinstance(c, dict) for x in c.get("os") or []]
                      if "macos" in systems or "windows" in systems:
                          want = True
          try:
              blocks = json.load(open("docs/tasks/blocks.json", encoding="utf-8"))
          except (OSError, ValueError):
              blocks = {}
          for o in blocks.get("outer") or []:
              if not isinstance(o, dict) or card not in (o.get("by") or []):
                  continue
              on = o.get("on") or []
              if "macos" in on or "windows" in on or (not on and o.get("level") != "eval"):
                  want = True
          sys.exit(0 if want else 1)
          INLINE
              then
                echo "::notice::this card needs macos, windows: starting both jobs"
                echo "os=true" >> "$GITHUB_OUTPUT"
                exit 0
              fi
              ;;
          esac
          hit=$(git diff --name-only HEAD^1 HEAD -- \
            ':(glob)crates/*/src/**/os.rs' \
            ':(glob)crates/*/src/**/os_*.rs' \
            ':(glob)crates/*/tests/os_*.rs' \
            ':(glob)crates/*/tests/*/os_*.rs' \
            ':(glob)tests/*/tests/os_*.rs' \
            ':(glob)crates/agent-std/src/env/**' \
            ':(glob)crates/agent-std/src/store/**' \
            ':(glob)crates/agent-std/src/ext/mcp/**' \
            ':(glob)crates/agent-cli/src/os_signals.rs' \
            ':(glob)install/**' \
            ':(glob)tools/package.sh' \
            ':(glob).github/workflows/**' \
            ':(glob).cargo/config.toml' \
            ':(glob)rust-toolchain.toml' \
            ':(glob)Cargo.lock')
          if [ -n "$hit" ]; then
            echo "$hit"
            echo "os=true" >> "$GITHUB_OUTPUT"
          else
            echo "os=false" >> "$GITHUB_OUTPUT"
          fi

  test:
    name: test ${{ matrix.os }}
    permissions:
      contents: read
    runs-on: ${{ vars.LINUX_RUNNER || 'ubuntu-24.04' }}
    timeout-minutes: 90
    env:
      CARGO_PROFILE_DEV_DEBUG: line-tables-only
      CARGO_PROFILE_TEST_DEBUG: line-tables-only
    strategy:
      fail-fast: false
      matrix:
        os: [ubuntu-24.04]
    steps: &test_steps
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          fetch-depth: 0
          persist-credentials: false
      - name: toolchain
        run: |
          channel=$(sed -n 's/^channel *= *"\([^"]*\)".*/\1/p' rust-toolchain.toml)
          if [ -z "$channel" ]; then
            echo "::error::no channel found in rust-toolchain.toml"
            exit 1
          fi
          rustup toolchain install "$channel" --profile minimal
          rustup run "$channel" rustc --version
      # MCP 的验收测试要 Python 3：先用 runner 自带的（没在真的 CI 上核过，缺了就在这里加 actions/setup-python）。
      - name: python
        run: python3 --version || python --version
      # 盘不够时编 debug 和 perf 的 release 会报 No space left on device；先删掉镜像里用不到的预装目录。
      - name: free disk space
        if: runner.os == 'Linux'
        run: |
          df -h /
          sudo rm -rf /usr/local/lib/android /usr/share/dotnet
          df -h /
      - uses: Swatinem/rust-cache@d1527c8f67ef9af357290475d4af4b0fab8f12e0 # v2.9.3
      - uses: taiki-e/install-action@b1bff72f9b577aab3eca17ec2d85fb5926c2c457 # v2.90.19
        with:
          tool: cargo-nextest@0.9.152
      - name: seam log directory
        run: |
          echo "OA_SEAM_LOG=$RUNNER_TEMP/seam-log" >> "$GITHUB_ENV"
          mkdir -p "$RUNNER_TEMP/seam-log"
      # 全部包、全部目标的测试。一个测试都没有算失败（--no-tests=fail）。
      # Linux 上用 ci 档把 JUnit 写到 target/nextest/ci/junit.xml，下一步查关键测试在不在里面。
      - name: cargo nextest (linux)
        if: runner.os == 'Linux'
        run: |
          python3 -I tools/outer.py filter --on linux --not-due --config-blocking-out "$RUNNER_TEMP/nextest-ci.toml" > /dev/null
          cargo nextest run --workspace --all-targets --locked --no-tests=fail --profile ci --config-file "$RUNNER_TEMP/nextest-ci.toml"
      - name: cargo nextest (macos, windows)
        if: runner.os != 'Linux'
        run: |
          if [ "$RUNNER_OS" = "macOS" ]; then sys=macos; else sys=windows; fi
          python3 -I tools/outer.py filter --on "$sys" --not-due --config-blocking-out "$RUNNER_TEMP/nextest-ci.toml" > /dev/null
          cargo nextest run --workspace --all-targets --locked --no-tests=fail --profile ci --config-file "$RUNNER_TEMP/nextest-ci.toml"
      - name: check_required_tests.py
        if: runner.os == 'Linux'
        run: python3 -I tools/check_required_tests.py target/nextest/ci/junit.xml
      - name: keep first-round junit
        if: always()
        run: |
          mkdir -p "$RUNNER_TEMP/junit-first"
          cp target/nextest/ci/junit.xml "$RUNNER_TEMP/junit-first/junit.xml" || true
      - name: outer.py non-due checks
        if: ${{ !cancelled() }}
        continue-on-error: true
        timeout-minutes: 20
        run: |
          if [ "$RUNNER_OS" = "Linux" ]; then sys=linux; elif [ "$RUNNER_OS" = "macOS" ]; then sys=macos; else sys=windows; fi
          expr=$(python3 -I tools/outer.py filter --on "$sys" --not-due --config-out "$RUNNER_TEMP/nextest-outer.toml")
          if [ "$expr" != "none()" ]; then
            cargo nextest run --workspace --all-targets --locked --no-tests=pass --profile ci --config-file "$RUNNER_TEMP/nextest-outer.toml"
          fi
      - name: keep non-due junit
        if: always()
        run: cp target/nextest/ci/junit.xml "$RUNNER_TEMP/junit-first/junit-non-due.xml" || true
      - uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2
        if: always()
        with:
          name: junit-${{ runner.os == 'Linux' && 'linux' || runner.os == 'macOS' && 'macos' || 'windows' }}
          path: ${{ runner.temp }}/junit-first/
          if-no-files-found: ignore
      # 外环：已到期的检查按系统核；还没轮到的在单独一遍里跑，红着不挡。
      - name: outer.py gate (linux)
        if: runner.os == 'Linux' && !cancelled()
        run: python3 -I tools/outer.py gate --on linux --results "$RUNNER_TEMP/junit-first" --seam-log "$OA_SEAM_LOG"
      - name: outer.py gate (macos)
        if: runner.os == 'macOS' && !cancelled()
        run: python3 -I tools/outer.py gate --on macos --results "$RUNNER_TEMP/junit-first" --seam-log "$OA_SEAM_LOG"
      - name: outer.py gate (windows)
        if: runner.os == 'Windows' && !cancelled()
        run: python3 -I tools/outer.py gate --on windows --results "$RUNNER_TEMP/junit-first" --seam-log "$OA_SEAM_LOG"
      - uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2
        if: always()
        with:
          name: outer-results-${{ runner.os == 'Linux' && 'linux' || runner.os == 'macOS' && 'macos' || 'windows' }}
          path: target/outer/outer-results-*.json
          if-no-files-found: ignore
      # nextest 不跑文档里的测试，单独跑。
      - name: cargo test --doc
        run: cargo test --workspace --doc --locked
      # 两个包的测试件自测点名各跑一次（它们要 testkit 特性；上面的全量跑里特性是靠 dev-dependencies 合上的）。
      # Linux 上全量跑已经跑过它们，`tools/required_tests.txt` 的三行 `*` 保证它们真的跑了；macOS、Windows 没有这个检查，留着。
      - name: testkit_selfcheck
        if: runner.os != 'Linux'
        run: cargo test -p agent-runtime --features testkit --test testkit_selfcheck --locked
      - name: os_selfcheck
        if: runner.os != 'Linux'
        run: cargo test -p agent-runtime --test os_selfcheck --locked
      - name: fake_server_selfcheck
        if: runner.os != 'Linux'
        run: cargo test -p agent-std --features testkit --test fake_server_selfcheck --locked

      # ---- 部署冒烟：打包 → 用安装脚本装进临时目录 → --version、doctor ----
      # 前提：上面已经跑过测试，target/debug/openagent(.exe) 已经编好；这里不再编。

      # 1) 打包。目标三元组用本机的（Linux 上是 gnu，不是 musl）。
      - name: deploy smoke - package
        shell: bash
        run: |
          host=$(rustc -vV | sed -n 's/^host: //p')
          exe=openagent
          case "$host" in *windows*) exe=openagent.exe ;; esac
          if [ ! -f "target/debug/$exe" ]; then
            echo "::error::target/debug/$exe not found; run cargo test (or cargo build) before the deploy smoke"
            exit 1
          fi
          bash tools/package.sh "target/debug/$exe" "$host" "$RUNNER_TEMP/smoke-pkg"
          echo "SMOKE_HOST=$host" >> "$GITHUB_ENV"

      # 2) macOS、Linux：用 install.sh 从包装进临时目录，再跑 --version 和 doctor。
      #    OPEN_AGENT_HOME 指到临时目录，doctor 不碰 runner 的主目录。
      - name: deploy smoke - install and run (unix)
        if: runner.os != 'Windows'
        shell: bash
        run: |
          export OPEN_AGENT_TARGET="$SMOKE_HOST"
          export OPEN_AGENT_HOME="$RUNNER_TEMP/smoke-home"
          mkdir -p "$OPEN_AGENT_HOME"
          sh install/install.sh --from "$RUNNER_TEMP/smoke-pkg" --dir "$RUNNER_TEMP/smoke-bin"
          "$RUNNER_TEMP/smoke-bin/openagent" --version
          "$RUNNER_TEMP/smoke-bin/openagent" doctor

      # 3) Windows：用 Windows PowerShell 5.1（powershell.exe）跑 install.ps1。
      #    -NoModifyPath：PR 里不改 runner 的 PATH（改 PATH 那段在 release.yml 里测）。
      - name: deploy smoke - install and run (windows)
        if: runner.os == 'Windows'
        shell: pwsh
        run: |
          $bin = Join-Path $env:RUNNER_TEMP 'smoke-bin'
          $pkg = Join-Path $env:RUNNER_TEMP 'smoke-pkg'
          $env:OPEN_AGENT_HOME = Join-Path $env:RUNNER_TEMP 'smoke-home'
          New-Item -ItemType Directory -Force -Path $env:OPEN_AGENT_HOME | Out-Null
          powershell.exe -NoProfile -ExecutionPolicy Bypass -File install\install.ps1 -From $pkg -Dir $bin -NoModifyPath
          if ($LASTEXITCODE -ne 0) { throw 'install.ps1 failed' }
          & (Join-Path $bin 'openagent.exe') --version
          if ($LASTEXITCODE -ne 0) { throw 'openagent --version failed' }
          & (Join-Path $bin 'openagent.exe') doctor
          if ($LASTEXITCODE -ne 0) { throw 'openagent doctor failed' }

      # 4) Windows，照用户的方式再装一次：执行策略设成 Restricted（Windows 客户端机器的默认值），
      #    安装脚本当作文本执行（和 irm | iex 一样，只是为了传参数写成 scriptblock），不用 -File、不用 Bypass。
      #    Restricted 不许加载脚本模块（.psm1）：安装脚本要是用了来自脚本模块的命令，这一步会失败。
      #    先确认生效的策略真是 Restricted（否则这一步测不到要测的东西，退出码 2）。
      #    字符串里的 `$LASTEXITCODE 加了反引号：要的是子进程里的值，不是这里的。
      - name: deploy smoke - install under Restricted policy (windows)
        if: runner.os == 'Windows'
        shell: pwsh
        run: |
          $bin = Join-Path $env:RUNNER_TEMP 'smoke-bin-restricted'
          $pkg = Join-Path $env:RUNNER_TEMP 'smoke-pkg'
          $env:OPEN_AGENT_HOME = Join-Path $env:RUNNER_TEMP 'smoke-home'
          powershell.exe -NoProfile -ExecutionPolicy Restricted -Command "if ((Get-ExecutionPolicy) -ne 'Restricted') { Write-Output 'effective execution policy is not Restricted'; exit 2 }; & ([scriptblock]::Create((Get-Content -Raw install\install.ps1))) -From '$pkg' -Dir '$bin' -NoModifyPath; exit `$LASTEXITCODE"
          if ($LASTEXITCODE -ne 0) { throw "install.ps1 under the Restricted execution policy failed (exit $LASTEXITCODE)" }
          & (Join-Path $bin 'openagent.exe') --version
          if ($LASTEXITCODE -ne 0) { throw 'openagent --version failed (Restricted install)' }

      # 5) 坏包：翻转包里一个字节，核对 sha256 必须拒绝，退出 1，stderr 恰好一行。
      - name: deploy smoke - checksum mismatch rejected (unix)
        if: runner.os != 'Windows'
        shell: bash
        run: |
          export OPEN_AGENT_TARGET="$SMOKE_HOST"
          bad="$RUNNER_TEMP/smoke-pkg-bad"
          rm -rf "$bad"
          cp -R "$RUNNER_TEMP/smoke-pkg" "$bad"
          python3 -I -c 'import sys; p=sys.argv[1]; b=bytearray(open(p,"rb").read()); i=len(b)//2; b[i]=b[i]^0xff; open(p,"wb").write(b)' "$bad/openagent-$SMOKE_HOST.tar.gz"
          rm -rf "$RUNNER_TEMP/smoke-bad-bin"
          set +e
          sh install/install.sh --from "$bad" --dir "$RUNNER_TEMP/smoke-bad-bin" 2>"$RUNNER_TEMP/smoke-bad.err" >/dev/null
          code=$?
          set -e
          if [ "$code" -ne 1 ]; then
            echo "::error::expected exit 1 for a bad checksum, got $code"
            cat "$RUNNER_TEMP/smoke-bad.err"
            exit 1
          fi
          if [ "$(wc -l < "$RUNNER_TEMP/smoke-bad.err")" -ne 1 ] || ! grep -q '^error: checksum mismatch for ' "$RUNNER_TEMP/smoke-bad.err"; then
            echo "::error::expected one checksum mismatch line on stderr"
            cat "$RUNNER_TEMP/smoke-bad.err"
            exit 1
          fi
          if [ -e "$RUNNER_TEMP/smoke-bad-bin/openagent" ]; then
            echo "::error::a bad package installed openagent"
            exit 1
          fi

      - name: deploy smoke - checksum mismatch rejected (windows)
        if: runner.os == 'Windows'
        shell: pwsh
        run: |
          $pkg = Join-Path $env:RUNNER_TEMP 'smoke-pkg'
          $bad = Join-Path $env:RUNNER_TEMP 'smoke-pkg-bad'
          if (Test-Path $bad) { Remove-Item -Recurse -Force $bad }
          Copy-Item -Recurse -Path $pkg -Destination $bad
          $zip = Join-Path $bad ("openagent-" + $env:SMOKE_HOST + ".zip")
          $b = [IO.File]::ReadAllBytes($zip)
          $i = [int]($b.Length / 2)
          $b[$i] = $b[$i] -bxor 0xFF
          [IO.File]::WriteAllBytes($zip, $b)
          $bin = Join-Path $env:RUNNER_TEMP 'smoke-bad-bin'
          if (Test-Path $bin) { Remove-Item -Recurse -Force $bin }
          $outFile = Join-Path $env:RUNNER_TEMP 'smoke-bad.out'
          $errFile = Join-Path $env:RUNNER_TEMP 'smoke-bad.err'
          $proc = Start-Process -FilePath 'powershell.exe' -ArgumentList @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', 'install\install.ps1', '-From', $bad, '-Dir', $bin, '-NoModifyPath') -Wait -PassThru -NoNewWindow -RedirectStandardOutput $outFile -RedirectStandardError $errFile
          $code = $proc.ExitCode
          if ($code -ne 1) { throw "expected exit 1 for a bad checksum, got ${code}" }
          $lines = @(Get-Content -LiteralPath $errFile)
          if ($lines.Count -ne 1 -or -not $lines[0].StartsWith('error: checksum mismatch for')) {
            throw "expected one checksum mismatch line on stderr, got: $($lines -join ' | ')"
          }
          if (Test-Path (Join-Path $bin 'openagent.exe')) { throw 'a bad package installed openagent.exe' }
          exit 0

      # 6) 已有同名文件：自己的程序能升级；外来的、符号链接、目录没 --force 都拒绝。
      - name: deploy smoke - existing installs (unix)
        if: runner.os != 'Windows'
        shell: bash
        run: |
          export OPEN_AGENT_TARGET="$SMOKE_HOST"
          export OPEN_AGENT_HOME="$RUNNER_TEMP/smoke-home"
          sh install/install.sh --from "$RUNNER_TEMP/smoke-pkg" --dir "$RUNNER_TEMP/smoke-bin"
          version=$("$RUNNER_TEMP/smoke-bin/openagent" --version)
          case "$version" in
            "openagent "*) ;;
            *) echo "::error::version output does not start with openagent: $version"; exit 1 ;;
          esac
          foreign="$RUNNER_TEMP/smoke-foreign"
          rm -rf "$foreign"
          mkdir -p "$foreign"
          script="$foreign/openagent"
          printf '#!/bin/sh\necho "other 1.0"\n' > "$script"
          chmod 755 "$script"
          hash_file() {
            if command -v sha256sum >/dev/null 2>&1; then
              sha256sum "$1" | cut -d' ' -f1
            else
              shasum -a 256 "$1" | cut -d' ' -f1
            fi
          }
          before=$(hash_file "$script")
          set +e
          sh install/install.sh --from "$RUNNER_TEMP/smoke-pkg" --dir "$foreign" 2>"$RUNNER_TEMP/smoke-foreign.err" >/dev/null
          code=$?
          set -e
          if [ "$code" -ne 1 ] || ! grep -q 'is not this program' "$RUNNER_TEMP/smoke-foreign.err"; then
            echo "::error::expected a foreign openagent to be rejected"
            cat "$RUNNER_TEMP/smoke-foreign.err"
            exit 1
          fi
          if [ "$(hash_file "$script")" != "$before" ]; then
            echo "::error::foreign script was changed without --force"
            exit 1
          fi
          sh install/install.sh --from "$RUNNER_TEMP/smoke-pkg" --dir "$foreign" --force
          version=$("$foreign/openagent" --version)
          case "$version" in
            "openagent "*) ;;
            *) echo "::error::forced install did not replace the foreign file: $version"; exit 1 ;;
          esac
          linkdir="$RUNNER_TEMP/smoke-link"
          rm -rf "$linkdir"
          mkdir -p "$linkdir"
          touch "$linkdir/target"
          ln -s target "$linkdir/openagent"
          set +e
          sh install/install.sh --from "$RUNNER_TEMP/smoke-pkg" --dir "$linkdir" 2>"$RUNNER_TEMP/smoke-link.err" >/dev/null
          code=$?
          set -e
          if [ "$code" -ne 1 ] || ! grep -q 'is a symlink' "$RUNNER_TEMP/smoke-link.err"; then
            echo "::error::expected a symlink openagent to be rejected"
            cat "$RUNNER_TEMP/smoke-link.err"
            exit 1
          fi
          if [ ! -L "$linkdir/openagent" ]; then
            echo "::error::symlink was replaced without --force"
            exit 1
          fi
          dirdir="$RUNNER_TEMP/smoke-dir"
          rm -rf "$dirdir"
          mkdir -p "$dirdir/openagent"
          set +e
          sh install/install.sh --from "$RUNNER_TEMP/smoke-pkg" --dir "$dirdir" 2>"$RUNNER_TEMP/smoke-dir.err" >/dev/null
          code=$?
          set -e
          if [ "$code" -ne 1 ] || ! grep -q 'is a directory' "$RUNNER_TEMP/smoke-dir.err"; then
            echo "::error::expected a directory openagent to be rejected"
            cat "$RUNNER_TEMP/smoke-dir.err"
            exit 1
          fi

      - name: deploy smoke - existing installs (windows)
        if: runner.os == 'Windows'
        shell: pwsh
        run: |
          $pkg = Join-Path $env:RUNNER_TEMP 'smoke-pkg'
          $dir = Join-Path $env:RUNNER_TEMP 'smoke-foreign-win'
          if (Test-Path $dir) { Remove-Item -Recurse -Force $dir }
          New-Item -ItemType Directory -Force -Path $dir | Out-Null
          $exe = Join-Path $dir 'openagent.exe'
          Copy-Item -LiteralPath 'C:\Windows\System32\hostname.exe' -Destination $exe
          $beforeHash = (Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash
          $outFile = Join-Path $env:RUNNER_TEMP 'smoke-foreign-win.out'
          $errFile = Join-Path $env:RUNNER_TEMP 'smoke-foreign-win.err'
          $proc = Start-Process -FilePath 'powershell.exe' -ArgumentList @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', 'install\install.ps1', '-From', $pkg, '-Dir', $dir, '-NoModifyPath') -Wait -PassThru -NoNewWindow -RedirectStandardOutput $outFile -RedirectStandardError $errFile
          $code = $proc.ExitCode
          $text = Get-Content -LiteralPath $errFile -Raw
          if ($code -ne 1 -or $null -eq $text -or -not ($text -match 'is not this program')) {
            throw "expected a foreign openagent.exe to be rejected, got exit ${code}: $text"
          }
          $afterHash = (Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash
          if ($afterHash -ne $beforeHash) { throw 'foreign openagent.exe changed without -Force' }
          & powershell.exe -NoProfile -ExecutionPolicy Bypass -File install\install.ps1 -From $pkg -Dir $dir -NoModifyPath -Force
          if ($LASTEXITCODE -ne 0) { throw 'install.ps1 -Force failed' }
          $version = (& (Join-Path $dir 'openagent.exe') --version | Out-String).Trim()
          $versionCode = $LASTEXITCODE
          if ($versionCode -ne 0 -or -not $version.StartsWith('openagent ')) {
            throw "openagent.exe --version did not report openagent: $version"
          }
          $old = Join-Path $dir 'openagent.exe.old'
          Set-Content -LiteralPath $old -Value 'marker-before-third-install'
          $markerHash = (Get-FileHash -LiteralPath $old -Algorithm SHA256).Hash
          & powershell.exe -NoProfile -ExecutionPolicy Bypass -File install\install.ps1 -From $pkg -Dir $dir -NoModifyPath
          if ($LASTEXITCODE -ne 0) { throw 'third install.ps1 failed' }
          if (-not (Test-Path -LiteralPath $old)) { throw 'openagent.exe.old is missing after the third install' }
          $oldHash = (Get-FileHash -LiteralPath $old -Algorithm SHA256).Hash
          if ($oldHash -eq $markerHash) { throw 'openagent.exe.old still has the marker text' }

      # 7) 坏包覆盖已装的版本：安装失败，原来的版本照旧能用。
      - name: deploy smoke - corrupt package keeps installed version (unix)
        if: runner.os != 'Windows'
        shell: bash
        run: |
          export OPEN_AGENT_TARGET="$SMOKE_HOST"
          before=$("$RUNNER_TEMP/smoke-bin/openagent" --version)
          pkg="$RUNNER_TEMP/smoke-pkg-bad-old"
          rm -rf "$pkg"
          cp -R "$RUNNER_TEMP/smoke-pkg" "$pkg"
          python3 -I -c 'import sys; p=sys.argv[1]; b=bytearray(open(p,"rb").read()); i=len(b)//2; b[i]=b[i]^0xff; open(p,"wb").write(b)' "$pkg/openagent-$SMOKE_HOST.tar.gz"
          set +e
          sh install/install.sh --from "$pkg" --dir "$RUNNER_TEMP/smoke-bin" 2>"$RUNNER_TEMP/smoke-corrupt.err" >/dev/null
          code=$?
          set -e
          if [ "$code" -ne 1 ] || ! grep -q 'checksum mismatch for' "$RUNNER_TEMP/smoke-corrupt.err"; then
            echo "::error::expected checksum mismatch when overwriting an installed version"
            cat "$RUNNER_TEMP/smoke-corrupt.err"
            exit 1
          fi
          after=$("$RUNNER_TEMP/smoke-bin/openagent" --version)
          if [ "$before" != "$after" ]; then
            echo "::error::installed version changed after a corrupt package"
            exit 1
          fi

      - name: deploy smoke - corrupt package keeps installed version (windows)
        if: runner.os == 'Windows'
        shell: pwsh
        run: |
          $bin = Join-Path $env:RUNNER_TEMP 'smoke-bin'
          $before = (& (Join-Path $bin 'openagent.exe') --version | Out-String)
          $bad = Join-Path $env:RUNNER_TEMP 'smoke-pkg-bad-old'
          if (Test-Path $bad) { Remove-Item -Recurse -Force $bad }
          Copy-Item -Recurse -Path (Join-Path $env:RUNNER_TEMP 'smoke-pkg') -Destination $bad
          $zip = Join-Path $bad ("openagent-" + $env:SMOKE_HOST + ".zip")
          $b = [IO.File]::ReadAllBytes($zip)
          $i = [int]($b.Length / 2)
          $b[$i] = $b[$i] -bxor 0xFF
          [IO.File]::WriteAllBytes($zip, $b)
          $outFile = Join-Path $env:RUNNER_TEMP 'smoke-corrupt.out'
          $errFile = Join-Path $env:RUNNER_TEMP 'smoke-corrupt.err'
          $proc = Start-Process -FilePath 'powershell.exe' -ArgumentList @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', 'install\install.ps1', '-From', $bad, '-Dir', $bin, '-NoModifyPath') -Wait -PassThru -NoNewWindow -RedirectStandardOutput $outFile -RedirectStandardError $errFile
          $code = $proc.ExitCode
          $text = Get-Content -LiteralPath $errFile -Raw
          if ($code -ne 1 -or $null -eq $text -or -not ($text -match 'checksum mismatch for')) {
            throw "expected checksum mismatch when overwriting an installed version, got exit ${code}: $text"
          }
          $after = (& (Join-Path $bin 'openagent.exe') --version | Out-String)
          if ($after -ne $before) { throw 'installed version changed after a corrupt package' }

      # 8) 升级不动用户数据：HOME 和 OPEN_AGENT_HOME 都指到新目录，装完三个文件的 sha256 不变。
      - name: deploy smoke - upgrade keeps user data (unix)
        if: runner.os != 'Windows'
        shell: bash
        run: |
          export OPEN_AGENT_TARGET="$SMOKE_HOST"
          home="$RUNNER_TEMP/keep-user"
          data="$home/.open-agent"
          rm -rf "$home"
          mkdir -p "$data/sessions/keep.blobs"
          printf '%s' '# keep' > "$data/config.toml"
          printf '%s' '{"events":[]}' > "$data/sessions/keep.jsonl"
          printf '%s' 'blob' > "$data/sessions/keep.blobs/0000000000000000000000000000000000000000000000000000000000000000"
          hash_file() {
            if command -v sha256sum >/dev/null 2>&1; then
              sha256sum "$1" | cut -d' ' -f1
            else
              shasum -a 256 "$1" | cut -d' ' -f1
            fi
          }
          cfg_hash=$(hash_file "$data/config.toml")
          jsonl_hash=$(hash_file "$data/sessions/keep.jsonl")
          blob_hash=$(hash_file "$data/sessions/keep.blobs/0000000000000000000000000000000000000000000000000000000000000000")
          HOME="$home" OPEN_AGENT_HOME="$data" sh install/install.sh --from "$RUNNER_TEMP/smoke-pkg" --dir "$RUNNER_TEMP/smoke-bin"
          if [ ! -f "$data/config.toml" ] || [ "$(hash_file "$data/config.toml")" != "$cfg_hash" ]; then
            echo "::error::user data changed: $data/config.toml"
            exit 1
          fi
          if [ ! -f "$data/sessions/keep.jsonl" ] || [ "$(hash_file "$data/sessions/keep.jsonl")" != "$jsonl_hash" ]; then
            echo "::error::user data changed: $data/sessions/keep.jsonl"
            exit 1
          fi
          if [ ! -f "$data/sessions/keep.blobs/0000000000000000000000000000000000000000000000000000000000000000" ] || [ "$(hash_file "$data/sessions/keep.blobs/0000000000000000000000000000000000000000000000000000000000000000")" != "$blob_hash" ]; then
            echo "::error::user data changed: $data/sessions/keep.blobs"
            exit 1
          fi

      - name: deploy smoke - upgrade keeps user data (windows)
        if: runner.os == 'Windows'
        shell: pwsh
        run: |
          $bin = Join-Path $env:RUNNER_TEMP 'smoke-bin'
          $homeDir = Join-Path $env:RUNNER_TEMP 'keep-user'
          $data = Join-Path $homeDir '.open-agent'
          if (Test-Path $homeDir) { Remove-Item -Recurse -Force $homeDir }
          $sessions = Join-Path $data 'sessions'
          $blobs = Join-Path $sessions 'keep.blobs'
          New-Item -ItemType Directory -Force -Path $blobs | Out-Null
          $blobName = '0' * 64
          $cfg = Join-Path $data 'config.toml'
          $jsonl = Join-Path $sessions 'keep.jsonl'
          $blob = Join-Path $blobs $blobName
          [IO.File]::WriteAllText($cfg, '# keep')
          [IO.File]::WriteAllText($jsonl, '{"events":[]}')
          [IO.File]::WriteAllText($blob, 'blob')
          $cfgHash = (Get-FileHash -LiteralPath $cfg -Algorithm SHA256).Hash
          $jsonlHash = (Get-FileHash -LiteralPath $jsonl -Algorithm SHA256).Hash
          $blobHash = (Get-FileHash -LiteralPath $blob -Algorithm SHA256).Hash
          $env:USERPROFILE = $homeDir
          $env:OPEN_AGENT_HOME = $data
          & powershell.exe -NoProfile -ExecutionPolicy Bypass -File install\install.ps1 -From (Join-Path $env:RUNNER_TEMP 'smoke-pkg') -Dir $bin -NoModifyPath
          if ($LASTEXITCODE -ne 0) { throw 'upgrade install.ps1 failed' }
          foreach ($pair in @(@($cfg, $cfgHash), @($jsonl, $jsonlHash), @($blob, $blobHash))) {
            $path = $pair[0]
            $hash = $pair[1]
            if (-not (Test-Path -LiteralPath $path)) { throw "user data missing: $path" }
            if ((Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ne $hash) { throw "user data changed: $path" }
          }

      # 9) 装好的程序真的能干活：用装进 smoke-bin 的二进制跑一遍 A1。
      - name: deploy smoke - run A1 with installed binary (unix)
        if: runner.os != 'Windows'
        shell: bash
        run: |
          version=$("$RUNNER_TEMP/smoke-bin/openagent" --version)
          case "$version" in
            "openagent "*) ;;
            *) echo "::error::smoke-bin version does not start with openagent: $version"; exit 1 ;;
          esac
          OA_BIN="$RUNNER_TEMP/smoke-bin/openagent" cargo nextest run -p agent-cli --test a1_finish_task --locked

      - name: deploy smoke - run A1 with installed binary (windows)
        if: runner.os == 'Windows'
        shell: pwsh
        run: |
          $bin = Join-Path $env:RUNNER_TEMP 'smoke-bin'
          $env:OA_BIN = Join-Path $bin 'openagent.exe'
          $version = (& $env:OA_BIN --version | Out-String).Trim()
          $code = $LASTEXITCODE
          if ($code -ne 0 -or -not $version.StartsWith('openagent ')) {
            throw "smoke-bin version does not start with openagent: $version"
          }
          cargo nextest run -p agent-cli --test a1_finish_task --locked
          if ($LASTEXITCODE -ne 0) { throw 'a1_finish_task with the installed binary failed' }

      # 性能报告（docs/04-spec/16-ci-and-gates.md#perf）：只在 Linux 上跑 quick 档，先只报数。
      - name: perf
        if: runner.os == 'Linux'
        run: |
          set -o pipefail
          OA_PERF=quick cargo nextest run --release --locked -p agent-std -p agent-runtime -p agent-cli --features agent-runtime/testkit --test perf --no-capture --no-fail-fast 2>&1 | tee perf.txt
      - name: perf summary
        if: always() && runner.os == 'Linux'
        run: |
          { echo '```'; grep -E '^PERF' perf.txt || true; echo '```'; } >> "$GITHUB_STEP_SUMMARY"
      - name: disk after tests
        if: always() && runner.os == 'Linux'
        run: df -h /

  # 同一套步骤，跑 macOS / Windows（步骤和 test 作业是同一份，YAML 锚点 test_steps）。
  # PR 上只在 changes 输出 os=true 时跑（macos-15 按 10x 计费、windows-2025 按 2x），否则跳过。
  test-macos:
    needs: changes
    name: test macos-15
    if: ${{ !cancelled() && (github.event_name != 'pull_request' || needs.changes.result != 'success' || needs.changes.outputs.os == 'true') }}
    permissions:
      contents: read
    runs-on: ${{ vars.MAC_RUNNER || 'macos-15' }}
    timeout-minutes: 90
    env:
      CARGO_PROFILE_DEV_DEBUG: line-tables-only
      CARGO_PROFILE_TEST_DEBUG: line-tables-only
    steps: *test_steps

  test-windows:
    needs: changes
    name: test windows-2025
    if: ${{ !cancelled() && (github.event_name != 'pull_request' || needs.changes.result != 'success' || needs.changes.outputs.os == 'true') }}
    permissions:
      contents: read
    runs-on: windows-2025
    timeout-minutes: 90
    env:
      CARGO_PROFILE_DEV_DEBUG: line-tables-only
      CARGO_PROFILE_TEST_DEBUG: line-tables-only
    steps: *test_steps

  # 作业键保留 cubic-review 不改：分支保护、tools/gate.py 和老测试按这个键认；PR 上显示名是 bot-review。
  cubic-review:
    name: bot-review
    # 除规划第 3 份（下面核它的 97 个路径）外，Cubic 和 Codex 两家都必须审过这一版（Cursor Bugbot、CodeRabbit 可有可无；CodeRabbit 以前提的行内意见仍要有人回）；
    # Cubic 认这个头上的真实审查：全量 review this PR 和增量 incremental review 都算，失败/取消/额度用完/只审旧头都不算；
    # 表里没有的机器人不算审过，它写审查正文/PR 留言只打印“还没登记”不拦；
    # 这个 PR 上所有机器人（user.type == Bot，不管在不在表里）的行内意见都要有非机器人回复，
    # CodeRabbit 只在正文的 cr-comment 也要有非机器人 PR 留言处理结果。加一家见 docs/05-runbook.md。
    # 按需触发：Cubic 和 CodeRabbit 按各自方式叫；完成后只重跑本 job。
    # Cubic 或 Codex 没审这一版 / 有没处理的意见：都红，不许合并。
    if: github.event_name == 'pull_request'
    runs-on: ${{ vars.LINUX_SMALL_RUNNER || 'ubuntu-24.04' }}
    timeout-minutes: 5
    permissions:
      contents: read
      pull-requests: read
      issues: read
      checks: read
    steps:
      # 只读完整历史，不执行 PR 代码。取不到历史时仍走原有审查检查。
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        id: history
        continue-on-error: true
        timeout-minutes: 2
        with:
          fetch-depth: 0
          persist-credentials: false
      - name: require real review and triaged findings
        env:
          GH_TOKEN: ${{ github.token }}
          REPO: ${{ github.repository }}
          PR: ${{ github.event.pull_request.number }}
          HEAD_SHA: ${{ github.event.pull_request.head.sha }}
          DIFF_READY: ${{ steps.history.outcome }}
          BASE_SHA: ${{ github.event.pull_request.base.sha }}
          HEAD_BRANCH: ${{ github.event.pull_request.head.ref }}
          CHANGED_FILES: ${{ github.event.pull_request.changed_files }}
        run: |
          python3 -I - <<'PY'
          import hashlib, html, json, os, re, subprocess, sys, time

          repo, pr, head = os.environ["REPO"], os.environ["PR"], os.environ["HEAD_SHA"]

          if os.environ.get("HEAD_BRANCH", "").startswith("check/"):
              sys.exit("check/ 只存复核材料，不可合入。")

          def additions_only():
              # 只免规划第 3 份：全部差异正好是登记的那 97 个路径，都是新增的普通文件。合过一次就再也用不上。
              base = os.environ["BASE_SHA"]
              count = int(os.environ["CHANGED_FILES"])
              if os.environ["DIFF_READY"] != "success" or count != 97:
                  return False
              if not all(re.fullmatch("[a-f0-9]{40}", s) for s in (base, head)):
                  return False
              def git(*args):
                  return subprocess.check_output(["git", *args], timeout=20)
              if git("rev-parse", "--is-shallow-repository").strip() != b"false":
                  return False
              common = git("merge-base", "--all", base, head).splitlines()
              if len(common) != 1:
                  return False
              raw = git("diff", "--raw", "-z", "--no-ext-diff", "--no-textconv",
                        "-C100%", "--find-copies-harder", common[0].decode("ascii"), head, "--")
              fields = raw.split(b"\0")
              if fields.pop() or len(fields) != 2 * count or len(set(fields[1::2])) != count:
                  return False
              if not all(meta.startswith(b":000000 100644 ") and meta.endswith(b" A") for meta in fields[::2]):
                  return False
              names = b"\n".join(sorted(fields[1::2]))
              return hashlib.sha256(names).hexdigest() == "758418521ad9b40f96163b336c7ce6227474e17d6c5adeba679b832d702cc4ee"

          try:
              if additions_only():
                  print("全部差异正好是规划第 3 份登记的 97 个新文件，免审。")
                  sys.exit(0)
          except (KeyError, ValueError, OSError, subprocess.SubprocessError):
              print("无法完整验证新增文件，继续要求审查。")

          def api(path):
              r = subprocess.run(["gh", "api", "--paginate", "--slurp", f"repos/{repo}/{path}"], capture_output=True, text=True)
              if r.returncode != 0:
                  print(r.stderr, file=sys.stderr)
                  sys.exit(1)
              pages = json.loads(r.stdout) if r.stdout.strip() else []
              out = []
              for page in pages:
                  out.extend(page if isinstance(page, list) else [page])
              return out

          def api_one(path):
              r = subprocess.run(["gh", "api", f"repos/{repo}/{path}"], capture_output=True, text=True)
              if r.returncode != 0:
                  print(r.stderr, file=sys.stderr)
                  sys.exit(1)
              return json.loads(r.stdout) if r.stdout.strip() else {}

          def roots_for():
              inline = api(f"pulls/{pr}/comments?per_page=100")
              return [c for c in inline if (c.get("user") or {}).get("type") == "Bot"
                      and c.get("in_reply_to_id") is None]

          def is_bot(user, row):
              u = user or {}
              return u.get("login") == row.get("login") and u.get("type") == "Bot"

          def not_bot(comment, rows):
              u = comment.get("user") or {}
              return u.get("type") != "Bot" and u.get("login") not in ({r.get("login") for r in rows} | {"coderabbitai", "cubic-dev-ai"})

          BOTS = [
              {"name": "CodeRabbit", "login": "coderabbitai[bot]", "app": "coderabbitai", "mode": "coderabbit", "required": False},
              {"name": "Codex", "login": "chatgpt-codex-connector[bot]", "app": "", "mode": "codex", "required": True},
              {"name": "Cubic", "login": "cubic-dev-ai[bot]", "app": "cubic-dev-ai", "mode": "cubic", "required": True},
              {"name": "Cursor Bugbot", "login": "cursor[bot]", "app": "cursor", "mode": "cursor", "required": False},
          ]

          def check_runs_for(row):
              runs = []
              page = 1
              while True:
                  data = api_one(f"commits/{head}/check-runs?per_page=100&page={page}")
                  if isinstance(data, dict):
                      batch = data.get("check_runs") or []
                      total = data.get("total_count")
                  elif isinstance(data, list):
                      batch, total = data, None
                  else:
                      batch, total = [], None
                  runs.extend(batch)
                  if not batch or not isinstance(total, int) or len(runs) >= total:
                      break
                  page += 1
              return [c for c in runs if (c.get("app") or {}).get("slug") == row.get("app")]

          def code_check_error(row):
              cbs = check_runs_for(row)
              if not cbs:
                  return f"没有 {row.get('app')} 的检查"
              latest = max(cbs, key=lambda c: c.get("id", 0))
              out = latest.get("output") or {}
              title = out.get("title")
              if latest.get("status") != "completed" or latest.get("conclusion") != "success" or title != "Finished":
                  return (f"{row.get('name')} 检查不是 Finished：status={latest.get('status')} "
                          f"conclusion={latest.get('conclusion')} title={title!r}")
              return ""

          def code_summary_error(row, comments):
              seen = None
              for c in comments:
                  if not is_bot(c.get("user"), row):
                      continue
                  body = c.get("body") or ""
                  for m in re.finditer(r"<!--\s*final_review_risk_coverage:(\{.*?\})\s*-->", body, re.S):
                      try:
                          data = json.loads(m.group(1))
                      except ValueError:
                          continue
                      seen = data
                      if data.get("coveredCommitId") == head and data.get("kind") == "reviewed":
                          return ""
              if seen is None:
                  return f"没有 {row.get('login')} 的 final_review_risk_coverage 总结"
              if seen.get("coveredCommitId") != head:
                  return f"{row.get('name')} 总结 coveredCommitId={seen.get('coveredCommitId')} 不是 {head}"
              return f"{row.get('name')} 总结 kind={seen.get('kind')!r} 不是 reviewed"

          def cr_title(body, pos):
              start = body.rfind("<li>", 0, pos)
              block = body[start:pos] if start != -1 else body[:pos]
              m = re.search(r"<strong>(.*?)</strong>", block, re.S)
              if not m:
                  return "Outside diff"
              text = re.sub(r"<[^>]+>", "", m.group(1))
              return html.unescape(text).strip() or "Outside diff"

          def marker_result(body, marker):
              next_marker = re.compile(r"cr-comment:v1:[0-9a-f]{24}")
              start = 0
              while True:
                  idx = body.find(marker, start)
                  if idx == -1:
                      return False
                  after = idx + len(marker)
                  nxt = next_marker.search(body, after)
                  segment = body[after:nxt.start() if nxt else len(body)]
                  cleaned = segment.strip().strip("`\"'*_~").strip()
                  if cleaned and any(ch.isalnum() for ch in cleaned):
                      return True
                  start = after

          def code_outside(comments, inline, row):
              inline_marks = set()
              for c in inline:
                  if is_bot(c.get("user"), row) and c.get("in_reply_to_id") is None:
                      inline_marks.update(re.findall(r"cr-comment:v1:([0-9a-f]{24})", c.get("body") or ""))
              outside = {}
              for r in api(f"pulls/{pr}/reviews?per_page=100"):
                  if not is_bot(r.get("user"), row):
                      continue
                  body = r.get("body") or ""
                  on_head = r.get("commit_id") == head
                  for m in re.finditer(r"cr-comment:v1:([0-9a-f]{24})", body):
                      cid = m.group(1)
                      if cid not in inline_marks:
                          title = cr_title(body, m.start())
                          old_title, old_head = outside.get(cid, (title, False))
                          outside[cid] = (old_title, old_head or on_head)
              missing = []
              for cid in sorted(outside):
                  marker = f"cr-comment:v1:{cid}"
                  done = False
                  for c in comments:
                      if not not_bot(c, [row]):
                          continue
                      if marker_result(c.get("body") or "", marker):
                          done = True
                          break
                  if not done:
                      title, on_head = outside[cid]
                      missing.append((cid, title, on_head))
              return missing

          def has_bot_inline(row, inline):
              return any(is_bot(c.get("user"), row) and c.get("in_reply_to_id") is None
                         for c in inline)

          def codex_state(row, comments):
              state, old, last_quota = None, False, False
              for c in comments:
                  if not is_bot(c.get("user"), row):
                      continue
                  body = c.get("body") or ""
                  last_quota = "codex usage limit" in body.lower()
                  if last_quota:
                      continue
                  for m in re.finditer(r"<!--\s*codex-review-state:v1\s+(\{.*?\})\s*-->", body, re.S):
                      try:
                          data = json.loads(m.group(1))
                      except ValueError:
                          continue
                      review = data.get("code_review") or {}
                      sha = review.get("commit_sha")
                      if sha == head:
                          state = review
                      elif sha:
                          old = True
              return state, last_quota, old

          def code_quota(row):
              cbs = check_runs_for(row)
              if not cbs:
                  return False
              latest = max(cbs, key=lambda c: c.get("id", 0))
              title = (latest.get("output") or {}).get("title") or ""
              return "rate limit" in title.lower()

          def cursor_review(row):
              cbs = [c for c in check_runs_for(row) if c.get("name") == "Cursor Bugbot"]
              if not cbs:
                  return False, None
              latest = max(cbs, key=lambda c: c.get("id", 0))
              out = latest.get("output") or {}
              ok = (latest.get("status") == "completed"
                    and latest.get("conclusion") in ("success", "neutral")
                    and out.get("title") == "Bugbot Review")
              return ok, latest

          def unknown_notices(rows, comments):
              logins = {r.get("login") for r in rows if r.get("login")}
              unknown = {}
              for r in api(f"pulls/{pr}/reviews?per_page=100"):
                  u = r.get("user") or {}
                  if u.get("type") == "Bot" and u.get("login") not in logins and (r.get("body") or "").strip():
                      unknown[u.get("login") or "未知机器人"] = True
              for c in comments:
                  u = c.get("user") or {}
                  if u.get("type") == "Bot" and u.get("login") not in logins and (c.get("body") or "").strip():
                      unknown[u.get("login") or "未知机器人"] = True
              return [f"{login} 还没登记，它写在总评里的意见要人看" for login in sorted(unknown)]

          def untriaged_bot_inline(rows):
              inline = api(f"pulls/{pr}/comments?per_page=100")
              grouped = {}
              for root in roots_for():
                  replies = [c for c in inline if c.get("in_reply_to_id") == root.get("id")]
                  if any(not_bot(r, rows) for r in replies):
                      continue
                  u = root.get("user") or {}
                  row = next((r for r in rows if r.get("login") == u.get("login")), None)
                  legacy = {"cubic-dev-ai[bot]": "Cubic"}
                  label = row["name"] if row else legacy.get(u.get("login"), u.get("login") or "未知机器人")
                  loc = f"{root.get('path')}:{(root.get('original_line') or root.get('line') or '?')}"
                  grouped.setdefault(label, []).append(loc)
              return grouped

          CUBIC_QUOTA = ("can't start this review", "monthly review limit", "usage limit")
          CUBIC_FAILED = ("couldn't run", "could not run", "can't run", "cannot run",
                          "failed to run", "unable to run", "unable to review", "skipping", "skipped")
          CUBIC_OK_TITLE = "AI review completed"

          def cubic_summary(review):
              body = re.sub(r"<!--.*?-->", "", review.get("body") or "", flags=re.S).strip()
              line = body.split("\n", 1)[0].strip().lower()
              if re.match(r"^\*\*[^*]*\bissues?\s+(?:found|remains?|were addressed)\b[^*]*\*\*", line):
                  return line
              return ""

          def cubic_counts(review):
              line = cubic_summary(review)
              remaining = sum(int(n) for n in re.findall(
                  r"(\d+)\s+(?:existing\s+)?issues?\s+remains?\b", line))
              found = sum(int(n) for n in re.findall(
                  r"(\d+)\s+(?:new\s+)?issues?\s+found\b", line))
              return remaining, found

          def cubic_found(review):
              remaining, found = cubic_counts(review)
              return remaining + found

          def cubic_quota_text(text):
              low = (text or "").replace("\u2019", "'").lower()
              return any(w in low for w in CUBIC_QUOTA)

          def cubic_failed_text(text):
              low = (text or "").replace("\u2019", "'").lower()
              return any(w in low for w in CUBIC_FAILED)

          def cubic_cancelled_text(text):
              low = (text or "").lower()
              return "cancelled" in low or "canceled" in low

          def cubic_check_text(latest):
              out = (latest or {}).get("output") or {}
              return " ".join(str(out.get(k) or "") for k in ("title", "summary", "text")).strip()

          def cubic_check_ok(latest):
              if latest is None:
                  return False
              out = latest.get("output") or {}
              return (latest.get("status") == "completed"
                      and latest.get("conclusion") == "success"
                      and out.get("title") == CUBIC_OK_TITLE)

          def cubic_state(row, reviews, comments):
              valid = sorted(
                  [r for r in reviews if is_bot(r.get("user"), row)
                   and r.get("commit_id") == head and cubic_summary(r)],
                  key=lambda r: r.get("id", 0))
              review = valid[-1] if valid else None
              cbs = check_runs_for(row)
              latest = max(cbs, key=lambda c: c.get("id", 0)) if cbs else None
              if cubic_check_ok(latest) and review is not None:
                  return True, "审过", review, [], []
              cubic_comments = [c for c in comments if is_bot(c.get("user"), row)]
              latest_comment = max(cubic_comments, key=lambda c: c.get("id", 0)) if cubic_comments else None
              comment_text = (latest_comment or {}).get("body") or ""
              check_text = cubic_check_text(latest)
              out = (latest or {}).get("output") or {}
              status = (latest or {}).get("status")
              conclusion = (latest or {}).get("conclusion")

              def bad_state(kind, detail=""):
                  if kind == "quota":
                      msg = "Cubic 没审这一版：额度用完了（can't start this review / monthly review limit）"
                      return False, "额度用完", None, [msg], ["Cubic 额度用完了，要 owner 定"]
                  if kind == "cancelled":
                      return False, "取消了", None, ["Cubic 审查取消了，这一版没有审过"], []
                  if kind == "running":
                      return False, "在跑", None, ["Cubic 还在跑这一版"], []
                  msg = "Cubic 没跑成，这一版没有审过"
                  if detail:
                      msg += "：" + re.sub(r"\s+", " ", detail)[:160]
                  return False, "没跑成", None, [msg], []

              if latest is not None:
                  if cubic_quota_text(check_text):
                      return bad_state("quota")
                  if status != "completed":
                      return bad_state("running")
                  if conclusion == "cancelled":
                      return bad_state("cancelled")
                  if not cubic_check_ok(latest):
                      if conclusion != "success":
                          return bad_state("failed", f"conclusion={conclusion} title={out.get('title')!r}")
                      return bad_state("failed", f"title={out.get('title')!r} 不是 {CUBIC_OK_TITLE!r}")
                  if review is None:
                      if cubic_quota_text(comment_text):
                          return bad_state("quota")
                      if cubic_cancelled_text(comment_text):
                          return bad_state("cancelled")
                      if cubic_failed_text(comment_text):
                          return bad_state("failed", comment_text)
                      old = [r for r in reviews if is_bot(r.get("user"), row)
                             and r.get("commit_id") != head and cubic_summary(r)]
                      if old:
                          old_sha = max(old, key=lambda r: r.get("id", 0)).get("commit_id")
                          return False, "只审了旧头", None, [
                              f"Cubic 只审了旧头（{str(old_sha)[:12]}），没审这一版（{head[:12]}）"], []
                      return False, "没请", None, [
                          "Cubic 有本版成功检查但缺少这一版认得的审查摘要"], []
              if cubic_quota_text(comment_text):
                  return bad_state("quota")
              if cubic_cancelled_text(comment_text):
                  return bad_state("cancelled")
              if cubic_failed_text(comment_text):
                  return bad_state("failed", comment_text)
              old = [r for r in reviews if is_bot(r.get("user"), row)
                     and r.get("commit_id") != head and cubic_summary(r)]
              if old:
                  old_sha = max(old, key=lambda r: r.get("id", 0)).get("commit_id")
                  return False, "只审了旧头", None, [
                      f"Cubic 只审了旧头（{str(old_sha)[:12]}），没审这一版（{head[:12]}）"], []
              if review is not None:
                  return False, "没审", None, [
                      "Cubic 有本版审查记录但缺少 completed、success、标题 AI review completed 的检查"], []
              return False, "没请", None, ["Cubic 没请这一版（没有这一版的真实审查）"], []


          def evaluate():
              rows = [dict(r) for r in BOTS]
              inline = api(f"pulls/{pr}/comments?per_page=100")
              comments = api(f"issues/{pr}/comments?per_page=100")
              reviews = api(f"pulls/{pr}/reviews?per_page=100")
              reviewed = {}
              labels = {}
              details = []
              errors = []
              quota = []
              for row in rows:
                  mode = row.get("mode") or "default"
                  if mode == "coderabbit":
                      check_err = code_check_error(row)
                      summary_err = code_summary_error(row, comments)
                      reviewed[row["name"]] = not check_err and not summary_err
                      labels[row["name"]] = "审过" if reviewed[row["name"]] else "没审"
                      if check_err:
                          details.append(check_err)
                      if summary_err:
                          details.append(summary_err)
                      if code_quota(row):
                          quota.append(f"{row.get('name')} 额度用完了，要 owner 定")
                  elif mode == "codex":
                      cx, last_quota, old = codex_state(row, comments)
                      cx_status = (cx or {}).get("status")
                      if cx is not None and cx_status == "completed":
                          reviewed[row["name"]] = True
                          labels[row["name"]] = "审过"
                          if cx.get("has_any_findings") is True and not has_bot_inline(row, inline):
                              errors.append(f"{row['name']} 它说有意见，还没看到（整个 PR 上一条它写在代码旁边的意见都没有）")
                      else:
                          reviewed[row["name"]] = False
                          if last_quota:
                              labels[row["name"]] = "没审"
                              quota.append(f"{row.get('name')} 额度用完了，要 owner 定")
                          elif cx is not None and cx_status in ("running", "in_progress"):
                              labels[row["name"]] = "在跑"
                              details.append(f"{row.get('name')} 还在跑这一版")
                          elif cx is not None:
                              labels[row["name"]] = "没跑成"
                              details.append(f"{row.get('name')} 没跑成")
                          elif old:
                              labels[row["name"]] = "没请"
                              details.append(f"{row.get('name')} 没请这一版（它审的是旧版）")
                          else:
                              labels[row["name"]] = "没请"
                              details.append(f"{row.get('name')} 没请")
                  elif mode == "cubic":
                      c_ok, label, review, det, qt = cubic_state(row, reviews, comments)
                      reviewed[row["name"]] = c_ok
                      labels[row["name"]] = label
                      details.extend(det)
                      quota.extend(qt)
                      if c_ok:
                          remaining, found = cubic_counts(review)
                          expected = remaining + found
                          review_id = review.get("id")
                          roots = [c for c in inline if is_bot(c.get("user"), row)
                                   and c.get("in_reply_to_id") is None
                                   and (c.get("pull_request_review_id") == review_id
                                        if review_id is not None else
                                        (c.get("original_commit_id") == head
                                         or c.get("commit_id") == head))]
                          prior = [c for c in inline if is_bot(c.get("user"), row)
                                   and c.get("in_reply_to_id") is None
                                   and review_id is not None
                                   and isinstance(c.get("pull_request_review_id"), int)
                                   and not isinstance(c.get("pull_request_review_id"), bool)
                                   and c.get("pull_request_review_id") < review_id]
                          delivered = len(roots) + (len(prior) if remaining else 0)
                          if len(roots) < found or delivered < expected:
                              errors.append("Cubic 审查说发现了问题，但看到 "
                                            f"{delivered}/{expected} 条行内根评论，继续等或重跑。")
                  elif mode == "cursor":
                      cur_ok, latest = cursor_review(row)
                      reviewed[row["name"]] = cur_ok
                      labels[row["name"]] = "审过" if cur_ok else "没审"
                      if not cur_ok:
                          details.append(f"{row.get('name')} 没有这一版 completed、标题 Bugbot Review 的成功/neutral 检查")
                      elif latest.get("conclusion") == "neutral" and not has_bot_inline(row, inline):
                          errors.append(f"{row.get('name')} 它说有意见，还没看到（整个 PR 上一条它写在代码旁边的意见都没有）")
                  else:
                      labels[row["name"]] = "没审"
                      details.append(f"{row.get('name')} 判法未登记")
              for label, locs in sorted(untriaged_bot_inline(rows).items()):
                  errors.append(f"{label} 行内意见没有别人回复（没回）：" + ", ".join(locs))
              for row in rows:
                  if (row.get("mode") or "default") == "coderabbit":
                      missing_outside = code_outside(comments, inline, row)
                      blocking = [(cid, title) for cid, title, _on_head in missing_outside]
                      if blocking:
                          names = ", ".join(f"cr-comment:v1:{cid}（{title}）" for cid, title in blocking)
                          errors.append(f"{row['name']} 只在正文的意见没有留言处理：" + names)
              notices = unknown_notices(rows, comments)
              required = [row for row in rows if row.get("required")]
              status = "；".join(f"{row['name']} {labels.get(row['name'], '没审')}" for row in required)
              if not all(reviewed[row["name"]] for row in required) or errors:
                  return False, [status] + errors + quota + details + notices
              return True, notices

          deadline = time.time() + 45
          messages = []
          while time.time() < deadline:
              ok, messages = evaluate()
              if ok:
                  for message in messages:
                      print(message)
                  print("审查通过：已登记的机器人已审这一版且意见都处理完。")
                  sys.exit(0)
              time.sleep(15)
          if messages:
              for message in messages:
                  print("::error::" + message)
          else:
              print(f"::error::这一版（{head}）还没有可通过的审查。")
          sys.exit(1)
          PY


  mutants:
    if: github.event_name == 'pull_request'
    permissions:
      contents: read
      actions: read
      issues: read
      pull-requests: read
    runs-on: ${{ vars.MUTANTS_RUNNER || 'ubuntu-24.04' }}
    timeout-minutes: 120
    env:
      CARGO_PROFILE_DEV_DEBUG: 0
      CARGO_PROFILE_TEST_DEBUG: 0
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          ref: ${{ github.event.pull_request.head.sha }}
          fetch-depth: 0
          persist-credentials: false
      - name: free disk space
        run: |
          df -h /
          sudo rm -rf /usr/local/lib/android /usr/share/dotnet
          df -h /
      - name: toolchain
        run: |
          channel=$(sed -n 's/^channel *= *"\([^"]*\)".*/\1/p' rust-toolchain.toml)
          if [ -z "$channel" ]; then
            echo "::error::no channel found in rust-toolchain.toml"
            exit 1
          fi
          rustup toolchain install "$channel" --profile minimal
          rustup component add clippy --toolchain "$channel"
          rustup run "$channel" rustc --version
      - uses: Swatinem/rust-cache@d1527c8f67ef9af357290475d4af4b0fab8f12e0 # v2.9.3
      - uses: taiki-e/install-action@b1bff72f9b577aab3eca17ec2d85fb5926c2c457 # v2.90.19
        with:
          tool: cargo-nextest@0.9.152
      - uses: taiki-e/install-action@b1bff72f9b577aab3eca17ec2d85fb5926c2c457 # v2.90.19
        with:
          tool: cargo-mutants@27.1.0
      - name: card id
        id: card
        env:
          HEAD_REF: ${{ github.head_ref }}
          PR_TITLE: ${{ github.event.pull_request.title }}
        run: sh tools/card_id.sh "$HEAD_REF" "$PR_TITLE" >> "$GITHUB_OUTPUT"
      - name: download first-round junit
        if: steps.card.outputs.id != '' && startsWith(steps.card.outputs.id, 'P15-')
        env:
          GH_TOKEN: ${{ github.token }}
          BASE_REF: ${{ github.base_ref }}
          TASK: ${{ steps.card.outputs.id }}
        run: |
          base=$(git merge-base "origin/$BASE_REF" HEAD)
          revs=$(git rev-list --reverse "$base..HEAD")
          first=${revs%%$'\n'*}
          if [ -z "$first" ]; then echo "no first-round run for -------"; exit 1; fi
          echo "first=${first:0:7}" >> "$GITHUB_ENV"
          echo "first_sha=$first" >> "$GITHUB_ENV"
          if [ "$first" = "$(git rev-parse HEAD)" ]; then
            if python3 -I tools/outer.py single "$TASK" --base "origin/$BASE_REF"; then
              echo "SINGLE_FIRST=1" >> "$GITHUB_ENV"
              echo "single-commit card: proving from break results"
              exit 0
            else
              echo "SKIP_PROOF=1" >> "$GITHUB_ENV"
              echo "first round, nothing to prove yet"
              exit 0
            fi
          fi
          run_id=$(gh run list --repo "$GITHUB_REPOSITORY" --workflow ci.yml --event pull_request --commit "$first" --json databaseId,createdAt --jq 'sort_by(.createdAt) | last | .databaseId')
          if [ -z "$run_id" ] || [ "$run_id" = "null" ]; then echo "no first-round run for ${first:0:7}"; exit 1; fi
          mkdir -p target/tdd/first
          gh run download "$run_id" --repo "$GITHUB_REPOSITORY" -D target/tdd/first -p 'junit-*' || true
          if [ -z "$(find target/tdd/first -name '*.xml' -print -quit)" ]; then echo "no first-round run for ${first:0:7}"; exit 1; fi
      - name: download plan selftest
        continue-on-error: true
        uses: actions/download-artifact@9000827ccba6bdab643e8b6fd33ac0654aef8333 # v8.0.2
        with:
          name: plan-selftest
          path: ${{ runner.temp }}/plan-selftest
      - name: old tests still bite (run)
        if: runner.os == 'Linux'
        timeout-minutes: 30
        env:
          BASE_REF: ${{ github.base_ref }}
          OA_REPO: ${{ github.repository }}
        run: |
          python3 -I tools/old_tests_cli.py --root . --base "origin/$BASE_REF" --head HEAD --timeout 900 --plan-log "$RUNNER_TEMP/plan-selftest/plan-selftest.log" --card "${{ steps.card.outputs.id }}" --report "$RUNNER_TEMP/old-tests-report.json"
      - name: pr body
        if: always()
        env:
          GH_TOKEN: ${{ github.token }}
          REPO: ${{ github.repository }}
          PR_NUMBER: ${{ github.event.pull_request.number }}
        run: |
          gh api "repos/$REPO/pulls/$PR_NUMBER" --jq .body > "$RUNNER_TEMP/pr-body.txt"
          gh api "repos/$REPO/issues/$PR_NUMBER/timeline" --paginate --slurp > "$RUNNER_TEMP/pr-timeline.json"
          gh api "repos/$REPO/issues/$PR_NUMBER/comments" --paginate --slurp > "$RUNNER_TEMP/pr-comments.json"
      - name: old tests still bite (judge)
        if: runner.os == 'Linux'
        env:
          BASE_REF: ${{ github.base_ref }}
          OA_REPO: ${{ github.repository }}
          OA_TIMELINE_JSON: ${{ runner.temp }}/pr-timeline.json
          OA_COMMENTS_JSON: ${{ runner.temp }}/pr-comments.json
        run: |
          python3 -I tools/old_tests_cli.py --root . --base "origin/$BASE_REF" --head HEAD --card "${{ steps.card.outputs.id }}" --judge "$RUNNER_TEMP/old-tests-report.json"
      - name: old tests rust cases
        if: runner.os == 'Linux'
        timeout-minutes: 45
        env:
          OA_OLD_TESTS_RUST: "1"
        run: |
          python3 -I tools/tests/test_old_tests.py RustExamples
      - name: break.py
        env:
          TASK: ${{ steps.card.outputs.id }}
          BASE_REF: ${{ github.base_ref }}
        run: |
          if [ -z "$TASK" ]; then echo "no card id: skip"; exit 0; fi
          python3 -I tools/break.py run --repo . --card "$TASK" --base "origin/$BASE_REF" --head HEAD --check "origin/check/$TASK" --outcomes "$RUNNER_TEMP/break-outcomes.json" --pr-body "$RUNNER_TEMP/pr-body.txt"
      - name: proof and check_tdd
        if: steps.card.outputs.id != '' && startsWith(steps.card.outputs.id, 'P15-')
        env:
          TASK: ${{ steps.card.outputs.id }}
          BASE_REF: ${{ github.base_ref }}
          GH_TOKEN: ${{ github.token }}
          PR_BODY_FILE: ${{ runner.temp }}/pr-body.txt
        run: |
          if [ "${SKIP_PROOF:-}" = "1" ]; then echo "first round, nothing to prove yet"; exit 0; fi
          gh pr view "${{ github.event.pull_request.number }}" --repo "$GITHUB_REPOSITORY" --json body -q .body > "$PR_BODY_FILE"
          redcmd=$(python3 -I tools/outer.py red-cmd --card "$TASK")
          case "$redcmd" in
            *python3*)
              git worktree add --detach "$RUNNER_TEMP/first-tree" "$first_sha"
              rest="$redcmd"
              while [ -n "$rest" ]; do
                part=${rest%%&&*}
                case "$rest" in
                  *"&&"*) rest=${rest#*&&} ;;
                  *) rest="" ;;
                esac
                case "$part" in
                  *python3*)
                    case "$part" in
                      *"outer.py mine"*) extra=" --python-only" ;;
                      *pytest*) extra=" -rA" ;;
                      *unittest*|*test_*.py*) extra=" -v" ;;
                      *) extra="" ;;
                    esac
                    (cd "$RUNNER_TEMP/first-tree" && bash -c "$part$extra") >> "$GITHUB_WORKSPACE/target/tdd/first/python.log" 2>&1 || true
                    ;;
                esac
              done
              git worktree remove --force "$RUNNER_TEMP/first-tree"
              ;;
          esac
          if [ "${SINGLE_FIRST:-}" = "1" ]; then
            python3 -I tools/outer.py proof --card "$TASK" --breaks "$RUNNER_TEMP/break-outcomes.json"
          else
            python3 -I tools/outer.py proof --card "$TASK" --first target/tdd/first --breaks "$RUNNER_TEMP/break-outcomes.json"
          fi
          python3 -I tools/check_tdd.py --task "$TASK" --base "origin/$BASE_REF" --head HEAD --proof target/tdd/proof.json
````

`deny.toml`：

<!-- include: deny.toml -->
```toml
# cargo-deny 的配置（docs/04-spec/16-ci-and-gates.md#ci 的 deny 作业：cargo deny --locked check）。
#
# 已在 CI 上实跑过（2026-12-27 时 800 多遍）；下面是最初的核对记录。键名对着 cargo-deny 的官方文档写（2026-12-10 查的，CI 装的是 0.22.3）。
# 许可证清单按 Cargo.lock 里各包声明的许可证列：本机缓存里有源码的包逐个核过；
# 只在 Windows、Android、wasm 上才用的几十个包本机没有源码，许可证没核过，CI 第一次跑时缺哪个再加。

[graph]
# 只看发布和测试用到的目标（docs/02-architecture.md 第 16 节的平台表）；别的平台才有的依赖不算。
targets = [
    "x86_64-unknown-linux-gnu",
    "x86_64-unknown-linux-musl",
    "aarch64-unknown-linux-musl",
    "aarch64-apple-darwin",
    "x86_64-apple-darwin",
    "x86_64-pc-windows-msvc",
]
# 测试件（testkit 特性）带进来的依赖也查。
all-features = true

[advisories]
# 有已知漏洞的版本报错（cargo-deny 的默认）；不再维护、不安全的只看本仓库直接用的包（默认值 workspace）。
# 要放过某一条，加进 ignore，写上编号和理由：ignore = [{ id = "RUSTSEC-0000-0000", reason = "<为什么>" }]
ignore = []

[licenses]
# 本仓库的四个包不发布（[workspace.package] publish = false），不查它们自己的许可证。
private = { ignore = true }
allow = [
    "MIT",
    "MIT-0",
    "Apache-2.0",
    "Apache-2.0 WITH LLVM-exception",
    "ISC",
    "BSD-3-Clause",
    "Unicode-3.0",
    "Unlicense",
    "Zlib",
    "CC0-1.0",
    "CDLA-Permissive-2.0",
]
confidence-threshold = 0.93

[bans]
# 同一个包的多个版本：只提醒，不报错（Windows 的几个系统接口包常见多版本）。
multiple-versions = "warn"
# 版本写 * 的依赖报错；本仓库包之间的 path 依赖不算（只对不发布的包放行）。
wildcards = "deny"
allow-wildcard-paths = true
# TLS 只用 rustls（docs/02-architecture.md 第 9 节 SEC10）：依赖图里不许出现系统的 TLS 库。
# 根证书照旧取系统的：rustls-native-certs 带进来的 openssl-probe、schannel、security-framework 只用来找证书，不在禁止之列。
deny = [
    { crate = "openssl", use-instead = "rustls" },
    { crate = "openssl-sys", use-instead = "rustls" },
    { crate = "native-tls", use-instead = "rustls" },
]

[sources]
# 只许从 crates.io 拿依赖，不许 git 依赖和别的源。
unknown-registry = "deny"
unknown-git = "deny"
```

根 `Cargo.toml` 的 `[workspace.package]` 写了 `publish = false`，四个包的 `[package]` 写了 `publish.workspace = true`：`deny.toml` 的 `private = { ignore = true }`、`allow-wildcard-paths = true` 都只对不发布的包生效，没有这两行，`deny` 作业会因为四个包没写许可证报错，path 依赖也会被当成通配版本。

`tools/check_rails.sh`：

<!-- include: tools/check_rails.sh -->
```sh
#!/bin/sh
# 仓库的栏杆：全部 grep 类的检查，加内核的依赖白名单对比（docs/04-spec/16-ci-and-gates.md#ci 的 rails 作业）。
# CI 的 rails 作业和执行机（tools/lane.sh）都调它。
#
# 已在 CI 上实跑过（2026-12-27 时 800 多遍）。最初用 sh -n 和 shellcheck 查过语法；不用 cargo 的规则在本机预演里跑过（docs/06-topology.md 4.1），两条用 cargo tree 的在本机对交付目录跑过一次（2026-12-14，通过）。
#
# 用法（在哪个目录跑都行，脚本自己切到仓库根目录）：
#   sh tools/check_rails.sh             每个 PR 都查的那些
#   sh tools/check_rails.sh --gate g1   另加门槛 G1 的五条（只在过门槛 G1 时跑，不进每个 PR 的 CI）
#
# 要用的命令：cargo（两条检查用 cargo tree）、grep、find、sed、sort、diff、awk；
# 裁决引用和冻结文件检查另要 python3。
# grep 用到 -r、-I、--include、--exclude-dir：GNU grep（Linux）和 BSD grep（macOS）都有。
#
# 每条检查失败时打印：违反哪条（规则名和一句说明），下面每行是 文件:行号:那一行。
# 退出码：0 全过；1 有违反；2 用法错，或者某条检查自己跑不起来（例如没有 cargo）。

set -u

usage() {
  echo "usage: sh tools/check_rails.sh [--gate g1]" >&2
  exit 2
}

gate=
case "${1:-}" in
  "") [ $# -le 1 ] || usage ;;
  --gate)
    [ $# -eq 2 ] || usage
    [ "$2" = g1 ] || usage
    gate=g1
    ;;
  *) usage ;;
esac

cd "$(dirname "$0")/.." || exit 2

tmp=$(mktemp -d) || exit 2
trap 'rm -rf "$tmp"' EXIT
trap 'exit 2' HUP INT TERM

status=0

# 记一条违反：$1 规则名，$2 一句说明，$3 命中的文件（每行一条，空文件表示没违反）。
report() {
  if [ -s "$3" ]; then
    [ "$status" -eq 2 ] || status=1
    echo "violation [$1]: $2"
    sed 's|^\./||; s|^|  |' "$3"
  fi
}

# 某条检查自己跑不起来：退出码记成 2（已经是 1 的也改成 2，让人先看这一条）。
broken() {
  echo "error [$1]: $2" >&2
  status=2
}

# 1. 内核的依赖白名单：cargo tree 的输出（去掉版本号、去重、排序）和 crates/agent-kernel/deps.allow 逐行一致。
if cargo tree -p agent-kernel -e normal --prefix none --locked >"$tmp/tree" 2>"$tmp/tree.err"; then
  sed 's/ .*//' "$tmp/tree" | grep -v -e '^agent-kernel$' -e '^$' | sort -u >"$tmp/deps"
  sort -u crates/agent-kernel/deps.allow >"$tmp/allow"
  if ! diff "$tmp/allow" "$tmp/deps" >"$tmp/diff"; then
    sed -n 's/^< \(.*\)/crates\/agent-kernel\/deps.allow: listed but not a dependency: \1/p; s/^> \(.*\)/crates\/agent-kernel\/Cargo.toml: dependency not in deps.allow: \1/p' "$tmp/diff" >"$tmp/hits"
    report kernel-deps "the dependency closure of agent-kernel must equal crates/agent-kernel/deps.allow (cargo tree -p agent-kernel -e normal --prefix none --locked)" "$tmp/hits"
  fi
else
  cat "$tmp/tree.err" >&2
  broken kernel-deps "cargo tree -p agent-kernel -e normal --prefix none --locked failed"
fi

# 2. 全工作区不许开 serde_json/preserve_order：清单里（注释不算）不写，依赖图里也没有这个特性（可能是别的包打开的）。
find . -name Cargo.toml -not -path './target/*' -not -path './.git/*' -exec grep -nHE '^[^#]*preserve_order' {} + >"$tmp/hits" 2>/dev/null
if cargo tree --workspace --all-features --target all -e features -i serde_json --locked >"$tmp/ftree" 2>"$tmp/ftree.err"; then
  grep -n 'preserve_order' "$tmp/ftree" | sed 's|^|cargo tree -e features -i serde_json:|' >>"$tmp/hits"
else
  cat "$tmp/ftree.err" >&2
  broken preserve-order "cargo tree --workspace --all-features --target all -e features -i serde_json --locked failed"
fi
report preserve-order "serde_json/preserve_order must not be enabled anywhere in the workspace" "$tmp/hits"

# 3. 内核不用 std：crates/agent-kernel/src/ 里没有 extern crate std。
: >"$tmp/hits"
if [ -d crates/agent-kernel/src ]; then
  grep -rn --include='*.rs' 'extern crate std' crates/agent-kernel/src >"$tmp/hits"
fi
report kernel-no-std "no 'extern crate std' in crates/agent-kernel/src/" "$tmp/hits"

# 4. 内核的 lint 栏杆还在 lib.rs 里（占位的 lib.rs 跳过：P0-G02 之前只有一行占位）。
#    #![no_std] 和 #![forbid(unsafe_code)] 整行比对；五个 clippy deny 只在 deny 块里找，别处出现不算。
: >"$tmp/hits"
lib=crates/agent-kernel/src/lib.rs
if [ -f "$lib" ] && ! grep -qx '//! 占位：真内容由后面的骨架 PR 换上。' "$lib"; then
  grep -qx '#!\[no_std\]' "$lib" || echo "$lib: missing #![no_std]" >>"$tmp/hits"
  grep -qx '#!\[forbid(unsafe_code)\]' "$lib" || echo "$lib: missing #![forbid(unsafe_code)]" >>"$tmp/hits"
  for want in 'clippy::wildcard_enum_match_arm' 'clippy::unwrap_used' \
    'clippy::expect_used' 'clippy::panic' 'clippy::indexing_slicing'; do
    sed -n '/^#!\[deny($/,/^)\]$/p' "$lib" | grep -qF "$want" || echo "$lib: missing $want in the deny block" >>"$tmp/hits"
  done
fi
report kernel-lints "crates/agent-kernel/src/lib.rs keeps #![no_std], #![forbid(unsafe_code)] and the five clippy denies" "$tmp/hits"

# 5. 工具和扩展不直接碰文件系统、不直接起进程：crates/*/src/tools/ 和 crates/*/src/ext/ 里没有这四样。
: >"$tmp/hits"
for d in crates/*/src/tools crates/*/src/ext; do
  [ -d "$d" ] || continue
  grep -rnE --include='*.rs' 'std::fs|tokio::fs|std::process|tokio::process' "$d" >>"$tmp/hits"
done
report tools-ext-io "no std::fs, tokio::fs, std::process, tokio::process in crates/*/src/tools/ and crates/*/src/ext/ (go through the Env trait)" "$tmp/hits"

# 6. 平台相关的写法只在 os.rs、os_*.rs 里：别的 .rs 文件里没有按系统分的 cfg，也没有 std::os::。
#    上一行的 grep 照旧逐行查；下面 python 另查跨行的 cfg/cfg_attr（先去掉注释和字符串，再按括号配对）。
: >"$tmp/hits"
: >"$tmp/cfg_os"
: >"$tmp/cfg_test"
: >"$tmp/fake_assert"
if [ -d crates ]; then
  find crates -type f -name '*.rs' ! -name os.rs ! -name 'os_*.rs' -not -path '*/target/*' \
    -exec grep -nHE 'cfg(_attr)?!?\([^)]*(windows|unix|target_os|target_family)|std::os::' {} + >"$tmp/hits"
fi
if ! python3 -I -B - "$tmp/cfg_os" "$tmp/cfg_test" "$tmp/fake_assert" 2>"$tmp/py.err" <<'PY'
import pathlib
import re
import sys

os_out, test_out, fake_out = sys.argv[1], sys.argv[2], sys.argv[3]
root = pathlib.Path.cwd()
cfg_re = re.compile(
    r"(?:#\s*!?\s*\[\s*(?:r#)?cfg(?:_attr)?\s*\(|"
    r"(?<![A-Za-z0-9_])(?:r#)?cfg(?:_attr)?\s*!\s*\()")
kw_re = re.compile(r"(?<![A-Za-z0-9_])(windows|unix|target_os|target_family)(?![A-Za-z0-9_])")
test_re = re.compile(r"(?<![A-Za-z0-9_])test(?=\s*[,)])")
raw_re = re.compile(r'(?:br|cr|r)(#*)"')
char_re = re.compile(r"'(?:\\(?:x[0-9A-Fa-f]{2}|u\{[0-9A-Fa-f_]+\}|.)|[^'\\\n])'")


def strip_rust(text):
    n = len(text)
    out = list(text)

    def blank(a, b):
        for k in range(a, min(b, n)):
            if out[k] != "\n":
                out[k] = " "

    i = 0
    while i < n:
        c = text[i]
        if c == "/" and i + 1 < n and text[i + 1] == "/":
            j = text.find("\n", i + 2)
            if j == -1:
                j = n
            blank(i, j)
            i = j
            continue
        if c == "/" and i + 1 < n and text[i + 1] == "*":
            j, depth = i + 2, 1
            while j < n and depth:
                if text.startswith("/*", j):
                    depth += 1
                    j += 2
                elif text.startswith("*/", j):
                    depth -= 1
                    j += 2
                else:
                    j += 1
            blank(i, j)
            i = j
            continue
        if c in "rbc" and (i == 0 or not (text[i - 1].isalnum() or text[i - 1] == "_")):
            m = raw_re.match(text, i)
            if m:
                end = '"' + m.group(1)
                j = text.find(end, m.end())
                j = n if j == -1 else j + len(end)
                blank(i, j)
                i = j
                continue
        if c == '"':
            j = i + 1
            while j < n:
                if text[j] == "\\":
                    j += 2
                elif text[j] == '"':
                    j += 1
                    break
                else:
                    j += 1
            blank(i, j)
            i = j
            continue
        if c == "'":
            m = char_re.match(text, i)
            if m:
                blank(i, m.end())
                i = m.end()
                continue
        i += 1
    return "".join(out)


def cfg_blocks(clean):
    for m in cfg_re.finditer(clean):
        open_i = clean.find("(", m.start())
        if open_i == -1:
            continue
        depth, j = 0, open_i
        end = None
        while j < len(clean):
            if clean[j] == "(":
                depth += 1
            elif clean[j] == ")":
                depth -= 1
                if depth == 0:
                    end = j + 1
                    break
            j += 1
        if end is None:
            continue
        yield m.start(), end


def hits(src, clean, rel, is_os, in_src):
    lines = src.splitlines()
    seen = set()
    for start, end in cfg_blocks(clean):
        first = clean.count("\n", 0, start) + 1
        last = clean.count("\n", 0, end - 1) + 1
        if last == first:
            continue
        block = clean[start:end]
        line_text = lines[first - 1] if first <= len(lines) else ""
        if is_os and kw_re.search(block) and ("os", first) not in seen:
            seen.add(("os", first))
            yield "os", f"{rel}:{first}:{line_text}"
        if in_src and test_re.search(block) and ("test", first) not in seen:
            seen.add(("test", first))
            yield "test", f"{rel}:{first}:{line_text}"


FAKE_NAMES = {"assert", "assert_eq", "assert_ne", "debug_assert", "debug_assert_eq",
              "debug_assert_ne", "assert_matches", "matches", "panic", "unreachable",
              "todo", "unimplemented"}
macro_re = re.compile(r"\bmacro_rules\s*!\s*(?:r#)?(\w+)\s*[\(\[\{]")
as_re = re.compile(r"(?<!#)\bas\s+(?:r#)?(\w+)")


def fake_assert_hits(src, clean, rel):
    lines = src.splitlines()
    found = []
    for m in macro_re.finditer(clean):
        if m.group(1) in FAKE_NAMES:
            line = clean.count("\n", 0, m.start()) + 1
            text = lines[line - 1] if line <= len(lines) else ""
            found.append(f"{rel}:{line}:{text}")
    for m in re.finditer(r"\buse\b", clean):
        j, depth = m.end(), 0
        while j < len(clean):
            c = clean[j]
            if c in "{[(":
                depth += 1
            elif c in "}])":
                depth = max(0, depth - 1)
            elif c == ";" and depth == 0:
                break
            j += 1
        for a in as_re.finditer(clean[m.end():j]):
            if a.group(1) in FAKE_NAMES:
                pos = m.end() + a.start()
                line = clean.count("\n", 0, pos) + 1
                text = lines[line - 1] if line <= len(lines) else ""
                found.append(f"{rel}:{line}:{text}")
    return dict.fromkeys(found)


with open(os_out, "w", encoding="utf-8") as fo, open(test_out, "w", encoding="utf-8") as ft, \
        open(fake_out, "w", encoding="utf-8") as ff:
    paths = []
    for base in ("crates", "tests", "evals"):
        d = root / base
        if d.is_dir():
            paths.extend(sorted(d.rglob("*.rs")))
    for path in paths:
        parts = path.relative_to(root).parts
        if "target" in parts:
            continue
        rel = path.relative_to(root).as_posix()
        src = path.read_text(encoding="utf-8")
        clean = strip_rust(src)
        for line in fake_assert_hits(src, clean, rel):
            ff.write(line + "\n")
        if parts[0] != "crates":
            continue
        is_os = not (path.name == "os.rs" or (path.name.startswith("os_") and path.suffix == ".rs"))
        in_src = len(parts) >= 4 and parts[0] == "crates" and parts[2] == "src"
        for kind, line in hits(src, clean, rel, is_os, in_src):
            (fo if kind == "os" else ft).write(line + "\n")
PY
then
  cat "$tmp/py.err" >&2
  broken os-only "python3 could not scan multiline cfg under crates"
  broken no-cfg-test "python3 could not scan multiline cfg under crates"
  broken no-fake-assert "python3 could not scan fake assert macros"
fi
cat "$tmp/cfg_os" >>"$tmp/hits"
report os-only "platform-specific code (cfg(windows), cfg(unix), cfg(target_os, cfg(target_family, std::os::) only in files named os.rs or os_*.rs" "$tmp/hits"

# 7. 仓库文件不引用裁决编号，也不引用设计期的工作目录（下面两个模式故意写成不会命中本文件自己的样子）。
scan_ruling_refs() {
    # grep 1 只代表没有命中。扫描失败或诊断必须中止，管道末端不能盖掉上游错误。
    scan_rc=0
    grep "$@" 2>"$tmp/scan.err" || scan_rc=$?
    if [ "$scan_rc" -gt 1 ] || [ -s "$tmp/scan.err" ]; then
        cat "$tmp/scan.err" >&2
        return 2
    fi
    return 0
}
# 显式引用不享受裸号例外。只归一化匹配视图，诊断仍指向原文起始行。
if ! python3 -I -B - >"$tmp/hits" 2>"$tmp/scan.err" <<'PY'
import html
import json
import os
import re
import stat
import unicodedata
from pathlib import Path

dash = str.maketrans("‐‑‒–—―−", "-------")
label = r"裁[\W_]*决"
gap = r"(?:[^\w。;；!?！？]|_|编号|文件|文档|第|号|为|是|的|请|详情见|参考|(?i:no)\.|详见|另见|参见|见|参阅|参照|引用|条目|项|(?i:id))*"
number = r"[Nn]\s*-\s*[0-9]+"
explicit = re.compile(label + gap + number + "|" + r"(?<![a-zA-Z0-9_])" + number + gap + label)
literal = re.compile(r'"(?:[^"\\]|\\.)*"')

markup = re.compile(r"</?(?:b|i|em|strong|code|kbd|mark|span|a|u|s|del|br)\b[^<>\n]*>", re.I)

def failed(error):
    raise error

# 不删除普通标点或标识符中的下划线。只在附加视图里还原成对强调、行内链接和转义。
emphasis = re.compile(r"(?<![A-Za-z0-9_])(_{1,3})(?![\s_])([^_]+?)(?<!\s)\1(?![A-Za-z0-9_])"
                      r"|(?<!\*)(\*{1,3})(?![\s*])([^*]+?)(?<!\s)\3(?!\*)")
link = re.compile(r"\[([^\[\]\n]+)\]\([^()\n]*\)")
quote = re.compile(r"^(?:[ \t]{0,3}>[ \t]?)+", re.M)
heading = re.compile(r"^[ \t]{0,3}#{1,6}(?:[ \t]|$)")
separator = re.compile(r"[ \t]{0,3}(?:=+|-+|([-*_])(?:[ \t]*\1){2,})[ \t]*")
fence = re.compile(r"^[ \t]{0,3}(`{3,}|~{3,})")
list_marker = re.compile(r"^[ \t]{0,3}(?:[-*+]|[0-9]{1,9}[.)])[ \t]+")
divider = re.compile(r"\s*\|?\s*:?-+:?\s*(?:\|\s*:?-+:?\s*)+\|?\s*")

def blocks(text):
    # 按块保留起始源行。进入更深引文另起段，原段省写引文符的折行仍可接续。
    lines = text.split("\n")
    start = depth = 0
    table = False
    closing = None
    for index, source in enumerate(lines):
        prefix = quote.match(source)
        level = prefix[0].count(">") if prefix else 0
        line = (source[prefix.end():] if prefix else source).rstrip("\r")
        marker = fence.match(line)
        if closing:
            if closing.fullmatch(line):
                closing = None
            elif line.strip():
                continue  # 围栏内部仍按原来的空行分段，不按标题或列表分割
        elif marker:
            run = marker[1]
            closing = re.compile(r"[ \t]{0,3}" + run[0] + "{" + str(len(run)) + r",}\s*")
        if "|" not in line:
            table = False
        elif index + 1 < len(lines) and divider.fullmatch(quote.sub("", lines[index + 1])):
            table = True
        separate = not line.strip() or marker or table or heading.match(line) or separator.fullmatch(line)
        if (separate or level > depth or list_marker.match(line)) and start < index:
            yield start + 1, "\n".join(lines[start:index])
            start = index
        depth = level if separate or list_marker.match(line) else max(depth, level)
        if separate:
            for part in re.split(r"(?<!\\)\|", source) if table else [source]:
                yield index + 1, part
            start = index + 1
    if start < len(lines):
        yield start + 1, "\n".join(lines[start:])

def matches(text, markdown=False):
    # 原文也查，保留标签属性中的引用。实体解码出的换行不改变源文件的行号。
    raw = unicodedata.normalize("NFKC", text).translate(dash)
    yield from explicit.finditer(raw)
    if "&" in text:
        text = "\n".join(html.unescape(line).replace("\n", " ") for line in text.split("\n"))
    view = unicodedata.normalize("NFKC", markup.sub("", text)).translate(dash)
    if view != raw:
        yield from explicit.finditer(view)
    visible = quote.sub("", view) if markdown else view
    visible = link.sub(r"\1", visible)
    for _ in range(2):  # 兼容内外两层不同强调符
        visible = emphasis.sub(lambda m: m[2] or m[4], visible)
    visible = re.sub(r"\\(?=-|\n)|[\u200b\u2060\ufeff]", "", visible)
    if visible != view:
        yield from explicit.finditer(visible)

for root, dirs, files in os.walk(".", onerror=failed):
    dirs[:] = sorted(set(dirs) - {".git", "target", "__pycache__"})
    for name in sorted(files):
        path = Path(root, name)
        if not stat.S_ISREG(path.lstat().st_mode):
            continue
        data = path.read_bytes()
        if b"\0" in data or ("裁".encode() not in data and b"\\u88c1" not in data.lower() and b"&#" not in data):
            continue
        text = original = data.decode("utf-8", "replace")
        # 合法 JSON 的每个字符串独立匹配，不能把相邻字段拼成一次引用。
        # JSON 片段仍查原文和可解码的字符串，避免格式错误掩盖命中。
        valid_json = False
        if path.suffix == ".json":
            try:
                json.loads(text)
                valid_json = True
            except json.JSONDecodeError:
                pass
        hits = set()
        if not valid_json:
            markdown = path.suffix == ".md"
            for first, part in blocks(text) if markdown else [(1, text)]:
                for m in matches(part, markdown):
                    # 使用匹配视图计数，兼容标签、字符实体和全角字符长度不同的情况。
                    hits.add(first + m.string.count("\n", 0, m.start()))
        for n, line in enumerate(original.split("\n"), 1):
            if path.suffix == ".json" and (valid_json or "\\" in line):
                for item in literal.finditer(line):
                    try:
                        value = json.loads(item.group())
                    except json.JSONDecodeError:
                        continue  # 片段不完整时仍有上面的原文检查
                    if next(matches(value), None):
                        hits.add(n)
                        break
            if n in hits:
                print(f"{path}:{n}:{line}")
PY
then
    cat "$tmp/scan.err" >&2
    exit 2
fi
if [ -s "$tmp/scan.err" ]; then
    cat "$tmp/scan.err" >&2
    exit 2
fi
# 保留旧目录的裸号门。仅隔离 1.5 的规则语料与 X42 唯一的规则示例。
scan_ruling_refs -rnIE --exclude-dir=.git --exclude-dir=target --exclude-dir=__pycache__ \
  '(^|[^A-Za-z0-9_])N-[0-9][0-9]' . >"$tmp/bare" || exit 2
scan_ruling_refs -Ev '^\./docs/(proposals/p15/|tasks/(blocks|_?p15-((0|1|2a|2b|3|4|5)-[a-z0-9-]+|challenges))\.json:[0-9]+:)' "$tmp/bare" >>"$tmp/hits" || exit 2
report no-ruling-refs "repository files cite labels from docs/02-architecture.md, not ruling numbers" "$tmp/hits"
scan_ruling_refs -rnIE --exclude-dir=.git --exclude-dir=target --exclude-dir=__pycache__ \
  '(^|[^A-Za-z0-9])[_]work([^A-Za-z0-9_]|$)' . >"$tmp/hits" || exit 2
report no-design-paths "repository files do not point into the design-time working directory" "$tmp/hits"

# 8. 冻结文件里没有 todo!()、unimplemented!()（docs/tasks/frozen.json 在的时候才查，也就是从 P0-G05 起）。
#    glob 的写法和 tools/plan.py 一样（* 不跨 /，** 跨目录），直接用它的 glob_re 和 walk_files。
: >"$tmp/hits"
if [ -f docs/tasks/frozen.json ]; then
  if ! python3 -I -B - >"$tmp/hits" 2>"$tmp/py.err" <<'PY'
import json
import pathlib
import re
import sys

root = pathlib.Path.cwd()
sys.path.insert(0, str(root / "tools"))
from plan import glob_re, walk_files  # noqa: E402

globs = [glob_re(e["glob"]) for e in json.loads((root / "docs/tasks/frozen.json").read_text(encoding="utf-8"))["frozen"]]
stub = re.compile(r"\btodo!\s*\(|\bunimplemented!\s*\(")
for p in sorted(walk_files(root)):
    if not p.endswith(".rs") or not any(g.fullmatch(p) for g in globs):
        continue
    for n, line in enumerate((root / p).read_text(encoding="utf-8").splitlines(), 1):
        if stub.search(line):
            print(f"{p}:{n}:{line}")
PY
  then
    cat "$tmp/py.err" >&2
    broken frozen-stubs "python3 could not read docs/tasks/frozen.json"
  fi
fi
report frozen-stubs "files listed in docs/tasks/frozen.json contain no todo!() and no unimplemented!()" "$tmp/hits"

# 9. 测试只写在各包的 tests/ 目录：crates/*/src/ 里没有按 test 分的 cfg（cfg(test)、cfg(not(test))、
#    cfg(any(test, <别的条件>))、cfg_attr(not(test), <属性>)、cfg!(test) 都算；cfg(feature = "testkit") 不算）。
: >"$tmp/hits"
for d in crates/*/src; do
  [ -d "$d" ] || continue
  grep -rnE --include='*.rs' 'cfg(_attr)?!?\((.*[(, ])?test[,)]' "$d" >>"$tmp/hits"
done
cat "$tmp/cfg_test" >>"$tmp/hits"
report no-cfg-test "no cfg(test) under crates/*/src/ (tests live in each crate's tests/ directory and use the public API)" "$tmp/hits"

# 10. 仓库外面的项目从公开接口接进来，不带测试件的特性：consumer-check 的正常依赖树里没有 feature "testkit"。
if cargo tree -p consumer-check -e normal,features --locked >"$tmp/ctree" 2>"$tmp/ctree.err"; then
  grep -n 'feature "testkit"' "$tmp/ctree" >"$tmp/hits"
  report consumer-no-testkit "the consumer-check package must not enable the testkit feature of any crate" "$tmp/hits"
else
  cat "$tmp/ctree.err" >&2
  broken consumer-no-testkit "cargo tree -p consumer-check -e normal,features --locked failed"
fi

# 11. 测试不改自己进程的环境变量：crates/ 下的 .rs 里不出现 set_var、remove_var 这两个名字（直接调、
#     env::set_var、use std::env 的单行或跨行导入、改名导入都算），也没有 use std::env::* 的通配导入。
#     带下划线的标识符（例如 my_set_var）不算；整行是注释的不算（`//` 行首，块注释里的 `/*`、`*`、`*/` 行首）。
#     同一个进程里并行跑的别的测试会受影响。
: >"$tmp/hits"
if [ -d crates ]; then
  grep -rnE --include='*.rs' '(^|[^A-Za-z0-9_])(set_var|remove_var)([^A-Za-z0-9_]|$)' crates | grep -vE '^[^:]+:[0-9]+: *(//|/\*|\*)' >>"$tmp/hits"
  grep -rnE --include='*.rs' 'use std::env::\*' crates | grep -vE '^[^:]+:[0-9]+: *(//|/\*|\*)' >>"$tmp/hits"
fi
report no-set-var "crates/ must not name set_var or remove_var (call, full path, use import on one line or several, renamed import) nor use std::env::* (docs/04-spec/16-ci-and-gates.md#test-conventions)" "$tmp/hits"

# 12. 测试不许自己定义或改名引进和标准库断言同名的宏（crates/、tests/、evals/ 下所有 .rs）。
: >"$tmp/hits"
cat "$tmp/fake_assert" >>"$tmp/hits"
report no-fake-assert "no fake assert-like macros or renamed imports under crates/, tests/, evals/ (docs/04-spec/16-ci-and-gates.md#ci-rails)" "$tmp/hits"

# 13. 入库文件里不许有钥匙：GitHub 上传时也会拦，提前在本地和 PR 的 rails 作业里拦。
#     用 LC_ALL=C git grep -naE 扫入库文件（含 binary），只印 文件:行号（不印整行）；
#     短例子（sk-ant-test 等）不算，后面要够长。
#     sk- 加 32 位以上十六进制、GitHub 三类至少 36 位后缀、GitHub 细粒度 PAT 至少 20 位后缀、
#     AKIA 后 16 位以上、AIza 后至少 30 位、Slack xox?- 后至少 20 位、PEM 私钥头。
: >"$tmp/hits"
secret_body='(sk-ant-[A-Za-z0-9_-]{20,}'
secret_body="$secret_body"'|sk-proj-[A-Za-z0-9_-]{20,}'
secret_body="$secret_body"'|sk-[0-9A-Fa-f]{32,}'
secret_body="$secret_body"'|ghp_[A-Za-z0-9]{36,}'
secret_body="$secret_body"'|gho_[A-Za-z0-9]{36,}'
secret_body="$secret_body"'|ghs_[A-Za-z0-9]{36,}'
secret_body="$secret_body"'|github_pat_[A-Za-z0-9_]{20,}'
secret_body="$secret_body"'|AKIA[0-9A-Z]{16,}'
secret_body="$secret_body"'|AIza[0-9A-Za-z_-]{30,}'
secret_body="$secret_body"'|xox[a-z]-[A-Za-z0-9-]{20,}'
secret_body="$secret_body"'|-----BEGIN ([A-Z0-9]+ )?PRIVATE KEY-----)'
secret_re='(^|[^A-Za-z0-9_])'
secret_re="$secret_re$secret_body"
secret_re="$secret_re"'([^A-Za-z0-9_]|$)'
if LC_ALL=C git grep -naE -e "$secret_re" >"$tmp/grep.out" 2>"$tmp/grep.err"; then
  LC_ALL=C cut -d: -f1,2 "$tmp/grep.out" | LC_ALL=C sed -E "s/$secret_body/[REDACTED]/g" >"$tmp/hits"
else
  rc=$?
  if [ "$rc" -ne 1 ]; then
    cat "$tmp/grep.err" >&2
    broken no-secrets "git grep failed"
  fi
fi
report no-secrets "tracked files must not contain API keys or private key headers" "$tmp/hits"

# 门槛 G1 另加的五条。
if [ "$gate" = g1 ]; then
  : >"$tmp/hits"
  [ ! -d crates ] || grep -rnF --include='*.rs' 'todo!(' crates >"$tmp/hits"
  report g1-todo "no todo!() in any .rs file under crates/" "$tmp/hits"

  : >"$tmp/hits"
  [ ! -d crates ] || grep -rnF --include='*.rs' 'this command is not available in this build' crates >"$tmp/hits"
  report g1-phase0-message "the Phase 0 placeholder message is gone from every .rs file under crates/" "$tmp/hits"

  : >"$tmp/hits"
  [ ! -d crates ] || grep -rnE --include='*.rs' 'reason *= *"[^"]*(骨架|桩)' crates >"$tmp/hits"
  report g1-skeleton-allow "no lint allow or expect whose reason says it is for the skeleton or a stub" "$tmp/hits"

  grep -n 'unused_dependencies *= *"allow"' Cargo.toml >"$tmp/hits"
  report g1-unused-deps "Cargo.toml no longer has unused_dependencies = \"allow\"" "$tmp/hits"

  version=$(awk -F'"' '/^\[/ { in_pkg = ($0 == "[workspace.package]") } in_pkg && /^version *=/ { print $2; exit }' Cargo.toml)
  : >"$tmp/hits"
  case "$version" in
    0.1.[0-9]*) ;;
    *) echo "Cargo.toml: [workspace.package] version is '$version', expected 0.1.x" >"$tmp/hits" ;;
  esac
  report g1-version "the workspace version is 0.1.x when gate G1 is passed" "$tmp/hits"
fi

if [ "$status" -eq 0 ]; then
  echo "check_rails: all checks passed${gate:+ (gate $gate)}"
fi
exit "$status"
```

### 1.13 发布和安装 {#release}

全文在这几个文件里（P0-G06 建，冻结）：`.github/workflows/release.yml`、`install/install.sh`、`install/install.ps1`、`install/README.md`、`tools/package.sh`。这里只写要点（`docs/02-architecture.md` 第 16 节 P0-6）：

1. 什么时候跑 `release.yml`：推 `v*` 的 tag、手动触发、每周一次定时。只有 tag 触发才建 GitHub Release；手动和定时只留作业产物。每周定时在 fork 里不跑。
2. 第一步查 tag 正好是 `v` 加根 `Cargo.toml` 的 `[workspace.package]` 的 `version`，不一致就失败；推 tag 时还查这个提交在 `main` 上通过了 CI（`check-version` 作业的 `this commit passed CI on main` 步骤）。所以合并后先等 `main` 上这次 ci 的 push 运行成功（`gh run list --workflow ci.yml --branch main --event push --commit <sha>`），再打 tag，而且只打在最新的 `main` 上。
3. 五种机器、五个包：`ubuntu-24.04`（`x86_64-unknown-linux-musl`）、`ubuntu-24.04-arm`（`aarch64-unknown-linux-musl`）、`macos-15`（`aarch64-apple-darwin`）、`macos-15-intel`（`x86_64-apple-darwin`）、`windows-2025`（`x86_64-pc-windows-msvc`）。每个包在对应的机器上编、在对应的机器上冒烟。
4. 产物：`openagent-<目标>.tar.gz`（Windows 是 `.zip`，里面是 `openagent.exe`），包名不带版本号；一份 `SHA256SUMS`；`install.sh`、`install.ps1` 两个附件（工作流把占位地址换成本仓库的地址）。
5. 检查：Linux 的两个包是静态的（`readelf` 查没有 `NEEDED`、没有程序解释器）；Windows 的包不依赖 `VCRUNTIME140.dll`（`.cargo/config.toml` 给 MSVC 目标加了 `-C target-feature=+crt-static`）；每个包用安装脚本装上后 `--version`、`doctor` 通过。
6. 都是普通发布，Phase 0 的也一样；tag 里带 `-` 的才标预发布。理由：一条命令安装取“最新的正式发布”，标成预发布就取不到。
7. 构建设置：不设 `RUSTFLAGS`；设 `AWS_LC_SYS_USE_SYSTEM=0`；两个 musl 目标设 `CC_<目标>=musl-gcc`；Windows 不装 NASM、CMake。
8. 版本号跟着 phase 走：Phase 0 是 `0.0.x`（现在 `0.0.1`），Phase 1 是 `0.1.x`，Phase 2 是 `0.2.x`，Phase 3 是 `0.3.x`，第 23 步过了是 `1.0.0`。Cargo 里的版本只在为了发版的 PR 里改；过门时打的 tag 就是发布用的 tag。
9. 安装（私有仓库，现在的默认）：`gh release download -R <owner>/<repo> -D <目录>`，再 `sh <目录>/install.sh --from <目录>`；Windows 用 `install.ps1 -From <目录>`。仓库公开或有镜像以后才有 `curl -fsSL <地址>/install.sh | sh` 这种一条命令的写法。
10. PR 上的部署冒烟（{#ci} 的 `test` 作业）用同一个 `tools/package.sh` 和同一套安装脚本，保证冒烟测的就是发布用的那套格式。
11. 已知限制：安装脚本核对的 `SHA256SUMS` 和包来自同一个发布页，只防下载坏了，防不了发布源被换（换包的人可以连 `SHA256SUMS` 一起换）；包也没有签名和公证。别的已知限制和没核实的事：`install/README.md`、`docs/00-assumptions.md`。

### 1.14 性能报告 {#perf}

- 做什么：`test ubuntu-24.04` 作业的最后两步（`if: runner.os == 'Linux'`；写摘要那步是 `if: always() && runner.os == 'Linux'`）。第一步 `OA_PERF=quick cargo nextest run --release --locked -p agent-std -p agent-runtime -p agent-cli --features agent-runtime/testkit --test perf --no-capture --no-fail-fast 2>&1 | tee perf.txt`，第二步把以 `PERF` 开头的行代码块写进 `$GITHUB_STEP_SUMMARY`。`test` 作业的步骤三个系统共用一份 YAML 锚点，所以两步都要写 Linux 条件。
- 规模两档，由环境变量 `OA_PERF` 选：没设时每个 `perf` 测试立即通过；设成 `full` 是 full 档，别的值（`quick`、`1`）当 quick 档。quick 档每个 PR 都跑；full 档手动跑 `manual.yml` 的 `perf-full`。
  - quick 档：驱动 2000 轮，取样第 201–300、901–1000、1901–2000 轮的平均（记 `history_turns` 200、900、1900）；会话 1、8 个；日志 1 千、1 万条；`store.list` 和 `cli.sessions` 各 100 个会话 × 10 条、× 2000 条；流式 1 千条；`put_blob`（内容块）到 500 个（取前 100 个和第 401 到 500 个的平均）；派发在日志 1 千、1 万条时各量一次（一轮 8 个并行工具调用）；1 MB 工具结果 1 次；不带扩展和一个 `NoopExt`；取消只查对不对，不记耗时。
  - full 档：驱动历史 2000、4000 轮；会话 1、8、32 个；日志 10 万条；流式 5 万条；`put_blob`（内容块）到 2000 个（取前 100 个和最后 100 个的平均）；1 MB 工具结果连续 100 次；不带、`NoopExt`、`FixtureExt`（记录型扩展）、三个 `NoopExt`；取消耗时的 P50、P95、P99；读 100 MB 文件只要第 1 行的耗时和峰值内存；exec 输出 1 GB 的耗时。
- 每个测试开头检查 `OA_PERF`，没设就立即返回；设了先断言测量本身是对的（`send` 被接受、最后状态是 `Idle`、最后一条助手消息文字和脚本一致、事件条数和顺序对；取消那一项断言 `cancel(CancelMode::Now)` 返回 `Ok(接受点)` 且 `Settled` 的状态是 `Status::Interrupted { cause: StopCause::Cancelled, .. }`），断言不过就不打 `PERF` 行。
- 现在报数，加上第 2 波各修复卡打开的比例检查（见下一条）；没打开比例检查的项目只有上面的正确性断言，没有耗时断言。
- 比例检查怎么写（第 2 波各修复卡打开）：用同一次运行里的两行 `PERF` 算比值，不写绝对毫秒数（CI 机器快慢不一），并且只写在 quick 档有的规模上。例如 `PERF driver.turn` 的 `history_turns=1900` 的 `avg_turn_ms` ÷ `history_turns=200` 的 `avg_turn_ms`；`store.put_blob` 的 `avg_last100_ms` ÷ `avg_first100_ms`，quick 档是第 401–500 个 ÷ 前 100 个（阈值 < 2）；`store.list` 和 `cli.sessions` 的 `events_each=2000` 的 `best_ms` ÷ `events_each=10` 的 `best_ms`；`driver.dispatch` 的 `log_events=10000` 的 `ms` ÷ `log_events=1000` 的 `ms`（阈值 < 3）。

## 2 门槛 {#gates}

共同的规矩：
- 过门时打的 tag 就是发布用的 tag：`v` 加工作区版本（G0 是 `v0.0.1`，G1 是 `v0.1.0`，G2 是 `v0.2.0`，G3 过了是 `v1.0.0`）。tag 推上去由 `release.yml` 发布，发出来的是普通发布。
- 门槛的两条搜索只搜源码：`crates/` 下的 `.rs` 文件里没有 `todo!()`，没有 Phase 0 那句固定提示。文档里可以引用这两样。G1、G2、G3 都查。
- 合并的证据只认 CI。G0 表里写 `gh`、`git` 命令的地方，在做 PR 的那台机器上跑（Phase 0 是 owner 的 Mac，`docs/05-runbook.md` 8.1）；G0 表里写 `cargo`、`sh tools/check_rails.sh` 的，看括号里那个 CI 作业的结果，Mac 上不跑。G1 起的门槛在执行机上跑（例如 `sh tools/check_rails.sh --gate g1`，CI 里不跑）。

### G0 Phase 0 结束 {#g0}

| # | 查什么 | 命令或看哪里 | 过的标准 |
|---|---|---|---|
| 1 | 6 个骨架 PR 都已合并 | `git fetch origin && git log origin/main --format=%s \| grep -oE '^\[P0-G0[1-6]\]' \| sort -u \| grep -c .` | 输出 `6`（发布修复 PR 仍用 `[P0-G06]` 的号，所以数去重后的卡号） |
| 2 | CI 全绿，三个系统的全套测试是绿的 | `gh pr checks <最后合并的那个 Phase 0 PR 的号> --required`（P0-G06；有发布修复 PR 就是最后一个修复 PR；看它最后一次推送的那遍） | 14 项都是 `pass`；`test ubuntu-24.04`、`test macos-15`、`test windows-2025` 不是 `skipping` |
| 3 | 部署冒烟是绿的 | 第 2 条那几次运行里，三个 `test` 作业里 `deploy smoke` 开头的步骤 | 都跑了、都是绿的 |
| 4 | `release.yml` 手动触发跑通一次 | `gh workflow run release.yml --ref main`；`gh run watch <运行号>`；`gh run download <运行号> -D <目录>` | 五个 `build` 作业都绿；产物里有五个包和 `SHA256SUMS`；Linux 两个包的静态检查、Windows 包不依赖 `VCRUNTIME140.dll` 的检查都过；每个包在对应系统上装上后 `--version`、`doctor` 通过 |
| 5 | 发出 Phase 0 的版本 | 根 `Cargo.toml` 的 `version` 是 `0.0.1`；合并后先等 `main` 上这次 ci 的 push 运行成功（`gh run list --workflow ci.yml --branch main --event push --commit <sha>`），再打 tag，而且只打在最新的 `main` 上；`git fetch origin && git tag v0.0.1 origin/main && git push origin v0.0.1`（打在第 4 条验过的 `origin/main` 上，不是本地检出的 HEAD）；`gh release view v0.0.1 --json isPrerelease,assets` | release 作业是绿的；`isPrerelease` 是 `false`；附件有五个包、`SHA256SUMS`、`install.sh`、`install.ps1` |
| 6 | 内核带 `#![no_std]` 编过、没有 `extern crate std`、lint 栏杆和依赖白名单 | `sh tools/check_rails.sh`（CI 的 `rails`）；`cargo clippy --workspace --all-targets --locked -- -D warnings`（CI 的 `clippy`） | 两条退出码都是 0 |
| 7 | 断网测试在 Phase 0 的 CI 里跑通 | CI 的 `offline` 作业 | 绿 |
| 8 | `Send + 'static` 断言编过 | `crates/agent-runtime/src/assert_send.rs` 随任何一次编译检查（CI 的 `clippy`、`test`） | 绿 |
| 9 | `docs/02-architecture.md` 第 17 节里标 Phase 0 的文件都在，并且每个文件有且只有一张卡管（X18）；Phase 1 的全部 `.rs` 源码（桩）和资产文件都在；只标步号的 Phase 1 文件（测试入口、`evals/`）只要求有归属 | `python3 -I tools/plan.py check`；`python3 -I tools/plan.py write --check` | 两条退出码都是 0（没有“没人管”“不知道哪个 PR 建的”，也没有“owns 里的文件不存在”） |
| 10 | P0-5 的测试资产已进仓库，数据和类型对得上 | `cargo test -p agent-kernel --test vectors_parse`；`cargo test -p agent-kernel --test codec_roundtrip`（都在 CI 的 `test` 里） | 绿 |
| 11 | 主干上没有红的测试 | CI 的 `test` 三个系统 | 绿（调用向量运行器跑规则的测试入口文件由 Phase 1 的卡在红提交里才加） |

- 第 5 条的 `release` 作业红了、要改 `release.yml` 或安装脚本：开修复 PR（仍用 `[P0-G06]`）：从最新的 `origin/main` 建分支 `task/P0-G06`，不跑 `slice`，只改要修的文件，提交和 PR 标题是 `[P0-G06] fix: <说明>`，其余照 `docs/05-runbook.md` 8.1 每个 PR 的命令块，从 `<卡的 green_cmd>` 那行往下做。合并后重跑第 4 条，再删掉旧 tag 重打：发布页已经建了就先 `gh release delete v0.0.1 --yes`，再 `git push origin :refs/tags/v0.0.1 && git tag -d v0.0.1`，然后照第 5 条在新的 `origin/main` 上打。版本号不变（仓库私有，这个 tag 还没人用过）。推 tag 跑的是 tag 指的那个提交里的工作流文件，所以不重打，修复进不去。

G0 不依赖 rust-pi。

### G1 Phase 1 结束 {#g1}

| # | 查什么 | 命令或看哪里 | 过的标准 |
|---|---|---|---|
| 1 | 7 条验收在 CI 里通过（三个系统） | `cargo test -p agent-cli --test a1_finish_task`，A2 到 A7 同理（第 3 节）；CI 的 `test` 三个系统 | 绿 |
| 2 | 14 条不变量（I1–I14）、PRD 5 例、测试向量（含 T16 全表）、旧日志、真杀进程的测试 | CI 的 `test` 三个系统（`cargo nextest run --workspace --all-targets --locked --no-tests=fail`，Linux 带 `--profile ci`，并跑 `check_required_tests.py`） | 绿，且这些测试都在（`docs/04-spec/13-invariants.md` 的总表每一盏灯对应的测试文件都在仓库里） |
| 3 | 断网测试 | CI 的 `offline` | 绿 |
| 4 | 门槛 G1 的栏杆 | 在发版分支上手动触发 `.github/workflows/manual.yml` 的 `rails-g1` 作业（它执行 `sh tools/check_rails.sh --gate g1`），把运行链接贴进发版 PR 的正文 | 作业退出码 0：没有 `todo!()`；搜不到 `this command is not available in this build`；没有带“骨架”“桩”理由的 `allow`、`expect`；根 `Cargo.toml` 没有 `unused_dependencies = "allow"`；版本是 `0.1.x` |
| 5 | 对 pi 的成绩表 | `evals/` 的成绩表（第 9 步的卡建，`nightly.yml` 跑；仓库变量 `NIGHTLY_LIVE` 是 `true` 才跑，要 owner 先批准花钱，{#ci-nightly}） | 同一个模型、不少于 20 个小任务，通过数不低于 pi 的 90% |
| 6 | 发版 | 为了发版的 PR 把版本改成 `0.1.0`（连 `Cargo.lock`）；合并后先等 `main` 上这次 ci 的 push 运行成功（`gh run list --workflow ci.yml --branch main --event push --commit <sha>`），再打 tag，而且只打在最新的 `main` 上；`git fetch origin && git tag v0.1.0 origin/main && git push origin v0.1.0`；`gh release view v0.1.0 --json isPrerelease` | release 作业绿；`isPrerelease` 是 `false` |

G1 不冻结。

### G2 Phase 2 结束 {#g2}

| # | 查什么 | 命令或看哪里 | 过的标准 |
|---|---|---|---|
| 1 | 新工具（grep、find、ls）、子 agent、命令的测试 | CI 的 `test` 三个系统 | 绿 |
| 2 | 子会话越权被拒 | 子 agent 那几张卡的测试（`14-phase2.md` 第 9 节） | 绿 |
| 3 | 父会话被杀后接上（A8） | `cargo test -p agent-cli --test a8_subagents_kill`（{#a8}） | 三个系统都绿 |
| 4 | 三个系统的部署冒烟 | CI 的 `test` 三个系统里 `deploy smoke` 开头的步骤 | 绿 |
| 5 | 版本经 Phase 0 建的同一条路发出去 | 为了发版的 PR 把版本改成 `0.2.0`；合并后先等 `main` 上这次 ci 的 push 运行成功（`gh run list --workflow ci.yml --branch main --event push --commit <sha>`），再打 tag，而且只打在最新的 `main` 上；`git fetch origin && git tag v0.2.0 origin/main && git push origin v0.2.0`；`gh release view v0.2.0 --json isPrerelease,assets` | release 作业绿（五个包、`SHA256SUMS`、两个安装脚本；三个系统都是正式支持的，没有“预览”的包）；`isPrerelease` 是 `false` |
| 6 | 两条源码搜索 | `grep -rnF --include='*.rs' 'todo!(' crates`；`grep -rnF --include='*.rs' 'this command is not available in this build' crates` | 两条都没有输出 |
| 7 | 栏杆 | `sh tools/check_rails.sh` | 退出码 0 |
| 8 | `evals/coding` 出成绩表 | `evals/coding` 的成绩表（`14-phase2.md` 的第 14 步） | 成绩表产出 |

工厂那边的冒烟、AC-1..5、9 道工序在工厂仓库验，不在这里。

### G3 Phase 3 结束、冻结 v1.0 {#g3}

| # | 查什么 | 命令或看哪里 | 过的标准 |
|---|---|---|---|
| 1 | 第 16–22a 步和第 23 步每一步的“查什么”（第 22b、22c 步做了才查） | `docs/tasks/phase3-steps.md` 的表、`15-phase3.md` 各节 | 这些步的检查都过 |
| 2 | CI 全绿 | 14 个必过检查（Phase 3 的骨架卡在 Windows 的 `test` 作业里 `--exclude` 四个 Phase 3 的包） | 绿 |
| 3 | 两条源码搜索 | `grep -rnF --include='*.rs' 'todo!(' crates`；`grep -rnF --include='*.rs' 'this command is not available in this build' crates` | 两条都没有输出 |
| 4 | 栏杆 | `sh tools/check_rails.sh` | 退出码 0 |
| 5 | 发版、冻结 | 第 23 步过了，为了发版的 PR 把版本改成 `1.0.0`；合并后先等 `main` 上这次 ci 的 push 运行成功（`gh run list --workflow ci.yml --branch main --event push --commit <sha>`），再打 tag，而且只打在最新的 `main` 上；`git fetch origin && git tag v1.0.0 origin/main && git push origin v1.0.0` | release 作业绿；`isPrerelease` 是 `false`。这就是“冻结 v1.0” |

## 3 验收 A1–A8 {#acceptance}

共同的写法（A1–A8 都照这个）：
- 每条验收一个测试文件，放在 `crates/agent-cli/tests/` 下（不放子目录），文件名 `a<编号>_<短名>.rs`，cargo 自己认成测试目标，`Cargo.toml` 不加 `[[test]]`。跑一条：`cargo test -p agent-cli --test <文件名不带 .rs>`。不带 `--features`（agent-cli 的 dev-dependencies 已经开了 `agent-std/testkit`）。
- 测试起真的命令行程序：`std::process::Command::new(env!("CARGO_BIN_EXE_openagent"))`；临时目录、`OPEN_AGENT_HOME`、`HOME`、`USERPROFILE`、工作目录、密钥变量的设法照 `11-cli.md` 第 11.1 节（{#test-conventions} 第 4、5 条）。例外：A2 的第一段、A6 的第二部分在进程内走命令行的库（`agent_cli::open`、`agent_cli::feed::Feed`、`agent_cli::oneshot`），写法照 `11-cli.md` 第 11.4 节末尾“验收在进程内走命令行的库”那 10 步。
- 模型用 `agent_std::testkit::fake_server::FakeModelServer`，`models.toml`、`config.toml` 和 SSE 块的写法照 `11-cli.md` 第 11.2 节（进程内那两段的密钥写法照 11.4 节那 10 步的第 2 步）。每个测试以 `server.stop().assert_script_exactly_used()` 结尾。
- 不用 `cfg` 关掉测试；三个系统都跑。只在 Unix 上有意义的补充（发信号）另放 `tests/os_a<编号>_<短名>.rs`。
- 会话日志在 `<会话目录>/<会话编号>.jsonl`，一批一行；测试读它来断言事件。
- 这几条是集成卡（只有测试）。每张卡的 `cases` 写死每一步的前提、动作和期望；本节写场景和必须看到的结果。

| 编号 | 测试文件 | 跑法 |
|---|---|---|
| A1 | `crates/agent-cli/tests/a1_finish_task.rs` | `cargo test -p agent-cli --test a1_finish_task` |
| A2 | `crates/agent-cli/tests/a2_stop_resume.rs` | `cargo test -p agent-cli --test a2_stop_resume` |
| A2（只在 Unix 上的补充） | `crates/agent-cli/tests/os_a2_stop_resume.rs` | `cargo test -p agent-cli --test os_a2_stop_resume` |
| A3 | `crates/agent-cli/tests/a3_approval_restart.rs` | `cargo test -p agent-cli --test a3_approval_restart` |
| A4 | `crates/agent-cli/tests/a4_parallel_reads_one_file.rs` | `cargo test -p agent-cli --test a4_parallel_reads_one_file` |
| A5 | `crates/agent-cli/tests/a5_kill_mid_batch.rs` | `cargo test -p agent-cli --test a5_kill_mid_batch` |
| A6 | `crates/agent-cli/tests/a6_mcp_and_extension.rs` | `cargo test -p agent-cli --test a6_mcp_and_extension` |
| A7 | `crates/agent-cli/tests/a7_switch_model.rs` | `cargo test -p agent-cli --test a7_switch_model` |
| A8 | `crates/agent-cli/tests/a8_subagents_kill.rs` | `cargo test -p agent-cli --test a8_subagents_kill` |

### A1 做完一个任务 {#a1}

- 场景：一次性模式，模型先调一次 `read`，再回一句文字，会话停在空闲。
- 准备：工作目录里放 `notes.txt`，内容 `hello`。假模型服务器两轮：第 1 轮调 `read`，参数 `{"path":"notes.txt"}`；第 2 轮只回文字 `done`。
- 跑：`openagent -p "read notes.txt" --session-id a1`，工作目录是会话根目录。
- 期望：
  1. 退出码 0。
  2. 服务器正好收到 2 个请求；第 2 个请求里带着 `read` 的结果，含 `hello`。
  3. 日志里这个调用有一条 `ToolStarted`、一条 `ToolResult`，状态是 `Ok`；最后的状态是 `Idle`。
- 真模型版：同样的场景换成真模型，放在每晚的 `nightly.yml` 里跑（{#ci-nightly}；仓库变量 `NIGHTLY_LIVE` 是 `true` 才跑），要 key，不进每个 PR。

### A2 中途立刻停，再继续，接着做完 {#a2}

- 场景：模型调用正在进行时立刻停下；之后续上这个会话，接着做完。
- 准备：临时目录、`models.toml`、`config.toml` 照 `11-cli.md` 第 11.4 节末尾“验收在进程内走命令行的库”的第 1、2 步（密钥写 `key = { env = "CARGO_PKG_NAME" }`）。第一个假模型服务器一轮，一直不回（`FakeTurn::sse(&[]).with_end(FakeEnd::StallAfter(0))`）。
- 跑（`a2_stop_resume.rs`，三个系统都跑）：
  1. 第一段在进程内走命令行的库，照 `11-cli.md` 第 11.4 节那 10 步：`args` 由 `["-p", "start", "--session-id", "a2"]` 解析（`args::parse` 的 `argv` 不含程序名）；`agent_cli::open::load` → `agent_cli::open::session` → 克隆一份 `Session`（`handle`）→ `Feed::start` → `tokio::spawn` 另起一个任务跑 `oneshot::run(feed, &args, fresh)`。
  2. 立刻停：每 20 毫秒看一次 `server.requests().len()`（用 `tokio::time::sleep` 等，最多 10 秒），到 1 个请求后对 `handle` 调 `cancel(CancelMode::Now)`，返回 `Ok(_)`。
  3. 那个任务返回 `Exit::Interrupted`。照第 11.4 节第 10 步收尾：`Feed` 在 `oneshot::run` 返回时已经放掉；放掉 `handle` 和 `Runtime`，把收尾那条订阅读到结束，写锁才算放掉。`server.stop().assert_script_exactly_used()`。
  4. 第二段起真程序：换一个回文字 `finished` 的假模型服务器（改 `models.toml` 的 `base_url`），跑 `openagent --resume a2 --continue`；环境变量、工作目录照 `11-cli.md` 第 11.1 节（`OPEN_AGENT_HOME` 是 `<tmp>/home`，`HOME`、`USERPROFILE` 是 `<tmp>/user`，工作目录 `<tmp>/work`）。
- 第一段为什么在进程内：Windows 上不写 unsafe 没法给子进程发 Ctrl-C。对同一个会话调 `cancel(Now)` 和命令行收到 `Interrupt` 时做的一样（`11-cli.md` 第 6 节）。
- `oneshot::run` 等 `-p` 那条消息的结果，`cancel` 是测试从另一个句柄发的，不算 `Feed` 自己的命令。`Feed` 等结果照这条规矩（原话同 `11-cli.md#updates`），所以拿到的是 `cancel` 之后停下的状态：
  - 等一条命令的结果（`05-runtime-driver.md#wait`）：命令返回接受点（`Seq`）；在订阅流上读，记“见过的最大 seq”（这条订阅的 `head()` 和读到的每条事件的 seq 里最大的）；见过的最大 seq 不小于接受点之后读到的第一条 `Settled` 才是结果，在它之前读到的 `Settled` 丢掉。
  - 等的时候又发了命令：被接受 → 接受点取两者里大的；被拒 → 接受点不变。
  - `Lagged{resume_from}`：丢掉旧流，从 `resume_from` 重新订阅，见过的最大 seq 取大（新订阅的 `head()` 一定不小于接受点）；先看新订阅的 `settled()`：`Some(状态)` → 结果就是它；是 `None` → 回到上面接着读（处理过的 seq 跳过），读到的第一条 `Settled` 就是结果。
- 只在 Unix 上另有 `tests/os_a2_stop_resume.rs`（{#test-conventions} 第 2 条）：第一段换成真程序加真信号。起 `openagent -p "start" --session-id a2`，等服务器收到 1 个请求，用 `std::process::Command::new("kill").args(["-INT", &child.id().to_string()])` 发 SIGINT（`11-cli.md` 第 6 节：`Interrupt` → `cancel(Now)`；这是直接起 `kill` 程序，不经 shell，{#test-conventions} 第 6 条管的是 shell 命令；Rust 标准库没有发 SIGINT 的安全接口，`Child::kill()` 发的是 SIGKILL），子进程退出码 6；第二段和 `a2_stop_resume.rs` 一样。
- 期望：
  1. 停下后状态是 `Interrupted{cause: Cancelled}`；`a2_stop_resume.rs` 里 `oneshot::run` 返回 `Exit::Interrupted`（退出码 6），`os_a2_stop_resume.rs` 里子进程退出码 6。
  2. 续上后退出码 0，最后的状态是 `Idle`；日志里停下之前的事件一条没少，后面接着新的一轮。
  3. 新的服务器正好收到 1 个请求。

### A3 等批准时退出进程，再用参数批准，执行原批且只跑一次 {#a3}

- 场景：默认权限档下 `write` 要批准；一次性模式停在等批准、进程退出；另起一个进程用 `--approve` 批准。
- 准备：假模型服务器脚本一开始就是两轮（`FakeModelServer::start` 只在启动时收脚本，中途不能加）：第 1 轮调 `write`，参数 `{"path":"out.txt","content":"x"}`；第 2 轮只回文字 `written`。
- 跑：
  1. `openagent -p "write out.txt" --session-id a3` → 退出码 2，stderr 里有批准提示（带要批的 `seq`）。从日志读出那条 `Suspended{reason: Approval}` 的 `seq`，记作 `S`。
  2. 跑 `openagent --resume a3 --approve S`，服务器用第 2 轮回答。
- 期望：
  1. 第二个进程退出码 0。
  2. `out.txt` 存在，内容正好是 `x`。
  3. 日志里这个调用正好一条 `ToolStarted`、一条 `ToolResult{Ok}`；批准记录的参数是原参数（没改）。
  4. 再跑一次 `openagent --resume a3 --approve S` → 不是等批准的状态：stderr `openagent: session 'a3' is not waiting for approval`，退出码按当前状态（`Idle` 是 0），文件没有被再写一次（日志里还是一条 `ToolStarted`）。

### A4 几个读并发，写同一个文件不乱 {#a4}

- 场景：一轮里模型同时调三个 `read` 和两个写同一个文件的 `write`。
- 准备：工作目录里 `a.txt`、`b.txt`、`c.txt` 各一行；假模型服务器脚本一开始就是两轮：第 1 轮一次调 5 个工具：三个 `read`（`a.txt`、`b.txt`、`c.txt`），两个 `write`（都写 `same.txt`，内容分别是 `first`、`second`）；第 2 轮只回文字 `ok`。
- 跑：`openagent -p "go" --session-id a4` → 退出码 2（两个 `write` 要批准）；`openagent --resume a4 --approve <seq>`，服务器用第 2 轮回答。
- 期望：
  1. 最后退出码 0。
  2. 三个 `read` 在同一波里开始（日志里三条 `ToolStarted` 在任何一条 `read` 的 `ToolResult` 之前）。
  3. 两个 `write` 不同时跑：第二个 `write` 的 `ToolStarted` 在第一个的 `ToolResult` 之后。
  4. `same.txt` 的内容是按调用顺序最后写的那个（`second`），没有交错的内容。

### A5 一批跑到一半杀进程，恢复后记“结果不明”，不重跑 {#a5}

- 场景：一个工具已经开始、还没结果时进程被杀；续上后这个调用记成结果不明，不再跑。
- 准备：假模型服务器脚本一开始就是两轮：第 1 轮调 `bash`，命令 `echo started >> marker.txt; sleep 30`（只用允许的 shell 命令）；第 2 轮只回文字 `recovered`。
- 跑：
  1. `openagent -p "go" --session-id a5` → 退出码 2，`--approve` 批准，起第二个进程跑 `openagent --resume a5 --approve <seq>`。
  2. 轮询到 `marker.txt` 出现（先写标记再阻塞），对第二个进程 `Child::kill()`（Unix 上是 SIGKILL，Windows 上是 TerminateProcess）。
  3. 跑 `openagent --resume a5 --continue`，服务器用第 2 轮回答。
- 期望：
  1. 日志里这个调用正好一条 `ToolStarted` 和一条 `ToolResult{status: Unknown}`，没有第二条 `ToolStarted`。
  2. `marker.txt` 正好一行 `started`（没有重跑）。
  3. 续上后退出码 0，最后的状态是 `Idle`。

### A6 现成的本地 MCP 服务能直接用；Rust 写的测试扩展能拦、能注入、重开后状态还在 {#a6}

- 第一部分（MCP）：
  - 准备：`config.toml` 加 `[mcp.echo]`，`command` 是找到的 Python 3 的绝对路径，`args` 是 `crates/agent-cli/tests/fixtures/mcp_echo.py` 的绝对路径（找 Python 的办法见 {#ci-python}）。服务器第 1 轮调 MCP 服务的工具（工具名照 `10-std-extensions.md` 的 `mcp.<服务名>` 规矩），第 2 轮回文字 `ok`。
  - 跑：`openagent -p "use echo" --session-id a6m`（MCP 工具要批准时照 A3 的办法批准）。
  - 期望：退出码 0；那次调用的 `ToolResult` 是 `Ok`，内容是夹具回显的参数。
- 第二部分（Rust 写的测试扩展），在进程内走命令行的库，照 `11-cli.md` 第 11.4 节末尾那 10 步，第 5 步把测试扩展接进去：
  - 测试文件里写一个实现 `Extension` 的扩展：钩子 2 拒绝名叫 `write` 的调用；钩子 1 每轮注入一句固定文字；在 `assemble` 交出一个工具 `tally`（`inspect` 回 `Shared`、`ReadOnly`、没有路径），它的 `run` 调 `ctx.emit.emit("tally", {"n":1})`，扩展用这条 `Custom` 记自己的计数，重开时在 `assemble` 里从 `own_events` 数回来。扩展没有别的写事件的口（`HookCtx`、`AssembleCtx` 都不带 `Emitter`），所以经自己交出的工具写，`owner` 是扩展名（`05-runtime-driver.md#assemble` 第 3 步）。`agent-cli` 没有 `async-trait` 依赖，`async fn` 的方法照 `#[async_trait]` 展开后的签名手写（写法见 `11-cli.md` 第 11.4 节的 `StashTool`）。
  - 接进去：命令行开会话时扩展清单写死成 `["instructions", "skills", "permissions", "mcp"]`，配置文件里没有改这张清单的键（`06-registry-config.md#resolve`），所以测试扩展顶替 `skills` 这个名字。`open::load` 之后新建一张 `Table`：按 `instructions`、`permissions`、`mcp` 的顺序，把 `loaded.registry.extensions.get(名字).unwrap().clone()` 用 `add(名字, 值, Source::Code{package: "test".to_string()})` 放进去，再 `add("skills", Arc::new(测试扩展), Source::Code{package: "test".to_string()})`，最后 `loaded.registry.extensions = 新表`。测试扩展的 `name()` 返回 `skills`。
  - Phase 2 起默认扩展清单多了 `agents`，这个测试的改法见 `14-phase2.md#p2-cli`。
  - 模型用假模型服务器，脚本一开始就是三轮：第 1 轮一次调 `write`（参数 `{"path":"x.txt","content":"x"}`）和 `tally`（参数 `{}`），第 2 轮回文字 `ok`，第 3 轮回文字 `ok`（重开那一段用）。`args` 由 `["-p", "go", "--session-id", "a6x"]` 解析。
  - 关掉运行时、重开：照第 11.4 节第 10 步收尾放锁，再走一遍第 3 到 9 步（走 `open`）：`args` 由 `["--resume", "a6x", "-p", "again"]` 解析，第 5 步同样换进一个新的测试扩展实例，服务器用第 3 轮回答。
  - 期望：`write` 的调用被拒（日志里这次调用的 `ToolResult.status` 是 `Denied`，内容是测试扩展给的理由；`x.txt` 不存在）；服务器收到的请求里有注入的那句话；重开后测试扩展在 `assemble` 里从 `own_events` 读到的计数和关之前一样（都是 1）。
  - 这算验收：除了参数解析和 `main`，走的是和 `openagent` 同一套代码（读配置、名字表、开会话、读更新、一次性流程）。测试扩展只能这样接进去：命令行程序的扩展清单是固定的。

### A7 同一个会话中途换模型，接着做完 {#a7}

- 场景：第一轮用模型 `fake`；续会话时用 `--model` 换成另一个条目，接着做完。
- 准备：`models.toml` 两个条目：`fake`（`protocol = "openai_compat"`，服务器 A）和 `fake2`（`protocol = "anthropic"`，服务器 B，用另一种协议的 SSE 块）。
- 跑：`openagent -p "first" --session-id a7` → A 回文字 `one`；`openagent --resume a7 --model fake2 -p "second"` → B 回文字 `two`。
- 期望：
  1. 两次退出码都是 0。
  2. B 正好收到 1 个请求，请求里有第一轮的用户消息 `first` 和助手回答 `one`。
  3. 日志是一个会话：前一半的事件一条没少，换模型之后接着往下记。

### A8 父会话带着两个子会话在跑时被杀，`--resume` 之后接着做完 {#a8}

- 场景、准备、两次运行、期望：照 `14-phase2.md` 第 9.8 节（`{#a8-scenario}`）逐条做。
- 测试文件是 `crates/agent-cli/tests/a8_subagents_kill.rs`（照上面的共同写法：放在 `tests/` 下、不进子目录、不加 `[[test]]`）。跑：`cargo test -p agent-cli --test a8_subagents_kill`。
- 杀进程用 `Child::kill()`（Unix 上是 SIGKILL，Windows 上是 TerminateProcess），三个系统都跑。
- 这是门槛 G2 的一条（{#g2} 第 3 条）。
