# 05 执行手册（runbook）

> 1.5 起的流程唯一正文是 `docs/proposals/p15/06-workflow.md`（短版《06》）；以《06》为准。本手册保留一期教训和已核实记录，不复制会漂移的规则。新卡识别 `P15-` 和 `P1-` 全号；阶段验收只保留 `docs/prompts/accept.md`。

> 审查机器人是 Cubic 和 Codex，两家都必须审过这一版；CodeRabbit 可有可无，但它写在代码旁边的意见照旧要有人回。检查名是 `bot-review`（作业键仍是 `cubic-review`）；`lane.sh` 是一期老工具，不跟着改。

结论先说：
- 一张卡 = 一条跑道跑一次 `tools/lane.sh <卡 id>`，十步，从建工作树到合并、清理。
- 成败只看命令的退出码和 `git diff --name-only`，不看模型自己怎么说。
- 卡住了 = 草稿 PR 加 `blocked` 标签，正文写明卡在哪，交给强模型或 owner。
- 合并的证据只认 CI。owner 的 Mac 不跑 cargo 的测试和构建；跑道在一台 Linux 执行机上。
- 本手册和 `tools/lane.sh` 已在真仓库跑过（第 10 节：已合 200 个 PR）；仍没核实的事见第 10 节。

依据：`docs/02-architecture.md` 第 16 节的 SP6（一张卡的流程）和执行规矩 X2（冻结文件）、X4（两次提交）、X7（8 条跑道、乐观合并）、X12（pi 的用法）、X13（Cubic 审查）、X15（桩和 `todo!()`）、X21（骨架 PR）、X23–X25（`needs_real`、出卡、脚本名）；第 15 节的执行机要求（X8）；第 14 节的工厂隔离约定（G10）。

---

## 1 准备（一次性） {#setup}

### 1.1 仓库设置清单 {#repo-settings}

合并只有一种方式：乐观合并（PR 自己的 CI 全绿就直接 squash 合并，不在最新的 main 上再跑一遍；合并之后 main 上跑一遍 CI 兜底，第 5 节）。仓库放哪只决定有没有分支保护和钱（GitHub 文档的原文，出处在 `docs/00-assumptions.md` 6.10）：

| 仓库 | 分支保护 | 钱 |
|---|---|---|
| 公开 | 有 | Actions 不要钱 |
| 私有，Pro、Team 或 Enterprise Cloud | 有 | 套餐要钱，Actions 按分钟算 |
| 私有，Free | **没有**：必过检查拦不住合并，**不支持** | — |

- 乐观合并：合并前不在最新的 main 上重测，两张卡各自是绿的、合在一起变红，要等合并之后 main 上那遍 CI 才发现（第 5 节说为什么这种情况很少、发现了怎么办）。换来的是合并不排队：一个一个合、每合一个都要在最新的 main 上再跑一遍 CI 的话，8 条跑道时一小时只能合四五个。CI 的遍数不比那样多：main 上同一时刻最多一遍在跑、一遍在等，连着合几个只测最新的那个。
- 不用 merge queue：个人名下的仓库（公开、私有都一样）没有这一项；组织名下的仓库就算有，乐观合并也照样能用，不另写一套。
- “钱”一栏里的“Actions 不要钱”指公开仓库用标准 runner 不计费：GitHub 的价钱页没写这一点，没核实（`docs/04-spec/16-ci-and-gates.md#ci-cost`）。

| # | 项 | 设成什么 | 怎么设 |
|---|---|---|---|
| 1 | 仓库放哪 | GitHub。私有的 Free 套餐没有分支保护，不支持（上表） | owner 建仓库（`docs/02-architecture.md` 文末给 owner 的问题 1） |
| 2 | 合并方式 | 只留 squash；squash 提交的标题用 PR 标题；合并后自动删分支 | `gh api -X PATCH 'repos/{owner}/{repo}' -F allow_squash_merge=true -F allow_merge_commit=false -F allow_rebase_merge=false -F delete_branch_on_merge=true -f squash_merge_commit_title=PR_TITLE -f squash_merge_commit_message=COMMIT_MESSAGES` |
| 3 | `main` 的分支保护（规则集或分支保护规则都行） | 必须走 PR；禁止直接推送、强推、删除 | 仓库 Settings → Rules（或 Branches） |
| 4 | 必过的检查 | `docs/04-spec/16-ci-and-gates.md#ci` 表里“每个 PR 都跑”的全部 job 名（一共 13 个，清单在那一节开头），逐字抄。每晚跑的不算。Cubic 自己的检查项 `cubic · AI code reviewer` 不设必过；`cubic-review`（显示名 `bot-review`）必过，它要求 Cubic 和 Codex 都审过这一版（Cursor Bugbot、CodeRabbit 可有可无，见 1.1.1）、所有机器人在代码旁边的根评论都有非机器人线内回复（修或不修的理由） | 仓库 Settings → Rules（或 Branches）里的 Require status checks to pass |
| 5 | “合并前分支必须是最新的” | 不勾。勾上它每合一个别的 PR 都得重跑一遍 CI，又回到一个一个合；靠合并之后 main 上的那遍 CI 兜底（第 9 项、第 5 节） | 仓库 Settings → Rules（或 Branches） |
| 6 | 人工批准 | 要求的批准数 = 0；勾“需要 Code Owners 批准”（只对改了第 8 项路径的 PR 生效） | 仓库 Settings → Rules（或 Branches）里的 Require a pull request before merging |
| 7 | merge queue | 不开（乐观合并用不上；个人名下的仓库也没有这一项） | — |
| 8 | `CODEOWNERS`（`.github/CODEOWNERS`，P0-G05 建） | 只管测试数据：`/crates/*/tests/data/` 归 owner 的 GitHub 账号。别的冻结文件靠冻结清单和 CI 的 `check_paths.py` 拦，不加进来，免得每个主干 PR 都要等 owner 批 | 文件里一行：`/crates/*/tests/data/ <owner 的 GitHub 用户名前面加 @>` |
| 9 | CI 的触发 | `.github/workflows/ci.yml` 的 `on:` 里有 `pull_request:` 和 `push:`（只 `main`）。`push:` 是乐观合并的兜底，不能删（`lane.sh` 第 1、7、9 步靠它看 main 是不是红的） | 归 `16-ci-and-gates.md`；查：`grep -n -e 'pull_request:' -e 'push:' .github/workflows/ci.yml` |
| 10 | 标签 | 建 `blocked` | `gh label create blocked --color B60205 --description "跑道停下了，等强模型或 owner 处理"` |
| 11 | 审查机器人 | 安装 CodeRabbit GitHub App（https://github.com/apps/coderabbitai）和 Codex connector（https://github.com/apps/chatgpt-codex-connector）到本仓库，Cubic GitHub App 见 1.1.2；CodeRabbit 可有可无，Codex 深查、Cubic 必须审过；等 12 项非 review checks 全绿、CodeRabbit 审完这一版且它的意见都处理完（若开着），先用 `oa.py ask` 叫 Codex 深查，再按 1.1.2 叫 Cubic；不勾自动修 | GitHub Apps/控制台 |
| 12 | 机器账号 | 一个专用的 GitHub 用户（不是 owner 本人），对本仓库有 write 权限。细粒度令牌只给本仓库：Contents 读写、Pull requests 读写、Issues 读写（加标签用）、Actions 读写（main 红了让失败的作业重跑一次，第 5 节）、Workflows 读写（推 `.github/workflows/` 下的文件，1.3）、Checks 只读 | owner 在 GitHub 上建 |
| 13 | Actions 的密钥 | PR 的 CI 不需要任何密钥（用假模型服务器）。需要密钥的只有调真模型的手动/夜间作业。**原仓库不存任何 API key**；谁要跑就用谁的 key：本地直接设环境变量（`DEEPSEEK_API_KEY=<自己的 key> ANTHROPIC_API_KEY=<自己的 key> cargo test -p agent-std --features testkit --test provider_live -- --ignored --nocapture`；成绩表用 `cargo build --locked -p agent-cli && DEEPSEEK_API_KEY=<自己的 key> EVAL_LIVE=1 OPENAGENT="$PWD/target/debug/openagent" sh evals/run.sh basic`）；要在 GitHub Actions 跑就 fork，在自己的 fork 的 Actions secrets 里放自己的 key：repo secret `DEEPSEEK_API_KEY`（nightly 的 `a1-live`/`evals`），并在自己的 fork 建 `g1-manual` environment，放 `G1_ANTHROPIC_API_KEY`、`G1_DEEPSEEK_API_KEY`（建议给该 environment 设 Required reviewers）给 `manual.yml` 的 `provider-live` 用；`NIGHTLY_LIVE` 只在自己的 fork 设成 `true`，原仓库不设（两个 nightly 真模型作业默认不跑）。`manual.yml` 只能手动触发（输入 `job` 选 `provider-live`、`rails-g1`、`evals-scenarios` 或 `both`）；`provider-live` 和 `evals-scenarios` 花的是跑的人自己的模型额度 | 仓库 Settings → Secrets and variables → Actions（以及 Environments → `g1-manual`） |

真模型成绩表怎么跑（用已经发布的二进制，不用在本机编译；原仓库不存 key，用自己的 `DEEPSEEK_API_KEY`）：先 `gh release download v0.1.0 -R 123oqwe/misc-rs -p 'openagent-<目标>.tar.gz' -p SHA256SUMS -D <目录>`，再 `sh install/install.sh --from <目录>` 装好 v0.1.0（仓库里的 `install.sh` 下载地址是占位符，直接从源码跑不会下载；装完按脚本提示把 `~/.local/bin` 加进 `PATH`，或设 `OPENAGENT=<装好的 openagent 路径>`），设 `DEEPSEEK_API_KEY` 并置 `EVAL_LIVE=1`，先 `EVAL_AGENT=openagent sh evals/run.sh basic`，再 `EVAL_AGENT=pi sh evals/run.sh basic`（pi 用夜间作业里固定的版本 1.9.0），或者一次 `EVAL_AGENT="openagent pi" sh evals/run.sh basic`；结果行在 `evals-results.jsonl`（可用 `EVAL_OUT` 换文件名），`python3 -I evals/report.py evals-results.jsonl` 出表。`EVAL_OUT` 是追加写，每次跑之前换一个新文件名或先删掉旧文件：同一 task、agent、run 出现两行时 `report.py` 会退出 2 并写 `has 2 rows: rerun it`。也可以在 Actions 里跑：`gh workflow run manual.yml --repo <自己的 fork> --ref <分支或 tag> -f job=evals-scenarios`（原仓库不存 key，要在自己 fork 的 `g1-manual` environment 里放 `G1_DEEPSEEK_API_KEY`），一次只跑一遍（`EVAL_RUNS=1`，`EVAL_AGENT="openagent pi"`），成绩表写进该次运行的 Summary，`evals-scenarios` 这个 artifact 里有结果 JSONL，以及 openagent 没过的题留下的工作目录和全局目录（`EVAL_KEEP`；pi 的不留，它的命令能看到密钥）；上传前会扫描有没有密钥原文，有就不上传并失败。`scenarios` 里 `multi-turn-constraint` 那题跳过 pi，所以一次应当有 23 行结果（12 题里 pi 少 1 行）。只对可信的分支或 tag 触发这个作业：那个 ref 里的代码会在能拿到 `G1_DEEPSEEK_API_KEY` 的 runner 上跑。

### 1.1.1 加一家审查机器人 {#add-review-bot}

必过检查 `bot-review` 的脚本里有一张 `BOTS` 表（显示名、登录名、应用名、判法）。加一家：

1. 在 `bot-review` 的 `BOTS` 表里加一行（写 `required`；只有 Cubic、Codex 为真，Cursor Bugbot、CodeRabbit 和以后加的是可有可无），并在脚本里写它这一版怎么算审过；已登记的四家各按自己的标记，全部对上头的完整 sha。
2. 在 `tools/tests/test_review_bots.py` 配三份真样本：没意见、有意见、额度用完或没跑成；三份都判对才许加。样本只留用得到的字段，不抄别人仓库的名字和内容。

### 1.1.2 什么时候叫审查机器人、怎么叫 {#call-review-bots}

**两家必须审过：Cubic 和 Codex；CodeRabbit 可有可无（它提的意见照旧要回）。** 次序是别的检查全绿 → Codex 深查 → Cubic 云端审；合并命令会查两家都审没审完最后那一版。`cubic.yaml` 先别动，等 owner 定。

1. 推上去：检查和 CodeRabbit（如果开着自动审）先跑。CodeRabbit 一两分钟还没开始（`paused`、`skipped`、`rate limited`），就留言 `@coderabbitai review`；同一版一直 `Review cancelled`，重叫没用，停下，写进给 Claude 的交接；`@coderabbitai ignore` 作废，PR 正文里有就删掉。
2. 等检查出来，每条意见（CodeRabbit 若审了也算）真跑一遍判真假，真的一起改完，只推一次；推了就回到第 1 步。
3. 等 12 项非 review checks 全绿、CodeRabbit 审完这一版且它的意见都处理完（CodeRabbit 没审也可），才跑 `oa.py ask <PR 号>` 叫 Codex 做深查（`bot-review` 这时还红是等 Codex、Cubic；`oa.py ask` 不会因为 `bot-review` 红就拒绝）。顺序不到命令不会叫它；别自己手动留言 `@codex review`。
4. Codex 深查完先逐条真跑判真假：有真的就改、推、回到第 1 步；都不是真的就逐条回清楚。然后叫 Cubic：头一次在 PR 评论 `@cubic-dev-ai review this PR`，改完再叫只评论 `@cubic-dev-ai incremental review`（全量审和增量审都算，只认这一版；额度用完、没跑成、取消、只审旧头都不算）；Cubic 的意见同样逐条真跑判真假，有真的改、推、回到第 1 步，都清楚了以后再重跑 `bot-review` 作业（它只在推的时候跑，不随评论重跑），绿了进第 5 步；没有意见就直接重跑。
5. 一条真的都没有了，再决定这个 PR 怎么办：合（`oa.py merge`）；不该要了就关掉并写清为什么；走不下去就另开分支，在老 PR 里写上新的在哪。
6. 意见在两个地方都要看：代码旁边的行内评论；只写在审查正文里的（“Outside diff”，带 `cr-comment:v1:<24 位编号>`）。真的不分大小都改，每条配一个“没改时红、改完绿”的用例，在那条下面回提交号；假的回 `不改：不是问题，<跑了什么、看到什么>`。只在正文里的在 PR 里留言回，整个标记都要写，后面跟处理结果。不许只读代码就判；两家提同一件事两条都要回。
7. 合的时候命令会查：检查全绿；最后那一版 Cubic 和 Codex 都审完；每条都回了（CodeRabbit 有意见也要回）。老的 PR 没用上新检查的，关掉再打开一次（只做一次，别人做过的别再做）。
8. 哪家说额度用完了：停下，写进给 Claude 的交接，别绕过去。
9. 不用它们的自动修：不勾“Ask CodeRabbit to fix”，不留 `@codex fix`。

