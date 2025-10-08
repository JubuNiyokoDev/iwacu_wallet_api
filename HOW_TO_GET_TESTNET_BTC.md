# 🪙 Comment Obtenir des Bitcoin Testnet

## 🎯 Problème

Vous voyez cette erreur:
```
[BTC] Real balance: 0.0 BTC, Requested: 0.00000100 BTC
Bad Request: /api/wallets/send/
```

**Cause:** Votre wallet Bitcoin n'a pas de fonds sur le testnet. C'est normal - les wallets commencent vides!

---

## 💰 Solution: Utiliser un Bitcoin Testnet Faucet

Un "faucet" est un service gratuit qui donne des Bitcoin testnet pour tester votre application.

### 🚰 Faucets Recommandés

#### 1. **Mempool Testnet Faucet** (Recommandé)
- 🔗 URL: https://testnet-faucet.mempool.co/
- 💵 Montant: ~0.001 BTC testnet
- ⏱️ Délai: Instantané
- ✅ Pas de compte requis

#### 2. **Coinfaucet**
- 🔗 URL: https://coinfaucet.eu/en/btc-testnet/
- 💵 Montant: Variable
- ⏱️ Délai: Quelques minutes

#### 3. **Bitcoin Testnet Sandbox**
- 🔗 URL: https://bitcoinfaucet.uo1.net/
- 💵 Montant: ~0.01 BTC testnet
- ⏱️ Délai: Variable

---

## 📋 Étapes pour Obtenir des BTC Testnet

### Méthode 1: Via l'API (Recommandé)

1. **Obtenir votre adresse Bitcoin testnet:**

```bash
curl -X GET http://localhost:8000/api/wallets/ \
  -H "Authorization: Bearer YOUR_TOKEN"
```

Réponse:
```json
{
  "wallets": [
    {
      "currency": "BTC",
      "address": "tb1qcf9p8sqc38kspy6xmgg3eglclf28xa5wc3tqvj",
      "balance": "0.00000000"
    }
  ]
}
```

2. **Copier l'adresse** (commence par `tb1` pour testnet)

3. **Aller sur le faucet:**
   - Ouvrir https://testnet-faucet.mempool.co/
   - Coller votre adresse
   - Cliquer "Send"

4. **Attendre la confirmation** (1-10 minutes)

5. **Vérifier le solde:**

```bash
curl -X POST http://localhost:8000/api/wallets/sync-blockchain-balances/ \
  -H "Authorization: Bearer YOUR_TOKEN"
```

### Méthode 2: Via le Frontend Mobile

1. **Ouvrir l'app mobile**
2. **Aller dans Wallet BTC**
3. **Cliquer sur "Kwakira" (Receive)**
4. **Copier l'adresse** ou scanner le QR code
5. **Aller sur https://testnet-faucet.mempool.co/**
6. **Coller l'adresse et demander des BTC**
7. **Attendre 1-10 minutes**
8. **Rafraîchir le wallet** (pull to refresh)

---

## 🔍 Vérifier la Transaction

### Sur Blockchain Explorer:

1. **Mempool Testnet Explorer:**
   - https://mempool.space/testnet/address/VOTRE_ADRESSE
   
2. **Blockstream Testnet Explorer:**
   - https://blockstream.info/testnet/address/VOTRE_ADRESSE

### Exemple:
```
https://mempool.space/testnet/address/tb1qcf9p8sqc38kspy6xmgg3eglclf28xa5wc3tqvj
```

Vous verrez:
- ✅ Transactions reçues
- ✅ Solde actuel
- ✅ Confirmations

---

## ⏱️ Combien de Temps?

| Étape | Temps |
|-------|-------|
| Demander au faucet | Instantané |
| Transaction apparaît | 1-2 minutes |
| 1ère confirmation | 10-20 minutes |
| Utilisable dans l'app | Après 1 confirmation |

---

## 🧪 Tester l'Envoi

Une fois que vous avez des BTC testnet:

