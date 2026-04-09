/**
 * script.js — CassaShop Frontend Logic
 * ======================================
 * Handles all API calls to the Flask backend and DOM updates.
 * All data is stored and retrieved from Apache Cassandra.
 */

// ─── CONFIGURATION ────────────────────────────────────────────
const API_BASE = 'http://localhost:5000/api';

// Global state
let currentUser   = null;   // { user_id, name, email }
let cartItems     = [];     // Array of cart product objects
let allProducts   = [];     // Full product catalog
let writeInterval = null;   // For animating the write meter

// ─── CATEGORY EMOJIS ──────────────────────────────────────────
const CATEGORY_EMOJI = {
    'Electronics': '📱', 'Fashion': '👗', 'Books': '📚',
    'Sports': '⚽',      'Home': '🏠',    'General': '📦'
};

// ─── NAVIGATION ───────────────────────────────────────────────

/**
 * Navigate to a page section.
 * Single-page app: shows/hides sections, updates nav links.
 */
function navigateTo(page) {
    // Hide all pages
    document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
    document.querySelectorAll('.nav-link').forEach(l => l.classList.remove('active'));

    // Show target page
    const targetPage = document.getElementById(`page-${page}`);
    const targetNav  = document.getElementById(`nav-${page}`);
    if (targetPage) targetPage.classList.add('active');
    if (targetNav)  targetNav.classList.add('active');

    // Load page-specific data
    if (page === 'products')        loadProducts();
    if (page === 'orders')          { loadCart(); loadOrders(); }
    if (page === 'activity')        loadActivity();
    if (page === 'recommendations') loadRecommendationPage();
    if (page === 'analytics')       loadAnalytics();
    else if (typeof stopThroughputPolling === 'function') stopThroughputPolling();
}

// Attach click handlers to nav links
document.querySelectorAll('.nav-link').forEach(link => {
    link.addEventListener('click', (e) => {
        e.preventDefault();
        navigateTo(link.dataset.page);
    });
});

// ─── AUTH MODAL ───────────────────────────────────────────────

function showAuthModal() {
    document.getElementById('authModal').classList.add('active');
}

function hideAuthModal() {
    document.getElementById('authModal').classList.remove('active');
    clearAuthMessage();
}

// Close modal when clicking backdrop
document.getElementById('authModal').addEventListener('click', function(e) {
    if (e.target === this) hideAuthModal();
});

function switchTab(tab) {
    const loginForm    = document.getElementById('loginForm');
    const registerForm = document.getElementById('registerForm');
    const tabLogin     = document.getElementById('tabLogin');
    const tabRegister  = document.getElementById('tabRegister');

    if (tab === 'login') {
        loginForm.style.display    = 'block';
        registerForm.style.display = 'none';
        tabLogin.classList.add('active');
        tabRegister.classList.remove('active');
    } else {
        loginForm.style.display    = 'none';
        registerForm.style.display = 'block';
        tabRegister.classList.add('active');
        tabLogin.classList.remove('active');
    }
    clearAuthMessage();
}

function showAuthMessage(msg, type = 'error') {
    const el = document.getElementById('authMessage');
    el.textContent = msg;
    el.className   = `auth-message ${type}`;
}

function clearAuthMessage() {
    const el = document.getElementById('authMessage');
    el.className   = 'auth-message';
    el.textContent = '';
}

// ─── USER REGISTRATION ────────────────────────────────────────

async function handleRegister(e) {
    e.preventDefault();
    const btn = e.target.querySelector('button[type="submit"]');
    btn.textContent = 'Creating account...';
    btn.disabled    = true;

    const body = {
        name:     document.getElementById('regName').value.trim(),
        email:    document.getElementById('regEmail').value.trim(),
        phone:    document.getElementById('regPhone').value.trim(),
        address:  document.getElementById('regAddress').value.trim(),
        password: document.getElementById('regPassword').value
    };

    try {
        const res  = await fetch(`${API_BASE}/register`, {
            method:  'POST',
            headers: { 'Content-Type': 'application/json' },
            body:    JSON.stringify(body)
        });
        const data = await res.json();

        if (res.ok) {
            showAuthMessage(`✅ Welcome, ${data.name}! Please sign in.`, 'success');
            setTimeout(() => switchTab('login'), 1500);
        } else {
            showAuthMessage(`❌ ${data.error || 'Registration failed'}`);
        }
    } catch (err) {
        showAuthMessage('❌ Cannot connect to server. Is Flask running?');
    } finally {
        btn.textContent = 'Create Account';
        btn.disabled    = false;
    }
}

