"""
Covemind Enhanced File Tools
Provides safe, audited file system operations:
  - read_file        : Read any text file
  - write_file       : Write/append to a file
  - list_directory   : List contents of a directory
  - safe_delete_file : Delete with confirmation gate
  - get_file_info    : Metadata about a file/directory
  - search_in_files  : Grep-like search across files
"""

import os
import json
import shutil
from pathlib import Path
from datetime import datetime
from typing import Optional

from core.logger import audit_log, log
from core.security import guard

# ─── Safety: Restricted Paths ────────────────────────────────────────────────
# Covemind will never access or modify these paths without explicit override.
RESTRICTED_PATHS: list[str] = [
    os.environ.get("WINDIR", "C:/Windows").lower(),
    "c:/windows",
    "c:/program files",
    "c:/program files (x86)",
    "c:/users/default",
    "c:/recovery",
    "c:/boot",
    "c:/system volume information",
    "c:/pagefile.sys",
    "c:/swapfile.sys",
]

def _is_restricted(path: str) -> bool:
    abs_path = Path(path).resolve().as_posix().lower()
    # Protect root drive itself (e.g. 'c:/' or 'c:')
    if abs_path.rstrip('/') in ["c:", "d:", "e:"]:
        return True
    return any(abs_path.startswith(r) for r in RESTRICTED_PATHS)


# ─── Safety: Sensitive Files (secrets / credentials / browser data) ─────────
# The LLM chooses which files to read, and its instructions can come from untrusted web
# pages (prompt injection). These locations hold secrets that must never be read into the
# model context, where they could be exfiltrated through a web tool.
_SENSITIVE_DIR_PARTS = {
    ".ssh", ".gnupg", ".aws", ".azure", ".kube", ".docker", ".git-credentials",
    "credentials", "secrets",
}
_SENSITIVE_PATH_FRAGMENTS = [
    "/appdata/local/google/chrome/user data",
    "/appdata/local/microsoft/edge/user data",
    "/appdata/local/bravesoftware/brave-browser/user data",
    "/appdata/roaming/mozilla/firefox/profiles",
    "/appdata/roaming/microsoft/credentials",
    "/appdata/local/microsoft/credentials",
    "/appdata/roaming/microsoft/protect",
    "/data/security",            # Covemind' own PIN hash, encryption key and JWT secret
]
_SENSITIVE_FILE_NAMES = {
    ".env", ".netrc", ".pgpass", ".npmrc", ".pypirc", ".git-credentials",
    "id_rsa", "id_dsa", "id_ecdsa", "id_ed25519", "known_hosts",
    "credentials.json", "token.json", "secrets.json", "login data", "cookies",
}
_SENSITIVE_SUFFIXES = (".pem", ".key", ".pfx", ".p12", ".kdbx", ".jks", ".keystore")


def _is_sensitive(path: str) -> bool:
    """True if the path points at (or inside) a location that holds secrets."""
    try:
        p = Path(path).resolve()
    except Exception:
        return True
    posix = p.as_posix().lower()
    name = p.name.lower()
    if name in _SENSITIVE_FILE_NAMES or name.startswith(".env.") or name.endswith(_SENSITIVE_SUFFIXES):
        return True
    if any(part.lower() in _SENSITIVE_DIR_PARTS for part in p.parts):
        return True
    # Covemind's own PIN hash, JWT secret and encryption key, wherever the data folder lives
    # (installed builds use %LOCALAPPDATA%\Covemind, developer installs use <repo>/data).
    try:
        from core.paths import data_dir
        security_dir = (data_dir() / "security").resolve()
        if p == security_dir or security_dir in p.parents:
            return True
    except Exception:
        pass
    return any(frag in posix for frag in _SENSITIVE_PATH_FRAGMENTS)


# ─── Tools ───────────────────────────────────────────────────────────────────

def read_file(path: str, max_chars: int = 50_000) -> str:
    """
    Read the contents of a text file and return it as a string.
    Limits output to max_chars characters to avoid overwhelming the context window.

    Args:
        path: Absolute or relative path to the file.
        max_chars: Maximum characters to return (default 50,000).
    """
    try:
        path = os.path.expandvars(os.path.expanduser(path))
        resolved = Path(path).resolve()
        if _is_sensitive(str(resolved)):
            guard.log_file_access("READ", str(resolved), allowed=False)
            return f"Error: Access denied — '{resolved.name}' is a protected secrets/credentials location."
        guard.log_file_access("READ", str(resolved), allowed=True)

        if not resolved.exists():
            return f"Error: File not found — {resolved}"
        if resolved.is_dir():
            return f"Error: '{resolved}' is a directory, not a file. Use list_directory instead."

        text = resolved.read_text(encoding="utf-8", errors="replace")
        if len(text) > max_chars:
            text = text[:max_chars] + f"\n\n[...truncated — file is {len(text):,} chars total]"
        log.info(f"File read: {resolved}")
        return text

    except PermissionError:
        return f"Error: Permission denied reading '{path}'."
    except Exception as e:
        return f"Error reading file: {str(e)}"


