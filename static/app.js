const $ = id => document.getElementById(id);
const JOKES = ["Hiring your friends…", "Deleting the selfie arm…", "Finding your light…", "Bribing the photographer…", "Inventing a social life…", "Making it look accidental…"];

let photo, photoUrl, current, tab, busy = false, larpCount = 0, larps = [], paperAllowed = false;
const results = new Map();

const isLive = () => !paperAllowed || document.querySelector("[name=mode]:checked").value === "live";
const cacheKey = (larp, live = isLive()) => `${live ? "live" : "paper"}:${larp.id}`;
const twist = () => $("twist").value.trim();

const GA_ID = "G-VSJREZFVP3";
window.dataLayer = [];
function gtag() { dataLayer.push(arguments); }
gtag("js", new Date());
gtag("config", GA_ID);
if (location.protocol === "https:") {
  const script = document.createElement("script");
  script.async = true;
  script.src = `https://www.googletagmanager.com/gtag/js?id=${GA_ID}`;
  document.head.append(script);
}
const track = (name, params = {}) => gtag("event", name, { mode: isLive() ? "live" : "paper", ...params });
const larpInfo = larp => ({ larp_id: larp.id, larp_tab: larp.tab });

let errorTimer;
function fail(message) {
  clearTimeout(errorTimer);
  $("error").textContent = message;
  $("error").hidden = !message;
  if (message) errorTimer = setTimeout(() => fail(""), 6000);
}

function press(id) {
  for (const tile of $("strip").children) {
    tile.setAttribute("aria-pressed", tile.dataset.id === id);
  }
}

function setComparing(on) {
  $("mark").hidden = on;
  $("shown").src = on ? photoUrl : results.get(cacheKey(current)).url;
  $("shown").alt = on ? "Your photo" : `Your larp: ${current.name}`;
  $("compare").textContent = on ? "See larp" : "See original";
}

function showOriginal() {
  current = null;
  $("shown").src = photoUrl;
  $("shown").alt = "Your photo";
  $("actions").hidden = $("compare").hidden = $("mark").hidden = true;
  $("hint").hidden = false;
  press();
}

function showResult(larp) {
  current = larp;
  $("save").href = results.get(cacheKey(larp)).fileUrl;
  setComparing(false);
  $("actions").hidden = $("compare").hidden = false;
  $("hint").hidden = true;
  labelRedo();
  press(larp.id);
}

function labelRedo() {
  const made = current && results.get(cacheKey(current));
  const fresh = Boolean(made && twist() && twist() !== made.twist);
  $("redo").lastChild.textContent = fresh ? "New twist" : "Redo";
  $("redo").classList.toggle("fresh", fresh);
}

function release(made) {
  URL.revokeObjectURL(made.url);
  URL.revokeObjectURL(made.fileUrl);
}

async function withWatermark(blob) {
  const logo = $("mark");
  const [image] = await Promise.all([createImageBitmap(blob), logo.decode()]);
  const canvas = Object.assign(document.createElement("canvas"), { width: image.width, height: image.height });
  const ctx = canvas.getContext("2d");
  const side = Math.min(image.width, image.height);
  const width = side * 0.14, height = width * logo.naturalHeight / logo.naturalWidth, margin = side * 0.03;
  ctx.imageSmoothingQuality = "high";
  ctx.drawImage(image, 0, 0);
  ctx.globalAlpha = getComputedStyle(logo).opacity;
  ctx.drawImage(logo, image.width - width - margin, image.height - height - margin, width, height);
  const out = await new Promise(done => canvas.toBlob(done, "image/jpeg", 0.95));
  return new File([out], "larpcam.jpg", { type: "image/jpeg" });
}

async function shrink(file) {
  const image = await createImageBitmap(file);
  const scale = Math.min(1, 1024 / Math.max(image.width, image.height));
  const canvas = Object.assign(document.createElement("canvas"), { width: Math.round(image.width * scale), height: Math.round(image.height * scale) });
  const ctx = canvas.getContext("2d");
  ctx.imageSmoothingQuality = "high";
  ctx.drawImage(image, 0, 0, canvas.width, canvas.height);
  const blob = await new Promise(done => canvas.toBlob(done, "image/jpeg", 0.92));
  if (!blob) throw new Error("Could not encode photo");
  return blob;
}

