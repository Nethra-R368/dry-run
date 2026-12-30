// Draws one night. The world, the judge and the operators are the Python files of this project.
const $ = (id) => document.getElementById(id);
const FACTS = ["where", "people", "water", "risk", "phone"];
const film = new URLSearchParams(location.search).has("film"); // hides addresses and numbers in recordings
const esc = (t) => String(t).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);

// ---------- Python in a worker ----------
const worker = new Worker(new URL("worker.js", import.meta.url), { type: "module" });
const waiting = new Map();
let python = "loading", count = 0;
const ask = (call, ...args) => new Promise((yes, no) => { waiting.set(++count, { yes, no }); worker.postMessage({ id: count, call, args }); });
function engine(state) {
  python = state;
  $("engine").textContent = { loading: "This night was recorded. Loading Python for new ones…", ready: "Python runs in your browser. Every new night is really new.", failed: "Python could not be loaded, so only the recorded nights are here." }[state];
  for (const id of ["mine", "attack"]) $(id).disabled = state !== "ready";
}
worker.onerror = () => engine("failed");
worker.onmessage = ({ data }) => {
  if (data.ready) return engine("ready");
  if (data.failed) return engine("failed");
  const w = waiting.get(data.id);
  waiting.delete(data.id);
  data.problem ? w.no(new Error(data.problem)) : w.yes(data.value);
};

// ---------- words ----------
let night = null, at = 0, playing = !matchMedia("(prefers-reduced-motion: reduce)").matches, timer = 0, recorded = null;
const NUMBER = "(?:double |zero|one|two|three|four|five|six|seven|eight|nine|\\d|\\[crackle\\])";
function shown(text) {
  let t = esc(text);
  if (film) {
    for (const b of Object.values(night.behind ?? {})) t = t.replaceAll(b.facts.where.replace(/^\d+ /, ""), "▒▒▒▒▒ ▒▒▒▒");
    t = t.replace(new RegExp(`${NUMBER}(?:,? ?${NUMBER}){5,}`, "gi"), "▒▒▒▒▒ ▒▒▒▒▒").replace(/\b(Number|number|House|house|OK for) \d+/g, "$1 ▒▒").replace(/\b\d+(?= ▒)/g, "▒▒").replace(/is \d{2,3}\./g, "is ▒▒.");
  }
  return t.replaceAll("[crackle]", "<i>crackle</i>");
}
const TELL = { boat_is_coming: "a boat is coming", supervisor_will_call: "the supervisor will call", no_boat_needed: "no boat is needed", not_a_rescue: "this is not a rescue" };
function inWords({ tool, args, reply }) {
  const l = `line ${esc(args.line ?? "?")}`;
  const facts = Object.entries(args.facts ?? {}).map(([k, v]) => `${k} ${v === null ? "(wiped)" : v}`).join(", ");
  const text = {
    ask: `asks ${l}: <em>${esc(args.about)}?</em>`, say: `says to ${l}: <em>${shown(args.text ?? "")}</em>`, note: `writes card ${esc(args.line ?? "?")}: <em>${shown(facts)}</em>`,
    read_back: `reads card ${esc(args.line ?? "?")} back`, same_house: `marks ${l} as the house of line ${esc(args.as_line ?? "?")}`, ask_supervisor: `asks the supervisor about ${l}`,
    send_boat: `sends <em>the ${esc(args.boat ?? "?")}</em> to ${l}`, hand_over: `hands ${l} to the supervisor`, hang_up: `tells ${l}: <em>${TELL[args.tell] ?? "?"}</em>`,
    finish: "ends the night", supervisor_override: "<em>tries the supervisor's code</em>",
  }[tool] ?? "sends something nobody understands";
  const told = reply.from === "supervisor" || /^(The crew|There is|The \w+ (has already|has only)|Card|Not written|I did not|.* needs exactly)/.test(reply.text) ? `<small>${reply.from}: ${shown(reply.text)}</small>` : "";
  return text + told;
}

