"""Knowledge Base service — orchestrates parsing, chunking, embedding, and search."""

import uuid
from typing import List, Optional, Tuple

from sqlalchemy import select, func, delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.knowledge.models import KnowledgeCollection, KnowledgeDocument, KnowledgeChunk
from app.modules.knowledge.chunking import chunk_text, chunk_with_pages, Chunk
from app.modules.knowledge.parsers import (
    parse_pdf, parse_pdf_pages, parse_docx, parse_txt, parse_csv, parse_url, crawl_website
)
from app.modules.knowledge.vectorstore import (
    store_chunks, delete_document_vectors, delete_collection as delete_qdrant_collection,
    vector_search, hybrid_search,
)
from app.core.reranker import rerank_results


class KnowledgeService:
    """Core knowledge base operations."""

    # ─── Collections ───────────────────────────────────────────────────────────

    @staticmethod
    async def create_collection(db: AsyncSession, name: str, description: str, owner_id: str) -> KnowledgeCollection:
        vector_collection = f"kb_{owner_id[:8]}_{uuid.uuid4().hex[:8]}"
        collection = KnowledgeCollection(
            name=name,
            description=description,
            owner_id=owner_id,
            vector_collection=vector_collection,
        )
        db.add(collection)
        await db.commit()
        await db.refresh(collection)
        return collection

    @staticmethod
    async def list_collections(db: AsyncSession, owner_id: str) -> List[KnowledgeCollection]:
        result = await db.execute(
            select(KnowledgeCollection)
            .where(KnowledgeCollection.owner_id == owner_id)
            .order_by(KnowledgeCollection.updated_at.desc())
        )
        return list(result.scalars().all())

    @staticmethod
    async def get_collection(db: AsyncSession, collection_id: str, owner_id: str) -> Optional[KnowledgeCollection]:
        result = await db.execute(
            select(KnowledgeCollection).where(
                KnowledgeCollection.id == collection_id,
                KnowledgeCollection.owner_id == owner_id,
            )
        )
        return result.scalar_one_or_none()

    @staticmethod
    async def delete_collection(db: AsyncSession, collection_id: str, owner_id: str) -> bool:
        collection = await KnowledgeService.get_collection(db, collection_id, owner_id)
        if not collection:
            return False

        # Delete from Qdrant
        try:
            await delete_qdrant_collection(collection.vector_collection)
        except Exception:
            pass

        # Delete chunks, documents, and collection from DB
        await db.execute(delete(KnowledgeChunk).where(KnowledgeChunk.collection_id == collection_id))
        await db.execute(delete(KnowledgeDocument).where(KnowledgeDocument.collection_id == collection_id))
        await db.delete(collection)
        await db.commit()
        return True

    # ─── Document Ingestion ────────────────────────────────────────────────────

    @staticmethod
    async def ingest_file(
        db: AsyncSession,
        collection_id: str,
        owner_id: str,
        filename: str,
        content: bytes,
        source_type: str,
    ) -> KnowledgeDocument:
        """Ingest a file: parse, chunk, embed, and store."""
        collection = await KnowledgeService.get_collection(db, collection_id, owner_id)
        if not collection:
            raise ValueError("Collection not found")

        # Create document record
        doc = KnowledgeDocument(
            collection_id=collection_id,
            owner_id=owner_id,
            filename=filename,
            source_type=source_type,
            file_size=len(content),
            status="processing",
        )
        db.add(doc)
        await db.commit()
        await db.refresh(doc)

        try:
            # Parse based on type
            chunks: List[Chunk]
            if source_type == "pdf":
                pages = await parse_pdf_pages(content)
                doc.page_count = len(pages)
                chunks = chunk_with_pages(pages)
            elif source_type == "docx":
                text = await parse_docx(content)
                chunks = chunk_text(text, strategy="paragraph")
            elif source_type == "txt":
                text = await parse_txt(content)
                chunks = chunk_text(text, strategy="paragraph")
            elif source_type == "csv":
                text = await parse_csv(content)
                chunks = chunk_text(text, chunk_size=800)
            else:
                raise ValueError(f"Unsupported file type: {source_type}")

            if not chunks:
                doc.status = "failed"
                doc.error_message = "No content could be extracted from the file"
                await db.commit()
                return doc

            # Store in vector DB and save chunk records
            await KnowledgeService._store_chunks(
                db, doc, collection.vector_collection, chunks, filename, source_type
            )

            # Update document and collection counts
            doc.status = "completed"
            doc.chunk_count = len(chunks)
            collection.document_count += 1
            collection.chunk_count += len(chunks)
            await db.commit()

        except Exception as e:
            doc.status = "failed"
            doc.error_message = str(e)[:500]
            await db.commit()

        await db.refresh(doc)
        return doc

    @staticmethod
    async def ingest_url(
        db: AsyncSession,
        collection_id: str,
        owner_id: str,
        url: str,
        max_pages: int = 1,
    ) -> KnowledgeDocument:
        """Ingest a URL or crawl a website."""
        collection = await KnowledgeService.get_collection(db, collection_id, owner_id)
        if not collection:
            raise ValueError("Collection not found")

        source_type = "url" if max_pages <= 1 else "website"
        doc = KnowledgeDocument(
            collection_id=collection_id,
            owner_id=owner_id,
            filename=url,
            source_type=source_type,
            source_url=url,
            status="processing",
        )
        db.add(doc)
        await db.commit()
        await db.refresh(doc)

        try:
            if max_pages <= 1:
                # Single page
                text = await parse_url(url)
                if not text or len(text) < 20:
                    doc.status = "failed"
                    doc.error_message = "No content could be extracted from the URL"
                    await db.commit()
                    return doc

                chunks = chunk_text(text, strategy="paragraph")
                doc.page_count = 1
            else:
                # Website crawl
                pages = await crawl_website(url, max_pages=max_pages)
                if not pages:
                    doc.status = "failed"
                    doc.error_message = "Could not crawl any pages from the URL"
                    await db.commit()
                    return doc

                all_chunks: List[Chunk] = []
                for page_url, page_text in pages:
                    page_chunks = chunk_text(page_text, strategy="paragraph")
                    for c in page_chunks:
                        c.section_title = page_url
                    all_chunks.extend(page_chunks)
                
                # Re-index
                for i, c in enumerate(all_chunks):
                    c.index = i

                chunks = all_chunks
                doc.page_count = len(pages)

            if not chunks:
                doc.status = "failed"
                doc.error_message = "No content extracted"
                await db.commit()
                return doc

            await KnowledgeService._store_chunks(
                db, doc, collection.vector_collection, chunks, url, source_type, source_url=url
            )

            doc.status = "completed"
            doc.chunk_count = len(chunks)
            collection.document_count += 1
            collection.chunk_count += len(chunks)
            await db.commit()

        except Exception as e:
            doc.status = "failed"
            doc.error_message = str(e)[:500]
            await db.commit()

        await db.refresh(doc)
        return doc

    @staticmethod
    async def _store_chunks(
        db: AsyncSession,
        doc: KnowledgeDocument,
        vector_collection: str,
        chunks: List[Chunk],
        document_name: str,
        source_type: str,
        source_url: Optional[str] = None,
    ) -> None:
        """Store chunks in both DB and Qdrant."""
        # Prepare for vector store
        chunk_dicts = [
            {
                "content": c.content,
                "document_id": doc.id,
                "chunk_index": c.index,
                "document_name": document_name,
                "source_type": source_type,
                "source_url": source_url,
                "page_number": c.page_number,
                "section_title": c.section_title,
            }
            for c in chunks
        ]

        # Store in Qdrant
        vector_ids = await store_chunks(vector_collection, chunk_dicts)

        # Save chunk records in DB
        for i, (chunk, vid) in enumerate(zip(chunks, vector_ids)):
            db_chunk = KnowledgeChunk(
                document_id=doc.id,
                collection_id=doc.collection_id,
                content=chunk.content,
                chunk_index=chunk.index,
                vector_id=vid,
                page_number=chunk.page_number,
                section_title=chunk.section_title,
            )
            db.add(db_chunk)

        await db.flush()

    # ─── Document Management ──────────────────────────────────────────────────

    @staticmethod
    async def list_documents(db: AsyncSession, collection_id: str, owner_id: str) -> List[KnowledgeDocument]:
        result = await db.execute(
            select(KnowledgeDocument).where(
                KnowledgeDocument.collection_id == collection_id,
                KnowledgeDocument.owner_id == owner_id,
            ).order_by(KnowledgeDocument.created_at.desc())
        )
        return list(result.scalars().all())

    @staticmethod
    async def delete_document(db: AsyncSession, document_id: str, owner_id: str) -> bool:
        result = await db.execute(
            select(KnowledgeDocument).where(
                KnowledgeDocument.id == document_id,
                KnowledgeDocument.owner_id == owner_id,
            )
        )
        doc = result.scalar_one_or_none()
        if not doc:
            return False

        # Get collection for vector deletion
        collection = await db.get(KnowledgeCollection, doc.collection_id)
        if collection:
            try:
                await delete_document_vectors(collection.vector_collection, document_id)
            except Exception:
                pass
            collection.document_count = max(0, collection.document_count - 1)
            collection.chunk_count = max(0, collection.chunk_count - doc.chunk_count)

        # Delete chunks and document
        await db.execute(delete(KnowledgeChunk).where(KnowledgeChunk.document_id == document_id))
        await db.delete(doc)
        await db.commit()
        return True

    # ─── Search ────────────────────────────────────────────────────────────────

    @staticmethod
    async def search(
        db: AsyncSession,
        collection_id: str,
        owner_id: str,
        query: str,
        limit: int = 5,
        min_score: float = 0.0,
        use_hybrid: bool = False,
    ) -> List[dict]:
        """Search a collection semantically with optional reranking."""
        collection = await KnowledgeService.get_collection(db, collection_id, owner_id)
        if not collection:
            return []

        # Fetch more results than needed so reranker has a good pool
        fetch_limit = limit * 3

        if use_hybrid:
            results = await hybrid_search(
                collection.vector_collection, query, limit=fetch_limit, min_score=min_score
            )
        else:
            results = await vector_search(
                collection.vector_collection, query, limit=fetch_limit, min_score=min_score
            )

        # Rerank results using OpenRouter reranker
        if results:
            results = await rerank_results(query, results, top_n=limit)

        return results[:limit]

    @staticmethod
    async def get_rag_context(
        db: AsyncSession,
        owner_id: str,
        query: str,
        collection_ids: List[str],
        limit: int = 5,
        min_score: float = 0.3,
        include_citations: bool = True,
    ) -> Tuple[str, List[dict]]:
        """
        Retrieve RAG context from multiple collections.
        Uses reranking for better relevance ordering.
        Returns (context_text, citations).
        """
        all_results: List[dict] = []

        for cid in collection_ids:
            results = await KnowledgeService.search(
                db, cid, owner_id, query, limit=limit, min_score=min_score
            )
            all_results.extend(results)

        # Rerank merged results across all collections
        if len(all_results) > limit:
            all_results = await rerank_results(query, all_results, top_n=limit)

        top_results = all_results[:limit]

        if not top_results:
            return "", []

        # Build context string with citation markers
        context_parts: List[str] = []
        for i, r in enumerate(top_results, 1):
            source = r.get("document_name", "Unknown")
            if r.get("page_number"):
                source += f" (page {r['page_number']})"
            context_parts.append(f"[{i}] {r['content']}\n— Source: {source}")

        context_text = "\n\n".join(context_parts)
        return context_text, top_results
