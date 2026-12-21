# shellcheck shell=sh
case_correct() {
  printf 'name = "demo"\ntags = ["x"]\n\n[server]\nhost = "localhost"\nport = 9090\n\n[server.tls]\nenabled = false\nca = "override-ca"\n\n[logging]\nlevel = "debug"\n\n[[workers]]\nname = "w2"\nthreads = 2\n' > merged.toml
}

case_copy_override() {
  cp override.toml merged.toml
}

case_concat_arrays() {
  printf 'name = "demo"\ntags = ["a", "b", "x"]\n\n[server]\nhost = "localhost"\nport = 9090\n\n[server.tls]\nenabled = false\nca = "override-ca"\n\n[logging]\nlevel = "debug"\n\n[[workers]]\nname = "w2"\nthreads = 2\n' > merged.toml
}

case_replace_table() {
  printf 'name = "demo"\ntags = ["x"]\n\n[server]\nport = 9090\n\n[server.tls]\nca = "override-ca"\n\n[logging]\nlevel = "debug"\n\n[[workers]]\nname = "w2"\nthreads = 2\n' > merged.toml
}

# shellcheck disable=SC2034
samples="correct:pass copy_override:fail concat_arrays:fail replace_table:fail"
