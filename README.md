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

Markdown 导出只保留模型信息；用户消息用引用块显示，附件和引用以超链接显示。

导出全部聊天为单个 JSON：

```bash
uv run chatwise-cli export --all --output exports/all-chats.json
```

导出全部聊天为多个 Markdown 文件：

```bash
uv run chatwise-cli export --all --format markdown --output exports/chats
```

Markdown 默认按月分组到 `YYYY-MM/` 子目录，文件名使用 `YYMMDD-聊天标题.md`；标题重复时自动追加 `-2`、`-3`。

不按月分组时：

```bash
uv run chatwise-cli export --all --format markdown --group none --output exports/chats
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
