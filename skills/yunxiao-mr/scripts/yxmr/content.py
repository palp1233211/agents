"""评论正文归一化：网页提交的评论 content 是 JSON（含 htmlValue），转为纯文本。"""
from __future__ import annotations

import json
import re
from html.parser import HTMLParser
from typing import List

_BLOCK_TAGS = {"p", "div", "br", "li", "ul", "ol", "tr", "pre", "blockquote",
               "h1", "h2", "h3", "h4", "h5", "h6"}


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: List[str] = []

    def _break(self) -> None:
        if self.parts and not self.parts[-1].endswith("\n"):
            self.parts.append("\n")

    def handle_starttag(self, tag, attrs):
        if tag in _BLOCK_TAGS:
            self._break()

    def handle_endtag(self, tag):
        if tag in _BLOCK_TAGS:
            self._break()

    def handle_data(self, data):
        self.parts.append(data)


def _html_to_text(html: str) -> str:
    parser = _TextExtractor()
    parser.feed(html)
    parser.close()
    text = "".join(parser.parts)
    text = re.sub(r"[ \t]+\n", "\n", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def normalize_comment_content(raw: str) -> str:
    """只去标签、还原实体，不改文字。普通文本（含 Markdown）原样返回。"""
    if not raw:
        return ""
    stripped = raw.lstrip()
    if stripped.startswith("{"):
        try:
            obj = json.loads(raw)
        except ValueError:
            obj = None
        if isinstance(obj, dict) and isinstance(obj.get("htmlValue"), str):
            return _html_to_text(obj["htmlValue"])
    return raw.strip()
