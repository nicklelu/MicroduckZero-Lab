# Security and privacy

Run the lab only on the loopback interface. The local development servers have no user authentication. Do not expose them through port forwarding or a public tunnel.

- Replay downloads the pinned assets on first use. Custom voice compiles source from reviewed manifests. Inspect changes to the pinned hashes and code before running unfamiliar copies.
- Archived inputs, scripts and results persist. Inspect them before creating a public contribution. If a credential is exposed, revoke it promptly. Do not try to repair the ledger by editing sealed files.
- Use the [Runtime installer](runtime/README.md) only with authorized SSH access, a verified host identity and trusted release files. A SHA-256 match detects corruption relative to a trusted hash. It does not authenticate the publisher. Never share SSH keys, setup codes or signing material.
- Stock mode calls the local Pollen API with the owner’s existing permissions. Review the installed skill and configured duration before trying it. Ending an SSH session does not cancel the daemon’s active skill. Never expose the socket through the lab.
- Restrict the optional daemon socket and its parent directory to trusted local operators. Anyone with socket access can request an approved motion. Never forward it or expose it to the web lab. Keep live actions disabled on unqualified hardware. A remote terminal is unsuitable for emergency stopping.
- No hardware safety guarantees are provided. [Read the hardware limits](OWNERS.md#what-is-missing-on-hardware).

For a suspected vulnerability, use **Security → Report a vulnerability** on the repository if available. Otherwise contact a maintainer privately using the contact details on their GitHub profile. If neither option is available, open an issue asking for a private reporting channel without disclosing the vulnerability. Include the revision, affected mode and a minimal synthetic example in the private report.
