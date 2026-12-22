let appState = null;
let currentView = "home";
let activeCardIndex = 0;
let revealCardNumber = false;
let toastTimer = null;
let isPreloginQrisMode = false;
let lastCheckedEmoney = null;
let valasAction = "buy";
let selectedValasCurrency = "USD";

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function formatRupiahNumber(amount) {
  return Math.round(Number(amount || 0)).toLocaleString("id-ID");
}

function formatRupiah(amount) {
  return `Rp ${formatRupiahNumber(amount)}`;
}

function formatValasValue(code, amount, decimals = 2, symbol = "") {
  const num = Number(amount || 0);
  const formatted = num.toLocaleString("en-US", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
  return symbol ? `${symbol}${formatted}` : `${formatted} ${code}`;
}

function showToast(msg) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.classList.remove("hidden");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.add("hidden"), 2600);
}

function showAuthScreen() {
  appState = null;
  isPreloginQrisMode = false;
  lastCheckedEmoney = null;
  document.getElementById("qrisPreloginBanner")?.classList.add("hidden");
  document.getElementById("qrisReceiveLoginNotice")?.classList.add("hidden");
  document.getElementById("qrisReceiveAuthContent")?.classList.remove("hidden");
  document.getElementById("bottomNav")?.classList.remove("hidden");
  document.getElementById("authScreen").classList.remove("hidden");
  document.getElementById("appShell").classList.add("hidden");
}

function showAppShell() {
  document.getElementById("authScreen").classList.add("hidden");
  document.getElementById("appShell").classList.remove("hidden");
  if (!isPreloginQrisMode) {
    document.getElementById("bottomNav")?.classList.remove("hidden");
    document.getElementById("qrisPreloginBanner")?.classList.add("hidden");
    document.getElementById("qrisReceiveLoginNotice")?.classList.add("hidden");
    document.getElementById("qrisReceiveAuthContent")?.classList.remove("hidden");
  }
}

async function apiRequest(url, options = {}) {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await res.json();
  if (res.status === 401 && !url.startsWith("/api/auth/")) {
    showAuthScreen();
    throw new Error(data.error || "Sesi berakhir, silakan masuk kembali.");
  }
  if (!res.ok) {
    throw new Error(data.error || "Permintaan gagal.");
  }
  return data;
}

function switchAuthMode(mode) {
  const isLogin = mode === "login";
  document.getElementById("tabLogin").classList.toggle("active", isLogin);
  document.getElementById("tabRegister").classList.toggle("active", !isLogin);
  document.getElementById("loginForm").classList.toggle("hidden", !isLogin);
  document.getElementById("registerForm").classList.toggle("hidden", isLogin);
  document.getElementById("loginError").classList.add("hidden");
  document.getElementById("registerError").classList.add("hidden");
}

function togglePasswordField(inputId) {
  const el = document.getElementById(inputId);
  if (!el) return;
  el.type = el.type === "password" ? "text" : "password";
}

function getGreetingPrefix() {
  const hr = new Date().getHours();
  if (hr < 11) return "Selamat Pagi,";
  if (hr < 15) return "Selamat Siang,";
  if (hr < 19) return "Selamat Sore,";
  return "Selamat Malam,";
}

function txIconMarkup(iconType) {
  switch (iconType) {
    case "arrow_in":
      return `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M17 7 7 17"/><path d="M16 17H7V8"/></svg>`;
    case "arrow_out":
      return `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M7 17 17 7"/><path d="M8 7h9v9"/></svg>`;
    case "x":
      return `<svg viewBox="0 0 24 24" fill="currentColor"><path d="M18.24 3H21l-6.56 7.5L22 21h-6.06l-4.74-6.2L5.77 21H3l7.02-8.02L2.8 3h6.21l4.29 5.67L18.24 3Zm-1.06 16.2h1.68L8.04 4.7H6.24l10.94 14.5Z"/></svg>`;
    case "apple_music":
      return `<svg viewBox="0 0 24 24" fill="currentColor"><path d="M17 3.5v11.05a3.25 3.25 0 1 1-1.5-2.74V7.3l-6 1.35v7.9a3.25 3.25 0 1 1-1.5-2.74V6.2a1 1 0 0 1 .78-.98l7-1.57A1 1 0 0 1 17 3.5Z"/></svg>`;
    case "uber_eats":
      return `<span>Uber<br/>Eats</span>`;
    case "amazon_prime":
      return `<span>prime</span>`;
    case "bolt":
      return `<svg viewBox="0 0 24 24" fill="currentColor"><path d="M13 2 4.5 13.5H11L10 22l8.5-11.5H12L13 2Z"/></svg>`;
    case "phone":
      return `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="6" y="2" width="12" height="20" rx="2.5"/><path d="M11 18h2"/></svg>`;
    case "plus":
      return `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><path d="M12 5v14M5 12h14"/></svg>`;
    case "qris":
      return `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><path d="M14 14h3v3h-3zM18 18h3v3h-3z"/></svg>`;
    case "qris_tap":
      return `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M6 8.32a7.43 7.43 0 0 1 0 7.36"/><path d="M10.5 6.2a11.76 11.76 0 0 1 0 11.6"/><path d="M15 4a15.9 15.9 0 0 1 0 16"/></svg>`;
    case "emoney":
      return `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="6" width="18" height="12" rx="2.5"/><path d="M8 10.5a2.5 2.5 0 0 1 0 3"/><path d="M11 9a4.8 4.8 0 0 1 0 6"/></svg>`;
    case "valas":
      return `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M3.6 9h16.8M3.6 15h16.8"/><path d="M12 3a14 14 0 0 1 0 18"/></svg>`;
    default:
      return `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"><rect x="3" y="5" width="18" height="14" rx="2.5"/><path d="M3 10h18"/></svg>`;
  }
}

function renderTransactionsList(containerId, items) {
  const el = document.getElementById(containerId);
  if (!el) return;
  if (!items || items.length === 0) {
    el.innerHTML = `<div class="tx-row"><div class="tx-time">Belum ada transaksi.</div></div>`;
    return;
  }

  el.innerHTML = items
    .map((tx) => {
      const sign = tx.direction === "credit" ? "+" : "-";
      return `
        <div class="tx-row">
          <div class="tx-left">
            <div class="tx-badge ${escapeHtml(tx.icon_type)}">
              ${txIconMarkup(tx.icon_type)}
            </div>
            <div class="tx-info">
              <div class="tx-title">${escapeHtml(tx.title)}</div>
              <div class="tx-time">${escapeHtml(tx.subtitle_time)}</div>
            </div>
          </div>
          <div class="tx-right">
            <div class="tx-amount ${tx.direction}">${sign}${formatRupiah(tx.amount)}</div>
            <div class="tx-cat">${escapeHtml(tx.category)}</div>
          </div>
        </div>
      `;
    })
    .join("");
}

function renderBrandLogo(brand) {
  if (brand === "visa") {
    return `<span class="visa-badge">VISA</span>`;
  }
  return `
    <div class="mc-circles">
      <span class="mc-red"></span>
      <span class="mc-orange"></span>
    </div>
    <span class="mc-text">mastercard</span>
  `;
}

