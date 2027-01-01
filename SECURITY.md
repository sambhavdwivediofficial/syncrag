# Security Policy

## Supported Versions

Security fixes are backported only to the latest minor release within the most recent major version line published on PyPI. Versions outside that window should upgrade before requesting a fix.

| Version | Supported |
| ------- | --------- |
| 1.x.x   | Yes       |
| < 1.0   | No        |

## Reporting a Vulnerability

Please do not report security vulnerabilities through public GitHub issues, discussions, or pull requests.

Use GitHub's private vulnerability reporting feature on this repository instead: open the [`Security`](https://github.com/sambhavdwivediofficial/syncrag/security) tab on the repository page and select **Report a vulnerability**. This opens a private advisory visible only to the maintainer and the reporter until a fix is ready.

When reporting, please include as much of the following as you can:

- A description of the vulnerability and its potential impact.
- The component affected (Rust core, Python API, CLI, a specific embedding provider or vector store adapter).
- Steps to reproduce the issue, ideally with a minimal example.
- The affected version(s) of syncrag, and the operating system and Python version in use.
- Any known mitigation or workaround, if one exists.

## Response Process

1. **Acknowledgment.** Reports are acknowledged as soon as possible after they are received.
2. **Triage.** The report is reproduced and its severity assessed. Further detail may be requested at this stage.
3. **Fix.** A fix is prepared and validated against the existing test suite plus a regression test for the specific issue.
4. **Release.** The fix is shipped in a new release, and the security advisory is published once the fix is available, so users are not left exposed between disclosure and patch.

Credit is given to the reporter in the advisory and release notes unless anonymity is requested.

## Disclosure Policy

This project follows coordinated disclosure: please allow a fix to be released before disclosing a vulnerability publicly. If a report has received no acknowledgment after a reasonable period, following up through the same private channel is appropriate before considering any other disclosure route.

## Scope

This policy covers the `syncrag` package as published on PyPI and the source in this repository. Vulnerabilities in third-party dependencies should generally be reported upstream as well; if a dependency vulnerability affects syncrag directly (for example, through a bundled native library), please report it here too so a compatible fix can be tracked.
