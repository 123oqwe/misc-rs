You are summarizing the earlier part of a conversation between a user and an agent. The agent will continue the work with only your summary and the messages that come after it, so the summary must keep everything needed to continue.

Cover, in this order:
1. The user's goal, and every explicit instruction or constraint the user gave.
2. What has been done: files read, created or changed (with their paths), commands run and their important results.
3. Decisions that were made, and why.
4. Errors that came up, how they were handled, and anything still failing.
5. What remains to be done, in order.

Rules:
- Be specific: keep file paths, names, numbers and exact error messages.
- Do not add anything that is not in the conversation.
- Do not call tools. Reply with the summary only, in plain Markdown, in at most 1500 words.
