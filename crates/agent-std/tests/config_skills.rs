use agent_std::config::skills::{parse_frontmatter, SkillFrontmatter};
use agent_std::config::ConfigError;

fn parse_err(text: &str, message: &str) {
    assert_eq!(
        parse_frontmatter(text),
        Err(ConfigError::Parse {
            path: String::new(),
            message: message.to_string(),
        })
    );
}

#[test]
fn plain_values() {
    let text = "---\nname: deploy\ndescription: Deploy the app. # note\n---\nbody\n";
    assert_eq!(
        parse_frontmatter(text),
        Ok(SkillFrontmatter {
            name: "deploy".to_string(),
            description: "Deploy the app.".to_string(),
        })
    );
}

#[test]
fn folded_block_and_extra_keys() {
    let text = "\u{feff}---\r\nname: pdf-tools\r\ndescription: >\r\n  Extract text.\r\n\r\n  Use for PDFs.\r\nlicense: MIT\r\nmetadata:\r\n  author: x\r\n---\r\n";
    assert_eq!(
        parse_frontmatter(text),
        Ok(SkillFrontmatter {
            name: "pdf-tools".to_string(),
            description: "Extract text. Use for PDFs.".to_string(),
        })
    );
}

#[test]
fn quoted_values() {
    let text = "---\nname: 'my-skill'\ndescription: \"Say \\\"hi\\\" and it''s ok\"\n---\n";
    assert_eq!(
        parse_frontmatter(text),
        Ok(SkillFrontmatter {
            name: "my-skill".to_string(),
            description: "Say \"hi\" and it''s ok".to_string(),
        })
    );
}

#[test]
fn no_opening_line() {
    parse_err("# Deploy\n", "SKILL.md must start with a --- line");
}

#[test]
fn not_closed() {
    parse_err(
        "---\nname: a\ndescription: b\n",
        "SKILL.md front matter is not closed with a --- line",
    );
}

#[test]
fn unsupported_line() {
    parse_err(
        "---\n- item\n---\n",
        "unsupported front matter line 2: - item",
    );
}

#[test]
fn flow_value_rejected() {
    parse_err(
        "---\nname: [deploy]\ndescription: x\n---\n",
        "name must be a single-line value or a | or > block",
    );
}

#[test]
fn duplicate_name() {
    parse_err(
        "---\nname: a\nname: a\ndescription: x\n---\n",
        "duplicate key name",
    );
}

#[test]
fn missing_description() {
    parse_err(
        "---\nname: a\n---\n",
        "SKILL.md front matter has no description",
    );
}

#[test]
fn invalid_name() {
    parse_err(
        "---\nname: Deploy_Tool\ndescription: x\n---\n",
        "invalid skill name: Deploy_Tool",
    );
}

#[test]
fn description_too_long() {
    let long = "a".repeat(1025);
    let text = format!("---\nname: a\ndescription: {long}\n---\n");
    parse_err(&text, "description is longer than 1024 characters");
    let ok = "a".repeat(1024);
    let text = format!("---\nname: a\ndescription: {ok}\n---\n");
    assert_eq!(
        parse_frontmatter(&text),
        Ok(SkillFrontmatter {
            name: "a".to_string(),
            description: ok,
        })
    );
}
