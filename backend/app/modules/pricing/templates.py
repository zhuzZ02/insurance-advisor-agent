from dataclasses import dataclass

from app.modules.pricing.schemas import (
    AccidentParameters, LifeParameters, MedicalParameters, QuoteParameters, TermCriticalParameters,
)


@dataclass(frozen=True)
class PricingTemplate:
    source: str
    parameters: type[QuoteParameters]
    scope: str
    plans: tuple[str, ...] = ()
    payment_years: tuple[int, ...] = ()


TEMPLATES = {
    "demo-accident.pdf": PricingTemplate(
        "demo-accident-v1", AccidentParameters, "一年期保费", plans=("基础计划", "进阶计划"),
    ),
    "demo-medical.pdf": PricingTemplate(
        "demo-medical-v1", MedicalParameters, "按年龄和医保条件计算年交保费",
    ),
    "demo-critical.pdf": PricingTemplate(
        "demo-critical-v1", TermCriticalParameters, "按基本保险金额测算 20 年交保费",
        plans=("1",), payment_years=(20,),
    ),
    "demo-life.pdf": PricingTemplate(
        "demo-life-v1", LifeParameters, "按 5 年交保费换算基本保险金额", payment_years=(5,),
    ),
}
