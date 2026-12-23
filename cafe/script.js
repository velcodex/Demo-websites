/* Edit drink copy and prices here. */
const DRINKS = {
  espresso: {
    line1: "Iced Latte",
    line2: "& Double Espresso",
    price: "₹320",
    desc: "Two shots of house espresso poured over cold milk and clear ice. Silky, balanced and gently sweet.",
    ingredients: ["Double espresso", "Whole milk", "Caramel", "Cocoa cream"],
    tagline: "Pulled fresh, poured cold",
    note: "Small-batch espresso over crystal-clear ice, made when you order.",
    garnish: ["bean"],
  },
  matcha: {
    line1: "Garden Matcha",
    line2: "& Vanilla Oat",
    price: "₹340",
    desc: "Stone-ground green tea whisked smooth and poured over vanilla oat milk. Grassy, mellow and clean.",
    ingredients: ["Stone-ground matcha", "Oat milk", "Vanilla", "Matcha cream"],
    tagline: "Whisked green, poured slow",
    note: "We whisk each bowl by hand so the colour stays bright.",
    garnish: ["leaf"],
  },
  strawberry: {
    line1: "Strawberry Cloud",
    line2: "& Vanilla Milk",
    price: "₹360",
    desc: "Cooked-down strawberries under cold vanilla milk, finished with a soft pink cream. Bright and mellow.",
    ingredients: [
      "Strawberry compote",
      "Fresh slices",
      "Vanilla milk",
      "Berry cream",
    ],
    tagline: "Ripe fruit, soft finish",
    note: "Our compote is cooked in small pans, with the fruit left chunky.",
    garnish: ["strawberry"],
  },
  blueberry: {
    line1: "Blueberry Velvet",
    line2: "& Lavender Cream",
    price: "₹360",
    desc: "Dark blueberry compote beneath lavender milk and a whipped berry crown. Jammy with a floral lift.",
    ingredients: [
      "Blueberry compote",
      "Whole berries",
      "Lavender milk",
      "Berry cream",
    ],
    tagline: "Deep berry, quiet bloom",
    note: "A little lavender, steeped gently, so the fruit still leads.",
    garnish: ["blueberry"],
  },
};

const root = document.documentElement;
const hero = document.getElementById("hero");
const stage = document.getElementById("stage");
const radios = [...document.querySelectorAll(".picker button")];
const imgs = Object.fromEntries(
  [...document.querySelectorAll(".drinks img")].map((i) => [i.dataset.drink, i])
);
const texts = [...document.querySelectorAll("[data-t]")];
const swaps = [...document.querySelectorAll(".swap")];
const reduced = matchMedia("(prefers-reduced-motion: reduce)");
let active = "espresso",
  textTimer,
  frame;

/* ---------- floating ingredients ---------- */
const SPOTS = [
  // x, y, width, rotation, blur, drift time
  ["-1.5%", "13%", "clamp(60px,8vw,130px)", "-20deg", "4px", "7s"],
  ["37%", "22%", "clamp(34px,3.6vw,62px)", "35deg", "0px", "6s"],
  ["63%", "17%", "clamp(38px,4.2vw,74px)", "-48deg", "1px", "8s"],
  ["93%", "7%", "clamp(54px,6vw,104px)", "62deg", "5px", "9s"],
  ["13%", "87%", "clamp(56px,7vw,116px)", "18deg", "5px", "7.5s"],
];
for (const [key, d] of Object.entries(DRINKS)) {
  const layer = document.createElement("div");
  layer.dataset.for = key;
  layer.className = key === active ? "on" : "";
  layer.innerHTML = SPOTS.map(
    ([x, y, w, r, b, t]) =>
      `<span style="--x:${x};--y:${y};--w:${w};--r:${r};--b:${b};--d:${t}"><img src="assets/float-${d.garnish[0]}.webp" alt=""></span>`
  ).join("");
  document.getElementById("garnish").append(layer);
}

/* ---------- the travelling cups ----------
   Each drink is ONE element that moves between its selector slot and the centre,
   so there is never an image swap. */
