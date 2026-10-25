// Save either page's choices through the same status and retry handling.
for (const card of document.querySelectorAll('article[data-answer-index], article[data-change-id]')) {
  const radios = [...card.querySelectorAll('input[type="radio"]')];
  if (radios.every(input => input.disabled)) continue;
  const reason = card.querySelector('textarea');
  const fix = card.hasAttribute('data-change-id');
  let savedValue = radios.find(input => input.checked)?.value;
  let savedReason = reason?.value;
  let saving = false;
  async function save() {
    const value = radios.find(input => input.checked)?.value;
    if (!value || saving) return;
    const status = card.querySelector('.save-status');
    let errorLine = "the server isn't answering at this address. Run make loop-review again, and open the address it prints.";
    saving = true;
    status.textContent = 'Saving.';
    radios.forEach(input => { input.disabled = true; });
    if (reason) reason.disabled = true;
    try {
      const payload = fix ? {
        change_id: card.dataset.changeId,
        approved: value === 'true',
        reason: reason.value,
        proposals_sha256: document.body.dataset.proposalsSha256,
      } : {
        answer_index: Number(card.dataset.answerIndex),
        real: value === 'true',
        groups_sha256: document.body.dataset.groupsSha256,
      };
      const response = await fetch(new URL(fix ? 'fix' : 'choice', window.location.href), {
        method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(payload),
      });
      const result = await response.json();
      if (!response.ok || result?.saved !== true) {
        if (!response.ok && typeof result?.error === 'string') errorLine = result.error;
        throw new Error();
      }
      savedValue = value;
      savedReason = reason?.value;
      status.textContent = 'Saved.';
      // why: Refresh counts from saved rows, including choices made in another tab.
      try {
        const page = await fetch(window.location.href);
        const updated = new DOMParser().parseFromString(await page.text(), 'text/html');
        for (const id of ['progress', 'judge-check']) {
          const current = document.getElementById(id);
          if (current) current.replaceChildren(...updated.getElementById(id).childNodes);
        }
      } catch {
        // why: A count refresh cannot undo the successful history write or change its saved status.
      }
    } catch {
      // why: Restore saved values so a refused click does not appear to have changed the history.
      radios.forEach(input => { input.checked = input.value === savedValue; });
      if (reason) reason.value = savedReason;
      status.textContent = `Not saved: ${errorLine}`;
    } finally {
      radios.forEach(input => { input.disabled = false; });
      if (reason) reason.disabled = false;
      saving = false;
    }
  }
  radios.forEach(radio => radio.addEventListener('change', save));
  if (reason) reason.addEventListener('blur', () => {
    // why: Let a radio click select its value before blur saves the edited reason.
    if (reason.value !== savedReason && radios.some(input => input.checked)) {
      card.querySelector('.save-status').textContent = 'Saving.';
      setTimeout(() => { if (reason.value !== savedReason) save(); }, 0);
    }
  });
}
