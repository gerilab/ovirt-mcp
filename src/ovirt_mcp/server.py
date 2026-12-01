"""Model Context Protocol (MCP) Server entrypoint for oVirt / OLVM."""

import functools
import inspect
import logging
import sys
from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from ovirt_mcp.client import get_client
from ovirt_mcp.config import get_config
from ovirt_mcp.models.affinity import (
    AffinityGroupInfo,
    AffinityGroupResult,
    AffinityLabelInfo,
    AffinityLabelResult,
    EntityLabelResult,
)
from ovirt_mcp.models.backup import (
    BackupOperationResult,
    VmBackupInfo,
    VmCheckpointInfo,
)
from ovirt_mcp.models.cluster import (
    ClusterDetail,
    ClusterOperationResult,
    ClusterSummary,
    SchedulingPolicyDetail,
    SchedulingPolicySummary,
)
from ovirt_mcp.models.compute import (
    VmConsoleFileInfo,
    VmConsoleTicket,
    VmExportResult,
    VmGraphicsConsoleInfo,
    VmImportResult,
    VmUpdateResult,
)
from ovirt_mcp.models.datacenter import (
    DataCenterDetail,
    DataCenterOperationResult,
    DataCenterSummary,
)
from ovirt_mcp.models.disk import (
    DiskCreateResult,
    DiskDeleteResult,
    DiskDetail,
    DiskOperationResult,
    DiskResizeResult,
    VmDiskAttachmentResult,
)
from ovirt_mcp.models.event import SystemEvent, VmEvent
from ovirt_mcp.models.host import (
    FenceAgentInfo,
    FenceAgentResult,
    HostCreateResult,
    HostDeleteResult,
    HostDetail,
    HostDeviceInfo,
    HostEvent,
    HostFenceTestResult,
    HostInstallResult,
    HostLifecycleResult,
    HostNicInfo,
    HostNumaNodeInfo,
    HostPowerManagementResult,
    HostStats,
    HostSummary,
    HostUpgradeCheckResult,
    HostUpgradeResult,
)
from ovirt_mcp.models.host_network import (
    HostBondResult,
    HostIscsiDiscoverResult,
    HostIscsiLoginResult,
    HostNetworkAttachmentInfo,
    HostNetworkSetupResult,
)
from ovirt_mcp.models.job import (
    JobDetail,
    JobSummary,
)
from ovirt_mcp.models.logical_network import (
    LogicalNetworkDetail,
    LogicalNetworkResult,
    LogicalNetworkSummary,
)
from ovirt_mcp.models.media import (
    IsoFileInfo,
    VmCdromInfo,
    VmCdromResult,
)
from ovirt_mcp.models.network import (
    VmNicDetail,
    VmNicResult,
    VnicProfileInfo,
)
from ovirt_mcp.models.quota import (
    QuotaDetail,
    QuotaResult,
    QuotaSummary,
)
from ovirt_mcp.models.storage import (
    StorageDomainDetail,
    StorageDomainResult,
    StorageDomainSummary,
)
from ovirt_mcp.models.tag import (
    TagAssignmentResult,
    TagResult,
    TagSummary,
)
from ovirt_mcp.models.template import (
    TemplateDetail,
    TemplateResult,
    TemplateSummary,
)
from ovirt_mcp.models.user import (
    PermissionResult,
    PermissionSummary,
    RoleResult,
    RoleSummary,
    UserDetail,
    UserResult,
    UserSummary,
)
from ovirt_mcp.models.vm import (
    VmCloneResult,
    VmCompactDetail,
    VmCreateResult,
    VmDeleteResult,
    VmDetail,
    VmHardwareResult,
    VmHostDeviceInfo,
    VmInitializationInfo,
    VmInitializationResult,
    VmLifecycleResult,
    VmMigrateResult,
    VmPinResult,
    VmSnapshotInfo,
    VmSnapshotResult,
    VmSummary,
    VmWatchdogInfo,
)
from ovirt_mcp.models.vm_pool import (
    VmPoolDetail,
    VmPoolResult,
    VmPoolSummary,
)
from ovirt_mcp.tools.affinity import (
    ovirt_affinity_label_create as create_affinity_label_tool,
)
from ovirt_mcp.tools.affinity import (
    ovirt_affinity_label_delete as delete_affinity_label_tool,
)
from ovirt_mcp.tools.affinity import (
    ovirt_affinity_label_list as list_affinity_labels_tool,
)
from ovirt_mcp.tools.affinity import (
    ovirt_cluster_affinity_group_create as create_cluster_affinity_group_tool,
)
from ovirt_mcp.tools.affinity import (
    ovirt_cluster_affinity_group_delete as delete_cluster_affinity_group_tool,
)
from ovirt_mcp.tools.affinity import (
    ovirt_cluster_affinity_group_get as get_cluster_affinity_group_tool,
)
from ovirt_mcp.tools.affinity import (
    ovirt_cluster_affinity_group_list as list_cluster_affinity_groups_tool,
)
from ovirt_mcp.tools.affinity import (
    ovirt_cluster_affinity_group_update as update_cluster_affinity_group_tool,
)
from ovirt_mcp.tools.affinity import (
    ovirt_host_label_assign as assign_host_label_tool,
)
from ovirt_mcp.tools.affinity import (
    ovirt_host_label_list as list_host_labels_tool,
)
from ovirt_mcp.tools.affinity import (
    ovirt_host_label_unassign as unassign_host_label_tool,
)
from ovirt_mcp.tools.affinity import (
    ovirt_vm_label_assign as assign_vm_label_tool,
)
from ovirt_mcp.tools.affinity import (
    ovirt_vm_label_list as list_vm_labels_tool,
)
from ovirt_mcp.tools.affinity import (
    ovirt_vm_label_unassign as unassign_vm_label_tool,
)
from ovirt_mcp.tools.backups import (
    delete_vm_checkpoint_tool,
    finalize_vm_backup_tool,
    get_vm_backup_tool,
    get_vm_checkpoint_tool,
    list_vm_backups_tool,
    list_vm_checkpoints_tool,
    start_vm_backup_tool,
)
from ovirt_mcp.tools.clusters import (
    create_cluster_tool,
    delete_cluster_tool,
    get_cluster_tool,
    get_scheduling_policy_tool,
    list_clusters_tool,
    list_scheduling_policies_tool,
    reset_cluster_emulated_machine_tool,
    sync_all_cluster_networks_tool,
    update_cluster_tool,
    upgrade_cluster_tool,
)
from ovirt_mcp.tools.compute import (
    get_vm_console_file_tool,
    get_vm_console_ticket_tool,
    list_vm_graphics_consoles_tool,
    update_vm_tool,
)
from ovirt_mcp.tools.datacenters import (
    clean_finished_tasks_datacenter_tool,
    create_datacenter_tool,
    delete_datacenter_tool,
    get_datacenter_tool,
    list_datacenters_tool,
    update_datacenter_tool,
)
from ovirt_mcp.tools.disks import (
    attach_disk_tool,
    convert_disk_tool,
    copy_disk_tool,
    create_disk_tool,
    delete_disk_tool,
    detach_disk_tool,
    get_disk_tool,
    list_disks_tool,
    move_disk_tool,
    reduce_disk_tool,
    refresh_disk_lun_tool,
    resize_disk_tool,
    sparsify_disk_tool,
    update_disk_tool,
)
from ovirt_mcp.tools.events import list_system_events_tool, list_vm_events_tool
from ovirt_mcp.tools.host_bonding import (
    create_host_bond_tool,
    delete_host_bond_tool,
)
from ovirt_mcp.tools.hosts import (
    activate_host_tool,
    approve_host_tool,
    commit_net_config_host_tool,
    copy_host_networks_tool,
    create_host_fence_agent_tool,
    create_host_tool,
    delete_host_fence_agent_tool,
    delete_host_tool,
    enroll_certificate_host_tool,
    force_select_spm_tool,
    get_host_stats_tool,
    get_host_tool,
    list_host_devices_tool,
    list_host_events_tool,
    list_host_fence_agents_tool,
    list_host_nics_tool,
    list_host_numa_tool,
    list_host_storage_tool,
    list_hosts_tool,
    maintenance_host_tool,
    probe_host_fence_tool,
    refresh_host_tool,
    reinstall_host_tool,
    restart_host_tool,
    start_host_tool,
    stop_host_tool,
    sync_all_networks_host_tool,
    update_host_power_management_tool,
    update_host_tool,
    upgrade_check_host_tool,
    upgrade_host_tool,
)
from ovirt_mcp.tools.hosts_network import (
    ovirt_host_iscsi_discover as discover_host_iscsi_tool,
)
from ovirt_mcp.tools.hosts_network import (
    ovirt_host_iscsi_login as login_host_iscsi_tool,
)
from ovirt_mcp.tools.hosts_network import (
    ovirt_host_network_attachment_list as list_host_network_attachments_tool,
)
from ovirt_mcp.tools.hosts_network import (
    ovirt_host_network_sync as sync_host_network_tool,
)
from ovirt_mcp.tools.jobs import get_job_tool, list_jobs_tool
from ovirt_mcp.tools.logical_networks import (
    create_logical_network_tool,
    delete_logical_network_tool,
    get_logical_network_tool,
    list_logical_networks_tool,
    update_logical_network_tool,
)
from ovirt_mcp.tools.media import (
    attach_vm_iso_tool,
    eject_vm_iso_tool,
    list_storage_isos_tool,
    list_vm_cdroms_tool,
)
from ovirt_mcp.tools.networks import (
    add_vm_nic_tool,
    list_vm_nics_tool,
    list_vnic_profiles_tool,
    remove_vm_nic_tool,
)
from ovirt_mcp.tools.quotas import (
    create_quota_tool,
    delete_quota_tool,
    get_quota_tool,
    list_quotas_tool,
)
from ovirt_mcp.tools.storage import (
    list_unregistered_vms_tool,
    reduce_luns_storage_domain_tool,
    refresh_luns_storage_domain_tool,
    register_unregistered_vm_tool,
)
from ovirt_mcp.tools.storage import (
    ovirt_storage_domain_activate as activate_storage_domain_tool,
)
from ovirt_mcp.tools.storage import (
    ovirt_storage_domain_attach as attach_storage_domain_tool,
)
from ovirt_mcp.tools.storage import (
    ovirt_storage_domain_create_nfs as create_nfs_storage_domain_tool,
)
from ovirt_mcp.tools.storage import (
    ovirt_storage_domain_delete as delete_storage_domain_tool,
)
from ovirt_mcp.tools.storage import (
    ovirt_storage_domain_detach as detach_storage_domain_tool,
)
from ovirt_mcp.tools.storage import (
    ovirt_storage_domain_get as get_storage_domain_tool,
)
from ovirt_mcp.tools.storage import (
    ovirt_storage_domain_list as list_storage_domains_tool,
)
from ovirt_mcp.tools.storage import (
    ovirt_storage_domain_maintenance as maintenance_storage_domain_tool,
)
from ovirt_mcp.tools.storage import (
    ovirt_storage_domain_update as update_storage_domain_tool,
)
from ovirt_mcp.tools.storage import (
    ovirt_storage_domain_update_ovf_store as update_ovf_store_tool,
)
from ovirt_mcp.tools.tags import (
    assign_host_tag_tool,
    assign_user_tag_tool,
    assign_vm_tag_tool,
    create_tag_tool,
    delete_tag_tool,
    list_tags_tool,
    list_user_tags_tool,
    unassign_host_tag_tool,
    unassign_user_tag_tool,
    unassign_vm_tag_tool,
)
from ovirt_mcp.tools.templates import (
    create_template_from_vm_tool,
    delete_template_tool,
    export_template_tool,
    get_template_tool,
    list_templates_tool,
    update_template_tool,
)
from ovirt_mcp.tools.users import (
    add_permission_tool,
    add_role_tool,
    add_user_tool,
    delete_role_tool,
    delete_user_tool,
    get_user_tool,
    list_permissions_tool,
    list_roles_tool,
    list_users_tool,
    remove_permission_tool,
)
from ovirt_mcp.tools.vm_exports import (
    export_disk_tool,
    export_vm_tool,
    import_vm_tool,
)
from ovirt_mcp.tools.vm_pools import (
    allocate_vm_pool_vm_tool,
    create_vm_pool_tool,
    delete_vm_pool_tool,
    get_vm_pool_tool,
    list_vm_pools_tool,
    update_vm_pool_tool,
)
from ovirt_mcp.tools.vms import (
    add_vm_watchdog_tool,
    attach_vm_host_device_tool,
    auto_pin_vm_tool,
    cancel_vm_migration_tool,
    clone_vm_from_snapshot_tool,
    clone_vm_tool,
    commit_vm_snapshot_tool,
    create_vm_snapshot_tool,
    create_vm_tool,
    delete_vm_snapshot_tool,
    delete_vm_tool,
    detach_vm_host_device_tool,
    freeze_vm_filesystems_tool,
    get_vm_initialization_tool,
    get_vm_tool,
    list_vm_host_devices_tool,
    list_vm_snapshots_tool,
    list_vm_watchdogs_tool,
    list_vms_tool,
    migrate_vm_tool,
    pin_vm_tool,
    preview_vm_snapshot_tool,
    reboot_vm_tool,
    remove_vm_watchdog_tool,
    reset_vm_tool,
    restore_vm_snapshot_tool,
    set_vm_initialization_tool,
    start_vm_tool,
    stop_vm_tool,
    suspend_vm_tool,
    thaw_vm_filesystems_tool,
    undo_vm_snapshot_tool,
    unpin_vm_tool,
)

# Configure logging
config = get_config()
logging.basicConfig(
    level=getattr(logging, config.mcp_log_level.upper(), logging.INFO),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    stream=sys.stderr,
)
logger = logging.getLogger("ovirt_mcp")


class OvirtMCPServer(MCPServer):
    """Custom MCPServer subclass that intercepts unexpected errors and surfaces descriptive ToolError messages."""

    def tool(self, *args: Any, **kwargs: Any) -> Any:
        decorator = super().tool(*args, **kwargs)

        def wrapper(fn: Any) -> Any:
            if inspect.iscoroutinefunction(fn):

                @functools.wraps(fn)
                async def safe_async_fn(*f_args: Any, **f_kwargs: Any) -> Any:
                    try:
                        return await fn(*f_args, **f_kwargs)
                    except ToolError:
                        raise
                    except Exception as exc:
                        logger.exception("Error executing tool %s: %s", fn.__name__, exc)
                        raise ToolError(f"Error executing {fn.__name__}: {exc}") from exc

                return decorator(safe_async_fn)
            else:

                @functools.wraps(fn)
                def safe_fn(*f_args: Any, **f_kwargs: Any) -> Any:
                    try:
                        return fn(*f_args, **f_kwargs)
                    except ToolError:
                        raise
                    except Exception as exc:
                        logger.exception("Error executing tool %s: %s", fn.__name__, exc)
                        raise ToolError(f"Error executing {fn.__name__}: {exc}") from exc

                return decorator(safe_fn)

        return wrapper


# Initialize MCP Server
mcp = OvirtMCPServer(
    name="ovirt-mcp",
    instructions=(
        "Enterprise MCP server for managing oVirt and Oracle Linux Virtualization Manager (OLVM) "
        "virtualization clusters, virtual machines, storage domains, and networks."
    ),
)


@mcp.tool(
    name="ovirt_test_connection",
    description="Test connection to the oVirt / OLVM Engine and retrieve product version and status.",
)
def ovirt_test_connection() -> dict[str, Any]:
    """Test connection to the oVirt / OLVM Engine and return health/status info."""
    client = get_client()
    try:
        return client.test_connection()
    except Exception as exc:
        return {
            "status": "error",
            "message": str(exc),
        }


@mcp.tool(
    name="ovirt_vm_list",
    description="List virtual machines with optional filtering by cluster, status, or search query.",
)
def ovirt_vm_list(
    cluster: str | None = None,
    status: str | None = None,
    search_query: str | None = None,
    max_results: int = 100,
) -> list[VmSummary]:
    """List virtual machines in oVirt / OLVM with power status, resources, and IP addresses."""
    return list_vms_tool(
        cluster=cluster,
        status=status,
        search_query=search_query,
        max_results=max_results,
    )


@mcp.tool(
    name="ovirt_vm_get",
    description=(
        "Get details of a virtual machine by name or UUID. "
        "Set compact=True for a lightweight summary (saves ~75% tokens for smaller LLMs like Llama/Mistral). "
        "Set compact=False for complete engineering details (CPU topology, memory policy, I/O threads, affinity, disks, NICs)."
    ),
)
def ovirt_vm_get(name_or_id: str, compact: bool | None = None) -> VmDetail | VmCompactDetail:
    """Retrieve detailed configuration and status of a single virtual machine."""
    return get_vm_tool(name_or_id, compact=compact)


@mcp.tool(
    name="ovirt_vm_events",
    description="Retrieve audit history, shutdown causes, error messages, and operational events for a specific virtual machine.",
)
def ovirt_vm_events(
    name_or_id: str,
    max_events: int = 25,
    severity: str | None = None,
) -> list[VmEvent]:
    """Retrieve audit history and operational events for a virtual machine."""
    return list_vm_events_tool(
        name_or_id=name_or_id,
        max_events=max_events,
        severity=severity,
    )


@mcp.tool(
    name="ovirt_vm_start",
    description=(
        "Start / power-on a virtual machine by name or UUID. "
        "Supports standard boot, paused boot (pause=True), and Run-Once execution with Cloud-Init, Sysprep, or Ignition. "
        "In Safe Mode (default), confirm=True is required. Set dry_run=True to simulate the operation without powering on the VM."
    ),
)
def ovirt_vm_start(
    name_or_id: str,
    pause: bool = False,
    use_cloud_init: bool = False,
    use_sysprep: bool = False,
    use_ignition: bool = False,
    cloud_init_script: str | None = None,
    cloud_init_hostname: str | None = None,
    cloud_init_ssh_keys: str | None = None,
    cloud_init_password: str | None = None,
    sysprep_admin_password: str | None = None,
    ignition_script: str | None = None,
    wait: bool = False,
    timeout_seconds: int = 60,
    dry_run: bool = False,
    confirm: bool = False,
) -> VmLifecycleResult:
    """Power on a virtual machine."""
    return start_vm_tool(
        name_or_id=name_or_id,
        pause=pause,
        use_cloud_init=use_cloud_init,
        use_sysprep=use_sysprep,
        use_ignition=use_ignition,
        cloud_init_script=cloud_init_script,
        cloud_init_hostname=cloud_init_hostname,
        cloud_init_ssh_keys=cloud_init_ssh_keys,
        cloud_init_password=cloud_init_password,
        sysprep_admin_password=sysprep_admin_password,
        ignition_script=ignition_script,
        wait=wait,
        timeout_seconds=timeout_seconds,
        dry_run=dry_run,
        confirm=confirm,
    )


