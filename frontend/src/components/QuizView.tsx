"use client";

import { useState } from "react";
import { adaptPlan, submitQuizAnswers } from "@/lib/api";

interface Question {
  question: string;
  options: string[];
  answer_index: number;
  explanation: string;
  topic: string;
}

interface DayQuiz {
  day: number;
  questions: Question[];
}

interface Props {
  jobId: string;
  quizzes: DayQuiz[];
  onAdapted: () => void;
}

export default function QuizView({ jobId, quizzes, onAdapted }: Props) {
  const [selectedDay, setSelectedDay] = useState(1);
  const [selectedAnswers, setSelectedAnswers] = useState<Record<number, Record<number, number>>>({});
  const [results, setResults] = useState<any | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [adapting, setAdapting] = useState(false);

  const currentQuiz = quizzes.find((q) => q.day === selectedDay);

  const handleSelectOption = (qIdx: number, optIdx: number) => {
    setSelectedAnswers((prev) => ({
      ...prev,
      [selectedDay]: {
        ...(prev[selectedDay] || {}),
        [qIdx]: optIdx,
      },
    }));
  };

  const handleSubmit = async () => {
    setSubmitting(true);
    try {
      const answersPayload = quizzes.map((q) => {
        const dayAns = selectedAnswers[q.day] || {};
        return {
          day: q.day,
          answers: q.questions.map((_, i) => (dayAns[i] !== undefined ? dayAns[i] : -1)),
        };
      });

      const res = await submitQuizAnswers(jobId, answersPayload);
      setResults(res);
    } catch (err: any) {
      alert(err.message || "Failed to submit quiz answers");
    } finally {
      setSubmitting(false);
    }
  };

  const handleAdapt = async () => {
    setAdapting(true);
    try {
      await adaptPlan(jobId);
      onAdapted();
    } catch (err: any) {
      alert(err.message || "Failed to trigger adaptive re-planning");
    } finally {
      setAdapting(false);
    }
  };

  return (
    <div className="bg-[#161b22] border border-[#30363d] rounded-xl p-6 shadow-md space-y-6">
      <div className="flex items-center justify-between border-b border-[#30363d] pb-4 flex-wrap gap-3">
        <div className="flex items-center gap-2">
          <span className="text-xl">✍️</span>
          <h2 className="text-lg font-bold text-gray-100">Daily Knowledge & Architecture Quiz</h2>
        </div>

        {/* Day selector buttons */}
        <div className="flex gap-1.5 flex-wrap">
          {quizzes.map((q) => (
            <button
              key={q.day}
              onClick={() => setSelectedDay(q.day)}
              className={`px-3 py-1 text-xs font-semibold rounded-lg border transition ${
                selectedDay === q.day
                  ? "bg-blue-600 text-white border-blue-500"
                  : "bg-[#0d1117] text-gray-400 border-[#30363d] hover:text-white"
              }`}
            >
              Day {q.day}
            </button>
          ))}
        </div>
      </div>

      {currentQuiz && (
        <div className="space-y-6">
          {currentQuiz.questions.map((q, qi) => {
            const chosen = selectedAnswers[selectedDay]?.[qi];
            const isScored = results !== null;
            const isCorrect = isScored && chosen === q.answer_index;

            return (
              <div key={qi} className="bg-[#0d1117] border border-[#30363d] rounded-xl p-4 space-y-3">
                <div className="flex items-start justify-between gap-2">
                  <p className="text-sm font-semibold text-gray-200">
                    {qi + 1}. {q.question}
                  </p>
                  <span className="text-[10px] uppercase font-mono px-2 py-0.5 rounded bg-[#21262d] text-gray-400 border border-[#30363d]">
                    {q.topic}
                  </span>
                </div>

                <div className="space-y-2">
                  {q.options.map((opt, oi) => {
                    let optClass = "bg-[#161b22] border-[#30363d] text-gray-300";
                    if (isScored) {
                      if (oi === q.answer_index) {
                        optClass = "bg-emerald-950/60 border-emerald-500 text-emerald-200";
                      } else if (chosen === oi && chosen !== q.answer_index) {
                        optClass = "bg-red-950/60 border-red-500 text-red-200";
                      }
                    } else if (chosen === oi) {
                      optClass = "bg-blue-950/60 border-blue-500 text-blue-200";
                    }

                    return (
                      <label
                        key={oi}
                        onClick={() => !isScored && handleSelectOption(qi, oi)}
                        className={`flex items-center gap-3 p-2.5 rounded-lg border text-xs cursor-pointer transition select-none ${optClass}`}
                      >
                        <input
                          type="radio"
                          name={`q_${selectedDay}_${qi}`}
                          checked={chosen === oi}
                          onChange={() => {}}
                          disabled={isScored}
                          className="text-blue-500"
                        />
                        <span>{opt}</span>
                      </label>
                    );
                  })}
                </div>

                {isScored && (
                  <div className="mt-2 text-xs text-gray-400 italic bg-[#161b22] p-2.5 rounded border border-[#30363d]">
                    💡 {q.explanation}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}

      {/* Results and Adapt Button */}
      <div className="pt-4 border-t border-[#30363d] flex items-center justify-between flex-wrap gap-4">
        <div>
          {results && (
            <div className="text-xs text-gray-300 space-y-1">
              <span className="font-semibold text-emerald-400">Quiz Scored!</span>
              {results.weak_topics && results.weak_topics.length > 0 && (
                <div className="text-amber-400">
                  Weak areas detected: {results.weak_topics.join(", ")}
                </div>
              )}
            </div>
          )}
        </div>

        <div className="flex items-center gap-3">
          {results && results.weak_topics && results.weak_topics.length > 0 && (
            <button
              onClick={handleAdapt}
              disabled={adapting}
              className="bg-amber-600 hover:bg-amber-500 disabled:opacity-50 text-white font-semibold text-xs px-4 py-2 rounded-lg transition"
            >
              {adapting ? "Adapting Plan…" : "✨ Adapt Plan to My Weak Topics"}
            </button>
          )}

          <button
            onClick={handleSubmit}
            disabled={submitting}
            className="bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white font-semibold text-xs px-5 py-2 rounded-lg transition shadow"
          >
            {submitting ? "Scoring…" : "Submit Quiz Answers"}
          </button>
        </div>
      </div>
    </div>
  );
}
