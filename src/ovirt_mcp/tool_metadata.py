"""Tool classification, human-readable titles, profile filtering, progress context, and MCP ToolAnnotations."""

import contextlib
import logging
import time
from collections.abc import Callable
from contextvars import ContextVar
from typing import Any, TypeVar

import anyio
from mcp.types import ToolAnnotations

from ovirt_mcp.client.exceptions import OvirtMCPError

_T = TypeVar("_T")

_current_mcp_context: ContextVar[Any | None] = ContextVar("ovirt_mcp_context", default=None)


def set_current_mcp_context(context: Any | None) -> Any:
    """Bind the active MCP request context for progress reporting inside worker threads."""
    return _current_mcp_context.set(context)


def reset_current_mcp_context(token: Any) -> None:
    """Restore the previous MCP request context."""
    _current_mcp_context.reset(token)


def report_tool_progress(
    progress: float,
    total: float | None = 100.0,
    message: str | None = None,
) -> None:
    """Best-effort MCP progress notification from synchronous worker threads."""
    ctx = _current_mcp_context.get()
    if ctx is None:
        return
    with contextlib.suppress(Exception):
        anyio.from_thread.run(ctx.report_progress, progress, total, message)


READ_ONLY_TOOLS: frozenset[str] = frozenset(
    {
        "ovirt_affinity_label_list",
        "ovirt_cluster_affinity_group_get",
        "ovirt_cluster_affinity_group_list",
        "ovirt_cluster_get",
        "ovirt_cluster_list",
        "ovirt_datacenter_get",
        "ovirt_datacenter_list",
        "ovirt_disk_get",
        "ovirt_disk_list",
        "ovirt_host_device_list",
        "ovirt_host_events",
        "ovirt_host_fence_agent_list",
        "ovirt_host_fence_test",
        "ovirt_host_get",
        "ovirt_host_iscsi_discover",
        "ovirt_host_label_list",
        "ovirt_host_list",
        "ovirt_host_network_attachment_list",
        "ovirt_host_nic_list",
        "ovirt_host_numa_list",
        "ovirt_host_stats",
        "ovirt_host_storage_list",
        "ovirt_host_upgrade_check",
        "ovirt_job_get",
        "ovirt_job_list",
        "ovirt_network_get",
        "ovirt_network_list",
        "ovirt_network_profile_list",
        "ovirt_permission_list",
        "ovirt_quota_get",
        "ovirt_quota_list",
        "ovirt_role_list",
        "ovirt_scheduling_policy_get",
        "ovirt_scheduling_policy_list",
        "ovirt_storage_domain_get",
        "ovirt_storage_domain_list",
        "ovirt_storage_domain_unregistered_vms_list",
        "ovirt_storage_iso_list",
        "ovirt_system_events",
        "ovirt_tag_list",
        "ovirt_template_get",
        "ovirt_template_list",
        "ovirt_test_connection",
        "ovirt_user_get",
        "ovirt_user_list",
        "ovirt_user_tag_list",
        "ovirt_vm_backup_get",
        "ovirt_vm_backup_list",
        "ovirt_vm_cdrom_list",
        "ovirt_vm_checkpoint_get",
        "ovirt_vm_checkpoint_list",
        "ovirt_vm_console_file",
        "ovirt_vm_events",
        "ovirt_vm_get",
        "ovirt_vm_graphics_consoles",
        "ovirt_vm_host_device_list",
        "ovirt_vm_initialization_get",
        "ovirt_vm_label_list",
        "ovirt_vm_list",
        "ovirt_vm_nic_list",
        "ovirt_vm_pool_get",
        "ovirt_vm_pool_list",
        "ovirt_vm_snapshot_list",
        "ovirt_vm_ticket",
        "ovirt_vm_watchdog_list",
    }
)

_ACRONYM_MAP: dict[str, str] = {
    "ovirt": "oVirt",
    "vm": "VM",
    "vms": "VMs",
    "iso": "ISO",
    "isos": "ISOs",
    "nic": "NIC",
    "vnic": "vNIC",
    "iscsi": "iSCSI",
    "nfs": "NFS",
    "numa": "NUMA",
    "ovf": "OVF",
    "spm": "SPM",
    "lun": "LUN",
    "luns": "LUNs",
    "cdrom": "CD-ROM",
    "cpu": "CPU",
    "id": "ID",
    "sd": "Storage Domain",
}

