from datetime import datetime
from functools import wraps
import io
import os
import qrcode
from flask import Flask, jsonify, render_template, request, send_file, session
from werkzeug.security import check_password_hash, generate_password_hash

from db import (
    VALAS_CURRENCIES,
    generate_card_number,
    generate_emoney_number,
    get_connection,
    init_db,
    seed_user_banking_data,
)

app = Flask(__name__)
app.secret_key = os.environ.get("MBANKING_SECRET_KEY", "tesbank-dev-secret-key-2026")
init_db()

VALAS_RATES = {
    "USD": {"code": "USD", "name": "US Dollar", "symbol": "$", "flag": "🇺🇸", "buy_rate": 15750.0, "sell_rate": 15950.0, "mid_rate": 15850.0, "decimals": 2},
    "SGD": {"code": "SGD", "name": "Singapore Dollar", "symbol": "S$", "flag": "🇸🇬", "buy_rate": 11720.0, "sell_rate": 11900.0, "mid_rate": 11810.0, "decimals": 2},
    "EUR": {"code": "EUR", "name": "Euro", "symbol": "€", "flag": "🇪🇺", "buy_rate": 17050.0, "sell_rate": 17320.0, "mid_rate": 17185.0, "decimals": 2},
    "JPY": {"code": "JPY", "name": "Japanese Yen", "symbol": "¥", "flag": "🇯🇵", "buy_rate": 102.5, "sell_rate": 105.5, "mid_rate": 104.0, "decimals": 0},
    "AUD": {"code": "AUD", "name": "Australian Dollar", "symbol": "A$", "flag": "🇦🇺", "buy_rate": 10220.0, "sell_rate": 10420.0, "mid_rate": 10320.0, "decimals": 2},
    "GBP": {"code": "GBP", "name": "British Pound", "symbol": "£", "flag": "🇬🇧", "buy_rate": 19980.0, "sell_rate": 20320.0, "mid_rate": 20150.0, "decimals": 2},
    "MYR": {"code": "MYR", "name": "Malaysian Ringgit", "symbol": "RM", "flag": "🇲🇾", "buy_rate": 3510.0, "sell_rate": 3620.0, "mid_rate": 3565.0, "decimals": 2},
}


def _format_valas(code, amount):
    info = VALAS_RATES[code]
    decimals = info["decimals"]
    if decimals == 0:
        return f"{info['symbol']}{round(float(amount)):,}"
    return f"{info['symbol']}{float(amount):,.{decimals}f}"


def _format_idr(amount):
    return f"Rp {round(float(amount)):,}".replace(",", ".")


def _format_now_label():
    return datetime.now().strftime("Hari ini, %H:%M")


def _now_mysql():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _relative_updated_label(dt_val):
    try:
        dt = dt_val if isinstance(dt_val, datetime) else datetime.fromisoformat(str(dt_val))
        diff_sec = max(0, int((datetime.now() - dt).total_seconds()))
        if diff_sec < 60:
            return "Terakhir diperbarui baru saja"
        mins = diff_sec // 60
        if mins == 1:
            return "Terakhir diperbarui 1 mnt lalu."
        if mins < 60:
            return f"Terakhir diperbarui {mins} mnt lalu."
        hrs = mins // 60
        return f"Terakhir diperbarui {hrs} jam lalu."
    except Exception:
        return "Terakhir diperbarui 1 mnt lalu."


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user_id = session.get("user_id")
        if not user_id:
            return jsonify({"error": "Silakan login terlebih dahulu."}), 401
        return fn(user_id, *args, **kwargs)

    return wrapper


