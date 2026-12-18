use agent_runtime::{Layer, Registry, RegistryError, Source, Table};

fn code(package: &str) -> Source {
    Source::Code {
        package: package.to_string(),
    }
}

fn file(layer: Layer, path: &str) -> Source {
    Source::File {
        layer,
        path: path.to_string(),
    }
}

#[test]
fn add_inserts() {
    let mut table: Table<u32> = Table::new();
    assert_eq!(table.add("a", 1, code("p")), Ok(()));
    assert_eq!(table.get("a"), Some(&1));
    let entry = table.entry("a").unwrap();
    assert_eq!(entry.source, code("p"));
    assert!(entry.shadowed.is_empty());
    assert!(entry.ignored.is_empty());
    assert_eq!(table.names(), vec!["a".to_string()]);
}

#[test]
fn add_duplicate() {
    let mut table: Table<u32> = Table::new();
    table.add("a", 1, code("p")).unwrap();
    assert_eq!(
        table.add("a", 2, code("q")),
        Err(RegistryError::Duplicate {
            name: "a".to_string()
        })
    );
    assert_eq!(table.get("a"), Some(&1));
    let entry = table.entry("a").unwrap();
    assert_eq!(entry.source, code("p"));
    assert!(entry.shadowed.is_empty());
    assert!(entry.ignored.is_empty());
}

#[test]
fn names_sorted() {
    let mut table: Table<u32> = Table::new();
    table.add("b", 2, code("p")).unwrap();
    table.add("a", 1, code("p")).unwrap();
    table.add("c", 3, code("p")).unwrap();
    assert_eq!(
        table.names(),
        vec!["a".to_string(), "b".to_string(), "c".to_string()]
    );
}

#[test]
fn overlay_new_untrusted_inserted() {
    let mut table: Table<u32> = Table::new();
    let untrusted = file(Layer::Project { trusted: false }, "/p/lint");
    table.overlay("lint", 1, untrusted.clone());
    assert_eq!(table.get("lint"), Some(&1));
    let entry = table.entry("lint").unwrap();
    assert_eq!(entry.source, untrusted);
    assert!(entry.shadowed.is_empty());
    assert!(entry.ignored.is_empty());
}

#[test]
fn overlay_trusted_replaces() {
    let mut table: Table<u32> = Table::new();
    table.overlay("deploy", 1, file(Layer::Builtin, "builtin:x"));
    table.overlay("deploy", 2, file(Layer::Global, "/g/deploy"));
    assert_eq!(table.get("deploy"), Some(&2));
    let entry = table.entry("deploy").unwrap();
    assert_eq!(entry.source, file(Layer::Global, "/g/deploy"));
    assert_eq!(entry.shadowed, vec![file(Layer::Builtin, "builtin:x")]);
    assert!(entry.ignored.is_empty());
}

#[test]
fn overlay_untrusted_ignored() {
    let mut table: Table<u32> = Table::new();
    table.overlay("deploy", 1, file(Layer::Global, "/g/deploy"));
    let project = file(Layer::Project { trusted: false }, "/p/deploy");
    table.overlay("deploy", 2, project.clone());
    assert_eq!(table.get("deploy"), Some(&1));
    let entry = table.entry("deploy").unwrap();
    assert_eq!(entry.source, file(Layer::Global, "/g/deploy"));
    assert_eq!(entry.ignored, vec![project]);
    assert!(entry.shadowed.is_empty());
}

#[test]
fn overlay_untrusted_over_untrusted() {
    let mut table: Table<u32> = Table::new();
    let first = file(Layer::Project { trusted: false }, "/p1");
    let second = file(Layer::Project { trusted: false }, "/p2");
    table.overlay("lint", 1, first);
    table.overlay("lint", 2, second.clone());
    assert_eq!(table.get("lint"), Some(&1));
    assert_eq!(table.entry("lint").unwrap().ignored, vec![second]);
}

#[test]
fn overlay_trusted_project_code_process() {
    let mut table: Table<u32> = Table::new();
    table.overlay("deploy", 1, file(Layer::Global, "/g"));
    table.overlay("deploy", 2, file(Layer::Project { trusted: true }, "/p"));
    table.overlay(
        "deploy",
        3,
        Source::Process {
            server: "m".to_string(),
        },
    );
    assert_eq!(table.get("deploy"), Some(&3));
    let entry = table.entry("deploy").unwrap();
    assert_eq!(
        entry.source,
        Source::Process {
            server: "m".to_string()
        }
    );
    assert_eq!(
        entry.shadowed,
        vec![
            file(Layer::Global, "/g"),
            file(Layer::Project { trusted: true }, "/p")
        ]
    );
    assert!(entry.ignored.is_empty());
}

#[test]
fn registry_new_empty() {
    let a = Registry::new();
    let b = Registry::default();
    for registry in [&a, &b] {
        assert!(registry.providers.names().is_empty());
        assert!(registry.tools.names().is_empty());
        assert!(registry.extensions.names().is_empty());
        assert!(registry.envs.names().is_empty());
        assert!(registry.stores.names().is_empty());
        assert!(registry.compactors.names().is_empty());
    }
}
