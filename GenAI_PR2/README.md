# GenAI PR 2: Multi-Provider AI Toolkit

Streamlit app with a Gemini / Groq / OpenAI switcher and five tools: WhatsApp Reply Assistant,
JSON Generator, Notes Quiz Maker, Story Image Creator, Invoice Extractor (plus vision tools).

## Setup (free path)
    python -m venv .venv
    .venv\Scripts\activate          # Mac/Linux: source .venv/bin/activate
    pip install -r requirements.txt
    copy .env.example .env          # Mac/Linux: cp .env.example .env
    python make_invoices.py
    streamlit run app.py
Keys: Gemini (Google AI Studio), Groq (console.groq.com), Cloudflare (Workers AI token + account ID).

## Model IDs
| Provider | Text | Vision | Date checked |
|---|---|---|---|
| Gemini | gemini-3.8-flash | gemini-3.8-flash | |
| Groq | openai/gpt-oss-120b | qwen/qwen3.8-27b | |
| Image | Cloudflare FLUX.1 schnell | | |

## Results (fill from your notebook run)
### Tokens
### JSON reliability
### Retries
### Invoice accuracy
### Provider log

## Screenshots
Add 6 screenshots from `screenshots/`.

## AI-use declaration
I used Claude (Anthropic) to generate the starter code, notebook and README template.
I then: _write what you ran, tested, changed and learned_.

## Video
Link: _add here_
