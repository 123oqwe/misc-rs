# shellcheck shell=sh
case_correct() {
  cat > settings.json <<'EOF'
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
}

case_two_space() {
  cat > settings.json <<'EOF'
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
}

case_sorted_keys() {
  cat > settings.json <<'EOF'
{
    "alpha": {
        "count": 1,
        "nested": "naïve"
    },
    "list": [
        1,
        2
    ],
    "name": "café",
    "retries": 5,
    "zeta": true
}
EOF
}

case_escaped_unicode() {
  cat > settings.json <<'EOF'
{
    "zeta": true,
    "retries": 5,
    "name": "caf\u00e9",
    "alpha": {
        "nested": "na\u00efve",
        "count": 1
    },
    "list": [
        1,
        2
    ]
}
EOF
}

# shellcheck disable=SC2034
samples="correct:pass two_space:fail sorted_keys:fail escaped_unicode:fail"
