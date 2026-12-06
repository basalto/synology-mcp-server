"""Configuration management for the Synology MCP Server using Pydantic Settings."""

from basalto_mcp import MCPBaseSettings
from pydantic import BaseModel, Field


class NasTarget(BaseModel):
    """One NAS the server talks to: its DSM URL and the account to log in with."""

    url: str = Field(description="DSM base URL (scheme://host:port, no trailing slash)")
    username: str = ""
    # Kept out of repr, so a logged target never shows it.
    password: str = Field(default="", repr=False)
    auth_version: str = "6"


class Settings(MCPBaseSettings):
    """Application settings loaded from environment variables and .env file.

    Inherits ``.env`` loading, case-insensitivity, and the optional
    ``mcp_auth_token`` (``MCP_AUTH_TOKEN``) from :class:`MCPBaseSettings`.
    """

    synology_name: str = Field(
        default="nas3",
        description="Name of the NAS that SYNOLOGY_URL/USERNAME/PASSWORD describe: the default for every tool",
        validation_alias="SYNOLOGY_NAME",
    )

    synology_targets: dict[str, NasTarget] = Field(
        default_factory=dict,
        description=(
            "More NAS, by name, as JSON: "
            '{"nas2": {"url": "http://192.168.1.92:5000", "username": "...", "password": "..."}}. '
            "Every tool takes a `nas` argument naming one; without it, the default (SYNOLOGY_NAME)."
        ),
        validation_alias="SYNOLOGY_TARGETS",
    )

    synology_url: str = Field(
        default="http://192.168.1.93:5000",
        description="Synology DSM base URL (scheme://host:port, no trailing slash)",
        validation_alias="SYNOLOGY_URL",
    )

    synology_username: str = Field(
        default="",
        description="DSM account username (a dedicated least-privilege account is recommended)",
        validation_alias="SYNOLOGY_USERNAME",
    )

    synology_password: str = Field(
        default="",
        description="DSM account password",
        validation_alias="SYNOLOGY_PASSWORD",
    )

    synology_auth_version: str = Field(
        default="6",
        description="SYNO.API.Auth version to use for login (6 is stable across DSM 6.2+ / 7.x)",
        validation_alias="SYNOLOGY_AUTH_VERSION",
    )

    allow_write: bool = Field(
        default=False,
        description=(
            "Enable destructive/write tools (DNS record create/delete, etc.). "
            "Defaults to False (read-only). Set SYNOLOGY_ALLOW_WRITE=true to enable."
        ),
        validation_alias="SYNOLOGY_ALLOW_WRITE",
    )

    request_timeout: float = Field(
        default=15.0,
        description="HTTP request timeout in seconds",
        validation_alias="SYNOLOGY_REQUEST_TIMEOUT",
    )

    log_level: str = Field(
        default="INFO",
        description="Log level (DEBUG, INFO, WARNING, ERROR)",
        validation_alias="SYNOLOGY_LOG_LEVEL",
    )

    @property
    def default_nas(self) -> str:
        """The NAS a tool talks to when it is given none."""
        return self.synology_name

    def nas_targets(self) -> dict[str, NasTarget]:
        """Every NAS by name: the default (the flat SYNOLOGY_* variables) first, then SYNOLOGY_TARGETS."""
        if self.synology_name in self.synology_targets:
            raise ValueError(
                f"SYNOLOGY_TARGETS names {self.synology_name!r}, the default NAS (SYNOLOGY_NAME): "
                "describe it with SYNOLOGY_URL/USERNAME/PASSWORD instead"
            )
        default = NasTarget(
            url=self.synology_url,
            username=self.synology_username,
            password=self.synology_password,
            auth_version=self.synology_auth_version,
        )
        return {self.synology_name: default, **self.synology_targets}
