"""Workflow permission and domain restriction schemas."""

import re

from pydantic import BaseModel, ConfigDict, Field, field_validator

_DOMAIN_RE = re.compile(r"^(localhost|[a-zA-Z0-9.-]+)$")


class PermissionPolicy(BaseModel):
    """Safety boundaries controlling where and how a workflow may execute."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    allowed_domains: list[str] = Field(min_length=1, max_length=50)
    allow_external_navigation: bool = False
    require_consequential_action_approval: bool = True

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
