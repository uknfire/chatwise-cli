import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import click

from .chat_ops import extract_named_code_block_from_chat, update_chat_title

DEFAULT_DATA_DIR = Path("~/Library/Application Support/app.chatwise").expanduser()
DEFAULT_DB_PATH = DEFAULT_DATA_DIR / "app.db"


@dataclass
class AppContext:
    db_path: Path


def parse_json_text(raw: str | None) -> Any:
    if raw in (None, ""):
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return raw


def timestamp_to_iso(value: int | None) -> str | None:
    if value is None:
        return None
    dt = datetime.fromtimestamp(value / 1000, tz=timezone.utc).astimezone()
    return dt.isoformat(timespec="seconds")


def open_db(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def row_to_chat_summary(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "title": row["title"],
        "assistant_id": row["assistantId"],
        "assistant_name": row["assistantName"],
        "model": row["model"],
        "created_at": timestamp_to_iso(row["createdAt"]),
        "updated_at": timestamp_to_iso(row["updatedAt"]),
        "last_reply_at": timestamp_to_iso(row["lastReplyAt"]),
        "message_count": row["messageCount"],
    }


def row_to_chat_detail(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "title": row["title"],
        "model": row["model"],
        "assistant_id": row["assistantId"],
        "created_at": timestamp_to_iso(row["createdAt"]),
        "updated_at": timestamp_to_iso(row["updatedAt"]),
        "last_reply_at": timestamp_to_iso(row["lastReplyAt"]),
        "web_search": bool(row["webSearch"]) if row["webSearch"] is not None else None,
        "temperature": row["temperature"],
        "reply_language": row["replyLanguage"],
        "truncate_messages": row["truncateMessages"],
        "render_math": bool(row["renderMath"]) if row["renderMath"] is not None else None,
        "artifacts": bool(row["artifacts"]) if row["artifacts"] is not None else None,
        "reasoning_effort": row["reasoningEffort"],
        "max_output_tokens": row["maxOutputTokens"],
        "tool_enabled": bool(row["toolEnabled"]) if row["toolEnabled"] is not None else None,
        "tool_ids": parse_json_text(row["toolIds"]),
        "image_gen_enabled": bool(row["imageGenEnabled"]) if row["imageGenEnabled"] is not None else None,
        "image_gen_options": parse_json_text(row["imageGenOptions"]),
        "web_search_options": parse_json_text(row["webSearchOptions"]),
        "agent_mode_enabled": bool(row["agentModeEnabled"]) if row["agentModeEnabled"] is not None else None,
        "agent_options": parse_json_text(row["agentOptions"]),
        "system_instruction": row["systemInstruction"],
        "meta": parse_json_text(row["meta"]),
    }


def row_to_message(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "chat_id": row["chatId"],
        "role": row["role"],
        "model": row["model"],
        "content": row["content"],
        "created_at": timestamp_to_iso(row["createdAt"]),
        "updated_at": timestamp_to_iso(row["updatedAt"]),
        "files": parse_json_text(row["files"]),
        "generated_files": parse_json_text(row["generatedFiles"]),
        "web_search_result": parse_json_text(row["webSearchResult"]),
        "citations": parse_json_text(row["citations"]),
        "time_to_first_token_ms": row["timeToFirstToken"],
        "time_to_finish_ms": row["timeToFinish"],
        "reasoning_content": row["reasoningContent"],
        "reasoning_time_ms": row["reasoningTime"],
        "web_search_model": row["webSearchModel"],
        "meta": parse_json_text(row["meta"]),
    }


def fetch_chat_summaries(
    db_path: Path,
    limit: int,
    search: str | None,
) -> list[dict[str, Any]]:
    query = """
        SELECT
            c.id,
            c.title,
            c.assistantId,
            c.model,
            c.createdAt,
            c.updatedAt,
            c.lastReplyAt,
            a.name AS assistantName,
            COUNT(m.id) AS messageCount
        FROM chat c
        LEFT JOIN assistant a ON a.id = c.assistantId
        LEFT JOIN message m ON m.chatId = c.id
    """
    params: list[Any] = []
    if search:
        query += " WHERE c.title LIKE ? OR c.id LIKE ? "
        keyword = f"%{search}%"
        params.extend([keyword, keyword])
    query += """
        GROUP BY c.id
        ORDER BY c.createdAt DESC
        LIMIT ?
    """
    params.append(limit)

    with open_db(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
    return [row_to_chat_summary(row) for row in rows]


def fetch_chat_export(db_path: Path, chat_id: str) -> dict[str, Any]:
    with open_db(db_path) as conn:
        chat_row = conn.execute(
            """
            SELECT *
            FROM chat
            WHERE id = ?
            """,
            [chat_id],
        ).fetchone()
        if chat_row is None:
            raise click.ClickException(f"找不到 chat: {chat_id}")

        messages = conn.execute(
            """
            SELECT *
            FROM message
            WHERE chatId = ?
            ORDER BY createdAt ASC
            """,
            [chat_id],
        ).fetchall()

    return {
        "chat": row_to_chat_detail(chat_row),
        "messages": [row_to_message(row) for row in messages],
    }


def fetch_all_exports(db_path: Path) -> list[dict[str, Any]]:
    chat_ids = [item["id"] for item in fetch_chat_summaries(db_path, limit=1_000_000, search=None)]
    return [fetch_chat_export(db_path, chat_id) for chat_id in chat_ids]


def dump_json(payload: Any) -> str:
    return json.dumps(payload, ensure_ascii=False, indent=2)


def clean_message_content(content: str) -> str:
    lines = []
    for line in content.splitlines():
        if line.lstrip().startswith("@message_part::"):
            continue
        lines.append(line)
    cleaned = "\n".join(lines).strip()
    return cleaned or content


def render_markdown(export_data: dict[str, Any]) -> str:
    chat = export_data["chat"]
    messages = export_data["messages"]

    lines = [
        f"# {chat['title']}",
        "",
        f"- chat_id: `{chat['id']}`",
        f"- created_at: {chat['created_at'] or ''}",
        f"- updated_at: {chat['updated_at'] or ''}",
        f"- model: `{chat['model'] or ''}`",
        f"- assistant_id: `{chat['assistant_id'] or ''}`",
        "",
    ]

    if chat.get("system_instruction"):
        lines.extend(
            [
                "## System Instruction",
                "",
                "```text",
                chat["system_instruction"],
                "```",
                "",
            ]
        )

    for index, message in enumerate(messages, start=1):
        lines.extend(
            [
                f"## {index}. {message['role']}",
                "",
                f"- message_id: `{message['id']}`",
                f"- created_at: {message['created_at'] or ''}",
                f"- model: `{message['model'] or ''}`",
                "",
                clean_message_content(message["content"]),
                "",
            ]
        )

        extra_fields = {
            "files": message["files"],
            "generated_files": message["generated_files"],
            "citations": message["citations"],
            "web_search_result": message["web_search_result"],
        }
        non_empty = {key: value for key, value in extra_fields.items() if value not in (None, [], {}, "")}
        if non_empty:
            lines.extend(
                [
                    "```json",
                    dump_json(non_empty),
                    "```",
                    "",
                ]
            )

    return "\n".join(lines).rstrip() + "\n"


def write_output(text: str, output: Path | None) -> None:
    if output is None:
        click.echo(text, nl=False)
        return
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(text, encoding="utf-8")
    click.echo(f"已写入: {output}")


@click.group()
@click.option(
    "--db",
    "db_path",
    type=click.Path(path_type=Path, dir_okay=False, exists=True),
    default=DEFAULT_DB_PATH,
    show_default=True,
    help="ChatWise SQLite 数据库路径。",
)
@click.pass_context
def cli(ctx: click.Context, db_path: Path) -> None:
    """提取 ChatWise 本地聊天记录。"""
    ctx.obj = AppContext(db_path=db_path)


@cli.command("list")
@click.option("--limit", default=20, show_default=True, type=click.IntRange(1, 1_000_000))
@click.option("--search", help="按 chat id 或标题模糊搜索。")
@click.option(
    "--format",
    "output_format",
    type=click.Choice(["table", "json"], case_sensitive=False),
    default="table",
    show_default=True,
)
@click.pass_obj
def list_chats(ctx: AppContext, limit: int, search: str | None, output_format: str) -> None:
    """列出聊天会话。"""
    chats = fetch_chat_summaries(ctx.db_path, limit=limit, search=search)
    if output_format == "json":
        click.echo(dump_json(chats))
        return

    if not chats:
        click.echo("没有找到聊天记录。")
        return

    header = f"{'CHAT_ID':<12} {'MESSAGES':>8} {'CREATED_AT':<25} TITLE"
    click.echo(header)
    click.echo("-" * len(header))
    for item in chats:
        click.echo(
            f"{item['id']:<12} "
            f"{item['message_count']:>8} "
            f"{(item['created_at'] or ''):<25} "
            f"{item['title']}"
        )


@cli.command("export")
@click.argument("session_id", required=False)
@click.option("--all", "export_all_flag", is_flag=True, help="导出全部聊天。")
@click.option(
    "--format",
    "output_format",
    type=click.Choice(["json", "markdown"], case_sensitive=False),
    default="json",
    show_default=True,
)
@click.option(
    "--output",
    type=click.Path(path_type=Path, dir_okay=False),
    help="输出文件路径；导出全部聊天时必须指定。",
)
@click.pass_obj
def export_chat(
    ctx: AppContext,
    session_id: str | None,
    export_all_flag: bool,
    output_format: str,
    output: Path | None,
) -> None:
    """导出单个聊天，或使用 --all 导出全部聊天。"""
    if export_all_flag:
        if session_id is not None:
            raise click.ClickException("使用 --all 时不能同时指定 session-id")
        if output is None:
            raise click.ClickException("导出全部聊天时必须指定 --output")
        if output_format != "json":
            raise click.ClickException(f"暂不支持的格式: {output_format}")
        write_output(dump_json(fetch_all_exports(ctx.db_path)), output)
        return

    if session_id is None:
        raise click.ClickException("缺少参数: session-id，或使用 --all 导出全部聊天")

    export_data = fetch_chat_export(ctx.db_path, session_id)
    if output_format == "markdown":
        write_output(render_markdown(export_data), output)
        return
    write_output(dump_json(export_data), output)


@cli.command("extract")
@click.argument("chat_id")
@click.argument("name")
@click.pass_obj
def extract_chat_block(ctx: AppContext, chat_id: str, name: str) -> None:
    """从聊天末尾向前提取指定名称的代码块内容。"""
    content = extract_named_code_block_from_chat(ctx.db_path, chat_id, name)
    if content is not None:
        click.echo(content)


@cli.command("set-title")
@click.argument("chat_id")
@click.argument("title")
@click.pass_obj
def set_chat_title(ctx: AppContext, chat_id: str, title: str) -> None:
    """更新聊天标题，chat id 支持唯一前缀匹配。"""
    resolved_chat_id, new_title = update_chat_title(ctx.db_path, chat_id, title)
    click.echo(f"Chat ID   : {resolved_chat_id}")
    click.echo(f"New Title : {new_title}")


def main() -> None:
    cli()
