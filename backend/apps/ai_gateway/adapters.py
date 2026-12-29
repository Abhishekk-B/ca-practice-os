"""Model-agnostic AI provider interfaces, Gemini adapter, and deterministic MockAIProvider."""
import hashlib
import math
import re
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, TypeVar

from django.conf import settings
from pydantic import BaseModel

TModel = TypeVar("TModel", bound=BaseModel)
EMBEDDING_DIMENSIONS = 768


@dataclass(frozen=True)
class OCRPage:
    page_number: int
    text: str
    tables_markdown: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class OCRResult:
    pages: list[OCRPage]
    raw_text: str
    provider: str
    model_name: str
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: int = 0


@dataclass(frozen=True)
class LLMResult:
    parsed: Any
    raw_text: str
    provider: str
    model_name: str
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: int = 0


@dataclass(frozen=True)
class EmbeddingResult:
    vectors: list[list[float]]
    provider: str
    model_name: str
    input_tokens: int = 0
    latency_ms: int = 0


class OCRProvider(ABC):
    """Abstract adapter for layout-aware OCR extraction."""

    @abstractmethod
    def extract_text(
        self,
        *,
        file_bytes: bytes,
        content_type: str,
        filename: str = "",
    ) -> OCRResult:
        """Extract page-preserving text and Markdown tables from binary file bytes."""


class LLMProvider(ABC):
    """Abstract adapter for structured Pydantic and grounded text generation."""

    @abstractmethod
    def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_schema: type[TModel],
    ) -> LLMResult:
        """Generate JSON validated against response_schema."""

    @abstractmethod
    def generate_text(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
    ) -> LLMResult:
        """Generate grounded plain-text / Markdown response."""


class EmbeddingProvider(ABC):
    """Abstract adapter for dense vector embeddings."""

    @abstractmethod
    def embed_texts(self, *, texts: list[str]) -> EmbeddingResult:
        """Return 768-dimensional unit-normalized embedding vectors."""


def _deterministic_text_embedding(text: str, dims: int = EMBEDDING_DIMENSIONS) -> list[float]:
    """
    Create a deterministic 768-d unit vector via signed token hashing so semantically
    overlapping terms yield higher cosine similarity even in offline Mock mode.
    """
    vec = [0.0] * dims
    tokens = re.findall(r"[a-z0-9]{2,}", text.lower()) or ["empty"]
    for tok in tokens:
        digest = hashlib.sha256(tok.encode("utf-8")).digest()
        idx = int.from_bytes(digest[:4], "big") % dims
        sign = 1.0 if (digest[4] % 2 == 0) else -1.0
        vec[idx] += sign
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [round(v / norm, 6) for v in vec]


