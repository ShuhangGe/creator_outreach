#!/usr/bin/env python3
"""
Example script to test the AI Agent Reply service.
"""
import asyncio
import json
from typing import Dict, Any

import httpx
from loguru import logger


async def test_agent_reply():
    """Test the agent reply endpoint with sample data."""
    
    base_url = "http://localhost:8000"
    
    # Sample request data
    sample_requests = [
        {
            "name": "Initial Outreach",
            "data": {
                "ticket_id": "example_ticket_001",
                "campaignkey": "camp_001",
                "creator_id": "creator_001", 
                "status": "connecting",
                "delivery": {
                    "channel": "email",
                    "provider": "zoho_campaigns"
                },
                "payload": {
                    "brand": {
                        "brand_id": "brand_001",
                        "budget_max": 500
                    },
                    "creator": {
                        "profile": "TechReviewer123"
                    }
                }
            }
        },
        {
            "name": "Creator Quote Response",
            "data": {
                "ticket_id": "example_ticket_002",
                "campaignkey": "camp_001",
                "creator_id": "creator_001",
                "status": "negotiating",
                "delivery": {
                    "channel": "email",
                    "provider": "zoho_campaigns"
                },
                "payload": {
                    "text": "Thank you for reaching out! My rate is 350 USD for one TikTok video.",
                    "brand": {
                        "brand_id": "brand_001",
                        "budget_max": 300
                    },
                    "creator": {
                        "profile": "TechReviewer123"
                    },
                    "pricing_rule": {
                        "has_bargained": False,
                        "quote_price": "300",
                        "price_rule": "ask_creator_minus_30",
                        "decision_note": "Creator quote exceeds budget, proposing counter offer"
                    }
                }
            }
        },
        {
            "name": "Sample Request",
            "data": {
                "ticket_id": "example_ticket_003",
                "campaignkey": "camp_001", 
                "creator_id": "creator_001",
                "status": "sample_requesting",
                "delivery": {
                    "channel": "email",
                    "provider": "zoho_campaigns"
                },
                "payload": {
                    "brand": {
                        "brand_id": "brand_001"
                    },
                    "creator": {
                        "profile": "TechReviewer123"
                    },
                    "tap": {
                        "link": "https://tap.example.com/apply/12345",
                        "tap_status": "pending"
                    }
                }
            }
        },
        {
            "name": "Feishu Brand Notification",
            "data": {
                "ticket_id": "example_ticket_004",
                "campaignkey": "camp_001",
                "creator_id": "creator_001",
                "status": "shipment_awaiting",
                "delivery": {
                    "channel": "feishu",
                    "provider": "feishu_im",
                    "chat_id": "oc_example_chat_id",
                    "template_key": "tpl_brand_ping_feishu"
                },
                "payload": {
                    "tap": {
                        "tap_status": "approved"
                    }
                }
            }
        }
    ]
    
    async with httpx.AsyncClient() as client:
        # Test health check first
        logger.info("Testing health check...")
        try:
            response = await client.get(f"{base_url}/health")
            if response.status_code == 200:
                logger.success("✓ Health check passed")
                print(json.dumps(response.json(), indent=2))
            else:
                logger.error(f"✗ Health check failed: {response.status_code}")
                return
        except Exception as e:
            logger.error(f"✗ Cannot connect to service: {e}")
            logger.info("Make sure the service is running: uvicorn app.main:app --reload")
            return
        
        print("\n" + "="*60)
        
        # Test each sample request
        for i, test_case in enumerate(sample_requests, 1):
            logger.info(f"Testing {test_case['name']}...")
            
            headers = {
                "X-Idempotency-Key": f"example-key-{i}",
                "Content-Type": "application/json"
            }
            
            try:
                response = await client.post(
                    f"{base_url}/api/v1/ai/agent/reply",
                    json=test_case["data"],
                    headers=headers,
                    timeout=30.0
                )
                
                if response.status_code == 200:
                    result = response.json()
                    if result.get("ok"):
                        logger.success(f"✓ {test_case['name']} - Success")
                        data = result["data"]
                        print(f"Status: {data['status']}")
                        print(f"Reason: {data['dispatch']['reason_code']} - {data['dispatch']['reason_detail']}")
                        if data.get("message"):
                            print(f"Subject: {data['message'].get('subject', 'N/A')}")
                        if data.get("parsed"):
                            print(f"Parsed: {data['parsed']}")
                    else:
                        logger.warning(f"⚠ {test_case['name']} - Error Response")
                        error = result["error"]
                        print(f"Error: {error['code']} - {error['message']}")
                else:
                    logger.error(f"✗ {test_case['name']} - HTTP {response.status_code}")
                    print(f"Response: {response.text}")
                
            except Exception as e:
                logger.error(f"✗ {test_case['name']} - Exception: {e}")
            
            print("-" * 60)


async def test_invalid_requests():
    """Test invalid request scenarios."""
    
    base_url = "http://localhost:8000"
    
    invalid_requests = [
        {
            "name": "Missing Idempotency Key",
            "data": {
                "campaignkey": "test",
                "creator_id": "test",
                "status": "connecting",
                "delivery": {"channel": "email"},
                "payload": {}
            },
            "headers": {}  # No idempotency key
        },
        {
            "name": "Invalid Status",
            "data": {
                "campaignkey": "test",
                "creator_id": "test", 
                "status": "invalid_status",
                "delivery": {"channel": "email"},
                "payload": {}
            },
            "headers": {"X-Idempotency-Key": "test-invalid-1"}
        },
        {
            "name": "Missing Required Fields",
            "data": {
                "status": "connecting",
                "delivery": {"channel": "email"},
                "payload": {}
                # Missing campaignkey and creator_id
            },
            "headers": {"X-Idempotency-Key": "test-invalid-2"}
        },
        {
            "name": "Feishu Without Chat ID",
            "data": {
                "campaignkey": "test",
                "creator_id": "test",
                "status": "connecting", 
                "delivery": {"channel": "feishu"},  # Missing chat_id
                "payload": {}
            },
            "headers": {"X-Idempotency-Key": "test-invalid-3"}
        }
    ]
    
    logger.info("\nTesting invalid request scenarios...")
    print("="*60)
    
    async with httpx.AsyncClient() as client:
        for test_case in invalid_requests:
            logger.info(f"Testing {test_case['name']}...")
            
            try:
                response = await client.post(
                    f"{base_url}/api/v1/ai/agent/reply",
                    json=test_case["data"],
                    headers=test_case["headers"],
                    timeout=10.0
                )
                
                if response.status_code in [400, 422]:
                    logger.success(f"✓ {test_case['name']} - Correctly rejected")
                    print(f"Status: {response.status_code}")
                else:
                    logger.warning(f"⚠ {test_case['name']} - Unexpected status: {response.status_code}")
                    print(f"Response: {response.text[:200]}...")
                
            except Exception as e:
                logger.error(f"✗ {test_case['name']} - Exception: {e}")
            
            print("-" * 60)


async def main():
    """Main test function."""
    logger.info("Starting AI Agent Reply Service Tests")
    logger.info("Make sure the service is running on http://localhost:8000")
    
    await test_agent_reply()
    await test_invalid_requests()
    
    logger.info("Tests completed!")


if __name__ == "__main__":
    asyncio.run(main())
