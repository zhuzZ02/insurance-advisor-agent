from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.modules.orders.repository import OrderRepository
from app.modules.orders.service import OrderService
from app.modules.policies.models import InsurancePolicy
from app.modules.policies.repository import PolicyRepository
from app.modules.policies.schemas import OrderResultRecord
from app.modules.product.service import ProductService


class PolicyService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repository = PolicyRepository(session)

    async def list_policies(self, user_id: int) -> list[InsurancePolicy]:
        return await self.repository.list_by_user(user_id)

    async def get_policy(self, user_id: int, policy_id: UUID) -> InsurancePolicy:
        policy = await self.repository.find_owned(policy_id, user_id)
        if policy is None:
            raise NotFoundError("保单不存在")
        return policy

    async def record_order_result(self, record: OrderResultRecord) -> InsurancePolicy | None:
        """导入承保机构确认的结果，并在同一事务内更新方案投保状态。"""
        async with self.session.begin():
            order = await OrderRepository(self.session).find(record.order_id, lock=True)
            if order is None:
                raise NotFoundError("投保订单不存在")
            if order.status not in {"submitted", "processing", record.status}:
                raise ConflictError("当前订单状态不接受此承保结果")
            if order.insurer_reference not in {None, record.insurer_reference}:
                raise ConflictError("承保机构业务编号与订单记录不一致")
            order.status = record.status
            order.insurer_reference = record.insurer_reference

            policy = None
            if record.policy is not None:
                data = record.policy
                policy = await self.repository.find_by_order(order.id)
                if policy is None:
                    product = await ProductService(self.session).get_product(order.product_id, active_only=False)
                    policy = InsurancePolicy(
                        user_id=order.user_id, order_id=order.id, product_id=product.id,
                        product_name=product.name, insurer=product.insurer, insured_name=order.insured_name,
                        policy_number=data.policy_number,
                    )
                    self.repository.add(policy)
                elif policy.policy_number != data.policy_number:
                    raise ConflictError("保单号与订单已有保单不一致")
                policy.coverage_start = data.coverage_start
                policy.coverage_end = data.coverage_end
                policy.status = data.status
                if data.claim_guidance is not None:
                    policy.claim_guidance = data.claim_guidance.model_dump(mode="json")

            await OrderService(self.session).update_plan_status(order)
        return policy
