// Halaman chat: mengirim pertanyaan ke /api/ask, lalu menampilkan jawaban dan sumbernya.
// Semua teks dipasang lewat textContent, jadi isi jawaban tidak pernah dijalankan sebagai HTML.

const MODE_NAMES = { rag: "RAG", agen: "Agen" };

const form = document.querySelector("#ask-form");
const input = document.querySelector("#question");
const sendButton = form.querySelector("button[type=submit]");
const messages = document.querySelector("#messages");

form.addEventListener("submit", (event) => {
  event.preventDefault();
  const question = input.value.trim();
  if (!question || sendButton.disabled) return;
  input.value = "";
  ask(question, new FormData(form).get("mode"));
});

input.addEventListener("keydown", (event) => {
  if (event.key !== "Enter" || event.shiftKey || event.isComposing) return;
  event.preventDefault();
  form.requestSubmit();
});

for (const button of document.querySelectorAll(".examples button")) {
  button.addEventListener("click", () => {
    input.value = button.textContent;
    form.requestSubmit();
  });
}

// Di layar sempit, daftar dokumen ditutup dulu supaya tidak menutupi percakapan.
if (window.matchMedia("(max-width: 900px)").matches) document.querySelector("#documents").open = false;

async function ask(question, mode) {
  sendButton.disabled = true;
  show(message("user", element("p", question)));
  const waiting = show(message("assistant waiting", element("p", "Mencari di dokumen")));
  try {
    waiting.replaceWith(renderReply(await requestAnswer(question, mode), mode));
  } catch (error) {
    waiting.replaceWith(message("assistant failed", element("p", error.message)));
  } finally {
    sendButton.disabled = false;
    messages.lastElementChild.scrollIntoView({ block: "nearest" });
    input.focus();
  }
}

async function requestAnswer(question, mode) {
  const response = await fetch("/api/ask", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ pertanyaan: question, mode }),
  }).catch(() => {
    throw new Error("Server tidak bisa dihubungi. Pastikan aplikasinya masih berjalan.");
  });
  if (response.ok) return response.json();
  if (response.status === 422) throw new Error("Pertanyaannya terlalu pendek atau terlalu panjang.");
  const body = await response.json().catch(() => ({}));
  throw new Error(body.detail ?? "Terjadi kesalahan di server. Coba lagi.");
}

function renderReply(reply, mode) {
  const parts = [element("p", reply.jawaban, "text")];
  if (reply.ditolak) parts.unshift(element("p", "Tidak dijawab", "label"));
  if (reply.perhitungan.length) parts.push(element("p", `Dihitung: ${reply.perhitungan.map(readable).join("; ")}`, "calculation"));
  if (reply.sumber.length) parts.push(element("p", "Sumber", "label"), sourceList(reply.sumber));
  else if (!reply.ditolak) parts.push(element("p", "Jawaban ini tidak menyebut sumbernya. Periksa dulu di dokumennya.", "warning"));
  const details = [MODE_NAMES[mode], `${reply.detik.toLocaleString("id-ID")} detik`];
  if (reply.langkah.length) details.push(reply.langkah.join(" → "));
  parts.push(element("p", details.join(" · "), "meta"));
  return message(reply.ditolak ? "assistant refused" : "assistant", ...parts);
}

function sourceList(sources) {
  const list = element("ol", "", "sources");
  for (const source of sources) {
    const link = element("a", `${source.judul}, halaman ${source.halaman}`);
    link.href = source.url;
    link.target = "_blank";
    link.rel = "noopener";
    const item = element("li", "");
    item.append(link);
    list.append(item);
  }
  return list;
}

// "1.5% * 500000000 = 7500000" ditampilkan sebagai "1,5% × 500.000.000 = 7.500.000".
function readable(calculation) {
  const formatted = calculation.replace(/\d+(\.\d+)?/g, (number) =>
    Number(number).toLocaleString("id-ID", { maximumFractionDigits: 6 }));
  return formatted.replaceAll("*", "×");
}

function message(kind, ...parts) {
  const item = element("li", "", `message ${kind}`);
  item.append(...parts);
  return item;
}

function show(item) {
  messages.append(item);
  item.scrollIntoView({ block: "nearest" });
  return item;
}

function element(tag, text, className = "") {
  const node = document.createElement(tag);
  node.textContent = text;
  node.className = className;
  return node;
}
