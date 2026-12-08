from decimal import Decimal

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.infra.database import get_session
from app.modules.product.schemas import ProductDetailResponse, ProductResponse
from app.modules.product.service import ProductService

router = APIRouter(prefix="/api/v1/products", tags=["products"])


async def get_product_service(
    session: AsyncSession = Depends(get_session),
) -> ProductService:
    return ProductService(session)


@router.get("", response_model=list[ProductResponse])
async def list_products(
    category: str | None = None,
    service: ProductService = Depends(get_product_service),
) -> list[ProductResponse]:
    return await service.list_products(category)


@router.get("/candidates", response_model=list[ProductResponse])
async def list_candidates(
    categories: list[str] = Query(min_length=1),
    premium_min: Decimal | None = None,
    limit_per_category: int = Query(default=5, ge=1, le=50),
    service: ProductService = Depends(get_product_service),
) -> list[ProductResponse]:
    return await service.list_candidates(
        categories=categories,
        premium_min=premium_min,
        limit_per_category=limit_per_category,
    )


@router.get("/{product_id}", response_model=ProductDetailResponse)
async def get_product(
    product_id: int,
    request: Request,
    service: ProductService = Depends(get_product_service),
) -> ProductDetailResponse:
    product = await service.get_product(product_id)
    return ProductDetailResponse(
        **ProductResponse.model_validate(product).model_dump(),
        clause_url=request.url_for("get_product_clause", product_id=product_id).path,
    )


@router.get("/{product_id}/clause", response_class=FileResponse)
async def get_product_clause(
    product_id: int,
    service: ProductService = Depends(get_product_service),
) -> FileResponse:
    path = await service.get_clause_file(product_id)
    return FileResponse(path, media_type="application/pdf", filename=path.name,
                        content_disposition_type="inline")
