import os
import re
import time
import unicodedata
import requests
import pypdf


from collections import Counter
from dataclasses import dataclass
from dotenv import load_dotenv
from google import genai
from google.genai import types
from docx import Document as DocxDocument
from docx.oxml.table import CT_Tbl
from docx.oxml.text.paragraph import CT_P
from docx.table import Table
from docx.text.paragraph import Paragraph

from .models import Document, DocumentChunk


load_dotenv()


def get_document_chunks(document_id: str, limit: int = 6) -> list[tuple[int, str]]:
   qs = (
      DocumentChunk.objects.filter(document_id=document_id).order_by("chunk_index")[:limit]
   )
   return [(row.chunk_index, row.content) for row in qs]


def process_document(document_instance):
  file_path = document_instance.file.path
  ext = os.path.splitext(file_path)[1].lower()

  text = ''
  if ext == '.txt':
    with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
      text = f.read()
  elif ext == '.pdf':
    reader = pypdf.PdfReader(file_path)
    for page in reader.pages:
      text += (page.extract_text() or '') + '\n'
  elif ext == '.docx':
    doc = DocxDocument(file_path)
    elements = []
    for element in doc.element.body.iterchildren():
      if isinstance(element, CT_P):
        paragraph_text = Paragraph(element, doc).text.strip()
        if paragraph_text:
          elements.append(paragraph_text)
      elif isinstance(element, CT_Tbl):
        table_text = []
        for row in Table(element, doc).rows:
          row_text = ' | '.join(
              cell.text.strip() for cell in row.cells if cell.text.strip()
          )
          if row_text:
            table_text.append(row_text)
        if table_text:
          elements.extend(table_text)

    text = '\n'.join(elements)
  else:
    raise ValueError(
        f"Qo'llab-quvvatlanmaydigan format: {ext}. Faqat .txt, .pdf va .docx"
        ' qo\'llab-quvvatlanadi.'
    )

  words = text.split()
  if not words:
    raise ValueError("Fayldan matn ajratib olinmadi (fayl bo'sh bo'lishi mumkin).")

  chunk_size = 500
  chunk_overlap = 60
  chunk_step = chunk_size - chunk_overlap
  chunks = [
      DocumentChunk(
          document=document_instance,
          content=' '.join(words[i : i + chunk_size]),
          chunk_index=idx,
      )
      for idx, i in enumerate(range(0, len(words), chunk_step))
  ]
  DocumentChunk.objects.bulk_create(chunks)
  print(f'{len(chunks)} ta chunk yaratildi.')

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:1.5b")
OLLAMA_MAX_RETRIES = 2
OLLAMA_INITIAL_SEED = 42
OLLAMA_FALLBACK_MESSAGE = (
    "The model could not generate a reliable response. Please try again."
)


