//! 假 Env（R19）：文件在内存里，`exec` 照预先排好的脚本回答，路径只做字面上的处理；符号链接用 `alias` 模拟。

use std::collections::{BTreeMap, VecDeque};
use std::ops::Range;
use std::path::{Component, Path, PathBuf};
use std::sync::Mutex;

use async_trait::async_trait;

use agent_kernel::Access;

use crate::handles::{lock_unpoisoned, CancelToken, OutputSink};
use crate::testkit::mem_store::byte_range;
use crate::traits::{
    DirEntry, Env, EnvError, ExecSpec, ExecStatus, FileKind, FileMeta, OutputStream,
};

/// 假 Env（R19）：根目录和只读根只是名字，文件都在内存里。`Send + Sync`，放进 `Arc<dyn Env>` 交给运行时或上下文，
/// 测试自己也拿着同一个 `Arc` 放文件、排 `exec` 的脚本、看收到的 `exec` 参数。
///
/// 路径（R14、G5）：
/// - 规范写法：去掉 `.`，`..` 退一级（在 `/` 上退不动就停在 `/`），只看字面，不碰真的文件系统。根目录和只读根在造的时候
///   也这样规范一遍。
/// - 别名（`alias`）：规范以后，落在某个别名下面（含别名本身）的路径，把这段前缀换成别名指向的真实路径，再做下面的事。
/// - `resolve(path, access)`：相对路径接在根目录后面，绝对路径原样，再规范、换别名。落在某个只读根下面（含只读根本身）：
///   `access = Read` 返回它，`Write` 是 `ReadOnly{path}`；否则落在根目录下面（含根目录本身）返回它；都不是是
///   `OutsideRoot{path}`。只读根放在根目录里面时，只读根优先。“下面”按路径的段比，`/work2` 不在 `/work` 下面。
///   错误里的 `path` 是传进来的原样。
/// - `read`、`write`、`metadata`、`read_dir`：照 `Env` 的约定，`path` 应当是 `resolve` 过的；这里不再查根目录，
///   只把它接在根目录后面（绝对路径不变）再规范、换别名，然后查内存里的文件。
///
/// 文件和目录：
/// - 文件就是 `insert_file`、`write` 放进去的那些路径。
/// - 目录是隐含的：根目录、只读根，以及它们和任何文件的上级，都算存在的目录。写文件不要求上级目录事先存在。
/// - 一个路径不会既是文件又是目录：往目录上写文件、往文件下面写文件都是 `Io` 错误。
#[non_exhaustive]
pub struct MemEnv {
    /// 根目录，规范过。
    root: PathBuf,
    /// 只读根，规范过。
    ro_roots: Vec<PathBuf>,
    /// 文件、别名、排好的 `exec` 脚本、收到的 `exec` 参数。
    state: Mutex<MemEnvState>,
}

/// `MemEnv::exec` 的脚本里的一条（R19）：按顺序一次调用用掉一条。用 `MemEnv::push_script` 排进去。
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ExecScript {
    /// 把 `segments` 按顺序交给 `out`，再返回 `status`。不看取消。
    Finish {
        /// 交给 `out` 的输出段，按顺序，每段标明是标准输出还是标准错误；空的段也照交。
        segments: Vec<(OutputStream, Vec<u8>)>,
        /// 返回的状态。
        status: ExecStatus,
    },
    /// 先把 `segments` 按顺序交完，再一直等到取消，然后返回 `status`（真 Env 被取消时整组杀掉，所以一般把 `status.cancelled`
    /// 设成 true）。调用时已经取消了，交完就立刻返回。`CancelSource` 被丢掉而没取消过，就永远不回。
    UntilCancelled {
        /// 交给 `out` 的输出段，按顺序；空的段也照交。
        segments: Vec<(OutputStream, Vec<u8>)>,
        /// 取消以后返回的状态。
        status: ExecStatus,
    },
    /// 立刻返回这个错误（例如 `Spawn`：程序起不来），什么都不交。
    Fail {
        /// 错误。
        error: EnvError,
    },
}

/// `MemEnv` 里会变的东西。
struct MemEnvState {
    /// 文件：规范过的路径 → 内容。
    files: BTreeMap<PathBuf, Vec<u8>>,
    /// 别名：规范过的路径 → 规范过的真实路径。
    aliases: Vec<(PathBuf, PathBuf)>,
    /// 排好的 `exec` 脚本，按顺序一次用掉一条。
    execs: VecDeque<ExecScript>,
    /// 收到的 `exec` 参数，按顺序。
    specs: Vec<ExecSpec>,
}

