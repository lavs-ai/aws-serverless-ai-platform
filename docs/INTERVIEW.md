# Interview notes — AWS Serverless AI Agent Platform

## 5 likely questions, with short strong answers

### 1. "Walk me through the architecture."
"Client calls an API Gateway HTTP API, POST /invoke. That triggers a
Python Lambda that validates the input, checks the guardrails, then either
returns a deterministic demo reply or calls Amazon Bedrock. Metadata-only
records go to DynamoDB, data to a private S3 bucket, structured logs to
CloudWatch, and there's a monthly budget alarm at 80%. Everything is
Terraform, region ap-southeast-2, and apply is manual — CI only does fmt,
validate, and plan."

### 2. "How do you stop a runaway AI bill?"
"Three layers. First, the Lambda enforces a per-request cost cap before
any model call, using a deliberately conservative token estimate. Second,
max prompt length and max tokens are env vars, so they can be tightened
without a code change. Third, an AWS Budget alarms at 80% of the monthly
budget. Demo mode is the default, so a bad deploy can't call a model at
all — Bedrock IAM is only created in bedrock mode."

### 3. "How is this secure?"
"Least privilege throughout. The Lambda role can only write logs, use the
one DynamoDB table, and use the one S3 bucket. The bucket blocks all
public access, is versioned and encrypted. No secrets are in code or in
Git — the model id is a Terraform variable, and prompt text is never
logged or stored; only request metadata is persisted. The API has no auth
in this demo version — in production I'd add an API key or Cognito,
which is a trade-off I made for a portfolio demo."

### 4. "What happens when the model call fails?"
"The Bedrock call is wrapped so a failure returns a clean 502 with no
internal detail, and the cause is logged to CloudWatch as a structured
event. Persistence is best-effort and never fails a reply. Validation
failures return 400, cost-cap failures return 429, and bad JSON returns
400 — so a client can tell a bad request from a server problem."

### 5. "How would you take this to production?"
"Add authentication on the API, per-caller rate limiting, and a dead-letter
queue for failed invocations. Move the demo/budget defaults behind a real
cost model per model id, add alerts on 5xx rate and latency, and put
Terraform state in a remote backend with locking. Then load-test the
Lambda concurrency and set reserved concurrency so one caller can't
starve the others."

## 3 trade-offs made, and why

1. **Demo mode by default, not Bedrock.** A live model call costs money
   and needs a real AWS account. Demo mode lets anyone run, review, and
   interview on the code with zero spend, and the guardrails are identical
   in both modes.
2. **No auth on the API in this version.** Adding Cognito or API keys
   would make the demo harder to try. It is the first thing I'd add in
   production, and I say so in the answer above rather than pretending
   the demo is production-ready.
3. **Cost estimate, not exact metering.** The per-request cap uses a
   conservative token estimate (~4 chars per token), not the provider's
   actual token count. It is deliberately over-cautious, so it can only
   reject too early, never too late. Exact metering would need the
   provider's usage response, which varies by model.