### 1.2 第一次的先后 {#bootstrap}

1. owner 建空仓库，只放一个空的初始提交（`main`）。
2. 做 1.1 的第 1、2、10 项。再到 GitHub 的 Billing 里确认套餐是 Pro（私有的 Free 套餐没有分支保护，不支持，1.1），绑付款方式，给 Actions 设预算上限（建议 $50，1.5）：Phase 0 的 CI 会超过 Pro 含的额度，没绑付款方式 CI 就停。第 8 项的文件随 P0-G05 进来，在那之前不生效。第 11、13 项在 Phase 1 第一条跑道开跑前做。第 12 项（机器账号）：Phase 0 在 owner 的 Mac 上做（8.1，现在的做法）时也放到 Phase 1 前；改在执行机上做时现在就要。
3. 强模型照 8.1 开 P0-G01 的 PR（带 `ci.yml`）。CI 在这个 PR 上跑一次，job 名就有了。
4. P0-G01 合并：这时还没有分支保护，用 `gh pr merge <PR 号> --squash`。
5. 做 1.1 的第 3–7、9 项。第 4 项的 job 名照第 3 步跑出来的抄，再和 `16-ci-and-gates.md#ci` 对一遍。
6. P0-G02 起任务卡的 PR 都乐观合并（第 5 节）：PR 自己的 CI 全绿后 `gh pr merge --squash`。骨架 PR、主干卡合并前先合进最新的 main、等 CI 再绿一遍（第 8 节、第 7 节）。

### 1.3 执行机 {#machine}

- 一台 Linux x86_64 云主机（或容器、虚拟机）。不是 owner 的 Mac。放哪由 owner 定（`docs/02-architecture.md` 文末给 owner 的问题 1）。Phase 1 的跑道开工前要有；Phase 0 的六个 PR 在 owner 的 Mac 上做，不用它（8.1）。
- 规模（估计，没实测）：8 条跑道用 16 核、64 GB 内存、300 GB SSD。每条跑道编译并行数 `CARGO_BUILD_JOBS=2`，编译目录跨卡复用。
- 一个专用的系统用户（下文叫 `lane`），不是 owner 的账户。执行机上只放这个仓库和跑道要的密钥：放开 bash 之后，模型能做这个系统用户能做的任何事。
- 8 条跑道共用这个系统用户和同一个 `.git`：第 1 步在共用的 `.git` 里建分支 `task/<id>`，就是认领（第 6 节）。这和 `docs/02-architecture.md` 第 14 节工厂隔离约定的“一个工人一个容器或系统账户”不一致：那一条防的是工厂跑别人的仓库，跑道只跑本仓库自己的代码。代价是一条跑道里的模型能改到别的跑道的工作树和编译目录。要不要改成一条跑道一个容器，由 owner 定。

要装的东西：

| 软件 | 版本 | 用途 | 装好后查 |
|---|---|---|---|
| bash | 3.2 及以上 | 跑 `tools/lane.sh`（它在 bash 3.2 上能跑） | `bash --version` |
| GNU coreutils | 发行版自带 | `timeout`（到点杀它起的整个进程组）、`seq`、`paste` | `timeout --version` |
| git | 2.40 以上 | 工作树、推送 | `git --version` |
| rustup | 当前版 | 工具链由仓库根的 `rust-toolchain.toml` 定（现在是 1.100.1），带 rustfmt、clippy；第一次在仓库里跑 cargo 时自动装 | 在工作树里 `cargo --version` |
| python3 | 3.9 以上 | `tools/plan.py`、`check_paths.py`、`check_tdd.py`。`tools/usegraph.py` 另要 3.11 以上（它用标准库的 `tomllib`）；跑道和 CI 都不调它，只有重算依赖图时才用 | `python3 --version` |
| Node.js | 22.19.0 以上 | pi 1.9.0 的 `package.json` 里 `engines.node` 是 `>=22.19.0` | `node --version` |
| pi | 钉 1.9.0 | 执行模型的外壳 | `npm install -g @earendil-works/pi-coding-agent@1.9.0`；`pi --version` 打印 `1.9.0` |
| gh | 支持 `gh pr checks --required --json` 的版本 | PR、CI、Cubic、合并（`gh pr merge --squash`） | `gh auth status` 通过；跑一次 `gh auth setup-git`，让 `git push` 用同一个令牌。令牌要有改工作流文件的权限（经典令牌是 `workflow` 这个 scope，`gh auth status` 的 `Token scopes` 一行里看得到；细粒度令牌是仓库权限 Workflows 的读写）：Phase 0 的 PR 和 `P1-X12` 要推 `.github/workflows/` 下的文件，没有这个权限 `git push` 会被 GitHub 拒掉 |

不用装：cargo-nextest、cargo-deny（只在 CI 里用）。

一次性的设置（用户 `lane` 下）：

```sh
git config --global user.name "openagent-lane"
git config --global user.email "<机器账号在 GitHub 上的 noreply 邮箱>"
git clone https://github.com/<组织>/<仓库>.git ~/repo
for n in 1 2 3 4 5 6 7 8; do
  mkdir -p ~/lanes/$n
  git -C ~/repo worktree add --detach ~/lanes/$n/base origin/main
done
mkdir -p ~/lane-sessions ~/.lane-pi
```

### 1.4 环境变量和密钥放哪 {#secrets}

- 密钥只放执行机上的一个文件 `/etc/openagent-lanes.env`，属主 `lane`，权限 `0600`。不进仓库，不进会话目录，不进 PR。

```sh
DEEPSEEK_API_KEY=<DeepSeek 的 key：只给跑道用，在 DeepSeek 控制台设消费上限>
GH_TOKEN=<机器账号的细粒度令牌>
```

- 跑道循环（第 6 节）每取一张卡之前读一遍它：`set -a; . /etc/openagent-lanes.env; set +a`；改了这个文件不用重启循环。删掉一行不会清掉已经读进来的值：要撤掉一项，把它写成空值（`lane.sh` 把空值当没设、用默认值；例如 `LANE_STRONG_MODEL=`，跑道就不再做 strong 卡）。
- `tools/lane.sh` 起 pi 时用 `env -u GH_TOKEN -u GITHUB_TOKEN` 去掉 GitHub 令牌，模型拿不到它。
- 已知缺口：`DEEPSEEK_API_KEY` 必须给 pi，pi 的 bash 子进程也继承它，模型能读到。办法：这把 key 只给跑道用、设消费上限、定期换。
- 原仓库不保存任何公共/owner 的模型 API key：`DEEPSEEK_API_KEY` 不在原仓库 Actions secrets，`G1_ANTHROPIC_API_KEY`、`G1_DEEPSEEK_API_KEY` 不在原仓库 `g1-manual` environment，`NIGHTLY_LIVE` 也不在原仓库设置。要跑真模型测试的人请用自己的 key：本地设同名环境变量跑；要在 GitHub Actions 跑就 fork，在自己的 fork 里配置自己的 secrets/environment/variable（见 1.1 第 13 项）。这样每个人花自己的额度，原仓库没有任何共享 key。注意：执行机跑道上的 pi 子进程仍会继承 `/etc/openagent-lanes.env` 里的 `DEEPSEEK_API_KEY`（见上一条），那是执行机自己的 key，不是原仓库的共享 key。
- pi 的配置目录用 `~/.lane-pi`（`PI_CODING_AGENT_DIR`），和个人的 `~/.pi/agent` 分开。里面不放 `AGENTS.md`、扩展、技能、`settings.json`。
- 其余配置全是 `tools/lane.sh` 开头列的环境变量，见 3.4；要改的也写进这个文件。不写进来的：`LANE_DIR`、`CARGO_TARGET_DIR`（每条跑道各一个：循环按跑道号设 `LANE_DIR`，编译目录默认在它下面）和 `LANE_FROM_STEP`（人工接着跑一张卡时临时给）；写进来会让 8 条跑道共用一个目录，或者每张卡都从中间开始。

### 1.5 钱：大概花多少 {#cost}

估算，不是报价。每一项都写了假设；Phase 0 的 CI 跑完、试跑做完以后，用量出来的分钟数和 token 数换掉。单价：CI 见 `docs/04-spec/16-ci-and-gates.md` 1.6（每分钟 Linux $0.006、Windows $0.010、macOS $0.062）；模型见 `crates/agent-std/models.toml`。

一遍 CI（三个系统全套，依赖有缓存）：

| 作业 | 假设的分钟数 | 钱 |
|---|---|---|
| macOS 全套测试 | 8–15 | $0.50–0.93 |
| Windows 全套测试 | 12–25 | $0.12–0.25 |
| Linux 的全部作业（测试、断网、clippy、deny、栏杆、参考模型、部署冒烟） | 25–45 | $0.15–0.27 |
| 合计 | | 约 $0.8–1.5，macOS 占六成以上 |

- Phase 1 做完时有一百一十多个测试文件，每个单独链接成一个测试程序，所以越往后一遍越慢；上表取的是整个 Phase 1 的平均。
- 一张卡跑几遍：PR 上 1 遍；修 CI 平均再加 1–2 遍；Cubic 头一次评论 `@cubic-dev-ai review this PR`、改完只评论 `@cubic-dev-ai incremental review`；合进 main 后兜底的 1 遍（连着合并时几遍会并成一遍）。约 3–4 遍。

各 phase：

| 项 | Phase 0（6 个 PR） | Phase 1（85 张卡，其中 29 张 strong） | Phase 2（17 张卡，其中 10 张 strong） |
|---|---|---|---|
| CI | $15–35（约 15–21 遍：每个 PR 1 遍，Linux、Windows 第一次跑，平均再修 0.5–1.5 遍；每次合并后 main 上 1 遍；依赖第一次编没有缓存）。另加门 G0 的发布构建至少 2 次（手动一次、推 tag 一次），约 $3–5；合并后发布构建不过，每修一轮再加一遍 PR 的 CI、一遍 main 的 CI 和一次手动发布构建，约 $3–5；推 tag 那次不过，一轮还要多一次推 tag 的发布构建，约 $5–8。超过 Pro 含的约 $18，没绑付款方式时 CI 会停；Actions 预算建议设 $50（1.2 第 2 步） | $200–500 | $40–100 |
| 便宜模型（DeepSeek v4-pro，跑道默认的 `LANE_MODEL`，第 3.4 节） | — | $55–170（56 张，每张约 $1–3） | $7–20 |
| strong 卡的模型 | 由所选的强模型定 | Claude Sonnet 5.5 约 $60–200；Claude Opus 5.5 约 $100–500；不批更强的模型、strong 卡也用 v4-pro 的话约 $30–90（这时 `LANE_STRONG_PROVIDER`、`LANE_STRONG_MODEL` 也要填，见 3.4） | 约为 Phase 1 的三分之一 |
| 试跑（2–3 张内核卡，DeepSeek v4-pro） | — | 不到 $10 | — |
| 每周定时的发布构建（`release.yml`） | 约 $1.5–2.5 一次，一个月约 $6–10 | 同左 | 同左 |

- 模型的假设：一张卡约 3 次会话（红、绿、修）；一次会话约 30 次模型调用，累计输入约 1.6M token，其中约九成命中缓存，输出约 75K token。照 `models.toml` 的价格，一张卡 v4-pro 约 $1.7（表里取 $1–3）、Sonnet 5.5 约 $3.9、Opus 5.5 约 $7.8。试跑就是用来量这几个数的。
- Pro 套餐每月含 3000 分钟，按 Linux 单价折合约 $18，超出的按分钟计费（没在账单上核过）。
- 没算进去的：执行机（云主机，看所选厂商的价）；Cubic（私有仓库 Starter 免费约 20 次/月；超出需升级 Team 或等重置）；每晚的真模型作业（`NIGHTLY_LIVE`，默认关）。
- 结论：Phase 1 固定的大头是 CI，CI 里的大头是 macOS（每遍三个系统都跑是 owner 定的，基线第 20 节 O14）。strong 卡选 Opus 时，模型和 CI 差不多大。仓库公开以后标准 runner 不计费（没核实，`docs/04-spec/16-ci-and-gates.md` 1.6），CI 这一项接近零。
- 能省、现在不做的：把每个包的测试文件合成一个测试程序，少链接一百多次，主要省 Windows 和 macOS 的分钟。代价是一百多张卡的测试命令和文件归属都要改；等 Phase 0 的 CI 量出链接占多少分钟再定。

---

## 2 怎么取下一张卡 {#next}

看现在能开工的卡（最多 8 张，按“压着的工作量”从大到小）：

```sh
git fetch origin
python3 -I tools/plan.py next --from-git --lanes 8
```

- 在最新 main 的检出里跑（卡在 `docs/tasks/*.json` 里，要新的）。
- “已合并”= `origin/main` 上有以 `[<id>]` 开头的提交标题（`--from-git`）。所以仓库的 squash 标题必须是 PR 标题（1.1 第 2 项）。
- 一张卡能开工 = 它的 `depends_on`（`plan.py` 由 `needs_real`、`after` 和骨架卡算出）全部已合并。
- 正在做的卡要用 `--running a,b` 排除。跑道循环的做法（第 6 节）：把所有开着的 `task/*` PR、所有工作树上的 `task/*` 分支、本跑道拒做过的卡都算“在做”，`--lanes` 给 100，只取第一张。
- 骨架卡（id 里是 `-G`）不归跑道：第 6 节的循环把它们滤掉，由强模型照第 8 节做。主干卡（`trunk: true`）和没设 `LANE_STRONG_MODEL` 的 strong 卡，`lane.sh` 在第 2 步拒做（退出码 2）。