function populateQrisSources() {
  if (!appState) return;
  const optionsHtml = [
    `<option value="">Tabungan Utama (${formatRupiah(appState.account.balance)})</option>`,
    ...appState.cards.map(
      (c) =>
        `<option value="${c.id}" ${c.is_frozen ? "disabled" : ""}>${escapeHtml(c.label)} ••${escapeHtml(c.last4)}${c.is_frozen ? " (Frozen)" : ""}</option>`
    ),
  ].join("");
  document.getElementById("qrisScanSource").innerHTML = optionsHtml;
  document.getElementById("tapSource").innerHTML = optionsHtml;
}

function renderApp() {
  if (!appState || !appState.authenticated) return;
  showAppShell();

  const { account, cards, user } = appState;

  // Home
  document.getElementById("greetingSub").textContent = getGreetingPrefix();
  document.getElementById("homeHolderName").textContent = account.holder_name;
  document.getElementById("accountLabel").textContent = `${account.account_type} - ${account.account_number}`;
  document.getElementById("balanceUpdatedLabel").textContent = account.updated_label;

  const notifDot = document.getElementById("notifDot");
  notifDot.classList.toggle("hidden", appState.unread_notifications === 0);

  const wholeIdr = formatRupiahNumber(account.balance);
  const homeBalEl = document.getElementById("homeBalanceAmount");
  if (account.hide_balance) {
    homeBalEl.innerHTML = `Rp •••••••••<span class="cents">,••</span>`;
  } else {
    homeBalEl.innerHTML = `Rp ${wholeIdr}<span class="cents">,00</span>`;
  }

  document.getElementById("activeCardsText").textContent = `${appState.active_cards_count} kartu aktif`;

  const emoneyCards = appState.emoney_cards || [];
  const emoneyTotal = appState.emoney_total_balance || 0;
  document.getElementById("homeEmoneySub").textContent = account.hide_balance
    ? `${emoneyCards.length} kartu tersimpan`
    : `Total ${formatRupiah(emoneyTotal)}`;

  const valasTotalIdr = appState.valas_total_idr || 0;
  document.getElementById("homeValasSub").textContent = account.hide_balance
    ? "7 mata uang asing"
    : `Setara ${formatRupiah(valasTotalIdr)}`;

  const valasStripEl = document.getElementById("homeValasStrip");
  const activeWallets = (appState.valas_wallets || []).filter((w) => w.balance > 0);
  const stripChips = activeWallets.slice(0, 4).map((w) => {
    const valStr = account.hide_balance
      ? `${w.symbol}•••`
      : formatValasValue(w.currency_code, w.balance, w.decimals, w.symbol);
    return `<button type="button" class="valas-chip" onclick="openValasWithCurrency('${escapeHtml(w.currency_code)}')">${w.flag} ${escapeHtml(w.currency_code)} ${escapeHtml(valStr)}</button>`;
  });
  stripChips.push(`<button type="button" class="valas-chip manage" onclick="switchView('valas')">Kelola Valas →</button>`);
  valasStripEl.innerHTML = stripChips.join("");

  renderTransactionsList("homeTxList", appState.home_transactions);

  // Cards
  if (activeCardIndex >= cards.length) activeCardIndex = 0;
  const card = cards[activeCardIndex];

  if (card) {
    const frontEl = document.getElementById("activeBankCard");
    frontEl.className = `bank-card-front theme-${card.theme}${card.is_frozen ? " frozen" : ""}`;
    document.getElementById("cardLabel").textContent = card.label;
    document.getElementById("cardFrozenPill").classList.toggle("hidden", !card.is_frozen);

    const cardBalEl = document.getElementById("cardBalanceAmount");
    if (account.hide_balance) {
      cardBalEl.innerHTML = `Rp •••••••••<span class="card-cents">,••</span>`;
    } else {
      cardBalEl.innerHTML = `Rp ${wholeIdr}<span class="card-cents">,00</span>`;
    }

    document.getElementById("cardNumberDisplay").textContent = revealCardNumber
      ? card.card_number_full
      : card.masked_number;

    const cvvPill = document.getElementById("cardCvvPill");
    cvvPill.textContent = `CVV ${card.cvv}`;
    cvvPill.classList.toggle("hidden", !revealCardNumber);

    document.getElementById("cardHolderDisplay").textContent = card.holder_name;
    document.getElementById("cardExpiryDisplay").textContent = card.expiry;
    document.getElementById("cardBrandLogo").innerHTML = renderBrandLogo(card.brand);

    const freezeBtn = document.getElementById("btnFreezeCard");
    freezeBtn.classList.toggle("is-frozen", !!card.is_frozen);
    document.getElementById("freezeLabel").textContent = card.is_frozen ? "Unfreeze" : "Freeze";

    document.getElementById("cardSpentAmt").textContent = formatRupiah(card.spent_this_month);
    document.getElementById("cardLimitAmt").textContent = `/${formatRupiah(card.monthly_limit)}`;
    document.getElementById("spendingFillBar").style.width = `${card.spent_percent}%`;
    document.getElementById("spendingPctLabel").textContent = `${card.spent_percent}% dari limit bulanan`;

    document.getElementById("cardBack1").classList.toggle("hidden", cards.length < 2);
    document.getElementById("cardBack2").classList.toggle("hidden", cards.length < 3);

    document.getElementById("cardDots").innerHTML = cards
      .map(
        (c, idx) =>
          `<button class="card-dot ${idx === activeCardIndex ? "active" : ""}" onclick="selectCard(${idx})" aria-label="Pilih ${escapeHtml(c.label)}"></button>`
      )
      .join("");

    const cardTx = appState.all_transactions.filter((t) => t.card_id === card.id);
    renderTransactionsList("cardsTxList", cardTx.slice(0, 5));
  }

  // QRIS & My QRIS
  populateQrisSources();
  document.getElementById("myQrisHolderLabel").textContent = account.holder_name;
  document.getElementById("myQrisAcctLabel").textContent = `NMID: ID93600914${account.account_number}`;

  // Analytics
  const { analytics } = appState;
  document.getElementById("statIncome").textContent = `+${formatRupiah(analytics.total_income)}`;
  document.getElementById("statExpense").textContent = `-${formatRupiah(analytics.total_expense)}`;
  const netSign = analytics.net_flow >= 0 ? "+" : "-";
  document.getElementById("statNetFlow").textContent = `${netSign}${formatRupiah(Math.abs(analytics.net_flow))}`;
  document.getElementById("allTxCount").textContent = `${appState.all_transactions.length} item`;

  document.getElementById("analyticsCategoryBars").innerHTML =
    analytics.categories.length === 0
      ? `<div class="tx-time">Belum ada pengeluaran.</div>`
      : analytics.categories
          .map(
            (item) => `
              <div class="cat-bar-row">
                <div class="cat-bar-top">
                  <span>${escapeHtml(item.category)}</span>
                  <strong>${formatRupiah(item.amount)} (${item.percent}%)</strong>
                </div>
                <div class="cat-bar-track">
                  <div class="cat-bar-fill" style="width: ${item.percent}%"></div>
                </div>
              </div>
            `
          )
          .join("");

  renderTransactionsList("analyticsTxList", appState.all_transactions);

  // Settings
  document.getElementById("settingsNameDisplay").textContent = account.holder_name;
  document.getElementById("settingsAcctDisplay").textContent = `@${user.username} • ${account.account_number}`;
  document.getElementById("inputHolderName").value = account.holder_name;
  document.getElementById("settingsHideToggle").classList.toggle("on", !!account.hide_balance);

  // e-Money & Valas
  renderEmoneyView();
  renderValasView();
}

