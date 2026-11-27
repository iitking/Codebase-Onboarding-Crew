"use client";

import { useEffect, useState } from "react";
import { getJobStatus } from "@/lib/api";

interface Props {
  jobId: string;
  onComplete: () => void;
}

export default function ProgressBar({ jobId, onComplete }: Props) {
  const [progress, setProgress] = useState(5);
  const [message, setMessage] = useState("Starting pipeline…");
  const [log, setLog] = useState<string[]>([]);
  const [status, setStatus] = useState("queued");

  useEffect(() => {
    let es: EventSource | null = null;
    let timer: NodeJS.Timeout | null = null;

    // Try Server-Sent Events first
    try {
      es = new EventSource(`/status/${jobId}/stream`);
      es.onmessage = (e) => {
        setLog((prev) => [...prev, e.data]);
      };
      es.addEventListener("done", (e) => {
        setStatus(e.data);
        if (e.data === "done") {
          setProgress(100);
          onComplete();
        }
        es?.close();
      });
      es.onerror = () => {
        es?.close();
        // Fall back to polling
        startPolling();
      };
    } catch (_) {
      startPolling();
    }

    function startPolling() {
      timer = setInterval(async () => {
        try {
          const data = await getJobStatus(jobId);
          setProgress(data.progress || 0);
          setMessage(data.message || "");
          setStatus(data.status);
          if (data.log) setLog(data.log);

          if (data.status === "done") {
            clearInterval(timer!);
            onComplete();
          } else if (data.status === "error") {
            clearInterval(timer!);
          }
        } catch (_) {}
      }, 1500);
    }

    return () => {
      if (es) es.close();
      if (timer) clearInterval(timer);
    };
  }, [jobId, onComplete]);

  return (
    <div className="bg-[#161b22] border border-[#30363d] rounded-xl p-6 shadow-xl max-w-3xl mx-auto my-8">
      <div className="flex items-center justify-between mb-2">
        <div className="flex items-center gap-2">
          <span className="animate-spin inline-block w-4 h-4 border-2 border-blue-400 border-t-transparent rounded-full" />
          <span className="text-sm font-semibold text-gray-200">{message}</span>
        </div>
        <span className="text-xs font-mono text-gray-400">{progress}%</span>
      </div>

      <div className="w-full bg-[#21262d] rounded-full h-2.5 overflow-hidden">
        <div
          className="bg-blue-500 h-2.5 rounded-full transition-all duration-300"
          style={{ width: `${progress}%` }}
        />
      </div>

      <div className="mt-4 bg-[#0d1117] border border-[#30363d] rounded-lg p-3 max-h-48 overflow-y-auto font-mono text-xs text-gray-400 space-y-1">
        {log.map((line, i) => (
          <div key={i} className={i === log.length - 1 ? "text-gray-200" : ""}>
            {line}
          </div>
        ))}
      </div>
    </div>
  );
}
