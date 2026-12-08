from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import CurrentUserId
from app.infra.database import get_session
from app.modules.orders.schemas import OrderCreate, OrderResponse
from app.modules.orders.service import OrderService

router = APIRouter(prefix="/api/v1/orders", tags=["orders"])


def get_service(session: AsyncSession = Depends(get_session)) -> OrderService:
    return OrderService(session)


@router.post("", response_model=OrderResponse, status_code=201)
async def create_order(data: OrderCreate, user_id: CurrentUserId, service: OrderService = Depends(get_service)):
    return await service.create_order(user_id, data)


@router.get("", response_model=list[OrderResponse])
async def list_orders(user_id: CurrentUserId, service: OrderService = Depends(get_service)):
    return await service.list_orders(user_id)


@router.get("/{order_id}", response_model=OrderResponse)
async def get_order(order_id: UUID, user_id: CurrentUserId, service: OrderService = Depends(get_service)):
    return await service.get_order(user_id, order_id)


@router.post("/{order_id}/submit", response_model=OrderResponse)
async def submit_order(order_id: UUID, user_id: CurrentUserId, service: OrderService = Depends(get_service)):
    return await service.submit_order(user_id, order_id)


@router.post("/{order_id}/cancel", response_model=OrderResponse)
async def cancel_order(order_id: UUID, user_id: CurrentUserId, service: OrderService = Depends(get_service)):
    return await service.cancel_order(user_id, order_id)
