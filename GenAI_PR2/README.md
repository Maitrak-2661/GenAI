# Multi-Provider AI Toolkit (GenAI PR 2)

One Streamlit app with a **Gemini / Groq / OpenAI** switcher and five AI tools.
Structured outputs are validated with Pydantic.

## Features
- **WhatsApp Reply:** 3 reply options and the sentiment of the incoming message
- **JSON Generator:** fake dataset as a downloadable JSON file
- **Quiz Maker:** multiple-choice quiz from your notes, with scoring
- **Story Creator:** idea to story to image prompts to storybook, with retries and checkpoint
- **Invoice & Vision:** invoice extraction with CSV export, image describer, document analyzer, image comparison

## Setup (free path)
```bash
python -m venv .venv
.venv\Scripts\activate            # Mac/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
copy .env.example .env            # Mac/Linux: cp .env.example .env
python make_invoices.py
python -m streamlit run app.py
```
Add these keys to `.env` (never commit this file):
- `GEMINI_API_KEY` from Google AI Studio
- `GROQ_API_KEY` from console.groq.com
- `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID` from Cloudflare Workers AI

## Project files
- `app.py`: Streamlit app
- `llm_client.py`: provider client, streaming, retry loop, call log
- `schemas.py`: Pydantic models
- `tools.py`: tool logic
- `chat_cli.py`: terminal chatbot
- `GenAI_PR2.ipynb`: experiments
- `calls_log.csv`: log of API calls

## Models used
Checked on 29 Dec 2026.
- **Gemini text and vision:** `gemini-3.8-flash`
- **Groq text:** `openai/gpt-oss-120b`, `openai/gpt-oss-20b` (after daily limit)
- **Groq vision:** `qwen/qwen3.8-27b`
- **Images:** `@cf/black-forest-labs/flux-1-schnell`

## Problems I faced
- `401 Invalid API Key`: the Groq key in `.env` was wrong.
- `503`: the server was busy, so calls need retries.
- `429`: free-tier limits were reached, so I changed provider or model.

## Screenshots
![Reply Assistant](screenshots/reply.png)

![JSON Generator](screenshots/json.png)

![Quiz Maker](screenshots/quiz.png)

![Story Creator](screenshots/story.png)

![Invoice Extractor](screenshots/invoice.png)

![Call Log](screenshots/log.png)

## AI-use declaration
I used Claude (Anthropic) to generate the code, notebook and this README, and to help fix errors.
My own work: _write what you ran, tested, changed and learned_.

## Video
Link: _add here_
