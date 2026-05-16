from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from typing import Any

import click


def clean_message_content(content: str) -> str:
    """清理 ChatWise 消息里的内部标记。"""
    lines = []
    for line in content.splitlines():
        if line.lstrip().startswith("@message_part::"):
            continue
        lines.append(line)
    cleaned = "\n".join(lines).strip()
    return cleaned or content


def quote_markdown(text: str) -> str:
    """把用户消息渲染成 Markdown 引用块。"""
    lines = text.splitlines() or [""]
    return "\n".join(f"> {line}" if line else ">" for line in lines)


def markdown_link_target(path: str) -> str:
    """把文件路径转换成 Markdown 链接目标。"""
    escaped_path = path.replace(">", "%3E")
    return f"<{escaped_path}>"


def render_file_link(file_info: Any) -> str | None:
    """把 ChatWise 文件对象渲染成 Markdown 超链接。"""
    if isinstance(file_info, str):
        path = file_info.strip()
        if not path:
            return None
        return f"[{Path(path).name}]({markdown_link_target(path)})"

    if not isinstance(file_info, dict):
        return None

    path = str(file_info.get("path") or file_info.get("url") or "").strip()
    if not path:
        return None
    label = str(file_info.get("name") or Path(path).name or file_info.get("id") or path)
    return f"[{label}]({markdown_link_target(path)})"


def render_file_links(files: Any) -> list[str]:
    """把文件字段渲染成 Markdown 列表行。"""
    if files in (None, "", [], {}):
        return []
    file_items = files if isinstance(files, list) else [files]
    links = [render_file_link(file_info) for file_info in file_items]
    return [f"- {link}" for link in links if link]


def collect_links(value: Any) -> list[tuple[str, str]]:
    """从嵌套引用数据中收集可渲染的链接。"""
    links: list[tuple[str, str]] = []
    if isinstance(value, dict):
        target = value.get("url") or value.get("path")
        if isinstance(target, str) and target.strip():
            title = value.get("title") or value.get("name") or value.get("text") or Path(target).name
            links.append((str(title), target.strip()))
        for child in value.values():
            links.extend(collect_links(child))
    elif isinstance(value, list):
        for child in value:
            links.extend(collect_links(child))
    return links


def render_reference_links(*values: Any) -> list[str]:
    """把引用和搜索结果渲染成 Markdown 链接列表行。"""
    seen: set[str] = set()
    rows: list[str] = []
    for value in values:
        for title, target in collect_links(value):
            if target in seen:
                continue
            seen.add(target)
            rows.append(f"- [{title}]({markdown_link_target(target)})")
    return rows


def render_message_content(message: dict[str, Any]) -> str:
    """按角色渲染消息正文，用户消息使用引用块。"""
    content = clean_message_content(message["content"])
    if message["role"] == "user":
        return quote_markdown(content)
    return content


def render_markdown(export_data: dict[str, Any]) -> str:
    """把单个 ChatWise 会话导出数据渲染成 Markdown。"""
    chat = export_data["chat"]
    messages = export_data["messages"]

    lines = [
        f"# {chat['title']}",
        "",
        f"- model: `{chat['model'] or ''}`",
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
                render_message_content(message),
                "",
            ]
        )

        file_lines = [
            *render_file_links(message["files"]),
            *render_file_links(message["generated_files"]),
        ]
        if file_lines:
            lines.extend(["### Files", "", *file_lines, ""])

        reference_lines = render_reference_links(message["citations"], message["web_search_result"])
        if reference_lines:
            lines.extend(["### References", "", *reference_lines, ""])

    return "\n".join(lines).rstrip() + "\n"


def safe_filename_from_title(title: str | None, fallback: str) -> str:
    """把聊天标题转换成适合作为文件名的文本。"""
    candidate = (title or "").strip() or fallback
    candidate = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", candidate)
    candidate = re.sub(r"\s+", " ", candidate).strip(" .")
    if not candidate:
        candidate = fallback
    return candidate[:120]


def unique_markdown_path(output_dir: Path, filename: str, used_names: set[str]) -> Path:
    """为 Markdown 导出生成不覆盖现有文件的唯一路径。"""
    index = 1
    stem = filename
    while True:
        suffix = "" if index == 1 else f"-{index}"
        output_path = output_dir / f"{stem}{suffix}.md"
        normalized_name = output_path.name.casefold()
        if normalized_name not in used_names and not output_path.exists():
            used_names.add(normalized_name)
            return output_path
        index += 1


def parse_iso_timestamp(value: str | None) -> float | None:
    """把导出数据里的 ISO 时间转换成 Unix 时间戳。"""
    if not value:
        return None
    return datetime.fromisoformat(value).timestamp()


def filename_date_prefix(created_at: str | None) -> str | None:
    """把聊天创建时间转换成 YYMMDD 文件名前缀。"""
    timestamp = parse_iso_timestamp(created_at)
    if timestamp is None:
        return None
    return datetime.fromtimestamp(timestamp).strftime("%y%m%d")


def month_group_name(created_at: str | None) -> str:
    """把聊天创建时间转换成按月分组目录名。"""
    timestamp = parse_iso_timestamp(created_at)
    if timestamp is None:
        return "unknown"
    return datetime.fromtimestamp(timestamp).strftime("%Y-%m")


def markdown_output_dir(base_dir: Path, created_at: str | None, group: str) -> Path:
    """根据分组设置计算 Markdown 文件输出目录。"""
    if group == "none":
        return base_dir
    return base_dir / month_group_name(created_at)


def write_markdown_exports(
    exports: list[dict[str, Any]],
    output_dir: Path,
    group: str = "month",
) -> None:
    """把全量聊天导出为多个 Markdown 文件。"""
    output_dir.mkdir(parents=True, exist_ok=True)
    used_names_by_dir: dict[Path, set[str]] = {}
    for export_data in exports:
        chat = export_data["chat"]
        target_dir = markdown_output_dir(output_dir, chat["created_at"], group)
        target_dir.mkdir(parents=True, exist_ok=True)
        used_names = used_names_by_dir.setdefault(target_dir, set())
        filename = safe_filename_from_title(chat["title"], chat["id"])
        date_prefix = filename_date_prefix(chat["created_at"])
        if date_prefix is not None:
            filename = f"{date_prefix}-{filename}"
        # 修复同名标题导出时互相覆盖的问题：重复文件名按 -2、-3 递增。
        output_path = unique_markdown_path(target_dir, filename, used_names)
        output_path.write_text(render_markdown(export_data), encoding="utf-8")
    click.echo(f"已写入 {len(exports)} 个 Markdown 文件: {output_dir}")
