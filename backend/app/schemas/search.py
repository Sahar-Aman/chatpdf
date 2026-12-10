from pydantic import BaseModel, Field


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=1000)
    k: int = Field(default=5, ge=1, le=20)


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    k: int = Field(default=5, ge=1, le=20)


class SourceOut(BaseModel):
    n: int
    chunk_id: int
    document_id: int
    filename: str
    position: int
    text: str
    score: float


class AskResponse(BaseModel):
    answer: str
    sources: list[SourceOut]


class SearchHitOut(BaseModel):
    chunk_id: int
    document_id: int
    filename: str
    position: int
    text: str
    score: float
