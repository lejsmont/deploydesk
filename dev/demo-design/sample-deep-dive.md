# Search the policies

> **The webpage replaces this page.** The sample deep dive is now the webpage in the deep-dive
> folder beside this file, and its words have changed since. This page keeps the words that were
> checked against the code, and that the reader test passed, on 2026-11-13. Its headings follow
> the template's five parts as they were then. The brief now gives the template four parts.

## Why the step exists

DeployDesk answers billing questions for a fictional software company's support team. An answer
must come from the company's written policies, and must cite the policy text it used. A question
it can't answer that way goes to a billing specialist: a person who answers the questions
DeployDesk hands off.

The answer model is the language model that writes each draft. It sees only the policy text that
this step hands it. Handing it only the few pieces that matter keeps its reading short. It also
lets the answer point to the exact pieces it used.

So DeployDesk keeps its policies cut into chunks. A chunk is a short piece of one policy: a few
whole paragraphs, usually 140 words or fewer. A paragraph is never split, so a chunk with one long
paragraph can be longer.

Each chunk starts with a one-line summary of what it covers. A language model wrote these lines
once, and DeployDesk stores them with the chunks. DeployDesk is tested on 53 questions whose right
answers are known. With the summary lines, the chunks those questions needed ranked higher on
average than without them.

**Picture 1.** The current refund policy, drawn as one page. Beside it, the same page is cut into
its 3 chunks. Each chunk carries its summary line above its paragraphs.

## What it decides

This step decides which 8 chunks the answer model reads, and in what order. It doesn't write the
answer. The answer model decides, when it writes the draft, whether those chunks answer the
question.

The step searches with the question's own words. When the question asks about the customer's
current plan, it adds the plan that the account look-up found, such as Growth.

It works in six parts, in this order:

1. **Find 32 chunks by meaning.** The bge-small search model is a small open model. It turns a
   piece of text into a list of numbers, so that texts with a similar meaning get similar
   numbers. The step turns the question into numbers the same way. Then it finds the 32 chunks
   closest to the question in meaning. That is 4 times the 8 the answer model reads, so the next
   parts have room to change the order.
2. **Rank the 32 by meaning.** The chunk closest in meaning comes first.
3. **Rank the same 32 by rare matching words.** Meaning alone can rank a needed chunk too low. So
   the step also looks for each of the question's words in each chunk, and rare words count most.
   - It skips small words such as "the", "of" and "is", and ignores capital letters.
   - It drops a final "s" from longer words, so "tickets" matches "ticket".
   - A word found in only a few of the 32 chunks counts for more than a word found in many.
   - A word used twice in a chunk counts for more than once, but not twice as much.

   On DeployDesk's test questions, letting this ranking count moved the needed chunks higher on
   average. For 8 questions, they moved lower.
4. **Merge the two rankings by place.** The two rankings score chunks on different scales. When
   DeployDesk added the two scores together, the meaning score was so much larger that it decided
   alone. So instead, each chunk earns points for its place in each ranking.
   - The higher the place, the more points, but neighbouring places earn nearly the same.
   - So a chunk high in both rankings can beat a chunk that is first in one but low in the other.
   - When two chunks tie, the same one always goes first.
5. **Move replaced policies down.** A question can use an old policy's words, as the worked
   example below shows. Then the old policy's chunk can come first after merging, and take a
   place among the 8 that the current rule could have. So, when a chunk of the newer policy is
   among the 32, the old policy's chunks move to the bottom of the list.
   - The archived 2024 refund policy, for example, was replaced by the current refund policy.
   - If the newer policy has no chunk among the 32, the old chunk keeps its place.
6. **Hand over the top 8.** The first 8 chunks go to the answer model, in this order.

**Picture 2**, an illustration with made-up chunks. Two columns list the same chunks: ranked by
meaning on the left, and by rare matching words on the right. A line joins each chunk's two
places. The lines meet in one merged list in the middle. A chunk marked Archived drops to the
bottom of that list. The top 8 are shaded.

## An everyday comparison

Think of a librarian at a reference desk, handed a question.

1. The librarian pulls 32 pages from the shelves that seem to be about the same thing.
2. Each page has a sticky note on top, saying what it covers.
3. The librarian sorts the pile twice: once by how closely each page's topic matches, and once by
   which pages use the question's unusual words.
