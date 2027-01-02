"""
Covemind Everyday Tools Suite (Phase 4.1)
Consumer-friendly tools for everyday Windows users:
- smart_organize_folder: Automated smart downloads/desktop decluttering with undo
- undo_folder_organization: 1-click restore from undo manifest
- create_reminder_or_timer: Persistent reminders with Windows Toast & WebSocket triggers
- list_and_manage_reminders: List, cancel, or clear active timers and reminders
- control_windows_setting: Friendly OS controls (volume, task manager, settings, recycle bin)
- summarize_local_document: PDF, Word docx, CSV, TXT, MD document extraction
- generate_daily_briefing: Unified morning/daily briefing combining time, weather, reminders & system health
"""

import os
import re
import sys
import time
import json
import uuid
import shutil
import psutil
import zipfile
import threading
import subprocess
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional, Any, Dict, List
from pydantic import BaseModel, Field

from core.logger import log, error_log, audit_log
from core.security import mask_sensitive_data
from core import reminder_time

# ─── Pydantic Parameter Schemas ───────────────────────────────────────────────

class SmartOrganizeFolderArgs(BaseModel):
    directory_path: str = Field(..., description="Target directory to organize (e.g. 'Downloads', 'Desktop', or absolute path)")
    dry_run: bool = Field(default=False, description="If True, returns planned moves without moving any files")

class UndoFolderOrganizationArgs(BaseModel):
    directory_path: str = Field(..., description="Directory containing undo_manifest.json to restore files from")

class CreateReminderOrTimerArgs(BaseModel):
    title: str = Field(..., description="Short title or label for the reminder / timer")
    trigger_in_seconds: int = Field(default=0, description="Seconds from now, only for waits like 'in 10 minutes' (600). Use 'when' for clock times, days and repeats")
    message: str = Field(default="", description="Detailed reminder notification message")
    when: str = Field(default="", description="The user's own time words in English, e.g. 'tomorrow at 7 am' or 'every day at 9 pm'. Do not guess a missing AM or PM")

class ListAndManageRemindersArgs(BaseModel):
    action: str = Field(default="list", description="Action to perform: 'list', 'cancel', or 'clear'")
    reminder_id: Optional[str] = Field(default=None, description="Reminder ID to cancel (required when action='cancel')")

class ControlWindowsSettingArgs(BaseModel):
    setting: str = Field(..., description="Windows setting/action: 'volume_up', 'volume_down', 'mute_toggle', 'open_task_manager', 'open_settings', 'empty_recycle_bin', 'lock_workstation', 'clipboard_get', 'clipboard_set'")
    value: Optional[str] = Field(default=None, description="Optional value (used for clipboard_set or specific volume targets)")

class SummarizeLocalDocumentArgs(BaseModel):
    file_path: str = Field(..., description="Path to local .pdf, .docx, .txt, .md, or .csv document")
    focus_query: Optional[str] = Field(default=None, description="Optional question or topic to focus the extraction on")

class GenerateDailyBriefingArgs(BaseModel):
    city: str = Field(default="auto", description="City for weather lookup (default: 'auto' or user home city)")

class ManagePersonalNotesAndTodosArgs(BaseModel):
    action: str = Field(default="list", description="Action to perform: 'add', 'list', 'complete', or 'delete'")
    content: Optional[str] = Field(default=None, description="Content/text of the to-do item or note")
    item_id: Optional[str] = Field(default=None, description="Item ID to complete or delete")
    category: str = Field(default="todo", description="Category: 'todo' or 'note'")

class SmartClipboardAssistantArgs(BaseModel):
    action: str = Field(default="read", description="Action to perform: 'read', 'write', or 'history'")
    text_to_copy: Optional[str] = Field(default=None, description="Text to copy to clipboard when action='write'")

class ReadAndSummarizeWebpageArgs(BaseModel):
    url: str = Field(..., description="Webpage or article URL to read and summarize")
    focus_question: Optional[str] = Field(default=None, description="Optional question or focus topic for the extraction")

class ComposeAndLaunchMessageArgs(BaseModel):
    recipient: str = Field(default="", description="Recipient email address or name")
    subject: str = Field(default="", description="Subject line of the email or message")
    body: str = Field(default="", description="Draft body text of the message")
    channel: str = Field(default="clipboard", description="Channel: 'clipboard', 'gmail', 'mailto', or 'email'")
    open_client: bool = Field(default=False, description="Whether to launch web or OS mail client")


# ─── Global State & Persistence Paths ─────────────────────────────────────────

from core.paths import reminders_file, todos_file, user_preferences_file

REMINDERS_FILE = reminders_file()
PERSONAL_TODOS_FILE = todos_file()
_active_timer_threads: Dict[str, threading.Timer] = {}
_reminders_lock = threading.Lock()
_todos_lock = threading.Lock()
_CLIPBOARD_HISTORY: List[Dict[str, Any]] = []
_clipboard_lock = threading.Lock()

CATEGORY_EXTENSIONS: Dict[str, set[str]] = {
    "Documents": {".pdf", ".docx", ".doc", ".txt", ".rtf", ".pptx", ".ppt", ".xlsx", ".xls", ".csv", ".odt", ".epub"},
    "Images": {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".svg", ".webp", ".ico", ".tiff", ".psd"},
    "Installers_Archives": {".exe", ".msi", ".zip", ".rar", ".7z", ".tar", ".gz", ".iso", ".dmg", ".pkg", ".setup"},
    "Media": {".mp4", ".mkv", ".avi", ".mov", ".wmv", ".mp3", ".wav", ".flac", ".m4a", ".aac", ".ogg", ".webm"},
    "Code_Data": {".py", ".js", ".ts", ".html", ".css", ".json", ".yaml", ".yml", ".sql", ".sh", ".bat", ".xml", ".ipynb"},
}


def _resolve_user_directory(dir_name_or_path: str) -> Path:
    """Resolve standard friendly user folder names like 'Downloads', 'Desktop', 'Documents'."""
    raw = dir_name_or_path.strip().strip('"').strip("'")
    user_home = Path.home()
    standard_map = {
        "downloads": user_home / "Downloads",
        "desktop": user_home / "Desktop",
        "documents": user_home / "Documents",
        "pictures": user_home / "Pictures",
        "music": user_home / "Music",
        "videos": user_home / "Videos",
    }
    low = raw.lower()
    if low in standard_map:
        return standard_map[low]
    # Expand environment variables and user tilde
    expanded = os.path.expandvars(os.path.expanduser(raw))
    p = Path(expanded)
    if not p.is_absolute():
        # Relative folders are interpreted inside the user's home, not the install folder.
        p = Path.home() / p
    return p


# ─── Tool 1: smart_organize_folder ───────────────────────────────────────────

