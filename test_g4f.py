from g4f.client import Client
from g4f.Provider import Yqcloud

client = Client(provider=Yqcloud)

response = client.chat.completions.create(
    model="gpt-4",
    messages=[
        {
            "role": "user",
            "content": "What is 1+1? Answer ONLY the number."
        }
    ]
)

print(response.choices[0].message.content)
