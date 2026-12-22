# 09 Phase 1 的四个工具 {#std-tools}

> 范围：`agent-std` 的 `read`、`write`、`edit`、`bash` 四个工具。Phase 1 只有这四个；`grep`、`find`、`ls` 是 Phase 2 的（`14-phase2.md`）。
> 架构依据：`docs/02-architecture.md` 第 4.1 节（R14、RT6）、第 6 节 STD4（D1、D10、D12、G14）、第 9 节（SEC12）。行为照 pi（偏移和行数、图片、保留换行符和 BOM、超时和输出流）。
> 接口原文（`Tool`、`ToolSpec`、`ToolCtx`、`CallInfo`、`ToolOutcome`）在 `04-runtime-contracts.md#interfaces`；`Blobs`、`OutputSink`、`ProgressSink`、`CancelToken` 在 `04-runtime-contracts.md#ctx`。
> 给模型看的文字一律英文，测试逐字比。

## 0 共同规矩 {#tools-common}

### 0.1 文件和任务卡 {#tools-files}

| 文件 | 卡 |
|---|---|
| `tools/read.rs` | P1-S47 |
| `tools/write.rs` | P1-S48 |
| `tools/edit.rs` | P1-S49 |
| `tools/bash.rs` | P1-S50 |
| `prompts/tools/read.md`、`write.md`、`edit.md`、`bash.md`（资产，给模型看的说明） | 冻结 |

四张卡互不依赖，测试都用 testkit 的 `MemEnv`、`MemStore`、`tool_ctx`、`progress_sink`，不碰真的文件系统。

### 0.2 每个工具都守的规矩 {#tools-rules}

