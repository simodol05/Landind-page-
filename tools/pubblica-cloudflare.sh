#!/usr/bin/env bash
# Carica i file del sito in Workers KV e pubblica il Worker su Cloudflare.
# Richiede CLOUDFLARE_API_TOKEN e CLOUDFLARE_ACCOUNT_ID nell'ambiente.
set -euo pipefail
cd "$(dirname "$0")/.."

: "${CLOUDFLARE_ACCOUNT_ID:?Imposta CLOUDFLARE_ACCOUNT_ID}"
NAMESPACE=$(python3 -c "import re;print(re.search(r'\"id\":\s*\"([0-9a-f]+)\"',open('wrangler.jsonc').read()).group(1))")

# File pubblici: tutto tranne sorgenti, strumenti e configurazioni.
python3 - "$NAMESPACE" > /tmp/kv-bulk.json <<'PY'
import base64, json, os, sys
escludi_cartelle = {".git", ".github", ".wrangler", "node_modules", "foto-originali", "tools", "cloudflare"}
escludi_file = {"README.md", "netlify.toml", "wrangler.jsonc", ".gitignore", ".nojekyll"}
voci = []
for radice, cartelle, files in os.walk("."):
    cartelle[:] = [c for c in cartelle if c not in escludi_cartelle]
    for f in files:
        percorso = os.path.relpath(os.path.join(radice, f), ".")
        if percorso in escludi_file:
            continue
        with open(percorso, "rb") as fh:
            voci.append({"key": percorso, "value": base64.b64encode(fh.read()).decode(), "base64": True})
print(json.dumps(voci))
print(f"{len(voci)} file pronti", file=sys.stderr)
PY

curl -sf -X PUT \
  "https://api.cloudflare.com/client/v4/accounts/$CLOUDFLARE_ACCOUNT_ID/storage/kv/namespaces/$NAMESPACE/bulk" \
  -H "Authorization: Bearer ${CLOUDFLARE_API_TOKEN:-}" \
  -H "Content-Type: application/json" \
  --data-binary @/tmp/kv-bulk.json > /dev/null
echo "File caricati in KV"
rm -f /tmp/kv-bulk.json

npx --yes wrangler deploy
