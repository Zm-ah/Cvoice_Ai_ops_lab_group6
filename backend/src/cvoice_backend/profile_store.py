"""Profile store: save and load the Profile built at upload, one JSON file per person."""

# The profile is built once, when the documents are uploaded. Saving it means the
# profile page does not call the language model every time it is opened.

from pathlib import Path

from cvoice_backend.constants import PROFILES_PATH
from cvoice_backend.data_models import Profile
from cvoice_backend.vector_store import check_profile_id


def profile_file(profile_id: str) -> Path:
    """Where one profile is stored. The id is checked, so it cannot point elsewhere."""
    check_profile_id(profile_id)
    return PROFILES_PATH / f"{profile_id}.json"


def save_profile(profile_id: str, profile: Profile) -> None:
    """Save a profile, replacing any earlier one with the same id."""
    PROFILES_PATH.mkdir(parents=True, exist_ok=True)
    profile_file(profile_id).write_text(profile.model_dump_json(indent=2), encoding="utf-8")


def load_profile(profile_id: str) -> Profile | None:
    """Return the saved profile, or None if nothing has been uploaded for this id."""
    path = profile_file(profile_id)
    if not path.exists():
        return None
    return Profile.model_validate_json(path.read_text(encoding="utf-8"))


def delete_saved_profile(profile_id: str) -> None:
    """Remove the saved profile, if there is one."""
    profile_file(profile_id).unlink(missing_ok=True)
