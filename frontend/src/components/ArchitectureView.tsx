"use client";

interface Props {
  markdown: string;
}

export default function ArchitectureView({ markdown }: Props) {
  return (
    <div className="bg-[#161b22] border border-[#30363d] rounded-xl p-6 shadow-md">
      <div className="flex items-center gap-2 mb-4 border-b border-[#30363d] pb-3">
        <span className="text-xl">🗺️</span>
        <h2 className="text-lg font-bold text-gray-100">Architecture Map & Module Boundaries</h2>
      </div>
      <div className="prose prose-invert max-w-none text-sm text-gray-300 leading-relaxed space-y-4">
        <pre className="bg-[#0d1117] border border-[#30363d] p-4 rounded-lg whitespace-pre-wrap font-sans text-sm">
          {markdown}
        </pre>
      </div>
    </div>
  );
}
