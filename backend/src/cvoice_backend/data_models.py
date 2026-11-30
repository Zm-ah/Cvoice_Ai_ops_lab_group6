"""Pydantic models shared by the API and the agents."""

# Claude is used as pair programmer

from typing import Literal

from pydantic import BaseModel, Field


class Job(BaseModel):
    title: str = Field(description="job title, for example 'Data Engineer'")
    company: str = Field(description="name of the company")
    start_year: int | None = Field(description="year the job started, None if unknown")
    end_year: int | None = Field(
        description="year the job ended, None if it is the current job"
    )
    description: str = Field(
        description="one or two sentences about what the person did"
    )


class Profile(BaseModel):
    name: str = Field(description="full name of the person")
    headline: str = Field(description="current or most recent role, in a few words")
    years_of_experience: int = Field(
        description="total years of work experience, rounded"
    )
    skills: list[str] = Field(description="the most important skills, at most 10")
    jobs: list[Job] = Field(description="all jobs, the most recent first")
    summary: str = Field(description="short summary of the person, at most 4 sentences")


class MatchResult(BaseModel):
    score: int = Field(
        ge=0, le=100, description="how well the profile matches the job ad, 0 to 100"
    )
    matching_skills: list[str] = Field(
        description="skills in the job ad that the person has"
    )
    missing_skills: list[str] = Field(
        description="skills in the job ad that the person lacks"
    )
    motivation: str = Field(
        description="short explanation of the score, at most 3 sentences"
    )


class ChatMessage(BaseModel):
    """One message in the chat history, as the frontend keeps it."""

    role: Literal["user", "assistant"] = Field(description="who wrote the message")
    content: str = Field(description="the text of the message")


class ChatRequest(BaseModel):
    """What the chat endpoint receives."""

    profile_id: str = Field(description="the profile to chat with")
    question: str = Field(min_length=1, description="the new question from the user")
    # Empty on the first question; default_factory gives each request its own list
    history: list[ChatMessage] = Field(
        default_factory=list, description="earlier messages, oldest first"
    )


class ChatResponse(BaseModel):
    """What the chat endpoint returns."""

    answer: str = Field(description="the answer, in first person as the profile")
