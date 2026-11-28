#!/usr/bin/env bash
# ==============================================================================
# Nexus — OpenAPI -> TypeScript Type Generator
# Generates frontend/src/types/api.generated.ts from the live FastAPI OpenAPI
# schema (or a pre-exported schema JSON file).
#
# Usage:
#   ./scripts/generate-api-types.sh                          # uses http://localhost:8000/openapi.json
#   ./scripts/generate-api-types.sh http://localhost:8000/openapi.json
#   ./scripts/generate-api-types.sh ./openapi.json
# ==============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
SOURCE="${1:-${NEXUS_OPENAPI_URL:-http://localhost:8000/openapi.json}}"
OUTPUT="${ROOT_DIR}/frontend/src/types/api.generated.ts"

echo "Generating TypeScript API types from: ${SOURCE}"
npx --yes openapi-typescript "${SOURCE}" -o "${OUTPUT}"
echo "Wrote ${OUTPUT}"
