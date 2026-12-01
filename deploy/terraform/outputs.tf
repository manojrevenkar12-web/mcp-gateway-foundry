output "gateway_role_arn" {
  value = aws_iam_role.gateway.arn
}

output "service_keys_secret_arn" {
  value = aws_secretsmanager_secret.service_keys.arn
}

output "oncall_topic_arn" {
  value = aws_sns_topic.oncall.arn
}
