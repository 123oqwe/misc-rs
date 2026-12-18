Run a command line in bash and return its output (standard output and standard error together, in the order they arrive).

Parameters:
- command: the command line to run. It runs in the current directory. A cd carries over to the next bash call as long as it stays inside the project; otherwise the next call starts in the project root.
- timeout: optional limit in seconds, 1 to 86400. The default is 600 (10 minutes). Give a larger value for a long build or test run.

Notes:
- Standard input is empty: a command that asks for input gets end-of-file. Pass flags such as --yes or --no-pager instead of waiting for a prompt.
- When the command ends, every process it started is stopped, including background ones. Do not start servers that must keep running.
- Only a fixed set of environment variables reaches the command: PATH, HOME, locale, proxy and a few system variables, plus any the user configured.
- Very long output keeps the beginning and the end; the middle is replaced by a note that says how many bytes were left out. When you need all of it, redirect it to a file and read the file in parts.
- A command that exits with a non-zero code, times out or is cancelled is reported as an error, with its output and the reason.

To look at or change files, prefer read, write and edit over cat, echo or sed.
