# Contributing to redis-snapper

Thank you for your interest in contributing to redis-snapper! This document provides guidelines and instructions for contributing to the project.

## 📋 Table of Contents

- [Code of Conduct](#code-of-conduct)
- [Getting Started](#getting-started)
- [Development Setup](#development-setup)
- [How to Contribute](#how-to-contribute)
- [Coding Standards](#coding-standards)
- [Testing Guidelines](#testing-guidelines)
- [Commit Message Guidelines](#commit-message-guidelines)
- [Pull Request Process](#pull-request-process)
- [Reporting Bugs](#reporting-bugs)
- [Feature Requests](#feature-requests)

## 🤝 Code of Conduct

### Our Pledge

We are committed to providing a welcoming and inclusive environment for all contributors, regardless of age, body size, disability, ethnicity, gender identity, level of experience, nationality, personal appearance, race, religion, or sexual identity and orientation.

### Our Standards

**Positive behavior includes:**
- Using welcoming and inclusive language
- Being respectful of differing viewpoints
- Gracefully accepting constructive criticism
- Focusing on what is best for the community
- Showing empathy towards others

**Unacceptable behavior includes:**
- Harassment, trolling, or derogatory comments
- Publishing others' private information
- Other conduct inappropriate in a professional setting

## 🚀 Getting Started

### Prerequisites

- Python 3.8 or higher
- Git
- Redis server (for testing)
- Basic understanding of Redis and Python

### Fork and Clone

1. Fork the repository on GitHub
2. Clone your fork:
   ```bash
   git clone https://github.com/YOUR_USERNAME/redis-snapper.git
   cd redis-snapper
   ```

3. Add upstream remote:
   ```bash
   git remote add upstream https://github.com/ORIGINAL_OWNER/redis-snapper.git
   ```

## 💻 Development Setup

### 1. Create Virtual Environment

```bash
# Create virtual environment
python3 -m venv venv

# Activate it
source venv/bin/activate  # On macOS/Linux
# or
venv\Scripts\activate  # On Windows
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt

# Install development dependencies
pip install pytest flake8 black mypy
```

### 3. Set Up Redis for Testing

```bash
# Using Docker
docker run -d --name redis-dev -p 6379:6379 redis:latest
docker run -d --name redis-test -p 6380:6379 redis:latest
```

### 4. Load Sample Data

```bash
chmod +x load_sample_data.sh
./load_sample_data.sh
```

### 5. Verify Setup

```bash
# Test export
python3 migrator.py --export --dry-run

# Test import
python3 migrator.py --import --dry-run
```

## 🔧 How to Contribute

### Types of Contributions

1. **Bug Fixes** - Fix existing issues
2. **New Features** - Add new functionality
3. **Documentation** - Improve README, code comments, or create guides
4. **Performance** - Optimize code for speed or memory
5. **Testing** - Add or improve tests
6. **Refactoring** - Improve code structure without changing functionality

### Contribution Workflow

1. **Check Existing Issues**
   - Look for existing issues or discussions
   - Comment on the issue to claim it
   - Create a new issue if needed

2. **Create a Branch**
   ```bash
   git checkout -b feature/your-feature-name
   # or
   git checkout -b fix/bug-description
   ```

3. **Make Changes**
   - Write clean, documented code
   - Follow the coding standards below
   - Add tests for new functionality

4. **Test Your Changes**
   ```bash
   # Run linter
   flake8 migrator.py

   # Run formatter
   black migrator.py

   # Test export/import
   python3 migrator.py --export --dry-run
   python3 migrator.py --import --dry-run
   ```

5. **Commit Changes**
   ```bash
   git add .
   git commit -m "feat: Add feature description"
   ```

6. **Push to Your Fork**
   ```bash
   git push origin feature/your-feature-name
   ```

7. **Create Pull Request**
   - Go to GitHub and create a PR
   - Fill in the PR template
   - Link related issues

## 📝 Coding Standards

### Python Style Guide (PEP 8)

- **Indentation**: 4 spaces (no tabs)
- **Line Length**: Maximum 100 characters
- **Naming Conventions**:
  - Functions/variables: `snake_case`
  - Classes: `PascalCase`
  - Constants: `UPPER_CASE`

### Code Quality

```bash
# Check PEP 8 compliance
flake8 migrator.py --max-line-length=100

# Format code automatically
black migrator.py --line-length=100

# Type checking
mypy migrator.py
```

### Documentation

- **Docstrings**: Use Google style docstrings
  ```python
  def function_name(param1: str, param2: int) -> bool:
      """Brief description of function.
      
      Args:
          param1: Description of param1
          param2: Description of param2
          
      Returns:
          Description of return value
          
      Raises:
          ValueError: When parameter is invalid
      """
      pass
  ```

- **Comments**: Explain "why", not "what"
  ```python
  # Good
  # Use DUMP/RESTORE to preserve TTL and data encoding
  pipeline.dump(key)
  
  # Bad
  # Call dump on key
  pipeline.dump(key)
  ```

### Error Handling

- Use specific exception types
- Log errors with context
- Provide helpful error messages

```python
# Good
try:
    self.client.ping()
except AuthenticationError as e:
    logger.error(f"Authentication failed: Invalid password")
    raise
except ConnectionError as e:
    logger.error(f"Connection refused: {self.host}:{self.port}")
    raise

# Bad
try:
    self.client.ping()
except Exception as e:
    print(f"Error: {e}")
```

## 🧪 Testing Guidelines

### Manual Testing

1. **Export Test**
   ```bash
   python3 migrator.py --export --host localhost --port 6379
   ls -l snap/  # Verify file created
   ```

2. **Import Test**
   ```bash
   python3 migrator.py --import --host localhost --port 6380
   docker exec redis-test redis-cli DBSIZE  # Verify key count
   ```

3. **Dry Run Test**
   ```bash
   python3 migrator.py --export --dry-run
   python3 migrator.py --import --dry-run
   ```

4. **Edge Cases**
   - Empty Redis database
   - Large datasets (1M+ keys)
   - Keys with TTL
   - Different data types (strings, lists, sets, hashes, sorted sets)
   - Invalid snapshot files
   - Connection failures

### Automated Testing (Future)

We're working on adding pytest tests. Contributions welcome!

```python
# Example test structure
def test_export_empty_database():
    """Test exporting from empty Redis database."""
    pass

def test_import_with_ttl():
    """Test that TTL values are preserved during import."""
    pass
```

## 📜 Commit Message Guidelines

### Format

```
<type>(<scope>): <subject>

<body>

<footer>
```

### Types

- `feat`: New feature
- `fix`: Bug fix
- `docs`: Documentation changes
- `style`: Code formatting (no logic change)
- `refactor`: Code restructuring (no behavior change)
- `perf`: Performance improvements
- `test`: Adding or updating tests
- `chore`: Maintenance tasks

### Examples

```bash
# Good
feat(export): Add TTL preservation during export
fix(import): Handle empty snapshot files gracefully
docs(readme): Update installation instructions

# Bad
updated stuff
fixed bug
changes
```

### Best Practices

- Use present tense ("Add feature" not "Added feature")
- Keep subject line under 50 characters
- Capitalize the subject line
- No period at the end of subject
- Separate subject from body with blank line
- Wrap body at 72 characters
- Explain what and why, not how

## 🔄 Pull Request Process

### Before Submitting

- [ ] Code follows PEP 8 standards
- [ ] All tests pass
- [ ] Documentation updated
- [ ] Commit messages follow guidelines
- [ ] No merge conflicts with main branch
- [ ] Changes are focused and atomic

### PR Template

```markdown
## Description
Brief description of changes

## Type of Change
- [ ] Bug fix
- [ ] New feature
- [ ] Documentation update
- [ ] Performance improvement

## Testing
How did you test this?

## Checklist
- [ ] Code follows style guidelines
- [ ] Self-review completed
- [ ] Documentation updated
- [ ] No warnings generated

## Related Issues
Fixes #123
```

### Review Process

1. **Code Review** - Maintainer reviews code
2. **Testing** - Manual testing by reviewers
3. **Approval** - At least one maintainer approval required
4. **Merge** - Squash and merge to main branch

### After Merge

- Delete your branch
- Update your fork
  ```bash
  git checkout main
  git pull upstream main
  git push origin main
  ```

## 🐛 Reporting Bugs

### Before Reporting

1. Check existing issues
2. Try the latest version
3. Collect relevant information

### Bug Report Template

```markdown
**Description**
Clear description of the bug

**To Reproduce**
Steps to reproduce:
1. Run command '...'
2. See error

**Expected Behavior**
What should happen

**Actual Behavior**
What actually happens

**Environment**
- OS: [e.g., macOS 12.0]
- Python version: [e.g., 3.10.0]
- Redis version: [e.g., 7.0.0]
- redis-snapper version: [e.g., 1.0.0]

**Logs**
```
Paste relevant logs
```

**Additional Context**
Any other relevant information
```

## 💡 Feature Requests

### Requesting Features

1. Check existing feature requests
2. Explain the use case
3. Describe the proposed solution
4. Consider alternatives

### Feature Request Template

```markdown
**Problem**
What problem does this solve?

**Proposed Solution**
How should it work?

**Alternatives**
Other approaches considered

**Additional Context**
Mockups, examples, references
```

## 🙏 Thank You!

Your contributions make redis-snapper better for everyone. We appreciate your time and effort!

## 📞 Questions?

- **GitHub Issues**: For bugs and features
- **GitHub Discussions**: For questions and ideas
- **Email**: [Your email or community contact]

---

**Happy Contributing! 🎉**
