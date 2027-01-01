# Account Opening Platform

Captures a customer's account application and delivers it to three downstream systems: KYC, core banking and CRM. If one system is down, the others still receive the application, and the failed delivery is retried without creating a duplicate account.

This is a personal DevOps lab. All customer data is synthetic and the downstream systems are simulated.

## Services

| Service | Purpose |
| --- | --- |
| account-web | Serves the application form and forwards API requests |
| account-api | Validates and stores applications, then queues one message per downstream system |
| account-dispatcher | Delivers the messages, retries failures and records each delivery status |
| downstream-stub | Simulates KYC, core banking and CRM, including slow and failed responses |

## Failure handling

- Each downstream system has its own queue, so one outage does not block the others.
- An idempotency key stops a retry from being processed twice.
- After five failed attempts, the message moves to a poison queue for manual replay.

## Run locally

Requires Docker with Compose, curl and jq.

```bash
cp deploy/compose/.env.example deploy/compose/.env
export COMPOSE_FILE=deploy/compose/compose.yaml
docker compose up -d --build --wait
```

Open http://127.0.0.1:8080.

## Test

```bash
./scripts/bash/smoke-test.sh
```
