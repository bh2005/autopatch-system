"""Optional LDAP / Active Directory authentication.

Requires: ldap3 (pip install ldap3)
If ldap3 is not installed, all calls return (LDAPResult.DISABLED, None).

Non-sensitive settings (url, base_dn, filters, groups) come from the DB Settings
table so admins can change them without touching the server.
The bind password is read from the environment via app.config (LDAP_BIND_PASSWORD).
"""

import logging
from enum import Enum

log = logging.getLogger(__name__)

try:
    from ldap3 import (
        ALL,
        Connection,
        Server,
    )
    from ldap3.core.exceptions import (
        LDAPBindError,
        LDAPException,
        LDAPSocketOpenError,
    )

    _HAS_LDAP3 = True
except ImportError:
    _HAS_LDAP3 = False


class LDAPResult(str, Enum):
    SUCCESS = "success"
    WRONG_PASSWORD = "wrong_password"
    NOT_FOUND = "not_found"
    UNAVAILABLE = "unavailable"
    DISABLED = "disabled"


def authenticate(
    username: str,
    password: str,
    settings: dict,
) -> tuple["LDAPResult", dict | None]:
    """Authenticate username/password against LDAP.

    settings dict keys (all from DB Settings table + config):
      ldap_enabled, ldap_url, ldap_bind_dn, ldap_bind_password,
      ldap_base_dn, ldap_user_filter, ldap_default_role,
      ldap_admin_group, ldap_user_group

    Returns:
      (SUCCESS, user_dict)         — authenticated; user_dict has username/full_name/role
      (WRONG_PASSWORD, None)       — user found in LDAP but password wrong
      (NOT_FOUND, None)            — user not found in LDAP directory
      (UNAVAILABLE, None)          — LDAP server unreachable / error
      (DISABLED, None)             — LDAP is not enabled or ldap3 not installed
    """
    if not _HAS_LDAP3:
        return LDAPResult.DISABLED, None

    enabled = settings.get("ldap_enabled", "false").strip().lower()
    if enabled not in ("1", "true", "yes"):
        return LDAPResult.DISABLED, None

    ldap_url = settings.get("ldap_url", "").strip()
    if not ldap_url:
        return LDAPResult.DISABLED, None

    bind_dn = settings.get("ldap_bind_dn", "").strip()
    bind_pw = settings.get("ldap_bind_password", "").strip()
    base_dn = settings.get("ldap_base_dn", "").strip()
    filter_tpl = settings.get("ldap_user_filter", "(sAMAccountName={username})").strip()
    user_filter = filter_tpl.format(username=_escape(username))

    try:
        server = Server(ldap_url, get_info=ALL, connect_timeout=5)

        # Step 1: bind with service account to find the user's DN
        with Connection(server, bind_dn, bind_pw, raise_exceptions=True, receive_timeout=10) as search_conn:
            search_conn.bind()
            search_conn.search(
                base_dn,
                user_filter,
                attributes=["displayName", "mail", "memberOf", "userAccountControl"],
            )
            if not search_conn.entries:
                return LDAPResult.NOT_FOUND, None

            entry = search_conn.entries[0]
            user_dn = str(entry.entry_dn)

            # AD: check ACCOUNTDISABLE flag (bit 1 of userAccountControl)
            uac = _int_attr(entry, "userAccountControl")
            if uac & 0x2:
                log.warning("ldap: account disabled for user=%s", username)
                return LDAPResult.WRONG_PASSWORD, None

        # Step 2: bind as the user to verify password
        try:
            with Connection(server, user_dn, password, raise_exceptions=True, receive_timeout=10) as user_conn:
                user_conn.bind()
        except LDAPBindError:
            return LDAPResult.WRONG_PASSWORD, None

        # Re-use attributes from search_conn entry (password was just verified)
        groups = _str_list(entry, "memberOf")
        role = _map_role(groups, settings)

        return LDAPResult.SUCCESS, {
            "username": username,
            "full_name": _str_attr(entry, "displayName") or username,
            "email": _str_attr(entry, "mail") or "",
            "role": role,
        }

    except (LDAPSocketOpenError, LDAPException, OSError) as exc:
        log.warning("ldap: connection error for user=%s: %s", username, exc)
        return LDAPResult.UNAVAILABLE, None


# ── helpers ────────────────────────────────────────────────────────────────────


def _escape(s: str) -> str:
    """Basic LDAP filter escaping per RFC 4515."""
    return (
        s.replace("\\", "\\5c").replace("*", "\\2a").replace("(", "\\28").replace(")", "\\29").replace("\x00", "\\00")
    )


def _str_attr(entry, name: str) -> str:
    try:
        v = getattr(entry, name)
        return str(v.value) if v.value else ""
    except Exception:
        return ""


def _int_attr(entry, name: str) -> int:
    try:
        v = getattr(entry, name)
        return int(v.value or 0)
    except Exception:
        return 0


def _str_list(entry, name: str) -> list[str]:
    try:
        v = getattr(entry, name)
        return [str(x) for x in (v.values if hasattr(v, "values") else [])]
    except Exception:
        return []


def _map_role(groups: list[str], settings: dict) -> str:
    admin_group = settings.get("ldap_admin_group", "").strip()
    user_group = settings.get("ldap_user_group", "").strip()
    default = settings.get("ldap_default_role", "viewer").strip()

    if admin_group and any(admin_group.lower() in g.lower() for g in groups):
        return "admin"
    if user_group and any(user_group.lower() in g.lower() for g in groups):
        return "user"
    return default if default in ("admin", "user", "viewer") else "viewer"
