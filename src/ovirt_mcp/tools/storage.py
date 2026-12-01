"""Storage Domain management tools for oVirt / OLVM."""

import contextlib
import logging
from typing import Any

from ovirtsdk4 import types as sdk_types

from ovirt_mcp.client import get_client
from ovirt_mcp.client.exceptions import OvirtMCPError, OvirtValidationError
from ovirt_mcp.models.storage import (
    StorageConnectionInfo,
    StorageDomainDetail,
    StorageDomainIoStats,
    StorageDomainResult,
    StorageDomainSummary,
    StorageDomainTopDiskIo,
    StorageLogicalUnit,
)
from ovirt_mcp.models.vm import VmCreateResult, VmSummary
from ovirt_mcp.tools.disks import extract_disk_io_stats
from ovirt_mcp.tools.guards import (
    audit_log,
    require_destructive_confirmation,
    require_mutation_allowed,
    require_storage_domain_status,
)
from ovirt_mcp.tools.vms import extract_vm_summary

logger = logging.getLogger("ovirt_mcp.tools.storage")


def _is_mock_object(val: Any) -> bool:
    """Return True if val is a unittest Mock object."""
    if val is None:
        return False
    return type(val).__name__ in ("MagicMock", "Mock", "NonCallableMagicMock", "AsyncMock")


def _clean_opt_str(val: Any) -> str | None:
    """Return string or None if unset or a mock object."""
    if val is None or _is_mock_object(val):
        return None
    if isinstance(val, str):
        return val.strip() or None
    return str(val).strip() or None


def _clean_enum_str(val: Any) -> str | None:
    """Safely extract lowercase string from an SDK enum, string, or mock with .value."""
    if val is None:
        return None
    raw = getattr(val, "value", val)
    if raw is None or _is_mock_object(raw):
        return None
    s = str(raw).strip().lower()
    return s or None


def _clean_opt_int(val: Any) -> int | None:
    """Safely extract integer or None."""
    if val is None or _is_mock_object(val):
        return None
    try:
        return int(val)
    except (ValueError, TypeError):
        return None


def _bytes_to_gb(byte_val: Any) -> float:
    """Safely convert bytes to gigabytes rounded to 2 decimal places."""
    if byte_val is None or _is_mock_object(byte_val):
        return 0.0
    try:
        return round(float(byte_val) / (1024**3), 2)
    except (ValueError, TypeError):
        return 0.0


def _build_storage_domain_summary(
    sd: Any,
    dc_map: dict[str, list[str]],
    dc_status_map: dict[str, str],
) -> StorageDomainSummary:
    """Build StorageDomainSummary from an SDK StorageDomain object."""
    avail_gb = _bytes_to_gb(getattr(sd, "available", None))
    used_gb = _bytes_to_gb(getattr(sd, "used", None))
    comm_gb = _bytes_to_gb(getattr(sd, "committed", None))
    total_gb = round(avail_gb + used_gb, 2)
    usage_pct = round((used_gb / total_gb) * 100, 1) if total_gb > 0 else 0.0

    sd_id = str(sd.id)
    attached_dcs = dc_map.get(sd_id, [])

    # Determine status: check DC status if attached, or unattached
    status_str = dc_status_map.get(sd_id)
    if not status_str:
        if getattr(sd, "status", None) and not _is_mock_object(sd.status):
            status_str = str(sd.status)
        else:
            status_str = "attached" if attached_dcs else "unattached"

    storage_type_str = "unknown"
    addr_str: str | None = None
    path_str: str | None = None
    target_str: str | None = None
    port_val: int | None = None
    portal_val: str | None = None
    nfs_ver: str | None = None
    mount_opts: str | None = None
    vg_id: str | None = None
    lun_serials: list[str] = []
    lun_count = 0

    if getattr(sd, "storage", None):
        st = sd.storage
        if getattr(st, "type", None):
            storage_type_str = _clean_enum_str(st.type) or "unknown"
        addr_str = _clean_opt_str(getattr(st, "address", None))
        path_str = _clean_opt_str(getattr(st, "path", None))
        target_str = _clean_opt_str(getattr(st, "target", None))
        port_val = _clean_opt_int(getattr(st, "port", None))
        portal_val = _clean_opt_str(getattr(st, "portal", None))
        nfs_ver = _clean_enum_str(getattr(st, "nfs_version", None))
        mount_opts = _clean_opt_str(getattr(st, "mount_options", None))

        vg_obj = getattr(st, "volume_group", None)
        if vg_obj:
            vg_id = _clean_opt_str(getattr(vg_obj, "id", None))

        # Check LUNs on storage or volume_group
        raw_luns = getattr(st, "logical_units", None)
        if not raw_luns and vg_obj:
            raw_luns = getattr(vg_obj, "logical_units", None)

        if raw_luns:
            with contextlib.suppress(Exception):
                for lu in raw_luns:
                    lun_count += 1
                    s = _clean_opt_str(getattr(lu, "serial", None))
                    if s and s not in lun_serials:
                        lun_serials.append(s)
                    if not target_str:
                        target_str = _clean_opt_str(getattr(lu, "target", None))
                    if not addr_str:
                        addr_str = _clean_opt_str(getattr(lu, "address", None))
                    if not portal_val:
                        portal_val = _clean_opt_str(getattr(lu, "portal", None))
                    if port_val is None:
                        port_val = _clean_opt_int(getattr(lu, "port", None))

    format_str: str | None = None
    if getattr(sd, "storage_format", None) and not _is_mock_object(sd.storage_format):
        format_str = str(sd.storage_format).lower()

    overcommit_ratio = round(comm_gb / total_gb, 2) if total_gb > 0 and comm_gb is not None else 0.0

    warn_ind = getattr(sd, "warning_low_space_indicator", None)
    crit_block = getattr(sd, "critical_space_action_blocker", None)
    space_health = "ok"
    if crit_block is not None and not _is_mock_object(crit_block) and avail_gb <= float(crit_block):
        space_health = "critical_space"
    elif (
        warn_ind is not None
        and not _is_mock_object(warn_ind)
        and total_gb > 0
        and ((avail_gb / total_gb) * 100.0) <= float(warn_ind)
    ):
        space_health = "warning_low_space"

    return StorageDomainSummary(
        id=sd_id,
        name=str(sd.name),
        type=str(sd.type).lower()
        if getattr(sd, "type", None) and not _is_mock_object(sd.type)
        else "data",
        storage_type=storage_type_str,
        status=status_str.lower(),
        available_gb=avail_gb,
        used_gb=used_gb,
        committed_gb=comm_gb,
        total_gb=total_gb,
        usage_percent=usage_pct,
        overcommit_ratio=overcommit_ratio,
        space_health=space_health,
        storage_format=format_str,
        address=addr_str,
        path=path_str,
        target=target_str,
        port=port_val,
        portal=portal_val,
        nfs_version=nfs_ver,
        mount_options=mount_opts,
        volume_group_id=vg_id,
        lun_serials=lun_serials,
        lun_count=lun_count,
        data_centers=attached_dcs,
    )


# =========================================================================
# 1. Storage Domain Inspection
# =========================================================================


