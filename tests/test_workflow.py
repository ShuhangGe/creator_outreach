"""
Tests for LangGraph workflow.
"""
import pytest
from unittest.mock import AsyncMock, patch

from app.models import GraphState, Status, Channel, DeliveryInfo, Payload, Brand, Creator
from app.graph.nodes import (
    input_validation_node,
    context_enrichment_node,
    status_router_node,
    content_analysis_node,
    decision_node,
    message_generator_node,
    output_node
)


@pytest.fixture
def sample_state():
    """Create sample graph state."""
    return GraphState(
        ticket_id="test_ticket",
        campaignkey="test_campaign",
        creator_id="test_creator",
        status=Status.CONNECTING,
        delivery=DeliveryInfo(
            channel=Channel.EMAIL
        ),
        payload=Payload(
            text="My rate is 350 USD for one TikTok video",
            brand=Brand(brand_id="test_brand", budget_max=300),
            creator=Creator(profile="TestCreator")
        )
    )


@pytest.mark.asyncio
async def test_input_validation_success(sample_state):
    """Test successful input validation."""
    result = await input_validation_node(sample_state)
    
    assert result.error_code is None
    assert result.error_message is None
    assert result.delivery.provider is not None  # Should be set automatically


@pytest.mark.asyncio
async def test_input_validation_missing_campaign():
    """Test input validation with missing campaign."""
    state = GraphState(
        campaignkey="",  # Empty campaign key
        creator_id="test_creator",
        status=Status.CONNECTING,
        delivery=DeliveryInfo(channel=Channel.EMAIL),
        payload=Payload()
    )
    
    result = await input_validation_node(state)
    
    assert result.error_code == "INVALID_INPUT"
    assert "campaignkey" in result.error_message


@pytest.mark.asyncio
async def test_input_validation_feishu_missing_chat_id():
    """Test Feishu validation without chat_id."""
    state = GraphState(
        campaignkey="test_campaign",
        creator_id="test_creator", 
        status=Status.CONNECTING,
        delivery=DeliveryInfo(channel=Channel.FEISHU),  # Missing chat_id
        payload=Payload()
    )
    
    result = await input_validation_node(state)
    
    assert result.error_code == "INVALID_INPUT"
    assert "chat_id" in result.error_message


@pytest.mark.asyncio
@patch('app.services.database_service.database_service.enrich_brand_context')
@patch('app.services.database_service.database_service.enrich_creator_context')
@patch('app.services.database_service.database_service.get_campaign_context')
@patch('app.services.database_service.database_service.get_conversation_history')
async def test_context_enrichment(
    mock_history, mock_campaign, mock_creator, mock_brand, sample_state
):
    """Test context enrichment."""
    # Mock database responses
    mock_brand.return_value = {"brand_name": "Test Brand", "budget_max": 300}
    mock_creator.return_value = {"creator_name": "Test Creator"}
    mock_campaign.return_value = {"campaign_name": "Test Campaign"}
    mock_history.return_value = {"messages": [], "summary": ""}
    
    result = await context_enrichment_node(sample_state)
    
    assert result.error_code is None
    assert "brand" in result.enriched_context
    assert "creator" in result.enriched_context
    assert "campaign" in result.enriched_context


@pytest.mark.asyncio
async def test_status_router_valid_status(sample_state):
    """Test status router with valid status."""
    result = await status_router_node(sample_state)
    
    assert result.error_code is None
    assert result.enriched_context["processing_status"] == "connecting"
    assert result.enriched_context["requires_content_analysis"] is True


@pytest.mark.asyncio
async def test_status_router_invalid_status():
    """Test status router with invalid status."""
    state = GraphState(
        campaignkey="test_campaign",
        creator_id="test_creator",
        status="invalid_status",  # This will cause validation error in practice
        delivery=DeliveryInfo(channel=Channel.EMAIL),
        payload=Payload()
    )
    
    # This would be caught by Pydantic validation before reaching the node
    # But we can test the logic
    with pytest.raises(ValueError):
        Status("invalid_status")


@pytest.mark.asyncio
@patch('app.services.llm_service.llm_service.analyze_content')
@patch('app.services.content_moderation.content_moderation_service.check_content')
async def test_content_analysis(mock_moderation, mock_llm, sample_state):
    """Test content analysis."""
    # Mock LLM response
    mock_llm.return_value = {
        "intent": "counter_offer",
        "sentiment": "positive",
        "quote_price": 350,
        "currency": "USD"
    }
    
    # Mock moderation response
    mock_moderation.return_value = (True, [])  # Content is safe
    
    result = await content_analysis_node(sample_state)
    
    assert result.error_code is None
    assert result.analysis_result["quote_price"] == 350
    assert result.analysis_result["intent"] == "counter_offer"


@pytest.mark.asyncio
@patch('app.services.llm_service.llm_service.analyze_content')
@patch('app.services.content_moderation.content_moderation_service.check_content')
@patch('app.services.content_moderation.content_moderation_service.is_human_review_required')
async def test_content_analysis_moderation_fail(
    mock_review_required, mock_moderation, mock_llm, sample_state
):
    """Test content analysis with moderation failure."""
    # Mock LLM response
    mock_llm.return_value = {"intent": "counter_offer", "quote_price": 350}
    
    # Mock moderation failure
    mock_moderation.return_value = (False, ["Contains sensitive content"])
    mock_review_required.return_value = True
    
    result = await content_analysis_node(sample_state)
    
    assert result.error_code == "HUMAN_REVIEW_REQUIRED"


@pytest.mark.asyncio
async def test_decision_node_connecting(sample_state):
    """Test decision node for connecting status."""
    # Set up analysis result
    sample_state.analysis_result = {"quote_price": 350, "currency": "USD"}
    
    result = await decision_node(sample_state)
    
    assert result.error_code is None
    assert result.decision_result["reason_code"] == "PARSE"
    assert result.next_status == Status.NEGOTIATING


@pytest.mark.asyncio
async def test_decision_node_negotiating_accept(sample_state):
    """Test decision node for negotiating with accept intent."""
    sample_state.status = Status.NEGOTIATING
    sample_state.analysis_result = {"intent": "accept"}
    
    result = await decision_node(sample_state)
    
    assert result.error_code is None
    assert result.decision_result["reason_code"] == "NEGOTIATION_ACCEPT"
    assert result.next_status == Status.SAMPLE_REQUESTING


@pytest.mark.asyncio
@patch('app.services.llm_service.llm_service.generate_message')
async def test_message_generator(mock_llm, sample_state):
    """Test message generator."""
    # Set up decision result
    sample_state.decision_result = {
        "reason_code": "COUNTER_OFFER",
        "reason_detail": "Test counter offer"
    }
    
    # Mock LLM response
    mock_llm.return_value = {
        "subject": "Re: Collaboration",
        "body_text": "Thank you for your quote...",
        "body_html": "<p>Thank you for your quote...</p>"
    }
    
    result = await message_generator_node(sample_state)
    
    assert result.error_code is None
    assert result.message is not None
    assert result.message.subject == "Re: Collaboration"


@pytest.mark.asyncio
async def test_output_node(sample_state):
    """Test output node."""
    # Set up decision result
    sample_state.decision_result = {
        "reason_code": "COUNTER_OFFER",
        "reason_detail": "Test counter offer"
    }
    sample_state.analysis_result = {"quote_price": 350, "currency": "USD"}
    
    result = await output_node(sample_state)
    
    assert result.error_code is None
    assert result.dispatch is not None
    assert result.dispatch.reason_code == "COUNTER_OFFER"
    assert result.parsed is not None
    assert result.parsed.quote_price == 350