async function setPhoto(file, source) {
  if (!file || busy || document.body.classList.contains("signed-out")) return;
  if (!/^image\/(jpeg|png|webp)$/.test(file.type)) return fail("That's not a JPG, PNG or WebP.");
  if (file.size > 20 * 1024 * 1024) return fail("That photo is over 20 MB. Try a smaller one.");
  let small;
  try {
    small = await shrink(file);
  } catch {
    return fail("Couldn't read that photo. Try a different one.");
  }
  if (busy) return;
  fail("");
  URL.revokeObjectURL(photoUrl);
  for (const made of results.values()) release(made);
  results.clear();
  photo = small;
  photoUrl = URL.createObjectURL(file);
  document.body.className = "studio";
  tab = undefined;
  showOriginal();
  renderPicker();
  track("photo_uploaded", { source });
}

function renderPicker() {
  const tabs = [...new Set(larps.map(larp => larp.tab).filter(Boolean))];
  tab ??= tabs[0];
  $("tabs").replaceChildren(...tabs.map((name, i) => {
    const button = document.createElement("button");
    button.className = `c${i + 1}`;
    button.textContent = name;
    button.setAttribute("aria-pressed", name === tab);
    button.onclick = () => {
      tab = name;
      renderPicker();
      $("tabs").children[i].focus();
      track("tab_opened", { larp_tab: tab });
    };
    return button;
  }));
  if (!$("strip").children.length) $("strip").replaceChildren(...larps.map(larp => {
    const tile = document.createElement("button");
    const slot = larps.filter(other => other.tab === larp.tab).indexOf(larp) + 1;
    tile.className = `tile ${larp.tab ? `c${slot}` : "surprise"}`;
    tile.dataset.id = larp.id;
    tile.dataset.tab = larp.tab;
    tile.innerHTML = `<img src="icons/${larp.id}.svg" alt=""><b>${larp.name}</b>`;
    tile.onclick = () => pick(larp);
    return tile;
  }));
  for (const tile of $("strip").children) tile.hidden = tile.dataset.tab && tile.dataset.tab !== tab;
  press(current?.id);
}

function pick(larp) {
  if (results.has(cacheKey(larp))) showResult(larp);
  else make(larp);
}

async function saysYes(dialog) {
  dialog.returnValue = "";
  dialog.showModal();
  await new Promise(done => dialog.addEventListener("close", done, { once: true }));
  return dialog.returnValue === "yes";
}

async function hasConsent() {
  if (localStorage.consent !== "yes" && await saysYes($("consent"))) localStorage.consent = "yes";
  return localStorage.consent === "yes";
}

function confirmDelete(question) {
  $("confirm-title").textContent = question;
  return saysYes($("confirm"));
}

function setBusy(on) {
  busy = on;
  document.body.classList.toggle("busy", on);
  $("loading").hidden = !on;
  $("change").hidden = on;
  for (const id of ["tabs", "strip", "compare", "twist", "mode", "history", "leave", "actions"]) $(id).inert = on;
}

async function showLeft() {
  const res = await fetch("/api/allowance").catch(() => null);
  $("left").hidden = !res?.ok;
  if (!res?.ok) return;
  const { left, perDay } = await res.json();
  const newDay = new Date(new Date().setUTCHours(24, 0, 0, 0)).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
  $("left").textContent = `${left} larp${left === 1 ? "" : "s"} left. ${perDay} more after ${newDay}.`;
}

async function make(larp) {
  if (busy || !await hasConsent()) return;
  fail("");
  const previous = current;
  const request = { twist: twist(), live: isLive() };
  const params = { ...larpInfo(larp), has_twist: Boolean(request.twist), larp_number: ++larpCount };
  const body = new FormData();
  body.append("photo", photo);
  body.append("larp_id", larp.id);
  body.append("twist", request.twist);
  body.append("live", request.live);
  body.append("consent", true);

  let joke = Math.floor(Math.random() * JOKES.length);
  const nextJoke = () => { $("joke").textContent = JOKES[joke++ % JOKES.length]; };
  nextJoke();
  const jokeTimer = setInterval(nextJoke, 3500);
  press(larp.id);
  setBusy(true);
  $("status").textContent = `Making your larp: ${larp.name}`;
  const started = performance.now();
  track("larp_started", params);

  try {
    const res = await fetch("/api/larp", { method: "POST", body });
    if (!res.ok) {
      const detail = (await res.json().catch(() => ({}))).detail;
      const blocked = res.status === 403 || res.status === 429;
      const fallback = blocked ? "Too many larps from your network. Give it 10 minutes." : "Something broke. Try again.";
      throw Object.assign(new Error(typeof detail === "string" ? detail : fallback), { status: res.status });
    }
    const blob = await res.blob();
    const key = cacheKey(larp, request.live);
    const file = await withWatermark(blob);
    if (results.has(key)) release(results.get(key));
    results.set(key, { twist: request.twist, url: URL.createObjectURL(blob), file, fileUrl: URL.createObjectURL(file) });
    remember(larp, request.twist, file);
    showResult(larp);
    $("status").textContent = "Your larp is ready";
    track("larp_generated", { ...params, seconds: Math.round((performance.now() - started) / 1000) });
  } catch (err) {
    if (previous) showResult(previous); else showOriginal();
    if (err.status === 401) showSignIn();
    fail(err.status ? err.message : "Lost connection. Try again.");
    track("larp_failed", { ...params, status: err.status || 0 });
  } finally {
    clearInterval(jokeTimer);
    setBusy(false);
    showLeft();
  }
}

