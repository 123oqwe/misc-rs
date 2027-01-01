# 领一张卡，从首测到合后

[首页](goal.md) · [完整卡号与字段](goal-index.md) · [八道排程](goal-schedule.md) · [外环](goal-outer.md) · [判卷和发布](goal-eval.md)

这是未来操作指令与纸面演练。本次没有领取、执行或批准产品卡。与正式文件冲突先回到 [AGENTS](../../../AGENTS.md)、[ADR 0025](../../03-adr/0025-p15-process.md)、[《06》](06-workflow.md) 和当时的生效卡。宿主内部跑一个 Task、工程师领一张卡、CI 跑一个 job、独立者验一个接缝是四件事。

## 可粘贴给执行 Agent 的指令

> 你是本卡执行者。输入一张完整卡号、已合主干 SHA、道号、领取目录、隔离 worktree 与允许平台。先确认批零、版本、前置、主干、领取和文件互斥均已满足，原授权覆盖本卡。未满足不给源文件写任何草稿。按《06》§4 只领取重算后的首项。读取 `python3 -I tools/plan.py card <完整卡号>`、适用 AGENTS、SCHEMA 和 PR 规则。只读当前生效来源，保留 from proposal 标志。把本审查里的建议与已合卡区分开。
>
> 先交验收表。第一层写目标、accept、reject、适用 verify、job、可观察输出、绝不能发生的副作用与完成证据。第二层逐个 groups 索引列 how.steps 的 green 原名、依赖、主体、替身、行为前后、故障点、重开、合法对照、carry 和适用平台。检查组外首绿、bad_samples、benign、挑战、外环 by、真实模块、late/on 和替换流程。不能凭空补 verify 或 job。列 how.use 的真实调用和替身分界，列所有后继。把 owns、edits、creates、tests、fixtures、改名两端、通配及 locks 和当前写入者核对。只改已授权位置，不能把锁或 how.write 当扩大权限的依据。
>
> 同一张卡合成一轮纯测试和一轮实现。首提交只有测试，推单卡分支开 PR，核标签和逐例同头断言，记录原始日志。整卡未达到首测凭证前不写实现。冻结首测。按原 how.change、write 和 steps 顺序写最小实现。落库走既有事务边界，外部动作记意图、查效、结算，错误只在可安全重试时重试。任何关键断言、真实资源、验收或权限对不上就停相关工作并列阻点，不能弱化测试。
>
> 实现头推送前按《06》交给未参与实现的独立会话复核，核每个 then、scene、speed、首次绿、异常与误拦。独立者从自己树先推 check/，确认 base、head、复核提交和补丁。实现者不能代写或自批。推实现后在 CI 上核坏样本红、还原绿、变异、旧测和到期外环。每个新头重新绑定。依《06》§6 处理审查。最终输出卡号、基线、红头、实现头、复核头、分平台运行 URL 和逐例证据、未跑原因、账本/工件、交接与回退；只在既有授权允许的范围内继续。

## 两套“层”如何落到同一张表

|对象|写手、真对象与替身|必须看到，如何防假绿|
|---|---|---|
|整卡交付|卡作者按产品语义和 contract 打通本卡真实对象，外部依赖仅在卡允许处用可查替身|有 601 对 accept/reject。仅 20 卡有 verify，44 卡有 how.job。无字段时用真实入口、输出、状态、拒绝和独立坏样本举证，不用函数被调用代替交付|
|步骤|同一作者。3,915 个 groups 与 steps.green 按一基位置逐个对齐，9,525 条入组，另 106 条在组外|按名覆盖全部 9,631 条，组外均为首绿保护。带 carry 的 7 张逐项核遗留动作，不另拆红绿推送。主记录直接列号、例名和命令|
|job 内单模块|作者只做本模块。可替时钟、模型、对端，保留被测真实事务或纯函数。记录替身接收的请求和拒绝|不准把真实闸门、真实数据写入或断线后的真实恢复过程也换掉。缺字段按原例和组复核|
|job 级 joint|没有写过相关模块的独立者写。真实接两块或以上并读取测试留下的痕迹|正常、提交前断、提交后断的终态逐列比较，加真实拒绝和正常对照。例 P15-X33。漏一个 real、假调用、平台错、已到期红都挡合|
|job 级 scene、门坏样本|独立作者从真实 CLI 或门输入跑；必要时用假外部世界，以外界收据作判卷|命令真实退出码、输出、文件、费用、调用数及反例必须一致。job 是验收对象，GitHub 的同名作业只是载体。eval 和实机另到授权门|
|骨架登记到批末|骨架在相应批按名登记，正文不等所有实现合才写。非 late 适用项先登记红，late 先定契约，随正文交名。平台取 on 与卡面|登记、正文、by 和真实头分别对照。正文合且 by 已齐必须绿，绿过不可退，未到期红独列。漏 by 仅独立外环方按 ADR 0025 以真实空桩记录追加，不能移走责任。跨批沿用同名证据，门按真实合入算|

## 首轮证明、复核与交接

