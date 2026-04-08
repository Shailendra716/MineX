"""
Gemma + Ollama + LangChain local setup for MineX project.

Usage:
    1. Make sure Ollama is running: `ollama serve`
    2. Pull the model: `ollama pull gemma3:1b`
    3. Run this script: `python llm_setup.py`
"""

from langchain_ollama import OllamaLLM, ChatOllama
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser


def get_llm(model: str = "gemma3:1b", temperature: float = 0.7):
    """Get an Ollama LLM instance."""
    return ChatOllama(model=model, temperature=temperature)


def create_chain(llm=None, system_prompt: str = "You are a helpful assistant."):
    """Create a simple LangChain chain with the Ollama model."""
    if llm is None:
        llm = get_llm()

    prompt = ChatPromptTemplate.from_messages([
        ("system", system_prompt),
        ("human", "{input}"),
    ])

    chain = prompt | llm | StrOutputParser()
    return chain


def main():
    print("Connecting to Ollama (Gemma)...")
    chain = create_chain(
        system_prompt="You are a helpful coding assistant for the MineX project."
    )

    print("Ready! Type 'quit' to exit.\n")
    while True:
        user_input = input("You: ").strip()
        if user_input.lower() in ("quit", "exit"):
            break
        if not user_input:
            continue

        response = chain.invoke({"input": user_input})
        print(f"\nGemma: {response}\n")


if __name__ == "__main__":
    main()
