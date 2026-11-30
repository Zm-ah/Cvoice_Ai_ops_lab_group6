"""All HTTP calls to the backend live here."""

# Claude is used as pair programmer

import httpx

from cvoice_frontend.constants import API_URL

# The language model can take a while to answer. 
# httpx's default is 5 second, that is to short.
CHAT_TIMEOUT_SECONDS = 60

def chat(profile_id: str, question:str, history: list[dict]) -> str:
    """Send a qustion and the chat history to the backend, retturn the answer.
    
    history is the list kept in st.session_state, for example:
    [{"role": "user", "content": "..."}, {"role": "assistant", "content": "..."}]
    It has the same shape as ChatMessage in the backend, so it can be sent as it is.
    """
    
    # The body must match ChatRequest in the backend's data_models.py
    
    response = httpx.post(
        f"{API_URL}/chat",
        json={"profile_id": profile_id, "question": question, "history": history},
        timeout=CHAT_TIMEOUT_SECONDS,
    )
    
    # Turn 4xx/5xx answers into an exception, so the view can show an error
    # instead of trying to read an answer that is not there
    response.raise_for_status()
    
    # The body matches ChatResponse: {"answer": "..."}
    return response.json()["answer"]

