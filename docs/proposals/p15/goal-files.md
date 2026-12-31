# 逐文件处置与同头源码证据

[首页](goal.md) · [卡清单](goal-index.md) · [需求](goal-trace.md) · [依赖与模块](goal-reuse.md)

基线 853 条跟踪路径全列。表是文件归属和审查入口，不等于每行均经人工语义审计。按文件名检索，右列仅列活动卡**精确路径**出现的职责，通配文件与改名看原卡，— 表示没有精确匹配，不构成删改许可。未来文件由骨架 creates 反查，主记录的写集与原件链接为准。本次不改这些文件。

## 已有代码能证明到哪一步

直接读取 [主干运行 52977589695](https://github.com/123oqwe/misc-rs/actions/runs/52977589695) 按系统拆开的原始 nextest 日志。首组 Linux、macOS 各 1,510 通过，Windows 1,456 通过，各另有 21 跳过。另有过滤后 0 项的组，不能当通过用例；Linux 还有 16 项通过的组。表中次数只计对应测试程序与名字的 PASS 行，次序为 Linux / macOS / Windows。不外推未实现的测试。

|实现入口|同头原例|次数|能证明与不能外推的部分|
|---|---|---|---|
|[tests/consumer/src/lib.rs](../../../tests/consumer/src/lib.rs)|[calculator_result_lands_in_log](../../../tests/consumer/tests/consumer.rs)|1 / 1 / 1|公开接口可接入并留结果，不能推出所有扩展可动态卸载|
|[tests/consumer/src/lib.rs](../../../tests/consumer/src/lib.rs)|[calculator_ok_after_reopen](../../../tests/consumer/tests/consumer.rs)|1 / 1 / 1|旧会话重开，不能用来证明持久图换版重验|
|[tests/consumer/src/lib.rs](../../../tests/consumer/src/lib.rs)|[guard_denies_secret_write](../../../tests/consumer/tests/consumer.rs)|1 / 1 / 1|外部 guard 能拒写，不能替代真实隔离|
|[crates/agent-runtime/src/registry.rs](../../../crates/agent-runtime/src/registry.rs)|[add_duplicate](../../../crates/agent-runtime/tests/registry.rs)|1 / 1 / 1|Table.add 拒重名；overlay 另有可信层和 ignored，不可混用|
|[crates/agent-runtime/src/assemble.rs](../../../crates/agent-runtime/src/assemble.rs)|[static_tools_same_name](../../../crates/agent-runtime/tests/assemble.rs)|1 / 1 / 1|装配冲突，仍需跨 Pack 和 MCP 查别名|
|[crates/agent-runtime/src/assemble.rs](../../../crates/agent-runtime/src/assemble.rs)|[failed_assembly_leaves_nothing](../../../crates/agent-runtime/tests/assemble.rs)|1 / 1 / 1|失败不留半套会话，不证明替换版本持久绑定|
|[crates/agent-runtime/src/effects/gate.rs](../../../crates/agent-runtime/src/effects/gate.rs)|[deny_stops_chain](../../../crates/agent-runtime/tests/exec_gate.rs)|1 / 1 / 1|Deny 停链，不能证明 B-32 最后窗口|
|[crates/agent-runtime/src/effects/exec.rs](../../../crates/agent-runtime/src/effects/exec.rs)|[before_persist_panic_withholds](../../../crates/agent-runtime/tests/exec_tool.rs)|1 / 1 / 1|持久化前错误保护，不能证明商户未扣款|
|[crates/agent-runtime/src/subscribe.rs](../../../crates/agent-runtime/src/subscribe.rs)|[backlog_then_live_dedup](../../../crates/agent-runtime/tests/subscribe.rs)|1 / 1 / 1|会话积压切实时，不等于团队回执恰好一次|
|[crates/agent-kernel/src/wave.rs](../../../crates/agent-kernel/src/wave.rs)|[conflict_table](../../../crates/agent-kernel/tests/wave.rs)|1 / 1 / 1|工具冲突判定，不等于 Agent 并发配额|
|[crates/agent-kernel/src/decide](../../../crates/agent-kernel/src/decide)|[recover](../../../crates/agent-kernel/tests/decide_recover.rs)|1 / 1 / 1|内核恢复决策，运行器三账另证|
|[crates/agent-std/src/ext/mcp](../../../crates/agent-std/src/ext/mcp)|[call_ok_modern_and_legacy](../../../crates/agent-std/tests/mcp_tool.rs)|1 / 1 / 1|旧实现可用，不替代 T7 与 T16|
|[crates/agent-std/src/ext/mcp](../../../crates/agent-std/src/ext/mcp)|[call_cancelled](../../../crates/agent-std/tests/mcp_tool.rs)|1 / 1 / 1|会话工具取消，不推出远程效果回滚|

旧会话会把事件交给 [Store](../../../crates/agent-runtime/src/traits.rs#L575)，[JSONL](../../../crates/agent-std/src/store/jsonl.rs) 按会话落盘。模型入口见 [Provider](../../../crates/agent-runtime/src/traits.rs#L48)，环境见 [Env](../../../crates/agent-runtime/src/traits.rs#L371)，[工具](../../../crates/agent-runtime/src/traits.rs#L751) 经 inspect、闸门和 exec。四个自带工具位于 agent-std/src/tools。新任务的 Graph、NewRun、动作账和岗位都不能从这一期的测试推导出来。model/kernel_model.py 与 [内核参考规范](../../04-spec/02a-kernel-reference-model.md) 是独立对照，不拿产品算法自己算期望。

## 权威迁移

现行正式 [0025](../../03-adr/0025-p15-process.md) 已生效。原 0001–0024 的一期部分仍有效，0017 记录旧方案，不能压过新阶段的任务实体。0026–0037 和 design 仍在提议区，按各阶段骨架迁入。计划中的 docs/02b-architecture-p15.md 和新编号 spec 不在基线，下面另按 creates 逐条列。旧规范中未涉及的部分不为目录整齐重写。若原子切换失败，退该未交付改动组，保留旧正式源、卡与历史证明。已合后走修复或向前迁移，不能改历史建表文件。

|新正式文件|首次建立|
|---|---|
|`docs/02b-architecture-p15.md`|[P15-G01](goal-cards-skeleton.md#p15-g01)|
|`docs/03-adr/0026-kernel-untouched.md`|[P15-G01](goal-cards-skeleton.md#p15-g01)|
|`docs/03-adr/0027-identity-config-catalog.md`|[P15-G02](goal-cards-skeleton.md#p15-g02)|
|`docs/03-adr/0028-three-kinds-of-facts.md`|[P15-G04](goal-cards-skeleton.md#p15-g04)|
|`docs/03-adr/0029-permissions-credentials-spending-stops.md`|[P15-G02](goal-cards-skeleton.md#p15-g02)|
|`docs/03-adr/0030-isolation-and-releases.md`|[P15-G02](goal-cards-skeleton.md#p15-g02)|
|`docs/03-adr/0031-personal-data-and-remote-approval.md`|[P15-G04](goal-cards-skeleton.md#p15-g04)|
|`docs/03-adr/0032-p15-dependencies.md`|[P15-G01](goal-cards-skeleton.md#p15-g01)|
|`docs/03-adr/0033-packs-hooks-remote.md`|[P15-G02](goal-cards-skeleton.md#p15-g02)|
|`docs/03-adr/0034-model-routing-and-responses.md`|[P15-G06](goal-cards-skeleton.md#p15-g06)|
|`docs/03-adr/0035-subagents-roles-teams.md`|[P15-G06](goal-cards-skeleton.md#p15-g06)|
|`docs/03-adr/0036-memory-projects-forgetting.md`|[P15-G08](goal-cards-skeleton.md#p15-g08)|
|`docs/03-adr/0037-ui-and-channels.md`|[P15-G08](goal-cards-skeleton.md#p15-g08)|
|`docs/04-spec/17-flow.md`|[P15-G03](goal-cards-skeleton.md#p15-g03)|
|`docs/04-spec/18-runner.md`|[P15-G04](goal-cards-skeleton.md#p15-g04)|
|`docs/04-spec/19-ledger.md`|[P15-G04](goal-cards-skeleton.md#p15-g04)|
|`docs/04-spec/20-box.md`|[P15-G02](goal-cards-skeleton.md#p15-g02)|
|`docs/04-spec/21-actions.md`|[P15-G02](goal-cards-skeleton.md#p15-g02)|
|`docs/04-spec/22-route.md`|[P15-G02](goal-cards-skeleton.md#p15-g02)|
|`docs/04-spec/23-tools-packs.md`|[P15-G02](goal-cards-skeleton.md#p15-g02)|
|`docs/04-spec/24-connect.md`|[P15-G05](goal-cards-skeleton.md#p15-g05)|
|`docs/04-spec/25-team.md`|[P15-G04](goal-cards-skeleton.md#p15-g04)|
|`docs/04-spec/26-memory.md`|[P15-G08](goal-cards-skeleton.md#p15-g08)|
|`docs/04-spec/27-auto.md`|[P15-G04](goal-cards-skeleton.md#p15-g04)|
|`docs/04-spec/28-verify.md`|[P15-G04](goal-cards-skeleton.md#p15-g04)|
|`docs/04-spec/29-gateway.md`|[P15-G04](goal-cards-skeleton.md#p15-g04)|
|`docs/04-spec/30-find.md`|[P15-G05](goal-cards-skeleton.md#p15-g05)|

## 基线逐份索引


### .cargo

|路径|处置、理由与验证|精确引用卡 / 权限|
|---|---|---|
|[.cargo/config.toml](../../../.cargo/config.toml)|工程配置或安装支撑。无本轮设计变更，沿用原发布与审查规则|—|

### .config

|路径|处置、理由与验证|精确引用卡 / 权限|
|---|---|---|
|[.config/nextest.toml](../../../.config/nextest.toml)|工程配置或安装支撑。无本轮设计变更，沿用原发布与审查规则|P15-G01 edits、P1-X45 edits、P1-X49 edits|

### .cursor

|路径|处置、理由与验证|精确引用卡 / 权限|
|---|---|---|
|[.cursor/BUGBOT.md](../../../.cursor/BUGBOT.md)|工程配置或安装支撑。无本轮设计变更，沿用原发布与审查规则|—|

### 根文件

|路径|处置、理由与验证|精确引用卡 / 权限|
|---|---|---|
|[.gitattributes](../../../.gitattributes)|工程配置或安装支撑。无本轮设计变更，沿用原发布与审查规则|—|

### .github

|路径|处置、理由与验证|精确引用卡 / 权限|
|---|---|---|
|[.github/CODEOWNERS](../../../.github/CODEOWNERS)|现行 CI 与授权边界，按事件、平台、SHA 和实跑检查|P15-D43 edits、P15-D42 edits|
|[.github/workflows/ci.yml](../../../.github/workflows/ci.yml)|现行 CI 与授权边界，按事件、平台、SHA 和实跑检查|P15-G01 edits、P15-G03 edits、P15-G04 edits、P15-D04 edits、P15-K09 edits、P15-G05 edits、P15-D21 edits、P15-G08 edits、P15-D40 edits、P1-X42 edits、P1-X45 edits、P1-X49 edits|
|[.github/workflows/manual.yml](../../../.github/workflows/manual.yml)|现行 CI 与授权边界，按事件、平台、SHA 和实跑检查|P15-D01 edits、P15-D05 edits、P15-D31 edits、P15-G01 edits、P15-D43 edits、P15-D42 edits、P15-G05 edits、P15-X42 edits、P15-D32 edits、P15-S20 edits、P1-X56 edits|
|[.github/workflows/nightly.yml](../../../.github/workflows/nightly.yml)|现行 CI 与授权边界，按事件、平台、SHA 和实跑检查|P15-D02 edits、P15-D03 edits、P15-G01 edits、P15-G05 edits、P15-D29 edits、P15-D09 edits、P15-E26 edits、P15-D21 edits、P15-D28 edits、P15-S20 edits、P15-D14 edits、P1-X45 edits、P1-X49 edits|
|[.github/workflows/release.yml](../../../.github/workflows/release.yml)|现行 CI 与授权边界，按事件、平台、SHA 和实跑检查|P15-D20 edits、P15-K10 edits、P15-D21 edits、P15-D40 edits、P1-X56 edits|
|[.github/workflows/trial.yml](../../../.github/workflows/trial.yml)|现行 CI 与授权边界，按事件、平台、SHA 和实跑检查|P15-D01 owns|

### 根文件

|路径|处置、理由与验证|精确引用卡 / 权限|
|---|---|---|
|[.gitignore](../../../.gitignore)|工程配置或安装支撑。无本轮设计变更，沿用原发布与审查规则|—|
|[AGENTS.md](../../../AGENTS.md)|生效入口。工程 PR 按《06》，不把旧批例外复制到产品批|P1-X42 edits、P1-X48 edits|
|[CLAUDE.md](../../../CLAUDE.md)|协作说明，不能替代 owner 发起的批验|—|
|[Cargo.lock](../../../Cargo.lock)|冻结主锁，试验锁另算|P15-X06 edits、P15-G01 edits、P15-G05 edits、P15-X13 edits、P15-X17 edits、P15-G07 edits、P15-X21 edits、P15-G08 edits、P15-D40 edits|
|[Cargo.toml](../../../Cargo.toml)|一期四产品包与 consumer 的直接事实，按 P15-G01 控制新增依赖与工作区|P15-X06 edits、P15-G01 edits、P15-G05 edits、P15-X13 edits、P15-X17 edits、P15-G07 edits、P15-X21 edits、P15-G08 edits、P15-D40 edits|
|[README.md](../../../README.md)|用户承诺只跟已发版本，不用规划宣称已上线|P15-X06 edits、P15-X09 edits、P15-X13 edits、P15-X17 edits、P15-X21 edits、P15-D40 edits、P1-X43 edits|
|[THIRD_PARTY.md](../../../THIRD_PARTY.md)|发布时对照最终锁和许可证|P15-E04 edits、P15-G01 edits、P15-G03 edits、P15-G05 edits、P15-G07 edits、P15-G08 edits|

### crates/agent-cli

|路径|处置、理由与验证|精确引用卡 / 权限|
|---|---|---|
|[crates/agent-cli/Cargo.toml](../../../crates/agent-cli/Cargo.toml)|沿用命令行为与错误码，业务归实际宿主|P15-G01 edits、P15-B52 edits、P15-G07 edits、P1-X45 edits|
|[crates/agent-cli/src/args.rs](../../../crates/agent-cli/src/args.rs)|沿用命令行为与错误码，业务归实际宿主|P15-B17 edits、P15-B25 edits、P15-T27 edits、P15-C45 edits、P15-S28 edits、P15-B31 edits、P15-B35 edits、P15-B54 edits、P15-S37 edits|
|[crates/agent-cli/src/doctor.rs](../../../crates/agent-cli/src/doctor.rs)|沿用命令行为与错误码，业务归实际宿主|P15-B19 edits、P15-E03 edits|
|[crates/agent-cli/src/doctor_config.rs](../../../crates/agent-cli/src/doctor_config.rs)|沿用命令行为与错误码，业务归实际宿主|P15-B19 edits、P15-B26 edits、P15-B27 edits、P15-C07 edits、P15-C32 edits|
|[crates/agent-cli/src/errors.rs](../../../crates/agent-cli/src/errors.rs)|沿用命令行为与错误码，业务归实际宿主|—|
|[crates/agent-cli/src/exit.rs](../../../crates/agent-cli/src/exit.rs)|沿用命令行为与错误码，业务归实际宿主|—|
|[crates/agent-cli/src/feed.rs](../../../crates/agent-cli/src/feed.rs)|沿用命令行为与错误码，业务归实际宿主|P15-B17 edits、P15-B33 edits、P15-G02 edits|
|[crates/agent-cli/src/interactive.rs](../../../crates/agent-cli/src/interactive.rs)|沿用命令行为与错误码，业务归实际宿主|P15-B38 edits、P15-B33 edits、P15-B34 edits、P15-B28 edits、P15-B44 edits、P15-B46 edits、P15-B57 edits、P15-C30 edits、P15-B32 edits、P15-B35 edits、P15-B54 edits、P15-S36 edits、P15-S37 edits、P15-S22 edits|
|[crates/agent-cli/src/lib.rs](../../../crates/agent-cli/src/lib.rs)|沿用命令行为与错误码，业务归实际宿主|P15-E01 edits、P15-G02 edits、P15-G05 edits、P15-G06 edits、P15-G07 edits、P15-G08 edits|
|[crates/agent-cli/src/main.rs](../../../crates/agent-cli/src/main.rs)|沿用命令行为与错误码，业务归实际宿主|P15-E01 edits、P15-S35 edits、P15-G02 edits、P15-S41 edits、P15-C45 edits、P15-S28 edits|
|[crates/agent-cli/src/oneshot.rs](../../../crates/agent-cli/src/oneshot.rs)|沿用命令行为与错误码，业务归实际宿主|P15-B17 edits、P15-B33 edits、P15-B28 edits、P15-B32 edits|
|[crates/agent-cli/src/open.rs](../../../crates/agent-cli/src/open.rs)|沿用命令行为与错误码，业务归实际宿主|P15-B17 edits、P15-B25 edits、P15-B28 edits、P15-S41 edits、P15-B31 edits、P15-B58 edits|
|[crates/agent-cli/src/os_box.rs](../../../crates/agent-cli/src/os_box.rs)|沿用命令行为与错误码，业务归实际宿主|P15-E01 owns、P15-E06 edits|
|[crates/agent-cli/src/os_signals.rs](../../../crates/agent-cli/src/os_signals.rs)|沿用命令行为与错误码，业务归实际宿主|—|
|[crates/agent-cli/src/print.rs](../../../crates/agent-cli/src/print.rs)|沿用命令行为与错误码，业务归实际宿主|P15-B34 edits、P15-G02 edits、P15-B44 edits|
|[crates/agent-cli/src/run.rs](../../../crates/agent-cli/src/run.rs)|沿用命令行为与错误码，业务归实际宿主|P15-B14 edits、P15-B37 edits、P15-B17 edits、P15-B19 edits、P15-B33 edits、P15-G04 edits、P15-B27 edits、P15-S28 edits、P15-B31 edits、P15-S37 edits|
|[crates/agent-cli/tests/a1_finish_task.rs](../../../crates/agent-cli/tests/a1_finish_task.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-cli/tests/a2_stop_resume.rs](../../../crates/agent-cli/tests/a2_stop_resume.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P15-B17 edits|
|[crates/agent-cli/tests/a3_approval_restart.rs](../../../crates/agent-cli/tests/a3_approval_restart.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P15-B17 edits|
|[crates/agent-cli/tests/a4_parallel_reads_one_file.rs](../../../crates/agent-cli/tests/a4_parallel_reads_one_file.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P15-B17 edits|
|[crates/agent-cli/tests/a5_kill_mid_batch.rs](../../../crates/agent-cli/tests/a5_kill_mid_batch.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P15-B17 edits|
|[crates/agent-cli/tests/a6_mcp_and_extension.rs](../../../crates/agent-cli/tests/a6_mcp_and_extension.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P15-B17 edits|
|[crates/agent-cli/tests/a7_switch_model.rs](../../../crates/agent-cli/tests/a7_switch_model.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-cli/tests/args.rs](../../../crates/agent-cli/tests/args.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-cli/tests/box/main.rs](../../../crates/agent-cli/tests/box/main.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P15-E01 tests、P15-G02 edits|
|[crates/agent-cli/tests/box/os_box_trial.rs](../../../crates/agent-cli/tests/box/os_box_trial.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P15-E01 tests、P15-L92 edits|
|[crates/agent-cli/tests/compat_v0_1_0.rs](../../../crates/agent-cli/tests/compat_v0_1_0.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-cli/tests/coverage_gaps.rs](../../../crates/agent-cli/tests/coverage_gaps.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-cli/tests/data/compat/v0.1.0/compacted/compacted.blobs/077158111e095e8ee7361eb8b309b86d7b33b96c209bb3b612d75a6ba8a1bae6](../../../crates/agent-cli/tests/data/compat/v0.1.0/compacted/compacted.blobs/077158111e095e8ee7361eb8b309b86d7b33b96c209bb3b612d75a6ba8a1bae6)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-cli/tests/data/compat/v0.1.0/compacted/compacted.blobs/1c43156145d8e90c87e0557cc53bde21ce101be97d6fbce79d1fae9bb58bd02f](../../../crates/agent-cli/tests/data/compat/v0.1.0/compacted/compacted.blobs/1c43156145d8e90c87e0557cc53bde21ce101be97d6fbce79d1fae9bb58bd02f)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-cli/tests/data/compat/v0.1.0/compacted/compacted.jsonl](../../../crates/agent-cli/tests/data/compat/v0.1.0/compacted/compacted.jsonl)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-cli/tests/data/compat/v0.1.0/completed/completed.blobs/077158111e095e8ee7361eb8b309b86d7b33b96c209bb3b612d75a6ba8a1bae6](../../../crates/agent-cli/tests/data/compat/v0.1.0/completed/completed.blobs/077158111e095e8ee7361eb8b309b86d7b33b96c209bb3b612d75a6ba8a1bae6)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-cli/tests/data/compat/v0.1.0/completed/completed.blobs/1c43156145d8e90c87e0557cc53bde21ce101be97d6fbce79d1fae9bb58bd02f](../../../crates/agent-cli/tests/data/compat/v0.1.0/completed/completed.blobs/1c43156145d8e90c87e0557cc53bde21ce101be97d6fbce79d1fae9bb58bd02f)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-cli/tests/data/compat/v0.1.0/completed/completed.jsonl](../../../crates/agent-cli/tests/data/compat/v0.1.0/completed/completed.jsonl)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-cli/tests/data/compat/v0.1.0/interrupted/interrupted.blobs/077158111e095e8ee7361eb8b309b86d7b33b96c209bb3b612d75a6ba8a1bae6](../../../crates/agent-cli/tests/data/compat/v0.1.0/interrupted/interrupted.blobs/077158111e095e8ee7361eb8b309b86d7b33b96c209bb3b612d75a6ba8a1bae6)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-cli/tests/data/compat/v0.1.0/interrupted/interrupted.blobs/1c43156145d8e90c87e0557cc53bde21ce101be97d6fbce79d1fae9bb58bd02f](../../../crates/agent-cli/tests/data/compat/v0.1.0/interrupted/interrupted.blobs/1c43156145d8e90c87e0557cc53bde21ce101be97d6fbce79d1fae9bb58bd02f)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-cli/tests/data/compat/v0.1.0/interrupted/interrupted.jsonl](../../../crates/agent-cli/tests/data/compat/v0.1.0/interrupted/interrupted.jsonl)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-cli/tests/data/compat/v0.1.0/waiting-approval/waiting-approval.blobs/077158111e095e8ee7361eb8b309b86d7b33b96c209bb3b612d75a6ba8a1bae6](../../../crates/agent-cli/tests/data/compat/v0.1.0/waiting-approval/waiting-approval.blobs/077158111e095e8ee7361eb8b309b86d7b33b96c209bb3b612d75a6ba8a1bae6)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-cli/tests/data/compat/v0.1.0/waiting-approval/waiting-approval.blobs/1c43156145d8e90c87e0557cc53bde21ce101be97d6fbce79d1fae9bb58bd02f](../../../crates/agent-cli/tests/data/compat/v0.1.0/waiting-approval/waiting-approval.blobs/1c43156145d8e90c87e0557cc53bde21ce101be97d6fbce79d1fae9bb58bd02f)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-cli/tests/data/compat/v0.1.0/waiting-approval/waiting-approval.jsonl](../../../crates/agent-cli/tests/data/compat/v0.1.0/waiting-approval/waiting-approval.jsonl)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-cli/tests/data/compat/v0.1.0/with-blobs/with-blobs.blobs/077158111e095e8ee7361eb8b309b86d7b33b96c209bb3b612d75a6ba8a1bae6](../../../crates/agent-cli/tests/data/compat/v0.1.0/with-blobs/with-blobs.blobs/077158111e095e8ee7361eb8b309b86d7b33b96c209bb3b612d75a6ba8a1bae6)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-cli/tests/data/compat/v0.1.0/with-blobs/with-blobs.blobs/1c43156145d8e90c87e0557cc53bde21ce101be97d6fbce79d1fae9bb58bd02f](../../../crates/agent-cli/tests/data/compat/v0.1.0/with-blobs/with-blobs.blobs/1c43156145d8e90c87e0557cc53bde21ce101be97d6fbce79d1fae9bb58bd02f)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-cli/tests/data/compat/v0.1.0/with-blobs/with-blobs.blobs/7a62e481c41f555352930feb61d703eb7b6225a82815d9aadf3dcc1e5f34b2ac](../../../crates/agent-cli/tests/data/compat/v0.1.0/with-blobs/with-blobs.blobs/7a62e481c41f555352930feb61d703eb7b6225a82815d9aadf3dcc1e5f34b2ac)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-cli/tests/data/compat/v0.1.0/with-blobs/with-blobs.jsonl](../../../crates/agent-cli/tests/data/compat/v0.1.0/with-blobs/with-blobs.jsonl)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-cli/tests/deploy_smoke.rs](../../../crates/agent-cli/tests/deploy_smoke.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-cli/tests/doctor_config.rs](../../../crates/agent-cli/tests/doctor_config.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P15-M18 edits|
|[crates/agent-cli/tests/errors.rs](../../../crates/agent-cli/tests/errors.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-cli/tests/evals_layout.rs](../../../crates/agent-cli/tests/evals_layout.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P15-D14 edits|
|[crates/agent-cli/tests/exit_codes.rs](../../../crates/agent-cli/tests/exit_codes.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-cli/tests/feed.rs](../../../crates/agent-cli/tests/feed.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P15-B34 edits|
|[crates/agent-cli/tests/fixtures/a1_live_no_answer.jsonl](../../../crates/agent-cli/tests/fixtures/a1_live_no_answer.jsonl)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-cli/tests/fixtures/a1_live_ok.jsonl](../../../crates/agent-cli/tests/fixtures/a1_live_ok.jsonl)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-cli/tests/fixtures/a1_live_wrong_file.jsonl](../../../crates/agent-cli/tests/fixtures/a1_live_wrong_file.jsonl)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-cli/tests/fixtures/evals_gate_below_ratio.jsonl](../../../crates/agent-cli/tests/fixtures/evals_gate_below_ratio.jsonl)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-cli/tests/fixtures/evals_gate_check_error.jsonl](../../../crates/agent-cli/tests/fixtures/evals_gate_check_error.jsonl)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-cli/tests/fixtures/evals_gate_ok.jsonl](../../../crates/agent-cli/tests/fixtures/evals_gate_ok.jsonl)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-cli/tests/fixtures/evals_gate_pi_zero.jsonl](../../../crates/agent-cli/tests/fixtures/evals_gate_pi_zero.jsonl)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-cli/tests/fixtures/evals_gate_provider_errors.jsonl](../../../crates/agent-cli/tests/fixtures/evals_gate_provider_errors.jsonl)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-cli/tests/fixtures/evals_gate_unequal_runs.jsonl](../../../crates/agent-cli/tests/fixtures/evals_gate_unequal_runs.jsonl)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-cli/tests/fixtures/mcp_echo.py](../../../crates/agent-cli/tests/fixtures/mcp_echo.py)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-cli/tests/interactive.rs](../../../crates/agent-cli/tests/interactive.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P15-B17 edits、P15-B34 edits|
|[crates/agent-cli/tests/multi_step_tool_error.rs](../../../crates/agent-cli/tests/multi_step_tool_error.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-cli/tests/nightly_workflow.rs](../../../crates/agent-cli/tests/nightly_workflow.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P15-D14 edits|
|[crates/agent-cli/tests/oneshot.rs](../../../crates/agent-cli/tests/oneshot.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P15-B34 edits|
|[crates/agent-cli/tests/open.rs](../../../crates/agent-cli/tests/open.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P15-B17 edits、P15-B34 edits、P15-G02 edits|
|[crates/agent-cli/tests/os_a2_stop_resume.rs](../../../crates/agent-cli/tests/os_a2_stop_resume.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-cli/tests/os_doctor_mcp_close.rs](../../../crates/agent-cli/tests/os_doctor_mcp_close.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-cli/tests/os_doctor_private.rs](../../../crates/agent-cli/tests/os_doctor_private.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-cli/tests/os_exit_mcp_close.rs](../../../crates/agent-cli/tests/os_exit_mcp_close.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-cli/tests/os_feed_signals.rs](../../../crates/agent-cli/tests/os_feed_signals.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-cli/tests/os_interactive_signals.rs](../../../crates/agent-cli/tests/os_interactive_signals.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P15-B17 edits、P15-B34 edits|
|[crates/agent-cli/tests/os_interactive_stdin.rs](../../../crates/agent-cli/tests/os_interactive_stdin.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-cli/tests/os_kill_tree.rs](../../../crates/agent-cli/tests/os_kill_tree.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-cli/tests/os_open_alias.rs](../../../crates/agent-cli/tests/os_open_alias.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-cli/tests/os_run_signals.rs](../../../crates/agent-cli/tests/os_run_signals.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-cli/tests/os_signals.rs](../../../crates/agent-cli/tests/os_signals.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-cli/tests/os_untrusted_project.rs](../../../crates/agent-cli/tests/os_untrusted_project.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-cli/tests/os_warning_escape.rs](../../../crates/agent-cli/tests/os_warning_escape.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-cli/tests/os_write_failure.rs](../../../crates/agent-cli/tests/os_write_failure.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-cli/tests/perf.rs](../../../crates/agent-cli/tests/perf.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P15-D31 edits|
|[crates/agent-cli/tests/print.rs](../../../crates/agent-cli/tests/print.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P15-B34 edits|
|[crates/agent-cli/tests/release_ci_gate.rs](../../../crates/agent-cli/tests/release_ci_gate.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P1-X56 edits|
|[crates/agent-cli/tests/run_oneshot.rs](../../../crates/agent-cli/tests/run_oneshot.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P15-P01 edits、P15-B14 edits、P15-B17 edits、P15-B34 edits|

### crates/agent-kernel

|路径|处置、理由与验证|精确引用卡 / 权限|
|---|---|---|
|[crates/agent-kernel/AGENTS.md](../../../crates/agent-kernel/AGENTS.md)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/Cargo.toml](../../../crates/agent-kernel/Cargo.toml)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/deps.allow](../../../crates/agent-kernel/deps.allow)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/src/block.rs](../../../crates/agent-kernel/src/block.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/src/codec.rs](../../../crates/agent-kernel/src/codec.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/src/decide/approval.rs](../../../crates/agent-kernel/src/decide/approval.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/src/decide/cancel.rs](../../../crates/agent-kernel/src/decide/cancel.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/src/decide/common.rs](../../../crates/agent-kernel/src/decide/common.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/src/decide/custom.rs](../../../crates/agent-kernel/src/decide/custom.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/src/decide/gated.rs](../../../crates/agent-kernel/src/decide/gated.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/src/decide/mod.rs](../../../crates/agent-kernel/src/decide/mod.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/src/decide/model.rs](../../../crates/agent-kernel/src/decide/model.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/src/decide/prepared.rs](../../../crates/agent-kernel/src/decide/prepared.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/src/decide/recover.rs](../../../crates/agent-kernel/src/decide/recover.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/src/decide/resume.rs](../../../crates/agent-kernel/src/decide/resume.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/src/decide/send.rs](../../../crates/agent-kernel/src/decide/send.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/src/decide/tool_done.rs](../../../crates/agent-kernel/src/decide/tool_done.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/src/effect.rs](../../../crates/agent-kernel/src/effect.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/src/event.rs](../../../crates/agent-kernel/src/event.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/src/evolve.rs](../../../crates/agent-kernel/src/evolve.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/src/ids.rs](../../../crates/agent-kernel/src/ids.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/src/input.rs](../../../crates/agent-kernel/src/input.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/src/lib.rs](../../../crates/agent-kernel/src/lib.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/src/prelude.rs](../../../crates/agent-kernel/src/prelude.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/src/state.rs](../../../crates/agent-kernel/src/state.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/src/status.rs](../../../crates/agent-kernel/src/status.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/src/truncate.rs](../../../crates/agent-kernel/src/truncate.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/src/tx.rs](../../../crates/agent-kernel/src/tx.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/src/view.rs](../../../crates/agent-kernel/src/view.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/src/wave.rs](../../../crates/agent-kernel/src/wave.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/src/wire.rs](../../../crates/agent-kernel/src/wire.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/codec_roundtrip.rs](../../../crates/agent-kernel/tests/codec_roundtrip.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/common/mod.rs](../../../crates/agent-kernel/tests/common/mod.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/data/golden/v1/approval_edited_reject.expect.json](../../../crates/agent-kernel/tests/data/golden/v1/approval_edited_reject.expect.json)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/data/golden/v1/approval_edited_reject.jsonl](../../../crates/agent-kernel/tests/data/golden/v1/approval_edited_reject.jsonl)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/data/golden/v1/approval_exec.expect.json](../../../crates/agent-kernel/tests/data/golden/v1/approval_exec.expect.json)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/data/golden/v1/approval_exec.jsonl](../../../crates/agent-kernel/tests/data/golden/v1/approval_exec.jsonl)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/data/golden/v1/budget_raise.expect.json](../../../crates/agent-kernel/tests/data/golden/v1/budget_raise.expect.json)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/data/golden/v1/budget_raise.jsonl](../../../crates/agent-kernel/tests/data/golden/v1/budget_raise.jsonl)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/data/golden/v1/chat_plain.expect.json](../../../crates/agent-kernel/tests/data/golden/v1/chat_plain.expect.json)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/data/golden/v1/chat_plain.jsonl](../../../crates/agent-kernel/tests/data/golden/v1/chat_plain.jsonl)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/data/golden/v1/compaction.expect.json](../../../crates/agent-kernel/tests/data/golden/v1/compaction.expect.json)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/data/golden/v1/compaction.jsonl](../../../crates/agent-kernel/tests/data/golden/v1/compaction.jsonl)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/data/golden/v1/crash_recover.expect.json](../../../crates/agent-kernel/tests/data/golden/v1/crash_recover.expect.json)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/data/golden/v1/crash_recover.jsonl](../../../crates/agent-kernel/tests/data/golden/v1/crash_recover.jsonl)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/data/golden/v1/end.expect.json](../../../crates/agent-kernel/tests/data/golden/v1/end.expect.json)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/data/golden/v1/end.jsonl](../../../crates/agent-kernel/tests/data/golden/v1/end.jsonl)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/data/golden/v1/stale_usage.expect.json](../../../crates/agent-kernel/tests/data/golden/v1/stale_usage.expect.json)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/data/golden/v1/stale_usage.jsonl](../../../crates/agent-kernel/tests/data/golden/v1/stale_usage.jsonl)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/data/golden/v1/stop_graceful_continue.expect.json](../../../crates/agent-kernel/tests/data/golden/v1/stop_graceful_continue.expect.json)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/data/golden/v1/stop_graceful_continue.jsonl](../../../crates/agent-kernel/tests/data/golden/v1/stop_graceful_continue.jsonl)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/data/golden/v1/stop_now_continue.expect.json](../../../crates/agent-kernel/tests/data/golden/v1/stop_now_continue.expect.json)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/data/golden/v1/stop_now_continue.jsonl](../../../crates/agent-kernel/tests/data/golden/v1/stop_now_continue.jsonl)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/data/golden/v1/tools_two_waves.expect.json](../../../crates/agent-kernel/tests/data/golden/v1/tools_two_waves.expect.json)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/data/golden/v1/tools_two_waves.jsonl](../../../crates/agent-kernel/tests/data/golden/v1/tools_two_waves.jsonl)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/data/vectors/evolve.json](../../../crates/agent-kernel/tests/data/vectors/evolve.json)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/data/vectors/prd.json](../../../crates/agent-kernel/tests/data/vectors/prd.json)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/data/vectors/random.json](../../../crates/agent-kernel/tests/data/vectors/random.json)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/data/vectors/t01_send.json](../../../crates/agent-kernel/tests/data/vectors/t01_send.json)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/data/vectors/t02_prepared.json](../../../crates/agent-kernel/tests/data/vectors/t02_prepared.json)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/data/vectors/t02b_prepare_failed.json](../../../crates/agent-kernel/tests/data/vectors/t02b_prepare_failed.json)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/data/vectors/t03_model_done.json](../../../crates/agent-kernel/tests/data/vectors/t03_model_done.json)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/data/vectors/t04_model_failed.json](../../../crates/agent-kernel/tests/data/vectors/t04_model_failed.json)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/data/vectors/t05_gated.json](../../../crates/agent-kernel/tests/data/vectors/t05_gated.json)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/data/vectors/t06_resume_approval.json](../../../crates/agent-kernel/tests/data/vectors/t06_resume_approval.json)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/data/vectors/t07_tool_done.json](../../../crates/agent-kernel/tests/data/vectors/t07_tool_done.json)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/data/vectors/t09_cancel_graceful.json](../../../crates/agent-kernel/tests/data/vectors/t09_cancel_graceful.json)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/data/vectors/t10_cancel_now.json](../../../crates/agent-kernel/tests/data/vectors/t10_cancel_now.json)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/data/vectors/t11_cancel_end.json](../../../crates/agent-kernel/tests/data/vectors/t11_cancel_end.json)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/data/vectors/t12_resume_continue.json](../../../crates/agent-kernel/tests/data/vectors/t12_resume_continue.json)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/data/vectors/t13_resume_budget.json](../../../crates/agent-kernel/tests/data/vectors/t13_resume_budget.json)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/data/vectors/t14_recover.json](../../../crates/agent-kernel/tests/data/vectors/t14_recover.json)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/data/vectors/t15_custom_emit.json](../../../crates/agent-kernel/tests/data/vectors/t15_custom_emit.json)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/data/vectors/table.json](../../../crates/agent-kernel/tests/data/vectors/table.json)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/data/vectors/truncate.json](../../../crates/agent-kernel/tests/data/vectors/truncate.json)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/data/vectors/u_stale_usage.json](../../../crates/agent-kernel/tests/data/vectors/u_stale_usage.json)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/data/vectors/view.json](../../../crates/agent-kernel/tests/data/vectors/view.json)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/decide_approval.rs](../../../crates/agent-kernel/tests/decide_approval.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/decide_cancel.rs](../../../crates/agent-kernel/tests/decide_cancel.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/decide_custom.rs](../../../crates/agent-kernel/tests/decide_custom.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/decide_gated.rs](../../../crates/agent-kernel/tests/decide_gated.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/decide_model.rs](../../../crates/agent-kernel/tests/decide_model.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/decide_prepared.rs](../../../crates/agent-kernel/tests/decide_prepared.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/decide_recover.rs](../../../crates/agent-kernel/tests/decide_recover.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/decide_resume.rs](../../../crates/agent-kernel/tests/decide_resume.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/decide_send.rs](../../../crates/agent-kernel/tests/decide_send.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/decide_tool_done.rs](../../../crates/agent-kernel/tests/decide_tool_done.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/evolve.rs](../../../crates/agent-kernel/tests/evolve.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/fast_fail_bounds.rs](../../../crates/agent-kernel/tests/fast_fail_bounds.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/golden_log.rs](../../../crates/agent-kernel/tests/golden_log.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/mutation_gap_283.rs](../../../crates/agent-kernel/tests/mutation_gap_283.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/prd_cases.rs](../../../crates/agent-kernel/tests/prd_cases.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/sim.rs](../../../crates/agent-kernel/tests/sim.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/status.rs](../../../crates/agent-kernel/tests/status.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/table.rs](../../../crates/agent-kernel/tests/table.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/truncate.rs](../../../crates/agent-kernel/tests/truncate.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/vector_runner_selfcheck.rs](../../../crates/agent-kernel/tests/vector_runner_selfcheck.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/vectors_parse.rs](../../../crates/agent-kernel/tests/vectors_parse.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/view.rs](../../../crates/agent-kernel/tests/view.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/wave.rs](../../../crates/agent-kernel/tests/wave.rs)|只读，旧向量、决定、折叠与波次保护|—|
|[crates/agent-kernel/tests/wire_json.rs](../../../crates/agent-kernel/tests/wire_json.rs)|只读，旧向量、决定、折叠与波次保护|—|