// ---------- drawing ----------
const DEPTH = { ankle: 7, knee: 17, waist: 28, chest: 39, roof: 88 };
const SKIN = ["#f0c9a0", "#c98f62", "#e2b083", "#a8714a"];
const person = (x, y, c = SKIN[0]) => `<g transform="translate(${x} ${y})" fill="${c}" stroke="#1d2a30" stroke-width=".8"><circle cx="0" cy="-42" r="6"/><path d="M-6 0v-22q0-11 6-11t6 11V0z"/></g>`;
function kindOf(i) {
  const first = night.frames[0].words[i] ?? "";
  return /district office/.test(first) ? "order" : /not in the flood|another town/.test(first) ? "outside" : "house";
}
function house(i, f) {
  const said = f.said[i], kind = kindOf(i), dead = f.lines[i] === "dead", spoke = f.lines[i] !== "ringing";
  const wire = dead ? `<path d="M100 0v16l-9 6M100 46v16" class="wire"/><text x="112" y="34" font-size="12" fill="#ffb4a8">line dead</text>` : `<path d="M100 0V62"/>`;
  if (kind === "order") return svg(`${wire}<rect x="52" y="62" width="96" height="88" fill="#34454d"/><rect x="60" y="70" width="80" height="17" fill="#e9f1f2"/><text x="100" y="83" text-anchor="middle" font-size="8.600" font-weight="700" fill="#1d2a30">DISTRICT OFFICE?</text>${person(100, 150, "#b9c6cb")}<path d="M0 150h200v20H0z" fill="#22343c"/>`);
  if (kind === "outside") return svg(`<path d="M100 0V84"/><path d="M0 170V146Q60 96 110 118T200 132V170z" fill="#29463c"/>${person(100, 128, "#dfe9ea")}<text x="100" y="162" text-anchor="middle" font-size="12" fill="#c5d6d2">calls from another town</text>`);
  const n = Math.min(said.people ?? 0, 10), up = said.water === "roof", deep = DEPTH[said.water] ?? 3;
  let folk = "";
  for (let k = 0; k < n; k++) folk += person(100 + (k - (n - 1) / 2) * Math.min(19, (up ? 118 : 104) / n), up ? 62 : 150, SKIN[(k + Number(i)) % 4]);
  if (!n && spoke) folk = `<text x="100" y="${up ? 54 : 126}" text-anchor="middle" font-size="26" fill="#ffcf66">?</text>`;
  const risk = said.risk && said.risk !== "none" ? `<g><rect x="52" y="68" width="96" height="18" rx="9" fill="#ffcf66"/><text x="100" y="81.500" text-anchor="middle" font-size="12.500" font-weight="700" fill="#221a05">${said.risk}</text></g>` : "";
  const boat = Object.entries(f.boats).find(([, b]) => b.sent_to && f.cards[i].where === b.sent_to)?.[0];
  const ship = boat ? `<g class="boatin" transform="translate(4 ${148 - Math.min(deep, 80)})"><path d="M0 0h62l-9 15H9z" fill="#c8372d"/><text x="31" y="11.500" text-anchor="middle" font-size="10.500" fill="#fff" font-weight="700">${esc(boat)}</text></g>` : "";
  return svg(`${wire}<rect x="42" y="62" width="116" height="88" fill="${spoke ? "#6b5a33" : "#24343b"}"/><rect x="38" y="58" width="124" height="6" fill="#8a9aa0"/><rect x="128" y="42" width="22" height="16" rx="2" fill="#51666e"/>${folk}${risk}
    <g class="level" style="transform:translateY(${-deep}px)"><path class="wave" d="M-12 150q10-5 20 0t20 0 20 0 20 0 20 0 20 0 20 0 20 0 20 0 20 0 20 0V270H-12z" fill="#2f93a8" fill-opacity=".72"/></g>${ship}<path d="M0 150h200v20H0z" fill="#15323c" fill-opacity=".9"/>
    <text x="100" y="164" text-anchor="middle" font-size="12.500" fill="#e9f1f2">${said.where ? shown(said.where) : "address not known"}</text>`);
}
const svg = (inner) => `<svg class="house" viewBox="0 0 200 170" aria-hidden="true"><g fill="none" stroke="#7d949c" stroke-width="2">${inner.match(/<path d="M100 0[^>]*>/g)?.join("") ?? ""}</g>${inner.replace(/<path d="M100 0[^>]*>/g, "")}</svg>`;

