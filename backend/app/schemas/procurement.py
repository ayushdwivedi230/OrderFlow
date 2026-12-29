from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator


class StrictInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class OrganizationInput(StrictInput):
    kind: Literal["buyer", "supplier", "financier"]


class LineInput(StrictInput):
    sku: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    quantity: Annotated[int, Field(gt=0, le=100000, strict=True)]
    unit_price: Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=2, allow_inf_nan=False)]
    tax_percent: Annotated[Decimal, Field(ge=0, le=100, decimal_places=2, allow_inf_nan=False)] = Decimal("0")
    discount_percent: Annotated[Decimal, Field(ge=0, le=100, decimal_places=2, allow_inf_nan=False)] = Decimal("0")


class PurchaseInput(StrictInput):
    supplier_id: Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{32}$")]
    delivery_address: Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=500)]
    payment_terms_days: Annotated[int, Field(ge=0, le=180, strict=True)]
    items: Annotated[list[LineInput], Field(min_length=1, max_length=50)]

    @model_validator(mode="after")
    def unique_skus(self):
        if len({line.sku for line in self.items}) != len(self.items):
            raise ValueError("Each SKU must be unique")
        return self


class TransitionInput(StrictInput):
    action: Literal["submit", "accept", "reject", "cancel"]
    comment: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] = ""


class ShipmentLineInput(StrictInput):
    item_id: Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{32}$")]
    quantity: Annotated[int, Field(gt=0, le=100000, strict=True)]


class ShipmentInput(StrictInput):
    reference: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=64)]
    items: Annotated[list[ShipmentLineInput], Field(min_length=1, max_length=50)]

    @model_validator(mode="after")
    def unique_items(self):
        if len({line.item_id for line in self.items}) != len(self.items):
            raise ValueError("Shipment items must be unique")
        return self


class InvoiceLineInput(StrictInput):
    item_id: Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{32}$")]
    quantity: Annotated[int, Field(gt=0, le=100000, strict=True)]
    unit_price: Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=2, allow_inf_nan=False)]
    tax_percent: Annotated[Decimal, Field(ge=0, le=100, decimal_places=2, allow_inf_nan=False)]
    discount_percent: Annotated[Decimal, Field(ge=0, le=100, decimal_places=2, allow_inf_nan=False)]


class InvoiceInput(StrictInput):
    reference: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=64)]
    items: Annotated[list[InvoiceLineInput], Field(min_length=1, max_length=50)]

    @model_validator(mode="after")
    def unique_items(self):
        if len({line.item_id for line in self.items}) != len(self.items):
            raise ValueError("Invoice items must be unique")
        return self


class ApprovalInput(StrictInput):
    action: Literal["approve", "reject"]
    comment: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] = ""
