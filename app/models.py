"""
Data models for AI Agent Reply service.
"""
from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional, Any, Union

from pydantic import BaseModel, Field


class Status(str, Enum):
    """Global status machine states."""
    CONNECTING = "connecting"
    NEGOTIATING = "negotiating"
    SAMPLE_REQUESTING = "sample_requesting"
    SHIPMENT_AWAITING = "shipment_awaiting"
    SAMPLE_SHIPPED = "sample_shipped"
    SAMPLE_DELIVERED = "sample_delivered"
    DRAFT_SUBMITTED = "draft_submitted"
    POST_PENDING = "post_pending"
    POSTED = "posted"
    END = "end"


class Channel(str, Enum):
    """Communication channels."""
    EMAIL = "email"
    FEISHU = "feishu"
    WHATSAPP = "whatsapp"


class Provider(str, Enum):
    """Service providers."""
    ZOHO_CAMPAIGNS = "zoho_campaigns"
    FEISHU_IM = "feishu_im"
    WHATSAPP_CLOUD = "whatsapp_cloud"


class ReasonCode(str, Enum):
    """Reason codes for dispatch."""
    PARSE = "PARSE"
    COUNTER_OFFER = "COUNTER_OFFER"
    NEGOTIATION_ACCEPT = "NEGOTIATION_ACCEPT"
    SAMPLE_INVITE = "SAMPLE_INVITE"
    BRAND_PING = "BRAND_PING"
    SHIPMENT_UPDATE = "SHIPMENT_UPDATE"
    DELIVERY_CONFIRM_CHECK = "DELIVERY_CONFIRM_CHECK"
    REMINDER = "REMINDER"
    DRAFT_RECEIVED = "DRAFT_RECEIVED"
    POST_READY = "POST_READY"
    POST_REMINDER = "POST_REMINDER"
    PUBLISH_CAPTURE = "PUBLISH_CAPTURE"
    CLOSE_THANKS = "CLOSE_THANKS"


class ErrorCode(str, Enum):
    """Error codes."""
    INVALID_INPUT = "INVALID_INPUT"
    UNSUPPORTED_STATUS = "UNSUPPORTED_STATUS"
    GENERATION_FAILED = "GENERATION_FAILED"
    TAB_FAILED = "TAB_FAILED"
    SHIPPING_STATUS_FAILED = "SHIPPING_STATUS_FAILED"
    HUMAN_REVIEW_REQUIRED = "HUMAN_REVIEW_REQUIRED"
    INTERNAL_ERROR = "INTERNAL_ERROR"


class FeedbackAction(str, Enum):
    """Feedback actions."""
    ACCEPT = "accept"
    REJECT = "reject"
    REVISE = "revise"


# Input Models
class DeliveryInfo(BaseModel):
    """Delivery information."""
    channel: Channel
    provider: Optional[Provider] = None
    chat_id: Optional[str] = None
    template_key: Optional[str] = None
    substep: Optional[str] = None


class HistoryItem(BaseModel):
    """History item."""
    content: str


class Brand(BaseModel):
    """Brand information."""
    brand_id: str
    budget_max: Optional[float] = None


class Creator(BaseModel):
    """Creator information."""
    profile: Optional[str] = None
    state: Optional[str] = None
    tags: Optional[List[str]] = None


class PricingRule(BaseModel):
    """Pricing rule information."""
    has_bargained: Optional[bool] = None
    quote_price: Optional[str] = None
    price_rule: Optional[str] = None
    decision_note: Optional[str] = None


class TAP(BaseModel):
    """TAP (sample application) information."""
    link: Optional[str] = None
    tap_status: Optional[str] = None


class Logistics(BaseModel):
    """Logistics information."""
    carrier: Optional[str] = None
    tracking_no: Optional[str] = None
    eta: Optional[str] = None
    delivered_at: Optional[str] = None
    logistics_status: Optional[str] = None


class PostedInfo(BaseModel):
    """Posted information."""
    deadline: Optional[str] = None
    caption: Optional[str] = None
    hashtag: Optional[str] = None
    ads_code: Optional[str] = None
    video_link: Optional[str] = None


class Feedback(BaseModel):
    """Feedback information."""
    action: FeedbackAction
    comment: Optional[str] = None


class Payload(BaseModel):
    """Payload information."""
    text: Optional[str] = None
    history: Optional[List[HistoryItem]] = None
    brand: Optional[Brand] = None
    creator: Optional[Creator] = None
    pricing_rule: Optional[PricingRule] = None
    tap: Optional[TAP] = None
    logistics: Optional[Logistics] = None
    posted_info: Optional[PostedInfo] = None
    feedback: Optional[Feedback] = None


class AgentRequest(BaseModel):
    """AI Agent Reply request model."""
    ticket_id: Optional[str] = None
    campaignkey: str
    creator_id: str
    status: Status
    delivery: DeliveryInfo
    payload: Payload


# Output Models
class Message(BaseModel):
    """Generated message."""
    subject: Optional[str] = None
    body_text: Optional[str] = None
    body_html: Optional[str] = None
    channel: Channel
    provider: Provider


class Dispatch(BaseModel):
    """Dispatch information."""
    reason_code: ReasonCode
    reason_detail: str


class ParsedInfo(BaseModel):
    """Parsed information from content analysis."""
    quote_price: Optional[float] = None
    currency: Optional[str] = None
    intent: Optional[str] = None
    sentiment: Optional[str] = None


class ModelMeta(BaseModel):
    """Model metadata."""
    ver: str = "langgraph:v0.3+llm"
    ts: datetime = Field(default_factory=datetime.now)


class AgentResponseData(BaseModel):
    """Successful response data."""
    ticket_id: Optional[str] = None
    campaignkey: str
    creator_id: str
    status: Status
    dispatch: Dispatch
    message: Optional[Message] = None
    parsed: Optional[ParsedInfo] = None
    model_meta: ModelMeta


class AgentSuccessResponse(BaseModel):
    """Successful response."""
    ok: bool = True
    data: AgentResponseData


class AgentError(BaseModel):
    """Error information."""
    ticket_id: Optional[str] = None
    code: ErrorCode
    message: str


class AgentErrorResponse(BaseModel):
    """Error response."""
    ok: bool = False
    error: AgentError


# Graph State Model
class GraphState(BaseModel):
    """LangGraph state model."""
    # Input fields
    ticket_id: Optional[str] = None
    campaignkey: str
    creator_id: str
    status: Status
    delivery: DeliveryInfo
    payload: Payload
    
    # Processing fields
    enriched_context: Dict[str, Any] = Field(default_factory=dict)
    analysis_result: Dict[str, Any] = Field(default_factory=dict)
    decision_result: Dict[str, Any] = Field(default_factory=dict)
    selected_template: Optional[str] = None
    
    # Output fields
    next_status: Optional[Status] = None
    dispatch: Optional[Dispatch] = None
    message: Optional[Message] = None
    parsed: Optional[ParsedInfo] = None
    
    # Error handling
    error_code: Optional[ErrorCode] = None
    error_message: Optional[str] = None
    
    class Config:
        arbitrary_types_allowed = True