def _build_state(conn, user_id):
    with conn.cursor() as cur:
        cur.execute("SELECT id, username, full_name FROM users WHERE id = %s", (user_id,))
        user_row = cur.fetchone()
        cur.execute("SELECT * FROM accounts WHERE user_id = %s", (user_id,))
        account_row = cur.fetchone()
        if not user_row or not account_row:
            return None

        cur.execute("SELECT * FROM cards WHERE user_id = %s ORDER BY sort_order ASC, id ASC", (user_id,))
        cards_rows = cur.fetchall()
        cur.execute("SELECT * FROM transactions WHERE user_id = %s ORDER BY created_at DESC, id DESC", (user_id,))
        tx_rows = cur.fetchall()
        cur.execute("SELECT * FROM notifications WHERE user_id = %s ORDER BY id DESC", (user_id,))
        notif_rows = cur.fetchall()
        cur.execute("SELECT * FROM emoney_cards WHERE user_id = %s ORDER BY id ASC", (user_id,))
        emoney_rows = cur.fetchall()
        cur.execute("SELECT * FROM valas_wallets WHERE user_id = %s", (user_id,))
        valas_rows = cur.fetchall()

    account = {
        "id": account_row["id"],
        "user_id": account_row["user_id"],
        "holder_name": account_row["holder_name"],
        "account_type": account_row["account_type"],
        "account_number": account_row["account_number"],
        "balance": float(account_row["balance"]),
        "currency": account_row["currency"],
        "hide_balance": int(account_row["hide_balance"]),
        "updated_at": str(account_row["updated_at"]),
        "updated_label": _relative_updated_label(account_row["updated_at"]),
    }

    cards = []
    for c in cards_rows:
        monthly_limit = float(c["monthly_limit"])
        spent = float(c["spent_this_month"])
        limit_val = max(monthly_limit, 1.0)
        pct = min(100, round((spent / limit_val) * 100))
        cards.append(
            {
                "id": c["id"],
                "user_id": c["user_id"],
                "label": c["label"],
                "brand": c["brand"],
                "card_number_full": c["card_number_full"],
                "last4": c["last4"],
                "expiry": c["expiry"],
                "cvv": c["cvv"],
                "holder_name": c["holder_name"],
                "monthly_limit": monthly_limit,
                "spent_this_month": spent,
                "is_frozen": int(c["is_frozen"]),
                "theme": c["theme"],
                "sort_order": c["sort_order"],
                "spent_percent": pct,
                "masked_number": f"**** **** **** {c['last4']}",
            }
        )

    all_transactions = [
        {
            "id": t["id"],
            "user_id": t["user_id"],
            "card_id": t["card_id"],
            "title": t["title"],
            "subtitle_time": t["subtitle_time"],
            "amount": float(t["amount"]),
            "direction": t["direction"],
            "category": t["category"],
            "icon_type": t["icon_type"],
            "created_at": str(t["created_at"]),
        }
        for t in tx_rows
    ]

    home_transactions = [t for t in all_transactions if t["card_id"] is None]
    if len(home_transactions) < 3:
        home_transactions = all_transactions[:5]

    notifications = [
        {
            "id": n["id"],
            "title": n["title"],
            "message": n["message"],
            "time_label": n["time_label"],
            "is_read": int(n["is_read"]),
        }
        for n in notif_rows
    ]
    unread_count = sum(1 for n in notifications if not n["is_read"])

    total_income = sum(t["amount"] for t in all_transactions if t["direction"] == "credit")
    total_expense = sum(t["amount"] for t in all_transactions if t["direction"] == "debit")
    category_totals = {}
    for t in all_transactions:
        if t["direction"] == "debit":
            cat = t["category"]
            category_totals[cat] = round(category_totals.get(cat, 0.0) + t["amount"], 2)

    categories_sorted = [
        {
            "category": cat,
            "amount": amt,
            "percent": round((amt / total_expense) * 100) if total_expense > 0 else 0,
        }
        for cat, amt in sorted(category_totals.items(), key=lambda item: item[1], reverse=True)
    ]

    emoney_cards = []
    for em in emoney_rows:
        digits = "".join(ch for ch in em["card_number"] if ch.isdigit())
        emoney_cards.append(
            {
                "id": em["id"],
                "user_id": em["user_id"],
                "card_number": em["card_number"],
                "last4": digits[-4:] if len(digits) >= 4 else em["card_number"],
                "provider": em["provider"],
                "label": em["label"],
                "balance": float(em["balance"]),
                "last_checked_at": str(em["last_checked_at"]),
                "checked_label": _relative_updated_label(em["last_checked_at"]),
                "theme": em["theme"],
            }
        )

    valas_by_code = {row["currency_code"]: row for row in valas_rows}
    valas_wallets = []
    valas_total_idr = 0
    for code in VALAS_CURRENCIES:
        rate_info = VALAS_RATES[code]
        w = valas_by_code.get(code)
        bal = float(w["balance"]) if w else 0.0
        idr_val = round(bal * rate_info["mid_rate"])
        valas_total_idr += idr_val
        valas_wallets.append(
            {
                "currency_code": code,
                "name": rate_info["name"],
                "symbol": rate_info["symbol"],
                "flag": rate_info["flag"],
                "decimals": rate_info["decimals"],
                "balance": bal,
                "buy_rate": rate_info["buy_rate"],
                "sell_rate": rate_info["sell_rate"],
                "mid_rate": rate_info["mid_rate"],
                "idr_value": idr_val,
                "updated_at": str(w["updated_at"]) if w else account["updated_at"],
            }
        )

    return {
        "authenticated": True,
        "user": dict(user_row),
        "account": account,
        "cards": cards,
        "active_cards_count": sum(1 for c in cards if not c["is_frozen"]),
        "total_cards_count": len(cards),
        "emoney_cards": emoney_cards,
        "emoney_total_balance": round(sum(c["balance"] for c in emoney_cards)),
        "valas_wallets": valas_wallets,
        "valas_total_idr": valas_total_idr,
        "home_transactions": home_transactions[:5],
        "all_transactions": all_transactions,
        "notifications": notifications,
        "unread_notifications": unread_count,
        "analytics": {
            "total_income": round(total_income, 2),
            "total_expense": round(total_expense, 2),
            "net_flow": round(total_income - total_expense, 2),
            "categories": categories_sorted,
        },
    }


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/auth/status", methods=["GET"])
def api_auth_status():
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"authenticated": False})
    conn = get_connection()
    try:
        state = _build_state(conn, user_id)
        if not state:
            session.clear()
            return jsonify({"authenticated": False})
        return jsonify(state)
    finally:
        conn.close()


@app.route("/api/auth/login", methods=["POST"])
def api_auth_login():
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip().lower()
    password = data.get("password") or ""

    if not username or not password:
        return jsonify({"error": "Username dan password wajib diisi."}), 400

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM users WHERE LOWER(username) = %s", (username,))
            user = cur.fetchone()
        if not user or not check_password_hash(user["password_hash"], password):
            return jsonify({"error": "Username atau password salah."}), 401

        session["user_id"] = user["id"]
        return jsonify(_build_state(conn, user["id"]))
    finally:
        conn.close()


@app.route("/api/auth/register", methods=["POST"])
def api_auth_register():
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip().lower()
    password = data.get("password") or ""
    full_name = (data.get("full_name") or "").strip()

    if not username or len(username) < 3:
        return jsonify({"error": "Username minimal 3 karakter."}), 400
    if not password or len(password) < 4:
        return jsonify({"error": "Password minimal 4 karakter."}), 400
    if not full_name:
        full_name = username.title()

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM users WHERE LOWER(username) = %s", (username,))
            if cur.fetchone():
                return jsonify({"error": "Username sudah terdaftar."}), 409

            cur.execute(
                "INSERT INTO users (username, password_hash, full_name, created_at) VALUES (%s, %s, %s, %s)",
                (username, generate_password_hash(password), full_name, _now_mysql()),
            )
            new_user_id = cur.lastrowid

        seed_user_banking_data(conn, new_user_id, full_name, is_demo=False)
        conn.commit()
        session["user_id"] = new_user_id
        return jsonify(_build_state(conn, new_user_id))
    finally:
        conn.close()


