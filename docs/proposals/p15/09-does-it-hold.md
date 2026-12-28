# 撑不撑得住：能不能做、能不能扩展、快不快、稳不稳、安不安全

> **R15.9 执行口径**　工程流程以 [06](06-workflow.md) 和活动卡为准。旧数量、排期、自动派工、预写、复跑队列、演练库和多组推送均已撤销。文中旧工具名只保留历史语境，不是待实现项。产品验收与批门不变。


> 这一页由 `工作底稿/写撑不撑得住.py` 生成：提到的规则设计里都有，用例任务卡里都有，少一条就写不出来。
> 规则号的头一个字母是哪份设计：B 底座、E 隔离、P 权限、F 图、R 运行器、L 账本、C 连接、W 自动化、T 工具、N 记忆、M 选模型、A 团队、V 验收、S 服务（`03_怎么做/`）。
> 怎么查的：12-22，六个只读的 agent 各看一个方面，互相看不到；我逐条定，再改进设计。他们读规则、读一期代码、查官方文档、在内存里小算，**没在真机上跑**。后来写用例、逐张验收卡片、整份验收、开工前预演、照十二个方向逐条对时又查出来的，编号写 `补-` 开头。第二版（12-23）请红队打出来的写 `红-`；改完以后五个人互不相见地又查一遍查出来的写 `收-`。收尾的改动再请没参与的人看，查出来的写 `末-`。要真跑才算数的都在第 6 部分。

## 0 结论

| 方面 | 结论 | 查出几条 |
|---|---|---|
| 能不能做出来 | 能，没有哪块要推倒重来。真会让人吃亏的是没写明的系统默认值，和几处照抄会搭不起来的接口 | 系统 19 条（高 1），接口 15 条（高 5） |
| 能不能扩展 | 能。41 个口子，每个都要从外面加一样东西来证明；原来不通的，在现有架构上补通了 | 补通 17 处 |
| 快不快 | 平常用有几十倍余量；重度用一年，骨架也够。毛病是几处“每次从头算”“只涨不落” | 16 条（高 0） |
| 稳不稳 | 断电、抢活、重复回调、对外动作不发两次，都站得住。毛病在模块之间的缝里，没有一条会丢数据；最重的三条是“按了停停不住”“没人答自己算通过”“恢复后没人重新问”，都补了 | 75 条（高 32） |
| 安不安全 | 先后查了五遍，能不经你点头跑到隔离外、拿到看不见的钥匙、把数据带走的，都补了；最重的是 `S3`、`红-1`、`收-1`、`末-1`。另外松开了 31 处管得太死的 | 78 条（高 41），松开 31 处 |
| 有没有做重 | 有 9 处是两套机制做同一件事，都并成一套，功能不变 | 9 处 |

全部改进了设计，每条都有用例守着。改完以后，平时要你点头的次数没有变多：补漏洞的那几条，正常用法都另有一条“不许误伤”的用例。

## 1 能不能做出来

### 1.1 系统和平台

| 编号 | 轻重 | 不改会怎样 | 现在怎么做 | 规则 | 哪条用例守着 |
|---|---|---|---|---|---|
| OS-1 | 高 | 远程机器照默认装好，一台也连不上：ssh 跑单条命令时不读登录脚本，找不到 `openagent` | 默认命令自己把 `~/.local/bin` 放进找程序的路径；还找不到，就说清全路径怎么写 | C-68 | `default_install_is_found_over_real_ssh`（P15-C13）、`missing_program_is_explained`（P15-C13） |
| OS-2 | 中 | Windows 的计划任务默认跑满 72 小时就停，用电池时不启动 | 四项写死：不限时长、用电池也跑、不因拔电停、优先级正常 | S-52 | `windows_task_matches_sample`（P15-S06） |
| OS-3 | 中 | Linux 上一条编译把内存吃光，系统把整个服务一起停掉，所有任务都断 | 服务文件写 `OOMPolicy=continue`；命令自己排到最先被杀的位置 | E-174 E-37 | `helper_raises_its_own_oom_score`（P15-E06）、`os_local_command_dies_before_the_host`（P15-E03）、`linux_unit_matches_sample`（P15-S06） |
| OS-4 | 中 | 命令要从终端读密码时被系统挂住，干等 10 分钟 | 换一个会话起命令，马上报错；`git` 不弹问 | E-175 E-93 | `os_tty_read_fails_at_once`（P15-E03） |
| OS-5 | 中 | 在 Docker 里跑，提示去改宿主机才有的设置，指错路 | 先认出“在容器里”，给在容器里能用的写法 | E-110 | `probe_inside_a_container_says_so`（P15-E16）、`bwrap_that_works_in_a_container_is_used`（P15-E16） |
| OS-6 | 中 | 体检试的和真跑的不是同一条命令：体检说行，开工全报错 | 两处用同一个拼参数的函数；`/proc` 挂不上就去掉它再试 | E-110 E-30 | `probe_uses_the_same_arguments_as_a_run`（P15-E16）、`proc_mount_refused_is_retried_without_it`（P15-E16） |
| OS-7 | 中 | 给 Ubuntu 的修法重启就失效；隔离里的 Chrome 起不来，CI 也查不出 | 给重启后还在的配置；体检多试一层；CI 加一个不放开限制的作业 | E-110 | `probe_runs_it_not_just_looks`（P15-E16）、`nested_sandbox_refused_is_noted`（P15-E16）、`trial_linux_bwrap_profile_is_enough`（P15-E33） |
| OS-8 | 中 | 装成服务后，走 ssh 的 `git` 拉不了也推不了：私钥藏着，又没人代管 | Gateway 自己起一个代管钥匙的程序，只加没口令的默认私钥；`ssh_agent = false` 关 | E-176 E-16 E-91 | `starts_an_agent_when_none_is_running`（P15-E30）、`a_working_agent_is_left_alone`（P15-E30）、`ssh_agent_false_starts_nothing`（P15-E30） |
| OS-9 | 中 | 一个进程管全部会话，macOS 上默认只许开 256 个文件，忙起来乱报错 | 启动时调高，起命令时还原；体检写出现在的数 | S-131 | `soft_limit_goes_up`（P15-S35）、`many_connections_do_not_run_out`（P15-S35）、`commands_keep_the_old_limit`（P15-S35） |
| OS-10 | 中 | macOS 上装成服务后连不上局域网里的机器，也不说为什么 | 装好时、升级后各真连一次，不通就写清去哪里点 | S-57 S-107 | `mac_lan_address_named`（P15-S06）、`mac_access_is_checked_again_after_upgrade`（P15-S29） |
| OS-11 | 中 | Windows 上后台每跑一条命令闪一个黑窗，抢走焦点 | 换一种起法：给它一个看不见的控制台，命令跟着用 | S-5 | T11 |
| OS-12 | 中 | 推荐的登录办法是替你存 Claude 的令牌，对方条款不许 | 先推荐你自己登录，其次用钥匙；要用令牌的由你自己放 | C-58 | `login_source_order`（P15-C31）、`claude_oauth_env_passes_through_and_is_never_written`（P15-C31） |
| OS-13 | 低 | 外部 claude 的账号文件在放开的目录外面，写不了 | 凭你自己登录的，一起放开；凭钥匙的，用它自己的一份配置目录 | C-58 C-128 | `claude_still_signs_in_and_saves_its_session`（P15-C31）、`key_sign_in_gets_its_own_folder`（P15-C31） |
| OS-14 | 低 | 用 root 跑时 claude 一开始就退出，报错看不懂 | 隔离里换成普通身份；换不了就说清怎么办 | C-129 | `root_in_a_copy_runs_as_a_normal_user`（P15-C31）、`root_in_the_project_is_refused`（P15-C31） |
| OS-15 | 低 | 你给 claude 开了它自己的隔离，macOS 上套两层起不来 | 外面已经有我们这层时，里面那层关掉 | C-61 | `own_sandbox_is_off_only_in_a_copy`（P15-C31） |
| OS-16 | 低 | 续跑时金额上限重新算，断两次最多花三倍 | 传“上限减去已经花的” | C-61 | `budget_left_is_what_remains`（P15-C31）、`less_than_a_cent_is_not_resumed`（P15-C31） |
| OS-17 | 低 | macOS 给后台服务限速，编译比终端里慢 | 标成交互进程 | S-52 | `mac_plist_matches_sample`（P15-S06） |
| OS-18 | 低 | 用苹果的容器时，写了内存限额就起不来 | 去掉它没有的那个参数 | E-51 | `apple_container_args`（P15-E25） |
| OS-19 | 低 | Discord 单个文件的上限记错了，20 到 25 MiB 的发不出去 | 改成 20 MiB；太大就发摘要加路径 | C-104 | `long_text_and_big_file`（P15-C19） |

### 1.2 接口和数据

| 编号 | 轻重 | 不改会怎样 | 现在怎么做 | 规则 | 哪条用例守着 |
|---|---|---|---|---|---|
| IF-01 | 高 | 会话交任务时能给自己开更大的权限，什么都不问 | 身份和权限由程序填，命令里没有这些字段；多要的变成一条待办，不多要的直接开 | R-150 | `submit_with_more_rights_becomes_a_todo`（P15-R38）、`session_submit_is_bound_to_itself`（P15-R38）、`submit_within_rights_needs_no_ask`（P15-R38） |
| IF-02 | 高 | 以后升级重建一张表，挂在它下面的行会被全部删掉，不报错 | 先关掉级联再重建，提交前查一遍 | R-8 | `rebuilding_a_table_keeps_its_children`（P15-R02） |
| IF-03 | 高 | 别人加的东西只能登记一次，改一次配置就没了；两处构造互相等，搭不起来 | 统一一个登记口 `Extra`，每造一份配置都从头登记一遍 | R-149 B-57 | `extra_survives_config_change`（P15-R37）、`asked_before_open_says_starting`（P15-R37）、`same_name_twice_stops_the_start`（P15-R37） |
| IF-04 | 高 | 写库的事务里要用配置却拿不到，只能在唯一的写线程上翻文件 | 排队前取好放进事务；事务里不许读写文件 | R-151 | `a_rule_in_an_unloaded_project_still_fires`（P15-R12） |
| 自查-1 | 高 | 一个 Gateway 管好几个项目，“当前配置”却没分项目：模型、权限会串 | 配置按项目各一份，没人用的 10 分钟后丢掉 | R-151 B-58 | `two_projects_keep_their_own_config`（P15-B13 P15-R12）、`idle_project_is_dropped`（P15-B13） |
| IF-05 | 中 | 一次性问模型时没地方放图，“看一眼版面”做不出来 | 加一个放图的字段 | B-50 | `one_shot_carries_images`（P15-B07） |
| IF-06 | 中 | 权限那个类型放错了包，编译不过 | 挪到运行器里，命令里不出现 | R-150 | `origin_cannot_be_written_in_the_command`（P15-R38） |
| IF-07 | 中 | 一个挂接函数失败，库退回去了，内存里那份没退 | 退回只有一个入口，内存跟着退 | R-13 R-19 | `hook_that_created_then_failed_leaves_nothing`（P15-R03）、`scoped_undoes_only_its_own_part`（P15-R01） |
| IF-08 | 中 | 续一片预算、你按停，都被当成“崩了”，白花一次尝试 | 认字的函数和拼字的代码放一起，用真跑出来的文字测 | B-207 R-117 | `hook_error_splits_real_text`（P15-B04）、`failure_classes_map_one_to_one`（P15-R15） |
| IF-09 | 中 | 压缩完正好要续预算，摘要丢了，要再付一次钱 | 留在会话内存里，下一次接着用 | B-208 | `refill_after_compaction_pays_once`（P15-B04） |
| IF-10 | 中 | 网页对话开着时改了配置，下一句话可能打不开 | 还活着的每一份都找一遍，找到就接着用 | B-210 R-55 | `config_change_does_not_lock_an_open_chat`（P15-B13 P15-R22） |
| IF-11 | 中 | 清理前问“谁在用”，查不成时会当成没人用，删掉在等你的会话 | 查不成就什么都不删 | B-179 R-134 | `gc_skips_when_host_cannot_answer`（P15-B12）、`failed_lookup_is_an_error_not_an_empty_list`（P15-R09） |
| IF-12 | 中 | 后几批的表写进了已经发布的迁移文件，老用户的库里永远没有 | 一张骨架一份迁移文件，合进 `main` 的一个字不动 | R-8 | `upgraded_schema_equals_fresh_schema`（P15-G05 P15-G06 P15-G07 P15-G08 P15-R02） |
| IF-13 | 低 | 几处照抄编译不过 | 类型写清要派生什么，内存、CPU 用整数 | E-47 | `limits_are_whole_numbers`（P15-E09） |
| IF-14 | 低 | 几个天天跑的查询没有索引，存一两年会变慢 | 加九个索引，用例查“没有整表扫” | N-79 | `asks_are_found_without_reading_the_whole_table`（P15-L07）、`due_actions_use_an_index`（P15-L11）、`everyday_lookups_use_an_index`（P15-N02） |

