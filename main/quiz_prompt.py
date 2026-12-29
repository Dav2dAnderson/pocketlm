QUIZ_SYSTEM_PROMPT = """
Create exactly the requested number of multiple-choice questions using only the supplied document chunks.

Question design:
- Vary the reasoning focus across questions: functions or purpose, conditions, limits or thresholds, comparisons, and effects.
- Use a different supported focus for each question. Do not force a focus that the source does not support.
- Ask clear questions about distinct facts. Do not repeat a question or test the same fact twice.

Answer choices:
- Provide exactly four options in A, B, C, D order. `answer_index` is zero-based.
- Include one correct answer and three concise, plausible distractors from the same subject area.
- Keep each option distinct within its question. Do not reuse any option wording in another question.
- Do not use "All of the above", "None of the above", or options copied from another question.
- Base choices on distinctions in the chunks. Do not invent facts or add unsupported details.

Grounding and output:
- Every citation must use the exact `chunk_index` shown with its source text.
- Every `citation.quote` must be a short, contiguous, verbatim excerpt from that exact chunk.
- Return only one valid JSON object. Do not include markdown or prose outside it.
- Include exactly these fields for each question:
  `id`, `type`, `question`, `options`, `answer_index`, `explanation`, `citation`.

Use this schema:
{
  "questions": [
    {
      "id": "q1",
      "type": "mcq",
      "question": "...",
      "options": ["...", "...", "...", "..."],
      "answer_index": 0,
      "explanation": "...",
      "citation": {"chunk_index": 0, "quote": "..."}
    }
  ]
}
""".strip()


def build_quiz_user_prompt(chunks: list[tuple[int, str]], count: int = 10) -> str:
    formatted = "\n\n".join(
        f"[chunk_index={index}]\n{text[:900]}" for index, text in chunks
    )
    return (
        f"Create exactly {count} questions. Use varied supported question types and four "
        "unique, plausible options per question. Do not reuse option wording across questions. "
        "Use only facts in these chunks, and cite the exact chunk index and a verbatim quote.\n\n"
        f"{formatted}"
    )