$("file").onchange = e => { setPhoto(e.target.files[0], "picker"); e.target.value = ""; };
$("shown").onload = () => $("frame").style.setProperty("--ratio", $("shown").naturalWidth / $("shown").naturalHeight);
$("compare").onclick = () => setComparing($("compare").textContent === "See original");
for (const link of document.querySelectorAll("[data-privacy]")) link.onclick = () => { $("privacy").showModal(); track("privacy_opened"); };
$("change").onclick = () => $("file").click();
document.ondragover = e => { e.preventDefault(); document.body.classList.add("over"); };
document.ondragleave = e => { if (!e.relatedTarget) document.body.classList.remove("over"); };
document.ondrop = e => { e.preventDefault(); document.body.classList.remove("over"); setPhoto(e.dataTransfer.files[0], "drop"); };
$("twist").onkeydown = e => { if (e.key === "Enter") e.target.blur(); };
$("twist").oninput = labelRedo;
$("mode").onchange = () => { if (photo) showOriginal(); };
$("redo").onclick = () => { track("larp_redo", larpInfo(current)); make(current); };
$("save").onclick = () => track("larp_saved", larpInfo(current));

let sharing;
function openShare(file, info) {
  sharing = { file, info };
  $("soon").textContent = "";
  $("open-x").hidden = true;
  $("native").hidden = !navigator.canShare?.({ files: [file] });
  $("sheet").showModal();
  track("share_opened", info);
}
$("share").onclick = () => openShare(results.get(cacheKey(current)).file, larpInfo(current));
$("socials").onclick = e => {
  const button = e.target.closest("button");
  if (!button) return;
  const network = button.id === "to-x" ? "X" : button.textContent;
  track("share_network_clicked", { ...sharing.info, network });
  if (network === "X") return postToX();
  $("open-x").hidden = true;
  $("soon").textContent = `${network} sharing is coming soon. Download your larp and post it for now.`;
};

function caption() {
  const larp = larps.find(({ id }) => id === sharing.info.larp_id);
  return larp?.tab ? `${larp.name}. Allegedly.` : "This definitely happened. Allegedly.";
}

async function toPng(file) {
  const image = await createImageBitmap(file);
  const canvas = Object.assign(document.createElement("canvas"), { width: image.width, height: image.height });
  canvas.getContext("2d").drawImage(image, 0, 0);
  return new Promise(done => canvas.toBlob(done, "image/png"));
}

async function postToX() {
  if (matchMedia("(pointer: coarse)").matches && navigator.canShare?.({ files: [sharing.file] })) {
    return shareToApp({ text: `${caption()} ${location.origin}` }, "X");
  }
  $("open-x").href = `https://x.com/intent/tweet?${new URLSearchParams({ text: caption(), url: location.origin })}`;
  try {
    // Safari only allows this straight from the tap, so pass the promise instead of awaiting it first.
    await navigator.clipboard.write([new ClipboardItem({ "image/png": toPng(sharing.file) })]);
    $("soon").textContent = `Larp copied. Open X, then paste it into your post with ${/Mac/.test(navigator.platform) ? "⌘V" : "Ctrl+V"}.`;
  } catch {
    $("soon").textContent = "Couldn't copy your larp. Download it, then add it to your post.";
  }
  $("open-x").hidden = false;
  $("open-x").focus();
}
$("open-x").onclick = () => track("larp_shared", { ...sharing.info, network: "X" });

async function shareToApp(extra, network) {
  try {
    await navigator.share({ files: [sharing.file], ...extra });
    track("larp_shared", { ...sharing.info, network });
    $("sheet").close();
  } catch (err) {
    if (err.name !== "AbortError") $("soon").textContent = "Couldn't open sharing. Download it instead.";
  }
}
$("native").onclick = () => shareToApp({}, "app");

