"""Model Context Protocol (MCP) Server entrypoint for oVirt / OLVM."""

import argparse
import asyncio
import contextlib
import functools
import hmac
import inspect
import json
import logging
import sys
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Annotated, Any

import anyio
from mcp.server.auth.provider import AccessToken, TokenVerifier
from mcp.server.auth.settings import AuthSettings
from mcp.server.mcpserver import Context, MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import CallToolResult, InputRequiredResult
from mcp.types import Tool as MCPTool
from pydantic import AnyHttpUrl, Field

from ovirt_mcp import __version__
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
    HostStorageConnectionInfo,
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
from ovirt_mcp.models.system import SystemStatus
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
from ovirt_mcp.tool_metadata import (
    build_tool_annotations,
    build_tool_title,
    is_tool_enabled,
    reset_current_mcp_context,
    set_current_mcp_context,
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
    get_scheduling_policy_property_specs,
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


class StaticBearerTokenVerifier(TokenVerifier):
    """Constant-time static Bearer token verifier for HTTP/SSE network deployments."""

    def __init__(self, expected_token: str) -> None:
        self._expected_bytes = expected_token.encode("utf-8")

    async def verify_token(self, token: str) -> AccessToken | None:
        """Validate incoming Bearer token using constant-time comparison."""
        if hmac.compare_digest(token.encode("utf-8"), self._expected_bytes):
            return AccessToken(
                token=token,
                client_id="ovirt-mcp-client",
                scopes=["ovirt"],
            )
        return None


@contextlib.asynccontextmanager
async def _server_lifespan(_server: MCPServer[Any]) -> AsyncIterator[None]:
    """Ensure active oVirt SDK connections are gracefully closed on server shutdown."""
    try:
        yield
    finally:
        get_client().close()


class OvirtMCPServer(MCPServer):
    """Enterprise MCPServer subclass providing annotations, profile filtering, progress context, and error mapping."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._tool_profile: str = "full"
        self._tool_groups: str | None = None

    def configure_network_auth(
        self,
        token: str | None,
        host: str,
        port: int,
        transport: str = "network",
    ) -> None:
        """Enable Bearer token verification on HTTP/SSE transports when MCP_AUTH_TOKEN is set."""
        clean_token = token.strip() if token else ""
        if clean_token:
            base_url = AnyHttpUrl(f"http://{host}:{port}")
            self._token_verifier = StaticBearerTokenVerifier(clean_token)
            self.settings.auth = AuthSettings(
                issuer_url=base_url,
                resource_server_url=base_url,
                required_scopes=["ovirt"],
                validate_token_resource=False,
            )
        else:
            self._token_verifier = None
            self.settings.auth = None
            if host not in ("127.0.0.1", "localhost", "::1"):
                logger.warning(
                    "SECURITY WARNING: Starting '%s' transport on non-loopback host '%s:%d' "
                    "without MCP_AUTH_TOKEN configured. Restrict network access or configure MCP_AUTH_TOKEN.",
                    transport,
                    host,
                    port,
                )

    def set_tool_filter(self, profile: str = "full", groups: str | None = None) -> int:
        """Configure tool exposure filters using public MCPServer APIs."""
        is_tool_enabled("ovirt_test_connection", profile=profile, groups=groups)
        self._tool_profile = profile
        self._tool_groups = groups
        registered = self._tool_manager.list_tools()
        return sum(1 for t in registered if is_tool_enabled(t.name, profile=profile, groups=groups))

    async def list_tools(self) -> list[MCPTool]:
        """Return registered tools filtered by active profile and group policy."""
        tools = await super().list_tools()
        return [
            t
            for t in tools
            if is_tool_enabled(t.name, profile=self._tool_profile, groups=self._tool_groups)
        ]

    async def call_tool(
        self,
        name: str,
        arguments: dict[str, Any],
        context: Context[Any, Any] | None = None,
    ) -> CallToolResult | InputRequiredResult:
        """Enforce profile filtering and bind MCP progress context around tool execution."""
        if not is_tool_enabled(name, profile=self._tool_profile, groups=self._tool_groups):
            raise ToolError(f"Tool '{name}' is disabled under profile '{self._tool_profile}'.")

        token = set_current_mcp_context(context)
        should_report = bool(arguments and arguments.get("wait"))
        if should_report and context is not None:
            with contextlib.suppress(Exception):
                await context.report_progress(0.0, 100.0, f"Starting {name}...")
        try:
            result = await super().call_tool(name, arguments, context)
            if should_report and context is not None:
                with contextlib.suppress(Exception):
                    await context.report_progress(100.0, 100.0, f"Completed {name}.")
            return result
        finally:
            reset_current_mcp_context(token)

    def tool(self, *args: Any, **kwargs: Any) -> Any:
        tool_name = kwargs.get("name") or (args[0] if args and isinstance(args[0], str) else None)
        if isinstance(tool_name, str) and tool_name.startswith("ovirt_"):
            if kwargs.get("title") is None:
                kwargs["title"] = build_tool_title(tool_name)
            if kwargs.get("annotations") is None:
                kwargs["annotations"] = build_tool_annotations(tool_name, title=kwargs.get("title"))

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
    title="oVirt / OLVM MCP Server",
    version=__version__,
    website_url="https://github.com/gerilab/ovirt-mcp",
    lifespan=_server_lifespan,
    instructions=(
        "Enterprise MCP server for managing oVirt and Oracle Linux Virtualization Manager (OLVM) "
        "virtualization clusters, virtual machines, storage domains, and networks."
    ),
)


@mcp.tool(
    name="ovirt_test_connection",
    description="Test connection to the oVirt / OLVM Engine and retrieve product version and status.",
)
def ovirt_test_connection() -> SystemStatus:
    """Test connection to the oVirt / OLVM Engine and return health/status info."""
    client = get_client()
    try:
        return SystemStatus(**client.test_connection())
    except Exception as exc:
        logger.warning("Engine connection test failed: %s", exc)
        raise ToolError(f"Connection test failed: {exc}") from exc


@mcp.tool(
    name="ovirt_vm_list",
    description="List virtual machines with optional filtering by cluster, status, or search query.",
)
def ovirt_vm_list(
    cluster: Annotated[
        str | None, Field(description="Optional cluster name to filter virtual machines.")
    ] = None,
    status: Annotated[
        str | None,
        Field(description="Optional VM power status filter (e.g. 'up', 'down', 'paused')."),
    ] = None,
    search_query: Annotated[
        str | None,
        Field(description="Optional raw oVirt engine search expression (e.g. 'name=web*')."),
    ] = None,
    max_results: Annotated[
        int, Field(description="Maximum number of virtual machines to return (default: 100).")
    ] = 100,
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
def ovirt_vm_get(
    name_or_id: Annotated[str, Field(description="Virtual machine name or UUID.")],
    compact: Annotated[
        bool | None,
        Field(
            description="If True, returns a lightweight summary (saving ~75% tokens for smaller LLMs). If False, returns full engineering details. If None, defaults to the server setting (MCP_COMPACT_MODE)."
        ),
    ] = None,
) -> VmDetail | VmCompactDetail:
    """Retrieve detailed configuration and status of a single virtual machine."""
    return get_vm_tool(name_or_id, compact=compact)


@mcp.tool(
    name="ovirt_vm_events",
    description="Retrieve audit history, shutdown causes, error messages, and operational events for a specific virtual machine.",
)
def ovirt_vm_events(
    name_or_id: Annotated[str, Field(description="Virtual machine name or UUID.")],
    max_events: Annotated[
        int, Field(description="Maximum number of events to return (default: 25).")
    ] = 25,
    severity: Annotated[
        str | None,
        Field(description="Optional severity filter (e.g. 'normal', 'warning', 'error', 'alert')."),
    ] = None,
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the virtual machine.")],
    pause: Annotated[bool, Field(description="If True, boots VM into paused state.")] = False,
    use_cloud_init: Annotated[
        bool, Field(description="If True, enables Cloud-Init initialization for this run.")
    ] = False,
    use_sysprep: Annotated[
        bool, Field(description="If True, enables Windows Sysprep initialization for this run.")
    ] = False,
    use_ignition: Annotated[
        bool, Field(description="If True, enables Ignition initialization (CoreOS) for this run.")
    ] = False,
    cloud_init_script: Annotated[
        str | None, Field(description="Run-Once user-data YAML script override.")
    ] = None,
    cloud_init_hostname: Annotated[
        str | None, Field(description="Run-Once guest hostname override.")
    ] = None,
    cloud_init_ssh_keys: Annotated[
        str | None, Field(description="Run-Once authorized SSH public keys override.")
    ] = None,
    cloud_init_password: Annotated[
        str | None, Field(description="Run-Once root/guest user password override.")
    ] = None,
    sysprep_admin_password: Annotated[
        str | None, Field(description="Run-Once Windows administrator password override.")
    ] = None,
    ignition_script: Annotated[
        str | None, Field(description="Run-Once Ignition JSON configuration script override.")
    ] = None,
    wait: Annotated[
        bool,
        Field(
            description="If True, waits synchronously until VM reaches 'up' (or 'paused') state."
        ),
    ] = False,
    timeout_seconds: Annotated[int, Field(description="Maximum time to wait if wait=True.")] = 60,
    dry_run: Annotated[
        bool,
        Field(
            description="If True, simulates the start operation and validates state without powering on."
        ),
    ] = False,
    confirm: Annotated[bool, Field(description="Confirmation flag required in Safe Mode.")] = False,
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the virtual machine.")],
    graceful: Annotated[
        bool,
        Field(
            description="If True (default), initiates a clean operating system shutdown inside the guest through the oVirt/QEMU guest agent (vtools) and ACPI, allowing guest services to terminate cleanly and flush disk buffers. If False, executes an immediate hard power-off."
        ),
    ] = True,
    force: Annotated[
        bool, Field(description="If True, forces stop/shutdown even if backup is running.")
    ] = False,
    confirm: Annotated[
        bool, Field(description="Confirmation flag required in Safe Mode (MCP_SAFE_MODE=true).")
    ] = False,
    wait: Annotated[
        bool, Field(description="If True, waits synchronously until VM reaches 'down' state.")
    ] = False,
    timeout_seconds: Annotated[int, Field(description="Maximum time to wait if wait=True.")] = 60,
    dry_run: Annotated[
        bool,
        Field(
            description="If True, simulates the stop/shutdown and returns projected outcome without changing power state."
        ),
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the virtual machine.")],
    force: Annotated[
        bool, Field(description="If True, forces stop/shutdown even if backup is running.")
    ] = False,
    confirm: Annotated[
        bool, Field(description="Confirmation flag required in Safe Mode (MCP_SAFE_MODE=true).")
    ] = False,
    wait: Annotated[
        bool, Field(description="If True, waits synchronously until VM reaches 'down' state.")
    ] = False,
    timeout_seconds: Annotated[int, Field(description="Maximum time to wait if wait=True.")] = 60,
    dry_run: Annotated[
        bool,
        Field(
            description="If True, simulates the stop/shutdown and returns projected outcome without changing power state."
        ),
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the virtual machine.")],
    force: Annotated[
        bool, Field(description="If True, forces reboot even if a backup is running.")
    ] = False,
    confirm: Annotated[
        bool, Field(description="Confirmation flag required in Safe Mode (MCP_SAFE_MODE=true).")
    ] = False,
    wait: Annotated[
        bool,
        Field(
            description="If True, waits synchronously until VM restarts and returns to 'up' status."
        ),
    ] = False,
    timeout_seconds: Annotated[int, Field(description="Maximum time to wait if wait=True.")] = 60,
    dry_run: Annotated[
        bool,
        Field(
            description="If True, simulates reboot and verifies pre-conditions without resetting the VM."
        ),
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the virtual machine.")],
    dry_run: Annotated[
        bool, Field(description="If True, validates preconditions without executing.")
    ] = False,
    confirm: Annotated[
        bool, Field(description="Confirmation flag for mutation in Safe Mode.")
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the virtual machine.")],
    dry_run: Annotated[
        bool, Field(description="If True, validates preconditions without executing.")
    ] = False,
    confirm: Annotated[
        bool, Field(description="Confirmation flag for mutation in Safe Mode.")
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the virtual machine.")],
    dry_run: Annotated[
        bool, Field(description="If True, validates preconditions without executing.")
    ] = False,
    confirm: Annotated[
        bool, Field(description="Confirmation flag for mutation in Safe Mode.")
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the virtual machine.")],
    dry_run: Annotated[
        bool, Field(description="If True, validates preconditions without executing.")
    ] = False,
    confirm: Annotated[
        bool, Field(description="Confirmation flag for mutation in Safe Mode.")
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the virtual machine.")],
    dry_run: Annotated[
        bool, Field(description="If True, validates preconditions without executing.")
    ] = False,
    confirm: Annotated[
        bool, Field(description="Confirmation flag for mutation in Safe Mode.")
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the virtual machine.")],
    optimize_cpu_settings: Annotated[
        bool, Field(description="Whether to also optimize CPU socket/core topology settings.")
    ] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validates preconditions without executing.")
    ] = False,
    confirm: Annotated[
        bool, Field(description="Confirmation flag for mutation in Safe Mode.")
    ] = False,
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
    name: Annotated[str, Field(description="Unique display name for the new virtual machine.")],
    cluster: Annotated[str, Field(description="Target cluster name or UUID.")],
    template: Annotated[
        str, Field(description="Base template name or UUID (defaults to 'Blank').")
    ] = "Blank",
    memory_mb: Annotated[
        int, Field(description="Allocated RAM in megabytes (defaults to 2048 MB).")
    ] = 2048,
    cpu_cores: Annotated[int, Field(description="Number of cores per socket (defaults to 1).")] = 1,
    cpu_sockets: Annotated[int, Field(description="Number of sockets (defaults to 1).")] = 1,
    description: Annotated[
        str | None, Field(description="Optional comment or description.")
    ] = None,
    os_type: Annotated[
        str | None,
        Field(description="Operating system identifier (e.g. 'rhel_8x64', 'other_linux')."),
    ] = None,
    disk_size_gb: Annotated[
        int | None, Field(description="Optional primary disk size in GB to create and attach.")
    ] = None,
    storage_domain: Annotated[
        str | None, Field(description="Target storage domain for the primary disk (optional).")
    ] = None,
    network_profile: Annotated[
        str | None,
        Field(
            description="Name or UUID of vNIC profile for primary network interface (e.g. 'ovirtmgmt')."
        ),
    ] = None,
    cloud_init_hostname: Annotated[
        str | None, Field(description="Hostname for Linux Cloud-Init guest.")
    ] = None,
    cloud_init_user: Annotated[
        str | None, Field(description="Default username for Linux Cloud-Init.")
    ] = None,
    cloud_init_password: Annotated[
        str | None, Field(description="Password / root password for Linux Cloud-Init.")
    ] = None,
    cloud_init_ssh_keys: Annotated[
        str | None, Field(description="Authorized public SSH key(s) for authentication.")
    ] = None,
    cloud_init_script: Annotated[
        str | None, Field(description="Custom user-data YAML script (e.g. #cloud-config...).")
    ] = None,
    cloud_init_dns_servers: Annotated[
        str | None, Field(description="Space or comma-separated DNS server IPs.")
    ] = None,
    cloud_init_dns_search: Annotated[str | None, Field(description="DNS search domain.")] = None,
    cloud_init_regenerate_ssh_keys: Annotated[
        bool | None, Field(description="If True, regenerates SSH host keys on first boot.")
    ] = None,
    cloud_init_timezone: Annotated[
        str | None,
        Field(description="Timezone string for Linux guest (e.g. 'UTC', 'Europe/Budapest')."),
    ] = None,
    sysprep_domain: Annotated[
        str | None, Field(description="Active Directory domain to join for Windows guest.")
    ] = None,
    sysprep_active_directory_ou: Annotated[
        str | None, Field(description="Active Directory Organizational Unit.")
    ] = None,
    sysprep_admin_password: Annotated[
        str | None, Field(description="Administrator password for Windows Sysprep.")
    ] = None,
    sysprep_user_name: Annotated[
        str | None, Field(description="Username for Windows Sysprep.")
    ] = None,
    sysprep_license_key: Annotated[
        str | None, Field(description="Windows product license key.")
    ] = None,
    sysprep_org_name: Annotated[
        str | None, Field(description="Organization name for Windows Sysprep.")
    ] = None,
    sysprep_input_locale: Annotated[
        str | None, Field(description="Windows input locale (e.g. 'en-US').")
    ] = None,
    sysprep_system_locale: Annotated[
        str | None, Field(description="Windows system locale.")
    ] = None,
    sysprep_ui_language: Annotated[str | None, Field(description="Windows UI language.")] = None,
    sysprep_user_locale: Annotated[str | None, Field(description="Windows user locale.")] = None,
    sysprep_custom_script: Annotated[
        str | None, Field(description="Custom unattend script or commands for Sysprep.")
    ] = None,
    sysprep_timezone: Annotated[
        str | None, Field(description="Timezone string for Windows guest.")
    ] = None,
    nic_name: Annotated[
        str | None, Field(description="Interface name to configure (defaults to 'eth0').")
    ] = None,
    nic_boot_protocol: Annotated[
        str | None, Field(description="Network boot protocol ('dhcp', 'static', 'autoconf').")
    ] = None,
    nic_ip_address: Annotated[
        str | None, Field(description="Static IPv4 address for guest.")
    ] = None,
    nic_netmask: Annotated[str | None, Field(description="Subnet mask for static IP.")] = None,
    nic_gateway: Annotated[str | None, Field(description="Default gateway for static IP.")] = None,
    wait: Annotated[
        bool,
        Field(
            description="If True, waits synchronously until VM status is 'down' (fully provisioned/unlocked)."
        ),
    ] = False,
    timeout_seconds: Annotated[int, Field(description="Maximum time to wait if wait=True.")] = 120,
    dry_run: Annotated[
        bool,
        Field(
            description="If True, validates VM parameters and dependencies without creating the VM."
        ),
    ] = False,
    confirm: Annotated[bool, Field(description="Confirmation flag required in Safe Mode.")] = False,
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the virtual machine.")],
    clear: Annotated[
        bool, Field(description="If True, removes all initialization settings from the VM.")
    ] = False,
    cloud_init_hostname: Annotated[
        str | None, Field(description="Hostname for Linux Cloud-Init guest.")
    ] = None,
    cloud_init_user: Annotated[
        str | None, Field(description="Default username for Linux Cloud-Init.")
    ] = None,
    cloud_init_password: Annotated[
        str | None, Field(description="Password / root password for Linux Cloud-Init.")
    ] = None,
    cloud_init_ssh_keys: Annotated[
        str | None, Field(description="Authorized public SSH key(s) for authentication.")
    ] = None,
    cloud_init_script: Annotated[
        str | None, Field(description="Custom user-data YAML script (e.g. #cloud-config...).")
    ] = None,
    cloud_init_dns_servers: Annotated[
        str | None, Field(description="Space or comma-separated DNS server IPs.")
    ] = None,
    cloud_init_dns_search: Annotated[str | None, Field(description="DNS search domain.")] = None,
    cloud_init_regenerate_ssh_keys: Annotated[
        bool | None, Field(description="If True, regenerates SSH host keys on first boot.")
    ] = None,
    cloud_init_timezone: Annotated[
        str | None,
        Field(description="Timezone string for Linux guest (e.g. 'UTC', 'Europe/Budapest')."),
    ] = None,
    sysprep_domain: Annotated[
        str | None, Field(description="Active Directory domain to join for Windows guest.")
    ] = None,
    sysprep_active_directory_ou: Annotated[
        str | None, Field(description="Active Directory Organizational Unit.")
    ] = None,
    sysprep_admin_password: Annotated[
        str | None, Field(description="Administrator password for Windows Sysprep.")
    ] = None,
    sysprep_user_name: Annotated[
        str | None, Field(description="Username for Windows Sysprep.")
    ] = None,
    sysprep_license_key: Annotated[
        str | None, Field(description="Windows product license key.")
    ] = None,
    sysprep_org_name: Annotated[
        str | None, Field(description="Organization name for Windows Sysprep.")
    ] = None,
    sysprep_input_locale: Annotated[
        str | None, Field(description="Windows input locale (e.g. 'en-US').")
    ] = None,
    sysprep_system_locale: Annotated[
        str | None, Field(description="Windows system locale.")
    ] = None,
    sysprep_ui_language: Annotated[str | None, Field(description="Windows UI language.")] = None,
    sysprep_user_locale: Annotated[str | None, Field(description="Windows user locale.")] = None,
    sysprep_custom_script: Annotated[
        str | None, Field(description="Custom unattend script or commands for Sysprep.")
    ] = None,
    sysprep_timezone: Annotated[
        str | None, Field(description="Timezone string for Windows guest.")
    ] = None,
    nic_name: Annotated[
        str | None, Field(description="Interface name to configure (defaults to 'eth0').")
    ] = None,
    nic_boot_protocol: Annotated[
        str | None, Field(description="Network boot protocol ('dhcp', 'static', 'autoconf').")
    ] = None,
    nic_ip_address: Annotated[
        str | None, Field(description="Static IPv4 address for guest.")
    ] = None,
    nic_netmask: Annotated[str | None, Field(description="Subnet mask for static IP.")] = None,
    nic_gateway: Annotated[str | None, Field(description="Default gateway for static IP.")] = None,
    dry_run: Annotated[
        bool, Field(description="If True, simulates changes without writing to oVirt.")
    ] = False,
    confirm: Annotated[
        bool,
        Field(description="Confirmation flag required in Safe Mode when clearing initialization."),
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the virtual machine.")],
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
    name_or_id: Annotated[
        str, Field(description="Display name or UUID of the virtual machine to remove.")
    ],
    detach_only: Annotated[
        bool,
        Field(
            description="If True, attached virtual disks are detached and kept in storage domains rather than deleted."
        ),
    ] = False,
    force: Annotated[
        bool,
        Field(
            description="If True, forces stop if VM is up, and forces removal of locked or protected disks."
        ),
    ] = False,
    confirm: Annotated[
        bool, Field(description="Confirmation flag required in Safe Mode (MCP_SAFE_MODE=true).")
    ] = False,
    wait: Annotated[
        bool,
        Field(description="If True, waits synchronously until the VM is removed from inventory."),
    ] = False,
    timeout_seconds: Annotated[int, Field(description="Maximum time to wait if wait=True.")] = 60,
    dry_run: Annotated[
        bool,
        Field(
            description="If True, simulates deletion and validates state without removing the virtual machine."
        ),
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the virtual machine.")],
    target_host: Annotated[
        str | None,
        Field(
            description="Destination physical host name or UUID. If omitted, engine automatically selects best host."
        ),
    ] = None,
    force: Annotated[
        bool,
        Field(description="If True, forces migration even if VM is configured as non-migratable."),
    ] = False,
    wait: Annotated[
        bool, Field(description="If True, blocks synchronously until migration is complete.")
    ] = False,
    timeout_seconds: Annotated[int, Field(description="Maximum time to wait if wait=True.")] = 120,
    dry_run: Annotated[
        bool,
        Field(
            description="If True, verifies preconditions and simulates migration without moving the virtual machine."
        ),
    ] = False,
    confirm: Annotated[bool, Field(description="Confirmation flag required in Safe Mode.")] = False,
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the virtual machine.")],
    host: Annotated[str, Field(description="Target physical host name or UUID to pin the VM to.")],
    confirm: Annotated[bool, Field(description="Confirmation flag required in Safe Mode.")] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validates host and VM preconditions without pinning.")
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the virtual machine.")],
    confirm: Annotated[bool, Field(description="Confirmation flag required in Safe Mode.")] = False,
    dry_run: Annotated[
        bool,
        Field(description="If True, validates preconditions without modifying placement policy."),
    ] = False,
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
def ovirt_vm_snapshot_list(
    name_or_id: Annotated[str, Field(description="Display name or UUID of the virtual machine.")],
) -> list[VmSnapshotInfo]:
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the virtual machine.")],
    description: Annotated[
        str, Field(description="Informative description or label for the snapshot.")
    ],
    persist_memory: Annotated[
        bool, Field(description="If True, saves running RAM state along with disk state.")
    ] = False,
    wait: Annotated[
        bool,
        Field(
            description="If True, blocks synchronously until snapshot creation completes and reaches 'ok' status."
        ),
    ] = False,
    timeout_seconds: Annotated[int, Field(description="Maximum time to wait if wait=True.")] = 180,
    dry_run: Annotated[
        bool,
        Field(
            description="If True, simulates snapshot creation without altering VM disks or memory."
        ),
    ] = False,
    confirm: Annotated[bool, Field(description="Confirmation flag required in Safe Mode.")] = False,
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the virtual machine.")],
    snapshot_id: Annotated[str, Field(description="UUID of the snapshot to restore.")],
    restore_memory: Annotated[
        bool,
        Field(
            description="If True, restores the saved guest RAM memory state (requires a snapshot created with persist_memory=True)."
        ),
    ] = False,
    confirm: Annotated[
        bool, Field(description="Confirmation flag required in Safe Mode (MCP_SAFE_MODE=true).")
    ] = False,
    wait: Annotated[
        bool,
        Field(
            description="If True, blocks synchronously until restore completes and VM status is 'down'."
        ),
    ] = False,
    timeout_seconds: Annotated[int, Field(description="Maximum time to wait if wait=True.")] = 180,
    dry_run: Annotated[
        bool,
        Field(
            description="If True, validates VM state and snapshot eligibility without reverting."
        ),
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the virtual machine.")],
    snapshot_id: Annotated[str, Field(description="UUID of the snapshot to preview.")],
    restore_memory: Annotated[
        bool,
        Field(
            description="If True, boots / resumes the VM directly from the saved RAM memory state."
        ),
    ] = False,
    confirm: Annotated[
        bool, Field(description="Confirmation flag required in Safe Mode (MCP_SAFE_MODE=true).")
    ] = False,
    wait: Annotated[
        bool,
        Field(
            description="If True, blocks synchronously until snapshot reaches 'in_preview' status."
        ),
    ] = False,
    timeout_seconds: Annotated[int, Field(description="Maximum time to wait if wait=True.")] = 180,
    dry_run: Annotated[
        bool, Field(description="If True, validates preconditions without previewing the snapshot.")
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the virtual machine.")],
    confirm: Annotated[
        bool, Field(description="Confirmation flag required in Safe Mode (MCP_SAFE_MODE=true).")
    ] = False,
    wait: Annotated[
        bool, Field(description="If True, blocks until the preview is fully committed.")
    ] = False,
    timeout_seconds: Annotated[int, Field(description="Maximum time to wait if wait=True.")] = 180,
    dry_run: Annotated[
        bool, Field(description="If True, validates preconditions without committing the snapshot.")
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the virtual machine.")],
    confirm: Annotated[
        bool, Field(description="Confirmation flag required in Safe Mode (MCP_SAFE_MODE=true).")
    ] = False,
    wait: Annotated[
        bool, Field(description="If True, blocks until the preview is completely undone.")
    ] = False,
    timeout_seconds: Annotated[int, Field(description="Maximum time to wait if wait=True.")] = 180,
    dry_run: Annotated[
        bool, Field(description="If True, validates preconditions without undoing the preview.")
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the virtual machine.")],
    snapshot_id: Annotated[str, Field(description="UUID of the snapshot to delete.")],
    confirm: Annotated[
        bool, Field(description="Confirmation flag required in Safe Mode (MCP_SAFE_MODE=true).")
    ] = False,
    wait: Annotated[
        bool,
        Field(
            description="If True, blocks synchronously until snapshot is removed and consolidation completes."
        ),
    ] = False,
    timeout_seconds: Annotated[int, Field(description="Maximum time to wait if wait=True.")] = 180,
    dry_run: Annotated[
        bool, Field(description="If True, validates snapshot existence without deleting.")
    ] = False,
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
def ovirt_vm_cdrom_list(
    name_or_id: Annotated[str, Field(description="Display name or UUID of the virtual machine.")],
) -> list[VmCdromInfo]:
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the virtual machine.")],
    iso_file: Annotated[
        str,
        Field(
            description="Name of the ISO file in the active ISO storage domain (e.g. 'boot.iso')."
        ),
    ],
    cdrom_id: Annotated[
        str | None,
        Field(
            description="Specific CD-ROM device UUID. If omitted, the first available drive is used."
        ),
    ] = None,
    current: Annotated[
        bool | None,
        Field(
            description="If True, applies media change to currently running VM (hot-swap). If False, applies only to persistent configuration for next boot. If None (default), automatically applies to both live and persistent when VM is up."
        ),
    ] = None,
    confirm: Annotated[
        bool, Field(description="Confirmation flag required when MCP_SAFE_MODE is enabled.")
    ] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validate CD-ROM attachment without changing VM media.")
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the virtual machine.")],
    cdrom_id: Annotated[
        str | None,
        Field(
            description="Specific CD-ROM device UUID. If omitted, the first available drive is used."
        ),
    ] = None,
    current: Annotated[
        bool | None,
        Field(
            description="If True, applies media eject to currently running VM (hot-eject). If False, applies only to persistent configuration. If None (default), automatically applies to both live and persistent when VM is up."
        ),
    ] = None,
    confirm: Annotated[
        bool, Field(description="Confirmation flag required when MCP_SAFE_MODE is enabled.")
    ] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validate CD-ROM ejection without changing VM media.")
    ] = False,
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
    storage_domain: Annotated[
        str | None,
        Field(
            description="Optional name or UUID of a specific storage domain to search. If omitted, queries all active ISO storage domains."
        ),
    ] = None,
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
    storage_domain: Annotated[
        str | None, Field(description="Optional storage domain name or UUID to filter disks.")
    ] = None,
    search: Annotated[
        str | None,
        Field(description="Optional oVirt search query (e.g. 'status=ok', 'name=data*')."),
    ] = None,
    vm_name_or_id: Annotated[
        str | None,
        Field(description="Optional VM name or UUID to filter disks attached to a specific VM."),
    ] = None,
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the virtual machine.")],
    disk_id: Annotated[str, Field(description="UUID of the existing floating disk.")],
    interface: Annotated[
        str, Field(description="Interface type ('virtio', 'virtio_scsi', 'sata', 'ide').")
    ] = "virtio",
    bootable: Annotated[
        bool, Field(description="Whether to mark this disk as the primary bootable device.")
    ] = False,
    active: Annotated[
        bool, Field(description="Whether to activate (plug) the disk immediately.")
    ] = True,
    read_only: Annotated[
        bool, Field(description="Whether to mount the disk as read-only.")
    ] = False,
    confirm: Annotated[
        bool, Field(description="Confirmation flag required in Safe Mode (MCP_SAFE_MODE=true).")
    ] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validates attachment eligibility without executing.")
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the virtual machine.")],
    disk_id: Annotated[str, Field(description="UUID of the disk to detach.")],
    confirm: Annotated[
        bool, Field(description="Confirmation flag required in Safe Mode (MCP_SAFE_MODE=true).")
    ] = False,
    wait: Annotated[
        bool, Field(description="If True, blocks until the disk is confirmed detached from the VM.")
    ] = False,
    timeout_seconds: Annotated[int, Field(description="Maximum time to wait if wait=True.")] = 60,
    dry_run: Annotated[
        bool, Field(description="If True, validates detachment eligibility without executing.")
    ] = False,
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
    size_gb: Annotated[int, Field(description="Provisioned disk capacity in gigabytes.")],
    storage_domain: Annotated[str, Field(description="Name or UUID of target storage domain.")],
    disk_name: Annotated[str | None, Field(description="Optional disk alias/name.")] = None,
    disk_format: Annotated[
        str, Field(description="'cow' (QCOW2 thin-provisioned) or 'raw'.")
    ] = "cow",
    vm_name_or_id: Annotated[
        str | None, Field(description="Optional VM name or UUID to attach to.")
    ] = None,
    interface: Annotated[
        str, Field(description="'virtio', 'virtio_scsi', 'sata', 'ide' (if attaching to VM).")
    ] = "virtio",
    bootable: Annotated[
        bool, Field(description="Whether to mark the disk as bootable (if attaching to VM).")
    ] = False,
    active: Annotated[
        bool, Field(description="Whether to activate/plug immediately (if attaching to VM).")
    ] = True,
    wait: Annotated[
        bool,
        Field(description="If True, blocks until disk creation finishes and reaches 'ok' status."),
    ] = False,
    timeout_seconds: Annotated[int, Field(description="Maximum time to wait if wait=True.")] = 120,
    confirm: Annotated[
        bool, Field(description="Confirmation flag required in Safe Mode (MCP_SAFE_MODE=true).")
    ] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validates configuration without creating disk.")
    ] = False,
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
    disk_id: Annotated[str, Field(description="UUID of the virtual disk to resize.")],
    size_gb: Annotated[
        int,
        Field(
            description="New total provisioned capacity in gigabytes (must be strictly larger than current size)."
        ),
    ],
    confirm: Annotated[
        bool, Field(description="Confirmation flag required in Safe Mode (MCP_SAFE_MODE=true).")
    ] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validates target size without extending the disk.")
    ] = False,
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
    disk_name_or_id: Annotated[
        str, Field(description="Name or UUID of the virtual disk to migrate.")
    ],
    storage_domain_name_or_id: Annotated[
        str, Field(description="Target Storage Domain name or UUID.")
    ],
    wait: Annotated[
        bool, Field(description="Whether to synchronously wait for the migration to complete.")
    ] = True,
    timeout: Annotated[
        int, Field(description="Maximum time in seconds to wait for migration.")
    ] = 300,
    confirm: Annotated[
        bool, Field(description="Confirmation flag required in Safe Mode (MCP_SAFE_MODE=true).")
    ] = False,
    dry_run: Annotated[
        bool,
        Field(description="If True, validates storage domain target without initiating migration."),
    ] = False,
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
    disk_name_or_id: Annotated[
        str, Field(description="Name or UUID of the virtual disk to clone.")
    ],
    storage_domain_name_or_id: Annotated[
        str, Field(description="Target Storage Domain name or UUID.")
    ],
    new_alias: Annotated[
        str | None, Field(description="Optional new display name / alias for the copied disk.")
    ] = None,
    wait: Annotated[
        bool, Field(description="Whether to synchronously wait for the copy to complete.")
    ] = True,
    timeout: Annotated[int, Field(description="Maximum wait time in seconds.")] = 300,
    confirm: Annotated[
        bool, Field(description="Confirmation flag required in Safe Mode (MCP_SAFE_MODE=true).")
    ] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validates copy eligibility without executing.")
    ] = False,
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
    disk_name_or_id: Annotated[
        str, Field(description="Name or UUID of the virtual disk to sparsify.")
    ],
    wait: Annotated[
        bool, Field(description="Whether to synchronously wait for the operation to complete.")
    ] = True,
    timeout: Annotated[int, Field(description="Maximum wait time in seconds.")] = 300,
    confirm: Annotated[
        bool, Field(description="Confirmation flag required in Safe Mode (MCP_SAFE_MODE=true).")
    ] = False,
    dry_run: Annotated[
        bool,
        Field(description="If True, validates disk eligibility (raw format) without sparsifying."),
    ] = False,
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
    disk_name_or_id: Annotated[
        str, Field(description="Name or UUID of the virtual disk to reduce.")
    ],
    wait: Annotated[
        bool, Field(description="Whether to synchronously wait for the operation to complete.")
    ] = True,
    timeout: Annotated[int, Field(description="Maximum wait time in seconds.")] = 300,
    dry_run: Annotated[
        bool, Field(description="If True, validates preconditions without executing.")
    ] = False,
    confirm: Annotated[
        bool, Field(description="Confirmation flag for mutation in Safe Mode.")
    ] = False,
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
def ovirt_vm_nic_list(
    name_or_id: Annotated[str, Field(description="Display name or UUID of the virtual machine.")],
) -> list[VmNicDetail]:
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the virtual machine.")],
    name: Annotated[str, Field(description="Name for the new vNIC (e.g. 'nic1', 'nic2', 'eth0').")],
    profile: Annotated[
        str, Field(description="Name or UUID of the vNIC profile (e.g. 'ovirtmgmt').")
    ],
    interface: Annotated[
        str, Field(description="NIC model interface ('virtio', 'e1000', 'rtl8139_virtio').")
    ] = "virtio",
    plugged: Annotated[
        bool, Field(description="Whether the vNIC is plugged into the VM slot immediately.")
    ] = True,
    linked: Annotated[bool, Field(description="Whether network link is connected (up).")] = True,
    confirm: Annotated[
        bool, Field(description="Confirmation flag required when MCP_SAFE_MODE is enabled.")
    ] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validate vNIC addition without creating it.")
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the virtual machine.")],
    nic_name_or_id: Annotated[
        str, Field(description="Display name or UUID of the vNIC to remove.")
    ],
    confirm: Annotated[
        bool, Field(description="Confirmation flag required in Safe Mode (MCP_SAFE_MODE=true).")
    ] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validate vNIC removal without deleting it.")
    ] = False,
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
    network: Annotated[
        str | None, Field(description="Optional network name or UUID to filter vNIC profiles.")
    ] = None,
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the virtual machine.")],
    name: Annotated[
        str | None, Field(description="Optional new display name for the virtual machine.")
    ] = None,
    description: Annotated[str | None, Field(description="New description for the VM.")] = None,
    comment: Annotated[str | None, Field(description="Optional administrative comment.")] = None,
    memory_mb: Annotated[
        int | None, Field(description="New RAM memory allocation in megabytes.")
    ] = None,
    memory_guaranteed_mb: Annotated[
        int | None,
        Field(
            description="Minimum guaranteed physical RAM allocation in megabytes (ballooning floor)."
        ),
    ] = None,
    memory_max_mb: Annotated[
        int | None,
        Field(
            description="Maximum physical RAM allocation ceiling in megabytes (memory hotplug limit)."
        ),
    ] = None,
    cpu_cores: Annotated[int | None, Field(description="Number of CPU cores per socket.")] = None,
    cpu_sockets: Annotated[int | None, Field(description="Number of CPU sockets.")] = None,
    cpu_threads: Annotated[int | None, Field(description="Number of threads per CPU core.")] = None,
    custom_cpu_model: Annotated[
        str | None, Field(description="Custom CPU model name override.")
    ] = None,
    ha_enabled: Annotated[
        bool | None, Field(description="Enable or disable High Availability failover for this VM.")
    ] = None,
    delete_protected: Annotated[
        bool | None,
        Field(description="Enable or disable protection against accidental VM deletion."),
    ] = None,
    cluster: Annotated[
        str | None,
        Field(
            description="Target cluster name or UUID to migrate/move the VM to (requires VM to be down)."
        ),
    ] = None,
    confirm: Annotated[
        bool,
        Field(
            description="Confirmation flag required in Safe Mode when modifying compute hardware."
        ),
    ] = False,
    dry_run: Annotated[
        bool,
        Field(
            description="If True, validates update parameters and preconditions without modifying the VM."
        ),
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the virtual machine.")],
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the virtual machine.")],
    expiry_seconds: Annotated[
        int, Field(description="Ticket validity lifespan in seconds (default: 120s).")
    ] = 120,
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the virtual machine.")],
    protocol: Annotated[
        str | None,
        Field(
            description="Optional preferred graphics protocol ('spice' or 'vnc'). If None, selects first active console."
        ),
    ] = None,
    expiry_seconds: Annotated[
        int, Field(description="Ticket validity lifespan in seconds (default: 120s).")
    ] = 120,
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
    cluster: Annotated[
        str | None, Field(description="Optional cluster name or UUID filter.")
    ] = None,
    status: Annotated[
        str | None,
        Field(description="Optional host status filter (e.g. 'up', 'maintenance', 'down')."),
    ] = None,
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
def ovirt_host_get(
    name_or_id: Annotated[str, Field(description="Display name or UUID of the hypervisor host.")],
) -> HostDetail:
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
def ovirt_host_stats(
    name_or_id: Annotated[str, Field(description="Display name or UUID of the hypervisor host.")],
) -> HostStats:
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the hypervisor host.")],
    stop_pinned_vms: Annotated[
        bool,
        Field(description="If True, allows oVirt to stop/shut down non-migratable pinned VMs."),
    ] = False,
    confirm: Annotated[
        bool, Field(description="Confirmation flag required in Safe Mode (MCP_SAFE_MODE=true).")
    ] = False,
    wait: Annotated[
        bool,
        Field(
            description="If True, blocks until the host reaches 'maintenance' status and active VMs = 0."
        ),
    ] = False,
    timeout_seconds: Annotated[int, Field(description="Maximum wait duration.")] = 300,
    dry_run: Annotated[
        bool,
        Field(
            description="If True, validates preconditions and simulates maintenance migration without deactivating the host."
        ),
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the hypervisor host.")],
    wait: Annotated[
        bool, Field(description="If True, blocks until the host reaches active 'up' status.")
    ] = False,
    timeout_seconds: Annotated[int, Field(description="Maximum wait duration.")] = 180,
    confirm: Annotated[
        bool, Field(description="Confirmation flag required in Safe Mode (MCP_SAFE_MODE=true).")
    ] = False,
    dry_run: Annotated[
        bool,
        Field(description="If True, simulates host activation without changing operational state."),
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the hypervisor host.")],
    confirm: Annotated[
        bool,
        Field(description="Explicit confirmation flag required in Safe Mode (MCP_SAFE_MODE=true)."),
    ] = False,
    wait: Annotated[
        bool,
        Field(
            description="If True, blocks until the host finishes rebooting and returns to maintenance or up."
        ),
    ] = False,
    timeout_seconds: Annotated[int, Field(description="Maximum wait duration.")] = 300,
    dry_run: Annotated[
        bool,
        Field(
            description="If True, validates enterprise safety gates and simulates reboot without executing fence action."
        ),
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the hypervisor host.")],
    confirm: Annotated[
        bool,
        Field(description="Explicit confirmation flag required in Safe Mode (MCP_SAFE_MODE=true)."),
    ] = False,
    wait: Annotated[
        bool, Field(description="If True, blocks until the host reaches down/offline state.")
    ] = False,
    timeout_seconds: Annotated[int, Field(description="Maximum wait duration.")] = 300,
    dry_run: Annotated[
        bool,
        Field(
            description="If True, validates safety gates and previews stop without executing fence action."
        ),
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the hypervisor host.")],
    confirm: Annotated[
        bool,
        Field(description="Explicit confirmation flag required in Safe Mode (MCP_SAFE_MODE=true)."),
    ] = False,
    wait: Annotated[
        bool,
        Field(
            description="If True, blocks until the host reaches active 'up' or 'maintenance' status."
        ),
    ] = False,
    timeout_seconds: Annotated[int, Field(description="Maximum wait duration.")] = 300,
    dry_run: Annotated[
        bool,
        Field(
            description="If True, validates gates and previews start without executing fence action."
        ),
    ] = False,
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
def ovirt_host_fence_test(
    name_or_id: Annotated[str, Field(description="Display name or UUID of the hypervisor host.")],
) -> HostFenceTestResult:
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the hypervisor host.")],
    enabled: Annotated[
        bool | None, Field(description="Whether to enable or disable power management.")
    ] = None,
    automatic_pm_enabled: Annotated[
        bool | None,
        Field(description="Whether the engine automatically fences the host on failure."),
    ] = None,
    kdump_detection: Annotated[
        bool | None,
        Field(description="Whether kdump detection prevents fencing during kernel dump."),
    ] = None,
    confirm: Annotated[
        bool, Field(description="Confirmation flag required in Safe Mode (MCP_SAFE_MODE=true).")
    ] = False,
    dry_run: Annotated[
        bool, Field(description="If True, simulates configuration changes without saving.")
    ] = False,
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
def ovirt_host_fence_agent_list(
    name_or_id: Annotated[str, Field(description="Display name or UUID of the hypervisor host.")],
) -> list[FenceAgentInfo]:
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the hypervisor host.")],
    type: Annotated[
        str,
        Field(description="Agent type (e.g. 'ipmilan', 'drac7', 'ilo4', 'apc', 'fence_vmware')."),
    ],
    address: Annotated[
        str, Field(description="IP address or FQDN of the BMC / management controller.")
    ],
    username: Annotated[str, Field(description="Management controller username.")],
    password: Annotated[str, Field(description="Management controller password.")],
    order: Annotated[
        int, Field(description="Priority order (1 for primary, 2 for secondary).")
    ] = 1,
    port: Annotated[int | None, Field(description="Management port (e.g. 623 for IPMI).")] = None,
    options: Annotated[
        str | None, Field(description="Custom options (e.g. 'lanplus=1', 'slot=7').")
    ] = None,
    concurrent: Annotated[
        bool, Field(description="Whether this agent executes concurrently with others.")
    ] = False,
    encrypt_options: Annotated[
        bool, Field(description="Whether agent options should be encrypted.")
    ] = False,
    confirm: Annotated[
        bool, Field(description="Confirmation flag required in Safe Mode (MCP_SAFE_MODE=true).")
    ] = False,
    dry_run: Annotated[
        bool, Field(description="If True, simulates addition without persisting.")
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the hypervisor host.")],
    agent_id: Annotated[str, Field(description="UUID of the fence agent to delete.")],
    confirm: Annotated[
        bool, Field(description="Explicit confirmation required in Safe Mode (MCP_SAFE_MODE=true).")
    ] = False,
    dry_run: Annotated[
        bool, Field(description="If True, simulates removal without executing.")
    ] = False,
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
def ovirt_host_upgrade_check(
    name_or_id: Annotated[str, Field(description="Display name or UUID of the hypervisor host.")],
) -> HostUpgradeCheckResult:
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the hypervisor host.")],
    reboot: Annotated[
        bool,
        Field(
            description="Whether to automatically reboot the host after the upgrade completes (default: True)."
        ),
    ] = True,
    confirm: Annotated[
        bool, Field(description="Confirmation flag required in Safe Mode (MCP_SAFE_MODE=true).")
    ] = False,
    async_: Annotated[
        bool, Field(description="Whether to execute the upgrade asynchronously (default: True).")
    ] = True,
    timeout_minutes: Annotated[
        int,
        Field(
            description="Maximum duration in minutes for the upgrade playbook execution (default: 60)."
        ),
    ] = 60,
    dry_run: Annotated[
        bool,
        Field(
            description="If True, validates host eligibility (maintenance state) without starting the upgrade playbook."
        ),
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the hypervisor host.")],
    root_password: Annotated[
        str | None,
        Field(description="Optional SSH root password if host public key is not pre-installed."),
    ] = None,
    activate: Annotated[
        bool,
        Field(
            description="Whether to automatically activate the host back to 'up' status after installation (default: True)."
        ),
    ] = True,
    reboot: Annotated[
        bool,
        Field(
            description="Whether to automatically reboot the host after installation finishes (default: True)."
        ),
    ] = True,
    confirm: Annotated[
        bool, Field(description="Confirmation flag required in Safe Mode (MCP_SAFE_MODE=true).")
    ] = False,
    async_: Annotated[
        bool,
        Field(description="Whether to execute the installation asynchronously (default: True)."),
    ] = True,
    dry_run: Annotated[
        bool,
        Field(
            description="When True, simulates pre-flight validation without modifying host state."
        ),
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the hypervisor host.")],
    confirm: Annotated[
        bool, Field(description="Confirmation flag required in Safe Mode (MCP_SAFE_MODE=true).")
    ] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validates host existence without executing refresh.")
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the hypervisor host.")],
    dry_run: Annotated[
        bool, Field(description="If True, validates preconditions without executing.")
    ] = False,
    confirm: Annotated[
        bool, Field(description="Confirmation flag for mutation in Safe Mode.")
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the hypervisor host.")],
    dry_run: Annotated[
        bool, Field(description="If True, validates preconditions without executing.")
    ] = False,
    confirm: Annotated[
        bool, Field(description="Confirmation flag for mutation in Safe Mode.")
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the hypervisor host.")],
    dry_run: Annotated[
        bool, Field(description="If True, validates preconditions without executing.")
    ] = False,
    confirm: Annotated[
        bool, Field(description="Confirmation flag for mutation in Safe Mode.")
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the hypervisor host.")],
    dry_run: Annotated[
        bool, Field(description="If True, validates preconditions without executing.")
    ] = False,
    confirm: Annotated[
        bool, Field(description="Confirmation flag for mutation in Safe Mode.")
    ] = False,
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
    name_or_id: Annotated[
        str, Field(description="Display name or UUID of the hypervisor host to remove.")
    ],
    force: Annotated[
        bool, Field(description="If True, forces removal even if SPM or active VMs are detected.")
    ] = False,
    confirm: Annotated[
        bool, Field(description="Confirmation flag required in Safe Mode (MCP_SAFE_MODE=true).")
    ] = False,
    dry_run: Annotated[
        bool,
        Field(
            description="If True, simulates deletion and validates state without removing the host."
        ),
    ] = False,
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
    name: Annotated[str, Field(description="Display name or FQDN for the new host in oVirt.")],
    address: Annotated[
        str, Field(description="Reachable IP address or DNS hostname of the physical host.")
    ],
    cluster: Annotated[
        str, Field(description="Display name or UUID of the cluster to assign the host to.")
    ],
    root_password: Annotated[
        str | None, Field(description="Root password for SSH-based deployment (ovirt-host-deploy).")
    ] = None,
    ssh_port: Annotated[
        int | None, Field(description="SSH port for host connectivity (default: 22).")
    ] = 22,
    comment: Annotated[str | None, Field(description="Optional administrative comment.")] = None,
    activate: Annotated[
        bool,
        Field(
            description="Whether to automatically activate the host after deployment completes (default: True)."
        ),
    ] = True,
    reboot: Annotated[
        bool,
        Field(
            description="Whether to automatically reboot the host if needed during deployment (default: True)."
        ),
    ] = True,
    deploy_hosted_engine: Annotated[
        bool,
        Field(
            description="Whether to configure the host for hosted engine execution (default: False)."
        ),
    ] = False,
    confirm: Annotated[
        bool, Field(description="Confirmation flag required in Safe Mode (MCP_SAFE_MODE=true).")
    ] = False,
    dry_run: Annotated[
        bool,
        Field(
            description="If True, validates input parameters, cluster existence, and duplicate naming without adding the host."
        ),
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the hypervisor host.")],
    include_lldp: Annotated[
        bool,
        Field(
            description="Whether to query LLDP neighbor discovery data for switch port/chassis details."
        ),
    ] = True,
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
def ovirt_host_numa_list(
    name_or_id: Annotated[str, Field(description="Display name or UUID of the hypervisor host.")],
) -> list[HostNumaNodeInfo]:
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the hypervisor host.")],
    max_devices: Annotated[
        int, Field(description="Maximum number of devices to return (default: 50).")
    ] = 50,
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
def ovirt_host_storage_list(
    name_or_id: Annotated[str, Field(description="Display name or UUID of the hypervisor host.")],
) -> list[HostStorageConnectionInfo]:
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the hypervisor host.")],
    max_events: Annotated[
        int, Field(description="Maximum number of events to return (default: 25).")
    ] = 25,
    severity: Annotated[
        str | None,
        Field(description="Optional severity filter ('normal', 'warning', 'error', 'alert')."),
    ] = None,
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
    name: Annotated[str, Field(description="Name of the affinity label to create.")],
    confirm: Annotated[
        bool, Field(description="Confirmation flag required when MCP_SAFE_MODE is enabled.")
    ] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validate parameters without creating the label.")
    ] = False,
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
    name_or_id: Annotated[str, Field(description="UUID or name of the affinity label to delete.")],
    confirm: Annotated[bool, Field(description="Confirmation flag required in safe-mode.")] = False,
    detach_first: Annotated[
        bool,
        Field(
            description="If True, automatically detaches the label from all assigned hosts and VMs before deleting, avoiding HTTP 409 conflict errors."
        ),
    ] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validate deletion criteria without removing the label.")
    ] = False,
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
def ovirt_host_label_list(
    host_name_or_id: Annotated[str, Field(description="UUID or name of the hypervisor host.")],
) -> list[str]:
    """List Affinity Labels on a host."""
    return list_host_labels_tool(host_name_or_id=host_name_or_id)


@mcp.tool(
    name="ovirt_host_label_assign",
    description="Assign an Affinity Label to a hypervisor host. Supports dry_run and safe-mode confirmation.",
)
def ovirt_host_label_assign(
    host_name_or_id: Annotated[str, Field(description="UUID or name of the hypervisor host.")],
    label_name_or_id: Annotated[
        str, Field(description="UUID or name of the affinity label to assign.")
    ],
    confirm: Annotated[
        bool, Field(description="Confirmation flag required when MCP_SAFE_MODE is enabled.")
    ] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validate assignment without applying changes.")
    ] = False,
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
    host_name_or_id: Annotated[str, Field(description="UUID or name of the hypervisor host.")],
    label_name_or_id: Annotated[
        str, Field(description="UUID or name of the affinity label to remove.")
    ],
    confirm: Annotated[
        bool, Field(description="Confirmation flag required when MCP_SAFE_MODE is enabled.")
    ] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validate unassignment without applying changes.")
    ] = False,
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
def ovirt_vm_label_list(
    vm_name_or_id: Annotated[str, Field(description="UUID or name of the virtual machine.")],
) -> list[str]:
    """List Affinity Labels on a VM."""
    return list_vm_labels_tool(vm_name_or_id=vm_name_or_id)


@mcp.tool(
    name="ovirt_vm_label_assign",
    description="Assign an Affinity Label to a virtual machine. Supports dry_run and safe-mode confirmation.",
)
def ovirt_vm_label_assign(
    vm_name_or_id: Annotated[str, Field(description="UUID or name of the virtual machine.")],
    label_name_or_id: Annotated[
        str, Field(description="UUID or name of the affinity label to assign.")
    ],
    confirm: Annotated[
        bool, Field(description="Confirmation flag required when MCP_SAFE_MODE is enabled.")
    ] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validate assignment without applying changes.")
    ] = False,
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
    vm_name_or_id: Annotated[str, Field(description="UUID or name of the virtual machine.")],
    label_name_or_id: Annotated[
        str, Field(description="UUID or name of the affinity label to remove.")
    ],
    confirm: Annotated[
        bool, Field(description="Confirmation flag required when MCP_SAFE_MODE is enabled.")
    ] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validate unassignment without applying changes.")
    ] = False,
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
    cluster_name_or_id: Annotated[str, Field(description="UUID or name of the cluster.")],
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
    cluster_name_or_id: Annotated[str, Field(description="UUID or name of the cluster.")],
    group_name_or_id: Annotated[str, Field(description="UUID or name of the affinity group.")],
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
    cluster_name_or_id: Annotated[str, Field(description="UUID or name of the cluster.")],
    name: Annotated[str, Field(description="Name of the affinity group.")],
    description: Annotated[str | None, Field(description="Optional description.")] = None,
    priority: Annotated[
        float | None, Field(description="Priority value for scheduling (1-5 or float).")
    ] = None,
    vm_positive: Annotated[
        bool,
        Field(
            description="Positive VM affinity (run together) if True, negative (anti-affinity) if False."
        ),
    ] = True,
    vm_enforcing: Annotated[
        bool, Field(description="Mandatory enforcement if True, soft preference if False.")
    ] = False,
    vm_enabled: Annotated[bool, Field(description="Whether the VM rule is enabled.")] = True,
    host_positive: Annotated[
        bool,
        Field(
            description="Positive Host affinity (run on these hosts) if True, negative (forbidden) if False."
        ),
    ] = True,
    host_enforcing: Annotated[
        bool, Field(description="Mandatory host enforcement if True, soft preference if False.")
    ] = False,
    host_enabled: Annotated[bool, Field(description="Whether the Host rule is enabled.")] = True,
    vms: Annotated[
        list[str] | None,
        Field(description="Optional list of VM names or UUIDs to include in this group."),
    ] = None,
    hosts: Annotated[
        list[str] | None,
        Field(description="Optional list of Host names or UUIDs to include in this group."),
    ] = None,
    vm_labels: Annotated[
        list[str] | None, Field(description="Optional list of VM affinity label names or UUIDs.")
    ] = None,
    host_labels: Annotated[
        list[str] | None, Field(description="Optional list of Host affinity label names or UUIDs.")
    ] = None,
    confirm: Annotated[
        bool, Field(description="Confirmation flag required when MCP_SAFE_MODE is enabled.")
    ] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validate group creation without creating it.")
    ] = False,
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
    cluster_name_or_id: Annotated[str, Field(description="UUID or name of the cluster.")],
    group_name_or_id: Annotated[str, Field(description="UUID or name of the affinity group.")],
    name: Annotated[str | None, Field(description="New name for the affinity group.")] = None,
    description: Annotated[str | None, Field(description="New description.")] = None,
    priority: Annotated[float | None, Field(description="New priority value.")] = None,
    vm_positive: Annotated[
        bool | None, Field(description="New positive VM affinity setting.")
    ] = None,
    vm_enforcing: Annotated[bool | None, Field(description="New VM enforcing setting.")] = None,
    vm_enabled: Annotated[bool | None, Field(description="New VM enabled setting.")] = None,
    host_positive: Annotated[
        bool | None, Field(description="New positive Host affinity setting.")
    ] = None,
    host_enforcing: Annotated[bool | None, Field(description="New Host enforcing setting.")] = None,
    host_enabled: Annotated[bool | None, Field(description="New Host enabled setting.")] = None,
    vms: Annotated[
        list[str] | None,
        Field(description="New complete list of member VMs (replaces current list if provided)."),
    ] = None,
    hosts: Annotated[
        list[str] | None,
        Field(description="New complete list of member Hosts (replaces current list if provided)."),
    ] = None,
    vm_labels: Annotated[
        list[str] | None, Field(description="New complete list of member VM labels.")
    ] = None,
    host_labels: Annotated[
        list[str] | None, Field(description="New complete list of member Host labels.")
    ] = None,
    confirm: Annotated[
        bool, Field(description="Confirmation flag required when MCP_SAFE_MODE is enabled.")
    ] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validate group update without applying changes.")
    ] = False,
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
    cluster_name_or_id: Annotated[str, Field(description="UUID or name of the cluster.")],
    group_name_or_id: Annotated[
        str, Field(description="UUID or name of the affinity group to delete.")
    ],
    confirm: Annotated[bool, Field(description="Confirmation flag required in safe-mode.")] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validate group deletion without removing it.")
    ] = False,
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
    host_name_or_id: Annotated[str, Field(description="UUID or name of the hypervisor host.")],
) -> list[HostNetworkAttachmentInfo]:
    """List logical network attachments on a host."""
    return list_host_network_attachments_tool(host_name_or_id=host_name_or_id)


@mcp.tool(
    name="ovirt_host_iscsi_discover",
    description=("Discover available iSCSI targets on a storage portal from a hypervisor host."),
)
def ovirt_host_iscsi_discover(
    host_name_or_id: Annotated[
        str, Field(description="UUID or name of the hypervisor host performing discovery.")
    ],
    address: Annotated[
        str,
        Field(
            description="IP address or hostname of the storage server portal (e.g. '192.0.2.10')."
        ),
    ],
    port: Annotated[int, Field(description="iSCSI portal TCP port (default: 3260).")] = 3260,
    username: Annotated[
        str | None, Field(description="Optional CHAP authentication username.")
    ] = None,
    password: Annotated[
        str | None, Field(description="Optional CHAP authentication password.")
    ] = None,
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
    host_name_or_id: Annotated[str, Field(description="UUID or name of the hypervisor host.")],
    address: Annotated[str, Field(description="IP address or hostname of the iSCSI portal.")],
    target: Annotated[
        str,
        Field(
            description="Target IQN to log in to (e.g. 'iqn.2024-01.org.example:storage.target01')."
        ),
    ],
    port: Annotated[int, Field(description="iSCSI portal port (default: 3260).")] = 3260,
    username: Annotated[str | None, Field(description="Optional CHAP username.")] = None,
    password: Annotated[str | None, Field(description="Optional CHAP password.")] = None,
    confirm: Annotated[
        bool, Field(description="Confirmation flag required in Safe Mode (MCP_SAFE_MODE=true).")
    ] = False,
    dry_run: Annotated[
        bool,
        Field(description="If True, validates connection parameters without initiating login."),
    ] = False,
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
    host_name_or_id: Annotated[str, Field(description="UUID or name of the hypervisor host.")],
    network_attachment_id: Annotated[
        str | None,
        Field(
            description="Optional UUID of a specific attachment to synchronize. If omitted, synchronizes all out-of-sync attachments on the host."
        ),
    ] = None,
    confirm: Annotated[
        bool, Field(description="Confirmation flag required in Safe Mode (MCP_SAFE_MODE=true).")
    ] = False,
    dry_run: Annotated[
        bool,
        Field(
            description="If True, validates network synchronization without modifying host interfaces."
        ),
    ] = False,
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
def ovirt_storage_domain_get(
    name_or_id: Annotated[str, Field(description="Display name or UUID of the storage domain.")],
) -> StorageDomainDetail:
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
    name: Annotated[str, Field(description="Unique name for the storage domain.")],
    host_name_or_id: Annotated[
        str,
        Field(description="Hypervisor host responsible for initializing storage domain metadata."),
    ],
    address: Annotated[
        str, Field(description="IP address or hostname of the NFS server (e.g. '192.0.2.20').")
    ],
    path: Annotated[str, Field(description="Exported NFS directory path (e.g. '/exports/data').")],
    domain_type: Annotated[
        str, Field(description="Domain role: 'data', 'iso', or 'export' (default: 'data').")
    ] = "data",
    nfs_version: Annotated[
        str, Field(description="NFS version: 'auto', 'v3', 'v4', 'v4_1', 'v4_2' (default: 'auto').")
    ] = "auto",
    description: Annotated[
        str | None, Field(description="Optional human-readable description.")
    ] = None,
    confirm: Annotated[
        bool, Field(description="Confirmation flag required in Safe Mode (MCP_SAFE_MODE=true).")
    ] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validates configuration without creating storage domain.")
    ] = False,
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
    storage_domain_name_or_id: Annotated[
        str, Field(description="Name or UUID of the storage domain to attach.")
    ],
    data_center_name_or_id: Annotated[
        str, Field(description="Name or UUID of the target Data Center.")
    ],
    confirm: Annotated[
        bool, Field(description="Confirmation flag required in Safe Mode (MCP_SAFE_MODE=true).")
    ] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validates attachment eligibility without attaching.")
    ] = False,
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
    storage_domain_name_or_id: Annotated[
        str, Field(description="Name or UUID of the storage domain.")
    ],
    data_center_name_or_id: Annotated[str, Field(description="Name or UUID of the Data Center.")],
    confirm: Annotated[
        bool, Field(description="Confirmation flag required in Safe Mode (MCP_SAFE_MODE=true).")
    ] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validates activation eligibility without activating.")
    ] = False,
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
    storage_domain_name_or_id: Annotated[
        str, Field(description="Name or UUID of the storage domain.")
    ],
    data_center_name_or_id: Annotated[str, Field(description="Name or UUID of the Data Center.")],
    confirm: Annotated[
        bool, Field(description="Confirmation flag required in Safe Mode (MCP_SAFE_MODE=true).")
    ] = False,
    dry_run: Annotated[
        bool,
        Field(description="If True, validates deactivation eligibility without changing status."),
    ] = False,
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
    storage_domain_name_or_id: Annotated[
        str, Field(description="Name or UUID of the storage domain.")
    ],
    data_center_name_or_id: Annotated[str, Field(description="Name or UUID of the Data Center.")],
    confirm: Annotated[bool, Field(description="Confirmation flag required in safe-mode.")] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validates preconditions without executing.")
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Name or UUID of the storage domain to delete.")],
    host_name_or_id: Annotated[
        str | None,
        Field(
            description="Hypervisor host required by oVirt to format or wipe storage metadata. If omitted, the SPM or first active host is used automatically."
        ),
    ] = None,
    format: Annotated[
        bool,
        Field(
            description="Whether to format the underlying storage, wiping all disk images (DESTRUCTIVE)."
        ),
    ] = False,
    confirm: Annotated[bool, Field(description="Confirmation flag required in safe-mode.")] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validates preconditions without executing.")
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Name or UUID of the storage domain.")],
    dry_run: Annotated[
        bool, Field(description="If True, validates preconditions without executing.")
    ] = False,
    confirm: Annotated[bool, Field(description="Confirmation flag required in safe-mode.")] = False,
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
    name_or_id: Annotated[str, Field(description="Name or UUID of the storage domain.")],
    logical_units: Annotated[
        list[str] | None,
        Field(
            description="Optional list of specific LUN IDs to refresh. If None, refreshes all LUNs."
        ),
    ] = None,
    dry_run: Annotated[
        bool, Field(description="If True, validates preconditions without executing.")
    ] = False,
    confirm: Annotated[
        bool, Field(description="Confirmation flag for mutation in Safe Mode.")
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Name or UUID of the storage domain.")],
    logical_units: Annotated[
        list[str], Field(description="List of LUN IDs to release/reduce from the domain.")
    ],
    dry_run: Annotated[
        bool, Field(description="If True, validates preconditions without executing.")
    ] = False,
    confirm: Annotated[
        bool, Field(description="Confirmation flag for mutation in Safe Mode.")
    ] = False,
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
def ovirt_template_list(
    search: Annotated[
        str | None, Field(description="Optional search query (e.g. 'name=gold*', 'status=ok').")
    ] = None,
) -> list[TemplateSummary]:
    """List virtual machine templates and golden images."""
    return list_templates_tool(search=search)


@mcp.tool(
    name="ovirt_template_get",
    description=(
        "Retrieve deep technical configuration and hardware profile of an oVirt / OLVM template, "
        "including attached disk references, NIC count, CPU topology, memory, and OS type."
    ),
)
def ovirt_template_get(
    name_or_id: Annotated[str, Field(description="Template name or UUID.")],
) -> TemplateDetail:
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
    vm_name_or_id: Annotated[str, Field(description="Name or UUID of the source virtual machine.")],
    template_name: Annotated[str, Field(description="Name for the new template.")],
    description: Annotated[str | None, Field(description="Optional descriptive text.")] = None,
    wait: Annotated[
        bool,
        Field(description="Whether to synchronously wait until template provisioning completes."),
    ] = True,
    timeout: Annotated[int, Field(description="Maximum wait time in seconds.")] = 300,
    confirm: Annotated[bool, Field(description="Confirmation flag required in safe-mode.")] = False,
    dry_run: Annotated[
        bool,
        Field(
            description="If True, validates VM power state and name availability without creating the template."
        ),
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Template name or UUID.")],
    confirm: Annotated[bool, Field(description="Confirmation flag required in safe-mode.")] = False,
    wait: Annotated[
        bool, Field(description="Whether to synchronously wait for removal to complete.")
    ] = True,
    timeout: Annotated[int, Field(description="Maximum wait time in seconds.")] = 180,
    dry_run: Annotated[
        bool,
        Field(
            description="If True, validates template deletion criteria without removing the template."
        ),
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Template name or UUID.")],
    storage_domain: Annotated[
        str, Field(description="Name or UUID of the destination export storage domain.")
    ],
    exclusive: Annotated[
        bool, Field(description="Whether to overwrite existing template in the export domain.")
    ] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validates preconditions without executing.")
    ] = False,
    confirm: Annotated[
        bool, Field(description="Confirmation flag for mutation in Safe Mode.")
    ] = False,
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
    vm_name_or_id: Annotated[str, Field(description="Virtual machine display name or UUID.")],
    storage_domain: Annotated[
        str | None, Field(description="Name or UUID of target Export Storage Domain.")
    ] = None,
    host: Annotated[
        str | None,
        Field(description="Host name or UUID for OVA export (required if directory is specified)."),
    ] = None,
    directory: Annotated[
        str | None,
        Field(description="Target path on host filesystem where the OVA file will be created."),
    ] = None,
    filename: Annotated[
        str | None, Field(description="Optional custom OVA filename (e.g. 'my-app.ova').")
    ] = None,
    discard_snapshots: Annotated[
        bool, Field(description="Whether to collapse and discard snapshot history during export.")
    ] = False,
    confirm: Annotated[bool, Field(description="Confirmation flag required in Safe Mode.")] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validates export preconditions without executing export.")
    ] = False,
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
    storage_domain: Annotated[
        str, Field(description="Name or UUID of the Export Storage Domain containing the VM.")
    ],
    vm_name_or_id: Annotated[
        str, Field(description="Display name or UUID of the virtual machine on the export domain.")
    ],
    cluster: Annotated[
        str, Field(description="Target cluster name or UUID where the VM will run.")
    ],
    target_storage_domain: Annotated[
        str | None,
        Field(description="Target data storage domain for the imported disks (optional)."),
    ] = None,
    confirm: Annotated[bool, Field(description="Confirmation flag required in Safe Mode.")] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validates import preconditions without importing the VM.")
    ] = False,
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
    disk_name_or_id: Annotated[
        str, Field(description="Virtual disk display name, alias, or UUID.")
    ],
    storage_domain: Annotated[str, Field(description="Target Export Storage Domain name or UUID.")],
    confirm: Annotated[bool, Field(description="Confirmation flag required in Safe Mode.")] = False,
    dry_run: Annotated[
        bool,
        Field(description="If True, validates export preconditions without exporting the disk."),
    ] = False,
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
    search: Annotated[
        str | None, Field(description="Optional search filter query (e.g. 'name=Prod*').")
    ] = None,
    data_center: Annotated[
        str | None, Field(description="Optional parent Data Center name or UUID filter.")
    ] = None,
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
def ovirt_cluster_get(
    name_or_id: Annotated[str, Field(description="Cluster display name or UUID.")],
) -> ClusterDetail:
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
    name_or_id: Annotated[str, Field(description="Cluster display name or UUID.")],
    name: Annotated[str | None, Field(description="Optional new cluster display name.")] = None,
    description: Annotated[
        str | None, Field(description="Optional cluster description text.")
    ] = None,
    comment: Annotated[str | None, Field(description="Optional administrative comment.")] = None,
    cpu_type: Annotated[
        str | None,
        Field(
            description="Optional CPU family/model (e.g. 'Intel SandyBridge Family', 'AMD EPYC')."
        ),
    ] = None,
    compatibility_version: Annotated[
        str | None, Field(description="Optional cluster compatibility level string (e.g. '4.7').")
    ] = None,
    migration_auto_converge: Annotated[
        str | None,
        Field(description="VM live migration auto-converge ('true', 'false', 'inherit')."),
    ] = None,
    migration_compressed: Annotated[
        str | None, Field(description="VM live migration compression ('true', 'false', 'inherit').")
    ] = None,
    migration_encrypted: Annotated[
        str | None, Field(description="VM live migration encryption ('true', 'false', 'inherit').")
    ] = None,
    migration_bandwidth_method: Annotated[
        str | None,
        Field(description="Bandwidth limit mode ('auto', 'hypervisor_default', 'custom')."),
    ] = None,
    migration_bandwidth_custom_value: Annotated[
        int | None,
        Field(description="Custom bandwidth limit in Mbps when bandwidth method is custom."),
    ] = None,
    migration_parallel_policy: Annotated[
        str | None,
        Field(
            description="Parallel migration policy ('auto', 'auto_parallel', 'custom', 'disabled', 'inherit')."
        ),
    ] = None,
    migration_custom_parallel: Annotated[
        int | None,
        Field(description="Maximum parallel outgoing/incoming live migrations per host."),
    ] = None,
    migration_policy_id: Annotated[
        str | None,
        Field(
            description="UUID of migration convergence policy (e.g. Minimal downtime, Post-copy)."
        ),
    ] = None,
    scheduling_policy_id: Annotated[
        str | None, Field(description="UUID of workload placement scheduling policy.")
    ] = None,
    scheduling_policy_name: Annotated[
        str | None,
        Field(description="Name of scheduling policy (e.g. 'evenly_distributed', 'power_saving')."),
    ] = None,
    scheduling_policy_properties: Annotated[
        dict[str, str] | None,
        Field(
            description="Key-value threshold properties for scheduling policy (e.g. HighUtilization, LowUtilization)."
        ),
    ] = None,
    ballooning_enabled: Annotated[
        bool | None,
        Field(description="Enable or disable memory ballooning optimization for the cluster."),
    ] = None,
    ha_reservation: Annotated[
        bool | None,
        Field(description="Enable or disable High Availability hardware capacity reservation."),
    ] = None,
    ksm_enabled: Annotated[
        bool | None,
        Field(description="Enable or disable Kernel Samepage Merging (KSM) memory de-duplication."),
    ] = None,
    memory_overcommit_percent: Annotated[
        int | None,
        Field(description="Memory overcommit allowance percentage (e.g. 100, 150, 200)."),
    ] = None,
    error_handling: Annotated[
        str | None,
        Field(
            description="Strategy upon VM deployment error ('migrate', 'do_not_migrate', 'migrate_highly_available')."
        ),
    ] = None,
    switch_type: Annotated[
        str | None, Field(description="Virtual network switch framework ('legacy' or 'ovs').")
    ] = None,
    mac_pool_id: Annotated[
        str | None, Field(description="UUID of default MAC address pool.")
    ] = None,
    fencing_enabled: Annotated[
        bool | None,
        Field(description="Whether host IPMI/power fencing is enabled for the cluster."),
    ] = None,
    skip_fencing_if_connectivity_broken: Annotated[
        bool | None, Field(description="Skip fencing if connectivity is broken.")
    ] = None,
    skip_fencing_if_sd_active: Annotated[
        bool | None, Field(description="Skip fencing if storage domain is active.")
    ] = None,
    firewall_type: Annotated[
        str | None, Field(description="Host firewall manager type ('firewalld', 'iptables').")
    ] = None,
    confirm: Annotated[
        bool, Field(description="Confirmation flag required when MCP_SAFE_MODE is enabled.")
    ] = False,
    dry_run: Annotated[
        bool,
        Field(
            description="If True, validate parameters and preview update without applying changes."
        ),
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Cluster display name or UUID.")],
    dry_run: Annotated[
        bool,
        Field(description="If True, simulate the synchronization without triggering engine tasks."),
    ] = False,
    confirm: Annotated[bool, Field(description="Confirmation flag required in Safe Mode.")] = False,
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
    name_or_id: Annotated[str, Field(description="Cluster display name or UUID.")],
    dry_run: Annotated[
        bool, Field(description="If True, simulate the reset without altering cluster settings.")
    ] = False,
    confirm: Annotated[bool, Field(description="Confirmation flag required in Safe Mode.")] = False,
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
    search: Annotated[
        str | None,
        Field(
            description="Optional case-insensitive substring filter for policy name or description."
        ),
    ] = None,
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
    name_or_id: Annotated[
        str,
        Field(
            description="Scheduling policy name (e.g. 'evenly_distributed', 'power_saving') or UUID."
        ),
    ],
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
def ovirt_datacenter_list(
    search: Annotated[
        str | None, Field(description="Optional search query (e.g. 'status=up', 'name=Home*').")
    ] = None,
) -> list[DataCenterSummary]:
    """List Data Centers in the virtualization environment."""
    return list_datacenters_tool(search=search)


@mcp.tool(
    name="ovirt_datacenter_get",
    description=(
        "Retrieve complete specification of a Data Center including attached clusters, "
        "attached Storage Domains, and defined logical networks."
    ),
)
def ovirt_datacenter_get(
    name_or_id: Annotated[str, Field(description="Data Center name or UUID.")],
) -> DataCenterDetail:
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
    name_or_id: Annotated[str, Field(description="Name or UUID of the Data Center.")],
    dry_run: Annotated[
        bool, Field(description="If True, validates preconditions without executing.")
    ] = False,
    confirm: Annotated[
        bool, Field(description="Confirmation flag for mutation in Safe Mode.")
    ] = False,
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
def ovirt_quota_list(
    data_center: Annotated[
        str | None, Field(description="Optional Data Center name or UUID to filter quotas.")
    ] = None,
) -> list[QuotaSummary]:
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
    name_or_id: Annotated[str, Field(description="Quota name or UUID.")],
    data_center: Annotated[
        str | None, Field(description="Optional Data Center name or UUID scoping the search.")
    ] = None,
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
    name: Annotated[str, Field(description="Name for the new quota.")],
    data_center: Annotated[str, Field(description="Name or UUID of the parent Data Center.")],
    description: Annotated[str | None, Field(description="Optional descriptive notes.")] = None,
    confirm: Annotated[
        bool, Field(description="Confirmation flag required when MCP_SAFE_MODE is enabled.")
    ] = False,
    dry_run: Annotated[
        bool,
        Field(
            description="If True, validate parameters and environment without creating the quota."
        ),
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Quota name or UUID.")],
    data_center: Annotated[str, Field(description="Name or UUID of the parent Data Center.")],
    confirm: Annotated[bool, Field(description="Confirmation flag required in safe-mode.")] = False,
    dry_run: Annotated[
        bool,
        Field(
            description="If True, validate parameters and environment without deleting the quota."
        ),
    ] = False,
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
def ovirt_network_list(
    data_center: Annotated[
        str | None, Field(description="Optional Data Center name or UUID to filter networks.")
    ] = None,
) -> list[LogicalNetworkSummary]:
    """List logical networks."""
    return list_logical_networks_tool(data_center=data_center)


@mcp.tool(
    name="ovirt_network_get",
    description=(
        "Retrieve detailed configuration, VLAN tag, MTU, STP state, port isolation, "
        "usages, and associated vNIC profile names for a specific logical network."
    ),
)
def ovirt_network_get(
    name_or_id: Annotated[str, Field(description="Name or UUID of the logical network.")],
) -> LogicalNetworkDetail:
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
    name: Annotated[str, Field(description="Name for the logical network.")],
    data_center: Annotated[str, Field(description="Name or UUID of the parent Data Center.")],
    vlan_id: Annotated[
        int | None, Field(description="Optional 802.1Q VLAN encapsulation tag (1-4094).")
    ] = None,
    mtu: Annotated[
        int | None,
        Field(description="Optional MTU payload size (e.g. 1500, 9000 for jumbo frames)."),
    ] = None,
    description: Annotated[str | None, Field(description="Optional descriptive text.")] = None,
    confirm: Annotated[
        bool, Field(description="Confirmation flag required when MCP_SAFE_MODE is enabled.")
    ] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validate network creation without creating it.")
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Network name or UUID.")],
    data_center: Annotated[
        str | None, Field(description="Optional Data Center name or UUID scoping the search.")
    ] = None,
    confirm: Annotated[bool, Field(description="Confirmation flag required in safe-mode.")] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validate network deletion without deleting it.")
    ] = False,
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
def ovirt_tag_list(
    search: Annotated[
        str | None, Field(description="Optional search query (e.g. 'name=prod*').")
    ] = None,
) -> list[TagSummary]:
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
    name: Annotated[str, Field(description="Name for the new tag.")],
    description: Annotated[str | None, Field(description="Optional descriptive text.")] = None,
    parent: Annotated[
        str | None,
        Field(description="Optional parent tag name or UUID to create a hierarchical nested tag."),
    ] = None,
    confirm: Annotated[
        bool, Field(description="Confirmation flag required when MCP_SAFE_MODE is enabled.")
    ] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validate tag creation without creating it.")
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Tag name or UUID.")],
    confirm: Annotated[bool, Field(description="Confirmation flag required in safe-mode.")] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validate tag deletion without deleting it.")
    ] = False,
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
    vm_name_or_id: Annotated[str, Field(description="Name or UUID of the virtual machine.")],
    tag_name_or_id: Annotated[str, Field(description="Name or UUID of the tag to assign.")],
    confirm: Annotated[
        bool, Field(description="Confirmation flag required when MCP_SAFE_MODE is enabled.")
    ] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validate tag assignment without modifying the VM.")
    ] = False,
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
    vm_name_or_id: Annotated[str, Field(description="Name or UUID of the virtual machine.")],
    tag_name_or_id: Annotated[str, Field(description="Name or UUID of the tag to detach.")],
    confirm: Annotated[
        bool, Field(description="Confirmation flag required when MCP_SAFE_MODE is enabled.")
    ] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validate tag unassignment without modifying the VM.")
    ] = False,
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
    host_name_or_id: Annotated[str, Field(description="Name or UUID of the hypervisor host.")],
    tag_name_or_id: Annotated[str, Field(description="Name or UUID of the tag to assign.")],
    confirm: Annotated[
        bool, Field(description="Confirmation flag required when MCP_SAFE_MODE is enabled.")
    ] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validate tag assignment without modifying the host.")
    ] = False,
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
    host_name_or_id: Annotated[str, Field(description="Name or UUID of the hypervisor host.")],
    tag_name_or_id: Annotated[str, Field(description="Name or UUID of the tag to detach.")],
    confirm: Annotated[
        bool, Field(description="Confirmation flag required when MCP_SAFE_MODE is enabled.")
    ] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validate tag unassignment without modifying the host.")
    ] = False,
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
def ovirt_user_tag_list(
    user_name_or_id: Annotated[str, Field(description="Username or UUID of the user.")],
) -> list[TagSummary]:
    """List inventory tags assigned to a user."""
    return list_user_tags_tool(user_name_or_id=user_name_or_id)


@mcp.tool(
    name="ovirt_user_tag_assign",
    description="Assign an inventory tag to an oVirt / OLVM user. Supports dry_run and safe-mode confirmation.",
)
def ovirt_user_tag_assign(
    user_name_or_id: Annotated[str, Field(description="Username or UUID of the user.")],
    tag_name_or_id: Annotated[str, Field(description="Name or UUID of the tag to assign.")],
    confirm: Annotated[
        bool, Field(description="Confirmation flag required when MCP_SAFE_MODE is enabled.")
    ] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validate tag assignment without modifying the user.")
    ] = False,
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
    user_name_or_id: Annotated[str, Field(description="Username or UUID of the user.")],
    tag_name_or_id: Annotated[str, Field(description="Name or UUID of the tag to unassign.")],
    confirm: Annotated[
        bool, Field(description="Confirmation flag required when MCP_SAFE_MODE is enabled.")
    ] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validate tag unassignment without modifying the user.")
    ] = False,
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
    host_name_or_id: Annotated[str, Field(description="Name or UUID of the hypervisor host.")],
    bond_name: Annotated[str, Field(description="Name for the bond device (e.g. 'bond0').")],
    slaves: Annotated[
        list[str],
        Field(description="List of physical NIC names to enslave (e.g. ['eth1', 'eth2'])."),
    ],
    mode: Annotated[
        str,
        Field(
            description="Bonding mode policy ('active-backup' / mode 1, '802.3ad' / mode 4 LACP, 'balance-rr' / mode 0)."
        ),
    ] = "active-backup",
    confirm: Annotated[
        bool, Field(description="Confirmation flag required in Safe Mode (MCP_SAFE_MODE=true).")
    ] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validates configuration without creating bond.")
    ] = False,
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
    host_name_or_id: Annotated[str, Field(description="Name or UUID of the hypervisor host.")],
    bond_name: Annotated[str, Field(description="Name of the bond to dismantle (e.g. 'bond0').")],
    confirm: Annotated[bool, Field(description="Confirmation flag required in safe-mode.")] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validates bond removal eligibility without executing.")
    ] = False,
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
    max_events: Annotated[
        int, Field(description="Maximum number of events to return (default: 50, max: 500).")
    ] = 50,
    severity: Annotated[
        str | None,
        Field(description="Optional severity filter ('normal', 'warning', 'error', 'alert')."),
    ] = None,
    search: Annotated[
        str | None,
        Field(
            description="Optional search query string (e.g. 'type = ...', keywords, or entity filters)."
        ),
    ] = None,
    from_event_id: Annotated[
        int | None,
        Field(description="Optional event ID to fetch events starting after this sequence ID."),
    ] = None,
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
    search: Annotated[
        str | None, Field(description="Optional oVirt search query (e.g. 'usrname = admin*').")
    ] = None,
    max_results: Annotated[
        int, Field(description="Maximum number of users to return (default: 100).")
    ] = 100,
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
    name_or_id: Annotated[str, Field(description="Username or UUID of the user.")],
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
    user_name: Annotated[
        str,
        Field(
            description="Username in the authorization directory (e.g. 'mcp-service' or 'mcp-user@internal-authz')."
        ),
    ],
    domain: Annotated[
        str,
        Field(
            description="Authorization domain / realm name (e.g. 'internal-authz', 'internal', or corporate LDAP realm)."
        ),
    ],
    principal: Annotated[
        str | None,
        Field(
            description="Optional User Principal Name (UPN) without realm for Active Directory compatibility."
        ),
    ] = None,
    confirm: Annotated[
        bool, Field(description="Confirmation flag required when MCP_SAFE_MODE is enabled.")
    ] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validate user registration without adding the user.")
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Username or UUID of the user to remove.")],
    confirm: Annotated[bool, Field(description="Confirmation flag required in safe mode.")] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validate user deletion without removing the account.")
    ] = False,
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
    administrative: Annotated[
        bool | None,
        Field(description="Optional filter: True for administrator roles, False for user roles."),
    ] = None,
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
    name: Annotated[str, Field(description="Unique role name.")],
    description: Annotated[
        str | None, Field(description="Optional role description explaining its purpose.")
    ] = None,
    administrative: Annotated[
        bool, Field(description="True for an administrative role, False for a regular user role.")
    ] = False,
    permits: Annotated[
        list[str] | None,
        Field(
            description="Optional list of permit names to assign (e.g. ['create_vm', 'delete_vm', 'attach_disk'])."
        ),
    ] = None,
    confirm: Annotated[
        bool, Field(description="Confirmation flag required when MCP_SAFE_MODE is enabled.")
    ] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validate role creation without creating it.")
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Role name or UUID to delete.")],
    confirm: Annotated[bool, Field(description="Confirmation flag required in safe mode.")] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validate role deletion without deleting it.")
    ] = False,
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
    user_name_or_id: Annotated[
        str | None,
        Field(
            description="Optional user display name or UUID to inspect permissions for a single user."
        ),
    ] = None,
    role_name_or_id: Annotated[
        str | None,
        Field(description="Optional role name (e.g. 'SuperUser', 'PowerUserRole') or UUID filter."),
    ] = None,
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
    user_name_or_id: Annotated[str, Field(description="Username or UUID of the target user.")],
    role_name_or_id: Annotated[
        str,
        Field(
            description="Name or UUID of the role to assign (e.g. 'UserRole', 'PowerUserRole', 'SuperUser')."
        ),
    ],
    target_type: Annotated[
        str,
        Field(
            description="Target entity type: 'system', 'data_center', 'cluster', 'vm', or 'storage_domain'."
        ),
    ] = "system",
    target_name_or_id: Annotated[
        str | None,
        Field(
            description="Display name or UUID of target entity (None when target_type='system')."
        ),
    ] = None,
    confirm: Annotated[
        bool, Field(description="Confirmation flag required when MCP_SAFE_MODE is enabled.")
    ] = False,
    dry_run: Annotated[
        bool,
        Field(description="If True, validate permission grant without creating the permission."),
    ] = False,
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
    permission_id: Annotated[str, Field(description="UUID of the permission grant to revoke.")],
    confirm: Annotated[bool, Field(description="Confirmation flag required in safe mode.")] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validate permission revocation without deleting it.")
    ] = False,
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
    cluster: Annotated[
        str | None, Field(description="Optional cluster name or UUID filter.")
    ] = None,
    search: Annotated[
        str | None,
        Field(description="Optional oVirt search query expression (e.g. 'name=desktop*')."),
    ] = None,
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
def ovirt_vm_pool_get(
    name_or_id: Annotated[str, Field(description="VM Pool name or UUID.")],
) -> VmPoolDetail:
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
    name: Annotated[str, Field(description="Unique name for the VM pool.")],
    cluster: Annotated[str, Field(description="Target Cluster name or UUID.")],
    template: Annotated[str, Field(description="Source Template name or UUID.")],
    size: Annotated[
        int, Field(description="Total number of VMs to provision in the pool (default: 1).")
    ] = 1,
    prestarted_vms: Annotated[
        int,
        Field(
            description="Number of VMs kept booted and ready for instantaneous access (default: 0)."
        ),
    ] = 0,
    max_user_vms: Annotated[
        int, Field(description="Maximum VMs a single user may acquire simultaneously (default: 1).")
    ] = 1,
    description: Annotated[str | None, Field(description="Optional pool description.")] = None,
    pool_type: Annotated[
        str, Field(description="'automatic' (stateless refresh upon return) or 'manual'.")
    ] = "automatic",
    confirm: Annotated[bool, Field(description="Confirmation flag required in safe mode.")] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validates parameters without creating the pool.")
    ] = False,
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
    name_or_id: Annotated[str, Field(description="VM Pool name or UUID.")],
    size: Annotated[int | None, Field(description="New total number of VMs in the pool.")] = None,
    prestarted_vms: Annotated[
        int | None, Field(description="New number of prestarted standby VMs.")
    ] = None,
    max_user_vms: Annotated[int | None, Field(description="New maximum VMs per user.")] = None,
    description: Annotated[str | None, Field(description="New description.")] = None,
    confirm: Annotated[bool, Field(description="Confirmation flag required in safe mode.")] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validates parameters without updating the pool.")
    ] = False,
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
    name_or_id: Annotated[str, Field(description="VM Pool name or UUID to remove.")],
    confirm: Annotated[bool, Field(description="Confirmation flag required in safe mode.")] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validates pool existence without deleting it.")
    ] = False,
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
    name_or_id: Annotated[str, Field(description="VM Pool name or UUID.")],
    confirm: Annotated[bool, Field(description="Confirmation flag required in Safe Mode.")] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validates pool existence without allocating a VM.")
    ] = False,
) -> VmPoolResult:
    """Allocate an available virtual machine from a VM Pool."""
    return allocate_vm_pool_vm_tool(name_or_id=name_or_id, confirm=confirm, dry_run=dry_run)


@mcp.tool(
    name="ovirt_vm_checkpoint_list",
    description=("List all CBT (Changed Block Tracking) checkpoints for a virtual machine."),
)
def ovirt_vm_checkpoint_list(
    vm_name_or_id: Annotated[str, Field(description="Virtual machine name or UUID.")],
) -> list[VmCheckpointInfo]:
    """List all CBT checkpoints for a virtual machine."""
    return list_vm_checkpoints_tool(vm_name_or_id=vm_name_or_id)


@mcp.tool(
    name="ovirt_vm_checkpoint_get",
    description=("Get details of a specific CBT checkpoint on a virtual machine."),
)
def ovirt_vm_checkpoint_get(
    vm_name_or_id: Annotated[str, Field(description="Virtual machine name or UUID.")],
    checkpoint_id: Annotated[str, Field(description="UUID of the checkpoint to inspect.")],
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
    vm_name_or_id: Annotated[str, Field(description="Virtual machine name or UUID.")],
    checkpoint_id: Annotated[str, Field(description="UUID of the checkpoint to delete.")],
    confirm: Annotated[
        bool, Field(description="Confirmation flag required when MCP Safe Mode is enabled.")
    ] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validates preconditions without deleting the checkpoint.")
    ] = False,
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
def ovirt_vm_backup_list(
    vm_name_or_id: Annotated[str, Field(description="Virtual machine name or UUID.")],
) -> list[VmBackupInfo]:
    """List all backup sessions for a virtual machine."""
    return list_vm_backups_tool(vm_name_or_id=vm_name_or_id)


@mcp.tool(
    name="ovirt_vm_backup_get",
    description=("Get details and current phase of a specific VM backup session."),
)
def ovirt_vm_backup_get(
    vm_name_or_id: Annotated[str, Field(description="Virtual machine name or UUID.")],
    backup_id: Annotated[str, Field(description="UUID of the backup session.")],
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
    vm_name_or_id: Annotated[str, Field(description="Virtual machine name or UUID.")],
    from_checkpoint_id: Annotated[
        str | None,
        Field(
            description="UUID of previous checkpoint for incremental backup (None for full backup)."
        ),
    ] = None,
    disk_ids: Annotated[
        list[str] | None,
        Field(
            description="Optional list of disk UUIDs to include. If omitted, all VM disks are backed up."
        ),
    ] = None,
    description: Annotated[
        str | None, Field(description="Optional comment or description for this backup.")
    ] = None,
    confirm: Annotated[
        bool, Field(description="Confirmation flag required when MCP Safe Mode is enabled.")
    ] = False,
    dry_run: Annotated[
        bool,
        Field(description="If True, validates preconditions without starting the backup session."),
    ] = False,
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
    vm_name_or_id: Annotated[str, Field(description="Virtual machine name or UUID.")],
    backup_id: Annotated[str, Field(description="UUID of the backup session to finalize.")],
    confirm: Annotated[
        bool, Field(description="Confirmation flag required when MCP Safe Mode is enabled.")
    ] = False,
    dry_run: Annotated[
        bool,
        Field(
            description="If True, validates preconditions without finalizing the backup session."
        ),
    ] = False,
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
    status: Annotated[
        str | None,
        Field(description="Optional status filter ('started', 'finished', 'failed', 'aborted')."),
    ] = None,
    max_jobs: Annotated[
        int, Field(description="Maximum number of jobs to return (default: 50).")
    ] = 50,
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
    job_id: Annotated[str, Field(description="The UUID of the job to inspect.")],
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
    name_or_id: Annotated[
        str, Field(description="Name/alias or UUID of the virtual disk to retrieve.")
    ],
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
    name_or_id: Annotated[
        str, Field(description="Name/alias or UUID of the virtual disk to delete.")
    ],
    dry_run: Annotated[
        bool,
        Field(
            description="If True, simulates deletion and validates state without deleting the disk."
        ),
    ] = False,
    confirm: Annotated[
        bool, Field(description="Confirmation flag required in Safe Mode (MCP_SAFE_MODE=true).")
    ] = False,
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
    name_or_id: Annotated[
        str, Field(description="Alias (name) or UUID of the virtual disk to update.")
    ],
    alias: Annotated[
        str | None, Field(description="Optional new display name / alias for the disk.")
    ] = None,
    description: Annotated[
        str | None, Field(description="Optional updated description text.")
    ] = None,
    wipe_after_delete: Annotated[
        bool | None, Field(description="Whether to zero-out / scrub disk blocks upon deletion.")
    ] = None,
    shareable: Annotated[
        bool | None,
        Field(description="Whether the disk can be attached to multiple VMs simultaneously."),
    ] = None,
    read_only: Annotated[
        bool | None, Field(description="Whether the disk is attached in read-only mode.")
    ] = None,
    confirm: Annotated[
        bool, Field(description="Confirmation flag required in Safe Mode (MCP_SAFE_MODE=true).")
    ] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validates changes without applying them.")
    ] = False,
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
    source_name_or_id: Annotated[
        str, Field(description="Name or UUID of the source virtual machine to clone.")
    ],
    new_name: Annotated[str, Field(description="Name of the new cloned virtual machine.")],
    cluster: Annotated[
        str | None,
        Field(description="Optional target cluster name or UUID. Defaults to source VM's cluster."),
    ] = None,
    storage_domain: Annotated[
        str | None,
        Field(
            description="Optional target storage domain name or UUID where cloned disks will reside."
        ),
    ] = None,
    discard_snapshots: Annotated[
        bool, Field(description="If True, snapshots are collapsed into a single active image.")
    ] = False,
    wait: Annotated[
        bool,
        Field(
            description="If True, waits synchronously until the cloned VM finishes provisioning and is down (unlocked)."
        ),
    ] = False,
    timeout_seconds: Annotated[
        int, Field(description="Maximum seconds to wait when wait=True (default 120s).")
    ] = 120,
    dry_run: Annotated[
        bool,
        Field(
            description="If True, simulates validation and compatibility without executing clone."
        ),
    ] = False,
    confirm: Annotated[bool, Field(description="Confirmation flag required in Safe Mode.")] = False,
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
    name: Annotated[str, Field(description="Name of the new cluster.")],
    data_center: Annotated[str, Field(description="Name or UUID of the parent Data Center.")],
    cpu_type: Annotated[
        str | None,
        Field(description="Optional CPU type (e.g. 'Intel SandyBridge Family', 'AMD EPYC')."),
    ] = None,
    description: Annotated[
        str | None, Field(description="Optional description for the cluster.")
    ] = None,
    comment: Annotated[str | None, Field(description="Optional free-text comment.")] = None,
    compatibility_version: Annotated[
        str | None, Field(description="Optional compatibility version string (e.g. '4.7').")
    ] = None,
    scheduling_policy_id: Annotated[
        str | None, Field(description="UUID of workload placement scheduling policy.")
    ] = None,
    scheduling_policy_name: Annotated[
        str | None,
        Field(description="Name of scheduling policy (e.g. 'evenly_distributed', 'power_saving')."),
    ] = None,
    scheduling_policy_properties: Annotated[
        dict[str, str] | None,
        Field(
            description="Key-value threshold properties for scheduling policy (e.g. HighUtilization, LowUtilization)."
        ),
    ] = None,
    ballooning_enabled: Annotated[
        bool | None,
        Field(description="Enable or disable memory ballooning optimization for the cluster."),
    ] = None,
    ha_reservation: Annotated[
        bool | None,
        Field(description="Enable or disable High Availability hardware capacity reservation."),
    ] = None,
    ksm_enabled: Annotated[
        bool | None,
        Field(description="Enable or disable Kernel Samepage Merging (KSM) memory de-duplication."),
    ] = None,
    fencing_enabled: Annotated[
        bool | None,
        Field(description="Whether host IPMI/power fencing is enabled for the cluster."),
    ] = None,
    switch_type: Annotated[
        str | None, Field(description="Virtual network switch framework ('legacy' or 'ovs').")
    ] = None,
    memory_overcommit_percent: Annotated[
        int | None,
        Field(description="Memory overcommit allowance percentage (e.g. 100, 150, 200)."),
    ] = None,
    error_handling: Annotated[
        str | None,
        Field(
            description="Strategy upon VM deployment error ('migrate', 'do_not_migrate', 'migrate_highly_available')."
        ),
    ] = None,
    mac_pool_id: Annotated[
        str | None, Field(description="UUID of default MAC address pool.")
    ] = None,
    confirm: Annotated[
        bool, Field(description="Confirmation flag required in Safe Mode (MCP_SAFE_MODE=true).")
    ] = False,
    dry_run: Annotated[
        bool,
        Field(description="If True, validates configuration and pre-conditions without creating."),
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Name or UUID of the cluster to remove.")],
    dry_run: Annotated[
        bool, Field(description="If True, simulates validation without removing the cluster.")
    ] = False,
    confirm: Annotated[
        bool, Field(description="Confirmation flag required in Safe Mode (MCP_SAFE_MODE=true).")
    ] = False,
) -> ClusterOperationResult:
    """Delete an empty virtualization cluster."""
    return delete_cluster_tool(name_or_id=name_or_id, dry_run=dry_run, confirm=confirm)


@mcp.tool(
    name="ovirt_datacenter_create",
    description="Create a new Data Center in oVirt / OLVM with shared or local storage configuration.",
)
def ovirt_datacenter_create(
    name: Annotated[str, Field(description="Name of the new Data Center.")],
    local_storage: Annotated[
        bool,
        Field(
            description="If True, configures the Data Center for local storage domains instead of shared storage."
        ),
    ] = False,
    description: Annotated[
        str | None, Field(description="Optional description of the Data Center.")
    ] = None,
    comment: Annotated[
        str | None, Field(description="Optional comment on the Data Center.")
    ] = None,
    compatibility_version: Annotated[
        str | None, Field(description="Optional compatibility version string (e.g. '4.7').")
    ] = None,
    quota_mode: Annotated[
        str | None,
        Field(
            description="Quota enforcement mode ('audit', 'enabled', 'disabled'). Default is 'disabled'."
        ),
    ] = "disabled",
    confirm: Annotated[
        bool, Field(description="Confirmation flag required in Safe Mode (MCP_SAFE_MODE=true).")
    ] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validates configuration without creating.")
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Name or UUID of the Data Center to remove.")],
    force: Annotated[
        bool,
        Field(
            description="If True, forces removal even if storage domains or clusters are attached."
        ),
    ] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validates removal without deleting.")
    ] = False,
    confirm: Annotated[
        bool, Field(description="Confirmation flag required in Safe Mode (MCP_SAFE_MODE=true).")
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Name or UUID of the Data Center to update.")],
    name: Annotated[
        str | None, Field(description="Optional new display name for the Data Center.")
    ] = None,
    description: Annotated[
        str | None, Field(description="Optional updated description text.")
    ] = None,
    comment: Annotated[str | None, Field(description="Optional administrative comment.")] = None,
    compatibility_version: Annotated[
        str | None, Field(description="Optional compatibility level (e.g. '4.7').")
    ] = None,
    quota_mode: Annotated[
        str | None, Field(description="Quota enforcement mode ('disabled', 'audit', 'enabled').")
    ] = None,
    mac_pool_id: Annotated[
        str | None, Field(description="Optional UUID of the default MAC address pool.")
    ] = None,
    confirm: Annotated[
        bool, Field(description="Confirmation flag required in Safe Mode (MCP_SAFE_MODE=true).")
    ] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validates parameters without applying changes.")
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Current name or UUID of the host.")],
    name: Annotated[
        str | None, Field(description="Optional new display name for the host.")
    ] = None,
    comment: Annotated[
        str | None, Field(description="Optional updated comment for the host.")
    ] = None,
    cluster: Annotated[
        str | None,
        Field(
            description="Optional target cluster name or UUID to move the host to (host must be in maintenance)."
        ),
    ] = None,
    address: Annotated[
        str | None, Field(description="Optional new IP address or FQDN for the host.")
    ] = None,
    ssh_port: Annotated[
        int | None, Field(description="Optional custom SSH management port.")
    ] = None,
    spm_priority: Annotated[
        int | None,
        Field(description="Optional Storage Pool Manager (SPM) priority score (1-10, default 5)."),
    ] = None,
    confirm: Annotated[
        bool, Field(description="Confirmation flag required in Safe Mode (MCP_SAFE_MODE=true).")
    ] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validates changes without applying them.")
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Name or UUID of the logical network to update.")],
    name: Annotated[str | None, Field(description="Optional updated name for the network.")] = None,
    description: Annotated[str | None, Field(description="Optional updated description.")] = None,
    comment: Annotated[str | None, Field(description="Optional updated comment.")] = None,
    vlan_tag: Annotated[
        int | None, Field(description="Optional updated 802.1Q VLAN ID (0-4094).")
    ] = None,
    mtu: Annotated[
        int | None, Field(description="Optional updated MTU in bytes (e.g. 1500 or 9000).")
    ] = None,
    confirm: Annotated[
        bool, Field(description="Confirmation flag required when MCP_SAFE_MODE is enabled.")
    ] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validates update parameters without applying changes.")
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Name or UUID of the template to update.")],
    name: Annotated[
        str | None, Field(description="Optional updated name for the template.")
    ] = None,
    description: Annotated[str | None, Field(description="Optional updated description.")] = None,
    comment: Annotated[str | None, Field(description="Optional updated comment.")] = None,
    confirm: Annotated[bool, Field(description="Confirmation flag required in safe-mode.")] = False,
    dry_run: Annotated[
        bool, Field(description="If True, validates update parameters without applying changes.")
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Name or UUID of the Storage Domain to update.")],
    name: Annotated[
        str | None, Field(description="Optional updated name for the Storage Domain.")
    ] = None,
    description: Annotated[str | None, Field(description="Optional updated description.")] = None,
    comment: Annotated[str | None, Field(description="Optional updated comment.")] = None,
    warning_low_space_indicator: Annotated[
        int | None, Field(description="Low space warning threshold in percent (0-100).")
    ] = None,
    critical_space_action_blocker: Annotated[
        int | None, Field(description="Critical space blocking threshold in GB.")
    ] = None,
    dry_run: Annotated[
        bool, Field(description="If True, validates update parameters without applying changes.")
    ] = False,
    confirm: Annotated[bool, Field(description="Confirmation flag required in safe-mode.")] = False,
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the virtual disk.")],
    target_format: Annotated[
        str, Field(description="Desired target disk format: 'cow' (qcow2) or 'raw'.")
    ],
    sparse: Annotated[
        bool | None,
        Field(
            description="Optional allocation policy: True for thin-provisioned / sparse, False for preallocated."
        ),
    ] = None,
    wait: Annotated[
        bool, Field(description="If True, waits synchronously until conversion completes.")
    ] = False,
    timeout_seconds: Annotated[int, Field(description="Maximum time to wait if wait=True.")] = 300,
    dry_run: Annotated[
        bool, Field(description="If True, simulates without converting the disk.")
    ] = False,
    confirm: Annotated[bool, Field(description="Confirmation flag required in Safe Mode.")] = False,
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the direct LUN disk.")],
    confirm: Annotated[
        bool, Field(description="Confirmation flag required in Safe Mode (MCP_SAFE_MODE=true).")
    ] = False,
    dry_run: Annotated[
        bool, Field(description="If True, simulates without executing refresh.")
    ] = False,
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
    storage_domain: Annotated[str, Field(description="Storage Domain name or UUID.")],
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
    storage_domain: Annotated[
        str, Field(description="Storage Domain name or UUID where the VM resides.")
    ],
    vm_id: Annotated[str, Field(description="UUID of the unregistered virtual machine.")],
    cluster: Annotated[str, Field(description="Target cluster name or UUID to assign the VM to.")],
    new_name: Annotated[
        str | None, Field(description="Optional new display name for the registered VM.")
    ] = None,
    allow_partial_import: Annotated[
        bool, Field(description="If True, allows registering VM even if some disks are missing.")
    ] = False,
    reassign_bad_macs: Annotated[
        bool, Field(description="If True, reassigns conflicting MAC addresses automatically.")
    ] = True,
    dry_run: Annotated[
        bool, Field(description="If True, validates registration parameters without importing.")
    ] = False,
    confirm: Annotated[bool, Field(description="Confirmation flag required in safe-mode.")] = False,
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
    source_host: Annotated[
        str, Field(description="Name or UUID of the host to copy network attachments from.")
    ],
    target_host: Annotated[
        str,
        Field(description="Name or UUID of the host that will receive the network configuration."),
    ],
    dry_run: Annotated[
        bool, Field(description="If True, simulates the action without altering networks.")
    ] = False,
    confirm: Annotated[bool, Field(description="Confirmation flag required in Safe Mode.")] = False,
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
    name_or_id: Annotated[
        str, Field(description="Display name or UUID of the pending host to approve.")
    ],
    cluster: Annotated[
        str | None, Field(description="Target cluster name or UUID where the host will be placed.")
    ] = None,
    activate: Annotated[
        bool, Field(description="If True, activates host after approval (defaults to True).")
    ] = True,
    reboot: Annotated[
        bool, Field(description="If True, reboots host after approval (defaults to True).")
    ] = True,
    confirm: Annotated[
        bool, Field(description="Confirmation flag required in Safe Mode (MCP_SAFE_MODE=true).")
    ] = False,
    dry_run: Annotated[
        bool, Field(description="If True, simulates approval without executing it.")
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Display name or UUID of the cluster.")],
    action: Annotated[
        str, Field(description="Upgrade action: 'start', 'stop', or 'update_progress'.")
    ] = "start",
    percent_complete: Annotated[
        int | None,
        Field(description="Progress percentage (0-100) when action is 'update_progress'."),
    ] = None,
    correlation_id: Annotated[
        str | None, Field(description="Optional tracking identifier for correlated audit events.")
    ] = None,
    dry_run: Annotated[
        bool, Field(description="If True, simulates without triggering cluster upgrade.")
    ] = False,
    confirm: Annotated[
        bool,
        Field(
            description="Confirmation flag required in Safe Mode when starting or stopping upgrade."
        ),
    ] = False,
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
    name_or_id: Annotated[str, Field(description="Virtual machine name or UUID.")],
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
    name_or_id: Annotated[str, Field(description="Virtual machine name or UUID.")],
    model: Annotated[
        str, Field(description="Hardware watchdog model ('i6300esb' or 'diag288').")
    ] = "i6300esb",
    action: Annotated[
        str, Field(description="Expiration action ('reset', 'poweroff', 'pause', 'dump', 'none').")
    ] = "reset",
    dry_run: Annotated[
        bool, Field(description="If True, simulates without adding the watchdog.")
    ] = False,
    confirm: Annotated[bool, Field(description="Confirmation flag required in Safe Mode.")] = False,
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
    name_or_id: Annotated[str, Field(description="Virtual machine name or UUID.")],
    watchdog_id: Annotated[
        str | None,
        Field(
            description="Optional UUID of watchdog device. If omitted, removes first configured watchdog."
        ),
    ] = None,
    dry_run: Annotated[
        bool, Field(description="If True, simulates without removing the watchdog.")
    ] = False,
    confirm: Annotated[bool, Field(description="Confirmation flag required in Safe Mode.")] = False,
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
    name_or_id: Annotated[str, Field(description="Virtual machine name or UUID.")],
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
    name_or_id: Annotated[str, Field(description="Virtual machine name or UUID.")],
    host_device_name: Annotated[
        str, Field(description="System name of the host device (e.g. 'pci_0000_00_16_3').")
    ],
    dry_run: Annotated[
        bool, Field(description="If True, simulates without attaching the device.")
    ] = False,
    confirm: Annotated[bool, Field(description="Confirmation flag required in Safe Mode.")] = False,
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
    name_or_id: Annotated[str, Field(description="Virtual machine name or UUID.")],
    host_device_name: Annotated[
        str, Field(description="System name of the host device to detach.")
    ],
    dry_run: Annotated[
        bool, Field(description="If True, simulates without detaching the device.")
    ] = False,
    confirm: Annotated[bool, Field(description="Confirmation flag required in Safe Mode.")] = False,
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
    name_or_id: Annotated[
        str, Field(description="Display name or UUID of the source virtual machine.")
    ],
    snapshot_id: Annotated[str, Field(description="UUID of the snapshot to clone from.")],
    new_name: Annotated[
        str, Field(description="Display name for the newly cloned virtual machine.")
    ],
    cluster: Annotated[
        str | None,
        Field(
            description="Optional target cluster name or UUID (defaults to source VM's cluster)."
        ),
    ] = None,
    wait: Annotated[
        bool,
        Field(
            description="If True, waits synchronously until the new VM finishes cloning and reaches 'down' status."
        ),
    ] = False,
    timeout_seconds: Annotated[
        int, Field(description="Maximum seconds to wait when wait=True.")
    ] = 180,
    dry_run: Annotated[
        bool, Field(description="If True, validates parameters without cloning.")
    ] = False,
    confirm: Annotated[bool, Field(description="Confirmation flag required in Safe Mode.")] = False,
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


# =========================================================================
# MCP Resources & Guided Workflow Prompts
# =========================================================================


@mcp.resource(
    "ovirt://server/config",
    name="ovirt_server_config",
    title="oVirt MCP Server Runtime Configuration",
    description="Sanitized runtime MCP configuration and security posture (no secrets exposed).",
    mime_type="application/json",
)
async def resource_server_config() -> str:
    """Return sanitized runtime MCP server settings."""
    cfg = get_config()
    tools = await mcp.list_tools()
    payload = {
        "version": __version__,
        "ovirt_url": cfg.sanitized_url(),
        "ovirt_username": cfg.ovirt_username,
        "ovirt_insecure": cfg.ovirt_insecure,
        "mcp_safe_mode": cfg.mcp_safe_mode,
        "mcp_read_only": cfg.mcp_read_only,
        "mcp_compact_mode": cfg.mcp_compact_mode,
        "mcp_tool_profile": cfg.mcp_tool_profile,
        "mcp_tool_groups": cfg.mcp_tool_groups,
        "mcp_transport": cfg.mcp_transport,
        "registered_tools_count": len(tools),
    }
    return json.dumps(payload, indent=2)


@mcp.resource(
    "ovirt://docs/status-guards",
    name="ovirt_status_guards_docs",
    title="oVirt Lifecycle Pre-flight Status Guards",
    description="Lifecycle state machine rules, transitional state blacklists, and remediation guide.",
    mime_type="text/markdown",
)
def resource_status_guards_docs() -> str:
    """Return docs/STATUS_GUARDS.md content if available."""
    doc_path = Path(__file__).resolve().parent.parent.parent / "docs" / "STATUS_GUARDS.md"
    if doc_path.exists():
        return doc_path.read_text(encoding="utf-8")
    return "STATUS_GUARDS.md documentation not available in this installation."


@mcp.resource(
    "ovirt://docs/scheduling-properties",
    name="ovirt_scheduling_property_specs",
    title="Cluster Scheduling Policy Property Specifications",
    description="Allowed units, ranges, and descriptions for cluster scheduling_policy_properties.",
    mime_type="application/json",
)
def resource_scheduling_properties() -> str:
    """Return cluster scheduling policy property specifications."""
    return json.dumps(get_scheduling_policy_property_specs(), indent=2)


@mcp.resource(
    "ovirt://inventory/summary",
    name="ovirt_inventory_summary",
    title="Live oVirt Infrastructure Inventory Summary",
    description="Real-time JSON summary of clusters, hosts, and virtual machines.",
    mime_type="application/json",
)
async def resource_inventory_summary() -> str:
    """Return a compact live snapshot of clusters, hosts, and VMs without blocking the event loop."""

    def _collect() -> dict[str, Any]:
        clusters = [c.model_dump() for c in list_clusters_tool()]
        hosts = [h.model_dump() for h in list_hosts_tool()]
        vms = [v.model_dump() for v in list_vms_tool(max_results=200)]
        return {
            "clusters_count": len(clusters),
            "hosts_count": len(hosts),
            "vms_count": len(vms),
            "clusters": clusters,
            "hosts": hosts,
            "vms": vms,
        }

    payload = await anyio.to_thread.run_sync(_collect)
    return json.dumps(payload, indent=2, default=str)


@mcp.prompt(
    name="ovirt_host_maintenance_workflow",
    title="Host Maintenance & Evacuation Workflow",
    description="Safe step-by-step workflow to inspect and place a hypervisor host into maintenance mode.",
)
def prompt_host_maintenance(host_name: str) -> str:
    """Generate a guided safe workflow prompt for host maintenance."""
    return (
        f"Safely prepare hypervisor host '{host_name}' for maintenance in oVirt/OLVM:\n"
        f"1. Call `ovirt_host_get(name_or_id='{host_name}')` to inspect status, active_vms_count, spm_status, and power_management.\n"
        "2. Verify cluster HA capacity with `ovirt_cluster_get` and check running jobs via `ovirt_job_list`.\n"
        f"3. Run `ovirt_host_maintenance(name_or_id='{host_name}', dry_run=True)` first to validate preconditions without changing state.\n"
        "4. Present the dry-run findings to the operator and only execute with `confirm=True` after explicit approval."
    )


@mcp.prompt(
    name="ovirt_power_saving_tuning",
    title="Cluster Power Saving & Fencing Audit",
    description="Guided prompt for validating host fencing and safely tuning cluster power_saving policies.",
)
def prompt_power_saving_tuning(cluster_name: str) -> str:
    """Generate a guided prompt for auditing and configuring cluster power_saving."""
    return (
        f"Audit and configure power_saving scheduling for cluster '{cluster_name}':\n"
        f"1. Inspect `ovirt_cluster_get(name_or_id='{cluster_name}')` and `ovirt_scheduling_policy_get(name_or_id='power_saving')`.\n"
        "2. Check `ovirt_host_list` and `ovirt_host_fence_agent_list` for every host in the cluster to confirm out-of-band fencing is configured.\n"
        "3. Preserve existing `custom_scheduling_policy_properties` while adjusting `HighUtilization` (50-99), `LowUtilization` (0-49), `HostsInReserve`, or `EnableAutomaticHostPowerManagement`.\n"
        f"4. Always simulate first using `ovirt_cluster_update(name_or_id='{cluster_name}', ..., dry_run=True)` before applying with `confirm=True`."
    )


@mcp.prompt(
    name="ovirt_vm_troubleshooting",
    title="VM Diagnostics & Telemetry Triage",
    description="Guided prompt for diagnosing VM outages, high latency, or failed migrations.",
)
def prompt_vm_troubleshooting(vm_name: str) -> str:
    """Generate a diagnostic workflow prompt for VM troubleshooting."""
    return (
        f"Diagnose virtual machine '{vm_name}' in oVirt/OLVM using read-only tools:\n"
        f"1. Call `ovirt_vm_get(name_or_id='{vm_name}', compact=False)` to inspect status, host_name, disks, IOPS/latency, and vNICs.\n"
        f"2. Check recent lifecycle events with `ovirt_vm_events(name_or_id='{vm_name}', max_results=20)` and `ovirt_job_list`.\n"
        "3. Inspect the hosting hypervisor (`ovirt_host_stats`, `ovirt_host_events`) and backing storage domains (`ovirt_storage_domain_get`).\n"
        "4. Summarize root causes and propose remediation steps (`dry_run=True` before any mutating recovery action)."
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
        tools_count = len(asyncio.run(mcp.list_tools()))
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


def list_tools_cli() -> int:
    """Print registered MCP tools summary to stdout."""
    tools = sorted(asyncio.run(mcp.list_tools()), key=lambda t: t.name)
    print(f"ovirt-mcp v{__version__} - {len(tools)} registered tools:")
    for t in tools:
        desc = (t.description or "").splitlines()[0] if t.description else ""
        if len(desc) > 90:
            desc = desc[:87] + "..."
        print(f"  - {t.name}: {desc}")
    return 0


def build_cli_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser for ovirt-mcp."""
    parser = argparse.ArgumentParser(
        prog="ovirt-mcp",
        description=(
            "Enterprise Model Context Protocol (MCP) server for oVirt and "
            "Oracle Linux Virtualization Manager (OLVM)."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  ovirt-mcp                          Start MCP server (default: stdio)\n"
            "  ovirt-mcp --check                  Test engine connectivity & configuration\n"
            "  ovirt-mcp --list-tools             List all registered MCP tools\n"
            "  ovirt-mcp --transport sse --port 8000\n"
            "                                     Run over HTTP/SSE network transport\n"
            "\n"
            "Environment variables: OVIRT_URL, OVIRT_USERNAME, OVIRT_PASSWORD,\n"
            "MCP_SAFE_MODE, MCP_READ_ONLY, MCP_COMPACT_MODE, MCP_TRANSPORT."
        ),
    )
    parser.add_argument(
        "action",
        nargs="?",
        choices=("check", "health", "audit", "coverage"),
        help="Optional CLI action instead of starting the MCP server.",
    )
    parser.add_argument(
        "-V",
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    parser.add_argument(
        "--check",
        "--health",
        action="store_true",
        dest="check",
        help="Run a pre-flight connection and configuration health check and exit.",
    )
    parser.add_argument(
        "--audit",
        "--coverage",
        action="store_true",
        dest="audit",
        help="Run the SDK parity and coverage audit script and exit.",
    )
    parser.add_argument(
        "--list-tools",
        action="store_true",
        help="Print all registered MCP tools and exit.",
    )
    parser.add_argument(
        "--transport",
        choices=("stdio", "sse", "streamable-http"),
        default=None,
        help="Override MCP_TRANSPORT ('stdio', 'sse', or 'streamable-http').",
    )
    parser.add_argument(
        "--host",
        default=None,
        help="Override MCP_HOST bind address for HTTP/SSE transport.",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=None,
        help="Override MCP_PORT listen port for HTTP/SSE transport.",
    )
    parser.add_argument(
        "--profile",
        choices=("full", "read-only", "core"),
        default=None,
        help="Override MCP_TOOL_PROFILE ('full', 'read-only', or 'core').",
    )
    parser.add_argument(
        "--tool-groups",
        default=None,
        help="Comma-separated resource groups to expose (e.g. 'vm,host,cluster').",
    )
    return parser


def main(argv: list[str] | None = None) -> None:
    """Run the MCP server over standard I/O (stdio), network HTTP/SSE transport, or CLI utilities."""
    parser = build_cli_parser()
    parsed = parser.parse_args(argv)

    config = get_config()
    profile = parsed.profile or config.mcp_tool_profile
    groups = parsed.tool_groups if parsed.tool_groups is not None else config.mcp_tool_groups
    enabled_count = mcp.set_tool_filter(profile=profile, groups=groups)

    if parsed.check or parsed.action in ("check", "health"):
        sys.exit(check_connection_cli())

    if parsed.audit or parsed.action in ("audit", "coverage"):
        sys.exit(run_audit_cli())

    if parsed.list_tools:
        sys.exit(list_tools_cli())

    transport = (parsed.transport or config.mcp_transport).strip().lower()
    host = parsed.host or config.mcp_host
    port = parsed.port if parsed.port is not None else config.mcp_port
    logger.info("Active tool profile='%s', exposed_tools=%d", profile, enabled_count)

    if transport in ("sse", "streamable-http"):
        auth_token = config.mcp_auth_token.get_secret_value() if config.mcp_auth_token else None
        mcp.configure_network_auth(auth_token, host=host, port=port, transport=transport)
        logger.info(
            "Starting oVirt/OLVM MCP server in network daemon mode (transport='%s', bind='%s:%d', auth=%s)...",
            transport,
            host,
            port,
            bool(auth_token),
        )
        if transport == "streamable-http":
            mcp.run(transport="streamable-http", host=host, port=port)
        else:
            mcp.run(transport="sse", host=host, port=port)
    else:
        logger.info("Starting oVirt/OLVM MCP server in interactive stdio mode...")
        mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
