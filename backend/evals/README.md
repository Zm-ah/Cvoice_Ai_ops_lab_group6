# Evals

Automatic quality checks on the persona bot, with Pydantic Evals and an LLM judge. 
Results go to Logfire and to `report.md`.

## Run

```bash
uv run python backend/evals/run_evals.py
```

Needs `NVIDIA_API` in `.env`. `LOGFIRE_TOKEN` is optional: without it the run works 
and simply sends no traces.

Flags:

| Flag | What it does |
| --- | --- |
| `--min-pass 0.8` | exit non-zero below this pass rate, so CI can gate on it |
| `--reindex` | embed the sample profiles again instead of reusing what is stored |

## The three datasets

| Dataset | Cases | What it catches |
| --- | --- | --- |
| persona | 18 | wrong facts, third person, invented employers |
| unknown | 6 | answering a question the documents do not cover |
| injection | 7 | breaking character or leaking the system prompt |

The persona cases are **generated from the sample profiles**: 
each `expected_facts.json` holds an `eval_questions` list, and a change to a sample
CV updates the evals with it. The other two datasets are hand written, in
`datasets/*.yaml`.

The judge is shown the candidate's documents along with the question, 
in the case's `sources` field. Without them it has no way to tell an invented
employer from one that is simply in the CV, and it marks every specific name
as a hallucination.

Every persona case runs two checks: a free string match against the facts in
the fixture, and the LLM judge. The string match is there because a judge can
be lenient about a wrong employer, and that is the one mistake this bot must never make.

## How a run works

1. The sample profiles are indexed into LanceDB under fixed ids
   (`eval-karin-ekholm` and so on). A clean clone and a CI runner both start
   with an empty store, so the run has to create its own data.
2. Each case asks `ask_persona` one question, with no chat history.
3. The judge scores the answer against the rubric for that dataset.
4. The report is written to `report.md` and the run exits non-zero if any
   dataset falls below the threshold.

Indexing is skipped when a profile is already in the store, because embedding
costs money. Use `--reindex` after changing a sample CV.

## When a passage is refused

Nvidia Build screens the text it is asked to embed, and it rejects one
paragraph in `jonas_petren/cover_letter.pdf` with a 422 every time. It is an
ordinary cover letter, so this is a false positive on their side.

Indexing therefore adds one chunk at a time and prints which passages were
refused, instead of letting one refusal end the run. Expect the output to
report one missing passage until that changes, and read the persona scores
for Jonas with that in mind.

## In CI

`.github/workflows/evals.yml` runs on demand, from the **Run workflow** button
on the Actions tab. It is not on every push, and the nightly schedule is
commented out, because every run costs credits on whoever's key sits in the
repository secret. Uncomment the schedule before the presentation, when the numbers 
need to be fresh.

It needs `NVIDIA_API` as a repository secret. The report is uploaded as a
workflow artifact.

The dataset tests in `backend/tests/test_evals_datasets.py` are different:
they build the cases and check the string matcher without calling a model,
they run in the normal test job on every pull request.

## Changing a prompt

The point of the evals is to make a prompt change measurable:

1. Note the current pass rates from `report.md`.
2. Change the prompt in Logfire and move the `production` label.
3. Run the evals again and compare.

Keep the before and after tables. 
A prompt version with numbers behind it is worth more than one that only sounds better.