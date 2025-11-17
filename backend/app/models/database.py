"""
Database models for CSPM platform
"""
from datetime import datetime
from typing import Optional
from sqlalchemy import (
    Column, String, Integer, DateTime, Boolean, JSON, Text,
    ForeignKey, Enum as SQLEnum, Float, Index
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
import enum
import uuid


Base = declarative_base()


def generate_uuid():
    """Generate UUID for primary keys"""
    return str(uuid.uuid4())


class CloudProvider(str, enum.Enum):
    """Cloud provider enum"""
    AWS = "aws"
    AZURE = "azure"
    GCP = "gcp"


class SeverityLevel(str, enum.Enum):
    """Severity level enum"""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class ScanStatus(str, enum.Enum):
    """Scan status enum"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class FindingStatus(str, enum.Enum):
    """Finding status enum"""
    OPEN = "open"
    RESOLVED = "resolved"
    SUPPRESSED = "suppressed"
    REMEDIATED = "remediated"


class UserRole(str, enum.Enum):
    """User role enum"""
    SUPER_ADMIN = "super_admin"
    ORG_ADMIN = "org_admin"
    EDITOR = "editor"
    VIEWER = "viewer"


# Models

class Organization(Base):
    """Organization/Tenant model for multi-tenancy"""
    __tablename__ = "organizations"

    id = Column(String, primary_key=True, default=generate_uuid)
    name = Column(String, nullable=False, unique=True)
    description = Column(Text)
    settings = Column(JSON, default={})
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    is_active = Column(Boolean, default=True)

    # Relationships
    users = relationship("User", back_populates="organization")
    accounts = relationship("CloudAccount", back_populates="organization")
    scans = relationship("Scan", back_populates="organization")


class User(Base):
    """User model"""
    __tablename__ = "users"

    id = Column(String, primary_key=True, default=generate_uuid)
    email = Column(String, unique=True, nullable=False, index=True)
    hashed_password = Column(String, nullable=False)
    full_name = Column(String)
    role = Column(SQLEnum(UserRole), default=UserRole.VIEWER)
    organization_id = Column(String, ForeignKey("organizations.id"))
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    last_login = Column(DateTime)

    # Relationships
    organization = relationship("Organization", back_populates="users")
    audit_logs = relationship("AuditLog", back_populates="user")


class CloudAccount(Base):
    """Cloud account model"""
    __tablename__ = "cloud_accounts"

    id = Column(String, primary_key=True, default=generate_uuid)
    name = Column(String, nullable=False)
    provider = Column(SQLEnum(CloudProvider), nullable=False)
    account_id = Column(String, nullable=False)  # AWS account ID, Azure subscription ID, GCP project ID
    organization_id = Column(String, ForeignKey("organizations.id"))
    credentials = Column(JSON, nullable=False)  # Encrypted credentials
    regions = Column(JSON, default=[])  # List of regions to scan
    tags = Column(JSON, default={})
    is_active = Column(Boolean, default=True)
    last_scan_at = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    organization = relationship("Organization", back_populates="accounts")
    scans = relationship("Scan", back_populates="account")
    resources = relationship("Resource", back_populates="account")

    __table_args__ = (
        Index("idx_cloud_account_org_provider", "organization_id", "provider"),
    )


class Rule(Base):
    """Security rule model"""
    __tablename__ = "rules"

    id = Column(String, primary_key=True, default=generate_uuid)
    rule_id = Column(String, unique=True, nullable=False, index=True)  # e.g., aws-s3-public-access
    name = Column(String, nullable=False)
    description = Column(Text)
    provider = Column(SQLEnum(CloudProvider), nullable=False)
    service = Column(String, nullable=False)  # e.g., s3, ec2, iam
    resource_type = Column(String, nullable=False)  # e.g., bucket, instance, user
    severity = Column(SQLEnum(SeverityLevel), nullable=False)
    conditions = Column(JSON, nullable=False)  # Rule conditions/logic
    remediation = Column(JSON)  # Remediation steps
    compliance_frameworks = Column(JSON, default=[])  # e.g., ["CIS", "NIST"]
    references = Column(JSON, default=[])
    is_active = Column(Boolean, default=True)
    auto_remediation_enabled = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    findings = relationship("Finding", back_populates="rule")

    __table_args__ = (
        Index("idx_rule_provider_service", "provider", "service"),
    )


class Scan(Base):
    """Scan execution model"""
    __tablename__ = "scans"

    id = Column(String, primary_key=True, default=generate_uuid)
    account_id = Column(String, ForeignKey("cloud_accounts.id"), nullable=False)
    organization_id = Column(String, ForeignKey("organizations.id"), nullable=False)
    status = Column(SQLEnum(ScanStatus), default=ScanStatus.PENDING)
    started_at = Column(DateTime)
    completed_at = Column(DateTime)
    duration_seconds = Column(Integer)
    resources_scanned = Column(Integer, default=0)
    findings_count = Column(Integer, default=0)
    error_message = Column(Text)
    scan_metadata = Column(JSON, default={})
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    account = relationship("CloudAccount", back_populates="scans")
    organization = relationship("Organization", back_populates="scans")
    findings = relationship("Finding", back_populates="scan")

    __table_args__ = (
        Index("idx_scan_account_status", "account_id", "status"),
        Index("idx_scan_created_at", "created_at"),
    )


class Resource(Base):
    """Cloud resource model"""
    __tablename__ = "resources"

    id = Column(String, primary_key=True, default=generate_uuid)
    account_id = Column(String, ForeignKey("cloud_accounts.id"), nullable=False)
    provider = Column(SQLEnum(CloudProvider), nullable=False)
    service = Column(String, nullable=False)
    resource_type = Column(String, nullable=False)
    resource_id = Column(String, nullable=False)  # Cloud resource ID
    resource_arn = Column(String)  # AWS ARN or equivalent
    region = Column(String)
    name = Column(String)
    configuration = Column(JSON, default={})
    tags = Column(JSON, default={})
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_seen_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    account = relationship("CloudAccount", back_populates="resources")
    findings = relationship("Finding", back_populates="resource")

    __table_args__ = (
        Index("idx_resource_account_type", "account_id", "resource_type"),
        Index("idx_resource_provider_service", "provider", "service"),
    )


class Finding(Base):
    """Security finding model"""
    __tablename__ = "findings"

    id = Column(String, primary_key=True, default=generate_uuid)
    scan_id = Column(String, ForeignKey("scans.id"), nullable=False)
    rule_id = Column(String, ForeignKey("rules.id"), nullable=False)
    resource_id = Column(String, ForeignKey("resources.id"), nullable=False)
    severity = Column(SQLEnum(SeverityLevel), nullable=False)
    status = Column(SQLEnum(FindingStatus), default=FindingStatus.OPEN)
    title = Column(String, nullable=False)
    description = Column(Text)
    risk_score = Column(Float)
    evidence = Column(JSON, default={})
    affected_resources = Column(JSON, default=[])
    remediation_steps = Column(JSON)
    first_detected_at = Column(DateTime, default=datetime.utcnow)
    last_detected_at = Column(DateTime, default=datetime.utcnow)
    resolved_at = Column(DateTime)
    suppressed_until = Column(DateTime)
    suppression_reason = Column(Text)
    metadata = Column(JSON, default={})

    # Relationships
    scan = relationship("Scan", back_populates="findings")
    rule = relationship("Rule", back_populates="findings")
    resource = relationship("Resource", back_populates="findings")
    remediation_actions = relationship("RemediationAction", back_populates="finding")

    __table_args__ = (
        Index("idx_finding_status_severity", "status", "severity"),
        Index("idx_finding_scan_id", "scan_id"),
        Index("idx_finding_resource_id", "resource_id"),
    )


class RemediationAction(Base):
    """Remediation action tracking"""
    __tablename__ = "remediation_actions"

    id = Column(String, primary_key=True, default=generate_uuid)
    finding_id = Column(String, ForeignKey("findings.id"), nullable=False)
    action_type = Column(String, nullable=False)  # e.g., "close_port", "enable_encryption"
    status = Column(String, nullable=False)  # pending, approved, executing, completed, failed
    initiated_by = Column(String)  # User ID
    approved_by = Column(String)  # User ID for approval
    executed_at = Column(DateTime)
    completed_at = Column(DateTime)
    dry_run = Column(Boolean, default=True)
    changes_made = Column(JSON, default={})
    error_message = Column(Text)
    rollback_info = Column(JSON)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    finding = relationship("Finding", back_populates="remediation_actions")


class AuditLog(Base):
    """Audit log model"""
    __tablename__ = "audit_logs"

    id = Column(String, primary_key=True, default=generate_uuid)
    user_id = Column(String, ForeignKey("users.id"))
    organization_id = Column(String, ForeignKey("organizations.id"))
    action = Column(String, nullable=False)  # e.g., "scan.create", "finding.suppress"
    resource_type = Column(String)
    resource_id = Column(String)
    details = Column(JSON, default={})
    ip_address = Column(String)
    user_agent = Column(String)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)

    # Relationships
    user = relationship("User", back_populates="audit_logs")


class Webhook(Base):
    """Webhook configuration model"""
    __tablename__ = "webhooks"

    id = Column(String, primary_key=True, default=generate_uuid)
    organization_id = Column(String, ForeignKey("organizations.id"), nullable=False)
    name = Column(String, nullable=False)
    url = Column(String, nullable=False)
    secret = Column(String)  # For webhook signature verification
    events = Column(JSON, default=[])  # List of events to trigger on
    is_active = Column(Boolean, default=True)
    headers = Column(JSON, default={})
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class SecurityScore(Base):
    """Security score tracking over time"""
    __tablename__ = "security_scores"

    id = Column(String, primary_key=True, default=generate_uuid)
    organization_id = Column(String, ForeignKey("organizations.id"), nullable=False)
    account_id = Column(String, ForeignKey("cloud_accounts.id"))
    score = Column(Float, nullable=False)  # 0-100
    critical_count = Column(Integer, default=0)
    high_count = Column(Integer, default=0)
    medium_count = Column(Integer, default=0)
    low_count = Column(Integer, default=0)
    total_resources = Column(Integer, default=0)
    compliant_resources = Column(Integer, default=0)
    calculated_at = Column(DateTime, default=datetime.utcnow, index=True)
    metadata = Column(JSON, default={})

    __table_args__ = (
        Index("idx_security_score_org_date", "organization_id", "calculated_at"),
    )