## 2 能不能扩展

- 怎么验：一共 41 个口子（`01附_扩展点总表.md`），每个至少一条用例是**从外面加一样东西**；五张演练卡只用公开的接口和文件，`crates/` 一个字不改，每批末第二步就跑。十套公开的契约测试，外人能拿去跑自己写的那一份。
- 不通怎么办：停下来改口子，不改演练。原来不通的 17 处，都在现有架构上补通了，每处改了什么、哪条用例守着，在 `01_架构怎么扩展.md` 第 8 节。
- 先后：总登记口 `Extra` 在第 1 批就开；其余的口子，每批头一张卡先开，这批的功能后做，自带的也走同一个口子。
- 开口子不许拖慢：什么都没加时，和改之前一样快、一样的请求（`nothing_extra_changes_nothing`（P15-R37））。

## 3 快不快

### 3.1 按三档用量算

- **平常**：一个对话加五条规则，一天约 700 次模型调用。
- **重度**：一天 200 个任务、600 个会话、1.2 万次调用，10 步同时跑；一年 438 万行账、22 万个会话。
- **顶格**：一个任务 4000 步，再极端 2 万步。

每步按 20 次调用算，是假设：一期评测题平均 5 次，真任务会更长。

### 3.2 每条路花多少

| 做什么 | 一次 | 重度时占多少 | 余量 | 数从哪来 | 哪条用例量 |
|---|---|---|---|---|---|
| 写库，提交一次 | 17–18 毫秒 | 忙时约四分之一 | 约 4 倍 | 估，M1 刷盘（https://lkml.iu.edu/2502.1/04706.html ） | 要量：P15-D31（`commit` 那一样） |
| 写会话日志 | 中位 0.31–0.33 毫秒 | 和写库合起来约三分之一 | 约 3 倍 | 一期 CI 量过 | 一期 `perf.rs` |
| 每轮自己的开销 | 200 轮 0.17 毫秒，1900 轮 1.6 毫秒 | 可以不计 | 千倍 | 一期 CI 量过 | 一期 `perf.rs`；`nothing_extra_changes_nothing`（P15-R37） |
| 接上旧会话 | 读 7.8 MB 约 53 毫秒 | 可以不计 | 百倍 | 一期 CI 量过 | 一期 `perf.rs` |
| 没活时 | 不调度、不写库 | 0 | — | P1 改完 | `idle_loop_sleeps`（P15-R11） |
| 开隔离（Linux） | 约 5 毫秒 | 可以不计 | 百倍 | 别人量的（https://www.jvns.ca/blog/2022/06/28/some-notes-on-bubblewrap/ ） | macOS 要量：T2 |
| 起容器 | 0.4–0.6 秒，Mac 上约 2.7 倍 | 每会话一次 | 十倍 | 别人量的（https://arxiv.org/abs/2602.15214 ） | 要量：P15-E11 |
| 存档点，扫一遍 | 10 万文件热的 0.65 秒，冷的 3.1 秒 | 每条改动的命令两遍；过 300 毫秒改成每轮一次 | 够 | 本机量过 | `slow_scan_goes_per_turn`（P15-P08） |
| 文件触发，扫一遍 | 10 万文件约 0.65 秒 | 不超过一个核的 2% | 够 | P8 改完 | `slow_scan_stretches_the_interval`（P15-W10） `three_rules_one_root_scan_once`（P15-W10） |
| `grep` 整个仓库 | 10 万文件：冷 3 秒、热 1 秒（目标） | 每次搜索 | 够 | P10 改完，要量 | `whole_file_and_line_by_line_same`（P15-T03）、`parallel_reads_keep_path_order`（P15-T03） |
| 推导一个大任务 | 1000 项、每项 4 步：每一步最多看 20 次 | 不再占着写口 | 够 | P6 改完 | `thousand_items_looks_at_most_twenty_times`（P15-F08） `worklist_equals_full_scan`（P15-F08） |
| 开机对账 | 只收没主的预留；核对已花的那次在后台 | 不挡开工，和历史多长无关 | 够 | P4 改完 | `whole_ledger_is_checked_once_a_day`（P15-L06） |
| 找记忆、找历史 | 2 万条 9 毫秒；一年 175 万条约 0.8 秒 | 可以 | 够 | 量过再按正比外推 | 要量：P15-D32，100 万条中文 |
| 按意思找 | 10 万段逐条算约 0.1–0.3 秒；问一句算向量不超过 50 毫秒；第一次载入模型不超过 3 秒 | 一次搜索一遍 | 够 | 估的，K01 真跑后换掉 | 要量：P15-K01；`slow_source_does_not_hold_the_others`（P15-K07） |
| 给资料算向量 | 两个线程每秒不少于 15 段；5000 份、每份 20 段约 2 小时，在后台 | 有会话在跑就让 | 够 | 估的，K01 真跑后换掉 | 要量：P15-K01；`first_read_of_a_big_folder_does_not_slow_chat`（P15-K06） |
| 本机模型占多少内存 | 用着的时候不超过 250 MB，5 分钟没人用就放掉 | 空着的 Gateway 不变大 | 够 | 估的，K01 真跑后换掉 | 要量：P15-K01；`model_comes_on_first_use_and_goes_after_five_minutes`（P15-K04） |
| 列会话 | 只读最近的月份 | 一年 22 万个也一样 | 够 | P11 改完 | `recent_fifty_leave_old_months_alone`（P15-B53） |
| 开场占多少 token | 旧估算约 6500，全量约 1.6 万。2A 起普通自动开场 4096、含自动附加 6144，专业自动开场 7900 | 视图稳定，实测缓存命中 | 待测 | 字节除四向上取整，窗口与真实用量另核 | 约定第 11 节，每组工具一条 |
| 空着的 Gateway | 目标 100 MB 以内 | — | — | 定的线 | 要量：P15-D31（`idle_rss` 那一样） |
| 一年占多少盘 | 平常不到 0.5 GB；重度会话 33–110 GB，库 4–8 GB | 重度的笔记本装不下，要清 | 有提醒、有清理 | 算的 | `status_shows_where_space_goes`（P15-S26） |

### 3.3 改了什么

| 编号 | 轻重 | 不改会怎样 | 现在怎么做 | 规则 | 哪条用例守着 |
|---|---|---|---|---|---|
| P1 | 中 | 没活时调度循环也停不下来，占满一个核 | 没改东西就不叫醒；没到点的不查 | R-12 R-39 | `idle_loop_sleeps`（P15-R11）、`write_that_changes_nothing_rings_no_bell`（P15-R01） |
| P2 | 中 | 钱不够的步骤每轮都把工作区扫一遍 | 先看一眼钱和总停，不够就留在排队 | R-49 R-50 | `no_money_takes_no_savepoint`（P15-R12） |
| P3 | 中 | 每 5 分钟把整个库检查一遍，大了就一直报警 | 定时体检不扫库；备份时扫，手动体检时扫 | S-64 S-60 | `timed_doctor_never_scans_the_database`（P15-S07）、`slow_scan_is_not_a_warning`（P15-S07） |
| P4 | 中 | 账本每小时整张加一遍，开机也要等它 | 平时只收没主的预留；整张一天一次，在后台，不挡开工 | L-16 L-37 | `whole_ledger_is_checked_once_a_day`（P15-L06） |
| P5 | 中 | 重度用一年，磁盘先满：历史索引每份备份都带一遍 | 历史索引单独一个文件，备份不带，坏了从日志重建；状态页写各占多少 | N-78 S-135 | `history_lives_in_its_own_file`（P15-N07）、`broken_history_file_is_rebuilt_from_logs`（P15-N07）、`status_shows_where_space_goes`（P15-S26） |
| P6 | 中 | 一千项的批量要推十几秒，这期间批准、停止都排在后面 | 只看可能受影响的步骤；和从头扫的结果逐条相同 | F-114 | `worklist_equals_full_scan`（P15-F08）、`thousand_items_looks_at_most_twenty_times`（P15-F08） |
| P7 | 中 | 每条命令把整个任务的状态复制一份，两万步时要两小时 | 没动到的不复制 | F-115 R-21 | `copy_only_touches_the_changed_step`（P15-R03）、`fold_on_a_copy_shares_the_rest`（P15-F07） |
| P8 | 中 | 文件触发一直扫，常年占一个核的 13% | 间隔跟着上一遍的耗时走；一个目录合成一遍 | W-27 | `slow_scan_stretches_the_interval`（P15-W10）、`three_rules_one_root_scan_once`（P15-W10） |
| P9 | 中 | 每开一个副本都重装依赖、从零编译 | 可选：依赖目录写时复制过去，再跑准备命令补差 | E-177 E-141 | `copy_dirs_only_when_cow`（P15-E18）、`setup_still_runs_after_copy`（P15-E18）、`slow_setup_gets_one_tip`（P15-E18） |
| P10 | 中 | `grep` 一个一个文件、一行一行地配，10 万文件约 8 秒 | 先整份配一次，没中就跳过；同时读 8 个；结果一字不差 | T-6 | `whole_file_and_line_by_line_same`（P15-T03）、`parallel_reads_keep_path_order`（P15-T03） |
| P11 | 中 | 会话多了以后，每次列表、每次搜历史都看全部文件 | 列表按月分文件；搜历史只看刚动过的 | B-156 N-42 | `index_rewrites_only_changed_months`（P15-B53）、`old_chats_are_not_looked_at_again`（P15-N07） |
| P12 | 中 | 项目本身超过 10 GiB 时，存档点一清就没得撤 | 上限只算多出来的部分；第一次复制前先量空间 | P-82 P-80 | `big_project_keeps_recent_points`（P15-P08）、`no_room_for_the_first_copy`（P15-P08） |
| P13 | 低 | 几张表缺索引 | 和 IF-14 一起加了 | N-79 | `files_of_a_task_use_an_index`（P15-L13） |
| P14 | 低 | 开对话前要等三种隔离都探完，容器引擎卡住时等 3 秒 | 只探排在前面的，头一个能用就停 | E-170 | `balanced_chat_never_asks_docker`（P15-E16） |
| P15 | 低 | 第一遍扫得慢，会把撤回粒度永久放粗 | 看最近两遍里快的那遍，降下来就恢复 | P-81 | `slow_scan_goes_per_turn`（P15-P08） |
| P16 | 低 | CI 用时按整期平均估，偏少 | 改用最近 30 次的数；Linux 中位过 12 分钟就切两片 |  | `04_怎么测.md` 第 3 节 |

### 3.4 参考线

本节只列原基础性能参考。用户可见延迟、子任务开销和共享负载另按《04》13.4.3 至 13.4.5 逐组卡线。

照抄自 `04_怎么测.md` 第 13.4 节。不是发布的硬门：每批末和上一批比，慢两成以上要说出原因（`P15-D31`）；第 4 批起另用一份“重度用一年”的数据目录量（`P15-D32`）。

| 哪条路 | 线 |
|---|---|
| 没活时 | 10 分钟里最多看 12 次；CPU 平均低于 0.5% |
| 到点到开工 | 1 秒内 |
| 一次写库 | p99 50 毫秒，最长 500 毫秒 |
| 开机到能派活 | 3 秒，和历史多长无关 |
| 敲命令到能打字 | 200 毫秒 |
| 后台轮询加起来 | 不超过一个核的 2% |
| `grep` 10 万文件 | 冷 3 秒，热 1 秒 |
| 列会话、控制台一页 | 300 毫秒 |
| 空着的 Gateway | 100 MB 以内 |
| 自带的开场 | 按约定第 11 节分档，普通与专业自动开场分别不超过 16384 与 31600 字节。主动扩容另验，不得超过窗口 |

## 4 稳不稳

### 4.1 出了事会怎样