def is_corrupted_output(text: str) -> bool:
    normalized_text = text.strip()
    if len(normalized_text) < 3:
        return True

    for character in normalized_text:
        if unicodedata.category(character).startswith("L"):
            character_name = unicodedata.name(character, "")
            if not character_name.startswith("LATIN"):
                return True

    words = re.findall(r"[^\W_]+(?:['’][^\W_]+)?", normalized_text.casefold())
    for ngram_size in range(1, min(65, len(words) // 3 + 1)):
        minimum_repetitions = 4 if ngram_size == 1 else 3
        for start in range(len(words) - ngram_size * minimum_repetitions + 1):
            ngram = words[start : start + ngram_size]
            repetitions = 1
            next_start = start + ngram_size
            next_ngram = words[next_start : next_start + ngram_size]
            while len(next_ngram) == ngram_size and next_ngram == ngram:
                repetitions += 1
                next_start += ngram_size
                next_ngram = words[next_start : next_start + ngram_size]
            if repetitions >= minimum_repetitions:
                return True

    return False


def get_relevant_context(document, user_question: str, max_chars: int = 12000) -> str:
    chunks = list(document.chunks.all().order_by('chunk_index'))
    if not chunks or max_chars <= 0:
        return ""

    stop_words = {
        'and', 'are', 'for', 'from', 'how', 'the', 'this', 'what', 'when',
        'where', 'which', 'with',
    }
    query_terms = {
        term
        for term in re.findall(r'[a-z0-9]+', user_question.lower())
        if (len(term) > 2 or term.isdigit()) and term not in stop_words
    }
    candidates = []
    for chunk in chunks:
        content = chunk.content.strip()
        token_counts = Counter(re.findall(r'[a-z0-9]+', content.lower()))
        matched_terms = {
            term for term in query_terms if token_counts.get(term, 0)
        }
        relevance = sum(min(token_counts[term], 2) for term in matched_terms)
        candidates.append((chunk, content, matched_terms, relevance))

    selected = []
    selected_chars = 0
    covered_terms = set()
    remaining = candidates.copy()
    separator = "\n\n---\n\n"
    while remaining:
        fitting = []
        for candidate in remaining:
            chunk, content, matched_terms, relevance = candidate
            separator_length = len(separator) if selected else 0
            if selected_chars + separator_length + len(content) > max_chars:
                continue
            new_terms = matched_terms - covered_terms
            fitting.append((
                (len(new_terms), relevance, -chunk.chunk_index),
                candidate,
            ))
        if not fitting:
            break

        _, best = max(fitting, key=lambda item: item[0])
        chunk, content, matched_terms, _ = best
        selected.append((chunk.chunk_index, content))
        selected_chars += len(content) + (len(separator) if len(selected) > 1 else 0)
        covered_terms.update(matched_terms)
        remaining.remove(best)

    selected.sort(key=lambda item: item[0])
    return separator.join(content for _, content in selected)

class OllamaServiceError(Exception):
    def __init__(self, message: str, code: str, status_code: int = 502):
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code


@dataclass(frozen=True)
class OllamaAnswer:
    content: str
    truncated: bool = False


def ask_ollama_from_context(
    context_text: str, user_question: str, model: str = OLLAMA_MODEL
) -> OllamaAnswer:
    """
    Lokal Ollama serveriga (/api/chat) so'rov yuborib, kontekst asosida javob qaytaradi.
    """
    system_prompt = ("""You are PocketLM, a strict document-grounded question-answering assistant.
        Answer the user's question using ONLY the exact facts explicitly present in the provided <context> chunks.

        STRICT RULES:
        1. NO SPECULATION OR INFERENCE: Never guess, extrapolate, or link unrelated sections together. If a specific metric, feature, or rule is not explicitly stated in the context, respond ONLY with:
        "The provided document does not contain information about [topic]."
        Do not add speculative explanations after stating that the information is missing.
        2. EXACT ATTRIBUTION: Never attach a number, percentage, port, timeout, or retention window from one component to another component. Keep every metric strictly tied to the exact entity named in the text.
        3. NO OUTSIDE KNOWLEDGE: Do not define technical terms (such as SQL types, protocols, or limits) using outside knowledge if it expands beyond or contradicts the context. Quote or paraphrase the exact wording from the context.
        4. LANGUAGE & CLARITY: Always respond in clear, grammatical English unless explicitly asked otherwise. Never mix languages or repeat phrases.
        5. CONCISE & DIRECT: Answer directly without filler introductions. Use short bullet points when comparing multiple items or listing exact thresholds.""")

    user_prompt = (
        f"Hujjat konteksti: \n{context_text}\n\n"
        f"SAVOL: {user_question}"
    )

    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "stream": False,
        "options": {
            "temperature": 0.0,
            "top_p": 0.85,
            "repeat_penalty": 1.15,
            "num_ctx": 8192,
            "num_predict": 512,
            "seed": OLLAMA_INITIAL_SEED,
        },
    }

    for attempt in range(OLLAMA_MAX_RETRIES + 1):
        request_payload = {
            **payload,
            "options": {
                **payload["options"],
                "seed": OLLAMA_INITIAL_SEED + attempt,
            },
        }
        try:
            resp = requests.post(
                f"{OLLAMA_BASE_URL}/api/chat",
                json=request_payload,
                timeout=180
            )
            resp.raise_for_status()
            data = resp.json()
        except requests.exceptions.ConnectionError:
            raise OllamaServiceError(
                "Lokal AI (Ollama) bilan ulanib bo'lmadi. "
                "Kompyuterda Ollama ishlab turganini tekshiring (`ollama server`).",
                code='ollama_connection_error',
                status_code=503,
            )
        except requests.exceptions.Timeout:
            raise OllamaServiceError(
                'Lokal model javob berishga ulgurmadi (timeout). Savolni qisqartiring'
                ' yoki modelni tekshiring.',
                code='ollama_timeout',
                status_code=504,
            )
        except requests.exceptions.HTTPError as e:
            status_val = e.response.status_code if e.response is not None else 502
            detail = ''

            try:
                detail = e.response.json().get('error', '') if e.response is not None else ''
            except ValueError:
                detail = e.response.text[:200] if e.response is not None else ''

            if status_val == 404:
                raise OllamaServiceError(
                    f"'{model}' modeli lokal Ollama'da topilmadi. `ollama pull {model}`"
                    ' buyrug\'ini bajaring.',
                    code='ollama_model_not_found',
                    status_code=400,
                )
            raise OllamaServiceError(
                f'Ollama API HTTP xatosi ({status_val}): {detail or str(e)}',
                code='ollama_http_error',
                status_code=502,
            )
        except ValueError:
            raise OllamaServiceError(
                "Ollama'dan noto'g'ri JSON javob qaytdi.",
                code='ollama_invalid_json',
                status_code=502,
            )
        except Exception as e:
            raise OllamaServiceError(
                f'Kutilmagan lokal AI xatoligi: {str(e)}',
                code='ollama_unknown_error',
                status_code=500,
            )
        content = data.get('message', {}).get('content', '').strip()
        if not is_corrupted_output(content):
            return OllamaAnswer(
                content=content,
                truncated=(
                    data.get('done_reason') == 'length'
                    or data.get('done') is False
                ),
            )

    return OllamaAnswer(content=OLLAMA_FALLBACK_MESSAGE)

# client = genai.Client()


# FAST_MODELS = [
#     "gemini-3.5-flash-lite",
#     "gemini-3.1-flash-lite",
#     "gemini-3.5-flash",
# ]

# def ask_gemini_from_context(context_text: str, user_question: str) -> str:
#     system_instruction = (
#         "Sen minimalistik NotebookLM kabi ishlaydigan aqlli yordamchisan. "
#         "Sening vazifang — FAQAT taqdim etilgan hujjat matni (kontekst) asosida "
#         "foydalanuvchining savoliga aniq, lo'nda va tushunarli javob berish. "
#         "Agar savolning javobi berilgan matnda mavjud bo'lmasa, o'zingdan to'qima "
#         "va 'Yuklangan hujjatda bu haqida ma'lumot topilmadi' deb javob ber."
#     )

#     prompt = f"""
#     --- HUJJAT MATNI (KOTEKST) ---
#     {context_text}
#     ------------------------------
#     FOYDALANUVCHI SAVOLI: {user_question}
#     """
#     for model_name in FAST_MODELS:
#         for attempt in range(2):
#             try:
#                 response = client.models.generate_content(
#                     model=model_name,
#                     contents=prompt,
#                     config=types.GenerateContentConfig(
#                         system_instruction=system_instruction,
#                         temperature=0.2,
#                     ),
#                 )
#                 return response.text
#             except Exception as e:
#                 err_str = str(e)
#                 is_busy = (
#                     '503' in err_str
#                     or 'UNAVAILABLE' in err_str
#                     or 'high demand' in err_str.lower()
#                 )
#                 if is_busy and attempt == 0:
#                     time.sleep(0.5)
#                     continue
#                 break
#         return 'Serverda vaqtinchalik yuklama yuqori, birozdan so‘ng qayta urinib ko‘ring.'