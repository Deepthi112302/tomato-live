const API_URL = "https://tomato-live-0wov.onrender.com";

async function placeOrder() {
    const message = document.getElementById("message");
    message.textContent = "Placing your order...";

    const token = document.getElementById("token").value.trim();

    const orderData = {
        restaurant_id: Number(document.getElementById("restaurantId").value),
        item_name: document.getElementById("itemName").value.trim(),
        quantity: Number(document.getElementById("quantity").value),
        total_amount: Number(document.getElementById("totalAmount").value)
    };

    if (!token || !orderData.item_name ||
        orderData.quantity < 1 || orderData.total_amount <= 0) {
        message.textContent = "Please enter valid order details and customer token.";
        return;
    }

    try {
        const response = await fetch(`${API_URL}/api/orders/`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "Authorization": `Bearer ${token}`,
                "Idempotency-Key": `frontend-${crypto.randomUUID()}`
            },
            body: JSON.stringify(orderData)
        });

        const result = await response.json();

        if (!response.ok) {
            throw new Error(result.detail?.[0]?.msg || result.detail || "Order failed");
        }

        document.getElementById("orderId").value = result.id;

        message.innerHTML =
            `Order placed successfully!<br>
             Order ID: ${result.id}<br>
             Status: ${result.status}<br>
             Total: ₹${result.total}`;
    } catch (error) {
        message.textContent = "Error: " + error.message;
    }
}

async function trackOrder() {
    const resultBox = document.getElementById("trackingResult");
    const orderId = document.getElementById("orderId").value;
    const token = document.getElementById("token").value.trim();

    if (!orderId || !token) {
        resultBox.textContent = "Enter an order ID and customer token.";
        return;
    }

    resultBox.textContent = "Fetching order details...";

    try {
        const response = await fetch(`${API_URL}/api/orders/${orderId}`, {
            headers: {
                "Authorization": `Bearer ${token}`
            }
        });

        const result = await response.json();

        if (!response.ok) {
            throw new Error(result.detail || "Unable to fetch order");
        }

        resultBox.innerHTML = `
            <strong>Order #${result.id}</strong><br>
            Food: ${result.item_name}<br>
            Quantity: ${result.quantity}<br>
            Total: ₹${result.total}<br>
            Status: <strong>${result.status}</strong>
        `;
    } catch (error) {
        resultBox.textContent = "Error: " + error.message;
    }
}
