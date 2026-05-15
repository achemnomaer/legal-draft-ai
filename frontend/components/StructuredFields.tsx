"use client";

import type {
  StructuredFields as SF,
  IngestionQuality,
} from "@/lib/api";
import {
  FileText,
  Users,
  Calendar,
  ListChecks,
  ScanLine,
  AlertTriangle,
} from "lucide-react";

interface Props {
  data: SF;
  quality?: IngestionQuality;
}

export default function StructuredFields({ data, quality }: Props) {
  return (
    <div className="bg-white border rounded-xl shadow-sm p-5 space-y-4">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-brand-700 font-semibold">
          <FileText className="w-4 h-4" />
          <span>{data.doc_type || "Document"}</span>
        </div>
        {quality && <QualityBadge quality={quality} />}
      </div>
      {data.summary && (
        <p className="text-sm text-slate-700 leading-relaxed">{data.summary}</p>
      )}
      <Section
        icon={<Users className="w-4 h-4" />}
        title="Parties"
        items={data.parties}
      />
      <Section
        icon={<Calendar className="w-4 h-4" />}
        title="Key Dates"
        items={data.dates}
      />
      <Section
        icon={<ListChecks className="w-4 h-4" />}
        title="Key Clauses"
        items={data.key_clauses}
      />
    </div>
  );
}

function QualityBadge({ quality }: { quality: IngestionQuality }) {
  if (!quality.used_ocr) {
    return (
      <span className="inline-flex items-center gap-1 text-[10px] font-bold uppercase tracking-wide text-slate-600 bg-slate-100 rounded-full px-2 py-0.5">
        text · {quality.page_count}p
      </span>
    );
  }
  const conf = quality.mean_ocr_confidence;
  const tone =
    conf == null
      ? "bg-slate-100 text-slate-700"
      : conf >= 85
      ? "bg-emerald-100 text-emerald-800"
      : conf >= 70
      ? "bg-amber-100 text-amber-800"
      : "bg-rose-100 text-rose-800";
  const Icon = conf == null || conf >= 70 ? ScanLine : AlertTriangle;
  return (
    <span
      className={`inline-flex items-center gap-1 text-[10px] font-bold uppercase tracking-wide rounded-full px-2 py-0.5 ${tone}`}
      title={
        quality.low_confidence_pages.length
          ? `Low-confidence pages: ${quality.low_confidence_pages.join(", ")}`
          : "OCR was used to extract this document"
      }
    >
      <Icon className="w-3 h-3" />
      OCR{conf != null ? ` ${Math.round(conf)}%` : ""} · {quality.page_count}p
    </span>
  );
}

function Section({
  icon,
  title,
  items,
}: {
  icon: React.ReactNode;
  title: string;
  items: string[];
}) {
  if (!items?.length) return null;
  return (
    <div>
      <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-slate-500 mb-1">
        {icon}
        {title}
      </div>
      <ul className="text-sm text-slate-700 list-disc pl-5 space-y-0.5">
        {items.map((it, i) => (
          <li key={i}>{it}</li>
        ))}
      </ul>
    </div>
  );
}
