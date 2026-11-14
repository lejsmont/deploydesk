# Sample deep dive, "Search the policies": statements checked against the code — 2026-11-13

The demo site's deep dives explain one step of DeployDesk's loop each, for a reader who doesn't
write code. So the page names no code, file or decision record. Instead, before a page ships, a
reviewer checks every statement on it against the code, and this record keeps that check. The
page is `dev/demo-design/sample-deep-dive.md`, the sample that tests the deep-dive template.

- **The code checked:** commit `7e80d4b`. Writing the page changed no code.
- **The recorded run:** the worked example comes from reference run 1. The reference run is the
  3 recorded `make eval-live` runs of the frozen 53 eval questions, kept to compare DeployDesk's
  scores before and after a change. Run 1's results file is
  `evals/results/2026-11-05T170038.886709Z-live.jsonl`, with the SHA-256
  `f620cd55d80c13f2188bb4ef785c2734cc6b68a423753765a926f5a82aaae345`, the hash that
  `dev/demo-design/questions.md` records. The row is the question
  `t0_current_refund_over_archived`. Git doesn't keep `evals/results/`, so only the machine that
  made the run holds the file.
- **The search set-up:** the recorded runs used the bge-small search model, `EMBEDDINGS=local`.
  With the default summary choice, that mode loads the summary lines into either store
  (`ingest.py:556`; ADR-0020). Hash mode loads plain chunks, and the page doesn't describe it.

Claude Code wrote the page and listed the statements below. Codex checked each row against the
code and the recorded run; "The check" below gives its result.

## Statements and where they hold

Paths are under `src/deploydesk/` unless they say otherwise.

### Why the step exists

| Statement | Where it holds |
| --- | --- |
| DeployDesk answers billing questions for a fictional software company's support team. | `AGENTS.md`, "Project": a fictional B2B SaaS billing support desk. `README.md:431`: DeployDesk works on made-up data. |
| An answer must cite the policy text it used; a question it can't answer that way goes to a billing specialist, who answers the questions DeployDesk hands off. | `schema.py:123`, `require_citations_when_grounded`: an answer that isn't a handoff needs a citation. `src/deploydesk/prompts/answer_draft.txt:2`: hand off when the context doesn't cover the question. The terms table in `AGENTS.md` defines the billing specialist. |
| The answer model sees only the policy text this step hands it. | `answer.py:357`, `_format_context`: the draft prompt's policy text is the retrieved chunks. Account facts come separately. |
| Fewer pieces keep its reading short, and let the answer point to the pieces it used. | `answer.py:399`, `_validate_answer_citations`: citations name chunks. ADR-0017's alternatives: a larger answer window changes prompt size and latency. |
| A chunk is a few whole paragraphs, usually 140 words or fewer; a paragraph is never split. | `ingest.py:54`, `MAX_CHUNK_WORDS = 140`, a soft limit; `ingest.py:134`, `chunk_document`, keeps paragraphs whole. |
| Each chunk starts with a one-line summary, written once by a language model and stored with the chunk. | `ingest.py:275`, `add_chunk_summaries`, puts the line before the chunk's text. `data/chunk-summaries.jsonl`, line 1: `"written_by": "model"`. |
| With the summary lines, the needed chunks ranked higher on average on the 53 test questions. | ADR-0019: the per-question mean rank of the wanted chunks, 1.987179 without, 1.653846 with. The mean covers the 39 questions that name wanted chunks. `evals/datasets/golden_53.jsonl` holds 53 questions. |
| Picture 1: the current refund policy has 3 chunks. | `data/chunk-summaries.jsonl`: `refunds-policy.md::chunk-0` to `chunk-2`, and no `chunk-3`. |

### What it decides

