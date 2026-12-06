# CI 运行记录（GitHub Actions）

- 仓库：https://github.com/laisy25/clawhunt-2644-tracking-privacy
- 被测 commit：`9af7f4e0b59480b2e428243c7471d0367bf60868`（后续提交仅补文档与证据）
- 运行：https://github.com/laisy25/clawhunt-2644-tracking-privacy/actions/runs/47586677602
- 结论：`success`，总耗时 22 秒

| job | 结论 | 关键输出 |
| --- | --- | --- |
| `sdk` | success | `# fail 0`（14 个 node:test 用例全部通过） |
| `dependency manifest has no third-party analytics SDK` | success | `PASS no third-party analytics SDK and every dependency is allowlisted` |
| `python` | success | `52 passed, 3 warnings in 1.63s`；两个静态检查均 PASS |

## 验收第 3 条与 CI 的映射

验收第 3 条「依赖清单中不含任何第三方分析 SDK（CI 检查）」由独立 job
`dependency manifest has no third-party analytics SDK` 承担，执行命令：

```bash
python tools/check_dependencies.py --manifests requirements.txt requirements-test.txt sdk-mini/package.json
```

该 job 通过时的输出就是上表的 PASS 行。检测器本身的有效性由负样例证明：把
`tests/fixtures/bad-requirements.txt`（含 `umeng-analytics` 与 `sensorsdata-track`）
交给同一命令会失败并打印：

```
FAIL third-party analytics SDK detected:
  - .../tests/fixtures/bad-requirements.txt: umeng-analytics
  - .../tests/fixtures/bad-requirements.txt: sensorsdata-track
```

本机等价命令的完整输出见 `evidence/tests.txt`；PostgreSQL 16.9 真实实例的注销冒烟见
`evidence/pg-smoke.txt`（含 SKIP LOCKED 双 worker 验证）。
