import os
import tempfile
import pytest
from unittest.mock import AsyncMock, patch

from helix_mcp.search import SearchManager, SearchResult
from helix_mcp.indexer import WorkspaceIndexer

@pytest.mark.asyncio
async def test_search_manager_auto_fallback():
    # Mock DuckDuckGo and Mojeek adapters
    manager = SearchManager()
    
    manager.adapters["duckduckgo"].search = AsyncMock(return_value=[
        SearchResult("DDG Title", "https://ddg.com", "DDG snippet")
    ])
    manager.adapters["mojeek"].search = AsyncMock()
    
    results = await manager.search("test query", engine="auto")
    
    assert len(results) == 1
    assert results[0].title == "DDG Title"
    manager.adapters["duckduckgo"].search.assert_called_once_with("test query", 5)
    manager.adapters["mojeek"].search.assert_not_called()

@pytest.mark.asyncio
async def test_search_manager_fallback_on_failure():
    manager = SearchManager()
    
    # DDG returns empty list, simulating failure or no results
    manager.adapters["duckduckgo"].search = AsyncMock(return_value=[])
    manager.adapters["mojeek"].search = AsyncMock(return_value=[
        SearchResult("Mojeek Title", "https://mojeek.com", "Mojeek snippet")
    ])
    
    results = await manager.search("test query", engine="auto")
    
    assert len(results) == 1
    assert results[0].title == "Mojeek Title"
    manager.adapters["duckduckgo"].search.assert_called_once()
    manager.adapters["mojeek"].search.assert_called_once()

def test_workspace_indexer():
    # Create a temporary directory structure for testing indexing
    with tempfile.TemporaryDirectory() as temp_dir:
        db_path = os.path.join(temp_dir, "test_index.db")
        indexer = WorkspaceIndexer(db_path=db_path)
        
        # Create dummy text files
        file1 = os.path.join(temp_dir, "doc1.md")
        with open(file1, "w", encoding="utf-8") as f:
            f.write("Welcome to the Helix MCP project documentation.")
            
        file2 = os.path.join(temp_dir, "code.py")
        with open(file2, "w", encoding="utf-8") as f:
            f.write("def main():\n    print('Hello helix workspace search')")
            
        # Index the temp directory
        stats = indexer.index_workspace(temp_dir)
        assert stats["indexed"] == 2
        assert stats["errors"] == 0
        
        # Test keyword search
        matches = indexer.search_workspace("documentation")
        assert len(matches) == 1
        assert matches[0]["path"] == "doc1.md"
        assert "[MATCH]documentation[/MATCH]" in matches[0]["snippet"]
        
        matches_code = indexer.search_workspace("workspace")
        assert len(matches_code) == 1
        assert matches_code[0]["path"] == "code.py"
        assert "[MATCH]workspace[/MATCH]" in matches_code[0]["snippet"]
        
        # Verify non-existent search
        no_matches = indexer.search_workspace("nonexistentterm")
        assert len(no_matches) == 0
