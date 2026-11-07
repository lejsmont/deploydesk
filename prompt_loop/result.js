/* Save only a person's explicit choice, with confirmation when accepting against the verdict. */
"use strict";
const button = document.getElementById("save");
if (button) {
  const warning = document.getElementById("against-verdict-warning");
  const confirmation = document.getElementById("confirm-against-verdict");
  if (warning) {
    document.querySelectorAll('input[name="decision"]').forEach(input => {
      input.addEventListener("change", () => {
        warning.hidden = input.value !== "accept";
        // why: A new choice needs a fresh confirmation, so a previous click cannot authorize it.
        confirmation.checked = false;
      });
    });
  }
  button.addEventListener("click", async () => {
    const selected = document.querySelector('input[name="decision"]:checked');
    const status = document.getElementById("status");
    if (!selected) {
      status.textContent = "Choose one of the choices this page offers.";
      return;
    }
    button.disabled = true;
    try {
      const response = await fetch(new URL("choice", location.href), {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({
          value: selected.value,
          reason: document.querySelector("textarea").value,
          confirm_against_verdict: confirmation?.checked === true,
          summary_sha256: document.body.dataset.summarySha256
        })
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error);
      status.textContent = selected.value === "accept" ? "Saved." :
        "Saved. The prompt file and the snapshots are back as they were.";
      document.getElementById("commands").textContent = result.commands;
      document.querySelectorAll("input, textarea").forEach(input => { input.disabled = true; });
    } catch (error) {
      status.textContent = error.message || "The server could not be reached. Check the terminal, then try again.";
      button.disabled = false;
    }
  });
}
