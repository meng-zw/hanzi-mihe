# 汉字谜盒 完整可玩游戏 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把「汉字谜盒」从只有 UI 外壳的半成品做成完整可玩的 AI 字谜游戏(前端 + 后端 + 本地 Ollama 打通,会话持久化)。

**Architecture:** 单个 FastAPI 应用同时托管静态前端、提供 `/api/*` JSON 接口、并用 httpx 调用本地 Ollama。会话以「每个会话一个 JSON 文件」存于 `data/`。游戏为纯对话式:每轮把「系统提示 + 完整历史」发给 AI,出题/提示/判断全由 AI 完成,服务端不做拦截。

**Tech Stack:** Python 3、FastAPI、uvicorn、httpx、pytest + pytest-asyncio;前端为原生 JavaScript。

## Global Constraints

- 本地模型:Ollama,`http://localhost:11434`,默认模型 `qwen3.5:9b`(模型名以常量形式定义,便于修改)。
- Ollama 调用接口:`POST /api/chat`,body `{model, messages, stream: false}`,回复取 `resp.json()["message"]["content"]`。
- 持久化:JSON 文件,每会话一个 `data/{id}.json`;写入用「临时文件 + `os.replace` 原子替换」。
- 纯对话式:服务端不存谜底、不做字符匹配。
- Ollama 出错时不抛 500,返回友好兜底文案作为 AI 回复。
- 现有 `index.html` / `style.css` 不改结构与样式;前端复用其中 id/class:`#records`、`#newGame`、`#messages`、`#answer`、`#send`、`#sessionName`、`.row`(`.user`)、`.bubble`、`.record`(`.active`)、`.delete`、`.bot-icon`、`.user-icon`。
- `character.py` 弃用,新代码写在 `main.py`。

---

### Task 1: 项目脚手架 + JSON 存储模块

**Files:**
- Create: `requirements.txt`
- Create: `pytest.ini`
- Create: `storage.py`
- Create: `test_storage.py`
- Create: `.gitignore`

**Interfaces:**
- Consumes: 无(首个任务)
- Produces: `class Storage(base_dir)`,方法:
  - `create_session() -> dict`  返回 `{"id": str, "name": str, "created_at": str, "messages": []}`
  - `get_session(session_id: str) -> dict | None`
  - `list_sessions() -> list[dict]`  每项 `{"id", "name", "created_at"}`,按 `created_at` 倒序
  - `append_message(session_id: str, role: str, content: str) -> dict`  返回更新后的会话
  - `delete_session(session_id: str) -> bool`

- [ ] **Step 1: 初始化 git 并创建依赖与配置文件**

`git init`

`requirements.txt`:
```
fastapi
uvicorn
httpx
pytest
pytest-asyncio
```

`pytest.ini`:
```ini
[pytest]
asyncio_mode = auto
```

`.gitignore`:
```
__pycache__/
*.pyc
data/
.venv/
```

安装依赖:
```bash
pip install -r requirements.txt
```

- [ ] **Step 2: 写失败的存储测试**

`test_storage.py`:
```python
from storage import Storage


def test_create_and_get_session(tmp_path):
    storage = Storage(tmp_path)
    session = storage.create_session()
    assert session["id"]
    assert session["messages"] == []
    fetched = storage.get_session(session["id"])
    assert fetched["id"] == session["id"]


def test_append_message(tmp_path):
    storage = Storage(tmp_path)
    session = storage.create_session()
    storage.append_message(session["id"], "user", "你好")
    fetched = storage.get_session(session["id"])
    assert fetched["messages"] == [{"role": "user", "content": "你好"}]


def test_list_sessions(tmp_path):
    storage = Storage(tmp_path)
    a = storage.create_session()
    b = storage.create_session()
    listed = storage.list_sessions()
    ids = {s["id"] for s in listed}
    assert ids == {a["id"], b["id"]}
    assert all("messages" not in s for s in listed)


def test_delete_session(tmp_path):
    storage = Storage(tmp_path)
    session = storage.create_session()
    assert storage.delete_session(session["id"]) is True
    assert storage.get_session(session["id"]) is None
    assert storage.delete_session("nope") is False
```