@mcp.tool(
    name="ovirt_vm_stop",
    description=(
        "Stop or shut down a virtual machine. "
        "graceful=True (DEFAULT): Initiates a clean, orderly operating system shutdown inside the guest via guest tools (vtools / QEMU guest agent) and ACPI, allowing services to terminate cleanly and flush filesystem buffers. "
        "graceful=False: Immediate hard power-off (force kill, pulling the virtual plug). "
        "In Safe Mode (default), confirm=True is required. "
        "Set wait=True to block until DOWN state. "
        "Set dry_run=True to preview the shutdown/stop without changing power state."
    ),
)
def ovirt_vm_stop(
    name_or_id: str,
    graceful: bool = True,
    force: bool = False,
    confirm: bool = False,
    wait: bool = False,
    timeout_seconds: int = 60,
    dry_run: bool = False,
) -> VmLifecycleResult:
    """Shut down or power off a virtual machine."""
    return stop_vm_tool(
        name_or_id=name_or_id,
        graceful=graceful,
        force=force,
        confirm=confirm,
        wait=wait,
        timeout_seconds=timeout_seconds,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_vm_shutdown",
    description=(
        "Initiate a clean, graceful operating system shutdown of a virtual machine via guest tools (vtools / QEMU guest agent) and ACPI. "
        "This is the recommended, safest way to shut down running VMs. "
        "In Safe Mode (default), confirm=True is required. "
        "Set wait=True to block until DOWN state. "
        "Set dry_run=True to preview the shutdown without changing power state."
    ),
)
def ovirt_vm_shutdown(
    name_or_id: str,
    force: bool = False,
    confirm: bool = False,
    wait: bool = False,
    timeout_seconds: int = 60,
    dry_run: bool = False,
) -> VmLifecycleResult:
    """Initiate a clean, graceful shutdown of a VM via guest agent/tools."""
    return stop_vm_tool(
        name_or_id=name_or_id,
        graceful=True,
        force=force,
        confirm=confirm,
        wait=wait,
        timeout_seconds=timeout_seconds,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_vm_reboot",
    description=(
        "Reboot a running virtual machine. In Safe Mode (default), confirm=True is required. "
        "Set wait=True to block until VM completes restart and returns to UP state. "
        "Set dry_run=True to preview the reboot without resetting the VM."
    ),
)
def ovirt_vm_reboot(
    name_or_id: str,
    force: bool = False,
    confirm: bool = False,
    wait: bool = False,
    timeout_seconds: int = 60,
    dry_run: bool = False,
) -> VmLifecycleResult:
    """Reboot a virtual machine."""
    return reboot_vm_tool(
        name_or_id=name_or_id,
        force=force,
        confirm=confirm,
        wait=wait,
        timeout_seconds=timeout_seconds,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_vm_cancel_migration",
    description=(
        "Cancel an in-progress live migration of a virtual machine. In Safe Mode (default), confirm=True is required. "
        "Set dry_run=True to preview cancellation without interrupting migration."
    ),
)
def ovirt_vm_cancel_migration(
    name_or_id: str,
    dry_run: bool = False,
    confirm: bool = False,
) -> VmLifecycleResult:
    """Cancel an in-progress live migration."""
    return cancel_vm_migration_tool(name_or_id=name_or_id, dry_run=dry_run, confirm=confirm)


@mcp.tool(
    name="ovirt_vm_suspend",
    description=(
        "Suspend a running virtual machine to disk (pause / hibernate). In Safe Mode (default), confirm=True is required. "
        "Set dry_run=True to preview the suspend operation without saving state."
    ),
)
def ovirt_vm_suspend(
    name_or_id: str,
    dry_run: bool = False,
    confirm: bool = False,
) -> VmLifecycleResult:
    """Suspend a virtual machine to disk."""
    return suspend_vm_tool(name_or_id=name_or_id, dry_run=dry_run, confirm=confirm)


@mcp.tool(
    name="ovirt_vm_reset",
    description=(
        "Execute a hard hardware reset on a virtual machine (simulates pressing the physical reset button). "
        "In Safe Mode (default), confirm=True is required. Set dry_run=True to preview without resetting."
    ),
)
def ovirt_vm_reset(
    name_or_id: str,
    dry_run: bool = False,
    confirm: bool = False,
) -> VmLifecycleResult:
    """Execute a hard hardware reset on a virtual machine."""
    return reset_vm_tool(name_or_id=name_or_id, dry_run=dry_run, confirm=confirm)


@mcp.tool(
    name="ovirt_vm_freeze_filesystems",
    description=(
        "Freeze (quiesce) virtual machine guest filesystems via qemu-guest-agent for consistent external storage snapshots and backups. "
        "In Safe Mode (default), confirm=True is required. Set dry_run=True to preview without freezing."
    ),
)
def ovirt_vm_freeze_filesystems(
    name_or_id: str,
    dry_run: bool = False,
    confirm: bool = False,
) -> VmLifecycleResult:
    """Freeze guest filesystems via guest agent."""
    return freeze_vm_filesystems_tool(name_or_id=name_or_id, dry_run=dry_run, confirm=confirm)


@mcp.tool(
    name="ovirt_vm_thaw_filesystems",
    description=(
        "Thaw (unquiesce) virtual machine guest filesystems via qemu-guest-agent after external storage snapshots or backups complete. "
        "In Safe Mode (default), confirm=True is required. Set dry_run=True to preview without thawing."
    ),
)
def ovirt_vm_thaw_filesystems(
    name_or_id: str,
    dry_run: bool = False,
    confirm: bool = False,
) -> VmLifecycleResult:
    """Thaw guest filesystems via guest agent."""
    return thaw_vm_filesystems_tool(name_or_id=name_or_id, dry_run=dry_run, confirm=confirm)


@mcp.tool(
    name="ovirt_vm_auto_pin",
    description=(
        "Apply automated CPU and NUMA node pinning topology to a virtual machine based on cluster optimization policies. "
        "In Safe Mode (default), confirm=True is required. Set dry_run=True to preview without applying."
    ),
)
def ovirt_vm_auto_pin(
    name_or_id: str,
    optimize_cpu_settings: bool = False,
    dry_run: bool = False,
    confirm: bool = False,
) -> VmLifecycleResult:
    """Apply automated CPU and NUMA node pinning to a VM."""
    return auto_pin_vm_tool(
        name_or_id=name_or_id,
        optimize_cpu_settings=optimize_cpu_settings,
        dry_run=dry_run,
        confirm=confirm,
    )


@mcp.tool(
    name="ovirt_vm_create",
    description=(
        "Create a new virtual machine in oVirt / OLVM. "
        "Allows provisioning from Blank or custom template, configuring vCPUs, RAM, primary disk, vNIC profile, "
        "and guest initialization (Cloud-Init for Linux or Sysprep for Windows). "
        "In Safe Mode (default), confirm=True is required. Set dry_run=True to preview without creating the VM."
    ),
)
def ovirt_vm_create(
    name: str,
    cluster: str,
    template: str = "Blank",
    memory_mb: int = 2048,
    cpu_cores: int = 1,
    cpu_sockets: int = 1,
    description: str | None = None,
    os_type: str | None = None,
    disk_size_gb: int | None = None,
    storage_domain: str | None = None,
    network_profile: str | None = None,
    cloud_init_hostname: str | None = None,
    cloud_init_user: str | None = None,
    cloud_init_password: str | None = None,
    cloud_init_ssh_keys: str | None = None,
    cloud_init_script: str | None = None,
    cloud_init_dns_servers: str | None = None,
    cloud_init_dns_search: str | None = None,
    cloud_init_regenerate_ssh_keys: bool | None = None,
    cloud_init_timezone: str | None = None,
    sysprep_domain: str | None = None,
    sysprep_active_directory_ou: str | None = None,
    sysprep_admin_password: str | None = None,
    sysprep_user_name: str | None = None,
    sysprep_license_key: str | None = None,
    sysprep_org_name: str | None = None,
    sysprep_input_locale: str | None = None,
    sysprep_system_locale: str | None = None,
    sysprep_ui_language: str | None = None,
    sysprep_user_locale: str | None = None,
    sysprep_custom_script: str | None = None,
    sysprep_timezone: str | None = None,
    nic_name: str | None = None,
    nic_boot_protocol: str | None = None,
    nic_ip_address: str | None = None,
    nic_netmask: str | None = None,
    nic_gateway: str | None = None,
    wait: bool = False,
    timeout_seconds: int = 120,
    dry_run: bool = False,
    confirm: bool = False,
) -> VmCreateResult:
    """Create a new virtual machine."""
    return create_vm_tool(
        name=name,
        cluster=cluster,
        template=template,
        memory_mb=memory_mb,
        cpu_cores=cpu_cores,
        cpu_sockets=cpu_sockets,
        description=description,
        os_type=os_type,
        disk_size_gb=disk_size_gb,
        storage_domain=storage_domain,
        network_profile=network_profile,
        cloud_init_hostname=cloud_init_hostname,
        cloud_init_user=cloud_init_user,
        cloud_init_password=cloud_init_password,
        cloud_init_ssh_keys=cloud_init_ssh_keys,
        cloud_init_script=cloud_init_script,
        cloud_init_dns_servers=cloud_init_dns_servers,
        cloud_init_dns_search=cloud_init_dns_search,
        cloud_init_regenerate_ssh_keys=cloud_init_regenerate_ssh_keys,
        cloud_init_timezone=cloud_init_timezone,
        sysprep_domain=sysprep_domain,
        sysprep_active_directory_ou=sysprep_active_directory_ou,
        sysprep_admin_password=sysprep_admin_password,
        sysprep_user_name=sysprep_user_name,
        sysprep_license_key=sysprep_license_key,
        sysprep_org_name=sysprep_org_name,
        sysprep_input_locale=sysprep_input_locale,
        sysprep_system_locale=sysprep_system_locale,
        sysprep_ui_language=sysprep_ui_language,
        sysprep_user_locale=sysprep_user_locale,
        sysprep_custom_script=sysprep_custom_script,
        sysprep_timezone=sysprep_timezone,
        nic_name=nic_name,
        nic_boot_protocol=nic_boot_protocol,
        nic_ip_address=nic_ip_address,
        nic_netmask=nic_netmask,
        nic_gateway=nic_gateway,
        wait=wait,
        timeout_seconds=timeout_seconds,
        dry_run=dry_run,
        confirm=confirm,
    )


@mcp.tool(
    name="ovirt_vm_initialization_set",
    description=(
        "Configure or clear guest initialization (Cloud-Init for Linux, Sysprep for Windows) on a virtual machine. "
        "Allows setting hostname, user credentials, SSH keys, user-data script, Windows domain, product key, "
        "locales, and static network settings. Set clear=True (requires confirm=True in Safe Mode) to remove initialization."
    ),
)
def ovirt_vm_initialization_set(
    name_or_id: str,
    clear: bool = False,
    cloud_init_hostname: str | None = None,
    cloud_init_user: str | None = None,
    cloud_init_password: str | None = None,
    cloud_init_ssh_keys: str | None = None,
    cloud_init_script: str | None = None,
    cloud_init_dns_servers: str | None = None,
    cloud_init_dns_search: str | None = None,
    cloud_init_regenerate_ssh_keys: bool | None = None,
    cloud_init_timezone: str | None = None,
    sysprep_domain: str | None = None,
    sysprep_active_directory_ou: str | None = None,
    sysprep_admin_password: str | None = None,
    sysprep_user_name: str | None = None,
    sysprep_license_key: str | None = None,
    sysprep_org_name: str | None = None,
    sysprep_input_locale: str | None = None,
    sysprep_system_locale: str | None = None,
    sysprep_ui_language: str | None = None,
    sysprep_user_locale: str | None = None,
    sysprep_custom_script: str | None = None,
    sysprep_timezone: str | None = None,
    nic_name: str | None = None,
    nic_boot_protocol: str | None = None,
    nic_ip_address: str | None = None,
    nic_netmask: str | None = None,
    nic_gateway: str | None = None,
    dry_run: bool = False,
    confirm: bool = False,
) -> VmInitializationResult:
    """Configure or clear guest initialization (Cloud-Init / Sysprep) on a virtual machine."""
    return set_vm_initialization_tool(
        name_or_id=name_or_id,
        clear=clear,
        cloud_init_hostname=cloud_init_hostname,
        cloud_init_user=cloud_init_user,
        cloud_init_password=cloud_init_password,
        cloud_init_ssh_keys=cloud_init_ssh_keys,
        cloud_init_script=cloud_init_script,
        cloud_init_dns_servers=cloud_init_dns_servers,
        cloud_init_dns_search=cloud_init_dns_search,
        cloud_init_regenerate_ssh_keys=cloud_init_regenerate_ssh_keys,
        cloud_init_timezone=cloud_init_timezone,
        sysprep_domain=sysprep_domain,
        sysprep_active_directory_ou=sysprep_active_directory_ou,
        sysprep_admin_password=sysprep_admin_password,
        sysprep_user_name=sysprep_user_name,
        sysprep_license_key=sysprep_license_key,
        sysprep_org_name=sysprep_org_name,
        sysprep_input_locale=sysprep_input_locale,
        sysprep_system_locale=sysprep_system_locale,
        sysprep_ui_language=sysprep_ui_language,
        sysprep_user_locale=sysprep_user_locale,
        sysprep_custom_script=sysprep_custom_script,
        sysprep_timezone=sysprep_timezone,
        nic_name=nic_name,
        nic_boot_protocol=nic_boot_protocol,
        nic_ip_address=nic_ip_address,
        nic_netmask=nic_netmask,
        nic_gateway=nic_gateway,
        dry_run=dry_run,
        confirm=confirm,
    )


@mcp.tool(
    name="ovirt_vm_initialization_get",
    description="Retrieve guest initialization settings (Cloud-Init / Sysprep) configured on a virtual machine.",
)
def ovirt_vm_initialization_get(
    name_or_id: str,
) -> VmInitializationInfo:
    """Get VM initialization configuration."""
    return get_vm_initialization_tool(name_or_id=name_or_id)


@mcp.tool(
    name="ovirt_vm_delete",
    description=(
        "Permanently delete a virtual machine in oVirt / OLVM. "
        "Safe Mode (default) requires confirm=True. "
        "Set detach_only=True to keep disks; set force=True to force stop if running. "
        "Set dry_run=True to simulate deletion and validate state without deleting."
    ),
)
def ovirt_vm_delete(
    name_or_id: str,
    detach_only: bool = False,
    force: bool = False,
    confirm: bool = False,
    wait: bool = False,
    timeout_seconds: int = 60,
    dry_run: bool = False,
) -> VmDeleteResult:
    """Delete a virtual machine."""
    return delete_vm_tool(
        name_or_id=name_or_id,
        detach_only=detach_only,
        force=force,
        confirm=confirm,
        wait=wait,
        timeout_seconds=timeout_seconds,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_vm_migrate",
    description=(
        "Live-migrate a running virtual machine to another hypervisor host with zero downtime. "
        "target_host is optional; if omitted, the engine automatically selects the optimal cluster host. "
        "In Safe Mode (default), confirm=True is required. Set dry_run=True to verify preconditions and simulate migration without moving the VM."
    ),
)
def ovirt_vm_migrate(
    name_or_id: str,
    target_host: str | None = None,
    force: bool = False,
    wait: bool = False,
    timeout_seconds: int = 120,
    dry_run: bool = False,
    confirm: bool = False,
) -> VmMigrateResult:
    """Migrate a running VM to another physical host."""
    return migrate_vm_tool(
        name_or_id=name_or_id,
        target_host=target_host,
        force=force,
        wait=wait,
        timeout_seconds=timeout_seconds,
        dry_run=dry_run,
        confirm=confirm,
    )


@mcp.tool(
    name="ovirt_vm_pin",
    description=(
        "Pin a virtual machine to run exclusively on a specific hypervisor host. "
        "Disables automatic migration and restricts execution to the designated host. "
        "In Safe Mode (default), confirm=True is required. Set dry_run=True to preview without modifying placement policy."
    ),
)
def ovirt_vm_pin(
    name_or_id: str,
    host: str,
    confirm: bool = False,
    dry_run: bool = False,
) -> VmPinResult:
    """Pin a VM to a designated hypervisor host."""
    return pin_vm_tool(name_or_id=name_or_id, host=host, confirm=confirm, dry_run=dry_run)


@mcp.tool(
    name="ovirt_vm_unpin",
    description=(
        "Unpin a previously pinned virtual machine, restoring normal dynamic live migration "
        "and load-balancing across all hosts in the cluster. "
        "In Safe Mode (default), confirm=True is required. Set dry_run=True to preview without modifying placement policy."
    ),
)
def ovirt_vm_unpin(
    name_or_id: str,
    confirm: bool = False,
    dry_run: bool = False,
) -> VmPinResult:
    """Unpin a VM, restoring cluster-wide migratability."""
    return unpin_vm_tool(name_or_id=name_or_id, confirm=confirm, dry_run=dry_run)


@mcp.tool(
    name="ovirt_vm_snapshot_list",
    description=(
        "List all snapshots of a virtual machine, including snapshot ID, description, "
        "status (ok, locked, in_preview), type, creation timestamp, and memory state."
    ),
)
def ovirt_vm_snapshot_list(name_or_id: str) -> list[VmSnapshotInfo]:
    """List snapshots for a virtual machine."""
    return list_vm_snapshots_tool(name_or_id=name_or_id)


@mcp.tool(
    name="ovirt_vm_snapshot_create",
    description=(
        "Create a point-in-time snapshot of a virtual machine. "
        "Supports live snapshots for running VMs as well as offline snapshots. "
        "Optionally persist memory state (persist_memory=True, pauses execution while dumping RAM). "
        "Set wait=True to block synchronously until the snapshot is unlocked and ready. "
        "In Safe Mode (default), confirm=True is required. Set dry_run=True to simulate snapshot creation without modifying disk state."
    ),
)
def ovirt_vm_snapshot_create(
    name_or_id: str,
    description: str,
    persist_memory: bool = False,
    wait: bool = False,
    timeout_seconds: int = 180,
    dry_run: bool = False,
    confirm: bool = False,
) -> VmSnapshotResult:
    """Create a point-in-time snapshot of a VM."""
    return create_vm_snapshot_tool(
        name_or_id=name_or_id,
        description=description,
        persist_memory=persist_memory,
        wait=wait,
        timeout_seconds=timeout_seconds,
        dry_run=dry_run,
        confirm=confirm,
    )