@app.route("/api/auth/logout", methods=["POST"])
def api_auth_logout():
    session.clear()
    return jsonify({"authenticated": False})


@app.route("/api/state", methods=["GET"])
@login_required
def api_state(user_id):
    conn = get_connection()
    try:
        state = _build_state(conn, user_id)
        if not state:
            session.clear()
            return jsonify({"error": "Sesi tidak valid."}), 401
        return jsonify(state)
    finally:
        conn.close()


@app.route("/api/toggle-balance", methods=["POST"])
@login_required
def api_toggle_balance(user_id):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT hide_balance FROM accounts WHERE user_id = %s", (user_id,))
            row = cur.fetchone()
            new_val = 0 if row["hide_balance"] else 1
            cur.execute("UPDATE accounts SET hide_balance = %s WHERE user_id = %s", (new_val, user_id))
        conn.commit()
        return jsonify(_build_state(conn, user_id))
    finally:
        conn.close()


@app.route("/api/send-money", methods=["POST"])
@login_required
def api_send_money(user_id):
    data = request.get_json(silent=True) or {}
    recipient = (data.get("recipient") or "").strip()
    note = (data.get("note") or "Transfer").strip()
    try:
        amount = float(data.get("amount", 0))
    except (TypeError, ValueError):
        return jsonify({"error": "Nominal tidak valid."}), 400

    if not recipient:
        return jsonify({"error": "Nama atau rekening tujuan wajib diisi."}), 400
    if amount <= 0:
        return jsonify({"error": "Nominal harus lebih dari Rp 0."}), 400

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT balance FROM accounts WHERE user_id = %s", (user_id,))
            account = cur.fetchone()
            if amount > float(account["balance"]):
                return jsonify({"error": "Saldo tabungan tidak mencukupi."}), 400

            now_dt = _now_mysql()
            cur.execute(
                "UPDATE accounts SET balance = ROUND(balance - %s, 0), updated_at = %s WHERE user_id = %s",
                (amount, now_dt, user_id),
            )
            title = recipient if recipient.lower().startswith("to ") else f"To {recipient}"
            cur.execute(
                """
                INSERT INTO transactions (user_id, card_id, title, subtitle_time, amount, direction, category, icon_type, created_at)
                VALUES (%s, NULL, %s, %s, %s, 'debit', %s, 'arrow_out', %s)
                """,
                (user_id, title, _format_now_label(), round(amount), note or "Transfer", now_dt),
            )
            cur.execute(
                """
                INSERT INTO notifications (user_id, title, message, time_label, is_read)
                VALUES (%s, %s, %s, 'Baru saja', 0)
                """,
                (user_id, "Transfer Terkirim", f"Anda mengirim {_format_idr(amount)} {title}."),
            )
        conn.commit()
        return jsonify(_build_state(conn, user_id))
    finally:
        conn.close()


@app.route("/api/airtime", methods=["POST"])
@login_required
def api_airtime(user_id):
    data = request.get_json(silent=True) or {}
    provider = (data.get("provider") or "Telkomsel").strip()
    phone = (data.get("phone") or "").strip()
    bundle_type = (data.get("bundle_type") or "Pulsa").strip()
    try:
        amount = float(data.get("amount", 0))
    except (TypeError, ValueError):
        return jsonify({"error": "Nominal tidak valid."}), 400

    if not phone:
        return jsonify({"error": "Nomor HP wajib diisi."}), 400
    if amount <= 0:
        return jsonify({"error": "Nominal harus lebih dari Rp 0."}), 400

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT balance FROM accounts WHERE user_id = %s", (user_id,))
            account = cur.fetchone()
            if amount > float(account["balance"]):
                return jsonify({"error": "Saldo tidak mencukupi."}), 400

            now_dt = _now_mysql()
            cur.execute(
                "UPDATE accounts SET balance = ROUND(balance - %s, 0), updated_at = %s WHERE user_id = %s",
                (amount, now_dt, user_id),
            )
            cur.execute(
                """
                INSERT INTO transactions (user_id, card_id, title, subtitle_time, amount, direction, category, icon_type, created_at)
                VALUES (%s, NULL, %s, %s, %s, 'debit', %s, 'phone', %s)
                """,
                (user_id, f"{provider} ({phone[-4:]})", _format_now_label(), round(amount), bundle_type, now_dt),
            )
            cur.execute(
                """
                INSERT INTO notifications (user_id, title, message, time_label, is_read)
                VALUES (%s, %s, %s, 'Baru saja', 0)
                """,
                (user_id, "Isi Pulsa/Data Berhasil", f"{bundle_type} {_format_idr(amount)} ke {phone} berhasil."),
            )
        conn.commit()
        return jsonify(_build_state(conn, user_id))
    finally:
        conn.close()


@app.route("/api/pay-bills", methods=["POST"])
@login_required
def api_pay_bills(user_id):
    data = request.get_json(silent=True) or {}
    biller = (data.get("biller") or "").strip()
    reference = (data.get("reference") or "").strip()
    try:
        amount = float(data.get("amount", 0))
    except (TypeError, ValueError):
        return jsonify({"error": "Nominal tidak valid."}), 400

    if not biller or not reference:
        return jsonify({"error": "Penyedia tagihan dan nomor pelanggan wajib diisi."}), 400
    if amount <= 0:
        return jsonify({"error": "Nominal harus lebih dari Rp 0."}), 400

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT balance FROM accounts WHERE user_id = %s", (user_id,))
            account = cur.fetchone()
            if amount > float(account["balance"]):
                return jsonify({"error": "Saldo tidak mencukupi."}), 400

            now_dt = _now_mysql()
            cur.execute(
                "UPDATE accounts SET balance = ROUND(balance - %s, 0), updated_at = %s WHERE user_id = %s",
                (amount, now_dt, user_id),
            )
            cur.execute(
                """
                INSERT INTO transactions (user_id, card_id, title, subtitle_time, amount, direction, category, icon_type, created_at)
                VALUES (%s, NULL, %s, %s, %s, 'debit', 'Utilities', 'bolt', %s)
                """,
                (user_id, biller, _format_now_label(), round(amount), now_dt),
            )
            cur.execute(
                """
                INSERT INTO notifications (user_id, title, message, time_label, is_read)
                VALUES (%s, %s, %s, 'Baru saja', 0)
                """,
                (user_id, "Tagihan Dibayar", f"Pembayaran {_format_idr(amount)} ke {biller} (Ref: {reference}) berhasil."),
            )
        conn.commit()
        return jsonify(_build_state(conn, user_id))
    finally:
        conn.close()


