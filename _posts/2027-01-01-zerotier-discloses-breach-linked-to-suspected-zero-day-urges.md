---
title: "ZeroTier Discloses Breach Linked to Suspected Zero-Day, Urges Users to Recreate Networks"
date: 2027-01-01 00:00:00 +0000
tags: ["cybersecurity", "vulnerability", "breach"]
source: "https://thehackernews.com/2026/12/zerotier-discloses-breach-linked-to.html"
description: "ZeroTier has disclosed details of a breach that involved unauthorized access to its systems by leveraging a suspected zero-day vulnerability in its Legacy Central platform."
---

Source: [The Hacker News](https://thehackernews.com/2026/12/zerotier-discloses-breach-linked-to.html)

**CVEs mentioned:** None explicitly identified in extracted source text.

## Technical details

ZeroTier has disclosed details of a breach that involved unauthorized access to its systems by leveraging a suspected zero-day vulnerability in its Legacy Central platform. According to the virtual networking solutions provider, the incident occurred between December 18 and 22, 2026, and targeted its internal network, databases and limited billing data, and potentially code repositories. In response to the breach, ZeroTier has rotated all credentials and security keys, patched the vulnerability, deployed new servers, and increased security monitoring.

It did not disclose the nature of the flaw. Over the course of the investigation, the company said it determined the attackers could have accessed ZeroTier-hosted controller keys, which they could weaponize to modify user network configurations, including adding unauthorized devices to a user's ZeroTier network. "We cannot confirm whether these keys were accessed and we have no evidence of this occurring," ZeroTier said in an update posted this week.

"We are monitoring for indicators of this activity." ZeroTier also confirmed that the below products and services are not affected -

- ZeroTier-hosted root servers
- Self-hosted controllers
- ZeroTier One software and protocol
- ZeroTier Quantum
- Encrypted traffic that passes through ZeroTier networks

Out of an abundance of caution, the company is urging customers to perform the following steps -

- Recreate ZeroTier networks and migrate all devices.
- Reset the current ZeroTier multi-factor authentication (MFA) setup and enroll again.
- Monitor accounts for unexpected activity and audit for unrecognized devices, administrators, or network settings.

## Impact

Personal or sensitive data may have been exposed; impact depends on what was taken and who was affected, with possible identity-fraud, privacy, and regulatory consequences. Organizations should assess risk in their own environment rather than assuming impact from headlines alone.

## Sources

- [The Hacker News](https://thehackernews.com/2026/12/zerotier-discloses-breach-linked-to.html)

Compiled from source material; verify against the original sources before publishing.
