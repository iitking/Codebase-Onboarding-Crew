"""Phase 4c: assemble and run the crew; adaptive re-planning (Phase 7)."""
import json
import re

import structlog
from crewai import Crew, Process, Task

from .. import config
from ..models import LearningPlan, Quiz
from .agents import build_agents, build_llm
from .tasks import build_tasks

logger = structlog.get_logger(__name__)


def _model_from(task, model_cls):
    """Prefer CrewAI structured output; fall back to JSON parsing from raw text."""
    out = task.output
    if out is None:
        return None
    if getattr(out, "pydantic", None) is not None:
        return out.pydantic
    # Try to extract JSON block from raw text
    raw = out.raw or ""
    # Try to find JSON object (possibly inside a code block)
    for pattern in (r"```(?:json)?\s*(\{.*?\})\s*```", r"(\{.*\})"):
        m = re.search(pattern, raw, re.DOTALL)
        if m:
            try:
                return model_cls.model_validate_json(m.group(1))
            except Exception:
                continue
    return None


def run_crew(repo: str, level: str, goal: str, on_event=None) -> dict:
    llm = build_llm()
    agents = build_agents(llm)
    tasks = build_tasks(agents, parallel=config.PARALLEL_AGENTS)

    def _done(out):
        if on_event:
            agent_name = getattr(out, "agent", "agent")
            on_event(f"✓ {agent_name} finished")

    crew = Crew(
        agents=list(agents.values()),
        tasks=[tasks["map"], tasks["history"], tasks["learning"], tasks["quiz"]],
        process=Process.sequential,
        task_callback=_done,
        verbose=True,
    )
    logger.info("crew_kickoff", repo=repo, level=level)
    crew.kickoff(inputs={"repo": repo, "level": level, "goal": goal})
    logger.info("crew_done", repo=repo)

    plan = _model_from(tasks["learning"], LearningPlan)
    quiz = _model_from(tasks["quiz"], Quiz)

    if plan is None or quiz is None:
        raise RuntimeError(
            "The crew did not return a valid plan/quiz. "
            "Try again or use a stronger model (LLM_MODEL=gpt-4o)."
        )

    return {
        "map_md": tasks["map"].output.raw,
        "history_md": tasks["history"].output.raw,
        "plan": plan,
        "quiz": quiz,
    }


def adapt_plan(
    repo: str,
    level: str,
    goal: str,
    plan: dict,
    quiz: dict,
    weak_topics: list[str],
    completed_days: int,
) -> tuple:
    """Phase 7: re-plan remaining days around the learner's weak topics."""
    llm = build_llm()
    ag = build_agents(llm)

    plan_task = Task(
        description=(
            f"Learner level={level}, goal={goal}, repo={repo}. "
            f"They finished days 1..{completed_days} and were weak on: {weak_topics}.\n"
            f"Current plan JSON:\n{json.dumps(plan)}\n\n"
            f"Return the FULL 7-day plan. Keep days 1..{completed_days} unchanged. "
            "Rewrite the remaining days so the weak topics get review plus an easier "
            "exercise first, then continue toward the goal. Only use real files."
        ),
        expected_output="A LearningPlan with 7 days.",
        agent=ag["tutor"],
        output_pydantic=LearningPlan,
    )
    quiz_task = Task(
        description=(
            f"Write 4 multiple-choice questions (4 options, answer_index 0-3, topic tags) "
            f"for each day from {completed_days + 1} to 7 of the revised plan. "
            "Include day numbers."
        ),
        expected_output="A Quiz covering the remaining days.",
        agent=ag["quizzer"],
        context=[plan_task],
        output_pydantic=Quiz,
    )

    logger.info("adapt_plan_kickoff", repo=repo, completed_days=completed_days)
    Crew(
        agents=[ag["tutor"], ag["quizzer"]],
        tasks=[plan_task, quiz_task],
        process=Process.sequential,
        verbose=True,
    ).kickoff()

    return _model_from(plan_task, LearningPlan), _model_from(quiz_task, Quiz)
