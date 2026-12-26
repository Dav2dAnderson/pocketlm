from rest_framework import serializers

from base.serializers import BaseSerializer

from .models import DocumentChunk, Document, Chat


class DocumentSerializer(BaseSerializer):
    class Meta:
        model = Document
        fields = ['id', 'title', 'file', 'uploaded_at']


class ChatSerializer(BaseSerializer):
    class Meta:
        model = Chat
        fields = ['title', 'created_at']


class ChatDetailSerializer(BaseSerializer):
    documents = DocumentSerializer(many=True)
    class Meta:
        model = Chat
        fields = ['title', 'created_at', 'documents']
