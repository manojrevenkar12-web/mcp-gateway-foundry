# The gateway on an existing EKS cluster: namespace, legacy-system service keys in Secrets Manager read through IRSA,
# the Helm release, and CloudWatch alarms that page the platform on-call rota.

terraform {
  required_version = ">= 1.6"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = "~> 2.30"
    }
    helm = {
      source  = "hashicorp/helm"
      version = "~> 2.13"
    }
  }
}

provider "aws" {
  region = var.region
}

data "aws_eks_cluster" "this" {
  name = var.cluster_name
}

data "aws_eks_cluster_auth" "this" {
  name = var.cluster_name
}

provider "kubernetes" {
  host                   = data.aws_eks_cluster.this.endpoint
  cluster_ca_certificate = base64decode(data.aws_eks_cluster.this.certificate_authority[0].data)
  token                  = data.aws_eks_cluster_auth.this.token
}

provider "helm" {
  kubernetes {
    host                   = data.aws_eks_cluster.this.endpoint
    cluster_ca_certificate = base64decode(data.aws_eks_cluster.this.certificate_authority[0].data)
    token                  = data.aws_eks_cluster_auth.this.token
  }
}

locals {
  name = "mcp-gateway"
  tags = {
    service = local.name
    owner   = "ce-ai"
    tier    = "critical"
  }
}

resource "kubernetes_namespace" "this" {
  metadata {
    name = var.namespace

    labels = {
      "app.kubernetes.io/part-of" = "ce-ai"
    }
  }
}

resource "aws_secretsmanager_secret" "service_keys" {
  name        = "${local.name}/legacy-service-keys"
  description = "Service credentials the secure wrappers use for legacy systems. Never exposed to models or users."
  tags        = local.tags
}

data "aws_iam_policy_document" "assume" {
  statement {
    actions = ["sts:AssumeRoleWithWebIdentity"]
    principals {
      type        = "Federated"
      identifiers = [var.oidc_provider_arn]
    }
    condition {
      test     = "StringEquals"
      variable = "${replace(var.oidc_provider_arn, "/^.*oidc-provider\\//", "")}:sub"
      values   = ["system:serviceaccount:${var.namespace}:${local.name}"]
    }
  }
}

resource "aws_iam_role" "gateway" {
  name               = "${local.name}-irsa"
  assume_role_policy = data.aws_iam_policy_document.assume.json
  tags               = local.tags
}

data "aws_iam_policy_document" "read_key" {
  statement {
    actions   = ["secretsmanager:GetSecretValue"]
    resources = [aws_secretsmanager_secret.service_keys.arn]
  }
}

resource "aws_iam_role_policy" "read_key" {
  name   = "read-service-keys"
  role   = aws_iam_role.gateway.id
  policy = data.aws_iam_policy_document.read_key.json
}

resource "helm_release" "gateway" {
  name      = local.name
  namespace = kubernetes_namespace.this.metadata[0].name
  chart     = "${path.module}/../helm/mcp-gateway"

  values = [yamlencode({
    image          = { repository = var.image_repository, tag = var.image_tag }
    serviceAccount = { roleArn = aws_iam_role.gateway.arn }
    identity       = { issuer = var.oidc_issuer, entitlementsUrl = var.entitlements_url }
    egress         = { upstreamLabel = { "mcp-gateway/upstream" = "true" }, legacyCidrs = var.legacy_cidrs, identityCidrs = var.identity_cidrs, dnsNamespace = "kube-system" }
    frozen         = join(",", var.frozen_tools)
  })]
}

resource "aws_sns_topic" "oncall" {
  name = "${local.name}-oncall"
  tags = local.tags
}

resource "aws_cloudwatch_metric_alarm" "upstream_errors" {
  alarm_name          = "${local.name}-upstream-errors"
  alarm_description   = "Upstream MCP servers failing. Runbook: docs/runbooks.md, an upstream server is failing."
  namespace           = "ContainerInsights/Prometheus"
  metric_name         = "mcpgw_upstream_errors_total"
  dimensions          = { Service = local.name }
  statistic           = "Sum"
  period              = 60
  evaluation_periods  = 5
  threshold           = 20
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.oncall.arn]
  tags                = local.tags
}

resource "aws_cloudwatch_metric_alarm" "denials" {
  alarm_name          = "${local.name}-entitlement-denials"
  alarm_description   = "Entitlement denials above normal: a new licence code or a misdeclared tool. Runbook: docs/runbooks.md."
  namespace           = "ContainerInsights/Prometheus"
  metric_name         = "mcpgw_denied_total"
  dimensions          = { Service = local.name }
  statistic           = "Sum"
  period              = 3600
  evaluation_periods  = 1
  threshold           = var.denials_per_hour
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.oncall.arn]
  tags                = local.tags
}
