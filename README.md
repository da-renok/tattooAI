<div align="center">

# TattooAI Studio

**From an idea to a sketch, and from a sketch to your artist.**

![Python](https://img.shields.io/badge/Python-3.12+-3776AB?style=flat-square&logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-6.1-092E20?style=flat-square&logo=django&logoColor=white)
![Cloudflare Workers AI](https://img.shields.io/badge/Cloudflare_Workers_AI-F38020?style=flat-square&logo=cloudflare&logoColor=white)

[Getting started](#getting-started) • [Environment variables](#environment-variables)

</div>

---

## Team

- **Daria Burenko**
- **Antonii Polovko**


## About the project

TattooAI Studio is a web application for a tattoo studio that helps clients find their artist and visualize the idea of their future tattoo. The main goal is to simplify communication between the client and the tattoo artist at the sketch development stage with the help of artificial intelligence.

### What makes the project special

> *"I don't know how to explain it"*

Integration with a generative AI API (Cloudflare Workers AI, FLUX.1 schnell model) to create an approximate tattoo sketch from the client's text description. This solves the problem above and gives the artist a visual basis for understanding the client's idea before developing the final custom design.

### Main features

- **Catalog:** artists with filtering by style and viewing of their work.
- **Accounts:** registration, authentication, and profile management.
- **Requests:** creating a tattoo session request with attached references and generated sketches.
- **Artist account:** personal account for the artist with a history of client requests.

### Roles

| Role | What they can do |
| --- | --- |
| **Guest** | Browse the catalog of artists, their portfolios, available styles, and general information about the studio |
| **User (Client)** | Generate draft sketches with the AI tool, save them in their profile, and send a request to a chosen artist for refinement and to book a session |
| **Tattoo artist** | Access a request panel with the AI sketches and idea descriptions sent by clients, and manage their own portfolio |
| **Administrator** | Manage the list of artists, styles, bookings, and platform content |

---

## Getting started

**You will need:** Python 3.12 or newer and Git.

### 1. Clone the repository

```bash
git clone https://github.com/da-renok/tattooAI.git
cd tattooAI
```

### 2. Create and activate a virtual environment

Windows (PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

macOS / Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Create the `.env` file

```bash
cp .env.example .env
```

Then fill it in as described in [Environment variables](#environment-variables). At minimum, replace `DJANGO_SECRET_KEY`.

### 5. Run the development server

```bash
python manage.py runserver
```

Open <http://127.0.0.1:8000/>

---

## Environment variables

| Variable | Required | Description |
| --- | --- | --- |
| `DJANGO_SECRET_KEY` | Yes | Django secret key, individual for each developer |
| `DEBUG` | No (default `True`) | `True` for local development, `False` in production |
| `ALLOWED_HOSTS` | No (default `localhost,127.0.0.1`) | Comma-separated hosts the server answers to |
| `CORS_ALLOWED_ORIGINS` | No (default `http://localhost:5173`) | Comma-separated frontend origins allowed to call the API |
| `CLOUDFLARE_ACCOUNT_ID` | For sketch generation | Cloudflare account ID |
| `CLOUDFLARE_API_TOKEN` | For sketch generation | Cloudflare API token with Workers AI access |

### Django secret key

Everyone generates their own key for local development. With the virtual environment activated, run:

```bash
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Copy the output into `.env`:

```env
DJANGO_SECRET_KEY='your-generated-key'
```

### Cloudflare Workers AI credentials

Sketch generation uses [Cloudflare Workers AI](https://developers.cloudflare.com/workers-ai/). Without these credentials, everything except sketch generation works. There are two ways to get them:

- **Ask the team** for our shared credentials. We share them privately.
- **Create your own** for free:
  1. Sign up at [Cloudflare](https://dash.cloudflare.com/sign-up).
  2. Open **AI** → **Workers AI** in the dashboard and select **Use REST API**.
  3. Click **Create a Workers AI API Token** and copy the token.
  4. Copy the **Account ID** from the same page.

The free plan includes a daily limit that is more than enough for testing.

Add them to `.env`:

```env
CLOUDFLARE_ACCOUNT_ID='your-account-id'
CLOUDFLARE_API_TOKEN='your-api-token'
```
