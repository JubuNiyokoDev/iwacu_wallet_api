# 🪙 IwacuTech Wallet API

API complète pour wallet crypto multi-devises avec support Bitcoin Testnet (BCT), Franc Burundais (FBU) et USDT Testnet.

## 🚀 Fonctionnalités

### 🔐 Authentification
- ✅ Inscription avec email et mot de passe
- ✅ Vérification email obligatoire
- ✅ Authentification biométrique
- ✅ Gestion des tentatives de connexion
- ✅ Tokens d'authentification sécurisés

### 💰 Gestion des Wallets
- ✅ Support multi-devises (BCT, FBU, USDT)
- ✅ Génération d'adresses Bitcoin testnet
- ✅ Gestion des UTXO (Unspent Transaction Outputs)
- ✅ Chiffrement des clés privées
- ✅ Mise à jour automatique des soldes

### 💸 Transactions
- ✅ Envoi de cryptomonnaies
- ✅ Réception avec suivi blockchain
- ✅ Échange entre devises en temps réel
- ✅ Historique complet des transactions
- ✅ Gestion des frais de transaction

### 🔄 Échanges
- ✅ Taux de change en temps réel
- ✅ Échange instantané FBU ↔ BCT ↔ USDT
- ✅ Historique des échanges
- ✅ Calcul automatique des montants

## 📋 Prérequis

- Python 3.8+
- Django 4.2+
- PostgreSQL (optionnel, SQLite par défaut)
- Redis (pour Celery)

## 🛠️ Installation

1. **Cloner le projet**
```bash
git clone <repository-url>
cd iwacutechapi
```

2. **Installer les dépendances**
```bash
pip install -r requirements.txt
```

3. **Configuration**
```bash
# Copier le fichier .env et ajuster les variables
cp .env.example .env
```

4. **Migrations**
```bash
python manage.py makemigrations
python manage.py migrate
```

5. **Démarrer le serveur**
```bash
python start_server.py
```

## 🌐 Endpoints API

### 🔐 Authentification (`/api/auth/`)

| Méthode | Endpoint | Description |
|---------|----------|-------------|
| POST | `/register/` | Inscription utilisateur |
| POST | `/login/` | Connexion |
| POST | `/logout/` | Déconnexion |
| GET | `/profile/` | Profil utilisateur |
| GET | `/verify-email/<token>/` | Vérification email |
| POST | `/setup-biometric/` | Configuration biométrique |
| POST | `/biometric-login/` | Connexion biométrique |

### 💰 Wallets (`/api/wallets/`)

| Méthode | Endpoint | Description |
|---------|----------|-------------|
| GET | `/` | Liste des wallets |
| POST | `/` | Créer un wallet |
| GET | `/balance/` | Solde total |
| GET | `/exchange-rates/` | Taux de change |
| POST | `/send/` | Envoyer crypto |
| GET | `/<id>/` | Détails wallet |
| POST | `/<id>/refresh/` | Actualiser solde |
| GET | `/<id>/utxos/` | UTXO du wallet |

### 💸 Transactions (`/api/transactions/`)

| Méthode | Endpoint | Description |
|---------|----------|-------------|
| GET | `/` | Liste transactions |
| GET | `/recent/` | Transactions récentes |
| GET | `/stats/` | Statistiques |
| POST | `/exchange/` | Créer échange |
| GET | `/exchange/history/` | Historique échanges |
| GET | `/<id>/` | Détails transaction |
| POST | `/<id>/cancel/` | Annuler transaction |
| POST | `/check-status/<txid>/` | Vérifier statut |

## 📝 Exemples d'utilisation

### 1. Inscription
```bash
curl -X POST http://localhost:8000/api/auth/register/ \
  -H "Content-Type: application/json" \
  -d '{
    "email": "user@example.com",
    "username": "username",
    "password": "SecurePassword123!",
    "password_confirm": "SecurePassword123!"
  }'
```

### 2. Connexion
```bash
curl -X POST http://localhost:8000/api/auth/login/ \
  -H "Content-Type: application/json" \
  -d '{
    "email": "user@example.com",
    "password": "SecurePassword123!"
  }'
```

### 3. Créer un wallet Bitcoin
```bash
curl -X POST http://localhost:8000/api/wallets/ \
  -H "Authorization: Token YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"currency": "BCT"}'
```

