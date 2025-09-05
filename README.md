# AI Agent Reply Service

AI-powered agent for creator outreach conversations using LangGraph workflow orchestration.

## Features

- **Multi-stage Workflow**: Complete creator outreach lifecycle from initial contact to collaboration completion
- **LangGraph Integration**: Sophisticated workflow orchestration with conditional routing
- **Content Analysis**: AI-powered analysis of creator responses and intent detection
- **Content Moderation**: Automated detection of sensitive content and policy violations
- **Template System**: Dynamic message generation with contextual templates
- **Database Integration**: Context enrichment from brand, creator, and campaign data
- **Error Handling**: Comprehensive error handling with human review triggers

## Architecture

### Workflow Stages

1. **Input Validation** - Validate request parameters and required fields
2. **Context Enrichment** - Enrich context from database (brands, creators, campaigns)
3. **Status Routing** - Route processing based on current conversation status
4. **Content Analysis** - Analyze creator responses using LLM
5. **Decision Making** - Business logic decisions based on analysis
6. **Message Generation** - Generate contextual responses using templates
7. **Output Preparation** - Format final response with metadata

### Status States

- `connecting` - Initial outreach and quote requests
- `negotiating` - Price negotiation phase
- `sample_requesting` - Sample application invitations
- `shipment_awaiting` - Waiting for sample shipment
- `sample_shipped` - Sample in transit
- `sample_delivered` - Sample delivered, content creation phase
- `draft_submitted` - Content review and approval
- `post_pending` - Ready for publishing
- `posted` - Content published
- `end` - Collaboration completed

## Installation

### Using Docker (Recommended)

1. Clone the repository:
```bash
git clone <repository-url>
cd ai-agent-reply
```

2. Set up environment variables:
```bash
cp env.example .env
# Edit .env with your configuration
```

3. Start services:
```bash
docker-compose up -d
```

### Manual Installation

1. Install Python 3.11+
2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Set up database:
```bash
# Create MySQL database and run db/init.sql
mysql -u root -p < db/init.sql
```

4. Configure environment:
```bash
cp env.example .env
# Edit .env file
```

5. Run the service:
```bash
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

## Configuration

### Environment Variables

- `DATABASE_URL` - MySQL database connection string
- `REDIS_URL` - Redis connection string
- `OPENAI_API_KEY` - OpenAI API key for LLM services
- `OPENAI_MODEL` - OpenAI model to use (default: gpt-4)
- `DEBUG` - Enable debug mode
- `LOG_LEVEL` - Logging level (DEBUG, INFO, WARNING, ERROR)

### Content Moderation

Edit `sensitive_words.txt` to customize sensitive word detection:
```
fraud
scam
illegal
# Add more words...
```

## API Usage

### POST /api/v1/ai/agent/reply

Main endpoint for processing agent replies.

**Headers:**
- `X-Idempotency-Key` (required) - Unique key to prevent duplicate processing

**Request Body:**
```json
{
  "ticket_id": "t_123",
  "campaignkey": "camp_001",
  "creator_id": "creator_001",
  "status": "connecting",
  "delivery": {
    "channel": "email",
    "provider": "zoho_campaigns"
  },
  "payload": {
    "text": "My rate is 350 USD for one TikTok video",
    "brand": {
      "brand_id": "brand_001",
      "budget_max": 300
    },
    "creator": {
      "profile": "TechReviewer123"
    }
  }
}
```

**Success Response:**
```json
{
  "ok": true,
  "data": {
    "ticket_id": "t_123",
    "campaignkey": "camp_001",
    "creator_id": "creator_001",
    "status": "negotiating",
    "dispatch": {
      "reason_code": "COUNTER_OFFER",
      "reason_detail": "Creator quoted 350; proposing 300 as counter per backend rule."
    },
    "message": {
      "subject": "Re: Collaboration proposal",
      "body_text": "Hi, thanks for the quote...",
      "body_html": "<p>Hi, thanks for the quote...</p>",
      "channel": "email",
      "provider": "zoho_campaigns"
    },
    "parsed": {
      "quote_price": 350,
      "currency": "USD",
      "intent": "counter_offer",
      "sentiment": "positive"
    },
    "model_meta": {
      "ver": "langgraph:v0.3+llm",
      "ts": "2024-01-15T10:30:00Z"
    }
  }
}
```

**Error Response:**
```json
{
  "ok": false,
  "error": {
    "ticket_id": "t_123",
    "code": "HUMAN_REVIEW_REQUIRED",
    "message": "Content requires human review: Quote price exceeds budget by 40%"
  }
}
```

### Error Codes

- `INVALID_INPUT` - Invalid or missing required parameters
- `UNSUPPORTED_STATUS` - Unsupported status value
- `GENERATION_FAILED` - LLM generation failed
- `TAB_FAILED` - Missing TAP link for sample requesting
- `SHIPPING_STATUS_FAILED` - Missing tracking information
- `HUMAN_REVIEW_REQUIRED` - Content requires human review
- `INTERNAL_ERROR` - Unexpected server error

## Development

### Running Tests

```bash
pytest tests/ -v
```

### Code Formatting

```bash
black app/ tests/
isort app/ tests/
```

### Type Checking

```bash
mypy app/
```

## Monitoring

### Health Checks

- `GET /health` - Service health status
- `GET /api/v1/ai/agent/health` - Agent-specific health check

### Logging

Logs are written to:
- Console (structured JSON in production)
- File: `logs/ai_agent.log` (configurable)

### Metrics

Key metrics tracked:
- Request processing time
- Success/error rates by status
- Content moderation triggers
- LLM generation performance

## Production Deployment

### Docker Compose (Recommended)

```bash
# Production deployment
docker-compose -f docker-compose.prod.yml up -d
```

### Kubernetes

See `k8s/` directory for Kubernetes manifests.

### Environment Considerations

- Use strong database passwords
- Configure proper CORS origins
- Set up SSL/TLS termination
- Configure log rotation
- Set up monitoring and alerting

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make changes with tests
4. Submit a pull request

## License

[Your License Here]