function switchView(viewName) {
  currentView = viewName;
  document.querySelectorAll(".view").forEach((el) => {
    el.classList.toggle("active", el.dataset.view === viewName);
  });
  document.querySelectorAll(".nav-pill, .nav-qris-center").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.tab === viewName);
  });
  if (viewName === "qris" && !isPreloginQrisMode) {
    refreshMyQrImage();
  }
  document.getElementById("appScroll").scrollTop = 0;
}

function openPreloginQris(tab = "scan") {
  isPreloginQrisMode = true;
  document.getElementById("authScreen").classList.add("hidden");
  document.getElementById("appShell").classList.remove("hidden");
  document.getElementById("bottomNav").classList.add("hidden");
  document.getElementById("qrisPreloginBanner").classList.remove("hidden");
  document.getElementById("qrisReceiveLoginNotice").classList.remove("hidden");
  document.getElementById("qrisReceiveAuthContent").classList.add("hidden");

  const guestOpt = `<option value="">Tabungan Utama (Konfirmasi akun saat bayar)</option>`;
  document.getElementById("qrisScanSource").innerHTML = guestOpt;
  document.getElementById("tapSource").innerHTML = guestOpt;

  switchView("qris");
  switchQrisTab(tab);
}

function exitPreloginQris() {
  isPreloginQrisMode = false;
  document.getElementById("qrisPreloginBanner").classList.add("hidden");
  document.getElementById("qrisReceiveLoginNotice").classList.add("hidden");
  document.getElementById("qrisReceiveAuthContent").classList.remove("hidden");
  document.getElementById("bottomNav").classList.remove("hidden");
  showAuthScreen();
}

function openPreloginConfirmPaymentSheet(mode, payload) {
  const isTap = mode === "tap";
  const targetName = isTap ? payload.terminal : payload.merchant;
  openSheet(
    isTap ? "Konfirmasi & Masuk (QRIS Tap)" : "Konfirmasi & Masuk (QRIS)",
    `
    <div class="detail-kv-list" style="margin-bottom: 12px;">
      <div class="detail-kv"><span>${isTap ? "Terminal EDC" : "Merchant"}</span><strong>${escapeHtml(targetName)}</strong></div>
      <div class="detail-kv"><span>Nominal</span><strong>${formatRupiah(payload.amount)}</strong></div>
    </div>
    <form id="formPreloginAuthPay" class="form-stack">
      <div>
        <label class="field-label" for="quickPayUser">Username</label>
        <input class="text-input" id="quickPayUser" placeholder="Masukkan username" autocomplete="username" required />
      </div>
      <div>
        <label class="field-label" for="quickPayPass">Password</label>
        <input class="text-input" id="quickPayPass" type="password" placeholder="Masukkan password" autocomplete="current-password" required />
      </div>
      <div class="demo-hint-box">
        <span>Demo: <strong>kelly</strong> / <strong>123456</strong></span>
        <button type="button" class="preset-chip" id="btnQuickPayDemo">Isi Demo</button>
      </div>
      <div class="auth-error hidden" id="quickPayError"></div>
      <button type="submit" class="primary-btn">Masuk &amp; Bayar Sekarang</button>
    </form>
    `
  );

  document.getElementById("btnQuickPayDemo").addEventListener("click", () => {
    document.getElementById("quickPayUser").value = "kelly";
    document.getElementById("quickPayPass").value = "123456";
  });

  document.getElementById("formPreloginAuthPay").addEventListener("submit", async (e) => {
    e.preventDefault();
    const errEl = document.getElementById("quickPayError");
    errEl.classList.add("hidden");
    try {
      await apiRequest("/api/auth/login", {
        method: "POST",
        body: JSON.stringify({
          username: document.getElementById("quickPayUser").value,
          password: document.getElementById("quickPayPass").value,
        }),
      });
      const endpoint = isTap ? "/api/qris/tap" : "/api/qris/pay";
      appState = await apiRequest(endpoint, {
        method: "POST",
        body: JSON.stringify(payload),
      });
      isPreloginQrisMode = false;
      closeSheet();
      switchView("home");
      renderApp();
      showToast(isTap ? "Masuk & QRIS Tap NFC berhasil!" : "Masuk & pembayaran QRIS sukses!");
    } catch (err) {
      errEl.textContent = err.message;
      errEl.classList.remove("hidden");
    }
  });
}

function switchQrisTab(tab) {
  document.querySelectorAll(".qris-mode-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.qrisTab === tab);
  });
  document.querySelectorAll(".qris-panel").forEach((panel) => {
    panel.classList.toggle("active", panel.id === `qris-panel-${tab}`);
  });
  if (tab === "receive" && !isPreloginQrisMode) {
    refreshMyQrImage();
  }
}

function refreshMyQrImage() {
  const amt = document.getElementById("receiveDynamicAmt")?.value || "";
  const ts = Date.now();
  const query = amt ? `?amount=${encodeURIComponent(amt)}&t=${ts}` : `?t=${ts}`;
  document.getElementById("myQrisImage").src = `/api/qris/qr${query}`;
}

function fillQrisMerchant(name, amt) {
  document.getElementById("qrisMerchant").value = name;
  document.getElementById("qrisAmount").value = amt;
}

function fillQrisTap(terminal, amt) {
  document.getElementById("tapTerminal").value = terminal;
  document.getElementById("tapAmount").value = amt;
}

function selectCard(idx) {
  activeCardIndex = idx;
  revealCardNumber = false;
  renderApp();
}

function openSheet(title, htmlContent) {
  document.getElementById("sheetTitle").textContent = title;
  document.getElementById("sheetBody").innerHTML = htmlContent;
  document.getElementById("sheetBackdrop").classList.remove("hidden");
}

function closeSheet() {
  document.getElementById("sheetBackdrop").classList.add("hidden");
}

