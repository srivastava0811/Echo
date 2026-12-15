const state = document.getElementById("state");
async function refresh() { state.textContent = JSON.stringify(await fetch("/api/lab/state").then(r => r.json()), null, 2); }
document.querySelectorAll("[data-action]").forEach(button => button.addEventListener("click", async () => {
  button.disabled = true;
  try {
    const response = await fetch("/api/lab/mutate", { method: "POST", headers: { "Content-Type": "application/json", "X-Echo-Lab": "local-control" }, body: JSON.stringify({ action: button.dataset.action }) });
    if (!response.ok) throw new Error(`Control failed (${response.status})`);
    await refresh();
  } catch (err) { state.textContent = String(err); } finally { button.disabled = false; }
}));
void refresh();