---

## 3 一张卡的流程 {#flow}

规矩：
- 红和绿是两个不同的 pi 会话，互相看不到对方的对话。
- 模型不碰 git。两次提交、推送、开 PR 都由 `lane.sh` 做（X4）。
- 成败只看命令的退出码和 `git diff --name-only`。pi 的退出码只记下，不作判据。
- 每一步在 `timeout` 里跑：`lane.sh` 用 `--step <n>` 重新调用自己，到点杀掉这一步的进程组。步里的 pi 和 cargo 各自另包一层 `timeout`（`LANE_PI_TIMEOUT`、`LANE_CMD_TIMEOUT`），它们在自己的进程组里，外层到点杀不到，要等各自到点。每步的输出存进会话目录 `step-<n>.log`。
- 每张卡每次运行一个会话目录：`$SESSION_ROOT/<id>/<年月日-时分秒>/`，留作证据。第 9 步合不进去、从第 1 步重做时，放进它下面的 `redo-<次数>/`。

### 3.1 十步总表 {#steps}

`<跑道目录>` = `LANE_DIR`；`<工作树>` = `<跑道目录>/<id>`；`<会话目录>` 见上。

| 步 | 做什么（完整命令） | 判据 | 失败怎么办 | 几次之后升级 |
|---|---|---|---|---|
| 1 | 先看 main 的 CI（`main_red`，见第 7 步）；`git -C <基准检出> fetch -q --prune origin`；`git -C <基准检出> worktree add -q -b task/<id> <工作树> origin/main`；在工作树里 `CARGO_NET_OFFLINE=false cargo fetch --locked` | main 不是红的；三条退出码都是 0 | main 的 CI 红着：退出码 1，不开工（第 5 节“合并之后的兜底”）。分支或目录已经有了：退出码 2，跑道去取别的卡（故障表第 1 行）。fetch 失败隔 10、20 秒重试。别的失败（fetch 三次都失败、`cargo fetch` 失败、这一步超时）：撤掉建了一半的工作树和分支，退出码 1，不开 PR | 不升级：环境问题或在等 main 修好，跑道循环歇 10 分钟再取 |
| 2 | `python3 -I tools/plan.py card <id> > <会话目录>/card.md` | 退出码 0，输出里没有 `!! 缺`；不是骨架卡、不是主干卡；strong 卡已经设了 `LANE_STRONG_MODEL` | 出卡失败：标 blocked。骨架卡、主干卡、没设 `LANE_STRONG_MODEL` 的 strong 卡：撤掉工作树和分支，退出码 2 | 出卡失败：马上 |
| 3 | 红：新开 pi 会话 `<id>-red`（提示原文见 3.2）。pi 退出后脚本依次：撤销 `tests` 以外的改动；查 `tests` 里每个文件都在；`cargo test --no-run`；`<red_cmd>` | 改动只在 `tests`（有越界就撤销，算这次失败）；`cargo test --no-run` 退出码 0；`<red_cmd>` 退出码不是 0，也不是 124、137（超时）；输出里 `todo!()` 的 panic（`panicked at <文件>:<行>:<列>:` 下一行是 `not yet implemented`）都落在本卡 `owns` 或 `tests` 的文件里。集成卡（X）改成：`<green_cmd>` 退出码 0 | 检查日志作附件，喂回同一个会话（重试提示），再查。`todo!()` 落在 `owns`、`tests` 以外：不喂回，马上标 blocked，原因里写是哪个文件、归哪张卡、那张卡在本工作树的历史里合没合并（还没合并：多半是本卡的 `needs_real` 漏写了它；已合并：那张卡交出时留了桩。模型改不了那个文件，喂回去只会白烧轮数） | 共 3 次（首次加重试 2 次）还不对：标 blocked |
| 4 | `git add -A -- <改动的文件>`；`git commit -q -m "[<id>] test: <卡的 title>"` | 提交里只有 `tests` 的文件 | 有别的文件：退出码 1（脚本的 bug），标 blocked | 马上 |
| 5 | 绿（集成卡跳过）：新开 pi 会话 `<id>-green`。pi 退出后脚本依次：撤销 `owns` 以外的改动；`<green_cmd>`；`cargo fmt --all -- --check`；`cargo clippy --workspace --all-targets --locked -- -D warnings`；在 `owns` 的 `.rs` 文件里找字面的 `todo!(`；`sh tools/check_rails.sh`（文件在才跑）；`git diff --numstat HEAD -- <owns>` 数新增行 | 改动只在 `owns` 且不为空；四条命令退出码都是 0；`owns` 里一处 `todo!(` 都不剩，注释里提到的也算（AGENTS.md 第 11 条；和门槛 G1 是同一条查法，每个 PR 的 CI 不查，所以在这里查）；新增行数不超过 `max_lines`（卡里没写就按 `size`：S 200、M 400、L 600） | 检查日志作附件，喂回同一个会话。`<green_cmd>` 的输出里有落在 `owns`、`tests` 以外的 `todo!()` panic：同第 3 步，马上标 blocked。没过、过了都看：别的卡的桩 panic 被 `guarded()` 接住时测试照样能过，panic 在别的线程上时信息会留在输出里（第 7、8 步修的时候也这样查） | 首次加 3 轮还不过：标 blocked |
| 6 | `git commit -q -m "[<id>] impl: <title>"`（集成卡没有这个提交）；`python3 -I tools/check_paths.py --task <id> --base origin/main`；`python3 -I tools/check_tdd.py --task <id> --base origin/main`；推送（见下）；`gh pr create --base main --head task/<id> --title "[<id>] <title>" --body-file <会话目录>/pr-body.md`（这个分支已有开着的 PR 就 `gh pr edit <PR 号> --body-file <会话目录>/pr-body.md`） | 两个检查脚本退出码 0；PR 建好 | 检查脚本没过：标 blocked（脚本或卡有问题）。推送或建 PR 出错：退出码非 0，标 blocked | 马上 |
| 7 | 等 CI：每 30 秒 `gh pr checks <PR 号> --required --json name,bucket`（先确认 PR 头上的提交 = 本地 HEAD），只看除 `cubic-review` 外的 12 项（它在第 8 步 Codex 深查和 Cubic 审查都完成后才可能变绿） | 列出的每项 `bucket` 都是 `pass` 或 `skipping` | 有 `fail` 或 `cancel`：先看 main 是不是红的（`main_red`：`gh run list --workflow ci.yml --branch main --event push --status completed --limit 20 --json conclusion,databaseId,attempt`，去掉 `cancelled` 之后最新那条是 `failure`、`timed_out` 或 `startup_failure`；它的 `attempt` 是 1 就 `gh run rerun <databaseId> --failed` 一次，报错不管）。是：PR 的 CI 测的是“PR 合进当时的 main”，红的可能不是这张卡；每 30 秒看一次，等 main 变绿，再 `git merge --no-edit origin/main`、`git push -q origin HEAD:task/<id>`，CI 重跑，不算一轮。不是：取失败日志（第 4 节）作附件，新开 pi 会话 `<id>-ci-<轮>`，只改 `owns`；本地检查（同第 5 步，不数行数）过了才提交 `[<id>] fix: ci 第 <轮> 轮` 并推送；本地没过就在同一个会话里再喂一次本地日志 | 3 轮还红；一轮里修两次本地都不过；90 分钟跑不完；main 红了 90 分钟还没修好：标 blocked |
| 8 | 读 Codex 和 Cubic：12 项非 review checks 全绿后，先跑 `oa.py ask <PR 号>` 叫 Codex 深查；Codex 审完且意见处理完，再跑 `oa.py ask <PR 号>` 叫 Cubic（头一次在 PR 评论 `@cubic-dev-ai review this PR`，改完再叫只评论 `@cubic-dev-ai incremental review`，不要每次 push 触发），等 `cubic-dev-ai[bot]` 在 `commit_id == head` 的 review；在 PR 留一条非机器人评论写明确认审查并逐条决定（修/不修理由）；每条行内评论都要在线程里回复或由新提交修掉 | `cubic-review` 变绿（它检查 Codex 和 Cubic 都真实审过这一版，且每条行内发现有线内回复；CodeRabbit 有意见也要回） | 没有真实审查（Codex 或 Cubic 额度用完 / 没触发 / 失败 / 取消 / 只审旧头）：先触发/修好额度，等不到就标 blocked，**不许合并**。有行内发现：作附件新开 pi 会话 `<id>-fix-<轮>` 修；提交 `[<id>] fix: cubic 第 <轮> 轮`、推送；等 12 项非 review checks 重新全绿、Codex 深查完后，对新 head 再叫 Cubic 只评论 `@cubic-dev-ai incremental review` | 3 轮还有评论；30 分钟等不到真实审查：标 blocked |
| 9 | 前置条件：`cubic-review` 已绿（Codex 和 Cubic 都真实审查过这一版 + 确认评论 + 每条行内发现已回复/修掉；CodeRabbit 有意见也要回）；main 的 CI 红着先等它变绿（同第 7 步的 `main_red`，最多 90 分钟）；再 `gh pr merge <PR 号> --squash --match-head-commit <HEAD 的 sha>`，不先合进最新的 main、不再等一遍 CI（乐观合并，第 5 节）；成功后每 30 秒 `gh pr view <PR 号> --json state --jq .state` | `state` 是 `MERGED`；`git log origin/main --format=%s` 里有以 `[<id>]` 开头的标题 | `gh pr merge` 失败后查到 PR 和 main 有冲突（`gh pr view <PR 号> --json mergeable` 是 `CONFLICTING`）：撤掉工作树和本地分支，从第 1 步重做（基于新的 main），PR 和远端分支留着。失败、没有冲突（多半是 GitHub 一时出错、合并状态还在算）：等 30 秒再查一次 PR，已经是 `MERGED` 就确认标题；不是就再试，连这次一共最多 `LANE_MERGE_TRIES`（5）次 | 重做 2 次还合不进去；5 次都没合进去；`gh pr merge` 成功后 10 分钟还不是 `MERGED`；PR 被人关了；main 红了 90 分钟还没修好：标 blocked。合并了但标题不对：退出码 5 |
| 10 | `git worktree remove --force <工作树>`；`git branch -D task/<id>`；`git fetch -q --prune origin`；`python3 -I tools/plan.py next --from-git --lanes 8` | 退出码 0 | 退出码 1，留给人清理（故障表第 1 行） | 不升级 |

推送的写法（第 6、7、8 步和标 blocked 时都用）：
- 远端还没有 `task/<id>`：`git push -q -u origin task/<id>`。
- 远端已有（重做、修复）：先 `git fetch -q origin`，再 `git push -q --force-with-lease=task/<id>:<远端 task/<id> 的 sha> -u origin task/<id>`。

每一步的超时（秒，`LANE_STEP_TIMEOUTS` 依次是第 1 到 10 步）：

| 步 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|
| 上限 | 900 | 300 | 14400 | 120 | 21600 | 900 | 21600 | 32400 | 10800 | 600 |

一步超时或出错（退出码不是 0、2、3、4、5）：主流程标 blocked，原因写“第 <n> 步超过 <秒> 秒”或“第 <n> 步出错（退出码 <rc>）”。第 1 步和第 10 步例外：只退出码 1，不开 PR（第 1 步还没有东西可交；第 10 步时卡已经合并了）。

PR 正文（第 6 步写进 `<会话目录>/pr-body.md`）：

````text
任务卡：<id>（出卡：`python3 -I tools/plan.py card <id>`）
跑道：<主机名>:<跑道目录>；会话目录：<会话目录>

## 红：第一次提交之后的检查输出（末尾 40 行）

```text
<第 3 步最后一次检查日志的末尾 40 行：cargo test --no-run 和 red_cmd 的输出>
```

## 绿：第二次提交之前的检查输出（末尾 40 行）

```text
<第 5 步最后一次检查日志的末尾 40 行：green_cmd、fmt、clippy 的输出>
```
````

没有对应的日志时（集成卡没有绿；或从第 6 步以后接着跑），那一段写“（没有：集成卡没有绿这一步，或者这次是从第 <n> 步接着跑的）”。

### 3.2 给 pi 的提示原文 {#prompts}

起 pi 的完整命令（`lane.sh` 的 `pi_run`）：

```sh
env -u GH_TOKEN -u GITHUB_TOKEN PI_CODING_AGENT_DIR="$LANE_PI_HOME" PI_OFFLINE=1 PI_TELEMETRY=0 \
  timeout -k 30 "$LANE_PI_TIMEOUT" pi --mode json \
  --provider deepseek --model deepseek-v4-pro --thinking high \
  --session-dir "<会话目录>/pi" --session-id "<id>-<会话名>" \
  -na -ne -ns -np --no-themes --tools read,bash,edit,write,grep,find,ls \
  --append-system-prompt "<会话目录>/card.md" \
  --append-system-prompt "<工作树>/crates/<包>/AGENTS.md" \
  -- @<附件> "<提示原文>" \
  > "<会话目录>/pi-<这次的名字>.jsonl" 2> "<会话目录>/pi-<这次的名字>.err" < /dev/null
```

- 任务卡（`plan.py card` 的输出）用文件传，放进系统提示：pi 自动压缩上下文时它不会被摘要掉。
- 卡的 `owns` 和 `tests` 涉及的每个包，如果包目录下有 `AGENTS.md`（例如 `crates/agent-kernel/AGENTS.md`），各加一个 `--append-system-prompt`。仓库根的 `AGENTS.md`、`CLAUDE.md` 由 pi 自己从当前目录读到（没传 `-nc`）。
- `--provider`、`--model` 按卡的 `tier` 取：cheap 用 `LANE_PROVIDER`、`LANE_MODEL`；strong 用 `LANE_STRONG_PROVIDER`、`LANE_STRONG_MODEL`。
- `@<附件>` 只在重试和修复时有（上一次的检查日志、CI 日志、Cubic 评论）。
- 会话名：红 `red`；绿 `green`；修 CI 第 n 轮 `ci-<n>`；修 Cubic 第 n 轮 `bugbot-<n>`。重试用同一个会话名，pi 接着同一个会话。

提示里的占位符由 `lane.sh` 填：

