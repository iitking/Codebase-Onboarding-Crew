"use client";

import { useState } from "react";
import AnalysisForm from "@/components/AnalysisForm";
import ProgressBar from "@/components/ProgressBar";
import ArchitectureView from "@/components/ArchitectureView";
import HistoryView from "@/components/HistoryView";
import PlanView from "@/components/PlanView";
import QuizView from "@/components/QuizView";
import WeekOverview from "@/components/WeekOverview";
import { getGuide, toggleDayCompletion, toggleSaveGuide } from "@/lib/api";

export default function HomePage() {
  const [jobId, setJobId] = useState<string | null>(null);
  const [guide, setGuide] = useState<any | null>(null);
  const [activeTab, setActiveTab] = useState<"arch" | "history" | "plan" | "quiz">("arch");
  const [completedDays, setCompletedDays] = useState<number[]>([]);
  const [isSaved, setIsSaved] = useState(false);

  const handleJobStarted = (id: string) => {
    setJobId(id);
    setGuide(null);
  };

  const handleJobCompleted = async () => {
    if (!jobId) return;
    try {
      const g = await getGuide(jobId);
      setGuide(g);
    } catch (err) {
      console.error("Failed to load guide:", err);
    }
  };

  const handleToggleDay = async (day: number, completed: boolean) => {
    if (!jobId) return;
    try {
      await toggleDayCompletion(jobId, day, completed);
      setCompletedDays((prev) =>
        completed ? [...prev, day] : prev.filter((d) => d !== day)
      );
    } catch (_) {
      // Local state fallback if unauthenticated
      setCompletedDays((prev) =>
        completed ? [...prev, day] : prev.filter((d) => d !== day)
      );
    }
  };

  const handleToggleSave = async () => {
    if (!jobId) return;
    try {
      const res = await toggleSaveGuide(jobId);
      setIsSaved(res.saved);
    } catch (_) {
      setIsSaved(!isSaved);
    }
  };

  return (
    <div className="space-y-8">
      {/* Hero Header */}
      <div className="text-center space-y-2 max-w-2xl mx-auto">
        <h1 className="text-3xl font-extrabold tracking-tight text-white sm:text-4xl">
          Point a crew of AI agents at any{" "}
          <span className="text-blue-500">GitHub repo</span>
        </h1>
        <p className="text-sm text-gray-400">
          They map architecture, unearth the commit history to explain <em>why</em>{" "}
          things were built, and generate an interactive 7-day guide with quizzes.
        </p>
      </div>

      {/* Analysis Form */}
      {!guide && <AnalysisForm onJobStarted={handleJobStarted} />}

      {/* Progress & SSE Stream */}
      {jobId && !guide && (
        <ProgressBar jobId={jobId} onComplete={handleJobCompleted} />
      )}

      {/* Render Guide when ready */}
      {guide && (
        <div className="space-y-6">
          {/* Guide Header Banner */}
          <div className="bg-[#161b22] border border-[#30363d] rounded-xl p-6 shadow-md flex items-center justify-between flex-wrap gap-4">
            <div>
              <div className="flex items-center gap-2">
                <span className="text-xl">📘</span>
                <h2 className="text-xl font-bold text-white">{guide.repo}</h2>
              </div>
              <p className="text-xs text-gray-400 mt-1">
                Level: <span className="text-gray-200 capitalize">{guide.level}</span> · Goal:{" "}
                <span className="text-gray-200">{guide.goal}</span>
              </p>
            </div>

            <div className="flex items-center gap-2.5">
              <button
                onClick={handleToggleSave}
                className={`px-3 py-1.5 rounded-lg text-xs font-semibold border transition ${
                  isSaved
                    ? "bg-amber-950/60 border-amber-600 text-amber-300"
                    : "bg-[#0d1117] border-[#30363d] text-gray-300 hover:text-white"
                }`}
              >
                {isSaved ? "★ Saved Guide" : "☆ Save Guide"}
              </button>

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
                className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-blue-600 hover:bg-blue-500 text-white transition shadow"
              >
                📄 Download PDF
              </a>

              <button
                onClick={() => {
                  setGuide(null);
                  setJobId(null);
                }}
                className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-[#21262d] text-gray-300 hover:text-white transition"
              >
                ↺ New Repo
              </button>
            </div>
          </div>

          {/* Week Overview */}
          <WeekOverview
            days={guide.plan?.days || []}
            completedDays={completedDays}
            activeDay={1}
            onSelectDay={() => setActiveTab("plan")}
          />

          {/* Guide Tabs */}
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

          {/* Tab Contents */}
          {activeTab === "arch" && <ArchitectureView markdown={guide.architecture_md} />}
          {activeTab === "history" && <HistoryView markdown={guide.history_md} />}
          {activeTab === "plan" && (
            <PlanView
              days={guide.plan?.days || []}
              completedDays={completedDays}
              onToggleDay={handleToggleDay}
            />
          )}
          {activeTab === "quiz" && (
            <QuizView
              jobId={jobId!}
              quizzes={guide.quiz?.days || []}
              onAdapted={handleJobCompleted}
            />
          )}
        </div>
      )}
    </div>
  );
}
