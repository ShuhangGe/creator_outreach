"""
LangGraph nodes for AI Agent Reply workflow.
"""
from typing import Dict, Any
from datetime import datetime

from loguru import logger

from app.models import (
    GraphState, Status, ErrorCode, ReasonCode, Dispatch, 
    Message, ParsedInfo, Channel, Provider
)
from app.services.database_service import database_service
from app.services.llm_service import llm_service
from app.services.content_moderation import content_moderation_service


async def input_validation_node(state: GraphState) -> GraphState:
    """Validate input and perform basic checks."""
    logger.info("Executing input validation node")
    
    try:
        # Check required fields
        if not state.campaignkey:
            state.error_code = ErrorCode.INVALID_INPUT
            state.error_message = "campaignkey is required"
            return state
            
        if not state.creator_id:
            state.error_code = ErrorCode.INVALID_INPUT
            state.error_message = "creator_id is required"
            return state
            
        if not state.delivery.channel:
            state.error_code = ErrorCode.INVALID_INPUT
            state.error_message = "delivery.channel is required"
            return state
        
        # Set default provider based on channel if not provided
        if not state.delivery.provider:
            channel_provider_map = {
                Channel.EMAIL: Provider.ZOHO_CAMPAIGNS,
                Channel.FEISHU: Provider.FEISHU_IM,
                Channel.WHATSAPP: Provider.WHATSAPP_CLOUD
            }
            state.delivery.provider = channel_provider_map.get(state.delivery.channel)
        
        # Validate Feishu chat_id requirement
        if state.delivery.channel == Channel.FEISHU and not state.delivery.chat_id:
            state.error_code = ErrorCode.INVALID_INPUT
            state.error_message = "delivery.chat_id is required for Feishu channel"
            return state
        
        logger.info("Input validation passed")
        return state
        
    except Exception as e:
        logger.error(f"Input validation error: {e}")
        state.error_code = ErrorCode.INVALID_INPUT
        state.error_message = f"Input validation failed: {str(e)}"
        return state


async def context_enrichment_node(state: GraphState) -> GraphState:
    """Enrich context with database information."""
    logger.info("Executing context enrichment node")
    
    try:
        enriched_context = {}
        
        # Enrich brand context
        if state.payload.brand and state.payload.brand.brand_id:
            brand_context = await database_service.enrich_brand_context(
                state.payload.brand.brand_id
            )
            enriched_context["brand"] = brand_context
            
            # Update budget_max if not provided in payload
            if not state.payload.brand.budget_max and brand_context.get("budget_max"):
                state.payload.brand.budget_max = brand_context["budget_max"]
        
        # Enrich creator context
        creator_context = await database_service.enrich_creator_context(state.creator_id)
        enriched_context["creator"] = creator_context
        
        # Get campaign context
        campaign_context = await database_service.get_campaign_context(state.campaignkey)
        enriched_context["campaign"] = campaign_context
        
        # Get conversation history
        if state.ticket_id:
            history_context = await database_service.get_conversation_history(state.ticket_id)
            enriched_context["conversation_history"] = history_context
        
        state.enriched_context = enriched_context
        logger.info("Context enrichment completed")
        return state
        
    except Exception as e:
        logger.error(f"Context enrichment error: {e}")
        state.error_code = ErrorCode.INTERNAL_ERROR
        state.error_message = f"Context enrichment failed: {str(e)}"
        return state


async def status_router_node(state: GraphState) -> GraphState:
    """Route to appropriate processing based on status."""
    logger.info(f"Executing status router node for status: {state.status}")
    
    try:
        # Validate status
        if state.status not in Status:
            state.error_code = ErrorCode.UNSUPPORTED_STATUS
            state.error_message = f"Unsupported status: {state.status}"
            return state
        
        # Set processing flags based on status
        state.enriched_context["processing_status"] = state.status.value
        state.enriched_context["requires_content_analysis"] = state.status in [
            Status.CONNECTING, Status.NEGOTIATING, Status.DRAFT_SUBMITTED, Status.POSTED
        ]
        
        logger.info(f"Status routing completed for: {state.status}")
        return state
        
    except Exception as e:
        logger.error(f"Status router error: {e}")
        state.error_code = ErrorCode.INTERNAL_ERROR
        state.error_message = f"Status routing failed: {str(e)}"
        return state


