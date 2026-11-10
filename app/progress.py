"""Phase 7a: score quizzes and identify the learner's weak topics."""
from collections import Counter


def score_quiz(guide: dict, submitted: list[dict]) -> dict:
    by_day = {d["day"]: d for d in guide["quiz"]["days"]}
    results: list[dict] = []
    weak: Counter = Counter()

    for sub in submitted:
        day_data = by_day.get(sub["day"])
        if not day_data:
            continue
        questions = day_data["questions"]
        correct = 0
        for q, ans in zip(questions, sub["answers"]):
            if isinstance(ans, int) and ans == q["answer_index"]:
                correct += 1
            else:
                weak[q.get("topic", "general")] += 1
        total = len(questions)
        results.append(
            {
                "day": sub["day"],
                "correct": correct,
                "total": total,
                "score": round(100 * correct / max(1, total)),
            }
        )

    return {
        "results": results,
        "weak_topics": [t for t, _ in weak.most_common(5)],
    }