@mcp.tool(
    name="ovirt_vm_snapshot_restore",
    description=(
        "Restore / revert a virtual machine to a specified snapshot state. "
        "Requires VM to be in DOWN status before reverting. "
        "Optionally restore saved guest RAM memory state (restore_memory=True, requires persist_memory=True when created). "
        "Destructive action: requires confirm=True when MCP_SAFE_MODE=true. "
        "Set dry_run=True to simulate without reverting the snapshot."
    ),
)
def ovirt_vm_snapshot_restore(
    name_or_id: str,
    snapshot_id: str,
    restore_memory: bool = False,
    confirm: bool = False,
    wait: bool = False,
    timeout_seconds: int = 180,
    dry_run: bool = False,
) -> VmSnapshotResult:
    """Restore a VM to a specified snapshot."""
    return restore_vm_snapshot_tool(
        name_or_id=name_or_id,
        snapshot_id=snapshot_id,
        restore_memory=restore_memory,
        confirm=confirm,
        wait=wait,
        timeout_seconds=timeout_seconds,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_vm_snapshot_preview",
    description=(
        "Preview a snapshot without permanently committing changes (non-destructive inspection). "
        "Switches the VM to run on top of the snapshot's state. "
        "Can be safely reverted using ovirt_vm_snapshot_undo, or made permanent using ovirt_vm_snapshot_commit. "
        "If restore_memory=True, restores the VM's saved RAM memory state online. "
        "In Safe Mode (default), confirm=True is required. Set dry_run=True to preview without executing."
    ),
)
def ovirt_vm_snapshot_preview(
    name_or_id: str,
    snapshot_id: str,
    restore_memory: bool = False,
    confirm: bool = False,
    wait: bool = False,
    timeout_seconds: int = 180,
    dry_run: bool = False,
) -> VmSnapshotResult:
    """Preview a snapshot on a virtual machine."""
    return preview_vm_snapshot_tool(
        name_or_id=name_or_id,
        snapshot_id=snapshot_id,
        restore_memory=restore_memory,
        confirm=confirm,
        wait=wait,
        timeout_seconds=timeout_seconds,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_vm_snapshot_commit",
    description=(
        "Permanently commit the active snapshot preview, making it the permanent operational state of the VM. "
        "In Safe Mode (default), confirm=True is required. Set dry_run=True to preview without executing."
    ),
)
def ovirt_vm_snapshot_commit(
    name_or_id: str,
    confirm: bool = False,
    wait: bool = False,
    timeout_seconds: int = 180,
    dry_run: bool = False,
) -> VmSnapshotResult:
    """Commit the active snapshot preview."""
    return commit_vm_snapshot_tool(
        name_or_id=name_or_id,
        confirm=confirm,
        wait=wait,
        timeout_seconds=timeout_seconds,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_vm_snapshot_undo",
    description=(
        "Undo the active snapshot preview and restore the VM to its exact state before preview was initiated. "
        "Reversible counterpart to ovirt_vm_snapshot_preview! "
        "In Safe Mode (default), confirm=True is required. Set dry_run=True to preview without executing."
    ),
)
def ovirt_vm_snapshot_undo(
    name_or_id: str,
    confirm: bool = False,
    wait: bool = False,
    timeout_seconds: int = 180,
    dry_run: bool = False,
) -> VmSnapshotResult:
    """Undo the active snapshot preview."""
    return undo_vm_snapshot_tool(
        name_or_id=name_or_id,
        confirm=confirm,
        wait=wait,
        timeout_seconds=timeout_seconds,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_vm_snapshot_delete",
    description=(
        "Delete a snapshot and consolidate delta disks back into the parent disk image. "
        "Destructive action: requires confirm=True when MCP_SAFE_MODE=true. "
        "Set wait=True to block until snapshot removal and disk consolidation completes. "
        "Set dry_run=True to simulate snapshot deletion without removing it."
    ),
)
def ovirt_vm_snapshot_delete(
    name_or_id: str,
    snapshot_id: str,
    confirm: bool = False,
    wait: bool = False,
    timeout_seconds: int = 180,
    dry_run: bool = False,
) -> VmSnapshotResult:
    """Delete a snapshot and consolidate disk deltas."""
    return delete_vm_snapshot_tool(
        name_or_id=name_or_id,
        snapshot_id=snapshot_id,
        confirm=confirm,
        wait=wait,
        timeout_seconds=timeout_seconds,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_vm_cdrom_list",
    description=(
        "List virtual CD-ROM drives and mounted ISO media for a virtual machine. "
        "Returns CD-ROM device UUIDs, attached ISO file names, and empty state."
    ),
)
def ovirt_vm_cdrom_list(name_or_id: str) -> list[VmCdromInfo]:
    """List virtual CD-ROM drives and mounted media for a VM."""
    return list_vm_cdroms_tool(name_or_id=name_or_id)


@mcp.tool(
    name="ovirt_vm_iso_attach",
    description=(
        "Attach / mount an ISO image into a virtual machine's CD-ROM drive. "
        "If the VM is running and current is not specified, media is automatically "
        "hot-plugged into the active guest and saved to persistent configuration. "
        "Supports dry_run and safe-mode confirmation."
    ),
)
def ovirt_vm_iso_attach(
    name_or_id: str,
    iso_file: str,
    cdrom_id: str | None = None,
    current: bool | None = None,
    confirm: bool = False,
    dry_run: bool = False,
) -> VmCdromResult:
    """Attach an ISO file to a VM's CD-ROM drive."""
    return attach_vm_iso_tool(
        name_or_id=name_or_id,
        iso_file=iso_file,
        cdrom_id=cdrom_id,
        current=current,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_vm_iso_eject",
    description=(
        "Eject / unmount any mounted ISO media from a virtual machine's CD-ROM drive. "
        "Reversible counterpart to ovirt_vm_iso_attach. Supports live hot-eject on running VMs, "
        "dry_run, and safe-mode confirmation."
    ),
)
def ovirt_vm_iso_eject(
    name_or_id: str,
    cdrom_id: str | None = None,
    current: bool | None = None,
    confirm: bool = False,
    dry_run: bool = False,
) -> VmCdromResult:
    """Eject ISO media from a VM's CD-ROM drive."""
    return eject_vm_iso_tool(
        name_or_id=name_or_id,
        cdrom_id=cdrom_id,
        current=current,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_storage_iso_list",
    description=(
        "List available ISO image files across all ISO storage domains or in a designated domain. "
        "Allows operators and agents to discover available OS installation ISOs."
    ),
)
def ovirt_storage_iso_list(
    storage_domain: str | None = None,
) -> list[IsoFileInfo]:
    """List available ISO image files in ISO storage domains."""
    return list_storage_isos_tool(storage_domain=storage_domain)


@mcp.tool(
    name="ovirt_disk_list",
    description=(
        "List virtual disks in the virtualization environment. Supports filtering by storage domain, "
        "search query, or listing disks attached to a specific virtual machine (via vm_name_or_id)."
    ),
)
def ovirt_disk_list(
    storage_domain: str | None = None,
    search: str | None = None,
    vm_name_or_id: str | None = None,
) -> list[DiskDetail]:
    """List virtual disks in the oVirt / OLVM environment."""
    return list_disks_tool(
        storage_domain=storage_domain,
        search=search,
        vm_name_or_id=vm_name_or_id,
    )


@mcp.tool(
    name="ovirt_disk_attach",
    description=(
        "Attach an existing floating virtual disk to a virtual machine. "
        "Allows attaching with interface ('virtio', 'virtio_scsi', 'sata', 'ide'), "
        "bootable flag, active status, and read-only mode."
    ),
)
def ovirt_disk_attach(
    name_or_id: str,
    disk_id: str,
    interface: str = "virtio",
    bootable: bool = False,
    active: bool = True,
    read_only: bool = False,
    confirm: bool = False,
    dry_run: bool = False,
) -> VmDiskAttachmentResult:
    """Attach an existing disk to a virtual machine."""
    return attach_disk_tool(
        name_or_id=name_or_id,
        disk_id=disk_id,
        interface=interface,
        bootable=bootable,
        active=active,
        read_only=read_only,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_disk_detach",
    description=(
        "Detach a virtual disk from a virtual machine without deleting the underlying disk image. "
        "Reversible counterpart to ovirt_disk_attach. "
        "Destructive action in Safe Mode: requires confirm=True when MCP_SAFE_MODE=true."
    ),
)
def ovirt_disk_detach(
    name_or_id: str,
    disk_id: str,
    confirm: bool = False,
    wait: bool = False,
    timeout_seconds: int = 60,
    dry_run: bool = False,
) -> VmDiskAttachmentResult:
    """Detach a virtual disk from a virtual machine."""
    return detach_disk_tool(
        name_or_id=name_or_id,
        disk_id=disk_id,
        confirm=confirm,
        wait=wait,
        timeout_seconds=timeout_seconds,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_disk_create",
    description=(
        "Create a new virtual disk. If vm_name_or_id is provided, attaches the disk to that VM; "
        "if omitted, creates a floating virtual disk on the specified storage domain. "
        "Supports size in GB, storage domain, disk format ('cow' or 'raw'), and VM interface options."
    ),
)
def ovirt_disk_create(
    size_gb: int,
    storage_domain: str,
    disk_name: str | None = None,
    disk_format: str = "cow",
    vm_name_or_id: str | None = None,
    interface: str = "virtio",
    bootable: bool = False,
    active: bool = True,
    wait: bool = False,
    timeout_seconds: int = 120,
    confirm: bool = False,
    dry_run: bool = False,
) -> DiskCreateResult | VmDiskAttachmentResult:
    """Create a virtual disk (floating or attached to a virtual machine)."""
    return create_disk_tool(
        size_gb=size_gb,
        storage_domain=storage_domain,
        disk_name=disk_name,
        disk_format=disk_format,
        vm_name_or_id=vm_name_or_id,
        interface=interface,
        bootable=bootable,
        active=active,
        wait=wait,
        timeout_seconds=timeout_seconds,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_disk_resize",
    description=(
        "Expand the provisioned capacity of a virtual disk to a larger size in gigabytes. "
        "Note: Virtual disks can only be expanded; shrinking is not supported to protect data integrity. "
        "Destructive/modifying action in Safe Mode: requires confirm=True when MCP_SAFE_MODE=true. "
        "Set dry_run=True to preview the resize operation without modifying disk capacity."
    ),
)
def ovirt_disk_resize(
    disk_id: str,
    size_gb: int,
    confirm: bool = False,
    dry_run: bool = False,
) -> DiskResizeResult:
    """Expand the provisioned capacity of a virtual disk."""
    return resize_disk_tool(
        disk_id=disk_id,
        size_gb=size_gb,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_disk_move",
    description=(
        "Move a virtual disk to a different Storage Domain (Storage vMotion / offline disk migration). "
        "Safely migrates the underlying disk image between active storage domains. "
        "Set wait=True to block until migration completes. "
        "Set dry_run=True to validate the disk migration without moving data."
    ),
)
def ovirt_disk_move(
    disk_name_or_id: str,
    storage_domain_name_or_id: str,
    wait: bool = True,
    timeout: int = 300,
    confirm: bool = False,
    dry_run: bool = False,
) -> DiskOperationResult:
    """Move a virtual disk to a different Storage Domain."""
    return move_disk_tool(
        disk_name_or_id=disk_name_or_id,
        storage_domain_name_or_id=storage_domain_name_or_id,
        wait=wait,
        timeout=timeout,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_disk_copy",
    description=(
        "Clone / copy a virtual disk to a target Storage Domain. "
        "Allows creating an independent copy with an optional new disk alias. "
        "Set wait=True to block until the copy operation finishes."
    ),
)
def ovirt_disk_copy(
    disk_name_or_id: str,
    storage_domain_name_or_id: str,
    new_alias: str | None = None,
    wait: bool = True,
    timeout: int = 300,
    confirm: bool = False,
    dry_run: bool = False,
) -> DiskOperationResult:
    """Clone a virtual disk to a target Storage Domain."""
    return copy_disk_tool(
        disk_name_or_id=disk_name_or_id,
        storage_domain_name_or_id=storage_domain_name_or_id,
        new_alias=new_alias,
        wait=wait,
        timeout=timeout,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_disk_sparsify",
    description=(
        "Reclaim zeroed free space from a thin-provisioned (COW) virtual disk (fstrim / sparsification). "
        "Compacts the disk image on the underlying storage domain. "
        "Set wait=True to wait for sparsification to complete. "
        "Set dry_run=True to validate disk sparsification without modifying storage."
    ),
)
def ovirt_disk_sparsify(
    disk_name_or_id: str,
    wait: bool = True,
    timeout: int = 300,
    confirm: bool = False,
    dry_run: bool = False,
) -> DiskOperationResult:
    """Reclaim zeroed space from a thin-provisioned virtual disk."""
    return sparsify_disk_tool(
        disk_name_or_id=disk_name_or_id,
        wait=wait,
        timeout=timeout,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_disk_reduce",
    description=(
        "Reduce (shrink) the underlying physical storage volume allocation for a thin-provisioned virtual disk. "
        "In Safe Mode (default), confirm=True is required. Set dry_run=True to preview without reducing."
    ),
)
def ovirt_disk_reduce(
    disk_name_or_id: str,
    wait: bool = True,
    timeout: int = 300,
    dry_run: bool = False,
    confirm: bool = False,
) -> DiskOperationResult:
    """Reduce underlying volume allocation for a thin-provisioned disk."""
    return reduce_disk_tool(
        disk_name_or_id=disk_name_or_id,
        wait=wait,
        timeout=timeout,
        dry_run=dry_run,
        confirm=confirm,
    )


@mcp.tool(
    name="ovirt_vm_nic_list",
    description=(
        "List all virtual network interface cards (vNICs) attached to a virtual machine, "
        "including interface name, device UUID, assigned MAC address, interface model (virtio, e1000), "
        "plugged state, linked state, and associated vNIC profile."
    ),
)
def ovirt_vm_nic_list(name_or_id: str) -> list[VmNicDetail]:
    """List virtual network interface cards (vNICs) for a virtual machine."""
    return list_vm_nics_tool(name_or_id=name_or_id)


@mcp.tool(
    name="ovirt_vm_nic_add",
    description=(
        "Add a new virtual network interface card (vNIC) to a virtual machine. "
        "Requires specifying an interface name (e.g. 'nic1') and a valid vNIC profile (e.g. 'ovirtmgmt'). "
        "Supports dry_run and safe-mode confirmation."
    ),
)
def ovirt_vm_nic_add(
    name_or_id: str,
    name: str,
    profile: str,
    interface: str = "virtio",
    plugged: bool = True,
    linked: bool = True,
    confirm: bool = False,
    dry_run: bool = False,
) -> VmNicResult:
    """Add a new vNIC to a virtual machine."""
    return add_vm_nic_tool(
        name_or_id=name_or_id,
        name=name,
        profile=profile,
        interface=interface,
        plugged=plugged,
        linked=linked,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_vm_nic_remove",
    description=(
        "Remove a virtual network interface card (vNIC) from a virtual machine. "
        "Reversible counterpart to ovirt_vm_nic_add. "
        "Destructive action in Safe Mode: requires confirm=True when MCP_SAFE_MODE=true. "
        "Supports dry_run simulation."
    ),
)
def ovirt_vm_nic_remove(
    name_or_id: str,
    nic_name_or_id: str,
    confirm: bool = False,
    dry_run: bool = False,
) -> VmNicResult:
    """Remove a vNIC from a virtual machine."""
    return remove_vm_nic_tool(
        name_or_id=name_or_id,
        nic_name_or_id=nic_name_or_id,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_network_profile_list",
    description=(
        "List available virtual network interface profiles (vNIC profiles) across logical networks, "
        "including profile IDs, names, parent network names, and passthrough flags."
    ),
)
def ovirt_network_profile_list(
    network: str | None = None,
) -> list[VnicProfileInfo]:
    """List available vNIC profiles in the oVirt / OLVM environment."""
    return list_vnic_profiles_tool(network=network)


@mcp.tool(
    name="ovirt_vm_update",
    description=(
        "Update virtual machine configuration (display name, comment, description, RAM memory in MB, "
        "memory guaranteed minimum, memory max ceiling, CPU topology cores/sockets/threads, custom CPU model, "
        "HA failover state, delete protection, or cluster relocation while offline). "
        "In Safe Mode (default), confirm=True is required. Set dry_run=True to preview without modifying the VM."
    ),
)
def ovirt_vm_update(
    name_or_id: str,
    name: str | None = None,
    description: str | None = None,
    comment: str | None = None,
    memory_mb: int | None = None,
    memory_guaranteed_mb: int | None = None,
    memory_max_mb: int | None = None,
    cpu_cores: int | None = None,
    cpu_sockets: int | None = None,
    cpu_threads: int | None = None,
    custom_cpu_model: str | None = None,
    ha_enabled: bool | None = None,
    delete_protected: bool | None = None,
    cluster: str | None = None,
    confirm: bool = False,
    dry_run: bool = False,
) -> VmUpdateResult:
    """Update virtual machine resources or configuration."""
    return update_vm_tool(
        name_or_id=name_or_id,
        name=name,
        description=description,
        comment=comment,
        memory_mb=memory_mb,
        memory_guaranteed_mb=memory_guaranteed_mb,
        memory_max_mb=memory_max_mb,
        cpu_cores=cpu_cores,
        cpu_sockets=cpu_sockets,
        cpu_threads=cpu_threads,
        custom_cpu_model=custom_cpu_model,
        ha_enabled=ha_enabled,
        delete_protected=delete_protected,
        cluster=cluster,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_vm_graphics_consoles",
    description=(
        "List available graphical display consoles (VNC / SPICE) configured for a virtual machine, "
        "including console UUID, protocol ('vnc' or 'spice'), and display ports."
    ),
)
def ovirt_vm_graphics_consoles(
    name_or_id: str,
) -> list[VmGraphicsConsoleInfo]:
    """List graphical consoles for a virtual machine."""
    return list_vm_graphics_consoles_tool(name_or_id=name_or_id)


@mcp.tool(
    name="ovirt_vm_ticket",
    description=(
        "Generate a temporary single-use authentication password/ticket to connect to a running "
        "virtual machine's graphical console (VNC / SPICE). VM must be powered on (status='up')."
    ),
)
def ovirt_vm_ticket(
    name_or_id: str,
    expiry_seconds: int = 120,
) -> VmConsoleTicket:
    """Generate a graphical console access ticket."""
    return get_vm_console_ticket_tool(
        name_or_id=name_or_id,
        expiry_seconds=expiry_seconds,
    )


@mcp.tool(
    name="ovirt_vm_console_file",
    description=(
        "Generate a complete Virt-Viewer .vv configuration file payload for direct graphical "
        "console (VNC / SPICE) access. The VM must be running (status='up'). "
        "Returns connection parameters and ready-to-save .vv content for remote-viewer."
    ),
)
def ovirt_vm_console_file(
    name_or_id: str,
    protocol: str | None = None,
    expiry_seconds: int = 120,
) -> VmConsoleFileInfo:
    """Generate a Virt-Viewer .vv configuration file for graphical console access."""
    return get_vm_console_file_tool(
        name_or_id=name_or_id,
        protocol=protocol,
        expiry_seconds=expiry_seconds,
    )


# ── HYPERVISOR HOST TOOLS ─────────────────────────────────────────────────────


@mcp.tool(
    name="ovirt_host_list",
    description=(
        "List all hypervisor hosts in the virtualization environment, including status, "
        "cluster assignment, IP address, CPU topology, memory in GB, active VMs count, "
        "SPM role status, and nested virtualization detection."
    ),
)
def ovirt_host_list(
    cluster: str | None = None,
    status: str | None = None,
) -> list[HostSummary]:
    """List hypervisor hosts in the cluster/environment."""
    return list_hosts_tool(cluster=cluster, status=status)


