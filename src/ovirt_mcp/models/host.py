"""Pydantic data models for oVirt / OLVM Hypervisor Host infrastructure."""

from typing import Any

from pydantic import BaseModel, Field


class HostSummary(BaseModel):
    """Compact summary of a hypervisor host for inventory listings."""

    id: str = Field(description="UUID of the hypervisor host")
    name: str = Field(description="Display name / FQDN of the host")
    status: str = Field(
        description="Host operational status: 'up', 'maintenance', 'down', 'non_operational', etc."
    )
    cluster_name: str = Field(description="Parent cluster name")
    cluster_id: str | None = Field(default=None, description="Parent cluster UUID")
    address: str = Field(description="IP address or resolvable hostname of the host")
    active_vms_count: int = Field(
        default=0, description="Number of virtual machines currently running on this host"
    )
    spm_status: str = Field(
        default="none",
        description="Storage Pool Manager role: 'spm', 'contending', or 'none'",
    )
    is_nested: bool = Field(
        default=False,
        description="True if the hypervisor is virtualized (nested inside VMware, KVM, etc.)",
    )
    cpu_model: str | None = Field(default=None, description="CPU model name detected by engine")
    cpu_cores: int = Field(default=1, description="Total physical CPU cores")
    cpu_sockets: int = Field(default=1, description="Physical CPU sockets count")
    total_memory_gb: float = Field(default=0.0, description="Total physical RAM in GB")
    update_available: bool | None = Field(
        default=None, description="Whether OS or package updates are available for this host"
    )
    reinstallation_required: bool | None = Field(
        default=None,
        description="True if the host requires reinstallation (e.g. out of sync VDSM, certs, or packages).",
    )
    status_detail: str | None = Field(
        default=None,
        description="Detailed reason for current host status (e.g. why host is non-operational).",
    )
    external_status: str | None = Field(
        default=None,
        description="External health status: 'ok', 'info', 'warning', 'error'.",
    )
    iscsi_initiator_name: str | None = Field(
        default=None,
        description="Host iSCSI initiator name / IQN (e.g. 'iqn.1994-05.com.redhat:...').",
    )
    comment: str | None = Field(default=None, description="Free-text comment on the host")
    description: str | None = Field(default=None, description="Description of the host")
    kdump_status: str | None = Field(
        default=None, description="Kernel crash dumping status (e.g. 'disabled', 'enabled')"
    )
    auto_numa_status: str | None = Field(
        default=None, description="Auto-NUMA balancing status (e.g. 'disable', 'enable')"
    )


class HostHardwareInfo(BaseModel):
    """Host physical or virtual hardware manufacturing details."""

    manufacturer: str | None = Field(
        default=None, description="Hardware vendor (e.g. 'VMware, Inc.', 'Dell Inc.')"
    )
    product_name: str | None = Field(default=None, description="Server product name / model")
    version: str | None = Field(default=None, description="Hardware / chassis version")
    serial_number: str | None = Field(default=None, description="Chassis serial number")
    uuid: str | None = Field(default=None, description="System hardware UUID")


class HostOSInfo(BaseModel):
    """Host operating system and virtualization stack versions."""

    os_type: str | None = Field(default=None, description="Operating system distribution")
    os_version: str | None = Field(default=None, description="OS release version")
    kernel_version: str | None = Field(default=None, description="Linux kernel release")
    kvm_version: str | None = Field(default=None, description="KVM hypervisor version")
    libvirt_version: str | None = Field(
        default=None, description="libvirt management daemon version"
    )
    vdsm_version: str | None = Field(default=None, description="oVirt / VDSM node agent version")


class HostPowerManagement(BaseModel):
    """Out-of-band power management and fencing configuration."""

    enabled: bool = Field(
        default=False, description="Whether IPMI / fencing power management is enabled"
    )
    pm_type: str | None = Field(
        default=None, description="Fence agent type (e.g. 'ipmilan', 'drac7', 'ilo4')"
    )
    address: str | None = Field(default=None, description="Management controller IP / FQDN")
    username: str | None = Field(default=None, description="Management controller user")
    automatic_pm_enabled: bool = Field(
        default=False, description="Whether engine automatically controls fencing"
    )


