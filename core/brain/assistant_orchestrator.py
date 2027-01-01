"""
Covemind Brain — Central Assistant Orchestrator (Phase 3.5 Hardened)
Coordinates all capabilities into a single, cohesive personal assistant agent.

Unified Lifecycle:
UNDERSTAND → PLAN → VALIDATE → PERMISSION → EXECUTE → VERIFY → RECOVER → REMEMBER → RESPOND
"""

import os
import time
import json
import uuid
import re
import asyncio
import threading
from dataclasses import replace
from pathlib import Path
from typing import Optional, Any, Callable, AsyncIterator
from datetime import datetime, timezone

from core.logger import log, error_log
from core.security import guard, RiskLevel, mask_sensitive_data
from core.brain.task_model import (
    AssistantTask, TaskStep, TaskStatus, TaskStepStatus, ExecutionContext, validate_plan
)
from core.brain.tool_contract import ToolExecutionResult, ConfirmationPolicy, RetryPolicy
from core.brain.verifier import ResultVerifier, VerificationLevel
from core.brain.context_tracker import ContextTracker
from core.brain.memory_policy import MemoryPolicy, MemoryTier
from core.brain.task_store import task_store
from core import reminder_time
from core.brain.intent_classifier import IntentClassifier


def parse_structured_json_array(text: str) -> Optional[list[dict]]:
    """
    Safely extract and parse JSON array from model responses without relying on greedy regex.
    Handles markdown code fences, balanced bracket discovery, and json trailing comma fixes.
    """
    if not text or not text.strip():
        return None
    raw = text.strip()

    # 1. Strip markdown fences if present
    fence_match = re.search(r"```(?:json)?\s*(\[\s*\{.*?\}\s*\])\s*```", raw, re.DOTALL)
    if fence_match:
        raw = fence_match.group(1).strip()
    else:
        # Find start of array
        start_idx = raw.find("[")
        if start_idx == -1:
            return None
        # Balanced bracket search from start_idx
        bracket_count = 0
        in_string = False
        escape = False
        end_idx = -1
        for i in range(start_idx, len(raw)):
            ch = raw[i]
            if escape:
                escape = False
                continue
            if ch == "\\":
                escape = True
                continue
            if ch == '"':
                in_string = not in_string
                continue
            if not in_string:
                if ch == "[":
                    bracket_count += 1
                elif ch == "]":
                    bracket_count -= 1
                    if bracket_count == 0:
                        end_idx = i
                        break
        if end_idx != -1:
            raw = raw[start_idx:end_idx + 1]

    try:
        data = json.loads(raw)
        if isinstance(data, list):
            return data
    except Exception:
        # Try fixing common trailing commas
        try:
            cleaned = re.sub(r",\s*([\]\}])", r"\1", raw)
            data = json.loads(cleaned)
            if isinstance(data, list):
                return data
        except Exception:
            pass
    return None


# Something that happened, a "don't", or a text to write: about an action, not a request for one.
_NOT_A_COMMAND = re.compile(
    r"^(?:(?:so|and|but|well|today|yesterday|finally)\s+)*(?:i|we|he|she|they)(?:\s+|'ve\s+)(?:(?:have|had|finally|just|already|[a-z]+ly)\s+)*"
    r"(?:(?!need)[a-z]+ed|did|made|got|had|was|were|went|saw|read|wrote|lost|forgot|put|set)\b(?!.*(?:\b(?:please|can you|could you)\b|[,.;]\s*(?:so\s+|now\s+|just\s+)?(?:show|open|mute|organi[sz]e|clean|list|check|delete|add|turn|tell|give|mark)\b))"
    r"|^should\s+(?:i|we)\b|^(?:don'?t|do not|never)\b(?!\s+(?:mind|worry|forget)\b)"
    r"|^(?:write|compose|create|make|give me|tell me)\s+(?:me\s+)?(?:an?\s+|some\s+)?(?:[a-z]+\s+){0,2}(?:essay|poem|story|paragraph|speech|song|joke|letter)\b", re.I)


# "Will it rain in Surat tomorrow?", "Should I take an umbrella?"; the group is the place and day.
_RAIN = re.compile(
    r"(?:will it (?:be )?rain(?:y|ing)?|is it (?:raining|(?:going to|gonna) rain)|(?:do|will|should) (?:i|we) (?:need|take|carry|bring) (?:an? |my )?(?:umbrella|raincoat))"
    r"((?: (?:today|tonight|now|tomorrow|this (?:morning|afternoon|evening)|in|at|near|around)\b.*)?)", re.I)

# Polite or chatty beginnings that change nothing about the command after them.
_LEAD_IN = re.compile(
    r"^(?:(?:please|pls|plz|just|now|so|ok|okay|then|also|kindly|quickly|yes|first|bro|bhai|yaar|hey|hi|(?:can|could|would|will) (?:you|u)(?! not\b)|help me(?: to)?"
    r"|let'?s|go ahead and|i(?: really)? (?:want|need)(?: (?:you|u))? to|i(?:'d| would) like(?: you)? to)\b[\s,]*"
    r"|(?:don'?t worry|never\s?mind|thanks?(?: you)?|sorry|(?:i|we)(?: have|'ve)?(?: just| already| finally)* (?:finished|did|done|completed) [^,.;]{1,60}"
    r"|i have an? [^,.;]{1,40}|my [^,.;]{1,40} is [^,.;]{1,30})\s*(?:[,.;]\s*|\bso\s+))+", re.I)


def _core_of(user_request: str) -> str:
    """
    The command itself, as the user wrote it: "hey, can you please mute the volume?" -> "mute the volume".
    The rules that change something compare all of it. A word inside a longer sentence is no command
    ("I told you not to mute it", "mute it at 6 pm", "why does my PC mute ..."): those go to the AI.
    """
    text = re.sub(r"\s+", " ", user_request).strip().rstrip(".!?").strip()
    text = re.sub(r"^(?:hey |hi |ok )?(?:covemind|jarvis)\b[\s,]*", "", text, flags=re.I)
    text = _LEAD_IN.sub("", text)
    return re.sub(r"(?<![\s,])[\s,]+(?:please|pls|plz|for me|now|right now|bro|yaar|bhai|thanks|thank you)$", "", text, flags=re.I)


_NO_CITY = set("""a an the my our your this that these those it i we you he she they me is are was be will would like love hate going good bad nice great lovely
 beautiful awful terrible horrible pleasant perfect crazy weird cold hot warm cool rainy sunny cloudy windy humid foggy today todays tonight tomorrow tomorrows now right next
 week weekend day days morning afternoon evening night monday tuesday wednesday thursday friday saturday sunday hello hi hey ok okay please pls check show get tell give
 what whats how hows when current local live outside here there report reports update updates forecast info app news channel website and or but not so if about for in on at of
 kaisa kaise kya hai ho rahega batao bata dikhao aaj kal parso ka ki ke teh dear bro bhai yaar any some weather mausam hourly temperature rain raining snow wind sucks
 very really too getting improve change changed looking looks been do does know can could want need see tmrw tmr after later before am pm city area place town
 january february march april may june july august september october november december winter summer monsoon spring autumn season celsius fahrenheit degrees detail details
 hindi english gujarati home abhi rn tonite one two three four five six seven eight nine ten hours hour minutes running walking swimming playing jogging outdoor outdoors wedding
 near around farming short general brief few several picnic party match cricket trip travel never mind to also just search google duckduckgo web online internet use using give find out clock oclock""".split())


def _weather_city(text: str) -> Optional[str]:
    """The place a weather question is about, "" for the user's own city, None when the AI has to work it out."""
    text = re.sub(r"[\u2019']s\b", "s", re.sub(r"\s+", " ", text)).strip().rstrip("?!. ")
    text = re.sub(rf"\b{reminder_time._TOMORROW}\b", "tomorrow", text, flags=re.I)
    text = re.sub(r"\b(?:the )?(?:city|town|village) of ", "", text, flags=re.I)
    text = re.sub(r"\bweather ?[,:-] ?", "weather ", text, flags=re.I)
    letter = r"[^\W\d_]"
    stop = (r"(?=\s*(?:$|[?!;\d]|(?<!\bst)\.|,?\s(?:in|at|for|on|to|today|tomorrow|tonight|now|day|right|this|next|please|pls|and|or|vs|versus|then|but|during|over|from|like|going|will"
            r"|is|was|were|by|so|if|when|instead|ka|ki|ke)\b))")
    place = ""
    for before in ("in|at|of|near|around", "for"):
        for m in re.finditer(rf"\b(?:{before})\s+({letter}(?:{letter}|[\s,.\-])*?){stop}", text, re.I):
            if m.group(1).split()[0].strip(",.-").lower() not in _NO_CITY:
                place = place or m.group(1).strip(" ,-")
    words = rf"({letter}+(?:\s{letter}+)?)"
    when = r"(?:\s(?:today|tomorrow|tonight|now|report|forecast|update|please|for|this|week|morning|afternoon|evening|night))*$"
    if not place:
        m = (re.search(rf"^(?:.*\b(?:show|check|tell|batao|me|what|whats|aaj|kal)\s)?{words}\s(?:ka|ki|ke|city)\s(?:aaj\s|kal\s)?weather\b", text, re.I)
             or re.search(rf"^(?:(?:show|check|get|tell me|whats|what is|hows|how is)\s)?(?:the\s)?{words}\sweather{when}", text, re.I)
             or re.search(rf"^(?:(?:show|check|get|tell me|whats)\s)?(?:the\s)?weather\s{words}{when}", text, re.I))
        if m and not _NO_CITY & set(m.group(1).lower().split()):
            place = m.group(1)
    # Every other word must be an ordinary weather word. A second city, a second job or a story is for the AI.
    others = re.findall(rf"{letter}+|\d{{4,}}", text.replace(place, " ", 1).lower() if place else text.lower())
    after_comma = set(re.findall(r"\w+", place.partition(",")[2].lower()))
    second_job = (after_comma & (_NO_CITY | {"open", "play", "set", "send", "mute", "turn", "add", "remind", "close", "write", "start", "call", "who", "sorry"})
                  or re.search(r"\b(?:yesterday|last|ago|sorry|mean|not|no|app|api|code|python|html|website)\b", text, re.I))
    return place if set(others) <= _NO_CITY and len(place.split()) <= 4 and not second_job else None


def with_current_time(message: str) -> str:
    """The chat's instructions are written once, so an app left open overnight would still think it is yesterday."""
    return f"[Now: {reminder_time.now_local():%A %d %B %Y, %I:%M %p}]\n{message}"