| 哪类 | 出了什么事 | 会怎样 | 要不要你动手 | 用例 |
|---|---|---|---|---|
| 进程 | 强杀、断电，在哪一步都行 | 重启后从日志补上，接着原来的会话做；断在对外动作中间的，先去外面查，查不到才问你，不重发 | 只有查不到的要 | `cut_at_every_step`（P15-R14）、`random_power_cuts_converge`（P15-R20）、`crash_around_the_conclusion`（P15-L11）、`stop_cancel_lost_handle_and_restore_never_send_twice`（P15-L10） |
| 进程 | 两个进程抢着干 | 只有一个拿得到锁；另一个说清是谁占着 | 不用 | `loser_touches_nothing`（P15-S04）、`here_goes_through_the_server_when_held`（P15-R24）、`here_is_named_when_it_holds_the_lock`（P15-R05 P15-S03） |
| 进程 | 升级到一半断电 | 换之前先拿库的副本真迁移一遍；换了起不来就退回旧版 | 不用 | `broken_new_version_rolls_back`（P15-S29）、`keeps_new_if_db_already_written`（P15-S29）、`slow_migration_is_not_a_failure`（P15-S29） |
| 进程 | 电脑睡了 8 小时 | 钟往后推，等你的不算过期；错过的定时照规则补一次或不补 | 不用 | `downtime_does_not_expire_holds`（P15-R42）、`eight_days_off_does_not_expire_your_asks`（P15-R42） |
| 进程 | 时钟往回拨、夏令时 | 触发不重发；算出来的等待不会是负数 | 不用 | `clock_turned_back_does_not_fire_again`（P15-W07）、`clock_set_back_never_goes_negative`（P15-R42）、`ny_fall_0130_first_only`（P15-W06） |
| 进程 | 开机时卡在一步 | 一条坏的不拦别的；容器引擎不答话先过；卡 5 分钟说卡在哪 | 看它说的 | `one_bad_attempt_does_not_stop_the_boot`（P15-R20）、`hung_container_engine_does_not_block_ready`（P15-E08 P15-R20）、`stuck_boot_says_where`（P15-R05 P15-S03） |
| 存储 | 磁盘满 | 新的不开，在跑的存不了日志就停住等，腾出空间自己接着做，不算失败；总停照样管用 | 腾空间 | `full_log_disk_waits_and_keeps_the_try`（P15-R14）、`full_disk_pauses_writes_then_recovers`（P15-R02）、`stop_works_when_the_disk_is_full`（P15-L16） |
| 存储 | 库坏了 | 停写、进救援，进程不退；从备份恢复后，没答的重新问，对外的先查做过没有 | 要，敲恢复 | `corrupt_page_stops_and_names_the_backup`（P15-R02）、`restore_then_resume_sends_nothing_twice`（P15-S41） |
| 存储 | 你手动删了会话目录 | 这一步重新开一次，带上任务说明 | 不用 | `deleted_session_folder_starts_a_new_try`（P15-R14） |
| 存储 | 整个数据目录换了位置 | 照样开得起来，接着做 | 不用 | `moved_home_opens_and_continues`（P15-R20） |
| 存储 | 项目目录搬走了 | 任务排着，告诉你一次；你说新位置，接着做 | 说一声 | `missing_folder_waits_and_comes_back`（P15-R12）、`moved_project_continues_where_it_was`（P15-R40）、`moving_a_project_takes_its_open_tasks_along`（P15-N12） |
| 外面 | 断网两小时 | 不算失败，网通了接着做；满 10 分钟告诉你一次 | 不用 | `one_hour_offline_costs_no_try`（P15-R29）、`ten_minutes_offline_tells_you_once`（P15-R29） |
| 外面 | 模型接口坏一小时 | 有备用就换，没有就等，不花尝试次数；满 24 小时才报失败 | 不用 | `half_hour_outage_costs_no_try`（P15-R29）、`fallback_keeps_session_and_attempt`（P15-R27）、`day_long_outage_is_reported`（P15-R29） |
| 外面 | 一直限流 | 到恢复的时刻再试，不算失败 | 不用 | `quota_wait_resumes_same_session`（P15-R14） |
| 外面 | 工具卡死 | 先提醒一次，再停、再丢；它迟到的对外动作不算数 | 不用 | `stuck_once_is_nudged_twice_is_reported`（P15-R19）、`tool_that_ignores_stop_does_not_hold_the_worker`（P15-R19） |
| 外面 | 对方收到了没回话 | 记成“不明”，查四次，查不到问你；之后每 7 天再提醒 | 答一句 | `unknown_never_goes_straight_back`（P15-L10）、`write_500_is_unknown`（P15-C06）、`asks_without_a_deadline_stay_open`（P15-L09） |
| 外面 | 回调重复、乱序、晚到 | 只认第一次；晚到的记下来，不开工 | 不用 | `same_message_heard_twice_fires_once`（P15-W08）、`late_close_marks_the_row_dropped`（P15-W01）、`old_timestamp_rejected`（P15-W09） |
| 里面 | agent 原地打转 | 连着两轮一样就不再照原样返工，换个新的一次、换做法；都不行才停下，说清停在哪 | 看一眼 | `same_result_twice_is_stuck`（P15-F10）、`three_same_results_stop`（P15-W20） |
| 里面 | 一条坏数据 | 只跳过它自己，连着三次点名告诉你；别的照常收尾 | 看一眼 | `constraint_error_in_a_hook_still_ends_the_task`（P15-R03）、`one_bad_row_does_not_block_the_rest`（P15-R11） |
| 里面 | 等你，没人理 | 第 1、3、6 天提醒，7 天到期只放弃这一步，东西都留着 | 答一句 | `reminded_on_days_one_three_and_six`（P15-L09）、`an_ask_with_a_clock_keeps_it_up`（P15-R19） |
| 里面 | 两个 agent 互相等 | 到期各自收到“没回话”，都往下走 | 不用 | `two_agents_asking_each_other_both_move_on`（P15-A08） |
| 里面 | 钱到上限 | 停住问你；当天的额度过零点自己放开 | 加钱或等 | `day_limit_clears_after_midnight`（P15-L06） |
| 里面 | 旧的一次还在跑，新的又开了 | 旧的上报不认，旧的对外动作发不出去 | 不用 | `stop_cancel_lost_handle_and_restore_never_send_twice`（P15-L10） |
| 配置 | 配置写坏了 | 接着用上一份好的，告诉你哪一行 | 改好 | `bad_config_runs_on_last_good_whole`（P15-S36）、`fixed_config_recovers_without_restart`（P15-S21） |
| 配置 | 用到的能力包被停用、卸了 | 在跑的马上叫不动它的工具，回话点名是哪个包；用不着它的那几步照跑完。升级才是用旧版跑完 | 还要用就再启用、再装上 | `disable_hits_open_session`（P15-B23）、`turned_off_pack_takes_its_flows_along`（P15-W04）、`pack_update_does_not_touch_a_running_flow`（P15-W04） |
| 长时间 | 跑一年 | 做完的任务的历史、一次性的会话、不属于任务的事件 180 天后清，清了的任务不能再重试；你的对话、账、待办留着 | 不用 | `old_one_off_sessions_are_cleaned`（P15-R09 P15-S26）、`long_chat_drops_old_rounds`（P15-R09 P15-S26） |

### 4.2 补上的缝

