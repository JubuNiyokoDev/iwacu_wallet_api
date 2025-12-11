from django.contrib import admin
from .models import ChatSession, ChatMessage


admin.site.register(ChatMessage)
admin.site.register(ChatSession)