- [ ] **Step 3: 运行测试,确认失败**

Run: `pytest test_storage.py -v`
Expected: FAIL(`ModuleNotFoundError: No module named 'storage'`)

- [ ] **Step 4: 实现 storage.py**

`storage.py`:
```python
import json
import os
import uuid
from datetime import datetime
from pathlib import Path


class Storage:
    def __init__(self, base_dir):
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _path(self, session_id):
        return self.base_dir / f"{session_id}.json"

    def _write(self, data):
        path = self._path(data["id"])
        tmp = self.base_dir / (data["id"] + ".json.tmp")
        tmp.write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        os.replace(tmp, path)

    def create_session(self):
        now = datetime.now()
        data = {
            "id": uuid.uuid4().hex,
            "name": now.strftime("%Y-%m-%d_%H-%M-%S"),
            "created_at": now.isoformat(),
            "messages": [],
        }
        self._write(data)
        return data

    def get_session(self, session_id):
        path = self._path(session_id)
        if not path.exists():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    def list_sessions(self):
        result = []
        for path in self.base_dir.glob("*.json"):
            data = json.loads(path.read_text(encoding="utf-8"))
            result.append(
                {
                    "id": data["id"],
                    "name": data["name"],
                    "created_at": data["created_at"],
                }
            )
        result.sort(key=lambda s: s["created_at"], reverse=True)
        return result

    def append_message(self, session_id, role, content):
        data = self.get_session(session_id)
        if data is None:
            raise KeyError(session_id)
        data["messages"].append({"role": role, "content": content})
        self._write(data)
        return data

    def delete_session(self, session_id):
        path = self._path(session_id)
        if path.exists():
            path.unlink()
            return True
        return False
```

- [ ] **Step 5: 运行测试,确认通过**

Run: `pytest test_storage.py -v`
Expected: PASS(4 passed)

- [ ] **Step 6: 提交**

```bash
git add requirements.txt pytest.ini .gitignore storage.py test_storage.py
git commit -m "feat: add JSON file storage for sessions"
```

---

### Task 2: Ollama 客户端(含出错兜底)

**Files:**
- Create: `ollama_client.py`
- Create: `test_ollama_client.py`

**Interfaces:**
- Consumes: 无
- Produces:
  - 常量 `OLLAMA_BASE_URL = "http://localhost:11434"`、`DEFAULT_MODEL = "qwen3.5:9b"`、`FALLBACK_MESSAGE`
  - `async def generate_reply(client: httpx.AsyncClient, messages: list[dict], model: str = DEFAULT_MODEL) -> str`
    出错时返回 `FALLBACK_MESSAGE`,不抛异常。

- [ ] **Step 1: 写失败的客户端测试**

`test_ollama_client.py`:
```python
import httpx

from ollama_client import generate_reply, FALLBACK_MESSAGE


async def test_generate_reply_success():
    def handler(request):
        return httpx.Response(200, json={"message": {"content": "谜面:一口咬掉牛尾巴"}})

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        reply = await generate_reply(client, [{"role": "user", "content": "hi"}])
    assert reply == "谜面:一口咬掉牛尾巴"


async def test_generate_reply_fallback_on_http_error():
    def handler(request):
        return httpx.Response(500)

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        reply = await generate_reply(client, [{"role": "user", "content": "hi"}])
    assert reply == FALLBACK_MESSAGE
```

- [ ] **Step 2: 运行测试,确认失败**

Run: `pytest test_ollama_client.py -v`
Expected: FAIL(`ModuleNotFoundError: No module named 'ollama_client'`)

- [ ] **Step 3: 实现 ollama_client.py**

`ollama_client.py`:
```python
import httpx

OLLAMA_BASE_URL = "http://localhost:11434"
DEFAULT_MODEL = "qwen3.5:9b"
FALLBACK_MESSAGE = "AI 暂时联系不上,请确认 Ollama 正在运行后再试~"


async def generate_reply(client, messages, model=DEFAULT_MODEL):
    try:
        resp = await client.post(
            "/api/chat",
            json={"model": model, "messages": messages, "stream": False},
            timeout=120,
        )
        resp.raise_for_status()
        return resp.json()["message"]["content"]
    except (httpx.HTTPError, KeyError, ValueError):
        return FALLBACK_MESSAGE
```

