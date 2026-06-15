from typing import List
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.modules.auth.router import get_current_user
from app.modules.knowledge.models import KnowledgeCollection, KnowledgeDocument
from app.modules.knowledge.schemas import (
    CollectionCreate, CollectionUpdate, CollectionResponse,
    DocumentResponse, URLCrawlRequest, SearchRequest, SearchResponse, SearchResult,
    RAGContextRequest, RAGContextResponse,
)
from app.modules.knowledge.service import KnowledgeService

router = APIRouter()

ALLOWED_EXTENSIONS = {"pdf", "docx", "txt", "csv"}
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB


def collection_to_response(c: KnowledgeCollection) -> CollectionResponse:
    return CollectionResponse(
        id=c.id,
        name=c.name,
        description=c.description or "",
        document_count=c.document_count or 0,
        chunk_count=c.chunk_count or 0,
        created_at=c.created_at.isoformat() if c.created_at else "",
        updated_at=c.updated_at.isoformat() if c.updated_at else "",
    )


def doc_to_response(d: KnowledgeDocument) -> DocumentResponse:
    return DocumentResponse(
        id=d.id,
        collection_id=d.collection_id,
        filename=d.filename,
        source_type=d.source_type,
        source_url=d.source_url,
        file_size=d.file_size or 0,
        status=d.status,
        error_message=d.error_message,
        chunk_count=d.chunk_count or 0,
        page_count=d.page_count or 0,
        created_at=d.created_at.isoformat() if d.created_at else "",
        updated_at=d.updated_at.isoformat() if d.updated_at else "",
    )


# ─── Collections ───────────────────────────────────────────────────────────────

@router.get("/collections", response_model=List[CollectionResponse])
async def list_collections(
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """List all knowledge collections."""
    collections = await KnowledgeService.list_collections(db, current_user.id)
    return [collection_to_response(c) for c in collections]


@router.post("/collections", response_model=CollectionResponse, status_code=201)
async def create_collection(
    data: CollectionCreate,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Create a new knowledge collection."""
    collection = await KnowledgeService.create_collection(
        db, name=data.name, description=data.description, owner_id=current_user.id
    )
    return collection_to_response(collection)


@router.get("/collections/{collection_id}", response_model=CollectionResponse)
async def get_collection(
    collection_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Get a specific collection."""
    collection = await KnowledgeService.get_collection(db, collection_id, current_user.id)
    if not collection:
        raise HTTPException(status_code=404, detail="Collection not found")
    return collection_to_response(collection)


@router.delete("/collections/{collection_id}")
async def delete_collection(
    collection_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Delete a collection and all its documents."""
    success = await KnowledgeService.delete_collection(db, collection_id, current_user.id)
    if not success:
        raise HTTPException(status_code=404, detail="Collection not found")
    return {"deleted": True, "id": collection_id}


# ─── Document Upload ───────────────────────────────────────────────────────────

@router.post("/collections/{collection_id}/upload", response_model=DocumentResponse, status_code=201)
async def upload_document(
    collection_id: str,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Upload a document (PDF, DOCX, TXT, CSV) to a collection."""
    # Validate file extension
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename is required")
    
    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type: .{ext}. Allowed: {', '.join(ALLOWED_EXTENSIONS)}"
        )

    # Read and validate size
    content = await file.read()
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(status_code=400, detail="File exceeds 50MB limit")
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="File is empty")

    try:
        doc = await KnowledgeService.ingest_file(
            db,
            collection_id=collection_id,
            owner_id=current_user.id,
            filename=file.filename,
            content=content,
            source_type=ext,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return doc_to_response(doc)


# ─── URL Crawling ─────────────────────────────────────────────────────────────

@router.post("/collections/{collection_id}/crawl", response_model=DocumentResponse, status_code=201)
async def crawl_url(
    collection_id: str,
    data: URLCrawlRequest,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Crawl a URL or website and add to collection."""
    try:
        doc = await KnowledgeService.ingest_url(
            db,
            collection_id=collection_id,
            owner_id=current_user.id,
            url=data.url,
            max_pages=data.max_pages,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return doc_to_response(doc)


# ─── Documents ─────────────────────────────────────────────────────────────────

@router.get("/collections/{collection_id}/documents", response_model=List[DocumentResponse])
async def list_documents(
    collection_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """List all documents in a collection."""
    docs = await KnowledgeService.list_documents(db, collection_id, current_user.id)
    return [doc_to_response(d) for d in docs]


@router.delete("/documents/{document_id}")
async def delete_document(
    document_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Delete a document and its chunks."""
    success = await KnowledgeService.delete_document(db, document_id, current_user.id)
    if not success:
        raise HTTPException(status_code=404, detail="Document not found")
    return {"deleted": True, "id": document_id}


# ─── Search ────────────────────────────────────────────────────────────────────

@router.post("/collections/{collection_id}/search", response_model=SearchResponse)
async def search_collection(
    collection_id: str,
    data: SearchRequest,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Semantic search within a collection."""
    results = await KnowledgeService.search(
        db,
        collection_id=collection_id,
        owner_id=current_user.id,
        query=data.query,
        limit=data.limit,
        min_score=data.min_score,
        use_hybrid=data.hybrid,
    )

    search_results = [
        SearchResult(
            chunk_id=r["id"],
            content=r["content"],
            score=r["score"],
            document_id=r["document_id"],
            document_name=r["document_name"],
            source_type=r["source_type"],
            source_url=r.get("source_url"),
            chunk_index=r["chunk_index"],
            page_number=r.get("page_number"),
            section_title=r.get("section_title"),
        )
        for r in results
    ]

    return SearchResponse(
        results=search_results,
        query=data.query,
        collection_id=collection_id,
        total_results=len(search_results),
    )


# ─── RAG Context API ──────────────────────────────────────────────────────────

@router.post("/rag/context", response_model=RAGContextResponse)
async def get_rag_context(
    data: RAGContextRequest,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """
    Retrieve RAG context for chat augmentation.
    Searches across multiple collections and returns formatted context with citations.
    """
    context_text, citations = await KnowledgeService.get_rag_context(
        db,
        owner_id=current_user.id,
        query=data.query,
        collection_ids=data.collection_ids,
        limit=data.limit,
        min_score=data.min_score,
        include_citations=data.include_citations,
    )

    citation_results = [
        SearchResult(
            chunk_id=r["id"],
            content=r["content"],
            score=r["score"],
            document_id=r["document_id"],
            document_name=r["document_name"],
            source_type=r["source_type"],
            source_url=r.get("source_url"),
            chunk_index=r["chunk_index"],
            page_number=r.get("page_number"),
            section_title=r.get("section_title"),
        )
        for r in citations
    ]

    return RAGContextResponse(
        context_text=context_text,
        citations=citation_results,
        total_chunks_searched=len(citations),
    )
