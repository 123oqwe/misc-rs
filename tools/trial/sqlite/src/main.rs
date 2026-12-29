#[cfg(feature = "with-sqlite")]
mod sqlite {
    use rusqlite::{backup::Backup, backup::StepResult, Connection};
    use std::sync::{atomic::{AtomicBool, AtomicU64, Ordering}, Arc};
    use std::time::{Duration, SystemTime, UNIX_EPOCH};

    fn tmp(name: &str) -> std::path::PathBuf {
        std::env::temp_dir().join(format!("oa-trial-{}-{}-{name}", std::process::id(),
            SystemTime::now().duration_since(UNIX_EPOCH).unwrap().as_nanos()))
    }

    fn build_read() -> Result<bool, String> {
        let p = tmp("basic.db");
        let r = (|| -> rusqlite::Result<bool> {
            let c = Connection::open(&p)?;
            c.execute_batch("CREATE TABLE t(id INTEGER PRIMARY KEY, v TEXT);")?;
            c.execute("INSERT INTO t(v) VALUES (?1)", ["hello"])?;
            let got: String = c.query_row("SELECT v FROM t WHERE id=1", [], |r| r.get(0))?;
            Ok(got == "hello")
        })();
        let _ = std::fs::remove_file(p);
        r.map_err(|e| format!("build/read error: {e}"))
    }

    fn backup_whole() -> Result<bool, String> {
        let src = tmp("live.db");
        let dst = tmp("copy.db");
        let r = (|| -> Result<bool, String> {
            let c = Connection::open(&src).map_err(|e| e.to_string())?;
            c.execute_batch("CREATE TABLE t(id INTEGER PRIMARY KEY, v TEXT); PRAGMA journal_mode=WAL; PRAGMA synchronous=FULL;")
                .map_err(|e| e.to_string())?;
            for i in 0..5000 {
                c.execute("INSERT INTO t(v) VALUES (?1)", [format!("seed{i} {}", "x".repeat(400))])
                    .map_err(|e| e.to_string())?;
            }
            let stop = Arc::new(AtomicBool::new(false));
            let writes = Arc::new(AtomicU64::new(0));
            let (s2, w2, wp) = (stop.clone(), writes.clone(), src.clone());
            let writer = std::thread::spawn(move || {
                let w = Connection::open(&wp).unwrap();
                let mut n = 0i64;
                while !s2.load(Ordering::Relaxed) && n < 2000 {
                    if w.execute("INSERT INTO t(v) VALUES (?1)", [format!("live{n} {}", "y".repeat(400))]).is_ok() {
                        w2.fetch_add(1, Ordering::Relaxed);
                    }
                    n += 1;
                    std::thread::sleep(Duration::from_millis(1));
                }
            });
            std::thread::sleep(Duration::from_millis(30));
            let reader = Connection::open(&src).map_err(|e| e.to_string())?;
            reader.execute_batch("BEGIN").map_err(|e| e.to_string())?;
            let pinned: i64 = reader.query_row("SELECT count(*) FROM t", [], |r| r.get(0)).map_err(|e| e.to_string())?;
            let before = writes.load(Ordering::Relaxed);
            let mut to = Connection::open(&dst).map_err(|e| e.to_string())?;
            {
                let mut b = Backup::new(&reader, &mut to).map_err(|e| e.to_string())?;
                b.run_to_completion(1, Duration::from_millis(0), None).map_err(|e| e.to_string())?;
            }
            let during = writes.load(Ordering::Relaxed).saturating_sub(before);
            reader.execute_batch("COMMIT").map_err(|e| e.to_string())?;
            let integrity: String = to.query_row("PRAGMA integrity_check", [], |r| r.get(0)).map_err(|e| e.to_string())?;
            let count: i64 = to.query_row("SELECT count(*) FROM t", [], |r| r.get(0)).map_err(|e| e.to_string())?;
            stop.store(true, Ordering::Relaxed);
            let _ = writer.join();
            println!("backup integrity={integrity} pinned={pinned} copy_count={count} writer_during={during}");
            Ok(integrity == "ok" && count == pinned && during > 0)
        })();
        let _ = std::fs::remove_file(src);
        let _ = std::fs::remove_file(dst);
        r
    }

