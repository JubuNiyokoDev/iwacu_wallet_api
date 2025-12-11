from django.db import models
from django.utils.translation import gettext_lazy as _
from django.db.models import JSONField
from django.contrib.auth.models import User


class ChatSession(models.Model):
    session_id = models.CharField(
        max_length=100, unique=True, verbose_name=_("Session ID")
    )
    user_id = models.CharField(
        max_length=100, blank=True, null=True, verbose_name=_("User ID")
    )
    language = models.CharField(
        max_length=2,
        choices=[("fr", "Français"), ("rn", "Ikirundi"), ("en", "English")],
        default="fr",
        verbose_name=_("Language"),
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name=_("Created At"))
    updated_at = models.DateTimeField(auto_now=True, verbose_name=_("Updated At"))

    class Meta:
        verbose_name = _("Chat Session")
        verbose_name_plural = _("Chat Sessions")

    def __str__(self):
        return f"Session {self.session_id} ({self.language})"


class ChatMessage(models.Model):
    session = models.ForeignKey(
        ChatSession,
        on_delete=models.CASCADE,
        related_name="messages",
        verbose_name=_("Session"),
    )
    message = models.TextField(verbose_name=_("Message"))
    is_user = models.BooleanField(default=True, verbose_name=_("Is User Message"))
    created_at = models.DateTimeField(auto_now_add=True, verbose_name=_("Created At"))

    class Meta:
        verbose_name = _("Chat Message")
        verbose_name_plural = _("Chat Messages")

    def __str__(self):
        return f"{'User' if self.is_user else 'Bot'}: {self.message[:50]}"
