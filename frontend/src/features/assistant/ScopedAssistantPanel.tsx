import { useMutation } from "@tanstack/react-query";
import { AlertCircle, BookOpen, Bot, FileText, Send, ShieldCheck } from "lucide-react";
import { type FormEvent, type ReactNode, useState } from "react";

import { Button, Card, Drawer, StatusBadge } from "@/components/ui/Primitives";
import { ApiClientError, apiRequest } from "@/lib/api";
import type { DownloadUrlResponse } from "@/types/documents";
import type {
  AssistantChatMessage,
  AssistantCitation,
  AssistantQueryPayload,
  AssistantQueryResponse,
} from "@/types/ragAssistant";

interface ScopedAssistantPanelProps {
  clientId: string;
  clientName: string;
}

const CITATION_RE = /(\[[^,\]]+,\s*p\.\s*\d+\])/g;

export function ScopedAssistantPanel({ clientId, clientName }: ScopedAssistantPanelProps) {
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState<AssistantChatMessage[]>([]);
  const [queryError, setQueryError] = useState<string | null>(null);
  const [activeCitation, setActiveCitation] = useState<AssistantCitation | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [previewError, setPreviewError] = useState<string | null>(null);

  const queryMutation = useMutation({
    mutationFn: (payload: AssistantQueryPayload) =>
      apiRequest<AssistantQueryResponse>(`/clients/${clientId}/assistant/query/`, {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: (data) => {
      setQueryError(null);
      setMessages((prev) => [
        ...prev,
        {
          id: crypto.randomUUID(),
          role: "assistant",
          content: data.answer,
          citations: data.citations,
          created_at: new Date().toISOString(),
        },
      ]);
    },
    onError: (err) => {
      setQueryError(
        err instanceof ApiClientError ? err.envelope.message : "Assistant query failed."
      );
    },
  });

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const trimmed = question.trim();
    if (!trimmed) return;

    setMessages((prev) => [
      ...prev,
      {
        id: crypto.randomUUID(),
        role: "user",
        content: trimmed,
        citations: [],
        created_at: new Date().toISOString(),
      },
    ]);
    setQuestion("");
    queryMutation.mutate({ question: trimmed, top_k: 5 });
  };

  const openCitationPreview = async (citation: AssistantCitation) => {
    setActiveCitation(citation);
    setPreviewUrl(null);
    setPreviewError(null);
    try {
      const res = await apiRequest<DownloadUrlResponse>(
        `/documents/${citation.document_id}/download/`
      );
      setPreviewUrl(res.download_url);
    } catch (err) {
      setPreviewError(
        err instanceof ApiClientError ? err.envelope.message : "Unable to load document preview."
      );
    }
  };

  const renderAnswerWithInlineCitations = (
    text: string,
    citations: AssistantCitation[]
  ): ReactNode => {
    const parts = text.split(CITATION_RE);
    return parts.map((part, idx) => {
      if (part.startsWith("[") && part.includes(", p.")) {
        const matched =
          citations.find((c) => part.includes(c.document_name)) ?? citations[0] ?? null;
        if (matched) {
          return (
            <button
              key={idx}
              type="button"
              onClick={() => void openCitationPreview(matched)}
              className="mx-0.5 inline-flex items-center gap-1 rounded bg-brand-100 px-1.5 py-0.5 text-xs font-semibold text-brand-700 hover:bg-brand-200"
            >
              <BookOpen className="h-3 w-3" />
              {part}
            </button>
          );
        }
      }
      return <span key={idx}>{part}</span>;
    });
  };

  return (
    <div className="space-y-4">
      <Card className="flex flex-col overflow-hidden">
        {/* Scoped Header */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 bg-slate-50 px-6 py-4">
          <div className="flex items-center gap-2.5">
            <Bot className="h-5 w-5 text-brand-600" />
            <div>
              <h2 className="text-sm font-semibold text-slate-900">
                AI Document Assistant — {clientName}
              </h2>
              <p className="text-xs text-slate-500">
                Answers strictly grounded in {clientName}&apos;s SAFE scanned documents
              </p>
            </div>
          </div>
          <div className="inline-flex items-center gap-1.5 text-xs text-emerald-700">
            <ShieldCheck className="h-4 w-4" />
            <span>Tenant Isolated</span>
          </div>
        </div>

        {/* Message Thread */}
        <div className="min-h-[360px] max-h-[500px] space-y-4 overflow-y-auto p-6">
          {messages.length === 0 ? (
            <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50 p-8 text-center">
              <Bot className="mx-auto mb-2 h-8 w-8 text-slate-400" />
              <p className="text-sm font-medium text-slate-800">
                Ask a question about {clientName}&apos;s records
              </p>
              <p className="mt-1 text-xs text-slate-500">
                Example: &ldquo;What is the eligible ITC under Section 16(2) in the GST audit
                report?&rdquo;
              </p>
            </div>
          ) : (
            messages.map((msg) => {
              const isNoEvidenceFallback =
                msg.role === "assistant" && msg.citations.length === 0;
              return (
                <div
                  key={msg.id}
                  className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}
                >
                  <div
                    className={`max-w-3xl rounded-xl px-4 py-3 text-sm ${
                      msg.role === "user"
                        ? "bg-brand-600 text-white"
                        : "border border-slate-200 bg-white text-slate-800 shadow-sm"
                    }`}
                  >
                    {isNoEvidenceFallback ? (
                      <div className="mb-2 flex items-center gap-1.5 rounded-md bg-amber-50 px-2.5 py-1.5 text-xs text-amber-800">
                        <AlertCircle className="h-4 w-4 shrink-0" />
                        <span>No supporting evidence found in uploaded client documents.</span>
                      </div>
                    ) : null}

                    <div className="leading-relaxed whitespace-pre-wrap">
                      {msg.role === "assistant"
                        ? renderAnswerWithInlineCitations(msg.content, msg.citations)
                        : msg.content}
                    </div>

                    {msg.citations.length > 0 ? (
                      <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-slate-100 pt-2.5">
                        <span className="text-[11px] font-medium text-slate-400">Sources:</span>
                        {msg.citations.map((cit) => (
                          <button
                            key={`${cit.document_id}-${cit.page_number}`}
                            type="button"
                            onClick={() => void openCitationPreview(cit)}
                            className="inline-flex items-center gap-1 rounded-full border border-brand-200 bg-brand-50 px-2.5 py-0.5 text-xs font-medium text-brand-700 hover:bg-brand-100"
                          >
                            <FileText className="h-3 w-3" />[{cit.document_name}, p.{" "}
                            {cit.page_number}]
                          </button>
                        ))}
                      </div>
                    ) : null}
                  </div>
                </div>
              );
            })
          )}
        </div>

        {queryError ? (
          <div className="mx-6 mb-3 rounded-lg bg-rose-50 px-3 py-2 text-xs text-rose-700">
            {queryError}
          </div>
        ) : null}

        {/* Input Form */}
        <form
          onSubmit={handleSubmit}
          className="flex gap-3 border-t border-slate-200 bg-slate-50 px-6 py-4"
        >
          <input
            type="text"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder={`Ask about ${clientName}'s indexed documents...`}
            className="flex-1 rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm focus:border-brand-500 focus:outline-none"
          />
          <Button type="submit" disabled={queryMutation.isPending || !question.trim()}>
            <Send className="h-4 w-4" />
            {queryMutation.isPending ? "Searching..." : "Ask"}
          </Button>
        </form>
      </Card>

      {/* Document Citation Preview Drawer */}
      <Drawer
        open={Boolean(activeCitation)}
        onClose={() => setActiveCitation(null)}
        title={activeCitation?.document_name ?? "Cited Document"}
        subtitle={
          activeCitation ? `Referenced Page ${activeCitation.page_number}` : undefined
        }
      >
        {activeCitation ? (
          <div className="space-y-4">
            <div className="flex items-center justify-between rounded-lg bg-slate-50 p-3 text-xs">
              <span>Document ID: {activeCitation.document_id}</span>
              <StatusBadge label={`Page ${activeCitation.page_number}`} tone="info" />
            </div>

            {previewError ? (
              <div className="rounded-lg bg-rose-50 p-3 text-xs text-rose-700">
                {previewError}
              </div>
            ) : previewUrl ? (
              previewUrl.startsWith("https://mock-s3.local/") ? (
                <div className="rounded-xl border border-slate-200 bg-slate-50 p-6 text-center text-xs text-slate-600">
                  <FileText className="mx-auto mb-2 h-8 w-8 text-brand-600" />
                  <p className="font-semibold text-slate-900">{activeCitation.document_name}</p>
                  <p className="mt-1">
                    5-minute pre-signed citation link generated cleanly for Page{" "}
                    {activeCitation.page_number}.
                  </p>
                  <p className="mt-2 break-all font-mono text-[10px] text-slate-500">
                    {previewUrl}
                  </p>
                </div>
              ) : (
                <iframe
                  title={activeCitation.document_name}
                  src={`${previewUrl}#page=${activeCitation.page_number}`}
                  className="h-[520px] w-full rounded-lg border border-slate-200"
                />
              )
            ) : (
              <p className="text-xs text-slate-500">Loading document preview...</p>
            )}
          </div>
        ) : null}
      </Drawer>
    </div>
  );
}