1. 工程分支从新鲜 origin/main 起，标题 [完整卡号]，一人一道一棵树。产品道用短 flock 把读在做集、next --from-git、mkdir 串起来；等待 CI 不占短锁。写代码遵守[《12》](12-coding.md)八条和逐包条款，新函数 100 行、新文件 1,000 行及规定的有理由例外。先查重，错误带可行动原因，产品源码避免无依据的 panic、unwrap 与丢错；平台差异走指定文件，不顺手重排旧代码。kernel 一个文件不动，flow 纯函数，runtime 不能持锁等待，工具经 Env，runner 写库不联网，ledger 整数微元。检查 [check_code](../../../tools/check_code.py)、[check_paths](../../../tools/check_paths.py)、[check_tdd](../../../tools/check_tdd.py#L208)，不改基线躲规则。
2. 同一红头按每个测试程序、平台、名字和出现次数保存发现数和原始断言。普通新增行为要能编译，在预期 then 上失败。首轮只一提交导致的结构红、超时、因别处首错未跑、无发现、跳过和其他红一律不计。若新符号还不存在，用已有可执行入口或探针；仍不能在原边界形成合法红就先提卡冲突，不用空壳混进首测。
3. [《06》§5](06-workflow.md#L68) 分类优先。expect: pass 共 441 例，先绿、逐项 guard、位置与日志，独立改坏点名红再还原。骨架三系统老用例和编译绿，点名真行为红，P15-G01 五条栏杆各喂坏样本。gate 走原九步和点名坏样本。外环在该基线 by 全合的先绿后破坏，其余看实际到期。仅 run 逐目标核同实现头、原日志和 RESULT，混合卡自动例照普通，check 绑定与挑战仍在。纯 tests 无 runs 要复原旧缺陷见断言红。纯 docs 跑文档检查。不得因脚本没报错就跳过更严的人工要求。
4. 不动首测、不重写原始历史。旧例变更按 [SCHEMA](../../tasks/SCHEMA.md) 的 replaces 和现有保护流程给出旧位置、替代名、同输入期望、断言和有效批准，任一缺失回退替换；test-change-ok 不能代替等价证明。后续提交不夹改已有测试。不合工作只撤本卡新改动，不触碰另一道和已合 schema。
5. 按 [《06》§5.1](06-workflow.md#L82) 与 [break.run_round](../../../tools/break.py#L1913)，独立树先交 check/完整卡号，根 check.json 绑定可信基线、实现 SHA、卡号，记录实际 check SHA。至少两个不同产品位置、另一个对应 reject、覆盖全部首绿、无现成 case 的每个 pr 挑战。好树脚本退出 0、有 did 且无 red_says，坏补丁退出非零并精确命中 red_says，撤回后同树绿。bad 不改测试或 check，不重用同一补丁。脚本跑测试须核 new_tests 路径、复核头文件与实际运行，含 mutation 同样检查。批末和每晚挑战不前移。可识别的普通首提交纯测跳过复核分支查找不代表最终豁免。骨架、关键卡保留第二名只读者。主复核者先推，CI 在实现头做实际反破坏和变异，不能用本地口头结论填结果。
6. PR 默认 Linux，命中系统路径、探测失败或 os-matrix 则读实际矩阵。卡、外环或骨架需要的系统在开 PR 即选齐。非审查检查包括 changes 和 mutants 通过后才依现规请 Codex，处理后 Cubic，处理有效意见后重核 bot-review。CodeRabbit 可选。没有结果、同名错头、复核旧头或漏平台都挡合。已推后只合主干解决实际冲突，不强推。合后核一父历史与三系统；主干红停合。门、发版与实机要固定头，不能用随后绿代替。[《06》§9](06-workflow.md#L131) 同因三轮、合主干两次仍冲突、权限/费用/产品取舍或证据不可得按规转阻塞，列已试办法、影响和最小解除条件。
7. owner 控制改规、范围、预算、真实账户与阶段放行。验收意见从前五步齐且材料齐开始，fix-first 换候选，批零另走十二项。正式交接要交未到账的外环、carry、环境例外、既有成本和原始 URL，不能只给截图。

## 三张完整示范

以下为拟执行的预期，均未启动。每张的精确文件清单、用例序号、平台、命令、挑战入口和后继见对应主记录。原 red_cmd 只是入口，实际须发现并运行逐名测试。如果卡上命令本身不能产生断言红，先找同目标现行 CI 证据，缺失则停下来修卡。

### 首测可行性要先过的小关口

[P15-G02 的 how.use](../../tasks/p15-1-skeleton.json#L177) 只有旧 rename_replace，新 os::replace_file 属于本卡实现。测试直接静态调用尚不存在的函数会编译失败。**这是首测路径待定，不能算已红。** 先让独立者核准测试夹具用稳定可执行接口启动探针，写入旧文件或空路径后从真实文件结果断言，不许把符号不存在、子进程没跑、用旧接口模拟预期或伪造错误当成断电结果。命令例用实际 CLI 退出码和标准错误，原版把未知命令当别的输入时应在指定断言失败。若没有可编译、可实际运行且能触发两个断点的测试入口，最迟 P15-G01 开工前要把这项归入测试接口裁决。可选在 P15-G01 单独送审提供最小的既有改名行为适配与测试断点，P15-G02 仍独占完整耐久语义。先核文件归属、触碰 runtime 是否与骨架范围冲突、隔离断点和首红断言，需批准后才动两卡。若已有等价探针则不动 P15-G01。禁止在 P15-G02 纯测试提交夹产品桩。P15-G04 的类型兼容也只算编译门，allowed/across 到 P15-G06 才探。

**凭证首测有额外冲突。** [P15-G02 的第 2 个用例](../../tasks/p15-1-skeleton.json#L134) 把旧兼容和新凭证行为写在一起，[施工段](../../tasks/p15-1-skeleton.json#L222) 另写“凭证先红”。[P15-G04](../../tasks/p15-1-skeleton.json#L380) 两步也写先红，how.red 又只写骨架通则。[check_proof](../../../tools/check_tdd.py#L219) 按文本提取，不足以自动证明这些子项。建议按独立小 PR 明列以下子断言和首测证据，保留原两条点名与历史兼容绿。若现行首测解析不能区分，先评审分例与断言保护，不得删原文。

- `credential_roundtrip_and_missing_quarantine`，P15-G02 三平台。原请求字节不变，显式真往返仍真，新建缺省 false。旧事件缺位重扫，未判明时释放次数 0。首红应来自凭证丢失或释放错误，非缺符号。不得用同批的真实凭证读写权做测试。
- `credential_constraint_and_message_compat`，P15-G04 三平台。向测试库提交非法值应被约束拒绝，非法行 0，重开不变。旧消息需可读，缺批准不授凭证权。新核阅字段只对允许路径可见。首红须在约束或越权断言。若建表前无法形成真实前后对照，与 P15-G02 一起先裁决可执行入口。取证人按首测、独立破坏和同头 CI 分工。

### [P15-G02](goal-cards-skeleton.md#p15-g02)　批 1 骨架二，运行时、默认实现、命令行

只在 P15-G01 和批零均放行后。59 个 edits、271 个 creates，tests 无独立清单，测试入口在 creates 下如 crates/agent-cli/tests/base/later_command.rs。禁止改 P15-G03 的图或 P15-G04 的库、把桩当成功。

第一层　旧调用方以默认字段编译运行，未实现命令明确报告归属卡。判败 用空成功结果代替未实现接口。本例无独立 verify、how.job，按原 accept 与反例、现有门和真实产物验。

骨架 10 例 5 组。how.red 明确点名 a_command_not_built_yet_says_whose_it_is 与 replace_file_is_whole_or_absent 须断言红，凭证子项另核下述矛盾。plan.py check 只能验结构，必须单列 CLI 与文件替换的可执行探针，编译错误不收。独立破坏分别令未知命令误返成功、替换留下半文件；另把一处未实现误作空成功，核 reject。验三系统老消费者和旧日志。

原卡首测预期　骨架卡不要求先红（《06》第 5 节），new_fields_default_to_old_behaviour 看的是一期的测试在加了字段以后照样绿。先写测试、先看它红的是 a_command_not_built_yet_says_whose_it_is 和 replace_file_is_whole_or_absent，两条都是真行为。

红入口　`python3 -I tools/plan.py check`　绿入口　`python3 -I tools/plan.py check && cargo clippy --workspace --all-targets --all-features -- -D warnings && cargo nextest run --workspace`

第二层按下表展开。每行从原件读取完整前后条件，例号对应主记录。新增规则须另审，不改下列原分组。

|组|按序施工与依赖|例号|至少核这一条断言（完整原组仍须全跑）|
|---|---|---|---|
|1|cmd/mod.rs 的表，还没做的命令一行一个，--help 里不列，敲到了答 not built yet。带 testkit 编的多一个永远没做的，测试拿它证|1|`a_command_not_built_yet_says_whose_it_is` --help 里没有它。zz-later 的两条标准错误只有一行 not built yet: P15-Z99、退出码 1，后面跟什么都一样。列着的没有一条答 not built yet。没做的每一条都不在上一级的 --help 里，标准错误只有 not built yet: &lt;表里那张卡&gt;、退出码 1。漏藏一条就红，点名是哪条。做它的卡合了，表里自己少一行，这条不用改|
|2|traits.rs 加新字段、新方法，每样都给一个“等于老行为”的默认。编译器报哪个构造处缺字段就补哪个，老断言一行不改。凭证先红，Label 加独立 credential 位，兼容解码先辨缺位 TX02 DeltaSink 私有来源键和只读访问器，默认空且不上网。|2、3、7|`new_fields_default_to_old_behaviour` 除了说明里点名的五个文件，不改断言全绿。凭证组另判，新值默认 false，显式真往返不丢，旧缺位进隔离复扫，判不清不释放 TX02 原请求不变，消费者兼容。|
|3|os.rs 写全 replace_file。日志、内容文件、改名三处画上 cut!，在改名前后各断一次看文件是不是完整的|6|`replace_file_is_whole_or_absent` 断在改名前，旧的全文还在，本来没有的还是没有。断在改名后，新的全文。老文件的权限仍是 0600，新建的是 0644（Windows 不看）。链接还是链接，换的是它指的那份。没断电时目录里不剩 .tmp-|
|4|测试件写全三份，need.rs 看外面的程序在不在，CI 上该有的不在就当场失败。os_files.rs 看权限、造链接。os_tty.rs 开伪终端、强杀。env/os_spawn.rs 写全 open_held、copy_held（box.md E-9）|4、5|`missing_program_is_red_only_where_it_must_be_there` 第一、三次答假，打印 skipped: no no-such-program here。第二次失败，文字是 no-such-program must be installed here。git 那次答真|
|5|新文件放空壳，空函数写 stub!("&lt;卡号&gt;")，一调就记一笔、报 not built yet: &lt;卡号&gt;。别的领域要换成假的那些包上 seam!。前几批暂放 mod.rs 的空函数，挪进这一批才建的那个文件，mod.rs 只留 pub use，填它的卡动不了 mod.rs。测试文件先放空的。App::fixed 和键没写时的值写全。最后对一遍，卡片要的文件、设计点名的类型和空函数一个不缺 PG-WIRE wire_cap 默认 None，补全构造。|8、9、10|`stubs_say_not_yet` 空函数一律写成 stub!("&lt;卡号&gt;")，点名要回空值的写 stub!("&lt;卡号&gt;", 值)。卡号是真的、还没合、管得到这个文件。没有 todo!、unimplemented!、panic!。都对，多印一行 ok stubs_say_not_yet。它答什么、记什么，P1-X47 已经证过。脚本的空壳各跑一次，标准错误里是 not built yet: &lt;卡号&gt;、退出码 1（model/ 两份例外，照 flow.md，没有用例就退出 0）|

[原件 L113](../../tasks/p15-1-skeleton.json#L113)。按 linux、macos、windows 取适用作业。上游 [use](../../tasks/p15-1-skeleton.json#L176)，修改点 [change](../../tasks/p15-1-skeleton.json#L180)，新写 [write](../../tasks/p15-1-skeleton.json#L208)。交接 P15-P01、P15-P02、P15-P05、P15-P08、P15-P09、P15-P10、P15-P12、P15-B01、P15-B02、P15-B03、P15-B04、P15-B05、P15-B07、P15-B10、P15-B13、P15-B14、P15-B15、P15-B16、P15-B17、P15-B18、P15-B53、P15-B21、P15-B22、P15-B23、P15-B25、P15-B33、P15-B48、P15-E02、P15-E05、P15-E06、P15-E07、P15-E29、P15-E10、P15-E12、P15-E18、P15-E19、P15-X32、P15-X34、P15-D30、P15-S01、P15-S04、P15-L02、P15-L13、P15-L16、P15-L17、P15-L23、P15-M01、P15-M05、P15-M08、P15-M09、P15-M10、P15-M12、P15-M13、P15-R38、P15-R15、P15-R19、P15-B29、P15-B30、P15-B46、P15-E24、P15-E36、P15-C02、P15-C04、P15-K04、P15-K06、P15-S10、P15-M14、P15-M38、P15-A02、P15-T26、P15-V06、P15-W10、P15-C31、P15-C42、P15-R29、P15-N25、P15-R40，另核主记录列出的调度与到期消费者。

### [P15-B11](goal-cards-base.md#p15-b11)　合并和默认清单

P15-B10、P15-M01、P15-P06 等全合。只写 setup/plan.rs、setup/names.rs 和 setup_plan.rs。P15-B12 消费结果，不能在此创建 Runner 或私改目录授权。

第一层　多层配置合并后，对照来源、最长工作区匹配和强制权限扩展。判败 把低优先级工具列表拼回高优先级清单。本例无独立 verify、how.job，按原 accept 与反例、现有门和真实产物验。

30 例 8 组。merge_order_table 对九层相邻八行，工具整表取高层，技能去重合并。检查 Why.from、over 与缺层回落。合并是纯计算，原输入不变，不虚构数据库断点。独立者把技能改为整表覆盖、把环境预设顺序反转，并另故意拼回低层工具。按 PR SHA 种子做 5,000 份独立参考。

原卡首测预期　merge_order_table 先红，骨架放的 merge 只答 not built yet，八行一行都算不出来。

红入口　`cargo nextest run -p agent-std --features testkit --test base setup_plan::`　绿入口　`cargo nextest run -p agent-std --features testkit --test base setup_plan::`

第二层按下表展开。每行从原件读取完整前后条件，例号对应主记录。新增规则须另审，不改下列原分组。

|组|按序施工与依赖|例号|至少核这一条断言（完整原组仍须全跑）|
|---|---|---|---|
|1|plan.rs，写 pick（从高到低第一个写了的）。merge 先只选角色，把角色文件插进 Level::Role，再加上配置和内置。其余每项都走 pick，记一条 Why（over 写被盖掉的下一层的值和从哪来），只有 skills 是各层合起来、去重、高的在前，它的 Why 写最高那层、over 空着。who 里有 Level::Post 的，intro 只少角色正文。有 bound 就取交集|1、2、3、28|`merge_order_table` 8 行里每一项都取较高的那层，只有技能是两层的合起来、高的在前（B-130）。去掉它以后取较低的。Why.from 写的是取到的那层，Why.over 写的是被盖掉的那层，只剩一层时是空的。技能没有哪层被盖掉，from 写高的那层，over 总是空的|
|2|merge 选环境，只读 has.envs，自己不探。写了预设就调 preset::resolve，更高或同一层写了 profile、env 的用写的。只有老键 profile 时是 local、网络全通|4、5、6、7、14、26|`env_list_takes_first_usable` 前两次都是 sandbox。第三次是 container，notes 里有 it cannot limit memory here: macOS has no way to limit one command。第四次仍是 sandbox。第一次的 why 写出 container 缺什么|
|3|probe_names，写了 env 就照先后给那几个。没写的，free 和只有老键的给 local，别的给 sandbox|8|`probe_list_table` 依次 &#91;sandbox&#93;、&#91;sandbox&#93;、&#91;local&#93;、&#91;local&#93;、&#91;container, sandbox&#93;、&#91;local&#93;、&#91;container&#93;。没有去探，have() 仍是空的|
|4|&#91;workspace&#93;，路径解开链接，会话根在它下面才算，只取最长的那段。preset profile env 当一层合，rw hide 接在后面，net 盖过预设的|9、10、11|`workspace_longest_path_wins` /w/x/y，rw 是 /c /b，预设不是 free（不叠加）。/w/z，预设 free，rw 是 /c /a。/wx，两段都不算|
|5|names.rs 的加减，全带符号就在默认上加减，全不带就整份替换，混着写报那一句。默认项里没登记、宿主也没报的去掉。别人编进来的自动加。permissions 减不掉，整份替换的清单里没写也补上，补在最前面|18、19、20、21、27、22、23|`tools_plus_minus` ①setup/names.rs 的 TOOLS 那一份（现读，不写死个数）去掉 bash 加上 x9 ②只有 read ③报错，文字正好是 tools: write either a plain list or only +name / -name entries, not both。①②的清单第一项都是 !&#42;|
|6|填 EnvWant，image image_setup needs setup 取最高那层整项，四个上限各取各的，记下写在哪。启用的包的 pack-data/&lt;包&gt; 可写、里面的 host 看不到。.open-agent 在 local、放手档以外只读。heavy 三条任一条就真|12、13、15、24|`prepare_keys_come_from_role_flow_and_config` EnvWant 的 needs / setup / image 依次是 ①git / make deps / a:1 ②uv / make deps / a:1 ③uv / npm ci / b:2。image_setup 依次是 apt-get install -y jq、apt-get install -y jq、apk add git。sandbox 那次 needs、setup 和③一样，多两条 Why，image: b:2 (not used: this session runs in sandbox)、image_setup: apk add git (not used: this session runs in sandbox)。limits 的内存（MiB）、CPU（千分之一核）、进程数依次是 ①4096 / 1000 / 没有 ②8192 / 1000 / 256 ③1024 / 1000 / 256，①用 sandbox 时内存是 2048。③的 limits_from 里 memory 是 memory in  接 Why.from 那个名字，cpus 是 env.cpus，①的 memory 在容器里是 env.container.memory。image_setup 取自项目里的角色、流程文件的那几份，image_setup_from 是那个文件，取自你的全局配置的是空|
|7|名字，先换 @small、@strong、@main，强度退到有的那档。查不到的报 Unknown，带是哪层写的。工具、技能只跳过。选出的模型不在 &#91;route&#93; allow 里报 Blocked，给两个办法|16、17、25、29|`unknown_names_say_where_from` 第一次是 PlanError::Unknown，文字 unknown model 'x' (from role 'reviewer'); see openagent list models。另四种都是 Unknown，what 依次 role、permission profile、env、store。最后那次是 Err，文字正好是 'review' is in packs a and b; write a/review or b/review。工具 zz 不报错，why 有一条写它被跳过|
|8|最后调 Preset::fits，没有隔离又没人在场时，先拿掉不是你点名的 bash、process 和包里会跑命令的工具，包的数据目录和你自己配的 rw 不算。仍不合就 Err|30|`default_bash_and_packs_do_not_stop_background_work` 第一份 Ok，环境 local，工具里没有 bash、process，别的默认工具都在，rw 照旧有 pack-data/web 和 ~/notes，why 里有 bash left out: no sandbox on this machine，intro 的最后一行正好是 You do not have: bash. If the task needs it, finish with status blocked and say so.。甲、乙都是 Err，显示里含 this machine has none。丙的 intro 正好只有 You do not have:  开头的那一行，没有 Go.|

[原件 L814](../../tasks/p15-1-base.json#L814)。按 linux、macos、windows 取适用作业。上游 [use](../../tasks/p15-1-base.json#L954)，修改点 [change](../../tasks/p15-1-base.json#L960)，新写 [write](../../tasks/p15-1-base.json#L961)。交接 P15-P11、P15-B12、P15-M36、P15-A02、P15-A09，另核主记录列出的调度与到期消费者。

### [P15-X33](goal-cards-cross.md#p15-x33)　外环，运行、终端、入口接起来

独立作者，先核四个 tests 文件与真实 by。Rig 只换时钟、模型等卡明许的替身。真库、真实 Core、提交和重开不能被替代。逐个交真模块命中证据。

第一层　两个进程竞争共享资源时核对唯一所有者、终态提交和并发费用上限。判败 将多个在途估算当成已获授权的实际用量。本例无独立 verify、how.job，按原 accept 与反例、现有门和真实产物验。

28 例 9 组，以 run_end_closes_everything_in_one_commit 为例。常规结束、db.commit.before@run/ended:1、db.commit.after@run/ended:1 三路各重开再报。核 done、待办 void 有原因、交付物清理时刻、holds 零行。独立破坏漏封待办、漏退预留、按 why 制造坏证据。核真实到期，决不以 stub 抛错算接缝已测。

原卡首测预期　run_end_closes_everything_in_one_commit 先红，骨架里正文是 not built yet: P15-X33，换上以后红在待办还是 open。每条写完，照登记里的 why 造一份坏证据，它也得红。

红入口　`python3 -I tools/outer.py mine P15-X33`　绿入口　`python3 -I tools/outer.py mine P15-X33`

第二层按下表展开。每行从原件读取完整前后条件，例号对应主记录。新增规则须另审，不改下列原分组。

|组|按序施工与依赖|例号|至少核这一条断言（完整原组仍须全跑）|
|---|---|---|---|
|1|outer_x33.rs，结束、开工、到点三条都断在点名的 db.commit，三份去掉编号和时刻逐列比。开工那条在“看过一眼”和提交之间用闸门停住，这时按总停。demo 那条给 Parts 多加一个模块，产品代码一字不改 TX01 两种关键收尾错与普通错分开测。|1、2、3、25|`run_end_closes_everything_in_one_commit` 1) 同一次提交里，任务 done、待办 void 带原因、交付物写上清理时刻、holds 0 行 2) 3) 重开时这四样要么都在要么都没有，最后和第 1 份逐列相同。不许，任务 done 了，待办还开着 TX01 关键失败时状态和钱均退回，阻断仍存，重开不再派，解除故障只收尾一次。非关键只退坏行，通知和其他行仍生效。|
|2|待办和停四条，答都走 ask answer 背后的函数，两个客户端用两个线程、一道栅栏同时答。停着的时候数假模型收到几问。停用验收器用 pack disable 背后的函数，再放开。#10 固定会话号，每轮 hold 对预留，Go 后同序两次 settle，只更新一次 Meter。核 80/95 笔实付、Short 后复核可取|4、5、6、13|`your_yes_moves_the_waiting_step` q1 的步骤在同一次提交里接着跑，待办是 applied。q2 的任务换到现在的配置。grants.toml 正好多一条，同样的信不再问。第 2 步同答都算成功，异答只一方成功、后提交者得 conflict，两轮各只采纳一个答案。第 3 步只生效一次，提交前断电需重做，提交后读到原结果。不许，待办显示答过了，步骤还停着|
|3|钱两条先写 books，挂在写库那一处，每次提交以后核 已花 + 已预留 ≤ 上限。假模型服务器自己数 token，合计拿它的数乘价格来比，不拿 ledger 自己加 TX02 4 路估值与实耗分开控制，核所有祖先、实际峰值及末次。等 R20，先核首次屏障再逐笔比旧新额度和晚到真账。|26、28|`five_dollars_three_agents_want_eleven` 1) 三步都开了工，头一片每家占 1050000 微元，没有一家占到 $4.00。任何一次提交以后 已花 + 已预留 ≤ 上限。停下时正好一条待办，键 budget:run:&lt;编号&gt;，三步都挂在上面 2) 一共正好 2 条待办。ledger 44 行，合计 11000000，等于任务的已花。c 结束的那次提交里它那行预留没了，a、b 接着拿到新的一片。做完以后 holds 是空的 3) c 那一行 known = 0、数不是 0。在这一行写进去以前，押着的那笔一分没放 4) 假服务器收到 47 个请求。断掉的三次正好多三行、各 350000、known = 0，各和自己退预留同一次提交。没有哪个会话占着两份。合计 12050000。不许，三家都以为 $5 是自己的。断一次少记或记两笔。核账十二条都是 0。|
|4|聊天三条起真的 Gateway，用 agent-client 连，“没人看着”就是断开客户端再 walk。撤回那条断在第一次 file.rename 以后。晚批 #226 三份都数假邮箱，首封结果后同一步再发不同正文，核两次调用和摘要，拒后才答 done，核 Deny、无第二封且不新增待办|27、7、21|`chat_you_walked_away_from_asks_after_one_share` 1) 假服务器正好收到 5 个请求就停 2) 还是 5 个。待办正好一条，标题 This chat has cost $5.00 since you last wrote, and nobody is watching. Go on?，选项 add unlimited 3) 又正好 5 个，再停 4) 待办变 void，接着做，那句话模型看到了 5) 12 个请求都有，没有待办，只收到两句 This chat has cost about 6) 重开以后没有第 6 个请求，待办还是一条。不许，关窗以后烧一夜。你看着的时候被它停下。不答就把聊天关了。核账十二条都是 0。|
|5|两个进程抢同一份主目录五条，都起真的 openagent（Home 给路径），同时敲用一道栅栏。PATH 上放一个只记参数的假 docker。数 gateway.json 里的进程号换过几次、假模型收到几个请求。“以后都行”那条 Windows 上用 Home::untouched()，标准输入接管道|10、11、9、8、14|`only_one_service_owns_the_home` 1) 退出码 7，写着哪个目录已经有人在用 2) 起得来，原任务接着做，按编号查只完成 1 次。不许，两个同时派活，或死了的还占着|
|6|排队、清理、花费四条，每问压 1 秒（假时钟），从 events 数同一刻几个在跑，不靠真等。编译那条在计数文件里加一减一，记下最大值。清理那条把会话文件时间改旧 40 天。固定只读与错峰释放，另验写互斥，重开查 claims 等待原因和满占|16、20、12、15|`two_projects_share_the_slots` 2) b 那个的 queue 是 sessions 3) b 那个是下一批开始的，前面只多等了正在跑的那 2 个。41 个都 done。只有 a 的那份从头到尾两个名额都用满。不许，b 等到 a 的 40 个都开过。核账十二条都是 0。下一席必须给 b。另把相同目录两步改成同项目写，确认不可同时占用。|
|7|挑系统的两条，限不了内存那条登记里 on 只有 macOS，在那份作业里判。体检那条真装开机服务，写在 os_service_x33.rs，断网以外、一次一条，结束时不管红绿都 service uninstall|17、22|`a_limit_a_mac_cannot_keep_is_said` 1) 开不了工，文字正好是 cannot limit memory in sandbox: macOS has no way to limit one command ／ to allow: set env = "container", or remove env.memory 2) 有一行 sandbox cannot limit memory, cpus, pids here: macOS has no way to limit one command，退出码不因为它变 3) 用容器跑，开头说了一句换了、为什么 4) 照常输出 hi。不许，不限内存也照跑、一声不吭|
|8|两份 os_container_x33.rs，Linux 先 need("docker")，用真的，容器有几个用 docker ps 照标签数。macOS、Windows 用共用的假引擎 tests/world/engine.py（《04》7.1），看它记的 run、rm。在造环境那一处记下每次的 EnvWant。十分钟、两天都用 walk|19、18|`next_step_and_checks_each_get_the_right_home` 1) 第二步用得到 x1 2) 两步的 keep.key 一字不差，验收那次的 keep 是空 3) 里面没有 x1。不许，验收的环境接着用干活的家目录|
|9|弄坏两条调 python3 -I tools/inject.py，每类抽第一条，各看自己那种凭据。写错断点名的那条用清单的副本，看它记 not hit、最后退出码 1，不看任务做没做完|23、24|`one_fault_of_each_kind_really_hits` 1) 每条都是 hit，各带自己那种凭据，断点的 OA_CUT_LOG 最后一行、信号 9（Windows 上是我们给的那个退出码）、转发口断过的连接、/_truth 的故障标记、写失败的错误码、改动的时刻 2) 能自动恢复的都恢复了，时间在清单写的以内 3) 从外面动手的那几条，用的是没有断电点的那份 不许，有一条写恢复成功却没有凭据 核账十二条都是 0|

