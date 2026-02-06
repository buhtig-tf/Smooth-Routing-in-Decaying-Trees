#!/bin/bash

# ========================
# Arguments
# ========================
CAT=$1     # e.g. path/all/raw
FORCE=false

# Check for --force flag
shift
for arg in "$@"; do
    if [ "$arg" == "--force" ]; then
        FORCE=true
    fi
done

if [ -z "$CAT" ]; then
    echo "Usage: $0 <category> [--force]"
    exit 1
fi

# ========================
# Variables
# ========================

MODE="overlap"
GOAL="dl"

INSTANCE_DIR="instances/${CAT}"
RESULT_DIR="results/${CAT}"

SCRIPT="solve_instance.py"

N_RUNS=5

# mkdir -p "$RESULT_DIR"

# ========================
# Solve all instances sequentially
# ========================
count=0
scount=0
for json in $(find "$INSTANCE_DIR" -name "I_*.json" | sort); do
    instance_name=$(basename "$json")
    base_name="${instance_name%.json}"   # remove .json
    result_file="${RESULT_DIR}/${instance_name}"

    # Check for new-format results
    new_bigM="${RESULT_DIR}/${base_name}_ilp-bigM.json"
    new_indic="${RESULT_DIR}/${base_name}_ilp-indic.json"

    # Skip if force is false AND (result exists OR new-format exists)
    if [ "$FORCE" = false ] && { [ -f "$result_file" ] || [ -f "$new_bigM" ] || [ -f "$new_indic" ]; }; then
        echo "⏩ Skipping already processed: $instance_name"
        ((scount++))
        if (( scount % 25 == 0 )); then
            clear   # Clear the console
        fi
        continue
    fi

    # Add timestamp to the message
    echo "$(date '+%Y-%m-%d %H:%M:%S') 🚀 Solving $instance_name"
    python3 "$SCRIPT" "$json" \
        --goal "$GOAL" \
        --n_runs "$N_RUNS" \
        --mode "$MODE"

    # Increment the counter after an actual run
    ((count++))

    # Sleep after every 25 runs
    if (( count % 25 == 0 )); then
        echo "⏸ 25 runs completed, sleeping for 5 seconds..."
        sleep 5
        clear   # Clear the console after sleeping
    fi
done
