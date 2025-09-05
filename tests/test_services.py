"""
Tests for service modules.
"""
import pytest
from unittest.mock import AsyncMock, patch, MagicMock

from app.services.content_moderation import ContentModerationService
from app.services.llm_service import LLMService
from app.models import Channel, ReasonCode


@pytest.fixture
def content_moderation_service():
    """Create content moderation service."""
    return ContentModerationService()


@pytest.fixture
def llm_service():
    """Create LLM service."""
    with patch('app.services.llm_service.ChatOpenAI') as mock_llm:
        mock_instance = MagicMock()
        mock_llm.return_value = mock_instance
        return LLMService()


class TestContentModerationService:
    """Tests for content moderation service."""
    
    def test_check_content_safe(self, content_moderation_service):
        """Test safe content."""
        text = "I would love to collaborate with your brand"
        context = {}
        
        is_safe, violations = content_moderation_service.check_content(text, context)
        
        assert is_safe is True
        assert len(violations) == 0
    
    def test_check_content_sensitive_words(self, content_moderation_service):
        """Test content with sensitive words."""
        text = "This is a fraud scheme"
        context = {}
        
        is_safe, violations = content_moderation_service.check_content(text, context)
        
        assert is_safe is False
        assert len(violations) > 0
        assert any("sensitive word" in v.lower() for v in violations)
    
    def test_check_budget_threshold(self, content_moderation_service):
        """Test budget threshold violation."""
        text = "My rate is 500 USD"
        context = {
            "analysis_result": {"quote_price": 500},
            "brand": {"budget_max": 300}
        }
        
        is_safe, violations = content_moderation_service.check_content(text, context)
        
        assert is_safe is False
        assert any("budget" in v.lower() for v in violations)
    
    def test_human_review_required(self, content_moderation_service):
        """Test human review requirement."""
        violations = ["Contains legal clause pattern", "Budget exceeded"]
        
        requires_review = content_moderation_service.is_human_review_required(violations)
        
        assert requires_review is True
    
    def test_no_human_review_required(self, content_moderation_service):
        """Test when human review is not required."""
        violations = ["Minor content issue"]
        
        requires_review = content_moderation_service.is_human_review_required(violations)
        
        assert requires_review is False


class TestLLMService:
    """Tests for LLM service."""
    
    @pytest.mark.asyncio
    async def test_analyze_content(self, llm_service):
        """Test content analysis."""
        with patch.object(llm_service.llm, 'ainvoke') as mock_invoke:
            mock_response = MagicMock()
            mock_response.content = '{"intent": "counter_offer", "sentiment": "positive", "quote_price": 350, "currency": "USD"}'
            mock_invoke.return_value = mock_response
            
            text = "My rate is 350 USD for one TikTok video"
            context = {"brand_name": "Test Brand"}
            
            result = await llm_service.analyze_content(text, context)
            
            assert result["intent"] == "counter_offer"
            assert result["quote_price"] == 350
            assert result["currency"] == "USD"
    
    @pytest.mark.asyncio
    async def test_analyze_content_error(self, llm_service):
        """Test content analysis with error."""
        with patch.object(llm_service.llm, 'ainvoke') as mock_invoke:
            mock_invoke.side_effect = Exception("LLM error")
            
            text = "Test text"
            context = {}
            
            result = await llm_service.analyze_content(text, context)
            
            # Should return default values on error
            assert result["intent"] == "unknown"
            assert result["sentiment"] == "neutral"
    
    @pytest.mark.asyncio
    async def test_generate_message(self, llm_service):
        """Test message generation."""
        with patch.object(llm_service.llm, 'ainvoke') as mock_invoke:
            mock_response = MagicMock()
            mock_response.content = '{"subject": "Re: Collaboration", "body_text": "Thank you for your interest", "body_html": "<p>Thank you for your interest</p>"}'
            mock_invoke.return_value = mock_response
            
            reason_code = ReasonCode.COUNTER_OFFER
            channel = Channel.EMAIL
            context = {
                "brand": {"brand_id": "test_brand"},
                "creator": {"profile": "test_creator"},
                "pricing_rule": {"quote_price": "300"}
            }
            
            result = await llm_service.generate_message(reason_code, channel, context)
            
            assert result["subject"] == "Re: Collaboration"
            assert result["body_text"] is not None
            assert result["body_html"] is not None
    
    def test_get_template_key(self, llm_service):
        """Test template key retrieval."""
        template_key = llm_service._get_template_key(ReasonCode.COUNTER_OFFER)
        assert template_key == "tpl_nego_counter_offer"
        
        template_key = llm_service._get_template_key(ReasonCode.SAMPLE_INVITE)
        assert template_key == "tpl_sample_invite"
    
    def test_prepare_template_context(self, llm_service):
        """Test template context preparation."""
        context = {
            "brand": {"brand_id": "test_brand", "budget_max": 300},
            "creator": {"profile": "test_creator"},
            "pricing_rule": {"quote_price": "250"},
            "analysis_result": {"quote_price": 350}
        }
        
        template_context = llm_service._prepare_template_context(
            context, ReasonCode.COUNTER_OFFER
        )
        
        assert template_context["brand_name"] == "test_brand"
        assert template_context["creator_profile"] == "test_creator"
        assert template_context["our_budget"] == "250"
        assert template_context["creator_quote"] == 350


@pytest.mark.asyncio
@patch('app.services.database_service.database_service.SessionLocal')
async def test_database_service_enrich_brand_context(mock_session):
    """Test database service brand context enrichment."""
    from app.services.database_service import DatabaseService
    
    # Mock database response
    mock_result = MagicMock()
    mock_result.brand_name = "Test Brand"
    mock_result.budget_max = 500.0
    mock_result.industry = "Technology"
    mock_result.preferred_creator_types = '["tech", "lifestyle"]'
    mock_result.collaboration_history = '{}'
    mock_result.brand_guidelines = "Professional content"
    
    mock_session_instance = MagicMock()
    mock_session_instance.__enter__.return_value = mock_session_instance
    mock_session_instance.execute.return_value.fetchone.return_value = mock_result
    mock_session.return_value = mock_session_instance
    
    db_service = DatabaseService()
    result = await db_service.enrich_brand_context("test_brand")
    
    assert result["brand_name"] == "Test Brand"
    assert result["budget_max"] == 500.0
    assert result["industry"] == "Technology"


@pytest.mark.asyncio 
@patch('app.services.database_service.database_service.SessionLocal')
async def test_database_service_brand_not_found(mock_session):
    """Test database service when brand not found."""
    from app.services.database_service import DatabaseService
    
    mock_session_instance = MagicMock()
    mock_session_instance.__enter__.return_value = mock_session_instance
    mock_session_instance.execute.return_value.fetchone.return_value = None
    mock_session.return_value = mock_session_instance
    
    db_service = DatabaseService()
    result = await db_service.enrich_brand_context("nonexistent_brand")
    
    assert result == {}