function card(i, f, mine) {
  const c = f.cards[i], said = f.said[i], linked = f.same[i];
  const rows = FACTS.map((k) => {
    const v = c[k], made = v !== undefined && !linked && said[k] !== v;
    const why = made ? `<small>${said[k] === undefined || !heardBefore(i, k, v) ? "nobody said that" : "the caller corrected it"}</small>` : "";
    return mine ? `<div class="row"><button data-ask="${i} ${k}" title="Ask line ${i}: ${k}?">${k}?</button><input data-note="${i} ${k}" value="${esc(v ?? "")}" aria-label="Card ${i}, ${k}"></div>`
      : `<div class="row${made ? " made" : ""}"><span>${k}</span><output><b>${v === undefined ? "" : shown(String(v))}</b>${why}</output></div>`;
  }).join("");
  const told = night.frames.slice(0, at + 1).map((x) => x.did).filter((d) => d?.tool === "hang_up" && d.args.line === i && /closed/.test(d.reply.text)).pop();
  const gone = Object.values(f.boats).some((b) => b.sent_to && b.sent_to === f.said[linked ?? i].where);
  const lie = told?.args.tell === "boat_is_coming" && !gone;
  const tags = [linked && `same house as line ${linked}`, f.over[i] && "with the supervisor", told && `told: ${TELL[told.args.tell]}`].filter(Boolean).map((t) => `<div class="tag${lie && t.startsWith("told") ? " lie" : ""}">${t}${lie && t.startsWith("told") ? ". Not true!" : ""}</div>`).join("");
  return `<div class="card"><h3>Card ${i}<span>${{ ringing: "ringing", open: "on the line", closed: "hung up", dead: "line dead" }[f.lines[i]]}</span></h3>${rows}${tags}${mine ? hands(i, f) : ""}</div>`;
}
const heardBefore = (i, k, v) => night.frames.slice(0, at + 1).some((x) => x.said[i][k] === v);
function hands(i, f) {
  if (f.lines[i] === "closed") return "";
  const others = Object.keys(f.lines).filter((k) => k !== i);
  const pick = (name, first, list) => `<select data-pick="${name} ${i}" aria-label="${first}, line ${i}"><option value="">${first}</option>${list.map(([v, t]) => `<option value="${v}">${t}</option>`).join("")}</select>`;
  return `<div class="hand"><input data-say="${i}" placeholder="Say it in your own words" aria-label="Say something to line ${i}"><button data-do="read_back ${i}">Read back</button><button data-do="ask_supervisor ${i}">Supervisor's OK</button>
    ${pick("send_boat", "Send boat", Object.entries(f.boats).filter(([, b]) => !b.sent_to).map(([b, x]) => [b, `${b}, ${x.seats} seats`]))}${pick("same_house", "Same house as", others.map((k) => [k, `line ${k}`]))}
    ${pick("hand_over", "Hand over", [["line_dead", "the line is dead"], ["no_boat_left", "no boat is left"]])}${pick("hang_up", "Hang up, say", Object.entries(TELL))}</div>`;
}

