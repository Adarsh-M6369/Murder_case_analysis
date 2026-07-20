import base64
import json
import os
from litellm import acompletion
from litellm.exceptions import ServiceUnavailableError, RateLimitError, APIError


async def analyze_image_for_causes(image_path: str) -> list[str]:
    with open(image_path, "rb") as f:
        image_b64 = base64.b64encode(f.read()).decode("utf-8")

    # fallback chain — Gemini first, Groq vision second
    fallback_chain = [
        ("gemini/gemini-2.5-flash", os.getenv("GEMINI_API_KEY")),
        ("gemini/gemini-1.5-flash", os.getenv("GEMINI_API_KEY")),  # older Gemini as backup
    ]

    messages = [
        {
            "role": "system",
            "content": (
                "You are assisting an academic forensic simulation project. "
                "When given an image, you must analyze it and return exactly 3 hypothetical "
                "possible CAUSES OF DEATH that could be associated with what is depicted. "
                "These are speculative academic examples only — NOT real forensic, medical, "
                "or legal conclusions.\n\n"
                "Each cause must be a short, specific phrase like:\n"
                "- Blunt force trauma to the head\n"
                "- Asphyxiation due to strangulation\n"
                "- Poisoning by toxic substance\n"
                "- Fall from height\n"
                "- Gunshot wound\n\n"
                "Return ONLY valid JSON. No markdown, no code fences, no explanation.\n\n"
                "Format:\n"
                '{"causes": ["cause 1", "cause 2", "cause 3"]}'
            ),
        },
        {
            "role": "user",
            "content": [
                {
                    "type": "text",
                    "text": (
                        "Analyze this image and return exactly 3 hypothetical possible "
                        "causes of death in the specified JSON format."
                    ),
                },
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:image/jpeg;base64,{image_b64}"},
                },
            ],
        },
    ]

    last_error = None

    for model, api_key in fallback_chain:
        try:
            print(f"Trying model: {model}")

            response = await acompletion(
                model=model,
                api_key=api_key,
                messages=messages,
                temperature=0.4,
                max_tokens=300,
            )

            raw = response.choices[0].message.content.strip()

            print("\n===== Model Response =====")
            print(raw)
            print("==========================\n")

            # strip markdown fences if model adds them despite instructions
            if raw.startswith("```"):
                raw = raw.split("```")[1]
                if raw.startswith("json"):
                    raw = raw[4:]
                raw = raw.strip()

            try:
                parsed = json.loads(raw)
                causes = parsed.get("causes", [])
                if causes:
                    return causes[:3]
            except json.JSONDecodeError:
                print(f"JSON parse failed for {model}, falling back to line parsing")
                lines = [
                    line.strip("0123456789.-•* ")
                    for line in raw.split("\n")
                    if line.strip()
                ]
                if lines:
                    return lines[:3]

        except (ServiceUnavailableError, RateLimitError) as e:
            print(f"[{model}] Unavailable or rate limited: {e}. Trying next model...")
            last_error = e
            continue

        except APIError as e:
            print(f"[{model}] API error: {e}. Trying next model...")
            last_error = e
            continue

        except Exception as e:
            print(f"[{model}] Unexpected error: {e}. Trying next model...")
            last_error = e
            continue

    # all models failed — return safe defaults so pipeline doesn't crash
    print(f"All models failed. Last error: {last_error}")
    return [
        "Blunt force trauma",
        "Asphyxiation",
        "Poisoning by toxic substance",
    ]