@mcp.tool(
    name="ovirt_host_get",
    description=(
        "Retrieve comprehensive hardware, BIOS, OS, kernel, VDSM/libvirt versions, "
        "power management (fencing) configuration, and device counts for a hypervisor host."
    ),
)
def ovirt_host_get(name_or_id: str) -> HostDetail:
    """Retrieve full configuration and state of a single hypervisor host."""
    return get_host_tool(name_or_id=name_or_id)


@mcp.tool(
    name="ovirt_host_stats",
    description=(
        "Retrieve real-time performance metrics and telemetry statistics for a hypervisor host, "
        "including CPU usage %, user/system/idle breakdown, 5-minute load average, RAM total/used/free/%, "
        "swap space, active VM count, and host boot time."
    ),
)
def ovirt_host_stats(name_or_id: str) -> HostStats:
    """Retrieve real-time telemetry statistics for a hypervisor host."""
    return get_host_stats_tool(name_or_id=name_or_id)


@mcp.tool(
    name="ovirt_host_maintenance",
    description=(
        "Put a hypervisor host into maintenance mode (deactivate). "
        "Initiates orderly live migration of running virtual machines to other cluster nodes. "
        "Enterprise Pre-condition Guards: detects pinned non-migratable VMs and blocks unless stop_pinned_vms=True, "
        "and handles SPM role migration. "
        "Reversible counterpart: ovirt_host_activate. "
        "In Safe Mode (default), confirm=True is required. Set wait=True to block until maintenance mode is achieved. "
        "Set dry_run=True to simulate entering maintenance and preview live-migrating VMs."
    ),
)
def ovirt_host_maintenance(
    name_or_id: str,
    stop_pinned_vms: bool = False,
    confirm: bool = False,
    wait: bool = False,
    timeout_seconds: int = 300,
    dry_run: bool = False,
) -> HostLifecycleResult:
    """Place a hypervisor host into maintenance mode."""
    return maintenance_host_tool(
        name_or_id=name_or_id,
        stop_pinned_vms=stop_pinned_vms,
        confirm=confirm,
        wait=wait,
        timeout_seconds=timeout_seconds,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_host_activate",
    description=(
        "Activate a hypervisor host from maintenance mode back to active 'up' status. "
        "Reversible counterpart to ovirt_host_maintenance! "
        "Set wait=True to block until host status reaches 'up'. "
        "Set dry_run=True to simulate host activation without changing operational state."
    ),
)
def ovirt_host_activate(
    name_or_id: str,
    wait: bool = False,
    timeout_seconds: int = 180,
    confirm: bool = False,
    dry_run: bool = False,
) -> HostLifecycleResult:
    """Activate a hypervisor host back to active 'up' status."""
    return activate_host_tool(
        name_or_id=name_or_id,
        wait=wait,
        timeout_seconds=timeout_seconds,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_host_restart",
    description=(
        "Restart / reboot a hypervisor host via out-of-band power management fencing. "
        "Strict Enterprise Safety Guards: "
        "1. Host MUST be in 'maintenance' status. Reboot is strictly rejected if host is 'up' or 'preparing_for_maintenance'. "
        "2. Running VMs count MUST be exactly 0 (no running workloads). "
        "3. Verifies that power management (fencing/IPMI) is enabled; in nested virtualization or labs without IPMI, "
        "reports diagnostic error. "
        "Destructive action: requires confirm=True in Safe Mode. "
        "Set dry_run=True to validate enterprise safety gates and preview reboot without executing fence action."
    ),
)
def ovirt_host_restart(
    name_or_id: str,
    confirm: bool = False,
    wait: bool = False,
    timeout_seconds: int = 300,
    dry_run: bool = False,
) -> HostLifecycleResult:
    """Restart / reboot a hypervisor host via out-of-band power management."""
    return restart_host_tool(
        name_or_id=name_or_id,
        confirm=confirm,
        wait=wait,
        timeout_seconds=timeout_seconds,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_host_stop",
    description=(
        "Stop / power off a hypervisor host via out-of-band power management fencing (IPMI / iLO / DRAC / fence_vmware). "
        "Strict Enterprise Safety Guards: "
        "1. Maintenance Gate: Host MUST be in 'maintenance' status. "
        "Stop is strictly blocked if host is 'up' or 'preparing_for_maintenance'. "
        "2. Zero VMs Gate: Running virtual machine count MUST be exactly 0. "
        "3. Power Management Gate: Requires configured and enabled out-of-band power management (fence agent). "
        "In environments without IPMI/fencing, use the Administration Portal 'Management -> SSH Management -> Stop' "
        "or configure a fence agent using ovirt_host_fence_agent_create. "
        "Destructive action: requires confirm=True in Safe Mode. "
        "Set dry_run=True to preview stop without cutting power."
    ),
)
def ovirt_host_stop(
    name_or_id: str,
    confirm: bool = False,
    wait: bool = False,
    timeout_seconds: int = 300,
    dry_run: bool = False,
) -> HostLifecycleResult:
    """Stop / power off a hypervisor host via power management fencing."""
    return stop_host_tool(
        name_or_id=name_or_id,
        confirm=confirm,
        wait=wait,
        timeout_seconds=timeout_seconds,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_host_start",
    description=(
        "Power on a stopped hypervisor host via out-of-band power management (fencing / IPMI). "
        "Reversible counterpart to ovirt_host_stop! "
        "Destructive action: requires confirm=True in Safe Mode. "
        "Set dry_run=True to validate gates and preview start without executing fence action."
    ),
)
def ovirt_host_start(
    name_or_id: str,
    confirm: bool = False,
    wait: bool = False,
    timeout_seconds: int = 300,
    dry_run: bool = False,
) -> HostLifecycleResult:
    """Power on a stopped hypervisor host via power management fencing."""
    return start_host_tool(
        name_or_id=name_or_id,
        confirm=confirm,
        wait=wait,
        timeout_seconds=timeout_seconds,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_host_fence_test",
    description=(
        "Test out-of-band power management / fence connectivity and query power state for a host. "
        "Equivalent to clicking 'Test' in the oVirt Administration Portal Power Management tab. "
        "Performs a non-disruptive status probe against configured fence agents via proxy host."
    ),
)
def ovirt_host_fence_test(name_or_id: str) -> HostFenceTestResult:
    """Test out-of-band power management connectivity and power status."""
    return probe_host_fence_tool(name_or_id=name_or_id)


@mcp.tool(
    name="ovirt_host_power_management_update",
    description=(
        "Enable, disable, or configure out-of-band power management settings for a hypervisor host. "
        "Configure enabled status, automatic engine fencing, and kdump detection. "
        "Set dry_run=True to preview changes without saving."
    ),
)
def ovirt_host_power_management_update(
    name_or_id: str,
    enabled: bool | None = None,
    automatic_pm_enabled: bool | None = None,
    kdump_detection: bool | None = None,
    confirm: bool = False,
    dry_run: bool = False,
) -> HostPowerManagementResult:
    """Update host power management configuration."""
    return update_host_power_management_tool(
        name_or_id=name_or_id,
        enabled=enabled,
        automatic_pm_enabled=automatic_pm_enabled,
        kdump_detection=kdump_detection,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_host_fence_agent_list",
    description="List all out-of-band power management fence agents configured for a hypervisor host.",
)
def ovirt_host_fence_agent_list(name_or_id: str) -> list[FenceAgentInfo]:
    """List fence agents configured for a host."""
    return list_host_fence_agents_tool(name_or_id=name_or_id)


@mcp.tool(
    name="ovirt_host_fence_agent_create",
    description=(
        "Add a new out-of-band power management fence agent (IPMI, iLO, DRAC, APC, etc.) to a hypervisor host. "
        "Set dry_run=True to preview addition without persisting."
    ),
)
def ovirt_host_fence_agent_create(
    name_or_id: str,
    type: str,
    address: str,
    username: str,
    password: str,
    order: int = 1,
    port: int | None = None,
    options: str | None = None,
    concurrent: bool = False,
    encrypt_options: bool = False,
    confirm: bool = False,
    dry_run: bool = False,
) -> FenceAgentResult:
    """Add a new fence agent to a host."""
    return create_host_fence_agent_tool(
        name_or_id=name_or_id,
        type=type,
        address=address,
        username=username,
        password=password,
        order=order,
        port=port,
        options=options,
        concurrent=concurrent,
        encrypt_options=encrypt_options,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_host_fence_agent_delete",
    description=(
        "Delete an out-of-band power management fence agent from a hypervisor host. "
        "Destructive action: requires confirm=True in Safe Mode. "
        "Set dry_run=True to preview deletion without executing."
    ),
)
def ovirt_host_fence_agent_delete(
    name_or_id: str,
    agent_id: str,
    confirm: bool = False,
    dry_run: bool = False,
) -> FenceAgentResult:
    """Delete a fence agent from a host."""
    return delete_host_fence_agent_tool(
        name_or_id=name_or_id,
        agent_id=agent_id,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_host_upgrade_check",
    description=(
        "Check if operating system or package updates are available for a hypervisor host. "
        "Triggers the engine to query host package repositories via Ansible runner and "
        "returns whether updates are available (update_available)."
    ),
)
def ovirt_host_upgrade_check(name_or_id: str) -> HostUpgradeCheckResult:
    """Check for operating system or package updates on a hypervisor host."""
    return upgrade_check_host_tool(name_or_id=name_or_id)


@mcp.tool(
    name="ovirt_host_upgrade",
    description=(
        "Upgrade operating system packages and VDSM on a hypervisor host via Engine Ansible automation. "
        "Strict Safety Guard: The host MUST be in 'maintenance' mode before initiating an upgrade. "
        "Active VMs must be migrated away using 'ovirt_host_maintenance'. "
        "Protected action in Safe Mode: requires confirm=True when MCP_SAFE_MODE=true."
    ),
)
def ovirt_host_upgrade(
    name_or_id: str,
    reboot: bool = True,
    confirm: bool = False,
    async_: bool = True,
    timeout_minutes: int = 60,
    dry_run: bool = False,
) -> HostUpgradeResult:
    """Upgrade operating system packages and VDSM on a hypervisor host."""
    return upgrade_host_tool(
        name_or_id=name_or_id,
        reboot=reboot,
        confirm=confirm,
        async_=async_,
        timeout_minutes=timeout_minutes,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_host_reinstall",
    description=(
        "Reinstall or deploy the management stack (VDSM, PKI certificates, network) on a hypervisor host. "
        "Executes the oVirt / OLVM host deployment Ansible automation playbook (ovirt-host-deploy). "
        "Strict Safety Guard: The host MUST be in 'maintenance', 'non_operational', or 'install_failed' state. "
        "Active hypervisors with running VMs are strictly blocked to protect tenant workloads. "
        "Protected action in Safe Mode: requires confirm=True when MCP_SAFE_MODE=true. "
        "Set dry_run=True to preview and validate the reinstallation without deploying changes."
    ),
)
def ovirt_host_reinstall(
    name_or_id: str,
    root_password: str | None = None,
    activate: bool = True,
    reboot: bool = True,
    confirm: bool = False,
    async_: bool = True,
    dry_run: bool = False,
) -> HostInstallResult:
    """Reinstall or deploy management components on a hypervisor host."""
    return reinstall_host_tool(
        name_or_id=name_or_id,
        root_password=root_password,
        activate=activate,
        reboot=reboot,
        confirm=confirm,
        async_=async_,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_host_refresh",
    description=(
        "Refresh host capabilities, hardware devices, and network configuration from VDSM. "
        "Useful after hardware or network configuration changes. Set dry_run=True to preview."
    ),
)
def ovirt_host_refresh(
    name_or_id: str,
    confirm: bool = False,
    dry_run: bool = False,
) -> HostLifecycleResult:
    """Refresh host hardware, capabilities, and device inventory."""
    return refresh_host_tool(name_or_id=name_or_id, confirm=confirm, dry_run=dry_run)


@mcp.tool(
    name="ovirt_host_force_select_spm",
    description=(
        "Force selection of a hypervisor host as Storage Pool Manager (SPM). "
        "Host must be in UP state. In Safe Mode (default), confirm=True is required. "
        "Set dry_run=True to preview without executing."
    ),
)
def ovirt_host_force_select_spm(
    name_or_id: str,
    dry_run: bool = False,
    confirm: bool = False,
) -> HostLifecycleResult:
    """Force selection of this hypervisor host as Storage Pool Manager (SPM)."""
    return force_select_spm_tool(name_or_id=name_or_id, dry_run=dry_run, confirm=confirm)


@mcp.tool(
    name="ovirt_host_enroll_certificate",
    description=(
        "Enroll / renew the PKI TLS certificate of a hypervisor host with the engine CA. "
        "In Safe Mode (default), confirm=True is required. Set dry_run=True to preview without enrolling."
    ),
)
def ovirt_host_enroll_certificate(
    name_or_id: str,
    dry_run: bool = False,
    confirm: bool = False,
) -> HostLifecycleResult:
    """Enroll or renew host PKI certificate."""
    return enroll_certificate_host_tool(name_or_id=name_or_id, dry_run=dry_run, confirm=confirm)


@mcp.tool(
    name="ovirt_host_sync_all_networks",
    description=(
        "Synchronize all out-of-sync logical network configurations on a hypervisor host with cluster definitions. "
        "In Safe Mode (default), confirm=True is required. Set dry_run=True to preview without synchronizing."
    ),
)
def ovirt_host_sync_all_networks(
    name_or_id: str,
    dry_run: bool = False,
    confirm: bool = False,
) -> HostLifecycleResult:
    """Synchronize all networks on a host."""
    return sync_all_networks_host_tool(name_or_id=name_or_id, dry_run=dry_run, confirm=confirm)


@mcp.tool(
    name="ovirt_host_commit_net_config",
    description=(
        "Commit and persist current running network configuration to permanent storage on a hypervisor host. "
        "In Safe Mode (default), confirm=True is required. Set dry_run=True to preview without committing."
    ),
)
def ovirt_host_commit_net_config(
    name_or_id: str,
    dry_run: bool = False,
    confirm: bool = False,
) -> HostLifecycleResult:
    """Commit persistent network configuration on a host."""
    return commit_net_config_host_tool(name_or_id=name_or_id, dry_run=dry_run, confirm=confirm)


@mcp.tool(
    name="ovirt_host_delete",
    description=(
        "Permanently delete/remove a hypervisor host from oVirt / OLVM inventory. "
        "Strict Safety Guard: The host MUST be in 'maintenance' state unless force=True. "
        "Active hypervisors with running VMs or SPM hosts are blocked unless force=True. "
        "Protected action in Safe Mode: requires confirm=True when MCP_SAFE_MODE=true. "
        "Set dry_run=True to preview and validate deletion without executing."
    ),
)
def ovirt_host_delete(
    name_or_id: str,
    force: bool = False,
    confirm: bool = False,
    dry_run: bool = False,
) -> HostDeleteResult:
    """Permanently delete/remove a hypervisor host from oVirt / OLVM."""
    return delete_host_tool(
        name_or_id=name_or_id,
        force=force,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_host_create",
    description=(
        "Add, provision, and enroll a new hypervisor host into an oVirt / OLVM virtualization cluster. "
        "Triggers the engine's automated Ansible host deployment playbook (ovirt-host-deploy) to install VDSM, "
        "enroll host PKI TLS certificates, and configure management networking. "
        "Protected by mutation-guard: blocked in read-only mode (MCP_READ_ONLY=true). "
        "Set dry_run=True to preview, validate cluster existence, and verify unique address/hostname without executing."
    ),
)
def ovirt_host_create(
    name: str,
    address: str,
    cluster: str,
    root_password: str | None = None,
    ssh_port: int | None = 22,
    comment: str | None = None,
    activate: bool = True,
    reboot: bool = True,
    deploy_hosted_engine: bool = False,
    confirm: bool = False,
    dry_run: bool = False,
) -> HostCreateResult:
    """Add and provision a new hypervisor host in an oVirt / OLVM cluster."""
    return create_host_tool(
        name=name,
        address=address,
        cluster=cluster,
        root_password=root_password,
        ssh_port=ssh_port,
        comment=comment,
        activate=activate,
        reboot=reboot,
        deploy_hosted_engine=deploy_hosted_engine,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_host_nic_list",
    description=(
        "List physical network interfaces (pNICs) on a hypervisor host, "
        "including interface name, MAC address, speed in Mbps, operational status, "
        "IP addresses, bridge attachments, bonding slave memberships, and decoded "
        "LLDP neighbor telemetry (connected switch port ID, chassis ID, system name)."
    ),
)
def ovirt_host_nic_list(
    name_or_id: str,
    include_lldp: bool = True,
) -> list[HostNicInfo]:
    """List physical network interfaces on a host."""
    return list_host_nics_tool(name_or_id=name_or_id, include_lldp=include_lldp)


@mcp.tool(
    name="ovirt_host_numa_list",
    description=(
        "List NUMA (Non-Uniform Memory Access) node topology on a hypervisor host, "
        "including node index, memory in MB, and assigned CPU core IDs."
    ),
)
def ovirt_host_numa_list(name_or_id: str) -> list[HostNumaNodeInfo]:
    """List NUMA node topology on a host."""
    return list_host_numa_tool(name_or_id=name_or_id)


@mcp.tool(
    name="ovirt_host_device_list",
    description=(
        "List physical hardware and PCI bus devices configured on a hypervisor host "
        "(SR-IOV virtual functions, GPU passthrough devices, Fibre Channel / SAS HBAs, NICs)."
    ),
)
def ovirt_host_device_list(
    name_or_id: str,
    max_devices: int = 50,
) -> list[HostDeviceInfo]:
    """List PCI and hardware devices on a host."""
    return list_host_devices_tool(
        name_or_id=name_or_id,
        max_devices=max_devices,
    )


@mcp.tool(
    name="ovirt_host_storage_list",
    description=(
        "List storage domains and block/SAN storage server connections visible to a hypervisor host."
    ),
)
def ovirt_host_storage_list(name_or_id: str) -> list[dict[str, Any]]:
    """List storage connections accessible to a host."""
    return list_host_storage_tool(name_or_id=name_or_id)


@mcp.tool(
    name="ovirt_host_events",
    description=(
        "Retrieve audit history, hardware alerts, SPM role transitions, and operational events "
        "for a specific hypervisor host."
    ),
)
def ovirt_host_events(
    name_or_id: str,
    max_events: int = 25,
    severity: str | None = None,
) -> list[HostEvent]:
    """Retrieve audit events for a hypervisor host."""
    return list_host_events_tool(
        name_or_id=name_or_id,
        max_events=max_events,
        severity=severity,
    )


# =========================================================================
# Affinity Labels & Cluster Affinity Groups Tools
# =========================================================================