_NON_DESTRUCTIVE_MUTATING_TOOLS: frozenset[str] = frozenset(
    {
        "ovirt_affinity_label_create",
        "ovirt_cluster_affinity_group_create",
        "ovirt_cluster_create",
        "ovirt_cluster_sync_all_networks",
        "ovirt_datacenter_create",
        "ovirt_disk_attach",
        "ovirt_disk_copy",
        "ovirt_disk_create",
        "ovirt_disk_export",
        "ovirt_disk_lun_refresh",
        "ovirt_host_activate",
        "ovirt_host_approve",
        "ovirt_host_commit_net_config",
        "ovirt_host_create",
        "ovirt_host_enroll_certificate",
        "ovirt_host_fence_agent_create",
        "ovirt_host_iscsi_login",
        "ovirt_host_label_assign",
        "ovirt_host_refresh",
        "ovirt_host_start",
        "ovirt_host_sync_all_networks",
        "ovirt_host_tag_assign",
        "ovirt_network_create",
        "ovirt_permission_add",
        "ovirt_quota_create",
        "ovirt_role_add",
        "ovirt_storage_domain_activate",
        "ovirt_storage_domain_attach",
        "ovirt_storage_domain_create_nfs",
        "ovirt_storage_domain_refresh_luns",
        "ovirt_storage_domain_unregistered_vm_register",
        "ovirt_storage_domain_update_ovf_store",
        "ovirt_tag_create",
        "ovirt_template_create_from_vm",
        "ovirt_template_export",
        "ovirt_user_add",
        "ovirt_user_tag_assign",
        "ovirt_vm_auto_pin",
        "ovirt_vm_backup_finalize",
        "ovirt_vm_backup_start",
        "ovirt_vm_clone",
        "ovirt_vm_create",
        "ovirt_vm_export",
        "ovirt_vm_freeze_filesystems",
        "ovirt_vm_host_device_attach",
        "ovirt_vm_import",
        "ovirt_vm_iso_attach",
        "ovirt_vm_label_assign",
        "ovirt_vm_nic_add",
        "ovirt_vm_pin",
        "ovirt_vm_pool_allocate_vm",
        "ovirt_vm_pool_create",
        "ovirt_vm_snapshot_clone",
        "ovirt_vm_snapshot_create",
        "ovirt_vm_snapshot_preview",
        "ovirt_vm_start",
        "ovirt_vm_tag_assign",
        "ovirt_vm_thaw_filesystems",
        "ovirt_vm_watchdog_add",
    }
)

_IDEMPOTENT_MUTATING_TOOLS: frozenset[str] = frozenset(
    {
        "ovirt_cluster_affinity_group_update",
        "ovirt_cluster_reset_emulated_machine",
        "ovirt_cluster_sync_all_networks",
        "ovirt_cluster_update",
        "ovirt_datacenter_update",
        "ovirt_disk_lun_refresh",
        "ovirt_disk_update",
        "ovirt_host_activate",
        "ovirt_host_approve",
        "ovirt_host_commit_net_config",
        "ovirt_host_enroll_certificate",
        "ovirt_host_force_select_spm",
        "ovirt_host_label_assign",
        "ovirt_host_label_unassign",
        "ovirt_host_maintenance",
        "ovirt_host_network_sync",
        "ovirt_host_power_management_update",
        "ovirt_host_refresh",
        "ovirt_host_start",
        "ovirt_host_stop",
        "ovirt_host_sync_all_networks",
        "ovirt_host_tag_assign",
        "ovirt_host_tag_unassign",
        "ovirt_host_update",
        "ovirt_network_update",
        "ovirt_storage_domain_activate",
        "ovirt_storage_domain_attach",
        "ovirt_storage_domain_maintenance",
        "ovirt_storage_domain_refresh_luns",
        "ovirt_storage_domain_update",
        "ovirt_storage_domain_update_ovf_store",
        "ovirt_template_update",
        "ovirt_user_tag_assign",
        "ovirt_user_tag_unassign",
        "ovirt_vm_auto_pin",
        "ovirt_vm_cancel_migration",
        "ovirt_vm_freeze_filesystems",
        "ovirt_vm_initialization_set",
        "ovirt_vm_iso_attach",
        "ovirt_vm_iso_eject",
        "ovirt_vm_label_assign",
        "ovirt_vm_label_unassign",
        "ovirt_vm_pin",
        "ovirt_vm_pool_update",
        "ovirt_vm_shutdown",
        "ovirt_vm_start",
        "ovirt_vm_stop",
        "ovirt_vm_suspend",
        "ovirt_vm_tag_assign",
        "ovirt_vm_tag_unassign",
        "ovirt_vm_thaw_filesystems",
        "ovirt_vm_unpin",
        "ovirt_vm_update",
    }
)


