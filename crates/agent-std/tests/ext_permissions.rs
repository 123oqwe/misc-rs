use std::path::PathBuf;
use std::sync::Arc;

use serde_json::json;

use agent_runtime::testkit::{hook_ctx, MemEnv};
use agent_runtime::{
    Access, CallId, CallInfo, CallView, Concurrency, EffectClass, Env, Extension, PathAccess,
    Source, State, Table, Verdict,
};
use agent_std::config::profiles::{self, Profile};
use agent_std::ext::permissions::{evaluate, Permissions};

const PROFILE_P: &str = r#"default = "ask"
ask = "suspend"

[[rule]]
tools = ["read"]
verdict = "allow"

[[rule]]
tools = ["write", "edit"]
paths = ["src/**"]
access = ["write"]
verdict = "allow"

[[rule]]
tools = ["*"]
paths = ["**/.env"]
verdict = "deny"

[[rule]]
tools = ["bash"]
verdict = "ask"

[[rule]]
tools = ["github__*"]
verdict = "deny"

[[rule]]
tools = ["write"]
effect = ["LocalWrite"]
paths = ["docs/*.md"]
verdict = "allow"

[[rule]]
tools = ["edit", "write"]
paths = ["Secret/**", "notes/café.md"]
verdict = "deny"
"#;

fn p() -> Profile {
    profiles::parse(PROFILE_P).unwrap()
}

fn path(path: &str, access: Access) -> PathAccess {
    PathAccess {
        path: path.to_string(),
        access,
    }
}

fn call(name: &str, effect: EffectClass, paths: Vec<PathAccess>) -> CallView {
    CallView {
        call: CallId("c1".to_string()),
        name: name.to_string(),
        args: json!({}),
        info: CallInfo {
            concurrency: Concurrency::Shared,
            effect,
            paths,
            summary: String::new(),
        },
    }
}

fn allow(reason: &str) -> Verdict {
    Verdict::Allow {
        reason: reason.to_string(),
    }
}

fn ask(reason: &str) -> Verdict {
    Verdict::Ask {
        reason: reason.to_string(),
    }
}

fn deny(reason: &str) -> Verdict {
    Verdict::Deny {
        reason: reason.to_string(),
    }
}

fn profile_table(name: &str, profile: Profile) -> Table<Profile> {
    let mut table = Table::new();
    table
        .add(
            name,
            profile,
            Source::Code {
                package: "test".to_string(),
            },
        )
        .unwrap();
    table
}

#[test]
fn read_allowed_and_env_denied() {
    let profile = p();
    assert_eq!(
        evaluate(
            &profile,
            &call(
                "read",
                EffectClass::ReadOnly,
                vec![path("src/main.rs", Access::Read)]
            )
        ),
        allow("profile rule 1 allows this call (path src/main.rs)")
    );
    assert_eq!(
        evaluate(
            &profile,
            &call(
                "read",
                EffectClass::ReadOnly,
                vec![path(".env", Access::Read)]
            )
        ),
        deny("profile rule 3 denies this call (path .env)")
    );
}

#[test]
fn two_paths_strictest() {
    let profile = p();
    assert_eq!(
        evaluate(
            &profile,
            &call(
                "edit",
                EffectClass::LocalWrite,
                vec![
                    path("src/a.rs", Access::Write),
                    path("config/.env", Access::Write),
                ]
            )
        ),
        deny("profile rule 3 denies this call (path config/.env)")
    );
}

#[test]
fn pathless_bash() {
    let profile = p();
    assert_eq!(
        evaluate(&profile, &call("bash", EffectClass::Exec, Vec::new())),
        ask("profile rule 4 requires approval")
    );
}

#[test]
fn pathless_ignores_access_only_rule() {
    let profile = profiles::parse(
        "default = \"ask\"\nask = \"suspend\"\n\n[[rule]]\ntools = [\"*\"]\naccess = [\"read\"]\nverdict = \"allow\"\n",
    )
    .unwrap();
    assert_eq!(
        evaluate(&profile, &call("bash", EffectClass::Exec, Vec::new())),
        ask("profile default requires approval")
    );
    assert_eq!(
        evaluate(
            &profile,
            &call(
                "read",
                EffectClass::ReadOnly,
                vec![path("a.txt", Access::Read)]
            )
        ),
        allow("profile rule 1 allows this call (path a.txt)")
    );
}

#[test]
fn tool_name_is_case_sensitive() {
    let profile = p();
    for name in ["Read", "READ"] {
        assert_eq!(
            evaluate(
                &profile,
                &call(
                    name,
                    EffectClass::ReadOnly,
                    vec![path("src/main.rs", Access::Read)]
                )
            ),
            ask("profile default requires approval (path src/main.rs)")
        );
    }
    assert_eq!(
        evaluate(
            &profile,
            &call(
                "read",
                EffectClass::ReadOnly,
                vec![path("src/main.rs", Access::Read)]
            )
        ),
        allow("profile rule 1 allows this call (path src/main.rs)")
    );
}

#[test]
fn mcp_prefix() {
    let profile = p();
    assert_eq!(
        evaluate(
            &profile,
            &call("github__create_issue", EffectClass::External, Vec::new())
        ),
        deny("profile rule 5 denies this call")
    );
    assert_eq!(
        evaluate(
            &profile,
            &call("gitlab__search", EffectClass::External, Vec::new())
        ),
        ask("profile default requires approval")
    );
}

