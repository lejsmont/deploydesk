const response = await fetch("check.json");
const check = await response.json();
document.getElementById("module-status").textContent = `Module: ${check.status}.`;
