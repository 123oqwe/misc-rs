Read a file in the project. Text files come back as text. PNG, JPEG, GIF and WebP images come back as images.

Parameters:
- path: the file to read, relative to the project root or absolute. To read the stored full output that an earlier result points to with a note starting "[full content: blob:", pass "blob:" followed by the 64-character hash from that note.
- offset: optional line number to start from, counting from 1.
- limit: optional maximum number of lines to return.

Limits:
- Files larger than 10 MiB (the default limit) are refused. Use bash with head, tail or sed -n to read parts of them.
- Directories and other special files cannot be read. Use bash with ls to list a directory.
- Long results are shortened by the system; the full text is kept and the result says how to read it. Use offset and limit to read it in parts.

Common errors:
- "Offset N is beyond end of file (M lines total)": use an offset between 1 and M.
- "path not found": check the path relative to the project root, or list the directory with bash.
- "path is outside the allowed roots": only files inside the project (and read-only roots you were given) can be read.