async def content_analysis_node(state: GraphState) -> GraphState:
    """Analyze content using LLM."""
    logger.info("Executing content analysis node")
    
    try:
        # Skip if no text to analyze
        if not state.payload.text:
            logger.info("No text to analyze, skipping content analysis")
            state.analysis_result = {}
            return state
        
        # Prepare context for analysis
        analysis_context = {
            "status": state.status.value,
            "brand_name": state.enriched_context.get("brand", {}).get("brand_name", "Brand"),
            "budget_max": state.payload.brand.budget_max if state.payload.brand else None,
            "creator_name": state.enriched_context.get("creator", {}).get("creator_name", "Creator")
        }
        
        # Analyze content with LLM
        analysis_result = await llm_service.analyze_content(
            state.payload.text, 
            analysis_context
        )
        
        state.analysis_result = analysis_result
        
        # Check content moderation
        moderation_context = {
            "analysis_result": analysis_result,
            "brand": state.payload.brand.dict() if state.payload.brand else {},
            "creator": state.payload.creator.dict() if state.payload.creator else {}
        }
        
        is_safe, violations = content_moderation_service.check_content(
            state.payload.text, 
            moderation_context
        )
        
        if not is_safe:
            if content_moderation_service.is_human_review_required(violations):
                state.error_code = ErrorCode.HUMAN_REVIEW_REQUIRED
                state.error_message = f"Content requires human review: {'; '.join(violations)}"
                return state
        
        logger.info("Content analysis completed successfully")
        return state
        
    except Exception as e:
        logger.error(f"Content analysis error: {e}")
        state.error_code = ErrorCode.GENERATION_FAILED
        state.error_message = f"Content analysis failed: {str(e)}"
        return state


async def decision_node(state: GraphState) -> GraphState:
    """Make business logic decisions."""
    logger.info("Executing decision node")
    
    try:
        decision_result = {}
        
        # Decision logic based on status
        if state.status == Status.CONNECTING:
            decision_result = await _handle_connecting_decision(state)
        elif state.status == Status.NEGOTIATING:
            decision_result = await _handle_negotiating_decision(state)
        elif state.status == Status.SAMPLE_REQUESTING:
            decision_result = await _handle_sample_requesting_decision(state)
        elif state.status == Status.SHIPMENT_AWAITING:
            decision_result = await _handle_shipment_awaiting_decision(state)
        elif state.status == Status.SAMPLE_SHIPPED:
            decision_result = await _handle_sample_shipped_decision(state)
        elif state.status == Status.SAMPLE_DELIVERED:
            decision_result = await _handle_sample_delivered_decision(state)
        elif state.status == Status.DRAFT_SUBMITTED:
            decision_result = await _handle_draft_submitted_decision(state)
        elif state.status == Status.POST_PENDING:
            decision_result = await _handle_post_pending_decision(state)
        elif state.status == Status.POSTED:
            decision_result = await _handle_posted_decision(state)
        else:
            decision_result = {
                "reason_code": ReasonCode.CLOSE_THANKS,
                "next_status": Status.END,
                "reason_detail": "End of collaboration workflow"
            }
        
        state.decision_result = decision_result
        state.next_status = decision_result.get("next_status", state.status)
        
        logger.info(f"Decision completed: {decision_result.get('reason_code')}")
        return state
        
    except Exception as e:
        logger.error(f"Decision node error: {e}")
        state.error_code = ErrorCode.INTERNAL_ERROR
        state.error_message = f"Decision processing failed: {str(e)}"
        return state


