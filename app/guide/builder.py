"""Phase 5a: merge crew outputs into one Guide and render it as Markdown."""
import structlog

from ..models import Guide, LearningPlan, Quiz
from ..security import sanitize_markdown

logger = structlog.get_logger(__name__)


def build_guide(job: dict, outputs: dict, stats: dict) -> Guide:
    plan: LearningPlan | None = outputs.get("plan")
    quiz: Quiz | None = outputs.get("quiz")

    if plan is None or quiz is None:
        raise RuntimeError(
            "The crew did not return a valid plan/quiz. "
            "Try again or use a stronger model (LLM_MODEL=gpt-4o)."
        )

    # Sanitise LLM-generated Markdown before persisting
    arch_md = sanitize_markdown(outputs.get("map_md") or "")
    hist_md = sanitize_markdown(outputs.get("history_md") or "")

    return Guide(
        repo=job["repo"],
        level=job["level"],
        goal=job["goal"],
        architecture_md=arch_md,
        history_md=hist_md,
        plan=plan,
        quiz=quiz,
        stats=stats,
    )


def render_markdown(g: Guide) -> str:
    out = [
        f"# Onboarding Guide: {g.repo}",
        f"_Level: {g.level} | Goal: {g.goal}_",
        "",
        "## Architecture",
        g.architecture_md,
        "",
        "## Why it is built this way",
        g.history_md,
        "",
        "## 7-Day Learning Path",
        "",
    ]
    quizzes = {d.day: d for d in g.quiz.days}
    for d in g.plan.days:
        out += [
            f"### Day {d.day}: {d.title}",
            f"**Focus:** {d.focus}",
            "",
            "**Read:** " + ", ".join(f"`{f}`" for f in d.files),
            "",
            f"**Why it matters:** {d.why_it_matters}",
            "",
            f"**Exercise:** {d.exercise}",
            "",
        ]
        dq = quizzes.get(d.day)
        if dq:
            out.append("**Quiz**")
            for i, q in enumerate(dq.questions, 1):
                out.append(f"{i}. {q.question}")
                for j, o in enumerate(q.options):
                    out.append(f"   - {'abcd'[j] if j < 4 else str(j)}) {o}")
                ans = q.options[q.answer_index] if 0 <= q.answer_index < len(q.options) else "?"
                out.append(f"   - _Answer: {ans}. {q.explanation}_")
            out.append("")
    return "\n".join(out)
