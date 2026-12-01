---
title: "Hackers Target Critical WP Rocket Flaw Allowing Unauthenticated Remote Code Execution"
date: 2026-12-01 00:00:00 +0000
tags: ["cybersecurity", "vulnerability"]
source: "https://thehackernews.com/2026/12/hackers-target-critical-wp-rocket-flaw.html"
description: "Threat actors are actively exploiting a newly patched critical security flaw in the WP Rocket caching plugin for WordPress. The vulnerability, tracked as CVE-2026-125812, is rated 9.8 on the CVSS scoring system"
---

## Summary

Threat actors are actively exploiting a newly patched critical security flaw in the WP Rocket caching plugin for WordPress. The vulnerability, tracked as CVE-2026-125812, is rated 9.8 on the CVSS scoring system

Source: [The Hacker News](https://thehackernews.com/2026/12/hackers-target-critical-wp-rocket-flaw.html)

**CVEs mentioned:** CVE-2026-125812

## Technical details

Threat actors are actively exploiting a newly patched critical security flaw in the WP Rocket caching plugin for WordPress. The vulnerability, tracked as CVE-2026-125812, is rated 9.8 on the CVSS scoring system. It affects all versions of the plugin prior to version 3.24.2, which was released on November 19, 2026.

According to WP Rocket's website, the premium caching plugin is used by more than 5.5 million WordPress sites and over 386,000 customers worldwide. CVE-2026-125812 "lets unauthenticated attackers write and execute PHP code on affected sites," Patchstack researcher Dave Jong said in a report published last week. "It affects WP Rocket versions before 3.24.2 on sites with either LazyLoad for CSS background images or Host Fonts Locally turned on."

At the heart of the problem lies a small script that the plugin runs in visitors' browsers to measure each page and report the results to a public AJAX endpoint and then optimize the page. Because the plugin does not validate the reported URLs strictly enough, an attacker can send a crafted report to make the site download content from an attacker-controlled server and save it as a PHP file for subsequent execution. "Two optimization features can be abused this way: CSS background lazy loading and local hosting of Google Fonts," Patchstack said. "Both are off by default, but both are common on performance-tuned sites." According to the WordPress security company, the first exploitation attempt was recorded on November 25, 2026, at 3:27 p.m. UTC, with the activity directed against WP Rocket's measurement endpoint.

Since then, the activity has escalated into large-scale, automated efforts, with tens of thousands of attempts blocked on November 26, 2026, alone. The activity has originated from the following IP addresses

## Impact

Affected software versions could allow exploitation; real-world impact depends on whether the vulnerable component is exposed, configuration, and how quickly defenders patch or mitigate. Organizations should assess risk in their own environment rather than assuming impact from headlines alone.

## What defenders should do

- Identify affected assets, versions, and internet exposure in your environment.
- Apply vendor patches or mitigations as soon as they are available and validated.
- Restrict exposure (network segmentation, disable unused services) until patched.
- Review logs, EDR, and network telemetry for attempted exploitation.
- Communicate verified findings to stakeholders before taking disruptive action.

## What is unknown

- Confirm CVE details and remediation status for: CVE-2026-125812.
- Full affected version ranges and patch status should be confirmed from the original source/vendor advisory.
- Any attribution, victim scope, or exploitation scale not explicitly stated in the source is unknown.

## Sources

- [The Hacker News](https://thehackernews.com/2026/12/hackers-target-critical-wp-rocket-flaw.html)

Compiled from source material; verify against the original sources before publishing.