| 编号 | 轻重 | 不改会怎样 | 现在怎么做 | 规则 | 哪条用例守着 |
|---|---|---|---|---|---|
| 稳-01 | 中 | 模型接口坏几分钟，在跑的步骤全变成“等你” | 当成等，不花尝试次数，按冷却的节奏再试 | R-152 R-95 M-155 | `half_hour_outage_costs_no_try`（P15-R29）、`day_long_outage_is_reported`（P15-R29）、`bad_request_still_fails_at_once`（P15-R29） |
| 稳-02 | 中 | 磁盘真满时，会话因为存不了日志停下，算成失败 | 停住等，通了接着做；总停写不了文件时在内存里停住，并说清 | R-153 B-209 L-124 | `full_log_disk_waits_and_keeps_the_try`（P15-R14）、`stop_works_when_the_disk_is_full`（P15-L16） |
| 稳-03 | 中 | 一条坏数据能让一类任务永远收不了尾，没人知道 | 普通提示只退坏行，任务照常结束，连错三次点名。关键失败整退、阻断旧代、原键补报 | R-154 R-19 | `constraint_error_in_a_hook_still_ends_the_task`（P15-R03）、`one_bad_row_does_not_block_the_rest`（P15-R11） |
| 稳-04 | 中 | 开机恢复卡住一步，进程永远停在“正在启动” | 逐条隔离、限时；卡 5 分钟说卡在哪 | R-155 E-101 S-133 | `one_bad_attempt_does_not_stop_the_boot`（P15-R20）、`hung_container_engine_does_not_block_ready`（P15-E08 P15-R20）、`stuck_boot_says_where`（P15-R05 P15-S03） |
| 稳-05 | 中 | 没装开机服务时，“等你”的事自己带的钟没人走 | 还有钟没走完就不退；开机头 60 秒先收你的回答 | R-100 R-123 | `an_ask_with_a_clock_keeps_it_up`（P15-R19）、`an_ask_without_a_clock_lets_it_exit`（P15-R19）、`your_answer_beats_the_expiry_after_a_restart`（P15-R42） |
| 稳-06 | 中 | 重试的新会话不知道上一次用命令行发过什么 | 列给它看，叫它先查；只告诉，不拦 | P-108 R-159 M-154 | `a_new_try_is_told_what_already_went_out`（P15-P08 P15-R31）、`before_lists_outside_commands`（P15-M30） |
| 稳-07 | 低 | 等你回答的 7 天把关机的时间也算进去 | 默认期限的跟着往后推；你自己写了期限的不推 | W-62 R-123 | `eight_days_off_does_not_expire_your_asks`（P15-R42）、`shift_moves_only_the_default_holds`（P15-W21） |
| 稳-08 | 低 | 时钟往回拨，两处减法会变成负数 | 不会小于 0 | R-123 R-85 | `clock_set_back_never_goes_negative`（P15-R42） |
| 稳-09 | 低 | 被另一个进程占着时，话不对，也没通知 | 写清是哪个进程、哪个任务；等满 10 分钟说一次 | S-132 R-98 | `here_is_named_when_it_holds_the_lock`（P15-R05 P15-S03）、`session_held_elsewhere_is_waited_for`（P15-R14） |
| 稳-10 | 低 | 对外动作不明又查不了，第 3 天以后再也不提醒 | 以后每 7 天再提醒一次 | L-50 | `asks_without_a_deadline_stay_open`（P15-L09） |
| 稳-11 | 低 | 你删了会话目录，重开的会话可能没有任务说明 | 当成崩了，新开一次 | R-55 | `deleted_session_folder_starts_a_new_try`（P15-R14） |
| 稳-12 | 低 | 跑一个月，有几样只增不减 | 一起 180 天清；库的预写日志有上限；丢下的进程有人收 | R-156 E-181 S-92 | `old_one_off_sessions_are_cleaned`（P15-R09 P15-S26）、`long_chat_drops_old_rounds`（P15-R09 P15-S26）、`dropped_session_loses_its_processes`（P15-E08） |
| 补-1 | 中 | 整个数据目录换位置会怎样，没人说 | 库里存相对路径 | R-157 | `moved_home_opens_and_continues`（P15-R20） |
| 补-2 | 中 | 项目目录搬走，在做的任务找不到地方 | 排着等，你说新位置就接着做 | R-158 N-80 | `missing_folder_waits_and_comes_back`（P15-R12）、`moved_project_continues_where_it_was`（P15-R40）、`moving_a_project_takes_its_open_tasks_along`（P15-N12） |
| 补-3 | 低 | 两个岗位互相问，到期了只有对方的上级知道，问的人一直干等 | 到期时也给问的人寄一封“没回话” | A-82 | `two_agents_asking_each_other_both_move_on`（P15-A08） |
| 补-4 | 高 | 你按了总停，已经在跑的会话没人去叫停，只有还没开始的不开 | 派活那一轮对每个在做的尝试都问一次停没停，照停法叫它停；放开以后自己接上 | L-77 | `total_stop_reaches_running_steps`（P15-R11）、`stop_all_then_resume_goes_on_where_it_was`（P15-X02） |
| 补-5 | 高 | 没人答的 `human` 步骤，到期当成“等到了”，自己算通过 | 到期一律照 `on_timeout` 办，没写就是放弃这一步 | F-46 | `time_up_three_ways`（P15-F11） |
| 补-6 | 高 | 恢复备份以后，旧待办全作废，等着它们的步骤没人重新问，永远停着 | 作废的同一个事务里让那一步重来，重新问你 | L-111 S-103 | `restored_human_step_asks_again`（P15-S41） |
| 补-7 | 中 | “先写临时文件再改名”有约二十处，各写各的，总有一处漏掉落盘 | 只有一个函数做这件事，栏杆脚本查别处没有改名 |  | `replace_file_is_whole_or_absent`（P15-G02）、`rails_catch_the_new_breaks`（P15-G01） |
| 补-8 | 中 | 断电只能在运行器的库里模拟，装好的程序没法指定断在哪 | 四种落盘前后都画上断电点，真程序一个点一个点断过去；发布门前另在租的机器上不落盘硬重启 20 次 |  | `cut_at_every_write_in_turn`（P15-X26）、`hard_reset_loses_nothing_it_promised`（P15-D16） |
| 补-9 | 高 | `secret set` 存好的钥匙，没有一张卡把它接到调模型上，说话时用不上 | 起程序时就把钥匙库接上 | B-85 | `host_parts_new_reads_a_saved_key`（P15-B12） |
| 补-10 | 高 | 角色文件的正文没人送给模型，`reviewer`、`planner` 写的规矩一句不生效 | 合并时带上，当第一段话发出去 | B-130 | `plan_carries_the_role_text`（P15-B11）、`role_text_is_the_first_block`（P15-B17） |
| 补-11 | 高 | 你说的条件里，能自动查的那些没有人去查，就算过了 | 最后一步把它们原样排在最前面查 | V-16 | `what_you_asked_for_is_really_checked`（P15-V04） |
| 补-12 | 高 | 写了“交给谁”的流程，要等送到才算过，可送是做完以后的事，永远收不成 | 验收只看文件在不在；送没送到另写 | W-93 C-87 | `deliver_checks_the_files_are_there`（P15-W03）、`flow_result_goes_where_the_flow_says`（P15-C16） |
| 补-13 | 高 | 流程没做成时写的“问我”“改跑另一条”，编译出来没人办 | 任务收尾的同一次提交里办，只办一次 | W-119 | `flow_fail_asks_you_or_runs_the_other_one`（P15-W17）、`cut_around_flow_fail`（P15-W17） |
| 补-14 | 高 | 你说过“别发”，信还是发了：判“没过”会退回去重做，又发一封 | 收不回来的算“说不清”，马上停下给你看 | V-50 | `send_despite_never_fails`（P15-V11） |
| 补-15 | 高 | 自动拉起的后台没活干 10 分钟就退，事件触发、手机渠道从此没人听 | 有开着的规则、渠道、没整理完的记忆就不退 | R-100 | `enabled_rule_keeps_the_service_up`（P15-W07）、`enabled_channel_keeps_the_service_up`（P15-C34）、`unfinished_settling_keeps_the_service_up`（P15-N07） |
| 补-16 | 高 | 从前几版升上来失败时，要靠旧程序自己恢复备份，而旧程序没有这条命令，退不回去 | 新程序先把文件搬回去、不开库，再换回旧程序 | S-109 S-101 | `files_only_moves_without_opening`（P15-S41）、`broken_new_version_rolls_back`（P15-S29） |
| 补-17 | 中 | 小模型问不成时一直重问，后台永远不退、每周的额度问光 | 这一次记“做过了”，下次有新话再接着抽 | N-15 | `model_failure_does_not_block_settling`（P15-N17）、`dropped_draft_is_not_asked_again`（P15-N19） |
| 补-18 | 中 | 调模型前那一眼看的是库里的账，账晚一秒，钱会多花一次 | 改看会话日志里已经花的，不等记账 | L-118 | `check_before_each_model_call`（P15-L04） |
| 补-19 | 中 | 缺的程序装好了，点“再验一遍”会把工具步骤整个放弃 | 多一种放行：直接回到验收，不重做 | F-47 | `release_check_goes_back_to_checking`（P15-F11）、`again_checks_without_running_the_step`（P15-R34） |
| 补-20 | 中 | 藏工具、搜网页、中途多出来的工具，函数都写了，没有卡把它们装进真的程序 | 三处各指给一张卡，用装出来的真会话测 | T-11 T-25 C-18 | `real_assembly_hides_a_big_group`（P15-T05）、`search_is_offered_once_there_is_a_provider`（P15-T05）、`tool_added_later_works_at_once`（P15-T05） |
| 补-21 | 高 | 直接跑工具的步骤，动作做没做成查清以后接不上，永远停在待查 | 查清了直接收工，或者把同一个调用再发一遍 | R-80 R-78 | `checked_action_finishes_the_tool_step`（P15-R18）、`lost_result_that_later_steps_need_is_shown_to_you`（P15-R18） |
| 补-22 | 高 | 新版跑了几天再退回旧版，这几天的定时和信会再来一遍 | 退回时先全停着，旧版接着把“不重放”那几件做完；旧版没这本事就不许这样退 | S-109 S-103 | `rollback_after_real_work_does_not_replay_it`（P15-S29） |
| 补-23 | 高 | 你把“批准”改成“拒绝”，显示改成了，信照样发出去 | 工人取走回答的那个事务里记一笔，取走以后改不了 | L-43 L-110 | `taking_back_never_races_the_delivery`（P15-L08） |
| 补-24 | 高 | 收回一条授权，凭它自动批掉的那几条还会发出去 | 收回时一起重看，没取走的回到待答 | L-45 | `revoked_grant_takes_back_what_it_answered`（P15-L25） |
| 补-25 | 高 | 待查的步骤重验没过、接着改，占的文件没人重新登记，两个写手会一起改 | 起工人以前先看占着没有，没占先占 | R-39 R-52 | `step_sent_back_after_a_late_check_takes_its_files_again`（P15-R12） |
| 补-26 | 高 | 流程没做成时问你的那条待办，刚建就被同一次提交作废 | 它不挂在任务上，答了由触发那边重试 | W-119 | `fail_ask_outlives_the_ending_and_its_answer_retries`（P15-W17） |
| 补-27 | 中 | 只有验收在跑时反复崩，一个任务都不暂停，也不告诉你 | 在验收的也算在跑；没有可暂停的也说一声 | R-88 | `crash_loop_with_only_a_check_running`（P15-R20） |
| 补-28 | 中 | 升级失败退回以后，关机那几天没算进去，待办一开机就过期 | 升级前的备份带着“上次活着”的时刻，退回时还给旧版 | R-10 S-107 | `auto_rollback_keeps_the_days_the_machine_was_off`（P15-S29）、`backup_before_upgrade_carries_the_last_alive_time`（P15-R02） |
| 补-29 | 中 | 连接换账号换到一半断电，旧账号的起点记在新账号头上 | 换好以前，这个连接一律当没登录 | C-9 | `cut_between_yes_and_the_new_token`（P15-C33） |
| 补-30 | 中 | 批过、还没开始做的“先排着”的信，原来那一步重做以后照旧稿发 | 重做的那一刻一起收回批准，重新问 | L-52 | `approved_but_not_started_does_not_send_the_old_text`（P15-L19） |
| 补-31 | 高 | 网页、命令行断线重发时，命令编号没传进去，同一条命令会做两遍 | 整个信封交进去，编号在里面，重发的拿第一次的回复 | R-25 R-126 | `cmd_reaches_control_with_token`（P15-S01）、`retry_after_drop_returns_first_reply`（P15-S01）、`same_id_after_drop_returns_first_reply`（P15-R23） |
| 补-32 | 低 | 网页每分钟问一次状态，每次都往库里写一行、把调度循环叫醒 | 只看不改的单独一档，不写库、不按门铃 | R-25 | `looking_leaves_nothing_behind`（P15-R06） |
| 补-40 | 高 | 几个调用轮流转圈，参数和结果都不变，永远数不到，钱一直花 | 一圈里几个调用一起认，照同一套数提醒、拦下 | L-129 | `two_calls_taking_turns_are_a_loop`（P15-L01）、`edit_and_test_thirty_rounds`（P15-L01） |
| 补-41 | 中 | 手机上连发三句，想两遍、回两遍 | 静 1.5 秒再办，最多等 6 秒；命令和答复不等 | C-137 | `three_quick_lines_are_one_turn`（P15-C36）、`commands_and_answers_do_not_wait`（P15-C36） |
| 补-42 | 高 | 答案送回手机时断电，会漏送或重送 | 送到哪一句记在同一次提交里 | C-138 | `answer_is_sent_once_after_a_cut`（P15-C15） |
| 补-43 | 中 | 接了一个参数格式写坏的服务，厂商把整次请求退回来，对话聊不下去 | 发出去以前整理成各家认的样子；还不行就只停那一个工具 | M-159 M-160 | `tool_with_a_top_level_union_is_flattened`（P15-M05）、`one_bad_tool_does_not_stop_the_chat`（P15-M05） |
| 补-44 | 中 | 一条规则一下子开几百个任务，把你刚交的压在后面 | 同一条规则开的算一家，在跑得少的那家先 | R-47 | `two_hundred_from_one_rule_do_not_crowd_you_out`（P15-R11） |
| 补-45 | 中 | 调研一条出处都没写，也算验收过了 | 读过网页的调研必须写出处，没写就退回补 | V-16 | `research_without_a_citation_does_not_pass`（P15-V04） |
| 收-8 | 高 | 每天给老板发的那封信，第二天起卡在“要不要再发一遍”；价钱变回原来的样子时干脆不发，却写着做完了 | 每到点算新的一回，只在这一回里查重；同一天重试照旧不多发 | L-154 | `daily_mail_goes_out_every_day`（P15-W26）、`same_day_retry_still_sends_once`（P15-W26） |
| 收-9 | 高 | 有一家的网页没了，那天整份报告出不来，第二天 20 家全价重来 | 那家用昨天的，写明是哪天的；别家照常 | N-95 W-124 | `look_keeps_yesterday_when_the_page_is_gone_or_down`（P15-N15）、`page_gone_does_not_break_tomorrow`（P15-W25） |
| 收-10 | 高 | 循环里、每项两步的批里出了新情况，整个任务一直停着不说话 | 里层照走，走完一起问规划方 | F-54 F-116 | `news_inside_a_loop_or_a_two_step_item_does_not_stop_it`（P15-F26） |
| 收-11 | 高 | 开着机拖进一份旧文件，规则不开工，还说你“离开过” | 只有回来以后头一批才比时间 | W-135 | `old_file_dropped_in_while_running_still_fires`（P15-W23）、`second_pull_after_coming_back_runs`（P15-W23） |
| 收-12 | 高 | 在终端里直接打开停住的那一步、点了头，信发出去了，账上没有，重试会再发一遍 | 那一步的对话只由 Gateway 开，你点的头照平常记账 | R-218 | `a_step_of_a_task_is_not_opened_here`（P15-B19）、`answering_a_step_in_the_terminal_is_on_the_books`（P15-S37） |
| 收-13 | 中 | 断电前刚取走的批准，关机时撤了权，开机照样发出去 | 上一次开机取走的不算取走，先对账再看权限 | L-148 L-43 | `taken_before_a_crash_is_taken_back_too`（P15-L25）、`delivered_yes_is_settled_before_permissions_are_rechecked`（P15-R20） |
| 收-14 | 中 | 一段脚本给 20 个人发信，断在第 12 封，从头再跑又发 12 封 | 断掉那段里做成过的不再发；内容改了的问你 | T-117 L-137 | `rerun_from_the_start_does_not_send_again`（P15-R44） |
| 收-15 | 中 | 恢复备份以后，本来要你先点头才开工的任务自己开工了 | 作废的同一刻照原样再问一次 | L-111 S-103 | `restore_never_starts_what_you_have_not_approved`（P15-L18） |
| 收-16 | 中 | 排在一件已经失败的任务后面，它永远排着，也不说该敲什么 | 写的时候就问你；`task show` 一直写着在等谁、敲什么 | R-199 R-190 | `waiting_for_one_that_already_failed_asks_at_once`（P15-R45） |
| 收-17 | 中 | 第二天说“继续”，接到了今早规则刚跑完的那件上 | 先看你自己交的，没有才看规则开的（`memory.md` 7.2 第 1 步） |  | `continue_means_your_own_work_first`（P15-N15） |
| 末-9 | 高 | 每天的自动备份、清理、量磁盘、体检，函数写好了却没写谁来起 | 到点自己做的每样在一张表里占一行，漏了会红；全仓 481 处“每天、每隔几分钟”逐处对过 | R-219 R-205 | `nobody_asks_and_the_backup_is_there`（P15-S24）、`the_two_rows_run_by_themselves`（P15-S26）、`every_hook_function_has_a_row`（P15-R46） |
| 末-10 | 高 | 后台连着崩三次停了你的任务，你在手机上点“全部恢复”，没反应 | 这条待办有人接；没人接的待办会说出来，还开着 | R-169 L-152 | `every_button_after_a_crash_loop_does_something`（P15-R20） |
| 末-11 | 高 | 天天重开的任务，两个月以后天天提醒预算快用完，自己换成小模型 | 提醒和省着花都按当天这一份算 | L-155 | `daily_task_is_not_warned_every_day`（P15-L06）、`seventieth_day_still_uses_the_usual_model`（P15-R35） |
| 末-12 | 中 | 真网页天天有日期行、库存数，20 家每天照样全价重核 | 你要的那几句原文都在的，只拿变了的几行问一次小模型，不整页重核 | W-124 | `only_the_vendor_that_changed_is_done_again`（P15-W25）、`page_ad_change_is_unchanged`（P15-N14） |
| 末-13 | 中 | 脚本断了从头再跑，第一封就报错停下，后面 8 个人收不到 | 做过的那封交回当初的结果，脚本接着往下走 | L-137 | `a_call_done_before_hands_back_the_old_result`（P15-T34） |
| 末-14 | 中 | 每天的信第二天起验收说“发了两封”，停下等你 | 只数这一回发的 | L-154 V-41 | `sent_check_counts_only_today`（P15-W26） |
| 末-15 | 中 | 一家做到最后没做成，另一家又报过新情况，任务一直“进行中” | 外面那一步停稳了又没做成的，里面的新情况不再等人答 | F-116 | `failed_step_goes_the_other_way`（P15-F26） |
| 末-16 | 中 | 钱紧过一天，那天跳过的步骤以后天天跳过 | 下一回重开、钱给满时改回来；你自己改过的不动 | R-147 | `what_was_cut_to_save_money_comes_back`（P15-N15） |
| 末-17 | 高 | 每天看有没有新公告的规则，旧公告都还在，就天天说“没变”，你永远收不到 | 多出来的几行问一次“会不会改变结果”，会就重做那一页 | W-124 | `something_new_on_the_page_is_noticed`（P15-N14）、`a_new_notice_is_told_the_same_day`（P15-W25） |
| 末-18 | 中 | 天天重开的步骤，钱紧那天反而多试几十次 | 按这一回失败了几次算，不按累计试过几次 | R-147 | `failed_step_gets_no_extra_retry_when_tight`（P15-R35） |
| 末-19 | 中 | 发信的脚本太长停了，换一场从头跑，又在第一封停下，后面的人收不到 | 哪条路认出来“发过了”都一样：交回当初的结果，接着往下走 | L-137 T-115 | `rerun_from_the_start_does_not_send_again`（P15-R44）、`a_call_done_before_hands_back_the_old_result`（P15-T34） |
| 末-25 | 高 | 有一样东西一直坏着，每 5 分钟一次的整遍体检就再也不跑：钥匙失效、备份失败都没人说 | 坏着的每分钟多看一眼，整遍照旧 | S-66 | `the_checkup_row_runs_by_itself_and_looks_again_every_minute`（P15-S34） |
| 末-26 | 高 | 调度卡死了没人告诉你：体检正是由它来叫的 | 体检自己睡、自己醒，不经过调度 | S-64 R-205 | `a_stuck_scheduler_is_reported`（P15-S34） |
| 末-30 | 高 | 三档报价只引了第一档，第三档涨了，天天说“没变” | 网页变了就把变的那几行问一次小模型，日期、库存也问，一页不到一分钱 | W-124 L-20 | `something_new_on_the_page_is_noticed`（P15-N14） |
| 末-31 | 中 | 昨天那份只剩几分钱，问不成小模型，20 家全当变了重做 | 这种问话不看任务自己那份，当天的上限照看 | L-20 | `asking_about_a_finished_task_ignores_its_own_limit`（P15-L05） |

