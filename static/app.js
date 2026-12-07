const $ = s => document.querySelector(s);
const NAMES = {sms: "SMS", email: "email", news: "news article"};
const EX = {
  sms: "URGENT: Your SBI account will be blocked today. Update your KYC immediately at http://sbi-kyc-update.xyz",
  email: "Subject: Security alert\nDear customer, we detected unusual activity on your account. Verify your password and card number within 24 hours or your account will be suspended. http://secure-bank-login.xyz",
  news: "Selena Gomez married to Kim Kardashian"
};
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const chips = (a, cls) => a.length ? `<ul class="chips ${cls}">${a.map(w => `<li>${esc(w)}</li>`).join("")}</ul>` : "<p class='meta'>None found.</p>";
const safeUrl = u => /^https?:\/\//i.test(u) ? esc(u) : "#";

const BADGE = {found: "Result", clean: "Clear", unsafe: "Flagged", none: "Nothing found", no_key: "Key needed",
               error: "Unavailable", skipped: "Skipped", no_links: "No links"};

function evidenceHtml(ev) {
  const rows = Object.values(ev).map(e => {
    let extra = "";
    if (e.results) extra = `<ul class="src">${e.results.map(r =>
      `<li><a href="${safeUrl(r.url)}" target="_blank" rel="noopener">${esc(r.publisher)}: ${esc(r.rating)}</a> - ${esc(r.claim).slice(0, 140)}</li>`).join("")}</ul>`;
    if (e.articles) extra = `<ul class="src">${e.articles.map(a =>
      `<li><a href="${safeUrl(a.url)}" target="_blank" rel="noopener">${esc(a.title)}</a> <span class="meta">${esc(a.source)}</span></li>`).join("")}</ul>`;
    if (e.items) extra = `<ul class="src">${e.items.map(i =>
      `<li><a href="${safeUrl(i.url)}" target="_blank" rel="noopener">${esc(i.title)}</a> <span class="meta">${esc(i.published)}</span><br><span class="meta">${esc(i.excerpt)}</span></li>`).join("")}</ul>`;
    if (e.flagged) extra = `<ul class="src">${e.flagged.map(f => `<li>${esc(f.url)} - suspected ${esc(f.threat)}</li>`).join("")}</ul>
      <p class="meta">${esc(e.attribution)} (<a href="https://safebrowsing.google.com/safebrowsing/report_phish/" target="_blank" rel="noopener">Safe Browsing</a>). Warnings show possible risk, not certainty.</p>`;
    return `<div class="ev ${e.status}"><div class="evh"><b>${esc(e.name)}</b><span class="badge">${BADGE[e.status] || e.status}</span></div>
      <p>${esc(e.message)}${e.source ? ` <span class="meta">(via ${esc(e.source)})</span>` : ""}</p>${extra}</div>`;
  });
  return rows.join("");
}

async function check() {
  const text = $("#text").value.trim();
  const kind = document.querySelector("input[name=kind]:checked").value;
  const box = $("#result"), btn = $("#check");
  btn.disabled = true; btn.textContent = "Checking...";
  try {
    const res = await fetch("/api/check", {method: "POST", headers: {"Content-Type": "application/json"},
                                           body: JSON.stringify({text, kind})});
    const d = await res.json();
    if (!res.ok) throw new Error(d.error || "Something went wrong.");
    const f = d.final;
    box.className = "result " + f.status;
    box.innerHTML = `
      <p class="verdict">${esc(f.verdict)}</p>
      <p class="meta">Checked as ${NAMES[d.kind]}. ${f.reasons.map(esc).join(" ")}</p>
      <h3>Text model: ${esc(d.verdict)} (${d.confidence}% confident)</h3>
      <div class="meter" role="img" aria-label="Risk ${d.prob_bad} percent"><i style="width:${d.prob_bad}%"></i></div>
      <div class="scale"><span>Looks normal</span><span>Style risk ${d.prob_bad}%</span><span>Looks bad</span></div>
      <h3>Online checks</h3>${evidenceHtml(d.evidence)}
      <h3>Words that raised suspicion</h3>${chips(d.red_flag_words, "r")}
      <h3>Words that looked normal</h3>${chips(d.reassuring_words, "g")}
      ${d.warnings.length ? `<h3>Red flags found</h3><ul class="warn">${d.warnings.map(w => `<li>${esc(w)}</li>`).join("")}</ul>` : ""}
      ${d.demo_model ? `<p class="note">The text model is trained on the small demo dataset. Add a real dataset and run <code>python train.py</code> for reliable accuracy.</p>` : ""}`;
  } catch (e) {
    box.className = "result empty";
    box.innerHTML = `<p class="err">${esc(e.message)}</p>`;
  } finally {
    btn.disabled = false; btn.textContent = "Check text";
  }
}
$("#check").onclick = check;
$("#clear").onclick = () => { $("#text").value = ""; $("#result").className = "result empty";
  $("#result").innerHTML = "<p class='hint'>Your result appears here.</p>"; };
document.querySelectorAll("[data-ex]").forEach(a => a.onclick = e => {
  e.preventDefault(); $("#text").value = EX[a.dataset.ex]; });
