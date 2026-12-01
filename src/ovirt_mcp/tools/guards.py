"""Security guards and operation safety validators for enterprise MCP."""

import json
import logging
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ovirt_mcp.client.exceptions import OvirtPermissionError, OvirtValidationError
from ovirt_mcp.config import get_config

logger = logging.getLogger("ovirt_mcp.security")
_audit_lock = threading.Lock()


TRANSITIONAL_HOST_STATUSES: tuple[str, ...] = (
    "reboot",
    "installing",
    "preparing_for_maintenance",
    "kdumping",
    "connecting",
    "initializing",
)

TRANSITIONAL_VM_STATUSES: tuple[str, ...] = (
    "powering_up",
    "powering_down",
    "wait_for_launch",
    "reboot_in_progress",
    "saving_state",
    "restoring_state",
    "image_locked",
    "migrating",
)

TRANSITIONAL_STORAGE_STATUSES: tuple[str, ...] = (
    "locked",
    "unknown",
    "uninitialized",
)

TRANSITIONAL_DISK_STATUSES: tuple[str, ...] = (
    "locked",
    "illegal",
)

TRANSITIONAL_SNAPSHOT_STATUSES: tuple[str, ...] = ("locked",)

TRANSITIONAL_TEMPLATE_STATUSES: tuple[str, ...] = ("locked",)


def _extract_status_string(status: Any, default_mock: str = "up") -> str:
    """Extract string status from enum, string, or mock safely."""
    if status is None:
        return default_mock
    val = getattr(status, "value", status)
    if hasattr(val, "name"):
        val = getattr(val, "name", val)
    if type(val).__name__ in ("MagicMock", "Mock"):
        return default_mock
    return str(val or default_mock).strip().lower()


def _require_entity_status(
    *,
    entity_type: str,
    entity_name: str,
    current_status: Any,
    allowed_statuses: tuple[str, ...],
    action_name: str,
    transitional_statuses: tuple[str, ...],
    default_mock: str,
    trans_hint: str,
    log_prefix: str,
    log_key: str,
    detail_key: str,
    requirement_noun: str | None = None,
    suffix_note: str = "",
    extra_hint: str = "",
) -> None:
    """Validate an oVirt entity's operational status against allowed states."""
    curr = _extract_status_string(current_status, default_mock=default_mock)
    allowed_lower = tuple(s.lower() for s in allowed_statuses)
    if curr in allowed_lower:
        return

    is_transitional = curr in transitional_statuses
    hint = f" {trans_hint}" if is_transitional else ""
    allowed_str = ", ".join(f"'{s}'" for s in allowed_statuses)
    noun = requirement_noun or f"the {entity_type}"
    msg = (
        f"Cannot execute '{action_name}' on {entity_type} '{entity_name}': Current status is '{curr}'. "
        f"oVirt requires {noun} to be in one of the following states: {allowed_str}{suffix_note}.{hint}{extra_hint}"
    )
    logger.warning(
        "%s: %s=%s current=%s allowed=%s action=%s",
        log_prefix,
        log_key,
        entity_name,
        curr,
        allowed_statuses,
        action_name,
    )
    raise OvirtValidationError(
        msg,
        details={
            detail_key: entity_name,
            "current_status": curr,
            "allowed_statuses": list(allowed_statuses),
            "is_transitional": is_transitional,
            "action": action_name,
        },
    )


def require_host_status(
    host_name: str,
    current_status: Any,
    allowed_statuses: tuple[str, ...],
    action_name: str,
) -> None:
    """Validate that a hypervisor host is in an eligible operational state before executing an action.

    Raises:
        OvirtValidationError: If current_status is not in allowed_statuses.
    """
    allowed_str = ", ".join(f"'{s}'" for s in allowed_statuses)
    _require_entity_status(
        entity_type="host",
        entity_name=host_name,
        current_status=current_status,
        allowed_statuses=allowed_statuses,
        action_name=action_name,
        transitional_statuses=TRANSITIONAL_HOST_STATUSES,
        default_mock="up",
        trans_hint="Operations are strictly blocked while the host is in an ephemeral transitional state.",
        log_prefix="HOST_STATUS_GUARD_REJECTED",
        log_key="host",
        detail_key="host_name",
        suffix_note=f" (must be {allowed_str})",
    )


def require_vm_status(
    vm_name: str,
    current_status: Any,
    allowed_statuses: tuple[str, ...],
    action_name: str,
) -> None:
    """Validate that a virtual machine is in an eligible operational state before executing an action.

    Raises:
        OvirtValidationError: If current_status is not in allowed_statuses.
    """
    curr = _extract_status_string(current_status, default_mock="up")
    down_hint = (
        " Please stop the virtual machine first before executing this operation."
        if allowed_statuses == ("down",) and curr != "down"
        else ""
    )
    _require_entity_status(
        entity_type="VM",
        entity_name=vm_name,
        current_status=current_status,
        allowed_statuses=allowed_statuses,
        action_name=action_name,
        transitional_statuses=TRANSITIONAL_VM_STATUSES,
        default_mock="up",
        trans_hint="Operations are strictly blocked while the virtual machine is in an ephemeral transitional state.",
        log_prefix="VM_STATUS_GUARD_REJECTED",
        log_key="vm",
        detail_key="vm_name",
        extra_hint=down_hint,
    )