| Statement | Where it holds |
| --- | --- |
| The step decides which 8 chunks the answer model reads, and their order. | `config.py:28`, `DEFAULT_RETRIEVE_K = 8`; `retrieve.py:253` returns the first `k`, in order. |
| The answer model decides whether those chunks answer the question. | `answer_draft.txt:2`. Retrieval calls no language model and has no relevance cut-off (`retrieve.py:208`). |
| The search uses the question's words, plus the plan from the account look-up when the question asks about the current plan. | `answer.py:1243`, `_policy_retrieval_query`, with `PLAN_CONTEXT_PATTERN` at `answer.py:151`. |
| The bge-small search model turns text into numbers; similar meanings get similar numbers. | The terms table in `AGENTS.md`; `embeddings.py`, `embed_text`. |
| It finds the 32 chunks closest in meaning: 4 times the 8, which gives the next parts room to change the order. | `retrieve.py:38`, `CANDIDATE_MULTIPLIER = 4`, whose comment says the measurement needs 32 candidates behind the 8-chunk window; `retrieve.py:220-221`. |
| It ranks the 32 by meaning, closest first. | `retrieve.py:327`, `_vector_score`: a lower distance gives a higher score; `retrieve.py:227`. |
| Meaning alone can rank a needed chunk too low. | ADR-0019, attempt 2: merging in the word ranking moved the mean wanted-chunk rank from 2.410256 to 1.987179. |
| It ranks the same 32 by the question's words, skipping "the", "of" and "is", ignoring capitals, and dropping a final "s" from longer words. | `retrieve.py:334`, `_lexical_scores`, over the candidates only; `embeddings.py:141`, `tokenize`, lowercases; `embeddings.py:31`, `STOPWORDS`, holds all three words; `embeddings.py:280`, `_normalize_token`, drops the "s" from words over 4 letters. |
| A word in few of the 32 counts for more than a word in many. | `retrieve.py:372`, `_inverse_document_frequency`, counted over the candidate pool. |
| A word used twice counts for more than once, but not twice as much. | `retrieve.py:361`, `math.log1p(count)`: 1.10 for two uses against 0.69 for one. |
| Letting the word ranking count moved the needed chunks higher on average; for 8 questions, they moved lower. | ADR-0019, attempt 2: "Eight cases got worse". |
| Added together, the meaning score was so much larger that it decided alone. | ADR-0018's context: the vector score was about 0.5 to 1.4, and the word score could not change the result. |
| Each chunk earns points for its place in each ranking; neighbouring places earn nearly the same; a chunk high in both can beat one first in one ranking and low in the other. | `retrieve.py:310`, `_combined_score`: `1/(60 + place)` from each ranking. Places 5 and 5 give 0.0308; places 1 and 32 give 0.0273. |
| When two chunks tie, the same one always goes first. | `retrieve.py:246`: ties sort by chunk id. |
| An old policy's words can make its chunk come first after merging. | The worked example, below. |
| When a chunk of the newer policy is among the 32, the old policy's chunks move to the bottom; otherwise the old chunk keeps its place. | `retrieve.py:270`, `_apply_supersession_order`. `ingest.py:652` marks the archived policy as replaced, from `data/corpus/refunds-policy-2024-archived.md:3`. |
| The first 8 go to the answer model, in this order. | `retrieve.py:253`; `answer.py:824`, `_act_retrieve_node`. |
| Picture 2 is an illustration with made-up chunks. | No recorded run keeps each ranking's places: `dev/demo-design/step-events.md`, `two-rankings`. |

### An everyday comparison

The comparison's six steps restate the facts above, as a librarian would do them.

| Statement | Where it holds |
| --- | --- |
| The step makes no judgement of its own: it compares numbers and counts words. | `retrieve.py:208-253`: the search model's distances, word counts, places and replacement labels; no language model. |

### A worked example

| Statement | Where it holds |
| --- | --- |
| The question is one the site replays from a recorded run. | `dev/demo-design/questions.md`, "Recorded mode: 5 questions". |
| The question's words, and the two policies' words. | The row's `question`; `data/corpus/refunds-policy-2024-archived.md` and `data/corpus/refunds-policy.md`. |
| After merging, a chunk of the archived policy came first; it moved to the bottom, and the next 8 moved up one place. | The row's `trace.retrieval_steps[0].hits`: the 8 hits carry `base_rank` 2 to 9 and `status` `active`. Only a replaced chunk moves (`retrieve.py:270`), and the archived 2024 policy is the corpus's only replaced document. This holds by inference, since the run saved only the 8 hits. |
| Chunks of the current refund policy were among the 32. | Ranks 2, 3 and 5 are `refunds-policy.md` chunks. |
| The 8 chunks, in order, and what each covers. | The hits' `chunk_id`, and the summary line at the start of each hit's `text`. |
| The test expects chunk 2. | The row's `expected_chunk_ids` and `wanted_chunk_ranks`: `refunds-policy.md::chunk-0`, rank 2. |
| The answer cites chunks 2 and 5. It says yes for a new self-service customer, if "resolved conversations" means resolved tickets, and uses 14 days and 25 tickets, not 30 days and 40 conversations. | The row's `citations` and `answer_text`. |
| Picture 3 shows only the top 9 chunks, because the run kept no other places. | The row's 8 hits, and the inference above for the archived chunk. |

