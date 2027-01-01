import os

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

load_dotenv()


def ask(model_setting, instructions, text, schema):
    """One AI call through OpenRouter that answers in the fixed form given by schema."""
    model = ChatOpenAI(
        model=os.environ[model_setting],
        api_key=os.environ["OPENROUTER_API_KEY"],
        base_url="https://openrouter.ai/api/v1",
        timeout=20,
        max_retries=1,
        max_tokens=3000,
    )
    form = model.with_structured_output(schema, method="function_calling")
    return form.invoke([("system", instructions), ("human", text)])


def ask_small_model(instructions, text, schema):
    return ask("SMALL_MODEL", instructions, text, schema)


def ask_strong_model(instructions, text, schema):
    return ask("STRONG_MODEL", instructions, text, schema)