#[test]
fn star_not_cross_dir() {
    let profile = p();
    assert_eq!(
        evaluate(
            &profile,
            &call(
                "write",
                EffectClass::LocalWrite,
                vec![path("docs/guide.md", Access::Write)]
            )
        ),
        allow("profile rule 6 allows this call (path docs/guide.md)")
    );
    assert_eq!(
        evaluate(
            &profile,
            &call(
                "write",
                EffectClass::LocalWrite,
                vec![path("docs/sub/x.md", Access::Write)]
            )
        ),
        ask("profile default requires approval (path docs/sub/x.md)")
    );
}

#[test]
fn case_and_nfc() {
    let profile = p();
    assert_eq!(
        evaluate(
            &profile,
            &call(
                "edit",
                EffectClass::LocalWrite,
                vec![path("SECRET/key.txt", Access::Write)]
            )
        ),
        deny("profile rule 7 denies this call (path SECRET/key.txt)")
    );
    assert_eq!(
        evaluate(
            &profile,
            &call(
                "write",
                EffectClass::LocalWrite,
                vec![path("notes/Cafe\u{301}.md", Access::Write)]
            )
        ),
        deny("profile rule 7 denies this call (path notes/Cafe\u{301}.md)")
    );
}

#[test]
fn access_and_effect_filters() {
    let profile = p();
    assert_eq!(
        evaluate(
            &profile,
            &call(
                "write",
                EffectClass::LocalWrite,
                vec![path("src/a.rs", Access::Read)]
            )
        ),
        ask("profile default requires approval (path src/a.rs)")
    );
    assert_eq!(
        evaluate(
            &profile,
            &call(
                "write",
                EffectClass::Exec,
                vec![path("docs/a.md", Access::Write)]
            )
        ),
        ask("profile default requires approval (path docs/a.md)")
    );
}

#[test]
fn path_normalized() {
    let profile = p();
    assert_eq!(
        evaluate(
            &profile,
            &call(
                "read",
                EffectClass::ReadOnly,
                vec![path("./src/../.env", Access::Read)]
            )
        ),
        deny("profile rule 3 denies this call (path .env)")
    );
}

#[tokio::test]
async fn hook_absolute_under_root() {
    let perms = Permissions::new(profile_table("p", p()));
    let env: Arc<dyn Env> = Arc::new(MemEnv::new(PathBuf::from("/work")));
    let mut state = State::new();
    state.names.profile = "p".to_string();
    let ctx = hook_ctx(state, env);
    let view = call(
        "write",
        EffectClass::LocalWrite,
        vec![path("/work/src/lib.rs", Access::Write)],
    );
    assert_eq!(
        perms.before_tool(&ctx, &view).await.unwrap(),
        allow("profile rule 2 allows this call (path src/lib.rs)")
    );
}

#[tokio::test]
async fn hook_native_path_under_temp_root() {
    let root = std::env::temp_dir().join("oa-perm-native");
    let profile = profiles::parse(
        "default = \"deny\"\n[[rule]]\ntools = [\"write\"]\npaths = [\"src/**\"]\nverdict = \"allow\"\n",
    )
    .unwrap();
    let perms = Permissions::new(profile_table("n", profile));
    let env: Arc<dyn Env> = Arc::new(MemEnv::new(root.clone()));
    let mut state = State::new();
    state.names.profile = "n".to_string();
    let ctx = hook_ctx(state, env);

    let nested = root.join("src").join("a.rs").to_str().unwrap().to_string();
    let view = call(
        "write",
        EffectClass::LocalWrite,
        vec![path(&nested, Access::Write)],
    );
    assert_eq!(
        perms.before_tool(&ctx, &view).await.unwrap(),
        allow("profile rule 1 allows this call (path src/a.rs)")
    );

    let at_root = root.to_str().unwrap().to_string();
    let view = call(
        "write",
        EffectClass::LocalWrite,
        vec![path(&at_root, Access::Write)],
    );
    assert_eq!(
        perms.before_tool(&ctx, &view).await.unwrap(),
        deny("profile default denies this call (path .)")
    );
}

#[tokio::test]
async fn hook_profile_missing() {
    let root = std::env::temp_dir().join("oa-perm-native");
    let profile = profiles::parse(
        "default = \"deny\"\n[[rule]]\ntools = [\"write\"]\npaths = [\"src/**\"]\nverdict = \"allow\"\n",
    )
    .unwrap();
    let perms = Permissions::new(profile_table("n", profile));
    let env: Arc<dyn Env> = Arc::new(MemEnv::new(root));
    let mut state = State::new();
    state.names.profile = "nope".to_string();
    let ctx = hook_ctx(state, env);
    let view = call(
        "read",
        EffectClass::ReadOnly,
        vec![path("a.txt", Access::Read)],
    );
    assert_eq!(
        perms.before_tool(&ctx, &view).await.unwrap(),
        deny("permission profile 'nope' not found")
    );
}

#[test]
fn builtin_readonly() {
    let readonly = profiles::builtin()["readonly"].clone();
    assert_eq!(
        evaluate(&readonly, &call("bash", EffectClass::Exec, Vec::new())),
        deny("profile default denies this call")
    );
    assert_eq!(
        evaluate(
            &readonly,
            &call(
                "read",
                EffectClass::ReadOnly,
                vec![path("a.txt", Access::Read)]
            )
        ),
        allow("profile rule 1 allows this call (path a.txt)")
    );
}
