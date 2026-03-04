"""Prompt normalization and set comparison."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from invoke_db import InvokePrompt
from vault_bridge import VaultPrompt


def normalize(text: str) -> str:
    """Strip, collapse whitespace, lowercase."""
    return re.sub(r"\s+", " ", text.strip()).lower()


@dataclass
class ComparisonResult:
    in_both: list[InvokePrompt] = field(default_factory=list)
    invoke_only: list[InvokePrompt] = field(default_factory=list)
    vault_only: list[VaultPrompt] = field(default_factory=list)


def compare(
    invoke_prompts: list[InvokePrompt],
    vault_prompts: list[VaultPrompt],
) -> ComparisonResult:
    """Compare InvokeAI prompts against Vault prompts using normalized text."""
    vault_set: set[str] = {normalize(v.concise) for v in vault_prompts}
    invoke_set: set[str] = set()

    in_both: list[InvokePrompt] = []
    invoke_only: list[InvokePrompt] = []

    for ip in invoke_prompts:
        n = normalize(ip.prompt_text)
        invoke_set.add(n)
        if n in vault_set:
            in_both.append(ip)
        else:
            invoke_only.append(ip)

    vault_only: list[VaultPrompt] = [
        v for v in vault_prompts if normalize(v.concise) not in invoke_set
    ]

    return ComparisonResult(
        in_both=in_both,
        invoke_only=invoke_only,
        vault_only=vault_only,
    )
