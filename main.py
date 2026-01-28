from flask import Flask, render_template, request, redirect, url_for, session, jsonify
import logging
import mysql.connector
from mysql.connector import Error
from datetime import datetime, timedelta

app = Flask(__name__)
app.secret_key = "library_secret_key"

# number of days users have to return a borrowed book
RETURN_DAYS = 14

# configure console logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s %(levelname)s %(name)s: %(message)s'
)
logger = logging.getLogger(__name__)

def get_connection():
    try:
        return mysql.connector.connect(
            host="localhost",
            user="library_user",
            password="lib123",
            database="library_db"
        )
    except Error:
        raise
def get_connection():
    try:
        return mysql.connector.connect(
            host="localhost",
            user="library_user",
            password="lib123",
            database="library_db"
        )
    except Error:
        raise


def ensure_transactions_table():
    """Create a simple transactions table if it doesn't exist. This is safe to call multiple times."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS transactions (
                id INT AUTO_INCREMENT PRIMARY KEY,
                username VARCHAR(255) NOT NULL,
                book_id INT NOT NULL,
                action ENUM('buy','return') NOT NULL,
                timestamp DATETIME NOT NULL,
                due_date DATETIME NULL,
                return_date DATETIME NULL,
                related_buy_id INT NULL
            )
        ''')
        conn.commit()
    except Exception:
        # don't fail startup if DB isn't available; other routes will surface errors
        logger.debug('Could not ensure transactions table (database may be unavailable)')
    finally:
        try:
            cursor.close()
        except Exception:
            pass
        try:
            conn.close()
        except Exception:
            pass


def ensure_borrow_requests_table():
    """Create a borrow_requests table if it doesn't exist."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS borrow_requests (
                id INT AUTO_INCREMENT PRIMARY KEY,
                username VARCHAR(255) NOT NULL,
                book_id INT NOT NULL,
                status ENUM('pending','approved','rejected') NOT NULL DEFAULT 'pending',
                requested_at DATETIME NOT NULL,
                approved_at DATETIME NULL,
                admin_notes VARCHAR(500) NULL
            )
        ''')
        conn.commit()
    except Exception:
        logger.debug('Could not ensure borrow_requests table (database may be unavailable)')
    finally:
        try:
            cursor.close()
        except Exception:
            pass
        try:
            conn.close()
        except Exception:
            pass


# try to ensure the transactions table exists (best-effort)
try:
    ensure_transactions_table()
except Exception:
    pass

# try to ensure the borrow_requests table exists (best-effort)
try:
    ensure_borrow_requests_table()
except Exception:
    pass

@app.route("/", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        if not username or not password:
            return "Form data missing"

        try:
            conn = get_connection()
            cursor = conn.cursor(dictionary=True)
            cursor.execute(
                "SELECT * FROM users WHERE username=%s AND password=%s",
                (username, password)
            )
            user = cursor.fetchone()
        except Error as e:
            return f"Database error: {e}"
        finally:
            try:
                cursor.close()
            except Exception:
                pass
            try:
                conn.close()
            except Exception:
                pass

        if user:
            # prefer DB username if available, otherwise use submitted form username
            try:
                if isinstance(user, dict):
                    session["username"] = user.get("username", username)
                    session["role"] = user.get("role", "user")
                elif isinstance(user, (list, tuple)):
                    session["username"] = username
                    session["role"] = user[-1] if len(user) > 0 else "user"
                else:
                    session["username"] = username
                    session["role"] = "user"
            except Exception:
                session["username"] = username
                session["role"] = "user"

            if session.get("role") == "admin":
                return redirect(url_for("admin_dashboard"))
            else:
                return redirect(url_for("dashboard"))
        else:
            return "Invalid credentials"

    return render_template("login.html")

@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        if not username or not password:
            return "Form data missing"
        try:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO users (username, password, role) VALUES (%s, %s, %s)",
                (username, password, "user")
            )
            conn.commit()
        except Error as e:
            return f"Database error: {e}"
        finally:
            try:
                cursor.close()
            except Exception:
                pass
            try:
                conn.close()
            except Exception:
                pass

        return redirect(url_for("login"))

    return render_template("signup.html")

@app.route("/dashboard")
def dashboard():
    if "username" not in session:
        return redirect(url_for("login"))
    return render_template("dashboard.html")


@app.route("/user/books")
def user_books():
    if "username" not in session:
        return redirect(url_for("login"))

    username = session.get("username")
    search_query = request.args.get('search', '').strip()
    filter_availability = request.args.get('availability', 'all')  # 'all', 'available', 'unavailable'
    
    books = []
    borrowed = []

    try:
        conn = get_connection()
        cursor = conn.cursor(dictionary=True)

        # fetch all books with available count
        cursor.execute("SELECT id, title, author, `count` FROM books ORDER BY title")
        all_books = cursor.fetchall() or []

        # Filter by search query
        if search_query:
            books = [b for b in all_books if search_query.lower() in b['title'].lower() or search_query.lower() in b['author'].lower()]
        else:
            books = all_books

        # Filter by availability
        if filter_availability == 'available':
            books = [b for b in books if b['count'] > 0]
        elif filter_availability == 'unavailable':
            books = [b for b in books if b['count'] == 0]

        # fetch user's currently borrowed books (unreturned buy transactions)
        try:
            cursor.execute('''
                SELECT t.id, t.book_id, t.timestamp, t.due_date, b.title, b.author
                FROM transactions t
                LEFT JOIN books b ON t.book_id = b.id
                WHERE t.username=%s AND t.action='buy' AND t.return_date IS NULL
                ORDER BY t.due_date ASC
            ''', (username,))
            borrowed = cursor.fetchall() or []
        except Error:
            borrowed = []

    except Error as e:
        logger.exception('Error fetching books for user')
        books = []
        borrowed = []
    finally:
        try:
            cursor.close()
        except Exception:
            pass
        try:
            conn.close()
        except Exception:
            pass

    return render_template("user_books.html", books=books, borrowed=borrowed, username=username, search_query=search_query, filter_availability=filter_availability, now=datetime.utcnow())

@app.route("/user/request-borrow", methods=['POST'])
def user_request_borrow():
    """User submits a borrow request for a book."""
    if "username" not in session:
        return jsonify({'success': False, 'message': 'Unauthorized'}), 403

    username = session.get("username")
    data = request.get_json() or {}
    book_id = data.get('book_id')

    if not book_id:
        return jsonify({'success': False, 'message': 'Missing book_id'})

    try:
        conn = get_connection()
        cursor = conn.cursor(dictionary=True)

        # Check if book exists
        cursor.execute("SELECT id, title FROM books WHERE id=%s", (book_id,))
        book = cursor.fetchone()
        if not book:
            return jsonify({'success': False, 'message': 'Book not found'})

        # Check if user already has a pending request for this book
        cursor.execute("SELECT id FROM borrow_requests WHERE username=%s AND book_id=%s AND status='pending'", (username, book_id))
        existing = cursor.fetchone()
        if existing:
            return jsonify({'success': False, 'message': 'You already have a pending request for this book'})

        # Insert the borrow request
        cursor2 = conn.cursor()
        cursor2.execute(
            "INSERT INTO borrow_requests (username, book_id, status, requested_at) VALUES (%s, %s, 'pending', %s)",
            (username, book_id, datetime.utcnow())
        )
        conn.commit()
        cursor2.close()

        logger.info('User %s requested to borrow book %s', username, book_id)
        return jsonify({'success': True, 'message': f'Request submitted for "{book["title"]}"!'})

    except Error as e:
        logger.exception('Error submitting borrow request')
        return jsonify({'success': False, 'message': str(e)})
    finally:
        try:
            cursor.close()
        except Exception:
            pass
        try:
            conn.close()
        except Exception:
            pass

@app.route("/admin/borrow-requests")
def admin_borrow_requests():
    """Admin views all borrow requests."""
    if "username" not in session or session.get("role") != "admin":
        return redirect(url_for("login"))

    requests = []
    pending_count = 0

    try:
        conn = get_connection()
        cursor = conn.cursor(dictionary=True)

        # Fetch all borrow requests with book info
        cursor.execute('''
            SELECT br.id, br.username, br.book_id, br.status, br.requested_at, br.approved_at, br.admin_notes,
                   b.title, b.author, b.`count`
            FROM borrow_requests br
            LEFT JOIN books b ON br.book_id = b.id
            ORDER BY br.status = 'pending' DESC, br.requested_at DESC
        ''')
        rows = cursor.fetchall() or []

        for r in rows:
            requests.append({
                'id': r.get('id'),
                'username': r.get('username'),
                'book_id': r.get('book_id'),
                'book_title': r.get('title'),
                'book_author': r.get('author'),
                'available_count': r.get('count'),
                'status': r.get('status'),
                'requested_at': r.get('requested_at').isoformat() if r.get('requested_at') else None,
                'approved_at': r.get('approved_at').isoformat() if r.get('approved_at') else None,
                'admin_notes': r.get('admin_notes')
            })

            if r.get('status') == 'pending':
                pending_count += 1

    except Error as e:
        logger.exception('Error fetching borrow requests')
        return f"Database error: {e}"
    finally:
        try:
            cursor.close()
        except Exception:
            pass
        try:
            conn.close()
        except Exception:
            pass

    return render_template('admin_borrow_requests.html', requests=requests, pending_count=pending_count)

@app.route("/admin/approve-borrow-request", methods=['POST'])
def admin_approve_borrow_request():
    """Admin approves a borrow request and creates a transaction."""
    if "username" not in session or session.get("role") != "admin":
        return jsonify({'success': False, 'message': 'Unauthorized'}), 403

    data = request.get_json() or {}
    request_id = data.get('request_id')
    book_id = data.get('book_id')
    username = data.get('username')

    if not request_id or not book_id or not username:
        return jsonify({'success': False, 'message': 'Missing parameters'})

    try:
        conn = get_connection()
        cursor = conn.cursor(dictionary=True)

        # Get book info
        cursor.execute("SELECT id, `count` FROM books WHERE id=%s", (book_id,))
        book = cursor.fetchone()
        if not book or book['count'] <= 0:
            return jsonify({'success': False, 'message': 'Book not available'})

        now = datetime.utcnow()
        due_date = now + timedelta(days=RETURN_DAYS)

        cursor2 = conn.cursor()

        # Update borrow request status
        cursor2.execute(
            "UPDATE borrow_requests SET status='approved', approved_at=%s WHERE id=%s",
            (now, request_id)
        )

        # Decrease book count
        cursor2.execute("UPDATE books SET `count`=`count`-1 WHERE id=%s", (book_id,))

        # Create transaction record
        try:
            cursor2.execute(
                "INSERT INTO transactions (username, book_id, action, timestamp, due_date) VALUES (%s, %s, 'buy', %s, %s)",
                (username, book_id, now, due_date)
            )
        except Error:
            logger.warning('Could not insert transaction')

        conn.commit()
        cursor2.close()

        logger.info('Admin %s approved borrow request %s for user %s', session.get('username'), request_id, username)
        return jsonify({'success': True, 'message': 'Request approved! Book borrowed by user.'})

    except Error as e:
        logger.exception('Error approving borrow request')
        return jsonify({'success': False, 'message': str(e)})
    finally:
        try:
            cursor.close()
        except Exception:
            pass
        try:
            conn.close()
        except Exception:
            pass

@app.route("/admin/reject-borrow-request", methods=['POST'])
def admin_reject_borrow_request():
    """Admin rejects a borrow request."""
    if "username" not in session or session.get("role") != "admin":
        return jsonify({'success': False, 'message': 'Unauthorized'}), 403

    data = request.get_json() or {}
    request_id = data.get('request_id')
    reason = data.get('reason', '')

    if not request_id:
        return jsonify({'success': False, 'message': 'Missing request_id'})

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            "UPDATE borrow_requests SET status='rejected', admin_notes=%s WHERE id=%s",
            (reason, request_id)
        )
        conn.commit()

        logger.info('Admin %s rejected borrow request %s', session.get('username'), request_id)
        return jsonify({'success': True, 'message': 'Request rejected.'})

    except Error as e:
        logger.exception('Error rejecting borrow request')
        return jsonify({'success': False, 'message': str(e)})
    finally:
        try:
            cursor.close()
        except Exception:
            pass
        try:
            conn.close()
        except Exception:
            pass

@app.route("/admin")
def admin_dashboard():
    if "username" not in session or session.get("role") != "admin":
        return redirect(url_for("login"))

    users = []
    total_users = 0
    books = []
    try:
        conn = get_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT username, role FROM users")
        users = cursor.fetchall()
        total_users = len(users)
        # fetch books for admin view (expects table `books` with id,title,author,count)
        try:
            cursor.execute("SELECT id, title, author, `count` FROM books")
            books = cursor.fetchall()
        except Error:
            # if books table doesn't exist or query fails, leave books empty
            books = []
    except Error as e:
        return f"Database error: {e}"
    finally:
        try:
            cursor.close()
        except Exception:
            pass
        try:
            conn.close()
        except Exception:
            pass

    return render_template("admin_dashboard.html", total_users=total_users, users=users, books=books)


@app.route('/books')
def books_management():
    if "username" not in session or session.get("role") != "admin":
        return redirect(url_for("login"))

    books = []
    try:
        conn = get_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT id, title, author, `count` FROM books ORDER BY id")
        books = cursor.fetchall()
    except Error:
        books = []
    finally:
        try:
            cursor.close()
        except Exception:
            pass
        try:
            conn.close()
        except Exception:
            pass

    return render_template("books.html", books=books)


@app.route('/admin/update-book', methods=['POST'])
def update_book():
    if 'username' not in session or session.get('role') != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'}), 403

    data = request.get_json() or {}
    book_id = data.get('book_id')
    new_count = data.get('count')

    if book_id is None or new_count is None:
        return jsonify({'success': False, 'message': 'Missing book_id or count'})

    try:
        conn = get_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute('SELECT id, `count` FROM books WHERE id=%s', (book_id,))
        existing = cursor.fetchone()
        if not existing:
            return jsonify({'success': False, 'message': 'Book not found'})

        if int(existing.get('count', 0)) == int(new_count):
            return jsonify({'success': True, 'message': 'No changes detected', 'unchanged': True})

        cursor2 = conn.cursor()
        cursor2.execute('UPDATE books SET `count`=%s WHERE id=%s', (new_count, book_id))
        conn.commit()
        cursor2.close()
        logger.info('Admin updated book %s count to %s', book_id, new_count)
        return jsonify({'success': True, 'message': 'Book count updated', 'unchanged': False})
    except Error as e:
        logger.exception('Error updating book')
        return jsonify({'success': False, 'message': str(e)})
    finally:
        try:
            cursor.close()
        except Exception:
            pass
        try:
            conn.close()
        except Exception:
            pass


@app.route('/admin/update-book-info', methods=['POST'])
def update_book_info():
    if 'username' not in session or session.get('role') != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'}), 403

    data = request.get_json() or {}
    book_id = data.get('book_id')
    title = data.get('title')
    author = data.get('author')
    count = data.get('count')

    if not title or not author or book_id is None or count is None:
        return jsonify({'success': False, 'message': 'Missing fields'})

    try:
        count = int(count)
        if count < 0:
            return jsonify({'success': False, 'message': 'Count cannot be negative'})
    except Exception:
        return jsonify({'success': False, 'message': 'Invalid count'})

    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT id, title, author, `count` FROM books WHERE id=%s', (book_id,))
        existing = cursor.fetchone()
        if not existing:
            return jsonify({'success': False, 'message': 'Book not found'})

        cursor.execute('UPDATE books SET title=%s, author=%s, `count`=%s WHERE id=%s', (title, author, count, book_id))
        conn.commit()
        return jsonify({'success': True, 'message': 'Book updated'})
    except Error as e:
        logger.exception('Error updating book info')
        return jsonify({'success': False, 'message': str(e)})
    finally:
        try:
            cursor.close()
        except Exception:
            pass
        try:
            conn.close()
        except Exception:
            pass


@app.route('/admin/create-book', methods=['POST'])
def create_book():
    if 'username' not in session or session.get('role') != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'}), 403

    data = request.get_json() or {}
    title = data.get('title')
    author = data.get('author')
    count = data.get('count')

    if not title or not author or count is None:
        return jsonify({'success': False, 'message': 'Missing fields'})

    try:
        count = int(count)
        if count < 0:
            return jsonify({'success': False, 'message': 'Count cannot be negative'})
    except Exception:
        return jsonify({'success': False, 'message': 'Invalid count'})

    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('INSERT INTO books (title, author, `count`) VALUES (%s, %s, %s)', (title, author, count))
        conn.commit()
        new_id = cursor.lastrowid
        return jsonify({'success': True, 'message': 'Book created', 'book_id': new_id})
    except Error as e:
        logger.exception('Error creating book')
        return jsonify({'success': False, 'message': str(e)})
    finally:
        try:
            cursor.close()
        except Exception:
            pass
        try:
            conn.close()
        except Exception:
            pass


@app.route('/admin/delete-book', methods=['POST'])
def delete_book():
    if 'username' not in session or session.get('role') != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'}), 403

    data = request.get_json() or {}
    book_id = data.get('book_id')
    if not book_id:
        return jsonify({'success': False, 'message': 'Missing book_id'})

    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('DELETE FROM books WHERE id=%s', (book_id,))
        affected = cursor.rowcount
        conn.commit()
        if affected == 0:
            return jsonify({'success': False, 'message': 'Book not found'})
        return jsonify({'success': True, 'message': 'Book deleted'})
    except Error as e:
        logger.exception('Error deleting book')
        return jsonify({'success': False, 'message': str(e)})
    finally:
        try:
            cursor.close()
        except Exception:
            pass
        try:
            conn.close()
        except Exception:
            pass


@app.route('/admin/record-transaction', methods=['POST'])
def record_transaction():
    if 'username' not in session or session.get('role') != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'}), 403

    data = request.get_json() or {}
    book_id = data.get('book_id')
    action = data.get('action')  # 'buy' or 'return'
    user = data.get('username')

    if not book_id or not action or not user:
        return jsonify({'success': False, 'message': 'Missing book_id, action or username'})

    if action not in ('buy', 'return'):
        return jsonify({'success': False, 'message': 'Invalid action'})

    try:
        conn = get_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute('SELECT id, `count` FROM books WHERE id=%s', (book_id,))
        book = cursor.fetchone()
        if not book:
            return jsonify({'success': False, 'message': 'Book not found'})

        current_count = int(book.get('count', 0))

        now = datetime.utcnow()
        cursor2 = conn.cursor()

        if action == 'buy':
            if current_count <= 0:
                return jsonify({'success': False, 'message': 'No stock available'})
            new_count = current_count - 1
            # update book count
            cursor2.execute('UPDATE books SET `count`=%s WHERE id=%s', (new_count, book_id))

            # attempt to insert transaction with due_date
            due_date = now + timedelta(days=RETURN_DAYS)
            try:
                cursor2.execute(
                    'INSERT INTO transactions (username, book_id, action, timestamp, due_date) VALUES (%s, %s, %s, %s, %s)',
                    (user, book_id, 'buy', now, due_date)
                )
            except Error:
                logger.warning('transactions table missing or insert failed; continuing')

        else:  # return
            # increment stock
            new_count = current_count + 1
            cursor2.execute('UPDATE books SET `count`=%s WHERE id=%s', (new_count, book_id))

            # try to find the latest unreturned buy transaction for this user/book
            buy_id = None
            try:
                cursor.execute('SELECT id, due_date FROM transactions WHERE username=%s AND book_id=%s AND action=%s AND return_date IS NULL ORDER BY timestamp DESC LIMIT 1', (user, book_id, 'buy'))
                last_buy = cursor.fetchone()
                if last_buy:
                    buy_id = last_buy.get('id')
                    buy_due = last_buy.get('due_date')
                else:
                    buy_due = None
            except Error:
                buy_due = None

            try:
                # If we find the original buy transaction for this user/book, update it
                # by setting its return_date. This avoids creating a separate "return" row.
                if buy_id:
                    cursor.execute('UPDATE transactions SET return_date=%s WHERE id=%s', (now, buy_id))
                else:
                    # No matching buy found: insert a return row for audit
                    cursor2.execute('INSERT INTO transactions (username, book_id, action, timestamp, return_date) VALUES (%s, %s, %s, %s, %s)', (user, book_id, 'return', now, now))
            except Error:
                logger.warning('transactions table missing or insert/update failed; continuing')

        conn.commit()
        cursor2.close()
        logger.info('Admin recorded %s for user %s book %s', action, user, book_id)
        result = {'success': True, 'message': 'Transaction recorded', 'new_count': new_count}
        if action == 'buy':
            # return ISO formatted due date for client convenience
            result['due_date'] = due_date.isoformat() if due_date else None
        else:
            # indicate whether this return is late
            if 'buy_due' in locals() and buy_due:
                try:
                    due_dt = datetime.strptime(buy_due, '%Y-%m-%d %H:%M:%S') if isinstance(buy_due, str) else buy_due
                except Exception:
                    due_dt = buy_due
                if due_dt and now > due_dt:
                    result['late'] = True
                else:
                    result['late'] = False
        return jsonify(result)
    except Error as e:
        logger.exception('Error recording transaction')
        return jsonify({'success': False, 'message': str(e)})
    finally:
        try:
            cursor.close()
        except Exception:
            pass
        try:
            conn.close()
        except Exception:
            pass


@app.route("/admin/users")
def admin_users():
    """Return a list of users (username + role) for admin viewing.

    NOTE: For security we do NOT return plaintext passwords. If you need
    password management, implement a reset flow or show only hashed data.
    """
    if "username" not in session or session.get("role") != "admin":
        return redirect(url_for("login"))

    try:
        conn = get_connection()
        cursor = conn.cursor(dictionary=True)
        # select only non-sensitive fields
        cursor.execute("SELECT username, role FROM users")
        users = cursor.fetchall()
        logger.info("Admin fetched %d users", len(users) if users else 0)
    except Error as e:
        logger.exception("Database error fetching users list")
        return f"Database error: {e}"
    finally:
        try:
            cursor.close()
        except Exception:
            pass
        try:
            conn.close()
        except Exception:
            pass

    # return JSON to avoid adding a new template; frontends can render this
    return jsonify(users)


@app.route('/admin/transactions')
def admin_transactions():
    if "username" not in session or session.get("role") != "admin":
        return redirect(url_for("login"))

    transactions = []
    try:
        conn = get_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute('''
            SELECT t.id, t.username, t.action, t.timestamp, t.due_date, t.return_date, t.related_buy_id,
                   b.title AS book_title, b.author AS book_author
            FROM transactions t
            LEFT JOIN books b ON t.book_id = b.id
            ORDER BY t.timestamp DESC
        ''')
        rows = cursor.fetchall() or []
        now = datetime.utcnow()

        # normalize dates and compute simple status indicator
        for r in rows:
            ts = r.get('timestamp')
            due = r.get('due_date')
            ret = r.get('return_date')
            action = r.get('action')
            status = ''
            try:
                if action == 'buy':
                    if ret is None:
                        if due and due < now:
                            status = 'Overdue'
                        else:
                            status = 'Borrowed'
                    else:
                        status = 'Returned'
                elif action == 'return':
                    status = 'Returned'
            except Exception:
                status = ''

            transactions.append({
                'id': r.get('id'),
                'username': r.get('username'),
                'action': action,
                'timestamp': ts.isoformat() if ts else None,
                'due_date': due.isoformat() if due else None,
                'return_date': ret.isoformat() if ret else None,
                'book_title': r.get('book_title'),
                'book_author': r.get('book_author'),
                'status': status,
                'related_buy_id': r.get('related_buy_id')
            })

    except Error as e:
        logger.exception('Error fetching transactions')
        return f"Database error: {e}"
    finally:
        try:
            cursor.close()
        except Exception:
            pass
        try:
            conn.close()
        except Exception:
            pass

    return render_template('admin_transactions.html', transactions=transactions)


@app.route("/admin/update-user", methods=["POST"])
def update_user():
    if "username" not in session or session.get("role") != "admin":
        return jsonify({"success": False, "message": "Unauthorized"}), 403

    data = request.get_json() or {}
    username = data.get("username")
    role = data.get("role")
    password = data.get("password")

    if not username or not role:
        return jsonify({"success": False, "message": "Missing username or role"})

    try:
        conn = get_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT username, role, password FROM users WHERE username=%s", (username,))
        existing = cursor.fetchone()
        if not existing:
            return jsonify({"success": False, "message": "User not found"})

        # detect changes
        new_role = role
        new_password = password if password else existing.get("password")

        if existing.get("role") == new_role and existing.get("password") == new_password:
            return jsonify({"success": True, "message": "No changes detected", "unchanged": True})

        # perform update
        if password:
            cursor2 = conn.cursor()
            cursor2.execute("UPDATE users SET role=%s, password=%s WHERE username=%s", (new_role, password, username))
            cursor2.close()
        else:
            cursor2 = conn.cursor()
            cursor2.execute("UPDATE users SET role=%s WHERE username=%s", (new_role, username))
            cursor2.close()

        conn.commit()
        logger.info("Admin updated user: %s", username)
        return jsonify({"success": True, "message": "User updated successfully", "unchanged": False})
    except Error as e:
        logger.exception("Error updating user")
        return jsonify({"success": False, "message": str(e)})
    finally:
        try:
            cursor.close()
        except Exception:
            pass
        try:
            conn.close()
        except Exception:
            pass


@app.route("/admin/delete-user", methods=["POST"])
def delete_user():
    if "username" not in session or session.get("role") != "admin":
        return jsonify({"success": False, "message": "Unauthorized"}), 403

    data = request.get_json() or {}
    username = data.get("username")

    if not username:
        return jsonify({"success": False, "message": "Missing username"})

    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM users WHERE username=%s", (username,))
        affected = cursor.rowcount
        conn.commit()
        if affected == 0:
            return jsonify({"success": False, "message": "User not found"})
        logger.info("Admin deleted user: %s", username)
        return jsonify({"success": True, "message": "User deleted successfully"})
    except Error as e:
        logger.exception("Error deleting user")
        return jsonify({"success": False, "message": str(e)})
    finally:
        try:
            cursor.close()
        except Exception:
            pass
        try:
            conn.close()
        except Exception:
            pass

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

if __name__ == "__main__":
    app.run(debug=True)