// ─── USER LOGIN ───────────────────────────────────────────────

async function handleLogin(e) {
    e.preventDefault();
    const btn = e.target.querySelector('button[type="submit"]');
    btn.textContent = 'Signing in...';
    btn.disabled    = true;

    const body = {
        email:    document.getElementById('loginEmail').value.trim(),
        password: document.getElementById('loginPassword').value
    };

    try {
        const res  = await fetch(`${API_BASE}/login`, {
            method:  'POST',
            headers: { 'Content-Type': 'application/json' },
            body:    JSON.stringify(body)
        });
        const data = await res.json();

        if (res.ok) {
            // Store current user
            currentUser = { user_id: data.user_id, name: data.name, email: data.email };
            updateNavForUser(data.name);
            hideAuthModal();
            showToast(`👋 Welcome back, ${data.name}!`, 'success');
            startWriteMeterAnimation();
        } else {
            showAuthMessage(`❌ ${data.error || 'Login failed'}`);
        }
    } catch (err) {
        showAuthMessage('❌ Cannot connect to server. Is Flask running?');
    } finally {
        btn.textContent = 'Sign In';
        btn.disabled    = false;
    }
}

function logout() {
    currentUser = null;
    cartItems   = [];
    stopWriteMeterAnimation();

    // Update UI
    document.getElementById('userChip').style.display   = 'none';
    document.getElementById('btnLogout').style.display  = 'none';
    document.getElementById('btnOpenAuth').style.display = 'inline-flex';
    showToast('Logged out successfully');
    navigateTo('home');
}

function updateNavForUser(name) {
    document.getElementById('navUserName').textContent  = name;
    document.getElementById('navAvatar').textContent    = name.charAt(0).toUpperCase();
    document.getElementById('userChip').style.display   = 'flex';
    document.getElementById('btnLogout').style.display  = 'inline-flex';
    document.getElementById('btnOpenAuth').style.display = 'none';
}

// ─── WRITE METER ANIMATION (HERO PAGE) ────────────────────────

let fakeWriteCount = 0;

function startWriteMeterAnimation() {
    if (writeInterval) return;
    writeInterval = setInterval(() => {
        fakeWriteCount += Math.floor(Math.random() * 300) + 100;
        const bar = document.getElementById('writeBar');
        const lbl = document.getElementById('writeCount');
        if (bar && lbl) {
            const width = 40 + Math.random() * 55;
            bar.style.width = `${width}%`;
            lbl.textContent = `${fakeWriteCount.toLocaleString()} writes/sec ⚡`;
        }
    }, 800);
}

function stopWriteMeterAnimation() {
    clearInterval(writeInterval);
    writeInterval    = null;
    fakeWriteCount   = 0;
    const lbl = document.getElementById('writeCount');
    if (lbl) lbl.textContent = '0 writes/sec';
    const bar = document.getElementById('writeBar');
    if (bar) bar.style.width = '60%';
}

// ─── PRODUCTS ─────────────────────────────────────────────────

async function loadProducts() {
    const grid = document.getElementById('productsGrid');
    grid.innerHTML = '<div class="loading-spinner">Fetching from Cassandra...</div>';

    try {
        const res  = await fetch(`${API_BASE}/products`);
        const data = await res.json();
        allProducts = data.products || [];
        renderProducts(allProducts);
    } catch (err) {
        grid.innerHTML = `<div class="empty-state">❌ Could not load products. Is the backend running?</div>`;
    }
}

function renderProducts(products) {
    const grid = document.getElementById('productsGrid');
    if (!products.length) {
        grid.innerHTML = '<div class="empty-state">No products found.</div>';
        return;
    }

    grid.innerHTML = products.map((p, i) => `
        <div class="product-card" style="animation-delay:${i * 0.05}s"
             onclick="showProductDetail('${p.product_id}')">
            <div class="product-img">${CATEGORY_EMOJI[p.category] || '📦'}</div>
            <div class="product-info">
                <div class="product-category">${p.category}</div>
                <div class="product-name">${p.name}</div>
                <div class="product-price">₹${formatPrice(p.price)}</div>
                <div class="product-actions">
                    <button class="btn btn-ghost" onclick="event.stopPropagation(); viewProduct('${p.product_id}')">
                        👁️ View
                    </button>
                    <button class="btn btn-primary" onclick="event.stopPropagation(); addToCart(${JSON.stringify(p).replace(/"/g, '&quot;')})">
                        🛒 Add
                    </button>
                </div>
            </div>
        </div>
    `).join('');
}

