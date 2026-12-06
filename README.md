# 会员空间平台 · 埋点隐私合规单元（S3-TRK-013）

小程序埋点 SDK 的敏感值过滤、13 个事件的收集清单，以及会员注销后的异步数据删除。
全部使用虚构数据，交付物不含客户名称。

## 交付物

| 交付物 | 位置 |
| --- | --- |
| SDK 过滤代码（小程序端 ESM + 类型声明） | `sdk-mini/src/` |
| 服务端二次过滤与上报接口 | `app/tracking/`、`app/api/routes.py` |
| 13 事件登记表（唯一事实源） | `app/tracking/registry.py` |
| 收集清单文档 | `docs/tracking-data-inventory.md` |
| 注销异步任务 | `app/deletion/` |
| 依赖清单 / 设备标识静态检查 | `tools/` |
| 测试 | `tests/`、`sdk-mini/test/` |
| CI | `.github/workflows/ci.yml` |

## 环境变量

| 变量 | 必填 | 默认 | 说明 |
| --- | --- | --- | --- |
| `TRACK_DB_URL` | 否 | `sqlite+pysqlite:///./var/track.db` | 生产用 `postgresql+psycopg://...` |
| `TRACK_ANON_SALT` | **是** | 无 | 匿名化 HMAC 盐，只从环境注入，缺失时拒绝哈希 |
| `TRACK_BATCH_LIMIT` | 否 | `20` | 单次上报事件上限 |
| `TRACK_DELETION_STALE_SECONDS` | 否 | `300` | running 状态超时回收阈值 |
| `TRACK_DELETION_BATCH_SIZE` | 否 | `2000` | 注销任务每批处理的原始事件条数 |

## 快速开始

```bash
pip install -r requirements.txt -r requirements-test.txt
python -m pytest
node --test "sdk-mini/test/*.test.mjs"
python tools/check_dependencies.py
python tools/check_device_identifiers.py
```

启动接口（本地演示库自动建表）：

```bash
TRACK_ANON_SALT=dev-only-salt python -m uvicorn app.main:app --port 8099
```

注销任务常驻进程：

```bash
TRACK_ANON_SALT=dev-only-salt python -m app.deletion.worker --limit 20
```

## SDK 用法

```js
import { TrackingClient } from "./sdk-mini/src/index.mjs";

const tracker = new TrackingClient({
  // 传输层由宿主页面注入，SDK 本身不调用任何 wx.* API
  transport: (payload) => wx.request({ url: "/api/v1/track/events", method: "POST", data: payload }),
});

tracker.track(
  "business_card_scan",
  { scan_source: "camera", remark: "手机 13800138000" },
  { anonId: wx.getStorageSync("anon_id"), contactId: currentContactId },
);

await tracker.flushWithRetry({ retries: 2 });
```

`track()` 在入队前完成过滤：手机号、证件号、邮箱、银行卡号分别替换为
`[PHONE]`、`[ID_CARD]`、`[EMAIL]`、`[BANK_CARD]`；嵌套对象/数组递归处理，最多 6 层。
队列上限 200 条，超出丢弃最旧事件并计入 `stats.dropped`；失败保留队列，可重试。

## 服务端

`POST /api/v1/track/events`（`X-Org-Id`、`X-Site-Id` 头）：

- 只接受 `app/tracking/registry.py` 中的 13 个事件，未知事件返回 422；
- 再次执行同一套敏感值过滤，客户端漏过滤也会被兜住；
- props 中出现 `device_id`/`idfa`/`oaid` 等设备唯一标识字段，整条事件拒绝；
- 未声明关联身份的事件，即使带 `contact_id` 也不落库；
- 单批最多 20 条，超出由 pydantic 拒绝。

`POST /api/v1/members/{contact_id}/deletion-request` 写入队列，worker 异步处理；
`GET /api/v1/members/{contact_id}/deletion-request` 查询最新状态。

## 注销任务

`app/deletion/service.py` 按「删除身份映射 → 原始事件 contact_id 置空 → 汇总匿名化 →
写审计日志」顺序执行，全部在一个事务内；worker 用 `SELECT ... FOR UPDATE SKIP LOCKED`
（PostgreSQL）认领任务，多实例可并行；失败记录 `last_error` 并支持重新入队；
重复执行 completed 请求直接跳过。

## 数据库迁移

- 生产：`migrations/versions/0001_tracking_privacy.py` 是 Alembic 迁移脚本（5 张表、
  `ix_track_event_org_contact`、`uq_track_agg_key` 等索引与唯一键），按独立迁移工单执行：
  `alembic upgrade head`；
- 本地与测试：`db.create_all()` 由 `app/core/models.py` 直接建表，字段与迁移脚本一致；
- 迁移脚本不在 pytest 中执行，避免测试依赖数据库服务；表结构以 `models.py` 为单一事实源。

## PostgreSQL 16 冒烟

`scripts/pg_smoke.py` 在真实 PostgreSQL 16.9 上建表、种入虚构数据，验证注销任务与
`SKIP LOCKED` 双 worker 行为：

```bash
PG_URL=postgresql+psycopg://postgres@127.0.0.1:5432/track2644 \
TRACK_DB_URL=$PG_URL TRACK_ANON_SALT=dev-only-salt python scripts/pg_smoke.py
```

本机实测输出见 `evidence/pg-smoke.txt`。

## 盐缺失时的降级

`TRACK_ANON_SALT` 未配置时，注销任务不会写入任何匿名化结果：该请求置为 `failed` 并记录
`last_error`，worker 继续处理其他请求，不阻塞队列；补齐环境变量后调用
`requeue_failed()` 重新入队即可。哈希与删除在同一事务边界内，失败不会留下半删除状态。

## 与相邻工单的对接点

| 依赖 | 当前实现 | 替换方式 |
| --- | --- | --- |
| S3-MINI 会员小程序 v1 | 宿主注入 `transport`、`anonId`、`contactId` | 登录成功后写入 `anon_id` 存储键 |
| S2-CRM CRM 核心对象 | 事件里的 `contact_id` 为字符串 | 换成 CRM 的联系人主键即可 |
| S2-IAM 身份 | `X-Org-Id`/`X-Site-Id` 头 | 换成 token 解析，位置在 `app/api/routes.py:org_context` |
| 数据库 schema | 本地 `create_all` 建表 | 上线前由独立 schema 变更工单执行 Alembic 迁移 |

## CI

`.github/workflows/ci.yml` 三个 job：

1. `python`：pytest + 两个静态检查；
2. `sdk`：`node --test`（14 个用例）；
3. `dependency-manifest`：黑白名单双保险——已知分析 SDK 命中即失败，且任何不在
   `APPROVED_DEPENDENCIES` 白名单里的依赖同样失败，lock 文件也在扫描范围内。

设备标识静态检查同时扫描 `sdk-mini/src`、`sdk-mini/dist`、`sdk-mini/build`；
命中即 CI 失败，不允许合并；确需新增字段先走合规评审并更新本清单。

## 数据合规

- 全部测试数据为虚构值（手机号 13800138000、证件号 110101199003071234 等仅为格式样例）；
- 不接入第三方分析 SDK，不收集设备唯一标识；
- 密钥与盐只从环境变量读取，仓库内无凭证；
- 收集清单与代码中的 13 个事件由测试强制一致。
