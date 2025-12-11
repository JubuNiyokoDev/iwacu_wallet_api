"""
Gestionnaires d'erreurs professionnels pour le système de chatbot BCB.
Gestion robuste des exceptions avec recovery automatique et alerting.
"""

import logging
import traceback
import time
from functools import wraps
from typing import Callable, Any, Optional, Dict
from django.conf import settings
from django.core.cache import cache
from django.core.mail import send_mail


logger = logging.getLogger(__name__)


class ChatbotError(Exception):
    """Exception de base pour les erreurs du chatbot."""
    def __init__(self, message: str, error_code: str = None, details: Dict = None):
        super().__init__(message)
        self.error_code = error_code or 'CHATBOT_ERROR'
        self.details = details or {}
        self.timestamp = time.time()


class DatasetError(ChatbotError):
    """Erreur liée au dataset (chargement, validation, etc.)."""
    def __init__(self, message: str, details: Dict = None):
        super().__init__(message, 'DATASET_ERROR', details)


class IntentMatchingError(ChatbotError):
    """Erreur lors du matching d'intent."""
    def __init__(self, message: str, details: Dict = None):
        super().__init__(message, 'INTENT_MATCHING_ERROR', details)


class GeminiAPIError(ChatbotError):
    """Erreur liée à l'API Gemini."""
    def __init__(self, message: str, details: Dict = None):
        super().__init__(message, 'GEMINI_API_ERROR', details)


class SessionError(ChatbotError):
    """Erreur liée à la gestion des sessions."""
    def __init__(self, message: str, details: Dict = None):
        super().__init__(message, 'SESSION_ERROR', details)


def retry_on_failure(max_retries: int = 3, delay: float = 1.0, 
                    exponential_backoff: bool = True,
                    exceptions: tuple = (Exception,)):
    """
    Décorateur pour retry automatique avec backoff exponentiel.
    
    Args:
        max_retries: Nombre maximum de tentatives
        delay: Délai initial entre les tentatives (secondes)
        exponential_backoff: Utiliser un backoff exponentiel
        exceptions: Types d'exceptions à retry
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            last_exception = None
            current_delay = delay
            
            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    
                    if attempt == max_retries:
                        logger.error(
                            f"Function {func.__name__} failed after {max_retries} retries. "
                            f"Last error: {str(e)}"
                        )
                        break
                    
                    logger.warning(
                        f"Function {func.__name__} failed on attempt {attempt + 1}/{max_retries + 1}. "
                        f"Retrying in {current_delay}s. Error: {str(e)}"
                    )
                    
                    time.sleep(current_delay)
                    
                    if exponential_backoff:
                        current_delay *= 2
            
            raise last_exception
        return wrapper
    return decorator


def handle_dataset_errors(func: Callable) -> Callable:
    """Décorateur pour gérer les erreurs de dataset avec fallback."""
    @wraps(func)
    def wrapper(*args, **kwargs) -> Any:
        try:
            return func(*args, **kwargs)
        except FileNotFoundError as e:
            logger.error(f"Dataset file not found: {e}")
            raise DatasetError(
                "Le fichier de données du chatbot est introuvable. "
                "Veuillez contacter l'administrateur système.",
                details={'original_error': str(e), 'function': func.__name__}
            )
        except PermissionError as e:
            logger.error(f"Permission denied accessing dataset: {e}")
            raise DatasetError(
                "Accès refusé au fichier de données. "
                "Problème de permissions système.",
                details={'original_error': str(e), 'function': func.__name__}
            )
        except ValueError as e:
            logger.error(f"Invalid dataset format: {e}")
            raise DatasetError(
                "Format de données invalide. "
                "Le fichier de configuration du chatbot est corrompu.",
                details={'original_error': str(e), 'function': func.__name__}
            )
        except Exception as e:
            logger.error(f"Unexpected dataset error in {func.__name__}: {e}")
            raise DatasetError(
                "Erreur inattendue lors du chargement des données.",
                details={'original_error': str(e), 'function': func.__name__}
            )
    return wrapper


def handle_gemini_errors(func: Callable) -> Callable:
    """Décorateur pour gérer les erreurs de l'API Gemini."""
    @wraps(func)
    def wrapper(*args, **kwargs) -> Any:
        try:
            return func(*args, **kwargs)
        except Exception as e:
            error_msg = str(e).lower()
            
            if 'quota' in error_msg or 'rate limit' in error_msg:
                logger.error(f"Gemini API quota exceeded: {e}")
                raise GeminiAPIError(
                    "Limite d'utilisation de l'API atteinte. "
                    "Veuillez réessayer dans quelques minutes.",
                    details={'error_type': 'quota_exceeded', 'original_error': str(e)}
                )
            elif 'authentication' in error_msg or 'api key' in error_msg:
                logger.error(f"Gemini API authentication error: {e}")
                raise GeminiAPIError(
                    "Erreur d'authentification avec le service IA. "
                    "Veuillez contacter le support technique.",
                    details={'error_type': 'auth_error', 'original_error': str(e)}
                )
            elif 'network' in error_msg or 'connection' in error_msg:
                logger.error(f"Gemini API network error: {e}")
                raise GeminiAPIError(
                    "Problème de connexion réseau. "
                    "Veuillez vérifier votre connexion internet.",
                    details={'error_type': 'network_error', 'original_error': str(e)}
                )
            else:
                logger.error(f"Unexpected Gemini API error in {func.__name__}: {e}")
                raise GeminiAPIError(
                    "Erreur inattendue du service IA. "
                    "Veuillez réessayer ou contacter le support.",
                    details={'error_type': 'unknown', 'original_error': str(e)}
                )
    return wrapper


