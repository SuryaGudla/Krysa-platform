"""PgVector provider — uses PostgreSQL with the pgvector extension."""

from typing import List, Optional, Dict, Any
import json

from app.core.config import settings
from app.core.vectordb.base import VectorDBProvider, VectorSearchResult


class PgVectorProvider(VectorDBProvider):
    """
    PgVector stores vectors in PostgreSQL tables with the pgvector extension.
    Each collection is a separate table with columns: id, vector, payload.
    
    Requires:
    - PostgreSQL with pgvector extension installed
    - database_url pointing to a PostgreSQL database
    """

    name = "pgvector"

    def is_configured(self) -> bool:
        return "postgresql" in settings.database_url

    def _table_name(self, collection_name: str) -> str:
        return f"{settings.pgvector_table_prefix}{collection_name}"

    async def _get_conn(self):
        """Get a raw asyncpg connection for vector operations."""
        import asyncpg
        # Extract connection string (convert SQLAlchemy URL to asyncpg format)
        url = settings.database_url.replace("postgresql+asyncpg://", "postgresql://")
        return await asyncpg.connect(url)

    async def create_collection(self, collection_name: str, vector_size: int) -> bool:
        conn = await self._get_conn()
        try:
            table = self._table_name(collection_name)
            await conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
            await conn.execute(f"""
                CREATE TABLE IF NOT EXISTS {table} (
                    id TEXT PRIMARY KEY,
                    embedding vector({vector_size}),
                    payload JSONB DEFAULT '{{}}'::jsonb,
                    created_at TIMESTAMPTZ DEFAULT NOW()
                )
            """)
            # Create index for fast similarity search
            await conn.execute(f"""
                CREATE INDEX IF NOT EXISTS idx_{table}_embedding
                ON {table} USING ivfflat (embedding vector_cosine_ops)
                WITH (lists = 100)
            """)
            return True
        except Exception:
            return False
        finally:
            await conn.close()

    async def delete_collection(self, collection_name: str) -> bool:
        conn = await self._get_conn()
        try:
            table = self._table_name(collection_name)
            await conn.execute(f"DROP TABLE IF EXISTS {table}")
            return True
        except Exception:
            return False
        finally:
            await conn.close()

    async def list_collections(self) -> List[str]:
        conn = await self._get_conn()
        try:
            prefix = settings.pgvector_table_prefix
            rows = await conn.fetch(f"""
                SELECT table_name FROM information_schema.tables
                WHERE table_schema = 'public' AND table_name LIKE '{prefix}%'
            """)
            return [row["table_name"].replace(prefix, "", 1) for row in rows]
        except Exception:
            return []
        finally:
            await conn.close()

    async def upsert_vectors(
        self,
        collection_name: str,
        ids: List[str],
        vectors: List[List[float]],
        payloads: List[Dict[str, Any]],
    ) -> bool:
        conn = await self._get_conn()
        try:
            table = self._table_name(collection_name)
            for id_, vec, payload in zip(ids, vectors, payloads):
                vec_str = "[" + ",".join(str(v) for v in vec) + "]"
                await conn.execute(f"""
                    INSERT INTO {table} (id, embedding, payload)
                    VALUES ($1, $2::vector, $3::jsonb)
                    ON CONFLICT (id) DO UPDATE
                    SET embedding = EXCLUDED.embedding, payload = EXCLUDED.payload
                """, id_, vec_str, json.dumps(payload))
            return True
        except Exception:
            return False
        finally:
            await conn.close()

    async def delete_vectors(
        self,
        collection_name: str,
        ids: Optional[List[str]] = None,
        filter_payload: Optional[Dict[str, Any]] = None,
    ) -> bool:
        conn = await self._get_conn()
        try:
            table = self._table_name(collection_name)
            if ids:
                await conn.execute(f"DELETE FROM {table} WHERE id = ANY($1)", ids)
            elif filter_payload:
                for key, value in filter_payload.items():
                    await conn.execute(
                        f"DELETE FROM {table} WHERE payload->>'{key}' = $1",
                        str(value),
                    )
            return True
        except Exception:
            return False
        finally:
            await conn.close()

    async def search(
        self,
        collection_name: str,
        query_vector: List[float],
        limit: int = 5,
        min_score: float = 0.0,
        filter_payload: Optional[Dict[str, Any]] = None,
    ) -> List[VectorSearchResult]:
        conn = await self._get_conn()
        try:
            table = self._table_name(collection_name)
            vec_str = "[" + ",".join(str(v) for v in query_vector) + "]"

            # Build WHERE clause for payload filters
            where_clauses = []
            params: List[Any] = [vec_str, limit]
            param_idx = 3

            if filter_payload:
                for key, value in filter_payload.items():
                    where_clauses.append(f"payload->>'{key}' = ${param_idx}")
                    params.append(str(value))
                    param_idx += 1

            where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

            rows = await conn.fetch(f"""
                SELECT id, payload,
                       1 - (embedding <=> $1::vector) AS score
                FROM {table}
                {where_sql}
                ORDER BY embedding <=> $1::vector
                LIMIT $2
            """, *params)

            results = []
            for row in rows:
                score = float(row["score"])
                if score < min_score:
                    continue
                results.append(VectorSearchResult(
                    id=row["id"],
                    score=score,
                    payload=json.loads(row["payload"]) if isinstance(row["payload"], str) else row["payload"],
                ))
            return results
        except Exception:
            return []
        finally:
            await conn.close()

    async def get_collection_info(self, collection_name: str) -> Optional[Dict[str, Any]]:
        conn = await self._get_conn()
        try:
            table = self._table_name(collection_name)
            row = await conn.fetchrow(f"SELECT COUNT(*) as cnt FROM {table}")
            return {
                "name": collection_name,
                "vectors_count": row["cnt"] if row else 0,
                "provider": "pgvector",
            }
        except Exception:
            return None
        finally:
            await conn.close()