[原件 L819](../../tasks/p15-1-cross.json#L819)。按 linux、macos、windows 取适用作业。上游 [use](../../tasks/p15-1-cross.json#L945)，修改点 [change](../../tasks/p15-1-cross.json#L953)，新写 [write](../../tasks/p15-1-cross.json#L954)。显式 use 消费者为空。交接另查 P15-R20、P15-R12、P15-S02 与 P15-X06 等调度和到期条件。

其中 run_end_closes_everything_in_one_commit 按 [原登记](../../tasks/blocks.json#L168) 核三块真模块及九张 by。未齐时先做可通过的独立对照或择已绿上游再定向破坏。齐备后先绿再破坏，不能拿桩、缺实现的收尾路径或原有红充当破坏证据。

## 什么时候能用 OpenAgent 构建 OpenAgent

**现规还没有允许用 OpenAgent 取代 Pi 道的卡。** 区分读卡建议、在无权副本产候选、代持仓库凭据和自批。前两件可分级试，后两件不靠产品升级取得授权。用已通过的上一版本和独立控制者，不能让本卡刚写的功能证明它自己。先跑一次不影响主仓的影子演练，要求同样的首测、权限、平台与证据，失败退回 Pi/人工。所有实验需在正式流程准许、隔离与成本已核后进行。

|已验证版本和最早边界|适合接手的工作与下一卡|不能承担、切换证据与回退|
|---|---|---|
|一期，当前工作区版本 0.1.2|已验证二进制只读研判 P15-G01 的五目标与文件冲突，CLI 单会话。没有可验证包就只由外部执行者读卡|没有 1.5 任务调度、可信持久图、团队审核。不给远端钥匙。旧日志、撤权、无写核完才保留辅助|
|P15-X06 过且 0.2.0 产物核验后|最早建议用 P15-G05 做隔离读卡演练。P15-B30 在 P15-G05 合后可试单会话生成候选测试和实现差异。可用批 1 已验任务、取消、日志和审批|不依赖当批才做的工具制作。重新启动只复用已经验过的断点，红回执与 GitHub 仍由外部会话核|
|P15-X09 过，2A/2B 同为 0.3.0 线|仅在已合且已验的 2A 能力上辅助未领的 P15-T26 或 P15-T27；若 2B 已先跑完，改用历史副本演练|P15-X09 不是 P15-T26 的额外前置。不要为了自举卡住并行开发，不使用未合的自身工具作为验收器|
|P15-X13 与两门、0.3.0 齐|给 P15-G07、P15-W17 生成多路只读任务或候选测试，任务级通信与结果按已验证规则|多人不等于独立，无盲审证据就分物理副本与外部独立者。取消、费用归一和交付一次三项任失效回单会话|
|P15-X17，0.4.0|用已发布流程在 P15-G08、P15-S14 等后续工作前整理题单、提醒、汇合只读验收|不能自动发版或接管审批。重复触发零重复开工、跨版本不复活撤权才复用，否则停触发|
|P15-X21，0.5.0|辅助 P15-G09 和 P15-D12 整理候选证据，查跨日断点、缺件与试验日志|原始件、授权、独立计分、候选一致性仍外验。读不到按未核，退回人工逐项核|
|P15-D40 后同一 1.0.0 候选|只读对账 P15-X24、P15-X25。A 过为预发布，B 过同包转正式|72/168 小时和原门不变。任何改包重来，不能拿产品自动化签自己。更大规模软件工厂另立计划|

### 一条有真实文件冲突的演练

用已验旧版协助 [P15-T35](goal-cards-tools.md#p15-t35) → [P15-T26](goal-cards-tools.md#p15-t26) → [P15-T27](goal-cards-tools.md#p15-t27)。不把链缩成唯一前置。下列是未来可采的运行脚本说明，不执行命令。演练时若 0.2.0 尚无相关可用接口，只交普通文本给 Pi，禁用新能力。

|步|执行者与已验证入口|输入、输出、权限和不通过怎么办|
|---|---|---|
|读卡和分工|外部执行者通过 plan.py card、next 和一父记录，OpenAgent 通过已验 CLI 只读输入摘要|P15-T35 已合且当前主干有效，同时核 P15-M20、P15-T05、P15-G06 以及外环。任何上游未合只继续别的就绪卡，不预写。P15-T26 与 P15-T27 都碰 tools/make_tool.rs，一棵树一个写手|
|隔离|外部持锁领首项，在 task/P15-T26 从已合主干建树。只向旧程序送去无凭证副本和允许路径|实现限 runner 的 tools/make_tool.rs、made.rs、extra.rs 与两测试文件，逐项看[卡面](goal-cards-tools.md#p15-t26)。独立者另树仅读同一输入，不共享缓存、历史、成果或密钥|
|写首测|旧版模型仅提文本补丁。Pi 审后在 make_tool.rs 与 crash_make_tool.rs 两个测试文件落地，外部核无产品 diff|用原卡的 similar_tool_suggested_first 证明真实失败；write_try_use_in_same_task 检查 pack.toml、tool.py、accepted.json 与使用范围。核草稿和宿主 work/.made/ 两份记录，第二份改名前中断不能凭第一份使用。P15-T27 批准的是含 accepted.json 的全树摘要，不能复用 try 排除自身的摘要。红绿入口 `cargo nextest run -p agent-runner --features testkit --test tools make_tool:: crash_make_tool::` 在授权 CI 逐例查|
|开 PR 与核红|受权写手提交纯测试，开 PR 查实际三系统，独立读取 GitHub Actions 明细|保存 head/test 名/错误原句。若只有编译错误、与上游无关的红或未运行，停在首测，不生成实现。重连后从原 PR、头与已核清单恢复，不重复开 PR|
|实现与中断|红齐后旧版给候选，外部执行者按 how.steps 落到真实 P15-T35 脚本执行、草稿、试验与当次装配|文件内容变则验收凭据不可复用。把写入前后、撤权后续跑纳入校验，旧输出可读，不能重复安装。丢会话不丢远端已交首测和独立记录。权限失效停写，不能换工具绕过|
|独立复核|独立树读实现候选，先推 check/P15-T26。另一个未参与该模块的人取外环真实证据|假造旧摘要仍可用、错作用域可调用、漏掉应拒条件分别作不同破坏，必须打中对应断言。执行者无审批权。独立者掉线则等接替，不把自己输出当 review|
|推实现与修复|外部受权会话推实现，验同头全部用例、mutants、挑战、outer 与审查|失败先归因。产品错误修产品，测错按保护流程，证据错补同头。换头重绑复核。上游合后红暂停所有合并，内容变化重取计划|
|合后解锁|外部核主干与三系统并释放领取。按 next 重算；P15-T27 另等 P15-B23、P15-B25、P15-L08、P15-X43 等实际条件|重新从已合主干分支。keep_only_proposes 首红的观测为待办 0 条，绿应正好 1 条，批准前无长期安装。对照同项目新任务、异项目和撤权重启。P15-T27 的 pack_cmd:: 也要跑，原命令用 &&，如首套红短路必须同头分别取两套日志，不能拿 P15-T26 的绿结果代替|

**独立交接点**　P15-X43 的 `made_tool_uses_what_is_there` 用 P15-T26、P15-T27、P15-T35 三张 by 验同一条链。试用与正式调用分开存账，第二步前清假站计数，另存全程日志。本次 use_tool 实际 10 次，不能多出 10 个模型请求，schema 逐字节相同。同项目可用，换项目找不到。外环作者不参与三张实现。

断点账仅保存完整卡号、基线、测试/实现/check 头、工作树与领取人、已完成的步骤、原始运行链接、未核项目和授权时效。恢复先查同头和当前权限，不存密钥或临时许可；领取不明先核 claims 与活跃会话，不按超时偷领。
