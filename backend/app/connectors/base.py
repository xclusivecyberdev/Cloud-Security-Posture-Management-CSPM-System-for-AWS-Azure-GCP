"""
Base cloud connector interface
"""
from abc import ABC, abstractmethod
from typing import Dict, List, Any, Optional
from datetime import datetime


class BaseCloudConnector(ABC):
    """Base class for cloud provider connectors"""

    def __init__(self, credentials: Dict[str, Any], regions: Optional[List[str]] = None):
        """
        Initialize cloud connector

        Args:
            credentials: Cloud provider credentials
            regions: List of regions to scan (optional)
        """
        self.credentials = credentials
        self.regions = regions or []
        self.resources_collected = []

    @abstractmethod
    async def test_connection(self) -> bool:
        """
        Test cloud provider connection

        Returns:
            bool: True if connection successful
        """
        pass

    @abstractmethod
    async def collect_resources(self) -> List[Dict[str, Any]]:
        """
        Collect all resources from cloud provider

        Returns:
            List of resource dictionaries
        """
        pass

    @abstractmethod
    async def collect_compute_instances(self) -> List[Dict[str, Any]]:
        """Collect compute instances (EC2, VMs, Compute Engine)"""
        pass

    @abstractmethod
    async def collect_storage(self) -> List[Dict[str, Any]]:
        """Collect storage resources (S3, Blob Storage, Cloud Storage)"""
        pass

    @abstractmethod
    async def collect_databases(self) -> List[Dict[str, Any]]:
        """Collect database instances (RDS, SQL Database, Cloud SQL)"""
        pass

    @abstractmethod
    async def collect_network_security(self) -> List[Dict[str, Any]]:
        """Collect network security configurations (Security Groups, NSGs, Firewall Rules)"""
        pass

    @abstractmethod
    async def collect_iam_policies(self) -> List[Dict[str, Any]]:
        """Collect IAM policies and permissions"""
        pass

    @abstractmethod
    async def collect_kubernetes(self) -> List[Dict[str, Any]]:
        """Collect Kubernetes cluster configurations (EKS, AKS, GKE)"""
        pass

    @abstractmethod
    async def collect_load_balancers(self) -> List[Dict[str, Any]]:
        """Collect load balancer configurations"""
        pass

    def format_resource(
        self,
        provider: str,
        service: str,
        resource_type: str,
        resource_id: str,
        region: str,
        configuration: Dict[str, Any],
        **kwargs
    ) -> Dict[str, Any]:
        """
        Format resource into standard structure

        Args:
            provider: Cloud provider (aws, azure, gcp)
            service: Service name (e.g., ec2, s3)
            resource_type: Resource type (e.g., instance, bucket)
            resource_id: Unique resource identifier
            region: Region/location
            configuration: Full resource configuration
            **kwargs: Additional fields

        Returns:
            Standardized resource dictionary
        """
        return {
            "provider": provider,
            "service": service,
            "resource_type": resource_type,
            "resource_id": resource_id,
            "region": region,
            "name": kwargs.get("name", resource_id),
            "resource_arn": kwargs.get("resource_arn"),
            "configuration": configuration,
            "tags": kwargs.get("tags", {}),
            "collected_at": datetime.utcnow().isoformat(),
        }
