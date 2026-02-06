#!/bin/bash

MODE="river-based"

SCRIPT="osm_instance_creator.py"


# Range of values
IDX_VALUES=(0 1 2 3 4 5 6 7 8 9)

P_VALUES=(0.1 0.2 0.3)
Z_VALUES=("A")
R_VALUES=(0 1 2 3 4 5 6 7 8 9)

for idx in "${IDX_VALUES[@]}"; do
  for p in "${P_VALUES[@]}"; do
    for z in "${Z_VALUES[@]}"; do
      for r in "${R_VALUES[@]}"; do
        echo "Generating instance with idx=$idx, p=$p, z=$z, r=$r, mode=$MODE"
        python3 "$SCRIPT" --idx "$idx" --p "$p" --z "$z" --r "$r" --mode "$MODE"
      done
    done
  done
done

P_VALUES=(0.1 0.2)
Z_VALUES=("B")
R_VALUES=(0 1 2 3 4 5 6 7 8 9)

for idx in "${IDX_VALUES[@]}"; do
  for p in "${P_VALUES[@]}"; do
    for z in "${Z_VALUES[@]}"; do
      for r in "${R_VALUES[@]}"; do
        echo "Generating instance with idx=$idx, p=$p, z=$z, r=$r, mode=$MODE"
        python3 "$SCRIPT" --idx "$idx" --p "$p" --z "$z" --r "$r" --mode "$MODE"
      done
    done
  done
done

P_VALUES=(0.1)
Z_VALUES=("C")
R_VALUES=(0 1 2 3 4 5 6 7 8 9)

for idx in "${IDX_VALUES[@]}"; do
  for p in "${P_VALUES[@]}"; do
    for z in "${Z_VALUES[@]}"; do
      for r in "${R_VALUES[@]}"; do
        echo "Generating instance with idx=$idx, p=$p, z=$z, r=$r, mode=$MODE"
        python3 "$SCRIPT" --idx "$idx" --p "$p" --z "$z" --r "$r" --mode "$MODE"
      done
    done
  done
done

