const cardsContainer = document.getElementById("cards");
const promptInput = document.getElementById("prompt");
const sendButton = document.getElementById("send");
const toggleWebAccess = document.getElementById("web-access");
const modelCount = document.getElementById("model-count");

async function fetchModels() {
  try {
    const res = await fetch("/api/models");
    const models = await res.json();
    modelCount.textContent = `${models.length} моделей активны`;
    return models;
  } catch (err) {
    modelCount.textContent = "Нет подключения";
    return [];
  }
}

function buildCard(model) {
  const card = document.createElement("article");
  card.className = "card";
  card.innerHTML = `
    <div class="card-header">
      <span>${model}</span>
      <span class="pulse" aria-label="typing"></span>
    </div>
    <pre>Думает...</pre>
  `;
  return card;
}

async function sendPrompt() {
  const prompt = promptInput.value.trim();
  if (!prompt) return;

  const models = await fetchModels();
  cardsContainer.innerHTML = "";
  models.forEach((m) => cardsContainer.appendChild(buildCard(m)));

  const payload = {
    prompt,
    web_access: toggleWebAccess.checked,
  };

  sendButton.disabled = true;
  sendButton.textContent = "Отправка...";

  try {
    const response = await fetch("/api/query", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });

    if (!response.ok) {
      throw new Error("Ошибка сервера");
    }

    const data = await response.json();
    data.responses.forEach((resp, idx) => {
      const card = cardsContainer.children[idx];
      if (!card) return;
      card.querySelector(".pulse").style.background = "#22d3ee";
      card.querySelector("pre").textContent = `${resp.content}\n\nlatency: ${resp.latency_ms}ms`;
    });
  } catch (err) {
    cardsContainer.innerHTML =
      `<div class="card"><div class="card-header"><span>Ошибка</span></div><pre>${err.message}</pre></div>`;
  } finally {
    sendButton.disabled = false;
    sendButton.textContent = "Отправить";
  }
}

sendButton.addEventListener("click", sendPrompt);
promptInput.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && (event.metaKey || event.ctrlKey)) {
    event.preventDefault();
    sendPrompt();
  }
});

fetchModels();
