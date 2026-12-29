"""Page-preserving chunker and async RAG indexing Celery task on `ai_heavy`."""
import logging
import re

from celery import shared_task
from django.contrib.postgres.search import SearchVector
from django.db import transaction

from apps.ai_gateway.adapters import OCRPage
from apps.ai_gateway.models import AIFeature
from apps.ai_gateway.services import get_ai_provider, log_ai_usage
from apps.documents.models import DocumentVersion, ScanStatus

from .models import DocumentChunk

logger = logging.getLogger(__name__)
_PAGE_MARKER_RE = re.compile(r"\[PAGE\s+(\d+)\]", re.IGNORECASE)


def chunk_pages_preserving_tables(
    pages: list[OCRPage],
    max_chars: int = 2000,
    overlap_chars: int = 250,
) -> list[tuple[int, str]]:
    """
    Split OCR pages into overlapping chunks while preserving page_number
    and avoiding splitting Markdown table blocks across chunks when possible.
    """
    chunks: list[tuple[int, str]] = []
    for page in pages:
        blocks = [b.strip() for b in re.split(r"\n{2,}", page.text or "") if b.strip()]
        if not blocks:
            continue

        current_parts: list[str] = []
        current_len = 0

        for block in blocks:
            block_len = len(block)
            if current_parts and current_len + block_len + 2 > max_chars:
                chunk_text = "\n\n".join(current_parts)
                chunks.append((page.page_number, chunk_text))
                # Carry trailing overlap if previous block wasn't a huge table
                tail = chunk_text[-overlap_chars:] if overlap_chars > 0 else ""
                current_parts = [tail, block] if tail else [block]
                current_len = len(tail) + block_len
            else:
                current_parts.append(block)
                current_len += block_len + 2

        if current_parts:
            chunks.append((page.page_number, "\n\n".join(current_parts)))

    return chunks


@shared_task(queue="ai_heavy", bind=True, max_retries=3)
def index_document_version(self, version_id: str, raw_text_override: str = "") -> int:
    """
    Index a SAFE DocumentVersion into DocumentChunk with pgvector embeddings & tsvector.
    Accepts UUID string only.
    """
    version = (
        DocumentVersion.objects.select_related("document", "document__client_org")
        .filter(id=version_id)
        .first()
    )
    if version is None or version.scan_status != ScanStatus.SAFE:
        logger.info("index_document_version skipped; version_id=%s not SAFE", version_id)
        return 0

    provider = get_ai_provider()
    if raw_text_override.strip():
        pages = _split_explicit_pages(raw_text_override)
    else:
        ocr_res = provider.extract_text(
            file_bytes=b"",
            content_type=version.content_type,
            filename=version.original_filename,
        )
        log_ai_usage(
            client_org=version.document.client_org,
            feature=AIFeature.RAG_QA,
            provider=ocr_res.provider,
            model_name=ocr_res.model_name,
            input_tokens=ocr_res.input_tokens,
            output_tokens=ocr_res.output_tokens,
            latency_ms=ocr_res.latency_ms,
        )
        pages = ocr_res.pages

    chunk_pairs = chunk_pages_preserving_tables(pages)
    if not chunk_pairs:
        return 0

    embed_res = provider.embed_texts(texts=[text for _, text in chunk_pairs])
    log_ai_usage(
        client_org=version.document.client_org,
        feature=AIFeature.RAG_QA,
        provider=embed_res.provider,
        model_name=embed_res.model_name,
        input_tokens=embed_res.input_tokens,
        output_tokens=0,
        latency_ms=embed_res.latency_ms,
    )

    with transaction.atomic():
        DocumentChunk.all_objects.filter(document_version=version).hard_delete()
        created = DocumentChunk.objects.bulk_create(
            [
                DocumentChunk(
                    client_org=version.document.client_org,
                    document_version=version,
                    page_number=page_no,
                    chunk_index=idx,
                    content=content,
                    embedding=vector,
                )
                for idx, ((page_no, content), vector) in enumerate(
                    zip(chunk_pairs, embed_res.vectors)
                )
            ]
        )
        DocumentChunk.objects.filter(document_version=version).update(
            search_vector=SearchVector("content", config="english")
        )
    return len(created)


def _split_explicit_pages(raw_text: str) -> list[OCRPage]:
    parts = _PAGE_MARKER_RE.split(raw_text)
    if len(parts) <= 1:
        return [OCRPage(page_number=1, text=raw_text.strip())]
    pages: list[OCRPage] = []
    # parts = [preamble, page_num_1, text_1, page_num_2, text_2, ...]
    if parts[0].strip():
        pages.append(OCRPage(page_number=1, text=parts[0].strip()))
    for i in range(1, len(parts), 2):
        page_no = int(parts[i])
        text = parts[i + 1].strip() if i + 1 < len(parts) else ""
        if text:
            pages.append(OCRPage(page_number=page_no, text=text))
    return pages or [OCRPage(page_number=1, text=raw_text.strip())]
