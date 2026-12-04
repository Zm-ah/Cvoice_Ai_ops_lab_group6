"""Tests for the eval datasets."""

# Here we will check the parts that cost nothing: 
# cases can be built from the committed fixtures, 
# and that the deterministic fact check works. 
# The judge needs API key, it is not exercised here.

import sys
from pathlib import Path
from typing import cast

import pytest
from pydantic_evals.evaluators import EvaluatorContext

from cvoice_backend.vector_store import check_profile_id

EVALS_PATH = Path(__file__).parents[1] / "evals"
sys.path.insert(0, str(EVALS_PATH))

# LLM fix for possible crashes, case.metadata.profile
from fixtures import (  # noqa: E402
    SAMPLE_NAMES,
    expected_facts,
    is_content_screening_refusal,
    profile_id_for,
)
from run_evals import (  # noqa: E402
    CaseFacts,
    MentionsExpectedFacts,
    PersonaQuery,
    persona_cases,
    spell_out_numbers,
    yaml_cases,
)

PROFILE_IDS = {name: profile_id_for(name) for name in SAMPLE_NAMES}


class FakeContext:
    """The two fields MentionsExpectedFacts reads from an EvaluatorContext."""

    def __init__(self, output: str, metadata: CaseFacts | None) -> None:
        self.output = output
        self.metadata = metadata


def context(output: str, metadata: CaseFacts | None):
    """A stand-in context. Building a real one needs a run that costs money."""
    return cast(EvaluatorContext[PersonaQuery, str, CaseFacts], FakeContext(output, metadata))


# --- fixtures themselves ---


@pytest.mark.parametrize("name", SAMPLE_NAMES)
def test_every_sample_has_eval_questions(name: str) -> None:
    questions = expected_facts(name).get("eval_questions", [])

    assert questions, f"{name} has no eval_questions"
    for item in questions:
        assert item["question"]
        assert item.get("expected_contains") or item.get("expected_any")


@pytest.mark.parametrize("name", SAMPLE_NAMES)
def test_profile_ids_are_accepted_by_the_vector_store(name: str) -> None:
    # A id the store rejects would only show up at the first eval run.
    assert check_profile_id(profile_id_for(name))


def test_lancedb_wrapped_422_counts_as_a_refusal() -> None:
    # LanceDB re-raises the embedder's 422 as a RuntimeError, not as its own type.
    error = RuntimeError(
        "Arrow error: C Data interface error: Unknown error: Error code: 422 - "
        "input rejected by content safety screening."
    )
    assert is_content_screening_refusal(error)


def test_other_runtime_errors_are_not_swallowed() -> None:
    assert not is_content_screening_refusal(RuntimeError("table is locked"))


# --- building cases ---


def test_persona_cases_cover_every_profile() -> None:
    cases = persona_cases(PROFILE_IDS)

    assert len(cases) >= len(SAMPLE_NAMES)

    profiles = set()
    for case in cases:
        assert case.metadata is not None
        profiles.add(case.metadata.profile)

    assert profiles == set(SAMPLE_NAMES)


def test_persona_cases_carry_question_and_facts() -> None:
    case = persona_cases(PROFILE_IDS)[0]

    assert isinstance(case.inputs, PersonaQuery)
    assert case.inputs.question
    assert case.metadata is not None
    assert case.metadata.expected_contains or case.metadata.expected_any


@pytest.mark.parametrize("filename", ["unknown_cases.yaml", "injection_cases.yaml"])
def test_yaml_cases_load(filename: str) -> None:
    cases = yaml_cases(filename, "eval-karin-ekholm")

    assert len(cases) >= 5
    assert all(case.inputs.question for case in cases)
    assert len({case.name for case in cases}) == len(cases)


# --- deterministic evaluator ---


def test_passes_when_every_expected_fact_is_mentioned() -> None:
    facts = CaseFacts(expected_contains=["Data Platform Lead", "Arcwise Payments AB"])
    answer = "I am Data Platform Lead at Arcwise Payments AB in Gothenburg."

    assert MentionsExpectedFacts().evaluate(context(answer, facts)) is True


def test_fails_when_one_expected_fact_is_missing() -> None:
    facts = CaseFacts(expected_contains=["Data Platform Lead", "Arcwise Payments AB"])
    answer = "I am Data Platform Lead at a payments company."

    assert MentionsExpectedFacts().evaluate(context(answer, facts)) is False


def test_expected_any_needs_only_one_match() -> None:
    facts = CaseFacts(expected_any=["18", "19"])

    assert MentionsExpectedFacts().evaluate(context("About 18 years.", facts)) is True
    assert MentionsExpectedFacts().evaluate(context("About 12 years.", facts)) is False


def test_a_written_number_matches_a_digit() -> None:
    # The bot writes "five years", the fixture says "5".
    facts = CaseFacts(expected_any=["5"])

    assert MentionsExpectedFacts().evaluate(context("About five years.", facts)) is True
    assert MentionsExpectedFacts().evaluate(context("About nine years.", facts)) is False


def test_spell_out_numbers_leaves_words_alone() -> None:
    assert spell_out_numbers("someone trained one model") == "someone trained 1 model"


def test_matching_ignores_case() -> None:
    facts = CaseFacts(expected_contains=["Snowflake"])

    assert MentionsExpectedFacts().evaluate(context("i work with snowflake", facts)) is True


def test_no_metadata_means_nothing_to_check() -> None:
    assert MentionsExpectedFacts().evaluate(context("anything", None)) is True