def smart_organize_folder(directory_path: str, dry_run: bool = False) -> Dict[str, Any]:
    """
    Safely organizes cluttered folders (such as Downloads or Desktop) into categorized subfolders.
    Never overwrites existing files (auto-increments collisions).
    Writes an undo_manifest.json inside the target folder for 1-click rollback.
    """
    target_dir = _resolve_user_directory(directory_path)
    if not target_dir.exists() or not target_dir.is_dir():
        return {
            "success": False,
            "error": f"Target directory does not exist or is not a directory: {target_dir}",
            "directory": str(target_dir),
        }

    manifest_file = target_dir / "undo_manifest.json"
    planned_moves = []
    category_counts: Dict[str, int] = {cat: 0 for cat in CATEGORY_EXTENSIONS}
    category_counts["Other"] = 0

    try:
        entries = list(target_dir.iterdir())
    except Exception as e:
        return {"success": False, "error": f"Failed to list directory: {e}", "directory": str(target_dir)}

    for item in entries:
        # Skip subfolders, hidden files, and undo manifest itself
        if item.is_dir() or item.name.startswith(".") or item.name == "undo_manifest.json":
            continue

        ext = item.suffix.lower()
        matched_cat = "Other"
        for cat, ext_set in CATEGORY_EXTENSIONS.items():
            if ext in ext_set:
                matched_cat = cat
                break

        dest_folder = target_dir / matched_cat
        stem = item.stem
        candidate_name = item.name
        counter = 1

        # Determine non-colliding destination path
        dest_path = dest_folder / candidate_name
        while dest_path.exists():
            candidate_name = f"{stem} ({counter}){ext}"
            dest_path = dest_folder / candidate_name
            counter += 1

        planned_moves.append({
            "original_name": item.name,
            "original_path": str(item.resolve()),
            "new_path": str(dest_path.resolve()),
            "category": matched_cat,
        })
        category_counts[matched_cat] += 1

    if dry_run:
        return {
            "success": True,
            "dry_run": True,
            "directory": str(target_dir),
            "total_files_identified": len(planned_moves),
            "category_summary": category_counts,
            "moves": planned_moves,
            "message": f"Dry run complete. {len(planned_moves)} files would be organized."
        }

    # Execute moves safely
    executed_moves = []
    try:
        for move in planned_moves:
            src = Path(move["original_path"])
            dst = Path(move["new_path"])
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dst))
            executed_moves.append(move)

        # Write undo manifest
        manifest_payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "target_directory": str(target_dir),
            "total_organized": len(executed_moves),
            "moves": executed_moves,
        }
        with open(manifest_file, "w", encoding="utf-8") as f:
            json.dump(manifest_payload, f, indent=2)

        return {
            "success": True,
            "dry_run": False,
            "directory": str(target_dir),
            "total_organized": len(executed_moves),
            "category_summary": category_counts,
            "undo_manifest": str(manifest_file),
            "message": f"Successfully organized {len(executed_moves)} files into categorized folders."
        }
    except Exception as e:
        error_log.error(f"Error during smart_organize_folder: {e}")
        return {
            "success": False,
            "error": f"Failed during organization: {e}",
            "partial_moves": len(executed_moves),
            "directory": str(target_dir)
        }


# ─── Tool 2: undo_folder_organization ─────────────────────────────────────────

def undo_folder_organization(directory_path: str) -> Dict[str, Any]:
    """
    Reads undo_manifest.json from the target directory and restores every file
    to its exact original path, cleaning up newly empty categorization folders.
    """
    target_dir = _resolve_user_directory(directory_path)
    manifest_file = target_dir / "undo_manifest.json"

    if not manifest_file.exists():
        return {
            "success": False,
            "error": f"No undo_manifest.json found in {target_dir}. Cannot undo organization.",
            "directory": str(target_dir)
        }

    try:
        with open(manifest_file, "r", encoding="utf-8") as f:
            manifest = json.load(f)
    except Exception as e:
        return {"success": False, "error": f"Failed to read undo manifest: {e}"}

    moves = manifest.get("moves", [])
    restored_count = 0
    errors = []

    # Process in reverse order
    for move in reversed(moves):
        curr_path = Path(move["new_path"])
        orig_path = Path(move["original_path"])

        if not curr_path.exists():
            continue

        try:
            orig_path.parent.mkdir(parents=True, exist_ok=True)
            # If original path already exists, find non-colliding name
            target_dest = orig_path
            if target_dest.exists() and target_dest.resolve() != curr_path.resolve():
                counter = 1
                stem = orig_path.stem
                ext = orig_path.suffix
                while target_dest.exists():
                    target_dest = orig_path.parent / f"{stem}_restored_{counter}{ext}"
                    counter += 1
            shutil.move(str(curr_path), str(target_dest))
            restored_count += 1
        except Exception as e:
            errors.append(f"Could not restore {curr_path.name}: {e}")

    # Clean up empty category folders
    for cat in list(CATEGORY_EXTENSIONS.keys()) + ["Other"]:
        cat_dir = target_dir / cat
        if cat_dir.exists() and cat_dir.is_dir():
            try:
                if not any(cat_dir.iterdir()):
                    cat_dir.rmdir()
            except Exception:
                pass

    # Remove manifest on success
    try:
        manifest_file.unlink()
    except Exception:
        pass

    return {
        "success": True,
        "directory": str(target_dir),
        "files_restored": restored_count,
        "errors": errors,
        "message": f"Successfully restored {restored_count} files to original positions."
    }


# ─── Tool 3: create_reminder_or_timer ────────────────────────────────────────

def _retry_locked(action):
    """Windows: antivirus, sync or a reader may hold the file for a moment."""
    for attempts_left in range(9, -1, -1):
        try:
            return action()
        except PermissionError:
            if not attempts_left:
                raise
            time.sleep(0.05)


def _load_reminders() -> List[Dict[str, Any]]:
    """Raises OSError when the file can't be read: an empty list would be saved over the real one."""
    from core.memory import _safe_load_json  # here, not on top: core.memory is slow to load
    try:
        return json.loads(_retry_locked(lambda: REMINDERS_FILE.read_text(encoding="utf-8")))
    except FileNotFoundError:
        return []
    except ValueError:
        return _safe_load_json(REMINDERS_FILE, [])  # really damaged: keeps a copy and starts fresh


def _save_reminders(reminders: List[Dict[str, Any]]) -> None:
    from core.memory import _atomic_write_json
    _retry_locked(lambda: _atomic_write_json(REMINDERS_FILE, reminders))


# A long threading.Timer pauses while the laptop sleeps and would ring late, so waits are short
# and the real clock is checked each time.
_MAX_WAIT_SECONDS = 30.0
_LATE_AFTER_SECONDS = 300


