
import { Streamlit } from "streamlit-component-lib";

// FastAPI authentication service URL.
// Set VITE_API_BASE_URL before building the component for deployment.
// Local development falls back to localhost.
const API_BASE_URL = (
    import.meta.env.VITE_API_BASE_URL || "http://localhost:8000"
).replace(/\/+$/, "");

// Component container
const container = document.getElementById("auth-component");

// Prevent duplicate requests
let isRequestRunning = false;
let lastRequestSignature = null;

// Display messages safely
function displayMessage(message, type = "info") {
    if (!container) return;

    container.replaceChildren();

    const messageElement = document.createElement("p");
    messageElement.textContent = message;

    if (type === "error") {
        messageElement.style.color = "#dc2626";
    } else if (type === "success") {
        messageElement.style.color = "#16a34a";
    }

    container.appendChild(messageElement);
}

// Send requests to FastAPI
async function apiRequest(endpoint, method = "GET", body = null) {
    const options = {
        method,
        credentials: "include",
        headers: {
            "Content-Type": "application/json",
        },
    };

    if (body !== null) {
        options.body = JSON.stringify(body);
    }

    let response;

    try {
        response = await fetch(
            `${API_BASE_URL}${endpoint}`,
            options
        );
    } catch (error) {
        console.error("Authentication API connection error:", error);

        throw new Error(
            "Cannot connect to the authentication server. Please try again later."
        );
    }

    const responseData = await response.json().catch(() => ({}));

    if (!response.ok) {
        throw new Error(
            responseData.detail || "Authentication request failed."
        );
    }

    return responseData;
}

// Send results back to Streamlit
function sendResult(action, success, data = {}) {
    Streamlit.setComponentValue({
        action,
        success,
        ...data,
    });
}

// Handle login
async function handleLogin(email, password) {
    if (isRequestRunning) return;

    if (!email || !password) {
        sendResult("login", false, {
            message: "Email and password are required.",
        });
        return;
    }

    isRequestRunning = true;

    try {
        const result = await apiRequest(
            "/auth/login",
            "POST",
            { email, password }
        );

        sendResult("login", true, {
            user: result.user,
            message: result.message,
        });
    } catch (error) {
        sendResult("login", false, {
            message: error.message,
        });
    } finally {
        isRequestRunning = false;
    }
}

// Check existing browser session
async function handleSessionCheck() {
    if (isRequestRunning) return;

    isRequestRunning = true;

    try {
        const result = await apiRequest("/auth/session");

        sendResult("check_session", true, {
            user: result.user,
            message: "Session is valid.",
        });
    } catch (error) {
        sendResult("check_session", false, {
            message: error.message,
        });
    } finally {
        isRequestRunning = false;
    }
}

// Handle logout
async function handleLogout() {
    if (isRequestRunning) return;

    isRequestRunning = true;

    try {
        const result = await apiRequest(
            "/auth/logout",
            "POST"
        );

        sendResult("logout", true, {
            message: result.message,
        });
    } catch (error) {
        sendResult("logout", false, {
            message: error.message,
        });
    } finally {
        isRequestRunning = false;
    }
}

// Receive commands from Streamlit
function handleStreamlitEvent(event) {
    const args = event.detail.args || {};
    const action = args.action;

    if (!action || isRequestRunning) {
        return;
    }

    // Prevent the same command from running again
    // when Streamlit rerenders the component.
    const requestSignature = JSON.stringify({
        action,
        email: args.email || null,
        password: args.password || null,
    });

    if (requestSignature === lastRequestSignature) {
        return;
    }

    lastRequestSignature = requestSignature;

    switch (action) {
        case "login":
            handleLogin(args.email, args.password);
            break;

        case "check_session":
            handleSessionCheck();
            break;

        case "logout":
            handleLogout();
            break;

        default:
            console.warn("Unknown authentication action:", action);
            lastRequestSignature = null;
    }
}

// Listen for Streamlit render events
Streamlit.events.addEventListener(
    Streamlit.RENDER_EVENT,
    handleStreamlitEvent
);

// Tell Streamlit that the component is ready
Streamlit.setComponentReady();

// Set initial component height
Streamlit.setFrameHeight(60);
