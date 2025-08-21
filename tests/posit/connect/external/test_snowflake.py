from unittest.mock import patch
import warnings

import pytest
import responses

from posit.connect import Client
from posit.connect.external.snowflake import PositAuthenticator, ConnectAuthenticator, snowflake_config


def register_viewer_mocks():
    responses.post(
        "https://connect.example/__api__/v1/oauth/integrations/credentials",
        match=[
            responses.matchers.urlencoded_params_matcher(
                {
                    "grant_type": "urn:ietf:params:oauth:grant-type:token-exchange",
                    "subject_token_type": "urn:posit:connect:user-session-token",
                    "subject_token": "cit",
                },
            ),
        ],
        json={
            "access_token": "dynamic-viewer-access-token",
            "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
            "token_type": "Bearer",
        },
    )


def register_content_mocks():
    responses.get(
        "https://connect.example/__api__/server_settings",
        json={"version": "2025.07.0"},
    )
    responses.post(
        "https://connect.example/__api__/v1/oauth/integrations/credentials",
        match=[
            responses.matchers.urlencoded_params_matcher(
                {
                    "grant_type": "urn:ietf:params:oauth:grant-type:token-exchange",
                    "subject_token_type": "urn:posit:connect:content-session-token",
                    "subject_token": "content-token",
                },
            ),
        ],
        json={
            "access_token": "dynamic-content-access-token",
            "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
            "token_type": "Bearer",
        },
    )


class TestConnectAuthenticator:
    @responses.activate
    @patch.dict("os.environ", {"RSTUDIO_PRODUCT": "CONNECT"})
    def test_viewer_authentication(self):
        register_viewer_mocks()

        client = Client(api_key="12345", url="https://connect.example/")
        client._ctx.version = None
        auth = ConnectAuthenticator(
            local_authenticator="SNOWFLAKE",
            user_session_token="cit",
            client=client,
        )
        assert auth.authenticator == "oauth"
        assert auth.token == "dynamic-viewer-access-token"

    @responses.activate
    @patch.dict("os.environ", {"RSTUDIO_PRODUCT": "CONNECT", "CONNECT_CONTENT_SESSION_TOKEN": "content-token"})
    def test_service_account_authentication(self):
        register_content_mocks()

        client = Client(api_key="12345", url="https://connect.example/")
        client._ctx.version = None
        auth = ConnectAuthenticator(
            local_authenticator="SNOWFLAKE",
            client=client,
            # No user_session_token provided, should use Service Account
        )
        assert auth.authenticator == "oauth"
        assert auth.token == "dynamic-content-access-token"

    def test_local_fallback(self):
        # local_authenticator is used when the content is running locally
        client = Client(api_key="12345", url="https://connect.example/")
        client._ctx.version = None
        auth = ConnectAuthenticator(
            local_authenticator="SNOWFLAKE",
            user_session_token="cit",
            client=client,
        )
        assert auth.authenticator == "SNOWFLAKE"
        assert auth.token is None

    @patch.dict("os.environ", {"RSTUDIO_PRODUCT": "CONNECT"})
    def test_not_connect_error(self):
        # Test error when not running on Connect but environment suggests it
        with patch("posit.connect.external.snowflake.is_connect", return_value=False):
            auth = ConnectAuthenticator(user_session_token="test")
            with pytest.raises(ValueError, match="ConnectAuthenticator is only supported when running on Posit Connect"):
                auth.token

    def test_get_connection_params(self):
        client = Client(api_key="12345", url="https://connect.example/")
        client._ctx.version = None
        auth = ConnectAuthenticator(
            local_authenticator="SNOWFLAKE",
            client=client,
        )
        
        params = auth.get_connection_params()
        assert params["authenticator"] == "SNOWFLAKE"
        assert "token" not in params  # No token for local auth

    @responses.activate
    @patch.dict("os.environ", {"RSTUDIO_PRODUCT": "CONNECT"})
    def test_get_connection_params_with_token(self):
        register_viewer_mocks()
        
        client = Client(api_key="12345", url="https://connect.example/")
        client._ctx.version = None
        auth = ConnectAuthenticator(
            user_session_token="cit",
            client=client,
        )
        
        params = auth.get_connection_params()
        assert params["authenticator"] == "oauth"
        assert params["token"] == "dynamic-viewer-access-token"


class TestPositAuthenticator:
    @responses.activate
    @patch.dict("os.environ", {"RSTUDIO_PRODUCT": "CONNECT"})
    def test_posit_authenticator(self):
        register_viewer_mocks()

        client = Client(api_key="12345", url="https://connect.example/")
        client._ctx.version = None
        
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            auth = PositAuthenticator(
                local_authenticator="SNOWFLAKE",
                user_session_token="cit",
                client=client,
            )
        assert auth.authenticator == "oauth"
        assert auth.token == "dynamic-viewer-access-token"

    def test_posit_authenticator_fallback(self):
        # local_authenticator is used when the content is running locally
        client = Client(api_key="12345", url="https://connect.example/")
        client._ctx.version = None
        
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            auth = PositAuthenticator(
                local_authenticator="SNOWFLAKE",
                user_session_token="cit",
                client=client,
            )
        assert auth.authenticator == "SNOWFLAKE"
        assert auth.token is None

    @responses.activate
    @patch.dict("os.environ", {"RSTUDIO_PRODUCT": "CONNECT"})
    def test_posit_authenticator_deprecated_warning(self):
        register_viewer_mocks()
        
        client = Client(api_key="12345", url="https://connect.example/")
        client._ctx.version = None
        
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            auth = PositAuthenticator(
                local_authenticator="SNOWFLAKE",
                user_session_token="cit",
                client=client,
            )
            assert len(w) == 1
            assert issubclass(w[0].category, DeprecationWarning)
            assert "PositAuthenticator is deprecated" in str(w[0].message)
        
        assert auth.authenticator == "oauth"
        assert auth.token == "dynamic-viewer-access-token"

    @patch.dict("os.environ", {"RSTUDIO_PRODUCT": "CONNECT"})
    def test_posit_authenticator_requires_user_session_token(self):
        # PositAuthenticator should still require user_session_token for backward compatibility
        client = Client(api_key="12345", url="https://connect.example/")
        client._ctx.version = None
        
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            with pytest.raises(ValueError, match="user-session-token is required"):
                PositAuthenticator(
                    local_authenticator="SNOWFLAKE",
                    client=client,
                    # No user_session_token provided
                )


