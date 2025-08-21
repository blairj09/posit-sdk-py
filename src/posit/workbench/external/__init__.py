"""External integrations.

Notes
-----
The APIs in this module are provided as a convenience and are subject to breaking changes.
"""

# Import modules conditionally to avoid forcing dependencies
__all__ = []

try:
    from . import databricks
    __all__.append("databricks")
except ImportError:
    pass

try:
    from . import snowflake
    __all__.append("snowflake")
except ImportError:
    pass
