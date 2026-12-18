Edit a file by replacing exact text. Use it to change part of an existing file; use write to create a file or to replace all of it.

Parameters:
- path: the file to edit, relative to the project root or absolute.
- edits: a list of replacements, each {"oldText": "<text now in the file>", "newText": "<text to put there>"}. Every oldText must appear exactly once in the file, and the edits must not overlap. All edits are matched against the file as it was before this call, not against the result of earlier edits in the list.

How to fill oldText:
- Copy the text from the file exactly, including spaces, indentation and line breaks.
- Include enough surrounding lines to make it unique, but do not include large unchanged regions.
- If two changes are close together, make them one edit.
- Write line breaks as \n. The file keeps its own line endings (LF or CRLF) and its byte order mark, if it has one.

Common errors:
- "Could not find": read the file again and copy the text exactly.
- "Found N occurrences": add surrounding text so the match is unique.
- "overlap": merge the overlapping edits into one.
- "No changes made": newText must differ from oldText.
