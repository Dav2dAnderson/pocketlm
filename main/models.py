from django.db import models

from base.models import BaseModel
# Create your models here.


class Document(BaseModel):
    title = models.CharField(max_length=255)
    file = models.FileField(
        upload_to='documents/'
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title


class DocumentChunk(BaseModel):
    document = models.ForeignKey(
        Document, related_name='chunks', on_delete=models.CASCADE
    )
    content = models.TextField()
    chunk_index = models.IntegerField()

    def __str__(self):
        return f"{self.document.title} - Chunk {self.chunk_index}"


class Chat(BaseModel):
    title = models.CharField(max_length=200)
    documents = models.ManyToManyField(Document, related_name='chats')

    def __str__(self):
        return self.title