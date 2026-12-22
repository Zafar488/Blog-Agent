#!/usr/bin/env bash
set -euo pipefail

# Ubuntu 22.04/24.04 AWS EC2 / Lightsail deployment script
if ! command -v docker >/dev/null 2>&1; then
  sudo apt-get update -y
  sudo apt-get install -y docker.io docker-compose-v2
  sudo systemctl enable --now docker
fi

if [ ! -f .env ]; then
  echo "ERROR: .env not found. Copy .env.example to .env and fill credentials first."
  exit 1
fi

docker compose config --quiet
docker compose up --build -d
docker compose ps

echo "Waiting for backend health check via Nginx..."
for i in $(seq 1 20); do
  if curl -fsS http://127.0.0.1/health/live >/dev/null 2>&1; then
    echo "ContentPulse is LIVE on port 80!"
    exit 0
  fi
  sleep 2
done

echo "Containers started; check 'docker compose logs -f' if health check is still warming up."
