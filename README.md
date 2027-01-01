# Account Opening Platform

<What it does and which problem it solves, in two sentences. Say it is a personal lab using synthetic data.>

## Services
<One line each: account-web, account-api, account-dispatcher, downstream-stub>

## Run locally
```bash
cp deploy/compose/.env.example deploy/compose/.env
export COMPOSE_FILE=deploy/compose/compose.yaml
docker compose up -d --build --wait
```

## Test
```bash
./scripts/bash/smoke-test.sh
```
