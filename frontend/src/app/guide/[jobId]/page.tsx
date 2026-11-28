"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import ArchitectureView from "@/components/ArchitectureView";
import HistoryView from "@/components/HistoryView";
import PlanView from "@/components/PlanView";
import QuizView from "@/components/QuizView";
import WeekOverview from "@/components/WeekOverview";
import { getGuide, toggleDayCompletion, toggleSaveGuide } from "@/lib/api";

export default function GuideDetailPage() {
  const params = useParams();
  const jobId = params?.jobId as string;

  const [guide, setGuide] = useState<any | null>(null);
  const [activeTab, setActiveTab] = useState<"arch" | "history" | "plan" | "quiz">("arch");
  const [completedDays, setCompletedDays] = useState<number[]>([]);
  const [isSaved, setIsSaved] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!jobId) return;
    getGuide(jobId)
      .then(setGuide)
      .catch(console.error)
      .finally(() => setLoading(false));
  }, [jobId]);

  if (loading) {
    return (
      <div className="py-20 text-center text-sm text-gray-400">
        <span className="animate-spin inline-block w-6 h-6 border-2 border-blue-500 border-t-transparent rounded-full mb-2" />
        <p>Loading guide {jobId}…</p>
      </div>
    );
  }

  if (!guide) {
    return (
      <div className="p-8 text-center bg-[#161b22] border border-[#30363d] rounded-xl text-sm text-gray-300">
        Guide not found or still running.
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="bg-[#161b22] border border-[#30363d] rounded-xl p-6 shadow-md flex items-center justify-between flex-wrap gap-4">
        <div>
          <div className="flex items-center gap-2">
            <span className="text-xl">📘</span>
            <h1 className="text-xl font-bold text-white">{guide.repo}</h1>
          </div>
          <p className="text-xs text-gray-400 mt-1">
            Level: <span className="text-gray-200 capitalize">{guide.level}</span> · Goal:{" "}
            <span className="text-gray-200">{guide.goal}</span>
          </p>
        </div>

        <div className="flex items-center gap-2.5">
          <a
            href={`/guide/${jobId}/markdown`}
            download
            className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-[#0d1117] border border-[#30363d] text-gray-300 hover:text-white transition"
          >
            📥 Markdown
          </a>
          <a
            href={`/guide/${jobId}/pdf`}
            download
            className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-blue-600 hover:bg-blue-500 text-white transition"
          >
            📄 PDF
          </a>
        </div>
      </div>

      <WeekOverview
        days={guide.plan?.days || []}
        completedDays={completedDays}
        activeDay={1}
        onSelectDay={() => setActiveTab("plan")}
      />

      <div className="flex border-b border-[#30363d] gap-2">
        {[
          { id: "arch", label: "🗺️ Architecture" },
          { id: "history", label: "📜 History & Decisions" },
          { id: "plan", label: "📅 7-Day Plan" },
          { id: "quiz", label: "✍️ Quizzes" },
        ].map((tab) => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id as any)}
            className={`px-4 py-2.5 text-xs font-bold transition border-b-2 -mb-[1px] ${
              activeTab === tab.id
                ? "border-blue-500 text-blue-400"
                : "border-transparent text-gray-400 hover:text-gray-200"
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {activeTab === "arch" && <ArchitectureView markdown={guide.architecture_md} />}
      {activeTab === "history" && <HistoryView markdown={guide.history_md} />}
      {activeTab === "plan" && (
        <PlanView
          days={guide.plan?.days || []}
          completedDays={completedDays}
          onToggleDay={(day, comp) => {
            toggleDayCompletion(jobId, day, comp).catch(() => {});
            setCompletedDays((prev) =>
              comp ? [...prev, day] : prev.filter((d) => d !== day)
            );
          }}
        />
      )}
      {activeTab === "quiz" && (
        <QuizView
          jobId={jobId}
          quizzes={guide.quiz?.days || []}
          onAdapted={() => getGuide(jobId).then(setGuide)}
        />
      )}
    </div>
  );
}
