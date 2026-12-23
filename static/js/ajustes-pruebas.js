(() => {
    "use strict";

    // Legal documents: the form stays in the same tab, with no silent consent.
    document.querySelectorAll("[data-documentos-consentimiento]").forEach(panel => {
        const form = panel.closest("form");
        if (!form) return;
        const token = form.querySelector("[name=csrfmiddlewaretoken]")?.value;
        const errorGeneral = panel.querySelector(".error-documentos");
        panel.querySelectorAll("[data-abrir-documento]").forEach(boton => {
            boton.addEventListener("click", () => {
                const dialogo = panel.querySelector("#dialogo-" + boton.dataset.abrirDocumento);
                if (!dialogo) return;
                if (typeof dialogo.showModal !== "function") {
                    errorGeneral.textContent = "Actualiza el navegador para poder consultar los documentos.";
                    errorGeneral.hidden = false;
                    return;
                }
                dialogo.querySelector(".error-documentos").hidden = true;
                dialogo.showModal();
                dialogo.querySelector(".dialogo-documento-texto").scrollTop = 0;
                dialogo.querySelector(".boton-cerrar-documento").focus();
            });
        });
        panel.querySelectorAll("[data-cerrar-documento]").forEach(boton => {
            boton.addEventListener("click", () => boton.closest("dialog").close());
        });
        panel.querySelectorAll("[data-confirmar-documento]").forEach(boton => {
            boton.addEventListener("click", async () => {
                const documento = boton.dataset.confirmarDocumento;
                const dialogo = boton.closest("dialog");
                const error = dialogo.querySelector(".error-documentos");
                const casilla = panel.querySelector('input[name="' + documento + '"]');
                if (!casilla || boton.disabled || !dialogo.open) return;
                boton.disabled = true;
                error.hidden = true;
                try {
                    const datos = new URLSearchParams({documento, csrfmiddlewaretoken: token});
                    const respuesta = await fetch(panel.dataset.urlConfirmar, {
                        method: "POST", body: datos, credentials: "same-origin",
                        headers: {"X-Requested-With": "XMLHttpRequest"}
                    });
                    if (!respuesta.ok || !(respuesta.headers.get("content-type") || "").includes("application/json")) throw Error();
                    if (!(await respuesta.json()).ok) throw Error();
                    casilla.disabled = false;
                    casilla.checked = true;
                    errorGeneral.hidden = true;
                    dialogo.close();
                    casilla.focus();
                } catch (_) {
                    error.textContent = "No se pudo registrar la confirmación. Intenta de nuevo.";
                    error.hidden = false;
                } finally {
                    boton.disabled = false;
                }
            });
        });
        form.addEventListener("submit", evento => {
            const pendientes = [...panel.querySelectorAll('input[type="checkbox"]')].filter(c => c.disabled);
            if (!pendientes.length) return;
            evento.preventDefault();
            errorGeneral.textContent = "Abre ambos documentos y confirma la lectura antes de continuar.";
            errorGeneral.hidden = false;
            panel.querySelector('[data-abrir-documento="' + pendientes[0].name + '"]')?.focus();
        });
    });

    // Avisos y sanciones tienen espacios de identificadores distintos.
    const formulariosLectura = [...document.querySelectorAll("[data-lectura-automatica]")];
    let consultandoLectura = false;
    async function marcarLecturas() {
        if (document.hidden || consultandoLectura) return;
        consultandoLectura = true;
        try {
            for (const form of formulariosLectura) {
                if (form.hasAttribute("data-lectura-historial") && !form.closest("details")?.open) continue;
                const campos = [...form.querySelectorAll('input[name="aviso"], input[name="sancion"]')];
                if (!campos.length) continue;
                try {
                    const respuesta = await fetch(form.action, {
                        method: "POST", body: new FormData(form), credentials: "same-origin",
                        cache: "no-store", headers: {"X-Requested-With": "XMLHttpRequest"}
                    });
                    if (!respuesta.ok || !(respuesta.headers.get("content-type") || "").includes("application/json")) continue;
                    const resultado = await respuesta.json();
                    if (!resultado.ok) continue;
                    const ids = new Set(campos.map(c => c.name + "-" + c.value));
                    document.querySelectorAll("[data-aviso-id]").forEach(tarjeta => {
                        if (!ids.has(tarjeta.dataset.avisoId)) return;
                        tarjeta.querySelector("[data-indicador-nuevo]")?.remove();
                        tarjeta.classList.add("aviso-leido");
                    });
                    campos.forEach(c => c.remove());
                    if (Number.isInteger(resultado.avisos)) {
                        document.querySelectorAll('[data-contador-general="avisos"]').forEach(nodo => {
                            nodo.textContent = resultado.avisos > 99 ? "99+" : String(resultado.avisos);
                            nodo.hidden = !resultado.avisos;
                            nodo.setAttribute("aria-label", resultado.avisos + " pendientes");
                        });
                    }
                } catch (_) {
                    // Si la conexión falla, los avisos siguen sin marcarse y se reintenta.
                }
            }
        } finally {
            consultandoLectura = false;
        }
    }
    if (formulariosLectura.length) {
        marcarLecturas();
        document.addEventListener("visibilitychange", marcarLecturas);
        window.addEventListener("focus", marcarLecturas);
        document.querySelectorAll(".historial-sanciones").forEach(d => d.addEventListener("toggle", marcarLecturas));
        const intervalo = setInterval(() => {
            if (!formulariosLectura.some(f => f.querySelector('input[name="aviso"], input[name="sancion"]'))) clearInterval(intervalo);
            else marcarLecturas();
        }, 5000);
    }

    // Resend cooldown based on server time remaining.
    document.querySelectorAll("[data-reenvio-segundos]").forEach(boton => {
        const segundos = Number(boton.dataset.reenvioSegundos) || 0;
        if (segundos <= 0) {
            boton.disabled = false;
            return;
        }
        const limite = Date.now() + segundos * 1000;
        boton.disabled = true;
        const actualizar = () => {
            const faltan = Math.max(0, Math.ceil((limite - Date.now()) / 1000));
            boton.textContent = faltan ? "Reenviar en " + faltan + " s" : "Reenviar correo";
            boton.disabled = faltan > 0;
            if (!faltan) clearInterval(intervalo);
        };
        const intervalo = setInterval(actualizar, 250);
        actualizar();
    });

    // Remove an accidentally selected optional evidence before submitting.
    document.querySelectorAll("[data-evidencia-adjunta]").forEach(grupo => {
        const archivo = grupo.querySelector('input[type="file"]');
        const imagen = grupo.querySelector(".miniatura-evidencia");
        const quitar = grupo.querySelector("[data-quitar-evidencia]");
        if (!archivo || !imagen || !quitar) return;
        let urlTemporal = null;
        const liberar = () => {
            if (urlTemporal) URL.revokeObjectURL(urlTemporal);
            urlTemporal = null;
            imagen.hidden = true;
            imagen.removeAttribute("src");
        };
        const actualizar = () => {
            liberar();
            const foto = archivo.files?.[0];
            quitar.hidden = !foto;
            if (foto && ["image/jpeg", "image/png", "image/webp"].includes(foto.type) && foto.size <= 5 * 1024 * 1024) {
                urlTemporal = URL.createObjectURL(foto);
                imagen.src = urlTemporal;
                imagen.hidden = false;
            }
        };
        archivo.addEventListener("change", actualizar);
        quitar.addEventListener("click", () => {
            archivo.value = "";
            actualizar();
            archivo.focus();
        });
        window.addEventListener("pagehide", liberar);
        window.addEventListener("pageshow", actualizar);
        actualizar();
    });
})();
