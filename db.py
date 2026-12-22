import os
import random
from datetime import datetime
import pymysql
from pymysql.cursors import DictCursor
from werkzeug.security import generate_password_hash

MYSQL_HOST = os.environ.get("MYSQL_HOST", "127.0.0.1")
MYSQL_PORT = int(os.environ.get("MYSQL_PORT", "3306"))
MYSQL_USER = os.environ.get("MYSQL_USER", "root")
MYSQL_PASSWORD = os.environ.get("MYSQL_PASSWORD", "")
MYSQL_DATABASE = os.environ.get("MYSQL_DATABASE", "mbanking_db")


def _get_server_connection():
    return pymysql.connect(
        host=MYSQL_HOST,
        port=MYSQL_PORT,
        user=MYSQL_USER,
        password=MYSQL_PASSWORD,
        charset="utf8mb4",
        cursorclass=DictCursor,
        autocommit=False,
    )


def get_connection():
    return pymysql.connect(
        host=MYSQL_HOST,
        port=MYSQL_PORT,
        user=MYSQL_USER,
        password=MYSQL_PASSWORD,
        database=MYSQL_DATABASE,
        charset="utf8mb4",
        cursorclass=DictCursor,
        autocommit=False,
    )


def generate_card_number(brand="mastercard"):
    prefix = "5399" if brand == "mastercard" else "4532"
    groups = [prefix] + [f"{random.randint(1000, 9999)}" for _ in range(3)]
    full = " ".join(groups)
    return full, groups[-1], f"{random.randint(100, 999)}"


def generate_account_number():
    return "00" + "".join(str(random.randint(0, 9)) for _ in range(8))


def generate_emoney_number(provider="Mandiri e-Money"):
    prefix_map = {
        "Mandiri e-Money": "6032",
        "BCA Flazz": "7560",
        "BNI TapCash": "7546",
        "BRI Brizzi": "6013",
    }
    prefix = prefix_map.get(provider, "6032")
    groups = [prefix] + [f"{random.randint(1000, 9999)}" for _ in range(3)]
    return " ".join(groups)


VALAS_CURRENCIES = ["USD", "SGD", "EUR", "JPY", "AUD", "GBP", "MYR"]