```bash
curl -X POST http://localhost:8000/api/wallets/send/ \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "currency": "BTC",
    "amount": "0.00001",
    "to_address": "tb1qw508d6qejxtdg4y5r3zarvary0c5xw7kxpjzsx",
    "memo": "Test transaction"
  }'
```

**Note:** Gardez toujours un peu de BTC pour les fees!

---

## 💡 Conseils

### 1. **Montant Minimum**
- Minimum recommandé: 0.0001 BTC
- Fees typiques: 0.00001 - 0.0001 BTC

### 2. **Garder des Fonds**
- Ne pas envoyer tout le solde
- Garder au moins 0.0001 BTC pour les fees

### 3. **Tester d'Abord**
- Commencer avec de petits montants
- Vérifier sur blockchain explorer
- Confirmer la réception avant d'envoyer plus

### 4. **Faucets Multiples**
- Si un faucet est vide, essayer un autre
- Certains ont des limites quotidiennes
- Vous pouvez utiliser plusieurs faucets

---

## 🔧 Automatiser (Optionnel)

Pour les développeurs qui testent souvent:

```python
# Script Python pour demander automatiquement des BTC testnet
import requests

def request_testnet_btc(address):
    """Demander des BTC testnet depuis un faucet"""
    # Note: Ceci est un exemple, vérifier l'API du faucet
    url = "https://testnet-faucet.mempool.co/api/request"
    data = {"address": address}
    response = requests.post(url, json=data)
    return response.json()

# Utilisation
address = "tb1qcf9p8sqc38kspy6xmgg3eglclf28xa5wc3tqvj"
result = request_testnet_btc(address)
print(f"Transaction ID: {result.get('txid')}")
```

---

## 📊 Exemple Complet

### Scénario: Premier Envoi BTC

```bash
# 1. Créer wallet BTC
curl -X POST http://localhost:8000/api/wallets/ \
  -H "Authorization: Bearer TOKEN" \
  -d '{"currency": "BTC"}'

# Réponse: address = "tb1q..."

# 2. Obtenir BTC testnet
# Aller sur https://testnet-faucet.mempool.co/
# Coller l'adresse, cliquer "Send"

# 3. Attendre 10 minutes...

# 4. Synchroniser le solde
curl -X POST http://localhost:8000/api/wallets/sync-blockchain-balances/ \
  -H "Authorization: Bearer TOKEN"

# 5. Vérifier le solde
curl -X GET http://localhost:8000/api/wallets/ \
  -H "Authorization: Bearer TOKEN"

# Réponse: balance = "0.00100000" ✅

# 6. Envoyer BTC
curl -X POST http://localhost:8000/api/wallets/send/ \
  -H "Authorization: Bearer TOKEN" \
  -d '{
    "currency": "BTC",
    "amount": "0.00001",
    "to_address": "tb1q...",
    "memo": "Test"
  }'

# Réponse: txid = "abc123..." ✅
```

---

## ❓ FAQ

### Q: Pourquoi mon solde est toujours 0?
**R:** Attendez 1-2 confirmations (10-20 minutes) puis synchronisez le wallet.

### Q: Le faucet dit "Empty"?
**R:** Essayez un autre faucet de la liste ci-dessus.

### Q: Combien de BTC testnet puis-je obtenir?
**R:** Généralement 0.001 - 0.01 BTC par demande, suffisant pour plusieurs tests.

### Q: Les BTC testnet ont-ils une valeur réelle?
**R:** Non! C'est uniquement pour tester. Valeur = 0$.

### Q: Puis-je envoyer des BTC testnet vers mainnet?
**R:** Non, ce sont des réseaux séparés. Testnet ≠ Mainnet.

---

## 🎉 Résultat Final

Après avoir suivi ces étapes:
- ✅ Wallet BTC avec des fonds
- ✅ Peut envoyer des transactions
- ✅ Peut recevoir des transactions
- ✅ Historique complet des transactions
- ✅ Notifications en temps réel

---

Bon test! 🚀