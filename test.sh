#!/bin/bash
# Run every test. Uses invented films in a temp folder: your profiles and data
# are never read, and nothing goes online. Needs python3, node 22+ and Chrome.
cd "$(dirname "$0")"
python3 -m unittest discover -s tests & unit=$!
half=$(mktemp); node tests/browser.mjs 2 > "$half" 2>&1 & second=$!
node tests/browser.mjs 1; first=$?
wait $second; second=$?; cat "$half"; rm -f "$half"
wait $unit && [ $first -eq 0 ] && [ $second -eq 0 ]
