(() => {
    "use strict";
    const icono = (tipo) => {
        const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
        ["width", "height"].forEach(a => svg.setAttribute(a, "21"));
        svg.setAttribute("viewBox", "0 0 24 24");
        svg.setAttribute("fill", "none");
        svg.setAttribute("stroke", "currentColor");
        svg.setAttribute("stroke-width", "2");
        svg.setAttribute("stroke-linecap", "round");
        svg.setAttribute("stroke-linejoin", "round");
        svg.setAttribute("aria-hidden", "true");
        const c = document.createElementNS(svg.namespaceURI, "circle");
        c.setAttribute("cx", 12);
        c.setAttribute("cy", 12);
        c.setAttribute("r", 9);
        svg.append(c);
        const path = document.createElementNS(svg.namespaceURI, "path");
        path.setAttribute("d", tipo === "success"?"m8 12 3 3 5-6": "M12 8v4m0 4h.01");
        svg.append(path);
        return svg;
    };
    function activarToast(nodo) {
        let tiempo = null, restante = ({success: 3000, info: 4000, warning: 5000})[nodo.dataset.tipo] || 0, inicio = 0;
        const cerrar = () => {
            clearTimeout(tiempo);
            nodo.remove();
        };
        const pausa = () => {
            if (tiempo) {
                clearTimeout(tiempo);
                tiempo = null;
                restante = Math.max(0, restante-(Date.now()-inicio));
            }
        };
        const iniciar = () => {
            if (restante && !tiempo) {
                inicio = Date.now();
                tiempo = setTimeout(cerrar, restante);
            }
        };
        nodo.querySelector("button")?.addEventListener("click", cerrar);
        nodo.addEventListener("mouseenter", pausa);
        nodo.addEventListener("mouseleave", iniciar);
        nodo.addEventListener("focusin", pausa);
        nodo.addEventListener("focusout", () => {
            if (!nodo.matches(":focus-within")) iniciar();
        });
        iniciar();
    }
    function toast(mensaje, tipo = "info") {
        const destino = document.getElementById("toasts-huellitas");
        if (!destino) return;
        const nodo = document.createElement("div");
        nodo.className = "toast-huellitas";
        nodo.dataset.tipo = tipo;
        nodo.setAttribute("role", tipo === "error"?"alert": "status");
        const imagen = document.createElement("span");
        imagen.className = "toast-icono";
        imagen.append(icono(tipo));
        const texto = document.createElement("p");
        texto.textContent = mensaje;
        const boton = document.createElement("button");
        boton.type = "button";
        boton.setAttribute("aria-label", "Cerrar aviso");
        const svg = icono("info");
        svg.querySelector("circle")?.remove();
        svg.querySelector("path")?.setAttribute("d", "m6 6 12 12M6 18 18 6");
        boton.append(svg);
        nodo.append(imagen, texto, boton);
        destino.append(nodo);
        activarToast(nodo);
    }
    document.querySelectorAll(".toast-huellitas").forEach(activarToast);
    document.addEventListener("click", e => {
        document.querySelectorAll(".menu-nav[open]").forEach(menu => {
            if (!menu.contains(e.target)) menu.open = false;
        });
    });
    document.addEventListener("keydown", e => {
        if (e.key === "Escape") document.querySelectorAll(".menu-nav[open]").forEach(menu => {
            menu.open = false;
            menu.querySelector("summary")?.focus();
        });
    });
    // Contadores administrativos y notificaciones, sin refrescar la página.
    let consultando = false;
    async function contadores() {
        if (document.hidden || consultando) return;
        const nodos = [...document.querySelectorAll("[data-contador-general]")];
        if (!nodos.length) return;
        consultando = true;
        try {
            const grupos = new Map();
            nodos.forEach(n => {
                const url = n.dataset.url;
                if (!grupos.has(url)) grupos.set(url, []);
                grupos.get(url).push(n);
            });
            await Promise.all([...grupos.entries()].map(async ([url, grupo]) => {
                try {
                    const r = await fetch(url, {
                        credentials: "same-origin",
                        cache: "no-store",
                        headers: {"X-Requested-With": "XMLHttpRequest"}
                    });
                    if (!r.ok) return;
                    const datos = await r.json();
                    datos.administracion = (datos.moderacion || 0)+(datos.reportes || 0);
                    grupo.forEach(n => {
                        const cantidad = datos[n.dataset.contadorGeneral];
                        if (Number.isInteger(cantidad) && cantidad >= 0) {
                            n.textContent = cantidad>99?"99+": String(cantidad);
                            n.hidden = !cantidad;
                            n.setAttribute("aria-label", cantidad+" pendientes");
                        }
                    });
                } catch (_){}
            }));
        } finally {
            consultando = false;
        }
    }
    contadores();
    setInterval(contadores, 10000);
    document.addEventListener("visibilitychange", contadores);
    // Confirmación accesible de decisiones administrativas delicadas.
    document.addEventListener("submit", e => {
        const f = e.target;
        if (e.defaultPrevented || !f.dataset.confirmacion || f.dataset.confirmada === "1") return;
        if (typeof HTMLDialogElement === "undefined" || !HTMLDialogElement.prototype.showModal) return;
        e.preventDefault();
        if (document.querySelector(".confirmacion-huellitas[open]")) return;
        const botonOriginal = e.submitter;
        const dialog = document.createElement("dialog");
        dialog.className = "confirmacion-huellitas";
        const titulo = document.createElement("h2");
        titulo.textContent = "Confirmar decisión";
        titulo.id = "titulo-confirmacion-huellitas";
        dialog.setAttribute("aria-labelledby", titulo.id);
        const texto = document.createElement("p");
        texto.textContent = f.dataset.confirmacion;
        const acciones = document.createElement("div");
        acciones.className = "acciones-editor";
        const volver = document.createElement("button");
        volver.type = "button";
        volver.textContent = "Volver";
        volver.className = "boton-perfil-secundario";
        const confirmar = document.createElement("button");
        confirmar.type = "button";
        confirmar.textContent = "Confirmar";
        confirmar.className = "boton-perfil";
        acciones.append(volver, confirmar);
        dialog.append(titulo, texto, acciones);
        document.body.append(dialog);
        volver.addEventListener("click", () => dialog.close());
        confirmar.addEventListener("click", () => {
            f.dataset.confirmada = "1";
            dialog.close();
            f.requestSubmit(botonOriginal || undefined);
        });
        dialog.addEventListener("close", () => {
            dialog.remove();
            delete f.dataset.confirmada;
            botonOriginal?.focus();
        }, {once: true});
        dialog.showModal();
        volver.focus();
    });
    // Envíos normales: feedback de carga sin modificar el valor del submitter.
    document.addEventListener("submit", e => {
        const f = e.target;
        if (e.defaultPrevented || !f.matches(".formulario-cuenta") || f.matches(".form-guardar")) return;
        if (f.getAttribute("aria-busy") === "true") {
            e.preventDefault();
            return;
        }
        const boton = e.submitter;
        f.setAttribute("aria-busy", "true");
        boton?.classList.add("accion-cargando");
    });
    window.addEventListener("pageshow", () => {
        document.querySelectorAll('.formulario-cuenta[aria-busy="true"]').forEach(f => {
            f.removeAttribute("aria-busy");
            f.querySelectorAll(".accion-cargando").forEach(b => b.classList.remove("accion-cargando"));
        });
    });
    // Guardadas: POST con CSRF y comprobación de la respuesta del servidor.
    document.addEventListener("submit", async e => {
        const form = e.target;
        if (!form.matches(".form-guardar")) return;
        e.preventDefault();
        const boton = e.submitter || form.querySelector("button[name=accion]");
        if (!boton || boton.disabled) return;
        const datos = new FormData(form);
        datos.set("accion", boton.value);
        boton.disabled = true;
        form.setAttribute("aria-busy", "true");
        try {
            const respuesta = await fetch(form.action, {
                method: "POST",
                body: datos,
                credentials: "same-origin",
                headers: {"X-Requested-With": "XMLHttpRequest"}
            });
            if (!respuesta.ok || !(respuesta.headers.get("content-type") || "").includes("application/json")) throw Error("No se pudo actualizar la publicación guardada.");
            const r = await respuesta.json();
            if (!r.ok) throw Error("No se pudo actualizar.");
            const guardada = Boolean(r.guardada);
            document.querySelectorAll(".form-guardar").forEach(f => {
                if (f.dataset.publicacion !== form.dataset.publicacion) return;
                const b = f.querySelector("button");
                if (!b) return;
                b.value = guardada?"quitar": "guardar";
                b.setAttribute("aria-pressed", String(guardada));
                const etiqueta = guardada?"Quitar de guardadas": "Guardar publicación";
                b.title = etiqueta;
                b.setAttribute("aria-label", etiqueta);
                b.classList.toggle("marcador-activo", guardada);
                b.querySelector("svg")?.setAttribute("fill", guardada?"currentColor": "none");
                const texto = b.querySelector("span");
                if (texto) texto.textContent = guardada?"Guardada": "Guardar";
            });
            const lista = form.closest("[data-lista-guardadas]");
            if (lista && !guardada) {
                form.closest("article")?.remove();
                if (!lista.querySelector("article")) {
                    const p = document.createElement("p");
                    p.className = "estado-vacio";
                    p.textContent = "No hay más publicaciones guardadas en esta página.";
                    lista.append(p);
                }
            }
            toast(guardada?"Publicación guardada.": "Publicación retirada de guardadas.", "success");
        } catch (error) {
            toast(error.message || "No se pudo completar la acción.", "error");
        }
        finally {
            boton.disabled = false;
            form.removeAttribute("aria-busy");
        }
    });
})();
