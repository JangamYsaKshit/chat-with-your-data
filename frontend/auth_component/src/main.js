import { Streamlit } from "streamlit-component-lib";

const API_BASE_URL = (
    import.meta.env.VITE_API_BASE_URL ||
    "http://localhost:8000"
).replace(/\/+$/, "");

let isRequestRunning = false;
let lastRequestSignature = null;


async function apiRequest(endpoint, options = {}) {
    const response = await fetch(`${API_BASE_URL}${endpoint}`, {
        ...options,
        credentials: "include",
        headers: {
            "Content-Type": "application/json",
            ...(options.headers || {}),
        },
    });

    let data = {};

    try {
        data = await response.json();
    } catch {
        data = {};
    }

    if (!response.ok) {
        const message =
            data.detail ||
            data.message ||
            `Request failed with status ${response.status}.`;

        const error = new Error(message);
        error.status = response.status;
        throw error;
    }

    return data;
}


function sendResult(action, result) {
    Streamlit.setComponentValue({
        action,
        ...result,
    });
}


async function handleLogin(email, password) {
    try {
        const data = await apiRequest("/auth/login", {
            method: "POST",
            body: JSON.stringify({
                email,
                password,
            }),
        });

        sendResult("login", {
            success: true,
            authenticated: true,
            user: data.user,
            message: data.message || "Login successful.",
        });
    } catch (error) {
        sendResult("login", {
            success: false,
            authenticated: false,
            message: error.message || "Unable to sign in.",
        });
    }
}


async function handleSessionCheck() {
    try {
        const data = await apiRequest("/auth/session", {
            method: "GET",
        });

        sendResult("check_session", {
            success: true,
            authenticated: Boolean(data.authenticated),
            user: data.user || null,
            message: data.authenticated
                ? "Session is valid."
                : "No active session.",
        });
    } catch (error) {
        sendResult("check_session", {
            success: false,
            authenticated: false,
            user: null,
            message:
                error.message ||
                "Unable to contact the authentication service.",
            status: error.status || null,
        });
    }
}


async function handleLogout() {
    try {
        const data = await apiRequest("/auth/logout", {
            method: "POST",
        });

        sendResult("logout", {
            success: true,
            authenticated: false,
            user: null,
            message: data.message || "Logout successful.",
        });
    } catch (error) {
        sendResult("logout", {
            success: false,
            authenticated: true,
            message: error.message || "Unable to log out.",
        });
    }
}


async function processAction(args) {
    const action = args.action;

    if (action === "login") {
        await handleLogin(args.email, args.password);
        return;
    }

    if (action === "check_session") {
        await handleSessionCheck();
        return;
    }

    if (action === "logout") {
        await handleLogout();
        return;
    }

    sendResult(action || "unknown", {
        success: false,
        message: "Unsupported authentication action.",
    });
}


function onRender(event) {
    const args = event.detail.args || {};

    const signature = JSON.stringify({
        action: args.action,
        email: args.email || null,
        password: args.password || null,
    });

    if (isRequestRunning || signature === lastRequestSignature) {
        return;
    }

    lastRequestSignature = signature;
    isRequestRunning = true;

    processAction(args)
        .catch((error) => {
            sendResult(args.action || "unknown", {
                success: false,
                authenticated: false,
                message: error.message || "Authentication request failed.",
            });
        })
        .finally(() => {
            isRequestRunning = false;
        });
}


Streamlit.events.addEventListener(
    Streamlit.RENDER_EVENT,
    onRender
);

Streamlit.setComponentReady();
Streamlit.setFrameHeight(60);