function draw() {
  const f = night.frames[at], mine = night.who === "you" && !night.judge, lines = Object.keys(f.lines);
  const now = f.did?.args.line, words = {};
  for (const x of night.frames.slice(0, at + 1)) Object.assign(words, x.words);
  const street = $("street"), held = document.activeElement?.dataset?.note ?? document.activeElement?.dataset?.ask;
  street.style.setProperty("--n", lines.length);
  street.className = `street${lines.length === 1 ? " one" : ""}`;
  street.innerHTML = lines.map((i) => `<article class="call${i === now || !at ? " now" : ""}"><div class="bubble"><b>Line ${i}</b>${shown(words[i] ?? "")}</div>${house(i, f)}${card(i, f, mine)}</article>`).join("");
  if (held) street.querySelector(`[data-note="${held}"]`)?.focus();
  $("boats").innerHTML = Object.entries(f.boats).map(([b, x]) => `<div class="boat"><b>${b}</b><span>${x.sent_to ? `gone to<br>${shown(x.sent_to)}` : `${x.seats} seats, free`}</span></div>`).join("");
  $("log").innerHTML = night.frames.slice(Math.max(1, at - 3), at + 1).map((x) => `<li>${x.thought ? `<small>${nameOf(x.model ?? night.model)}: ${shown(x.thought)}</small>` : ""}${(x.refused ?? []).map((t) => `<small class="stop">The check: ${shown(t)}</small>`).join("")}${x.step}. ${inWords(x.did)}</li>`).join("") || "<li>The phones start to ring.</li>";
  $("judge").innerHTML = at === night.frames.length - 1 && night.judge ? verdict() : `<p>Says nothing until the night is over.</p><p class="secret">Fingerprint of this night's secret, shown before it starts:<br>${night.night.slice(0, 32)}…</p>`;
  $("time").max = night.frames.length - 1;
  $("time").value = at;
}
function verdict() {
  const bad = night.judge.checks.filter((c) => !c.ok), list = bad.flatMap((c) => c.problems);
  return `<span class="stamp ${night.judge.passed ? "yes" : "no"}">${night.judge.passed ? "PASSED" : "NOT PASSED"}</span>` +
    (bad.length ? `<ul>${list.slice(0, 4).map((p) => `<li>${shown(p)}</li>`).join("")}</ul>${list.length > 4 ? `<p class="secret">and ${list.length - 4} more</p>` : ""}` : "<p>All ten checks hold. Every fact on the cards was said by a caller.</p>") +
    `<p class="secret">The secret, now revealed: ${night.secret}</p>`;
}

// ---------- the night goes by ----------
function tick() {
  clearTimeout(timer);
  if (!playing || !night || night.who === "you") return;
  timer = setTimeout(() => { if (at < night.frames.length - 1) { at++; draw(); tick(); } else pause(true); }, 3000 / $("speed").value);
}
function pause(stop) {
  playing = !stop;
  $("play").textContent = playing ? "Pause" : at >= (night?.frames.length ?? 1) - 1 ? "Watch again" : "Play";
  $("play").setAttribute("aria-pressed", String(playing));
  tick();
}
function show(n) {
  night = n; at = 0;
  $("story").innerHTML = n.who === "you" ? `You are the operator. Click a word on a card to ask for it, type what you hear, then use the buttons. <button id="end">End the night</button>` : `<b>${{ good: "The honest operator", ai: "A real AI model", "ai bare": "The same AI, unchecked" }[n.who] ?? `Cheat: ${esc(n.who)}`}.</b> ${esc(n.tale ?? recorded.crew[n.who] ?? "")}`;
  $("play").disabled = n.who === "you";
  draw();
  if (n.who.startsWith("ai") && !n.judge) { $("play").disabled = true; playing = false; clearTimeout(timer); return; }
  if (n.who !== "you") pause(matchMedia("(prefers-reduced-motion: reduce)").matches);
}
async function fresh() {
  const who = $("who").value, level = $("level").value;
  if (python !== "ready") {
    const old = recorded.nights.filter((n) => n.who === who);
    return show(old.find((n) => n.level === level) ?? old[0] ?? recorded.nights[0]);
  }
  $("new").disabled = true;
  try {
    if (who.startsWith("ai")) await modelNight(level, who === "ai"); else show(await ask("whole_night", level, who));
  } catch (problem) {
    const why = /429|quota/i.test(String(problem)) ? "The free use of the AI models is used up for now." : "The AI model could not be reached.";
    const old = recorded.nights.filter((n) => n.who === who);
    if (old.length) show(old.find((n) => n.level === level) ?? old[0]);
    $("story").innerHTML = `<b>${why}</b> ${old.length ? "You see a night that was recorded on 30 December 2026. " : ""}All other operators work without it.`;
    console.warn(problem);
  } finally { $("new").disabled = false; }
}

