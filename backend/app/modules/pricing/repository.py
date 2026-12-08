from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.pricing.models import PremiumQuote, PremiumRate


class PricingRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def find_rate(self, product_id: int, variant: str, age: int) -> Decimal | None:
        return await self.session.scalar(select(PremiumRate.rate).where(
            PremiumRate.product_id == product_id,
            PremiumRate.variant == variant,
            PremiumRate.age_min <= age,
            PremiumRate.age_max >= age,
        ))

    async def find_owned_quote(self, quote_id: UUID, user_id: int, *, lock: bool = False) -> PremiumQuote | None:
        query = select(PremiumQuote).where(
            PremiumQuote.id == quote_id, PremiumQuote.user_id == user_id,
        )
        return await self.session.scalar(query.with_for_update() if lock else query)

    def add_quote(self, quote: PremiumQuote) -> None:
        self.session.add(quote)
