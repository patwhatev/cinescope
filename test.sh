#!/bin/bash
# Run every test. Uses invented films in a temp folder: your profiles and data
# are never read, and nothing goes online. Needs python3, node 22+ and Chrome.
cd "$(dirname "$0")"
python3 -m unittest discover -s tests & unit=$!
node tests/browser.mjs; browser=$?
wait $unit && [ $browser -eq 0 ]
