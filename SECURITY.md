# Security policy

IPurr is a public preview. Please use non-sensitive data while evaluating it
and retain encrypted backups of any inventory you depend on.

Report vulnerabilities privately using GitHub's Security tab and its private
vulnerability reporting form when enabled. Do not open a public issue that
includes exploitable security details, real customer addresses, credentials,
vaults, encrypted backups, personal file paths or screenshots with sensitive
data. Use synthetic examples to reproduce a problem.

The local vault uses Windows DPAPI. Portable backups use authenticated
encryption with a password-derived key. No application-level encryption
protects data from software running as the unlocked Windows user.