class HostStats(BaseModel):
    """Real-time performance and telemetry statistics for a hypervisor host."""

    host_id: str = Field(description="UUID of the hypervisor host")
    host_name: str = Field(description="Display name of the host")
    status: str = Field(description="Host operational status")
    active_vms_count: int = Field(default=0, description="Running virtual machines count")
    cpu_usage_percent: float = Field(
        default=0.0, description="Total active CPU utilization percentage (0-100%)"
    )
    cpu_user_percent: float = Field(
        default=0.0, description="CPU user space utilization percentage"
    )
    cpu_system_percent: float = Field(
        default=0.0, description="CPU kernel space utilization percentage"
    )
    cpu_idle_percent: float = Field(default=100.0, description="CPU idle percentage")
    cpu_load_avg_5m: float = Field(default=0.0, description="5-minute system load average")
    memory_total_gb: float = Field(default=0.0, description="Total physical RAM in GB")
    memory_used_gb: float = Field(default=0.0, description="Physically consumed RAM in GB")
    memory_free_gb: float = Field(default=0.0, description="Unallocated RAM in GB")
    memory_used_percent: float = Field(default=0.0, description="Memory consumption percentage")
    swap_total_mb: float = Field(default=0.0, description="Total swap space in MB")
    swap_used_mb: float = Field(default=0.0, description="Active swap consumed in MB")
    boot_time: str | None = Field(default=None, description="Host system boot timestamp")


class HostDetail(BaseModel):
    """Full detailed configuration and state of a hypervisor host."""

    id: str = Field(description="UUID of the hypervisor host")
    name: str = Field(description="Display name / FQDN of the host")
    status: str = Field(description="Current operational status")
    cluster_name: str = Field(description="Parent cluster name")
    cluster_id: str = Field(description="Parent cluster UUID")
    address: str = Field(description="Management IP / hostname")
    ssh_port: int = Field(default=22, description="SSH daemon port")
    vdsm_port: int | None = Field(
        default=None, description="Host management daemon (VDSM) port, typically 54321"
    )
    active_vms_count: int = Field(default=0, description="Running virtual machines count")
    spm_status: str = Field(default="none", description="SPM role status")
    is_nested: bool = Field(default=False, description="Whether host is nested virtualized")
    cpu_model: str | None = Field(default=None, description="CPU model name")
    cpu_sockets: int = Field(default=1, description="CPU sockets")
    cpu_cores: int = Field(default=1, description="CPU cores")
    cpu_threads: int = Field(default=1, description="CPU threads")
    total_memory_gb: float = Field(default=0.0, description="Total physical RAM in GB")
    max_scheduling_memory_gb: float = Field(
        default=0.0, description="Available scheduling RAM in GB"
    )
    hardware: HostHardwareInfo = Field(
        default_factory=HostHardwareInfo, description="Hardware manufacturing info"
    )
    os: HostOSInfo = Field(
        default_factory=HostOSInfo, description="Operating system and virtualization stack"
    )
    power_management: HostPowerManagement = Field(
        default_factory=HostPowerManagement, description="Out-of-band power management / fencing"
    )
    nics_count: int = Field(default=0, description="Physical network interfaces count")
    numa_nodes_count: int = Field(default=0, description="NUMA architecture nodes count")
    update_available: bool | None = Field(
        default=None, description="Whether OS or package updates are available for this host"
    )
    reinstallation_required: bool | None = Field(
        default=None,
        description="True if the host requires reinstallation (e.g. out of sync VDSM, certs, or packages).",
    )
    status_detail: str | None = Field(
        default=None,
        description="Detailed reason for current host status (e.g. why host is non-operational).",
    )
    external_status: str | None = Field(
        default=None,
        description="External health status: 'ok', 'info', 'warning', 'error'.",
    )
    iscsi_initiator_name: str | None = Field(
        default=None,
        description="Host iSCSI initiator name / IQN (e.g. 'iqn.1994-05.com.redhat:...').",
    )
    comment: str | None = Field(default=None, description="Free-text comment on the host")
    description: str | None = Field(default=None, description="Description of the host")
    kdump_status: str | None = Field(
        default=None, description="Kernel crash dumping status (e.g. 'disabled', 'enabled')"
    )
    auto_numa_status: str | None = Field(
        default=None, description="Auto-NUMA balancing status (e.g. 'disable', 'enable')"
    )
    se_linux: str | None = Field(
        default=None, description="SELinux mode on host ('enforcing', 'permissive', 'disabled')"
    )
    hosted_engine: bool | None = Field(
        default=None, description="Whether host is configured for hosted engine"
    )
    transparent_huge_pages: bool | None = Field(
        default=None, description="Whether transparent huge pages are enabled"
    )
    type: str | None = Field(
        default=None, description="Host virtualization type (e.g. 'rhel', 'ovirt_node')"
    )
    protocol: str | None = Field(
        default=None, description="Communication protocol (e.g. 'stomp', 'xml')"
    )
    numa_supported: bool | None = Field(
        default=None, description="Whether host hardware supports NUMA architecture"
    )
    stats: HostStats | None = Field(
        default=None, description="Real-time performance and telemetry statistics"
    )


