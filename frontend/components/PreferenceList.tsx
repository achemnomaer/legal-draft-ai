"use client";

import type { Preference } from "@/lib/api";
import { Sparkles } from "lucide-react";

export default function PreferenceList({
  preferences,
}: {
  preferences: Preference[] | string[];
}) {
  if (!preferences?.length) {
    return (
      <div className="text-sm text-slate-500 italic">
        No learned preferences yet for this draft type. Submit an edit to teach
        the system.
      </div>
    );
  }
  return (
    <ul className="space-y-2">
      {preferences.map((p, i) => {
        const isObj = typeof p === "object";
        const text = isObj ? (p as Preference).preference_text : (p as string);
        const applied = isObj ? (p as Preference).times_applied : undefined;
        return (
          <li
            key={i}
            className="flex items-start gap-2 text-sm bg-amber-50 border border-amber-200 rounded p-2"
          >
            <Sparkles className="w-4 h-4 text-amber-600 mt-0.5 shrink-0" />
            <div className="flex-1">
              <div className="text-slate-800">{text}</div>
              {applied !== undefined && (
                <div className="text-xs text-slate-500 mt-0.5">
                  applied {applied}x in future drafts
                </div>
              )}
            </div>
          </li>
        );
      })}
    </ul>
  );
}