impl MemEnv {
    /// 用一个根目录造一个空的假 Env，没有只读根（R19）。
    pub fn new(root: PathBuf) -> MemEnv {
        MemEnv::with_ro_roots(root, Vec::new())
    }

    /// 用一个根目录和几个只读根造一个空的假 Env（R19、G5）：测“只读根只许读”用。
    pub fn with_ro_roots(root: PathBuf, ro_roots: Vec<PathBuf>) -> MemEnv {
        MemEnv {
            root: normalize(&root),
            ro_roots: ro_roots.into_iter().map(|r| normalize(&r)).collect(),
            state: Mutex::new(MemEnvState {
                files: BTreeMap::new(),
                aliases: Vec::new(),
                execs: VecDeque::new(),
                specs: Vec::new(),
            }),
        }
    }

    /// 放一个文件（R19）：相对路径接在根目录后面，绝对路径原样（可以放进只读根），再规范；已有的整份覆盖。
    /// 和 `write` 一样不许和目录冲突，冲突了算测试写错：panic，消息以 `MemEnv: cannot insert file` 开头。
    pub fn insert_file(&self, path: &str, bytes: Vec<u8>) {
        let mut state = lock_unpoisoned(&self.state);
        let key = self.key(&state, Path::new(path));
        let slot = self.check_file_slot(&state.files, &key, Path::new(path));
        if let Err(error) = slot {
            drop(state);
            panic!("MemEnv: cannot insert file {path}: {error:?}");
        }
        state.files.insert(key, bytes);
    }

    /// 排一条 `exec` 脚本（R19）：和下面两个方法排在同一个队列里，按顺序一次调用用掉一条。
    pub fn push_script(&self, entry: ExecScript) {
        lock_unpoisoned(&self.state).execs.push_back(entry);
    }

    /// 排一个 `exec` 的结果（R19）：等于 `push_script(Finish{segments, status})`，`segments` 是 `status.output` 的 `head`、`tail`
    /// 两段，都标成 `Stdout`，空的不要。
    pub fn push_exec(&self, status: ExecStatus) {
        let segments = [&status.output.head, &status.output.tail]
            .into_iter()
            .filter(|chunk| !chunk.is_empty())
            .map(|chunk| (OutputStream::Stdout, chunk.clone()))
            .collect();
        self.push_script(ExecScript::Finish { segments, status });
    }

    /// 排一个 `exec` 的错误（例如 `Spawn`：程序起不来）（R19）：等于 `push_script(Fail{error})`。
    pub fn push_exec_error(&self, error: EnvError) {
        self.push_script(ExecScript::Fail { error });
    }

    /// 脚本里还没用掉的条数（R19）。运行时把调用放在自己的任务里跑，还会接住 panic（R10），所以脚本写短了不一定让测试
    /// 失败：测试结束时要断言调用次数（`take_execs().len()`）或 `remaining() == 0`。
    pub fn remaining(&self) -> usize {
        lock_unpoisoned(&self.state).execs.len()
    }

    /// 加一个别名，模拟符号链接（R14、G5）：`path` 指向 `real`。两个都是相对路径接在根目录后面、绝对路径原样，再按字面规范。
    /// 之后每个路径（`resolve`、`read`、`write`、`metadata`、`read_dir`、`insert_file`）规范以后，落在 `path` 下面（含 `path`
    /// 本身）的，把这段前缀换成 `real`，再做别的检查：所以 `resolve` 返回的是换过的真实路径，越界、只读也按真实路径查。
    /// 几个别名都对得上时用段数最多的那个；只换一次，不追链。同一个 `path` 再加一次就换掉原来的。别名本身不算文件也不算
    /// 目录，`read_dir` 不列它。
    pub fn alias(&self, path: &str, real: &str) {
        let from = normalize(&self.root.join(path));
        let to = normalize(&self.root.join(real));
        let mut state = lock_unpoisoned(&self.state);
        state.aliases.retain(|(existing, _)| *existing != from);
        state.aliases.push((from, to));
    }

