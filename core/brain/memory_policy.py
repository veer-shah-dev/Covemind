"""
Covemind Brain — Memory Policy
Enforces strict separation between:
1. Conversation Context (transient rolling dialogue window)
2. Task State (active execution graph & context)
3. Long-Term Memory (curated knowledge, facts, project memory)
4. User Preferences (explicit rules, preferences, defaults)

Prevents memory pollution by filtering out transient searches, arithmetic,
and casual chatter from permanent vector/JSON storage.
"""

import re
from typing import Optional, Tuple
from enum import Enum

class MemoryTier(str, Enum):
    TRANSIENT_CONVERSATION = "TRANSIENT_CONVERSATION"
    TASK_STATE             = "TASK_STATE"
    USER_PREFERENCE        = "USER_PREFERENCE"
    LONG_TERM_KNOWLEDGE    = "LONG_TERM_KNOWLEDGE"
    DO_NOT_STORE           = "DO_NOT_STORE"

class MemoryPolicy:
    """Classifies user interaction and dictates persistence tier."""

    # Explicit triggers that signify persistent facts or preferences
    PREFERENCE_PATTERNS = [
        re.compile(r"\bremember that\b", re.I),
        re.compile(r"\bmy favou?rite\b", re.I),
        # Personal facts worth remembering across sessions
        re.compile(r"\bmy (?:name|birthday|wife|husband|partner|son|daughter|dog|cat|job|email|phone number|address) is\b", re.I),
        re.compile(r"\bcall me\b", re.I),
        re.compile(r"\bi(?: am|'m) allergic\b", re.I),
        re.compile(r"\bi (?:live|work) (?:in|at|as)\b", re.I),
        re.compile(r"\bi prefer\b", re.I),
        re.compile(r"\bi like\b", re.I),
        re.compile(r"\balways use\b", re.I),
        re.compile(r"\bnever use\b", re.I),
        re.compile(r"\bfrom now on\b", re.I),
        re.compile(r"\bmy default\b", re.I),
    ]

    # Transient interactions that must NEVER be persisted to long-term memory
    TRANSIENT_PATTERNS = [
        re.compile(r"\bwhat('?s| is) the time\b", re.I),
        re.compile(r"\bwhat('?s| is) today('?s)? date\b", re.I),
        re.compile(r"\bcalculate\b", re.I),
        re.compile(r"\b\d+\s*[\+\-\*\/]\s*\d+\b"),
        re.compile(r"\bshow (my )?(cpu|ram|memory|system)\b", re.I),
        re.compile(r"\blist (the )?files\b", re.I),
        re.compile(r"\bsearch the web for\b", re.I),
        re.compile(r"\bopen (notepad|chrome|youtube|browser|calculator)\b", re.I),
        re.compile(r"\b(hi|hello|hey|yo|good morning|bye|thanks|thank you)\b", re.I),
    ]

    @classmethod
    def classify_interaction(cls, user_text: str) -> Tuple[MemoryTier, Optional[str]]:
        """
        Classifies interaction into its proper persistence tier.
        Returns:
            (MemoryTier, category_label)
        """
        text = user_text.strip()
        
        # 1. Check for explicit memory deletion requests
        if re.search(r"\b(delete|forget|remove)\b.*\b(memory|memories|preference|preferences)\b"
                     r"(?!\s+(?:card|stick|usage|leak|slot|module))", text, re.I) or \
           re.match(r"^\s*(?:please\s+)?(?:jarvis,?\s+)?forget\s+(?!it\b|about it\b|that\s*$)\S", text, re.I):
            # "Forget my favourite colour", "forget that I like jazz" (but not "forget it" /
            # "don't forget to buy milk")
            return MemoryTier.DO_NOT_STORE, "delete_request"

        # 1b. Credentials are never kept in long-term memory (conversation turns are redacted).
        from core.security import contains_secret
        if contains_secret(text):
            return MemoryTier.DO_NOT_STORE, "sensitive"

        # 2. Check for explicit user preferences or permanent facts
        for pattern in cls.PREFERENCE_PATTERNS:
            if pattern.search(text):
                if any(w in text.lower() for w in ("prefer", "preference", "like", "favorite", "default")):
                    return MemoryTier.USER_PREFERENCE, "preference"
                return MemoryTier.LONG_TERM_KNOWLEDGE, "knowledge"

        # 3. Check for transient queries
        for pattern in cls.TRANSIENT_PATTERNS:
            if pattern.search(text):
                return MemoryTier.TRANSIENT_CONVERSATION, None

        # 4. Long / detailed instructions might be tasks or conversational
        if len(text.split()) > 15:
            return MemoryTier.TASK_STATE, "task"

        # Default is transient conversation
        return MemoryTier.TRANSIENT_CONVERSATION, None
