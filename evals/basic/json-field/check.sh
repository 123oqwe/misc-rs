#!/bin/sh
set -e
python3 -I -B -c 'import json; assert json.load(open("config.json")) == {"name": "demo", "port": 9090}'
