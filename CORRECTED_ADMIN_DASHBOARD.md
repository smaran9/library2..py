# Corrected Admin Dashboard HTML Template

**File Location:** `templates/admin_dashboard.html`

```html
<!DOCTYPE html>
<html lang="en">

<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Admin Dashboard - Library System</title>
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
    <link rel="stylesheet" href="{{ url_for('static', filename='css/admin_dashboard.css') }}">
</head>

<body>
    <div class="container">
        <!-- Header -->
        <div class="header">
            <div>
                <h1><i class="fas fa-book-reader"></i> Library Admin Hub</h1>
            </div>
            <div class="header-buttons">
                <a href="/books" class="logout-btn">
                    <i class="fas fa-book"></i> Manage Books
                </a>
                <a href="/admin/transactions" class="logout-btn">
                    <i class="fas fa-receipt"></i> Transactions
                </a>
                <a href="/admin/borrow-requests" class="logout-btn">
                    <i class="fas fa-inbox"></i> Requests
                </a>
                <a href="/logout" class="logout-btn">
                    <i class="fas fa-sign-out-alt"></i> Logout
                </a>
            </div>
        </div>

        <!-- Stats Section -->
        <div class="stats">
            <div class="stat-card">
                <h3><i class="fas fa-users"></i> Total Users</h3>
                <div class="number">{{ total_users }}</div>
            </div>
            <div class="stat-card">
                <h3><i class="fas fa-user-shield"></i> Admins</h3>
                <div class="number">{{ users | selectattr('role', 'equalto', 'admin') | list | length }}</div>
            </div>
            <div class="stat-card">
                <h3><i class="fas fa-user-circle"></i> Regular Users</h3>
                <div class="number">{{ users | selectattr('role', 'equalto', 'user') | list | length }}</div>
            </div>
        </div>

        <!-- Content -->
        <div class="content">
            <div id="alert" class="alert"></div>
            <h2><i class="fas fa-users-cog"></i> User Management</h2>

            {% if users %}
            <table class="users-table">
                <thead>
                    <tr>
                        <th><i class="fas fa-hashtag"></i></th>
                        <th><i class="fas fa-user"></i> Username</th>
                        <th><i class="fas fa-badge"></i> Role</th>
                        <th><i class="fas fa-cog"></i> Actions</th>
                    </tr>
                </thead>
                <tbody>
                    {% for user in users %}
                    <tr>
                        <td>{{ loop.index }}</td>
                        <td><strong>{{ user.username }}</strong></td>
                        <td>
                            <span class="role-badge role-{{ user.role }}">
                                {% if user.role == 'admin' %}
                                <i class="fas fa-crown"></i>
                                {% else %}
                                <i class="fas fa-user"></i>
                                {% endif %}
                                {{ user.role | upper }}
                            </span>
                        </td>
                        <td>
                            <div class="action-buttons">
                                <button class="btn btn-edit"
                                    onclick="editUser('{{ user.username }}', '{{ user.role }}')">
                                    <i class="fas fa-edit"></i> Edit
                                </button>
                                <button class="btn btn-delete" onclick="deleteUser('{{ user.username }}')">
                                    <i class="fas fa-trash"></i> Delete
                                </button>
                            </div>
                        </td>
                    </tr>
                    {% endfor %}
                </tbody>
            </table>
            {% else %}
            <div class="empty-state">
                <i class="fas fa-inbox"></i>
                <p>No users found in the system.</p>
            </div>
            {% endif %}
        </div>

        <!-- Footer -->
        <div class="footer">
            <p><i class="fas fa-copyright"></i> Library Management System 2025 | All Rights Reserved</p>
        </div>
    </div>

    <!-- Edit User Modal -->
    <div id="editModal" class="modal">
        <div class="modal-content">
            <div class="modal-header">
                <i class="fas fa-user-edit"></i> Edit User
            </div>
            <form id="editForm">
                <div class="form-group">
                    <label for="username"><i class="fas fa-user"></i> Username</label>
                    <input type="text" id="username" name="username" readonly>
                </div>
                <div class="form-group">
                    <label for="role"><i class="fas fa-badge"></i> Role</label>
                    <select id="role" name="role">
                        <option value="user">👤 User</option>
                        <option value="admin">👑 Admin</option>
                    </select>
                </div>
                <div class="form-group">
                    <label for="password"><i class="fas fa-lock"></i> New Password</label>
                    <input type="password" id="password" name="password"
                        placeholder="Leave empty to keep current password">
                </div>
                <div class="modal-buttons">
                    <button type="button" class="btn btn-cancel" onclick="closeModal()">
                        <i class="fas fa-times"></i> Cancel
                    </button>
                    <button type="button" class="btn btn-save" onclick="saveUser()">
                        <i class="fas fa-check"></i> Save Changes
                    </button>
                </div>
            </form>
        </div>
    </div>

    <script src="{{ url_for('static', filename='js/admin_dashboard.js') }}"></script>
</body>

</html>
```

## Key Changes Made

1. **Line 9** - Link to external CSS file using `url_for()`
2. **Line 145** - Script reference to external JS file using `url_for()`
3. **Removed** - All inline CSS that was between `</head>` and `<body>` (was showing as text)
4. **Removed** - All inline JavaScript code
5. **Preserved** - All Jinja2 template syntax (for, if, filters)
6. **Preserved** - All HTML structure and Font Awesome icons

## Why This Works

- `{{ url_for('static', filename='css/admin_dashboard.css') }}` → `/static/css/admin_dashboard.css`
- Flask's built-in static file serving handles the rest
- No 404 errors for CSS/JS files
- CSS applies correctly instead of showing as text
