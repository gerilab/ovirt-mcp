"""System connectivity and health data models."""

from pydantic import BaseModel, Field


class SystemStatus(BaseModel):
    """Typed status payload returned by ``ovirt_test_connection``."""

    status: str = Field(description="Connection status reported by the Engine (e.g. 'connected').")
    product_name: str = Field(description="Product display name returned by the Engine API.")
    version: str = Field(description="Full product version string reported by the Engine.")
    url: str = Field(description="Sanitized Engine REST API URL without embedded credentials.")
    username: str = Field(description="Configured Engine API username.")