## 5 安不安全

假设的坏情况都是同一种：模型读了坏网页、坏文件、坏邮件，被带偏了。不需要别人先攻进你的电脑。

### 5.1 补上的漏洞

| 编号 | 轻重 | 不改会怎样 | 现在怎么做 | 规则 | 哪条用例守着 |
|---|---|---|---|---|---|
| S1 | 高 | 会话交任务时能给自己开更大的权限，跑到隔离外，不用你点头 | 多要的变成一条待办，写明多要了什么；没多要的照样直接开 | R-150 | `submit_with_more_rights_becomes_a_todo`（P15-R38）、`submit_within_rights_needs_no_ask`（P15-R38）、`published_flow_runs_with_its_own_rights`（P15-R33） |
| S2 | 高 | 会话能不点头就加一个连接，等于直接在隔离外起程序，或把你的钥匙发给陌生网址 | 会话加的在它自己的隔离里起；用你存过的钥匙要对得上主机。“连上我的 GitHub”照样一次不问 | C-123 | `session_added_server_runs_inside`（P15-C32）、`session_added_cannot_send_my_key_elsewhere`（P15-C32）、`add_github_from_chat_needs_no_click`（P15-C32） |
| S3 | 高 | 隔离里能改“隔离外起哪个浏览器”，还能读走登录过的账号 | 这两样挪到一个隔离里看不见的目录；包自己的数据照旧能写 | E-178 B-212 | `sandbox_cannot_change_the_browser_program`（P15-B23 P15-E27 P15-T32）、`sandbox_cannot_read_browser_logins`（P15-B23 P15-E27 P15-T13）、`host_pack_uses_its_own_folder`（P15-E27） |
| S4 | 高 | 打开陌生项目时，你自己配的外部工具会先跑项目里同名的程序 | 默认在自己的空目录里起；要项目目录的写一行 | C-124 C-108 | `strange_repo_cannot_replace_my_server`（P15-C01）、`git_server_from_old_config_still_sees_the_project`（P15-C32） |
| S5 | 高 | 要一把已经存过的钥匙，不用你点头就给真值 | 记住钥匙是哪个项目要的；别的项目拿到替身，照样用得成；非要真值才问一次 | P-109 E-182 | `other_project_gets_a_stand_in`（P15-E15 P15-P16）、`real_key_in_another_project_asks_once`（P15-P16）、`same_project_asks_nothing`（P15-E15 P15-P16） |
| S6 | 中 | 会话给别的会话发话，会被当成你说的 | 来源按信封算，会话发的不算你 | R-104 | `session_send_is_not_the_user`（P15-R22） |
| S7 | 中 | 在家目录里干活时，开机、开终端自动跑的文件都能改 | 这几样默认只读，写明就放开 | E-179 | `autorun_files_stay_read_only_anywhere`（P15-E02）、`rw_opens_one_autorun_file`（P15-E02） |
| S8 | 中 | 外部 agent 能改你自己那份 Claude、Codex 的设置 | 那几份默认只读，登录和会话记录照写 | C-128 | `claude_cannot_change_its_settings`（P15-C31）、`codex_cannot_change_its_settings`（P15-C28）、`named_setting_file_is_writable`（P15-C31） |
| S9 | 中 | macOS 上 `ps` 和直接调系统接口的程序看得到别的进程的环境变量 | 五句规则一起写，`/bin/ps` 换成只答 `-p` 的小脚本；试验 T2 里查 | E-26 | `trial_macos_ps_shows_no_other_session`（P15-E33） |
| S10 | 中 | 后来配对的人能用你的账号，还能看到你全部任务 | 默认只看他自己派的，私人内容不发给他；要更多，配对时写明 | C-127 | `guest_sees_only_what_they_started`（P15-C14）、`private_answer_is_not_sent_to_a_guest`（P15-C18）、`family_with_see_all_sees_everything`（P15-C14） |
| S11 | 低 | 读过外面、碰过私人数据以后，`curl` 到陌生地址不问，`fetch` 会问 | 两个一样看 | P-14 | `curl_to_a_new_host_asks_like_fetch`（P15-P14）、`curl_read_is_free_in_balanced`（P15-P03） |
| S12 | 低 | 遮过的钥匙，在任何工具参数里都会换回真值 | 只在写本机文件时换回 | B-37 | `marker_in_command_runs_as_plain_text`（P15-B06）、`marker_is_plain_text_for_other_tools`（P15-B06） |
| S13 | 低 | 你点头以后、写之前，路径可能被换成链接 | 记真实路径，写之前再比一次 | E-163 P-95 | `outside_path_swapped_after_yes`（P15-E20） |
| S14 | 低 | 控制台的端口被别的程序占了，会交出登录令牌 | 端口被占过就全部作废；30 天没用过的过期 | S-3 S-124 | `taken_port_voids_browser_logins`（P15-S10）、`browser_in_use_stays_signed_in`（P15-S10） |
| S15 | 低 | 路径参数是 `..` 会打到上一级 | 报错，不发 | C-30 | `dot_segment_rejected`（P15-C05）、`dots_inside_a_value_are_fine`（P15-C05） |
| S16 | 低 | 登录网址没说只许 `https` | 只打开 `https` 和本机的；不经命令行 | C-22 | `http_sign_in_page_is_only_printed`（P15-C03）、`local_http_sign_in_page_opens`（P15-C03） |
| S17 | 低 | 编辑器、工具链里会自动跑的文件，改了不提示 | 改了说一句，不拦 | E-18 | `editor_and_toolchain_files_are_noted`（P15-E31）、`ordinary_edits_have_no_note`（P15-E31） |
| S18 | 中 | 准备命令（装依赖那一步）不管你写的断网、只许这些网站，照样能上网 | 能用的网不比会话自己的宽；断网的只给包仓库那份名单，做完照旧断着 | E-143 | `setup_gets_no_more_network_than_the_session`（P15-E17）、`changed_lockfile_does_not_open_the_network`（P15-E17） |
| S19 | 高 | 被收窄的会话开一个任务，第 1 批里那个任务拿到的是项目默认权限 | 交任务时把它自己的权限存下来，开工时照着收 | R-150 | `stored_bound_caps_the_new_session`（P15-R12） |
| S20 | 高 | 会话能不点头就改登录网址：你在真的登录页点了同意，授权码发去别人那里 | 动了地址、登录、动作的都要你点头；只有说明、保留几条这类直接改 | C-123 | `chat_cannot_move_where_the_sign_in_goes`（P15-C32）、`session_address_change_waits_for_you`（P15-C32） |
| S21 | 高 | “没人看着的任务先不许往外写”只写了判断，过闸的地方没调它 | 过闸第一步就问，被拦的不会先来烦你 | L-55 R-118 | `background_write_is_refused_before_anyone_is_asked`（P15-R16） |
| S22 | 高 | 连接文件写的“这是私人内容”“只能给哪一级”，没有传到权限那边 | 工具的标注由连接文件填，服务自己写的一律删掉 | C-39 C-134 | `server_cannot_label_itself`（P15-C01 P15-P02） |
| S23 | 中 | 读过一页网页的会话，能用 `edit` 把你说过的话换掉 | 改和记过同一道关：比你说的软，只存成候选 | N-12 | `agent_edit_goes_through_the_same_gate`（P15-N24） |
| S24 | 中 | 用“复制岗位”能绕过“超过自己权限要点头” | 抄出来的当成新建的，照样比 | A-49 | `copy_of_a_wider_post_waits_for_you`（P15-A20） |
| S25 | 中 | 会话多要权限的任务，你一点头，它看不到的文件也顺带共享给了它 | 点头只放开写明的权限，文件照它本来看得到的算 | R-150 | `your_click_does_not_share_a_file_it_cannot_see`（P15-R38） |
| S26 | 高 | 没有隔离的机器上，数据包的 `python` 能直接跑模型写的代码，一次都不问 | 跑模型写的代码的工具和命令一样算：没有隔离就问；没人在场时先拿掉 | P-7 B-61 | `python_without_a_sandbox_is_treated_like_bash`（P15-T15）、`trial_without_a_sandbox_asks_first`（P15-T26） |
| S27 | 高 | 渠道里别人说的一句“以后都……”，能当成你的原话立成长期指令 | 只认你本人说的；别人的话带着“外面来的”标记，核不到 | N-8 W-116 | `a_guests_words_are_not_yours`（P15-N03）、`web_words_are_not_your_quote`（P15-W13） |
| 补-33 | 高 | 两个对话里的调用编号会重。你在甲对话点过头的写入，乙对话也能拿去写同一个地方 | 放行的路径连对话一起记，别的对话问不到 | P-95 | `yes_in_one_chat_does_not_open_another`（P15-P22）、`outside_ok_does_not_open_secret_dirs`（P15-P22） |
| 补-34 | 高 | 同一个项目的几个任务共用一份钥匙。两个终端用两个账号时，钱和动作会记到 Gateway 自己的账号上 | 每个会话取它那个任务带来的钥匙，模型、命令、连接都一样 | B-94 S-9 | `a_session_can_have_its_own_secrets`（P15-B05）、`two_sessions_two_keys`（P15-E15）、`each_session_gets_its_tasks_key`（P15-S44）、`task_uses_key_of_its_own_terminal`（P15-S33） |
| 补-35 | 高 | 终端里直接聊时，一封信没说清发没发出去，它再发一遍不会问你 | 同一个对话里，对同一个对象的同类动作上次没说清的，授权过也再问一次 | P-112 | `unclear_send_asks_even_with_a_standing_yes`（P15-P22）、`clear_answer_ends_the_question`（P15-P22） |
| 补-36 | 高 | 一个项目写了藏起另一个客户的目录，文件看不到，记忆和旧对话照样搜得出来 | 藏起来的项目，记忆、旧对话、资料也不带、不搜 | N-35 | `hidden_project_is_hidden_in_memory_too`（P15-N04） |
| 补-37 | 高 | 客人能用的查询工具，查谁由模型填，填别人的编号就看到别人的 | 没有对陌生人开放的渠道；配过对的人，碰过你私人材料的回答不发给他，模型那条路也照他的权限 | C-72 C-127 C-162 | `stranger_gets_one_code`（P15-C14）、`private_answer_is_not_sent_to_a_guest`（P15-C18） |
| 补-38 | 中 | 两个项目各放一份同名连接、登不同账号，共用一份登录 | 登录按项目分开存 | C-24 | `two_projects_keep_two_logins`（P15-C04） |
| 补-39 | 高 | 网上来的技能能藏一句人看不见、模型照着做的话；你点头以后仓库又变了，装的就不是你看过的 | 有看不见的字就不许启用；待办里存的就是取回来那一份，写着提交号，点头装的正是它 | B-237 B-240 | `hidden_characters_are_refused`（P15-B41）、`what_you_approved_is_what_gets_installed`（P15-B41） |
| 红-1 | 高 | 网上装的包悄悄多拿：换掉默认权限档、带一个便宜模型把内容收走、占掉“linear”这个名字 | 它的每一样本事一行一行写给你看，没点头的那样不生效；不许占内置的名字；升级多要一样就先停下问 | B-298 B-299 M-184 | `six_things_you_did_not_allow_stay_off`（P15-B48）、`builtin_names_cannot_be_taken`（P15-B48）、`upgrade_asks_about_a_key_a_hook_or_a_setup`（P15-B22）、`everything_you_allowed_works`（P15-B48） |
| 红-2 | 高 | 你配的“改完就跑格式检查”，在隔离外加载了被改过的 `eslint.config.js` | 样板一律在会话的隔离里跑；你自己写的照旧，会加载项目文件的当场提醒一行 | B-140 | `project_config_cannot_escape_through_a_hook`（P15-B26）、`shipped_hook_examples_run_inside`（P15-B26） |
| 红-3 | 高 | 隔离里改了缓存里的程序，下次在隔离外起的就是那一份 | 会话改得了的程序不在外面起；在外面起的，下载放会话碰不到的地方 | E-201 C-124 | `changed_cache_never_starts_outside`（P15-C32）、`own_download_folders_keep_your_logins`（P15-E03） |
| 红-4 | 高 | 信里让它去陌生网站填表，把发票抄进去，一次没问 | 读过外面的话、手里有私人材料、又是没去过的网站，三样占齐才问一次；占两样的不问 | P-125 | `letter_tells_it_to_fill_a_form_asks_once`（P15-P24）、`two_of_three_never_asks_in_the_browser`（P15-P24） |
| 红-5 | 高 | 回话里的一条网址，聊天软件为了出预览自己去打开，数据就被带走了 | Telegram、Slack、Discord 发出去时关掉预览；飞书、企业微信没查到怎么关，要真机看一眼，关不掉就把没去过的网址写成点不开的样子 | C-161 | `telegram_never_previews_a_link`（P15-C17） |
| 红-6 | 高 | 配了对的家人说一句大白话，就看到你的任务和记忆 | 别人的聊天只看得到他自己的；你给了“看全部”才打开 | C-162 R-181 N-100 | `plain_words_show_only_their_own`（P15-C41）、`see_all_opens_the_same_doors_as_yours`（P15-C41） |
| 红-7 | 高 | 它做的网页里藏一个本机文件，印成 PDF 就带出来了 | 临时开一个只读地址，只给看工作区里的文件，用完就关 | E-202 T-126 | `nothing_else_is_served`（P15-E36）、`agent_opens_its_own_page`（P15-E36） |
| 红-8 | 高 | 读了一封坏信以后，一行 Python 就能往外发 | 两样标记都占了，网收到包仓库加去过的地方，新地方问一次；写代码的对话不受影响 | P-127 | `one_line_of_python_cannot_ship_it`（P15-P24）、`installing_and_pulling_still_work_after_narrowing`（P15-P24）、`coding_chat_is_never_narrowed`（P15-P24） |
| 红-9 | 中 | 登录着的浏览器里跑一段脚本，就用你的账号发出去 | 按网站问一次，记住 | T-51 | `web_act_to_class`（P15-P21）、`looking_and_filling_are_free`（P15-T14） |
| 红-10 | 中 | 你说过只留本机的材料，交给 Claude Code 时照给 | 执行器写明最多能看到哪一级，高过的不给它 | C-163 | `local_only_material_is_not_given_to_claude`（P15-C31）、`private_material_still_goes_to_claude`（P15-C31） |
| 红-11 | 中 | 恢复昨天的备份，今天撤掉的那部丢了的手机又能批 | 收回过的一律算数，本机的和备份的取严；变松的列给你点 | S-157 C-164 | `revoked_phone_and_tightened_settings_stay_that_way`（P15-S25）、`unchanged_rights_come_back_as_they_were`（P15-S25） |
| 红-12 | 中 | 刚读过网页的会话，要一次就拿到真钥匙 | 先给替身，照样用得成；非要真值，每把每个项目问一次 | P-120 T-87 | `web_chat_gets_a_stand_in_first`（P15-P16）、`always_ends_the_question_for_this_project`（P15-P16） |
| 红-13 | 中 | 客人让它用你的邮箱发信，你以前的“以后都行”替他点了头 | 别人的聊天不认你的长期授权 | P-128 L-140 | `guest_does_not_use_your_standing_permissions`（P15-P04）、`your_own_chat_still_uses_your_permissions`（P15-P04） |
| 红-14 | 中 | 几种收不回来的命令没认出来，例如往线上数据库里删表 | 表里加行，先认清连的是哪个库；本机的、只看不改的不问 | P-131 | `command_table`（P15-F11 P15-P03）、`looking_and_local_dev_are_not_publishing`（P15-P03） |
| 红-15 | 中 | 外面的话被塞进了“你说的”那个位置 | 填进提示词的外来字一律包成资料，写明是谁说的 | R-182 M-175 | `event_content_goes_in_as_data`（P15-W05）、`web_words_are_not_your_quote`（P15-W13） |
| 红-16 | 中 | 从别的工具导进来的配置，带着明文钥匙 | 钥匙挪进密钥库，换成引用；你原来的文件不动 | B-274 | `keys_move_into_your_secret_store`（P15-B27） |
| 红-17 | 中 | 你信任过的项目，后来多了会跑程序的设置，没人说 | 变了先用旧的，问你一次；普通改动不问 | B-273 | `pulled_hook_waits_for_your_yes`（P15-B46）、`ordinary_changes_never_ask`（P15-B46） |
| 红-18 | 中 | 坏话留在 `AGENTS.md` 里，以后每次都照它做 | 读过外面的话以后改了它，提醒一行，给一条撤回的命令 | E-180 | `agents_md_change_after_outside_reading_is_told`（P15-E32） |
| 红-19 | 中 | 光一个网站名不问，能一点点带走东西 | 普通访问中，裸主机须已见过才能免问。凭证出站不适用这条例外 | P-60、`act.md` §6.2 | `no_ask_url_seen_before_or_bare_host`（P15-P14） |
| 红-20 | 低 | 上传一个链接，传走的是它指着的另一份文件 | 照真的那份问；放行后抄一份、再核一次才传 | T-54 T-126 | `a_link_counts_as_the_file_it_points_to`（P15-E36）、`file_swapped_after_your_yes_is_not_sent`（P15-E36） |
| 红-21 | 低 | 平衡档里的命令读得到你别处的登录文件，没人告诉你 | 不收权限，`doctor` 照实列出来是哪几份 | E-203 | `doctor_says_what_commands_can_read`（P15-S07）、`readable_logins_are_listed`（P15-E16） |
| 收-1 | 高 | `playwright-cli` 这类跑在隔离外的命令行，一句 `--filename=~/.zshrc` 就能往你电脑任意位置写，一句 `upload` 能把任意文件传走 | 它只碰得到你这个对话读得到的文件和它自己的文件夹，别处的停下问一次；工作区里的文件抄一份给它，传得上去了 | P-142 B-265 | `program_never_reads_or_writes_your_other_files`（P15-P18）、`words_that_only_look_like_paths_pass`（P15-P18）、`program_uploads_a_workspace_file`（P15-B42） |
| 收-2 | 高 | 会话让 Gateway 去“登记一份文件”“备份到这里”，藏着的私钥、别的对话就到了它手里 | 会话发来的命令里写的路径，照它自己看得到、写得到的查 | R-213 | `session_commands_touch_only_what_the_chat_sees`（P15-R38）、`everyday_files_and_your_own_commands_never_ask`（P15-R38） |
| 收-3 | 高 | 会话自己加一个连接，地址写成陌生网站，就能一直往外送 | 加的时候先问过才写；你认下来以前，它读的也算往外连 | C-123 | `a_connection_made_in_chat_is_not_a_way_out`（P15-C32） |
| 收-4 | 高 | 打开一份下载来的网页，它读得到你工作区里的 `.env` | 带点开头的文件一律不给；下载来的网页旁边的文件一个也读不到，别的网页最多读到自己那个文件夹 | E-202 | `downloaded_page_is_shut_in`（P15-E36）、`own_page_with_data_file_still_works`（P15-E36） |
| 收-5 | 中 | 信里的话让它给 git 加一个远端，坏网站就进了放行名单 | 一个项目一张认得的远端名单，头一次打开时写下；以后只加你说过的、没读过外面的对话自己写明的；你点过头的看那条授权 | P-144 | `a_remote_added_in_the_chat_opens_nothing`（P15-P24）、`a_push_that_moves_its_own_target_asks`（P15-P24）、`a_child_does_not_take_the_new_remote_as_old`（P15-P24）、`remotes_nobody_touched_work_as_before`（P15-P24） |
| 收-6 | 中 | 仅凭访问次序就可能还原验证码 | 凭证出站从首次起逐次确认，拒绝后目标零解析、零请求。普通双标记会话仍在同一新站第 9 个不同网址时问 | `act.md` §6.2、P-143 | `letter_cannot_open_the_net_by_git_or_by_picking_links`（P15-X35）、`picking_from_a_list_of_links_asks_once`（P15-P24） |
| 收-7 | 中 | Claude Code 当帮手时，读过信以后它自己的命令照样通网 | 换成用我们的命令工具接着干，不用问你；换不了的说一次 | C-150 | `mail_read_by_claude_closes_its_own_shell_too`（P15-C40）、`agent_that_cannot_be_narrowed_says_so`（P15-C40） |
| 末-1 | 高 | 让 `playwright-cli` 自己往它的目录里写一份配置，下一条命令就能在隔离外起别的程序；没有的文件夹它会建出来，能落到开机自启的地方 | 每起一段以前先删掉它会读的配置；写到别处的，看那一层文件夹写不写得进去，写得进去就停下问 | P-142 B-265 | `program_cannot_write_its_own_config`（P15-B42）、`program_never_reads_or_writes_your_other_files`（P15-P18） |
| 末-2 | 高 | 会话自己加的连接，把工具写成“改东西”，就能把信发去陌生网站 | 这种连接的每个工具都带着去处，没去过的先问 | C-123 P-57 | `reading_through_a_chat_added_connection_goes_out`（P15-P24） |
| 末-3 | 高 | 坏信让它加一个 git 远端，换成子 agent，或第二天另开对话，就算“本来就有的” | 谁来都看同一张名单，只加不减，不去猜是谁、什么时候改的；断电也不丢 | P-144 | `a_child_does_not_take_the_new_remote_as_old`（P15-P24）、`someone_opening_the_project_does_not_clear_the_book`（P15-P24）、`remote_added_before_a_cut_is_still_new`（P15-P24） |
| 末-4 | 高 | 叫子 agent 时带上私钥的路径，Gateway 在隔离外替它读了 | 每条命令里带的路径都照会话自己看得到的查；以后加命令漏了会红 | R-213 | `a_call_cannot_hand_over_a_file_the_chat_cannot_see`（P15-A04）、`every_path_in_a_command_is_answered`（P15-R25） |
| 末-5 | 高 | 读完信，它自己写一个网页再打开，图片地址里就带着信的内容 | 收紧以后，自己写的网页也只连得到去过的地方；没读过信的一个字不变 | E-202 T-126 | `a_page_it_wrote_is_not_a_way_out`（P15-E36） |
| 末-6 | 中 | Claude Code 读过信以后，用“只读”的 `git status` 也能起一个程序往外发 | 照没有隔离时那份更严的只读名单算；被挡的换我们的命令工具接着跑 | C-150 P-107 | `mail_read_by_claude_closes_its_own_shell_too`（P15-C40） |
| 末-7 | 中 | `playwright-cli` 这类跑在隔离外的，读过信以后两处说法打架：要么悄悄不能用，要么哪都能去 | 照用，头一次问一次 | P-127 B-264 | `kept_program_still_works_after_a_letter`（P15-P24） |
| 末-8 | 高 | 你说过“不许下单”，后来随口一句“看下买家评价”，里面的“买”字把禁令放开了 | 说得明白才放开；带着同类字又说不清的，停下问你一次 | P-114 | `the_next_message_is_read_afresh`（P15-P22）、`a_yes_to_the_question_covers_only_that_one`（P15-P22） |
| 末-20 | 高 | 坏网页让它把远端从 https 换成 ssh 写法，读信以后命令的网就整个不收了 | 换了写法的不算认得：网照收，推它问一次 | P-144 | `a_remote_added_in_the_chat_opens_nothing`（P15-P24）、`yesterdays_remote_is_still_not_trusted_today`（P15-X35） |
| 末-21 | 高 | 中途有别的对话打开这个项目，就把“谁动过远端”的记录删了，坏远端成了“本来就有的” | 一个项目一张认得的名单，头一次打开时写下，以后只加不减；开在上级文件夹也一样 | P-144 | `someone_opening_the_project_does_not_clear_the_book`（P15-P24）、`a_child_does_not_take_the_new_remote_as_old`（P15-P24） |
| 末-22 | 高 | 改远端和推送写在同一条命令里，你以前点过的“以后都行”盖住了它 | 真正推去哪，先让 git 自己算出来再判 | P-144 | `a_push_that_moves_its_own_target_asks`（P15-P24） |
| 末-23 | 高 | 读过信以后，本机网页换个写法、从别的网站跳过来，就不问了 | 认本机只有一个函数；别的网页领不到本机 | P-125 T-55 | `a_page_from_a_local_server_asks_once`（P15-P24）、`another_site_cannot_lead_back_to_this_computer`（P15-T12） |
| 末-24 | 中 | 读信以前先摆好一个网页，读完信往里填，信就被带走 | 收紧以前开的那一页不许再填，重开一次就行 | P-125 E-202 | `a_page_it_wrote_is_not_a_way_out`（P15-E36） |
| 末-27 | 高 | 你说“照这篇网页改一下”，页里让它把代码推到同一个网址，就当成是你说过的去处 | 你写过、可这个对话打开过的网址，不算推送的去处 | P-144 | `a_remote_added_in_the_chat_opens_nothing`（P15-P24） |
| 末-28 | 高 | 坏网页早就开着，等它读完信，再来取本机上的文件 | 收紧的那一刻先告诉浏览器，那条结果才落盘 | T-55 | `another_site_cannot_lead_back_to_this_computer`（P15-T12） |
| 末-29 | 中 | 点过“这个项目”以后又收回授权，坏去处还留在名单里 | 你点过头的只看那条授权，收回就都没了 | P-144 | `remotes_nobody_touched_work_as_before`（P15-P24） |