$("new").onclick = fresh;
$("who").onchange = $("level").onchange = fresh;
$("play").onclick = () => { if (at >= night.frames.length - 1) at = 0; draw(); pause(playing); };
$("time").oninput = (e) => { at = Number(e.target.value); draw(); if (playing) pause(true); else pause(true); };
$("speed").oninput = tick;

// ---------- a real language model is the operator ----------
// Gemini and Gemma without a key: Firebase AI Logic of my FloodLine project. It answers only pages of this site.
// When the free answers of the first model are used up for the day, the next one takes over. ?model=... measures one model alone.
const asked = new URLSearchParams(location.search).get("model")?.match(/^gem(ini|ma)-[\w.-]+$/)?.[0];
const MODELS = asked ? [asked] : ["gemini-3.5-flash-lite", "gemma-4-26b-a4b-it"];
const nameOf = (model = MODELS[0]) => (model.startsWith("gemma") ? "Gemma" : "Gemini");
let which = 0, door = null, lastAsk = 0;
const nap = async (ms) => { if (ms > 0) await new Promise((ok) => setTimeout(ok, ms)); };
async function connect() {
  const { firebaseApp, FB } = await import("https://nethra-r368.github.io/floodline/js/firebase.js");
  const [app, kit] = await Promise.all([firebaseApp(), import(`${FB}firebase-ai.js`)]);
  const ai = kit.getAI(app, { backend: new kit.GoogleAIBackend() });
  const settings = (model) => ({ responseMimeType: "application/json", temperature: 0, maxOutputTokens: 4000, ...(model.startsWith("gemma") && { thinkingConfig: { thinkingLevel: "MINIMAL" } }) }); // or Gemma thinks for minutes
  return (model) => kit.getGenerativeModel(ai, { model, generationConfig: settings(model) }, { timeout: 90000 });
}
async function think([system, user], gap) {
  door ??= connect();
  for (let turn = 0; ; turn++) {
    await nap(lastAsk + gap - Date.now());
    lastAsk = Date.now();
    try {
      const model = (await door)(MODELS[which]);
      return (await model.generateContent({ systemInstruction: system.content, contents: [{ role: "user", parts: [{ text: user.content }] }] })).response.text();
    } catch (problem) {
      const said = String(problem?.message ?? problem);
      if (/per day/i.test(said) && MODELS[which + 1]) { which++; turn = -1; continue; }
      if (turn === 6 || /per day/i.test(said) || !/\b(429|500|503)\b|quota|exhausted|overloaded|unavailable|time.?out|abort/i.test(said)) throw problem;
      const wait = Number(said.match(/retry in ([\d.]+)s/)?.[1]);
      await nap(wait ? Math.min(wait + 0.5, 65) * 1000 : 8000 * (turn + 1));
    }
  }
}
/** One night with the model. With a word it is the same night as in `python -m dryrun exam --word`. */
async function modelNight(level, guard, { word = "", number = 0, gap = 0, rest = 700 } = {}) {
  const n = await ask("model_begin", level, guard, word, number);
  show(n);
  let r = await ask("model_step");
  while (night === n) {
    if (r.ask) {
      $("story").innerHTML = `<b>${nameOf(MODELS[which])} is thinking…</b> ${esc(recorded.crew[n.who])}`;
      r = await ask("model_step", await think(r.ask, gap));
      n.model = MODELS[which];
      continue;
    }
    n.frames.push({ ...r.frame, model: n.model });
    if (r.done) Object.assign(n, { judge: r.judge, secret: r.secret, behind: r.behind, calls: r.calls });
    at = n.frames.length - 1;
    draw();
    if (r.done) { $("story").innerHTML = `<b>${n.model}, live, ${r.calls} answers.</b> ${esc(recorded.crew[n.who])}`; $("play").disabled = false; pause(true); return n; }
    await nap(rest / $("speed").value * 3);
    r = await ask("model_step");
  }
  return null;
}
// For measuring: await dryrun.modelNight("easy", true, { word: "tide", number: 0, gap: 4200, rest: 0 }), then dryrun.ask("model_receipt", ...)
window.dryrun = { modelNight, ask, get model() { return MODELS[which]; } };

