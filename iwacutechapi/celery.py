import os
from celery import Celery
from django.conf import settings

# Configuration de l'environnement Django pour Celery
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'iwacutechapi.settings')

app = Celery('iwacutechapi')

# Configuration depuis Django settings
app.config_from_object('django.conf:settings', namespace='CELERY')

# Découverte automatique des tâches
app.autodiscover_tasks()

# Configuration des tâches périodiques
app.conf.beat_schedule = {
    'sync-wallets-every-2-minutes': {
        'task': 'core.tasks.sync_wallet_balances',
        'schedule': 120.0,  # 2 minutes
    },
}

app.conf.timezone = 'UTC'

@app.task(bind=True)
def debug_task(self):
    print(f'Request: {self.request!r}')