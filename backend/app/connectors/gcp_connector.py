"""
GCP Cloud Connector using Google Cloud client libraries
"""
from google.cloud import compute_v1
from google.cloud import storage
from google.cloud import sql_v1
from google.cloud import resourcemanager_v3
from google.cloud import container_v1
from google.oauth2 import service_account
from google.api_core.exceptions import GoogleAPIError
from typing import Dict, List, Any, Optional
import asyncio
import logging
import json

from app.connectors.base import BaseCloudConnector

logger = logging.getLogger(__name__)


class GCPConnector(BaseCloudConnector):
    """GCP cloud connector implementation"""

    def __init__(self, credentials: Dict[str, Any], regions: Optional[List[str]] = None):
        super().__init__(credentials, regions)
        self.project_id = credentials.get("project_id")
        self.credentials_path = credentials.get("credentials_path")
        self.credentials_json = credentials.get("credentials_json")

        # Create credentials object
        if self.credentials_json:
            self.gcp_credentials = service_account.Credentials.from_service_account_info(
                json.loads(self.credentials_json)
            )
        elif self.credentials_path:
            self.gcp_credentials = service_account.Credentials.from_service_account_file(
                self.credentials_path
            )
        else:
            self.gcp_credentials = None

        self.regions = regions or ["us-central1", "us-east1", "europe-west1"]

    async def test_connection(self) -> bool:
        """Test GCP connection"""
        try:
            # Try to list instances to test connectivity
            compute_client = compute_v1.InstancesClient(credentials=self.gcp_credentials)
            request = compute_v1.AggregatedListInstancesRequest(project=self.project_id)

            await asyncio.get_event_loop().run_in_executor(
                None, lambda: list(compute_client.aggregated_list(request=request))
            )
            return True
        except Exception as e:
            logger.error(f"GCP connection test failed: {e}")
            return False

    async def collect_resources(self) -> List[Dict[str, Any]]:
        """Collect all GCP resources"""
        resources = []

        tasks = [
            self.collect_compute_instances(),
            self.collect_storage(),
            self.collect_databases(),
            self.collect_network_security(),
            self.collect_iam_policies(),
            self.collect_kubernetes(),
            self.collect_load_balancers(),
        ]

        results = await asyncio.gather(*tasks, return_exceptions=True)

        for result in results:
            if isinstance(result, list):
                resources.extend(result)
            elif isinstance(result, Exception):
                logger.error(f"Error collecting resources: {result}")

        return resources

    async def collect_compute_instances(self) -> List[Dict[str, Any]]:
        """Collect GCP Compute Engine instances"""
        resources = []

        try:
            compute_client = compute_v1.InstancesClient(credentials=self.gcp_credentials)

            # List instances across all zones
            request = compute_v1.AggregatedListInstancesRequest(project=self.project_id)

            instances = await asyncio.get_event_loop().run_in_executor(
                None, lambda: compute_client.aggregated_list(request=request)
            )

            for zone, response in instances:
                if not response.instances:
                    continue

                for instance in response.instances:
                    # Extract zone from self_link
                    zone_name = instance.zone.split("/")[-1] if instance.zone else "unknown"

                    config = {
                        "id": instance.id,
                        "name": instance.name,
                        "machine_type": instance.machine_type,
                        "status": instance.status,
                        "disks": [
                            {
                                "boot": disk.boot,
                                "device_name": disk.device_name,
                                "disk_encryption_key": disk.disk_encryption_key,
                            }
                            for disk in instance.disks
                        ],
                        "network_interfaces": [
                            {
                                "network": ni.network,
                                "subnetwork": ni.subnetwork,
                                "access_configs": [
                                    {"nat_ip": ac.nat_ip, "type": ac.type_}
                                    for ac in ni.access_configs
                                ],
                            }
                            for ni in instance.network_interfaces
                        ],
                        "service_accounts": [
                            {
                                "email": sa.email,
                                "scopes": list(sa.scopes),
                            }
                            for sa in instance.service_accounts
                        ],
                        "metadata": dict(instance.metadata.items) if instance.metadata else {},
                        "tags": list(instance.tags.items) if instance.tags else [],
                        "labels": dict(instance.labels) if instance.labels else {},
                    }

                    resource = self.format_resource(
                        provider="gcp",
                        service="compute",
                        resource_type="instance",
                        resource_id=str(instance.id),
                        region=zone_name,
                        resource_arn=instance.self_link,
                        configuration=config,
                        name=instance.name,
                        tags=dict(instance.labels) if instance.labels else {},
                    )
                    resources.append(resource)

            # Collect persistent disks
            disks_client = compute_v1.DisksClient(credentials=self.gcp_credentials)
            disks_request = compute_v1.AggregatedListDisksRequest(project=self.project_id)

            disks = await asyncio.get_event_loop().run_in_executor(
                None, lambda: disks_client.aggregated_list(request=disks_request)
            )

            for zone, response in disks:
                if not response.disks:
                    continue

                for disk in response.disks:
                    zone_name = disk.zone.split("/")[-1] if disk.zone else "unknown"

                    config = {
                        "id": disk.id,
                        "name": disk.name,
                        "size_gb": disk.size_gb,
                        "type": disk.type_,
                        "status": disk.status,
                        "disk_encryption_key": disk.disk_encryption_key,
                        "labels": dict(disk.labels) if disk.labels else {},
                    }

                    resource = self.format_resource(
                        provider="gcp",
                        service="compute",
                        resource_type="disk",
                        resource_id=str(disk.id),
                        region=zone_name,
                        resource_arn=disk.self_link,
                        configuration=config,
                        name=disk.name,
                        tags=dict(disk.labels) if disk.labels else {},
                    )
                    resources.append(resource)

        except Exception as e:
            logger.error(f"Error collecting GCP compute instances: {e}")

        return resources

    async def collect_storage(self) -> List[Dict[str, Any]]:
        """Collect GCP Cloud Storage buckets"""
        resources = []

        try:
            storage_client = storage.Client(
                project=self.project_id, credentials=self.gcp_credentials
            )

            # List all buckets
            buckets = await asyncio.get_event_loop().run_in_executor(
                None, lambda: list(storage_client.list_buckets())
            )

            for bucket in buckets:
                # Get IAM policy
                try:
                    policy = await asyncio.get_event_loop().run_in_executor(
                        None, bucket.get_iam_policy
                    )
                    iam_policy = {
                        "bindings": [
                            {"role": binding["role"], "members": list(binding["members"])}
                            for binding in policy.bindings
                        ]
                    }
                except Exception:
                    iam_policy = None

                config = {
                    "name": bucket.name,
                    "location": bucket.location,
                    "location_type": bucket.location_type,
                    "storage_class": bucket.storage_class,
                    "versioning_enabled": bucket.versioning_enabled,
                    "lifecycle_rules": [
                        {
                            "action": rule.get("action"),
                            "condition": rule.get("condition"),
                        }
                        for rule in bucket.lifecycle_rules
                    ],
                    "iam_configuration": {
                        "uniform_bucket_level_access_enabled": (
                            bucket.iam_configuration.uniform_bucket_level_access_enabled
                        ),
                        "public_access_prevention": (
                            bucket.iam_configuration.public_access_prevention
                        ),
                    },
                    "encryption": {
                        "default_kms_key_name": bucket.default_kms_key_name,
                    },
                    "iam_policy": iam_policy,
                    "labels": dict(bucket.labels) if bucket.labels else {},
                }

                resource = self.format_resource(
                    provider="gcp",
                    service="storage",
                    resource_type="bucket",
                    resource_id=bucket.name,
                    region=bucket.location,
                    resource_arn=f"gs://{bucket.name}",
                    configuration=config,
                    name=bucket.name,
                    tags=dict(bucket.labels) if bucket.labels else {},
                )
                resources.append(resource)

        except Exception as e:
            logger.error(f"Error collecting GCP storage buckets: {e}")

        return resources

    async def collect_databases(self) -> List[Dict[str, Any]]:
        """Collect GCP Cloud SQL instances"""
        resources = []

        try:
            sql_client = sql_v1.SqlInstancesServiceClient(credentials=self.gcp_credentials)

            # List SQL instances
            request = sql_v1.SqlInstancesListRequest(project=self.project_id)

            instances = await asyncio.get_event_loop().run_in_executor(
                None, lambda: sql_client.list(request=request)
            )

            for instance in instances.items:
                config = {
                    "name": instance.name,
                    "database_version": instance.database_version,
                    "region": instance.region,
                    "state": instance.state,
                    "settings": {
                        "tier": instance.settings.tier,
                        "backup_configuration": {
                            "enabled": instance.settings.backup_configuration.enabled,
                            "binary_log_enabled": instance.settings.backup_configuration.binary_log_enabled,
                        },
                        "ip_configuration": {
                            "ipv4_enabled": instance.settings.ip_configuration.ipv4_enabled,
                            "require_ssl": instance.settings.ip_configuration.require_ssl,
                            "authorized_networks": [
                                {
                                    "name": net.name,
                                    "value": net.value,
                                }
                                for net in instance.settings.ip_configuration.authorized_networks
                            ],
                        },
                        "database_flags": [
                            {"name": flag.name, "value": flag.value}
                            for flag in instance.settings.database_flags
                        ],
                    },
                }

                resource = self.format_resource(
                    provider="gcp",
                    service="sql",
                    resource_type="instance",
                    resource_id=instance.name,
                    region=instance.region,
                    resource_arn=instance.self_link,
                    configuration=config,
                    name=instance.name,
                )
                resources.append(resource)

        except Exception as e:
            logger.error(f"Error collecting GCP SQL instances: {e}")

        return resources

    async def collect_network_security(self) -> List[Dict[str, Any]]:
        """Collect GCP Firewall Rules"""
        resources = []

        try:
            firewall_client = compute_v1.FirewallsClient(credentials=self.gcp_credentials)

            # List firewall rules
            request = compute_v1.ListFirewallsRequest(project=self.project_id)

            firewalls = await asyncio.get_event_loop().run_in_executor(
                None, lambda: list(firewall_client.list(request=request))
            )

            for firewall in firewalls:
                config = {
                    "name": firewall.name,
                    "network": firewall.network,
                    "priority": firewall.priority,
                    "direction": firewall.direction,
                    "allowed": [
                        {
                            "ip_protocol": rule.ip_protocol,
                            "ports": list(rule.ports) if rule.ports else [],
                        }
                        for rule in firewall.allowed
                    ],
                    "denied": [
                        {
                            "ip_protocol": rule.ip_protocol,
                            "ports": list(rule.ports) if rule.ports else [],
                        }
                        for rule in firewall.denied
                    ],
                    "source_ranges": list(firewall.source_ranges),
                    "destination_ranges": list(firewall.destination_ranges),
                    "source_tags": list(firewall.source_tags),
                    "target_tags": list(firewall.target_tags),
                }

                resource = self.format_resource(
                    provider="gcp",
                    service="compute",
                    resource_type="firewall",
                    resource_id=str(firewall.id),
                    region="global",
                    resource_arn=firewall.self_link,
                    configuration=config,
                    name=firewall.name,
                )
                resources.append(resource)

        except Exception as e:
            logger.error(f"Error collecting GCP firewall rules: {e}")

        return resources

    async def collect_iam_policies(self) -> List[Dict[str, Any]]:
        """Collect GCP IAM policies"""
        resources = []

        try:
            # Note: This would require Cloud Resource Manager API
            # Placeholder for IAM policy collection
            pass

        except Exception as e:
            logger.error(f"Error collecting GCP IAM policies: {e}")

        return resources

    async def collect_kubernetes(self) -> List[Dict[str, Any]]:
        """Collect GKE clusters"""
        resources = []

        try:
            gke_client = container_v1.ClusterManagerClient(credentials=self.gcp_credentials)

            # List clusters
            parent = f"projects/{self.project_id}/locations/-"
            request = container_v1.ListClustersRequest(parent=parent)

            response = await asyncio.get_event_loop().run_in_executor(
                None, lambda: gke_client.list_clusters(request=request)
            )

            for cluster in response.clusters:
                config = {
                    "name": cluster.name,
                    "location": cluster.location,
                    "status": cluster.status,
                    "master_auth": {
                        "client_certificate_config": cluster.master_auth.client_certificate_config,
                    },
                    "network_policy": {
                        "enabled": cluster.network_policy.enabled if cluster.network_policy else False,
                    },
                    "addons_config": {
                        "network_policy_config": cluster.addons_config.network_policy_config,
                    },
                    "legacy_abac": {
                        "enabled": cluster.legacy_abac.enabled if cluster.legacy_abac else False,
                    },
                    "master_authorized_networks_config": cluster.master_authorized_networks_config,
                    "private_cluster_config": cluster.private_cluster_config,
                    "resource_labels": dict(cluster.resource_labels) if cluster.resource_labels else {},
                }

                resource = self.format_resource(
                    provider="gcp",
                    service="container",
                    resource_type="cluster",
                    resource_id=cluster.name,
                    region=cluster.location,
                    resource_arn=cluster.self_link,
                    configuration=config,
                    name=cluster.name,
                    tags=dict(cluster.resource_labels) if cluster.resource_labels else {},
                )
                resources.append(resource)

        except Exception as e:
            logger.error(f"Error collecting GKE clusters: {e}")

        return resources

    async def collect_load_balancers(self) -> List[Dict[str, Any]]:
        """Collect GCP Load Balancers"""
        resources = []

        try:
            # Collect forwarding rules (part of load balancer config)
            forwarding_client = compute_v1.ForwardingRulesClient(credentials=self.gcp_credentials)

            request = compute_v1.AggregatedListForwardingRulesRequest(
                project=self.project_id
            )

            forwarding_rules = await asyncio.get_event_loop().run_in_executor(
                None, lambda: forwarding_client.aggregated_list(request=request)
            )

            for location, response in forwarding_rules:
                if not response.forwarding_rules:
                    continue

                for rule in response.forwarding_rules:
                    config = {
                        "name": rule.name,
                        "ip_address": rule.ip_address,
                        "ip_protocol": rule.ip_protocol,
                        "load_balancing_scheme": rule.load_balancing_scheme,
                        "port_range": rule.port_range,
                        "target": rule.target,
                        "network": rule.network,
                        "subnetwork": rule.subnetwork,
                    }

                    resource = self.format_resource(
                        provider="gcp",
                        service="compute",
                        resource_type="forwarding_rule",
                        resource_id=str(rule.id),
                        region=rule.region.split("/")[-1] if rule.region else "global",
                        resource_arn=rule.self_link,
                        configuration=config,
                        name=rule.name,
                    )
                    resources.append(resource)

        except Exception as e:
            logger.error(f"Error collecting GCP load balancers: {e}")

        return resources
