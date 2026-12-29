"""Hybrid pgvector + tsvector retrieval with strict SQL client_org_id isolation and RRF."""
from dataclasses import dataclass
from uuid import UUID

from django.db import connection, transaction

from apps.documents.models import Document, DocumentVersion

from .models import DocumentChunk


@dataclass(frozen=True)
class RetrievedChunk:
    chunk_id: str
    document_id: str
    document_name: str
    page_number: int
    content: str
    rrf_score: float


def hybrid_search_chunks(
    *,
    client_org_id: str | UUID,
    query_text: str,
    query_embedding: list[float],
    limit: int = 5,
) -> list[RetrievedChunk]:
    """
    Execute hybrid retrieval in PostgreSQL using two CTE branches:
      1. pgvector cosine distance (<=>) filtered strictly by WHERE client_org_id = %s
      2. tsvector full-text search filtered strictly by WHERE client_org_id = %s
    Merges via Reciprocal Rank Fusion (RRF, k=60) after setting
    `SET LOCAL hnsw.iterative_scan = relaxed_order` inside the transaction.
    """
    vec_literal = "[" + ",".join(f"{float(v):.6f}" for v in query_embedding) + "]"
    client_id_str = str(client_org_id)
    chunk_table = DocumentChunk._meta.db_table
    ver_table = DocumentVersion._meta.db_table
    doc_table = Document._meta.db_table
    candidate_limit = max(20, limit * 4)

    sql = f"""
        WITH vector_ranked AS (
            SELECT
                dc.id,
                ROW_NUMBER() OVER (ORDER BY dc.embedding <=> %s::vector ASC) AS v_rank
            FROM {chunk_table} dc
            WHERE dc.client_org_id = %s
              AND dc.is_deleted = FALSE
              AND (dc.embedding <=> %s::vector) <= 0.85
            ORDER BY dc.embedding <=> %s::vector ASC
            LIMIT %s
        ),
        fts_ranked AS (
            SELECT
                dc.id,
                ROW_NUMBER() OVER (
                    ORDER BY ts_rank_cd(dc.search_vector, plainto_tsquery('english', %s)) DESC
                ) AS f_rank
            FROM {chunk_table} dc
            WHERE dc.client_org_id = %s
              AND dc.is_deleted = FALSE
              AND dc.search_vector @@ plainto_tsquery('english', %s)
            ORDER BY ts_rank_cd(dc.search_vector, plainto_tsquery('english', %s)) DESC
            LIMIT %s
        ),
        combined AS (
            SELECT
                COALESCE(v.id, f.id) AS chunk_id,
                (
                    COALESCE(1.0 / (60.0 + v.v_rank), 0.0) +
                    COALESCE(1.0 / (60.0 + f.f_rank), 0.0)
                ) AS rrf_score
            FROM vector_ranked v
            FULL OUTER JOIN fts_ranked f ON v.id = f.id
        )
        SELECT
            dc.id::text,
            doc.id::text,
            doc.title,
            dc.page_number,
            dc.content,
            c.rrf_score::float
        FROM combined c
        INNER JOIN {chunk_table} dc ON dc.id = c.chunk_id
        INNER JOIN {ver_table} dv ON dv.id = dc.document_version_id
        INNER JOIN {doc_table} doc ON doc.id = dv.document_id
        WHERE dc.client_org_id = %s
          AND dc.is_deleted = FALSE
        ORDER BY c.rrf_score DESC
        LIMIT %s
    """

    params = [
        vec_literal,
        client_id_str,
        vec_literal,
        vec_literal,
        candidate_limit,
        query_text,
        client_id_str,
        query_text,
        query_text,
        candidate_limit,
        client_id_str,
        limit,
    ]

    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute("SET LOCAL hnsw.iterative_scan = relaxed_order")
            cursor.execute(sql, params)
            rows = cursor.fetchall()

    return [
        RetrievedChunk(
            chunk_id=row[0],
            document_id=row[1],
            document_name=row[2],
            page_number=int(row[3]),
            content=row[4],
            rrf_score=float(row[5]),
        )
        for row in rows
    ]
