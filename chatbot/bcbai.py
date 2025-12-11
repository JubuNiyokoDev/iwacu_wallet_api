import os
import json
import logging
from difflib import get_close_matches
from django.conf import settings
from django.core.cache import cache
import google.generativeai as client
from typing import Optional, Tuple, Dict, Any

# Configure logging for professional debugging
logger = logging.getLogger(__name__)

# Configure Gemini client with error handling
try:
    if not hasattr(settings, 'GOOGLE_API_KEY') or not settings.GOOGLE_API_KEY:
        raise ValueError("GOOGLE_API_KEY not configured in settings")
    client.configure(api_key=settings.GOOGLE_API_KEY)
    model = client.GenerativeModel("gemini-2.0-flash")
    logger.info("Gemini client configured successfully")
except Exception as e:
    logger.error(f"Failed to configure Gemini client: {e}")
    raise

# Session chat memory with thread safety considerations
session_chats = {}  # {session_key: chat}
DATASET_CACHE_KEY = 'iwacu_wallet_dataset_cache'
DATASET_CACHE_TIMEOUT = 3600  # 1 hour


def load_json_dataset() -> Dict[str, Any]:
    """Load dataset with caching and comprehensive error handling."""
    # Try cache first for performance
    cached_dataset = cache.get(DATASET_CACHE_KEY)
    if cached_dataset:
        logger.debug("Dataset loaded from cache")
        return cached_dataset
    
    json_path = os.path.join(settings.BASE_DIR, "iwacu_wallet_dataset.json")
    
    try:
        if not os.path.exists(json_path):
            logger.error(f"Dataset file not found: {json_path}")
            raise FileNotFoundError(f"Dataset file not found: {json_path}")
        
        if os.path.getsize(json_path) == 0:
            logger.error(f"Dataset file is empty: {json_path}")
            raise ValueError(f"Dataset file is empty: {json_path}")
        
        with open(json_path, "r", encoding="utf-8") as file:
            dataset = json.load(file)
            
        # Validate dataset structure
        if not isinstance(dataset, dict) or 'intents' not in dataset:
            logger.error("Invalid dataset structure: missing 'intents' key")
            raise ValueError("Invalid dataset structure: missing 'intents' key")
        
        if not isinstance(dataset['intents'], list) or len(dataset['intents']) == 0:
            logger.error("Invalid dataset structure: 'intents' must be a non-empty list")
            raise ValueError("Invalid dataset structure: 'intents' must be a non-empty list")
        
        # Cache the validated dataset
        cache.set(DATASET_CACHE_KEY, dataset, DATASET_CACHE_TIMEOUT)
        logger.info(f"Dataset loaded successfully with {len(dataset['intents'])} intents")
        return dataset
        
    except json.JSONDecodeError as e:
        logger.error(f"Invalid JSON in dataset file: {e}")
        raise ValueError(f"Invalid JSON in dataset file: {e}")
    except Exception as e:
        logger.error(f"Unexpected error loading dataset: {e}")
        raise


