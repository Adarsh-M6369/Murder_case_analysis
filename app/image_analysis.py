import base64
import json
import os
from litellm import acompletion
from litellm.exceptions import ServiceUnavailableError, RateLimitError, APIError


def parse_causes_from_response(raw: str) -> list[str]:
    """Robustly extract causes list from model response."""
    # strip markdown fences if present
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        parts = cleaned.split("```")
        for part in parts:
            if part.startswith("json"):
                cleaned = part[4:].strip()
                break
            elif "{" in part:
                cleaned = part.strip()
                break

    # try JSON parse first
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            causes = parsed.get("causes", [])
            if causes and len(causes) >= 1:
                return [c.strip() for c in causes[:3]]
    except json.JSONDecodeError:
        pass

    # try finding JSON object anywhere in the string
    try:
        start = raw.index("{")
        end = raw.rindex("}") + 1
        json_str = raw[start:end]
        parsed = json.loads(json_str)
        causes = parsed.get("causes", [])
        if causes:
            return [c.strip() for c in causes[:3]]
    except (ValueError, json.JSONDecodeError):
        pass

    # last resort: line by line
    lines = [
        line.strip("0123456789.-•* \"")
        for line in raw.split("\n")
        if line.strip() and len(line.strip()) > 5
    ]
    return lines[:3]


async def analyze_image_for_causes(image_path: str) -> list[str]:
    with open(image_path, "rb") as f:
        image_b64 = base64.b64encode(f.read()).decode("utf-8")

    fallback_chain = [
        ("gemini/gemini-2.5-flash", os.getenv("GEMINI_API_KEY")),
        ("gemini/gemini-1.5-flash", os.getenv("GEMINI_API_KEY")),
    ]

    messages = [
        {
            "role": "system",
            "content": (
                "You are assisting an academic forensic simulation project. "
                "Analyze the given image carefully and identify exactly 3 hypothetical "
                "possible CAUSES OF DEATH.\n\n"
                "Each cause must be:\n"
                "- Specific and elaborated (2-3 sentences minimum)\n"
                "- Medically or forensically descriptive\n"
                "- Clearly hypothetical and academic\n\n"
                "Example of a good elaborated cause:\n"
                "\"Blunt force trauma to the posterior cranial region, likely caused by "
                "a heavy object striking the back of the skull, resulting in internal "
                "hemorrhaging and fatal brain injury.\"\n\n"
                "Return ONLY this exact JSON format, no markdown, no extra text:\n"
                "{\"causes\": [\"elaborated cause 1\", \"elaborated cause 2\", \"elaborated cause 3\"]}"
            ),
        },
        {
            "role": "user",
            "content": [
                {
                    "type": "text",
                    "text": (
                        "Analyze this image carefully. Return exactly 3 elaborated "
                        "hypothetical causes of death as a JSON object with a "
                        "'causes' array containing exactly 3 strings."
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
                max_tokens=1500,  # increased for elaborated causes
            )

            raw = response.choices[0].message.content.strip()

            print("\n===== Model Response =====")
            print(raw)
            print("==========================\n")

            causes = parse_causes_from_response(raw)

            if causes:
                print(f"Successfully extracted {len(causes)} causes: {causes}")
                return causes

        except (ServiceUnavailableError, RateLimitError) as e:
            print(f"[{model}] Unavailable/rate limited: {e}. Trying next...")
            last_error = e
            continue

        except APIError as e:
            print(f"[{model}] API error: {e}. Trying next...")
            last_error = e
            continue

        except Exception as e:
            print(f"[{model}] Unexpected error: {e}. Trying next...")
            last_error = e
            continue

    print(f"All models failed. Last error: {last_error}")
    return [
        "Blunt force trauma to the head resulting in fatal cranial hemorrhage.",
        "Asphyxiation due to strangulation causing oxygen deprivation to the brain.",
        "Poisoning by toxic substance leading to organ failure.",
    ]