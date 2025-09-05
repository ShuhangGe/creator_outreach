"""
Tests for API endpoints.
"""
import pytest
from fastapi.testclient import TestClient
from unittest.mock import AsyncMock, patch

from app.main import app
from app.models import Status, Channel, Provider


@pytest.fixture
def client():
    """Create test client."""
    return TestClient(app)


@pytest.fixture
def sample_request():
    """Sample API request."""
    return {
        "ticket_id": "test_ticket_123",
        "campaignkey": "test_campaign_123",
        "creator_id": "test_creator_123",
        "status": "connecting",
        "delivery": {
            "channel": "email",
            "provider": "zoho_campaigns"
        },
        "payload": {
            "text": "My rate is 350 USD for one TikTok video",
            "brand": {
                "brand_id": "test_brand_123",
                "budget_max": 300
            },
            "creator": {
                "profile": "TestCreator"
            }
        }
    }


def test_health_check(client):
    """Test health check endpoint."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "service" in data
    assert "version" in data


def test_root_endpoint(client):
    """Test root endpoint."""
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert "service" in data
    assert "version" in data
    assert "status" in data


def test_agent_health_check(client):
    """Test agent health check endpoint."""
    response = client.get("/api/v1/ai/agent/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"


def test_missing_idempotency_key(client, sample_request):
    """Test request without idempotency key."""
    response = client.post("/api/v1/ai/agent/reply", json=sample_request)
    assert response.status_code == 422  # Validation error


@patch('app.graph.workflow.compiled_workflow.ainvoke')
@patch('app.services.database_service.database_service.save_agent_interaction')
def test_successful_agent_reply(mock_save_interaction, mock_workflow, client, sample_request):
    """Test successful agent reply."""
    # Mock workflow response
    from app.models import GraphState, Dispatch, ReasonCode, Message
    
    mock_result = GraphState(
        campaignkey=sample_request["campaignkey"],
        creator_id=sample_request["creator_id"],
        status=Status.CONNECTING,
        delivery=sample_request["delivery"],
        payload=sample_request["payload"],
        next_status=Status.NEGOTIATING,
        dispatch=Dispatch(
            reason_code=ReasonCode.COUNTER_OFFER,
            reason_detail="Creator quoted 350; proposing 300 as counter"
        ),
        message=Message(
            subject="Re: Collaboration proposal",
            body_text="Thanks for your quote...",
            body_html="<p>Thanks for your quote...</p>",
            channel=Channel.EMAIL,
            provider=Provider.ZOHO_CAMPAIGNS
        )
    )
    
    mock_workflow.return_value = mock_result
    mock_save_interaction.return_value = None
    
    headers = {"X-Idempotency-Key": "test-key-123"}
    response = client.post("/api/v1/ai/agent/reply", json=sample_request, headers=headers)
    
    assert response.status_code == 200
    data = response.json()
    assert data["ok"] is True
    assert "data" in data
    assert data["data"]["status"] == "negotiating"
    assert data["data"]["dispatch"]["reason_code"] == "COUNTER_OFFER"


@patch('app.graph.workflow.compiled_workflow.ainvoke')
@patch('app.services.database_service.database_service.save_agent_interaction')
def test_error_response(mock_save_interaction, mock_workflow, client, sample_request):
    """Test error response from workflow."""
    from app.models import GraphState, ErrorCode
    
    mock_result = GraphState(
        campaignkey=sample_request["campaignkey"],
        creator_id=sample_request["creator_id"],
        status=Status.CONNECTING,
        delivery=sample_request["delivery"],
        payload=sample_request["payload"],
        error_code=ErrorCode.HUMAN_REVIEW_REQUIRED,
        error_message="Content requires human review"
    )
    
    mock_workflow.return_value = mock_result
    mock_save_interaction.return_value = None
    
    headers = {"X-Idempotency-Key": "test-key-123"}
    response = client.post("/api/v1/ai/agent/reply", json=sample_request, headers=headers)
    
    assert response.status_code == 200
    data = response.json()
    assert data["ok"] is False
    assert "error" in data
    assert data["error"]["code"] == "HUMAN_REVIEW_REQUIRED"


def test_invalid_request_data(client):
    """Test invalid request data."""
    invalid_request = {
        "campaignkey": "",  # Empty required field
        "creator_id": "test_creator",
        "status": "invalid_status",  # Invalid status
        "delivery": {
            "channel": "invalid_channel"  # Invalid channel
        },
        "payload": {}
    }
    
    headers = {"X-Idempotency-Key": "test-key-123"}
    response = client.post("/api/v1/ai/agent/reply", json=invalid_request, headers=headers)
    
    assert response.status_code == 422  # Validation error


def test_get_ticket_status(client):
    """Test get ticket status endpoint."""
    response = client.get("/api/v1/ai/agent/status/test_ticket_123")
    assert response.status_code == 200
    data = response.json()
    assert "ticket_id" in data
    assert "status" in data


@patch('app.graph.workflow.compiled_workflow.ainvoke')
def test_workflow_exception(mock_workflow, client, sample_request):
    """Test handling of workflow exceptions."""
    mock_workflow.side_effect = Exception("Workflow error")
    
    headers = {"X-Idempotency-Key": "test-key-123"}
    response = client.post("/api/v1/ai/agent/reply", json=sample_request, headers=headers)
    
    assert response.status_code == 200
    data = response.json()
    assert data["ok"] is False
    assert data["error"]["code"] == "INTERNAL_ERROR"
