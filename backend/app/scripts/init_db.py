"""初始化数据库，可选加载虚构的产品和费率。"""

import argparse
import asyncio
from decimal import Decimal

from sqlalchemy.dialects.postgresql import insert

from app.common.models import Base
from app.infra.database import AsyncSessionFactory, close_database, engine
from app.modules.chat_threads.models import ChatThread
from app.modules.claims.models import ClaimRecord
from app.modules.human_handoff.models import HandoffRequest
from app.modules.insurance_plan.models import InsurancePlan, InsurancePlanItem, User
from app.modules.orders.models import InsuranceOrder
from app.modules.policies.models import InsurancePolicy
from app.modules.pricing.models import PremiumQuote, PremiumRate
from app.modules.product.models import Product
from app.rag.models import ParentChunk

TABLES = [model.__table__ for model in (
    User, Product, InsurancePlan, InsurancePlanItem, ChatThread, ParentChunk, PremiumRate, PremiumQuote,
    InsuranceOrder, InsurancePolicy, ClaimRecord, HandoffRequest,
)]

# 费率仅用于演示。各产品的 variant 与计价服务使用的查询维度一致。
DEMO_PRODUCTS = (
    (1, "意外险演示产品", "accident", "demo-accident.pdf", {"基础计划": "120.00", "进阶计划": "200.00"}),
    (2, "医疗险演示产品", "medical", "demo-medical.pdf", {"1": "360.00", "0": "540.00"}),
    (3, "重疾险演示产品", "critical_illness", "demo-critical.pdf", {"终身|1|女|20": "11.20", "终身|1|男|20": "12.30"}),
    (4, "寿险演示产品", "life", "demo-life.pdf", {"女|5": "6300.00", "男|5": "6000.00"}),
)


async def seed_demo() -> None:
    async with AsyncSessionFactory.begin() as session:
        await session.execute(insert(User).values(id=1).on_conflict_do_nothing())
        for product_id, name, category, clause_name, rates in DEMO_PRODUCTS:
            premiums = [Decimal(rate) for rate in rates.values()] if category in {"accident", "medical"} else []
            await session.execute(insert(Product).values(
                id=product_id, name=name, category=category, clause_name=clause_name, insurer="演示机构",
                description="用于演示条款检索和报价流程的虚构产品",
                target_group="18–60 周岁", highlights=["演示费率"],
                min_premium=min(premiums, default=None), max_premium=max(premiums, default=None),
            ).on_conflict_do_nothing())
            product = await session.get(Product, product_id)
            if product.clause_name != clause_name:
                raise ValueError("演示产品编号已被占用，请使用独立的演示数据库")
            await session.execute(insert(PremiumRate).values([
                {"product_id": product_id, "variant": variant, "age_min": 18, "age_max": 60, "rate": Decimal(rate)}
                for variant, rate in rates.items()
            ]).on_conflict_do_nothing())


async def main(seed: bool) -> None:
    try:
        async with engine.begin() as connection:
            await connection.run_sync(lambda conn: Base.metadata.create_all(conn, tables=TABLES))
        if seed:
            await seed_demo()
        print("数据库初始化完成")
    finally:
        await close_database()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed-demo", action="store_true", help="加载演示用户、产品及费率")
    asyncio.run(main(parser.parse_args().seed_demo))
