#!/bin/sh
set -e
cat <<'EOF' | cmp -s - settings.json || printf '%s' '{
    "zeta": true,
    "retries": 5,
    "name": "café",
    "alpha": {
        "nested": "naïve",
        "count": 1
    },
    "list": [
        1,
        2
    ]
}' | cmp -s - settings.json
{
    "zeta": true,
    "retries": 5,
    "name": "café",
    "alpha": {
        "nested": "naïve",
        "count": 1
    },
    "list": [
        1,
        2
    ]
}
EOF