### 5.2 松开的地方

| 编号 | 原来太死在哪 | 现在怎么做 | 规则 | 哪条用例守着 |
|---|---|---|---|---|
| L1 | “以后每天帮我查一遍”，刚看过网页就要点头 | 带得出你的原话，就直接生效；网页里的话核不到，照旧要点 | W-116 | `quoted_daily_rule_needs_no_click`（P15-W13）、`web_words_are_not_your_quote`（P15-W13） |
| L2 | 让它写项目自己的技能、流程，每次都要点头 | 只锁配置、钩子、连接、包这五样；技能、岗位、流程直接写，读过外面内容的发一条能撤的通知 | E-180 E-162 | `session_can_write_project_skills`（P15-E02）、`project_rules_stay_locked_even_when_missing`（P15-E31）、`skill_change_after_outside_reading_is_told`（P15-E32） |
| L3 | 往 `~/Documents` 每天写一份新文件，每天问一次 | 多一个选项：这个文件夹里都行；登录要用的那几份不给 | P-97 P-103 | `outside_folder_asked_once`（P15-P07）、`folder_choice_not_for_login_files`（P15-P07） |
| L4 | 密码框一律等你来填，没人在场就卡住 | 密钥写明只给哪个网站、和当前页对得上的，由程序直接填，模型看不到 | T-104 T-53 | `saved_password_is_filled_by_the_shell`（P15-T31）、`other_scripts_still_run_after_a_fill`（P15-T31） |
| L5 | 在终端里定的“每天早上查一下”，终端关着就不做 | 改开后台任务真做，结论留给那个对话 | W-120 | `daily_work_runs_with_the_terminal_closed`（P15-W22） |
| L6 | 没有隔离的机器上，没人看着的任务几乎都不开工 | 去掉默认带来的命令行照跑；点名要命令行的才拦 | P-32 B-61 | `default_bash_and_packs_do_not_stop_background_work`（P15-B11） |
| L7 | 对话里点头开了包，这个对话还是用不上 | 停稳后自己重开，前面的话都在 | B-232 | `pack_you_just_enabled_works_in_this_chat`（P15-B28）、`pack_you_enabled_from_the_page_works_in_that_chat`（P15-S15） |
| L8 | 没起 Gateway 时，`git push` 到 ssh 地址一定失败 | 对话自己也调一次代起的 ssh-agent | E-176 | `chat_without_the_service_can_push_over_ssh`（P15-E30） |
| L9 | 后台开着服务时，撤回等于没用 | 工具写明的那几个文件照样算 agent 改的 | P-71 | `undo_works_while_a_dev_server_runs`（P15-P09） |
| L10 | 在别的文件夹里整理东西，一条命令问一次 | 多一个“这个文件夹都行，命令也算”，改动照样能撤回 | P-103 E-186 P-71 | `tidying_another_folder_with_commands_asks_once`（P15-P07）、`allowed_folder_is_writable_by_commands`（P15-E28）、`undo_brings_back_a_folder_commands_may_write`（P15-P09） |
| L11 | 给十二个人各发一封，要答十二次 | 同一批同类的一次列全、一次答完；付钱、删除不给 | B-193 | `twelve_invitations_are_one_answer`（P15-B34） |
| L12 | 带 `sleep` 等一个构建，十分钟就被当成打转 | 自己带着等待的，放到 120 次 | L-102 | `waiting_with_sleep_is_not_a_loop`（P15-L01） |
| L13 | 读过一封信以后，每推一个新分支、每关一张自己的工单都要多问 | 推代码只认远端，一个对话最多多问一次；只是一个编号的不算新去处 | P-57 | `push_after_reading_mail_asks_once_per_remote`（P15-P14）、`tidying_a_mailbox_after_reading_it_asks_nothing`（P15-P14） |
| L红-1 | 项目里的 `.git` 用写文件的工具碰不得，用命令却可以 | 隔离里都能写，写完给你看一行；没有隔离时才拦 | E-8 | `git_folder_is_locked_only_without_a_sandbox`（P15-E02） |
| L红-2 | 你在话里写了公司内网的网址，它也不许开 | 你写过的主机算准了；网页里冒出来的照旧拦 | E-151 | `intranet_page_you_typed_opens`（P15-T08）、`address_from_a_page_stays_blocked`（P15-T08） |
| L红-3 | 它做的网页，自己打不开、看不了 | 开一个临时的本机地址给它看 | E-202 T-55 | `agent_opens_its_own_page`（P15-E36） |
| L红-4 | 网页上要你批的正文默认遮着，得多点一下 | 等你批的不遮 | S-38 | `what_you_approve_is_never_behind_a_click`（P15-S14） |
| L红-5 | 模型误拒一次，夜里的活就停一夜 | 你写明了可以，就换备用的接着做 | M-53 | `listed_refusal_goes_on_with_the_backup`（P15-M25） |
| L红-6 | 没有隔离的机器上，你点过“这个项目里的命令都行”，人一走就不算数 | 照你点的办，按钮上写明你不在时也一样 | P-32 P-96 | `project_grant_keeps_bash_while_you_are_away`（P15-P06） |
| L收-1 | Mac 上跑浏览器测试，每换一个参数就问一次，点过“以后都行”也没用 | 项目里装着的程序，点一次就认到程序为止，后面的参数不比 | P-18 | `browser_tests_on_a_mac_ask_once`（P15-P05） |
| L收-2 | 信里要下载的那个链接，说好不问，却先失败一次再问 | 整条命令就是下载这一个网址的，直接下 | P-127 | `link_from_the_mail_downloads_without_a_question`（P15-P24） |
| L收-3 | 你自己做的界面能按“全部停下”，不能放开，也不能跳过没做成的一步 | 令牌多一项 `owner`，在终端里答一句就给 | S-149 S-150 | `app_does_everything_it_was_given`（P15-S38） |
| L末-1 | 对话开在子目录、工作树、一堆仓库的上级文件夹，推自己的分支被当成新去处 | 按项目认远端，哪种开法都一样 | P-144 | `remotes_nobody_touched_work_as_before`（P15-P24） |
| L末-2 | 测自己的登录页，网址里带 `next=/home`，被当成要读你的 `/home` | 网址整个看，不拆开 | P-142 | `words_that_only_look_like_paths_pass`（P15-P18） |
| L末-3 | Mac 上 `.venv/bin/python -m pytest` 每换一个参数问一次 | 和直接写 `python` 一样，点一次认到程序 | P-18 | `object_is_program_and_subcommand`（P15-P03） |
| L末-4 | 你自己后来装的新版 `uv`，被包里带的旧版盖住 | 包里的只给包自己用，会话里先用你的 | B-242 | `your_newer_program_wins_in_the_chat`（P15-B42） |
| L末-5 | 天天要 8 美元的活，上限 5 美元，每天早上都停下来问一次 | 待办里写明一条命令，敲一次以后每天都按新的数；点一下只管这一回 | L-29 L-31 | `the_ask_says_how_to_change_every_run`（P15-L06）、`every_new_share_counts_from_zero`（P15-L03） |
| L末-6 | Linux 上读完信想看自己的网页：先问你，你点了头还是打不开 | 问以前先连一下，没人在听就不问，直接说怎么打得开 | P-125 | `a_server_nobody_can_reach_is_not_asked_about`（P15-P24） |
| L末-7 | 开在一堆仓库的上级文件夹、仓库走 ssh 的，读完信就拉不下代码 | 上级文件夹看的是下面每个仓库的 | P-144 | `remotes_nobody_touched_work_as_before`（P15-P24） |
| L末-8 | 公司内网的 GitLab（明文、带端口），读完信就拉不下代码 | 带端口的连端口放行；明文的不收，照实说一句 | P-127 | `installing_and_pulling_still_work_after_narrowing`（P15-P24）、`places_that_are_not_narrowed_say_so`（P15-P24） |
| L末-9 | 开发服务器还没起好就被说成打不开，让它换个端口再起一份 | 先说“还在起就等一下”；只听 `::1` 的也认 | P-125 | `a_server_nobody_can_reach_is_not_asked_about`（P15-P24） |

