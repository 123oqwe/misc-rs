Write a whole file. Creates the file if it does not exist and replaces it if it does. Missing parent directories are created.

Parameters:
- path: the file to write, relative to the project root or absolute.
- content: the complete new content of the file.

Use edit instead to change part of an existing file: write replaces everything, so any text you leave out of content is lost.
The file is replaced in one step, so other programs never see a half-written file.

Common errors:
- "path is in a read-only root": that directory may only be read. Write inside the project instead.
- "path is outside the allowed roots": only files inside the project can be written.
