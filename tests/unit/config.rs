// SPDX-License-Identifier: MIT
use super::{valid_key, valid_name};

#[test]
fn validates_stack_and_environment_names() {
    for name in ["web", "my-stack", "stack_2", "stack.example"] {
        assert!(valid_name(name));
    }
    for name in ["", "-option", "with space", "a/b", "a\0b"] {
        assert!(!valid_name(name));
    }
    assert!(valid_key("EXAMPLE_VALUE"));
    for key in ["", "A=B", "A\0B"] {
        assert!(!valid_key(key));
    }
}
