# Cloud Security Posture Management (CSPM) Platform

A comprehensive multi-cloud security posture management system that continuously assesses and monitors security configurations across AWS, Azure, and GCP environments.

## Features

### 🔍 Multi-Cloud Support
- **AWS**: EC2, S3, RDS, IAM, Security Groups, VPC, EKS, Lambda, and more
- **Azure**: Virtual Machines, Storage Accounts, SQL Databases, Key Vault, AKS, Network Security Groups
- **GCP**: Compute Engine, Cloud Storage, Cloud SQL, IAM, GKE, Firewall Rules

### 🛡️ Security Compliance
- CIS Benchmarks (AWS, Azure, GCP)
- NIST Cybersecurity Framework
- Vendor-specific security best practices
- Custom compliance rules

### 📊 Key Capabilities
- **Continuous Monitoring**: Automated periodic scans of cloud infrastructure
- **Risk Scoring**: Intelligent severity assignment based on exposure and criticality
- **Real-time Dashboard**: Interactive web UI with security posture visualization
- **Auto-Remediation**: Optional automated fixes for common misconfigurations
- **Multi-Tenant**: Support for MSPs and enterprise organizations
- **Integrations**: Export to JSON/CSV/PDF, webhooks for Jira/ServiceNow
- **Audit Logging**: Complete audit trail of all actions and changes

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     CSPM Platform                            │
├─────────────────────────────────────────────────────────────┤
│                                                               │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐      │
│  │ AWS Connector│  │Azure Connector│  │ GCP Connector│      │
│  │   (boto3)    │  │  (Azure SDK) │  │ (GCP Client) │      │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘      │
│         │                  │                  │              │
│         └──────────────────┴──────────────────┘              │
│                            │                                 │
│                  ┌─────────▼─────────┐                       │
│                  │  Rule Engine      │                       │
│                  │  (YAML/JSON)      │                       │
│                  └─────────┬─────────┘                       │
│                            │                                 │
│                  ┌─────────▼─────────┐                       │
│                  │  Risk Scoring     │                       │
│                  │  Module           │                       │
│                  └─────────┬─────────┘                       │
│                            │                                 │
│         ┌──────────────────┼──────────────────┐             │
│         │                  │                  │             │
│  ┌──────▼──────┐  ┌────────▼────────┐  ┌─────▼─────┐      │
│  │ PostgreSQL  │  │  FastAPI        │  │ Auto-     │      │
│  │ Database    │  │  Backend        │  │ Remediate │      │
│  └─────────────┘  └────────┬────────┘  └───────────┘      │
│                            │                                 │
│                  ┌─────────▼─────────┐                       │
│                  │  React Dashboard  │                       │
│                  └───────────────────┘                       │
└─────────────────────────────────────────────────────────────┘
```

## Quick Start

### Prerequisites
- Python 3.9+
- Node.js 16+
- PostgreSQL 13+
- Docker & Docker Compose (optional)

### Installation

#### Using Docker (Recommended)
```bash
# Clone the repository
git clone <repository-url>
cd Cloud-Security-Posture-Management-CSPM-System-for-AWS-Azure-GCP

# Configure environment variables
cp .env.example .env
# Edit .env with your cloud credentials and settings

# Start the platform
docker-compose up -d

# Access the dashboard at http://localhost:3000
```

#### Manual Installation

**Backend Setup:**
```bash
cd backend
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt

# Run database migrations
alembic upgrade head

# Start the API server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

**Frontend Setup:**
```bash
cd frontend
npm install
npm run dev
# Access at http://localhost:3000
```

### Configuration

#### Cloud Credentials

**AWS:**
Create a read-only IAM role or user with the following policy:
```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Action": [
      "ec2:Describe*",
      "s3:GetBucketPolicy",
      "s3:GetEncryptionConfiguration",
      "iam:Get*",
      "iam:List*",
      "rds:Describe*",
      "eks:Describe*"
    ],
    "Resource": "*"
  }]
}
```

**Azure:**
Create a Service Principal with Reader role:
```bash
az ad sp create-for-rbac --name cspm-reader --role Reader
```

**GCP:**
Create a service account with the following roles:
- Viewer
- Security Reviewer

#### Environment Variables
```bash
# Database
DATABASE_URL=postgresql://user:password@localhost:5432/cspm

# Cloud Credentials
AWS_ACCESS_KEY_ID=your_access_key
AWS_SECRET_ACCESS_KEY=your_secret_key
AWS_REGIONS=us-east-1,us-west-2

AZURE_SUBSCRIPTION_ID=your_subscription_id
AZURE_TENANT_ID=your_tenant_id
AZURE_CLIENT_ID=your_client_id
AZURE_CLIENT_SECRET=your_client_secret

GCP_PROJECT_ID=your_project_id
GCP_CREDENTIALS_PATH=/path/to/service-account.json

# Scanning
SCAN_INTERVAL_HOURS=6

# Security
JWT_SECRET_KEY=your_secret_key_here
```

## Usage

### Adding Cloud Accounts

**Via API:**
```bash
curl -X POST http://localhost:8000/api/v1/accounts \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Production AWS",
    "provider": "aws",
    "credentials": {
      "access_key_id": "...",
      "secret_access_key": "..."
    },
    "regions": ["us-east-1", "eu-west-1"]
  }'
```

**Via Dashboard:**
1. Navigate to Settings > Cloud Accounts
2. Click "Add Account"
3. Select cloud provider and enter credentials
4. Click "Test Connection" then "Save"

### Running Scans

