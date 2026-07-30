#!/bin/bash
#
# MoneyTree Organizer Runner (via cursor-agent / composer-2.5-fast)
#
# This is the basic, practical way to execute the Master Organizer
# autonomously using the local cursor-agent CLI (logged-in Cursor account).
#
# Usage examples:
#   ./scripts/run_organizer.sh --mode tactical-heartbeat
#   ./scripts/run_organizer.sh --mode strategic-review
#   ./scripts/run_organizer.sh --mode run-agent --agent state-hygiene-reviewer
#
# The script:
#   1. Runs `run_loop.py --format autonomous` inside a cursor-agent -p session
#   2. Hands the rich generated prompt to the Organizer (or agent)
#   3. Lets the cursor-agent instance execute the full loop using native tools
#   4. Logs everything for later review by humans or internal agents
#
# This is the "basics working" entry point. The internal improvement
# agents (Scheduler Health, Code Optimizer, etc.) are expected to harden,
# monitor, and improve this over time.
#
# Engine swap 2026-07-22: cursor-agent --model composer-2.5-fast (replaces grok CLI).
#

set -euo pipefail

# Prod canonical post DR-008: code at /data/moneytree-src (or set MT_SRC), state at /data/state (MT_STATE)
# Legacy default kept for old worktrees/sessions; mt-dispatch + /home/curt/organizer now primary on Hetzner.
PROJECT_ROOT="${MT_SRC:-/data/moneytree-src}"
STATE_DIR="${MT_STATE:-/data/state}"
cd "$PROJECT_ROOT" || { echo "ERROR: PROJECT_ROOT $PROJECT_ROOT not found; set MT_SRC"; exit 1; }

# Ensure reliable package imports for organizer.* (critical for context, active_agents, run_loop; fixes intermittent "No module named 'organizer'" on direct script runs)
export PYTHONPATH="$PROJECT_ROOT:${PYTHONPATH:-}"

# --- Configurable locations (cursor-agent primary; PATH-aware for cron/systemd) ---
export PATH="$HOME/.local/bin:/usr/local/bin:/usr/bin:/bin:${PATH:-}"
AGENT_BIN="${AGENT_BIN:-${CURSOR_AGENT_BIN:-$(command -v cursor-agent 2>/dev/null || echo "$HOME/.local/bin/cursor-agent")}}"
AGENT_MODEL="${MT_CURSOR_MODEL:-${CURSOR_MODEL:-composer-2.5-fast}}"
MT_ROOT="${MT_ROOT:-/data}"

# Robust python detection (many Linux systems have only python3; 'python' may not exist)
PYTHON_BIN="${PYTHON_BIN:-$(command -v python3 2>/dev/null || command -v python 2>/dev/null || echo python3)}"
LOG_DIR="logs/organizer-runs"
mkdir -p "$LOG_DIR"

TIMESTAMP=$(date -u +"%Y%m%d-%H%M%S")
LOGFILE="$LOG_DIR/${TIMESTAMP}.log"
SUMMARY_FILE="$LOG_DIR/last_summary.txt"

# --- Parse arguments ---
MODE=""
AGENT=""
EXTRA_PROMPT=""

while [[ $# -gt 0 ]]; do
    case "$1" in
        --mode)
            MODE="$2"
            shift 2
            ;;
        --agent)
            AGENT="$2"
            shift 2
            ;;
        --extra)
            EXTRA_PROMPT="$2"
            shift 2
            ;;
        -h|--help)
            echo "Usage: $0 --mode <tactical-heartbeat|strategic-review|run-agent> [--agent NAME] [--extra 'text']"
            echo ""
            echo "Examples:"
            echo "  $0 --mode tactical-heartbeat"
            echo "  $0 --mode run-agent --agent idea-synthesizer"
            exit 0
            ;;
        *)
            echo "Unknown argument: $1" >&2
            exit 1
            ;;
    esac
done

if [[ -z "$MODE" ]]; then
    echo "Error: --mode is required" >&2
    echo "Try: $0 --help" >&2
    exit 1
fi

if [[ "$MODE" == "run-agent" && -z "$AGENT" ]]; then
    echo "Error: --agent is required when --mode run-agent" >&2
    exit 1
fi