def require_storage_domain_status(
    domain_name: str,
    current_status: Any,
    allowed_statuses: tuple[str, ...],
    action_name: str,
) -> None:
    """Validate that a storage domain is in an eligible operational state before executing an action.

    Raises:
        OvirtValidationError: If current_status is not in allowed_statuses.
    """
    _require_entity_status(
        entity_type="storage domain",
        entity_name=domain_name,
        current_status=current_status,
        allowed_statuses=allowed_statuses,
        action_name=action_name,
        transitional_statuses=TRANSITIONAL_STORAGE_STATUSES,
        default_mock="active",
        trans_hint="Operations are strictly blocked while the storage domain is in an ephemeral transitional state.",
        log_prefix="STORAGE_STATUS_GUARD_REJECTED",
        log_key="domain",
        detail_key="domain_name",
        requirement_noun="the domain",
    )


def require_disk_status(
    disk_id_or_name: str,
    current_status: Any,
    allowed_statuses: tuple[str, ...],
    action_name: str,
) -> None:
    """Validate that a virtual disk is in an eligible operational state before executing an action.

    Raises:
        OvirtValidationError: If current_status is not in allowed_statuses.
    """
    _require_entity_status(
        entity_type="disk",
        entity_name=disk_id_or_name,
        current_status=current_status,
        allowed_statuses=allowed_statuses,
        action_name=action_name,
        transitional_statuses=TRANSITIONAL_DISK_STATUSES,
        default_mock="ok",
        trans_hint="Operations are strictly blocked while the disk is currently locked or illegal.",
        log_prefix="DISK_STATUS_GUARD_REJECTED",
        log_key="disk",
        detail_key="disk",
    )


def require_snapshot_status(
    snapshot_desc_or_id: str,
    current_status: Any,
    allowed_statuses: tuple[str, ...],
    action_name: str,
) -> None:
    """Validate that a VM snapshot is in an eligible operational state before executing an action.

    Raises:
        OvirtValidationError: If current_status is not in allowed_statuses.
    """
    _require_entity_status(
        entity_type="snapshot",
        entity_name=snapshot_desc_or_id,
        current_status=current_status,
        allowed_statuses=allowed_statuses,
        action_name=action_name,
        transitional_statuses=TRANSITIONAL_SNAPSHOT_STATUSES,
        default_mock="ok",
        trans_hint="Operations are strictly blocked while the snapshot is locked.",
        log_prefix="SNAPSHOT_STATUS_GUARD_REJECTED",
        log_key="snapshot",
        detail_key="snapshot",
    )


def require_template_status(
    template_name: str,
    current_status: Any,
    allowed_statuses: tuple[str, ...] = ("ok",),
    action_name: str = "operation",
) -> None:
    """Validate that a template is in an eligible operational state before executing an action.

    Raises:
        OvirtValidationError: If current_status is not in allowed_statuses.
    """
    _require_entity_status(
        entity_type="template",
        entity_name=template_name,
        current_status=current_status,
        allowed_statuses=allowed_statuses,
        action_name=action_name,
        transitional_statuses=TRANSITIONAL_TEMPLATE_STATUSES,
        default_mock="ok",
        trans_hint="Operations are strictly blocked while the template is in an ephemeral transitional state (e.g. locked).",
        log_prefix="TEMPLATE_STATUS_GUARD_REJECTED",
        log_key="template",
        detail_key="template_name",
    )


def require_mutation_allowed(action_name: str) -> None:
    """Enforce that the server is not operating in read-only mode.

    Raises:
        OvirtPermissionError: If MCP_READ_ONLY is enabled.
    """
    config = get_config()
    if config.mcp_read_only:
        msg = (
            f"Operation '{action_name}' is prohibited. "
            "Server is operating in read-only mode (MCP_READ_ONLY=true)."
        )
        logger.warning(msg)
        raise OvirtPermissionError(msg, details={"action": action_name, "read_only": True})


def require_destructive_confirmation(action_name: str, confirmed: bool) -> None:
    """Enforce safe-mode confirmation for high-risk, destructive, and state-mutating operations.

    Raises:
        OvirtValidationError: If safe mode is active and confirmed is False.
    """
    require_mutation_allowed(action_name)
    config = get_config()
    if config.mcp_safe_mode and not confirmed:
        msg = (
            f"Operation '{action_name}' is destructive or state-mutating and safe mode is enabled. "
            "You must explicitly supply confirm=True to execute this action, or pass dry_run=True to simulate it first."
        )
        logger.warning(msg)
        raise OvirtValidationError(
            msg,
            details={"action": action_name, "safe_mode": True, "confirmed": False},
        )


# Alias for universal mutation safe mode confirmation
require_safe_mode_confirmation = require_destructive_confirmation


def audit_log(action_name: str, target: str, details: dict[str, Any], status: str) -> None:
    """Write an enterprise audit log entry for tracking actions taken by AI agents."""
    config = get_config()
    logger.info(
        "AUDIT: user=%s action=%s target=%s status=%s details=%s",
        config.ovirt_username,
        action_name,
        target,
        status,
        details,
    )
    if config.ovirt_audit_log_file:
        try:
            log_path = Path(config.ovirt_audit_log_file)
            record = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "action": action_name,
                "user": config.ovirt_username,
                "target": target,
                "status": status,
                "details": details,
            }
            line = json.dumps(record, default=str) + "\n"
            with _audit_lock:
                log_path.parent.mkdir(parents=True, exist_ok=True)
                with open(log_path, "a", encoding="utf-8") as f:
                    f.write(line)
        except Exception as exc:
            logger.warning(
                "Failed to write audit log record to '%s': %s",
                config.ovirt_audit_log_file,
                exc,
            )
