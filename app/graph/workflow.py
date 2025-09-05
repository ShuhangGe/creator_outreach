"""
LangGraph workflow definition for AI Agent Reply.
"""
from typing import Dict, Any

from langgraph.graph import StateGraph, END
from loguru import logger

from app.models import GraphState, ErrorCode
from app.graph.nodes import (
    input_validation_node,
    context_enrichment_node,
    status_router_node,
    content_analysis_node,
    decision_node,
    message_generator_node,
    output_node,
    error_node
)


def should_continue_after_validation(state: GraphState) -> str:
    """Determine next step after input validation."""
    if state.error_code:
        return "error"
    return "context_enrichment"


def should_continue_after_context_enrichment(state: GraphState) -> str:
    """Determine next step after context enrichment."""
    if state.error_code:
        return "error"
    return "status_router"


def should_continue_after_status_router(state: GraphState) -> str:
    """Determine next step after status routing."""
    if state.error_code:
        return "error"
    
    # Check if content analysis is needed
    requires_analysis = state.enriched_context.get("requires_content_analysis", False)
    if requires_analysis and state.payload.text:
        return "content_analysis"
    else:
        return "decision"


def should_continue_after_content_analysis(state: GraphState) -> str:
    """Determine next step after content analysis."""
    if state.error_code:
        return "error"
    return "decision"


def should_continue_after_decision(state: GraphState) -> str:
    """Determine next step after decision making."""
    if state.error_code:
        return "error"
    return "message_generator"


def should_continue_after_message_generator(state: GraphState) -> str:
    """Determine next step after message generation."""
    if state.error_code:
        return "error"
    return "output"


def should_continue_after_output(state: GraphState) -> str:
    """Determine next step after output preparation."""
    if state.error_code:
        return "error"
    return END


def create_workflow() -> StateGraph:
    """Create the LangGraph workflow."""
    logger.info("Creating AI Agent Reply workflow")
    
    # Create the graph
    workflow = StateGraph(GraphState)
    
    # Add nodes
    workflow.add_node("input_validation", input_validation_node)
    workflow.add_node("context_enrichment", context_enrichment_node)
    workflow.add_node("status_router", status_router_node)
    workflow.add_node("content_analysis", content_analysis_node)
    workflow.add_node("decision", decision_node)
    workflow.add_node("message_generator", message_generator_node)
    workflow.add_node("output", output_node)
    workflow.add_node("error", error_node)
    
    # Set entry point
    workflow.set_entry_point("input_validation")
    
    # Add conditional edges
    workflow.add_conditional_edges(
        "input_validation",
        should_continue_after_validation,
        {
            "context_enrichment": "context_enrichment",
            "error": "error"
        }
    )
    
    workflow.add_conditional_edges(
        "context_enrichment",
        should_continue_after_context_enrichment,
        {
            "status_router": "status_router",
            "error": "error"
        }
    )
    
    workflow.add_conditional_edges(
        "status_router",
        should_continue_after_status_router,
        {
            "content_analysis": "content_analysis",
            "decision": "decision",
            "error": "error"
        }
    )
    
    workflow.add_conditional_edges(
        "content_analysis",
        should_continue_after_content_analysis,
        {
            "decision": "decision",
            "error": "error"
        }
    )
    
    workflow.add_conditional_edges(
        "decision",
        should_continue_after_decision,
        {
            "message_generator": "message_generator",
            "error": "error"
        }
    )
    
    workflow.add_conditional_edges(
        "message_generator",
        should_continue_after_message_generator,
        {
            "output": "output",
            "error": "error"
        }
    )
    
    workflow.add_conditional_edges(
        "output",
        should_continue_after_output,
        {
            END: END,
            "error": "error"
        }
    )
    
    # Error node ends the workflow
    workflow.add_edge("error", END)
    
    logger.info("Workflow created successfully")
    return workflow


# Compile the workflow
def get_compiled_workflow():
    """Get the compiled workflow instance."""
    workflow = create_workflow()
    return workflow.compile()


# Global compiled workflow instance
compiled_workflow = get_compiled_workflow()
