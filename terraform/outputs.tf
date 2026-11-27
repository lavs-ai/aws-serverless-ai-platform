output "api_endpoint" {
  description = "HTTP API endpoint URL."
  value       = aws_apigatewayv2_api.http.api_endpoint
}

output "lambda_function_name" {
  description = "Lambda function name."
  value       = aws_lambda_function.agent.function_name
}

output "dynamodb_table_name" {
  description = "DynamoDB table name."
  value       = aws_dynamodb_table.requests.name
}

output "s3_bucket_name" {
  description = "S3 bucket name."
  value       = aws_s3_bucket.agent_data.id
}

output "agent_mode" {
  description = "Agent mode the Lambda is running in."
  value       = var.agent_mode
}
