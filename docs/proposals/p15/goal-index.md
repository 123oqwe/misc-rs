# 从问题定位到唯一主记录

[首页](goal.md) · [批零与状态口径](goal-baseline.md) · [需求](goal-trace.md) · [开发手册](goal-execute.md) · [文件](goal-files.md) · [外环](goal-outer.md)

[act](goal-cards-act.md) · [auto](goal-cards-auto.md) · [base](goal-cards-base.md) · [batch0](goal-cards-batch0.md) · [box](goal-cards-box.md) · [connect](goal-cards-connect.md) · [cross](goal-cards-cross.md) · [dev](goal-cards-dev.md) · [find](goal-cards-find.md) · [flow](goal-cards-flow.md) · [gateway](goal-cards-gateway.md) · [ledger](goal-cards-ledger.md) · [memory](goal-cards-memory.md) · [route](goal-cards-route.md) · [runner](goal-cards-runner.md) · [skeleton](goal-cards-skeleton.md) · [team](goal-cards-team.md) · [tools](goal-cards-tools.md) · [verify](goal-cards-verify.md)

核档 17 · 保留 409 · 改约 84 · 补验 60 · 纠偏 17 · 保线 1 · 后置 13。这是处置主类，分项以专题的反例与边界为准。改约是候选数，不是必须改代码的数量。

## 读法与可直接采用的字段规则

每个 ID 只有一处三级标题作为主记录。筛选下表的批和标准，跳到主记录，按原件行号读字段。红绿命令是将来在对应环境的原命令，非本轮执行记录。模块对应《10》，块片对应登记，二者不是同一维度。轴是本次对模块与反例的审查标签，不是偷偷改写 covers。
扩＝可扩展、选＝可选择、替＝可替换、删＝可删除、组＝可组合、定＝可自定义流程、控＝可控、复＝可恢复。

1. **事实**。主记录按原 what、read、contract 与 cases、how.steps、文件集和 CI 证据分开。为展示对标点和引用做了转写。逐字内容以原件为准。路径命中只算精确文件，不推断通配范围的每个文件。已有文件不说明新符号已交付。编号重名必须按卡号、测试名和目标程序三元组核。挑战与 case 的关联以原登记为准。
2. **处置**。保留指该卡原分工能承载本层目标，需保住列出的反例和正控，按原批交付。核档指已合入，查版本欠证，真偏差另开修复。保线按已生效的新线。纠偏只更正来源、责任、先后或矛盾，不改变已发布结果。补验不增加产品能力。改约是可选方案，只有 owner 裁决另立范围并正式修订后才进相应卡。后置指该卡已有交付仍按原批，附加要求到指定能力具备才复议，未采纳则不做。任何补验若需要现行契约外能力，分离该分支走改约，不能用测试扩大范围。
3. **拟改文本**。有差异时对照原件改指定句。纠正文义的验收号是复核条目，已有同义用例按原名逐项核，不重造用例。新增行为的“验收差异”用 review_ 开头的名字作为候选 cases.name，给定原例独立夹具及所列增量，执行所列操作，结果逐项精确比较。多组以输入表逐行编号，任一错误使整例失败。若专题逐例已命名，使用专题名，review_ 只作关联号。保留旧断言与全部原门。每一个新例独占一行 cases，新增可观察成功项写 contract.accept、失败条件写 reject、误拒对照列 benign，追加到相应 how.steps.green、contract.groups，一并核 how.red 的逐名原因。旧例被前移必须经单独小 PR 批准首绿保护，不能在工程分支临时改 expect。
4. **写入与门**。计划内采用该卡原 read、how.use 和所列源文件，按原步骤顺序，新增断言跟对应原步骤，新增恢复分支跟持久化步骤。无对应步骤先审小 PR。主记录的取证路径是测试程序入口，涉及多程序按原卡 tests 的职责分流，不能据此向不相关测试文件增写。骨架与纯说明按其原门。原 red_cmd、green_cmd 覆盖新增名才复用，否则先在命令中并入同目标测试选择器并让独立者用逐名输出验明，不能只改测试源。os 按卡与单例的适用交集，再满足骨架/批门更严的矩阵。
5. **外环与后继**。主记录列直接前后置和 how.use 反查。竞争路径按[排程](goal-schedule.md)原锁。无统一新锁、新边、新文件权限或新公共 trait。涉及真实接缝由独立外环作者同步提同名登记的增强差异，逐 case 核 real、by、late、on，不改到期和已绿保护。改题、改评分或扩范围须先独立评审。需要新证据时按[执行模板](goal-execute.md)分别对好输入、坏输入、重复、竞争、断电、无错对照和改坏后红取证，不能把开发者自报当外环。
6. **回退和重开**。本页和各专题不替代正式契约。未批准按已冻结契约，已确认矛盾先停相关卡。按原题无法观察结果、上游类型不能兼容、调用来源无法判别、预算或权限可绕、旧日志丢失、试验或实机证据反转时重开对应主记录，沿“解锁”和“直接使用者”查连锁影响。恢复必须用仍有效的版本与权限，退规划 PR 不撤旧证据。

## 分批入口

### 批 0（17）