@app.route("/api/qris/pay", methods=["POST"])
@login_required
def api_qris_pay(user_id):
    data = request.get_json(silent=True) or {}
    merchant = (data.get("merchant") or "").strip()
    card_id = data.get("card_id")
    try:
        amount = float(data.get("amount", 0))
    except (TypeError, ValueError):
        return jsonify({"error": "Nominal QRIS tidak valid."}), 400

    if not merchant:
        return jsonify({"error": "Nama merchant QRIS wajib diisi."}), 400
    if amount <= 0:
        return jsonify({"error": "Nominal pembayaran harus lebih dari Rp 0."}), 400

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT balance FROM accounts WHERE user_id = %s", (user_id,))
            account = cur.fetchone()
            if amount > float(account["balance"]):
                return jsonify({"error": "Saldo tidak mencukupi untuk pembayaran QRIS."}), 400

            selected_card_id = None
            if card_id:
                cur.execute("SELECT * FROM cards WHERE id = %s AND user_id = %s", (card_id, user_id))
                card = cur.fetchone()
                if not card:
                    return jsonify({"error": "Kartu tidak ditemukan."}), 404
                if card["is_frozen"]:
                    return jsonify({"error": "Kartu sedang dibekukan (Frozen)."}), 400
                if float(card["spent_this_month"]) + amount > float(card["monthly_limit"]):
                    return jsonify({"error": "Melebihi batas limit bulanan kartu."}), 400
                selected_card_id = card["id"]
                cur.execute(
                    "UPDATE cards SET spent_this_month = ROUND(spent_this_month + %s, 0) WHERE id = %s",
                    (amount, selected_card_id),
                )

            now_dt = _now_mysql()
            cur.execute(
                "UPDATE accounts SET balance = ROUND(balance - %s, 0), updated_at = %s WHERE user_id = %s",
                (amount, now_dt, user_id),
            )
            cur.execute(
                """
                INSERT INTO transactions (user_id, card_id, title, subtitle_time, amount, direction, category, icon_type, created_at)
                VALUES (%s, %s, %s, %s, %s, 'debit', 'QRIS', 'qris', %s)
                """,
                (user_id, selected_card_id, f"QRIS • {merchant}", _format_now_label(), round(amount), now_dt),
            )
            cur.execute(
                """
                INSERT INTO notifications (user_id, title, message, time_label, is_read)
                VALUES (%s, %s, %s, 'Baru saja', 0)
                """,
                (user_id, "Pembayaran QRIS Berhasil", f"Bayar {_format_idr(amount)} ke {merchant} via QRIS."),
            )
        conn.commit()
        return jsonify(_build_state(conn, user_id))
    finally:
        conn.close()


@app.route("/api/qris/tap", methods=["POST"])
@login_required
def api_qris_tap(user_id):
    data = request.get_json(silent=True) or {}
    terminal = (data.get("terminal") or "").strip()
    card_id = data.get("card_id")
    try:
        amount = float(data.get("amount", 0))
    except (TypeError, ValueError):
        return jsonify({"error": "Nominal QRIS Tap tidak valid."}), 400

    if not terminal:
        return jsonify({"error": "Terminal EDC / Gate wajib dipilih."}), 400
    if amount <= 0:
        return jsonify({"error": "Nominal pembayaran harus lebih dari Rp 0."}), 400

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT balance FROM accounts WHERE user_id = %s", (user_id,))
            account = cur.fetchone()
            if amount > float(account["balance"]):
                return jsonify({"error": "Saldo tidak mencukupi untuk QRIS Tap."}), 400

            selected_card_id = None
            if card_id:
                cur.execute("SELECT * FROM cards WHERE id = %s AND user_id = %s", (card_id, user_id))
                card = cur.fetchone()
                if not card:
                    return jsonify({"error": "Kartu tidak ditemukan."}), 404
                if card["is_frozen"]:
                    return jsonify({"error": "Kartu sedang dibekukan (Frozen). Aktifkan kartu terlebih dahulu."}), 400
                if float(card["spent_this_month"]) + amount > float(card["monthly_limit"]):
                    return jsonify({"error": "Melebihi batas limit bulanan kartu."}), 400
                selected_card_id = card["id"]
                cur.execute(
                    "UPDATE cards SET spent_this_month = ROUND(spent_this_month + %s, 0) WHERE id = %s",
                    (amount, selected_card_id),
                )

            now_dt = _now_mysql()
            cur.execute(
                "UPDATE accounts SET balance = ROUND(balance - %s, 0), updated_at = %s WHERE user_id = %s",
                (amount, now_dt, user_id),
            )
            cur.execute(
                """
                INSERT INTO transactions (user_id, card_id, title, subtitle_time, amount, direction, category, icon_type, created_at)
                VALUES (%s, %s, %s, %s, %s, 'debit', 'QRIS Tap', 'qris_tap', %s)
                """,
                (user_id, selected_card_id, f"QRIS Tap • {terminal}", _format_now_label(), round(amount), now_dt),
            )
            cur.execute(
                """
                INSERT INTO notifications (user_id, title, message, time_label, is_read)
                VALUES (%s, %s, %s, 'Baru saja', 0)
                """,
                (user_id, "QRIS Tap NFC Sukses", f"Tap NFC {_format_idr(amount)} di {terminal} berhasil."),
            )
        conn.commit()
        return jsonify(_build_state(conn, user_id))
    finally:
        conn.close()


