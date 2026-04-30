// ==================== POS Cart Management ====================

let cart = [];
let scannedBarcode = '';

function addToCart(product, quantity = 1) {
    const existingItem = cart.find(item => item.product_id === product.id);
    
    if (existingItem) {
        existingItem.quantity += quantity;
        existingItem.subtotal = existingItem.quantity * existingItem.unit_price;
    } else {
        cart.push({
            product_id: product.id,
            product_name: product.name,
            barcode: product.barcode,
            quantity: quantity,
            unit_price: parseFloat(product.sell_price),
            subtotal: quantity * parseFloat(product.sell_price)
        });
    }
    
    updateCartDisplay();
    showToast(`Added ${product.name} to cart`, 'success');
}

function removeFromCart(productId) {
    cart = cart.filter(item => item.product_id !== productId);
    updateCartDisplay();
}

function updateQuantity(productId, newQuantity) {
    const item = cart.find(item => item.product_id === productId);
    if (item) {
        if (newQuantity <= 0) {
            removeFromCart(productId);
        } else {
            item.quantity = newQuantity;
            item.subtotal = item.quantity * item.unit_price;
            updateCartDisplay();
        }
    }
}

function clearCart() {
    cart = [];
    updateCartDisplay();
}

function updateCartDisplay() {
    const cartItemsEl = document.getElementById('cart-items');
    const cartTotalEl = document.getElementById('cart-total');
    const cartCountEl = document.getElementById('cart-count');
    
    if (!cartItemsEl) return;
    
    // Update items list
    if (cart.length === 0) {
        cartItemsEl.innerHTML = '<p class="text-muted text-center mt-3">Cart is empty</p>';
    } else {
        cartItemsEl.innerHTML = cart.map(item => `
            <div class="cart-item">
                <div class="flex flex-col">
                    <span>${item.product_name}</span>
                    <small class="text-muted">${formatCurrency(item.unit_price)} x ${item.quantity}</small>
                </div>
                <div class="flex items-center gap-2">
                    <button class="btn btn-sm btn-secondary" onclick="updateQuantity(${item.product_id}, ${item.quantity - 1})">-</button>
                    <span>${item.quantity}</span>
                    <button class="btn btn-sm btn-secondary" onclick="updateQuantity(${item.product_id}, ${item.quantity + 1})">+</button>
                    <button class="btn btn-sm btn-danger" onclick="removeFromCart(${item.product_id})">✕</button>
                </div>
            </div>
        `).join('');
    }
    
    // Update total
    const total = cart.reduce((sum, item) => sum + item.subtotal, 0);
    if (cartTotalEl) {
        cartTotalEl.textContent = formatCurrency(total);
    }
    
    // Update count badge
    if (cartCountEl) {
        cartCountEl.textContent = cart.reduce((sum, item) => sum + item.quantity, 0);
    }
}

function getCartTotal() {
    return cart.reduce((sum, item) => sum + item.subtotal, 0);
}

// ==================== Barcode Scanner ====================

let scanner = null;

async function startScanner() {
    try {
        // Check if html5-qrcode is available
        if (typeof Html5Qrcode === 'undefined') {
            console.warn('html5-qrcode not loaded, using manual input only');
            return;
        }
        
        scanner = new Html5Qrcode("scanner-container");
        
        const config = { 
            fps: 10, 
            qrbox: { width: 250, height: 150 },
            aspectRatio: 1.0
        };
        
        await scanner.start(
            { facingMode: "environment" },
            config,
            onScanSuccess,
            onScanFailure
        );
    } catch (error) {
        console.error('Failed to start scanner:', error);
        showToast('Camera access denied or not available', 'warning');
    }
}

function stopScanner() {
    if (scanner) {
        scanner.stop().then(() => {
            scanner = null;
        }).catch(err => console.error('Error stopping scanner:', err));
    }
}

function onScanSuccess(decodedText, decodedResult) {
    // Prevent duplicate scans
    if (decodedText === scannedBarcode) return;
    
    scannedBarcode = decodedText;
    console.log('Scanned barcode:', decodedText);
    
    // Look up product by barcode
    fetchAPI(`/api/products/barcode/${decodedText}`)
        .then(product => {
            if (product && product.id) {
                addToCart(product, 1);
                
                // Reset after short delay to allow re-scanning
                setTimeout(() => {
                    scannedBarcode = '';
                }, 500);
            } else {
                showToast('Product not found: ' + decodedText, 'warning');
                setTimeout(() => { scannedBarcode = ''; }, 500);
            }
        })
        .catch(error => {
            showToast('Error looking up product', 'error');
            setTimeout(() => { scannedBarcode = ''; }, 500);
        });
}

function onScanFailure(error) {
    // Scan failures are normal when no barcode is in view
    // console.warn('Scan failure:', error);
}

