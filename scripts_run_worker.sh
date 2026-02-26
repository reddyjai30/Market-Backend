#!/usr/bin/env zsh
set -euo pipefail

if [[ ! -f .env ]]; then
  cp .env.example .env
  echo "Created .env from .env.example"
fi

pip install -r requirements.lock
pip install -e .[dev]
python -m app.workers.redis_worker
