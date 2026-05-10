# 🛡️ Web Application SecOps & WAF Implementation

![Python](https://img.shields.io/badge/Python-3.12-blue?logo=python&logoColor=white)
![Apache](https://img.shields.io/badge/Apache-2.4-D22128?logo=apache&logoColor=white)
![ModSecurity](https://img.shields.io/badge/ModSecurity-WAF-00B259?logo=security&logoColor=white)
![BurpSuite](https://img.shields.io/badge/Burp_Suite-Red_Team-FF6633?logo=portswigger&logoColor=white)

## 📖 Project Overview
This repository contains a full-lifecycle security assessment and defensive remediation of a vulnerable Python/SQLite web application. The project was executed in two distinct phases: 
1. **Red Team:** Mapping and exploiting critical OWASP Top 10 vulnerabilities.
2. **Blue Team:** Designing a Defense-in-Depth architecture using an Apache2 Reverse Proxy, ModSecurity Web Application Firewall (WAF), and secure application-level code patching.

📄 **[Read the Full Technical PDF Report here](docs/FINAL_WAF_Security_Report.pdf)**

---

## 🎯 Phase 1: Exploitation (Red Team)
The following vulnerabilities were successfully exploited in the raw application environment:
* **SQL Injection (SQLi):** Authentication bypass achieved via parameter manipulation (`admin' --`).
* **Path Traversal:** Sensitive OS-level files (`/etc/passwd`) extracted via directory climbing.
* **Broken Access Control (IDOR):** Horizontal privilege escalation to access unauthorized user profiles.
* **CORS Misconfiguration:** Cross-Origin hijacking combined with an external Exploit Server to exfiltrate private API keys.
* **Cross-Site Scripting (XSS):** Reflected JavaScript execution on the application dashboard.
* **Brute Force Automation:** Rate limiting bypassed using Burp Suite Intruder.

---

## 🛡️ Phase 2: Mitigation & Architecture (Blue Team)
To secure the application, a layered defense strategy was implemented.

### 1. Network Perimeter (Reverse Proxy)
The Python application was isolated by binding it strictly to `127.0.0.1`. Apache2 was deployed on Port 80 to act as a reverse proxy, forcing all inbound traffic through the ModSecurity inspection engine.

### 2. ModSecurity WAF Ruleset
Custom regex-based rules (`custom_rules.conf`) were authored to intercept malicious payloads at the edge:
* Strict HTTP header validation (`Origin` and `Referer` enforcement) to block CORS hijacking and automated API tampering.
* IP-based Rate Limiting to neutralize brute-force login attempts (Yielding `429 Too Many Requests`).
* Pattern matching to instantly drop SQLi and Path Traversal sequences.

### 3. Application-Layer Patching (Defense in Depth)
Because WAFs lack backend session context, they cannot natively resolve Logical flaws like IDOR. The `app.py` source code was refactored to implement strict Server-Side Access Control, verifying session ownership against requested data objects.

---

## ⚙️ Environment Setup & Reproduction
*This project is designed to run in a secure, local virtualization environment (e.g., VirtualBox / Kali Linux).*

1. **Start the secure backend:**
   ```bash
   python3 src/app.py

2. **Deploy the WAF configuration:**
Copy the waf-config/ files to your Apache directory (/etc/apache2/sites-available/ and /etc/modsecurity/).

3. **Restart Apache:**
Bash

sudo systemctl restart apache2