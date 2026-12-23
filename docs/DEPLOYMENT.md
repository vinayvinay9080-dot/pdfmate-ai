# Deployment Guide

## Option 1: Docker on any server

```bash
cp .env.example .env
# Edit .env and add your real secrets.
docker compose up --build -d
```

Open:

```text
http://localhost:8000
```

Put the server behind HTTPS with Caddy, Nginx or your cloud provider's
load balancer before connecting the WhatsApp webhook.

## Option 2: Render

1. Push this repository to GitHub.
2. In Render, create a new **Blueprint** from the repository.
3. Render reads `render.yaml`.
4. Add the secret environment variables when prompted:
   - `AI_API_KEY`
   - `WHATSAPP_TOKEN`
   - `WHATSAPP_PHONE_NUMBER_ID`
   - `WHATSAPP_APP_SECRET`
5. Deploy and open `/api/health`.
6. Use the Render HTTPS URL for the WhatsApp webhook.

The included Render configuration uses a persistent disk for uploaded and
generated files.

## Option 3: Railway / Fly.io / VPS

Use the included `Dockerfile`. Set the same environment variables from
`.env.example`, expose port `8000`, and attach persistent storage at
`/app/data`.

## Environment variables

| Variable | Required | Purpose |
| --- | --- | --- |
| `DASHBOARD_API_KEY` | Production | Protects dashboard APIs |
| `AI_API_KEY` | For translation | OpenAI-compatible AI provider key |
| `AI_MODEL` | No | AI model name |
| `WHATSAPP_TOKEN` | WhatsApp | Meta access token |
| `WHATSAPP_PHONE_NUMBER_ID` | WhatsApp | Sending phone number ID |
| `WHATSAPP_VERIFY_TOKEN` | WhatsApp | Webhook verification secret |
| `WHATSAPP_APP_SECRET` | Production | Webhook signature verification |
| `MAX_UPLOAD_MB` | No | Maximum PDF size |
| `MAX_PAGES` | No | Maximum pages per PDF |

## Scaling notes

The first version uses SQLite and local file storage to stay simple and
cheap. For a public multi-user launch:

1. Move documents to S3-compatible encrypted object storage.
2. Move SQLite tables to PostgreSQL.
3. Process WhatsApp jobs through a queue such as Redis + Celery/RQ.
4. Add user accounts, rate limits and abuse detection.
5. Add automatic deletion after the retention period.
6. Add OCR for scanned PDFs.
