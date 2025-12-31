# test-sistema

A Python user management system demonstrating comprehensive API documentation best practices.

## Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Installation](#installation)
- [Quick Start](#quick-start)
- [API Reference](#api-reference)
  - [UserService](#userservice)
  - [User](#user)
  - [Exceptions](#exceptions)
  - [Enumerations](#enumerations)
- [Configuration](#configuration)
- [Examples](#examples)
- [Architecture](#architecture)
- [Contributing](#contributing)
- [License](#license)

## Overview

test-sistema provides a robust, well-documented API for user management operations. It serves as both a functional user service and a reference implementation for Python API documentation standards.

The project demonstrates:
- Comprehensive docstrings following NumPy documentation style
- Type hints for improved IDE support and type checking
- Proper exception hierarchies with documented error cases
- Configuration through environment variables
- Callback patterns for extensibility

## Features

- **User CRUD Operations**: Create, read, update, and delete users
- **Input Validation**: Comprehensive validation with clear error messages
- **Search & Filtering**: Find users by various criteria
- **Soft & Hard Delete**: Flexible deletion strategies
- **Callback Hooks**: React to user lifecycle events
- **Pagination**: Efficient handling of large user sets
- **Thread Safety**: Safe for concurrent access

## Installation

### Prerequisites

- Python 3.8 or higher
- pip package manager

### From Source

```bash
# Clone the repository
git clone https://github.com/your-org/test-sistema.git
cd test-sistema

# Create virtual environment (recommended)
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Install in development mode
pip install -e .
```

### Dependencies

Core dependencies:
- `pydantic >= 2.0` - Data validation
- `sqlalchemy >= 2.0` - Database ORM
- `asyncpg >= 0.27` - Async PostgreSQL driver (optional)

Development dependencies:
- `pytest >= 7.0` - Testing framework
- `black` - Code formatting
- `mypy` - Type checking

## Quick Start

```python
from src.api.user_service import UserService, User, UserStatus

# Initialize the service
service = UserService(
    database_url="postgresql://localhost/mydb",
    max_connections=10,
    timeout=30.0
)

# Connect to database
service.connect()

# Create a new user
user = service.create_user(
    email="alice@example.com",
    username="alice",
    full_name="Alice Johnson",
    metadata={"department": "Engineering"}
)

print(f"Created user: {user.id}")

# Retrieve the user
retrieved = service.get_user(user.id)
print(f"Retrieved: {retrieved.full_name}")

# Update user status
updated = service.update_user(
    user_id=user.id,
    status=UserStatus.ACTIVE
)

# List all active users
active_users = service.list_users(status=UserStatus.ACTIVE)
print(f"Found {len(active_users)} active users")

# Clean up
service.close()
```

## API Reference

### UserService

The main service class for user management operations.

#### Constructor

```python
UserService(
    database_url: str,
    max_connections: int = 10,
    timeout: float = 30.0,
    retry_attempts: int = 3,
    on_user_created: Optional[Callable[[User], None]] = None,
    on_user_deleted: Optional[Callable[[str], None]] = None
)
```

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `database_url` | `str` | Required | Database connection string |
| `max_connections` | `int` | `10` | Connection pool size |
| `timeout` | `float` | `30.0` | Operation timeout (seconds) |
| `retry_attempts` | `int` | `3` | Retries for transient failures |
| `on_user_created` | `Callable` | `None` | Callback after user creation |
| `on_user_deleted` | `Callable` | `None` | Callback after user deletion |

#### Methods

##### `create_user(email, username, full_name, metadata=None) -> User`

Create a new user account.

```python
user = service.create_user(
    email="user@example.com",
    username="username",
    full_name="Full Name",
    metadata={"key": "value"}
)
```

**Raises:**
- `UserValidationError`: Invalid input data
- `ConnectionError`: Database connection failure

##### `get_user(user_id) -> User`

Retrieve a user by their unique identifier.

```python
user = service.get_user("550e8400-e29b-41d4-a716-446655440000")
```

**Raises:**
- `UserNotFoundError`: User does not exist
- `ValueError`: Empty user_id

##### `get_user_by_email(email) -> User`

Retrieve a user by email address (case-insensitive).

```python
user = service.get_user_by_email("user@example.com")
```

##### `update_user(user_id, **kwargs) -> User`

Update an existing user's information. Only provided fields are modified.

```python
user = service.update_user(
    user_id="123",
    email="new@example.com",
    status=UserStatus.ACTIVE
)
```

**Supported fields:** `email`, `username`, `full_name`, `status`, `metadata`

##### `delete_user(user_id, hard_delete=False) -> bool`

Delete a user from the system.

```python
# Soft delete (sets status to DELETED)
service.delete_user("123")

# Hard delete (permanent removal)
service.delete_user("123", hard_delete=True)
```

##### `list_users(status=None, limit=100, offset=0) -> list[User]`

Retrieve a paginated list of users.

```python
# All users
users = service.list_users()

# Only active users, paginated
users = service.list_users(
    status=UserStatus.ACTIVE,
    limit=10,
    offset=20
)
```

##### `search_users(query, fields=None, limit=50) -> list[User]`

Search for users matching a query string.

```python
# Search all fields
results = service.search_users("john")

# Search specific fields
results = service.search_users("example.com", fields=["email"])
```

### User

Data class representing a user entity.

#### Attributes

| Attribute | Type | Description |
|-----------|------|-------------|
| `id` | `str` | Unique identifier (UUID v4) |
| `email` | `str` | User's email address |
| `username` | `str` | Chosen username (3-50 chars) |
| `full_name` | `str` | Display name |
| `status` | `UserStatus` | Account status |
| `created_at` | `datetime` | Creation timestamp |
| `updated_at` | `datetime` | Last update timestamp |
| `metadata` | `dict` | Flexible additional data |

#### Methods

##### `to_dict() -> dict[str, Any]`

Convert the user to a dictionary representation suitable for JSON serialization.

```python
user_dict = user.to_dict()
json_response = json.dumps(user_dict)
```

### Exceptions

#### UserValidationError

Raised when user data validation fails.

```python
try:
    service.create_user(email="invalid", username="x", full_name="Test")
except UserValidationError as e:
    print(f"Field: {e.field}")
    print(f"Message: {e.message}")
    print(f"Value: {e.value}")
```

| Attribute | Type | Description |
|-----------|------|-------------|
| `field` | `str` | Name of the invalid field |
| `message` | `str` | Description of the error |
| `value` | `Any` | The invalid value |

#### UserNotFoundError

Raised when a requested user does not exist.

```python
try:
    user = service.get_user("nonexistent-id")
except UserNotFoundError as e:
    print(f"User ID: {e.user_id}")
    print(f"Lookup method: {e.lookup_method}")
```

| Attribute | Type | Description |
|-----------|------|-------------|
| `user_id` | `str` | ID used in lookup |
| `lookup_method` | `str` | How lookup was performed |

### Enumerations

#### UserStatus

Possible states for a user account.

| Value | Description |
|-------|-------------|
| `ACTIVE` | Account is active and operational |
| `INACTIVE` | Temporarily disabled |
| `PENDING` | Awaiting email verification |
| `SUSPENDED` | Suspended for policy violations |
| `DELETED` | Soft-deleted, pending removal |

## Configuration

The service can be configured via environment variables:

| Variable | Type | Default | Description |
|----------|------|---------|-------------|
| `USER_SERVICE_MAX_CONNECTIONS` | int | 10 | Database pool size |
| `USER_SERVICE_TIMEOUT` | float | 30.0 | Operation timeout |
| `USER_SERVICE_RETRY_ATTEMPTS` | int | 3 | Retry attempts |

## Examples

### Using Callbacks for Event Handling

```python
def on_user_created(user: User):
    """Send welcome email when user is created."""
    send_welcome_email(user.email)
    log_audit_event("user_created", user.id)

def on_user_deleted(user_id: str):
    """Clean up related resources when user is deleted."""
    cleanup_user_sessions(user_id)
    cleanup_user_files(user_id)

service = UserService(
    database_url="postgresql://localhost/db",
    on_user_created=on_user_created,
    on_user_deleted=on_user_deleted
)
```

### Batch User Processing

```python
def process_all_users():
    """Process users in batches."""
    offset = 0
    batch_size = 100

    while True:
        users = service.list_users(limit=batch_size, offset=offset)
        if not users:
            break

        for user in users:
            process_user(user)

        offset += batch_size
```

### Error Handling Pattern

```python
from src.api.user_service import (
    UserService,
    UserValidationError,
    UserNotFoundError
)

def safe_create_user(email: str, username: str, full_name: str):
    """Create user with comprehensive error handling."""
    try:
        user = service.create_user(
            email=email,
            username=username,
            full_name=full_name
        )
        return {"success": True, "user": user.to_dict()}

    except UserValidationError as e:
        return {
            "success": False,
            "error": "validation_error",
            "field": e.field,
            "message": e.message
        }

    except ConnectionError as e:
        return {
            "success": False,
            "error": "connection_error",
            "message": str(e)
        }
```

## Architecture

```
test-sistema/
├── src/
│   └── api/
│       └── user_service.py    # Core user service implementation
├── tests/
│   └── test_user_service.py   # Unit tests
├── README.md                  # This file
├── requirements.txt           # Dependencies
└── pyproject.toml            # Package configuration
```

### Design Patterns

- **Repository Pattern**: Database operations abstracted behind service interface
- **Data Transfer Object**: User class encapsulates user data
- **Callback Pattern**: Event hooks for extensibility
- **Validation Pattern**: Input validation with descriptive errors

### Thread Safety

The UserService is designed for thread-safe operation:
- Connection pooling handles concurrent database access
- No shared mutable state between method calls
- Atomic operations for critical sections

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Make your changes with appropriate documentation
4. Run tests (`pytest tests/`)
5. Run type checking (`mypy src/`)
6. Commit your changes (`git commit -m 'Add amazing feature'`)
7. Push to the branch (`git push origin feature/amazing-feature`)
8. Open a Pull Request

### Documentation Standards

All public APIs must include:
- Module-level docstrings with overview, examples, and notes
- Class docstrings with parameters, attributes, and examples
- Method docstrings with parameters, returns, raises, and examples
- Type hints for all function signatures

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