@mcp.tool(
    name="ovirt_affinity_label_list",
    description=(
        "List all global Affinity Labels in oVirt/OLVM along with their assigned "
        "hypervisor hosts and virtual machines."
    ),
)
def ovirt_affinity_label_list() -> list[AffinityLabelInfo]:
    """List all global Affinity Labels."""
    return list_affinity_labels_tool()


@mcp.tool(
    name="ovirt_affinity_label_create",
    description="Create a new global Affinity Label in oVirt/OLVM. Supports dry_run and safe-mode confirmation.",
)
def ovirt_affinity_label_create(
    name: str,
    confirm: bool = False,
    dry_run: bool = False,
) -> AffinityLabelResult:
    """Create a new global Affinity Label."""
    return create_affinity_label_tool(
        name=name,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_affinity_label_delete",
    description=(
        "Delete an Affinity Label. Protected by safe-mode confirm flag. "
        "Optionally set detach_first=True to automatically unassign the label from all "
        "hosts and VMs before deleting. Supports dry_run simulation."
    ),
)
def ovirt_affinity_label_delete(
    name_or_id: str,
    confirm: bool = False,
    detach_first: bool = False,
    dry_run: bool = False,
) -> AffinityLabelResult:
    """Delete an Affinity Label."""
    return delete_affinity_label_tool(
        name_or_id=name_or_id,
        confirm=confirm,
        detach_first=detach_first,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_host_label_list",
    description="List all Affinity Labels currently assigned to a hypervisor host.",
)
def ovirt_host_label_list(host_name_or_id: str) -> list[str]:
    """List Affinity Labels on a host."""
    return list_host_labels_tool(host_name_or_id=host_name_or_id)


@mcp.tool(
    name="ovirt_host_label_assign",
    description="Assign an Affinity Label to a hypervisor host. Supports dry_run and safe-mode confirmation.",
)
def ovirt_host_label_assign(
    host_name_or_id: str,
    label_name_or_id: str,
    confirm: bool = False,
    dry_run: bool = False,
) -> EntityLabelResult:
    """Assign an Affinity Label to a host."""
    return assign_host_label_tool(
        host_name_or_id=host_name_or_id,
        label_name_or_id=label_name_or_id,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_host_label_unassign",
    description=(
        "Unassign an Affinity Label from a hypervisor host "
        "(symmetric reversible counterpart of ovirt_host_label_assign). "
        "Supports dry_run and safe-mode confirmation."
    ),
)
def ovirt_host_label_unassign(
    host_name_or_id: str,
    label_name_or_id: str,
    confirm: bool = False,
    dry_run: bool = False,
) -> EntityLabelResult:
    """Unassign an Affinity Label from a host."""
    return unassign_host_label_tool(
        host_name_or_id=host_name_or_id,
        label_name_or_id=label_name_or_id,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_vm_label_list",
    description="List all Affinity Labels currently assigned to a virtual machine.",
)
def ovirt_vm_label_list(vm_name_or_id: str) -> list[str]:
    """List Affinity Labels on a VM."""
    return list_vm_labels_tool(vm_name_or_id=vm_name_or_id)


@mcp.tool(
    name="ovirt_vm_label_assign",
    description="Assign an Affinity Label to a virtual machine. Supports dry_run and safe-mode confirmation.",
)
def ovirt_vm_label_assign(
    vm_name_or_id: str,
    label_name_or_id: str,
    confirm: bool = False,
    dry_run: bool = False,
) -> EntityLabelResult:
    """Assign an Affinity Label to a VM."""
    return assign_vm_label_tool(
        vm_name_or_id=vm_name_or_id,
        label_name_or_id=label_name_or_id,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_vm_label_unassign",
    description=(
        "Unassign an Affinity Label from a virtual machine "
        "(symmetric reversible counterpart of ovirt_vm_label_assign). "
        "Supports dry_run and safe-mode confirmation."
    ),
)
def ovirt_vm_label_unassign(
    vm_name_or_id: str,
    label_name_or_id: str,
    confirm: bool = False,
    dry_run: bool = False,
) -> EntityLabelResult:
    """Unassign an Affinity Label from a VM."""
    return unassign_vm_label_tool(
        vm_name_or_id=vm_name_or_id,
        label_name_or_id=label_name_or_id,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_cluster_affinity_group_list",
    description=(
        "List all Affinity Groups defined within a cluster, including their rules, "
        "member VMs, member Hosts, and label associations."
    ),
)
def ovirt_cluster_affinity_group_list(
    cluster_name_or_id: str,
) -> list[AffinityGroupInfo]:
    """List all Affinity Groups in a cluster."""
    return list_cluster_affinity_groups_tool(cluster_name_or_id=cluster_name_or_id)


@mcp.tool(
    name="ovirt_cluster_affinity_group_get",
    description=(
        "Get detailed configuration and members of a specific Affinity Group in a cluster."
    ),
)
def ovirt_cluster_affinity_group_get(
    cluster_name_or_id: str,
    group_name_or_id: str,
) -> AffinityGroupInfo:
    """Get Affinity Group details."""
    return get_cluster_affinity_group_tool(
        cluster_name_or_id=cluster_name_or_id,
        group_name_or_id=group_name_or_id,
    )


@mcp.tool(
    name="ovirt_cluster_affinity_group_create",
    description=(
        "Create a new Affinity Group in a cluster. Supports VM-to-VM and VM-to-Host "
        "affinity rules (positive or anti-affinity, mandatory enforcing or soft preference) "
        "and direct membership of VMs, Hosts, or Labels. Supports dry_run and safe-mode confirmation."
    ),
)
def ovirt_cluster_affinity_group_create(
    cluster_name_or_id: str,
    name: str,
    description: str | None = None,
    priority: float | None = None,
    vm_positive: bool = True,
    vm_enforcing: bool = False,
    vm_enabled: bool = True,
    host_positive: bool = True,
    host_enforcing: bool = False,
    host_enabled: bool = True,
    vms: list[str] | None = None,
    hosts: list[str] | None = None,
    vm_labels: list[str] | None = None,
    host_labels: list[str] | None = None,
    confirm: bool = False,
    dry_run: bool = False,
) -> AffinityGroupResult:
    """Create a new Affinity Group in a cluster."""
    return create_cluster_affinity_group_tool(
        cluster_name_or_id=cluster_name_or_id,
        name=name,
        description=description,
        priority=priority,
        vm_positive=vm_positive,
        vm_enforcing=vm_enforcing,
        vm_enabled=vm_enabled,
        host_positive=host_positive,
        host_enforcing=host_enforcing,
        host_enabled=host_enabled,
        vms=vms,
        hosts=hosts,
        vm_labels=vm_labels,
        host_labels=host_labels,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_cluster_affinity_group_update",
    description=(
        "Update settings, rules, or members of an existing Affinity Group in a cluster. "
        "Supports dry_run and safe-mode confirmation."
    ),
)
def ovirt_cluster_affinity_group_update(
    cluster_name_or_id: str,
    group_name_or_id: str,
    name: str | None = None,
    description: str | None = None,
    priority: float | None = None,
    vm_positive: bool | None = None,
    vm_enforcing: bool | None = None,
    vm_enabled: bool | None = None,
    host_positive: bool | None = None,
    host_enforcing: bool | None = None,
    host_enabled: bool | None = None,
    vms: list[str] | None = None,
    hosts: list[str] | None = None,
    vm_labels: list[str] | None = None,
    host_labels: list[str] | None = None,
    confirm: bool = False,
    dry_run: bool = False,
) -> AffinityGroupResult:
    """Update an Affinity Group in a cluster."""
    return update_cluster_affinity_group_tool(
        cluster_name_or_id=cluster_name_or_id,
        group_name_or_id=group_name_or_id,
        name=name,
        description=description,
        priority=priority,
        vm_positive=vm_positive,
        vm_enforcing=vm_enforcing,
        vm_enabled=vm_enabled,
        host_positive=host_positive,
        host_enforcing=host_enforcing,
        host_enabled=host_enabled,
        vms=vms,
        hosts=hosts,
        vm_labels=vm_labels,
        host_labels=host_labels,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_cluster_affinity_group_delete",
    description=(
        "Delete an Affinity Group from a cluster. Protected by safe-mode confirm flag. "
        "Supports dry_run simulation."
    ),
)
def ovirt_cluster_affinity_group_delete(
    cluster_name_or_id: str,
    group_name_or_id: str,
    confirm: bool = False,
    dry_run: bool = False,
) -> AffinityGroupResult:
    """Delete an Affinity Group from a cluster."""
    return delete_cluster_affinity_group_tool(
        cluster_name_or_id=cluster_name_or_id,
        group_name_or_id=group_name_or_id,
        confirm=confirm,
        dry_run=dry_run,
    )


# =========================================================================
# Host Network Attachments & iSCSI Discovery Tools
# =========================================================================


@mcp.tool(
    name="ovirt_host_network_attachment_list",
    description=(
        "List all logical network attachments on a hypervisor host, "
        "including network name, physical NIC/bond, in-sync status, and IPv4 configuration."
    ),
)
def ovirt_host_network_attachment_list(
    host_name_or_id: str,
) -> list[HostNetworkAttachmentInfo]:
    """List logical network attachments on a host."""
    return list_host_network_attachments_tool(host_name_or_id=host_name_or_id)


@mcp.tool(
    name="ovirt_host_iscsi_discover",
    description=("Discover available iSCSI targets on a storage portal from a hypervisor host."),
)
def ovirt_host_iscsi_discover(
    host_name_or_id: str,
    address: str,
    port: int = 3260,
    username: str | None = None,
    password: str | None = None,
) -> HostIscsiDiscoverResult:
    """Discover iSCSI targets from a host."""
    return discover_host_iscsi_tool(
        host_name_or_id=host_name_or_id,
        address=address,
        port=port,
        username=username,
        password=password,
    )


@mcp.tool(
    name="ovirt_host_iscsi_login",
    description=(
        "Log in to an iSCSI target portal from a hypervisor host, discovering LUN block devices."
    ),
)
def ovirt_host_iscsi_login(
    host_name_or_id: str,
    address: str,
    target: str,
    port: int = 3260,
    username: str | None = None,
    password: str | None = None,
    confirm: bool = False,
    dry_run: bool = False,
) -> HostIscsiLoginResult:
    """Log in to an iSCSI target from a host."""
    return login_host_iscsi_tool(
        host_name_or_id=host_name_or_id,
        address=address,
        target=target,
        port=port,
        username=username,
        password=password,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_host_network_sync",
    description=(
        "Synchronize out-of-sync network attachments on a hypervisor host "
        "with connectivity rollback protection."
    ),
)
def ovirt_host_network_sync(
    host_name_or_id: str,
    network_attachment_id: str | None = None,
    confirm: bool = False,
    dry_run: bool = False,
) -> HostNetworkSetupResult:
    """Synchronize out-of-sync network attachments on a host."""
    return sync_host_network_tool(
        host_name_or_id=host_name_or_id,
        network_attachment_id=network_attachment_id,
        confirm=confirm,
        dry_run=dry_run,
    )


# =========================================================================
# Storage Domains Lifecycle Tools
# =========================================================================


@mcp.tool(
    name="ovirt_storage_domain_list",
    description=(
        "List all Storage Domains in oVirt / OLVM with capacity (available, used, committed GB), "
        "storage protocol (NFS, iSCSI, FCP), and attached Data Centers."
    ),
)
def ovirt_storage_domain_list() -> list[StorageDomainSummary]:
    """List all storage domains."""
    return list_storage_domains_tool()


@mcp.tool(
    name="ovirt_storage_domain_get",
    description=(
        "Get detailed configuration, space thresholds, and counts of stored disks, "
        "templates, and VMs for a Storage Domain."
    ),
)
def ovirt_storage_domain_get(name_or_id: str) -> StorageDomainDetail:
    """Get storage domain details."""
    return get_storage_domain_tool(name_or_id=name_or_id)


@mcp.tool(
    name="ovirt_storage_domain_create_nfs",
    description=(
        "Create a new NFS Storage Domain in oVirt / OLVM initialized via a designated hypervisor host. "
        "Supports dry_run and safe-mode confirmation."
    ),
)
def ovirt_storage_domain_create_nfs(
    name: str,
    host_name_or_id: str,
    address: str,
    path: str,
    domain_type: str = "data",
    nfs_version: str = "auto",
    description: str | None = None,
    confirm: bool = False,
    dry_run: bool = False,
) -> StorageDomainResult:
    """Create a new NFS Storage Domain."""
    return create_nfs_storage_domain_tool(
        name=name,
        host_name_or_id=host_name_or_id,
        address=address,
        path=path,
        domain_type=domain_type,
        nfs_version=nfs_version,
        description=description,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_storage_domain_attach",
    description="Attach a Storage Domain to a Data Center. Supports dry_run and safe-mode confirmation.",
)
def ovirt_storage_domain_attach(
    storage_domain_name_or_id: str,
    data_center_name_or_id: str,
    confirm: bool = False,
    dry_run: bool = False,
) -> StorageDomainResult:
    """Attach a storage domain to a Data Center."""
    return attach_storage_domain_tool(
        storage_domain_name_or_id=storage_domain_name_or_id,
        data_center_name_or_id=data_center_name_or_id,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_storage_domain_activate",
    description="Activate an attached Storage Domain in a Data Center. Supports dry_run and safe-mode confirmation.",
)
def ovirt_storage_domain_activate(
    storage_domain_name_or_id: str,
    data_center_name_or_id: str,
    confirm: bool = False,
    dry_run: bool = False,
) -> StorageDomainResult:
    """Activate a storage domain in a Data Center."""
    return activate_storage_domain_tool(
        storage_domain_name_or_id=storage_domain_name_or_id,
        data_center_name_or_id=data_center_name_or_id,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_storage_domain_maintenance",
    description=(
        "Move an attached Storage Domain to maintenance mode in a Data Center (deactivate). "
        "Supports dry_run and safe-mode confirmation."
    ),
)
def ovirt_storage_domain_maintenance(
    storage_domain_name_or_id: str,
    data_center_name_or_id: str,
    confirm: bool = False,
    dry_run: bool = False,
) -> StorageDomainResult:
    """Move a storage domain to maintenance mode."""
    return maintenance_storage_domain_tool(
        storage_domain_name_or_id=storage_domain_name_or_id,
        data_center_name_or_id=data_center_name_or_id,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_storage_domain_detach",
    description=(
        "Detach a Storage Domain from a Data Center "
        "(symmetric reversible counterpart of ovirt_storage_domain_attach). "
        "In Safe Mode (default), confirm=True is required. Set dry_run=True to preview without executing."
    ),
)
def ovirt_storage_domain_detach(
    storage_domain_name_or_id: str,
    data_center_name_or_id: str,
    confirm: bool = False,
    dry_run: bool = False,
) -> StorageDomainResult:
    """Detach a storage domain from a Data Center."""
    return detach_storage_domain_tool(
        storage_domain_name_or_id=storage_domain_name_or_id,
        data_center_name_or_id=data_center_name_or_id,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_storage_domain_delete",
    description=(
        "Delete or unregister a Storage Domain from oVirt / OLVM. "
        "Protected by safe-mode confirm flag and pre-flight detachment guards. "
        "Set dry_run=True to preview without executing."
    ),
)
def ovirt_storage_domain_delete(
    name_or_id: str,
    host_name_or_id: str | None = None,
    format: bool = False,
    confirm: bool = False,
    dry_run: bool = False,
) -> StorageDomainResult:
    """Delete a storage domain."""
    return delete_storage_domain_tool(
        name_or_id=name_or_id,
        host_name_or_id=host_name_or_id,
        format=format,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_storage_domain_update_ovf_store",
    description=(
        "Trigger immediate OVF store synchronization and generation on a storage domain. "
        "Ensures VM and template metadata backups are up to date on disk. "
        "In Safe Mode (default), confirm=True is required. Set dry_run=True to preview without executing."
    ),
)
def ovirt_storage_domain_update_ovf_store(
    name_or_id: str,
    dry_run: bool = False,
    confirm: bool = False,
) -> StorageDomainResult:
    """Trigger immediate OVF store synchronization on a storage domain."""
    return update_ovf_store_tool(name_or_id=name_or_id, dry_run=dry_run, confirm=confirm)


@mcp.tool(
    name="ovirt_storage_domain_refresh_luns",
    description=(
        "Rescan and refresh SAN/iSCSI LUN sizes and visibility on a block storage domain. "
        "In Safe Mode (default), confirm=True is required. Set dry_run=True to preview without rescanning."
    ),
)
def ovirt_storage_domain_refresh_luns(
    name_or_id: str,
    logical_units: list[str] | None = None,
    dry_run: bool = False,
    confirm: bool = False,
) -> StorageDomainResult:
    """Refresh LUN sizes and visibility on a storage domain."""
    return refresh_luns_storage_domain_tool(
        name_or_id=name_or_id,
        logical_units=logical_units,
        dry_run=dry_run,
        confirm=confirm,
    )


@mcp.tool(
    name="ovirt_storage_domain_reduce_luns",
    description=(
        "Release and reduce unused SAN/iSCSI LUN physical volumes from a block storage domain. "
        "In Safe Mode (default), confirm=True is required. Set dry_run=True to preview without releasing LUNs."
    ),
)
def ovirt_storage_domain_reduce_luns(
    name_or_id: str,
    logical_units: list[str],
    dry_run: bool = False,
    confirm: bool = False,
) -> StorageDomainResult:
    """Release and reduce unused LUNs from a storage domain."""
    return reduce_luns_storage_domain_tool(
        name_or_id=name_or_id,
        logical_units=logical_units,
        dry_run=dry_run,
        confirm=confirm,
    )


# =========================================================================
# Templates & Golden Images Tools
# =========================================================================


@mcp.tool(
    name="ovirt_template_list",
    description=(
        "List all virtual machine templates and golden images in the virtualization environment, "
        "including system Blank template, custom images, hardware specs (vCPU, RAM), and versioning."
    ),
)
def ovirt_template_list(search: str | None = None) -> list[TemplateSummary]:
    """List virtual machine templates and golden images."""
    return list_templates_tool(search=search)


@mcp.tool(
    name="ovirt_template_get",
    description=(
        "Retrieve deep technical configuration and hardware profile of an oVirt / OLVM template, "
        "including attached disk references, NIC count, CPU topology, memory, and OS type."
    ),
)
def ovirt_template_get(name_or_id: str) -> TemplateDetail:
    """Get detailed specification of a template."""
    return get_template_tool(name_or_id=name_or_id)


