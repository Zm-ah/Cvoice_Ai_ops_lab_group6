"""Vector store: add, search and delete document chunks."""

# Claude is used as pair programmer

# Replace with real LanceDB search when the vector store is merged.
# Keep the signature the same so persona_agent does not need to change.
# Fake chunks per profile. The key is the profile_id.

# -------------------------------------------------------------
# STUB START: remove this whole block when LanceDB is in place
# -------------------------------------------------------------
_FAKE_CHUNKS: dict[str, list[str]] = {
    "test-anna": [
        "I work as a Data Engineer at Nordbank since 2021.",
        "Before that I was a Business Analyst at Telco AB for three years.",
        "My main skills are Python, SQL, dbt and Snowflake.",
    ],
    "test-erik": [
        "I am a nurse at Sahlgrenska hospital in Gothenburg.",
        "I studied nursing at the University of Gothenburg.",
    ],
}
# -------------------------------------------------------------
# STUB END:
# -------------------------------------------------------------

# KEEP: the name and parameters of this function are the contract with persona_agent.
# TODO: when the real search returns list[Chunk], change the return type here
# and use chunk.text in search_documents in persona_agent.py.
# TODO: change k: int = 5 to k: int = SEARCH_TOP_K when it exists in constants.py.


def search(profile_id: str, query: str, k: int = 5) -> list[str]:
    """Return up to k chunk texts for this profile that match the query."""

    # ============================================================
    # STUB START: replace everything down to STUB END with the
    # real LanceDB search, filtered on profile_id
    # ============================================================

    # Only look at the chunks that belong to this profile, never anyone else's
    chunks = _FAKE_CHUNKS.get(profile_id, [])

    # Simple word match instead of real vector search.
    # Words shorter than 4 letters (I, at, the, what) are skipped,
    # otherwise almost every question would match every chunk.

    words = []
    for word in query.split():
        # skip short words like "I", "at", "the", "what"
        if len(word) >= 4:
            # Lowercase so "Python" and "python" count as the same word
            words.append(word.lower())

    hits = []
    for chunk in chunks:
        for word in words:
            if word in chunk.lower():
                hits.append(chunk)
                # Stop checking this chunk, otherwise it could be added twice
                break

    return hits[:k]

    # -------------------------------------------------------------
    # STUB END:
    # -------------------------------------------------------------
