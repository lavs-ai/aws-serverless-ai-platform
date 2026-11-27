# AWS Serverless AI Agent Platform

An advanced, production-shaped AWS serverless platform for running a
guardrailed AI agent — built to be deployed, demoed, and talked about in a
Senior Cloud Engineer interview.

**Default mode is demo: no live model call, no AI spend, no secrets.**
Set `agent_mode = "bedrock"` and a `bedrock_model_id` to enable a live
Amazon Bedrock call, with the same guardrails applied first.

## Architecture

```
Client
  |
  v
API Gateway (HTTP API, POST /invoke)
  |
  v
Lambda (Python 3.12, app/handler.py)
  |-- demo mode: deterministic reply, no model call
  |-- bedrock mode: Amazon Bedrock (Converse API, pluggable model id)
  |
  +--> DynamoDB (metadata-only request records — no prompt text)
  +--> S3 (private, versioned, encrypted data bucket)
  |
  +--> CloudWatch Logs (structured JSON, 14-day retention)
  +--> AWS Budget alarm (80% of the monthly budget, email alert)
```

## What it proves

- **Serverless design:** API Gateway + Lambda, pay-per-use, no servers to patch.
- **Guardrails before spend:** prompt-length validation, max tokens, and a
  per-request cost cap enforced in code before any model call.
- **Least privilege:** the Lambda role can only write logs, write/read the
  one DynamoDB table, and read/write the one S3 bucket. Bedrock access is
  only created in `bedrock` mode.
- **Observability:** structured JSON logs, API Gateway access logs,
  14-day retention.
- **Cost control:** PAY_PER_REQUEST DynamoDB, a monthly AWS Budget with an
  80% alarm, and a per-request cost cap.
- **IaC + CI:** Terraform, with fmt / validate / plan in GitHub Actions
  and manual apply.

## Deploy with Terraform

Prerequisites: AWS CLI configured, Terraform >= 1.5.

```bash
cd terraform
terraform init
terraform plan \
  -var="budget_alert_email=you@example.com"
# Review the plan. Apply is manual — never auto-applied by CI.
terraform apply
terraform output api_endpoint
```

Test it (demo mode):

```bash
curl -X POST "$(terraform output -raw api_endpoint)/invoke" \
  -H "Content-Type: application/json" \
  -d '{"prompt": "Hello, what can you do?"}'
```

To enable a live model (costs apply — check Bedrock pricing first):

```bash
terraform apply \
  -var="agent_mode=bedrock" \
  -var="bedrock_model_id=anthropic.claude-3-5-sonnet-20241022-v2:0"
```

## Run locally

```bash
python3 -m py_compile app/handler.py
python3 - <<'PY'
import json
from app.handler import handler
print(handler({"body": json.dumps({"prompt": "Hello"})}))
PY
```

No AWS credentials are needed for the local demo run.

## Project layout

| Path | What it is |
| --- | --- |
| `app/handler.py` | Lambda handler: validation, guardrails, logging, Bedrock/demo |
| `terraform/main.tf` | Lambda, API Gateway, DynamoDB, S3, IAM, logs, budget |
| `terraform/variables.tf` | All inputs, with safe defaults (ap-southeast-2) |
| `terraform/outputs.tf` | API endpoint, Lambda, table, bucket |
| `.github/workflows/deploy.yml` | fmt / validate / plan on PR and push; apply is manual |
| `docs/INTERVIEW.md` | Interview questions, answers, and trade-offs |
| `docs/handover.md` | Handover a client could use |

## Design targets (labelled as targets, not measured results)

- Per-request cost cap default: US$0.05 (enforced, conservative estimate).
- Monthly budget default: US$20, alarm at 80%.
- Lambda timeout: 30 seconds; memory: 256 MB.
- Log retention: 14 days.

No client, metric, certification, or award is claimed for this project.
It is a portfolio / demo platform, built by Lavanya Bangari.
