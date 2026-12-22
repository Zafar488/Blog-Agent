# AWS Deployment Guide (`docs/AWS_DEPLOYMENT.md`)

## Target Platforms
- **Primary**: AWS EC2 (Ubuntu 22.04 / 24.04 LTS, `t3.small` or `t3.medium`, Security Group allowing inbound TCP `22`, `80`, `443`).
- **Alternative**: AWS Lightsail (Ubuntu Linux instance with static IP and firewall ports `80`/`443`).

## Architecture on AWS
- **Nginx Reverse Proxy** (`infrastructure/nginx.conf`) on port `80`/`443`:
  - `/` -> Next.js 15 Frontend (`frontend:3000`, standalone production build)
  - `/api/` -> FastAPI Backend (`backend:8000`, `proxy_buffering off` for SSE streaming)
  - `/health` -> FastAPI health endpoints
- **External Managed Cloud Data**:
  - **Supabase PostgreSQL**: Use the **IPv4 Session Pooler** connection string (`aws-0-<region>.pooler.supabase.com:5432`) in `.env` (`DATABASE_URL`) so EC2 connects reliably over IPv4 with `sslmode=require`.
  - **Supabase Storage**: `blog-assets` bucket for generated assets.
  - **Redis Cloud**: External Redis URL for LLM/research caching and rate-limit coordination.

## Ubuntu Cloud Deployment Commands
```bash
# 1. Clone repository on EC2/Lightsail
git clone <your-repo-url> contentpulse
cd contentpulse

# 2. Configure environment (never bake .env into Docker images)
cp .env.example .env
nano .env
# Ensure CORS_ORIGINS includes your EC2 public IP or domain, e.g.:
# CORS_ORIGINS=http://<EC2_PUBLIC_IP>,https://your-domain.com

# 3. Launch full stack (Next.js + FastAPI + Nginx)
chmod +x scripts/start_ubuntu.sh
./scripts/start_ubuntu.sh
```

## Verify Live Deployment on EC2
```bash
docker compose ps
curl -s http://127.0.0.1/health/live
curl -s http://127.0.0.1/api/v1/system/health
```
Then open `http://<EC2_PUBLIC_IP>` in your browser.

## HTTPS with Let's Encrypt (Certbot)
```bash
sudo apt-get install -y certbot python3-certbot-nginx
sudo certbot --nginx -d your-domain.example.com
```