def build_tool_title(tool_name: str) -> str:
    """Convert a snake_case tool identifier into a human-readable MCP title."""
    parts = tool_name.split("_")
    formatted: list[str] = []
    for part in parts:
        lower = part.lower()
        if lower in _ACRONYM_MAP:
            formatted.append(_ACRONYM_MAP[lower])
        else:
            formatted.append(part.capitalize())
    return " ".join(formatted)


def build_tool_annotations(tool_name: str, title: str | None = None) -> ToolAnnotations:
    """Build standard MCP ToolAnnotations for a given oVirt tool name."""
    resolved_title = title or build_tool_title(tool_name)
    if tool_name in READ_ONLY_TOOLS:
        return ToolAnnotations(
            title=resolved_title,
            read_only_hint=True,
            destructive_hint=False,
            idempotent_hint=True,
            open_world_hint=True,
        )

    is_destructive = tool_name not in _NON_DESTRUCTIVE_MUTATING_TOOLS
    is_idempotent = tool_name in _IDEMPOTENT_MUTATING_TOOLS
    return ToolAnnotations(
        title=resolved_title,
        read_only_hint=False,
        destructive_hint=is_destructive,
        idempotent_hint=is_idempotent,
        open_world_hint=True,
    )


CORE_TOOLS: frozenset[str] = frozenset(
    {
        "ovirt_test_connection",
        "ovirt_system_events",
        "ovirt_job_list",
        "ovirt_job_get",
        # VMs & Snapshots
        "ovirt_vm_list",
        "ovirt_vm_get",
        "ovirt_vm_events",
        "ovirt_vm_start",
        "ovirt_vm_stop",
        "ovirt_vm_shutdown",
        "ovirt_vm_reboot",
        "ovirt_vm_create",
        "ovirt_vm_update",
        "ovirt_vm_delete",
        "ovirt_vm_migrate",
        "ovirt_vm_snapshot_list",
        "ovirt_vm_snapshot_create",
        "ovirt_vm_snapshot_restore",
        "ovirt_vm_snapshot_delete",
        # Disks & Media
        "ovirt_disk_list",
        "ovirt_disk_get",
        "ovirt_disk_create",
        "ovirt_disk_attach",
        "ovirt_disk_detach",
        "ovirt_disk_resize",
        "ovirt_disk_delete",
        "ovirt_storage_iso_list",
        "ovirt_vm_iso_attach",
        "ovirt_vm_iso_eject",
        # Hosts
        "ovirt_host_list",
        "ovirt_host_get",
        "ovirt_host_stats",
        "ovirt_host_events",
        "ovirt_host_maintenance",
        "ovirt_host_activate",
        "ovirt_host_fence_test",
        "ovirt_host_fence_agent_list",
        "ovirt_host_power_management_update",
        # Clusters & Data Centers & Policies
        "ovirt_cluster_list",
        "ovirt_cluster_get",
        "ovirt_cluster_update",
        "ovirt_scheduling_policy_list",
        "ovirt_scheduling_policy_get",
        "ovirt_datacenter_list",
        "ovirt_datacenter_get",
        # Storage Domains
        "ovirt_storage_domain_list",
        "ovirt_storage_domain_get",
        # Networks & vNICs
        "ovirt_network_list",
        "ovirt_network_get",
        "ovirt_network_profile_list",
        "ovirt_vm_nic_list",
        "ovirt_vm_nic_add",
        "ovirt_vm_nic_remove",
        # Templates
        "ovirt_template_list",
        "ovirt_template_get",
    }
)

