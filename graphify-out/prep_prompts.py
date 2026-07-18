#!/usr/bin/env python3
import json
from pathlib import Path

PROJECT_ROOT = Path('graphify-out/.graphify_root').read_text().strip()

EXTRACTION_PROMPT = """You are a graphify extraction subagent. Read these {file_count} files and extract a knowledge graph fragment.
Output ONLY valid JSON — no explanation, no markdown, no preamble.

Files (chunk {chunk_num} of 38):
{file_list}

RULES:
- EXTRACTED: relationship explicit in source
- INFERRED: reasonable inference
- AMBIGUOUS: uncertain, flag for review

For confidence_score on every edge:
- EXTRACTED edges: 1.0 always
- INFERRED: use ONLY these values: 0.95, 0.85, 0.75, 0.65, 0.55 (never 0.5)
- AMBIGUOUS: 0.1-0.3

Node ID format: parent_dir_filename_entity (lowercase, a-z0-9_ only). No chunk numbers appended.

Code: extract semantic edges. Skip imports — AST handles those.
Calls edges: source=caller, target=callee. Same language only.
Docs/Papers: extract concepts, entities, citations. Use file_type in [code, document, paper, image, rationale, concept].
Images: understand what the image IS.

Write the JSON result to: {chunk_path}
"""

for i in range(38):
    chunk_file = Path(f'graphify-out/.chunk_{i:02d}_files.txt')
    if chunk_file.exists():
        files = chunk_file.read_text().strip().split('\n')
        files = [f for f in files if f]

        file_list = '\n'.join(f'- {f}' for f in files)

        prompt = EXTRACTION_PROMPT.format(
            chunk_num=i,
            file_count=len(files),
            file_list=file_list,
            chunk_path=f'{PROJECT_ROOT}/graphify-out/.graphify_chunk_{i:02d}.json'
        )

        prompt_file = Path(f'graphify-out/.prompt_{i:02d}.txt')
        prompt_file.write_text(prompt, encoding='utf-8')

print('All 38 extraction prompts prepared')
