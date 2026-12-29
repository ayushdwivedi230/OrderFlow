from decimal import Decimal
from typing import Annotated

from pydantic import Field, StringConstraints

from backend.app.schemas.procurement import StrictInput

Reference = Annotated[str, StringConstraints(strip_whitespace=True, min_length=8, max_length=64)]
Money = Annotated[Decimal, Field(gt=0, max_digits=18, decimal_places=2, allow_inf_nan=False)]


class OfferInput(StrictInput):
    rate: Annotated[Decimal, Field(ge=0, le=100, decimal_places=2, allow_inf_nan=False)]
    fee: Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2, allow_inf_nan=False)] = Decimal("0")


class AcceptOfferInput(StrictInput):
    offer_id: Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{32}$")]


class PaymentInput(StrictInput):
    reference: Reference
    amount: Money