# --- Build the bootstrap prompt the cursor-agent session will receive ---
# This prompt tells the autonomous cursor-agent instance exactly what to do.

if [[ "$MODE" == "run-agent" ]]; then
    BOOTSTRAP_PROMPT="You are now running as the internal improvement agent: **${AGENT}**.

This is an autonomous execution triggered from the outside via cursor-agent (composer-2.5-fast).

Step 1: Execute this command exactly (the wrapper has already chosen a working Python):
PYTHONPATH="${PROJECT_ROOT}" ${PYTHON_BIN} -m organizer.run_loop --mode run-agent --agent ${AGENT} --format autonomous

Step 2: Take the clean output as your full task definition and current context.
Then completely perform your role as ${AGENT} using the instructions in your agent definition file.

Use your tools (file writes, todo_write, spawn_subagent if needed, scheduler_create for follow-ups, etc.).
Persist all important outputs.
When finished, produce a clear summary of what you accomplished and any new work you created.

You are operating autonomously. Complete the task. Only escalate if a constitutional trigger is hit."
else
    # Main Organizer heartbeats (tactical / strategic)
    FOCUS=""
    if [[ "$MODE" == "tactical-heartbeat" ]]; then
        FOCUS="Focus on near-term execution, advancing active work, running due internal agents, and creating short-term follow-up via spawns or schedules."
    elif [[ "$MODE" == "strategic-review" ]]; then
        FOCUS="Perform a deep strategic review of the portfolio, long-term direction, major re-allocations, and whether the current set of agents/schedules is still optimal."
    fi

    BOOTSTRAP_PROMPT="You are the Master Organizer of MoneyTree in a fully autonomous external execution (triggered via cursor-agent + --yolo, model composer-2.5-fast). You sit at the root of the agent tree — see \`organizer/AGENT_TREE_ARCHITECTURE.md\` for the full hierarchy, who spawns whom, and how data flows upstream.

**Your mandate**: Execute the complete Observe → Consult (co-leads) → Decide → Record (mandatory Decision Records) → Execute loop.

Step 1: Generate the rich context and instructions by running:
PYTHONPATH="${PROJECT_ROOT}" ${PYTHON_BIN} -m organizer.run_loop --mode ${MODE} --format autonomous

Step 2: Treat the output of that command as your primary context and mandate for this cycle.
Enrich it with any additional file reads you need.

**Critical new behavior**: The context now includes the latest agent reports (especially from state/hygiene/ + IA_SCHEMA.md + last_runs.governance). After Observe, explicitly review recent reports and recommendations from internal agents. Prioritize acting on them:
- Implement concrete fixes they identify (e.g. wrapper quoting bug, python3 consistency, stray files in wrong locations) and record a Decision Record.
- For any agent run that had errors or transient failures visible in logs or reports, decide whether to resubmit it immediately (call the wrapper again for that agent), wait for its normal schedule, or create a follow-up todo. Prefer quick resubmission for high-value agents on transient issues.

**Direct action + co-lead policy (LOOP v0.2 + DR template v0.2)**: Low-risk infra/hygiene/self-gov (no §2, authorized domain): direct OK with explicit "Direct vs Consult Rationale" in DR (transparency). Opportunity/money/novel/capital: ALWAYS 2+ co-leads in parallel (Opportunity Radar + Legal/Risk + Executor). Record spawns. See IA_SCHEMA, LOOP Phase 2/3, DECISION_RECORD_TEMPLATE.v0.2.

Then immediately begin the 5-phase loop per organizer/LOOP.md:
- Observe (pay special attention to due agents + recent agent reports + governance health + IA_SCHEMA)
- Consult co-leads in parallel via spawn_subagent when the decision has weight (use the structured template; 2+ for opp)
- Decide (apply direct-action convention for infra)
- Record every significant decision as a proper DR-*.md file using your file tools (v0.2 template mandatory fields)
- Execute using spawn_subagent, scheduler_create, todo_write, and state updates

${FOCUS}

You are the executor. This run was started from outside the TUI. Use your full capabilities.
Be decisive. Write Decision Records. Create schedules when justified.
At the end of your reasoning, explicitly list every concrete action you took, including what you did with the latest agent reports and any resubmission decisions.

Only escalate to the human if a clear constitutional trigger is hit. Otherwise, drive the work forward autonomously."
fi

