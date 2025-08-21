"""Snowflake SDK integration.

Snowflake SDK credentials implementations which support interacting with Posit OAuth integrations on Connect.

Notes
-----
The APIs in this module are provided as a convenience and are subject to breaking changes.
"""

import logging
import os
from typing_extensions import Dict, Optional, Union, Any

from .._utils import is_local, is_connect, is_workbench
from ..client import Client


logger = logging.getLogger(__name__)


class ConnectAuthenticator:
    """Authenticator for Snowflake SDK which supports Posit OAuth integrations on Connect.

    This authenticator can be used with the Snowflake Python connector when content is running
    on a Posit Connect server with Snowflake OAuth integration configured. It supports both
    Viewer authentication (using user session tokens) and Service Account authentication
    (using content session tokens).

    If you need to author content that can run in multiple environments (local development,
    Posit Workbench, _and_ Posit Connect), consider using the `snowflake_config()` helper function.

    See Also
    --------
    * https://docs.posit.co/connect/admin/integrations/oauth-integrations/snowflake/

    Examples
    --------
    This example shows how to do Viewer authentication with a Viewer Snowflake OAuth integration.

    ```python
    import os
    import snowflake.connector
    from posit.connect.external.snowflake import ConnectAuthenticator

    # Get session token from Connect headers (this example assumes you have access to them)  
    # In a real app, you'd get this from your framework's request context
    session_token = request.headers.get("Posit-Connect-User-Session-Token")  # Example
    auth = ConnectAuthenticator(user_session_token=session_token)
    
    con = snowflake.connector.connect(
        account=os.getenv("SNOWFLAKE_ACCOUNT"),
        authenticator=auth.authenticator,
        token=auth.token,
        warehouse=os.getenv("SNOWFLAKE_WAREHOUSE"),
        database=os.getenv("SNOWFLAKE_DATABASE"),
        schema=os.getenv("SNOWFLAKE_SCHEMA")
    )
    
    cursor = con.cursor()
    cursor.execute("SELECT CURRENT_USER()")
    result = cursor.fetchone()
    print(f"Connected as: {result[0]}")
    ```

    This example shows how to do Service Account authentication with a Service Account Snowflake OAuth integration.

    ```python
    import os
    import snowflake.connector
    from posit.connect.external.snowflake import ConnectAuthenticator

    # Service Account authentication (no user_session_token needed)
    auth = ConnectAuthenticator()
    
    con = snowflake.connector.connect(
        account=os.getenv("SNOWFLAKE_ACCOUNT"),
        authenticator=auth.authenticator,
        token=auth.token,
        warehouse=os.getenv("SNOWFLAKE_WAREHOUSE"),
        database=os.getenv("SNOWFLAKE_DATABASE"),
        schema=os.getenv("SNOWFLAKE_SCHEMA")
    )
    ```
    """

    def __init__(
        self,
        client: Optional[Client] = None,
        user_session_token: Optional[str] = None,
        audience: Optional[str] = None,
        local_authenticator: Optional[str] = None,
    ):
        """Initialize the ConnectAuthenticator.

        Parameters
        ----------
        client : Client, optional
            The Connect client to use. If not provided, a default client will be created.
        user_session_token : str, optional
            The user session token for Viewer authentication. If provided, Viewer authentication
            is used. If not provided, Service Account authentication is attempted.
        audience : str, optional
            The audience parameter for the OAuth token exchange.
        local_authenticator : str, optional
            The authenticator to use when running locally (outside of Connect).
        """
        self._client = client
        self._user_session_token = user_session_token
        self._audience = audience
        self._local_authenticator = local_authenticator

    @property
    def authenticator(self) -> Optional[str]:
        """Get the authenticator type for Snowflake connection."""
        if is_local():
            return self._local_authenticator
        return "oauth"

    @property
    def token(self) -> Optional[str]:
        """Get the OAuth token for Snowflake connection."""
        if is_local():
            return None

        if not is_connect():
            raise ValueError(
                "ConnectAuthenticator is only supported when running on Posit Connect."
            )

        if self._client is None:
            self._client = Client()

        # Use Viewer authentication if user_session_token is provided
        if self._user_session_token is not None:
            credentials = self._client.oauth.get_credentials(
                self._user_session_token,
                audience=self._audience,
            )
            return credentials.get("access_token")
        else:
            # Fall back to Service Account authentication
            logger.info(
                "ConnectAuthenticator will attempt to use OAuth Service Account credentials "
                "because user_session_token is not set"
            )
            credentials = self._client.oauth.get_content_credentials(audience=self._audience)
            return credentials.get("access_token")

    def get_connection_params(self) -> Dict[str, Any]:
        """Get connection parameters as a dictionary suitable for snowflake.connector.connect().

        Returns
        -------
        Dict[str, Any]
            Dictionary containing authenticator and token parameters.
            Can be unpacked into snowflake.connector.connect() using **kwargs.
        """
        params = {}
        if self.authenticator is not None:
            params["authenticator"] = self.authenticator
        if self.token is not None:
            params["token"] = self.token
        return params