| 占位符 | 填成什么 |
|---|---|
| `<id>` | 卡的 id，例如 `P1-K05` |
| `<tests 清单>` | 卡的 `tests`，一行一个，每行前面加 `- ` |
| `<owns 清单>` | 卡的 `owns`，一行一个，每行前面加 `- ` |
| `<red_cmd>`、`<green_cmd>` | 卡里的原文 |
| `<max_lines>` | 卡的 `max_lines`；没写就按 `size` 折算 |
| `<fmt 命令>` | `LANE_FMT_CMD`，默认 `cargo fmt --all -- --check` |
| `<clippy 命令>` | `LANE_CLIPPY_CMD`，默认 `cargo clippy --workspace --all-targets --locked -- -D warnings` |
| `<会话目录>` | 这次运行的会话目录（绝对路径） |

下面五段和 `tools/lane.sh` 里 `prompt_red`、`prompt_x`、`prompt_green`、`prompt_retry`、`prompt_fix` 逐字相同。改一处要同时改另一处。

**红（第 3 步，普通卡）**

```text
你在做任务卡 <id> 的「红」这一步。任务卡全文在系统提示里（以「# <id>：」开头），一切以它为准。

只做一件事：新建下面这些测试文件，把任务卡「测试用例」一节的每一条写成测试。
<tests 清单>

规矩：
1. 只许新建或修改上面列的文件。别的文件一个字都不许动：源码、Cargo.toml、Cargo.lock、tests/data/ 下的数据、文档都不行。
2. 只通过包的公开接口测试。源码里不许加 #[cfg(test)]。
3. 期望值照任务卡写死。不许为了让测试过而放宽断言、加 #[ignore] 或者跳过用例。
4. 实现现在还是桩，所以测试应当能编过、但跑起来失败。
5. 写完自己跑这两条：
   cargo test --no-run
   （必须编过）
   <red_cmd>
   （必须失败；失败的原因是断言不成立或碰到 todo!()，不是编译错误，也不是卡住不动）
6. 不要 git commit，不要 git push，不要开 PR。提交由外面的脚本做。
7. 任务卡有说不清、互相矛盾、或者照着写就编不过的地方：不要猜。把卡在哪一句、为什么，写进文件 <会话目录>/blocked.md，然后停下。
```

**红（第 3 步，集成卡 X）**

```text
你在做任务卡 <id>。这是一张集成卡：只写测试，不写实现。任务卡全文在系统提示里（以「# <id>：」开头），一切以它为准。

只做一件事：新建下面这些测试文件，把任务卡「测试用例」一节的每一条写成测试。
<tests 清单>

规矩：
1. 只许新建或修改上面列的文件。别的文件一个字都不许动：源码、Cargo.toml、Cargo.lock、tests/data/ 下的数据、文档都不行。
2. 只通过包的公开接口测试。
3. 期望值照任务卡写死。不许放宽断言、加 #[ignore] 或者跳过用例。
4. 这张卡要测的实现都已经合并了，所以测试应当能编过，而且跑起来通过。
5. 写完自己跑这一条：
   <green_cmd>
   （必须通过）
6. 不要 git commit，不要 git push，不要开 PR。提交由外面的脚本做。
7. 照任务卡写的测试却不过：说明别的卡的实现有 bug。不要改源码，也不要改期望值去迁就它。把哪条用例、期望什么、实际是什么，写进文件 <会话目录>/blocked.md，然后停下。任务卡有说不清的地方也一样写进这个文件，然后停下。
```

**绿（第 5 步）**

```text
你在做任务卡 <id> 的「绿」这一步。任务卡全文在系统提示里（以「# <id>：」开头），一切以它为准。测试已经写好并提交了，现在跑起来是红的。

只做一件事：改实现，让测试变绿。只许改下面这些文件：
<owns 清单>

规矩：
1. 别的文件一个字都不许动。尤其不许改任何测试文件、tests/data/ 下的数据、Cargo.toml、Cargo.lock、lib.rs、mod.rs。
2. 这次新增的代码不超过 <max_lines> 行。
3. 照任务卡「契约原文」写。类型名、函数名、报错原文、键名照抄，不另起名字。
4. 写完自己跑这几条，全部要过：
   <green_cmd>
   <fmt 命令>
   （不过就先跑 cargo fmt --all）
   <clippy 命令>
5. 不要 git commit，不要 git push，不要开 PR。提交由外面的脚本做。
6. 测试本身写错了、契约说不清或自相矛盾、不改别的文件就做不成：不要猜，也不要绕过去。把卡在哪一句、为什么，写进文件 <会话目录>/blocked.md，然后停下。
```

**重试（第 3、5 步喂回同一个会话；第 7、8 步一轮里本地检查没过时也用它）**

```text
上一次的结果没过外面脚本的检查。没过的命令和它的输出在附上的文件里；如果你改了不许改的文件，脚本已经把它们撤销了，文件里列着是哪些。
照上一条消息的规矩修好，修完把上一条消息里要你跑的命令再跑一遍。
修不好，或者要改不许改的文件才能修：把原因写进文件 <会话目录>/blocked.md，然后停下。
```

**修 PR（第 7、8 步，每轮一个新会话）**

```text
你在修任务卡 <id> 的 PR。任务卡全文在系统提示里（以「# <id>：」开头），一切以它为准。测试和实现都已经提交并推上去了。
<这一轮的说明>

只许改下面这些文件：
<owns 清单>

规矩：
1. 别的文件一个字都不许动。尤其不许改任何测试文件、tests/data/ 下的数据、Cargo.toml、Cargo.lock、lib.rs、mod.rs。
2. 修完自己跑这几条，全部要过：
   <green_cmd>
   <fmt 命令>
   （不过就先跑 cargo fmt --all）
   <clippy 命令>
3. 不要 git commit，不要 git push。提交由外面的脚本做。
4. 问题出在测试本身、出在不许改的文件里、或者你认为评论不对：不要改代码迁就它。把原因逐条写进文件 <会话目录>/blocked.md，然后停下。
```

`<这一轮的说明>` 两种：
- 第 7 步：`CI 有检查没过。附上的文件是这一版失败的 job 的日志（gh run view --log-failed 的输出）。`
- 第 8 步：`评审机器人 Cubic 在 PR 上留了行内评论。附上的文件里每条评论一段：先是文件和行号，再是评论原文。逐条看，是真问题就改掉。`

模型写了 `<会话目录>/blocked.md`（非空）= 它认为卡里有说不清的地方。脚本每次 pi 退出后先查这个文件，有就标 blocked，正文附上它。

### 3.3 pi 的开关和版本 {#pi-flags}

核对来源：
- 0.85.1：本机 `pi --version` 打印 `0.85.1`；本机 `pi --help`；本机安装包里的 `docs/usage.md`、`docs/environment-variables.md`；`--append-system-prompt` 读文件这一条另查了安装包的源码 `dist/core/resource-loader.js`（函数 `resolvePromptInput`：路径存在就读文件内容）。
- 1.9.0：上游 `github.com/earendil-works/pi` 的 tag `v1.9.0`（2026-12-09 发布）里的 `packages/coding-agent/docs/cli.md`、`environment-variables.md`、`cli-integration.md`、`security.md`；DeepSeek 的模型 id 取自同一 tag 的 `packages/ai/catalog/providers/deepseek.ts`。
- 执行机钉 1.9.0。下表 `lane.sh` 用到的开关两个版本都有；只在一个版本里有的，标出来，不用。

| 用途 | `lane.sh` 的写法 | 0.85.1 | 1.9.0 |
|---|---|---|---|
| 跑一次、输出 JSONL 事件、跑完退出 | `--mode json` | 有（`Output mode: text (default), json, or rpc`） | 有（`Run the supplied prompts, write JSONL events to stdout, then exit`） |
| 选模型 | `--provider deepseek --model deepseek-v4-pro` | 有。内置目录里 DeepSeek 的 id：`deepseek-v4-flash`、`deepseek-v4-flash-vision-exp`、`deepseek-v4-pro` | 有。`--provider` 必须和 `--model` 一起用。内置目录里的 id：`deepseek-flash`、`deepseek-v4-pro` |
| 思考档 | `--thinking high` | 有：off、minimal、low、medium、high、xhigh、max | 有，档位相同；超出模型能力的会被压到模型支持的档 |
| 任务卡用文件传进系统提示 | `--append-system-prompt <文件路径>`，可以给多次 | 有（`Append text or file contents to the system prompt (can be used multiple times)`） | 有（`--append-system-prompt <text\|path>`：`Appends text or an existing file to the system prompt and is repeatable`） |
| 会话存哪 | `--session-dir <目录>` | 有 | 有，优先于 `PI_CODING_AGENT_SESSION_DIR` |
| 固定会话名，重试接着同一个会话 | `--session-id <id>` | 有（`Use exact project session ID, creating it if missing`） | 有（已有同名会话就打开，没有就建）；只许字母、数字、`.`、`_`、`-`，首尾必须是字母或数字 |
| 不信任仓库里的 `.pi/` | `-na`（`--no-approve`） | 有 | 有 |
| 不加载扩展 | `-ne`（`--no-extensions`） | 有（只关自动发现的扩展） | 有，内置扩展（含内置 MCP）也一起关；另有 `--no-mcp`，0.85.1 没有，不用 |
| 不加载技能、提示模板、主题 | `-ns`、`-np`、`--no-themes` | 有 | 有 |
| 工具白名单 | `--tools read,bash,edit,write,grep,find,ls` | 有；grep、find、ls 默认关 | 有；默认只开 read、bash、edit、write；写纯名字的清单就整个替换默认 |
| 消息和附件 | `-- @<文件> "<提示>"` | 有（`@files`、`--`） | 有；`@path` 按当前目录解析 |
| 配置目录 | 环境变量 `PI_CODING_AGENT_DIR` | 有 | 有；另有 `--agent-dir`，0.85.1 没有，不用 |
| 启动时不联网 | 环境变量 `PI_OFFLINE=1` | 有（关更新检查、包更新、安装遥测） | 有（关 pi.dev 的版本检查和模型目录刷新） |
| 关遥测 | 环境变量 `PI_TELEMETRY=0` | 有 | 1.9.0 的 `environment-variables.md` 里没有这一项（设了无害） |
| 读 `AGENTS.md`、`CLAUDE.md` | 默认读（不传 `-nc`） | 从当前目录和各级上级目录读，外加配置目录里的 `AGENTS.md` | 有，`-nc` 关 |
| DeepSeek 的 key | 环境变量 `DEEPSEEK_API_KEY` | `pi --help` 列出 | 有 |
| 退出码 | 不作判据 | 文档没写 | `cli-integration.md`：JSON 模式下回答出错或被中止，本身不会让退出码非 0 |

本机 `pi --help` 另外列出 `--mcp-config`、`--sec-file-reads`、`--json-schema` 这类“Extension CLI Flags”：那是本机装的扩展加的，不是 pi 本身的开关；跑道传 `-ne`，用不到。

### 3.4 `lane.sh` 的配置 {#config}

全走环境变量。没设就用默认值。

| 变量 | 默认值 | 含义 |
|---|---|---|
| `LANE_DIR` | `$HOME/lanes/1` | 跑道目录：工作树 `<跑道目录>/<id>` 和编译目录都在这下面 |
| `SESSION_ROOT` | `$HOME/lane-sessions` | 会话目录的根 |
| `LANE_REPO` | `lane.sh` 所在检出的根目录 | 工作树挂在它的 `.git` 上；第 10 步在这里跑 `plan.py next` |
| `LANE_PROVIDER` | `deepseek` | cheap 卡的 pi provider |
| `LANE_MODEL` | `deepseek-v4-pro` | cheap 卡的模型 |
| `LANE_STRONG_PROVIDER` | 空 | strong 卡的 provider；和 `LANE_STRONG_MODEL` 一起填 |
| `LANE_STRONG_MODEL` | 空 | strong 卡的模型；空 = 跑道不做 strong 卡（`docs/02-architecture.md` 文末给 owner 的问题 3 定了再填；不批更强的模型，就把这两个变量填成和 `LANE_PROVIDER`、`LANE_MODEL` 一样；填好之后照第 6 节清空各跑道的 `refused.txt`） |
| `LANE_THINKING` | `high` | pi 的 `--thinking` |
| `LANE_PI_HOME` | `$HOME/.lane-pi` | pi 的配置目录 |
| `LANE_PI_TIMEOUT` | `3600` | 一次 pi 运行的上限（秒） |
| `LANE_CMD_TIMEOUT` | `1800` | 一条 cargo 命令的上限（秒） |
| `LANE_CI_TIMEOUT` | `5400` | 等一轮 CI 的上限（秒）；第 7 步等 main 的 CI 变绿也用这个上限 |
| `LANE_BUGBOT_TIMEOUT` | `1800` | 等 Cubic 看完一版的上限（秒） |
| `LANE_REQUIRED_CHECKS` | `fmt,clippy,deny,rails,docs,plan,task-branch,model,offline,test ubuntu-24.04,test macos-15,test windows-2025` | 等 CI 时要等齐的必过检查名（英文逗号分隔，不含 `cubic-review`）；少了一项就接着等，不提前判绿 |
| `LANE_MERGE_TIMEOUT` | `600` | 第 9 步 `gh pr merge` 成功之后，等 PR 变成已合并的上限（秒） |
| `LANE_MERGE_TRIES` | `5` | 第 9 步最多试几次 `gh pr merge`（失败多半是 GitHub 一时出错、合并状态还在算；有冲突不再试，退出码 4） |
| `LANE_POLL` | `30` | 轮询 GitHub 的间隔（秒） |
| `LANE_STEP_TIMEOUTS` | `900 300 14400 120 21600 900 21600 32400 10800 600` | 第 1 到 10 步各自的上限（秒） |
| `LANE_RED_RETRIES` | `2` | 红做得不对时再试几次 |
| `LANE_FIX_ROUNDS` | `3` | 绿、CI、Cubic 各自最多喂回几轮 |
| `LANE_REDO_MAX` | `2` | 第 9 步和 main 有冲突（退出码 4）后从第 1 步重做的次数上限 |
| `LANE_FROM_STEP` | `1` | 从第几步开始（处理完 blocked 之后接着跑） |
| `LANE_FMT_CMD` | `cargo fmt --all -- --check` | 格式检查；和 `16-ci-and-gates.md#ci` 不一致时照 CI 改 |
| `LANE_CLIPPY_CMD` | `cargo clippy --workspace --all-targets --locked -- -D warnings` | clippy；和 `16-ci-and-gates.md#ci` 不一致时照 CI 改 |
| `CARGO_BUILD_JOBS` | `2` | 每条跑道的编译并行数 |
| `CARGO_TARGET_DIR` | `$LANE_DIR/target` | 每条跑道一个编译目录，跨卡复用 |

