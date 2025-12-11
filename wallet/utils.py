"""
Utility functions pour le wallet
"""
from decimal import Decimal
from typing import Tuple, Optional, Dict, Any
from django.contrib.auth import get_user_model

User = get_user_model()


def parse_recipient(recipient: str, currency: str, request_user) -> Tuple[Optional[str], Optional[Decimal], Optional[str], Dict[str, Any]]:
    """
    Parse le recipient et retourne (address, amount, memo, metadata)
    
    Formats supportés:
    - Adresse directe: "bc1q..." -> (address, None, None, {})
    - BIP21 URI: "bitcoin:address?amount=X&label=Y&message=Z" -> (address, amount, message, {})
    - Invoice: "invoice:uuid" ou juste "uuid" -> (address, amount, memo, {invoice_id, invoice})
    - Username: "@username" ou "username" -> (address, None, None, {user_id, username})
    
    Returns:
        Tuple[address, amount, memo, metadata]
    """
    from wallet.models import Wallet, Invoice
    import uuid as uuid_lib
    from urllib.parse import urlparse, parse_qs
    
    recipient = recipient.strip()
    metadata = {}
    
    # 0. Check si c'est un BIP21 URI (bitcoin:address?params ou btc:address?params)
    if ':' in recipient and any(recipient.lower().startswith(prefix) for prefix in ['bitcoin:', 'btc:', 'bct:']):
        try:
            # Parser le BIP21 URI
            # Format: bitcoin:address?amount=X&label=Y&message=Z
            parts = recipient.split(':', 1)
            if len(parts) == 2:
                address_and_params = parts[1]
                
                # Séparer l'adresse des paramètres
                if '?' in address_and_params:
                    address, params_str = address_and_params.split('?', 1)
                    # Parser les paramètres
                    params = parse_qs(params_str)
                    
                    # IMPORTANT: Vérifier si ce BIP21 correspond à un invoice existant
                    # Si oui, traiter comme invoice plutôt que BIP21
                    amount_str = params.get('amount', [None])[0]
                    if amount_str:
                        try:
                            amount_decimal = Decimal(amount_str)
                            # Chercher un invoice avec cette adresse et ce montant
                            invoice = Invoice.objects.filter(
                                wallet__address=address.strip(),
                                amount=amount_decimal,
                                currency=currency,
                                status='PENDING'
                            ).first()
                            
                            if invoice and not invoice.is_expired():
                                # C'est un invoice ! Retourner comme invoice
                                metadata['invoice_id'] = str(invoice.id)
                                metadata['invoice'] = invoice
                                metadata['type'] = 'invoice'
                                metadata['from_bip21'] = True  # Indique qu'il vient d'un BIP21
                                
                                return (invoice.wallet.address, invoice.amount, invoice.message or '', metadata)
                        except (ValueError, Invoice.DoesNotExist):
                            pass
                    
                    # Pas un invoice, continuer avec BIP21 normal
                    # Extraire le montant
                    amount = None
                    if 'amount' in params:
                        try:
                            amount = Decimal(params['amount'][0])
                        except (ValueError, IndexError):
                            pass
                    
                    # Extraire le message/memo
                    memo = ''
                    if 'message' in params:
                        memo = params['message'][0]
                    elif 'label' in params:
                        memo = params['label'][0]
                    
                    metadata['type'] = 'bip21'
                    metadata['original_uri'] = recipient
                    
                    return (address.strip(), amount, memo, metadata)
                else:
                    # Pas de paramètres, juste l'adresse
                    address = address_and_params.strip()
                    metadata['type'] = 'address'
                    return (address, None, '', metadata)
        except Exception as e:
            # Si le parsing échoue, continuer avec les autres méthodes
            pass
    
    # 1. Check si c'est explicitement un Invoice (format: invoice:uuid)
    if recipient.startswith('invoice:'):
        invoice_id = recipient.replace('invoice:', '').strip()
        try:
            invoice = Invoice.objects.get(id=invoice_id)
            
            if invoice.status != 'PENDING':
                raise ValueError(f"Invoice ntabwo iri PENDING (status: {invoice.status})")
            
            if invoice.currency != currency:
                raise ValueError(f"Invoice est en {invoice.currency}, pas en {currency}")
            
            if invoice.is_expired():
                raise ValueError("Invoice yarangiye (expired)")
            
            metadata['invoice_id'] = str(invoice.id)
            metadata['invoice'] = invoice
            metadata['type'] = 'invoice'
            
            return (invoice.wallet.address, invoice.amount, invoice.message or '', metadata)
        except Invoice.DoesNotExist:
            raise ValueError(f"Invoice {invoice_id} ntiboneka")
    
    # 2. Check si c'est un UUID valide (peut être un invoice)
    is_valid_uuid = False
    try:
        uuid_lib.UUID(recipient)
        is_valid_uuid = True
    except (ValueError, AttributeError):
        pass
    
    if is_valid_uuid:
        # Essayer de trouver un invoice avec cet ID
        try:
            invoice = Invoice.objects.get(id=recipient)
            
            # Vérifier le statut
            if invoice.status != 'PENDING':
                raise ValueError(f"Invoice ntabwo iri PENDING (status: {invoice.status})")
            
            # Vérifier la devise
            if invoice.currency != currency:
                raise ValueError(f"Invoice est en {invoice.currency}, pas en {currency}")
            
            # Vérifier l'expiration
            if invoice.is_expired():
                raise ValueError("Invoice yarangiye (expired)")
            
            metadata['invoice_id'] = str(invoice.id)
            metadata['invoice'] = invoice
            metadata['type'] = 'invoice'
            
            return (invoice.wallet.address, invoice.amount, invoice.message or '', metadata)
        except Invoice.DoesNotExist:
            # Ce n'est pas un invoice, peut-être une adresse ou autre chose
            # On continue la vérification
            pass
    
    # 3. Check si c'est un username (format: @username ou username)
    if recipient.startswith('@'):
        username = recipient[1:].strip()
    elif not any(char in recipient for char in ['-', ':', '1', '0x']) and len(recipient) < 30 and not is_valid_uuid:
        # Probablement un username (pas d'adresse crypto, pas d'UUID)
        username = recipient
    else:
        # C'est une adresse directe
        metadata['type'] = 'address'
        return (recipient, None, '', metadata)
    
    # Chercher l'utilisateur par username
    try:
        user = User.objects.get(username=username)
        
        # Récupérer le wallet de cet utilisateur pour cette devise
        try:
            wallet = Wallet.objects.get(user=user, currency=currency, is_active=True)
            
            metadata['user_id'] = str(user.id)
            metadata['username'] = user.username
            metadata['type'] = 'username'
            
            return (wallet.address, None, f'Envoi à @{username}', metadata)
        except Wallet.DoesNotExist:
            raise ValueError(f"@{username} nta wallet ya {currency} afite")
    except User.DoesNotExist:
        raise ValueError(f"Utilisateur @{username} ntiboneka")