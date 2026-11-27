"use client";

import { useState } from "react";
import { startAnalysis } from "@/lib/api";

interface Props {
  onJobStarted: (jobId: string) => void;
}

export default function AnalysisForm({ onJobStarted }: Props) {
  const [repoUrl, setRepoUrl] = useState("");
  const [level, setLevel] = useState("intermediate");
  const [goal, setGoal] = useState("understand the codebase and make my first contribution");
  const [githubToken, setGithubToken] = useState("");
  const [showPrivateOptions, setShowPrivateOptions] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    if (!repoUrl.trim()) {
      setError("Please enter a GitHub repository URL.");
      return;
    }

    if (!repoUrl.includes("github.com/")) {
      setError("Only GitHub repositories (https://github.com/owner/repo) are supported.");
      return;
    }

    setLoading(true);
    try {
      const res = await startAnalysis({
        repo_url: repoUrl.trim(),
        level,
        goal: goal.trim(),
        github_token: githubToken.trim() || undefined,
      });
      onJobStarted(res.job_id);
    } catch (err: any) {
      setError(err.message || "Failed to start analysis. Check backend server.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="bg-[#161b22] border border-[#30363d] rounded-xl p-6 shadow-xl max-w-3xl mx-auto">
      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <label className="block text-xs font-semibold uppercase text-gray-400 mb-1.5 tracking-wider">
            GitHub Repository URL
          </label>
          <input
            type="url"
            value={repoUrl}
            onChange={(e) => setRepoUrl(e.target.value)}
            placeholder="https://github.com/pallets/flask"
            className="w-full bg-[#0d1117] border border-[#30363d] rounded-lg px-3.5 py-2.5 text-sm text-gray-100 placeholder-gray-500 focus:outline-none focus:border-blue-500 transition"
            required
          />
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-semibold uppercase text-gray-400 mb-1.5 tracking-wider">
              Experience Level
            </label>
            <select
              value={level}
              onChange={(e) => setLevel(e.target.value)}
              className="w-full bg-[#0d1117] border border-[#30363d] rounded-lg px-3.5 py-2.5 text-sm text-gray-100 focus:outline-none focus:border-blue-500 transition"
            >
              <option value="beginner">Beginner (gentle, foundation first)</option>
              <option value="intermediate">Intermediate (standard developer)</option>
              <option value="senior">Senior (deep dive, internals & perf)</option>
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase text-gray-400 mb-1.5 tracking-wider">
              Onboarding Goal
            </label>
            <input
              type="text"
              value={goal}
              onChange={(e) => setGoal(e.target.value)}
              className="w-full bg-[#0d1117] border border-[#30363d] rounded-lg px-3.5 py-2.5 text-sm text-gray-100 focus:outline-none focus:border-blue-500 transition"
              required
            />
          </div>
        </div>

        {/* Private Repo Option Accordion */}
        <div className="border border-[#30363d] rounded-lg bg-[#0d1117] p-3 text-xs">
          <button
            type="button"
            onClick={() => setShowPrivateOptions(!showPrivateOptions)}
            className="flex items-center justify-between w-full font-medium text-gray-300 hover:text-white"
          >
            <span>🔒 Private Repository Support</span>
            <span>{showPrivateOptions ? "▲" : "▼"}</span>
          </button>

          {showPrivateOptions && (
            <div className="mt-2.5 pt-2.5 border-t border-[#30363d] space-y-1.5">
              <label className="block text-gray-400">
                GitHub Personal Access Token (PAT)
              </label>
              <input
                type="password"
                value={githubToken}
                onChange={(e) => setGithubToken(e.target.value)}
                placeholder="ghp_xxxxxxxxxxxxxxxxxxxx"
                className="w-full bg-[#161b22] border border-[#30363d] rounded px-3 py-1.5 text-sm text-gray-100 placeholder-gray-600 focus:outline-none focus:border-blue-500"
              />
              <p className="text-gray-500 text-[11px]">
                Tokens are masked in all logs and used only for authenticating clone and GitHub API calls.
              </p>
            </div>
          )}
        </div>

        {error && (
          <div className="p-3 bg-red-950/40 border border-red-800 text-red-300 rounded-lg text-sm">
            ❌ {error}
          </div>
        )}

        <div className="flex justify-end pt-2">
          <button
            type="submit"
            disabled={loading}
            className="inline-flex items-center gap-2 bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white font-semibold text-sm px-5 py-2.5 rounded-lg transition shadow-md"
          >
            {loading ? (
              <>
                <span className="animate-spin inline-block w-4 h-4 border-2 border-white border-t-transparent rounded-full" />
                <span>Kickoff Crew…</span>
              </>
            ) : (
              <>
                <span>🚀</span>
                <span>Analyze Repository</span>
              </>
            )}
          </button>
        </div>
      </form>
    </div>
  );
}
