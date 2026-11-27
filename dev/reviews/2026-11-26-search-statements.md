# Search the policies — statement check, 2026-11-26

This record checks the deep dive at `site/steps/search/index.html` for the recorded-mode milestone.
The browser's reading order came from `dev/reader-tests/search-deep-dive/passage.md`.
The page and its scripts supplied the quotes, including the picture descriptions and fallback text.

- **Code checked.** HEAD was `4e0214b2bbfba48e8c4e7567ac4f6b5ad73ea732`.
  `git status --short -- src/` returned no lines. The page, its scripts and its checks are
  working-tree changes.
- **Recording.** Question `t0_current_refund_over_archived`, run at `2026-11-24T12:17:17.685768Z`
  from commit `55ebb511afa9235259bde66252c741d882d3a084`. Data version `5b017edb5c56`, answer model
  `anthropic/claude-sonnet-5-5` and prompt version `cebc4c01a272`. The recording has answer review
  off. Answer review is the optional step where a second language model reads a checked draft.
- **Search set-up.** The recording used Chroma, the bge-small search model and stored summary
  lines. The bge-small search model turns text into lists of numbers for comparing meaning.
  `Dockerfile:29–35` loads the image's Chroma index. At the recorded commit, `_prepare_image` in
  `offline/demo_record.py:439–468` sets `VECTOR_STORE=chroma` and `EMBEDDINGS=local`.
  The command log at `dev/demo-site/recording-runs.jsonl:9` identifies this Linux arm64 image run.

## Statements and where they hold

Code paths start at `src/deploydesk/` unless shown from the repository root. “Recording” means
`site/data/recordings/t0_current_refund_over_archived.json`. Each table row counts as one statement
check. A row can include a caption and picture text that make the same claim. **Doesn't hold**
marks a row with a finding under “The check”.

A chunk is one piece of a policy document. The answer key says what a good answer to a test
question must do. The data version identifies the policy documents, the summary file and every
file under `data/fixtures/`. I ran `data_version.py:16–36` (`data_version`) on those source files.
It returned `5b017edb5c56`, matching the recording and `site/data/manifest.json:2–4`. I built the
79 chunks from 30 Markdown files with `ingest.py:118–133` (`load_corpus_chunks`). All 79 matched
`site/data/policies.json` in text, summary and replacement status. The export builds those files in
`offline/demo_data.py:103–122,240–273` (`export_demo_data`, `_load_policies`).

### Page title and why the step exists

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| “Search the policies”<br>“Back to the same question and step” | `site/steps/search/index.html:23–49` names the page and links. `site/js/back-link.js:13–20` copies the incoming question and step. | A link opened from a question and step carries both back. A direct visit uses the link to Home. The menu labels and “Deep dive” identify the page and its destinations. |
| “This step finds relevant information that is used by the answer model to produce the answer” | `retrieve.py:215–261` (`_retrieve_from_store`)<br>`answer.py:341–348,379–390` (`_build_prompt`, `_format_context`). | The draft receives the returned policy text. The recorded answer cites 2 of the 8 chunks. |
| “An answer must come from the company's written policies, and must cite the policy text it used.” | `prompts/answer_draft.txt:2–3`<br>`schema.py:123–135` (`require_citations_when_grounded`). | **Doesn't hold** as an unconditional claim. A draft can also use account facts from look-ups. An answer that hands off needs no citation. The recording makes 0 look-ups and cites 2 chunks. |
| “A speech bubble with a question mark.” “DeployDesk answers billing questions for a fictional software company's support team.” | `site/steps/search/index.html:62–69`<br>`AGENTS.md`, “Project”<br>`app.py:81–90` (`QueryRequest`). | The drawing stands for one billing question. The support desk and data are fictional. |
| “A pile of policy pages, an arrow, and 8 small pieces of them.” | `site/steps/search/index.html:73–81`<br>`config.py:28` (`DEFAULT_RETRIEVE_K`)<br>`retrieve.py:261` (`_retrieve_from_store`). | The illustration shows the default maximum of 8. The recording returned 8. |
| “This step hands over only the few pieces of policy that matter.” | `retrieve.py:227–261` (`_retrieve_from_store`). | **Doesn't hold**. The search returns up to 8 by rank, even when none fits. For example, the first chunk in this recording explains failed card payments. |
| “The 8 pieces inside a frame, an arrow, and a page being written.” “The answer model writes a draft”. “It sees only the policy text that this step hands it. Fewer pieces keep its reading short.” | `site/steps/search/index.html:88–101`<br>`answer.py:341–348,379–390,959–998` (`_build_prompt`, `_format_context`, `_generate_node`). | The illustration shows 8 pieces. The draft receives 8 chunks of policy text out of 79. Account facts, when available, go in a separate part of the prompt. |
| “An answer with two marks. A line joins each mark to the piece of policy it cites.” “An answer that cites its sources”. | `site/steps/search/index.html:105–113`<br>`schema.py:99–135` (`Citation`, `Answer`)<br>recording lines 700–714 (`answer`). | Two marks in the illustration, and 2 citations in this recording. The general minimum for an answer without a handoff is 1. |
| “The answer points to the exact pieces it used.” | `prompts/answer_draft.txt:2`<br>`answer.py:421–429` (`_validate_answer_citations`). | **Doesn't hold** as an assurance about every answer. The answer model names the chunks. The code checks the names against the chunks the draft received. |
| “A question DeployDesk can't answer that way goes to a billing specialist: a person who answers the questions DeployDesk hands off.” | `prompts/answer_draft.txt:2`<br>`answer.py:590–623` (`_escalation_answer`, `_abstention_answer`)<br>`AGENTS.md`, terms table. | This is the instruction to the answer model and the purpose of a handoff. The recording ended with `needs_escalation=false`. |

