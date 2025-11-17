"""
Scanner Service - orchestrates cloud resource scanning and evaluation
"""
from typing import Dict, List, Any, Optional
from datetime import datetime
from sqlalchemy.orm import Session
import logging
import asyncio

from app.connectors.aws_connector import AWSConnector
from app.connectors.azure_connector import AzureConnector
from app.connectors.gcp_connector import GCPConnector
from app.rules.rule_engine import RuleEngine
from app.services.risk_scorer import RiskScorer
from app.models.database import (
    CloudAccount, Scan, Resource, Finding, Rule, SecurityScore,
    ScanStatus, FindingStatus, CloudProvider
)

logger = logging.getLogger(__name__)


class ScannerService:
    """Service for scanning cloud accounts and evaluating security posture"""

    def __init__(self, db: Session):
        self.db = db
        self.rule_engine = RuleEngine()
        self.risk_scorer = RiskScorer()

    def _get_connector(self, provider: CloudProvider, credentials: Dict[str, Any], regions: List[str]):
        """Get appropriate cloud connector based on provider"""
        if provider == CloudProvider.AWS:
            return AWSConnector(credentials, regions)
        elif provider == CloudProvider.AZURE:
            return AzureConnector(credentials, regions)
        elif provider == CloudProvider.GCP:
            return GCPConnector(credentials, regions)
        else:
            raise ValueError(f"Unsupported provider: {provider}")

    async def scan_account(self, account_id: str) -> Dict[str, Any]:
        """
        Scan a cloud account

        Args:
            account_id: Cloud account ID to scan

        Returns:
            Scan results summary
        """
        # Get account from database
        account = self.db.query(CloudAccount).filter(CloudAccount.id == account_id).first()
        if not account:
            raise ValueError(f"Account not found: {account_id}")

        # Create scan record
        scan = Scan(
            account_id=account.id,
            organization_id=account.organization_id,
            status=ScanStatus.RUNNING,
            started_at=datetime.utcnow(),
        )
        self.db.add(scan)
        self.db.commit()

        try:
            logger.info(f"Starting scan for account: {account.name} ({account.provider})")

            # Get cloud connector
            connector = self._get_connector(
                account.provider,
                account.credentials,
                account.regions or []
            )

            # Test connection
            if not await connector.test_connection():
                raise Exception("Failed to connect to cloud provider")

            # Collect resources
            logger.info(f"Collecting resources for account: {account.name}")
            resources = await connector.collect_resources()
            logger.info(f"Collected {len(resources)} resources")

            # Update scan status
            scan.resources_scanned = len(resources)
            self.db.commit()

            # Store resources in database
            stored_resources = []
            for resource_data in resources:
                # Check if resource exists
                existing = (
                    self.db.query(Resource)
                    .filter(
                        Resource.account_id == account.id,
                        Resource.resource_id == resource_data["resource_id"],
                    )
                    .first()
                )

                if existing:
                    # Update existing resource
                    existing.configuration = resource_data["configuration"]
                    existing.tags = resource_data.get("tags", {})
                    existing.last_seen_at = datetime.utcnow()
                    stored_resources.append(existing)
                else:
                    # Create new resource
                    resource = Resource(
                        account_id=account.id,
                        provider=resource_data["provider"],
                        service=resource_data["service"],
                        resource_type=resource_data["resource_type"],
                        resource_id=resource_data["resource_id"],
                        resource_arn=resource_data.get("resource_arn"),
                        region=resource_data["region"],
                        name=resource_data.get("name"),
                        configuration=resource_data["configuration"],
                        tags=resource_data.get("tags", {}),
                    )
                    self.db.add(resource)
                    stored_resources.append(resource)

            self.db.commit()

            # Evaluate resources against rules
            logger.info(f"Evaluating {len(stored_resources)} resources against rules")
            all_findings = []

            for resource in stored_resources:
                resource_dict = {
                    "provider": resource.provider.value,
                    "service": resource.service,
                    "resource_type": resource.resource_type,
                    "resource_id": resource.resource_id,
                    "resource_arn": resource.resource_arn,
                    "region": resource.region,
                    "name": resource.name,
                    "configuration": resource.configuration,
                    "tags": resource.tags,
                }

                findings = self.rule_engine.evaluate_resource(resource_dict)

                for finding_data in findings:
                    # Calculate risk score
                    risk_score = self.risk_scorer.calculate_finding_risk_score(
                        finding_data["severity"],
                        resource.configuration,
                        resource.tags,
                    )

                    # Get or create rule in database
                    rule = (
                        self.db.query(Rule)
                        .filter(Rule.rule_id == finding_data["rule_id"])
                        .first()
                    )

                    if not rule:
                        # Create rule from finding data
                        rule = Rule(
                            rule_id=finding_data["rule_id"],
                            name=finding_data["rule_name"],
                            description=finding_data["description"],
                            provider=account.provider,
                            service=finding_data["service"],
                            resource_type=finding_data["resource_type"],
                            severity=finding_data["severity"],
                            conditions={},
                            remediation=finding_data.get("remediation"),
                            compliance_frameworks=finding_data.get("compliance_frameworks", []),
                            references=finding_data.get("references", []),
                        )
                        self.db.add(rule)
                        self.db.flush()

                    # Check if finding already exists (still open)
                    existing_finding = (
                        self.db.query(Finding)
                        .filter(
                            Finding.resource_id == resource.id,
                            Finding.rule_id == rule.id,
                            Finding.status == FindingStatus.OPEN,
                        )
                        .first()
                    )

                    if existing_finding:
                        # Update existing finding
                        existing_finding.last_detected_at = datetime.utcnow()
                        existing_finding.risk_score = risk_score
                        existing_finding.evidence = finding_data.get("evidence", {})
                    else:
                        # Create new finding
                        finding = Finding(
                            scan_id=scan.id,
                            rule_id=rule.id,
                            resource_id=resource.id,
                            severity=finding_data["severity"],
                            title=finding_data["rule_name"],
                            description=finding_data["description"],
                            risk_score=risk_score,
                            evidence=finding_data.get("evidence", {}),
                            remediation_steps=finding_data.get("remediation"),
                        )
                        self.db.add(finding)
                        all_findings.append(finding_data)

            self.db.commit()

            # Calculate security score
            score_data = self.risk_scorer.calculate_account_score(
                all_findings, len(stored_resources)
            )

            # Store security score
            security_score = SecurityScore(
                organization_id=account.organization_id,
                account_id=account.id,
                score=score_data["score"],
                critical_count=score_data["critical_count"],
                high_count=score_data["high_count"],
                medium_count=score_data["medium_count"],
                low_count=score_data["low_count"],
                total_resources=len(stored_resources),
                compliant_resources=score_data["compliant_resources"],
            )
            self.db.add(security_score)

            # Update scan record
            scan.status = ScanStatus.COMPLETED
            scan.completed_at = datetime.utcnow()
            scan.duration_seconds = (
                scan.completed_at - scan.started_at
            ).total_seconds()
            scan.findings_count = len(all_findings)

            # Update account last scan time
            account.last_scan_at = datetime.utcnow()

            self.db.commit()

            logger.info(
                f"Scan completed for account: {account.name}. "
                f"Found {len(all_findings)} issues. Score: {score_data['score']}"
            )

            return {
                "scan_id": scan.id,
                "status": "completed",
                "resources_scanned": len(stored_resources),
                "findings_count": len(all_findings),
                "security_score": score_data,
                "duration_seconds": scan.duration_seconds,
            }

        except Exception as e:
            logger.error(f"Scan failed for account {account.name}: {e}")

            # Update scan as failed
            scan.status = ScanStatus.FAILED
            scan.completed_at = datetime.utcnow()
            scan.error_message = str(e)
            self.db.commit()

            return {
                "scan_id": scan.id,
                "status": "failed",
                "error": str(e),
            }

    async def scan_all_accounts(self, organization_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Scan all active accounts

        Args:
            organization_id: Optional organization ID to filter accounts

        Returns:
            List of scan results
        """
        query = self.db.query(CloudAccount).filter(CloudAccount.is_active == True)

        if organization_id:
            query = query.filter(CloudAccount.organization_id == organization_id)

        accounts = query.all()
        results = []

        for account in accounts:
            try:
                result = await self.scan_account(account.id)
                results.append(result)
            except Exception as e:
                logger.error(f"Error scanning account {account.name}: {e}")
                results.append({
                    "account_id": account.id,
                    "account_name": account.name,
                    "status": "failed",
                    "error": str(e),
                })

        return results
