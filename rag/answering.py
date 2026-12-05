"""Shared text-generation types and the no-answer response."""

from typing import Protocol


NO_ANSWER = "I couldn't find that information in your uploaded notes."


class TextGenerator(Protocol):
    def generate_text(
        self,
        prompt: str,
        system_instruction: str,
        *,
        max_output_tokens: int,
        response_mime_type: str | None = None,
    ) -> str: ...