def seed_emoney_data(conn, user_id, is_demo=False):
    now_dt = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if is_demo:
        emoney_seed = [
            (user_id, "6032 9810 4421 8890", "Mandiri e-Money", "e-Money Tol & KRL", 245500.0, now_dt, "emoney-gold"),
            (user_id, "7560 1182 9304 5120", "BCA Flazz", "Flazz Belanja", 112000.0, now_dt, "emoney-blue"),
        ]
    else:
        emoney_seed = [
            (user_id, generate_emoney_number("Mandiri e-Money"), "Mandiri e-Money", "e-Money Utama", 100000.0, now_dt, "emoney-gold"),
        ]
    with conn.cursor() as cur:
        cur.executemany(
            """
            INSERT INTO emoney_cards (user_id, card_number, provider, label, balance, last_checked_at, theme)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            emoney_seed,
        )


def seed_valas_data(conn, user_id, is_demo=False):
    now_dt = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    demo_balances = {
        "USD": 1250.0,
        "SGD": 840.0,
        "EUR": 320.0,
        "JPY": 35000.0,
        "AUD": 0.0,
        "GBP": 0.0,
        "MYR": 450.0,
    }
    rows = [
        (user_id, code, demo_balances.get(code, 0.0) if is_demo else 0.0, now_dt)
        for code in VALAS_CURRENCIES
    ]
    with conn.cursor() as cur:
        cur.executemany(
            """
            INSERT IGNORE INTO valas_wallets (user_id, currency_code, balance, updated_at)
            VALUES (%s, %s, %s, %s)
            """,
            rows,
        )


def seed_user_banking_data(conn, user_id, full_name, is_demo=False):
    now_dt = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with conn.cursor() as cur:
        if is_demo:
            acct_num = "0012482983"
            balance = 15245000.0
        else:
            acct_num = generate_account_number()
            balance = 5000000.0

        cur.execute(
            """
            INSERT INTO accounts (user_id, holder_name, account_type, account_number, balance, currency, hide_balance, updated_at)
            VALUES (%s, %s, %s, %s, %s, 'Rp', 0, %s)
            """,
            (user_id, full_name, "SAVINGS ACCOUNT", acct_num, balance, now_dt),
        )

        if is_demo:
            cards_seed = [
                (
                    user_id,
                    "Physical Card",
                    "mastercard",
                    "5399 4812 9045 2038",
                    "2038",
                    "05/ 2029",
                    "482",
                    full_name,
                    15245000.0,
                    8545000.0,
                    0,
                    "dark-emerald",
                    1,
                ),
                (
                    user_id,
                    "Virtual Card",
                    "mastercard",
                    "5240 8819 3012 8841",
                    "8841",
                    "11/ 2028",
                    "914",
                    full_name,
                    5000000.0,
                    1240000.0,
                    0,
                    "slate-olive",
                    2,
                ),
                (
                    user_id,
                    "Travel Card",
                    "visa",
                    "4532 7710 6621 4190",
                    "4190",
                    "08/ 2030",
                    "307",
                    full_name,
                    8000000.0,
                    2150000.0,
                    0,
                    "obsidian-teal",
                    3,
                ),
            ]
        else:
            c1, l1, cvv1 = generate_card_number("mastercard")
            c2, l2, cvv2 = generate_card_number("mastercard")
            c3, l3, cvv3 = generate_card_number("visa")
            cards_seed = [
                (user_id, "Physical Card", "mastercard", c1, l1, "05/ 2029", cvv1, full_name, 10000000.0, 0.0, 0, "dark-emerald", 1),
                (user_id, "Virtual Card", "mastercard", c2, l2, "11/ 2029", cvv2, full_name, 5000000.0, 0.0, 0, "slate-olive", 2),
                (user_id, "Travel Card", "visa", c3, l3, "08/ 2030", cvv3, full_name, 8000000.0, 0.0, 0, "obsidian-teal", 3),
            ]

        cur.executemany(
            """
            INSERT INTO cards (
                user_id, label, brand, card_number_full, last4, expiry, cvv,
                holder_name, monthly_limit, spent_this_month, is_frozen, theme, sort_order
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            cards_seed,
        )

        cur.execute("SELECT id FROM cards WHERE user_id = %s ORDER BY sort_order ASC", (user_id,))
        user_cards = cur.fetchall()
        c1_id = user_cards[0]["id"]
        c2_id = user_cards[1]["id"]
        c3_id = user_cards[2]["id"]

        if is_demo:
            tx_seed = [
                (user_id, None, "From Luke Kamaru", "Hari ini, 13:00", 500000.0, "credit", "Received", "arrow_in", "2026-12-09 13:00:00"),
                (user_id, None, "To John Chris", "Hari ini, 12:45", 50000.0, "debit", "Debit", "arrow_out", "2026-12-09 12:45:00"),
                (user_id, None, "X Payout", "Hari ini, 12:15", 1475000.0, "credit", "Income", "x", "2026-12-09 12:15:00"),
                (user_id, c1_id, "Apple Music", "Hari ini, 11:30", 55000.0, "debit", "Subscription", "apple_music", "2026-12-09 11:30:00"),
                (user_id, c1_id, "Uber Eats", "Hari ini, 09:23", 78000.0, "debit", "Food", "uber_eats", "2026-12-09 09:23:00"),
                (user_id, c1_id, "Amazon Prime", "Kemarin, 18:40", 89000.0, "debit", "Subscription", "amazon_prime", "2026-12-08 18:40:00"),
                (user_id, c2_id, "Figma Pro", "Kemarin, 14:10", 240000.0, "debit", "Subscription", "card", "2026-12-08 14:10:00"),
                (user_id, c3_id, "Garuda Indonesia", "7 Des, 16:05", 2150000.0, "debit", "Travel", "card", "2026-12-07 16:05:00"),
            ]
            notif_seed = [
                (user_id, "Dana Masuk", "Luke Kamaru mengirim Rp 500.000 ke rekening Anda.", "1 menit lalu", 0),
                (user_id, "Payout Diterima", "X Payout sebesar Rp 1.475.000 telah masuk.", "45 menit lalu", 0),
                (user_id, "Transaksi Kartu", "Apple Music Rp 55.000 pada Physical Card ••2038.", "2 jam lalu", 1),
            ]
        else:
            tx_seed = [
                (user_id, None, "Saldo Awal Akun", "Baru saja", 5000000.0, "credit", "Income", "plus", now_dt),
            ]
            notif_seed = [
                (user_id, "Selamat Datang!", f"Akun Tabungan {acct_num} aktif dengan saldo awal Rp 5.000.000.", "Baru saja", 0),
            ]

        cur.executemany(
            """
            INSERT INTO transactions (user_id, card_id, title, subtitle_time, amount, direction, category, icon_type, created_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            tx_seed,
        )
        cur.executemany(
            """
            INSERT INTO notifications (user_id, title, message, time_label, is_read)
            VALUES (%s, %s, %s, %s, %s)
            """,
            notif_seed,
        )
    seed_emoney_data(conn, user_id, is_demo=is_demo)
    seed_valas_data(conn, user_id, is_demo=is_demo)


def init_db(force_reset=False):
    srv = _get_server_connection()
    try:
        with srv.cursor() as cur:
            if force_reset:
                cur.execute(f"DROP DATABASE IF EXISTS `{MYSQL_DATABASE}`")
            cur.execute(
                f"CREATE DATABASE IF NOT EXISTS `{MYSQL_DATABASE}` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
        srv.commit()
    finally:
        srv.close()

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    username VARCHAR(64) NOT NULL UNIQUE,
                    password_hash VARCHAR(255) NOT NULL,
                    full_name VARCHAR(120) NOT NULL,
                    created_at DATETIME NOT NULL
                ) ENGINE=InnoDB
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS accounts (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT NOT NULL UNIQUE,
                    holder_name VARCHAR(120) NOT NULL,
                    account_type VARCHAR(60) NOT NULL,
                    account_number VARCHAR(32) NOT NULL,
                    balance DECIMAL(15, 2) NOT NULL DEFAULT 0.00,
                    currency VARCHAR(10) NOT NULL DEFAULT 'Rp',
                    hide_balance TINYINT(1) NOT NULL DEFAULT 0,
                    updated_at DATETIME NOT NULL,
                    CONSTRAINT fk_accounts_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                ) ENGINE=InnoDB
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS cards (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT NOT NULL,
                    label VARCHAR(80) NOT NULL,
                    brand VARCHAR(30) NOT NULL DEFAULT 'mastercard',
                    card_number_full VARCHAR(32) NOT NULL,
                    last4 VARCHAR(8) NOT NULL,
                    expiry VARCHAR(16) NOT NULL,
                    cvv VARCHAR(8) NOT NULL,
                    holder_name VARCHAR(120) NOT NULL,
                    monthly_limit DECIMAL(15, 2) NOT NULL,
                    spent_this_month DECIMAL(15, 2) NOT NULL DEFAULT 0.00,
                    is_frozen TINYINT(1) NOT NULL DEFAULT 0,
                    theme VARCHAR(40) NOT NULL DEFAULT 'dark-emerald',
                    sort_order INT NOT NULL DEFAULT 0,
                    CONSTRAINT fk_cards_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                ) ENGINE=InnoDB
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS transactions (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT NOT NULL,
                    card_id INT NULL,
                    title VARCHAR(160) NOT NULL,
                    subtitle_time VARCHAR(64) NOT NULL,
                    amount DECIMAL(15, 2) NOT NULL,
                    direction ENUM('credit', 'debit') NOT NULL,
                    category VARCHAR(60) NOT NULL,
                    icon_type VARCHAR(40) NOT NULL,
                    created_at DATETIME NOT NULL,
                    CONSTRAINT fk_tx_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                    CONSTRAINT fk_tx_card FOREIGN KEY (card_id) REFERENCES cards(id) ON DELETE SET NULL
                ) ENGINE=InnoDB
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS notifications (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT NOT NULL,
                    title VARCHAR(120) NOT NULL,
                    message VARCHAR(255) NOT NULL,
                    time_label VARCHAR(64) NOT NULL,
                    is_read TINYINT(1) NOT NULL DEFAULT 0,
                    CONSTRAINT fk_notif_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                ) ENGINE=InnoDB
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS emoney_cards (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT NOT NULL,
                    card_number VARCHAR(32) NOT NULL,
                    provider VARCHAR(60) NOT NULL,
                    label VARCHAR(80) NOT NULL,
                    balance DECIMAL(15, 2) NOT NULL DEFAULT 0.00,
                    last_checked_at DATETIME NOT NULL,
                    theme VARCHAR(40) NOT NULL DEFAULT 'emoney-gold',
                    CONSTRAINT fk_emoney_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                ) ENGINE=InnoDB
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS valas_wallets (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT NOT NULL,
                    currency_code VARCHAR(10) NOT NULL,
                    balance DECIMAL(15, 2) NOT NULL DEFAULT 0.00,
                    updated_at DATETIME NOT NULL,
                    UNIQUE KEY uq_valas_user_ccy (user_id, currency_code),
                    CONSTRAINT fk_valas_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                ) ENGINE=InnoDB
                """
            )

            cur.execute("SELECT COUNT(*) AS total FROM users")
            existing_user = cur.fetchone()["total"]
            if existing_user == 0:
                now_dt = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                cur.execute(
                    """
                    INSERT INTO users (username, password_hash, full_name, created_at)
                    VALUES (%s, %s, %s, %s)
                    """,
                    ("kelly", generate_password_hash("123456"), "Kelly Victor", now_dt),
                )
                demo_user_id = cur.lastrowid
                seed_user_banking_data(conn, demo_user_id, "Kelly Victor", is_demo=True)
            else:
                cur.execute("SELECT id, username FROM users")
                all_users = cur.fetchall()
                for u in all_users:
                    uid = u["id"]
                    is_demo_user = u["username"] == "kelly"
                    cur.execute("SELECT COUNT(*) AS cnt FROM emoney_cards WHERE user_id = %s", (uid,))
                    if cur.fetchone()["cnt"] == 0:
                        seed_emoney_data(conn, uid, is_demo=is_demo_user)
                    cur.execute("SELECT COUNT(*) AS cnt FROM valas_wallets WHERE user_id = %s", (uid,))
                    if cur.fetchone()["cnt"] == 0:
                        seed_valas_data(conn, uid, is_demo=is_demo_user)

        conn.commit()
    finally:
        conn.close()
