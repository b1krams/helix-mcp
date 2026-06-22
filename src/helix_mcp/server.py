import os
from mcp.server.fastmcp import FastMCP
from .search import SearchManager
from .indexer import WorkspaceIndexer
from .files import SecureFilesystem
from .watcher import WorkspaceWatcher

# Initialize FastMCP Server
mcp = FastMCP("Helix Local-First MCP Server")

# Instantiate managers
search_manager = SearchManager()

# Determine database location (save it in workspace root)
WORKSPACE_ROOT = os.getcwd()
DB_PATH = os.path.join(WORKSPACE_ROOT, ".helix_mcp_index.db")

indexer = WorkspaceIndexer(db_path=DB_PATH)
fs = SecureFilesystem(workspace_root=WORKSPACE_ROOT)

# Start background file watcher (daemon threads)
watcher = WorkspaceWatcher(workspace_root=WORKSPACE_ROOT)
watcher.start()

# --- Search Tools ---

@mcp.tool()
async def web_search(query: str, engine: str = "auto", limit: int = 5) -> str:
    """
    Search the web for a query using DuckDuckGo, Mojeek scraping, or automatic fallback.
    
    Args:
        query: The search term or question.
        engine: The search engine to use ("auto", "duckduckgo", "mojeek"). Defaults to "auto".
        limit: Max results to return (max 10). Defaults to 5.
    """
    limit = min(limit, 10)
    try:
        results = await search_manager.search(query, engine=engine, limit=limit)
        if not results:
            return f"No results found for query: '{query}'."
            
        output = []
        for i, res in enumerate(results, 1):
            output.append(f"{i}. **{res.title}**\n   URL: {res.url}\n   Snippet: {res.snippet}\n")
        return "\n".join(output)
    except Exception as e:
        return f"Error executing web search: {e}"

@mcp.tool()
async def web_fetch(url: str) -> str:
    """
    Fetch a webpage's content and convert it into clean markdown.
    Image links and hyperlinks are removed to save token context size.
    
    Args:
        url: The web URL to fetch and convert.
    """
    try:
        content = await search_manager.fetch_page(url)
        return content
    except Exception as e:
        return f"Error fetching web page: {e}"

# --- Index & Local Search Tools ---

@mcp.tool()
def workspace_index() -> str:
    """
    Indexes all text and code files in the local workspace directory.
    This creates/updates a local SQLite FTS5 database to enable offline searching.
    """
    try:
        stats = indexer.index_workspace(WORKSPACE_ROOT)
        return (
            f"Workspace indexing completed.\n"
            f"- Newly indexed/updated: {stats['indexed']}\n"
            f"- Skipped (non-text/ignored): {stats['skipped']}\n"
            f"- Errors encountered: {stats['errors']}"
        )
    except Exception as e:
        return f"Error indexing workspace: {e}"

@mcp.tool()
def workspace_search(query: str, limit: int = 10) -> str:
    """
    Perform a fast keyword search across indexed workspace text/code files completely offline.
    Must run `workspace_index` at least once before searching to populate results.
    
    Args:
        query: Keyword or terms to search for.
        limit: Maximum matching snippets to return. Defaults to 10.
    """
    try:
        results = indexer.search_workspace(query, limit=limit)
        if not results:
            return f"No workspace matches found for query: '{query}'. Did you run `workspace_index`?"
            
        output = [f"Search results for query: '{query}':\n"]
        for res in results:
            output.append(f"### File: {res['path']}\nSnippet: {res['snippet']}\n")
        return "\n".join(output)
    except Exception as e:
        return f"Error searching workspace: {e}"

# --- Secure Filesystem Tools ---

@mcp.tool()
def file_read(path: str) -> str:
    """
    Read the contents of a text/code file in the workspace.
    Access is strictly confined to the workspace root.
    
    Args:
        path: Path to the file, relative to workspace root.
    """
    try:
        return fs.read_file(path)
    except Exception as e:
        return f"Error reading file: {e}"

@mcp.tool()
def file_write(path: str, content: str) -> str:
    """
    Write content to a file in the workspace, creating any intermediate directories if needed.
    Access is strictly confined to the workspace root.
    
    Args:
        path: Relative path where the file should be written.
        content: The text content to write.
    """
    try:
        return fs.write_file(path, content)
    except Exception as e:
        return f"Error writing file: {e}"

@mcp.tool()
def file_delete(path: str) -> str:
    """
    Delete a file or empty directory in the workspace.
    Access is strictly confined to the workspace root.
    
    Args:
        path: Relative path to the file or directory to delete.
    """
    try:
        return fs.delete_file(path)
    except Exception as e:
        return f"Error deleting: {e}"

@mcp.tool()
def file_move(source: str, destination: str) -> str:
    """
    Move or rename a file/directory inside the workspace.
    Both source and destination must resolve within the workspace root.
    
    Args:
        source: Source path relative to workspace.
        destination: Destination path relative to workspace.
    """
    try:
        return fs.move_file(source, destination)
    except Exception as e:
        return f"Error moving/renaming: {e}"

@mcp.tool()
def directory_list(path: str = ".") -> str:
    """
    List all files and directories inside a target workspace path.
    Access is strictly confined to the workspace root.
    
    Args:
        path: Target directory path relative to workspace. Defaults to ".".
    """
    try:
        items = fs.list_directory(path)
        if not items:
            return f"Directory '{path}' is empty."
            
        output = [f"Contents of '{path}':\n"]
        for item in items:
            size_str = f" ({item['size']} bytes)" if item['type'] == 'file' else ""
            output.append(f"- [{item['type'].upper()}] {item['name']} - Path: {item['path']}{size_str}")
        return "\n".join(output)
    except Exception as e:
        return f"Error listing directory: {e}"

@mcp.tool()
def file_changes_get() -> str:
    """
    Get a log of recent file modifications, creations, or deletions in the workspace.
    The background watcher monitors the workspace and keeps the latest 100 events in memory.
    """
    try:
        events = watcher.get_recent_events()
        if not events:
            return "No recent file changes detected."
            
        output = ["Recent File Changes:\n"]
        for ev in events:
            time_str = time.strftime('%H:%M:%S', time.localtime(ev['timestamp']))
            dir_label = "DIR" if ev['is_directory'] else "FILE"
            output.append(f"[{time_str}] {ev['event_type'].upper()} ({dir_label}): {ev['path']}")
        return "\n".join(output)
    except Exception as e:
        return f"Error reading file changes: {e}"

if __name__ == "__main__":
    import time
    mcp.run()