// Quick Action Sheets (IDR)
function openSendMoneySheet() {
  openSheet(
    "Transfer Rupiah",
    `
    <form id="formSendMoney" class="form-stack">
      <div>
        <label class="field-label">Penerima / Nomor Rekening</label>
        <input class="text-input" id="sendRecipient" placeholder="Contoh: Luke Kamaru" required />
      </div>
      <div class="chip-row">
        <button type="button" class="preset-chip" onclick="document.getElementById('sendRecipient').value='Luke Kamaru'">Luke Kamaru</button>
        <button type="button" class="preset-chip" onclick="document.getElementById('sendRecipient').value='John Chris'">John Chris</button>
        <button type="button" class="preset-chip" onclick="document.getElementById('sendRecipient').value='Budi Santoso'">Budi Santoso</button>
      </div>
      <div>
        <label class="field-label">Nominal (Rp)</label>
        <input class="text-input" id="sendAmount" type="number" step="1000" min="1000" placeholder="100000" required />
      </div>
      <div class="chip-row">
        <button type="button" class="preset-chip" onclick="document.getElementById('sendAmount').value='50000'">Rp 50 rb</button>
        <button type="button" class="preset-chip" onclick="document.getElementById('sendAmount').value='100000'">Rp 100 rb</button>
        <button type="button" class="preset-chip" onclick="document.getElementById('sendAmount').value='500000'">Rp 500 rb</button>
      </div>
      <div>
        <label class="field-label">Catatan</label>
        <input class="text-input" id="sendNote" value="Transfer" />
      </div>
      <button type="submit" class="primary-btn">Kirim Sekarang</button>
    </form>
    `
  );

  document.getElementById("formSendMoney").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      appState = await apiRequest("/api/send-money", {
        method: "POST",
        body: JSON.stringify({
          recipient: document.getElementById("sendRecipient").value,
          amount: document.getElementById("sendAmount").value,
          note: document.getElementById("sendNote").value,
        }),
      });
      closeSheet();
      renderApp();
      showToast("Transfer Rupiah berhasil");
    } catch (err) {
      showToast(err.message);
    }
  });
}

function openAirtimeSheet() {
  openSheet(
    "Pulsa & Paket Data",
    `
    <form id="formAirtime" class="form-stack">
      <div>
        <label class="field-label">Operator</label>
        <select class="select-input" id="airtimeProvider">
          <option value="Telkomsel">Telkomsel</option>
          <option value="Indosat Ooredoo">Indosat Ooredoo</option>
          <option value="XL Axiata">XL Axiata</option>
          <option value="Smartfren">Smartfren</option>
        </select>
      </div>
      <div>
        <label class="field-label">Nomor HP</label>
        <input class="text-input" id="airtimePhone" placeholder="081234567890" value="081234567890" required />
      </div>
      <div>
        <label class="field-label">Jenis</label>
        <select class="select-input" id="airtimeType">
          <option value="Pulsa">Pulsa Reguler</option>
          <option value="Paket Data">Paket Data Internet</option>
        </select>
      </div>
      <div>
        <label class="field-label">Nominal (Rp)</label>
        <input class="text-input" id="airtimeAmount" type="number" step="5000" min="5000" value="50000" required />
      </div>
      <div class="chip-row">
        <button type="button" class="preset-chip" onclick="document.getElementById('airtimeAmount').value='25000'">Rp 25 rb</button>
        <button type="button" class="preset-chip" onclick="document.getElementById('airtimeAmount').value='50000'">Rp 50 rb</button>
        <button type="button" class="preset-chip" onclick="document.getElementById('airtimeAmount').value='100000'">Rp 100 rb</button>
      </div>
      <button type="submit" class="primary-btn">Beli Sekarang</button>
    </form>
    `
  );

  document.getElementById("formAirtime").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      appState = await apiRequest("/api/airtime", {
        method: "POST",
        body: JSON.stringify({
          provider: document.getElementById("airtimeProvider").value,
          phone: document.getElementById("airtimePhone").value,
          bundle_type: document.getElementById("airtimeType").value,
          amount: document.getElementById("airtimeAmount").value,
        }),
      });
      closeSheet();
      renderApp();
      showToast("Pulsa / Paket Data berhasil");
    } catch (err) {
      showToast(err.message);
    }
  });
}

function openPayBillsSheet() {
  openSheet(
    "Bayar Tagihan",
    `
    <form id="formPayBills" class="form-stack">
      <div>
        <label class="field-label">Penyedia Layanan</label>
        <select class="select-input" id="billBiller">
          <option value="PLN Listrik">PLN Listrik / Token</option>
          <option value="Biznet Fiber">Biznet Home Internet</option>
          <option value="PDAM Air">PDAM Air Bersih</option>
          <option value="BPJS Kesehatan">BPJS Kesehatan</option>
        </select>
      </div>
      <div>
        <label class="field-label">ID Pelanggan / Nomor Meter</label>
        <input class="text-input" id="billRef" placeholder="53810294812" value="53810294812" required />
      </div>
      <div>
        <label class="field-label">Nominal Tagihan (Rp)</label>
        <input class="text-input" id="billAmount" type="number" step="1000" min="5000" value="250000" required />
      </div>
      <button type="submit" class="primary-btn">Bayar Tagihan</button>
    </form>
    `
  );

  document.getElementById("formPayBills").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      appState = await apiRequest("/api/pay-bills", {
        method: "POST",
        body: JSON.stringify({
          biller: document.getElementById("billBiller").value,
          reference: document.getElementById("billRef").value,
          amount: document.getElementById("billAmount").value,
        }),
      });
      closeSheet();
      renderApp();
      showToast("Tagihan berhasil dibayar");
    } catch (err) {
      showToast(err.message);
    }
  });
}

function openTopupSheet() {
  const card = appState.cards[activeCardIndex];
  if (!card) return;
  openSheet(
    `Top Up (${card.label})`,
    `
    <form id="formTopup" class="form-stack">
      <div>
        <label class="field-label">Sumber Dana</label>
        <select class="select-input" id="topupSource">
          <option value="BCA Virtual Account">BCA Virtual Account</option>
          <option value="Mandiri Transfer">Mandiri Transfer</option>
          <option value="BI-FAST">BI-FAST Instant</option>
        </select>
      </div>
      <div>
        <label class="field-label">Nominal (Rp)</label>
        <input class="text-input" id="topupAmount" type="number" step="10000" min="10000" value="500000" required />
      </div>
      <div class="chip-row">
        <button type="button" class="preset-chip" onclick="document.getElementById('topupAmount').value='250000'">+Rp 250 rb</button>
        <button type="button" class="preset-chip" onclick="document.getElementById('topupAmount').value='500000'">+Rp 500 rb</button>
        <button type="button" class="preset-chip" onclick="document.getElementById('topupAmount').value='1000000'">+Rp 1 jt</button>
      </div>
      <button type="submit" class="primary-btn">Konfirmasi Top Up</button>
    </form>
    `
  );

  document.getElementById("formTopup").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      appState = await apiRequest(`/api/cards/${card.id}/topup`, {
        method: "POST",
        body: JSON.stringify({
          source: document.getElementById("topupSource").value,
          amount: document.getElementById("topupAmount").value,
        }),
      });
      closeSheet();
      renderApp();
      showToast("Top up saldo berhasil");
    } catch (err) {
      showToast(err.message);
    }
  });
}