// Manual barcode input handler
function handleManualBarcodeInput(event) {
    if (event.key === 'Enter') {
        const barcode = event.target.value.trim();
        if (barcode) {
            fetchAPI(`/api/products/barcode/${barcode}`)
                .then(product => {
                    if (product && product.id) {
                        addToCart(product, 1);
                        event.target.value = '';
                    } else {
                        showToast('Product not found', 'warning');
                    }
                })
                .catch(error => {
                    showToast('Error looking up product', 'error');
                });
        }
    }
}

// ==================== Checkout Flow ====================

function checkout(paymentMethod = 'CASH') {
    if (cart.length === 0) {
        showToast('Cart is empty', 'warning');
        return;
    }
    
    const total = getCartTotal();
    
    if (paymentMethod === 'CASH') {
        const amountPaid = prompt(`Total: ${formatCurrency(total)}\n\nEnter amount paid:`, total.toString());
        if (amountPaid === null) return;
        
        const paid = parseFloat(amountPaid);
        if (isNaN(paid) || paid < total) {
            showToast('Insufficient payment amount', 'error');
            return;
        }
        
        processTransaction(paymentMethod, paid);
    } else {
        // QRIS - exact payment assumed
        processTransaction(paymentMethod, total);
    }
}

async function processTransaction(paymentMethod, amountPaid) {
    const total = getCartTotal();
    const changeAmount = amountPaid - total;
    
    try {
        const response = await postAPI('/api/transactions', {
            total_amount: total,
            payment_method: paymentMethod,
            amount_paid: amountPaid,
            change_amount: changeAmount,
            items: cart
        });
        
        if (response.success) {
            // Show receipt
            showReceipt(response.invoice_number, total, paymentMethod, changeAmount);
            
            // Clear cart
            clearCart();
            
            showToast('Transaction completed!', 'success');
        } else {
            showToast('Transaction failed: ' + response.error, 'error');
        }
    } catch (error) {
        showToast('Transaction error: ' + error.message, 'error');
    }
}

function showReceipt(invoiceNumber, total, paymentMethod, change) {
    const modal = document.getElementById('receipt-modal');
    if (!modal) {
        alert(`Receipt\n\nInvoice: ${invoiceNumber}\nTotal: ${formatCurrency(total)}\nPayment: ${paymentMethod}\nChange: ${formatCurrency(change)}`);
        return;
    }
    
    document.getElementById('receipt-invoice').textContent = invoiceNumber;
    document.getElementById('receipt-total').textContent = formatCurrency(total);
    document.getElementById('receipt-payment').textContent = paymentMethod;
    document.getElementById('receipt-change').textContent = formatCurrency(change);
    document.getElementById('receipt-date').textContent = formatDate(new Date());
    
    openModal('receipt-modal');
}

// ==================== Product Search for POS ====================

async function searchProductsPOS(query) {
    try {
        const products = await fetchAPI(`/api/products?search=${encodeURIComponent(query)}`);
        displayProductSearchResults(products);
    } catch (error) {
        console.error('Search error:', error);
    }
}

function displayProductSearchResults(products) {
    const resultsEl = document.getElementById('product-search-results');
    if (!resultsEl) return;
    
    if (products.length === 0) {
        resultsEl.innerHTML = '<p class="text-muted">No products found</p>';
        return;
    }
    
    resultsEl.innerHTML = products.map(product => `
        <div class="card mb-2" style="cursor: pointer;" onclick="addToCart({
            id: ${product.id},
            name: '${product.name.replace(/'/g, "\\'")}',
            sell_price: ${product.sell_price},
            stock: ${product.stock}
        }, 1)">
            <div class="flex justify-between items-center">
                <div>
                    <strong>${product.name}</strong>
                    <br><small class="text-muted">Stock: ${product.stock}</small>
                </div>
                <span class="text-gradient">${formatCurrency(product.sell_price)}</span>
            </div>
        </div>
    `).join('');
}

// ==================== Initialize POS Page ====================

onDOMReady(() => {
    // Start scanner if on POS page
    const scannerContainer = document.getElementById('scanner-container');
    if (scannerContainer) {
        startScanner();
    }
    
    // Setup manual barcode input
    const barcodeInput = document.getElementById('manual-barcode');
    if (barcodeInput) {
        barcodeInput.addEventListener('keypress', handleManualBarcodeInput);
    }
    
    // Setup product search
    const productSearch = document.getElementById('product-search');
    if (productSearch) {
        let searchTimeout;
        productSearch.addEventListener('input', (e) => {
            clearTimeout(searchTimeout);
            searchTimeout = setTimeout(() => {
                searchProductsPOS(e.target.value);
            }, 300);
        });
    }
    
    // Initialize cart display
    updateCartDisplay();
});

// Cleanup on page unload
window.addEventListener('beforeunload', () => {
    stopScanner();
});
