function formatRut(input) {
    let rut = input.value.replace(/[^0-9kK]/g, '').toUpperCase();
    if (rut.length > 1) {
        let dv = rut.slice(-1);
        let body = rut.slice(0, -1);

        let formattedBody = '';
        for (let i = body.length - 1; i >= 0; i--) {
            formattedBody = body[i] + formattedBody;
            if ((body.length - i) % 3 === 0 && i !== 0) {
                formattedBody = '.' + formattedBody;
            }
        }

        input.value = formattedBody + '-' + dv;
    } else {
        input.value = rut;
    }
}

function formatRutString(rutString) {
    if (!rutString) return '';
    const rutLimpio = rutString.replace(/[^0-9kK]/g, '').toUpperCase();
    if (rutLimpio.length < 2) return rutLimpio;

    const dv = rutLimpio.slice(-1);
    let body = rutLimpio.slice(0, -1);

    body = new Intl.NumberFormat('de-DE').format(body);

    return `${body}-${dv}`;
}

// Función para escapar HTML y prevenir XSS
function escapeHtml(text) {
    if (text === null || text === undefined) return '';
    return String(text)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
}

// Helper para escapar valores dentro de eventos onclick (ej: onclick="func('VALOR')")
function escapeOnClickValue(text) {
    if (text === null || text === undefined) return '';
    // Escapamos backslashes primero, luego comillas simples para JS, y comillas dobles para HTML
    return String(text)
        .replace(/\\/g, "\\\\")
        .replace(/'/g, "\\'")
        .replace(/"/g, "&quot;");
}

// Global CSRF Token
window.csrfToken = null;

async function initCsrfToken() {
    try {
        if (typeof eel !== 'undefined' && eel.get_csrf_token) {
            window.csrfToken = await eel.get_csrf_token()();
        } else {
            console.warn("Eel not ready or get_csrf_token not exposed");
        }

        if (!window.csrfToken) {
            console.error("CSRF Token is empty!");
        } else {
            console.log("CSRF Token initialized.");
        }
    } catch (error) {
        console.error("Error al obtener el token CSRF:", error);
    }
}