const state = {}; // key -> {x, y, s, o}
const tweens = {}; // key -> running tween

function rectFor(key) {
  const h = hero.getBoundingClientRect();
  const sr = stage.getBoundingClientRect();
  if (key === active)
    return { x: sr.left - h.left, y: sr.top - h.top, s: 1, o: 1 };
  const btn = radios.find((b) => b.dataset.drink === key);
  const slot = btn.querySelector(".slot").getBoundingClientRect();
  // ignore the button's hover / selected lift while it is still animating
  const lift = new DOMMatrix(getComputedStyle(btn).transform).m42;
  const lifted = btn.getAttribute("aria-checked") === "true" ? -6 : 0;
  const s = Math.min(
    (slot.height * 1.04) / sr.height,
    (slot.width * 1.1) / sr.width
  );
  return {
    x: slot.left - h.left + (slot.width - sr.width * s) / 2,
    y: slot.top - lift + lifted - h.top + (slot.height - sr.height * s) / 2,
    s,
    o: 1,
  };
}

function paint(key) {
  const { x, y, s, o } = state[key];
  const img = imgs[key];
  img.style.transform = `translate3d(${x}px,${y}px,0) scale(${s})`;
  img.style.opacity = o;
}

function layout() {
  const sr = stage.getBoundingClientRect();
  for (const key in imgs) {
    imgs[key].style.width = sr.width + "px";
    imgs[key].style.height = sr.height + "px";
    delete tweens[key];
    state[key] = rectFor(key);
    imgs[key].style.zIndex = key === active ? 3 : 1;
    paint(key);
    imgs[key].classList.add("ready");
  }
}