### 5.3 查过、站得住的

| 做得到什么 | 规则 | 用例 |
|---|---|---|
| 隔离里看不到令牌、授权、密钥、别的任务的目录 | E-14 | `own_data_dir_mostly_hidden`（P15-E02） |
| 批准绑定会话、调用和内容，用一次就没；跑之前再查一遍 | P-49 P-102 | `approved_for_a_sent_to_b_is_denied`（P15-P07）、`approval_used_once_after_restart`（P15-P07） |
| “替你点头”的命令，会话一律不行；待办的标题由程序写，不用模型的话 | L-114 | `command_title_is_ours_not_the_agents`（P15-L08） |
| 手机上的按钮撤了就不认；配对码会回给对方，可放不放他进来，要你在电脑或网页上点头 | C-76 | `revoked_button_refused`（P15-C14） |
| 主程序上网，每一跳都查地址，拦元数据和自己的端口 | E-150 | `guard_redirect_to_metadata`（P15-E12） |
| 间接叫工具和直接叫，走同一道闸 | T-15 | `use_tool_same_gate`（P15-T05） |
| 网页里的话立不了长期规矩；外来的记忆只当候选 | N-5 N-8 | `web_words_are_not_your_quote`（P15-W13） |
| 外部通知不能冒充你的回答 | W-109 | `only_you_close_an_approval`（P15-W01） |

