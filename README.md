# Account Opening Platform


## Services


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
