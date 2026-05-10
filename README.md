```markdown
<div align="center">

# 🛡️  Web Application SecOps & WAF Implementation

**A Full-Lifecycle Vulnerability Assessment, WAF Implementation, and Secure Code Remediation Project.**

[![Python](https://img.shields.io/badge/Python-3.12-blue?style=for-the-badge&logo=python&logoColor=white)](https://python.org)
[![Apache](https://img.shields.io/badge/Apache-2.4-D22128?style=for-the-badge&logo=apache&logoColor=white)](https://httpd.apache.org/)
[![ModSecurity](https://img.shields.io/badge/ModSecurity-WAF-00B259?style=for-the-badge&logo=security&logoColor=white)](https://github.com/SpiderLabs/ModSecurity)
[![BurpSuite](https://img.shields.io/badge/Burp_Suite-Red_Team-FF6633?style=for-the-badge&logo=portswigger&logoColor=white)](https://portswigger.net/burp)
[![OWASP](https://img.shields.io/badge/OWASP-Top_10-black?style=for-the-badge&logo=owasp&logoColor=white)](https://owasp.org/)

📖 **[Read the Comprehensive Executive PDF Report Here](docs/Team_WAF_Security_Report.pdf)**

</div>

---

## 📋 Table of Contents
- [Project Context](#-project-context)
- [Executive Summary](#-executive-summary)
- [Phase 1: Red Team Operations (Exploitation)](#-phase-1-red-team-operations-exploitation)
- [Phase 2: Blue Team Operations (Mitigation)](#-phase-2-blue-team-operations-mitigation)
- [Architectural Troubleshooting](#-architectural-troubleshooting)
- [Step-by-Step Reproduction Guide](#-step-by-step-reproduction-guide)
- [Disclaimer](#-disclaimer)

---

## 🏛 Project Context

This capstone project was executed in a strictly isolated virtualization environment (Kali Linux attacker node / Ubuntu Server target node).

| Field | Details |
| :--- | :--- |
| **Course** | Proactive Computer Security |
| **Instructors** | Dr. Maged Abdelaty, Eng. Eman, Eng. Marawan |
| **Target Application** | "Student Portal v8" (Python / HTTP.server / SQLite) |
| **Security Engineering Team** | Ziad Mahmoud Abdelgwad (2205021)<br>Abdallah Mohammed Hejazi (2205228)<br>Mohamed Hany Khattab (2205053)<br>Amina Ahmed Ferra (2205225)<br>Maryam Waheed Zamel (2205154)<br>Hanin Mohamed Hamouda (2205232)<br>Mayssoune Hussein Elmasry (2205251) |

---

## 🚀 Executive Summary

This repository demonstrates a complete **Defense-in-Depth** security lifecycle. First, we conducted a rigorous Red Team penetration test against a custom Python application, successfully exploiting six critical OWASP Top 10 vulnerabilities. Following the breach, we transitioned to Blue Team operations, re-architecting the network perimeter to hide the application behind an Apache2 Reverse Proxy. We then deployed the ModSecurity Web Application Firewall (WAF) with custom regex-based rules and patched the underlying Python source code to achieve a fully hardened infrastructure.

---

## ⚔️ Phase 1: Red Team Operations (Exploitation)

The following vulnerabilities were successfully mapped and exploited before mitigation:

| Vulnerability | OWASP Category | Attack Vector & Impact |
| :--- | :--- | :--- |
| **SQL Injection (SQLi)** | A03:2021-Injection | Bypassed authentication by injecting `admin' --` into the login query, granting root access. |
| **Path Traversal** | A01:2021-Broken Access Control | Escaped the web directory via `/download?file=../../` to read sensitive OS files like `/etc/passwd`. |
| **IDOR / API Tampering** | A01:2021-Broken Access Control | Manipulated the `?id=` parameter in Burp Suite to access unauthorized private student and admin records. |
| **Cross-Site Scripting (XSS)** | A03:2021-Injection | Injected `<script>` payloads into the dashboard search, achieving reflected DOM execution. |
| **CORS Hijacking** | A05:2021-Security Misconfiguration | Exploited wildcard origins to host a malicious JavaScript fetch payload, exfiltrating Admin API keys to an external server. |
| **Brute Force** | A07:2021-Identification & Auth Failures | Leveraged Burp Suite Intruder to bypass rate limits and automate high-velocity password guessing. |

