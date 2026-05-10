from __future__ import annotations

import re
import sqlite3
from datetime import datetime
from pathlib import Path

import click


CODE_BLOCK_PATTERN = re.compile(
    r"^(?P<fence>`{3,}|~{3,})[ \t]*(?P<info>[^\r\n]*)\r?\n"
    r"(?P<content>.*?)"
    r"^(?P=fence)[ \t]*$",
    re.MULTILINE | re.DOTALL,
)


def open_chatwise_db(db_path: Path) -> sqlite3.Connection:
    """打开 ChatWise SQLite 数据库并启用按列名读取结果。"""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def compact_text(text: str, width: int = 60) -> str:
    """把多行文本压缩成适合错误提示展示的单行摘要。"""
    flattened = " ".join(text.split())
    if len(flattened) <= width:
        return flattened
    return f"{flattened[: width - 3]}..."


def resolve_chat_id(db_path: Path, chat_id: str) -> str:
    """解析 chat id，支持完整 id 和唯一前缀匹配。"""
    normalized = chat_id.strip()
    if not normalized:
        raise click.ClickException("chat_id 不能为空")

    with open_chatwise_db(db_path) as conn:
        exact_row = conn.execute("SELECT id FROM chat WHERE id = ?", [normalized]).fetchone()
        if exact_row is not None:
            return exact_row["id"]

        rows = conn.execute(
            """
            SELECT id, title, updatedAt, createdAt
            FROM chat
            WHERE id LIKE ?
            ORDER BY COALESCE(updatedAt, createdAt) DESC
            LIMIT 10
            """,
            [f"{normalized}%"],
        ).fetchall()

    if len(rows) == 1:
        return rows[0]["id"]
    if len(rows) > 1:
        candidates = "\n".join(
            f"- {row['id']}  {compact_text(row['title'])}"
            for row in rows
        )
        raise click.ClickException(f"chat_id 前缀不唯一，请使用更长的 id:\n{candidates}")
    raise click.ClickException(f"找不到 chat: {chat_id}")


def find_named_code_block(text: str, name: str) -> str | None:
    """从单段消息文本末尾向前查找指定 info string 的代码块。"""
    normalized_name = name.strip()
    for match in reversed(list(CODE_BLOCK_PATTERN.finditer(text))):
        if match.group("info").strip() == normalized_name:
            return match.group("content").strip()
    return None


def extract_named_code_block_from_chat(db_path: Path, chat_id: str, name: str) -> str | None:
    """从 ChatWise 聊天记录末尾向前提取指定名称的代码块内容。"""
    normalized_name = name.strip()
    if not normalized_name:
        raise click.ClickException("name 不能为空")

    resolved_chat_id = resolve_chat_id(db_path, chat_id)
    with open_chatwise_db(db_path) as conn:
        rows = conn.execute(
            """
            SELECT content
            FROM message
            WHERE chatId = ?
            ORDER BY createdAt DESC
            """,
            [resolved_chat_id],
        ).fetchall()

    for row in rows:
        content = find_named_code_block(row["content"], normalized_name)
        if content is not None:
            return content
    return None


def update_chat_title(db_path: Path, chat_id: str, title: str) -> tuple[str, str]:
    """更新 ChatWise chat 标题，并返回实际 chat id 和新标题。"""
    normalized_title = title.strip()
    if not normalized_title:
        raise click.ClickException("title 不能为空")

    resolved_chat_id = resolve_chat_id(db_path, chat_id)
    updated_at = int(datetime.now().timestamp() * 1000)
    with open_chatwise_db(db_path) as conn:
        conn.execute(
            """
            UPDATE chat
            SET title = ?, updatedAt = ?
            WHERE id = ?
            """,
            [normalized_title, updated_at, resolved_chat_id],
        )
        conn.commit()

    return resolved_chat_id, normalized_title
