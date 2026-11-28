---
title: "Unpatched Cacti zero-day with public PoC gives remote code execution"
date: 2026-11-28
tags: ["cybersecurity"]
source: "https://www.bleepingcomputer.com/news/security/unpatched-cacti-zero-day-with-public-poc-gives-remote-code-execution/"
description: "A zero-day vulnerability in the Cacti network monitoring platform has been publicly disclosed, along with a proof-of-concept exploit that lets unauthenticated attackers execute commands on vulnerable…"
---

## Summary

A zero-day vulnerability in the Cacti network monitoring platform has been publicly disclosed, along with a proof-of-concept exploit that lets unauthenticated attackers execute commands on vulnerable…

## What happened

A zero-day vulnerability in the Cacti network monitoring platform has been publicly disclosed, along with a proof-of-concept exploit that lets unauthenticated attackers execute commands on vulnerable…

Source: [BleepingComputer](https://www.bleepingcomputer.com/news/security/unpatched-cacti-zero-day-with-public-poc-gives-remote-code-execution/)

## Technical details

Update about released security fix added to the end of the article. A zero-day vulnerability in the Cacti network monitoring platform has been publicly disclosed, along with a proof-of-concept exploit that lets unauthenticated attackers execute commands on vulnerable servers. The exploit, dubbed "4HTTP2SHELL" (previously 4HTTP2ROOT), was published on Thanksgiving Day by a cybersecurity researcher known as ek0ms savi0r from the Church of Malware, who demonstrated how the vulnerability can be exploited using just four HTTP requests. Cacti is an open-source network monitoring and graphing tool used to monitor the performance of servers, routers, switches, firewalls, and other network infrastructure. Because the software can store credentials and SNMP passphrases used to access or read data from monitored devices, compromising a Cacti server could potentially give attackers access to other systems on a corporate network. The researcher published a technical write-up, a proof-of-concept (PoC) exploit, and a video demonstrating the attack in a GitHub repository named "Sad Girls 0day Club." "I found a path from a fresh, unauthenticated HTTP session to command execution as the Cacti serve…

## Impact

Potential impact depends on the affected products, exposure, and how quickly defenders validate and remediate.

## What defenders should do

- Identify affected assets and versions in your environment.
- Apply vendor patches or mitigations where available.
- Monitor logs and detections for related indicators or unusual activity.
- Review the original source before taking action.

## Takeaway

Defenders should treat this as a source-backed alert and verify the details against the original reporting. Prioritize confirmation and remediation based on exposure in your own environment.

## Sources

- [BleepingComputer](https://www.bleepingcomputer.com/news/security/unpatched-cacti-zero-day-with-public-poc-gives-remote-code-execution/)

Compiled from source material; reviewed and edited by the author.