### How a policy is loaded

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| “DeployDesk keeps its policies cut into chunks. A chunk is a short piece of one policy: a few whole paragraphs, usually 140 words or fewer. A paragraph is never split.” | `ingest.py:56,136–169` (`MAX_CHUNK_WORDS`, `chunk_document`). | Chunks with more than 140 policy words: 0 of 79. The longest has 139 words. Chunks have 1 to 5 paragraphs or headings. Once the summary is added, 29 stored texts exceed 140 words. |
| “It is split where a blank line ends a paragraph. A chunk collects whole paragraphs. A new chunk starts when the next paragraph would take it over 140 words.” | `ingest.py:151–167,633–639` (`chunk_document`, `_make_chunk`). | A single long paragraph can exceed 140 words. For the refund policy, the first cut follows line 18 (136 + 54 words), and the second follows line 29 (102 + 45 words). |
| “The current refund policy, drawn as one page. Beside it, the same page is cut into its 3 chunks.” “The policy's paragraphs, drawn as blocks of lines. A dashed line marks each place where the page is cut. Every cut falls between two paragraphs.” “This chunk's whole paragraphs, drawn as blocks of lines.” | `site/steps/search/index.html:140,211–226`<br>`site/js/search.js:121–151` (`paragraphsOf`, `paragraphBlocks`, `drawLoading`)<br>`site/data/policies.json:543–563`. | “One policy, as one page” and “The same page, cut into chunks” show 3 chunks and 2 dashed “Cut here” lines. The cuts fall between policy lines 18 and 20, and 29 and 31. Chunks 1, 2 and 3 have 136, 102 and 130 words. They show 4, 2 and 3 body paragraphs. The drawing leaves out headings. |
| “Each chunk is given a summary line”. “Why: the step hands over only the first 8 chunks.” | `ingest.py:281–338,557–577` (`add_chunk_summaries`, `_chunk_summaries_for_load`)<br>`retrieve.py:260–261` (`_retrieve_from_store`). | The recording's load has 79 checked summary lines, one per chunk. The default answer window has up to 8 chunks. A plain load can omit the summaries. |
| “Before summary lines, some chunks that DeployDesk's test questions needed ranked close to 8th. With a summary line in front, they ranked higher on average. This was measured in August 2026, when DeployDesk had 12 policy documents.” | `docs/adr/0019-chunk-summary-retrieval.md:25–28,53–61`<br>`evals/rag-optimization/2026-08-16-t4-attempt-3.md:3–23`, “T4b rank comparison”. | The plain run was on 2026-08-14 and the summary run on 2026-08-16. The 12 documents had 32 chunks. Mean rank moved from 1.987179 to 1.653846 over the 39 questions naming chunks. One needed chunk moved from place 8 to 7. For this page's question, the August move was 5 to 2. Today's recording puts the answer key's chunk at 4 after the move. |
| “Summary lines were generated by Claude Haiku 4.5. For each chunk Claude Haiku 4.5 was given the whole policy with that chunk marked. It was asked for one plain sentence saying what the chunk covers, using only facts in the policy.” | `data/chunk-summaries.jsonl:1–80`<br>`chunk_summary_file.py:189–226,293–304` (`load_chunk_summary_file`, `_check_batch_ids`)<br>`offline/chunk_summaries.py:169–175,508–511` (`_summary_prompt))<br>`prompts/summary.txt:1–7`. | All 79 lines name `claude-haiku-4-5-20251001` through their batch. The first 32 were written on 2026-08-16. The 3 later batches on 2026-11-18 hold 24, 20 and 3. The prompt sends the whole policy and a marked copy of the selected chunk. |
| “One chunk of the current refund policy, in full. It carries its summary line above its paragraphs.” “Summary line, written by a language model”. | `site/steps/search/index.html:150,229–239`<br>`site/js/search.js:155–163` (`drawLoading`)<br>`site/data/policies.json:549–551`. | The picture shows “Refunds policy, chunk 1”. Its summary lists new self-service eligibility, renewal charges, credits and cases for a billing specialist. All 4 subjects occur in the chunk. |
| “The policy's own words” — “DeployDesk offers refunds only in narrow cases.” The paragraph gives “14 days of the first paid subscription charge” and “fewer than 25 resolved tickets”. | `data/corpus/refunds-policy.md:1–5`<br>`site/data/policies.json:549–551`<br>`site/js/search.js:121–125,155–163` (`paragraphsOf`, `drawLoading`). | The picture shows the policy heading and paragraph in full. The window is 14 days. The highest eligible count is 24 tickets. |
| “Renewals are not refundable after the renewal charge is captured.” The customer “may cancel to stop the next renewal”, and support “must not promise a refund for the current renewal period.” | `data/corpus/refunds-policy.md:7–9`<br>`site/data/policies.json:550` (`text`). | The picture repeats the second body paragraph of chunk 1. |
| “Plan downgrades, seat removals, and cancellations do not create cash refunds.” Eligible unused value “is issued as account credit and applied to the next invoice.” | `data/corpus/refunds-policy.md:11–13`<br>`site/data/policies.json:550` (`text`). | The picture repeats the third body paragraph. It applies the credit to the next invoice. |
| “Refund requests involving outages, duplicate charges, suspected fraud, signed order forms, or legal threats” go to billing operations. The policy describes read-only support and forbids issuing refunds, reversing charges or promising manual exceptions. | `data/corpus/refunds-policy.md:15–18`<br>`site/data/policies.json:550` (`text`). | The picture repeats the fourth body paragraph, including all 5 reasons and all 3 restrictions. |
| “The summary line is stored first, then the chunk's paragraphs. Both rankings read the summary line too, and so does the answer model.” | `ingest.py:203–219,248–257,319–338` (`ingest_corpus`, `add_chunk_summaries`)<br>`retrieve.py:227–243` (`_retrieve_from_store`)<br>`answer.py:379–390` (`_format_context`). | All 79 stored texts have the line first. All 8 recorded hits match the summary and policy text supplied to the draft. |
| “The bge-small search model, BAAI's bge-small-en-v1.5, turns the summary line and the paragraphs into one list of 384 numbers.” “A chunk with its summary line on top, an arrow into a box marked Aa, and an arrow out to a row of bars. After the last bar come a short gap and three dots. The row is marked: 384 in all.” | `site/steps/search/index.html:153–169`<br>`embeddings.py:27–29,107–137` (`LOCAL_EMBEDDING_MODEL`, `LocalEmbedder.embed_texts`)<br>`ingest.py:203–219` (`ingest_corpus`). | Lists: 79, with 384 numbers each. The picture draws 12 bars and 3 dots as a shorthand for the full list. |
| “It goes in with its text, its 384 numbers, its policy's name, and whether a newer policy replaced it. Each load replaces everything in the search index.” | `ingest.py:580–619` (`_ingest_chroma`)<br>`retrieval/pgvector_store.py:128–195,229–258` (`replace_chunks`, `_ensure_schema`). | A successful load replaces all 79 policy entries. Each has text, a policy filename, a replacement status and 384 numbers. |
| “The search index, drawn as three rows. Each row holds a chunk's text, a row of bars for its numbers, a label for its policy's name, and a mark. After each row's last bar come a short gap and three dots, and the bars are marked: 384 in all. The mark is filled in the third row: a newer policy replaced that chunk.” | `site/steps/search/index.html:179–194`<br>`ingest.py:603–617` (`_ingest_chroma`). | The picture shows 3 sample rows with 384 as the number count. The current index has 69 active chunks and 10 replaced chunks. |
| “The search index lives in a vector database: a store that finds the lists of numbers nearest to a given list. DeployDesk can use either of two.” “Chroma, kept in a folder. The recorded run on this page used Chroma.” “pgvector, an add-on to the PostgreSQL database.” | `retrieve.py:323–331` (`_default_store`)<br>`retrieval/chroma_store.py:32–77` and `retrieval/pgvector_store.py:70–106` (each store's `query`)<br>`offline/demo_record.py:467–483` (`_prepare_image`, `_run_image`). | The 2 stores are Chroma and pgvector. The recording used Chroma, whose index is kept in a folder. |

### How it finds relevant information, on one real question

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| “This step decides which 8 chunks the answer model reads, and in what order. It doesn't write the answer. The answer model decides, when it writes the draft, whether those chunks answer the question.” | `retrieve.py:254–261` (`_retrieve_from_store`)<br>`answer.py:856–880,959–998` (`_act_retrieve_node`, `_generate_node`)<br>`prompts/answer_draft.txt:2`. | The recording has 8 hits and 1 draft. An ordinary search can hand over fewer than 8. |
| “This step makes no judgement of its own. It compares the numbers and counts the words.” | `retrieve.py:227–261,334–393` (`_retrieve_from_store`, `_combined_score`, `_lexical_scores`)<br>`answer.py:959–998` (`_generate_node`). | Search applies the distance, word, place and replacement rules. It makes 0 answer model calls. |
| “This question is one of the questions the site replays from a recorded run” — “A tenant's inaugural payment happened eleven calendar days ago, with two dozen resolved conversations. Does reimbursement remain available?” | Recording lines 24–26 and 754–757 (`question`, `trace.retrieval_steps`)<br>`site/js/search.js:90–102,239–247` (`drawQuestion`)<br>`evals/datasets/golden_53.jsonl:51`. | The question and the search query are identical. The question gives 11 days and 24 conversations. |
| “Recorded on: 2026-11-24” | Recording line 12 (`header.run_at`)<br>`site/js/search.js:106–114` (`drawRecording`). | 2026-11-24, from `2026-11-24T12:17:17.685768Z`. |
| “Answer model: claude-sonnet-5-5” | Recording lines 6–9 (`header.answer_model`)<br>`site/js/search.js:110` (`drawRecording`). | `claude-sonnet-5-5`, from Anthropic. |
| “Prompt version: cebc4c01a272” | Recording line 4 (`header.prompt_version`)<br>`site/js/search.js:111` (`drawRecording`)<br>`prompting.py:25` (`prompt_version`). | `cebc4c01a272`. The fingerprint of the 4 prompt files at HEAD also gives this value. |
| “Data version: 5b017edb5c56” | Recording line 5 (`header.data_version`)<br>`site/js/search.js:112` (`drawRecording`)<br>`data_version.py:16–36` (`data_version`). | `5b017edb5c56` from both the recording and today's source files. |
| “It works in five parts, in this order” | `site/steps/search/index.html:260–267`<br>`retrieve.py:227–261` (`_retrieve_from_store`). | Steps A to E are meaning, words, merge, move and hand over. The code runs those 5 operations in that order. |

### Step A

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| “The step turns the question into numbers. Then it finds the 32 chunks closest to the question in meaning, of the 79 in the search index.” It says this is “4 times more” than the 8 the answer model gets, to leave room for reordering. | `retrieve.py:37–39,136–146,227–261` (`CANDIDATE_MULTIPLIER`, `candidate_count`, `_retrieve_from_store`)<br>`site/data/manifest.json:3–4`<br>`site/js/search.js:248`. | The recording fetched 32 of 79 and handed over 8. The 32 are 4 times as many as the 8, and include 24 more chunks. On the local copy, the returned 32 matched an exact distance sort of all 79. The store uses a search method that can approximate the nearest results. |
| “Every question” uses “The question's own words”. | `answer.py:813–839,1324–1344` (`_plan_node`, `_policy_retrieval_query`)<br>recording line 756 (`query`). | Every search that runs includes the question. This recording's search adds 0 plan facts. |
| “When the question asks about the customer's current plan, it looks up the plan, such as Growth, and includes it in the search.” “And the plan, when the question asks about it.” “A speech bubble with lines of words. A plus sign joins it to a small label with a dashed edge.” | `tools.py:383–411` (`select_tool_calls`)<br>`answer.py:166–171,1324–1344` (`PLAN_CONTEXT_PATTERN`, `_policy_retrieval_query`)<br>`data/fixtures/subscriptions.json:2–5`. | **Doesn't hold** for a current-plan question without a customer ID or a usable look-up result. In a check with the fixture's customer ID, the search added `plan=Growth`. The same question without the ID selected 0 look-ups. The dashed label in the picture represents the optional addition. |
| “Lines of words go into a box marked Aa, and an arrow comes out.” “It turns the question into numbers, the same way it turned each chunk.” “A list of 384 numbers”. “A row of bars of different heights. After the last bar come a short gap and three dots. The row is marked: 384 in all.” | `site/steps/search/index.html:305–339`<br>`embeddings.py:120–137,161–175` (`LocalEmbedder.embed_texts`, `embed_text`)<br>`ingest.py:205–217` (`ingest_corpus`). | The question and all 79 chunks use the same model. The picture of the list shows 12 bars, 3 dots and “384 in all”. Each real list has 384 values. |
| “The question's row of bars, marked: 384 in all. An arrow leads down to the search index: three rows, each with one chunk and its own row of bars. After each row's last bar come a short gap and three dots.” “It measures how far the question's numbers are from each chunk's numbers.” | `site/steps/search/index.html:342–358`<br>`retrieve.py:227–235` (`_retrieve_from_store`)<br>`retrieval/chroma_store.py:66–92` (`query`). | The diagram uses 3 example rows and 3 dots after each row's bars. The actual Chroma collection has 79 rows of 384 values. |
| “A question mark with chunks around it. The chunks closest in meaning sit nearest.” “The 32 nearest chunks”. “They come back nearest first.” | `site/steps/search/index.html:362–374`<br>`retrieve.py:227–236,351–355,405–419` (`_retrieve_from_store`, `_vector_score`, `_rank_positions`). | The illustration draws 16 tiles in 2 bands to depict proximity. On the recording, the meaning list has 32 places. Its first 2 are the archived refund chunk and the chunk the answer key expects. See View 1 for the separate interactive picture. |
| “The bge-small search model is a small open model.” It gives text with similar meaning “similar numbers”. “The model gives every list the same overall size, so the nearest list is also the most alike by cosine similarity.” | `embeddings.py:27–29,107–137` (`LOCAL_EMBEDDING_MODEL`, `LocalEmbedder.embed_texts`)<br>`uv.lock:796–797`<br>FastEmbed 0.8.0, `fastembed/text/onnx_embedding.py:311–322` (`_post_process_onnx_output`). [BAAI model card](https://huggingface.co/BAAI/bge-small-en-v1.5) | FastEmbed scales the bge-small search model's output to length 1. The 79 stored lengths span 0.999999926 to 1.000000105. The question's is 0.999999965. For unit lengths, squared distance equals 2 minus twice cosine similarity, which measures how closely the lists point in the same direction. |
| “Chroma measures the squared straight-line distance between two lists. pgvector measures the straight-line distance, and DeployDesk squares it to match. The lower the distance, the more similar the lists are and the higher the score.” | `ingest.py:599–602` (`_ingest_chroma`)<br>`retrieval/pgvector_store.py:98–125` (`query`)<br>`retrieve.py:351–355` (`_vector_score`). [Chroma distance settings](https://cookbook.chromadb.dev/core/collections/), [pgvector distance operators](https://github.com/pgvector/pgvector#querying) | The local Chroma collection reports `l2`. Its closest chunk's reported squared distance and the direct calculation both round to 0.462161. The software gives a meaning score of `1 / (1 + distance)`. The pgvector adapter squares the result of `<->` first. |
| “The question”<br>“A chunk with a similar meaning”<br>“A chunk with another meaning”. “A row of bars of different heights. After the last bar come a short gap and three dots. The row is marked: 384 in all.”<br>“A row of bars. Their heights are close to the question's. After the last bar come a short gap and three dots. The row is marked: 384 in all.”<br>“A row of bars. Their heights differ from the question's. After the last bar come a short gap and three dots. The row is marked: 384 in all.” | `site/steps/search/index.html:387–398`<br>`site/css/search.css:227–259`<br>`embeddings.py:27,120–137` (`LOCAL_EMBEDDING_DIMENSIONS`, `LocalEmbedder.embed_texts`). | 3 illustrated lists, each with 12 bars, 3 dots and the 384 label. The second drawing's bars are closer in height to the first than the third drawing's bars are. |

### Step B

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| “Meaning alone can rank a needed chunk too low.” “Rank the same 32 by rare matching words”. The page says “rare words count most” and “Chunks with equal scores share one place.” | `retrieve.py:227–236,358–419` (`_retrieve_from_store`, `_lexical_scores`, `_inverse_document_frequency`, `_rank_positions`)<br>`evals/rag-optimization/2026-08-10-t4-attempt-2.md:29–33,45–47`. | The score uses the same 32 texts as the meaning list. The question gives 18 terms after the word rules. Places 27 and 31 have ties of 3 and 2. A rare term gains weight over a common term at the same use count. |
| “It skips small words” — “the”, “of”, “is”. “It ignores capital letters, and drops a final ‘s’ from longer words”. “Tickets matches ticket”. | `embeddings.py:31–48,141–158,280–284` (`STOPWORDS`, `tokenize`, `_normalize_token`). | All 3 examples are on the fixed skip list. A final `s` drops from words longer than 4 characters. Both `Tickets` and `ticket` become `ticket`. |
| “A word found in only a few of the 32 chunks counts for more than a word found in many”. | `retrieve.py:374–393,396–402` (`_lexical_scores`, `_inverse_document_frequency`). | In a pool of 32, a term in 2 chunks gets weight 3.397895. A term in 20 gets 1.451985, about 43% as much. |
| “Two grids of 32 dots. In the first, 2 dots are lit, and the bar beside it is long. In the second, 20 dots are lit, and its bar is short.” | `site/steps/search/index.html:424–428`<br>`site/css/search.css:329–333`<br>`retrieve.py:396–402` (`_inverse_document_frequency`). | **Doesn't hold**. Both grids have 32 dots. The first lights 2 and the second lights 21. The second bar is 43% as long, which fits 20. With 21 the formula gives about 41%. |
| “A word used twice in a chunk counts for more than once, but not twice as much”. “Two bars. The bar for a word used twice is longer than the bar for a word used once. A dashed outline shows twice the first bar, and the second bar stops short of it.” | `site/steps/search/index.html:432–435`<br>`site/css/search.css:329–333`<br>`retrieve.py:381–391` (`_lexical_scores`). | Before the rarity weight, one use gives 0.693147 and two give 1.098612. The second bar is about 1.585 times the first, or about 79% of the dashed outline. |
| “On DeployDesk's test questions, letting this ranking count moved the needed chunks higher on average on the set of 53 questions. For 8 questions, some needed chunks moved lower. This was measured in August 2026, when DeployDesk had 12 policy documents.” | `evals/rag-optimization/2026-08-10-t4-attempt-2.md:3–22,28–33,62–74`<br>`docs/adr/0018-retrieval-rank-fusion.md:4`<br>`git ls-tree` on `data/corpus/` at `1fd7a68` and `18cbe81`. | 2026-08-10. Both commits have 12 policy documents. The test used 53 questions. The 39 with needed chunks averaged 2.410256 before and 1.987179 after. Of those, 13 improved, 18 stayed level, and 8 got worse. These are August measurements. |

### Step C

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| “The two rankings score chunks on different scales. When DeployDesk added the two scores together, the meaning score was so much larger that it decided alone.” | `docs/adr/0018-retrieval-rank-fusion.md:8–17,45–48`<br>`evals/rag-optimization/2026-08-10-t4-attempt-2.md:13–22`. | The old meaning scores were about 0.5 to 1.4. The August record says the smaller word score could not change the result. Today's search uses each list's places. |
| “It gives each chunk points for its place in each ranking, and adds the points.” “The higher the place, the more points, but neighbouring places earn nearly the same”. | `retrieve.py:28–30,334–348` (`RRF_K`, `_combined_score`). | Each of the 2 places earns `1 / (60 + place)`. In one list, places 1 and 2 earn 0.016393 and 0.016129. The difference shrinks at lower places. |
| “32 bars, one for each place. The bar for place 1 is the tallest. Each next bar is only a little shorter, and the bar for place 32 is about two thirds as tall.” | `site/steps/search/index.html:453–462`<br>`retrieve.py:334–348` (`_combined_score`). | The picture has 32 bars. The last runs 26.52 of the first bar's 40 units, or 66.30%. The formula gives `61 / 92`, also 66.30%. |
| “A chunk high in both rankings can beat a chunk that is first in one but low in the other”. “Two bars, each made of two parts. The bar for places 5 and 5 is longer than the bar for places 1 and 32.” | `site/steps/search/index.html:465–468`<br>`site/css/search.css:370–378`<br>`retrieve.py:334–348` (`_combined_score`). | Illustrative scores: places 5 and 5 give 0.030769. Places 1 and 32 give 0.027263. The first sum is about 13% higher. |
| “When two chunks tie, the same one always goes first.” | `retrieve.py:252–258` (`_retrieve_from_store`)<br>`docs/adr/0018-retrieval-rank-fusion.md:37–43`. | Equal merged scores sort by chunk ID. Merged score ties in the recording: 0. The individual lists give tied scores the same place. |

### Step D

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| “An old policy's chunks move to the bottom of the list only when a chunk of the policy that replaced it is also among the 32.” “A list before and after. The old policy's chunk, first in the merged list, moves to the bottom. The other chunks move up.” | `site/steps/search/index.html:476–491`<br>`retrieve.py:294–320` (`_apply_supersession_order`)<br>`ingest.py:642–697` (`_load_corpus_documents`, `_chunks_from_documents`). | Step D moves 3 replaced chunks in the recording. It keeps their order relative to each other. The illustrated case shows one such move. |
| “The question uses old words. The archived 2024 refund policy uses those same words. The current refund policy says other words.” The picture compares “inaugural payment”, “reimbursement” and “resolved conversations” with both policies. | `site/steps/search/index.html:502–514`<br>recording lines 24–26<br>`data/corpus/refunds-policy-2024-archived.md:1–11`<br>`data/corpus/refunds-policy.md:3–5,43–46`. | The archive's rule says “inaugural platform payment”, “reimbursement” and “resolved conversations”. The active rule says “first paid subscription charge”, “refund” and “resolved tickets”. The active document also uses “reimbursement” to describe the old rule. |
| “The word ranking matches one word at a time, so ‘inaugural payment’ matches ‘inaugural platform payment’.” | `embeddings.py:141–158` (`tokenize`)<br>`retrieve.py:370–393` (`_lexical_scores`)<br>`data/corpus/refunds-policy-2024-archived.md:8–10`. | Both `inaugural` and `payment` match the archived chunk separately. The archived chunk is first with a word score of 1.305001365. |
| “So a chunk of the archived policy came first by meaning and first by rare matching words, and first after merging.” The fallback says “This drawing needs the page's script. It shows the archived chunk's three places: first by meaning, first by rare matching words, and first after merging.” | Recording lines 414–421 (`search_rankings`)<br>`site/js/search.js:173–179` (`drawMove`)<br>`retrieve.py:233–254,334–348` (`_retrieve_from_store`, `_combined_score`). | Archived 2024 refund policy, chunk 1, is 1 / 1 / 1. Its merged score is 0.032787. The local rerun gives the same 3 places. |
| “Chunks of the current refund policy are among the 32. So Step D moves the archived refund policy's chunk to place 30, and the next 8 chunks each move up one place. The same rule moves 2 chunks of an archived bank transfer policy to places 31 and 32.” | `retrieve.py:294–320` (`_apply_supersession_order`)<br>recording lines 124–201,414–441 (`search_rankings`)<br>both archives' replacement fields at `data/corpus/refunds-policy-2024-archived.md:3` and `data/corpus/bank-transfer-payments-2025-archived.md:3`. | There are 3 current refund chunks and 2 current bank transfer chunks in the 32. The archived refund chunk goes from 1 to 30. The archived bank transfer chunks go from 21 to 31 and 22 to 32. Merged places 2–9 go to 1–8. The local rerun gives the same moves. |
| “This drawing needs the page's script. It shows the merged list's first places and its last three, before and after the move.” | `site/steps/search/index.html:531,545–560`<br>`site/js/search.js:181–200` (`drawMove`)<br>recording lines 122–443 (`search_rankings`). | **Doesn't hold**. Before the move the drawing shows places 1–9, 21 and 22. It skips 11 after place 9 and 10 after place 22. After the move it shows 1–8 and 30–32, with 21 skipped. The 8 handed-over chunks show moves up by 1. The archives show moves down by 29, 10 and 10. |

### Step E

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| “The first 8 chunks go to the answer model, in this order.” “The 8 chunks the answer model read, in order”. | `retrieve.py:260–277` (`_retrieve_from_store`)<br>`answer.py:379–390,959–998` (`_format_context`, `_generate_node`)<br>recording lines 754–839 (`hits`)<br>`site/js/search.js:211–225` (`drawHandover`). | The 8 cards are in the same order as the 8 hits. The local rerun matched all 8 hit IDs, places and merged scores. |
| “Dunning and failed payments, chunk 1” — “How failed payments are retried over 14 days.” | `site/steps/search/index.html:579`<br>`site/data/policies.json:301–303` (`dunning-and-failed-payments.md::chunk-0`)<br>`data/corpus/dunning-and-failed-payments.md:1–17`. | Place 1. The chunk gives a 14-day retry window for failed card payments. The retries are at 24 hours and on days 4, 8 and 14. |
| “Refunds policy, chunk 3” — “Duplicate charges, account credits, and a note that it replaces the 2024 policy.” | `site/steps/search/index.html:580`<br>`site/data/policies.json:559–561` (`refunds-policy.md::chunk-2`)<br>`data/corpus/refunds-policy.md:31–46`. | Place 2. The chunk describes duplicate card charges and when credits apply. Its last paragraph says the policy replaces the archived 2024 refund policy. |
| “Dunning and failed payments, chunk 2” — “Updating a payment method, invoices, and what a read-only workspace can't do.” | `site/steps/search/index.html:581`<br>`site/data/policies.json:306–308` (`dunning-and-failed-payments.md::chunk-1`)<br>`data/corpus/dunning-and-failed-payments.md:19–31`. | Place 3. The chunk covers who updates the payment method, what happens to invoices and the 4 actions blocked in read-only mode. |
| “Refunds policy, chunk 1” — “Who can get a refund, and when.” “Cited by the answer”<br>“The chunk the test expects”. | `site/steps/search/index.html:582,588`<br>`data/corpus/refunds-policy.md:3–18`<br>`site/data/answer-keys.json:41–48` (`expected_chunk_ids`)<br>recording lines 703–710. | Place 4. The chunk gives the 14-day window and fewer-than-25-ticket requirement for a new self-service customer. It is the one chunk the answer key names, and one of the 2 the answer cites. |
| “Refunds policy, chunk 2” — “How eligibility is measured, and which charges are never refunded.” “Cited by the answer”. | `site/steps/search/index.html:583,588`<br>`data/corpus/refunds-policy.md:20–29`<br>`site/data/policies.json:554–556` (`refunds-policy.md::chunk-1`)<br>recording lines 708–710. | **Doesn't hold** as an absolute. Place 5 is cited. It covers when to measure the 14 days and count the tickets. It lists 4 exclusions and sends disputes to billing operations before any exception is discussed. |
| “DeployDesk bank details, chunk 3” — “What happens when a customer paid the wrong account.” | `site/steps/search/index.html:584`<br>`site/data/policies.json:287–289` (`deploydesk-bank-details.md::chunk-2`)<br>`data/corpus/deploydesk-bank-details.md:24–28`. | Place 6. The chunk calls for an immediate handoff. The invoice remains unpaid until DeployDesk receives and matches the full amount. |
| “Bank transfer payments, chunk 1” — “Paying an annual plan's invoice by bank transfer, within 30 days.” | `site/steps/search/index.html:585`<br>`site/data/policies.json:79–81` (`bank-transfer-payments.md::chunk-0`)<br>`data/corpus/bank-transfer-payments.md:1–12`. | Place 7. An annual subscription invoice paid by bank transfer is due 30 days after it is issued. |
| “Chargebacks and payment disputes, chunk 2” — “What support may say about a dispute, and what follows the bank's decision.” | `site/steps/search/index.html:586`<br>`site/data/policies.json:220–222` (`chargebacks-and-payment-disputes.md::chunk-1`)<br>`data/corpus/chargebacks-and-payment-disputes.md:13–21`. | Place 8. The chunk says what support can say while a dispute is open. It covers both outcomes and when support can explain the result. |

### The board and its seven views

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| “Each tile is one of the 32 chunks. Press Continue to follow them through the five parts. Choose a tile to see what its chunk covers.” “Use the arrow keys to move between tiles.” | `site/steps/search/index.html:603–635,641–654`<br>`site/js/search-board.js:137–183,372–379,396–418,426–481` (`runBoard`, `showView`, `go`). | The board starts with 32 tiles. The 5 parts have 7 views. A tile opens its summary and the places for the current view. Back and Continue move one view at a time. Arrow keys move the focus between tiles. |
| “An archived policy”, “The current refund policy”, “Another policy”, “Chunks that share a place”, “The small numbers beside a tile are its two places”, “Handed to the answer model”, “Cited by the answer”, “The chunk the test expects”. | `site/steps/search/index.html:606–635,697–698`<br>`site/js/search.js:51–80` (`readExample`)<br>`site/js/search-board.js:145–163,269–283,342–354` (`runBoard`). | The letters are A for 3 archived tiles and R for 3 current refund tiles. The 26 others come from other policies. The extra numbers show the meaning and word places. The marks show 8 handed over, 2 cited and 1 expected. |
| “This picture needs the page's script. It shows the 32 chunks the search found for this question, as tiles: ranked by meaning on the left, by rare matching words on the right, and merged in the middle. A chunk of the archived 2024 refund policy comes first in the merged list. Then the archived policies' chunks move to the bottom, and the first 8 chunks are handed over.” | `site/steps/search/index.html:619–624`<br>`site/js/search-board.js:84–85,205–213,235–257,312–349` (`COLUMNS`, `placeIn`, `render`)<br>recording lines 122–443 (`search_rankings`). | The 3 columns use the 32 candidates. The archived refund chunk is merged place 1. The 3 archived chunks in this example end at 30–32. The top 8 in the middle are marked as handed over. |
| View 1, “Here, a tile nearer the question is closer in meaning.” | `site/steps/search/index.html:642`<br>`site/js/search-board.js:62,108–116,149–151,320–336,362` (`spiral`, `render`). | **Doesn't hold**. The spiral position uses the meaning rank. The oval shape makes 11 of the 31 adjacent pairs reverse their straight-line distances from the centre. For example, place 5 is about 60.64 units away and place 6 about 60.42 before the common scaling. |
| View 2, “A chunk of the archived 2024 refund policy is closest in meaning, so it comes first. The chunk the test expects comes second.” | `site/steps/search/index.html:643`<br>recording lines 154–161,414–421 (`place_by_meaning`)<br>`site/data/answer-keys.json:41–48`. | Places 1 and 2 are `refunds-policy-2024-archived.md::chunk-0` and `refunds-policy.md::chunk-0`. The local rerun agrees. |
| View 3, “Here, 2 chunks hold none of the question's words, so both share place 31, and place 32 stays empty.” | `site/steps/search/index.html:644`<br>`embeddings.py:31–48,141–158` (`STOPWORDS`, `tokenize`)<br>`retrieve.py:358–419` (`_lexical_scores`, `_rank_positions`)<br>recording lines 324–331,364–371. | **Doesn't hold** for the words as written. Both chunks contain “a”, which the word ranking skips. Proration, chunk 1, and Customer Escalation Note, chunk 2, both score 0. They share 31 after 30 positive scores, and no chunk gets 32. |
| View 4, “A chunk of the archived 2024 refund policy was first in both rankings, so it came first after merging.” | `site/steps/search/index.html:645`<br>recording lines 414–421<br>`retrieve.py:334–348` (`_combined_score`). | Places 1 and 1 give merged place 1. The local rerun agrees. |
| View 5, “The archived refund policy's chunk moved to the bottom, with 2 chunks of an archived bank transfer policy. The next 8 chunks each moved up one place.” | `site/steps/search/index.html:646`<br>recording lines 124–201,414–441<br>`retrieve.py:294–320` (`_apply_supersession_order`). | The 3 archived chunks go to 30, 31 and 32, in that order. Merged places 2–9 go to 1–8. |
| View 6, “Of the 8 chunks handed over, 3 are chunks of the current refund policy, in places 2, 4 and 5. No chunk of an archived policy is among them.” | `site/steps/search/index.html:647`<br>recording lines 124–201,754–839<br>`retrieve.py:260–261` (`_retrieve_from_store`). | 8 total. Current refund chunks 3, 1 and 2 take places 2, 4 and 5. Archived chunks among the 8: 0. |
| View 7, “The test for this question expects the chunk in place 4. The answer cites the chunks in places 4 and 5, both from the current refund policy.” | `site/steps/search/index.html:648`<br>recording lines 154–171,703–710 (`search_rankings`, `answer.citations`)<br>`site/data/answer-keys.json:41–48`. | Expected place: 4. Cited places: 4 and 5. Both are current. |
| “The run's data could not load, so the pictures that need it are described in words.” “Read this picture as a table”. | `site/steps/search/index.html:659–665`<br>`site/js/search.js:239–259`<br>`site/css/deep-dive.css:138–149` (the `data-page-state` rules)<br>`site/js/search.js:229–236` (`drawTable`). | The board has a fallback paragraph. The seven view captions are present in the HTML. When the data loads, the table offers all 32 rows. |

### The table under the board

The page labels the table “The 32 chunks, in their order after replaced policies moved down”.
Each row below quotes one row under “Chunk”, “By meaning”, “By words”, “Merged” and “After the move”.
I used the titles and one-based chunk numbers built by `site/js/search.js:51–80,229–236`
(`readExample`, `drawTable`) and checked the order against the browser's reading list.

I scored the text of all 32 recorded candidates with `retrieve.py:358–419` (`_lexical_scores`,
`_inverse_document_frequency`, `_rank_positions`). Each text includes its summary. I combined
those word places with the saved meaning places using `_combined_score` and
`_apply_supersession_order` in `retrieve.py:233–261,294–348`. All 32 word, merged and final
places matched the recording.

I also ran `retrieve` with the same question on a temporary copy of today's local Chroma index.
Its load record named the same data version and summary file hash. The local rerun matched the
candidate IDs, every word place, and all 8 handed-over IDs, places and scores. It changed places
on 12 of the 32 rows. The last column gives both sets of places where they differ. The table on
the page quotes the recording, so today's different lower places do not make its recorded rows
wrong. Previous comparisons found differences in the search model's numbers across macOS and
Linux. That is a possible cause here. See `LEARNINGS.md:3600–3609`.

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| “Dunning and failed payments, chunk 1” — 5 / 2 / 2 / 1 | Recording lines 124–131 (`search_rankings`). | 5 / 2 / 2 / 1. Word score: 0.628638069. |
| “Refunds policy, chunk 3” — 3 / 7 / 3 / 2 | Recording lines 134–141 (`search_rankings`). | 3 / 7 / 3 / 2. Word score: 0.350585909. |
| “Dunning and failed payments, chunk 2” — 9 / 3 / 4 / 3 | Recording lines 144–151 (`search_rankings`). | 9 / 3 / 4 / 3. Word score: 0.540709947. |
| “Refunds policy, chunk 1” — 2 / 14 / 5 / 4 | Recording lines 154–161 (`search_rankings`). | 2 / 14 / 5 / 4. Word score: 0.272803254. |
| “Refunds policy, chunk 2” — 6 / 10 / 6 / 5 | Recording lines 164–171 (`search_rankings`). | 6 / 10 / 6 / 5. Word score: 0.299814660. |
| “DeployDesk bank details, chunk 3” — 11 / 9 / 7 / 6 | Recording lines 174–181 (`search_rankings`). | 11 / 9 / 7 / 6. Word score: 0.300552890. |
| “Bank transfer payments, chunk 1” — 22 / 5 / 8 / 7 | Recording lines 184–191 (`search_rankings`). | 22 / 5 / 8 / 7. Word score: 0.449849835. |
| “Chargebacks and payment disputes, chunk 2” — 4 / 24 / 9 / 8 | Recording lines 194–201 (`search_rankings`). | 4 / 24 / 9 / 8. Word score: 0.138605853. |
| “Chargebacks and payment disputes, chunk 1” — 18 / 8 / 10 / 9 | Recording lines 204–211 (`search_rankings`). | 18 / 8 / 10 / 9. Word score: 0.319782755. |
| “Proration, chunk 2” — 15 / 12 / 11 / 10 | Recording lines 214–221 (`search_rankings`). | 15 / 12 / 11 / 10. Word score: 0.288200927. Local rerun: 17 / 12 / 12 / 11. |
| “Service credit redemption, chunk 1” — 10 / 18 / 12 / 11 | Recording lines 224–231 (`search_rankings`). | 10 / 18 / 12 / 11. Word score: 0.242760770. Local rerun: 10 / 18 / 11 / 10. |
| “Late payment fees, chunk 1” — 29 / 4 / 13 / 12 | Recording lines 234–241 (`search_rankings`). | 29 / 4 / 13 / 12. Word score: 0.521274156. |
| “Late payment fees, chunk 2” — 27 / 6 / 14 / 13 | Recording lines 244–251 (`search_rankings`). | 27 / 6 / 14 / 13. Word score: 0.424222921. Local rerun: 27 / 6 / 15 / 14. |
| “Bank transfer payments, chunk 2” — 14 / 17 / 15 / 14 | Recording lines 254–261 (`search_rankings`). | 14 / 17 / 15 / 14. Word score: 0.253225809. Local rerun: 13 / 17 / 14 / 13. |
| “Cancellation, chunk 1” — 21 / 11 / 16 / 15 | Recording lines 264–271 (`search_rankings`). | 21 / 11 / 16 / 15. Word score: 0.292180715. |
| “Customer Escalation Note, chunk 1” — 7 / 27 / 17 / 16 | Recording lines 274–281 (`search_rankings`). | 7 / 27 / 17 / 16. Word score: 0.084483954. |
| “Card authentication, chunk 3” — 8 / 30 / 18 / 17 | Recording lines 284–291 (`search_rankings`). | 8 / 30 / 18 / 17. Word score: 0.080813733. |
| “Card authentication, chunk 2” — 23 / 13 / 19 / 18 | Recording lines 294–301 (`search_rankings`). | 23 / 13 / 19 / 18. Word score: 0.273861056. |
| “Invoices, chunk 3” — 12 / 27 / 20 / 19 | Recording lines 304–311 (`search_rankings`). | 12 / 27 / 20 / 19. Word score: 0.084483954. |
| “Workspace ownership transfer, chunk 2” — 16 / 26 / 23 / 20 | Recording lines 314–321 (`search_rankings`). | 16 / 26 / 23 / 20. Word score: 0.091598343. Local rerun: 15 / 26 / 23 / 20. |
| “Proration, chunk 1” — 13 / 31 / 24 / 21 | Recording lines 324–331 (`search_rankings`). | 13 / 31 / 24 / 21. Word score: 0.000000000. Local rerun: 14 / 31 / 25 / 22. |
| “DeployDesk bank details, chunk 2” — 28 / 16 / 25 / 22 | Recording lines 334–341 (`search_rankings`). | 28 / 16 / 25 / 22. Word score: 0.253545380. Local rerun: 28 / 16 / 24 / 21. |
| “Invoices, chunk 2” — 26 / 19 / 26 / 23 | Recording lines 344–351 (`search_rankings`). | 26 / 19 / 26 / 23. Word score: 0.238360322. |
| “Cancellation, chunk 3” — 20 / 27 / 27 / 24 | Recording lines 354–361 (`search_rankings`). | 20 / 27 / 27 / 24. Word score: 0.084483954. Local rerun: 20 / 27 / 28 / 25. |
| “Customer Escalation Note, chunk 2” — 17 / 31 / 28 / 25 | Recording lines 364–371 (`search_rankings`). | 17 / 31 / 28 / 25. Word score: 0.000000000. Local rerun: 16 / 31 / 27 / 24. |
| “Account statements, chunk 3” — 25 / 25 / 29 / 26 | Recording lines 374–381 (`search_rankings`). | 25 / 25 / 29 / 26. Word score: 0.115584240. |
| “Chargebacks and payment disputes, chunk 3” — 30 / 21 / 30 / 27 | Recording lines 384–391 (`search_rankings`). | 30 / 21 / 30 / 27. Word score: 0.218673101. Local rerun: 31 / 21 / 30 / 27. |
| “Free trials, chunk 2” — 32 / 22 / 31 / 28 | Recording lines 394–401 (`search_rankings`). | 32 / 22 / 31 / 28. Word score: 0.161627466. Local rerun: 32 / 22 / 32 / 29. |
| “Reseller purchases, chunk 3” — 31 / 23 / 32 / 29 | Recording lines 404–411 (`search_rankings`). | 31 / 23 / 32 / 29. Word score: 0.158276816. Local rerun: 30 / 23 / 31 / 28. |
| “Archived 2024 refund policy, chunk 1” — 1 / 1 / 1 / 30 | Recording lines 414–421 (`search_rankings`). | 1 / 1 / 1 / 30. Word score: 1.305001365. |
| “Archived 2025 bank transfer policy, chunk 2” — 24 / 15 / 21 / 31 | Recording lines 424–431 (`search_rankings`). | 24 / 15 / 21 / 31. Word score: 0.262275883. |
| “Archived 2025 bank transfer policy, chunk 3” — 19 / 20 / 22 / 32 | Recording lines 434–441 (`search_rankings`). | 19 / 20 / 22 / 32. Word score: 0.219739157. |

### The answer and the two policies' limits

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| “The answer uses the limits as per the current policy”. “It uses the current limits, not the archived policy's 30 days and 40 conversations.” | Recording lines 701–715 (`answer`)<br>`data/corpus/refunds-policy.md:3–5,20–24`<br>`data/corpus/refunds-policy-2024-archived.md:8–11`. | The answer uses 14 days from the first successful paid charge and fewer than 25 resolved tickets at the time of request. The archive allowed up to 30 calendar days and required fewer than 40 resolved conversations. |
| “A scale from 0 to 30 days. The current window covers the first 14 days. The archived policy's window covered 30 days. The question's 11 days falls inside the current window.” | `site/steps/search/index.html:677–682`<br>`site/css/search.css:1120–1123`<br>both policy limits above<br>recording lines 24–26,702. | The drawing marks 0–30 days, with the 14-day window and the 11-day point. The question is 3 days inside the current window. |
| “A scale from 0 to 40 resolved tickets. The current limit is 25. The archived policy's limit was 40 conversations. The question's 24 falls under the current limit.” | `site/steps/search/index.html:684–689`<br>`site/css/search.css:1124–1127`<br>both policy limits above<br>recording line 702. | The drawing marks 0–40, with 24 tickets and a cutoff at 25. The current rule allows counts up to 24. The archive allowed counts up to 39 conversations. |
| “The answer says yes, for a new self-service customer. It counts the two dozen resolved conversations as 24 resolved tickets.” | Recording lines 701–715 (`answer.text`, `citations`, `needs_escalation`)<br>`data/corpus/refunds-policy.md:3–5,20–29`. | The saved answer says the tenant “appears to be eligible” and interprets the count as 24 tickets. It assumes a new self-service customer and that none of the exclusions apply. It does not promise a refund. Handoff flag: false. |

### What can go wrong, and what DeployDesk does then

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| “A list before and after. The old policy's chunk moves from first place to the bottom, below a chunk of the newer policy.” “The old policy's chunks move to the bottom. Step D shows this on this page's question.” | `site/steps/search/index.html:711–716`<br>`retrieve.py:294–320` (`_apply_supersession_order`). | In this recording the archived refund chunk moves from 1 to 30, below its replacement. The two bank transfer archive chunks also move, to places 31 and 32. |
| “A list before and after. No chunk of the newer policy is in it, and the old policy's chunk stays in first place.” “The old chunk keeps its place. The answer model then reads it if it is among the first 8.” | `site/steps/search/index.html:719–724`<br>`retrieve.py:260–261,294–320` (`_retrieve_from_store`, `_apply_supersession_order`). | **Doesn't hold** as a general claim about keeping the same number. The old chunk stays first in the picture. In a 3-chunk check, the old chunk without its replacement moved from 2 to 1. A different archive above it moved to the bottom. It reaches the draft if its final place is 1–8. |
| “No chunk fits the question”. “A question mark, an arrow, and 8 chunks handed over. None of them is marked as fitting the question.” “The search has no cut-off. It hands over up to 8 chunks, the best it found, even when none of them answers the question.” | `site/steps/search/index.html:730–739`<br>`retrieve.py:227–261` (`_retrieve_from_store`). | The picture shows 8 to illustrate the default maximum. The search takes the leading results without testing whether any fits. This recording has 8, including chunks on subjects other than refunds. |
| “The answer model is told to answer only from those chunks. When they don't cover the question, it is told to hand the question off to a billing specialist instead of guessing.” | `prompts/answer_draft.txt:2–3`<br>`answer.py:341–348,379–404` (`_build_prompt`, `_format_context`, `_format_tool_results`). | **Doesn't hold** as the full instruction. The answer model also gets permission to use look-ups for account facts. The instruction to hand off when the evidence fails to cover the question holds. This draft got 8 chunks and 0 look-ups. |
| “A later step, Check the result, makes sure an answer cites at least one chunk, unless it hands off.” | `schema.py:123–135` (`require_citations_when_grounded`)<br>`answer.py:414–418,1411–1414` (`_parse_model_answer`, `_validate_generated_answer`). | Minimum for an answer without a handoff: 1. For a handoff: 0. The recording gives 2. |
| “Every chunk it cites must be one the search handed over.” “It doesn't read a cited chunk to see whether the chunk says what the answer claims.” | `answer.py:421–429,1411–1414` (`_validate_answer_citations`, `_validate_generated_answer`)<br>`answer.py:1198–1309` (`_review_node`, `_route_after_review`), the separate answer review. | The check compares policy and chunk IDs. It reads 0 cited texts to check support for their claims. Both citations in the recording match handed-over chunks. With answer review off, a trial answer citing an unrelated chunk passed this check. The same test with an unknown ID failed. |
| “If a draft fails that check, the answer model is asked once to fix it.” | `answer.py:191–201,1393–1423,1442–1456` (`answer_with_trace`, `_validate_generated_answer`)<br>`prompts/answer_repair.txt:1–7`. | With the default settings, one failed citation check allows 1 repair call for that draft, if there is time. A new search may lead to another draft with its own check and repair. The recording used 0 repair calls. |
| “If the draft still fails, DeployDesk plans again, and can search again.” | `answer.py:1039–1049,1122–1144,1187–1195,1479–1488,1535–1548` (`_validate_node`, `_validator_retry_state`, `_route_after_validate`, `_deficiency_from_repair_reason`). | **Doesn't hold** for all failures. The 2 citation failures can go back to planning if both the action and draft limits permit. With an unreadable reply after repair, the trial ended after 1 search, 1 draft and 1 repair. A reply cut off even after the larger retry took the same number of calls. Both went to a handoff. |
| “A question gets at most 3 searches and look-ups in all.” | `answer.py:158,813–839,941–955,1347–1364` (`MAX_PLAN_STEPS`, `_plan_node`, `_observe_node`, `_validate_max_steps`, `_action_limit_escalation`). | The limit is 3 combined. The planner checks room before starting another one. An empty search or a failed look-up stops before the count goes up. This recording made 1 search and 0 look-ups. |
| “When no try is left, DeployDesk declines, and asks a billing specialist to handle the question. The reason it gives depends on which check failed.” | `answer.py:608–623,1039–1064,1178–1195,1474–1505,1525–1548` (`_abstention_answer`, `_validate_node`, `_abstain_node`, `_validate_generated_answer`, `_truncated_answer`, `_repair_reason`, `_deficiency_from_repair_reason`). | **Doesn't hold** for all failures. An unknown citation sets `missing_evidence`. Missing citations set `unmet_subquestion`. In a trial each citation failure used 3 searches, 3 drafts and 3 repairs before the decline. The two messages report missing evidence or incomplete checks. The trace also records `parse_budget_exhausted`. Unreadable or still cut-off replies end in a handoff with `parse_budget_exhausted` or `answer_truncated`. |
| “The search finds no chunks”. “A question mark, an arrow, a search index with no chunk in it, an arrow, and a stop sign.” “This happens when the search index holds no chunks.” | `site/steps/search/index.html:753–762`<br>`retrieve.py:184–231` (`_retrieve`, `_retrieve_from_store`)<br>`retrieval/chroma_store.py:54–77` and `retrieval/pgvector_store.py:85–113` (`query`)<br>`docs/adr/0056-an-empty-search-declines-at-once.md:16–17,52–58`. | A present index with 0 chunks gives 0 hits. With a working index and positive limit, irrelevant wording and even 0 word matches do not empty the result. A missing index or mismatched list size raises an error. |
| “DeployDesk declines at once, because it found no evidence. No model writes a draft.” | `answer.py:856–894,608–623,1147–1184,1632–1653` (`_act_retrieve_node`, `_route_after_retrieve`, `_abstention_answer`, `_abstain_node`, `_build_answer_graph`)<br>`tests/test_answer.py:1723–1748`<br>`tests/test_step_events.py:574`. | An empty result goes directly to the decline. It records `missing_evidence`, with detail “No retrieved policy evidence covers the requested support information.” The outcome is `abstained`, with the handoff flag set and `escalation_reason` unset. The checks I ran with an empty Chroma collection and with `k=0` each recorded 1 empty search and 0 draft calls. A later empty search can have an earlier draft in the trace. It makes 0 more drafts. |
| “The right chunk ranks ninth or lower”. “A list. Its first 8 chunks are shaded and handed over. The right chunk is ninth, just below the shaded part.” | `site/steps/search/index.html:770–775`<br>`retrieve.py:260–261` (`_retrieve_from_store`)<br>`answer.py:379–390` (`_format_context`). | In the picture, 8 chunks get handed over and place 9 stays out. In the recording, 24 candidates stay out. The chunk the answer key expects is at place 4. |
| “The answer model never sees it.” | `answer.py:379–390,856–880,1122–1144` (`_format_context`, `_act_retrieve_node`, `_validator_retry_state`)<br>`retrieve.py:260–261` (`_retrieve_from_store`). | **Doesn't hold** as a promise across searches. The model receives 0 chunks beyond the first 8 from that search. If a later search hands the chunk over, the draft can include it. |
| “It is told to hand off rather than guess. The check also refuses a citation of any chunk the model wasn't given.” | `prompts/answer_draft.txt:2`<br>`answer.py:421–429` (`_validate_answer_citations`). | The draft receives that instruction. A citation to place 9 from this search fails the ID check. |
| “A chunk with its summary line on top. One of its paragraphs has changed, so the chunk no longer matches, and a stop sign follows.” “When the policies are loaded, DeployDesk checks that each chunk's text is the same as when its summary line was written. If it isn't, loading stops with an error. This check doesn't test whether a summary is right.” | `site/steps/search/index.html:785–797`<br>`ingest.py:203–219,301–338,557–577` (`ingest_corpus`, `add_chunk_summaries`, `_chunk_summaries_for_load`)<br>`chunk_summary_file.py:176–186` (`chunk_text_sha256`). | On loads with summaries, the code checks the saved fingerprint of each chunk's text before loading. It tests text equality without judging summary accuracy. All 79 current chunks pass. A plain load has no summaries to compare. |

`answer.py:735–765` (`_gate_escalation_reason`, `_gate_node`) stops a blank question before
search. For a question that reaches search, the public answer function and the command line
accept `k <= 0` and return no chunks even if the index holds 79. The HTTP service requires a
positive limit. A substitute search function can also return an empty list. See
`cli.py:94–100,126–131` (`main`, `_parse_args`), `config.py:686–703` (`configured_retrieve_k`)
and `tests/test_answer.py:1751–1779`. The page's “This happens when” describes one cause.
The command guide deliberately uses `--k 0` to show the decline in `docs/running.md:1950–1957`.

## The check

The proposed wording is for Claude Code and the person reviewing the page.

### Statements that don't hold

- **What an answer must come from.** The draft may use account facts as well as policy evidence.
  An answer that hands off can omit citations. Proposed wording, “For policy facts, the answer
  model uses the chunks it receives. It can also use account facts from a look-up. An answer
  without a handoff must cite at least one chunk.”
- **Only the pieces that matter.** The search can return chunks that do not fit the question.
  Proposed wording, “This step hands over up to 8 of its highest-ranked pieces of policy.”
- **The exact pieces the answer used.** The check confirms that a cited chunk was in the draft's
  policy text. It cannot tell which claims that chunk supports. Proposed wording, “DeployDesk asks the answer model
  to cite the chunks it used. The check confirms that the draft received those chunks.”
- **Adding a plan.** Current-plan wording alone does not trigger a subscription look-up.
  The question needs a customer ID, and the look-up must supply a plan. Proposed wording,
  “When a question asks about a customer's current plan and the look-up finds it, the search
  also uses the plan name.” For the drawing, “And the current plan, when the look-up finds it.”
- **The 20 lit dots.** The second grid lights 21. Its bar represents 20. The drawing change
  below would make both agree on 20. If the grid stays at 21, use “In the second, 21 dots are lit,
  and its bar is short” and draw its bar at about 41% of the first.
- **The last three before and after the move.** The drawing follows 3 archived chunks from
  places 1, 21 and 22 to the bottom. Proposed wording, “It shows the chunks that were handed
  over and the three archived chunks, at their places before and after the move.”
- **Charges that are never refunded.** Refunds policy, chunk 2, lists four exclusions and says
  to route disputes before discussing exceptions. Proposed wording, “How eligibility is measured,
  and which charges the policy excludes.”
- **View 1's distance from the question.** A lower-ranked tile can sit closer in straight-line
  distance on the oval. Proposed wording until the drawing changes, “Tiles follow a spiral in
  meaning order.”
- **View 3's words at place 31.** Both chunks contain “a”. The ranking skips it.
  Proposed wording, “Two chunks match none of the words this ranking counts. Both share place
  31, and place 32 stays empty.”
- **An old chunk keeping its place.** A different archived chunk can move past it and change
  its place. Proposed wording, “Without a chunk of its replacement, the old chunk stays in
  the group above the chunks Step D moves. The answer model reads it if it ends among the first 8.”
- **Only from those chunks.** The draft instructions allow read-only look-ups as account
  facts. Proposed wording, “The answer model uses the chunks for policy facts. It uses look-ups
  for account facts, when it has them.” Keep the instruction to hand off if it lacks evidence.
- **Planning after any failed repair.** Citation failures can send the question back to planning
  if there is room. Still-unreadable or still-cut-off replies take other routes. Proposed wording,
  “If the citations still fail the check and a try remains, DeployDesk plans again and can search
  again.”
- **A decline when no try is left.** The two citation failures give different decline messages
  at the limit. Other failures can end with a handoff. Proposed wording, “If the citations still
  fail and no try remains, DeployDesk declines and asks a billing specialist to answer.
  Its reason depends on which citation check failed.”
- **A chunk at ninth or lower never reaches the model.** This holds for the draft from that
  search. A later search can hand the chunk over. Proposed wording, “The answer model doesn't
  see that chunk in the draft from this search.”

### For the code

None. The check first listed two items here, but both are drawings on the page, not DeployDesk's
code: the lit dots in the second word grid, and the spiral in the board's first view. So neither
goes to "Carried to later rings". "Decisions" below says what the person chose for each.

Statements checked: 132. Hold: 118. Don't hold: 14. For the code: 0.

## Decisions

On 2026-11-26 the person decided each statement that doesn't hold, after Claude Code checked
the findings against the page and the code.

**Changed on the page,** in the same change as this record:
- **Adding a plan.** "When the question asks about the customer's current plan, it also includes
  the plan that the account look-up found, such as Growth." The search itself looks nothing up.
- **The 20 lit dots.** The second word grid lights 20 dots, as its bar and its description say.
  No word changes.
- **The move picture's fallback paragraph.** "It shows the merged list's first places and the
  archived chunks, before and after the move." Before the move, the archived chunks were at
  places 1, 21 and 22, not at the end of the list.
- **Refunds policy, chunk 2.** Its card reads "How eligibility is measured, and which charges the
  policy doesn't refund." The chunk lets billing operations discuss an exception, so "never" was
  too strong.

**Kept as they are:**
- **What an answer must come from, the pieces that matter, and the exact pieces it used.** These
  say what the step is for. The next sentence names the handoff exception. "What can go wrong"
  names both limits: the search has no cut-off, and the check doesn't read a cited chunk. Account
  facts belong to the deep dive on looking up the account.
- **View 1's distance from the question.** The first view shows no places, so a reader can't
  compare two tiles' order. The claim holds from one turn of the spiral to the next.
- **View 3's words at place 31.** The page says that the ranking skips small words, and "a" is one.
- **An old chunk keeping its place.** It isn't moved to the bottom, and that is what the rule
  decides. Another archived chunk can move past it only when two archived policies are among the
  32 and only one has its replacement there. This page doesn't show that case.
- **Only from those chunks.** These are the draft prompt's own words: "Answer ONLY from the
  provided context" (`prompts/answer_draft.txt:2`). The prompt treats look-up results as account
  facts.
- **Planning after a failed fix, and a decline when no try is left.** Here "that check" is the
  citation check, and its two failures give different reasons. This case doesn't describe
  unreadable or cut-off replies.
- **A chunk ranked ninth or lower.** This finding doesn't hold. A second search uses the same
  question, the same look-ups and the same number of chunks, so it returns the same 8. See
  `answer.py:831–839` (`_plan_node`), `_validator_retry_state` and `_policy_retrieval_query`.

The empty search from a limit of 0 chunks, which the note under "The search finds no chunks"
describes, is already under "Carried to later rings" in the milestone guide.
