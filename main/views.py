import json
import urllib.request

from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_POST

from rest_framework import parsers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError


from .models import Document, DocumentChunk
from .serializers import DocumentSerializer
from .services import (
    OllamaServiceError,
    ask_ollama_from_context,
    get_document_chunks,
    get_relevant_context,
    process_document,
)

from .quiz_prompt import QUIZ_SYSTEM_PROMPT, build_quiz_user_prompt
from .quiz_validator import extract_json_object, validate_and_ground_quiz


@ensure_csrf_cookie
def app(request):
    return render(request, "main/index.html", {
        "api_base_url": settings.POCKETLM_API_BASE_URL,
    })


class DocumentViewSet(viewsets.ModelViewSet):
    queryset = Document.objects.all().order_by('-uploaded_at')
    serializer_class = DocumentSerializer
    parser_classes = (parsers.MultiPartParser, parsers.FormParser, parsers.JSONParser)

    def perform_create(self, serializer):
        document = serializer.save()
        try:
            process_document(document)
            print("Chunk yaratildi")
        except Exception as e:
            raise ValidationError({"file": f"Chunklar yaratishda xatolik: {str(e)}"})
        
    @action(detail=True, methods=['post'])
    def ask(self, request, pk=None):
        document = self.get_object()
        user_question = request.data.get('question') or request.query_params.get('question')

        if not user_question:
            return Response(
                {
                    "error": "Iltimos, savolingizni kiriting.",
                    "code": "missing_question"
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        if not document.chunks.exists():
            return Response(
                {
                    "error": "Hujjat bo'sh yoki matn ajratib olinmagan.",
                    "code": "no_chunks"
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        context_text = get_relevant_context(document, user_question)
        if not context_text:
            return Response(
                {
                    "error": "Hujjat bo'sh yoki matn ajratib olinmagan.",
                    "code": "empty_context"
                },
                status=status.HTTP_400_BAD_REQUEST
            )
        try:
            ai_answer = ask_ollama_from_context(context_text, user_question)
        except OllamaServiceError as e:
            return Response({
                'error': e.message,
                'code': e.code,
            }, status=e.status_code)
        
        return Response(
            {
                "document_id": document.id,
                "document_title": document.title,
                "question": user_question,
                "answer": ai_answer.content,
                "truncated": ai_answer.truncated,
            },
            status=status.HTTP_200_OK
        )


def call_ollama_quiz(prompt: str, model: str = "qwen2.5:1.5b") -> str:
    req_body = json.dumps({
        "model": model,
        "messages": [
            {"role": "system", "content": QUIZ_SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
        "format": "json",
        "stream": False,
        "options": {"temperature": 0.1, "num_ctx": 4096, "num_predict": 1024},
    }).encode("utf-8")

    req = urllib.request.Request(
        "http://127.0.0.1:11434/api/chat",
        data=req_body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=90) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    message = data.get("message") if isinstance(data, dict) else None
    content = message.get("content") if isinstance(message, dict) else None
    if not isinstance(content, str) or not content.strip():
        raise ValueError("Ollama returned an empty quiz response.")
    return content.strip()


@require_POST
def api_quiz_generate(request):
    body = json.loads(request.body or "{}")
    document_id = str(body.get("document_id") or "")
    count = max(1, min(5, int(body.get("count") or 4)))

    chunks = get_document_chunks(document_id, limit=6)
    chunks_by_index = {idx: text for idx, text in chunks}
    if not chunks:
        return JsonResponse(
            {"error": "No source text is available for this document."},
            status=422,
        )

    best_quiz = {"document_id": document_id, "questions": []}
    parsed_any_response = False
    for attempt in range(2):
        prompt_chunks = chunks if attempt == 0 else chunks[:3]
        prompt = build_quiz_user_prompt(prompt_chunks, count=count)
        if attempt:
            prompt += (
                "\nCorrection: Copy each citation quote as an exact sequence of words "
                "from its cited chunk. Use unique options in every question."
            )
        try:
            raw_content = call_ollama_quiz(prompt)
            parsed = extract_json_object(raw_content)
        except ValueError:
            continue

        parsed_any_response = True
        quiz = validate_and_ground_quiz(parsed, document_id, chunks_by_index)
        if len(quiz["questions"]) > len(best_quiz["questions"]):
            best_quiz = quiz
        if len(best_quiz["questions"]) >= count:
            return JsonResponse(best_quiz)

    if not parsed_any_response:
        return JsonResponse(
            {"error": "The quiz model returned an invalid response. Please try again."},
            status=422,
        )
    if not best_quiz["questions"]:
        return JsonResponse(
            {"error": "PocketLM couldn't generate source-grounded quiz questions. Try again."},
            status=422,
        )
    return JsonResponse(best_quiz)