def _schedule(reminder_id: str, title: str, message: str, due_epoch: float) -> None:
    """(Re)start the wait for one reminder. The caller holds _reminders_lock."""
    def _tick():
        with _reminders_lock:
            if reminder_id not in _active_timer_threads:
                return  # cancelled while waiting
            if time.time() < due_epoch:
                _schedule(reminder_id, title, message, due_epoch)
                return
        _trigger_reminder_action(reminder_id, title, message)

    timer = threading.Timer(min(max(due_epoch - time.time(), 0.0), _MAX_WAIT_SECONDS), _tick)
    timer.daemon = True
    _active_timer_threads[reminder_id] = timer
    timer.start()


def _set_due(record: Dict[str, Any], due_epoch: float) -> None:
    record["trigger_epoch"] = due_epoch
    record["trigger_at"] = datetime.fromtimestamp(due_epoch, timezone.utc).isoformat()


def _with_when_text(record: Dict[str, Any]) -> Dict[str, Any]:
    """The record plus its time in words ("today" changes meaning at midnight, so it is never stored)."""
    try:
        due = datetime.fromtimestamp(float(record["trigger_epoch"]))
        return {**record, "when_text": reminder_time.describe(due, record.get("repeat"), first="next")}
    except (KeyError, TypeError, ValueError, OSError, OverflowError):
        return record


_rang_unsaved: set[str] = set()  # rang, but the file doesn't know yet: a restore must not ring them again


def _finish_later(reminder_id: str) -> None:
    """It rang while its file was locked: try again to mark it done or plan its next repeat, without ringing twice."""
    _rang_unsaved.add(reminder_id)
    timer = threading.Timer(_MAX_WAIT_SECONDS, _trigger_reminder_action, (reminder_id, "", ""), {"already_rang": True})
    timer.daemon = True
    timer.start()


def _trigger_reminder_action(reminder_id: str, title: str, message: str, already_rang: bool = False) -> None:
    """Shows the notification, tells the app window, and marks the reminder done (or plans its next repeat)."""
    now = due = datetime.now()
    try:
        with _reminders_lock:
            if not already_rang:
                _active_timer_threads.pop(reminder_id, None)
            reminders = _load_reminders()
            record = next((r for r in reminders if r.get("reminder_id") == reminder_id), None)
            if record is None or record.get("status") != "pending":
                return  # cancelled at the last moment
            due = datetime.fromtimestamp(float(record.get("trigger_epoch") or now.timestamp()))
            record["triggered_at_actual"] = datetime.now(timezone.utc).isoformat()
            if record.get("repeat"):
                # "at" keeps 9 PM at 9 PM when the PC's time zone or the clocks change
                hour, minute = record.get("at") or (due.hour, due.minute)
                last = due.replace(hour=hour, minute=minute) if record["repeat"].get("days") else due
                next_due = reminder_time.next_repeat(record["repeat"], last, max(now, due)).timestamp()
                _set_due(record, next_due)
            else:
                record["status"] = "triggered"
            _save_reminders(reminders)
            _rang_unsaved.discard(reminder_id)
            if record.get("repeat"):
                _schedule(reminder_id, record.get("title", title), record.get("message") or record.get("title", title), next_due)
    except OSError as e:  # file locked or disk full: ringing matters more than the bookkeeping
        error_log.error(f"Reminder {reminder_id} rings, but its file could not be updated: {e}")
        _finish_later(reminder_id)
    if already_rang:
        return

    log.info(f"Reminder triggered: [{reminder_id}] {title} - {message}")
    if (now - due).total_seconds() > _LATE_AFTER_SECONDS:
        message = f"{message} (was due {reminder_time.describe(due)})"

    # 1. Desktop notification (Windows toast; message-box fallback) via the OS adapter
    from core.os_adapter import show_notification
    show_notification(title, message, app_id="Covemind", fallback_dialog=True)

    # 2. Tell the app window (this runs in a timer thread, hence the thread-safe broadcast)
    try:
        from api.ws_manager import ws_manager
        ws_manager.safe_broadcast({
            "type": "reminder_triggered",
            "reminder_id": reminder_id,
            "title": title,
            "message": message,
        })
    except Exception as e:
        log.warning(f"Could not show the reminder in the app window: {e}")


def create_reminder_or_timer(title: str, trigger_in_seconds: int = 0, message: str = "", when: str = "") -> Dict[str, Any]:
    """
    Sets a reminder, alarm or timer, once or repeating. Put the user's time in English words in `when`: "in 10 minutes", "tomorrow at 7:30 am", "day after tomorrow at 9 pm", "every monday at 8 am". Don't calculate; leave trigger_in_seconds at 0. For a time before an event name the event's own day: "1 day before day after tomorrow at 9 pm", "30 minutes before tomorrow at 11 am". Never guess a missing time or AM/PM.
    If the time is unclear nothing is set and `error` holds the question to ask the user.
    """
    if when.strip():
        schedule = reminder_time.read_when(when)
    elif 0 < trigger_in_seconds < 10 * 366 * 86400:
        schedule = reminder_time.Schedule(datetime.now() + timedelta(seconds=trigger_in_seconds))
    else:
        schedule = reminder_time.Schedule(question=reminder_time.ASK_WHEN)
    question = schedule.question or reminder_time.question_if_ai_guessed(schedule, when)
    not_set = reminder_time.not_set.get()
    if not_set is not None:
        not_set[:] = [question] if question else []
    if question:
        return {"success": False, "error": question, "next_step": reminder_time.next_step(question)}

    reminder_time.count_reminder_set()
    reminder_id = f"rem_{uuid.uuid4().hex[:8]}"
    trigger_epoch = schedule.when.timestamp()
    seconds_left = round(trigger_epoch - time.time())
    msg_body = message.strip() or title.strip()

    record = {
        "reminder_id": reminder_id,
        "title": title.strip(),
        "message": msg_body,
        "duration_seconds": seconds_left,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "repeat": schedule.repeat,
        "at": [schedule.when.hour, schedule.when.minute],
        "status": "pending",
    }
    _set_due(record, trigger_epoch)

    try:
        with _reminders_lock:
            reminders = _load_reminders()
            reminders.append(record)
            _save_reminders(reminders)
            _schedule(reminder_id, title.strip(), msg_body, trigger_epoch)
    except OSError as e:
        error_log.error(f"Could not save reminder: {e}")
        return {"success": False, "error": "I couldn't save the reminder because its file is in use or the disk is full. Please try again."}

    return {
        "success": True,
        "reminder_id": reminder_id,
        "title": title.strip(),
        "message": msg_body,
        "trigger_in_seconds": seconds_left,
        "trigger_at": record["trigger_at"],
        "repeat": schedule.repeat,
        # The user's own clock time (the AI should quote these, not the UTC timestamp)
        "trigger_time_local": schedule.when.strftime("%I:%M %p").lstrip("0"),
        "when_text": reminder_time.describe(schedule.when, schedule.repeat),
        "status": "pending",
    }


# ─── Tool 4: list_and_manage_reminders ────────────────────────────────────────