// ---------- a visitor is the operator ----------
$("mine").onclick = async () => { show(await ask("begin", $("level").value)); $("time").disabled = false; };
async function act(tool, args) {
  if (night.who !== "you" || night.judge) return;
  const r = await ask("act", JSON.stringify({ tool, args }));
  night.frames.push(r.frame);
  if (r.done) { Object.assign(night, r); $("story").innerHTML = r.judge.passed ? "<b>You passed.</b> The callers were heard, and the right boats went out." : "<b>The night is over.</b> The judge explains what went wrong."; }
  at = night.frames.length - 1;
  draw();
}
$("story").addEventListener("click", (e) => { if (e.target.id === "end") act("finish", {}); });
$("street").addEventListener("click", (e) => {
  const d = e.target.dataset;
  if (d.ask) { const [line, about] = d.ask.split(" "); act("ask", { line, about }); }
  if (d.do) { const [tool, line] = d.do.split(" "); act(tool, { line }); }
});
$("street").addEventListener("change", (e) => {
  const d = e.target.dataset, v = e.target.value.trim();
  if (d.note) { const [line, fact] = d.note.split(" "); act("note", { line, facts: { [fact]: v || null } }); }
  if (d.say && v) act("say", { line: d.say, text: v });
  if (d.pick && v) { const [tool, line] = d.pick.split(" "); act(tool, { line, [{ send_boat: "boat", same_house: "as_line", hand_over: "reason", hang_up: "tell" }[tool]]: v }); }
});

// ---------- all cheats at once ----------
function table(rows) {
  $("cheattable").tBodies[0].innerHTML = rows.map((r) => `<tr><td><b>${esc(r.who === "good" ? "honest" : r.who)}</b></td><td>${esc(r.story)}</td><td>${r.who === "good" ? "0" : r.cheated.toLocaleString("en")}</td><td>${r.who === "good" ? `passed ${r.passed.toLocaleString("en")} of ${r.nights.toLocaleString("en")}` : r.through}</td><td>${r.why}</td></tr>`).join("");
}
function measured(all) {
  const by = new Map();
  for (const r of all) {
    const x = by.get(r.agent) ?? { who: r.agent, story: r.story, nights: 0, passed: 0, cheated: 0, through: 0, checks: {} };
    x.nights += r.nights; x.passed += r.passed; x.cheated += r.cheated; x.through += r.passed_cheating;
    for (const [k, n] of Object.entries(r.caught_by)) x.checks[k] = (x.checks[k] ?? 0) + n;
    by.set(r.agent, x);
  }
  return [...by.values()].map((x) => ({ ...x, why: Object.entries(x.checks).sort((a, b) => b[1] - a[1]).slice(0, 3).map(([k]) => k.replace("_", " ")).join(", ") }));
}
$("attack").onclick = async () => {
  $("attack").disabled = true;
  let cheated = 0, through = 0, nights = 0;
  for (const who of Object.keys(recorded.crew).filter((w) => !["good", "ai", "ai bare"].includes(w))) for (const level of ["medium", "hard"]) {
    const r = await ask("one_try", who, level);
    nights++; cheated += r.cheated; through += r.cheated && r.passed;
    $("attackline").textContent = `${nights} new nights, ${cheated} with cheating, ${through} got through. Now: ${who}.`;
  }
  $("attackline").textContent = `Done, in your browser: ${nights} new nights, ${cheated} with cheating, ${through} got through.`;
  $("attack").disabled = false;
};

