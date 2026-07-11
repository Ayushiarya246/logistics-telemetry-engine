const API_BASE = "http://127.0.0.1:8000/api/v1";
let jwtToken = "";

/* --------------------------------------------------------- */
/* View Switching Utilities                                  */
/* --------------------------------------------------------- */
function switchView(viewId){
    document.getElementById("view-login").classList.add("d-none");
    document.getElementById("view-signup").classList.add("d-none");
    document.getElementById("view-dashboard").classList.add("d-none");

    document.getElementById(viewId).classList.remove("d-none");
}

/* --------------------------------------------------------- */
/* Cryptographic Claims Engine (JWT Decoder)                */
/* --------------------------------------------------------- */
function getUserRoleFromToken(token) {
    try {
        const base64Url = token.split('.')[1];
        const base64 = base64Url.replace(/-/g, '+').replace(/_/g, '/');
        const jsonPayload = decodeURIComponent(window.atob(base64).split('').map(function(c) {
            return '%' + ('00' + c.charCodeAt(0).toString(16)).slice(-2);
        }).join(''));

        return JSON.parse(jsonPayload).role; 
    } catch (e) {
        console.error("Failed to parse cryptographic role context:", e);
        return null;
    }
}

/* --------------------------------------------------------- */
/* Client-Side Role-Based Access Control (RBAC)             */
/* --------------------------------------------------------- */
function enforceFrontendRBAC(role) {

    const ingestCard = document.getElementById("panel-telemetry");
    const searchCard = document.getElementById("panel-search");
    const trackCard = document.getElementById("panel-track");

    ingestCard.classList.add("d-none");
    searchCard.classList.add("d-none");
    trackCard.classList.add("d-none");

    switch(role){

        case "admin":
            ingestCard.classList.remove("d-none");
            searchCard.classList.remove("d-none");
            trackCard.classList.remove("d-none");
            break;

        case "driver":
            ingestCard.classList.remove("d-none");
            break;

        case "warehouse_manager":
            searchCard.classList.remove("d-none");
            trackCard.classList.remove("d-none");
            break;

        case "customer":
            trackCard.classList.remove("d-none");
            break;
    }
}

/* --------------------------------------------------------- */
/* KPI Metric Initializer                                    */
/* --------------------------------------------------------- */
async function initializeDashboardMetrics() {
    try {
        // Query database telemetry logs to populate dashboard summary values
        const response = await fetch(`${API_BASE}/search?q=`, {
            headers: { "Authorization": "Bearer " + jwtToken }
        });
        const data = await response.json();
        if (Array.isArray(data)) {
            document.getElementById("packageCount").innerText = data.length;
        } else {
            document.getElementById("packageCount").innerText = "0";
        }
    } catch (err) {
        document.getElementById("packageCount").innerText = "Err";
    }
}

/* --------------------------------------------------------- */
/* Output Renderer                                           */
/* --------------------------------------------------------- */
function showOutput(data){
    document.getElementById("output").innerHTML = JSON.stringify(data, null, 4);
}

/* --------------------------------------------------------- */
/* Global Notification Engine                                */
/* --------------------------------------------------------- */
function notify(message, color="success"){
    const toast = document.createElement("div");
    toast.className = `alert alert-${color} position-fixed shadow-lg`;
    toast.style.right = "20px";
    toast.style.top = "20px";
    toast.style.zIndex = "9999";
    toast.innerHTML = message;

    document.body.appendChild(toast);

    setTimeout(() => {
        toast.remove();
    }, 2500);
}

/* --------------------------------------------------------- */
/* Signup Operation                                         */
/* --------------------------------------------------------- */
async function handleSignup(){
    const email = document.getElementById("signup-email").value;
    const password = document.getElementById("signup-password").value;
    const role = document.getElementById("signup-role").value;

    try {
        const response = await fetch(`${API_BASE}/auth/signup`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ email, password, role })
        });

        const data = await response.json();
        if (!response.ok) throw new Error(data.detail || "Validation error.");

        notify("Account Created Successfully ✅");
        switchView("view-login");
    }
    catch (err) {
        notify(err.message, "danger");
    }
}

/* --------------------------------------------------------- */
/* Login & Authentication Gateway                            */
/* --------------------------------------------------------- */
async function handleLogin(){
    const email = document.getElementById("login-email").value;
    const password = document.getElementById("login-password").value;

    try {
        const form = new URLSearchParams();
        form.append("username", email);
        form.append("password", password);

        const response = await fetch(`${API_BASE}/auth/login`, {
            method: "POST",
            body: form
        });

        const data = await response.json();
        if (!response.ok) throw new Error(data.detail || "Authentication validation failed.");

        jwtToken = data.access_token;
        
        const userRole = getUserRoleFromToken(jwtToken);

        localStorage.setItem("jwt", jwtToken);
        localStorage.setItem("role", userRole);
        localStorage.setItem("email", email);
        
        document.getElementById("authStatus").className = "badge bg-primary";
        document.getElementById("authStatus").innerHTML = `<i class="bi bi-shield-lock me-1"></i> ${email} (${userRole.toUpperCase()})`;

        enforceFrontendRBAC(userRole);
        
        // Spin up live data metric calculations immediately upon session start
        if(userRole==="admin" || userRole==="warehouse_manager"){
            await initializeDashboardMetrics();
        }

        notify("Login Successful 🚀");
        switchView("view-dashboard");
    }
    catch (err) {
        notify(err.message, "danger");
    }
}

