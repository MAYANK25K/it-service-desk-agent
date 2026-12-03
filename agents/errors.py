from agents.config import CHAT_MODEL, EMBED_MODEL


def friendly_error(exc: Exception) -> str:
    """Turn an exception into a short message a user can act on."""
    name = type(exc).__name__
    if isinstance(exc, ConnectionError) or "connect" in name.lower():
        return "I can't reach the language model. Make sure Ollama is running."
    if name == "ResponseError" and getattr(exc, "status_code", None) == 404:
        return (
            "A model is missing from Ollama. Run: "
            f"ollama pull {CHAT_MODEL} and ollama pull {EMBED_MODEL}"
        )
    if "timeout" in name.lower():
        return "The language model took too long to answer. Try again, or check that Ollama is healthy."
    return "Something went wrong while preparing the reply."
