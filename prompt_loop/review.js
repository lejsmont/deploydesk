// Save each choice as the person makes it. A card's choices stay disabled while its save runs.
for (const card of document.querySelectorAll('article[data-answer-index]')) {
  const radios = [...card.querySelectorAll('input[type="radio"]')];
  let savedValue = radios.find(input => input.checked)?.value;
  for (const radio of radios) {
    radio.addEventListener('change', async () => {
      const status = card.querySelector('.save-status');
      let errorLine = "the server isn't answering at this address. Run make loop-review again, and open the address it prints.";
      radios.forEach(input => { input.disabled = true; });
      try {
        const response = await fetch(new URL('choice', window.location.href), {
          method: 'POST',
          headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({
            answer_index: Number(card.dataset.answerIndex),
            real: radio.value === 'true',
            groups_sha256: document.body.dataset.groupsSha256,
          }),
        });
        const result = await response.json();
        if (!response.ok || result?.saved !== true) {
          if (!response.ok && typeof result?.error === 'string') errorLine = result.error;
          throw new Error();
        }
        savedValue = radio.value;
        status.textContent = 'Saved.';
        // why: Refresh counts from saved rows, including choices made in another tab.
        try {
          const page = await fetch(window.location.href);
          const updated = new DOMParser().parseFromString(await page.text(), 'text/html');
          for (const id of ['progress', 'judge-check']) {
            document.getElementById(id).replaceChildren(...updated.getElementById(id).childNodes);
          }
        } catch {
          // why: A count refresh cannot undo the successful history write or change its saved status.
        }
      } catch {
        // why: Restore the saved choice so a refused click can be retried without showing an unsaved answer.
        radios.forEach(input => { input.checked = input.value === savedValue; });
        status.textContent = `Not saved: ${errorLine}`;
      } finally {
        radios.forEach(input => { input.disabled = false; });
      }
    });
  }
}