@app.route("/api/qris/receive", methods=["POST"])
@login_required
def api_qris_receive(user_id):
    data = request.get_json(silent=True) or {}
    sender = (data.get("sender") or "Pelanggan QRIS").strip()
    try:
        amount = float(data.get("amount", 0))
    except (TypeError, ValueError):
        return jsonify({"error": "Nominal tidak valid."}), 400

    if amount <= 0:
        return jsonify({"error": "Nominal harus lebih dari Rp 0."}), 400

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            now_dt = _now_mysql()
            cur.execute(
                "UPDATE accounts SET balance = ROUND(balance + %s, 0), updated_at = %s WHERE user_id = %s",
                (amount, now_dt, user_id),
            )
            cur.execute(
                """
                INSERT INTO transactions (user_id, card_id, title, subtitle_time, amount, direction, category, icon_type, created_at)
                VALUES (%s, NULL, %s, %s, %s, 'credit', 'QRIS Masuk', 'qris', %s)
                """,
                (user_id, f"QRIS dari {sender}", _format_now_label(), round(amount), now_dt),
            )
            cur.execute(
                """
                INSERT INTO notifications (user_id, title, message, time_label, is_read)
                VALUES (%s, %s, %s, 'Baru saja', 0)
                """,
                (user_id, "Terima Dana QRIS", f"Dana {_format_idr(amount)} diterima dari {sender}."),
            )
        conn.commit()
        return jsonify(_build_state(conn, user_id))
    finally:
        conn.close()


@app.route("/api/qris/qr", methods=["GET"])
@login_required
def api_qris_qr(user_id):
    amount_raw = request.args.get("amount", "").strip()
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT holder_name, account_number FROM accounts WHERE user_id = %s", (user_id,))
            account = cur.fetchone()
    finally:
        conn.close()

    amt_part = ""
    if amount_raw:
        try:
            val = int(float(amount_raw))
            if val > 0:
                amt_part = f"540{len(str(val))}{val}"
        except ValueError:
            pass

    payload = (
        f"00020101021226590014ID.TESBANK.QRIS01189360091400{account['account_number']}"
        f"520459995303360{amt_part}5802ID5915{account['holder_name'][:15].upper()}6007JAKARTA6304A1B2"
    )
    img = qrcode.make(payload, box_size=8, border=2)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return send_file(buf, mimetype="image/png")


@app.route("/api/cards/<int:card_id>/topup", methods=["POST"])
@login_required
def api_card_topup(user_id, card_id):
    data = request.get_json(silent=True) or {}
    source = (data.get("source") or "Virtual Account").strip()
    try:
        amount = float(data.get("amount", 0))
    except (TypeError, ValueError):
        return jsonify({"error": "Nominal top up tidak valid."}), 400

    if amount <= 0:
        return jsonify({"error": "Nominal harus lebih dari Rp 0."}), 400

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM cards WHERE id = %s AND user_id = %s", (card_id, user_id))
            card = cur.fetchone()
            if not card:
                return jsonify({"error": "Kartu tidak ditemukan."}), 404
            if card["is_frozen"]:
                return jsonify({"error": "Kartu sedang dibekukan. Aktifkan kartu sebelum top up."}), 400

            now_dt = _now_mysql()
            cur.execute(
                "UPDATE accounts SET balance = ROUND(balance + %s, 0), updated_at = %s WHERE user_id = %s",
                (amount, now_dt, user_id),
            )
            cur.execute(
                """
                INSERT INTO transactions (user_id, card_id, title, subtitle_time, amount, direction, category, icon_type, created_at)
                VALUES (%s, %s, %s, %s, %s, 'credit', 'Top Up', 'plus', %s)
                """,
                (user_id, card_id, f"Top up via {source}", _format_now_label(), round(amount), now_dt),
            )
            cur.execute(
                """
                INSERT INTO notifications (user_id, title, message, time_label, is_read)
                VALUES (%s, %s, %s, 'Baru saja', 0)
                """,
                (user_id, "Top Up Berhasil", f"Saldo bertambah {_format_idr(amount)} via {source}."),
            )
        conn.commit()
        return jsonify(_build_state(conn, user_id))
    finally:
        conn.close()


@app.route("/api/cards/<int:card_id>/freeze", methods=["POST"])
@login_required
def api_card_freeze(user_id, card_id):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM cards WHERE id = %s AND user_id = %s", (card_id, user_id))
            card = cur.fetchone()
            if not card:
                return jsonify({"error": "Kartu tidak ditemukan."}), 404

            new_frozen = 0 if card["is_frozen"] else 1
            cur.execute("UPDATE cards SET is_frozen = %s WHERE id = %s AND user_id = %s", (new_frozen, card_id, user_id))
            status_text = "dibekukan" if new_frozen else "diaktifkan kembali"
            cur.execute(
                """
                INSERT INTO notifications (user_id, title, message, time_label, is_read)
                VALUES (%s, %s, %s, 'Baru saja', 0)
                """,
                (user_id, "Keamanan Kartu", f"{card['label']} (••{card['last4']}) telah {status_text}."),
            )
        conn.commit()
        return jsonify(_build_state(conn, user_id))
    finally:
        conn.close()


