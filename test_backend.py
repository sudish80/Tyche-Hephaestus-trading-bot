"""Test script to run the backend"""
import asyncio

# Set up event loop for ib_insync compatibility
try:
    asyncio.get_event_loop()
except RuntimeError:
    asyncio.set_event_loop(asyncio.new_event_loop())

from dotenv import load_dotenv
load_dotenv()

# Now import the backend
from backend import main
print("✅ Backend import successful!")
print(f"App: {main.app}")
