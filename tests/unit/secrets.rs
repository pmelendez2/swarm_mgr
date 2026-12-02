// SPDX-License-Identifier: MIT
use super::parse_secrets;

#[test]
fn parses_plaintext_without_shell_evaluation() {
    let parsed = parse_secrets(concat!(
        "# Synthetic fixture\n\n",
        "export FIRST=\"hello world\"\n",
        "SECOND='literal $VALUE'\n",
        "THIRD=a=b\n",
        "INVALID\n",
        "=ignored\n",
        "EMPTY=\n",
    ));
    assert_eq!(parsed["FIRST"], "hello world");
    assert_eq!(parsed["SECOND"], "literal $VALUE");
    assert_eq!(parsed["THIRD"], "a=b");
    assert_eq!(parsed["EMPTY"], "");
    assert_eq!(parsed.len(), 4);
}