def ovirt_storage_domain_list() -> list[StorageDomainSummary]:
    """List all Storage Domains in oVirt / OLVM with capacity and status.

    Returns:
        List of StorageDomainSummary objects including type, protocol, capacity in GB,
        usage percent, and attached Data Centers.
    """
    client = get_client()
    conn = client.get_connection()
    sys_svc = conn.system_service()
    sds_svc = sys_svc.storage_domains_service()

    # Pre-fetch Data Centers to map domain attachments and statuses
    dc_map: dict[str, list[str]] = {}
    dc_status_map: dict[str, str] = {}
    try:
        dcs = sys_svc.data_centers_service().list()
        for dc in dcs:
            dc_svc = sys_svc.data_centers_service().data_center_service(dc.id)
            attached = dc_svc.storage_domains_service().list()
            for a in attached:
                a_id = str(a.id)
                dc_map.setdefault(a_id, []).append(str(dc.name))
                if getattr(a, "status", None):
                    dc_status_map[a_id] = str(a.status)
    except Exception as e:
        logger.debug("Failed querying Data Centers for storage domain attachments: %s", e)

    domains = sds_svc.list()
    result: list[StorageDomainSummary] = []

    for sd in domains:
        result.append(_build_storage_domain_summary(sd, dc_map, dc_status_map))

    return result


