# shellcheck shell=sh
case_correct() {
  printf '{"name": "demo", "port": 9090}\n' > config.json
}

case_port_as_string() {
  printf '{"name": "demo", "port": "9090"}\n' > config.json
}

case_dropped_name() {
  printf '{"port": 9090}\n' > config.json
}

# shellcheck disable=SC2034
samples="correct:pass port_as_string:fail dropped_name:fail"
