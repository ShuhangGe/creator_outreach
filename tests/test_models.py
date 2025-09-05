"""
Tests for data models.
"""
import pytest
from datetime import datetime
from pydantic import ValidationError

from app.models import (
    Status, Channel, Provider, ReasonCode, ErrorCode,
    AgentRequest, AgentSuccessResponse, AgentErrorResponse,
    GraphState, DeliveryInfo, Payload, Brand, Creator
)


class TestEnums:
    """Test enum values."""
    
    def test_status_enum(self):
        """Test Status enum values."""
        assert Status.CONNECTING == "connecting"
        assert Status.NEGOTIATING == "negotiating"
        assert Status.SAMPLE_REQUESTING == "sample_requesting"
        assert len(Status) == 10  # Total number of statuses
    
    def test_channel_enum(self):
        """Test Channel enum values."""
        assert Channel.EMAIL == "email"
        assert Channel.FEISHU == "feishu"
        assert Channel.WHATSAPP == "whatsapp"
    
    def test_provider_enum(self):
        """Test Provider enum values."""
        assert Provider.ZOHO_CAMPAIGNS == "zoho_campaigns"
        assert Provider.FEISHU_IM == "feishu_im"
        assert Provider.WHATSAPP_CLOUD == "whatsapp_cloud"
    
    def test_reason_code_enum(self):
        """Test ReasonCode enum values."""
        assert ReasonCode.PARSE == "PARSE"
        assert ReasonCode.COUNTER_OFFER == "COUNTER_OFFER"
        assert ReasonCode.NEGOTIATION_ACCEPT == "NEGOTIATION_ACCEPT"
    
    def test_error_code_enum(self):
        """Test ErrorCode enum values."""
        assert ErrorCode.INVALID_INPUT == "INVALID_INPUT"
        assert ErrorCode.HUMAN_REVIEW_REQUIRED == "HUMAN_REVIEW_REQUIRED"
        assert ErrorCode.INTERNAL_ERROR == "INTERNAL_ERROR"


class TestModels:
    """Test Pydantic models."""
    
    def test_delivery_info_valid(self):
        """Test valid DeliveryInfo."""
        delivery = DeliveryInfo(
            channel=Channel.EMAIL,
            provider=Provider.ZOHO_CAMPAIGNS,
            template_key="test_template"
        )
        
        assert delivery.channel == Channel.EMAIL
        assert delivery.provider == Provider.ZOHO_CAMPAIGNS
        assert delivery.template_key == "test_template"
    
    def test_delivery_info_feishu_with_chat_id(self):
        """Test DeliveryInfo for Feishu with chat_id."""
        delivery = DeliveryInfo(
            channel=Channel.FEISHU,
            provider=Provider.FEISHU_IM,
            chat_id="test_chat_id"
        )
        
        assert delivery.channel == Channel.FEISHU
        assert delivery.chat_id == "test_chat_id"
    
    def test_brand_model(self):
        """Test Brand model."""
        brand = Brand(
            brand_id="test_brand",
            budget_max=500.0
        )
        
        assert brand.brand_id == "test_brand"
        assert brand.budget_max == 500.0
    
    def test_creator_model(self):
        """Test Creator model."""
        creator = Creator(
            profile="TestCreator",
            state="active",
            tags=["tech", "lifestyle"]
        )
        
        assert creator.profile == "TestCreator"
        assert creator.state == "active"
        assert len(creator.tags) == 2
    
    def test_payload_model(self):
        """Test Payload model."""
        payload = Payload(
            text="Test message",
            brand=Brand(brand_id="test_brand"),
            creator=Creator(profile="TestCreator")
        )
        
        assert payload.text == "Test message"
        assert payload.brand.brand_id == "test_brand"
        assert payload.creator.profile == "TestCreator"
    
    def test_agent_request_valid(self):
        """Test valid AgentRequest."""
        request = AgentRequest(
            ticket_id="test_ticket",
            campaignkey="test_campaign",
            creator_id="test_creator",
            status=Status.CONNECTING,
            delivery=DeliveryInfo(channel=Channel.EMAIL),
            payload=Payload(text="Test message")
        )
        
        assert request.ticket_id == "test_ticket"
        assert request.campaignkey == "test_campaign"
        assert request.status == Status.CONNECTING
    
    def test_agent_request_missing_required(self):
        """Test AgentRequest with missing required fields."""
        with pytest.raises(ValidationError):
            AgentRequest(
                # Missing campaignkey
                creator_id="test_creator",
                status=Status.CONNECTING,
                delivery=DeliveryInfo(channel=Channel.EMAIL),
                payload=Payload()
            )
    
    def test_agent_success_response(self):
        """Test AgentSuccessResponse."""
        from app.models import AgentResponseData, Dispatch, ModelMeta
        
        response = AgentSuccessResponse(
            data=AgentResponseData(
                campaignkey="test_campaign",
                creator_id="test_creator",
                status=Status.NEGOTIATING,
                dispatch=Dispatch(
                    reason_code=ReasonCode.COUNTER_OFFER,
                    reason_detail="Test counter offer"
                ),
                model_meta=ModelMeta()
            )
        )
        
        assert response.ok is True
        assert response.data.status == Status.NEGOTIATING
        assert response.data.dispatch.reason_code == ReasonCode.COUNTER_OFFER
    
    def test_agent_error_response(self):
        """Test AgentErrorResponse."""
        from app.models import AgentError
        
        response = AgentErrorResponse(
            error=AgentError(
                ticket_id="test_ticket",
                code=ErrorCode.INVALID_INPUT,
                message="Test error message"
            )
        )
        
        assert response.ok is False
        assert response.error.code == ErrorCode.INVALID_INPUT
        assert response.error.message == "Test error message"
    
    def test_graph_state_model(self):
        """Test GraphState model."""
        state = GraphState(
            campaignkey="test_campaign",
            creator_id="test_creator",
            status=Status.CONNECTING,
            delivery=DeliveryInfo(channel=Channel.EMAIL),
            payload=Payload(text="Test message")
        )
        
        assert state.campaignkey == "test_campaign"
        assert state.status == Status.CONNECTING
        assert state.enriched_context == {}  # Default empty dict
        assert state.error_code is None
    
    def test_graph_state_with_error(self):
        """Test GraphState with error."""
        state = GraphState(
            campaignkey="test_campaign",
            creator_id="test_creator",
            status=Status.CONNECTING,
            delivery=DeliveryInfo(channel=Channel.EMAIL),
            payload=Payload(),
            error_code=ErrorCode.INVALID_INPUT,
            error_message="Test error"
        )
        
        assert state.error_code == ErrorCode.INVALID_INPUT
        assert state.error_message == "Test error"