function filterProducts(category, btn) {
    // Update active filter button
    document.querySelectorAll('.filter-btn').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');

    const filtered = category === 'All'
        ? allProducts
        : allProducts.filter(p => p.category === category);
    renderProducts(filtered);
}

// ─── PRODUCT VIEW (CASSANDRA WRITE) ───────────────────────────

async function viewProduct(productId) {
    if (!currentUser) {
        showToast('🔐 Please sign in to track product views', 'error');
        showAuthModal();
        return;
    }

    const product = allProducts.find(p => p.product_id === productId);
    if (!product) return;

    try {
        await fetch(`${API_BASE}/view_product`, {
            method:  'POST',
            headers: { 'Content-Type': 'application/json' },
            body:    JSON.stringify({
                user_id:      currentUser.user_id,
                product_id:   product.product_id,
                product_name: product.name,
                category:     product.category,
                price:        product.price
            })
        });
        showToast(`👁️ Logged view of "${product.name}" → Cassandra`, 'success');
    } catch (err) {
        showToast('❌ Could not log view', 'error');
    }
}

// ─── PRODUCT DETAIL MODAL ─────────────────────────────────────

function showProductDetail(productId) {
    const product = allProducts.find(p => p.product_id === productId);
    if (!product) return;

    document.getElementById('productModalContent').innerHTML = `
        <div style="text-align:center; margin-bottom:20px;">
            <div style="font-size:5rem; margin-bottom:12px;">${CATEGORY_EMOJI[product.category] || '📦'}</div>
            <div style="font-size:0.75rem; font-weight:700; text-transform:uppercase; letter-spacing:0.06em; color:var(--primary); margin-bottom:8px;">
                ${product.category}
            </div>
            <div style="font-size:1.5rem; font-weight:700; margin-bottom:8px;">${product.name}</div>
            <div style="font-size:2rem; font-weight:800; color:var(--accent); font-family:'Space Grotesk',sans-serif;">
                ₹${formatPrice(product.price)}
            </div>
        </div>
        <div style="background:var(--bg-elevated); border-radius:var(--radius-sm); padding:14px; margin-bottom:20px; font-size:0.875rem; color:var(--text-secondary); line-height:1.6;">
            ${product.description || 'Premium quality product.'}
        </div>
        <div style="background:rgba(108,99,255,0.05); border:1px solid rgba(108,99,255,0.15); border-radius:var(--radius-sm); padding:12px; margin-bottom:20px; font-size:0.78rem; color:var(--text-muted);">
            <strong style="color:var(--primary);">📊 Cassandra Write:</strong> Clicking "View" appends one row to 
            <code style="background:var(--bg-card2); padding:1px 5px; border-radius:3px; color:var(--accent);">browsing_history</code> 
            and increments a counter in 
            <code style="background:var(--bg-card2); padding:1px 5px; border-radius:3px; color:var(--accent);">product_views_by_category</code>.
        </div>
        <div style="display:flex; gap:10px;">
            <button class="btn btn-ghost" style="flex:1" onclick="viewProduct('${product.product_id}'); hideProductModal()">
                👁️ Log View
            </button>
            <button class="btn btn-primary" style="flex:1" onclick="addToCart(${JSON.stringify(product).replace(/"/g,'&quot;')}); hideProductModal()">
                🛒 Add to Cart
            </button>
        </div>
    `;
    document.getElementById('productModal').classList.add('active');
    viewProduct(productId);  // Auto-log view on open
}

function hideProductModal() {
    document.getElementById('productModal').classList.remove('active');
}

document.getElementById('productModal').addEventListener('click', function(e) {
    if (e.target === this) hideProductModal();
});

// ─── CART ─────────────────────────────────────────────────────