另外 `lane.sh` 固定导出 `CARGO_NET_OFFLINE=true`：第 1 步 `cargo fetch` 之后不再联网，模型加不了新依赖。

### 3.5 `lane.sh` 的退出码 {#exit}

| 退出码 | 含义 | 跑道循环怎么办 |
|---|---|---|
| 0 | 已合并并清理 | 取下一张 |
| 1 | 用法错；第 1 步失败（取 main、建工作树、拉依赖）或 main 的 CI 红着不开工；或第 10 步清理失败（卡已合并） | 歇 10 分钟再取；人看会话目录里的 `step-<n>.log` |
| 2 | 这张卡不归跑道做：骨架卡、主干卡、没设 `LANE_STRONG_MODEL` 的 strong 卡、分支已经有了 | 记进本跑道的 `refused.txt`，以后不再取它 |
| 3 | 已标 blocked | 取下一张 |
| 4 | 第 9 步和 main 有冲突 | 从第 1 步重做（基于新的 main）；最多 `LANE_REDO_MAX` 次，到头标 blocked |
| 5 | 已合并，但 `origin/main` 上找不到以 `[<id>]` 开头的提交标题 | 人查仓库的 squash 标题设置（1.1 第 2 项） |

---

## 4 读 CI 和 Cubic {#ci-bugbot}

在工作树里跑。`{owner}`、`{repo}` 是 gh 的占位符，原样写，gh 自己换成当前仓库。

PR 号：

```sh
gh pr list --head task/<id> --state open --json number --jq '.[0].number'
```

等 CI：

```sh
# 先确认 PR 头上的提交就是本地 HEAD
gh pr view <PR 号> --json headRefOid --jq .headRefOid
git rev-parse HEAD
# 只看必过的检查；bucket 是 pass、fail、pending、skipping、cancel 之一
gh pr checks <PR 号> --required --json name,bucket,link
# 人看时可以一直等到跑完
gh pr checks <PR 号> --required --watch --interval 30
```

- 判据：列出的每项 `bucket` 都是 `pass` 或 `skipping` = 全绿；有 `fail` 或 `cancel` = 红；有 `pending` = 再等。
- 刚推送时可能还没登记上检查（输出为空）：再等，不算绿。
- 不看 `gh pr checks` 的退出码（有检查在跑时它是 8），只看 JSON。

取失败日志：

```sh
gh run list --branch task/<id> --commit <HEAD 的 sha> --json databaseId,conclusion,workflowName \
  --jq '.[] | select(.conclusion == "failure")'
gh run view <databaseId> --log-failed
```

- `lane.sh` 每个失败的 run 取末尾 400 行喂给模型。一个失败的 run 都找不到（失败的不是 Actions，或者被取消了）：改附 `gh pr checks <PR 号> --required` 的输出。

Cubic 的行内评论：

```sh
# 全部
gh api --paginate 'repos/{owner}/{repo}/pulls/<PR 号>/comments?per_page=100' \
  --jq '.[] | select(.user.login == "cubic-dev-ai[bot]")'
# 只看它对这一版（<sha>）留的：lane.sh 喂给模型的就是这些
gh api --paginate 'repos/{owner}/{repo}/pulls/<PR 号>/comments?per_page=100' \
  --jq '.[] | select(.user.login == "cubic-dev-ai[bot]" and .original_commit_id == "<sha>") | {path, line: (.original_line // .line), body}'
```

Cubic 看完这一版没有：

```sh
# 它的检查项
gh api 'repos/{owner}/{repo}/commits/<sha>/check-runs?per_page=100' \
  --jq '.check_runs[] | select(.name == "cubic · AI code reviewer") | {status, conclusion}'
# 它的审查
gh api --paginate 'repos/{owner}/{repo}/pulls/<PR 号>/reviews?per_page=100' \
  --jq '.[] | select(.user.login == "cubic-dev-ai[bot]") | {commit_id, state, body}'
```

判据：
- 看完了 = 两样都有：① `<sha>` 上 `cubic-dev-ai` 最新一次检查 `status == completed`、`conclusion == success`、标题正好 `AI review completed`；② 有一条 `cubic-dev-ai[bot]` 的审查 `commit_id == <sha>`，正文第一行是审查摘要（`issues found` / `issue remains` / `issues were addressed`，全量 `across N files` 和增量 `and verified against the latest diff` 都算）。差一样就不算；额度用完（`can't start this review`、`monthly review limit`）、`skipping`、`Cubic couldn't run`、取消、在跑、只审旧头等只写进报错，不算审过，**不许合并**；审查正文不整段扫。
- 触发方式：`cubic.yaml` 关闭自动审查；等 12 项非 review checks 全绿、Codex 深查之后，头一次在 PR 评论 **一次** `@cubic-dev-ai review this PR`，改完再叫只评论 `@cubic-dev-ai incremental review`，再只重跑 `cubic-review` 这个 job（不要重跑整套 CI，不要每次 push 触发）。等不到或额度用完先报 Harry。
- 审查之后要有一条非机器人 PR 评论，写明已看 Cubic 审查并对发现作出决定（修 / 不修的理由）。机器门禁 `cubic-review` 校验真实审查和每条行内发现的线内回复。
- 没处理的评论 = `cubic-dev-ai[bot]` 的行内根评论里 `original_commit_id` 等于 `<sha>`、且线程里没有非机器人回复的那些。每条都要在线程里回复：修了给提交，不修给具体理由。旧版本上的评论不算：它们在前几轮已经喂给模型处理过。
- 没发现问题时，Cubic 的审查正文会给出 0 issues found / no issues 的结果；有发现时，每条行内评论以 `P1:` / `P2:` 等优先级开头，可能带 `<!-- metadata:{"confidence":<数字>} -->`。
- cubic.yaml 里 `resolve_threads_when_addressed: false`，Cubic 不会自动解决线程；必须逐条回复。
- 额度：仓库是 private，Cubic Starter 免费约 20 次 PR review/月/org；每次只对最终 head 触发一次，超限前先问 Harry（可升级 Team 或评估替代方案）。

---

## 5 合并和清理 {#merge}

合并只有一种方式：乐观合并。PR 自己的必过检查全绿（第 7、8 步）就合，不先合进最新的 main、不再等一遍 CI。必过检查里包含 `cubic-review`：没有真正的 Cubic 审查（这一版）、或还有未回复的 Cubic 行内发现，或 Codex 没审这一版，这一项都是红的，**不许合并**。“Cubic couldn’t run / usage limit”、`skipping`、取消、只审旧头、没有审查记录，都不是审过。不用 merge queue：个人名下的仓库没有这一项（1.1 开头），有 merge queue 的仓库上这套做法照样能用。

`lane.sh` 第 9 步：
1. main 的 CI 红着先不合（3.1 第 7 步的 `main_red`；第一次尝试红的先让它重跑一次失败的作业），每 30 秒看一次，等它变绿，最多 90 分钟，超时标 blocked。理由：`push` 的那遍只测最新的 main，红着还往上合，红的区间越拉越长，越难找出是哪张卡弄红的。
2. 合并：`gh pr merge <PR 号> --squash --match-head-commit <HEAD 的 sha>`。成功：每 30 秒 `gh pr view <PR 号> --json state --jq .state`，是 `MERGED` 就确认标题（下面）；是 `CLOSED`（被人关了）标 blocked；`LANE_MERGE_TIMEOUT`（10 分钟）还不是 `MERGED` 也标 blocked。
3. 失败：先等 30 秒（`LANE_POLL`；GitHub 一时出错、合并状态还在算时，马上重试会在几秒内把次数用完），再查一次 `state`：已经是 `MERGED`（命令报错，合并其实做完了）就确认标题。不是：`gh pr view <PR 号> --json mergeable --jq .mergeable` 是 `CONFLICTING` 就退出码 4，从第 1 步重做；别的回到第 2 点。连第一次一共最多 `LANE_MERGE_TRIES`（5）次，用完标 blocked。

为什么合并前可以不在最新的 main 上重测：
- 重测防的是“两张卡各自是绿的、合在一起变红”。这个仓库的规矩把这条路堵住了大半：每个文件只归一张卡，两张卡改不到同一个文件；入口文件（`Cargo.toml`、`lib.rs`、`mod.rs`、`register()`）冻结；一张卡的测试要用的真实现，开工前就已经合并（`needs_real`），之后没人再改；同时在做的别的卡改的都是这张卡的测试走不到的文件。
- PR 的 CI 本来就不是只测分支：`pull_request` 触发时测的是“PR 合进当时的 main”的结果。缺口只有“这遍 CI 跑完到合并之间”合进来的那几个 PR。
- 剩下的风险：全局性的检查（例如 clippy 的“没用到”类警告、`plan.py write --check` 的生成块）和测试之间抢同一个临时文件或端口。概率低，不是零。

合并之后的兜底：
- `ci.yml` 在 `push` 到 `main` 时也跑（1.1 第 9 项），三个系统照样全跑。连着合了几个时，同一时刻最多一遍在跑、一遍在等，等着的被更新的提交顶掉，只测最新的 main。
- main 红了，跑道全停在原地等它修好，不把失败喂给模型：第 1 步不开工（退出码 1，歇 10 分钟再取）；第 7 步等 main 变绿再合进来重跑，不算一轮；第 9 步等 main 变绿再合。看到红的跑道先让那遍运行重跑一次失败的作业（只对第一次尝试，一遍运行最多重跑一次），一个偶发失败不至于让所有跑道停 90 分钟。
- 修 main 是强模型的事，照故障表第 21 行：找出把它弄红的那个 squash 提交，直接修，不用 `git revert`。
- 主干卡和骨架 PR 改的是已有的文件，不在上面的保证里：照旧先合进最新的 main、等 CI 再绿一遍才合（第 7 节、第 8 节）。

### 5.1 关 issue 的条件 {#issue-close}

GitHub issue 只能按下面的条件关，不能凭“PR 合了就关”或“代码看着好了”关：

1. 修复该 issue 的 PR 必须有**真正的 Cubic 审查**（这一版的 `cubic-dev-ai[bot]` review，`commit_id == head`，不是失败/额度/skipping）。Cubic 没审过的 PR 不能作为关 issue 的证据。
2. 审查里每一条发现都要有线内回复（修了给提交，不修给理由），且有一条非机器人评论确认看过并写明决定。
3. 关 issue 时（PR 正文的 `Fixes #<号>` 链接到合并，或手动 `gh issue close`）附一句证据：修复 PR 号、head sha、Cubic 审查的 requestId/结论、每条发现的处理结果。
4. 没有修复 PR、或修复 PR 没有真实 Cubic 审查的 issue，保持 open，不得关闭；由 owner 明示“不需要修”才可关，并写明理由。
5. 历史遗留（Cubic 激活之前合并且没有真实 Cubic 审查的 PR / 关掉的 issue）：在专门的跟踪 issue 里记录人工审计结论，不补发“已审”声明。

- 第 7 步合进修好的 main 时不用 `gh pr update-branch`，也不 rebase：在本地合 main 再推，不改写已有的提交。`check_tdd.py` 照样成立（它用 `git diff-tree` 看每个提交改了什么，合并提交不列文件，等于不查）；`check_paths.py` 也照样成立（它比的是三个点的 diff，从分叉点算起）；最后反正是 squash。

确认已合并：

```sh
git fetch origin
git log origin/main --format=%s | grep "^\[<id>\]"
```

- 找不到 = `plan.py next --from-git` 认不出这张卡已合并，依赖它的卡永远开不了工。`lane.sh` 退出码 5，人去查 1.1 第 2 项。

清理（第 10 步）：

```sh
cd <基准检出>
git worktree remove --force <工作树>
git branch -D task/<id>
git fetch -q --prune origin
python3 -I tools/plan.py next --from-git --lanes 8
```

- 远端分支由仓库设置 `delete_branch_on_merge` 自动删。没删就 `git push origin --delete task/<id>`。
- “每次合并后重算拓扑”= 按 `origin/main` 的提交标题重新算哪些卡能开工（`plan.py next --from-git`）。`docs/06-topology.md` 里的生成块只由任务卡和冻结清单算出，不看工作树里有哪些文件，所以只在卡或冻结清单变了的时候由 `plan.py write` 重写（它只生成这一处），和合并、和卡加了哪些测试文件都无关，跑道不改它。“文件归属：共 <n> 个文件，冻结 <n> 个，归卡 <n> 个，没人管 <n> 个”那行数字按工作树里现有的文件数，只在 `plan.py check` 的输出里，不进生成块。排工作顺序：`tools/lane.sh` 和 `plan.py waves`、`plan.py next` 现算，不读生成的文件。
- 编译目录 `<跑道目录>/target` 留着给下一张卡用。会话目录留着当证据。

---

## 6 并行 {#parallel}

- 最多 8 条跑道（X7）。每条跑道一个独立目录 `~/lanes/<n>/`：
  - `base/`：基准检出，每次取卡前跟到 `origin/main`；跑道用的 `lane.sh`、`plan.py` 都从这里跑。
  - `<id>/`：正在做的那张卡的工作树。
  - `target/`：编译目录，跨卡复用。
  - `refused.txt`：本跑道拒做过的卡（`lane.sh` 退出码 2）。
- 会话目录跟着卡走：`~/lane-sessions/<id>/<时间>/`。每张卡每次运行一个，互不覆盖。
- 同一时刻一张卡只在一条跑道上：
  - 认领 = 在共用的 `.git` 里建分支 `task/<id>`（第 1 步的 `git worktree add -b`）。两条跑道同时取到同一张卡，第二个建分支会失败，`lane.sh` 退出码 2，那条跑道去取别的。
  - 取卡时把所有开着的 `task/*` PR（含 blocked 的草稿）、所有工作树上的 `task/*` 分支、本跑道的 `refused.txt` 都当“在做”，排除掉。
