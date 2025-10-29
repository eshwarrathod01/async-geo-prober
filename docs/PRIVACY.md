# Privacy Policy and IP Anonymization

## Overview

The **Async Geo Prober** implements privacy-preserving techniques to protect user data while maintaining the utility of network measurement and geolocation services.

## IP Address Anonymization

### Why IP Anonymization Matters

IP addresses are considered **Personally Identifiable Information (PII)** under various privacy regulations:

1. **GDPR (General Data Protection Regulation)**
   - Scope: European Union
   - Classification: IP addresses are personal data
   - Requirements: Data minimization, purpose limitation, storage limitation
   - Impact: Must obtain consent or have legitimate interest for processing

2. **CCPA (California Consumer Privacy Act)**
   - Scope: California, United States
   - Classification: IP addresses are personal information
   - Requirements: Right to deletion, right to opt-out
   - Impact: Must implement reasonable security measures

3. **Netflix Privacy Standards**
   - Internal policies for data protection
   - Principle of least privilege
   - Data minimization and anonymization

### Anonymization Technique

Our implementation uses **last octet zeroing** for IPv4 addresses:

```
Original IP:    192.168.1.123
Anonymized IP:  192.168.1.0
```

**Benefits:**
- ✅ Preserves /24 network prefix for geolocation
- ✅ Removes host-specific identifier
- ✅ Allows network-level analysis
- ✅ Prevents individual device tracking
- ✅ Enables longer data retention periods

**For IPv6:**
- Zeros out the last 64 bits (interface identifier)
- Preserves the /64 network prefix
- Maintains network-level geolocation capability

### Implementation

```python
def anonymize_ip_address(ip_address: str) -> str:
    """
    Anonymize IP by zeroing out host portion.
    
    IPv4: Last octet (192.168.1.123 -> 192.168.1.0)
    IPv6: Last 64 bits (interface identifier)
    """
    ip_obj = ipaddress.ip_address(ip_address)
    
    if ip_obj.version == 4:
        octets = ip_address.split('.')
        octets[-1] = '0'
        return '.'.join(octets)
    else:  # IPv6
        ip_int = int(ip_obj)
        network_mask = (0xFFFFFFFFFFFFFFFF << 64)
        anonymized_int = ip_int & network_mask
        return str(ipaddress.IPv6Address(anonymized_int))
```

## Data Retention

### Retention Periods

| Data Type | Retention | Justification |
|-----------|-----------|---------------|
| Raw probe results | 30 days | Operational debugging |
| Anonymized aggregated data | 1 year | Long-term analytics |
| API access logs | 90 days | Security auditing |
| Job metadata | 30 days | Operational monitoring |

### Data Minimization

We collect only the minimum data necessary:
- ✅ IP address (anonymized before storage)
- ✅ Latency measurements
- ✅ Probe timestamp
- ✅ Success/failure status
- ❌ No user agent strings
- ❌ No session cookies
- ❌ No cross-site tracking

## User Rights

Under GDPR and CCPA, users have the right to:

1. **Access**: Request what data we have about their IP
2. **Deletion**: Request deletion of their data
3. **Correction**: Request correction of inaccurate data
4. **Portability**: Request data in a machine-readable format
5. **Opt-out**: Opt-out of data collection (CCPA)

## Security Measures

### Data Protection

- **Encryption in Transit**: TLS 1.3 for API communications
- **Encryption at Rest**: AES-256 for stored data
- **Access Control**: Role-based access control (RBAC)
- **Audit Logging**: All data access is logged
- **Secure Deletion**: Cryptographic erasure for deleted data

### Application Security

- **Non-root Containers**: Docker containers run as non-privileged user
- **Input Validation**: All API inputs are validated
- **Rate Limiting**: Prevent abuse and DoS attacks
- **CORS Policy**: Restricted cross-origin access
- **Dependency Scanning**: Regular CVE checks

## Compliance Checklist

- [x] IP addresses are anonymized before long-term storage
- [x] Data retention periods are defined and enforced
- [x] Minimal data collection principle applied
- [x] Encryption in transit and at rest
- [x] Access controls implemented
- [x] Audit logging enabled
- [x] Privacy policy documented
- [x] User rights process defined
- [x] Security measures implemented
- [x] Regular security audits scheduled

## Contact

For privacy-related inquiries:
- **Email**: privacy@netflix.com
- **Data Protection Officer**: dpo@netflix.com

## Updates

This privacy policy was last updated: October 29, 2025

We reserve the right to update this policy. Users will be notified of significant changes.

---

**Note**: This is a demonstration privacy policy for a portfolio project. In a production environment, consult with legal counsel to ensure compliance with applicable regulations.
