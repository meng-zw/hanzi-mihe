const recordsEl = document.getElementById("records");
const messagesEl = document.getElementById("messages");
const sessionNameEl = document.getElementById("sessionName");
const answerEl = document.getElementById("answer");
const sendBtn = document.getElementById("send");
const newGameBtn = document.getElementById("newGame");

let currentSessionId = null;

async function api(path, options) {
  const resp = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!resp.ok) throw new Error("请求失败: " + resp.status);
  return resp.json();
}

function addBubble(role, content) {
  const row = document.createElement("div");
  row.className = "row " + (role === "user" ? "user" : "bot");
  const icon = document.createElement("div");
  icon.className = role === "user" ? "user-icon" : "bot-icon";
  icon.textContent = role === "user" ? "🧑" : "🪄";
  const bubble = document.createElement("div");
  bubble.className = "bubble";
  bubble.textContent = content;
  if (role === "user") {
    row.appendChild(bubble);
    row.appendChild(icon);
  } else {
    row.appendChild(icon);
    row.appendChild(bubble);
  }
  messagesEl.appendChild(row);
  messagesEl.scrollTop = messagesEl.scrollHeight;
  return bubble;
}

function renderMessages(messages) {
  messagesEl.innerHTML = "";
  for (const m of messages) addBubble(m.role, m.content);
}

async function loadSessions() {
  const sessions = await api("/api/sessions");
  recordsEl.innerHTML = "";
  for (const s of sessions) {
    const rec = document.createElement("div");
    rec.className = "record" + (s.id === currentSessionId ? " active" : "");
    const label = document.createElement("span");
    label.textContent = s.name;
    label.onclick = () => openSession(s.id);
    const del = document.createElement("span");
    del.className = "delete";
    del.textContent = "×";
    del.onclick = (e) => {
      e.stopPropagation();
      deleteSession(s.id);
    };
    rec.appendChild(label);
    rec.appendChild(del);
    recordsEl.appendChild(rec);
  }
}

async function openSession(id) {
  const session = await api("/api/sessions/" + id);
  currentSessionId = id;
  sessionNameEl.textContent = "会话名称: " + session.name;
  renderMessages(session.messages);
  await loadSessions();
}

async function newGame() {
  const session = await api("/api/sessions", { method: "POST" });
  currentSessionId = session.id;
  sessionNameEl.textContent = "会话名称: " + session.name;
  renderMessages(session.messages);
  await loadSessions();
}

async function deleteSession(id) {
  await api("/api/sessions/" + id, { method: "DELETE" });
  if (id === currentSessionId) {
    currentSessionId = null;
    messagesEl.innerHTML = "";
    sessionNameEl.textContent = "会话名称: —";
  }
  await loadSessions();
}

async function send() {
  const text = answerEl.value.trim();
  if (!text) return;
  if (!currentSessionId) await newGame();
  answerEl.value = "";
  addBubble("user", text);
  const thinking = addBubble("assistant", "正在思考…");
  try {
    const data = await api("/api/sessions/" + currentSessionId + "/messages", {
      method: "POST",
      body: JSON.stringify({ content: text }),
    });
    thinking.textContent = data.reply;
  } catch (e) {
    thinking.textContent = "出错了:" + e.message;
  }
  messagesEl.scrollTop = messagesEl.scrollHeight;
}

sendBtn.onclick = send;
answerEl.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.isComposing && e.keyCode !== 229) send();
});
newGameBtn.onclick = newGame;

async function init() {
  const sessions = await api("/api/sessions");
  if (sessions.length > 0) {
    await openSession(sessions[0].id);
  } else {
    await loadSessions();
  }
}

init();