4. A page near the top of both sorts goes near the top of the final pile.
5. A page from a withdrawn edition goes to the bottom, when a page of the new edition is in the
   pile.
6. You get the top 8 pages.

The librarian doesn't answer the question. Someone else reads the 8 pages and writes the answer.
Unlike a librarian, this step makes no judgement of its own. It compares the numbers and counts
the words.

## A worked example

The example comes from a run that DeployDesk recorded when it had 12 policy documents. The run
also used DeployDesk's prompt files, its instructions to its language models, from before the
first prompt improvement edit that was approved and kept.

This question is one of the questions the site replays from a recorded run:

> A tenant's inaugural payment happened eleven calendar days ago, with two dozen resolved
> conversations. Does reimbursement remain available?

The question uses old words: "inaugural payment", "reimbursement" and "resolved conversations".
The archived 2024 refund policy uses those same words. The current refund policy says "first paid
subscription charge", "refund" and "resolved tickets".

After the two rankings were merged, a chunk of the archived 2024 refund policy came first. Chunks
of the current refund policy were among the 32 as well. So the archived chunk moved to the bottom,
and the next 8 chunks each moved up one place.

These are the 8 chunks the answer model read, in order:

1. The failed-payments policy: how failed payments are retried over 14 days.
2. The refund policy: who can get a refund, and when.
3. The refund policy: duplicate charges, account credits, and a note that it replaces the 2024
   policy.
4. The failed-payments policy: updating a payment method, invoices, and what a read-only workspace
   can't do.
5. The refund policy: how eligibility is measured, and which charges are never refunded.
6. The service-credit policy: how credits given after an outage are used.
7. The cancellation policy: what cancelling stops, and what keeps working until the paid period
   ends.
8. The proration policy: how charges are worked out for part of a billing period.

The test for this question expects chunk 2, the current rule on who can get a refund. The answer
cites chunks 2 and 5, both from the current refund policy. It says yes, for a new self-service
customer, if "resolved conversations" means resolved tickets. Its reasons: 11 days is inside the
current 14-day window, and 24 resolved tickets is fewer than the current limit of 25. It uses the
current limits, not the archived policy's 30 days and 40 conversations.

**Picture 3.** The top of the refund question's list, shown twice. On the left, as merged: the
archived chunk first, marked Archived, then the 8 chunks above. On the right, after the move: those
8 chunks lead the list, shaded, and the archived chunk sits at the bottom. The 2 chunks the answer
cites carry a tick. The run kept no other places, so the picture shows only these 9 chunks.

## What can go wrong, and what DeployDesk does then

**An old policy matches the question best.** Its chunk moves to the bottom, when a chunk of the
policy that replaced it is among the 32. The worked example shows this. If the newer policy has
no chunk among the 32, the old chunk keeps its place. The answer model then reads it if it is
among the first 8.

**No chunk fits the question.** The search has no cut-off. It hands over up to 8 chunks, the best
it found, even when none of them answers the question. What happens next:

1. The answer model is told to answer only from those chunks. When they don't cover the question,
   it is told to hand the question off to a billing specialist instead of guessing.
2. A later step, Check the result, makes sure an answer cites at least one chunk, unless it hands
   off. Every chunk it cites must be one the search handed over. The check doesn't test whether a
   cited chunk supports the claim.
3. If a draft fails that check, the answer model is asked once to fix it.
4. If the draft still fails, DeployDesk plans again, and can search again. A question gets at
   most 3 searches and look-ups in all.
5. When no try is left, DeployDesk declines, and asks a billing specialist to handle the
   question. The reason it gives depends on which check failed.

**The search finds no chunks at all.** The check then finds no evidence. DeployDesk plans again
within the same limit, then declines. One exception: if the answer model's reply is still cut off
after a retry, DeployDesk hands the question off because the reply is too long.

**The right chunk ranks ninth or lower.** The answer model never sees it. It is told to hand off
rather than guess. The check also refuses a citation of any chunk the model wasn't given.

**A policy changed after its summary lines were written.** When the policies are loaded,
DeployDesk checks that each chunk's text is the same as when its summary line was written. If it
isn't, loading stops with an error. This check doesn't test whether a summary is right.
