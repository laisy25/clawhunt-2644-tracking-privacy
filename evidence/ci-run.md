# CI 运行记录（GitHub Actions）

- 仓库：https://github.com/laisy25/clawhunt-2644-tracking-privacy
- 被测 commit：`9af7f4e0b59480b2e428243c7471d0367bf60868`
- 运行：https://github.com/laisy25/clawhunt-2644-tracking-privacy/actions/runs/47586569975
- 结论：`success`，总耗时 19 秒

| job | 结论 | 关键输出 |
| --- | --- | --- |
| `sdk` | success | `# fail 0`（14 个 node:test 用例全部通过） |
| `dependency manifest has no third-party analytics SDK` | success | `PASS no third-party analytics SDK and every dependency is allowlisted` |
| `python` | success | `52 passed, 3 warnings in 1.63s`；两个静态检查均 PASS |

本机等价命令的完整输出见 `evidence/tests.txt`；PostgreSQL 16.9 真实实例的注销冒烟见
`evidence/pg-smoke.txt`（含 SKIP LOCKED 双 worker 验证）。

> 说明：本文件是 CI 通过后补记的证据提交，被测代码 commit 为 `9af7f4e`；
> 该提交本身的运行记录即上面的链接。
