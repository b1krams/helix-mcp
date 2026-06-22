import os
import shutil
from typing import List, Dict, Any

class SecureFilesystem:
    def __init__(self, workspace_root: str):
        self.workspace_root = os.path.abspath(workspace_root)

    def _resolve_and_verify(self, relative_path: str) -> str:
        """Resolve path and verify it lies within the workspace root."""
        # Join path
        target_path = os.path.abspath(os.path.join(self.workspace_root, relative_path))
        
        # Enforce boundary check
        common_prefix = os.path.commonpath([self.workspace_root, target_path])
        if common_prefix != self.workspace_root:
            raise PermissionError(
                f"Access denied: Path '{relative_path}' points outside of workspace root."
            )
        return target_path

    def read_file(self, path: str) -> str:
        """Read text content of a file."""
        target = self._resolve_and_verify(path)
        if not os.path.exists(target):
            raise FileNotFoundError(f"File not found: {path}")
        if not os.path.isfile(target):
            raise ValueError(f"Path is not a file: {path}")
            
        with open(target, 'r', encoding='utf-8', errors='ignore') as f:
            return f.read()

    def write_file(self, path: str, content: str) -> str:
        """Write content to a file, creating any parent folders if needed."""
        target = self._resolve_and_verify(path)
        
        # Ensure directories exist
        os.makedirs(os.path.dirname(target), exist_ok=True)
        
        with open(target, 'w', encoding='utf-8') as f:
            f.write(content)
            
        return f"Successfully wrote to {path}"

    def delete_file(self, path: str) -> str:
        """Delete a file or empty folder."""
        target = self._resolve_and_verify(path)
        if not os.path.exists(target):
            raise FileNotFoundError(f"Path not found: {path}")
            
        if os.path.isdir(target):
            os.rmdir(target)
            return f"Successfully deleted directory {path}"
        else:
            os.remove(target)
            return f"Successfully deleted file {path}"

    def move_file(self, source_path: str, dest_path: str) -> str:
        """Move or rename a file/directory."""
        src_resolved = self._resolve_and_verify(source_path)
        dest_resolved = self._resolve_and_verify(dest_path)
        
        if not os.path.exists(src_resolved):
            raise FileNotFoundError(f"Source path not found: {source_path}")
            
        # Ensure target parent folders exist
        os.makedirs(os.path.dirname(dest_resolved), exist_ok=True)
        
        shutil.move(src_resolved, dest_resolved)
        return f"Successfully moved '{source_path}' to '{dest_path}'"

    def list_directory(self, path: str = ".") -> List[Dict[str, Any]]:
        """List directories and files under target path."""
        target = self._resolve_and_verify(path)
        if not os.path.exists(target):
            raise FileNotFoundError(f"Directory not found: {path}")
        if not os.path.isdir(target):
            raise ValueError(f"Path is not a directory: {path}")
            
        items = []
        for entry in os.scandir(target):
            # Relpath
            rel = os.path.relpath(entry.path, self.workspace_root).replace("\\", "/")
            items.append({
                "name": entry.name,
                "path": rel,
                "type": "directory" if entry.is_dir() else "file",
                "size": entry.stat().st_size if entry.is_file() else None
            })
        return items