class TestModelValidation:
    """Test model validation."""
    
    def test_invalid_status(self):
        """Test invalid status value."""
        with pytest.raises(ValidationError):
            AgentRequest(
                campaignkey="test_campaign",
                creator_id="test_creator",
                status="invalid_status",  # Invalid enum value
                delivery=DeliveryInfo(channel=Channel.EMAIL),
                payload=Payload()
            )
    
    def test_invalid_channel(self):
        """Test invalid channel value."""
        with pytest.raises(ValidationError):
            DeliveryInfo(
                channel="invalid_channel",  # Invalid enum value
                provider=Provider.ZOHO_CAMPAIGNS
            )
    
    def test_empty_required_string(self):
        """Test empty required string fields."""
        with pytest.raises(ValidationError):
            AgentRequest(
                campaignkey="",  # Empty string
                creator_id="test_creator",
                status=Status.CONNECTING,
                delivery=DeliveryInfo(channel=Channel.EMAIL),
                payload=Payload()
            )
    
    def test_optional_fields(self):
        """Test optional fields can be None."""
        request = AgentRequest(
            ticket_id=None,  # Optional field
            campaignkey="test_campaign",
            creator_id="test_creator",
            status=Status.CONNECTING,
            delivery=DeliveryInfo(
                channel=Channel.EMAIL,
                provider=None,  # Optional field
                template_key=None  # Optional field
            ),
            payload=Payload(
                text=None,  # Optional field
                brand=None,  # Optional field
                creator=None  # Optional field
            )
        )
        
        assert request.ticket_id is None
        assert request.delivery.provider is None
        assert request.payload.text is None
    
    def test_model_serialization(self):
        """Test model serialization to dict."""
        request = AgentRequest(
            campaignkey="test_campaign",
            creator_id="test_creator",
            status=Status.CONNECTING,
            delivery=DeliveryInfo(channel=Channel.EMAIL),
            payload=Payload(text="Test message")
        )
        
        data = request.dict()
        
        assert data["campaignkey"] == "test_campaign"
        assert data["status"] == "connecting"  # Enum serialized as string
        assert data["delivery"]["channel"] == "email"
    
    def test_model_json_schema(self):
        """Test model JSON schema generation."""
        schema = AgentRequest.schema()
        
        assert "properties" in schema
        assert "campaignkey" in schema["properties"]
        assert "required" in schema
        assert "campaignkey" in schema["required"]
