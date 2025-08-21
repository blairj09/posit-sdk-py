from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pytest

from posit.workbench.external.snowflake import WorkbenchAuthenticator


class TestWorkbenchAuthenticator:
    def test_no_snowflake_home(self):
        """Test error when SNOWFLAKE_HOME is not set"""
        with patch.dict("os.environ", {}, clear=True):
            auth = WorkbenchAuthenticator()
            with pytest.raises(ValueError, match="SNOWFLAKE_HOME environment variable is not set"):
                auth.authenticator

    def test_missing_connections_file(self):
        """Test error when connections.toml doesn't exist"""
        with TemporaryDirectory() as temp_dir:
            with patch.dict("os.environ", {"SNOWFLAKE_HOME": temp_dir}):
                auth = WorkbenchAuthenticator()
                with pytest.raises(FileNotFoundError, match="Connections file not found"):
                    auth.authenticator

    def test_invalid_connections_file(self):
        """Test error when connections.toml is invalid"""
        with TemporaryDirectory() as temp_dir:
            connections_file = Path(temp_dir) / "connections.toml"
            connections_file.write_text("invalid toml content [[[")
            
            with patch.dict("os.environ", {"SNOWFLAKE_HOME": temp_dir}):
                auth = WorkbenchAuthenticator()
                with pytest.raises(ValueError, match="Failed to parse connections file"):
                    auth.authenticator

    def test_connection_not_found(self):
        """Test error when requested connection doesn't exist"""
        with TemporaryDirectory() as temp_dir:
            connections_file = Path(temp_dir) / "connections.toml"
            connections_file.write_text("""
[default]
account = "test-account"
token = "test-token"
authenticator = "oauth"
""")
            
            with patch.dict("os.environ", {"SNOWFLAKE_HOME": temp_dir}):
                auth = WorkbenchAuthenticator(connection_name="nonexistent")
                with pytest.raises(ValueError, match="Connection 'nonexistent' not found"):
                    auth.authenticator

    def test_default_connection_workbench(self):
        """Test using default 'workbench' connection when no config.toml exists"""
        with TemporaryDirectory() as temp_dir:
            connections_file = Path(temp_dir) / "connections.toml"
            connections_file.write_text("""
[workbench]
account = "test-account"
token = "test-token"
authenticator = "oauth"
""")
            
            with patch.dict("os.environ", {"SNOWFLAKE_HOME": temp_dir}):
                auth = WorkbenchAuthenticator()
                assert auth.authenticator == "oauth"
                assert auth.token == "test-token"
                assert auth.account == "test-account"

    def test_default_connection_from_config(self):
        """Test using default connection name from config.toml"""
        with TemporaryDirectory() as temp_dir:
            config_file = Path(temp_dir) / "config.toml"
            config_file.write_text("""
default_connection_name = "custom"
""")
            
            connections_file = Path(temp_dir) / "connections.toml"
            connections_file.write_text("""
[custom]
account = "custom-account"
token = "custom-token"
authenticator = "oauth"

[workbench]
account = "workbench-account"
token = "workbench-token"
authenticator = "oauth"
""")
            
            with patch.dict("os.environ", {"SNOWFLAKE_HOME": temp_dir}):
                auth = WorkbenchAuthenticator()
                assert auth.authenticator == "oauth"
                assert auth.token == "custom-token"
                assert auth.account == "custom-account"

    def test_explicit_connection_name(self):
        """Test using explicitly specified connection name"""
        with TemporaryDirectory() as temp_dir:
            connections_file = Path(temp_dir) / "connections.toml"
            connections_file.write_text("""
[workbench]
account = "workbench-account"
token = "workbench-token"
authenticator = "oauth"

[production]
account = "prod-account"
token = "prod-token"
authenticator = "oauth"
""")
            
            with patch.dict("os.environ", {"SNOWFLAKE_HOME": temp_dir}):
                auth = WorkbenchAuthenticator(connection_name="production")
                assert auth.authenticator == "oauth"
                assert auth.token == "prod-token"
                assert auth.account == "prod-account"

    def test_get_connection_params(self):
        """Test get_connection_params method"""
        with TemporaryDirectory() as temp_dir:
            connections_file = Path(temp_dir) / "connections.toml"
            connections_file.write_text("""
[workbench]
account = "test-account"
token = "test-token"
authenticator = "oauth"
warehouse = "TEST_WH"
database = "TEST_DB"
""")
            
            with patch.dict("os.environ", {"SNOWFLAKE_HOME": temp_dir}):
                auth = WorkbenchAuthenticator()
                params = auth.get_connection_params()
                
                expected_params = {
                    "account": "test-account",
                    "token": "test-token", 
                    "authenticator": "oauth",
                    "warehouse": "TEST_WH",
                    "database": "TEST_DB"
                }
                assert params == expected_params

    def test_get_connection_params_filters_none(self):
        """Test that get_connection_params filters out None values"""
        with TemporaryDirectory() as temp_dir:
            connections_file = Path(temp_dir) / "connections.toml"
            connections_file.write_text("""
[workbench]
account = "test-account"
authenticator = "oauth"
""")
            
            with patch.dict("os.environ", {"SNOWFLAKE_HOME": temp_dir}):
                auth = WorkbenchAuthenticator()
                params = auth.get_connection_params()
                
                # Should not contain keys with None values
                assert "token" not in params
                assert params == {
                    "account": "test-account",
                    "authenticator": "oauth"
                }

    def test_connection_params_cached(self):
        """Test that connection params are cached after first load"""
        with TemporaryDirectory() as temp_dir:
            connections_file = Path(temp_dir) / "connections.toml"
            connections_file.write_text("""
[workbench]
account = "test-account"
token = "test-token"
authenticator = "oauth"
""")
            
            with patch.dict("os.environ", {"SNOWFLAKE_HOME": temp_dir}):
                auth = WorkbenchAuthenticator()
                
                # First access should load the file
                first_params = auth.get_connection_params()
                
                # Modify the file
                connections_file.write_text("""
[workbench]
account = "modified-account"
token = "modified-token"
authenticator = "oauth"
""")
                
                # Second access should return cached values
                second_params = auth.get_connection_params()
                assert first_params == second_params
                assert second_params["account"] == "test-account"  # Not modified

    def test_invalid_config_toml_fallback(self):
        """Test that invalid config.toml falls back to 'workbench' connection"""
        with TemporaryDirectory() as temp_dir:
            config_file = Path(temp_dir) / "config.toml"
            config_file.write_text("invalid toml content [[[")
            
            connections_file = Path(temp_dir) / "connections.toml"
            connections_file.write_text("""
[workbench]
account = "test-account"
token = "test-token"
authenticator = "oauth"
""")
            
            with patch.dict("os.environ", {"SNOWFLAKE_HOME": temp_dir}):
                auth = WorkbenchAuthenticator()
                # Should fall back to 'workbench' connection despite invalid config
                assert auth.account == "test-account"