---

## 🛡️ Phase 2: Blue Team Operations (Mitigation)

### 1. Perimeter Re-architecture (Reverse Proxy)
To prevent attackers from bypassing the firewall, the vulnerable Python application was unbound from the public interface (`0.0.0.0:3000`) and restricted to loopback (`127.0.0.1:3000`). Apache2 was deployed on Port 80 to catch, inspect, and route all inbound traffic.

### 2. ModSecurity WAF Implementation
We engineered a custom `custom_rules.conf` file to intercept malicious payloads at the network edge:

```apache
# [Snippet] Core Defense Ruleset
# ---------------------------------------------------------
# Block SQLi Patterns
SecRule ARGS:username "@rx (?i)(?:'|--|union|select)" "id:1001,phase:2,deny,status:403,msg:'SQLi Blocked'"

# Block Path Traversal
SecRule ARGS:file "@rx (?i)(?:\.\./|\.\.\\|/etc/passwd)" "id:1003,phase:2,deny,status:403,msg:'Traversal Blocked'"

# IP-Based Rate Limiting (Anti-Brute Force -> 429 Too Many Requests)
SecAction "id:1004,phase:1,pass,nolog,initcol:ip=%{REMOTE_ADDR}"
SecRule REQUEST_URI "@streq /login" "chain,id:1005,phase:2,deny,status:429,msg:'Brute Force Blocked'"
SecRule REQUEST_METHOD "@streq POST" "chain"
SecRule IP:login_burst "@ge 5" ""
SecRule REQUEST_URI "@streq /login" "id:1006,phase:2,pass,nolog,setvar:ip.login_burst=+1,expirevar:ip.login_burst=60"

```

### 3. Application-Layer Patching (Secure Code)

Because WAFs lack backend session context, they cannot natively resolve Logical flaws like IDOR. The `app.py` source code was refactored to implement strict **Server-Side Access Control**:

```python
# THE BLUE TEAM FIX: Session-to-ID Validation
if str(user["id"]) != str(requested_id) and user["role"] != "admin":
    self.send_json({"error": "Unauthorized Access. IDOR Blocked at Application Layer."}, 403)
    return

```

---

## 🔧 Architectural Troubleshooting

---

## 💻 Step-by-Step Reproduction Guide

To deploy this environment locally on an Ubuntu Server (24.04 LTS):

### Step 1: Install Dependencies

```bash
sudo apt update
sudo apt install apache2 libapache2-mod-security2 python3

```

### Step 2: Configure the Application

```bash
# Clone the repository
git clone [https://github.com/YOUR_USERNAME/StudentPortal-SecOps-WAF.git](https://github.com/YOUR_USERNAME/StudentPortal-SecOps-WAF.git)
cd StudentPortal-SecOps-WAF

# Start the secure backend application on loopback (Port 3000)
python3 src/app.py &

```

### Step 3: Configure Apache & ModSecurity

```bash
# Enable proxy modules
sudo a2enmod proxy proxy_http security2

# Move configuration files into place
sudo cp waf-config/000-default.conf /etc/apache2/sites-available/
sudo cp waf-config/custom_rules.conf /etc/modsecurity/

# Restart the Edge Firewall
sudo systemctl restart apache2

```

### Step 4: Verify Defenses

Navigate to `http://localhost` (or your server's IP) and attempt the payloads listed in Phase 1. Check the audit logs to view real-time WAF interceptions:

```bash
sudo tail -f /var/log/apache2/error.log | grep ModSecurity

```

---

## ⚠️ Disclaimer

**Educational Purposes Only.** This repository contains functional exploit payloads and deliberately vulnerable code designed strictly for academic research, penetration testing practice, and defensive engineering. Do not deploy the vulnerable configurations of this application on public-facing networks.

```

```
