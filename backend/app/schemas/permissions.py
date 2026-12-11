"""Workflow permission and domain restriction schemas."""

import re
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

_DOMAIN_RE = re.compile(r"^(localhost|[a-zA-Z0-9.-]+)$")


class PermissionPolicy(BaseModel):
    """Safety boundaries controlling where and how a workflow may execute."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    allowed_domains: list[str] = Field(default_factory=list, max_length=50)
    allowed_origins: list[str] = Field(default_factory=list, max_length=50)
    allow_external_navigation: bool = False
    require_consequential_action_approval: bool = True
    allow_data_extraction: bool = True
    approved_extraction_selectors: list[str] = Field(default_factory=list, max_length=50)

    @field_validator("allowed_domains")
    @classmethod
    def validate_domains(cls, domains: list[str]) -> list[str]:
        normalized: list[str] = []
        for domain in domains:
            cleaned = domain.strip().lower()
            if not cleaned:
                raise ValueError("allowed_domains cannot contain empty entries.")
            if "*" in cleaned:
                raise ValueError("Wildcards are not permitted in allowed_domains.")
            if "://" in cleaned or "/" in cleaned:
                raise ValueError(
                    "allowed_domains entries must be hostnames (e.g., 'localhost'), not full URLs."
                )
            host_only = cleaned.split(":")[0]
            if not _DOMAIN_RE.match(host_only):
                raise ValueError(f"Invalid domain entry: '{domain}'.")
            normalized.append(cleaned)
        return normalized

    @field_validator("allowed_origins")
    @classmethod
    def validate_origins(cls, origins: list[str]) -> list[str]:
        normalized: list[str] = []
        for origin in origins:
            cleaned = origin.strip()
            if "*" in cleaned:
                raise ValueError("Wildcards are not permitted in allowed_origins.")
            parsed = urlparse(cleaned)
            if parsed.scheme not in ("http", "https") or not parsed.netloc:
                raise ValueError(f"Invalid allowed_origins URL: '{origin}'.")
            host = (parsed.hostname or "").lower()
            port = parsed.port
            if port and not (
                (parsed.scheme == "http" and port == 80)
                or (parsed.scheme == "https" and port == 443)
            ):
                normalized.append(f"{parsed.scheme.lower()}://{host}:{port}")
            else:
                normalized.append(f"{parsed.scheme.lower()}://{host}")
        return normalized

    @model_validator(mode="after")
    def ensure_at_least_one_scope(self) -> "PermissionPolicy":
        if not self.allowed_domains and not self.allowed_origins:
            raise ValueError(
                "PermissionPolicy requires at least one entry in allowed_domains or allowed_origins."
            )
        if not self.allowed_domains and self.allowed_origins:
            derived: list[str] = []
            for origin in self.allowed_origins:
                parsed = urlparse(origin)
                if parsed.hostname:
                    host = parsed.hostname.lower()
                    if host not in derived:
                        derived.append(host)
            self.allowed_domains = derived
        return self
