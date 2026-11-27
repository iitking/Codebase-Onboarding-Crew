"use client";

interface DayPlan {
  day: number;
  title: string;
}

interface Props {
  days: DayPlan[];
  completedDays: number[];
  activeDay: number;
  onSelectDay: (day: number) => void;
}

export default function WeekOverview({ days, completedDays, activeDay, onSelectDay }: Props) {
  return (
    <div className="bg-[#161b22] border border-[#30363d] rounded-xl p-5 shadow-md mb-6">
      <div className="flex items-center justify-between mb-3">
        <h3 className="text-xs font-bold uppercase tracking-wider text-gray-400">
          7-Day Onboarding Progress
        </h3>
        <span className="text-xs text-gray-400 font-mono">
          {completedDays.length} / {days.length} Days Complete
        </span>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-4 md:grid-cols-7 gap-2.5">
        {days.map((d) => {
          const isDone = completedDays.includes(d.day);
          const isActive = activeDay === d.day;

          return (
            <button
              key={d.day}
              onClick={() => onSelectDay(d.day)}
              className={`p-3 rounded-lg border text-center transition flex flex-col items-center justify-between min-h-[72px] ${
                isDone
                  ? "bg-emerald-950/40 border-emerald-600/50 text-emerald-300"
                  : isActive
                  ? "bg-blue-950/40 border-blue-500 text-blue-200"
                  : "bg-[#0d1117] border-[#30363d] text-gray-400 hover:border-gray-500"
              }`}
            >
              <span className="text-xs font-bold uppercase">Day {d.day}</span>
              <span className="text-[11px] truncate max-w-full font-medium mt-1">
                {isDone ? "✓ Done" : "In Progress"}
              </span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