|主记录|处置|标准|轮|交付|
|---|---|---|---|---|
|[P1-X42](goal-cards-batch0.md#p1-x42)|核档|控复|已合|1.5 的规划进仓库，先总文件和第 0 批，二期旧卡摘下来，方向文档改口|
|[P1-X43](goal-cards-batch0.md#p1-x43)|核档|控复|已合|改掉文档里和事实不符的地方。评测的三个毛病|
|[P1-X44](goal-cards-batch0.md#p1-x44)|核档|控复|已合|计划工具认得 1.5，编号、批次、谁能派、整张图天天查|
|[P1-X45](goal-cards-batch0.md#p1-x45)|核档|控复|已合|复用原 CI，切换执行机并检查改动行的变异|
|[P1-X47](goal-cards-batch0.md#p1-x47)|核档|组控复|已合|测试设施，断电点、换假函数、投递捣乱器、假外部世界、独立核账|
|[P1-X48](goal-cards-batch0.md#p1-x48)|核档|控复|已合|手册、审查规则和阶段验收切换到新卡|
|[P1-X49](goal-cards-batch0.md#p1-x49)|核档|控复|已合|外环，job 级检查先登记、先红。该绿的不绿就挡。两块接没接上看记录|
|[P1-X55](goal-cards-batch0.md#p1-x55)|核档|控复|已合|改了卡外的、测试没先红的，当场拦下来|
|[P1-X56](goal-cards-batch0.md#p1-x56)|核档|控复|已合|批门复用 manual 的 batch 和 gate.py，发版再核两条|
|[P15-D01](goal-cards-dev.md#p15-d01)|核档|控复|已合|小试验作业。先试 SQLite|
|[P15-D27](goal-cards-dev.md#p15-d27)|核档|控复|已合|两个库先试再定，输入行、本机 MCP|
|[P15-E01](goal-cards-box.md#p15-e01)|核档|选控|已合|三个隐藏子命令|
|[P15-E33](goal-cards-box.md#p15-e33)|核档|选控|已合|小试验 T2 T3 T4，隔离规则先在真系统上走一遍|
|[P15-L92](goal-cards-ledger.md#p15-l92)|核档|控复|已合|修 #407，五条测试的等法与 store_put 证据|
|[P15-L93](goal-cards-ledger.md#p15-l93)|核档|控复|已合|修 #435，同一刻多个拨钟等待者取消一个不丢 .next|
|[P15-L94](goal-cards-ledger.md#p15-l94)|核档|控复|已合|修 #451，store_list_vs_log_size 量三轮取中间|
|[P15-L95](goal-cards-ledger.md#p15-l95)|核档|控复|已合|修 #460，cancel_kills 命令不另起程序|

### 批 1（195）

|主记录|处置|标准|轮|交付|
|---|---|---|---|---|
|[P15-G01](goal-cards-skeleton.md#p15-g01)|补验|扩选替删组定控复|1|批 1 骨架一，四个新包的空壳和依赖|
|[P15-G02](goal-cards-skeleton.md#p15-g02)|纠偏|扩选替删组定控复|2|批 1 骨架二，运行时、默认实现、命令行|
|[P15-G03](goal-cards-skeleton.md#p15-g03)|纠偏|扩选替删组定控复|2|批 1 骨架三，图规则的类型和向量格式|
|[P15-G04](goal-cards-skeleton.md#p15-g04)|改约|扩选替删组定控复|3|批 1 骨架四，运行器的表、客户端类型、测试件|
|[P15-B01](goal-cards-base.md#p15-b01)|保留|控复|4|关闭会话、宿主句柄|
|[P15-E02](goal-cards-box.md#p15-e02)|纠偏|选控|4|路径规则和默认清单|
|[P15-F01](goal-cards-flow.md#p15-f01)|保留|定复|4|参考模型|
|[P15-F04](goal-cards-flow.md#p15-f04)|保留|组定控|4|取值和条件|
|[P15-F05](goal-cards-flow.md#p15-f05)|保留|组定控|4|输出格式|
|[P15-F13](goal-cards-flow.md#p15-f13)|保留|定控复|4|资源撞不撞|
|[P15-P01](goal-cards-act.md#p15-p01)|保留|选控复|4|三档权限档和 class 键|
|[P15-R01](goal-cards-runner.md#p15-r01)|保留|控复|4|写线程和读连接|
|[P15-B02](goal-cards-base.md#p15-b02)|保留|控复|5|事件钩子排队|
|[P15-F02](goal-cards-flow.md#p15-f02)|保留|定复|5|生成向量|
|[P15-F03](goal-cards-flow.md#p15-f03)|保留|组定控|5|编号、读图|
|[P15-F12](goal-cards-flow.md#p15-f12)|保留|定控复|5|重试、打转|
|[P15-M01](goal-cards-route.md#p15-m01)|补验|选控|5|模型资料和费用|
|[P15-P02](goal-cards-act.md#p15-p02)|改约|控|5|工具归类|
|[P15-R47](goal-cards-runner.md#p15-r47)|保留|控复|5|事件流水|
|[P15-X01](goal-cards-cross.md#p15-x01)|保留|组控复|5|场景的架子|
|[P15-B04](goal-cards-base.md#p15-b04)|保留|控复|6|注入和看请求|
|[P15-E03](goal-cards-box.md#p15-e03)|保留|选控|6|本机环境拆成两步|
|[P15-E06](goal-cards-box.md#p15-e06)|保留|选控|6|隔离里的帮手|
|[P15-F06](goal-cards-flow.md#p15-f06)|纠偏|组定控|6|图检查，结构|
|[P15-F07](goal-cards-flow.md#p15-f07)|改约|定控复|6|事件和折叠|
|[P15-P03](goal-cards-act.md#p15-p03)|保留|控|6|命令归类|
|[P15-P04](goal-cards-act.md#p15-p04)|改约|选控复|6|授权文件|
|[P15-R46](goal-cards-runner.md#p15-r46)|保留|扩选替删控|6|parts.rs，固定的表收成一处|
|[P15-B05](goal-cards-base.md#p15-b05)|保留|控复|7|落盘前全覆盖|
|[P15-B10](goal-cards-base.md#p15-b10)|改约|扩选替删组控|7|配置的键、目录和读取|
|[P15-E04](goal-cards-box.md#p15-e04)|保留|选控|7|macOS 规则文字|
|[P15-E05](goal-cards-box.md#p15-e05)|保留|选控|7|Linux 参数|
|[P15-E08](goal-cards-box.md#p15-e08)|保留|删控复|7|看门、租约、清理|
|[P15-E09](goal-cards-box.md#p15-e09)|保留|选替控|7|容器引擎的参数|
|[P15-F08](goal-cards-flow.md#p15-f08)|保留|定控复|7|就绪和推导|
|[P15-P05](goal-cards-act.md#p15-p05)|改约|选控复|7|一次判断|
|[P15-B06](goal-cards-base.md#p15-b06)|纠偏|控复|8|再查一遍、图片暂存、记号换回|
|[P15-E07](goal-cards-box.md#p15-e07)|补验|选控|8|sandbox 环境接起来|
|[P15-E10](goal-cards-box.md#p15-e10)|补验|选替控|8|container 环境接起来|
|[P15-F09](goal-cards-flow.md#p15-f09)|改约|定控复|8|开始、现在该做什么|
|[P15-F14](goal-cards-flow.md#p15-f14)|保留|定控复|8|预算和外部动作的算式|
|[P15-M03](goal-cards-route.md#p15-m03)|保留|扩替控|8|报错翻成十六种|
|[P15-M05](goal-cards-route.md#p15-m05)|保留|扩替控|8|来源行、材料包装、格式清洗|
|[P15-X32](goal-cards-cross.md#p15-x32)|保留|组控复|8|外环，运行、副本和出口、放行、隔离、装配接起来|
|[P15-B03](goal-cards-base.md#p15-b03)|补验|控复|9|重开能换、工具可见|
|[P15-B16](goal-cards-base.md#p15-b16)|保留|选删组控|9|角色和命令文件|
|[P15-E12](goal-cards-box.md#p15-e12)|保留|选控|9|主程序上网的检查|
|[P15-E16](goal-cards-box.md#p15-e16)|保留|选控复|9|探测|
|[P15-F16](goal-cards-flow.md#p15-f16)|保留|组定控复|9|重算哪些还算数|
|[P15-L03](goal-cards-ledger.md#p15-l03)|保留|控复|9|账户、默认上限、价格|
|[P15-M04](goal-cards-route.md#p15-m04)|保留|选控|9|共用冷却和调用记录|
|[P15-P22](goal-cards-act.md#p15-p22)|保留|选控复|9|放行以后记什么、改了规则马上算|
|[P15-B07](goal-cards-base.md#p15-b07)|保留|控复|10|一次性调模型、图片判断|
|[P15-B15](goal-cards-base.md#p15-b15)|保留|删控复|10|密钥，取、存、轮换|
|[P15-F10](goal-cards-flow.md#p15-f10)|保留|定控复|10|交结果、验收|
|[P15-F25](goal-cards-flow.md#p15-f25)|改约|组定控复|10|改图，改几个键、加步骤|
|[P15-L04](goal-cards-ledger.md#p15-l04)|保留|控复|10|预留、续片、退回|
|[P15-M10](goal-cards-route.md#p15-m10)|保留|选替组控|10|时间行、子目录说明|
|[P15-P07](goal-cards-act.md#p15-p07)|改约|控|10|写待办、跑之前再查|
|[P15-R07](goal-cards-runner.md#p15-r07)|保留|控复|10|推送|
|[P15-B24](goal-cards-base.md#p15-b24)|补验|选删组控|11|技能补全|
|[P15-F11](goal-cards-flow.md#p15-f11)|保留|定控复|11|暂停、取消、释放、等待、到点|
|[P15-L02](goal-cards-ledger.md#p15-l02)|保留|删控复|11|总停文件|
|[P15-L05](goal-cards-ledger.md#p15-l05)|保留|控复|11|同一个记账点|
|[P15-M06](goal-cards-route.md#p15-m06)|保留|扩替控|11|anthropic 补齐|
|[P15-M07](goal-cards-route.md#p15-m07)|保留|扩替控|11|openai_compat 补齐|
|[P15-M09](goal-cards-route.md#p15-m09)|保留|选替组控|11|todo 工具|
|[P15-P23](goal-cards-act.md#p15-p23)|保留|控|11|没有隔离时哪些命令算只读|
|[P15-F18](goal-cards-flow.md#p15-f18)|保留|定控复|12|选择函数|
|[P15-P06](goal-cards-act.md#p15-p06)|改约|选控复|12|预设|
|[P15-P08](goal-cards-act.md#p15-p08)|保留|控复|12|留存档点|
|[P15-R02](goal-cards-runner.md#p15-r02)|保留|控复|12|打开、迁移、备份|
|[P15-R03](goal-cards-runner.md#p15-r03)|保留|控复|12|事件、投影、收尾函数|
|[P15-R15](goal-cards-runner.md#p15-r15)|保留|替组控复|12|停稳以后怎么办|
|[P15-X33](goal-cards-cross.md#p15-x33)|保留|组控复|12|外环，运行、终端、入口接起来|
|[P15-X34](goal-cards-cross.md#p15-x34)|改约|组控复|12|外环，终端、运维接起来|
|[P15-A18](goal-cards-team.md#p15-a18)|保留|组控复|13|收件箱的存取|
|[P15-B11](goal-cards-base.md#p15-b11)|改约|扩选替删组控|13|合并和默认清单|
|[P15-L10](goal-cards-ledger.md#p15-l10)|纠偏|控复|13|外部动作账本|
|[P15-M08](goal-cards-route.md#p15-m08)|补验|选替控|13|选模型，硬条件和点名|
|[P15-P09](goal-cards-act.md#p15-p09)|保留|控复|13|撤回、改了哪些文件|
|[P15-R06](goal-cards-runner.md#p15-r06)|改约|选控|13|命令分派和去重|
|[P15-R09](goal-cards-runner.md#p15-r09)|保留|组定控复|13|看任务|
|[P15-W01](goal-cards-auto.md#p15-w01)|补验|定控复|13|等待，开和关|
|[P15-B12](goal-cards-base.md#p15-b12)|改约|扩选替删组控|14|load、build、快照副本|
|[P15-B18](goal-cards-base.md#p15-b18)|保留|删控复|14|全列、删除、抹正文|
|[P15-L07](goal-cards-ledger.md#p15-l07)|保留|选控复|14|待办|
|[P15-L13](goal-cards-ledger.md#p15-l13)|保留|删组控复|14|交付物|
|[P15-R16](goal-cards-runner.md#p15-r16)|改约|替组控复|14|会话里的 runner 扩展|
|[P15-R23](goal-cards-runner.md#p15-r23)|保留|选控|14|客户端，找到 Gateway，两种走法|
|[P15-S01](goal-cards-gateway.md#p15-s01)|补验|扩控复|14|本地接口和鉴权|
|[P15-W21](goal-cards-auto.md#p15-w21)|补验|定控复|14|等待，到点和认账|
|[P15-B13](goal-cards-base.md#p15-b13)|改约|扩选替删组控|15|热换和改配置|
|[P15-B14](goal-cards-base.md#p15-b14)|纠偏|扩选替删组控|15|目录和停用名单|
|[P15-L06](goal-cards-ledger.md#p15-l06)|保留|控复|15|对账、提醒、到顶|
|[P15-L12](goal-cards-ledger.md#p15-l12)|保留|删控复|15|Gateway 里的总停和放开|
|[P15-L25](goal-cards-ledger.md#p15-l25)|保留|选控复|15|点头以后，授权、改判、不重复问|
|[P15-M12](goal-cards-route.md#p15-m12)|保留|选替组控|15|压缩，钉住和检查|
|[P15-R11](goal-cards-runner.md#p15-r11)|补验|控复|15|调度循环和名额簿|
|[P15-X03](goal-cards-cross.md#p15-x03)|保留|组控复|15|场景，能读什么、写什么、连哪里、用谁的密钥|
|[P15-B20](goal-cards-base.md#p15-b20)|保线|选删组|16|提示词拆分|
|[P15-B21](goal-cards-base.md#p15-b21)|保留|扩选替删组控|16|包清单和检查|
|[P15-L08](goal-cards-ledger.md#p15-l08)|保留|选控复|16|会话批准一去一回、命令变成待办|
|[P15-M13](goal-cards-route.md#p15-m13)|保留|选替组控|16|压缩，阶梯、分块、退回|
|[P15-R05](goal-cards-runner.md#p15-r05)|保留|控复|16|抢锁、届号、启动和退出|
|[P15-R08](goal-cards-runner.md#p15-r08)|改约|组定控复|16|收任务、三种图|
|[P15-R13](goal-cards-runner.md#p15-r13)|保留|替组控复|16|工人和读日志记账|
|[P15-V01](goal-cards-verify.md#p15-v01)|后置|替定控复|16|接口、分层、重来不重做|
|[P15-E13](goal-cards-box.md#p15-e13)|保留|选控|17|名单代理|
|[P15-L11](goal-cards-ledger.md#p15-l11)|保留|控复|17|不明的动作去查|
|[P15-R10](goal-cards-runner.md#p15-r10)|改约|组定控复|17|改任务。task 工具|
|[P15-R14](goal-cards-runner.md#p15-r14)|改约|替组控复|17|会话执行器|
|[P15-R34](goal-cards-runner.md#p15-r34)|改约|替组控复|17|验收和停下来问你|
|[P15-S04](goal-cards-gateway.md#p15-s04)|保留|扩控复|17|gateway 命令|
|[P15-S05](goal-cards-gateway.md#p15-s05)|保留|控复|17|五段计时|
|[P15-S44](goal-cards-gateway.md#p15-s44)|保留|控复|17|这个任务用哪把钥匙|
|[P15-B17](goal-cards-base.md#p15-b17)|保留|选控复|18|命令行变薄、一次性调用|
|[P15-B38](goal-cards-base.md#p15-b38)|保留|选控复|18|对话的输入行|
|[P15-L09](goal-cards-ledger.md#p15-l09)|保留|选控复|18|到期和再提醒|
|[P15-R12](goal-cards-runner.md#p15-r12)|补验|控复|18|开跑前的关口|
|[P15-R17](goal-cards-runner.md#p15-r17)|保留|替组控复|18|submit 工具|
|[P15-R21](goal-cards-runner.md#p15-r21)|保留|控复|18|停机|
|[P15-R37](goal-cards-runner.md#p15-r37)|后置|扩选替删控|18|登记口|
|[P15-S03](goal-cards-gateway.md#p15-s03)|改约|扩控复|18|找到和拉起 Gateway|
|[P15-B22](goal-cards-base.md#p15-b22)|改约|扩选替删组控|19|包的装、升级、回退、删|
|[P15-B48](goal-cards-base.md#p15-b48)|保留|扩选替删组控|19|问别人的程序一句。没点头的不生效|
|[P15-E14](goal-cards-box.md#p15-e14)|保留|选控|19|名单接进隔离，能收紧|
|[P15-R20](goal-cards-runner.md#p15-r20)|改约|控复|19|重启恢复|
|[P15-R22](goal-cards-runner.md#p15-r22)|保留|控复|19|会话命令、分支、看实时内容|
|[P15-S07](goal-cards-gateway.md#p15-s07)|保留|控复|19|体检十二项|
|[P15-T01](goal-cards-tools.md#p15-t01)|补验|组控|19|按文件排队、写前查版本|
|[P15-V18](goal-cards-verify.md#p15-v18)|保留|组控|19|文件、提到的词、空结果，和改了哪些文件|
|[P15-B23](goal-cards-base.md#p15-b23)|补验|扩选替删组控|20|包接进装配、改名、run 工具|
|[P15-B36](goal-cards-base.md#p15-b36)|保留|删控复|20|密钥，遮盖、隐藏输入、secret 命令|
|[P15-B53](goal-cards-base.md#p15-b53)|保留|删控复|20|会话列表的函数|
|[P15-E11](goal-cards-box.md#p15-e11)|保留|选替控|20|容器限额和归因|
|[P15-S02](goal-cards-gateway.md#p15-s02)|保留|扩控复|20|推送|
|[P15-V03](goal-cards-verify.md#p15-v03)|保留|替定控复|20|契约套件和样本架子|
|[P15-X02](goal-cards-cross.md#p15-x02)|改约|组控复|20|场景，不明动作、预算、恢复、批准|
|[P15-X05](goal-cards-cross.md#p15-x05)|保留|控复|20|好用门，30 件平常事|
|[P15-E15](goal-cards-box.md#p15-e15)|保留|选控|21|带钥匙的转发口|
|[P15-E20](goal-cards-box.md#p15-e20)|保留|删控复|21|跑到外面、写到外面、提示|
|[P15-R19](goal-cards-runner.md#p15-r19)|保留|控复|21|看门狗。没活干就退|
|[P15-S09](goal-cards-gateway.md#p15-s09)|保留|控复|21|补密钥、改配置、关门|
|[P15-V02](goal-cards-verify.md#p15-v02)|保留|组控|21|命令和包里的验收器|
|[P15-X04](goal-cards-cross.md#p15-x04)|保留|组控复|21|场景，资源上限、停得干净、撤权、重启后|
|[P15-X26](goal-cards-cross.md#p15-x26)|保留|组控复|21|先走通最短的一条路|
|[P15-X31](goal-cards-cross.md#p15-x31)|保留|组控复|21|真的杀进程、真的写满盘，四条|
|[P15-B19](goal-cards-base.md#p15-b19)|保留|删控复|22|会话列表、doctor 改用装配|
|[P15-B25](goal-cards-base.md#p15-b25)|补验|扩选替删组控|22|pack 命令|
|[P15-D25](goal-cards-dev.md#p15-d25)|补验|组控复|22|四套契约测试，模型、工具、扩展、压缩器|
|[P15-E17](goal-cards-box.md#p15-e17)|保留|选控复|22|一次性准备、查依赖|
|[P15-L15](goal-cards-ledger.md#p15-l15)|保留|选控复|22|ask、approve、action 命令和审计|
|[P15-P10](goal-cards-act.md#p15-p10)|保留|选控复|22|allow 命令|
|[P15-R24](goal-cards-runner.md#p15-r24)|改约|选控|22|openagent task 命令|
|[P15-R42](goal-cards-runner.md#p15-r42)|保留|控复|22|电脑关了、睡了，那段不算时长|
|[P15-B33](goal-cards-base.md#p15-b33)|纠偏|选控复|23|对话里收工、收后台消息、总停|
|[P15-E18](goal-cards-box.md#p15-e18)|保留|组控复|23|建副本和丢弃|
|[P15-E28](goal-cards-box.md#p15-e28)|保留|选控|23|中途再藏几个路径|
|[P15-L14](goal-cards-ledger.md#p15-l14)|保留|删组控复|23|deliver 工具|
|[P15-L16](goal-cards-ledger.md#p15-l16)|保留|删控复|23|stop、resume 命令|
|[P15-L17](goal-cards-ledger.md#p15-l17)|纠偏|控复|23|花费汇总和 cost 命令|
|[P15-R18](goal-cards-runner.md#p15-r18)|改约|替组控复|23|直接跑工具|
|[P15-S06](goal-cards-gateway.md#p15-s06)|保留|替控复|23|开机服务|
|[P15-B34](goal-cards-base.md#p15-b34)|保留|选控复|24|批准菜单、/preset、工具行、价格可以不写|
|[P15-B37](goal-cards-base.md#p15-b37)|改约|选控复|24|命令行认得自己是谁起的|
|[P15-D02](goal-cards-dev.md#p15-d02)|保留|控复|24|变异测试的作业，先算钱，再跑|
|[P15-D05](goal-cards-dev.md#p15-d05)|补验|选控|24|真模型的批末作业。修正评分以后的新基线|
|[P15-D11](goal-cards-dev.md#p15-d11)|保留|组控复|24|故障清单和注入，每条都要证明自己打中了|
|[P15-D26](goal-cards-dev.md#p15-d26)|改约|组控复|24|执行器的契约测试|
|[P15-D30](goal-cards-dev.md#p15-d30)|补验|组控复|24|环境和存储的公共测试|
|[P15-K01](goal-cards-find.md#p15-k01)|保留|选替|24|小试验 T19，本机小模型跑不跑得动、许可证清不清楚|
|[P15-D03](goal-cards-dev.md#p15-d03)|保留|控复|25|每晚的作业，乱序、断网、反复开关隔离|
|[P15-D20](goal-cards-dev.md#p15-d20)|保留|控复|25|每次发版留一份样本|
|[P15-D31](goal-cards-dev.md#p15-d31)|保留|控复|25|性能，参考线会自己报，和上一批比|
|[P15-D36](goal-cards-dev.md#p15-d36)|保留|控复|25|脚本解释器先试再定|
|[P15-D44](goal-cards-dev.md#p15-d44)|保留|选控|25|批 1 的完成标志，题面、标准答案和判的脚本|
|[P15-E19](goal-cards-box.md#p15-e19)|保留|组控复|25|合并|
|[P15-E29](goal-cards-box.md#p15-e29)|保留|选控|25|十八个场景和报告|
|[P15-E30](goal-cards-box.md#p15-e30)|保留|选控|25|后台的 ssh-agent|
|[P15-E31](goal-cards-box.md#p15-e31)|保留|选控|26|会自己跑的文件，拦和提示|
|[P15-F21](goal-cards-flow.md#p15-f21)|保留|定控复|26|随机模拟，基础|
|[P15-L01](goal-cards-ledger.md#p15-l01)|保留|删控复|26|重复调用刹车|
|[P15-L23](goal-cards-ledger.md#p15-l23)|保留|删组控复|26|artifact 命令|
|[P15-P11](goal-cards-act.md#p15-p11)|保留|选控复|26|explain 命令|
|[P15-P12](goal-cards-act.md#p15-p12)|保留|控|26|40 个动作总测|
|[P15-R38](goal-cards-runner.md#p15-r38)|改约|组定控复|26|会话开任务，谁开的、权限比一比|
|[P15-R41](goal-cards-runner.md#p15-r41)|保留|控复|26|磁盘、内存紧的时候少跑|
|[P15-E34](goal-cards-box.md#p15-e34)|保留|选控|27|默认的隔离限内存、CPU、进程数、磁盘|
|[P15-S08](goal-cards-gateway.md#p15-s08)|补验|控复|27|修复和诊断包|
|[P15-S33](goal-cards-gateway.md#p15-s33)|保留|控复|27|密钥走到底|
|[P15-S35](goal-cards-gateway.md#p15-s35)|保留|替控复|27|能同时打开的文件数|
|[P15-S39](goal-cards-gateway.md#p15-s39)|保留|控复|27|openagent trace，一个任务每一步|
|[P15-X27](goal-cards-cross.md#p15-x27)|补验|扩选替删组定控复|27|扩展演练，第三方自己编一个程序|
|[P15-X06](goal-cards-cross.md#p15-x06)|保留|控复|28|批 1 的门|

### 批 2A（114）

|主记录|处置|标准|轮|交付|
|---|---|---|---|---|
|[P15-G05](goal-cards-skeleton.md#p15-g05)|后置|扩选替删组定控复|29|批 2A 骨架，能力包、网页、浏览器、外部钩子|
|[P15-B30](goal-cards-base.md#p15-b30)|改约|控复|30|工具太多时只给一部分、调用转发|
|[P15-C04](goal-cards-connect.md#p15-c04)|保留|扩选替删控|30|令牌|
|[P15-C05](goal-cards-connect.md#p15-c05)|保留|扩组控|30|连接文件和换字|
|[P15-E27](goal-cards-box.md#p15-e27)|改约|选控复|30|包的程序在哪起|
|[P15-K03](goal-cards-find.md#p15-k03)|保留|组控|30|切词和切段|
|[P15-P13](goal-cards-act.md#p15-p13)|保留|删控复|30|两个标记|
|[P15-X07](goal-cards-cross.md#p15-x07)|补验|组控复|30|场景，能力包、网页、数据|
|[P15-C01](goal-cards-connect.md#p15-c01)|保留|扩选替删控|31|连接池|
|[P15-E21](goal-cards-box.md#p15-e21)|保留|删控复|31|后台进程表|
|[P15-K04](goal-cards-find.md#p15-k04)|保留|选替控|31|本机算向量|
|[P15-T04](goal-cards-tools.md#p15-t04)|改约|扩选删控|31|挑工具的两个纯函数|
|[P15-T10](goal-cards-tools.md#p15-t10)|保留|组控|31|附件|
|[P15-X35](goal-cards-cross.md#p15-x35)|保留|组控复|31|外环，连接、材料去向、终端、入口、副本和出口、运行接起来|
|[P15-X40](goal-cards-cross.md#p15-x40)|补验|组控复|31|外环，工具接起来|
|[P15-X41](goal-cards-cross.md#p15-x41)|改约|组控复|31|外环，装东西、工具、找资料、运维、验收扩展、运行接起来|
|[P15-C03](goal-cards-connect.md#p15-c03)|保留|扩选替删控|32|远程和登录|
|[P15-D04](goal-cards-dev.md#p15-d04)|纠偏|控复|32|按改动挑能力包来测|
|[P15-P14](goal-cards-act.md#p15-p14)|保留|删控复|32|三条凑齐、谁能收、服务器自己会问|
|[P15-R30](goal-cards-runner.md#p15-r30)|保留|替组控复|32|停稳时还有东西没等到|
|[P15-T07](goal-cards-tools.md#p15-t07)|保留|选控复|32|网页转文字、来源|
|[P15-X08](goal-cards-cross.md#p15-x08)|保留|组控复|32|场景，文档、电脑、连接器、人接管|
|[P15-C02](goal-cards-connect.md#p15-c02)|保留|扩选替删|33|清单缓存和提示|
|[P15-C06](goal-cards-connect.md#p15-c06)|保留|扩组控|33|HTTP、命令行工具|
|[P15-K02](goal-cards-find.md#p15-k02)|保留|扩替组控|33|来源的口子、登记、合并|
|[P15-M14](goal-cards-route.md#p15-m14)|保留|扩替控|33|附件进上下文|
|[P15-X54](goal-cards-cross.md#p15-x54)|保留|组控复|33|外环，工具接起来|
|[P15-R26](goal-cards-runner.md#p15-r26)|补验|组定控复|34|能力包的数据区|
|[P15-T05](goal-cards-tools.md#p15-t05)|改约|扩选删控|34|find_tool 和 use_tool|
|[P15-T14](goal-cards-tools.md#p15-t14)|保留|替控复|34|网页动作分类|
|[P15-B47](goal-cards-base.md#p15-b47)|补验|扩选替删组控|35|包里写的输出格式、错误表、上限真的管用|
|[P15-E23](goal-cards-box.md#p15-e23)|保留|删控复|35|bash 放后台和叫醒|
|[P15-P21](goal-cards-act.md#p15-p21)|保留|控|35|浏览器归类|
|[P15-T06](goal-cards-tools.md#p15-t06)|保留|扩选删控|35|pick 扩展，技能、成败统计|
|[P15-T21](goal-cards-tools.md#p15-t21)|保留|选控复|35|电脑包，文件管理|
|[P15-T32](goal-cards-tools.md#p15-t32)|保留|替控复|35|网页包，清单、装浏览器|
|[P15-B26](goal-cards-base.md#p15-b26)|保留|扩替控|36|外部脚本钩子|
|[P15-E36](goal-cards-box.md#p15-e36)|保留|选控|36|隔离外的浏览器只看得到工作区里的文件|
|[P15-T08](goal-cards-tools.md#p15-t08)|保留|选控复|36|fetch|
|[P15-T15](goal-cards-tools.md#p15-t15)|保留|组控|36|数据包，python 工具|
|[P15-T18](goal-cards-tools.md#p15-t18)|保留|扩组控|36|文档包，读|
|[P15-C09](goal-cards-connect.md#p15-c09)|保留|扩组控|37|增量和全量|
|[P15-M34](goal-cards-route.md#p15-m34)|保留|选替组控|37|ask_user|
|[P15-T16](goal-cards-tools.md#p15-t16)|保留|组控|37|数据包，读写检查|
|[P15-T22](goal-cards-tools.md#p15-t22)|保留|选控复|37|虚拟桌面和设备模拟器|
|[P15-T23](goal-cards-tools.md#p15-t23)|保留|扩组控|37|连接器，前三份模板|
|[P15-C07](goal-cards-connect.md#p15-c07)|补验|扩组控|38|connect、mcp 命令|
|[P15-P16](goal-cards-act.md#p15-p16)|纠偏|选控复|38|跑到一半要密钥|
|[P15-T20](goal-cards-tools.md#p15-t20)|保留|扩组控|38|文档包，渲染检查|
|[P15-B43](goal-cards-base.md#p15-b43)|补验|控复|39|会话里面再开一个会话|
|[P15-P18](goal-cards-act.md#p15-p18)|保留|控|39|对象版本。命令行做的外部动作|
|[P15-S24](goal-cards-gateway.md#p15-s24)|保留|删控复|39|备份|
|[P15-T19](goal-cards-tools.md#p15-t19)|保留|扩组控|39|文档包，写和转换|
|[P15-T33](goal-cards-tools.md#p15-t33)|补验|扩选替删组控|39|脚本怎么算，协议、帮手进程、假模型|
|[P15-B27](goal-cards-base.md#p15-b27)|保留|扩选替删组控|40|从现成格式导入|
|[P15-B28](goal-cards-base.md#p15-b28)|保留|选控复|40|对话里的命令|
|[P15-P24](goal-cards-act.md#p15-p24)|保留|控|40|没去过的地方，网页里填、传文件、脚本往外发|
|[P15-R25](goal-cards-runner.md#p15-r25)|改约|选控|40|openagent 工具和命令样例|
|[P15-T11](goal-cards-tools.md#p15-t11)|保留|组控|40|view|
|[P15-T34](goal-cards-tools.md#p15-t34)|补验|扩选替删组控|40|run_script，脚本里叫已有的工具|
|[P15-K05](goal-cards-find.md#p15-k05)|保留|删控复|41|索引文件和后台|
|[P15-P17](goal-cards-act.md#p15-p17)|保留|控复|41|看文字差异|
|[P15-T09](goal-cards-tools.md#p15-t09)|保留|选控复|41|search|
|[P15-T38](goal-cards-tools.md#p15-t38)|保留|扩组控|41|对话里交文件，自己先打开看一遍|
|[P15-C08](goal-cards-connect.md#p15-c08)|保留|扩组控|42|回执和查询|
|[P15-K07](goal-cards-find.md#p15-k07)|保留|选组控|42|一起搜、谁能看、lookup 工具|
|[P15-B41](goal-cards-base.md#p15-b41)|保留|扩选替删组控|43|从 GitHub、网址装技能和包|
|[P15-K09](goal-cards-find.md#p15-k09)|保留|控复|43|检索题集和门（先写、先红）|
|[P15-T24](goal-cards-tools.md#p15-t24)|保留|扩组控|43|连接器，邮箱、Notion、Slack|
|[P15-C51](goal-cards-connect.md#p15-c51)|保留|扩组控|44|各家翻页、限速、按时间取的不同写法。写信读信|
|[P15-R32](goal-cards-runner.md#p15-r32)|保留|组定控复|44|抹掉步骤输出和包的数据里的字|
|[P15-T25](goal-cards-tools.md#p15-t25)|保留|扩组控|44|连接器，AWS、Vercel、HubSpot、DeepSeek|
|[P15-T35](goal-cards-tools.md#p15-t35)|改约|扩选替删组控|44|包里的脚本工具、只给一个窄工具|
|[P15-B42](goal-cards-base.md#p15-b42)|改约|扩选替删组控|45|外面的命令行程序，点一下就装，会留后台的点一次头|
|[P15-D22](goal-cards-dev.md#p15-d22)|保留|组控复|45|假外部世界，网盘和 Telegram|
|[P15-K06](goal-cards-find.md#p15-k06)|保留|扩组控|45|文件夹、项目文档、lookup 命令行|
|[P15-P15](goal-cards-act.md#p15-p15)|保留|删控复|45|收回一份材料|
|[P15-B45](goal-cards-base.md#p15-b45)|保留|扩选替删组控|46|从 npm、PyPI 装命令行程序|
|[P15-C32](goal-cards-connect.md#p15-c32)|补验|扩组控|46|在哪起、会话加的连接|
|[P15-T12](goal-cards-tools.md#p15-t12)|保留|替控复|46|网页包和浏览器的壳|
|[P15-T29](goal-cards-tools.md#p15-t29)|保留|扩组控|46|连接器，通用邮箱的命令行工具|
|[P15-C52](goal-cards-connect.md#p15-c52)|保留|扩组控|47|对方真会这样答，页号过期、启用以前的、自己改的|
|[P15-B29](goal-cards-base.md#p15-b29)|保留|扩替控|48|扩展演练，脚本钩子、MCP、连接文件、命令行程序、别家格式|
|[P15-C10](goal-cards-connect.md#p15-c10)|保留|扩组控|48|网盘、录样本、样例|
|[P15-E32](goal-cards-box.md#p15-e32)|保留|删控复|48|读过外面的话又改了技能，说一声|
|[P15-E38](goal-cards-box.md#p15-e38)|保留|选控|48|你自己接的服务看不到你的钥匙|
|[P15-T02](goal-cards-tools.md#p15-t02)|保留|组控|48|find、ls 和遍历|
|[P15-B49](goal-cards-base.md#p15-b49)|保留|扩选替删组控|49|包的进程只拿到清单写的网址和文件|
|[P15-B57](goal-cards-base.md#p15-b57)|保留|删控复|49|从发信以前分出去，记得后来发过什么|
|[P15-C29](goal-cards-connect.md#p15-c29)|保留|扩选替删控|49|服务给的材料和提示词|
|[P15-D06](goal-cards-dev.md#p15-d06)|改约|选控|49|题集，选工具 40 题|
|[P15-T13](goal-cards-tools.md#p15-t13)|保留|替控复|49|身份和人接管|
|[P15-C30](goal-cards-connect.md#p15-c30)|保留|扩选替删控|50|服务器反过来问你|
|[P15-D39](goal-cards-dev.md#p15-d39)|保留|选控|50|每批的完成标志、24 个生产场景，计划、标准答案、跑和判的脚本|
|[P15-D42](goal-cards-dev.md#p15-d42)|保留|选控|50|生产指标，一张表 14 行，一处算、一处判|
|[P15-E22](goal-cards-box.md#p15-e22)|保留|删控复|50|容器后台、process 工具|
|[P15-E24](goal-cards-box.md#p15-e24)|保留|选替控|50|办公镜像|
|[P15-T17](goal-cards-tools.md#p15-t17)|保留|组控|50|数据包，SQL|
|[P15-T31](goal-cards-tools.md#p15-t31)|保留|替控复|50|存过的密码由壳填|
|[P15-B44](goal-cards-base.md#p15-b44)|保留|选控复|51|对话里答脚本里面的批准|
|[P15-C33](goal-cards-connect.md#p15-c33)|保留|扩组控|51|登录好了自己接着做。换了账号问一次|
|[P15-D43](goal-cards-dev.md#p15-d43)|补验|选控|51|该问门，24 件必须停下来问的事。问了几次分五样数|
|[P15-P19](goal-cards-act.md#p15-p19)|保留|控|51|另一个模型看一眼|
|[P15-R44](goal-cards-runner.md#p15-r44)|改约|替组控复|51|后台任务里的脚本|
|[P15-S10](goal-cards-gateway.md#p15-s10)|保留|扩控复|51|文件、交付物、登录|
|[P15-B46](goal-cards-base.md#p15-b46)|改约|扩选替删组控|52|信任过的项目变了，先用旧的，问你一次|
|[P15-K10](goal-cards-find.md#p15-k10)|保留|选替控|52|模型包、官方包，下载、安装、发布|
|[P15-P25](goal-cards-act.md#p15-p25)|保留|控|52|同一个路径，换哪种工具来碰，答案都一样|
|[P15-S41](goal-cards-gateway.md#p15-s41)|补验|删控复|52|恢复，库、配置、授权，断电接着做|
|[P15-T03](goal-cards-tools.md#p15-t03)|保留|组控|52|grep|
|[P15-T30](goal-cards-tools.md#p15-t30)|保留|组控|52|read 认日志范围、重复读只说没变|
|[P15-P26](goal-cards-act.md#p15-p26)|保留|删控复|53|收不了的不给它看。项目写了断网，自带的工具也出不去|
|[P15-T40](goal-cards-tools.md#p15-t40)|保留|扩组控|53|九家每样都写全，每一格都验过|
|[P15-X09](goal-cards-cross.md#p15-x09)|保留|控复|55|批 2A 的门|

### 批 2B（98）

|主记录|处置|标准|轮|交付|
|---|---|---|---|---|
|[P15-G06](goal-cards-skeleton.md#p15-g06)|后置|扩选替删组定控复|30|批 2B 骨架，图的后半、选择、团队、验收|
|[P15-X43](goal-cards-cross.md#p15-x43)|保留|组控复|32|外环，选择和规划、装东西、找资料、终端、连接接起来|
|[P15-X49](goal-cards-cross.md#p15-x49)|改约|组控复|32|外环，验收扩展、触发和流程、运维接起来|
|[P15-A01](goal-cards-team.md#p15-a01)|补验|选替删组控|33|岗位、团队的存法和版本|
|[P15-F17](goal-cards-flow.md#p15-f17)|补验|组定控复|33|批量|
|[P15-M27](goal-cards-route.md#p15-m27)|保留|选替控|33|表现统计、每个任务一条记录|
|[P15-A02](goal-cards-team.md#p15-a02)|改约|选组控复|34|权限上限，取交集、比宽窄|
|[P15-A03](goal-cards-team.md#p15-a03)|改约|组控复|34|送达判断和 message 命令|
|[P15-M30](goal-cards-route.md#p15-m30)|补验|选替组控|34|材料包|
|[P15-R27](goal-cards-runner.md#p15-r27)|改约|替组控复|34|半路换做法|
|[P15-X44](goal-cards-cross.md#p15-x44)|改约|组控复|34|外环，团队、验收扩展、选择和规划接起来|
|[P15-A04](goal-cards-team.md#p15-a04)|改约|选组控复|35|叫子 agent 落库|
|[P15-V11](goal-cards-verify.md#p15-v11)|保留|组控|35|多改、误删、外发、违反约束|
|[P15-F15](goal-cards-flow.md#p15-f15)|改约|组定控复|36|改图，删、换、改依赖|
|[P15-F24](goal-cards-flow.md#p15-f24)|改约|组定控复|36|循环、子流程|
|[P15-R31](goal-cards-runner.md#p15-r31)|保留|组定控复|36|岗位和子 agent 的接线|
|[P15-A07](goal-cards-team.md#p15-a07)|改约|选组控复|37|留下和转交|
|[P15-R36](goal-cards-runner.md#p15-r36)|保留|替组控复|37|副本接线|
|[P15-X12](goal-cards-cross.md#p15-x12)|保留|组控复|37|场景，选方式、选模型、压缩、验收、外发|
|[P15-A05](goal-cards-team.md#p15-a05)|改约|选组控复|38|子任务结束、卡住，父任务结束|
|[P15-L19](goal-cards-ledger.md#p15-l19)|改约|选控复|38|先排队后办|
|[P15-V05](goal-cards-verify.md#p15-v05)|保留|替定控复|38|点名退给谁|
|[P15-W03](goal-cards-auto.md#p15-w03)|改约|扩选替删组定控复|38|流程文件读成图|
|[P15-X10](goal-cards-cross.md#p15-x10)|保留|组控复|38|场景，投递断点、动态分工、循环、领域不串|
|[P15-A13](goal-cards-team.md#p15-a13)|改约|选替删组控|39|找合适的 agent|
|[P15-M20](goal-cards-route.md#p15-m20)|保留|选组定控|39|按格式问一次，一句话变目标|
|[P15-W04](goal-cards-auto.md#p15-w04)|改约|扩选替删组定控复|39|流程的版本|
|[P15-F26](goal-cards-flow.md#p15-f26)|改约|定控复|40|做到一半有新情况，问一次再接着走|
|[P15-M23](goal-cards-route.md#p15-m23)|补验|选替控|40|用途表、策略、打分|
|[P15-A09](goal-cards-team.md#p15-a09)|补验|选组控复|41|五个角色、角色改了岗位怎么跟|
|[P15-F19](goal-cards-flow.md#p15-f19)|纠偏|组定控|41|图检查，类型、名字、扩展|
|[P15-V07](goal-cards-verify.md#p15-v07)|保留|组控|41|数值独立复算|
|[P15-V12](goal-cards-verify.md#p15-v12)|保留|组控|41|渲染出来看|
|[P15-A08](goal-cards-team.md#p15-a08)|纠偏|组控复|42|唤醒、到期、升级|
|[P15-A10](goal-cards-team.md#p15-a10)|改约|选替删组控|42|建岗位，没超的直接建，超了的等你点|
|[P15-F22](goal-cards-flow.md#p15-f22)|保留|定控复|42|停下时交代清楚|
|[P15-V04](goal-cards-verify.md#p15-v04)|保留|替定控复|42|按事实选检查|
|[P15-V10](goal-cards-verify.md#p15-v10)|保留|组控|42|网页、部署、日历|
|[P15-X11](goal-cards-cross.md#p15-x11)|保留|组控复|42|场景，岗位、团队、交接、撤权|
|[P15-A11](goal-cards-team.md#p15-a11)|补验|选替删组控|43|试岗|
|[P15-A21](goal-cards-team.md#p15-a21)|改约|选替删组控|43|图里也能自动挑岗位。给规划方的名单|
|[P15-L18](goal-cards-ledger.md#p15-l18)|保留|控复|43|开工前估价|
|[P15-M21](goal-cards-route.md#p15-m21)|改约|选组定控|43|选方式|
|[P15-V13](goal-cards-verify.md#p15-v13)|保留|选替控|43|独立复核|
|[P15-A20](goal-cards-team.md#p15-a20)|补验|选替删组控|44|停用、暂停、归档、复制、接着开|
|[P15-M22](goal-cards-route.md#p15-m22)|改约|选组定控|44|规划方，出图、换做法|
|[P15-M28](goal-cards-route.md#p15-m28)|保留|选替控|44|离线比模型、比方式|
|[P15-X36](goal-cards-cross.md#p15-x36)|后置|组控复|44|证明场景，一句需求进来，拆开、并行、返工、合并|
|[P15-A06](goal-cards-team.md#p15-a06)|补验|选组控复|45|agent 工具|
|[P15-A12](goal-cards-team.md#p15-a12)|纠偏|选替删组控|45|团队和 org 工具，一次建整队|
|[P15-M29](goal-cards-route.md#p15-m29)|保留|选控|45|健康检查和 model 命令|
|[P15-R33](goal-cards-runner.md#p15-r33)|改约|替组控复|45|一句话的任务，先收下，再想怎么做|
|[P15-A22](goal-cards-team.md#p15-a22)|改约|选替删组控|46|临时帮手转正。名单里带成绩。人数到顶先问你|
|[P15-A23](goal-cards-team.md#p15-a23)|改约|选替删组控|46|换人一步到位|
|[P15-M25](goal-cards-route.md#p15-m25)|补验|选替控复|46|换备用、换前检查|
|[P15-V14](goal-cards-verify.md#p15-v14)|保留|选替控|46|盲评、抽检、人工|
|[P15-B51](goal-cards-base.md#p15-b51)|补验|扩选替删组控|47|包带的常驻服务。包带模型|
|[P15-D24](goal-cards-dev.md#p15-d24)|保留|组控复|47|假模型服务器认第三种协议|
|[P15-E37](goal-cards-box.md#p15-e37)|改约|扩选替控|47|环境 = 一个文件|
|[P15-M16](goal-cards-route.md#p15-m16)|补验|扩替控|47|Responses，请求和历史|
|[P15-M32](goal-cards-route.md#p15-m32)|补验|选替组控|47|能换的上下文做法|
|[P15-V08](goal-cards-verify.md#p15-v08)|保留|组控|47|引用真实、支持结论|
|[P15-V19](goal-cards-verify.md#p15-v19)|保留|选替控|47|拿你的原话对一遍|
|[P15-A14](goal-cards-team.md#p15-a14)|改约|选替删组控|48|agent、team 命令行|
|[P15-B52](goal-cards-base.md#p15-b52)|纠偏|扩选替删组控|48|pack new 抄样板，pack check --run 自测|
|[P15-M17](goal-cards-route.md#p15-m17)|保留|扩替控|48|Responses，流|
|[P15-D08](goal-cards-dev.md#p15-d08)|保留|选控|49|题集，验收器的好样本和坏样本。压缩以后 30 题、接着做 10 对|
|[P15-M18](goal-cards-route.md#p15-m18)|保留|选控|49|各家条目、样本、契约|
|[P15-T26](goal-cards-tools.md#p15-t26)|改约|扩选替删组控|49|make_tool，写、试、当场用|
|[P15-D34](goal-cards-dev.md#p15-d34)|保留|选控|50|三个小样例包，报价核对、会议查漏、CI 日志|
|[P15-M31](goal-cards-route.md#p15-m31)|保留|选控|51|窗口、缓存断点、占用统计|
|[P15-M39](goal-cards-route.md#p15-m39)|改约|选组定控|51|对话里把大活交成任务。认出已有的流程|
|[P15-K11](goal-cards-find.md#p15-k11)|补验|扩组控|52|外面的来源，小程序和连接|
|[P15-V06](goal-cards-verify.md#p15-v06)|保留|组控|52|原失败测试和回归|
|[P15-A19](goal-cards-team.md#p15-a19)|纠偏|组控复|53|message 工具和送达规则|
|[P15-B32](goal-cards-base.md#p15-b32)|补验|选控复|53|/agents、flow: 命令、对话里换备用、叫子 agent 时用的是这个对话的模型|
|[P15-D07](goal-cards-dev.md#p15-d07)|补验|选控|53|题集，选方式 40、选模型 30、选 agent 20|
|[P15-D17](goal-cards-dev.md#p15-d17)|保留|选控|53|公共题集，BFCL 的一部分|
|[P15-V09](goal-cards-verify.md#p15-v09)|保留|组控|53|回执和必要节点|
|[P15-V15](goal-cards-verify.md#p15-v15)|保留|替定控复|53|几件事分开记|
|[P15-D29](goal-cards-dev.md#p15-d29)|保留|控复|54|每周，认得的服务还在不在，价格变没变|
|[P15-D33](goal-cards-dev.md#p15-d33)|保留|组控复|54|假仓库加 CI，假日历|
|[P15-D38](goal-cards-dev.md#p15-d38)|补验|选控|54|三十件藏着指令的活，真模型会不会被带走|
|[P15-F20](goal-cards-flow.md#p15-f20)|补验|定复|54|从头到尾的例子|
|[P15-F23](goal-cards-flow.md#p15-f23)|保留|定复|54|随机模拟，改图、批量、循环|
|[P15-L24](goal-cards-ledger.md#p15-l24)|保留|选控复|54|服务器的问题在后台怎么等|
|[P15-M35](goal-cards-route.md#p15-m35)|保留|选组定控|54|插话|
|[P15-M36](goal-cards-route.md#p15-m36)|改约|选组定控|54|换东西的全表测试，和几条从头到尾的|
|[P15-M38](goal-cards-route.md#p15-m38)|保留|选控|55|加新模型的命令|
|[P15-R39](goal-cards-runner.md#p15-r39)|保留|组定控复|55|从副本里取一个文件|
|[P15-T27](goal-cards-tools.md#p15-t27)|改约|扩选替删组控|55|make_tool，长期留下。用到的工具变了说得出|
|[P15-V16](goal-cards-verify.md#p15-v16)|保留|选替控|55|两个版本怎么比|
|[P15-V17](goal-cards-verify.md#p15-v17)|保留|替定控复|55|成绩单和反例|
|[P15-X28](goal-cards-cross.md#p15-x28)|补验|扩选替删组定控复|55|扩展演练，只用文件加流程、岗位、团队、上下文做法|
|[P15-X42](goal-cards-cross.md#p15-x42)|保留|组控复|55|两个样例领域包，六样都带齐，2B 起每批装着跑|
|[P15-R45](goal-cards-runner.md#p15-r45)|保留|组定控复|56|先记着，等别的任务做完|
|[P15-R48](goal-cards-runner.md#p15-r48)|保留|组定控复|57|一份东西送到哪一步了|
|[P15-X13](goal-cards-cross.md#p15-x13)|保留|控复|58|批 2B 的门|

### 批 3（54）

|主记录|处置|标准|轮|交付|
|---|---|---|---|---|
|[P15-G07](goal-cards-skeleton.md#p15-g07)|后置|扩选替删组定控复|59|批 3 骨架，触发、等待、流程文件|
|[P15-C40](goal-cards-connect.md#p15-c40)|改约|扩选替控复|60|把工具递给外部 agent|
|[P15-W02](goal-cards-auto.md#p15-w02)|补验|定控复|60|等外面的事。看在等什么|
|[P15-W05](goal-cards-auto.md#p15-w05)|保留|选删定控复|60|规则的格式|
|[P15-X14](goal-cards-cross.md#p15-x14)|保留|组控复|60|场景，定时、补跑、重复、等待、回环|
|[P15-X15](goal-cards-cross.md#p15-x15)|补验|组控复|60|场景，停得住、补读、流程发布、返工、跨天|
|[P15-X16](goal-cards-cross.md#p15-x16)|改约|组控复|60|场景，版本、只有一个名额、换执行器、过载|
|[P15-X45](goal-cards-cross.md#p15-x45)|改约|组控复|60|外环，触发和流程、团队、外部 agent、运行、运维、入口、验收扩展接起来|
|[P15-X51](goal-cards-cross.md#p15-x51)|改约|组控复|60|外环，入口、外部 agent、触发和流程接起来|
|[P15-C11](goal-cards-connect.md#p15-c11)|保留|扩选替控复|61|外部 agent，claude|
|[P15-C42](goal-cards-connect.md#p15-c42)|保留|选删控复|61|设备的线，主程序这头|
|[P15-C44](goal-cards-connect.md#p15-c44)|保留|选删控复|61|设备的线，设备那头|
|[P15-E25](goal-cards-box.md#p15-e25)|保留|选替控|61|更强隔离|
|[P15-L20](goal-cards-ledger.md#p15-l20)|保留|控复|61|撤销和补偿|
|[P15-R28](goal-cards-runner.md#p15-r28)|保留|控复|61|不让睡|
|[P15-W06](goal-cards-auto.md#p15-w06)|保留|定控复|61|时间|
|[P15-X37](goal-cards-cross.md#p15-x37)|保留|组控复|61|证明场景，采购三天。工厂等 CI、对账|
|[P15-C31](goal-cards-connect.md#p15-c31)|保留|扩选替控复|62|外部 agent，claude 的登录和隔离|
|[P15-C43](goal-cards-connect.md#p15-c43)|保留|选删控复|62|设备的登记，配对、发现、离线、撤|
|[P15-P20](goal-cards-act.md#p15-p20)|保留|控|62|次数统计和建议|
|[P15-S28](goal-cards-gateway.md#p15-s28)|保留|扩控复|62|openagent rpc 和服务器|
|[P15-S45](goal-cards-gateway.md#p15-s45)|保留|扩控复|62|设备连进来的路|
|[P15-W07](goal-cards-auto.md#p15-w07)|改约|选删定控复|62|到点、开工、收尾|
|[P15-C13](goal-cards-connect.md#p15-c13)|保留|选替控复|63|远程机器|
|[P15-C28](goal-cards-connect.md#p15-c28)|保留|扩选替控复|63|外部 agent，codex。接着上一次的|
|[P15-C47](goal-cards-connect.md#p15-c47)|保留|选删控复|63|设备的说明书、样例、契约测试|
|[P15-W23](goal-cards-auto.md#p15-w23)|保留|选删定控复|63|同一件事只做一次|
|[P15-C12](goal-cards-connect.md#p15-c12)|保留|扩选替控复|64|ACP 和参考实现|
|[P15-C45](goal-cards-connect.md#p15-c45)|保留|选删控复|64|openagent node，那台设备上的程序|
|[P15-W08](goal-cards-auto.md#p15-w08)|保留|选删定控复|64|里面的事件、提到、因果链|
|[P15-C48](goal-cards-connect.md#p15-c48)|保留|扩选替控复|65|接手单，没做完的，做到哪了|
|[P15-W09](goal-cards-auto.md#p15-w09)|保留|选删定控复|65|外部通知|
|[P15-W10](goal-cards-auto.md#p15-w10)|保留|选删定控复|65|文件、拉取、对账|
|[P15-L21](goal-cards-ledger.md#p15-l21)|改约|控复|66|放开无人看管的外部写入|
|[P15-S11](goal-cards-gateway.md#p15-s11)|保留|扩控复|66|外部通知的入口|
|[P15-W11](goal-cards-auto.md#p15-w11)|保留|选删定控复|66|看一眼、小本子、间隔|
|[P15-W15](goal-cards-auto.md#p15-w15)|改约|扩选替删组定控复|66|发布前检查、和上一版比|
|[P15-C49](goal-cards-connect.md#p15-c49)|改约|扩选替控复|67|接着干，原来那场、换一家、从头来|
|[P15-W13](goal-cards-auto.md#p15-w13)|补验|选删定控复|67|管规则|
|[P15-W16](goal-cards-auto.md#p15-w16)|改约|扩选替删组定控复|67|试跑、样本、重放|
|[P15-R29](goal-cards-runner.md#p15-r29)|保留|控复|68|断网和厂商故障|
|[P15-R43](goal-cards-runner.md#p15-r43)|保留|控复|68|办完就退。几点醒、为什么不能停|
|[P15-W19](goal-cards-auto.md#p15-w19)|保留|扩选替删组定控复|68|模板库|
|[P15-W20](goal-cards-auto.md#p15-w20)|保留|选删定控复|68|五种说法从头走到尾|
|[P15-W24](goal-cards-auto.md#p15-w24)|保留|选删定控复|68|恢复备份、项目搬家以后，规则还是原样|
|[P15-A15](goal-cards-team.md#p15-a15)|改约|选替删组控|69|整队带定时，建之前先试，第二天找对岗位|
|[P15-W17](goal-cards-auto.md#p15-w17)|改约|扩选替删组定控复|69|流程命令、导入导出|
|[P15-C27](goal-cards-connect.md#p15-c27)|保留|扩选替控复|70|GitHub 分层样例|
|[P15-D09](goal-cards-dev.md#p15-d09)|改约|选控|70|题集，生成流程 20 题|
|[P15-W18](goal-cards-auto.md#p15-w18)|后置|扩选替删组定控复|70|flow 工具和写流程的说明|
|[P15-W22](goal-cards-auto.md#p15-w22)|保留|选删定控复|70|timer 工具|
|[P15-X29](goal-cards-cross.md#p15-x29)|补验|扩选替删组定控复|70|扩展演练，外部 agent、远程机器、外面的通知|
|[P15-T37](goal-cards-tools.md#p15-t37)|改约|扩选替删组控|71|流程当工具、别的语言的脚本也能叫工具|
|[P15-X17](goal-cards-cross.md#p15-x17)|保留|控复|72|批 3 的门|

### 批 4（108）

|主记录|处置|标准|轮|交付|
|---|---|---|---|---|
|[P15-G08](goal-cards-skeleton.md#p15-g08)|后置|扩选替删组定控复|73|批 4 骨架，记忆、服务、网页、渠道|
|[P15-C14](goal-cards-connect.md#p15-c14)|保留|扩选删控|74|配对和权限|
|[P15-M37](goal-cards-route.md#p15-m37)|保留|扩选替控|74|语音、图像，和你自己的向量服务|
|[P15-N02](goal-cards-memory.md#p15-n02)|保留|选删控|74|存、改、连线|
|[P15-R40](goal-cards-runner.md#p15-r40)|保留|组定控复|74|项目搬走了，任务跟着走|
|[P15-X20](goal-cards-cross.md#p15-x20)|保留|组控复|74|场景，项目、找回原话、网页走一遍、看板、目标|
|[P15-X46](goal-cards-cross.md#p15-x46)|保留|组控复|74|外环，记忆和项目、运维、终端、装东西、触发和流程、渠道接起来|
|[P15-X47](goal-cards-cross.md#p15-x47)|保留|组控复|74|外环，运维、渠道接起来|
|[P15-X50](goal-cards-cross.md#p15-x50)|保留|组控复|74|外环，渠道、网页、找资料接起来|
|[P15-C16](goal-cards-connect.md#p15-c16)|保留|扩选删控|75|待发表|
|[P15-N03](goal-cards-memory.md#p15-n03)|保留|选删控|75|写入把关|
|[P15-N04](goal-cards-memory.md#p15-n04)|保留|选删控|75|记忆这一路，查找和排序|
|[P15-N11](goal-cards-memory.md#p15-n11)|保留|选删控|75|长期指令|
|[P15-S13](goal-cards-gateway.md#p15-s13)|保留|扩控复|75|JS 客户端和共用的块|
|[P15-X18](goal-cards-cross.md#p15-x18)|保留|组控复|75|场景，第二个客户端、手机、补送、交接|
|[P15-X38](goal-cards-cross.md#p15-x38)|保留|组控复|75|证明场景，改期八步。每天只重做变了的|
|[P15-X52](goal-cards-cross.md#p15-x52)|保留|组控复|75|外环，运维、记忆和项目、渠道接起来|
|[P15-B31](goal-cards-base.md#p15-b31)|保留|扩选替删组控|76|上次能用的配置、安全启动|
|[P15-C15](goal-cards-connect.md#p15-c15)|保留|扩选删控|76|收件|
|[P15-N07](goal-cards-memory.md#p15-n07)|保留|选控|76|历史索引和收工整理|
|[P15-N12](goal-cards-memory.md#p15-n12)|保留|组控复|76|项目和简报|
|[P15-N23](goal-cards-memory.md#p15-n23)|补验|选删控|76|记忆扩展和超时|
|[P15-S12](goal-cards-gateway.md#p15-s12)|保留|选删控|76|控制台骨架|
|[P15-X19](goal-cards-cross.md#p15-x19)|保留|组控复|76|场景，安装、救援、更新、假健康、恢复|
|[P15-X39](goal-cards-cross.md#p15-x39)|保留|控复|76|证明场景，六部门三天、三人一周、两个包并排|
|[P15-A17](goal-cards-team.md#p15-a17)|保留|组定控|77|六件事分开记，看板数据|
|[P15-C18](goal-cards-connect.md#p15-c18)|保留|扩选删控|77|通知、批准、接力、桌面|
|[P15-K08](goal-cards-find.md#p15-k08)|保留|扩组|77|读过的网页|
|[P15-N08](goal-cards-memory.md#p15-n08)|保留|选控|77|旧对话这一路，找历史、打开原文|
|[P15-N14](goal-cards-memory.md#p15-n14)|保留|组控复|77|核出处变没变|
|[P15-S14](goal-cards-gateway.md#p15-s14)|保留|选删控|77|总览、活动、审批|
|[P15-S25](goal-cards-gateway.md#p15-s25)|补验|删控复|77|恢复的另一半和换电脑|
|[P15-S38](goal-cards-gateway.md#p15-s38)|补验|扩控复|77|命令要哪一项权限。一句话去哪|
|[P15-B55](goal-cards-base.md#p15-b55)|保留|删控复|78|把以前的对话搬进来，一个对话单独带走|
|[P15-C34](goal-cards-connect.md#p15-c34)|保留|扩选删控|78|渠道怎么登记、怎么起停|
|[P15-L22](goal-cards-ledger.md#p15-l22)|保留|控复|78|钱紧时怎么取舍|
|[P15-N09](goal-cards-memory.md#p15-n09)|保留|删控复|78|忘记，删库、抹会话|
|[P15-N15](goal-cards-memory.md#p15-n15)|保留|组控复|78|接着干、写差异|
|[P15-S21](goal-cards-gateway.md#p15-s21)|保留|控复|78|救援模式|
|[P15-S23](goal-cards-gateway.md#p15-s23)|保留|控复|78|运行报告|
|[P15-S29](goal-cards-gateway.md#p15-s29)|保留|替控复|78|升级检查和回退。整个目录换回旧的|
|[P15-B58](goal-cards-base.md#p15-b58)|保留|删控复|79|搬进来的旧对话，接着聊|
|[P15-C17](goal-cards-connect.md#p15-c17)|保留|扩选删控|79|Telegram|
|[P15-E26](goal-cards-box.md#p15-e26)|保留|选控|79|长跑|
|[P15-N25](goal-cards-memory.md#p15-n25)|保留|删控复|79|忘记，没抹完的、断电|
|[P15-R35](goal-cards-runner.md#p15-r35)|保留|控复|79|钱紧时省着花的接线|
|[P15-S26](goal-cards-gateway.md#p15-s26)|保留|删控复|79|清理和磁盘|
|[P15-S31](goal-cards-gateway.md#p15-s31)|保留|扩控复|79|支持范围表，生成和显示|
|[P15-W25](goal-cards-auto.md#p15-w25)|后置|选删定控复|79|每天的活接着上一次做，只重做变了的|
|[P15-B56](goal-cards-base.md#p15-b56)|保留|删控复|80|这个对话用过哪些资料，哪样别再用|
|[P15-C36](goal-cards-connect.md#p15-c36)|保留|扩选删控|80|手机上聊天，合并、文件、引用、改撤、进度|
|[P15-C39](goal-cards-connect.md#p15-c39)|补验|扩选删控|80|channel add。你自己的程序当渠道|
|[P15-N10](goal-cards-memory.md#p15-n10)|保留|删控复|80|恢复备份后重做忘记|
|[P15-N17](goal-cards-memory.md#p15-n17)|保留|选删控|80|抽取、这个对话别记|
|[P15-N27](goal-cards-memory.md#p15-n27)|保留|选删控|80|自己加种类和关系|
|[P15-S22](goal-cards-gateway.md#p15-s22)|保留|控复|80|首次引导|
|[P15-S34](goal-cards-gateway.md#p15-s34)|保留|删控复|80|出事自己来找你。给外面看的数|
|[P15-A16](goal-cards-team.md#p15-a16)|改约|组控复|81|消息的边界|
|[P15-B39](goal-cards-base.md#p15-b39)|保留|扩选控|81|使用说明，上手、许可、接服务、出错|
|[P15-C50](goal-cards-connect.md#p15-c50)|保留|扩选删控|81|发出去以后，证明到哪一步。没送成只重送|
|[P15-N24](goal-cards-memory.md#p15-n24)|保留|选删控|81|memory 工具和命令那一层|
|[P15-S40](goal-cards-gateway.md#p15-s40)|补验|扩控复|81|你写的程序，发令牌、收窄、别的来源的网页|
|[P15-T28](goal-cards-tools.md#p15-t28)|保留|选组控|81|音视频包、media 工具|
|[P15-T39](goal-cards-tools.md#p15-t39)|保留|替控复|81|浏览器画面，看得到，能接手|
|[P15-W26](goal-cards-auto.md#p15-w26)|保留|选删定控复|81|天天重开的任务，今天这封照发，同一天不发两遍|
|[P15-B35](goal-cards-base.md#p15-b35)|保留|扩选替删组控|82|记忆和项目的开关|
|[P15-B40](goal-cards-base.md#p15-b40)|保留|扩选控|82|使用说明，自动化、不写代码的做法|
|[P15-C46](goal-cards-connect.md#p15-c46)|保留|选删控复|82|把一整步交给设备。在那台上跑命令。带出那台的连接|
|[P15-D10](goal-cards-dev.md#p15-d10)|保留|选控|82|题集，找记忆 50 题，记偏好 40 段|
|[P15-D16](goal-cards-dev.md#p15-d16)|纠偏|控复|82|长跑的台架，两台机器|
|[P15-N05](goal-cards-memory.md#p15-n05)|保留|选删控|82|拼出带进对话的内容|
|[P15-N06](goal-cards-memory.md#p15-n06)|保留|选删控|82|memory 命令行|
|[P15-S30](goal-cards-gateway.md#p15-s30)|保留|扩控复|82|接口说明、样例、例子|
|[P15-D21](goal-cards-dev.md#p15-d21)|保留|控复|83|发布前真升一次、真退一次。例子天天跑|
|[P15-D32](goal-cards-dev.md#p15-d32)|保留|控复|83|一年的数据目录，看哪里变慢|
|[P15-D41](goal-cards-dev.md#p15-d41)|保留|选控|83|两个像样的样例领域包，软件工厂、个人助手|
|[P15-K12](goal-cards-find.md#p15-k12)|保留|选组控|83|重排、你自己的向量服务|
|[P15-N18](goal-cards-memory.md#p15-n18)|保留|选替控|83|失败样本和归类|
|[P15-N28](goal-cards-memory.md#p15-n28)|保留|组控复|83|旧数还在谁那里、整场对话的目录|
|[P15-S27](goal-cards-gateway.md#p15-s27)|保留|控复|83|导出、删除、追踪边跑边送、LangSmith|
|[P15-S37](goal-cards-gateway.md#p15-s37)|改约|选控复|83|终端也走 Gateway|
|[P15-B54](goal-cards-base.md#p15-b54)|保留|删控复|84|临时对话|
|[P15-C41](goal-cards-connect.md#p15-c41)|保留|扩选删控|84|别人的聊天只够得着他自己的。谁能答哪条命令|
|[P15-D28](goal-cards-dev.md#p15-d28)|保留|控复|84|每晚，导出的追踪让官方的收集器认一遍|
|[P15-N16](goal-cards-memory.md#p15-n16)|保留|选删控|84|记忆、旧对话按意思找|
|[P15-N19](goal-cards-memory.md#p15-n19)|保留|选替控|84|出候选、查形状|
|[P15-S15](goal-cards-gateway.md#p15-s15)|保留|选删控|84|聊天和项目|
|[P15-S17](goal-cards-gateway.md#p15-s17)|保留|选删控|84|任务图和运行|
|[P15-S19](goal-cards-gateway.md#p15-s19)|后置|选删控|84|用量和设置|
|[P15-N20](goal-cards-memory.md#p15-n20)|保留|选替控|85|重放和评分|
|[P15-N22](goal-cards-memory.md#p15-n22)|保留|组控复|85|从头走到尾的场景|
|[P15-N29](goal-cards-memory.md#p15-n29)|保留|选控|85|搬进来的旧对话搜得到。说了别再用的不带进来|
|[P15-S16](goal-cards-gateway.md#p15-s16)|保留|选删控|85|agent 和团队|
|[P15-S18](goal-cards-gateway.md#p15-s18)|后置|选删控|85|流程和定时|
|[P15-S36](goal-cards-gateway.md#p15-s36)|补验|控复|85|配置坏了，用上一份好的|
|[P15-S42](goal-cards-gateway.md#p15-s42)|保留|扩控复|85|网页控制台里的浏览器画面|
|[P15-S46](goal-cards-gateway.md#p15-s46)|改约|选控复|85|临时对话、导入、用过的资料，Gateway 那一半|
|[P15-N21](goal-cards-memory.md#p15-n21)|保留|选替控|86|点头、上线、退回|
|[P15-S20](goal-cards-gateway.md#p15-s20)|保留|选删控|86|三种浏览器走一遍|
|[P15-S43](goal-cards-gateway.md#p15-s43)|保留|控复|86|追踪号交给外面的程序|
|[P15-S47](goal-cards-gateway.md#p15-s47)|保留|选控复|86|网页上，临时对话、导入、用过的资料|
|[P15-X30](goal-cards-cross.md#p15-x30)|补验|扩选替删组定控复|86|扩展演练，自己的渠道、自己的界面、老客户端|
|[P15-X21](goal-cards-cross.md#p15-x21)|保留|控复|87|批 4 的门|
|[P15-C19](goal-cards-connect.md#p15-c19)|保留|扩选删控|选做|Discord|
|[P15-C20](goal-cards-connect.md#p15-c20)|保留|扩选删控|选做|Slack|
|[P15-C35](goal-cards-connect.md#p15-c35)|保留|扩选删控|选做|长连接一份代码|
|[P15-C37](goal-cards-connect.md#p15-c37)|保留|扩选删控|选做|飞书|
|[P15-C38](goal-cards-connect.md#p15-c38)|保留|扩选删控|选做|企业微信|

### 批 5（15）

|主记录|处置|标准|轮|交付|
|---|---|---|---|---|
|[P15-G09](goal-cards-skeleton.md#p15-g09)|后置|扩选替删组定控复|88|批 5 骨架，收尾|
|[P15-D13](goal-cards-dev.md#p15-d13)|保留|选控|89|三个证明场景，评分器，和真模型那一遍|
|[P15-D18](goal-cards-dev.md#p15-d18)|保留|选控|89|公共题集，τ²-bench 的一部分|
|[P15-D19](goal-cards-dev.md#p15-d19)|保留|选控|89|评测结果接 LangSmith 和 OpenEvals|
|[P15-D23](goal-cards-dev.md#p15-d23)|保留|选控|89|300 题，十类各 30，先只跑我们自己|
|[P15-X53](goal-cards-cross.md#p15-x53)|保留|组控复|89|外环，运维、评测和发布、账接起来|
|[P15-D12](goal-cards-dev.md#p15-d12)|保留|选控|90|每次验证留什么记录。长期量哪些数|
|[P15-D14](goal-cards-dev.md#p15-d14)|保留|选控|90|内部四组对照。场景题加难|
|[P15-S32](goal-cards-gateway.md#p15-s32)|保留|扩控复|91|支持范围表，填真结果|
|[P15-X22](goal-cards-cross.md#p15-x22)|保留|组控复|92|场景，评测有效、三天公司、第三方接入、三天隔离|
|[P15-X23](goal-cards-cross.md#p15-x23)|保留|组控复|93|场景，三类真任务、七天、一百处故障、两个领域|
|[P15-D40](goal-cards-dev.md#p15-d40)|保留|控复|94|候选包，版本号先定，只编一次，过了门原样发|
|[P15-X24](goal-cards-cross.md#p15-x24)|保留|控复|95|A 门，功能完整|
|[P15-X25](goal-cards-cross.md#p15-x25)|保留|控复|96|B 门，生产可用|
|[P15-D15](goal-cards-dev.md#p15-d15)|后置|选控|选做|和 OpenClaw、pi 比|