def ovirt_storage_domain_get(name_or_id: str) -> StorageDomainDetail:
    """Get deep configuration, thresholds, and object counts for a Storage Domain.

    Args:
        name_or_id: Display name or UUID of the storage domain.

    Returns:
        StorageDomainDetail object.
    """
    client = get_client()
    conn = client.get_connection()
    sys_svc = conn.system_service()
    sds_svc = sys_svc.storage_domains_service()

    sd = client.find_resource_by_id_or_name(sds_svc, name_or_id, "storage_domain")
    sd_svc = sds_svc.storage_domain_service(sd.id)
    sd_detail = sd_svc.get()

    # Build basic summary
    dc_map: dict[str, list[str]] = {}
    dc_status_map: dict[str, str] = {}
    try:
        dcs = sys_svc.data_centers_service().list()
        for dc in dcs:
            dc_svc = sys_svc.data_centers_service().data_center_service(dc.id)
            attached = dc_svc.storage_domains_service().list()
            for a in attached:
                a_id = str(a.id)
                dc_map.setdefault(a_id, []).append(str(dc.name))
                if getattr(a, "status", None):
                    dc_status_map[a_id] = str(a.status)
    except Exception as e:
        logger.debug("Failed querying Data Centers: %s", e)

    summary = _build_storage_domain_summary(sd_detail, dc_map, dc_status_map)

    # Count disks and calculate aggregate real-time I/O telemetry
    disks_count = 0
    top_io_disks: list[StorageDomainTopDiskIo] = []
    tot_read_bytes = 0.0
    tot_write_bytes = 0.0
    tot_read_mb = 0.0
    tot_write_mb = 0.0
    tot_read_iops = 0.0
    tot_write_iops = 0.0
    read_latencies: list[float] = []
    write_latencies: list[float] = []
    active_disks_count = 0

    try:
        sd_disks = sd_svc.disks_service().list()
        disks_count = len(sd_disks)
        disks_service = sys_svc.disks_service()
        for d in sd_disks:
            d_id = str(getattr(d, "id", ""))
            d_name = str(getattr(d, "name", None) or d_id)
            d_io = None
            with contextlib.suppress(Exception):
                d_io = extract_disk_io_stats(disks_service.disk_service(d_id))

            if d_io:
                active_disks_count += 1
                tot_read_bytes += d_io.read_bytes_sec
                tot_write_bytes += d_io.write_bytes_sec
                tot_read_mb += d_io.read_mb_sec
                tot_write_mb += d_io.write_mb_sec
                tot_read_iops += d_io.read_iops
                tot_write_iops += d_io.write_iops
                if d_io.read_latency_ms > 0:
                    read_latencies.append(d_io.read_latency_ms)
                if d_io.write_latency_ms > 0:
                    write_latencies.append(d_io.write_latency_ms)

                top_io_disks.append(
                    StorageDomainTopDiskIo(
                        disk_id=d_id,
                        disk_name=d_name,
                        read_mb_sec=d_io.read_mb_sec,
                        write_mb_sec=d_io.write_mb_sec,
                        read_iops=d_io.read_iops,
                        write_iops=d_io.write_iops,
                        read_latency_ms=d_io.read_latency_ms,
                        write_latency_ms=d_io.write_latency_ms,
                    )
                )

        top_io_disks.sort(
            key=lambda x: (x.read_mb_sec + x.write_mb_sec) * 100 + x.read_iops + x.write_iops,
            reverse=True,
        )
        top_io_disks = top_io_disks[:10]
    except Exception as e:
        logger.debug("Failed calculating disk statistics in storage domain %s: %s", sd.id, e)

    avg_read_lat = round(sum(read_latencies) / len(read_latencies), 3) if read_latencies else 0.0
    avg_write_lat = (
        round(sum(write_latencies) / len(write_latencies), 3) if write_latencies else 0.0
    )

    io_stats = StorageDomainIoStats(
        total_read_bytes_sec=round(tot_read_bytes, 1),
        total_write_bytes_sec=round(tot_write_bytes, 1),
        total_read_mb_sec=round(tot_read_mb, 3),
        total_write_mb_sec=round(tot_write_mb, 3),
        total_read_iops=round(tot_read_iops, 1),
        total_write_iops=round(tot_write_iops, 1),
        avg_read_latency_ms=avg_read_lat,
        avg_write_latency_ms=avg_write_lat,
        active_disks_count=active_disks_count,
    )

    # Count templates
    templates_count = 0
    try:
        templates_count = len(sd_svc.templates_service().list())
    except Exception as e:
        logger.debug("Failed counting templates in storage domain %s: %s", sd.id, e)

    # Count and list VMs
    vms_count = 0
    vms_list: list[str] = []
    try:
        sd_vms = sd_svc.vms_service().list()
        vms_count = len(sd_vms)
        for v in sd_vms:
            v_name = getattr(v, "name", None)
            if v_name:
                vms_list.append(str(v_name))
    except Exception as e:
        logger.debug("Failed counting VMs in storage domain %s: %s", sd.id, e)

    warn_threshold = getattr(sd_detail, "warning_low_space_indicator", None)
    crit_threshold = getattr(sd_detail, "critical_space_action_blocker", None)

    # ── SAN / iSCSI Logical Units (LUNs) ──────────────────────────────────────
    logical_units: list[StorageLogicalUnit] = []
    st = getattr(sd_detail, "storage", None)
    if st:
        vg_obj = getattr(st, "volume_group", None)
        raw_luns = getattr(st, "logical_units", None)
        if not raw_luns and vg_obj:
            raw_luns = getattr(vg_obj, "logical_units", None)

        if raw_luns:
            with contextlib.suppress(Exception):
                for lu in raw_luns:
                    lu_id = _clean_opt_str(getattr(lu, "id", None))
                    if not lu_id:
                        continue
                    size_gb = _bytes_to_gb(getattr(lu, "size", None))
                    logical_units.append(
                        StorageLogicalUnit(
                            id=lu_id,
                            serial=_clean_opt_str(getattr(lu, "serial", None)),
                            vendor_id=_clean_opt_str(getattr(lu, "vendor_id", None)),
                            product_id=_clean_opt_str(getattr(lu, "product_id", None)),
                            size_gb=size_gb,
                            target=_clean_opt_str(getattr(lu, "target", None)) or summary.target,
                            address=_clean_opt_str(getattr(lu, "address", None)) or summary.address,
                            port=_clean_opt_int(getattr(lu, "port", None)) or summary.port,
                            portal=_clean_opt_str(getattr(lu, "portal", None)) or summary.portal,
                            paths=_clean_opt_int(getattr(lu, "paths", None)),
                            volume_group_id=_clean_opt_str(getattr(lu, "volume_group_id", None))
                            or summary.volume_group_id,
                            status=_clean_enum_str(getattr(lu, "status", None)),
                        )
                    )

    # ── Active Storage Connections (NFS / iSCSI / POSIX) ─────────────────────
    storage_connections: list[StorageConnectionInfo] = []
    try:
        raw_conns = []
        if hasattr(sd_svc, "storage_connections_service"):
            with contextlib.suppress(Exception):
                raw_conns = sd_svc.storage_connections_service().list()
        if not raw_conns and getattr(sd_detail, "storage_connections", None):
            raw_conns = sd_detail.storage_connections

        if raw_conns:
            for sc in raw_conns:
                sc_id = _clean_opt_str(getattr(sc, "id", None))
                sc_addr = _clean_opt_str(getattr(sc, "address", None))
                sc_path = _clean_opt_str(getattr(sc, "path", None))
                sc_target = _clean_opt_str(getattr(sc, "target", None))
                sc_port = _clean_opt_int(getattr(sc, "port", None))
                sc_portal = _clean_opt_str(getattr(sc, "portal", None))
                sc_type = _clean_enum_str(getattr(sc, "type", None))
                sc_nfs_ver = _clean_enum_str(getattr(sc, "nfs_version", None))
                sc_timeo = _clean_opt_int(getattr(sc, "nfs_timeo", None))
                sc_retrans = _clean_opt_int(getattr(sc, "nfs_retrans", None))
                sc_opts = _clean_opt_str(getattr(sc, "mount_options", None))
                sc_vfs = _clean_opt_str(getattr(sc, "vfs_type", None))
                storage_connections.append(
                    StorageConnectionInfo(
                        id=sc_id,
                        address=sc_addr,
                        path=sc_path,
                        target=sc_target,
                        port=sc_port,
                        portal=sc_portal,
                        type=sc_type,
                        nfs_version=sc_nfs_ver,
                        nfs_timeo=sc_timeo,
                        nfs_retrans=sc_retrans,
                        mount_options=sc_opts,
                        vfs_type=sc_vfs,
                    )
                )
    except Exception as e:
        logger.debug("Failed extracting storage connections in storage domain %s: %s", sd.id, e)

    # Fallback to synthesizing endpoint info from storage summary if no subcollection is configured
    if not storage_connections and (summary.address or summary.path or summary.target):
        storage_connections.append(
            StorageConnectionInfo(
                id=None,
                address=summary.address,
                path=summary.path,
                target=summary.target,
                port=summary.port,
                portal=summary.portal,
                type=summary.storage_type if summary.storage_type != "unknown" else None,
                nfs_version=summary.nfs_version,
                mount_options=summary.mount_options,
            )
        )

    return StorageDomainDetail(
        **summary.model_dump(),
        description=str(sd_detail.description)
        if getattr(sd_detail, "description", None) and not _is_mock_object(sd_detail.description)
        else None,
        comment=str(sd_detail.comment)
        if getattr(sd_detail, "comment", None) and not _is_mock_object(sd_detail.comment)
        else None,
        block_size=int(sd_detail.block_size)
        if getattr(sd_detail, "block_size", None) and not _is_mock_object(sd_detail.block_size)
        else None,
        discard_after_delete=bool(getattr(sd_detail, "discard_after_delete", False))
        if getattr(sd_detail, "discard_after_delete", None) is not None
        and not _is_mock_object(getattr(sd_detail, "discard_after_delete", None))
        else None,
        external_status=str(
            getattr(
                getattr(sd_detail, "external_status", None),
                "value",
                getattr(sd_detail, "external_status", None),
            )
        )
        if getattr(sd_detail, "external_status", None) is not None
        and not _is_mock_object(getattr(sd_detail, "external_status", None))
        else None,
        backup=bool(getattr(sd_detail, "backup", False))
        if getattr(sd_detail, "backup", None) is not None
        and not _is_mock_object(getattr(sd_detail, "backup", None))
        else None,
        master=bool(getattr(sd_detail, "master", False))
        if getattr(sd_detail, "master", None) is not None
        and not _is_mock_object(getattr(sd_detail, "master", None))
        else None,
        warning_low_space_indicator=int(warn_threshold)
        if warn_threshold is not None and not _is_mock_object(warn_threshold)
        else None,
        critical_space_action_blocker=int(crit_threshold)
        if crit_threshold is not None and not _is_mock_object(crit_threshold)
        else None,
        supports_discard=bool(getattr(sd_detail, "supports_discard", False))
        if not _is_mock_object(getattr(sd_detail, "supports_discard", None))
        else False,
        supports_discard_zeroes_data=bool(getattr(sd_detail, "supports_discard_zeroes_data", False))
        if not _is_mock_object(getattr(sd_detail, "supports_discard_zeroes_data", None))
        else False,
        wipe_after_delete=bool(getattr(sd_detail, "wipe_after_delete", False))
        if not _is_mock_object(getattr(sd_detail, "wipe_after_delete", None))
        else False,
        disks_count=disks_count,
        templates_count=templates_count,
        vms_count=vms_count,
        logical_units=logical_units,
        storage_connections=storage_connections,
        io_stats=io_stats,
        top_io_disks=top_io_disks,
        vms_list=vms_list,
    )


