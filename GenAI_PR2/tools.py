"""Logic of the tools, shared by app.py and the notebook."""
import base64, hashlib, io, json, logging, os, time
from pathlib import Path

import requests
from PIL import Image, ImageDraw

from llm_client import chat, get_structured, image_part, model_for
from schemas import Dataset, Invoice, Quiz, ReplyOptions, Story

OUT = Path(__file__).with_name("outputs")
OUT.mkdir(exist_ok=True)
logging.basicConfig(filename=OUT / "errors.log", level=logging.INFO)

REPLY_TEMPLATE = ("Incoming WhatsApp message: {message}\n"
                  "Sender is my: {relationship}\nTone: {tone}\nLanguage: {language}\n"
                  "Length: {length}\nWrite 3 different reply options and judge the "
                  "sentiment of the incoming message.")


def user(text):
    return [{"role": "user", "content": text}]


def reply_assistant(provider, **fields):
    return get_structured(ReplyOptions, user(REPLY_TEMPLATE.format(**fields)), provider=provider)[0]


def generate_dataset(provider, description, rows):
    prompt = (f"Create exactly {rows} rows of fake data: {description}. "
              'Use the key "rows" for the array. All rows share the same keys.')
    for _ in range(3):
        data = get_structured(Dataset, user(prompt), provider=provider)[0].rows
        if len(data) == rows and all(r.keys() == data[0].keys() for r in data):
            return data
    raise ValueError("Model did not return the requested rows. Try fewer rows.")


def make_quiz(provider, notes, n):
    if not 200 <= len(notes.split()) <= 800:
        raise ValueError("Notes must be 200-800 words.")
    prompt = (f"Using ONLY the notes below, write exactly {n} multiple-choice questions.\n"
              f"NOTES:\n{notes}")
    for _ in range(3):
        quiz = get_structured(Quiz, user(prompt), provider=provider)[0]
        if len(quiz.questions) == n:
            return quiz
    raise ValueError("Wrong number of questions returned. Try again.")


def generate_image(prompt, tries=3):
    """Cloudflare Workers AI. Returns image bytes; retries with backoff."""
    account, token = os.getenv("CLOUDFLARE_ACCOUNT_ID"), os.getenv("CLOUDFLARE_API_TOKEN")
    if not account or not token:
        raise ValueError("Set CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN in .env")
    model = os.getenv("CLOUDFLARE_IMAGE_MODEL", "@cf/black-forest-labs/flux-1-schnell")
    url = f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{model}"
    for i in range(tries):
        try:
            r = requests.post(url, headers={"Authorization": f"Bearer {token}"},
                              json={"prompt": prompt[:2048]}, timeout=90)
            r.raise_for_status()
            return base64.b64decode(r.json()["result"]["image"])
        except (requests.RequestException, KeyError, ValueError) as e:
            logging.warning("image attempt %s failed: %s", i + 1, e)
            if i == tries - 1:
                raise
            time.sleep(2 ** i)


def placeholder(text):
    img = Image.new("RGB", (768, 768), "lightgray")
    ImageDraw.Draw(img).text((30, 370), f"Image not available: {text}"[:110], fill="black")
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


def story_chain(provider, idea, style, status=print):
    """idea -> story JSON -> image prompts -> images -> PNG. Resumes from checkpoint."""
    folder = OUT / ("story_" + hashlib.md5(f"{idea}|{style}".encode()).hexdigest()[:8])
    folder.mkdir(exist_ok=True)
    checkpoint = folder / "checkpoint.json"
    state = json.loads(checkpoint.read_text()) if checkpoint.exists() else {}

    def save():
        checkpoint.write_text(json.dumps(state, indent=2))

    if "story" not in state:
        status("Step 1: writing story")
        story = get_structured(Story, user(
            f"Write a children's story in 3-4 scenes about: {idea}. Describe the main "
            "character's looks in detail."), provider=provider)[0]
        state["story"] = story.model_dump()
        save()
    story = Story.model_validate(state["story"])
    status("Step 2: building image prompts")
    state["prompts"] = [f"{style} style. {story.character_description}. {s.action}"
                        for s in story.scenes]
    save()
    paths, failed = [], []
    for i, prompt in enumerate(state["prompts"], 1):
        path = folder / f"scene{i}.png"
        if not path.exists():
            status(f"Step 3: image {i} of {len(state['prompts'])}")
            try:
                Image.open(io.BytesIO(generate_image(prompt))).save(path, "PNG")
            except Exception as e:
                logging.error("scene %s: %s", i, e)
                failed.append(i)
                path = folder / f"scene{i}_placeholder.png"
                path.write_bytes(placeholder(f"scene {i}"))
        paths.append(path)
    return story, state["prompts"], paths, failed


def ask_vision(provider, prompt, images):
    """images = list of (bytes, mime_type)."""
    content = [{"type": "text", "text": prompt}] + [image_part(b, m) for b, m in images]
    return chat(provider, [{"role": "user", "content": content}],
                model=model_for(provider, vision=True))


def extract_invoice(provider, data, mime):
    content = [{"type": "text", "text":
                "Extract this invoice. Copy the printed numbers exactly; do not correct them."},
               image_part(data, mime)]
    inv = get_structured(Invoice, [{"role": "user", "content": content}], provider=provider,
                         model_id=model_for(provider, vision=True))[0]
    return inv, inv.problems()
