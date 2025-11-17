"""
AWS Cloud Connector using boto3
"""
import boto3
from botocore.exceptions import ClientError, BotoCoreError
from typing import Dict, List, Any, Optional
import asyncio
from concurrent.futures import ThreadPoolExecutor
import logging

from app.connectors.base import BaseCloudConnector

logger = logging.getLogger(__name__)


class AWSConnector(BaseCloudConnector):
    """AWS cloud connector implementation"""

    def __init__(self, credentials: Dict[str, Any], regions: Optional[List[str]] = None):
        super().__init__(credentials, regions)
        self.access_key_id = credentials.get("access_key_id")
        self.secret_access_key = credentials.get("secret_access_key")
        self.session_token = credentials.get("session_token")
        self.regions = regions or ["us-east-1", "us-west-2"]

    def _get_session(self) -> boto3.Session:
        """Create boto3 session"""
        return boto3.Session(
            aws_access_key_id=self.access_key_id,
            aws_secret_access_key=self.secret_access_key,
            aws_session_token=self.session_token,
        )

    def _get_client(self, service: str, region: str = None):
        """Get boto3 client for a service"""
        session = self._get_session()
        return session.client(service, region_name=region or self.regions[0])

    async def test_connection(self) -> bool:
        """Test AWS connection"""
        try:
            sts = self._get_client("sts")
            await asyncio.get_event_loop().run_in_executor(
                None, sts.get_caller_identity
            )
            return True
        except Exception as e:
            logger.error(f"AWS connection test failed: {e}")
            return False

    async def collect_resources(self) -> List[Dict[str, Any]]:
        """Collect all AWS resources"""
        resources = []

        # Collect different resource types concurrently
        tasks = [
            self.collect_compute_instances(),
            self.collect_storage(),
            self.collect_databases(),
            self.collect_network_security(),
            self.collect_iam_policies(),
            self.collect_kubernetes(),
            self.collect_load_balancers(),
            self.collect_lambda_functions(),
            self.collect_cloudtrail(),
            self.collect_vpc_flow_logs(),
        ]

        results = await asyncio.gather(*tasks, return_exceptions=True)

        for result in results:
            if isinstance(result, list):
                resources.extend(result)
            elif isinstance(result, Exception):
                logger.error(f"Error collecting resources: {result}")

        return resources

    async def collect_compute_instances(self) -> List[Dict[str, Any]]:
        """Collect EC2 instances"""
        resources = []

        for region in self.regions:
            try:
                ec2 = self._get_client("ec2", region)

                # Run in executor to avoid blocking
                response = await asyncio.get_event_loop().run_in_executor(
                    None, ec2.describe_instances
                )

                for reservation in response.get("Reservations", []):
                    for instance in reservation.get("Instances", []):
                        resource = self.format_resource(
                            provider="aws",
                            service="ec2",
                            resource_type="instance",
                            resource_id=instance["InstanceId"],
                            region=region,
                            resource_arn=f"arn:aws:ec2:{region}::instance/{instance['InstanceId']}",
                            configuration=instance,
                            tags={tag["Key"]: tag["Value"] for tag in instance.get("Tags", [])},
                            name=next((tag["Value"] for tag in instance.get("Tags", []) if tag["Key"] == "Name"), instance["InstanceId"])
                        )
                        resources.append(resource)

                # Collect EBS volumes
                volumes = await asyncio.get_event_loop().run_in_executor(
                    None, ec2.describe_volumes
                )

                for volume in volumes.get("Volumes", []):
                    resource = self.format_resource(
                        provider="aws",
                        service="ebs",
                        resource_type="volume",
                        resource_id=volume["VolumeId"],
                        region=region,
                        resource_arn=f"arn:aws:ec2:{region}::volume/{volume['VolumeId']}",
                        configuration=volume,
                        tags={tag["Key"]: tag["Value"] for tag in volume.get("Tags", [])},
                    )
                    resources.append(resource)

            except Exception as e:
                logger.error(f"Error collecting EC2 instances in {region}: {e}")

        return resources

    async def collect_storage(self) -> List[Dict[str, Any]]:
        """Collect S3 buckets"""
        resources = []

        try:
            s3 = self._get_client("s3")

            # List all buckets
            response = await asyncio.get_event_loop().run_in_executor(
                None, s3.list_buckets
            )

            for bucket in response.get("Buckets", []):
                bucket_name = bucket["Name"]

                try:
                    # Get bucket location
                    location = await asyncio.get_event_loop().run_in_executor(
                        None, s3.get_bucket_location, {"Bucket": bucket_name}
                    )
                    region = location.get("LocationConstraint") or "us-east-1"

                    # Get bucket configuration
                    config = {"name": bucket_name, "creation_date": bucket["CreationDate"].isoformat()}

                    # Get bucket encryption
                    try:
                        encryption = await asyncio.get_event_loop().run_in_executor(
                            None, s3.get_bucket_encryption, {"Bucket": bucket_name}
                        )
                        config["encryption"] = encryption.get("ServerSideEncryptionConfiguration", {})
                    except ClientError:
                        config["encryption"] = None

                    # Get bucket policy
                    try:
                        policy = await asyncio.get_event_loop().run_in_executor(
                            None, s3.get_bucket_policy, {"Bucket": bucket_name}
                        )
                        config["policy"] = policy.get("Policy")
                    except ClientError:
                        config["policy"] = None

                    # Get bucket ACL
                    try:
                        acl = await asyncio.get_event_loop().run_in_executor(
                            None, s3.get_bucket_acl, {"Bucket": bucket_name}
                        )
                        config["acl"] = acl
                    except ClientError:
                        config["acl"] = None

                    # Get public access block
                    try:
                        public_block = await asyncio.get_event_loop().run_in_executor(
                            None, s3.get_public_access_block, {"Bucket": bucket_name}
                        )
                        config["public_access_block"] = public_block.get("PublicAccessBlockConfiguration", {})
                    except ClientError:
                        config["public_access_block"] = None

                    # Get bucket versioning
                    try:
                        versioning = await asyncio.get_event_loop().run_in_executor(
                            None, s3.get_bucket_versioning, {"Bucket": bucket_name}
                        )
                        config["versioning"] = versioning
                    except ClientError:
                        config["versioning"] = None

                    resource = self.format_resource(
                        provider="aws",
                        service="s3",
                        resource_type="bucket",
                        resource_id=bucket_name,
                        region=region,
                        resource_arn=f"arn:aws:s3:::{bucket_name}",
                        configuration=config,
                        name=bucket_name,
                    )
                    resources.append(resource)

                except Exception as e:
                    logger.error(f"Error collecting bucket {bucket_name}: {e}")

        except Exception as e:
            logger.error(f"Error collecting S3 buckets: {e}")

        return resources

    async def collect_databases(self) -> List[Dict[str, Any]]:
        """Collect RDS instances"""
        resources = []

        for region in self.regions:
            try:
                rds = self._get_client("rds", region)

                # Describe DB instances
                response = await asyncio.get_event_loop().run_in_executor(
                    None, rds.describe_db_instances
                )

                for db in response.get("DBInstances", []):
                    resource = self.format_resource(
                        provider="aws",
                        service="rds",
                        resource_type="db_instance",
                        resource_id=db["DBInstanceIdentifier"],
                        region=region,
                        resource_arn=db["DBInstanceArn"],
                        configuration=db,
                        name=db["DBInstanceIdentifier"],
                        tags={tag["Key"]: tag["Value"] for tag in db.get("TagList", [])},
                    )
                    resources.append(resource)

            except Exception as e:
                logger.error(f"Error collecting RDS instances in {region}: {e}")

        return resources

    async def collect_network_security(self) -> List[Dict[str, Any]]:
        """Collect Security Groups"""
        resources = []

        for region in self.regions:
            try:
                ec2 = self._get_client("ec2", region)

                # Describe security groups
                response = await asyncio.get_event_loop().run_in_executor(
                    None, ec2.describe_security_groups
                )

                for sg in response.get("SecurityGroups", []):
                    resource = self.format_resource(
                        provider="aws",
                        service="ec2",
                        resource_type="security_group",
                        resource_id=sg["GroupId"],
                        region=region,
                        resource_arn=f"arn:aws:ec2:{region}::security-group/{sg['GroupId']}",
                        configuration=sg,
                        name=sg.get("GroupName", sg["GroupId"]),
                        tags={tag["Key"]: tag["Value"] for tag in sg.get("Tags", [])},
                    )
                    resources.append(resource)

            except Exception as e:
                logger.error(f"Error collecting Security Groups in {region}: {e}")

        return resources

    async def collect_iam_policies(self) -> List[Dict[str, Any]]:
        """Collect IAM users, roles, and policies"""
        resources = []

        try:
            iam = self._get_client("iam")

            # Collect IAM users
            users_response = await asyncio.get_event_loop().run_in_executor(
                None, iam.list_users
            )

            for user in users_response.get("Users", []):
                user_name = user["UserName"]

                # Get MFA devices
                try:
                    mfa_devices = await asyncio.get_event_loop().run_in_executor(
                        None, iam.list_mfa_devices, {"UserName": user_name}
                    )
                    user["MFADevices"] = mfa_devices.get("MFADevices", [])
                except Exception:
                    user["MFADevices"] = []

                # Get user policies
                try:
                    policies = await asyncio.get_event_loop().run_in_executor(
                        None, iam.list_user_policies, {"UserName": user_name}
                    )
                    user["InlinePolicies"] = policies.get("PolicyNames", [])
                except Exception:
                    user["InlinePolicies"] = []

                # Get attached policies
                try:
                    attached = await asyncio.get_event_loop().run_in_executor(
                        None, iam.list_attached_user_policies, {"UserName": user_name}
                    )
                    user["AttachedPolicies"] = attached.get("AttachedPolicies", [])
                except Exception:
                    user["AttachedPolicies"] = []

                resource = self.format_resource(
                    provider="aws",
                    service="iam",
                    resource_type="user",
                    resource_id=user_name,
                    region="global",
                    resource_arn=user["Arn"],
                    configuration=user,
                    name=user_name,
                )
                resources.append(resource)

            # Collect IAM roles
            roles_response = await asyncio.get_event_loop().run_in_executor(
                None, iam.list_roles
            )

            for role in roles_response.get("Roles", []):
                resource = self.format_resource(
                    provider="aws",
                    service="iam",
                    resource_type="role",
                    resource_id=role["RoleName"],
                    region="global",
                    resource_arn=role["Arn"],
                    configuration=role,
                    name=role["RoleName"],
                )
                resources.append(resource)

        except Exception as e:
            logger.error(f"Error collecting IAM resources: {e}")

        return resources

    async def collect_kubernetes(self) -> List[Dict[str, Any]]:
        """Collect EKS clusters"""
        resources = []

        for region in self.regions:
            try:
                eks = self._get_client("eks", region)

                # List clusters
                clusters_response = await asyncio.get_event_loop().run_in_executor(
                    None, eks.list_clusters
                )

                for cluster_name in clusters_response.get("clusters", []):
                    # Describe cluster
                    cluster = await asyncio.get_event_loop().run_in_executor(
                        None, eks.describe_cluster, {"name": cluster_name}
                    )

                    cluster_data = cluster.get("cluster", {})

                    resource = self.format_resource(
                        provider="aws",
                        service="eks",
                        resource_type="cluster",
                        resource_id=cluster_name,
                        region=region,
                        resource_arn=cluster_data.get("arn"),
                        configuration=cluster_data,
                        name=cluster_name,
                        tags=cluster_data.get("tags", {}),
                    )
                    resources.append(resource)

            except Exception as e:
                logger.error(f"Error collecting EKS clusters in {region}: {e}")

        return resources

    async def collect_load_balancers(self) -> List[Dict[str, Any]]:
        """Collect ELB and ALB/NLB"""
        resources = []

        for region in self.regions:
            try:
                # Classic Load Balancers
                elb = self._get_client("elb", region)
                elbs = await asyncio.get_event_loop().run_in_executor(
                    None, elb.describe_load_balancers
                )

                for lb in elbs.get("LoadBalancerDescriptions", []):
                    resource = self.format_resource(
                        provider="aws",
                        service="elb",
                        resource_type="load_balancer",
                        resource_id=lb["LoadBalancerName"],
                        region=region,
                        configuration=lb,
                        name=lb["LoadBalancerName"],
                    )
                    resources.append(resource)

                # Application/Network Load Balancers
                elbv2 = self._get_client("elbv2", region)
                elbv2s = await asyncio.get_event_loop().run_in_executor(
                    None, elbv2.describe_load_balancers
                )

                for lb in elbv2s.get("LoadBalancers", []):
                    resource = self.format_resource(
                        provider="aws",
                        service="elbv2",
                        resource_type="load_balancer",
                        resource_id=lb["LoadBalancerArn"],
                        region=region,
                        resource_arn=lb["LoadBalancerArn"],
                        configuration=lb,
                        name=lb["LoadBalancerName"],
                    )
                    resources.append(resource)

            except Exception as e:
                logger.error(f"Error collecting Load Balancers in {region}: {e}")

        return resources

    async def collect_lambda_functions(self) -> List[Dict[str, Any]]:
        """Collect Lambda functions"""
        resources = []

        for region in self.regions:
            try:
                lambda_client = self._get_client("lambda", region)

                # List functions
                response = await asyncio.get_event_loop().run_in_executor(
                    None, lambda_client.list_functions
                )

                for function in response.get("Functions", []):
                    resource = self.format_resource(
                        provider="aws",
                        service="lambda",
                        resource_type="function",
                        resource_id=function["FunctionName"],
                        region=region,
                        resource_arn=function["FunctionArn"],
                        configuration=function,
                        name=function["FunctionName"],
                    )
                    resources.append(resource)

            except Exception as e:
                logger.error(f"Error collecting Lambda functions in {region}: {e}")

        return resources

    async def collect_cloudtrail(self) -> List[Dict[str, Any]]:
        """Collect CloudTrail configurations"""
        resources = []

        for region in self.regions:
            try:
                cloudtrail = self._get_client("cloudtrail", region)

                # Describe trails
                response = await asyncio.get_event_loop().run_in_executor(
                    None, cloudtrail.describe_trails
                )

                for trail in response.get("trailList", []):
                    # Get trail status
                    status = await asyncio.get_event_loop().run_in_executor(
                        None, cloudtrail.get_trail_status, {"Name": trail["TrailARN"]}
                    )
                    trail["Status"] = status

                    resource = self.format_resource(
                        provider="aws",
                        service="cloudtrail",
                        resource_type="trail",
                        resource_id=trail["Name"],
                        region=region,
                        resource_arn=trail["TrailARN"],
                        configuration=trail,
                        name=trail["Name"],
                    )
                    resources.append(resource)

            except Exception as e:
                logger.error(f"Error collecting CloudTrail in {region}: {e}")

        return resources

    async def collect_vpc_flow_logs(self) -> List[Dict[str, Any]]:
        """Collect VPC Flow Logs"""
        resources = []

        for region in self.regions:
            try:
                ec2 = self._get_client("ec2", region)

                # Describe flow logs
                response = await asyncio.get_event_loop().run_in_executor(
                    None, ec2.describe_flow_logs
                )

                for flow_log in response.get("FlowLogs", []):
                    resource = self.format_resource(
                        provider="aws",
                        service="vpc",
                        resource_type="flow_log",
                        resource_id=flow_log["FlowLogId"],
                        region=region,
                        configuration=flow_log,
                        name=flow_log["FlowLogId"],
                    )
                    resources.append(resource)

            except Exception as e:
                logger.error(f"Error collecting VPC Flow Logs in {region}: {e}")

        return resources