# =========================================================================
# 2. Storage Domain Lifecycle (Create / Attach / Activate / Maintenance / Detach / Delete)
# =========================================================================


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
    """Create a new NFS Storage Domain in oVirt / OLVM.

    The designated hypervisor host is instructed by the Engine to mount the NFS export
    and format the storage domain metadata.

    Args:
        name: Unique name for the storage domain.
        host_name_or_id: Hypervisor host responsible for initializing storage domain metadata.
        address: IP address or hostname of the NFS server (e.g. '192.0.2.20').
        path: Exported NFS directory path (e.g. '/exports/data').
        domain_type: Domain role: 'data', 'iso', or 'export' (default: 'data').
        nfs_version: NFS version: 'auto', 'v3', 'v4', 'v4_1', 'v4_2' (default: 'auto').
        description: Optional human-readable description.
        confirm: Confirmation flag required in Safe Mode (MCP_SAFE_MODE=true).
        dry_run: If True, validates configuration without creating storage domain.

    Returns:
        StorageDomainResult with creation details and UUID.
    """
    if not dry_run:
        require_destructive_confirmation(f"create NFS storage domain '{name}'", confirmed=confirm)
    else:
        require_mutation_allowed("ovirt_storage_domain_create_nfs")

    name_clean = name.strip()
    addr_clean = address.strip()
    path_clean = path.strip()
    if not name_clean or not addr_clean or not path_clean:
        raise OvirtValidationError("Storage domain name, NFS address, and path must not be empty.")

    client = get_client()
    conn = client.get_connection()
    sys_svc = conn.system_service()
    sds_svc = sys_svc.storage_domains_service()
    hosts_svc = sys_svc.hosts_service()

    # Pre-check existence
    for existing in sds_svc.list():
        if existing.name == name_clean:
            raise OvirtValidationError(
                f"Storage domain '{name_clean}' already exists (UUID: {existing.id}).",
                details={"name": name_clean, "storage_domain_id": str(existing.id)},
            )

    host = client.find_resource_by_id_or_name(hosts_svc, host_name_or_id, "host")

    # Map domain type enum
    dtype_lower = domain_type.strip().lower()
    sd_type = sdk_types.StorageDomainType.DATA
    if dtype_lower == "iso":
        sd_type = sdk_types.StorageDomainType.ISO
    elif dtype_lower == "export":
        sd_type = sdk_types.StorageDomainType.EXPORT

    # Map NFS version enum
    nfs_ver = sdk_types.NfsVersion.AUTO
    ver_clean = nfs_version.strip().lower()
    if ver_clean == "v3":
        nfs_ver = sdk_types.NfsVersion.V3
    elif ver_clean in ("v4", "v4_0"):
        nfs_ver = sdk_types.NfsVersion.V4
    elif ver_clean == "v4_1":
        nfs_ver = sdk_types.NfsVersion.V4_1
    elif ver_clean == "v4_2":
        nfs_ver = sdk_types.NfsVersion.V4_2

    host_storage = sdk_types.HostStorage(
        type=sdk_types.StorageType.NFS,
        address=addr_clean,
        path=path_clean,
        nfs_version=nfs_ver,
    )

    new_sd = sdk_types.StorageDomain(
        name=name_clean,
        description=description,
        type=sd_type,
        storage_format=sdk_types.StorageFormat.V5
        if sd_type == sdk_types.StorageDomainType.DATA
        else sdk_types.StorageFormat.V1,
        storage=host_storage,
        host=sdk_types.Host(id=host.id),
    )

    if dry_run:
        audit_log(
            "ovirt_storage_domain_create_nfs",
            name_clean,
            {
                "address": addr_clean,
                "path": path_clean,
                "host": str(host.name),
                "dry_run": True,
            },
            "SUCCESS",
        )
        return StorageDomainResult(
            success=True,
            storage_domain_id="dry-run-sd-id",
            storage_domain_name=name_clean,
            action="create_nfs",
            status="unattached",
            dry_run=True,
            message=(
                f"[DRY RUN] NFS Storage Domain '{name_clean}' configuration is valid and would be created "
                f"backed by {addr_clean}:{path_clean} initialized via host '{host.name}'."
            ),
        )

    try:
        created = sds_svc.add(new_sd)
    except Exception as e:
        logger.error(
            "Failed to create NFS storage domain %s on %s:%s: %s",
            name_clean,
            addr_clean,
            path_clean,
            e,
        )
        raise OvirtValidationError(
            f"Failed to create NFS storage domain '{name_clean}' on '{addr_clean}:{path_clean}': {e}",
            details={
                "name": name_clean,
                "address": addr_clean,
                "path": path_clean,
                "host": str(host.name),
            },
        ) from e

    audit_log(
        "ovirt_storage_domain_create_nfs",
        name_clean,
        {
            "storage_domain_id": str(created.id),
            "address": addr_clean,
            "path": path_clean,
            "host": str(host.name),
        },
        "SUCCESS",
    )

    return StorageDomainResult(
        success=True,
        storage_domain_id=str(created.id),
        storage_domain_name=str(created.name),
        action="create_nfs",
        status="unattached",
        message=(
            f"NFS Storage Domain '{created.name}' created successfully (UUID: {created.id}). "
            f"Backed by {addr_clean}:{path_clean}. Initialized via host '{host.name}'."
        ),
    )


def ovirt_storage_domain_attach(
    storage_domain_name_or_id: str,
    data_center_name_or_id: str,
    confirm: bool = False,
    dry_run: bool = False,
) -> StorageDomainResult:
    """Attach a Storage Domain to a Data Center.

    Args:
        storage_domain_name_or_id: Name or UUID of the storage domain to attach.
        data_center_name_or_id: Name or UUID of the target Data Center.
        confirm: Confirmation flag required in Safe Mode (MCP_SAFE_MODE=true).
        dry_run: If True, validates attachment eligibility without attaching.

    Returns:
        StorageDomainResult with attachment status.
    """
    if not dry_run:
        require_destructive_confirmation(
            f"attach storage domain '{storage_domain_name_or_id}' to data center '{data_center_name_or_id}'",
            confirmed=confirm,
        )
    else:
        require_mutation_allowed("ovirt_storage_domain_attach")

    client = get_client()
    conn = client.get_connection()
    sys_svc = conn.system_service()
    sds_svc = sys_svc.storage_domains_service()
    dcs_svc = sys_svc.data_centers_service()

    sd = client.find_resource_by_id_or_name(sds_svc, storage_domain_name_or_id, "storage_domain")
    dc = client.find_resource_by_id_or_name(dcs_svc, data_center_name_or_id, "data_center")

    dc_svc = dcs_svc.data_center_service(dc.id)
    attached_svc = dc_svc.storage_domains_service()

    # Pre-check if already attached
    for existing in attached_svc.list():
        if existing.id == sd.id:
            return StorageDomainResult(
                success=True,
                storage_domain_id=str(sd.id),
                storage_domain_name=str(sd.name),
                data_center_name=str(dc.name),
                action="attach",
                status=str(existing.status).lower()
                if getattr(existing, "status", None)
                else "active",
                message=f"Storage Domain '{sd.name}' is already attached to Data Center '{dc.name}'.",
            )

    if dry_run:
        audit_log(
            "ovirt_storage_domain_attach",
            str(sd.name),
            {
                "storage_domain_id": str(sd.id),
                "data_center_id": str(dc.id),
                "data_center_name": str(dc.name),
                "dry_run": True,
            },
            "SUCCESS",
        )
        return StorageDomainResult(
            success=True,
            storage_domain_id=str(sd.id),
            storage_domain_name=str(sd.name),
            data_center_name=str(dc.name),
            action="attach",
            status="unattached",
            dry_run=True,
            message=f"[DRY RUN] Storage Domain '{sd.name}' is eligible to attach to Data Center '{dc.name}'.",
        )

    attached_svc.add(sdk_types.StorageDomain(id=sd.id))

    audit_log(
        "ovirt_storage_domain_attach",
        str(sd.name),
        {
            "storage_domain_id": str(sd.id),
            "data_center_id": str(dc.id),
            "data_center_name": str(dc.name),
        },
        "SUCCESS",
    )

    return StorageDomainResult(
        success=True,
        storage_domain_id=str(sd.id),
        storage_domain_name=str(sd.name),
        data_center_name=str(dc.name),
        action="attach",
        message=f"Storage Domain '{sd.name}' attached successfully to Data Center '{dc.name}'.",
    )