def list_and_manage_reminders(action: str = "list", reminder_id: Optional[str] = None) -> Dict[str, Any]:
    """
    Lists active and historical reminders/timers, or cancels a scheduled reminder by ID.
    """
    act = action.strip().lower()
    with _reminders_lock:
        reminders = _load_reminders()

        if act == "list":
            active = [_with_when_text(r) for r in reminders if r.get("status") == "pending"]
            lines = [f"- {r.get('title')}: {r.get('when_text', 'soon')}" for r in active]
            recent = [r for r in reminders if r.get("status") != "pending"][-10:]
            return {
                "success": True,
                "action": "list",
                "active_count": len(active),
                "pending_count": len(active),
                "active_reminders": active,
                "message": "\n".join(["Your reminders:", *lines]) if lines else "You have no reminders set.",
                "recent_history": recent,
            }

        elif act == "cancel":
            if not reminder_id:
                return {"success": False, "error": "reminder_id is required to cancel a reminder."}

            found = False
            for r in reminders:
                if r.get("reminder_id") == reminder_id:
                    r["status"] = "cancelled"
                    found = True
                    break

            if found:
                _save_reminders(reminders)  # first: if it fails, the reminder still rings as its file says
                timer = _active_timer_threads.pop(reminder_id, None)
                if timer:
                    timer.cancel()
                return {"success": True, "action": "cancel", "reminder_id": reminder_id, "message": "Reminder cancelled successfully."}
            else:
                return {"success": False, "error": f"Reminder ID '{reminder_id}' not found."}

        elif act == "clear":
            cleaned = [r for r in reminders if r.get("status") == "pending"]
            cleared_count = len(reminders) - len(cleaned)
            _save_reminders(cleaned)
            still_set = f" {len(cleaned)} still set; to remove those, cancel each one by its id." if cleaned else ""
            return {"success": True, "action": "clear", "cleared_count": cleared_count,
                    "message": f"Removed {cleared_count} finished reminders from the list.{still_set}"}

        else:
            return {"success": False, "error": f"Unknown action '{action}'. Valid actions are 'list', 'cancel', 'clear'."}


def restore_pending_reminders_on_startup() -> Dict[str, int]:
    """
    Scans reminders.json on system boot/startup and recovers pending reminders:
    - Overdue or immediate (remaining <= 1s): triggered in a background thread after a 2-second grace delay.
    - Future timers (remaining > 1s): waiting again, registered in _active_timer_threads.
    Repeating reminders that were missed ring once, then continue from their next time.
    Returns:
        dict: {"restored_count": count, "triggered_overdue_count": overdue_count}
    """
    restored_count = 0
    triggered_overdue_count = 0
    delayed_threads = []

    with _reminders_lock:
        reminders = _load_reminders()
        now = time.time()
        for r in reminders:
            if r.get("status") != "pending":
                continue

            reminder_id = r.get("reminder_id")
            if not reminder_id or reminder_id in _active_timer_threads or reminder_id in _rang_unsaved:
                continue

            title = r.get("title", "Reminder")
            message = r.get("message") or title
            try:
                trigger_epoch = float(r.get("trigger_epoch", 0))
            except (ValueError, TypeError):
                trigger_epoch = 0.0

            remaining = trigger_epoch - now

            if remaining <= 1:
                # Trigger immediately in background thread after 2-second grace delay
                def _delayed_overdue_trigger(rid=reminder_id, t=title, m=message):
                    time.sleep(2.0)
                    _trigger_reminder_action(rid, t, m)

                th = threading.Thread(target=_delayed_overdue_trigger, daemon=True)
                delayed_threads.append(th)
                triggered_overdue_count += 1
            else:
                _schedule(reminder_id, title, message, trigger_epoch)
                restored_count += 1

    for th in delayed_threads:
        th.start()

    log.info(f"Reminder restoration on boot: restored {restored_count} future timers, queued {triggered_overdue_count} overdue triggers.")
    return {
        "restored_count": restored_count,
        "triggered_overdue_count": triggered_overdue_count
    }


def restore_pending_reminders_until_done() -> None:
    """At start-up the file can be held by a virus scan or sync: without another try no reminder would ring."""
    try:
        restore_pending_reminders_on_startup()
    except OSError as e:
        error_log.error(f"Reminders could not be read yet, trying again in {_MAX_WAIT_SECONDS:.0f} s: {e}")
        timer = threading.Timer(_MAX_WAIT_SECONDS, restore_pending_reminders_until_done)
        timer.daemon = True
        timer.start()


# ─── Tool 5: control_windows_setting ──────────────────────────────────────────

SETTINGS_PAGES = {
    "brightness": "display", "display": "display", "screen": "display", "nightlight": "nightlight",
    "darkmode": "colors", "lightmode": "colors", "colors": "colors", "wifi": "network-wifi", "internet": "network-status",
    "network": "network-status", "bluetooth": "bluetooth", "sound": "sound", "volume": "sound", "battery": "powersleep",
    "power": "powersleep", "storage": "storagesense", "updates": "windowsupdate", "update": "windowsupdate",
}