def find_intent(text: str) -> Tuple[str, Optional[str], Optional[str]]:
    """
    Identifies the most likely intent and extracts relevant entities (like service name)
    based on the user's input.
    
    Args:
        text: User input text
        
    Returns:
        Tuple of (intent_name, service_key, confidence_score)
        
    Raises:
        ValueError: If text is empty or invalid
        Exception: For dataset loading errors
    """
    if not text or not text.strip():
        logger.warning("Empty or whitespace-only text provided to find_intent")
        raise ValueError("Text cannot be empty")
    
    text = text.strip().lower()
    logger.debug(f"Processing intent for text: {text[:50]}...")
    
    try:
        dataset = load_json_dataset()
        intents = dataset.get("intents", [])
        
        if not intents:
            logger.error("No intents found in dataset")
            return "general_inquiry", None, "0.0"
            
    except Exception as e:
        logger.error(f"Error loading dataset in find_intent: {e}")
        return "general_inquiry", None, "0.0"

    # First, try to find a direct match for general greetings/thanks
    # This avoids unnecessary processing for simple conversational cues
    try:
        for intent_data in intents:
            if not isinstance(intent_data, dict) or "intent_name" not in intent_data:
                logger.warning(f"Invalid intent data structure: {intent_data}")
                continue
                
            if intent_data["intent_name"] == "support_general":
                training_phrases = intent_data.get("training_phrases", [])
                if not isinstance(training_phrases, list):
                    logger.warning(f"Invalid training_phrases for support_general: {training_phrases}")
                    continue
                    
                for phrase in training_phrases:
                    if not isinstance(phrase, str):
                        continue
                    # Lower cutoff for flexible matching, higher for exact greetings
                    matches = get_close_matches(text, [phrase.lower()], n=1, cutoff=0.8)
                    if matches:
                        if any(greeting in text for greeting in ["bonjour", "salut", "hello", "hi"]):
                            logger.debug("Detected greeting intent")
                            return "support_general", "greeting", "0.8"
                        elif any(thanks in text for thanks in ["merci", "grâce", "thank"]):
                            logger.debug("Detected thanks intent")
                            return "support_general", "thanks", "0.8"
    except Exception as e:
        logger.error(f"Error in greeting detection: {e}")

    # Iterate through all training phrases of all intents to find the best match
    best_match_score = 0.6  # Lower cutoff for broader matching
    matched_intent_name = None
    matched_service_name = None  # To store extracted service name
    confidence_score = "0.0"

    # Get a list of all possible service names for entity extraction
    all_service_names = []
    try:
        # Find informations_service intent specifically for service names
        for intent_data in intents:
            if (isinstance(intent_data, dict) and 
                intent_data.get("intent_name") == "informations_service" and 
                "responses" in intent_data):
                responses = intent_data["responses"]
                if isinstance(responses, dict):
                    for service_key in responses.keys():
                        if isinstance(service_key, str):
                            all_service_names.append(service_key.lower())
                break
        
        logger.debug(f"Found {len(all_service_names)} service names for entity extraction")
    except Exception as e:
        logger.error(f"Error extracting service names: {e}")

    try:
        for intent_data in intents:
            if not isinstance(intent_data, dict) or "intent_name" not in intent_data:
                logger.warning(f"Skipping invalid intent data: {intent_data}")
                continue
                
            # Check for service name presence in the user's text for any intent
            current_service_key = None
            for s_name in all_service_names:
                if s_name in text:
                    # Normalize service key format
                    current_service_key = s_name.replace(" ", "_").title()
                    if "_" in current_service_key:
                        current_service_key = current_service_key.replace("_", " ")
                    logger.debug(f"Detected service: {current_service_key}")
                    break

            training_phrases = intent_data.get("training_phrases", [])
            if not isinstance(training_phrases, list):
                logger.warning(f"Invalid training_phrases for {intent_data['intent_name']}")
                continue
                
            for phrase in training_phrases:
                if not isinstance(phrase, str):
                    continue
                    
                # Replace placeholder for better matching if it's a specific service question
                temp_phrase = phrase
                if "{service_name_fr}" in temp_phrase:
                    temp_phrase = temp_phrase.replace(
                        "{service_name_fr}", "un service bancaire"
                    )

                try:
                    matches = get_close_matches(
                        text, [temp_phrase.lower()], n=1, cutoff=best_match_score
                    )
                    if matches:
                        confidence_score = str(round(best_match_score, 2))
                        logger.debug(f"Intent match found: {intent_data['intent_name']} with confidence {confidence_score}")
                        return (
                            intent_data["intent_name"],
                            current_service_key,
                            confidence_score,
                        )
                except Exception as e:
                    logger.error(f"Error in phrase matching: {e}")
                    continue
                    
    except Exception as e:
        logger.error(f"Error in intent matching loop: {e}")

    # Fallback if no specific intent is found
    logger.debug("No specific intent found, defaulting to general_inquiry")
    return "general_inquiry", None, "0.0"