function openLimitsSheet() {
  const card = appState.cards[activeCardIndex];
  if (!card) return;
  openSheet(
    "Limit Pengeluaran Bulanan",
    `
    <form id="formLimits" class="form-stack">
      <div>
        <label class="field-label">Kartu</label>
        <div class="detail-kv"><span>${escapeHtml(card.label)}</span><strong>•••• ${escapeHtml(card.last4)}</strong></div>
      </div>
      <div>
        <label class="field-label">Batas Limit Bulanan (Rp)</label>
        <input class="text-input" id="limitInput" type="number" min="500000" max="100000000" step="100000" value="${card.monthly_limit}" required />
      </div>
      <button type="submit" class="primary-btn">Simpan Limit</button>
    </form>
    `
  );

  document.getElementById("formLimits").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      appState = await apiRequest(`/api/cards/${card.id}/limit`, {
        method: "POST",
        body: JSON.stringify({
          monthly_limit: document.getElementById("limitInput").value,
        }),
      });
      closeSheet();
      renderApp();
      showToast("Limit bulanan diperbarui");
    } catch (err) {
      showToast(err.message);
    }
  });
}

function openDetailsSheet() {
  const card = appState.cards[activeCardIndex];
  if (!card) return;
  openSheet(
    "Detail Kartu",
    `
    <div class="detail-kv-list">
      <div class="detail-kv"><span>Nama Kartu</span><strong>${escapeHtml(card.label)}</strong></div>
      <div class="detail-kv"><span>Nomor Kartu</span><strong>${escapeHtml(card.card_number_full)}</strong></div>
      <div class="detail-kv"><span>Pemegang</span><strong>${escapeHtml(card.holder_name)}</strong></div>
      <div class="detail-kv"><span>Berlaku Hingga</span><strong>${escapeHtml(card.expiry)}</strong></div>
      <div class="detail-kv"><span>CVV</span><strong>${escapeHtml(card.cvv)}</strong></div>
      <div class="detail-kv"><span>Status</span><strong>${card.is_frozen ? "Dibekukan" : "Aktif"}</strong></div>
      <button type="button" class="primary-btn" id="btnCopyCardNum">Salin Nomor Kartu</button>
    </div>
    `
  );
  document.getElementById("btnCopyCardNum").addEventListener("click", () => {
    navigator.clipboard?.writeText(card.card_number_full);
    showToast("Nomor kartu disalin");
  });
}

function openAddCardSheet() {
  openSheet(
    "Buat Kartu Baru",
    `
    <form id="formAddCard" class="form-stack">
      <div>
        <label class="field-label">Nama Kartu</label>
        <input class="text-input" id="newCardLabel" placeholder="Contoh: Kartu Belanja" required />
      </div>
      <div>
        <label class="field-label">Jaringan</label>
        <select class="select-input" id="newCardBrand">
          <option value="mastercard">Mastercard</option>
          <option value="visa">Visa</option>
        </select>
      </div>
      <div>
        <label class="field-label">Limit Bulanan (Rp)</label>
        <input class="text-input" id="newCardLimit" type="number" min="500000" max="100000000" step="500000" value="5000000" required />
      </div>
      <button type="submit" class="primary-btn">Terbitkan Kartu</button>
    </form>
    `
  );

  document.getElementById("formAddCard").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      appState = await apiRequest("/api/cards", {
        method: "POST",
        body: JSON.stringify({
          label: document.getElementById("newCardLabel").value,
          brand: document.getElementById("newCardBrand").value,
          monthly_limit: document.getElementById("newCardLimit").value,
        }),
      });
      activeCardIndex = appState.cards.length - 1;
      closeSheet();
      renderApp();
      showToast("Kartu baru diterbitkan");
    } catch (err) {
      showToast(err.message);
    }
  });
}

async function openNotificationsSheet() {
  const items = appState.notifications || [];
  openSheet(
    "Notifikasi",
    items.length === 0
      ? `<p class="tx-time">Belum ada notifikasi.</p>`
      : items
          .map(
            (n) => `
              <div class="notif-item ${n.is_read ? "" : "unread"}">
                <div class="notif-title">${escapeHtml(n.title)}</div>
                <div class="notif-msg">${escapeHtml(n.message)}</div>
                <div class="notif-time">${escapeHtml(n.time_label)}</div>
              </div>
            `
          )
          .join("")
  );

  if (appState.unread_notifications > 0) {
    appState = await apiRequest("/api/notifications/read", { method: "POST" });
    renderApp();
  }
}

// e-Money Features
function fillEmoneyPreset(provider, cardNumber) {
  document.getElementById("emoneyProvider").value = provider;
  document.getElementById("emoneyCardNumber").value = cardNumber;
}

function renderEmoneyResult() {
  const el = document.getElementById("emoneyResultCard");
  if (!el) return;
  if (!lastCheckedEmoney || !appState) {
    el.classList.add("hidden");
    return;
  }
  const latest = (appState.emoney_cards || []).find((c) => c.id === lastCheckedEmoney.id) || lastCheckedEmoney;
  const hide = appState.account.hide_balance;
  el.classList.remove("hidden");
  el.innerHTML = `
    <div class="emoney-result-top">
      <span>${escapeHtml(latest.provider)} • ${escapeHtml(latest.label)}</span>
      <span>NFC Terbaca</span>
    </div>
    <div class="emoney-result-bal">${hide ? "Rp ••••••••" : formatRupiah(latest.balance)}</div>
    <div class="emoney-result-num">${escapeHtml(latest.card_number)}</div>
    <div class="emoney-result-foot">
      <span>${escapeHtml(latest.checked_label || "Baru saja")}</span>
      <button type="button" class="emoney-white-btn" onclick="openEmoneyTopupSheet(${latest.id})">Top Up Kartu</button>
    </div>
  `;
}

function renderEmoneyView() {
  if (!appState) return;
  const cards = appState.emoney_cards || [];
  const hide = appState.account.hide_balance;
  document.getElementById("emoneySavedCount").textContent = `${cards.length} kartu`;
  renderEmoneyResult();

  const listEl = document.getElementById("emoneyCardsList");
  if (cards.length === 0) {
    listEl.innerHTML = `<div class="tx-list-card"><div class="tx-row"><div class="tx-time">Belum ada kartu e-Money tersimpan.</div></div></div>`;
    return;
  }

  listEl.innerHTML = cards
    .map(
      (c) => `
      <div class="emoney-card-item">
        <div class="emoney-card-head">
          <div>
            <span class="emoney-provider-pill ${escapeHtml(c.theme)}">${escapeHtml(c.provider)}</span>
            <div class="quick-title">${escapeHtml(c.label)}</div>
            <div class="emoney-card-num">${escapeHtml(c.card_number)}</div>
          </div>
          <div>
            <div class="emoney-card-bal">${hide ? "Rp •••••••" : formatRupiah(c.balance)}</div>
            <div class="emoney-card-time">${escapeHtml(c.checked_label)}</div>
          </div>
        </div>
        <div class="emoney-card-actions">
          <button type="button" class="secondary-btn" onclick="triggerEmoneyCheck({ cardId: ${c.id} })">Cek Saldo NFC</button>
          <button type="button" class="primary-btn sm" onclick="openEmoneyTopupSheet(${c.id})">Top Up</button>
        </div>
      </div>
    `
    )
    .join("");
}