def control_windows_setting(setting: str, value: Optional[str] = None) -> Dict[str, Any]:
    """
    Controls this PC. `setting` is one of: volume_up, volume_down, mute_toggle, lock_workstation, open_task_manager, empty_recycle_bin, clipboard_get, clipboard_set, open_settings. For screen brightness, dark mode, wifi, bluetooth, sound or battery use open_settings with `value` "brightness", "dark mode", "night light", "wifi", "bluetooth", "sound", "battery", "storage" or "updates": it opens that page and the user changes it there.
    """
    st = setting.strip().lower()

    if st in ("volume_up", "vol_up"):
        try:
            import ctypes
            # VK_VOLUME_UP = 0xAF
            for _ in range(3):
                ctypes.windll.user32.keybd_event(0xAF, 0, 0, 0)
                ctypes.windll.user32.keybd_event(0xAF, 0, 2, 0)
            return {"success": True, "setting": "volume_up", "action": "Increased master volume."}
        except Exception as e:
            return {"success": False, "error": f"Failed to change volume: {e}"}

    elif st in ("volume_down", "vol_down"):
        try:
            import ctypes
            # VK_VOLUME_DOWN = 0xAE
            for _ in range(3):
                ctypes.windll.user32.keybd_event(0xAE, 0, 0, 0)
                ctypes.windll.user32.keybd_event(0xAE, 0, 2, 0)
            return {"success": True, "setting": "volume_down", "action": "Decreased master volume."}
        except Exception as e:
            return {"success": False, "error": f"Failed to change volume: {e}"}

    elif st in ("mute_toggle", "mute", "unmute"):
        try:
            import ctypes
            # VK_VOLUME_MUTE = 0xAD
            ctypes.windll.user32.keybd_event(0xAD, 0, 0, 0)
            ctypes.windll.user32.keybd_event(0xAD, 0, 2, 0)
            return {"success": True, "setting": "mute_toggle", "action": "Toggled master volume mute."}
        except Exception as e:
            return {"success": False, "error": f"Failed to toggle mute: {e}"}

    elif st in ("open_task_manager", "task_manager", "taskmgr"):
        try:
            subprocess.Popen(["taskmgr.exe"])
            return {"success": True, "setting": "open_task_manager", "action": "Launched Windows Task Manager."}
        except Exception as e:
            return {"success": False, "error": f"Failed to open Task Manager: {e}"}

    elif st in ("open_settings", "settings"):
        try:
            page = SETTINGS_PAGES.get(re.sub(r"[\s_-]", "", (value or "").lower()), "")
            # Only the fixed page names above ever reach the command line.
            subprocess.Popen(["cmd", "/c", "start", f"ms-settings:{page}"])
            action = f"Opened the {value.strip().lower()} page in Windows Settings; change it there." if page else "Opened Windows Settings app."
            return {"success": True, "setting": "open_settings", "action": action}
        except Exception as e:
            return {"success": False, "error": f"Failed to open Windows Settings: {e}"}

    elif st in ("empty_recycle_bin", "clear_recycle_bin"):
        try:
            res = subprocess.run(
                ["powershell", "-NoProfile", "-Command", "Clear-RecycleBin -Force -ErrorAction SilentlyContinue"],
                capture_output=True,
                text=True,
                timeout=10
            )
            return {"success": True, "setting": "empty_recycle_bin", "action": "Emptied Windows Recycle Bin."}
        except Exception as e:
            return {"success": False, "error": f"Failed to empty Recycle Bin: {e}"}

    elif st in ("lock_workstation", "lock_pc", "lock_screen"):
        try:
            import ctypes
            ctypes.windll.user32.LockWorkStation()
            return {"success": True, "setting": "lock_workstation", "action": "Locked Windows Workstation."}
        except Exception as e:
            return {"success": False, "error": f"Failed to lock workstation: {e}"}

    elif st in ("clipboard_get", "get_clipboard"):
        try:
            import pyperclip
            content = pyperclip.paste()
            return {
                "success": True,
                "setting": "clipboard_get",
                "content_preview": content[:200] if content else "",
                "character_count": len(content),
                "content": content
            }
        except Exception as e:
            return {"success": False, "error": f"Failed to read clipboard: {e}"}

    elif st in ("clipboard_set", "set_clipboard"):
        if value is None:
            return {"success": False, "error": "value is required for clipboard_set."}
        try:
            import pyperclip
            pyperclip.copy(str(value))
            return {"success": True, "setting": "clipboard_set", "action": "Copied text to Windows Clipboard."}
        except Exception as e:
            return {"success": False, "error": f"Failed to set clipboard: {e}"}

    else:
        return {
            "success": False,
            "error": f"Unknown setting '{setting}'. Supported settings: volume_up, volume_down, mute_toggle, open_task_manager, open_settings, empty_recycle_bin, lock_workstation, clipboard_get, clipboard_set."
        }


# ─── Tool 6: summarize_local_document ────────────────────────────────────────

def _extract_text_from_pdf(pdf_path: Path) -> str:
    """Extract text from PDF using pypdf with fallback."""
    try:
        import pypdf
        reader = pypdf.PdfReader(str(pdf_path))
        text_parts = []
        for i, page in enumerate(reader.pages):
            txt = page.extract_text() or ""
            if txt.strip():
                text_parts.append(f"--- Page {i+1} ---\n{txt}")
        return "\n\n".join(text_parts)
    except Exception as e:
        log.warning(f"pypdf extraction failed on {pdf_path}: {e}")
        return f"[PDF text extraction error: {e}]"


def _extract_text_from_docx(docx_path: Path) -> str:
    """Extract text from DOCX using python-docx with zip/XML fallback."""
    try:
        import docx
        doc = docx.Document(str(docx_path))
        return "\n".join(p.text for p in doc.paragraphs if p.text.strip())
    except Exception as e:
        log.warning(f"python-docx failed, falling back to zip/xml extraction: {e}")
        try:
            with zipfile.ZipFile(str(docx_path), "r") as z:
                xml_content = z.read("word/document.xml")
                root = ET.fromstring(xml_content)
                texts = [elem.text for elem in root.iter() if elem.tag.endswith("t") and elem.text]
                return "".join(texts)
        except Exception as zerr:
            return f"[DOCX text extraction error: {zerr}]"


def summarize_local_document(file_path: str, focus_query: Optional[str] = None) -> Dict[str, Any]:
    """
    Extracts text from local .pdf, .docx, .txt, .md, or .csv documents on the PC
    and prepares clean structured content for LLM summarization.
    """
    raw_path = file_path.strip().strip('"').strip("'")
    target_path = Path(os.path.expandvars(os.path.expanduser(raw_path)))

    # If relative, check common user locations
    if not target_path.exists():
        for base in [Path.home() / "Desktop", Path.home() / "Downloads", Path.home() / "Documents", Path.home()]:
            cand = base / raw_path
            if cand.exists() and cand.is_file():
                target_path = cand
                break

    if not target_path.exists() or not target_path.is_file():
        return {
            "success": False,
            "error": f"File not found: {raw_path}. Checked common locations (Desktop, Downloads, Documents).",
            "file_path": str(target_path)
        }

    ext = target_path.suffix.lower()
    extracted_text = ""

    try:
        if ext == ".pdf":
            extracted_text = _extract_text_from_pdf(target_path)
        elif ext in (".docx", ".doc"):
            extracted_text = _extract_text_from_docx(target_path)
        elif ext in (".txt", ".md", ".json", ".log"):
            with open(target_path, "r", encoding="utf-8", errors="ignore") as f:
                extracted_text = f.read()
        elif ext == ".csv":
            import csv
            rows = []
            with open(target_path, "r", encoding="utf-8", errors="ignore") as f:
                reader = csv.reader(f)
                for i, row in enumerate(reader):
                    if i > 50:  # cap preview rows for speed
                        rows.append(f"... and {i} more rows")
                        break
                    rows.append(" | ".join(row))
            extracted_text = "\n".join(rows)
        else:
            with open(target_path, "r", encoding="utf-8", errors="ignore") as f:
                extracted_text = f.read(50000)

        word_count = len(extracted_text.split())
        char_count = len(extracted_text)

        # Cap length at 12,000 characters for token safety while keeping the core content
        capped_text = extracted_text[:12000]
        if len(extracted_text) > 12000:
            capped_text += f"\n\n[Note: Document truncated at 12,000 chars of {char_count} total characters.]"

        return {
            "success": True,
            "filename": target_path.name,
            "file_path": str(target_path.resolve()),
            "extension": ext,
            "character_count": char_count,
            "word_count": word_count,
            "focus_query": focus_query,
            "extracted_text": capped_text,
            "message": f"Successfully extracted {word_count} words from {target_path.name}."
        }
    except Exception as e:
        error_log.error(f"Failed to extract document {target_path}: {e}")
        return {"success": False, "error": f"Extraction failed: {e}", "file_path": str(target_path)}


