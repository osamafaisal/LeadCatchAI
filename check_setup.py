import sys

print(f"Python version: {sys.version.split()[0]}")
print(f"Inside virtual environment: {sys.prefix != sys.base_prefix}")

for name in ("pydantic", "dotenv", "pytest"):
    try:
        __import__(name)
        print(f"OK: {name}")
    except ImportError:
        print(f"MISSING: {name}")