1. 只经 `ctx.env`、`ctx.blobs` 碰文件和进程。`tools/` 里不许出现 `std::fs`、`tokio::fs`、`std::process`（D10，CI 的 grep 查）。
2. `spec()`：`name` 是工具名；`description` 是构造时给的字符串原样（提示词表里 `tools/<名字>` 的正文）；`parameters` 是各节写的 JSON Schema；`annotations` 是 `None`。
3. `inspect` 是纯函数：不做 IO，只解析参数（见 {#tools-args}）并报 `CallInfo`。`run` 用同一个解析函数，解析不过时返回 `Error`，内容是同一句原文（闸门已经挡过，这里只为万一）。
4. `run` 第一步看 `ctx.cancel.is_cancelled()`（在解析参数之前）：已取消 → `Error`，内容 `cancelled`。
5. 结果：`Ok{content: [Text{text}], labels: 空}` 或 `Error{content: [Text{text}]}`；read 的图片另加一个 `Image` 块。不自己截断：给模型看的截断由运行时做（`[limits] tool_output_max_lines`、`tool_output_max_bytes`，全文存成内容块）。
6. 文字里的 `<path>` 是参数里的 `path` 原文。`EnvError` 换成给模型看的文字一律用它的 `Display`：`Error` 的内容就是 `e.to_string()`，不加前缀、不另写说法。那六句原文只有一个出处：`traits.rs` 里 `EnvError` 的 `Display`（`04-runtime-contracts.md#env`），闸门用的也是它；本文件不另抄。错误里带的路径：`resolve` 自己报的错带的是调用方给它的那段文字（就是参数里的 `path` 原文）；`resolve` 成功之后，`metadata`、`read`、`write` 报的错带的是给它们的路径，也就是 `resolve` 解析后的路径。工具把 `e.to_string()` 原样交回，不把里面的路径换回参数原文。

### 0.3 参数解析 {#tools-args}

四个工具都按这个顺序查，第一处不过就是 `Err(原文)`：
1. 参数不是 JSON 对象 → `arguments must be a JSON object`。
2. 有不认识的键 → `unknown argument: <键>`（按键的字节序报第一个）。
3. 必填的键没有 → `missing required argument: <键>`（按 Schema 里 `required` 的顺序报第一个）。
4. 按 Schema 里 `properties` 的顺序逐个查有的键：
   - 可选的键值是 `null` 就当没写（跳过，不查类型）；必填的键是 `null` 照旧报错。
   - 要字符串不是字符串（含 `null`）→ `<键> must be a string`。
   - 要整数：JSON 数是整数（`is_i64()` 或 `is_u64()`）才算，不然（小数、字符串、`null`）→ `<键> must be an integer`；超出范围 → `<键> must be between <下限> and <上限>`。

edit 的 `edits` 另有几句，见 {#edit}。

## 1 read {#read}

<!-- include: crates/agent-std/src/tools/read.rs -->
```rust
//! read 工具（STD4、D1、G14）：行为照 pi（偏移、行数、图片）；也读本会话的 `blob:<hash>`。

use async_trait::async_trait;

use agent_runtime::{CallInfo, Json, Tool, ToolCtx, ToolOutcome, ToolSpec};

/// read 工具（STD4）：`inspect` 报 `Shared` / `ReadOnly` 加路径；有最大字节数，不读非普通文件（G14）；只认本会话日志里出现过的 `blob:<hash>`（D1）。
pub struct ReadTool {}

impl ReadTool {
    /// 新建；`description` 是提示词表里这个工具的说明（5.2、G3）；`read_max_bytes` 是 `[limits] read_max_bytes`，比这大的文件直接返回 `Error`（G14、SEC12）。
    pub fn new(description: String, read_max_bytes: u64) -> ReadTool {
        let _ = (description, read_max_bytes);
        todo!()
    }
}

#[async_trait]
impl Tool for ReadTool {
    /// 名字 `read`、说明、参数的 JSON Schema（STD4；spec `09-std-tools.md#read`）。
    fn spec(&self) -> ToolSpec {
        todo!()
    }

    /// 报 `Shared` / `ReadOnly` 加读的路径（STD4）。
    fn inspect(&self, args: &Json) -> Result<CallInfo, String> {
        let _ = args;
        todo!()
    }

    /// 经 `ctx.env` 读文件，或经 `ctx.blobs` 读内容块（RT6、D1）。
    async fn run(&self, ctx: ToolCtx, args: Json) -> ToolOutcome {
        let _ = (ctx, args);
        todo!()
    }
}
```

给模型看的说明（`crates/agent-std/prompts/tools/read.md` 的全文）：

<!-- include: crates/agent-std/prompts/tools/read.md -->
```markdown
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
```

参数的 JSON Schema（`spec().parameters`）：

```json
{"type":"object","properties":{"path":{"type":"string","description":"File to read, relative to the project root, or blob:<hash> for stored full output."},"offset":{"type":"integer","minimum":1,"maximum":4294967295,"description":"Line number to start from, counting from 1."},"limit":{"type":"integer","minimum":1,"maximum":4294967295,"description":"Maximum number of lines to return."}},"required":["path"],"additionalProperties":false}
```

`inspect`：
- 解析（{#tools-args}）：`offset`、`limit` 的范围是 1 到 4294967295。
- `path` 以 `blob:` 开头：`CallInfo{concurrency: Shared, effect: ReadOnly, paths: [], summary: "read <path>"}`（内容块不是文件，不报路径）。
- 否则：`CallInfo{concurrency: Shared, effect: ReadOnly, paths: [PathAccess{path: <path 原文>, access: Read}], summary: "read <path>"}`。

上限：`read_max_bytes`（构造时给，`[limits] read_max_bytes`，默认 10485760 字节）。

`run`：
1. 先照 {#tools-rules} 第 4 条查取消，再照第 3 条解析参数。
2. 取字节：
   - `path` 以 `blob:` 开头：`hash` = 去掉前缀的部分，`ctx.blobs.get(hash, None)`：
     - `Err(BadBlobHash{..})` → `Error` `not a valid blob reference: <path> (expected blob: followed by 64 lowercase hexadecimal digits)`。
     - `Ok(Gone(_))` → `Error` `blob not found in this session: <path>`。
     - 别的 `Err(e)` → `Error` `cannot read <path>: <e 的 Debug 写法>`。
     - `Ok(Bytes(b))` → 字节是 `b`；`b` 比 `read_max_bytes` 长 → 第 3 步的“太大”。
   - 否则：`real = ctx.env.resolve(path, Access::Read)`；`ctx.env.metadata(&real)`；种类不是 `File` → `Error` `not a regular file: <path>`；`len > read_max_bytes` → `Error`，原文：
     `file is too large to read: <path> is <len> bytes and the limit is <read_max_bytes> bytes; use bash to read part of it, for example with head, tail or sed -n`
     再 `ctx.env.read(&real, None)`。三步的 `EnvError` 按 {#tools-rules} 第 6 条换成 `Error`（内容是 `e.to_string()`）。
3. 认图片（只看开头的字节）：

| 开头 | 媒体类型 |
|---|---|
| `89 50 4E 47 0D 0A 1A 0A` | `image/png` |
| `FF D8 FF` | `image/jpeg` |
| `GIF87a` 或 `GIF89a` | `image/gif` |
| `RIFF`，第 8–11 字节是 `WEBP` | `image/webp` |

   是图片：不管 `offset`、`limit`，`ctx.blobs.put(&bytes, 媒体类型)`：
   - `Ok(blob)` → `Ok{content: [Text{"Read image file [<媒体类型>]"}, Image{blob}]}`。
   - `Err(BlobTooLarge{limit})` → `Error` `cannot store the image <path>: it is <len> bytes and one blob may be at most <limit> bytes`。
   - `Err(BlobQuota{limit})` → `Error` `cannot store the image <path>: this session's blob storage is full (limit <limit> bytes)`。
   - 别的 `Err(e)` → `Error` `cannot store the image <path>: <e 的 Debug 写法>`。
4. 文字：按 UTF-8 解，解不了的字节换成 U+FFFD（`String::from_utf8_lossy`）。照 pi：`lines = text.split('\n')`，行数 `n = lines 的个数`（以 `\n` 结尾的文件最后多一个空串，也算一行；空文件是 1 行）。
5. `start = offset - 1`（没给是 0）。`start >= n` → `Error` `Offset <offset> is beyond end of file (<n> lines total)`。
6. `end = min(start + limit, n)`（没给 `limit` 是 `n`）。正文 = `lines[start..end]` 用 `\n` 连起来。
7. 给了 `limit` 且 `end < n` → 正文后面接 `\n\n[<n - end> more lines in file. Use offset=<end + 1> to continue.]`。
8. `Ok{content: [Text{正文}]}`。不加行号，不改 `\r`。

例子（文件 `a.txt` 内容 `l1\nl2\nl3\nl4\nl5`，`n = 5`）：

| 参数 | 结果 |
|---|---|
| `{"path":"a.txt"}` | `Ok` `l1\nl2\nl3\nl4\nl5` |
| `{"path":"a.txt","offset":2,"limit":2}` | `Ok` `l2\nl3\n\n[2 more lines in file. Use offset=4 to continue.]` |
| `{"path":"a.txt","offset":5}` | `Ok` `l5` |
| `{"path":"a.txt","offset":4,"limit":9}` | `Ok` `l4\nl5` |
| `{"path":"a.txt","offset":6}` | `Error` `Offset 6 is beyond end of file (5 lines total)` |
| `{"path":"a.txt","offset":0}` | `inspect` 报 `offset must be between 1 and 4294967295` |

## 2 write {#write}

<!-- include: crates/agent-std/src/tools/write.rs -->
```rust
//! write 工具（STD4）：行为照 pi。

use async_trait::async_trait;

use agent_runtime::{CallInfo, Json, Tool, ToolCtx, ToolOutcome, ToolSpec};

/// write 工具（STD4）：`inspect` 报 `Exclusive` / `LocalWrite` 加路径（Phase 2 改报 `Keyed{key=路径}`，P2-4）。
pub struct WriteTool {}

impl WriteTool {
    /// 新建；`description` 是提示词表里这个工具的说明（5.2、G3）。
    pub fn new(description: String) -> WriteTool {
        let _ = description;
        todo!()
    }
}

#[async_trait]
impl Tool for WriteTool {
    /// 名字 `write`、说明、参数的 JSON Schema（STD4；spec `09-std-tools.md#write`）。
    fn spec(&self) -> ToolSpec {
        todo!()
    }

    /// 报 `Exclusive` / `LocalWrite` 加写的路径（STD4）。
    fn inspect(&self, args: &Json) -> Result<CallInfo, String> {
        let _ = args;
        todo!()
    }

    /// 经 `ctx.env` 原子地写文件（RT6、D12）。
    async fn run(&self, ctx: ToolCtx, args: Json) -> ToolOutcome {
        let _ = (ctx, args);
        todo!()
    }
}
```

给模型看的说明（`crates/agent-std/prompts/tools/write.md` 的全文）：

<!-- include: crates/agent-std/prompts/tools/write.md -->
```markdown
Write a whole file. Creates the file if it does not exist and replaces it if it does. Missing parent directories are created.

