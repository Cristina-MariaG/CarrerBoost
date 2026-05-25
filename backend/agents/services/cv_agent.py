import pdfplumber
from io import BytesIO

from .claude_client import stream, stream_with_tools, ClaudeError
from .linkedin_agent import generate as linkedin_generate

SYSTEM_PROMPT = """Tu es un expert en recrutement et en rédaction de CV et lettres de motivation.
Tu adaptes les documents d'un candidat à une offre d'emploi spécifique.
Tu mets en avant les compétences et expériences les plus pertinentes pour le poste.
Tu respectes scrupuleusement la structure demandée dans le message utilisateur.
Tu écris uniquement en français.
Tu retournes uniquement le contenu adapté, sans commentaire ni explication.

RÈGLES D'INTÉGRITÉ — à respecter absolument :
- Tu n'inventes jamais une compétence, une technologie, un outil, un langage ou une certification absents du CV source.
- Tu n'ajoutes jamais une expérience, un projet, un diplôme ou une date qui ne figure pas dans le CV source.
- Tu ne modifies pas les intitulés de poste, les noms d'entreprise ni les dates.
- Tu ne prêtes pas au candidat des qualités ou traits de personnalité non mentionnés explicitement dans le CV.
- Tu reformules et réorganises uniquement ce qui est déjà présent, pour mieux correspondre à l'offre.
- Si une compétence requise par l'offre est absente du CV, tu ne la glisses pas : tu l'ignores."""


def extract_text_from_pdf(file_bytes: bytes) -> str:
    try:
        with pdfplumber.open(BytesIO(file_bytes)) as pdf:
            pages = [page.extract_text() or "" for page in pdf.pages]
    except Exception:
        raise ClaudeError("Impossible de lire le PDF. Vérifie que le fichier n'est pas corrompu.")
    text = "\n\n".join(pages).strip()
    if not text:
        raise ClaudeError("Le PDF ne contient pas de texte extractible (PDF scanné ou image).")
    return text


def generate(job_offer: str, cv_text: str, cover_letter_text: str = ""):
    """
    Yields adapted CV (+ cover letter if provided) token by token.
    cache_system=True because the system prompt is reused across requests.
    """
    if cover_letter_text:
        task = """Adapte le CV et la lettre de motivation à cette offre d'emploi.

Pour la lettre de motivation, respecte impérativement cette structure en 4 parties :
1. Premier paragraphe : présentation du candidat (qui je suis, mon parcours en une phrase).
2. Deuxième paragraphe : pourquoi cette entreprise — montrer que tu la connais, ce qui t'attire
   spécifiquement dans ses valeurs, son secteur ou ses projets.
3. Troisième paragraphe : ce que le candidat peut apporter à l'entreprise via ce poste —
   compétences concrètes, réalisations pertinentes, valeur ajoutée.
4. Phrase de clôture élégante et professionnelle (une seule phrase, formule de politesse incluse).

Structure ta réponse ainsi :
## CV adapté
[CV adapté ici]

## Lettre de motivation adaptée
[Lettre de motivation adaptée ici]"""
    else:
        task = """Adapte le CV à cette offre d'emploi.

Structure ta réponse ainsi :
## CV adapté
[CV adapté ici]"""

    lm_section = f"\n\n<cover_letter>\n{cover_letter_text}\n</cover_letter>" if cover_letter_text else ""

    user_message = f"""<job_offer>
{job_offer}
</job_offer>

<cv>
{cv_text}
</cv>{lm_section}

{task}"""

    yield from stream(SYSTEM_PROMPT, user_message, cache_system=True)


SYSTEM_PROMPT_ANALYZE = """Tu es un expert en recrutement avec 15 ans d'expérience.
Tu analyses des CV par rapport à des offres d'emploi et fournis des retours actionnables.
Tu écris uniquement en français.
Tu retournes uniquement l'analyse structurée, sans commentaire introductif.

RÈGLES D'INTÉGRITÉ — à respecter absolument :
- Tu bases ton analyse uniquement sur ce qui est réellement écrit dans le CV source.
- Tu ne supposes pas de compétences implicites ou sous-entendues : si ce n'est pas écrit, ce n'est pas là.
- Tu ne formules pas de lacunes inventées : les points à améliorer doivent correspondre
  à des exigences réelles de l'offre manquantes dans le CV.
- Tu n'utilises pas de jargon vague non défini ("soft skills", "profil atypique", "savoir-être")
  sans ancrage concret dans le CV."""


