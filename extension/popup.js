const API = "http://127.0.0.1:8000";
const $ = (id) => document.getElementById(id);

function add(parent, tag, text, className) {
  const el = document.createElement(tag);
  el.textContent = text;
  if (className) el.className = className;
  parent.appendChild(el);
}

async function call(path, options) {
  const headers = { ...options?.headers, "X-Stock-Agent": "1" };
  const response = await fetch(API + path, { ...options, headers });
  if (!response.ok) throw new Error("Backend returned HTTP " + response.status);
  return response.json();
}

function show(data) {
  $("output").replaceChildren();
  for (const t of data.trace) {
    add($("output"), "b", `LLM call ${t.step} → [${t.source}] ${t.tool} ${t.result.error ? "(failed)" : "(ok)"}`);
    add($("output"), "pre", "Arguments: " + JSON.stringify(t.args));
    add($("output"), "pre", "Result: " + JSON.stringify(t.result, null, 1));
  }
  add($("output"), "h4", `Final answer (${data.model || "unknown model"})`);
  add($("output"), "div", data.answer, "answer");
}

async function loadAlerts() {
  try {
    const alerts = await call("/alerts");
    $("alerts").replaceChildren();
    for (const a of alerts) {
      let text = `${a.ticker} ${a.condition} ${a.target_price}: ${a.status}`;
      if (a.status === "TRIGGERED") text += ` at ${a.price} (${a.price_time})`;
      else text += `\nLast price: ${a.last_price ?? "none"} (${a.last_price_time ?? "-"})` +
        `\nChecked: ${a.checked_at ?? "not yet"} every ${a.interval_seconds ?? 60}s. ${a.note ?? ""}`;
      add($("alerts"), "div", text, "answer");
      if (a.status === "ACTIVE") {
        const button = document.createElement("button");
        button.textContent = "Test trigger (demo)";
        button.onclick = async () => {
          await call(`/alerts/${a.alert_id}/test`, { method: "POST" });
          loadAlerts();
        };
        $("alerts").appendChild(button);
      }
    }
  } catch {
    $("alerts").textContent = "Backend is not running.";
  }
}

$("send").onclick = async () => {
  const message = $("input").value.trim();
  if (!message) return;
  $("send").disabled = true;
  $("output").textContent = "Agent is working. Keep this popup open...";
  try {
    const data = await call("/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message, provider: $("provider").value }),
    });
    show(data);
    await chrome.storage.local.set({ last: data });
  } catch (error) {
    $("output").textContent = "Error: " + error.message + ". Is the backend running?";
  }
  $("send").disabled = false;
  loadAlerts();
};

$("reset").onclick = async () => {
  try {
    const { ok } = await call("/reset", { method: "POST" });
    if (!ok) return alert("A request is still running. Try again shortly.");
    await chrome.storage.local.remove("last");
    $("output").replaceChildren();
  } catch {
    $("output").textContent = "Backend is not running.";
  }
};

chrome.storage.local.get("last").then(({ last }) => last && show(last));
loadAlerts();

$("provider").onchange = () => chrome.storage.local.set({ provider: $("provider").value });
chrome.storage.local.get("provider").then(({ provider }) => provider && ($("provider").value = provider));
