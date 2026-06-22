import os
import time
from collections import deque
from threading import Lock
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

class WorkspaceEventHandler(FileSystemEventHandler):
    def __init__(self, workspace_root: str, events_queue: deque, lock: Lock):
        self.workspace_root = os.path.abspath(workspace_root)
        self.events_queue = events_queue
        self.lock = lock
        # Ignored patterns
        self.ignore_prefixes = (
            os.path.join(self.workspace_root, ".git"),
            os.path.join(self.workspace_root, ".venv"),
            os.path.join(self.workspace_root, "venv"),
            os.path.join(self.workspace_root, "__pycache__"),
            os.path.join(self.workspace_root, "node_modules"),
        )
        self.ignore_files = (
            ".helix_mcp_index.db",
            ".helix_mcp_index.db-journal",
            ".helix_mcp_index.db-wal",
            ".helix_mcp_index.db-shm"
        )

    def _should_ignore(self, path: str) -> bool:
        abs_path = os.path.abspath(path)
        # Ignore dot files / cache dirs
        if abs_path.startswith(self.ignore_prefixes):
            return True
        if os.path.basename(abs_path) in self.ignore_files:
            return True
        return False

    def _log_event(self, event_type: str, path: str, is_directory: bool):
        if self._should_ignore(path):
            return
        
        rel_path = os.path.relpath(path, self.workspace_root).replace("\\", "/")
        event_data = {
            "timestamp": time.time(),
            "event_type": event_type,
            "path": rel_path,
            "is_directory": is_directory
        }
        
        with self.lock:
            self.events_queue.append(event_data)

    def on_created(self, event):
        self._log_event("created", event.src_path, event.is_directory)

    def on_deleted(self, event):
        self._log_event("deleted", event.src_path, event.is_directory)

    def on_modified(self, event):
        self._log_event("modified", event.src_path, event.is_directory)

    def on_moved(self, event):
        if self._should_ignore(event.src_path) and self._should_ignore(event.dest_path):
            return
        
        src_rel = os.path.relpath(event.src_path, self.workspace_root).replace("\\", "/")
        dest_rel = os.path.relpath(event.dest_path, self.workspace_root).replace("\\", "/")
        
        event_data = {
            "timestamp": time.time(),
            "event_type": "moved",
            "path": f"{src_rel} -> {dest_rel}",
            "is_directory": event.is_directory
        }
        
        with self.lock:
            self.events_queue.append(event_data)


class WorkspaceWatcher:
    def __init__(self, workspace_root: str, max_logs: int = 100):
        self.workspace_root = workspace_root
        self.events_queue = deque(maxlen=max_logs)
        self.lock = Lock()
        self.observer = None

    def start(self):
        """Start background filesystem observer thread."""
        if self.observer is not None:
            return
            
        event_handler = WorkspaceEventHandler(
            self.workspace_root, self.events_queue, self.lock
        )
        self.observer = Observer()
        self.observer.schedule(event_handler, self.workspace_root, recursive=True)
        self.observer.start()

    def stop(self):
        """Stop background filesystem observer thread."""
        if self.observer:
            self.observer.stop()
            self.observer.join()
            self.observer = None

    def get_recent_events(self) -> list:
        """Retrieve recent events in a thread-safe manner."""
        with self.lock:
            return list(self.events_queue)
            
    def clear_events(self):
        """Clear the event queue thread-safely."""
        with self.lock:
            self.events_queue.clear()
            
    def __del__(self):
        self.stop()
