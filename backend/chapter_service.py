"""Find chapter headings in extracted PDF text and select their page ranges."""

import re
from dataclasses import dataclass


_CHAPTER_HEADING = re.compile(
    r"(?im)^[ \t]*Chapter[ \t]+([0-9]+|[IVXLCDM]+)"
    r"(?:[ \t]*[:.\-–—][ \t]*|[ \t]+)?([^\r\n]*)[ \t]*$"
)


@dataclass(frozen=True)
class ChapterSection:
    chapter_id: str
    title: str
    page_start: int
    page_end: int
    text: str


def find_chapters(page_texts: tuple[tuple[int, str], ...]) -> list[ChapterSection]:
    """Split document text at explicit Chapter headings and retain page ranges."""
    page_starts: list[tuple[int, int]] = []
    text_parts = []
    current_offset = 0
    for page_number, text in page_texts:
        page_text = text.strip()
        page_starts.append((current_offset, page_number))
        text_parts.append(page_text)
        current_offset += len(page_text) + len("\n\f\n")

    document_text = "\n\f\n".join(text_parts)
    matches = list(_CHAPTER_HEADING.finditer(document_text))
    chapters = []
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(document_text)
        chapter_number = match.group(1)
        heading_title = match.group(2).strip(" \t:.-–—")
        title = f"Chapter {chapter_number}"
        if heading_title:
            title = f"{title}: {heading_title}"

        page_end_offset = max(match.end(), end) - 1
        chapters.append(
            ChapterSection(
                chapter_id=f"chapter-{index + 1}",
                title=title,
                page_start=_page_for_offset(match.start(), page_starts),
                page_end=_page_for_offset(page_end_offset, page_starts),
                text=document_text[match.start():end].strip(),
            )
        )
    return chapters


def select_chapter(
    page_texts: tuple[tuple[int, str], ...], chapter_id: str
) -> ChapterSection | None:
    """Return all document text or one detected chapter, if it exists."""
    if chapter_id == "all":
        return ChapterSection(
            chapter_id="all",
            title="Entire document",
            page_start=page_texts[0][0] if page_texts else 1,
            page_end=page_texts[-1][0] if page_texts else 1,
            text="\n\n".join(text.strip() for _, text in page_texts if text.strip()),
        )
    return next(
        (
            chapter
            for chapter in find_chapters(page_texts)
            if chapter.chapter_id == chapter_id
        ),
        None,
    )


def _page_for_offset(offset: int, page_starts: list[tuple[int, int]]) -> int:
    page_number = page_starts[0][1]
    for page_offset, candidate_page_number in page_starts:
        if page_offset > offset:
            break
        page_number = candidate_page_number
    return page_number