function addToCart(product) {
    if (!currentUser) {
        showToast('🔐 Please sign in first', 'error');
        showAuthModal();
        return;
    }

    // Check if already in cart
    const existing = cartItems.find(i => i.product_id === product.product_id);
    if (existing) {
        existing.quantity = (existing.quantity || 1) + 1;
        showToast(`🛒 Increased qty: ${product.name}`);
    } else {
        cartItems.push({ ...product, quantity: 1 });
        showToast(`✅ Added to cart: ${product.name}`, 'success');
    }

    // Log add_to_cart to Cassandra
    fetch(`${API_BASE}/add_to_cart`, {
        method:  'POST',
        headers: { 'Content-Type': 'application/json' },
        body:    JSON.stringify({
            user_id:      currentUser.user_id,
            product_id:   product.product_id,
            product_name: product.name,
            category:     product.category,
            price:        product.price,
            quantity:     1
        })
    }).catch(() => {});  // Silent fail — UI already updated

    renderCart();
}

function removeFromCart(productId) {
    cartItems  = cartItems.filter(i => i.product_id !== productId);
    renderCart();
    showToast('🗑️ Removed from cart');
}

function renderCart() {
    const container = document.getElementById('cartItems');
    const footer    = document.getElementById('cartFooter');
    const totalEl   = document.getElementById('cartTotal');

    if (!cartItems.length) {
        container.innerHTML = '<div class="empty-state">Cart is empty. Browse products to add items.</div>';
        footer.style.display = 'none';
        return;
    }

    const total = cartItems.reduce((sum, i) => sum + (i.price * (i.quantity || 1)), 0);

    container.innerHTML = cartItems.map(item => `
        <div class="cart-item">
            <span style="font-size:1.5rem">${CATEGORY_EMOJI[item.category] || '📦'}</span>
            <div style="flex:1">
                <div class="cart-item-name">${item.name}</div>
                <div style="font-size:0.75rem; color:var(--text-muted)">Qty: ${item.quantity}</div>
            </div>
            <div class="cart-item-price">₹${formatPrice(item.price * (item.quantity || 1))}</div>
            <button class="cart-remove" onclick="removeFromCart('${item.product_id}')">✕</button>
        </div>
    `).join('');

    totalEl.textContent  = `Total: ₹${formatPrice(total)}`;
    footer.style.display = 'block';
}

// ─── PLACE ORDER ──────────────────────────────────────────────

async function placeOrder() {
    if (!currentUser) { showAuthModal(); return; }
    if (!cartItems.length) { showToast('Cart is empty', 'error'); return; }

    const total = cartItems.reduce((sum, i) => sum + (i.price * (i.quantity || 1)), 0);

    const products = cartItems.map(i => ({
        product_id: i.product_id,
        name:       i.name,
        quantity:   i.quantity || 1,
        price:      i.price,
        category:   i.category
    }));

    try {
        const res  = await fetch(`${API_BASE}/place_order`, {
            method:  'POST',
            headers: { 'Content-Type': 'application/json' },
            body:    JSON.stringify({
                user_id:     currentUser.user_id,
                products:    products,
                total_price: total
            })
        });
        const data = await res.json();

        if (res.ok) {
            cartItems = [];   // Clear cart
            renderCart();
            showToast(`🎉 Order placed! ID: ${data.order_id.slice(0,8)}...`, 'success');
            loadOrders();     // Refresh order history
        } else {
            showToast(`❌ ${data.error}`, 'error');
        }
    } catch (err) {
        showToast('❌ Order failed. Check connection.', 'error');
    }
}

// ─── LOAD ORDERS ──────────────────────────────────────────────

async function loadOrders() {
    if (!currentUser) return;
    const container = document.getElementById('orderHistory');
    container.innerHTML = '<div class="loading-spinner">Loading from Cassandra...</div>';

    try {
        const res  = await fetch(`${API_BASE}/orders/${currentUser.user_id}`);
        const data = await res.json();
        const orders = data.orders || [];

        if (!orders.length) {
            container.innerHTML = '<div class="empty-state">No orders yet. Place your first order!</div>';
            return;
        }

        container.innerHTML = orders.map(order => `
            <div class="order-card">
                <div class="order-header">
                    <span class="order-id">🔑 ${order.order_id.slice(0,18)}...</span>
                    <span class="order-status status-${order.status}">${order.status}</span>
                </div>
                <div class="order-products">
                    ${order.products.map(p =>
                        `${CATEGORY_EMOJI[p.category] || '📦'} ${p.name} × ${p.quantity}`
                    ).join('<br>')}
                </div>
                <div class="order-footer">
                    <span class="order-total">₹${formatPrice(order.total_price)}</span>
                    <span class="order-date">${formatDate(order.order_date)}</span>
                </div>
            </div>
        `).join('');
    } catch (err) {
        container.innerHTML = '<div class="empty-state">❌ Could not load orders.</div>';
    }
}