@app.route("/api/cards/<int:card_id>/limit", methods=["POST"])
@login_required
def api_card_limit(user_id, card_id):
    data = request.get_json(silent=True) or {}
    try:
        monthly_limit = float(data.get("monthly_limit", 0))
    except (TypeError, ValueError):
        return jsonify({"error": "Nominal limit tidak valid."}), 400

    if monthly_limit < 500000 or monthly_limit > 100000000:
        return jsonify({"error": "Limit bulanan harus antara Rp 500.000 dan Rp 100.000.000."}), 400

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM cards WHERE id = %s AND user_id = %s", (card_id, user_id))
            card = cur.fetchone()
            if not card:
                return jsonify({"error": "Kartu tidak ditemukan."}), 404
            cur.execute(
                "UPDATE cards SET monthly_limit = %s WHERE id = %s AND user_id = %s",
                (round(monthly_limit), card_id, user_id),
            )
        conn.commit()
        return jsonify(_build_state(conn, user_id))
    finally:
        conn.close()


@app.route("/api/cards", methods=["POST"])
@login_required
def api_add_card(user_id):
    data = request.get_json(silent=True) or {}
    label = (data.get("label") or "Virtual Card").strip()
    brand = (data.get("brand") or "mastercard").strip().lower()
    if brand not in ("mastercard", "visa"):
        brand = "mastercard"
    try:
        monthly_limit = float(data.get("monthly_limit", 5000000))
    except (TypeError, ValueError):
        monthly_limit = 5000000.0

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT holder_name FROM accounts WHERE user_id = %s", (user_id,))
            account = cur.fetchone()
            cur.execute("SELECT COALESCE(MAX(sort_order), 0) AS max_order FROM cards WHERE user_id = %s", (user_id,))
            max_order = cur.fetchone()["max_order"]
            full_num, last4, cvv = generate_card_number(brand)
            themes = ["dark-emerald", "slate-olive", "obsidian-teal"]
            theme = themes[max_order % len(themes)]
            cur.execute(
                """
                INSERT INTO cards (
                    user_id, label, brand, card_number_full, last4, expiry, cvv,
                    holder_name, monthly_limit, spent_this_month, is_frozen, theme, sort_order
                )
                VALUES (%s, %s, %s, %s, %s, '09/ 2030', %s, %s, %s, 0, 0, %s, %s)
                """,
                (user_id, label, brand, full_num, last4, cvv, account["holder_name"], round(monthly_limit), theme, max_order + 1),
            )
            cur.execute(
                """
                INSERT INTO notifications (user_id, title, message, time_label, is_read)
                VALUES (%s, %s, %s, 'Baru saja', 0)
                """,
                (user_id, "Kartu Baru Aktif", f"{label} berakhiran {last4} kini siap digunakan."),
            )
        conn.commit()
        return jsonify(_build_state(conn, user_id))
    finally:
        conn.close()


@app.route("/api/emoney/check", methods=["POST"])
@login_required
def api_emoney_check(user_id):
    data = request.get_json(silent=True) or {}
    card_id = data.get("card_id")
    raw_number = (data.get("card_number") or "").strip()
    provider = (data.get("provider") or "Mandiri e-Money").strip()
    label = (data.get("label") or "").strip()

    conn = get_connection()
    try:
        now_dt = _now_mysql()
        checked_card = None

        with conn.cursor() as cur:
            if card_id:
                cur.execute("SELECT * FROM emoney_cards WHERE id = %s AND user_id = %s", (card_id, user_id))
                card = cur.fetchone()
                if not card:
                    return jsonify({"error": "Kartu e-Money tidak ditemukan."}), 404
                cur.execute("UPDATE emoney_cards SET last_checked_at = %s WHERE id = %s", (now_dt, card_id))
                conn.commit()
                cur.execute("SELECT * FROM emoney_cards WHERE id = %s", (card_id,))
                checked_card = cur.fetchone()
            else:
                digits = "".join(ch for ch in raw_number if ch.isdigit())
                if len(digits) < 12 or len(digits) > 16:
                    return jsonify({"error": "Masukkan nomor kartu e-Money 12–16 digit."}), 400
                formatted = " ".join(digits[i : i + 4] for i in range(0, len(digits), 4))

                cur.execute(
                    "SELECT * FROM emoney_cards WHERE user_id = %s AND REPLACE(card_number, ' ', '') = %s",
                    (user_id, digits),
                )
                existing = cur.fetchone()
                if existing:
                    cur.execute("UPDATE emoney_cards SET last_checked_at = %s WHERE id = %s", (now_dt, existing["id"]))
                    conn.commit()
                    cur.execute("SELECT * FROM emoney_cards WHERE id = %s", (existing["id"],))
                    checked_card = cur.fetchone()
                else:
                    theme_map = {
                        "Mandiri e-Money": "emoney-gold",
                        "BCA Flazz": "emoney-blue",
                        "BNI TapCash": "emoney-orange",
                        "BRI Brizzi": "emoney-teal",
                    }
                    sim_balance = float(((int(digits[-6:]) % 46) + 5) * 10000)
                    card_label = label or f"{provider} ••{digits[-4:]}"
                    theme = theme_map.get(provider, "emoney-gold")
                    cur.execute(
                        """
                        INSERT INTO emoney_cards (user_id, card_number, provider, label, balance, last_checked_at, theme)
                        VALUES (%s, %s, %s, %s, %s, %s, %s)
                        """,
                        (user_id, formatted, provider, card_label, sim_balance, now_dt, theme),
                    )
                    new_id = cur.lastrowid
                    conn.commit()
                    cur.execute("SELECT * FROM emoney_cards WHERE id = %s", (new_id,))
                    checked_card = cur.fetchone()

        checked_digits = "".join(ch for ch in checked_card["card_number"] if ch.isdigit())
        checked_payload = {
            "id": checked_card["id"],
            "user_id": checked_card["user_id"],
            "card_number": checked_card["card_number"],
            "last4": checked_digits[-4:] if len(checked_digits) >= 4 else checked_card["card_number"],
            "provider": checked_card["provider"],
            "label": checked_card["label"],
            "balance": float(checked_card["balance"]),
            "last_checked_at": str(checked_card["last_checked_at"]),
            "checked_label": _relative_updated_label(checked_card["last_checked_at"]),
            "theme": checked_card["theme"],
        }

        state = _build_state(conn, user_id)
        state["checked_emoney"] = checked_payload
        return jsonify(state)
    finally:
        conn.close()


