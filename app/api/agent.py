"""
FastAPI endpoints for AI Agent Reply service.
"""
import time
from datetime import datetime
from typing import Union

from fastapi import APIRouter, HTTPException, Header, Depends
from loguru import logger

from app.models import (
    AgentRequest, AgentSuccessResponse, AgentErrorResponse,
    GraphState, AgentResponseData, AgentError, ModelMeta, ErrorCode
)
from app.graph.workflow import compiled_workflow
from app.services.database_service import database_service

router = APIRouter()


def get_idempotency_key(x_idempotency_key: str = Header(...)) -> str:
    """Get and validate idempotency key from header."""
    if not x_idempotency_key:
        raise HTTPException(status_code=400, detail="X-Idempotency-Key header is required")
    return x_idempotency_key


@router.post(
    "/reply",
    response_model=Union[AgentSuccessResponse, AgentErrorResponse],
    summary="AI Agent Reply",
    description="Generate AI-powered replies for creator outreach conversations"
)
async def agent_reply(
    request: AgentRequest,
    idempotency_key: str = Depends(get_idempotency_key)
) -> Union[AgentSuccessResponse, AgentErrorResponse]:
    """
    AI Agent Reply endpoint.
    
    This endpoint processes creator outreach conversations and generates appropriate
    responses based on the current status and context.
    """
    start_time = time.time()
    
    logger.info(f"Processing agent reply request: campaign={request.campaignkey}, "
                f"creator={request.creator_id}, status={request.status}")
    
    try:
        # Create initial state from request
        state = GraphState(
            ticket_id=request.ticket_id,
            campaignkey=request.campaignkey,
            creator_id=request.creator_id,
            status=request.status,
            delivery=request.delivery,
            payload=request.payload
        )
        
        # Execute workflow
        result = await compiled_workflow.ainvoke(state)
        
        processing_time = time.time() - start_time
        
        # Handle error cases
        if result.error_code:
            error_response = AgentErrorResponse(
                error=AgentError(
                    ticket_id=request.ticket_id,
                    code=result.error_code,
                    message=result.error_message
                )
            )
            
            # Log error for analytics
            await _log_interaction(
                request, 
                error_response.dict(), 
                processing_time, 
                success=False
            )
            
            logger.error(f"Agent reply failed: {result.error_code} - {result.error_message}")
            return error_response
        
        # Create success response
        response_data = AgentResponseData(
            ticket_id=request.ticket_id,
            campaignkey=request.campaignkey,
            creator_id=request.creator_id,
            status=result.next_status or request.status,
            dispatch=result.dispatch,
            message=result.message,
            parsed=result.parsed,
            model_meta=ModelMeta(
                ver="langgraph:v0.3+llm",
                ts=datetime.now()
            )
        )
        
        success_response = AgentSuccessResponse(data=response_data)
        
        # Log successful interaction
        await _log_interaction(
            request, 
            success_response.dict(), 
            processing_time, 
            success=True
        )
        
        logger.info(f"Agent reply completed successfully in {processing_time:.2f}s: "
                   f"reason_code={result.dispatch.reason_code}")
        
        return success_response
        
    except Exception as e:
        processing_time = time.time() - start_time
        logger.error(f"Unexpected error in agent reply: {e}")
        
        error_response = AgentErrorResponse(
            error=AgentError(
                ticket_id=request.ticket_id,
                code=ErrorCode.INTERNAL_ERROR,
                message=f"Internal server error: {str(e)}"
            )
        )
        
        # Log error
        await _log_interaction(
            request, 
            error_response.dict(), 
            processing_time, 
            success=False
        )
        
        return error_response


async def _log_interaction(
    request: AgentRequest, 
    response: dict, 
    processing_time: float, 
    success: bool
):
    """Log interaction for analytics and monitoring."""
    try:
        await database_service.save_agent_interaction(
            ticket_id=request.ticket_id,
            campaignkey=request.campaignkey,
            creator_id=request.creator_id,
            input_data=request.dict(),
            output_data=response,
            processing_time=processing_time
        )
    except Exception as e:
        logger.error(f"Failed to log interaction: {e}")


@router.get("/health", summary="Health Check")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": "ai-agent-reply",
        "version": "1.0.0",
        "timestamp": datetime.now().isoformat()
    }


@router.get("/status/{ticket_id}", summary="Get Ticket Status")
async def get_ticket_status(ticket_id: str):
    """Get current status of a ticket."""
    try:
        # This would typically query the database for ticket status
        # For now, return a placeholder response
        return {
            "ticket_id": ticket_id,
            "status": "active",
            "last_updated": datetime.now().isoformat()
        }
    except Exception as e:
        logger.error(f"Error getting ticket status: {e}")
        raise HTTPException(status_code=500, detail="Failed to get ticket status")
