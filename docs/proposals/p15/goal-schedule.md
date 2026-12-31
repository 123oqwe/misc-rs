# 排期 · 从放行到发布的两张图

[首页](goal.md) · [批零](goal-baseline.md) · [执行与自举](goal-execute.md) · [全卡入口](goal-index.md)

**建议保留批名与发布承诺，在原批内先准备。** 批零先收尾，准备只包括裁决和独立的非功能改规 PR。没有产品代码抢跑期。原图在完美顺序下能避过一些错序，不能靠它证明任意合法顺序都能交付。

|选择|批零与批 1|2A / 2B|3 / 4 / 5|关键路径、代价和退出|
|---|---|---|---|---|
|原样执行|即便取得批零验收，仍有机会把批准后的检查错写成执行前的最后检查。出错字段的检查在消费者后面|发布和导入可能各写一次校验|岗位与恢复各猜一套授权来历，末批才发现联不起来|产品下界 78 张。维持原卡成本最低，返工点在三个骨架，不能直接建议领卡|
|**推荐，批内准备**|清批零。分开裁决最小契约，P15-G01 只定边界，P15-G02/P15-G03 彼此不共写，P15-G04 接两个口；校验前移到 P15-F06|P15-G05 在 P15-X06 之后，P15-G06 等 P15-G05。P15-B47、P15-W04 共享同一检查。P15-F19 做剩余检查和前移保护|P15-G07 等两门，P15-W17 验导出。P15-G08 接恢复与撤权。P15-G09 接证据，P15-D40 冻包，P15-X24、P15-X25 不降线|卡移动 0，新增 0，删 0，硬边增删均为 0。准备 PR 有真实审查成本，八道模拟没有额外波次。未采纳的可选强约束不用写进旧版本|
|另插一批（不采）|若在批零与 1 间插准备批，准入仍要批零通过，若拆出四骨架，要另定阶段、门及空壳可交付版本，退出须证明旧调用、文档迁移、三平台和授权回放|所有外环登记、首次到期、块片层次、版本基线随重算，不能直接把骨架搬走|下游门引用、阶段列表、claims、CI、变异、夜间、Claude 结论、SPEC、登记生成和回退都要协调|同样四个节点至少三轮，额外门无独立产品价值。仅当有独立 SDK 版本及维护承诺才重开。若立项先改 ADR 0025、《06》、plan 与 schema、gate 和脚本，再迁移原卡和证据，失败整组退至旧门|

## 图的重算与可以推翻的地方