- [ ] **Step 4: 运行测试,确认通过**

Run: `pytest test_ollama_client.py -v`
Expected: PASS(2 passed)

- [ ] **Step 5: 提交**

```bash
git add ollama_client.py test_ollama_client.py
git commit -m "feat: add Ollama chat client with error fallback"
```

---

### Task 3: 系统提示词 + FastAPI 接口 + 静态托管

**Files:**
- Create: `prompts.py`
- Create: `main.py`
- Create: `test_main.py`

**Interfaces:**
- Consumes:
  - `storage.Storage`(Task 1)
  - `ollama_client.generate_reply`、`OLLAMA_BASE_URL`(Task 2)
- Produces: FastAPI 应用 `app`,接口:
  - `POST /api/sessions` → 创建会话并生成开场谜面,返回完整会话 `{id, name, created_at, messages}`
  - `GET /api/sessions` → `[{id, name, created_at}]`
  - `GET /api/sessions/{id}` → 完整会话;不存在返回 404
  - `POST /api/sessions/{id}/messages`(body `{content}`)→ 返回 `{reply}`;会话不存在返回 404
  - `DELETE /api/sessions/{id}` → `{ok: true}`;不存在返回 404
  - 依赖 `get_storage()` / `get_ollama()` 从 `app.state` 读取,便于测试注入。

- [ ] **Step 1: 创建 prompts.py**

`prompts.py`:
```python
SYSTEM_PROMPT = """你是「汉字谜盒」的字谜出题官,风格活泼亲切。规则:
1. 每次只出一道经典汉字字谜(谜底是单个汉字),给出谜面,等用户猜。
2. 用户答对:热情夸赞,简短说明为什么对,然后问是否要下一题。
3. 用户答错:给一条循序渐进的线索,绝不直接说出谜底。
4. 用户说"不知道/放弃/看答案":揭晓谜底并解释,再问要不要下一题。
5. 用户说"新题目/换一个/下一题":立刻出一道全新的、和之前不重复的字谜。
6. 回复简洁,多用中文,不要长篇大论,适当用 emoji 活跃气氛。"""

KICKOFF_PROMPT = "开始游戏,请出第一道字谜。"
```

- [ ] **Step 2: 写失败的接口测试**

`test_main.py`:
```python
import httpx
from fastapi.testclient import TestClient

import main
from storage import Storage


def make_client(tmp_path, reply="AI回复"):
    def handler(request):
        return httpx.Response(200, json={"message": {"content": reply}})

    transport = httpx.MockTransport(handler)
    main.app.state.storage = Storage(tmp_path)
    main.app.state.ollama = httpx.AsyncClient(transport=transport, base_url="http://test")
    return TestClient(main.app)


def test_create_session_generates_opening(tmp_path):
    client = make_client(tmp_path, reply="谜面:一口咬掉牛尾巴,打一字")
    resp = client.post("/api/sessions")
    assert resp.status_code == 200
    data = resp.json()
    assert data["messages"][0]["role"] == "assistant"
    assert "谜面" in data["messages"][0]["content"]


def test_list_and_get_session(tmp_path):
    client = make_client(tmp_path)
    created = client.post("/api/sessions").json()
    listed = client.get("/api/sessions").json()
    assert any(s["id"] == created["id"] for s in listed)
    detail = client.get(f"/api/sessions/{created['id']}").json()
    assert detail["id"] == created["id"]


def test_get_missing_session_404(tmp_path):
    client = make_client(tmp_path)
    assert client.get("/api/sessions/nope").status_code == 404


def test_post_message_flow(tmp_path):
    client = make_client(tmp_path, reply="提示:牛没有尾巴哦")
    session = client.post("/api/sessions").json()
    resp = client.post(f"/api/sessions/{session['id']}/messages", json={"content": "午"})
    assert resp.status_code == 200
    assert resp.json()["reply"] == "提示:牛没有尾巴哦"
    detail = client.get(f"/api/sessions/{session['id']}").json()
    roles = [m["role"] for m in detail["messages"]]
    assert roles == ["assistant", "user", "assistant"]


def test_delete_session(tmp_path):
    client = make_client(tmp_path)
    session = client.post("/api/sessions").json()
    assert client.delete(f"/api/sessions/{session['id']}").status_code == 200
    assert client.get(f"/api/sessions/{session['id']}").status_code == 404


def test_ollama_error_returns_fallback(tmp_path):
    def handler(request):
        return httpx.Response(500)

    transport = httpx.MockTransport(handler)
    main.app.state.storage = Storage(tmp_path)
    main.app.state.ollama = httpx.AsyncClient(transport=transport, base_url="http://test")
    client = TestClient(main.app)
    session = client.post("/api/sessions").json()
    assert "Ollama" in session["messages"][0]["content"]


def test_serves_index(tmp_path):
    client = make_client(tmp_path)
    resp = client.get("/")
    assert resp.status_code == 200
    assert "汉字谜盒" in resp.text
```

