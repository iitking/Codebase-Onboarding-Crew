"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { getUserJobs, getUserSavedGuides } from "@/lib/api";
import { useAuth } from "@/lib/auth";

export default function DashboardPage() {
  const { user, loading: authLoading, isAuthenticated } = useAuth();
  const [jobs, setJobs] = useState<any[]>([]);
  const [savedGuides, setSavedGuides] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!authLoading && !isAuthenticated) {
      window.location.href = "/login";
      return;
    }

    if (isAuthenticated) {
      Promise.all([getUserJobs(), getUserSavedGuides()])
        .then(([jobsData, savedData]) => {
          setJobs(jobsData || []);
          setSavedGuides(savedData || []);
        })
        .catch(console.error)
        .finally(() => setLoading(false));
    }
  }, [authLoading, isAuthenticated]);

  if (authLoading || loading) {
    return (
      <div className="py-20 text-center text-sm text-gray-400">
        <span className="animate-spin inline-block w-6 h-6 border-2 border-blue-500 border-t-transparent rounded-full mb-2" />
        <p>Loading your dashboard…</p>
      </div>
    );
  }

  return (
    <div className="space-y-8">
      {/* Header */}
      <div className="flex items-center justify-between border-b border-[#30363d] pb-4 flex-wrap gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">
            Welcome, {user?.username}! 👋
          </h1>
          <p className="text-xs text-gray-400 mt-1">
            Track your onboarded codebases, day-by-day learning progress, and quiz history.
          </p>
        </div>
        <Link
          href="/"
          className="bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold px-4 py-2 rounded-lg transition"
        >
          + Analyze New Repo
        </Link>
      </div>

      {/* Bookmarked / Saved Guides */}
      <div className="space-y-3">
        <h2 className="text-sm font-bold uppercase tracking-wider text-gray-300">
          ⭐ Bookmarked Guides ({savedGuides.length})
        </h2>

        {savedGuides.length === 0 ? (
          <div className="p-6 bg-[#161b22] border border-[#30363d] rounded-xl text-center text-xs text-gray-400">
            No saved guides yet. When viewing any guide, click &quot;Save Guide&quot; to bookmark it here.
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {savedGuides.map((g) => {
              const compDays = g.user_progress?.completed_days?.length || 0;
              return (
                <div
                  key={g.id}
                  className="bg-[#161b22] border border-[#30363d] rounded-xl p-5 space-y-3"
                >
                  <div className="flex items-start justify-between">
                    <div>
                      <h3 className="font-bold text-white text-sm">{g.repo}</h3>
                      <p className="text-[11px] text-gray-400">{g.goal}</p>
                    </div>
                    <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-blue-950 text-blue-400 border border-blue-800/40">
                      {compDays}/7 Days
                    </span>
                  </div>

                  <div className="flex items-center gap-2 pt-2 border-t border-[#30363d]">
                    <a
                      href={`/guide/${g.id}/pdf`}
                      download
                      className="text-xs font-medium text-gray-300 hover:text-white px-2.5 py-1 bg-[#0d1117] border border-[#30363d] rounded"
                    >
                      PDF
                    </a>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Recent Analysis Jobs */}
      <div className="space-y-3">
        <h2 className="text-sm font-bold uppercase tracking-wider text-gray-300">
          🕒 All Analyzed Repositories ({jobs.length})
        </h2>

        {jobs.length === 0 ? (
          <div className="p-6 bg-[#161b22] border border-[#30363d] rounded-xl text-center text-xs text-gray-400">
            No repositories analyzed yet.
          </div>
        ) : (
          <div className="space-y-2">
            {jobs.map((j) => (
              <div
                key={j.id}
                className="bg-[#161b22] border border-[#30363d] rounded-lg p-4 flex items-center justify-between text-xs"
              >
                <div>
                  <span className="font-semibold text-white text-sm">{j.repo}</span>
                  <div className="text-gray-400 mt-0.5">
                    Level: {j.level} · Status:{" "}
                    <span
                      className={
                        j.status === "done"
                          ? "text-emerald-400 font-semibold"
                          : j.status === "error"
                          ? "text-red-400"
                          : "text-blue-400"
                      }
                    >
                      {j.status}
                    </span>
                  </div>
                </div>

                <div className="flex items-center gap-2">
                  <a
                    href={`/guide/${j.id}/pdf`}
                    download
                    className="px-3 py-1 bg-[#0d1117] border border-[#30363d] rounded text-gray-300 hover:text-white"
                  >
                    PDF
                  </a>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
