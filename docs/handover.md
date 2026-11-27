# Handover — AWS Serverless AI Agent Platform

What the client receives at the end of a setup. This is the document a
client can hand to any engineer.

## What was built

- API Gateway HTTP API — `POST /invoke`
- Lambda (Python 3.12) — validation, guardrails, demo / Bedrock modes
- DynamoDB — metadata-only request records (no prompt text stored)
- S3 — private, versioned, encrypted data bucket
- CloudWatch Logs — structured JSON, 14-day retention
- AWS Budget — alarm at 80% of the monthly budget

## What the client owns

- All code in their GitHub repo
- All resources in their AWS account
- This handover document

## How to use it

```bash
curl -X POST "<api_endpoint>/invoke" \
  -H "Content-Type: application/json" \
  -d '{"prompt": "Hello"}'
```

The response contains `request_id`, `mode`, `reply`, and `duration_ms`.

## Access

- The Lambda runs under a least-privilege role the client can inspect in
  the Terraform code (`terraform/main.tf`).
- Bedrock access exists only when `agent_mode = "bedrock"`.
- No shared root credentials. No secrets in Git.

## Cost controls (design targets)

- Per-request cost cap: US$0.05 by default, enforced before any model call.
- Monthly budget: US$20 by default, alarm at 80%.
- These are defaults to review with the client, not measured results.

## If something goes wrong

1. Check CloudWatch Logs for the Lambda function.
2. Check the budget alarm email.
3. Check the API Gateway access logs for 4xx / 5xx responses.
4. Contact Lavanya — reply within one business day.

## Next steps the client can choose

- Add authentication (API key or Cognito) before exposing the API publicly.
- Review the model, limits, and budget for their real traffic.
- Or leave it in demo mode — the setup keeps working, and the client owns it.