function loadCart() {
    if (!currentUser) {
        document.getElementById('cartItems').innerHTML =
            '<div class="empty-state">Sign in to see your cart.</div>';
        return;
    }
    renderCart();
}

// ─── ACTIVITY TIMELINE ────────────────────────────────────────

async function loadActivity() {
    if (!currentUser) {
        document.getElementById('activityTimeline').innerHTML =
            '<div class="empty-state">🔐 Sign in to see your activity timeline.</div>';
        return;
    }

    const container = document.getElementById('activityTimeline');
    container.innerHTML = '<div class="loading-spinner">Fetching timeline from Cassandra...</div>';

    try {
        const res  = await fetch(`${API_BASE}/activity/${currentUser.user_id}?limit=30`);
        const data = await res.json();
        const timeline = data.timeline || [];

        document.getElementById('timelineInfo').textContent =
            `${timeline.length} events • sorted by timestamp DESC (Cassandra clustering order)`;

        if (!timeline.length) {
            container.innerHTML = '<div class="empty-state">No activity yet. Browse some products!</div>';
            return;
        }

        const actionLabels = {
            'view':        'Viewed product',
            'add_to_cart': 'Added to cart',
            'purchase':    'Purchased'
        };

        container.innerHTML = timeline.map((item, i) => `
            <div class="timeline-item" style="animation-delay:${i * 0.04}s">
                <div class="timeline-icon icon-${item.activity_type}">${item.icon}</div>
                <div class="timeline-content">
                    <div class="timeline-action">
                        ${actionLabels[item.activity_type] || item.activity_type}
                        <span class="timeline-category">${item.category}</span>
                    </div>
                    <div class="timeline-product">${item.product_name}</div>
                    <div class="timeline-time">${formatRelativeTime(item.activity_time)}</div>
                </div>
            </div>
        `).join('');
    } catch (err) {
        container.innerHTML = '<div class="empty-state">❌ Could not load activity.</div>';
    }
}

// ─── RECOMMENDATIONS ──────────────────────────────────────────

async function loadRecommendationPage() {
    // Load recently viewed
    if (currentUser) {
        loadRecentlyViewed();
        loadRecommendations();
    } else {
        document.getElementById('recentlyViewedGrid').innerHTML =
            '<div class="empty-state">🔐 Sign in to see personalized recommendations.</div>';
        document.getElementById('recommendationsGrid').innerHTML =
            '<div class="empty-state">Sign in first!</div>';
        document.getElementById('trendingGrid').innerHTML =
            '<div class="empty-state">Sign in first!</div>';
    }
}

async function loadRecentlyViewed() {
    const grid = document.getElementById('recentlyViewedGrid');

    try {
        const res  = await fetch(`${API_BASE}/recently_viewed/${currentUser.user_id}?limit=8`);
        const data = await res.json();
        const prods = data.products || [];

        if (!prods.length) {
            grid.innerHTML = '<div class="empty-state">Browse products to see history here.</div>';
            return;
        }

        grid.innerHTML = prods.map((p, i) => `
            <div class="rec-card" style="animation-delay:${i*0.06}s"
                 onclick="navigateTo('products')">
                <div class="rec-card-emoji">${CATEGORY_EMOJI[p.category] || '📦'}</div>
                <div class="rec-card-name">${p.product_name}</div>
                <div class="rec-card-reason">${p.category} • ₹${formatPrice(p.price)}</div>
                <div class="rec-card-views">🕒 ${formatRelativeTime(p.viewed_at)}</div>
            </div>
        `).join('');
    } catch (err) {
        grid.innerHTML = '<div class="empty-state">Could not load history.</div>';
    }
}

