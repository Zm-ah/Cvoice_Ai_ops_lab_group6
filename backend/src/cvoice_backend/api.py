"""All API endpoints. Logfire is configured once here."""

# Claude is used as pair programmer

import uuid
from pathlib import Path
from typing import Annotated

import logfire
from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, Response, UploadFile

from cvoice_backend import profile_store, vector_store
from cvoice_backend.agents.match_agent import match_job
from cvoice_backend.agents.persona_agent import ask_persona
from cvoice_backend.agents.profile_agent import build_profile
from cvoice_backend.constants import APP_NAME, MAX_UPLOAD_BYTES
from cvoice_backend.data_models import (
    ChatRequest,
    ChatResponse,
    MatchRequest,
    MatchResult,
    Profile,
    UploadResponse,
)
from cvoice_backend.ingestion import UnsupportedDocument, build_chunks, read_document
from cvoice_backend.voice import DEFAULT_VOICE_STYLE, speech_to_text, text_to_speech

# Load .env into os.environ
load_dotenv(Path(__file__).resolve().parents[3] / ".env")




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

@app.post("/match")
async def match_profile(request: MatchRequest) -> MatchResult:
    """Match a person's profile against a job ad."""
    try:
        profile = profile_store.load_profile(request.profile_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    if profile is None:
        raise HTTPException(status_code=404, detail="No profile with that id. Upload first.")

    # Only the length of the ad is logged, not the text itself.
    with logfire.span("match job ad", profile_id=request.profile_id, ad_chars=len(request.job_ad)):
        return await match_job(profile, request.job_ad)


@app.post("/profiles", response_model=UploadResponse)
async def create_profile(
    files: Annotated[list[UploadFile], File(description="CV, cover letter: pdf, txt or md")],
    profile_id: Annotated[str | None, Form(description="reuse an id to replace it")] = None,
) -> UploadResponse:
    """Read the uploaded documents, split them and store them in LanceDB.

    Pass an existing profile_id to replace that person's documents.
    """
    if profile_id:
        try:
            vector_store.check_profile_id(profile_id)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None
    else:
        profile_id = uuid.uuid4().hex

    sources: list[str] = []
    texts: list[str] = []
    characters = 0
    chunks = []

    with logfire.span("upload documents", profile_id=profile_id):
        for upload in files:
            filename = upload.filename or "document.txt"
            data = await upload.read()

            if len(data) > MAX_UPLOAD_BYTES:
                raise HTTPException(
                    status_code=413,
                    detail=f"{filename} is larger than {MAX_UPLOAD_BYTES // 1024 // 1024} MB",
                )

            try:
                text = read_document(data, filename)
            except UnsupportedDocument as exc:
                raise HTTPException(status_code=415, detail=str(exc)) from None

            if not text.strip():
                raise HTTPException(
                    status_code=422,
                    detail=(
                        f"No text found in {filename}. "
                        "A scanned PDF has to be run through OCR first."
                    ),
                )

            sources.append(filename)
            texts.append(text)
            characters += len(text)
            chunks.extend(build_chunks(text, profile_id, filename))

        # Replace rather than append, re-uploading will not duplicate the CV.
        chunk_count, refused = vector_store.replace_profile_chunks(profile_id, chunks)
        if refused:
            logfire.warn(
                "content screening refused passages",
                profile_id=profile_id,
                refused=len(refused),
                sources=[chunk.source for chunk in refused],
            )

        # Build the profile once here, so the profile page can load it without the model.
        profile = await build_profile("\n\n".join(texts))
        profile_store.save_profile(profile_id, profile)

    return UploadResponse(
        profile_id=profile_id,
        sources=sources,
        chunk_count=chunk_count,
        rejected_count=len(refused),
        characters=characters,
    )


@app.get("/profiles/{profile_id}", response_model=Profile)
def get_profile(profile_id: str) -> Profile:
    """The profile that was built when the documents were uploaded."""
    try:
        profile = profile_store.load_profile(profile_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    if profile is None:
        raise HTTPException(status_code=404, detail="No profile with that id. Upload first.")
    return profile


@app.delete("/profiles/{profile_id}", status_code=204)
def delete_profile(profile_id: str) -> Response:
    """Delete every chunk for one profile. A CV should not linger."""
    try:
        vector_store.delete_profile(profile_id)
        profile_store.delete_saved_profile(profile_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    return Response(status_code=204)


@app.post("/voice/transcribe")
async def transcribe_audio(
    audio: Annotated[UploadFile, File(description="recorded audio, wav")],
) -> dict[str, str]:
    """Turn recorded audio into text. The audio is processed in memory and never stored."""
    data = await audio.read()
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"The audio is larger than {MAX_UPLOAD_BYTES // 1024 // 1024} MB",
        )
    try:
        with logfire.span("transcribe audio", audio_bytes=len(data)):
            text = speech_to_text(data)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    return {"text": text}


@app.post("/voice/speak")
def speak_text(
    text: Annotated[str, Form(description="text to read aloud")],
    voice_style: Annotated[str, Form(description="female or male")] = DEFAULT_VOICE_STYLE,
) -> Response:
    """Turn text into WAV audio."""
    try:
        with logfire.span("text to speech", characters=len(text), voice_style=voice_style):
            audio = text_to_speech(text, voice_style)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    return Response(content=audio, media_type="audio/wav")