@mcp.tool(
    name="ovirt_template_create_from_vm",
    description=(
        "Create a new reusable template / golden image from an existing virtual machine. "
        "The source virtual machine must be powered off (down) to capture disk snapshots. "
        "Set wait=True to block until template disk creation finishes. "
        "Set dry_run=True to validate template creation without generating the template."
    ),
)
def ovirt_template_create_from_vm(
    vm_name_or_id: str,
    template_name: str,
    description: str | None = None,
    wait: bool = True,
    timeout: int = 300,
    confirm: bool = False,
    dry_run: bool = False,
) -> TemplateResult:
    """Create a new template from an existing VM."""
    return create_template_from_vm_tool(
        vm_name_or_id=vm_name_or_id,
        template_name=template_name,
        description=description,
        wait=wait,
        timeout=timeout,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_template_delete",
    description=(
        "Delete an oVirt / OLVM template from the environment. "
        "Protected by safe-mode confirmation (confirm=True). "
        "The system Blank template is permanently protected from deletion. "
        "Set dry_run=True to validate template deletion without removing the template."
    ),
)
def ovirt_template_delete(
    name_or_id: str,
    confirm: bool = False,
    wait: bool = True,
    timeout: int = 180,
    dry_run: bool = False,
) -> TemplateResult:
    """Delete a template from the environment."""
    return delete_template_tool(
        name_or_id=name_or_id,
        confirm=confirm,
        wait=wait,
        timeout=timeout,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_template_export",
    description=(
        "Export an oVirt / OLVM template to an export storage domain. "
        "In Safe Mode (default), confirm=True is required. Set dry_run=True to preview without exporting."
    ),
)
def ovirt_template_export(
    name_or_id: str,
    storage_domain: str,
    exclusive: bool = False,
    dry_run: bool = False,
    confirm: bool = False,
) -> TemplateResult:
    """Export a template to an export storage domain."""
    return export_template_tool(
        name_or_id=name_or_id,
        storage_domain=storage_domain,
        exclusive=exclusive,
        dry_run=dry_run,
        confirm=confirm,
    )


# =========================================================================
# VM & Disk Export / Import Tools
# =========================================================================


@mcp.tool(
    name="ovirt_vm_export",
    description=(
        "Export a virtual machine to an Export Storage Domain or as an Open Virtualization Archive (OVA) on a host. "
        "In Safe Mode (default), confirm=True is required. Set dry_run=True to preview without executing."
    ),
)
def ovirt_vm_export(
    vm_name_or_id: str,
    storage_domain: str | None = None,
    host: str | None = None,
    directory: str | None = None,
    filename: str | None = None,
    discard_snapshots: bool = False,
    confirm: bool = False,
    dry_run: bool = False,
) -> VmExportResult:
    """Export a virtual machine to an Export Storage Domain or as an OVA."""
    return export_vm_tool(
        vm_name_or_id=vm_name_or_id,
        storage_domain=storage_domain,
        host=host,
        directory=directory,
        filename=filename,
        discard_snapshots=discard_snapshots,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_vm_import",
    description=(
        "Import an existing virtual machine from an Export Storage Domain into a designated cluster. "
        "In Safe Mode (default), confirm=True is required. Set dry_run=True to preview without executing."
    ),
)
def ovirt_vm_import(
    storage_domain: str,
    vm_name_or_id: str,
    cluster: str,
    target_storage_domain: str | None = None,
    confirm: bool = False,
    dry_run: bool = False,
) -> VmImportResult:
    """Import a virtual machine from an Export Storage Domain."""
    return import_vm_tool(
        storage_domain=storage_domain,
        vm_name_or_id=vm_name_or_id,
        cluster=cluster,
        target_storage_domain=target_storage_domain,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_disk_export",
    description=(
        "Export a virtual disk to an Export Storage Domain. "
        "In Safe Mode (default), confirm=True is required. Set dry_run=True to preview without executing."
    ),
)
def ovirt_disk_export(
    disk_name_or_id: str,
    storage_domain: str,
    confirm: bool = False,
    dry_run: bool = False,
) -> DiskOperationResult:
    """Export a virtual disk to an Export Storage Domain."""
    return export_disk_tool(
        disk_name_or_id=disk_name_or_id,
        storage_domain=storage_domain,
        confirm=confirm,
        dry_run=dry_run,
    )


# =========================================================================
# Cluster, Data Center, Quota & Logical Network Tools
# =========================================================================


@mcp.tool(
    name="ovirt_cluster_list",
    description=(
        "List all virtualization clusters in oVirt / OLVM with CPU architectures, "
        "CPU models (e.g. Intel SandyBridge, AMD EPYC), compatibility versions, "
        "and memory ballooning policies."
    ),
)
def ovirt_cluster_list(
    search: str | None = None,
    data_center: str | None = None,
) -> list[ClusterSummary]:
    """List virtualization clusters in the environment."""
    return list_clusters_tool(search=search, data_center=data_center)


@mcp.tool(
    name="ovirt_cluster_get",
    description=(
        "Retrieve deep technical parameters and capability profile of a cluster, "
        "including memory overcommit percentage, FIPS mode, default BIOS/chipset type, "
        "live migration encryption, and fencing policies."
    ),
)
def ovirt_cluster_get(name_or_id: str) -> ClusterDetail:
    """Retrieve full configuration and capability profile of a cluster."""
    return get_cluster_tool(name_or_id=name_or_id)


@mcp.tool(
    name="ovirt_cluster_update",
    description=(
        "Update settings, live migration policies, workload scheduling policy, scheduling policy properties "
        "(HighUtilization 50-99%, LowUtilization 0-49%, CpuOverCommitDurationMinutes in minutes, "
        "VCpuToPhysicalCpuRatio as decimal ratio 0.0-2.9 NOT percentage, HostsInReserve, etc.), "
        "memory ballooning optimization, HA reservation, KSM de-duplication, memory overcommit ratio, "
        "error handling, switch type ('legacy'/'ovs'), MAC pool, fencing rules, and metadata for a cluster."
    ),
)
def ovirt_cluster_update(
    name_or_id: str,
    name: str | None = None,
    description: str | None = None,
    comment: str | None = None,
    cpu_type: str | None = None,
    compatibility_version: str | None = None,
    migration_auto_converge: str | None = None,
    migration_compressed: str | None = None,
    migration_encrypted: str | None = None,
    migration_bandwidth_method: str | None = None,
    migration_bandwidth_custom_value: int | None = None,
    migration_parallel_policy: str | None = None,
    migration_custom_parallel: int | None = None,
    migration_policy_id: str | None = None,
    scheduling_policy_id: str | None = None,
    scheduling_policy_name: str | None = None,
    scheduling_policy_properties: dict[str, str] | None = None,
    ballooning_enabled: bool | None = None,
    ha_reservation: bool | None = None,
    ksm_enabled: bool | None = None,
    memory_overcommit_percent: int | None = None,
    error_handling: str | None = None,
    switch_type: str | None = None,
    mac_pool_id: str | None = None,
    fencing_enabled: bool | None = None,
    skip_fencing_if_connectivity_broken: bool | None = None,
    skip_fencing_if_sd_active: bool | None = None,
    firewall_type: str | None = None,
    confirm: bool = False,
    dry_run: bool = False,
) -> ClusterDetail:
    """Update settings and policies of an existing virtualization cluster."""
    return update_cluster_tool(
        name_or_id=name_or_id,
        name=name,
        description=description,
        comment=comment,
        cpu_type=cpu_type,
        compatibility_version=compatibility_version,
        migration_auto_converge=migration_auto_converge,
        migration_compressed=migration_compressed,
        migration_encrypted=migration_encrypted,
        migration_bandwidth_method=migration_bandwidth_method,
        migration_bandwidth_custom_value=migration_bandwidth_custom_value,
        migration_parallel_policy=migration_parallel_policy,
        migration_custom_parallel=migration_custom_parallel,
        migration_policy_id=migration_policy_id,
        scheduling_policy_id=scheduling_policy_id,
        scheduling_policy_name=scheduling_policy_name,
        scheduling_policy_properties=scheduling_policy_properties,
        ballooning_enabled=ballooning_enabled,
        ha_reservation=ha_reservation,
        ksm_enabled=ksm_enabled,
        memory_overcommit_percent=memory_overcommit_percent,
        error_handling=error_handling,
        switch_type=switch_type,
        mac_pool_id=mac_pool_id,
        fencing_enabled=fencing_enabled,
        skip_fencing_if_connectivity_broken=skip_fencing_if_connectivity_broken,
        skip_fencing_if_sd_active=skip_fencing_if_sd_active,
        firewall_type=firewall_type,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_cluster_sync_all_networks",
    description=(
        "Synchronize logical networks across all hypervisor hosts in a cluster. "
        "In Safe Mode (default), confirm=True is required. Set dry_run=True to preview without syncing."
    ),
)
def ovirt_cluster_sync_all_networks(
    name_or_id: str,
    dry_run: bool = False,
    confirm: bool = False,
) -> ClusterOperationResult:
    """Synchronize logical networks across all hosts in a cluster."""
    return sync_all_cluster_networks_tool(name_or_id=name_or_id, dry_run=dry_run, confirm=confirm)


@mcp.tool(
    name="ovirt_cluster_reset_emulated_machine",
    description=(
        "Reset the default emulated machine type for all hosts and VMs in a cluster. "
        "In Safe Mode (default), confirm=True is required. Set dry_run=True to preview without resetting."
    ),
)
def ovirt_cluster_reset_emulated_machine(
    name_or_id: str,
    dry_run: bool = False,
    confirm: bool = False,
) -> ClusterOperationResult:
    """Reset default emulated machine type in a cluster."""
    return reset_cluster_emulated_machine_tool(
        name_or_id=name_or_id, dry_run=dry_run, confirm=confirm
    )


@mcp.tool(
    name="ovirt_scheduling_policy_list",
    description=(
        "List all workload scheduling policies defined in oVirt / OLVM (e.g. evenly_distributed, "
        "power_saving, vm_evenly_distributed, cluster_maintenance, none)."
    ),
)
def ovirt_scheduling_policy_list(
    search: str | None = None,
) -> list[SchedulingPolicySummary]:
    """List cluster workload scheduling policies."""
    return list_scheduling_policies_tool(search=search)


@mcp.tool(
    name="ovirt_scheduling_policy_get",
    description=(
        "Retrieve detailed parameters, configurable threshold properties (e.g. HighUtilization, "
        "LowUtilization, CpuOverCommitDurationMinutes), and filter/weight/load-balancing units "
        "of a specific scheduling policy by name or UUID."
    ),
)
def ovirt_scheduling_policy_get(
    name_or_id: str,
) -> SchedulingPolicyDetail:
    """Retrieve detailed scheduling policy configuration."""
    return get_scheduling_policy_tool(name_or_id=name_or_id)


@mcp.tool(
    name="ovirt_datacenter_list",
    description=(
        "List all Data Centers in oVirt / OLVM with status (up/uninitialized), storage type "
        "(shared/local), compatibility version, and quota mode."
    ),
)
def ovirt_datacenter_list(search: str | None = None) -> list[DataCenterSummary]:
    """List Data Centers in the virtualization environment."""
    return list_datacenters_tool(search=search)


@mcp.tool(
    name="ovirt_datacenter_get",
    description=(
        "Retrieve complete specification of a Data Center including attached clusters, "
        "attached Storage Domains, and defined logical networks."
    ),
)
def ovirt_datacenter_get(name_or_id: str) -> DataCenterDetail:
    """Get detailed specification of a Data Center."""
    return get_datacenter_tool(name_or_id=name_or_id)


@mcp.tool(
    name="ovirt_datacenter_clean_finished_tasks",
    description=(
        "Clean finished asynchronous tasks for a Data Center to free engine memory and task tables. "
        "In Safe Mode (default), confirm=True is required. Set dry_run=True to preview without cleaning."
    ),
)
def ovirt_datacenter_clean_finished_tasks(
    name_or_id: str,
    dry_run: bool = False,
    confirm: bool = False,
) -> DataCenterOperationResult:
    """Clean finished asynchronous tasks for a Data Center."""
    return clean_finished_tasks_datacenter_tool(
        name_or_id=name_or_id, dry_run=dry_run, confirm=confirm
    )


@mcp.tool(
    name="ovirt_quota_list",
    description=(
        "List resource quotas defined across Data Centers or within a specific Data Center."
    ),
)
def ovirt_quota_list(data_center: str | None = None) -> list[QuotaSummary]:
    """List resource quotas."""
    return list_quotas_tool(data_center=data_center)


@mcp.tool(
    name="ovirt_quota_get",
    description=(
        "Retrieve technical limits of a quota, including cluster compute ceilings "
        "(vCPU, memory) and Storage Domain capacity limits."
    ),
)
def ovirt_quota_get(
    name_or_id: str,
    data_center: str | None = None,
) -> QuotaDetail:
    """Get detailed quota limits."""
    return get_quota_tool(name_or_id=name_or_id, data_center=data_center)


@mcp.tool(
    name="ovirt_quota_create",
    description=(
        "Create a new resource quota in a Data Center to enforce cluster compute and storage limits. "
        "Supports dry_run and safe-mode confirmation."
    ),
)
def ovirt_quota_create(
    name: str,
    data_center: str,
    description: str | None = None,
    confirm: bool = False,
    dry_run: bool = False,
) -> QuotaResult:
    """Create a new quota in a Data Center."""
    return create_quota_tool(
        name=name,
        data_center=data_center,
        description=description,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_quota_delete",
    description=(
        "Delete a resource quota from a Data Center. Protected by safe-mode confirmation. "
        "The system Default quota is protected from removal. Supports dry_run simulation."
    ),
)
def ovirt_quota_delete(
    name_or_id: str,
    data_center: str,
    confirm: bool = False,
    dry_run: bool = False,
) -> QuotaResult:
    """Delete a quota from a Data Center."""
    return delete_quota_tool(
        name_or_id=name_or_id,
        data_center=data_center,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_network_list",
    description=(
        "List logical networks across Data Centers or filtered by Data Center, "
        "including 802.1Q VLAN encapsulation tag, MTU, and status."
    ),
)
def ovirt_network_list(data_center: str | None = None) -> list[LogicalNetworkSummary]:
    """List logical networks."""
    return list_logical_networks_tool(data_center=data_center)


@mcp.tool(
    name="ovirt_network_get",
    description=(
        "Retrieve detailed configuration, VLAN tag, MTU, STP state, port isolation, "
        "usages, and associated vNIC profile names for a specific logical network."
    ),
)
def ovirt_network_get(name_or_id: str) -> LogicalNetworkDetail:
    """Retrieve detailed configuration for a logical network."""
    return get_logical_network_tool(name_or_id=name_or_id)


@mcp.tool(
    name="ovirt_network_create",
    description=(
        "Create a new logical network in a Data Center with optional VLAN tagging and custom MTU. "
        "Supports dry_run and safe-mode confirmation."
    ),
)
def ovirt_network_create(
    name: str,
    data_center: str,
    vlan_id: int | None = None,
    mtu: int | None = None,
    description: str | None = None,
    confirm: bool = False,
    dry_run: bool = False,
) -> LogicalNetworkResult:
    """Create a new logical network."""
    return create_logical_network_tool(
        name=name,
        data_center=data_center,
        vlan_id=vlan_id,
        mtu=mtu,
        description=description,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_network_delete",
    description=(
        "Delete a logical network from a Data Center. Protected by safe-mode confirmation. "
        "The management network 'ovirtmgmt' is protected from deletion. Supports dry_run simulation."
    ),
)
def ovirt_network_delete(
    name_or_id: str,
    data_center: str | None = None,
    confirm: bool = False,
    dry_run: bool = False,
) -> LogicalNetworkResult:
    """Delete a logical network."""
    return delete_logical_network_tool(
        name_or_id=name_or_id,
        data_center=data_center,
        confirm=confirm,
        dry_run=dry_run,
    )


# =========================================================================
# Inventory Tags Tools
# =========================================================================


@mcp.tool(
    name="ovirt_tag_list",
    description="List hierarchical inventory tags in the oVirt / OLVM virtualization environment.",
)
def ovirt_tag_list(search: str | None = None) -> list[TagSummary]:
    """List inventory tags."""
    return list_tags_tool(search=search)


@mcp.tool(
    name="ovirt_tag_create",
    description=(
        "Create a new inventory tag in oVirt / OLVM with optional parent hierarchical nesting. "
        "Supports dry_run and safe-mode confirmation."
    ),
)
def ovirt_tag_create(
    name: str,
    description: str | None = None,
    parent: str | None = None,
    confirm: bool = False,
    dry_run: bool = False,
) -> TagResult:
    """Create a new inventory tag."""
    return create_tag_tool(
        name=name,
        description=description,
        parent=parent,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_tag_delete",
    description=(
        "Delete an inventory tag from oVirt / OLVM. Protected by safe-mode confirmation. "
        "System root tag is protected. Supports dry_run simulation."
    ),
)
def ovirt_tag_delete(
    name_or_id: str,
    confirm: bool = False,
    dry_run: bool = False,
) -> TagResult:
    """Delete an inventory tag."""
    return delete_tag_tool(
        name_or_id=name_or_id,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_vm_tag_assign",
    description="Assign an inventory tag to a virtual machine. Supports dry_run and safe-mode confirmation.",
)
def ovirt_vm_tag_assign(
    vm_name_or_id: str,
    tag_name_or_id: str,
    confirm: bool = False,
    dry_run: bool = False,
) -> TagAssignmentResult:
    """Assign an inventory tag to a VM."""
    return assign_vm_tag_tool(
        vm_name_or_id=vm_name_or_id,
        tag_name_or_id=tag_name_or_id,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_vm_tag_unassign",
    description="Unassign an inventory tag from a virtual machine. Supports dry_run and safe-mode confirmation.",
)
def ovirt_vm_tag_unassign(
    vm_name_or_id: str,
    tag_name_or_id: str,
    confirm: bool = False,
    dry_run: bool = False,
) -> TagAssignmentResult:
    """Unassign an inventory tag from a VM."""
    return unassign_vm_tag_tool(
        vm_name_or_id=vm_name_or_id,
        tag_name_or_id=tag_name_or_id,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_host_tag_assign",
    description="Assign an inventory tag to a hypervisor host. Supports dry_run and safe-mode confirmation.",
)
def ovirt_host_tag_assign(
    host_name_or_id: str,
    tag_name_or_id: str,
    confirm: bool = False,
    dry_run: bool = False,
) -> TagAssignmentResult:
    """Assign an inventory tag to a host."""
    return assign_host_tag_tool(
        host_name_or_id=host_name_or_id,
        tag_name_or_id=tag_name_or_id,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_host_tag_unassign",
    description="Unassign an inventory tag from a hypervisor host. Supports dry_run and safe-mode confirmation.",
)
def ovirt_host_tag_unassign(
    host_name_or_id: str,
    tag_name_or_id: str,
    confirm: bool = False,
    dry_run: bool = False,
) -> TagAssignmentResult:
    """Unassign an inventory tag from a host."""
    return unassign_host_tag_tool(
        host_name_or_id=host_name_or_id,
        tag_name_or_id=tag_name_or_id,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_user_tag_list",
    description="List inventory tags assigned to an oVirt / OLVM user.",
)
def ovirt_user_tag_list(user_name_or_id: str) -> list[TagSummary]:
    """List inventory tags assigned to a user."""
    return list_user_tags_tool(user_name_or_id=user_name_or_id)


