---
title: "Microsoft Issues Emergency Patch for Another Actively Exploited IIS RCE Vulnerability"
date: 2026-12-11 00:00:00 +0000
tags: ["cybersecurity", "vulnerability"]
source: "https://thehackernews.com/2026/12/microsoft-releases-emergency-patch-for.html"
description: "Microsoft has released an out-of-band security update for a critical vulnerability affecting Internet Information Services (IIS) that has been exploited in the wild."
---

Source: [The Hacker News](https://thehackernews.com/2026/12/microsoft-releases-emergency-patch-for.html)

**CVEs mentioned:** CVE-2026-105519, CVE-2026-142748

## Technical details

Microsoft has released an out-of-band security update for a critical vulnerability affecting Internet Information Services (IIS) that has been exploited in the wild. The vulnerability, CVE-2026-105519 (CVSS score: 8.1), is a case of remote code execution arising from improper resolution of path equivalence. "Successful exploitation requires an affected application to use ASP.NET Forms authentication and configuration-based access restrictions on a protected endpoint," Microsoft said in an advisory.

"These administrator-controlled settings are not present in every deployment." The Windows makers said an unauthenticated attacker could exploit this vulnerability without user interaction by sending a specially crafted network request to an affected IIS application. This, in turn, could result in the following impacts based on the application's configuration -

- Bypass application access restrictions
- Expose sensitive information
- Provide access to protected functionality
- Cause a denial-of-service, or
- Allow remote code execution

Microsoft has credited two of its own staffers, Kyle Huang and Yizhou Feng, along with Yangzheng Li, for discovering and reporting the flaw. The update is available for applicable supported versions of Windows and Windows Server. "We're aware of active exploitation and strongly recommend that customers install the update as soon as possible and complete any required restarts," Microsoft said.

## Impact

Affected software versions could allow exploitation; real-world impact depends on whether the vulnerable component is exposed, configuration, and how quickly defenders patch or mitigate. Organizations should assess risk in their own environment rather than assuming impact from headlines alone.

## Sources

- [The Hacker News](https://thehackernews.com/2026/12/microsoft-releases-emergency-patch-for.html)

Compiled from source material; verify against the original sources before publishing.