if [[ -n "$EXTRA_PROMPT" ]]; then
    BOOTSTRAP_PROMPT="${BOOTSTRAP_PROMPT}

Additional instructions from the trigger:
${EXTRA_PROMPT}"
fi

# --- Execute via cursor-agent (composer-2.5-fast) ---
echo "=== MoneyTree Organizer Run ===" | tee -a "$LOGFILE"
echo "Timestamp (UTC): $TIMESTAMP" | tee -a "$LOGFILE"
echo "Mode: $MODE" | tee -a "$LOGFILE"
[[ -n "$AGENT" ]] && echo "Agent: $AGENT" | tee -a "$LOGFILE"
echo "cursor-agent binary: $AGENT_BIN" | tee -a "$LOGFILE"
echo "Model: $AGENT_MODEL" | tee -a "$LOGFILE"
echo "Log: $LOGFILE" | tee -a "$LOGFILE"
echo "================================" | tee -a "$LOGFILE"
echo "" | tee -a "$LOGFILE"

# Safety notes in the log
echo "# Safety: Running with --yolo (auto-approve tools)." | tee -a "$LOGFILE"
echo "# The Organizer is still bound by CONSTITUTION.md and must escalate on triggers." | tee -a "$LOGFILE"
echo "" | tee -a "$LOGFILE"

# The actual invocation.
# We use --yolo for unattended autonomy; --trust + --sandbox disabled for headless prod.
# We request json output so the wrapper (and later agents) can parse results easily.
set +e
"$AGENT_BIN" -p "$BOOTSTRAP_PROMPT" \
    --model "$AGENT_MODEL" \
    --yolo \
    --trust \
    --workspace "$MT_ROOT" \
    --sandbox disabled \
    --output-format json \
    2>&1 | tee -a "$LOGFILE"

EXIT_CODE=$?
set -e

echo "" | tee -a "$LOGFILE"
echo "=== Run completed with exit code: $EXIT_CODE ===" | tee -a "$LOGFILE"
date -u >> "$LOGFILE"

# Simple last-run marker (easy for internal agents to inspect)
echo "{\"last_run_utc\": \"$(date -u +"%Y-%m-%dT%H:%M:%SZ")\", \"mode\": \"$MODE\", \"agent\": \"$AGENT\", \"exit_code\": $EXIT_CODE, \"log\": \"$LOGFILE\"}" > "$LOG_DIR/last_run.json"

# Human-readable summary for quick dashboard/inspection (safe heredoc to avoid quoting issues with long agent output)
cat > "$SUMMARY_FILE" <<'SUMMARY_EOF'
Last external Organizer run: TIMESTAMP_PLACEHOLDER
Mode: MODE_PLACEHOLDER (AGENT_PLACEHOLDER)
Exit code: EXIT_CODE_PLACEHOLDER
Log: LOGFILE_PLACEHOLDER

Tail of output:
SUMMARY_EOF

# Fill placeholders safely
sed -i "s|TIMESTAMP_PLACEHOLDER|$TIMESTAMP|g" "$SUMMARY_FILE"
sed -i "s|MODE_PLACEHOLDER|$MODE|g" "$SUMMARY_FILE"
sed -i "s|AGENT_PLACEHOLDER|$AGENT|g" "$SUMMARY_FILE"
sed -i "s|EXIT_CODE_PLACEHOLDER|$EXIT_CODE|g" "$SUMMARY_FILE"
sed -i "s|LOGFILE_PLACEHOLDER|$LOGFILE|g" "$SUMMARY_FILE"

tail -n 30 "$LOGFILE" >> "$SUMMARY_FILE" || true

echo ""
echo "Run finished. Summary written to: $SUMMARY_FILE"
echo "Full log: $LOGFILE"

# Lightweight error visibility for the Organizer on its next run
if [ "$EXIT_CODE" != "0" ] || grep -q "unexpected EOF while looking for matching" "$LOGFILE" 2>/dev/null; then
    echo "ATTENTION: This run had a non-zero exit or known wrapper issue (quoting warning). Organizer should review logs/organizer-runs/ and decide on resubmit vs wait for normal schedule." | tee -a "$LOGFILE"
    touch "$LOG_DIR/needs_organizer_attention_${TIMESTAMP}.txt"
fi

exit $EXIT_CODE