# 埋点数据收集清单（会员空间平台 · 微信小程序会员端）

版本：v1.0　适用端：微信小程序会员端（含内嵌 H5 页）　维护：平台研发与数据合规
适用范围：会员空间平台的埋点采集、上报、存储与删除；本清单用于小程序隐私保护指引与
个人信息处理清单的引用，共 **13 个事件**。

## 一、清单怎么用

1. 小程序隐私保护指引的「收集的信息」一节，逐项引用本清单第二节的 13 行；
2. 新增、下线或修改事件，先改本清单与 `app/tracking/registry.py`，两者由测试强制一致；
3. 客服与审核问询时，以「用途」「保留期限」「是否关联身份」三列为准，不另作口头承诺。

## 二、13 个事件逐项清单

| 序号 | 事件 | 触发时机 | 收集项 | 用途 | 保留期限 | 是否关联身份 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | `app_launch` | 会员端冷启动或从后台恢复 | scene、version、duration_ms | 统计可用性与启动性能，定位版本级故障 | 原始事件 180 天；汇总 730 天；注销后置空 | 否 |
| 2 | `page_view` | 进入任一页面并停留超过 1 秒 | route、referrer_route、duration_ms | 优化信息架构与页面转化路径 | 原始事件 180 天；汇总 730 天；注销后置空 | 否 |
| 3 | `member_login` | 手机号验证码或企业微信授权登录成功 | login_method、is_new_member | 识别活跃会员、支撑登录风控与账号安全 | 原始事件 180 天；汇总 730 天；注销后置空 | 是 |
| 4 | `member_profile_view` | 打开「我的」或企业资料页 | section、completeness | 评估资料完整度与会员自助服务使用情况 | 原始事件 180 天；汇总 730 天；注销后置空 | 是 |
| 5 | `space_search` | 提交关键词、区域或容量的检索 | keyword、area、capacity、result_count | 优化空间供给匹配与检索排序 | 原始事件 180 天；汇总 730 天；注销后置空 | 是 |
| 6 | `space_detail_view` | 打开某个空间/工位的详情页 | space_id、price_cent、source | 评估空间关注度，指导招商与定价 | 原始事件 180 天；汇总 730 天；注销后置空 | 是 |
| 7 | `booking_submit` | 会员提交场地预订单 | booking_id、space_id、amount_cent、duration_hours | 跟踪预订转化与订单异常 | 原始事件 180 天；汇总 730 天；注销后置空 | 是 |
| 8 | `booking_paid` | 预订单支付回调成功 | booking_id、amount_cent、pay_channel | 对账、复购分析与收入归因 | 原始事件 180 天；汇总 730 天；注销后置空 | 是 |
| 9 | `resource_match_request` | 会员发起产业链资源对接申请 | demand_tag、match_id、industry_code | 衡量资源对接撮合效率与商机流转 | 原始事件 180 天；汇总 730 天；注销后置空 | 是 |
| 10 | `business_card_scan` | 会员使用名片扫描录入联系人 | scan_source、has_phone、has_email | 减少手工录入，提升 CRM 建档效率 | 原始事件 180 天；汇总 730 天；注销后置空 | 是 |
| 11 | `knowledge_search` | 在知识库/SOP 工作台提交检索 | keyword、doc_type、result_count | 优化知识库内容供给与检索质量 | 原始事件 180 天；汇总 730 天；注销后置空 | 是 |
| 12 | `sop_task_complete` | 业务员完成一条 SOP 任务节点 | sop_id、node_key、duration_minutes | 衡量 SOP 执行率与流程卡点 | 原始事件 180 天；汇总 730 天；注销后置空 | 是 |
| 13 | `membership_cancel_request` | 会员在「我的」提交账号注销申请 | request_id、reason_code | 驱动注销受理与数据删除流程，留作合规审计 | 原始事件 180 天；操作日志 1095 天 | 是 |

说明：`contact_id` 只在「是否关联身份 = 是」的事件上写入，且必须来自会员登录态；
「否」的事件即使客户端误传也会在服务端被置空（最小化）。`anon_id` 是随机生成的匿名标识，
不与手机号、证件号、微信昵称做映射。

保留期限取值依据：原始事件 180 天，覆盖 90 天活跃分析的回看窗口并为故障回溯留一倍余量；
汇总 730 天，支撑跨年度同比；操作日志 1095 天，满足个人信息处理审计的追溯要求。到期后由
定时任务按 org 分批清理，注销则立即触发删除，不等保留期结束。

13 个事件的身份关联结论：`app_launch`、`page_view` 不关联身份；其余 11 个通过
`contact_id` 关联，且只在会员登录态下写入。

