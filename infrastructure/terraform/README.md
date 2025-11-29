# AWS Infrastructure - Terraform

This directory contains Terraform configurations for deploying the Address Route Optimizer to AWS ECS Fargate.

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                          AWS Cloud                           │
│  ┌───────────────────────────────────────────────────────┐  │
│  │                         VPC                            │  │
│  │  ┌─────────────────┐    ┌─────────────────────────┐   │  │
│  │  │  Public Subnet  │    │     Private Subnet      │   │  │
│  │  │                 │    │                         │   │  │
│  │  │  ┌───────────┐  │    │  ┌───────────────────┐  │   │  │
│  │  │  │    ALB    │──┼────┼──│   ECS Fargate     │  │   │  │
│  │  │  └───────────┘  │    │  │                   │  │   │  │
│  │  │                 │    │  │  ┌─────────────┐  │  │   │  │
│  │  └─────────────────┘    │  │  │  Container  │  │  │   │  │
│  │                         │  │  │  (FastAPI)  │  │  │   │  │
│  │                         │  │  └─────────────┘  │  │   │  │
│  │                         │  └───────────────────┘  │   │  │
│  │                         └─────────────────────────┘   │  │
│  └───────────────────────────────────────────────────────┘  │
│                                                              │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐  │
│  │     ECR     │  │ CloudWatch  │  │    Auto Scaling     │  │
│  │ (Container  │  │   (Logs)    │  │   (Production)      │  │
│  │  Registry)  │  │             │  │                     │  │
│  └─────────────┘  └─────────────┘  └─────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

## Prerequisites

1. AWS CLI installed and configured
2. Terraform >= 1.0.0
3. Docker installed (for building images)

## Quick Start

### 1. Initialize Terraform

```bash
cd infrastructure/terraform
terraform init
```

### 2. Create a terraform.tfvars file

```hcl
# terraform.tfvars
aws_region    = "us-east-1"
environment   = "development"
desired_count = 1
```

### 3. Plan and Apply

```bash
# Review changes
terraform plan

# Apply infrastructure
terraform apply
```

### 4. Build and Push Docker Image

```bash
# Get ECR login
aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin <account-id>.dkr.ecr.us-east-1.amazonaws.com

# Build image
cd backend
docker build -t address-route-optimizer .

# Tag and push
docker tag address-route-optimizer:latest <ecr-repository-url>:latest
docker push <ecr-repository-url>:latest
```

### 5. Update ECS Service

```bash
aws ecs update-service --cluster address-route-optimizer-cluster --service address-route-optimizer --force-new-deployment
```

## Environment Configurations

### Development

- Single NAT Gateway
- 1 ECS task
- No auto-scaling
- FARGATE_SPOT for cost savings
- 7-day log retention

### Production

- NAT Gateway per AZ
- Auto-scaling (1-4 tasks)
- Container Insights enabled
- FARGATE for reliability
- 30-day log retention
- ALB deletion protection

## Costs Estimate (Development)

| Service | Monthly Cost |
|---------|-------------|
| ECS Fargate (0.5 vCPU, 1GB) | ~$15 |
| NAT Gateway | ~$35 |
| ALB | ~$20 |
| CloudWatch Logs | ~$1 |
| **Total** | **~$71** |

## Outputs

After applying, you'll get:

- `alb_url` - URL to access the API
- `ecr_repository_url` - URL for pushing Docker images
- `cloudwatch_log_group` - Where to find logs

## Cleanup

```bash
terraform destroy
```

**Note**: If `enable_deletion_protection` is true (production), you'll need to disable it first in the AWS Console.

## Security Considerations

1. The ALB is public but only accepts HTTP/HTTPS
2. ECS tasks run in private subnets
3. Security groups restrict traffic flow
4. ECR images are scanned on push
5. Use AWS Secrets Manager for sensitive configuration (not implemented yet)

## Next Steps

- [ ] Add HTTPS with ACM certificate
- [ ] Configure custom domain with Route 53
- [ ] Add AWS Secrets Manager for API keys
- [ ] Set up CI/CD with CodePipeline
- [ ] Add WAF for additional security