class PositAuthenticator(ConnectAuthenticator):
    """Authenticator for Snowflake SDK which supports Posit OAuth integrations on Connect.

    .. deprecated:: 
        Use `ConnectAuthenticator` instead. This class is kept for backward compatibility.

    Examples
    --------
    ```python
    import os
    import snowflake.connector
    from posit.connect.external.snowflake import PositAuthenticator

    # Get session token from Connect headers (this example assumes you have access to them)
    # In a real app, you'd get this from your framework's request context
    session_token = request.headers.get("Posit-Connect-User-Session-Token")  # Example
    auth = PositAuthenticator(
        local_authenticator="EXTERNALBROWSER", 
        user_session_token=session_token
    )

    con = snowflake.connector.connect(
        account=os.getenv("SNOWFLAKE_ACCOUNT"),
        warehouse=os.getenv("SNOWFLAKE_WAREHOUSE"),
        database=os.getenv("SNOWFLAKE_DATABASE"),
        schema=os.getenv("SNOWFLAKE_SCHEMA"),
        authenticator=auth.authenticator,
        token=auth.token,
    )

    cursor = con.cursor()
    cursor.execute("SELECT CURRENT_USER()")
    result = cursor.fetchone()
    print(f"Connected as: {result[0]}")
    ```
    """

    def __init__(
        self,
        local_authenticator: Optional[str] = None,
        client: Optional[Client] = None,
        user_session_token: Optional[str] = None,
        audience: Optional[str] = None,
    ):
        import warnings
        warnings.warn(
            "PositAuthenticator is deprecated. Use ConnectAuthenticator instead.",
            DeprecationWarning,
            stacklevel=2
        )
        # For backward compatibility, if user_session_token is None, 
        # require it for this deprecated class
        if user_session_token is None and not is_local():
            raise ValueError("The user-session-token is required for viewer authentication.")
        
        super().__init__(
            client=client,
            user_session_token=user_session_token,
            audience=audience,
            local_authenticator=local_authenticator,
        )


