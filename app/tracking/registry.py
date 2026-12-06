"""The 13 tracked events, their purpose, retention and identity linkage.

This module is the single source of truth: the collection inventory document and
the server-side validator are both checked against it.
"""
from __future__ import annotations

from dataclasses import dataclass

RAW_RETENTION_DAYS = 180
AGGREGATE_RETENTION_DAYS = 730
AUDIT_RETENTION_DAYS = 1095
RAW_RETENTION = f"原始事件 {RAW_RETENTION_DAYS} 天；汇总 {AGGREGATE_RETENTION_DAYS} 天；注销后置空"


@dataclass(frozen=True)
class EventSpec:
    key: str
    title: str
    trigger: str
    purpose: str
    identity_linked: bool
    retention: str
    props: tuple[str, ...]


EVENTS: dict[str, EventSpec] = {
    spec.key: spec
    for spec in (
        EventSpec(
            "app_launch",
            "小程序启动",
            "会员端冷启动或从后台恢复",
            "统计可用性与启动性能，定位版本级故障",
            False,
            RAW_RETENTION,
            ("scene", "version", "duration_ms"),
        ),
        EventSpec(
            "page_view",
            "页面浏览",
            "进入任一页面并停留超过 1 秒",
            "优化信息架构与页面转化路径",
            False,
            RAW_RETENTION,
            ("route", "referrer_route", "duration_ms"),
        ),
        EventSpec(
            "member_login",
            "会员登录",
            "手机号验证码或企业微信授权登录成功",
            "识别活跃会员、支撑登录风控与账号安全",
            True,
            RAW_RETENTION,
            ("login_method", "is_new_member"),
        ),
        EventSpec(
            "member_profile_view",
            "会员资料查看",
            "打开「我的」或企业资料页",
            "评估资料完整度与会员自助服务使用情况",
            True,
            RAW_RETENTION,
            ("section", "completeness"),
        ),
        EventSpec(
            "space_search",
            "空间检索",
            "提交关键词、区域或容量的检索",
            "优化空间供给匹配与检索排序",
            True,
            RAW_RETENTION,
            ("keyword", "area", "capacity", "result_count"),
        ),
        EventSpec(
            "space_detail_view",
            "空间详情浏览",
            "打开某个空间/工位的详情页",
            "评估空间关注度，指导招商与定价",
            True,
            RAW_RETENTION,
            ("space_id", "price_cent", "source"),
        ),
        EventSpec(
            "booking_submit",
            "预订提交",
            "会员提交场地预订单",
            "跟踪预订转化与订单异常",
            True,
            RAW_RETENTION,
            ("booking_id", "space_id", "amount_cent", "duration_hours"),
        ),
        EventSpec(
            "booking_paid",
            "预订支付成功",
            "预订单支付回调成功",
            "对账、复购分析与收入归因",
            True,
            RAW_RETENTION,
            ("booking_id", "amount_cent", "pay_channel"),
        ),
        EventSpec(
            "resource_match_request",
            "资源对接申请",
            "会员发起产业链资源对接申请",
            "衡量资源对接撮合效率与商机流转",
            True,
            RAW_RETENTION,
            ("demand_tag", "match_id", "industry_code"),
        ),
        EventSpec(
            "business_card_scan",
            "名片扫描",
            "会员使用名片扫描录入联系人",
            "减少手工录入，提升 CRM 建档效率",
            True,
            RAW_RETENTION,
            ("scan_source", "has_phone", "has_email"),
        ),
        EventSpec(
            "knowledge_search",
            "知识库检索",
            "在知识库/SOP 工作台提交检索",
            "优化知识库内容供给与检索质量",
            True,
            RAW_RETENTION,
            ("keyword", "doc_type", "result_count"),
        ),
        EventSpec(
            "sop_task_complete",
            "SOP 任务完成",
            "业务员完成一条 SOP 任务节点",
            "衡量 SOP 执行率与流程卡点",
            True,
            RAW_RETENTION,
            ("sop_id", "node_key", "duration_minutes"),
        ),
        EventSpec(
            "membership_cancel_request",
            "注销申请提交",
            "会员在「我的」提交账号注销申请",
            "驱动注销受理与数据删除流程，留作合规审计",
            True,
            f"原始事件 {RAW_RETENTION_DAYS} 天；操作日志 {AUDIT_RETENTION_DAYS} 天",
            ("request_id", "reason_code"),
        ),
    )
}

EVENT_KEYS: tuple[str, ...] = tuple(EVENTS)


def get_event(key: str) -> EventSpec | None:
    return EVENTS.get(key)


def identity_linked_keys() -> tuple[str, ...]:
    return tuple(k for k, spec in EVENTS.items() if spec.identity_linked)