def circuit_breaker(failure_threshold: int = 5, recovery_timeout: int = 60):
    """
    Implémente un circuit breaker pour éviter les appels répétés en cas d'échec.
    
    Args:
        failure_threshold: Nombre d'échecs avant d'ouvrir le circuit
        recovery_timeout: Temps d'attente avant de tenter une récupération (secondes)
    """
    def decorator(func: Callable) -> Callable:
        cache_key = f"circuit_breaker_{func.__name__}"
        
        @wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            # Vérifier l'état du circuit breaker
            circuit_state = cache.get(cache_key, {'failures': 0, 'last_failure': 0, 'state': 'closed'})
            
            current_time = time.time()
            
            # Si le circuit est ouvert, vérifier si on peut tenter une récupération
            if circuit_state['state'] == 'open':
                if current_time - circuit_state['last_failure'] < recovery_timeout:
                    logger.warning(f"Circuit breaker open for {func.__name__}. Blocking call.")
                    raise ChatbotError(
                        "Service temporairement indisponible. Veuillez réessayer plus tard.",
                        error_code='SERVICE_UNAVAILABLE'
                    )
                else:
                    # Passer en état half-open pour tester
                    circuit_state['state'] = 'half-open'
                    logger.info(f"Circuit breaker for {func.__name__} entering half-open state")
            
            try:
                result = func(*args, **kwargs)
                
                # Succès - réinitialiser le circuit breaker
                if circuit_state['failures'] > 0:
                    logger.info(f"Circuit breaker for {func.__name__} reset after success")
                    cache.set(cache_key, {'failures': 0, 'last_failure': 0, 'state': 'closed'}, 300)
                
                return result
                
            except Exception as e:
                # Échec - incrémenter le compteur
                circuit_state['failures'] += 1
                circuit_state['last_failure'] = current_time
                
                if circuit_state['failures'] >= failure_threshold:
                    circuit_state['state'] = 'open'
                    logger.error(
                        f"Circuit breaker opened for {func.__name__} after {failure_threshold} failures"
                    )
                
                cache.set(cache_key, circuit_state, recovery_timeout + 60)
                raise e
                
        return wrapper
    return decorator