def get_response_for_intent(intent_name: str, service_key: Optional[str], lang: str, dataset: Dict[str, Any]) -> Optional[str]:
    """
    Retrieves the specific response for a given intent, service, and language.
    Handles 'default' and 'steps' responses within intents.
    
    Args:
        intent_name: The identified intent
        service_key: Optional service identifier
        lang: Language code (fr, en, rn)
        dataset: The loaded dataset
        
    Returns:
        Formatted response string or None if not found
        
    Raises:
        ValueError: For invalid parameters
    """
    if not intent_name or not lang or not dataset:
        logger.error(f"Invalid parameters: intent_name={intent_name}, lang={lang}, dataset={bool(dataset)}")
        raise ValueError("Invalid parameters provided")
    
    if lang not in ['fr', 'en', 'rn']:
        logger.warning(f"Unsupported language: {lang}, defaulting to 'fr'")
        lang = 'fr'
    
    logger.debug(f"Getting response for intent: {intent_name}, service: {service_key}, lang: {lang}")
    try:
        intents = dataset.get("intents", [])
        if not intents:
            logger.error("No intents found in dataset")
            return None
            
        for intent_data in intents:
            if not isinstance(intent_data, dict) or "intent_name" not in intent_data:
                logger.warning(f"Invalid intent data structure: {intent_data}")
                continue
                
            if intent_data["intent_name"] == intent_name:
                responses = intent_data.get("responses", {})
                if not isinstance(responses, dict):
                    logger.error(f"Invalid responses structure for intent {intent_name}")
                    return None

                if intent_name == "processus_ouverture_compte":
                    try:
                        default_response = responses.get("default", {}).get(lang, "")
                        steps_response = responses.get("steps", [])

                        # Replace placeholder for service_name in the default response
                        if service_key and default_response:
                            placeholders = {
                                "{service_name_fr}": service_key,
                                "{service_name_rn}": service_key,
                                "{service_name_en}": service_key
                            }

                            # Find the actual service name from the dataset in the target language
                            try:
                                for info_intent in intents:
                                    if (isinstance(info_intent, dict) and 
                                        info_intent.get("intent_name") == "informations_service"):
                                        service_details = info_intent.get("responses", {}).get(service_key, {})
                                        if isinstance(service_details, dict):
                                            service_name_in_target_lang = service_details.get(lang, service_key)
                                            for placeholder in placeholders:
                                                default_response = default_response.replace(
                                                    placeholder, service_name_in_target_lang
                                                )
                                            break
                                else:
                                    # If service details not found, remove placeholders
                                    for placeholder in placeholders:
                                        default_response = default_response.replace(placeholder, "")
                            except Exception as e:
                                logger.error(f"Error processing service placeholders: {e}")
                                # Remove placeholders on error
                                for placeholder in placeholders:
                                    default_response = default_response.replace(placeholder, "")

                        full_response = default_response or ""
                        if isinstance(steps_response, list):
                            for step in steps_response:
                                if isinstance(step, dict):
                                    step_text = step.get(lang, "")
                                    if step_text:
                                        full_response += "\n" + step_text
                        
                        logger.debug(f"Generated processus_ouverture_compte response: {len(full_response)} chars")
                        return full_response if full_response.strip() else None
                        
                    except Exception as e:
                        logger.error(f"Error processing processus_ouverture_compte response: {e}")
                        return None

                elif intent_name == "support_general" and service_key and service_key in responses:
                    response = responses[service_key].get(lang, "")
                    logger.debug(f"Found support_general response for service {service_key}")
                    return response if response.strip() else None

                elif service_key and service_key in responses:
                    service_response = responses[service_key]
                    if isinstance(service_response, dict):
                        response = service_response.get(lang, "")
                        logger.debug(f"Found service-specific response for {service_key}")
                        return response if response.strip() else None
                    
                elif "default" in responses:
                    default_response = responses["default"]
                    if isinstance(default_response, dict):
                        response = default_response.get(lang, "")
                        logger.debug(f"Using default response for intent {intent_name}")
                        return response if response.strip() else None
                
                # If we found the intent but no suitable response
                logger.warning(f"Intent {intent_name} found but no suitable response for lang {lang}, service {service_key}")
                return None
                
    except Exception as e:
        logger.error(f"Error in get_response_for_intent: {e}")
        return None
    
    logger.debug(f"No intent found matching {intent_name}")
    return None


