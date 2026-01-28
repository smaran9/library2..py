function editUser(username, role) {
    document.getElementById('username').value = username;
    document.getElementById('role').value = role;
    document.getElementById('password').value = '';
    document.getElementById('editModal').classList.add('active');
}

function closeModal() {
    document.getElementById('editModal').classList.remove('active');
}

function saveUser() {
    const username = document.getElementById('username').value;
    const role = document.getElementById('role').value;
    const password = document.getElementById('password').value;

    const data = {
        username: username,
        role: role
    };

    if (password) {
        data.password = password;
    }

    fetch('/admin/update-user', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json'
        },
        body: JSON.stringify(data)
    })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                if (data.unchanged) {
                    showAlert('✓ ' + (data.message || 'No changes detected'), 'success');
                    // don't reload when nothing changed
                } else {
                    showAlert('✓ ' + (data.message || 'User updated successfully!'), 'success');
                    setTimeout(() => location.reload(), 1500);
                }
            } else {
                showAlert('✗ Error: ' + data.message, 'error');
            }
        })
        .catch(error => {
            showAlert('✗ Error updating user', 'error');
            console.error('Error:', error);
        });

    closeModal();
}

function deleteUser(username) {
    if (confirm('Are you sure you want to delete user: ' + username + '?')) {
        fetch('/admin/delete-user', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ username: username })
        })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    showAlert('✓ User deleted successfully!', 'success');
                    setTimeout(() => location.reload(), 1500);
                } else {
                    showAlert('✗ Error: ' + data.message, 'error');
                }
            })
            .catch(error => {
                showAlert('✗ Error deleting user', 'error');
                console.error('Error:', error);
            });
    }
}

function showAlert(message, type) {
    const alertBox = document.getElementById('alert');
    alertBox.textContent = message;
    alertBox.className = 'alert show alert-' + type;
    setTimeout(() => {
        alertBox.classList.remove('show');
    }, 3000);
}

// Close modal when clicking outside
window.onclick = function (event) {
    const modal = document.getElementById('editModal');
    if (event.target === modal) {
        modal.classList.remove('active');
    }
}
