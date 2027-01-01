"""
Covemind Brain — Tool Router
Structured tool calling hub with schemas, permission checks,
execution validation, and dynamic tool discovery.
"""

import difflib
import time
from dataclasses import dataclass, field
from typing import Optional, Callable, Any
from enum import Enum

from core.logger import log, error_log
from core.security import guard, RiskLevel, UNTRUSTED_SOURCE_TOOLS
from core.brain.task_model import current_turn_security, turn_actions


def _activity(kind: str, **fields) -> None:
    try:
        from core.activity import record
        record(kind, **fields)
    except Exception:
        pass
from core.brain.tool_contract import ToolContract, ToolExecutionResult, ConfirmationPolicy, RetryPolicy
from core.brain.verifier import ResultVerifier


# ─── Tool Schema ──────────────────────────────────────────────────────────────

@dataclass
class ToolSchema:
    """Structured metadata for a registered tool."""
    name:                 str
    description:          str
    callable:             Callable
    category:             str = "general"
    risk_level:           RiskLevel = RiskLevel.READ_ONLY
    requires_confirmation: bool = False
    confirmation_policy:  ConfirmationPolicy = ConfirmationPolicy.NEVER
    timeout_seconds:      int = 30
    retry_allowed:        bool = True
    retry_policy:         RetryPolicy = RetryPolicy.RETRY_ONCE
    reversible:           bool = False
    parameters:           dict = field(default_factory=dict)
    pydantic_model:       Any = None
    requires_binaries:    list[str] = field(default_factory=list)


def jarvis_tool(
    name: Optional[str] = None,
    category: str = "general",
    risk_level: Optional[RiskLevel] = None,
    risk: Optional[RiskLevel] = None,
    requires_binaries: Optional[list[str]] = None,
    requires: Optional[list[str]] = None,
    requires_confirmation: Optional[bool] = None,
    timeout_seconds: int = 30,
    description: Optional[str] = None,
    retry_allowed: bool = True,
    retry_policy: RetryPolicy = RetryPolicy.RETRY_ONCE,
    reversible: bool = False,
    parameters: Optional[dict] = None,
    pydantic_model: Any = None,
):
    """
    Declarative tool registration decorator (@jarvis_tool).
    Attaches structured ToolSchema metadata to callable functions,
    enabling seamless discovery and declarative registration in ToolRouter.
    """
    effective_risk = risk_level or risk or RiskLevel.SAFE
    effective_binaries = requires_binaries or requires or []

    if requires_confirmation is None:
        needs_confirm = effective_risk in (RiskLevel.HIGH, RiskLevel.CRITICAL)
    else:
        needs_confirm = requires_confirmation

    def decorator(func: Callable) -> Callable:
        tool_name = name or getattr(func, "__name__", "custom_tool")
        tool_desc = description or (func.__doc__ or "").strip().split("\n")[0]

        # Generate Pydantic Model dynamically if not provided
        model = pydantic_model
        if model is None:
            import inspect
            from pydantic import create_model
            fields = {}
            try:
                sig = inspect.signature(func)
                for p_name, param in sig.parameters.items():
                    p_type = param.annotation if param.annotation != inspect.Parameter.empty else Any
                    d_val = param.default if param.default != inspect.Parameter.empty else ...
                    fields[p_name] = (p_type, d_val)
                model = create_model(f"{tool_name}Model", **fields)
            except Exception as e:
                log.debug(f"Pydantic model generation deferred for {tool_name}: {e}")

        schema = ToolSchema(
            name=tool_name,
            description=tool_desc,
            callable=func,
            category=category,
            risk_level=effective_risk,
            requires_confirmation=needs_confirm,
            confirmation_policy=ConfirmationPolicy.ALWAYS if needs_confirm else ConfirmationPolicy.NEVER,
            timeout_seconds=timeout_seconds,
            retry_allowed=retry_allowed,
            retry_policy=retry_policy,
            reversible=reversible,
            parameters=parameters or {},
            pydantic_model=model,
            requires_binaries=effective_binaries,
        )

        func.__jarvis_tool__ = True
        func.__jarvis_tool_schema__ = schema
        return func

    return decorator


