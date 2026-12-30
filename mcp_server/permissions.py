import os


def read_only():
    """Decided by the server's environment. The model cannot pass or change it.
    Any value other than empty, false or 0 means read-only."""
    return os.getenv("MCP_READ_ONLY", "").strip().lower() not in ("", "false", "0")
