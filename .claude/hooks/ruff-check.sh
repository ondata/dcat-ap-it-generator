#!/usr/bin/env bash
# Dopo una modifica a un file Python, segnala a Claude gli errori di ruff (exit 2).
file=$(jq -r '.tool_input.file_path // empty')
[[ $file == *.py && -f $file ]] || exit 0
cd "$(dirname "$file")" || exit 0
uv run --quiet ruff check --output-format concise "$file" >&2 || exit 2
