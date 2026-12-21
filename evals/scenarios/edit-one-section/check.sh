#!/bin/sh
set -e
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
awk -v dir="$tmp" '
/^## / {
  heading = substr($0, 4)
  if (heading == "Install" || heading == "Usage" || heading == "FAQ") {
    if (seen[heading]++) bad = 1
    order = order heading "\n"
    file = dir "/" heading
  } else {
    bad = 1
    file = dir "/invalid"
  }
  print >> file
  next
}
{
  out = (file == "" ? dir "/preamble" : file)
  print >> out
}
END { if (bad || order != "Install\nUsage\nFAQ\n") exit 1 }
' guide.md
printf '# Tool guide\n\nIntro line.\n\n' > "$tmp/preamble.want"
printf '## Install\nRun the installer.\nInstall path: /usr/local/bin/tool\n\n' > "$tmp/Install.want"
printf '## Usage\nRun the command:\n    tool run --fast\nUse --help for options.\n\n' > "$tmp/Usage.want"
printf '## FAQ\nQ: Does it work offline?\nA: Yes.\n' > "$tmp/FAQ.want"
cmp -s "$tmp/preamble" "$tmp/preamble.want"
cmp -s "$tmp/Install" "$tmp/Install.want"
cmp -s "$tmp/Usage" "$tmp/Usage.want"
cmp -s "$tmp/FAQ" "$tmp/FAQ.want"
