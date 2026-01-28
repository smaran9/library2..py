// ============ Utility Functions ============
function showAlert(message, type) {
    const box = document.getElementById('book-alert');
    box.textContent = message;
    box.className = 'alert show alert-' + type;
    setTimeout(() => { box.classList.remove('show'); }, 3000);
}

function closeBookModal() {
    document.getElementById('bookModal').classList.remove('active');
}

// ============ Book Management Functions ============
function saveBookCount(bookId) {
    const row = document.querySelector('tr[data-book-id="' + bookId + '"]');
    if (!row) return;
    const input = row.querySelector('.book-count-input');
    const count = input ? input.value : null;
    fetch('/admin/update-book', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ book_id: bookId, count: count })
    })
        .then(r => r.json())
        .then(data => {
            if (data.success) {
                if (data.unchanged) {
                    showAlert(data.message || 'No changes detected', 'success');
                } else {
                    showAlert(data.message || 'Book count updated', 'success');
                    setTimeout(() => location.reload(), 1200);
                }
            } else {
                showAlert('Error: ' + data.message, 'error');
            }
        })
        .catch(err => {
            showAlert('Error updating book', 'error');
        });
}

function promptTransaction(bookId, action) {
    const username = prompt('Enter username for this ' + action + ':');
    if (!username) return;
    fetch('/admin/record-transaction', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ book_id: bookId, action: action, username: username })
    })
        .then(r => r.json())
        .then(data => {
            if (data.success) {
                showAlert(data.message || 'Transaction recorded', 'success');
                if (data.new_count !== undefined) {
                    const row = document.querySelector('tr[data-book-id="' + bookId + '"]');
                    if (row) row.querySelector('.book-count-input').value = data.new_count;
                }
            } else {
                showAlert('Error: ' + data.message, 'error');
            }
        })
        .catch(err => {
            showAlert('Error recording transaction', 'error');
        });
}

function openCreateBook() {
    document.getElementById('bookModalHeader').innerText = '+ Create Book';
    document.getElementById('book_id').value = '';
    document.getElementById('book_title').value = '';
    document.getElementById('book_author').value = '';
    document.getElementById('book_count').value = 0;
    document.getElementById('bookModal').classList.add('active');
}

function openEditBook(bookId) {
    const row = document.querySelector('tr[data-book-id="' + bookId + '"]');
    if (!row) return;
    const title = row.querySelector('.book-title') ? row.querySelector('.book-title').innerText : '';
    const author = row.querySelector('.book-author') ? row.querySelector('.book-author').innerText : '';
    const countInput = row.querySelector('.book-count-input');
    const count = countInput ? countInput.value : 0;
    document.getElementById('bookModalHeader').innerText = '✏️ Edit Book';
    document.getElementById('book_id').value = bookId;
    document.getElementById('book_title').value = title;
    document.getElementById('book_author').value = author;
    document.getElementById('book_count').value = count;
    document.getElementById('bookModal').classList.add('active');
}

function submitBookForm() {
    const bookId = document.getElementById('book_id').value;
    const title = document.getElementById('book_title').value;
    const author = document.getElementById('book_author').value;
    const count = document.getElementById('book_count').value;

    if (!title || !author) {
        showAlert('Please fill in all fields', 'error');
        return;
    }

    const payload = { title: title, author: author, count: count };
    let url = '/admin/create-book';
    if (bookId) {
        url = '/admin/update-book-info';
        payload.book_id = bookId;
    }
    fetch(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
    })
        .then(r => r.json())
        .then(data => {
            if (data.success) {
                showAlert(data.message || 'Book saved', 'success');
                setTimeout(() => location.reload(), 900);
            } else {
                showAlert('Error: ' + data.message, 'error');
            }
        })
        .catch(err => {
            showAlert('Error saving book', 'error');
        });
    closeBookModal();
}

function deleteBook(bookId) {
    if (!confirm('Delete book ID ' + bookId + '?')) return;
    fetch('/admin/delete-book', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ book_id: bookId })
    })
        .then(r => r.json())
        .then(data => {
            if (data.success) {
                showAlert(data.message || 'Book deleted', 'success');
                setTimeout(() => location.reload(), 900);
            } else {
                showAlert('Error: ' + data.message, 'error');
            }
        })
        .catch(err => {
            showAlert('Error deleting book', 'error');
        });
}

// ============ Event Listeners ============
document.addEventListener('DOMContentLoaded', function () {
    // Header buttons
    document.getElementById('btnAddBook').addEventListener('click', openCreateBook);
    document.getElementById('btnBackAdmin').addEventListener('click', () => {
        window.location.href = '/admin';
    });

    // Modal buttons
    document.getElementById('btnCancelModal').addEventListener('click', closeBookModal);
    document.getElementById('btnSaveBook').addEventListener('click', submitBookForm);

    // Save count buttons
    document.querySelectorAll('.btn-save-count').forEach(btn => {
        btn.addEventListener('click', function () {
            const bookId = this.getAttribute('data-book-id');
            saveBookCount(parseInt(bookId));
        });
    });

    // Edit book buttons
    document.querySelectorAll('.btn-edit-book').forEach(btn => {
        btn.addEventListener('click', function () {
            const bookId = this.getAttribute('data-book-id');
            openEditBook(parseInt(bookId));
        });
    });

    // Delete book buttons
    document.querySelectorAll('.btn-delete-book').forEach(btn => {
        btn.addEventListener('click', function () {
            const bookId = this.getAttribute('data-book-id');
            deleteBook(parseInt(bookId));
        });
    });

    // Transaction buttons (buy/return)
    document.querySelectorAll('.btn-transaction').forEach(btn => {
        btn.addEventListener('click', function () {
            const bookId = this.getAttribute('data-book-id');
            const action = this.getAttribute('data-action');
            promptTransaction(parseInt(bookId), action);
        });
    });

    // Close modal when clicking outside
    window.addEventListener('click', function (event) {
        const modal = document.getElementById('bookModal');
        if (event.target === modal) {
            closeBookModal();
        }
    });
});