class AssistantOrchestrator:
    """
    Central cognitive orchestrator coordinating user intent, task lifecycle,
    general DAG planning, plan validation, unified tool execution, verification,
    recovery, streaming, and persistent memory boundaries.
    """

    MAX_EXECUTION_HISTORY = 200
    PENDING_REMINDER_SECONDS = 300  # how long "When should I remind you?" waits for its answer

    def __init__(self, brain=None, tool_router=None, memory_manager=None, reasoning_engine=None):
        self.brain = brain
        self.tool_router = tool_router or (brain.tools if brain else None)
        self.memory_manager = memory_manager or (brain.memory_manager if brain else None)
        self.reasoning = reasoning_engine or (brain.reasoning if brain else None)
        
        self.context_tracker = ContextTracker()
        self._intents = IntentClassifier()
        self._active_tasks: dict[str, AssistantTask] = {}          # keyed by task_id
        self._session_active_tasks: dict[str, AssistantTask] = {}  # keyed by session_id
        self._request_active_tasks: dict[str, AssistantTask] = {}  # keyed by request_id
        self._fallback_active_task: Optional[AssistantTask] = None
        self._execution_history: list[AssistantTask] = []
        # Reminders waiting for a time, keyed by session: (what we understood, expiry)
        # What we asked about, until when, the user's words, reminders set so far, True while nothing else was said
        self._pending_reminders: dict[str, tuple[reminder_time.Parsed, float, str, int, bool]] = {}

        log.info("AssistantOrchestrator online (Phase 3.5 Hardened).")

    def _register_active_task(self, task: AssistantTask, ctx: Optional[Any] = None) -> None:
        """Register active task consistently across task_id, session_id, and request_id."""
        if not task:
            return
        if ctx:
            if getattr(ctx, "session_id", None):
                task.session_id = ctx.session_id
            if getattr(ctx, "request_id", None):
                task.request_id = ctx.request_id
            if getattr(ctx, "user_id", None):
                task.user_id = ctx.user_id

        self._active_tasks[task.task_id] = task
        if task.session_id:
            self._session_active_tasks[task.session_id] = task
        if task.request_id:
            self._request_active_tasks[task.request_id] = task
        self._fallback_active_task = task

    def _unregister_active_task(self, task_or_id: Any) -> None:
        """Completely purge all registry entries that refer to the terminal task identity-safely."""
        if task_or_id is None:
            return
        target_task: Optional[AssistantTask] = None
        if isinstance(task_or_id, AssistantTask):
            target_task = task_or_id
        elif isinstance(task_or_id, str):
            target_task = (
                self._active_tasks.get(task_or_id)
                or self._session_active_tasks.get(task_or_id)
                or self._request_active_tasks.get(task_or_id)
            )

        if target_task:
            t_id = target_task.task_id
            s_id = target_task.session_id
            r_id = target_task.request_id

            if t_id and self._active_tasks.get(t_id) is target_task:
                self._active_tasks.pop(t_id, None)
            if s_id and self._session_active_tasks.get(s_id) is target_task:
                self._session_active_tasks.pop(s_id, None)
            if r_id and self._request_active_tasks.get(r_id) is target_task:
                self._request_active_tasks.pop(r_id, None)

            for k in list(self._active_tasks.keys()):
                if self._active_tasks[k] is target_task:
                    self._active_tasks.pop(k, None)
            for k in list(self._session_active_tasks.keys()):
                if self._session_active_tasks[k] is target_task:
                    self._session_active_tasks.pop(k, None)
            for k in list(self._request_active_tasks.keys()):
                if self._request_active_tasks[k] is target_task:
                    self._request_active_tasks.pop(k, None)
            if self._fallback_active_task is target_task:
                self._fallback_active_task = None
        elif isinstance(task_or_id, str):
            # Only unregister by ID key if no target_task was resolved
            self._active_tasks.pop(task_or_id, None)
            self._session_active_tasks.pop(task_or_id, None)
            self._request_active_tasks.pop(task_or_id, None)

    @property
    def active_task(self) -> Optional[AssistantTask]:
        """Context/session-aware active task accessor preventing cross-session collisions."""
        from core.brain.task_model import current_execution_context
        ctx = current_execution_context.get()
        if ctx:
            if ctx.request_id and ctx.request_id in self._request_active_tasks:
                return self._request_active_tasks[ctx.request_id]
            if ctx.session_id and ctx.session_id in self._session_active_tasks:
                return self._session_active_tasks[ctx.session_id]
            # P0-2 & P1-6: When a request has an explicit session or request context but no matching task, return None!
            if ctx.session_id or ctx.request_id:
                return None
        # Local CLI / un-contexted fallback ONLY when no explicit session/request context exists
        return self._fallback_active_task

    @active_task.setter
    def active_task(self, task: Optional[AssistantTask]) -> None:
        from core.brain.task_model import current_execution_context
        ctx = current_execution_context.get()
        if task is not None:
            self._register_active_task(task, ctx)
        else:
            target = None
            if ctx:
                if ctx.request_id:
                    target = self._request_active_tasks.get(ctx.request_id)
                if not target and ctx.session_id:
                    target = self._session_active_tasks.get(ctx.session_id)
                # P1-6: Explicit session/request context + no match -> no-op, never touch global fallback
                if not target and (ctx.request_id or ctx.session_id):
                    return
            if not target:
                target = self._fallback_active_task
            self._unregister_active_task(target)

    def set_brain(self, brain) -> None:
        """Attach or update Brain reference and sub-systems."""
        self.brain = brain
        self.tool_router = brain.tools
        self.memory_manager = brain.memory_manager
        self.reasoning = brain.reasoning

    # ─── Synchronous Public Gateway ───────────────────────────────────────────

    def process(self, user_input: str, context: Optional[ExecutionContext] = None) -> str:
        """
        Primary synchronous execution entry point for natural language requests.
        Coordinates the full UNDERSTAND → RESPOND pipeline.
        DAG execution is strictly dependency-aware and sequential for desktop/browser session safety.
        """
        from core.brain.task_model import current_execution_context, current_turn_security, new_turn_security_state
        ctx_token = current_execution_context.set(context)
        # Fresh per-request security state (tracks whether untrusted web content was read).
        turn_sec_token = current_turn_security.set(new_turn_security_state())
        task = None
        try:
            t_start = time.perf_counter()
            raw_text = user_input.strip()

            # ── 1. CANCELLATION CHECK ──
            if self._drop_pending_reminder(raw_text):
                return "Okay, I won't set that reminder."
            if self.context_tracker.is_cancellation(raw_text):
                active = self.active_task
                if active and active.status in (
                    TaskStatus.EXECUTING, TaskStatus.PLANNING, TaskStatus.WAITING_FOR_CONFIRMATION, TaskStatus.UNDERSTANDING
                ):
                    active.cancel("USER_EXPLICIT_STOP")
                    task_store.save_task(active)
                    self._unregister_active_task(active)
                    self.context_tracker.set_active_task(None)
                    return "Okay, I've stopped the active task."
                return "There's no active task running right now."

            # ── 2. MEMORY DELETION CHECK ──
            tier, category = MemoryPolicy.classify_interaction(raw_text)
            if category == "delete_request":
                query = re.sub(r"\b(delete|forget|remove|from|my|memory|preference)\b", "", raw_text, flags=re.I).strip()
                from core.brain.task_model import current_execution_context
                caller_user = context.user_id if context and context.user_id else (
                    current_execution_context.get().user_id if current_execution_context.get() and current_execution_context.get().user_id else None
                )
                if not caller_user:
                    return "I can only forget things for the signed-in owner."
                if self.memory_manager and query:
                    success = self.memory_manager.delete_memory(query=query, user_id=caller_user)
                    if success:
                        return "Done, I've deleted that information from memory."
                    else:
                        return f"I searched your memory for '{query}', but found no matching records to delete."
                return "What would you like me to forget?"

            # ── 3. REFERENTIAL FOLLOW-UP CONTEXT RESOLUTION ──
            referenced_entity = self.context_tracker.resolve_reference(raw_text)
            resolved_input = raw_text
            if referenced_entity:
                resolved_input = f"{raw_text} (Target item: {referenced_entity})"
                log.info(f"[Orchestrator] Resolved referential pronoun to: {referenced_entity}")

            # ── 4. UNDERSTAND & TASK INITIALIZATION ──
            task_id = context.task_id if context and context.task_id else f"task_{uuid.uuid4().hex[:8]}"
            task = AssistantTask(
                task_id=task_id,
                user_request=raw_text,
                store_memory=context.store_memory if context else True,
                session_id=context.session_id if context else None,
                user_id=context.user_id if context else None,
                request_id=context.request_id if context else None,
            )
            if context and context.cancellation_token:
                if context.is_cancelled:
                    task.cancel("CONTEXT_PRE_CANCELLED")
                task._cancel_event = context.cancellation_token

            if context is not None:
                context.task = task

            self.active_task = task
            self.context_tracker.set_active_task(task.task_id)
            task.transition_to(TaskStatus.UNDERSTANDING, details={"raw_text": raw_text, "resolved_text": resolved_input})

            # Fast-Path: Built-in local functions (<1ms)
            intent_type = "chat"
            if self.brain and getattr(self.brain, "intent_classifier", None):
                local_match = self.brain.intent_classifier.classify(raw_text)
                if local_match:
                    tool_name, tool_args = local_match
                    local_result = IntentClassifier.execute_local(tool_name, tool_args)
                    if local_result is not None:
                        task.intent = "query"
                        task.transition_to(TaskStatus.EXECUTING, "BUILTIN_LOCAL_EXECUTION")
                        task.result = str(local_result)
                        task.transition_to(TaskStatus.COMPLETED)
                        self._handle_memory_persistence(task, local_result, execution_context=context)
                        self.context_tracker.update_exchange(raw_text, str(local_result))
                        task_store.save_task(task)
                        self._unregister_active_task(task)
                        self.context_tracker.set_active_task(None)
                        return str(local_result)

            # ── 5. PLAN & VALIDATE ──
            task.transition_to(TaskStatus.PLANNING)
            plan_steps = self._create_plan(resolved_input, intent_type)
            if any(s.tool_name == "create_reminder_or_timer" for s in plan_steps):
                # Not while planning: process_stream() plans once more before calling us.
                self._pending_reminders.pop(self._session_key(), None)
            
            # Enforce Plan Validation
            available_tool_names = list(self.tool_router._registry.keys()) if self.tool_router else None
            tool_schemas = self.tool_router._registry if self.tool_router else None
            is_valid, validation_err = validate_plan(plan_steps, available_tools=available_tool_names, tool_schemas=tool_schemas)
            if not is_valid:
                log.warning(f"[Orchestrator] Plan validation rejected: {validation_err}")
                task.transition_to(TaskStatus.FAILED, details={"validation_error": validation_err})
                task_store.save_task(task)
                self._unregister_active_task(task)
                self.context_tracker.set_active_task(None)
                return f"I could not form a safe execution plan: {validation_err}"

            task.plan = plan_steps
            task.add_audit_event("PLAN_VALIDATED", {"step_count": len(plan_steps)})
            task.transition_to(TaskStatus.EXECUTING)

            # ── 6. EXECUTE DAG LOOP ──
            final_answer, candidates = self._execute_plan_dag(task, resolved_input)

            if task.status == TaskStatus.CANCELLED:
                task_store.save_task(task)
                self._unregister_active_task(task)
                self.context_tracker.set_active_task(None)
                return "Task was cancelled by user directive."

            # ── 8. RESPOND ──
            task.result = final_answer
            if task.status not in (
                TaskStatus.FAILED,
                TaskStatus.CANCELLED,
                TaskStatus.TIMED_OUT,
                TaskStatus.WAITING_FOR_INPUT,
                TaskStatus.WAITING_FOR_CONFIRMATION,
            ):
                task.transition_to(TaskStatus.COMPLETED)
                
            self.context_tracker.update_exchange(raw_text, final_answer, candidates=candidates if candidates else None)

            # ── 9. REMEMBER ──
            self._handle_memory_persistence(task, final_answer, execution_context=context)

            task_store.save_task(task)
            self._execution_history.append(task)
            if len(self._execution_history) > self.MAX_EXECUTION_HISTORY:
                # Bounded in-memory history (full history is persisted by task_store).
                del self._execution_history[: -self.MAX_EXECUTION_HISTORY]
            if task.status not in (TaskStatus.WAITING_FOR_INPUT, TaskStatus.WAITING_FOR_CONFIRMATION):
                self._unregister_active_task(task)
            self.context_tracker.set_active_task(None)
            
            elapsed_s = time.perf_counter() - t_start
            log.info(f"[Orchestrator] Finished task {task.task_id} in {elapsed_s:.2f}s | Steps: {len(task.completed_steps)}/{len(task.plan)}")
            return final_answer
        finally:
            if task and task.status not in (TaskStatus.WAITING_FOR_INPUT, TaskStatus.WAITING_FOR_CONFIRMATION):
                self._unregister_active_task(task)
            current_execution_context.reset(ctx_token)
            current_turn_security.reset(turn_sec_token)

    # ─── Streaming Public Gateway ─────────────────────────────────────────────

    async def process_stream(
        self,
        user_input: str,
        interrupt_event: Optional[threading.Event] = None,
        context: Optional[ExecutionContext] = None
    ) -> AsyncIterator[str]:
        """
        Asynchronous streaming execution entry point token-by-token.
        Shares the identical AssistantOrchestrator task, security, and verification lifecycle.
        """
        from core.brain.task_model import current_execution_context, current_turn_security, new_turn_security_state
        ctx_token = current_execution_context.set(context)
        # Fresh per-request security state (tracks whether untrusted web content was read).
        turn_sec_token = current_turn_security.set(new_turn_security_state())
        task = None
        try:
            raw_text = user_input.strip()

            # Merge context cancellation token if provided
            effective_interrupt = interrupt_event
            if effective_interrupt is None and context and context.cancellation_token:
                effective_interrupt = context.cancellation_token

            # 1. Cancellation check
            if self._drop_pending_reminder(raw_text):
                yield "Okay, I won't set that reminder."
                return
            if self.context_tracker.is_cancellation(raw_text) or (effective_interrupt and effective_interrupt.is_set()):
                active = self.active_task
                if active and active.status in (
                    TaskStatus.EXECUTING, TaskStatus.PLANNING, TaskStatus.WAITING_FOR_CONFIRMATION, TaskStatus.UNDERSTANDING
                ):
                    active.cancel("USER_STREAM_STOP")
                    task_store.save_task(active)
                    self._unregister_active_task(active)
                    self.context_tracker.set_active_task(None)
                    yield "Okay, I've stopped the active task."
                    return
                yield "There's no active task running right now."
                return

            # 2. Memory deletion check
            tier, category = MemoryPolicy.classify_interaction(raw_text)
            if category == "delete_request":
                query = re.sub(r"\b(delete|forget|remove|from|my|memory|preference)\b", "", raw_text, flags=re.I).strip()
                from core.brain.task_model import current_execution_context
                caller_user = context.user_id if context and context.user_id else (
                    current_execution_context.get().user_id if current_execution_context.get() and current_execution_context.get().user_id else None
                )
                if not caller_user:
                    yield "I can only forget things for the signed-in owner."
                    return
                if self.memory_manager and query:
                    # Memory I/O is blocking: keep it off the event loop.
                    success = await asyncio.to_thread(self.memory_manager.delete_memory, query=query, user_id=caller_user)
                    if success:
                        yield "Done, I've deleted that information from memory."
                    else:
                        yield f"I searched your memory for '{query}', but found no matching records to delete."
                    return
                yield "What would you like me to forget?"
                return

            # 3. Fast Path: Local Built-ins
            if self.brain and getattr(self.brain, "intent_classifier", None):
                local_match = self.brain.intent_classifier.classify(raw_text)
                if local_match:
                    tool_name, tool_args = local_match
                    local_result = IntentClassifier.execute_local(tool_name, tool_args)
                    if local_result is not None:
                        yield str(local_result)
                        return

            # 3. Synchronous execution in background worker with progress events
            # We run the unified DAG pipeline and stream the resulting chunks
            task_id = context.task_id if context and context.task_id else f"task_{uuid.uuid4().hex[:8]}"
            task = AssistantTask(
                task_id=task_id,
                user_request=raw_text,
                store_memory=context.store_memory if context else True,
                session_id=context.session_id if context else None,
                user_id=context.user_id if context else None,
                request_id=context.request_id if context else None,
            )
            if effective_interrupt:
                task._cancel_event = effective_interrupt

            if context is not None:
                context.task = task

            self.active_task = task
            self.context_tracker.set_active_task(task.task_id)

            # If it's a conversational chat without multi-step tools, stream tokens directly
            # Planning may call the LLM (blocking HTTP): run it in a worker thread.
            plan_steps = await asyncio.to_thread(self._create_plan, raw_text, "chat")
            is_multi_step_tool = any(s.tool_name or s.capability == "clarify" for s in plan_steps)

            if not is_multi_step_tool:
                task.transition_to(TaskStatus.EXECUTING)
                # Direct streaming via Brain StreamingManager
                if self.brain and hasattr(self.brain, "streaming") and hasattr(self.brain, "context"):
                    try:
                        enriched = await self.brain.context.build_enriched_prompt(
                            raw_text, session_id=task.session_id, user_id=task.user_id, context=context
                        )
                    except TypeError:
                        enriched = await self.brain.context.build_enriched_prompt(raw_text)
                    enriched = with_current_time(self._with_open_question(enriched))
                    system_prompt = self.brain._get_system_prompt()
                    full_chunks = []
                    # StreamingManager does not persist directly; persistence is governed below by AssistantOrchestrator
                    async for chunk in self.brain.streaming.stream_response(
                        raw_text, enriched, system_prompt, interrupt_event=effective_interrupt,
                        store_memory=False, context=context
                    ):
                        full_chunks.append(chunk)
                        yield chunk

                    full_answer = "".join(full_chunks)

                    is_interrupted = (
                        (effective_interrupt and effective_interrupt.is_set())
                        or (interrupt_event and interrupt_event.is_set())
                        or (context and hasattr(context, "cancellation_token") and context.cancellation_token and context.cancellation_token.is_set())
                        or (context and getattr(context, "is_interrupted", False))
                        or task.is_cancelled
                    )
                    stream_error = (
                        (context and getattr(context, "stream_error", None))
                        or ("[Stream Error:" in full_answer)
                        or ("[Error:" in full_answer)
                    )
                    is_cleanly_completed = (
                        (context and getattr(context, "stream_completed", False))
                        and not is_interrupted
                        and not stream_error
                    )

                    if is_interrupted:
                        task.result = full_answer
                        task.cancel("USER_STREAM_STOP")
                        task_store.save_task(task)
                        self._unregister_active_task(task)
                        self.context_tracker.set_active_task(None)
                        return
                    elif stream_error:
                        task.result = full_answer
                        err_str = str(getattr(context, "stream_error", None) or stream_error)
                        task.error = err_str
                        task.transition_to(TaskStatus.FAILED, event_name="STREAM_FAILED", details={"error": err_str})
                        task_store.save_task(task)
                        self._unregister_active_task(task)
                        self.context_tracker.set_active_task(None)
                        return
                    elif is_cleanly_completed or (context is None and not is_interrupted and not stream_error):
                        task.result = full_answer
                        task.transition_to(TaskStatus.COMPLETED)
                        await asyncio.to_thread(self._handle_memory_persistence, task, full_answer, execution_context=context)
                        task_store.save_task(task)
                        self._unregister_active_task(task)
                        self.context_tracker.set_active_task(None)
                        return
                    else:
                        # Abnormal stream termination without explicit completion signal -> Fail closed as FAILED
                        task.result = full_answer
                        task.error = "Stream terminated abnormally without clean completion signal."
                        task.transition_to(TaskStatus.FAILED, event_name="STREAM_ABNORMAL_TERMINATION", details={"error": task.error})
                        task_store.save_task(task)
                        self._unregister_active_task(task)
                        self.context_tracker.set_active_task(None)
                        return

            # For multi-step tasks, yield progress updates and then delegate to process
            session_id = getattr(context, "session_id", None) if context else None
            try:
                from api.ws_manager import ws_manager
                if session_id:
                    await ws_manager.send_status_to_session(session_id, "THINKING")
            except Exception:
                pass

            # Progress is signalled through the THINKING status above. The orchestrator only
            # *yields* text; delivering it (WebSocket, SSE, voice) is the caller's job, so
            # replies are never sent twice.
            await asyncio.sleep(0)

            # Unregister the stream task shell before delegating to full process DAG
            self._unregister_active_task(task)
            task = None
            response = await asyncio.to_thread(self.process, raw_text, context)
            yield response
        finally:
            try:
                from api.ws_manager import ws_manager
                session_id = getattr(context, "session_id", None) if context else None
                if session_id:
                    await ws_manager.send_status_to_session(session_id, "IDLE")
            except Exception:
                pass
            if task and task.status not in (TaskStatus.WAITING_FOR_INPUT, TaskStatus.WAITING_FOR_CONFIRMATION):
                self._unregister_active_task(task)
            current_execution_context.reset(ctx_token)
            current_turn_security.reset(turn_sec_token)

    # ─── Planning & Decomposition ─────────────────────────────────────────────

    def _create_plan(self, user_request: str, intent_type: str) -> list[TaskStep]:
        """
        Create a validated TaskStep DAG plan.
        Combines deterministic fast-path patterns with general LLM-driven planning.
        """
        # 1. Check deterministic consumer/system heuristics FIRST!
        heuristic_plan = self._heuristic_plan_decomposition(user_request)
        is_generic_fallback = (
            len(heuristic_plan) == 1
            and heuristic_plan[0].description == "Process user request and respond"
            and not heuristic_plan[0].tool_name
        )

        if not is_generic_fallback:
            return heuristic_plan

        # 2. Only if _heuristic_plan_decomposition falls through to the generic single-step
        # "Process user request and respond" reasoning fallback, optionally consult
        # _create_plan_general(user_request) when the request clearly asks for a multi-step workflow.
        req_lower = user_request.lower()
        is_multi_step_workflow = any(
            marker in req_lower for marker in (
                " and then ", " then ", " after that ", " first ", "step 1", "workflow", "steps", "pipeline", "dag"
            )
        )
        if self.reasoning and (is_multi_step_workflow or intent_type == "task"):
            general_plan = self._create_plan_general(user_request)
            if general_plan:
                return general_plan

        return heuristic_plan

    def _create_plan_general(self, user_request: str) -> Optional[list[TaskStep]]:
        """
        General planner: prompts LLM with real tool schemas to generate a structured DAG.
        """
        if not self.tool_router:
            return None

        available_tools = []
        for name, schema in self.tool_router._registry.items():
            params = []
            if schema.pydantic_model:
                for fname, ffield in schema.pydantic_model.model_fields.items():
                    params.append(fname)
            param_str = f" (parameters: {', '.join(params)})" if params else ""
            available_tools.append(f"- {name}: {schema.description}{param_str}")

        tools_prompt_text = "\n".join(available_tools)

        prompt = f"""You are the planning engine of the Covemind personal assistant.
Decompose the user request into an optimal sequence of executable steps (DAG).
Use ONLY tool names from the AVAILABLE TOOLS list below. Do NOT invent tools.

AVAILABLE TOOLS:
{tools_prompt_text}

USER REQUEST:
"{user_request}"

Return ONLY a valid JSON array of step objects.
Format:
[
  {{
    "step_id": "step_1",
    "description": "Short explanation",
    "capability": "file" | "web" | "browser" | "desktop" | "system" | "reasoning",
    "tool_name": "exact_tool_name_or_null",
    "input_variables": {{"param": "value"}},
    "dependencies": []
  }}
]
JSON:"""

        try:
            raw_json = self.reasoning.generate_text(prompt)
            parsed_steps = parse_structured_json_array(raw_json)
            if parsed_steps:
                steps = []
                for item in parsed_steps:
                    steps.append(TaskStep(
                        step_id=item.get("step_id") or f"step_{uuid.uuid4().hex[:6]}",
                        description=item.get("description", "Execute step"),
                        capability=item.get("capability", "general"),
                        tool_name=item.get("tool_name"),
                        input_variables=item.get("input_variables", {}),
                        dependencies=item.get("dependencies", [])
                    ))
                if any(s.tool_name == "create_reminder_or_timer" for s in steps):
                    return None  # the chat step can: it knows what the user said and asks for a missing time
                if steps:
                    return steps
        except Exception as e:
            log.warning(f"[Orchestrator] General planner LLM parse failed: {e}")
        return None

    @staticmethod
    def _conversational_step(user_request: str) -> TaskStep:
        return TaskStep(
            step_id="step_1",
            description="Process user request and respond",
            capability="reasoning",
            input_variables={"request": user_request},
            dependencies=[],
        )

    @staticmethod
    def _clarify_step(question: str) -> TaskStep:
        """Ask the user something, word for word, instead of guessing."""
        return TaskStep(step_id="step_1", description=question, capability="clarify", dependencies=[])

    # ─── Reminders ────────────────────────────────────────────────────────────

    @staticmethod
    def _session_key() -> str:
        from core.brain.task_model import current_execution_context
        return getattr(current_execution_context.get(), "session_id", None) or "local"

    def _pending_reminder(self) -> Optional[reminder_time.Parsed]:
        now = time.monotonic()
        self._pending_reminders = {k: v for k, v in self._pending_reminders.items() if v[1] > now}
        asked = self._pending_reminders.get(self._session_key())
        if asked and asked[3] != reminder_time.reminders_set(self._session_key()):
            self._pending_reminders.pop(self._session_key())  # the AI has set it in the meantime
            return None
        return asked[0] if asked else None

    def _drop_pending_reminder(self, text: str) -> bool:
        """True when `text` calls off a reminder we were asking about."""
        if self._pending_reminder() is None or self._belongs_to_the_ai(text):
            return False
        if not (self.context_tracker.is_cancellation(text)
                or re.match(r"^\s*(?:no|no thanks?|no thank you|leave it|forget it|cancel (?:it|(?:the|that|this) reminder))[\s.!]*$", text, re.I)):
            return False
        self._pending_reminders.pop(self._session_key(), None)
        active = self.active_task
        running = active and active.status in (TaskStatus.EXECUTING, TaskStatus.PLANNING, TaskStatus.WAITING_FOR_CONFIRMATION)
        return not (running and self.context_tracker.is_cancellation(text))  # "stop" is also for the running task

    def _belongs_to_the_ai(self, text: str) -> bool:
        """After something else was said, "8 pm" or "no" may answer the AI's own question; it is told about ours as well."""
        asked = self._pending_reminders.get(self._session_key())
        return bool(asked and not asked[4] and (self._ai_ready() or re.fullmatch(r"\W*\d{1,2}\W*", text)))

    def _with_open_question(self, message: str) -> str:
        """An answer the rules can't read ("subah saat baje") goes to the AI together with what it answers."""
        key = self._session_key()
        open_request = self._pending_reminders[key][2] if self._pending_reminder() else ""
        reminder_time.earlier_words.set(open_request)
        if not open_request:
            return message
        # The question stays open ("what's the capital of France?" in between), but a lone "9" no longer answers it.
        self._pending_reminders[key] = (*self._pending_reminders[key][:4], False)
        return f'[You asked the user when, about their request: "{open_request}". If this message does not answer that, just reply to it.]\n{message}'

    def _ai_ready(self) -> bool:
        """An online AI that can set reminders; the offline model chats without tools."""
        engine = getattr(self.brain, "reasoning", None)
        return not getattr(engine, "is_offline", False) and any(getattr(engine, k, None) for k in ("_client", "groq_key", "openai_key"))

    def _plan_reminder(self, user_request: str) -> Optional[TaskStep]:
        """Set the reminder, or ask when the time is unclear. None when this isn't about one."""
        text = re.sub(r"\s*\(Target item: .*\)$", "", user_request, flags=re.S)
        pending = self._pending_reminder()
        asked = self._pending_reminders.get(self._session_key()) if pending else None
        if asked and self._belongs_to_the_ai(text):
            pending = None
        request = reminder_time.parse_reminder(text)
        if request and pending and request.title == "Reminder" and request.has_time:
            request = replace(request, title=pending.title)  # "remind me to call nani" - "When?" - "remind me at 6 pm"
        parsed = request or (pending and reminder_time.parse_answer(pending, text))
        if not parsed:
            return None
        schedule = reminder_time.resolve(parsed)
        if request and schedule.question and reminder_time.has_hinglish_time(text) and self._ai_ready():
            return self._conversational_step(user_request)  # "remind me kal subah 7 baje": the AI can read it
        if schedule.question:
            if parsed.resumable:
                words = text if request or not asked or asked[2].endswith(text) else f"{asked[2]}, {text}"  # keeps what it is about
                self._pending_reminders[self._session_key()] = (
                    parsed, time.monotonic() + self.PENDING_REMINDER_SECONDS, words, reminder_time.reminders_set(self._session_key()), True)
            else:
                self._pending_reminders.pop(self._session_key(), None)  # an answer must not complete an older request
            return self._clarify_step(schedule.question)
        args = {"title": parsed.title, "message": parsed.title}
        if parsed.delta is not None and parsed.clock is None and not schedule.repeat:
            args["trigger_in_seconds"] = int(parsed.delta.total_seconds())
        else:
            args["when"] = reminder_time.to_when_text(schedule)
        return TaskStep(
            step_id="step_1",
            description=f"Set reminder '{parsed.title}' {reminder_time.describe(schedule.when, schedule.repeat)}",
            capability="everyday",
            tool_name="create_reminder_or_timer",
            input_variables=args,
            dependencies=[],
        )

    def _heuristic_plan_decomposition(self, user_request: str) -> list[TaskStep]:
        """Intelligent heuristic fallback plan decomposition."""
        req_lower = user_request.lower()
        # Without "please", "can you", "hey covemind", a final full stop ...
        command = self._intents._strip_fillers(user_request)

        # "How do I delete a file in Python?" and "explain how to delete files" ask for
        # instructions; they must never trigger an action tool. They go to the conversational model.
        if re.match(r"^(?:(?:tell|show|explain|teach|describe)(?:\s+to)?(?:\s+me)?\s+)?"
                    r"(?:how (?:do|can|would|should|could) (?:i|you|we|one)|how to)\b", command):
            return [self._conversational_step(user_request)]

        # First, because the thing to remember can look like another command
        # ("remind me to delete report.txt at 6").
        reminder = self._plan_reminder(user_request)
        if reminder:
            return [reminder]
        if reminder_time.has_second_job(user_request):
            # The AI plans both parts; a keyword rule below would do one and silently drop the reminder.
            return [self._conversational_step(user_request)]

        if _NOT_A_COMMAND.match(command) and not _RAIN.fullmatch(command):
            # The rules below look for words anywhere: "I organized my desktop myself" would reorganize it.
            return [self._conversational_step(user_request)]

        core = _core_of(user_request)

        # Single app launch
        app_match = re.match(r"open\s+(?:up\s+)?(?:(?:the|my)\s+)?(.+?)(?:\s+and\s+(?:tell|verify)\b.*|\s*,?\s+(?:but\s+|and\s+)?don'?t\b.*)?$", command)
        if (app_match and (" and " not in command or "running" in command)
                and not re.match(r"an?\s|.*,|.*\b(?:at|in|after|then|when|if|later|tomorrow|tonight|to-?do)\b", app_match.group(1))):  # "open a bank account", "open notepad at 6"
            app_name = app_match.group(1).strip()
            return [
                TaskStep(
                    step_id="step_1",
                    description=f"Launch application '{app_name}'",
                    capability="desktop",
                    tool_name="open_application",
                    input_variables={"app_name": app_name},
                    output_variables=["app_status"],
                    dependencies=[]
                ),
                TaskStep(
                    step_id="step_2",
                    description=f"Verify if '{app_name}' is actively running",
                    capability="reasoning",
                    input_variables={"status": "{{step_1.app_status}}"},
                    dependencies=["step_1"]
                )
            ]

        # Multi-step: Active Window & Screen Context -> Reasoning (Phase 4.3)
        if (hasattr(self, "context_tracker") and self.context_tracker.is_active_context_request(user_request)) or \
           any(w in req_lower for w in ("on my screen", "read my screen", "summarize this window", "explain this window", "draft a reply to this", "what does this error mean", "look at my screen", "what is on my screen")):
            return [
                TaskStep(
                    step_id="step_1",
                    description="Capture active foreground window and screen context",
                    capability="everyday",
                    tool_name="get_active_window_context",
                    input_variables={"include_ocr": True, "include_clipboard": True},
                    output_variables=["window_context"],
                    dependencies=[]
                ),
                TaskStep(
                    step_id="step_2",
                    description=f"Analyze active window context to assist with request: '{user_request}'",
                    capability="reasoning",
                    input_variables={"context": "{{step_1.window_context}}"},
                    dependencies=["step_1"]
                )
            ]

        # Multi-step: Webpage reading and summarization (Phase 5.0)
        url_match = re.search(r"https?://[^\s\"'<>]+", user_request)
        if url_match and any(w in req_lower for w in ("summarize", "read", "explain", "article", "page", "webpage", "site", "what is on", "what's on", "fetch", "extract", "check")):
            target_url = url_match.group(0).rstrip(".,)>\"'")
            return [
                TaskStep(
                    step_id="step_1",
                    description=f"Read and extract text from webpage '{target_url}'",
                    capability="everyday",
                    tool_name="read_and_summarize_webpage",
                    input_variables={"url": target_url},
                    output_variables=["webpage_content"],
                    dependencies=[]
                ),
                TaskStep(
                    step_id="step_2",
                    description=f"Summarize and synthesize key insights from '{target_url}'",
                    capability="reasoning",
                    input_variables={"content": "{{step_1.webpage_content}}"},
                    dependencies=["step_1"]
                )
            ]

        # Multi-step: Web search -> Summarize
        if ("search the web" in req_lower or "search for" in req_lower or "web search" in req_lower) and any(w in req_lower for w in ("summarize", "compare", "latest", "release", "tell me", "documentation", "docs", "react")):
            topic = re.sub(r"^(search the web for|search for|open the browser and search for|find)\s*", "", req_lower)
            topic = re.sub(r"(and summarize.*|and tell me.*)$", "", topic).strip()
            return [
                TaskStep(
                    step_id="step_1",
                    description=f"Search the web for '{topic}'",
                    capability="web",
                    tool_name="web_search",
                    input_variables={"query": topic},
                    output_variables=["web_results"],
                    dependencies=[]
                ),
                TaskStep(
                    step_id="step_2",
                    description="Analyze web results and synthesize answer",
                    capability="reasoning",
                    input_variables={"results": "{{step_1.web_results}}"},
                    dependencies=["step_1"]
                )
            ]

        # Multi-step: File search -> Read -> Summarize
        if ("find" in req_lower or "search" in req_lower) and any(w in req_lower for w in ("assignment", "pdf", "readme", "doc", "file")) and any(w in req_lower for w in ("read", "summarize", "checklist", "explain", "questions")):
            target_kw = "assignment" if "assignment" in req_lower else ("README.md" if "readme" in req_lower else "file")
            return [
                TaskStep(
                    step_id="step_1",
                    description=f"Search for files matching '{target_kw}'",
                    capability="file",
                    tool_name="list_directory",
                    input_variables={"path": "."},
                    output_variables=["files"],
                    dependencies=[]
                ),
                TaskStep(
                    step_id="step_2",
                    description=f"Read contents of the target {target_kw}",
                    capability="file",
                    tool_name="read_file",
                    input_variables={"path": "README.md" if "readme" in req_lower else "{{step_1.files}}"},
                    output_variables=["content"],
                    dependencies=["step_1"]
                ),
                TaskStep(
                    step_id="step_3",
                    description="Analyze contents and generate checklist or summary",
                    capability="reasoning",
                    input_variables={"content": "{{step_2.content}}"},
                    dependencies=["step_2"]
                )
            ]

        # File listing / directory contents
        if re.match(r"(?:list|show|what|see|tell|display|find)\b", core, re.I) and any(w in req_lower for w in ("list files", "list all files", "list directory", "contents of the root directory", "contents of the directory", "current folder")) and not re.search(r"\b(?:and delete|and move|and open|then|larger|bigger|smaller|older|newer|changed|modified|than)\b", req_lower) and (
                re.search(r"\b(?:downloads|documents|desktop|pictures|music|videos)\b", req_lower)
                or not re.search(r"\b(?:in|on|from|inside)\s+(?!(?:the |this |my )?(?:root|current|project|directory|folder)\b)", req_lower)):
            return [
                TaskStep(
                    step_id="step_1",
                    description="List files in directory",
                    capability="file",
                    tool_name="list_directory",
                    input_variables={"path": str(Path.home() / named.group(1).capitalize()) if (
                        named := re.search(r"\b(downloads|documents|desktop|pictures|music|videos)\b", req_lower)) else "."},
                    dependencies=[]
                )
            ]

        # File search / find files
        _file_type_words = ("files", "todo", "pdf", "photo", "picture", "image", "video", "spreadsheet", "word doc",
                            "documents", "music file", "zip")
        if (any(v in req_lower for v in ("find", "search", "locate")) or req_lower.startswith("show me my ") and "todo" not in req_lower) and            any(w in req_lower for w in _file_type_words) and "web" not in req_lower and "online" not in req_lower:
            folder = next((name for name in ("downloads", "documents", "desktop", "pictures", "music", "videos")
                           if name in req_lower), None)
            if folder is None and any(w in req_lower for w in ("current folder", "this folder", "the directory", "current directory")):
                folder = "."
            type_patterns = {
                "pdf": "*.pdf", "word": "*.docx;*.doc", "docx": "*.docx", "excel": "*.xlsx;*.xls;*.csv",
                "spreadsheet": "*.xlsx;*.xls;*.csv", "powerpoint": "*.pptx;*.ppt", "python": "*.py",
                "image": "*.jpg;*.jpeg;*.png;*.gif;*.webp", "photo": "*.jpg;*.jpeg;*.png;*.heic",
                "picture": "*.jpg;*.jpeg;*.png;*.gif", "video": "*.mp4;*.mov;*.mkv;*.avi",
                "music": "*.mp3;*.wav;*.flac;*.m4a", "text": "*.txt;*.md", "zip": "*.zip;*.rar;*.7z",
            }
            content_match = re.search(r"\b(?:for|containing|that contain|with the text)\s+[\"']?(.+?)[\"']?\s*$", user_request, re.I)
            pattern = next((p for word, p in type_patterns.items() if word in req_lower), None)
            by_name = re.search(r"\b(?:named|called)\s+[\"']?([\w\-. ]+?)[\"']?(?:\s+(?:in|on|from)\b.*)?[\s.?!]*$", user_request, re.I)
            by_name = by_name or re.search(r"\b([\w\-]+\.[a-z0-9]{2,5})\b", user_request, re.I)  # "find report.pdf"
            if by_name:
                pattern = f"*{by_name.group(1)}*"
            if content_match and not pattern or "todo" in req_lower:
                # Search text INSIDE files ("search my files for TODO")
                query = "TODO" if "todo" in req_lower and not content_match else content_match.group(1).strip()
                return [
                    TaskStep(
                        step_id="step_1",
                        description=f"Search inside files for '{query}'",
                        capability="file",
                        tool_name="search_in_files",
                        input_variables={"query": query, "directory": str(Path.home() / "Documents") if folder in (None, "documents") else
                                         ("." if folder == "." else str(Path.home() / folder.capitalize())), "extension": "*"},
                        dependencies=[]
                    )
                ]
            plain = {"find", "search", "locate", "show", "me", "my", "all", "the", "files", "file", "documents", "in", "for", "folder", "please", "can", "you", "a", "any", "this", "current",
                     "directory", "hey", "covemind", "jarvis", folder}
            unknown_folder = folder is None and re.search(r"\b(?:in|on|from|inside)\s+(?:my\s+|the\s+)?(?:\w+\s+)?(?:folder|drive|directory)\b", req_lower)
            if (unknown_folder or re.search(r"\b(?:and|or|then|larger|bigger|smaller|older|newer|recent|latest|modified|than)\b", req_lower)
                    or not pattern and set(re.findall(r"\w+", req_lower)) - plain):
                return [self._conversational_step(user_request)]  # a condition or second job we would silently drop
            # Find files by name/type ("find PDF files in my Downloads")
            return [
                TaskStep(
                    step_id="step_1",
                    description=f"Find {pattern or 'all'} files in {folder or 'Documents'}",
                    capability="file",
                    tool_name="find_files",
                    input_variables={"directory": folder.capitalize() if folder and folder != "." else (folder or "Documents"),
                                     "pattern": pattern or "*"},
                    dependencies=[]
                )
            ]

        # Read file
        if re.match(r"read (?!(?:my|the|this|that|a|all)\b)", req_lower) and any(w in req_lower for w in (".txt", ".md", ".json", ".py", "notes", "readme")):
            m = re.search(r"read\s+([\w\.\-]+)", req_lower)
            filename = m.group(1) if m else "README.md"
            return [
                TaskStep(
                    step_id="step_1",
                    description=f"Read file '{filename}'",
                    capability="file",
                    tool_name="read_file",
                    input_variables={"path": filename},
                    dependencies=[]
                )
            ]

        # Delete file. Only a command that starts with "delete" and names one file: a wrong guess
        # here costs the user their file.
        if re.match(r"(?:safely\s+)?delete\b", command) and "memory" not in req_lower and (
                any(w in req_lower for w in (".txt", ".md", "file", "notes")) or re.search(r"\.[a-z0-9]{2,5}\b", req_lower)):
            lead = r"\bdelete\s+(?:(?:the|my|this)\s+)?(?:file\s+)?(?:(?:named|called)\s+)?"
            m = (re.search(lead + r"[\"']([^\"']+\.\w{1,5})[\"']", user_request, re.I)
                 or re.search(lead + r"([~.]?[\w\-./\\]*[\w\-]+\.(?=\w*[a-z])\w{1,5})(?=[\s.,!?]|$)", user_request, re.I)
                 # Names with spaces. Without its ending a name could be a whole folder, so that is asked.
                 or re.search(r"\bdelete\s+(?:the\s+)?(?:file\s+)?([A-Za-z]:[\\/][^\"'<>|*?]+?\.\w{1,5})(?=[\s.,!?]*(?:$|please\b|safely\b))", user_request, re.I)
                 or re.search(r"\bfile\s+(?:named|called)\s+([^\"'<>|*?\\/]+?\.\w{1,5})(?=[\s.,!?]*(?:$|please\b|safely\b|from\b|in\b))", user_request, re.I))
            if not m:
                return [self._clarify_step("Which file should I delete? Please say its full name, for example: delete report.txt")]
            filename = m.group(1).rstrip(".,!?")
            if not re.fullmatch(r"[\"'\s.,!?]*(?:(?:please|now|safely|(?:from|in|on) (?:my |the )?(?:downloads|documents|desktop|pictures|music|videos)(?: folder)?)[\s.,!?]*)*", user_request[m.end():], re.I):
                return [self._conversational_step(user_request)]  # "... if it is empty", "... and notes.txt", "... never mind"
            folder = re.match(r"\W*\s(?:from|in|on) (?:my |the )?(downloads|documents|desktop|pictures|music|videos)\b", user_request[m.end():], re.I)
            if folder and not re.search(r"[\\/]", filename):
                filename = str(Path.home() / folder.group(1).capitalize() / filename)
            return [
                TaskStep(
                    step_id="step_1",
                    description=f"Safely delete file '{filename}'",
                    capability="file",
                    tool_name="safe_delete_file",
                    input_variables={"path": filename},
                    dependencies=[]
                )
            ]

        # System info
        if any(w in req_lower for w in ("system status", "system info", "cpu and memory", "cpu usage")):
            return [
                TaskStep(
                    step_id="step_1",
                    description="Get system information",
                    capability="system",
                    tool_name="get_system_info",
                    input_variables={},
                    dependencies=[]
                )
            ]

        # Windows / application active inspection
        if any(w in req_lower for w in ("running windows", "open windows", "list windows")) or ("notepad" in req_lower and any(w in req_lower for w in ("active", "running", "status"))):
            return [
                TaskStep(
                    step_id="step_1",
                    description="List open desktop windows",
                    capability="desktop",
                    tool_name="list_open_windows",
                    input_variables={},
                    dependencies=[]
                )
            ]

        # Weather. "Will it rain tomorrow?" gets the same forecast, which has the chance of rain.
        rain = _RAIN.fullmatch(core)
        weather_request = f"weather{rain.group(1)}" if rain else user_request
        if (rain or "weather" in req_lower) and not re.search(
                r"\b(?:explain|why|causes?|affects?|about how|describe|homework|essay|lines|paragraph)\b", req_lower):
            city = _weather_city(weather_request)
            if city is None:  # a place or question we can't read: the user's own city would be a wrong answer
                return [self._conversational_step(user_request)]
            # Dedicated weather service (wttr.in): reliable, no API key, no search scraping.
            # An empty location uses the user's saved city or their IP location.
            return [
                TaskStep(
                    step_id="step_1",
                    description=f"Get the weather{' for ' + city if city else ''}",
                    capability="web",
                    tool_name="get_weather",
                    input_variables={"location": city or ""},
                    dependencies=[]
                )
            ]

        # ── Everyday Consumer Tools Heuristics (Phases 4.1 & 5.0) ──

        # Personal To-dos & Notes (Phase 5.0)
        todo = r"(?:to-?\s?dos?)(?: (?:item|task))?"
        todo_list = rf"(?:my |the )?(?:{todo}(?: list)?|(?:task )?list)"
        added = (re.fullmatch(rf"(?:add|put|write|save) (?:an? )?(?:new )?(?:(?:item|task) )?(?:to|on|in) (?:my |the )?{todo}(?: list)?(?: ?[:,-])? (?:to |called |named |saying )?(.+)", core, re.I)
                 or re.fullmatch(rf"(?:add|put|write|save) (?:(?:an? )?(?:new )?{todo} ?:? ?(?:to )?)?(.+?) (?:to|on|in|into) {todo_list}", core, re.I)
                 or re.fullmatch(rf"(?:(?:add|create|make) (?:me )?)?(?:an? |my )?(?:new )?{todo}(?! list\b)(?: ?[:,-])? (?:to |for |called |named |saying )?(.+)", core, re.I)
                 if re.search(r"\bto-?\s?dos?\b|\b(?:task|item) to my list\b", core, re.I)
                 and re.match(r"(?:add|put|write|save|create|make|new)\b|to-?do ?:", core, re.I) else None)
        title = re.sub(r"^([\"'])(.*)\1$", r"\2", added.group(1).strip()) if added else ""
        # "add a todo", "add this to my todo list": the AI asks, or knows what "this" is
        if title and not re.fullmatch(r"(?:it|this|that|these|those|them|an?|the|new|something|list|item|task)(?: \w+)?|(?:app|page|feature|website|tracker|program|script|application|component|manager)\b.*|.* to (?:my|the) .*\blist .*", title, re.I):
            return [
                TaskStep(
                    step_id="step_1",
                    description=f"Add personal to-do '{title}'",
                    capability="everyday",
                    tool_name="manage_personal_notes_and_todos",
                    input_variables={"action": "add", "title": title, "category": "personal"},
                    dependencies=[]
                )
            ]

        # "mark gym as done", "complete todo gym"; "mark it done" needs the AI, which knows what "it" is
        finished = (re.match(r"mark\s+(?:the\s+|my\s+)?(?:(?:to-?do|task)\s+)?[\"']?(?!(?:it|this|that|them|is|as|all|everything|words)\b)(.+?)[\"']?\s+(?:as\s+)?(?:done|completed?|finished)$", core, re.I)
                    or re.match(r"(?:mark|complete|finish)\s+(?:the\s+|my\s+)?to-?do\s+[\"']?(.+?)[\"']?$", core, re.I))
        if finished and re.search(r"\b(?:not|is|was|are)$|^(?:list|first|last|next|previous|second|third)\b", finished.group(1), re.I):
            finished = None
        if finished:
            target = finished.group(1).strip()
            return [
                TaskStep(
                    step_id="step_1",
                    description=f"Complete personal to-do '{target}'",
                    capability="everyday",
                    tool_name="manage_personal_notes_and_todos",
                    input_variables={"action": "complete", "item_id": target},
                    dependencies=[]
                )
            ]

        removed = (re.fullmatch(rf"(?:delete|remove) (?:the |my )?(.+?)(?: (?:task|item|to-?do))? (?:from|off) (?:my |the )?{todo}(?: list)?", core, re.I)
                   or re.fullmatch(rf"(?:delete|remove) (?:the |my )?{todo}(?: ?:)? (.+)", core, re.I))
        target = removed.group(1).strip("\"' ") if removed else ""
        if target and not re.match(r"(?:list|all|everything|every|it|this|that|them|these|those|first|last|next|previous|second|third|old|oldest|newest|completed|done|finished|duplicates?)\b", target, re.I):
            return [
                TaskStep(
                    step_id="step_1",
                    description=f"Delete personal to-do '{target}'",
                    capability="everyday",
                    tool_name="manage_personal_notes_and_todos",
                    input_variables={"action": "delete", "item_id": target},
                    dependencies=[]
                )
            ]

        if re.match(r"(?:show|list|what|check|view|see|read|tell|give|open|my|do i have)", core, re.I) and not re.search(r"\b(?:and|then)\b(?! notes\b)", core, re.I) and (
                re.fullmatch(r"(?:(?:show|list|view|check|open|read|see)(?: me)? )?(?:my |the )?to-?\s?dos?(?: list| items)?", core, re.I) or any(p in req_lower for p in ("show my todo", "show my to-do", "list my todo", "list my to-do", "what are my todo", "what are my to-do", "my todos", "my to-dos", "my todo list", "my to-do list", "check my todo", "check my to-do", "view my todo", "view my to-do"))):
            return [
                TaskStep(
                    step_id="step_1",
                    description="List personal to-do items and notes",
                    capability="everyday",
                    tool_name="manage_personal_notes_and_todos",
                    input_variables={"action": "list", "category": "all"},
                    dependencies=[]
                )
            ]

        # Smart Clipboard Assistant (Phase 5.0)
        if any(p in req_lower for p in ("what's on my clipboard", "what is on my clipboard", "read clipboard", "show clipboard", "check clipboard", "get clipboard", "view clipboard", "paste clipboard", "what did i copy", "read my clipboard")):
            return [
                TaskStep(
                    step_id="step_1",
                    description="Read current system clipboard contents",
                    capability="everyday",
                    tool_name="smart_clipboard_assistant",
                    input_variables={"action": "read"},
                    dependencies=[]
                )
            ]

        if any(p in req_lower for p in ("clipboard history", "show clipboard history", "view clipboard history", "list clipboard history", "recent clipboard")):
            return [
                TaskStep(
                    step_id="step_1",
                    description="View clipboard history buffer",
                    capability="everyday",
                    tool_name="smart_clipboard_assistant",
                    input_variables={"action": "history"},
                    dependencies=[]
                )
            ]

        # "copy this to clipboard" says nothing to copy, and "... and open notepad" is a second job: both go to the AI
        copied = (re.fullmatch(r"(?:copy|put|write|save) (?!(?:to|on)\b)(.+?) (?:to|on|in|into)(?: my| the)? clipboard", core, re.I)
                  or re.fullmatch(r"(?:(?:copy|put|write|save)(?: this(?: [\w ]{1,30})?)? (?:to|on|in|into)(?: my| the)? clipboard|set(?: my| the)? clipboard to) ?:? ?(?!and\b)(.+)", core, re.I))
        content = copied.group(1).strip("\"' ") if copied else ""
        # "my phone number", "your answer": a description; the text itself has to be found first
        if content and (re.search(r"[\"':]", core) or not re.match(r"(?:this|that|it|my|your|our|his|her|the|these|those|above|current|selected|last|all|everything|an?)\b|[\w\- ]+\.[a-z]{2,4}$", content, re.I)):
            return [
                TaskStep(
                    step_id="step_1",
                    description="Write content to system clipboard",
                    capability="everyday",
                    tool_name="smart_clipboard_assistant",
                    input_variables={"action": "write", "content": content},
                    dependencies=[]
                )
            ]

        # Folder smart organization & undo
        if re.fullmatch(r"(?:(?:dry run|preview)(?: how you (?:would|will))?(?: of)? )?(?:clean(?:ing)? up|organi[sz](?:e|ing)|declutter(?:ing)?|tidy(?:ing)?(?: up)?)(?: (?:all )?(?:my|the|this))?"
                        r"(?: (?:messy|whole|entire|cluttered|untidy))? (?:downloads?|desktop|documents?|folder)(?: folder| files)?(?: by (?:type|date|kind))?(?:,? (?:but |and )?(?:don'?t|do not|without) (?:delet|remov|los)\w+ .*)?", core, re.I) and re.search(r"\b(?:downloads?|desktop|documents?)\b", core, re.I):
            target_dir = "Downloads" if "download" in req_lower else "Desktop" if "desktop" in req_lower else "Documents"
            dry_run = "preview" in req_lower or "dry run" in req_lower or "would" in req_lower
            return [
                TaskStep(
                    step_id="step_1",
                    description=f"Smart organize {target_dir} folder (dry_run={dry_run})",
                    capability="everyday",
                    tool_name="smart_organize_folder",
                    input_variables={"directory_path": target_dir, "dry_run": dry_run},
                    output_variables=["organize_result"],
                    dependencies=[]
                ),
                TaskStep(
                    step_id="step_2",
                    description="Summarize organization results and report to user",
                    capability="reasoning",
                    input_variables={"result": "{{step_1.organize_result}}"},
                    dependencies=["step_1"]
                )
            ]

        if re.match(r"(?:undo|rollback)\b", core, re.I) and any(w in req_lower for w in ("undo folder organization", "undo organization", "undo cleanup", "rollback organization")):
            target_dir = "Downloads" if "downloads" in req_lower else ("Desktop" if "desktop" in req_lower else ".")
            return [
                TaskStep(
                    step_id="step_1",
                    description=f"Undo folder organization in {target_dir}",
                    capability="everyday",
                    tool_name="undo_folder_organization",
                    input_variables={"directory_path": target_dir},
                    output_variables=["restore_result"],
                    dependencies=[]
                ),
                TaskStep(
                    step_id="step_2",
                    description="Report restored file status",
                    capability="reasoning",
                    input_variables={"result": "{{step_1.restore_result}}"},
                    dependencies=["step_1"]
                )
            ]

        # List reminders (new ones are handled by _plan_reminder above)
        if re.search(r"\b(?:list|show|check|what are|what's|whats|do i have)\b(?:\s+\w+){0,3}\s+(?:reminders|timers|alarms)\b", req_lower):
            return [
                TaskStep(
                    step_id="step_1",
                    description="List active reminders and timers",
                    capability="everyday",
                    tool_name="list_and_manage_reminders",
                    input_variables={"action": "list"},
                    dependencies=[]
                )
            ]

        # Daily Briefing
        if not re.search(r"\b(?:don'?t|not|no|never|stop|skip|every|everyday|at \d+)\b", req_lower) and any(w in req_lower for w in ("daily briefing", "morning briefing", "give me my briefing", "daily update")):
            return [
                TaskStep(
                    step_id="step_1",
                    description="Generate comprehensive daily briefing",
                    capability="everyday",
                    tool_name="generate_daily_briefing",
                    input_variables={"city": "auto"},
                    output_variables=["briefing_data"],
                    dependencies=[]
                ),
                TaskStep(
                    step_id="step_2",
                    description="Synthesize personalized daily briefing",
                    capability="reasoning",
                    input_variables={"data": "{{step_1.briefing_data}}"},
                    dependencies=["step_1"]
                )
            ]

        # Document extraction and summarization
        if any(w in req_lower for w in ("summarize", "explain", "read")) and any(w in req_lower for w in ("pdf", "docx", "document", "contract")):
            file_cand = "sample.pdf"
            m_path = re.search(r"([\w\-\./\\]+\.(?:pdf|docx|txt|md|csv))", req_lower)
            if m_path:
                file_cand = m_path.group(1)
            elif "desktop" in req_lower:
                file_cand = str(Path.home() / "Desktop" / "document.pdf")
            return [
                TaskStep(
                    step_id="step_1",
                    description=f"Extract document text from '{file_cand}'",
                    capability="everyday",
                    tool_name="summarize_local_document",
                    input_variables={"file_path": file_cand},
                    output_variables=["doc_data"],
                    dependencies=[]
                ),
                TaskStep(
                    step_id="step_2",
                    description="Analyze and summarize document contents",
                    capability="reasoning",
                    input_variables={"text": "{{step_1.doc_data}}"},
                    dependencies=["step_1"]
                )
            ]

        # Everyday Windows Controls (volume, mute, task manager, settings, recycle bin)
        if re.fullmatch(r"(?:un)?mute(?: (?:my|the|this))?(?: (?:volume|sound|audio|pc|laptop|computer|speakers?))?", core, re.I):
            return [
                TaskStep(
                    step_id="step_1",
                    description="Toggle mute on master volume",
                    capability="everyday",
                    tool_name="control_windows_setting",
                    input_variables={"setting": "mute_toggle"},
                    dependencies=[]
                )
            ]

        if re.fullmatch(r"(?:empty|clean|clear)(?: out)?(?: my| the)? recycle bin", core, re.I):
            return [
                TaskStep(
                    step_id="step_1",
                    description="Empty Windows Recycle Bin",
                    capability="everyday",
                    tool_name="control_windows_setting",
                    input_variables={"setting": "empty_recycle_bin"},
                    dependencies=[]
                )
            ]

        if re.fullmatch(r"(?:(?:open|launch|show)(?: me)?(?: my| the)? )?(?:windows settings|settings)(?: app)?", core, re.I):
            return [
                TaskStep(
                    step_id="step_1",
                    description="Open Windows Settings app",
                    capability="everyday",
                    tool_name="control_windows_setting",
                    input_variables={"setting": "open_settings"},
                    dependencies=[]
                )
            ]

        # Email & Message Drafting (Phase 7.0)
        # "write an email validation regex" is no email; two people at once are for the AI
        if (re.match(r"(?:draft|write|compose) (?:me )?(?:an? )?(?:quick |short |new |formal |polite )?(?:e-?mail|message)(?: draft)?(?:$|[,:]| (?:to|for|about|regarding|saying|asking|telling|that|with|and|but)\b)", core, re.I)
                and not re.search(r"\bto [\w.@-]+(?: and |, ?| & )(?!(?:tell|say|saying|ask|asking|open|send|copy|launch|let|inform|put|save|then|and|but|about|do|don'?t|not)\b)\w+", core, re.I)):
            recipient = ""
            m_to = re.search(r"\bto\s+([a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+|[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*|[a-z0-9_-]+)", user_request)
            if m_to:
                cand = m_to.group(1).strip()
                if cand.lower() not in ("saying", "asking", "about", "regarding", "the", "my", "a", "an", "draft", "write", "compose") and not re.match(r" (?:an?|the|my)\b", user_request[m_to.end():]):
                    recipient = cand

            subject = ""
            m_sub = re.search(r"(?:about|regarding|with subject|subject)\s+([^,.\n]+)", user_request, flags=re.IGNORECASE)
            if m_sub:
                subject = m_sub.group(1).strip()
            elif not recipient:
                subject = user_request

            body = user_request
            wanted = re.sub(r"\b(?:do not|don'?t|without|not (?:in|on|via|with|using))\b[^,.;]*", "", req_lower)  # "..., do not open gmail"
            open_client = any(w in wanted for w in ("open", "launch", "send", "gmail", "mail client"))
            chan = "gmail" if "gmail" in wanted else ("mailto" if "mailto" in wanted or open_client else "clipboard")

            return [
                TaskStep(
                    step_id="step_1",
                    description=f"Draft message to '{recipient or 'recipient'}' with subject '{subject or 'General'}'",
                    capability="everyday",
                    tool_name="compose_and_launch_message",
                    input_variables={
                        "recipient": recipient,
                        "subject": subject,
                        "body": body,
                        "channel": chan,
                        "open_client": open_client
                    },
                    dependencies=[]
                )
            ]

        # Conversational fallback
        return [
            TaskStep(
                step_id="step_1",
                description="Process user request and respond",
                capability="reasoning",
                input_variables={"request": user_request},
                dependencies=[]
            )
        ]

    # ─── DAG Execution Engine ─────────────────────────────────────────────────

    def _execute_plan_dag(self, task: AssistantTask, resolved_input: str) -> tuple[str, list[str]]:
        """
        Executes a plan respecting dependencies, parameter validation, security, and verification.
        Returns: (final_answer, candidate_items)
        """
        completed_set: set[str] = set()
        failed_set: set[str] = set()
        step_outputs: dict[str, Any] = {}
        candidate_items: list[str] = []
        final_answer = ""

        while len(completed_set) + len(failed_set) < len(task.plan):
            if task.is_cancelled:
                for s in task.plan:
                    if s.step_id not in completed_set and s.step_id not in failed_set:
                        s.status = TaskStepStatus.SKIPPED
                if task.status != TaskStatus.CANCELLED:
                    task.transition_to(TaskStatus.CANCELLED, details={"reason": "Interrupted by cancellation directive"})
                try:
                    from api.ws_manager import ws_manager
                    if task.session_id:
                        ws_manager.safe_send_to_session(task.session_id, {"type": "TASK_CANCELLED", "task_id": task.task_id, "status": "CANCELLED"})
                    else:
                        log.info(f"[Orchestrator] Task {task.task_id} cancelled (no session_id to notify).")
                except Exception:
                    pass
                return "Task cancelled by user directive.", candidate_items

            # Find ready steps whose dependencies are all completed
            ready_steps = [
                s for s in task.plan
                if s.step_id not in completed_set and s.step_id not in failed_set
                and all(dep in completed_set for dep in s.dependencies)
            ]

            if not ready_steps:
                # Deadlock or broken dependencies
                for s in task.plan:
                    if s.step_id not in completed_set and s.step_id not in failed_set:
                        s.status = TaskStepStatus.SKIPPED
                        failed_set.add(s.step_id)
                break

            for step in ready_steps:
                if task.is_cancelled:
                    for s in task.plan:
                        if s.step_id not in completed_set and s.step_id not in failed_set:
                            s.status = TaskStepStatus.SKIPPED
                    if task.status != TaskStatus.CANCELLED:
                        task.transition_to(TaskStatus.CANCELLED, details={"reason": "Interrupted by cancellation directive"})
                    try:
                        from api.ws_manager import ws_manager
                        if task.session_id:
                            ws_manager.safe_send_to_session(task.session_id, {"type": "TASK_CANCELLED", "task_id": task.task_id, "status": "CANCELLED"})
                        else:
                            log.info(f"[Orchestrator] Task {task.task_id} cancelled (no session_id to notify).")
                    except Exception:
                        pass
                    return "Task cancelled by user directive.", candidate_items

                task.current_step = next((i for i, s in enumerate(task.plan) if s.step_id == step.step_id), 0)
                step.status = TaskStepStatus.RUNNING
                task.add_audit_event("STEP_START", {"step_id": step.step_id, "desc": step.description, "tool": step.tool_name})

                # Reasoning step
                if step.capability == "reasoning" or not step.tool_name:
                    if step.capability == "clarify":
                        step_res = {"success": True, "output": step.description}
                    elif self._is_conversational_plan(task) and self._can_converse():
                        # Plain chat: answer through the configured chat session (persona,
                        # memory context, conversation history and safe tools).
                        step_res = self._converse(resolved_input, task)
                    else:
                        step_res = self._execute_reasoning_step(step, step_outputs, resolved_input)
                    if step_res.get("success"):
                        step.status = TaskStepStatus.COMPLETED
                        step.result = step_res.get("output")
                        step_outputs[step.step_id] = step.result
                        completed_set.add(step.step_id)
                        task.completed_steps.append(step.step_id)
                        final_answer = str(step.result)
                    else:
                        step.status = TaskStepStatus.FAILED
                        step.error = step_res.get("error", "Reasoning failed")
                        failed_set.add(step.step_id)
                        task.failed_steps.append(step.step_id)
                    continue

                # Tool step
                tool_name = step.tool_name
                tool_args = self._resolve_step_args(step.input_variables, step_outputs, tool_name=tool_name)

                missing = self._check_missing_parameters(tool_name, tool_args)
                if missing:
                    task.transition_to(TaskStatus.WAITING_FOR_INPUT, details={"missing": missing, "tool": tool_name})
                    return f"To {step.description.lower()}, I need the {', '.join(missing)}.", candidate_items

                exec_res = self.tool_router.execute_tool(
                    name=tool_name,
                    args=tool_args,
                    interactive=True,
                    cancellation_token=task.cancellation_token
                )
                step.result = exec_res.output
                step.evidence = exec_res.evidence
                step.error = exec_res.error

                if task.is_cancelled:
                    step.status = TaskStepStatus.CANCELLED
                    for s in task.plan:
                        if s.step_id not in completed_set and s.step_id not in failed_set:
                            s.status = TaskStepStatus.SKIPPED
                    if task.status != TaskStatus.CANCELLED:
                        task.transition_to(TaskStatus.CANCELLED, details={"reason": "Interrupted during tool execution"})
                    try:
                        from api.ws_manager import ws_manager
                        if task.session_id:
                            ws_manager.safe_send_to_session(task.session_id, {"type": "TASK_CANCELLED", "task_id": task.task_id, "status": "CANCELLED"})
                        else:
                            log.info(f"[Orchestrator] Task {task.task_id} cancelled (no session_id to notify).")
                    except Exception:
                        pass
                    return "Task cancelled by user directive.", candidate_items


                if exec_res.success:
                    step.status = TaskStepStatus.COMPLETED
                    completed_set.add(step.step_id)
                    task.completed_steps.append(step.step_id)
                    step_outputs[step.step_id] = exec_res.output
                    task.add_audit_event("STEP_SUCCESS", {
                        "step_id": step.step_id,
                        "evidence": exec_res.evidence,
                        "verified": exec_res.verified
                    })
                    if tool_name == "get_active_window_context" and isinstance(exec_res.output, dict):
                        if hasattr(self, "context_tracker"):
                            self.context_tracker.set_window_context(exec_res.output)
                    extracted = self._extract_candidates(tool_name, exec_res.output)
                    if extracted:
                        candidate_items.extend(extracted)
                else:
                    # Failure recovery attempt
                    task.transition_to(TaskStatus.RECOVERING, details={"step_id": step.step_id, "error": exec_res.error})
                    recovered_res = self._attempt_recovery(step, tool_args, exec_res.error, step_outputs)
                    if recovered_res and recovered_res.success:
                        step.status = TaskStepStatus.COMPLETED
                        step.result = recovered_res.output
                        step.evidence = recovered_res.evidence
                        completed_set.add(step.step_id)
                        task.completed_steps.append(step.step_id)
                        step_outputs[step.step_id] = recovered_res.output
                        task.add_audit_event("STEP_RECOVERED", {"step_id": step.step_id, "output": str(recovered_res.output)[:100]})
                    else:
                        step.status = TaskStepStatus.FAILED
                        failed_set.add(step.step_id)
                        task.failed_steps.append(step.step_id)
                        if getattr(exec_res, "timed_out", False):
                            task.transition_to(TaskStatus.TIMED_OUT, details={"failed_step": step.step_id, "error": exec_res.error})
                        else:
                            task.transition_to(TaskStatus.FAILED, details={"failed_step": step.step_id, "error": exec_res.error})
                        if getattr(exec_res, "status", "") == "BLOCKED":
                            why = str((getattr(exec_res, "evidence", None) or {}).get("reason", ""))
                            if "Denied" in why:
                                return "You didn't allow that, so I left everything as it was.", candidate_items
                            if "timed out" in why:
                                return "The permission request expired, so I didn't do it.", candidate_items
                        return f"I couldn't {step.description.lower()}: {exec_res.error}.", candidate_items

        if not final_answer:
            final_answer = self._generate_final_response(resolved_input, task, step_outputs)

        return final_answer, candidate_items

    # ─── Execution Helpers ───────────────────────────────────────────────────

    def _resolve_step_args(self, input_vars: dict, step_outputs: dict, tool_name: Optional[str] = None) -> dict:
        """Resolve {{step_N.var}} interpolations from previous step outputs and reconcile parameter aliases."""
        resolved = {}
        for k, v in input_vars.items():
            if isinstance(v, str) and "{{" in v and "}}" in v:
                match = re.search(r"\{\{([a-zA-Z0-9_]+)\.([a-zA-Z0-9_]+)\}\}", v)
                if match:
                    step_id = match.group(1)
                    val = step_outputs.get(step_id, v)
                    resolved[k] = val
                    continue
            resolved[k] = v

        # Parameter reconciliation for path / file_path
        if tool_name and self.tool_router:
            schema = self.tool_router.get_tool(tool_name)
            fields = set(schema.pydantic_model.model_fields.keys()) if (schema and schema.pydantic_model) else set(schema.parameters.keys() if schema else [])
            if "file_path" in fields and "path" in resolved and "file_path" not in resolved:
                resolved["file_path"] = resolved.pop("path")
            elif "path" in fields and "file_path" in resolved and "path" not in resolved:
                resolved["path"] = resolved.pop("file_path")
        return resolved

    def _check_missing_parameters(self, tool_name: str, args: dict) -> list[str]:
        """Verify that strictly required parameters are not empty strings or None."""
        schema = self.tool_router.get_tool(tool_name) if self.tool_router else None
        if not schema or not schema.pydantic_model:
            return []
        
        missing = []
        for field_name, field_info in schema.pydantic_model.model_fields.items():
            if field_info.is_required() and (args.get(field_name) is None or args.get(field_name) == ""):
                missing.append(field_name)
        return missing

    def _execute_reasoning_step(self, step: TaskStep, step_outputs: dict, original_request: str) -> dict:
        """Execute an LLM reasoning node."""
        if self.reasoning:
            context_str = "\n".join([f"Step Output: {v}" for v in step_outputs.values()])
            prompt = (
                f"User Request: {original_request}\n"
                f"Context from executed steps:\n{context_str}\n\n"
                f"Task: {step.description}\n"
                "Synthesize a clear, accurate, and concise response for the user."
            )
            response = self.reasoning.generate_text(prompt)
            return {"success": True, "output": response}
        return {"success": True, "output": "Execution completed."}

    def _attempt_recovery(self, failed_step: TaskStep, args: dict, error_msg: str, step_outputs: dict) -> Optional[ToolExecutionResult]:
        """Attempt safe single retry or tool fallback."""
        tool_name = failed_step.tool_name
        
        # 1. Safe retry for read_file: try listing directory or finding close match
        if tool_name == "read_file":
            target_path = args.get("file_path", "")
            log.info(f"[Orchestrator] Attempting recovery for failed read_file('{target_path}')")
            list_res = self.tool_router.execute_tool("list_directory", {"path": "."}, interactive=False)
            if list_res.success and isinstance(list_res.output, str):
                base_target = target_path.split("/")[-1].split("\\")[-1].lower()
                base_stem = base_target.rsplit(".", 1)[0] if "." in base_target else base_target
                for line in list_res.output.split("\n"):
                    line_lower = line.lower()
                    if (base_target in line_lower or (base_stem and base_stem in line_lower)) and "." in line:
                        guessed_file = line.strip().split()[-1]
                        log.info(f"[Orchestrator] Recovered candidate file: {guessed_file}")
                        return self.tool_router.execute_tool("read_file", {"file_path": guessed_file}, interactive=False)

        # 2. Safe retry for web_search: simplify query
        if tool_name == "web_search":
            q = args.get("query", "")
            words = q.split()
            if len(words) > 3:
                simplified_q = " ".join(words[:3])
                log.info(f"[Orchestrator] Retrying web_search with simplified query: {simplified_q}")
                return self.tool_router.execute_tool("web_search", {"query": simplified_q}, interactive=False)

        return None

    # ─── Conversational path ──────────────────────────────────────────────────

    @staticmethod
    def _is_conversational_plan(task: AssistantTask) -> bool:
        """True for the single-step 'just talk to the user' plan (no tools involved)."""
        plan = getattr(task, "plan", None) or []
        return (len(plan) == 1 and plan[0].capability == "reasoning"
                and not plan[0].tool_name)

    def _can_converse(self) -> bool:
        reasoning = getattr(self.brain, "reasoning", None) if self.brain is not None else None
        return reasoning is not None and hasattr(reasoning, "send_message")

    @staticmethod
    def _run_coro_sync(coro, timeout: float = 15.0):
        """
        Run a coroutine to completion from synchronous code without ever blocking the event
        loop it may belong to (the old run_coroutine_threadsafe(...).result() call deadlocked
        when invoked on the loop's own thread).
        """
        import asyncio as _asyncio
        try:
            _asyncio.get_running_loop()
        except RuntimeError:
            return _asyncio.run(coro)          # no loop in this thread: run directly
        # A loop is running in this thread: execute on a short-lived helper thread.
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=1) as pool:
            return pool.submit(_asyncio.run, coro).result(timeout=timeout)

    def _enrich_prompt_sync(self, user_request: str, session_id: Optional[str], user_id: Optional[str]) -> str:
        """Add memory context / recent conversation to the user's message (best effort)."""
        context_mgr = getattr(self.brain, "context", None) if self.brain is not None else None
        if context_mgr is None or not hasattr(context_mgr, "build_enriched_prompt"):
            return user_request

        async def _enrich():
            try:
                return await context_mgr.build_enriched_prompt(
                    user_request, session_id=session_id, user_id=user_id
                )
            except TypeError:
                return await context_mgr.build_enriched_prompt(user_request)

        try:
            enriched = self._run_coro_sync(_enrich())
            return enriched or user_request
        except Exception as e:
            log.warning(f"[Orchestrator] Prompt enrichment skipped: {e}")
            return user_request

    def _converse(self, user_request: str, task: AssistantTask) -> dict:
        """Answer a conversational request through the brain's chat session."""
        session_id = getattr(task, "session_id", None)
        user_id = getattr(task, "user_id", None)
        enriched = with_current_time(self._with_open_question(self._enrich_prompt_sync(user_request, session_id, user_id)))
        reasoning = self.brain.reasoning
        try:
            try:
                raw = reasoning.send_message(enriched, raw_message=user_request,
                                             session_id=session_id, user_id=user_id)
            except TypeError:
                # Older/simple engines without per-session support.
                raw = reasoning.send_message(enriched, raw_message=user_request)
        except Exception as e:
            error_log.error(f"[Orchestrator] Conversational reply failed: {e}")
            return {"success": False, "error": f"I could not reach the language model: {e}"}

        response = raw
        formatter = getattr(self.brain, "response", None)
        if formatter is not None and hasattr(formatter, "format_response"):
            try:
                response = formatter.format_response(raw)
            except Exception:
                response = raw
        return {"success": True, "output": str(response)}

    def _generate_final_response(self, user_request: str, task: AssistantTask, step_outputs: dict) -> str:
        """Compose the final natural-language response."""
        if not step_outputs:
            session_id = getattr(task, "session_id", None)
            user_id = getattr(task, "user_id", None)
            if self.brain and hasattr(self.brain, "context") and hasattr(self.brain, "reasoning"):
                enriched = with_current_time(self._with_open_question(self._enrich_prompt_sync(user_request, session_id, user_id)))
                raw_res = self.brain.reasoning.send_message(
                    enriched, raw_message=user_request, session_id=session_id, user_id=user_id
                )
                if hasattr(self.brain, "response"):
                    return self.brain.response.format_response(raw_res)
                return str(raw_res)
            elif self.reasoning:
                return self.reasoning.send_message(user_request, session_id=session_id, user_id=user_id)
            return "Done."

        # Say back exactly what was set: the user relies on the time in this reply.
        if [s.tool_name for s in task.plan] == ["create_reminder_or_timer"]:
            return self._humanize_result(task, step_outputs)

        # If LLM reasoning available, synthesize final presentation
        if self.reasoning:
            outputs_summary = "\n".join([f"- {k}: {str(v)[:1500]}" for k, v in step_outputs.items()])
            prompt = (
                f"You are Covemind, an AI personal assistant.\n"
                f"User asked: {user_request}\n"
                f"You executed the following task plan successfully:\n{outputs_summary}\n\n"
                "Respond to the user with a helpful, natural, and accurate summary of the results."
            )
            res = self.reasoning.generate_text(prompt)
            if res and res.strip():
                return res

        return self._humanize_result(task, step_outputs)

    @staticmethod
    def _humanize_result(task: AssistantTask, step_outputs: dict) -> str:
        """Plain-language reply built from tool output (used when no language model answered)."""
        import ast
        # Use the most recent step that actually produced something (an empty summary step
        # must not hide the search results the user asked for).
        non_empty = [v for v in step_outputs.values() if v not in (None, "") and str(v).strip()]
        value = non_empty[-1] if non_empty else ""
        tool = next((s.tool_name for s in reversed(getattr(task, "plan", None) or [])
                     if s.step_id in step_outputs and s.tool_name), None)
        if isinstance(value, str) and value.strip().startswith("{"):
            try:
                value = ast.literal_eval(value.strip())
            except (ValueError, SyntaxError):
                return value
        if not isinstance(value, dict):
            return str(value) if value not in (None, "") else "Done."

        if value.get("success") is False:
            return f"That didn't work: {value.get('error') or value.get('message') or 'unknown error'}."
        if tool == "create_reminder_or_timer" and value.get("when_text"):
            title = value.get("title") or "Reminder"
            if title in ("Alarm", "Wake up"):
                return f"Okay, alarm set for {value['when_text']}. Keep this PC on and awake: it can't ring while it is off or asleep."
            if title in ("Timer", "Reminder"):
                return f"Okay, {title.lower()} set for {value['when_text']}."
            return f"Okay, I'll remind you {value['when_text']}: {title}."
        for key in ("message", "summary", "briefing_markdown", "body", "text", "result", "output"):
            if isinstance(value.get(key), str) and value[key].strip():
                return value[key]
        for key in ("items", "todos", "pending_todos", "results", "files", "reminders"):
            items = value.get(key)
            if isinstance(items, list):
                if not items:
                    return "Nothing found."
                lines = []
                for item in items[:10]:
                    if isinstance(item, dict):
                        lines.append("- " + str(item.get("content") or item.get("title") or item.get("name") or item))
                    else:
                        lines.append(f"- {item}")
                more = f"\n…and {len(items) - 10} more." if len(items) > 10 else ""
                return "\n".join(lines) + more
        simple = {k: v for k, v in value.items() if k != "success" and isinstance(v, (str, int, float, bool))}
        details = ", ".join(f"{k.replace('_', ' ')}: {v}" for k, v in list(simple.items())[:4])
        return f"Done. {details}" if details else "Done."

    def _extract_candidates(self, tool_name: str, output: Any) -> list[str]:
        """Extract candidate items from tool outputs for referential follow-up."""
        candidates = []
        if tool_name == "list_directory" and isinstance(output, str):
            for line in output.split("\n"):
                clean = line.strip()
                if clean and not clean.startswith("Contents"):
                    candidates.append(clean)
        return candidates[:10]

    def _handle_memory_persistence(
        self,
        task: AssistantTask,
        result: str,
        execution_context: Optional[ExecutionContext] = None
    ) -> None:
        """
        Apply memory policy to persist only meaningful facts or preferences.
        Strictly honors store_memory=False to prevent writing to conversational or semantic memory.
        """
        store_allowed = True
        if execution_context is not None:
            store_allowed = execution_context.store_memory
        elif hasattr(task, "store_memory"):
            store_allowed = task.store_memory

        if not store_allowed:
            log.info(f"[Orchestrator] Memory persistence skipped for task {task.task_id} (store_memory=False).")
            return

        if not self.memory_manager:
            return

        tier, category = MemoryPolicy.classify_interaction(task.user_request)
        sess_id = execution_context.session_id if execution_context else getattr(task, "session_id", None)
        u_id = execution_context.user_id if execution_context else getattr(task, "user_id", None)
        if tier in (MemoryTier.USER_PREFERENCE, MemoryTier.LONG_TERM_KNOWLEDGE):
            self.memory_manager.store_exchange(task.user_request, str(result)[:500], session_id=sess_id, user_id=u_id)
            log.info(f"[Orchestrator] Persisted to long-term memory [{category}]: {task.user_request[:60]}")
        else:
            if hasattr(self.memory_manager._memory, "conversations"):
                self.memory_manager._memory.conversations.add_turn("user", task.user_request, session_id=sess_id, user_id=u_id)
                self.memory_manager._memory.conversations.add_turn("assistant", str(result)[:500], session_id=sess_id, user_id=u_id)
