#!/usr/bin/env bash
# Read-only evidence collection for Lab 03 Gate 02 deliverables 2-4.
# Writes evidence/02-*.txt .. evidence/04-*.txt. Never prints the DB password.
set -euo pipefail
cd "$(dirname "$0")/.."
: "${AWS_REGION:=us-east-1}"
: "${STACK_NAME:=seir-m3-lab03-gate02}"
: "${ECR_REPO:=seir-m3-lab03-gate02}"
mkdir -p evidence
out() { aws cloudformation describe-stacks --stack-name "$STACK_NAME" --region "$AWS_REGION" --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue | [0]" --output text; }
DB="$(out DatabaseId)"; SECRET="$(out DbSecretArn)"; TSG="$(out TaskSecurityGroupId)"

{
  echo "### 02. ECR immutable image digest and stack resources ($(date -u +%Y-%m-%dT%H:%M:%SZ))"
  echo '$ aws ecr describe-repositories --repository-names seir-m3-lab03-gate02'
  aws ecr describe-repositories --repository-names "$ECR_REPO" --region "$AWS_REGION" \
    --query 'repositories[0].{name:repositoryName,tagMutability:imageTagMutability,scanOnPush:imageScanningConfiguration.scanOnPush}' --output table
  echo '$ aws ecr describe-images (pushed image)'
  aws ecr describe-images --repository-name "$ECR_REPO" --region "$AWS_REGION" \
    --query 'imageDetails[?imageTags!=null].{tags:join(`,`,imageTags),digest:imageDigest,pushedAt:imagePushedAt}' --output table
  echo '$ aws ecs describe-task-definition (image the tasks run, pinned by digest)'
  aws ecs describe-task-definition --task-definition "$(out TaskDefinitionArn)" --region "$AWS_REGION" \
    --query 'taskDefinition.containerDefinitions[0].image' --output text
  echo '$ aws cloudformation describe-stacks (status)'
  aws cloudformation describe-stacks --stack-name "$STACK_NAME" --region "$AWS_REGION" \
    --query 'Stacks[0].[StackName,StackStatus,CreationTime]' --output table
  echo '$ aws cloudformation list-stack-resources'
  aws cloudformation list-stack-resources --stack-name "$STACK_NAME" --region "$AWS_REGION" \
    --query 'StackResourceSummaries[].[LogicalResourceId,ResourceType,ResourceStatus]' --output table
} > evidence/02-ecr-digest-and-stack-resources.txt 2>&1

{
  echo "### 03. RDS metadata: private and encrypted ($(date -u +%Y-%m-%dT%H:%M:%SZ))"
  echo "\$ aws rds describe-db-instances --db-instance-identifier <DatabaseId>"
  aws rds describe-db-instances --db-instance-identifier "$DB" --region "$AWS_REGION" \
    --query 'DBInstances[0].{Status:DBInstanceStatus,Engine:Engine,EngineVersion:EngineVersion,Class:DBInstanceClass,PubliclyAccessible:PubliclyAccessible,StorageEncrypted:StorageEncrypted,MultiAZ:MultiAZ,BackupRetention:BackupRetentionPeriod,DeletionProtection:DeletionProtection,SubnetGroup:DBSubnetGroup.DBSubnetGroupName,VpcSecurityGroups:join(`,`,VpcSecurityGroups[].VpcSecurityGroupId)}' --output table
  echo '$ RDS subnets are the PRIVATE subnets (route 0.0.0.0/0 -> NAT, not IGW)'
  aws rds describe-db-instances --db-instance-identifier "$DB" --region "$AWS_REGION" \
    --query 'DBInstances[0].DBSubnetGroup.Subnets[].SubnetIdentifier' --output text | tr '\t' '\n' | while read -r s; do
      rt="$(aws ec2 describe-route-tables --region "$AWS_REGION" --filters Name=association.subnet-id,Values="$s" \
        --query 'RouteTables[0].Routes[?DestinationCidrBlock==`0.0.0.0/0`].[NatGatewayId,GatewayId] | [0]' --output text)"
      echo "  $s  default route via: $rt"
    done
  echo "  Stack outputs PrivateSubnetA/B: $(out PrivateSubnetA) $(out PrivateSubnetB)"
  echo '$ aws secretsmanager describe-secret (metadata only; the value is NOT retrieved)'
  aws secretsmanager describe-secret --secret-id "$SECRET" --region "$AWS_REGION" \
    --query '{Name:Name,Description:Description,RotationEnabled:RotationEnabled,Created:CreatedDate}' --output table
} > evidence/03-rds-private-encrypted.txt 2>&1

{
  echo "### 04. Security group proof ($(date -u +%Y-%m-%dT%H:%M:%SZ))"
  VPC="$(aws ec2 describe-security-groups --group-ids "$TSG" --region "$AWS_REGION" --query 'SecurityGroups[0].VpcId' --output text)"
  echo "\$ aws ec2 describe-security-groups --filters vpc-id=<lab VPC>"
  aws ec2 describe-security-groups --region "$AWS_REGION" --filters Name=vpc-id,Values="$VPC" \
    --query 'SecurityGroups[].{Group:GroupId,Description:Description}' --output table
  echo 'Ingress rules per group (port range, source CIDR or source SG):'
  aws ec2 describe-security-groups --region "$AWS_REGION" --filters Name=vpc-id,Values="$VPC" \
    --query 'SecurityGroups[].{Group:GroupId,Desc:Description,Ingress:IpPermissions[].{FromPort:FromPort,ToPort:ToPort,SourceCidrs:IpRanges[].CidrIp,SourceSecurityGroups:UserIdGroupPairs[].GroupId}}' --output json
  echo "Task security group (from stack output TaskSecurityGroupId): $TSG"
  DBSG="$(aws rds describe-db-instances --db-instance-identifier "$DB" --region "$AWS_REGION" --query 'DBInstances[0].VpcSecurityGroups[0].VpcSecurityGroupId' --output text)"
  echo "RDS security group: $DBSG"
  RULES="$(aws ec2 describe-security-groups --group-ids "$DBSG" --region "$AWS_REGION" --query 'SecurityGroups[0].IpPermissions' --output json)"
  python3 - "$RULES" "$TSG" <<'PY'
import json, sys
rules, tsg = json.loads(sys.argv[1]), sys.argv[2]
ok = (len(rules) == 1 and rules[0].get("FromPort") == 5432 and rules[0].get("ToPort") == 5432
      and not rules[0].get("IpRanges") and not rules[0].get("Ipv6Ranges")
      and [p["GroupId"] for p in rules[0].get("UserIdGroupPairs", [])] == [tsg])
print("CHECK: RDS SG has exactly one ingress rule, TCP 5432 from the ECS task SG only, no CIDR ranges:", "PASS" if ok else "FAIL")
PY
} > evidence/04-security-groups.txt 2>&1

echo "Wrote evidence/02..04"; grep -h "CHECK:" evidence/04-security-groups.txt
