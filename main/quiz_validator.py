import json
import re
import unicodedata
from typing import Any


def extract_json_object(raw: str) -> dict[str, Any]:
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError("The quiz response is empty.")

    text = raw.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)\s*```", text, re.S | re.I)
    if fence:
        text = fence.group(1).strip()

    start = text.find("{")
    if start < 0:
        raise ValueError("The quiz response does not contain a JSON object.")

    bracket_stack: list[str] = []
    in_string = False
    escaped = False
    end: int | None = None

    for index in range(start, len(text)):
        character = text[index]
        if in_string:
            if escaped:
                escaped = False
            elif character == "\\":
                escaped = True
            elif character == '"':
                in_string = False
            continue

        if character == '"':
            in_string = True
        elif character in "{[":
            bracket_stack.append(character)
        elif character in "}]":
            if not bracket_stack or (bracket_stack[-1], character) not in {
                ("{", "}"),
                ("[", "]"),
            }:
                raise ValueError("The quiz response contains unbalanced JSON.")
            bracket_stack.pop()
            if not bracket_stack:
                end = index + 1
                break

    if end is None:
        raise ValueError("The quiz response contains a truncated JSON object.")

    payload = json.loads(text[start:end])
    if not isinstance(payload, dict):
        raise ValueError("The quiz response must be a JSON object.")
    return payload


def _normalize_text(value: str) -> str:
    normalized = unicodedata.normalize("NFKC", value).casefold()
    return " ".join(re.findall(r"\w+", normalized))


def _normalize_option(value: str) -> str:
    return " ".join(re.findall(r"\w+", value.casefold()))


def validate_and_ground_quiz(
    payload: Any,
    document_id: str,
    chunks_by_index: dict[int, str],
) -> dict[str, Any]:
    questions_out: list[dict[str, Any]] = []
    used_options: set[str] = set()
    raw_questions = payload.get("questions") if isinstance(payload, dict) else None
    if not isinstance(raw_questions, list):
        raw_questions = []

    for index, question in enumerate(raw_questions[:5]):
        if not isinstance(question, dict):
            continue

        question_text = question.get("question")
        options = question.get("options")
        answer_index = question.get("answer_index")
        citation = question.get("citation")
        if (
            not isinstance(question_text, str)
            or not question_text.strip()
            or not isinstance(options, list)
            or len(options) != 4
            or not all(isinstance(option, str) and option.strip() for option in options)
            or type(answer_index) is not int
            or not 0 <= answer_index < len(options)
            or not isinstance(citation, dict)
        ):
            continue

        clean_options = [option.strip() for option in options]
        normalized_options = [_normalize_option(option) for option in clean_options]
        if len(set(normalized_options)) != 4 or used_options.intersection(normalized_options):
            continue

        chunk_index = citation.get("chunk_index")
        quote_value = citation.get("quote")
        if type(chunk_index) is not int or chunk_index not in chunks_by_index:
            continue
        if not isinstance(quote_value, str) or not quote_value.strip():
            continue

        quote = quote_value.strip()
        chunk_text = chunks_by_index[chunk_index]
        if _normalize_text(quote) not in _normalize_text(chunk_text):
            continue

        raw_id = question.get("id")
        question_id = raw_id.strip() if isinstance(raw_id, str) and raw_id.strip() else f"q{index + 1}"
        explanation = question.get("explanation")
        questions_out.append({
            "id": question_id,
            "type": "mcq",
            "question": question_text.strip(),
            "options": clean_options,
            "answer_index": answer_index,
            "explanation": explanation.strip() if isinstance(explanation, str) else "",
            "citation": {
                "chunk_index": chunk_index,
                "quote": quote,
            },
        })
        used_options.update(normalized_options)

    return {
        "document_id": document_id,
        "questions": questions_out,
    }
