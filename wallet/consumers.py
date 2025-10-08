import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.contrib.auth import get_user_model

User = get_user_model()

class WalletConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.user_id = self.scope['url_route']['kwargs']['user_id']
        self.room_group_name = f'wallet_{self.user_id}'
        
        # Rejoindre le groupe
        await self.channel_layer.group_add(
            self.room_group_name,
            self.channel_name
        )
        
        await self.accept()
        
        # Envoyer message de connexion
        await self.send(text_data=json.dumps({
            'type': 'connection_established',
            'message': 'WebSocket connecté'
        }))

    async def disconnect(self, close_code):
        # Quitter le groupe
        await self.channel_layer.group_discard(
            self.room_group_name,
            self.channel_name
        )

    async def receive(self, text_data):
        try:
            text_data_json = json.loads(text_data)
            message_type = text_data_json.get('type')
            
            if message_type == 'ping':
                await self.send(text_data=json.dumps({
                    'type': 'pong',
                    'timestamp': text_data_json.get('timestamp')
                }))
                
        except json.JSONDecodeError:
            pass

    # Handlers pour les différents types de messages
    async def transaction_update(self, event):
        """Envoyer mise à jour de transaction"""
        await self.send(text_data=json.dumps({
            'type': 'transaction_update',
            'transaction_id': event['transaction_id'],
            'status': event['status'],
            'message': event.get('message', '')
        }))

    async def balance_update(self, event):
        """Envoyer mise à jour de solde"""
        await self.send(text_data=json.dumps({
            'type': 'balance_update',
            'wallet_id': event['wallet_id'],
            'currency': event['currency'],
            'new_balance': event['new_balance'],
            'old_balance': event.get('old_balance', '0')
        }))

    async def new_transaction(self, event):
        """Notifier nouvelle transaction"""
        await self.send(text_data=json.dumps({
            'type': 'new_transaction',
            'transaction_id': event['transaction_id'],
            'amount': event['amount'],
            'currency': event['currency'],
            'transaction_type': event['transaction_type']
        }))