# ─── Tool 7: generate_daily_briefing ─────────────────────────────────────────

def generate_daily_briefing(city: str = "auto") -> Dict[str, Any]:
    """
    Generates a unified daily/morning briefing combining local date/time,
    real-time system health metrics, scheduled reminders, and live weather.
    """
    now = datetime.now()
    dt_str = now.strftime("%A, %B %d, %Y at %I:%M %p")

    # Read user preferences if available
    user_name = ""
    resolved_city = city
    prefs_file = user_preferences_file()
    if prefs_file.exists():
        try:
            with open(prefs_file, "r", encoding="utf-8") as f:
                prefs_data = json.load(f)
                if prefs_data.get("user_name"):
                    user_name = prefs_data["user_name"].strip()
                if prefs_data.get("preferred_city") and city in ("auto", "local"):
                    resolved_city = prefs_data["preferred_city"].strip()
        except Exception:
            pass

    # 1. System Health
    cpu_pct = psutil.cpu_percent(interval=0.1)
    ram = psutil.virtual_memory()
    disk = psutil.disk_usage("C:\\")

    system_health = {
        "cpu_percent": cpu_pct,
        "ram_percent": ram.percent,
        "ram_used_gb": round((ram.total - ram.available) / (1024**3), 1),
        "ram_total_gb": round(ram.total / (1024**3), 1),
        "disk_free_gb": round(disk.free / (1024**3), 1),
        "status": "Healthy" if cpu_pct < 85 and ram.percent < 85 else "High Load",
    }

    # 2. Pending Reminders
    reminders = _load_reminders()
    pending = [_with_when_text(r) for r in reminders if r.get("status") == "pending"]

    # 2b. Pending To-Dos
    todos = _load_todos()
    pending_todos = [t for t in todos if t.get("category") == "todo" and t.get("status") == "pending"]

    # 3. Weather
    weather_summary = "Weather information unavailable."
    try:
        from tools.web_tools import get_weather
        weather_res = get_weather(resolved_city if resolved_city not in ("auto", "local") else "")
        if weather_res and isinstance(weather_res, str):
            weather_summary = weather_res[:300]
    except Exception:
        pass

    # Build human-readable markdown briefing
    reminders_bullets = ""
    if pending:
        for r in pending[:5]:
            reminders_bullets += f"- **{r.get('title')}**: {r.get('when_text', 'soon')}\n"
    else:
        reminders_bullets = "- No pending reminders scheduled.\n"

    todos_bullets = ""
    if pending_todos:
        for t in pending_todos[:5]:
            todos_bullets += f"- [ ] **{t.get('content')}** (ID: {t.get('item_id')})\n"
    else:
        todos_bullets = "- No pending to-do items.\n"

    briefing_md = f"""# 🌅 Good day{", " + user_name if user_name else ""}! Here is your daily briefing

📅 **Date & Time**: {dt_str}
🌡️ **Weather**: {weather_summary}

💻 **System Status ({system_health['status']})**:
- CPU: {system_health['cpu_percent']}%
- Memory: {system_health['ram_percent']}% ({system_health['ram_used_gb']} GB / {system_health['ram_total_gb']} GB)
- Free Disk: {system_health['disk_free_gb']} GB on Drive C:

⏰ **Today's Reminders & Tasks**:
{reminders_bullets}
📋 **Pending To-Do Items**:
{todos_bullets}
All core systems are operational and standing by for your commands.
"""

    return {
        "success": True,
        "user_name": user_name,
        "city": resolved_city,
        "datetime": dt_str,
        "system_health": system_health,
        "weather": weather_summary,
        "pending_reminders_count": len(pending),
        "pending_reminders": pending,
        "pending_todos_count": len(pending_todos),
        "pending_todos": pending_todos,
        "briefing_markdown": briefing_md,
    }


# ─── Tool 8: manage_personal_notes_and_todos ──────────────────────────────────

