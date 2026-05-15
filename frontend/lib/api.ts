// Typed fetch wrappers around the FastAPI backend.

const BASE =
  process.env.NEXT_PUBLIC_API_BASE?.replace(/\/$/, "") || "http://localhost:8000";

export type DraftType =
  | "case_summary"
  | "notice_summary"
  | "title_review"
  | "internal_memo"
  | "document_checklist";

export interface StructuredFields {
  doc_type: string;
  parties: string[];
  dates: string[];
  key_clauses: string[];
  summary: string;
}

export interface IngestionQuality {
  used_ocr: boolean;
  page_count: number;
  mean_ocr_confidence: number | null;
  low_confidence_pages: number[];
}

export interface IngestResponse {
  doc_id: string;
  filename: string;
  raw_text: string;
  structured: StructuredFields;
  quality: IngestionQuality;
}

export interface DocumentListItem {
  doc_id: string;
  filename: string;
  doc_type: string;
  summary: string;
  created_at: string;
}

export interface DocumentDetail {
  doc_id: string;
  filename: string;
  raw_text: string;
  structured: StructuredFields;
  created_at: string;
  quality: IngestionQuality;
}

export interface SourceChunk {
  index: number;
  chunk: string;
  chunk_index: number;
  doc_id: string;
  page_hint?: number | null;
  score?: number | null;
  retrieval_sources?: string[];
}

export type VerificationStatus =
  | "supported"
  | "unsupported"
  | "unknown"
  | "skipped";

export interface VerifiedSentence {
  sentence: string;
  citations: number[];
  status: VerificationStatus;
  reason: string;
}

export interface DraftResponse {
  draft_id: string;
  doc_id: string;
  draft_type: DraftType;
  draft: string;
  sources: SourceChunk[];
  applied_preferences: string[];
  verification: VerifiedSentence[];
  grounding_score: number | null;
}

export interface EditResponse {
  edit_id: string;
  extracted_preferences: string[];
  message: string;
}

export interface Preference {
  id: number;
  doc_id: string | null;
  draft_type: string;
  preference_text: string;
  created_at: string;
  times_applied: number;
}

async function jsonOrThrow<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const data = await res.json();
      detail = data.detail || data.error || JSON.stringify(data);
    } catch {
      /* ignore */
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export async function ingestFile(file: File): Promise<IngestResponse> {
  const fd = new FormData();
  fd.append("file", file);
  const res = await fetch(`${BASE}/ingest`, { method: "POST", body: fd });
  return jsonOrThrow<IngestResponse>(res);
}

export async function listDocuments(): Promise<DocumentListItem[]> {
  const res = await fetch(`${BASE}/documents`, { cache: "no-store" });
  return jsonOrThrow<DocumentListItem[]>(res);
}

export async function getDocument(doc_id: string): Promise<DocumentDetail> {
  const res = await fetch(`${BASE}/documents/${doc_id}`, { cache: "no-store" });
  return jsonOrThrow<DocumentDetail>(res);
}

export interface GenerateDraftOptions {
  query?: string;
  use_preferences?: boolean;
  verify_grounding?: boolean;
}

export async function generateDraft(
  doc_id: string,
  draft_type: DraftType,
  opts: GenerateDraftOptions = {}
): Promise<DraftResponse> {
  const body: Record<string, unknown> = { doc_id, draft_type };
  if (opts.query) body.query = opts.query;
  if (opts.use_preferences === false) body.use_preferences = false;
  if (opts.verify_grounding === false) body.verify_grounding = false;
  const res = await fetch(`${BASE}/draft`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return jsonOrThrow<DraftResponse>(res);
}

export async function submitEdit(payload: {
  draft_id: string;
  doc_id: string;
  draft_type: DraftType;
  original_draft: string;
  edited_draft: string;
}): Promise<EditResponse> {
  const res = await fetch(`${BASE}/edits`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return jsonOrThrow<EditResponse>(res);
}

export async function getPreferences(draft_type: DraftType): Promise<Preference[]> {
  const res = await fetch(`${BASE}/preferences/${draft_type}`, { cache: "no-store" });
  return jsonOrThrow<Preference[]>(res);
}

export const DRAFT_TYPES: { value: DraftType; label: string }[] = [
  { value: "case_summary", label: "Case Summary" },
  { value: "notice_summary", label: "Notice Summary" },
  { value: "title_review", label: "Title Review" },
  { value: "internal_memo", label: "Internal Memo" },
  { value: "document_checklist", label: "Document Checklist" },
];