- 几条跑道的第 9 步各合各的，不排队（第 5 节）。强模型的主干 PR、骨架 PR 合并前自己先合进最新的 main、等 CI 再绿一遍。

跑道循环。存成执行机上的 `~/lane-loop.sh`（不进仓库）。每条跑道一个 tmux 窗口跑 `~/lane-loop.sh <n>`，`n` 取 1 到 8：

```bash
#!/usr/bin/env bash
# 用法：lane-loop.sh <跑道号 1-8>
set -uo pipefail
n=$1
export LANE_DIR=$HOME/lanes/$n
base=$LANE_DIR/base
skip=$LANE_DIR/refused.txt
mkdir -p "$LANE_DIR"; touch "$skip"
[ -d "$base" ] || git -C "$HOME/repo" worktree add --detach "$base" origin/main

pick() {  # 打印一张现在能做、没人在做的卡；没有就什么都不打印
  git -C "$base" fetch -q --prune origin || return 1
  git -C "$base" checkout -q --detach origin/main || return 1
  local busy
  busy=$( { (cd "$base" && gh pr list --state open --limit 500 --json headRefName --jq '.[].headRefName')
            git -C "$base" worktree list --porcelain | sed -n 's|^branch refs/heads/||p'; } |
          sed -n 's|^task/||p'; cat "$skip")
  python3 -I "$base/tools/plan.py" next --from-git --lanes 100 \
    --running "$(sort -u <<<"$busy" | paste -sd, -)" | grep -v -- '-G' | head -n 1
}

while :; do
  set -a; . /etc/openagent-lanes.env; set +a   # 每次取卡前重读，改了这个文件不用重启循环
  id=$(pick || true)
  if [ -z "$id" ]; then sleep 300; continue; fi
  "$base/tools/lane.sh" "$id"
  rc=$?
  if [ "$rc" -eq 2 ]; then echo "$id" >>"$skip"; fi
  if [ "$rc" -eq 1 ]; then sleep 600; fi
done
```

- `lane.sh` 在循环里同步跑完才更新 `base/`，所以不会改到正在跑的脚本。
- 主干卡和 strong 卡每条跑道各拒做一次，之后记在 `refused.txt` 里不再取。把 `LANE_STRONG_PROVIDER`、`LANE_STRONG_MODEL` 写进 `/etc/openagent-lanes.env` 之后，清空各跑道的 `refused.txt`。
- 资源：每条跑道 `CARGO_BUILD_JOBS=2`。8 条跑道每 30 秒查一次 GitHub，估计每小时约 2000 次 API 调用；GitHub 给一个令牌的 REST 限额通常是每小时 5000 次（没核当前文档；`gh pr checks` 走的 GraphQL 另有按点数算的限额）。

---

## 7 升级 {#escalate}

什么情况交给强模型：

| 情况 | 怎么发现的 | 在第几步 |
|---|---|---|
| 卡里有歧义：说不清、互相矛盾、照写编不过 | 模型写了 `<会话目录>/blocked.md` | 3、5、7、8 |
| 要改测试：红提交之后发现测试写错；Cubic 说测试错；绿不改测试过不了 | 模型写了 `blocked.md`（提示里要它这样做）；或轮数用完 | 5、7、8 |
| 要碰冻结文件或别的卡的文件 | 脚本撤销越界改动并喂回；模型写了 `blocked.md`，或轮数用完 | 3、5、7、8 |
| 红做了 3 次不对 | 判据（3.1 第 3 步） | 3 |
| 3 轮修不好：绿、CI、Cubic | 判据（3.1 第 5、7、8 步） | 5、7、8 |
| 集成卡的测试不过（别的卡有 bug） | 模型写了 `blocked.md`，或红的判据没过 | 3 |
| 出卡失败（`!! 缺`、`plan.py check` 没过） | 第 2 步的判据 | 2 |
| 第 9 步和 main 有冲突，从第 1 步重做 2 次还合不进去 | 第 9 步 | 9 |
| 测试撞上本卡 `owns`、`tests` 以外的 `todo!()`（归属卡还没合并：多半是 `needs_real` 漏写；已合并：那张卡留了桩） | 判据（3.1 第 3、5 步） | 3、5、7、8 |
| main 的 CI 红了 90 分钟还没修好 | 判据（3.1 第 7、9 步；第 1 步不标 blocked，只是不开工） | 7、9 |
| 某一步超时或出错 | 主流程看到退出码 124、137 或别的非预期退出码 | 任意 |

怎么交：草稿 PR 加 `blocked` 标签（`lane.sh` 的 `block`）：
1. 没提交过任何东西（第 2、3 步就停了）：先做一个空提交 `git commit --allow-empty -m "[<id>] blocked: <原因>"`，好开 PR。
2. 推送分支（3.1 的推送写法）。
3. 已有 PR：`gh pr ready <PR 号> --undo`（转成草稿）；`gh pr edit <PR 号> --add-label blocked`；`gh pr comment <PR 号> --body-file <会话目录>/blocked-body.md`。
4. 没有 PR：`gh pr create --draft --label blocked --base main --head task/<id> --title "[<id>] <title>" --body-file <会话目录>/blocked-body.md`。
5. 工作树留着不删；没提交的改动另存成 `<会话目录>/wip.diff`。

正文（`blocked-body.md`）的格式：

````text
## 卡在哪

<一句话原因>

## 停在第几步

第 <n> 步

## 证据

- 执行机：<主机名>
- 会话目录：<会话目录>（每步的输出、pi 的会话、没提交的改动 wip.diff 都在这里）
- <附的日志文件名> 的末尾 80 行：

```text
<日志末尾 80 行>
```

## blocked.md（模型写的；没有就是空）

<blocked.md 的全文>
````

谁接、怎么接（强模型或 owner）：

```sh
gh pr list --label blocked --json number,title,headRefName
```

按原因选一种：

| 原因 | 做法 |
|---|---|
| 卡或 spec 写错了 | 强模型开一个主干 PR 改 `docs/tasks/*.json` 或 `docs/04-spec/`（这些文件冻结，只有主干 PR 能改）。合并后关掉 blocked 的 PR：`gh pr close <PR 号> --delete-branch`；删掉跑道上的工作树和本地分支（第 5 节清理命令）。这张卡会被重新取到 |
| 实现能修好 | 强模型在原来的工作树里只改 `owns` 的文件，提交 `[<id>] fix: <说明>`，推送。然后 `gh pr edit <PR 号> --remove-label blocked`；`gh pr ready <PR 号>`；`LANE_DIR=<原跑道目录> LANE_FROM_STEP=7 <基准检出>/tools/lane.sh <id>`（接着等 CI、读 Cubic、合并、清理） |
| 测试要改 | 两次提交要重做，否则 CI 的 `check_tdd.py` 不过（之后的提交不许动测试）。命令见下 |
| Cubic 误报 | 在 PR 里回一条说明，把那条评论标成已解决；`gh pr edit <PR 号> --remove-label blocked`；`gh pr ready <PR 号>`；`LANE_DIR=<原跑道目录> LANE_FROM_STEP=9 <基准检出>/tools/lane.sh <id>` |
| 集成卡发现别的卡有 bug | 强模型另开一张修复卡：写成 `trunk: true`（出 bug 的文件已经归原来的卡，普通卡不能再认领它），走主干 PR。修好合并后，关掉集成卡的 blocked PR，删工作树和分支，集成卡会被重新取到 |

测试要改时重做两次提交（在原来的工作树里）：

```sh
git fetch origin
git rebase origin/main
# 在工作树里改好测试和实现，然后把两次提交重做一遍：
git reset --mixed origin/main
git stash push -- <owns 里的文件>
git add -- <tests 里的文件>
git commit -m "[<id>] test: <title>"
<red_cmd>
git stash pop
git add -- <owns 里的文件>
git commit -m "[<id>] impl: <title>"
<green_cmd>
git push --force-with-lease origin task/<id>
```

- `<red_cmd>` 必须失败、`<green_cmd>` 必须通过。卡里的 `cases` 也错了的话，先走“卡或 spec 写错了”那一行。

原来的工作树不在了，先重建再接着跑：

```sh
git -C <基准检出> fetch origin
git -C <基准检出> worktree add -B task/<id> <原跑道目录>/<id> origin/task/<id>
```

---

## 8 每个 phase 开头的骨架 PR {#skeleton}

- 骨架卡（领域 G：`P0-G01` 到 `P0-G06`、`P2-G01`、`P3-G01`）由强模型做，串行，不走 `lane.sh`（X21）。
- 骨架卡不查两次提交、不查文件归属；可以改冻结文件（`Cargo.toml`、`Cargo.lock`、`lib.rs`、`mod.rs`、`register()`、CI 配置）。
- Phase 0 的六个 PR 按 `after` 一个接一个合并；它们就是 Phase 1 的骨架。Phase 2 的骨架是 `P2-G01`，Phase 3 的是 `P3-G01`。
- 骨架合并之前，`plan.py next` 不会给出这个 phase 的任何卡（非骨架卡依赖本 phase 的全部骨架卡）。

### 8.1 Phase 0：从交付的目录切六个 PR {#phase0-slice}

- 交付目录 = 拿到手的这份仓库目录，是 Phase 0 六个 PR 全部合并之后的样子。它不是 git 仓库。下文用环境变量 `OA_BUNDLE` 指它。
- Phase 0 的 PR 不新写带逻辑的代码：`slice` 拷出来的就是全部。Phase 0 的卡没有要补写的东西，六个 PR 的每个文件交付目录里都已经有了。
- `slice` 做三件事：
  1. 把交付目录里匹配这张卡 `creates` 的文件，按相同的相对路径拷进工作树。已有的覆盖；可执行位照交付目录拷。
  2. 对工作树根 `Cargo.toml` 的 `[workspace] members` 里每个包：有 `[[bin]]` 或交付目录里有 `src/main.rs` 的，入口是 `src/main.rs`，否则是 `src/lib.rs`。工作树里没有入口文件就写占位：一行 `//! 占位：真内容由后面的骨架 PR 换上。`，`main.rs` 再加一行 `fn main() {}`。已有的不动。
  3. 同一批包的 `Cargo.toml` 里声明了 `[[test]]`（写了 `name`、没写 `path`）而工作树里没有 `tests/<name>.rs` 的，也写占位：就是上面那一行 `//! 占位：真内容由后面的骨架 PR 换上。`。已有的不动。`[[bench]]`、`[[example]]` 不管。
- 所以 P0-G01 里四个包只有 `Cargo.toml` 和占位的入口文件，外加两个测试占位：`crates/agent-runtime/tests/testkit_selfcheck.rs`、`crates/agent-std/tests/fake_server_selfcheck.rs`（两个清单在 P0-G01 就声明了这两个 `[[test]]`，没有文件 cargo 读清单就报错）。P0-G01 的 `slice` 一共写 6 个占位：4 个入口、2 个测试。P0-G02 到 P0-G04 把占位换成真内容：两个测试占位分别由 P0-G03、P0-G04 拷进来的真文件盖掉。后面的 `slice` 不会盖掉前面 PR 已经定稿的文件（每个文件只属于一张卡），只会把占位换成真内容。
- 因为这两个测试文件从 P0-G01 起就在（占位），`ci.yml` 里用“文件存在才跑”挡着的 `testkit_selfcheck`、`fake_server_selfcheck` 两步从 P0-G01 起就跑：对着占位空跑，0 个测试，通过。真的测试分别从 P0-G03、P0-G04 起跑（`docs/04-spec/16-ci-and-gates.md` 1.3）。
- 任务卡（`docs/tasks/*.json`、`docs/tasks/frozen.json`）、读它们的脚本（`tools/plan.py`、`tools/check_paths.py`、`tools/check_tdd.py`、`tools/lane.sh`）和 `plan.py write` 生成的 `docs/06-topology.md`（只生成里面的生成块）都在 P0-G05 进来。所以 `slice` 和 `card` 一直用 `$OA_BUNDLE/tools/plan.py`，卡从交付目录读。`plan.py check`、`plan.py write --check`、`check_paths.py`、`check_tdd.py` 在 CI 上从 P0-G05 起跑。P0-G05 合并时 P0-G06 的五个文件还没进来，这两条照样要是 0：生成块只由任务卡和冻结清单算出，不看工作树里有哪些文件；“文件归属：共 <n> 个文件，冻结 <n> 个，归卡 <n> 个，没人管 <n> 个”那行数字按工作树里现有的文件算，只在 `plan.py check` 的输出里，不进生成块（中间树上这两条的结果记在 `docs/06-topology.md` 4.1）。
- 不是骨架卡、`creates` 一个文件也没匹配上、交付目录里没有任务卡、交付目录过不了 `plan.py check`：`slice` 都退出码 1，不写任何文件。

现在的做法：在 owner 的 Mac 上做（`docs/02-architecture.md` 第 19 节 N141）。下面的准备和每个 PR 的命令照做，差别只有这几条：
- 谁做、用什么：强模型的会话（例如 Claude Code）在 owner 的 Mac 上做，用 owner 自己的 `gh` 登录和 git 身份。执行机（1.3）到 Phase 1 跑道开工前才要；1.3 的一次性设置（改全局 git 身份、建跑道）不跑。以后改在执行机上做，就照下面原文。
- 开工前（一次）：
  1. 问 owner 要仓库的 `<owner>/<仓库>`，再问 1.2 第 1、2 步做完没有。Billing 只有 owner 能做；第 2、10 项的命令这个会话可以代跑。
  2. 交付目录拷一份快照，Phase 0 期间不改：`rsync -a <交付目录>/ ~/oa-bundle/`，`export OA_BUNDLE=$HOME/oa-bundle`。会话在这份快照里开（里面有 `CLAUDE.md`）。CI 上的修改只进 PR，不回写快照。准备第 1 步拷到别的机器那行不做。
  3. 检出是 `~/openagent`，下文的 `~/repo` 都换成它；不在就 `gh repo clone <owner>/<仓库> ~/openagent`。`git -C ~/openagent ls-remote origin main` 没有输出，就停下等 owner 做 1.2 第 1 步。
  4. `gh auth status` 的 Token scopes 里没有 `workflow`：停下，请 owner 跑 `gh auth refresh -h github.com -s workflow`（要在浏览器里确认）。`git push` 推不上去：请 owner 跑一次 `gh auth setup-git`。
