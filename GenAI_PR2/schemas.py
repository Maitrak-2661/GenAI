"""Pydantic models: every tool's output is validated against one of these."""
from typing import List, Literal, Optional
from pydantic import BaseModel, Field, field_validator, model_validator


class Notes(BaseModel):
    title: str
    summary: str
    action_items: List[str]


class Sentiment(BaseModel):
    label: Literal["positive", "neutral", "negative", "mixed"]
    confidence: float = Field(ge=0, le=1)
    reasons: List[str] = Field(min_length=1)


class ReplyOptions(BaseModel):
    incoming_sentiment: Sentiment
    replies: List[str] = Field(min_length=3, max_length=3)


class Dataset(BaseModel):
    rows: List[dict] = Field(min_length=1)


class MCQ(BaseModel):
    question: str
    options: List[str] = Field(min_length=4, max_length=4)
    correct_index: int = Field(ge=0, le=3)
    explanation: str

    @field_validator("options")
    @classmethod
    def unique_options(cls, v):
        if len({o.strip().lower() for o in v}) != 4:
            raise ValueError("the 4 options must be different")
        return v


class Quiz(BaseModel):
    questions: List[MCQ] = Field(min_length=1)


class Scene(BaseModel):
    title: str
    narration: str
    action: str = Field(description="what the picture shows")


class Story(BaseModel):
    title: str
    character_description: str = Field(min_length=20)
    scenes: List[Scene] = Field(min_length=3, max_length=4)


class LineItem(BaseModel):
    description: str
    quantity: float = Field(gt=0)
    unit_price: float
    amount: float


class Invoice(BaseModel):
    vendor: str
    number: str
    date: str = Field(description="YYYY-MM-DD")
    currency: str
    line_items: List[LineItem] = Field(min_length=1)
    subtotal: float
    tax: float
    total: float

    def problems(self) -> List[str]:
        """Arithmetic checks. Not a validator, so a wrong invoice is FLAGGED, not 'fixed'."""
        issues = []
        lines = sum(i.amount for i in self.line_items)
        if abs(lines - self.subtotal) > 0.01:
            issues.append(f"lines add to {lines:.2f} but subtotal is {self.subtotal:.2f}")
        if abs(self.subtotal + self.tax - self.total) > 0.01:
            issues.append("subtotal + tax does not equal total")
        return issues