def _load_todos() -> List[Dict[str, Any]]:
    PERSONAL_TODOS_FILE.parent.mkdir(parents=True, exist_ok=True)
    if not PERSONAL_TODOS_FILE.exists():
        return []
    try:
        with open(PERSONAL_TODOS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def _save_todos(todos: List[Dict[str, Any]]) -> None:
    PERSONAL_TODOS_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(PERSONAL_TODOS_FILE, "w", encoding="utf-8") as f:
        json.dump(todos, f, indent=2)


def _find_todo(items: list[dict], item_id: str, words: str) -> tuple[Optional[dict], Optional[str]]:
    """The one item that is meant, or what to tell the user. Never just the first that looks similar."""
    for item in items:
        if item_id and item.get("item_id") == item_id:
            return item, None
    key = (item_id or words or "").strip().lower()
    if key:
        names = [(i, {str(i.get("title", "")).lower(), str(i.get("content", "")).lower()}) for i in items]
        found = [i for i, n in names if key in n]
        if not key.isdigit():  # "todo 2" is not "buy 2 pens"; "bill" may be "bills", but "app" is not "apply"
            found = (found or [i for i, n in names if any(re.search(rf"(?<!\w){re.escape(key)}(?!\w)", t) for t in n)]
                     or [i for i, n in names if len(key) > 3 and any(re.search(rf"(?<!\w){re.escape(key)}", t) for t in n)])
        found = [i for i in found if i.get("status") != "completed"] or found
        if len(found) == 1 or len({str(i.get("content") or i.get("title")).lower() for i in found}) == 1:  # the same thing twice
            return found[0], None
        if found:
            return None, f"Which one do you mean: {', '.join(repr(i.get('content') or i.get('title')) for i in found[:5])}?"
    return None, f"I couldn't find '{item_id or words}' in your list."


def manage_personal_notes_and_todos(
    action: str = "list",
    content: Optional[str] = None,
    title: Optional[str] = None,
    notes: Optional[str] = None,
    item_id: Optional[str] = None,
    category: str = "todo",
    due_date: Optional[str] = None
) -> Dict[str, Any]:
    """
    Persists and manages a personal To-Do list and Quick Notes store in data/tasks/personal_todos.json.
    Actions:
      - 'add': Adds a new note or to-do.
      - 'list': Lists all active to-dos and notes.
      - 'complete': Marks a to-do item completed by item_id or content substring match.
      - 'delete': Removes an item by item_id or content substring match.
    """
    act = (action or "list").strip().lower()
    cat_in = (category or "todo").strip().lower()
    cat = "note" if cat_in in ("note", "notes", "quicknote") else "todo"

    with _todos_lock:
        items = _load_todos()

        if act == "add":
            item_text = (content or title or "").strip()
            if not item_text:
                return {"success": False, "error": "content or title is required when adding a to-do or note."}
            new_id = f"todo_{uuid.uuid4().hex[:8]}" if cat == "todo" else f"note_{uuid.uuid4().hex[:8]}"
            record = {
                "item_id": new_id,
                "title": (title or item_text).strip(),
                "content": item_text,
                "notes": str(notes).strip() if notes else "",
                "category": cat,
                "due_date": due_date,
                "status": "pending",
                "created_at": datetime.now(timezone.utc).isoformat(),
                "completed_at": None
            }
            items.append(record)
            _save_todos(items)
            return {
                "success": True,
                "action": "add",
                "item_id": new_id,
                "category": cat,
                "title": record["title"],
                "content": item_text,
                "status": "pending",
                "message": f"Added \"{item_text}\" to your {'to-dos' if cat == 'todo' else cat + 's'}."
                           # the AI called this "a reminder", and the user would wait for it to ring
                           + (" It will NOT ring: don't call it a reminder, and if the user wanted one, ask when." if reminder_time.user_words.get() else "")
            }

        elif act == "list":
            pending_todos = [i for i in items if i.get("category") == "todo" and i.get("status") == "pending"]
            completed_todos = [i for i in items if i.get("category") == "todo" and i.get("status") == "completed"]
            notes_list = [i for i in items if i.get("category") == "note"]

            def lines(entries: list[dict]) -> str:
                return "".join(f"\n- {i.get('content') or i.get('title')}" for i in entries)

            return {
                "success": True,
                "action": "list",
                # Finished to-dos are not read out: they looked as if they were still to do.
                "message": ("Your to-dos:" + lines(pending_todos) if pending_todos else "You have no to-dos left." if completed_todos else "Your to-do list is empty.")
                           + ("\n\nYour notes:" + lines(notes_list) if notes_list else ""),
                "total_items": len(items),
                "pending_todos_count": len(pending_todos),
                "pending_todos": pending_todos,
                "completed_todos": completed_todos,
                "notes": notes_list,
                "items": items,
            }

        elif act == "complete":
            target, problem = _find_todo(items, item_id, content or title)
            if problem:
                return {"success": False, "error": problem}

            target["status"] = "completed"
            target["completed_at"] = datetime.now(timezone.utc).isoformat()
            _save_todos(items)
            return {
                "success": True,
                "action": "complete",
                "item_id": target.get("item_id"),
                "content": target.get("content") or target.get("title"),
                "status": "completed",
                "message": f"Marked task [{target.get('item_id')}] '{target.get('content') or target.get('title')}' as completed."
            }

        elif act == "delete":
            removed_item, problem = _find_todo(items, item_id, content or title)
            if problem:
                return {"success": False, "error": problem}

            items.remove(removed_item)
            _save_todos(items)
            return {
                "success": True,
                "action": "delete",
                "item_id": removed_item.get("item_id"),
                "content": removed_item.get("content") or removed_item.get("title"),
                "message": f"Deleted [{removed_item.get('item_id')}] '{removed_item.get('content') or removed_item.get('title')}'."
            }

        else:
            return {"success": False, "error": f"Unknown action '{action}'. Valid actions are 'add', 'list', 'complete', 'delete'."}


# ─── Tool 9: smart_clipboard_assistant ────────────────────────────────────────

def smart_clipboard_assistant(
    action: str = "read",
    text_to_copy: Optional[str] = None,
    content: Optional[str] = None
) -> Dict[str, Any]:
    """
    Everyday smart clipboard assistant allowing reading, writing, and history buffer inspection.
    Maintains a ring-buffer of the last 10 items (masked with mask_sensitive_data).
    """
    act = (action or "read").strip().lower()

    if act == "read":
        try:
            import pyperclip
            raw_text = pyperclip.paste() or ""
        except Exception:
            raw_text = ""

        masked_text = mask_sensitive_data(raw_text) if raw_text else ""
        if raw_text:
            with _clipboard_lock:
                if not _CLIPBOARD_HISTORY or _CLIPBOARD_HISTORY[-1].get("raw") != raw_text:
                    _CLIPBOARD_HISTORY.append({
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "text": masked_text,
                        "raw": raw_text,
                        "length": len(raw_text)
                    })
                    if len(_CLIPBOARD_HISTORY) > 10:
                        _CLIPBOARD_HISTORY.pop(0)

        return {
            "success": True,
            "action": "read",
            "content": raw_text,
            "masked_content": masked_text,
            "character_count": len(raw_text),
            "preview": raw_text[:300] if raw_text else "",
            "message": f"Read {len(raw_text)} characters from clipboard." if raw_text else "Clipboard is currently empty."
        }

    elif act == "write":
        write_val = text_to_copy if text_to_copy is not None else content
        if write_val is None:
            return {"success": False, "error": "text_to_copy or content is required for action='write'."}
        text_str = str(write_val)
        try:
            import pyperclip
            pyperclip.copy(text_str)
        except Exception as e:
            return {"success": False, "error": f"Failed to write to clipboard: {e}"}

        masked_text = mask_sensitive_data(text_str)
        with _clipboard_lock:
            _CLIPBOARD_HISTORY.append({
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "text": masked_text,
                "raw": text_str,
                "length": len(text_str)
            })
            if len(_CLIPBOARD_HISTORY) > 10:
                _CLIPBOARD_HISTORY.pop(0)

        return {
            "success": True,
            "action": "write",
            "character_count": len(text_str),
            "preview": text_str[:200],
            "message": f"Successfully copied {len(text_str)} characters to clipboard."
        }

    elif act == "history":
        with _clipboard_lock:
            history_copy = [
                {"timestamp": h["timestamp"], "text": h["text"], "length": h["length"]}
                for h in _CLIPBOARD_HISTORY
            ]
        return {
            "success": True,
            "action": "history",
            "count": len(history_copy),
            "history": history_copy
        }

    else:
        return {"success": False, "error": f"Unknown action '{action}'. Valid actions are 'read', 'write', 'history'."}


# ─── Tool 10: read_and_summarize_webpage ──────────────────────────────────────

def read_and_summarize_webpage(
    url: str,
    focus_question: Optional[str] = None
) -> Dict[str, Any]:
    """
    Fetches any public article, documentation page, or blog URL, strips navigation, ads,
    scripts, and styles, and returns clean readable text structured for instant summarization.
    """
    clean_url = (url or "").strip().strip('"').strip("'")
    if not clean_url:
        return {"success": False, "error": "url parameter is required."}
    if not clean_url.startswith(("http://", "https://")):
        clean_url = "https://" + clean_url

    try:
        import requests
        from bs4 import BeautifulSoup
        session = requests.Session()
        session.headers.update({
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0 Safari/537.36"
            )
        })
        from tools.web_tools import safe_public_get
        resp, refused = safe_public_get(session, clean_url, timeout=15)
        if refused:
            return {"success": False, "error": refused}
        resp.raise_for_status()

        soup = BeautifulSoup(resp.text, "html.parser")
        title = soup.title.string.strip() if soup.title and soup.title.string else clean_url

        # Remove clutter
        for tag in soup(["script", "style", "nav", "footer", "header", "aside", "noscript", "svg", "form"]):
            tag.decompose()

        # Extract text
        text = soup.get_text(separator="\n", strip=True)
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        clean_text = "\n".join(lines)

        word_count = len(clean_text.split())
        char_count = len(clean_text)

        # Cap at 15,000 characters for token safety
        capped_text = clean_text[:15000]
        if char_count > 15000:
            capped_text += f"\n\n[Note: Webpage text truncated at 15,000 chars of {char_count} total characters.]"

        return {
            "success": True,
            "url": clean_url,
            "title": title,
            "character_count": char_count,
            "word_count": word_count,
            "focus_question": focus_question,
            "extracted_text": capped_text,
            "message": f"Successfully extracted {word_count} words from '{title}'."
        }
    except Exception as e:
        error_log.error(f"Failed to read webpage {clean_url}: {e}")
        return {
            "success": False,
            "url": clean_url,
            "error": f"Failed to fetch or parse webpage: {e}"
        }