def ovirt_storage_domain_activate(
    storage_domain_name_or_id: str,
    data_center_name_or_id: str,
    confirm: bool = False,
    dry_run: bool = False,
) -> StorageDomainResult:
    """Activate an attached Storage Domain in a Data Center.

    Args:
        storage_domain_name_or_id: Name or UUID of the storage domain.
        data_center_name_or_id: Name or UUID of the Data Center.
        confirm: Confirmation flag required in Safe Mode (MCP_SAFE_MODE=true).
        dry_run: If True, validates activation eligibility without activating.

    Returns:
        StorageDomainResult with activation status.
    """
    if not dry_run:
        require_destructive_confirmation(
            f"activate storage domain '{storage_domain_name_or_id}' in data center '{data_center_name_or_id}'",
            confirmed=confirm,
        )
    else:
        require_mutation_allowed("ovirt_storage_domain_activate")

    client = get_client()
    conn = client.get_connection()
    sys_svc = conn.system_service()
    sds_svc = sys_svc.storage_domains_service()
    dcs_svc = sys_svc.data_centers_service()

    sd = client.find_resource_by_id_or_name(sds_svc, storage_domain_name_or_id, "storage_domain")
    dc = client.find_resource_by_id_or_name(dcs_svc, data_center_name_or_id, "data_center")

    if dry_run:
        audit_log(
            "ovirt_storage_domain_activate",
            str(sd.name),
            {"storage_domain_id": str(sd.id), "data_center_id": str(dc.id), "dry_run": True},
            "SUCCESS",
        )
        return StorageDomainResult(
            success=True,
            storage_domain_id=str(sd.id),
            storage_domain_name=str(sd.name),
            data_center_name=str(dc.name),
            action="activate",
            status="active",
            dry_run=True,
            message=f"[DRY RUN] Storage Domain '{sd.name}' is eligible for activation in Data Center '{dc.name}'.",
        )

    dc_sd_svc = (
        dcs_svc.data_center_service(dc.id).storage_domains_service().storage_domain_service(sd.id)
    )
    dc_sd_svc.activate()

    audit_log(
        "ovirt_storage_domain_activate",
        str(sd.name),
        {"storage_domain_id": str(sd.id), "data_center_id": str(dc.id)},
        "SUCCESS",
    )

    return StorageDomainResult(
        success=True,
        storage_domain_id=str(sd.id),
        storage_domain_name=str(sd.name),
        data_center_name=str(dc.name),
        action="activate",
        status="active",
        message=f"Storage Domain '{sd.name}' activated successfully in Data Center '{dc.name}'.",
    )


def ovirt_storage_domain_maintenance(
    storage_domain_name_or_id: str,
    data_center_name_or_id: str,
    confirm: bool = False,
    dry_run: bool = False,
) -> StorageDomainResult:
    """Move an attached Storage Domain to maintenance mode in a Data Center (deactivate).

    Required step before detaching or removing a storage domain.

    Args:
        storage_domain_name_or_id: Name or UUID of the storage domain.
        data_center_name_or_id: Name or UUID of the Data Center.
        confirm: Confirmation flag required in Safe Mode (MCP_SAFE_MODE=true).
        dry_run: If True, validates deactivation eligibility without changing status.

    Returns:
        StorageDomainResult with maintenance status.
    """
    if not dry_run:
        require_destructive_confirmation(
            f"deactivate storage domain '{storage_domain_name_or_id}' in data center '{data_center_name_or_id}'",
            confirmed=confirm,
        )
    else:
        require_mutation_allowed("ovirt_storage_domain_maintenance")

    client = get_client()
    conn = client.get_connection()
    sys_svc = conn.system_service()
    sds_svc = sys_svc.storage_domains_service()
    dcs_svc = sys_svc.data_centers_service()

    sd = client.find_resource_by_id_or_name(sds_svc, storage_domain_name_or_id, "storage_domain")
    dc = client.find_resource_by_id_or_name(dcs_svc, data_center_name_or_id, "data_center")

    if dry_run:
        audit_log(
            "ovirt_storage_domain_maintenance",
            str(sd.name),
            {"storage_domain_id": str(sd.id), "data_center_id": str(dc.id), "dry_run": True},
            "SUCCESS",
        )
        return StorageDomainResult(
            success=True,
            storage_domain_id=str(sd.id),
            storage_domain_name=str(sd.name),
            data_center_name=str(dc.name),
            action="maintenance",
            status="maintenance",
            dry_run=True,
            message=f"[DRY RUN] Storage Domain '{sd.name}' is eligible for maintenance mode in Data Center '{dc.name}'.",
        )

    dc_sd_svc = (
        dcs_svc.data_center_service(dc.id).storage_domains_service().storage_domain_service(sd.id)
    )
    dc_sd_svc.deactivate()

    audit_log(
        "ovirt_storage_domain_maintenance",
        str(sd.name),
        {"storage_domain_id": str(sd.id), "data_center_id": str(dc.id)},
        "SUCCESS",
    )

    return StorageDomainResult(
        success=True,
        storage_domain_id=str(sd.id),
        storage_domain_name=str(sd.name),
        data_center_name=str(dc.name),
        action="maintenance",
        status="maintenance",
        message=f"Storage Domain '{sd.name}' moved to maintenance mode in Data Center '{dc.name}'.",
    )


def ovirt_storage_domain_detach(
    storage_domain_name_or_id: str,
    data_center_name_or_id: str,
    confirm: bool = False,
    dry_run: bool = False,
) -> StorageDomainResult:
    """Detach a Storage Domain from a Data Center (reversible counterpart of attach).

    The storage domain must first be in maintenance mode before it can be detached.

    Args:
        storage_domain_name_or_id: Name or UUID of the storage domain.
        data_center_name_or_id: Name or UUID of the Data Center.
        confirm: Confirmation flag required in safe-mode.
        dry_run: If True, validates preconditions without executing.

    Returns:
        StorageDomainResult with detachment status.
    """
    if not dry_run:
        require_destructive_confirmation(
            f"detach storage domain '{storage_domain_name_or_id}' from data center '{data_center_name_or_id}'",
            confirmed=confirm,
        )
    else:
        require_mutation_allowed("ovirt_storage_domain_detach")

    client = get_client()
    conn = client.get_connection()
    sys_svc = conn.system_service()
    sds_svc = sys_svc.storage_domains_service()
    dcs_svc = sys_svc.data_centers_service()

    sd = client.find_resource_by_id_or_name(sds_svc, storage_domain_name_or_id, "storage_domain")
    dc = client.find_resource_by_id_or_name(dcs_svc, data_center_name_or_id, "data_center")

    dc_sd_svc = (
        dcs_svc.data_center_service(dc.id).storage_domains_service().storage_domain_service(sd.id)
    )

    # Pre-flight check: ensure domain is in maintenance
    try:
        attached_sd = dc_sd_svc.get()
        if attached_sd and getattr(attached_sd, "status", None):
            cur_status = str(attached_sd.status).lower()
            if cur_status == "active":
                raise OvirtValidationError(
                    f"Cannot detach Storage Domain '{sd.name}' because it is currently 'active' in "
                    f"Data Center '{dc.name}'. You must first move the storage domain to maintenance "
                    "mode using ovirt_storage_domain_maintenance.",
                    details={
                        "storage_domain": str(sd.name),
                        "data_center": str(dc.name),
                        "status": cur_status,
                    },
                )
    except Exception as e:
        if isinstance(e, OvirtValidationError):
            raise
        logger.debug("Error checking attached domain status: %s", e)

    if dry_run:
        audit_log(
            "ovirt_storage_domain_detach",
            str(sd.name),
            {"storage_domain_id": str(sd.id), "data_center_id": str(dc.id), "dry_run": True},
            "SUCCESS",
        )
        return StorageDomainResult(
            success=True,
            storage_domain_id=str(sd.id),
            storage_domain_name=str(sd.name),
            data_center_name=str(dc.name),
            action="detach",
            status="unattached",
            dry_run=True,
            message=f"[DRY RUN] Storage Domain '{sd.name}' detachment from Data Center '{dc.name}' validated successfully.",
        )

    dc_sd_svc.remove()

    audit_log(
        "ovirt_storage_domain_detach",
        str(sd.name),
        {"storage_domain_id": str(sd.id), "data_center_id": str(dc.id)},
        "SUCCESS",
    )

    return StorageDomainResult(
        success=True,
        storage_domain_id=str(sd.id),
        storage_domain_name=str(sd.name),
        data_center_name=str(dc.name),
        action="detach",
        status="unattached",
        dry_run=False,
        message=f"Storage Domain '{sd.name}' detached successfully from Data Center '{dc.name}'.",
    )


