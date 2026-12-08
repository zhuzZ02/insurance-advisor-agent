from decimal import Decimal
from typing import Any
from uuid import NAMESPACE_URL, UUID, uuid5

from langchain.tools import ToolRuntime, tool
from langgraph.types import interrupt

from app.agents.schemas import InsuranceAgentContext
from app.core.exceptions import ApplicationError
from app.infra.database import AsyncSessionFactory
from app.modules.claims.schemas import ClaimResponse
from app.modules.claims.service import ClaimService
from app.modules.insurance_plan.schemas import InsurancePlanCreate, InsurancePlanResponse
from app.modules.insurance_plan.service import InsurancePlanService
from app.modules.policies.schemas import PolicyResponse
from app.modules.policies.service import PolicyService
from app.modules.pricing.schemas import QuoteRequest, QuoteResponse
from app.modules.pricing.service import PricingService
from app.modules.product.schemas import ProductResponse
from app.modules.product.service import ProductService


@tool
async def query_candidate_products(
    categories: list[str], premium_min: Decimal | None = None, limit_per_category: int = 5,
) -> list[dict] | str:
    """根据险种和最低保费上限查询候选产品。险种为 medical、critical_illness、life 或 accident。"""
    async with AsyncSessionFactory() as session:
        try:
            products = await ProductService(session).list_candidates(categories, premium_min, limit_per_category)
        except ApplicationError as exc:
            return exc.message
    return [ProductResponse.model_validate(product).model_dump(mode="json") for product in products]


@tool
async def query_premium(
    product_id: int, runtime: ToolRuntime[InsuranceAgentContext], parameters: dict[str, Any] | None = None,
) -> dict:
    """查询指定产品计价模板，或在用户请求测算且条件齐全时以 parameters 创建报价。"""
    async with AsyncSessionFactory() as session:
        service = PricingService(session)
        try:
            if parameters is None:
                return (await service.get_template(product_id)).model_dump(mode="json")
            quote = await service.create_quote(runtime.context.user_id, product_id, QuoteRequest(parameters=parameters))
            return QuoteResponse.model_validate(quote).model_dump(mode="json")
        except ApplicationError as exc:
            return {"message": exc.message}


@tool
async def query_insurance_plans(
    runtime: ToolRuntime[InsuranceAgentContext], plan_id: UUID | None = None,
) -> dict:
    """查询当前用户保存的保险方案。可按方案 ID 查看产品明细、预算和投保状态。"""
    user_id = runtime.context.user_id
    async with AsyncSessionFactory() as session:
        service = InsurancePlanService(session)
        if plan_id is None:
            plans = await service.list_plans(user_id)
            return {"plans": [InsurancePlanResponse.model_validate(plan).model_dump(mode="json") for plan in plans]}
        try:
            return (await service.get_plan(user_id, plan_id)).model_dump(mode="json")
        except ApplicationError as exc:
            return {"message": exc.message}


@tool
async def save_insurance_plan(plan: InsurancePlanCreate, runtime: ToolRuntime[InsuranceAgentContext]) -> dict:
    """用户表示愿意保存时提交方案确认卡片，只有用户批准后才写入保险方案。"""
    async with AsyncSessionFactory() as session:
        try:
            plan_for_review = await InsurancePlanService(session).confirmed_product_data(plan)
        except ApplicationError as exc:
            return {"message": exc.message}

    decision = interrupt({"type": "insurance_plan_confirmation", "plan": plan_for_review.model_dump(mode="json")})
    if decision != "approve":
        return {"message": "用户已拒绝保存，方案未写入"}

    # 工具成功写入后即使检查点保存失败，重放也只返回同一个方案。
    context = runtime.context
    plan_id = uuid5(NAMESPACE_URL, f"insurance-plan/{context.user_id}/{context.thread_id}/{runtime.tool_call_id}")
    async with AsyncSessionFactory() as session:
        try:
            await InsurancePlanService(session).create_plan(context.user_id, plan, plan_id)
        except ApplicationError as exc:
            return {"message": exc.message}
    return {"plan_id": str(plan_id), "message": "保险方案保存成功"}


async def _clause_sources(
    query: str, product_id: int, k: int, runtime: ToolRuntime[InsuranceAgentContext],
) -> tuple[str, dict]:
    from app.rag import get_retriever

    chunks = await get_retriever().retrieve(query, min(max(k, 1), 5), product_id)
    sources = [
        {
            "id": str(chunk.id), "product_id": product_id, "clause_name": chunk.clause_name,
            "section_path": chunk.section_path, "content": chunk.content,
            "clause_url": f"/api/v1/products/{product_id}/clause",
        }
        for chunk in chunks
    ]
    if not sources:
        return "没有查询到相关保险条款。", {"sources": []}
    runtime.stream_writer({"type": "clause_sources", "sources": sources})
    content = "\n\n".join(
        f"文件：{source['clause_name']}\n章节：{' > '.join(source['section_path'])}\n内容：{source['content']}"
        for source in sources
    )
    return content, {"sources": sources}


@tool(response_format="content_and_artifact")
async def query_product_clause(
    query: str, product_id: int, runtime: ToolRuntime[InsuranceAgentContext], k: int = 3,
) -> tuple[str, dict]:
    """按商城产品 ID 搜索指定产品的主条款，返回完整章节和可追溯引用。"""
    async with AsyncSessionFactory() as session:
        try:
            await ProductService(session).get_product(product_id)
        except ApplicationError as exc:
            return exc.message, {"sources": []}
    return await _clause_sources(query, product_id, k, runtime)


@tool
async def query_claim_context(
    runtime: ToolRuntime[InsuranceAgentContext], policy_id: UUID | None = None, claim_id: UUID | None = None,
) -> dict:
    """查询当前用户自己的保单、理赔进度和办理指引。无 ID 时返回保单列表以便定位。"""
    user_id = runtime.context.user_id
    async with AsyncSessionFactory() as session:
        policies = PolicyService(session)
        claims = ClaimService(session)
        try:
            if claim_id is not None:
                claim = await claims.get_claim(user_id, claim_id)
                if policy_id is not None and policy_id != claim.policy_id:
                    return {"message": "理赔记录与所选保单不一致"}
                policy_id = claim.policy_id
            if policy_id is None:
                return {"policies": [{"id": str(policy.id), "product_name": policy.product_name,
                                      "policy_number_suffix": policy.policy_number[-4:], "status": policy.status}
                                     for policy in await policies.list_policies(user_id)]}
            policy = await policies.get_policy(user_id, policy_id)
            records = [claim] if claim_id is not None else await claims.list_claims(user_id, policy_id)
            guide = await claims.get_guide(user_id, policy_id)
        except ApplicationError as exc:
            return {"message": exc.message}
    return {
        "policy": PolicyResponse.model_validate(policy).model_dump(
            mode="json", exclude={"insured_name", "policy_number", "claim_guidance"},
        ),
        "claims": [ClaimResponse.model_validate(record).model_dump(mode="json") for record in records],
        "guide": guide.model_dump(mode="json"),
    }


@tool(response_format="content_and_artifact")
async def query_policy_clause(
    query: str, policy_id: UUID, runtime: ToolRuntime[InsuranceAgentContext], k: int = 3,
) -> tuple[str, dict]:
    """根据用户持有的保单定位产品，搜索理赔材料、责任或办理流程相关条款。"""
    async with AsyncSessionFactory() as session:
        try:
            policy = await PolicyService(session).get_policy(runtime.context.user_id, policy_id)
        except ApplicationError as exc:
            return exc.message, {"sources": []}
    return await _clause_sources(query, policy.product_id, k, runtime)