def write_file(path: str, content: str, mode: str = "write") -> str:
    """
    Write content to a file.

    Args:
        path:    Path to the file. Parent directories will be created if needed.
        content: The text content to write.
        mode:    'write' (overwrite) or 'append'.
    """
    try:
        path = os.path.expandvars(os.path.expanduser(path))
        resolved = Path(path).resolve()

        if _is_restricted(str(resolved)) or _is_sensitive(str(resolved)):
            guard.log_file_access("WRITE_BLOCKED", str(resolved), allowed=False)
            return f"Error: Writing to '{resolved}' is restricted for security reasons."

        resolved.parent.mkdir(parents=True, exist_ok=True)

        if mode == "append":
            with open(resolved, "a", encoding="utf-8") as f:
                f.write(content)
        else:
            resolved.write_text(content, encoding="utf-8")

        guard.log_file_access("WRITE", str(resolved), allowed=True)
        log.info(f"File written ({mode}): {resolved}")
        return f"Successfully wrote {len(content):,} characters to '{resolved}'."

    except PermissionError:
        return f"Error: Permission denied writing to '{path}'."
    except Exception as e:
        return f"Error writing file: {str(e)}"


def list_directory(path: str = ".") -> str:
    """
    List the contents of a directory, showing files and folders with sizes.

    Args:
        path: Directory path to list (default: current directory).
    """
    try:
        path = os.path.expandvars(os.path.expanduser(path))
        resolved = Path(path).resolve()

        if not resolved.exists():
            return f"Error: Path not found — {resolved}"
        if not resolved.is_dir():
            return f"Error: '{resolved}' is a file, not a directory."

        entries = []
        for item in sorted(resolved.iterdir()):
            if item.is_dir():
                entries.append(f"📁  {item.name}/")
            else:
                size = item.stat().st_size
                size_str = f"{size:,} B" if size < 1024 else f"{size/1024:.1f} KB"
                entries.append(f"📄  {item.name}  ({size_str})")

        if not entries:
            return f"Directory is empty: {resolved}"

        return f"Contents of '{resolved}' ({len(entries)} items):\n" + "\n".join(entries)

    except PermissionError:
        return f"Error: Permission denied accessing '{path}'."
    except Exception as e:
        return f"Error listing directory: {str(e)}"


def _send_to_recycle_bin(path: Path) -> None:
    """Move a file or folder to the Windows Recycle Bin (restorable). Raises on failure."""
    from win32com.shell import shell, shellcon  # pywin32

    flags = shellcon.FOF_ALLOWUNDO | shellcon.FOF_NOCONFIRMATION | shellcon.FOF_SILENT | shellcon.FOF_NOERRORUI
    result, aborted = shell.SHFileOperation((0, shellcon.FO_DELETE, str(path), None, flags, None, None))
    if result != 0 or aborted:
        raise OSError(f"Windows could not move it to the Recycle Bin (code {result}).")


_RECYCLE_LIMIT_BYTES = 1024 ** 3  # stay well under typical Recycle Bin size limits


def _recycle_bin_problem(path: Path) -> Optional[str]:
    """Why Windows would delete this permanently instead of recycling it, or None if it's fine."""
    try:
        import win32file  # pywin32
        root = os.path.splitdrive(str(path))[0] + "\\"
        if win32file.GetDriveType(root) != win32file.DRIVE_FIXED:
            return "it is on a USB, network or other removable drive"
    except Exception:
        pass
    total = 0
    try:
        if path.is_file():
            total = path.stat().st_size
        else:
            for dirpath, _dirs, files in os.walk(path):
                for name in files:
                    total += os.path.getsize(os.path.join(dirpath, name))
                    if total > _RECYCLE_LIMIT_BYTES:
                        break
                if total > _RECYCLE_LIMIT_BYTES:
                    break
    except OSError:
        pass
    if total > _RECYCLE_LIMIT_BYTES:
        return "it is larger than 1 GB"
    return None