class MockAIProvider(OCRProvider, LLMProvider, EmbeddingProvider):
    """Deterministic offline provider for local development and pytest suites."""

    provider_name = "mock"
    ocr_model = "mock-ocr-v1"
    llm_model = "mock-llm-v1"
    embedding_model = "mock-embed-768"

    def extract_text(
        self,
        *,
        file_bytes: bytes,
        content_type: str,
        filename: str = "",
    ) -> OCRResult:
        start = time.perf_counter()
        decoded = ""
        try:
            decoded = file_bytes.decode("utf-8").strip()
        except UnicodeDecodeError:
            decoded = ""

        if decoded:
            raw_text = decoded
            pages = [OCRPage(page_number=1, text=decoded)]
        else:
            raw_text = (
                f"Tax Invoice\nVendor: Apex Office Supplies Pvt Ltd\n"
                f"Vendor GSTIN: 27AAACA1234F1Z5\nInvoice No: INV-MOCK-101\n"
                f"Invoice Date: 2026-05-12\nSource File: {filename or 'invoice.pdf'}\n"
                "| Description | HSN | Taxable | CGST | SGST |\n"
                "|---|---|---:|---:|---:|\n"
                "| Consulting Services | 998221 | 10000.00 | 900.00 | 900.00 |\n"
                "Grand Total: 11800.00"
            )
            pages = [OCRPage(page_number=1, text=raw_text)]

        latency_ms = max(1, int((time.perf_counter() - start) * 1000))
        return OCRResult(
            pages=pages,
            raw_text=raw_text,
            provider=self.provider_name,
            model_name=self.ocr_model,
            input_tokens=max(10, len(raw_text) // 4),
            output_tokens=max(10, len(raw_text) // 4),
            latency_ms=latency_ms,
        )

    def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_schema: type[TModel],
    ) -> LLMResult:
        start = time.perf_counter()
        upper_prompt = user_prompt.upper()

        # Deterministic fixtures keyed off prompt content for testability
        grand_total = "11800.00"
        vendor_gstin = "27AAACA1234F1Z5"
        confidence = {"vendor_gstin": 0.98, "invoice_no": 0.99, "grand_total": 0.99}

        if "ARITHMETIC_MISMATCH" in upper_prompt:
            grand_total = "12500.00"
        if "INVALID_GSTIN" in upper_prompt:
            vendor_gstin = "INVALID123"
        if "LOW_CONFIDENCE" in upper_prompt:
            confidence["grand_total"] = 0.52

        gstin_match = re.search(r"VENDOR\s*GSTIN[:\s]+([A-Z0-9]+)", upper_prompt)
        if gstin_match and "INVALID_GSTIN" not in upper_prompt:
            vendor_gstin = gstin_match.group(1)

        inv_match = re.search(r"INVOICE\s*NO[:\s]+([A-Z0-9/-]+)", upper_prompt)
        invoice_no = inv_match.group(1) if inv_match else "INV-MOCK-101"

        candidate_payload = {
            "vendor_name": "Apex Office Supplies Pvt Ltd",
            "vendor_gstin": vendor_gstin,
            "invoice_no": invoice_no,
            "invoice_date": "2026-05-12",
            "taxable_value": "10000.00",
            "cgst": "900.00",
            "sgst": "900.00",
            "igst": "0.00",
            "grand_total": grand_total,
            "line_items": [
                {
                    "description": "Professional Services",
                    "hsn_sac": "998221",
                    "taxable_value": "10000.00",
                    "tax_amount": "1800.00",
                }
            ],
            "confidence_scores": confidence,
        }
        parsed = response_schema.model_validate(candidate_payload)
        raw_json = parsed.model_dump_json()
        latency_ms = max(1, int((time.perf_counter() - start) * 1000))
        return LLMResult(
            parsed=parsed,
            raw_text=raw_json,
            provider=self.provider_name,
            model_name=self.llm_model,
            input_tokens=max(20, len(user_prompt) // 4),
            output_tokens=max(20, len(raw_json) // 4),
            latency_ms=latency_ms,
        )

    def generate_text(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
    ) -> LLMResult:
        start = time.perf_counter()
        question_match = re.search(r"Question:\s*(.+)", user_prompt)
        question_text = question_match.group(1).strip() if question_match else user_prompt
        stopwords = {"what", "is", "the", "are", "for", "and", "under", "this", "that", "with", "from"}
        q_tokens = {
            tok
            for tok in re.findall(r"[a-z0-9]{2,}", question_text.lower())
            if tok not in stopwords
        }

        chunk_blocks = re.findall(
            r"\[Source:\s*([^,\]]+),\s*p\.\s*(\d+)\]\s*([\s\S]*?)(?=\n*\[Source:|\Z)",
            user_prompt,
        )

        best_match: tuple[str, str, str, int] | None = None
        for doc_name, page_no, snippet in chunk_blocks:
            s_tokens = set(re.findall(r"[a-z0-9]{2,}", snippet.lower())) | set(
                re.findall(r"[a-z0-9]{2,}", doc_name.lower())
            )
            overlap = len(q_tokens & s_tokens)
            if best_match is None or overlap > best_match[3]:
                best_match = (doc_name, page_no, snippet, overlap)

        if best_match is None or (q_tokens and best_match[3] == 0):
            answer = (
                "I could not find supporting context in this client's indexed documents "
                "to answer your question."
            )
        else:
            doc_name, page_no, snippet, _ = best_match
            cleaned_snippet = " ".join(snippet.strip().split())[:260]
            answer = f"Based on the client's records [{doc_name}, p. {page_no}]: {cleaned_snippet}"

        latency_ms = max(1, int((time.perf_counter() - start) * 1000))
        return LLMResult(
            parsed=None,
            raw_text=answer,
            provider=self.provider_name,
            model_name=self.llm_model,
            input_tokens=max(15, len(user_prompt) // 4),
            output_tokens=max(10, len(answer) // 4),
            latency_ms=latency_ms,
        )

    def embed_texts(self, *, texts: list[str]) -> EmbeddingResult:
        start = time.perf_counter()
        vectors = [_deterministic_text_embedding(t) for t in texts]
        latency_ms = max(1, int((time.perf_counter() - start) * 1000))
        total_chars = sum(len(t) for t in texts)
        return EmbeddingResult(
            vectors=vectors,
            provider=self.provider_name,
            model_name=self.embedding_model,
            input_tokens=max(1, total_chars // 4),
            latency_ms=latency_ms,
        )


class GeminiProvider(OCRProvider, LLMProvider, EmbeddingProvider):
    """Google Gemini adapter using google-genai SDK with Pydantic structured outputs."""

    provider_name = "gemini"

    def __init__(self) -> None:
        from google import genai  # type: ignore[import-untyped]

        api_key = getattr(settings, "GEMINI_API_KEY", "")
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY is required when AI_PROVIDER=gemini.")
        self._client = genai.Client(api_key=api_key)
        self.llm_model = getattr(settings, "GEMINI_LLM_MODEL", "gemini-2.5-flash")
        self.ocr_model = getattr(settings, "GEMINI_OCR_MODEL", "gemini-2.5-flash")
        self.embedding_model = getattr(settings, "GEMINI_EMBEDDING_MODEL", "text-embedding-004")

    def extract_text(
        self,
        *,
        file_bytes: bytes,
        content_type: str,
        filename: str = "",
    ) -> OCRResult:
        from google.genai import types  # type: ignore[import-untyped]

        start = time.perf_counter()
        prompt = (
            "Extract all text and tables faithfully from this document. "
            "Preserve page breaks with [PAGE N] markers and format tables as Markdown tables."
        )
        response = self._client.models.generate_content(
            model=self.ocr_model,
            contents=[
                types.Part.from_bytes(data=file_bytes, mime_type=content_type),
                prompt,
            ],
        )
        raw_text = response.text or ""
        usage = getattr(response, "usage_metadata", None)
        latency_ms = max(1, int((time.perf_counter() - start) * 1000))
        return OCRResult(
            pages=[OCRPage(page_number=1, text=raw_text)],
            raw_text=raw_text,
            provider=self.provider_name,
            model_name=self.ocr_model,
            input_tokens=int(getattr(usage, "prompt_token_count", 0) or 0),
            output_tokens=int(getattr(usage, "candidates_token_count", 0) or 0),
            latency_ms=latency_ms,
        )

    def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_schema: type[TModel],
    ) -> LLMResult:
        from google.genai import types  # type: ignore[import-untyped]

        start = time.perf_counter()
        response = self._client.models.generate_content(
            model=self.llm_model,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                response_mime_type="application/json",
                response_schema=response_schema,
                temperature=0.0,
            ),
        )
        raw_text = response.text or "{}"
        parsed = response_schema.model_validate_json(raw_text)
        usage = getattr(response, "usage_metadata", None)
        latency_ms = max(1, int((time.perf_counter() - start) * 1000))
        return LLMResult(
            parsed=parsed,
            raw_text=raw_text,
            provider=self.provider_name,
            model_name=self.llm_model,
            input_tokens=int(getattr(usage, "prompt_token_count", 0) or 0),
            output_tokens=int(getattr(usage, "candidates_token_count", 0) or 0),
            latency_ms=latency_ms,
        )

    def generate_text(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
    ) -> LLMResult:
        from google.genai import types  # type: ignore[import-untyped]

        start = time.perf_counter()
        response = self._client.models.generate_content(
            model=self.llm_model,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=0.1,
            ),
        )
        raw_text = response.text or ""
        usage = getattr(response, "usage_metadata", None)
        latency_ms = max(1, int((time.perf_counter() - start) * 1000))
        return LLMResult(
            parsed=None,
            raw_text=raw_text,
            provider=self.provider_name,
            model_name=self.llm_model,
            input_tokens=int(getattr(usage, "prompt_token_count", 0) or 0),
            output_tokens=int(getattr(usage, "candidates_token_count", 0) or 0),
            latency_ms=latency_ms,
        )

    def embed_texts(self, *, texts: list[str]) -> EmbeddingResult:
        from google.genai import types  # type: ignore[import-untyped]

        start = time.perf_counter()
        response = self._client.models.embed_content(
            model=self.embedding_model,
            contents=texts,
            config=types.EmbedContentConfig(output_dimensionality=EMBEDDING_DIMENSIONS),
        )
        vectors = [list(emb.values) for emb in response.embeddings]
        latency_ms = max(1, int((time.perf_counter() - start) * 1000))
        return EmbeddingResult(
            vectors=vectors,
            provider=self.provider_name,
            model_name=self.embedding_model,
            input_tokens=sum(len(t) for t in texts) // 4,
            latency_ms=latency_ms,
        )
