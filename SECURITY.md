# Security Policy

## Supported Versions

We release patches for security vulnerabilities for the following versions:

| Version | Supported          |
| ------- | ------------------ |
| 1.0.x   | :white_check_mark: |
| < 1.0   | :x:                |

## Reporting a Vulnerability

We take security vulnerabilities seriously. If you discover a security issue, please follow these steps:

### 1. **Do Not** Open a Public Issue

Please do not open a GitHub issue for security vulnerabilities as it could expose the vulnerability before it's fixed.

### 2. Report Privately

Send an email to: **[your-security-email@example.com]**

Include:
- Description of the vulnerability
- Steps to reproduce
- Potential impact
- Suggested fix (if any)

### 3. Response Timeline

- **Initial Response**: Within 48 hours
- **Status Update**: Within 7 days
- **Fix Timeline**: Depends on severity
  - Critical: 1-7 days
  - High: 7-14 days
  - Medium: 14-30 days
  - Low: 30+ days

### 4. Disclosure Process

1. We confirm the vulnerability
2. We develop and test a fix
3. We release a security patch
4. We publish a security advisory
5. Public disclosure after fix is available

## Security Best Practices

### For Users

#### 1. Protect Redis Credentials

**Never hardcode passwords:**
```bash
# ❌ BAD
python3 migrator.py --export --password mypassword

# ✅ GOOD
export REDIS_PASSWORD=mypassword
python3 migrator.py --export
```

#### 2. Use TLS for Production

Always enable TLS when connecting to production Redis:
```bash
python3 migrator.py --export \
  --host prod-redis.example.com \
  --ssl \
  --ssl-ca-certs /path/to/ca.pem \
  --password "$REDIS_PASSWORD"
```

#### 3. Secure Snapshot Files

Snapshot files contain your Redis data in plain text (hex-encoded):

```bash
# Set restrictive permissions
chmod 600 snap/*.db

# Encrypt snapshots for storage
gpg --symmetric --cipher-algo AES256 snap/snapshot_*.db

# Delete unencrypted snapshots
shred -u snap/snapshot_*.db
```

#### 4. Use Separate Databases for Testing

Never test on production databases:
```bash
# Use db 1 for testing, db 0 for production
python3 migrator.py --import --db 1 --dry-run
```

#### 5. Avoid Exposing Logs

Log files may contain sensitive information:
```bash
# Restrict log access
chmod 600 logs/*.log

# Clean logs after debugging
rm -rf logs/*.log
```

#### 6. Review Before Import

**CRITICAL**: Import executes FLUSHDB which deletes all data:
```bash
# Always dry-run first
python3 migrator.py --import --dry-run

# Backup target before import
redis-cli SAVE
cp /var/lib/redis/dump.rdb /backup/dump.rdb.backup
```

#### 7. Network Security

```bash
# Use SSH tunnel for remote Redis
ssh -L 6379:localhost:6379 user@redis-server

# Then connect to localhost
python3 migrator.py --export --host localhost --port 6379
```

#### 8. Principle of Least Privilege

Create a Redis user with minimal permissions:
```bash
# Redis 6+ ACL
redis-cli ACL SETUSER migrator on >password ~* +dump +restore +scan +dbsize +ping
```

### For Developers

#### 1. Input Validation

All user inputs are validated:
- Host/port are validated before connection
- Snapshot files are checked for existence and readability
- JSON lines are validated before processing

#### 2. Dependency Security

Keep dependencies updated:
```bash
# Check for vulnerabilities
pip install safety
safety check

# Update dependencies
pip install --upgrade redis tqdm
```

#### 3. Code Review

All changes require:
- Code review by maintainer
- Security consideration in PR description
- No hardcoded credentials or secrets

#### 4. Secrets Management

**Never commit:**
- Passwords or API keys
- TLS certificates or private keys
- Snapshot files with real data
- Log files

Add to .gitignore:
```gitignore
*.pem
*.key
*.crt
*.cert
snap/*.db
logs/*.log
.env
```

## Known Security Considerations

### 1. FLUSHDB Risk

**Issue**: Import operation executes FLUSHDB, deleting all existing data.

**Mitigation**:
- Clear warning in console output: `⚠️  Clearing existing Redis data before import (FLUSHDB)`
- Documentation emphasizes backup requirement
- Dry-run mode available for testing

**User Responsibility**: Always backup before import.

### 2. Snapshot File Security

**Issue**: Snapshot files contain unencrypted Redis data in hex-encoded format.

**Mitigation**:
- Documentation recommends encryption
- .gitignore excludes snapshot files
- File permissions recommendations provided

**User Responsibility**: Encrypt snapshots for storage/transfer.

### 3. Password in Process List

**Issue**: Passwords in command-line arguments may appear in process listings.

**Mitigation**:
- Environment variable support (REDIS_PASSWORD)
- Documentation recommends env vars over CLI args

**User Responsibility**: Use environment variables for passwords.

### 4. Man-in-the-Middle Attacks

**Issue**: Unencrypted connections vulnerable to interception.

**Mitigation**:
- TLS support with certificate validation
- Documentation emphasizes TLS for production

**User Responsibility**: Enable TLS for production use.

### 5. Denial of Service

**Issue**: Large datasets could consume excessive memory.

**Mitigation**:
- Streaming approach (not loading all data into memory)
- Configurable batch sizes
- Socket timeouts to prevent hanging

**User Responsibility**: Monitor resource usage with large datasets.

### 6. Log Information Disclosure

**Issue**: Logs may contain sensitive data in debug mode.

**Mitigation**:
- Logs stored in logs/ directory (gitignored)
- Only DEBUG level logs detailed key/value data
- INFO level minimizes sensitive data

**User Responsibility**: Secure log files, delete after debugging.

## Vulnerability History

No vulnerabilities have been reported to date.

## Security Updates

Security updates will be released as patch versions (e.g., 1.0.1) and announced via:
- GitHub Security Advisories
- Release notes
- CHANGELOG.md

## Credits

We thank the security researchers who help keep redis-snapper secure:
- (None yet - be the first!)

## Contact

For security concerns: **[your-security-email@example.com]**

For general questions: [GitHub Issues](https://github.com/YOUR_USERNAME/redis-snapper/issues)

---

**Last Updated**: 2026-01-13
