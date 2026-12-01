
import os
from dotenv import load_dotenv
from groq import Groq

# Load environment variables from the project root .env file
load_dotenv()

# Read the Groq API key
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

# Initialize Groq client
if not GROQ_API_KEY:
    raise ValueError("GROQ_API_KEY not found. Check your .env file.")

client = Groq(api_key=GROQ_API_KEY)


def test_groq_connection():
    """Test the connection to the Groq API."""

    response = client.chat.completions.create(
        model="openai/gpt-oss-120b",
        messages=[
            {
                "role": "user",
                "content": "Hello! Introduce yourself in one sentence."
            }
        ],
        temperature=0.2,
        max_completion_tokens=100
    )

    return response.choices[0].message.content