Parameters:
- path: the file to write, relative to the project root or absolute.
- content: the complete new content of the file.

Use edit instead to change part of an existing file: write replaces everything, so any text you leave out of content is lost.
The file is replaced in one step, so other programs never see a half-written file.

Common errors:
- "path is in a read-only root": that directory may only be read. Write inside the project instead.
- "path is outside the allowed roots": only files inside the project can be written.
```

参数的 JSON Schema：

```json
{"type":"object","properties":{"path":{"type":"string","description":"File to write, relative to the project root."},"content":{"type":"string","description":"The complete new content of the file."}},"required":["path","content"],"additionalProperties":false}
```

`inspect`：`CallInfo{concurrency: Exclusive, effect: LocalWrite, paths: [PathAccess{path: <path 原文>, access: Write}], summary: "write <path>"}`。Phase 2 把 `concurrency` 改成 `Keyed{key: <path 原文>}`（`14-phase2.md#keyed`），别的不变。

`run`：
1. 先照 {#tools-rules} 第 4 条查取消，再照第 3 条解析参数。
2. `real = ctx.env.resolve(path, Access::Write)`。
3. `ctx.env.metadata(&real)`：`Ok` 且种类不是 `File` → `Error` `not a regular file: <path>`；`Err(NotFound{..})` → 照常往下（新文件）；别的 `Err` → 按 {#tools-rules} 第 6 条。
4. `ctx.env.write(&real, content.as_bytes())`。缺的上级目录由 Env 建（`Env::write` 的约定，每个实现都一样，`04-runtime-contracts.md#env`）；本地 Env 写得是原子的（临时文件加改名，`08-std-store-env.md#env-files`）。
5. `Ok{content: [Text{"Successfully wrote to <path>"}]}`（pi 的原文）。
6. 第 2–4 步的 `EnvError` 按 {#tools-rules} 第 6 条换成 `Error`（内容是 `e.to_string()`）。

例子：

| 情况 | 结果 |
|---|---|
| `{"path":"src/new.rs","content":"fn main() {}\n"}` | `Ok` `Successfully wrote to src/new.rs`，文件内容就是 `content` |
| `{"path":"src/new.rs","content":"x"}`，文件已经有 | 整份覆盖成 `x`；`Ok` `Successfully wrote to src/new.rs` |
| `path` 是目录 | `Error` `not a regular file: <path>` |
| `path` 在只读根里 | `Error` `path is in a read-only root: <path>` |
| `{"path":"a"}` | `inspect` 报 `missing required argument: content` |

## 3 edit {#edit}

<!-- include: crates/agent-std/src/tools/edit.rs -->
```rust
//! edit 工具（STD4）：行为照 pi，保留换行符和 BOM。

use async_trait::async_trait;

use agent_runtime::{CallInfo, Json, Tool, ToolCtx, ToolOutcome, ToolSpec};

/// edit 工具（STD4）：`inspect` 报 `Exclusive` / `LocalWrite` 加路径（Phase 2 改报 `Keyed{key=路径}`，P2-4）。
pub struct EditTool {}

impl EditTool {
    /// 新建；`description` 是提示词表里这个工具的说明（5.2、G3）。
    pub fn new(description: String) -> EditTool {
        let _ = description;
        todo!()
    }
}

#[async_trait]
impl Tool for EditTool {
    /// 名字 `edit`、说明、参数的 JSON Schema（STD4；spec `09-std-tools.md#edit`）。
    fn spec(&self) -> ToolSpec {
        todo!()
    }

    /// 报 `Exclusive` / `LocalWrite` 加改的路径（STD4）。
    fn inspect(&self, args: &Json) -> Result<CallInfo, String> {
        let _ = args;
        todo!()
    }

    /// 经 `ctx.env` 读、改、原子地写回，保留换行符和 BOM（STD4、D12）。
    async fn run(&self, ctx: ToolCtx, args: Json) -> ToolOutcome {
        let _ = (ctx, args);
        todo!()
    }
}
```

给模型看的说明（`crates/agent-std/prompts/tools/edit.md` 的全文）：

<!-- include: crates/agent-std/prompts/tools/edit.md -->
```markdown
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
```

参数的 JSON Schema：

```json
{"type":"object","properties":{"path":{"type":"string","description":"File to edit, relative to the project root."},"edits":{"type":"array","minItems":1,"description":"Replacements, each matched against the file as it was before this call.","items":{"type":"object","properties":{"oldText":{"type":"string","description":"Exact text to replace; it must appear exactly once."},"newText":{"type":"string","description":"Text to put in its place."}},"required":["oldText","newText"],"additionalProperties":false}}},"required":["path","edits"],"additionalProperties":false}
```

解析之前先照 pi 认三种走样的写法（`inspect` 和 `run` 用同一个函数，看到的路径和编辑一样）：
- `edits` 是字符串，内容是 JSON 数组或对象 → 换成解析出来的值；解析不出数组或对象 → 参数原样往下走，由下面的检查报错。
- `edits` 是单个对象 → 换成只有它一项的数组。
- 最外层有 `oldText`、`newText`，都是字符串，`edits` 没有或者是数组 → 挪成 `edits` 的最后一项。

`inspect`：先按 {#tools-args} 查 `path`、`edits` 两个键，再查 `edits`，第一处不过就是 `Err(原文)`：
1. 不是数组 → `edits must be an array`。
2. 空数组 → `edits must contain at least one replacement`。
3. 对每一项（`i` 从 0 数）：不是对象 → `edits[<i>] must be an object`；有不认识的键 → `unknown argument: edits[<i>].<键>`；缺键 → `missing required argument: edits[<i>].oldText`（先查 `oldText` 再查 `newText`）；不是字符串 → `edits[<i>].oldText must be a string`、`edits[<i>].newText must be a string`。
4. 过了：`CallInfo{concurrency: Exclusive, effect: LocalWrite, paths: [PathAccess{path: <path 原文>, access: Write}], summary: "edit <path>"}`。Phase 2 把 `concurrency` 改成 `Keyed{key: <path 原文>}`。

`run`（`k` = `edits` 的个数，下面的报错分 `k = 1` 和 `k > 1` 两种写法，照 pi）：
1. 先照 {#tools-rules} 第 4 条查取消，再照第 3 条解析参数。
2. 每个 `oldText`、`newText` 先换行尾：`\r\n` 换成 `\n`，再把剩下的 `\r` 换成 `\n`。换完 `oldText` 是空的 → `Error`：`k = 1` 时 `oldText must not be empty in <path>.`；`k > 1` 时 `edits[<i>].oldText must not be empty in <path>.`。
3. `real = ctx.env.resolve(path, Access::Write)`；`ctx.env.metadata(&real)`，种类不是 `File` → `Error` `not a regular file: <path>`；长度 `len > read_max_bytes` → `Error` `file is too large to edit: <path> is <len> bytes and the limit is <read_max_bytes> bytes; use bash to change it, for example with sed`（`read_max_bytes` 是构造时给的 `[limits] read_max_bytes`，默认 10485760 字节）；再 `ctx.env.read(&real, None)`。`EnvError` 按 {#tools-rules} 第 6 条（内容是 `e.to_string()`）。
4. 按 UTF-8 严格地解；解不了 → `Error` `cannot edit <path>: the file is not valid UTF-8`。
5. 开头是 U+FEFF（BOM）→ 去掉，记下。
6. 正文换行尾，得到只用来比的 `base`：`\r\n` 换成 `\n`，再把剩下的 `\r` 换成 `\n`。记着每一处换过的位置，`base` 里的位置能换回正文里的位置；写回去的内容从正文拼，不从 `base` 拼。
7. 宽松用的 `loose`（有编辑在 `base` 里出现 0 次时才做）：在 `base` 的基础上去掉每个换行符前面的空白（最后一行没有换行符，不去），ASCII 以外的每个字符按 NFKD 拆开，再把 U+2018 到 U+201B 换成 `'`、U+201C 到 U+201F 换成 `"`、U+2010 到 U+2015 和 U+2212 换成 `-`。同样记着位置。
8. 每个编辑（`i` 从 0 数）先在 `base` 里精确找。出现 0 次时，把 `oldText` 按第 7 步换过再到 `loose` 里找；换过之后只剩空白的算 0 次，开头或结尾落在正文一个字符中间的不算（例如 `..` 对上 U+2026 拆成的三个点的前两个），从下一个字符起接着找，和它重叠的有效的一处要算进次数。按最后找的那一次数：
   - 出现 0 次 → `Error`：`k = 1` 时 `Could not find the exact text in <path>. The old text must match exactly including all whitespace and newlines.`；`k > 1` 时 `Could not find edits[<i>] in <path>. The oldText must match exactly including all whitespace and newlines.`。
   - 出现 `m > 1` 次（不重叠地数，`str::matches(..).count()`）→ `Error`：`k = 1` 时 `Found <m> occurrences of the text in <path>. The text must be unique. Please provide more context to make it unique.`；`k > 1` 时 `Found <m> occurrences of edits[<i>] in <path>. Each oldText must be unique. Please provide more context to make it unique.`。
   - 出现 1 次 → 记下对上的整段，再缩成真正要换的那一段：`oldText` 和 `newText` 开头相同的部分、剩下的里结尾相同的部分都不动，文件里那几段（包括它的弯引号、全角标点、行尾空白、换行符）保持原样。切的地方不能落在一个字符中间，也不能紧跟在 `oldText` 里被忽略的行尾空白后面，落在那里就往相同部分里退。
9. 按整段的起点排序；相邻两个里前一个的终点大于后一个的起点 → `Error` `edits[<前一个的 i>] and edits[<后一个的 i>] overlap in <path>. Merge them into one edit or target disjoint regions.`。
10. 在正文上从后往前替换，得到 `new`。换上去的文字里每个 `\n` 换成那一处所在行的换行符：往后找第一个 `\n`，没有就往前找，它前面紧挨着 `\r` 的是 `\r\n`，否则是 `\n`；整个文件没有 `\n`、有 `\r` 的是 `\r`；都没有的是 `\n`。`new` 和正文相同 → `Error`：`k = 1` 时 `No changes made to <path>. The replacement produced identical content. This might indicate an issue with special characters or the text not existing as expected.`；`k > 1` 时 `No changes made to <path>. The replacements produced identical content.`。
11. 有 BOM 时在最前面加回 U+FEFF。
12. `ctx.env.write(&real, 结果的 UTF-8 字节)`；`EnvError` 按 {#tools-rules} 第 6 条。
13. `Ok{content: [Text{"Successfully replaced <k> block(s) in <path>."}]}`。有编辑是宽松找到的，后面接一个空格和一句 `edits[<i>] matched only after ignoring trailing whitespace and look-alike characters such as quotes, dashes and full-width forms.`；几个都是，用 `, ` 隔开（`edits[0], edits[2]`，按 `i` 从小到大）。

例子（文件 `a.txt`）：

| 文件内容 | `edits` | 结果 |
|---|---|---|
| `one\ntwo\nthree\n` | `[{"oldText":"two","newText":"2"}]` | 文件变成 `one\n2\nthree\n`；`Ok` `Successfully replaced 1 block(s) in a.txt.` |
| `a\r\nb\r\nc\r\n` | `[{"oldText":"a\nb","newText":"x\ny"}]` | 文件变成 `x\r\ny\r\nc\r\n` |
| U+FEFF 加 `hi\n` | `[{"oldText":"hi","newText":"yo"}]` | 文件变成 U+FEFF 加 `yo\n` |
| `x x\n` | `[{"oldText":"x","newText":"y"}]` | `Error` `Found 2 occurrences of the text in a.txt. The text must be unique. Please provide more context to make it unique.` |
| `abcdef` | `[{"oldText":"abc","newText":"1"},{"oldText":"cde","newText":"2"}]` | `Error` `edits[0] and edits[1] overlap in a.txt. Merge them into one edit or target disjoint regions.` |
| `abcdef` | `[{"oldText":"ab","newText":"1"},{"oldText":"ef","newText":"2"}]` | 文件变成 `1cd2`；`Ok` `Successfully replaced 2 block(s) in a.txt.` |
| `abc` | `[{"oldText":"zz","newText":"y"}]` | `Error` `Could not find the exact text in a.txt. The old text must match exactly including all whitespace and newlines.` |
| `abc` | `[{"oldText":"b","newText":"b"}]` | `Error` `No changes made to a.txt. The replacement produced identical content. This might indicate an issue with special characters or the text not existing as expected.` |
| `他说：“你好”，然后走了。\n` | `[{"oldText":"他说:\"你好\",然后走了。","newText":"他说:\"再见\",然后走了。"}]` | 文件变成 `他说：“再见”，然后走了。\n`；`Ok` `Successfully replaced 1 block(s) in a.txt. edits[0] matched only after ignoring trailing whitespace and look-alike characters such as quotes, dashes and full-width forms.` |
| `a\r\nb\nc\r\nd\n` | `[{"oldText":"b","newText":"1\n2"},{"oldText":"c","newText":"3\n4"}]` | 文件变成 `a\r\n1\n2\n3\r\n4\r\nd\n` |
| `a`、U+2026、`b\n` | `[{"oldText":"a..","newText":"x"}]` | `Error` `Could not find the exact text in a.txt. The old text must match exactly including all whitespace and newlines.` |

## 4 bash {#bash}

<!-- include: crates/agent-std/src/tools/bash.rs -->
```rust
//! bash 工具（STD4）：行为照 pi（超时、输出流）。不解析命令内容（N25）。

use async_trait::async_trait;

use agent_runtime::{CallInfo, Json, Tool, ToolCtx, ToolOutcome, ToolSpec};

/// bash 工具（STD4）：`inspect` 报 `Exclusive` / `Exec`，不带路径（G7）。
pub struct BashTool {}

impl BashTool {
    /// 新建；`description` 是提示词表里这个工具的说明（5.2、G3）。
    pub fn new(description: String) -> BashTool {
        let _ = description;
        todo!()
    }
}

#[async_trait]
impl Tool for BashTool {
    /// 名字 `bash`、说明、参数的 JSON Schema（STD4；spec `09-std-tools.md#bash`）。
    fn spec(&self) -> ToolSpec {
        todo!()
    }

    /// 报 `Exclusive` / `Exec`，不带路径（STD4、N25）。
    fn inspect(&self, args: &Json) -> Result<CallInfo, String> {
        let _ = args;
        todo!()
    }

    /// 经 `ctx.env.exec` 跑命令：自己用 `OutputSink::channel` 建出口，边跑边把读到的片段转给 `ctx.progress`（RT6、R1、R16）。
    async fn run(&self, ctx: ToolCtx, args: Json) -> ToolOutcome {
        let _ = (ctx, args);
        todo!()
    }
}
```

给模型看的说明（`crates/agent-std/prompts/tools/bash.md` 的全文）：

<!-- include: crates/agent-std/prompts/tools/bash.md -->
```markdown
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
```

参数的 JSON Schema：

```json
{"type":"object","properties":{"command":{"type":"string","description":"Command line to run in bash."},"timeout":{"type":"integer","minimum":1,"maximum":86400,"description":"Optional time limit in seconds. Default 600."}},"required":["command"],"additionalProperties":false}
```

`inspect`：
- 解析（{#tools-args}）：`timeout` 的范围是 1 到 86400。不解析命令内容。
- `CallInfo{concurrency: Exclusive, effect: Exec, paths: [], summary: "bash: <命令的第一行>"}`；第一行超过 200 个字符只留前 200 个（按字符数）。

`run`：
1. 先照 {#tools-rules} 第 4 条查取消，再照第 3 条解析参数。
2. `let (sink, mut rx) = OutputSink::channel(64)`。
3. `spec = ExecSpec{command: ExecCommand::Shell{command}, cwd: None, pass_env: vec![], timeout_ms: Some(timeout.unwrap_or(600) * 1000), stdin: None}`。`cwd: None` 用 Env 记住的当前目录（D12；`Shell` 不看 `program_dir`，`08-std-store-env.md#env-exec`）。没给 `timeout` 按 600 秒（10 分钟），第 7 步报超时的秒数也是它。这一条和 pi 不同（pi 没给就不限时）：没人看着跑的时候（`openagent -p`、跑道），一条不会自己结束的命令（起了服务、等输入的程序）会让会话一直挂着，步数和花费的上限都管不到它；要更久，模型自己给 `timeout`。
4. 同时做两件事，两件都完才往下（`tokio::join!`）：
   - `ctx.env.exec(spec, sink, ctx.cancel.clone())`（`sink` 按值交出去，`exec` 返回时就丢了）。
   - 从 `rx` 一段段取，取一段就 `ctx.progress.output(&String::from_utf8_lossy(&段))`，取到 `None` 为止。
5. `exec` 返回 `Err(e)` → `Error`，内容是 `e.to_string()`（{#tools-rules} 第 6 条；例如 `Spawn{message}` 是 `could not start a process: <message>`）。
6. `Ok(status)`：先把 `status.output` 拼成文字 `out`：
   - `head`、`tail` 分别 `String::from_utf8_lossy`。
   - `tail` 是空的 → `out = head`。
   - 否则 `omitted = total_bytes - head 的字节数 - tail 的字节数`；`omitted == 0` → `out = head + tail`；`omitted > 0` → `out = head + "\n[output capture limit: <omitted> of <total_bytes> bytes omitted]\n" + tail`。
7. 按顺序判断结果（`加上(s)` = `out` 是空的就是 `s`，否则是 `out + "\n\n" + s`，照 pi）：
   - `status.timed_out` → `Error` `加上("Command timed out after <timeout> seconds")`。
   - `status.cancelled` → `Error` `加上("Command aborted")`。
   - `code == Some(0)` → `Ok`，内容是 `out`；`out` 是空的就是 `(no output)`。
   - `code == Some(c)` → `Error` `加上("Command exited with code <c>")`。
   - `code == None` → `Error` `加上("Command was killed by a signal")`。
8. 输出给模型看时太长由运行时截断；采集的上限由 Env 管（`[limits] capture_head_bytes`、`capture_tail_bytes`，默认各 1048576 字节，`08-std-store-env.md#env-exec`）。

例子（`MemEnv` 照脚本回答）：

| `exec` 的结果 | 工具的结果 |
|---|---|
| `code: Some(0)`，`head: "hi\n"` | `Ok` `hi\n` |
| `code: Some(0)`，输出是空的 | `Ok` `(no output)` |
| `code: Some(2)`，`head: "boom\n"` | `Error` `boom\n\n\nCommand exited with code 2` |
| `code: Some(0)`，`head: "ab"`，`tail: "yz"`，`total_bytes: 10` | `Ok` `ab\n[output capture limit: 6 of 10 bytes omitted]\nyz` |
| `timed_out: true`，`code: None`，`head: "partial"`，参数 `timeout` 是 2 | `Error` `partial\n\nCommand timed out after 2 seconds` |
| `cancelled: true`，`code: None`，输出是空的 | `Error` `Command aborted` |
| `code: None`，没超时也没取消 | `Error` `Command was killed by a signal` |
| `Err(Spawn{message: "x"})` | `Error` `could not start a process: x` |