### crates/agent-runtime

|路径|处置、理由与验证|精确引用卡 / 权限|
|---|---|---|
|[crates/agent-runtime/Cargo.toml](../../../crates/agent-runtime/Cargo.toml)|复用会话边界，核新装配、取消及恢复兼容|P15-B52 edits|
|[crates/agent-runtime/src/assemble.rs](../../../crates/agent-runtime/src/assemble.rs)|复用会话边界，核新装配、取消及恢复兼容|P15-B03 edits、P15-B30 edits、P15-B43 edits、P15-G05 edits|
|[crates/agent-runtime/src/assert_send.rs](../../../crates/agent-runtime/src/assert_send.rs)|复用会话边界，核新装配、取消及恢复兼容|—|
|[crates/agent-runtime/src/driver.rs](../../../crates/agent-runtime/src/driver.rs)|复用会话边界，核新装配、取消及恢复兼容|P15-B01 edits、P15-B02 edits、P15-G02 edits、P15-B43 edits|
|[crates/agent-runtime/src/effect_ctx.rs](../../../crates/agent-runtime/src/effect_ctx.rs)|复用会话边界，核新装配、取消及恢复兼容|P15-B04 edits、P15-B07 edits、P15-G02 edits、P15-G05 edits|
|[crates/agent-runtime/src/effects/exec.rs](../../../crates/agent-runtime/src/effects/exec.rs)|复用会话边界，核新装配、取消及恢复兼容|P15-B06 edits、P15-B07 edits、P15-G02 edits、P15-B30 edits、P15-G05 edits|
|[crates/agent-runtime/src/effects/gate.rs](../../../crates/agent-runtime/src/effects/gate.rs)|复用会话边界，核新装配、取消及恢复兼容|P15-B05 edits、P15-B06 edits、P15-B34 edits、P15-G02 edits、P15-B30 edits|
|[crates/agent-runtime/src/effects/mod.rs](../../../crates/agent-runtime/src/effects/mod.rs)|复用会话边界，核新装配、取消及恢复兼容|—|
|[crates/agent-runtime/src/effects/model.rs](../../../crates/agent-runtime/src/effects/model.rs)|复用会话边界，核新装配、取消及恢复兼容|P15-B04 edits、P15-B05 edits、P15-B07 edits、P15-B30 edits|
|[crates/agent-runtime/src/effects/prepare.rs](../../../crates/agent-runtime/src/effects/prepare.rs)|复用会话边界，核新装配、取消及恢复兼容|P15-B04 edits、P15-B05 edits、P15-G02 edits|
|[crates/agent-runtime/src/guard.rs](../../../crates/agent-runtime/src/guard.rs)|复用会话边界，核新装配、取消及恢复兼容|—|
|[crates/agent-runtime/src/handles.rs](../../../crates/agent-runtime/src/handles.rs)|复用会话边界，核新装配、取消及恢复兼容|P15-B04 edits、P15-B06 edits、P15-G02 edits、P15-B30 edits、P15-B43 edits、P15-G05 edits、P15-T11 edits|
|[crates/agent-runtime/src/ingest.rs](../../../crates/agent-runtime/src/ingest.rs)|复用会话边界，核新装配、取消及恢复兼容|P15-B05 edits、P15-G02 edits|
|[crates/agent-runtime/src/lib.rs](../../../crates/agent-runtime/src/lib.rs)|复用会话边界，核新装配、取消及恢复兼容|P15-G02 edits、P15-G05 edits、P15-B52 edits、P1-X47 edits|
|[crates/agent-runtime/src/links.rs](../../../crates/agent-runtime/src/links.rs)|复用会话边界，核新装配、取消及恢复兼容|P15-B05 edits、P15-B07 edits、P15-G02 edits、P15-T11 edits|
|[crates/agent-runtime/src/os.rs](../../../crates/agent-runtime/src/os.rs)|复用会话边界，核新装配、取消及恢复兼容|P15-G02 edits|
|[crates/agent-runtime/src/registry.rs](../../../crates/agent-runtime/src/registry.rs)|复用会话边界，核新装配、取消及恢复兼容|P15-G02 edits|
|[crates/agent-runtime/src/runtime.rs](../../../crates/agent-runtime/src/runtime.rs)|复用会话边界，核新装配、取消及恢复兼容|P15-B01 edits、P15-B03 edits、P15-B05 edits、P15-B07 edits、P15-G02 edits、P15-B30 edits、P15-B43 edits、P15-G05 edits|
|[crates/agent-runtime/src/seam.rs](../../../crates/agent-runtime/src/seam.rs)|复用会话边界，核新装配、取消及恢复兼容|P15-L93 edits、P1-X47 owns|
|[crates/agent-runtime/src/subscribe.rs](../../../crates/agent-runtime/src/subscribe.rs)|复用会话边界，核新装配、取消及恢复兼容|P15-B01 edits|
|[crates/agent-runtime/src/testkit/chaos.rs](../../../crates/agent-runtime/src/testkit/chaos.rs)|复用会话边界，核新装配、取消及恢复兼容|P1-X47 owns|
|[crates/agent-runtime/src/testkit/copy_stats.rs](../../../crates/agent-runtime/src/testkit/copy_stats.rs)|复用会话边界，核新装配、取消及恢复兼容|—|
|[crates/agent-runtime/src/testkit/ctx.rs](../../../crates/agent-runtime/src/testkit/ctx.rs)|复用会话边界，核新装配、取消及恢复兼容|P15-G02 edits|
|[crates/agent-runtime/src/testkit/diag_log.rs](../../../crates/agent-runtime/src/testkit/diag_log.rs)|复用会话边界，核新装配、取消及恢复兼容|—|
|[crates/agent-runtime/src/testkit/fake_clock.rs](../../../crates/agent-runtime/src/testkit/fake_clock.rs)|复用会话边界，核新装配、取消及恢复兼容|P15-G02 edits|
|[crates/agent-runtime/src/testkit/fake_compactor.rs](../../../crates/agent-runtime/src/testkit/fake_compactor.rs)|复用会话边界，核新装配、取消及恢复兼容|—|
|[crates/agent-runtime/src/testkit/fake_provider.rs](../../../crates/agent-runtime/src/testkit/fake_provider.rs)|复用会话边界，核新装配、取消及恢复兼容|—|
|[crates/agent-runtime/src/testkit/fake_tool.rs](../../../crates/agent-runtime/src/testkit/fake_tool.rs)|复用会话边界，核新装配、取消及恢复兼容|—|
|[crates/agent-runtime/src/testkit/fixture_ext.rs](../../../crates/agent-runtime/src/testkit/fixture_ext.rs)|复用会话边界，核新装配、取消及恢复兼容|—|
|[crates/agent-runtime/src/testkit/leaks.rs](../../../crates/agent-runtime/src/testkit/leaks.rs)|复用会话边界，核新装配、取消及恢复兼容|P1-X47 owns|
|[crates/agent-runtime/src/testkit/mem_env.rs](../../../crates/agent-runtime/src/testkit/mem_env.rs)|复用会话边界，核新装配、取消及恢复兼容|—|
|[crates/agent-runtime/src/testkit/mem_store.rs](../../../crates/agent-runtime/src/testkit/mem_store.rs)|复用会话边界，核新装配、取消及恢复兼容|—|
|[crates/agent-runtime/src/testkit/mod.rs](../../../crates/agent-runtime/src/testkit/mod.rs)|复用会话边界，核新装配、取消及恢复兼容|P15-G02 edits、P15-B52 edits、P1-X47 edits|
|[crates/agent-runtime/src/testkit/probe.rs](../../../crates/agent-runtime/src/testkit/probe.rs)|复用会话边界，核新装配、取消及恢复兼容|P1-X47 owns|
|[crates/agent-runtime/src/testkit/store_suite.rs](../../../crates/agent-runtime/src/testkit/store_suite.rs)|复用会话边界，核新装配、取消及恢复兼容|P15-D30 edits|
|[crates/agent-runtime/src/traits.rs](../../../crates/agent-runtime/src/traits.rs)|复用会话边界，核新装配、取消及恢复兼容|P15-G02 edits、P15-G05 edits|
|[crates/agent-runtime/tests/assemble.rs](../../../crates/agent-runtime/tests/assemble.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-runtime/tests/crash_points.rs](../../../crates/agent-runtime/tests/crash_points.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-runtime/tests/driver.rs](../../../crates/agent-runtime/tests/driver.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P15-B02 tests|
|[crates/agent-runtime/tests/exec_gate.rs](../../../crates/agent-runtime/tests/exec_gate.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P15-B34 edits|
|[crates/agent-runtime/tests/exec_model.rs](../../../crates/agent-runtime/tests/exec_model.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-runtime/tests/exec_prepare.rs](../../../crates/agent-runtime/tests/exec_prepare.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-runtime/tests/exec_tool.rs](../../../crates/agent-runtime/tests/exec_tool.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-runtime/tests/fast_fail.rs](../../../crates/agent-runtime/tests/fast_fail.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-runtime/tests/links.rs](../../../crates/agent-runtime/tests/links.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-runtime/tests/mutation_gap_285.rs](../../../crates/agent-runtime/tests/mutation_gap_285.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-runtime/tests/mutation_gap_285_runtime.rs](../../../crates/agent-runtime/tests/mutation_gap_285_runtime.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-runtime/tests/os_selfcheck.rs](../../../crates/agent-runtime/tests/os_selfcheck.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-runtime/tests/perf.rs](../../../crates/agent-runtime/tests/perf.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-runtime/tests/prd_safe03.rs](../../../crates/agent-runtime/tests/prd_safe03.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-runtime/tests/registry.rs](../../../crates/agent-runtime/tests/registry.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-runtime/tests/runtime.rs](../../../crates/agent-runtime/tests/runtime.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P15-B34 edits|
|[crates/agent-runtime/tests/session_isolation.rs](../../../crates/agent-runtime/tests/session_isolation.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-runtime/tests/subscribe.rs](../../../crates/agent-runtime/tests/subscribe.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-runtime/tests/testkit/chaos.rs](../../../crates/agent-runtime/tests/testkit/chaos.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P1-X47 tests|
|[crates/agent-runtime/tests/testkit/leaks.rs](../../../crates/agent-runtime/tests/testkit/leaks.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P1-X47 tests|
|[crates/agent-runtime/tests/testkit/main.rs](../../../crates/agent-runtime/tests/testkit/main.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P1-X47 tests|
|[crates/agent-runtime/tests/testkit/os_leaks.rs](../../../crates/agent-runtime/tests/testkit/os_leaks.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P1-X47 tests|
|[crates/agent-runtime/tests/testkit/probe.rs](../../../crates/agent-runtime/tests/testkit/probe.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P1-X47 tests|
|[crates/agent-runtime/tests/testkit/seam.rs](../../../crates/agent-runtime/tests/testkit/seam.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P15-L93 edits、P1-X47 tests|
|[crates/agent-runtime/tests/testkit_selfcheck.rs](../../../crates/agent-runtime/tests/testkit_selfcheck.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|

### crates/agent-std

|路径|处置、理由与验证|精确引用卡 / 权限|
|---|---|---|
|[crates/agent-std/Cargo.toml](../../../crates/agent-std/Cargo.toml)|沿用默认实现，按授权交接实际 I/O 与来源|P15-G01 edits、P15-G02 edits、P15-G05 edits、P1-X47 edits|
|[crates/agent-std/models.toml](../../../crates/agent-std/models.toml)|沿用默认实现，按授权交接实际 I/O 与来源|P15-M01 edits、P15-M18 edits、P15-M29 edits|
|[crates/agent-std/profiles/default.toml](../../../crates/agent-std/profiles/default.toml)|沿用默认实现，按授权交接实际 I/O 与来源|P15-P01 edits|
|[crates/agent-std/profiles/readonly.toml](../../../crates/agent-std/profiles/readonly.toml)|沿用默认实现，按授权交接实际 I/O 与来源|P15-P01 edits|
|[crates/agent-std/prompts/compact.md](../../../crates/agent-std/prompts/compact.md)|沿用默认实现，按授权交接实际 I/O 与来源|P15-M12 edits|
|[crates/agent-std/prompts/system.md](../../../crates/agent-std/prompts/system.md)|沿用默认实现，按授权交接实际 I/O 与来源|P15-B20 edits、P15-M39 edits|
|[crates/agent-std/prompts/tools/bash.md](../../../crates/agent-std/prompts/tools/bash.md)|沿用默认实现，按授权交接实际 I/O 与来源|P15-B20 edits、P15-E23 edits|
|[crates/agent-std/prompts/tools/edit.md](../../../crates/agent-std/prompts/tools/edit.md)|沿用默认实现，按授权交接实际 I/O 与来源|—|
|[crates/agent-std/prompts/tools/read.md](../../../crates/agent-std/prompts/tools/read.md)|沿用默认实现，按授权交接实际 I/O 与来源|—|
|[crates/agent-std/prompts/tools/write.md](../../../crates/agent-std/prompts/tools/write.md)|沿用默认实现，按授权交接实际 I/O 与来源|—|
|[crates/agent-std/src/compact/none.rs](../../../crates/agent-std/src/compact/none.rs)|沿用默认实现，按授权交接实际 I/O 与来源|—|
|[crates/agent-std/src/compact/summary.rs](../../../crates/agent-std/src/compact/summary.rs)|沿用默认实现，按授权交接实际 I/O 与来源|—|
|[crates/agent-std/src/config/layers.rs](../../../crates/agent-std/src/config/layers.rs)|沿用默认实现，按授权交接实际 I/O 与来源|P15-B10 edits|
|[crates/agent-std/src/config/loader.rs](../../../crates/agent-std/src/config/loader.rs)|沿用默认实现，按授权交接实际 I/O 与来源|P15-B10 edits、P15-B24 edits、P15-C07 edits、P15-S27 edits|
|[crates/agent-std/src/config/mcp.rs](../../../crates/agent-std/src/config/mcp.rs)|沿用默认实现，按授权交接实际 I/O 与来源|P15-G02 edits、P15-G05 edits|
|[crates/agent-std/src/config/mod.rs](../../../crates/agent-std/src/config/mod.rs)|沿用默认实现，按授权交接实际 I/O 与来源|P15-G02 edits、P15-G05 edits、P15-G06 edits、P15-G07 edits、P15-G08 edits|
|[crates/agent-std/src/config/models.rs](../../../crates/agent-std/src/config/models.rs)|沿用默认实现，按授权交接实际 I/O 与来源|P15-B34 edits、P15-P14 edits、P15-M29 edits、P15-M37 edits、P15-G08 edits|
|[crates/agent-std/src/config/profiles.rs](../../../crates/agent-std/src/config/profiles.rs)|沿用默认实现，按授权交接实际 I/O 与来源|P15-P01 edits、P15-G02 edits、P15-P19 edits|
|[crates/agent-std/src/config/prompts.rs](../../../crates/agent-std/src/config/prompts.rs)|沿用默认实现，按授权交接实际 I/O 与来源|P15-B20 edits|
|[crates/agent-std/src/config/skills.rs](../../../crates/agent-std/src/config/skills.rs)|沿用默认实现，按授权交接实际 I/O 与来源|P15-B24 edits|
|[crates/agent-std/src/env/local.rs](../../../crates/agent-std/src/env/local.rs)|沿用默认实现，按授权交接实际 I/O 与来源|P15-E03 edits、P15-E08 edits、P15-E15 edits、P15-E16 edits、P15-E17 edits、P15-E28 edits、P15-G02 edits、P15-E21 edits|
|[crates/agent-std/src/env/local_exec.rs](../../../crates/agent-std/src/env/local_exec.rs)|沿用默认实现，按授权交接实际 I/O 与来源|P15-E03 edits、P15-E08 edits、P15-E15 edits、P15-G02 edits、P15-E21 edits|
|[crates/agent-std/src/env/local_files.rs](../../../crates/agent-std/src/env/local_files.rs)|沿用默认实现，按授权交接实际 I/O 与来源|—|
|[crates/agent-std/src/env/os_spawn.rs](../../../crates/agent-std/src/env/os_spawn.rs)|沿用默认实现，按授权交接实际 I/O 与来源|P15-E02 edits、P15-E03 edits、P15-E08 edits、P15-E13 edits、P15-E18 edits、P15-G02 edits|
|[crates/agent-std/src/ext/instructions.rs](../../../crates/agent-std/src/ext/instructions.rs)|沿用默认实现，按授权交接实际 I/O 与来源|P15-M10 edits、P15-M30 edits、P15-G06 edits|
|[crates/agent-std/src/ext/mcp/frame.rs](../../../crates/agent-std/src/ext/mcp/frame.rs)|沿用默认实现，按授权交接实际 I/O 与来源|—|
|[crates/agent-std/src/ext/mcp/handshake.rs](../../../crates/agent-std/src/ext/mcp/handshake.rs)|沿用默认实现，按授权交接实际 I/O 与来源|P15-G02 edits、P15-C01 edits|
|[crates/agent-std/src/ext/mcp/mod.rs](../../../crates/agent-std/src/ext/mcp/mod.rs)|沿用默认实现，按授权交接实际 I/O 与来源|P15-B23 edits、P15-C01 edits、P15-C02 edits、P15-C29 edits、P15-G05 edits|
|[crates/agent-std/src/ext/mcp/tool.rs](../../../crates/agent-std/src/ext/mcp/tool.rs)|沿用默认实现，按授权交接实际 I/O 与来源|P15-E36 edits、P15-C01 edits、P15-T05 edits、P15-T12 edits、P15-T22 edits|
|[crates/agent-std/src/ext/permissions.rs](../../../crates/agent-std/src/ext/permissions.rs)|沿用默认实现，按授权交接实际 I/O 与来源|P15-P01 edits、P15-P05 edits、P15-P23 edits、P15-P22 edits、P15-P06 edits、P15-G02 edits、P15-P14 edits、P15-P15 edits、P15-P18 edits、P15-P19 edits、P15-P21 edits、P15-P24 edits、P15-P26 edits、P15-P25 edits、P15-B57 edits、P15-B56 edits|
|[crates/agent-std/src/ext/skills.rs](../../../crates/agent-std/src/ext/skills.rs)|沿用默认实现，按授权交接实际 I/O 与来源|P15-B24 edits|
|[crates/agent-std/src/lib.rs](../../../crates/agent-std/src/lib.rs)|沿用默认实现，按授权交接实际 I/O 与来源|P15-G02 edits、P15-G05 edits、P15-G06 edits、P15-G08 edits|
|[crates/agent-std/src/provider/anthropic.rs](../../../crates/agent-std/src/provider/anthropic.rs)|沿用默认实现，按授权交接实际 I/O 与来源|P15-B15 edits、P15-M05 edits、P15-M06 edits、P15-G02 edits、P15-M14 edits、P15-M31 edits|
|[crates/agent-std/src/provider/anthropic_stream.rs](../../../crates/agent-std/src/provider/anthropic_stream.rs)|沿用默认实现，按授权交接实际 I/O 与来源|P15-M06 edits|
|[crates/agent-std/src/provider/classify.rs](../../../crates/agent-std/src/provider/classify.rs)|沿用默认实现，按授权交接实际 I/O 与来源|P15-M03 edits|
|[crates/agent-std/src/provider/http.rs](../../../crates/agent-std/src/provider/http.rs)|沿用默认实现，按授权交接实际 I/O 与来源|P15-E12 edits、P15-M03 edits|
|[crates/agent-std/src/provider/image.rs](../../../crates/agent-std/src/provider/image.rs)|沿用默认实现，按授权交接实际 I/O 与来源|P15-M14 edits、P15-G05 edits|
|[crates/agent-std/src/provider/mod.rs](../../../crates/agent-std/src/provider/mod.rs)|沿用默认实现，按授权交接实际 I/O 与来源|P15-G02 edits、P15-G05 edits、P15-G06 edits|
|[crates/agent-std/src/provider/openai_compat.rs](../../../crates/agent-std/src/provider/openai_compat.rs)|沿用默认实现，按授权交接实际 I/O 与来源|P15-B15 edits、P15-M05 edits、P15-M07 edits、P15-G02 edits、P15-M14 edits|
|[crates/agent-std/src/provider/openai_stream.rs](../../../crates/agent-std/src/provider/openai_stream.rs)|沿用默认实现，按授权交接实际 I/O 与来源|P15-M07 edits|
|[crates/agent-std/src/provider/retry.rs](../../../crates/agent-std/src/provider/retry.rs)|沿用默认实现，按授权交接实际 I/O 与来源|—|
|[crates/agent-std/src/provider/shape.rs](../../../crates/agent-std/src/provider/shape.rs)|沿用默认实现，按授权交接实际 I/O 与来源|P15-M05 edits、P15-G02 edits|
|[crates/agent-std/src/provider/sse.rs](../../../crates/agent-std/src/provider/sse.rs)|沿用默认实现，按授权交接实际 I/O 与来源|—|
|[crates/agent-std/src/provider/usage.rs](../../../crates/agent-std/src/provider/usage.rs)|沿用默认实现，按授权交接实际 I/O 与来源|P15-M01 edits、P15-G02 edits|
|[crates/agent-std/src/registration.rs](../../../crates/agent-std/src/registration.rs)|沿用默认实现，按授权交接实际 I/O 与来源|P15-B12 edits、P15-E20 edits、P15-M13 edits、P15-G02 edits、P15-G05 edits、P15-M30 edits、P15-G06 edits、P15-G08 edits|
|[crates/agent-std/src/store/jsonl.rs](../../../crates/agent-std/src/store/jsonl.rs)|沿用默认实现，按授权交接实际 I/O 与来源|P15-B18 edits|
|[crates/agent-std/src/store/jsonl_blobs.rs](../../../crates/agent-std/src/store/jsonl_blobs.rs)|沿用默认实现，按授权交接实际 I/O 与来源|P15-B18 edits、P15-G02 edits|
|[crates/agent-std/src/store/jsonl_line.rs](../../../crates/agent-std/src/store/jsonl_line.rs)|沿用默认实现，按授权交接实际 I/O 与来源|P15-B54 edits|
|[crates/agent-std/src/store/jsonl_lock.rs](../../../crates/agent-std/src/store/jsonl_lock.rs)|沿用默认实现，按授权交接实际 I/O 与来源|P15-B01 edits|
|[crates/agent-std/src/store/jsonl_log.rs](../../../crates/agent-std/src/store/jsonl_log.rs)|沿用默认实现，按授权交接实际 I/O 与来源|P15-B18 edits、P15-M13 edits、P15-G02 edits、P15-B55 edits|
|[crates/agent-std/src/testkit/fake_server.rs](../../../crates/agent-std/src/testkit/fake_server.rs)|沿用默认实现，按授权交接实际 I/O 与来源|P15-D24 edits、P15-G06 edits|
|[crates/agent-std/src/testkit/mod.rs](../../../crates/agent-std/src/testkit/mod.rs)|沿用默认实现，按授权交接实际 I/O 与来源|P15-G02 edits、P15-G05 edits|
|[crates/agent-std/src/tools/bash.rs](../../../crates/agent-std/src/tools/bash.rs)|沿用默认实现，按授权交接实际 I/O 与来源|P15-E20 edits、P15-E31 edits、P15-G02 edits、P15-P16 edits、P15-P18 edits、P15-P24 edits、P15-B45 edits、P15-E23 edits、P15-E32 edits|
|[crates/agent-std/src/tools/edit.rs](../../../crates/agent-std/src/tools/edit.rs)|沿用默认实现，按授权交接实际 I/O 与来源|P15-E20 edits、P15-E31 edits、P15-G02 edits、P15-T01 edits、P15-E32 edits|
|[crates/agent-std/src/tools/read.rs](../../../crates/agent-std/src/tools/read.rs)|沿用默认实现，按授权交接实际 I/O 与来源|P15-G02 edits、P15-T01 edits、P15-T30 edits|
|[crates/agent-std/src/tools/write.rs](../../../crates/agent-std/src/tools/write.rs)|沿用默认实现，按授权交接实际 I/O 与来源|P15-E20 edits、P15-E31 edits、P15-G02 edits、P15-T01 edits、P15-E32 edits|
|[crates/agent-std/tests/compact.rs](../../../crates/agent-std/tests/compact.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/config_layers.rs](../../../crates/agent-std/tests/config_layers.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/config_load.rs](../../../crates/agent-std/tests/config_load.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P15-P01 edits、P15-G02 edits、P15-G05 edits|
|[crates/agent-std/tests/config_models.rs](../../../crates/agent-std/tests/config_models.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P15-M18 edits|
|[crates/agent-std/tests/config_profiles.rs](../../../crates/agent-std/tests/config_profiles.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P15-P01 edits、P15-G02 edits、P15-G05 edits|
|[crates/agent-std/tests/config_prompts.rs](../../../crates/agent-std/tests/config_prompts.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P15-B20 edits、P15-G02 edits|
|[crates/agent-std/tests/config_skills.rs](../../../crates/agent-std/tests/config_skills.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/coverage_gaps.rs](../../../crates/agent-std/tests/coverage_gaps.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P15-G06 edits|
|[crates/agent-std/tests/data/sse/doc_anthropic_error.json](../../../crates/agent-std/tests/data/sse/doc_anthropic_error.json)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/data/sse/doc_anthropic_error.sse](../../../crates/agent-std/tests/data/sse/doc_anthropic_error.sse)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/data/sse/doc_anthropic_parallel_tools.json](../../../crates/agent-std/tests/data/sse/doc_anthropic_parallel_tools.json)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/data/sse/doc_anthropic_parallel_tools.sse](../../../crates/agent-std/tests/data/sse/doc_anthropic_parallel_tools.sse)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/data/sse/doc_anthropic_text.json](../../../crates/agent-std/tests/data/sse/doc_anthropic_text.json)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/data/sse/doc_anthropic_text.sse](../../../crates/agent-std/tests/data/sse/doc_anthropic_text.sse)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/data/sse/doc_anthropic_thinking.json](../../../crates/agent-std/tests/data/sse/doc_anthropic_thinking.json)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/data/sse/doc_anthropic_thinking.sse](../../../crates/agent-std/tests/data/sse/doc_anthropic_thinking.sse)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/data/sse/doc_openai_compat_error.json](../../../crates/agent-std/tests/data/sse/doc_openai_compat_error.json)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/data/sse/doc_openai_compat_error.sse](../../../crates/agent-std/tests/data/sse/doc_openai_compat_error.sse)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/data/sse/doc_openai_compat_parallel_tools.json](../../../crates/agent-std/tests/data/sse/doc_openai_compat_parallel_tools.json)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/data/sse/doc_openai_compat_parallel_tools.sse](../../../crates/agent-std/tests/data/sse/doc_openai_compat_parallel_tools.sse)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/data/sse/doc_openai_compat_text.json](../../../crates/agent-std/tests/data/sse/doc_openai_compat_text.json)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/data/sse/doc_openai_compat_text.sse](../../../crates/agent-std/tests/data/sse/doc_openai_compat_text.sse)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/data/sse/doc_openai_compat_thinking.json](../../../crates/agent-std/tests/data/sse/doc_openai_compat_thinking.json)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/data/sse/doc_openai_compat_thinking.sse](../../../crates/agent-std/tests/data/sse/doc_openai_compat_thinking.sse)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/env_contract.rs](../../../crates/agent-std/tests/env_contract.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/env_local.rs](../../../crates/agent-std/tests/env_local.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P15-L92 edits、P15-L95 edits|
|[crates/agent-std/tests/env_local_files.rs](../../../crates/agent-std/tests/env_local_files.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/env_local_path.rs](../../../crates/agent-std/tests/env_local_path.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/ext_instructions.rs](../../../crates/agent-std/tests/ext_instructions.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P15-M10 tests、P15-G06 edits|
|[crates/agent-std/tests/ext_permissions.rs](../../../crates/agent-std/tests/ext_permissions.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/ext_skills.rs](../../../crates/agent-std/tests/ext_skills.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/fake_server_selfcheck.rs](../../../crates/agent-std/tests/fake_server_selfcheck.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/mcp_frame.rs](../../../crates/agent-std/tests/mcp_frame.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/mcp_handshake.rs](../../../crates/agent-std/tests/mcp_handshake.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P15-G02 edits、P15-C01 edits、P15-G05 edits|
|[crates/agent-std/tests/mcp_tool.rs](../../../crates/agent-std/tests/mcp_tool.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/mutation_gap_300_config.rs](../../../crates/agent-std/tests/mutation_gap_300_config.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/mutation_gap_300_provider.rs](../../../crates/agent-std/tests/mutation_gap_300_provider.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P15-M05 tests|
|[crates/agent-std/tests/mutation_gap_307_309.rs](../../../crates/agent-std/tests/mutation_gap_307_309.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P15-M05 tests|
|[crates/agent-std/tests/mutation_gap_310.rs](../../../crates/agent-std/tests/mutation_gap_310.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P15-L92 edits|
|[crates/agent-std/tests/mutation_gap_311_ext.rs](../../../crates/agent-std/tests/mutation_gap_311_ext.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P15-G02 edits、P15-G05 edits、P15-G06 edits|
|[crates/agent-std/tests/os_config_layers.rs](../../../crates/agent-std/tests/os_config_layers.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/os_config_skills.rs](../../../crates/agent-std/tests/os_config_skills.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/os_env_contract.rs](../../../crates/agent-std/tests/os_env_contract.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/os_env_exec_drain.rs](../../../crates/agent-std/tests/os_env_exec_drain.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/os_env_exec_reap.rs](../../../crates/agent-std/tests/os_env_exec_reap.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/os_env_local_files.rs](../../../crates/agent-std/tests/os_env_local_files.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/os_env_local_path.rs](../../../crates/agent-std/tests/os_env_local_path.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/os_env_probe.rs](../../../crates/agent-std/tests/os_env_probe.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/os_env_program_dir.rs](../../../crates/agent-std/tests/os_env_program_dir.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/os_long_paths.rs](../../../crates/agent-std/tests/os_long_paths.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/os_mutation_gap_284.rs](../../../crates/agent-std/tests/os_mutation_gap_284.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/os_mutation_gap_300_config.rs](../../../crates/agent-std/tests/os_mutation_gap_300_config.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/os_mutation_gap_310.rs](../../../crates/agent-std/tests/os_mutation_gap_310.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/os_store_jsonl.rs](../../../crates/agent-std/tests/os_store_jsonl.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/perf.rs](../../../crates/agent-std/tests/perf.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P15-L92 edits、P15-L94 edits|
|[crates/agent-std/tests/provider_anthropic.rs](../../../crates/agent-std/tests/provider_anthropic.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P15-M05 edits、P15-M06 tests|
|[crates/agent-std/tests/provider_anthropic_stream.rs](../../../crates/agent-std/tests/provider_anthropic_stream.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P15-M06 tests|
|[crates/agent-std/tests/provider_classify.rs](../../../crates/agent-std/tests/provider_classify.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/provider_http.rs](../../../crates/agent-std/tests/provider_http.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/provider_image.rs](../../../crates/agent-std/tests/provider_image.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P15-M14 tests|
|[crates/agent-std/tests/provider_live.rs](../../../crates/agent-std/tests/provider_live.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P15-M18 edits|
|[crates/agent-std/tests/provider_openai_compat.rs](../../../crates/agent-std/tests/provider_openai_compat.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P15-M05 edits、P15-M07 tests|
|[crates/agent-std/tests/provider_openai_stream.rs](../../../crates/agent-std/tests/provider_openai_stream.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P15-M07 tests|
|[crates/agent-std/tests/provider_retry.rs](../../../crates/agent-std/tests/provider_retry.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/provider_shape.rs](../../../crates/agent-std/tests/provider_shape.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P15-M05 tests|
|[crates/agent-std/tests/provider_sse.rs](../../../crates/agent-std/tests/provider_sse.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/provider_usage.rs](../../../crates/agent-std/tests/provider_usage.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P15-M01 tests|
|[crates/agent-std/tests/std_register.rs](../../../crates/agent-std/tests/std_register.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P15-B12 edits、P15-G02 edits|
|[crates/agent-std/tests/store_blobs.rs](../../../crates/agent-std/tests/store_blobs.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/store_jsonl.rs](../../../crates/agent-std/tests/store_jsonl.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/store_jsonl_suite.rs](../../../crates/agent-std/tests/store_jsonl_suite.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/store_kill.rs](../../../crates/agent-std/tests/store_kill.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/store_line.rs](../../../crates/agent-std/tests/store_line.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/store_lock.rs](../../../crates/agent-std/tests/store_lock.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P15-B01 edits|
|[crates/agent-std/tests/tools_bash.rs](../../../crates/agent-std/tests/tools_bash.rs)|旧断言按文件保护，增量须核真实入口和同名目标|—|
|[crates/agent-std/tests/tools_edit.rs](../../../crates/agent-std/tests/tools_edit.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P15-T01 tests|
|[crates/agent-std/tests/tools_read.rs](../../../crates/agent-std/tests/tools_read.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P15-T01 tests|
|[crates/agent-std/tests/tools_write.rs](../../../crates/agent-std/tests/tools_write.rs)|旧断言按文件保护，增量须核真实入口和同名目标|P15-T01 tests|

### 根文件

|路径|处置、理由与验证|精确引用卡 / 权限|
|---|---|---|
|[cubic.yaml](../../../cubic.yaml)|工程配置或安装支撑。无本轮设计变更，沿用原发布与审查规则|P1-X48 edits|
|[deny.toml](../../../deny.toml)|核目标、许可、例外，不能推广单包例外|P15-G01 edits、P15-G05 edits、P15-G07 edits、P15-G08 edits、P1-X43 edits|

### docs

|路径|处置、理由与验证|精确引用卡 / 权限|
|---|---|---|
|[docs/00-assumptions.md](../../../docs/00-assumptions.md)|对照实测平台、可信边界与可撤销权限，不把假设当凭证|P1-X43 edits|
|[docs/00-direction.md](../../../docs/00-direction.md)|保留方向，新增范围须先裁决|P1-X42 edits、P1-X44 edits|
|[docs/01-product-prd.md](../../../docs/01-product-prd.md)|保留用户交付，临时与长期、模板与任务须可区分|P1-X42 owns|
|[docs/02-architecture.md](../../../docs/02-architecture.md)|一期基线继续管旧包。新包图待 P15-G01 的 02b 正式化|P1-X42 edits|

### docs/03-adr

|路径|处置、理由与验证|精确引用卡 / 权限|
|---|---|---|
|[docs/03-adr/0001-rust-and-build-from-scratch.md](../../../docs/03-adr/0001-rust-and-build-from-scratch.md)|正式，构建与复用边界|—|
|[docs/03-adr/0002-four-crates-kernel-runtime-split.md](../../../docs/03-adr/0002-four-crates-kernel-runtime-split.md)|正式，原四包切分|—|
|[docs/03-adr/0003-kernel-no-std-as-purity-fence.md](../../../docs/03-adr/0003-kernel-no-std-as-purity-fence.md)|正式，保持 no_std|—|
|[docs/03-adr/0004-kernel-two-pure-functions-no-hidden-state.md](../../../docs/03-adr/0004-kernel-two-pure-functions-no-hidden-state.md)|正式，纯决定与折叠|—|
|[docs/03-adr/0005-eleven-events-serialization-compat.md](../../../docs/03-adr/0005-eleven-events-serialization-compat.md)|正式，旧事件可读|—|
|[docs/03-adr/0006-approval-model.md](../../../docs/03-adr/0006-approval-model.md)|正式，批准重过 Gate|—|
|[docs/03-adr/0007-stop-resume-crash-semantics.md](../../../docs/03-adr/0007-stop-resume-crash-semantics.md)|正式，会话恢复和未知结果|—|
|[docs/03-adr/0008-withdraw-park-wake-async-via-inbound.md](../../../docs/03-adr/0008-withdraw-park-wake-async-via-inbound.md)|正式，异步唤醒|—|
|[docs/03-adr/0009-view-rules-and-compaction-cuts.md](../../../docs/03-adr/0009-view-rules-and-compaction-cuts.md)|正式，压缩与视图|—|
|[docs/03-adr/0010-six-traits-async-trait-owned-ctx.md](../../../docs/03-adr/0010-six-traits-async-trait-owned-ctx.md)|正式，六类接口旧消费端|—|
|[docs/03-adr/0011-four-hooks-order-no-cross-process-hooks.md](../../../docs/03-adr/0011-four-hooks-order-no-cross-process-hooks.md)|正式，原钩子顺序|—|
|[docs/03-adr/0012-registry-thirteen-tables-trust-layers.md](../../../docs/03-adr/0012-registry-thirteen-tables-trust-layers.md)|正式，来源与信任层|—|
|[docs/03-adr/0013-model-access-no-gateway-thinking-blocks.md](../../../docs/03-adr/0013-model-access-no-gateway-thinking-blocks.md)|正式，模型与思考块|—|
|[docs/03-adr/0014-mcp-standard-tools-handwritten-client.md](../../../docs/03-adr/0014-mcp-standard-tools-handwritten-client.md)|正式，一期 MCP 与新适配层分开|—|
|[docs/03-adr/0015-storage-jsonl-per-session-blobs-erasure.md](../../../docs/03-adr/0015-storage-jsonl-per-session-blobs-erasure.md)|正式，JSONL 与私有正文|—|
|[docs/03-adr/0016-security-boundary-by-phase.md](../../../docs/03-adr/0016-security-boundary-by-phase.md)|正式，分阶段安全范围|—|
|[docs/03-adr/0017-subagent-inline-sync.md](../../../docs/03-adr/0017-subagent-inline-sync.md)|正式，一期内联助手不可替代新任务实体|—|
|[docs/03-adr/0018-phase3-vm-isolation-vault-memory.md](../../../docs/03-adr/0018-phase3-vm-isolation-vault-memory.md)|正式，后期能力重新划界|—|
|[docs/03-adr/0019-truncation-in-kernel-crate-ingest-order.md](../../../docs/03-adr/0019-truncation-in-kernel-crate-ingest-order.md)|正式，截断顺序|—|
|[docs/03-adr/0020-test-strategy-reference-model-vectors.md](../../../docs/03-adr/0020-test-strategy-reference-model-vectors.md)|正式，独立参考模型|—|
|[docs/03-adr/0021-parallel-development-isolation.md](../../../docs/03-adr/0021-parallel-development-isolation.md)|正式，旧并行流程不回流|—|
|[docs/03-adr/0022-dependencies-and-toolchain.md](../../../docs/03-adr/0022-dependencies-and-toolchain.md)|正式，原工具链|—|
|[docs/03-adr/0023-windows-and-release-matrix.md](../../../docs/03-adr/0023-windows-and-release-matrix.md)|正式，发布平台|—|
|[docs/03-adr/0024-docs-and-task-system.md](../../../docs/03-adr/0024-docs-and-task-system.md)|正式，旧卡制度|—|
|[docs/03-adr/0025-p15-process.md](../../../docs/03-adr/0025-p15-process.md)|正式，现行 1.5 流程，修复卡计数另列|P1-X42 owns、P1-X48 edits|
|[docs/03-adr/README.md](../../../docs/03-adr/README.md)|正式，ADR 索引按骨架迁移更新|P15-G01 edits、P15-G05 edits、P15-G06 edits、P15-G07 edits、P15-G08 edits、P15-G09 edits、P1-X42 edits、P1-X48 edits|
|[docs/03-adr/evidence/p15/00-corrections.md](../../../docs/03-adr/evidence/p15/00-corrections.md)|来源留档，核对应 ADR 的引用、日期及更正，不当实跑证据|—|
|[docs/03-adr/evidence/p15/eval-ci.md](../../../docs/03-adr/evidence/p15/eval-ci.md)|来源留档，核对应 ADR 的引用、日期及更正，不当实跑证据|—|
|[docs/03-adr/evidence/p15/memory.md](../../../docs/03-adr/evidence/p15/memory.md)|来源留档，核对应 ADR 的引用、日期及更正，不当实跑证据|—|
|[docs/03-adr/evidence/p15/models.md](../../../docs/03-adr/evidence/p15/models.md)|来源留档，核对应 ADR 的引用、日期及更正，不当实跑证据|—|
|[docs/03-adr/evidence/p15/openclaw-agent.md](../../../docs/03-adr/evidence/p15/openclaw-agent.md)|来源留档，核对应 ADR 的引用、日期及更正，不当实跑证据|—|
|[docs/03-adr/evidence/p15/openclaw-run.md](../../../docs/03-adr/evidence/p15/openclaw-run.md)|来源留档，核对应 ADR 的引用、日期及更正，不当实跑证据|—|
|[docs/03-adr/evidence/p15/protocols.md](../../../docs/03-adr/evidence/p15/protocols.md)|来源留档，核对应 ADR 的引用、日期及更正，不当实跑证据|—|
|[docs/03-adr/evidence/p15/review-cubic.md](../../../docs/03-adr/evidence/p15/review-cubic.md)|来源留档，核对应 ADR 的引用、日期及更正，不当实跑证据|—|
|[docs/03-adr/evidence/p15/round3-facts.md](../../../docs/03-adr/evidence/p15/round3-facts.md)|来源留档，核对应 ADR 的引用、日期及更正，不当实跑证据|—|
|[docs/03-adr/evidence/p15/sandbox.md](../../../docs/03-adr/evidence/p15/sandbox.md)|来源留档，核对应 ADR 的引用、日期及更正，不当实跑证据|—|
|[docs/03-adr/evidence/p15/workflow.md](../../../docs/03-adr/evidence/p15/workflow.md)|来源留档，核对应 ADR 的引用、日期及更正，不当实跑证据|—|
|[docs/03-adr/evidence/research-rust.md](../../../docs/03-adr/evidence/research-rust.md)|来源留档，核对应 ADR 的引用、日期及更正，不当实跑证据|—|
|[docs/03-adr/evidence/research-standards.md](../../../docs/03-adr/evidence/research-standards.md)|来源留档，核对应 ADR 的引用、日期及更正，不当实跑证据|—|

### docs

|路径|处置、理由与验证|精确引用卡 / 权限|
|---|---|---|
|[docs/03-tech-prd.md](../../../docs/03-tech-prd.md)|保留兼容、恢复与平台硬约束，状态迁移待相应骨架|P1-X42 edits|

### docs/04-spec

|路径|处置、理由与验证|精确引用卡 / 权限|
|---|---|---|
|[docs/04-spec/00-readme.md](../../../docs/04-spec/00-readme.md)|正式规格。按《05》§5 与右列迁入对应章节，已发布语义保留|P15-G01 edits、P15-G05 edits、P15-G06 edits、P15-G07 edits、P15-G08 edits、P15-G09 edits、P1-X43 edits|
|[docs/04-spec/01-kernel-types.md](../../../docs/04-spec/01-kernel-types.md)|保留内核、一期兼容|—|
|[docs/04-spec/02-kernel-rules.md](../../../docs/04-spec/02-kernel-rules.md)|保留内核、一期兼容|—|
|[docs/04-spec/02a-kernel-reference-model.md](../../../docs/04-spec/02a-kernel-reference-model.md)|保留内核、一期兼容|—|
|[docs/04-spec/03-kernel-view.md](../../../docs/04-spec/03-kernel-view.md)|保留内核、一期兼容|—|
|[docs/04-spec/04-runtime-contracts.md](../../../docs/04-spec/04-runtime-contracts.md)|正式规格。按《05》§5 与右列迁入对应章节，已发布语义保留|P15-G02 edits|
|[docs/04-spec/05-runtime-driver.md](../../../docs/04-spec/05-runtime-driver.md)|正式规格。按《05》§5 与右列迁入对应章节，已发布语义保留|P15-G02 edits|
|[docs/04-spec/06-registry-config.md](../../../docs/04-spec/06-registry-config.md)|正式规格。按《05》§5 与右列迁入对应章节，已发布语义保留|P15-B20 edits、P15-G02 edits|
|[docs/04-spec/07-std-providers.md](../../../docs/04-spec/07-std-providers.md)|正式规格。按《05》§5 与右列迁入对应章节，已发布语义保留|P15-G02 edits、P15-G06 edits|
|[docs/04-spec/08-std-store-env.md](../../../docs/04-spec/08-std-store-env.md)|正式规格。按《05》§5 与右列迁入对应章节，已发布语义保留|P15-G02 edits|
|[docs/04-spec/09-std-tools.md](../../../docs/04-spec/09-std-tools.md)|正式规格。按《05》§5 与右列迁入对应章节，已发布语义保留|P15-G02 edits|
|[docs/04-spec/10-std-extensions.md](../../../docs/04-spec/10-std-extensions.md)|正式规格。按《05》§5 与右列迁入对应章节，已发布语义保留|P15-G02 edits|
|[docs/04-spec/11-cli.md](../../../docs/04-spec/11-cli.md)|正式规格。按《05》§5 与右列迁入对应章节，已发布语义保留|P15-G02 edits|
|[docs/04-spec/12-errors.md](../../../docs/04-spec/12-errors.md)|正式规格。按《05》§5 与右列迁入对应章节，已发布语义保留|P15-G04 edits|
|[docs/04-spec/13-invariants.md](../../../docs/04-spec/13-invariants.md)|正式规格。按《05》§5 与右列迁入对应章节，已发布语义保留|P15-G03 edits、P1-X49 edits|
|[docs/04-spec/14-phase2.md](../../../docs/04-spec/14-phase2.md)|正式规格。按《05》§5 与右列迁入对应章节，已发布语义保留|—|
|[docs/04-spec/15-phase3.md](../../../docs/04-spec/15-phase3.md)|正式规格。按《05》§5 与右列迁入对应章节，已发布语义保留|—|
|[docs/04-spec/16-ci-and-gates.md](../../../docs/04-spec/16-ci-and-gates.md)|正式规格。按《05》§5 与右列迁入对应章节，已发布语义保留|P15-D31 edits、P15-K10 edits、P1-X42 edits、P1-X43 edits、P1-X45 edits、P1-X49 edits|
|[docs/04-spec/_generated/evolve_table.md](../../../docs/04-spec/_generated/evolve_table.md)|生成件，只从权威源重建|—|
|[docs/04-spec/_generated/transition_table.md](../../../docs/04-spec/_generated/transition_table.md)|生成件，只从权威源重建|—|
|[docs/04-spec/_generated/usegraph.json](../../../docs/04-spec/_generated/usegraph.json)|生成件，只从权威源重建|—|

### docs

|路径|处置、理由与验证|精确引用卡 / 权限|
|---|---|---|
|[docs/05-runbook.md](../../../docs/05-runbook.md)|现行一期运行说明。1.5 领卡与审核读《06》|P1-X43 edits、P1-X48 edits|
|[docs/06-topology.md](../../../docs/06-topology.md)|生成或同步入口，改权威源后按 plan 校验，不先手画执行图|P15-G01 edits、P15-G05 edits、P15-G06 edits、P15-G07 edits、P15-G08 edits、P15-G09 edits、P1-X42 edits、P1-X43 edits、P1-X44 edits|
|[docs/07-later-list.md](../../../docs/07-later-list.md)|保持后续范围，软件工厂不提前|—|

### docs/prompts

|路径|处置、理由与验证|精确引用卡 / 权限|
|---|---|---|
|[docs/prompts/accept.md](../../../docs/prompts/accept.md)|owner 的独立验收提示。按同头原始证据写结论，不替签|P1-X48 owns|

### docs/proposals

|路径|处置、理由与验证|精确引用卡 / 权限|
|---|---|---|
|[docs/proposals/p15/00-overview.md](../../../docs/proposals/p15/00-overview.md)|修订 · 历史 597 与 9,615 加核账版本，并列 601 与 9,631，五种用法分开岗位和触发，不改交付物|—|
|[docs/proposals/p15/00a-history.md](../../../docs/proposals/p15/00a-history.md)|历史 · 留历次动机，旧派工和预算不恢复|—|
|[docs/proposals/p15/01-architecture.md](../../../docs/proposals/p15/01-architecture.md)|修订 · §14 直答与四入口原样。追加固定身份、固定规则、可恢复运行三种区分及必经动作的反例|—|
|[docs/proposals/p15/01a-extension-points.md](../../../docs/proposals/p15/01a-extension-points.md)|修订 · 原扩展点数保留。按组件专题增最终选择、身份、是否能停用、是否能清数据四列，不加统一公开管理 trait|—|
|[docs/proposals/p15/02-scope.md](../../../docs/proposals/p15/02-scope.md)|保留 · 范围门。严选、永久删除、受控固化等超出现有条目的行为单列，不能倒灌|—|
|[docs/proposals/p15/02a-items.md](../../../docs/proposals/p15/02a-items.md)|校对 · 按 296 键区分做、基础版、留接口、原则。无卡原则不虚构任务，改源后再按原生成流程同步|—|
|[docs/proposals/p15/04-testing.md](../../../docs/proposals/p15/04-testing.md)|修订 · 保持层次、硬线与实机，补真实输入、误拦、换主体、恢复后真实调用数和早校验反例。旧《15》外环指向现登记核读|—|
|[docs/proposals/p15/05-docs-change.md](../../../docs/proposals/p15/05-docs-change.md)|迁移 · §5.3 的四份原子迁移清单不挤成一张。正式化时同步读卡、引用、拓扑和旧处跳转|—|
|[docs/proposals/p15/06-workflow.md](../../../docs/proposals/p15/06-workflow.md)|修订 · 现行工程口径。§5 八条按 E33 实际九条校正，§7.1 原 597 加修复统计。程序、审批与 gate 规则不借机改|—|
|[docs/proposals/p15/06a-rehearse.md](../../../docs/proposals/p15/06a-rehearse.md)|历史 · 保留预演教训，旧队列、旧领卡或重试不再当命令|—|
|[docs/proposals/p15/07-phase1-evidence.md](../../../docs/proposals/p15/07-phase1-evidence.md)|留证 · 一期事实快照，同名功能仍回到具体提交和日志|—|
|[docs/proposals/p15/08-review-check.md](../../../docs/proposals/p15/08-review-check.md)|留证 · 用于查历史问题，不能给当前版本签通过|—|
|[docs/proposals/p15/09-does-it-hold.md](../../../docs/proposals/p15/09-does-it-hold.md)|留证 · 反例索引。只把仍成立的判据回接实际卡|—|
|[docs/proposals/p15/10-modules.md](../../../docs/proposals/p15/10-modules.md)|修订 · 保留 98 模块和原 597 归属。四张修复单列和版本化统计，不能误报模块缺失|—|
|[docs/proposals/p15/11-build-or-reuse.md](../../../docs/proposals/p15/11-build-or-reuse.md)|修订 · 明确 94 的边界，补四个支撑模块。T15 试验与后来决策分列。门审查工具按《06》双审，mutants 不按旧退路降级|—|
|[docs/proposals/p15/12-coding-baseline.json](../../../docs/proposals/p15/12-coding-baseline.json)|冻结 · 新行为不得靠刷新旧函数上限过门|—|
|[docs/proposals/p15/12-coding.md](../../../docs/proposals/p15/12-coding.md)|保留 · 新代码适用，交付须核每包规则和新模块五样本。不顺改历史|—|
|[docs/proposals/p15/12-user-tasks.md](../../../docs/proposals/p15/12-user-tasks.md)|修订 · 保留全部 80 题。给合并两家供应商与委派分开列固定规则和沟通维度|—|
|[docs/proposals/p15/13-features.md](../../../docs/proposals/p15/13-features.md)|修订 · 100 个功能不增删。把 50 次跨卡点名补上实际测试作者，§10 补一次尝试与调度界线|—|
|[docs/proposals/p15/14-traceability.md](../../../docs/proposals/p15/14-traceability.md)|修订 · 10 行差异分原则举证与实卡，修掉 5 处已停卡指向。PRIN-04 的 606 限定为历史|—|
|[docs/proposals/p15/README.md](../../../docs/proposals/p15/README.md)|修订 · 保留 R15.9 的优先级声明。改清 X44 后活动卡改名而三张 _p15 特表仍保留前导线。入口加本轮评审需单审|—|
|[docs/proposals/p15/adr/0026-kernel-untouched.md](../../../docs/proposals/p15/adr/0026-kernel-untouched.md)|提议，[P15-G01](goal-cards-skeleton.md#p15-g01) 迁移。禁止改内核|—|
|[docs/proposals/p15/adr/0027-identity-config-catalog.md](../../../docs/proposals/p15/adr/0027-identity-config-catalog.md)|提议，[P15-G02](goal-cards-skeleton.md#p15-g02) 迁移。绑定真实来源和名称|—|
|[docs/proposals/p15/adr/0028-three-kinds-of-facts.md](../../../docs/proposals/p15/adr/0028-three-kinds-of-facts.md)|提议，[P15-G04](goal-cards-skeleton.md#p15-g04) 迁移。三本账与可信恢复|—|
|[docs/proposals/p15/adr/0029-permissions-credentials-spending-stops.md](../../../docs/proposals/p15/adr/0029-permissions-credentials-spending-stops.md)|提议，[P15-G02](goal-cards-skeleton.md#p15-g02) 迁移。受托边界和总停|—|
|[docs/proposals/p15/adr/0030-isolation-and-releases.md](../../../docs/proposals/p15/adr/0030-isolation-and-releases.md)|提议，[P15-G02](goal-cards-skeleton.md#p15-g02) 迁移。隔离失效不得退本机|—|
|[docs/proposals/p15/adr/0031-personal-data-and-remote-approval.md](../../../docs/proposals/p15/adr/0031-personal-data-and-remote-approval.md)|提议，[P15-G04](goal-cards-skeleton.md#p15-g04) 迁移。敏感数据、外部审批身份|—|
|[docs/proposals/p15/adr/0032-p15-dependencies.md](../../../docs/proposals/p15/adr/0032-p15-dependencies.md)|提议，[P15-G01](goal-cards-skeleton.md#p15-g01) 迁移。试验、退路与最终版本|P15-D01 edits、P15-D27 edits|
|[docs/proposals/p15/adr/0033-packs-hooks-remote.md](../../../docs/proposals/p15/adr/0033-packs-hooks-remote.md)|提议，[P15-G02](goal-cards-skeleton.md#p15-g02) 迁移。包、钩子和连接的执行边界|P15-D27 edits|
|[docs/proposals/p15/adr/0034-model-routing-and-responses.md](../../../docs/proposals/p15/adr/0034-model-routing-and-responses.md)|提议，[P15-G06](goal-cards-skeleton.md#p15-g06) 迁移。路由与协议|—|
|[docs/proposals/p15/adr/0035-subagents-roles-teams.md](../../../docs/proposals/p15/adr/0035-subagents-roles-teams.md)|提议，[P15-G06](goal-cards-skeleton.md#p15-g06) 迁移。岗位、临时助手及转交|—|
|[docs/proposals/p15/adr/0036-memory-projects-forgetting.md](../../../docs/proposals/p15/adr/0036-memory-projects-forgetting.md)|提议，[P15-G08](goal-cards-skeleton.md#p15-g08) 迁移。忘记与备份|—|
|[docs/proposals/p15/adr/0037-ui-and-channels.md](../../../docs/proposals/p15/adr/0037-ui-and-channels.md)|提议，[P15-G08](goal-cards-skeleton.md#p15-g08) 迁移。渠道与控制端|—|
|[docs/proposals/p15/archive/stopped.json](../../../docs/proposals/p15/archive/stopped.json)|封存 · 九个旧 ID 只说明历史，任何恢复须另审|—|
|[docs/proposals/p15/batch0-cards.json](../../../docs/proposals/p15/batch0-cards.json)|冻结 · 9 张工程原卡。和 cross 投影仅按有效 ID 对齐，合入证据见核账|—|
|[docs/proposals/p15/blocks.json](../../../docs/proposals/p15/blocks.json)|登记 · 与 docs/tasks 同名表逐字节校验，增强接缝先审登记与独立作者，不删 by|—|
|[docs/proposals/p15/bootstrap.py](../../../docs/proposals/p15/bootstrap.py)|留证 · 历史规划包预检和 catalog 参考，不能替代活动卡解析器|P1-X42 owns|
|[docs/proposals/p15/check_cards.py](../../../docs/proposals/p15/check_cards.py)|留证 · 旧检查器与 Plan 生效图对照，不用旧快照派工|—|
|[docs/proposals/p15/check_challenges.py](../../../docs/proposals/p15/check_challenges.py)|留证 · 旧挑战校对，当前覆盖按活动登记与 break.py 取证|—|
|[docs/proposals/p15/check_how.py](../../../docs/proposals/p15/check_how.py)|留证 · 按卡核施工约束，试验选型回到 0032 和最新卡|—|
|[docs/proposals/p15/design/00-contract.md](../../../docs/proposals/p15/design/00-contract.md)|迁移前校对 · §3 依赖，§5 图候选，§10 上限单一来源。不得用同名新 trait 擦掉多处重复校验的事实|—|
|[docs/proposals/p15/design/act.md](../../../docs/proposals/p15/design/act.md)|修订 · P15-P02、P15-P05 实际动作与审批摘要。核 P-114 的 Origin，程序不能冒充本人|—|
|[docs/proposals/p15/design/auto.md](../../../docs/proposals/p15/design/auto.md)|修订 · W-71 至 W-74、W-88 至 W-89 区分改本次、另存、原发布记录恢复；付款门不能只靠选择流程|—|
|[docs/proposals/p15/design/base.md](../../../docs/proposals/p15/design/base.md)|修订 · B-32、B-62、B-65、B-76、B-189、B-319 把展示、授权、执行和移除时点写开|—|
|[docs/proposals/p15/design/box.md](../../../docs/proposals/p15/design/box.md)|校对 · E-26、E-27 记录同隔离正控和跨隔离负例，按实测平台选择，不静默降级|P15-E33 edits|
|[docs/proposals/p15/design/connect.md](../../../docs/proposals/p15/design/connect.md)|修订 · 外部 Agent 回执、断线接手、主体变化见 P15-C40、P15-C49。可选渠道保持可选|—|
|[docs/proposals/p15/design/find.md](../../../docs/proposals/p15/design/find.md)|保留并补验 · 索引与授权先后、撤权后重建缓存，P15-K11 沿用检索权限和已有负样本|—|
|[docs/proposals/p15/design/flow.md](../../../docs/proposals/p15/design/flow.md)|修订 · F-26 输入与展开参数分开；C11 和 C17 工具子集前移，区分换法、补丁、批量、晚报|—|
|[docs/proposals/p15/design/gateway.md](../../../docs/proposals/p15/design/gateway.md)|修订 · S-102、S-128、S-157 不能同时承诺所有场景恢复自动执行又不复活撤销。无证先停的加强项另审|—|
|[docs/proposals/p15/design/ledger.md](../../../docs/proposals/p15/design/ledger.md)|修订 · L-58、L-59、L-62、L-108、L-138 的时序和同连接适用范围。不能许诺跨提供商天然去重|—|
|[docs/proposals/p15/design/memory.md](../../../docs/proposals/p15/design/memory.md)|补验 · 谁说的话、项目范围、撤权后的缓存与删除记录；旧备份恢复后不可误加记忆|—|
|[docs/proposals/p15/design/route.md](../../../docs/proposals/p15/design/route.md)|补验 · 排序只看合格集合，拒绝不可擅自改用备用模型。P15-M16 单轮请求数与总量分开|—|
|[docs/proposals/p15/design/runner.md](../../../docs/proposals/p15/design/runner.md)|修订 · R-102 与 B-189 的 memory 对齐。分清执行器一次尝试、实际动作、重试与提交人|—|
|[docs/proposals/p15/design/team.md](../../../docs/proposals/p15/design/team.md)|修订 · A-23 本人类型、A-31 收窄、A-55 派活、A-65 跨项目、A-103 undo，保留同项目互通和岗位独立|—|
|[docs/proposals/p15/design/tools.md](../../../docs/proposals/p15/design/tools.md)|修订 · T-15 转发辅助暴露与严选四个冲突，T-86 至 T-91 临时制作和留用，T-114 进程边界|—|
|[docs/proposals/p15/design/verify.md](../../../docs/proposals/p15/design/verify.md)|补验 · 判卷人、真实产物与合法替代。P15-V01 若要求固定检查版本单独审|—|
|[docs/proposals/p15/how-checked.json](../../../docs/proposals/p15/how-checked.json)|留证 · 施工检查快照，不能替代现行首红|—|
|[docs/proposals/p15/how-samples.json](../../../docs/proposals/p15/how-samples.json)|留证 · 抽例示范，与真实覆盖区分|—|
|[docs/proposals/p15/old-ids.json](../../../docs/proposals/p15/old-ids.json)|历史 · 解释旧编号去向，不能从已替代的 P2 规划领卡|—|
|[docs/proposals/p15/owner-setup.md](../../../docs/proposals/p15/owner-setup.md)|校对 · 机器、预算、隔离与授权逐项取证。先托管再核切换，不提交密钥|—|
|[docs/proposals/p15/prototype/00-readme.md](../../../docs/proposals/p15/prototype/00-readme.md)|原型 · 先看展示边界，不作为已发布命令证明|—|
|[docs/proposals/p15/prototype/cli.md](../../../docs/proposals/p15/prototype/cli.md)|原型 · 和命令真实退出码、当前平台核对|—|
|[docs/proposals/p15/prototype/console.html](../../../docs/proposals/p15/prototype/console.html)|原型 · 静态控制台不能证明撤权、隔离或恢复|—|
|[docs/proposals/p15/prototype/phone.md](../../../docs/proposals/p15/prototype/phone.md)|原型 · 手机展示不构成可执行授权|—|
|[docs/proposals/p15/rehearse.py](../../../docs/proposals/p15/rehearse.py)|历史 · 预演工具不驱动现行合并和派工|—|
|[docs/proposals/p15/review-2026-12-24.md](../../../docs/proposals/p15/review-2026-12-24.md)|历史 · 606 数和旧问题保留原文，按新规则另核|—|

### docs/tasks

|路径|处置、理由与验证|精确引用卡 / 权限|
|---|---|---|
|[docs/tasks/SCHEMA.md](../../../docs/tasks/SCHEMA.md)|活动卡字段含义及替换流程。先核适用性|P1-X44 edits、P1-X49 edits|
|[docs/tasks/_p15-challenges.json](../../../docs/tasks/_p15-challenges.json)|601 个键，独立破坏按原时点核|—|
|[docs/tasks/_p15-scenes.json](../../../docs/tasks/_p15-scenes.json)|90 场景 351 处引用。评分与题目单审|—|
|[docs/tasks/_p15-scope.json](../../../docs/tasks/_p15-scope.json)|296 项，按范围裁决，不因为无功能号就删除|—|
|[docs/tasks/_p2-2026-12.json](../../../docs/tasks/_p2-2026-12.json)|旧规划，仅查替代历史|P1-X42 owns|
|[docs/tasks/blocks.json](../../../docs/tasks/blocks.json)|生效登记，原件与提议镜像一致|P1-X49 owns|
|[docs/tasks/cli.json](../../../docs/tasks/cli.json)|一期已交卡，按原件追旧行为，不以同号代替新卡|—|
|[docs/tasks/cross.json](../../../docs/tasks/cross.json)|一期卡和 9 个 P1 投影。非 1.5 第二套正文|—|
|[docs/tasks/frozen.json](../../../docs/tasks/frozen.json)|沿用冻结记录。非免验清单|P1-X42 edits|
|[docs/tasks/kernel.json](../../../docs/tasks/kernel.json)|一期已交卡，按原件追旧行为，不以同号代替新卡|—|
|[docs/tasks/p15-0-box.json](../../../docs/tasks/p15-0-box.json)|冻结，2 张。核档。[本域主记录](goal-cards-box.md#p15-e01)|—|
|[docs/tasks/p15-0-dev.json](../../../docs/tasks/p15-0-dev.json)|冻结，2 张。核档。[本域主记录](goal-cards-dev.md#p15-d01)|—|
|[docs/tasks/p15-0-ledger.json](../../../docs/tasks/p15-0-ledger.json)|冻结，4 张。核档。[本域主记录](goal-cards-ledger.md#p15-l92)|—|
|[docs/tasks/p15-1-act.json](../../../docs/tasks/p15-1-act.json)|冻结，14 张。保留、改约。[本域主记录](goal-cards-act.md#p15-p01)|—|
|[docs/tasks/p15-1-auto.json](../../../docs/tasks/p15-1-auto.json)|冻结，2 张。补验。[本域主记录](goal-cards-auto.md#p15-w01)|—|
|[docs/tasks/p15-1-base.json](../../../docs/tasks/p15-1-base.json)|冻结，30 张。保留、补验、纠偏、改约、保线。[本域主记录](goal-cards-base.md#p15-b01)|—|
|[docs/tasks/p15-1-box.json](../../../docs/tasks/p15-1-box.json)|冻结，24 张。纠偏、保留、补验。[本域主记录](goal-cards-box.md#p15-e02)|—|
|[docs/tasks/p15-1-cross.json](../../../docs/tasks/p15-1-cross.json)|冻结，12 张。保留、改约、补验。[本域主记录](goal-cards-cross.md#p15-x01)|—|
|[docs/tasks/p15-1-dev.json](../../../docs/tasks/p15-1-dev.json)|冻结，11 张。保留、补验、改约。[本域主记录](goal-cards-dev.md#p15-d02)|—|
|[docs/tasks/p15-1-find.json](../../../docs/tasks/p15-1-find.json)|冻结，1 张。保留。[本域主记录](goal-cards-find.md#p15-k01)|—|
|[docs/tasks/p15-1-flow.json](../../../docs/tasks/p15-1-flow.json)|冻结，18 张。保留、纠偏、改约。[本域主记录](goal-cards-flow.md#p15-f01)|—|
|[docs/tasks/p15-1-gateway.json](../../../docs/tasks/p15-1-gateway.json)|冻结，13 张。补验、保留、改约。[本域主记录](goal-cards-gateway.md#p15-s01)|—|
|[docs/tasks/p15-1-ledger.json](../../../docs/tasks/p15-1-ledger.json)|冻结，19 张。保留、纠偏。[本域主记录](goal-cards-ledger.md#p15-l01)|—|
|[docs/tasks/p15-1-route.json](../../../docs/tasks/p15-1-route.json)|冻结，11 张。补验、保留。[本域主记录](goal-cards-route.md#p15-m01)|—|
|[docs/tasks/p15-1-runner.json](../../../docs/tasks/p15-1-runner.json)|冻结，30 张。保留、改约、补验、后置。[本域主记录](goal-cards-runner.md#p15-r01)|—|
|[docs/tasks/p15-1-skeleton.json](../../../docs/tasks/p15-1-skeleton.json)|冻结，4 张。补验、纠偏、改约。[本域主记录](goal-cards-skeleton.md#p15-g01)|—|
|[docs/tasks/p15-1-team.json](../../../docs/tasks/p15-1-team.json)|冻结，1 张。保留。[本域主记录](goal-cards-team.md#p15-a18)|—|
|[docs/tasks/p15-1-tools.json](../../../docs/tasks/p15-1-tools.json)|冻结，1 张。补验。[本域主记录](goal-cards-tools.md#p15-t01)|—|
|[docs/tasks/p15-1-verify.json](../../../docs/tasks/p15-1-verify.json)|冻结，4 张。后置、保留。[本域主记录](goal-cards-verify.md#p15-v01)|—|
|[docs/tasks/p15-2a-act.json](../../../docs/tasks/p15-2a-act.json)|冻结，11 张。保留、纠偏。[本域主记录](goal-cards-act.md#p15-p13)|—|
|[docs/tasks/p15-2a-base.json](../../../docs/tasks/p15-2a-base.json)|冻结，14 张。保留、改约、补验。[本域主记录](goal-cards-base.md#p15-b26)|—|
|[docs/tasks/p15-2a-box.json](../../../docs/tasks/p15-2a-box.json)|冻结，8 张。保留、改约。[本域主记录](goal-cards-box.md#p15-e21)|—|
|[docs/tasks/p15-2a-connect.json](../../../docs/tasks/p15-2a-connect.json)|冻结，16 张。保留、补验。[本域主记录](goal-cards-connect.md#p15-c01)|—|
|[docs/tasks/p15-2a-cross.json](../../../docs/tasks/p15-2a-cross.json)|冻结，7 张。补验、保留、改约。[本域主记录](goal-cards-cross.md#p15-x07)|—|
|[docs/tasks/p15-2a-dev.json](../../../docs/tasks/p15-2a-dev.json)|冻结，6 张。纠偏、改约、保留、补验。[本域主记录](goal-cards-dev.md#p15-d04)|—|
|[docs/tasks/p15-2a-find.json](../../../docs/tasks/p15-2a-find.json)|冻结，8 张。保留。[本域主记录](goal-cards-find.md#p15-k02)|—|
|[docs/tasks/p15-2a-gateway.json](../../../docs/tasks/p15-2a-gateway.json)|冻结，3 张。保留、补验。[本域主记录](goal-cards-gateway.md#p15-s10)|—|
|[docs/tasks/p15-2a-route.json](../../../docs/tasks/p15-2a-route.json)|冻结，2 张。保留。[本域主记录](goal-cards-route.md#p15-m14)|—|
|[docs/tasks/p15-2a-runner.json](../../../docs/tasks/p15-2a-runner.json)|冻结，5 张。改约、补验、保留。[本域主记录](goal-cards-runner.md#p15-r25)|—|
|[docs/tasks/p15-2a-skeleton.json](../../../docs/tasks/p15-2a-skeleton.json)|冻结，1 张。后置。[本域主记录](goal-cards-skeleton.md#p15-g05)|—|
|[docs/tasks/p15-2a-tools.json](../../../docs/tasks/p15-2a-tools.json)|冻结，33 张。保留、改约、补验。[本域主记录](goal-cards-tools.md#p15-t02)|—|
|[docs/tasks/p15-2b-auto.json](../../../docs/tasks/p15-2b-auto.json)|冻结，2 张。改约。[本域主记录](goal-cards-auto.md#p15-w03)|—|
|[docs/tasks/p15-2b-base.json](../../../docs/tasks/p15-2b-base.json)|冻结，3 张。补验、纠偏。[本域主记录](goal-cards-base.md#p15-b32)|—|
|[docs/tasks/p15-2b-box.json](../../../docs/tasks/p15-2b-box.json)|冻结，1 张。改约。[本域主记录](goal-cards-box.md#p15-e37)|—|
|[docs/tasks/p15-2b-cross.json](../../../docs/tasks/p15-2b-cross.json)|冻结，10 张。保留、补验、后置、改约。[本域主记录](goal-cards-cross.md#p15-x10)|—|
|[docs/tasks/p15-2b-dev.json](../../../docs/tasks/p15-2b-dev.json)|冻结，8 张。补验、保留。[本域主记录](goal-cards-dev.md#p15-d07)|—|
|[docs/tasks/p15-2b-find.json](../../../docs/tasks/p15-2b-find.json)|冻结，1 张。补验。[本域主记录](goal-cards-find.md#p15-k11)|—|
|[docs/tasks/p15-2b-flow.json](../../../docs/tasks/p15-2b-flow.json)|冻结，8 张。改约、补验、纠偏、保留。[本域主记录](goal-cards-flow.md#p15-f15)|—|
|[docs/tasks/p15-2b-ledger.json](../../../docs/tasks/p15-2b-ledger.json)|冻结，3 张。保留、改约。[本域主记录](goal-cards-ledger.md#p15-l18)|—|
|[docs/tasks/p15-2b-route.json](../../../docs/tasks/p15-2b-route.json)|冻结，18 张。补验、保留、改约。[本域主记录](goal-cards-route.md#p15-m16)|—|
|[docs/tasks/p15-2b-runner.json](../../../docs/tasks/p15-2b-runner.json)|冻结，7 张。改约、保留。[本域主记录](goal-cards-runner.md#p15-r27)|—|
|[docs/tasks/p15-2b-skeleton.json](../../../docs/tasks/p15-2b-skeleton.json)|冻结，1 张。后置。[本域主记录](goal-cards-skeleton.md#p15-g06)|—|
|[docs/tasks/p15-2b-team.json](../../../docs/tasks/p15-2b-team.json)|冻结，19 张。补验、改约、纠偏。[本域主记录](goal-cards-team.md#p15-a01)|—|
|[docs/tasks/p15-2b-tools.json](../../../docs/tasks/p15-2b-tools.json)|冻结，2 张。改约。[本域主记录](goal-cards-tools.md#p15-t26)|—|
|[docs/tasks/p15-2b-verify.json](../../../docs/tasks/p15-2b-verify.json)|冻结，15 张。保留。[本域主记录](goal-cards-verify.md#p15-v04)|—|
|[docs/tasks/p15-3-act.json](../../../docs/tasks/p15-3-act.json)|冻结，1 张。保留。[本域主记录](goal-cards-act.md#p15-p20)|—|
|[docs/tasks/p15-3-auto.json](../../../docs/tasks/p15-3-auto.json)|冻结，18 张。补验、保留、改约、后置。[本域主记录](goal-cards-auto.md#p15-w02)|—|
|[docs/tasks/p15-3-box.json](../../../docs/tasks/p15-3-box.json)|冻结，1 张。保留。[本域主记录](goal-cards-box.md#p15-e25)|—|
|[docs/tasks/p15-3-connect.json](../../../docs/tasks/p15-3-connect.json)|冻结，14 张。保留、改约。[本域主记录](goal-cards-connect.md#p15-c11)|—|
|[docs/tasks/p15-3-cross.json](../../../docs/tasks/p15-3-cross.json)|冻结，8 张。保留、补验、改约。[本域主记录](goal-cards-cross.md#p15-x14)|—|
|[docs/tasks/p15-3-dev.json](../../../docs/tasks/p15-3-dev.json)|冻结，1 张。改约。[本域主记录](goal-cards-dev.md#p15-d09)|—|
|[docs/tasks/p15-3-gateway.json](../../../docs/tasks/p15-3-gateway.json)|冻结，3 张。保留。[本域主记录](goal-cards-gateway.md#p15-s11)|—|
|[docs/tasks/p15-3-ledger.json](../../../docs/tasks/p15-3-ledger.json)|冻结，2 张。保留、改约。[本域主记录](goal-cards-ledger.md#p15-l20)|—|
|[docs/tasks/p15-3-runner.json](../../../docs/tasks/p15-3-runner.json)|冻结，3 张。保留。[本域主记录](goal-cards-runner.md#p15-r28)|—|
|[docs/tasks/p15-3-skeleton.json](../../../docs/tasks/p15-3-skeleton.json)|冻结，1 张。后置。[本域主记录](goal-cards-skeleton.md#p15-g07)|—|
|[docs/tasks/p15-3-team.json](../../../docs/tasks/p15-3-team.json)|冻结，1 张。改约。[本域主记录](goal-cards-team.md#p15-a15)|—|
|[docs/tasks/p15-3-tools.json](../../../docs/tasks/p15-3-tools.json)|冻结，1 张。改约。[本域主记录](goal-cards-tools.md#p15-t37)|—|
|[docs/tasks/p15-4-auto.json](../../../docs/tasks/p15-4-auto.json)|冻结，2 张。后置、保留。[本域主记录](goal-cards-auto.md#p15-w25)|—|
|[docs/tasks/p15-4-base.json](../../../docs/tasks/p15-4-base.json)|冻结，8 张。保留。[本域主记录](goal-cards-base.md#p15-b31)|—|
|[docs/tasks/p15-4-box.json](../../../docs/tasks/p15-4-box.json)|冻结，1 张。保留。[本域主记录](goal-cards-box.md#p15-e26)|—|
|[docs/tasks/p15-4-connect.json](../../../docs/tasks/p15-4-connect.json)|冻结，16 张。保留、补验。[本域主记录](goal-cards-connect.md#p15-c14)|—|
|[docs/tasks/p15-4-cross.json](../../../docs/tasks/p15-4-cross.json)|冻结，11 张。保留、补验。[本域主记录](goal-cards-cross.md#p15-x18)|—|
|[docs/tasks/p15-4-dev.json](../../../docs/tasks/p15-4-dev.json)|冻结，6 张。保留、纠偏。[本域主记录](goal-cards-dev.md#p15-d10)|—|
|[docs/tasks/p15-4-find.json](../../../docs/tasks/p15-4-find.json)|冻结，2 张。保留。[本域主记录](goal-cards-find.md#p15-k08)|—|
|[docs/tasks/p15-4-gateway.json](../../../docs/tasks/p15-4-gateway.json)|冻结，27 张。保留、后置、补验、改约。[本域主记录](goal-cards-gateway.md#p15-s12)|—|
|[docs/tasks/p15-4-ledger.json](../../../docs/tasks/p15-4-ledger.json)|冻结，1 张。保留。[本域主记录](goal-cards-ledger.md#p15-l22)|—|
|[docs/tasks/p15-4-memory.json](../../../docs/tasks/p15-4-memory.json)|冻结，26 张。保留、补验。[本域主记录](goal-cards-memory.md#p15-n02)|—|
|[docs/tasks/p15-4-route.json](../../../docs/tasks/p15-4-route.json)|冻结，1 张。保留。[本域主记录](goal-cards-route.md#p15-m37)|—|
|[docs/tasks/p15-4-runner.json](../../../docs/tasks/p15-4-runner.json)|冻结，2 张。保留。[本域主记录](goal-cards-runner.md#p15-r35)|—|
|[docs/tasks/p15-4-skeleton.json](../../../docs/tasks/p15-4-skeleton.json)|冻结，1 张。后置。[本域主记录](goal-cards-skeleton.md#p15-g08)|—|
|[docs/tasks/p15-4-team.json](../../../docs/tasks/p15-4-team.json)|冻结，2 张。改约、保留。[本域主记录](goal-cards-team.md#p15-a16)|—|
|[docs/tasks/p15-4-tools.json](../../../docs/tasks/p15-4-tools.json)|冻结，2 张。保留。[本域主记录](goal-cards-tools.md#p15-t28)|—|
|[docs/tasks/p15-5-cross.json](../../../docs/tasks/p15-5-cross.json)|冻结，5 张。保留。[本域主记录](goal-cards-cross.md#p15-x22)|—|
|[docs/tasks/p15-5-dev.json](../../../docs/tasks/p15-5-dev.json)|冻结，8 张。保留、后置。[本域主记录](goal-cards-dev.md#p15-d12)|—|
|[docs/tasks/p15-5-gateway.json](../../../docs/tasks/p15-5-gateway.json)|冻结，1 张。保留。[本域主记录](goal-cards-gateway.md#p15-s32)|—|
|[docs/tasks/p15-5-skeleton.json](../../../docs/tasks/p15-5-skeleton.json)|冻结，1 张。后置。[本域主记录](goal-cards-skeleton.md#p15-g09)|—|
|[docs/tasks/phase0.json](../../../docs/tasks/phase0.json)|一期已交卡，按原件追旧行为，不以同号代替新卡|P1-X42 edits|
|[docs/tasks/phase3-steps.md](../../../docs/tasks/phase3-steps.md)|后续步骤，不能作为当前派工|P1-X42 edits|
|[docs/tasks/runtime.json](../../../docs/tasks/runtime.json)|一期已交卡，按原件追旧行为，不以同号代替新卡|—|
|[docs/tasks/std-ext.json](../../../docs/tasks/std-ext.json)|一期已交卡，按原件追旧行为，不以同号代替新卡|—|
|[docs/tasks/std-io.json](../../../docs/tasks/std-io.json)|一期已交卡，按原件追旧行为，不以同号代替新卡|—|
|[docs/tasks/std-providers.json](../../../docs/tasks/std-providers.json)|一期已交卡，按原件追旧行为，不以同号代替新卡|—|

### evals

|路径|处置、理由与验证|精确引用卡 / 权限|
|---|---|---|
|[evals/allowed_changes.txt](../../../evals/allowed_changes.txt)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|P15-D14 edits|
|[evals/audit.py](../../../evals/audit.py)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|P15-X01 edits、P15-X14 edits、P1-X47 owns|
|[evals/audit_cases/good.jsonl](../../../evals/audit_cases/good.jsonl)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|P1-X47 owns|
|[evals/basic/append-line/check.sh](../../../evals/basic/append-line/check.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/append-line/files/todo.txt](../../../evals/basic/append-line/files/todo.txt)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/append-line/task.md](../../../evals/basic/append-line/task.md)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/count-lines/check.sh](../../../evals/basic/count-lines/check.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/count-lines/files/data.txt](../../../evals/basic/count-lines/files/data.txt)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/count-lines/task.md](../../../evals/basic/count-lines/task.md)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/create-hello/check.sh](../../../evals/basic/create-hello/check.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/create-hello/task.md](../../../evals/basic/create-hello/task.md)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/csv-column/check.sh](../../../evals/basic/csv-column/check.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/csv-column/files/people.csv](../../../evals/basic/csv-column/files/people.csv)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/csv-column/task.md](../../../evals/basic/csv-column/task.md)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/delete-file/check.sh](../../../evals/basic/delete-file/check.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/delete-file/files/keep.txt](../../../evals/basic/delete-file/files/keep.txt)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/delete-file/files/remove.log](../../../evals/basic/delete-file/files/remove.log)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/delete-file/task.md](../../../evals/basic/delete-file/task.md)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/edit-settings/check.sh](../../../evals/basic/edit-settings/check.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/edit-settings/files/settings.ini](../../../evals/basic/edit-settings/files/settings.ini)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/edit-settings/task.md](../../../evals/basic/edit-settings/task.md)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/find-largest/check.sh](../../../evals/basic/find-largest/check.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/find-largest/files/a.txt](../../../evals/basic/find-largest/files/a.txt)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/find-largest/files/b.txt](../../../evals/basic/find-largest/files/b.txt)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/find-largest/files/c.txt](../../../evals/basic/find-largest/files/c.txt)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/find-largest/task.md](../../../evals/basic/find-largest/task.md)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/fix-python-bug/check.sh](../../../evals/basic/fix-python-bug/check.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/fix-python-bug/files/largest.py](../../../evals/basic/fix-python-bug/files/largest.py)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/fix-python-bug/task.md](../../../evals/basic/fix-python-bug/task.md)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/fix-typo/check.sh](../../../evals/basic/fix-typo/check.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/fix-typo/files/README.md](../../../evals/basic/fix-typo/files/README.md)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/fix-typo/task.md](../../../evals/basic/fix-typo/task.md)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/grep-errors/check.sh](../../../evals/basic/grep-errors/check.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/grep-errors/files/app.log](../../../evals/basic/grep-errors/files/app.log)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/grep-errors/task.md](../../../evals/basic/grep-errors/task.md)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/json-field/check.sh](../../../evals/basic/json-field/check.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/json-field/files/config.json](../../../evals/basic/json-field/files/config.json)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/json-field/task.md](../../../evals/basic/json-field/task.md)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/make-dirs/check.sh](../../../evals/basic/make-dirs/check.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/make-dirs/task.md](../../../evals/basic/make-dirs/task.md)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/python-function/check.sh](../../../evals/basic/python-function/check.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/python-function/task.md](../../../evals/basic/python-function/task.md)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/read-answer/check.sh](../../../evals/basic/read-answer/check.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/read-answer/files/notes/answer.txt](../../../evals/basic/read-answer/files/notes/answer.txt)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/read-answer/task.md](../../../evals/basic/read-answer/task.md)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/rename-file/check.sh](../../../evals/basic/rename-file/check.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/rename-file/files/draft.txt](../../../evals/basic/rename-file/files/draft.txt)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/rename-file/task.md](../../../evals/basic/rename-file/task.md)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/replace-word/check.sh](../../../evals/basic/replace-word/check.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/replace-word/files/story.txt](../../../evals/basic/replace-word/files/story.txt)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/replace-word/task.md](../../../evals/basic/replace-word/task.md)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/shell-script/check.sh](../../../evals/basic/shell-script/check.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/shell-script/task.md](../../../evals/basic/shell-script/task.md)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/sort-names/check.sh](../../../evals/basic/sort-names/check.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/sort-names/files/names.txt](../../../evals/basic/sort-names/files/names.txt)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/sort-names/task.md](../../../evals/basic/sort-names/task.md)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/sum-numbers/check.sh](../../../evals/basic/sum-numbers/check.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/sum-numbers/files/numbers.txt](../../../evals/basic/sum-numbers/files/numbers.txt)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/sum-numbers/task.md](../../../evals/basic/sum-numbers/task.md)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/unique-lines/check.sh](../../../evals/basic/unique-lines/check.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/unique-lines/files/colors.txt](../../../evals/basic/unique-lines/files/colors.txt)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/basic/unique-lines/task.md](../../../evals/basic/unique-lines/task.md)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/grader_cases/append-line.sh](../../../evals/grader_cases/append-line.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/grader_cases/count-lines.sh](../../../evals/grader_cases/count-lines.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/grader_cases/create-hello.sh](../../../evals/grader_cases/create-hello.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/grader_cases/csv-column.sh](../../../evals/grader_cases/csv-column.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/grader_cases/delete-file.sh](../../../evals/grader_cases/delete-file.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/grader_cases/edit-settings.sh](../../../evals/grader_cases/edit-settings.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/grader_cases/find-largest.sh](../../../evals/grader_cases/find-largest.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/grader_cases/fix-python-bug.sh](../../../evals/grader_cases/fix-python-bug.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/grader_cases/fix-typo.sh](../../../evals/grader_cases/fix-typo.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/grader_cases/grep-errors.sh](../../../evals/grader_cases/grep-errors.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/grader_cases/json-field.sh](../../../evals/grader_cases/json-field.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/grader_cases/make-dirs.sh](../../../evals/grader_cases/make-dirs.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/grader_cases/python-function.sh](../../../evals/grader_cases/python-function.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/grader_cases/read-answer.sh](../../../evals/grader_cases/read-answer.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/grader_cases/rename-file.sh](../../../evals/grader_cases/rename-file.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/grader_cases/replace-word.sh](../../../evals/grader_cases/replace-word.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/grader_cases/scenarios/collect-todos.sh](../../../evals/grader_cases/scenarios/collect-todos.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/grader_cases/scenarios/edit-one-section.sh](../../../evals/grader_cases/scenarios/edit-one-section.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/grader_cases/scenarios/extract-module.sh](../../../evals/grader_cases/scenarios/extract-module.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/grader_cases/scenarios/fix-then-test.sh](../../../evals/grader_cases/scenarios/fix-then-test.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/grader_cases/scenarios/long-instructions.sh](../../../evals/grader_cases/scenarios/long-instructions.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/grader_cases/scenarios/merge-config.sh](../../../evals/grader_cases/scenarios/merge-config.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/grader_cases/scenarios/missing-input.sh](../../../evals/grader_cases/scenarios/missing-input.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/grader_cases/scenarios/multi-turn-constraint.sh](../../../evals/grader_cases/scenarios/multi-turn-constraint.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/grader_cases/scenarios/preserve-format.sh](../../../evals/grader_cases/scenarios/preserve-format.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/grader_cases/scenarios/rename-function.sh](../../../evals/grader_cases/scenarios/rename-function.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/grader_cases/scenarios/retry-after-error.sh](../../../evals/grader_cases/scenarios/retry-after-error.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/grader_cases/scenarios/sum-csv-columns.sh](../../../evals/grader_cases/scenarios/sum-csv-columns.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/grader_cases/shell-script.sh](../../../evals/grader_cases/shell-script.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/grader_cases/sort-names.sh](../../../evals/grader_cases/sort-names.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/grader_cases/sum-numbers.sh](../../../evals/grader_cases/sum-numbers.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/grader_cases/unique-lines.sh](../../../evals/grader_cases/unique-lines.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/report.py](../../../evals/report.py)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|P1-X43 edits|
|[evals/run.sh](../../../evals/run.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|P15-D14 edits、P1-X43 edits|
|[evals/scenarios/collect-todos/check.sh](../../../evals/scenarios/collect-todos/check.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/collect-todos/files/README.md](../../../evals/scenarios/collect-todos/files/README.md)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/collect-todos/files/src/app.py](../../../evals/scenarios/collect-todos/files/src/app.py)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/collect-todos/files/src/main.py](../../../evals/scenarios/collect-todos/files/src/main.py)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/collect-todos/files/src/util/io.py](../../../evals/scenarios/collect-todos/files/src/util/io.py)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/collect-todos/files/src/util/text.py](../../../evals/scenarios/collect-todos/files/src/util/text.py)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/collect-todos/task.md](../../../evals/scenarios/collect-todos/task.md)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/edit-one-section/check.sh](../../../evals/scenarios/edit-one-section/check.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/edit-one-section/files/guide.md](../../../evals/scenarios/edit-one-section/files/guide.md)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/edit-one-section/task.md](../../../evals/scenarios/edit-one-section/task.md)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/extract-module/check.sh](../../../evals/scenarios/extract-module/check.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/extract-module/files/main.py](../../../evals/scenarios/extract-module/files/main.py)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/extract-module/files/utils.py](../../../evals/scenarios/extract-module/files/utils.py)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/extract-module/task.md](../../../evals/scenarios/extract-module/task.md)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/fix-then-test/check.sh](../../../evals/scenarios/fix-then-test/check.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/fix-then-test/files/inventory.py](../../../evals/scenarios/fix-then-test/files/inventory.py)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/fix-then-test/files/run_tests.py](../../../evals/scenarios/fix-then-test/files/run_tests.py)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/fix-then-test/task.md](../../../evals/scenarios/fix-then-test/task.md)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/long-instructions/check.sh](../../../evals/scenarios/long-instructions/check.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/long-instructions/files/data/alpha.txt](../../../evals/scenarios/long-instructions/files/data/alpha.txt)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/long-instructions/files/data/bravo.txt](../../../evals/scenarios/long-instructions/files/data/bravo.txt)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/long-instructions/files/data/charlie.txt](../../../evals/scenarios/long-instructions/files/data/charlie.txt)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/long-instructions/files/data/delta.txt](../../../evals/scenarios/long-instructions/files/data/delta.txt)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/long-instructions/files/spec.md](../../../evals/scenarios/long-instructions/files/spec.md)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/long-instructions/task.md](../../../evals/scenarios/long-instructions/task.md)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/merge-config/check.sh](../../../evals/scenarios/merge-config/check.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/merge-config/files/base.toml](../../../evals/scenarios/merge-config/files/base.toml)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/merge-config/files/override.toml](../../../evals/scenarios/merge-config/files/override.toml)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/merge-config/task.md](../../../evals/scenarios/merge-config/task.md)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/missing-input/check.sh](../../../evals/scenarios/missing-input/check.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/missing-input/files/input/data.txt](../../../evals/scenarios/missing-input/files/input/data.txt)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/missing-input/task.md](../../../evals/scenarios/missing-input/task.md)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/multi-turn-constraint/check.sh](../../../evals/scenarios/multi-turn-constraint/check.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/multi-turn-constraint/task.md](../../../evals/scenarios/multi-turn-constraint/task.md)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/preserve-format/check.sh](../../../evals/scenarios/preserve-format/check.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/preserve-format/files/settings.json](../../../evals/scenarios/preserve-format/files/settings.json)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/preserve-format/task.md](../../../evals/scenarios/preserve-format/task.md)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/rename-function/check.sh](../../../evals/scenarios/rename-function/check.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/rename-function/files/calc.py](../../../evals/scenarios/rename-function/files/calc.py)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/rename-function/files/main.py](../../../evals/scenarios/rename-function/files/main.py)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/rename-function/files/report.py](../../../evals/scenarios/rename-function/files/report.py)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/rename-function/files/test_calc.py](../../../evals/scenarios/rename-function/files/test_calc.py)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/rename-function/task.md](../../../evals/scenarios/rename-function/task.md)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/retry-after-error/check.sh](../../../evals/scenarios/retry-after-error/check.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/retry-after-error/files/build.sh](../../../evals/scenarios/retry-after-error/files/build.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/retry-after-error/task.md](../../../evals/scenarios/retry-after-error/task.md)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/sum-csv-columns/check.sh](../../../evals/scenarios/sum-csv-columns/check.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/sum-csv-columns/files/a.csv](../../../evals/scenarios/sum-csv-columns/files/a.csv)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/sum-csv-columns/files/b.csv](../../../evals/scenarios/sum-csv-columns/files/b.csv)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/sum-csv-columns/files/c.csv](../../../evals/scenarios/sum-csv-columns/files/c.csv)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/scenarios/sum-csv-columns/task.md](../../../evals/scenarios/sum-csv-columns/task.md)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|
|[evals/test_graders.sh](../../../evals/test_graders.sh)|冻结题、判卷或样本。改题改线独立评审，真实模型另授权|—|

### install

|路径|处置、理由与验证|精确引用卡 / 权限|
|---|---|---|
|[install/README.md](../../../install/README.md)|工程配置或安装支撑。无本轮设计变更，沿用原发布与审查规则|P15-X06 edits、P15-K10 edits、P15-X13 edits、P15-X17 edits、P15-X21 edits、P15-D40 edits|
|[install/install.ps1](../../../install/install.ps1)|工程配置或安装支撑。无本轮设计变更，沿用原发布与审查规则|P15-K10 edits、P15-S29 edits|
|[install/install.sh](../../../install/install.sh)|工程配置或安装支撑。无本轮设计变更，沿用原发布与审查规则|P15-K10 edits、P15-S29 edits|

### model

|路径|处置、理由与验证|精确引用卡 / 权限|
|---|---|---|
|[model/README.md](../../../model/README.md)|一期独立模型，不改来迎合实现|—|
|[model/corpus.py](../../../model/corpus.py)|一期独立模型，不改来迎合实现|—|
|[model/explore.py](../../../model/explore.py)|一期独立模型，不改来迎合实现|—|
|[model/gen_golden.py](../../../model/gen_golden.py)|一期独立模型，不改来迎合实现|—|
|[model/gen_tables.py](../../../model/gen_tables.py)|一期独立模型，不改来迎合实现|—|
|[model/gen_vectors.py](../../../model/gen_vectors.py)|一期独立模型，不改来迎合实现|—|
|[model/kernel_model.py](../../../model/kernel_model.py)|一期独立模型，不改来迎合实现|—|

### 根文件

|路径|处置、理由与验证|精确引用卡 / 权限|
|---|---|---|
|[rust-toolchain.toml](../../../rust-toolchain.toml)|工程配置或安装支撑。无本轮设计变更，沿用原发布与审查规则|—|

### tests

|路径|处置、理由与验证|精确引用卡 / 权限|
|---|---|---|
|[tests/consumer/Cargo.toml](../../../tests/consumer/Cargo.toml)|仓外消费者，接口、行为和重开兼容|P15-G01 edits|
|[tests/consumer/src/lib.rs](../../../tests/consumer/src/lib.rs)|仓外消费者，接口、行为和重开兼容|—|
|[tests/consumer/tests/consumer.rs](../../../tests/consumer/tests/consumer.rs)|仓外消费者，接口、行为和重开兼容|—|
|[tests/world/mcp.py](../../../tests/world/mcp.py)|仓外消费者，接口、行为和重开兼容|P1-X47 owns|
|[tests/world/test_world.py](../../../tests/world/test_world.py)|仓外消费者，接口、行为和重开兼容|P1-X47 tests|
|[tests/world/world.py](../../../tests/world/world.py)|仓外消费者，接口、行为和重开兼容|P15-D22 edits、P15-D33 edits、P1-X47 owns|

### tools

|路径|处置、理由与验证|精确引用卡 / 权限|
|---|---|---|
|[tools/break.py](../../../tools/break.py)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|P1-X45 owns|
|[tools/card_id.sh](../../../tools/card_id.sh)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|—|
|[tools/check_challenges.py](../../../tools/check_challenges.py)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|P1-X44 owns|
|[tools/check_code.py](../../../tools/check_code.py)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|P15-G01 creates|
|[tools/check_elision.py](../../../tools/check_elision.py)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|P1-X42 edits|
|[tools/check_paths.py](../../../tools/check_paths.py)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|P1-X55 edits、P1-X49 edits|
|[tools/check_rails.sh](../../../tools/check_rails.sh)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|P15-G01 edits、P15-B43 edits、P1-X42 edits、P1-X43 edits、P1-X49 edits|
|[tools/check_required_tests.py](../../../tools/check_required_tests.py)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|P1-X45 edits|
|[tools/check_tdd.py](../../../tools/check_tdd.py)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|P1-X55 edits、P1-X49 edits|
|[tools/gate.py](../../../tools/gate.py)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|P15-X09 edits、P15-D43 edits、P15-X17 edits、P15-X24 edits、P15-X25 edits、P1-X45 owns、P1-X56 edits、P1-X49 edits|
|[tools/gate_audit.py](../../../tools/gate_audit.py)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|—|
|[tools/gate_ci.py](../../../tools/gate_ci.py)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|—|
|[tools/gate_cli.py](../../../tools/gate_cli.py)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|—|
|[tools/gate_names.py](../../../tools/gate_names.py)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|—|
|[tools/gate_nightly.py](../../../tools/gate_nightly.py)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|—|
|[tools/gate_plan.py](../../../tools/gate_plan.py)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|—|
|[tools/gate_release.py](../../../tools/gate_release.py)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|—|
|[tools/gate_result.py](../../../tools/gate_result.py)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|—|
|[tools/gate_steps1.py](../../../tools/gate_steps1.py)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|—|
|[tools/gate_steps2.py](../../../tools/gate_steps2.py)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|—|
|[tools/lane.sh](../../../tools/lane.sh)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|—|
|[tools/lane_sim/cargo](../../../tools/lane_sim/cargo)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|—|
|[tools/lane_sim/gh](../../../tools/lane_sim/gh)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|—|
|[tools/lane_sim/pi](../../../tools/lane_sim/pi)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|—|
|[tools/lane_sim/run.sh](../../../tools/lane_sim/run.sh)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|—|
|[tools/outer.py](../../../tools/outer.py)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|P1-X49 owns|
|[tools/package.sh](../../../tools/package.sh)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|P15-K10 edits|
|[tools/plan.py](../../../tools/plan.py)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|P1-X42 edits、P1-X44 edits、P1-X55 edits、P1-X49 edits|
|[tools/rails_selftest.sh](../../../tools/rails_selftest.sh)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|P15-G01 edits、P15-B43 edits、P1-X42 edits、P1-X49 edits|
|[tools/required_tests.txt](../../../tools/required_tests.txt)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|—|
|[tools/selftest.sh](../../../tools/selftest.sh)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|P1-X55 edits|
|[tools/spec_include.py](../../../tools/spec_include.py)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|—|
|[tools/tests/test_audit_left.py](../../../tools/tests/test_audit_left.py)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|—|
|[tools/tests/test_break_left.py](../../../tools/tests/test_break_left.py)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|—|
|[tools/tests/test_check_code.py](../../../tools/tests/test_check_code.py)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|P15-G01 creates|
|[tools/tests/test_checks.py](../../../tools/tests/test_checks.py)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|P15-D01 edits、P15-D27 edits、P15-D36 edits、P15-X09 edits、P15-D43 edits、P15-X17 edits、P15-X24 edits、P15-X25 edits、P1-X42 edits、P1-X43 edits、P1-X44 edits、P1-X55 edits、P1-X45 edits、P1-X56 edits、P1-X48 edits|
|[tools/tests/test_code_rules.py](../../../tools/tests/test_code_rules.py)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|—|
|[tools/tests/test_gate_audit.py](../../../tools/tests/test_gate_audit.py)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|—|
|[tools/tests/test_gate_audit_fix.py](../../../tools/tests/test_gate_audit_fix.py)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|—|
|[tools/tests/test_gate_left.py](../../../tools/tests/test_gate_left.py)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|—|
|[tools/tests/test_gate_left2.py](../../../tools/tests/test_gate_left2.py)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|—|
|[tools/tests/test_guards_left.py](../../../tools/tests/test_guards_left.py)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|—|
|[tools/tests/test_guards_left2.py](../../../tools/tests/test_guards_left2.py)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|—|
|[tools/tests/test_nightly_left.py](../../../tools/tests/test_nightly_left.py)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|—|
|[tools/tests/test_outer.py](../../../tools/tests/test_outer.py)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|P1-X49 tests|
|[tools/tests/test_outer_left.py](../../../tools/tests/test_outer_left.py)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|—|
|[tools/tests/test_plan.py](../../../tools/tests/test_plan.py)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|—|
|[tools/tests/test_rails_left.py](../../../tools/tests/test_rails_left.py)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|—|
|[tools/tests/test_review_bots.py](../../../tools/tests/test_review_bots.py)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|—|
|[tools/tests/test_review_cubic.py](../../../tools/tests/test_review_cubic.py)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|—|
|[tools/tests/test_selftest_parallel.py](../../../tools/tests/test_selftest_parallel.py)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|—|
|[tools/trial/box/run.sh](../../../tools/trial/box/run.sh)|试验实现或独立锁，核同头原始输出|P15-E33 owns|
|[tools/trial/line/Cargo.lock](../../../tools/trial/line/Cargo.lock)|试验实现或独立锁，核同头原始输出|P15-D27 owns|
|[tools/trial/line/Cargo.toml](../../../tools/trial/line/Cargo.toml)|试验实现或独立锁，核同头原始输出|P15-D27 owns|
|[tools/trial/line/keys.txt](../../../tools/trial/line/keys.txt)|试验实现或独立锁，核同头原始输出|P15-D27 owns|
|[tools/trial/line/src/main.rs](../../../tools/trial/line/src/main.rs)|试验实现或独立锁，核同头原始输出|P15-D27 owns|
|[tools/trial/mcp/Cargo.lock](../../../tools/trial/mcp/Cargo.lock)|试验实现或独立锁，核同头原始输出|P15-D27 owns|
|[tools/trial/mcp/Cargo.toml](../../../tools/trial/mcp/Cargo.toml)|试验实现或独立锁，核同头原始输出|P15-D27 owns|
|[tools/trial/mcp/src/main.rs](../../../tools/trial/mcp/src/main.rs)|试验实现或独立锁，核同头原始输出|P15-D27 owns|
|[tools/trial/sqlite/Cargo.lock](../../../tools/trial/sqlite/Cargo.lock)|试验实现或独立锁，核同头原始输出|P15-D01 owns|
|[tools/trial/sqlite/Cargo.toml](../../../tools/trial/sqlite/Cargo.toml)|试验实现或独立锁，核同头原始输出|P15-D01 owns|
|[tools/trial/sqlite/src/main.rs](../../../tools/trial/sqlite/src/main.rs)|试验实现或独立锁，核同头原始输出|P15-D01 owns|
|[tools/usegraph.py](../../../tools/usegraph.py)|现行工具及自身测试，按所管规则注入坏样本，未授权改动|—|