### What can go wrong

| Statement | Where it holds |
| --- | --- |
| If the newer policy has no chunk among the 32, the old chunk keeps its place, and the answer model reads it if it is among the first 8. | `retrieve.py:270`: only chunks whose `replaced_by` is among the candidates move; `retrieve.py:253` keeps the first 8. |
| The search has no cut-off; it hands over up to 8 chunks, the best it found. | `retrieve.py:253`: the first `k`, with no score threshold. Fewer come back only when fewer exist. |
| The answer model is told to answer only from the chunks, and to hand off instead of guessing. | `answer_draft.txt:2`. |
| Check the result makes sure an answer cites a chunk unless it hands off, and that each cited chunk is one the search handed over; it doesn't test support. | `schema.py:123`; `answer.py:399`. The README's step 4 says the check doesn't test whether the wording supports each claim. |
| The answer model is asked once to fix a failing draft. | `answer.py:185`, `max_parse_attempts = 2`: the first reply and one repair. |
| If it still fails, DeployDesk plans and can search again, with at most 3 searches and look-ups in all. | `answer.py:973` and `answer.py:1048`, `_validator_retry_state`; `answer.py:143`, `MAX_PLAN_STEPS = 3`; `answer.py:900` counts each search or look-up. |
| When no try is left, DeployDesk declines and asks a billing specialist to handle the question; its reason depends on which check failed. | `answer.py:1113`, `_route_after_validate`; `answer.py:586`, `_abstention_answer`, with one message for missing evidence and one for an unmet check. |
| With no chunks at all, the check finds no evidence, and DeployDesk plans again, then declines; a reply still cut off after a retry is handed off instead. | `answer.py:969` and `answer.py:1034`, `_validator_deficiency`; the cut-off exception is on `answer.py:968`. |
| A chunk ranked ninth or lower is never seen; the check refuses a citation of a chunk the model wasn't given. | `retrieve.py:253`; `answer.py:399`. |
| At load, DeployDesk checks that each chunk's text is unchanged since its summary line was written, and stops with an error if not; it doesn't test whether a summary is right. | `ingest.py:323`, `StaleChunkSummaryError`: it compares the chunk's current SHA-256 with the one saved beside the summary. |

## The check

Codex checked every row of the first version of this record on 2026-11-13. The results file's
SHA-256 matched. These rows didn't hold, and the page now says the corrected version, as above:

- **Words matched:** "exact words" hid that the ranking ignores capitals and drops a final "s".
- **An old chunk that keeps its place:** it reaches the answer model only if it stays among the
  first 8.
- **How many chunks:** the search hands over up to 8, not always 8.
- **The decline's message:** it depends on which check failed, not only missing evidence.
- **No chunks at all:** a reply still cut off after a retry ends in a handoff, not a decline.
- **The summary check:** it compares the chunk's text with the text the summary was written for.
  It doesn't test whether the summary is right.

Codex also found statements with no row: the fictional company, the room 32 chunks give, the
comparison's steps, Picture 3's full list and a chunk below eighth place. Each now has a row,
and Picture 3 now shows only the 9 chunks the run supports. Every other row held.

## The webpage

The webpage `dev/demo-design/deep-dive/search/index.html` shows the page in pictures. Its
captions come from the page above, and the rows below hold the statements it adds. Codex
checked these rows on 2026-11-14, and each one holds.

The webpage's pictures differ from Pictures 1 to 3 above:
- Pictures 2 and 3 draw the run's real places, not made-up chunks or only the top 9.
- `make demo-rankings` gives those places. It reruns the row's search query on the local index,
  through the search's own code.
- It stops unless its first 8 chunks match the run's 8 hits: ids, order, base ranks and scores.
  On 2026-11-13 it found 32 chunks, matched all 8, and left `rankings.json` unchanged.

