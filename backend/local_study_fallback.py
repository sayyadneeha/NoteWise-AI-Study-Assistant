"""Build simple, extractive study materials from PDF text."""

import re
from typing import Any


LOCAL_GENERATION_NOTICE = (
    "Local mode: this result is assembled from extracted PDF text without an external AI service."
)
_CHAPTER_HEADING = re.compile(r"^\s*chapter\s+\d+\b.*$", re.IGNORECASE)
_SUBJECT_VERB = re.compile(
    r"\b(?:is|are|means|refers to|consists of|stores|store|uses|use|contains|"
    r"contain|controls|control|converts|convert|produces|produce|releases|"
    r"release|absorbs|absorb|provides|provide|has|have|forms|form|supports|"
    r"support|directs|direct|builds|build)\b",
    re.IGNORECASE,
)
_DEFINITION_VERB = re.compile(
    r"\b(?:is|are|means|refers to|consists of)\b", re.IGNORECASE
)
_WORD = re.compile(r"[A-Za-z][A-Za-z'-]*")
_TOPIC_STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "by", "for", "from", "in", "into",
    "is", "it", "of", "on", "or", "that", "the", "their", "this", "to",
    "was", "were", "which", "with",
}


def extract_note_sentences(text: str) -> list[str]:
    """Split extracted PDF text into unique, readable source statements."""
    lines = []
    for line in text.splitlines():
        cleaned = line.strip()
        if not cleaned or _CHAPTER_HEADING.fullmatch(cleaned) or cleaned.isdigit():
            continue
        lines.append(re.sub(r"^\s*[-*•]\s*", "", cleaned))

    content = " ".join(lines)
    statements = []
    seen = set()
    for part in re.split(r"(?<=[.!?])\s+", content):
        statement = " ".join(part.split()).strip(" \t\r\n-•")
        key = statement.casefold()
        if len(statement) < 8 or key in seen:
            continue
        seen.add(key)
        statements.append(statement)
    return statements


def build_local_summary(text: str) -> dict[str, Any]:
    """Return a short extractive study guide without adding outside facts."""
    statements = extract_note_sentences(text)
    if not statements:
        return {}

    definitions = []
    for statement in statements:
        match = _DEFINITION_VERB.search(statement)
        if match is None:
            continue
        term = statement[:match.start()].strip(" ,:;")
        definition = statement[match.end():].strip()
        term = re.sub(r"^(?:the|a|an)\s+", "", term, flags=re.IGNORECASE)
        if term and definition:
            definitions.append({"term": term, "definition": definition})

    return {
        "short_summary": " ".join(statements[:3]),
        "detailed_notes": "\n".join(f"- {statement}" for statement in statements),
        "important_points": statements[:5],
        "key_definitions": definitions,
    }


def build_local_quiz(text: str, question_count: int) -> list[dict[str, Any]]:
    """Make questions whose choices are all statements copied from the notes."""
    statements = extract_note_sentences(text)
    if len(statements) < 4:
        return []

    facts = []
    seen_subjects = set()
    for statement in statements:
        subject = _extract_subject(statement)
        key = subject.casefold()
        if subject and key not in seen_subjects:
            seen_subjects.add(key)
            facts.append((subject, statement))

    questions = []
    for subject, correct_statement in facts:
        distractors = [
            statement for statement in statements
            if statement != correct_statement
            and subject.casefold() not in statement.casefold()
        ]
        if len(distractors) < 3:
            continue

        question_index = len(questions)
        correct_option = question_index % 4
        options = distractors[:3]
        options.insert(correct_option, correct_statement)
        questions.append(
            {
                "question": f"Which statement in your notes is about {subject}?",
                "options": options,
                "correct_option": correct_option,
                "explanation": f"The notes state: {correct_statement}",
            }
        )
        if len(questions) == question_count:
            break
    return questions


def build_local_flashcards(text: str, card_count: int) -> list[dict[str, str]]:
    """Create one review card per distinct statement in the selected notes."""
    cards = []
    seen_fronts = set()
    for index, statement in enumerate(extract_note_sentences(text), start=1):
        topic = _extract_subject(statement) or _extract_topic(statement)
        front = f"What do the notes say about {topic}?"
        if front.casefold() in seen_fronts:
            front = f"What do the notes say about {topic} (note {index})?"
        seen_fronts.add(front.casefold())
        cards.append({"front": front, "back": statement})
        if len(cards) == card_count:
            break
    return cards


def _extract_subject(statement: str) -> str:
    match = _SUBJECT_VERB.search(statement)
    if match is None:
        return _extract_topic(statement)
    subject = statement[:match.start()].strip(" ,:;")
    subject = re.sub(r"^(?:the|a|an)\s+", "", subject, flags=re.IGNORECASE)
    return subject if subject and len(subject) <= 80 else _extract_topic(statement)


def _extract_topic(statement: str) -> str:
    words = [
        word for word in _WORD.findall(statement)
        if word.casefold() not in _TOPIC_STOP_WORDS
    ]
    return " ".join(words[:3]) or "this idea"