class HostNicLldpElement(BaseModel):
    """Raw or decoded Link Layer Discovery Protocol (LLDP) TLV element received on a host NIC."""

    name: str | None = Field(
        default=None,
        description="LLDP element or TLV name (e.g. 'Chassis ID', 'Port ID', 'System Name').",
    )
    type: int | None = Field(
        default=None,
        description="LLDP TLV type code (e.g. 1=Chassis ID, 2=Port ID, 5=System Name).",
    )
    oui: int | None = Field(default=None, description="Organizationally Unique Identifier (OUI).")
    subtype: int | None = Field(default=None, description="Subtype code for the TLV.")
    properties: dict[str, str] = Field(
        default_factory=dict,
        description="Key-value properties decoded from the LLDP TLV element.",
    )


class HostNicLldpInfo(BaseModel):
    """Decoded LLDP neighbor data exposing connected switch port and chassis details."""

    chassis_id: str | None = Field(
        default=None, description="Switch chassis identifier / MAC address."
    )
    port_id: str | None = Field(
        default=None,
        description=(
            "Physical switch port identifier connected to this host NIC "
            "(e.g. 'GigabitEthernet1/0/24', '1/1/2')."
        ),
    )
    port_description: str | None = Field(
        default=None, description="Configured description on the switch port."
    )
    system_name: str | None = Field(default=None, description="Switch hostname or system name.")
    system_description: str | None = Field(
        default=None, description="Switch hardware vendor, model, and OS firmware."
    )
    management_address: str | None = Field(
        default=None, description="Switch management IP address."
    )
    elements: list[HostNicLldpElement] = Field(
        default_factory=list,
        description="List of raw or parsed LLDP information elements.",
    )


class HostNicInfo(BaseModel):
    """Physical network interface card (pNIC) on a hypervisor host."""

    id: str = Field(description="UUID of the network interface device")
    name: str = Field(description="Interface name (e.g. 'eth0', 'ens192', 'bond0')")
    mac_address: str | None = Field(default=None, description="Physical MAC hardware address")
    speed_mbps: int | None = Field(
        default=None, description="Link speed in megabits per second (e.g. 10000)"
    )
    status: str = Field(default="unknown", description="Link operational status ('up', 'down')")
    ip_addresses: list[str] = Field(
        default_factory=list, description="Configured IPv4/IPv6 addresses"
    )
    network_name: str | None = Field(default=None, description="Attached logical network name")
    bridged: bool = Field(
        default=False, description="Whether this interface participates in a bridged network"
    )
    bonding_slaves: list[str] = Field(
        default_factory=list, description="Slave interfaces if this is a bond"
    )
    lldp: HostNicLldpInfo | None = Field(
        default=None,
        description="LLDP neighbor information exposing connected switch chassis and port ID.",
    )


class HostNumaNodeInfo(BaseModel):
    """Host Non-Uniform Memory Access (NUMA) node topology."""

    index: int = Field(description="NUMA node index (0, 1, ...)")
    memory_mb: int = Field(default=0, description="RAM memory allocated to this NUMA node in MB")
    cpu_cores: list[int] = Field(
        default_factory=list, description="CPU core indices belonging to this NUMA node"
    )


class HostDeviceInfo(BaseModel):
    """Host hardware or PCI bus device (SR-IOV, GPU, HBA)."""

    id: str = Field(description="Device identifier / PCI address (e.g. 'pci_0000_00_16_3')")
    name: str = Field(description="Device system name")
    product: str | None = Field(default=None, description="Product description")
    vendor: str | None = Field(default=None, description="Hardware vendor name")
    driver: str | None = Field(default=None, description="Active Linux kernel driver module")
    iommu_group: int | None = Field(default=None, description="IOMMU group for PCI passthrough")


