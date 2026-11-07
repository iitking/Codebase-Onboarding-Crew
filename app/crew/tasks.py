"""Phase 4b: tasks and the hand-offs between agents (context=[...])."""
from crewai import Task

from ..models import LearningPlan, Quiz


def build_tasks(a: dict, parallel: bool = False) -> dict:
    map_task = Task(
        description=(
            "Analyze the repository {repo}. Start with Get Repo Overview, then read entry points and core modules.\n"
            "Produce Markdown with these sections: 'Summary' (what the project does), 'Key modules' (table: path | "
            "responsibility), 'Entry points', 'Data flow', and an 'Architecture diagram' as a ```mermaid flowchart TD block "
            "(max 12 nodes, simple labels, no special characters in node ids)."),
        expected_output="Markdown with a module table and one valid mermaid flowchart.",
        agent=a["cartographer"], async_execution=parallel)

    history_task = Task(
        description=(
            "For the 5 to 8 most important modules/features of {repo}, use Search History and File History to find the "
            "commits, PRs or issues that explain why they exist and how they evolved.\n"
            "Output a Markdown timeline: '- **YYYY-MM**: decision (why) [ref]' where [ref] is a commit SHA or #number "
            "you actually found. Never cite something you did not see in tool output. Add a short 'Key decisions' summary."),
        expected_output="A cited decision timeline in Markdown.",
        agent=a["historian"], async_execution=parallel)

    learning_task = Task(
        description=(
            "Using the architecture map and decision timeline, build EXACTLY 7 days (day 1..7) for a learner with "
            "level={level} and goal={goal}.\nEach day needs: title, focus, 2-4 real file paths to read (verify with "
            "List Directory/Read File), why_it_matters (reference a historical decision when relevant), one hands-on "
            "exercise, and 2-3 short topic tags. Progress from big picture -> core flow -> deep dives -> first contribution."),
        expected_output="A LearningPlan with 7 days.",
        agent=a["tutor"], context=[map_task, history_task], output_pydantic=LearningPlan)

    quiz_task = Task(
        description=(
            "For each of the 7 days in the plan write 4 multiple-choice questions (4 options each, answer_index 0-3). "
            "At least 1 question per day must be a 'why was it built this way' question based on the history. "
            "Set each question's topic to one of that day's topic tags and add a one-sentence explanation."),
        expected_output="A Quiz with 7 days of questions.",
        agent=a["quizzer"], context=[learning_task, history_task], output_pydantic=Quiz)

    return {"map": map_task, "history": history_task, "learning": learning_task, "quiz": quiz_task}