@mcp.tool(
    name="ovirt_user_tag_assign",
    description="Assign an inventory tag to an oVirt / OLVM user. Supports dry_run and safe-mode confirmation.",
)
def ovirt_user_tag_assign(
    user_name_or_id: str,
    tag_name_or_id: str,
    confirm: bool = False,
    dry_run: bool = False,
) -> TagAssignmentResult:
    """Assign an inventory tag to a user."""
    return assign_user_tag_tool(
        user_name_or_id=user_name_or_id,
        tag_name_or_id=tag_name_or_id,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_user_tag_unassign",
    description="Unassign an inventory tag from an oVirt / OLVM user. Supports dry_run and safe-mode confirmation.",
)
def ovirt_user_tag_unassign(
    user_name_or_id: str,
    tag_name_or_id: str,
    confirm: bool = False,
    dry_run: bool = False,
) -> TagAssignmentResult:
    """Unassign an inventory tag from a user."""
    return unassign_user_tag_tool(
        user_name_or_id=user_name_or_id,
        tag_name_or_id=tag_name_or_id,
        confirm=confirm,
        dry_run=dry_run,
    )


# =========================================================================
# Host Network Bonding Tools
# =========================================================================


@mcp.tool(
    name="ovirt_host_bond_create",
    description=(
        "Create a bonded network interface on a hypervisor host combining 2 or more physical interfaces. "
        "Supports active-backup, 802.3ad (LACP), balance-rr, and custom bond modes."
    ),
)
def ovirt_host_bond_create(
    host_name_or_id: str,
    bond_name: str,
    slaves: list[str],
    mode: str = "active-backup",
    confirm: bool = False,
    dry_run: bool = False,
) -> HostBondResult:
    """Create a network bond interface on a host."""
    return create_host_bond_tool(
        host_name_or_id=host_name_or_id,
        bond_name=bond_name,
        slaves=slaves,
        mode=mode,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_host_bond_delete",
    description=(
        "Delete a network bond interface from a hypervisor host, releasing slave interfaces back to standalone mode. "
        "Protected by safe-mode confirmation (confirm=True)."
    ),
)
def ovirt_host_bond_delete(
    host_name_or_id: str,
    bond_name: str,
    confirm: bool = False,
    dry_run: bool = False,
) -> HostBondResult:
    """Delete a network bond interface from a host."""
    return delete_host_bond_tool(
        host_name_or_id=host_name_or_id,
        bond_name=bond_name,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_system_events",
    description=(
        "Retrieve global audit log events, errors, alerts, and operational messages across the "
        "entire virtualization environment (hosts, VMs, storage domains, clusters). "
        "Supports filtering by severity ('alert', 'error', 'warning', 'normal'), search query, "
        "and pagination with max_events (1-500) and from_event_id."
    ),
)
def ovirt_system_events(
    max_events: int = 50,
    severity: str | None = None,
    search: str | None = None,
    from_event_id: int | None = None,
) -> list[SystemEvent]:
    """Retrieve global system audit events and diagnostic logs."""
    return list_system_events_tool(
        max_events=max_events,
        severity=severity,
        search=search,
        from_event_id=from_event_id,
    )


# ── User and Authorization Tools (Tools 106-113) ─────────────────────────────


@mcp.tool(
    name="ovirt_user_list",
    description=(
        "List user accounts registered in oVirt / OLVM across all authorization domains. "
        "Supports filtering via search query (e.g. 'usrname = admin*') and max_results limit."
    ),
)
def ovirt_user_list(
    search: str | None = None,
    max_results: int = 100,
) -> list[UserSummary]:
    """List users registered in oVirt / OLVM."""
    return list_users_tool(search=search, max_results=max_results)


@mcp.tool(
    name="ovirt_user_get",
    description=(
        "Retrieve detailed account information for a specific user, including assigned authorization "
        "roles and total permission grants count. Accepts username (e.g. 'admin@internal-authz') or UUID."
    ),
)
def ovirt_user_get(
    name_or_id: str,
) -> UserDetail:
    """Retrieve detailed user account information."""
    return get_user_tool(name_or_id=name_or_id)


@mcp.tool(
    name="ovirt_user_add",
    description=(
        "Import and register a user from an authorization domain/realm (e.g. 'internal-authz', LDAP, AD) "
        "into the virtualization engine. Recommended enterprise practice for provisioning dedicated "
        "least-privilege MCP service accounts (e.g. 'mcp-service'). Supports dry_run and safe-mode confirmation."
    ),
)
def ovirt_user_add(
    user_name: str,
    domain: str,
    principal: str | None = None,
    confirm: bool = False,
    dry_run: bool = False,
) -> UserResult:
    """Register a new user from an authorization domain into oVirt."""
    return add_user_tool(
        user_name=user_name,
        domain=domain,
        principal=principal,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_user_delete",
    description=(
        "De-register and remove a user account from oVirt / OLVM. "
        "Protected by Safe Mode (confirm=True required) and lockout protection (rejects deleting admin accounts). "
        "Supports dry_run simulation."
    ),
)
def ovirt_user_delete(
    name_or_id: str,
    confirm: bool = False,
    dry_run: bool = False,
) -> UserResult:
    """Remove a user account from oVirt / OLVM."""
    return delete_user_tool(
        name_or_id=name_or_id,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_role_list",
    description=(
        "List authorization roles defined in oVirt / OLVM (e.g. SuperUser, DataCenterAdmin, ClusterAdmin, "
        "UserRole, PowerUserRole). Can filter by administrative roles only or user roles only."
    ),
)
def ovirt_role_list(
    administrative: bool | None = None,
) -> list[RoleSummary]:
    """List authorization roles."""
    return list_roles_tool(administrative=administrative)


@mcp.tool(
    name="ovirt_role_add",
    description=(
        "Create a new custom authorization role with granular operational permits. "
        "Enables enterprise least-privilege governance (e.g. 'BackupOperator', 'DevOpsEngineer'). "
        "Supports dry_run and safe-mode confirmation."
    ),
)
def ovirt_role_add(
    name: str,
    description: str | None = None,
    administrative: bool = False,
    permits: list[str] | None = None,
    confirm: bool = False,
    dry_run: bool = False,
) -> RoleResult:
    """Create a new authorization role."""
    return add_role_tool(
        name=name,
        description=description,
        administrative=administrative,
        permits=permits,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_role_delete",
    description=(
        "Delete a custom authorization role from oVirt / OLVM. "
        "Protected by Safe Mode (confirm=True required) and immutability guard (built-in system roles cannot be deleted). "
        "Supports dry_run simulation."
    ),
)
def ovirt_role_delete(
    name_or_id: str,
    confirm: bool = False,
    dry_run: bool = False,
) -> RoleResult:
    """Delete a custom authorization role."""
    return delete_role_tool(
        name_or_id=name_or_id,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_permission_list",
    description=(
        "List authorization permissions granted to users across the virtualization environment. "
        "Supports filtering by specific user (username or UUID) and/or role (role name or UUID)."
    ),
)
def ovirt_permission_list(
    user_name_or_id: str | None = None,
    role_name_or_id: str | None = None,
) -> list[PermissionSummary]:
    """List authorization permissions across the system or for a specific user/role."""
    return list_permissions_tool(
        user_name_or_id=user_name_or_id,
        role_name_or_id=role_name_or_id,
    )


@mcp.tool(
    name="ovirt_permission_add",
    description=(
        "Grant an authorization role to a user on a target entity ('system', 'data_center', 'cluster', "
        "'vm', 'storage_domain'). Supports dry_run and safe-mode confirmation."
    ),
)
def ovirt_permission_add(
    user_name_or_id: str,
    role_name_or_id: str,
    target_type: str = "system",
    target_name_or_id: str | None = None,
    confirm: bool = False,
    dry_run: bool = False,
) -> PermissionResult:
    """Grant an authorization role to a user on a target entity or system-wide."""
    return add_permission_tool(
        user_name_or_id=user_name_or_id,
        role_name_or_id=role_name_or_id,
        target_type=target_type,
        target_name_or_id=target_name_or_id,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_permission_remove",
    description=(
        "Revoke and delete an authorization permission grant from oVirt / OLVM by its permission UUID. "
        "Requires confirm=True in Safe Mode. Supports dry_run simulation."
    ),
)
def ovirt_permission_remove(
    permission_id: str,
    confirm: bool = False,
    dry_run: bool = False,
) -> PermissionResult:
    """Revoke an authorization permission grant."""
    return remove_permission_tool(
        permission_id=permission_id,
        confirm=confirm,
        dry_run=dry_run,
    )


# ── Virtual Machine Pool Tools ───────────────────────────────────────────────


@mcp.tool(
    name="ovirt_vm_pool_list",
    description=(
        "List Virtual Machine Pools (VDI, on-demand pools) defined across clusters in oVirt / OLVM. "
        "Supports filtering by cluster name or UUID, and search query expressions."
    ),
)
def ovirt_vm_pool_list(
    cluster: str | None = None,
    search: str | None = None,
) -> list[VmPoolSummary]:
    """List Virtual Machine Pools."""
    return list_vm_pools_tool(cluster=cluster, search=search)


@mcp.tool(
    name="ovirt_vm_pool_get",
    description=(
        "Retrieve detailed configuration, provisioned size, pre-started standby count, "
        "and names of member virtual machines for a specific VM Pool."
    ),
)
def ovirt_vm_pool_get(name_or_id: str) -> VmPoolDetail:
    """Retrieve detailed specification and member VMs for a VM Pool."""
    return get_vm_pool_tool(name_or_id=name_or_id)


@mcp.tool(
    name="ovirt_vm_pool_create",
    description=(
        "Create a new Virtual Machine Pool from a template on a cluster. "
        "Allows configuring total size, prestarted standby VMs, max VMs per user, and allocation type. "
        "In Safe Mode (default), confirm=True is required. Set dry_run=True to preview without creating the pool."
    ),
)
def ovirt_vm_pool_create(
    name: str,
    cluster: str,
    template: str,
    size: int = 1,
    prestarted_vms: int = 0,
    max_user_vms: int = 1,
    description: str | None = None,
    pool_type: str = "automatic",
    confirm: bool = False,
    dry_run: bool = False,
) -> VmPoolResult:
    """Create a new Virtual Machine Pool."""
    return create_vm_pool_tool(
        name=name,
        cluster=cluster,
        template=template,
        size=size,
        prestarted_vms=prestarted_vms,
        max_user_vms=max_user_vms,
        description=description,
        pool_type=pool_type,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_vm_pool_update",
    description=(
        "Update Virtual Machine Pool capacity (size), prestarted standby count, max VMs per user, or description. "
        "In Safe Mode (default), confirm=True is required. Set dry_run=True to preview without updating the pool."
    ),
)
def ovirt_vm_pool_update(
    name_or_id: str,
    size: int | None = None,
    prestarted_vms: int | None = None,
    max_user_vms: int | None = None,
    description: str | None = None,
    confirm: bool = False,
    dry_run: bool = False,
) -> VmPoolResult:
    """Update Virtual Machine Pool parameters."""
    return update_vm_pool_tool(
        name_or_id=name_or_id,
        size=size,
        prestarted_vms=prestarted_vms,
        max_user_vms=max_user_vms,
        description=description,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_vm_pool_delete",
    description=(
        "Delete a Virtual Machine Pool from oVirt / OLVM. "
        "In Safe Mode (default), confirm=True is required. Set dry_run=True to preview without deleting the pool."
    ),
)
def ovirt_vm_pool_delete(
    name_or_id: str,
    confirm: bool = False,
    dry_run: bool = False,
) -> VmPoolResult:
    """Delete a Virtual Machine Pool."""
    return delete_vm_pool_tool(name_or_id=name_or_id, confirm=confirm, dry_run=dry_run)


@mcp.tool(
    name="ovirt_vm_pool_allocate_vm",
    description=(
        "Acquire and allocate an available virtual machine from a VM Pool for the caller/user. "
        "In Safe Mode (default), confirm=True is required. Set dry_run=True to preview without allocating a VM."
    ),
)
def ovirt_vm_pool_allocate_vm(
    name_or_id: str,
    confirm: bool = False,
    dry_run: bool = False,
) -> VmPoolResult:
    """Allocate an available virtual machine from a VM Pool."""
    return allocate_vm_pool_vm_tool(name_or_id=name_or_id, confirm=confirm, dry_run=dry_run)


@mcp.tool(
    name="ovirt_vm_checkpoint_list",
    description=("List all CBT (Changed Block Tracking) checkpoints for a virtual machine."),
)
def ovirt_vm_checkpoint_list(vm_name_or_id: str) -> list[VmCheckpointInfo]:
    """List all CBT checkpoints for a virtual machine."""
    return list_vm_checkpoints_tool(vm_name_or_id=vm_name_or_id)


@mcp.tool(
    name="ovirt_vm_checkpoint_get",
    description=("Get details of a specific CBT checkpoint on a virtual machine."),
)
def ovirt_vm_checkpoint_get(
    vm_name_or_id: str,
    checkpoint_id: str,
) -> VmCheckpointInfo:
    """Get details of a specific CBT checkpoint."""
    return get_vm_checkpoint_tool(
        vm_name_or_id=vm_name_or_id,
        checkpoint_id=checkpoint_id,
    )


@mcp.tool(
    name="ovirt_vm_checkpoint_delete",
    description=(
        "Delete a CBT checkpoint from a virtual machine (removes block tracking metadata). "
        "In Safe Mode (default), confirm=True is required. Set dry_run=True to preview without deleting."
    ),
)
def ovirt_vm_checkpoint_delete(
    vm_name_or_id: str,
    checkpoint_id: str,
    confirm: bool = False,
    dry_run: bool = False,
) -> BackupOperationResult:
    """Delete a CBT checkpoint from a virtual machine."""
    return delete_vm_checkpoint_tool(
        vm_name_or_id=vm_name_or_id,
        checkpoint_id=checkpoint_id,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_vm_backup_list",
    description=("List all backup sessions (active or completed) for a virtual machine."),
)
def ovirt_vm_backup_list(vm_name_or_id: str) -> list[VmBackupInfo]:
    """List all backup sessions for a virtual machine."""
    return list_vm_backups_tool(vm_name_or_id=vm_name_or_id)


@mcp.tool(
    name="ovirt_vm_backup_get",
    description=("Get details and current phase of a specific VM backup session."),
)
def ovirt_vm_backup_get(
    vm_name_or_id: str,
    backup_id: str,
) -> VmBackupInfo:
    """Get details of a specific VM backup session."""
    return get_vm_backup_tool(
        vm_name_or_id=vm_name_or_id,
        backup_id=backup_id,
    )


@mcp.tool(
    name="ovirt_vm_backup_start",
    description=(
        "Initiate a live VM backup session (full backup or incremental CBT backup). "
        "In Safe Mode (default), confirm=True is required. Set dry_run=True to preview without starting the backup."
    ),
)
def ovirt_vm_backup_start(
    vm_name_or_id: str,
    from_checkpoint_id: str | None = None,
    disk_ids: list[str] | None = None,
    description: str | None = None,
    confirm: bool = False,
    dry_run: bool = False,
) -> BackupOperationResult:
    """Initiate a live VM backup session."""
    return start_vm_backup_tool(
        vm_name_or_id=vm_name_or_id,
        from_checkpoint_id=from_checkpoint_id,
        disk_ids=disk_ids,
        description=description,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_vm_backup_finalize",
    description=(
        "Finalize a VM backup session after data transfer completes (releases scratch disks/merges). "
        "In Safe Mode (default), confirm=True is required. Set dry_run=True to preview without finalizing."
    ),
)
def ovirt_vm_backup_finalize(
    vm_name_or_id: str,
    backup_id: str,
    confirm: bool = False,
    dry_run: bool = False,
) -> BackupOperationResult:
    """Finalize a VM backup session."""
    return finalize_vm_backup_tool(
        vm_name_or_id=vm_name_or_id,
        backup_id=backup_id,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_job_list",
    description=(
        "List asynchronous engine jobs (tasks, operations, migrations, disk operations) "
        "with execution status, timestamps, and initiator."
    ),
)
def ovirt_job_list(
    status: str | None = None,
    max_jobs: int = 50,
) -> list[JobSummary]:
    """List asynchronous engine jobs."""
    return list_jobs_tool(status=status, max_jobs=max_jobs)


@mcp.tool(
    name="ovirt_job_get",
    description=(
        "Get detailed information and step-by-step execution progress for a specific asynchronous engine job."
    ),
)
def ovirt_job_get(
    job_id: str,
) -> JobDetail:
    """Get detailed asynchronous engine job information and progress steps."""
    return get_job_tool(job_id=job_id)


@mcp.tool(
    name="ovirt_disk_get",
    description=(
        "Retrieve detailed information about a single virtual disk by name/alias or UUID, "
        "including capacity, status, hosting storage domain, and I/O performance telemetry."
    ),
)
def ovirt_disk_get(
    name_or_id: str,
) -> DiskDetail:
    """Retrieve detailed virtual disk information."""
    return get_disk_tool(name_or_id=name_or_id)


@mcp.tool(
    name="ovirt_disk_delete",
    description=(
        "Permanently delete a virtual disk from its storage domain in oVirt / OLVM. "
        "Requires confirm=True in Safe Mode."
    ),
)
def ovirt_disk_delete(
    name_or_id: str,
    dry_run: bool = False,
    confirm: bool = False,
) -> DiskDeleteResult:
    """Delete a virtual disk."""
    return delete_disk_tool(name_or_id=name_or_id, dry_run=dry_run, confirm=confirm)


@mcp.tool(
    name="ovirt_disk_update",
    description=(
        "Update metadata and attributes of an existing virtual disk (alias / display name, "
        "description, wipe_after_delete zeroing flag, shareable multi-VM flag, or read_only flag)."
    ),
)
def ovirt_disk_update(
    name_or_id: str,
    alias: str | None = None,
    description: str | None = None,
    wipe_after_delete: bool | None = None,
    shareable: bool | None = None,
    read_only: bool | None = None,
    confirm: bool = False,
    dry_run: bool = False,
) -> DiskDetail:
    """Update virtual disk attributes."""
    return update_disk_tool(
        name_or_id=name_or_id,
        alias=alias,
        description=description,
        wipe_after_delete=wipe_after_delete,
        shareable=shareable,
        read_only=read_only,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_vm_clone",
    description=(
        "Clone an existing virtual machine to create a new independent VM with optional target cluster, "
        "storage domain, and snapshot collapsing. "
        "In Safe Mode (default), confirm=True is required. Set dry_run=True to preview without creating the clone."
    ),
)
def ovirt_vm_clone(
    source_name_or_id: str,
    new_name: str,
    cluster: str | None = None,
    storage_domain: str | None = None,
    discard_snapshots: bool = False,
    wait: bool = False,
    timeout_seconds: int = 120,
    dry_run: bool = False,
    confirm: bool = False,
) -> VmCloneResult:
    """Clone an existing virtual machine."""
    return clone_vm_tool(
        source_name_or_id=source_name_or_id,
        new_name=new_name,
        cluster=cluster,
        storage_domain=storage_domain,
        discard_snapshots=discard_snapshots,
        wait=wait,
        timeout_seconds=timeout_seconds,
        dry_run=dry_run,
        confirm=confirm,
    )


