import time

from g4f.client import Client
from g4f.Provider import OperaAria, PollinationsAI


def test_provider(name, provider, model):
    print("\n" + "=" * 60)
    print(f"Testing provider: {name}")
    print(f"Model: {model}")

    client = Client(provider=provider)
    start = time.perf_counter()

    try:
        response = client.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "user",
                    "content": "What is 1+1? Answer only the number."
                }
            ],
            timeout=60
        )

        elapsed = time.perf_counter() - start
        answer = response.choices[0].message.content

        print("Status: SUCCESS")
        print(f"Time: {elapsed:.2f} seconds")
        print(f"Answer: {answer}")

    except Exception as error:
        elapsed = time.perf_counter() - start

        print("Status: FAILED")
        print(f"Time: {elapsed:.2f} seconds")
        print(f"Error type: {type(error).__name__}")
        print(f"Error: {error}")


test_provider(
    name="PollinationsAI",
    provider=PollinationsAI,
    model="openai"
)

test_provider(
    name="OperaAria",
    provider=OperaAria,
    model="aria"
)
