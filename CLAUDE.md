# CLAUDE.md — InvokeVault Developer Guide

## What is this project?

InvokeVault is a PySide6 desktop utility that extracts prompts from an InvokeAI SQLite database, cross-checks them against a PromptVault instance, and exports missing prompts as Vault-compatible CSV. Windows-only (matches PromptVault).

## Tech stack

- **Language:** Python 3.11+
- **UI:** PySide6 (Qt 6)
- **DB:** sqlite3 (stdlib), read-only access to InvokeAI's `invokeai.db`
- **Integration:** PromptVault Python API (via sys.path import) with CSV fallback

## Repository layout

```
InvokeVault/
├── CLAUDE.md            # This file
├── README.md            # User docs
├── main.py              # Entry point — launches QApplication + MainWindow
├── invoke_db.py         # Read-only InvokeAI DB reader
│                        #   - load_prompts(path) → (list[InvokePrompt], DBStats)
│                        #   - SQL: json_extract on images.metadata column
│                        #   - Groups by positive_prompt, counts generations
├── vault_bridge.py      # PromptVault integration
│                        #   - load_via_api() — imports PromptVault's create_prompt_service
│                        #   - load_from_csv(path) — reads Vault-exported CSV
│                        #   - Both return list[VaultPrompt]
├── comparison.py        # Prompt normalization (strip/collapse/lowercase) + set ops
│                        #   - compare() → ComparisonResult(in_both, invoke_only, vault_only)
├── export_csv.py        # Vault-compatible CSV writer
│                        #   - Title format: {mode}_{NNN} sequential per generation_mode
│                        #   - Columns: Title, Modality, Tags, Prompt
└── main_window.py       # PySide6 GUI — 3 tabs
                         #   Tab 1: InvokeAI Prompts (browse, filter, detail)
                         #   Tab 2: Cross-Check (missing/both/vault-only toggle)
                         #   Tab 3: Export (all vs missing, preview, save CSV)
```

## Running the app

```bash
cd H:\AxlyGitHub_H\InvokeVault
python main.py
```

## Key architecture decisions

- **Read-only DB access** via `sqlite3.connect("file:path?mode=ro", uri=True)` — never modifies InvokeAI data.
- **PromptVault API bridge** adds `H:\AxlyGitHub_H\PromptVault\prompt_vault` to sys.path and imports `app.api.create_prompt_service(use_embedder=False)`. Vault path is hardcoded in `vault_bridge.py:PROMPT_VAULT_ROOT`.
- **Comparison** normalizes prompts (strip, collapse whitespace, lowercase) before set operations. This handles minor formatting differences between InvokeAI and Vault entries.
- **Threading** — DB loading and Vault API calls run in QThread workers to keep GUI responsive. Workers emit `finished`/`error` signals.
- **Export CSV** matches PromptVault's import format: Title, Modality, Tags, Prompt columns.

## InvokeAI database schema (relevant parts)

The `images` table has a `metadata` TEXT column containing JSON with:
- `positive_prompt` — the generation prompt
- `negative_prompt` — optional negative prompt
- `generation_mode` — e.g., `flux_txt2img`, `sdxl_txt2img`, `cogview4_txt2img`
- `model.name` — model name string
- `seed`, `steps`, `width`, `height`, `guidance` — generation params
- `created_at` — timestamp on the images row

## Data volumes (as of March 2026)

- ~33,700 total images, 7,015 unique prompts, 14 with NULL metadata
- ~4,291 Vault prompts, ~2,261 overlap, ~4,754 invoke-only, ~2,048 vault-only
- Top prompt has 55 generations
- Generation modes: flux_txt2img, cogview4_txt2img, sdxl_txt2img, txt2img, flux_inpaint, z_image_txt2img

## PromptVault CSV format (for import)

```csv
Title,Modality,Tags,Prompt
flux_txt2img_001,Image,"flux_txt2img, FLUX.1 schnell",A detailed painting of...
```

## Git conventions

- Branch names: `feature/<name>`, `fix/<name>`
- Commit messages: conventional commits (`feat:`, `fix:`, `docs:`, etc.)
- Main branch: `main`