def safe_delete_file(path: str) -> str:
    """
    Move a file or folder to the Recycle Bin, so it can be restored. The security guard always
    asks the owner first (this tool is registered with requires_confirmation).

    Args:
        path: Path to the file or folder to delete.
    """
    path = os.path.expandvars(os.path.expanduser(path))
    resolved = Path(path).resolve()

    if _is_restricted(str(resolved)) or _is_sensitive(str(resolved)):
        guard.log_file_access("DELETE_BLOCKED", str(resolved), allowed=False)
        return f"Error: Deleting '{resolved}' is not allowed (it is a protected or private location)."

    if not resolved.exists():
        return f"Error: '{resolved}' does not exist."

    problem = _recycle_bin_problem(resolved)
    if problem:
        return (f"I didn't delete '{resolved}': {problem}, so Windows would delete it permanently "
                "instead of moving it to the Recycle Bin. Delete it yourself in File Explorer if you're sure.")

    try:
        _send_to_recycle_bin(resolved)
        guard.log_file_access("DELETE", str(resolved), allowed=True)
        log.info(f"Moved to Recycle Bin: {resolved}")
        return f"Moved '{resolved}' to the Recycle Bin. You can restore it from there."
    except Exception as e:
        return f"Error deleting '{path}': {str(e)}"


def get_file_info(path: str) -> str:
    """
    Return detailed metadata about a file or directory.

    Args:
        path: Path to inspect.
    """
    try:
        path = os.path.expandvars(os.path.expanduser(path))
        resolved = Path(path).resolve()

        if not resolved.exists():
            return f"Error: Path not found — {resolved}"

        stat = resolved.stat()
        info = {
            "path":         str(resolved),
            "name":         resolved.name,
            "type":         "directory" if resolved.is_dir() else "file",
            "size_bytes":   stat.st_size,
            "size_human":   f"{stat.st_size / 1024:.1f} KB",
            "created":      datetime.fromtimestamp(stat.st_ctime).strftime("%Y-%m-%d %H:%M:%S"),
            "modified":     datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
            "extension":    resolved.suffix if resolved.is_file() else "N/A",
            "readable":     os.access(resolved, os.R_OK),
            "writable":     os.access(resolved, os.W_OK),
        }

        if resolved.is_dir():
            items = list(resolved.iterdir())
            info["children"] = len(items)

        lines = [f"File Info: {resolved.name}"]
        for k, v in info.items():
            lines.append(f"  {k}: {v}")
        return "\n".join(lines)

    except Exception as e:
        return f"Error getting file info: {str(e)}"


_KNOWN_FOLDERS = {
    "downloads": "Downloads", "documents": "Documents", "docs": "Documents", "desktop": "Desktop",
    "pictures": "Pictures", "photos": "Pictures", "music": "Music", "videos": "Videos",
}


def resolve_user_folder(name: str) -> Path:
    """'Downloads' / 'my documents' / '~/x' / absolute path -> a real folder path."""
    raw = (name or "").strip().strip('"')
    key = raw.lower().replace("my ", "").strip()
    if key in _KNOWN_FOLDERS:
        return Path.home() / _KNOWN_FOLDERS[key]
    if key in ("", "home", "my files", "files"):
        return Path.home()
    return Path(os.path.expandvars(os.path.expanduser(raw))).resolve()


def find_files(directory: str = "Documents", pattern: str = "*", max_results: int = 50) -> str:
    """
    Find the user's files by name or type (e.g. pattern '*resume*' or '*.jpg;*.png') inside a folder and its
    subfolders: "where is my ...". Nothing found? Try Documents, Desktop and Downloads. Use search_in_files for text inside files.

    Args:
        directory:   Folder to search: 'Downloads', 'Documents', 'Desktop', 'Pictures' or a path.
        pattern:     Filename pattern(s), separated by ';'. Example: '*.pdf'.
        max_results: Maximum number of files to return.
    """
    import fnmatch
    import time as _time

    root = resolve_user_folder(directory)
    if not root.is_dir():
        return f"Error: folder not found — {root}"
    if _is_restricted(str(root)):
        return f"Error: Searching '{root}' is restricted for security reasons."
    patterns = [p.strip().lower() for p in (pattern or "*").split(";") if p.strip()] or ["*"]
    deadline = _time.monotonic() + 15
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        # Skip hidden folders, caches and secret stores
        dirnames[:] = [d for d in dirnames if not d.startswith(".") and d.lower() not in ("node_modules", "__pycache__", "appdata")
                       and not _is_sensitive(os.path.join(dirpath, d))]
        for fname in filenames:
            if any(fnmatch.fnmatch(fname.lower(), p) for p in patterns):
                full = os.path.join(dirpath, fname)
                if not _is_sensitive(full):
                    found.append(full)
                    if len(found) >= max_results:
                        break
        if len(found) >= max_results or _time.monotonic() > deadline:
            break
    guard.log_file_access("FIND", str(root), allowed=True)
    if not found:
        return f"No files matching {', '.join(patterns)} in {root}."
    lines = [f"Found {len(found)} file(s) matching {', '.join(patterns)} in {root}:"]
    for f in found:
        try:
            lines.append(f"- {os.path.relpath(f, root)}  ({os.path.getsize(f) / 1024:.0f} KB)")
        except OSError:
            lines.append(f"- {os.path.relpath(f, root)}")
    return "\n".join(lines)


