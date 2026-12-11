"""No-code configuration templates and setup helpers."""
from __future__ import annotations

SCENE_TEMPLATES = [
    {
        "id": "faq",
        "name": "常见问题",
        "description": "回答产品、价格、流程等常见问题",
        "system_prompt": "你是业务助手，请简洁准确地回答用户关于常见问题。",
        "keywords": ["怎么", "多少钱", "流程", "规则"],
    },
    {
        "id": "customer_service",
        "name": "客户服务",
        "description": "处理售后、投诉、人工转接",
        "system_prompt": "你是客服助手，语气友好，必要时引导用户转人工。",
        "keywords": ["客服", "投诉", "退款", "人工"],
    },
    {
        "id": "lead",
        "name": "商机收集",
        "description": "收集客户资料和意向",
        "system_prompt": "你是销售助理，请礼貌收集用户姓名、公司、需求和联系方式。",
        "keywords": ["咨询", "报价", "合作", "联系"],
    },
    {
        "id": "internal_help",
        "name": "内部帮助",
        "description": "回答内部制度与流程问题",
        "system_prompt": "你是内部知识助手，请基于知识库回答，不确定时说明不知道。",
        "keywords": ["制度", "流程", "报销", "考勤"],
    },
]

WIZARD_STEPS = ["bot", "intents", "tasks", "result"]

MAX_INTENTS_PER_BOT = 10
TASK_TYPES = ("chat", "rag")

# Application-level templates. Each template creates a whole ChatBot with its
# own config and a set of intents (scenes), unlike SCENE_TEMPLATES above which
# are per-intent snippets used inside the editor.
APP_TEMPLATES = [
    {
        "id": "customer_service",
        "name": "智能客服助手",
        "description": "处理售前咨询、售后问题与人工转接，适合电商与服务场景",
        "icon": "客",
        "config": {
            "intent_recognition_mode": "single",
            "intent_instructions": "按问题本质分类；涉及退款/投诉时优先归到售后服务。",
            "handoff_enabled": True,
            "handoff_keywords": ["人工", "客服", "投诉"],
            "handoff_wait_time": 60,
            "suggestion_enabled": True,
            "sensitive_input_policy": "block",
            "sensitive_output_policy": "pass",
            "rag_preset": "standard",
        },
        "scenes": [
            {
                "name": "售前咨询", "description": "用户咨询产品规格、价格、优惠与购买方式",
                "task_type": "rag", "system_prompt": "你是售前顾问，基于知识库准确介绍产品与价格。",
            },
            {
                "name": "售后服务", "description": "用户反馈订单问题、申请退款、投诉或要求人工",
                "task_type": "rag", "system_prompt": "你是售后专员，先安抚再解决问题，必要时转人工。",
            },
            {
                "name": "常见问题", "description": "用户询问流程、规则、时间等标准问题",
                "task_type": "chat", "system_prompt": "简洁准确地回答用户的常见问题。",
            },
        ],
    },
    {
        "id": "knowledge_assistant",
        "name": "企业知识助手",
        "description": "基于企业知识库回答制度、流程与文档问题，回答可溯源",
        "icon": "知",
        "config": {
            "intent_recognition_mode": "single",
            "intent_instructions": "内部制度类问题走知识库；闲聊或无关问题走通用回答。",
            "rag_preset": "standard",
            "suggestion_enabled": True,
            "sensitive_input_policy": "block",
            "sensitive_output_policy": "pass",
        },
        "scenes": [
            {
                "name": "制度查询", "description": "用户询问人事、财务、报销等内部制度",
                "task_type": "rag", "system_prompt": "严格基于知识库回答内部制度问题，找不到就说不知道。",
            },
            {
                "name": "流程咨询", "description": "用户询问审批、请假、报销等操作流程",
                "task_type": "rag", "system_prompt": "按知识库中的流程步骤分点回答。",
            },
            {
                "name": "通用问答", "description": "与业务无关的普通聊天或常识问题",
                "task_type": "chat", "system_prompt": "友好简洁地回答用户问题。",
            },
        ],
    },
    {
        "id": "lead_collection",
        "name": "商机收集助手",
        "description": "主动收集客户资料与需求，适合销售线索初步筛选",
        "icon": "商",
        "config": {
            "intent_recognition_mode": "single",
            "intent_instructions": "识别用户合作意向，收集姓名、公司、需求与联系方式。",
            "suggestion_enabled": True,
            "sensitive_input_policy": "mask",
            "sensitive_output_policy": "mask",
        },
        "scenes": [
            {
                "name": "合作咨询", "description": "用户表达合作、报价、采购意向",
                "task_type": "chat", "system_prompt": "你是销售助理，礼貌地收集用户姓名、公司、需求与联系方式。",
            },
            {
                "name": "产品介绍", "description": "用户询问产品能力与应用场景",
                "task_type": "rag", "system_prompt": "基于知识库介绍产品能力，突出与客户需求的匹配点。",
            },
        ],
    },
    {
        "id": "multi_intent_helper",
        "name": "多意图综合助手",
        "description": "一条消息可能包含多个问题，同时识别多个意图并聚合回答",
        "icon": "综",
        "config": {
            "intent_recognition_mode": "multi",
            "aggregation_mode": "primary_with_supplement",
            "intent_instructions": "允许一条消息命中多个意图，分别回答后再整体总结。",
            "suggestion_enabled": True,
            "sensitive_input_policy": "block",
            "sensitive_output_policy": "pass",
            "rag_preset": "deep",
        },
        "scenes": [
            {
                "name": "订单问题", "description": "用户询问订单状态、物流、发货时间",
                "task_type": "rag", "system_prompt": "基于知识库回答订单与物流相关问题。",
            },
            {
                "name": "技术问题", "description": "用户反馈产品故障、报错或使用问题",
                "task_type": "rag", "system_prompt": "给出排查步骤，必要时建议联系技术支持。",
            },
            {
                "name": "一般咨询", "description": "其他普通问题与闲聊",
                "task_type": "chat", "system_prompt": "友好简洁地回答。",
            },
        ],
    },
]


def list_templates() -> list[dict]:
    return SCENE_TEMPLATES


def list_app_templates() -> list[dict]:
    return APP_TEMPLATES


def get_template(template_id: str) -> dict | None:
    return next((t for t in SCENE_TEMPLATES if t["id"] == template_id), None)


def get_app_template(template_id: str) -> dict | None:
    return next((t for t in APP_TEMPLATES if t["id"] == template_id), None)
