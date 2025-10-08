from django.urls import re_path
from . import consumers

websocket_urlpatterns = [
    re_path(r'ws/wallet/(?P<user_id>\w+)/$', consumers.WalletConsumer.as_asgi()),
]