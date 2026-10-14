"""Tiny test: can this computer reach the Anthropic API?

Costs a fraction of a cent. Never prints your key.
"""

import os
import sys

import anthropic
from dotenv import load_dotenv

load_dotenv()

if not os.getenv("ANTHROPIC_API_KEY"):
    print("No ANTHROPIC_API_KEY found. Check your .env file.")
    sys.exit(1)

model = os.getenv("ANTHROPIC_MODEL", "claude-haiku-5-5")
print(f"Using model: {model}")

try:
    client = anthropic.Anthropic()  # reads the key from the environment
    reply = client.messages.create(
        model=model,
        max_tokens=20,
        messages=[{"role": "user", "content": "Reply with the single word: ready"}],
    )
    print("Reply from the model:", reply.content[0].text)
    print("Tokens used:", reply.usage.input_tokens, "in,",
          reply.usage.output_tokens, "out")
except anthropic.APIError as error:
    print(f"API problem ({type(error).__name__}): {error}")
    sys.exit(1)