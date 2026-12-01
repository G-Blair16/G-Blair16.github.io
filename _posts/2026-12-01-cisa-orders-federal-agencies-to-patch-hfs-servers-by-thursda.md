---
title: "CISA orders federal agencies to patch HFS servers by Thursday"
date: 2026-12-01 00:00:00 +0000
tags: ["cybersecurity", "vulnerability"]
source: "https://www.bleepingcomputer.com/news/security/cisa-orders-feds-to-patch-critical-hfs-flaw-exploited-in-attacks-by-thursday/"
description: "The US Cybersecurity and Infrastructure Security Agency (CISA) ordered government agencies on Monday to patch a critical Rejetto HFS (HTTP File Server) flaw that hackers are exploiting in the wild."
---

Source: [BleepingComputer](https://www.bleepingcomputer.com/news/security/cisa-orders-feds-to-patch-critical-hfs-flaw-exploited-in-attacks-by-thursday/)

**CVEs mentioned:** CVE-2026-61500

## Technical details

The US Cybersecurity and Infrastructure Security Agency (CISA) ordered government agencies on Monday to patch a critical Rejetto HFS (HTTP File Server) flaw that hackers are exploiting in the wild. Rejetto HFS is a free and open-source web file server used for self-hosted file sharing on Windows, Linux, and macOS. Tracked as CVE-2026-61500, this remote code execution vulnerability stems from a weak signing key that lets unauthenticated attackers forge administrator session cookies and gain full admin access on unpatched HFS servers.

"Rejetto HFS 3.0.0 through 3.2.0 derives its session-cookie signing key from the non-cryptographic Math.random() generator and discloses outputs of the same generator to unauthenticated clients during login," NIST's NVD advisory explains. "A remote attacker can collect a small number of login responses, reconstruct the generator's state, recover the signing key, and forge a valid administrator session cookie, leading to full administrative access and remote code execution via the server_code configuration feature." CISA flagged CVE-2026-61500 as actively exploited and added it to its Known Exploited Vulnerabilities (KEV) Catalog on Monday, ordering Federal Civilian Executive Branch (FCEB) agencies to secure their servers by Thursday, December 3, as mandated by Binding Operational Directive (BOD) 26-04. While BOD 26-04 targets only federal agencies, CISA has urged all security teams, including those in the private sector, to patch this flaw to defend their networks against ongoing attacks.

## Impact

Affected software versions could allow exploitation; real-world impact depends on whether the vulnerable component is exposed, configuration, and how quickly defenders patch or mitigate. Organizations should assess risk in their own environment rather than assuming impact from headlines alone.

## Sources

- [BleepingComputer](https://www.bleepingcomputer.com/news/security/cisa-orders-feds-to-patch-critical-hfs-flaw-exploited-in-attacks-by-thursday/)

Compiled from source material; verify against the original sources before publishing.
