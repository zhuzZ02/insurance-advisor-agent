from datetime import UTC, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import InvalidInputError, NotFoundError
from app.modules.pricing.models import PremiumQuote
from app.modules.pricing.repository import PricingRepository
from app.modules.pricing.schemas import (
    AccidentParameters, CriticalParameters, HospitalParameters, LifeParameters, MedicalParameters,
    PricingTemplateResponse, QuoteRequest, TermCriticalParameters,
)
from app.modules.pricing.templates import TEMPLATES, PricingTemplate
from app.modules.product.service import ProductService


class PricingService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repository = PricingRepository(session)
        self.products = ProductService(session)

    async def _get_template(self, product_id: int) -> PricingTemplate:
        product = await self.products.get_product(product_id)
        template = TEMPLATES.get(product.clause_name)
        if template is None:
            raise NotFoundError("该产品暂无已配置的在线费率")
        return template

    async def get_template(self, product_id: int) -> PricingTemplateResponse:
        template = await self._get_template(product_id)
        return PricingTemplateResponse(
            product_id=product_id, rate_source=template.source,
            parameters_schema=template.parameters.model_json_schema(),
            supported_plans=list(template.plans) or None,
            supported_payment_years=list(template.payment_years) or None,
            scope=template.scope,
        )

    async def create_quote(self, user_id: int, product_id: int, request: QuoteRequest) -> PremiumQuote:
        async with self.session.begin():
            template = await self._get_template(product_id)
            try:
                parameters = template.parameters.model_validate(request.parameters)
            except ValidationError as exc:
                fields = ", ".join(str(error["loc"][0]) for error in exc.errors())
                raise InvalidInputError(f"请按计价模板填写以下字段：{fields}") from exc

            sum_insured = None
            period = "annual"
            factor = Decimal(1)
            match parameters:
                case AccidentParameters(plan=plan):
                    variant = plan
                case HospitalParameters(plan=plan, has_social_insurance=social, deductible=deductible,
                                        family_size=family_size):
                    variant = f"{plan}|{int(social)}"
                    factor = tuple(map(Decimal, ("1", ".95", ".90", ".85")))[min(family_size, 4) - 1]
                    if deductible == 0:
                        factor *= Decimal("2.25" if plan == 1 and social else "1.67")
                case MedicalParameters(has_social_insurance=social):
                    variant = str(int(social))
                case LifeParameters(sex=sex, payment_years=years):
                    variant = f"{sex}|{years}"
                    period = "single" if years == 0 else "annual"
                case TermCriticalParameters(sex=sex, payment_years=years, plan=plan, coverage_term=term):
                    variant = f"{term}|{plan}|{sex}|{years}"
                    sum_insured = parameters.sum_insured
                    factor = sum_insured / 1000
                    period = "single" if years == 0 else "annual"
                case CriticalParameters(sex=sex, payment_years=years, plan=plan):
                    sum_insured = parameters.sum_insured
                    variant = f"{int(sum_insured)}|{plan}|{sex}|{years}"
                    if sum_insured != int(sum_insured):
                        raise InvalidInputError("基本保险金额须匹配费率表金额")
                case _:
                    raise InvalidInputError("该产品暂无可用计价方式")

            rate = await self.repository.find_rate(product_id, variant, parameters.age)
            if rate is None:
                raise InvalidInputError("费率表无匹配记录，请核对年龄、版本和其他测算条件")
            premium = rate * factor
            if isinstance(parameters, LifeParameters):
                premium = parameters.premium
                sum_insured = (rate * premium / 1000).quantize(Decimal(".01"), rounding=ROUND_HALF_UP)

            premium = premium.quantize(Decimal(".01"), rounding=ROUND_HALF_UP)
            if not 0 < premium < Decimal("1000000000000") or (
                sum_insured is not None and not 0 < sum_insured < Decimal("1000000000000")
            ):
                raise InvalidInputError("测算结果超出支持金额范围")
            quote = PremiumQuote(
                user_id=user_id, product_id=product_id, parameters=parameters.model_dump(mode="json"),
                premium=premium, sum_insured=sum_insured, payment_period=period,
                rate_source=template.source, expires_at=datetime.now(UTC) + timedelta(days=1),
            )
            self.repository.add_quote(quote)
        return quote

    async def get_quote(self, user_id: int, quote_id: UUID, *, lock: bool = False) -> PremiumQuote:
        quote = await self.repository.find_owned_quote(quote_id, user_id, lock=lock)
        if quote is None:
            raise NotFoundError("报价不存在")
        return quote