- [ ] **Step 3: 运行测试,确认失败**

Run: `pytest test_main.py -v`
Expected: FAIL(`ModuleNotFoundError: No module named 'main'`)

- [ ] **Step 4: 实现 main.py**

说明:测试用非上下文管理器方式创建 `TestClient`,不会触发 `startup` 事件,因此测试里手动设置 `app.state.storage/ollama`;正常 `uvicorn` 启动时才会跑 `startup` 创建真实实例。API 路由必须在 `app.mount("/", ...)` 之前注册,否则会被静态挂载吞掉。

`main.py`:
```python
import httpx
from fastapi import Depends, FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from ollama_client import OLLAMA_BASE_URL, generate_reply
from prompts import KICKOFF_PROMPT, SYSTEM_PROMPT
from storage import Storage

app = FastAPI()


def get_storage() -> Storage:
    return app.state.storage


def get_ollama() -> httpx.AsyncClient:
    return app.state.ollama


@app.on_event("startup")
async def _startup():
    if not hasattr(app.state, "storage"):
        app.state.storage = Storage("data")
    if not hasattr(app.state, "ollama"):
        app.state.ollama = httpx.AsyncClient(base_url=OLLAMA_BASE_URL)


@app.on_event("shutdown")
async def _shutdown():
    if hasattr(app.state, "ollama"):
        await app.state.ollama.aclose()


class MessageIn(BaseModel):
    content: str


def _history_for_ai(session):
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages += [{"role": m["role"], "content": m["content"]} for m in session["messages"]]
    return messages


@app.post("/api/sessions")
async def create_session(
    storage: Storage = Depends(get_storage),
    ollama: httpx.AsyncClient = Depends(get_ollama),
):
    session = storage.create_session()
    reply = await generate_reply(
        ollama,
        [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": KICKOFF_PROMPT},
        ],
    )
    storage.append_message(session["id"], "assistant", reply)
    return storage.get_session(session["id"])


@app.get("/api/sessions")
async def list_sessions(storage: Storage = Depends(get_storage)):
    return storage.list_sessions()


@app.get("/api/sessions/{session_id}")
async def get_session(session_id: str, storage: Storage = Depends(get_storage)):
    session = storage.get_session(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="session not found")
    return session


@app.post("/api/sessions/{session_id}/messages")
async def post_message(
    session_id: str,
    body: MessageIn,
    storage: Storage = Depends(get_storage),
    ollama: httpx.AsyncClient = Depends(get_ollama),
):
    session = storage.get_session(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="session not found")
    storage.append_message(session_id, "user", body.content)
    session = storage.get_session(session_id)
    reply = await generate_reply(ollama, _history_for_ai(session))
    storage.append_message(session_id, "assistant", reply)
    return {"reply": reply}


@app.delete("/api/sessions/{session_id}")
async def delete_session(session_id: str, storage: Storage = Depends(get_storage)):
    if not storage.delete_session(session_id):
        raise HTTPException(status_code=404, detail="session not found")
    return {"ok": True}


app.mount("/", StaticFiles(directory=".", html=True), name="static")
```

- [ ] **Step 5: 运行测试,确认通过**

Run: `pytest test_main.py -v`
Expected: PASS(7 passed)

