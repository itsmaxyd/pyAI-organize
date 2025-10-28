# Contributing to pyAI-Organize

Thank you for your interest in contributing! This document provides guidelines for contributing to the project.

## Getting Started

1. Fork the repository
2. Clone your fork: `git clone https://github.com/YOUR_USERNAME/pyAI-organize.git`
3. Create a new branch: `git checkout -b feature/your-feature-name`
4. Make your changes
5. Test your changes
6. Commit and push
7. Create a Pull Request

## Development Setup

### Local Development

```bash
# Clone repository
git clone https://github.com/itsmaxyd/pyAI-organize.git
cd pyAI-organize

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Install development dependencies (if any)
pip install pytest black flake8 mypy
```

### Docker Development

```bash
# Build local image
docker build -t pyai-organize:dev .

# Test the build
docker run --rm pyai-organize:dev --help
```

## Code Style

- Follow PEP 8 guidelines
- Use type hints where possible
- Write docstrings for functions and classes
- Keep functions focused and modular

### Formatting

```bash
# Format code with black (if installed)
black *.py

# Check with flake8
flake8 *.py
```

## Testing

Currently, the project doesn't have automated tests, but manual testing is important:

1. Test with a small sample of files first
2. Verify each command works: scan, extract, classify, organize
3. Test error handling with invalid inputs
4. Verify Docker builds successfully

## Pull Request Guidelines

1. **Describe your changes** - Explain what and why
2. **Keep PRs focused** - One feature/fix per PR
3. **Update documentation** - If you change behavior, update README.md
4. **Test thoroughly** - Ensure your changes work
5. **Follow existing patterns** - Match the coding style

## Areas for Contribution

### High Priority

- [ ] Unit tests for core modules
- [ ] Integration tests
- [ ] Performance optimizations
- [ ] Better error messages
- [ ] GUI interface (web or desktop)

### Medium Priority

- [ ] Support for audio files
- [ ] Additional LLM providers
- [ ] Custom ML model training
- [ ] Improved duplicate detection algorithms
- [ ] Multi-language support

### Low Priority

- [ ] Cloud storage integration (S3, Google Drive)
- [ ] Plex/Jellyfin integration
- [ ] Subtitle download automation
- [ ] Video transcoding integration

## Reporting Issues

When reporting issues, please include:

1. **Description** - What happened vs what you expected
2. **Steps to reproduce** - How to recreate the issue
3. **Environment** - OS, Python version, Docker version (if applicable)
4. **Logs** - Relevant error messages or logs
5. **Sample data** - If possible, provide sample filenames (not actual files)

## Feature Requests

Feature requests are welcome! Please:

1. Check if the feature already exists or is planned
2. Describe the use case clearly
3. Explain why it would be valuable
4. Consider whether it fits the project scope

## Code of Conduct

- Be respectful and inclusive
- Provide constructive feedback
- Focus on what is best for the community
- Show empathy towards other community members

## License

By contributing, you agree that your contributions will be licensed under the GPL-3.0 License.

## Questions?

Feel free to open an issue for questions or discussions!

