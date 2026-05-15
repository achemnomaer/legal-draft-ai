import "./globals.css";
import type { Metadata } from "next";
import Link from "next/link";
import { Scale } from "lucide-react";

export const metadata: Metadata = {
  title: "LegalDraft AI — grounded drafts that learn from your edits",
  description:
    "Ingest messy legal documents, run RAG over them, generate grounded drafts with inline citations, and learn from operator edits.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body className="min-h-screen font-sans antialiased text-slate-800 bg-slate-50">
        <header className="border-b bg-white/80 backdrop-blur sticky top-0 z-20">
          <div className="max-w-7xl mx-auto px-6 h-14 flex items-center justify-between">
            <Link
              href="/"
              className="flex items-center gap-2 font-semibold text-brand-700"
            >
              <span className="w-7 h-7 rounded-md bg-brand-500 text-white flex items-center justify-center shadow-sm">
                <Scale className="w-4 h-4" />
              </span>
              <span className="text-[15px] tracking-tight">LegalDraft AI</span>
              <span className="hidden sm:inline text-[10px] font-bold uppercase tracking-wider bg-brand-100 text-brand-700 rounded px-1.5 py-0.5 ml-1">
                grounded
              </span>
            </Link>
            <nav className="flex items-center gap-4 text-sm text-slate-600">
              <Link href="/" className="hover:text-brand-700">
                Upload
              </Link>
            </nav>
          </div>
        </header>
        <main className="max-w-7xl mx-auto px-6 py-8">{children}</main>
      </body>
    </html>
  );
}
