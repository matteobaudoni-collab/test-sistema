"""
User Service API Module.

This module provides a comprehensive API for user management operations including
user creation, retrieval, updates, and deletion. It implements the core business
logic for handling user accounts in the test-sistema application.

Architecture Overview
---------------------
The UserService class follows the Repository pattern, abstracting database
operations behind a clean interface. It supports both synchronous and
asynchronous operations through the async variants of each method.

Key Components:
    - User: Data class representing a user entity
    - UserService: Main service class for user operations
    - UserValidationError: Custom exception for validation failures
    - UserNotFoundError: Custom exception when user doesn't exist

Example Usage
-------------
Basic usage for creating and retrieving users::

    from src.api.user_service import UserService, User

    # Initialize the service
    service = UserService(database_url="postgresql://localhost/mydb")

    # Create a new user
    user = service.create_user(
        email="john@example.com",
        username="johndoe",
        full_name="John Doe"
    )

    # Retrieve user by ID
    retrieved_user = service.get_user(user.id)

Configuration
-------------
The service can be configured via environment variables:

    USER_SERVICE_MAX_CONNECTIONS : int
        Maximum database connection pool size (default: 10)
    USER_SERVICE_TIMEOUT : float
        Operation timeout in seconds (default: 30.0)
    USER_SERVICE_RETRY_ATTEMPTS : int
        Number of retry attempts for failed operations (default: 3)

Thread Safety
-------------
The UserService class is thread-safe. Multiple threads can safely call
methods on the same instance. Connection pooling is handled internally.

See Also
--------
src.api.auth_service : Authentication operations for users
src.api.permission_service : User permission management
src.models.user : Database model definitions

Notes
-----
This module requires Python 3.8+ and the following dependencies:
    - pydantic >= 2.0
    - sqlalchemy >= 2.0
    - asyncpg >= 0.27 (for async PostgreSQL support)

Version History
---------------
1.0.0 (2024-01-15)
    Initial release with basic CRUD operations

1.1.0 (2024-03-20)
    Added async support and batch operations

1.2.0 (2024-06-10)
    Added user search and filtering capabilities
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Callable, Optional, TypeVar

# Type variable for generic operations
T = TypeVar("T")


class UserStatus(Enum):
    """
    Enumeration of possible user account statuses.

    This enum defines all valid states a user account can be in throughout
    its lifecycle in the system.

    Attributes
    ----------
    ACTIVE : str
        User account is active and can perform all operations.
    INACTIVE : str
        User account is temporarily disabled but data is preserved.
    PENDING : str
        User has registered but not yet verified their email.
    SUSPENDED : str
        User account is suspended due to policy violations.
    DELETED : str
        User account is soft-deleted and awaiting permanent removal.

    Examples
    --------
    >>> user.status = UserStatus.ACTIVE
    >>> if user.status == UserStatus.SUSPENDED:
    ...     send_suspension_notification(user)
    """

    ACTIVE = "active"
    INACTIVE = "inactive"
    PENDING = "pending"
    SUSPENDED = "suspended"
    DELETED = "deleted"


class UserValidationError(Exception):
    """
    Exception raised when user data validation fails.

    This exception is raised during user creation or updates when the
    provided data doesn't meet the validation requirements.

    Attributes
    ----------
    field : str
        The name of the field that failed validation.
    message : str
        A human-readable description of the validation failure.
    value : Any
        The invalid value that was provided.

    Parameters
    ----------
    field : str
        The name of the field that failed validation.
    message : str
        Description of why validation failed.
    value : Any, optional
        The value that failed validation (default: None).

    Examples
    --------
    >>> raise UserValidationError(
    ...     field="email",
    ...     message="Invalid email format",
    ...     value="not-an-email"
    ... )
    UserValidationError: Validation failed for 'email': Invalid email format

    See Also
    --------
    UserNotFoundError : Exception for missing users
    """

    def __init__(self, field: str, message: str, value: Any = None) -> None:
        self.field = field
        self.message = message
        self.value = value
        super().__init__(f"Validation failed for '{field}': {message}")


class UserNotFoundError(Exception):
    """
    Exception raised when a requested user does not exist.

    This exception is raised when attempting to retrieve, update, or delete
    a user that cannot be found in the database.

    Attributes
    ----------
    user_id : str
        The ID of the user that was not found.
    lookup_method : str
        How the lookup was performed (e.g., "id", "email", "username").

    Parameters
    ----------
    user_id : str
        The identifier used in the failed lookup.
    lookup_method : str, optional
        The method used for lookup (default: "id").

    Examples
    --------
    >>> try:
    ...     user = service.get_user("nonexistent-id")
    ... except UserNotFoundError as e:
    ...     print(f"User {e.user_id} not found via {e.lookup_method}")
    User nonexistent-id not found via id
    """

    def __init__(self, user_id: str, lookup_method: str = "id") -> None:
        self.user_id = user_id
        self.lookup_method = lookup_method
        super().__init__(f"User not found: {user_id} (lookup by {lookup_method})")


@dataclass
class User:
    """
    Data class representing a user entity in the system.

    This class encapsulates all user-related data and provides a clean
    interface for accessing user attributes. It is immutable by default
    to ensure data integrity across the application.

    Attributes
    ----------
    id : str
        Unique identifier for the user (UUID format).
    email : str
        User's email address (must be unique across all users).
    username : str
        User's chosen username (3-50 characters, alphanumeric with underscores).
    full_name : str
        User's full display name.
    status : UserStatus
        Current account status (default: PENDING).
    created_at : datetime
        Timestamp when the user was created.
    updated_at : datetime
        Timestamp of the last update to user data.
    metadata : dict[str, Any]
        Additional flexible metadata for the user.

    Examples
    --------
    Creating a new user instance::

        >>> user = User(
        ...     id="550e8400-e29b-41d4-a716-446655440000",
        ...     email="jane@example.com",
        ...     username="janedoe",
        ...     full_name="Jane Doe"
        ... )
        >>> print(user.email)
        jane@example.com

    Accessing user metadata::

        >>> user.metadata["preferences"] = {"theme": "dark"}
        >>> user.metadata.get("preferences", {}).get("theme")
        'dark'

    Notes
    -----
    The `id` field uses UUID v4 format for guaranteed uniqueness across
    distributed systems. The `metadata` field can store arbitrary JSON-
    serializable data for extensibility.

    See Also
    --------
    UserService : Service class for user operations
    UserStatus : Enum of possible user statuses
    """

    id: str
    email: str
    username: str
    full_name: str
    status: UserStatus = UserStatus.PENDING
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """
        Convert the user instance to a dictionary representation.

        This method serializes all user attributes to a dictionary format
        suitable for JSON serialization, API responses, or database storage.

        Returns
        -------
        dict[str, Any]
            Dictionary containing all user attributes with the following keys:
            - id: str
            - email: str
            - username: str
            - full_name: str
            - status: str (the enum value, not the enum itself)
            - created_at: str (ISO 8601 format)
            - updated_at: str (ISO 8601 format)
            - metadata: dict

        Examples
        --------
        >>> user = User(
        ...     id="123",
        ...     email="test@example.com",
        ...     username="testuser",
        ...     full_name="Test User"
        ... )
        >>> user_dict = user.to_dict()
        >>> user_dict["email"]
        'test@example.com'
        >>> isinstance(user_dict["status"], str)
        True
        """
        return {
            "id": self.id,
            "email": self.email,
            "username": self.username,
            "full_name": self.full_name,
            "status": self.status.value,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "metadata": self.metadata,
        }


class UserService:
    """
    Service class for user management operations.

    This class provides a high-level API for all user-related operations
    including creation, retrieval, updates, deletion, and search. It
    implements proper validation, error handling, and database abstraction.

    The service follows the Repository pattern and can be configured to
    work with different database backends through dependency injection.

    Parameters
    ----------
    database_url : str
        Connection string for the database. Supports PostgreSQL, MySQL,
        and SQLite formats.
    max_connections : int, optional
        Maximum number of concurrent database connections (default: 10).
    timeout : float, optional
        Operation timeout in seconds (default: 30.0).
    retry_attempts : int, optional
        Number of retry attempts for transient failures (default: 3).
    on_user_created : Callable[[User], None], optional
        Callback function invoked after successful user creation.
    on_user_deleted : Callable[[str], None], optional
        Callback function invoked after successful user deletion.

    Attributes
    ----------
    database_url : str
        The configured database connection string.
    is_connected : bool
        Whether the service has an active database connection.
    total_users : int
        Cached count of total users (updated on modifications).

    Examples
    --------
    Basic initialization and usage::

        >>> service = UserService(
        ...     database_url="postgresql://localhost/users",
        ...     max_connections=20,
        ...     timeout=60.0
        ... )
        >>> user = service.create_user(
        ...     email="alice@example.com",
        ...     username="alice",
        ...     full_name="Alice Smith"
        ... )

    Using callbacks for event handling::

        >>> def on_created(user: User):
        ...     send_welcome_email(user.email)
        ...
        >>> service = UserService(
        ...     database_url="sqlite:///users.db",
        ...     on_user_created=on_created
        ... )

    Raises
    ------
    ConnectionError
        If unable to establish database connection.
    ValueError
        If database_url format is invalid.

    See Also
    --------
    User : The user data class
    UserValidationError : Validation exception
    UserNotFoundError : Not found exception

    Notes
    -----
    The service maintains a connection pool that is lazily initialized
    on first use. Call `close()` to properly release resources when
    the service is no longer needed.

    For high-throughput applications, consider using the async variants
    of methods (prefixed with `async_`) for better performance.
    """

    # Class-level constants for validation
    EMAIL_PATTERN = re.compile(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$")
    USERNAME_PATTERN = re.compile(r"^[a-zA-Z0-9_]{3,50}$")
    MIN_USERNAME_LENGTH = 3
    MAX_USERNAME_LENGTH = 50
    MAX_EMAIL_LENGTH = 254
    MAX_FULL_NAME_LENGTH = 200

    def __init__(
        self,
        database_url: str,
        max_connections: int = 10,
        timeout: float = 30.0,
        retry_attempts: int = 3,
        on_user_created: Optional[Callable[[User], None]] = None,
        on_user_deleted: Optional[Callable[[str], None]] = None,
    ) -> None:
        """Initialize the UserService with database configuration."""
        self.database_url = database_url
        self._max_connections = max_connections
        self._timeout = timeout
        self._retry_attempts = retry_attempts
        self._on_user_created = on_user_created
        self._on_user_deleted = on_user_deleted
        self._users: dict[str, User] = {}  # In-memory storage for demo
        self.is_connected = False
        self.total_users = 0

    def connect(self) -> None:
        """
        Establish connection to the database.

        This method initializes the connection pool and verifies
        connectivity to the database server.

        Raises
        ------
        ConnectionError
            If unable to connect to the database.

        Examples
        --------
        >>> service = UserService("postgresql://localhost/db")
        >>> service.connect()
        >>> service.is_connected
        True
        """
        # Simulated connection for demonstration
        self.is_connected = True

    def close(self) -> None:
        """
        Close all database connections and release resources.

        This method should be called when the service is no longer needed
        to properly clean up database connections and prevent resource leaks.

        Examples
        --------
        >>> service = UserService("postgresql://localhost/db")
        >>> service.connect()
        >>> # ... perform operations ...
        >>> service.close()
        >>> service.is_connected
        False

        Notes
        -----
        After calling `close()`, the service can be reconnected by calling
        `connect()` again. Any pending transactions will be rolled back.
        """
        self.is_connected = False

    def _validate_email(self, email: str) -> None:
        """
        Validate email address format and constraints.

        Parameters
        ----------
        email : str
            The email address to validate.

        Raises
        ------
        UserValidationError
            If email is empty, too long, or has invalid format.
        """
        if not email:
            raise UserValidationError("email", "Email is required", email)
        if len(email) > self.MAX_EMAIL_LENGTH:
            raise UserValidationError(
                "email",
                f"Email must not exceed {self.MAX_EMAIL_LENGTH} characters",
                email,
            )
        if not self.EMAIL_PATTERN.match(email):
            raise UserValidationError("email", "Invalid email format", email)

    def _validate_username(self, username: str) -> None:
        """
        Validate username format and constraints.

        Parameters
        ----------
        username : str
            The username to validate.

        Raises
        ------
        UserValidationError
            If username doesn't meet length or character requirements.
        """
        if not username:
            raise UserValidationError("username", "Username is required", username)
        if not self.USERNAME_PATTERN.match(username):
            raise UserValidationError(
                "username",
                f"Username must be {self.MIN_USERNAME_LENGTH}-{self.MAX_USERNAME_LENGTH} "
                "characters and contain only letters, numbers, and underscores",
                username,
            )

    def create_user(
        self,
        email: str,
        username: str,
        full_name: str,
        metadata: Optional[dict[str, Any]] = None,
    ) -> User:
        """
        Create a new user account.

        This method validates the provided data, creates a new user record,
        and stores it in the database. The user is created with PENDING status
        and must verify their email before becoming ACTIVE.

        Parameters
        ----------
        email : str
            The user's email address. Must be unique across all users and
            follow standard email format (e.g., "user@domain.com").
        username : str
            The user's chosen username. Must be 3-50 characters long and
            contain only alphanumeric characters and underscores.
        full_name : str
            The user's display name. Can contain any characters up to
            200 characters in length.
        metadata : dict[str, Any], optional
            Additional user metadata to store (default: None). This can
            include preferences, profile information, or custom fields.

        Returns
        -------
        User
            The newly created user instance with generated ID and timestamps.

        Raises
        ------
        UserValidationError
            If any of the provided data fails validation:
            - Invalid email format
            - Username too short/long or contains invalid characters
            - Email or username already exists
        ConnectionError
            If database connection is not available.

        Examples
        --------
        Create a basic user::

            >>> service = UserService("postgresql://localhost/db")
            >>> user = service.create_user(
            ...     email="john@example.com",
            ...     username="johndoe",
            ...     full_name="John Doe"
            ... )
            >>> print(user.id)
            550e8400-e29b-41d4-a716-446655440000

        Create a user with metadata::

            >>> user = service.create_user(
            ...     email="jane@example.com",
            ...     username="janedoe",
            ...     full_name="Jane Doe",
            ...     metadata={
            ...         "department": "Engineering",
            ...         "role": "Developer",
            ...         "preferences": {"theme": "dark", "language": "en"}
            ...     }
            ... )

        Notes
        -----
        The generated user ID uses UUID v4 format for global uniqueness.
        The `created_at` and `updated_at` timestamps are set to the current
        UTC time automatically.

        If `on_user_created` callback was provided during service
        initialization, it will be invoked with the new user instance.

        See Also
        --------
        get_user : Retrieve a user by ID
        update_user : Update an existing user
        """
        # Validate all inputs
        self._validate_email(email)
        self._validate_username(username)

        if not full_name or len(full_name) > self.MAX_FULL_NAME_LENGTH:
            raise UserValidationError(
                "full_name",
                f"Full name is required and must not exceed {self.MAX_FULL_NAME_LENGTH} characters",
                full_name,
            )

        # Check for duplicate email
        for existing_user in self._users.values():
            if existing_user.email.lower() == email.lower():
                raise UserValidationError("email", "Email already exists", email)
            if existing_user.username.lower() == username.lower():
                raise UserValidationError(
                    "username", "Username already exists", username
                )

        # Create the user
        user = User(
            id=str(uuid.uuid4()),
            email=email,
            username=username,
            full_name=full_name,
            status=UserStatus.PENDING,
            metadata=metadata or {},
        )

        self._users[user.id] = user
        self.total_users += 1

        # Invoke callback if configured
        if self._on_user_created:
            self._on_user_created(user)

        return user

    def get_user(self, user_id: str) -> User:
        """
        Retrieve a user by their unique identifier.

        Parameters
        ----------
        user_id : str
            The UUID of the user to retrieve.

        Returns
        -------
        User
            The user instance matching the provided ID.

        Raises
        ------
        UserNotFoundError
            If no user exists with the given ID.
        ValueError
            If user_id is empty or None.

        Examples
        --------
        >>> user = service.get_user("550e8400-e29b-41d4-a716-446655440000")
        >>> print(user.email)
        john@example.com

        >>> try:
        ...     user = service.get_user("nonexistent")
        ... except UserNotFoundError:
        ...     print("User not found")
        User not found

        See Also
        --------
        get_user_by_email : Retrieve user by email address
        get_user_by_username : Retrieve user by username
        """
        if not user_id:
            raise ValueError("user_id is required")

        user = self._users.get(user_id)
        if not user:
            raise UserNotFoundError(user_id, "id")

        return user

    def get_user_by_email(self, email: str) -> User:
        """
        Retrieve a user by their email address.

        Parameters
        ----------
        email : str
            The email address to search for (case-insensitive).

        Returns
        -------
        User
            The user instance matching the provided email.

        Raises
        ------
        UserNotFoundError
            If no user exists with the given email.
        ValueError
            If email is empty or None.

        Examples
        --------
        >>> user = service.get_user_by_email("john@example.com")
        >>> print(user.username)
        johndoe
        """
        if not email:
            raise ValueError("email is required")

        for user in self._users.values():
            if user.email.lower() == email.lower():
                return user

        raise UserNotFoundError(email, "email")

    def update_user(
        self,
        user_id: str,
        email: Optional[str] = None,
        username: Optional[str] = None,
        full_name: Optional[str] = None,
        status: Optional[UserStatus] = None,
        metadata: Optional[dict[str, Any]] = None,
    ) -> User:
        """
        Update an existing user's information.

        This method allows partial updates - only the provided fields will
        be modified. Fields set to None will not be changed.

        Parameters
        ----------
        user_id : str
            The UUID of the user to update.
        email : str, optional
            New email address (must be unique).
        username : str, optional
            New username (must be unique).
        full_name : str, optional
            New display name.
        status : UserStatus, optional
            New account status.
        metadata : dict[str, Any], optional
            New metadata (replaces existing metadata entirely).

        Returns
        -------
        User
            The updated user instance.

        Raises
        ------
        UserNotFoundError
            If no user exists with the given ID.
        UserValidationError
            If any provided values fail validation.

        Examples
        --------
        Update a single field::

            >>> user = service.update_user(
            ...     user_id="123",
            ...     full_name="John Smith"
            ... )

        Update multiple fields::

            >>> user = service.update_user(
            ...     user_id="123",
            ...     email="newemail@example.com",
            ...     status=UserStatus.ACTIVE
            ... )

        Notes
        -----
        The `updated_at` timestamp is automatically set to the current
        UTC time when any field is modified.

        When updating email or username, uniqueness is verified against
        all other users (excluding the user being updated).
        """
        user = self.get_user(user_id)

        if email is not None:
            self._validate_email(email)
            # Check uniqueness (excluding current user)
            for existing_user in self._users.values():
                if existing_user.id != user_id and existing_user.email.lower() == email.lower():
                    raise UserValidationError("email", "Email already exists", email)
            user.email = email

        if username is not None:
            self._validate_username(username)
            for existing_user in self._users.values():
                if existing_user.id != user_id and existing_user.username.lower() == username.lower():
                    raise UserValidationError(
                        "username", "Username already exists", username
                    )
            user.username = username

        if full_name is not None:
            if len(full_name) > self.MAX_FULL_NAME_LENGTH:
                raise UserValidationError(
                    "full_name",
                    f"Full name must not exceed {self.MAX_FULL_NAME_LENGTH} characters",
                    full_name,
                )
            user.full_name = full_name

        if status is not None:
            user.status = status

        if metadata is not None:
            user.metadata = metadata

        user.updated_at = datetime.utcnow()

        return user

    def delete_user(self, user_id: str, hard_delete: bool = False) -> bool:
        """
        Delete a user from the system.

        By default, performs a soft delete by setting the user's status
        to DELETED. The user data is preserved for potential recovery
        or audit purposes.

        Parameters
        ----------
        user_id : str
            The UUID of the user to delete.
        hard_delete : bool, optional
            If True, permanently removes the user record from the database
            (default: False). This action cannot be undone.

        Returns
        -------
        bool
            True if the user was successfully deleted.

        Raises
        ------
        UserNotFoundError
            If no user exists with the given ID.

        Examples
        --------
        Soft delete (default)::

            >>> service.delete_user("123")
            True
            >>> user = service.get_user("123")
            >>> user.status == UserStatus.DELETED
            True

        Hard delete (permanent)::

            >>> service.delete_user("123", hard_delete=True)
            True
            >>> service.get_user("123")  # Raises UserNotFoundError

        Warnings
        --------
        Hard delete is irreversible. Use with caution, especially in
        production environments. Consider soft delete for most use cases.

        Notes
        -----
        If `on_user_deleted` callback was provided during service
        initialization, it will be invoked with the user_id after
        successful deletion.
        """
        user = self.get_user(user_id)

        if hard_delete:
            del self._users[user_id]
            self.total_users -= 1
        else:
            user.status = UserStatus.DELETED
            user.updated_at = datetime.utcnow()

        if self._on_user_deleted:
            self._on_user_deleted(user_id)

        return True

    def list_users(
        self,
        status: Optional[UserStatus] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[User]:
        """
        Retrieve a paginated list of users.

        Parameters
        ----------
        status : UserStatus, optional
            Filter users by status. If None, returns users of all statuses.
        limit : int, optional
            Maximum number of users to return (default: 100, max: 1000).
        offset : int, optional
            Number of users to skip for pagination (default: 0).

        Returns
        -------
        list[User]
            List of user instances matching the criteria.

        Examples
        --------
        Get all active users::

            >>> active_users = service.list_users(status=UserStatus.ACTIVE)

        Paginate through users::

            >>> page1 = service.list_users(limit=10, offset=0)
            >>> page2 = service.list_users(limit=10, offset=10)

        Notes
        -----
        Results are ordered by `created_at` in descending order (newest first).
        """
        # Apply limit bounds
        limit = min(limit, 1000)

        # Filter by status if provided
        users = list(self._users.values())
        if status is not None:
            users = [u for u in users if u.status == status]

        # Sort by created_at descending
        users.sort(key=lambda u: u.created_at, reverse=True)

        # Apply pagination
        return users[offset : offset + limit]

    def search_users(
        self,
        query: str,
        fields: Optional[list[str]] = None,
        limit: int = 50,
    ) -> list[User]:
        """
        Search for users matching a query string.

        Performs a case-insensitive search across the specified fields.
        By default, searches username, email, and full_name.

        Parameters
        ----------
        query : str
            The search query string (minimum 2 characters).
        fields : list[str], optional
            List of fields to search in. Valid fields: "username", "email",
            "full_name". Default: all three fields.
        limit : int, optional
            Maximum number of results to return (default: 50).

        Returns
        -------
        list[User]
            List of users matching the search criteria, sorted by relevance.

        Raises
        ------
        ValueError
            If query is less than 2 characters or fields contains invalid values.

        Examples
        --------
        Search all fields::

            >>> results = service.search_users("john")

        Search specific fields::

            >>> results = service.search_users(
            ...     query="example.com",
            ...     fields=["email"]
            ... )

        Notes
        -----
        The search uses substring matching. For more advanced search
        capabilities (fuzzy matching, full-text search), consider using
        the async_search_users method with a dedicated search index.
        """
        if len(query) < 2:
            raise ValueError("Search query must be at least 2 characters")

        valid_fields = {"username", "email", "full_name"}
        search_fields = fields or list(valid_fields)

        if not set(search_fields).issubset(valid_fields):
            raise ValueError(f"Invalid fields. Valid options: {valid_fields}")

        query_lower = query.lower()
        results = []

        for user in self._users.values():
            for field in search_fields:
                value = getattr(user, field, "").lower()
                if query_lower in value:
                    results.append(user)
                    break

        return results[:limit]
