from django.contrib import admin

from .models import Document, DocumentChunk
# Register your models here.


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ['id', 'title']


@admin.register(DocumentChunk)
class DocumentChunk(admin.ModelAdmin):
    list_display = ['document', 'content']