from typing import Literal

from pydantic import BaseModel, Field


class OrderItem(BaseModel):
    productId: int = Field(gt=0)
    quantity: int = Field(gt=0, le=1000)


class NewOrder(BaseModel):
    externalId: str = Field(min_length=8, max_length=100)
    companyId: int = Field(gt=0)
    clientId: int = Field(gt=0)
    channel: Literal["WEB", "MOBILE", "POS", "API"]
    paymentMethod: Literal["CARD", "BANK_TRANSFER", "WALLET"]
    countryCode: str = Field(min_length=2, max_length=2)
    deviceId: str | None = Field(default=None, max_length=150)
    items: list[OrderItem] = Field(min_length=1, max_length=30)