function triggerEmoneyCheck({ cardId = null, cardNumber = "", provider = "Mandiri e-Money" }) {
  const pulse = document.getElementById("emoneyNfcPulse");
  const titleEl = document.getElementById("emoneyNfcTitle");
  const subEl = document.getElementById("emoneyNfcSub");
  const btn = document.getElementById("btnCheckEmoney");

  pulse.classList.add("tapping");
  titleEl.textContent = "Membaca Chip NFC e-Money...";
  subEl.textContent = "Jangan jauhkan kartu dari area NFC ponsel";
  if (btn) btn.disabled = true;

  setTimeout(async () => {
    try {
      const res = await apiRequest("/api/emoney/check", {
        method: "POST",
        body: JSON.stringify({
          card_id: cardId,
          card_number: cardNumber,
          provider,
        }),
      });
      lastCheckedEmoney = res.checked_emoney || null;
      appState = res;
      titleEl.textContent = "Saldo e-Money Terbaca!";
      subEl.textContent = lastCheckedEmoney
        ? `${lastCheckedEmoney.provider} ••${lastCheckedEmoney.last4}: ${formatRupiah(lastCheckedEmoney.balance)}`
        : "Pembacaan NFC berhasil";
      renderApp();
      showToast("Saldo e-Money berhasil dicek");
    } catch (err) {
      titleEl.textContent = "Gagal Membaca Kartu";
      subEl.textContent = err.message;
      showToast(err.message);
    } finally {
      pulse.classList.remove("tapping");
      if (btn) btn.disabled = false;
    }
  }, 550);
}

function openEmoneyTopupSheet(cardId) {
  const card = (appState?.emoney_cards || []).find((c) => c.id === cardId);
  if (!card) return;
  openSheet(
    `Top Up ${card.provider}`,
    `
    <div class="detail-kv-list" style="margin-bottom: 12px;">
      <div class="detail-kv"><span>Kartu</span><strong>${escapeHtml(card.label)} (••${escapeHtml(card.last4)})</strong></div>
      <div class="detail-kv"><span>Saldo Saat Ini</span><strong>${formatRupiah(card.balance)}</strong></div>
    </div>
    <form id="formEmoneyTopup" class="form-stack">
      <div>
        <label class="field-label">Nominal Top Up (Rp)</label>
        <input class="text-input" id="emoneyTopupAmt" type="number" min="10000" max="5000000" step="10000" value="100000" required />
      </div>
      <div class="chip-row">
        <button type="button" class="preset-chip" onclick="document.getElementById('emoneyTopupAmt').value='50000'">+Rp 50 rb</button>
        <button type="button" class="preset-chip" onclick="document.getElementById('emoneyTopupAmt').value='100000'">+Rp 100 rb</button>
        <button type="button" class="preset-chip" onclick="document.getElementById('emoneyTopupAmt').value='250000'">+Rp 250 rb</button>
        <button type="button" class="preset-chip" onclick="document.getElementById('emoneyTopupAmt').value='500000'">+Rp 500 rb</button>
      </div>
      <button type="submit" class="primary-btn">Top Up dari Tabungan</button>
    </form>
    `
  );

  document.getElementById("formEmoneyTopup").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      appState = await apiRequest("/api/emoney/topup", {
        method: "POST",
        body: JSON.stringify({
          card_id: card.id,
          amount: document.getElementById("emoneyTopupAmt").value,
        }),
      });
      closeSheet();
      renderApp();
      showToast("Top up e-Money berhasil!");
    } catch (err) {
      showToast(err.message);
    }
  });
}

function openAddEmoneySheet() {
  openSheet(
    "Tambah Kartu e-Money",
    `
    <form id="formAddEmoney" class="form-stack">
      <div>
        <label class="field-label">Penerbit Kartu</label>
        <select class="select-input" id="newEmoneyProvider">
          <option value="Mandiri e-Money">Mandiri e-Money</option>
          <option value="BCA Flazz">BCA Flazz</option>
          <option value="BNI TapCash">BNI TapCash</option>
          <option value="BRI Brizzi">BRI Brizzi</option>
        </select>
      </div>
      <div>
        <label class="field-label">Nama / Label Kartu</label>
        <input class="text-input" id="newEmoneyLabel" placeholder="Contoh: Kartu Tol Kantor" required />
      </div>
      <div>
        <label class="field-label">Nomor Kartu (Opsional, kosongkan untuk auto)</label>
        <input class="text-input" id="newEmoneyNumber" placeholder="16 digit nomor kartu" maxlength="22" />
      </div>
      <button type="submit" class="primary-btn">Simpan Kartu e-Money</button>
    </form>
    `
  );

  document.getElementById("formAddEmoney").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      appState = await apiRequest("/api/emoney/add", {
        method: "POST",
        body: JSON.stringify({
          provider: document.getElementById("newEmoneyProvider").value,
          label: document.getElementById("newEmoneyLabel").value,
          card_number: document.getElementById("newEmoneyNumber").value,
        }),
      });
      closeSheet();
      renderApp();
      showToast("Kartu e-Money ditambahkan");
    } catch (err) {
      showToast(err.message);
    }
  });
}

// Valas Features
function openValasWithCurrency(code, action = "buy") {
  selectedValasCurrency = code;
  valasAction = action;
  switchView("valas");
  renderValasView();
}

function switchValasAction(action) {
  valasAction = action;
  document.querySelectorAll(".valas-tab-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.valasAction === action);
  });
  document.getElementById("btnSubmitValas").textContent =
    action === "buy" ? "Konfirmasi Beli Valas" : "Konfirmasi Jual Valas";
  updateValasConverter("foreign");
}

function setValasPreset(val) {
  document.getElementById("valasForeignAmount").value = val;
  updateValasConverter("foreign");
}

function getSelectedValasWallet() {
  if (!appState || !appState.valas_wallets) return null;
  return (
    appState.valas_wallets.find((w) => w.currency_code === selectedValasCurrency) ||
    appState.valas_wallets[0]
  );
}

function updateValasConverter(source = "foreign") {
  const wallet = getSelectedValasWallet();
  if (!wallet) return;

  const rate = valasAction === "buy" ? wallet.sell_rate : wallet.buy_rate;
  const rateLabel = valasAction === "buy" ? "Kurs Jual Bank" : "Kurs Beli Bank";
  document.getElementById("valasRateBanner").innerHTML = `
    <span>${rateLabel} (${escapeHtml(wallet.currency_code)})</span>
    <strong>Rp ${Number(rate).toLocaleString("id-ID")}</strong>
  `;

  const foreignEl = document.getElementById("valasForeignAmount");
  const idrEl = document.getElementById("valasIdrInput");

  if (source === "foreign") {
    const fVal = Number(foreignEl.value || 0);
    idrEl.value = fVal > 0 ? Math.round(fVal * rate) : "";
  } else {
    const iVal = Number(idrEl.value || 0);
    const factor = Math.pow(10, wallet.decimals);
    foreignEl.value = iVal > 0 ? Math.round((iVal / rate) * factor) / factor : "";
  }

  const chipsEl = document.getElementById("valasPresetChips");
  const presets = wallet.currency_code === "JPY" ? [1000, 5000, 10000, 50000] : [10, 50, 100, 500];
  chipsEl.innerHTML = presets
    .map(
      (p) =>
        `<button type="button" class="preset-chip" onclick="setValasPreset(${p})">${escapeHtml(wallet.symbol)}${p.toLocaleString("en-US")}</button>`
    )
    .join("");
}

