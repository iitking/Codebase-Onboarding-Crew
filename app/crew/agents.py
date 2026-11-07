"""Phase 4a: the four agents with configurable LLM and retry."""
import structlog
from crewai import LLM, Agent

from .. import config
from . import tools as T

logger = structlog.get_logger(__name__)


def build_llm() -> LLM:
    kwargs: dict = {
        "model": config.LLM_MODEL,
        "temperature": config.settings.llm_temperature,
        "max_retries": config.settings.llm_max_retries,
        "timeout": config.settings.llm_timeout,
    }
    if config.LLM_API_KEY:
        kwargs["api_key"] = config.LLM_API_KEY
    logger.debug("llm_config", model=config.LLM_MODEL)
    return LLM(**kwargs)


def build_agents(llm: LLM) -> dict:
    common = dict(llm=llm, verbose=True, allow_delegation=False, max_iter=15)
    return {
        "cartographer": Agent(
            role="Codebase Cartographer",
            goal=(
                "Map the architecture, entry points, modules and data flow of "
                "the repository accurately."
            ),
            backstory=(
                "A senior engineer who can understand any unfamiliar codebase quickly. "
                "You only state what you verified in the code, and you always name real file paths."
            ),
            tools=[T.get_repo_overview, T.list_directory, T.read_file, T.search_code],
            **common,
        ),
        "historian": Agent(
            role="Codebase Historian",
            goal=(
                "Explain WHY key design decisions were made, using commits, PRs and "
                "issues as evidence."
            ),
            backstory=(
                "An engineer who treats git history as documentation. You never invent a reason: "
                "every claim cites a commit SHA or PR/issue number you actually found."
            ),
            tools=[T.search_history, T.file_history, T.search_code],
            **common,
        ),
        "tutor": Agent(
            role="Onboarding Tutor",
            goal=(
                "Create a realistic 7-day learning path tailored to the learner's level and goal."
            ),
            backstory=(
                "A patient mentor who knows what a new teammate needs each day. "
                "You only recommend files that exist in the repository."
            ),
            tools=[T.list_directory, T.read_file],
            **common,
        ),
        "quizzer": Agent(
            role="Quizzer",
            goal=(
                "Write questions that test real understanding of the code AND the history behind it."
            ),
            backstory=(
                "An interviewer who asks 'why', not just 'what'. Your answers are always verifiable."
            ),
            tools=[T.read_file],
            **common,
        ),
    }