class HostEvent(BaseModel):
    """Operational audit log event concerning a hypervisor host."""

    id: str = Field(description="Event identifier")
    code: int = Field(description="oVirt internal event code")
    severity: str = Field(description="Event severity: 'normal', 'warning', 'error', 'alert'")
    description: str = Field(description="Event audit message")
    timestamp: str | None = Field(default=None, description="ISO timestamp of event occurrence")


class HostLifecycleResult(BaseModel):
    """Result of a hypervisor host lifecycle mutation (maintenance, activate, restart)."""

    success: bool = Field(description="Whether the host operation succeeded")
    action: str = Field(description="Executed action: 'maintenance', 'activate', 'restart'")
    host_id: str = Field(description="UUID of the hypervisor host")
    host_name: str = Field(description="Display name / FQDN of the host")
    previous_status: str = Field(description="Status of the host prior to the action")
    current_status: str = Field(description="Status of the host after initiation or completion")
    active_vms_count: int = Field(default=0, description="Virtual machines remaining on the host")
    dry_run: bool = Field(
        default=False,
        description="Whether this host operation was simulated in dry_run mode without execution",
    )
    message: str = Field(description="Human-readable summary of outcome and safety checks")


class HostUpgradeCheckResult(BaseModel):
    """Result of checking for host software and OS upgrades."""

    success: bool = Field(description="Whether the upgrade check was initiated or completed")
    host_id: str = Field(description="UUID of the hypervisor host")
    host_name: str = Field(description="Display name / FQDN of the host")
    status: str = Field(description="Current operational status of the host")
    update_available: bool = Field(
        description="Whether OS/package updates are available for this host"
    )
    message: str = Field(description="Human-readable outcome description")


class HostUpgradeResult(BaseModel):
    """Result of initiating an OS and package upgrade on a hypervisor host."""

    success: bool = Field(description="Whether the host upgrade was initiated")
    action: str = Field(default="upgrade", description="Executed action ('upgrade')")
    host_id: str = Field(description="UUID of the hypervisor host")
    host_name: str = Field(description="Display name / FQDN of the host")
    status: str = Field(description="Status of the host ('maintenance', etc.)")
    reboot_requested: bool = Field(
        default=True, description="Whether host reboot was requested after upgrade"
    )
    dry_run: bool = Field(default=False, description="Whether this was a dry-run simulation")
    message: str = Field(description="Human-readable outcome and upgrade instructions")


class HostInstallResult(BaseModel):
    """Result of initiating an installation or reinstallation on a hypervisor host."""

    success: bool = Field(description="Whether the install/reinstall operation was initiated")
    action: str = Field(
        default="reinstall", description="Executed action ('install' or 'reinstall')"
    )
    host_id: str = Field(description="UUID of the hypervisor host")
    host_name: str = Field(description="Display name / FQDN of the host")
    status: str = Field(
        description="Current status of the host ('installing', 'maintenance', etc.)"
    )
    reboot_requested: bool = Field(
        default=True, description="Whether host reboot was requested after installation"
    )
    activate_on_finish: bool = Field(
        default=True, description="Whether host will be automatically activated after install"
    )
    message: str = Field(description="Human-readable outcome description")
    dry_run: bool = Field(default=False, description="Whether this was a dry-run simulation")


class HostCreateResult(BaseModel):
    """Result of adding and enrolling a new hypervisor host into an oVirt / OLVM cluster."""

    success: bool = Field(description="Whether host addition was initiated.")
    host_id: str = Field(description="UUID of the newly created hypervisor host.")
    host_name: str = Field(description="Display name / FQDN of the host.")
    address: str = Field(description="Management IP or FQDN of the host.")
    cluster_id: str = Field(description="UUID of the target cluster.")
    cluster_name: str = Field(description="Name of the target cluster.")
    status: str = Field(
        description="Initial status of the host ('installing', 'maintenance', 'up', etc.)."
    )
    dry_run: bool = Field(default=False, description="Whether this was a dry-run simulation.")
    message: str = Field(description="Human-readable outcome description.")