# Only look something up; running them again changes nothing.
SAFE_TO_REPEAT = {
    "web_search", "search_news", "get_weather", "fetch_webpage", "read_and_summarize_webpage", "read_file", "list_directory",
    "find_files", "search_in_files", "get_file_info", "get_system_info", "list_open_windows", "analyze_screen",
    "summarize_local_document", "generate_daily_briefing", "get_active_window_context", "list_scheduled_tasks", "graphify_query",
}


def _in_plain_words(result: Any) -> str:
    if not isinstance(result, dict):
        return str(result)[:300]
    if result.get("when_text"):
        return f"{result.get('title', 'Reminder')}: {result['when_text']}"
    return str(result.get("message") or result.get("action") or "the action you asked for")[:300]


def no_such_tool(name: str, known: list[str]) -> str:
    """AI models sometimes shorten a tool's name; naming the closest one lets them correct themselves."""
    close = difflib.get_close_matches(name, known, n=1)
    return f"Tool '{name}' not found in registry." + (f" Nothing was done. Did you mean '{close[0]}'? Call that one." if close else "")


class ToolRouter:
    """
    Central tool calling hub.
    Manages tool registration, routing, permission enforcement,
    and execution validation.
    """

    def __init__(self):
        import concurrent.futures
        self._registry: dict[str, ToolSchema] = {}
        self._categories: dict[str, list[str]] = {}
        self._worker_pool = concurrent.futures.ThreadPoolExecutor(max_workers=4, thread_name_prefix="jarvis_tool_worker")
        self._session_affine_running: dict[str, Any] = {}
        log.info("ToolRouter initialized.")

    def _is_session_affine(self, name: str, schema: Optional[ToolSchema]) -> bool:
        """Identify if a tool requires single-threaded affinity (Playwright / COM / Win32)."""
        if not schema:
            return False
        cat = getattr(schema, "category", "").lower()
        if cat in ("browser", "desktop", "automation", "uia", "com", "repl", "ghost"):
            return True
        return any(k in name.lower() for k in ("browser", "window", "mouse", "keyboard", "screenshot", "screen", "uia_", "com_", "repl_", "ghost_"))

    # ─── Registration ─────────────────────────────────────────────────────────

    def register(self, schema: ToolSchema) -> None:
        """Register a tool with its schema."""
        self._registry[schema.name] = schema

        # Track categories
        cat = schema.category
        if cat not in self._categories:
            self._categories[cat] = []
        if schema.name not in self._categories[cat]:
            self._categories[cat].append(schema.name)

        log.debug(f"Tool registered: {schema.name} [{cat}]")

    def register_contract(self, contract: Any) -> None:
        """Register a ToolContract canonical declaration."""
        self.register(contract)

    def register_decorated_tool(self, func: Callable) -> Optional[ToolSchema]:
        """
        Register a single callable decorated with @jarvis_tool.
        If not decorated, falls back to register_callable.
        """
        schema = getattr(func, "__jarvis_tool_schema__", None)
        if schema and isinstance(schema, ToolSchema):
            self.register(schema)
            return schema
        self.register_callable(func)
        return self.get_tool(getattr(func, "__name__", ""))

    def register_decorated_tools(self, target: Any) -> int:
        """
        Scan a module, dictionary, class, or iterable of callables for @jarvis_tool decorations
        and register each discovered tool.

        Returns:
            Number of decorated tools registered.
        """
        count = 0
        if isinstance(target, dict):
            items = list(target.values())
        elif hasattr(target, "__iter__") and not isinstance(target, (str, bytes)):
            items = list(target)
        else:
            # Module or object inspection
            items = [getattr(target, attr_name) for attr_name in dir(target) if not attr_name.startswith("_")]

        for item in items:
            if callable(item) and hasattr(item, "__jarvis_tool_schema__"):
                schema = getattr(item, "__jarvis_tool_schema__")
                if isinstance(schema, ToolSchema):
                    self.register(schema)
                    count += 1

        log.info(f"Registered {count} decorated tools in ToolRouter.")
        return count

    def register_callable(
        self,
        func: Callable,
        name: Optional[str] = None,
        description: Optional[str] = None,
        category: str = "general",
        risk_level: RiskLevel = RiskLevel.SAFE,
        requires_confirmation: bool = False,
        timeout_seconds: int = 30,
    ) -> None:
        """
        Register a plain callable as a tool, auto-extracting name and docstring.

        Args:
            func:                  The tool function.
            name:                  Optional tool name override.
            description:           Optional description override.
            category:              Tool category for grouping.
            risk_level:            Security risk level.
            requires_confirmation: Whether to require user confirmation.
            timeout_seconds:       Execution timeout.
        """
        tool_name = name or getattr(func, "__name__", "custom_tool")
        tool_desc = description or (func.__doc__ or "").strip().split("\n")[0]
        schema = ToolSchema(
            name=tool_name,
            description=tool_desc,
            callable=func,
            category=category,
            risk_level=risk_level,
            requires_confirmation=requires_confirmation,
            timeout_seconds=timeout_seconds,
        )
        
        # Generate Pydantic Model dynamically
        import inspect
        from pydantic import create_model
        fields = {}
        sig = inspect.signature(func)
        for name, param in sig.parameters.items():
            param_type = param.annotation if param.annotation != inspect.Parameter.empty else Any
            default_val = param.default if param.default != inspect.Parameter.empty else ...
            fields[name] = (param_type, default_val)
        
        try:
            schema.pydantic_model = create_model(f"{func.__name__}Model", **fields)
        except Exception as e:
            log.warning(f"Could not generate Pydantic model for {func.__name__}: {e}")

        self.register(schema)

    def register_tools_from_module(self, module, category: str, risk_overrides: Optional[dict] = None) -> int:
        """
        Auto-register all public functions from a tool module.

        Args:
            module:         The module to scan for tool functions.
            category:       Category to assign to all tools from this module.
            risk_overrides: Optional dict of {function_name: RiskLevel} overrides.

        Returns:
            Number of tools registered.
        """
        count = 0
        overrides = risk_overrides or {}

        for attr_name in dir(module):
            if attr_name.startswith("_"):
                continue
            attr = getattr(module, attr_name)
            if callable(attr) and hasattr(attr, "__name__"):
                # Skip classes, constants, etc.
                if isinstance(attr, type):
                    continue
                risk = overrides.get(attr_name, RiskLevel.SAFE)
                self.register_callable(
                    func=attr,
                    category=category,
                    risk_level=risk,
                    requires_confirmation=(risk in (RiskLevel.HIGH, RiskLevel.CRITICAL)),
                )
                count += 1

        log.info(f"Registered {count} tools from module category: {category}")
        return count

    def load_custom_tools(self, custom_tools_dir: Optional[str] = None) -> int:
        """Dynamically load and register python scripts from tools/custom/ after multi-stage validation."""
        import os
        import importlib.util
        from pathlib import Path
        from core.brain.custom_tool_pipeline import validate_tool_source, DEFAULT_CUSTOM_DIR, QUARANTINE_DIRNAME

        # Anchored to the project, not the current working directory.
        custom_dir = Path(custom_tools_dir) if custom_tools_dir else DEFAULT_CUSTOM_DIR
        if not custom_dir.exists():
            return 0

        quarantine_dir = custom_dir / QUARANTINE_DIRNAME
        quarantine_dir.mkdir(parents=True, exist_ok=True)
        count = 0

        for py_file in custom_dir.glob("*.py"):
            if py_file.name == "__init__.py" or py_file.parent.name == "_quarantine":
                continue

            try:
                with open(py_file, "r", encoding="utf-8") as f:
                    source_code = f.read()
            except Exception as read_err:
                error_log.error(f"Cannot read custom tool file {py_file.name}: {read_err}")
                continue

            # Run validation pipeline
            is_valid, reason, _ = validate_tool_source(source_code, filename=str(py_file))
            if not is_valid:
                error_log.error(f"Rejecting custom tool {py_file.name} due to contract failure: {reason}. Quarantining.")
                # Move to quarantine
                quarantined_dest = quarantine_dir / f"quarantined_{py_file.name}"
                try:
                    import shutil
                    shutil.move(str(py_file), str(quarantined_dest))
                except Exception as move_err:
                    error_log.error(f"Failed to move rejected file {py_file.name} to quarantine: {move_err}")
                continue
                
            module_name = f"custom_tools_{py_file.stem}"
            spec = importlib.util.spec_from_file_location(module_name, py_file)
            if spec and spec.loader:
                try:
                    names_before = set(self._registry)
                    module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(module)
                    # Check for @jarvis_tool decorated tools first
                    dec_count = self.register_decorated_tools(module)
                    if dec_count > 0:
                        count += dec_count
                    else:
                        # Fallback for plain undecorated functions
                        overrides = {}
                        for attr_name in dir(module):
                            if not attr_name.startswith("_"):
                                overrides[attr_name] = RiskLevel.HIGH
                        count += self.register_tools_from_module(module, category="custom", risk_overrides=overrides)

                    # LLM-generated code declares its own risk level in its decorator, so that
                    # declaration cannot be trusted: every generated tool asks the owner before
                    # each run until it has been reviewed (and the flag cleared deliberately).
                    for new_name in set(self._registry) - names_before:
                        self._registry[new_name].requires_confirmation = True
                except Exception as e:
                    error_log.error(f"Failed to load validated custom tool {py_file.name}: {e}")
                    
        if count > 0:
            log.info(f"Loaded {count} auto-generated tools from {custom_tools_dir}")
        return count


    # ─── Discovery ────────────────────────────────────────────────────────────

    def get_tool(self, name: str) -> Optional[ToolSchema]:
        """Look up a tool by name."""
        return self._registry.get(name)

    @staticmethod
    def _session_can_confirm() -> bool:
        """True when a UI confirmation handler exists and the current call belongs to a session."""
        from core.security import guard
        from core.brain.task_model import current_execution_context
        if getattr(guard, "_confirmation_handler", None) is None:
            return False
        ctx = current_execution_context.get()
        return bool(ctx and getattr(ctx, "session_id", None))

    def get_all_callables(self, categories: Optional[list[str]] = None) -> list[Callable]:
        """Return registered tool callables wrapped to use execute_tool, optionally filtered by category."""
        import inspect
        import functools
        
        callables = []
        for schema in self._registry.values():
            if categories and schema.category not in categories:
                continue
            def make_wrapper(s):
                original = s.callable
                sig = inspect.signature(original)
                
                @functools.wraps(original)
                def wrapper(*args, **kwargs):
                    bound = sig.bind(*args, **kwargs)
                    bound.apply_defaults()
                    # Ask the owner (via the UI confirmation bridge) when a live session can
                    # answer; otherwise risky tools are blocked rather than silently run.
                    res = self.execute_tool(s.name, bound.arguments,
                                            interactive=self._session_can_confirm())
                    if res["success"]:
                        return str(res["result"])
                    else:
                        return f"Action Failed: {res.get('error', 'Unknown Error')}"
                return wrapper
                
            callables.append(make_wrapper(schema))
        return callables

    def get_categories(self) -> dict[str, list[str]]:
        """Return tool categories mapping for prompt composition."""
        return dict(self._categories)

    @property
    def tool_count(self) -> int:
        return len(self._registry)

    # ─── Execution ────────────────────────────────────────────────────────────

    def execute_tool(
        self,
        name: str,
        args: dict,
        interactive: bool = True,
        cancellation_token: Optional[Any] = None,
    ) -> ToolExecutionResult:
        """
        Authoritative single execution pathway for ALL tools.
        Enforces schema validation, single security policy gate, interactive confirmation,
        perceptual/deterministic post-condition verification, and structured audit trails.

        Args:
            name:               Tool name to execute.
            args:               Arguments to pass to the tool.
            interactive:        Whether user confirmation is available.
            cancellation_token: Optional threading.Event to abort execution.

        Returns:
            ToolExecutionResult with success, output, evidence, error, verified, reversible.
        """
        t_start = time.perf_counter()

        if cancellation_token and hasattr(cancellation_token, "is_set") and cancellation_token.is_set():
            return ToolExecutionResult(
                success=False,
                status="CANCELLED",
                output=None,
                error="Tool execution cancelled by user directive."
            )

        schema = self._registry.get(name)
        if not schema:
            return ToolExecutionResult(
                success=False,
                status="FAILED",
                output=None,
                error=no_such_tool(name, list(self._registry))
            )

        # 1. Validate arguments using Pydantic
        if schema.pydantic_model:
            from pydantic import ValidationError
            try:
                validated = schema.pydantic_model(**args)
                args = validated.model_dump()
            except ValidationError as e:
                return ToolExecutionResult(
                    success=False,
                    status="FAILED",
                    output=None,
                    error=f"Validation Error: {e.errors()}"
                )

        # 2. Single Policy Decision Point
        allowed, eff_risk, req_confirm, reason = guard.evaluate_tool_execution(
            tool_name=name,
            args=args,
            declared_risk=schema.risk_level,
            interactive=interactive,
            declared_requires_confirmation=schema.requires_confirmation,
            untrusted_context=bool((current_turn_security.get() or {}).get("untrusted_content_seen")),
        )
        if not allowed:
            log.warning(f"Tool '{name}' blocked: {reason}")
            _activity("blocked", tool=name, risk=eff_risk.value, reason=reason, args=args)
            return ToolExecutionResult(
                success=False,
                status="BLOCKED",
                output=None,
                error=f"Blocked: {reason}",
                evidence={"risk_level": eff_risk.value, "reason": reason}
            )

        # Check session affinity for GUI / Browser tools to prevent concurrent overlap
        from core.brain.task_model import current_execution_context
        ctx = current_execution_context.get()
        session_id = ctx.session_id if ctx and ctx.session_id else "default"

        is_affine = self._is_session_affine(name, schema)
        affine_key = f"{session_id}:{schema.category}" if is_affine else None

        if is_affine and affine_key:
            active_fut = self._session_affine_running.get(affine_key)
            if active_fut is not None and not active_fut.done():
                return ToolExecutionResult(
                    success=False,
                    status="BLOCKED",
                    timed_out=False,
                    cleanup_succeeded=False,
                    output=None,
                    error=f"Session-affine operation '{name}' blocked: a previous operation on session '{session_id}' is still active."
                )

        # 3. Thread-safe WebSocket execution event delivery
        try:
            from api.ws_manager import ws_manager
            from core.brain.task_model import current_execution_context
            exec_ctx = current_execution_context.get()
            event_payload = {
                "type": "execution_event",
                "event_type": "tool_executing",
                "tool": name,
                "args": str(args)[:200]
            }
            if exec_ctx and exec_ctx.session_id:
                ws_manager.safe_send_to_session(exec_ctx.session_id, event_payload)
            else:
                log.debug(f"Skipping private tool execution broadcast for '{name}'; no authenticated owning session.")
        except Exception as emit_err:
            log.debug(f"Could not emit tool execution event: {emit_err}")

        # 4. Execute tool with timeout enforcement and cooperative deadlines
        import concurrent.futures
        import inspect
        timeout_sec = schema.timeout_seconds if hasattr(schema, "timeout_seconds") and schema.timeout_seconds else 30

        # Inspect if tool supports cooperative cancellation or deadline
        sig = inspect.signature(schema.callable)
        call_kwargs = dict(args)
        if "cancellation_token" in sig.parameters and "cancellation_token" not in call_kwargs:
            call_kwargs["cancellation_token"] = cancellation_token
        if "deadline" in sig.parameters and "deadline" not in call_kwargs:
            call_kwargs["deadline"] = time.time() + timeout_sec

        try:
            # Worker threads don't inherit contextvars: run the tool in this request's context.
            import contextvars
            future = self._worker_pool.submit(contextvars.copy_context().run, schema.callable, **call_kwargs)
            if is_affine and affine_key:
                self._session_affine_running[affine_key] = future

            try:
                result = future.result(timeout=timeout_sec)
            except concurrent.futures.TimeoutError:
                elapsed_ms = (time.perf_counter() - t_start) * 1000.0
                error_msg = f"Tool '{name}' execution timed out after {timeout_sec}s."
                error_log.error(error_msg)
                
                if turn_actions.get() is not None and name not in SAFE_TO_REPEAT:
                    turn_actions.get().append(f"I started it, but it took too long, so please check whether it finished ({name.replace('_', ' ')})")

                # Signal cooperative cancellation if available
                if cancellation_token and hasattr(cancellation_token, "set"):
                    cancellation_token.set()

                # Clean up session resources to prevent worker corruption
                cleanup_ok = True
                if schema.category == "browser" or "browser" in name:
                    try:
                        from tools.browser_tools import close_browser
                        close_browser()
                    except Exception as b_err:
                        error_log.warning(f"Browser cleanup after timeout encountered error: {b_err}")
                        cleanup_ok = False

                # We preserve the worker pool without shutdown(wait=False).
                # Session-affine operations block overlap until the background thread completes or terminates.
                return ToolExecutionResult(
                    success=False,
                    status="TIMED_OUT",
                    timed_out=True,
                    cleanup_succeeded=cleanup_ok,
                    output=None,
                    error=error_msg,
                    execution_time_ms=elapsed_ms
                )

            if cancellation_token and hasattr(cancellation_token, "is_set") and cancellation_token.is_set():
                return ToolExecutionResult(
                    success=False,
                    status="CANCELLED",
                    output=None,
                    error="Tool execution cancelled by user directive."
                )

            elapsed_ms = (time.perf_counter() - t_start) * 1000.0
            result_summary = str(result)[:200]

            # Internet content can carry prompt-injection instructions: from here on in this
            # request, state-changing / data-egress tools need the owner's confirmation.
            if name in UNTRUSTED_SOURCE_TOOLS:
                turn_sec = current_turn_security.get()
                if turn_sec is not None:
                    turn_sec["untrusted_content_seen"] = True
                    turn_sec["untrusted_sources"].append(name)

            # 5. Deterministic post-condition verification
            ver_res = ResultVerifier.verify_tool_result(name, args, result)

            # Audit log with secret masking
            guard.log_tool_execution(name, args, result_summary)
            log.info(f"Tool executed: {name} [{elapsed_ms:.1f}ms, verified={ver_res.verified}, level={ver_res.level.value}] → {result_summary[:80]}")

            is_error_str = isinstance(result, str) and (
                result.startswith("Error") or
                result.startswith("Failed") or
                "process not found" in result.lower() or
                "error fetching webpage" in result.lower() or
                "error navigating" in result.lower()
            )

            _activity("tool", tool=name, risk=eff_risk.value, args=args,
                      ok=bool(ver_res.verified and not is_error_str),
                      summary=result_summary, ms=round(elapsed_ms))

            # Remembered so that a request is never carried out twice when the AI drops out halfway.
            done = turn_actions.get()
            refused = is_error_str or isinstance(result, dict) and result.get("success") is False  # nothing happened
            if done is not None and name not in SAFE_TO_REPEAT and args.get("action") not in ("list", "read", "history") and not refused:
                ok = ver_res.verified
                done.append(_in_plain_words(result) if ok else f"I tried, but could not confirm it: {ver_res.details or result_summary}")

            # If post-conditions were unverified or tool returned error, fail execution
            if not ver_res.verified or is_error_str:
                err_detail = ver_res.details if (ver_res.details and not ver_res.verified) else (str(result) if is_error_str else f"Tool '{name}' failed verification.")
                return ToolExecutionResult(
                    success=False,
                    status="FAILED",
                    timed_out=False,
                    output=result,
                    evidence=ver_res.evidence,
                    verified=ver_res.verified,
                    reversible=getattr(schema, "reversible", False),
                    execution_time_ms=elapsed_ms,
                    error=err_detail
                )

            return ToolExecutionResult(
                success=True,
                status="COMPLETED",
                timed_out=False,
                output=result,
                evidence=ver_res.evidence,
                verified=ver_res.verified,
                reversible=getattr(schema, "reversible", False),
                execution_time_ms=elapsed_ms,
                error=None
            )

        except Exception as e:
            elapsed_ms = (time.perf_counter() - t_start) * 1000.0
            error_msg = f"Tool '{name}' failed: {str(e)}"
            error_log.error(error_msg)
            return ToolExecutionResult(
                success=False,
                status="FAILED",
                timed_out=False,
                output=None,
                error=error_msg,
                execution_time_ms=elapsed_ms
            )

    def execute_tool_safe(self, name: str, args: dict) -> str:
        """
        Execute a tool and return result as string. Safe wrapper for LLM tool calls.

        Args:
            name: Tool name.
            args: Tool arguments.

        Returns:
            String result or error message.
        """
        result = self.execute_tool(name, args)
        if result["success"]:
            return str(result["result"])
        return f"Error: {result['error']}"

    # ─── Introspection ────────────────────────────────────────────────────────

    def list_tools(self) -> list[dict]:
        """Return a summary list of all registered tools."""
        return [
            {
                "name":     s.name,
                "category": s.category,
                "risk":     s.risk_level.value,
                "description": s.description,
            }
            for s in self._registry.values()
        ]