/* --------------------------------------------------------- */
/* Logout Operation                                          */
/* --------------------------------------------------------- */
function handleLogout(){

    jwtToken = "";

    localStorage.removeItem("jwt");
    localStorage.removeItem("role");
    localStorage.removeItem("email");

    document.getElementById("authStatus").className = "badge bg-danger";
    document.getElementById("authStatus").innerHTML = "Not Logged In";

    switchView("view-login");

    notify("Session Terminated","warning");
}

/* --------------------------------------------------------- */
/* Submit Telemetry Ingestion                                */
/* --------------------------------------------------------- */
async function submitTelemetry(event){
    // Safe reference pattern fallback for implicit inline browser events
    const button = document.getElementById("submitBtn");
    
    button.disabled = true;
    const originalContent = button.innerHTML;
    button.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>Submitting...';

    const payload = {
        package_id: document.getElementById("pkgId").value,
        courier_id: document.getElementById("courierId").value,
        status: document.getElementById("status").value,
        current_location: document.getElementById("location").value,
        latitude: parseFloat(document.getElementById("lat").value || 0),
        longitude: parseFloat(document.getElementById("lon").value || 0)
    };

    try {
        const response = await fetch(`${API_BASE}/telemetry`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "Authorization": "Bearer " + jwtToken
            },
            body: JSON.stringify(payload)
        });

        const data = await response.json();
        if (!response.ok) throw new Error(data.detail || "Ingestion gateway error.");

        notify("Telemetry Submitted Successfully");
        showOutput(data);

        const role = localStorage.getItem("role");

        if (role === "admin" || role === "warehouse_manager") {
            await initializeDashboardMetrics();
        }

        document.getElementById("pkgId").value = "";
        document.getElementById("courierId").value = "";
        document.getElementById("status").value = "";
        document.getElementById("location").value = "";
        document.getElementById("lat").value = "";
        document.getElementById("lon").value = "";
    }
    catch (err) {
        notify(err.message, "danger");
    }

    button.disabled = false;
    button.innerHTML = originalContent;
}

/* --------------------------------------------------------- */
/* Search (Bootstrap 5 Structural Matrix View)               */
/* --------------------------------------------------------- */
async function executeClusterSearch(){
    const query = document.getElementById("searchQuery").value;

    try {
        const response = await fetch(
            `${API_BASE}/search?q=${encodeURIComponent(query)}`,
            {
                headers: { "Authorization": "Bearer " + jwtToken }
            }
        );

        const data = await response.json();
        if (!Array.isArray(data)) {
            showOutput(data);
            return;
        }

        let html = `
        <div class="table-responsive">
            <table class="table table-striped table-hover table-bordered align-middle m-0">
                <thead class="table-dark">
                    <tr>
                        <th><i class="bi bi-box-seam me-2"></i>Package ID</th>
                        <th><i class="bi bi-person-badge me-2"></i>Courier ID</th>
                        <th><i class="bi bi-info-circle me-2"></i>Status</th>
                        <th><i class="bi bi-geo-alt me-2"></i>Current Node Location</th>
                    </tr>
                </thead>
                <tbody>
        `;

        data.forEach(item => {
            html += `
            <tr>
                <td class="fw-bold text-primary">${item.package_id}</td>
                <td><span class="badge bg-secondary">${item.courier_id}</span></td>
                <td><span class="badge bg-info text-dark">${item.status}</span></td>
                <td>${item.current_location}</td>
            </tr>
            `;
        });

        html += `</tbody></table></div>`;
        document.getElementById("output").innerHTML = html;
    }
    catch (err) {
        notify(err.message, "danger");
    }
}

/* --------------------------------------------------------- */
/* Cache-Aside Identity Lookup (Track)                       */
/* --------------------------------------------------------- */
async function executeIdLookup(){
    const id = document.getElementById("trackQuery").value;

    try {
        const response = await fetch(
            `${API_BASE}/telemetry/${id}`,
            {
                headers: { "Authorization": "Bearer " + jwtToken }
            }
        );

        const data = await response.json();
        showOutput(data);
    }
    catch (err) {
        notify(err.message, "danger");
    }
}
/* --------------------------------------------------------- */
/* Restore Previous Session                                  */
/* --------------------------------------------------------- */

window.onload = async function () {

    jwtToken = localStorage.getItem("jwt");

    if (!jwtToken) {
        return;
    }

    const role = localStorage.getItem("role");
    const email = localStorage.getItem("email");

    document.getElementById("authStatus").className = "badge bg-primary";
    document.getElementById("authStatus").innerHTML =
        `<i class="bi bi-shield-lock me-1"></i> ${email} (${role.toUpperCase()})`;

    switchView("view-dashboard");

    enforceFrontendRBAC(role);

    if (role === "admin" || role === "warehouse_manager") {
        await initializeDashboardMetrics();
    }
};