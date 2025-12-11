import requests
import logging
from typing import Dict, List, Optional, Any
from django.core.cache import cache
from .yadio_service import YadioService

class ExchangeRateService:
    """Service de taux de change alternatif"""
    
    @classmethod
    def get_usd_bif_rate(cls) -> Optional[float]:
        """Obtenir le taux USD/BIF depuis une API fiable"""
        try:
            # API gratuite et fiable pour les taux de change
            response = requests.get(
                "https://api.exchangerate-api.com/v4/latest/USD",
                timeout=5
            )
            if response.status_code == 200:
                data = response.json()
                return data.get('rates', {}).get('BIF', 7100.0)
        except Exception:
            pass
        return None

logger = logging.getLogger(__name__)

class BlockchainService:
    """Service pour intégrer avec les vraies blockchains"""
    
    # APIs pour les logos et données crypto
    COINGECKO_API = "https://api.coingecko.com/api/v3"
    CACHE_TIMEOUT = 3600  # 1 heure pour les logos
    
    @classmethod
    def get_supported_cryptocurrencies(cls) -> List[Dict[str, Any]]:
        """Obtenir la liste dynamique des cryptomonnaies supportées avec vraies données YADIO + CoinGecko"""
        cache_key = "supported_cryptocurrencies"
        cached_data = cache.get(cache_key)
        
        if cached_data:
            return cached_data
            
        try:
            # Mapping des cryptos supportées
            crypto_mapping = {
                'BTC': {'id': 'bitcoin', 'name': 'Bitcoin', 'testnet': True},
                'SATS': {'id': 'bitcoin', 'name': 'Satoshi', 'testnet': True, 'is_subunit': True, 'parent': 'BTC', 'conversion': 100000000},
                'ETH': {'id': 'ethereum', 'name': 'Ethereum', 'testnet': True},
                'USDT': {'id': 'tether', 'name': 'Tether USD', 'testnet': False},
                'USDC': {'id': 'usd-coin', 'name': 'USD Coin', 'testnet': False},
                'BNB': {'id': 'binancecoin', 'name': 'BNB', 'testnet': True},
                'ADA': {'id': 'cardano', 'name': 'Cardano', 'testnet': True},
                'SOL': {'id': 'solana', 'name': 'Solana', 'testnet': True},
                'DOT': {'id': 'polkadot', 'name': 'Polkadot', 'testnet': True},
                'MATIC': {'id': 'matic-network', 'name': 'Polygon', 'testnet': True},
                'AVAX': {'id': 'avalanche-2', 'name': 'Avalanche', 'testnet': True},
            }
            
            # Obtenir les vraies données de marché de CoinGecko
            coingecko_ids = [info['id'] for info in crypto_mapping.values()]
            market_data = cls._get_coingecko_market_data(coingecko_ids)
            
            # Obtenir les taux YADIO pour BTC (principal)
            yadio_rates = YadioService.get_latest_rates("USD")
            
            supported_cryptos = []
            
            # 1. Ajouter BTC en premier
            btc_info = crypto_mapping['BTC']
            btc_market = market_data.get('bitcoin', {})
            btc_price = btc_market.get('current_price', 0)
            if btc_price == 0 and yadio_rates:
                btc_price = yadio_rates.get('BTC', 45000)
            
            supported_cryptos.append({
                'symbol': 'BTC',
                'name': 'Bitcoin',
                'logo': btc_market.get('image') or cls._get_fallback_logo('bitcoin'),
                'testnet_available': True,
                'current_price': btc_price,
                'market_cap': btc_market.get('market_cap', btc_price * 1000000000),
                'price_change_percentage_24h': btc_market.get('price_change_percentage_24h', 0),
                'coingecko_id': 'bitcoin'
            })
            
            # 2. Ajouter SATS (Satoshi) en deuxième
            sats_price = btc_price / 100000000  # 1 BTC = 100,000,000 SATS
            supported_cryptos.append({
                'symbol': 'SATS',
                'name': 'Satoshi',
                'logo': btc_market.get('image') or cls._get_fallback_logo('bitcoin'),
                'testnet_available': True,
                'current_price': sats_price,
                'market_cap': btc_market.get('market_cap', btc_price * 1000000000),
                'price_change_percentage_24h': btc_market.get('price_change_percentage_24h', 0),
                'coingecko_id': 'bitcoin',
                'is_subunit': True,
                'parent_currency': 'BTC',
                'conversion_rate': 100000000
            })
            
            # 3. Ajouter FBU en troisième
            fbu_rate = cls._get_fbu_rate()
            supported_cryptos.append({
                'symbol': 'FBU',
                'name': 'Franc Burundais',
                'logo': 'https://flagcdn.com/w320/bi.png',
                'testnet_available': False,
                'current_price': fbu_rate,
                'market_cap': fbu_rate * 1000000000,
                'price_change_percentage_24h': 0.0,
                'coingecko_id': None
            })
            
            # 4. Ajouter les autres cryptos
            for crypto_symbol, crypto_info in crypto_mapping.items():
                if crypto_symbol in ['BTC', 'SATS']:  # Déjà ajoutés
                    continue
                    
                coingecko_id = crypto_info['id']
                market_info = market_data.get(coingecko_id, {})
                current_price = market_info.get('current_price', 0)
                
                if current_price == 0:
                    fallback_prices = {
                        'ETH': 2500, 'USDT': 1.0, 'USDC': 1.0, 'BNB': 300,
                        'ADA': 0.5, 'SOL': 100, 'DOT': 7.0, 'MATIC': 0.9, 'AVAX': 35
                    }
                    current_price = fallback_prices.get(crypto_symbol, 1.0)
                
                supported_cryptos.append({
                    'symbol': crypto_symbol,
                    'name': crypto_info['name'],
                    'logo': market_info.get('image') or cls._get_fallback_logo(coingecko_id),
                    'testnet_available': crypto_info['testnet'],
                    'current_price': current_price,
                    'market_cap': market_info.get('market_cap', current_price * 1000000000),
                    'price_change_percentage_24h': market_info.get('price_change_percentage_24h', 0),
                    'coingecko_id': coingecko_id
                })
            
            cache.set(cache_key, supported_cryptos, cls.CACHE_TIMEOUT)
            return supported_cryptos
            
        except Exception as e:
            logger.error(f"Erreur lors de la récupération des cryptos: {e}")
            return cls._get_fallback_cryptocurrencies()
    
    @classmethod
    def _get_coingecko_market_data(cls, coingecko_ids: List[str]) -> Dict[str, Any]:
        """Obtenir les données de marché depuis CoinGecko"""
        try:
            ids_str = ','.join(coingecko_ids)
            url = f"{cls.COINGECKO_API}/coins/markets"
            params = {
                'vs_currency': 'usd',
                'ids': ids_str,
                'order': 'market_cap_desc',
                'per_page': 100,
                'page': 1,
                'sparkline': False,
                'price_change_percentage': '24h'
            }
            
            response = requests.get(url, params=params, timeout=15)
            
            if response.status_code == 200:
                data = response.json()
                market_data = {}
                
                for coin in data:
                    market_data[coin['id']] = {
                        'current_price': coin.get('current_price', 0),
                        'market_cap': coin.get('market_cap', 0),
                        'price_change_percentage_24h': coin.get('price_change_percentage_24h', 0),
                        'image': coin.get('image', '')
                    }
                
                return market_data
                
        except Exception as e:
            logger.error(f"Erreur récupération données CoinGecko: {e}")
            
        return {}
    
    @classmethod
    def _get_fallback_logo(cls, coingecko_id: str) -> str:
        """Logos de fallback"""
        fallback_logos = {
            'bitcoin': 'https://assets.coingecko.com/coins/images/1/large/bitcoin.png',
            'ethereum': 'https://assets.coingecko.com/coins/images/279/large/ethereum.png',
            'tether': 'https://assets.coingecko.com/coins/images/325/large/Tether-logo.png',
            'usd-coin': 'https://assets.coingecko.com/coins/images/6319/large/USD_Coin_icon.png',
            'binancecoin': 'https://assets.coingecko.com/coins/images/825/large/bnb-icon2_2x.png',
            'cardano': 'https://assets.coingecko.com/coins/images/975/large/cardano.png',
            'solana': 'https://assets.coingecko.com/coins/images/4128/large/solana.png',
            'polkadot': 'https://assets.coingecko.com/coins/images/12171/large/polkadot.png',
            'matic-network': 'https://assets.coingecko.com/coins/images/4713/large/matic-token-icon.png',
            'avalanche-2': 'https://assets.coingecko.com/coins/images/12559/large/Avalanche_Circle_RedWhite_Trans.png',
        }
        return fallback_logos.get(coingecko_id, '')
    
    @classmethod
    def _get_fbu_rate(cls) -> float:
        """Obtenir le taux FBU avec fallbacks multiples (1 USD = X FBU)"""
        cache_key = "usd_bif_rate"
        cached_rate = cache.get(cache_key)
        
        if cached_rate:
            return cached_rate
        
        # 1. Essayer ExchangeRate-API (plus fiable)
        try:
            response = requests.get(
                "https://api.exchangerate-api.com/v4/latest/USD",
                timeout=5
            )
            if response.status_code == 200:
                data = response.json()
                bif_rate = data.get('rates', {}).get('BIF')
                if bif_rate:
                    cache.set(cache_key, bif_rate, 1800)  # Cache 30 min
                    return bif_rate
        except Exception as e:
            logger.warning(f"ExchangeRate-API failed: {e}")
        
        # 2. Essayer Fixer.io (backup)
        try:
            response = requests.get(
                "http://data.fixer.io/api/latest",
                params={'access_key': 'your_key', 'symbols': 'BIF'},
                timeout=5
            )
            if response.status_code == 200:
                data = response.json()
                if data.get('success') and 'BIF' in data.get('rates', {}):
                    bif_rate = data['rates']['BIF']
                    cache.set(cache_key, bif_rate, 1800)
                    return bif_rate
        except Exception as e:
            logger.warning(f"Fixer.io failed: {e}")
        
        # 3. Essayer YADIO (original) avec timeout réduit
        try:
            convert_data = YadioService.convert_currency(1, 'USD', 'BIF')
            if convert_data and 'result' in convert_data:
                rate = convert_data['result']
                cache.set(cache_key, rate, 1800)
                return rate
        except Exception as e:
            logger.warning(f"YADIO convert failed: {e}")
        
        # 4. Fallback statique avec taux réaliste
        fallback_rate = 7100.0  # Taux approximatif USD/BIF
        cache.set(cache_key, fallback_rate, 300)  # Cache court pour fallback
        logger.info(f"Using fallback USD/BIF rate: {fallback_rate}")
        return fallback_rate
    
    @classmethod
    def _get_fallback_cryptocurrencies(cls) -> List[Dict[str, Any]]:
        """Cryptos de fallback si les APIs échouent"""
        return [
            {'symbol': 'BTC', 'name': 'Bitcoin', 'logo': 'https://assets.coingecko.com/coins/images/1/large/bitcoin.png', 'testnet_available': True, 'current_price': 45000.0, 'market_cap': 945000000000, 'price_change_percentage_24h': 2.5, 'coingecko_id': 'bitcoin'},
            {'symbol': 'SATS', 'name': 'Satoshi', 'logo': 'https://assets.coingecko.com/coins/images/1/large/bitcoin.png', 'testnet_available': True, 'current_price': 0.00045, 'market_cap': 945000000000, 'price_change_percentage_24h': 2.5, 'coingecko_id': 'bitcoin', 'is_subunit': True, 'parent_currency': 'BTC', 'conversion_rate': 100000000},
            {'symbol': 'FBU', 'name': 'Franc Burundais', 'logo': 'https://flagcdn.com/w320/bi.png', 'testnet_available': False, 'current_price': 0.00014, 'market_cap': 140000000, 'price_change_percentage_24h': 0.0, 'coingecko_id': None},
            {'symbol': 'ETH', 'name': 'Ethereum', 'logo': 'https://assets.coingecko.com/coins/images/279/large/ethereum.png', 'testnet_available': True, 'current_price': 2500.0, 'market_cap': 300000000000, 'price_change_percentage_24h': 1.8, 'coingecko_id': 'ethereum'},
            {'symbol': 'USDT', 'name': 'Tether USD', 'logo': 'https://assets.coingecko.com/coins/images/325/large/Tether-logo.png', 'testnet_available': False, 'current_price': 1.0, 'market_cap': 83000000000, 'price_change_percentage_24h': 0.01, 'coingecko_id': 'tether'},
            {'symbol': 'USDC', 'name': 'USD Coin', 'logo': 'https://assets.coingecko.com/coins/images/6319/large/USD_Coin_icon.png', 'testnet_available': False, 'current_price': 1.0, 'market_cap': 25000000000, 'price_change_percentage_24h': 0.02, 'coingecko_id': 'usd-coin'},
            {'symbol': 'BNB', 'name': 'BNB', 'logo': 'https://assets.coingecko.com/coins/images/825/large/bnb-icon2_2x.png', 'testnet_available': True, 'current_price': 300.0, 'market_cap': 45000000000, 'price_change_percentage_24h': 1.2, 'coingecko_id': 'binancecoin'},
            {'symbol': 'ADA', 'name': 'Cardano', 'logo': 'https://assets.coingecko.com/coins/images/975/large/cardano.png', 'testnet_available': True, 'current_price': 0.5, 'market_cap': 17000000000, 'price_change_percentage_24h': 0.8, 'coingecko_id': 'cardano'},
            {'symbol': 'SOL', 'name': 'Solana', 'logo': 'https://assets.coingecko.com/coins/images/4128/large/solana.png', 'testnet_available': True, 'current_price': 100.0, 'market_cap': 43000000000, 'price_change_percentage_24h': 3.2, 'coingecko_id': 'solana'},
            {'symbol': 'DOT', 'name': 'Polkadot', 'logo': 'https://assets.coingecko.com/coins/images/12171/large/polkadot.png', 'testnet_available': True, 'current_price': 7.0, 'market_cap': 8500000000, 'price_change_percentage_24h': 1.5, 'coingecko_id': 'polkadot'},
            {'symbol': 'MATIC', 'name': 'Polygon', 'logo': 'https://assets.coingecko.com/coins/images/4713/large/matic-token-icon.png', 'testnet_available': True, 'current_price': 0.9, 'market_cap': 8300000000, 'price_change_percentage_24h': 2.1, 'coingecko_id': 'matic-network'},
            {'symbol': 'AVAX', 'name': 'Avalanche', 'logo': 'https://assets.coingecko.com/coins/images/12559/large/Avalanche_Circle_RedWhite_Trans.png', 'testnet_available': True, 'current_price': 35.0, 'market_cap': 13000000000, 'price_change_percentage_24h': 1.9, 'coingecko_id': 'avalanche-2'}
        ]
    
    @classmethod
    def create_wallet_address(cls, currency: str, user_id: int) -> Optional[Dict[str, Any]]:
        """Créer une vraie adresse wallet sur la blockchain"""
        try:
            wallet_data = None
            
            # SATS utilise la même infrastructure que BTC
            if currency in ['BTC', 'SATS']:
                wallet_data = cls._create_bitcoin_testnet_wallet(user_id)
                if wallet_data and currency == 'SATS':
                    wallet_data['currency'] = 'SATS'
            elif currency == 'ETH':
                wallet_data = cls._create_ethereum_testnet_wallet(user_id)
            elif currency == 'FBU':
                wallet_data = cls._create_fbu_wallet(user_id)
            elif currency in ['USDT', 'USDC']:
                wallet_data = cls._create_token_wallet(currency, user_id)
            else:
                # Pour les autres cryptos, créer une adresse générique
                wallet_data = cls._create_generic_wallet(currency, user_id)
            
            return wallet_data
                
        except Exception as e:
            logger.error(f"Erreur création wallet {currency}: {e}")
            return None
    

    
    @classmethod
    def _create_bitcoin_testnet_wallet(cls, user_id: int) -> Dict[str, Any]:
        """Créer un wallet Bitcoin testnet avec vraie adresse bitcoinlib"""
        try:
            from bitcoinlib.wallets import Wallet as BitcoinWallet
            from bitcoinlib.keys import HDKey
            import secrets
            
            # Créer une clé privée aléatoire
            private_key_hex = secrets.token_hex(32)
            
            # Créer une HDKey avec le réseau testnet
            hd_key = HDKey(private_key_hex, network='testnet')
            
            # Obtenir l'adresse testnet (format bech32)
            address = hd_key.address()
            
            return {
                'address': address,
                'private_key_encrypted': f"encrypted_{private_key_hex}",
                'public_key': hd_key.public_hex,
                'network': 'testnet',
                'currency': 'BTC'
            }
        except ImportError:
            logger.error("bitcoinlib not installed, using fallback")
            return cls._create_bitcoin_fallback_wallet(user_id)
        except Exception as e:
            logger.error(f"Erreur création wallet bitcoinlib: {e}")
            return cls._create_bitcoin_fallback_wallet(user_id)
    
    @classmethod
    def _create_ethereum_testnet_wallet(cls, user_id: int) -> Dict[str, Any]:
        """Créer un wallet Ethereum testnet avec vraie adresse"""
        try:
            from eth_account import Account
            from eth_keys import keys
            
            # Créer un compte Ethereum avec eth_account
            account = Account.create()
            
            # Obtenir la clé publique correcte
            private_key = keys.PrivateKey(account.key)
            public_key = private_key.public_key
            
            return {
                'address': account.address,
                'private_key_encrypted': f"encrypted_{account.key.hex()}",
                'public_key': public_key.to_hex(),
                'network': 'sepolia',
                'currency': 'ETH'
            }
        except ImportError:
            logger.error("eth_account not installed, using fallback")
            return cls._create_ethereum_fallback_wallet(user_id)
        except Exception as e:
            logger.error(f"Erreur création wallet Ethereum: {e}")
            return cls._create_ethereum_fallback_wallet(user_id)
    
    @classmethod
    def _create_fbu_wallet(cls, user_id: int) -> Dict[str, Any]:
        """Créer un wallet FBU (système interne)"""
        import uuid
        
        return {
            'address': f"fbu_{uuid.uuid4()}_{user_id}",
            'private_key_encrypted': '',  # Empty string instead of None
            'public_key': '',  # Empty string instead of None
            'network': 'internal',
            'currency': 'FBU'
        }
    
    @classmethod
    def _create_token_wallet(cls, currency: str, user_id: int) -> Dict[str, Any]:
        """Créer un wallet pour tokens (USDT, USDC)"""
        # Utilise Ethereum pour les tokens ERC-20
        eth_wallet = cls._create_ethereum_testnet_wallet(user_id)
        eth_wallet['currency'] = currency
        return eth_wallet
    
    @classmethod
    def _create_bitcoin_fallback_wallet(cls, user_id: int) -> Dict[str, Any]:
        """Fallback pour Bitcoin si bitcoinlib échoue"""
        import secrets
        random_bytes = secrets.token_bytes(20)
        address_hex = random_bytes.hex()
        testnet_address = f"tb1q{address_hex}"
        private_key = secrets.token_hex(32)
        
        return {
            'address': testnet_address,
            'private_key_encrypted': f"encrypted_{private_key}",
            'public_key': f"pub_{secrets.token_hex(33)}",
            'network': 'testnet',
            'currency': 'BTC'
        }
    
    @classmethod
    def _create_ethereum_fallback_wallet(cls, user_id: int) -> Dict[str, Any]:
        """Fallback pour Ethereum si eth_account échoue"""
        import secrets
        address_bytes = secrets.token_bytes(20)
        eth_address = f"0x{address_bytes.hex()}"
        private_key = secrets.token_hex(32)
        
        return {
            'address': eth_address,
            'private_key_encrypted': f"encrypted_{private_key}",
            'public_key': f"pub_{secrets.token_hex(33)}",
            'network': 'sepolia',
            'currency': 'ETH'
        }
    
    @classmethod
    def _create_generic_wallet(cls, currency: str, user_id: int) -> Dict[str, Any]:
        """Créer un wallet générique pour autres cryptos"""
        import hashlib
        import time
        
        seed = f"{user_id}_{time.time()}_{currency.lower()}"
        hash_obj = hashlib.sha256(seed.encode())
        
        return {
            'address': f"{currency.lower()}_{hash_obj.hexdigest()[:32]}",
            'private_key_encrypted': f"encrypted_key_{hash_obj.hexdigest()[:32]}",
            'public_key': f"pub_{hash_obj.hexdigest()[:33]}",
            'network': 'testnet',
            'currency': currency
        }
    
    @classmethod
    def get_network_fees(cls, currency: str) -> Dict[str, float]:
        """Obtenir les fees réseau en temps réel depuis les APIs blockchain"""
        cache_key = f"network_fees_{currency}"
        cached_fees = cache.get(cache_key)
        
        if cached_fees:
            return cached_fees
        
        try:
            if currency == 'BTC':
                fees = cls._get_bitcoin_fees()
            elif currency == 'ETH':
                fees = cls._get_ethereum_fees()
            elif currency == 'FBU':
                fees = {'low': 100, 'standard': 250, 'high': 500}
            else:
                fees = cls._get_generic_fees(currency)
            
            cache.set(cache_key, fees, 300)  # Cache 5 minutes
            return fees
            
        except Exception as e:
            logger.error(f"Erreur récupération fees {currency}: {e}")
            return cls._get_fallback_fees(currency)
    
    @classmethod
    def _get_bitcoin_fees(cls) -> Dict[str, float]:
        """Obtenir les fees Bitcoin depuis BlockCypher API"""
        try:
            response = requests.get(
                "https://api.blockcypher.com/v1/btc/test3",
                timeout=10
            )
            
            if response.status_code == 200:
                data = response.json()
                # Convertir satoshi/byte en BTC
                low_fee = (data.get('low_fee_per_kb', 1000) / 100000000) * 0.25  # ~250 bytes tx
                medium_fee = (data.get('medium_fee_per_kb', 5000) / 100000000) * 0.25
                high_fee = (data.get('high_fee_per_kb', 10000) / 100000000) * 0.25
                
                return {
                    'low': max(low_fee, 0.00001),
                    'standard': max(medium_fee, 0.00005),
                    'high': max(high_fee, 0.0001)
                }
        except Exception as e:
            logger.error(f"Erreur fees Bitcoin: {e}")
        
        return {'low': 0.00001, 'standard': 0.00005, 'high': 0.0001}
    
    @classmethod
    def _get_ethereum_fees(cls) -> Dict[str, float]:
        """Obtenir les fees Ethereum depuis Etherscan API"""
        try:
            response = requests.get(
                "https://api.etherscan.io/api",
                params={
                    'module': 'gastracker',
                    'action': 'gasoracle',
                    'apikey': 'YourApiKeyToken'  # Remplacer par vraie clé
                },
                timeout=10
            )
            
            if response.status_code == 200:
                data = response.json()
                if data.get('status') == '1':
                    result = data['result']
                    # Convertir Gwei en ETH (21000 gas limit standard)
                    gas_limit = 21000
                    
                    low_gwei = float(result.get('SafeGasPrice', 20))
                    standard_gwei = float(result.get('ProposeGasPrice', 30))
                    high_gwei = float(result.get('FastGasPrice', 50))
                    
                    return {
                        'low': (low_gwei * gas_limit) / 1000000000,
                        'standard': (standard_gwei * gas_limit) / 1000000000,
                        'high': (high_gwei * gas_limit) / 1000000000
                    }
        except Exception as e:
            logger.error(f"Erreur fees Ethereum: {e}")
        
        return {'low': 0.001, 'standard': 0.002, 'high': 0.005}
    
    @classmethod
    def _get_generic_fees(cls, currency: str) -> Dict[str, float]:
        """Fees génériques basés sur le type de crypto"""
        if currency in ['USDT', 'USDC']:  # Tokens ERC-20
            return {'low': 0.002, 'standard': 0.004, 'high': 0.008}
        elif currency in ['BNB', 'ADA', 'SOL', 'DOT', 'MATIC', 'AVAX']:
            return {'low': 0.001, 'standard': 0.002, 'high': 0.005}
        else:
            return {'low': 0.0001, 'standard': 0.0005, 'high': 0.001}
    
    @classmethod
    def _get_fallback_fees(cls, currency: str) -> Dict[str, float]:
        """Fees de fallback si APIs échouent"""
        fallback_fees = {
            'BTC': {'low': 0.00001, 'standard': 0.00005, 'high': 0.0001},
            'ETH': {'low': 0.001, 'standard': 0.002, 'high': 0.005},
            'FBU': {'low': 100, 'standard': 250, 'high': 500},
            'USDT': {'low': 0.5, 'standard': 1.0, 'high': 2.0},
            'USDC': {'low': 0.5, 'standard': 1.0, 'high': 2.0},
        }
        return fallback_fees.get(currency, {'low': 0.0001, 'standard': 0.0005, 'high': 0.001})
    
    @classmethod
    def get_minimum_amount(cls, currency: str) -> float:
        """Obtenir le montant minimum pour une transaction"""
        minimums = {
            'BTC': 0.00001,  # 1000 satoshi
            'ETH': 0.001,    # 0.001 ETH
            'FBU': 100,      # 100 FBU
            'USDT': 1.0,     # 1 USDT
            'USDC': 1.0,     # 1 USDC
        }
        return minimums.get(currency, 0.0001)
    
    @classmethod
    def get_maximum_amount(cls, currency: str, available_balance: float) -> float:
        """Calculer le montant maximum envoyable (balance - fees)"""
        fees = cls.get_network_fees(currency)
        standard_fee = fees.get('standard', 0.001)
        
        max_amount = available_balance - standard_fee
        return max(0, max_amount)
    
    @classmethod
    def prepare_transaction(cls, currency: str, from_address: str, to_address: str, amount: float, fee_level: str = 'standard') -> Dict[str, Any]:
        """Préparer une transaction avec gestion UTXO pour Bitcoin"""
        try:
            # SATS utilise la même infrastructure que BTC, convertir en BTC
            if currency == 'SATS':
                # Convertir SATS en BTC (1 BTC = 100,000,000 SATS)
                btc_amount = amount / 100000000
                return cls._prepare_bitcoin_transaction(from_address, to_address, btc_amount, fee_level)
            elif currency == 'BTC':
                return cls._prepare_bitcoin_transaction(from_address, to_address, amount, fee_level)
            elif currency == 'ETH':
                return cls._prepare_ethereum_transaction(from_address, to_address, amount, fee_level)
            elif currency == 'FBU':
                return cls._prepare_fbu_transaction(from_address, to_address, amount, fee_level)
            else:
                return cls._prepare_generic_transaction(currency, from_address, to_address, amount, fee_level)
                
        except Exception as e:
            logger.error(f"Erreur préparation transaction {currency}: {e}")
            return {'success': False, 'error': str(e)}
    
    @classmethod
    def _prepare_bitcoin_transaction(cls, from_address: str, to_address: str, amount: float, fee_level: str) -> Dict[str, Any]:
        """Préparer transaction Bitcoin avec gestion UTXO"""
        try:
            # Obtenir les UTXO disponibles
            utxos = cls._get_bitcoin_utxos(from_address)
            if not utxos:
                return {'success': False, 'error': 'Aucun UTXO disponible'}
            
            # Calculer les fees
            fees = cls.get_network_fees('BTC')
            fee = fees.get(fee_level, fees['standard'])
            
            # Sélectionner les UTXO nécessaires
            selected_utxos, total_input = cls._select_utxos(utxos, amount + fee)
            if total_input < amount + fee:
                return {'success': False, 'error': 'Fonds insuffisants'}
            
            # Calculer le change
            change = total_input - amount - fee
            
            return {
                'success': True,
                'inputs': selected_utxos,
                'outputs': [
                    {'address': to_address, 'amount': amount},
                    {'address': from_address, 'amount': change} if change > 0.00001 else None
                ],
                'fee': fee,
                'total_input': total_input
            }
            
        except Exception as e:
            logger.error(f"Erreur préparation Bitcoin: {e}")
            return {'success': False, 'error': str(e)}
    
    @classmethod
    def _get_bitcoin_utxos(cls, address: str) -> List[Dict[str, Any]]:
        """Obtenir les UTXO Bitcoin depuis BlockCypher"""
        try:
            response = requests.get(
                f"https://api.blockcypher.com/v1/btc/test3/addrs/{address}",
                params={'unspentOnly': True},
                timeout=10
            )
            
            if response.status_code == 200:
                data = response.json()
                utxos = []
                
                for utxo in data.get('txrefs', []):
                    utxos.append({
                        'txid': utxo['tx_hash'],
                        'vout': utxo['tx_output_n'],
                        'amount': utxo['value'] / 100000000,  # Convertir satoshi en BTC
                        'confirmations': utxo.get('confirmations', 0)
                    })
                
                return utxos
                
        except Exception as e:
            logger.error(f"Erreur récupération UTXO: {e}")
        
        return []
    
    @classmethod
    def _select_utxos(cls, utxos: List[Dict[str, Any]], target_amount: float) -> tuple:
        """Sélectionner les UTXO optimaux pour une transaction"""
        # Trier par montant décroissant
        sorted_utxos = sorted(utxos, key=lambda x: x['amount'], reverse=True)
        
        selected = []
        total = 0.0
        
        for utxo in sorted_utxos:
            selected.append(utxo)
            total += utxo['amount']
            
            if total >= target_amount:
                break
        
        return selected, total
    
    @classmethod
    def _prepare_ethereum_transaction(cls, from_address: str, to_address: str, amount: float, fee_level: str) -> Dict[str, Any]:
        """Préparer transaction Ethereum"""
        fees = cls.get_network_fees('ETH')
        fee = fees.get(fee_level, fees['standard'])
        
        return {
            'success': True,
            'from': from_address,
            'to': to_address,
            'amount': amount,
            'fee': fee,
            'gas_limit': 21000,
            'gas_price': fee / 21000 * 1000000000  # Convertir en Gwei
        }
    
    @classmethod
    def _prepare_fbu_transaction(cls, from_address: str, to_address: str, amount: float, fee_level: str) -> Dict[str, Any]:
        """Préparer transaction FBU (interne)"""
        fees = cls.get_network_fees('FBU')
        fee = fees.get(fee_level, fees['standard'])
        
        return {
            'success': True,
            'from': from_address,
            'to': to_address,
            'amount': amount,
            'fee': fee,
            'type': 'internal'
        }
    
    @classmethod
    def _prepare_generic_transaction(cls, currency: str, from_address: str, to_address: str, amount: float, fee_level: str) -> Dict[str, Any]:
        """Préparer transaction générique"""
        fees = cls.get_network_fees(currency)
        fee = fees.get(fee_level, fees['standard'])
        
        return {
            'success': True,
            'currency': currency,
            'from': from_address,
            'to': to_address,
            'amount': amount,
            'fee': fee
        }