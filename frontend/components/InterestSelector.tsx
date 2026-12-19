"use client";

import { AVAILABLE_INTERESTS, MEC_DEPARTMENTS } from "@/types";

interface InterestSelectorProps {
  selectedInterests: string[];
  department: string | null;
  batch: string | null;
  onToggleInterest: (interest: string) => void;
  onDepartmentChange: (department: string | null) => void;
  onBatchChange: (batch: string | null) => void;
}

export function InterestSelector({
  selectedInterests,
  department,
  batch,
  onToggleInterest,
  onDepartmentChange,
  onBatchChange,
}: InterestSelectorProps) {
  return (
    <div className="space-y-4">
      <div>
        <div className="flex items-center justify-between mb-2">
          <span className="text-xs font-medium uppercase tracking-wider text-slate-400">
            Your interests (optional)
          </span>
          <span className="text-xs text-slate-500">
            {selectedInterests.length} selected
          </span>
        </div>
        <div className="flex flex-wrap gap-2">
          {AVAILABLE_INTERESTS.map((interest) => {
            const selected = selectedInterests.includes(interest);
            return (
              <button
                key={interest}
                type="button"
                onClick={() => onToggleInterest(interest)}
                className={`rounded-full px-3 py-1.5 text-xs font-medium transition-all border ${
                  selected
                    ? "bg-[#ff3347]/20 border-[#ff3b4e]/55 text-rose-100 shadow-sm shadow-[#ff3347]/15"
                    : "bg-white/5 border-white/10 text-slate-300 hover:border-white/25 hover:text-white"
                }`}
              >
                {interest}
              </button>
            );
          })}
        </div>
      </div>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <div>
          <label
            htmlFor="mec-department"
            className="block text-xs font-medium uppercase tracking-wider text-slate-400 mb-2"
          >
            Department (optional)
          </label>
          <select
            id="mec-department"
            value={department ?? ""}
            onChange={(e) => onDepartmentChange(e.target.value || null)}
            className="w-full rounded-xl border border-white/10 bg-[#0d0f16] px-3 py-2 text-sm text-slate-200 focus:border-[#ff3b4e]/60 focus:outline-none"
          >
            <option value="">Any / Keep private</option>
            {MEC_DEPARTMENTS.map((dept) => (
              <option key={dept} value={dept}>
                {dept}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label
            htmlFor="mec-batch"
            className="block text-xs font-medium uppercase tracking-wider text-slate-400 mb-2"
          >
            Batch (optional)
          </label>
          <input
            id="mec-batch"
            type="text"
            maxLength={30}
            value={batch ?? ""}
            onChange={(e) => onBatchChange(e.target.value || null)}
            placeholder="e.g. 19th, 20th"
            className="w-full rounded-xl border border-white/10 bg-[#0d0f16] px-3 py-2 text-sm text-slate-200 placeholder:text-slate-500 focus:border-[#ff3b4e]/60 focus:outline-none"
          />
        </div>
      </div>
    </div>
  );
}
