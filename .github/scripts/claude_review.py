"""
Analyse le diff d'une PR avec Claude et poste une review GitHub :
- Un résumé global en commentaire de review
- Des commentaires inline sur les lignes critiques
"""
import json
import os
import subprocess

import anthropic
import requests

ANTHROPIC_API_KEY = os.environ["ANTHROPIC_API_KEY"]
GITHUB_TOKEN = os.environ["GITHUB_TOKEN"]
PR_NUMBER = os.environ["PR_NUMBER"]
BASE_SHA = os.environ["BASE_SHA"]
HEAD_SHA = os.environ["HEAD_SHA"]
REPO = os.environ["REPO"]

MAX_DIFF_CHARS = 24000

SYSTEM_PROMPT = """Tu es un expert en code review avec une spécialité Python/Django et Vue.js.
Tu analyses des diffs de pull requests et fournis des retours précis et actionnables.
Tu retournes UNIQUEMENT du JSON valide, sans aucun texte avant ou après."""

REVIEW_PROMPT = """Analyse ce diff de pull request et retourne un JSON avec cette structure exacte :

{{
  "summary": "Résumé en 3-5 phrases : ce que fait la PR, les points forts, les risques éventuels.",
  "inline_comments": [
    {{
      "file": "chemin/relatif/du/fichier.py",
      "line": 42,
      "comment": "Description précise du problème et suggestion de correction."
    }}
  ]
}}

Règles :
- Les commentaires inline concernent UNIQUEMENT les lignes ajoutées (commençant par +).
- Le numéro `line` est le numéro de ligne dans le fichier final (côté droit du diff), pas la position dans le diff.
- Signale uniquement : bugs logiques, failles de sécurité, gestion d'erreur manquante, anti-patterns critiques.
- Ignore : style, formatting, préférences cosmétiques, longueur des lignes.
- Maximum 5 commentaires inline, uniquement sur les problèmes les plus importants.
- Si rien de critique, `inline_comments` doit être [].

Diff :
{diff}"""


def get_diff() -> str:
    result = subprocess.run(
        ["git", "diff", f"{BASE_SHA}...{HEAD_SHA}"],
        capture_output=True,
        text=True,
    )
    diff = result.stdout
    if len(diff) > MAX_DIFF_CHARS:
        diff = diff[:MAX_DIFF_CHARS] + "\n\n[diff tronqué — trop volumineux]"
    return diff


def review_with_claude(diff: str) -> dict:
    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=2048,
        system=[{"type": "text", "text": SYSTEM_PROMPT, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": REVIEW_PROMPT.format(diff=diff)}],
    )

    raw = response.content[0].text.strip()

    if raw.startswith("```"):
        lines = raw.split("\n")
        raw = "\n".join(lines[1:-1] if lines[-1] == "```" else lines[1:])

    return json.loads(raw)


def post_review(summary: str, inline_comments: list):
    headers = {
        "Authorization": f"Bearer {GITHUB_TOKEN}",
        "Accept": "application/vnd.github.v3+json",
    }
    url = f"https://api.github.com/repos/{REPO}/pulls/{PR_NUMBER}/reviews"

    comments = [
        {
            "path": c["file"],
            "line": c["line"],
            "side": "RIGHT",
            "body": c["comment"],
        }
        for c in inline_comments
    ]

    payload = {
        "body": f"## Review IA — Claude Sonnet\n\n{summary}",
        "event": "COMMENT",
        "comments": comments,
    }

    resp = requests.post(url, headers=headers, json=payload)

    if resp.status_code == 422 and comments:
        print(f"Commentaires inline rejetés ({resp.json()}), on poste uniquement le résumé.")
        payload["comments"] = []
        resp = requests.post(url, headers=headers, json=payload)

    resp.raise_for_status()
    print(f"Review postée : {len(comments)} commentaire(s) inline + résumé global.")


if __name__ == "__main__":
    diff = get_diff()

    if not diff.strip():
        print("Diff vide, rien à reviewer.")
        raise SystemExit(0)

    result = review_with_claude(diff)
    post_review(result["summary"], result.get("inline_comments", []))
