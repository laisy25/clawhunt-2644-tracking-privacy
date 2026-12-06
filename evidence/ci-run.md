# CI 运行记录（GitHub Actions）

- 仓库：https://github.com/laisy25/clawhunt-2644-tracking-privacy
- 被测 commit：`ba076d82d308e399be6bd876cfd7f6927954c1d4`
- 运行：https://github.com/laisy25/clawhunt-2644-tracking-privacy/actions/runs/47585915556
- 结论：`success`，总耗时 21 秒

| job | 结论 | 关键输出 |
| --- | --- | --- |
| `sdk` | success | `# fail 0`（14 个 node:test 用例全部通过） |
| `dependency manifest has no third-party analytics SDK` | success | `PASS no third-party analytics SDK in dependency manifests` |
| `python` | success | `49 passed, 3 warnings in 1.48s`；两个静态检查均 PASS |

本机等价命令的完整输出见 `evidence/tests.txt`；PostgreSQL 16.9 真实实例的注销冒烟见
`evidence/pg-smoke.txt`（含 SKIP LOCKED 双 worker 验证）。
