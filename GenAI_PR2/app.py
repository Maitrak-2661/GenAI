import io
import pandas as pd
import streamlit as st

import tools
from llm_client import PROVIDERS, LOG_FILE, chat, friendly_error, last_call, model_for

st.set_page_config(page_title="Multi-Provider AI Toolkit", layout="wide")
st.title("Multi-Provider AI Toolkit")

provider = st.sidebar.selectbox("Provider", list(PROVIDERS))
try:
    st.sidebar.caption(f"Text: {model_for(provider)}\n\nVision: {model_for(provider, True)}")
except ValueError as e:
    st.sidebar.warning(str(e))


def run(fn, *args, **kwargs):
    """Call fn, show a clear error, then show tokens / latency / cost."""
    last_call.clear()
    try:
        with st.spinner("Working..."):
            return fn(*args, **kwargs)
    except Exception as e:
        st.error(friendly_error(e))
    finally:
        show_stats()


def show_stats():
    if last_call:
        cost = last_call["cost_usd"]
        st.caption(f"Last call: {last_call['input_tokens']} in / {last_call['output_tokens']} out, "
                   f"{last_call['latency_s']} s, est. cost "
                   f"{'unknown' if cost is None else f'${cost:.6f}'}")


t1, t2, t3, t4, t5 = st.tabs(["WhatsApp Reply", "JSON Generator", "Quiz Maker",
                              "Story Creator", "Invoice & Vision"])

with t1:
    message = st.text_area("Incoming message", "Bro are you coming tomorrow?")
    a, b, c, d = st.columns(4)
    fields = dict(
        message=message,
        relationship=a.selectbox("Relationship", ["friend", "parent", "boss", "teacher", "client"]),
        tone=b.selectbox("Tone", ["friendly", "formal", "funny", "apologetic", "firm", "excited"]),
        language=c.selectbox("Language", ["English", "Hindi", "Gujarati", "Hinglish"]),
        length=d.selectbox("Length", ["short", "medium", "long"]))
    if st.button("Get 3 replies", disabled=not message.strip()):
        result = run(tools.reply_assistant, provider, **fields)
        if result:
            s = result.incoming_sentiment
            st.info(f"Sentiment: {s.label} ({s.confidence:.0%}). {'; '.join(s.reasons)}")
            for reply in result.replies:
                st.code(reply, language=None)
    if st.button("Stream one quick reply", disabled=not message.strip()):
        last_call.clear()
        try:
            prompt = f"Write one {fields['tone']} {fields['language']} reply to: {message}"
            st.write_stream(chat(provider, tools.user(prompt), stream=True))
            st.caption(f"First token after {last_call.get('first_token_s')} s")
            show_stats()
        except Exception as e:
            st.error(friendly_error(e))

with t2:
    desc = st.text_input("Describe the dataset", "students with name, age, city, marks")
    n = st.number_input("Rows", 1, 50, 5)
    if st.button("Generate JSON"):
        rows = run(tools.generate_dataset, provider, desc, int(n))
        if rows:
            st.session_state.rows = rows
    if "rows" in st.session_state:
        df = pd.DataFrame(st.session_state.rows)
        st.dataframe(df)
        st.download_button("Download JSON", df.to_json(orient="records", indent=2), "data.json")

with t3:
    notes = st.text_area("Paste your notes (200-800 words)", height=200)
    st.caption(f"{len(notes.split())} words")
    n = st.slider("Questions", 1, 10, 5)
    if st.button("Make quiz"):
        quiz = run(tools.make_quiz, provider, notes, n)
        if quiz:
            st.session_state.quiz = quiz
            st.session_state.quiz_id = st.session_state.get("quiz_id", 0) + 1
    if "quiz" in st.session_state:
        with st.form("quiz_form"):
            picks = [st.radio(f"{i + 1}. {q.question}", q.options, index=None,
                              key=f"q{st.session_state.quiz_id}_{i}")
                     for i, q in enumerate(st.session_state.quiz.questions)]
            if st.form_submit_button("Submit"):
                score = 0
                for q, pick in zip(st.session_state.quiz.questions, picks):
                    right = q.options[q.correct_index]
                    score += pick == right
                    st.write(f"{'✅' if pick == right else '❌'} {right}: {q.explanation}")
                st.success(f"Score: {score}/{len(picks)}")

with t4:
    idea = st.text_input("Story idea", "a small robot who learns to plant trees")
    style = st.selectbox("Style", ["watercolor", "cartoon", "pixel art", "3D render"])
    if st.button("Create storybook"):
        with st.status("Running chain...", expanded=True) as status:
            try:
                story, prompts, paths, failed = tools.story_chain(provider, idea, style, st.write)
                status.update(label="Done with placeholders" if failed else "Done",
                              state="error" if failed else "complete")
                st.session_state.book = (story, prompts, paths, failed)
            except Exception as e:
                status.update(label="Failed", state="error")
                st.error(friendly_error(e))
    if "book" in st.session_state:
        story, prompts, paths, failed = st.session_state.book
        st.header(story.title)
        for scene, prompt, path in zip(story.scenes, prompts, paths):
            st.subheader(scene.title)
            st.image(str(path), width=450)
            st.write(scene.narration)
            with st.expander("Image prompt"):
                st.write(prompt)
        if failed:
            st.warning(f"Images failed for scenes {failed}. Click Create again to retry them.")

with t5:
    mode = st.radio("Tool", ["Invoice Extractor", "Image Describer", "Document Analyzer",
                             "Compare 2 images"], horizontal=True)
    files = st.file_uploader("Image(s)", type=["png", "jpg", "jpeg"], accept_multiple_files=True)
    images = [(f.getvalue(), f.type) for f in files or []]
    for f in files or []:
        st.image(f, width=300)
    if mode == "Invoice Extractor" and images and st.button("Extract"):
        out = []
        for f, (data, mime) in zip(files, images):
            result = run(tools.extract_invoice, provider, data, mime)
            if result:
                inv, problems = result
                row = inv.model_dump(exclude={"line_items"})
                row.update(file=f.name, needs_review="; ".join(problems))
                out.append(row)
                st.json(inv.model_dump())
                if problems:
                    st.warning("Needs human review: " + "; ".join(problems))
            else:
                out.append({"file": f.name, "needs_review": "extraction failed"})
        buf = io.StringIO()
        pd.DataFrame(out).to_csv(buf, index=False)
        st.download_button("Download CSV", buf.getvalue(), "invoices.csv")
    elif mode == "Image Describer" and images:
        level = st.select_slider("Detail", ["one line", "one paragraph", "very detailed"])
        if st.button("Describe"):
            text = run(tools.ask_vision, provider,
                       f"Describe this image in {level}. Then add 'Alt text:' under 125 characters.",
                       images[:1])
            st.write(text or "")
    elif mode == "Document Analyzer" and images and st.button("Analyze"):
        st.write(run(tools.ask_vision, provider,
                     "List the key facts in this document, then 3 questions it can answer "
                     "with their answers.", images[:1]) or "")
    elif mode == "Compare 2 images":
        if len(images) != 2:
            st.info("Upload exactly 2 images.")
        elif st.button("Compare"):
            st.write(run(tools.ask_vision, provider,
                         "Compare these two images: similarities and differences.", images) or "")

if LOG_FILE.exists():
    with st.expander("Call log analysis"):
        log = pd.read_csv(LOG_FILE)
        st.dataframe(log.groupby("provider").agg(
            calls=("success", "size"), success_rate=("success", "mean"),
            avg_latency_s=("latency_s", "mean"), avg_cost_usd=("cost_usd", "mean")))
        st.dataframe(log.tail(20))