async function loadRecommendations() {
    const catGrid  = document.getElementById('recommendationsGrid');
    const trendGrid= document.getElementById('trendingGrid');
    const recsLabel= document.getElementById('recsLabel');

    catGrid.innerHTML   = '<div class="loading-spinner">Querying Cassandra counters...</div>';
    trendGrid.innerHTML = '<div class="loading-spinner">Loading...</div>';

    try {
        const res  = await fetch(`${API_BASE}/recommendations/${currentUser.user_id}?limit=8`);
        const data = await res.json();

        // Category-based
        if (data.primary_category && data.primary_category !== 'All') {
            recsLabel.textContent = `⭐ Because you viewed ${data.primary_category}`;
        }

        const catRecs  = data.category_based || [];
        const trending = data.trending || [];

        catGrid.innerHTML = catRecs.length
            ? catRecs.map((p, i) => renderRecCard(p, i)).join('')
            : '<div class="empty-state">Browse products in a category to get recommendations.</div>';

        trendGrid.innerHTML = trending.length
            ? trending.map((p, i) => renderRecCard(p, i)).join('')
            : '<div class="empty-state">No trending data yet.</div>';

    } catch (err) {
        catGrid.innerHTML   = '<div class="empty-state">❌ Could not load recommendations.</div>';
        trendGrid.innerHTML = '<div class="empty-state">❌ Error.</div>';
    }
}

function renderRecCard(p, i) {
    return `
        <div class="rec-card" style="animation-delay:${i*0.06}s"
             onclick="navigateTo('products')" title="${p.product_name}">
            <div class="rec-card-emoji">${CATEGORY_EMOJI[p.category] || '📦'}</div>
            <div class="rec-card-name">${p.product_name}</div>
            <div class="rec-card-reason">${p.reason || p.category}</div>
            <div class="rec-card-views">👁 ${(p.view_count || 0).toLocaleString()} views</div>
        </div>
    `;
}

// ─── TOAST NOTIFICATION ───────────────────────────────────────

let toastTimer = null;

function showToast(message, type = '') {
    const toast = document.getElementById('toast');
    toast.textContent = message;
    toast.className   = `toast ${type} show`;

    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => {
        toast.classList.remove('show');
    }, 3000);
}

// ─── UTILITY FUNCTIONS ────────────────────────────────────────

function formatPrice(price) {
    return Number(price).toLocaleString('en-IN', { maximumFractionDigits: 0 });
}

function formatDate(iso) {
    if (!iso) return '—';
    const d = new Date(iso);
    return d.toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' });
}

function formatRelativeTime(iso) {
    if (!iso) return '—';
    const diff = Date.now() - new Date(iso).getTime();
    const mins  = Math.floor(diff / 60000);
    const hours = Math.floor(diff / 3600000);
    const days  = Math.floor(diff / 86400000);

    if (mins < 1)   return 'Just now';
    if (mins < 60)  return `${mins}m ago`;
    if (hours < 24) return `${hours}h ago`;
    if (days < 30)  return `${days}d ago`;
    return formatDate(iso);
}

// ─── INIT ─────────────────────────────────────────────────────

// Animate the write meter on page load to show Cassandra activity
startWriteMeterAnimation();

// Auto-stop after 10 seconds for the demo
setTimeout(() => {
    if (!currentUser) stopWriteMeterAnimation();
}, 10000);

// Load products in background for faster first render
setTimeout(loadProducts, 500);


// ═══════════════════════════════════════════════════════════════
// BIG DATA ANALYTICS DASHBOARD
// ═══════════════════════════════════════════════════════════════

let analyticsPollingInterval = null;
let analyticsLoaded          = false;

/**
 * Entry point — called when user navigates to the Analytics page.
 * Starts live polling, loads heatmap and leaderboard in parallel.
 */
async function loadAnalytics() {
    if (!analyticsLoaded) {
        analyticsLoaded = true;
        loadSummary();
        loadHeatmap();
        loadLeaderboard();
    }
    startThroughputPolling();
}

// ─── THROUGHPUT POLLER ────────────────────────────────────────

function startThroughputPolling() {
    if (analyticsPollingInterval) return;
    fetchThroughput();   // immediate first call
    analyticsPollingInterval = setInterval(fetchThroughput, 2500);
}

function stopThroughputPolling() {
    clearInterval(analyticsPollingInterval);
    analyticsPollingInterval = null;
}

// Stop the poller when user leaves analytics page (handled in navigateTo directly)

async function fetchThroughput() {
    try {
        const res  = await fetch(`${API_BASE}/analytics/throughput`);
        const data = await res.json();
        renderThroughputChart(data);
    } catch (_) {
        // silently skip if backend not up
    }
}

/**
 * Renders the live bar chart from 12 time-bucket data points.
 * Each bar height is proportional to the write rate in that 5-second window.
 * The highest bar is highlighted in warning color.
 */