    /// 把到现在为止收到的 `exec` 参数按顺序全部取走（R19），含脚本用完那一次；取走以后再调只返回之后收到的。
    /// 参数原样：`command` 是 `Program` 还是 `Shell`、里面写的什么，都和传进来的一样，测试可以查工具起的是什么。
    /// 参数里的 `stdin` 接收端也在里面，测试可以读出工具往标准输入写了什么。
    pub fn take_execs(&self) -> Vec<ExecSpec> {
        std::mem::take(&mut lock_unpoisoned(&self.state).specs)
    }

    /// 内存里的键：接在根目录后面（绝对路径不变），再规范，再换别名（段数最多的那个，只换一次）。
    fn key(&self, state: &MemEnvState, path: &Path) -> PathBuf {
        let full = normalize(&self.root.join(path));
        let alias = state
            .aliases
            .iter()
            .filter(|(from, _)| full.starts_with(from))
            .max_by_key(|(from, _)| from.components().count());
        match alias {
            Some((from, to)) => match full.strip_prefix(from) {
                Ok(rest) => normalize(&to.join(rest)),
                Err(_) => full,
            },
            None => full,
        }
    }

    /// `key` 是不是一个（隐含的）目录：根目录、只读根，或者它们和任何文件的上级。
    fn is_dir(&self, files: &BTreeMap<PathBuf, Vec<u8>>, key: &Path) -> bool {
        std::iter::once(&self.root)
            .chain(self.ro_roots.iter())
            .any(|anchor| anchor.starts_with(key))
            || files
                .keys()
                .any(|file| file.as_path() != key && file.starts_with(key))
    }

    /// `key` 上能不能放文件：它是目录，或者它的某一级上级是文件，都不行（`Io`）。`shown` 是错误消息里显示的路径。
    fn check_file_slot(
        &self,
        files: &BTreeMap<PathBuf, Vec<u8>>,
        key: &Path,
        shown: &Path,
    ) -> Result<(), EnvError> {
        if self.is_dir(files, key) {
            return Err(EnvError::Io {
                message: format!("is a directory: {}", shown.display()),
            });
        }
        if let Some(parent) = key.ancestors().skip(1).find(|p| files.contains_key(*p)) {
            return Err(EnvError::Io {
                message: format!("not a directory: {}", parent.display()),
            });
        }
        Ok(())
    }
}

/// 把脚本里的输出段按顺序交给 `out`（攒满了就等）。
async fn send_segments(out: &OutputSink, segments: Vec<(OutputStream, Vec<u8>)>) {
    for (stream, chunk) in segments {
        out.output(stream, chunk).await;
    }
}

/// 只看字面的规范写法：去掉 `.`，`..` 退一级（退到 `/` 为止）。
fn normalize(path: &Path) -> PathBuf {
    let mut out = PathBuf::new();
    for component in path.components() {
        match component {
            Component::Prefix(_) | Component::RootDir => out.push(component.as_os_str()),
            Component::CurDir => {}
            Component::ParentDir => {
                out.pop();
            }
            Component::Normal(part) => out.push(part),
        }
    }
    out
}

#[async_trait]
impl Env for MemEnv {
    /// 根目录（4.1），规范过的。
    fn root(&self) -> &Path {
        &self.root
    }

    /// 只做字面上的拼接、换别名和越界检查（R14、G5），规则见类型的说明。
    fn resolve(&self, path: &str, access: Access) -> Result<PathBuf, EnvError> {
        let full = self.key(&lock_unpoisoned(&self.state), Path::new(path));
        if self.ro_roots.iter().any(|ro| full.starts_with(ro)) {
            return match access {
                Access::Read => Ok(full),
                Access::Write => Err(EnvError::ReadOnly {
                    path: path.to_string(),
                }),
            };
        }
        if full.starts_with(&self.root) {
            return Ok(full);
        }
        Err(EnvError::OutsideRoot {
            path: path.to_string(),
        })
    }

