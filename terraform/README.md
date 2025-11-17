# Terraform Infrastructure

Infrastructure as Code for deploying the CSPM platform to AWS, Azure, and GCP.

## Structure

```
terraform/
├── aws/          # AWS deployment
├── azure/        # Azure deployment
├── gcp/          # GCP deployment
└── modules/      # Shared Terraform modules
```

## AWS Deployment

### Prerequisites
- Terraform >= 1.0
- AWS CLI configured
- AWS account with appropriate permissions

### Deployment

```bash
cd aws

# Initialize Terraform
terraform init

# Review the plan
terraform plan -var="db_password=your-secure-password"

# Apply the configuration
terraform apply -var="db_password=your-secure-password"
```

### Resources Created
- VPC with public and private subnets
- RDS PostgreSQL database (encrypted)
- ElastiCache Redis cluster
- Security groups
- IAM role for CSPM scanner with read-only permissions

### Outputs
- `database_endpoint` - PostgreSQL connection endpoint
- `redis_endpoint` - Redis connection endpoint
- `vpc_id` - VPC identifier
- `cspm_scanner_role_arn` - IAM role ARN for scanner

## Azure Deployment

```bash
cd azure
terraform init
terraform plan
terraform apply
```

## GCP Deployment

```bash
cd gcp
terraform init
terraform plan
terraform apply
```

## Variables

Create a `terraform.tfvars` file:

```hcl
aws_region = "us-east-1"
environment = "production"
db_instance_class = "db.t3.small"
db_username = "cspm"
db_password = "your-secure-password"
```

## State Management

For production, use remote state backend:

```hcl
terraform {
  backend "s3" {
    bucket = "your-terraform-state-bucket"
    key    = "cspm/terraform.tfstate"
    region = "us-east-1"
    encrypt = true
  }
}
```

## Security Considerations

1. **Encryption**: All data at rest is encrypted
2. **Network Isolation**: Databases in private subnets
3. **IAM Roles**: Read-only permissions for scanning
4. **Secrets**: Store sensitive values in AWS Secrets Manager or Parameter Store
5. **MFA**: Enable MFA for production deployments

## Cost Estimation

Run cost estimation before deploying:

```bash
terraform plan -out=plan.tfplan
terraform show -json plan.tfplan | infracost diff --path=-
```

## Cleanup

To destroy all resources:

```bash
terraform destroy -var="db_password=your-password"
```

**Warning**: This will permanently delete all resources including databases!
