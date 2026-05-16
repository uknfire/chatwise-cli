# chatwise-cli

从本地 ChatWise SQLite 数据库中列出、导出和整理聊天记录的命令行工具。

适合用于：

- 快速搜索本地 ChatWise 会话。
- 将单个或全部聊天导出为 JSON。
- 将聊天导出为更易阅读和归档的 Markdown。
- 从聊天末尾提取指定名称的代码块。
- 批量导出 Markdown，并按月份整理到子目录。

## 数据位置

默认数据库路径：

```text
~/Library/Application Support/app.chatwise/app.db
```

其中 `~` 表示当前登录用户的主目录。

已确认的主表：

- `chat`
- `message`

如果数据库不在默认位置，可以通过全局参数指定：

```bash
uv run chatwise-cli --db "/path/to/app.db" list
```

## 安装

```bash
uv sync
```

## 常用命令

### 列出会话

列出最近 10 个会话：

```bash
uv run chatwise-cli list --limit 10
```

按标题或 chat id 搜索：

```bash
uv run chatwise-cli list --search 学习
```

输出 JSON：

```bash
uv run chatwise-cli list --format json
```

### 导出单个聊天

导出为 JSON：

```bash
uv run chatwise-cli export pzd4akfrcw --format json --output exports/pzd4akfrcw.json
```

导出为 Markdown：

```bash
uv run chatwise-cli export pzd4akfrcw --format markdown --output exports/pzd4akfrcw.md
```

Markdown 导出会保留模型信息；用户消息会渲染为引用块，附件和引用会渲染为链接。

### 导出全部聊天

导出为单个 JSON 文件：

```bash
uv run chatwise-cli export --all --output exports/all-chats.json
```

导出为多个 Markdown 文件：

```bash
uv run chatwise-cli export --all --format markdown --output exports/chats
```

默认会按月分组到 `YYYY-MM/` 子目录，文件名格式为 `YYMMDD-聊天标题.md`。如果同一目录下标题重复，会自动追加 `-2`、`-3`。

不按月分组：

```bash
uv run chatwise-cli export --all --format markdown --group none --output exports/chats
```

### 提取代码块

从聊天末尾向前查找指定 info string 的代码块，并输出代码块内容：

```bash
uv run chatwise-cli extract pzd4akfrcw commit-message
```

例如，它会匹配下面这种代码块：

````markdown
```commit-message
feat: add markdown export
```
````

### 修改聊天标题

更新聊天标题：

```bash
uv run chatwise-cli set-title pzd4akfrcw "新的标题"
```

`chat id` 支持唯一前缀匹配；如果前缀不唯一，命令会提示候选项。

## 输出说明

- JSON 导出会尽量保留数据库中的结构化字段，便于后续脚本处理。
- Markdown 导出偏向阅读和归档，会清理部分 ChatWise 内部标记。
- 全量 Markdown 导出默认写入目录，不会合并成单个 Markdown 文件。
- 生成的导出文件建议放在 `exports/` 目录；该目录已被 `.gitignore` 忽略。

## 隐私和安全

这个工具会读取本机 ChatWise SQLite 数据库。导出的 JSON 或 Markdown 可能包含私人聊天内容、附件路径、网页引用和模型配置；公开分享前请先检查导出目录。

`set-title` 命令会修改本地数据库里的聊天标题。执行修改类命令前，建议先备份 ChatWise 数据库。

## 开发检查

```bash
uv run python -m compileall -q src
uv run chatwise-cli --help
uv build
```

## 许可证

本项目使用 [MIT License](LICENSE)。