    /// 取脚本的下一条（4.1 `exec`）：先记下 `spec`，再照 `ExecScript` 的说明回答。交给 `out` 的段攒满了照样等（有背压，
    /// 和真 Env 一样），所以调用方要边跑边取，或者容量不小于段数。只有 `UntilCancelled` 看 `cancel`；不看 `spec` 里的命令
    /// （`Program` 和 `Shell` 一样对待）、目录、超时，也不记当前目录（D12 是真 Env 的事）。脚本用完了再被调用算测试写错：panic，消息是 `MemEnv: no scripted exec result left (call <n>)`，`<n>` 是这是
    /// 第几次调用，从 1 数起。
    async fn exec(
        &self,
        spec: ExecSpec,
        out: OutputSink,
        cancel: CancelToken,
    ) -> Result<ExecStatus, EnvError> {
        let (next, call_number) = {
            let mut state = lock_unpoisoned(&self.state);
            state.specs.push(spec);
            let call_number = state.specs.len();
            (state.execs.pop_front(), call_number)
        };
        let Some(entry) = next else {
            panic!("MemEnv: no scripted exec result left (call {call_number})");
        };
        match entry {
            ExecScript::Finish { segments, status } => {
                send_segments(&out, segments).await;
                Ok(status)
            }
            ExecScript::UntilCancelled { segments, status } => {
                send_segments(&out, segments).await;
                cancel.cancelled().await;
                Ok(status)
            }
            ExecScript::Fail { error } => Err(error),
        }
    }

    /// 读内存里的文件（4.1 `read`）：`range` 是字节偏移、左闭右开，超出末尾的部分不读，起点不小于终点读出空内容。
    /// 是目录是 `Io{"is a directory: <path>"}`；不存在是 `NotFound{path}`。
    async fn read(&self, path: &Path, range: Option<Range<u64>>) -> Result<Vec<u8>, EnvError> {
        let state = lock_unpoisoned(&self.state);
        let key = self.key(&state, path);
        if let Some(bytes) = state.files.get(&key) {
            return Ok(byte_range(bytes, range));
        }
        if self.is_dir(&state.files, &key) {
            return Err(EnvError::Io {
                message: format!("is a directory: {}", path.display()),
            });
        }
        Err(EnvError::NotFound {
            path: path.display().to_string(),
        })
    }

    /// 写内存里的文件（4.1 `write`）：整份覆盖，不存在就新建，上级目录不用事先存在。是目录是 `Io{"is a directory: <path>"}`；
    /// 某一级上级是文件是 `Io{"not a directory: <那个上级>"}`。
    async fn write(&self, path: &Path, bytes: &[u8]) -> Result<(), EnvError> {
        let mut state = lock_unpoisoned(&self.state);
        let key = self.key(&state, path);
        self.check_file_slot(&state.files, &key, path)?;
        state.files.insert(key, bytes.to_vec());
        Ok(())
    }

    /// 查内存里的文件信息（4.1 `metadata`）：文件是 `File` 加字节数；目录是 `Dir`，`len` 为 0；都不是是 `NotFound{path}`。
    async fn metadata(&self, path: &Path) -> Result<FileMeta, EnvError> {
        let state = lock_unpoisoned(&self.state);
        let key = self.key(&state, path);
        if let Some(bytes) = state.files.get(&key) {
            return Ok(FileMeta {
                kind: FileKind::File,
                len: bytes.len() as u64,
            });
        }
        if self.is_dir(&state.files, &key) {
            return Ok(FileMeta {
                kind: FileKind::Dir,
                len: 0,
            });
        }
        Err(EnvError::NotFound {
            path: path.display().to_string(),
        })
    }

    /// 列内存里的目录（4.1 `read_dir`）：直接下级，每个名字一条，按名字排序；下级是文件为 `File`，否则为 `Dir`。
    /// 是文件是 `Io{"not a directory: <path>"}`；不存在是 `NotFound{path}`。
    async fn read_dir(&self, path: &Path) -> Result<Vec<DirEntry>, EnvError> {
        let state = lock_unpoisoned(&self.state);
        let key = self.key(&state, path);
        if state.files.contains_key(&key) {
            return Err(EnvError::Io {
                message: format!("not a directory: {}", path.display()),
            });
        }
        if !self.is_dir(&state.files, &key) {
            return Err(EnvError::NotFound {
                path: path.display().to_string(),
            });
        }
        let mut children: BTreeMap<String, FileKind> = BTreeMap::new();
        let anchors = std::iter::once(&self.root).chain(self.ro_roots.iter());
        for candidate in state.files.keys().chain(anchors) {
            let Ok(rest) = candidate.strip_prefix(&key) else {
                continue;
            };
            let Some(first) = rest.components().next() else {
                continue;
            };
            let name = first.as_os_str().to_string_lossy().into_owned();
            let kind = if state.files.contains_key(&key.join(&name)) {
                FileKind::File
            } else {
                FileKind::Dir
            };
            children.insert(name, kind);
        }
        Ok(children
            .into_iter()
            .map(|(name, kind)| DirEntry { name, kind })
            .collect())
    }
}