def find_language(text: str, chat) -> str:
    """Detect language using Gemini with robust error handling and fallback logic."""
    if not text or not text.strip():
        logger.warning("Empty text provided for language detection")
        return "fr"
    
    # Simple heuristic detection first (faster and more reliable)
    text_lower = text.lower().strip()
    
    # French indicators
    french_indicators = ['bonjour', 'salut', 'merci', 'comment', 'que', 'est', 'avec', 'pour', 'dans', 'sur']
    # English indicators  
    english_indicators = ['hello', 'hi', 'thank', 'how', 'what', 'is', 'with', 'for', 'in', 'on']
    # Kirundi indicators
    kirundi_indicators = ['muraho', 'amahoro', 'urakoze', 'bite', 'iki', 'ni', 'hamwe', 'kuri']
    
    french_score = sum(1 for word in french_indicators if word in text_lower)
    english_score = sum(1 for word in english_indicators if word in text_lower)
    kirundi_score = sum(1 for word in kirundi_indicators if word in text_lower)
    
    if french_score > english_score and french_score > kirundi_score:
        logger.debug(f"Language detected as French (heuristic score: {french_score})")
        return "fr"
    elif english_score > french_score and english_score > kirundi_score:
        logger.debug(f"Language detected as English (heuristic score: {english_score})")
        return "en"
    elif kirundi_score > 0:
        logger.debug(f"Language detected as Kirundi (heuristic score: {kirundi_score})")
        return "rn"
    
    # Fallback to Gemini if heuristics are inconclusive
    if not chat:
        logger.warning("No chat session available for language detection, defaulting to French")
        return "fr"
    
    prompt = f"What is the language of this sentence: '{text[:100]}'? Respond with only one word: 'French', 'English', or 'Kirundi'."
    
    try:
        logger.debug("Using Gemini for language detection")
        response = chat.send_message(prompt)
        if not response or not response.text:
            logger.warning("Empty response from Gemini language detection")
            return "fr"
            
        language_response = response.text.strip().lower()
        
        if "french" in language_response or "français" in language_response:
            logger.debug("Gemini detected French")
            return "fr"
        elif "kirundi" in language_response:
            logger.debug("Gemini detected Kirundi")
            return "rn"
        elif "english" in language_response or "anglais" in language_response:
            logger.debug("Gemini detected English")
            return "en"
        else:
            logger.warning(f"Ambiguous language detection from Gemini: {language_response}")
            return "fr"  # Default to French if detection is ambiguous
            
    except Exception as e:
        logger.error(f"Error in Gemini language detection: {e}")
        return "fr"  # Default to French on error


def start_new_chat(session_key: str):
    """Start a new Gemini chat session with error handling."""
    if not session_key or not session_key.strip():
        logger.error("Invalid session_key provided")
        raise ValueError("Session key cannot be empty")
    
    try:
        chat = model.start_chat()
        session_chats[session_key] = chat
        logger.info(f"New chat session started for key: {session_key[:10]}...")
        return chat
    except Exception as e:
        logger.error(f"Failed to start new chat session: {e}")
        raise


def get_chat(session_key: str):
    """Retrieve or create chat for session with validation."""
    if not session_key or not session_key.strip():
        logger.error("Invalid session_key provided to get_chat")
        raise ValueError("Session key cannot be empty")
    
    try:
        existing_chat = session_chats.get(session_key)
        if existing_chat:
            logger.debug(f"Retrieved existing chat for session: {session_key[:10]}...")
            return existing_chat
        else:
            logger.debug(f"Creating new chat for session: {session_key[:10]}...")
            return start_new_chat(session_key)
    except Exception as e:
        logger.error(f"Error getting chat session: {e}")
        raise