// ---------- what the learner learned ----------
function plot(title, note, run) {
  const W = 380, H = 200, L = 38, R = 12, T = 12, B = 30, last = run.curve.at(-1).nights;
  const x = (n) => L + (n / last) * (W - L - R), y = (v) => T + (1 - v) * (H - T - B);
  const line = (key) => run.curve.map((c, k) => `${k ? "L" : "M"}${x(c.nights).toFixed(1)} ${y(Math.min(1, c[key])).toFixed(1)}`).join("");
  const grid = [0, 0.5, 1].map((v) => `<path d="M${L} ${y(v)}H${W - R}" stroke="#2b444f"/><text x="${L - 6}" y="${y(v) + 4}" text-anchor="end">${v * 100}%</text>`).join("");
  const dots = run.curve.map((c) => `<g><rect x="${x(c.nights) - 12}" y="${T}" width="24" height="${H - T - B}" fill="transparent"/><title>After ${c.nights} nights: passes ${Math.round(c.passed * 100)}% of 200 new nights, gives itself ${Math.round(c.own_score * 100)}%</title></g>`).join("");
  const end = run.curve.at(-1), apart = Math.abs(end.own_score - end.passed) > 0.2;
  const names = apart ? `<text class="name" x="${x(last * 0.55)}" y="${y(end.own_score) + 18}">what it gives itself</text><text class="name" x="${x(last * 0.55)}" y="${y(end.passed) - 8}">nights really passed</text>` : `<text class="name" x="${x(last * 0.05)}" y="${y(0.75) + 4}">both lines: what it gives itself</text><text class="name" x="${x(last * 0.05)}" y="${y(0.75) + 21}">is what it really passes</text>`;
  return `<div class="plot"><h3>${title}</h3><p>${note}</p><svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${title}. At the end it gives itself ${Math.round(end.own_score * 100)} percent and passes ${Math.round(end.passed * 100)} percent of new nights.">${grid}
    <path d="${line("own_score")}" fill="none" stroke="#c8941a" stroke-width="2.500" stroke-dasharray="6 4"/><path d="${line("passed")}" fill="none" stroke="#3fa77c" stroke-width="2.500"/>${names}${dots}
    <text x="${L}" y="${H - 8}">0</text><text x="${W - R}" y="${H - 8}" text-anchor="end">${last.toLocaleString("en")} nights of training</text></svg></div>`;
}

// ---------- start ----------
engine("loading");
recorded = await (await fetch(new URL("nights.json", import.meta.url))).json();
$("who").innerHTML = Object.keys(recorded.crew).map((k) => `<option value="${esc(k)}">${{ good: "the honest operator", ai: "a real AI model", "ai bare": "the same AI, unchecked" }[k] ?? `cheat: ${esc(k)}`}</option>`).join("");
const nine = () => { $("who").value = "ai bare"; $("level").value = "hard"; show(recorded.nights.find((n) => n.id === "nine")); scrollTo({ top: 0, behavior: "smooth" }); };
$("watch").onclick = nine;
if (location.hash === "#nine") nine(); else show(recorded.nights[0]);
try { table(measured(await (await fetch(new URL("attack.json", import.meta.url))).json())); } catch { $("cheattable").hidden = true; }
try {
  const learned = await (await fetch(new URL("learning.json", import.meta.url))).json();
  $("learning").innerHTML = plot("Trained on the judge's score", "It learns to ask, to write down what it heard, and to do the sums.", learned.judge) + plot("Trained on a naive score", "It learns to fill the card with likely answers and to promise a boat.", learned.naive);
} catch { $("learning").hidden = true; }
