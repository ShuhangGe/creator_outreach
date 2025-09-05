"""
Database service for context enrichment and data storage.
"""
from typing import Dict, Any, Optional
import json
from datetime import datetime

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from loguru import logger

from app.config import settings


class DatabaseService:
    """Service for database operations."""
    
    def __init__(self):
        self.engine = create_engine(settings.DATABASE_URL, echo=settings.DEBUG)
        self.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=self.engine)
    
    async def enrich_brand_context(self, brand_id: str) -> Dict[str, Any]:
        """Enrich brand context from database."""
        try:
            with self.SessionLocal() as session:
                # Query brand information
                query = text("""
                    SELECT 
                        brand_name,
                        budget_max,
                        industry,
                        preferred_creator_types,
                        collaboration_history,
                        brand_guidelines
                    FROM brands 
                    WHERE brand_id = :brand_id
                """)
                
                result = session.execute(query, {"brand_id": brand_id}).fetchone()
                
                if result:
                    return {
                        "brand_name": result.brand_name,
                        "budget_max": float(result.budget_max) if result.budget_max else None,
                        "industry": result.industry,
                        "preferred_creator_types": json.loads(result.preferred_creator_types or "[]"),
                        "collaboration_history": json.loads(result.collaboration_history or "{}"),
                        "brand_guidelines": result.brand_guidelines
                    }
                else:
                    logger.warning(f"Brand not found: {brand_id}")
                    return {}
                    
        except Exception as e:
            logger.error(f"Error enriching brand context: {e}")
            return {}
    
    async def enrich_creator_context(self, creator_id: str) -> Dict[str, Any]:
        """Enrich creator context from database."""
        try:
            with self.SessionLocal() as session:
                # Query creator information
                query = text("""
                    SELECT 
                        creator_name,
                        profile_url,
                        follower_count,
                        engagement_rate,
                        content_categories,
                        average_rates,
                        collaboration_history,
                        performance_metrics
                    FROM creators 
                    WHERE creator_id = :creator_id
                """)
                
                result = session.execute(query, {"creator_id": creator_id}).fetchone()
                
                if result:
                    return {
                        "creator_name": result.creator_name,
                        "profile_url": result.profile_url,
                        "follower_count": result.follower_count,
                        "engagement_rate": float(result.engagement_rate) if result.engagement_rate else None,
                        "content_categories": json.loads(result.content_categories or "[]"),
                        "average_rates": json.loads(result.average_rates or "{}"),
                        "collaboration_history": json.loads(result.collaboration_history or "{}"),
                        "performance_metrics": json.loads(result.performance_metrics or "{}")
                    }
                else:
                    logger.warning(f"Creator not found: {creator_id}")
                    return {}
                    
        except Exception as e:
            logger.error(f"Error enriching creator context: {e}")
            return {}
    
    async def get_campaign_context(self, campaignkey: str) -> Dict[str, Any]:
        """Get campaign context from database."""
        try:
            with self.SessionLocal() as session:
                # Query campaign information
                query = text("""
                    SELECT 
                        campaign_name,
                        campaign_type,
                        start_date,
                        end_date,
                        deliverables,
                        special_requirements,
                        budget_allocated,
                        status as campaign_status
                    FROM campaigns 
                    WHERE campaignkey = :campaignkey
                """)
                
                result = session.execute(query, {"campaignkey": campaignkey}).fetchone()
                
                if result:
                    return {
                        "campaign_name": result.campaign_name,
                        "campaign_type": result.campaign_type,
                        "start_date": result.start_date.isoformat() if result.start_date else None,
                        "end_date": result.end_date.isoformat() if result.end_date else None,
                        "deliverables": json.loads(result.deliverables or "[]"),
                        "special_requirements": result.special_requirements,
                        "budget_allocated": float(result.budget_allocated) if result.budget_allocated else None,
                        "campaign_status": result.campaign_status
                    }
                else:
                    logger.warning(f"Campaign not found: {campaignkey}")
                    return {}
                    
        except Exception as e:
            logger.error(f"Error getting campaign context: {e}")
            return {}
    
    async def get_conversation_history(self, ticket_id: str) -> Dict[str, Any]:
        """Get conversation history for the ticket."""
        try:
            if not ticket_id:
                return {"messages": [], "summary": ""}
            
            with self.SessionLocal() as session:
                # Query conversation history
                query = text("""
                    SELECT 
                        message_type,
                        content,
                        sender,
                        timestamp,
                        metadata
                    FROM conversation_history 
                    WHERE ticket_id = :ticket_id
                    ORDER BY timestamp ASC
                """)
                
                results = session.execute(query, {"ticket_id": ticket_id}).fetchall()
                
                messages = []
                for row in results:
                    messages.append({
                        "message_type": row.message_type,
                        "content": row.content,
                        "sender": row.sender,
                        "timestamp": row.timestamp.isoformat() if row.timestamp else None,
                        "metadata": json.loads(row.metadata or "{}")
                    })
                
                # Generate summary if there are messages
                summary = ""
                if messages:
                    summary = self._generate_conversation_summary(messages)
                
                return {
                    "messages": messages,
                    "summary": summary,
                    "message_count": len(messages)
                }
                
        except Exception as e:
            logger.error(f"Error getting conversation history: {e}")
            return {"messages": [], "summary": ""}
    
    async def save_agent_interaction(
        self,
        ticket_id: Optional[str],
        campaignkey: str,
        creator_id: str,
        input_data: Dict[str, Any],
        output_data: Dict[str, Any],
        processing_time: float
    ):
        """Save agent interaction to database for analytics."""
        try:
            with self.SessionLocal() as session:
                query = text("""
                    INSERT INTO agent_interactions 
                    (ticket_id, campaignkey, creator_id, input_data, output_data, 
                     processing_time, created_at)
                    VALUES 
                    (:ticket_id, :campaignkey, :creator_id, :input_data, :output_data,
                     :processing_time, :created_at)
                """)
                
                session.execute(query, {
                    "ticket_id": ticket_id,
                    "campaignkey": campaignkey,
                    "creator_id": creator_id,
                    "input_data": json.dumps(input_data),
                    "output_data": json.dumps(output_data),
                    "processing_time": processing_time,
                    "created_at": datetime.now()
                })
                
                session.commit()
                logger.info(f"Saved agent interaction for campaign: {campaignkey}")
                
        except Exception as e:
            logger.error(f"Error saving agent interaction: {e}")
    
    def _generate_conversation_summary(self, messages: list) -> str:
        """Generate a brief summary of conversation history."""
        if not messages:
            return ""
        
        try:
            # Simple summary based on message types and content
            total_messages = len(messages)
            creator_messages = [m for m in messages if m.get("sender") == "creator"]
            brand_messages = [m for m in messages if m.get("sender") == "brand"]
            
            summary_parts = []
            summary_parts.append(f"Total messages: {total_messages}")
            
            if creator_messages:
                summary_parts.append(f"Creator messages: {len(creator_messages)}")
            
            if brand_messages:
                summary_parts.append(f"Brand messages: {len(brand_messages)}")
            
            # Add latest message context
            if messages:
                latest = messages[-1]
                summary_parts.append(f"Latest: {latest.get('message_type', 'message')} from {latest.get('sender', 'unknown')}")
            
            return "; ".join(summary_parts)
            
        except Exception as e:
            logger.error(f"Error generating conversation summary: {e}")
            return f"Conversation with {len(messages)} messages"


# Global instance
database_service = DatabaseService()