def search_in_files(directory: str, query: str, extension: str = ".txt") -> str:
    """
    Search for text INSIDE files of a given extension in a directory. To find a file by its name use find_files.

    Args:
        directory: Root directory to search in.
        query:     Text to search for (case-insensitive).
        extension: File extension filter (default: .txt). Use '*' for all files.
    """
    try:
        directory = os.path.expandvars(os.path.expanduser(directory))
        root = Path(directory).resolve()
        if not root.is_dir():
            return f"Error: '{directory}' is not a valid directory."

        pattern = f"*{extension}" if extension != "*" else "*"
        matches = []

        for filepath in root.rglob(pattern):
            if not filepath.is_file() or _is_sensitive(str(filepath)):
                continue
            try:
                text = filepath.read_text(encoding="utf-8", errors="ignore")
                lines = text.splitlines()
                for line_no, line in enumerate(lines, start=1):
                    if query.lower() in line.lower():
                        rel = filepath.relative_to(root)
                        matches.append(f"{rel}:{line_no}:  {line.strip()[:120]}")
                        if len(matches) >= 50:
                            break
            except Exception:
                continue

            if len(matches) >= 50:
                break

        if not matches:
            return f"No matches found for '{query}' in '{directory}'."

        header = f"Found {len(matches)} match(es) for '{query}' in '{root}':\n"
        return header + "\n".join(matches)

    except Exception as e:
        return f"Error during file search: {str(e)}"


# ─── Knowledge Graph / Graphify Integration ───────────────────────────────────

def graphify_query(question: str) -> str:
    """
    Search and query the codebase using the pre-computed Graphify knowledge graph.
    Returns targeted code nodes, relationships, and file locations with minimal token usage.

    Args:
        question: Concept, function, or question about the codebase (e.g. 'ReasoningEngine', 'VoiceInterface', 'ExecutionPlan').
    """
    graph_path = Path(__file__).parent.parent / "graphify-out" / "graph.json"
    if not graph_path.exists():
        return "Graphify knowledge graph not found. Run python scripts/build_graphify.py first."

    try:
        data = json.loads(graph_path.read_text(encoding="utf-8"))
        nodes = data.get("nodes", [])
        edges = data.get("edges", [])
        
        q_lower = question.lower().strip()
        matched_nodes = []
        for n in nodes:
            nid = str(n.get("id", ""))
            label = str(n.get("label", ""))
            doc = str(n.get("docstring", "") or "")
            src = str(n.get("source_location", "") or "")
            if q_lower in nid.lower() or q_lower in label.lower() or q_lower in src.lower():
                matched_nodes.append(n)
                if len(matched_nodes) >= 10:
                    break

        if not matched_nodes:
            return f"No direct graph nodes matched '{question}'. Try a specific symbol or use search_in_files."

        lines = [f"Knowledge Graph Results for '{question}':\n"]
        matched_ids = {n.get("id") for n in matched_nodes}
        for n in matched_nodes:
            loc = n.get("source_location", "Unknown location")
            ntype = n.get("type", "node")
            lines.append(f"• [{ntype}] {n.get('id')} -> {loc}")

        # Related connections
        rel_edges = [e for e in edges if e.get("source") in matched_ids or e.get("target") in matched_ids][:15]
        if rel_edges:
            lines.append("\nKey Relationships:")
            for e in rel_edges:
                lines.append(f"  {e.get('source')} --({e.get('relation', 'calls')})--> {e.get('target')}")

        return "\n".join(lines)
    except Exception as e:
        return f"Error querying knowledge graph: {str(e)}"