def ovirt_storage_domain_delete(
    name_or_id: str,
    host_name_or_id: str | None = None,
    format: bool = False,
    confirm: bool = False,
    dry_run: bool = False,
) -> StorageDomainResult:
    """Delete or unregister a Storage Domain from oVirt / OLVM.

    Protected by safe-mode confirmation (confirm=True). If the domain is still attached
    to an active Data Center, deletion is rejected by pre-flight guard to protect data integrity.

    Args:
        name_or_id: Name or UUID of the storage domain to delete.
        host_name_or_id: Hypervisor host required by oVirt to format or wipe storage metadata.
                         If omitted, the SPM or first active host is used automatically.
        format: Whether to format the underlying storage, wiping all disk images (DESTRUCTIVE).
        confirm: Confirmation flag required in safe-mode.
        dry_run: If True, validates preconditions without executing.

    Returns:
        StorageDomainResult with deletion status.
    """
    if not dry_run:
        require_destructive_confirmation(f"delete storage domain '{name_or_id}'", confirm)
    else:
        require_mutation_allowed("ovirt_storage_domain_delete")

    client = get_client()
    conn = client.get_connection()
    sys_svc = conn.system_service()
    sds_svc = sys_svc.storage_domains_service()
    hosts_svc = sys_svc.hosts_service()

    sd = client.find_resource_by_id_or_name(sds_svc, name_or_id, "storage_domain")

    # Guard 1: Verify not attached to any Data Center
    dcs = sys_svc.data_centers_service().list()
    attached_to_dcs: list[str] = []
    for dc in dcs:
        dc_svc = sys_svc.data_centers_service().data_center_service(dc.id)
        for a in dc_svc.storage_domains_service().list():
            if a.id == sd.id:
                attached_to_dcs.append(str(dc.name))

    if attached_to_dcs:
        raise OvirtValidationError(
            f"Cannot delete Storage Domain '{sd.name}' because it is currently attached to "
            f"Data Center(s): {attached_to_dcs}. You must first move the storage domain to "
            "maintenance and detach it using ovirt_storage_domain_detach.",
            details={"storage_domain": str(sd.name), "attached_data_centers": attached_to_dcs},
        )

    # Determine execution host
    exec_host_name: str | None = None
    if host_name_or_id:
        target_h = client.find_resource_by_id_or_name(hosts_svc, host_name_or_id, "host")
        exec_host_name = str(target_h.name)
    else:
        # Find SPM or first active host
        all_hosts = hosts_svc.list()
        spm_host = next(
            (
                h
                for h in all_hosts
                if getattr(h, "spm", None) and str(h.spm.status).lower() == "spm"
            ),
            None,
        )
        if spm_host:
            exec_host_name = str(spm_host.name)
        elif all_hosts:
            exec_host_name = str(all_hosts[0].name)

    if dry_run:
        audit_log(
            "ovirt_storage_domain_delete",
            str(sd.name),
            {
                "storage_domain_id": str(sd.id),
                "format": format,
                "host": exec_host_name,
                "dry_run": True,
            },
            "SUCCESS",
        )
        return StorageDomainResult(
            success=True,
            storage_domain_id=str(sd.id),
            storage_domain_name=str(sd.name),
            action="delete",
            dry_run=True,
            message=(
                f"[DRY RUN] Storage Domain '{sd.name}' deletion validated successfully "
                f"(format={format}, target host '{exec_host_name}')."
            ),
        )

    sd_svc = sds_svc.storage_domain_service(sd.id)

    remove_kwargs: dict[str, Any] = {"format": format}
    if exec_host_name:
        remove_kwargs["host"] = exec_host_name

    sd_svc.remove(**remove_kwargs)

    audit_log(
        "ovirt_storage_domain_delete",
        str(sd.name),
        {"storage_domain_id": str(sd.id), "format": format, "host": exec_host_name},
        "SUCCESS",
    )

    return StorageDomainResult(
        success=True,
        storage_domain_id=str(sd.id),
        storage_domain_name=str(sd.name),
        action="delete",
        dry_run=False,
        message=(
            f"Storage Domain '{sd.name}' deleted successfully "
            f"(format={format}, executed via host '{exec_host_name}')."
        ),
    )


def ovirt_storage_domain_update_ovf_store(
    name_or_id: str,
    dry_run: bool = False,
    confirm: bool = False,
) -> StorageDomainResult:
    """Trigger immediate OVF store synchronization and generation on a storage domain.

    Args:
        name_or_id: Name or UUID of the storage domain.
        dry_run: If True, validates preconditions without executing.
        confirm: Confirmation flag required in safe-mode.

    Returns:
        StorageDomainResult with operation outcome.
    """
    if not dry_run:
        require_destructive_confirmation(
            f"update OVF store for storage domain '{name_or_id}'", confirmed=confirm
        )
    else:
        require_mutation_allowed("ovirt_storage_domain_update_ovf_store")

    client = get_client()
    conn = client.get_connection()
    sds_service = conn.system_service().storage_domains_service()
    sd = client.find_resource_by_id_or_name(sds_service, name_or_id, "storage domain")
    sd_id = str(sd.id)
    sd_name = str(sd.name)
    curr_status = getattr(getattr(sd, "status", None), "value", None)
    if curr_status:
        require_storage_domain_status(
            sd_name,
            curr_status,
            allowed_statuses=("active",),
            action_name="update_ovf_store",
        )

    if dry_run:
        return StorageDomainResult(
            success=True,
            action="update_ovf_store",
            storage_domain_id=sd_id,
            storage_domain_name=sd_name,
            message=f"[DRY RUN] OVF store update validated for storage domain '{sd_name}'.",
        )

    try:
        sd_service = sds_service.storage_domain_service(sd_id)
        sd_service.update_ovf_store()
        audit_log(
            "ovirt_storage_domain_update_ovf_store",
            sd_name,
            {"storage_domain_id": sd_id},
            "SUCCESS",
        )
        return StorageDomainResult(
            success=True,
            action="update_ovf_store",
            storage_domain_id=sd_id,
            storage_domain_name=sd_name,
            message=f"OVF store synchronization successfully initiated for storage domain '{sd_name}'.",
        )
    except Exception as exc:
        audit_log(
            "ovirt_storage_domain_update_ovf_store",
            sd_name,
            {"storage_domain_id": sd_id, "error": str(exc)},
            "FAILED",
        )
        raise OvirtMCPError(
            f"Failed to update OVF store for storage domain '{sd_name}': {exc}"
        ) from exc


