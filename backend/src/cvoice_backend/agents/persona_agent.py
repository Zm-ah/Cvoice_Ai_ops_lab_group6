"""Agent that answers as the person. Tool: search the person's documents."""

# Claude is used as pair programmer

# Overview of this file:
#   1. PersonaDeps        - information we give the agent for one question
#   2. persona_agent      - the agent itself (language model + prompt + tool)
#   3. system_prompt      - fetches the instructions from Logfire
#   4. search_documents   - the tool the model calls to read the person's documents
#   5. to_model_messages  - converts the chat history to PydanticAI's format
#   6. ask_persona        - the function the API calls to get an answer

from dataclasses import dataclass

from pydantic_ai import Agent, RunContext
from pydantic_ai.messages import (
    ModelMessage,
    ModelRequest,
    ModelResponse,
    TextPart,
    UserPromptPart,
)

from cvoice_backend.data_models import ChatMessage
from cvoice_backend.model import nvidia_model
from cvoice_backend.prompts import get_persona_chat_prompt
from cvoice_backend.vector_store import search


# --------------------------------------------------------------------
# 1. PersonaDeps
# --------------------------------------------------------------------
# PersonaDeps holds the information the agent needs for one chat question,
# but that should NOT come from the language model.
#
# Why: the search tool must know whose documents to search (profile_id).
# If the model chose the profile_id itself, it could search another
# person's documents by mistake. So we set it ourselves, from the request.
#
# How it is used:
#   1. ask_persona creates it:   PersonaDeps(profile_id=profile_id)
#   2. It is passed to the agent:   persona_agent.run(..., deps=...)
#   3. The tool reads it:   ctx.deps.profile_id
#
# @dataclass writes the __init__ for us, so PersonaDeps(profile_id="x") just works.

@dataclass
class PersonaDeps:
    """Information about the current chat that we give the agent, not the model."""
    
    # Which person's documents the search tool is allowed to look in
    profile_id: str
    
# --------------------------------------------------------------------
# 2. The agent
# --------------------------------------------------------------------
# An agent is a language model plus instructions plus tools it may call.
#
# deps_type tells PydanticAI that every run gets a PersonaDeps object.
# Inside the tool it is available as ctx.deps.
#
# Why no model here: nvidia_model() reads NVIDIA_API from the environment.
# If we created the model when the file is imported, the import would crash
# wherever the key is missing, for example in CI. So the model is given
# later, in ask_persona, when we actually need it.

persona_agent = Agent(deps_type=PersonaDeps)

# ----------------------------------------------------------------------
# 3. System prompt
# ----------------------------------------------------------------------
# The system prompt is the instruction the model always gets first:
# "you are this person, answer in first person, only from the documents".
#
# @persona_agent.instructions registers this function with the agent.
# PydanticAI calls it at the start of EVERY run.
#
# Why a function and not a fixed string: the prompt lives in Logfire.
# Fetching it on every run means a new prompt version in Logfire is used
# directly, without restarting the API. If Logfire can not be reached,
# get_persona_chat_prompt falls back to the default text in prompts.py.

@persona_agent.instructions
def system_prompt() -> str:
    """Return the current persona prompt from Logfire."""
    return get_persona_chat_prompt()


# --------------------------------------------------------------------
# 4. The search tool
# --------------------------------------------------------------------
# A tool is a normal Python function that the model may decide to call.
# @persona_agent.tool registers it with the agent.
#
# How a question flows:
#   user asks "which skills do you have?"
#   -> the model decides to call search_documents(query="skills")
#   -> we search this person's chunks and return the text
#   -> the model writes the answer based on that text
#
# What the model sees: the function name, the docstring and the "query"
# parameter. It does NOT see ctx, so it can not change profile_id.
# The docstring is sent to the model as the tool description, so it must
# say clearly when the tool should be used

@persona_agent.tool
def search_documents(ctx: RunContext[PersonaDeps], query: str) -> str:
    """Search the person's CV and cover letter. Use this before answering any question."""
    
    # profile_id comes from deps (set by us), not from the model,
    # so only this person's documents are searched
    hits = search(query=query, profile_id=ctx.deps.profile_id)
    
    # Why a message instead of any empty string: an empty result is easy for
    # the model to ignore then make something up. A clear message helps
    # it say "I don't know" instead.
    
    if not hits:
        return "No matching documents found."
    
    # Each hit is a Chunk object; the model only needs the text
    texts = []
    for chunk in hits:
        texts.append(chunk.text)

    # Put the texts together, with a blank line between each one
    return "\n\n".join(texts)

# --------------------------------------------------------------------
# 5. Convert the chat history
# --------------------------------------------------------------------
# The frontend keeps the history as simple ChatMessage objects:
#   {"role": "user", "content": "..."} or {"role": "assistant", "content": "..."}
#
# PydanticAI wants its own message types instead:
#   - ModelRequest with a UserPromptPart  = something the user said
#   - ModelResponse with a TextPart       = something the model answered
#
# Why the history is needed at all: the model remembers nothing between
# calls. Without the history it can not know what "there" means in a
# follow-up question like "what did you do there?".

def to_model_messages(history: list[ChatMessage]) -> list[ModelMessage]:
    """Turn the chat history from the frontend into PydanticAI messages."""
    
    messages: list[ModelMessage] = []
    for message in history:
        if message.role == "user":
            # Something the user said
            messages.append(ModelRequest(parts=[UserPromptPart(content=message.content)]))
        else:
            # Something the bot answered earlier
            messages.append(ModelResponse(parts=[TextPart(content=message.content)]))
    return messages

# --------------------------------------------------------------------
# 6. The function the API calls
# --------------------------------------------------------------------
# This is the only function api.py needs to know about.
# It puts all the parts above together and returns the answer as text.
#
# async: the call to the language model takes a few seconds. async lets
# FastAPI handle other requests while it waits, instead of blocking.

async def ask_persona(profile_id: str, question: str, history: list[ChatMessage]) -> str:
    """Ask the persona a question and return the answer as text."""
    
    result = await persona_agent.run(
        # The new question from the user
        question,
        # The language model, created here instead of at import ( see section 2)
        model=nvidia_model(),
        # Whose documents the tool may search ( see section 1)
        deps=PersonaDeps(profile_id=profile_id),
        # Earlier messages, so the model understands follow-up questions
        message_history=to_model_messages(history),
    )
    
    # result.output is the final text answer from the model
    return result.output