const db = new Promise((resolve, reject) => {
  const open = indexedDB.open("larpcam", 1);
  open.onupgradeneeded = () => open.result.createObjectStore("larps", { keyPath: "id" });
  open.onsuccess = () => resolve(open.result);
  open.onerror = () => reject(open.error);
});
db.catch(() => {});

async function store(mode, action) {
  const tx = (await db).transaction("larps", mode);
  const request = action(tx.objectStore("larps"));
  return new Promise((resolve, reject) => {
    tx.oncomplete = () => resolve(request.result);
    tx.onerror = tx.onabort = () => reject(tx.error);
  });
}

let saved = [], opened;
const showHistoryButton = () => { $("history").hidden = !saved.length; };

function remember(larp, twist, file) {
  const entry = { id: Date.now(), larp_id: larp.id, larp_tab: larp.tab, name: larp.name, twist, file };
  saved.unshift(entry);
  showHistoryButton();
  store("readwrite", larps => larps.add(entry)).catch(() => fail("Couldn't save this one to My larps. Download it to keep it."));
}

function forget(entries, action) {
  $("gallery-error").hidden = true;
  store("readwrite", action).then(() => {
    saved = saved.filter(entry => !entries.includes(entry));
    showHistoryButton();
    if (saved.length) showGrid(); else $("gallery").close();
  }).catch(() => { $("gallery-error").hidden = false; $("gallery").scrollTop = 0; });
}

let galleryUrls = [];
function galleryUrl(file) {
  const url = URL.createObjectURL(file);
  galleryUrls.push(url);
  return url;
}

function showGrid() {
  $("one-view").hidden = true;
  $("grid-view").hidden = false;
  galleryUrls.forEach(url => URL.revokeObjectURL(url));
  galleryUrls = [];
  $("grid").replaceChildren(...saved.map(entry => {
    const button = document.createElement("button");
    const img = document.createElement("img");
    img.src = galleryUrl(entry.file);
    img.alt = entry.name;
    button.append(img);
    button.onclick = () => showOne(entry);
    return button;
  }));
}

function showOne(entry) {
  opened = entry;
  $("one").src = $("one-save").href = galleryUrl(entry.file);
  $("one").alt = $("caption").textContent = entry.twist ? `${entry.name}, ${entry.twist}` : entry.name;
  $("grid-view").hidden = true;
  $("one-view").hidden = false;
  $("gallery").scrollTop = 0;
}

const openedInfo = () => ({ larp_id: opened.larp_id, larp_tab: opened.larp_tab });
$("history").onclick = () => { $("gallery-error").hidden = true; showGrid(); $("gallery").showModal(); track("history_opened", { larps: saved.length }); };
$("one-back").onclick = showGrid;
$("one-share").onclick = () => openShare(opened.file, openedInfo());
$("one-save").onclick = () => track("larp_saved", openedInfo());
$("one-delete").onclick = async () => {
  const entry = opened;
  if (await confirmDelete("Delete this larp?")) forget([entry], larps => larps.delete(entry.id));
};
$("clear").onclick = async () => {
  if (await confirmDelete("Delete all your larps?")) forget([...saved], larps => larps.clear());
};

store("readonly", larps => larps.getAll()).then(entries => {
  saved = [...saved, ...entries.reverse()];
  showHistoryButton();
}).catch(() => {});

function showSignIn() {
  document.body.className = "home signed-out";
}

for (const button of document.querySelectorAll("[data-signout]")) button.onclick = async () => {
  const res = await fetch("/auth/logout", { method: "POST" }).catch(() => null);
  if (!res?.ok) return fail("Couldn't sign you out. Try again.");
  track("logout");
  location.replace("/");
};

$("signin").querySelector("a").onclick = () => track("login_clicked");

const signin = new URLSearchParams(location.search).get("signin");
if (signin) {
  history.replaceState(null, "", "/");
  track(signin === "ok" ? "login" : "login_failed", { method: "Google" });
  if (signin !== "ok") fail("Sign-in didn't work. Give it another go.");
}

fetch("/api/config").then(async res => {
  if (res.status === 401) return showSignIn();
  if (!res.ok) throw new Error(res.status);
  const config = await res.json();
  document.body.classList.remove("checking");
  larps = config.larps;
  paperAllowed = config.paperAllowed;
  $("mode").hidden = !paperAllowed;
  if (photo) renderPicker();
  showLeft();
}).catch(() => fail("Couldn't load LARP Cam. Refresh the page."));
