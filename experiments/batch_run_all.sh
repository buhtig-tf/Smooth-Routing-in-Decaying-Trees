#!/bin/bash

./run_all.sh path/all/raw
echo "Sleep 60 seconds"
sleep 60
echo "Continue..."
./run_all.sh star/all/raw
echo "Sleep 60 seconds"
sleep 60
echo "Continue..."
./run_all_relax.sh path/all/raw
echo "Sleep 60 seconds"
sleep 60
echo "Continue..."
./run_all_relax.sh star/all/raw
echo "Continue..."
./run_all.sh osm/river-based/raw
echo "Sleep 60 seconds"
sleep 60
echo "Continue..."
./run_all_relax.sh osm/river-based/raw
echo "Sleep 60 seconds"
sleep 60

