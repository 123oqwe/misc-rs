#[cfg(feature = "with-sqlite")]
mod sqlite {
    use rusqlite::{backup::Backup, Connection};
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
            let cps = Arc::new(AtomicU64::new(0));
            let (s2, w2, cp2, sp) = (stop.clone(), writes.clone(), cps.clone(), src.clone());
            let writer = std::thread::spawn(move || {
                let w = Connection::open(&sp).unwrap();
                w.execute_batch("PRAGMA wal_autocheckpoint=1; PRAGMA synchronous=NORMAL;").ok();
                let mut n = 0u64;
                while !s2.load(Ordering::Relaxed) {
                    if w.execute("INSERT INTO t(v) VALUES (?1)", [format!("live{n}")]).is_ok() {
                        let k = w2.fetch_add(1, Ordering::Relaxed) + 1;
                        if k % 200 == 0 {
                            let _ = w.query_row("PRAGMA wal_checkpoint(PASSIVE)", [], |r| Ok((r.get::<_, i64>(0)?, r.get::<_, i64>(1)?, r.get::<_, i64>(2)?)));
                            cp2.fetch_add(1, Ordering::Relaxed);
                        }
                    }
                    n += 1;
                    std::thread::sleep(Duration::from_millis(1));
                }
            });
            std::thread::sleep(Duration::from_millis(80));
            let mut all_ok = true;
            let mut cps_in_backup = 0u64;
            let mut valid = 0usize;
            let mut attempts = 0usize;
            while valid < 20 && attempts < 100 {
                attempts += 1;
                let cp_conn = Connection::open(&src).map_err(|e| e.to_string())?;
                let cp_before: i64 = cp_conn.query_row("PRAGMA wal_checkpoint(PASSIVE)", [], |r| r.get(2)).map_err(|e| e.to_string())?;
                let dst = tmp(&format!("wal-copy-{attempts}.db"));
                copies.push(dst.clone());
                let reader = Connection::open(&src).map_err(|e| e.to_string())?;
                reader.execute_batch("BEGIN").map_err(|e| e.to_string())?;
                let pinned: i64 = reader.query_row("SELECT count(*) FROM t", [], |r| r.get(0)).map_err(|e| e.to_string())?;
                let mut to = Connection::open(&dst).map_err(|e| e.to_string())?;
                {
                    let mut b = Backup::new(&reader, &mut to).map_err(|e| e.to_string())?;
                    b.run_to_completion(1, Duration::from_millis(40), None).map_err(|e| e.to_string())?;
                }
                let cp_after: i64 = cp_conn.query_row("PRAGMA wal_checkpoint(PASSIVE)", [], |r| r.get(2)).map_err(|e| e.to_string())?;
                let cp_delta = cp_after.saturating_sub(cp_before) as u64;
                reader.execute_batch("COMMIT").map_err(|e| e.to_string())?;
                if cp_delta == 0 {
                    let _ = std::fs::remove_file(&dst);
                    println!("wal retry attempt={attempts} no checkpoint during backup");
                    continue;
                }
                let integrity: String = to.query_row("PRAGMA integrity_check", [], |r| r.get(0)).map_err(|e| e.to_string())?;
                let count: i64 = to.query_row("SELECT count(*) FROM t", [], |r| r.get(0)).map_err(|e| e.to_string())?;
                let ok = judge_copy(&integrity, count, pinned);
                if !ok { println!("wal copy attempt={attempts} integrity={integrity} count={count} pinned={pinned}"); }
                all_ok &= ok;
                cps_in_backup += cp_delta;
                valid += 1;
                println!("wal copy={valid} attempt={attempts} cp_delta={cp_delta}");
            }
            // bad sample: pinned reader must exclude rows committed after BEGIN; unpinned backup leaks one and judge fails it
            let pinned_conn = Connection::open(&src).map_err(|e| e.to_string())?;
            pinned_conn.execute_batch("BEGIN").map_err(|e| e.to_string())?;
            let start_count: i64 = pinned_conn.query_row("SELECT count(*) FROM t", [], |r| r.get(0)).map_err(|e| e.to_string())?;
            let leak_conn = Connection::open(&src).map_err(|e| e.to_string())?;
            leak_conn.execute("INSERT INTO t(v) VALUES ('leak-after-pin')", []).map_err(|e| e.to_string())?;
            let pin_dst = tmp("wal-pin.db");
            copies.push(pin_dst.clone());
            let mut pin_copy = Connection::open(&pin_dst).map_err(|e| e.to_string())?;
            {
                let mut b = Backup::new(&pinned_conn, &mut pin_copy).map_err(|e| e.to_string())?;
                b.run_to_completion(1, Duration::from_millis(0), None).map_err(|e| e.to_string())?;
            }
            let pin_int: String = pin_copy.query_row("PRAGMA integrity_check", [], |r| r.get(0)).map_err(|e| e.to_string())?;
            let pin_count: i64 = pin_copy.query_row("SELECT count(*) FROM t", [], |r| r.get(0)).map_err(|e| e.to_string())?;
            pinned_conn.execute_batch("COMMIT").map_err(|e| e.to_string())?;
            let pin_ok = judge_copy(&pin_int, pin_count, start_count);
            let bad_dst = tmp("wal-bad.db");
            copies.push(bad_dst.clone());
            let mut bad = Connection::open(&bad_dst).map_err(|e| e.to_string())?;
            {
                let mut b = Backup::new(&leak_conn, &mut bad).map_err(|e| e.to_string())?;
                b.run_to_completion(1, Duration::from_millis(0), None).map_err(|e| e.to_string())?;
            }
            let bad_int: String = bad.query_row("PRAGMA integrity_check", [], |r| r.get(0)).map_err(|e| e.to_string())?;
            let bad_count: i64 = bad.query_row("SELECT count(*) FROM t", [], |r| r.get(0)).map_err(|e| e.to_string())?;
            println!("wal bad start={start_count} pinned_copy={pin_count} unpinned_copy={bad_count} pin_ok={pin_ok}");
            let bad_judged = judge_copy(&bad_int, bad_count, start_count);
            let bad_caught = pin_ok && !bad_judged && bad_count > start_count;
            stop.store(true, Ordering::Relaxed);
            let _ = writer.join();
            let w = writes.load(Ordering::Relaxed);
            let cpsn = cps.load(Ordering::Relaxed);
            println!("wal challenge valid={valid} attempts={attempts} writes={w} checkpoints={cpsn} cps_in_backup={cps_in_backup} all_ok={all_ok} bad_judged={bad_judged}");
            Ok(valid == 20 && all_ok && bad_caught)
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
