use std::fs;
use std::os::unix::fs::PermissionsExt;
use std::path::PathBuf;
use std::process::{Command, Output};
use std::sync::atomic::{AtomicUsize, Ordering};

static NEXT: AtomicUsize = AtomicUsize::new(0);

struct Fixture {
    root: PathBuf,
    config: PathBuf,
}

impl Fixture {
    fn new() -> Self {
        let root = std::env::temp_dir().join(format!(
            "swarm-mgr-test-{}-{}",
            std::process::id(),
            NEXT.fetch_add(1, Ordering::Relaxed)
        ));
        fs::create_dir(&root).unwrap();
        let config = root.join("example.toml");
        let compose = root.join("compose.yml");
        fs::write(&compose, "services: {}\n").unwrap();
        fs::write(
            &config,
            format!(
                "stack_order = ['zeta', 'alpha']\n[hooks]\n\
                [stacks.zeta]\nhost='example.com'\ncompose='{}'\n\
                [stacks.alpha]\nhost='example.com'\ncompose='{}'\n",
                compose.display(),
                compose.display()
            ),
        )
        .unwrap();
        for name in ["docker", "age", "ssh"] {
            let file = root.join(name);
            fs::write(&file, "#!/bin/sh\nexit 99\n").unwrap();
            fs::set_permissions(&file, fs::Permissions::from_mode(0o755))
                .unwrap();
        }
        Self { root, config }
    }

    fn run(&self, args: &[&str]) -> Output {
        Command::new(env!("CARGO_BIN_EXE_swarm_mgr"))
            .env("PATH", &self.root)
            .env_remove("SWARM_MGR_CONFIG")
            .arg("-c")
            .arg(&self.config)
            .args(args)
            .output()
            .unwrap()
    }
}

impl Drop for Fixture {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.root);
    }
}

#[test]
fn help_and_version() {
    let fixture = Fixture::new();
    let help = fixture.run(&["--help"]);
    assert!(help.status.success());
    let text = String::from_utf8(help.stdout).unwrap();
    assert!(text.find("  alpha").unwrap() < text.find("  zeta").unwrap());
    let version = fixture.run(&["-V"]);
    assert!(version.status.success());
    assert_eq!(
        String::from_utf8(version.stdout).unwrap().trim(),
        concat!("swarm_mgr ", env!("CARGO_PKG_VERSION"))
    );
    fs::remove_file(&fixture.config).unwrap();
    assert!(fixture.run(&["-h"]).status.success());
}

#[test]
fn offline_order_and_validation() {
    let fixture = Fixture::new();
    assert!(fixture.run(&["--validate-config"]).status.success());
    for (flag, first, second) in
        [("-d", "zeta", "alpha"), ("-r", "alpha", "zeta")]
    {
        let result = fixture.run(&[flag, "all", "--dry-run"]);
        assert!(result.status.success());
        let text = String::from_utf8(result.stdout).unwrap();
        assert!(
            text.find(&format!("Stack: {first}")).unwrap()
                < text.find(&format!("Stack: {second}")).unwrap()
        );
    }
    assert!(!fixture.run(&["-d", "missing", "--dry-run"]).status.success());
    assert!(!fixture.run(&["-d", "all", "-r", "all"]).status.success());
    assert!(!fixture.run(&["-l", "--dry-run"]).status.success());
    let config = fs::read_to_string(&fixture.config).unwrap();
    fs::write(
        &fixture.config,
        config.replace("'zeta', 'alpha'", "'zeta', 'alpha', 'alpha'"),
    )
    .unwrap();
    assert!(!fixture.run(&["--validate-config"]).status.success());
}

#[test]
fn live_mock_failure_stops_bulk() {
    let fixture = Fixture::new();
    fs::write(
        fixture.root.join("docker"),
        concat!(
            "#!/bin/sh\n",
            "if [ \"$1\" = info ]; then echo true; exit 0; fi\n",
            "if [ \"$1 $2\" = 'stack rm' ]; then exit 1; fi\n",
            "exit 99\n"
        ),
    )
    .unwrap();
    let result = fixture.run(&["-d", "all"]);
    assert!(!result.status.success());
    let text = String::from_utf8(result.stderr).unwrap();
    assert!(text.contains("0 succeeded, 1 failed, 1 not attempted"));
}

