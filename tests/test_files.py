import os
import time
import tempfile
import pytest
from helix_mcp.files import SecureFilesystem
from helix_mcp.watcher import WorkspaceWatcher

def test_secure_filesystem_operations():
    with tempfile.TemporaryDirectory() as temp_dir:
        fs = SecureFilesystem(workspace_root=temp_dir)
        
        # Test file write and read
        msg = fs.write_file("test.txt", "hello world")
        assert "Successfully wrote" in msg
        assert fs.read_file("test.txt") == "hello world"
        
        # Test write in subfolder
        fs.write_file("subdir/nested.txt", "nested content")
        assert fs.read_file("subdir/nested.txt") == "nested content"
        
        # Test directory listing
        listing = fs.list_directory(".")
        file_names = {item["name"] for item in listing}
        assert "test.txt" in file_names
        assert "subdir" in file_names
        
        # Test directory listing nested
        nested_listing = fs.list_directory("subdir")
        assert len(nested_listing) == 1
        assert nested_listing[0]["name"] == "nested.txt"
        
        # Test move
        fs.move_file("test.txt", "subdir/moved_test.txt")
        assert not os.path.exists(os.path.join(temp_dir, "test.txt"))
        assert fs.read_file("subdir/moved_test.txt") == "hello world"
        
        # Test delete file
        fs.delete_file("subdir/moved_test.txt")
        with pytest.raises(FileNotFoundError):
            fs.read_file("subdir/moved_test.txt")

def test_secure_filesystem_traversal_protection():
    with tempfile.TemporaryDirectory() as temp_dir:
        # Create a folder inside temp_dir as our workspace root
        workspace_root = os.path.join(temp_dir, "workspace")
        os.makedirs(workspace_root)
        
        # Create a file outside the workspace root
        outside_file = os.path.join(temp_dir, "outside.txt")
        with open(outside_file, "w") as f:
            f.write("sensitive info")
            
        fs = SecureFilesystem(workspace_root=workspace_root)
        
        # Test that we cannot read outside workspace
        with pytest.raises(PermissionError):
            fs.read_file("../outside.txt")
            
        # Test that we cannot write outside workspace
        with pytest.raises(PermissionError):
            fs.write_file("../malicious.txt", "malicious content")
            
        # Test that we cannot list outside workspace
        with pytest.raises(PermissionError):
            fs.list_directory("..")
            
        # Test that we cannot move files outside workspace
        fs.write_file("ok.txt", "content")
        with pytest.raises(PermissionError):
            fs.move_file("ok.txt", "../moved_outside.txt")

def test_workspace_watcher():
    with tempfile.TemporaryDirectory() as temp_dir:
        watcher = WorkspaceWatcher(workspace_root=temp_dir)
        watcher.start()
        
        try:
            # Let watcher initialize
            time.sleep(0.5)
            
            # Create a file
            file_path = os.path.join(temp_dir, "new_file.txt")
            with open(file_path, "w") as f:
                f.write("watcher test")
                
            # Wait for file system event to propagate
            time.sleep(0.5)
            
            events = watcher.get_recent_events()
            assert len(events) > 0
            
            # Find created event
            created_event = next((e for e in events if e["event_type"] == "created" and e["path"] == "new_file.txt"), None)
            assert created_event is not None
            assert created_event["is_directory"] is False
            
        finally:
            watcher.stop()
