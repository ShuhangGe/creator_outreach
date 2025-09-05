"""
Content moderation service for sensitive content detection.
"""
import re
from typing import List, Dict, Any, Tuple
from pathlib import Path

from loguru import logger

from app.config import settings


class ContentModerationService:
    """Service for content moderation and sensitive content detection."""
    
    def __init__(self):
        self.sensitive_words = self._load_sensitive_words()
        self.legal_patterns = self._load_legal_patterns()
    
    def _load_sensitive_words(self) -> List[str]:
        """Load sensitive words from file."""
        try:
            words_file = Path(settings.SENSITIVE_WORDS_FILE)
            if words_file.exists():
                with open(words_file, 'r', encoding='utf-8') as f:
                    words = [line.strip().lower() for line in f if line.strip()]
                logger.info(f"Loaded {len(words)} sensitive words")
                return words
            else:
                # Default sensitive words
                default_words = [
                    "fraud", "scam", "illegal", "lawsuit", "court", "police",
                    "drug", "weapon", "violence", "hate", "discrimination",
                    "adult", "sexual", "porn", "gambling", "casino"
                ]
                logger.warning("Sensitive words file not found, using defaults")
                return default_words
        except Exception as e:
            logger.error(f"Error loading sensitive words: {e}")
            return []
    
    def _load_legal_patterns(self) -> List[str]:
        """Load legal clause patterns."""
        return [
            r"exclusive.*contract",
            r"non.*compete",
            r"intellectual.*property",
            r"copyright.*claim",
            r"legal.*action",
            r"breach.*contract",
            r"damages.*claim",
            r"liability.*waiver"
        ]
    
    def check_content(self, text: str, context: Dict[str, Any]) -> Tuple[bool, List[str]]:
        """
        Check content for policy violations.
        
        Returns:
            (is_safe, violation_reasons)
        """
        if not text:
            return True, []
        
        violations = []
        text_lower = text.lower()
        
        # Check sensitive words
        sensitive_violations = self._check_sensitive_words(text_lower)
        violations.extend(sensitive_violations)
        
        # Check legal patterns
        legal_violations = self._check_legal_patterns(text_lower)
        violations.extend(legal_violations)
        
        # Check budget threshold
        budget_violations = self._check_budget_threshold(text, context)
        violations.extend(budget_violations)
        
        is_safe = len(violations) == 0
        
        if not is_safe:
            logger.warning(f"Content moderation violations: {violations}")
        
        return is_safe, violations
    
    def _check_sensitive_words(self, text: str) -> List[str]:
        """Check for sensitive words."""
        violations = []
        
        for word in self.sensitive_words:
            if word in text:
                violations.append(f"Contains sensitive word: {word}")
        
        return violations
    
    def _check_legal_patterns(self, text: str) -> List[str]:
        """Check for legal clause patterns."""
        violations = []
        
        for pattern in self.legal_patterns:
            if re.search(pattern, text, re.IGNORECASE):
                violations.append(f"Contains legal clause pattern: {pattern}")
        
        return violations
    
    def _check_budget_threshold(self, text: str, context: Dict[str, Any]) -> List[str]:
        """Check if quoted price exceeds budget threshold."""
        violations = []
        
        try:
            # Extract price from analysis result if available
            analysis_result = context.get("analysis_result", {})
            quote_price = analysis_result.get("quote_price")
            
            if quote_price is None:
                # Try to extract price from text
                price_match = re.search(r'(\d+(?:\.\d+)?)\s*(?:USD|usd|\$|dollars?)', text)
                if price_match:
                    quote_price = float(price_match.group(1))
            
            if quote_price:
                brand_info = context.get("brand", {})
                budget_max = brand_info.get("budget_max")
                
                if budget_max and quote_price > budget_max * (1 + settings.BUDGET_THRESHOLD):
                    over_percentage = ((quote_price - budget_max) / budget_max) * 100
                    violations.append(
                        f"Quote price ${quote_price} exceeds budget by {over_percentage:.1f}% "
                        f"(budget: ${budget_max}, threshold: {settings.BUDGET_THRESHOLD*100}%)"
                    )
        
        except Exception as e:
            logger.error(f"Error checking budget threshold: {e}")
        
        return violations
    
    def is_human_review_required(self, violations: List[str]) -> bool:
        """Determine if human review is required based on violations."""
        if not violations:
            return False
        
        # High-risk patterns that always require human review
        high_risk_keywords = ["legal", "lawsuit", "fraud", "budget", "exclusive"]
        
        for violation in violations:
            for keyword in high_risk_keywords:
                if keyword in violation.lower():
                    return True
        
        # Multiple violations also require review
        return len(violations) >= 2


# Global instance
content_moderation_service = ContentModerationService()
