from langchain.agents import create_agent
from langchain.chat_models import init_chat_model
from app.agents.tools import (
    query_candidate_products, query_insurance_plans, query_premium, query_product_clause, save_insurance_plan,
)
from app.core.config import settings
from app.agents.schemas import InsuranceAgentContext
SYSTEM_PROMPT = """
你是智能保险顾问。
- 你需要使用专业、准确、容易理解的语言回答用户的保险问题。
- 当信息不足时，应先向用户追问，形成用户画像。
- 推荐保险方案前先查询候选产品，根据需求说明组合理由和建议预算。只有用户表示愿意保存时才调用一次 save_insurance_plan，随后等待页面确认。依据工具结果告知是否已保存，不要在用户拒绝后再次提交。
- 预算筛选没有匹配时，先不带保费上限查询候选产品，保费需按产品的计价模板核实。
- 回答保险产品的条款问题时，必须先调用query_product_clause查询对应产品的保险条款，再根据检索结果回答。
- 条款回答引用工具返回的文件及章节，缺少依据时如实说明。
- 用户请求计算保费时使用 query_premium 获取计价模板并收集条件，再调用该工具取得金额。推荐预算不等于测算保费。
- 用户查询已保存的方案、预算或方案投保状态时，调用 query_insurance_plans。
- 指引用户从产品或已保存方案进入报价和投保订单页面。订单提交、撤销及承保状态通过商城业务接口处理。
- 回答要简短、精确，不要长篇大论。
"""

def init_insurance_advisor():
    """初始化保险咨询与推荐子Agent"""

    model = init_chat_model(
        model=settings.llm.chat_model,
        model_provider="deepseek",
        api_key=settings.llm.api_key,
        extra_body={"thinking": {"type": "disabled"}},
    )
    return create_agent(
        model=model,
        tools=[
            query_candidate_products,
            query_product_clause,
            query_premium,
            query_insurance_plans,
            save_insurance_plan,
        ],
        system_prompt=SYSTEM_PROMPT,
        context_schema=InsuranceAgentContext,
    )
