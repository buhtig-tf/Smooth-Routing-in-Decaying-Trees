#!/bin/bash

CAT=$1

if [ -z "$CAT" ]; then
    echo "Usage: $0 <star|path>"
    exit 1
fi

# Choose your mode (all / undir / both)
MODE="all"
SCRIPT="instance_creator.py"

# Range of values
C_VALUES=(0.1 0.4 0.8 1)
D_VALUES=(0.2 0.47 0.73 1)
L_VALUES=(0.33 0.44 0.55 0.66)
INDEX_VALUES=(0 1 2 3 4 5 6 7 8 9)

if [ "$CAT" == "star" ]; then

    N_VALUES=(8 12 16)
    P_VALUES=(0.5 1 1.5 2.0)

    for n in "${N_VALUES[@]}"; do
      for p in "${P_VALUES[@]}"; do
        for c in "${C_VALUES[@]}"; do
          for d in "${D_VALUES[@]}"; do
            for index in "${INDEX_VALUES[@]}"; do
              echo "⭐ Generating STAR instance with n=$n, p=$p, c=$c, d=$d, mode=$MODE, index=$index"
              python3 "$SCRIPT" "star" --n "$n" --p "$p" --c "$c" --d "$d" --mode "$MODE" --index "$index"
            done
          done
        done
      done
    done

elif [ "$CAT" == "path" ]; then

    N_VALUES=(8 12 16)
    P_VALUES=(0.5 0.67 0.83 1.0)

    for n in "${N_VALUES[@]}"; do
      for p in "${P_VALUES[@]}"; do
        for c in "${C_VALUES[@]}"; do
          for d in "${D_VALUES[@]}"; do
            for l in "${L_VALUES[@]}"; do
                for index in "${INDEX_VALUES[@]}"; do
                echo "⭐ Generating PATH instance with n=$n, p=$p, c=$c, d=$d, l=$l, mode=$MODE, index=$index"
                python3 "$SCRIPT" "path" --n "$n" --p "$p" --c "$c" --d "$d" --l "$l" --mode "$MODE" --index "$index"
                done
            done
          done
        done
      done
    done

else
    echo "❌ Unknown CAT=$CAT. Must be 'star' or 'path'."
    exit 1
fi