- Mac 不跑 cargo（X8）：每个 PR 命令块里的 `<卡的 green_cmd>`、`sh tools/check_rails.sh`（它调 `cargo tree`）、`cargo fmt`、`cargo clippy`、`cargo test` 这五行不跑，由 PR 的 CI 验（`fmt`、`rails`、`clippy` 作业和三个系统的 `test` 作业；卡的 `green_cmd` 里的测试都在 `test` 里跑）。其余各行照跑，退出码的要求照命令块下面的说明（`diff -rq` 那行只看输出）。
- PR 正文另写一句：这个 PR 在 owner 的 Mac 上切，本机没跑 cargo，编译、格式、clippy、测试以 CI 为准。
- CI 红了不在本机复现，照日志改：
  - `fmt` 红：照日志里的差异手改。
  - `deny` 报了新漏洞：在 `deny.toml` 的 `ignore` 里加一条带理由的，PR 正文交代。
  - 要换某个依赖的版本：这个包在根 `Cargo.toml` 里钉了 `=` 的，先改那一行；再手改 `Cargo.lock` 里那一项的 `version` 和 `checksum`（`checksum` 取 crates.io 稀疏索引里那一版的 `cksum`），由 CI 验（`--locked` 和下载时的校验和）。新版本的依赖清单和锁文件里那一项的不一样（看稀疏索引里那一版的 `deps`），就不手改：照第 7 节开标 `blocked` 的草稿 PR，等 owner 定。
- 这个会话可以做的：在 `~/openagent` 里建工作树、提交、推 `task/P0-G0<k>` 分支、开 PR、`gh pr merge --squash`；P0-G05 把 `.github/CODEOWNERS` 里的 `OWNER_GITHUB_USERNAME` 换成 owner 的用户名（`gh api user --jq .login`），P0-G06 把 `install/README.md` 里的 `OWNER/REPO` 换成仓库名，都在 PR 正文交代；过门 G0 时 `gh workflow run release.yml`、推 tag `v0.0.1`，以及 `docs/04-spec/16-ci-and-gates.md#g0` 表下那条说明里的修复 PR、删发布页、删旧 tag、重打。
- 要停下等 owner 的：P0-G01 合并之后（owner 做 1.2 第 5 步，设分支保护和必过检查）；照第 7 节开标 `blocked` 的草稿 PR 时。除了 CI 和门 G0 的发布构建，别的花钱的事一律先问 owner。
- 中途断了：从断的那一步往下做。本地分支在：`git -C ~/openagent worktree add ~/skeleton/$id task/$id`（不带 `-b`；工作树目录没了、登记还在，先 `git -C ~/openagent worktree prune`），工作树已经在就直接进去。只剩远端分支：把每个 PR 命令块第 3 行（`worktree add` 那行）末尾的 `origin/main` 换成 `origin/task/$id`。分支上已经有提交的，不再跑 `slice`：它会用快照里的文件盖掉已提交的修复。
- 长时间跑别让 Mac 睡：owner 在另一个终端窗口开着 `caffeinate -i`，不合盖。

准备（一次）：
1. 把交付目录传到做 PR 的那台机器上（下面的命令都在那台机器上跑，`~/repo` 是 1.3 克隆的检出）。用 `rsync -a`：它保留可执行位。
2. 在那台机器上设 `OA_BUNDLE`，之后每个 shell 都要有它。
3. 在空目录里把六张卡切一遍，和交付目录比。判据：六次 `slice` 退出码都是 0，`diff -rq` 没有输出。有 `Only in <交付目录>` = 这个文件没被拷过去（`plan.py check` 查每个文件都被一张卡的 `creates` 盖住，含 `.github/`、`.cursor/` 下的；交付目录过不了 check，`slice` 不会开始拷）。有 `Only in <临时目录>` = 多出来的占位：占位规则对这个包判错了。有输出就停下，查清改好再开 P0-G01。

```sh
rsync -a <交付目录>/ <用户>@<主机>:oa-bundle/
# 下面在那台机器上
export OA_BUNDLE=$HOME/oa-bundle
d=$(mktemp -d)
for id in P0-G01 P0-G02 P0-G03 P0-G04 P0-G05 P0-G06; do
  python3 -I "$OA_BUNDLE/tools/plan.py" slice $id --bundle "$OA_BUNDLE" --root "$d" || break
done
diff -rq -x .git -x target -x .DS_Store -x __pycache__ "$OA_BUNDLE" "$d"
rm -rf "$d"
```

每个 PR（`P0-G01` 到 `P0-G06` 按顺序，前一个合并了才开下一个；`<标题>` 是卡的 title）：

```sh
id=P0-G01   # 依次换成 P0-G02、P0-G03、P0-G04、P0-G05、P0-G06
git -C ~/repo fetch origin
git -C ~/repo worktree add -b task/$id ~/skeleton/$id origin/main
cd ~/skeleton/$id
python3 -I "$OA_BUNDLE/tools/plan.py" card $id --root "$OA_BUNDLE" > ~/skeleton/$id.card.md
python3 -I "$OA_BUNDLE/tools/plan.py" slice $id --bundle "$OA_BUNDLE" --root .
<卡的 green_cmd>
[ ! -f tools/plan.py ] || python3 -I tools/plan.py check
[ ! -f tools/plan.py ] || python3 -I tools/plan.py write --check
[ ! -f tools/spec_include.py ] || python3 -I tools/spec_include.py --check
[ ! -f tools/check_elision.py ] || python3 -I tools/check_elision.py
[ ! -f tools/check_rails.sh ] || sh tools/check_rails.sh
cargo fmt --all -- --check
cargo clippy --workspace --all-targets --locked -- -D warnings
cargo test --workspace --locked
diff -rq -x .git -x target -x .DS_Store -x __pycache__ "$OA_BUNDLE" . | grep -vF "Only in $OA_BUNDLE"
git add -A
git commit -m "[$id] <标题>"
[ ! -f tools/check_paths.py ] || python3 -I tools/check_paths.py --task $id --base origin/main
[ ! -f tools/check_tdd.py ] || python3 -I tools/check_tdd.py --task $id --base origin/main
git push -u origin task/$id
gh pr create --base main --head task/$id --title "[$id] <标题>" --body-file <正文文件>
gh pr checks <PR 号> --required --watch --interval 30
gh pr merge <PR 号> --squash --match-head-commit <HEAD 的 sha>
git fetch origin
git log origin/main --format=%s | grep "^\[$id\]"
cd ~
git -C ~/repo worktree remove ~/skeleton/$id
git -C ~/repo branch -D task/$id
```

- `<卡的 green_cmd>`：照 `~/skeleton/<id>.card.md` 里“绿”那一行原样跑。
- `[ ! -f <脚本> ] ||`：脚本还没进工作树（属于后面的 PR）就跳过这一行。已经进来的，退出码必须是 0。`plan.py`、`check_paths.py`、`check_tdd.py` 那四行到 P0-G05 才跑。
- `diff -rq` 那一行列出工作树里和交付目录不一样的文件（只在交付目录里、属于后面 PR 的文件不列）。这一行只看输出、不看退出码：没有输出就是干净，这时退出码是 1。`slice` 报的占位本来就不一样。除此之外列出的每个文件都要在 PR 正文里交代。
- PR 正文写三样：这个 PR 由 `slice` 从交付目录切出来、不新写带逻辑的代码；`slice` 的输出原文；和交付目录不一样的文件，每个一行（哪个文件、为什么改），没有就写“没有”。前面 PR 正文已经交代过的文件，写“见 PR #<号>”就行。
- P0-G01 还没有分支保护和必过检查（1.2）：等 CI 用 `gh pr checks <PR 号> --watch --interval 30`（不加 `--required`）；合并用 `gh pr merge <PR 号> --squash`；合并后先做 1.2 的第 5 步，再开 P0-G02。
- P0-G02 起照上面那行合并；合之前分支不是最新的 main 就先 `git merge --no-edit origin/main`、推送、等 CI 再绿一遍（骨架 PR 改的是已有的文件，不走乐观合并，第 5 节）。

CI 红了：
1. CI 上第一次运行的东西失败了（测试第一次运行、Linux 和 Windows 上的编译、`clippy`、`cargo deny`），就在这个 PR 里修。取失败日志用第 4 节的命令。
2. 修的时候可以改冻结文件。改了被 spec 引用的源码，分两种：
   - 冻结文件：重跑 `python3 -I tools/spec_include.py`（等它在主干上之后），spec 里那段代码块跟着刷新。
   - 归卡文件（某张卡 `owns` 里的桩）：spec 里那段代码块是骨架那一刻的桩，重写原样留着它，`--check` 也不比它。要换成改过的桩：先把 spec 里那段旧代码块删掉、留着 include 指令，再跑不带参数的那条。`docs/tasks/` 进来之前（P0-G05 之前）没有归卡文件，一律照冻结文件那样重跑。
3. 修完重跑上面从 `<卡的 green_cmd>` 到 `diff -rq` 的那几行；然后 `git add -A`、`git commit -m "[$id] fix: <说明>"`、`check_paths.py` 和 `check_tdd.py` 那两行、`git push`，再等 CI。
4. 改过的文件补进 PR 正文：`gh pr edit <PR 号> --body-file <正文文件>`。
5. 本 PR 切进来的 spec 引用了前面 PR 改过的文件，`spec_include.py --check` 会红（spec 里还是交付目录那份代码）：跑一次不带参数的 `python3 -I tools/spec_include.py`，再 `--check`，在本 PR 正文交代。
6. P0-G05 起的 `model` 作业红了：先看作业日志里以“语料：”开头那一行写的停因。是 `time cap` 或 `memory cap`，是 runner 比本机慢、语料没收全：`gh run rerun <运行号> --failed` 重跑一次；还是这个停因，就照第 7 节开标 `blocked` 的草稿 PR，写明停因和耗时，等 owner 定。不改生成器的上限，不在本机重新生成再提交（作业报错里叫你重新生成再提交，指的是停因为 `state cap` 的情况）；只有停因是 `state cap` 时，才是生成的结果真的和仓库里的不一样，照 `model/README.md` 查。

六个都合并之后，核对主干和交付目录：

```sh
git -C ~/repo fetch origin
git -C ~/repo worktree add --detach ~/skeleton/p0-check origin/main
diff -rq -x .git -x target -x .DS_Store -x __pycache__ "$OA_BUNDLE" ~/skeleton/p0-check
git -C ~/repo worktree remove ~/skeleton/p0-check
```

判据：
- 主干的检出和 `$OA_BUNDLE` 逐文件相同，除了 CI 修过的文件和 owner 填的占位（`docs/00-assumptions.md` 2.11、2.12）。
- `diff -rq` 列出的每个文件，都在某个 Phase 0 PR 的正文里有交代。没交代的：查清是哪个 PR 改的，在那个 PR 下补一条评论交代。
- 然后过门 G0：`git -C ~/repo worktree add --detach ~/skeleton/g0 origin/main`，在里面照 `docs/04-spec/16-ci-and-gates.md#g0` 的 11 条逐条核；第 4、5 条（手动发布构建、推 tag `v0.0.1`）就在这一步做；核完 `git -C ~/repo worktree remove ~/skeleton/g0`。

### 8.2 通用做法 {#skeleton-howto}

这一节管 `P2-G01`、`P3-G01`，在执行机上做。Phase 0 的六个 PR 照 8.1（在 owner 的 Mac 上做时不跑 cargo）。

做法（`P2-G01` 为例；`<标题>` 是卡的 title）：

```sh
git -C ~/repo fetch origin
git -C ~/repo worktree add -b task/P2-G01 ~/skeleton/P2-G01 origin/main
cd ~/skeleton/P2-G01
python3 -I tools/plan.py card P2-G01 > ~/skeleton/P2-G01.card.md
# 照卡的 creates 和 notes 建文件、写桩（非内核的桩用 todo!()）、模块声明、register() 条目、测试资产
python3 -I tools/plan.py check
python3 -I tools/plan.py write
python3 -I tools/spec_include.py
python3 -I tools/check_elision.py
sh tools/check_rails.sh
cargo fmt --all -- --check
cargo clippy --workspace --all-targets --locked -- -D warnings
cargo test --workspace --locked
git add -A
git commit -m "[P2-G01] <标题>"
git push -u origin task/P2-G01
gh pr create --base main --head task/P2-G01 --title "[P2-G01] <标题>" --body-file <正文文件>
```

判据：
- 上面每条命令退出码 0。`plan.py check` 没有“没人管”“不知道哪个 PR 建的”“两个 PR 都说自己建”这几类报错。
- `cargo test --workspace` 全绿：主干上不留红的测试，规则的测试入口文件由各自的任务卡在红提交里加。
- CI 全绿（第 4 节命令），Cubic 的评论由强模型自己看、自己改。
- 骨架 PR 加了 `tests/data/` 下的数据时，要 owner 批准（CODEOWNERS）。
- 合并：先合进最新的 main、推送、等 CI 再绿一遍（骨架 PR 不走乐观合并，第 5 节），再 `gh pr merge <PR 号> --squash --match-head-commit <sha>`。确认标题（第 5 节）。之后跑道循环自动开始取这个 phase 的卡。

---

## 9 故障表 {#faults}

