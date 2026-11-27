variable "project_name" {
  description = "Name prefix for all resources."
  type        = string
  default     = "ai-agent-platform"
}

variable "aws_region" {
  description = "AWS region to deploy into."
  type        = string
  default     = "ap-southeast-2"
}

variable "agent_mode" {
  description = "demo (no live model call) or bedrock (live Amazon Bedrock call)."
  type        = string
  default     = "demo"

  validation {
    condition     = contains(["demo", "bedrock"], var.agent_mode)
    error_message = "agent_mode must be demo or bedrock."
  }
}

variable "bedrock_model_id" {
  description = "Bedrock model id, used only when agent_mode is bedrock."
  type        = string
  default     = ""
  sensitive   = true
}

variable "max_prompt_chars" {
  description = "Maximum prompt length in characters."
  type        = number
  default     = 4000
}

variable "max_tokens" {
  description = "Maximum tokens per model response."
  type        = number
  default     = 1024
}

variable "max_cost_usd_per_request" {
  description = "Per-request cost cap in USD (design target, enforced by the Lambda)."
  type        = number
  default     = 0.05
}

variable "monthly_budget_usd" {
  description = "Monthly AWS budget in USD for the budget alarm."
  type        = number
  default     = 20
}

variable "budget_alert_email" {
  description = "Email address for the 80% budget alarm. Required — pass it with -var, e.g. -var=\"budget_alert_email=you@example.com\"."
  type        = string
  default     = ""

  validation {
    condition     = var.budget_alert_email != ""
    error_message = "budget_alert_email must be set: the budget alarm needs an email address."
  }
}

variable "log_retention_days" {
  description = "CloudWatch Logs retention in days."
  type        = number
  default     = 14
}

variable "environment" {
  description = "Environment name, e.g. dev or prod."
  type        = string
  default     = "dev"
}
