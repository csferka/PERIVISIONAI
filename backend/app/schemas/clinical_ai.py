import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.models.enums import DocumentType


class TranscriptionOut(BaseModel):
    text: str
    suggested_symptom_ids: list[uuid.UUID]


class DocumentQuestionIn(BaseModel):
    question: str = Field(min_length=3, max_length=600)
    document_ids: list[uuid.UUID] = Field(min_length=1, max_length=2)
    history: list["DocumentTurn"] = Field(default_factory=list, max_length=6)


class DocumentTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=1500)


class DocumentSourceOut(BaseModel):
    number: int
    id: uuid.UUID
    doc_type: DocumentType
    uploaded_at: datetime


class DocumentAnswerOut(BaseModel):
    answer: str
    sources: list[DocumentSourceOut]