class TestSnowflakeConfig:
    @responses.activate  
    @patch.dict("os.environ", {"RSTUDIO_PRODUCT": "CONNECT"})
    def test_connect_environment(self):
        register_viewer_mocks()
        
        client = Client(api_key="12345", url="https://connect.example/")
        client._ctx.version = None
        
        connect_auth = ConnectAuthenticator(user_session_token="cit", client=client)
        config = snowflake_config(
            posit_connect_authenticator=connect_auth,
            account="test-account",
            warehouse="TEST_WH"
        )
        
        assert config["authenticator"] == "oauth"
        assert config["token"] == "dynamic-viewer-access-token"
        assert config["account"] == "test-account"
        assert config["warehouse"] == "TEST_WH"

    @patch("posit.connect.external.snowflake.is_connect", return_value=False)
    @patch("posit.connect.external.snowflake.is_workbench", return_value=True)
    def test_workbench_environment(self, mock_is_workbench, mock_is_connect):
        # Mock WorkbenchAuthenticator
        class MockWorkbenchAuth:
            def get_connection_params(self):
                return {"authenticator": "oauth", "token": "workbench-token", "account": "wb-account"}
        
        workbench_auth = MockWorkbenchAuth()
        config = snowflake_config(
            posit_workbench_authenticator=workbench_auth,
            warehouse="TEST_WH"
        )
        
        assert config["authenticator"] == "oauth"
        assert config["token"] == "workbench-token"
        assert config["account"] == "wb-account"
        assert config["warehouse"] == "TEST_WH"

    @patch("posit.connect.external.snowflake.is_connect", return_value=False)
    @patch("posit.connect.external.snowflake.is_workbench", return_value=False)
    def test_local_environment_with_dict(self, mock_is_workbench, mock_is_connect):
        config = snowflake_config(
            posit_default_authenticator={"authenticator": "EXTERNALBROWSER", "account": "local-account"},
            warehouse="TEST_WH"
        )
        
        assert config["authenticator"] == "EXTERNALBROWSER"
        assert config["account"] == "local-account"
        assert config["warehouse"] == "TEST_WH"
        assert "token" not in config

    @patch("posit.connect.external.snowflake.is_connect", return_value=False)
    @patch("posit.connect.external.snowflake.is_workbench", return_value=False)
    def test_local_environment_with_authenticator_object(self, mock_is_workbench, mock_is_connect):
        class MockLocalAuth:
            def get_connection_params(self):
                return {"authenticator": "EXTERNALBROWSER", "account": "local-account"}
        
        local_auth = MockLocalAuth()
        config = snowflake_config(
            posit_default_authenticator=local_auth,
            warehouse="TEST_WH"
        )
        
        assert config["authenticator"] == "EXTERNALBROWSER"
        assert config["account"] == "local-account"
        assert config["warehouse"] == "TEST_WH"

    @responses.activate
    @patch.dict("os.environ", {"RSTUDIO_PRODUCT": "CONNECT", "CONNECT_CONTENT_SESSION_TOKEN": "content-token", "CONNECT_API_KEY": "12345", "CONNECT_SERVER": "https://connect.example"})
    def test_connect_default_service_account(self):
        register_content_mocks()
        
        # No authenticator provided, should default to Service Account
        config = snowflake_config(
            account="test-account",
            warehouse="TEST_WH"
        )
        
        assert config["authenticator"] == "oauth"
        assert config["token"] == "dynamic-content-access-token"
        assert config["account"] == "test-account"
        assert config["warehouse"] == "TEST_WH"

    @patch("posit.connect.external.snowflake.is_connect", return_value=False) 
    @patch("posit.connect.external.snowflake.is_workbench", return_value=False)
    def test_local_environment_no_authenticator(self, mock_is_workbench, mock_is_connect):
        # No default authenticator provided for local environment
        config = snowflake_config(
            account="test-account",
            warehouse="TEST_WH"
        )
        
        # Should only contain the kwargs
        assert config == {"account": "test-account", "warehouse": "TEST_WH"}

    @patch("posit.connect.external.snowflake.is_connect", return_value=True)
    def test_invalid_authenticator_object(self, mock_is_connect):
        class InvalidAuth:
            pass  # No get_connection_params method
        
        invalid_auth = InvalidAuth()
        
        with pytest.raises(ValueError, match="must have get_connection_params"):
            snowflake_config(posit_connect_authenticator=invalid_auth)

    @patch("posit.connect.external.snowflake.is_connect", return_value=False)
    @patch("posit.connect.external.snowflake.is_workbench", return_value=False)
    def test_invalid_default_authenticator_type(self, mock_is_workbench, mock_is_connect):
        # Invalid type for default authenticator
        with pytest.raises(ValueError, match="must be a dict or have get_connection_params"):
            snowflake_config(posit_default_authenticator="invalid", account="test")