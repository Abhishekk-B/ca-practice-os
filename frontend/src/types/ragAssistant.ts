export interface AssistantCitation {
  document_id: string;
  document_name: string;
  page_number: number;
}

export interface AssistantQueryPayload {
  question: string;
  top_k?: number;
}

export interface AssistantQueryResponse {
  answer: string;
  citations: AssistantCitation[];
}

export interface AssistantChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations: AssistantCitation[];
  created_at: string;
}
