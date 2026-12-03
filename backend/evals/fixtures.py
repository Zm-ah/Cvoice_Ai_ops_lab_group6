"""Index the sample profiles so the evals have documents to ask about."""

# Bot answers from LanceDB.
# An eval run therefore has to put sample CVs in first: 
# a clean clone and a CI runner both start empty.

import json
from pathlib import Path

from openai import UnprocessableEntityError

from cvoice_backend.constants import SAMPLE_PROFILES_PATH
from cvoice_backend.ingestion import build_chunks, read_document
from cvoice_backend.vector_store import add_chunks, count_chunks, delete_profile

SAMPLE_NAMES = ("karin_ekholm", "jonas_petren", "lina_sjoberg")

DOCUMENTS = ("cv.pdf", "cover_letter.pdf")

# How much the profile's text is shown to the judge.
# Longest sample -> under 7000 characters, only guards against a future long CV.
MAX_SOURCE_CHARS = 12000
CONTENT_SCREENING_MARKER = "input rejected by content safety screening"


def is_content_screening_refusal(error: BaseException) -> bool:
    """True for the embedding API's 422, raw or re-raised by LanceDB."""
    if isinstance(error, UnprocessableEntityError):
        return True
    return isinstance(error, RuntimeError) and CONTENT_SCREENING_MARKER in str(error)


def profile_id_for(name: str) -> str:
    """A fixed id per sample, so a rerun replaces instead of piling up."""
    # Underscores -> not allowed to read as a real upload id,
    # the vector store only accepts letters, digits, hyphen and underscore.
    return f"eval-{name.replace('_', '-')}"


def expected_facts(name: str) -> dict:
    """The committed facts for one sample profile."""
    path = SAMPLE_PROFILES_PATH / name / "expected_facts.json"
    return json.loads(path.read_text(encoding="utf-8"))


def profile_documents(name: str) -> str:
    """The full text of one profile's documents, for the judge to check against."""
    parts = []
    for filename in DOCUMENTS:
        text = read_document((SAMPLE_PROFILES_PATH / name / filename).read_bytes(), filename)
        parts.append(f"--- {filename} ---\n{text}")
    return "\n\n".join(parts)[:MAX_SOURCE_CHARS]


def index_sample(name: str, force: bool = False) -> str:
    """Put one sample profile's documents in the vector store, return its id.

    Embedding costs money, so an already indexed profile is left alone
    unless force is set.
    """
    profile_id = profile_id_for(name)

    if not force and count_chunks(profile_id) > 0:
        return profile_id

    chunks = []
    for filename in DOCUMENTS:
        path: Path = SAMPLE_PROFILES_PATH / name / filename
        text = read_document(path.read_bytes(), filename)
        chunks.extend(build_chunks(text, profile_id, filename))

    delete_profile(profile_id)

    # LLM fix: One chunk at a time. 
    # Nvidia Build screens text that it is asked to embed 
    # and answers 422 for the occasional ordinary paragraph, and one
    # refusal should cost that passage rather than the whole eval run.
    # The embedder calls the API once per text, so this costs no more.
    rejected = []
    for chunk in chunks:
        try:
            add_chunks([chunk])
        except (UnprocessableEntityError, RuntimeError) as error:
            if not is_content_screening_refusal(error):
                raise
            rejected.append(chunk)

    for chunk in rejected:
        print(f"  refused by content screening: {name}/{chunk.source} [{chunk.position}]")
    if rejected:
        print(f"  {name}: {len(rejected)} of {len(chunks)} passages are missing from the index")

    return profile_id


def index_all(force: bool = False) -> dict[str, str]:
    """Index every sample profile. Returns name -> profile_id."""
    return {name: index_sample(name, force=force) for name in SAMPLE_NAMES}