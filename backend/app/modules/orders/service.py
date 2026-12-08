from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, InvalidInputError, NotFoundError
from app.modules.insurance_plan.repository import InsurancePlanRepository
from app.modules.orders.models import InsuranceOrder
from app.modules.orders.repository import OrderRepository
from app.modules.orders.schemas import OrderCreate
from app.modules.pricing.service import PricingService
from app.modules.product.service import ProductService


class OrderService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repository = OrderRepository(session)
        self.pricing = PricingService(session)
        self.plans = InsurancePlanRepository(session)

    async def create_order(self, user_id: int, data: OrderCreate) -> InsuranceOrder:
        async with self.session.begin():
            quote = await self.pricing.get_quote(user_id, data.quote_id, lock=True)
            order = await self.repository.find_by_quote(quote.id)
            if order is not None:
                if order.plan_item_id != data.plan_item_id or order.insured_name != data.insured_name:
                    raise ConflictError("该报价已关联订单")
                return order
            self._check_quote_expiry(quote.expires_at)
            await ProductService(self.session).get_product(quote.product_id)

            if data.plan_item_id is not None:
                item = await self.plans.find_owned_item(data.plan_item_id, user_id)
                if item is None:
                    raise NotFoundError("保险方案产品项不存在")
                if item.product_id != quote.product_id:
                    raise InvalidInputError("报价产品与方案产品项不一致")

            order = InsuranceOrder(
                user_id=user_id, quote_id=quote.id, product_id=quote.product_id,
                plan_item_id=data.plan_item_id, insured_name=data.insured_name, premium=quote.premium,
            )
            self.repository.add(order)
        return order

    async def list_orders(self, user_id: int) -> list[InsuranceOrder]:
        return await self.repository.list_by_user(user_id)

    async def get_order(self, user_id: int, order_id: UUID, *, lock: bool = False) -> InsuranceOrder:
        order = await self.repository.find(order_id, user_id, lock=lock)
        if order is None:
            raise NotFoundError("投保订单不存在")
        return order

    async def submit_order(self, user_id: int, order_id: UUID) -> InsuranceOrder:
        async with self.session.begin():
            order = await self.get_order(user_id, order_id, lock=True)
            if order.status in {"submitted", "processing", "issued"}:
                return order
            if order.status != "draft":
                raise ConflictError("当前订单状态无法提交")
            quote = await self.pricing.get_quote(user_id, order.quote_id)
            self._check_quote_expiry(quote.expires_at)
            await ProductService(self.session).get_product(order.product_id)
            order.status = "submitted"
            await self.update_plan_status(order)
            await self.session.flush()
            await self.session.refresh(order)
        return order

    async def cancel_order(self, user_id: int, order_id: UUID) -> InsuranceOrder:
        async with self.session.begin():
            order = await self.get_order(user_id, order_id, lock=True)
            if order.status == "cancelled":
                return order
            if order.status not in {"draft", "submitted"}:
                raise ConflictError("当前订单状态无法撤销")
            order.status = "cancelled"
            await self.update_plan_status(order)
            await self.session.flush()
            await self.session.refresh(order)
        return order

    async def update_plan_status(self, order: InsuranceOrder) -> None:
        if order.plan_item_id is None:
            return
        item = await self.plans.find_owned_item(order.plan_item_id, order.user_id)
        plan = await self.plans.find_owned(item.plan_id, order.user_id, lock=True)
        await self.session.flush()
        statuses = await self.repository.list_item_statuses(item.id)
        if "issued" in statuses:
            item.status = "insured"
        elif statuses & {"submitted", "processing"}:
            item.status = "applying"
        else:
            item.status = "uninsured"
        items = await self.plans.list_items(plan.id)
        item_statuses = {plan_item.status for plan_item in items}
        if item_statuses == {"insured"}:
            plan.status = "insured"
        elif "insured" in item_statuses:
            plan.status = "partially_insured"
        elif "applying" in item_statuses:
            plan.status = "applying"
        else:
            plan.status = "uninsured"

    @staticmethod
    def _check_quote_expiry(expires_at: datetime) -> None:
        if expires_at <= datetime.now(UTC):
            raise ConflictError("报价已过期，请重新测算")
