from django.urls import path
from . import views

app_name = "chatbot"

urlpatterns = [
    path("chat/", views.ChatMessageView.as_view(), name="chat_message"),
]