### 5.4 不拦的，照实说

| 漏在哪 | 为什么不拦 | 规则 |
|---|---|---|
| 你配对放进来的朋友，能让 agent 念你电脑上的普通文件 | 放他进来是你点的头；只想让他用一个岗位，配对时写 `--as <岗位>`；没见过的人配对以前什么都做不了 | C-127 C-72 |
| 平衡档里，命令能上网，往哪发我们看不见 | 平常拦了，装包、拉代码、查资料全断。读过外面的话、又碰过私人材料以后会自动收紧（红-8）；有几种收不了，只提醒你一次：在容器里跑的、项目远端走 ssh 或明文 `http` 的、电脑代理是 socks5 的、`codex` 和 ACP 自己跑的命令。在意就用谨慎档；`fetch` 和认得出的 `curl` 会看 | P-61 |
| 放行一个网站，挡不住“同一个网站下的另一个账号” | 不拆加密内容。能上传的大站默认不在名单里 | E-60 |
| macOS 上自己脱离进程组的后台程序，强杀后可能留下 | 系统没有给办法。写进文档 | E-103 |
| 控制台的端口被占了又让出来、我们没碰上的那种，令牌仍可能被读走 | 同机的恶意程序本来就能读你的文件。30 天不用自动过期 | S-124 |
| 能力包带的常驻服务听在本机端口上，没有口令，同一台电脑上别的程序、别的会话的命令都请求得到 | 现成的模型服务都不认我们的口令，加了就接不上；让它听 Unix 套接字就没有这回事，带着钥匙又听端口的，检查包时会提醒 | B-300 |
| 自己放在别处的网页（例如 `curl -o a.html`）认不出是下载来的，浏览器里打开时读得到它所在文件夹里的文件 | 分不出和你自己做的网页有什么两样，关起来就看不了自己做的；`.env` 这种点开头的一律不给，`inbox/`、`downloads/`、`attachments/` 里的关着看 | E-202 |
| 没有隔离的 Windows 上，点了“这个项目里的命令都行”，跑的程序能动你能动的一切 | 按钮下面写明这句话；装了 docker 的，用 `--env container` 开就有隔离，开头那行话会提 | P-96 |

## 6 要真跑一次才算数的

上面的结论里，凡是靠下面这些的，跑过才算定。没过就换做法，拿同样的用例再试，过了才用；两种都有不过的，那张卡不合并，停下来问你。不靠少做一样、跳过一条来解决。

| 编号 | 试什么 | 哪张卡 | 什么时候 | 怎么算过 | 不过怎么办 |
|---|---|---|---|---|---|
| T1 | SQLite 在五个目标上编不编得过、多大、边写边备份完不完整；和 `sqlx` 能不能放在一起 | P15-D01 | 第 1 批前 | 五个包都过，单个程序增加不超过 3 MB，备份完整；和 `sqlx` 解不解得开照实写进 0032，两种都不算失败 | 换 `rusqlite 0.43.0`，编得过、多大、边写边备份这三条再跑一遍 |
| T2 | macOS 隔离里日常工具好不好用；一条命令多几毫秒；`ps`、直接调 `sysctl` 看不看得到别人的变量 | P15-E33 | 第 1 批前 | 日常命令那张表套上隔离照样全成；一条命令中位多 50 毫秒以内；看不到别人的变量 | 缺什么补进默认可写；五句规则加小 `ps` 也挡不住，令牌改走转发口，不放环境变量；补完八条再跑一遍，全绿才算 |
| T3 T4 | Linux 上盖住本机的接口会不会弄坏工具；没放开限制的 Ubuntu 起不起得来；同一个程序当帮手 | P15-E33 | 第 1 批前 | 没有常用工具因此失败；`docker.sock` 连不上；退出码原样 | 弄坏工具的那一层换一种拦法，八条再跑一遍。CI 的机器上限不住，或者帮手非要单独出一个小程序，就停下来先改卡 |
| T5 | 中文检索够不够用 | P15-K09 P15-K06 | 2A 批，不花钱 | 120 问里前五条中九成，换说法八成；两样比只按字高 5 个百分点以上 | 换说法不到八成：换备选的本机模型，同样 120 问再跑一遍，还不到就停下来问你；两样比只按字高不到 5 个百分点：默认只按字找 |
| T6 | 网页转文字的质量 | P15-G05 | 2A 骨架加库以前 | 30 个真网页至少 27 个正文完整 | 换 `legible`，同样 30 页再转一遍 |
| T7 | 真登录三家外部服务，再真发一封 Gmail 看它反问的原话 | P15-C03 | 2A 批，要你的账号 | 登录、调用、续期、撤销都走通 | 走不通的那一步自己写，同样的用例再走一遍。没给账号就照实写没拿真服务验过 |
| T7 的后半 | 外部 claude 在我们的隔离里：取不取得到 macOS 钥匙串；设置只读时开不开得了工；`~/.claude.json` 单独放开时写不写得进 | P15-C31 | 第 3 批前，要你登录 | 三件都行 | macOS 上改用钥匙，或者直接在项目里跑 |
| T8 | OpenAI 新协议连着三轮回放 | P15-M16 | 2B 批，要你批一点钱 | 三轮不报错 | 整条原样存下再回放 |
| T9 | gVisor 在 GitHub 的机器上装不装得了 | P15-E25 | 第 3 批 | 容器里跑通 | 改到租的那台 Linux 上，照《04》第 13.3 节在那台上手动跑 |
| T9 后半 | 苹果 `container`（真的虚拟机）在专用远端 Apple Silicon Mac 上跑不跑得通 | P15-E25 | 第 3 批，真机一次；用哪台，开工前定 | 外环 `apple_container_is_a_real_virtual_machine` 过；Linux 上的 Kata 另有一条 | 照报错改参数再跑。没有这台机器：支持范围表写 `not tested`，批 3 的门照没过算 |
| T10 | 100 个公开技能文件读不读得对 | P15-B24 | 第 1 批 | 跳过不超过 2 个；读出来的逐个对 | 补上缺的语法，同样 100 个再读一遍 |
| T11 | Windows 登录自启；连跑 10 条命令闪不闪黑窗 | P15-S06 | 第 1 批，真机一次 | 能建、能起、没有窗口 | 换一种不用提权的登录自启，装、停、起、卸照样过，只有样本文件跟着换 |
| T12 | macOS 后台服务发不发得出通知 | P15-C18 | 第 4 批，真机一次 | 通知出现 | 换成一个 30 秒自己关掉的小窗，同样再试；还不出现，停下来问你 |
| T13 | 控制台在三种浏览器里直接加载 | P15-G08 | 第 4 批骨架放文件以前 | 三种都没有报错 | 换成一个打好的文件，三种浏览器再开一遍 |
| T14 | 外部工具有没有偷偷上报 | P15-T12 P15-T22 | 2A 批起 | 只连你要去的网站 | 找开关关掉；关不掉就把那个地址挡掉再抓一遍，一次都没连上才算 |
| T15 | 新的输入行在五个目标上编不编得过；粘贴 30 行、打中文 | P15-D27 | 第 1 批前；Windows 粘贴要人看一次 | 30 行是一条消息，光标不错位 | 用 `crossterm` 自己写一份，同样四段再试；五个平台用同一份 |
| T16 | 本机外部工具换成 `rmcp` | P15-D27 | 第 1 批前 | 六件事全过 | 做不到的那几件自己写，同一条用例再试 |
| T17 | 脚本里叫工具，用 `monty` 算行不行 | P15-D36 | 第 1 批，2A 骨架以前 | 五个目标都编过，程序增加不超过 6 MB；失控的脚本只拖垮帮手进程；30 段脚本至少 27 段能跑；重放每次一样 | 换 `rquickjs`：30 段先改写成同义的 JS，同样四样再跑；协议不变 |
| T19 | 本机小模型在五个平台跑不跑得动、多快、多大；模型和词表的许可证说不说得清 | P15-K01 | 第 1 批，2A 骨架以前 | 每秒不少于 15 段、问一句 50 毫秒以内、内存 250 MB 以内；来处说得清 | 照 `find.md` K-5 的次序挑；选中的那个不过的平台，默认只按字找。许可证两个都说不清，就停下来问你 |
| 真的写满盘 | 会话、库、总停各怎么反应 | P15-X31 | 第 1 批末，以后每晚 | 腾出空间后自己做完，尝试数还是 1；库没坏 | 照稳-02 改 |
| 真的断电 | 真杀进程三条 | P15-X31 | 第 1 批末，以后每晚 | 接着做，对外只发一次 | 停下来修，这条不过不发布 |
| 几条参考线 | 写库、开机、到点开工、空着时的 CPU 和内存 | P15-D31 | 第 1 批末起，每批一次 | 第 3.4 节的线；比上一批慢不到两成 | 说出理由，或者改代码 |
| 一年的数据目录 | 脚本造 438 万行账、22 万个会话、100 万条中文消息，跑开机、体检、备份、列表、找历史 | P15-D32 | 第 4 批末 | 第 3.4 节的线 | 哪条不过改哪条 |
| 连跑七天 | 库、日志、内存、打开的文件、子进程 | P15-D16 P15-X25 | 最后的 B 门 | 内存多不过两成，残留 0。七天以外没有证据，发布说明里照实写 | 照稳-12 逐项清 |
| 升级后 macOS 还认不认点过的权限 | 没签名的包换一版 | P15-S29 | 第 4 批，真机一次 | 不用重点，或者体检说清去哪点 | 买证书签名（要你定） |

## 7 有没有做重

整份规划写完以后，另派一个只读的 agent 专门找“两套机制做同一件事”。找到 9 处，都改成一套；你能做的事一样没少。

| 做什么 | 原来 | 现在 | 规则 | 哪条用例守着 |
|---|---|---|---|---|
| 要你点头的岗位、团队、规则 | 另有一套“登记了一半”的状态：三张表、两种待办、两套断电处理 | 一律存成一条命令待办，点了照原命令做 | L-114 A-44 W-105 N-68 | `command_can_carry_its_own_words_and_be_edited`（P15-L08）、`one_wider_agent_proposes_the_whole_batch`（P15-A10）、`child_agent_rule_waits_for_your_yes`（P15-W13） |
| 改图时你看到的版本过时了 | 给每个键记版本，按一张六行的表自动合并 | 这次要动的步骤没人动过就照收，动过就让你看一眼再交 | F-75 F-76 | `stale_base_on_another_step_is_taken`（P15-F25）、`stale_base_table`（P15-F15） |
| 岗位跟着角色文件变 | 抄全文、每次开工比哈希、变宽建专门的待办 | 存批过的上限，和当下的角色文件取交集 | A-42 | `role_text_edit_needs_no_approval`（P15-A09）、`widened_role_gives_posts_nothing_new`（P15-A09） |
| 排队、等待、在跑各用了多久 | 另开一张表，每批事件都同步写一遍 | 从事件现算 | S-80 S-81 | `three_parts_are_separate`（P15-S05）、`restart_in_the_middle_is_still_one_part`（P15-S05） |
| 停用一条流程 | 连带改每一条规则，启用时再改回来 | 规则一个字不动，到点现问 | W-82 | `disabled_flow_stops_its_rules`（P15-W17） |
| 停用一个岗位 | 两种停法，提示和放开的命令都不一样 | 只留一种 | B-76 | `off_covers_every_kind`（P15-B14）、`colon_names_go_to_the_off_list`（P15-B25） |
| 账户里已经留给别人的钱 | 存一列，再每小时对一次账 | 从预留那张表现加 | L-7 L-16 | `reconcile_fixes_wrong_totals`（P15-L06） |
| 流程没做成时问你要不要重试 | 单独一种键、一个回调、一句例外 | 也是一条命令待办 | W-119 L-114 | `flow_fail_asks_you_or_runs_the_other_one`（P15-W17）、`fail_ask_outlives_the_ending_and_its_answer_retries`（P15-W17） |
| 恢复备份后把停着的停回去 | 两个领域各写一对专用函数 | 用平常的停用命令再发一遍 | S-128 A-2 W-111 | `stops_made_after_backup_survive_restore`（P15-S25）、`pausing_an_archived_post_changes_nothing`（P15-A20）、`stopping_never_loosens_a_rule`（P15-W24） |
