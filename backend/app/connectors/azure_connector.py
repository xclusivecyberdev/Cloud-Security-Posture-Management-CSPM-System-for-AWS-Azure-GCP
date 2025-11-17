"""
Azure Cloud Connector using Azure SDK
"""
from azure.identity import ClientSecretCredential
from azure.mgmt.compute import ComputeManagementClient
from azure.mgmt.network import NetworkManagementClient
from azure.mgmt.storage import StorageManagementClient
from azure.mgmt.sql import SqlManagementClient
from azure.mgmt.resource import ResourceManagementClient
from azure.mgmt.monitor import MonitorManagementClient
from azure.mgmt.keyvault import KeyVaultManagementClient
from azure.mgmt.containerservice import ContainerServiceClient
from azure.core.exceptions import AzureError
from typing import Dict, List, Any, Optional
import asyncio
import logging

from app.connectors.base import BaseCloudConnector

logger = logging.getLogger(__name__)


class AzureConnector(BaseCloudConnector):
    """Azure cloud connector implementation"""

    def __init__(self, credentials: Dict[str, Any], regions: Optional[List[str]] = None):
        super().__init__(credentials, regions)
        self.subscription_id = credentials.get("subscription_id")
        self.tenant_id = credentials.get("tenant_id")
        self.client_id = credentials.get("client_id")
        self.client_secret = credentials.get("client_secret")

        # Create credential
        self.credential = ClientSecretCredential(
            tenant_id=self.tenant_id,
            client_id=self.client_id,
            client_secret=self.client_secret,
        )

    def _get_compute_client(self) -> ComputeManagementClient:
        """Get Azure Compute Management Client"""
        return ComputeManagementClient(self.credential, self.subscription_id)

    def _get_network_client(self) -> NetworkManagementClient:
        """Get Azure Network Management Client"""
        return NetworkManagementClient(self.credential, self.subscription_id)

    def _get_storage_client(self) -> StorageManagementClient:
        """Get Azure Storage Management Client"""
        return StorageManagementClient(self.credential, self.subscription_id)

    def _get_sql_client(self) -> SqlManagementClient:
        """Get Azure SQL Management Client"""
        return SqlManagementClient(self.credential, self.subscription_id)

    def _get_resource_client(self) -> ResourceManagementClient:
        """Get Azure Resource Management Client"""
        return ResourceManagementClient(self.credential, self.subscription_id)

    def _get_keyvault_client(self) -> KeyVaultManagementClient:
        """Get Azure KeyVault Management Client"""
        return KeyVaultManagementClient(self.credential, self.subscription_id)

    def _get_container_client(self) -> ContainerServiceClient:
        """Get Azure Container Service Client"""
        return ContainerServiceClient(self.credential, self.subscription_id)

    async def test_connection(self) -> bool:
        """Test Azure connection"""
        try:
            resource_client = self._get_resource_client()
            # Try to list resource groups
            await asyncio.get_event_loop().run_in_executor(
                None, lambda: list(resource_client.resource_groups.list())
            )
            return True
        except Exception as e:
            logger.error(f"Azure connection test failed: {e}")
            return False

    async def collect_resources(self) -> List[Dict[str, Any]]:
        """Collect all Azure resources"""
        resources = []

        tasks = [
            self.collect_compute_instances(),
            self.collect_storage(),
            self.collect_databases(),
            self.collect_network_security(),
            self.collect_iam_policies(),
            self.collect_kubernetes(),
            self.collect_load_balancers(),
            self.collect_key_vaults(),
        ]

        results = await asyncio.gather(*tasks, return_exceptions=True)

        for result in results:
            if isinstance(result, list):
                resources.extend(result)
            elif isinstance(result, Exception):
                logger.error(f"Error collecting resources: {result}")

        return resources

    async def collect_compute_instances(self) -> List[Dict[str, Any]]:
        """Collect Azure Virtual Machines"""
        resources = []

        try:
            compute_client = self._get_compute_client()

            # List all VMs
            vms = await asyncio.get_event_loop().run_in_executor(
                None, lambda: list(compute_client.virtual_machines.list_all())
            )

            for vm in vms:
                # Parse resource group from ID
                resource_group = vm.id.split("/")[4]
                location = vm.location

                # Get instance view for more details
                try:
                    instance_view = await asyncio.get_event_loop().run_in_executor(
                        None,
                        lambda: compute_client.virtual_machines.instance_view(
                            resource_group, vm.name
                        ),
                    )
                    vm_dict = vm.as_dict()
                    vm_dict["instance_view"] = instance_view.as_dict()
                except Exception as e:
                    logger.warning(f"Could not get instance view for VM {vm.name}: {e}")
                    vm_dict = vm.as_dict()

                resource = self.format_resource(
                    provider="azure",
                    service="compute",
                    resource_type="virtual_machine",
                    resource_id=vm.name,
                    region=location,
                    resource_arn=vm.id,
                    configuration=vm_dict,
                    name=vm.name,
                    tags=vm.tags or {},
                )
                resources.append(resource)

            # Collect managed disks
            disks = await asyncio.get_event_loop().run_in_executor(
                None, lambda: list(compute_client.disks.list())
            )

            for disk in disks:
                resource = self.format_resource(
                    provider="azure",
                    service="compute",
                    resource_type="disk",
                    resource_id=disk.name,
                    region=disk.location,
                    resource_arn=disk.id,
                    configuration=disk.as_dict(),
                    name=disk.name,
                    tags=disk.tags or {},
                )
                resources.append(resource)

        except Exception as e:
            logger.error(f"Error collecting Azure VMs: {e}")

        return resources

    async def collect_storage(self) -> List[Dict[str, Any]]:
        """Collect Azure Storage Accounts"""
        resources = []

        try:
            storage_client = self._get_storage_client()

            # List all storage accounts
            accounts = await asyncio.get_event_loop().run_in_executor(
                None, lambda: list(storage_client.storage_accounts.list())
            )

            for account in accounts:
                resource_group = account.id.split("/")[4]

                # Get account properties
                try:
                    properties = await asyncio.get_event_loop().run_in_executor(
                        None,
                        lambda: storage_client.storage_accounts.get_properties(
                            resource_group, account.name
                        ),
                    )

                    config = properties.as_dict()

                    # Get blob service properties
                    try:
                        blob_props = await asyncio.get_event_loop().run_in_executor(
                            None,
                            lambda: storage_client.blob_services.get_service_properties(
                                resource_group, account.name
                            ),
                        )
                        config["blob_properties"] = blob_props.as_dict()
                    except Exception:
                        config["blob_properties"] = None

                    resource = self.format_resource(
                        provider="azure",
                        service="storage",
                        resource_type="storage_account",
                        resource_id=account.name,
                        region=account.location,
                        resource_arn=account.id,
                        configuration=config,
                        name=account.name,
                        tags=account.tags or {},
                    )
                    resources.append(resource)

                except Exception as e:
                    logger.warning(f"Error getting properties for storage account {account.name}: {e}")

        except Exception as e:
            logger.error(f"Error collecting Azure Storage Accounts: {e}")

        return resources

    async def collect_databases(self) -> List[Dict[str, Any]]:
        """Collect Azure SQL Databases"""
        resources = []

        try:
            sql_client = self._get_sql_client()

            # List all SQL servers
            servers = await asyncio.get_event_loop().run_in_executor(
                None, lambda: list(sql_client.servers.list())
            )

            for server in servers:
                resource_group = server.id.split("/")[4]

                # Get server details
                server_dict = server.as_dict()

                resource = self.format_resource(
                    provider="azure",
                    service="sql",
                    resource_type="server",
                    resource_id=server.name,
                    region=server.location,
                    resource_arn=server.id,
                    configuration=server_dict,
                    name=server.name,
                    tags=server.tags or {},
                )
                resources.append(resource)

                # List databases in this server
                try:
                    databases = await asyncio.get_event_loop().run_in_executor(
                        None,
                        lambda: list(
                            sql_client.databases.list_by_server(resource_group, server.name)
                        ),
                    )

                    for db in databases:
                        # Get TDE settings
                        try:
                            tde = await asyncio.get_event_loop().run_in_executor(
                                None,
                                lambda: sql_client.transparent_data_encryptions.get(
                                    resource_group, server.name, db.name
                                ),
                            )
                            db_dict = db.as_dict()
                            db_dict["transparent_data_encryption"] = tde.as_dict()
                        except Exception:
                            db_dict = db.as_dict()
                            db_dict["transparent_data_encryption"] = None

                        resource = self.format_resource(
                            provider="azure",
                            service="sql",
                            resource_type="database",
                            resource_id=db.name,
                            region=db.location,
                            resource_arn=db.id,
                            configuration=db_dict,
                            name=db.name,
                            tags=db.tags or {},
                        )
                        resources.append(resource)

                except Exception as e:
                    logger.warning(f"Error listing databases for server {server.name}: {e}")

        except Exception as e:
            logger.error(f"Error collecting Azure SQL Databases: {e}")

        return resources

    async def collect_network_security(self) -> List[Dict[str, Any]]:
        """Collect Network Security Groups"""
        resources = []

        try:
            network_client = self._get_network_client()

            # List all NSGs
            nsgs = await asyncio.get_event_loop().run_in_executor(
                None, lambda: list(network_client.network_security_groups.list_all())
            )

            for nsg in nsgs:
                resource = self.format_resource(
                    provider="azure",
                    service="network",
                    resource_type="network_security_group",
                    resource_id=nsg.name,
                    region=nsg.location,
                    resource_arn=nsg.id,
                    configuration=nsg.as_dict(),
                    name=nsg.name,
                    tags=nsg.tags or {},
                )
                resources.append(resource)

        except Exception as e:
            logger.error(f"Error collecting Azure NSGs: {e}")

        return resources

    async def collect_iam_policies(self) -> List[Dict[str, Any]]:
        """Collect Azure IAM role assignments"""
        resources = []

        try:
            # Note: Azure RBAC is subscription-scoped
            # This would require Azure Authorization Management Client
            # Placeholder for role assignments collection
            pass

        except Exception as e:
            logger.error(f"Error collecting Azure IAM: {e}")

        return resources

    async def collect_kubernetes(self) -> List[Dict[str, Any]]:
        """Collect AKS clusters"""
        resources = []

        try:
            container_client = self._get_container_client()

            # List all managed clusters
            clusters = await asyncio.get_event_loop().run_in_executor(
                None, lambda: list(container_client.managed_clusters.list())
            )

            for cluster in clusters:
                resource = self.format_resource(
                    provider="azure",
                    service="containerservice",
                    resource_type="managed_cluster",
                    resource_id=cluster.name,
                    region=cluster.location,
                    resource_arn=cluster.id,
                    configuration=cluster.as_dict(),
                    name=cluster.name,
                    tags=cluster.tags or {},
                )
                resources.append(resource)

        except Exception as e:
            logger.error(f"Error collecting Azure AKS clusters: {e}")

        return resources

    async def collect_load_balancers(self) -> List[Dict[str, Any]]:
        """Collect Azure Load Balancers"""
        resources = []

        try:
            network_client = self._get_network_client()

            # List all load balancers
            lbs = await asyncio.get_event_loop().run_in_executor(
                None, lambda: list(network_client.load_balancers.list_all())
            )

            for lb in lbs:
                resource = self.format_resource(
                    provider="azure",
                    service="network",
                    resource_type="load_balancer",
                    resource_id=lb.name,
                    region=lb.location,
                    resource_arn=lb.id,
                    configuration=lb.as_dict(),
                    name=lb.name,
                    tags=lb.tags or {},
                )
                resources.append(resource)

            # List application gateways
            app_gws = await asyncio.get_event_loop().run_in_executor(
                None, lambda: list(network_client.application_gateways.list_all())
            )

            for gw in app_gws:
                resource = self.format_resource(
                    provider="azure",
                    service="network",
                    resource_type="application_gateway",
                    resource_id=gw.name,
                    region=gw.location,
                    resource_arn=gw.id,
                    configuration=gw.as_dict(),
                    name=gw.name,
                    tags=gw.tags or {},
                )
                resources.append(resource)

        except Exception as e:
            logger.error(f"Error collecting Azure Load Balancers: {e}")

        return resources

    async def collect_key_vaults(self) -> List[Dict[str, Any]]:
        """Collect Azure Key Vaults"""
        resources = []

        try:
            keyvault_client = self._get_keyvault_client()

            # List all key vaults
            vaults = await asyncio.get_event_loop().run_in_executor(
                None, lambda: list(keyvault_client.vaults.list())
            )

            for vault in vaults:
                resource = self.format_resource(
                    provider="azure",
                    service="keyvault",
                    resource_type="vault",
                    resource_id=vault.name,
                    region=vault.location,
                    resource_arn=vault.id,
                    configuration=vault.as_dict(),
                    name=vault.name,
                    tags=vault.tags or {},
                )
                resources.append(resource)

        except Exception as e:
            logger.error(f"Error collecting Azure Key Vaults: {e}")

        return resources