@mcp.tool(
    name="ovirt_cluster_create",
    description=(
        "Create a new virtualization cluster in a target Data Center in oVirt / OLVM with optional "
        "scheduling policy, threshold properties (HighUtilization 50-99%, LowUtilization 0-49%, "
        "CpuOverCommitDurationMinutes in minutes, VCpuToPhysicalCpuRatio as decimal ratio 0.0-2.9 NOT percentage), "
        "memory ballooning, HA reservation, KSM de-duplication, fencing, and network switch configuration."
    ),
)
def ovirt_cluster_create(
    name: str,
    data_center: str,
    cpu_type: str | None = None,
    description: str | None = None,
    comment: str | None = None,
    compatibility_version: str | None = None,
    scheduling_policy_id: str | None = None,
    scheduling_policy_name: str | None = None,
    scheduling_policy_properties: dict[str, str] | None = None,
    ballooning_enabled: bool | None = None,
    ha_reservation: bool | None = None,
    ksm_enabled: bool | None = None,
    fencing_enabled: bool | None = None,
    switch_type: str | None = None,
    memory_overcommit_percent: int | None = None,
    error_handling: str | None = None,
    mac_pool_id: str | None = None,
    confirm: bool = False,
    dry_run: bool = False,
) -> ClusterOperationResult:
    """Create a new virtualization cluster."""
    return create_cluster_tool(
        name=name,
        data_center=data_center,
        cpu_type=cpu_type,
        description=description,
        comment=comment,
        compatibility_version=compatibility_version,
        scheduling_policy_id=scheduling_policy_id,
        scheduling_policy_name=scheduling_policy_name,
        scheduling_policy_properties=scheduling_policy_properties,
        ballooning_enabled=ballooning_enabled,
        ha_reservation=ha_reservation,
        ksm_enabled=ksm_enabled,
        fencing_enabled=fencing_enabled,
        switch_type=switch_type,
        memory_overcommit_percent=memory_overcommit_percent,
        error_handling=error_handling,
        mac_pool_id=mac_pool_id,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_cluster_delete",
    description=(
        "Delete an empty virtualization cluster from oVirt / OLVM. "
        "Validates that no hosts or virtual machines remain in the cluster. "
        "Requires confirm=True in Safe Mode."
    ),
)
def ovirt_cluster_delete(
    name_or_id: str,
    dry_run: bool = False,
    confirm: bool = False,
) -> ClusterOperationResult:
    """Delete an empty virtualization cluster."""
    return delete_cluster_tool(name_or_id=name_or_id, dry_run=dry_run, confirm=confirm)


@mcp.tool(
    name="ovirt_datacenter_create",
    description="Create a new Data Center in oVirt / OLVM with shared or local storage configuration.",
)
def ovirt_datacenter_create(
    name: str,
    local_storage: bool = False,
    description: str | None = None,
    comment: str | None = None,
    compatibility_version: str | None = None,
    quota_mode: str | None = "disabled",
    confirm: bool = False,
    dry_run: bool = False,
) -> DataCenterOperationResult:
    """Create a new Data Center."""
    return create_datacenter_tool(
        name=name,
        local_storage=local_storage,
        description=description,
        comment=comment,
        compatibility_version=compatibility_version,
        quota_mode=quota_mode,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_datacenter_delete",
    description=(
        "Delete a Data Center from oVirt / OLVM. "
        "Validates that no clusters or storage domains remain unless force=True. "
        "Requires confirm=True in Safe Mode."
    ),
)
def ovirt_datacenter_delete(
    name_or_id: str,
    force: bool = False,
    dry_run: bool = False,
    confirm: bool = False,
) -> DataCenterOperationResult:
    """Delete a Data Center."""
    return delete_datacenter_tool(
        name_or_id=name_or_id,
        force=force,
        dry_run=dry_run,
        confirm=confirm,
    )


@mcp.tool(
    name="ovirt_datacenter_update",
    description="Update settings of an existing Data Center (display name, description, comment, compatibility version, or quota enforcement mode).",
)
def ovirt_datacenter_update(
    name_or_id: str,
    name: str | None = None,
    description: str | None = None,
    comment: str | None = None,
    compatibility_version: str | None = None,
    quota_mode: str | None = None,
    mac_pool_id: str | None = None,
    confirm: bool = False,
    dry_run: bool = False,
) -> DataCenterDetail:
    """Update Data Center configuration."""
    return update_datacenter_tool(
        name_or_id=name_or_id,
        name=name,
        description=description,
        comment=comment,
        compatibility_version=compatibility_version,
        quota_mode=quota_mode,
        mac_pool_id=mac_pool_id,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_host_update",
    description=(
        "Update hypervisor host configuration (display name, comment, cluster relocation while in maintenance, "
        "management IP/FQDN address, SSH port, or SPM priority score)."
    ),
)
def ovirt_host_update(
    name_or_id: str,
    name: str | None = None,
    comment: str | None = None,
    cluster: str | None = None,
    address: str | None = None,
    ssh_port: int | None = None,
    spm_priority: int | None = None,
    confirm: bool = False,
    dry_run: bool = False,
) -> HostDetail:
    """Update hypervisor host configuration."""
    return update_host_tool(
        name_or_id=name_or_id,
        name=name,
        comment=comment,
        cluster=cluster,
        address=address,
        ssh_port=ssh_port,
        spm_priority=spm_priority,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_network_update",
    description=(
        "Update logical network configuration (name, description, comment, VLAN tag, or MTU). "
        "Supports dry_run and safe-mode confirmation."
    ),
)
def ovirt_network_update(
    name_or_id: str,
    name: str | None = None,
    description: str | None = None,
    comment: str | None = None,
    vlan_tag: int | None = None,
    mtu: int | None = None,
    confirm: bool = False,
    dry_run: bool = False,
) -> LogicalNetworkDetail:
    """Update logical network configuration."""
    return update_logical_network_tool(
        name_or_id=name_or_id,
        name=name,
        description=description,
        comment=comment,
        vlan_tag=vlan_tag,
        mtu=mtu,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_template_update",
    description="Update virtual machine template properties (name, description, or comment).",
)
def ovirt_template_update(
    name_or_id: str,
    name: str | None = None,
    description: str | None = None,
    comment: str | None = None,
    confirm: bool = False,
    dry_run: bool = False,
) -> TemplateDetail:
    """Update virtual machine template properties."""
    return update_template_tool(
        name_or_id=name_or_id,
        name=name,
        description=description,
        comment=comment,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_storage_domain_update",
    description=(
        "Update Storage Domain attributes (name, description, comment, warning low space threshold, "
        "or critical space blocking threshold). "
        "In Safe Mode (default), confirm=True is required. Set dry_run=True to preview without executing."
    ),
)
def ovirt_storage_domain_update(
    name_or_id: str,
    name: str | None = None,
    description: str | None = None,
    comment: str | None = None,
    warning_low_space_indicator: int | None = None,
    critical_space_action_blocker: int | None = None,
    dry_run: bool = False,
    confirm: bool = False,
) -> StorageDomainDetail:
    """Update Storage Domain attributes."""
    return update_storage_domain_tool(
        name_or_id=name_or_id,
        name=name,
        description=description,
        comment=comment,
        warning_low_space_indicator=warning_low_space_indicator,
        critical_space_action_blocker=critical_space_action_blocker,
        dry_run=dry_run,
        confirm=confirm,
    )


@mcp.tool(
    name="ovirt_disk_convert",
    description="Convert a virtual disk format between COW (qcow2) and RAW, and set sparse preallocation.",
)
def ovirt_disk_convert(
    name_or_id: str,
    target_format: str,
    sparse: bool | None = None,
    wait: bool = False,
    timeout_seconds: int = 300,
    dry_run: bool = False,
    confirm: bool = False,
) -> DiskOperationResult:
    """Convert virtual disk format (cow vs raw) and sparse allocation."""
    return convert_disk_tool(
        name_or_id=name_or_id,
        target_format=target_format,
        sparse=sparse,
        wait=wait,
        timeout_seconds=timeout_seconds,
        dry_run=dry_run,
        confirm=confirm,
    )


@mcp.tool(
    name="ovirt_disk_lun_refresh",
    description="Refresh capacity and volume status of a direct LUN virtual disk.",
)
def ovirt_disk_lun_refresh(
    name_or_id: str,
    confirm: bool = False,
    dry_run: bool = False,
) -> DiskOperationResult:
    """Refresh direct LUN virtual disk."""
    return refresh_disk_lun_tool(
        name_or_id=name_or_id,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_storage_domain_unregistered_vms_list",
    description="List unregistered virtual machines available on a storage domain (for disaster recovery / re-registration).",
)
def ovirt_storage_domain_unregistered_vms_list(
    storage_domain: str,
) -> list[VmSummary]:
    """List unregistered virtual machines on a storage domain."""
    return list_unregistered_vms_tool(storage_domain=storage_domain)


@mcp.tool(
    name="ovirt_storage_domain_unregistered_vm_register",
    description=(
        "Register an unregistered virtual machine from a storage domain into a target cluster. "
        "In Safe Mode (default), confirm=True is required. Set dry_run=True to preview without executing."
    ),
)
def ovirt_storage_domain_unregistered_vm_register(
    storage_domain: str,
    vm_id: str,
    cluster: str,
    new_name: str | None = None,
    allow_partial_import: bool = False,
    reassign_bad_macs: bool = True,
    dry_run: bool = False,
    confirm: bool = False,
) -> VmCreateResult:
    """Register an unregistered VM into a target cluster."""
    return register_unregistered_vm_tool(
        storage_domain=storage_domain,
        vm_id=vm_id,
        cluster=cluster,
        new_name=new_name,
        allow_partial_import=allow_partial_import,
        reassign_bad_macs=reassign_bad_macs,
        dry_run=dry_run,
        confirm=confirm,
    )


@mcp.tool(
    name="ovirt_host_copy_networks",
    description="Copy logical network setup and NIC configurations from a source host to a target host.",
)
def ovirt_host_copy_networks(
    source_host: str,
    target_host: str,
    dry_run: bool = False,
    confirm: bool = False,
) -> HostLifecycleResult:
    """Copy network configuration between hypervisor hosts."""
    return copy_host_networks_tool(
        source_host=source_host,
        target_host=target_host,
        dry_run=dry_run,
        confirm=confirm,
    )


@mcp.tool(
    name="ovirt_host_approve",
    description="Approve a newly installed hypervisor host for integration into a cluster.",
)
def ovirt_host_approve(
    name_or_id: str,
    cluster: str | None = None,
    activate: bool = True,
    reboot: bool = True,
    confirm: bool = False,
    dry_run: bool = False,
) -> HostLifecycleResult:
    """Approve a pre-installed hypervisor host."""
    return approve_host_tool(
        name_or_id=name_or_id,
        cluster=cluster,
        activate=activate,
        reboot=reboot,
        confirm=confirm,
        dry_run=dry_run,
    )


@mcp.tool(
    name="ovirt_cluster_upgrade",
    description="Manage cluster-wide rolling upgrade (start, stop, or update_progress).",
)
def ovirt_cluster_upgrade(
    name_or_id: str,
    action: str = "start",
    percent_complete: int | None = None,
    correlation_id: str | None = None,
    dry_run: bool = False,
    confirm: bool = False,
) -> ClusterOperationResult:
    """Execute cluster upgrade action (start, stop, update_progress)."""
    return upgrade_cluster_tool(
        name_or_id=name_or_id,
        action=action,
        percent_complete=percent_complete,
        correlation_id=correlation_id,
        dry_run=dry_run,
        confirm=confirm,
    )


@mcp.tool(
    name="ovirt_vm_watchdog_list",
    description="List watchdog devices attached to a virtual machine.",
)
def ovirt_vm_watchdog_list(
    name_or_id: str,
) -> list[VmWatchdogInfo]:
    """List watchdog devices attached to a VM."""
    return list_vm_watchdogs_tool(name_or_id=name_or_id)


@mcp.tool(
    name="ovirt_vm_watchdog_add",
    description=(
        "Add a hardware watchdog device to a virtual machine. "
        "In Safe Mode (default), confirm=True is required. Set dry_run=True to preview without adding the watchdog."
    ),
)
def ovirt_vm_watchdog_add(
    name_or_id: str,
    model: str = "i6300esb",
    action: str = "reset",
    dry_run: bool = False,
    confirm: bool = False,
) -> VmHardwareResult:
    """Add a watchdog device to a virtual machine."""
    return add_vm_watchdog_tool(
        name_or_id=name_or_id,
        model=model,
        action=action,
        dry_run=dry_run,
        confirm=confirm,
    )


@mcp.tool(
    name="ovirt_vm_watchdog_remove",
    description="Remove a watchdog device from a virtual machine.",
)
def ovirt_vm_watchdog_remove(
    name_or_id: str,
    watchdog_id: str | None = None,
    dry_run: bool = False,
    confirm: bool = False,
) -> VmHardwareResult:
    """Remove a watchdog device from a virtual machine."""
    return remove_vm_watchdog_tool(
        name_or_id=name_or_id,
        watchdog_id=watchdog_id,
        dry_run=dry_run,
        confirm=confirm,
    )


@mcp.tool(
    name="ovirt_vm_host_device_list",
    description="List physical host devices (SR-IOV, GPU, PCI passthrough) attached to a virtual machine.",
)
def ovirt_vm_host_device_list(
    name_or_id: str,
) -> list[VmHostDeviceInfo]:
    """List physical host devices attached to a virtual machine."""
    return list_vm_host_devices_tool(name_or_id=name_or_id)


@mcp.tool(
    name="ovirt_vm_host_device_attach",
    description=(
        "Attach a physical host device (PCI passthrough, SR-IOV vGPU) to a virtual machine. "
        "In Safe Mode (default), confirm=True is required. Set dry_run=True to preview without attaching the device."
    ),
)
def ovirt_vm_host_device_attach(
    name_or_id: str,
    host_device_name: str,
    dry_run: bool = False,
    confirm: bool = False,
) -> VmHardwareResult:
    """Attach a physical host device to a virtual machine."""
    return attach_vm_host_device_tool(
        name_or_id=name_or_id,
        host_device_name=host_device_name,
        dry_run=dry_run,
        confirm=confirm,
    )


@mcp.tool(
    name="ovirt_vm_host_device_detach",
    description="Detach a physical host device from a virtual machine.",
)
def ovirt_vm_host_device_detach(
    name_or_id: str,
    host_device_name: str,
    dry_run: bool = False,
    confirm: bool = False,
) -> VmHardwareResult:
    """Detach a physical host device from a virtual machine."""
    return detach_vm_host_device_tool(
        name_or_id=name_or_id,
        host_device_name=host_device_name,
        dry_run=dry_run,
        confirm=confirm,
    )


@mcp.tool(
    name="ovirt_vm_snapshot_clone",
    description=(
        "Create a new independent virtual machine cloned directly from an existing snapshot. "
        "In Safe Mode (default), confirm=True is required. Set dry_run=True to preview without cloning."
    ),
)
def ovirt_vm_snapshot_clone(
    name_or_id: str,
    snapshot_id: str,
    new_name: str,
    cluster: str | None = None,
    wait: bool = False,
    timeout_seconds: int = 180,
    dry_run: bool = False,
    confirm: bool = False,
) -> VmCloneResult:
    """Clone a new virtual machine from a snapshot."""
    return clone_vm_from_snapshot_tool(
        name_or_id=name_or_id,
        snapshot_id=snapshot_id,
        new_name=new_name,
        cluster=cluster,
        wait=wait,
        timeout_seconds=timeout_seconds,
        dry_run=dry_run,
        confirm=confirm,
    )


def check_connection_cli() -> int:
    """Run an interactive pre-flight health check against the configured oVirt engine."""
    import sys

    config = get_config()
    print("=" * 60)
    print("oVirt / OLVM MCP Pre-Flight Health Check")
    print("=" * 60)
    print(f"Target Engine URL: {config.sanitized_url()}")
    print(f"Username:          {config.ovirt_username}")
    print(f"Insecure TLS:      {config.ovirt_insecure}")
    print(f"CA File:           {config.ovirt_ca_file or 'Auto-download / System'}")
    print(f"Safe Mode:         {config.mcp_safe_mode}")
    print(f"Read-Only Mode:    {config.mcp_read_only}")
    print(f"Audit Log File:    {config.ovirt_audit_log_file or 'Disabled'}")
    print("-" * 60)
    print("Testing connection to engine...")

    client = get_client()
    try:
        status_info = client.test_connection()
        print("[OK] Connection SUCCESSFUL!")
        print(f"  Product: {status_info.get('product_name', 'oVirt Engine')}")
        print(f"  Version: {status_info.get('version', 'Unknown')}")
        print(f"  API URL: {status_info.get('url', config.sanitized_url())}")
        print("-" * 60)
        tools_count = len(mcp._tool_manager._tools)
        print(f"[OK] MCP Server Ready: {tools_count} enterprise virtualization tools registered.")
        return 0
    except Exception as exc:
        print(f"[FAILED] Connection FAILED: {exc}", file=sys.stderr)
        return 1


def run_audit_cli() -> int:
    """Execute the SDK parity and coverage audit from CLI."""
    import importlib.util
    import sys
    from pathlib import Path

    audit_script = (
        Path(__file__).resolve().parent.parent.parent / "scripts" / "audit_sdk_coverage.py"
    )
    if audit_script.exists():
        spec = importlib.util.spec_from_file_location("audit_sdk_coverage", audit_script)
        if spec and spec.loader:
            mod = importlib.util.module_from_spec(spec)
            sys.modules["audit_sdk_coverage"] = mod
            spec.loader.exec_module(mod)
            return int(mod.main())

    print("[FAILED] audit_sdk_coverage script not found.", file=sys.stderr)
    return 1


def main() -> None:
    """Run the MCP server over standard I/O (stdio), network HTTP/SSE transport, or pre-flight check."""
    import sys

    args = sys.argv[1:]
    if any(arg in ("--check", "check", "--health", "health") for arg in args):
        sys.exit(check_connection_cli())

    if any(arg in ("--audit", "audit", "--coverage", "coverage") for arg in args):
        sys.exit(run_audit_cli())

    config = get_config()
    transport = config.mcp_transport.strip().lower()

    if transport in ("sse", "streamable-http"):
        logger.info(
            "Starting oVirt/OLVM MCP server in network daemon mode (transport='%s', bind='%s:%d')...",
            transport,
            config.mcp_host,
            config.mcp_port,
        )
        if transport == "streamable-http":
            mcp.run(transport="streamable-http", host=config.mcp_host, port=config.mcp_port)
        else:
            mcp.run(transport="sse", host=config.mcp_host, port=config.mcp_port)
    else:
        logger.info("Starting oVirt/OLVM MCP server in interactive stdio mode...")
        mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
