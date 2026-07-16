# 汉字谜盒 — 完整可玩游戏 设计文档

日期: 2026-07-16

## 目标

把现有「汉字谜盒」从只有 UI 外壳的半成品,完善成一个**完整可玩**的 AI 字谜游戏:
用户与本地大模型对话,AI 出汉字字谜、给提示、判对错、揭晓答案,会话记录持久保存。

## 现状

- `index.html` + `style.css`：完整的暗色三栏 UI(左侧游戏记录、中间聊天、右侧简介),已完成,无需改样式。
- `script.js`：空/损坏,需要完全重写。
- `character.py`：FastAPI 骨架,`/create` `/list` `/detail` 均为 `pass`;其中 `Character` 模型是无关的 roleplay 角色模型,与字谜游戏不匹配。

## 关键决策(已与用户确认)

- **完善程度**：完整可玩(前端 + 后端 + AI 全打通)。
- **AI 后端**：本地 Ollama,`http://localhost:11434`,模型 `qwen3.5:9b`(模型名做成可配置,默认此值)。
- **游戏引擎**：**纯对话式**。每轮把「系统提示 + 完整历史」发给 AI,出题/提示/判断全部由 AI 自由完成。**不做程序层拦截**(不在服务端存答案、不做字符匹配)。
- **持久化**：本地 JSON 文件,每个会话一个文件,存放于 `data/` 目录。
- **文件调整**：`character.py` 重命名为 `main.py` 并重写,删除 `Character` 模型。

## 架构

单个 FastAPI 应用承担三职:

1. **托管前端**：提供 `index.html` / `style.css` / `script.js` 静态文件。
2. **JSON API**：`/api/*` 下的会话与消息接口。
3. **调用 Ollama**：用 `httpx` POST `http://localhost:11434/api/chat`,body `{model, messages, stream:false}`,`messages` = 系统提示 + 整段历史,取回 `message.content`。

依赖:`fastapi`、`uvicorn`、`httpx`;测试加 `pytest`。新增 `requirements.txt`。

## 数据模型(JSON 文件)

**每个会话一个文件**:`data/{session_id}.json`,内容:

```json
{
  "id": "uuid4",
  "name": "2026-07-16_14-30-05",
  "created_at": "ISO8601",
  "messages": [
    { "role": "assistant", "content": "..." },
    { "role": "user", "content": "..." }
  ]
}
```

- **列表**:扫描 `data/` 目录下的 `*.json`,读出 `id/name/created_at`,按 `created_at` 倒序。
- **发消息**:读单个会话文件 → 追加消息 → 整体写回该文件(单文件重写,量小)。
- **删除**:删除对应 `data/{id}.json` 文件。
- `data/` 目录启动时自动创建;写入用「先写临时文件再原子替换」避免写坏。

## API 接口

| 方法 | 路径 | 作用 |
|------|------|------|
| POST | `/api/sessions` | 新建会话;后端立即调 AI 出**第一道字谜**,存为首条 assistant 消息;返回 `{id, name, messages}` |
| GET | `/api/sessions` | 列表 `[{id, name, created_at}]`,按创建时间倒序 |
| GET | `/api/sessions/{id}` | 会话详情 `{id, name, messages:[{role, content}]}` |
| POST | `/api/sessions/{id}/messages` | body `{content}`;存用户消息 → 带完整历史调 AI → 存 AI 回复 → 返回 `{reply}` |
| DELETE | `/api/sessions/{id}` | 删除会话及其全部消息 |

**开场出题**：新建会话时后端主动让 AI 开场,用户进新游戏即见第一道谜面,无需先发消息。

**错误兜底**:Ollama 连不上或报错时,接口不抛 500,而是把一条友好文案(如「AI 暂时联系不上,请确认 Ollama 正在运行」)作为 assistant 回复返回,前端正常渲染成气泡,游戏不崩。

## 系统提示词(初稿)

```
你是「汉字谜盒」的字谜出题官,风格活泼亲切。规则:
1. 每次只出一道经典汉字字谜(谜底是单个汉字),给出谜面,等用户猜。
2. 用户答对:热情夸赞,简短说明为什么对,然后问是否要下一题。
3. 用户答错:给一条循序渐进的线索,绝不直接说出谜底。
4. 用户说"不知道/放弃/看答案":揭晓谜底并解释,再问要不要下一题。
5. 用户说"新题目/换一个/下一题":立刻出一道全新的、和之前不重复的字谜。
6. 回复简洁,多用中文,不要长篇大论,适当用 emoji 活跃气氛。
```

"不重复"与"记住当前谜底"由完整会话历史每轮回传来保证。9B 模型偶尔可能不完全守规则(如提前漏答案),按用户决定不做程序层拦截,仅靠提示词约束。

## 前端(`script.js`,原生 JS)

复用现有 HTML 结构与 class(`#records`、`#newGame`、`#messages`、`#answer`、`#send`、`#sessionName`、`.row`/`.bubble`/`.record` 等),不改样式。

行为:
- **载入**:拉会话列表渲染侧边栏;有历史则打开最近一个,无则显示空状态。
- **新建游戏**(`#newGame`):POST 创建 → 切换过去 → 直接显示 AI 开场谜面。
- **发送**(`#send` / 回车):渲染用户气泡 → 显示"正在思考…"占位 → 收到回复后替换为 AI 气泡。
- **点击记录**:加载该会话消息;当前项加 `.active` 高亮。
- **删除按钮**(`.delete`):DELETE → 刷新列表(若删的是当前会话则回到空状态)。
- **顶部会话名**(`#sessionName`):随当前会话更新。

## 测试策略

- **后端**(TDD,先写测试):临时 `data/` 目录 + **打桩 Ollama 的 httpx 调用**(`httpx.MockTransport`),覆盖:
  - 会话创建(含开场消息写入 JSON 文件)、列表、详情、删除(删除对应文件)
  - 发消息流程(用户消息与 AI 回复正确落库、按序返回)
  - Ollama 报错时的友好兜底(不抛 500,返回兜底文案)
- **前端**:浏览器手动跑通完整链路(新建 → 出题 → 答对/答错 → 换题 → 切换会话 → 删除)。LLM 真实输出无法自动断言,这部分明确以手动验证为准。

## 交付物

- `main.py`(替代 `character.py`):FastAPI 应用 + JSON 文件存储 + Ollama 客户端 + 静态托管
- `script.js`:完整前端逻辑
- `requirements.txt`:运行与测试依赖
- 后端测试文件(如 `test_main.py`)
- `index.html` / `style.css`:基本不变(如需调整静态引用路径再改)

## 非目标(YAGNI)

- 不做流式输出(先非流式;后续可作增强)。
- 不做多用户/鉴权。
- 不在服务端存谜底或做规则判断(纯对话式)。
- 不做真机/移动端专门适配(沿用现有响应式)。