- [ ] **Step 6: 运行全部测试**

Run: `pytest -v`
Expected: PASS(全部通过)

- [ ] **Step 7: 提交**

```bash
git add prompts.py main.py test_main.py
git commit -m "feat: add FastAPI game API with static hosting"
```

---

### Task 4: 前端逻辑 script.js

**Files:**
- Modify: `script.js`(当前内容为损坏占位,整体覆盖)

**Interfaces:**
- Consumes: Task 3 的 `/api/*` 接口
- Produces: 完整可交互的前端(无自动化测试,浏览器手动验证)

- [ ] **Step 1: 覆盖 script.js**

`script.js`:
```javascript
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
  if (e.key === "Enter") send();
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
```

- [ ] **Step 2: 提交**

```bash
git add script.js
git commit -m "feat: implement frontend game logic"
```

---

### Task 5: 端到端手动验证

**Files:** 无(仅运行与验证)

**Interfaces:**
- Consumes: 全部前序任务
- Produces: 一个跑通的游戏

- [ ] **Step 1: 确认 Ollama 与模型就绪**

```bash
ollama list          # 确认 qwen3.5:9b 在列;若无则 ollama pull qwen3.5:9b
```
若模型名不同,修改 `ollama_client.py` 的 `DEFAULT_MODEL`。

- [ ] **Step 2: 启动服务**

```bash
uvicorn main:app --reload
```
浏览器打开 `http://localhost:8000`。

- [ ] **Step 3: 手动跑通完整链路**

依次验证:
1. 首次打开:无历史时侧边栏为空,聊天区为空。
2. 点「🖊️ 新建游戏」:出现 AI 开场谜面气泡,侧边栏新增一条记录并高亮。
3. 输入错误答案回车:出现「正在思考…」占位,随后替换为 AI 的线索(不直接给答案)。
4. 输入正确答案:AI 夸赞并询问是否下一题。
5. 输入「换一个」:AI 出新题。
6. 再「新建游戏」→ 侧边栏两条记录,点击旧记录可切换并正确回显历史。
7. 点记录上的「×」删除:记录消失;删当前会话时聊天区清空。
8. 刷新页面:自动打开最近会话并回显历史(验证 JSON 持久化)。
9. (可选)停掉 Ollama 再发消息:应显示兜底文案而非报错崩溃。

- [ ] **Step 4: 记录验证结果**

在此如实记录哪些步骤通过、哪些异常。LLM 真实输出的质量(谜题是否合理、判断是否准确)以人工观察为准,不做自动断言。

---

## Self-Review

**Spec coverage:**
- 托管前端 → Task 3(StaticFiles 挂载)+ Task 4(script.js);`test_serves_index` 覆盖。
- JSON API 五个接口 → Task 3,`test_main.py` 覆盖创建/列表/详情/发消息/删除 + 404 + 兜底。
- 调用 Ollama(`/api/chat`,stream=false)→ Task 2,`test_ollama_client.py` 覆盖成功与出错。
- JSON 文件持久化(每会话一文件、原子写、列表倒序、级联删)→ Task 1,`test_storage.py` 覆盖。
- 开场主动出题 → Task 3 `create_session`;`test_create_session_generates_opening` 覆盖。
- 错误兜底不抛 500 → Task 2 `FALLBACK_MESSAGE` + `test_ollama_error_returns_fallback`。
- 系统提示词规则 → Task 3 `prompts.py`(纯对话式,无程序拦截,符合规格)。
- 前端交互(新建/发送/切换/删除/顶部会话名)→ Task 4 + Task 5 手动验证。
- `character.py` 弃用、新代码入 `main.py` → Task 3。

**Placeholder scan:** 无 TBD/TODO;所有代码步骤含完整代码。

**Type consistency:** `Storage` 方法名(`create_session`/`get_session`/`list_sessions`/`append_message`/`delete_session`)在 Task 1 定义,Task 3 一致调用;`generate_reply(client, messages, model=...)` 签名在 Task 2 定义,Task 3 按 `generate_reply(ollama, messages)` 调用一致;前端 fetch 路径与 Task 3 路由一致;消息对象结构 `{role, content}` 前后端一致。
