"""
Service d'intégration avec SwapKit/THORChain pour swaps cross-chain décentralisés.

PRINCIPE NON-CUSTODIAL:
- L'utilisateur possède ses clés privées
- Les transactions sont signées côté client
- SwapKit/THORChain gère le swap cross-chain
- Les fonds vont directement à l'adresse de destination

TESTNETS SUPPORTÉS:
- Bitcoin: Bitcoin Testnet3
- Ethereum: Sepolia
- BNB Chain: BSC Testnet (Chapel)
"""

import logging
import requests
from typing import Dict, Optional, Tuple, List
from decimal import Decimal

logger = logging.getLogger(__name__)


class SwapKitService:
    """Service pour swaps cross-chain via SwapKit/THORChain"""
    
    # API SwapKit Dev (Testnet)
    SWAPKIT_API = "https://dev-api.swapkit.dev"
    
    # Mapping des blockchains supportées
    SUPPORTED_CHAINS = {
        'BTC': 'BTC',
        'ETH': 'ETH',
        'BNB': 'BSC',  # BNB Chain = BSC
        'USDT': 'ETH',  # USDT sur Ethereum
        'USDC': 'ETH',  # USDC sur Ethereum
    }
    
    @classmethod
    def get_swap_quote(
        cls,
        from_asset: str,  # Ex: "BTC.BTC"
        to_asset: str,    # Ex: "ETH.ETH"
        amount: str,      # Montant en unité native (ex: "0.001" pour BTC)
        destination_address: str,
        affiliate_fee_bps: int = 0  # Basis points (0-1000, 0 = 0%, 1000 = 10%)
    ) -> Optional[Dict]:
        """
        Obtenir un devis de swap depuis SwapKit/THORChain
        
        Returns:
            {
                "expected_amount_out": "0.015",
                "fees": {...},
                "slippage_bps": 50,
                "memo": "=:ETH.ETH:0x...:123456789",
                "inbound_address": "bc1q...",
                "expiry": 1234567890
            }
        """
        try:
            url = f"{cls.SWAPKIT_API}/quote"
            
            params = {
                "sellAsset": from_asset,
                "buyAsset": to_asset,
                "sellAmount": amount,
                "destinationAddress": destination_address,
                "affiliateFeeBps": affiliate_fee_bps,
            }
            
            logger.info(f"[SWAPKIT] Getting quote: {from_asset} → {to_asset}, amount: {amount}")
            
            response = requests.get(url, params=params, timeout=15)
            
            if response.status_code == 200:
                data = response.json()
                logger.info(f"[SWAPKIT] Quote received: {data.get('expected_amount_out')} {to_asset}")
                return data
            else:
                logger.error(f"[SWAPKIT] Quote error: {response.status_code} - {response.text}")
                return None
                
        except Exception as e:
            logger.error(f"[SWAPKIT] Error getting quote: {e}")
            return None
    
    @classmethod
    def get_supported_assets(cls) -> Optional[List[Dict]]:
        """
        Obtenir la liste des assets supportés par THORChain
        
        Returns:
            [
                {
                    "asset": "BTC.BTC",
                    "chain": "BTC",
                    "ticker": "BTC",
                    "synth": false
                },
                ...
            ]
        """
        try:
            url = f"{cls.SWAPKIT_API}/assets"
            
            response = requests.get(url, timeout=15)
            
            if response.status_code == 200:
                return response.json()
            else:
                logger.error(f"[SWAPKIT] Assets error: {response.status_code}")
                return None
                
        except Exception as e:
            logger.error(f"[SWAPKIT] Error getting assets: {e}")
            return None
    
    @classmethod
    def get_inbound_addresses(cls) -> Optional[Dict]:
        """
        Obtenir les adresses inbound de THORChain pour chaque blockchain
        
        Returns:
            {
                "BTC": {
                    "address": "bc1q...",
                    "router": null,
                    "halted": false,
                    "gas_rate": "10"
                },
                "ETH": {...},
                ...
            }
        """
        try:
            url = f"{cls.SWAPKIT_API}/inbound_addresses"
            
            response = requests.get(url, timeout=15)
            
            if response.status_code == 200:
                data = response.json()
                
                # Reformater pour faciliter l'accès
                result = {}
                for item in data:
                    chain = item.get('chain')
                    if chain:
                        result[chain] = item
                
                return result
            else:
                logger.error(f"[SWAPKIT] Inbound addresses error: {response.status_code}")
                return None
                
        except Exception as e:
            logger.error(f"[SWAPKIT] Error getting inbound addresses: {e}")
            return None
    
    @classmethod
    def format_asset_notation(cls, currency: str) -> str:
        """
        Convertir notre notation vers la notation THORChain
        
        Ex: "BTC" → "BTC.BTC"
            "ETH" → "ETH.ETH"
            "USDT" → "ETH.USDT-0xdac17f958d2ee523a2206206994597c13d831ec7"
        """
        asset_map = {
            'BTC': 'BTC.BTC',
            'ETH': 'ETH.ETH',
            'BNB': 'BSC.BNB',
            'USDT': 'ETH.USDT-0xdac17f958d2ee523a2206206994597c13d831ec7',
            'USDC': 'ETH.USDC-0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48',
        }
        
        return asset_map.get(currency, f"{currency}.{currency}")
    
    @classmethod
    def build_swap_memo(
        cls,
        to_asset: str,
        destination_address: str,
        limit: Optional[str] = None,
        affiliate: Optional[str] = None,
        affiliate_fee_bps: int = 0
    ) -> str:
        """
        Construire le memo THORChain pour le swap
        
        Format: =:ASSET:DEST_ADDR:LIMIT:AFFILIATE:FEE
        
        Ex: "=:ETH.ETH:0x1234...:123456789"
        """
        memo_parts = ['=', to_asset, destination_address]
        
        if limit:
            memo_parts.append(limit)
        else:
            memo_parts.append('')
        
        if affiliate:
            memo_parts.append(affiliate)
            memo_parts.append(str(affiliate_fee_bps))
        
        memo = ':'.join(memo_parts)
        return memo
    
    @classmethod
    def estimate_swap_output(
        cls,
        from_currency: str,
        to_currency: str,
        amount: Decimal,
        destination_address: str
    ) -> Optional[Dict]:
        """
        Estimer le montant de sortie pour un swap
        
        Returns:
            {
                "input_amount": "0.001",
                "expected_output": "0.015",
                "minimum_output": "0.0148",
                "fees": {
                    "network_fee": "0.00001",
                    "affiliate_fee": "0",
                    "total_fee": "0.00001"
                },
                "slippage_bps": 50,
                "price_impact": "0.5%",
                "memo": "=:ETH.ETH:0x...",
                "inbound_address": "bc1q...",
                "estimated_time": "5-10 minutes"
            }
        """
        try:
            from_asset = cls.format_asset_notation(from_currency)
            to_asset = cls.format_asset_notation(to_currency)
            
            # Obtenir le devis
            quote = cls.get_swap_quote(
                from_asset=from_asset,
                to_asset=to_asset,
                amount=str(amount),
                destination_address=destination_address
            )
            
            if not quote:
                return None
            
            # Obtenir les adresses inbound
            inbound_addresses = cls.get_inbound_addresses()
            
            if not inbound_addresses:
                return None
            
            # Obtenir la chaîne source
            source_chain = cls.SUPPORTED_CHAINS.get(from_currency, from_currency)
            inbound_info = inbound_addresses.get(source_chain, {})
            inbound_address = inbound_info.get('address')
            
            # Construire le memo
            memo = cls.build_swap_memo(
                to_asset=to_asset,
                destination_address=destination_address
            )
            
            # Calculer le minimum avec slippage
            expected_output = Decimal(quote.get('expected_amount_out', '0'))
            slippage_bps = int(quote.get('slippage_bps', 50))
            slippage_multiplier = Decimal('1') - (Decimal(slippage_bps) / Decimal('10000'))
            minimum_output = expected_output * slippage_multiplier
            
            result = {
                'input_amount': str(amount),
                'expected_output': str(expected_output),
                'minimum_output': str(minimum_output),
                'fees': quote.get('fees', {}),
                'slippage_bps': slippage_bps,
                'price_impact': f"{slippage_bps / 100}%",
                'memo': memo,
                'inbound_address': inbound_address,
                'estimated_time': '5-10 minutes',
                'expiry': quote.get('expiry'),
                'can_execute': inbound_address is not None,
            }
            
            logger.info(f"[SWAPKIT] Swap estimate: {amount} {from_currency} → {expected_output} {to_currency}")
            
            return result
            
        except Exception as e:
            logger.error(f"[SWAPKIT] Error estimating swap: {e}")
            return None
    
    @classmethod
    def validate_swap_transaction(
        cls,
        txid: str,
        from_currency: str
    ) -> Optional[Dict]:
        """
        Valider qu'une transaction a été envoyée à THORChain
        
        Returns:
            {
                "status": "pending|completed|failed",
                "stages": [...],
                "out_txs": [...]
            }
        """
        try:
            # Obtenir la chaîne source
            source_chain = cls.SUPPORTED_CHAINS.get(from_currency, from_currency)
            
            url = f"{cls.SWAPKIT_API}/tx/{source_chain}/{txid}"
            
            response = requests.get(url, timeout=15)
            
            if response.status_code == 200:
                return response.json()
            else:
                logger.error(f"[SWAPKIT] TX validation error: {response.status_code}")
                return None
                
        except Exception as e:
            logger.error(f"[SWAPKIT] Error validating tx: {e}")
            return None
    
    @classmethod
    def get_swap_history(
        cls,
        address: str,
        chain: str
    ) -> Optional[List[Dict]]:
        """
        Obtenir l'historique des swaps pour une adresse
        """
        try:
            url = f"{cls.SWAPKIT_API}/actions"
            
            params = {
                "address": address,
                "type": "swap",
                "chain": chain,
            }
            
            response = requests.get(url, params=params, timeout=15)
            
            if response.status_code == 200:
                return response.json()
            else:
                logger.error(f"[SWAPKIT] History error: {response.status_code}")
                return None
                
        except Exception as e:
            logger.error(f"[SWAPKIT] Error getting history: {e}")
            return None