function renderThroughputChart(data) {
    const chart  = document.getElementById('throughputChart');
    if (!chart) return;

    const buckets = data.buckets || [];
    const maxRate = Math.max(...buckets.map(b => b.rate), 1);
    const peakIdx = buckets.reduce((mi, b, i, arr) => b.rate > arr[mi].rate ? i : mi, 0);

    chart.innerHTML = buckets.map((b, i) => {
        const heightPct = Math.max(3, (b.rate / maxRate) * 100);
        const isPeak    = i === peakIdx;
        // Color gradient: low = primary, high = warning
        const t   = b.rate / maxRate;
        const col = isPeak
            ? 'rgba(255,209,102,0.9)'
            : `rgba(${Math.round(108 + t * 147)}, ${Math.round(99 + t * 110)}, ${Math.round(255 - t * 200)}, 0.85)`;

        return `<div class="tp-bar ${isPeak ? 'peak' : ''}"
                     style="height:${heightPct}%; background:${col};"
                     title="${b.label}: ${b.rate.toLocaleString()} writes/s"></div>`;
    }).join('');

    // Update legend chips
    const cur = document.getElementById('tpCurrent');
    const pk  = document.getElementById('tpPeak');
    const av  = document.getElementById('tpAvg');
    if (cur) cur.textContent = `⚡ ${data.current_writes_per_sec.toLocaleString()} / sec`;
    if (pk)  pk.textContent  = `🔺 ${data.peak_writes_per_sec.toLocaleString()} peak`;
    if (av)  av.textContent  = `〰 ${data.avg_writes_per_sec.toLocaleString()} avg`;

    // Update KPI card
    animateCounter('kpiWrites', data.current_writes_per_sec);
    const latEl = document.getElementById('kpiLatency');
    if (latEl) latEl.textContent = `${data.latency_ms} ms`;

    // Update cluster detail cells
    const mem = document.getElementById('cvMemtable');
    const sst = document.getElementById('cvSstable');
    const cmp = document.getElementById('cvCompaction');
    if (mem) mem.textContent = `${data.lsm_memtable_mb} MB`;
    if (sst) sst.textContent = `${data.sstable_count} files`;
    if (cmp) cmp.textContent = data.compaction_pending === 0
        ? '✅ idle'
        : `${data.compaction_pending} pending`;
}

// ─── SUMMARY STATS ────────────────────────────────────────────

async function loadSummary() {
    try {
        const res  = await fetch(`${API_BASE}/analytics/summary`);
        const data = await res.json();

        animateCounter('kpiEvents',   data.total_events,   true);
        animateCounter('sumProducts', data.total_products);
        animateCounter('sumUsers',    data.total_users);
        animateCounter('sumOrders',   data.total_orders);

        const revEl = document.getElementById('sumRevenue');
        if (revEl) revEl.textContent = `₹${formatPrice(data.total_revenue)}`;

        const catEl = document.getElementById('sumTopCat');
        if (catEl) catEl.textContent = data.top_category;

    } catch (_) { /* backend may not be running in dev */ }
}

// ─── HEATMAP ──────────────────────────────────────────────────

/**
 * Fetches activity heatmap data and renders a category × hour grid.
 * Cell color intensity reflects event density for that (category, hour).
 * Demonstrates time-bucket partitioning concept visually.
 */
async function loadHeatmap() {
    const grid     = document.getElementById('heatmapGrid');
    const hoursRow = document.getElementById('heatmapHoursRow');
    const btn      = document.getElementById('heatmapRefreshBtn');
    if (!grid) return;

    if (btn) { btn.textContent = '⏳'; btn.disabled = true; }

    try {
        const res  = await fetch(`${API_BASE}/analytics/heatmap`);
        const data = await res.json();

        // Render hour labels
        if (hoursRow) {
            hoursRow.innerHTML = Array.from({length: 24}, (_, h) =>
                `<div class="heatmap-hour-label">${h}</div>`
            ).join('');
        }

        // Find global max for normalisation
        const allCounts = data.heatmap.flatMap(r => r.hours.map(h => h.count));
        const maxCount  = Math.max(...allCounts, 1);

        grid.innerHTML = data.heatmap.map(row => {
            const cells = row.hours.map(h => {
                const t   = h.count / maxCount;          // 0→1 intensity
                const col = heatColor(t);
                const tip = `${row.category} @ ${h.hour}:00 — ${h.count.toLocaleString()} events`;
                return `<div class="heatmap-cell" style="background:${col}" title="${tip}"></div>`;
            }).join('');
            return `<div class="heatmap-row">${cells}</div>`;
        }).join('');

    } catch (_) {
        if (grid) grid.innerHTML = '<div class="empty-state">Backend offline — showing demo data</div>';
    } finally {
        if (btn) { btn.textContent = '🔄 Refresh'; btn.disabled = false; }
    }
}

