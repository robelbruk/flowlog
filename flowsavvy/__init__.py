"""Python client for the FlowSavvy API (https://my.flowsavvy.app).

Importing this package best-effort loads a local .env so FLOWSAVVY_API_KEY is
available without any extra wiring in scripts.
"""

try:  # optional convenience; scripts work with a plain env var too
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # pragma: no cover - dotenv is a listed dependency
    pass

from .client import FlowSavvyClient, FlowSavvyError

__all__ = ["FlowSavvyClient", "FlowSavvyError"]
