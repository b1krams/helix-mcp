import os
import sqlite3
import contextlib
from typing import List, Dict, Any

class WorkspaceIndexer:
    def __init__(self, db_path: str = ".helix_mcp_index.db"):
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        with contextlib.closing(sqlite3.connect(self.db_path)) as conn:
            with conn:
                # Enable FTS5 virtual table
                conn.execute("""
                    CREATE VIRTUAL TABLE IF NOT EXISTS workspace_files_fts USING fts5(
                        path UNINDEXED,
                        content
                    );
                """)
                # Create a helper table to keep track of last modified time to avoid re-reading unchanged files
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS file_metadata (
                        path TEXT PRIMARY KEY,
                        last_modified REAL
                    );
                """)
                conn.commit()

    def index_workspace(self, workspace_root: str) -> Dict[str, Any]:
        """Walks the workspace root and indexes all text/code files."""
        indexed_count = 0
        skipped_count = 0
        error_count = 0

        # Extensions we care about
        text_extensions = {
            '.py', '.md', '.txt', '.json', '.js', '.ts', '.html', '.css',
            '.yaml', '.yml', '.ini', '.toml', '.cfg', '.sql', '.sh', '.bat', '.ps1'
        }
        
        # Directories to ignore
        ignore_dirs = {'.git', '.venv', 'venv', '__pycache__', 'node_modules', '.idea', '.vscode'}

        with contextlib.closing(sqlite3.connect(self.db_path)) as conn:
            with conn:
                cursor = conn.cursor()
            
            for root, dirs, files in os.walk(workspace_root):
                # Prune directory search path
                dirs[:] = [d for d in dirs if d not in ignore_dirs]
                
                for file in files:
                    file_path = os.path.join(root, file)
                    # Relpath for cleaner indexing and relative links
                    rel_path = os.path.relpath(file_path, workspace_root).replace("\\", "/")
                    
                    _, ext = os.path.splitext(file)
                    if ext.lower() not in text_extensions:
                        skipped_count += 1
                        continue
                        
                    # Skip the database file itself
                    if os.path.abspath(file_path) == os.path.abspath(self.db_path):
                        continue
                        
                    try:
                        mtime = os.path.getmtime(file_path)
                        
                        # Check metadata to see if it needs update
                        cursor.execute("SELECT last_modified FROM file_metadata WHERE path = ?", (rel_path,))
                        row = cursor.fetchone()
                        if row and row[0] >= mtime:
                            # File hasn't changed since last index
                            continue
                            
                        # Read file content
                        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                            content = f.read()
                            
                        # Insert/replace in FTS5
                        # FTS5 doesn't support built-in UNIQUE constraint, so we delete first then insert
                        cursor.execute("DELETE FROM workspace_files_fts WHERE path = ?", (rel_path,))
                        cursor.execute("INSERT INTO workspace_files_fts (path, content) VALUES (?, ?)", (rel_path, content))
                        
                        # Update metadata
                        cursor.execute("INSERT OR REPLACE INTO file_metadata (path, last_modified) VALUES (?, ?)", (rel_path, mtime))
                        indexed_count += 1
                        
                    except Exception as e:
                        print(f"Error indexing file {rel_path}: {e}")
                        error_count += 1
            
            conn.commit()

        return {
            "indexed": indexed_count,
            "skipped": skipped_count,
            "errors": error_count
        }

    def search_workspace(self, query: str, limit: int = 10) -> List[Dict[str, str]]:
        """Search the indexed workspace files using FTS5 MATCH."""
        # Sanitize query slightly to prevent SQLite injection or crash from malformed FTS5 query
        # We escape double quotes and wrap terms
        sanitized_query = query.replace('"', '""')
        
        # If query is a plain string, we can do a simple match query
        # FTS5 MATCH syntax expects terms. We can query on the virtual table
        results = []
        with contextlib.closing(sqlite3.connect(self.db_path)) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            try:
                # Use FTS5 snippet function to highlight matches.
                # snippet(table, column_idx, start_tag, end_tag, ellipsis, max_tokens)
                cursor.execute("""
                    SELECT 
                        path, 
                        snippet(workspace_files_fts, 1, '[MATCH]', '[/MATCH]', '...', 25) as match_snippet 
                    FROM workspace_files_fts 
                    WHERE workspace_files_fts MATCH ? 
                    ORDER BY rank 
                    LIMIT ?
                """, (sanitized_query, limit))
                
                for row in cursor.fetchall():
                    results.append({
                        "path": row["path"],
                        "snippet": row["match_snippet"]
                    })
            except sqlite3.OperationalError as e:
                # If MATCH fails due to syntax (e.g. wildcard at wrong place), fallback to LIKE search
                print(f"FTS MATCH failed: {e}. Falling back to LIKE.")
                cursor.execute("""
                    SELECT path, SUBSTR(content, 1, 200) as simple_snippet 
                    FROM workspace_files_fts 
                    WHERE content LIKE ? 
                    LIMIT ?
                """, (f"%{query}%", limit))
                for row in cursor.fetchall():
                    results.append({
                        "path": row["path"],
                        "snippet": row["simple_snippet"] + "..."
                    })
                    
        return results
