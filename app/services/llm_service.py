"""
LLM service for content generation and analysis.
"""
import json
import re
from typing import Dict, Any, Optional

from langchain_openai import ChatOpenAI
from langchain.schema import HumanMessage, SystemMessage
from loguru import logger

from app.config import settings, TEMPLATE_MAPPING
from app.models import Channel, ReasonCode


class LLMService:
    """Service for LLM operations."""
    
    def __init__(self):
        self.llm = ChatOpenAI(
            api_key=settings.OPENAI_API_KEY,
            model=settings.OPENAI_MODEL,
            temperature=settings.OPENAI_TEMPERATURE,
            max_tokens=settings.OPENAI_MAX_TOKENS
        )
    
    async def analyze_content(self, text: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze creator's reply content."""
        try:
            system_prompt = """
            You are an AI assistant analyzing creator responses for business collaboration.
            
            Analyze the given text and return a JSON object with:
            - intent: "accept", "counter_offer", "clarification", "reject", "interested"
            - sentiment: "positive", "neutral", "negative"  
            - quote_price: extracted price number (if any)
            - currency: extracted currency (if any)
            - concerns: list of any concerns mentioned
            - questions: list of questions asked
            
            Be precise and only extract information that's clearly stated.
            """
            
            human_prompt = f"""
            Text to analyze: "{text}"
            
            Context:
            - Brand: {context.get('brand_name', 'N/A')}
            - Previous status: {context.get('status', 'N/A')}
            - Budget: {context.get('budget_max', 'N/A')}
            
            Return only valid JSON.
            """
            
            messages = [
                SystemMessage(content=system_prompt),
                HumanMessage(content=human_prompt)
            ]
            
            response = await self.llm.ainvoke(messages)
            result = json.loads(response.content)
            
            logger.info(f"Content analysis result: {result}")
            return result
            
        except Exception as e:
            logger.error(f"Content analysis failed: {e}")
            return {
                "intent": "unknown",
                "sentiment": "neutral",
                "quote_price": None,
                "currency": None,
                "concerns": [],
                "questions": []
            }
    
    async def generate_message(
        self,
        reason_code: ReasonCode,
        channel: Channel,
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Generate message content based on reason code and context."""
        try:
            # Get template for reason code
            template_key = self._get_template_key(reason_code)
            template_config = TEMPLATE_MAPPING.get(template_key)
            
            if not template_config:
                raise ValueError(f"No template found for reason code: {reason_code}")
            
            # Prepare context for template
            template_context = self._prepare_template_context(context, reason_code)
            
            # Generate content using LLM
            prompt_template = template_config["prompt_template"]
            formatted_prompt = prompt_template.format(**template_context)
            
            system_prompt = """
            You are a professional communication assistant for influencer marketing.
            Generate appropriate email/message content based on the given template and context.
            
            Always return valid JSON with the requested fields.
            Keep tone professional but friendly.
            Be concise and clear.
            """
            
            messages = [
                SystemMessage(content=system_prompt),
                HumanMessage(content=formatted_prompt)
            ]
            
            response = await self.llm.ainvoke(messages)
            
            # Parse response
            try:
                result = json.loads(response.content)
            except json.JSONDecodeError:
                # Fallback: extract JSON from text
                json_match = re.search(r'\{.*\}', response.content, re.DOTALL)
                if json_match:
                    result = json.loads(json_match.group())
                else:
                    raise ValueError("Could not parse JSON from LLM response")
            
            # Ensure required fields
            if channel == Channel.EMAIL:
                result.setdefault("subject", "Collaboration Update")
                result.setdefault("body_text", result.get("body_html", "").replace("<p>", "").replace("</p>", "\n"))
                result.setdefault("body_html", f"<p>{result.get('body_text', '')}</p>")
            
            logger.info(f"Generated message for {reason_code}: {result.get('subject', 'N/A')}")
            return result
            
        except Exception as e:
            logger.error(f"Message generation failed for {reason_code}: {e}")
            raise
    
    def _get_template_key(self, reason_code: ReasonCode) -> str:
        """Get template key for reason code."""
        template_mapping = {
            ReasonCode.PARSE: "tpl_connecting_email",
            ReasonCode.COUNTER_OFFER: "tpl_nego_counter_offer",
            ReasonCode.NEGOTIATION_ACCEPT: "tpl_nego_accept",
            ReasonCode.SAMPLE_INVITE: "tpl_sample_invite",
            ReasonCode.BRAND_PING: "tpl_brand_ping_feishu",
            ReasonCode.SHIPMENT_UPDATE: "tpl_shipment_update",
            ReasonCode.DELIVERY_CONFIRM_CHECK: "tpl_reminder",
            ReasonCode.REMINDER: "tpl_reminder",
            ReasonCode.DRAFT_RECEIVED: "tpl_draft_received_ack",
            ReasonCode.POST_READY: "tpl_post_ready",
            ReasonCode.POST_REMINDER: "tpl_reminder",
            ReasonCode.PUBLISH_CAPTURE: "tpl_draft_received_ack",
            ReasonCode.CLOSE_THANKS: "tpl_thanks"
        }
        
        return template_mapping.get(reason_code, "tpl_connecting_email")
    
    def _prepare_template_context(self, context: Dict[str, Any], reason_code: ReasonCode) -> Dict[str, Any]:
        """Prepare context variables for template."""
        template_context = {
            "brand_name": context.get("brand", {}).get("brand_id", "Our Brand"),
            "creator_profile": context.get("creator", {}).get("profile", "Creator"),
            "creator_name": context.get("creator", {}).get("profile", "Creator"),
            "campaign_name": context.get("campaignkey", "Campaign"),
            "budget_max": context.get("brand", {}).get("budget_max", 0),
            "creator_quote": context.get("analysis_result", {}).get("quote_price", 0),
            "our_budget": context.get("pricing_rule", {}).get("quote_price", 0),
            "accepted_price": context.get("pricing_rule", {}).get("quote_price", 0),
            "decision_note": context.get("pricing_rule", {}).get("decision_note", "Based on budget constraints"),
            "tap_link": context.get("tap", {}).get("link", ""),
            "product_info": "Product details will be provided in the application",
            "carrier": context.get("logistics", {}).get("carrier", ""),
            "tracking_no": context.get("logistics", {}).get("tracking_no", ""),
            "eta": context.get("logistics", {}).get("eta", ""),
            "deadline": context.get("posted_info", {}).get("deadline", ""),
            "caption": context.get("posted_info", {}).get("caption", ""),
            "hashtag": context.get("posted_info", {}).get("hashtag", ""),
            "ads_code": context.get("posted_info", {}).get("ads_code", ""),
            "reminder_context": self._get_reminder_context(context, reason_code),
            "days_since": context.get("days_since", "a few"),
            "action_needed": self._get_action_needed(context, reason_code)
        }
        
        return template_context
    
    def _get_reminder_context(self, context: Dict[str, Any], reason_code: ReasonCode) -> str:
        """Get reminder context based on current status."""
        status = context.get("status")
        
        if status == "sample_delivered":
            return "content creation following sample delivery"
        elif status == "post_pending":
            return "publishing the approved content"
        elif status == "draft_submitted":
            return "content review and approval"
        else:
            return "collaboration progress"
    
    def _get_action_needed(self, context: Dict[str, Any], reason_code: ReasonCode) -> str:
        """Get action needed description for brand notifications."""
        if reason_code == ReasonCode.BRAND_PING:
            tap_status = context.get("tap", {}).get("tap_status")
            if tap_status == "approved":
                return "Sample shipping required"
            else:
                return "Review sample application"
        
        return "Review required"


# Global instance
llm_service = LLMService()