class HostDeleteResult(BaseModel):
    """Result of permanently removing/deleting a hypervisor host from oVirt / OLVM."""

    success: bool = Field(description="Whether the host removal succeeded.")
    host_id: str = Field(description="UUID of the removed hypervisor host.")
    host_name: str = Field(description="Display name / FQDN of the removed host.")
    force: bool = Field(default=False, description="Whether force removal was requested.")
    dry_run: bool = Field(
        default=False,
        description="Whether this action was simulated in dry_run mode without execution.",
    )
    message: str = Field(description="Human-readable outcome description.")


class FenceAgentInfo(BaseModel):
    """Configuration and telemetry of a fence agent associated with a hypervisor host."""

    id: str = Field(description="UUID of the fence agent.")
    host_id: str = Field(description="UUID of the parent hypervisor host.")
    order: int | None = Field(
        default=None, description="Execution priority order (1 = primary, 2 = secondary)."
    )
    type: str | None = Field(
        default=None,
        description="Fence agent type (e.g. 'ipmilan', 'drac7', 'ilo4', 'apc').",
    )
    address: str | None = Field(
        default=None,
        description="IP address or FQDN of the management controller / BMC.",
    )
    username: str | None = Field(
        default=None, description="Username for BMC / IPMI authentication."
    )
    port: int | None = Field(default=None, description="Management port (e.g. 623 for IPMI).")
    options: str | None = Field(
        default=None, description="Custom options string (e.g. 'lanplus=1', 'slot=7')."
    )
    concurrent: bool | None = Field(
        default=None,
        description="Whether this agent can be executed concurrently with others.",
    )
    encrypt_options: bool | None = Field(
        default=None, description="Whether agent options should be encrypted."
    )


class FenceAgentResult(BaseModel):
    """Result of creating, modifying, or deleting a fence agent on a hypervisor host."""

    success: bool = Field(description="Whether the fence agent operation succeeded.")
    action: str = Field(description="Action executed: 'create', 'update', or 'delete'.")
    host_id: str = Field(description="UUID of the parent hypervisor host.")
    agent_id: str | None = Field(default=None, description="UUID of the affected fence agent.")
    agent_type: str | None = Field(default=None, description="Type of the fence agent.")
    dry_run: bool = Field(
        default=False, description="Whether this action was simulated in dry_run mode."
    )
    message: str = Field(description="Human-readable outcome description.")


class HostFenceTestResult(BaseModel):
    """Result of querying or testing out-of-band power management / fence connectivity."""

    success: bool = Field(description="Whether the power management status probe succeeded.")
    host_id: str = Field(description="UUID of the hypervisor host.")
    host_name: str = Field(description="Display name / FQDN of the host.")
    power_status: str | None = Field(
        default=None,
        description="Power state reported by fence agent ('on', 'off', or 'unknown').",
    )
    message: str = Field(description="Human-readable status or diagnostic error message.")
    details: dict[str, Any] = Field(
        default_factory=dict, description="Diagnostic details or error logs."
    )


class HostPowerManagementResult(BaseModel):
    """Result of updating host power management configuration."""

    success: bool = Field(description="Whether the configuration update succeeded.")
    host_id: str = Field(description="UUID of the hypervisor host.")
    host_name: str = Field(description="Display name / FQDN of the host.")
    enabled: bool = Field(description="Whether power management is enabled.")
    automatic_pm_enabled: bool = Field(
        description="Whether engine automatic power management is enabled."
    )
    kdump_detection: bool = Field(description="Whether kdump detection is enabled.")
    dry_run: bool = Field(
        default=False, description="Whether this action was simulated in dry_run mode."
    )
    message: str = Field(description="Human-readable outcome description.")


class HostStorageConnectionInfo(BaseModel):
    """Storage domain or SAN/block connection visible to a hypervisor host."""

    id: str = Field(description="UUID of the host storage object.")
    name: str = Field(description="Display name of the storage resource (empty for raw LUN/SAN).")
    type: str | None = Field(
        default=None, description="Storage type (e.g. 'nfs', 'iscsi', 'fcp', 'localfs')."
    )
    address: str | None = Field(
        default=None, description="Optional storage server hostname or IP address."
    )
    target: str | None = Field(default=None, description="Optional iSCSI IQN target name.")
