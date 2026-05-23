import anthropic
from django.conf import settings


class ClaudeError(Exception):
    pass


_client: anthropic.Anthropic | None = None


def _get_client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        _client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)
    return _client


def stream(system_prompt: str, user_message: str, cache_system: bool = False):
    client = _get_client()

    system = _build_system(system_prompt, cache_system)

    try:
        yielded = False
        with client.messages.stream(
            model="claude-sonnet-4-6",
            max_tokens=2048,
            system=system,
            messages=[{"role": "user", "content": user_message}],
        ) as stream:
            for text in stream.text_stream:
                yielded = True
                yield text

        if not yielded:
            raise ClaudeError("Claude a retourné une réponse vide.")

    except anthropic.AuthenticationError:
        raise ClaudeError("Clé API Anthropic invalide.")
    except anthropic.RateLimitError:
        raise ClaudeError("Limite de taux Anthropic atteinte. Réessaie dans quelques secondes.")
    except anthropic.APITimeoutError:
        raise ClaudeError("Timeout — Claude n'a pas répondu à temps.")
    except anthropic.APIError as e:
        raise ClaudeError(f"Erreur API Anthropic : {e}")


def stream_with_tools(system_prompt: str, user_message: str, tools: list, cache_system: bool = False):
    """
    Yields str text chunks, then a dict {"__tool_use__": name, "input": {...}} if Claude calls a tool.
    """
    client = _get_client()
    system = _build_system(system_prompt, cache_system)

    try:
        with client.messages.stream(
            model="claude-sonnet-4-6",
            max_tokens=4096,
            system=system,
            tools=tools,
            messages=[{"role": "user", "content": user_message}],
        ) as s:
            for text in s.text_stream:
                yield text
            final = s.get_final_message()

        for block in final.content:
            if block.type == "tool_use":
                yield {"__tool_use__": block.name, "input": block.input}
                break

    except anthropic.AuthenticationError:
        raise ClaudeError("Clé API Anthropic invalide.")
    except anthropic.RateLimitError:
        raise ClaudeError("Limite de taux Anthropic atteinte. Réessaie dans quelques secondes.")
    except anthropic.APITimeoutError:
        raise ClaudeError("Timeout — Claude n'a pas répondu à temps.")
    except anthropic.APIError as e:
        raise ClaudeError(f"Erreur API Anthropic : {e}")


def _build_system(system_prompt: str, cache: bool) -> list:
    block = {"type": "text", "text": system_prompt}
    if cache:
        block["cache_control"] = {"type": "ephemeral"}
    return [block]
