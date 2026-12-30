from typing import Literal

from pydantic import BaseModel, Field


class TicketSeed(BaseModel):
    transactionId: int = Field(gt=0)
    evaluationId: int = Field(gt=0)


class Referral(BaseModel):
    targetDepartment: Literal["CUSTOMER_CARE", "COMPLIANCE"]
    question: str = Field(min_length=3, max_length=2000)


class Answer(BaseModel):
    answer: str = Field(min_length=3, max_length=2000)
    targetDepartment: Literal["CUSTOMER_CARE", "COMPLIANCE"] | None = None
    question: str | None = Field(default=None, max_length=2000)


class Resolution(BaseModel):
    resolution: Literal["CONFIRMED_FRAUD", "FALSE_ALARM"]
    note: str = Field(min_length=3, max_length=2000)