def refresh_luns_storage_domain_tool(
    name_or_id: str,
    logical_units: list[str] | None = None,
    dry_run: bool = False,
    confirm: bool = False,
) -> StorageDomainResult:
    """Rescan and refresh SAN/iSCSI LUN sizes and visibility on a block storage domain.

    Args:
        name_or_id: Name or UUID of the storage domain.
        logical_units: Optional list of specific LUN IDs to refresh. If None, refreshes all LUNs.
        dry_run: If True, validates preconditions without executing.
        confirm: Confirmation flag for mutation in Safe Mode.

    Returns:
        StorageDomainResult with operation outcome.
    """
    if not dry_run:
        require_destructive_confirmation(
            f"refresh LUNs on storage domain '{name_or_id}'", confirmed=confirm
        )
    else:
        require_mutation_allowed("refresh_luns_storage_domain")

    client = get_client()
    conn = client.get_connection()
    sds_service = conn.system_service().storage_domains_service()
    sd = client.find_resource_by_id_or_name(sds_service, name_or_id, "storage domain")
    sd_id = str(sd.id)
    sd_name = str(sd.name)
    curr_status = getattr(getattr(sd, "status", None), "value", None)
    if curr_status:
        require_storage_domain_status(
            sd_name,
            curr_status,
            allowed_statuses=("active",),
            action_name="refresh_luns_storage_domain",
        )

    if dry_run:
        return StorageDomainResult(
            success=True,
            action="refresh_luns",
            storage_domain_id=sd_id,
            storage_domain_name=sd_name,
            dry_run=True,
            message=f"[DRY RUN] Refresh LUNs validated for storage domain '{sd_name}'.",
        )

    try:
        sd_service = sds_service.storage_domain_service(sd_id)
        if logical_units:
            luns_payload = [sdk_types.LogicalUnit(id=lun_id) for lun_id in logical_units]
            sd_service.refresh_luns(logical_units=luns_payload)
        else:
            sd_service.refresh_luns()
        audit_log(
            "ovirt_storage_domain_refresh_luns",
            sd_name,
            {"storage_domain_id": sd_id, "logical_units": logical_units},
            "SUCCESS",
        )
        return StorageDomainResult(
            success=True,
            action="refresh_luns",
            storage_domain_id=sd_id,
            storage_domain_name=sd_name,
            dry_run=False,
            message=f"LUN refresh signal successfully sent for storage domain '{sd_name}'.",
        )
    except Exception as exc:
        audit_log(
            "ovirt_storage_domain_refresh_luns",
            sd_name,
            {"storage_domain_id": sd_id, "error": str(exc)},
            "FAILED",
        )
        raise OvirtMCPError(
            f"Failed to refresh LUNs for storage domain '{sd_name}': {exc}"
        ) from exc


def reduce_luns_storage_domain_tool(
    name_or_id: str,
    logical_units: list[str],
    dry_run: bool = False,
    confirm: bool = False,
) -> StorageDomainResult:
    """Release and reduce unused SAN/iSCSI LUN physical volumes from a block storage domain.

    Args:
        name_or_id: Name or UUID of the storage domain.
        logical_units: List of LUN IDs to release/reduce from the domain.
        dry_run: If True, validates preconditions without executing.
        confirm: Confirmation flag for mutation in Safe Mode.

    Returns:
        StorageDomainResult with operation outcome.
    """
    if not dry_run:
        require_destructive_confirmation(
            f"reduce LUNs {logical_units} from storage domain '{name_or_id}'", confirmed=confirm
        )
    else:
        require_mutation_allowed("reduce_luns_storage_domain")

    if not logical_units:
        raise OvirtValidationError("At least one LUN ID must be specified to reduce.")

    client = get_client()
    conn = client.get_connection()
    sds_service = conn.system_service().storage_domains_service()
    sd = client.find_resource_by_id_or_name(sds_service, name_or_id, "storage domain")
    sd_id = str(sd.id)
    sd_name = str(sd.name)
    curr_status = getattr(getattr(sd, "status", None), "value", None)
    if curr_status:
        require_storage_domain_status(
            sd_name,
            curr_status,
            allowed_statuses=("active",),
            action_name="reduce_luns_storage_domain",
        )

    if dry_run:
        return StorageDomainResult(
            success=True,
            action="reduce_luns",
            storage_domain_id=sd_id,
            storage_domain_name=sd_name,
            dry_run=True,
            message=f"[DRY RUN] Reduce LUNs {logical_units} validated for storage domain '{sd_name}'.",
        )

    try:
        sd_service = sds_service.storage_domain_service(sd_id)
        luns_payload = [sdk_types.LogicalUnit(id=lun_id) for lun_id in logical_units]
        sd_service.reduce_luns(logical_units=luns_payload)
        audit_log(
            "ovirt_storage_domain_reduce_luns",
            sd_name,
            {"storage_domain_id": sd_id, "logical_units": logical_units},
            "SUCCESS",
        )
        return StorageDomainResult(
            success=True,
            action="reduce_luns",
            storage_domain_id=sd_id,
            storage_domain_name=sd_name,
            dry_run=False,
            message=f"LUN reduction successfully initiated on storage domain '{sd_name}' for LUNs: {logical_units}.",
        )
    except Exception as exc:
        audit_log(
            "ovirt_storage_domain_reduce_luns",
            sd_name,
            {"storage_domain_id": sd_id, "error": str(exc)},
            "FAILED",
        )
        raise OvirtMCPError(f"Failed to reduce LUNs on storage domain '{sd_name}': {exc}") from exc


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
    """Update Storage Domain attributes (name, description, comment, or warning/critical space thresholds).

    Args:
        name_or_id: Name or UUID of the Storage Domain to update.
        name: Optional updated name for the Storage Domain.
        description: Optional updated description.
        comment: Optional updated comment.
        warning_low_space_indicator: Low space warning threshold in percent (0-100).
        critical_space_action_blocker: Critical space blocking threshold in GB.
        dry_run: If True, validates update parameters without applying changes.
        confirm: Confirmation flag required in safe-mode.

    Returns:
        Updated StorageDomainDetail representation.
    """
    if not dry_run:
        require_destructive_confirmation(f"update storage domain '{name_or_id}'", confirmed=confirm)
    else:
        require_mutation_allowed("update_storage_domain")

    client = get_client()
    conn = client.get_connection()
    sds_service = conn.system_service().storage_domains_service()

    sd = client.find_resource_by_id_or_name(sds_service, name_or_id, "storage domain")
    sd_id = str(sd.id)
    sd_name = str(getattr(sd, "name", sd_id))

    sd_kwargs: dict[str, Any] = {}
    if name is not None:
        sd_kwargs["name"] = name
    if description is not None:
        sd_kwargs["description"] = description
    if comment is not None:
        sd_kwargs["comment"] = comment
    if warning_low_space_indicator is not None:
        if warning_low_space_indicator < 0 or warning_low_space_indicator > 100:
            raise OvirtValidationError(
                "warning_low_space_indicator must be between 0 and 100 percent."
            )
        sd_kwargs["warning_low_space_indicator"] = warning_low_space_indicator
    if critical_space_action_blocker is not None:
        if critical_space_action_blocker < 0:
            raise OvirtValidationError("critical_space_action_blocker must be non-negative.")
        sd_kwargs["critical_space_action_blocker"] = critical_space_action_blocker

    if not sd_kwargs:
        raise OvirtValidationError("No attributes provided to update for storage domain.")

    if dry_run:
        audit_log(
            "ovirt_storage_domain_update",
            sd_name,
            {"storage_domain_id": sd_id, "updates": list(sd_kwargs.keys()), "dry_run": True},
            "SUCCESS",
        )
        return ovirt_storage_domain_get(sd_id)

    sd_service = sds_service.storage_domain_service(sd_id)
    try:
        sd_service.update(sdk_types.StorageDomain(**sd_kwargs))
    except Exception as exc:
        audit_log(
            "ovirt_storage_domain_update",
            sd_name,
            {"storage_domain_id": sd_id, "error": str(exc)},
            "FAILED",
        )
        raise OvirtMCPError(f"Failed to update storage domain '{sd_name}': {exc}") from exc

    audit_log(
        "ovirt_storage_domain_update",
        sd_name,
        {"storage_domain_id": sd_id, "updates": list(sd_kwargs.keys())},
        "SUCCESS",
    )
    return ovirt_storage_domain_get(sd_id)