#[test]
fn mock_deployment_and_secrets_override() {
    let fixture = Fixture::new();
    let log = fixture.root.join("calls.log");
    let encrypted = fixture.root.join("override.age");
    let identity = fixture.root.join("override.agekey");
    fs::write(&encrypted, "synthetic").unwrap();
    fs::write(&identity, "synthetic").unwrap();
    fs::write(
        &fixture.config,
        format!(
            "[secrets]\nage_file='missing.age'\nidentity_dir='unused'\n\
        identity_suffix='.agekey'\n[stacks.demo]\nhost='example.com'\n\
        compose='{}'\nsecrets=['EXAMPLE_VALUE']\nsecret_file='other.age'\n\
        post_deploy=['notify']\n[stacks.demo.env]\nEXAMPLE_VALUE='fallback'\n\
        [hooks.notify]\nhost='example.com'\ncommand='example-command'\n",
            fixture.root.join("compose.yml").display()
        ),
    )
    .unwrap();
    let mock = [
        (
            "docker",
            concat!(
                "#!/bin/sh\n",
                "printf '%s\\n' \"$*\" >> \"$MOCK_LOG\"\n",
                "case \"$1 $2\" in\n",
                "'info --format') echo true;;\n",
                "'stack rm'|'stack ls'|'network ls') :;;\n",
                "'stack deploy') [ \"$EXAMPLE_VALUE\" = synthetic-value ] || exit 8;;\n",
                "*) exit 99;;\nesac\n"
            ),
        ),
        (
            "age",
            concat!(
                "#!/bin/sh\n",
                "[ \"$1\" = --decrypt ] && [ \"$2\" = -i ] || exit 9\n",
                "[ \"$3\" = \"$MOCK_IDENTITY\" ] || exit 9\n",
                "[ \"$4\" = \"$MOCK_AGE\" ] || exit 9\n",
                "printf '%s\\n' age >> \"$MOCK_LOG\"\n",
                "printf '%s\\n' 'export EXAMPLE_VALUE=\"synthetic-value\"'\n"
            ),
        ),
        (
            "ssh",
            concat!(
                "#!/bin/sh\n",
                "[ \"$1\" = example.com ] || exit 7\n",
                "[ \"$2\" = example-command ] || exit 7\n",
                "printf '%s\\n' ssh >> \"$MOCK_LOG\"\n"
            ),
        ),
    ];
    for (name, script) in mock {
        fs::write(fixture.root.join(name), script).unwrap();
    }
    let result = Command::new(env!("CARGO_BIN_EXE_swarm_mgr"))
        .env("PATH", &fixture.root)
        .env("MOCK_LOG", &log)
        .env("MOCK_AGE", &encrypted)
        .env("MOCK_IDENTITY", &identity)
        .arg("-c")
        .arg(&fixture.config)
        .args(["-d", "demo", "--secrets-file"])
        .arg(&encrypted)
        .arg("--identity-file")
        .arg(&identity)
        .output()
        .unwrap();
    assert!(result.status.success(), "{:?}", result.stderr);
    let calls = fs::read_to_string(&log).unwrap();
    assert!(calls.find("age\n").unwrap() < calls.find("stack rm").unwrap());
    assert!(
        calls.find("stack rm").unwrap() < calls.find("network ls").unwrap()
    );
    assert!(
        calls.find("network ls").unwrap() < calls.find("stack deploy").unwrap()
    );
    assert!(calls.find("stack deploy").unwrap() < calls.find("ssh\n").unwrap());
    assert!(
        !String::from_utf8_lossy(&result.stdout).contains("synthetic-value")
    );
    assert!(
        !String::from_utf8_lossy(&result.stderr).contains("synthetic-value")
    );
    fs::remove_file(&log).unwrap();
    let preview = fixture.run(&["-d", "demo", "--dry-run"]);
    assert!(preview.status.success());
    assert!(!log.exists());
}

#[test]
fn configuration_references_and_fallback() {
    let fixture = Fixture::new();
    let original = fs::read_to_string(&fixture.config).unwrap();
    let fallback = original.replace("stack_order = ['zeta', 'alpha']\n", "");
    fs::write(&fixture.config, &fallback).unwrap();
    let result = fixture.run(&["-d", "all", "--dry-run"]);
    assert!(result.status.success());
    let text = String::from_utf8(result.stdout).unwrap();
    assert!(
        text.find("Stack: alpha").unwrap() < text.find("Stack: zeta").unwrap()
    );
    for bad in [
        original.replace("'zeta', 'alpha'", "'missing', 'alpha'"),
        original.replace("'zeta', 'alpha'", "'alpha'"),
        format!("{original}post_deploy=['missing']\n"),
        format!("{original}unsupported=true\n"),
    ] {
        fs::write(&fixture.config, bad).unwrap();
        assert!(!fixture.run(&["--validate-config"]).status.success());
    }
}
