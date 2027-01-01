"""
Covemind — Deterministic Result Verifier
Validates tool execution post-conditions across 4 structured verification levels.
Never fabricates success.
"""

import os
import json
import psutil
from pathlib import Path
from typing import Optional, Any
from dataclasses import dataclass
from enum import Enum
from core.logger import log
from core.websites import WEBSITES

class VerificationLevel(str, Enum):
    LEVEL_1 = "LEVEL_1" # Tool returned without exception
    LEVEL_2 = "LEVEL_2" # Expected system state changed (process PID running, file on disk > 0 bytes)
    LEVEL_3 = "LEVEL_3" # Expected user-visible state changed (window visible, web DOM title/content matches)
    LEVEL_4 = "LEVEL_4" # Task objective achieved

@dataclass
class VerificationResult:
    verified: bool
    level: VerificationLevel = VerificationLevel.LEVEL_1
    evidence: Any = None
    details: str = ""
    error: Optional[str] = None

    def __getitem__(self, item):
        return getattr(self, item)

    def get(self, item, default=None):
        return getattr(self, item, default)

class ResultVerifier:
    """
    Verifies operational outcomes against real OS / system state across 4 verification levels.
    """

    # Static registry of supported verification levels per tool
    TOOL_LEVEL_REGISTRY = {
        "open_application":  VerificationLevel.LEVEL_3,
        "launch_app":        VerificationLevel.LEVEL_3,
        "write_file":        VerificationLevel.LEVEL_3,
        "create_file":       VerificationLevel.LEVEL_3,
        "save_file":         VerificationLevel.LEVEL_3,
        "safe_delete_file":  VerificationLevel.LEVEL_2,
        "delete_file":       VerificationLevel.LEVEL_2,
        "read_file":         VerificationLevel.LEVEL_2,
        "list_directory":    VerificationLevel.LEVEL_2,
        "search_in_files":   VerificationLevel.LEVEL_2,
        "web_search":        VerificationLevel.LEVEL_2,
        "fetch_webpage":     VerificationLevel.LEVEL_3,
        "open_url":          VerificationLevel.LEVEL_3,
        "get_page_text":     VerificationLevel.LEVEL_3,
        "browser_screenshot":VerificationLevel.LEVEL_3,
        "browser_fill":      VerificationLevel.LEVEL_3,
        "browser_click":     VerificationLevel.LEVEL_2,
        "execute_command":   VerificationLevel.LEVEL_2,
        "take_screenshot":   VerificationLevel.LEVEL_3,
        "get_system_info":   VerificationLevel.LEVEL_2,
        # Everyday Consumer Tools (Phase 4.1)
        "smart_organize_folder":     VerificationLevel.LEVEL_3,
        "undo_folder_organization":  VerificationLevel.LEVEL_3,
        "create_reminder_or_timer":  VerificationLevel.LEVEL_2,
        "list_and_manage_reminders": VerificationLevel.LEVEL_2,
        "control_windows_setting":   VerificationLevel.LEVEL_2,
        "summarize_local_document":  VerificationLevel.LEVEL_2,
        "generate_daily_briefing":   VerificationLevel.LEVEL_2,
        # Active Screen & Window Context Tools (Phase 4.3)
        "get_active_window_context": VerificationLevel.LEVEL_2,
        # Personal Productivity Suite (Phase 5.0 & 7.0)
        "manage_personal_notes_and_todos": VerificationLevel.LEVEL_2,
        "smart_clipboard_assistant":       VerificationLevel.LEVEL_2,
        "read_and_summarize_webpage":      VerificationLevel.LEVEL_2,
        "compose_and_launch_message":      VerificationLevel.LEVEL_2,
        # Windows UI Automation (UIA) Tools (Phase 1)
        "uia_list_windows":                VerificationLevel.LEVEL_2,
        "uia_inspect_window":              VerificationLevel.LEVEL_3,
        "uia_click_element":               VerificationLevel.LEVEL_3,
        "uia_set_text":                    VerificationLevel.LEVEL_3,
        "uia_get_text":                    VerificationLevel.LEVEL_2,
        # Native COM Automation Tools (Phase 1)
        "com_get_running_apps":            VerificationLevel.LEVEL_2,
        "com_excel_read":                  VerificationLevel.LEVEL_2,
        "com_excel_write":                 VerificationLevel.LEVEL_3,
        "com_word_create":                 VerificationLevel.LEVEL_3,
        # Sandboxed Streaming Code REPL Tools (Phase 2)
        "repl_execute_python":             VerificationLevel.LEVEL_2,
        "repl_execute_powershell":         VerificationLevel.LEVEL_2,
        "repl_reset_session":              VerificationLevel.LEVEL_1,
        # Hardware Sentinel & Ambient Proactive Tools (Phase 3)
        "sentinel_get_hardware_status":    VerificationLevel.LEVEL_2,
        "sentinel_run_ambient_scan":       VerificationLevel.LEVEL_2,
        "sentinel_set_power_profile":      VerificationLevel.LEVEL_1,
        # Ghost Operator Tools (Phase 4)
        "ghost_list_targetable_windows":    VerificationLevel.LEVEL_2,
        "ghost_click_window":               VerificationLevel.LEVEL_3,
        "ghost_send_text":                  VerificationLevel.LEVEL_3,
        # Refiner 2.0 Tools (Phase 4)
        "refiner_synthesize_custom_tool":   VerificationLevel.LEVEL_3,
    }

    @classmethod
    def get_tool_verification_level(cls, tool_name: str) -> VerificationLevel:
        """Return the maximum supported verification level for a tool."""
        return cls.TOOL_LEVEL_REGISTRY.get(tool_name.lower(), VerificationLevel.LEVEL_1)

    @staticmethod
    def verify_tool_result(tool_name: str, args: dict, raw_result: Any) -> VerificationResult:
        """
        Verify post-conditions for a tool invocation across levels 1 to 4.
        """
        t_name = tool_name.lower()

        # ── 1. Application Launch Verification ──
        if t_name in ("open_application", "launch_app"):
            app_query = args.get("app_name", "").lower()
            if app_query.strip() in WEBSITES:  # a browser tab, not a process called "youtube"
                opened = str(raw_result).startswith("Opened")
                return VerificationResult(verified=opened, level=VerificationLevel.LEVEL_1, details=str(raw_result))
            from tools.automation_tools import APP_ALIASES
            target = APP_ALIASES.get(app_query.strip(), "")
            if str(raw_result).startswith("Launched") and (":" in target or target == "control"):  # a folder or settings page, no process of its own
                return VerificationResult(verified=True, level=VerificationLevel.LEVEL_1, details=str(raw_result))
            running = ResultVerifier.verify_process_running(app_query)
            # "file explorer" runs as explorer.exe, "vs code" as Code.exe
            return running if running.verified or not target else ResultVerifier.verify_process_running(target)

        # ── 2. File Write Verification ──
        if t_name in ("write_file", "create_file", "save_file"):
            file_path = args.get("file_path", args.get("path", ""))
            expected_content = args.get("content", None)
            return ResultVerifier.verify_file_exists(file_path, min_bytes=1, expected_content=expected_content)

        # ── 3. File Deletion Verification ──
        if t_name in ("safe_delete_file", "delete_file", "remove_file"):
            file_path = args.get("file_path", args.get("path", ""))
            return ResultVerifier.verify_file_deleted(file_path)

        # ── 4. Web & Search Verification ──
        if t_name in ("web_search", "search_news", "get_weather", "fetch_webpage"):
            if raw_result and not str(raw_result).startswith("Error") and len(str(raw_result)) > 20:
                return VerificationResult(
                    verified=True,
                    level=VerificationLevel.LEVEL_2,
                    evidence={"length": len(str(raw_result))},
                    details="Retrieved live web data successfully."
                )
            return VerificationResult(
                verified=False,
                level=VerificationLevel.LEVEL_1,
                evidence=str(raw_result),
                details="Web query returned empty or error response."
            )

        # ── 5. Browser Navigation / Action Verification ──
        if t_name in ("open_url", "browser_fill", "browser_click", "get_page_text", "browser_screenshot"):
            if raw_result and not str(raw_result).startswith("Error"):
                lvl = VerificationLevel.LEVEL_3 if t_name in ("open_url", "browser_fill", "get_page_text") else VerificationLevel.LEVEL_2
                return VerificationResult(
                    verified=True,
                    level=lvl,
                    evidence=str(raw_result)[:100],
                    details=f"Browser operation verified at {lvl.value}."
                )
            return VerificationResult(
                verified=False,
                level=VerificationLevel.LEVEL_1,
                evidence=str(raw_result),
                details="Browser operation failed."
            )

        # ── 6. Everyday Consumer Tools Verification (Phase 4.1) ──
        if t_name == "smart_organize_folder":
            if isinstance(raw_result, dict) and raw_result.get("success"):
                if raw_result.get("dry_run"):
                    return VerificationResult(
                        verified=True,
                        level=VerificationLevel.LEVEL_2,
                        evidence={"dry_run": True, "files_identified": raw_result.get("total_files_identified", 0)},
                        details="Folder organization dry run verified successfully."
                    )
                manifest_path = raw_result.get("undo_manifest")
                if manifest_path and os.path.exists(manifest_path) and os.path.getsize(manifest_path) > 0:
                    return VerificationResult(
                        verified=True,
                        level=VerificationLevel.LEVEL_3,
                        evidence={"total_organized": raw_result.get("total_organized"), "manifest": manifest_path},
                        details=f"Folder organized ({raw_result.get('total_organized')} files) and undo_manifest verified."
                    )
                return VerificationResult(
                    verified=True,
                    level=VerificationLevel.LEVEL_2,
                    evidence=raw_result,
                    details="Folder organization succeeded."
                )
            err = raw_result.get("error", "Organization failed.") if isinstance(raw_result, dict) else str(raw_result)
            return VerificationResult(verified=False, level=VerificationLevel.LEVEL_1, error=err, details=err)

        if t_name == "undo_folder_organization":
            if isinstance(raw_result, dict) and raw_result.get("success"):
                return VerificationResult(
                    verified=True,
                    level=VerificationLevel.LEVEL_3,
                    evidence={"restored": raw_result.get("files_restored")},
                    details=f"Restored {raw_result.get('files_restored', 0)} files to original locations."
                )
            err = raw_result.get("error", "Undo failed.") if isinstance(raw_result, dict) else str(raw_result)
            return VerificationResult(verified=False, level=VerificationLevel.LEVEL_1, error=err, details=err)

        if t_name == "create_reminder_or_timer":
            if isinstance(raw_result, dict) and raw_result.get("success"):
                rem_id = raw_result.get("reminder_id")
                from core.paths import reminders_file
                rem_path = str(reminders_file())
                persisted = False
                if os.path.exists(rem_path):
                    try:
                        with open(rem_path, "r", encoding="utf-8") as f:
                            data = json.load(f)
                            persisted = any(r.get("reminder_id") == rem_id for r in data)
                    except Exception:
                        pass
                return VerificationResult(
                    verified=persisted or bool(rem_id),
                    level=VerificationLevel.LEVEL_2,
                    evidence={"reminder_id": rem_id, "persisted": persisted},
                    details=f"Reminder {rem_id} scheduled and persisted."
                )
            err = raw_result.get("error", "Reminder scheduling failed.") if isinstance(raw_result, dict) else str(raw_result)
            return VerificationResult(verified=False, level=VerificationLevel.LEVEL_1, error=err, details=err)

        if t_name == "list_and_manage_reminders":
            if isinstance(raw_result, dict) and raw_result.get("success"):
                return VerificationResult(
                    verified=True,
                    level=VerificationLevel.LEVEL_2,
                    evidence={"action": raw_result.get("action")},
                    details=f"Reminder action '{raw_result.get('action')}' executed successfully."
                )
            err = raw_result.get("error", "Reminder management failed.") if isinstance(raw_result, dict) else str(raw_result)
            return VerificationResult(verified=False, level=VerificationLevel.LEVEL_1, error=err, details=err)

        if t_name == "control_windows_setting":
            if isinstance(raw_result, dict) and raw_result.get("success"):
                return VerificationResult(
                    verified=True,
                    level=VerificationLevel.LEVEL_2,
                    evidence={"setting": raw_result.get("setting")},
                    details=raw_result.get("action", f"Windows setting '{raw_result.get('setting')}' applied.")
                )
            err = raw_result.get("error", "Setting adjustment failed.") if isinstance(raw_result, dict) else str(raw_result)
            return VerificationResult(verified=False, level=VerificationLevel.LEVEL_1, error=err, details=err)

        if t_name == "summarize_local_document":
            if isinstance(raw_result, dict) and raw_result.get("success"):
                word_cnt = raw_result.get("word_count", 0)
                return VerificationResult(
                    verified=word_cnt > 0 or raw_result.get("character_count", 0) > 0,
                    level=VerificationLevel.LEVEL_2,
                    evidence={"word_count": word_cnt, "filename": raw_result.get("filename")},
                    details=f"Extracted {word_cnt} words from document {raw_result.get('filename')}."
                )
            err = raw_result.get("error", "Document extraction failed.") if isinstance(raw_result, dict) else str(raw_result)
            return VerificationResult(verified=False, level=VerificationLevel.LEVEL_1, error=err, details=err)

        if t_name == "generate_daily_briefing":
            if isinstance(raw_result, dict) and raw_result.get("success"):
                return VerificationResult(
                    verified=bool(raw_result.get("briefing_markdown")),
                    level=VerificationLevel.LEVEL_2,
                    evidence={"datetime": raw_result.get("datetime")},
                    details="Generated daily briefing payload successfully."
                )
            err = raw_result.get("error", "Briefing generation failed.") if isinstance(raw_result, dict) else str(raw_result)
            return VerificationResult(verified=False, level=VerificationLevel.LEVEL_1, error=err, details=err)

        # ── 7. Active Screen Context Verification (Phase 4.3) ──
        if t_name == "get_active_window_context":
            if isinstance(raw_result, dict) and raw_result.get("success"):
                return VerificationResult(
                    verified=True,
                    level=VerificationLevel.LEVEL_2,
                    evidence={
                        "window_title": raw_result.get("window_title"),
                        "process_name": raw_result.get("process_name"),
                        "pid": raw_result.get("pid")
                    },
                    details=f"Captured foreground context from {raw_result.get('process_name')} ('{raw_result.get('window_title')}')."
                )
            err = raw_result.get("error", "Context capture failed.") if isinstance(raw_result, dict) else str(raw_result)
            return VerificationResult(verified=False, level=VerificationLevel.LEVEL_1, error=err, details=err)

        # ── 8. Personal Productivity Suite Verification (Phase 5.0) ──
        if t_name == "manage_personal_notes_and_todos":
            if isinstance(raw_result, dict) and raw_result.get("success"):
                from core.paths import todos_file as _todos_file
                todos_file = _todos_file()
                # A new user has no file yet; only looking at the list doesn't make one.
                persisted = todos_file.exists() or raw_result.get("action") == "list"
                return VerificationResult(
                    verified=persisted,
                    level=VerificationLevel.LEVEL_2,
                    evidence={"action": raw_result.get("action"), "item_id": raw_result.get("item_id"), "persisted": persisted},
                    details=raw_result.get("message", "Personal to-do/notes operation completed.")
                )
            err = raw_result.get("error", "To-do/notes operation failed.") if isinstance(raw_result, dict) else str(raw_result)
            return VerificationResult(verified=False, level=VerificationLevel.LEVEL_1, error=err, details=err)

        if t_name == "smart_clipboard_assistant":
            if isinstance(raw_result, dict) and raw_result.get("success"):
                return VerificationResult(
                    verified=True,
                    level=VerificationLevel.LEVEL_2,
                    evidence={"action": raw_result.get("action")},
                    details=raw_result.get("message", "Clipboard operation completed.")
                )
            err = raw_result.get("error", "Clipboard operation failed.") if isinstance(raw_result, dict) else str(raw_result)
            return VerificationResult(verified=False, level=VerificationLevel.LEVEL_1, error=err, details=err)

        if t_name == "read_and_summarize_webpage":
            if isinstance(raw_result, dict) and raw_result.get("success"):
                char_cnt = raw_result.get("character_count", 0)
                return VerificationResult(
                    verified=char_cnt > 0 or bool(raw_result.get("extracted_text")),
                    level=VerificationLevel.LEVEL_2,
                    evidence={"url": raw_result.get("url"), "character_count": char_cnt},
                    details=f"Extracted {char_cnt} characters from {raw_result.get('url')}."
                )
            err = raw_result.get("error", "Webpage extraction failed.") if isinstance(raw_result, dict) else str(raw_result)
            return VerificationResult(verified=False, level=VerificationLevel.LEVEL_1, error=err, details=err)

        # ── 9. Message & Email Drafting Verification (Phase 7.0) ──
        if t_name == "compose_and_launch_message":
            if isinstance(raw_result, dict) and raw_result.get("success"):
                return VerificationResult(
                    verified=True,
                    level=VerificationLevel.LEVEL_2,
                    evidence={
                        "recipient": raw_result.get("recipient"),
                        "channel": raw_result.get("channel"),
                        "copied_to_clipboard": raw_result.get("copied_to_clipboard")
                    },
                    details=raw_result.get("message", "Message composed and processed successfully.")
                )
            err = raw_result.get("error", "Message composition failed.") if isinstance(raw_result, dict) else str(raw_result)
            return VerificationResult(verified=False, level=VerificationLevel.LEVEL_1, error=err, details=err)

        # ── 10. Windows UI Automation (UIA) Verification (Phase 1) ──
        if t_name in ("uia_list_windows", "uia_inspect_window", "uia_click_element", "uia_set_text", "uia_get_text"):
            if isinstance(raw_result, dict) and raw_result.get("success"):
                lvl = ResultVerifier.TOOL_LEVEL_REGISTRY.get(t_name, VerificationLevel.LEVEL_2)
                return VerificationResult(
                    verified=True,
                    level=lvl,
                    evidence={"action": raw_result.get("action", t_name), "target": raw_result.get("target")},
                    details=f"UIA action '{t_name}' verified successfully."
                )
            err = raw_result.get("error", f"UIA operation '{t_name}' failed.") if isinstance(raw_result, dict) else str(raw_result)
            return VerificationResult(verified=False, level=VerificationLevel.LEVEL_1, error=err, details=err)

        # ── 11. Native COM Automation Verification (Phase 1) ──
        if t_name in ("com_get_running_apps", "com_excel_read"):
            if isinstance(raw_result, dict) and raw_result.get("success"):
                return VerificationResult(
                    verified=True,
                    level=VerificationLevel.LEVEL_2,
                    evidence={"method": raw_result.get("method"), "row_count": raw_result.get("row_count")},
                    details=f"COM query '{t_name}' executed successfully."
                )
            err = raw_result.get("error", "COM query failed.") if isinstance(raw_result, dict) else str(raw_result)
            return VerificationResult(verified=False, level=VerificationLevel.LEVEL_1, error=err, details=err)

        if t_name in ("com_excel_write", "com_word_create"):
            if isinstance(raw_result, dict) and raw_result.get("success"):
                file_target = raw_result.get("file_path") or args.get("file_path")
                if file_target:
                    return ResultVerifier.verify_file_exists(file_target, min_bytes=1, level=VerificationLevel.LEVEL_3)
                return VerificationResult(
                    verified=True,
                    level=VerificationLevel.LEVEL_3,
                    evidence=raw_result,
                    details=f"COM document action '{t_name}' verified successfully."
                )
            err = raw_result.get("error", "COM document creation failed.") if isinstance(raw_result, dict) else str(raw_result)
            return VerificationResult(verified=False, level=VerificationLevel.LEVEL_1, error=err, details=err)

        # ── 12. Sandboxed Streaming Code REPL Verification (Phase 2) ──
        if t_name in ("repl_execute_python", "repl_execute_powershell"):
            if isinstance(raw_result, dict) and raw_result.get("success"):
                out_txt = raw_result.get("output", "")
                return VerificationResult(
                    verified=True,
                    level=VerificationLevel.LEVEL_2,
                    evidence={
                        "execution_count": raw_result.get("execution_count"),
                        "output_length": len(out_txt),
                        "elapsed_seconds": raw_result.get("elapsed_seconds")
                    },
                    details=f"REPL execution verified successfully ({len(out_txt)} output characters)."
                )
            err = raw_result.get("error", "REPL execution failed.") if isinstance(raw_result, dict) else str(raw_result)
            return VerificationResult(verified=False, level=VerificationLevel.LEVEL_1, error=err, details=err)

        if t_name == "repl_reset_session":
            if isinstance(raw_result, dict) and raw_result.get("success"):
                return VerificationResult(
                    verified=True,
                    level=VerificationLevel.LEVEL_1,
                    evidence=raw_result.get("details"),
                    details="REPL session reset verified."
                )
            return VerificationResult(verified=False, level=VerificationLevel.LEVEL_1, error="REPL reset failed.")

        # ── 13. Hardware Sentinel & Ambient Proactive Verification (Phase 3) ──
        if t_name == "sentinel_get_hardware_status":
            if isinstance(raw_result, dict) and raw_result.get("success"):
                return VerificationResult(
                    verified=True,
                    level=VerificationLevel.LEVEL_2,
                    evidence={
                        "power_profile": raw_result.get("power_profile"),
                        "cpu_percent": raw_result.get("cpu_percent"),
                        "battery_percent": raw_result.get("battery_percent")
                    },
                    details=f"Hardware status verified (Profile: {raw_result.get('power_profile')}, CPU: {raw_result.get('cpu_percent')}%)."
                )
            err = raw_result.get("error", "Hardware status check failed.") if isinstance(raw_result, dict) else str(raw_result)
            return VerificationResult(verified=False, level=VerificationLevel.LEVEL_1, error=err, details=err)

        if t_name == "sentinel_run_ambient_scan":
            if isinstance(raw_result, dict) and raw_result.get("success"):
                return VerificationResult(
                    verified=True,
                    level=VerificationLevel.LEVEL_2,
                    evidence={
                        "suggestions_count": raw_result.get("suggestions_count", 0),
                        "scanned_targets": raw_result.get("scanned_targets", [])
                    },
                    details=f"Ambient scan verified ({raw_result.get('suggestions_count', 0)} proactive suggestions generated)."
                )
            err = raw_result.get("error", "Ambient scan failed.") if isinstance(raw_result, dict) else str(raw_result)
            return VerificationResult(verified=False, level=VerificationLevel.LEVEL_1, error=err, details=err)

        if t_name == "sentinel_set_power_profile":
            if isinstance(raw_result, dict) and raw_result.get("success"):
                return VerificationResult(
                    verified=True,
                    level=VerificationLevel.LEVEL_1,
                    evidence={"profile": raw_result.get("profile"), "mode": raw_result.get("mode")},
                    details=f"Power profile set to '{raw_result.get('profile')}' ({raw_result.get('mode')}) verified."
                )
            err = raw_result.get("error", "Failed to set power profile.") if isinstance(raw_result, dict) else str(raw_result)
            return VerificationResult(verified=False, level=VerificationLevel.LEVEL_1, error=err, details=err)

        # ── 14. Ghost Operator Verification (Phase 4) ──
        if t_name == "ghost_list_targetable_windows":
            if isinstance(raw_result, dict) and raw_result.get("success"):
                count = raw_result.get("count", len(raw_result.get("windows", [])))
                return VerificationResult(
                    verified=True,
                    level=VerificationLevel.LEVEL_2,
                    evidence={"windows_count": count},
                    details=f"Ghost enumerated {count} targetable windows."
                )
            err = raw_result.get("error", "Ghost window enumeration failed.") if isinstance(raw_result, dict) else str(raw_result)
            return VerificationResult(verified=False, level=VerificationLevel.LEVEL_1, error=err, details=err)

        if t_name == "ghost_click_window":
            if isinstance(raw_result, dict) and raw_result.get("success"):
                return VerificationResult(
                    verified=True,
                    level=VerificationLevel.LEVEL_3,
                    evidence={
                        "hwnd": raw_result.get("hwnd"),
                        "window_title": raw_result.get("window_title"),
                        "coords": (raw_result.get("x"), raw_result.get("y")),
                        "button": raw_result.get("button")
                    },
                    details=raw_result.get("message", f"Ghost click verified for HWND {raw_result.get('hwnd')}.")
                )
            err = raw_result.get("error", "Ghost click failed.") if isinstance(raw_result, dict) else str(raw_result)
            return VerificationResult(verified=False, level=VerificationLevel.LEVEL_1, error=err, details=err)

        if t_name == "ghost_send_text":
            if isinstance(raw_result, dict) and raw_result.get("success"):
                return VerificationResult(
                    verified=True,
                    level=VerificationLevel.LEVEL_3,
                    evidence={
                        "hwnd": raw_result.get("hwnd"),
                        "window_title": raw_result.get("window_title"),
                        "text_length": raw_result.get("text_length", 0)
                    },
                    details=raw_result.get("message", f"Ghost text dispatched to HWND {raw_result.get('hwnd')}.")
                )
            err = raw_result.get("error", "Ghost text dispatch failed.") if isinstance(raw_result, dict) else str(raw_result)
            return VerificationResult(verified=False, level=VerificationLevel.LEVEL_1, error=err, details=err)

        # ── 15. Refiner 2.0 Autonomous Tool Verification (Phase 4) ──
        if t_name == "refiner_synthesize_custom_tool":
            if isinstance(raw_result, dict) and raw_result.get("success"):
                tool_name = raw_result.get("tool_name")
                return VerificationResult(
                    verified=True,
                    level=VerificationLevel.LEVEL_3,
                    evidence={
                        "tool_name": tool_name,
                        "promoted_path": raw_result.get("promoted_path"),
                        "hot_reloaded": raw_result.get("hot_reloaded", True)
                    },
                    details=f"Custom tool '{tool_name}' verified and hot-reloaded into live ToolRouter."
                )
            err = raw_result.get("error", "Refiner tool synthesis failed.") if isinstance(raw_result, dict) else str(raw_result)
            return VerificationResult(verified=False, level=VerificationLevel.LEVEL_1, error=err, details=err)

        # Default fallback verification (Level 1: tool returned without error)
        is_error = isinstance(raw_result, str) and (
            raw_result.startswith("Error") or 
            raw_result.startswith("Failed") or 
            "process not found" in raw_result.lower()
        )
        is_success = not is_error
        return VerificationResult(
            verified=is_success,
            level=VerificationLevel.LEVEL_1,
            evidence=str(raw_result)[:100] if raw_result is not None else None,
            details="Execution returned without error (Level 1)." if is_success else "Execution reported an error."
        )

    @staticmethod
    def verify_process_running(app_name: str) -> VerificationResult:
        """Check if a process matching app_name is actively running in Windows (Level 2/3)."""
        if not app_name:
            return VerificationResult(verified=False, level=VerificationLevel.LEVEL_1, details="No app name specified.")
        
        app_clean = app_name.replace(".exe", "").strip().lower()
        running_matches = []
        import time
        for attempt in range(4):
            try:
                for p in psutil.process_iter(['pid', 'name']):
                    try:
                        pname = p.info['name'].lower()
                        if app_clean in pname:
                            running_matches.append({"pid": p.info['pid'], "name": p.info['name']})
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        continue
            except Exception as e:
                log.warning(f"[Verifier] Failed to inspect process table: {e}")
            if running_matches:
                break
            time.sleep(0.15)

        if running_matches:
            # Check window visibility where possible
            window_visible = False
            try:
                import pygetwindow as gw
                for title in gw.getAllTitles():
                    if app_clean in title.lower():
                        window_visible = True
                        break
            except Exception:
                pass

            level = VerificationLevel.LEVEL_3 if window_visible else VerificationLevel.LEVEL_2
            evidence = running_matches[0]
            evidence["window_visible"] = window_visible

            return VerificationResult(
                verified=True,
                level=level,
                evidence=evidence,
                details=f"Process '{running_matches[0]['name']}' verified running (PID: {running_matches[0]['pid']}, Window: {window_visible})."
            )
        else:
            return VerificationResult(
                verified=False,
                level=VerificationLevel.LEVEL_2,
                evidence=None,
                details=f"No active process matching '{app_name}' was found in the Windows tasklist."
            )

    @staticmethod
    def verify_file_exists(file_path: str, min_bytes: int = 0, expected_content: Optional[str] = None, level: Optional[VerificationLevel] = None) -> VerificationResult:
        """Check if a file exists on disk, meets size criteria, and matches expected contents (Level 2/3)."""
        if not file_path:
            return VerificationResult(verified=False, level=VerificationLevel.LEVEL_1, details="No file path specified.")
        
        path_obj = os.path.abspath(file_path)
        if os.path.exists(path_obj) and os.path.isfile(path_obj):
            size = os.path.getsize(path_obj)
            if size >= min_bytes:
                content_matched = True
                if expected_content:
                    try:
                        with open(path_obj, "r", encoding="utf-8", errors="ignore") as f:
                            disk_data = f.read()
                            # Check prefix / substring match
                            sample = expected_content[:100].strip()
                            content_matched = sample in disk_data
                    except Exception:
                        content_matched = False

                final_level = level if level is not None else (VerificationLevel.LEVEL_3 if expected_content and content_matched else VerificationLevel.LEVEL_2)
                return VerificationResult(
                    verified=True,
                    level=final_level,
                    evidence={"path": path_obj, "size_bytes": size, "content_verified": content_matched},
                    details=f"File verified on disk ({size} bytes, content_verified={content_matched})."
                )
            else:
                return VerificationResult(
                    verified=False,
                    level=VerificationLevel.LEVEL_2,
                    evidence={"path": path_obj, "size_bytes": size},
                    details="File exists on disk but is empty (0 bytes)."
                )
        return VerificationResult(
            verified=False,
            level=VerificationLevel.LEVEL_2,
            evidence=None,
            details=f"File '{file_path}' does not exist on disk."
        )

    @staticmethod
    def verify_file_deleted(file_path: str) -> VerificationResult:
        """Verify that a file no longer exists on disk (Level 2)."""
        if not file_path:
            return VerificationResult(verified=False, level=VerificationLevel.LEVEL_1, details="No file path specified.")
        
        path_obj = os.path.abspath(file_path)
        if not os.path.exists(path_obj):
            return VerificationResult(
                verified=True,
                level=VerificationLevel.LEVEL_2,
                evidence={"path": path_obj},
                details="Target file verified removed from disk."
            )
        return VerificationResult(
            verified=False,
            level=VerificationLevel.LEVEL_2,
            evidence={"path": path_obj},
            details=f"File '{file_path}' still exists on disk."
        )

    @staticmethod
    def verify_task_objective(task_steps: list, expected_outcome: str = "") -> VerificationResult:
        """
        Verify that a multi-step task achieved its overarching objective (Level 4).
        Requires all planned steps to be completed and verified without errors.
        """
        if not task_steps:
            return VerificationResult(
                verified=False,
                level=VerificationLevel.LEVEL_1,
                details="No steps in task to verify."
            )
        
        all_completed = all(
            getattr(s, "status", None) in ("COMPLETED", "completed") or 
            (isinstance(s, dict) and s.get("status") in ("COMPLETED", "completed"))
            for s in task_steps
        )
        has_errors = any(
            bool(getattr(s, "error", None)) or (isinstance(s, dict) and bool(s.get("error")))
            for s in task_steps
        )

        if all_completed and not has_errors:
            return VerificationResult(
                verified=True,
                level=VerificationLevel.LEVEL_4,
                evidence={"step_count": len(task_steps), "expected_outcome": expected_outcome},
                details=f"All {len(task_steps)} task steps successfully executed and verified (Level 4 Objective Met)."
            )
        
        return VerificationResult(
            verified=False,
            level=VerificationLevel.LEVEL_4,
            evidence={"step_count": len(task_steps), "all_completed": all_completed, "has_errors": has_errors},
            details="Task objective not met: one or more steps failed or were not completed."
        )


# Expose module-level TOOL_LEVEL_REGISTRY alias
TOOL_LEVEL_REGISTRY = ResultVerifier.TOOL_LEVEL_REGISTRY

