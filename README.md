<div align="center">

<img src="./assets/banner.svg" alt="PDFMate AI" width="100%" />

<br/>

![Python](https://img.shields.io/badge/Python-3.12-111827?style=for-the-badge&logo=python&logoColor=FFD700)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-111827?style=for-the-badge&logo=fastapi&logoColor=FFD700)
![WhatsApp](https://img.shields.io/badge/WhatsApp-Cloud%20API-111827?style=for-the-badge&logo=whatsapp&logoColor=FFD700)
![Docker](https://img.shields.io/badge/Docker-Ready-111827?style=for-the-badge&logo=docker&logoColor=FFD700)
![License](https://img.shields.io/badge/License-MIT-111827?style=for-the-badge&logo=opensourceinitiative&logoColor=FFD700)

### 👑 Built by Vinay 👑

### Send PDF → Tell AI what to change → Receive edited PDF on WhatsApp

**PDFMate AI** is a WhatsApp-first AI PDF editor with a premium web dashboard,
real PDF processing, conversation history and automatic file delivery.

</div>

---

## ✨ What It Does

Send a PDF to the PDFMate WhatsApp number, then write normal instructions:

```text
Summarize this PDF
Translate to Hindi
Correct spelling and grammar
Replace "Old Name" with "New Name"
Remove page 2
Extract pages 1-3
Compress this PDF
Convert to Word
Extract tables
Extract text
Fill field name = Vinay
Merge my last two PDFs
What is the total amount?
```

PDFMate processes the document and automatically sends the new file back.

> The original PDF is never overwritten. Every operation creates a new file.

---

## 🚀 Features

### WhatsApp experience
- Official **WhatsApp Business Cloud API** integration
- Receive PDF documents directly in chat
- Natural-language instructions
- Automatic edited-file delivery
- Conversation history per user
- Friendly progress and error messages
- Webhook verification and signature checking

### PDF tools
- Exact text replacement while preserving page layout
- Page removal, extraction, rotation and merging
- PDF compression
- PDF to Word conversion
- Table extraction to CSV
- Text extraction
- AcroForm field filling
- Document information and scanned-PDF detection

### AI tools
- Document summarization
- Multi-language translation with an AI provider key
- Spelling and grammar correction
- Question answering from the document
- OpenAI-compatible provider support
- Honest local fallback for basic summary and proofreading

### Dashboard
- Total PDFs processed
- Recent documents
- Processing jobs and status
- WhatsApp connection status
- Active users and download history
- Upload-and-edit interface
- Premium responsive dark/light design

### Security
- Secrets only through environment variables
- WhatsApp webhook signature verification
- Optional dashboard API key
- PDF signature, size and page-limit validation
- Password-protected PDF detection
- Random internal file names
- No fake success messages: unsupported operations return clear errors

---

## 🏗️ Architecture

```text
WhatsApp User
     │
     ▼
Meta WhatsApp Cloud API
     │  webhook
     ▼
FastAPI Backend ─────► SQLite (documents, jobs, messages, downloads)
     │
     ├──► PDF Engine (PyMuPDF + pypdf + ReportLab + python-docx)
     ├──► AI Service (OpenAI-compatible API + local fallback)
     └──► WhatsApp Client (download media, upload result, send document)

Web Dashboard ───────► Same FastAPI backend and processing pipeline
```

### Technology stack

| Layer | Technology |
| --- | --- |
| Backend API | Python + FastAPI |
| PDF processing | PyMuPDF, pypdf, ReportLab, python-docx |
| AI | OpenAI-compatible chat API |
| Messaging | WhatsApp Business Cloud API |
| Dashboard | Responsive HTML, CSS and JavaScript |
| Database | SQLite for simple deployment |
| Deployment | Docker, Docker Compose, Render blueprint |

---

## ⚡ Quick Start

### 1. Clone

```bash
git clone https://github.com/vinayvinay9080-dot/pdfmate-ai.git
cd pdfmate-ai
```

### 2. Create environment file

```bash
cp .env.example .env
```

For local dashboard testing, the AI and WhatsApp keys can stay empty.
Basic summarization, proofreading and all PDF operations still work.
Translation requires `AI_API_KEY`.

### 3. Install and run

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
uvicorn app.main:app --app-dir backend --reload
```

Open:

```text
http://localhost:8000
```

API documentation:

```text
http://localhost:8000/docs
```

### 4. Run with Docker instead

```bash
docker compose up --build
```

---

## 💬 Connect WhatsApp

Follow the complete step-by-step guide:

### [WhatsApp Setup Guide](docs/WHATSAPP_SETUP.md)

You will need:

```env
WHATSAPP_TOKEN=
WHATSAPP_PHONE_NUMBER_ID=
WHATSAPP_VERIFY_TOKEN=
WHATSAPP_APP_SECRET=
```

Webhook URL:

```text
https://your-domain.example/webhooks/whatsapp
```

> A personal WhatsApp account cannot be used as the bot. PDFMate uses a
> WhatsApp Business number through Meta's official Cloud API.

---

## 🔑 Environment Variables

| Variable | Purpose |
| --- | --- |
| `AI_API_KEY` | AI provider key for translation and best-quality AI results |
| `AI_BASE_URL` | OpenAI-compatible API base URL |
| `AI_MODEL` | AI model name |
| `WHATSAPP_TOKEN` | Meta WhatsApp access token |
| `WHATSAPP_PHONE_NUMBER_ID` | WhatsApp sending number ID |
| `WHATSAPP_VERIFY_TOKEN` | Secret used to verify the webhook |
| `WHATSAPP_APP_SECRET` | Secret used to verify webhook signatures |
| `DASHBOARD_API_KEY` | Protects dashboard APIs in production |
| `MAX_UPLOAD_MB` | Maximum PDF upload size |
| `MAX_PAGES` | Maximum pages per PDF |

See [`.env.example`](.env.example) for the full list.

---

## 🧪 Tests

```bash
pip install pytest httpx
python -m pytest tests -q
```

The test suite covers:

- Natural-language instruction parsing
- PDF validation and text extraction
- Layout-preserving text replacement
- Page removal
- Compression
- PDF to Word conversion
- WhatsApp webhook signature verification
- Dashboard upload, processing and download APIs
- WhatsApp webhook verification

---

## 📁 Project Structure

```text
pdfmate-ai/
├── backend/
│   ├── requirements.txt
│   └── app/
│       ├── main.py          # API, dashboard host, WhatsApp webhook
│       ├── processor.py     # Instruction-to-operation pipeline
│       ├── pdf_engine.py    # Real PDF operations
│       ├── ai_service.py    # AI + local fallback
│       ├── whatsapp.py      # WhatsApp Cloud API client
│       ├── intent.py        # Natural-language command parser
│       ├── db.py            # SQLite data layer
│       └── config.py        # Environment configuration
├── frontend/
│   ├── index.html           # Premium dashboard
│   ├── styles.css
│   └── app.js
├── tests/
│   └── test_pdfmate.py
├── docs/
│   ├── WHATSAPP_SETUP.md
│   └── DEPLOYMENT.md
├── assets/
│   └── banner.svg
├── Dockerfile
├── docker-compose.yml
├── render.yaml
└── README.md
```

---

## 🌐 Deploy

PDFMate includes:

- `Dockerfile` for any container platform
- `docker-compose.yml` for a VPS
- `render.yaml` for one-click Render blueprint deployment

Read the [Deployment Guide](docs/DEPLOYMENT.md).

---

## ⚠️ Honest Limitations

- Scanned/image-only PDFs need OCR before text editing, translation or
  summarization. PDFMate detects and reports this instead of faking a result.
- Summary, translation and proofreading create a clean new PDF; they do not
  preserve every original font and layout element.
- Exact text replacement preserves the original page layout.
- Translation requires an AI provider key.
- SQLite and local storage are ideal for the first launch. For large-scale
  public use, move to PostgreSQL, object storage and a job queue.

---

## 🗺️ Roadmap

- [ ] OCR for scanned PDFs
- [ ] Voice-note instructions on WhatsApp
- [ ] PDF signing
- [ ] Image replacement inside PDFs
- [ ] User accounts and subscription plans
- [ ] PostgreSQL + S3 storage
- [ ] Redis job queue for large documents
- [ ] Admin analytics and abuse controls

---

## 👑 Author

**Vinay**  
B.Tech CSE Student, CMR University, Bangalore

[![GitHub](https://img.shields.io/badge/GitHub-vinayvinay9080--dot-111827?style=for-the-badge&logo=github&logoColor=FFD700)](https://github.com/vinayvinay9080-dot)
[![Instagram](https://img.shields.io/badge/Instagram-%40itzzvinay24-111827?style=for-the-badge&logo=instagram&logoColor=FFD700)](https://www.instagram.com/itzzvinay24/)

---

<div align="center">

### Send PDF. Tell AI. Receive magic. ✨

If PDFMate AI helps you, consider giving this repository a ⭐

</div>