function renderValasView() {
  if (!appState) return;
  const wallets = appState.valas_wallets || [];
  const hide = appState.account.hide_balance;

  document.getElementById("valasTotalIdr").textContent = hide
    ? "Rp •••••••••"
    : formatRupiah(appState.valas_total_idr || 0);
  document.getElementById("valasActiveSummary").textContent = hide
    ? "Saldo Tabungan Rupiah: Rp •••••••••"
    : `Saldo Tabungan Rupiah: ${formatRupiah(appState.account.balance)}`;

  const selectEl = document.getElementById("valasCurrencySelect");
  selectEl.innerHTML = wallets
    .map(
      (w) =>
        `<option value="${escapeHtml(w.currency_code)}" ${w.currency_code === selectedValasCurrency ? "selected" : ""}>${w.flag} ${escapeHtml(w.currency_code)} — ${escapeHtml(w.name)} (Saldo: ${formatValasValue(w.currency_code, w.balance, w.decimals, w.symbol)})</option>`
    )
    .join("");

  document.querySelectorAll(".valas-tab-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.valasAction === valasAction);
  });
  document.getElementById("btnSubmitValas").textContent =
    valasAction === "buy" ? "Konfirmasi Beli Valas" : "Konfirmasi Jual Valas";

  updateValasConverter("foreign");

  const listEl = document.getElementById("valasWalletList");
  listEl.innerHTML = wallets
    .map((w) => {
      const balStr = hide
        ? `${w.symbol}••••`
        : formatValasValue(w.currency_code, w.balance, w.decimals, w.symbol);
      const idrStr = hide ? "Rp ••••••" : formatRupiah(w.idr_value);
      return `
        <div class="valas-wallet-card">
          <div class="valas-wallet-top">
            <div class="valas-ccy-left">
              <div class="valas-flag">${w.flag}</div>
              <div>
                <div class="valas-ccy-code">${escapeHtml(w.currency_code)}</div>
                <div class="valas-ccy-name">${escapeHtml(w.name)}</div>
              </div>
            </div>
            <div class="valas-ccy-right">
              <div class="valas-ccy-bal">${escapeHtml(balStr)}</div>
              <div class="valas-ccy-idr">≈ ${escapeHtml(idrStr)}</div>
            </div>
          </div>
          <div class="valas-wallet-rates">
            <span>Beli Rp ${Number(w.buy_rate).toLocaleString("id-ID")} • Jual Rp ${Number(w.sell_rate).toLocaleString("id-ID")}</span>
            <div class="valas-mini-btns">
              <button type="button" class="valas-mini-btn buy" onclick="selectValasForTrade('${escapeHtml(w.currency_code)}', 'buy')">Beli</button>
              <button type="button" class="valas-mini-btn" onclick="selectValasForTrade('${escapeHtml(w.currency_code)}', 'sell')">Jual</button>
            </div>
          </div>
        </div>
      `;
    })
    .join("");
}

function selectValasForTrade(code, action) {
  selectedValasCurrency = code;
  switchValasAction(action);
  renderValasView();
  document.getElementById("appScroll").scrollTop = 120;
}

