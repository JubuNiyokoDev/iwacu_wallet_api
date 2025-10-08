import os
from celery import Celery

# Configuration de l'environnement Django pour Celery
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'iwacutechapi.settings')

app = Celery('iwacutechapi')

# Configuration depuis Django settings avec namespace CELERY
app.config_from_object('django.conf:settings', namespace='CELERY')

# Découverte automatique des tâches dans tous les apps Django
app.autodiscover_tasks()

@app.task(bind=True, ignore_result=True)
def debug_task(self):
    """Tâche de debug pour tester Celery"""
    print(f'Request: {self.request!r}')

@app.on_after_configure.connect
def setup_periodic_tasks(sender, **kwargs):
    """Configuration des tâches périodiques"""
    print("✅ Celery configuré avec succès!")
    print("📊 Tâches périodiques:")
    print("   - Sync blockchain: toutes les 5 minutes")
    print("   - Check transactions: toutes les 1 minute")