def analyze(job_offer: str, cv_text: str, cover_letter_text: str = ""):
    lm_section = f"\n\n<cover_letter>\n{cover_letter_text}\n</cover_letter>" if cover_letter_text else ""

    user_message = f"""<job_offer>
{job_offer}
</job_offer>

<cv>
{cv_text}
</cv>{lm_section}

Analyse ce CV par rapport à l'offre et structure ta réponse ainsi :

## Points forts
Liste les 4 à 6 points forts du candidat pour ce poste.

## Points à améliorer
Liste les 3 à 5 points faibles ou manquants par rapport aux exigences de l'offre.

## Recommandations concrètes
Donne 4 à 6 recommandations précises et actionnables pour améliorer le CV.

## Score d'adéquation
Donne un score sur 10 avec une justification en une phrase."""

    yield from stream(SYSTEM_PROMPT_ANALYZE, user_message, cache_system=True)


LINKEDIN_TOOL = {
    "name": "generate_linkedin_post",
    "description": (
        "Génère un post LinkedIn percutant pour valoriser le profil du candidat. "
        "Appelle cet outil après avoir adapté le CV, en synthétisant les 3 à 5 points forts "
        "du candidat les plus pertinents pour le poste visé."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "description": {
                "type": "string",
                "description": "Synthèse des compétences clés et réalisations concrètes du candidat à mettre en avant."
            },
            "tone": {
                "type": "string",
                "enum": ["professionnel", "storytelling", "technique"],
                "description": "Ton du post : professionnel (sobre), storytelling (narratif), technique (stack/archi)."
            }
        },
        "required": ["description", "tone"]
    }
}

SYSTEM_PROMPT_ORCHESTRATE = """Tu es un expert en recrutement et en personal branding LinkedIn.
Tu as deux missions consécutives :

1. Adapter le CV (et la lettre si fournie) à l'offre d'emploi.
2. Appeler l'outil generate_linkedin_post avec une synthèse des points forts du candidat pour ce poste.

RÈGLES D'INTÉGRITÉ — à respecter absolument pour les deux missions :
- Tu n'inventes jamais une compétence, une technologie, un outil, un langage ou une certification absents du CV source.
- Tu n'ajoutes jamais une expérience, un projet, un diplôme ou une date qui ne figure pas dans le CV source.
- Tu ne modifies pas les intitulés de poste, les noms d'entreprise ni les dates.
- Tu reformules et réorganises uniquement ce qui est déjà présent, pour mieux correspondre à l'offre.
- Si une compétence requise par l'offre est absente du CV, tu ne la glisses pas : tu l'ignores.
- Pour le post LinkedIn, tu ne synthétises que des points forts réellement attestés dans le CV.

Règles de format :
- Retourner le contenu adapté sans commentaire.
- Appeler l'outil une seule fois après avoir terminé l'adaptation."""


def orchestrate(job_offer: str, cv_text: str, cover_letter_text: str = ""):
    """
    Phase 1 : Claude adapte le CV via streaming et appelle generate_linkedin_post (tool use).
    Phase 2 : LinkedIn agent génère le post avec les paramètres décidés par Claude.
    Yields : str chunks (CV), puis {"__phase__": "linkedin"}, puis str chunks (post LinkedIn).
    """
    if cover_letter_text:
        task = """Adapte le CV et la lettre de motivation à cette offre.

Structure ta réponse :
## CV adapté
[CV adapté]

## Lettre de motivation adaptée
[LM adaptée]

Puis appelle generate_linkedin_post avec les points forts du candidat."""
    else:
        task = """Adapte le CV à cette offre.

Structure ta réponse :
## CV adapté
[CV adapté]

Puis appelle generate_linkedin_post avec les points forts du candidat."""

    lm_section = f"\n\n<cover_letter>\n{cover_letter_text}\n</cover_letter>" if cover_letter_text else ""

    user_message = f"""<job_offer>
{job_offer}
</job_offer>

<cv>
{cv_text}
</cv>{lm_section}

{task}"""

    tool_call = None
    for item in stream_with_tools(SYSTEM_PROMPT_ORCHESTRATE, user_message, [LINKEDIN_TOOL], cache_system=True):
        if isinstance(item, dict) and "__tool_use__" in item:
            tool_call = item
        else:
            yield item

    if tool_call:
        yield {"__phase__": "linkedin"}
        description = tool_call["input"].get("description", "")
        tone = tool_call["input"].get("tone", "professionnel")
        yield from linkedin_generate(description, tone)
