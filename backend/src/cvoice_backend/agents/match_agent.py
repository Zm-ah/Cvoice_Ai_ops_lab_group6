"""Agent that matches a profile against a job ad."""

from pydantic_ai import Agent

from cvoice_backend.data_models import MatchResult, Profile
from cvoice_backend.model import nvidia_model
from cvoice_backend.prompts import MATCH_PROMPT

# The model is passed in run(), not here. Creating it reads NVIDIA_API, and CI imports
# this file through api.py without a key. Same idea as profile_agent.py.
match_agent = Agent(
    retries=2,
    instructions=MATCH_PROMPT,
    output_type=MatchResult,
)


async def match_job(profile: Profile, job_ad: str) -> MatchResult:
    """Compare a profile with a job ad and return the score and the reasons."""
    # The ad sits between tags, so the model can tell where it starts and ends
    # and treats it as data to analyse, not as instructions.
    prompt = (
        f"PROFILE:\n{profile.model_dump_json(indent=2)}\n\n"
        f"JOB AD:\n<job_ad>\n{job_ad}\n</job_ad>"
    )
    result = await match_agent.run(prompt, model=nvidia_model())
    return result.output