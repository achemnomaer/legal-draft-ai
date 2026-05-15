"use client";

import { useCallback, useState } from "react";
import { UploadCloud, Loader2 } from "lucide-react";
import { ingestFile, type IngestResponse } from "@/lib/api";

interface Props {
  onIngested: (resp: IngestResponse) => void;
}

export default function UploadZone({ onIngested }: Props) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [dragOver, setDragOver] = useState(false);

  const handleFiles = useCallback(
    async (file: File) => {
      setBusy(true);
      setError(null);
      try {
        const resp = await ingestFile(file);
        onIngested(resp);
      } catch (e: unknown) {
        setError(e instanceof Error ? e.message : "Upload failed");
      } finally {
        setBusy(false);
      }
    },
    [onIngested]
  );

  return (
    <div>
      <label
        onDragOver={(e) => {
          e.preventDefault();
          setDragOver(true);
        }}
        onDragLeave={() => setDragOver(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragOver(false);
          const f = e.dataTransfer.files?.[0];
          if (f) handleFiles(f);
        }}
        className={`block border-2 border-dashed rounded-2xl p-8 text-center cursor-pointer transition shadow-sm ${
          dragOver
            ? "border-brand-500 bg-brand-50"
            : "border-slate-300 bg-white hover:border-brand-300 hover:bg-brand-50/40"
        }`}
      >
        <input
          type="file"
          accept=".pdf,.png,.jpg,.jpeg,.tif,.tiff,.bmp,.webp"
          className="hidden"
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) handleFiles(f);
          }}
        />
        <div className="flex flex-col items-center gap-2 text-slate-700">
          {busy ? (
            <>
              <Loader2 className="w-9 h-9 animate-spin text-brand-500" />
              <div className="font-semibold">Working on your document…</div>
              <div className="text-xs text-slate-500">
                Extract → OCR (if needed) → structured fields → embed chunks
              </div>
            </>
          ) : (
            <>
              <div className="w-12 h-12 rounded-full bg-brand-100 flex items-center justify-center">
                <UploadCloud className="w-6 h-6 text-brand-600" />
              </div>
              <div className="font-semibold text-slate-800 mt-1">
                Drop a legal document
              </div>
              <div className="text-xs text-slate-500">
                PDF, PNG, JPG, TIFF — clean, scanned, or photographed
              </div>
              <div className="text-[11px] text-brand-600 font-medium mt-1">
                or click to browse
              </div>
            </>
          )}
        </div>
      </label>
      {error && (
        <div className="mt-3 text-sm text-red-600 bg-red-50 border border-red-200 rounded p-2">
          {error}
        </div>
      )}
    </div>
  );
}
