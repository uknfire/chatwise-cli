# chatwise-cli

用于从本地 ChatWise 数据目录提取聊天记录。

默认数据库路径：

`~/Library/Application Support/app.chatwise/app.db`

其中 `~` 表示当前登录用户的主目录。

已确认的主表：

- `chat`
- `message`

## 安装依赖

```bash
uv sync
```

## 用法

列出最近 10 个会话：

```bash
uv run chatwise-cli list --limit 10
```

按标题或 chat id 搜索：

```bash
uv run chatwise-cli list --search 学习
```

导出单个聊天为 JSON：

```bash
uv run chatwise-cli export pzd4akfrcw --format json --output exports/pzd4akfrcw.json
```

导出单个聊天为 Markdown：

```bash
uv run chatwise-cli export pzd4akfrcw --format markdown --output exports/pzd4akfrcw.md
```

导出全部聊天：

```bash
uv run chatwise-cli export --all --output exports/all-chats.json
```

从聊天末尾向前提取指定名称的代码块：

```bash
uv run chatwise-cli extract pzd4akfrcw commit-message
```

更新聊天标题：

```bash
uv run chatwise-cli set-title pzd4akfrcw "新的标题"
```

如果数据库不在默认位置，可以显式指定：

```bash
uv run chatwise-cli --db "/path/to/app.db" list
```
