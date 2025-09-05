"""
Configuration settings for AI Agent Reply service.
"""
import os
from typing import Dict, Any

from pydantic import BaseSettings


class Settings(BaseSettings):
    """Application settings."""
    
    # API Settings
    API_V1_STR: str = "/api/v1"
    PROJECT_NAME: str = "AI Agent Reply Service"
    VERSION: str = "1.0.0"
    DEBUG: bool = False
    
    # Database Settings
    DATABASE_URL: str = "mysql+pymysql://user:password@localhost/ai_agent_db"
    
    # Redis Settings
    REDIS_URL: str = "redis://localhost:6379/0"
    
    # LLM Settings
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4"
    OPENAI_TEMPERATURE: float = 0.7
    OPENAI_MAX_TOKENS: int = 2000
    
    # Template Settings
    TEMPLATE_DIR: str = "templates"
    
    # Content Moderation
    SENSITIVE_WORDS_FILE: str = "sensitive_words.txt"
    BUDGET_THRESHOLD: float = 0.4  # 40% over budget threshold
    
    # Rate Limiting
    RATE_LIMIT_PER_MINUTE: int = 60
    
    # Logging
    LOG_LEVEL: str = "INFO"
    LOG_FILE: str = "logs/ai_agent.log"
    
    class Config:
        env_file = ".env"
        case_sensitive = True


# Template configurations
TEMPLATE_MAPPING: Dict[str, Dict[str, Any]] = {
    # Connecting templates
    "tpl_connecting_email": {
        "name": "First Outreach Email",
        "channel": "email",
        "prompt_template": """
        You are writing a professional outreach email to a content creator for a brand collaboration.
        
        Brand: {brand_name}
        Creator: {creator_profile}
        Budget: {budget_max} USD
        
        Generate a friendly, professional email that:
        1. Introduces the brand briefly
        2. Expresses interest in collaboration
        3. Asks for their rates for content creation
        4. Keeps tone warm but professional
        
        Return JSON with 'subject', 'body_text', and 'body_html'.
        """
    },
    
    # Negotiating templates
    "tpl_nego_counter_offer": {
        "name": "Counter Offer",
        "channel": "email", 
        "prompt_template": """
        You are responding to a creator's quote with a counter offer.
        
        Creator's Quote: {creator_quote} USD
        Our Budget: {our_budget} USD
        Reason: {decision_note}
        
        Generate a polite counter-offer email that:
        1. Thanks them for the quote
        2. Explains budget constraints diplomatically
        3. Proposes the counter offer
        4. Shows enthusiasm for collaboration
        
        Return JSON with 'subject', 'body_text', and 'body_html'.
        """
    },
    
    "tpl_nego_accept": {
        "name": "Accept Offer",
        "channel": "email",
        "prompt_template": """
        You are accepting a creator's offer and moving to next steps.
        
        Accepted Price: {accepted_price} USD
        
        Generate an acceptance email that:
        1. Confirms acceptance of their rate
        2. Expresses excitement for collaboration
        3. Mentions next steps (sample application)
        4. Professional and enthusiastic tone
        
        Return JSON with 'subject', 'body_text', and 'body_html'.
        """
    },
    
    # Sample requesting templates
    "tpl_sample_invite": {
        "name": "Sample Application Invite",
        "channel": "email",
        "prompt_template": """
        You are sending a sample application invitation.
        
        TAP Link: {tap_link}
        Product Info: {product_info}
        
        Generate an email that:
        1. Confirms the collaboration agreement
        2. Provides the sample application link
        3. Explains the application process
        4. Sets expectations for timeline
        
        Return JSON with 'subject', 'body_text', and 'body_html'.
        """
    },
    
    # Shipping templates
    "tpl_shipment_update": {
        "name": "Shipment Update",
        "channel": "email",
        "prompt_template": """
        You are providing a shipping update to the creator.
        
        Carrier: {carrier}
        Tracking Number: {tracking_no}
        ETA: {eta}
        
        Generate an email that:
        1. Notifies about shipment
        2. Provides tracking information
        3. Mentions estimated delivery
        4. Includes brief creation guidelines
        
        Return JSON with 'subject', 'body_text', and 'body_html'.
        """
    },
    
    # Reminder templates
    "tpl_reminder": {
        "name": "General Reminder",
        "channel": "email",
        "prompt_template": """
        You are sending a reminder to the creator.
        
        Context: {reminder_context}
        Days Since: {days_since}
        
        Generate a friendly reminder email that:
        1. Politely follows up on the matter
        2. Provides relevant context/timeline
        3. Offers assistance if needed
        4. Maintains positive relationship
        
        Return JSON with 'subject', 'body_text', and 'body_html'.
        """
    },
    
    # Draft templates
    "tpl_draft_received_ack": {
        "name": "Draft Received Acknowledgment",
        "channel": "email",
        "prompt_template": """
        You are acknowledging receipt of a content draft.
        
        Generate an email that:
        1. Thanks for submitting the draft
        2. Confirms receipt and review process
        3. Sets expectations for feedback timeline
        4. Appreciates their work
        
        Return JSON with 'subject', 'body_text', and 'body_html'.
        """
    },
    
    # Post ready templates
    "tpl_post_ready": {
        "name": "Post Ready Instructions",
        "channel": "email",
        "prompt_template": """
        You are providing final posting instructions.
        
        Deadline: {deadline}
        Caption: {caption}
        Hashtags: {hashtag}
        Ads Code: {ads_code}
        
        Generate an email that:
        1. Confirms approval of content
        2. Provides posting requirements
        3. Includes all necessary codes/hashtags
        4. Emphasizes deadline importance
        
        Return JSON with 'subject', 'body_text', and 'body_html'.
        """
    },
    
    # Feishu templates
    "tpl_brand_ping_feishu": {
        "name": "Brand Notification",
        "channel": "feishu",
        "prompt_template": """
        You are notifying the brand team about required action.
        
        Creator: {creator_name}
        Campaign: {campaign_name}
        Action Needed: {action_needed}
        
        Generate a concise Feishu message that:
        1. Clearly states what action is needed
        2. Provides relevant context
        3. Includes timeline if applicable
        4. Professional and urgent tone
        
        Return plain text message (no HTML).
        """
    }
}

# Reason code to template mapping
REASON_CODE_TEMPLATES: Dict[str, str] = {
    "ASK_QUOTE": "tpl_connecting_email",
    "COUNTER_OFFER": "tpl_nego_counter_offer", 
    "NEGOTIATION_ACCEPT": "tpl_nego_accept",
    "SAMPLE_INVITE": "tpl_sample_invite",
    "BRAND_PING": "tpl_brand_ping_feishu",
    "SHIPMENT_UPDATE": "tpl_shipment_update",
    "DELIVERY_CONFIRM_CHECK": "tpl_reminder",
    "REMINDER": "tpl_reminder",
    "DRAFT_RECEIVED": "tpl_draft_received_ack",
    "POST_READY": "tpl_post_ready",
    "POST_REMINDER": "tpl_reminder",
    "CLOSE_THANKS": "tpl_thanks"
}

# Create settings instance
settings = Settings()
