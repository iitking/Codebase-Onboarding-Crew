"use client";

interface DayPlan {
  day: number;
  title: string;
  focus: string;
  files: string[];
  why_it_matters: string;
  exercise: string;
  topics: string[];
}

interface Props {
  days: DayPlan[];
  completedDays: number[];
  onToggleDay: (day: number, completed: boolean) => void;
}

export default function PlanView({ days, completedDays, onToggleDay }: Props) {
  return (
    <div className="space-y-4">
      {days.map((d) => {
        const isDone = completedDays.includes(d.day);
        return (
          <div
            key={d.day}
            className={`border rounded-xl p-5 transition ${
              isDone
                ? "bg-[#16231a] border-emerald-800/60"
                : "bg-[#161b22] border-[#30363d]"
            }`}
          >
            <div className="flex items-start justify-between gap-4 mb-3">
              <div>
                <div className="flex items-center gap-2">
                  <span className="text-xs font-bold uppercase tracking-wider px-2 py-0.5 rounded bg-blue-950 text-blue-400 border border-blue-800/50">
                    Day {d.day}
                  </span>
                  <h3 className="text-base font-bold text-gray-100">{d.title}</h3>
                </div>
                <div className="flex flex-wrap gap-1.5 mt-2">
                  {d.topics?.map((topic, i) => (
                    <span
                      key={i}
                      className="text-[11px] px-2 py-0.5 rounded-full bg-[#21262d] text-gray-400 border border-[#30363d]"
                    >
                      {topic}
                    </span>
                  ))}
                </div>
              </div>

              <label className="flex items-center gap-2 cursor-pointer text-xs font-semibold text-gray-300 hover:text-white bg-[#0d1117] border border-[#30363d] px-3 py-1.5 rounded-lg select-none">
                <input
                  type="checkbox"
                  checked={isDone}
                  onChange={(e) => onToggleDay(d.day, e.target.checked)}
                  className="rounded text-emerald-500 focus:ring-0"
                />
                <span>{isDone ? "Completed ✓" : "Mark Complete"}</span>
              </label>
            </div>

            <div className="space-y-2.5 text-xs text-gray-300">
              <div>
                <span className="font-semibold text-gray-400 uppercase tracking-wider text-[10px]">
                  Focus
                </span>
                <p className="mt-0.5 text-gray-200">{d.focus}</p>
              </div>

              {d.files && d.files.length > 0 && (
                <div>
                  <span className="font-semibold text-gray-400 uppercase tracking-wider text-[10px]">
                    Files to Read
                  </span>
                  <div className="flex flex-wrap gap-1.5 mt-1">
                    {d.files.map((f, i) => (
                      <span
                        key={i}
                        className="font-mono text-[11px] px-2 py-0.5 rounded bg-[#0d1117] border border-[#30363d] text-blue-400"
                      >
                        {f}
                      </span>
                    ))}
                  </div>
                </div>
              )}

              {d.why_it_matters && (
                <div>
                  <span className="font-semibold text-gray-400 uppercase tracking-wider text-[10px]">
                    Why It Matters
                  </span>
                  <p className="mt-0.5 text-gray-300">{d.why_it_matters}</p>
                </div>
              )}

              {d.exercise && (
                <div className="bg-[#0d1117] border border-[#30363d] p-3 rounded-lg mt-2">
                  <span className="font-semibold text-emerald-400 uppercase tracking-wider text-[10px] block mb-1">
                    Hands-On Exercise
                  </span>
                  <p className="text-gray-200">{d.exercise}</p>
                </div>
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
}
