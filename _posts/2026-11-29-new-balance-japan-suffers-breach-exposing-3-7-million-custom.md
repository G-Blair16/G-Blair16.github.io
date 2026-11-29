---
title: "New Balance Japan suffers breach exposing 3.7 million customer records"
date: 2026-11-29
tags: ["cybersecurity", "breach", "phishing"]
source: "https://www.bleepingcomputer.com/news/security/new-balance-japan-suffers-breach-exposing-37-million-customer-records/"
description: "New Balance Japan has announced it suffered a third-party data breach that exposed 3.74 million customer records from its online store. [...]"
---

## Summary

New Balance Japan has announced it suffered a third-party data breach that exposed 3.74 million customer records from its online store. [...]

**CVEs mentioned:** None explicitly identified in extracted source text.

## What happened

New Balance Japan has announced it suffered a third-party data breach that exposed 3.74 million customer records from its online store. [...]

Source: [BleepingComputer](https://www.bleepingcomputer.com/news/security/new-balance-japan-suffers-breach-exposing-37-million-customer-records/)

## Technical details

New Balance Japan suffered a third-party data breach that exposed 3.74 million customer records from its online store. The company said the compromise came from a breach at KARTE, a customer analytics and marketing platform from Japanese software company PLAID, used by New Balance Japan. New Balance Japan is a subsidiary of Boston-based athletic footwear and apparel firm New Balance, a company with reported global annual sales of more $9.2 billion. “PLAID, Inc., one of our service providers, informed us that a third party had gained unauthorized access to its KARTE service,” New Balance Japan said in a statement. “A subsequent investigation found that some of the customer information we had shared with the service was affected.” The exposed data types include information that customers and registered members entered on the official online store of New Balance Japan: - Customer numbers - Gender - Dates of birth - Purchased product names - 120,000 hashed email addresses The company says the exposed information does not include full names, phone numbers, credit card information, or account passwords. Regarding the hashed email addresses, New Balance says those cannot be decrypted, but did not share the hashing method used to protect them. New Balance said it would email affected customers directly and reminded them that it never asks for bank account information, credit card details, PINs, verification codes, passwords, or similar information by phone, email, SMS, or other communication means. The firm advised customers to watch for suspicious communications impersonating New Balance, avoid clicking links or opening email attachments, and report any cases of impersonation to its customer support. KARTE breach exposed millions The KARTE breach impacts 570 companies in Japa…

## Impact

Potential impact depends on affected products, configuration, exposure, and how quickly defenders validate and remediate. Organizations should assess risk in their own environment rather than assuming impact from headlines alone.

## What defenders should do

- Identify affected assets, versions, and internet exposure in your environment.
- Apply vendor patches or mitigations as soon as they are available and validated.
- Review logs, EDR, email, and network telemetry for related suspicious activity.
- Increase monitoring around affected systems and enforce least privilege where possible.
- Communicate verified findings to stakeholders before taking disruptive action.

## What is unknown

- Full affected version ranges and patch status should be confirmed from the original source/vendor advisory.
- Any attribution, victim scope, or exploitation scale not explicitly stated in the source is unknown.

## Takeaway

Defenders should treat this as a source-backed alert and verify the details against the original reporting. Prioritize confirmation and remediation based on exposure and business risk in your own environment.

## Sources

- [BleepingComputer](https://www.bleepingcomputer.com/news/security/new-balance-japan-suffers-breach-exposing-37-million-customer-records/)

Compiled from source material; reviewed and edited by the author.