### 4. Échange FBU → BCT
```bash
curl -X POST http://localhost:8000/api/transactions/exchange/ \
  -H "Authorization: Token YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "from_currency": "FBU",
    "to_currency": "BCT",
    "amount": "1000000"
  }'
```

## 🧪 Tests avec Postman

Importez le fichier `postman_tests.json` dans Postman pour tester tous les endpoints.

Variables d'environnement Postman :
- `base_url`: `http://localhost:8000`
- `auth_token`: Token obtenu lors de la connexion

## 🔧 Configuration avancée

### Variables d'environnement (.env)
```env
SECRET_KEY=your-secret-key
DEBUG=True
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_HOST_USER=your-email@gmail.com
EMAIL_HOST_PASSWORD=your-app-password
```

### Base de données PostgreSQL
```python
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': 'iwacutech_wallet',
        'USER': 'postgres',
        'PASSWORD': 'password',
        'HOST': 'localhost',
        'PORT': '5432',
    }
}
```

## 🔒 Sécurité

- ✅ Chiffrement des clés privées
- ✅ Validation des adresses Bitcoin
- ✅ Authentification par token
- ✅ Vérification email obligatoire
- ✅ Gestion des tentatives de connexion
- ✅ Support biométrique

## 🌍 Localisation Kirundi

L'API utilise des messages en kirundi pour une meilleure expérience utilisateur :

- `Amabanga ntabwo ahwanye` - Les mots de passe ne correspondent pas
- `Amafaranga ntahagije` - Solde insuffisant
- `Wallet yarakozwe neza` - Wallet créé avec succès
- `Winjiye neza` - Connexion réussie

## 📊 Architecture UTXO

L'API implémente correctement le modèle UTXO pour Bitcoin :

1. **Pas de création de valeur** - Chaque transaction doit utiliser des UTXO existants
2. **Traçabilité complète** - Chaque bitcoin a une origine dans la blockchain
3. **Gestion des entrées/sorties** - Transactions avec inputs et outputs
4. **Prévention double dépense** - UTXO marqués comme dépensés

---

## ⚠️ IMPORTANT: Configuration des Pools de Liquidité

### Pour les Swaps FBU ↔ Crypto

Les swaps utilisent des **pools de liquidité avec de VRAIS crypto**. Vous devez:

1. **Créer un utilisateur pool** (admin):
```bash
python manage.py createsuperuser --username pool --email pool@iwacuwallet.com
```

2. **Créer des wallets pour le pool**:
```python
# Dans Django shell
from accounts.models import User
from wallet.models import Wallet
from core.services.blockchain_service import BlockchainService

pool_user = User.objects.get(username='pool')

# Créer wallet BTC pour le pool
btc_data = BlockchainService.create_wallet_address('BTC', pool_user.id)
btc_wallet = Wallet.objects.create(
    user=pool_user,
    currency='BTC',
    address=btc_data['address'],
    private_key_encrypted=btc_data['private_key_encrypted'],
    public_key=btc_data['public_key'],
    network='testnet'
)
```

3. **Alimenter le pool avec de vrais fonds testnet**:
   - BTC testnet: https://testnet-faucet.mempool.co/
   - Envoyer au moins 0.1 BTC testnet à l'adresse du pool

4. **Mettre à jour le solde du pool**:
```python
from wallet.models import LiquidityPool
from decimal import Decimal

pool = LiquidityPool.objects.create(
    currency='BTC',
    balance=Decimal('0.1')  # Montant réel reçu
)
```

### Vérification
```bash
# Vérifier le statut des pools
curl -H "Authorization: Bearer <token>" http://localhost:8000/api/transactions/pool-status/
```

---

## 🚀 Déploiement

### Production avec Gunicorn
```bash
gunicorn iwacutechapi.wsgi:application --bind 0.0.0.0:8000
```

### Docker
```dockerfile
FROM python:3.11
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
EXPOSE 8000
CMD ["gunicorn", "iwacutechapi.wsgi:application", "--bind", "0.0.0.0:8000"]
```

## 📞 Support

Pour toute question ou problème :
- 📧 Email: support@iwacutech.com
- 🐛 Issues: GitHub Issues
- 📚 Documentation: `/api/docs/` (quand activée)

## 📄 Licence

MIT License - Voir le fichier LICENSE pour plus de détails.

---

**IwacuTech Wallet API** - Solution complète pour wallet crypto multi-devises 🇧🇮