async def message_generator_node(state: GraphState) -> GraphState:
    """Generate message content using LLM."""
    logger.info("Executing message generator node")
    
    try:
        decision_result = state.decision_result
        reason_code = ReasonCode(decision_result["reason_code"])
        
        # Skip message generation for certain reason codes
        if reason_code in [ReasonCode.PARSE]:
            logger.info(f"Skipping message generation for reason code: {reason_code}")
            return state
        
        # Prepare context for message generation
        message_context = {
            "status": state.status.value,
            "analysis_result": state.analysis_result,
            "brand": state.payload.brand.dict() if state.payload.brand else {},
            "creator": state.payload.creator.dict() if state.payload.creator else {},
            "pricing_rule": state.payload.pricing_rule.dict() if state.payload.pricing_rule else {},
            "tap": state.payload.tap.dict() if state.payload.tap else {},
            "logistics": state.payload.logistics.dict() if state.payload.logistics else {},
            "posted_info": state.payload.posted_info.dict() if state.payload.posted_info else {},
            "campaignkey": state.campaignkey,
            "enriched_context": state.enriched_context
        }
        
        # Generate message
        message_content = await llm_service.generate_message(
            reason_code,
            state.delivery.channel,
            message_context
        )
        
        # Create message object
        message = Message(
            subject=message_content.get("subject"),
            body_text=message_content.get("body_text"),
            body_html=message_content.get("body_html"),
            channel=state.delivery.channel,
            provider=state.delivery.provider
        )
        
        state.message = message
        
        logger.info("Message generation completed")
        return state
        
    except Exception as e:
        logger.error(f"Message generation error: {e}")
        state.error_code = ErrorCode.GENERATION_FAILED
        state.error_message = f"Message generation failed: {str(e)}"
        return state


async def output_node(state: GraphState) -> GraphState:
    """Prepare final output."""
    logger.info("Executing output node")
    
    try:
        decision_result = state.decision_result
        
        # Create dispatch
        state.dispatch = Dispatch(
            reason_code=ReasonCode(decision_result["reason_code"]),
            reason_detail=decision_result["reason_detail"]
        )
        
        # Create parsed info if analysis was performed
        if state.analysis_result:
            state.parsed = ParsedInfo(
                quote_price=state.analysis_result.get("quote_price"),
                currency=state.analysis_result.get("currency"),
                intent=state.analysis_result.get("intent"),
                sentiment=state.analysis_result.get("sentiment")
            )
        
        logger.info("Output preparation completed")
        return state
        
    except Exception as e:
        logger.error(f"Output node error: {e}")
        state.error_code = ErrorCode.INTERNAL_ERROR
        state.error_message = f"Output preparation failed: {str(e)}"
        return state


async def error_node(state: GraphState) -> GraphState:
    """Handle errors and prepare error response."""
    logger.error(f"Executing error node: {state.error_code} - {state.error_message}")
    
    # Error node just returns the state with error information
    # The actual error response will be handled by the API layer
    return state


# Helper functions for decision logic
async def _handle_connecting_decision(state: GraphState) -> Dict[str, Any]:
    """Handle connecting status decision logic."""
    analysis = state.analysis_result
    
    if analysis.get("quote_price"):
        return {
            "reason_code": ReasonCode.PARSE,
            "next_status": Status.NEGOTIATING,
            "reason_detail": f"Parse quotation price: {analysis.get('quote_price')} {analysis.get('currency', 'USD')}"
        }
    else:
        return {
            "reason_code": ReasonCode.PARSE,
            "next_status": Status.CONNECTING,
            "reason_detail": "Initial outreach, awaiting creator response"
        }


async def _handle_negotiating_decision(state: GraphState) -> Dict[str, Any]:
    """Handle negotiating status decision logic."""
    analysis = state.analysis_result
    intent = analysis.get("intent", "unknown")
    
    if intent == "accept":
        return {
            "reason_code": ReasonCode.NEGOTIATION_ACCEPT,
            "next_status": Status.SAMPLE_REQUESTING,
            "reason_detail": "Offer accepted. Move to sample requesting; backend to fetch TAP link."
        }
    elif intent == "counter_offer":
        pricing_rule = state.payload.pricing_rule
        if pricing_rule and pricing_rule.quote_price:
            return {
                "reason_code": ReasonCode.COUNTER_OFFER,
                "next_status": Status.NEGOTIATING,
                "reason_detail": f"Creator quoted {analysis.get('quote_price')}; proposing {pricing_rule.quote_price} as counter per backend rule."
            }
    
    return {
        "reason_code": ReasonCode.COUNTER_OFFER,
        "next_status": Status.NEGOTIATING,
        "reason_detail": "Continuing negotiation based on creator response"
    }


