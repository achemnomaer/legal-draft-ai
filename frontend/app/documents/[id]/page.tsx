"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { ChevronLeft, Loader2 } from "lucide-react";
import StructuredFields from "@/components/StructuredFields";
import DraftPanel from "@/components/DraftPanel";
import { getDocument, type DocumentDetail } from "@/lib/api";

export default function DocumentPage() {
  const params = useParams<{ id: string }>();
  const docId = params?.id as string;
  const [doc, setDoc] = useState<DocumentDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!docId) return;
    let alive = true;
    (async () => {
      try {
        const d = await getDocument(docId);
        if (alive) setDoc(d);
      } catch (e: unknown) {
        if (alive) setError(e instanceof Error ? e.message : "Failed to load document");
      }
    })();
    return () => {
      alive = false;
    };
  }, [docId]);

  if (error) {
    return (
      <div className="bg-rose-50 border border-rose-200 text-rose-800 rounded-xl p-4 text-sm">
        {error}
      </div>
    );
  }
  if (!doc) {
    return (
      <div className="flex items-center gap-2 text-slate-500 text-sm py-8 justify-center">
        <Loader2 className="w-4 h-4 animate-spin" /> Loading document…
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex items-start gap-3">
        <Link
          href="/"
          className="text-slate-500 hover:text-brand-700 mt-1.5"
          title="Back to documents"
        >
          <ChevronLeft className="w-5 h-5" />
        </Link>
        <div className="flex-1 min-w-0">
          <h1 className="text-2xl font-bold text-slate-900 truncate">
            {doc.filename}
          </h1>
          <div className="text-xs text-slate-500 mt-0.5">
            {doc.structured.doc_type || "Unclassified"} ·{" "}
            {new Date(doc.created_at).toLocaleString()}
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-4 gap-5">
        <div className="xl:col-span-1">
          <StructuredFields data={doc.structured} quality={doc.quality} />
        </div>
        <div className="xl:col-span-3">
          <DraftPanel docId={doc.doc_id} />
        </div>
      </div>
    </div>
  );
}
