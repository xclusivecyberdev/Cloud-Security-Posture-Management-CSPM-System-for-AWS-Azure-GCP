# Terraform configuration for deploying CSPM platform on AWS

terraform {
  required_version = ">= 1.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

# VPC for CSPM Platform
resource "aws_vpc" "cspm_vpc" {
  cidr_block           = "10.0.0.0/16"
  enable_dns_hostnames = true
  enable_dns_support   = true

  tags = {
    Name        = "cspm-vpc"
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

# Public Subnets
resource "aws_subnet" "public" {
  count                   = 2
  vpc_id                  = aws_vpc.cspm_vpc.id
  cidr_block              = "10.0.${count.index + 1}.0/24"
  availability_zone       = data.aws_availability_zones.available.names[count.index]
  map_public_ip_on_launch = true

  tags = {
    Name = "cspm-public-subnet-${count.index + 1}"
  }
}

# Private Subnets
resource "aws_subnet" "private" {
  count             = 2
  vpc_id            = aws_vpc.cspm_vpc.id
  cidr_block        = "10.0.${count.index + 10}.0/24"
  availability_zone = data.aws_availability_zones.available.names[count.index]

  tags = {
    Name = "cspm-private-subnet-${count.index + 1}"
  }
}

# Internet Gateway
resource "aws_internet_gateway" "main" {
  vpc_id = aws_vpc.cspm_vpc.id

  tags = {
    Name = "cspm-igw"
  }
}

# RDS PostgreSQL Instance
resource "aws_db_instance" "cspm_db" {
  identifier           = "cspm-database"
  engine               = "postgres"
  engine_version       = "15.3"
  instance_class       = var.db_instance_class
  allocated_storage    = 20
  storage_encrypted    = true
  db_name              = "cspm"
  username             = var.db_username
  password             = var.db_password
  skip_final_snapshot  = var.environment == "development"
  multi_az             = var.environment == "production"
  publicly_accessible  = false
  db_subnet_group_name = aws_db_subnet_group.main.name
  vpc_security_group_ids = [aws_security_group.database.id]

  backup_retention_period = 7
  backup_window          = "03:00-04:00"
  maintenance_window     = "mon:04:00-mon:05:00"

  tags = {
    Name        = "cspm-database"
    Environment = var.environment
  }
}

resource "aws_db_subnet_group" "main" {
  name       = "cspm-db-subnet-group"
  subnet_ids = aws_subnet.private[*].id

  tags = {
    Name = "CSPM DB Subnet Group"
  }
}

# ElastiCache Redis
resource "aws_elasticache_subnet_group" "main" {
  name       = "cspm-redis-subnet-group"
  subnet_ids = aws_subnet.private[*].id
}

resource "aws_elasticache_cluster" "redis" {
  cluster_id           = "cspm-redis"
  engine               = "redis"
  node_type            = "cache.t3.micro"
  num_cache_nodes      = 1
  parameter_group_name = "default.redis7"
  port                 = 6379
  subnet_group_name    = aws_elasticache_subnet_group.main.name
  security_group_ids   = [aws_security_group.redis.id]

  tags = {
    Name        = "cspm-redis"
    Environment = var.environment
  }
}

# Security Groups
resource "aws_security_group" "database" {
  name        = "cspm-database-sg"
  description = "Security group for CSPM database"
  vpc_id      = aws_vpc.cspm_vpc.id

  ingress {
    from_port       = 5432
    to_port         = 5432
    protocol        = "tcp"
    security_groups = [aws_security_group.app.id]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = {
    Name = "cspm-database-sg"
  }
}

resource "aws_security_group" "redis" {
  name        = "cspm-redis-sg"
  description = "Security group for CSPM Redis"
  vpc_id      = aws_vpc.cspm_vpc.id

  ingress {
    from_port       = 6379
    to_port         = 6379
    protocol        = "tcp"
    security_groups = [aws_security_group.app.id]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = {
    Name = "cspm-redis-sg"
  }
}

resource "aws_security_group" "app" {
  name        = "cspm-app-sg"
  description = "Security group for CSPM application"
  vpc_id      = aws_vpc.cspm_vpc.id

  ingress {
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  ingress {
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = {
    Name = "cspm-app-sg"
  }
}

# IAM Role for CSPM Read-Only Access
resource "aws_iam_role" "cspm_scanner" {
  name = "CSPMScannerRole"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Action = "sts:AssumeRole"
        Effect = "Allow"
        Principal = {
          Service = "ec2.amazonaws.com"
        }
      }
    ]
  })
}

resource "aws_iam_policy" "cspm_scanner_policy" {
  name        = "CSPMScannerPolicy"
  description = "Read-only policy for CSPM scanner"

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "ec2:Describe*",
          "s3:GetBucketPolicy",
          "s3:GetBucketAcl",
          "s3:GetEncryptionConfiguration",
          "s3:GetBucketPublicAccessBlock",
          "s3:GetBucketVersioning",
          "s3:ListAllMyBuckets",
          "iam:Get*",
          "iam:List*",
          "rds:Describe*",
          "eks:Describe*",
          "eks:List*",
          "lambda:Get*",
          "lambda:List*",
          "cloudtrail:Describe*",
          "cloudtrail:Get*",
          "cloudtrail:List*"
        ]
        Resource = "*"
      }
    ]
  })
}

resource "aws_iam_role_policy_attachment" "cspm_scanner_attach" {
  role       = aws_iam_role.cspm_scanner.name
  policy_arn = aws_iam_policy.cspm_scanner_policy.arn
}

# Data sources
data "aws_availability_zones" "available" {
  state = "available"
}

# Outputs
output "database_endpoint" {
  description = "RDS database endpoint"
  value       = aws_db_instance.cspm_db.endpoint
  sensitive   = true
}

output "redis_endpoint" {
  description = "Redis endpoint"
  value       = aws_elasticache_cluster.redis.cache_nodes[0].address
  sensitive   = true
}

output "vpc_id" {
  description = "VPC ID"
  value       = aws_vpc.cspm_vpc.id
}

output "cspm_scanner_role_arn" {
  description = "ARN of the CSPM scanner IAM role"
  value       = aws_iam_role.cspm_scanner.arn
}
