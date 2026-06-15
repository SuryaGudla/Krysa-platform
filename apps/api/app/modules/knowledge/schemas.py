from pydantic import BaseModel, field_validator
from typing import Optional, List, Dict, Any


class CollectionCreate(BaseModel):
    name: str
    description: str = ""

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Collection name is required")
        if len(v) > 100:
            raise ValueError("Collection name must be 100 characters or less")
        return v


class CollectionUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None


class CollectionResponse(BaseModel):
    id: str
    name: str
    description: str
    document_count: int
    chunk_count: int
    created_at: str
    updated_at: str

    class Config:
        from_attributes = True


class DocumentResponse(BaseModel):
    id: str
    collection_id: str
    filename: str
    source_type: str
    source_url: Optional[str]
    file_size: int
    status: str
    error_message: Optional[str]
    chunk_count: int
    page_count: int
    created_at: str
    updated_at: str

    class Config:
        from_attributes = True


class URLCrawlRequest(BaseModel):
    url: str
    max_pages: int = 1  # 1 = single page, >1 = website indexing

    @field_validator("url")
    @classmethod
    def validate_url(cls, v: str) -> str:
        v = v.strip()
        if not v.startswith(("http://", "https://")):
            raise ValueError("URL must start with http:// or https://")
        return v

    @field_validator("max_pages")
    @classmethod
    def validate_max_pages(cls, v: int) -> int:
        if v < 1:
            raise ValueError("max_pages must be at least 1")
        if v > 50:
            raise ValueError("max_pages cannot exceed 50")
        return v


class SearchRequest(BaseModel):
    query: str
    limit: int = 5
    min_score: float = 0.0
    hybrid: bool = False  # Enable hybrid (vector + keyword) search

    @field_validator("query")
    @classmethod
    def validate_query(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Search query is required")
        return v

    @field_validator("limit")
    @classmethod
    def validate_limit(cls, v: int) -> int:
        return max(1, min(20, v))


class SearchResult(BaseModel):
    chunk_id: str
    content: str
    score: float
    document_id: str
    document_name: str
    source_type: str
    source_url: Optional[str]
    chunk_index: int
    page_number: Optional[int]
    section_title: Optional[str]


class SearchResponse(BaseModel):
    results: List[SearchResult]
    query: str
    collection_id: str
    total_results: int


class RAGContextRequest(BaseModel):
    """Request context for RAG-augmented chat."""
    query: str
    collection_ids: List[str]
    limit: int = 5
    min_score: float = 0.3
    include_citations: bool = True


class RAGContextResponse(BaseModel):
    """Context retrieved for RAG augmentation."""
    context_text: str
    citations: List[SearchResult]
    total_chunks_searched: int