基线见[证据](goal-baseline.md)。在仓库外按 [Plan](../../../tools/plan.py#L459) 读活动集，按集合并边。显式 after 共 1,857 次引用。fix 只走显式项。普通卡叠本批骨架、骨架接上批门、终门收同批非可选。2B 依 P15-G06 的明文，3 依两门。引用外环的消费者要计入可在 CI 兑现的 by。p15_deps 取同批 by 中靠后的供给者接正文（P15-X01 有专门例外），再跑 [registry_body_deps](../../../tools/plan.py#L328) 的逐条修正。late、on、已绿状态与候选作业仍须单核。freezes 是打包和复验边界，不能把一次排程当冻结。P15-L92 至 P15-L95 不回写历史产品门。

|全图|节点|去重直接边|只用于展示的传递约简|剩余最长链|八道 / 四道（必做）|含选做八道|
|---|---:|---:|---:|---:|---:|---:|
|基线|601|4,165|1,314|78|96 / 159|96|
|推荐，调整承接与验收|601|4,165|1,314|78|96 / 159|96|

**一次被证据推翻的加边。** 一度因 [P15-B14](goal-cards-base.md#p15-b14) 的 off_between_approval_and_run 考虑让它等 P15-B06。副本里改 after、because、how.use 去 wait:false，得到 4,166 边、约简 1,315，块层次合法，96 轮不变。但 [approval](../../../crates/agent-kernel/src/decide/approval.rs)、[common](../../../crates/agent-kernel/src/decide/common.rs#L40) 与 [gate](../../../crates/agent-runtime/src/effects/gate.rs#L130) 已让批准后过第二遍闸，拒绝为 Denied。P15-B06.notes 说的 [B-32](design/base.md#L219) 是 ToolStarted 之后再查的第三遍，失败为 Error。故维持 wait:false，纠正 P15-B06.how.red。把第三次真实停用放在已等两者的 P15-X27。在工具函数开头拦已经太晚，应在写入 ToolStarted 与执行重查之间用宿主屏障。若证实仓外没有可控屏障，先在宿主替身验证并另审 testkit 入口，不能拿第二遍当第三遍。

**不加的边。** P15-A04 的追问走 P15-A18 已给的 Session/Run，P15-A03 追加其他收件者，宜把 how.use 的这个 post 改指已等的 P15-A18。P15-L04 用假 active，真总停在 P15-L12。P15-D16 写长跑记录，P15-D12 以后读，倒等会成环。P15-M16 只验请求，沿用一期可记录字节的假端，不能假设 P15-D24 专用解析已合。P15-E20 的获准落盘用本卡 Act 与可控文件，不提前要求 P15-T01 十文件并发保护。P15-R10、P15-B47、P15-W04 都已有 P15-F06 祖先，改分工见[图](goal-graph.md)。让 P15-W04 单独等 P15-F19 会漏掉两个更早的使用者。P15-X27 至 P15-X30 不统一追加 P15-R38、P15-T27、P15-A19、P15-T37、P15-A16。完整链交给相应后到行为卡及已有独立外环，只有仓外程序明确改为实跑那些功能才重新算边，不能靠假件宣称实跑。逐卡的“非前置引用”列出所有仅借类型、替身、后续消费和待核真调用，领前若有用例确须对方实体即停该卡，先审 because 和层次。

两图都以 27 块、75 片过 blocks_errors、拓扑排序、每个前置存在性检查。无新增跨层逆依赖。逐个比较边集、每轮前置已合、每对无文件/锁冲突。新旧两图前置集逐卡相同。全部旧直接边可由每张卡的“等”反查，后继用“解锁”追。**关键路径中的一条**（等长的支路未穷举，数字按卡计，不按日计）：

[P15-G01](goal-cards-skeleton.md#p15-g01) → [P15-G02](goal-cards-skeleton.md#p15-g02) → [P15-G04](goal-cards-skeleton.md#p15-g04) → [P15-F01](goal-cards-flow.md#p15-f01) → [P15-F02](goal-cards-flow.md#p15-f02) → [P15-F07](goal-cards-flow.md#p15-f07) → [P15-F08](goal-cards-flow.md#p15-f08) → [P15-F09](goal-cards-flow.md#p15-f09) → [P15-F16](goal-cards-flow.md#p15-f16) → [P15-F10](goal-cards-flow.md#p15-f10) → [P15-F11](goal-cards-flow.md#p15-f11) → [P15-R03](goal-cards-runner.md#p15-r03) → [P15-W01](goal-cards-auto.md#p15-w01) → [P15-L07](goal-cards-ledger.md#p15-l07) → [P15-L25](goal-cards-ledger.md#p15-l25) → [P15-L08](goal-cards-ledger.md#p15-l08) → [P15-R14](goal-cards-runner.md#p15-r14) → [P15-R12](goal-cards-runner.md#p15-r12) → [P15-R22](goal-cards-runner.md#p15-r22) → [P15-S02](goal-cards-gateway.md#p15-s02) → [P15-R24](goal-cards-runner.md#p15-r24) → [P15-B37](goal-cards-base.md#p15-b37) → [P15-X06](goal-cards-cross.md#p15-x06) → [P15-G05](goal-cards-skeleton.md#p15-g05) → [P15-C04](goal-cards-connect.md#p15-c04) → [P15-C01](goal-cards-connect.md#p15-c01) → [P15-C03](goal-cards-connect.md#p15-c03) → [P15-C02](goal-cards-connect.md#p15-c02) → [P15-T05](goal-cards-tools.md#p15-t05) → [P15-B47](goal-cards-base.md#p15-b47) → [P15-T15](goal-cards-tools.md#p15-t15) → [P15-T16](goal-cards-tools.md#p15-t16) → [P15-T20](goal-cards-tools.md#p15-t20) → [P15-T11](goal-cards-tools.md#p15-t11) → [P15-T38](goal-cards-tools.md#p15-t38) → [P15-V04](goal-cards-verify.md#p15-v04) → [P15-M22](goal-cards-route.md#p15-m22) → [P15-R33](goal-cards-runner.md#p15-r33) → [P15-M39](goal-cards-route.md#p15-m39) → [P15-M35](goal-cards-route.md#p15-m35) → [P15-X13](goal-cards-cross.md#p15-x13) → [P15-G07](goal-cards-skeleton.md#p15-g07) → [P15-W05](goal-cards-auto.md#p15-w05) → [P15-W06](goal-cards-auto.md#p15-w06) → [P15-W07](goal-cards-auto.md#p15-w07) → [P15-W23](goal-cards-auto.md#p15-w23) → [P15-W08](goal-cards-auto.md#p15-w08) → [P15-W09](goal-cards-auto.md#p15-w09) → [P15-W15](goal-cards-auto.md#p15-w15) → [P15-W16](goal-cards-auto.md#p15-w16) → [P15-W19](goal-cards-auto.md#p15-w19) → [P15-W17](goal-cards-auto.md#p15-w17) → [P15-W18](goal-cards-auto.md#p15-w18) → [P15-T37](goal-cards-tools.md#p15-t37) → [P15-X17](goal-cards-cross.md#p15-x17) → [P15-G08](goal-cards-skeleton.md#p15-g08) → [P15-N02](goal-cards-memory.md#p15-n02) → [P15-N03](goal-cards-memory.md#p15-n03) → [P15-N07](goal-cards-memory.md#p15-n07) → [P15-K08](goal-cards-find.md#p15-k08) → [P15-N09](goal-cards-memory.md#p15-n09) → [P15-N25](goal-cards-memory.md#p15-n25) → [P15-N17](goal-cards-memory.md#p15-n17) → [P15-N06](goal-cards-memory.md#p15-n06) → [P15-N18](goal-cards-memory.md#p15-n18) → [P15-N19](goal-cards-memory.md#p15-n19) → [P15-N20](goal-cards-memory.md#p15-n20) → [P15-N21](goal-cards-memory.md#p15-n21) → [P15-X21](goal-cards-cross.md#p15-x21) → [P15-G09](goal-cards-skeleton.md#p15-g09) → [P15-X53](goal-cards-cross.md#p15-x53) → [P15-D12](goal-cards-dev.md#p15-d12) → [P15-S32](goal-cards-gateway.md#p15-s32) → [P15-X22](goal-cards-cross.md#p15-x22) → [P15-X23](goal-cards-cross.md#p15-x23) → [P15-D40](goal-cards-dev.md#p15-d40) → [P15-X24](goal-cards-cross.md#p15-x24) → [P15-X25](goal-cards-cross.md#p15-x25)

## 合法并发

《06》§2 的 L1 从 P1-X44、P1-X48 到 P15-D01、P15-D27，L2 承 P1-X45、P1-X49，L3 承 P1-X43、P1-X55、P1-X56，L4 承 P1-X47、P15-E01、P15-E33。P1-X42 首先开路。P1-X43 与 P1-X44 抢 tools/tests/test_checks.py，不能从道名推可同时开工。四道 Mac 只用 mkdir。合入记录优先于首选道，批零验收仍是图外硬门。

产品道按《06》§1、3、4、7.1，先验四道重连、预算、隔离和负例，达到升档条件再用 L1–L8。执行 VM 与 CI 客体隔离，托管切自管另验同头逐项等价，没验继续托管。以一轮内全合、无返工、每张等时、复核与 CI 无容量损失为假设，每次用 p15_behind 和 next_ready（S/M/L 权重 1/2/3，按后继工作量再卡号）。排程只解释可并行性，实际持 flock 重读在做清单，只取首张并 mkdir，释放短锁，合一个重算一个。八道不等于八次同时合入，慢的是 CI 队列、复核人、真机及串行门。任何主干红停合。门、实机、发版等固定头，不能用后继绿覆盖。普通卡失败隔离本道，其他无依赖且不抢文件的就绪项可补位。P15-G02 失败时 P15-G03 可走，P15-G04 不动。P15-G06 延迟时继续 2A。P15-X09、P15-X13 都是进入 3 的条件。

|批|八道首末轮|四道首末轮|骨架、半批及门（八道轮）|
|---|---|---|---|
|1|1–28|1–52|[P15-G01](goal-cards-skeleton.md#p15-g01) 1、[P15-G02](goal-cards-skeleton.md#p15-g02) 2、[P15-G03](goal-cards-skeleton.md#p15-g03) 2、[P15-G04](goal-cards-skeleton.md#p15-g04) 3、[P15-X26](goal-cards-cross.md#p15-x26) 21、[P15-X06](goal-cards-cross.md#p15-x06) 28|
|2A|29–55|53–105|[P15-G05](goal-cards-skeleton.md#p15-g05) 29、[P15-X09](goal-cards-cross.md#p15-x09) 55|
|2B|30–58|55–107|[P15-G06](goal-cards-skeleton.md#p15-g06) 30、[P15-X13](goal-cards-cross.md#p15-x13) 58|
|3|59–72|108–122|[P15-G07](goal-cards-skeleton.md#p15-g07) 59、[P15-X17](goal-cards-cross.md#p15-x17) 72|
|4|73–87|123–150|[P15-G08](goal-cards-skeleton.md#p15-g08) 73、[P15-X21](goal-cards-cross.md#p15-x21) 87|
|5|88–96|151–159|[P15-G09](goal-cards-skeleton.md#p15-g09) 88、[P15-D40](goal-cards-dev.md#p15-d40) 94、[P15-X24](goal-cards-cross.md#p15-x24) 95、[P15-X25](goal-cards-cross.md#p15-x25) 96|

可选支路同时排入时为 [P15-C35](goal-cards-connect.md#p15-c35) 第 86 轮、[P15-C19](goal-cards-connect.md#p15-c19) 第 87 轮、[P15-C20](goal-cards-connect.md#p15-c20) 第 87 轮、[P15-C37](goal-cards-connect.md#p15-c37) 第 87 轮、[P15-C38](goal-cards-connect.md#p15-c38) 第 87 轮、[P15-D15](goal-cards-dev.md#p15-d15) 第 90 轮。是否纳入发行与功能声明看 owner 选择及实证。P15-X26 只按《06》§10核首次半批读回，结论不代替 P15-X06。

### 必做卡波次

两图八道全部轮次相同。下表按算法返回顺序列出，每项链接含文件和逐例入口。

|轮|批|可并行组|
|---:|---|---|
|1|1|[P15-G01](goal-cards-skeleton.md#p15-g01)|
|2|1|[P15-G02](goal-cards-skeleton.md#p15-g02)、[P15-G03](goal-cards-skeleton.md#p15-g03)|
|3|1|[P15-G04](goal-cards-skeleton.md#p15-g04)|
|4|1|[P15-E02](goal-cards-box.md#p15-e02)、[P15-P01](goal-cards-act.md#p15-p01)、[P15-B01](goal-cards-base.md#p15-b01)、[P15-F04](goal-cards-flow.md#p15-f04)、[P15-F01](goal-cards-flow.md#p15-f01)、[P15-F13](goal-cards-flow.md#p15-f13)、[P15-R01](goal-cards-runner.md#p15-r01)、[P15-F05](goal-cards-flow.md#p15-f05)|
|5|1|[P15-P02](goal-cards-act.md#p15-p02)、[P15-B02](goal-cards-base.md#p15-b02)、[P15-F02](goal-cards-flow.md#p15-f02)、[P15-F03](goal-cards-flow.md#p15-f03)、[P15-F12](goal-cards-flow.md#p15-f12)、[P15-X01](goal-cards-cross.md#p15-x01)、[P15-M01](goal-cards-route.md#p15-m01)、[P15-R47](goal-cards-runner.md#p15-r47)|
|6|1|[P15-P04](goal-cards-act.md#p15-p04)、[P15-P03](goal-cards-act.md#p15-p03)、[P15-B04](goal-cards-base.md#p15-b04)、[P15-F07](goal-cards-flow.md#p15-f07)、[P15-F06](goal-cards-flow.md#p15-f06)、[P15-R46](goal-cards-runner.md#p15-r46)、[P15-E03](goal-cards-box.md#p15-e03)、[P15-E06](goal-cards-box.md#p15-e06)|
|7|1|[P15-P05](goal-cards-act.md#p15-p05)、[P15-F08](goal-cards-flow.md#p15-f08)、[P15-B05](goal-cards-base.md#p15-b05)、[P15-E08](goal-cards-box.md#p15-e08)、[P15-E04](goal-cards-box.md#p15-e04)、[P15-E05](goal-cards-box.md#p15-e05)、[P15-E09](goal-cards-box.md#p15-e09)、[P15-B10](goal-cards-base.md#p15-b10)|
|8|1|[P15-F09](goal-cards-flow.md#p15-f09)、[P15-B06](goal-cards-base.md#p15-b06)、[P15-E07](goal-cards-box.md#p15-e07)、[P15-E10](goal-cards-box.md#p15-e10)、[P15-M03](goal-cards-route.md#p15-m03)、[P15-X32](goal-cards-cross.md#p15-x32)、[P15-F14](goal-cards-flow.md#p15-f14)、[P15-M05](goal-cards-route.md#p15-m05)|
|9|1|[P15-F16](goal-cards-flow.md#p15-f16)、[P15-P22](goal-cards-act.md#p15-p22)、[P15-E16](goal-cards-box.md#p15-e16)、[P15-M04](goal-cards-route.md#p15-m04)、[P15-E12](goal-cards-box.md#p15-e12)、[P15-L03](goal-cards-ledger.md#p15-l03)、[P15-B03](goal-cards-base.md#p15-b03)、[P15-B16](goal-cards-base.md#p15-b16)|
|10|1|[P15-F10](goal-cards-flow.md#p15-f10)、[P15-P07](goal-cards-act.md#p15-p07)、[P15-B15](goal-cards-base.md#p15-b15)、[P15-L04](goal-cards-ledger.md#p15-l04)、[P15-M10](goal-cards-route.md#p15-m10)、[P15-B07](goal-cards-base.md#p15-b07)、[P15-R07](goal-cards-runner.md#p15-r07)、[P15-F25](goal-cards-flow.md#p15-f25)|
|11|1|[P15-F11](goal-cards-flow.md#p15-f11)、[P15-P23](goal-cards-act.md#p15-p23)、[P15-M06](goal-cards-route.md#p15-m06)、[P15-M07](goal-cards-route.md#p15-m07)、[P15-B24](goal-cards-base.md#p15-b24)、[P15-L05](goal-cards-ledger.md#p15-l05)、[P15-M09](goal-cards-route.md#p15-m09)、[P15-L02](goal-cards-ledger.md#p15-l02)|
|12|1|[P15-R03](goal-cards-runner.md#p15-r03)、[P15-P06](goal-cards-act.md#p15-p06)、[P15-P08](goal-cards-act.md#p15-p08)、[P15-R15](goal-cards-runner.md#p15-r15)、[P15-R02](goal-cards-runner.md#p15-r02)、[P15-X33](goal-cards-cross.md#p15-x33)、[P15-F18](goal-cards-flow.md#p15-f18)、[P15-X34](goal-cards-cross.md#p15-x34)|
|13|1|[P15-W01](goal-cards-auto.md#p15-w01)、[P15-B11](goal-cards-base.md#p15-b11)、[P15-R06](goal-cards-runner.md#p15-r06)、[P15-R09](goal-cards-runner.md#p15-r09)、[P15-L10](goal-cards-ledger.md#p15-l10)、[P15-A18](goal-cards-team.md#p15-a18)、[P15-M08](goal-cards-route.md#p15-m08)、[P15-P09](goal-cards-act.md#p15-p09)|
|14|1|[P15-L07](goal-cards-ledger.md#p15-l07)、[P15-B12](goal-cards-base.md#p15-b12)、[P15-W21](goal-cards-auto.md#p15-w21)、[P15-R16](goal-cards-runner.md#p15-r16)、[P15-L13](goal-cards-ledger.md#p15-l13)、[P15-B18](goal-cards-base.md#p15-b18)、[P15-S01](goal-cards-gateway.md#p15-s01)、[P15-R23](goal-cards-runner.md#p15-r23)|
|15|1|[P15-R11](goal-cards-runner.md#p15-r11)、[P15-L06](goal-cards-ledger.md#p15-l06)、[P15-B13](goal-cards-base.md#p15-b13)、[P15-L25](goal-cards-ledger.md#p15-l25)、[P15-B14](goal-cards-base.md#p15-b14)、[P15-L12](goal-cards-ledger.md#p15-l12)、[P15-M12](goal-cards-route.md#p15-m12)、[P15-X03](goal-cards-cross.md#p15-x03)|
|16|1|[P15-V01](goal-cards-verify.md#p15-v01)、[P15-L08](goal-cards-ledger.md#p15-l08)、[P15-R13](goal-cards-runner.md#p15-r13)、[P15-R08](goal-cards-runner.md#p15-r08)、[P15-R05](goal-cards-runner.md#p15-r05)、[P15-B21](goal-cards-base.md#p15-b21)、[P15-B20](goal-cards-base.md#p15-b20)、[P15-M13](goal-cards-route.md#p15-m13)|
|17|1|[P15-R14](goal-cards-runner.md#p15-r14)、[P15-R34](goal-cards-runner.md#p15-r34)、[P15-S44](goal-cards-gateway.md#p15-s44)、[P15-S04](goal-cards-gateway.md#p15-s04)、[P15-L11](goal-cards-ledger.md#p15-l11)、[P15-R10](goal-cards-runner.md#p15-r10)、[P15-S05](goal-cards-gateway.md#p15-s05)、[P15-E13](goal-cards-box.md#p15-e13)|
|18|1|[P15-R12](goal-cards-runner.md#p15-r12)、[P15-R21](goal-cards-runner.md#p15-r21)、[P15-S03](goal-cards-gateway.md#p15-s03)、[P15-L09](goal-cards-ledger.md#p15-l09)、[P15-B17](goal-cards-base.md#p15-b17)、[P15-B38](goal-cards-base.md#p15-b38)、[P15-R17](goal-cards-runner.md#p15-r17)、[P15-R37](goal-cards-runner.md#p15-r37)|
|19|1|[P15-R22](goal-cards-runner.md#p15-r22)、[P15-T01](goal-cards-tools.md#p15-t01)、[P15-B22](goal-cards-base.md#p15-b22)、[P15-E14](goal-cards-box.md#p15-e14)、[P15-V18](goal-cards-verify.md#p15-v18)、[P15-B48](goal-cards-base.md#p15-b48)、[P15-S07](goal-cards-gateway.md#p15-s07)、[P15-R20](goal-cards-runner.md#p15-r20)|
|20|1|[P15-B36](goal-cards-base.md#p15-b36)、[P15-X05](goal-cards-cross.md#p15-x05)、[P15-B23](goal-cards-base.md#p15-b23)、[P15-B53](goal-cards-base.md#p15-b53)、[P15-V03](goal-cards-verify.md#p15-v03)、[P15-E11](goal-cards-box.md#p15-e11)、[P15-S02](goal-cards-gateway.md#p15-s02)、[P15-X02](goal-cards-cross.md#p15-x02)|
|21|1|[P15-X04](goal-cards-cross.md#p15-x04)、[P15-X26](goal-cards-cross.md#p15-x26)、[P15-X31](goal-cards-cross.md#p15-x31)、[P15-V02](goal-cards-verify.md#p15-v02)、[P15-E15](goal-cards-box.md#p15-e15)、[P15-S09](goal-cards-gateway.md#p15-s09)、[P15-E20](goal-cards-box.md#p15-e20)、[P15-R19](goal-cards-runner.md#p15-r19)|
|22|1|[P15-R24](goal-cards-runner.md#p15-r24)、[P15-B25](goal-cards-base.md#p15-b25)、[P15-B19](goal-cards-base.md#p15-b19)、[P15-D25](goal-cards-dev.md#p15-d25)、[P15-E17](goal-cards-box.md#p15-e17)、[P15-L15](goal-cards-ledger.md#p15-l15)、[P15-P10](goal-cards-act.md#p15-p10)、[P15-R42](goal-cards-runner.md#p15-r42)|
|23|1|[P15-E28](goal-cards-box.md#p15-e28)、[P15-L14](goal-cards-ledger.md#p15-l14)、[P15-R18](goal-cards-runner.md#p15-r18)、[P15-E18](goal-cards-box.md#p15-e18)、[P15-L16](goal-cards-ledger.md#p15-l16)、[P15-L17](goal-cards-ledger.md#p15-l17)、[P15-S06](goal-cards-gateway.md#p15-s06)、[P15-B33](goal-cards-base.md#p15-b33)|
|24|1|[P15-D26](goal-cards-dev.md#p15-d26)、[P15-D30](goal-cards-dev.md#p15-d30)、[P15-K01](goal-cards-find.md#p15-k01)、[P15-B34](goal-cards-base.md#p15-b34)、[P15-B37](goal-cards-base.md#p15-b37)、[P15-D02](goal-cards-dev.md#p15-d02)、[P15-D05](goal-cards-dev.md#p15-d05)、[P15-D11](goal-cards-dev.md#p15-d11)|
|25|1|[P15-D03](goal-cards-dev.md#p15-d03)、[P15-D20](goal-cards-dev.md#p15-d20)、[P15-D31](goal-cards-dev.md#p15-d31)、[P15-D36](goal-cards-dev.md#p15-d36)、[P15-D44](goal-cards-dev.md#p15-d44)、[P15-E19](goal-cards-box.md#p15-e19)、[P15-E29](goal-cards-box.md#p15-e29)、[P15-E30](goal-cards-box.md#p15-e30)|
|26|1|[P15-E31](goal-cards-box.md#p15-e31)、[P15-F21](goal-cards-flow.md#p15-f21)、[P15-L01](goal-cards-ledger.md#p15-l01)、[P15-L23](goal-cards-ledger.md#p15-l23)、[P15-P11](goal-cards-act.md#p15-p11)、[P15-P12](goal-cards-act.md#p15-p12)、[P15-R38](goal-cards-runner.md#p15-r38)、[P15-R41](goal-cards-runner.md#p15-r41)|
|27|1|[P15-E34](goal-cards-box.md#p15-e34)、[P15-S08](goal-cards-gateway.md#p15-s08)、[P15-S33](goal-cards-gateway.md#p15-s33)、[P15-S35](goal-cards-gateway.md#p15-s35)、[P15-S39](goal-cards-gateway.md#p15-s39)、[P15-X27](goal-cards-cross.md#p15-x27)|
|28|1|[P15-X06](goal-cards-cross.md#p15-x06)|
|29|2A|[P15-G05](goal-cards-skeleton.md#p15-g05)|
|30|2A、2B|[P15-X07](goal-cards-cross.md#p15-x07)、[P15-E27](goal-cards-box.md#p15-e27)、[P15-P13](goal-cards-act.md#p15-p13)、[P15-C04](goal-cards-connect.md#p15-c04)、[P15-C05](goal-cards-connect.md#p15-c05)、[P15-G06](goal-cards-skeleton.md#p15-g06)、[P15-K03](goal-cards-find.md#p15-k03)、[P15-B30](goal-cards-base.md#p15-b30)|
|31|2A|[P15-X35](goal-cards-cross.md#p15-x35)、[P15-C01](goal-cards-connect.md#p15-c01)、[P15-X40](goal-cards-cross.md#p15-x40)、[P15-T04](goal-cards-tools.md#p15-t04)、[P15-X41](goal-cards-cross.md#p15-x41)、[P15-K04](goal-cards-find.md#p15-k04)、[P15-T10](goal-cards-tools.md#p15-t10)、[P15-E21](goal-cards-box.md#p15-e21)|
|32|2A、2B|[P15-P14](goal-cards-act.md#p15-p14)、[P15-C03](goal-cards-connect.md#p15-c03)、[P15-D04](goal-cards-dev.md#p15-d04)、[P15-X08](goal-cards-cross.md#p15-x08)、[P15-R30](goal-cards-runner.md#p15-r30)、[P15-X43](goal-cards-cross.md#p15-x43)、[P15-X49](goal-cards-cross.md#p15-x49)、[P15-T07](goal-cards-tools.md#p15-t07)|
|33|2A、2B|[P15-C02](goal-cards-connect.md#p15-c02)、[P15-M14](goal-cards-route.md#p15-m14)、[P15-M27](goal-cards-route.md#p15-m27)、[P15-X54](goal-cards-cross.md#p15-x54)、[P15-C06](goal-cards-connect.md#p15-c06)、[P15-K02](goal-cards-find.md#p15-k02)、[P15-A01](goal-cards-team.md#p15-a01)、[P15-F17](goal-cards-flow.md#p15-f17)|
|34|2A、2B|[P15-T05](goal-cards-tools.md#p15-t05)、[P15-M30](goal-cards-route.md#p15-m30)、[P15-A02](goal-cards-team.md#p15-a02)、[P15-R27](goal-cards-runner.md#p15-r27)、[P15-T14](goal-cards-tools.md#p15-t14)、[P15-A03](goal-cards-team.md#p15-a03)、[P15-R26](goal-cards-runner.md#p15-r26)、[P15-X44](goal-cards-cross.md#p15-x44)|
|35|2A、2B|[P15-B47](goal-cards-base.md#p15-b47)、[P15-P21](goal-cards-act.md#p15-p21)、[P15-A04](goal-cards-team.md#p15-a04)、[P15-T06](goal-cards-tools.md#p15-t06)、[P15-V11](goal-cards-verify.md#p15-v11)、[P15-T32](goal-cards-tools.md#p15-t32)、[P15-T21](goal-cards-tools.md#p15-t21)、[P15-E23](goal-cards-box.md#p15-e23)|
|36|2A、2B|[P15-E36](goal-cards-box.md#p15-e36)、[P15-R31](goal-cards-runner.md#p15-r31)、[P15-T18](goal-cards-tools.md#p15-t18)、[P15-T15](goal-cards-tools.md#p15-t15)、[P15-F15](goal-cards-flow.md#p15-f15)、[P15-T08](goal-cards-tools.md#p15-t08)、[P15-B26](goal-cards-base.md#p15-b26)、[P15-F24](goal-cards-flow.md#p15-f24)|
|37|2B、2A|[P15-R36](goal-cards-runner.md#p15-r36)、[P15-T16](goal-cards-tools.md#p15-t16)、[P15-T22](goal-cards-tools.md#p15-t22)、[P15-A07](goal-cards-team.md#p15-a07)、[P15-M34](goal-cards-route.md#p15-m34)、[P15-C09](goal-cards-connect.md#p15-c09)、[P15-T23](goal-cards-tools.md#p15-t23)、[P15-X12](goal-cards-cross.md#p15-x12)|
|38|2B、2A|[P15-A05](goal-cards-team.md#p15-a05)、[P15-T20](goal-cards-tools.md#p15-t20)、[P15-L19](goal-cards-ledger.md#p15-l19)、[P15-P16](goal-cards-act.md#p15-p16)、[P15-X10](goal-cards-cross.md#p15-x10)、[P15-C07](goal-cards-connect.md#p15-c07)、[P15-V05](goal-cards-verify.md#p15-v05)、[P15-W03](goal-cards-auto.md#p15-w03)|
|39|2A、2B|[P15-P18](goal-cards-act.md#p15-p18)、[P15-A13](goal-cards-team.md#p15-a13)、[P15-T19](goal-cards-tools.md#p15-t19)、[P15-S24](goal-cards-gateway.md#p15-s24)、[P15-B43](goal-cards-base.md#p15-b43)、[P15-M20](goal-cards-route.md#p15-m20)、[P15-T33](goal-cards-tools.md#p15-t33)、[P15-W04](goal-cards-auto.md#p15-w04)|
|40|2B、2A|[P15-M23](goal-cards-route.md#p15-m23)、[P15-T11](goal-cards-tools.md#p15-t11)、[P15-B28](goal-cards-base.md#p15-b28)、[P15-F26](goal-cards-flow.md#p15-f26)、[P15-P24](goal-cards-act.md#p15-p24)、[P15-R25](goal-cards-runner.md#p15-r25)、[P15-T34](goal-cards-tools.md#p15-t34)、[P15-B27](goal-cards-base.md#p15-b27)|
|41|2A、2B|[P15-T38](goal-cards-tools.md#p15-t38)、[P15-A09](goal-cards-team.md#p15-a09)、[P15-K05](goal-cards-find.md#p15-k05)、[P15-P17](goal-cards-act.md#p15-p17)、[P15-V07](goal-cards-verify.md#p15-v07)、[P15-V12](goal-cards-verify.md#p15-v12)、[P15-F19](goal-cards-flow.md#p15-f19)、[P15-T09](goal-cards-tools.md#p15-t09)|
|42|2B、2A|[P15-V04](goal-cards-verify.md#p15-v04)、[P15-A10](goal-cards-team.md#p15-a10)、[P15-C08](goal-cards-connect.md#p15-c08)、[P15-V10](goal-cards-verify.md#p15-v10)、[P15-K07](goal-cards-find.md#p15-k07)、[P15-X11](goal-cards-cross.md#p15-x11)、[P15-A08](goal-cards-team.md#p15-a08)、[P15-F22](goal-cards-flow.md#p15-f22)|
|43|2B、2A|[P15-M21](goal-cards-route.md#p15-m21)、[P15-B41](goal-cards-base.md#p15-b41)、[P15-K09](goal-cards-find.md#p15-k09)、[P15-T24](goal-cards-tools.md#p15-t24)、[P15-V13](goal-cards-verify.md#p15-v13)、[P15-A11](goal-cards-team.md#p15-a11)、[P15-A21](goal-cards-team.md#p15-a21)、[P15-L18](goal-cards-ledger.md#p15-l18)|
|44|2B、2A|[P15-A20](goal-cards-team.md#p15-a20)、[P15-M22](goal-cards-route.md#p15-m22)、[P15-R32](goal-cards-runner.md#p15-r32)、[P15-T25](goal-cards-tools.md#p15-t25)、[P15-X36](goal-cards-cross.md#p15-x36)、[P15-C51](goal-cards-connect.md#p15-c51)、[P15-M28](goal-cards-route.md#p15-m28)、[P15-T35](goal-cards-tools.md#p15-t35)|
|45|2B、2A|[P15-A12](goal-cards-team.md#p15-a12)、[P15-B42](goal-cards-base.md#p15-b42)、[P15-D22](goal-cards-dev.md#p15-d22)、[P15-K06](goal-cards-find.md#p15-k06)、[P15-P15](goal-cards-act.md#p15-p15)、[P15-A06](goal-cards-team.md#p15-a06)、[P15-M29](goal-cards-route.md#p15-m29)、[P15-R33](goal-cards-runner.md#p15-r33)|
|46|2A、2B|[P15-C32](goal-cards-connect.md#p15-c32)、[P15-T12](goal-cards-tools.md#p15-t12)、[P15-T29](goal-cards-tools.md#p15-t29)、[P15-V14](goal-cards-verify.md#p15-v14)、[P15-M25](goal-cards-route.md#p15-m25)、[P15-A22](goal-cards-team.md#p15-a22)、[P15-A23](goal-cards-team.md#p15-a23)、[P15-B45](goal-cards-base.md#p15-b45)|
|47|2A、2B|[P15-C52](goal-cards-connect.md#p15-c52)、[P15-B51](goal-cards-base.md#p15-b51)、[P15-E37](goal-cards-box.md#p15-e37)、[P15-M32](goal-cards-route.md#p15-m32)、[P15-V08](goal-cards-verify.md#p15-v08)、[P15-V19](goal-cards-verify.md#p15-v19)、[P15-D24](goal-cards-dev.md#p15-d24)、[P15-M16](goal-cards-route.md#p15-m16)|
|48|2A、2B|[P15-C10](goal-cards-connect.md#p15-c10)、[P15-E32](goal-cards-box.md#p15-e32)、[P15-E38](goal-cards-box.md#p15-e38)、[P15-M17](goal-cards-route.md#p15-m17)、[P15-T02](goal-cards-tools.md#p15-t02)、[P15-A14](goal-cards-team.md#p15-a14)、[P15-B29](goal-cards-base.md#p15-b29)、[P15-B52](goal-cards-base.md#p15-b52)|
|49|2A、2B|[P15-B57](goal-cards-base.md#p15-b57)、[P15-D06](goal-cards-dev.md#p15-d06)、[P15-T13](goal-cards-tools.md#p15-t13)、[P15-T26](goal-cards-tools.md#p15-t26)、[P15-M18](goal-cards-route.md#p15-m18)、[P15-B49](goal-cards-base.md#p15-b49)、[P15-C29](goal-cards-connect.md#p15-c29)、[P15-D08](goal-cards-dev.md#p15-d08)|
|50|2A、2B|[P15-C30](goal-cards-connect.md#p15-c30)、[P15-T17](goal-cards-tools.md#p15-t17)、[P15-T31](goal-cards-tools.md#p15-t31)、[P15-D34](goal-cards-dev.md#p15-d34)、[P15-D39](goal-cards-dev.md#p15-d39)、[P15-D42](goal-cards-dev.md#p15-d42)、[P15-E22](goal-cards-box.md#p15-e22)、[P15-E24](goal-cards-box.md#p15-e24)|
|51|2A、2B|[P15-B44](goal-cards-base.md#p15-b44)、[P15-C33](goal-cards-connect.md#p15-c33)、[P15-D43](goal-cards-dev.md#p15-d43)、[P15-M31](goal-cards-route.md#p15-m31)、[P15-M39](goal-cards-route.md#p15-m39)、[P15-P19](goal-cards-act.md#p15-p19)、[P15-R44](goal-cards-runner.md#p15-r44)、[P15-S10](goal-cards-gateway.md#p15-s10)|
|52|2A、2B|[P15-B46](goal-cards-base.md#p15-b46)、[P15-K10](goal-cards-find.md#p15-k10)、[P15-K11](goal-cards-find.md#p15-k11)、[P15-P25](goal-cards-act.md#p15-p25)、[P15-S41](goal-cards-gateway.md#p15-s41)、[P15-T03](goal-cards-tools.md#p15-t03)、[P15-T30](goal-cards-tools.md#p15-t30)、[P15-V06](goal-cards-verify.md#p15-v06)|
|53|2A、2B|[P15-P26](goal-cards-act.md#p15-p26)、[P15-T40](goal-cards-tools.md#p15-t40)、[P15-V09](goal-cards-verify.md#p15-v09)、[P15-V15](goal-cards-verify.md#p15-v15)、[P15-A19](goal-cards-team.md#p15-a19)、[P15-B32](goal-cards-base.md#p15-b32)、[P15-D07](goal-cards-dev.md#p15-d07)、[P15-D17](goal-cards-dev.md#p15-d17)|
|54|2B|[P15-D29](goal-cards-dev.md#p15-d29)、[P15-D33](goal-cards-dev.md#p15-d33)、[P15-D38](goal-cards-dev.md#p15-d38)、[P15-F20](goal-cards-flow.md#p15-f20)、[P15-F23](goal-cards-flow.md#p15-f23)、[P15-L24](goal-cards-ledger.md#p15-l24)、[P15-M35](goal-cards-route.md#p15-m35)、[P15-M36](goal-cards-route.md#p15-m36)|
|55|2B、2A|[P15-M38](goal-cards-route.md#p15-m38)、[P15-R39](goal-cards-runner.md#p15-r39)、[P15-T27](goal-cards-tools.md#p15-t27)、[P15-V16](goal-cards-verify.md#p15-v16)、[P15-V17](goal-cards-verify.md#p15-v17)、[P15-X09](goal-cards-cross.md#p15-x09)、[P15-X28](goal-cards-cross.md#p15-x28)、[P15-X42](goal-cards-cross.md#p15-x42)|
|56|2B|[P15-R45](goal-cards-runner.md#p15-r45)|
|57|2B|[P15-R48](goal-cards-runner.md#p15-r48)|
|58|2B|[P15-X13](goal-cards-cross.md#p15-x13)|
|59|3|[P15-G07](goal-cards-skeleton.md#p15-g07)|
|60|3|[P15-W05](goal-cards-auto.md#p15-w05)、[P15-X45](goal-cards-cross.md#p15-x45)、[P15-X51](goal-cards-cross.md#p15-x51)、[P15-W02](goal-cards-auto.md#p15-w02)、[P15-X15](goal-cards-cross.md#p15-x15)、[P15-X16](goal-cards-cross.md#p15-x16)、[P15-X14](goal-cards-cross.md#p15-x14)、[P15-C40](goal-cards-connect.md#p15-c40)|
|61|3|[P15-W06](goal-cards-auto.md#p15-w06)、[P15-C11](goal-cards-connect.md#p15-c11)、[P15-C42](goal-cards-connect.md#p15-c42)、[P15-X37](goal-cards-cross.md#p15-x37)、[P15-C44](goal-cards-connect.md#p15-c44)、[P15-R28](goal-cards-runner.md#p15-r28)、[P15-E25](goal-cards-box.md#p15-e25)、[P15-L20](goal-cards-ledger.md#p15-l20)|
|62|3|[P15-W07](goal-cards-auto.md#p15-w07)、[P15-C31](goal-cards-connect.md#p15-c31)、[P15-C43](goal-cards-connect.md#p15-c43)、[P15-S45](goal-cards-gateway.md#p15-s45)、[P15-S28](goal-cards-gateway.md#p15-s28)、[P15-P20](goal-cards-act.md#p15-p20)|
|63|3|[P15-W23](goal-cards-auto.md#p15-w23)、[P15-C28](goal-cards-connect.md#p15-c28)、[P15-C47](goal-cards-connect.md#p15-c47)、[P15-C13](goal-cards-connect.md#p15-c13)|
|64|3|[P15-W08](goal-cards-auto.md#p15-w08)、[P15-C12](goal-cards-connect.md#p15-c12)、[P15-C45](goal-cards-connect.md#p15-c45)|
|65|3|[P15-W09](goal-cards-auto.md#p15-w09)、[P15-W10](goal-cards-auto.md#p15-w10)、[P15-C48](goal-cards-connect.md#p15-c48)|
|66|3|[P15-W15](goal-cards-auto.md#p15-w15)、[P15-W11](goal-cards-auto.md#p15-w11)、[P15-S11](goal-cards-gateway.md#p15-s11)、[P15-L21](goal-cards-ledger.md#p15-l21)|
|67|3|[P15-W13](goal-cards-auto.md#p15-w13)、[P15-W16](goal-cards-auto.md#p15-w16)、[P15-C49](goal-cards-connect.md#p15-c49)|
|68|3|[P15-W19](goal-cards-auto.md#p15-w19)、[P15-W24](goal-cards-auto.md#p15-w24)、[P15-R29](goal-cards-runner.md#p15-r29)、[P15-R43](goal-cards-runner.md#p15-r43)、[P15-W20](goal-cards-auto.md#p15-w20)|
|69|3|[P15-W17](goal-cards-auto.md#p15-w17)、[P15-A15](goal-cards-team.md#p15-a15)|
|70|3|[P15-W18](goal-cards-auto.md#p15-w18)、[P15-C27](goal-cards-connect.md#p15-c27)、[P15-D09](goal-cards-dev.md#p15-d09)、[P15-W22](goal-cards-auto.md#p15-w22)、[P15-X29](goal-cards-cross.md#p15-x29)|
|71|3|[P15-T37](goal-cards-tools.md#p15-t37)|
|72|3|[P15-X17](goal-cards-cross.md#p15-x17)|
|73|4|[P15-G08](goal-cards-skeleton.md#p15-g08)|
|74|4|[P15-N02](goal-cards-memory.md#p15-n02)、[P15-X47](goal-cards-cross.md#p15-x47)、[P15-C14](goal-cards-connect.md#p15-c14)、[P15-X50](goal-cards-cross.md#p15-x50)、[P15-R40](goal-cards-runner.md#p15-r40)、[P15-M37](goal-cards-route.md#p15-m37)、[P15-X46](goal-cards-cross.md#p15-x46)、[P15-X20](goal-cards-cross.md#p15-x20)|
|75|4|[P15-N03](goal-cards-memory.md#p15-n03)、[P15-N04](goal-cards-memory.md#p15-n04)、[P15-C16](goal-cards-connect.md#p15-c16)、[P15-X52](goal-cards-cross.md#p15-x52)、[P15-N11](goal-cards-memory.md#p15-n11)、[P15-X18](goal-cards-cross.md#p15-x18)、[P15-S13](goal-cards-gateway.md#p15-s13)、[P15-X38](goal-cards-cross.md#p15-x38)|
|76|4|[P15-N07](goal-cards-memory.md#p15-n07)、[P15-N12](goal-cards-memory.md#p15-n12)、[P15-C15](goal-cards-connect.md#p15-c15)、[P15-X39](goal-cards-cross.md#p15-x39)、[P15-S12](goal-cards-gateway.md#p15-s12)、[P15-X19](goal-cards-cross.md#p15-x19)、[P15-B31](goal-cards-base.md#p15-b31)、[P15-N23](goal-cards-memory.md#p15-n23)|
|77|4|[P15-K08](goal-cards-find.md#p15-k08)、[P15-C18](goal-cards-connect.md#p15-c18)、[P15-N08](goal-cards-memory.md#p15-n08)、[P15-S25](goal-cards-gateway.md#p15-s25)、[P15-S14](goal-cards-gateway.md#p15-s14)、[P15-S38](goal-cards-gateway.md#p15-s38)、[P15-N14](goal-cards-memory.md#p15-n14)、[P15-A17](goal-cards-team.md#p15-a17)|
|78|4|[P15-N09](goal-cards-memory.md#p15-n09)、[P15-C34](goal-cards-connect.md#p15-c34)、[P15-S21](goal-cards-gateway.md#p15-s21)、[P15-N15](goal-cards-memory.md#p15-n15)、[P15-B55](goal-cards-base.md#p15-b55)、[P15-L22](goal-cards-ledger.md#p15-l22)、[P15-S23](goal-cards-gateway.md#p15-s23)、[P15-S29](goal-cards-gateway.md#p15-s29)|
|79|4|[P15-N25](goal-cards-memory.md#p15-n25)、[P15-C17](goal-cards-connect.md#p15-c17)、[P15-S26](goal-cards-gateway.md#p15-s26)、[P15-B58](goal-cards-base.md#p15-b58)、[P15-R35](goal-cards-runner.md#p15-r35)、[P15-W25](goal-cards-auto.md#p15-w25)、[P15-E26](goal-cards-box.md#p15-e26)、[P15-S31](goal-cards-gateway.md#p15-s31)|
|80|4|[P15-N27](goal-cards-memory.md#p15-n27)、[P15-N17](goal-cards-memory.md#p15-n17)、[P15-C36](goal-cards-connect.md#p15-c36)、[P15-C39](goal-cards-connect.md#p15-c39)、[P15-S34](goal-cards-gateway.md#p15-s34)、[P15-S22](goal-cards-gateway.md#p15-s22)、[P15-B56](goal-cards-base.md#p15-b56)、[P15-N10](goal-cards-memory.md#p15-n10)|
|81|4|[P15-N24](goal-cards-memory.md#p15-n24)、[P15-S40](goal-cards-gateway.md#p15-s40)、[P15-T39](goal-cards-tools.md#p15-t39)、[P15-B39](goal-cards-base.md#p15-b39)、[P15-T28](goal-cards-tools.md#p15-t28)、[P15-W26](goal-cards-auto.md#p15-w26)、[P15-A16](goal-cards-team.md#p15-a16)、[P15-C50](goal-cards-connect.md#p15-c50)|
|82|4|[P15-N06](goal-cards-memory.md#p15-n06)、[P15-B35](goal-cards-base.md#p15-b35)、[P15-N05](goal-cards-memory.md#p15-n05)、[P15-S30](goal-cards-gateway.md#p15-s30)、[P15-B40](goal-cards-base.md#p15-b40)、[P15-C46](goal-cards-connect.md#p15-c46)、[P15-D10](goal-cards-dev.md#p15-d10)、[P15-D16](goal-cards-dev.md#p15-d16)|
|83|4|[P15-N18](goal-cards-memory.md#p15-n18)、[P15-S37](goal-cards-gateway.md#p15-s37)、[P15-S27](goal-cards-gateway.md#p15-s27)、[P15-N28](goal-cards-memory.md#p15-n28)、[P15-D21](goal-cards-dev.md#p15-d21)、[P15-D32](goal-cards-dev.md#p15-d32)、[P15-D41](goal-cards-dev.md#p15-d41)、[P15-K12](goal-cards-find.md#p15-k12)|
|84|4|[P15-S17](goal-cards-gateway.md#p15-s17)、[P15-B54](goal-cards-base.md#p15-b54)、[P15-N19](goal-cards-memory.md#p15-n19)、[P15-S15](goal-cards-gateway.md#p15-s15)、[P15-S19](goal-cards-gateway.md#p15-s19)、[P15-C41](goal-cards-connect.md#p15-c41)、[P15-D28](goal-cards-dev.md#p15-d28)、[P15-N16](goal-cards-memory.md#p15-n16)|
|85|4|[P15-S46](goal-cards-gateway.md#p15-s46)、[P15-N20](goal-cards-memory.md#p15-n20)、[P15-S16](goal-cards-gateway.md#p15-s16)、[P15-S18](goal-cards-gateway.md#p15-s18)、[P15-N29](goal-cards-memory.md#p15-n29)、[P15-N22](goal-cards-memory.md#p15-n22)、[P15-S36](goal-cards-gateway.md#p15-s36)、[P15-S42](goal-cards-gateway.md#p15-s42)|
|86|4|[P15-N21](goal-cards-memory.md#p15-n21)、[P15-S20](goal-cards-gateway.md#p15-s20)、[P15-S43](goal-cards-gateway.md#p15-s43)、[P15-S47](goal-cards-gateway.md#p15-s47)、[P15-X30](goal-cards-cross.md#p15-x30)|
|87|4|[P15-X21](goal-cards-cross.md#p15-x21)|
|88|5|[P15-G09](goal-cards-skeleton.md#p15-g09)|
|89|5|[P15-X53](goal-cards-cross.md#p15-x53)、[P15-D13](goal-cards-dev.md#p15-d13)、[P15-D23](goal-cards-dev.md#p15-d23)、[P15-D18](goal-cards-dev.md#p15-d18)、[P15-D19](goal-cards-dev.md#p15-d19)|
|90|5|[P15-D12](goal-cards-dev.md#p15-d12)、[P15-D14](goal-cards-dev.md#p15-d14)|
|91|5|[P15-S32](goal-cards-gateway.md#p15-s32)|
|92|5|[P15-X22](goal-cards-cross.md#p15-x22)|
|93|5|[P15-X23](goal-cards-cross.md#p15-x23)|
|94|5|[P15-D40](goal-cards-dev.md#p15-d40)|
|95|5|[P15-X24](goal-cards-cross.md#p15-x24)|
|96|5|[P15-X25](goal-cards-cross.md#p15-x25)|

## Stacked PR

现行所有链都不叠。只有 owner 先改《06》、合入规则与 CI 对父头的识别后，才可评估以下候选。

|链|技术条件与收益|结论|
|---|---|---|
|P15-G01 → P15-G02、P15-G03 → P15-G04|空壳影响所有包，最后有双亲汇合和共享编译面|不选。合空壳后两条本已可并行|
|P15-B05 → P15-B06|可用单亲基线串测，但执行前重查有安全含义，P15-B14 独立，到 P15-X27 汇合，非关键链|不选，不缩总轮次|
|P15-F01 → P15-F02 → P15-F07|单亲的图格式稳定后，可能并行父卡审核与子卡纯测试准备。每个未合的其他前置仍须先合|仅作规则变更后的首选试算，当前禁止。类型改动会吃掉全部收益|
|P15-W17 → P15-W18 → P15-T37|涉及发布、迁移、权限与归档，父变更能使回放证据作废|不选。独立验证每一版|
|P15-D40 → P15-X24 → P15-X25|包、授权、候选、时长都要同头可追溯|排除。两门和真机不可跨头折算|

候选试法也须父基线已合 main，子记父 SHA、共同 main 和仅子改动，分别独立首测、破坏、实现、CI 和复核。先合父，再将子换到合后主干重新取全证，不强推。父变动或被拒就停子、解引用、关失效分支，保留历史，在已合主干重开。未证明节省真实等待前继续原规。

## 文件互斥清单

用 [_files_of 至 _conflict_detail](../../../tools/plan.py#L1502) 核 owns、edits、creates、tests、fixtures 与 rename_pairs 双端、目录通配和 locks。列同批及可交叠的 2A/2B 中彼此无先后但会碰撞的 502 对（含批零 24、跨 2A/2B 98），每对只列函数返回的第一个冲突。按路径和左卡合并，按卡号全文搜两列。没有改成永久依赖。

|首冲突|一方|不能与之同领的另一方|
|---|---|---|
|`.github/CODEOWNERS`|[P15-D42](goal-cards-dev.md#p15-d42)|[P15-D43](goal-cards-dev.md#p15-d43)|
|`.github/workflows/manual.yml`|[P1-X56](goal-cards-batch0.md#p1-x56)|[P15-D01](goal-cards-dev.md#p15-d01)|
|`.github/workflows/manual.yml`|[P15-D05](goal-cards-dev.md#p15-d05)|[P15-D31](goal-cards-dev.md#p15-d31)|
|`.github/workflows/manual.yml`|[P15-D32](goal-cards-dev.md#p15-d32)|[P15-S20](goal-cards-gateway.md#p15-s20)|
|`.github/workflows/manual.yml`|[P15-D42](goal-cards-dev.md#p15-d42)|[P15-X42](goal-cards-cross.md#p15-x42)|
|`.github/workflows/manual.yml`|[P15-D43](goal-cards-dev.md#p15-d43)|[P15-X42](goal-cards-cross.md#p15-x42)|
|`.github/workflows/nightly.yml`|[P15-D02](goal-cards-dev.md#p15-d02)|[P15-D03](goal-cards-dev.md#p15-d03)|
|`.github/workflows/nightly.yml`|[P15-D21](goal-cards-dev.md#p15-d21)|[P15-D28](goal-cards-dev.md#p15-d28)、[P15-E26](goal-cards-box.md#p15-e26)、[P15-S20](goal-cards-gateway.md#p15-s20)|
|`.github/workflows/nightly.yml`|[P15-D28](goal-cards-dev.md#p15-d28)|[P15-E26](goal-cards-box.md#p15-e26)、[P15-S20](goal-cards-gateway.md#p15-s20)|
|`.github/workflows/nightly.yml`|[P15-E26](goal-cards-box.md#p15-e26)|[P15-S20](goal-cards-gateway.md#p15-s20)|
|`crates/agent-cli/src/args.rs`|[P15-B31](goal-cards-base.md#p15-b31)|[P15-B35](goal-cards-base.md#p15-b35)|
|`crates/agent-cli/src/args.rs`|[P15-C45](goal-cards-connect.md#p15-c45)|[P15-S28](goal-cards-gateway.md#p15-s28)|
|`crates/agent-cli/src/cmd/backup.rs`|[P15-S26](goal-cards-gateway.md#p15-s26)|[P15-S29](goal-cards-gateway.md#p15-s29)|
|`crates/agent-cli/src/cmd/channel.rs`|[P15-C39](goal-cards-connect.md#p15-c39)|[P15-C50](goal-cards-connect.md#p15-c50)|
|`crates/agent-cli/src/cmd/explain.rs`|[P15-B26](goal-cards-base.md#p15-b26)|[P15-P24](goal-cards-act.md#p15-p24)|
|`crates/agent-cli/src/cmd/gateway.rs`|[P15-R43](goal-cards-runner.md#p15-r43)|[P15-S28](goal-cards-gateway.md#p15-s28)|
|`crates/agent-cli/src/cmd/gateway.rs`|[P15-S06](goal-cards-gateway.md#p15-s06)|[P15-S35](goal-cards-gateway.md#p15-s35)|
|`crates/agent-cli/src/cmd/gateway.rs`|[P15-S09](goal-cards-gateway.md#p15-s09)|[P15-S35](goal-cards-gateway.md#p15-s35)|
|`crates/agent-cli/src/cmd/gateway.rs`|[P15-S29](goal-cards-gateway.md#p15-s29)|[P15-S36](goal-cards-gateway.md#p15-s36)|
|`crates/agent-cli/src/cmd/pack.rs`|[P15-B27](goal-cards-base.md#p15-b27)|[P15-B52](goal-cards-base.md#p15-b52)、[P15-R26](goal-cards-runner.md#p15-r26)、[P15-T27](goal-cards-tools.md#p15-t27)|
|`crates/agent-cli/src/cmd/pack.rs`|[P15-B41](goal-cards-base.md#p15-b41)|[P15-B52](goal-cards-base.md#p15-b52)、[P15-R26](goal-cards-runner.md#p15-r26)、[P15-T27](goal-cards-tools.md#p15-t27)|
|`crates/agent-cli/src/cmd/pack.rs`|[P15-B42](goal-cards-base.md#p15-b42)|[P15-B52](goal-cards-base.md#p15-b52)、[P15-T27](goal-cards-tools.md#p15-t27)|
|`crates/agent-cli/src/cmd/pack.rs`|[P15-B52](goal-cards-base.md#p15-b52)|[P15-R26](goal-cards-runner.md#p15-r26)、[P15-T27](goal-cards-tools.md#p15-t27)|
|`crates/agent-cli/src/cmd/pack.rs`|[P15-R26](goal-cards-runner.md#p15-r26)|[P15-T27](goal-cards-tools.md#p15-t27)|
|`crates/agent-cli/src/cmd/session.rs`|[P15-B35](goal-cards-base.md#p15-b35)|[P15-B55](goal-cards-base.md#p15-b55)、[P15-B56](goal-cards-base.md#p15-b56)、[P15-B58](goal-cards-base.md#p15-b58)|
|`crates/agent-cli/src/cmd/session.rs`|[P15-B55](goal-cards-base.md#p15-b55)|[P15-B56](goal-cards-base.md#p15-b56)|
|`crates/agent-cli/src/cmd/session.rs`|[P15-B56](goal-cards-base.md#p15-b56)|[P15-B58](goal-cards-base.md#p15-b58)|
|`crates/agent-cli/src/cmd/task.rs`|[P15-C50](goal-cards-connect.md#p15-c50)|[P15-S43](goal-cards-gateway.md#p15-s43)|
|`crates/agent-cli/src/cmd/task.rs`|[P15-M35](goal-cards-route.md#p15-m35)|[P15-R39](goal-cards-runner.md#p15-r39)、[P15-R45](goal-cards-runner.md#p15-r45)、[P15-R48](goal-cards-runner.md#p15-r48)|
|`crates/agent-cli/src/cmd/task.rs`|[P15-R39](goal-cards-runner.md#p15-r39)|[P15-R45](goal-cards-runner.md#p15-r45)、[P15-R48](goal-cards-runner.md#p15-r48)|
|`crates/agent-cli/src/cmd/task.rs`|[P15-R45](goal-cards-runner.md#p15-r45)|[P15-R48](goal-cards-runner.md#p15-r48)|
|`crates/agent-cli/src/doctor_config.rs`|[P15-B26](goal-cards-base.md#p15-b26)|[P15-B27](goal-cards-base.md#p15-b27)、[P15-C07](goal-cards-connect.md#p15-c07)、[P15-C32](goal-cards-connect.md#p15-c32)|
|`crates/agent-cli/src/doctor_config.rs`|[P15-B27](goal-cards-base.md#p15-b27)|[P15-C07](goal-cards-connect.md#p15-c07)、[P15-C32](goal-cards-connect.md#p15-c32)|
|`crates/agent-cli/src/interactive.rs`|[P15-B28](goal-cards-base.md#p15-b28)|[P15-B44](goal-cards-base.md#p15-b44)、[P15-C30](goal-cards-connect.md#p15-c30)|
|`crates/agent-cli/src/interactive.rs`|[P15-B32](goal-cards-base.md#p15-b32)|[P15-B44](goal-cards-base.md#p15-b44)、[P15-B46](goal-cards-base.md#p15-b46)、[P15-C30](goal-cards-connect.md#p15-c30)|
|`crates/agent-cli/src/interactive.rs`|[P15-B33](goal-cards-base.md#p15-b33)|[P15-B34](goal-cards-base.md#p15-b34)|
|`crates/agent-cli/src/interactive.rs`|[P15-B35](goal-cards-base.md#p15-b35)|[P15-S22](goal-cards-gateway.md#p15-s22)、[P15-S36](goal-cards-gateway.md#p15-s36)|
|`crates/agent-cli/src/interactive.rs`|[P15-B44](goal-cards-base.md#p15-b44)|[P15-B46](goal-cards-base.md#p15-b46)、[P15-B57](goal-cards-base.md#p15-b57)、[P15-C30](goal-cards-connect.md#p15-c30)|
|`crates/agent-cli/src/interactive.rs`|[P15-B46](goal-cards-base.md#p15-b46)|[P15-B57](goal-cards-base.md#p15-b57)、[P15-C30](goal-cards-connect.md#p15-c30)|
|`crates/agent-cli/src/interactive.rs`|[P15-B54](goal-cards-base.md#p15-b54)|[P15-S22](goal-cards-gateway.md#p15-s22)、[P15-S36](goal-cards-gateway.md#p15-s36)|
|`crates/agent-cli/src/interactive.rs`|[P15-B57](goal-cards-base.md#p15-b57)|[P15-C30](goal-cards-connect.md#p15-c30)|
|`crates/agent-cli/src/interactive.rs`|[P15-S22](goal-cards-gateway.md#p15-s22)|[P15-S36](goal-cards-gateway.md#p15-s36)、[P15-S37](goal-cards-gateway.md#p15-s37)|
|`crates/agent-cli/src/interactive.rs`|[P15-S36](goal-cards-gateway.md#p15-s36)|[P15-S37](goal-cards-gateway.md#p15-s37)|
|`crates/agent-cli/src/open.rs`|[P15-B28](goal-cards-base.md#p15-b28)|[P15-S41](goal-cards-gateway.md#p15-s41)|
|`crates/agent-cli/src/run.rs`|[P15-B14](goal-cards-base.md#p15-b14)|[P15-B17](goal-cards-base.md#p15-b17)、[P15-B33](goal-cards-base.md#p15-b33)|
|`crates/agent-cli/src/run.rs`|[P15-B19](goal-cards-base.md#p15-b19)|[P15-B33](goal-cards-base.md#p15-b33)、[P15-B37](goal-cards-base.md#p15-b37)|
|`crates/agent-cli/src/run.rs`|[P15-B33](goal-cards-base.md#p15-b33)|[P15-B37](goal-cards-base.md#p15-b37)|
|`crates/agent-cli/src/slash.rs`|[P15-B32](goal-cards-base.md#p15-b32)|[P15-C29](goal-cards-connect.md#p15-c29)|
|`crates/agent-cli/src/slash.rs`|[P15-B54](goal-cards-base.md#p15-b54)|[P15-B56](goal-cards-base.md#p15-b56)|
|`crates/agent-cli/src/slash.rs`|[P15-B56](goal-cards-base.md#p15-b56)|[P15-S37](goal-cards-gateway.md#p15-s37)|
|`crates/agent-cli/tests/box/os_box_trial.rs`|[P15-E01](goal-cards-box.md#p15-e01)|[P15-L92](goal-cards-ledger.md#p15-l92)|
|`crates/agent-cli/tests/gateway/cmd_doctor.rs`|[P15-S31](goal-cards-gateway.md#p15-s31)|[P15-S36](goal-cards-gateway.md#p15-s36)|
|`crates/agent-client/src/remote.rs`|[P15-C44](goal-cards-connect.md#p15-c44)|[P15-S28](goal-cards-gateway.md#p15-s28)|
|`crates/agent-flow/src/decide/patch.rs`|[P15-F15](goal-cards-flow.md#p15-f15)|[P15-F26](goal-cards-flow.md#p15-f26)|
|`crates/agent-gateway/src/auth.rs`|[P15-G06](goal-cards-skeleton.md#p15-g06)|[P15-S10](goal-cards-gateway.md#p15-s10)|
|`crates/agent-gateway/src/mode.rs`|[P15-B51](goal-cards-base.md#p15-b51)|[P15-S10](goal-cards-gateway.md#p15-s10)、[P15-S41](goal-cards-gateway.md#p15-s41)|
|`crates/agent-gateway/src/mode.rs`|[P15-S10](goal-cards-gateway.md#p15-s10)|[P15-S41](goal-cards-gateway.md#p15-s41)|
|`crates/agent-gateway/src/mode.rs`|[P15-S21](goal-cards-gateway.md#p15-s21)|[P15-S22](goal-cards-gateway.md#p15-s22)|
|`crates/agent-gateway/tests/ui/test_home.py`|[P15-S14](goal-cards-gateway.md#p15-s14)|[P15-S21](goal-cards-gateway.md#p15-s21)、[P15-S36](goal-cards-gateway.md#p15-s36)|
|`crates/agent-gateway/tests/ui/test_home.py`|[P15-S21](goal-cards-gateway.md#p15-s21)|[P15-S36](goal-cards-gateway.md#p15-s36)|
|`crates/agent-gateway/ui/pages/chat.js`|[P15-S42](goal-cards-gateway.md#p15-s42)|[P15-S47](goal-cards-gateway.md#p15-s47)|
|`crates/agent-gateway/ui/parts.js`|[P15-S14](goal-cards-gateway.md#p15-s14)|[P15-S17](goal-cards-gateway.md#p15-s17)|
|`crates/agent-runner/src/action/store.rs`|[P15-C08](goal-cards-connect.md#p15-c08)|[P15-P18](goal-cards-act.md#p15-p18)、[P15-R44](goal-cards-runner.md#p15-r44)|
|`crates/agent-runner/src/action/store.rs`|[P15-C48](goal-cards-connect.md#p15-c48)|[P15-L20](goal-cards-ledger.md#p15-l20)|
|`crates/agent-runner/src/action/store.rs`|[P15-C52](goal-cards-connect.md#p15-c52)|[P15-P18](goal-cards-act.md#p15-p18)、[P15-R44](goal-cards-runner.md#p15-r44)|
|`crates/agent-runner/src/action/store.rs`|[P15-P18](goal-cards-act.md#p15-p18)|[P15-R44](goal-cards-runner.md#p15-r44)|
|`crates/agent-runner/src/agent/end.rs`|[P15-A05](goal-cards-team.md#p15-a05)|[P15-A11](goal-cards-team.md#p15-a11)、[P15-A13](goal-cards-team.md#p15-a13)|
|`crates/agent-runner/src/agent/end.rs`|[P15-A08](goal-cards-team.md#p15-a08)|[P15-A11](goal-cards-team.md#p15-a11)、[P15-A13](goal-cards-team.md#p15-a13)|
|`crates/agent-runner/src/agent/end.rs`|[P15-A11](goal-cards-team.md#p15-a11)|[P15-A20](goal-cards-team.md#p15-a20)|
|`crates/agent-runner/src/approve/cmd.rs`|[P15-L08](goal-cards-ledger.md#p15-l08)|[P15-L15](goal-cards-ledger.md#p15-l15)|
|`crates/agent-runner/src/approve/cmd.rs`|[P15-L15](goal-cards-ledger.md#p15-l15)|[P15-L25](goal-cards-ledger.md#p15-l25)|
|`crates/agent-runner/src/channel/inbox.rs`|[P15-C17](goal-cards-connect.md#p15-c17)|[P15-C18](goal-cards-connect.md#p15-c18)、[P15-C36](goal-cards-connect.md#p15-c36)、[P15-C41](goal-cards-connect.md#p15-c41)|
|`crates/agent-runner/src/channel/inbox.rs`|[P15-C18](goal-cards-connect.md#p15-c18)|[P15-C34](goal-cards-connect.md#p15-c34)|
|`crates/agent-runner/src/channel/inbox.rs`|[P15-C34](goal-cards-connect.md#p15-c34)|[P15-C36](goal-cards-connect.md#p15-c36)、[P15-C41](goal-cards-connect.md#p15-c41)|
|`crates/agent-runner/src/channel/inbox.rs`|[P15-C36](goal-cards-connect.md#p15-c36)|[P15-C41](goal-cards-connect.md#p15-c41)|
|`crates/agent-runner/src/channel/inbox.rs`|[P15-C41](goal-cards-connect.md#p15-c41)|[P15-C50](goal-cards-connect.md#p15-c50)|
|`crates/agent-runner/src/connect/action.rs`|[P15-C08](goal-cards-connect.md#p15-c08)|[P15-L24](goal-cards-ledger.md#p15-l24)|
|`crates/agent-runner/src/connect/action.rs`|[P15-C51](goal-cards-connect.md#p15-c51)|[P15-L24](goal-cards-ledger.md#p15-l24)|
|`crates/agent-runner/src/connect/action.rs`|[P15-C52](goal-cards-connect.md#p15-c52)|[P15-L24](goal-cards-ledger.md#p15-l24)|
|`crates/agent-runner/src/connect/cmd.rs`|[P15-C13](goal-cards-connect.md#p15-c13)|[P15-C43](goal-cards-connect.md#p15-c43)、[P15-W09](goal-cards-auto.md#p15-w09)|
|`crates/agent-runner/src/connect/cmd.rs`|[P15-C32](goal-cards-connect.md#p15-c32)|[P15-C33](goal-cards-connect.md#p15-c33)、[P15-K11](goal-cards-find.md#p15-k11)|
|`crates/agent-runner/src/connect/cmd.rs`|[P15-C33](goal-cards-connect.md#p15-c33)|[P15-E38](goal-cards-box.md#p15-e38)、[P15-K11](goal-cards-find.md#p15-k11)|
|`crates/agent-runner/src/connect/cmd.rs`|[P15-C43](goal-cards-connect.md#p15-c43)|[P15-W09](goal-cards-auto.md#p15-w09)|
|`crates/agent-runner/src/connect/cmd.rs`|[P15-E38](goal-cards-box.md#p15-e38)|[P15-K11](goal-cards-find.md#p15-k11)|
|`crates/agent-runner/src/dispatch.rs`|[P15-A04](goal-cards-team.md#p15-a04)|[P15-B41](goal-cards-base.md#p15-b41)、[P15-B42](goal-cards-base.md#p15-b42)、[P15-R25](goal-cards-runner.md#p15-r25)|
|`crates/agent-runner/src/dispatch.rs`|[P15-B41](goal-cards-base.md#p15-b41)|[P15-G06](goal-cards-skeleton.md#p15-g06)、[P15-R25](goal-cards-runner.md#p15-r25)|
|`crates/agent-runner/src/dispatch.rs`|[P15-B42](goal-cards-base.md#p15-b42)|[P15-G06](goal-cards-skeleton.md#p15-g06)、[P15-R25](goal-cards-runner.md#p15-r25)|
|`crates/agent-runner/src/dispatch.rs`|[P15-G06](goal-cards-skeleton.md#p15-g06)|[P15-R25](goal-cards-runner.md#p15-r25)|
|`crates/agent-runner/src/dispatch.rs`|[P15-P10](goal-cards-act.md#p15-p10)|[P15-R21](goal-cards-runner.md#p15-r21)、[P15-R38](goal-cards-runner.md#p15-r38)|
|`crates/agent-runner/src/dispatch.rs`|[P15-R21](goal-cards-runner.md#p15-r21)|[P15-R38](goal-cards-runner.md#p15-r38)|
|`crates/agent-runner/src/drive/admit.rs`|[P15-A05](goal-cards-team.md#p15-a05)|[P15-A09](goal-cards-team.md#p15-a09)、[P15-A21](goal-cards-team.md#p15-a21)、[P15-M23](goal-cards-route.md#p15-m23)、[P15-P18](goal-cards-act.md#p15-p18)、[P15-P26](goal-cards-act.md#p15-p26)|
|`crates/agent-runner/src/drive/admit.rs`|[P15-A09](goal-cards-team.md#p15-a09)|[P15-A21](goal-cards-team.md#p15-a21)、[P15-M23](goal-cards-route.md#p15-m23)、[P15-P18](goal-cards-act.md#p15-p18)、[P15-P26](goal-cards-act.md#p15-p26)、[P15-R36](goal-cards-runner.md#p15-r36)|
|`crates/agent-runner/src/drive/admit.rs`|[P15-A21](goal-cards-team.md#p15-a21)|[P15-M23](goal-cards-route.md#p15-m23)、[P15-P18](goal-cards-act.md#p15-p18)、[P15-P26](goal-cards-act.md#p15-p26)、[P15-R36](goal-cards-runner.md#p15-r36)|
|`crates/agent-runner/src/drive/admit.rs`|[P15-C49](goal-cards-connect.md#p15-c49)|[P15-W11](goal-cards-auto.md#p15-w11)|
|`crates/agent-runner/src/drive/admit.rs`|[P15-M23](goal-cards-route.md#p15-m23)|[P15-M30](goal-cards-route.md#p15-m30)、[P15-P18](goal-cards-act.md#p15-p18)、[P15-P26](goal-cards-act.md#p15-p26)、[P15-R31](goal-cards-runner.md#p15-r31)、[P15-R36](goal-cards-runner.md#p15-r36)|
|`crates/agent-runner/src/drive/admit.rs`|[P15-M30](goal-cards-route.md#p15-m30)|[P15-P18](goal-cards-act.md#p15-p18)、[P15-P26](goal-cards-act.md#p15-p26)、[P15-R36](goal-cards-runner.md#p15-r36)|
|`crates/agent-runner/src/drive/admit.rs`|[P15-P18](goal-cards-act.md#p15-p18)|[P15-R31](goal-cards-runner.md#p15-r31)、[P15-R36](goal-cards-runner.md#p15-r36)|
|`crates/agent-runner/src/drive/admit.rs`|[P15-P26](goal-cards-act.md#p15-p26)|[P15-R31](goal-cards-runner.md#p15-r31)、[P15-R36](goal-cards-runner.md#p15-r36)|
|`crates/agent-runner/src/drive/admit.rs`|[P15-R29](goal-cards-runner.md#p15-r29)|[P15-W11](goal-cards-auto.md#p15-w11)|
|`crates/agent-runner/src/drive/admit.rs`|[P15-R31](goal-cards-runner.md#p15-r31)|[P15-R36](goal-cards-runner.md#p15-r36)|
|`crates/agent-runner/src/drive/pass.rs`|[P15-B46](goal-cards-base.md#p15-b46)|[P15-R27](goal-cards-runner.md#p15-r27)、[P15-R33](goal-cards-runner.md#p15-r33)、[P15-R45](goal-cards-runner.md#p15-r45)|
|`crates/agent-runner/src/drive/pass.rs`|[P15-R28](goal-cards-runner.md#p15-r28)|[P15-R43](goal-cards-runner.md#p15-r43)|
|`crates/agent-runner/src/drive/pass.rs`|[P15-R35](goal-cards-runner.md#p15-r35)|[P15-R40](goal-cards-runner.md#p15-r40)|
|`crates/agent-runner/src/drive/sync.rs`|[P15-C12](goal-cards-connect.md#p15-c12)|[P15-C48](goal-cards-connect.md#p15-c48)|
|`crates/agent-runner/src/drive/sync.rs`|[P15-R26](goal-cards-runner.md#p15-r26)|[P15-R30](goal-cards-runner.md#p15-r30)、[P15-R44](goal-cards-runner.md#p15-r44)|
|`crates/agent-runner/src/drive/sync.rs`|[P15-R30](goal-cards-runner.md#p15-r30)|[P15-R44](goal-cards-runner.md#p15-r44)|
|`crates/agent-runner/src/drive/worker.rs`|[P15-L19](goal-cards-ledger.md#p15-l19)|[P15-R27](goal-cards-runner.md#p15-r27)、[P15-R31](goal-cards-runner.md#p15-r31)、[P15-R36](goal-cards-runner.md#p15-r36)、[P15-R44](goal-cards-runner.md#p15-r44)|
|`crates/agent-runner/src/drive/worker.rs`|[P15-R27](goal-cards-runner.md#p15-r27)|[P15-R36](goal-cards-runner.md#p15-r36)、[P15-R44](goal-cards-runner.md#p15-r44)|
|`crates/agent-runner/src/drive/worker.rs`|[P15-R31](goal-cards-runner.md#p15-r31)|[P15-R44](goal-cards-runner.md#p15-r44)|
|`crates/agent-runner/src/drive/worker.rs`|[P15-R36](goal-cards-runner.md#p15-r36)|[P15-R44](goal-cards-runner.md#p15-r44)|
|`crates/agent-runner/src/exec/remote.rs`|[P15-C46](goal-cards-connect.md#p15-c46)|[P15-S43](goal-cards-gateway.md#p15-s43)|
|`crates/agent-runner/src/exec/session.rs`|[P15-B58](goal-cards-base.md#p15-b58)|[P15-N05](goal-cards-memory.md#p15-n05)、[P15-T39](goal-cards-tools.md#p15-t39)|
|`crates/agent-runner/src/exec/session.rs`|[P15-N05](goal-cards-memory.md#p15-n05)|[P15-T39](goal-cards-tools.md#p15-t39)|
|`crates/agent-runner/src/extra.rs`|[P15-G06](goal-cards-skeleton.md#p15-g06)|[P15-K02](goal-cards-find.md#p15-k02)、[P15-T05](goal-cards-tools.md#p15-t05)|
|`crates/agent-runner/src/extra.rs`|[P15-K02](goal-cards-find.md#p15-k02)|[P15-T05](goal-cards-tools.md#p15-t05)|
|`crates/agent-runner/src/find/look.rs`|[P15-K12](goal-cards-find.md#p15-k12)|[P15-N29](goal-cards-memory.md#p15-n29)|
|`crates/agent-runner/src/memory/cmd.rs`|[P15-C41](goal-cards-connect.md#p15-c41)|[P15-N28](goal-cards-memory.md#p15-n28)|
|`crates/agent-runner/src/memory/cmd.rs`|[P15-N06](goal-cards-memory.md#p15-n06)|[P15-N28](goal-cards-memory.md#p15-n28)|
|`crates/agent-runner/src/memory/history.rs`|[P15-N28](goal-cards-memory.md#p15-n28)|[P15-N29](goal-cards-memory.md#p15-n29)|
|`crates/agent-runner/src/memory/settle.rs`|[P15-N18](goal-cards-memory.md#p15-n18)|[P15-N29](goal-cards-memory.md#p15-n29)|
|`crates/agent-runner/src/memory/store.rs`|[P15-N25](goal-cards-memory.md#p15-n25)|[P15-N27](goal-cards-memory.md#p15-n27)|
|`crates/agent-runner/src/message/store.rs`|[P15-A19](goal-cards-team.md#p15-a19)|[P15-M35](goal-cards-route.md#p15-m35)|
|`crates/agent-runner/src/ops/backup.rs`|[P15-S25](goal-cards-gateway.md#p15-s25)|[P15-S46](goal-cards-gateway.md#p15-s46)|
|`crates/agent-runner/src/ops/status.rs`|[P15-S26](goal-cards-gateway.md#p15-s26)|[P15-S36](goal-cards-gateway.md#p15-s36)|
|`crates/agent-runner/src/ops/status.rs`|[P15-S34](goal-cards-gateway.md#p15-s34)|[P15-S36](goal-cards-gateway.md#p15-s36)|
|`crates/agent-runner/src/parts.rs`|[P15-C08](goal-cards-connect.md#p15-c08)|[P15-K05](goal-cards-find.md#p15-k05)、[P15-K10](goal-cards-find.md#p15-k10)、[P15-M27](goal-cards-route.md#p15-m27)、[P15-P16](goal-cards-act.md#p15-p16)、[P15-R45](goal-cards-runner.md#p15-r45)、[P15-S24](goal-cards-gateway.md#p15-s24)|
|`crates/agent-runner/src/parts.rs`|[P15-C13](goal-cards-connect.md#p15-c13)|[P15-L20](goal-cards-ledger.md#p15-l20)、[P15-S11](goal-cards-gateway.md#p15-s11)|
|`crates/agent-runner/src/parts.rs`|[P15-C16](goal-cards-connect.md#p15-c16)|[P15-S27](goal-cards-gateway.md#p15-s27)|
|`crates/agent-runner/src/parts.rs`|[P15-C33](goal-cards-connect.md#p15-c33)|[P15-K05](goal-cards-find.md#p15-k05)、[P15-K10](goal-cards-find.md#p15-k10)、[P15-L24](goal-cards-ledger.md#p15-l24)、[P15-M27](goal-cards-route.md#p15-m27)、[P15-P16](goal-cards-act.md#p15-p16)、[P15-R45](goal-cards-runner.md#p15-r45)、[P15-S24](goal-cards-gateway.md#p15-s24)|
|`crates/agent-runner/src/parts.rs`|[P15-C34](goal-cards-connect.md#p15-c34)|[P15-S26](goal-cards-gateway.md#p15-s26)、[P15-S27](goal-cards-gateway.md#p15-s27)、[P15-S34](goal-cards-gateway.md#p15-s34)、[P15-S46](goal-cards-gateway.md#p15-s46)|
|`crates/agent-runner/src/parts.rs`|[P15-C43](goal-cards-connect.md#p15-c43)|[P15-L20](goal-cards-ledger.md#p15-l20)、[P15-S11](goal-cards-gateway.md#p15-s11)|
|`crates/agent-runner/src/parts.rs`|[P15-K05](goal-cards-find.md#p15-k05)|[P15-L24](goal-cards-ledger.md#p15-l24)、[P15-M27](goal-cards-route.md#p15-m27)、[P15-P16](goal-cards-act.md#p15-p16)、[P15-R45](goal-cards-runner.md#p15-r45)、[P15-S24](goal-cards-gateway.md#p15-s24)|
|`crates/agent-runner/src/parts.rs`|[P15-K10](goal-cards-find.md#p15-k10)|[P15-L24](goal-cards-ledger.md#p15-l24)、[P15-M27](goal-cards-route.md#p15-m27)、[P15-P16](goal-cards-act.md#p15-p16)、[P15-R45](goal-cards-runner.md#p15-r45)、[P15-S24](goal-cards-gateway.md#p15-s24)|
|`crates/agent-runner/src/parts.rs`|[P15-L20](goal-cards-ledger.md#p15-l20)|[P15-S11](goal-cards-gateway.md#p15-s11)|
|`crates/agent-runner/src/parts.rs`|[P15-L24](goal-cards-ledger.md#p15-l24)|[P15-M27](goal-cards-route.md#p15-m27)、[P15-P16](goal-cards-act.md#p15-p16)、[P15-R45](goal-cards-runner.md#p15-r45)、[P15-S24](goal-cards-gateway.md#p15-s24)|
|`crates/agent-runner/src/parts.rs`|[P15-M27](goal-cards-route.md#p15-m27)|[P15-P16](goal-cards-act.md#p15-p16)、[P15-S24](goal-cards-gateway.md#p15-s24)|
|`crates/agent-runner/src/parts.rs`|[P15-P16](goal-cards-act.md#p15-p16)|[P15-R45](goal-cards-runner.md#p15-r45)、[P15-S24](goal-cards-gateway.md#p15-s24)|
|`crates/agent-runner/src/parts.rs`|[P15-S26](goal-cards-gateway.md#p15-s26)|[P15-S27](goal-cards-gateway.md#p15-s27)、[P15-S46](goal-cards-gateway.md#p15-s46)|
|`crates/agent-runner/src/parts.rs`|[P15-S27](goal-cards-gateway.md#p15-s27)|[P15-S34](goal-cards-gateway.md#p15-s34)|
|`crates/agent-runner/src/parts.rs`|[P15-S34](goal-cards-gateway.md#p15-s34)|[P15-S46](goal-cards-gateway.md#p15-s46)|
|`crates/agent-runner/src/route/brief.rs`|[P15-C41](goal-cards-connect.md#p15-c41)|[P15-N15](goal-cards-memory.md#p15-n15)、[P15-N29](goal-cards-memory.md#p15-n29)|
|`crates/agent-runner/src/route/brief.rs`|[P15-M32](goal-cards-route.md#p15-m32)|[P15-R33](goal-cards-runner.md#p15-r33)|
|`crates/agent-runner/src/route/brief.rs`|[P15-M37](goal-cards-route.md#p15-m37)|[P15-N05](goal-cards-memory.md#p15-n05)、[P15-N15](goal-cards-memory.md#p15-n15)、[P15-N29](goal-cards-memory.md#p15-n29)|
|`crates/agent-runner/src/route/brief.rs`|[P15-N05](goal-cards-memory.md#p15-n05)|[P15-N15](goal-cards-memory.md#p15-n15)|
|`crates/agent-runner/src/route/brief.rs`|[P15-N15](goal-cards-memory.md#p15-n15)|[P15-N29](goal-cards-memory.md#p15-n29)|
|`crates/agent-runner/src/task/change.rs`|[P15-B47](goal-cards-base.md#p15-b47)|[P15-R27](goal-cards-runner.md#p15-r27)、[P15-R31](goal-cards-runner.md#p15-r31)|
|`crates/agent-runner/src/task/change.rs`|[P15-R10](goal-cards-runner.md#p15-r10)|[P15-R12](goal-cards-runner.md#p15-r12)|
|`crates/agent-runner/src/task/origin.rs`|[P15-N07](goal-cards-memory.md#p15-n07)|[P15-S38](goal-cards-gateway.md#p15-s38)|
|`crates/agent-runner/src/task/session.rs`|[P15-S15](goal-cards-gateway.md#p15-s15)|[P15-S37](goal-cards-gateway.md#p15-s37)、[P15-S46](goal-cards-gateway.md#p15-s46)|
|`crates/agent-runner/src/task/view.rs`|[P15-C11](goal-cards-connect.md#p15-c11)|[P15-W08](goal-cards-auto.md#p15-w08)、[P15-W11](goal-cards-auto.md#p15-w11)|
|`crates/agent-runner/src/task/view.rs`|[P15-C48](goal-cards-connect.md#p15-c48)|[P15-W08](goal-cards-auto.md#p15-w08)、[P15-W11](goal-cards-auto.md#p15-w11)|
|`crates/agent-runner/src/task/view.rs`|[P15-R26](goal-cards-runner.md#p15-r26)|[P15-R48](goal-cards-runner.md#p15-r48)|
|`crates/agent-runner/src/tools/ext.rs`|[P15-R35](goal-cards-runner.md#p15-r35)|[P15-S38](goal-cards-gateway.md#p15-s38)|
|`crates/agent-runner/src/trigger/cmd.rs`|[P15-W22](goal-cards-auto.md#p15-w22)|[P15-W24](goal-cards-auto.md#p15-w24)|
|`crates/agent-runner/src/trigger/fire.rs`|[P15-W10](goal-cards-auto.md#p15-w10)|[P15-W11](goal-cards-auto.md#p15-w11)|
|`crates/agent-runner/src/trigger/fire.rs`|[P15-W17](goal-cards-auto.md#p15-w17)|[P15-W22](goal-cards-auto.md#p15-w22)|
|`crates/agent-runner/src/verify/files.rs`|[P15-R36](goal-cards-runner.md#p15-r36)|[P15-V12](goal-cards-verify.md#p15-v12)|
|`crates/agent-runner/src/verify/mod.rs`|[P15-G06](goal-cards-skeleton.md#p15-g06)|[P15-T38](goal-cards-tools.md#p15-t38)|
|`crates/agent-runner/src/verify/mod.rs`|[P15-T38](goal-cards-tools.md#p15-t38)|[P15-V05](goal-cards-verify.md#p15-v05)、[P15-V11](goal-cards-verify.md#p15-v11)、[P15-V13](goal-cards-verify.md#p15-v13)、[P15-V14](goal-cards-verify.md#p15-v14)|
|`crates/agent-runner/src/verify/mod.rs`|[P15-V04](goal-cards-verify.md#p15-v04)|[P15-V05](goal-cards-verify.md#p15-v05)、[P15-V13](goal-cards-verify.md#p15-v13)、[P15-V14](goal-cards-verify.md#p15-v14)|
|`crates/agent-runner/src/verify/mod.rs`|[P15-V05](goal-cards-verify.md#p15-v05)|[P15-V11](goal-cards-verify.md#p15-v11)、[P15-V13](goal-cards-verify.md#p15-v13)、[P15-V14](goal-cards-verify.md#p15-v14)、[P15-V19](goal-cards-verify.md#p15-v19)|
|`crates/agent-runtime/src/effect_ctx.rs`|[P15-B04](goal-cards-base.md#p15-b04)|[P15-B07](goal-cards-base.md#p15-b07)|
|`crates/agent-runtime/src/effects/exec.rs`|[P15-B06](goal-cards-base.md#p15-b06)|[P15-B07](goal-cards-base.md#p15-b07)|
|`crates/agent-runtime/src/effects/model.rs`|[P15-B05](goal-cards-base.md#p15-b05)|[P15-B07](goal-cards-base.md#p15-b07)|
|`crates/agent-runtime/src/handles.rs`|[P15-B43](goal-cards-base.md#p15-b43)|[P15-T11](goal-cards-tools.md#p15-t11)|
|`crates/agent-runtime/src/runtime.rs`|[P15-B01](goal-cards-base.md#p15-b01)|[P15-B03](goal-cards-base.md#p15-b03)、[P15-B07](goal-cards-base.md#p15-b07)|
|`crates/agent-runtime/src/runtime.rs`|[P15-B03](goal-cards-base.md#p15-b03)|[P15-B05](goal-cards-base.md#p15-b05)、[P15-B07](goal-cards-base.md#p15-b07)|
|`crates/agent-runtime/src/seam.rs`|[P1-X47](goal-cards-batch0.md#p1-x47)|[P15-L93](goal-cards-ledger.md#p15-l93)|
|`crates/agent-std/models.toml`|[P15-M18](goal-cards-route.md#p15-m18)|[P15-M29](goal-cards-route.md#p15-m29)|
|`crates/agent-std/src/config/keys.rs`|[P15-B46](goal-cards-base.md#p15-b46)|[P15-K06](goal-cards-find.md#p15-k06)、[P15-M25](goal-cards-route.md#p15-m25)|
|`crates/agent-std/src/config/keys.rs`|[P15-K06](goal-cards-find.md#p15-k06)|[P15-M25](goal-cards-route.md#p15-m25)|
|`crates/agent-std/src/config/keys.rs`|[P15-N27](goal-cards-memory.md#p15-n27)|[P15-S29](goal-cards-gateway.md#p15-s29)|
|`crates/agent-std/src/env/cleanup.rs`|[P15-E17](goal-cards-box.md#p15-e17)|[P15-E31](goal-cards-box.md#p15-e31)、[P15-E34](goal-cards-box.md#p15-e34)|
|`crates/agent-std/src/env/cleanup.rs`|[P15-E31](goal-cards-box.md#p15-e31)|[P15-E34](goal-cards-box.md#p15-e34)|
|`crates/agent-std/src/env/container.rs`|[P15-E11](goal-cards-box.md#p15-e11)|[P15-E14](goal-cards-box.md#p15-e14)、[P15-E15](goal-cards-box.md#p15-e15)、[P15-E16](goal-cards-box.md#p15-e16)、[P15-E17](goal-cards-box.md#p15-e17)、[P15-E28](goal-cards-box.md#p15-e28)|
|`crates/agent-std/src/env/container.rs`|[P15-E14](goal-cards-box.md#p15-e14)|[P15-E28](goal-cards-box.md#p15-e28)、[P15-E31](goal-cards-box.md#p15-e31)|
|`crates/agent-std/src/env/container.rs`|[P15-E15](goal-cards-box.md#p15-e15)|[P15-E28](goal-cards-box.md#p15-e28)、[P15-E31](goal-cards-box.md#p15-e31)|
|`crates/agent-std/src/env/container.rs`|[P15-E16](goal-cards-box.md#p15-e16)|[P15-E28](goal-cards-box.md#p15-e28)|
|`crates/agent-std/src/env/container.rs`|[P15-E17](goal-cards-box.md#p15-e17)|[P15-E28](goal-cards-box.md#p15-e28)|
|`crates/agent-std/src/env/container.rs`|[P15-E28](goal-cards-box.md#p15-e28)|[P15-E31](goal-cards-box.md#p15-e31)|
|`crates/agent-std/src/env/os_inside.rs`|[P15-B51](goal-cards-base.md#p15-b51)|[P15-E21](goal-cards-box.md#p15-e21)|
|`crates/agent-std/src/env/os_spawn.rs`|[P15-E02](goal-cards-box.md#p15-e02)|[P15-E13](goal-cards-box.md#p15-e13)|
|`crates/agent-std/src/env/os_spawn.rs`|[P15-E03](goal-cards-box.md#p15-e03)|[P15-E13](goal-cards-box.md#p15-e13)|
|`crates/agent-std/src/env/os_spawn.rs`|[P15-E08](goal-cards-box.md#p15-e08)|[P15-E13](goal-cards-box.md#p15-e13)|
|`crates/agent-std/src/env/sandbox.rs`|[P15-B49](goal-cards-base.md#p15-b49)|[P15-B51](goal-cards-base.md#p15-b51)、[P15-E21](goal-cards-box.md#p15-e21)、[P15-E32](goal-cards-box.md#p15-e32)|
|`crates/agent-std/src/env/sandbox.rs`|[P15-B51](goal-cards-base.md#p15-b51)|[P15-E32](goal-cards-box.md#p15-e32)|
|`crates/agent-std/src/env/sandbox.rs`|[P15-E14](goal-cards-box.md#p15-e14)|[P15-E30](goal-cards-box.md#p15-e30)|
|`crates/agent-std/src/env/sandbox.rs`|[P15-E15](goal-cards-box.md#p15-e15)|[P15-E30](goal-cards-box.md#p15-e30)、[P15-E34](goal-cards-box.md#p15-e34)|
|`crates/agent-std/src/env/sandbox.rs`|[P15-E16](goal-cards-box.md#p15-e16)|[P15-E30](goal-cards-box.md#p15-e30)|
|`crates/agent-std/src/env/sandbox.rs`|[P15-E17](goal-cards-box.md#p15-e17)|[P15-E30](goal-cards-box.md#p15-e30)|
|`crates/agent-std/src/env/sandbox.rs`|[P15-E21](goal-cards-box.md#p15-e21)|[P15-E32](goal-cards-box.md#p15-e32)|
|`crates/agent-std/src/env/sandbox.rs`|[P15-E28](goal-cards-box.md#p15-e28)|[P15-E30](goal-cards-box.md#p15-e30)、[P15-E34](goal-cards-box.md#p15-e34)|
|`crates/agent-std/src/env/sandbox.rs`|[P15-E30](goal-cards-box.md#p15-e30)|[P15-E31](goal-cards-box.md#p15-e31)、[P15-E34](goal-cards-box.md#p15-e34)|
|`crates/agent-std/src/env/view.rs`|[P15-B49](goal-cards-base.md#p15-b49)|[P15-P14](goal-cards-act.md#p15-p14)|
|`crates/agent-std/src/ext/actions.rs`|[P15-B57](goal-cards-base.md#p15-b57)|[P15-P17](goal-cards-act.md#p15-p17)、[P15-P19](goal-cards-act.md#p15-p19)、[P15-P21](goal-cards-act.md#p15-p21)、[P15-P24](goal-cards-act.md#p15-p24)、[P15-P25](goal-cards-act.md#p15-p25)、[P15-T12](goal-cards-tools.md#p15-t12)、[P15-T17](goal-cards-tools.md#p15-t17)|
|`crates/agent-std/src/ext/actions.rs`|[P15-P07](goal-cards-act.md#p15-p07)|[P15-P08](goal-cards-act.md#p15-p08)、[P15-P09](goal-cards-act.md#p15-p09)、[P15-P23](goal-cards-act.md#p15-p23)|
|`crates/agent-std/src/ext/actions.rs`|[P15-P08](goal-cards-act.md#p15-p08)|[P15-P23](goal-cards-act.md#p15-p23)|
|`crates/agent-std/src/ext/actions.rs`|[P15-P09](goal-cards-act.md#p15-p09)|[P15-P23](goal-cards-act.md#p15-p23)|
|`crates/agent-std/src/ext/actions.rs`|[P15-P14](goal-cards-act.md#p15-p14)|[P15-P17](goal-cards-act.md#p15-p17)、[P15-T17](goal-cards-tools.md#p15-t17)|
|`crates/agent-std/src/ext/actions.rs`|[P15-P17](goal-cards-act.md#p15-p17)|[P15-P18](goal-cards-act.md#p15-p18)、[P15-P19](goal-cards-act.md#p15-p19)、[P15-P21](goal-cards-act.md#p15-p21)、[P15-P24](goal-cards-act.md#p15-p24)、[P15-P25](goal-cards-act.md#p15-p25)、[P15-T12](goal-cards-tools.md#p15-t12)、[P15-T17](goal-cards-tools.md#p15-t17)|
|`crates/agent-std/src/ext/actions.rs`|[P15-P18](goal-cards-act.md#p15-p18)|[P15-P19](goal-cards-act.md#p15-p19)、[P15-P21](goal-cards-act.md#p15-p21)、[P15-T17](goal-cards-tools.md#p15-t17)|
|`crates/agent-std/src/ext/actions.rs`|[P15-P19](goal-cards-act.md#p15-p19)|[P15-P21](goal-cards-act.md#p15-p21)、[P15-P24](goal-cards-act.md#p15-p24)、[P15-P25](goal-cards-act.md#p15-p25)、[P15-T12](goal-cards-tools.md#p15-t12)、[P15-T17](goal-cards-tools.md#p15-t17)|
|`crates/agent-std/src/ext/actions.rs`|[P15-P21](goal-cards-act.md#p15-p21)|[P15-P25](goal-cards-act.md#p15-p25)、[P15-T17](goal-cards-tools.md#p15-t17)|
|`crates/agent-std/src/ext/actions.rs`|[P15-P22](goal-cards-act.md#p15-p22)|[P15-P23](goal-cards-act.md#p15-p23)|
|`crates/agent-std/src/ext/actions.rs`|[P15-P24](goal-cards-act.md#p15-p24)|[P15-P25](goal-cards-act.md#p15-p25)、[P15-T17](goal-cards-tools.md#p15-t17)|
|`crates/agent-std/src/ext/actions.rs`|[P15-P25](goal-cards-act.md#p15-p25)|[P15-T12](goal-cards-tools.md#p15-t12)、[P15-T17](goal-cards-tools.md#p15-t17)|
|`crates/agent-std/src/ext/actions.rs`|[P15-T12](goal-cards-tools.md#p15-t12)|[P15-T17](goal-cards-tools.md#p15-t17)|
|`crates/agent-std/src/ext/breaker.rs`|[P15-L01](goal-cards-ledger.md#p15-l01)|[P15-L02](goal-cards-ledger.md#p15-l02)|
|`crates/agent-std/src/ext/labels.rs`|[P15-M30](goal-cards-route.md#p15-m30)|[P15-P15](goal-cards-act.md#p15-p15)、[P15-P24](goal-cards-act.md#p15-p24)、[P15-P25](goal-cards-act.md#p15-p25)|
|`crates/agent-std/src/ext/labels.rs`|[P15-P14](goal-cards-act.md#p15-p14)|[P15-P15](goal-cards-act.md#p15-p15)|
|`crates/agent-std/src/ext/labels.rs`|[P15-P15](goal-cards-act.md#p15-p15)|[P15-P24](goal-cards-act.md#p15-p24)、[P15-P25](goal-cards-act.md#p15-p25)、[P15-P26](goal-cards-act.md#p15-p26)|
|`crates/agent-std/src/ext/labels.rs`|[P15-P25](goal-cards-act.md#p15-p25)|[P15-P26](goal-cards-act.md#p15-p26)|
|`crates/agent-std/src/ext/mcp/tool.rs`|[P15-E36](goal-cards-box.md#p15-e36)|[P15-T05](goal-cards-tools.md#p15-t05)、[P15-T22](goal-cards-tools.md#p15-t22)|
|`crates/agent-std/src/ext/mcp/tool.rs`|[P15-T05](goal-cards-tools.md#p15-t05)|[P15-T12](goal-cards-tools.md#p15-t12)、[P15-T22](goal-cards-tools.md#p15-t22)|
|`crates/agent-std/src/ext/permissions.rs`|[P15-B57](goal-cards-base.md#p15-b57)|[P15-P15](goal-cards-act.md#p15-p15)、[P15-P26](goal-cards-act.md#p15-p26)|
|`crates/agent-std/src/ext/permissions.rs`|[P15-P06](goal-cards-act.md#p15-p06)|[P15-P22](goal-cards-act.md#p15-p22)|
|`crates/agent-std/src/ext/permissions.rs`|[P15-P15](goal-cards-act.md#p15-p15)|[P15-P18](goal-cards-act.md#p15-p18)、[P15-P19](goal-cards-act.md#p15-p19)、[P15-P21](goal-cards-act.md#p15-p21)|
|`crates/agent-std/src/ext/permissions.rs`|[P15-P19](goal-cards-act.md#p15-p19)|[P15-P26](goal-cards-act.md#p15-p26)|
|`crates/agent-std/src/mcp/cli_tool.rs`|[P15-C32](goal-cards-connect.md#p15-c32)|[P15-C51](goal-cards-connect.md#p15-c51)|
|`crates/agent-std/src/mcp/cli_tool.rs`|[P15-C51](goal-cards-connect.md#p15-c51)|[P15-E38](goal-cards-box.md#p15-e38)|
|`crates/agent-std/src/mcp/pool.rs`|[P15-B49](goal-cards-base.md#p15-b49)|[P15-C08](goal-cards-connect.md#p15-c08)、[P15-C30](goal-cards-connect.md#p15-c30)、[P15-C32](goal-cards-connect.md#p15-c32)、[P15-C33](goal-cards-connect.md#p15-c33)、[P15-E38](goal-cards-box.md#p15-e38)、[P15-P26](goal-cards-act.md#p15-p26)|
|`crates/agent-std/src/mcp/pool.rs`|[P15-C03](goal-cards-connect.md#p15-c03)|[P15-C30](goal-cards-connect.md#p15-c30)|
|`crates/agent-std/src/mcp/pool.rs`|[P15-C08](goal-cards-connect.md#p15-c08)|[P15-C30](goal-cards-connect.md#p15-c30)、[P15-C32](goal-cards-connect.md#p15-c32)、[P15-E38](goal-cards-box.md#p15-e38)、[P15-P26](goal-cards-act.md#p15-p26)|
|`crates/agent-std/src/mcp/pool.rs`|[P15-C30](goal-cards-connect.md#p15-c30)|[P15-C32](goal-cards-connect.md#p15-c32)、[P15-C33](goal-cards-connect.md#p15-c33)、[P15-E38](goal-cards-box.md#p15-e38)、[P15-P26](goal-cards-act.md#p15-p26)|
|`crates/agent-std/src/mcp/pool.rs`|[P15-C33](goal-cards-connect.md#p15-c33)|[P15-P26](goal-cards-act.md#p15-p26)|
|`crates/agent-std/src/mcp/spec.rs`|[P15-C08](goal-cards-connect.md#p15-c08)|[P15-K11](goal-cards-find.md#p15-k11)|
|`crates/agent-std/src/mcp/spec.rs`|[P15-C30](goal-cards-connect.md#p15-c30)|[P15-C52](goal-cards-connect.md#p15-c52)、[P15-K11](goal-cards-find.md#p15-k11)|
|`crates/agent-std/src/mcp/spec.rs`|[P15-C32](goal-cards-connect.md#p15-c32)|[P15-C52](goal-cards-connect.md#p15-c52)|
|`crates/agent-std/src/mcp/spec.rs`|[P15-C42](goal-cards-connect.md#p15-c42)|[P15-W09](goal-cards-auto.md#p15-w09)|
|`crates/agent-std/src/mcp/spec.rs`|[P15-C52](goal-cards-connect.md#p15-c52)|[P15-E38](goal-cards-box.md#p15-e38)、[P15-K11](goal-cards-find.md#p15-k11)|
|`crates/agent-std/src/pick/ext.rs`|[P15-T06](goal-cards-tools.md#p15-t06)|[P15-T08](goal-cards-tools.md#p15-t08)|
|`crates/agent-std/src/pick/ext.rs`|[P15-T08](goal-cards-tools.md#p15-t08)|[P15-T30](goal-cards-tools.md#p15-t30)|
|`crates/agent-std/src/pick/ext.rs`|[P15-T30](goal-cards-tools.md#p15-t30)|[P15-T34](goal-cards-tools.md#p15-t34)|
|`crates/agent-std/src/provider/anthropic.rs`|[P15-B15](goal-cards-base.md#p15-b15)|[P15-M05](goal-cards-route.md#p15-m05)、[P15-M06](goal-cards-route.md#p15-m06)|
|`crates/agent-std/src/provider/anthropic.rs`|[P15-M14](goal-cards-route.md#p15-m14)|[P15-M31](goal-cards-route.md#p15-m31)|
|`crates/agent-std/src/provider/calls.rs`|[P15-B51](goal-cards-base.md#p15-b51)|[P15-M29](goal-cards-route.md#p15-m29)|
|`crates/agent-std/src/provider/http.rs`|[P15-E12](goal-cards-box.md#p15-e12)|[P15-M03](goal-cards-route.md#p15-m03)|
|`crates/agent-std/src/provider/openai_compat.rs`|[P15-B15](goal-cards-base.md#p15-b15)|[P15-M07](goal-cards-route.md#p15-m07)|
|`crates/agent-std/src/registration.rs`|[P15-B12](goal-cards-base.md#p15-b12)|[P15-E20](goal-cards-box.md#p15-e20)、[P15-M13](goal-cards-route.md#p15-m13)|
|`crates/agent-std/src/registration.rs`|[P15-E20](goal-cards-box.md#p15-e20)|[P15-M13](goal-cards-route.md#p15-m13)|
|`crates/agent-std/src/save/state.rs`|[P15-L02](goal-cards-ledger.md#p15-l02)|[P15-P04](goal-cards-act.md#p15-p04)、[P15-T01](goal-cards-tools.md#p15-t01)|
|`crates/agent-std/src/save/state.rs`|[P15-P02](goal-cards-act.md#p15-p02)|[P15-T01](goal-cards-tools.md#p15-t01)|
|`crates/agent-std/src/save/state.rs`|[P15-P04](goal-cards-act.md#p15-p04)|[P15-T01](goal-cards-tools.md#p15-t01)|
|`crates/agent-std/src/setup/build.rs`|[P15-E37](goal-cards-box.md#p15-e37)|[P15-T05](goal-cards-tools.md#p15-t05)、[P15-T34](goal-cards-tools.md#p15-t34)|
|`crates/agent-std/src/setup/build.rs`|[P15-K12](goal-cards-find.md#p15-k12)|[P15-T28](goal-cards-tools.md#p15-t28)|
|`crates/agent-std/src/setup/names.rs`|[P15-G06](goal-cards-skeleton.md#p15-g06)|[P15-T34](goal-cards-tools.md#p15-t34)|
|`crates/agent-std/src/setup/packs/check.rs`|[P15-B41](goal-cards-base.md#p15-b41)|[P15-E37](goal-cards-box.md#p15-e37)、[P15-T35](goal-cards-tools.md#p15-t35)|
|`crates/agent-std/src/setup/packs/check.rs`|[P15-E37](goal-cards-box.md#p15-e37)|[P15-T35](goal-cards-tools.md#p15-t35)|
|`crates/agent-std/src/setup/packs/layer.rs`|[P15-B42](goal-cards-base.md#p15-b42)|[P15-B47](goal-cards-base.md#p15-b47)、[P15-T35](goal-cards-tools.md#p15-t35)|
|`crates/agent-std/src/setup/packs/layer.rs`|[P15-B52](goal-cards-base.md#p15-b52)|[P15-T35](goal-cards-tools.md#p15-t35)|
|`crates/agent-std/src/setup/packs/run.rs`|[P15-B47](goal-cards-base.md#p15-b47)|[P15-P25](goal-cards-act.md#p15-p25)|
|`crates/agent-std/src/setup/packs/run.rs`|[P15-P25](goal-cards-act.md#p15-p25)|[P15-T05](goal-cards-tools.md#p15-t05)、[P15-T16](goal-cards-tools.md#p15-t16)、[P15-T19](goal-cards-tools.md#p15-t19)|
|`crates/agent-std/src/setup/packs/run.rs`|[P15-T16](goal-cards-tools.md#p15-t16)|[P15-T17](goal-cards-tools.md#p15-t17)、[P15-T19](goal-cards-tools.md#p15-t19)|
|`crates/agent-std/src/setup/packs/run.rs`|[P15-T17](goal-cards-tools.md#p15-t17)|[P15-T19](goal-cards-tools.md#p15-t19)|
|`crates/agent-std/src/setup/packs/store.rs`|[P15-B26](goal-cards-base.md#p15-b26)|[P15-B41](goal-cards-base.md#p15-b41)、[P15-B42](goal-cards-base.md#p15-b42)|
|`crates/agent-std/src/setup/packs/store.rs`|[P15-B27](goal-cards-base.md#p15-b27)|[P15-T35](goal-cards-tools.md#p15-t35)|
|`crates/agent-std/src/setup/plan.rs`|[P15-B57](goal-cards-base.md#p15-b57)|[P15-K07](goal-cards-find.md#p15-k07)、[P15-T35](goal-cards-tools.md#p15-t35)|
|`crates/agent-std/src/setup/plan.rs`|[P15-K07](goal-cards-find.md#p15-k07)|[P15-P26](goal-cards-act.md#p15-p26)、[P15-T35](goal-cards-tools.md#p15-t35)|
|`crates/agent-std/src/setup/plan.rs`|[P15-P26](goal-cards-act.md#p15-p26)|[P15-T35](goal-cards-tools.md#p15-t35)|
|`crates/agent-std/src/setup/sessions.rs`|[P15-B55](goal-cards-base.md#p15-b55)|[P15-S15](goal-cards-gateway.md#p15-s15)|
|`crates/agent-std/src/setup/sessions.rs`|[P15-B58](goal-cards-base.md#p15-b58)|[P15-S15](goal-cards-gateway.md#p15-s15)|
|`crates/agent-std/src/tools/bash.rs`|[P15-B45](goal-cards-base.md#p15-b45)|[P15-E23](goal-cards-box.md#p15-e23)、[P15-E32](goal-cards-box.md#p15-e32)、[P15-P16](goal-cards-act.md#p15-p16)、[P15-P24](goal-cards-act.md#p15-p24)|
|`crates/agent-std/src/tools/bash.rs`|[P15-E23](goal-cards-box.md#p15-e23)|[P15-E32](goal-cards-box.md#p15-e32)、[P15-P16](goal-cards-act.md#p15-p16)、[P15-P18](goal-cards-act.md#p15-p18)|
|`crates/agent-std/src/tools/bash.rs`|[P15-E32](goal-cards-box.md#p15-e32)|[P15-P16](goal-cards-act.md#p15-p16)、[P15-P18](goal-cards-act.md#p15-p18)、[P15-P24](goal-cards-act.md#p15-p24)|
|`crates/agent-std/src/tools/bash.rs`|[P15-P16](goal-cards-act.md#p15-p16)|[P15-P18](goal-cards-act.md#p15-p18)、[P15-P24](goal-cards-act.md#p15-p24)|
|`crates/agent-std/src/tools/browser.rs`|[P15-T14](goal-cards-tools.md#p15-t14)|[P15-T32](goal-cards-tools.md#p15-t32)|
|`crates/agent-std/src/tools/edit.rs`|[P15-E20](goal-cards-box.md#p15-e20)|[P15-T01](goal-cards-tools.md#p15-t01)|
|`crates/agent-std/src/tools/edit.rs`|[P15-E31](goal-cards-box.md#p15-e31)|[P15-T01](goal-cards-tools.md#p15-t01)|
|`crates/agent-std/src/tools/find_tool.rs`|[P15-M39](goal-cards-route.md#p15-m39)|[P15-T27](goal-cards-tools.md#p15-t27)|
|`crates/agent-std/tests/act/act_daily.rs`|[P15-P14](goal-cards-act.md#p15-p14)|[P15-P16](goal-cards-act.md#p15-p16)|
|`crates/agent-std/tests/act/act_daily.rs`|[P15-P16](goal-cards-act.md#p15-p16)|[P15-P21](goal-cards-act.md#p15-p21)|
|`crates/agent-std/tests/base/prompts_split.rs`|[P15-E23](goal-cards-box.md#p15-e23)|[P15-M39](goal-cards-route.md#p15-m39)|
|`crates/agent-std/tests/env_local.rs`|[P15-L92](goal-cards-ledger.md#p15-l92)|[P15-L95](goal-cards-ledger.md#p15-l95)|
|`crates/agent-std/tests/perf.rs`|[P15-L92](goal-cards-ledger.md#p15-l92)|[P15-L94](goal-cards-ledger.md#p15-l94)|
|`docs/04-spec/16-ci-and-gates.md`|[P1-X43](goal-cards-batch0.md#p1-x43)|[P1-X45](goal-cards-batch0.md#p1-x45)、[P1-X49](goal-cards-batch0.md#p1-x49)|
|`docs/05-runbook.md`|[P1-X43](goal-cards-batch0.md#p1-x43)|[P1-X48](goal-cards-batch0.md#p1-x48)|
|`docs/06-topology.md`|[P1-X43](goal-cards-batch0.md#p1-x43)|[P1-X44](goal-cards-batch0.md#p1-x44)|
|`docs/guide/fix.md`|[P15-B39](goal-cards-base.md#p15-b39)|[P15-N06](goal-cards-memory.md#p15-n06)、[P15-S26](goal-cards-gateway.md#p15-s26)|
|`docs/guide/fix.md`|[P15-N06](goal-cards-memory.md#p15-n06)|[P15-S26](goal-cards-gateway.md#p15-s26)|
|`evals/batch.py`|[P15-D06](goal-cards-dev.md#p15-d06)|[P15-D43](goal-cards-dev.md#p15-d43)|
|`evals/daily.json`|[P15-X08](goal-cards-cross.md#p15-x08)|[P15-X11](goal-cards-cross.md#p15-x11)|
|`packs/connectors/connections/github.toml`|[P15-K11](goal-cards-find.md#p15-k11)|[P15-T40](goal-cards-tools.md#p15-t40)|
|`packs/connectors/pack.toml`|[P15-T24](goal-cards-tools.md#p15-t24)|[P15-T25](goal-cards-tools.md#p15-t25)|
|`packs/docs/pack.toml`|[P15-T19](goal-cards-tools.md#p15-t19)|[P15-T20](goal-cards-tools.md#p15-t20)|
|`packs/web/tools/browser.mjs`|[P15-T13](goal-cards-tools.md#p15-t13)|[P15-T31](goal-cards-tools.md#p15-t31)|
|`tests/data/compat/v0.3.0/counts.json / tests/data/compat`|[P15-G06](goal-cards-skeleton.md#p15-g06)|[P15-S41](goal-cards-gateway.md#p15-s41)|
|`tools/gate.py`|[P1-X49](goal-cards-batch0.md#p1-x49)|[P1-X56](goal-cards-batch0.md#p1-x56)|
|`tools/tests/test_checks.py`|[P1-X43](goal-cards-batch0.md#p1-x43)|[P1-X55](goal-cards-batch0.md#p1-x55)、[P1-X56](goal-cards-batch0.md#p1-x56)、[P15-D01](goal-cards-dev.md#p15-d01)、[P15-D27](goal-cards-dev.md#p15-d27)|
|`tools/tests/test_checks.py`|[P1-X45](goal-cards-batch0.md#p1-x45)|[P1-X48](goal-cards-batch0.md#p1-x48)、[P1-X55](goal-cards-batch0.md#p1-x55)、[P15-D01](goal-cards-dev.md#p15-d01)、[P15-D27](goal-cards-dev.md#p15-d27)|
|`tools/tests/test_checks.py`|[P1-X48](goal-cards-batch0.md#p1-x48)|[P1-X55](goal-cards-batch0.md#p1-x55)、[P1-X56](goal-cards-batch0.md#p1-x56)|
|`tools/tests/test_checks.py`|[P1-X55](goal-cards-batch0.md#p1-x55)|[P1-X56](goal-cards-batch0.md#p1-x56)、[P15-D01](goal-cards-dev.md#p15-d01)、[P15-D27](goal-cards-dev.md#p15-d27)|
|`tools/tests/test_checks.py`|[P1-X56](goal-cards-batch0.md#p1-x56)|[P15-D27](goal-cards-dev.md#p15-d27)|