document.addEventListener("DOMContentLoaded", async () => {
  // Check existing session
  try {
    const authRes = await apiRequest("/api/auth/status");
    if (authRes.authenticated) {
      appState = authRes;
      renderApp();
    } else {
      showAuthScreen();
    }
  } catch {
    showAuthScreen();
  }

  // Auth & Pre-login Shortcut Events
  document.getElementById("btnPreloginQris").addEventListener("click", () => openPreloginQris("scan"));
  document.getElementById("btnPreloginQrisTap").addEventListener("click", () => openPreloginQris("tap"));
  document.getElementById("btnQrisBack").addEventListener("click", () => {
    if (isPreloginQrisMode) {
      exitPreloginQris();
    } else {
      switchView("home");
    }
  });
  document.getElementById("btnQrisGoLogin").addEventListener("click", exitPreloginQris);

  document.getElementById("btnFillDemo").addEventListener("click", () => {
    document.getElementById("loginUsername").value = "kelly";
    document.getElementById("loginPassword").value = "123456";
  });

  document.getElementById("loginForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const errEl = document.getElementById("loginError");
    errEl.classList.add("hidden");
    try {
      appState = await apiRequest("/api/auth/login", {
        method: "POST",
        body: JSON.stringify({
          username: document.getElementById("loginUsername").value,
          password: document.getElementById("loginPassword").value,
        }),
      });
      activeCardIndex = 0;
      switchView("home");
      renderApp();
      showToast(`Selamat datang, ${appState.account.holder_name}`);
    } catch (err) {
      errEl.textContent = err.message;
      errEl.classList.remove("hidden");
    }
  });

  document.getElementById("registerForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const errEl = document.getElementById("registerError");
    errEl.classList.add("hidden");
    try {
      appState = await apiRequest("/api/auth/register", {
        method: "POST",
        body: JSON.stringify({
          full_name: document.getElementById("regFullName").value,
          username: document.getElementById("regUsername").value,
          password: document.getElementById("regPassword").value,
        }),
      });
      activeCardIndex = 0;
      switchView("home");
      renderApp();
      showToast("Akun berhasil dibuat!");
    } catch (err) {
      errEl.textContent = err.message;
      errEl.classList.remove("hidden");
    }
  });

  document.getElementById("btnLogout").addEventListener("click", async () => {
    await apiRequest("/api/auth/logout", { method: "POST" });
    showAuthScreen();
    showToast("Anda telah keluar");
  });

  // Home & Account Events
  document.getElementById("btnCopyAccount").addEventListener("click", () => {
    if (!appState) return;
    navigator.clipboard?.writeText(appState.account.account_number);
    showToast(`Disalin: ${appState.account.account_number}`);
  });

  document.getElementById("btnToggleBalance").addEventListener("click", async () => {
    appState = await apiRequest("/api/toggle-balance", { method: "POST" });
    renderApp();
  });

  document.getElementById("btnNotifications").addEventListener("click", openNotificationsSheet);
  document.getElementById("qaSendMoney").addEventListener("click", openSendMoneySheet);
  document.getElementById("qaAirtime").addEventListener("click", openAirtimeSheet);
  document.getElementById("qaPayBills").addEventListener("click", openPayBillsSheet);
  document.getElementById("qaCards").addEventListener("click", () => switchView("cards"));
  document.getElementById("qaEmoney").addEventListener("click", () => switchView("emoney"));
  document.getElementById("qaValas").addEventListener("click", () => switchView("valas"));
  document.getElementById("btnMoreActions").addEventListener("click", () => {
    switchView("qris");
    switchQrisTab("tap");
  });
  document.getElementById("btnHomeSeeAll").addEventListener("click", () => switchView("analytics"));
  document.getElementById("btnCardsSeeAll").addEventListener("click", () => switchView("analytics"));

  // Cards Events
  document.getElementById("btnCardsBack").addEventListener("click", () => switchView("home"));
  document.getElementById("btnAddCard").addEventListener("click", openAddCardSheet);

  document.getElementById("btnToggleCardNumber").addEventListener("click", (e) => {
    e.stopPropagation();
    revealCardNumber = !revealCardNumber;
    renderApp();
  });

  document.getElementById("cardStack").addEventListener("click", () => {
    if (!appState || appState.cards.length <= 1) return;
    activeCardIndex = (activeCardIndex + 1) % appState.cards.length;
    revealCardNumber = false;
    renderApp();
  });

  document.getElementById("btnFreezeCard").addEventListener("click", async () => {
    const card = appState.cards[activeCardIndex];
    if (!card) return;
    appState = await apiRequest(`/api/cards/${card.id}/freeze`, { method: "POST" });
    renderApp();
    showToast(appState.cards[activeCardIndex].is_frozen ? "Kartu dibekukan" : "Kartu diaktifkan");
  });

  document.getElementById("btnCardLimits").addEventListener("click", openLimitsSheet);
  document.getElementById("btnCardDetails").addEventListener("click", openDetailsSheet);
  document.getElementById("btnCardTopup").addEventListener("click", openTopupSheet);

  // QRIS & QRIS Tap Events
  document.getElementById("qrisPayForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const cardVal = document.getElementById("qrisScanSource").value;
    const payload = {
      merchant: document.getElementById("qrisMerchant").value,
      amount: document.getElementById("qrisAmount").value,
      card_id: cardVal ? Number(cardVal) : null,
    };

    if (isPreloginQrisMode || !appState || !appState.authenticated) {
      openPreloginConfirmPaymentSheet("scan", payload);
      return;
    }

    try {
      appState = await apiRequest("/api/qris/pay", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      renderApp();
      showToast("Pembayaran QRIS sukses!");
    } catch (err) {
      showToast(err.message);
    }
  });

  document.getElementById("qrisTapForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const pulseWrap = document.getElementById("nfcPulseWrap");
    const titleEl = document.getElementById("nfcStatusTitle");
    const subEl = document.getElementById("nfcStatusSub");
    const btn = document.getElementById("btnTriggerTap");
    const cardVal = document.getElementById("tapSource").value;
    const payload = {
      terminal: document.getElementById("tapTerminal").value,
      amount: document.getElementById("tapAmount").value,
      card_id: cardVal ? Number(cardVal) : null,
    };

    if (isPreloginQrisMode || !appState || !appState.authenticated) {
      openPreloginConfirmPaymentSheet("tap", payload);
      return;
    }

    pulseWrap.classList.add("tapping");
    titleEl.textContent = "Menghubungkan NFC...";
    subEl.textContent = "Memproses QRIS Tap dengan terminal EDC";
    btn.disabled = true;

    setTimeout(async () => {
      try {
        appState = await apiRequest("/api/qris/tap", {
          method: "POST",
          body: JSON.stringify(payload),
        });
        titleEl.textContent = "QRIS Tap Berhasil!";
        subEl.textContent = `Dibayar ke ${payload.terminal}`;
        renderApp();
        showToast("QRIS Tap NFC berhasil!");
      } catch (err) {
        titleEl.textContent = "QRIS Tap Gagal";
        subEl.textContent = err.message;
        showToast(err.message);
      } finally {
        pulseWrap.classList.remove("tapping");
        btn.disabled = false;
      }
    }, 650);
  });

  // e-Money Events
  document.getElementById("btnAddEmoneyCard").addEventListener("click", openAddEmoneySheet);
  document.getElementById("emoneyCheckForm").addEventListener("submit", (e) => {
    e.preventDefault();
    triggerEmoneyCheck({
      provider: document.getElementById("emoneyProvider").value,
      cardNumber: document.getElementById("emoneyCardNumber").value,
    });
  });

  // Valas Events
  document.getElementById("valasCurrencySelect").addEventListener("change", (e) => {
    selectedValasCurrency = e.target.value;
    updateValasConverter("foreign");
  });
  document.getElementById("valasForeignAmount").addEventListener("input", () => updateValasConverter("foreign"));
  document.getElementById("valasIdrInput").addEventListener("input", () => updateValasConverter("idr"));
  document.getElementById("valasExchangeForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      appState = await apiRequest("/api/valas/exchange", {
        method: "POST",
        body: JSON.stringify({
          action: valasAction,
          currency: selectedValasCurrency,
          amount: document.getElementById("valasForeignAmount").value,
        }),
      });
      renderApp();
      showToast(valasAction === "buy" ? `Pembelian ${selectedValasCurrency} berhasil!` : `Penjualan ${selectedValasCurrency} berhasil!`);
    } catch (err) {
      showToast(err.message);
    }
  });

  document.getElementById("btnRefreshQr").addEventListener("click", () => {
    refreshMyQrImage();
    showToast("QRIS dinamis diperbarui");
  });

  document.getElementById("qrisReceiveForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      appState = await apiRequest("/api/qris/receive", {
        method: "POST",
        body: JSON.stringify({
          sender: document.getElementById("simSenderName").value,
          amount: document.getElementById("simReceiveAmt").value,
        }),
      });
      renderApp();
      showToast("Dana masuk melalui QRIS!");
    } catch (err) {
      showToast(err.message);
    }
  });

  // Modal Close
  document.getElementById("btnCloseSheet").addEventListener("click", closeSheet);
  document.getElementById("sheetBackdrop").addEventListener("click", (e) => {
    if (e.target.id === "sheetBackdrop") closeSheet();
  });

  // Settings Events
  document.getElementById("settingsForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      appState = await apiRequest("/api/settings", {
        method: "POST",
        body: JSON.stringify({
          holder_name: document.getElementById("inputHolderName").value,
        }),
      });
      renderApp();
      showToast("Profil diperbarui");
    } catch (err) {
      showToast(err.message);
    }
  });

  document.getElementById("settingsHideToggle").addEventListener("click", async () => {
    appState = await apiRequest("/api/toggle-balance", { method: "POST" });
    renderApp();
  });

  document.getElementById("btnResetDemo").addEventListener("click", async () => {
    appState = await apiRequest("/api/reset", { method: "POST" });
    activeCardIndex = 0;
    revealCardNumber = false;
    lastCheckedEmoney = null;
    selectedValasCurrency = "USD";
    renderApp();
    showToast("Data akun direset");
  });
});
