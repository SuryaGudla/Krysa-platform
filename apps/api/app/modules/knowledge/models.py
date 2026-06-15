from sqlalchemy import Column, String, Boolean, DateTime, Text, JSON, Float, Integer, ForeignKey
from app.core.database import Base
from datetime import datetime
import uuid


class KnowledgeCollection(Base):
    __tablename__ = "knowledge_collections"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String, nullable=False)
    description = Column(Text, default="")
    owner_id = Column(String, ForeignKey("users.id"), nullable=False, index=True)
    
    # Qdrant collection name (auto-generated, unique)
    vector_collection = Column(String, nullable=False, unique=True)
    
    document_count = Column(Integer, default=0)
    chunk_count = Column(Integer, default=0)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class KnowledgeDocument(Base):
    __tablename__ = "knowledge_documents"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    collection_id = Column(String, ForeignKey("knowledge_collections.id"), nullable=False, index=True)
    owner_id = Column(String, ForeignKey("users.id"), nullable=False, index=True)

    # Source info
    filename = Column(String, nullable=False)
    source_type = Column(String, nullable=False)  # pdf, docx, txt, csv, url, website
    source_url = Column(String, nullable=True)  # For URL/website sources
    file_size = Column(Integer, default=0)  # bytes
    
    # Processing
    status = Column(String, default="pending")  # pending, processing, completed, failed
    error_message = Column(Text, nullable=True)
    chunk_count = Column(Integer, default=0)
    page_count = Column(Integer, default=0)

    # Metadata
    metadata_json = Column(JSON, default=dict)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class KnowledgeChunk(Base):
    __tablename__ = "knowledge_chunks"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    document_id = Column(String, ForeignKey("knowledge_documents.id"), nullable=False, index=True)
    collection_id = Column(String, ForeignKey("knowledge_collections.id"), nullable=False, index=True)

    # Content
    content = Column(Text, nullable=False)
    chunk_index = Column(Integer, nullable=False)  # Position in document
    
    # Vector reference
    vector_id = Column(String, nullable=True)  # Point ID in Qdrant

    # Metadata for citations
    page_number = Column(Integer, nullable=True)
    section_title = Column(String, nullable=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)