/**
 * Maps intensity 0→1 to a heat-map color.
 * Cold (low) = deep purple → warm (mid) = teal → hot (high) = orange-red.
 */
function heatColor(t) {
    if (t < 0.001) return 'rgba(255,255,255,0.04)';
    if (t < 0.25)  return `rgba(108, 99, 255, ${0.1 + t * 0.8})`;
    if (t < 0.55)  return `rgba(0, 212, 180, ${0.25 + t * 0.6})`;
    if (t < 0.80)  return `rgba(255, 209, 102, ${0.4 + t * 0.5})`;
    return             `rgba(255, 77, 109, ${0.5 + t * 0.5})`;
}

// ─── LEADERBOARD ──────────────────────────────────────────────

/**
 * Fetches top-10 products by view count and renders an animated
 * bar leaderboard. Demonstrates Cassandra COUNTER table concept.
 */
async function loadLeaderboard() {
    const list = document.getElementById('leaderboardList');
    if (!list) return;

    list.innerHTML = '<div class="loading-spinner">Querying Cassandra COUNTER table...</div>';

    try {
        const res  = await fetch(`${API_BASE}/analytics/leaderboard`);
        const data = await res.json();

        const items = data.leaderboard || [];
        if (!items.length) {
            list.innerHTML = '<div class="empty-state">No data yet. Simulate writes first.</div>';
            return;
        }

        const maxViews = items[0].view_count || 1;

        const rankClass  = (i) => i === 0 ? 'gold' : i === 1 ? 'silver' : i === 2 ? 'bronze' : '';
        const rankEmoji  = (i) => i === 0 ? '🥇' : i === 1 ? '🥈' : i === 2 ? '🥉' : '';

        list.innerHTML = items.map((p, i) => {
            const barPct = Math.round((p.view_count / maxViews) * 100);
            const emoji  = rankEmoji(i) || (CATEGORY_EMOJI[p.category] || '📦');
            return `
                <div class="lb-item" style="animation-delay:${i * 0.04}s">
                    <div class="lb-rank ${rankClass(i)}">#${i + 1}</div>
                    <div class="lb-emoji">${emoji}</div>
                    <div class="lb-info">
                        <div class="lb-name" title="${p.product_name}">${p.product_name}</div>
                        <div class="lb-bar-wrap">
                            <div class="lb-bar" style="width:0%" data-target="${barPct}"></div>
                        </div>
                    </div>
                    <div class="lb-count">${p.view_count.toLocaleString()} views</div>
                </div>
            `;
        }).join('');

        // Animate bars after render
        requestAnimationFrame(() => {
            list.querySelectorAll('.lb-bar').forEach(bar => {
                const target = bar.dataset.target;
                setTimeout(() => { bar.style.width = target + '%'; }, 50);
            });
        });

    } catch (_) {
        list.innerHTML = '<div class="empty-state">❌ Could not load leaderboard.</div>';
    }
}

// ─── ANIMATED COUNTER ─────────────────────────────────────────

/**
 * Smoothly animates a number from its current displayed value to a new target.
 * Creates a satisfying "counting up" effect for KPI cards.
 */
function animateCounter(elId, target, abbreviate = false) {
    const el = document.getElementById(elId);
    if (!el) return;

    const current = parseInt(el.textContent.replace(/[^0-9]/g, '')) || 0;
    const diff    = target - current;
    const steps   = 30;
    const step    = diff / steps;
    let   count   = current;
    let   i       = 0;

    clearInterval(el._counterInterval);
    el._counterInterval = setInterval(() => {
        count += step;
        i++;
        const val = Math.round(count);
        el.textContent = abbreviate ? abbreviateNum(val) : val.toLocaleString();
        if (i >= steps) {
            clearInterval(el._counterInterval);
            el.textContent = abbreviate ? abbreviateNum(target) : target.toLocaleString();
        }
    }, 16);
}

function abbreviateNum(n) {
    if (n >= 1_000_000) return (n / 1_000_000).toFixed(1) + 'M';
    if (n >= 1_000)     return (n / 1_000).toFixed(1) + 'K';
    return n.toLocaleString();
}
