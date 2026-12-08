from app.agents.chitchat import init_chitchat_agent
from app.agents.claim_advisor import init_claim_advisor
from app.agents.insurance_advisor import init_insurance_advisor
from langchain_core.messages import AIMessage, BaseMessage
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from langgraph.types import Command
from .intent_router import intent_router
from app.agents.schemas import (
    InsuranceAgentState,
    InsuranceAgentContext,
    Intent
)
from app.infra.database import AsyncSessionFactory
from app.modules.human_handoff.service import HandoffService


# 一、定义节点

# 1.路由节点
async def route_node(state: InsuranceAgentState) -> Command[Intent]:
    """根据本轮输入和历史上下文选择工作流。"""
    # 1.获取active_workflow，也就是上一轮会话的工作流
    previous_workflow = state.get("active_workflow", "")
    # 2.获取上轮AI消息
    previous_ai_message = find_previous_ai_message(state['messages'])
    # 3.拼接上下文
    context = f"上轮对话工作流:{previous_workflow}\n上轮对话AI回复:{previous_ai_message}"
    # 4.意图识别
    result = await intent_router.route(state['messages'][-1].text, context)

    # 4.1.返回str，说明是寒暄，直接返回固定回复，跳至END
    if isinstance(result, str):
        return Command(
            update={
                "messages": [AIMessage(content=result)],
                "previous_workflow": previous_workflow,
                "active_workflow": "chitchat",
            },
            goto=END,
        )

    # 4.2.返回RouteResult，记录上轮工作流、本轮工作流
    return Command(
        update={
            "previous_workflow": previous_workflow,
            "active_workflow": result.intent
        },
        goto=result.intent,
    )

def find_previous_ai_message(messages: list[BaseMessage]) -> str:
    """查找本轮用户消息之前最近一条可展示的AI回复"""

    for message in reversed(messages[:-1]):
        # 跳过非AIMessage
        if not isinstance(message, AIMessage):
            continue
        # 跳过工具消息
        if message.tool_calls:
            continue
        # 如果是正常AIMessage，直接返回
        if message.text:
            return message.text
    # 如果是空消息
    return ""

async def human_handoff_node(state: InsuranceAgentState, runtime: Runtime[InsuranceAgentContext]) -> dict:
    message = state["messages"][-1]
    context = runtime.context
    async with AsyncSessionFactory() as session:
        request = await HandoffService(session).create(context.user_id, context.thread_id, message.id, message.text)
    runtime.stream_writer({"type": "human_handoff", "request_id": str(request.id), "status": request.status})
    return {"messages": [AIMessage(f"人工客服请求已提交，编号 {request.id}。你可以在人工客服请求列表查看处理进度。")]}


# 6.fallback节点
def fallback_node(state: InsuranceAgentState) -> dict:
    return {"messages": [AIMessage("请告诉我想咨询的保险产品、方案需求，或需要查询的保单和理赔事项。")]}

# 二、定义主Graph
def init_insurance_orchestrator(
    checkpointer: AsyncPostgresSaver,
):
    """初始化保险顾问主Graph"""

    builder = StateGraph(InsuranceAgentState, context_schema=InsuranceAgentContext)
    builder.add_node("route", route_node)
    builder.add_node("chitchat", init_chitchat_agent())
    builder.add_node("recommendation_plan", init_insurance_advisor())
    builder.add_node("claim", init_claim_advisor())
    builder.add_node("human_handoff", human_handoff_node)
    builder.add_node("fallback", fallback_node)

    builder.add_edge(START, "route")
    builder.add_edge("chitchat", END)
    builder.add_edge("recommendation_plan", END)
    builder.add_edge("claim", END)
    builder.add_edge("human_handoff", END)
    builder.add_edge("fallback", END)

    return builder.compile(checkpointer=checkpointer)
