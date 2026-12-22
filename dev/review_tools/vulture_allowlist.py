"""Names Vulture may see as unused after a person has checked their callers.

Each allowed name needs one ``# why:`` comment directly above it.
Vulture treats an allowed name as used in every scanned file. For example, allowing
``params`` also hides an unrelated unused ``params`` elsewhere. This list accepts
that trade to keep framework-required names out of the findings.
"""

# why: LangGraph reads this answer-state key from the state mapping.
has_retrieved
# why: LangGraph reads this answer-state key from the state mapping.
planned_tool_call
# why: LangGraph reads this answer-state key from the state mapping.
planned_iteration_cause
# why: LangGraph reads this answer-state key from the state mapping.
retry_pending
# why: LangGraph reads this answer-state key from the state mapping.
review_route
# why: LangGraph reads this answer-state key from the state mapping.
review_revision
# why: LangGraph reads this answer-state key from the state mapping.
review_reason
# why: Prompt snapshot tests import this marker list from the module.
PROMPT_BOUNDARY_MARKERS
# why: FastAPI reads this response field after the route sets it.
status_code
# why: Database connection methods accept this required SQL argument.
params
# why: Pydantic reads this summary source field from saved JSON.
written_on
# why: Pydantic reads this class setting when it builds the model.
model_config
# why: Python passes this required argument to context-manager exit methods.
exc_type
# why: Python passes this required argument to context-manager exit methods.
traceback
# why: Pydantic reads this review decision field from saved JSON.
claims_supported
# why: Pydantic reads this review decision field from saved JSON.
escalation_necessary
# why: Pydantic reads this review decision field from saved JSON.
initial_claims_supported
# why: Pydantic reads this review decision field from saved JSON.
reviewer_effect
# why: Pydantic reads this review decision field from saved JSON.
note
# why: Pydantic reads this retrieval trace field from saved JSON.
score_method
# why: Pydantic reads this validation trace field from saved JSON.
revision_requested
# why: Pydantic reads this category field from evals/datasets/categories_v1.json.
covers
# why: prompt_loop/read_logs.py writes this saved-answer field.
service_revision
# why: The rank check's JSON report records each wanted chunk's rank before the corpus grew.
rank_before
# why: The rank check's JSON report records each wanted chunk's rank after the corpus grew.
rank_after
# why: The rank check's JSON report records whether each wanted chunk was in the earlier answer window.
in_window_before
# why: The rank check's JSON report records whether each wanted chunk is in the later answer window.
in_window_after
# why: The rank check's JSON report records how the wanted chunks' ranks changed.
rank_movement
# why: The rank check's JSON report lists wanted chunks near the end of or beyond the answer window.
answer_window_edge
# why: The rank check's JSON report lists new chunks in each question's answer window.
new_answer_window_chunks
# why: The rank check's JSON report lists wanted chunks that left the answer window.
wanted_chunks_that_left
# why: Tests get the chunks exactly as the loader cuts them so they can check the saved summaries.
load_corpus_chunks
# why: answer.py reads repair_reason from the generated reply for the check event.
repair_reason
# why: answer.py reads the first failed look-up's reason when it hands off the question.
first_look_up_failure_reason
# why: The steps in answer.py read step_events from the graph state to report progress.
step_events
# why: test_demo_record.py reads recording_path from the run log to check which file was saved.
recording_path
# why: site/js/search.js reads each chunk's place in the search by meaning.
place_by_meaning
# why: site/js/search.js reads each chunk's place in the search by words.
place_by_words
# why: site/js/reply.js reads whether the draft calls for a handoff.
needs_handoff
# why: site/js/panels.js reads the reason for a handoff when it shows the check result.
handoff_reason
# why: test_step_events.py reads sequence to check that events arrive in order without gaps.
sequence
# why: site/js/run.js reads step_pass as "pass" to match each step's start and finish.
step_pass
# why: StepEvents reads the storyboard's nodes to find the step to show.
nodes
# why: StepEvents reads the storyboard's routes to find the arrow to show.
routes
# why: dev/demo-design/tools/upload.py calls compare_demo_data. Vulture skips that folder.
compare_demo_data

# why: FastAPI calls this gateway exception handler for invalid input.
invalid_input
# why: FastAPI calls this gateway exception handler for unmatched routes.
invalid_route
# why: Pydantic writes this field of the run_finished line.
tool_evidence_error
# why: The export writes this field to site/data/live.json and site/js/home.js reads it.
switch_shown_on