def log_and_alert_critical_errors(func: Callable) -> Callable:
    """Décorateur pour logger et alerter sur les erreurs critiques."""
    @wraps(func)
    def wrapper(*args, **kwargs) -> Any:
        try:
            return func(*args, **kwargs)
        except Exception as e:
            # Logger l'erreur avec stack trace complète
            logger.critical(
                f"Critical error in {func.__name__}: {str(e)}\n"
                f"Args: {args}\n"
                f"Kwargs: {kwargs}\n"
                f"Traceback: {traceback.format_exc()}"
            )
            
            # Alerter si configuré (email, Slack, etc.)
            if hasattr(settings, 'CHATBOT_ALERT_EMAIL') and settings.CHATBOT_ALERT_EMAIL:
                try:
                    send_critical_error_alert(func.__name__, str(e), traceback.format_exc())
                except Exception as alert_error:
                    logger.error(f"Failed to send critical error alert: {alert_error}")
            
            raise e
    return wrapper


def send_critical_error_alert(function_name: str, error_message: str, traceback_info: str):
    """Envoie une alerte par email pour les erreurs critiques."""
    if not hasattr(settings, 'CHATBOT_ALERT_EMAIL'):
        return
    
    subject = f"[CRITIQUE] Erreur Chatbot BCB - {function_name}"
    message = f"""
    Une erreur critique s'est produite dans le système de chatbot BCB.
    
    Fonction: {function_name}
    Erreur: {error_message}
    Timestamp: {time.strftime('%Y-%m-%d %H:%M:%S')}
    
    Stack Trace:
    {traceback_info}
    
    Veuillez vérifier les logs et prendre les mesures nécessaires.
    """
    
    try:
        send_mail(
            subject=subject,
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[settings.CHATBOT_ALERT_EMAIL],
            fail_silently=False
        )
        logger.info(f"Critical error alert sent for {function_name}")
    except Exception as e:
        logger.error(f"Failed to send critical error alert: {e}")


class ErrorRecoveryManager:
    """Gestionnaire de récupération d'erreurs avec stratégies multiples."""
    
    def __init__(self):
        self.logger = logging.getLogger(f"{__name__}.ErrorRecoveryManager")
    
    def recover_from_dataset_error(self, error: DatasetError) -> Optional[Dict]:
        """Tentative de récupération d'une erreur de dataset."""
        self.logger.info("Attempting dataset error recovery")
        
        # Essayer de charger depuis le cache de backup
        backup_cache_key = 'bcb_dataset_backup'
        backup_dataset = cache.get(backup_cache_key)
        
        if backup_dataset:
            self.logger.info("Successfully recovered dataset from backup cache")
            return backup_dataset
        
        # Essayer de charger un dataset minimal par défaut
        minimal_dataset = self._get_minimal_dataset()
        if minimal_dataset:
            self.logger.info("Using minimal fallback dataset")
            return minimal_dataset
        
        self.logger.error("Failed to recover from dataset error")
        return None
    
    def recover_from_gemini_error(self, error: GeminiAPIError, fallback_response: str = None) -> str:
        """Tentative de récupération d'une erreur Gemini."""
        self.logger.info("Attempting Gemini error recovery")
        
        if fallback_response:
            self.logger.info("Using provided fallback response")
            return fallback_response
        
        # Réponse générique de fallback
        fallback = (
            "Je rencontre actuellement des difficultés techniques. "
            "Veuillez réessayer dans quelques instants ou contacter notre support "
            "pour une assistance immédiate."
        )
        
        self.logger.info("Using generic fallback response")
        return fallback
    
    def _get_minimal_dataset(self) -> Optional[Dict]:
        """Retourne un dataset minimal pour les cas d'urgence."""
        return {
            "intents": [
                {
                    "intent_name": "general_inquiry",
                    "training_phrases": ["bonjour", "salut", "aide"],
                    "responses": {
                        "default": {
                            "fr": "Bonjour ! Je suis temporairement en mode dégradé. Veuillez contacter notre support.",
                            "en": "Hello! I'm temporarily in degraded mode. Please contact our support.",
                            "rn": "Muraho! Ndi mu buryo buke. Nyamuneka vugana na support yacu."
                        }
                    }
                }
            ]
        }


# Instance globale du gestionnaire de récupération
error_recovery_manager = ErrorRecoveryManager()