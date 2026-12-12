const lent = matchMedia("(prefers-reduced-motion: reduce)").matches, ease = t => 1 - Math.pow(1 - t, 3);
const fmt = (el, x) => el.textContent = el.dataset.pre + Math.round(x).toLocaleString("ro-RO") + el.dataset.suf;
function numara(root, vechi = new Map()) {
  root.querySelectorAll("[data-n]").forEach(el => {
    const to = +el.dataset.n, from = vechi.has(el.dataset.k) ? vechi.get(el.dataset.k) : 0;
    if (lent || from === to) return fmt(el, to);
    if (vechi.size) el.classList.add("flash");
    const t0 = performance.now(), d = vechi.size ? 700 : 1300;
    const pas = t => { const k = Math.min(1, (t - t0) / d); fmt(el, from + (to - from) * ease(k)); if (k < 1) requestAnimationFrame(pas) };
    fmt(el, from); requestAnimationFrame(pas);
  });
}
function lumina(root) {
  root.querySelectorAll(".card,.alerta,.kpis>div").forEach(c => c.addEventListener("pointermove", ev => {
    const r = c.getBoundingClientRect(); c.style.setProperty("--mx", ev.clientX - r.left + "px"); c.style.setProperty("--my", ev.clientY - r.top + "px");
  }));
}
let ceas;
async function schimba(html) {
  const nou = new DOMParser().parseFromString(html, "text/html").querySelector("main"), m = document.querySelector("main");
  if (!nou) return;
  const vechi = new Map([...m.querySelectorAll("[data-n]")].map(el => [el.dataset.k, +el.dataset.n]));
  const chei = new Set([...m.querySelectorAll("[data-k]")].map(el => el.dataset.k));
  const pune = () => { m.replaceWith(nou); document.body.classList.add("calm");
    nou.querySelectorAll("[data-k]").forEach(el => { if (!el.dataset.n && !chei.has(el.dataset.k)) el.classList.add("proaspat") });
    numara(nou, vechi); lumina(nou); urmareste(); };
  document.startViewTransition && !lent ? document.startViewTransition(pune) : pune();
}
function urmareste() {
  clearTimeout(ceas);
  const ms = +document.querySelector("main").dataset.live;
  if (ms) ceas = setTimeout(() => fetch(location.href).then(r => r.text()).then(schimba).catch(urmareste), ms);
}
document.addEventListener("submit", ev => {
  const f = ev.target; ev.preventDefault();
  f.querySelector("button")?.classList.add("ocupat");
  fetch(f.action, { method: "POST", body: new URLSearchParams(new FormData(f)) }).then(r => r.text().then(t => {
    if (r.redirected) history.replaceState(null, "", r.url); schimba(t) }));
});
numara(document); lumina(document); urmareste();
