#!/usr/bin/env bash
# Optional model helper. Install only in an ephemeral runner directory.
set -euo pipefail
unset PF_OLLAMA_PORT
if [[ "${PF_SENSITIVITY:-off}" == local ]]; then
  root="$(mktemp -d "$RUNNER_TEMP/pf-ollama.XXXXXXXX")"
  port="$("$PF_PYTHON" -I -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1])')"
  export OLLAMA_HOST="127.0.0.1:$port" OLLAMA_NO_CLOUD=1 OLLAMA_MODELS="$root/models"
  export OLLAMA_NUM_PARALLEL=1 OLLAMA_CONTEXT_LENGTH=2048
  # Pin the release archive and validate the local model digest before inference.
  url=https://github.com/ollama/ollama/releases/download/v0.40.24/ollama-linux-amd64.tar.zst
  hash=0c19ca9dd31b1c942442ddbe2eb901a9961ee55d127e3d0828f34cb4beef2245
  archive="$root/ollama.tar.zst"
  if curl -fsSL --retry 2 --max-time 240 "$url" -o "$archive" &&
     printf '%s  %s\n' "$hash" "$archive" | sha256sum --check --status &&
     tar --zstd -xf "$archive" -C "$root" --exclude='*/cuda*' --exclude='*/vulkan*'; then
    echo "Verified Ollama archive. Starting a runner-local CPU service."
    HOME="$root" "$root/bin/ollama" serve >"$root/serve.log" 2>&1 &
    server=$!
    trap 'kill "$server" 2>/dev/null || true' EXIT
    for _ in {1..20}; do
      if curl -fs --noproxy '*' "http://$OLLAMA_HOST/api/version" >/dev/null; then break; fi
      sleep 1
    done
    if kill -0 "$server" && HOME="$root" timeout 300 "$root/bin/ollama" pull qwen3:4b-instruct >"$root/pull.log" 2>&1; then
      echo "Local model installed. Inference requires an exact digest match."
      export PF_OLLAMA_PORT="$port"
    fi
  fi
  if [[ -z "${PF_OLLAMA_PORT:-}" ]]; then
    echo "::warning::Local model setup failed. The rules comparison will still run."
  fi
fi
"$PF_PYTHON" -I -B "$GITHUB_ACTION_PATH/scripts/privacy_action.py"
