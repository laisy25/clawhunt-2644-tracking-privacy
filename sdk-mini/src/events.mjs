// The 13 events this SDK is allowed to report. Mirrors app/tracking/registry.py;
// tests/test_registry.py fails if the two lists drift apart.
export const EVENT_SPECS = Object.freeze([
  { key: "app_launch", title: "小程序启动", identityLinked: false },
  { key: "page_view", title: "页面浏览", identityLinked: false },
  { key: "member_login", title: "会员登录", identityLinked: true },
  { key: "member_profile_view", title: "会员资料查看", identityLinked: true },
  { key: "space_search", title: "空间检索", identityLinked: true },
  { key: "space_detail_view", title: "空间详情浏览", identityLinked: true },
  { key: "booking_submit", title: "预订提交", identityLinked: true },
  { key: "booking_paid", title: "预订支付成功", identityLinked: true },
  { key: "resource_match_request", title: "资源对接申请", identityLinked: true },
  { key: "business_card_scan", title: "名片扫描", identityLinked: true },
  { key: "knowledge_search", title: "知识库检索", identityLinked: true },
  { key: "sop_task_complete", title: "SOP 任务完成", identityLinked: true },
  { key: "membership_cancel_request", title: "注销申请提交", identityLinked: true },
]);

export const EVENT_KEYS = Object.freeze(EVENT_SPECS.map((spec) => spec.key));

export const IDENTITY_LINKED = new Set(
  EVENT_SPECS.filter((spec) => spec.identityLinked).map((spec) => spec.key),
);
