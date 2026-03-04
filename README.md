# InvokeVault

A PySide6 desktop tool for extracting, deduplicating, and cross-checking AI image generation prompts between [InvokeAI](https://github.com/invoke-ai/InvokeAI) and [PromptVault](https://github.com/AxlyGitHub/PromptVault).

## What it does

- **Extract** unique prompts from your InvokeAI SQLite database with generation counts, models, and dates
- **Cross-check** against your PromptVault to find what's missing in either direction
- **Export** missing prompts as a Vault-compatible CSV for easy import

## Requirements

- Python 3.11+
- PySide6 (shared with PromptVault)
- An InvokeAI `invokeai.db` database file
- PromptVault (optional, for API cross-checking — CSV fallback available)

## Usage

```bash
cd H:\AxlyGitHub_H\InvokeVault
python main.py
```

### Tab 1: InvokeAI Prompts

Browse all unique prompts extracted from your InvokeAI database. Filter by text search or generation mode. Sorted by generation count (most-used first).

### Tab 2: Cross-Check

Load your Vault prompts via API or CSV, then see:
- **Missing from Vault** — prompts you've used in InvokeAI but haven't saved to your Vault
- **Already in Vault** — prompts that exist in both places
- **Vault-Only** — curated prompts in your Vault that you haven't used in InvokeAI

### Tab 3: Export

Export all prompts or just the missing ones as a Vault-compatible CSV (Title, Modality, Tags, Prompt) for direct import into PromptVault.

## File Structure

```
InvokeVault/
├── main.py              # Entry point
├── invoke_db.py         # InvokeAI DB reader (read-only)
├── vault_bridge.py      # PromptVault API + CSV fallback
├── comparison.py        # Prompt normalization & set comparison
├── export_csv.py        # Vault-compatible CSV writer
└── main_window.py       # PySide6 GUI (3-tab interface)
```

## Notes

- The InvokeAI database is opened **read-only** — no risk of corruption
- Prompt comparison uses normalized text (lowercase, collapsed whitespace) for fuzzy matching
- Export titles follow the pattern `{generation_mode}_{NNN}` (e.g., `flux_txt2img_001`)
