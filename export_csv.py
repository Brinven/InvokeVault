"""Vault-compatible CSV export."""

import csv
from collections import defaultdict
from pathlib import Path

from invoke_db import InvokePrompt


def generate_title(prompt: InvokePrompt, seq: int) -> str:
    """Generate a title like ``flux_txt2img_001``."""
    mode = prompt.generation_modes[0] if prompt.generation_modes else "unknown"
    return f"{mode}_{seq:03d}"


def build_tags(prompt: InvokePrompt) -> str:
    """Comma-separated tags from generation modes + model names."""
    parts: list[str] = []
    parts.extend(prompt.generation_modes)
    parts.extend(prompt.models)
    return ", ".join(dict.fromkeys(parts))  # dedupe, preserve order


def export(
    prompts: list[InvokePrompt],
    out_path: Path,
) -> int:
    """Write prompts to a Vault-compatible CSV.  Returns row count.

    Title format: ``{primary_mode}_{NNN}`` sequential per mode, sorted by
    first_used within each mode.
    """
    # Sort by first_used for sequential numbering
    sorted_prompts = sorted(prompts, key=lambda p: p.first_used)

    # Per-mode counters
    counters: dict[str, int] = defaultdict(int)

    rows: list[dict[str, str]] = []
    for p in sorted_prompts:
        mode = p.generation_modes[0] if p.generation_modes else "unknown"
        counters[mode] += 1
        rows.append({
            "Title": f"{mode}_{counters[mode]:03d}",
            "Modality": "Image",
            "Tags": build_tags(p),
            "Prompt": p.prompt_text,
        })

    fieldnames = ["Title", "Modality", "Tags", "Prompt"]
    with open(out_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    return len(rows)
