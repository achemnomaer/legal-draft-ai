"use client";

import { useEffect, useRef, useState } from "react";
import {
  Pencil,
  Save,
  Loader2,
  Quote,
  Copy,
  Download,
  GitCompareArrows,
  ShieldCheck,
  Sparkles,
  Wand2,
  X,
} from "lucide-react";
import {
  DRAFT_TYPES,
  generateDraft,
  getPreferences,
  submitEdit,
  type DraftResponse,
  type DraftType,
  type Preference,
  type SourceChunk,
} from "@/lib/api";
import DraftRenderer from "./DraftRenderer";
import DiffEditor from "./DiffEditor";
import PreferenceList from "./PreferenceList";

interface Props {
  docId: string;
}

export default function DraftPanel({ docId }: Props) {
  const [draftType, setDraftType] = useState<DraftType>("case_summary");
  const [query, setQuery] = useState("");
  const [draft, setDraft] = useState<DraftResponse | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [activeIndex, setActiveIndex] = useState<number | null>(null);
  const [editMode, setEditMode] = useState(false);
  const [edited, setEdited] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [lastLearned, setLastLearned] = useState<string[] | null>(null);
  const [preferences, setPreferences] = useState<Preference[]>([]);
  const [comparing, setComparing] = useState(false);
  const [baseline, setBaseline] = useState<DraftResponse | null>(null);
  const [copied, setCopied] = useState(false);
  const sourceRefs = useRef<Record<number, HTMLDivElement | null>>({});

  const loadPrefs = async (dt: DraftType) => {
    try {
      const p = await getPreferences(dt);
      setPreferences(p);
    } catch {
      setPreferences([]);
    }
  };

  useEffect(() => {
    // Fetch-on-mount pattern: legitimate use of setState-after-await inside an
    // effect. The Next.js "no setState in effect" lint flags this as a false
    // positive because the setter is called asynchronously, not synchronously.
    let alive = true;
    (async () => {
      try {
        const p = await getPreferences(draftType);
        if (alive) setPreferences(p);
      } catch {
        if (alive) setPreferences([]);
      }
    })();
    return () => {
      alive = false;
    };
  }, [draftType]);

  const handleGenerate = async () => {
    setBusy(true);
    setError(null);
    setLastLearned(null);
    setBaseline(null);
    setEditMode(false);
    try {
      const resp = await generateDraft(docId, draftType, {
        query: query || undefined,
      });
      setDraft(resp);
      setEdited(resp.draft);
      setActiveIndex(null);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Draft failed");
    } finally {
      setBusy(false);
    }
  };

  const handleCompare = async () => {
    if (!draft) return;
    setComparing(true);
    setError(null);
    try {
      const resp = await generateDraft(docId, draftType, {
        query: query || undefined,
        use_preferences: false,
        verify_grounding: false, // baseline doesn't need verification
      });
      setBaseline(resp);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Compare failed");
    } finally {
      setComparing(false);
    }
  };

  const handleCite = (idx: number) => {
    setActiveIndex(idx);
    const el = sourceRefs.current[idx];
    if (el) el.scrollIntoView({ behavior: "smooth", block: "center" });
  };

  const handleSubmitEdit = async () => {
    if (!draft) return;
    setSubmitting(true);
    try {
      const resp = await submitEdit({
        draft_id: draft.draft_id,
        doc_id: draft.doc_id,
        draft_type: draft.draft_type,
        original_draft: draft.draft,
        edited_draft: edited,
      });
      setLastLearned(resp.extracted_preferences);
      setEditMode(false);
      await loadPrefs(draft.draft_type);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Edit submission failed");
    } finally {
      setSubmitting(false);
    }
  };

  const copyDraft = async () => {
    if (!draft) return;
    try {
      await navigator.clipboard.writeText(draft.draft);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      /* ignore */
    }
  };

  const downloadDraft = () => {
    if (!draft) return;
    const blob = new Blob([draft.draft], { type: "text/markdown" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${draft.draft_type}-${draft.draft_id.slice(0, 8)}.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const grounding = draft?.grounding_score;
  const verSupported = draft?.verification?.filter((v) => v.status === "supported").length ?? 0;
  const verUnsupported = draft?.verification?.filter((v) => v.status === "unsupported").length ?? 0;

  return (
    <div className="grid grid-cols-1 xl:grid-cols-5 gap-5">
      {/* LEFT: sources + preferences (sticky) */}
      <aside className="xl:col-span-2 space-y-4 xl:sticky xl:top-4 xl:self-start xl:max-h-[calc(100vh-2rem)] xl:overflow-y-auto pr-1">
        <div className="bg-white border rounded-xl shadow-sm">
          <div className="px-4 py-3 border-b flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
            <Quote className="w-3.5 h-3.5" />
            Retrieved sources
            {draft?.sources?.length ? (
              <span className="ml-auto text-[10px] font-bold bg-slate-100 text-slate-700 rounded-full px-2 py-0.5 normal-case tracking-normal">
                {draft.sources.length} chunks · hybrid (BM25 + dense)
              </span>
            ) : null}
          </div>
          <div className="p-3">
            {!draft?.sources?.length && (
              <div className="text-sm text-slate-400 italic px-1 py-6 text-center">
                Generate a draft to see grounded sources here.
              </div>
            )}
            <div className="space-y-2">
              {draft?.sources?.map((s: SourceChunk) => (
                <div
                  key={s.index}
                  ref={(el) => {
                    sourceRefs.current[s.index] = el;
                  }}
                  className={`source-card rounded-lg border p-3 text-sm bg-white cursor-pointer transition${
                    activeIndex === s.index ? " active" : ""
                  }`}
                  onClick={() => setActiveIndex(s.index)}
                >
                  <div className="flex items-center gap-2 mb-1.5">
                    <span className="text-xs font-bold text-brand-700">[SOURCE {s.index}]</span>
                    {s.page_hint ? (
                      <span className="text-[11px] text-slate-500">page ~{s.page_hint}</span>
                    ) : null}
                    {typeof s.score === "number" ? (
                      <span className="text-[11px] text-slate-500">
                        score {s.score.toFixed(2)}
                      </span>
                    ) : null}
                    {s.retrieval_sources?.length ? (
                      <span className="ml-auto flex gap-1">
                        {s.retrieval_sources.map((r) => (
                          <span
                            key={r}
                            className="text-[9px] uppercase font-bold tracking-wide bg-slate-100 text-slate-600 rounded px-1.5 py-0.5"
                          >
                            {r}
                          </span>
                        ))}
                      </span>
                    ) : null}
                  </div>
                  <div className="text-slate-700 whitespace-pre-wrap text-[13px] leading-relaxed line-clamp-6">
                    {s.chunk}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>

        <div className="bg-white border rounded-xl shadow-sm">
          <div className="px-4 py-3 border-b flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
            <Sparkles className="w-3.5 h-3.5" />
            Learned preferences
            <span className="text-[10px] font-bold bg-amber-100 text-amber-800 rounded-full px-2 py-0.5 normal-case tracking-normal">
              {draftType.replace("_", " ")}
            </span>
          </div>
          <div className="p-3">
            <PreferenceList preferences={preferences} />
          </div>
        </div>
      </aside>

      {/* RIGHT: controls + draft */}
      <div className="xl:col-span-3 space-y-4 min-w-0">
        <div className="bg-white border rounded-xl shadow-sm p-4 space-y-3">
          <div className="flex flex-wrap items-end gap-3">
            <div className="flex-1 min-w-[160px]">
              <label className="text-[11px] font-semibold uppercase tracking-wide text-slate-500 block mb-1">
                Draft type
              </label>
              <select
                value={draftType}
                onChange={(e) => setDraftType(e.target.value as DraftType)}
                className="w-full border rounded-lg px-3 py-2 text-sm bg-white focus:outline-none focus:ring-2 focus:ring-brand-500"
              >
                {DRAFT_TYPES.map((d) => (
                  <option key={d.value} value={d.value}>
                    {d.label}
                  </option>
                ))}
              </select>
            </div>
            <div className="flex-1 min-w-[200px]">
              <label className="text-[11px] font-semibold uppercase tracking-wide text-slate-500 block mb-1">
                Optional focus (biases retrieval)
              </label>
              <input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="e.g. focus on the confidentiality term"
                className="w-full border rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
              />
            </div>
            <button
              onClick={handleGenerate}
              disabled={busy}
              className="bg-brand-500 hover:bg-brand-600 text-white text-sm font-semibold px-5 py-2 rounded-lg disabled:opacity-50 flex items-center gap-2 shadow-sm"
            >
              {busy ? <Loader2 className="w-4 h-4 animate-spin" /> : <Wand2 className="w-4 h-4" />}
              Generate draft
            </button>
          </div>
          {error && (
            <div className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-lg p-2.5">
              {error}
            </div>
          )}

          {draft && (
            <div className="flex flex-wrap gap-2 pt-1">
              {draft.applied_preferences?.length ? (
                <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-amber-800 bg-amber-50 border border-amber-200 rounded-full px-2.5 py-1">
                  <Sparkles className="w-3 h-3" />
                  {draft.applied_preferences.length} learned preference
                  {draft.applied_preferences.length === 1 ? "" : "s"} applied
                </span>
              ) : (
                <span className="inline-flex items-center gap-1.5 text-xs text-slate-500 bg-slate-50 border border-slate-200 rounded-full px-2.5 py-1">
                  <Sparkles className="w-3 h-3" />
                  No learned preferences yet
                </span>
              )}

              {typeof grounding === "number" && (
                <span
                  className={`inline-flex items-center gap-1.5 text-xs font-semibold rounded-full px-2.5 py-1 border ${
                    grounding >= 0.9
                      ? "bg-emerald-50 text-emerald-800 border-emerald-200"
                      : grounding >= 0.6
                      ? "bg-amber-50 text-amber-800 border-amber-200"
                      : "bg-rose-50 text-rose-800 border-rose-200"
                  }`}
                  title={`${verSupported} supported · ${verUnsupported} unsupported`}
                >
                  <ShieldCheck className="w-3 h-3" />
                  Grounding {Math.round(grounding * 100)}%
                  <span className="opacity-70 font-normal">
                    ({verSupported}/{verSupported + verUnsupported})
                  </span>
                </span>
              )}
            </div>
          )}
        </div>

        {draft && (
          <div className="bg-white border rounded-xl shadow-sm">
            <div className="px-4 py-3 border-b flex items-center justify-between flex-wrap gap-2">
              <div className="text-sm font-semibold text-slate-700">Generated draft</div>
              <div className="flex flex-wrap gap-2">
                <button
                  onClick={copyDraft}
                  className="text-xs border rounded-lg px-2.5 py-1.5 hover:bg-slate-50 flex items-center gap-1 text-slate-700"
                  title="Copy raw markdown"
                >
                  <Copy className="w-3.5 h-3.5" />
                  {copied ? "Copied!" : "Copy"}
                </button>
                <button
                  onClick={downloadDraft}
                  className="text-xs border rounded-lg px-2.5 py-1.5 hover:bg-slate-50 flex items-center gap-1 text-slate-700"
                >
                  <Download className="w-3.5 h-3.5" />
                  .md
                </button>
                <button
                  onClick={handleCompare}
                  disabled={comparing}
                  className="text-xs border border-amber-300 bg-amber-50 text-amber-900 rounded-lg px-2.5 py-1.5 hover:bg-amber-100 flex items-center gap-1 disabled:opacity-50"
                  title="Regenerate this draft WITHOUT learned preferences and compare"
                >
                  {comparing ? (
                    <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  ) : (
                    <GitCompareArrows className="w-3.5 h-3.5" />
                  )}
                  Compare without preferences
                </button>
                {!editMode ? (
                  <button
                    onClick={() => setEditMode(true)}
                    className="text-xs border rounded-lg px-2.5 py-1.5 hover:bg-slate-50 flex items-center gap-1 text-slate-700"
                  >
                    <Pencil className="w-3.5 h-3.5" /> Edit
                  </button>
                ) : (
                  <button
                    onClick={handleSubmitEdit}
                    disabled={submitting || edited === draft.draft}
                    className="text-xs bg-brand-500 hover:bg-brand-600 text-white rounded-lg px-2.5 py-1.5 flex items-center gap-1 disabled:opacity-50"
                  >
                    {submitting ? (
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                    ) : (
                      <Save className="w-3.5 h-3.5" />
                    )}
                    Submit edits
                  </button>
                )}
              </div>
            </div>

            <div className="p-5">
              {!editMode ? (
                <DraftRenderer
                  text={draft.draft}
                  activeIndex={activeIndex}
                  onCite={handleCite}
                  verification={draft.verification}
                />
              ) : (
                <DiffEditor
                  original={draft.draft}
                  edited={edited}
                  onChange={setEdited}
                />
              )}

              {lastLearned && (
                <div className="mt-4 border border-emerald-200 bg-emerald-50 rounded-lg p-3">
                  <div className="text-sm font-semibold text-emerald-900 mb-1 flex items-center gap-1.5">
                    <Sparkles className="w-4 h-4" />
                    {lastLearned.length} preference
                    {lastLearned.length === 1 ? "" : "s"} learned from your edits
                  </div>
                  <ul className="list-disc pl-5 text-sm text-emerald-900 space-y-0.5">
                    {lastLearned.map((p, i) => (
                      <li key={i}>{p}</li>
                    ))}
                  </ul>
                  <div className="text-[11px] text-emerald-700 mt-2">
                    These will be applied automatically the next time you draft a
                    {" "}
                    <span className="font-semibold">{draft.draft_type.replace("_", " ")}</span>.
                  </div>
                </div>
              )}
            </div>
          </div>
        )}

        {/* A/B Compare panel */}
        {baseline && draft && (
          <div className="bg-white border-2 border-amber-200 rounded-xl shadow-sm">
            <div className="px-4 py-3 border-b border-amber-200 bg-amber-50 flex items-center justify-between">
              <div className="text-sm font-semibold text-amber-900 flex items-center gap-2">
                <GitCompareArrows className="w-4 h-4" />
                Effect of learned preferences
              </div>
              <button
                onClick={() => setBaseline(null)}
                className="text-amber-900 hover:bg-amber-100 rounded p-1"
                title="Close compare"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 divide-x">
              <div className="p-4">
                <div className="text-[11px] font-bold uppercase tracking-wide text-slate-500 mb-2">
                  Baseline (no preferences)
                </div>
                <DraftRenderer
                  text={baseline.draft}
                  activeIndex={null}
                  onCite={() => {}}
                />
              </div>
              <div className="p-4 bg-amber-50/30">
                <div className="text-[11px] font-bold uppercase tracking-wide text-amber-800 mb-2 flex items-center gap-1">
                  <Sparkles className="w-3 h-3" />
                  With {draft.applied_preferences.length} learned preference
                  {draft.applied_preferences.length === 1 ? "" : "s"}
                </div>
                <DraftRenderer
                  text={draft.draft}
                  activeIndex={null}
                  onCite={() => {}}
                  verification={draft.verification}
                />
              </div>
            </div>
            {draft.applied_preferences.length === 0 ? (
              <div className="px-4 py-3 border-t bg-slate-50 text-xs text-slate-600">
                No preferences are learned yet for this draft type, so the two sides
                should be ~identical. Submit an edit, then try again.
              </div>
            ) : null}
          </div>
        )}
      </div>
    </div>
  );
}
