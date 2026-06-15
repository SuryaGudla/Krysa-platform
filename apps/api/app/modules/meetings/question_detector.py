"""
Intelligent question detection for interview transcripts.
Uses confidence-based classification instead of simple heuristics.
Detects interview questions even without explicit question marks.
"""

import re
from dataclasses import dataclass
from typing import List


@dataclass
class QuestionDetection:
    is_question: bool
    confidence: float
    category: str  # technical, behavioral, situational, general, follow_up


# Interview-specific question patterns (weighted)
STRONG_PATTERNS = [
    # Direct question starters (high confidence)
    (r'^(what|how|why|when|where|who|which)\b', 0.85, 'general'),
    (r'^(can you|could you|would you|do you|did you|have you|are you)\b', 0.85, 'general'),
    (r'^(tell me|tell us|describe|explain|walk me through|walk us through)\b', 0.90, 'behavioral'),
    (r'^(give me|give us)\s+(an? example|a scenario)', 0.90, 'behavioral'),
    
    # Interview-specific imperatives (no question mark needed)
    (r'^(talk about|share|discuss|elaborate|outline|summarize)\b', 0.82, 'behavioral'),
    (r'^(let\'s talk about|i\'d like to hear|i want to understand)\b', 0.85, 'general'),
    (r'^(take me through|run me through|guide me through)\b', 0.88, 'behavioral'),
    
    # Behavioral interview patterns
    (r'(tell me about a time|describe a situation|give an example of)\b', 0.92, 'behavioral'),
    (r'(how did you handle|how do you handle|how would you handle)\b', 0.90, 'behavioral'),
    (r'(what was your role|what was your approach|what did you learn)\b', 0.88, 'behavioral'),
    (r'(what challenges|what obstacles|what difficulties)\b', 0.85, 'behavioral'),
    (r'(why did you|why do you|why should we)\b', 0.88, 'general'),
    
    # Technical patterns
    (r'(how would you design|how would you architect|how would you implement)\b', 0.90, 'technical'),
    (r'(what\'s the difference between|compare .+ (and|vs|versus))\b', 0.88, 'technical'),
    (r'(what tools|what technologies|what frameworks|what languages)\b', 0.85, 'technical'),
    (r'(explain .+ (architecture|system|design|approach|strategy))\b', 0.88, 'technical'),
    (r'(how does .+ work|how do .+ work)\b', 0.85, 'technical'),
    (r'(what happens when|what would happen if)\b', 0.85, 'situational'),
    
    # Situational patterns
    (r'(what would you do if|how would you respond|what if)\b', 0.88, 'situational'),
    (r'(imagine a scenario|suppose you|let\'s say)\b', 0.85, 'situational'),
    
    # Follow-up patterns
    (r'^(and|also|additionally|furthermore|what about|how about)\b.*\?$', 0.80, 'follow_up'),
    (r'^(can you elaborate|can you go deeper|more specifically)\b', 0.85, 'follow_up'),
    (r'^(what else|anything else|is there more)\b', 0.78, 'follow_up'),
]

# Medium confidence patterns
MEDIUM_PATTERNS = [
    (r'\b(experience with|familiar with|worked with|knowledge of)\b', 0.70, 'technical'),
    (r'\b(your strengths|your weaknesses|your goals)\b', 0.75, 'behavioral'),
    (r'\b(biggest challenge|greatest achievement|proudest moment)\b', 0.80, 'behavioral'),
    (r'\b(team conflict|disagreement|failure|mistake)\b', 0.72, 'behavioral'),
    (r'\b(production incident|outage|debugging|troubleshoot)\b', 0.68, 'technical'),
    (r'\b(scalability|performance|optimization|security)\b', 0.55, 'technical'),
]

# Negative patterns (reduce confidence)
NEGATIVE_PATTERNS = [
    r'^(okay|ok|sure|great|good|alright|perfect|right|yes|no|yeah|thank)',
    r'^(let me|i will|i\'ll|i can|i have|i am|i was|we are|we have)',
    r'^(that\'s|it\'s|there\'s|here\'s)\s+(correct|right|fine|good)',
    r'^(moving on|next|so|anyway|alright so)',
    r'(thank you|thanks|appreciate)',
]

# Minimum word counts for valid questions
MIN_WORDS_QUESTION = 3
MAX_WORDS_STATEMENT = 50  # Very long utterances are usually answers, not questions


def detect_question(text: str) -> QuestionDetection:
    """
    Analyze text and return question detection with confidence score.
    Designed for interview contexts where imperatives are also questions.
    """
    if not text or not text.strip():
        return QuestionDetection(is_question=False, confidence=0.0, category='general')
    
    cleaned = text.strip()
    lower = cleaned.lower()
    words = lower.split()
    word_count = len(words)
    
    # Single word — never a question
    if word_count < 2:
        return QuestionDetection(is_question=False, confidence=0.1, category='general')
    
    # Very long — probably a statement or explanation
    if word_count > MAX_WORDS_STATEMENT:
        return QuestionDetection(is_question=False, confidence=0.15, category='general')
    
    # Check negative patterns first
    for pattern in NEGATIVE_PATTERNS:
        if re.search(pattern, lower):
            return QuestionDetection(is_question=False, confidence=0.1, category='general')
    
    best_confidence = 0.0
    best_category = 'general'
    
    # Explicit question mark — strong signal
    if cleaned.endswith('?'):
        best_confidence = max(best_confidence, 0.88)
    
    # Check strong patterns
    for pattern, confidence, category in STRONG_PATTERNS:
        if re.search(pattern, lower):
            if confidence > best_confidence:
                best_confidence = confidence
                best_category = category
    
    # Check medium patterns (additive)
    for pattern, confidence, category in MEDIUM_PATTERNS:
        if re.search(pattern, lower):
            # Medium patterns add to existing confidence but don't override
            boost = confidence * 0.3
            if best_confidence + boost > best_confidence:
                best_confidence = min(0.95, best_confidence + boost)
                if best_confidence > 0.7:
                    best_category = category
    
    # Length-based adjustments for imperative-style questions
    if 5 <= word_count <= 25 and best_confidence > 0.5:
        # Sweet spot for interview questions
        best_confidence = min(0.95, best_confidence + 0.05)
    
    is_question = best_confidence >= 0.75
    
    return QuestionDetection(
        is_question=is_question,
        confidence=round(best_confidence, 3),
        category=best_category,
    )


def detect_question_batch(texts: List[str]) -> List[QuestionDetection]:
    """Detect questions in a batch of texts."""
    return [detect_question(t) for t in texts]
