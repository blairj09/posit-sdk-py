"""Snowflake SDK integration.

Snowflake SDK credentials implementations which support interacting with Posit Workbench-managed Snowflake credentials.

Notes
-----
The APIs in this module are provided as a convenience and are subject to breaking changes.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing_extensions import Dict, Optional

try:
    import tomllib
except ImportError:
    # Python < 3.11
    import tomli as tomllib


class WorkbenchAuthenticator:
    """Authenticator for Snowflake SDK which supports Posit Workbench-managed Snowflake credentials.

    This authenticator can be used with the Snowflake Python connector when content is running
    on a Posit Workbench server with Snowflake OAuth integration configured. It reads credentials
    from the Workbench-managed credential files in the SNOWFLAKE_HOME directory.

    If you need to author content that can run in multiple environments (local development,
    Posit Workbench, _and_ Posit Connect), consider using the
    `posit.connect.external.snowflake.snowflake_config()` helper function.

    See Also
    --------
    * https://docs.posit.co/ide/server-pro/admin/integration/snowflake.html#workbench-configuration

    Examples
    --------
    This example shows how to authenticate to Snowflake using Posit Workbench-managed credentials.

    ```python
    import os
    import snowflake.connector
    from posit.workbench.external.snowflake import WorkbenchAuthenticator

    auth = WorkbenchAuthenticator()
    
    con = snowflake.connector.connect(
        warehouse=os.getenv("SNOWFLAKE_WAREHOUSE"),
        database=os.getenv("SNOWFLAKE_DATABASE"),
        schema=os.getenv("SNOWFLAKE_SCHEMA"),
        **auth.get_connection_params()
    )
    
    cursor = con.cursor()
    cursor.execute("SELECT CURRENT_USER()")
    result = cursor.fetchone()
    print(f"Connected as: {result[0]}")
    ```
    """

    def __init__(self, connection_name: Optional[str] = None):
        """Initialize the WorkbenchAuthenticator.

        Parameters
        ----------
        connection_name : str, optional
            The name of the connection to use from connections.toml.
            If not provided, uses the default_connection_name from config.toml.
            If no default is configured, defaults to "workbench".
        """
        self._connection_name = connection_name
        self._snowflake_home = os.getenv("SNOWFLAKE_HOME")
        self._connection_params: Optional[Dict[str, str]] = None

    @property
    def _resolved_connection_name(self) -> str:
        """Get the resolved connection name to use."""
        if self._connection_name:
            return self._connection_name

        # Try to read default connection name from config.toml
        if self._snowflake_home:
            config_path = Path(self._snowflake_home) / "config.toml"
            if config_path.exists():
                try:
                    with open(config_path, "rb") as f:
                        config = tomllib.load(f)
                        return config.get("default_connection_name", "workbench")
                except Exception:
                    # If we can't read the config, fall back to default
                    pass

        return "workbench"

    def _load_connection_params(self) -> Dict[str, str]:
        """Load connection parameters from Workbench credential files."""
        if self._connection_params is not None:
            return self._connection_params

        if not self._snowflake_home:
            raise ValueError(
                "SNOWFLAKE_HOME environment variable is not set. "
                "WorkbenchAuthenticator requires Workbench-managed Snowflake credentials."
            )

        connections_path = Path(self._snowflake_home) / "connections.toml"
        if not connections_path.exists():
            raise FileNotFoundError(
                f"Connections file not found: {connections_path}. "
                "Ensure Snowflake OAuth integration is properly configured in Workbench."
            )

        try:
            with open(connections_path, "rb") as f:
                connections = tomllib.load(f)
        except Exception as e:
            raise ValueError(f"Failed to parse connections file: {e}")

        connection_name = self._resolved_connection_name
        if connection_name not in connections:
            available = list(connections.keys())
            raise ValueError(
                f"Connection '{connection_name}' not found in connections file. "
                f"Available connections: {available}"
            )

        self._connection_params = connections[connection_name]
        return self._connection_params

    @property
    def authenticator(self) -> str:
        """Get the authenticator type for Snowflake connection."""
        params = self._load_connection_params()
        return params.get("authenticator", "oauth")

    @property
    def token(self) -> Optional[str]:
        """Get the OAuth token for Snowflake connection."""
        params = self._load_connection_params()
        return params.get("token")

    @property
    def account(self) -> Optional[str]:
        """Get the Snowflake account identifier."""
        params = self._load_connection_params()
        return params.get("account")

    def get_connection_params(self) -> Dict[str, str]:
        """Get all connection parameters as a dictionary suitable for snowflake.connector.connect().

        Returns
        -------
        Dict[str, str]
            Dictionary containing connection parameters like account, authenticator, token, etc.
            Can be unpacked into snowflake.connector.connect() using **kwargs.
        """
        params = self._load_connection_params().copy()
        # Remove any None values
        return {k: v for k, v in params.items() if v is not None}