//! 三个隐藏子命令（P15-E01）：只认第一个参数，原样转起，不读配置、不建目录。

use std::ffi::OsString;
use std::fs::File;
use std::io::{self, Read, Write};
use std::path::Path;
use std::process::ExitCode;

/// 第一个参数正好是三个隐藏子命令之一就执行并交回退出码；不是就 `None`。
pub fn run(args: &[OsString]) -> Option<ExitCode> {
    match args.first().and_then(|arg| arg.to_str())? {
        "__box-exec" => Some(exec(&args[1..])),
        "__box-put" => Some(put(&args[1..])),
        "__reap" => Some(reap()),
        _ => None,
    }
}

#[cfg(unix)]
fn exec(args: &[OsString]) -> ExitCode {
    use std::os::unix::process::CommandExt;
    use std::process::Command;

    let args = if args.first().map(|arg| arg == "--").unwrap_or(false) {
        &args[1..]
    } else {
        args
    };
    let Some(program) = args.first() else {
        let _ = writeln!(io::stderr(), "openagent: __box-exec missing program");
        return ExitCode::from(1);
    };
    let error = Command::new(program).args(&args[1..]).exec();
    let _ = writeln!(
        io::stderr(),
        "openagent: {}: {error}",
        Path::new(program).display()
    );
    ExitCode::from(1)
}

#[cfg(not(unix))]
fn exec(_args: &[OsString]) -> ExitCode {
    let _ = writeln!(
        io::stderr(),
        "openagent: __box-exec is not supported on this system"
    );
    ExitCode::from(1)
}

fn put(args: &[OsString]) -> ExitCode {
    let Some(path) = args.first() else {
        let _ = writeln!(io::stderr(), "openagent: __box-put missing path");
        return ExitCode::from(1);
    };
    let mut data = Vec::new();
    if let Err(error) = io::stdin().lock().read_to_end(&mut data) {
        let _ = writeln!(io::stderr(), "openagent: {error}");
        return ExitCode::from(1);
    }
    let shown = Path::new(path).display();
    let mut file = match File::create(path) {
        Ok(file) => file,
        Err(error) => {
            let _ = writeln!(io::stderr(), "openagent: {shown}: {error}");
            return ExitCode::from(1);
        }
    };
    if let Err(error) = file.write_all(&data) {
        let _ = writeln!(io::stderr(), "openagent: {shown}: {error}");
        return ExitCode::from(1);
    }
    ExitCode::SUCCESS
}

fn reap() -> ExitCode {
    if let Err(error) = io::copy(&mut io::stdin().lock(), &mut io::sink()) {
        let _ = writeln!(io::stderr(), "openagent: {error}");
        return ExitCode::from(1);
    }
    ExitCode::SUCCESS
}