def snowflake_config(
    posit_default_authenticator: Optional[Union[Dict[str, Any], Any]] = None,
    posit_workbench_authenticator: Optional[Any] = None,
    posit_connect_authenticator: Optional[Any] = None,
    **kwargs: Any,
) -> Dict[str, Any]:
    """A helper to aid with constructing a valid Snowflake connection configuration.

    The returned dictionary is configured with authentication parameters that should be compatible 
    with the current execution environment. This is useful when authoring content that needs to run 
    in multiple environments without changing code. This function allows you to mix-and-match 
    Snowflake authentication strategies.

    For example, content executing on a developer laptop can use external browser authentication, 
    while in Workbench the same content can use Workbench-managed credentials, and in Connect 
    the content uses OAuth integration with user session tokens.

    Parameters
    ----------
    posit_default_authenticator : Dict[str, Any] or authenticator object, optional
        The default authentication configuration to use when neither Posit Connect nor 
        Posit Workbench are detected. Can be a dictionary of connection parameters or 
        an authenticator object with get_connection_params() method.
    posit_workbench_authenticator : WorkbenchAuthenticator or similar, optional  
        The authenticator to use when Posit Workbench is detected. Should have 
        get_connection_params() method.
    posit_connect_authenticator : ConnectAuthenticator or similar, optional
        The authenticator to use when Posit Connect is detected. Should have 
        get_connection_params() method.
    kwargs : Dict[str, Any], optional
        Additional keyword arguments. These are passed through to the final connection
        configuration and can include parameters like account, warehouse, database, schema, etc.

    Returns
    -------
    Dict[str, Any]
        Dictionary containing connection parameters suitable for snowflake.connector.connect()

    See Also
    --------
    * https://docs.posit.co/connect/admin/integrations/oauth-integrations/snowflake/
    * https://docs.posit.co/ide/server-pro/admin/integration/snowflake.html

    Examples
    --------
    This example shows how to construct a Snowflake configuration that is compatible with:
    - External browser authentication for local development
    - Workbench-managed credentials in Posit Workbench  
    - Viewer OAuth integration authentication in Posit Connect

    ```python
    import os
    import snowflake.connector
    from posit.connect.external.snowflake import ConnectAuthenticator, snowflake_config
    from posit.workbench.external.snowflake import WorkbenchAuthenticator

    def get_connection():
        # Get session token from Connect headers (this example assumes you have access to them)
        # In a real app, you'd get this from your framework's request context  
        session_token = request.headers.get("Posit-Connect-User-Session-Token")  # Example
        config = snowflake_config(
            posit_default_authenticator={"authenticator": "EXTERNALBROWSER"},
            posit_workbench_authenticator=WorkbenchAuthenticator(),
            posit_connect_authenticator=ConnectAuthenticator(user_session_token=session_token),
            account=os.getenv("SNOWFLAKE_ACCOUNT"),
            warehouse=os.getenv("SNOWFLAKE_WAREHOUSE"),
            database=os.getenv("SNOWFLAKE_DATABASE"),
            schema=os.getenv("SNOWFLAKE_SCHEMA")
        )
        return snowflake.connector.connect(**config)

    # Use the connection
    con = get_connection()
    cursor = con.cursor()
    cursor.execute("SELECT CURRENT_USER()")
    result = cursor.fetchone()
    print(f"Connected as: {result[0]}")
    ```

    This example shows Service Account authentication in Connect:

    ```python
    import os
    import snowflake.connector
    from posit.connect.external.snowflake import ConnectAuthenticator, snowflake_config
    from posit.workbench.external.snowflake import WorkbenchAuthenticator

    config = snowflake_config(
        posit_default_authenticator={"authenticator": "EXTERNALBROWSER"},
        posit_workbench_authenticator=WorkbenchAuthenticator(),
        posit_connect_authenticator=ConnectAuthenticator(),  # No user_session_token = Service Account
        account=os.getenv("SNOWFLAKE_ACCOUNT"),
        warehouse=os.getenv("SNOWFLAKE_WAREHOUSE"),
        database=os.getenv("SNOWFLAKE_DATABASE"), 
        schema=os.getenv("SNOWFLAKE_SCHEMA")
    )
    
    con = snowflake.connector.connect(**config)
    ```
    """
    auth_params = {}
    final_config = kwargs.copy()

    if is_connect():
        logger.info("Using Posit Connect Snowflake authentication")
        if posit_connect_authenticator is not None:
            if hasattr(posit_connect_authenticator, 'get_connection_params'):
                auth_params = posit_connect_authenticator.get_connection_params()
            elif hasattr(posit_connect_authenticator, 'authenticator') and hasattr(posit_connect_authenticator, 'token'):
                # Handle legacy authenticator objects
                auth_params = {
                    'authenticator': posit_connect_authenticator.authenticator,
                    'token': posit_connect_authenticator.token
                }
                auth_params = {k: v for k, v in auth_params.items() if v is not None}
            else:
                raise ValueError("posit_connect_authenticator must have get_connection_params() method or authenticator/token properties")
        else:
            # Default to ConnectAuthenticator with no user session token (Service Account)
            default_auth = ConnectAuthenticator()
            auth_params = default_auth.get_connection_params()
    elif is_workbench():
        logger.info("Using Posit Workbench Snowflake authentication")
        if posit_workbench_authenticator is not None:
            if hasattr(posit_workbench_authenticator, 'get_connection_params'):
                auth_params = posit_workbench_authenticator.get_connection_params()
            else:
                raise ValueError("posit_workbench_authenticator must have get_connection_params() method")
        else:
            # Try to import and use default WorkbenchAuthenticator
            try:
                from ...workbench.external.snowflake import WorkbenchAuthenticator
                default_auth = WorkbenchAuthenticator()
                auth_params = default_auth.get_connection_params()
            except ImportError:
                raise ValueError("posit_workbench_authenticator is required when running on Workbench")
    else:
        logger.info("Using default Snowflake authentication (local environment)")
        if posit_default_authenticator is not None:
            if isinstance(posit_default_authenticator, dict):
                auth_params = posit_default_authenticator.copy()
            elif hasattr(posit_default_authenticator, 'get_connection_params'):
                auth_params = posit_default_authenticator.get_connection_params()
            else:
                raise ValueError("posit_default_authenticator must be a dict or have get_connection_params() method")
        else:
            # No default authenticator specified for local environment
            auth_params = {}

    # Merge auth parameters with the base configuration
    # Auth parameters take precedence over kwargs
    final_config.update(auth_params)
    
    return final_config