_GROUP_PREFIX_MAP: dict[str, tuple[str, ...]] = {
    "vm": ("ovirt_vm_",),
    "host": ("ovirt_host_",),
    "cluster": ("ovirt_cluster_", "ovirt_scheduling_policy_"),
    "datacenter": ("ovirt_datacenter_",),
    "storage": ("ovirt_storage_",),
    "disk": ("ovirt_disk_",),
    "network": ("ovirt_network_", "ovirt_vm_nic_", "ovirt_host_bond_", "ovirt_host_network_"),
    "template": ("ovirt_template_",),
    "affinity": (
        "ovirt_affinity_",
        "ovirt_cluster_affinity_",
        "ovirt_host_label_",
        "ovirt_vm_label_",
    ),
    "quota": ("ovirt_quota_",),
    "tag": ("ovirt_tag_", "ovirt_vm_tag_", "ovirt_host_tag_", "ovirt_user_tag_"),
    "user": ("ovirt_user_", "ovirt_role_", "ovirt_permission_"),
    "rbac": ("ovirt_user_", "ovirt_role_", "ovirt_permission_"),
    "backup": ("ovirt_vm_backup_", "ovirt_vm_checkpoint_"),
    "pool": ("ovirt_vm_pool_",),
    "event": ("ovirt_system_events", "ovirt_vm_events", "ovirt_host_events"),
    "job": ("ovirt_job_",),
}


def is_tool_enabled(
    tool_name: str,
    profile: str = "full",
    groups: str | None = None,
) -> bool:
    """Return True if a tool should be exposed under the given profile and group filters."""
    normalized_profile = profile.strip().lower()
    if normalized_profile not in ("full", "read-only", "core"):
        raise ValueError(
            f"Invalid MCP tool profile '{profile}'. Expected 'full', 'read-only', or 'core'."
        )

    if normalized_profile == "read-only" and tool_name not in READ_ONLY_TOOLS:
        return False
    if normalized_profile == "core" and tool_name not in CORE_TOOLS:
        return False

    if groups and groups.strip():
        requested_groups = [g.strip().lower() for g in groups.split(",") if g.strip()]
        if tool_name == "ovirt_test_connection":
            return True
        matched = False
        for grp in requested_groups:
            prefixes = _GROUP_PREFIX_MAP.get(grp, (f"ovirt_{grp}_",))
            if any(tool_name.startswith(p) for p in prefixes):
                matched = True
                break
        if not matched:
            return False

    return True


def report_polling_progress(
    start_time: float,
    timeout_seconds: float,
    message: str,
    *,
    completed: bool = False,
) -> None:
    """Report time-bounded polling progress (5%..95% in-flight, 100% on completion)."""
    if completed:
        report_tool_progress(100.0, 100.0, message)
        return
    elapsed = max(0.0, time.time() - start_time)
    ratio = elapsed / max(float(timeout_seconds), 1.0)
    pct = round(min(95.0, max(5.0, ratio * 95.0)), 1)
    report_tool_progress(pct, 100.0, message)


def poll_until(
    timeout_seconds: float,
    interval_seconds: float,
    check_fn: Callable[[float], _T | None],
    progress_message: str | Callable[[], str],
    completion_message: str | None = None,
    *,
    initial_delay_seconds: float = 0.0,
    sleep_before_check: bool = True,
    logger_instance: logging.Logger | None = None,
    poll_error_context: str | None = None,
) -> _T | None:
    """Poll ``check_fn(elapsed_seconds)`` until it returns a non-None result or timeout elapses.

    Emits incremental MCP progress updates (5%..95% in-flight, 100% upon completion) and always
    propagates domain ``OvirtMCPError`` exceptions raised inside ``check_fn``.
    """
    start_time = time.time()
    if initial_delay_seconds > 0:
        time.sleep(initial_delay_seconds)

    while time.time() - start_time < timeout_seconds:
        if sleep_before_check and interval_seconds > 0:
            time.sleep(interval_seconds)

        elapsed = max(0.0, time.time() - start_time)
        try:
            outcome = check_fn(elapsed)
        except OvirtMCPError:
            raise
        except Exception as poll_exc:
            if logger_instance is not None and poll_error_context:
                logger_instance.debug(
                    "Transient poll error during %s: %s", poll_error_context, poll_exc
                )
            outcome = None

        if outcome is not None:
            if completion_message:
                report_polling_progress(
                    start_time, timeout_seconds, completion_message, completed=True
                )
            return outcome

        msg = progress_message() if callable(progress_message) else progress_message
        report_polling_progress(start_time, timeout_seconds, msg)

        if not sleep_before_check and interval_seconds > 0:
            time.sleep(interval_seconds)

    return None