update_storage_domain_tool = ovirt_storage_domain_update


def list_unregistered_vms_tool(storage_domain: str) -> list[VmSummary]:
    """List unregistered virtual machines found on a Storage Domain (disaster recovery / import).

    Args:
        storage_domain: Storage Domain name or UUID.

    Returns:
        List of VmSummary objects found on the storage domain but not yet registered in oVirt engine.
    """
    client = get_client()
    conn = client.get_connection()
    sds_service = conn.system_service().storage_domains_service()
    sd = client.find_resource_by_id_or_name(sds_service, storage_domain, "storage_domain")
    sd_id = str(sd.id)

    sd_service = sds_service.storage_domain_service(sd_id)
    vms_service = sd_service.vms_service()
    unregistered_vms = vms_service.list()

    results: list[VmSummary] = []
    for vm in unregistered_vms:
        if _is_mock_object(vm):
            continue
        results.append(extract_vm_summary(vm))
    return results


def register_unregistered_vm_tool(
    storage_domain: str,
    vm_id: str,
    cluster: str,
    new_name: str | None = None,
    allow_partial_import: bool = False,
    reassign_bad_macs: bool = True,
    dry_run: bool = False,
    confirm: bool = False,
) -> VmCreateResult:
    """Register an unregistered virtual machine from a Storage Domain into a cluster.

    Args:
        storage_domain: Storage Domain name or UUID where the VM resides.
        vm_id: UUID of the unregistered virtual machine.
        cluster: Target cluster name or UUID to assign the VM to.
        new_name: Optional new display name for the registered VM.
        allow_partial_import: If True, allows registering VM even if some disks are missing.
        reassign_bad_macs: If True, reassigns conflicting MAC addresses automatically.
        dry_run: If True, validates registration parameters without importing.
        confirm: Confirmation flag required in safe-mode.

    Returns:
        VmCreateResult with registration outcome.
    """
    if not dry_run:
        require_destructive_confirmation(
            f"register unregistered VM '{vm_id}' from storage domain '{storage_domain}' into cluster '{cluster}'",
            confirmed=confirm,
        )
    else:
        require_mutation_allowed("register_unregistered_vm")

    client = get_client()
    conn = client.get_connection()
    system_service = conn.system_service()

    sds_service = system_service.storage_domains_service()
    sd = client.find_resource_by_id_or_name(sds_service, storage_domain, "storage_domain")
    sd_id = str(sd.id)
    sd_name = str(getattr(sd, "name", sd_id))

    clusters_service = system_service.clusters_service()
    cluster_obj = client.find_resource_by_id_or_name(clusters_service, cluster, "cluster")
    cluster_id = str(cluster_obj.id)
    cluster_name = str(getattr(cluster_obj, "name", cluster_id))

    if dry_run:
        audit_log(
            "ovirt_storage_domain_register_vm",
            vm_id,
            {
                "storage_domain": sd_name,
                "cluster": cluster_name,
                "new_name": new_name,
                "dry_run": True,
            },
            "SUCCESS",
        )
        return VmCreateResult(
            success=True,
            vm_id=vm_id,
            vm_name=new_name or vm_id,
            cluster_name=cluster_name,
            template_name="Blank",
            status="down",
            memory_mb=0,
            cpu_cores=0,
            message=f"[DRY RUN] Unregistered VM '{vm_id}' from '{sd_name}' would be registered into cluster '{cluster_name}'.",
        )

    sd_service = sds_service.storage_domain_service(sd_id)
    vm_service = sd_service.vms_service().vm_service(vm_id)

    reg_kwargs: dict[str, Any] = {
        "cluster": sdk_types.Cluster(id=cluster_id),
        "allow_partial_import": allow_partial_import,
        "reassign_bad_macs": reassign_bad_macs,
    }
    if new_name is not None:
        reg_kwargs["vm"] = sdk_types.Vm(name=new_name)

    try:
        registered_vm = vm_service.register(**reg_kwargs)
    except Exception as exc:
        audit_log(
            "ovirt_storage_domain_register_vm",
            vm_id,
            {"storage_domain": sd_name, "cluster": cluster_name, "error": str(exc)},
            "FAILED",
        )
        raise OvirtMCPError(
            f"Failed to register VM '{vm_id}' from storage domain '{sd_name}': {exc}"
        ) from exc

    final_name = str(new_name or getattr(registered_vm, "name", None) or vm_id)
    audit_log(
        "ovirt_storage_domain_register_vm",
        final_name,
        {"vm_id": vm_id, "storage_domain": sd_name, "cluster": cluster_name},
        "SUCCESS",
    )
    return VmCreateResult(
        success=True,
        vm_id=vm_id,
        vm_name=final_name,
        cluster_name=cluster_name,
        template_name="Blank",
        status="down",
        memory_mb=0,
        cpu_cores=0,
        message=f"Virtual machine '{final_name}' successfully registered into cluster '{cluster_name}' from storage domain '{sd_name}'.",
    )