def send_message(text: str, session_key: str) -> str:
    """Main logic: find intent and respond based on dataset or Gemini's general knowledge.
    
    Args:
        text: User input message
        session_key: Unique session identifier
        
    Returns:
        Formatted response string
        
    Raises:
        ValueError: For invalid input parameters
    """
    # Input validation
    if not text or not text.strip():
        logger.error("Empty text provided to send_message")
        return "Erreur: Message vide reçu. Veuillez poser une question."
    
    if not session_key or not session_key.strip():
        logger.error("Empty session_key provided to send_message")
        return "Erreur: Session invalide. Veuillez redémarrer la conversation."
    
    text = text.strip()
    logger.info(f"Processing message for session {session_key[:10]}...: {text[:50]}...")
    
    try:
        # Get or create chat session
        chat = get_chat(session_key)
        if not chat:
            logger.error("Failed to get chat session")
            return "Erreur: Impossible d'initialiser la session de chat."
        
        # Load dataset
        dataset = load_json_dataset()
        
        # Detect language
        user_language = find_language(text, chat)
        logger.debug(f"Detected language: {user_language}")
        
        # Find intent
        intent_name, service_key, confidence = find_intent(text)
        logger.info(f"Intent: {intent_name}, Service: {service_key}, Confidence: {confidence}")
        
        # Get dataset response
        dataset_response = get_response_for_intent(
            intent_name, service_key, user_language, dataset
        )
        
        # Craft the prompt to Gemini
        if dataset_response and dataset_response.strip():
            prompt = (
                f"L'utilisateur a posé la question suivante en {user_language_to_full_name(user_language)} : '{text}'. "
                f"Voici la réponse de référence de notre base de données bancaire : '{dataset_response}'. "
                f"Reformulez cette réponse de manière naturelle et professionnelle pour 'IwacuWallet'. "
                f"Répondez UNIQUEMENT en {user_language_to_full_name(user_language)}. "
                f"Soyez concis, précis et utile."
            )
            logger.debug("Using dataset response for Gemini prompt")
        else:
            prompt = (
                f"L'utilisateur a posé la question suivante en {user_language_to_full_name(user_language)} : '{text}'. "
                f"Répondez en tant qu'assistant virtuel professionnel pour 'IwacuWallet'. "
                f"Répondez UNIQUEMENT en {user_language_to_full_name(user_language)}. "
                f"Si vous n'avez pas d'informations spécifiques, orientez vers un conseiller."
            )
            logger.debug("Using general prompt for Gemini")
        
        # Get response from Gemini
        try:
            response = chat.send_message(prompt)
            if not response or not response.text:
                logger.error("Empty response from Gemini")
                return "Désolé, je n'ai pas pu générer une réponse. Veuillez réessayer."
            
            final_response = response.text.strip()
            logger.info(f"Generated response: {len(final_response)} characters")
            return final_response
            
        except Exception as e:
            logger.error(f"Error getting response from Gemini: {e}")
            if dataset_response and dataset_response.strip():
                logger.info("Falling back to dataset response")
                return dataset_response
            else:
                return "Désolé, je rencontre des difficultés techniques. Veuillez contacter notre support."
        
    except ValueError as e:
        logger.error(f"Validation error in send_message: {e}")
        return f"Erreur de validation: {str(e)}"
    except Exception as e:
        logger.error(f"Unexpected error in send_message: {e}")
        return "Désolé, une erreur inattendue s'est produite. Veuillez réessayer ou contacter le support."


def user_language_to_full_name(lang_code: str) -> str:
    """Helper function to convert language code to full name for prompts.
    
    Args:
        lang_code: Language code (fr, en, rn)
        
    Returns:
        Full language name in French
    """
    language_map = {
        "fr": "français",
        "rn": "kirundi", 
        "en": "anglais"
    }
    
    if not lang_code or not isinstance(lang_code, str):
        logger.warning(f"Invalid language code: {lang_code}")
        return "français"
    
    result = language_map.get(lang_code.lower(), "français")
    logger.debug(f"Language code {lang_code} mapped to {result}")
    return result


def clear_session_chat(session_key: str) -> bool:
    """Clear a specific chat session.
    
    Args:
        session_key: Session identifier to clear
        
    Returns:
        True if session was cleared, False if not found
    """
    if not session_key:
        logger.error("Empty session_key provided to clear_session_chat")
        return False
    
    if session_key in session_chats:
        del session_chats[session_key]
        logger.info(f"Cleared chat session: {session_key[:10]}...")
        return True
    else:
        logger.debug(f"Session not found for clearing: {session_key[:10]}...")
        return False


def get_session_count() -> int:
    """Get the number of active chat sessions.
    
    Returns:
        Number of active sessions
    """
    count = len(session_chats)
    logger.debug(f"Active chat sessions: {count}")
    return count
