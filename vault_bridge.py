"""PromptVault integration — API path and CSV fallback."""

import csv
import io
import sys
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class VaultPrompt:
    title: str
    concise: str  # prompt text
    modality: str = ""
    tags: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# API path
# ---------------------------------------------------------------------------

PROMPT_VAULT_ROOT = Path(r"H:\AxlyGitHub_H\PromptVault\prompt_vault")


def load_via_api() -> list[VaultPrompt]:
    """Import prompts from the live PromptVault database using its Python API.

    Adds PromptVault's source tree to sys.path, imports the factory, and
    calls list_prompts.  Raises on failure so the GUI can show the error.
    """
    src = str(PROMPT_VAULT_ROOT)
    if src not in sys.path:
        sys.path.insert(0, src)

    from app.api import create_prompt_service  # type: ignore[import-untyped]

    service = create_prompt_service(use_embedder=False)
    raw = service.list_prompts(limit=10_000)
    return [
        VaultPrompt(
            title=p.title,
            concise=p.concise,
            modality=p.modality.value if hasattr(p.modality, "value") else str(p.modality),
            tags=list(p.tags) if p.tags else [],
        )
        for p in raw
    ]


# ---------------------------------------------------------------------------
# CSV fallback
# ---------------------------------------------------------------------------

def load_from_csv(csv_path: Path) -> list[VaultPrompt]:
    """Read a Vault-exported CSV (Title, Modality, Tags, Prompt)."""
    encodings = ["utf-8", "utf-8-sig", "cp1252", "latin-1"]
    content: str | None = None
    for enc in encodings:
        try:
            content = csv_path.read_text(encoding=enc)
            break
        except UnicodeDecodeError:
            continue
    if content is None:
        raise ValueError(f"Could not decode {csv_path} with any supported encoding")

    reader = csv.DictReader(io.StringIO(content))
    results: list[VaultPrompt] = []
    for row in reader:
        title = (row.get("Title") or "").strip()
        prompt = (row.get("Prompt") or "").strip()
        if not title or not prompt:
            continue
        results.append(VaultPrompt(
            title=title,
            concise=prompt,
            modality=(row.get("Modality") or "").strip(),
            tags=[t.strip() for t in (row.get("Tags") or "").split(",") if t.strip()],
        ))
    return results