| Statement | Where it holds |
| --- | --- |
| DeployDesk's policies have only 32 chunks today, so the search finds all of them. | `data/chunk-summaries.jsonl` holds 32 chunk rows. `ingest.py:298` stops a load when a chunk has no row, or a row has no chunk. `retrieve.py:219-221` asks for `candidate_count(8)`, which is 32. |
| The archived chunk was first in both rankings. | `rankings.json`: `refunds-policy-2024-archived.md::chunk-0` has place 1 by meaning and place 1 by words. |
| Equal scores share one place. Here 6 chunks hold none of the question's words: all 6 share place 27, and places 28 to 32 stay empty. | `retrieve.py:381`, `_rank_positions`, gives equal scores one place and leaves the next ones out. `rankings.json` gives the 6 places. Each of the 6 scores 0 in `_lexical_scores`, rerun on 2026-11-13. |
| The archived policy's 2 chunks moved to the bottom, and the next 8 moved up one place. | `rankings.json`: merged places 1 and 23 become 31 and 32; merged places 2 to 9 become 1 to 8. The rerun replaces the inference in the worked example's row. |
| The word ranking matches one word at a time, so "inaugural payment" matches "inaugural platform payment". | `embeddings.py:141`, `tokenize`, splits text into words, and `retrieve.py:334` scores each word on its own. The phrase is on `data/corpus/refunds-policy-2024-archived.md:8`. |
| A chunk's name, such as "Dunning and failed payments · chunk 1", is its policy's title and its number, counted from 1. | The title is each policy's first heading, such as `data/corpus/dunning-and-failed-payments.md:1`. Chunk ids count from 0, as in `chunk-0`, and `rankings.py` adds 1. |
| The rules pictures' bars: a word in 2 of 32 chunks against 20; twice against once; place 32's points against place 1's. | `retrieve.py:372`: (ln(33/21) + 1) / (ln(33/3) + 1) = 0.43. `retrieve.py:361`: ln 3 / ln 2 = 1.58. `retrieve.py:310`: 61/92 = 0.66, about two thirds. |
| The limits pictures: 11 days in a 14-day window, not 30 days; 24 tickets under a limit of 25, not 40 conversations. | The worked example's row on the answer's citations and text. |
| Summary lines exist because some chunks the test questions needed ranked close to 8th. With summary lines, they ranked higher on average. | ADR-0019, Context and Decision: the mean rank of the needed chunks went from 1.987179 to 1.653846. |
| On this page's question, the chunk the test expects moved from 5th to 2nd with summary lines. | `evals/rag-optimization/2026-08-16-t4-attempt-3.md:14`: `t0_current_refund_over_archived`, 5 to 2, the largest gain. |
| The search index compares two lists by how far apart they are. The model gives every list the same overall size, so the nearest list is also the most alike by cosine similarity. | FastEmbed 0.8.0, which runs the bge-small search model, scales each list to length 1 after the model runs: `fastembed/text/onnx_embedding.py:322`, `normalize`. On 2026-11-14 all 32 stored lists, and the question's, had length 1.0. For lists of length 1, squared distance is 2 minus twice the cosine similarity, so both give the same order. |
| Chroma measures the squared straight-line distance. pgvector measures the straight-line distance, and DeployDesk squares it to match. The lower the distance, the higher the score. | Chroma's collection uses distance `l2`, as its configuration showed on 2026-11-14, and `pgvector_store.py:120` says it reports squared L2. `pgvector_store.py:100` uses `<->`, and line 121 squares it. `retrieve.py:327-331`, `_vector_score`, gives 1 / (1 + distance). |
| The chunk the test expects is second by meaning. | `rankings.json`: `refunds-policy.md::chunk-0`, the answer key's chunk, has place 2 by meaning. |
| After the move, the current refund policy's 3 chunks are in places 2, 3 and 5. | `rankings.json`: `refunds-policy.md` chunks 0, 2 and 1 have places 2, 3 and 5 after the move. |

On 2026-11-14 the person removed "The search finds no chunks at all" from the webpage. Its row in
"What can go wrong" still holds for the code. But with ordinary replies, the code there throws
away up to 3 paid drafts before it declines, each perhaps with a repair call. The guide's
"Carried to later rings" lists the fix. The page gets the case back once the fix lands.
