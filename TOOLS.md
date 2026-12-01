# oVirt / OLVM MCP Server - Complete Tool Reference Catalog

> **Architecture Note:** This document provides the complete, authoritative parameter reference, input/output schemas, safety rules, and example responses for all **197 tools** provided by `ovirt-mcp`. For server installation, architecture, authentication, and client configuration, refer back to [README.md](README.md).
>
> **Universal Mutation Safety & Dry-Run Standard (Tier 3):** Every one of the **132 state-mutating tools** universally exposes `confirm: bool = False` (required when `MCP_SAFE_MODE=true`) and `dry_run: bool = False` (to simulate pre-flight validation with zero state changes). The **65 read-only query tools** are exempt.
>
> **Lifecycle Safety & Pre-flight Guards (Tier 4):** All 197 tools enforce centralized **Pre-flight Status Guards** that validate target entity states and strictly prevent invalid mutations during transitional states (`saving_state`, `image_locked`, `reboot`, etc.). For comprehensive state machine documentation, visual Mermaid diagrams, and remediation guides, see [docs/STATUS_GUARDS.md](docs/STATUS_GUARDS.md).

## Table of Contents

1. [Testing & Connectivity](#1-ovirt_test_connection) (`ovirt_test_connection`)
2. [Virtual Machines & Compute](#2-ovirt_vm_list) (`ovirt_vm_*`)
3. [Virtual Disks & ISO Images](#24-ovirt_storage_iso_list) (`ovirt_disk_*`, `ovirt_storage_iso_*`)
4. [Hypervisors & Hosts](#41-ovirt_host_list) (`ovirt_host_*`)
5. [Affinity & Placement Policies](#54-ovirt_affinity_label_list) (`ovirt_affinity_*`, `ovirt_cluster_affinity_*`, `ovirt_host_label_*`, `ovirt_vm_label_*`)
6. [Host Networking & SAN Storage](#68-ovirt_host_network_attachment_list) (`ovirt_host_network_*`, `ovirt_host_iscsi_*`, `ovirt_host_bond_*`)
7. [Storage Domains](#72-ovirt_storage_domain_list) (`ovirt_storage_domain_*`)
8. [Templates & Virtual Appliances](#80-ovirt_template_list) (`ovirt_template_*`, `ovirt_vm_export`, `ovirt_vm_import`, `ovirt_disk_export`)
9. [Clusters & Data Centers](#87-ovirt_cluster_list) (`ovirt_cluster_*`, `ovirt_datacenter_*`)
10. [Resource Quotas](#91-ovirt_quota_list) (`ovirt_quota_*`)
11. [Logical Networks & vNIC Profiles](#95-ovirt_network_list) (`ovirt_network_*`, `ovirt_network_profile_*`)
12. [Resource Tags](#99-ovirt_tag_list) (`ovirt_tag_*`, `ovirt_vm_tag_*`, `ovirt_host_tag_*`, `ovirt_user_tag_*`)
13. [Audit Logging & System Events](#111-ovirt_system_events) (`ovirt_system_events`, `ovirt_vm_events`, `ovirt_host_events`)
14. [Identity, Roles & Permissions](#112-ovirt_user_list) (`ovirt_user_*`, `ovirt_role_*`, `ovirt_permission_*`)
15. [Virtual Machine Pools](#122-ovirt_vm_pool_list) (`ovirt_vm_pool_*`)
16. [Backup & Incremental CBT Checkpoints](#128-ovirt_vm_checkpoint_list) (`ovirt_vm_checkpoint_*`, `ovirt_vm_backup_*`)
17. [Asynchronous Jobs & Progress Monitoring](#135-ovirt_job_list) (`ovirt_job_list`, `ovirt_job_get`)
18. [Operational Parity, Host Deployment & Maintenance Tools](#138-ovirt_host_reinstall) (`ovirt_host_reinstall`, `ovirt_vm_cancel_migration`, `ovirt_vm_suspend`, `ovirt_vm_reset`, `ovirt_host_refresh`, `ovirt_host_force_select_spm`, `ovirt_storage_domain_update_ovf_store`, `ovirt_vm_freeze_filesystems`, `ovirt_vm_thaw_filesystems`, `ovirt_vm_auto_pin`, `ovirt_host_enroll_certificate`, `ovirt_host_sync_all_networks`, `ovirt_host_commit_net_config`, `ovirt_storage_domain_refresh_luns`, `ovirt_storage_domain_reduce_luns`, `ovirt_disk_reduce`, `ovirt_cluster_sync_all_networks`, `ovirt_cluster_reset_emulated_machine`, `ovirt_datacenter_clean_finished_tasks`, `ovirt_template_export`, `ovirt_host_delete`, `ovirt_host_create`, `ovirt_disk_get`, `ovirt_disk_delete`, `ovirt_vm_clone`, `ovirt_cluster_create`, `ovirt_cluster_delete`, `ovirt_datacenter_create`, `ovirt_datacenter_delete`, `ovirt_host_update`, `ovirt_network_update`, `ovirt_template_update`, `ovirt_storage_domain_update`)

---

### 1. `ovirt_test_connection`

Validates connectivity to the oVirt / OLVM engine, verifies API credentials, and reports platform version metadata.

- **Inputs:** None
- **Outputs (`SystemStatus`):**
  - `status`: Connection state (`connected`).
  - `product_name`: e.g. `"Oracle Linux Virtualization Manager"` or `"oVirt Engine"`.
  - `version`: Engine version string (e.g. `"4.5.5-1.66.el8"`).
  - `url`: Connected endpoint URL.
  - `username`: Connected user identity.

**Example Output:**
```json
{
  "status": "connected",
  "product_name": "Oracle Linux Virtualization Manager",
  "version": "4.5.5-1.66.el8",
  "url": "https://olvm-engine.example.com/ovirt-engine/api",
  "username": "admin@internal"
}
```

---

### 2. `ovirt_vm_list`

Lists virtual machines with fast status, cluster, host, vCPU, RAM, and reported network addresses.

- **Inputs:**
  - `search` *(string, optional)*: oVirt engine search filter (e.g., `"status=up"`, `"name=prod*"`, `"cluster=DefaultCluster"`).
- **Outputs:** `list[VmSummary]`
  - `id`: Unique UUID of the VM.
  - `name`: VM display name.
  - `status`: Execution state (`up`, `down`, `powering_up`, `paused`, etc.).
  - `cluster_name`: Host cluster name.
  - `host_name`: Current running hypervisor host name (or `None` if stopped).
  - `memory_mb`: Allocated RAM in megabytes.
  - `cpu_cores`: Total vCPU count.
  - `ip_addresses`: List of IPv4 and IPv6 addresses reported by the guest agent.
  - `fqdn`: Fully qualified domain name reported by guest agent.
  - `ha_enabled`: High-availability status boolean.

**Example Output:**
```json
[
  {
    "id": "571ae214-9b52-431e-bbc8-a09b601c1cd3",
    "name": "testvm001",
    "status": "down",
    "cluster_name": "DefaultCluster",
    "host_name": null,
    "memory_mb": 18432,
    "cpu_cores": 8,
    "ip_addresses": [],
    "fqdn": null,
    "ha_enabled": false
  }
]
```

---

### 3. `ovirt_vm_get`

Deep inspection of a single virtual machine by name or UUID. Supports both Compact and Detailed modes.

- **Inputs:**
  - `name_or_id` *(string, required)*: VM display name or UUID.
  - `compact` *(bool, optional)*: When `true`, returns `VmCompactDetail` (~90 tokens); when `false`, returns comprehensive `VmDetail` (~650 tokens). If omitted, uses the server's `MCP_COMPACT_MODE` setting.

#### Compact Mode Output (`VmCompactDetail`):
```json
{
  "id": "571ae214-9b52-431e-bbc8-a09b601c1cd3",
  "name": "testvm001",
  "status": "up",
  "cluster_name": "DefaultCluster",
  "host_name": "node01.example.com",
  "memory_mb": 18432,
  "cpu_cores": 8,
  "ip_addresses": ["10.0.0.150"],
  "fqdn": "testvm001.example.com",
  "os_type": "rhel_8x64",
  "ha_enabled": false,
  "disks_summary": [
    "OracleEL8.10-data-disk (100.0 GB)",
    "OracleEL8.10-os-disk (40.0 GB)"
  ],
  "nics_count": 1,
  "snapshots_count": 1,
  "description": "Disaster Recovery Node"
}
```

#### Detailed Mode Output (`VmDetail`):
Provides full enterprise virtualization parameters and real-time telemetry:
- `cpu`: Sockets, cores per socket, threads per core, CPU pinning policy, auto pinning policy, CPU shares.
- `memory`: Allocated RAM, guaranteed RAM, maximum balloon ceiling, ballooning state.
- `io_scsi`: Dedicated I/O threads, VirtIO-SCSI controller state, multi-queue configuration.
- `affinity_and_placement`: Placement policy (`migratable`, `pinned`), assigned affinity groups, affinity labels, tags.
- `hardware`: BIOS type (`i440fx_sea_bios`, `q35_secure_boot`), machine type, display (`vnc`, `spice`), TPM device state, delete protection status.
- `disks` (`list[VmDiskInfo]`): List of disks with thin-provisioning metadata, format (`cow`, `raw`), bootable flag, hosting storage domain, and **real-time per-disk I/O telemetry**:
  - `read_bytes_per_sec`: Current read throughput in bytes/s.
  - `write_bytes_per_sec`: Current write throughput in bytes/s.
  - `read_iops`: Current read I/O operations per second.
  - `write_iops`: Current write I/O operations per second.
  - `read_latency_seconds`: Read latency in seconds (if reported by hypervisor).
  - `write_latency_seconds`: Write latency in seconds (if reported by hypervisor).
- `nics` (`list[VmNicInfo]`): List of virtual network interfaces with interface type, MAC address, network profile, link state, plugged state, and **real-time traffic & error telemetry**:
  - `rx_bytes_per_sec`: Inbound throughput in bytes/s.
  - `tx_bytes_per_sec`: Outbound throughput in bytes/s.
  - `rx_errors_total`: Lifetime inbound packet error count.
  - `tx_errors_total`: Lifetime outbound packet error count.
- `telemetry` (`VmRuntimeTelemetry`): Real-time guest CPU and memory utilization:
  - `cpu_user_percent`: Guest user-space CPU utilization percentage.
  - `cpu_sys_percent`: Guest kernel/system CPU utilization percentage.
  - `memory_installed_bytes`: Total physical RAM provisioned to the guest.
  - `memory_used_bytes`: Current memory consumed by guest OS processes.
  - `memory_usage_percent`: Percentage of memory consumed.
- `snapshots_count`: Number of active snapshots.
- `lifecycle`: Creation timestamp, last start/stop timestamp, stop reason, migration downtime.

---


### 4. `ovirt_vm_events`

Retrieves and filters recent audit log events for a specific virtual machine.

- **Inputs:**
  - `name_or_id` *(string, required)*: VM display name or UUID.
  - `max_events` *(int, optional, default: 20)*: Maximum number of events to return.
  - `min_severity` *(string, optional, default: "normal")*: Minimum severity filter (`"normal"`, `"warning"`, `"error"`, `"alert"`).
- **Outputs:** `list[VmEvent]`
  - `id`: Event entry ID.
  - `code`: Engine event numerical code.
  - `description`: Event message text (includes initiating user, host, and error messages).
  - `severity`: `"normal"`, `"warning"`, `"error"`, or `"alert"`.
  - `time`: Timestamp with timezone.

**Example Output:**
```json
[
  {
    "id": "184912",
    "code": 61,
    "description": "VM testvm001 is down. Exit message: Admin shut down from the engine",
    "severity": "normal",
    "time": "2026-08-31 23:55:36.883000+02:00"
  },
  {
    "id": "184910",
    "code": 73,
    "description": "VM shutdown initiated by admin@internal on VM testvm001 (Host: olvmhost003.example.com).",
    "severity": "normal",
    "time": "2026-08-31 23:53:31.289000+02:00"
  }
]
```

---

### 5. `ovirt_vm_start`

Powers on a virtual machine by display name or UUID. Idempotent: if the VM is already `up`, it reports success immediately without redundant hypervisor calls.

- **Inputs:**
  - `name_or_id` *(string, required)*: VM display name or UUID.
  - `pause` *(bool, optional, default: false)*: If `true`, boots the VM into paused state.
  - `wait` *(bool, optional, default: false)*: If `true`, waits synchronously until the VM reaches the `up` state before returning.
  - `timeout_seconds` *(int, optional, default: 60)*: Maximum time to wait if `wait=true`.
- **Outputs (`VmLifecycleResult`):**
  - `success`: Boolean indicating if operation succeeded or was accepted.
  - `action`: `"start"`.
  - `vm_id`: VM UUID.
  - `vm_name`: VM display name.
  - `previous_status`: Status prior to invocation (e.g. `"down"`).
  - `current_status`: Status after invocation (e.g. `"powering_up"` or `"up"`).
  - `message`: Human-readable summary.

**Example Output:**
```json
{
  "success": true,
  "action": "start",
  "vm_id": "2a6c96b7-4da0-422f-8e7c-aa1fd5448144",
  "vm_name": "testvm002",
  "previous_status": "down",
  "current_status": "powering_up",
  "message": "VM 'testvm002' start initiated successfully (status: powering_up)."
}
```

---

### 6. `ovirt_vm_stop`

Stops or shuts down a virtual machine. Supports both clean guest-initiated shutdown and hard power-off. **Safe-Mode protected**: In Safe Mode (`MCP_SAFE_MODE=true`), requires explicit `confirm=True`. Idempotent: if already `down`, reports success immediately.

> [!IMPORTANT]
> **Boot Readiness Guard:** Graceful shutdown (`graceful=True`) cannot execute if the virtual machine is currently booting (`powering_up`, `wait_for_launch`, or `reboot_in_progress`). At this boot stage, the guest operating system kernel and guest agent (`qemu-guest-agent` / vtools) have not finished initializing, making ACPI/vtools signals ineffective. `ovirt_vm_stop` validates boot readiness and will raise an error instructing the caller to wait until the VM is `up`, or specify `graceful=False` for an immediate hard power-off.

- **Inputs:**
  - `name_or_id` *(string, required)*: VM display name or UUID.
  - `graceful` *(bool, optional, default: true)*:
    - **`true` (Default):** Initiates a clean, orderly shutdown of the operating system inside the guest through the **oVirt / QEMU Guest Agent (vtools)** and ACPI. Services terminate properly and filesystem caches flush to disk.
    - **`false`:** Executes an immediate hard power-off (pulling the virtual plug / force kill). Use only when the guest OS is hung or unresponsive.
  - `force` *(bool, optional, default: false)*: If `true`, forces stop even if a backup is active.
  - `confirm` *(bool, optional, default: false)*: Explicit confirmation required when `MCP_SAFE_MODE=true`.
  - `wait` *(bool, optional, default: false)*: If `true`, blocks synchronously until the VM reaches `down` state.
  - `timeout_seconds` *(int, optional, default: 60)*: Maximum wait duration.
- **Outputs (`VmLifecycleResult`):**
  - `success`: Boolean indicating if shutdown/stop succeeded.
  - `action`: `"shutdown"` or `"stop"`.
  - `vm_id`: VM UUID.
  - `vm_name`: VM display name.
  - `previous_status`: Status prior to stop.
  - `current_status`: Status after initiation (`"powering_down"` or `"down"`).
  - `graceful`: `true` if initiated via guest agent (vtools) / ACPI; `false` if hard power-off.
  - `message`: Human-readable summary.

**Example Output (Graceful Stop via vtools):**
```json
{
  "success": true,
  "action": "shutdown",
  "vm_id": "2a6c96b7-4da0-422f-8e7c-aa1fd5448144",
  "vm_name": "testvm002",
  "previous_status": "up",
  "current_status": "powering_down",
  "graceful": true,
  "message": "VM 'testvm002' graceful shutdown initiated via guest agent (vtools) / ACPI (status: powering_down)."
}
```

---

### 7. `ovirt_vm_shutdown`

Dedicated tool for initiating a clean, graceful shutdown of the operating system inside the guest VM via **guest tools (vtools / QEMU guest agent)** and ACPI. This is an alias for `ovirt_vm_stop(graceful=True)`.

- **Inputs:**
  - `name_or_id` *(string, required)*: VM display name or UUID.
  - `force` *(bool, optional, default: false)*: Force shutdown even if backup is active.
  - `confirm` *(bool, optional, default: false)*: Explicit confirmation required when `MCP_SAFE_MODE=true`.
  - `wait` *(bool, optional, default: false)*: Blocks synchronously until `down` state.
  - `timeout_seconds` *(int, optional, default: 60)*: Maximum wait duration.

---

### 8. `ovirt_vm_reboot`

Reboots a running virtual machine. **Safe-Mode protected**: requires explicit `confirm=True`. Rejects reboots if the VM is currently down with a helpful recommendation to use `ovirt_vm_start`.

- **Inputs:**
  - `name_or_id` *(string, required)*: VM display name or UUID.
  - `force` *(bool, optional, default: false)*: Force reboot even if a backup is active.
  - `confirm` *(bool, optional, default: false)*: Explicit confirmation required when `MCP_SAFE_MODE=true`.
  - `wait` *(bool, optional, default: false)*: If `true`, blocks until VM completes restart cycle and returns to `up` state.
  - `timeout_seconds` *(int, optional, default: 60)*: Maximum wait duration.
- **Outputs (`VmLifecycleResult`):**
  - `success`: Boolean indicating if reboot was initiated.
  - `action`: `"reboot"`.
  - `vm_id`: VM UUID.
  - `vm_name`: VM display name.
  - `previous_status`: Status prior to reboot.
  - `current_status`: `"rebooting"` or `"up"`.
  - `message`: Human-readable summary.

---

### 9. `ovirt_vm_create`

Provisions a new virtual machine in oVirt / OLVM. Supports creation from the standard `Blank` template or existing OS templates, along with CPU, RAM, primary disk provisioning, and vNIC profiles.

- **Inputs:**
  - `name` *(string, required)*: Unique name for the virtual machine.
  - `cluster` *(string, required)*: Cluster name or UUID.
  - `template` *(string, optional, default: "Blank")*: Base template name or UUID.
  - `memory_mb` *(int, optional, default: 2048)*: RAM allocation in megabytes.
  - `cpu_cores` *(int, optional, default: 1)*: vCPU cores per socket.
  - `cpu_sockets` *(int, optional, default: 1)*: CPU sockets count.
  - `description` *(string, optional)*: Comment or metadata for the VM.
  - `os_type` *(string, optional)*: Operating system identifier (e.g. `rhel_8x64`, `other_linux`).
  - `disk_size_gb` *(int, optional)*: Size in GB for initial primary disk.
  - `storage_domain` *(string, optional)*: Target storage domain for disk.
  - `network_profile` *(string, optional)*: Name or UUID of vNIC profile (e.g. `ovirtmgmt`).
  - `wait` *(bool, optional, default: false)*: When `true`, blocks until VM reaches unlocked `down` status.
  - `timeout_seconds` *(int, optional, default: 120)*: Maximum wait duration.
- **Outputs (`VmCreateResult`):**
  - `success`: Boolean indicating if VM was created.
  - `vm_id`: UUID of the newly provisioned VM.
  - `vm_name`: Name of the VM.
  - `cluster_name`: Target cluster name.
  - `template_name`: Base template name.
  - `status`: Power/provisioning status (e.g. `"down"` or `"image_locked"`).
  - `memory_mb`: Allocated RAM.
  - `cpu_cores`: Total vCPUs.
  - `message`: Summary of created virtual machine.

**Example Output:**
```json
{
  "success": true,
  "vm_id": "5365d7a8-ff64-4dc7-b2c9-d97633b55565",
  "vm_name": "testvm001",
  "cluster_name": "DefaultCluster",
  "template_name": "Blank",
  "status": "down",
  "memory_mb": 1024,
  "cpu_cores": 1,
  "message": "Virtual machine 'testvm001' created successfully in cluster 'DefaultCluster' from template 'Blank'."
}
```

---

### 10. `ovirt_vm_delete`

Permanently deletes a virtual machine from the oVirt / OLVM engine. **Safe-Mode protected**: In Safe Mode (`MCP_SAFE_MODE=true`), requires explicit `confirm=True`. Prevents accidental deletion of running VMs unless `force=True` is explicitly specified.

- **Inputs:**
  - `name_or_id` *(string, required)*: VM display name or UUID.
  - `detach_only` *(bool, optional, default: false)*: When `true`, virtual disks are preserved in storage domains and only detached from the VM. When `false`, disks are permanently erased.
  - `force` *(bool, optional, default: false)*: When `true`, force-powers off a running VM before deletion and ignores disk locks.
  - `confirm` *(bool, optional, default: false)*: Explicit confirmation required when `MCP_SAFE_MODE=true`.
  - `wait` *(bool, optional, default: false)*: When `true`, blocks until the VM is confirmed removed from hypervisor inventory.
  - `timeout_seconds` *(int, optional, default: 60)*: Maximum wait duration.
- **Outputs (`VmDeleteResult`):**
  - `success`: Boolean indicating if deletion was successful.
  - `vm_id`: UUID of deleted virtual machine.
  - `vm_name`: Name of deleted virtual machine.
  - `disks_detached_only`: Whether disks were preserved.
  - `message`: Outcome description.

**Example Output:**
```json
{
  "success": true,
  "vm_id": "5365d7a8-ff64-4dc7-b2c9-d97633b55565",
  "vm_name": "testvm001",
  "disks_detached_only": false,
  "message": "Virtual machine 'testvm001' deleted successfully. Attached disks were deleted."
}
```

---

### 11. `ovirt_vm_migrate`

Live-migrates an actively running virtual machine to another hypervisor host with zero downtime.

- **Inputs:**
  - `name_or_id` *(string, required)*: VM display name or UUID.
  - `target_host` *(string, optional)*: Destination hypervisor host name or UUID. If omitted, the engine automatically selects the optimal host based on cluster load-balancing policies.
  - `force` *(bool, optional, default: false)*: Force migration even if the VM is marked as non-migratable.
  - `wait` *(bool, optional, default: false)*: When `true`, blocks until migration completes and the VM is confirmed running on the destination host.
  - `timeout_seconds` *(int, optional, default: 120)*: Maximum wait duration.
- **Outputs (`VmMigrateResult`):**
  - `success`: Boolean indicating if migration succeeded.
  - `vm_id`: VM UUID.
  - `vm_name`: VM display name.
  - `source_host`: Source host before migration.
  - `target_host`: Target host after migration.
  - `status`: VM status after action (`"up"` or `"migrating"`).
  - `message`: Outcome description.

---

### 12. `ovirt_vm_pin`

Pins a virtual machine to run exclusively on a specific hypervisor host. Disables automatic cluster live migration and locks placement to the designated host.

- **Inputs:**
  - `name_or_id` *(string, required)*: VM display name or UUID.
  - `host` *(string, required)*: Target physical host name or UUID.
- **Outputs (`VmPinResult`):**
  - `success`: Boolean indicating success.
  - `vm_id`: VM UUID.
  - `vm_name`: VM display name.
  - `affinity`: `"pinned"`.
  - `pinned_hosts`: List of pinned host names.
  - `message`: Outcome description.

---

### 13. `ovirt_vm_unpin`

Unpins a previously pinned virtual machine, restoring normal dynamic live migration and cluster load-balancing across all hosts. Reversible counterpart to `ovirt_vm_pin`.

- **Inputs:**
  - `name_or_id` *(string, required)*: VM display name or UUID.
- **Outputs (`VmPinResult`):**
  - `success`: Boolean indicating success.
  - `vm_id`: VM UUID.
  - `vm_name`: VM display name.
  - `affinity`: `"migratable"`.
  - `pinned_hosts`: Empty list `[]`.
  - `message`: Outcome description.

---

### 14. `ovirt_vm_snapshot_list`

Lists all point-in-time snapshots of a virtual machine, including snapshot UUID, description, status (`ok`, `locked`, `in_preview`), snapshot type (`regular`, `active`), creation timestamp, and RAM persist state.

- **Inputs:**
  - `name_or_id` *(string, required)*: VM display name or UUID.
- **Outputs:** `list[VmSnapshotInfo]`
  - `id`: UUID of the snapshot.
  - `description`: Snapshot description or label.
  - `snapshot_status`: Snapshot state (`ok`, `locked`, etc.).
  - `snapshot_type`: `regular` (restore point) or `active` (live state container).
  - `date`: ISO timestamp of creation.
  - `persist_memorystate`: Whether RAM state was captured.

**Example Output:**
```json
[
  {
    "id": "e42cfb8a-8c31-4191-8846-fcad77b5dcb0",
    "description": "Pre-upgrade backup",
    "snapshot_status": "ok",
    "snapshot_type": "regular",
    "date": "2026-11-18 14:30:00+00:00",
    "persist_memorystate": false
  }
]
```

---

### 15. `ovirt_vm_snapshot_create`

Creates a point-in-time snapshot of a virtual machine. Supports live snapshots on running VMs as well as offline snapshots on stopped VMs.

- **Inputs:**
  - `name_or_id` *(string, required)*: VM display name or UUID.
  - `description` *(string, required)*: Informative description or label for the snapshot.
  - `persist_memory` *(bool, optional, default: false)*: When `true`, saves running guest RAM state along with disk state.
  - `wait` *(bool, optional, default: false)*: When `true`, blocks synchronously until snapshot creation completes and reaches `ok` status.
  - `timeout_seconds` *(int, optional, default: 180)*: Maximum wait duration.
- **Outputs (`VmSnapshotResult`):**
  - `success`: Boolean indicating if snapshot creation was initiated.
  - `action`: `"create"`.
  - `vm_id`: VM UUID.
  - `vm_name`: VM display name.
  - `snapshot_id`: UUID of the created snapshot.
  - `message`: Outcome description.

---

### 16. `ovirt_vm_snapshot_restore`

Restores (reverts) a virtual machine to a previous snapshot state. **Destructive action**: Requires explicit `confirm=True` in Safe Mode (`MCP_SAFE_MODE=true`). The virtual machine **must be stopped (`down`)** before restoring.

- **Dual Restore Paradigms**:
  1. **Disk-only restore (`restore_memory=False`)**: Restores disks to the crash-consistent snapshot point. The VM remains in `down` status until explicitly powered on.
  2. **RAM + Disk restore (`restore_memory=True`)**: Restores both disk state and running guest memory (RAM). Requires that the snapshot was created with `persist_memory=True`. A strict pre-flight guard checks that the snapshot contains memory state before executing.

- **Inputs:**
  - `name_or_id` *(string, required)*: VM display name or UUID.
  - `snapshot_id` *(string, required)*: UUID of the snapshot to restore.
  - `restore_memory` *(bool, optional, default: false)*: If `true`, restores the saved guest RAM memory state (requires snapshot created with `persist_memory=True`).
  - `confirm` *(bool, optional, default: false)*: Confirmation required in Safe Mode.
  - `wait` *(bool, optional, default: false)*: When `true`, blocks until restore finishes.
  - `timeout_seconds` *(int, optional, default: 180)*: Maximum wait duration.
- **Outputs (`VmSnapshotResult`):**
  - `success`: Boolean indicating if restore succeeded.
  - `action`: `"restore"`.
  - `vm_id`: VM UUID.
  - `vm_name`: VM display name.
  - `snapshot_id`: Restored snapshot UUID.
  - `restore_memory`: Whether RAM state was restored.
  - `message`: Outcome description.

---

### 17. `ovirt_vm_snapshot_preview`

Switches the virtual machine into preview mode on top of a historical snapshot without permanently overwriting the current state.

In oVirt/OLVM, previewing mounts temporary copy-on-write overlays on top of the snapshot disks. You can power on the VM, inspect services, and run validation scripts. If the results are unsatisfactory, use `ovirt_vm_snapshot_undo` to cleanly discard the preview without residue. If the results are confirmed, use `ovirt_vm_snapshot_commit` to make the snapshot permanently active.

- **Inputs:**
  - `name_or_id` *(string, required)*: VM display name or UUID.
  - `snapshot_id` *(string, required)*: UUID of the snapshot to preview.
  - `restore_memory` *(bool, optional, default: false)*: If `true`, boots the VM directly from the saved RAM state.
  - `confirm` *(bool, optional, default: false)*: Confirmation required in Safe Mode.
  - `wait` *(bool, optional, default: false)*: When `true`, blocks until snapshot status reaches `in_preview`.
  - `timeout_seconds` *(int, optional, default: 180)*: Maximum wait duration.
- **Outputs (`VmSnapshotResult`):**
  - `success`: Boolean indicating preview initiated.
  - `action`: `"preview"`.
  - `vm_id`: VM UUID.
  - `vm_name`: VM display name.
  - `snapshot_id`: UUID of previewed snapshot.
  - `restore_memory`: Whether RAM state was restored.
  - `message`: Outcome description.

---

### 18. `ovirt_vm_snapshot_commit`

Permanently commits an active snapshot preview, making the previewed state the VM's permanent operational baseline.

- **Inputs:**
  - `name_or_id` *(string, required)*: VM display name or UUID.
  - `confirm` *(bool, optional, default: false)*: Confirmation required in Safe Mode.
  - `wait` *(bool, optional, default: false)*: When `true`, blocks until preview delta consolidation completes.
  - `timeout_seconds` *(int, optional, default: 180)*: Maximum wait duration.
- **Outputs (`VmSnapshotResult`):**
  - `success`: Boolean indicating commit success.
  - `action`: `"commit"`.
  - `vm_id`: VM UUID.
  - `vm_name`: VM display name.
  - `message`: Outcome description.

---

### 19. `ovirt_vm_snapshot_undo`

Undoes the active snapshot preview and restores the VM to its exact state before preview was initiated. Reversible counterpart to `ovirt_vm_snapshot_preview`. Discards all preview temporary disks without affecting historical snapshot data.

- **Inputs:**
  - `name_or_id` *(string, required)*: VM display name or UUID.
  - `confirm` *(bool, optional, default: false)*: Confirmation required in Safe Mode.
  - `wait` *(bool, optional, default: false)*: When `true`, blocks until preview teardown completes and VM unlocks.
  - `timeout_seconds` *(int, optional, default: 180)*: Maximum wait duration.
- **Outputs (`VmSnapshotResult`):**
  - `success`: Boolean indicating undo success.
  - `action`: `"undo"`.
  - `vm_id`: VM UUID.
  - `vm_name`: VM display name.
  - `message`: Outcome description.

---

### 20. `ovirt_vm_snapshot_delete`

Deletes a snapshot and consolidates its delta disk changes back into the parent disk image. **Destructive action**: Requires explicit `confirm=True` in Safe Mode (`MCP_SAFE_MODE=true`). Reversible counterpart ensuring no unneeded snapshots linger in storage domains.

- **Inputs:**
  - `name_or_id` *(string, required)*: VM display name or UUID.
  - `snapshot_id` *(string, required)*: UUID of the snapshot to delete.
  - `confirm` *(bool, optional, default: false)*: Confirmation required in Safe Mode.
  - `wait` *(bool, optional, default: false)*: When `true`, blocks until snapshot removal and consolidation complete.
  - `timeout_seconds` *(int, optional, default: 180)*: Maximum wait duration.
- **Outputs (`VmSnapshotResult`):**
  - `success`: Boolean indicating success.
  - `action`: `"delete"`.
  - `vm_id`: VM UUID.
  - `vm_name`: VM display name.
  - `snapshot_id`: Deleted snapshot UUID.
  - `message`: Outcome description.

---

### 21. `ovirt_vm_cdrom_list`

Lists virtual CD-ROM drives configured on a virtual machine, reporting device UUIDs, attached ISO image file names, and whether each drive is empty.

- **Inputs:**
  - `name_or_id` *(string, required)*: VM display name or UUID.
- **Outputs:** `list[VmCdromInfo]`
  - `id`: UUID of the CD-ROM device.
  - `file_id`: Name of the attached ISO file, or `null` if empty.
  - `is_empty`: Boolean indicating whether media is inserted.

**Example Output:**
```json
[
  {
    "id": "00000000-0000-0000-0000-000000000000",
    "file_id": null,
    "is_empty": true
  }
]
```

---

### 22. `ovirt_vm_iso_attach`

Attaches (mounts) an ISO file from an ISO storage domain into the virtual machine's CD-ROM drive. When the VM is running and `current` is omitted, media is automatically hot-plugged into the active guest and saved to persistent VM configuration.

- **Inputs:**
  - `name_or_id` *(string, required)*: VM display name or UUID.
  - `iso_file` *(string, required)*: ISO filename (must exist in an active ISO storage domain).
  - `cdrom_id` *(string, optional)*: Specific CD-ROM device UUID (defaults to primary drive).
  - `current` *(bool, optional)*: If `true`, applies only to running guest (hot-swap); if `false`, applies only persistently; if omitted, automatically applies to both when running.
- **Outputs (`VmCdromResult`):**
  - `success`: Boolean indicating success.
  - `action`: `"attach"`.
  - `vm_id`: VM UUID.
  - `vm_name`: VM display name.
  - `cdrom_id`: Device UUID.
  - `iso_file`: Attached ISO filename.
  - `current`: Whether live guest media was hot-plugged.
  - `message`: Outcome description.

---

### 23. `ovirt_vm_iso_eject`

Ejects / unmounts any mounted ISO media from the virtual machine's CD-ROM drive. Reversible counterpart to `ovirt_vm_iso_attach`. Supports live hot-eject on running VMs.

- **Inputs:**
  - `name_or_id` *(string, required)*: VM display name or UUID.
  - `cdrom_id` *(string, optional)*: Specific CD-ROM device UUID (defaults to primary drive).
  - `current` *(bool, optional)*: If `true`, applies only to running guest; if `false`, applies persistently; if omitted, applies to both when running.
- **Outputs (`VmCdromResult`):**
  - `success`: Boolean indicating success.
  - `action`: `"eject"`.
  - `vm_id`: VM UUID.
  - `vm_name`: VM display name.
  - `cdrom_id`: Device UUID.
  - `iso_file`: `null`.
  - `current`: Whether live eject was performed.
  - `message`: Outcome description.

---

### 24. `ovirt_storage_iso_list`

Lists all available ISO image installation files stored across active ISO storage domains. Enables AI agents and administrators to discover available OS installation media before attaching.

- **Inputs:**
  - `storage_domain` *(string, optional)*: Filter by specific storage domain name or UUID.
- **Outputs:** `list[IsoFileInfo]`
  - `id`: File ID or filename.
  - `name`: ISO filename.
  - `storage_domain_id`: ISO storage domain UUID.
  - `storage_domain_name`: ISO storage domain display name.

**Example Output:**
```json
[
  {
    "id": "OracleLinux-R8-U10-x86_64-dvd.iso",
    "name": "OracleLinux-R8-U10-x86_64-dvd.iso",
    "storage_domain_id": "de66dbc8-c5df-48ee-993e-387a9283f7e3",
    "storage_domain_name": "ISO"
  }
]
```

---

### 25. `ovirt_disk_list`

Lists virtual disks in the virtualization environment across storage domains, including floating unattached disks and disks attached to virtual machines. Supports filtering by storage domain, custom search expressions, or listing disks attached to a specific virtual machine via `vm_name_or_id`.

- **Inputs:**
  - `storage_domain` *(string, optional)*: Filter by specific storage domain name or UUID.
  - `search` *(string, optional)*: Engine search query filter (e.g. `name=data*`).
  - `vm_name_or_id` *(string, optional)*: Filter disks attached to a specific virtual machine.
- **Outputs:** `list[DiskDetail]`
  - `id`: Disk UUID.
  - `name`: Disk name or alias.
  - `status`: State (`ok`, `locked`, etc.).
  - `provisioned_size_gb`: Allocated logical capacity.
  - `actual_size_gb`: Storage space physically consumed.
  - `disk_format`: `"cow"` or `"raw"`.
  - `content_type`: `"data"`, `"iso"`, or `"ovf_store"`.
  - `storage_domain_name`: Hosting storage domain name.
  - `vm_id`: Associated virtual machine UUID (if attached).
  - `vm_name`: Associated virtual machine name (if attached).
  - `read_bytes_per_sec`: Real-time read throughput in bytes/s.
  - `write_bytes_per_sec`: Real-time write throughput in bytes/s.
  - `read_iops`: Real-time read operations per second.
  - `write_iops`: Real-time write operations per second.

---


### 26. `ovirt_disk_attach`

Attaches an existing floating virtual disk to a virtual machine. Configurable interface (`virtio`, `virtio_scsi`, `sata`, `ide`), bootable flag, active state, and read-only mode.

- **Inputs:**
  - `name_or_id` *(string, required)*: VM display name or UUID.
  - `disk_id` *(string, required)*: UUID of the existing floating disk.
  - `interface` *(string, optional, default: "virtio")*: Controller bus interface.
  - `bootable` *(bool, optional, default: false)*: Whether disk is boot device.
  - `active` *(bool, optional, default: true)*: Whether disk is active/plugged.
  - `read_only` *(bool, optional, default: false)*: Whether to mount read-only.
- **Outputs (`VmDiskAttachmentResult`):**
  - `success`: Boolean indicating success.
  - `action`: `"attach"`.
  - `vm_id`: VM UUID.
  - `vm_name`: VM display name.
  - `disk_id`: Attached disk UUID.
  - `interface`: Interface type used.
  - `message`: Outcome description.

---

### 27. `ovirt_disk_detach`

Detaches a virtual disk from a virtual machine **without deleting the underlying storage image** (`detach_only=True`). Reversible counterpart to `ovirt_disk_attach`. **Destructive action**: Requires explicit `confirm=True` in Safe Mode (`MCP_SAFE_MODE=true`).

- **Inputs:**
  - `name_or_id` *(string, required)*: VM display name or UUID.
  - `disk_id` *(string, required)*: UUID of the disk to detach.
  - `confirm` *(bool, optional, default: false)*: Safe-mode confirmation flag.
  - `wait` *(bool, optional, default: false)*: Blocks until confirmed detached.
  - `timeout_seconds` *(int, optional, default: 60)*: Maximum wait duration.
- **Outputs (`VmDiskAttachmentResult`):**
  - `success`: Boolean indicating success.
  - `action`: `"detach"`.
  - `vm_id`: VM UUID.
  - `vm_name`: VM display name.
  - `disk_id`: Detached disk UUID.
  - `message`: Outcome description.

---

### 28. `ovirt_disk_create`

Creates a new virtual disk. If `vm_name_or_id` is provided, attaches the disk directly to that VM; if omitted, creates a floating virtual disk on the specified storage domain. Supports thin-provisioned COW or RAW formats, target storage domains, interface selection, and synchronous wait until disk images are fully allocated.

- **Inputs:**
  - `size_gb` *(int, required)*: Provisioned disk capacity in gigabytes.
  - `storage_domain` *(string, required)*: Target storage domain name or UUID.
  - `disk_name` *(string, optional)*: Custom alias for disk.
  - `disk_format` *(string, optional, default: "cow")*: Format (`"cow"` or `"raw"`).
  - `vm_name_or_id` *(string, optional)*: Attach directly to this VM (optional).
  - `interface` *(string, optional, default: "virtio")*: Interface type (`"virtio"` or `"virtio_scsi"`).
  - `bootable` *(bool, optional, default: false)*: Mark as bootable.
  - `active` *(bool, optional, default: true)*: Activate immediately.
  - `wait` *(bool, optional, default: false)*: Block until disk is unlocked and ready.
  - `timeout_seconds` *(int, optional, default: 120)*: Maximum wait duration.
- **Outputs (`DiskCreateResult | VmDiskAttachmentResult`):**
  - `success`: Boolean indicating success.
  - `action`: `"create"`.
  - `disk_id`: Newly created disk UUID.
  - `message`: Outcome description.

---

### 29. `ovirt_disk_resize`

Expands the provisioned capacity of a virtual disk to a larger size in gigabytes. **Safe-Mode protected**: requires `confirm=True`. Note: In virtualization hypervisors, disk shrinking is strictly prohibited to protect against filesystem truncation and data loss.

- **Inputs:**
  - `disk_id` *(string, required)*: UUID of the virtual disk to resize.
  - `size_gb` *(int, required)*: New total provisioned capacity in GB (must be strictly larger than current size).
  - `confirm` *(bool, optional, default: false)*: Safe-mode confirmation flag.
- **Outputs (`DiskResizeResult`):**
  - `success`: Boolean indicating success.
  - `disk_id`: Resized disk UUID.
  - `old_size_gb`: Size prior to expansion.
  - `new_size_gb`: Expanded size in GB.
  - `message`: Outcome description.

---

### 30. `ovirt_disk_move`

Moves a virtual disk to a different Storage Domain (Storage vMotion / offline disk migration). Safely migrates the underlying disk image between active storage domains.

- **Inputs:**
  - `disk_name_or_id` *(string, required)*: Name or UUID of the virtual disk to migrate.
  - `storage_domain_name_or_id` *(string, required)*: Target Storage Domain name or UUID.
  - `wait` *(bool, optional, default: True)*: Whether to synchronously block until migration completes.
  - `timeout` *(int, optional, default: 300)*: Maximum time in seconds to wait for migration.
- **Outputs:** `DiskOperationResult`

---

### 31. `ovirt_disk_copy`

Clones / copies a virtual disk to a target Storage Domain. Allows creating an independent copy with an optional new disk alias.

- **Inputs:**
  - `disk_name_or_id` *(string, required)*: Name or UUID of the virtual disk to clone.
  - `storage_domain_name_or_id` *(string, required)*: Target Storage Domain name or UUID.
  - `new_alias` *(string, optional)*: Optional new display name / alias for the copied disk.
  - `wait` *(bool, optional, default: True)*: Whether to synchronously block until copy completes.
  - `timeout` *(int, optional, default: 300)*: Maximum time in seconds to wait for copy.
- **Outputs:** `DiskOperationResult`

---

### 32. `ovirt_disk_sparsify`

Reclaims zeroed free space from a raw-formatted virtual disk (sparsification / hole punching). Compacts the disk image on the underlying storage domain.

- **Inputs:**
  - `disk_name_or_id` *(string, required)*: Name or UUID of the virtual disk to sparsify.
  - `wait` *(bool, optional, default: True)*: Whether to wait for sparsification to complete.
  - `timeout` *(int, optional, default: 300)*: Maximum wait time in seconds.
- **Outputs:** `DiskOperationResult`

---

---

### 33. `ovirt_vm_nic_list`

Lists all virtual network interface cards (vNICs) attached to a virtual machine, reporting interface name, device UUID, assigned MAC address, interface model (`virtio`, `e1000`), plugged state, linked state, and associated vNIC profile.

- **Inputs:**
  - `name_or_id` *(string, required)*: VM display name or UUID.
- **Outputs:** `list[VmNicDetail]`

---

### 34. `ovirt_vm_nic_add`

Adds a new virtual network interface card (vNIC) to a virtual machine, attaching it to a specific vNIC profile on a logical network.

- **Inputs:**
  - `name_or_id` *(string, required)*: VM display name or UUID.
  - `name` *(string, required)*: Name for new vNIC (e.g. `'nic2'`).
  - `profile` *(string, required)*: Name or UUID of vNIC profile (e.g. `'ovirtmgmt'`).
  - `interface` *(string, optional, default: "virtio")*: Controller model (`"virtio"`, `"e1000"`).
  - `plugged` *(bool, optional, default: true)*: Whether NIC is plugged into slot.
  - `linked` *(bool, optional, default: true)*: Whether network cable is linked.
- **Outputs (`VmNicResult`):**
  - `success`: Boolean indicating success.
  - `action`: `"add"`.
  - `vm_id`: VM UUID.
  - `vm_name`: VM display name.
  - `nic_id`: Device UUID.
  - `nic_name`: Interface name.
  - `mac_address`: Generated MAC address.
  - `message`: Outcome description.

---

### 35. `ovirt_vm_nic_remove`

Removes a virtual network interface card (vNIC) from a virtual machine. Reversible counterpart to `ovirt_vm_nic_add`. **Destructive action**: Requires explicit `confirm=True` in Safe Mode (`MCP_SAFE_MODE=true`).

- **Inputs:**
  - `name_or_id` *(string, required)*: VM display name or UUID.
  - `nic_name_or_id` *(string, required)*: Name or UUID of vNIC to remove.
  - `confirm` *(bool, optional, default: false)*: Safe-mode confirmation flag.
- **Outputs (`VmNicResult`):**
  - `success`: Boolean indicating success.
  - `action`: `"remove"`.
  - `vm_id`: VM UUID.
  - `nic_id`: Removed vNIC UUID.
  - `nic_name`: Removed vNIC name.
  - `message`: Outcome description.

---

### 36. `ovirt_network_profile_list`

Lists available virtual network interface profiles (vNIC profiles) across logical networks in the environment.

- **Inputs:**
  - `network` *(string, optional)*: Filter by specific logical network name or UUID.
- **Outputs:** `list[VnicProfileInfo]`
  - `id`: Profile UUID.
  - `name`: Profile name.
  - `network_name`: Parent logical network name.
  - `network_id`: Parent logical network UUID.
  - `pass_through`: Whether SR-IOV passthrough is enabled.
  - `port_mirroring`: Whether port mirroring is active.

---

### 37. `ovirt_vm_update`

Updates virtual machine compute resources (RAM memory in MB, memory ballooning limits, CPU cores/sockets/threads, custom CPU model), display name, comment, description, High Availability failover status, delete protection, or cluster relocation while offline. Modifying hardware CPU or memory is Safe-Mode guarded and requires explicit `confirm=True`.

- **Inputs:**
  - `name_or_id` *(string, required)*: VM display name or UUID.
  - `name` *(string, optional)*: New display name for the virtual machine.
  - `description` *(string, optional)*: Updated description text.
  - `comment` *(string, optional)*: Updated administrative comment.
  - `memory_mb` *(int, optional)*: New RAM allocation in megabytes.
  - `memory_guaranteed_mb` *(int, optional)*: Minimum guaranteed physical RAM allocation in megabytes (ballooning floor).
  - `memory_max_mb` *(int, optional)*: Maximum physical RAM allocation ceiling in megabytes (memory hotplug limit).
  - `cpu_cores` *(int, optional)*: CPU cores per socket.
  - `cpu_sockets` *(int, optional)*: CPU sockets count.
  - `cpu_threads` *(int, optional)*: Threads per CPU core.
  - `custom_cpu_model` *(string, optional)*: Custom CPU model name override.
  - `ha_enabled` *(bool, optional)*: Enable or disable High Availability.
  - `delete_protected` *(bool, optional)*: Enable or disable protection against accidental VM deletion.
  - `cluster` *(string, optional)*: Target cluster name or UUID to migrate/move the VM to (requires VM to be down).
  - `confirm` *(bool, optional, default: false)*: Safe-mode confirmation flag.
- **Outputs (`VmUpdateResult`):**
  - `success`: Boolean indicating success.
  - `vm_id`: VM UUID.
  - `vm_name`: VM display name.
  - `memory_mb`: Confirmed RAM size in MB.
  - `cpu_cores`: Confirmed vCPU cores.
  - `ha_enabled`: Confirmed HA flag.
  - `description`: Confirmed description.
  - `comment`: Confirmed comment.
  - `delete_protected`: Confirmed delete protection status.
  - `cluster`: Target cluster name if relocated.
  - `message`: Outcome description.

---

### 38. `ovirt_vm_graphics_consoles`

Lists available graphical display consoles (VNC / SPICE) configured for a virtual machine, reporting protocol, display ports, and console device identifiers.

- **Inputs:**
  - `name_or_id` *(string, required)*: VM display name or UUID.
- **Outputs:** `list[VmGraphicsConsoleInfo]`
  - `id`: Console device UUID.
  - `protocol`: `"vnc"` or `"spice"`.
  - `port`: Cleartext display port.
  - `tls_port`: Encrypted TLS display port.

---

### 39. `ovirt_vm_ticket`

Generates a temporary, single-use authentication password/ticket to connect to a running virtual machine's graphical console (VNC / SPICE). The virtual machine must be running (`status='up'`).

- **Inputs:**
  - `name_or_id` *(string, required)*: VM display name or UUID.
  - `expiry_seconds` *(int, optional, default: 120)*: Validity window in seconds.
- **Outputs (`VmConsoleTicket`):**
  - `vm_id`: VM UUID.
  - `vm_name`: VM display name.
  - `ticket_value`: Temporary connection password.
  - `expiry_seconds`: Ticket validity duration.
  - `message`: Instructions for connecting.

---

### 40. `ovirt_vm_console_file`

Generates a complete Virt-Viewer (`.vv`) configuration file payload for direct, instant graphical console (VNC / SPICE) desktop access. The virtual machine must be powered on (`status='up'`). Returns connection parameters, active port, and the ready-to-save `.vv` file content compatible with `remote-viewer`.

- **Inputs:**
  - `name_or_id` *(string, required)*: VM display name or UUID.
  - `protocol` *(string, optional)*: Preferred graphics protocol (`'spice'` or `'vnc'`). Defaults to SPICE if available.
  - `expiry_seconds` *(int, optional, default: 120)*: Ticket validity lifetime in seconds.
- **Outputs:** `VmConsoleFileInfo`
  - `vm_id`: VM UUID.
  - `vm_name`: VM display name.
  - `protocol`: Protocol used (`"spice"` or `"vnc"`).
  - `host`: Hypervisor host address.
  - `port`: Active display port.
  - `ticket_value`: One-time password.
  - `expiry_seconds`: Lifetime in seconds.
  - `vv_content`: Complete `.vv` file text payload.
  - `instructions`: Command-line launch guidance.

---

### 41. `ovirt_host_list`

Lists all hypervisor hosts in the virtualization environment across clusters. Reports operational status, cluster name, management IP address, physical CPU topology, total RAM in GB, active VMs count, SPM (Storage Pool Manager) status, and nested virtualization detection.

- **Inputs:**
  - `cluster` *(string, optional)*: Filter hosts by cluster name or UUID.
  - `status` *(string, optional)*: Filter by status (e.g. `'up'`, `'maintenance'`, `'down'`).
- **Outputs:** `list[HostSummary]`
  - `id`: Hypervisor host UUID.
  - `name`: FQDN / display name.
  - `status`: Host state (`up`, `maintenance`, `down`, `non_operational`).
  - `cluster_name`: Parent cluster name.
  - `address`: Management network IP address / hostname.
  - `active_vms_count`: Number of virtual machines currently running on this host.
  - `spm_status`: Storage Pool Manager role (`spm`, `contending`, `none`).
  - `is_nested`: Boolean indicating whether hypervisor is nested inside VMware, KVM, etc.
  - `cpu_model`: Host CPU model detected by engine.
  - `cpu_cores`: Physical core count.
  - `cpu_sockets`: Physical socket count.
  - `total_memory_gb`: Total physical RAM in gigabytes.
  - `update_available`: Boolean indicating whether OS or package updates are available for the host.
  - `iscsi_initiator_name`: Host iSCSI initiator name / IQN (e.g. `"iqn.1994-05.com.redhat:..."`).

**Example Output:**
```json
[
  {
    "id": "bd72f2ef-9472-4b94-b961-08cfd40dbc31",
    "name": "olvmhost002.example.com",
    "status": "up",
    "cluster_name": "DefaultCluster",
    "cluster_id": "b873d6c8-d13e-42f6-980a-fe8d4a01fdc3",
    "address": "192.0.2.12",
    "active_vms_count": 0,
    "spm_status": "none",
    "is_nested": true,
    "cpu_model": "AMD Ryzen 5 3600 6-Core Processor",
    "cpu_cores": 1,
    "cpu_sockets": 10,
    "total_memory_gb": 20.71,
    "update_available": true
  }
]
```

---

### 42. `ovirt_host_get`

Retrieves comprehensive hardware, BIOS, OS distribution, kernel, VDSM/libvirt versions, power management (fencing) configuration, and hardware device counts for a single hypervisor host.

- **Inputs:**
  - `name_or_id` *(string, required)*: Host display name or UUID.
- **Outputs (`HostDetail`):**
  - `id`: Host UUID.
  - `name`: Host display name.
  - `status`: Operational status.
  - `cluster_name`: Cluster name.
  - `address`: IP address.
  - `ssh_port`: SSH daemon port.
  - `vdsm_port`: Host management daemon (VDSM) communication port (typically 54321).
  - `iscsi_initiator_name`: Host iSCSI initiator name / IQN (e.g. `"iqn.1994-05.com.redhat:..."`).
  - `hardware`: Manufacturer, product model, chassis serial number, UUID.
  - `os`: OS distribution, release, kernel version, KVM, libvirt, and VDSM node versions.
  - `power_management`: Out-of-band IPMI / fencing configuration (`enabled`, `pm_type`, `address`).
  - `nics_count`: Physical network interface count.
  - `numa_nodes_count`: NUMA topology node count.
  - `update_available`: Boolean indicating whether OS or package updates are available.

---

### 43. `ovirt_host_stats`

Retrieves real-time telemetry metrics and system load statistics for a hypervisor host, including active CPU utilization percentage, user/system/idle breakdown, 5-minute system load average, memory allocated/used/free/percentage, swap usage, active VM count, and system boot time.

- **Inputs:**
  - `name_or_id` *(string, required)*: Host display name or UUID.
- **Outputs (`HostStats`):**
  - `host_id`: Host UUID.
  - `host_name`: Host display name.
  - `cpu_usage_percent`: Total CPU active utilization (0-100%).
  - `cpu_user_percent`: User space CPU consumption %.
  - `cpu_system_percent`: Kernel space CPU consumption %.
  - `cpu_idle_percent`: CPU idle %.
  - `cpu_load_avg_5m`: 5-minute system load average.
  - `memory_total_gb`: Total RAM in GB.
  - `memory_used_gb`: Consumed RAM in GB.
  - `memory_free_gb`: Available RAM in GB.
  - `memory_used_percent`: Memory utilization %.
  - `swap_used_mb`: Active swap memory in MB.
  - `boot_time`: Formatted system boot timestamp.

---

### 44. `ovirt_host_maintenance`

Places a hypervisor host into maintenance mode (`deactivate`). Initiates an orderly, non-disruptive evacuation of all running virtual machines, live-migrating them to other active hosts in the cluster.

> [!IMPORTANT]
> **Enterprise Pre-condition & Safety Guards:**
> 1. **Pinned VM Guard:** If any virtual machine is pinned exclusively to this host (`affinity="pinned"` or non-migratable), oVirt cannot live-migrate it. `ovirt_host_maintenance` inspects running workloads and automatically rejects the operation with a list of affected pinned VMs unless `stop_pinned_vms=True` is explicitly specified.
> 2. **SPM Role Awareness:** If the host is currently the Storage Pool Manager (`spm_status="spm"`), the tool logs a notice that SPM role re-election and data center storage lease migration will occur.
> 3. **Non-binary State Polling:** Live migration of workloads across multi-gigabyte VM memory spaces takes time. When `wait=True` is set, the tool blocks synchronously, tracking the transitional `preparing_for_maintenance` state until host status is confirmed `maintenance` AND active VM count reaches 0.

- **Inputs:**
  - `name_or_id` *(string, required)*: Host display name or UUID.
  - `stop_pinned_vms` *(bool, optional, default: false)*: Allow engine to stop/shut down non-migratable pinned VMs.
  - `confirm` *(bool, optional, default: false)*: Safe-mode confirmation flag.
  - `wait` *(bool, optional, default: false)*: Block until maintenance mode is achieved and VMs count is 0.
  - `timeout_seconds` *(int, optional, default: 300)*: Maximum wait duration.
- **Outputs (`HostLifecycleResult`):**
  - `success`: Boolean indicating success.
  - `action`: `"maintenance"`.
  - `host_id`: Host UUID.
  - `host_name`: Host display name.
  - `previous_status`: Status prior to command.
  - `current_status`: `"maintenance"`.
  - `active_vms_count`: Confirmed remaining VMs (0 upon completion).
  - `message`: Outcome description.

---

### 45. `ovirt_host_activate`

Activates a hypervisor host from maintenance mode back to active `up` status. Reversible counterpart to `ovirt_host_maintenance`, restoring the hypervisor's ability to host workloads and participate in cluster load-balancing.

- **Inputs:**
  - `name_or_id` *(string, required)*: Host display name or UUID.
  - `wait` *(bool, optional, default: false)*: Block until host reaches active `up` status.
  - `timeout_seconds` *(int, optional, default: 180)*: Maximum wait duration.
- **Outputs (`HostLifecycleResult`):**
  - `success`: Boolean indicating success.
  - `action`: `"activate"`.
  - `host_id`: Host UUID.
  - `host_name`: Host display name.
  - `previous_status`: Status prior to activation.
  - `current_status`: `"up"`.
  - `message`: Outcome description.

---

### 46. `ovirt_host_restart`

Reboots a hypervisor host via out-of-band power management fencing.

> [!CAUTION]
> **Strict Enterprise Safety Gate ("Guard-Before-Act"):**
> To prevent hypervisor crashes and catastrophic service outages:
> 1. **Maintenance Status Gate:** The host **MUST be in `maintenance` status**. If the host is currently active (`up`), `preparing_for_maintenance`, or in any other transitional state, reboot is **strictly rejected**.
> 2. **Zero VMs Gate:** Running virtual machine count **MUST be exactly 0**.
> 3. **Power Management / Fencing Gate:** Verifies that physical IPMI / fencing agents are configured and enabled. In nested virtualization (e.g. VMware ESXi / KVM nested nodes) or lab setups without physical IPMI, the tool detects this upfront and reports an explicit diagnostic error rather than triggering an unrecoverable failure.

- **Inputs:**
  - `name_or_id` *(string, required)*: Host display name or UUID.
  - `confirm` *(bool, optional, default: false)*: Confirmation required when `MCP_SAFE_MODE=true`.
  - `wait` *(bool, optional, default: false)*: Block until host completes reboot cycle.
  - `timeout_seconds` *(int, optional, default: 300)*: Maximum wait duration.
- **Outputs (`HostLifecycleResult`):**
  - `success`: Boolean indicating reboot initiated.
  - `action`: `"restart"`.
  - `host_id`: Host UUID.
  - `host_name`: Host display name.
  - `previous_status`: Previous status (`"maintenance"`).
  - `current_status`: New status (`"reboot"` or `"maintenance"`).
  - `message`: Outcome description.

---

### 47. `ovirt_host_upgrade_check`

Checks if operating system or package updates are available for a hypervisor host. Triggers the oVirt / OLVM engine to query host package repositories via Ansible runner and updates the host's `update_available` flag.

> [!NOTE]
> Valid host statuses for upgrade check are `up` or `non_operational`. If called on a host in an unsupported state, the tool performs a pre-validation guard to guide the operator.

- **Inputs:**
  - `name_or_id` *(string, required)*: Display name or UUID of the hypervisor host.
- **Outputs (`HostUpgradeCheckResult`):**
  - `success`: Whether the check was initiated successfully.
  - `host_id`: Hypervisor host UUID.
  - `host_name`: Hypervisor host name.
  - `status`: Current host status (`up`, `non_operational`).
  - `update_available`: Boolean indicating whether updates are available.
  - `message`: Diagnostic outcome message.

---

### 48. `ovirt_host_upgrade`

Upgrades operating system packages and VDSM on a hypervisor host using the oVirt / OLVM host upgrade Ansible automation playbook.

> [!CAUTION]
> **Enterprise Safety Matrix ("Guard-Before-Act"):**
> 1. **Maintenance Gate:** The host **MUST be in `maintenance` status** before starting an upgrade. If the host is `up`, the operation is strictly rejected to ensure all running virtual machines have been migrated off the host first using `ovirt_host_maintenance`.
> 2. **Safe Mode Gate:** Modifying action in Safe Mode: requires `confirm=True` when `MCP_SAFE_MODE=true`.

- **Inputs:**
  - `name_or_id` *(string, required)*: Display name or UUID of the hypervisor host.
  - `reboot` *(bool, optional, default: True)*: Whether to automatically reboot the hypervisor after the upgrade completes.
  - `confirm` *(bool, optional, default: False)*: Confirmation flag required in safe mode (`MCP_SAFE_MODE=true`).
  - `async_` *(bool, optional, default: True)*: Whether to execute the upgrade playbook asynchronously via the engine runner.
  - `timeout_minutes` *(int, optional, default: 60)*: Maximum duration in minutes for the upgrade playbook execution.
- **Outputs (`HostUpgradeResult`):**
  - `success`: Whether the upgrade was initiated successfully.
  - `action`: `"upgrade"`.
  - `host_id`: Hypervisor host UUID.
  - `host_name`: Hypervisor host name.
  - `status`: Current host status (`"maintenance"`).
  - `reboot_requested`: Whether automatic post-upgrade reboot is requested.
  - `message`: Detailed execution status.

---

---

### 49. `ovirt_host_nic_list`

Lists physical network interfaces (pNICs) on a hypervisor host, including device name, MAC address, link speed in Mbps, link status (`up`/`down`), configured IPv4/IPv6 addresses, attached logical networks, bonding slave memberships, and decoded LLDP neighbor telemetry (connected switch port ID, chassis ID, switch hostname).

- **Inputs:**
  - `name_or_id` *(string, required)*: Host display name or UUID.
  - `include_lldp` *(boolean, optional, default: true)*: Whether to query LLDP neighbor discovery data for switch chassis and connected port details.
- **Outputs:** `list[HostNicInfo]`
  - `id`: Physical network interface UUID.
  - `name`: Interface device name (e.g. `'eth0'`, `'ens192'`, `'bond0'`).
  - `mac_address`: Physical MAC hardware address.
  - `speed_mbps`: Link speed in megabits per second.
  - `status`: Link operational status (`'up'`, `'down'`).
  - `ip_addresses`: Configured IPv4/IPv6 addresses.
  - `network_name`: Attached logical network name.
  - `bridged`: Whether interface participates in a bridged network.
  - `bonding_slaves`: Slave interfaces if this interface is a bond.
  - `lldp`: Decoded Link Layer Discovery Protocol (LLDP) neighbor telemetry:
    - `port_id`: Physical switch port identifier connected to this host NIC (e.g. `"GigabitEthernet1/0/24"`, `"1/1/2"`).
    - `chassis_id`: Connected switch chassis MAC / identifier.
    - `port_description`: Configured port description on switch.
    - `system_name`: Connected switch system / hostname.
    - `system_description`: Switch hardware vendor, model, and OS firmware version.
    - `management_address`: Switch management IP address.
    - `elements`: List of raw or parsed TLV information elements.

---

### 50. `ovirt_host_numa_list`

Lists Non-Uniform Memory Access (NUMA) node topology for a hypervisor host, reporting node index, RAM memory allocated to each NUMA node in MB, and assigned physical CPU core IDs.

- **Inputs:**
  - `name_or_id` *(string, required)*: Host display name or UUID.
- **Outputs:** `list[HostNumaNodeInfo]`

---

### 51. `ovirt_host_device_list`

Lists hardware and PCI bus devices configured on a hypervisor host (SR-IOV virtual functions, GPU passthrough devices, Fibre Channel HBAs, network adapters).

- **Inputs:**
  - `name_or_id` *(string, required)*: Host display name or UUID.
  - `max_devices` *(int, optional, default: 50)*: Maximum devices to return.
- **Outputs:** `list[HostDeviceInfo]`
  - `id`: PCI device address identifier.
  - `name`: Device name.
  - `product`: Hardware product description.
  - `vendor`: Hardware vendor name.
  - `driver`: Active kernel driver module.
  - `iommu_group`: IOMMU group index for PCI passthrough.

---

### 52. `ovirt_host_storage_list`

Lists storage domains and SAN/block storage server connections accessible to a hypervisor host.

- **Inputs:**
  - `name_or_id` *(string, required)*: Host display name or UUID.
- **Outputs:** `list[dict]` containing storage domain ID, name, storage type, and target addresses.

---

### 53. `ovirt_host_events`

Retrieves host-specific audit history, hardware alerts, SPM role elections, and operational events.

- **Inputs:**
  - `name_or_id` *(string, required)*: Host display name or UUID.
  - `max_events` *(int, optional, default: 25)*: Maximum number of events to return.
  - `severity` *(string, optional)*: Filter by severity (`'normal'`, `'warning'`, `'error'`, `'alert'`).
- **Outputs:** `list[HostEvent]`
  - `id`: Event ID.
  - `code`: oVirt event code integer.
  - `severity`: Event severity level.
  - `description`: Event message.
  - `timestamp`: Event timestamp.

---

### 54. `ovirt_affinity_label_list`

Lists all global Affinity Labels registered in the oVirt/OLVM engine, including the hypervisor hosts and virtual machines assigned to each label.

- **Inputs:** None.
- **Outputs:** `list[AffinityLabelInfo]`
  - `id`: UUID of the label.
  - `name`: Human-readable label name.
  - `hosts`: List of hypervisor host names currently bearing this label.
  - `vms`: List of virtual machine names currently bearing this label.

---

### 55. `ovirt_affinity_label_create`

Creates a new global Affinity Label in oVirt/OLVM.

- **Inputs:**
  - `name` *(string, required)*: Unique label name (e.g. `database-nodes`, `pci-passthrough-hosts`).
- **Outputs:** `AffinityLabelResult`
  - `success`: Whether creation succeeded.
  - `label_id`: UUID of the created label.
  - `label_name`: Name of the label.
  - `message`: Outcome description.

---

### 56. `ovirt_affinity_label_delete`

Deletes an Affinity Label. Protected by safe-mode confirmation (`confirm=True`). If the label is currently attached to hosts or VMs, oVirt requires detaching it first. Setting `detach_first=True` safely unassigns the label from all entities before deletion.

- **Inputs:**
  - `name_or_id` *(string, required)*: Label name or UUID.
  - `confirm` *(bool, optional, default: False)*: Confirmation flag required in safe-mode.
  - `detach_first` *(bool, optional, default: False)*: Automatically unassign from all hosts and VMs before deleting to avoid HTTP 409 conflicts.
- **Outputs:** `AffinityLabelResult`

---

### 57. `ovirt_host_label_list`

Lists all Affinity Labels assigned to a specific hypervisor host.

- **Inputs:**
  - `host_name_or_id` *(string, required)*: Host name or UUID.
- **Outputs:** `list[str]` of affinity label names.

---

### 58. `ovirt_host_label_assign`

Assigns an Affinity Label to a hypervisor host.

- **Inputs:**
  - `host_name_or_id` *(string, required)*: Host name or UUID.
  - `label_name_or_id` *(string, required)*: Affinity label name or UUID.
- **Outputs:** `EntityLabelResult`
  - `success`: Whether assignment succeeded.
  - `entity_name`: Name of the host.
  - `label_name`: Name of the assigned label.
  - `current_labels`: Complete list of labels currently on this host.

---

### 59. `ovirt_host_label_unassign`

Unassigns an Affinity Label from a hypervisor host (symmetric, reversible counterpart of `ovirt_host_label_assign`).

- **Inputs:**
  - `host_name_or_id` *(string, required)*: Host name or UUID.
  - `label_name_or_id` *(string, required)*: Affinity label name or UUID to remove.
- **Outputs:** `EntityLabelResult`

---

### 60. `ovirt_vm_label_list`

Lists all Affinity Labels assigned to a virtual machine.

- **Inputs:**
  - `vm_name_or_id` *(string, required)*: VM name or UUID.
- **Outputs:** `list[str]` of affinity label names.

---

### 61. `ovirt_vm_label_assign`

Assigns an Affinity Label to a virtual machine.

- **Inputs:**
  - `vm_name_or_id` *(string, required)*: VM name or UUID.
  - `label_name_or_id` *(string, required)*: Affinity label name or UUID.
- **Outputs:** `EntityLabelResult`

---

### 62. `ovirt_vm_label_unassign`

Unassigns an Affinity Label from a virtual machine (symmetric, reversible counterpart of `ovirt_vm_label_assign`).

- **Inputs:**
  - `vm_name_or_id` *(string, required)*: VM name or UUID.
  - `label_name_or_id` *(string, required)*: Affinity label name or UUID to remove.
- **Outputs:** `EntityLabelResult`

---

### 63. `ovirt_cluster_affinity_group_list`

Lists all Affinity Groups defined within a cluster, including rules (positive/negative, enforcing), member VMs, member Hosts, and label associations.

- **Inputs:**
  - `cluster_name_or_id` *(string, required)*: Cluster name or UUID.
- **Outputs:** `list[AffinityGroupInfo]`
  - `id`: UUID of the affinity group.
  - `name`: Group name.
  - `cluster_name`: Name of the cluster.
  - `vms_rule`: `AffinityRuleConfig` (`enabled`, `positive`, `enforcing`).
  - `hosts_rule`: `AffinityRuleConfig` (`enabled`, `positive`, `enforcing`).
  - `vms`: Member VM names or IDs.
  - `hosts`: Member Host names or IDs.
  - `vm_labels`: Member VM label names.
  - `host_labels`: Member Host label names.

---

### 64. `ovirt_cluster_affinity_group_get`

Retrieves detailed configuration and member lists of a specific Affinity Group in a cluster.

- **Inputs:**
  - `cluster_name_or_id` *(string, required)*: Cluster name or UUID.
  - `group_name_or_id` *(string, required)*: Affinity group name or UUID.
- **Outputs:** `AffinityGroupInfo`

---

### 65. `ovirt_cluster_affinity_group_create`

Creates a new Affinity Group in a cluster with fine-grained VM-to-VM and VM-to-Host rules.

- **Inputs:**
  - `cluster_name_or_id` *(string, required)*: Cluster name or UUID.
  - `name` *(string, required)*: Unique name for the group.
  - `description` *(string, optional)*: Purpose description.
  - `priority` *(float, optional)*: Scheduling priority (e.g. `1.0` - `5.0`).
  - `vm_positive` *(bool, optional, default: True)*: Positive VM affinity (`True`, run together) or anti-affinity (`False`, run on separate hypervisors).
  - `vm_enforcing` *(bool, optional, default: False)*: Mandatory hard rule (`True`) vs. soft preference (`False`).
  - `vm_enabled` *(bool, optional, default: True)*: Enable/disable the VM rule.
  - `host_positive` *(bool, optional, default: True)*: Positive Host affinity (`True`, run on specified hosts) or negative (`False`, forbidden on specified hosts).
  - `host_enforcing` *(bool, optional, default: False)*: Mandatory host enforcement (`True`) vs soft preference (`False`).
  - `host_enabled` *(bool, optional, default: True)*: Enable/disable the Host rule.
  - `vms` *(list[str], optional)*: List of member VM names or UUIDs.
  - `hosts` *(list[str], optional)*: List of member Host names or UUIDs.
  - `vm_labels` *(list[str], optional)*: List of member VM Affinity Label names or UUIDs.
  - `host_labels` *(list[str], optional)*: List of member Host Affinity Label names or UUIDs.
- **Outputs:** `AffinityGroupResult`

---

### 66. `ovirt_cluster_affinity_group_update`

Updates rules, settings, or member lists of an existing Affinity Group.

- **Inputs:**
  - `cluster_name_or_id` *(string, required)*: Cluster name or UUID.
  - `group_name_or_id` *(string, required)*: Affinity group name or UUID.
  - `name` *(string, optional)*: Rename group.
  - `description` *(string, optional)*: Update description.
  - `priority` *(float, optional)*: Update priority.
  - `vm_positive` *(bool, optional)*: Update VM positive/anti-affinity rule.
  - `vm_enforcing` *(bool, optional)*: Update VM enforcement.
  - `host_positive` *(bool, optional)*: Update Host affinity rule.
  - `host_enforcing` *(bool, optional)*: Update Host enforcement.
  - `vms` *(list[str], optional)*: Replace complete list of member VMs.
  - `hosts` *(list[str], optional)*: Replace complete list of member Hosts.
  - `vm_labels` *(list[str], optional)*: Replace complete list of member VM labels.
  - `host_labels` *(list[str], optional)*: Replace complete list of member Host labels.
- **Outputs:** `AffinityGroupResult`

---

### 67. `ovirt_cluster_affinity_group_delete`

Deletes an Affinity Group from a cluster. Protected by safe-mode confirmation (`confirm=True`).

- **Inputs:**
  - `cluster_name_or_id` *(string, required)*: Cluster name or UUID.
  - `group_name_or_id` *(string, required)*: Affinity group name or UUID.
  - `confirm` *(bool, optional, default: False)*: Confirmation flag required in safe-mode.
- **Outputs:** `AffinityGroupResult`

---

### 68. `ovirt_host_network_attachment_list`

Lists all logical network attachments on a hypervisor host, resolving which oVirt network (e.g. `ovirtmgmt`) is attached to which physical NIC or bond (e.g. `eth0`), along with IPv4 assignment method, address, netmask, gateway, and in-sync status.

- **Inputs:**
  - `host_name_or_id` *(string, required)*: Host name or UUID.
- **Outputs:** `list[HostNetworkAttachmentInfo]`
  - `id`: UUID of the attachment.
  - `network_name`: Logical network name.
  - `host_nic_name`: Physical NIC or bond name.
  - `boot_protocol`: `static`, `dhcp`, or `none`.
  - `ip_address`: Assigned IPv4 address.
  - `in_sync`: Boolean indicating whether host network settings match engine definitions.

---

### 69. `ovirt_host_iscsi_discover`

Discovers available iSCSI targets on a storage portal from the designated hypervisor host via OS kernel discovery.

- **Inputs:**
  - `host_name_or_id` *(string, required)*: Host name or UUID.
  - `address` *(string, required)*: IP address or hostname of the iSCSI portal (e.g. `192.0.2.10`).
  - `port` *(int, optional, default: 3260)*: iSCSI portal port.
  - `username` *(string, optional)*: CHAP username.
  - `password` *(string, optional)*: CHAP password.
- **Outputs:** `HostIscsiDiscoverResult`
  - `targets`: List of discovered target IQN strings.
  - `count`: Total count of targets found.

---

### 70. `ovirt_host_iscsi_login`

Logs in to an iSCSI target portal from a hypervisor host, discovering LUN block devices (`/dev/mapper/...`).

- **Inputs:**
  - `host_name_or_id` *(string, required)*: Host name or UUID.
  - `address` *(string, required)*: iSCSI portal IP or hostname.
  - `target` *(string, required)*: Target IQN to log in to.
  - `port` *(int, optional, default: 3260)*: Portal port.
  - `username` *(string, optional)*: CHAP username.
  - `password` *(string, optional)*: CHAP password.
- **Outputs:** `HostIscsiLoginResult`

---

### 71. `ovirt_host_network_sync`

Synchronizes out-of-sync network attachments on a hypervisor host with engine definitions, featuring automatic connectivity rollback protection (`check_connectivity=True`).

- **Inputs:**
  - `host_name_or_id` *(string, required)*: Host name or UUID.
  - `network_attachment_id` *(string, optional)*: Specific attachment ID to synchronize. If omitted, synchronizes all out-of-sync attachments on the host.
- **Outputs:** `HostNetworkSetupResult`

---

### 72. `ovirt_storage_domain_list`

Lists all Storage Domains in oVirt / OLVM with capacity telemetry, storage protocols, format versions, and attached Data Centers.

- **Inputs:** None.
- **Outputs:** `list[StorageDomainSummary]`
  - `id`: UUID of the storage domain.
  - `name`: Domain name.
  - `type`: Domain role (`data`, `iso`, `export`, `image`).
  - `storage_type`: Protocol (`nfs`, `iscsi`, `fcp`, `glance`, `local`).
  - `status`: `active`, `maintenance`, `unattached`, or `inactive`.
  - `available_gb`: Free space in GB.
  - `used_gb`: Used space in GB.
  - `total_gb`: Total space in GB.
  - `usage_percent`: Utilization percentage.
  - `data_centers`: List of attached Data Center names.

---

### 73. `ovirt_storage_domain_get`

Retrieves deep telemetry, capacity overcommitment, SAN/iSCSI LUN serial numbers, NAS connection endpoints, real-time IOPS, stored object counts (disks, templates, VMs), and active workload mapping for a Storage Domain.

- **Inputs:**
  - `name_or_id` *(string, required)*: Storage domain name or UUID.
- **Outputs:** `StorageDomainDetail`
  - `disks_count`: Number of virtual disks stored.
  - `templates_count`: Number of VM templates stored.
  - `vms_count`: Number of VMs stored.
  - `supports_discard`: Boolean indicating TRIM / discard support.
  - `warning_low_space_indicator`: Low space threshold percentage.
  - `critical_space_action_blocker`: Critical blocking space threshold in GB.
  - `lun_serials`: List of hardware serial numbers for underlying iSCSI / SAN LUNs (e.g. `["SN-LUN-998877"]`).
  - `lun_count`: Count of underlying LUNs.
  - `logical_units`: Detailed SAN / iSCSI LUN records:
    - `id`: LUN identifier / SCSI WWID.
    - `serial`: Hardware serial number of the storage LUN / volume.
    - `vendor_id`: Storage array vendor (e.g. `"NETAPP"`, `"SYNOLOGY"`, `"DELL"`, `"QNAP"`).
    - `product_id`: Storage product model.
    - `size_gb`: Capacity of the LUN in GB.
    - `target`: iSCSI Target IQN.
    - `address`: Controller IP address or hostname.
    - `port`: Port (default 3260).
    - `portal`: iSCSI portal specification (`address:port,tag`).
    - `paths`: Active multipath count.
    - `volume_group_id`: LVM Volume Group UUID.
  - `storage_connections`: Active storage connection endpoints (NAS exports or iSCSI portals):
    - `address`: Storage controller IP or FQDN.
    - `path`: NFS export path (e.g. `/volume1/olvm_data`).
    - `target`: iSCSI Target IQN.
    - `nfs_version`: NFS protocol version (`"v3"`, `"v4"`, `"v4_1"`, `"v4_2"`).
    - `mount_options`: Active NFS mount options.
  - `space_health`: Storage domain capacity health and thin-provisioning overcommitment:
    - `status`: Health status (`"healthy"`, `"warning"`, `"critical"`, `"overcommitted"`).
    - `free_ratio`: Percentage of unallocated physical capacity remaining.
    - `overcommit_ratio`: Ratio of total provisioned virtual disk capacity to actual available storage space.
  - `io_stats`: Aggregated real-time storage domain I/O throughput:
    - `read_bytes_per_sec`: Domain read throughput in bytes/s.
    - `write_bytes_per_sec`: Domain write throughput in bytes/s.
    - `read_iops`: Domain read IOPS.
    - `write_iops`: Domain write IOPS.
  - `top_io_disks`: Top virtual disks ranked by current I/O activity on this domain.
  - `vms_list`: Complete list of virtual machines hosted on this storage domain (`[{"id": "...", "name": "..."}]`).

---


### 74. `ovirt_storage_domain_create_nfs`

Creates a new NFS Storage Domain initialized via a designated hypervisor host.

- **Inputs:**
  - `name` *(string, required)*: Unique name for the storage domain.
  - `host_name_or_id` *(string, required)*: Hypervisor host responsible for initializing metadata.
  - `address` *(string, required)*: NFS server IP or hostname (e.g. `192.0.2.20`).
  - `path` *(string, required)*: NFS export path (e.g. `/exports/data`).
  - `domain_type` *(string, optional, default: 'data')*: `data`, `iso`, or `export`.
  - `nfs_version` *(string, optional, default: 'auto')*: `auto`, `v3`, `v4`, `v4_1`, `v4_2`.
  - `description` *(string, optional)*: Description.
- **Outputs:** `StorageDomainResult`

---

### 75. `ovirt_storage_domain_attach`

Attaches a Storage Domain to a Data Center.

- **Inputs:**
  - `storage_domain_name_or_id` *(string, required)*: Storage domain name or UUID.
  - `data_center_name_or_id` *(string, required)*: Target Data Center name or UUID.
- **Outputs:** `StorageDomainResult`

---

### 76. `ovirt_storage_domain_activate`

Activates an attached Storage Domain in a Data Center.

- **Inputs:**
  - `storage_domain_name_or_id` *(string, required)*: Storage domain name or UUID.
  - `data_center_name_or_id` *(string, required)*: Data Center name or UUID.
- **Outputs:** `StorageDomainResult`

---

### 77. `ovirt_storage_domain_maintenance`

Moves an attached Storage Domain to maintenance mode in a Data Center (deactivate), preparing it for safe detachment.

- **Inputs:**
  - `storage_domain_name_or_id` *(string, required)*: Storage domain name or UUID.
  - `data_center_name_or_id` *(string, required)*: Data Center name or UUID.
- **Outputs:** `StorageDomainResult`

---

### 78. `ovirt_storage_domain_detach`

Detaches a Storage Domain from a Data Center (symmetric, reversible counterpart of `ovirt_storage_domain_attach`). Domain must first be in maintenance mode.

- **Inputs:**
  - `storage_domain_name_or_id` *(string, required)*: Storage domain name or UUID.
  - `data_center_name_or_id` *(string, required)*: Data Center name or UUID.
- **Outputs:** `StorageDomainResult`

---

### 79. `ovirt_storage_domain_delete`

Deletes or unregisters a Storage Domain from oVirt / OLVM. Protected by safe-mode confirmation (`confirm=True`). If the domain is currently attached to an active Data Center, deletion is blocked by pre-flight guards to protect data integrity.

- **Inputs:**
  - `name_or_id` *(string, required)*: Storage domain name or UUID.
  - `host_name_or_id` *(string, optional)*: Hypervisor host executing the deletion/format.
  - `format` *(bool, optional, default: False)*: Whether to wipe/format storage metadata.
  - `confirm` *(bool, optional, default: False)*: Confirmation flag required in safe-mode.
- **Outputs:** `StorageDomainResult`

---

### 80. `ovirt_template_list`

Lists all virtual machine templates and golden images in the virtualization environment, including the system Blank template, custom images, hardware specs (vCPU, RAM), and versioning.

- **Inputs:**
  - `search` *(string, optional)*: Filter query (e.g. `name=gold*`, `status=ok`).
- **Outputs:** `list[TemplateSummary]`

---

### 81. `ovirt_template_get`

Retrieves deep technical configuration and hardware profile of an oVirt / OLVM template, including attached disk references, NIC count, CPU topology, memory, and OS type.

- **Inputs:**
  - `name_or_id` *(string, required)*: Template name or UUID.
- **Outputs:** `TemplateDetail`

---

### 82. `ovirt_template_create_from_vm`

Creates a new reusable template / golden image from an existing virtual machine. The source virtual machine must be powered off (`down`) to snapshot disk images.

- **Inputs:**
  - `vm_name_or_id` *(string, required)*: Name or UUID of the source virtual machine.
  - `template_name` *(string, required)*: Name for the new template.
  - `description` *(string, optional)*: Optional descriptive text.
  - `wait` *(bool, optional, default: True)*: Whether to synchronously block until template provisioning finishes.
  - `timeout` *(int, optional, default: 300)*: Maximum wait time in seconds.
- **Outputs:** `TemplateResult`

---

### 83. `ovirt_template_delete`

Deletes an oVirt / OLVM template from the environment. Protected by safe-mode confirmation (`confirm=True`). The system Blank template is permanently protected from deletion by pre-flight guards.

- **Inputs:**
  - `name_or_id` *(string, required)*: Template name or UUID.
  - `confirm` *(bool, optional, default: False)*: Confirmation flag required in safe-mode.
  - `wait` *(bool, optional, default: True)*: Whether to synchronously block until removal completes.
  - `timeout` *(int, optional, default: 180)*: Maximum wait time in seconds.
- **Outputs:** `TemplateResult`

---

### 84. `ovirt_vm_export`

Exports a virtual machine to an Export Storage Domain or as an Open Virtualization Archive (OVA) on a hypervisor host.

> **Safe Mode Protection:** Exporting a VM locks images during transfer; requires `confirm=True` in Safe Mode.

- **Inputs:**
  - `vm_name_or_id` *(string, required)*: VM display name or UUID.
  - `storage_domain` *(string, optional)*: Target Export Storage Domain name or UUID.
  - `host` *(string, optional)*: Target host name or UUID (required for OVA export).
  - `directory` *(string, optional)*: Target host filesystem directory path for OVA export.
  - `filename` *(string, optional)*: Optional custom OVA filename (e.g. `'app.ova'`).
  - `discard_snapshots` *(bool, optional, default: false)*: Collapse and discard snapshot history during export.
  - `confirm` *(bool, optional, default: false)*: Safe-mode confirmation flag.
- **Outputs:** `VmExportResult`

---

### 85. `ovirt_vm_import`

Imports an existing virtual machine from an Export Storage Domain into a designated cluster and data storage domain.

> **Safe Mode Protection:** Importing a VM allocates storage images and provisions inventory; requires `confirm=True` in Safe Mode.

- **Inputs:**
  - `storage_domain` *(string, required)*: Source Export Storage Domain name or UUID.
  - `vm_name_or_id` *(string, required)*: VM display name or UUID as listed on the export domain.
  - `cluster` *(string, required)*: Target cluster name or UUID.
  - `target_storage_domain` *(string, optional)*: Target data storage domain for imported disks.
  - `confirm` *(bool, optional, default: false)*: Safe-mode confirmation flag.
- **Outputs:** `VmImportResult`

---

### 86. `ovirt_disk_export`

Exports a virtual disk to an Export Storage Domain for backup, archiving, or migration between environments.

> **Safe Mode Protection:** Exporting a disk locks the image during transfer; requires `confirm=True` in Safe Mode.

- **Inputs:**
  - `disk_name_or_id` *(string, required)*: Virtual disk name, alias, or UUID.
  - `storage_domain` *(string, required)*: Target Export Storage Domain name or UUID.
  - `confirm` *(bool, optional, default: false)*: Safe-mode confirmation flag.
- **Outputs:** `DiskOperationResult`

---

### 87. `ovirt_cluster_list`

Lists all virtualization clusters in the environment, reporting CPU architecture (`x86_64`, `ppc64le`), CPU model family (e.g. `'Intel SandyBridge'`, `'AMD EPYC'`), compatibility version, memory ballooning status, and HA capacity reservation.

- **Inputs:**
  - `search` *(string, optional)*: Optional search filter query (e.g. `'name=Prod*'`).
  - `data_center` *(string, optional)*: Filter by parent Data Center name or UUID.
- **Outputs:** `list[ClusterSummary]`
  - `id`: Cluster UUID.
  - `name`: Cluster display name.
  - `data_center_name`: Parent Data Center name.
  - `cpu_type`: CPU model family.
  - `cpu_architecture`: CPU architecture.
  - `compatibility_version`: Engine cluster compatibility level.
  - `ballooning_enabled`: Whether memory ballooning is active.
  - `ha_reservation`: Whether HA capacity reservation is active.

---

### 88. `ovirt_cluster_get`

Retrieves deep technical configuration and capability profile of a virtualization cluster, including VM live migration settings, workload scheduling policies, memory overcommit allowance percentage, FIPS cryptographic mode, default BIOS/chipset type (`i440fx_sea_bios`, `q35_secure_boot`), and fencing policies.

- **Inputs:**
  - `name_or_id` *(string, required)*: Cluster display name or UUID.
- **Outputs:** `ClusterDetail`
  - `memory_overcommit_percent`: Memory overcommit limit %.
  - `fips_mode`: FIPS compliance state (`"enabled"`, `"disabled"`).
  - `bios_type`: Default VM BIOS type (`"i440fx_sea_bios"`, `"q35_secure_boot"`, `"q35_ovmf"`).
  - `threads_as_cores`: SMT/HyperThreading topology mode.
  - `migration`: Detailed VM Live Migration policy and convergence parameters:
    - `auto_converge`: Auto-convergence throttling (`"true"`, `"false"`, `"inherit"`).
    - `compressed`: Memory page compression during live migration (`"true"`, `"false"`, `"inherit"`).
    - `encrypted`: Migration TLS encryption policy (`"true"`, `"false"`, `"inherit"`).
    - `bandwidth_assignment_method`: Bandwidth mode (`"auto"`, `"hypervisor_default"`, `"custom"`).
    - `bandwidth_custom_value`: Custom bandwidth limit in Mbps.
    - `parallel_migrations_policy`: Parallel migration concurrency (`"auto"`, `"auto_parallel"`, `"custom"`, `"disabled"`).
    - `custom_parallel_migrations`: Maximum concurrent parallel migrations per host.
    - `policy_name`: Migration convergence policy name (e.g. `"Minimal downtime"`, `"Post-copy migration"`, `"Suspend workload if needed"`, `"Legacy"`).
  - `scheduling_policy`: Cluster workload placement and scheduling algorithm details:
    - `id`: Scheduling policy UUID.
    - `name`: Policy display name (e.g. `"evenly_distributed"`, `"power_saving"`, `"cluster_maintenance"`, `"vm_to_host_affinity"`).
    - `description`: Human-readable policy description.
    - `properties`: Algorithmic threshold parameters (e.g. `HighUtilization`, `LowUtilization`, `CpuOverCommitDurationMinutes`).
  - `custom_scheduling_policy_properties`: Custom cluster scheduling properties.
  - `fencing_policy`: Host power fencing and safety bypass rules:
    - `enabled`: Whether host fencing is enabled.
    - `skip_if_connectivity_broken`: Skip fencing if network/storage broken.
    - `skip_if_sd_active`: Skip fencing if storage domain heartbeats active.
  - `management_network_name`: Name of cluster management network (e.g. `"ovirtmgmt"`).
  - `firewall_type`: Host firewall management (`"iptables"`, `"nftables"`).
  - `serial_number_policy`: VM BIOS serial generation policy (`"host"`, `"vm"`, `"custom"`).
  - `error_handling`: Error strategy upon deployment failures (`"migrate_check"`, `"do_not_migrate"`).
  - `ksm_enabled`: Whether KSM memory deduplication is active.
  - `comment`: Administrator comment.

---

### 89. `ovirt_cluster_update`

Updates configuration, live migration convergence parameters, scheduling policy, scheduling policy threshold properties, memory ballooning, HA reservation, KSM de-duplication, memory overcommit ratio, switch backend, MAC pool, fencing rules, and metadata for an existing virtualization cluster.

> [!NOTE]
> Operational settings (live migration policies, scheduling policies, custom threshold properties, fencing rules, administrator comments, and descriptions) are applied online dynamically without requiring cluster or host maintenance mode.

- **Inputs:**
  - `name_or_id` *(string, required)*: Cluster display name or UUID.
  - `name` *(string, optional)*: Optional new display name for the cluster.
  - `description` *(string, optional)*: Optional descriptive summary.
  - `comment` *(string, optional)*: Optional administrative comment.
  - `cpu_type` *(string, optional)*: CPU model family override.
  - `compatibility_version` *(string, optional)*: Target cluster compatibility version (e.g. `"4.7"`).
  - `migration_auto_converge` *(string, optional)*: VM live migration auto-converge throttling (`"true"`, `"false"`, `"inherit"`).
  - `migration_compressed` *(string, optional)*: Memory page compression during live migration (`"true"`, `"false"`, `"inherit"`).
  - `migration_encrypted` *(string, optional)*: Migration TLS encryption policy (`"true"`, `"false"`, `"inherit"`).
  - `migration_bandwidth_method` *(string, optional)*: Bandwidth limit mode (`"auto"`, `"hypervisor_default"`, `"custom"`).
  - `migration_bandwidth_custom_value` *(integer, optional)*: Custom bandwidth limit in Mbps when bandwidth method is custom.
  - `migration_parallel_policy` *(string, optional)*: Parallel live migration concurrency (`"auto"`, `"auto_parallel"`, `"custom"`, `"disabled"`, `"inherit"`).
  - `migration_custom_parallel` *(integer, optional)*: Maximum concurrent parallel migrations per host.
  - `migration_policy_id` *(string, optional)*: UUID of migration convergence policy.
  - `scheduling_policy_id` *(string, optional)*: UUID of workload placement scheduling policy.
  - `scheduling_policy_name` *(string, optional)*: Name of scheduling policy (e.g. `"evenly_distributed"`, `"power_saving"`). Automatically resolved to UUID.
  - `scheduling_policy_properties` *(dict[str, str], optional)*: Custom threshold key-value properties for the scheduling policy. Automatically normalized and validated against official oVirt / OLVM engine rules:
    - `HighUtilization`: High CPU load threshold percentage (**50–99%**, default: 80). Values below 50% or above 99% are rejected.
    - `LowUtilization`: Low CPU load threshold percentage (**0–49%**, default: 20, must be strictly lower than HighUtilization).
    - `CpuOverCommitDurationMinutes`: Duration in minutes (**>= 1 minute**, default: 2) a host must continuously breach threshold before triggering VM migration.
    - `VCpuToPhysicalCpuRatio`: Maximum ratio of vCPUs to physical CPU cores (**0.0 to 2.9**, or 0 for unlimited). **This is a decimal ratio, NOT a percentage** (e.g. `1.5` or `2.0`).
    - `MinFreeMemoryForUnderUtilized`: Free RAM in MB required on under-utilized host (**>= 1 MB**).
    - `MaxFreeMemoryForOverUtilized`: Free RAM in MB threshold for over-utilized host (**>= 1 MB**).
    - `HostsInReserve`: Number of reserve hosts to keep awake during power-saving (**>= 0**).
    - `EnableAutomaticHostPowerManagement`: Auto power-management flag (`"true"` / `"false"`).
    - `HeSparesCount`: Spare host count reserved for Hosted Engine failover (**>= 0**).
    - `HighVmCount`: VM count threshold in VM-based even distribution (**>= 0**).
    - `MigrationThreshold`: VM count difference threshold triggering live migration (**>= 2**).
    - `SpmVmGrace`: VM count capacity deduction for the SPM host (**>= 0**).
  - `ballooning_enabled` *(boolean, optional)*: Enable memory ballooning optimization for the cluster.
  - `ha_reservation` *(boolean, optional)*: Enforce High Availability spare host capacity reservation.
  - `ksm_enabled` *(boolean, optional)*: Enable Kernel Samepage Merging (KSM) memory de-duplication.
  - `memory_overcommit_percent` *(integer, optional)*: Memory overcommit ratio percentage (e.g. 100, 150, 200).
  - `error_handling` *(string, optional)*: VM error handling policy on host failure (`"migrate"`, `"do_not_migrate"`, `"migrate_highly_available"`).
  - `switch_type` *(string, optional)*: Virtual switch backend (`"legacy"` / `"linux_bridge"`, `"ovs"`).
  - `mac_pool_id` *(string, optional)*: MAC address pool UUID assigned to cluster.
  - `fencing_enabled` *(boolean, optional)*: Whether host IPMI/power fencing is enabled for the cluster.
  - `skip_fencing_if_connectivity_broken` *(boolean, optional)*: Skip fencing if host network/storage connectivity is severed.
  - `skip_fencing_if_sd_active` *(boolean, optional)*: Skip fencing if storage domain heartbeats are active.
  - `firewall_type` *(string, optional)*: Host firewall manager type (`"firewalld"`, `"iptables"`).
- **Outputs:** `ClusterDetail`

---

### 90. `ovirt_datacenter_list`

Lists all Data Centers in the virtualization environment, including status (`up`, `uninitialized`), storage type (`shared`, `local`), compatibility version, and quota mode.

- **Inputs:**
  - `search` *(string, optional)*: Filter query (e.g. `status=up`, `name=Home*`).
- **Outputs:** `list[DataCenterSummary]`

---

### 91. `ovirt_datacenter_get`

Retrieves complete technical specification of a Data Center, including attached clusters, attached Storage Domains, and defined logical networks.

- **Inputs:**
  - `name_or_id` *(string, required)*: Data Center name or UUID.
- **Outputs:** `DataCenterDetail`

---

### 92. `ovirt_quota_list`

Lists resource quotas defined across Data Centers or filtered by a specific Data Center.

- **Inputs:**
  - `data_center` *(string, optional)*: Data Center name or UUID filter.
- **Outputs:** `list[QuotaSummary]`

---

### 93. `ovirt_quota_get`

Retrieves detailed compute and storage limitations defined by a quota, including vCPU limits, memory limits, and storage domain space ceilings.

- **Inputs:**
  - `name_or_id` *(string, required)*: Quota name or UUID.
  - `data_center` *(string, optional)*: Data Center name or UUID scoping the search.
- **Outputs:** `QuotaDetail`

---

### 94. `ovirt_quota_create`

Creates a new resource quota under a designated Data Center.

- **Inputs:**
  - `name` *(string, required)*: Name for the new quota.
  - `data_center` *(string, required)*: Name or UUID of the parent Data Center.
  - `description` *(string, optional)*: Optional descriptive notes.
- **Outputs:** `QuotaResult`

---

### 95. `ovirt_quota_delete`

Deletes a resource quota from a Data Center. Protected by safe-mode confirmation (`confirm=True`). The system Default quota is protected by pre-flight guards.

- **Inputs:**
  - `name_or_id` *(string, required)*: Quota name or UUID.
  - `data_center` *(string, required)*: Name or UUID of the parent Data Center.
  - `confirm` *(bool, optional, default: False)*: Confirmation flag required in safe-mode.
- **Outputs:** `QuotaResult`

---

### 96. `ovirt_network_list`

Lists logical networks across Data Centers or filtered by Data Center, including 802.1Q VLAN encapsulation tag, MTU, and status.

- **Inputs:**
  - `data_center` *(string, optional)*: Data Center name or UUID filter.
- **Outputs:** `list[LogicalNetworkSummary]`

---

### 97. `ovirt_network_get`

Retrieves deep technical configuration and operational details of a specific logical network, including MTU size, 802.1Q VLAN tagging, Spanning Tree Protocol (STP), port isolation, assigned network usages (`vm`, `management`, `display`), and attached vNIC profiles.

- **Inputs:**
  - `name_or_id` *(string, required)*: Logical network display name or UUID.
  - `data_center` *(string, optional)*: Parent Data Center name or UUID scoping the search.
- **Outputs:** `LogicalNetworkDetail`
  - `id`: Logical network UUID.
  - `name`: Network name (e.g. `'ovirtmgmt'`).
  - `data_center_id`: Parent Data Center UUID.
  - `vlan_id`: 802.1Q VLAN tag ID if configured.
  - `mtu`: MTU payload size.
  - `stp`: Whether Spanning Tree Protocol is enabled.
  - `port_isolation`: Whether port isolation is enforced.
  - `usages`: List of active usages (`vm`, `management`, `display`).
  - `vnic_profiles`: List of profiles attached to this logical network.

---

### 98. `ovirt_network_create`

Creates a new logical network in a Data Center with optional VLAN tagging and custom MTU (e.g. jumbo frames).

- **Inputs:**
  - `name` *(string, required)*: Name for the logical network.
  - `data_center` *(string, required)*: Name or UUID of the parent Data Center.
  - `vlan_id` *(int, optional)*: Optional 802.1Q VLAN encapsulation tag (1-4094).
  - `mtu` *(int, optional)*: Optional MTU payload size (e.g. 1500, 9000).
  - `description` *(string, optional)*: Optional descriptive notes.
- **Outputs:** `LogicalNetworkResult`

---

### 99. `ovirt_network_delete`

Deletes a logical network from a Data Center. Protected by safe-mode confirmation (`confirm=True`). The default management network `ovirtmgmt` is permanently protected from deletion.

- **Inputs:**
  - `name_or_id` *(string, required)*: Network name or UUID.
  - `data_center` *(string, optional)*: Data Center name or UUID scoping the search.
  - `confirm` *(bool, optional, default: False)*: Confirmation flag required in safe-mode.
- **Outputs:** `LogicalNetworkResult`

---

### 100. `ovirt_tag_list`

Lists hierarchical inventory tags in the oVirt / OLVM virtualization environment, including tag UUID, display name, description, and parent link.

- **Inputs:**
  - `search` *(string, optional)*: Optional search query.
- **Outputs:** `list[TagSummary]`

---

### 101. `ovirt_tag_create`

Creates a new inventory tag in oVirt / OLVM with optional parent hierarchical nesting.

- **Inputs:**
  - `name` *(string, required)*: Name for the new tag.
  - `description` *(string, optional)*: Optional descriptive text.
  - `parent` *(string, optional)*: Optional parent tag name or UUID for hierarchical nesting.
- **Outputs:** `TagResult`

---

### 102. `ovirt_tag_delete`

Deletes an inventory tag from oVirt / OLVM. Protected by safe-mode confirmation (`confirm=True`). The system root tag is protected from removal.

- **Inputs:**
  - `name_or_id` *(string, required)*: Tag name or UUID.
  - `confirm` *(bool, optional, default: False)*: Confirmation flag required in safe-mode.
- **Outputs:** `TagResult`

---

### 103. `ovirt_vm_tag_assign`

Assigns an inventory tag to a virtual machine.

- **Inputs:**
  - `vm_name_or_id` *(string, required)*: Virtual machine name or UUID.
  - `tag_name_or_id` *(string, required)*: Tag name or UUID.
- **Outputs:** `TagAssignmentResult`

---

### 104. `ovirt_vm_tag_unassign`

Unassigns an inventory tag from a virtual machine.

- **Inputs:**
  - `vm_name_or_id` *(string, required)*: Virtual machine name or UUID.
  - `tag_name_or_id` *(string, required)*: Tag name or UUID.
- **Outputs:** `TagAssignmentResult`

---

### 105. `ovirt_host_tag_assign`

Assigns an inventory tag to a hypervisor host.

- **Inputs:**
  - `host_name_or_id` *(string, required)*: Hypervisor host name or UUID.
  - `tag_name_or_id` *(string, required)*: Tag name or UUID.
- **Outputs:** `TagAssignmentResult`

---

### 106. `ovirt_host_tag_unassign`

Unassigns an inventory tag from a hypervisor host.

- **Inputs:**
  - `host_name_or_id` *(string, required)*: Hypervisor host name or UUID.
  - `tag_name_or_id` *(string, required)*: Tag name or UUID.
- **Outputs:** `TagAssignmentResult`

---

### 107. `ovirt_user_tag_list`

Lists inventory tags assigned to an oVirt / OLVM user.

- **Inputs:**
  - `user_name_or_id` *(string, required)*: Username or UUID of the user.
- **Outputs:** `list[TagSummary]`

---

### 108. `ovirt_user_tag_assign`

Assigns an inventory tag to an oVirt / OLVM user.

- **Inputs:**
  - `user_name_or_id` *(string, required)*: Username or UUID of the user.
  - `tag_name_or_id` *(string, required)*: Name or UUID of the inventory tag to assign.
- **Outputs:** `TagAssignmentResult`

---

### 109. `ovirt_user_tag_unassign`

Unassigns an inventory tag from an oVirt / OLVM user.

- **Inputs:**
  - `user_name_or_id` *(string, required)*: Username or UUID of the user.
  - `tag_name_or_id` *(string, required)*: Name or UUID of the inventory tag to unassign.
- **Outputs:** `TagAssignmentResult`

---

---

### 110. `ovirt_host_bond_create`

Creates a bonded network interface on a hypervisor host combining 2 or more physical interfaces. Supports active-backup, 802.3ad (LACP), balance-rr, and custom bond modes.

- **Inputs:**
  - `host_name_or_id` *(string, required)*: Hypervisor host name or UUID.
  - `bond_name` *(string, required)*: Name for the bond device (e.g. `bond0`).
  - `slaves` *(list[string], required)*: Physical NIC slave names (e.g. `['eth1', 'eth2']`).
  - `mode` *(string, optional, default: 'active-backup')*: Bonding mode policy.
- **Outputs:** `HostBondResult`

---

### 111. `ovirt_host_bond_delete`

Deletes a network bond interface from a hypervisor host, releasing slave interfaces back to standalone mode. Protected by safe-mode confirmation (`confirm=True`).

- **Inputs:**
  - `host_name_or_id` *(string, required)*: Hypervisor host name or UUID.
  - `bond_name` *(string, required)*: Name of the bond to dismantle.
  - `confirm` *(bool, optional, default: False)*: Confirmation flag required in safe-mode.
- **Outputs:** `HostBondResult`

---

---

### 112. `ovirt_system_events`

Retrieves global audit log events, errors, warnings, alerts, and operational messages across the entire virtualization environment (hosts, VMs, storage domains, clusters). Supports filtering by severity level (`'alert'`, `'error'`, `'warning'`, `'normal'`), custom search queries, and pagination with `max_events` and `from_event_id`. Automatically correlates entities with their unique UUIDs and names for tracing across telemetry tools.

- **Inputs:**
  - `max_events` *(int, optional, default: 50)*: Maximum number of events to return (1 to 500).
  - `severity` *(string, optional)*: Filter by severity level (`'normal'`, `'warning'`, `'error'`, `'alert'`).
  - `search` *(string, optional)*: Custom oVirt search expression (e.g. `'type = ...'`, keywords, or entity filters).
  - `from_event_id` *(int, optional)*: Sequence event ID to fetch events starting after this event.
- **Outputs:** `list[SystemEvent]`
  - `id`: Unique event sequence ID.
  - `code`: Internal numeric event code.
  - `severity`: Severity level (`normal`, `warning`, `error`, `alert`).
  - `time`: Timestamp when the event occurred in ISO format.
  - `description`: Human-readable audit message or diagnostic explanation.
  - `vm_id`: Affected virtual machine UUID, if applicable.
  - `vm_name`: Affected virtual machine name, if applicable.
  - `host_id`: Affected hypervisor host UUID, if applicable.
  - `host_name`: Affected hypervisor host name, if applicable.
  - `cluster_id`: Affected cluster UUID, if applicable.
  - `cluster_name`: Affected cluster name, if applicable.
  - `storage_domain_id`: Affected storage domain UUID, if applicable.
  - `storage_domain_name`: Affected storage domain name, if applicable.
  - `user_name`: Username who initiated or triggered the action, if applicable.
  - `correlation_id`: Operation tracking correlation identifier.

**Example Output:**
```json
[
  {
    "id": "3904",
    "code": 30,
    "severity": "normal",
    "time": "2026-11-19 10:34:10.135000+00:00",
    "description": "User admin@internal logged in from 192.0.2.20.",
    "vm_id": null,
    "vm_name": null,
    "host_id": null,
    "host_name": null,
    "cluster_id": null,
    "cluster_name": null,
    "storage_domain_id": null,
    "storage_domain_name": null,
    "user_name": "admin@internal",
    "correlation_id": null
  },
  {
    "id": "3903",
    "code": 9920,
    "severity": "alert",
    "time": "2026-11-19 07:04:40.561000+00:00",
    "description": "Storage domain ISO_DOMAIN is low on disk space.",
    "vm_id": null,
    "vm_name": null,
    "host_id": null,
    "host_name": null,
    "cluster_id": null,
    "cluster_name": null,
    "storage_domain_id": "7bf3b934-7221-4f11-b0db-1481b7e6ee4e",
    "storage_domain_name": "ISO_DOMAIN",
    "user_name": null,
    "correlation_id": null
  }
]
```

---


### 113. `ovirt_user_list`

Lists user accounts registered in oVirt / OLVM across all authorization domains (e.g. `internal-authz`, Active Directory, LDAP, Keycloak). Supports filtering via standard oVirt search query expressions and pagination limits.

- **Inputs:**
  - `search` *(string, optional)*: oVirt search query expression (e.g. `'usrname = admin*'`).
  - `max_results` *(int, optional, default: 100)*: Maximum number of users to retrieve.
- **Outputs:** `list[UserSummary]`
  - `id`: Unique UUID of the user.
  - `name`: Display name or username.
  - `user_name`: Full username including realm / domain (e.g. `'admin@internal-authz'`).
  - `principal`: Principal username without realm (e.g. `'admin'`).
  - `domain_name`: Authorization domain name (e.g. `'internal-authz'`).
  - `email`: User email address, if configured.
  - `department`: Department name, if configured.
  - `logged_in`: Whether the user is currently authenticated and active.

**Example Output:**
```json
[
  {
    "id": "05ff7a22-d131-11f0-a587-00505691ee8b",
    "name": "admin",
    "user_name": "admin@internal-authz",
    "principal": "admin",
    "domain_name": "internal-authz",
    "email": "admin@example.com",
    "department": null,
    "logged_in": true
  }
]
```

---

### 114. `ovirt_user_get`

Retrieves comprehensive account information for a specific user, including assigned authorization roles and total discrete permission grants count.

- **Inputs:**
  - `name_or_id` *(string, required)*: Username (e.g. `'admin@internal-authz'`) or user UUID.
- **Outputs:** `UserDetail` (inherits from `UserSummary`)
  - `roles`: List of authorization role names assigned to this user (e.g. `['SuperUser', 'UserProfileEditor']`).
  - `permissions_count`: Total number of discrete permission grants for this user.

**Example Output:**
```json
{
  "id": "05ff7a22-d131-11f0-a587-00505691ee8b",
  "name": "admin",
  "user_name": "admin@internal-authz",
  "principal": "admin",
  "domain_name": "internal-authz",
  "email": "admin@example.com",
  "department": null,
  "logged_in": true,
  "roles": ["SuperUser", "UserProfileEditor"],
  "permissions_count": 19
}
```

---

### 115. `ovirt_user_add`

Imports and registers a user from an external or internal authorization provider / directory service (e.g. `internal-authz`, LDAP, Active Directory, Keycloak) into the virtualization engine.

> **Enterprise Best Practice:** Use this tool to provision dedicated, least-privilege MCP service accounts (e.g. `'mcp-service@internal-authz'`) rather than operating under unrestricted root administrator credentials.

- **Inputs:**
  - `user_name` *(string, required)*: Username in the authorization directory (e.g. `'mcp-service'` or `'mcp-service@internal-authz'`).
  - `domain` *(string, required)*: Authorization domain or realm name (e.g. `'internal-authz'`).
  - `principal` *(string, optional)*: Principal username without realm for Active Directory / UPN compatibility.
- **Outputs:** `UserResult`
  - `success`: `true` if imported successfully.
  - `action`: `"add"`.
  - `user_id`: UUID assigned to the registered user.
  - `user_name`: Full normalized username.
  - `message`: Outcome description.

**Example Output:**
```json
{
  "success": true,
  "action": "add",
  "user_id": "7a3e8110-3841-4cfa-9311-53e34b12aa01",
  "user_name": "mcp-service@internal-authz",
  "message": "User 'mcp-service@internal-authz' successfully registered into oVirt from domain 'internal-authz'."
}
```

---

### 116. `ovirt_user_delete`

De-registers and removes a user account from the oVirt / OLVM virtualization engine.

> **Safety & Lockout Guards:**
> 1. **Safe Mode Enforcement:** Requires `confirm=True` when `MCP_SAFE_MODE=true`.
> 2. **Lockout Protection:** Deleting primary administrator accounts (`admin@*`) is strictly blocked to prevent operator lockout from the virtualization management engine.

- **Inputs:**
  - `name_or_id` *(string, required)*: Username or UUID of the user account to remove.
  - `confirm` *(bool, optional, default: false)*: Explicit confirmation required in Safe Mode.
- **Outputs:** `UserResult`
  - `success`: `true` if removed.
  - `action`: `"delete"`.
  - `user_id`: UUID of the deleted user.
  - `user_name`: Full username.
  - `message`: Outcome description.

**Example Output:**
```json
{
  "success": true,
  "action": "delete",
  "user_id": "7a3e8110-3841-4cfa-9311-53e34b12aa01",
  "user_name": "temp-user@internal-authz",
  "message": "User 'temp-user@internal-authz' successfully removed from oVirt engine."
}
```

---

### 117. `ovirt_role_list`

Lists authorization roles defined in the system (e.g. `SuperUser`, `DataCenterAdmin`, `ClusterAdmin`, `UserRole`, `PowerUserRole`). Allows filtering for administrative roles only or standard user roles only.

- **Inputs:**
  - `administrative` *(bool, optional)*: When `true`, returns only administrative roles; when `false`, returns only user roles; when omitted, returns all roles.
- **Outputs:** `list[RoleSummary]`
  - `id`: Role UUID.
  - `name`: Role name.
  - `description`: Human-readable summary of permissions.
  - `administrative`: `true` if administrative privilege.
  - `mutable`: Whether role permits can be modified in engine.

**Example Output:**
```json
[
  {
    "id": "00000000-0000-0000-0000-000000000001",
    "name": "SuperUser",
    "description": "Roles management administrator",
    "administrative": true,
    "mutable": false
  },
  {
    "id": "00000000-0000-0000-0001-000000000001",
    "name": "UserRole",
    "description": "User Role",
    "administrative": false,
    "mutable": false
  }
]
```

---

### 118. `ovirt_role_add`

Creates a new custom authorization role in oVirt / OLVM with a granular list of administrative or user permits. Enables enterprise governance and least-privilege security scoping for automation and AI agents.

- **Inputs:**
  - `name` *(string, required)*: Unique name for the custom role.
  - `permits` *(list[string], required)*: List of permit names to assign to the role (e.g. `["create_vm", "edit_vm_properties", "change_vm_cd"]`).
  - `administrative` *(bool, optional, default: false)*: Whether this is an administrative role or a regular user role.
  - `description` *(string, optional)*: Optional descriptive summary of the role.
  - `confirm` *(bool, optional, default: false)*: Safe-mode confirmation flag.
- **Outputs:** `RoleResult`
  - `success`: `true` if role was created.
  - `action`: `"create"`.
  - `role_id`: UUID of the newly created role.
  - `role_name`: Name of the role.
  - `message`: Outcome description.

---

### 119. `ovirt_role_delete`

Deletes a custom authorization role from oVirt / OLVM. Built-in system roles (e.g., `SuperUser`, `UserRole`, `PowerUserRole`, `ClusterAdmin`, `DataCenterAdmin`) are permanently protected and immutable.

> **Safe Mode Protection:** Deleting an authorization role modifies system access control and requires `confirm=True` in Safe Mode.

- **Inputs:**
  - `name_or_id` *(string, required)*: Role name or UUID to delete.
  - `confirm` *(bool, optional, default: false)*: Confirmation flag required in Safe Mode.
- **Outputs:** `RoleResult`
  - `success`: `true` if role was deleted.
  - `action`: `"delete"`.
  - `role_id`: UUID of deleted role.
  - `role_name`: Name of deleted role.
  - `message`: Outcome description.

---

### 120. `ovirt_permission_list`

Lists authorization permission grants across the virtualization environment. Supports filtering by specific target user or role to inspect the current privilege topology.

- **Inputs:**
  - `user_name_or_id` *(string, optional)*: Filter permissions assigned to a specific user.
  - `role_name_or_id` *(string, optional)*: Filter permissions for a specific role.
- **Outputs:** `list[PermissionSummary]`
  - `id`: Permission grant UUID.
  - `user_id`: Target user UUID.
  - `user_name`: Target user name.
  - `role_id`: Role UUID.
  - `role_name`: Role name.
  - `target_type`: Target entity type (`system`, `data_center`, `cluster`, `vm`, `storage_domain`).
  - `target_id`: Target entity UUID (null for system-wide).
  - `target_name`: Target entity display name (null for system-wide).

**Example Output:**
```json
[
  {
    "id": "583901b2-1029-4d22-94ea-62881234abcd",
    "user_id": "05ff7a22-d131-11f0-a587-00505691ee8b",
    "user_name": "admin@internal-authz",
    "role_id": "00000000-0000-0000-0000-000000000001",
    "role_name": "SuperUser",
    "target_type": "system",
    "target_id": null,
    "target_name": null
  }
]
```

---

### 121. `ovirt_permission_add`

Grants an authorization role to a user on a target entity or system-wide.

> **Enterprise Security Matrix:** Granting high-privilege administrative roles (`SuperUser`, `DataCenterAdmin`, `ClusterAdmin`) modifies the hypervisor security posture and requires `confirm=True` in Safe Mode.

- **Inputs:**
  - `user_name_or_id` *(string, required)*: Username or UUID of the recipient user.
  - `role_name_or_id` *(string, required)*: Role name (e.g. `'PowerUserRole'`, `'UserRole'`, `'SuperUser'`) or UUID.
  - `target_type` *(string, optional, default: 'system')*: Target entity type: `'system'`, `'data_center'`, `'cluster'`, `'vm'`, or `'storage_domain'`.
  - `target_name_or_id` *(string, optional)*: Target entity name or UUID (required when `target_type != 'system'`).
  - `confirm` *(bool, optional, default: false)*: Confirmation flag required in Safe Mode when assigning administrative roles.
- **Outputs:** `PermissionResult`
  - `success`: `true` if granted.
  - `action`: `"add"`.
  - `permission_id`: UUID of the newly granted permission.
  - `user_name`: Target username.
  - `role_name`: Granted role name.
  - `target_type`: Entity type.
  - `target_name`: Target entity name.
  - `message`: Outcome description.

**Example Output:**
```json
{
  "success": true,
  "action": "add",
  "permission_id": "bb401290-7819-4821-b012-990011223344",
  "user_name": "mcp-service@internal-authz",
  "role_name": "PowerUserRole",
  "target_type": "vm",
  "target_name": "testvm001",
  "message": "Role 'PowerUserRole' successfully granted to user 'mcp-service@internal-authz' on vm 'testvm001'."
}
```

---

### 122. `ovirt_permission_remove`

Revokes and removes an authorization permission grant from oVirt / OLVM by its permission UUID.

> **Safe Mode Protection:** Revoking permissions is a destructive security action and requires `confirm=True` in Safe Mode.

- **Inputs:**
  - `permission_id` *(string, required)*: UUID of the permission grant to revoke.
  - `confirm` *(bool, optional, default: false)*: Confirmation flag required in Safe Mode.
- **Outputs:** `PermissionResult`
  - `success`: `true` if revoked.
  - `action`: `"remove"`.
  - `permission_id`: Revoked permission UUID.
  - `user_name`: Username affected.
  - `role_name`: Revoked role name.
  - `message`: Outcome description.

**Example Output:**
```json
{
  "success": true,
  "action": "remove",
  "permission_id": "bb401290-7819-4821-b012-990011223344",
  "user_name": "mcp-service@internal-authz",
  "role_name": "PowerUserRole",
  "target_type": "unknown",
  "target_name": null,
  "message": "Permission grant 'bb401290-7819-4821-b012-990011223344' (role: 'PowerUserRole', user: 'mcp-service@internal-authz') successfully revoked."
}
```

---

### 123. `ovirt_vm_pool_list`

Lists all Virtual Machine Pools (VDI, on-demand developer pools) in the environment, reporting pool name, cluster, template, capacity, pre-started VMs, max VMs per user, and allocation status.

- **Inputs:**
  - `search` *(string, optional)*: Search filter query.
- **Outputs:** `list[VmPoolSummary]`
  - `id`: Pool UUID.
  - `name`: Pool display name.
  - `cluster_name`: Parent cluster name.
  - `template_name`: Base template name.
  - `size`: Total number of VMs configured in the pool.
  - `prestarted_vms`: Number of hot standby VMs kept powered on.
  - `max_user_vms`: Maximum number of VMs a single user may allocate simultaneously.
  - `type`: Pool type (`"automatic"` or `"manual"`).
  - `stateful`: Whether VM changes persist across allocations.

---

### 124. `ovirt_vm_pool_get`

Retrieves deep technical configuration of a VM Pool, including a full inventory of all member virtual machines, their power states, and runtime user allocations.

- **Inputs:**
  - `name_or_id` *(string, required)*: VM Pool name or UUID.
- **Outputs:** `VmPoolDetail`
  - `vms`: List of all member virtual machines and their current states.
  - `allocated_vms_count`: Number of VMs currently acquired by users.

---

### 125. `ovirt_vm_pool_create`

Creates a new Virtual Machine Pool based on a designated cluster and template.

> **Safe Mode Protection:** Creating a VM pool provisions multiple VM instances and storage images; requires `confirm=True` in Safe Mode.

- **Inputs:**
  - `name` *(string, required)*: Name for the VM Pool.
  - `cluster` *(string, required)*: Cluster name or UUID.
  - `template` *(string, required)*: Base template name or UUID.
  - `size` *(int, optional, default: 1)*: Total number of VMs in the pool.
  - `prestarted_vms` *(int, optional, default: 0)*: Number of standby running VMs.
  - `max_user_vms` *(int, optional, default: 1)*: Allocation ceiling per user.
  - `description` *(string, optional)*: Optional description.
  - `type` *(string, optional, default: "automatic")*: Pool type (`"automatic"` or `"manual"`).
  - `stateful` *(bool, optional, default: false)*: Whether member VMs retain state on logout.
  - `confirm` *(bool, optional, default: false)*: Safe-mode confirmation flag.
- **Outputs:** `VmPoolResult`

---

### 126. `ovirt_vm_pool_update`

Modifies runtime and capacity parameters of an existing Virtual Machine Pool (e.g. scaling up pool size, adjusting pre-started instances).

- **Inputs:**
  - `name_or_id` *(string, required)*: VM Pool name or UUID.
  - `size` *(int, optional)*: New total pool size.
  - `prestarted_vms` *(int, optional)*: New number of pre-started VMs.
  - `max_user_vms` *(int, optional)*: New user allocation limit.
  - `description` *(string, optional)*: New description.
  - `confirm` *(bool, optional, default: false)*: Safe-mode confirmation flag.
- **Outputs:** `VmPoolResult`

---

### 127. `ovirt_vm_pool_delete`

Deletes a Virtual Machine Pool and cleans up unallocated pool-managed virtual machines.

> **Safe Mode Protection:** Deleting a VM pool destroys pool definitions and member instances; requires `confirm=True` in Safe Mode.

- **Inputs:**
  - `name_or_id` *(string, required)*: VM Pool name or UUID to delete.
  - `confirm` *(bool, optional, default: false)*: Safe-mode confirmation flag.
- **Outputs:** `VmPoolResult`

---

### 128. `ovirt_vm_pool_allocate_vm`

Acquires and allocates an available virtual machine from a VM Pool for the requesting user or caller. If a pre-started VM is ready, it is immediately assigned; otherwise, a member VM is started on-demand.

- **Inputs:**
  - `name_or_id` *(string, required)*: VM Pool name or UUID.
- **Outputs:** `VmPoolResult`
  - `vm_id`: UUID of the allocated virtual machine.
  - `vm_name`: Name of the allocated virtual machine.

---

### 129. `ovirt_vm_checkpoint_list`

Lists all Changed Block Tracking (CBT) incremental checkpoints for a virtual machine, reporting checkpoint UUIDs, parent checkpoint linkage in the backup chain, creation timestamps, and tracked disk devices.

- **Inputs:**
  - `vm_name_or_id` *(string, required)*: Virtual machine display name or UUID.
- **Outputs:** `list[VmCheckpointInfo]`
  - `id`: Checkpoint UUID.
  - `vm_id`: VM UUID.
  - `vm_name`: VM name.
  - `parent_id`: Parent checkpoint UUID if part of an incremental chain.
  - `creation_date`: ISO timestamp when checkpoint was recorded.
  - `disk_ids`: List of virtual disk UUIDs tracked by this checkpoint bitmap.

---

### 130. `ovirt_vm_checkpoint_get`

Retrieves detailed technical information for a specific CBT checkpoint on a virtual machine.

- **Inputs:**
  - `vm_name_or_id` *(string, required)*: VM name or UUID.
  - `checkpoint_id` *(string, required)*: Checkpoint UUID.
- **Outputs:** `VmCheckpointInfo`

---

### 131. `ovirt_vm_checkpoint_delete`

Deletes a CBT checkpoint from a virtual machine and cleans up the associated QEMU block dirty tracking bitmaps.

> **Safe Mode Protection:** Deleting a checkpoint disrupts the incremental backup chain; requires `confirm=True` in Safe Mode.

- **Inputs:**
  - `vm_name_or_id` *(string, required)*: VM name or UUID.
  - `checkpoint_id` *(string, required)*: Checkpoint UUID to delete.
  - `confirm` *(bool, optional, default: false)*: Safe-mode confirmation flag.
- **Outputs:** `BackupOperationResult`

---

### 132. `ovirt_vm_backup_list`

Lists all live VM backup sessions (in-progress, ready, succeeded, failed) associated with a virtual machine.

- **Inputs:**
  - `vm_name_or_id` *(string, required)*: VM display name or UUID.
- **Outputs:** `list[VmBackupInfo]`
  - `id`: Backup session UUID.
  - `phase`: Current phase (`initializing`, `ready`, `finalizing`, `succeeded`, `failed`).
  - `creation_date`: ISO initiation timestamp.
  - `from_checkpoint_id`: Parent checkpoint UUID (present if incremental CBT backup).
  - `to_checkpoint_id`: New checkpoint UUID created by this backup.
  - `disk_ids`: Disks included in backup.
  - `snapshot_id`: Internal snapshot UUID used for storage consistency.

---

### 133. `ovirt_vm_backup_get`

Retrieves the real-time operational status and transfer readiness of a VM backup session.

- **Inputs:**
  - `vm_name_or_id` *(string, required)*: VM display name or UUID.
  - `backup_id` *(string, required)*: Backup session UUID.
- **Outputs:** `VmBackupInfo`

---

### 134. `ovirt_vm_backup_start`

Initiates an enterprise live VM backup session using QEMU incremental backup / CBT technology. Supports full backups or incremental backups (by supplying `from_checkpoint_id`). When initiated, oVirt creates scratch disks and prepares NBD / image transfers without interrupting VM execution.

> **Safe Mode Protection:** Initiating live backups impacts storage I/O and creates scratch images; requires `confirm=True` in Safe Mode.

- **Inputs:**
  - `vm_name_or_id` *(string, required)*: VM display name or UUID.
  - `from_checkpoint_id` *(string, optional)*: Previous checkpoint UUID for incremental CBT backup. Leave `null` for full backup.
  - `disk_ids` *(list[string], optional)*: Optional list of specific disk UUIDs to back up. If omitted, all VM disks are included.
  - `description` *(string, optional)*: Optional backup session label or comment.
  - `confirm` *(bool, optional, default: false)*: Safe-mode confirmation flag.
- **Outputs:** `BackupOperationResult`
  - `status`: `"initiated"`.
  - `backup_id`: Newly created backup session UUID.
  - `checkpoint_id`: Target checkpoint UUID.
  - `phase`: Backup phase (e.g. `"initializing"`).
  - `message`: Outcome description.

---

### 135. `ovirt_vm_backup_finalize`

Finalizes a VM backup session after backup software completes transferring disk data. Releases scratch disks, tears down NBD transfer endpoints, and commits the CBT checkpoint.

> **Safe Mode Protection:** Finalizing merges disk scratch overlays; requires `confirm=True` in Safe Mode.

- **Inputs:**
  - `vm_name_or_id` *(string, required)*: VM display name or UUID.
  - `backup_id` *(string, required)*: Backup session UUID to finalize.
  - `confirm` *(bool, optional, default: false)*: Safe-mode confirmation flag.
- **Outputs:** `BackupOperationResult`
  - `status`: `"finalized"`.
  - `backup_id`: Finalized backup UUID.
  - `phase`: `"finalizing"`.
  - `message`: Outcome description.

---

---

### 136. `ovirt_job_list`

Lists asynchronous engine background jobs (tasks, operations, migrations, disk operations, snapshot lifecycle tasks) with execution status, timestamps, and initiator.

- **Inputs:**
  - `status` *(string, optional)*: Optional status filter (`"started"`, `"finished"`, `"failed"`, `"aborted"`).
  - `max_jobs` *(int, optional, default: 50)*: Maximum number of jobs to return.
- **Outputs (`list[JobSummary]`):**
  - `id`: Job UUID.
  - `description`: Human-readable task description.
  - `status`: Execution state (`"started"`, `"finished"`, `"failed"`, `"aborted"`, `"unknown"`).
  - `start_time`: ISO-8601 start timestamp.
  - `end_time`: ISO-8601 completion timestamp (or null if active).
  - `last_updated`: Timestamp of the latest status/step update.
  - `auto_cleared`: Whether the engine purges the job on completion.
  - `external`: Whether registered by an external integration.
  - `owner_id`: User/service account UUID.
  - `owner_name`: User identity (e.g. `"admin@internal"`).

**Example Output:**
```json
[
  {
    "id": "e674487b-a48e-4a6c-941c-b8417726487e",
    "description": "Migrating VM db-srv01",
    "status": "started",
    "start_time": "2026-11-20T12:00:00+01:00",
    "end_time": null,
    "last_updated": "2026-11-20T12:01:30+01:00",
    "auto_cleared": true,
    "external": false,
    "owner_id": "fdfc627c-d875-11e0-90f0-83df133b58cc",
    "owner_name": "admin@internal"
  }
]
```

---

### 137. `ovirt_job_get`

Retrieves deep technical metadata and child execution steps for an asynchronous engine job, tracking real-time progress percentages and execution hypervisor hosts.

- **Inputs:**
  - `job_id` *(string, required)*: Asynchronous job UUID.
- **Outputs (`JobDetail`):**
  - Inherits all `JobSummary` fields (`id`, `description`, `status`, `start_time`, `end_time`, `owner_name`, etc.).
  - `steps` *(list[JobStepInfo])*: Sequential execution sub-steps:
    - `id`: Step UUID.
    - `description`: Sub-step task description.
    - `status`: Step status (`"started"`, `"finished"`, `"failed"`, `"aborted"`).
    - `type`: Step phase (`"validating"`, `"executing"`, `"finalizing"`).
    - `progress_percent`: Real-time percentage (0-100), if tracked.
    - `number`: Sequence order integer.
    - `start_time`: ISO-8601 start timestamp.
    - `end_time`: ISO-8601 end timestamp.
    - `execution_host_id`: Hypervisor host UUID running the step.
    - `execution_host_name`: Hypervisor host display name.
    - `parent_step_id`: Parent step UUID for nested operations.

**Example Output:**
```json
{
  "id": "e674487b-a48e-4a6c-941c-b8417726487e",
  "description": "Migrating VM db-srv01",
  "status": "started",
  "start_time": "2026-11-20T12:00:00+01:00",
  "end_time": null,
  "last_updated": "2026-11-20T12:01:30+01:00",
  "auto_cleared": true,
  "external": false,
  "owner_name": "admin@internal",
  "steps": [
    {
      "id": "787fbcde-1090-48e3-96b0-4f0165e39921",
      "description": "Validating target host resources",
      "status": "finished",
      "type": "validating",
      "progress_percent": 100,
      "number": 1,
      "start_time": "2026-11-20T12:00:01+01:00",
      "end_time": "2026-11-20T12:00:03+01:00",
      "execution_host_name": null,
      "parent_step_id": null
    },
    {
      "id": "993fbcde-1090-48e3-96b0-4f0165e39932",
      "description": "Transferring memory blocks to destination",
      "status": "started",
      "type": "executing",
      "progress_percent": 68,
      "number": 2,
      "start_time": "2026-11-20T12:00:03+01:00",
      "end_time": null,
      "execution_host_id": "8bb38059-e932-472e-8488-69335a9fae9b",
      "execution_host_name": "node01.example.com",
      "parent_step_id": null
    }
  ]
}
```

---

## 18. Operational Parity, Host Deployment & Maintenance Tools

### 138. `ovirt_host_reinstall`

Reinstalls or deploys the management software stack (VDSM, PKI certificates, network configuration) on a hypervisor host using the engine's built-in Ansible deployment playbooks (`ovirt-host-deploy`).

> **Safety Pre-Flight Guard:** The host MUST be in `maintenance`, `non_operational`, or `install_failed` state. Active hypervisors with running VMs are strictly blocked to protect running tenant workloads. In Safe Mode (`MCP_SAFE_MODE=true`), requires explicit `confirm=True`. Supports simulation mode (`dry_run=True`).

- **Inputs:**
  - `name_or_id` *(string, required)*: Host display name or UUID.
  - `reboot` *(bool, optional, default: true)*: Whether to reboot host after installation.
  - `activate` *(bool, optional, default: true)*: Automatically activate host upon completion.
  - `confirm` *(bool, optional, default: false)*: Safe-mode confirmation flag.
  - `dry_run` *(bool, optional, default: false)*: Validates preconditions without executing deployment.
- **Outputs (`HostInstallResult`):**
  - `success`: Boolean execution status.
  - `host_id`: Host UUID.
  - `host_name`: Host display name.
  - `status`: Host lifecycle state (`"installing"`).
  - `reboot_requested`: Boolean flag.
  - `activate_on_finish`: Boolean flag.
  - `message`: Outcome description.

---

### 139. `ovirt_vm_cancel_migration`

Cancels an in-progress live migration of a virtual machine, stopping memory block transfers and leaving the VM on its source host.

> **Safe Mode Protection:** In Safe Mode (`MCP_SAFE_MODE=true`), requires explicit `confirm=True`. Supports simulation mode (`dry_run=True`).

- **Inputs:**
  - `name_or_id` *(string, required)*: VM display name or UUID.
  - `dry_run` *(bool, optional, default: false)*: Validates cancellation preconditions without executing.
  - `confirm` *(bool, optional, default: false)*: Safe-mode confirmation flag.
- **Outputs (`VmLifecycleResult`):**
  - `success`: Boolean execution status.
  - `action`: `"cancel_migration"`.
  - `vm_id`: VM UUID.
  - `vm_name`: VM name.
  - `message`: Outcome description.

---

### 140. `ovirt_vm_suspend`

Suspends a running virtual machine to disk (pause / hibernate), writing its runtime memory state to persistent storage.

> **Safe Mode Protection:** In Safe Mode (`MCP_SAFE_MODE=true`), requires explicit `confirm=True`. VM must be in `up` state. Supports simulation mode (`dry_run=True`).

- **Inputs:**
  - `name_or_id` *(string, required)*: VM display name or UUID.
  - `dry_run` *(bool, optional, default: false)*: Validates suspend preconditions without executing.
  - `confirm` *(bool, optional, default: false)*: Safe-mode confirmation flag.
- **Outputs (`VmLifecycleResult`):**
  - `success`: Boolean execution status.
  - `action`: `"suspend"`.
  - `vm_id`: VM UUID.
  - `vm_name`: VM name.
  - `message`: Outcome description.

---

### 141. `ovirt_vm_reset`

Executes a hard hardware reset on a virtual machine (simulates pressing the physical chassis reset button).

> **Safe Mode Protection:** Bypasses ACPI guest OS shutdown; requires `confirm=True` in Safe Mode (`MCP_SAFE_MODE=true`). Supports simulation mode (`dry_run=True`).

- **Inputs:**
  - `name_or_id` *(string, required)*: VM display name or UUID.
  - `dry_run` *(bool, optional, default: false)*: Validates reset preconditions without executing.
  - `confirm` *(bool, optional, default: false)*: Safe-mode confirmation flag.
- **Outputs (`VmLifecycleResult`):**
  - `success`: Boolean execution status.
  - `action`: `"reset"`.
  - `vm_id`: VM UUID.
  - `vm_name`: VM name.
  - `message`: Outcome description.

---

### 142. `ovirt_host_refresh`

Refreshes host hardware, capabilities, and device inventory from VDSM. Useful following hardware changes, PCI passthrough updates, or network reconfiguration.

- **Inputs:**
  - `name_or_id` *(string, required)*: Host display name or UUID.
  - `dry_run` *(bool, optional, default: false)*: Validates host existence without executing refresh.
- **Outputs (`HostLifecycleResult`):**
  - `success`: Boolean execution status.
  - `action`: `"refresh"`.
  - `host_id`: Host UUID.
  - `host_name`: Host display name.
  - `message`: Outcome description.

---

### 143. `ovirt_host_force_select_spm`

Forces selection of a specific hypervisor host as Storage Pool Manager (SPM). Host must be in `up` state.

> **Safe Mode Protection:** Influences storage pool leadership; requires `confirm=True` in Safe Mode (`MCP_SAFE_MODE=true`). Supports simulation mode (`dry_run=True`).

- **Inputs:**
  - `name_or_id` *(string, required)*: Host display name or UUID.
  - `dry_run` *(bool, optional, default: false)*: Validates SPM selection criteria without executing.
  - `confirm` *(bool, optional, default: false)*: Safe-mode confirmation flag.
- **Outputs (`HostLifecycleResult`):**
  - `success`: Boolean execution status.
  - `action`: `"force_select_spm"`.
  - `host_id`: Host UUID.
  - `host_name`: Host display name.
  - `message`: Outcome description.

---

### 144. `ovirt_storage_domain_update_ovf_store`

Triggers immediate OVF store synchronization and generation on a storage domain, updating on-disk VM and template metadata.

- **Inputs:**
  - `name_or_id` *(string, required)*: Storage domain name or UUID.
  - `dry_run` *(bool, optional, default: false)*: Validates preconditions without executing.
- **Outputs (`StorageDomainResult`):**
  - `success`: Boolean execution status.
  - `action`: `"update_ovf_store"`.
  - `storage_domain_id`: Storage domain UUID.
  - `storage_domain_name`: Storage domain name.
  - `message`: Outcome description.

---

### 145. `ovirt_vm_freeze_filesystems`

Freezes (quiesces) virtual machine guest filesystems via `qemu-guest-agent` prior to creating external storage snapshots or initiating application-consistent storage backups.

> **Safe Mode Protection:** Quiescing pauses guest I/O; requires `confirm=True` in Safe Mode (`MCP_SAFE_MODE=true`). Supports simulation mode (`dry_run=True`).

- **Inputs:**
  - `name_or_id` *(string, required)*: VM display name or UUID.
  - `dry_run` *(bool, optional, default: false)*: Validates VM eligibility without freezing filesystems.
  - `confirm` *(bool, optional, default: false)*: Safe-mode confirmation flag.
- **Outputs (`VmLifecycleResult`):**
  - `success`: Boolean execution status.
  - `action`: `"freeze_filesystems"`.
  - `vm_id`: VM UUID.
  - `vm_name`: VM name.
  - `message`: Outcome description.

---

### 146. `ovirt_vm_thaw_filesystems`

Thaws (unquiesces) virtual machine guest filesystems via `qemu-guest-agent` after external storage snapshots or backups complete.

> **Safe Mode Protection:** In Safe Mode (`MCP_SAFE_MODE=true`), requires explicit `confirm=True`. Supports simulation mode (`dry_run=True`).

- **Inputs:**
  - `name_or_id` *(string, required)*: VM display name or UUID.
  - `dry_run` *(bool, optional, default: false)*: Validates VM eligibility without thawing filesystems.
  - `confirm` *(bool, optional, default: false)*: Safe-mode confirmation flag.
- **Outputs (`VmLifecycleResult`):**
  - `success`: Boolean execution status.
  - `action`: `"thaw_filesystems"`.
  - `vm_id`: VM UUID.
  - `vm_name`: VM name.
  - `message`: Outcome description.

---

### 147. `ovirt_vm_auto_pin`

Calculates and applies automated CPU and NUMA node pinning topology to a virtual machine based on cluster optimization rules.

> **Safe Mode Protection:** In Safe Mode (`MCP_SAFE_MODE=true`), requires explicit `confirm=True`. Supports simulation mode (`dry_run=True`).

- **Inputs:**
  - `name_or_id` *(string, required)*: VM display name or UUID.
  - `optimize_cpu_settings` *(bool, optional, default: false)*: Also optimize socket/core CPU topology settings.
  - `dry_run` *(bool, optional, default: false)*: Validates auto-pin criteria without applying changes.
  - `confirm` *(bool, optional, default: false)*: Safe-mode confirmation flag.
- **Outputs (`VmLifecycleResult`):**
  - `success`: Boolean execution status.
  - `action`: `"auto_pin"`.
  - `vm_id`: VM UUID.
  - `vm_name`: VM name.
  - `message`: Outcome description.

---

### 148. `ovirt_host_enroll_certificate`

Enrolls or renews the PKI TLS certificate of a hypervisor host with the oVirt / OLVM engine internal Certificate Authority (CA).

> **Safe Mode Protection:** Updating host cryptographic certificates is a critical infrastructure operation; requires `confirm=True` in Safe Mode (`MCP_SAFE_MODE=true`). Supports simulation mode (`dry_run=True`).

- **Inputs:**
  - `name_or_id` *(string, required)*: Hypervisor host display name or UUID.
  - `dry_run` *(bool, optional, default: false)*: Validates host certificate enrollment without executing.
  - `confirm` *(bool, optional, default: false)*: Safe-mode confirmation flag.
- **Outputs (`HostLifecycleResult`):**
  - `success`: Boolean execution status.
  - `action`: `"enroll_certificate"`.
  - `host_id`: Host UUID.
  - `host_name`: Host display name.
  - `message`: Outcome description.

---

### 149. `ovirt_host_sync_all_networks`

Synchronizes all out-of-sync physical and logical network configurations on a hypervisor host with cluster definitions.

> **Safe Mode Protection:** In Safe Mode (`MCP_SAFE_MODE=true`), requires explicit `confirm=True`. Supports simulation mode (`dry_run=True`).

- **Inputs:**
  - `name_or_id` *(string, required)*: Hypervisor host display name or UUID.
  - `dry_run` *(bool, optional, default: false)*: Validates network sync preconditions without dispatching command.
  - `confirm` *(bool, optional, default: false)*: Safe-mode confirmation flag.
- **Outputs (`HostLifecycleResult`):**
  - `success`: Boolean execution status.
  - `action`: `"sync_all_networks"`.
  - `host_id`: Host UUID.
  - `host_name`: Host display name.
  - `message`: Outcome description.

---

### 150. `ovirt_host_commit_net_config`

Commits and persists current running network configuration to permanent storage on a hypervisor host.

> **Safe Mode Protection:** In Safe Mode (`MCP_SAFE_MODE=true`), requires explicit `confirm=True`. Supports simulation mode (`dry_run=True`).

- **Inputs:**
  - `name_or_id` *(string, required)*: Hypervisor host display name or UUID.
  - `dry_run` *(bool, optional, default: false)*: Validates commit preconditions without executing.
  - `confirm` *(bool, optional, default: false)*: Safe-mode confirmation flag.
- **Outputs (`HostLifecycleResult`):**
  - `success`: Boolean execution status.
  - `action`: `"commit_net_config"`.
  - `host_id`: Host UUID.
  - `host_name`: Host display name.
  - `message`: Outcome description.

---

### 151. `ovirt_storage_domain_refresh_luns`

Rescans and refreshes SAN / iSCSI LUN sizes, paths, and visibility across hypervisors on a block storage domain. Useful following external SAN volume expansion.

> **Safe Mode Protection:** In Safe Mode (`MCP_SAFE_MODE=true`), requires explicit `confirm=True`. Supports simulation mode (`dry_run=True`).

- **Inputs:**
  - `name_or_id` *(string, required)*: Storage domain name or UUID.
  - `logical_units` *(list[string], optional)*: Optional list of specific LUN IDs to refresh. If omitted, refreshes all LUNs.
  - `dry_run` *(bool, optional, default: false)*: Validates preconditions without sending refresh command.
  - `confirm` *(bool, optional, default: false)*: Safe-mode confirmation flag.
- **Outputs (`StorageDomainResult`):**
  - `success`: Boolean execution status.
  - `action`: `"refresh_luns"`.
  - `storage_domain_id`: Storage domain UUID.
  - `storage_domain_name`: Storage domain name.
  - `message`: Outcome description.

---

### 152. `ovirt_storage_domain_reduce_luns`

Releases and reduces unused SAN / iSCSI LUN physical volumes from a block storage domain.

> **Safe Mode Protection:** Destructive block storage operation; requires `confirm=True` in Safe Mode (`MCP_SAFE_MODE=true`). Supports simulation mode (`dry_run=True`).

- **Inputs:**
  - `name_or_id` *(string, required)*: Storage domain name or UUID.
  - `logical_units` *(list[string], required)*: List of LUN IDs to release/reduce from domain.
  - `dry_run` *(bool, optional, default: false)*: Validates LUN eligibility without releasing.
  - `confirm` *(bool, optional, default: false)*: Safe-mode confirmation flag.
- **Outputs (`StorageDomainResult`):**
  - `success`: Boolean execution status.
  - `action`: `"reduce_luns"`.
  - `storage_domain_id`: Storage domain UUID.
  - `storage_domain_name`: Storage domain name.
  - `message`: Outcome description.

---

### 153. `ovirt_disk_reduce`

Reduces (shrinks) the physical underlying storage volume allocation for a thin-provisioned virtual disk, returning freed space to the storage pool.

> **Safe Mode Protection:** Modifies physical volume allocation; requires `confirm=True` in Safe Mode (`MCP_SAFE_MODE=true`). Supports simulation mode (`dry_run=True`).

- **Inputs:**
  - `disk_name_or_id` *(string, required)*: Virtual disk name or UUID.
  - `wait` *(bool, optional, default: true)*: Block synchronously until reduction completes.
  - `timeout` *(int, optional, default: 300)*: Maximum wait timeout in seconds.
  - `dry_run` *(bool, optional, default: false)*: Validates disk eligibility without reducing volume.
  - `confirm` *(bool, optional, default: false)*: Safe-mode confirmation flag.
- **Outputs (`DiskOperationResult`):**
  - `success`: Boolean execution status.
  - `action`: `"reduce"`.
  - `disk_id`: Virtual disk UUID.
  - `disk_name`: Virtual disk name.
  - `message`: Outcome description.

---

### 154. `ovirt_cluster_sync_all_networks`

Synchronizes logical network configurations across all hypervisor hosts in an entire cluster simultaneously.

> **Safe Mode Protection:** In Safe Mode (`MCP_SAFE_MODE=true`), requires explicit `confirm=True`. Supports simulation mode (`dry_run=True`).

- **Inputs:**
  - `name_or_id` *(string, required)*: Cluster name or UUID.
  - `dry_run` *(bool, optional, default: false)*: Validates cluster preconditions without dispatching sync.
  - `confirm` *(bool, optional, default: false)*: Safe-mode confirmation flag.
- **Outputs (`ClusterOperationResult`):**
  - `success`: Boolean execution status.
  - `action`: `"sync_all_networks"`.
  - `cluster_id`: Cluster UUID.
  - `cluster_name`: Cluster name.
  - `message`: Outcome description.

---

### 155. `ovirt_cluster_reset_emulated_machine`

Resets the cluster default emulated machine type (e.g. `pc-q35-*`, `pc-i440fx-*`) to the hypervisor platform default baseline.

> **Safe Mode Protection:** Modifies cluster-wide hardware emulation defaults; requires `confirm=True` in Safe Mode (`MCP_SAFE_MODE=true`). Supports simulation mode (`dry_run=True`).

- **Inputs:**
  - `name_or_id` *(string, required)*: Cluster name or UUID.
  - `dry_run` *(bool, optional, default: false)*: Validates cluster preconditions without resetting machine type.
  - `confirm` *(bool, optional, default: false)*: Safe-mode confirmation flag.
- **Outputs (`ClusterOperationResult`):**
  - `success`: Boolean execution status.
  - `action`: `"reset_emulated_machine"`.
  - `cluster_id`: Cluster UUID.
  - `cluster_name`: Cluster name.
  - `message`: Outcome description.

---

### 156. `ovirt_datacenter_clean_finished_tasks`

Cleans finished asynchronous tasks for a Data Center to reclaim engine database and memory task tracking slots.

> **Safe Mode Protection:** In Safe Mode (`MCP_SAFE_MODE=true`), requires explicit `confirm=True`. Supports simulation mode (`dry_run=True`).

- **Inputs:**
  - `name_or_id` *(string, required)*: Data Center name or UUID.
  - `dry_run` *(bool, optional, default: false)*: Validates Data Center preconditions without cleaning tasks.
  - `confirm` *(bool, optional, default: false)*: Safe-mode confirmation flag.
- **Outputs (`DataCenterOperationResult`):**
  - `success`: Boolean execution status.
  - `action`: `"clean_finished_tasks"`.
  - `data_center_id`: Data Center UUID.
  - `data_center_name`: Data Center name.
  - `message`: Outcome description.

---

### 157. `ovirt_template_export`

Exports an oVirt / OLVM template to an Export Storage Domain.

> **Safe Mode Protection:** Exporting creates disk images in the export domain; requires `confirm=True` in Safe Mode (`MCP_SAFE_MODE=true`). Supports simulation mode (`dry_run=True`).

- **Inputs:**
  - `name_or_id` *(string, required)*: Template display name or UUID.
  - `storage_domain` *(string, required)*: Target export storage domain name or UUID.
  - `exclusive` *(bool, optional, default: false)*: Overwrite existing template in target storage domain if present.
  - `dry_run` *(bool, optional, default: false)*: Validates export parameters without exporting.
  - `confirm` *(bool, optional, default: false)*: Safe-mode confirmation flag.
- **Outputs (`TemplateResult`):**
  - `success`: Boolean execution status.
  - `action`: `"export"`.
  - `template_id`: Template UUID.
  - `template_name`: Template name.
  - `message`: Outcome description.

---

### 158. `ovirt_host_delete`

Permanently remove and decommission a hypervisor host from oVirt / OLVM engine inventory. Strict safety guards require the hypervisor host to be in `maintenance` state and verify that no active virtual machines or SPM roles remain on the host prior to removal, unless `force=True` is provided.

- **Inputs:**
  - `name_or_id` *(string, required)*: Hypervisor host display name or UUID.
  - `force` *(bool, optional, default: false)*: Force removal even if SPM or active VMs are detected.
  - `confirm` *(bool, optional, default: false)*: Safe-mode confirmation flag. Mandatory when `MCP_SAFE_MODE=true`.
  - `dry_run` *(bool, optional, default: false)*: Simulates deletion and validates safety guards without removing the host.
- **Outputs (`HostDeleteResult`):**
  - `success`: Boolean execution status.
  - `host_id`: Hypervisor host UUID.
  - `host_name`: Hypervisor host name.
  - `force`: Whether force removal was requested.
  - `dry_run`: Boolean simulation flag.
  - `message`: Outcome description.

---

### 159. `ovirt_host_create`

Add, provision, and enroll a new physical hypervisor host into an oVirt / OLVM virtualization cluster. Automatically triggers the Engine's Ansible deployment automation (`ovirt-host-deploy`) to install VDSM, enroll host PKI TLS certificates, and configure management network interfaces. Includes pre-flight validations verifying cluster existence and checking for duplicate hostnames or IP addresses.

- **Inputs:**
  - `name` *(string, required)*: Display name or FQDN for the new host in oVirt.
  - `address` *(string, required)*: Reachable management IP address or DNS hostname.
  - `cluster` *(string, required)*: Display name or UUID of the cluster to assign the host to.
  - `root_password` *(string, optional)*: Root password for SSH-based deployment.
  - `ssh_port` *(integer, optional, default: 22)*: SSH port for host connectivity.
  - `comment` *(string, optional)*: Administrative comment.
  - `activate` *(bool, optional, default: true)*: Whether to automatically activate the host after deployment.
  - `reboot` *(bool, optional, default: true)*: Whether to automatically reboot the host if needed during deployment.
  - `deploy_hosted_engine` *(bool, optional, default: false)*: Whether to configure the host for hosted engine execution.
  - `dry_run` *(bool, optional, default: false)*: Simulates host creation and pre-flight validation without modifying the cluster.
- **Outputs (`HostCreateResult`):**
  - `success`: Boolean execution status.
  - `host_id`: Newly created hypervisor host UUID.
  - `host_name`: Host display name.
  - `address`: Host IP address / FQDN.
  - `cluster_id`: Target cluster UUID.
  - `cluster_name`: Target cluster name.
  - `status`: Initial host status (`"installing"`).
  - `dry_run`: Boolean simulation flag.
  - `message`: Outcome description.

---

### 160. `ovirt_disk_get`

Retrieve comprehensive technical specifications, capacity metrics, format, storage domain hosting, and real-time I/O telemetry for a specific virtual disk by name/alias or UUID.

- **Inputs:**
  - `name_or_id` *(string, required)*: Virtual disk name/alias or UUID.
- **Outputs (`DiskDetail`):**
  - `id`: Virtual disk UUID.
  - `name`: Virtual disk name/alias.
  - `status`: Status (`"ok"`, `"locked"`, `"illegal"`).
  - `provisioned_size_gb`: Allocated logical capacity in gigabytes.
  - `actual_size_gb`: Actual physical storage consumed in gigabytes.
  - `disk_format`: Format (`"cow"` or `"raw"`).
  - `content_type`: Content type (`"data"`, `"iso"`, `"ovf_store"`).
  - `storage_domain_name`: Hosting storage domain display name.
  - `storage_domain_id`: Hosting storage domain UUID.
  - `backup`: Backup policy (`"incremental"`, `"none"`).
  - `backup_mode`: Incremental backup mode.
  - `shareable`: Whether disk is shareable.
  - `read_only`: Whether attached read-only.
  - `wipe_after_delete`: Scrubbing flag.
  - `sparse`: Thin-provisioning flag.
  - `qcow_version`: QCOW format version (`"qcow2_v3"`).
  - `sgio`: SCSI generic filtering policy.
  - `propagate_errors`: Disk error propagation policy.
  - `description`: User description.
  - `comment`: Administrative comment.
  - `io_stats`: Real-time throughput, IOPS, and latency telemetry (`DiskIoStats`).

---

### 161. `ovirt_disk_delete`

Permanently remove and delete a virtual disk from its hosting storage domain in oVirt / OLVM. Validates that the disk is not in locked state prior to deletion. Requires `confirm=True` when Safe Mode is enabled (`MCP_SAFE_MODE=true`).

- **Inputs:**
  - `name_or_id` *(string, required)*: Name/alias or UUID of the virtual disk to delete.
  - `dry_run` *(bool, optional, default: false)*: Simulates deletion and validates state without removing the virtual disk.
  - `confirm` *(bool, optional, default: false)*: Confirmation flag required in Safe Mode.
- **Outputs (`DiskDeleteResult`):**
  - `success`: Boolean execution status.
  - `disk_id`: Virtual disk UUID.
  - `disk_name`: Virtual disk name/alias.
  - `dry_run`: Boolean simulation flag.
  - `message`: Outcome description.

---

### 162. `ovirt_vm_clone`

Clone an existing virtual machine to create a new independent VM with optional target cluster, destination storage domain, and snapshot collapsing (`discard_snapshots`). Supports synchronous wait until clone provisioning completes.

- **Inputs:**
  - `source_name_or_id` *(string, required)*: Display name or UUID of the source virtual machine.
  - `new_name` *(string, required)*: Display name for the newly created cloned virtual machine.
  - `cluster` *(string, optional)*: Target cluster name or UUID. Defaults to source VM's cluster.
  - `storage_domain` *(string, optional)*: Destination storage domain name or UUID where cloned disks will reside.
  - `discard_snapshots` *(bool, optional, default: false)*: Collapse all snapshots into a single active disk image during cloning.
  - `wait` *(bool, optional, default: false)*: Wait synchronously until the cloned VM reaches `'down'` (provisioned) state.
  - `timeout_seconds` *(integer, optional, default: 120)*: Maximum wait duration in seconds.
  - `dry_run` *(bool, optional, default: false)*: Simulates cloning and verifies naming uniqueness without creating the VM.
- **Outputs (`VmCloneResult`):**
  - `success`: Boolean execution status.
  - `source_vm_id`: Source VM UUID.
  - `source_vm_name`: Source VM name.
  - `cloned_vm_id`: Cloned VM UUID.
  - `cloned_vm_name`: Cloned VM name.
  - `dry_run`: Boolean simulation flag.
  - `message`: Outcome description.

---

### 163. `ovirt_cluster_create`

Create a new virtualization cluster in a target Data Center in oVirt / OLVM, specifying CPU type, description, comment, compatibility version, scheduling policy, threshold properties, memory ballooning, HA reservation, KSM de-duplication, memory overcommit ratio, switch backend, and MAC pool.

- **Inputs:**
  - `name` *(string, required)*: Display name for the new cluster.
  - `data_center` *(string, required)*: Target Data Center display name or UUID.
  - `cpu_type` *(string, optional)*: CPU model name (e.g. `'Intel SandyBridge Family'`, `'AMD EPYC'`).
  - `description` *(string, optional)*: Cluster description.
  - `comment` *(string, optional)*: Administrative comment.
  - `compatibility_version` *(string, optional)*: Compatibility level version string (e.g. `'4.7'`).
  - `scheduling_policy_id` *(string, optional)*: UUID of workload placement scheduling policy.
  - `scheduling_policy_name` *(string, optional)*: Name of scheduling policy (e.g. `"evenly_distributed"`, `"power_saving"`).
  - `scheduling_policy_properties` *(dict[str, str], optional)*: Custom threshold properties for scheduling policy (e.g. `HighUtilization` 50-99%, `LowUtilization` 0-49%, `CpuOverCommitDurationMinutes` >= 1, `VCpuToPhysicalCpuRatio` 0.0-2.9 ratio, etc.).
  - `ballooning_enabled` *(boolean, optional)*: Enable memory ballooning optimization.
  - `ha_reservation` *(boolean, optional)*: Enforce HA spare host capacity reservation.
  - `ksm_enabled` *(boolean, optional)*: Enable Kernel Samepage Merging memory de-duplication.
  - `fencing_enabled` *(boolean, optional)*: Enable host fencing for the cluster.
  - `switch_type` *(string, optional)*: Virtual switch backend (`"legacy"` / `"linux_bridge"`, `"ovs"`).
  - `memory_overcommit_percent` *(integer, optional)*: Memory overcommit ratio percentage (e.g. 100, 150, 200).
  - `error_handling` *(string, optional)*: VM error handling policy (`"migrate"`, `"do_not_migrate"`, `"migrate_highly_available"`).
  - `mac_pool_id` *(string, optional)*: MAC pool UUID assigned to cluster.
  - `dry_run` *(bool, optional, default: false)*: Validates cluster parameters and target Data Center without creating.
- **Outputs (`ClusterOperationResult`):**
  - `success`: Boolean execution status.
  - `cluster_id`: Newly created cluster UUID.
  - `cluster_name`: Cluster display name.
  - `action`: `"create"`.
  - `dry_run`: Boolean simulation flag.
  - `message`: Outcome description.

---

### 164. `ovirt_cluster_delete`

Delete an empty virtualization cluster from oVirt / OLVM. Verifies that no hypervisor hosts or virtual machines remain attached to the cluster prior to removal. Requires `confirm=True` when Safe Mode is enabled.

- **Inputs:**
  - `name_or_id` *(string, required)*: Cluster display name or UUID.
  - `dry_run` *(bool, optional, default: false)*: Validates empty state without removing the cluster.
  - `confirm` *(bool, optional, default: false)*: Confirmation flag required in Safe Mode.
- **Outputs (`ClusterOperationResult`):**
  - `success`: Boolean execution status.
  - `cluster_id`: Cluster UUID.
  - `cluster_name`: Cluster display name.
  - `action`: `"delete"`.
  - `dry_run`: Boolean simulation flag.
  - `message`: Outcome description.

---

### 165. `ovirt_datacenter_create`

Create a new Data Center in oVirt / OLVM with shared or local storage domain architecture, description, comment, compatibility level, and quota enforcement mode.

- **Inputs:**
  - `name` *(string, required)*: Display name for the new Data Center.
  - `local_storage` *(bool, optional, default: false)*: Configure Data Center for local storage domains instead of shared storage.
  - `description` *(string, optional)*: Description.
  - `comment` *(string, optional)*: Administrative comment.
  - `compatibility_version` *(string, optional)*: Compatibility version string (e.g. `'4.7'`).
  - `quota_mode` *(string, optional, default: "disabled")*: Quota enforcement mode (`"audit"`, `"enabled"`, `"disabled"`).
  - `dry_run` *(bool, optional, default: false)*: Validates parameters without creating the Data Center.
- **Outputs (`DataCenterOperationResult`):**
  - `success`: Boolean execution status.
  - `data_center_id`: Newly created Data Center UUID.
  - `data_center_name`: Data Center name.
  - `action`: `"create"`.
  - `dry_run`: Boolean simulation flag.
  - `message`: Outcome description.

---

### 166. `ovirt_datacenter_delete`

Delete a Data Center from oVirt / OLVM inventory. Pre-flight verification enforces that no clusters or storage domains remain attached, unless `force=True` is explicitly specified. Requires `confirm=True` when Safe Mode is enabled.

- **Inputs:**
  - `name_or_id` *(string, required)*: Data Center display name or UUID.
  - `force` *(bool, optional, default: false)*: Force removal even if clusters or storage domains are attached.
  - `dry_run` *(bool, optional, default: false)*: Validates removal without deleting the Data Center.
  - `confirm` *(bool, optional, default: false)*: Confirmation flag required in Safe Mode.
- **Outputs (`DataCenterOperationResult`):**
  - `success`: Boolean execution status.
  - `data_center_id`: Data Center UUID.
  - `data_center_name`: Data Center name.
  - `action`: `"delete"`.
  - `dry_run`: Boolean simulation flag.
  - `message`: Outcome description.

---

### 167. `ovirt_host_update`

Update hypervisor host configuration in oVirt / OLVM, including display name, administrative comment, management address (IP/FQDN), SSH port, SPM priority score, or moving the host to a different cluster (host must be in maintenance mode for cluster relocation).

- **Inputs:**
  - `name_or_id` *(string, required)*: Hypervisor host display name or UUID.
  - `name` *(string, optional)*: Updated display name.
  - `comment` *(string, optional)*: Updated comment.
  - `cluster` *(string, optional)*: Target cluster name or UUID for relocation.
  - `address` *(string, optional)*: Updated management IP address or FQDN.
  - `ssh_port` *(integer, optional)*: Management SSH daemon port.
  - `spm_priority` *(integer, optional)*: Storage Pool Manager priority score (1-10).
  - `dry_run` *(bool, optional, default: false)*: Simulates update and validates host state without applying changes.
- **Outputs (`HostDetail`):**
  - Full updated host detail representation including hardware info, cluster, and status.

---

### 168. `ovirt_network_update`

Update logical network properties in oVirt / OLVM, including display name, description, comment, 802.1Q VLAN tag ID, or MTU payload size.

- **Inputs:**
  - `name_or_id` *(string, required)*: Logical network display name or UUID.
  - `name` *(string, optional)*: Updated network name.
  - `description` *(string, optional)*: Updated description.
  - `comment` *(string, optional)*: Updated comment.
  - `vlan_tag` *(integer, optional)*: Updated 802.1Q VLAN ID (0-4094).
  - `mtu` *(integer, optional)*: Updated MTU in bytes (68-65535, e.g. 1500 or 9000).
  - `dry_run` *(bool, optional, default: false)*: Simulates network updates without applying changes.
- **Outputs (`LogicalNetworkDetail`):**
  - Full updated logical network specification including VLAN tag, MTU, and attachments.

---

### 169. `ovirt_template_update`

Update virtual machine template metadata, including template name, description, or comment.

- **Inputs:**
  - `name_or_id` *(string, required)*: Template display name or UUID.
  - `name` *(string, optional)*: Updated template name.
  - `description` *(string, optional)*: Updated description.
  - `comment` *(string, optional)*: Updated comment.
  - `dry_run` *(bool, optional, default: false)*: Simulates template update without applying changes.
- **Outputs (`TemplateDetail`):**
  - Full updated template detail representation including OS type, CPU, memory, and disks.

---

### 170. `ovirt_storage_domain_update`

Update Storage Domain attributes in oVirt / OLVM, including name, description, comment, warning low space threshold percentage (0-100%), and critical space action blocking threshold in GB.

- **Inputs:**
  - `name_or_id` *(string, required)*: Storage domain display name or UUID.
  - `name` *(string, optional)*: Updated storage domain name.
  - `description` *(string, optional)*: Updated description.
  - `comment` *(string, optional)*: Updated comment.
  - `warning_low_space_indicator` *(integer, optional)*: Low space warning threshold in percent (0-100).
  - `critical_space_action_blocker` *(integer, optional)*: Critical space blocking threshold in gigabytes (GB).
  - `dry_run` *(bool, optional, default: false)*: Simulates storage domain update without applying changes.
- **Outputs (`StorageDomainDetail`):**
  - Full updated storage domain detail representation including capacity metrics, thresholds, and status.

---

### 171. `ovirt_vm_initialization_set`

Configure or modify guest OS initialization parameters (Linux Cloud-Init or Windows Sysprep) and network configuration on a virtual machine.

- **Inputs:**
  - `name_or_id` *(string, required)*: VM display name or UUID.
  - `cloud_init_hostname` *(string, optional)*: Guest hostname to set via Cloud-Init.
  - `cloud_init_user` *(string, optional)*: Default administrative user account name.
  - `cloud_init_password` *(string, optional)*: Password for default administrative user.
  - `cloud_init_ssh_keys` *(string, optional)*: Public SSH authorized keys (newline-separated).
  - `cloud_init_script` *(string, optional)*: Custom cloud-init user-data YAML/shell script payload.
  - `cloud_init_dns_servers` *(string, optional)*: Space-separated list of DNS nameserver IP addresses.
  - `cloud_init_dns_search` *(string, optional)*: DNS domain search string.
  - `cloud_init_regenerate_ssh_keys` *(bool, optional)*: Instructs guest to regenerate host SSH host keys.
  - `cloud_init_timezone` *(string, optional)*: System timezone identifier (e.g. 'UTC', 'Europe/Budapest').
  - `sysprep_domain` *(string, optional)*: Windows Active Directory domain to join.
  - `sysprep_active_directory_ou` *(string, optional)*: Organizational unit (OU) path in Active Directory.
  - `sysprep_admin_password` *(string, optional)*: Local Administrator password.
  - `sysprep_user_name` *(string, optional)*: Local user account name to configure.
  - `sysprep_license_key` *(string, optional)*: Windows product license key.
  - `sysprep_org_name` *(string, optional)*: Organization / Company name.
  - `sysprep_input_locale` *(string, optional)*: Keyboard layout / input locale.
  - `sysprep_system_locale` *(string, optional)*: System locale.
  - `sysprep_ui_language` *(string, optional)*: UI language code.
  - `sysprep_user_locale` *(string, optional)*: User locale.
  - `sysprep_custom_script` *(string, optional)*: Custom script payload for Windows Sysprep answer file.
  - `sysprep_timezone` *(string, optional)*: Windows timezone string.
  - `nic_name` *(string, optional)*: Target virtual network interface name (defaults to 'eth0').
  - `nic_boot_protocol` *(string, optional)*: 'dhcp', 'static', or 'none'.
  - `nic_ip_address` *(string, optional)*: Static IPv4 address for guest NIC.
  - `nic_netmask` *(string, optional)*: Subnet mask for static IPv4 configuration.
  - `nic_gateway` *(string, optional)*: Default gateway for static IPv4 configuration.
  - `clear` *(bool, optional, default: false)*: Clears any existing guest initialization settings from the VM.
  - `dry_run` *(bool, optional, default: false)*: Simulates initialization changes without applying.
  - `confirm` *(bool, optional, default: false)*: Required confirmation in Safe Mode when clear=True.
- **Outputs (`VmInitializationResult`):**
  - Result status, configured host_name, user_name, initialization_type ('cloud_init' or 'sysprep').

---

### 172. `ovirt_vm_initialization_get`

Retrieve Cloud-Init or Windows Sysprep initialization configuration currently assigned to a virtual machine.

- **Inputs:**
  - `name_or_id` *(string, required)*: VM display name or UUID.
- **Outputs (`VmInitializationInfo`):**
  - Type ('cloud_init', 'sysprep', or None), host name, user name, authorized SSH keys, custom script, and network configuration.

---

### 173. `ovirt_disk_convert`

Convert virtual disk format between COW (qcow2 thin-provisioned) and RAW (preallocated), or adjust sparse allocation.

- **Inputs:**
  - `name_or_id` *(string, required)*: Disk alias or UUID.
  - `target_format` *(string, required)*: Desired format ('cow' or 'raw').
  - `sparse` *(bool, optional)*: Allocation policy (True for sparse/thin, False for preallocated).
  - `wait` *(bool, optional, default: false)*: Blocks synchronously until conversion finishes.
  - `timeout_seconds` *(integer, optional, default: 300)*: Maximum wait timeout.
  - `dry_run` *(bool, optional, default: false)*: Simulates disk conversion without applying.
  - `confirm` *(bool, optional, default: false)*: Required confirmation flag in Safe Mode.
- **Outputs (`DiskOperationResult`):**
  - Operation result, disk UUID, and conversion status.

---

### 174. `ovirt_disk_lun_refresh`

Refresh capacity and underlying volume status of a direct LUN virtual disk.

- **Inputs:**
  - `name_or_id` *(string, required)*: Direct LUN disk alias or UUID.
  - `dry_run` *(bool, optional, default: false)*: Simulates refresh without calling engine.
- **Outputs (`DiskOperationResult`):**
  - Operation result and direct LUN refresh status.

---

### 175. `ovirt_storage_domain_unregistered_vms_list`

List unregistered virtual machines available on a storage domain (for disaster recovery and re-registration).

- **Inputs:**
  - `storage_domain` *(string, required)*: Storage domain display name or UUID.
- **Outputs (`list[VmSummary]`):**
  - List of unregistered VM summary objects available for import/registration.

---

### 176. `ovirt_storage_domain_unregistered_vm_register`

Register an unregistered virtual machine from a storage domain into a target cluster.

- **Inputs:**
  - `storage_domain` *(string, required)*: Storage domain name or UUID where the VM resides.
  - `vm_id` *(string, required)*: UUID of the unregistered virtual machine.
  - `cluster` *(string, required)*: Target cluster name or UUID.
  - `new_name` *(string, optional)*: Optional new display name for the registered VM.
  - `allow_partial_import` *(bool, optional, default: false)*: Allow registering even if some disks are missing.
  - `reassign_bad_macs` *(bool, optional, default: true)*: Reassign conflicting MAC addresses automatically.
  - `dry_run` *(bool, optional, default: false)*: Simulates registration without importing.
- **Outputs (`VmCreateResult`):**
  - Registered virtual machine details, assigned cluster, and UUID.

---

### 177. `ovirt_host_copy_networks`

Copy logical network setup and NIC configuration from a source hypervisor host to a target host.

- **Inputs:**
  - `source_host` *(string, required)*: Source host name or UUID with reference network setup.
  - `target_host` *(string, required)*: Target host name or UUID to configure.
  - `dry_run` *(bool, optional, default: false)*: Simulates copying without executing.
  - `confirm` *(bool, optional, default: false)*: Required confirmation flag in Safe Mode.
- **Outputs (`HostLifecycleResult`):**
  - Operation status and target host status.

---

### 178. `ovirt_host_approve`

Approve a pre-installed hypervisor host for integration into a cluster.

- **Inputs:**
  - `name_or_id` *(string, required)*: Pending host display name or UUID.
  - `cluster` *(string, optional)*: Target cluster name or UUID.
  - `activate` *(bool, optional, default: true)*: Automatically activates host upon approval.
  - `reboot` *(bool, optional, default: true)*: Reboots host after approval.
  - `dry_run` *(bool, optional, default: false)*: Simulates approval without applying.
- **Outputs (`HostLifecycleResult`):**
  - Host lifecycle result and current status.

---

### 179. `ovirt_cluster_upgrade`

Manage cluster-wide rolling upgrade (start, stop, or update_progress).

- **Inputs:**
  - `name_or_id` *(string, required)*: Cluster display name or UUID.
  - `action` *(string, optional, default: 'start')*: 'start', 'stop', or 'update_progress'.
  - `percent_complete` *(integer, optional)*: Progress percentage when action is update_progress.
  - `correlation_id` *(string, optional)*: Engine correlation tracking identifier.
  - `dry_run` *(bool, optional, default: false)*: Simulates upgrade action.
  - `confirm` *(bool, optional, default: false)*: Required confirmation flag in Safe Mode for start/stop.
- **Outputs (`ClusterOperationResult`):**
  - Cluster upgrade operation status and details.

---

### 180. `ovirt_vm_watchdog_list`

List hardware watchdog devices attached to a virtual machine.

- **Inputs:**
  - `name_or_id` *(string, required)*: VM display name or UUID.
- **Outputs (`list[VmWatchdogInfo]`):**
  - List of watchdog devices with model ('i6300esb', 'diag288') and action ('reset', 'poweroff', 'pause', 'dump', 'none').

---

### 181. `ovirt_vm_watchdog_add`

Add a virtual hardware watchdog device to a virtual machine.

- **Inputs:**
  - `name_or_id` *(string, required)*: VM display name or UUID.
  - `model` *(string, optional, default: 'i6300esb')*: Watchdog hardware model ('i6300esb' or 'diag288').
  - `action` *(string, optional, default: 'reset')*: Expiration action ('reset', 'poweroff', 'pause', 'dump', 'none').
  - `dry_run` *(bool, optional, default: false)*: Simulates adding watchdog device.
- **Outputs (`VmHardwareResult`):**
  - Hardware device result and configuration confirmation.

---

### 182. `ovirt_vm_watchdog_remove`

Remove a watchdog device from a virtual machine.

- **Inputs:**
  - `name_or_id` *(string, required)*: VM display name or UUID.
  - `watchdog_id` *(string, optional)*: Specific watchdog device UUID (defaults to first watchdog found).
  - `dry_run` *(bool, optional, default: false)*: Simulates removal.
  - `confirm` *(bool, optional, default: false)*: Required confirmation flag in Safe Mode.
- **Outputs (`VmHardwareResult`):**
  - Hardware device result and removal confirmation.

---

### 183. `ovirt_vm_host_device_list`

List physical host devices (SR-IOV, GPU, PCI passthrough) attached to a virtual machine.

- **Inputs:**
  - `name_or_id` *(string, required)*: VM display name or UUID.
- **Outputs (`list[VmHostDeviceInfo]`):**
  - List of host devices with device name, vendor, product, driver, and IOMMU group.

---

### 184. `ovirt_vm_host_device_attach`

Attach a physical host device (PCI passthrough, SR-IOV vGPU) to a virtual machine.

- **Inputs:**
  - `name_or_id` *(string, required)*: VM display name or UUID.
  - `host_device_name` *(string, required)*: System name of the host device (e.g. 'pci_0000_00_16_3').
  - `dry_run` *(bool, optional, default: false)*: Simulates attachment.
- **Outputs (`VmHardwareResult`):**
  - Hardware device result and attachment status.

---

### 185. `ovirt_vm_host_device_detach`

Detach a physical host device from a virtual machine.

- **Inputs:**
  - `name_or_id` *(string, required)*: VM display name or UUID.
  - `host_device_name` *(string, required)*: System name of the host device to detach.
  - `dry_run` *(bool, optional, default: false)*: Simulates detachment.
  - `confirm` *(bool, optional, default: false)*: Required confirmation flag in Safe Mode.
- **Outputs (`VmHardwareResult`):**
  - Hardware device result and detachment status.

---

### 186. `ovirt_vm_snapshot_clone`

Create a new independent virtual machine cloned directly from an existing point-in-time snapshot.

- **Inputs:**
  - `name_or_id` *(string, required)*: Source VM display name or UUID.
  - `snapshot_id` *(string, required)*: UUID of the snapshot to clone from.
  - `new_name` *(string, required)*: Display name for the newly cloned virtual machine.
  - `cluster` *(string, optional)*: Optional target cluster name or UUID (defaults to source VM's cluster).
  - `wait` *(bool, optional, default: false)*: Waits synchronously until the new VM finishes cloning and reaches 'down' status.
  - `timeout_seconds` *(integer, optional, default: 180)*: Maximum wait timeout.
  - `dry_run` *(bool, optional, default: false)*: Simulates snapshot clone without creating the VM.
- **Outputs (`VmCloneResult`):**
  - Source VM ID/name, cloned VM ID/name, and operation confirmation message.

---

### 187. `ovirt_scheduling_policy_list`

List all workload scheduling policies defined in oVirt / OLVM (e.g. `evenly_distributed`, `power_saving`, `vm_evenly_distributed`, `cluster_maintenance`, `none`) along with default properties and lock status.

- **Inputs:**
  - `search` *(string, optional)*: Free-text search filter for policy name or description.
- **Outputs:** `list[SchedulingPolicySummary]`
  - `id`: Scheduling policy UUID.
  - `name`: Scheduling policy name.
  - `description`: Descriptive explanation of policy behavior.
  - `is_default`: Whether this is the system default policy.
  - `is_locked`: Whether this is a built-in immutable policy.
  - `properties`: Default threshold key-value properties.

---

### 188. `ovirt_scheduling_policy_get`

Retrieve detailed parameters, configurable threshold properties (e.g. `HighUtilization`, `LowUtilization`, `CpuOverCommitDurationMinutes`), and internal filter/weight/load-balancing policy units for a specific scheduling policy by name or UUID.

- **Inputs:**
  - `name_or_id` *(string, required)*: Scheduling policy name or UUID.
- **Outputs:** `SchedulingPolicyDetail`
  - `id`: Scheduling policy UUID.
  - `name`: Scheduling policy name.
  - `description`: Detailed description.
  - `is_default`: Whether this is the system default policy.
  - `is_locked`: Whether built-in immutable policy.
  - `properties`: Configured threshold key-value properties.
  - `filters`: Attached filter policy unit IDs.
  - `weights`: Attached weighting policy unit IDs.
  - `balances`: Attached load-balancing policy unit IDs.

---

### 189. `ovirt_datacenter_update`

Update configuration settings of an existing Data Center (display name, description, comment, compatibility version, or quota enforcement mode).

- **Inputs:**
  - `name_or_id` *(string, required)*: Target Data Center name or UUID.
  - `name` *(string, optional)*: Updated display name.
  - `description` *(string, optional)*: Updated description text.
  - `comment` *(string, optional)*: Updated administrative comment.
  - `compatibility_version` *(string, optional)*: Compatibility level version string (e.g. `"4.7"`).
  - `quota_mode` *(string, optional)*: Quota enforcement mode (`"disabled"`, `"audit"`, `"enabled"`).
  - `mac_pool_id` *(string, optional)*: Default MAC pool UUID.
  - `dry_run` *(bool, optional, default: false)*: Simulates update without persisting changes.
- **Outputs (`DataCenterDetail`):**
  - Updated Data Center technical specification.

---

### 190. `ovirt_disk_update`

Update metadata and attributes of an existing virtual disk (alias / display name, description, `wipe_after_delete` zeroing flag, `shareable` multi-VM attachment flag, or `read_only` flag). Enforces pre-flight status guard requiring the disk to be in `ok` state.

- **Inputs:**
  - `name_or_id` *(string, required)*: Virtual disk name/alias or UUID.
  - `alias` *(string, optional)*: New alias / display name for the disk.
  - `description` *(string, optional)*: Updated disk description.
  - `wipe_after_delete` *(bool, optional)*: Enable or disable disk zeroing upon deletion.
  - `shareable` *(bool, optional)*: Whether disk can be concurrently attached to multiple VMs.
  - `read_only` *(bool, optional)*: Whether disk is mounted as read-only.
  - `dry_run` *(bool, optional, default: false)*: Simulates update without persisting changes.
- **Outputs (`DiskDetail`):**
  - Updated virtual disk detail representation.

---

### 191. `ovirt_host_stop`

Stop and power off a hypervisor host via out-of-band power management fencing (IPMI, iLO, DRAC, or VMware SOAP).

- **Enterprise Safety Matrix ("Guard-Before-Act"):**
  1. *Maintenance Gate:* Host MUST be in `maintenance` status. Strictly blocks if host is `up`, `preparing_for_maintenance`, or in a transitional state.
  2. *Zero VMs Gate:* Active running virtual machines count MUST be exactly `0`.
  3. *Power Management Gate:* Verifies that physical out-of-band fencing is configured and enabled in oVirt / OLVM.
  4. *Safe Mode Gate:* Destructive action requiring explicit confirmation (`confirm=True`) or `dry_run=True`.
- **Inputs:**
  - `name_or_id` *(string, required)*: Display name or UUID of the hypervisor host.
  - `confirm` *(bool, optional, default: false)*: Explicit confirmation flag required in Safe Mode (`MCP_SAFE_MODE=true`).
  - `wait` *(bool, optional, default: false)*: Blocks synchronously until the host reaches `down` state.
  - `timeout_seconds` *(integer, optional, default: 300)*: Maximum wait duration.
  - `dry_run` *(bool, optional, default: false)*: Simulates safety gate validation without triggering fence power-off.
- **Outputs (`HostLifecycleResult`):**
  - Host UUID, host name, action (`"stop"`), previous status, current status, active VMs count, dry-run indicator, and outcome message.

**Example Output:**
```json
{
  "success": true,
  "action": "stop",
  "host_id": "7a3f4e21-0b89-4d8b-b1a3-2c4e5f6a7b8c",
  "host_name": "node02.example.com",
  "previous_status": "maintenance",
  "current_status": "down",
  "active_vms_count": 0,
  "dry_run": false,
  "message": "Host 'node02.example.com' stopped successfully via power management fencing (status: down)."
}
```

---

### 192. `ovirt_host_start`

Power on a stopped hypervisor host via out-of-band power management fencing (IPMI, iLO, DRAC, or VMware SOAP).

- **Enterprise Safety Matrix ("Guard-Before-Act"):**
  1. *Status Gate:* Host MUST be in `down` status. Idempotently reports success if already `up`.
  2. *Power Management Gate:* Verifies that out-of-band fencing is configured and enabled.
  3. *Safe Mode Gate:* Destructive action requiring explicit confirmation (`confirm=True`) or `dry_run=True`.
- **Inputs:**
  - `name_or_id` *(string, required)*: Display name or UUID of the hypervisor host.
  - `confirm` *(bool, optional, default: false)*: Explicit confirmation flag required in Safe Mode (`MCP_SAFE_MODE=true`).
  - `wait` *(bool, optional, default: false)*: Blocks synchronously until the host powers on and reaches `up` or `maintenance`.
  - `timeout_seconds` *(integer, optional, default: 300)*: Maximum wait duration.
  - `dry_run` *(bool, optional, default: false)*: Simulates safety gate validation without triggering power-on.
- **Outputs (`HostLifecycleResult`):**
  - Host UUID, host name, action (`"start"`), previous status, current status, active VMs count, dry-run indicator, and outcome message.

**Example Output:**
```json
{
  "success": true,
  "action": "start",
  "host_id": "7a3f4e21-0b89-4d8b-b1a3-2c4e5f6a7b8c",
  "host_name": "node02.example.com",
  "previous_status": "down",
  "current_status": "up",
  "active_vms_count": 0,
  "dry_run": false,
  "message": "Host 'node02.example.com' powered on successfully via fence agent (status: up)."
}
```

---

### 193. `ovirt_host_fence_test`

Probe and test out-of-band power management / fence connectivity and query current physical power state (`on`, `off`, `unknown`) from the fence agent without altering host state.

- **Inputs:**
  - `name_or_id` *(string, required)*: Display name or UUID of the hypervisor host.
- **Outputs (`HostFenceTestResult`):**
  - `host_id`: Hypervisor host UUID.
  - `host_name`: Hypervisor host display name or FQDN.
  - `power_management_enabled`: Whether power management is enabled in oVirt / OLVM.
  - `test_succeeded`: Whether the fence agent connectivity probe succeeded.
  - `power_status`: Hardware power status (`"on"`, `"off"`, `"unknown"`).
  - `message`: Diagnostic message explaining probe results or failure reasons.

**Example Output:**
```json
{
  "host_id": "7a3f4e21-0b89-4d8b-b1a3-2c4e5f6a7b8c",
  "host_name": "node02.example.com",
  "power_management_enabled": true,
  "test_succeeded": true,
  "power_status": "on",
  "message": "Power management test for host 'node02.example.com' succeeded. Reported status: on."
}
```

---

### 194. `ovirt_host_power_management_update`

Enable, disable, or configure out-of-band power management settings for a hypervisor host (fencing enablement, automatic power management / power-saving policy participation, and kdump detection).

- **Enterprise Safety Matrix:**
  - Enforces read-only restrictions and supports `dry_run=True` simulation.
- **Inputs:**
  - `name_or_id` *(string, required)*: Display name or UUID of the hypervisor host.
  - `enabled` *(bool, optional)*: Enable or disable out-of-band power management.
  - `automatic_pm_enabled` *(bool, optional)*: Allow the cluster policy to automatically power off host during low utilization.
  - `kdump_detection` *(bool, optional)*: Enable or disable kernel crashdump detection before fencing.
  - `dry_run` *(bool, optional, default: false)*: Simulates configuration update without applying changes.
- **Outputs (`HostPowerManagementResult`):**
  - Outcome details and updated power management configuration summary.

**Example Output:**
```json
{
  "success": true,
  "host_id": "7a3f4e21-0b89-4d8b-b1a3-2c4e5f6a7b8c",
  "host_name": "node02.example.com",
  "enabled": true,
  "automatic_pm_enabled": true,
  "kdump_detection": true,
  "dry_run": false,
  "message": "Power management updated successfully for host 'node02.example.com'."
}
```

---

### 195. `ovirt_host_fence_agent_list`

List all out-of-band power management fence agents configured for a hypervisor host (IPMI, iLO, DRAC, Cisco UCS, VMware SOAP, etc.) including agent order, IP address, port, and agent-specific options.

- **Inputs:**
  - `name_or_id` *(string, required)*: Display name or UUID of the hypervisor host.
- **Outputs:** `list[FenceAgentInfo]`
  - `id`: Fence agent UUID.
  - `type`: Agent type (e.g. `"ipmilan"`, `"drac7"`, `"ilo4"`, `"vmware_soap"`).
  - `address`: IP address or FQDN of the fence device / BMC.
  - `username`: Management console login identity.
  - `order`: Primary (1) or secondary (2) agent priority.
  - `port`: Management TCP/UDP port number if non-default.
  - `options`: Additional agent options (e.g. `"slot=node02,ssl_insecure=1"`).
  - `concurrent`: Whether this agent must be triggered concurrently with others.
  - `encrypt_options`: Whether options are encrypted.

**Example Output:**
```json
[
  {
    "id": "e42cfb8a-8c31-4191-8846-fcad77b5dcb0",
    "type": "ipmilan",
    "address": "192.0.2.150",
    "username": "ipmi_admin",
    "order": 1,
    "port": 623,
    "options": "lanplus=1",
    "concurrent": false,
    "encrypt_options": false
  }
]
```

---

### 196. `ovirt_host_fence_agent_create`

Add and configure a new out-of-band fence agent for a hypervisor host. Supports standard IPMI, Dell iDRAC, HPE iLO, and VMware SOAP agents.

- **Inputs:**
  - `name_or_id` *(string, required)*: Display name or UUID of the hypervisor host.
  - `type` *(string, required)*: Fence agent type (e.g. `'ipmilan'`, `'drac7'`, `'ilo4'`, `'vmware_soap'`).
  - `address` *(string, required)*: IP address or FQDN of the BMC or management controller.
  - `username` *(string, required)*: Authentication username.
  - `password` *(string, required)*: Authentication password.
  - `order` *(integer, optional, default: 1)*: Priority order (1 for primary, 2 for secondary).
  - `port` *(integer, optional)*: Management port number (e.g. 623 for IPMI).
  - `options` *(string, optional)*: Comma-separated agent options (e.g. `'slot=node02,ssl_insecure=1'`).
  - `concurrent` *(bool, optional, default: false)*: Whether agent acts concurrently.
  - `encrypt_options` *(bool, optional, default: false)*: Encrypt agent options in database.
  - `dry_run` *(bool, optional, default: false)*: Simulates agent creation without persisting to engine.
- **Outputs (`FenceAgentResult`):**
  - Operation success, agent ID, host ID, host name, action (`"create"`), and confirmation message.

**Example Output:**
```json
{
  "success": true,
  "action": "create",
  "agent_id": "e42cfb8a-8c31-4191-8846-fcad77b5dcb0",
  "host_id": "7a3f4e21-0b89-4d8b-b1a3-2c4e5f6a7b8c",
  "host_name": "node02.example.com",
  "dry_run": false,
  "message": "Fence agent 'e42cfb8a-8c31-4191-8846-fcad77b5dcb0' of type 'ipmilan' created successfully for host 'node02.example.com'."
}
```

---

### 197. `ovirt_host_fence_agent_delete`

Delete an existing out-of-band fence agent from a hypervisor host.

- **Enterprise Safety Matrix:**
  - Destructive action in Safe Mode requiring explicit `confirm=True` or `dry_run=True`.
- **Inputs:**
  - `name_or_id` *(string, required)*: Display name or UUID of the hypervisor host.
  - `agent_id` *(string, required)*: UUID of the fence agent to remove.
  - `confirm` *(bool, optional, default: false)*: Explicit confirmation flag required in Safe Mode.
  - `dry_run` *(bool, optional, default: false)*: Simulates agent deletion without modifying host configuration.
- **Outputs (`FenceAgentResult`):**
  - Operation success, agent ID, host ID, host name, action (`"delete"`), and confirmation message.

**Example Output:**
```json
{
  "success": true,
  "action": "delete",
  "agent_id": "e42cfb8a-8c31-4191-8846-fcad77b5dcb0",
  "host_id": "7a3f4e21-0b89-4d8b-b1a3-2c4e5f6a7b8c",
  "host_name": "node02.example.com",
  "dry_run": false,
  "message": "Fence agent 'e42cfb8a-8c31-4191-8846-fcad77b5dcb0' deleted successfully from host 'node02.example.com'."
}
```