数据主体与共享方：数据主体为会员本人、名片被扫描的联系人（仅结构化字段）与业务员；
平台不向任何第三方共享或委托处理，数据存放在客户自有云账号，共享方为「无」。

## 三、敏感字段与过滤规则

上报前由 SDK 对 props 的**值**做格式过滤，服务端收到后再过滤一次（双保险）：

| 格式 | 识别规则 | 替换为 |
| --- | --- | --- |
| 手机号 | 1 开头、第二位 3–9 的 11 位数字，可带 +86 前缀 | `[PHONE]` |
| 证件号 | 18 位：6 位地区 + 8 位出生日期 + 3 位顺序码 + 校验位（可 X） | `[ID_CARD]` |
| 邮箱 | `local@domain.tld` 形式 | `[EMAIL]` |
| 银行卡号 | 16–19 位数字，允许每 4 位用空格或短横分隔 | `[BANK_CARD]` |

- 递归处理对象、数组，最多 6 层；超过部分截断为 `[DEPTH_LIMIT]`；
- 数值型 props 先按字符串匹配，命中同样替换为占位符（隐私优先于类型保真）；
- 占位符本身不会被二次匹配，重复上传与重放不会产生嵌套替换；
- 金额（分）、订单号、日期等业务数字有独立用例保证不被误伤。

脱敏前后示例：

| 场景 | 上报前（虚构） | 上报后 |
| --- | --- | --- |
| 名片扫描备注 | 手机 13800138000，邮箱 member@example.com | 手机 [PHONE]，邮箱 [EMAIL] |
| 会员资料证件号 | 110101199003071234 | [ID_CARD] |
| 支付附言银行卡 | 6222 0212 3456 7890 | [BANK_CARD] |
| 空间检索关键词 | 13800138000 附近的工位 | [PHONE] 附近的工位 |

## 四、不收集的数据

- **不收集任何设备唯一标识**：IDFA、IDFV、OAID、IMEI、MEID、Android ID、MAC 地址、
  设备序列号、微信 `deviceId`。SDK 不调用 `wx.getSystemInfoSync`、`wx.reportAnalytics`、
  `wx.reportMonitor`，静态检查见 `tools/check_device_identifiers.py`；
- 不收集通讯录、通话记录、短信、精确位置、相册原图、剪贴板；
- 名片扫描只上传识别结果的结构化字段，不保留名片图片；
- 不接入任何第三方分析 SDK，依赖清单由 `tools/check_dependencies.py` 在 CI 中检查。

## 五、注销与删除

会员在小程序「我的 → 账号设置 → 注销账号」提交申请后：

1. 接口写入 `deletion_request`（status=pending），异步 worker 认领；
2. 删除该联系人的 `track_identity_link` 全部记录；
3. 把原始事件（`track_event`）中该联系人的 `contact_id` 全部置空，事件本身保留用于汇总；
4. 汇总表（`track_daily_aggregate`）中该联系人的记录匿名化：`contact_id` 置空，
   `anon_id` 换成加盐 HMAC 值，计数保留；
5. 写入 `audit_log`（action=`member.deletion.completed`，含各类处理条数与哈希后的联系人引用）；
6. 完成后请求置为 completed；重复执行直接跳过，失败可按次数重试并重新入队。

保留期限：原始事件 180 天、汇总 730 天、
操作日志 1095 天；注销立即触发上述删除，不受保留期倒计时影响。

## 六、新增事件登记流程

新增、改名或下线事件按以下顺序走，缺一步 CI 会拦住：

1. 在 `app/tracking/registry.py` 增加或修改 `EventSpec`（key、触发时机、用途、保留期限、是否关联身份）；
2. 在本清单第二节追加对应行，列含义与既有 13 行保持一致；
3. 在 `sdk-mini/src/events.mjs` 增加同名事件与 `identityLinked` 标记；
4. 运行 `python -m pytest`：`tests/test_registry.py` 校验三处列表一致，`tests/test_inventory_doc.py` 校验本清单 13 行完整；
5. 若新增收集字段，先评估是否属于手机号、证件号、邮箱、银行卡号，必要时在第三节补规则并加共享向量，再合并。

## 七、变更记录

| 版本 | 日期 | 变更 |
| --- | --- | --- |
| v1.0 | 2026-12-01 | 首版：13 个事件、四类敏感格式过滤、注销删除流程 |

新增事件必须同时更新：`app/tracking/registry.py`、本清单、`sdk-mini/src/events.mjs`
（测试 `tests/test_registry.py`、`tests/test_inventory_doc.py` 会拦住不一致）。
