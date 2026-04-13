from google.adk.agents.sequential_agent import SequentialAgent
from coggen.agents.planner.init_research import get_init_research_agent
from coggen.agents.planner.outline import get_init_outline_loop_agent


def get_planner():
    planner = SequentialAgent(
        name="planner",
        sub_agents=[
            get_init_research_agent(),
            get_init_outline_loop_agent(),
        ]
    )
    return planner