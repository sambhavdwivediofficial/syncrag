# Contributing to syncrag

Thank you for your interest in contributing to syncrag.

## Getting Started

1. Fork the repository and clone your fork locally.
2. Create a virtual environment and install the project in editable mode
   with development dependencies:

   ```
   python -m pip install -e ".[dev]"
   ```

3. Install the pre-commit hooks:

   ```
   pre-commit install
   ```

## Making Changes

1. Create a new branch for your change.
2. Make your changes, keeping each pull request focused on a single
   concern.
3. Add or update tests for any behavior you change.
4. Run the test suite locally before opening a pull request:

   ```
   pytest
   ```

5. Ensure linting and formatting pass:

   ```
   ruff check .
   ruff format --check .
   ```

## Commit Messages

Write clear, descriptive commit messages in English, in the imperative
mood (for example, "Add incremental diff planner" rather than "Added" or
"Adding").

## Pull Requests

- Describe what the change does and why it is needed.
- Link any related issues.
- Keep the scope of a single pull request small and reviewable.
- Be responsive to review feedback.

## Reporting Issues

When reporting a bug, include:

- The syncrag version and Python version you are using.
- A minimal, reproducible example.
- The full error output, if any.

## Code Style

- Python code is formatted and linted with [`ruff`](https://docs.astral.sh/ruff/).
- Rust code is formatted with `cargo fmt` and linted with `cargo clippy`.
- Public functions and classes should have type annotations.
- Source files do not contain inline comments; code should be written to
  be self-explanatory through naming and structure, with explanation
  reserved for documentation files.

## License

By contributing to syncrag, you agree that your contributions will be
licensed under the Apache License, Version 2.0, the same license that
covers the project.
