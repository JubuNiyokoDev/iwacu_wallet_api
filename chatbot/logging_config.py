"""
Configuration de logging professionnel pour le système de chatbot BCB.
Permet un debugging avancé et un monitoring en production.
"""

import logging
import logging.handlers
import os
from django.conf import settings
from datetime import datetime


def setup_chatbot_logging():
    """Configure le système de logging professionnel pour le chatbot."""
    
    # Créer le répertoire de logs s'il n'existe pas
    log_dir = os.path.join(settings.BASE_DIR, 'logs', 'chatbot')
    os.makedirs(log_dir, exist_ok=True)
    
    # Configuration du logger principal
    logger = logging.getLogger('api.chatbot.bcbai')
    logger.setLevel(logging.DEBUG if settings.DEBUG else logging.INFO)
    
    # Éviter la duplication des handlers
    if logger.handlers:
        return logger
    
    # Format détaillé pour le debugging
    detailed_formatter = logging.Formatter(
        '%(asctime)s | %(levelname)-8s | %(name)s:%(lineno)d | %(funcName)s() | %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # Format simple pour la console
    console_formatter = logging.Formatter(
        '%(levelname)-8s | %(name)s | %(message)s'
    )
    
    # Handler pour fichier principal (rotation quotidienne)
    main_file_handler = logging.handlers.TimedRotatingFileHandler(
        filename=os.path.join(log_dir, 'chatbot.log'),
        when='midnight',
        interval=1,
        backupCount=30,  # Garder 30 jours
        encoding='utf-8'
    )
    main_file_handler.setLevel(logging.DEBUG)
    main_file_handler.setFormatter(detailed_formatter)
    
    # Handler pour erreurs critiques (rotation par taille)
    error_file_handler = logging.handlers.RotatingFileHandler(
        filename=os.path.join(log_dir, 'chatbot_errors.log'),
        maxBytes=10*1024*1024,  # 10MB
        backupCount=5,
        encoding='utf-8'
    )
    error_file_handler.setLevel(logging.ERROR)
    error_file_handler.setFormatter(detailed_formatter)
    
    # Handler pour la console (développement)
    if settings.DEBUG:
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.DEBUG)
        console_handler.setFormatter(console_formatter)
        logger.addHandler(console_handler)
    
    # Handler pour métriques de performance
    perf_file_handler = logging.handlers.TimedRotatingFileHandler(
        filename=os.path.join(log_dir, 'chatbot_performance.log'),
        when='midnight',
        interval=1,
        backupCount=7,  # Garder 7 jours pour les métriques
        encoding='utf-8'
    )
    perf_file_handler.setLevel(logging.INFO)
    perf_formatter = logging.Formatter(
        '%(asctime)s | PERF | %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    perf_file_handler.setFormatter(perf_formatter)
    
    # Ajouter tous les handlers
    logger.addHandler(main_file_handler)
    logger.addHandler(error_file_handler)
    logger.addHandler(perf_file_handler)
    
    # Logger spécialisé pour les métriques
    perf_logger = logging.getLogger('api.chatbot.performance')
    perf_logger.setLevel(logging.INFO)
    perf_logger.addHandler(perf_file_handler)
    perf_logger.propagate = False  # Éviter la duplication
    
    return logger


def log_performance_metric(metric_name: str, value: float, session_key: str = None, **kwargs):
    """Log une métrique de performance de manière structurée."""
    perf_logger = logging.getLogger('api.chatbot.performance')
    
    metric_data = {
        'metric': metric_name,
        'value': value,
        'timestamp': datetime.now().isoformat(),
    }
    
    if session_key:
        metric_data['session'] = session_key[:10] + '...'
    
    # Ajouter les données supplémentaires
    metric_data.update(kwargs)
    
    # Formatter comme JSON pour faciliter l'analyse
    import json
    perf_logger.info(json.dumps(metric_data))


def log_user_interaction(session_key: str, user_input: str, intent: str, 
                        service_key: str = None, language: str = None, 
                        response_length: int = None, processing_time: float = None):
    """Log une interaction utilisateur complète pour analyse."""
    interaction_logger = logging.getLogger('api.chatbot.interactions')
    
    interaction_data = {
        'session': session_key[:10] + '...',
        'input_length': len(user_input),
        'input_preview': user_input[:50] + '...' if len(user_input) > 50 else user_input,
        'intent': intent,
        'service_key': service_key,
        'language': language,
        'response_length': response_length,
        'processing_time_ms': round(processing_time * 1000, 2) if processing_time else None,
        'timestamp': datetime.now().isoformat()
    }
    
    import json
    interaction_logger.info(json.dumps(interaction_data))


class ChatbotDebugger:
    """Classe utilitaire pour le debugging avancé du chatbot."""
    
    def __init__(self):
        self.logger = logging.getLogger('api.chatbot.debug')
        self.debug_enabled = settings.DEBUG
    
    def debug_intent_matching(self, text: str, intents_checked: int, 
                            best_match: str = None, confidence: float = None):
        """Debug le processus de matching d'intent."""
        if not self.debug_enabled:
            return
            
        self.logger.debug(
            f"Intent matching - Text: '{text[:30]}...', "
            f"Intents checked: {intents_checked}, "
            f"Best match: {best_match}, "
            f"Confidence: {confidence}"
        )
    
    def debug_language_detection(self, text: str, detected_lang: str, 
                               method: str = 'unknown', confidence: float = None):
        """Debug la détection de langue."""
        if not self.debug_enabled:
            return
            
        self.logger.debug(
            f"Language detection - Text: '{text[:30]}...', "
            f"Detected: {detected_lang}, "
            f"Method: {method}, "
            f"Confidence: {confidence}"
        )
    
    def debug_response_generation(self, intent: str, service_key: str, 
                                dataset_response: bool, final_length: int):
        """Debug la génération de réponse."""
        if not self.debug_enabled:
            return
            
        self.logger.debug(
            f"Response generation - Intent: {intent}, "
            f"Service: {service_key}, "
            f"Dataset response: {dataset_response}, "
            f"Final length: {final_length}"
        )
    
    def debug_session_management(self, session_key: str, action: str, 
                               total_sessions: int = None):
        """Debug la gestion des sessions."""
        if not self.debug_enabled:
            return
            
        self.logger.debug(
            f"Session management - Key: {session_key[:10]}..., "
            f"Action: {action}, "
            f"Total sessions: {total_sessions}"
        )


# Instance globale du debugger
chatbot_debugger = ChatbotDebugger()