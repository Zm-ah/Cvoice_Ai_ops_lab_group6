"""All API endpoints. Logfire is configured once here."""

# Claude is used as pair programmer

import logfire
from dotenv import load_dotenv
from fastapi import FastAPI

from cvoice_backend.agents.persona_agent import ask_persona
from cvoice_backend.constants import APP_NAME
from cvoice_backend.data_models import ChatRequest, ChatResponse

# Load .env into os.environ
load_dotenv()

# Configure Logfire once. Only sends traces if LOGFIRE_TOKEN is set.
logfire.configure(
    service_name=APP_NAME,
    send_to_logfire="if-token-present",
)

# Trace all PydanticAI agents
logfire.instrument_pydantic_ai()

app = FastAPI(title=APP_NAME)

# Trace every incoming request
logfire.instrument_fastapi(app)


@app.get("/health")
def health() -> dict[str, str]:
    """Simple check that the service is running."""
    return {"status": "ok"}

# POST /chat
# Receives: ChatRequest  (profile_id, question, history)
# Returns:  ChatResponse (answer)
#
# FastAPI checks the incoming JSON against ChatRequest before this function runs.
# If something is wrong (for example an empty question or a wrong role),
# FastAPI answers with 422 and this code never runs.
#
# async: ask_persona waits for the language model, and await only works
# inside an async function.

@app.post("/chat")
async def chat(request: ChatRequest) -> ChatResponse:
    """Answer a question as the person in the profile."""
    
    # All the work is done by the agent; the endpoint only passes data through
    answer = await ask_persona(request.profile_id, request.question, request.history)
    
    # Wrap the text in the ChatResponse so the frontend always gets {"answer": "..."}
    return ChatResponse(answer=answer)