@app.route("/api/emoney/topup", methods=["POST"])
@login_required
def api_emoney_topup(user_id):
    data = request.get_json(silent=True) or {}
    card_id = data.get("card_id")
    try:
        amount = float(data.get("amount", 0))
    except (TypeError, ValueError):
        return jsonify({"error": "Nominal top up e-Money tidak valid."}), 400

    if not card_id:
        return jsonify({"error": "Pilih kartu e-Money terlebih dahulu."}), 400
    if amount < 10000:
        return jsonify({"error": "Minimal top up e-Money adalah Rp 10.000."}), 400
    if amount > 5000000:
        return jsonify({"error": "Maksimal top up e-Money per transaksi Rp 5.000.000."}), 400

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM emoney_cards WHERE id = %s AND user_id = %s", (card_id, user_id))
            card = cur.fetchone()
            if not card:
                return jsonify({"error": "Kartu e-Money tidak ditemukan."}), 404

            cur.execute("SELECT balance FROM accounts WHERE user_id = %s", (user_id,))
            account = cur.fetchone()
            if amount > float(account["balance"]):
                return jsonify({"error": "Saldo tabungan utama tidak mencukupi."}), 400

            now_dt = _now_mysql()
            cur.execute(
                "UPDATE accounts SET balance = ROUND(balance - %s, 0), updated_at = %s WHERE user_id = %s",
                (amount, now_dt, user_id),
            )
            cur.execute(
                "UPDATE emoney_cards SET balance = ROUND(balance + %s, 0), last_checked_at = %s WHERE id = %s",
                (amount, now_dt, card_id),
            )
            digits = "".join(ch for ch in card["card_number"] if ch.isdigit())
            last4 = digits[-4:] if len(digits) >= 4 else card["card_number"]
            cur.execute(
                """
                INSERT INTO transactions (user_id, card_id, title, subtitle_time, amount, direction, category, icon_type, created_at)
                VALUES (%s, NULL, %s, %s, %s, 'debit', 'e-Money', 'emoney', %s)
                """,
                (user_id, f"Top Up {card['provider']} ••{last4}", _format_now_label(), round(amount), now_dt),
            )
            cur.execute(
                """
                INSERT INTO notifications (user_id, title, message, time_label, is_read)
                VALUES (%s, %s, %s, 'Baru saja', 0)
                """,
                (
                    user_id,
                    "Top Up e-Money Berhasil",
                    f"Saldo {card['provider']} ••{last4} bertambah {_format_idr(amount)}.",
                ),
            )
        conn.commit()
        return jsonify(_build_state(conn, user_id))
    finally:
        conn.close()


@app.route("/api/emoney/add", methods=["POST"])
@login_required
def api_emoney_add(user_id):
    data = request.get_json(silent=True) or {}
    provider = (data.get("provider") or "Mandiri e-Money").strip()
    label = (data.get("label") or "").strip()
    raw_number = (data.get("card_number") or "").strip()

    if raw_number:
        digits = "".join(ch for ch in raw_number if ch.isdigit())
        if len(digits) < 12 or len(digits) > 16:
            return jsonify({"error": "Nomor kartu e-Money harus 12–16 digit."}), 400
        formatted = " ".join(digits[i : i + 4] for i in range(0, len(digits), 4))
    else:
        formatted = generate_emoney_number(provider)
        digits = "".join(ch for ch in formatted if ch.isdigit())

    theme_map = {
        "Mandiri e-Money": "emoney-gold",
        "BCA Flazz": "emoney-blue",
        "BNI TapCash": "emoney-orange",
        "BRI Brizzi": "emoney-teal",
    }
    card_label = label or f"{provider} ••{digits[-4:]}"
    theme = theme_map.get(provider, "emoney-gold")
    now_dt = _now_mysql()

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id FROM emoney_cards WHERE user_id = %s AND REPLACE(card_number, ' ', '') = %s",
                (user_id, digits),
            )
            if cur.fetchone():
                return jsonify({"error": "Kartu e-Money tersebut sudah terdaftar."}), 409

            cur.execute(
                """
                INSERT INTO emoney_cards (user_id, card_number, provider, label, balance, last_checked_at, theme)
                VALUES (%s, %s, %s, %s, 0, %s, %s)
                """,
                (user_id, formatted, provider, card_label, now_dt, theme),
            )
        conn.commit()
        return jsonify(_build_state(conn, user_id))
    finally:
        conn.close()


@app.route("/api/valas/rates", methods=["GET"])
def api_valas_rates():
    return jsonify({"rates": [VALAS_RATES[c] for c in VALAS_CURRENCIES]})