async def _handle_sample_requesting_decision(state: GraphState) -> Dict[str, Any]:
    """Handle sample requesting decision logic."""
    tap_info = state.payload.tap
    
    if not tap_info or not tap_info.link:
        state.error_code = ErrorCode.TAB_FAILED
        state.error_message = "TAP link is required for sample requesting"
        return {}
    
    return {
        "reason_code": ReasonCode.SAMPLE_INVITE,
        "next_status": Status.SAMPLE_REQUESTING,
        "reason_detail": "已发送 TAP 链接申样邀请"
    }


async def _handle_shipment_awaiting_decision(state: GraphState) -> Dict[str, Any]:
    """Handle shipment awaiting decision logic."""
    return {
        "reason_code": ReasonCode.BRAND_PING,
        "next_status": Status.SHIPMENT_AWAITING,
        "reason_detail": "已在商家群提醒备货/核对信息"
    }


async def _handle_sample_shipped_decision(state: GraphState) -> Dict[str, Any]:
    """Handle sample shipped decision logic."""
    logistics = state.payload.logistics
    
    if not logistics or not logistics.tracking_no:
        state.error_code = ErrorCode.SHIPPING_STATUS_FAILED
        state.error_message = "Tracking number is required for shipped status"
        return {}
    
    return {
        "reason_code": ReasonCode.SHIPMENT_UPDATE,
        "next_status": Status.SAMPLE_SHIPPED,
        "reason_detail": f"已告知发货与 ETA: {logistics.eta or 'TBD'}"
    }


async def _handle_sample_delivered_decision(state: GraphState) -> Dict[str, Any]:
    """Handle sample delivered decision logic."""
    substep = state.delivery.substep
    
    if substep == "confirm":
        return {
            "reason_code": ReasonCode.DELIVERY_CONFIRM_CHECK,
            "next_status": Status.SAMPLE_DELIVERED,
            "reason_detail": "向达人确认是否收到样品"
        }
    else:
        return {
            "reason_code": ReasonCode.REMINDER,
            "next_status": Status.SAMPLE_DELIVERED,
            "reason_detail": f"催稿提醒 ({substep or 'D1'})"
        }


async def _handle_draft_submitted_decision(state: GraphState) -> Dict[str, Any]:
    """Handle draft submitted decision logic."""
    feedback = state.payload.feedback
    
    if feedback and feedback.action == "revise":
        return {
            "reason_code": ReasonCode.REMINDER,
            "next_status": Status.DRAFT_SUBMITTED,
            "reason_detail": "品牌要求修改，已发送修改意见"
        }
    else:
        return {
            "reason_code": ReasonCode.DRAFT_RECEIVED,
            "next_status": Status.DRAFT_SUBMITTED,
            "reason_detail": "已收到草稿，品牌审核中"
        }


async def _handle_post_pending_decision(state: GraphState) -> Dict[str, Any]:
    """Handle post pending decision logic."""
    posted_info = state.payload.posted_info
    substep = state.delivery.substep
    
    if substep == "reminder":
        return {
            "reason_code": ReasonCode.POST_REMINDER,
            "next_status": Status.POST_PENDING,
            "reason_detail": "催发布提醒"
        }
    else:
        return {
            "reason_code": ReasonCode.POST_READY,
            "next_status": Status.POST_PENDING,
            "reason_detail": "发布指引已发送"
        }


async def _handle_posted_decision(state: GraphState) -> Dict[str, Any]:
    """Handle posted decision logic."""
    analysis = state.analysis_result
    
    if analysis.get("intent") == "published":
        return {
            "reason_code": ReasonCode.PUBLISH_CAPTURE,
            "next_status": Status.POSTED,
            "reason_detail": "已提取发布链接和广告码"
        }
    else:
        return {
            "reason_code": ReasonCode.CLOSE_THANKS,
            "next_status": Status.END,
            "reason_detail": "协作完成，发送感谢"
        }
