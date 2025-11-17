# CSPM Platform Setup Guide

Complete guide for setting up the Cloud Security Posture Management platform.

## Prerequisites

- Python 3.9 or higher
- Node.js 16 or higher
- PostgreSQL 13 or higher
- Redis 6 or higher
- Docker and Docker Compose (optional)

## Quick Start with Docker

The fastest way to get started is using Docker Compose:

```bash
# Clone the repository
git clone <repository-url>
cd Cloud-Security-Posture-Management-CSPM-System-for-AWS-Azure-GCP

# Copy environment file
cp .env.example .env
# Edit .env with your settings

# Start all services
docker-compose up -d

# Initialize database
docker-compose exec backend python scripts/init_db.py --seed

# Access the platform
# API: http://localhost:8000
# Dashboard: http://localhost:3000
# API Docs: http://localhost:8000/docs
```

## Manual Setup

### 1. Database Setup

```bash
# Install PostgreSQL (Ubuntu/Debian)
sudo apt-get install postgresql postgresql-contrib

# Create database and user
sudo -u postgres psql
postgres=# CREATE DATABASE cspm;
postgres=# CREATE USER cspm WITH PASSWORD 'your_password';
postgres=# GRANT ALL PRIVILEGES ON DATABASE cspm TO cspm;
postgres=# \q
```

### 2. Redis Setup

```bash
# Install Redis (Ubuntu/Debian)
sudo apt-get install redis-server

# Start Redis
sudo systemctl start redis
sudo systemctl enable redis
```

### 3. Backend Setup

```bash
cd backend

# Create virtual environment
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Set up environment variables
cp ../.env.example ../.env
# Edit .env with your configuration

# Initialize database
python ../scripts/init_db.py --seed

# Run database migrations (if using Alembic)
alembic upgrade head

# Start the backend server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 4. Frontend Setup

```bash
cd frontend

# Install dependencies
npm install

# Configure environment
echo "NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1" > .env.local

# Start development server
npm run dev

# Or build for production
npm run build
npm start
```

## Cloud Provider Configuration

### AWS Setup

1. **Create IAM User or Role** with the following policy:

```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Action": [
      "ec2:Describe*",
      "s3:GetBucketPolicy",
      "s3:GetBucketAcl",
      "s3:GetEncryptionConfiguration",
      "s3:GetBucketPublicAccessBlock",
      "iam:Get*",
      "iam:List*",
      "rds:Describe*",
      "eks:Describe*",
      "cloudtrail:Describe*"
    ],
    "Resource": "*"
  }]
}
```

2. **Add Account via API**:

```bash
curl -X POST http://localhost:8000/api/v1/accounts \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Production AWS",
    "provider": "aws",
    "account_id": "123456789012",
    "credentials": {
      "access_key_id": "YOUR_ACCESS_KEY",
      "secret_access_key": "YOUR_SECRET_KEY"
    },
    "regions": ["us-east-1", "us-west-2"]
  }'
```

### Azure Setup

1. **Create Service Principal**:

```bash
az ad sp create-for-rbac \
  --name cspm-scanner \
  --role Reader \
  --scopes /subscriptions/{subscription-id}
```

2. **Add Account**:

```bash
curl -X POST http://localhost:8000/api/v1/accounts \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Production Azure",
    "provider": "azure",
    "account_id": "subscription-id",
    "credentials": {
      "subscription_id": "...",
      "tenant_id": "...",
      "client_id": "...",
      "client_secret": "..."
    }
  }'
```

### GCP Setup

1. **Create Service Account**:

```bash
gcloud iam service-accounts create cspm-scanner \
  --display-name="CSPM Scanner"

gcloud projects add-iam-policy-binding PROJECT_ID \
  --member="serviceAccount:cspm-scanner@PROJECT_ID.iam.gserviceaccount.com" \
  --role="roles/viewer"

gcloud iam service-accounts keys create service-account.json \
  --iam-account=cspm-scanner@PROJECT_ID.iam.gserviceaccount.com
```

2. **Add Account**:

```bash
curl -X POST http://localhost:8000/api/v1/accounts \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Production GCP",
    "provider": "gcp",
    "account_id": "project-id",
    "credentials": {
      "project_id": "project-id",
      "credentials_json": "$(cat service-account.json)"
    }
  }'
```

## Running Scans

### Manual Scan

```bash
# Scan all accounts
python scripts/scan_accounts.py --all

# Scan specific account
python scripts/scan_accounts.py --account-id <account-id>
```

### Scheduled Scans

#### Using Cron (Linux/Mac)

```bash
# Edit crontab
crontab -e

# Add line to scan every 6 hours
0 */6 * * * cd /path/to/cspm && python scripts/scan_accounts.py --all
```

#### Using Task Scheduler (Windows)

1. Open Task Scheduler
2. Create Basic Task
3. Set trigger (e.g., every 6 hours)
4. Action: Start a program
5. Program: `python`
6. Arguments: `scripts/scan_accounts.py --all`
7. Start in: `C:\path\to\cspm`

## Accessing the Platform

### Web Dashboard
- URL: http://localhost:3000
- Features: View findings, security score, trends, compliance status

### API Documentation
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

### Example API Calls

```bash
# Get dashboard overview
curl http://localhost:8000/api/v1/dashboard/overview

# List all findings
curl http://localhost:8000/api/v1/findings

# Export findings as JSON
curl http://localhost:8000/api/v1/export/findings/json > findings.json

# Export findings as CSV
curl http://localhost:8000/api/v1/export/findings/csv > findings.csv
```

## Production Deployment

### Security Considerations

1. **Use Strong Secrets**:
   - Generate secure JWT_SECRET_KEY
   - Use strong database passwords
   - Store credentials in vault (AWS Secrets Manager, Azure Key Vault, etc.)

2. **Enable HTTPS**:
   - Use reverse proxy (Nginx, Caddy)
   - Obtain SSL certificates (Let's Encrypt)

3. **Database Security**:
   - Enable encryption at rest
   - Use SSL connections
   - Regular backups
   - Restrict network access

4. **API Security**:
   - Implement proper authentication
   - Enable rate limiting
   - Use CORS restrictions
   - Enable audit logging

### Using Terraform

```bash
cd terraform/aws

terraform init
terraform plan -var="db_password=secure_password"
terraform apply -var="db_password=secure_password"
```

## Troubleshooting

### Backend won't start
- Check DATABASE_URL in .env
- Verify PostgreSQL is running: `pg_isready`
- Check logs: `docker-compose logs backend`

### Scans failing
- Verify cloud credentials are correct
- Check IAM permissions
- Review error logs in database or console

### Database connection errors
- Ensure PostgreSQL is running
- Check connection string
- Verify firewall rules

### Frontend can't connect to API
- Check NEXT_PUBLIC_API_URL in .env.local
- Verify backend is running
- Check CORS settings in backend

## Support

For issues and questions:
- Check the documentation in `/docs`
- Review API documentation at `/docs` endpoint
- Check example configurations in repository

## Next Steps

1. Add your cloud accounts
2. Run initial scan
3. Review findings in dashboard
4. Set up scheduled scans
5. Configure webhooks for alerting
6. Customize security rules