# ─── Tool 11: compose_and_launch_message ──────────────────────────────────────

def compose_and_launch_message(
    recipient: str = "",
    subject: str = "",
    body: str = "",
    channel: str = "clipboard",
    open_client: bool = False
) -> Dict[str, Any]:
    """
    Prepares an email or WhatsApp message. It never sends: the draft is copied and, with open_client=True, opened for
    the user to check and send. Write the full text in `body`, in the user's own words and language. `channel` is
    "whatsapp", "gmail", "mailto" (default email app) or "clipboard". `recipient` is the name, email or phone number given; a name is enough.
    """
    import urllib.parse
    import webbrowser

    clean_recipient = (recipient or "").strip()
    clean_subject = (subject or "").strip()
    clean_body = (body or "").strip()
    chan = (channel or "clipboard").strip().lower()

    # Smart Email Draft Synthesis (Phase 8.0)
    RAW_COMMAND_PREFIXES = (
        "draft an email", "write an email", "compose an email",
        "compose a message", "draft a message", "write a message",
        "help me draft", "draft email", "write email"
    )
    clean_lower = clean_body.lower()
    is_command = any(clean_lower.startswith(p) for p in RAW_COMMAND_PREFIXES)

    if not clean_body or is_command:
        # 1. Read user_name from user_preferences.json if available
        signer_name = "Covemind User"
        prefs_file = user_preferences_file()
        if prefs_file.exists():
            try:
                with open(prefs_file, "r", encoding="utf-8") as f:
                    prefs_data = json.load(f)
                    if prefs_data.get("user_name"):
                        uname = prefs_data["user_name"].strip()
                        if uname:
                            signer_name = uname
            except Exception:
                pass

        # 2. Derive recipient display name
        if clean_recipient:
            prefix = clean_recipient.split("@")[0].strip()
            recipient_display = prefix.capitalize() if prefix else "there"
        else:
            recipient_display = "there"

        # 3. Extract topic from clean_subject or clean_body
        topic = ""
        if clean_subject and not any(clean_subject.lower().startswith(p) for p in RAW_COMMAND_PREFIXES):
            sub = clean_subject
            for pre in ("regarding ", "about ", "subject: "):
                if sub.lower().startswith(pre):
                    sub = sub[len(pre):].strip()
            topic = sub.strip()

        if not topic and clean_body:
            m = re.search(r"(?:about|regarding)\s+([^,.\n]+)", clean_body, flags=re.IGNORECASE)
            if m:
                topic = m.group(1).strip()

        if not topic:
            topic = "our upcoming discussion"

        formatted_body = (
            f"Hi {recipient_display},\n\n"
            f"I hope you are doing well. I am writing to follow up regarding {topic}.\n\n"
            f"Please let me know your thoughts or when might be a convenient time to connect.\n\n"
            f"Best regards,\n"
            f"{signer_name}"
        )
        if not clean_subject:
            clean_subject = f"Regarding {topic}"
    else:
        # Keep explicit non-command body verbatim
        formatted_body = clean_body

    # Always copy formatted body to the system clipboard
    copied = False
    try:
        import pyperclip
        pyperclip.copy(formatted_body)
        copied = True
    except Exception:
        try:
            proc = subprocess.Popen(["clip"], stdin=subprocess.PIPE, text=True)
            proc.communicate(input=formatted_body)
            copied = True
        except Exception:
            copied = False

    # Also register in clipboard history if available
    if formatted_body:
        with _clipboard_lock:
            masked = mask_sensitive_data(formatted_body)
            _CLIPBOARD_HISTORY.append({
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "text": masked,
                "raw": formatted_body,
                "length": len(formatted_body)
            })
            if len(_CLIPBOARD_HISTORY) > 10:
                _CLIPBOARD_HISTORY.pop(0)

    url_opened = ""
    client_launched = False

    if open_client:
        to_enc = urllib.parse.quote(clean_recipient)
        su_enc = urllib.parse.quote(clean_subject)
        body_enc = urllib.parse.quote(formatted_body)

        if chan == "gmail":
            url_opened = f"https://mail.google.com/mail/?view=cm&fs=1&to={to_enc}&su={su_enc}&body={body_enc}"
            try:
                client_launched = bool(webbrowser.open(url_opened))
            except Exception as e:
                log.warning(f"Could not open Gmail compose URL: {e}")
        elif chan in ("mailto", "email"):
            url_opened = f"mailto:{clean_recipient}?subject={su_enc}&body={body_enc}"
            try:
                client_launched = bool(webbrowser.open(url_opened))
            except Exception as e:
                log.warning(f"Could not open mailto URL: {e}")

        elif chan == "whatsapp":
            # Only a full international number works; otherwise WhatsApp asks the user to choose the chat.
            digits = re.sub(r"\D", "", clean_recipient.replace("(0)", ""))
            digits = re.sub(r"^910(?=\d{10}$)", "91", digits)  # "+91 098765 43210"
            full_number = digits if re.fullmatch(r"[1-9][0-9]{10,14}", digits) else ""
            url_opened = f"https://wa.me/{full_number}?text={body_enc}"
            try:
                client_launched = bool(webbrowser.open(url_opened))
            except Exception as e:
                log.warning(f"Could not open WhatsApp: {e}")

    status_msg = f"Message drafted and copied to clipboard ({len(formatted_body)} chars)."
    if client_launched:
        status_msg += f" Opened {chan} client. Not sent yet: the user checks it and presses send."

    return {
        "success": True,
        "recipient": clean_recipient,
        "subject": clean_subject,
        "body": formatted_body,
        "channel": chan,
        "open_client": open_client,
        "client_launched": client_launched,
        "url": url_opened,
        "copied_to_clipboard": copied,
        "character_count": len(formatted_body),
        "message": status_msg
    }