const ease = (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
const easeIn = (t) => (t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2); // arrives softly
const lerp = (a, b, t) => a + (b - a) * t;
const clamp = (v) => Math.max(0, Math.min(1, v));

function tick(now) {
  for (const key in tweens) {
    const t = tweens[key];
    const p = clamp((now - t.start) / t.duration);
    const e = t.leaving ? ease(p) : easeIn(p);
    const to = rectFor(key);
    const arc = Math.sin(Math.PI * e) * t.arc;
    // The outgoing cup dims while it crosses the incoming one.
    const o = t.leaving
      ? p < 0.46
        ? lerp(t.from.o, 0, Math.pow(p / 0.46, 1.5))
        : clamp((p - 0.68) / 0.32)
      : lerp(t.from.o, 1, clamp(p * 3));
    state[key] = {
      x: lerp(t.from.x, to.x, e),
      y: lerp(t.from.y, to.y, e) + arc,
      s: lerp(t.from.s, to.s, e),
      o,
    };
    paint(key);
    if (p === 1) {
      delete tweens[key];
      imgs[key].style.zIndex = key === active ? 3 : 1;
    }
  }
  frame = Object.keys(tweens).length ? requestAnimationFrame(tick) : 0;
}

function move(key, leaving) {
  const fast = reduced.matches;
  tweens[key] = {
    from: { ...state[key] },
    start: performance.now() + (leaving || fast ? 0 : 60),
    duration: fast ? 1 : leaving ? 900 : 940,
    arc: leaving ? stage.offsetHeight * 0.09 : -stage.offsetHeight * 0.05,
    leaving,
  };
  imgs[key].style.zIndex = leaving ? 2 : 3;
}

/* ---------- switching ---------- */
function fillText() {
  const d = DRINKS[active];
  for (const el of texts) {
    const k = el.dataset.t;
    if (k === "ingredients")
      el.innerHTML = d[k].map((i) => `<li>${i}</li>`).join("");
    else el.textContent = d[k];
  }
}

function select(key) {
  if (key === active) return;
  const previous = active;
  active = key;
  root.dataset.theme = key;
  radios.forEach((b) => {
    const on = b.dataset.drink === key;
    b.setAttribute("aria-checked", on);
    b.tabIndex = on ? 0 : -1;
  });
  document
    .querySelectorAll("#garnish > div")
    .forEach((l) => l.classList.toggle("on", l.dataset.for === key));

  move(previous, true);
  move(key, false);
  if (!frame) frame = requestAnimationFrame(tick);

  clearTimeout(textTimer);
  swaps.forEach((el) => el.classList.add("out"));
  textTimer = setTimeout(
    () => {
      fillText();
      swaps.forEach((el) => {
        el.classList.add("pre");
        el.classList.remove("out");
      });
      void hero.offsetWidth;
      swaps.forEach((el) => el.classList.remove("pre"));
    },
    reduced.matches ? 0 : 340
  );
}

radios.forEach((b, i) => {
  b.addEventListener("click", () => select(b.dataset.drink));
  b.addEventListener("keydown", (e) => {
    const step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[
      e.key
    ];
    if (!step) return;
    e.preventDefault();
    const next = radios[(i + step + radios.length) % radios.length];
    next.focus();
    select(next.dataset.drink);
  });
});

/* ---------- navigation panel ---------- */
const panel = document.getElementById("panel");
const title = document.getElementById("panel-title");
const body = document.getElementById("panel-body");
const links = [...document.querySelectorAll(".nav nav a")];

const PANELS = {
  drinks: () => [
    "Our drinks",
    `<div class="list">${Object.entries(DRINKS)
      .map(
        ([k, d]) =>
          `<button type="button" data-pick="${k}">${d.line1}<span>${d.price}</span></button>`
      )
      .join("")}</div>`,
  ],
  story: () => [
    "Our story",
    `<p>Solenne began with one espresso machine and a freezer full of very clear ice. We still make every drink in small batches, one glass at a time.</p>
     <p>Fruit is cooked down in the morning, tea is whisked to order and coffee is pulled when you ask for it.</p>
     <p style="margin:0; font-size:0.82rem; color:#C49A45;">
       Bringing businesses to life online — by
       <a href="https://velcodex.com" target="_blank" rel="noopener noreferrer" class="credit-link">
         Velcodex
       </a>
     </p>`,
  ],
  visit: () => [
    "Visit us",
    "<p>12 Lantern Lane, Old Quarter</p><p>Every day, 8 am to 9 pm</p><p>Solenne is a fictional café, so this address is a placeholder.</p>",
  ],
  order: () => [
    `${DRINKS[active].line1}, ${DRINKS[active].price}`,
    "<p>Ask for it at the counter and we’ll make it while you wait.</p><p>This is a demo page, so no order has been placed.</p>",
  ],
};

function setCurrent(name) {
  links.forEach((a) =>
    a.dataset.nav === name
      ? a.setAttribute("aria-current", "page")
      : a.removeAttribute("aria-current")
  );
}
function openPanel(name) {
  const [t, html] = PANELS[name]();
  title.textContent = t;
  body.innerHTML = html;
  setCurrent(name === "order" ? "home" : name);
  if (!panel.open) panel.showModal();
}
document.querySelectorAll("[data-nav]").forEach((a) =>
  a.addEventListener("click", (e) => {
    e.preventDefault();
    a.dataset.nav === "home"
      ? scrollTo({ top: 0, behavior: "smooth" })
      : openPanel(a.dataset.nav);
  })
);
document
  .getElementById("order")
  .addEventListener("click", () => openPanel("order"));
panel.addEventListener("close", () => setCurrent("home"));
panel.addEventListener("click", (e) => {
  const pick = e.target.closest("[data-pick]");
  if (pick) {
    panel.close();
    scrollTo(0, 0);
    select(pick.dataset.pick);
  } else if (e.target === panel && e.offsetX < 0) panel.close();
});

/* ---------- start ---------- */
let queued;
const relayout = () => {
  cancelAnimationFrame(queued);
  queued = requestAnimationFrame(layout);
};
new ResizeObserver(relayout).observe(hero);
new ResizeObserver(relayout).observe(stage);
document.fonts.ready.then(relayout);
addEventListener("load", relayout);
