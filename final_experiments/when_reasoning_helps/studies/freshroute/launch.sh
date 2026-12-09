#!/bin/bash
source "$HOME/Downloads/llm-juries-research/interp_oct17/env.sh" >/dev/null 2>&1   # re-read .env at every agent launch (new proxy key, Nov 29)
# launch.sh NAME TASKFILE ROLEFILE : one detached pi agent, output in freshroute/out/NAME.jsonl
name=$1; task=$2; role=$3
ROOT="$HOME/Downloads/llm-juries-research/interp_oct17"; cd "$ROOT"
PIEXT=""; L="$HOME/.pi/agent/extensions/shopify-proxy"
if [ ! -e "$L" ]; then for d in /nix/store/*-pi/config/extension; do [ -f "$d/index.ts" ] && { PIEXT="-e $d"; break; }; done; fi
nohup pi $PIEXT --mode json -p --no-session --provider anthropic --model claude-opus-5-5 --thinking high --tools read,bash,write,edit --no-skills --no-prompt-templates \
  --append-system-prompt "$(cat "$role")" "Your agent name is '$name'. Working directory: $ROOT. First read overturn/freshroute/BRIEF45.md fully.
$(cat "$task")" > overturn/freshroute/out/$name.jsonl 2> overturn/freshroute/out/$name.err &
echo $! > overturn/freshroute/out/$name.pid