| # | 现象 | 原因 | 处理 |
|---|---|---|---|
| 1 | 第 1 步退出码 2：`a branch named 'task/<id>' already exists` 或目录已存在 | 别的跑道在做这张卡；或者上次崩了留下残余 | `git -C ~/repo worktree list` 看是谁的。是残余：`git -C ~/repo worktree remove --force <目录>`；`git -C ~/repo branch -D task/<id>`；再从那条跑道的 `refused.txt` 里删掉这个 id |
| 2 | 第 2 步 blocked：卡里有 `!! 缺` | 卡的 `read` 指向不存在的锚点，或 `owns` 的桩文件不存在 | 强模型开主干 PR 改卡或 spec（第 7 节） |
| 3 | 跑道一直取不到卡，tmux 窗口里是 `plan.py check 没通过，先修好：`（`plan.py next` 退出码 1）；或者第 2 步因为同样的原因 blocked | main 上的卡互相矛盾 | 所有跑道都会停在这里。强模型马上开主干 PR 修 `docs/tasks/*.json` |
| 4 | pi 的 `.err` 里是 401、402 | key 不对、过期，或余额不足（DeepSeek 的 402 = 余额不足） | 换 key 或充值，改 `/etc/openagent-lanes.env`；重跑这张卡 |
| 5 | pi 的 `.err` 里是 429 | 超了 DeepSeek 账户级的并发上限 | 少开几条跑道；或者等一会儿重跑 |
| 6 | 第 3 步反复“这条通过了，测试没有测到桩” | 测试没碰到被测的函数，或断言太松 | 重试时模型会看到原因；3 次不行就 blocked，强模型看卡的 `cases` 写得够不够死 |
| 7 | 第 3 步“cargo test --no-run 没编过” | 测试用了非公开的接口，或名字写错 | 重试；反复如此说明卡的契约没给全公开接口，blocked |
| 8 | 检查日志里“你改了不许改的文件，脚本已经撤销” | 模型改了源码、`Cargo.lock` 或别的卡的文件 | 脚本已撤销并喂回。总是同一个文件：卡的 `owns` 漏了它，强模型改卡 |
| 9 | 第 5 步 clippy 或 fmt 报的是 `owns` 以外的文件 | main 本身不干净（别的 PR 绕过了 CI） | 所有跑道都会撞上。停跑道，强模型开主干 PR 修 main |
| 10 | 第 5 步“新增 N 行，超过上限” | 卡切得太大，或模型写得啰嗦 | 3 轮不行就 blocked，强模型把卡拆开 |
| 11 | 第 7 步一直等不到检查（输出一直为空），90 分钟后 blocked | 分支保护没设必过检查；workflow 没在 `pull_request` 上触发 | 查 1.1 第 4、9 项 |
| 12 | 第 7 步红的是 `check_paths.py` 或 `check_tdd.py` | 有人往分支上多推了提交；或者 Cubic 的 Autofix 往分支推了提交 | 查 `git log origin/main..HEAD`；关掉 Autofix（1.1 第 11 项）；按第 7 节“测试要改”的命令重做两次提交 |
| 13 | 第 7 步同一个检查时红时绿（不稳的测试） | 测试依赖时间或顺序 | `lane.sh` 不自动重跑，重跑到绿也不算数。模型在 `owns` 里修不好就写 `blocked.md` 或用完轮数，标 blocked。强模型修掉不稳的测试（要改测试，走第 7 节“测试要改”那一行） |
| 14 | 第 8 步等不到 Cubic | 仓库没装 Cubic App；免费额度 20 次/月用完；PR 太大被跳过 | 看 Cubic 控制台/额度；处理完 `LANE_FROM_STEP=8` 接着跑 |
| 15 | 第 8 步模型认为 Cubic 的评论不对，写了 `blocked.md` | Cubic 误报 | 第 7 节“Cubic 误报”那一行 |
| 16 | `lane.sh` 退出码 5 | squash 标题不是 PR 标题 | 改 1.1 第 2 项。已经合并的那张：在取卡命令里加 `--merged <id>`，直到 main 上有一个以 `[<id>]` 开头的提交 |
| 17 | 编译报磁盘满 | 8 个编译目录越积越大 | 停那条跑道，删 `~/lanes/<n>/target` |
| 18 | 编译被杀（退出码 137、日志里有 `signal: 9`） | 内存不够 | 降 `CARGO_BUILD_JOBS` 或少开几条跑道 |
| 19 | `git push` 被拒（stale info） | 远端分支在租约之后被别人推过 | 不要强推覆盖。人看是谁推的；确认可以覆盖再 `LANE_FROM_STEP=6` 接着跑 |
| 20 | `gh` 报 401 或 403 rate limit | 令牌过期；轮询太勤 | 换令牌；把 `LANE_POLL` 调大 |
| 21 | main 上的 CI 红了（跑道第 1 步不开工、第 7 或第 9 步在等，或者第 7、9 步 blocked：“main 的 CI 红了 5400 秒还没修好”） | 乐观合并漏过去的：两张卡各自是绿的、合在一起变红（第 5 节）；或者测试不稳（跑道已经让那遍运行重跑过一次失败的作业，重跑也红才会一直等） | 看 main 上红的那遍（`gh run list --workflow ci.yml --branch main --event push`；`attempt` 是 2 的说明已经重跑过）。按提交往回找把它弄红的那张卡（一张卡一个 squash 提交，`git log origin/main --format='%h %s'`）。由强模型直接修（开一个主干卡那样的 PR，照主干卡的做法合），不用 `git revert`：被撤回的卡标题还留在 main 上，`plan.py next --from-git` 会当它做完了，依赖它的卡照样开工。是不稳的测试：照第 13 行修测试。在等的跑道自己会接着跑；已经 blocked 的：第 7 步的在它的工作树里 `git fetch -q origin main && git merge --no-edit origin/main && git push -q origin HEAD:task/<id>`，再 `LANE_FROM_STEP=7` 接着跑；第 9 步的直接 `LANE_FROM_STEP=9` |
| 22 | 第 3、5、7、8 步 blocked：“测试撞上了本卡 owns 以外的 todo!()” | 原因里写了那张卡合没合并。还没合并：本卡的 `needs_real` 漏写了那个文件。已合并：那张卡交出时留了桩（交卡时第 5 步会查，漏过来多半是主干卡或骨架 PR 留的）。也可能是测试、实现调了卡没要求的东西 | 还没合并：把文件补进这张卡的 `needs_real`（改卡走强模型的 PR），关掉这个草稿 PR、删远端分支，等那张卡合并后重新开工。已合并：强模型照主干卡的做法补上那个桩，再 `LANE_FROM_STEP` 从标 blocked 的那一步接着跑。测试或实现调错了：照第 7 节“测试要改”或喂回模型 |

---

## 10 没核实的东西 {#unverified}

| 项 | 现状 | 依据 | 怎么核 |
|---|---|---|---|
| pi 的开关 | 3.3 表里每个开关都对过 0.85.1（本机 `--help`、安装包文档和源码）和 1.9.0（上游 tag `v1.9.0` 的文档）。没有真跑过一次 pi 会话 | 3.3 的核对来源 | 执行机装好后用一张内核卡试跑（`docs/02-architecture.md` 文末给 owner 的问题 3） |
| `--session-id` 加 `--session-dir`：同名再跑是不是接着同一个会话 | 两个版本的文档都这么写，没实跑 | `pi --help`；1.9.0 `cli.md` | 试跑时看 `<会话目录>/pi` 下是不是只有一个 `red` 会话文件 |
| `@<绝对路径>` 附件 | 文档说按当前目录解析，绝对路径没实跑 | 1.9.0 `cli.md` | 试跑 |
| pi 的退出码 | 0.85.1 文档没写；1.9.0 说 JSON 模式下回答失败不会让退出码非 0。所以不作判据 | 1.9.0 `cli-integration.md` | 不需要核 |
| DeepSeek 的模型 id | pi 两个版本的内置目录里都有 `deepseek-v4-pro`；本机 0.85.1 把它定为 DeepSeek 的默认模型。DeepSeek 定价页列着 `deepseek-v4-pro`：这一条来自项目里另一份调研，我没有亲自打开那一页 | 本机安装包的 `pi-ai/dist/providers/data/deepseek.json` 和 `dist/core/model-resolver.js`；上游 `deepseek.ts`；`api-docs.deepseek.com/quick_start/pricing` | 试跑 |
| `PI_TELEMETRY=0` 在 1.9.0 是否还有效 | 1.9.0 的环境变量文档没列；`PI_OFFLINE=1` 两个版本都有 | 两个版本的 `environment-variables.md` | 不影响流程 |
| `gh pr checks --required --json name,bucket` | 官方手册有这些开关和字段；一期在真仓库上一直用它；需要的 gh 最低版本没查 | `cli.github.com/manual/gh_pr_checks` | 不需要再核；换旧版 gh 时先看 |
| `gh run list --commit`、`gh run view --log-failed` | 官方手册有；`lane.sh` 在真仓库上一直用 | gh 手册 | 不需要再核 |
| 分支保护在哪些仓库里有 | 已核实（GitHub 文档的原文），结论是 1.1 开头那张表；留在这里只为指出处 | `docs/00-assumptions.md` 6.10 | 不需要核 |
| 合并整条路（第 5 节）和 `lane.sh` 本身 | 已定：已跑过，合了 200 个 PR。`gh pr merge` 的 `--squash`、`--match-head-commit` 对着 gh 的源码核过。第 1、3、5、7、8、9 步的主要分支（main 红时不开工、等 main 变绿、重跑一次失败的作业、合并失败重试、冲突、合并了但命令报错、别的卡的桩、自己留的桩；旧的 Cubic 结果、重跑后的新一次尝试、一直不出结果、必过检查缺一项、认不出的场景名；第 8 步只有无行内评论、重跑后等新一次尝试这一路）由 CI 的 `plan` 作业跑 `bash tools/lane_sim/run.sh` 覆盖（`tools/selftest.sh` 调它；本地裸仓库加假的 `gh`、`pi`、`cargo`），24 个场景全过；故意改坏 `lane.sh` 的三处，对应场景都报 FAIL。shellcheck 只剩中文引号和单引号里的 `$` 两类提示，都是有意的 | `raw.githubusercontent.com/cli/cli/trunk/pkg/cmd/pr/merge/merge.go` | 执行机装好后先用一张 S 号的 cheap 卡试跑，第一张卡合并时看 |
| `gh run list --status completed --event push`、`gh pr view --json mergeable` | 官方手册有这些开关和字段；`mergeable` 刚推完时是 `UNKNOWN`，过一会儿才算出来（所以失败后先等 30 秒再查）；`lane.sh` 在真仓库上一直用 | gh 手册（`gh run list`、`gh pr view`） | 不需要再核 |
| `todo!()` 的 panic 信息格式和路径 | Rust 1.73 起是两行：`thread '<名字>' panicked at <文件>:<行>:<列>:`，下一行是 `not yet implemented`；工作区里的包，路径是相对工作区根的（cargo 在工作区根调 rustc）。`lane.sh` 也认绝对路径（去掉工作树前缀）。用一份手造的日志试过解析，没在真测试输出上跑过 | Rust 标准库 `todo!` 的文档 | 第一张撞上的卡 |
| Cubic 的检查项名 `Cubic` | 只来自 Cubic 文档；评审时在公开的样例 PR 上没读到检查项 | `cursor.com/docs/bugbot.md`（现在跳转到 `docs.grok.com/build/agents-window/bugbot.md`，页面品牌写的是 Grok Build） | 第一张卡的 PR 上跑第 4 节的命令 |
| Cubic 的审查 `commit_id` 等于它看的那一版、行内评论的 `original_commit_id` 等于那一版 | 字段是 GitHub 的标准字段；Cubic 这样填是推断 | 评审时读过的公开样例 PR 只核了评论人和正文格式 | 第一张卡的 PR 上跑第 4 节的命令 |
| Cubic 的增量审查会不会对没修好的旧问题再评一次 | 文档有 `review.incremental`，没说旧问题怎么处理；也没说修好后会不会自动标成已解决 | Cubic 文档 | 试跑时故意不修一条，看下一版有没有再评 |
| 机器账号开的 PR 算不算“机器人作者的 PR”（Cubic 对这类 PR 有每团队的次数上限，数字没写） | 没核 | Cubic 文档 | 看 Cursor 控制台的用量 |
| Cubic 的价格、PR 大小上限的数字 | 文档没写数字 | Cubic 文档 | owner 看 Cursor 的定价页 |
| “需要 Code Owners 批准”在批准数为 0 时的行为 | 没核 | 无 | owner 建分支保护时试一个改了 `tests/data/` 的 PR |
| 机器账号细粒度令牌的权限够不够（加标签、合并、推工作流文件、重跑失败的作业） | 没核 | 无 | 第一张卡跑完看有没有 403。重跑失败的作业看不到 403（`lane.sh` 不留它的输出）：main 第一次红时看那遍运行有没有第 2 次尝试（`attempt` 是 2）；跑道日志里同一个运行号反复出现“重跑一次失败的作业”，就是没重跑成 |
| `gh pr ready --undo`（把 PR 转回草稿） | 手册写“要看账户的套餐支不支持”；不支持时 `lane.sh` 忽略这一步的失败，只加 `blocked` 标签 | `cli.github.com/manual/gh_pr_ready` | 第一次标 blocked 时看 |
| 执行机的规模 | 估计，没实测 | 无 | 先开 2 条跑道看内存和磁盘 |
| `tools/plan.py slice`（8.1） | 只在本机用假目录自测过：一个根 `Cargo.toml`、两个包、一个任务文件、三张骨架卡；三次切完和假目录逐字节相同，三种报错都退出码 1。六个 PR 的真切法也在本机模拟过（2026-12-13）：空目录里依次切六张卡，切完和交付目录 `diff -r` 没有差异；前五棵中间树各编过（只编译），都是 0 个错误、0 条警告（`docs/06-topology.md` 4.1）。中间树上没运行过测试；CI 上没跑过 | 本机 | 开 P0-G01 之前再跑一遍 8.1“准备”的第 3 步：空目录里切六张卡，和交付目录 `diff -rq`，应当没有输出 |
| `tools/plan.py` 在 Python 3.9 上能不能跑 | 只按 Python 3.9 的语法解析过，没在 3.9 上跑过（本机是 3.15）。1.3 要求的是 3.9 以上 | 本机 | 执行机上用它装的 python3 跑一遍 `plan.py check` 和 8.1“准备”的第 3 步 |
| CI 的 job 名、clippy 和 fmt 的确切写法 | 以 `docs/04-spec/16-ci-and-gates.md#ci` 为准。已对过：1.1 第 4 项的 13 个作业名、`LANE_FMT_CMD`、`LANE_CLIPPY_CMD` 和它一致；一期的 PR 都在真的 CI 上跑过 | `16-ci-and-gates.md#ci`、`#ci-fmt-clippy` | 改 CI 的作业名或命令时再对一遍 |
