variable "region" {
  type    = string
  default = "eu-west-2"
}

variable "cluster_name" {
  type = string
}

variable "oidc_provider_arn" {
  type        = string
  description = "The EKS cluster's IAM OIDC provider, for IRSA."
}

variable "namespace" {
  type    = string
  default = "ce-ai"
}

variable "image_repository" {
  type    = string
  default = "ghcr.io/manojrevenkar12-web/mcp-gateway-foundry"
}

variable "image_tag" {
  type    = string
  default = "0.1.0"
}

variable "oidc_issuer" {
  type        = string
  default     = ""
  description = "OIDC issuer whose tokens identify callers."
}

variable "entitlements_url" {
  type        = string
  default     = ""
  description = "Entitlement service the gateway reads licences from."
}

variable "legacy_cidrs" {
  type        = list(string)
  default     = []
  description = "Legacy systems reached through secure wrappers."
}

variable "identity_cidrs" {
  type    = list(string)
  default = []
}

variable "frozen_tools" {
  type    = list(string)
  default = []
}

variable "denials_per_hour" {
  type    = number
  default = 2000
}
