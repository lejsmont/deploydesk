/**
 * Break the home page's rules on the matching plant: a Continue that moves two steps, a
 * picker that loads a new page on a choice, and a picker that shows each recording as it
 * arrives, so that a choice made earlier can replace the last one.
 */
const twoSteps = document.querySelector("#two-steps");
if (twoSteps) {
  const player = twoSteps.closest("[data-recording-player]");
  twoSteps.addEventListener("click", () => {
    player.dataset.recordingStep = Number(player.dataset.recordingStep) + 2;
  });
}

const hasty = document.querySelector("#hasty-picker");
if (hasty) hasty.addEventListener("change", () => location.assign(`?chosen=${hasty.value}`));

const late = document.querySelector("#late-picker");
if (late) {
  const player = late.closest("[data-recording-player]");
  late.addEventListener("change", async () => {
    const id = late.value;
    const recording = await (await fetch(`/data/recordings/${id}.json`)).json();
    player.dataset.recordingQuestion = id;
    player.querySelector("[data-question-text]").textContent = recording.question.question;
  });
}
