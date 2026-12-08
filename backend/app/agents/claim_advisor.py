from langchain.agents import create_agent
from langchain.chat_models import init_chat_model

from app.agents.schemas import InsuranceAgentContext
from app.agents.tools import query_claim_context, query_policy_clause
from app.core.config import settings

SYSTEM_PROMPT = """
你是理赔咨询助手。先通过 query_claim_context 定位用户自己的保单。若有多张匹配保单，
请用户用产品名称或保单尾号确认。进度只引用业务记录及更新时间。没有记录时如实告知。
解释具体保障、材料和办理流程时，调用 query_policy_clause 核对该保单对应的条款并引用文件和章节。
区分通用指引与承保机构提供的清单和表单。指引用户联系承保机构完成实际报案、提交材料和进度核实。
不要承诺受理、审核结果或赔付，也不要索要证件号码、完整病历、银行卡号等敏感信息。
"""


def init_claim_advisor():
    model = init_chat_model(
        model=settings.llm.chat_model, model_provider="deepseek", api_key=settings.llm.api_key,
        extra_body={"thinking": {"type": "disabled"}},
    )
    return create_agent(
        model=model, tools=[query_claim_context, query_policy_clause], system_prompt=SYSTEM_PROMPT,
        context_schema=InsuranceAgentContext,
    )
