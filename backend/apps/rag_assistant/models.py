"""Client-scoped DocumentChunk model with pgvector HNSW and PostgreSQL tsvector GIN indexes."""
from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.search import SearchVectorField
from django.db import models
from pgvector.django import HnswIndex, VectorField

from apps.ai_gateway.adapters import EMBEDDING_DIMENSIONS
from apps.clients.models import ClientOrganization
from apps.core.models import BaseModel
from apps.documents.models import DocumentVersion


class DocumentChunk(BaseModel):
    """Chunked document text with 768-d pgvector embedding and tsvector FTS."""

    client_org = models.ForeignKey(
        ClientOrganization,
        on_delete=models.CASCADE,
        related_name="document_chunks",
    )
    document_version = models.ForeignKey(
        DocumentVersion,
        on_delete=models.CASCADE,
        related_name="chunks",
    )
    page_number = models.PositiveIntegerField(default=1)
    chunk_index = models.PositiveIntegerField(default=0)
    content = models.TextField()
    embedding = VectorField(dimensions=EMBEDDING_DIMENSIONS)
    search_vector = SearchVectorField(null=True, blank=True)

    class Meta:
        ordering = ["document_version", "page_number", "chunk_index"]
        indexes = [
            models.Index(fields=["client_org", "created_at"]),
            HnswIndex(
                name="rag_chunk_embedding_hnsw_idx",
                fields=["embedding"],
                m=16,
                ef_construction=64,
                opclasses=["vector_cosine_ops"],
            ),
            GinIndex(
                name="rag_chunk_search_vec_gin_idx",
                fields=["search_vector"],
            ),
        ]

    def __str__(self) -> str:
        return f"Chunk {self.chunk_index} (p.{self.page_number}) for {self.client_org_id}"
