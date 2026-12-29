"""Services for client-scoped RAG question answering with citations and audit logs."""
from typing import Any
from uuid import UUID

from django.http import Http404

from apps.accounts.models import User
from apps.ai_gateway.models import AIFeature
from apps.ai_gateway.services import get_ai_provider, log_ai_usage
from apps.audit.services import log_audit_event
from apps.clients.selectors import get_client_org_for_actor

from .selectors import hybrid_search_chunks


def query_client_assistant(
    *,
    actor: User,
    client_org_id: str | UUID,
    question: str,
    top_k: int = 5,
    ip_address: str | None = None,
) -> dict[str, Any]:
    """
    Answer a question grounded strictly in client_org's indexed DocumentChunks.
    Returns {"answer": str, "citations": [{"document_id", "document_name", "page_number"}]}.
    """
    client_org = get_client_org_for_actor(user=actor, client_org_id=client_org_id)
    if client_org is None:
        raise Http404("Client organization not found.")

    provider = get_ai_provider()
    embed_res = provider.embed_texts(texts=[question])
    log_ai_usage(
        client_org=client_org,
        feature=AIFeature.RAG_QA,
        provider=embed_res.provider,
        model_name=embed_res.model_name,
        input_tokens=embed_res.input_tokens,
        output_tokens=0,
        latency_ms=embed_res.latency_ms,
    )

    chunks = hybrid_search_chunks(
        client_org_id=client_org.id,
        query_text=question,
        query_embedding=embed_res.vectors[0],
        limit=top_k,
    )

    if not chunks:
        answer = (
            "I could not find relevant information in this client's indexed documents "
            "to answer your question."
        )
        citations: list[dict[str, Any]] = []
    else:
        context_lines = [
            f"[Source: {c.document_name}, p. {c.page_number}] {c.content}"
            for c in chunks
        ]
        llm_res = provider.generate_text(
            system_prompt=(
                "You are a Chartered Accountant practice assistant. Answer ONLY using the "
                "provided document context and cite every claim inline as [Doc Name, p. X]. "
                "If the context does not contain the answer, state clearly that it is missing."
            ),
            user_prompt=(
                f"Client: {client_org.name}\nQuestion: {question}\n\n"
                f"Context:\n" + "\n\n".join(context_lines)
            ),
        )
        log_ai_usage(
            client_org=client_org,
            feature=AIFeature.RAG_QA,
            provider=llm_res.provider,
            model_name=llm_res.model_name,
            input_tokens=llm_res.input_tokens,
            output_tokens=llm_res.output_tokens,
            latency_ms=llm_res.latency_ms,
        )
        answer = llm_res.raw_text

        if "could not find" in answer.lower():
            citations = []
        else:
            seen_citations: set[tuple[str, int]] = set()
            citations = []
            for chunk in chunks:
                key = (chunk.document_id, chunk.page_number)
                if key not in seen_citations:
                    seen_citations.add(key)
                    citations.append(
                        {
                            "document_id": chunk.document_id,
                            "document_name": chunk.document_name,
                            "page_number": chunk.page_number,
                        }
                    )

    log_audit_event(
        actor=actor,
        action="RAG_ASSISTANT_QUERIED",
        target_type="ClientOrganization",
        target_id=client_org.id,
        client_org_id=client_org.id,
        ip_address=ip_address,
        diff_json={"question_length": len(question), "citation_count": len(citations)},
    )
    return {"answer": answer, "citations": citations}
