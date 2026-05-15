"use client";

import React, { useMemo } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import type { VerifiedSentence } from "@/lib/api";

// react-markdown's renderer components receive a props object whose shape
// drifts between minor versions. We only ever use `children` and (for `<a>`)
// `href`, so we declare a minimal local prop shape and cast the renderer map
// to ``any`` at the use site to avoid being coupled to library internals.
type MdProps = { children?: React.ReactNode; href?: string };

interface Props {
  text: string;
  activeIndex: number | null;
  onCite: (index: number) => void;
  verification?: VerifiedSentence[];
}

/**
 * Renders the LLM-produced draft as proper Markdown (headings, lists, bold),
 * while replacing every ``[SOURCE N]`` token inside text nodes with a clickable
 * citation chip. Also overlays per-sentence grounding badges using the
 * verifier output, when available.
 */
export default function DraftRenderer({
  text,
  activeIndex,
  onCite,
  verification = [],
}: Props) {
  // Build a quick lookup: normalized sentence prefix -> verification row.
  const verifByPrefix = useMemo(() => {
    const m = new Map<string, VerifiedSentence>();
    for (const v of verification) {
      const key = normalize(v.sentence).slice(0, 60);
      if (key) m.set(key, v);
    }
    return m;
  }, [verification]);

  const renderText = (value: string): React.ReactNode[] => {
    const out: React.ReactNode[] = [];
    const re = /\[SOURCE\s+(\d+)\]/gi;
    let last = 0;
    let m: RegExpExecArray | null;
    let key = 0;
    while ((m = re.exec(value)) !== null) {
      if (m.index > last) {
        out.push(
          <React.Fragment key={`t-${key++}`}>
            {appendBadgeIfSentenceEnds(value.slice(last, m.index), verifByPrefix)}
          </React.Fragment>
        );
      }
      const idx = parseInt(m[1], 10);
      const isActive = activeIndex === idx;
      out.push(
        <mark
          key={`c-${key++}`}
          className={`cite${isActive ? " active" : ""}`}
          onClick={() => onCite(idx)}
          title={`Jump to source ${idx}`}
        >
          [SOURCE {idx}]
        </mark>
      );
      last = m.index + m[0].length;
    }
    if (last < value.length) {
      out.push(
        <React.Fragment key={`t-${key++}`}>
          {appendBadgeIfSentenceEnds(value.slice(last), verifByPrefix)}
        </React.Fragment>
      );
    }
    return out;
  };

  // Walk every Markdown text node and replace it with our citation-aware
  // node. We do this for any element that may contain inline text — react
  // -markdown calls these renderers for every block/inline tag.
  const transformChildren = (children: React.ReactNode): React.ReactNode => {
    return React.Children.map(children, (child) => {
      if (typeof child === "string") return renderText(child);
      return child;
    });
  };

  return (
    <div className="prose-draft text-[15px] leading-7 text-slate-800">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          h1: (p: MdProps) => <h1 className="text-lg font-bold mt-3 mb-2 text-slate-900">{transformChildren(p.children)}</h1>,
          h2: (p: MdProps) => <h2 className="text-base font-bold mt-3 mb-1.5 text-slate-900">{transformChildren(p.children)}</h2>,
          h3: (p: MdProps) => <h3 className="text-sm font-bold mt-3 mb-1 uppercase tracking-wide text-slate-700">{transformChildren(p.children)}</h3>,
          p: (p: MdProps) => <p className="my-2">{transformChildren(p.children)}</p>,
          ul: (p: MdProps) => <ul className="list-disc pl-6 my-2 space-y-1">{p.children}</ul>,
          ol: (p: MdProps) => <ol className="list-decimal pl-6 my-2 space-y-1">{p.children}</ol>,
          li: (p: MdProps) => <li>{transformChildren(p.children)}</li>,
          strong: (p: MdProps) => <strong className="font-semibold text-slate-900">{transformChildren(p.children)}</strong>,
          em: (p: MdProps) => <em className="italic">{transformChildren(p.children)}</em>,
          blockquote: (p: MdProps) => (
            <blockquote className="border-l-4 border-slate-300 pl-3 text-slate-600 italic my-2">
              {transformChildren(p.children)}
            </blockquote>
          ),
          code: (p: MdProps) => (
            <code className="bg-slate-100 px-1 py-0.5 rounded text-[13px] font-mono">
              {transformChildren(p.children)}
            </code>
          ),
          hr: () => <hr className="my-3 border-slate-200" />,
          a: (p: MdProps) => (
            <a className="text-brand-700 underline" href={p.href} target="_blank" rel="noreferrer">
              {p.children}
            </a>
          ),
          table: (p: MdProps) => (
            <div className="overflow-x-auto my-3">
              <table className="min-w-full text-sm border-collapse">{p.children}</table>
            </div>
          ),
          th: (p: MdProps) => (
            <th className="border-b font-semibold text-left p-2 bg-slate-50">
              {transformChildren(p.children)}
            </th>
          ),
          td: (p: MdProps) => <td className="border-b p-2 align-top">{transformChildren(p.children)}</td>,
        }}
      >
        {text}
      </ReactMarkdown>
    </div>
  );
}

function normalize(s: string): string {
  return s.replace(/\s+/g, " ").trim().toLowerCase();
}

/**
 * After rendering a text fragment, look at any sentence-ending boundaries and
 * insert a small grounding badge derived from the verifier output. The badge
 * is keyed on a normalized 60-char prefix of the sentence. We err on the side
 * of "match by prefix or skip" — the verifier is advisory.
 */
function appendBadgeIfSentenceEnds(
  fragment: string,
  index: Map<string, VerifiedSentence>
): React.ReactNode {
  if (index.size === 0) return fragment;
  // Split on sentence-final punctuation while keeping the delimiter.
  const re = /([^.!?]+[.!?]+)(\s|$)/g;
  const out: React.ReactNode[] = [];
  let last = 0;
  let m: RegExpExecArray | null;
  let key = 0;
  while ((m = re.exec(fragment)) !== null) {
    const sentence = m[1];
    const ws = m[2];
    const end = m.index + m[0].length;
    out.push(<React.Fragment key={`s-${key++}`}>{sentence}</React.Fragment>);
    const v = index.get(normalize(sentence).slice(0, 60));
    if (v && (v.status === "supported" || v.status === "unsupported")) {
      out.push(<GroundingBadge key={`b-${key++}`} v={v} />);
    }
    if (ws) out.push(<React.Fragment key={`w-${key++}`}>{ws}</React.Fragment>);
    last = end;
  }
  if (last < fragment.length) {
    out.push(<React.Fragment key={`s-${key++}`}>{fragment.slice(last)}</React.Fragment>);
  }
  return out;
}

function GroundingBadge({ v }: { v: VerifiedSentence }) {
  const ok = v.status === "supported";
  return (
    <span
      className={`inline-flex items-center align-middle text-[10px] font-bold px-1.5 py-0.5 rounded-full ml-1 ${
        ok
          ? "bg-emerald-100 text-emerald-800 border border-emerald-200"
          : "bg-rose-100 text-rose-800 border border-rose-200"
      }`}
      title={ok ? "Grounding verifier: supported" : `Verifier flagged: ${v.reason}`}
    >
      {ok ? "✓" : "!"}
    </span>
  );
}
