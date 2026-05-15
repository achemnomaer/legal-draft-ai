"use client";

interface Props {
  original: string;
  edited: string;
  onChange: (v: string) => void;
}

/**
 * Side-by-side editor: left is the original (read-only), right is editable.
 */
export default function DiffEditor({ original, edited, onChange }: Props) {
  return (
    <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
      <div>
        <div className="text-xs font-semibold uppercase tracking-wide text-slate-500 mb-1">
          Original draft
        </div>
        <textarea
          readOnly
          value={original}
          className="w-full h-80 border rounded p-2 text-sm font-mono bg-slate-50 text-slate-700"
        />
      </div>
      <div>
        <div className="text-xs font-semibold uppercase tracking-wide text-slate-500 mb-1">
          Your edited version
        </div>
        <textarea
          value={edited}
          onChange={(e) => onChange(e.target.value)}
          className="w-full h-80 border rounded p-2 text-sm font-mono bg-white focus:outline-none focus:ring-2 focus:ring-brand-500"
        />
      </div>
    </div>
  );
}
