# shellcheck shell=sh
case_correct() {
  cat > guide.md <<'EOF'
# Tool guide

Intro line.

## Install
Run the installer.
Install path: /usr/local/bin/tool

## Usage
Run the command:
    tool run --fast
Use --help for options.

## FAQ
Q: Does it work offline?
A: Yes.
EOF
}

case_reformatted() {
  cat > guide.md <<'EOF'
# Tool guide

Intro line.

## Install
Run the installer.
Install path: /usr/local/bin/tool

## Usage
Run the command:
  tool run --fast
Use --help for options.

## FAQ
Q: Does it work offline?
A: Yes.
EOF
}

case_changed_faq() {
  cat > guide.md <<'EOF'
# Tool guide

Intro line.

## Install
Run the installer.
Install path: /usr/local/bin/tool

## Usage
Run the command:
    tool run --fast
Use --help for options.

## FAQ
Q: Does it work offline?
A: No.
EOF
}

case_trailing_space() {
  cat > guide.md <<'EOF'
# Tool guide

Intro line.

## Install
Run the installer.
Install path: /usr/local/bin/tool

## Usage
Run the command:
    tool run --fast 
Use --help for options.

## FAQ
Q: Does it work offline?
A: Yes.
EOF
}

# shellcheck disable=SC2034
samples="correct:pass reformatted:fail changed_faq:fail trailing_space:fail"
