document.addEventListener("DOMContentLoaded", () => {

    const distribucion = document.querySelector(
        ".distribucion-mensajeria"
    );

    if (!distribucion) return;

    const estado = document.getElementById(
        "estado-mensajeria"
    );

    let actualizando = false;
    let enviando = false;
    let revision = 0;

    // Mostrar avisos únicamente cuando sean necesarios.

    function mostrarAviso(texto, tipo = "") {

        if (!estado) return;

        estado.textContent = texto;
        estado.dataset.tipo = tipo;
        estado.hidden = !texto;

    }

    function desplazarAlFinal() {

        const historial = document.getElementById(
            "historial-chat"
        );

        if (historial) {

            historial.scrollTop =
                historial.scrollHeight;

        }

    }

    const historialInicial = document.getElementById(
        "historial-chat"
    );

    if (historialInicial?.dataset.scrollFinal === "si") {

        desplazarAlFinal();

    }

    // Obtener contenido actualizado desde Django.

    async function obtenerPagina(url) {

        const respuesta = await fetch(url, {

            method: "GET",

            credentials: "same-origin",

            cache: "no-store",

            headers: {
                "X-Requested-With": "XMLHttpRequest"
            }

        });

        if (!respuesta.ok) {

            throw new Error(
                "No se pudo actualizar la conversación."
            );

        }

        const html = await respuesta.text();

        const documento = new DOMParser().parseFromString(
            html,
            "text/html"
        );

        if (!documento.querySelector(
            ".distribucion-mensajeria"
        )) {

            throw new Error(
                "No se pudo acceder a la mensajería."
            );

        }

        return {

            documento: documento,
            url: respuesta.url

        };

    }

    // Actualizar la lista de conversaciones.

    function actualizarLista(documento) {

        const actual = document.querySelector(
            ".panel-conversaciones"
        );

        const nuevo = documento.querySelector(
            ".panel-conversaciones"
        );

        if (!actual || !nuevo) return;

        if (actual.innerHTML === nuevo.innerHTML) return;

        const listaActual = actual.querySelector(
            ".lista-conversaciones"
        );

        const posicion = listaActual?.scrollTop || 0;

        actual.innerHTML = nuevo.innerHTML;

        const listaNueva = actual.querySelector(
            ".lista-conversaciones"
        );

        if (listaNueva) {

            listaNueva.scrollTop = posicion;

        }

    }

    // Actualizar mensajes sin perder la posición de lectura.

    function actualizarHistorial(
        documento,
        forzarFinal = false
    ) {

        const actual = document.getElementById(
            "historial-chat"
        );

        const nuevo = documento.getElementById(
            "historial-chat"
        );

        if (!actual || !nuevo) return;

        const cercaDelFinal = (
            actual.scrollHeight -
            actual.scrollTop -
            actual.clientHeight
        ) < 80;

        const posicionAnterior = actual.scrollTop;

        const limiteSuperior =
            actual.getBoundingClientRect().top;

        const mensajeVisible = Array.from(
            actual.querySelectorAll("[data-mensaje-id]")
        ).find(mensaje => {

            return (
                mensaje.getBoundingClientRect().bottom
                > limiteSuperior
            );

        });

        const idVisible =
            mensajeVisible?.dataset.mensajeId;

        const distanciaAnterior = mensajeVisible
            ? mensajeVisible.getBoundingClientRect().top
              - limiteSuperior
            : 0;

        actual.dataset.pagina = nuevo.dataset.pagina;

        // No cerrar el menú contextual al consultar mensajes.
        const abiertos = [...actual.querySelectorAll(".menu-reporte-mensaje[open]")]
            .map(menu => menu.closest("[data-mensaje-id]")?.dataset.mensajeId)
            .filter(Boolean);

        const copia = actual.cloneNode(true);
        copia.querySelectorAll(".menu-reporte-mensaje[open]").forEach(
            menu => menu.removeAttribute("open")
        );

        if (copia.innerHTML !== nuevo.innerHTML) {

            actual.innerHTML = nuevo.innerHTML;

            abiertos.forEach(id => {
                const fila = actual.querySelector(`[data-mensaje-id="${id}"]`);
                const menu = fila?.querySelector(".menu-reporte-mensaje");
                if (menu) menu.open = true;
            });

            if (forzarFinal || cercaDelFinal) {

                desplazarAlFinal();

            } else {

                const mismoMensaje = idVisible
                    ? actual.querySelector(
                        `[data-mensaje-id="${idVisible}"]`
                    )
                    : null;

                if (mismoMensaje) {

                    const distanciaNueva =
                        mismoMensaje.getBoundingClientRect().top
                        - actual.getBoundingClientRect().top;

                    actual.scrollTop += (
                        distanciaNueva - distanciaAnterior
                    );

                } else {

                    actual.scrollTop = posicionAnterior;

                }

            }

        } else if (forzarFinal) {

            desplazarAlFinal();

        }

    }

    // Actualizar la cabecera y disponibilidad del chat.

    function actualizarPanel(
        documento,
        forzarFinal = false
    ) {

        actualizarLista(documento);

        const contadorActualizado = documento.querySelector(
            "[data-contador-mensajes]"
        );

        if (contadorActualizado) {

            window.dispatchEvent(

                new CustomEvent(
                    "contador-mensajes-actualizado",
                    {
                        detail: Number(
                            contadorActualizado.dataset.cantidad
                        )
                    }
                )

            );

        }

        const cabeceraActual = document.querySelector(
            ".cabecera-chat"
        );

        const cabeceraNueva = documento.querySelector(
            ".cabecera-chat"
        );

        if (
            cabeceraActual &&
            cabeceraNueva &&
            cabeceraActual.innerHTML !==
            cabeceraNueva.innerHTML
        ) {

            cabeceraActual.innerHTML =
                cabeceraNueva.innerHTML;

        }

        actualizarHistorial(
            documento,
            forzarFinal
        );

        const pieActual = document.querySelector(
            ".formulario-mensaje, .aviso-chat-cerrado"
        );

        const pieNuevo = documento.querySelector(
            ".formulario-mensaje, .aviso-chat-cerrado"
        );

        if (pieActual && pieNuevo) {

            const cambioDisponibilidad =
                pieActual.tagName !== pieNuevo.tagName;

            const cambioMotivo =
                pieActual.matches(".aviso-chat-cerrado") &&
                pieNuevo.matches(".aviso-chat-cerrado") &&
                pieActual.innerHTML !== pieNuevo.innerHTML;

            if (cambioDisponibilidad || cambioMotivo) {

                pieActual.replaceWith(
                    pieNuevo.cloneNode(true)
                );

            }

        }

    }

    // Consultar mensajes cada cinco segundos.

    async function actualizarMensajes() {

        if (
            actualizando ||
            enviando ||
            document.hidden
        ) return;

        const historial = document.getElementById(
            "historial-chat"
        );

        // No interrumpir la lectura de páginas anteriores.

        if (
            historial &&
            historial.dataset.pagina !== "1"
        ) return;

        actualizando = true;

        const revisionActual = revision;

        try {

            const resultado = await obtenerPagina(
                window.location.href
            );

            if (
                enviando ||
                document.hidden ||
                revisionActual !== revision
            ) return;

            actualizarPanel(resultado.documento);

            if (
                resultado.url !==
                window.location.href
            ) {

                window.history.replaceState(
                    null,
                    "",
                    resultado.url
                );

            }

            if (estado?.dataset.tipo === "conexion") {

                mostrarAviso("");

            }

        } catch (error) {

            if (
                revisionActual === revision &&
                !enviando
            ) {

                mostrarAviso(
                    "No se pudieron actualizar los mensajes. " +
                    "Se volverá a intentar automáticamente.",
                    "conexion"
                );

            }

        } finally {

            actualizando = false;

        }

    }

    function tieneMensaje(formulario) {
        return Boolean(formulario.querySelector('[name="texto"]')?.value.trim() ||
            formulario.querySelector('[name="imagen"]')?.files.length);
    }
    function actualizarAdjunto(formulario) {
        const input = formulario.querySelector('[name="imagen"]');
        const preview = formulario.querySelector('.adjunto-chat');
        if (!input || !preview) return;
        const imagen = preview.querySelector('img');
        if (imagen.dataset.url) URL.revokeObjectURL(imagen.dataset.url);
        const archivo = input.files[0];
        preview.hidden = !archivo;
        if (archivo) {
            imagen.dataset.url = URL.createObjectURL(archivo);
            imagen.src = imagen.dataset.url;
        } else {
            imagen.removeAttribute('src');
            delete imagen.dataset.url;
        }
        formulario.querySelector('[name="texto"]')?.setCustomValidity('');
    }
    document.addEventListener("change", e => {
        if (!e.target.matches('.formulario-mensaje [name="imagen"]')) return;
        const archivo = e.target.files[0];
        if (archivo && (archivo.size > 5*1024*1024 || !['image/jpeg', 'image/png', 'image/webp'].includes(archivo.type))) {
            e.target.value = '';
            mostrarAviso("Selecciona una imagen JPG, PNG o WEBP de hasta 5 MB.", "envio");
        }
        actualizarAdjunto(e.target.form);
    });
    document.addEventListener("click", e => {
        const boton = e.target.closest('[data-quitar-adjunto]');
        if (!boton) return;
        boton.form.querySelector('[name="imagen"]').value = "";
        actualizarAdjunto(boton.form);
    });
    document.addEventListener("input", e => {
        if (e.target.matches('.formulario-mensaje [name="texto"]')) e.target.setCustomValidity('');
    });

    // Enviar mensajes mediante AJAX.

    document.addEventListener("submit", async evento => {

        const formulario = evento.target;

        if (!formulario.matches(
            ".formulario-mensaje"
        )) return;

        evento.preventDefault();

        if (enviando) return;

        const campo = formulario.querySelector(
            'textarea[name="texto"]'
        );

        const boton = formulario.querySelector(
            'button[type="submit"]'
        );

        if (!campo) return;

        if (!tieneMensaje(formulario)) {

            campo.setCustomValidity(
                "Escribe un mensaje o adjunta una imagen."
            );

            campo.reportValidity();

            return;

        }

        const textoOriginal = campo.value;
        const imagenOriginal = formulario.querySelector('[name="imagen"]')?.files[0];

        enviando = true;

        revision++;

        mostrarAviso("");

        if (boton) {

            boton.disabled = true;

        }

        try {

            const respuesta = await fetch(
                formulario.action,
                {
                    method: "POST",

                    body: new FormData(formulario),

                    credentials: "same-origin",

                    headers: {
                        "X-Requested-With": "XMLHttpRequest"
                    }
                }
            );

            const tipoContenido =
                respuesta.headers.get("content-type") || "";

            if (!tipoContenido.includes(
                "application/json"
            )) {

                throw new Error(
                    "No se pudo confirmar el envío. " +
                    "Revisa tu conversación."
                );

            }

            const datos = await respuesta.json();

            if (!respuesta.ok || !datos.enviado) {

                mostrarAviso(
                    datos.error ||
                    "No se pudo enviar el mensaje.",
                    "envio"
                );

                return;

            }

            // Limpiar el campo solo si no se modificó
            // mientras se enviaba el mensaje.

            if (campo.value === textoOriginal) {

                campo.value = "";

            }

            const inputImagen = formulario.querySelector('[name="imagen"]');
            if (inputImagen && inputImagen.files[0] === imagenOriginal) {
                inputImagen.value = "";
                actualizarAdjunto(formulario);
            }

            window.history.replaceState(
                null,
                "",
                datos.url
            );

            try {

                const resultado = await obtenerPagina(
                    datos.url
                );

                actualizarPanel(
                    resultado.documento,
                    true
                );

            } catch (error) {

                mostrarAviso(
                    "Mensaje enviado. El historial " +
                    "se actualizará automáticamente.",
                    "conexion"
                );

            }

        } catch (error) {

            mostrarAviso(
                error.message ||
                "No se pudo confirmar el envío.",
                "envio"
            );

        } finally {

            enviando = false;

            if (boton) {

                boton.disabled = false;

            }

        }

    });

    // Enter para enviar y Shift + Enter para saltar de línea.

    document.addEventListener("keydown", evento => {

        const campo = evento.target;

        if (!campo.matches(
            '.formulario-mensaje textarea[name="texto"]'
        )) return;

        if (
            evento.key === "Enter" &&
            !evento.shiftKey &&
            !evento.isComposing
        ) {

            evento.preventDefault();

        if (
            enviando ||
            evento.repeat
        ) return;

        campo.setCustomValidity(
            tieneMensaje(campo.form)
                ? ""
                : "Escribe un mensaje o adjunta una imagen."
        );

        campo.form.requestSubmit();

        }

    });

    // Actualización periódica.

    window.setInterval(
        actualizarMensajes,
        5000
    );

    // Actualizar inmediatamente al regresar a la pestaña.

    document.addEventListener(
        "visibilitychange",
        () => {

            if (!document.hidden) {

                actualizarMensajes();

            }

        }
    );

});
