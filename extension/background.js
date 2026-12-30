const API = "http://127.0.0.1:8000";

async function ensureAlarm() {
  if (!(await chrome.alarms.get("check"))) {
    await chrome.alarms.create("check", { periodInMinutes: 1 });
  }
}
ensureAlarm();
chrome.runtime.onStartup.addListener(ensureAlarm);

chrome.alarms.onAlarm.addListener(async () => {
  let alerts;
  try {
    alerts = await (await fetch(API + "/alerts", { headers: { "X-Stock-Agent": "1" } })).json();
  } catch {
    return; // backend not running
  }
  const { notified = [] } = await chrome.storage.local.get("notified");
  for (const a of alerts) {
    if (a.status !== "TRIGGERED" || notified.includes(a.alert_id)) continue;
    await chrome.notifications.create(a.alert_id, {
      type: "basic",
      iconUrl: "icon.png",
      title: (a.price_time === "TEST" ? "TEST: " : "") + `${a.ticker} crossed ${a.target_price}`,
      message: `Price ${a.price} (${a.condition}) at ${a.price_time}`,
    });
    notified.push(a.alert_id);
  }
  await chrome.storage.local.set({ notified });
});