**Manual Scan:**
```bash
# Scan specific account
curl -X POST http://localhost:8000/api/v1/scans \
  -H "Authorization: Bearer $TOKEN" \
  -d '{"account_id": "account-uuid"}'

# Scan all accounts
python scripts/scan_all.py
```

**Scheduled Scans:**
Scans run automatically based on `SCAN_INTERVAL_HOURS` setting.

### Viewing Results

Access the dashboard at `http://localhost:3000` to view:
- Overall security score
- Critical/High/Medium/Low findings
- Trends over time
- Findings by service, account, and cloud provider
- Detailed remediation steps

### Exporting Reports

**JSON Export:**
```bash
curl http://localhost:8000/api/v1/findings/export?format=json \
  -H "Authorization: Bearer $TOKEN" > findings.json
```

**PDF Report:**
```bash
curl http://localhost:8000/api/v1/reports/pdf?account_id=... \
  -H "Authorization: Bearer $TOKEN" > security-report.pdf
```

### Auto-Remediation

Enable auto-remediation for specific rules (requires explicit consent):

```bash
# Enable auto-remediation for a rule
curl -X POST http://localhost:8000/api/v1/rules/aws-s3-public-block/remediation \
  -H "Authorization: Bearer $TOKEN" \
  -d '{"enabled": true, "require_approval": true}'

# Execute remediation for a finding
curl -X POST http://localhost:8000/api/v1/findings/{finding_id}/remediate \
  -H "Authorization: Bearer $TOKEN"
```

## Security Checks

### AWS
- ✓ S3 buckets publicly accessible
- ✓ RDS instances without encryption at rest
- ✓ Security groups with 0.0.0.0/0 on SSH/RDP
- ✓ IAM users without MFA
- ✓ Overly permissive IAM policies (*:*)
- ✓ EBS volumes unencrypted
- ✓ CloudTrail logging disabled
- ✓ VPC flow logs disabled
- ✓ EKS clusters with public endpoints
- ✓ Lambda functions with overly permissive execution roles

### Azure
- ✓ Storage accounts allowing public blob access
- ✓ SQL databases without TDE encryption
- ✓ Network Security Groups with unrestricted RDP/SSH
- ✓ Key Vault without soft delete enabled
- ✓ VMs without managed identity
- ✓ Missing diagnostics logging
- ✓ AKS clusters without RBAC
- ✓ Publicly accessible databases

### GCP
- ✓ Cloud Storage buckets with public access
- ✓ Cloud SQL instances without encryption
- ✓ Firewall rules allowing 0.0.0.0/0 on sensitive ports
- ✓ Service accounts with excessive permissions
- ✓ GKE clusters with legacy authorization
- ✓ Compute instances without OS Login
- ✓ Unencrypted persistent disks
- ✓ Missing audit logging

## Custom Rules

Create custom security rules in YAML:

```yaml
# rules/custom/check-bucket-versioning.yaml
id: custom-s3-versioning
name: S3 Bucket Versioning Check
description: Ensure S3 buckets have versioning enabled
severity: medium
provider: aws
service: s3
resource_type: bucket

conditions:
  - field: versioning.status
    operator: equals
    value: Enabled

remediation:
  description: Enable versioning for S3 bucket
  cli: |
    aws s3api put-bucket-versioning \
      --bucket {{resource.name}} \
      --versioning-configuration Status=Enabled
  console: |
    1. Navigate to S3 console
    2. Select the bucket
    3. Go to Properties > Bucket Versioning
    4. Click Edit and enable versioning
```

## Multi-Tenant Usage

For MSPs managing multiple customer environments:

```python
# Create organization
POST /api/v1/organizations
{
  "name": "Customer A",
  "settings": {...}
}

# Add users to organization
POST /api/v1/organizations/{org_id}/users
{
  "email": "user@customer-a.com",
  "role": "viewer"  # admin, editor, viewer
}

# All scans and findings are isolated per organization
```

## API Documentation

Interactive API documentation available at:
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

## Development

### Running Tests
```bash
# Backend tests
cd backend
pytest tests/ -v --cov=app

# Frontend tests
cd frontend
npm test
```

### Adding New Cloud Providers
1. Create connector in `backend/app/connectors/{provider}.py`
2. Implement `BaseCloudConnector` interface
3. Add rules in `rules/{provider}/`
4. Update frontend provider list

### Adding New Rules
1. Create YAML file in `rules/{provider}/{service}/`
2. Follow the rule schema (see docs/rules.md)
3. Restart the backend to load new rules

## Terraform Deployment

Deploy the CSPM platform to your cloud:

```bash
cd terraform/aws  # or azure, gcp
terraform init
terraform plan
terraform apply
```

See `terraform/README.md` for detailed instructions.

## Contributing

Contributions are welcome! Please read our contributing guidelines.

## License

MIT License - see LICENSE file for details

## Support

- Documentation: `/docs`
- Issues: GitHub Issues
- Email: support@example.com

## Roadmap

- [ ] Support for additional cloud providers (Alibaba Cloud, Oracle Cloud)
- [ ] Machine learning-based anomaly detection
- [ ] Compliance report templates (SOC 2, ISO 27001, PCI-DSS)
- [ ] Kubernetes security posture management (KSPM)
- [ ] Infrastructure as Code scanning (Terraform, CloudFormation)
- [ ] Integration with SIEM platforms
- [ ] Mobile app for alerts
- [ ] Advanced remediation workflows

## Acknowledgments

Built with:
- FastAPI
- React
- PostgreSQL
- boto3 (AWS SDK)
- Azure SDK for Python
- Google Cloud Client Libraries
