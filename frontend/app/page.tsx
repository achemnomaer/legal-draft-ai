"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  FileText,
  ScanLine,
  ShieldCheck,
  Sparkles,
  ArrowRight,
} from "lucide-react";
import UploadZone from "@/components/UploadZone";
import StructuredFields from "@/components/StructuredFields";
import {
  listDocuments,
  type DocumentListItem,
  type IngestResponse,
} from "@/lib/api";

export default function Home() {
  const [docs, setDocs] = useState<DocumentListItem[]>([]);
  const [latest, setLatest] = useState<IngestResponse | null>(null);
  const router = useRouter();

  const refresh = async () => {
    try {
      const d = await listDocuments();
      setDocs(d);
    } catch {
      setDocs([]);
    }
  };

  useEffect(() => {
    let alive = true;
    (async () => {
      try {
        const d = await listDocuments();
        if (alive) setDocs(d);
      } catch {
        if (alive) setDocs([]);
      }
    })();
    return () => {
      alive = false;
    };
  }, []);

  return (
    <div className="space-y-10">
      {/* Hero */}
      <section className="relative">
        <div className="grid grid-cols-1 lg:grid-cols-5 gap-6 items-start">
          <div className="lg:col-span-3">
            <div className="inline-flex items-center gap-2 text-[11px] font-bold uppercase tracking-wider bg-brand-100 text-brand-700 rounded-full px-3 py-1 mb-3">
              <ShieldCheck className="w-3 h-3" /> grounded · cited · learns
            </div>
            <h1 className="text-3xl sm:text-4xl font-bold text-slate-900 tracking-tight leading-tight">
              From a messy legal PDF to a grounded draft —
              <span className="text-brand-700"> with citations you can click.</span>
            </h1>
            <p className="text-slate-600 mt-3 text-[15px] max-w-2xl leading-relaxed">
              Upload a clean PDF, a scanned notice, or a phone-camera shot of a
              filing. We extract the text, identify parties / dates / clauses,
              retrieve the relevant passages, draft a case summary or memo with
              <strong className="text-slate-800"> [SOURCE N]</strong> citations,
              and learn from every edit you make.
            </p>
            <div className="mt-5 flex flex-wrap gap-3 text-sm text-slate-600">
              <Feature icon={<ScanLine className="w-4 h-4" />} label="OCR + structured fields" />
              <Feature icon={<ShieldCheck className="w-4 h-4" />} label="Hybrid retrieval & grounding verifier" />
              <Feature icon={<Sparkles className="w-4 h-4" />} label="Edit-learning loop" />
            </div>
          </div>
          <div className="lg:col-span-2">
            <UploadZone
              onIngested={(r) => {
                setLatest(r);
                refresh();
              }}
            />
          </div>
        </div>
      </section>

      {latest && (
        <section>
          <h2 className="text-base font-semibold mb-3 text-slate-800">
            Just ingested
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <StructuredFields data={latest.structured} quality={latest.quality} />
            <div className="bg-white border rounded-xl shadow-sm p-5 flex flex-col">
              <div className="text-sm font-semibold text-slate-700 mb-1">
                {latest.filename}
              </div>
              <p className="text-sm text-slate-600 flex-1">
                Document indexed across <strong>{latest.quality.page_count}</strong>{" "}
                page{latest.quality.page_count === 1 ? "" : "s"}
                {latest.quality.used_ocr ? " (OCR used)" : ""}. Open it to
                generate grounded drafts and feed the edit-learning loop.
              </p>
              <button
                onClick={() => router.push(`/documents/${latest.doc_id}`)}
                className="mt-4 self-start bg-brand-500 hover:bg-brand-600 text-white text-sm font-semibold px-4 py-2 rounded-lg flex items-center gap-1.5 shadow-sm"
              >
                Open document
                <ArrowRight className="w-4 h-4" />
              </button>
            </div>
          </div>
        </section>
      )}

      <section>
        <div className="flex items-baseline justify-between mb-3">
          <h2 className="text-base font-semibold text-slate-800">
            Recent documents
          </h2>
          <span className="text-xs text-slate-500">
            {docs.length} ingested
          </span>
        </div>
        {docs.length === 0 ? (
          <div className="bg-white border rounded-xl shadow-sm p-8 text-center text-slate-500 text-sm">
            <FileText className="w-6 h-6 mx-auto text-slate-300 mb-2" />
            Nothing here yet. Upload something to get started.
          </div>
        ) : (
          <ul className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
            {docs.map((d) => (
              <li key={d.doc_id}>
                <Link
                  href={`/documents/${d.doc_id}`}
                  className="block bg-white border rounded-xl shadow-sm p-4 hover:border-brand-300 hover:shadow transition group h-full"
                >
                  <div className="flex items-center gap-2 text-brand-700 font-semibold text-sm group-hover:text-brand-800">
                    <FileText className="w-4 h-4 shrink-0" />
                    <span className="truncate">{d.filename}</span>
                  </div>
                  <div className="text-[11px] text-slate-500 mt-1 flex items-center gap-2">
                    <span className="bg-slate-100 rounded px-1.5 py-0.5">
                      {d.doc_type || "Unclassified"}
                    </span>
                    <span>{new Date(d.created_at).toLocaleString()}</span>
                  </div>
                  {d.summary && (
                    <p className="text-[13px] text-slate-600 mt-2 line-clamp-3 leading-relaxed">
                      {d.summary}
                    </p>
                  )}
                </Link>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}

function Feature({ icon, label }: { icon: React.ReactNode; label: string }) {
  return (
    <span className="inline-flex items-center gap-1.5 bg-white border rounded-full px-3 py-1.5 text-[12px] text-slate-700 shadow-sm">
      <span className="text-brand-600">{icon}</span>
      {label}
    </span>
  );
}
