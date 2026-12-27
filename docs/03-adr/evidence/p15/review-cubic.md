# 审查机器人 Cubic：额度怎么算，怎么少花

2026-12-22 打开官方页面读的。仓库现在的配置在 `cubic.yaml`（908cd14）：自动审查关、增量审查关，每次人工评论一句就把整个 PR 重审一遍。

| 事实 | 原句 | 出处 |
|---|---|---|
| 三档套餐，每人每月带多少行 | “40,000 reviewed lines per developer”（Team，$40）；“80,000”（Pro，$99）；“160,000”（Max，$200） | https://www.cubic.dev/pricing |
| 超出的单价 | “Flex capacity costs $20 per 10,000 extra reviewed lines” | https://docs.cubic.dev/account/flex-capacity.md |
| 默认没有花钱上限 | “Flex capacity has no spend limit by default.” | 同一页 |
| 行数怎么数 | “Usage counts added and deleted lines actually reviewed, including full reruns.” | https://docs.cubic.dev/account/ai-review-usage.md |
| 可以只审新改动 | “You can also comment `@cubic-dev-ai incremental review` to review only the changes since cubic's last completed review.” | 同一页 |
| 官方也建议测试多时不审测试 | “Ignore test files and fixtures if your team generates a lot of test code.” | 同一页 |
| 忽略的文件不占额度 | “When a file matches your ignore patterns, cubic skips it during PR review, so it does not spend reviewed-line capacity on that file.” | 同一页 |
| **本地审查不占额度** | “CLI and local reviews don't draw from your reviewed-line pool” | 同一页 |
| 本地审查能在 Claude 云端会话里跑 | “In the cloud environment dialog, add `CUBIC_API_KEY=cbk_...` under Environment variables.” | https://docs.cubic.dev/ide/cli-review.md |
| 本地审查有发现时退出码是 1 | “`cubic review` exits with code 1 when it reports findings” | 同一页 |
| 本地的不能代替 PR 上的 | “it uses a different model and review pipeline for a more thorough review and may find issues the CLI misses” | 同一页 |

没查到：本地审查自己的上限是多少（官方只说 “separate limits”）。