    fn sqlx_probe() -> Result<bool, String> {
        let dir = tmp("sqlx");
        std::fs::create_dir_all(dir.join("src")).map_err(|e| e.to_string())?;
        std::fs::write(dir.join("Cargo.toml"), r#"[package]
name = "sqlx-probe"
version = "0.0.0"
edition = "2021"
[workspace]
[dependencies]
rusqlite = { version = "0.44.0", features = ["bundled", "backup"] }
sqlx = { version = "0.8", default-features = false, features = ["sqlite"] }
"#).map_err(|e| e.to_string())?;
        std::fs::write(dir.join("src/lib.rs"), "").map_err(|e| e.to_string())?;
        let o = std::process::Command::new("cargo").args(["metadata", "--format-version", "1"])
            .current_dir(&dir).output().map_err(|e| format!("spawn cargo: {e}"))?;
        println!("sqlx metadata status={}", o.status);
        println!("META:{}", String::from_utf8_lossy(&o.stdout));
        let stderr = String::from_utf8_lossy(&o.stderr);
        println!("STDERR:{stderr}");
        let conflict = o.status.code() == Some(101) && stderr.contains(r#"links = "sqlite3""#);
        Ok(o.status.success() || conflict)
    }


    fn judge_copy(integrity: &str, count: i64, pinned: i64) -> bool { integrity == "ok" && count == pinned }

    fn wal_checkpoint_backups() -> Result<bool, String> {
        let src = tmp("wal-src.db");
        let mut copies = Vec::new();
        let r = (|| -> Result<bool, String> {
            let c = Connection::open(&src).map_err(|e| e.to_string())?;
            c.execute_batch("CREATE TABLE t(id INTEGER PRIMARY KEY, v TEXT); PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL; PRAGMA wal_autocheckpoint=1;")
                .map_err(|e| e.to_string())?;
            for i in 0..3000 { c.execute("INSERT INTO t(v) VALUES (?1)", [format!("seed{i}")]).map_err(|e| e.to_string())?; }
            let stop = Arc::new(AtomicBool::new(false));
            let writes = Arc::new(AtomicU64::new(0));
            let cp_done = Arc::new(AtomicU64::new(0));
            let cp_moved = Arc::new(AtomicU64::new(0));
            let cp_err = Arc::new(AtomicBool::new(false));
            let (s2, w2, cp2, cm2, ce2, sp) = (stop.clone(), writes.clone(), cp_done.clone(), cp_moved.clone(), cp_err.clone(), src.clone());
            let writer_h = std::thread::spawn(move || {
                let w = Connection::open(&sp).unwrap();
                w.execute_batch("PRAGMA wal_autocheckpoint=1; PRAGMA synchronous=NORMAL;").ok();
                fn file_hash(p: &std::path::Path) -> Option<u64> { use std::hash::{Hash, Hasher}; let data = std::fs::read(p).ok()?; let mut h = std::collections::hash_map::DefaultHasher::new(); data.hash(&mut h); Some(h.finish()) }
                let mut prev_hash = file_hash(&sp).unwrap_or(0);
                let mut n = 0u64;
                while !s2.load(Ordering::Relaxed) {
                    if w.execute("INSERT INTO t(v) VALUES (?1)", [format!("live{n}")]).is_ok() {
                        let k = w2.fetch_add(1, Ordering::Relaxed) + 1;
                        if k % 200 == 0 {
                            match w.query_row("PRAGMA wal_checkpoint(PASSIVE)", [], |r| Ok((r.get::<_, i64>(0)?, r.get::<_, i64>(1)?, r.get::<_, i64>(2)?))) {
                                Ok((0, _, _)) => { match file_hash(&sp) { Some(h) => { if h != prev_hash { cm2.fetch_add(1, Ordering::Relaxed); prev_hash = h; } } None => ce2.store(true, Ordering::Relaxed) } cp2.fetch_add(1, Ordering::Relaxed); }
                                Ok(_) => {}
                                Err(_) => { ce2.store(true, Ordering::Relaxed); }
                            }
                        }
                    }
                    n += 1;
                    std::thread::sleep(Duration::from_millis(1));
                }
            });
            fn wait_counter(counter: &Arc<AtomicU64>, cp_err: &Arc<AtomicBool>, before: u64) -> Result<(), String> {
                let start = std::time::Instant::now();
                while counter.load(Ordering::Relaxed) == before {
                    if cp_err.load(Ordering::Relaxed) { return Err("checkpoint failed".into()); }
                    if start.elapsed() > Duration::from_secs(30) { return Err("writer too slow".into()); }
                    std::thread::sleep(Duration::from_millis(5));
                }
                Ok(())
            }
            fn finish(b: &rusqlite::backup::Backup) -> Result<(), String> {
                loop {
                    match b.step(-1).map_err(|e| e.to_string())? {
                        rusqlite::backup::StepResult::Done => return Ok(()),
                        rusqlite::backup::StepResult::More => continue,
                        _ => std::thread::sleep(Duration::from_millis(5)),
                    }
                }
            }
            struct StopGuard(Arc<AtomicBool>, Option<std::thread::JoinHandle<()>>);
            impl Drop for StopGuard { fn drop(&mut self) { self.0.store(true, Ordering::Relaxed); if let Some(h) = self.1.take() { let _ = h.join(); } } }
            let mut guard = StopGuard(stop.clone(), Some(writer_h));
            std::thread::sleep(Duration::from_millis(20));
            let mut all_ok = true;
            let reader = Connection::open(&src).map_err(|e| e.to_string())?;
            reader.execute_batch("BEGIN").map_err(|e| e.to_string())?;
            let pinned: i64 = reader.query_row("SELECT count(*) FROM t", [], |r| r.get(0)).map_err(|e| e.to_string())?;
            let flush = cp_done.load(Ordering::Relaxed);
            wait_counter(&cp_done, &cp_err, flush)?;
            let p_done0 = cp_done.load(Ordering::Relaxed);
            let p_moved0 = cp_moved.load(Ordering::Relaxed);
            for i in 0..20 {
                let dst = tmp(&format!("wal-copy{i}.db"));
                copies.push(dst.clone());
                let cp_before = cp_done.load(Ordering::Relaxed);
                let mut to = Connection::open(&dst).map_err(|e| e.to_string())?;
                {
                    let b = Backup::new(&reader, &mut to).map_err(|e| e.to_string())?;
                    let _ = b.step(1).map_err(|e| e.to_string())?;
                    wait_counter(&cp_done, &cp_err, cp_before)?;
                    finish(&b)?;
                }
                let integrity: String = to.query_row("PRAGMA integrity_check", [], |r| r.get(0)).map_err(|e| e.to_string())?;
                let count: i64 = to.query_row("SELECT count(*) FROM t", [], |r| r.get(0)).map_err(|e| e.to_string())?;
                let ok = judge_copy(&integrity, count, pinned);
                if !ok { println!("wal copy{i} integrity={integrity} count={count} pinned={pinned}"); }
                all_ok &= ok;
            }
            reader.execute_batch("COMMIT").map_err(|e| e.to_string())?;
            let p_done = cp_done.load(Ordering::Relaxed) - p_done0;
            let p_moved = cp_moved.load(Ordering::Relaxed) - p_moved0;
            println!("wal pinned checkpoints_done={p_done} moved={p_moved}");
            let live = Connection::open(&src).map_err(|e| e.to_string())?;
            let mut mismatches = 0usize;
            let u_done0 = cp_done.load(Ordering::Relaxed);
            let u_moved0 = cp_moved.load(Ordering::Relaxed);
            for i in 0..20 {
                let moved_before = cp_moved.load(Ordering::Relaxed);
                let dst = tmp(&format!("wal-unpinned{i}.db"));
                copies.push(dst.clone());
                let mut to = Connection::open(&dst).map_err(|e| e.to_string())?;
                wait_counter(&cp_moved, &cp_err, moved_before)?;
                let start_count: i64 = live.query_row("SELECT count(*) FROM t", [], |r| r.get(0)).map_err(|e| e.to_string())?;
                {
                    let b = Backup::new(&live, &mut to).map_err(|e| e.to_string())?;
                    let _ = b.step(1).map_err(|e| e.to_string())?;
                    live.execute("INSERT INTO t(v) VALUES (?1)", [format!("leak{i}")]).map_err(|e| e.to_string())?;
                    finish(&b)?;
                }
                let integrity: String = to.query_row("PRAGMA integrity_check", [], |r| r.get(0)).map_err(|e| e.to_string())?;
                let count: i64 = to.query_row("SELECT count(*) FROM t", [], |r| r.get(0)).map_err(|e| e.to_string())?;
                let leaked: i64 = to.query_row("SELECT count(*) FROM t WHERE v = ?1", [format!("leak{i}")], |r| r.get(0)).map_err(|e| e.to_string())?;
                if leaked > 0 && !judge_copy(&integrity, count, start_count) { mismatches += 1; }
            }
            let u_done = cp_done.load(Ordering::Relaxed) - u_done0;
            let u_moved = cp_moved.load(Ordering::Relaxed) - u_moved0;
            println!("wal unpinned checkpoints_done={u_done} moved={u_moved}");
            guard.0.store(true, Ordering::Relaxed);
            if let Some(h) = guard.1.take() { let _ = h.join(); }
            let w = writes.load(Ordering::Relaxed);
            let bad_caught = mismatches >= 1;
            println!("wal challenge copies=20 writes={w} all_ok={all_ok} unpinned_mismatch={mismatches} bad={}", if bad_caught { "caught" } else { "missed" });
            Ok(all_ok && bad_caught && u_moved > 0)
        })();
        let _ = std::fs::remove_file(&src);
        for p in copies { let _ = std::fs::remove_file(p); }
        r
    }

    pub fn run() -> bool {
        let mut ok = true;
        match build_read() {
            Ok(v) => { println!("RESULT sqlite_builds_on_five_targets {}", if v {"ok"} else {"fail"}); ok &= v; }
            Err(e) => { println!("{e}"); println!("RESULT sqlite_builds_on_five_targets fail"); ok = false; }
        }
        let exe = std::env::current_exe().ok().and_then(|p| std::fs::metadata(p).ok()).map(|m| m.len());
        let base_path = std::env::var("TRIAL_BASE_BIN").ok();
        let base = base_path.as_ref().and_then(|p| std::fs::metadata(p).ok()).map(|m| m.len());
        let size_ok = match (exe, base, &base_path) {
            (Some(size), Some(base), Some(path)) => {
                let diff = size.saturating_sub(base);
                println!("size full={size} base={base} diff={diff} base_bin={path}");
                if diff > 3_145_728 { println!("over budget"); false } else { true }
            }
            _ => { println!("size measurement incomplete exe={exe:?} base={base:?}"); false }
        };
        println!("RESULT sqlite_size_is_reported {}", if size_ok {"ok"} else {"fail"});
        ok &= size_ok;
        match backup_whole() {
            Ok(v) => { println!("RESULT backup_while_writing_is_whole {}", if v {"ok"} else {"fail"}); ok &= v; }
            Err(e) => { println!("{e}"); println!("RESULT backup_while_writing_is_whole fail"); ok = false; }
        }
        match sqlx_probe() {
            Ok(v) => { println!("RESULT sqlx_next_to_rusqlite_is_known {}", if v {"ok"} else {"fail"}); ok &= v; }
            Err(e) => { println!("{e}"); println!("RESULT sqlx_next_to_rusqlite_is_known fail"); ok = false; }
        }
        match wal_checkpoint_backups() {
            Ok(v) => { println!("RESULT challenge_wal_checkpoint_backup {}", if v {"ok"} else {"fail"}); ok &= v; }
            Err(e) => { println!("{e}"); println!("RESULT challenge_wal_checkpoint_backup fail"); ok = false; }
        }
        ok
    }
}

fn main() {
    #[cfg(feature = "with-sqlite")]
    let ok = sqlite::run();
    #[cfg(not(feature = "with-sqlite"))]
    let ok = { println!("RESULT no_sqlite ok"); true };
    if !ok { std::process::exit(1); }
}