@app.route("/api/valas/exchange", methods=["POST"])
@login_required
def api_valas_exchange(user_id):
    data = request.get_json(silent=True) or {}
    action = (data.get("action") or "buy").strip().lower()
    currency = (data.get("currency") or "").strip().upper()

    if action not in ("buy", "sell"):
        return jsonify({"error": "Tipe transaksi Valas harus Beli atau Jual."}), 400
    if currency not in VALAS_RATES:
        return jsonify({"error": "Mata uang Valas tidak didukung."}), 400

    try:
        foreign_amount = float(data.get("amount", 0))
    except (TypeError, ValueError):
        return jsonify({"error": "Nominal Valas tidak valid."}), 400

    info = VALAS_RATES[currency]
    decimals = info["decimals"]
    foreign_amount = round(foreign_amount, decimals)
    if foreign_amount <= 0:
        return jsonify({"error": "Nominal Valas harus lebih dari 0."}), 400

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT balance FROM accounts WHERE user_id = %s", (user_id,))
            account = cur.fetchone()
            cur.execute(
                "SELECT * FROM valas_wallets WHERE user_id = %s AND currency_code = %s", (user_id, currency)
            )
            wallet = cur.fetchone()
            current_valas = float(wallet["balance"]) if wallet else 0.0
            now_dt = _now_mysql()

            if action == "buy":
                rate = info["sell_rate"]
                idr_total = round(foreign_amount * rate)
                if idr_total <= 0:
                    return jsonify({"error": "Nominal konversi Rupiah terlalu kecil."}), 400
                if idr_total > float(account["balance"]):
                    return jsonify({"error": "Saldo Rupiah tidak mencukupi untuk membeli Valas."}), 400

                cur.execute(
                    "UPDATE accounts SET balance = ROUND(balance - %s, 0), updated_at = %s WHERE user_id = %s",
                    (idr_total, now_dt, user_id),
                )
                new_valas = round(current_valas + foreign_amount, decimals)
                if wallet:
                    cur.execute(
                        "UPDATE valas_wallets SET balance = %s, updated_at = %s WHERE id = %s",
                        (new_valas, now_dt, wallet["id"]),
                    )
                else:
                    cur.execute(
                        "INSERT INTO valas_wallets (user_id, currency_code, balance, updated_at) VALUES (%s, %s, %s, %s)",
                        (user_id, currency, new_valas, now_dt),
                    )
                formatted_fx = _format_valas(currency, foreign_amount)
                cur.execute(
                    """
                    INSERT INTO transactions (user_id, card_id, title, subtitle_time, amount, direction, category, icon_type, created_at)
                    VALUES (%s, NULL, %s, %s, %s, 'debit', 'Valas', 'valas', %s)
                    """,
                    (user_id, f"Beli {currency} ({formatted_fx})", _format_now_label(), idr_total, now_dt),
                )
                cur.execute(
                    """
                    INSERT INTO notifications (user_id, title, message, time_label, is_read)
                    VALUES (%s, %s, %s, 'Baru saja', 0)
                    """,
                    (
                        user_id,
                        f"Pembelian {currency} Berhasil",
                        f"Anda membeli {formatted_fx} senilai {_format_idr(idr_total)} (Kurs Rp {rate:,.0f}).",
                    ),
                )
            else:
                rate = info["buy_rate"]
                if foreign_amount > current_valas + 1e-9:
                    return jsonify({"error": f"Saldo {currency} Anda tidak mencukupi."}), 400
                idr_total = round(foreign_amount * rate)
                if idr_total <= 0:
                    return jsonify({"error": "Nominal konversi Rupiah terlalu kecil."}), 400

                new_valas = max(0.0, round(current_valas - foreign_amount, decimals))
                cur.execute(
                    "UPDATE valas_wallets SET balance = %s, updated_at = %s WHERE user_id = %s AND currency_code = %s",
                    (new_valas, now_dt, user_id, currency),
                )
                cur.execute(
                    "UPDATE accounts SET balance = ROUND(balance + %s, 0), updated_at = %s WHERE user_id = %s",
                    (idr_total, now_dt, user_id),
                )
                formatted_fx = _format_valas(currency, foreign_amount)
                cur.execute(
                    """
                    INSERT INTO transactions (user_id, card_id, title, subtitle_time, amount, direction, category, icon_type, created_at)
                    VALUES (%s, NULL, %s, %s, %s, 'credit', 'Valas', 'valas', %s)
                    """,
                    (user_id, f"Jual {currency} ({formatted_fx})", _format_now_label(), idr_total, now_dt),
                )
                cur.execute(
                    """
                    INSERT INTO notifications (user_id, title, message, time_label, is_read)
                    VALUES (%s, %s, %s, 'Baru saja', 0)
                    """,
                    (
                        user_id,
                        f"Penjualan {currency} Berhasil",
                        f"Anda menjual {formatted_fx} dan menerima {_format_idr(idr_total)} (Kurs Rp {rate:,.0f}).",
                    ),
                )

        conn.commit()
        return jsonify(_build_state(conn, user_id))
    finally:
        conn.close()


@app.route("/api/notifications/read", methods=["POST"])
@login_required
def api_notifications_read(user_id):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("UPDATE notifications SET is_read = 1 WHERE user_id = %s", (user_id,))
        conn.commit()
        return jsonify(_build_state(conn, user_id))
    finally:
        conn.close()


@app.route("/api/settings", methods=["POST"])
@login_required
def api_update_settings(user_id):
    data = request.get_json(silent=True) or {}
    holder_name = (data.get("holder_name") or "").strip()
    if not holder_name:
        return jsonify({"error": "Nama pemilik akun tidak boleh kosong."}), 400

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("UPDATE users SET full_name = %s WHERE id = %s", (holder_name, user_id))
            cur.execute("UPDATE accounts SET holder_name = %s WHERE user_id = %s", (holder_name, user_id))
            cur.execute("UPDATE cards SET holder_name = %s WHERE user_id = %s", (holder_name, user_id))
        conn.commit()
        return jsonify(_build_state(conn, user_id))
    finally:
        conn.close()


@app.route("/api/reset", methods=["POST"])
@login_required
def api_reset(user_id):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT username, full_name FROM users WHERE id = %s", (user_id,))
            user = cur.fetchone()
            cur.execute("DELETE FROM transactions WHERE user_id = %s", (user_id,))
            cur.execute("DELETE FROM notifications WHERE user_id = %s", (user_id,))
            cur.execute("DELETE FROM cards WHERE user_id = %s", (user_id,))
            cur.execute("DELETE FROM emoney_cards WHERE user_id = %s", (user_id,))
            cur.execute("DELETE FROM valas_wallets WHERE user_id = %s", (user_id,))
            cur.execute("DELETE FROM accounts WHERE user_id = %s", (user_id,))
        seed_user_banking_data(conn, user_id, user["full_name"], is_demo=(user["username"] == "kelly"))
        conn.commit()
        return jsonify(_build_state(conn, user_id))
    finally:
        conn.close()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
