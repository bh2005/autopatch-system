import ipaddress
import re
from typing import (
    Literal,
    Optional,
)

from pydantic import (
    BaseModel,
    Field,
    field_validator,
)

# ── Hosts ──────────────────────────────────────────────────────────────────────

_HOSTNAME_RE = re.compile(
    r"^[a-zA-Z0-9]([a-zA-Z0-9\-]{0,61}[a-zA-Z0-9])?" r"(\.[a-zA-Z0-9]([a-zA-Z0-9\-]{0,61}[a-zA-Z0-9])?)*$"
)
_SSH_USER_RE = re.compile(r"^[a-zA-Z0-9_.\-]+$")


def _validate_hostname(v: str) -> str:
    v = v.strip()
    if not v:
        raise ValueError("Hostname darf nicht leer sein")
    if len(v) > 253:
        raise ValueError("Hostname darf max. 253 Zeichen lang sein")
    if not _HOSTNAME_RE.match(v):
        raise ValueError("Ungültiger Hostname (nur Buchstaben, Ziffern, Bindestrich, Punkt)")
    return v


def _validate_ip(v: str) -> str:
    v = v.strip()
    try:
        ipaddress.ip_address(v)
    except ValueError:
        raise ValueError("Ungültige IP-Adresse (IPv4 oder IPv6 erwartet)")
    return v


def _validate_ssh_user(v: str) -> str:
    v = v.strip()
    if not v:
        raise ValueError("SSH-User darf nicht leer sein")
    if not _SSH_USER_RE.match(v):
        raise ValueError("SSH-User: nur Buchstaben, Ziffern, _, ., - erlaubt")
    return v


class HostCreate(BaseModel):
    hostname: str = Field(min_length=1, max_length=253)
    ip: str
    os_type: Literal["debian", "ubuntu", "suse"]
    os_version: Optional[str] = Field(None, max_length=32)
    ssh_user: str = Field("ansible", min_length=1, max_length=64)
    ssh_port: int = Field(22, ge=1, le=65535)
    group_name: Optional[str] = Field(None, max_length=128)
    enabled: int = Field(1, ge=0, le=1)
    comment: Optional[str] = Field(None, max_length=500)
    host_vars: Optional[dict] = None

    @field_validator("hostname")
    @classmethod
    def chk_hostname(cls, v: str) -> str:
        return _validate_hostname(v)

    @field_validator("ip")
    @classmethod
    def chk_ip(cls, v: str) -> str:
        return _validate_ip(v)

    @field_validator("ssh_user")
    @classmethod
    def chk_ssh_user(cls, v: str) -> str:
        return _validate_ssh_user(v)


class HostUpdate(BaseModel):
    hostname: Optional[str] = Field(None, max_length=253)
    ip: Optional[str] = None
    os_type: Optional[Literal["debian", "ubuntu", "suse"]] = None
    os_version: Optional[str] = Field(None, max_length=32)
    ssh_user: Optional[str] = Field(None, max_length=64)
    ssh_port: Optional[int] = Field(None, ge=1, le=65535)
    group_name: Optional[str] = Field(None, max_length=128)
    enabled: Optional[int] = Field(None, ge=0, le=1)
    comment: Optional[str] = Field(None, max_length=500)
    host_vars: Optional[dict] = None

    @field_validator("hostname")
    @classmethod
    def chk_hostname(cls, v: Optional[str]) -> Optional[str]:
        return _validate_hostname(v) if v is not None else v

    @field_validator("ip")
    @classmethod
    def chk_ip(cls, v: Optional[str]) -> Optional[str]:
        return _validate_ip(v) if v is not None else v

    @field_validator("ssh_user")
    @classmethod
    def chk_ssh_user(cls, v: Optional[str]) -> Optional[str]:
        return _validate_ssh_user(v) if v is not None else v


# ── Jobs ───────────────────────────────────────────────────────────────────────


class JobCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    job_type: Literal["patch", "cve_check", "lynis"] = "patch"
    scan_method: Literal["osv", "trivy"] = "osv"
    target_type: Literal["host", "group", "all"]
    target_value: Optional[str] = Field(None, max_length=256)
    triggered_by: str = Field("manual", max_length=64)
    playbook_id: Optional[int] = None

    @field_validator("name")
    @classmethod
    def chk_name(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Name darf nicht leer sein")
        return v


# ── Settings ───────────────────────────────────────────────────────────────────


class SettingUpdate(BaseModel):
    value: str = Field(max_length=1024)


# ── Auth ───────────────────────────────────────────────────────────────────────


class ChangePasswordRequest(BaseModel):
    old_password: str = Field(min_length=1)
    new_password: str = Field(min_length=8, max_length=128)
