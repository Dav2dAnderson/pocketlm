from django.conf import settings
from django.shortcuts import render
from django.views.decorators.csrf import ensure_csrf_cookie
import os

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

    def perform_destroy(self, instance):
        file_path = instance.file.path if instance.file else None
        instance.hard_delete()
        if file_path and os.path.isfile(file_path):
            os.remove(file_path)
        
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
