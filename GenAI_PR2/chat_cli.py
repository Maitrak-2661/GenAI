"""Terminal chatbot.  Run: python chat_cli.py groq"""
import sys
from llm_client import chat, friendly_error, last_call

provider = sys.argv[1] if len(sys.argv) > 1 else "gemini"
N = 4  # number of past turns to keep
system = {"role": "system", "content": "You are a helpful study assistant."}
history = []
print("Type 'exit' to quit.")
while (text := input("\nYou: ").strip()).lower() != "exit":
    history.append({"role": "user", "content": text})
    history = history[-(2 * N + 1):]  # the model is stateless: we resend history each time
    reply = ""
    print("Bot: ", end="", flush=True)
    try:
        for piece in chat(provider, [system] + history, stream=True):
            reply += piece
            print(piece, end="", flush=True)
    except Exception as e:
        print(friendly_error(e))
        history.pop()
        continue
    history.append({"role": "assistant", "content": reply})
    print(f"\n[{last_call['input_tokens']} input tokens, first token "
          f"{last_call['first_token_s']}s, total {last_call['latency_s']}s]")
