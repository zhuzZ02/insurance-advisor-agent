from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import CurrentUserId
from app.infra.database import get_session
from app.modules.pricing.schemas import PricingTemplateResponse, QuoteRequest, QuoteResponse
from app.modules.pricing.service import PricingService

router = APIRouter(prefix="/api/v1", tags=["pricing"])


def get_service(session: AsyncSession = Depends(get_session)) -> PricingService:
    return PricingService(session)


@router.get("/products/{product_id}/pricing-template", response_model=PricingTemplateResponse)
async def get_template(product_id: int, service: PricingService = Depends(get_service)):
    return await service.get_template(product_id)


@router.post("/products/{product_id}/quotes", response_model=QuoteResponse, status_code=201)
async def create_quote(
    product_id: int, request: QuoteRequest, user_id: CurrentUserId,
    service: PricingService = Depends(get_service),
):
    return await service.create_quote(user_id, product_id, request)


@router.get("/quotes/{quote_id}", response_model=QuoteResponse)
async def get_quote(quote_id: UUID, user_id: CurrentUserId, service: PricingService = Depends(get_service)):
    return await service.get_quote(user_id, quote_id)
