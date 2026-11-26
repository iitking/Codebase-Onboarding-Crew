"use client";

import Link from "next/link";
import { useAuth } from "@/lib/auth";

export default function Navbar() {
  const { user, logout, isAuthenticated } = useAuth();

  return (
    <nav className="border-b border-[#30363d] bg-[#161b22] px-6 py-3 flex items-center justify-between sticky top-0 z-50">
      <Link href="/" className="flex items-center gap-2 font-bold text-lg text-white hover:opacity-90">
        <span className="text-xl">🤖</span>
        <span>Codebase Onboarding Crew</span>
      </Link>

      <div className="flex items-center gap-4 text-sm">
        <Link href="/" className="text-gray-300 hover:text-white transition">
          Analyze
        </Link>

        {isAuthenticated ? (
          <>
            <Link href="/dashboard" className="text-gray-300 hover:text-white transition">
              My Saved Guides
            </Link>
            <div className="flex items-center gap-3 pl-2 border-l border-[#30363d]">
              <span className="text-gray-400">👤 {user?.username}</span>
              <button
                onClick={logout}
                className="text-red-400 hover:text-red-300 transition text-xs font-semibold px-2 py-1 bg-red-950/40 rounded border border-red-800/40"
              >
                Log Out
              </button>
            </div>
          </>
        ) : (
          <div className="flex items-center gap-2">
            <Link
              href="/login"
              className="text-gray-300 hover:text-white px-3 py-1.5 rounded transition text-xs font-medium"
            >
              Sign In
            </Link>
            <Link
              href="/register"
              className="bg-blue-600 hover:bg-blue-500 text-white px-3 py-1.5 rounded transition text-xs font-semibold"
            >
              Sign Up
            </Link>
          </div>
        )}
      </div>
    </nav>
  );
}
